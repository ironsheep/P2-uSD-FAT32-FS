#!/usr/bin/env bash
#
# check_style.sh — this project's own Spin2 style rules, run after the shipped style gate.
#
# The style gate is two commands, in this order (STYLE_GATE_COMMAND in
# .claude/skill-conventions.md):
#
#   1. ~/.claude/skills-docs/guides/spin2-style-gate.sh — every mechanically checkable rule of
#      the central Spin2 authoring guide, and only the guide's rules. Its scope, exclusions and
#      not-yet-enforced rules are in tools/spin2-style.conf. It reports what it checks, what it
#      does not implement, and which rules are left to an agent audit.
#   2. this script — the rules that belong to this project and to no other, which the guide
#      does not carry.
#
# No guide rule is implemented here. A second implementation of a guide rule is a second
# answer to the same question, and two answers drift: this script once checked rule 2.1 only
# in signatures while the guide's gate checked locals and data labels too.
#
# WHERE THIS RUNS IN THE CYCLE: after the feature is complete, BEFORE regression testing. Any
# change to source must precede the verification that certifies that source. Conform first,
# compile, then regression test, then hardware. Reformatting after a green run silently
# invalidates it.
#
# Scope: every tracked .spin2 in the tree, wherever it lives, or with --changed only the files
# that differ from HEAD (staged, unstaged or untracked). The full run, with no option, stays the
# gate before a flip and at a release.
#
# Exit codes: 0 = no FAIL findings, 1 = at least one FAIL, 2 = the check could not run.

# PORTABILITY: bash 3.2 (macOS system bash) has no `mapfile`/`readarray` and no `${var,,}`
# case expansion, so both are avoided here. Do not "simplify" the read loops back to mapfile.

set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$ROOT"

GREEN=$'\033[0;32m'; RED=$'\033[0;31m'; CYAN=$'\033[0;36m'; NC=$'\033[0m'

CHANGED_ONLY=false
case "${1:-}" in
    "")         ;;
    --strict)   ;;   # no-op, kept so older invocations still work: every finding gates.
    --changed)  CHANGED_ONLY=true ;;
    -h|--help)
        echo "Usage: $0 [--changed]"
        echo ""
        echo "  This project's own Spin2 style rules over every tracked .spin2 file."
        echo "  The guide's rules are checked by ~/.claude/skills-docs/guides/spin2-style-gate.sh,"
        echo "  which runs first (STYLE_GATE_COMMAND)."
        echo ""
        echo "  --changed  Audit only files that differ from HEAD (staged, unstaged, untracked)."
        echo "             The full run stays the gate before a flip and at a release."
        echo ""
        echo "  Exit: 0 = no FAIL findings, 1 = at least one FAIL, 2 = could not run."
        exit 0 ;;
    *)
        echo "Unknown option: $1" >&2
        echo "Usage: $0 [--changed]   (try --help)" >&2
        exit 2 ;;
esac

# changed_paths <pathspec> -- the paths matching <pathspec> that differ from HEAD or are
# untracked, sorted, one per line. Deleted files are left out: there is nothing to audit.
changed_paths() {
    { git -C "$ROOT" diff --name-only --diff-filter=d HEAD -- "$1"
      git -C "$ROOT" ls-files --others --exclude-standard --full-name -- "$1"; } 2>/dev/null | sort -u
}

# tree_paths <pathspec> -- every path matching <pathspec> in the working tree: tracked or not yet
# added, and present on disk. The tree is judged, not the index: a new file must be checked before
# it is committed, and a path the index still names after a removal or rename is not a source.
tree_paths() {
    git -C "$ROOT" ls-files --cached --others --exclude-standard --full-name -- "$1" 2>/dev/null \
        | sort -u | while IFS= read -r __p; do [ -f "$ROOT/$__p" ] && printf '%s\n' "$__p"; done
}

if $CHANGED_ONLY; then
    FILES=(); while IFS= read -r __l; do FILES+=("$__l"); done < <(changed_paths '*.spin2')
    if [[ ${#FILES[@]} -eq 0 ]]; then
        echo "check_style --changed: no .spin2 file differs from HEAD; nothing to audit."
        exit 0
    fi
else
    FILES=(); while IFS= read -r __l; do FILES+=("$__l"); done < <(tree_paths '*.spin2')
    if [[ ${#FILES[@]} -eq 0 ]]; then
        echo -e "${RED}No tracked .spin2 files found -- aborting.${NC}"
        echo "  A check that discovers nothing has not passed -- it has not run. Exiting NON-ZERO" >&2
        echo "  so a discovery failure can never be mistaken for a clean result." >&2
        exit 2
    fi
fi

fails=0
fail() {
    printf "  ${RED}FAIL${NC}    %-52s %s\n" "$1" "$2"; fails=$((fails + 1))
}

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

echo ""
echo -e "${CYAN}Project Spin2 rules — ${#FILES[@]} tracked .spin2 file(s)${NC}"

# --- Project rule C1: every program's SD_TEST_CLK_ chain is the template's ------
# The compiler takes _CLKFREQ from a program's own CON and from nowhere else, so each program
# holds the chain that maps the SD_TEST_CLK_<MHz> symbols to a clock. A chain edited in one
# program and not the others runs that program at a different clock from the framework's hand
# values. The canonical copy is the first spin2 block of src/regression-tests/README.md, the
# suite template. A program that gives itself a default clock puts its own #define lines above
# the chain, and the chain itself must still match. isp_rt_utilities holds the framework's hand
# values for the same symbols, not a program's _CLKFREQ chain, and is not judged here.
# The chain is the text from the first "#ifdef SD_TEST_CLK_" line to the next "#endif" line.
echo ""
echo -e "${CYAN}Project rule C1 — every program's SD_TEST_CLK_ chain is the template's, exactly${NC}"
CHAIN_TEMPLATE="$ROOT/src/regression-tests/README.md"
awk '
    /^```spin2/ { if (!done) inblk = 1; next }
    /^```/      { if (inblk) { inblk = 0; done = 1 } next }
    inblk && /^#ifdef SD_TEST_CLK_/ { on = 1 }
    inblk && on { print }
    inblk && on && /^#endif/ { exit }
' "$CHAIN_TEMPLATE" > "$TMP/chain.canon" 2>/dev/null
if [[ ! -s "$TMP/chain.canon" ]]; then
    fail "src/regression-tests/README.md" "no SD_TEST_CLK_ chain in its first spin2 block: the canonical copy cannot be read"
else
    found=0
    chain_programs=0
    for f in "${FILES[@]}"; do
        case "$f" in */isp_rt_utilities.spin2) continue ;; esac
        grep -qE '^[[:space:]]*#.*SD_TEST_CLK_[0-9]' "$f" 2>/dev/null || continue
        chain_programs=$((chain_programs + 1))
        awk '
            /^#ifdef SD_TEST_CLK_/ { on = 1 }
            on { print }
            on && /^#endif/ { exit }
        ' "$f" > "$TMP/chain.cur" 2>/dev/null
        if ! cmp -s "$TMP/chain.canon" "$TMP/chain.cur"; then
            fail "$f" "SD_TEST_CLK_ chain differs from the template's: $(diff "$TMP/chain.canon" "$TMP/chain.cur" | head -3 | tr '\n' ' ')"
            found=1
        fi
    done
    [[ $found -eq 0 ]] && echo -e "  ${GREEN}${chain_programs} program(s) carry the template's chain exactly.${NC}"
fi

# --- summary -------------------------------------------------------------------

echo ""
if [[ $fails -eq 0 ]]; then
    echo -e "${GREEN}Conformant on every project rule.${NC}"
else
    echo -e "${RED}${fails} FAIL finding(s).${NC}"
fi
echo ""

[[ $fails -gt 0 ]] && exit 1
exit 0
