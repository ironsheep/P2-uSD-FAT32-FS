#!/usr/bin/env bash
#
# check_source_scope.sh -- is the source-SHA scope declared once, and does everything that
# needs it read that one declaration?
#
# The scope (src/ diagnostic-tests/) decides whether a bench result is reproducible. It is
# owned by SOURCE_SHA_SCOPE in .claude/baton-flip.conf, the file central's baton-flip.sh reads
# for the flip guard; tools/lib_scope.sh is how every tool here reads it. Two things can
# still split it, and this checks both:
#
#   1. The SOURCE_SHA_SCOPE slot in .claude/skill-conventions.md -- a second declaration
#      that central reads for other purposes -- stops agreeing with the conf.
#   2. A script in tools/ spells the scope's paths out again instead of calling scope_load.
#
# Both are the same failure: the flip guard and a provenance banner each individually
# plausible and silently disagreeing about what "the source moved" means.
#
# Usage:  tools/check_source_scope.sh
# Exit:   0 consistent | 1 a disagreement or a re-spelling | 2 the scope could not be read
#         (nothing was compared; that is not a pass)

set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
. "$ROOT/tools/lib_scope.sh" || { echo "check_source_scope: cannot source lib_scope.sh" >&2; exit 2; }
scope_load "$ROOT" || { echo "check_source_scope: RESULT: UNREAD -- nothing compared" >&2; exit 2; }

FAIL=0
echo "scope (from $SCOPE_CONF_REL): ${SOURCE_SCOPE[*]}"

# ---- 1. the fourth declaration --------------------------------------------------------
CONV="$ROOT/.claude/skill-conventions.md"
if [ ! -f "$CONV" ]; then
    echo "check_source_scope: $CONV not found -- the slot cannot be compared" >&2
    exit 2
fi
slot=$(grep -E '^SOURCE_SHA_SCOPE:' "$CONV" | head -1 | sed -E 's/^SOURCE_SHA_SCOPE:[[:space:]]*//; s/[[:space:]]+$//')
conf_norm="${SOURCE_SCOPE[*]}"
if [ -z "$slot" ]; then
    echo "FAIL: skill-conventions.md has no SOURCE_SHA_SCOPE slot to compare"
    FAIL=1
elif [ "$slot" != "$conf_norm" ]; then
    echo "FAIL: skill-conventions.md SOURCE_SHA_SCOPE is '$slot' but baton-flip.conf says '$conf_norm'"
    FAIL=1
else
    echo "ok: skill-conventions.md SOURCE_SHA_SCOPE agrees"
fi

# ---- 2. re-spelling in tools/ ---------------------------------------------------------
# The pattern is built from the conf, so it follows a changed scope: the first two paths,
# adjacent, separated by blanks, a comma or a plus. Slashes are optional (git accepts both).
# A scope of one path has nothing to be adjacent to; its re-spelling is not detectable this way.
if [ "${#SOURCE_SCOPE[@]}" -ge 2 ]; then
    a="${SOURCE_SCOPE[0]%/}"; b="${SOURCE_SCOPE[1]%/}"
    pat="(^|[^A-Za-z0-9_./-])${a}/?[[:space:]]*[ ,+][[:space:]]*${b}(/|[^A-Za-z0-9_-]|$)"
    hits=$(cd "$ROOT/tools" && grep -nE -- "$pat" ./*.sh ./*.py 2>/dev/null \
            | grep -v -e '^./lib_scope.sh:' -e '^./check_source_scope.sh:' || true)
    if [ -n "$hits" ]; then
        echo "FAIL: tools/ spells the scope out instead of reading it (lib_scope.sh scope_load):"
        echo "$hits" | sed 's/^/        /'
        FAIL=1
    else
        echo "ok: no tools/ script spells the scope out"
    fi
fi

if [ "$FAIL" -eq 0 ]; then
    echo "RESULT: PASS -- one declaration, read by everything that needs it"
    exit 0
fi
echo "RESULT: FAIL"
exit 1
