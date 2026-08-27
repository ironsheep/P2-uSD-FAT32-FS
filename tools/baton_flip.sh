#!/bin/sh
# baton_flip.sh -- flip custody, but ONLY after verifying the work is published.
#
# WHY THIS EXISTS. Twice now the baton has flipped with source staged but uncommitted:
# 2026-08-24 (run sheet line 141) and session 65. BOTH had the same cause -- a `git add`
# touched a gitignored path, returned non-zero, and short-circuited the `&&` chain carrying
# the commit, while the flip on its own line ran regardless.
#
# The overlay's guarantee is that `hold` is the LAST operation of a crossing, so the token's
# existence proves everything before it landed. THAT GUARANTEE IS ONLY AS GOOD AS THE SHELL.
# A prose note did not prevent the second occurrence -- the person who wrote the note is the
# one who repeated it -- so the guard has to be mechanical.
#
# Usage:  tools/baton_flip.sh <baton-file> <new-holder> "<doing text>"
set -e
BATON="${1:?usage: baton_flip.sh <baton-file> <holder> <doing>}"
HOLDER="${2:?}"
DOING="${3:?}"
# THIS CONTAINER HITS AN INTERMITTENT `dubious ownership` FAILURE FROM GIT, and it
# struck this very script three times on 2026-08-27 -- twice blanking the handoff
# banner and once aborting the flip outright. The repo is a virtiofs bind mount whose
# ownership git distrusts; the mount IS the authorization, so declaring it safe here
# is a statement of fact, not a workaround. Scoped to this invocation via the
# environment rather than written into any user's ~/.gitconfig.
GIT_TOPLEVEL="$(cd "$(dirname "$0")/.." && pwd)"
export GIT_CONFIG_COUNT=1
export GIT_CONFIG_KEY_0=safe.directory
export GIT_CONFIG_VALUE_0="$GIT_TOPLEVEL"

SCOPE="src/ diagnostic-tests/"

dirty=$(git status --porcelain -- $SCOPE)
if [ -n "$dirty" ]; then
    echo "REFUSING TO FLIP -- SOURCE_SHA_SCOPE is not clean:" >&2
    echo "$dirty" >&2
    echo "" >&2
    echo "A transcript from an uncommitted build cannot be tied to a commit." >&2
    echo "Commit first, then flip. (PUNCH-LIST.md and DOCs/Agent-Reports/ are" >&2
    echo "gitignored by design -- never include them in a git add.)" >&2
    exit 1
fi

staged=$(git diff --cached --name-only)
if [ -n "$staged" ]; then
    echo "REFUSING TO FLIP -- changes are STAGED BUT UNCOMMITTED:" >&2
    echo "$staged" >&2
    exit 1
fi

# A BLANK SHA HERE IS WORSE THAN AN ERROR. This container hits an INTERMITTENT
# "dubious ownership" failure from git -- it struck this banner twice on 2026-08-27
# and was gone minutes later. A failed $(...) inside an echo argument is invisible to
# `set -e`, so the banner printed "driver    :" with nothing after it and carried on.
# The receiver reads this banner to confirm what it is about to build. Capture each
# value first, and REFUSE TO FLIP if any is empty, rather than handing over a banner
# that looks authoritative and says nothing.
# `|| true` is REQUIRED, not sloppiness: `set -e` kills the script on a failing
# command substitution in an assignment, which would abort with a bare `fatal:` and
# no remedy. Absorbing the failure here lets the check below report what went wrong
# and what to do about it. Verified by shimming `git log` to fail while `git status`
# succeeds -- the actual shape of the intermittent failure.
sha_buildable="$(git log -1 --format=%h -- $SCOPE 2>/dev/null || true)"
sha_head="$(git log -1 --format=%h 2>/dev/null || true)"
sha_driver="$(git log -1 --format=%h -- src/micro_sd_fat32_fs.spin2 2>/dev/null || true)"
sha_roster="$(git log -1 --format=%h -- src/regression-tests/ 2>/dev/null || true)"

for __pair in "buildable:$sha_buildable" "repo HEAD:$sha_head" "driver:$sha_driver" "roster:$sha_roster"; do
    if [ -z "${__pair#*:}" ]; then
        echo "REFUSING TO FLIP -- could not read the ${__pair%%:*} SHA from git." >&2
        echo "" >&2
        echo "This is usually the intermittent 'dubious ownership' failure. Re-run, or export:" >&2
        echo "  GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=safe.directory GIT_CONFIG_VALUE_0=$(git rev-parse --show-toplevel 2>/dev/null || echo '<repo>')" >&2
        echo "" >&2
        echo "A handoff banner with a blank SHA is worse than no banner: the receiver" >&2
        echo "verifies against it before building." >&2
        exit 3
    fi
done

echo "publish verified. SHAs the receiver will see:"
echo "  buildable : $sha_buildable"
echo "  repo HEAD : $sha_head"
echo "  driver    : $sha_driver"
echo "  roster    : $sha_roster"
exec ~/.claude/skills/dual-agent-handoff/references/baton.sh hold "$BATON" "$HOLDER" "$DOING"
