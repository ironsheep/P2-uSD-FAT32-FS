#!/bin/sh
# baton_flip.sh -- project wrapper around central's baton-flip.sh.
#
# WHAT THIS ADDS, AND WHY IT IS A WRAPPER RATHER THAN A FORK.
# Central `references/baton-flip.sh` (skills v10) owns the publish guard: it refuses
# unless SOURCE_SHA_SCOPE is clean and nothing is staged anywhere, then execs
# `baton.sh hold`. That guard was PROMOTED FROM THIS PROJECT after the baton flipped
# twice with source staged but uncommitted -- so the logic that used to live here is
# now central's, and duplicating it would mean maintaining two copies of a rule only
# one of which gets fixed. Central says it outright: "A project needing further
# preconditions wraps THIS script rather than editing it."
#
# Two preconditions are genuinely local and stay here:
#
#   1. THE FOUR-SHA HANDOFF BANNER. The receiver verifies against these before
#      building, and the run sheet's first gate quotes the buildable SHA. Central
#      prints one SHA; this crossing needs four, split by scope.
#
#   2. THE BLANK-SHA REFUSAL below. It is not tied to any one cause of git failure
#      and outlives all of them -- see the paragraph after this list.
#
# THE dubious-ownership SHIM WAS REMOVED 2026-08-29, AND DO NOT PUT IT BACK.
# This script used to export GIT_CONFIG_COUNT/safe.directory for its own invocation,
# because the repo is a virtiofs bind mount whose ownership git distrusted; it struck
# three times on 2026-08-27, twice blanking the banner and once aborting the flip.
# That cause is now fixed AT THE IMAGE, not per-invocation: .devcontainer/Dockerfile
# runs `git config --system --add safe.directory '/workspaces/*'`, so /etc/gitconfig
# carries it in every container built from that image, and ~/.gitconfig (bind-mounted
# from the Mac) carries the same entry independently. Two sources, both durable, and
# the bench side never needed either. A per-invocation export on top of that is dead
# weight that hides which fix is actually load-bearing. If ownership ever breaks
# again the refusal below turns it into a loud stop rather than a blank banner --
# which is the outcome we want, and is why removing the shim costs nothing.
#
# A BLANK SHA IS WORSE THAN AN ERROR. A failed $(...) inside an echo argument is
# invisible to `set -e`, so the banner once printed "driver    :" with nothing after
# it and carried on. Each value is captured first and the flip REFUSES if any is
# empty. The `|| true` is REQUIRED, not sloppiness: `set -e` kills the script on a
# failing command substitution in an assignment, which would abort with a bare
# `fatal:` and no remedy. Verified by shimming `git log` to fail while `git status`
# succeeds -- the actual shape of the intermittent failure.
#
# WHAT IS PASSED THROUGH TO CENTRAL. Central's baton-flip.sh needs `--from <side>` (the
# side handing the baton over) and, for any holder other than the authoring side, the
# run sheet (RUN_SHEET) and, for a diagnosis, the hypothesis ledger (HYPOTHESIS_DOC).
# This wrapper supplies the sheet itself, defaults the ledger to
# DOCs/Analysis/HYPOTHESIS-LEDGER.md (the caller's HYPOTHESIS_DOC overrides it)
# and clears SEPARATE_CLONE: the bench shares this working tree, so there is nothing
# to push and the sheet is read in place.
#
# Usage:  tools/baton_flip.sh --from <side> <baton-file> <new-holder> "<doing text>"
#   <side> is `container` or `bench`: the side that holds the baton now.
#   Pass the doing text in single quotes, or `-` and put it on stdin.
set -e
USAGE='usage: baton_flip.sh --from <side> <baton-file> <holder> <doing>'
[ "${1:-}" = "--from" ] || { echo "$USAGE" >&2; echo "baton_flip: --from <side> is required -- say which side is handing the baton over." >&2; exit 1; }
FROM="${2:?$USAGE}"
shift 2
BATON="${1:?$USAGE}"
HOLDER="${2:?$USAGE}"
DOING="${3:?$USAGE}"

GIT_TOPLEVEL="$(cd "$(dirname "$0")/.." && pwd)"

SCOPE="src/ diagnostic-tests/"
# The live run sheet, for the plan-item precondition below.
SHEET_FOR_PLAN="$GIT_TOPLEVEL/DOCs/Plans/ROUND-16-RUN-SHEET.md"
CENTRAL="$HOME/.claude/skills/dual-agent-handoff/references/baton-flip.sh"

[ -x "$CENTRAL" ] || {
    echo "REFUSING TO FLIP -- central baton-flip.sh not found or not executable:" >&2
    echo "  $CENTRAL" >&2
    echo "" >&2
    echo "This wrapper deliberately does NOT carry its own copy of the publish" >&2
    echo "guard. Install/repair the central skill set rather than forking it here." >&2
    exit 4
}

sha_buildable="$(git log -1 --format=%h -- $SCOPE 2>/dev/null || true)"
sha_head="$(git log -1 --format=%h 2>/dev/null || true)"
sha_driver="$(git log -1 --format=%h -- src/micro_sd_fat32_fs.spin2 2>/dev/null || true)"
sha_roster="$(git log -1 --format=%h -- src/regression-tests/ 2>/dev/null || true)"

for __pair in "buildable:$sha_buildable" "repo HEAD:$sha_head" "driver:$sha_driver" "roster:$sha_roster"; do
    if [ -z "${__pair#*:}" ]; then
        echo "REFUSING TO FLIP -- could not read the ${__pair%%:*} SHA from git." >&2
        echo "" >&2
        echo "Check that git can read this tree at all:" >&2
        echo "  git -C $GIT_TOPLEVEL log -1 --format=%h" >&2
        echo "" >&2
        echo "If that reports 'dubious ownership', the image-level safe.directory entry is" >&2
        echo "missing -- see .devcontainer/Dockerfile. Repair it there, not here: a" >&2
        echo "per-invocation export would fix this one script and leave every other gate" >&2
        echo "in the tree reading nothing." >&2
        echo "" >&2
        echo "A handoff banner with a blank SHA is worse than no banner: the receiver" >&2
        echo "verifies against it before building." >&2
        exit 3
    fi
done

echo "SHAs the receiver will see:"
echo "  buildable : $sha_buildable"
echo "  repo HEAD : $sha_head"
echo "  driver    : $sha_driver"
echo "  roster    : $sha_roster"

# --- THIRD LOCAL PRECONDITION: the sheet must say what plan item this crossing carries ---
#
# ⭐ THE FLIP IS THE ONLY MOMENT THE QUESTION CAN STILL CHANGE THE ANSWER. After it, the
# bench's next hours are allocated and the plan either got some of them or did not.
#
# WHY IT IS HERE AND NOT IN A COMMENT SOMEWHERE. On 2026-09-03 five consecutive crossings
# carried ~25 hardware runs and advanced ZERO of the four-wire campaign tasks; not one
# crossing named a plan item, and nobody noticed until Stephen asked why the plan was not
# closing. Every standing rule in this project pushes work TOWARD findings -- three
# dispositions at discovery, you-touched-it-you-own-it, no defect ships silently, and a WIP
# cap whose verdict literally says "the session opens with burn-down, NOT new work". Nothing
# pushed back. This is the push-back.
#
# ⛔ IT REFUSES ON SILENCE, NEVER ON THE ANSWER. A crossing that legitimately carries no plan
# work says so and flips: `PLAN ITEM: none -- the sweep is blocked on a gate I broke`. What
# it may not do is not answer. That is the same shape as the punch list refusing an item with
# no STATUS line, and for the same reason -- an unanswered question is how five of them went
# by. Blocking a flip outright would be worse than the disease: an idle bench costs more than
# an off-plan sheet.
# ⛔ THE LINE IS READ FROM THE LIVE BLOCK, NOT FROM THE FILE. This check first shipped as
# `grep ... | head -1` over the whole sheet, which would have gone green FOREVER after its
# first use: the sheet is append-only and 5_800 lines long, so the FIRST PLAN ITEM line ever
# written would have satisfied every later crossing and the banner would have printed that
# same stale item every time. A gate whose scope is history certifies history -- the defect
# this project already fixed in run_regression.sh's staleness check and in check_debug_cap's
# hand-maintained roster. Found 2026-09-03, before the first crossing could bake it in.
#
# The sheet's own invariant supplies the scope: "there is exactly one live entry point". So
# the region searched is the THIS IS THE ORDER heading up to the next top-level heading, and
# a PLAN ITEM line in a spent block -- above it or below it -- is invisible to it.
#
# ⛔ AND THE MARKER IS ONLY A MARKER ON A HEADING LINE. It was any line containing the
# phrase, and that made the detector STEERABLE BY ITS OWN TARGET: the crossing-7 block
# explained this very rule in prose, that sentence contained the phrase, it sat BELOW the
# PLAN ITEM line, and so the search region began after the line it was searching for. The
# flip refused a sheet that was correctly filled in. Documenting the rule inside the
# document the rule parses is not a mistake anyone will stop making, so the anchor is
# narrowed instead: a Markdown heading (a line starting with #) carries it, prose cannot.
# Echo the first token of $1 that resolves to a file in the tree, or nothing.
# Tokens are stripped of backticks and quotes and of trailing punctuation, then cut at
# the first ':' or '#', so "path.md:12" and "path.md#sec" still resolve. Only tokens
# containing '/' are considered -- a bare word is prose, not a citation.
cited_file_of() {
    for TOK in $1; do
        CAND="$(printf '%s' "$TOK" | tr -d '`"'"'"'' | sed -e 's/[,;)]*$//' -e 's/[:#].*$//')"
        case "$CAND" in
            */*)
                if [ -e "$GIT_TOPLEVEL/$CAND" ] || [ -e "$CAND" ]; then
                    printf '%s' "$CAND"
                    return 0
                fi
                ;;
        esac
    done
}

# *** AND THE CITATION FINDER PROVES ITSELF BEFORE IT IS BELIEVED -- BOTH WAYS. ***
# check_plan_progress.sh's SELFTEST_BODY is the model, and the reason is the same: a
# finder that can never find anything and a line that genuinely cites nothing PRINT THE
# SAME REFUSAL. Positive limb alone is not enough either -- a finder that returned its
# first token unconditionally would pass it and accept every prose line ever written.
# So both are measured, on every flip, and a miss REFUSES rather than waving the
# crossing through or blocking every crossing forever.
_ST_POS="see $(basename "$0") in tools/baton_flip.sh sec 4"
if [ -z "$(cited_file_of "$_ST_POS")" ]; then
    echo "REFUSING TO FLIP -- the ROOT CAUSE citation finder cannot find a file it" >&2
    echo "  was handed. Every crossing would read as citing nothing, and the flip" >&2
    echo "  would be blocked for a reason that is ours, not the sheet's." >&2
    exit 1
fi
if [ -n "$(cited_file_of "DOCs/Analysis/no-such-file-exists-here.md and some prose")" ]; then
    echo "REFUSING TO FLIP -- the ROOT CAUSE citation finder accepted a path that" >&2
    echo "  does NOT exist. The check would then certify prose as an artifact, which" >&2
    echo "  is the entire thing it was built to stop." >&2
    exit 1
fi

SHEET_LIVE_MARK='THIS IS THE ORDER'
if [ -f "$SHEET_FOR_PLAN" ]; then
    LIVE_FROM="$(grep -n "^#.*$SHEET_LIVE_MARK" "$SHEET_FOR_PLAN" | tail -1 | cut -d: -f1)" || true
    if [ -z "$LIVE_FROM" ]; then
        echo "" >&2
        echo "REFUSING TO FLIP -- the run sheet has no live run-order block." >&2
        echo "" >&2
        echo "  No HEADING line (starting with #) matches: $SHEET_LIVE_MARK" >&2
        echo "  Prose mentioning the phrase does not count, and deliberately so." >&2
        echo "  That marker is what scopes the PLAN ITEM search to the CURRENT crossing" >&2
        echo "  rather than to every crossing that ever ran. Without it the check would" >&2
        echo "  read a spent block and pass on a plan item nobody is working." >&2
        echo "" >&2
        echo "  Head the live block with it, as the sheet's own rule already requires." >&2
        exit 1
    fi
    # ⛔ THE LIVE BLOCK ENDS AT THE NEXT TOP-LEVEL HEADING, NOT AT EOF. Since the 2026-10-02
    # collapse («#210») the sheet keeps the live block ABOVE the spent ones, so "heading to
    # EOF" took in every spent block and `tail -1` returned the OLDEST plan item: crossing
    # 63's flip printed crossing 58's «#209». Bounding the region works in either layout.
    LIVE_TO="$(sed -n "$((LIVE_FROM + 1)),\$p" "$SHEET_FOR_PLAN" | grep -n '^# ' | head -1 | cut -d: -f1)" || true
    if [ -n "$LIVE_TO" ]; then LIVE_TO=$((LIVE_FROM + LIVE_TO - 1)); else LIVE_TO='$'; fi
    PLAN_LINE="$(sed -n "${LIVE_FROM},${LIVE_TO}p" "$SHEET_FOR_PLAN" | grep -E '^\*?\*?PLAN ITEM:' | tail -1)" || true
    if [ -z "$PLAN_LINE" ]; then
        echo "" >&2
        echo "REFUSING TO FLIP -- the LIVE run-order block names no PLAN ITEM." >&2
        echo "" >&2
        echo "  Searched lines $LIVE_FROM-$LIVE_TO (the live block, up to the next top-level heading)." >&2
        echo "  A PLAN ITEM line in an earlier, spent block does NOT count -- that is the" >&2
        echo "  whole point of scoping the search to the live one." >&2
        echo "" >&2
        echo "  Add one line to the live run-order block:" >&2
        echo "    PLAN ITEM: #133 -- the align sweep the four-wire campaign is waiting on" >&2
        echo "  or, if this crossing genuinely carries none:" >&2
        echo "    PLAN ITEM: none -- <why>" >&2
        echo "" >&2
        echo "  The reason on a 'none' is mandatory. Five crossings went by without this" >&2
        echo "  question being asked, and the plan did not move in any of them." >&2
        exit 1
    fi
    printf 'plan item  : %s\n' "$(printf '%s' "$PLAN_LINE" | sed 's/^\**PLAN ITEM:\**[[:space:]]*//')"

    # --- FOURTH LOCAL PRECONDITION: a symptom must reach a named root cause first ---
    #
    # ⛔ NAMING A PLAN ITEM IS NOT SERVING IT. The precondition above demands a label
    # and certifies a label. On 2026-09-07 four consecutive crossings named a plan item,
    # ALL FOUR PASSED, and all four drifted off the task's own stated method -- each
    # designed from the PREVIOUS HAND-BACK rather than from the task. The last of them
    # was a five-hour sampling arm. The root cause was then found from logs that had
    # been sitting on disk since 09-03, with no bench time at all. Stephen, that night:
    # "every decision should be based on plan or task at hand, symptoms should be taken
    # to root cause before bench work is committed." Doctrine: .claude/doctrine-overlay.md, "Instantiates D4". Full
    # account: DOCs/Analysis/METHOD-DRIFT-EXPORT-DIAGNOSIS-2026-09-07.md.
    #
    # ⭐ THE DISTINCTION IS THE PRODUCT, NOT THE CONFIDENCE. A run that extracts a NAMED
    # QUANTITY is measurement and always passes -- a calibration, a discriminating
    # observation a candidate's own test calls for, a limb of the plan. A run that
    # repeats hoping a fault appears has no product. That is why this blocks
    # debugging-by-bench without touching a measurement campaign.
    #
    # ⭐⭐ AND THIS ONE IS SATISFIED BY AN ARTIFACT, NOT A SENTENCE -- which is the whole
    # reason it can bite where the plan-item check could not. A prose field is steerable
    # by whoever writes it; "I root-caused it" costs one line and proves nothing. So a
    # ROOT CAUSE line that is not an explicit n/a MUST NAME A FILE THAT EXISTS IN THE
    # TREE. You cannot cite an analysis you have not written.
    #
    # ⛔ IT REFUSES ON SILENCE, NEVER ON THE ANSWER -- same shape as PLAN ITEM above, and
    # for the same reason: an idle bench costs more than an imperfect answer. A
    # measurement run says so and flips:
    #   ROOT CAUSE: n/a -- measurement run, product is the eight hp values of the sweep
    # The reason after "n/a" is MANDATORY. An unanswered question is how four crossings
    # went by.
    #
    # ⚠ WHAT THIS CHECK IS ENTITLED TO CLAIM, and it is deliberately narrower than its
    # name (the defect class tools/check_plan_progress.sh was caught committing): it
    # verifies that the live block ANSWERED the question, and that a cited analysis
    # EXISTS. It cannot read that analysis and cannot judge whether the cause named in
    # it is correct or whether this crossing actually tests it. It raises the floor from
    # "a sentence" to "a committed, reviewable artifact". It does not close the hole.
    ROOT_LINE="$(sed -n "${LIVE_FROM},${LIVE_TO}p" "$SHEET_FOR_PLAN" | grep -E '^\*?\*?ROOT CAUSE:' | tail -1)" || true
    if [ -z "$ROOT_LINE" ]; then
        echo "" >&2
        echo "REFUSING TO FLIP -- the LIVE run-order block names no ROOT CAUSE." >&2
        echo "" >&2
        echo "  Searched lines $LIVE_FROM-$LIVE_TO (the live block, up to the next top-level heading)." >&2
        echo "" >&2
        echo "  If this crossing investigates a SYMPTOM, take it to a named root cause" >&2
        echo "  FIRST and cite the analysis -- a committed file, written before the flip:" >&2
        echo "    ROOT CAUSE: DOCs/Analysis/EXPORT-HANG-FAILURE-SHAPE-2026-09-07.md sec 5" >&2
        echo "" >&2
        echo "  If it is a MEASUREMENT run, say so and name what it produces:" >&2
        echo "    ROOT CAUSE: n/a -- measurement run, product is <the named quantity>" >&2
        echo "" >&2
        echo "  A run whose product is 'maybe a failure' is SAMPLING, not measurement." >&2
        echo "  Four crossings named a plan item, passed the check above, and sampled." >&2
        exit 1
    fi
    ROOT_TEXT="$(printf '%s' "$ROOT_LINE" | sed 's/^\**ROOT CAUSE:\**[[:space:]]*//')"
    case "$ROOT_TEXT" in
        n/a*|N/A*|none*|None*)
            # The escape is legitimate, but it is not a free pass: an n/a with no
            # reason is the same unanswered question in a different costume.
            REASON="$(printf '%s' "$ROOT_TEXT" | sed -e 's/^[nN]\/[aA]//' -e 's/^[nN]one//' -e 's/^[[:space:]]*--*[[:space:]]*//')"
            if [ -z "$REASON" ]; then
                echo "" >&2
                echo "REFUSING TO FLIP -- ROOT CAUSE says n/a and gives no reason." >&2
                echo "" >&2
                echo "  Write what this run PRODUCES, so 'no root cause needed' is a claim" >&2
                echo "  somebody can disagree with rather than a way past the question:" >&2
                echo "    ROOT CAUSE: n/a -- measurement run, product is <the named quantity>" >&2
                exit 1
            fi
            ;;
        *)
            # ⭐ THE ARTIFACT CHECK. Every whitespace-separated token is stripped of
            # backticks, quotes and trailing punctuation, then cut at the first ':' or
            # '#' so "path.md:12" and "path.md#sec" still resolve. If none of them is a
            # file that exists, the citation is prose and the flip refuses.
            FOUND="$(cited_file_of "$ROOT_TEXT")"
            if [ -z "$FOUND" ]; then
                echo "" >&2
                echo "REFUSING TO FLIP -- ROOT CAUSE cites no analysis that EXISTS." >&2
                echo "" >&2
                echo "  It reads: $ROOT_TEXT" >&2
                echo "" >&2
                echo "  No token on that line resolves to a file in the tree. That is the" >&2
                echo "  whole point of this check: a prose field is steerable by whoever" >&2
                echo "  writes it, and 'I root-caused it' costs one line and proves nothing." >&2
                echo "  Cite the committed analysis, or declare a measurement run:" >&2
                echo "    ROOT CAUSE: DOCs/Analysis/<file>.md sec N" >&2
                echo "    ROOT CAUSE: n/a -- measurement run, product is <the named quantity>" >&2
                exit 1
            fi
            ;;
    esac
    printf 'root cause : %s\n' "$ROOT_TEXT"
fi

# Central owns the decision. It re-checks clean+staged, checks the run sheet's PURPOSE /
# SETTLES / CERTIFIES lines (and, for a diagnosis, the hypothesis ledger) when the
# holder is not the authoring side, then execs `baton.sh hold --from`; if it refuses,
# the banner above is informational and the exit code is central's.
RUN_SHEET="$SHEET_FOR_PLAN"
export RUN_SHEET
unset SEPARATE_CLONE
HYPOTHESIS_DOC="${HYPOTHESIS_DOC:-$GIT_TOPLEVEL/DOCs/Analysis/HYPOTHESIS-LEDGER.md}"
export HYPOTHESIS_DOC
exec "$CENTRAL" --from "$FROM" "$BATON" "$HOLDER" "$DOING" $SCOPE
