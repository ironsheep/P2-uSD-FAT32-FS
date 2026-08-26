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

echo "publish verified. SHAs the receiver will see:"
echo "  buildable : $(git log -1 --format=%h -- $SCOPE)"
echo "  repo HEAD : $(git log -1 --format=%h)"
echo "  driver    : $(git log -1 --format=%h -- src/micro_sd_fat32_fs.spin2)"
echo "  roster    : $(git log -1 --format=%h -- src/regression-tests/)"
exec ~/.claude/skills/dual-agent-handoff/references/baton.sh hold "$BATON" "$HOLDER" "$DOING"
