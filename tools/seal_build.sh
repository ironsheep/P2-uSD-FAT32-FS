#!/usr/bin/env bash
#
# seal_build.sh -- the container's one command at a sheet's seal: build every binary the run sheet's visit downloads,
# into one seal (tools/lib_seal.sh), so the bench compiles nothing.
#
# Usage (from tools/, or by absolute path):
#   ./seal_build.sh --sheet FILE [--card PSN]... [--out DIR] [--allow-dirty]
#     --sheet FILE   the run sheet. Only the visit being sent is read: the sheet up to its first "# DONE" or
#                    "# (WITHDRAWN" heading, as check_suite_audits.sh --sheet reads it
#     --card PSN     a card the visit may format, as 8 hex digits (0000_0F14 is 00000F14); repeatable. The
#                    formatter's bench build carries the card's serial number, so one is sealed per card. Needed only
#                    by a sheet line that builds a formatter: a seed_campaign.sh line always, a run_regression.sh line
#                    that formats (it refuses itself without one); a catalog_pass.sh line takes its PSN from the line
#     --out DIR      the seal (default tools/logs/seal/<HEAD, 7 hex>); a seal that exists is added to when its header
#                    is this tree's (a build it holds is not built again, once its binary is found at the row's md5),
#                    and refused otherwise
#     --allow-dirty  seal a tree whose seal scope holds uncommitted, staged or untracked changes, for a desk test (it
#                    exports SEAL_ALLOW_DIRTY=1 to every sealing command): the header says dirty=1, and every bench
#                    reader refuses such a seal
#
# A new seal first runs tools/check_single_driver.sh (lib_seal.sh seal_open) and records gate=single-driver; the tree is
# checked again after every build and when this command ends (seal_close), so an edit made while sealing refuses it.
#
# WHAT IT READS, FAIL CLOSED. Every line of the visit that names a runner (run_<name>.sh, seed_campaign.sh,
# catalog_pass.sh) or a .spin2 file must be consumed by a `...` span or as a line of a fenced block (opened by ``` or
# ~~~, three or more), or the seal fails (exit 1) naming it. A line that still names one once its spans are taken out
# -- prose, a bare table cell, an indented block, <code>, a ``...`` span, a span that runs onto the next line -- is not
# consumed. <ROOT> is the project root, as on a sheet. Consumed:
#   - a command `./<runner> <words>`, plain words only. A compound one (&&, ;, |, a pipe or redirect, $(...), a leading
#     cd or VAR=) is refused: the part after the first command would run on the bench unsealed
#   - the pin of a row of the sheet's preflight table: the first two spans of a line "| `<file>` | `<32 hex>` |" (any
#     further span on the row is read as above)
# The commands:
#   ./run_test.sh <source> <options>   the source, built with the options' build words (-D, --external,
#                                      --stack-report), through run_test.sh --build-only. A step already written as
#                                      ./run_test.sh --download-only names a sealed binary and is not built again. A
#                                      step on the formatter (SD_format_card.spin2) is refused
#                                      unless it carries -D FORMAT_EXPECT_CID and the eight -D FORMAT_PSN_<n>_<digit>
#                                      symbols; whether they name the card seated is not checked here. A source in a
#                                      release tree (logs/release-trees/<tag>/src/UTILS/SD_card_identify.spin2, the tree
#                                      tools/release_tree.sh makes) is built by that tree's own run_test.sh and sealed with
#                                      the tree's content, tag=<tag>@<8 hex>[,seed=<edits>] (the edit list names the tree,
#                                      whatever program is built from it); only the programs the tag lists as sealable
#                                      (tools/release_tree_edits.json) are sealed from a release tree, its tree is held to
#                                      the commit by a rebuild, each build's .map must show one driver, and the formatter is
#                                      sealed only from a tree that carries the psn_guard edit, and under the same -D symbols
#   ./run_regression.sh <options>      run_regression.sh <options> --seal DIR --seal-card PSN...: every suite, identify,
#                                      audit and formatter that invocation downloads (--log, --manifest and
#                                      --manifest-md5 dropped; --help and --compile-only lines build nothing)
#   ./run_apparatus.sh <options>       run_apparatus.sh <options> --seal DIR: every arm (--manifest, --manifest-md5 and
#                                      --build-only dropped; a --list line builds nothing)
#   ./seed_campaign.sh <options>       seed_campaign.sh <options> --prebuild DIR --seal-card PSN...: every binary the
#                                      campaign can run (--resume, --manifest and --manifest-md5 dropped; --summary,
#                                      --selftest and --dry-run lines build nothing)
#   ./run_shipped_programs.sh <options>  run_shipped_programs.sh <options> --seal DIR: every program it names and the
#                                      card gate's identify (--card-is-scratch, --build-only, --manifest and
#                                      --manifest-md5 dropped; --list, --judge and --self-test lines build nothing)
#   ./catalog_pass.sh <options> <PSN>  catalog_pass.sh --seal DIR <PSN>: the visit's fifteen programs, the formatter for
#                                      that PSN (--dry-run, --list-binaries, --write-md5-table and --identity-summary
#                                      lines build nothing);
#                                      an identity-pass line (--identity --position N) catalog_pass.sh --seal DIR
#                                      --identity: the census alone
#   run_spi_sweep.sh, run_stall_rate.sh, run_prefix_single_sweep.sh, and any other run_*.sh
#                                      compile on the bench and have no sealed path: a sheet that runs one cannot be
#                                      sealed (exit 1), so a visit with a bench compile in it is never sent as sealed
# Any other ./<script> span or line (a check, a git command) is not a runner and builds nothing.
#
# WHAT IT PRINTS, at the end: the manifest's path relative to tools/ and its md5 as the sheet's preflight table row
# (the form sheet_md5_table.sh prints), and every runner line as the sheet runs it from the seal: each run_test.sh step
# as ./run_test.sh --download-only <binary> --expect-md5 <md5> --manifest-md5 <manifest md5> <its run options>, and each
# other runner's line with --manifest <manifest> --manifest-md5 <manifest md5> (check_suite_audits.sh --sheet refuses a
# bench runner line that is neither).
#
# Exit: 0 every binary the visit downloads is sealed | 1 a build failed, the tree changed while sealing, a span names a
#       runner and is not consumed, or the sheet runs a runner with no sealed path
#       2 usage, an unreadable sheet, or a tree that cannot be sealed (uncommitted source or tools/, a seal of another
#         commit or compiler at --out, check_single_driver.sh failing)
#
# Bash 3.2 clean: no mapfile, no associative arrays.

set -u

TOOLS="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$TOOLS/.." && pwd)"
. "$TOOLS/lib_scope.sh" || { echo "seal_build: cannot source lib_scope.sh" >&2; exit 2; }
. "$TOOLS/lib_seal.sh" || { echo "seal_build: cannot source lib_seal.sh" >&2; exit 2; }

usage() {
    sed -n '/^# Usage/,/^#$/p' "${BASH_SOURCE[0]}" | sed '$d' | sed 's/^# \{0,1\}//' >&2
    exit 2
}

SHEET=""
OUT=""
CARDS=()
while [[ $# -gt 0 ]]; do
    case "$1" in
        --sheet) [[ -n "${2:-}" ]] || usage; SHEET="$2"; shift 2 ;;
        --out)   [[ -n "${2:-}" ]] || usage; OUT="$2"; shift 2 ;;
        --card)
            [[ "${2:-}" =~ ^[0-9A-Fa-f]{8}$ ]] || { echo "seal_build: --card needs a PSN of 8 hex digits; got '${2:-}'" >&2; exit 2; }
            CARDS+=("$(printf '%s' "$2" | tr 'a-f' 'A-F')"); shift 2 ;;
        --allow-dirty) export SEAL_ALLOW_DIRTY=1; shift ;;
        -h|--help) usage ;;
        *) echo "seal_build: unknown option $1" >&2; usage ;;
    esac
done
[[ -n "$SHEET" ]] || usage
[[ -r "$SHEET" ]] || { echo "seal_build: cannot read the sheet $SHEET" >&2; exit 2; }

if [[ -z "$OUT" ]]; then
    OUT="$TOOLS/logs/seal/$(git -C "$ROOT" rev-parse --short=7 HEAD 2>/dev/null || echo unknown)"
fi
mkdir -p "$OUT" && OUT="$(cd "$OUT" && pwd)" || { echo "seal_build: cannot make $OUT" >&2; exit 2; }
if ! seal_open "$OUT" "$ROOT"; then
    echo "seal_build: REFUSED -- $SEAL_WHY" >&2
    exit 2
fi
MANIFEST="$OUT/manifest.tsv"
MANIFEST_REL="${MANIFEST#"$TOOLS"/}"
echo "seal_build: sealing the visit of $SHEET into $OUT"
echo "seal_build: head ${SEAL_NOW_HEAD:0:7}, seal scope last changed at ${SEAL_NOW_SCOPE:0:7}, pnut-ts $SEAL_NOW_PNUT, dirty=$SEAL_NOW_DIRTY, gate=single-driver"

# --- The visit's items -------------------------------------------------------------------------------------------------
# One item per line, "<kind><TAB><text>": span (a `...` on a line outside a fence), fenced (a line inside a fence), or
# bare (a line outside a fence that still names a runner once its spans are taken out: prose, a bare table cell, an
# indented block, <code>, a ``...`` span or a span that runs onto the next line). A fence is opened by a line starting
# ``` or ~~~ (three or more) and closed by a line starting with the same mark at least as long. The first two spans of
# a preflight-table pin row ("| `<file>` | `<32 hex>` |") are its pin, never a step; any other span on it is read. <ROOT>
# is replaced.
RUNNER_RE='(run_[A-Za-z0-9_]+\.sh|seed_campaign\.sh|catalog_pass\.sh|\.spin2)'
ITEMS="$(LC_ALL=C awk -v runner="$RUNNER_RE" '
    /^# (DONE|\(WITHDRAWN)/ { exit }
    {
        if (match($0, /^[[:space:]]*(```+|~~~+)/)) {
            mark = substr($0, RSTART, RLENGTH); sub(/^[[:space:]]*/, "", mark)
            if (!fence) { fence = 1; fmark = mark; next }
            if (substr(mark, 1, 1) == substr(fmark, 1, 1) && length(mark) >= length(fmark)) { fence = 0; next }
        }
    }
    fence { print "fenced\t" $0; next }
    {
        line = $0; rest = ""; skip = 0
        if (line ~ /^\| `[^`]+` \| `[0-9a-f]+` \|/) skip = 2
        while (match(line, /`[^`]+`/)) {
            s = substr(line, RSTART + 1, RLENGTH - 2)
            pre = substr(line, 1, RSTART - 1)
            if (substr(pre, length(pre), 1) == "`" || substr(line, RSTART + RLENGTH, 1) == "`") {
                rest = rest " " pre "`" s "`"           # a ``...`` span: not a span this reader takes
            } else if (skip > 0) {
                skip--; rest = rest " " pre
            } else {
                print "span\t" s
                rest = rest " " pre
            }
            line = substr(line, RSTART + RLENGTH)
        }
        rest = rest " " line
        if (rest ~ runner) print "bare\t" $0
    }' "$SHEET" | sed "s|<ROOT>|$ROOT|g")"
COMPOUND_RE='(&&|\|\||;|\||>|<|\$\(|`)'

FAILED=0
UNSEALABLE=0
UNCONSUMED=0
SEALED_LINES=""     # one per runner line: "<the sheet's line>\t<the line the bench runs>", for the closing list
CARD_WORDS=()
for c in ${CARDS[@]+"${CARDS[@]}"}; do
    CARD_WORDS+=(--seal-card "$c")
done

# _drop <option taking a value> <words...>: the words without that option and its value, one per line
_drop() {
    local opt="$1" skip=0 w
    shift
    for w in "$@"; do
        if [[ $skip -eq 1 ]]; then skip=0; continue; fi
        if [[ "$w" == "$opt" ]]; then skip=1; continue; fi
        printf '%s\n' "$w"
    done
}

# _has <word> <words...>: true when the word is one of the words
_has() {
    local w="$1" x
    shift
    for x in "$@"; do [[ "$x" == "$w" ]] && return 0; done
    return 1
}

# _keep <words...>: ARGS_KEPT, the words without --manifest, --manifest-md5 and their values (a sealed line re-sealed).
# Every word is kept as it is: nothing here is split or expanded again.
_keep() {
    local w skip=0
    ARGS_KEPT=()
    for w in "$@"; do
        if [[ $skip -eq 1 ]]; then skip=0; continue; fi
        if [[ "$w" == --manifest || "$w" == --manifest-md5 ]]; then skip=1; continue; fi
        ARGS_KEPT+=("$w")
    done
}

_unconsumed() {   # _unconsumed <kind> <text> <why>
    echo ""
    echo "+ $2"
    echo "  NOT CONSUMED ($1): $3"
    UNCONSUMED=$((UNCONSUMED + 1))
}

while IFS="$(printf '\t')" read -r kind line; do
    [[ -n "$kind" ]] || continue
    if [[ "$kind" == bare ]]; then
        _unconsumed "$kind" "$line" "the line names a runner or a .spin2 file outside a \`...\` span or a fenced block, so no step of it can be read"
        continue
    fi
    printf '%s' "$line" | LC_ALL=C grep -qE "$RUNNER_RE" || continue     # names no runner: not ours to seal
    trimmed="$(printf '%s' "$line" | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')"
    if printf '%s' "$trimmed" | LC_ALL=C grep -qE "$COMPOUND_RE"; then
        _unconsumed "$kind" "$trimmed" "a compound command: only the first part could be sealed, and the rest would run on the bench as written"
        continue
    fi
    case "$trimmed" in
        ./*) ;;
        *) _unconsumed "$kind" "$trimmed" "it names a runner or a .spin2 file and is not a ./<runner> command (a cd, an assignment, or prose naming one)"; continue ;;
    esac
    # shellcheck disable=SC2206  # a sheet command is plain words (the compound check above refused the rest)
    set -f; words=($trimmed); set +f
    runner="${words[0]#./}"
    args=()
    [[ ${#words[@]} -gt 1 ]] && args=("${words[@]:1}")
    echo ""
    echo "+ $trimmed"
    case "$runner" in
        run_test.sh)
            if [[ ${#args[@]} -gt 0 && "${args[0]}" == --download-only ]]; then
                echo "  a download step: it names a sealed binary already"
                continue
            fi
            src=""
            [[ ${#args[@]} -gt 0 ]] && src="${args[0]}"
            if [[ "$src" != *.spin2 ]]; then
                _unconsumed "$kind" "$trimmed" "run_test.sh's first word is not a .spin2 source"
                continue
            fi
            [[ "$src" == /* ]] || src="$TOOLS/$src"
            build=()
            run=()
            i=1
            while [[ $i -lt ${#args[@]} ]]; do
                case "${args[$i]}" in
                    -D|--define) build+=(-D "${args[$((i + 1))]:-}"); i=$((i + 2)) ;;
                    --external|--stack-report) build+=("${args[$i]}"); i=$((i + 1)) ;;
                    -t|--silence) run+=("${args[$i]}" "${args[$((i + 1))]:-}"); i=$((i + 2)) ;;
                    -u|--usb-dump) run+=("${args[$i]}"); i=$((i + 1)) ;;
                    *) _unconsumed "$kind" "$trimmed" "run_test.sh option '${args[$i]}' is not one a sealed step can carry"; continue 2 ;;
                esac
            done
            # The formatter (SD_format_card.spin2) is built for a card by its bench build: -D FORMAT_EXPECT_CID and the
            # eight -D FORMAT_PSN_<position>_<digit> symbols. Without them the build formats whatever card is seated, so
            # the step is not sealed. In this tree, other programs that hold isp_format_utility carry their own card
            # gates; in a release tree (below), seal_add seals only the programs its tag lists, and of them none that
            # reaches isp_format_utility but the guarded SD_format_card.spin2.
            if [[ "$(_seal_lc "$(basename "$src")")" == sd_format_card.spin2 ]]; then
                fmt_missing=""
                _has FORMAT_EXPECT_CID ${build[@]+"${build[@]}"} || fmt_missing=" FORMAT_EXPECT_CID"
                for i in 0 1 2 3 4 5 6 7; do
                    printf '%s\n' ${build[@]+"${build[@]}"} | LC_ALL=C grep -qE "^FORMAT_PSN_${i}_[0-9A-Fa-f]$" || fmt_missing="$fmt_missing FORMAT_PSN_${i}_<digit>"
                done
                if [[ -n "$fmt_missing" ]]; then
                    _unconsumed "$kind" "$trimmed" "the program formats the card, and the step carries no card identity (-D$fmt_missing): its build would format whatever card is seated"
                    continue
                fi
            fi
            # A source in a release tree (tools/release_tree.sh) is built by that tree's own run_test.sh, so the include
            # paths are the release's, and its row carries the tree's content (tag, commit and edits).
            rt="$TOOLS/run_test.sh"
            content="-"
            # A source is named as it is on disk (seal_src_rel refuses another spelling, so rel is empty and seal_add says why),
            # and a release path is told by its lower-cased spelling.
            rel="$(seal_src_rel "$ROOT" "$src" 2>/dev/null)" || rel=""
            case "$(_seal_lc "$rel")" in
                "$(_seal_lc "${SEAL_RELEASE_TREES}")"?*)
                    # not in $(...): its refusal's reason is SEAL_WHY, which a subshell would keep to itself
                    if ! seal_release_content "$ROOT" "$rel"; then
                        echo "  NOT SEALED: $SEAL_WHY"
                        FAILED=$((FAILED + 1))
                        continue
                    fi
                    content="$SEAL_REL_CONTENT"
                    rtree="${rel#"${SEAL_RELEASE_TREES}"}"
                    rt="$ROOT/${SEAL_RELEASE_TREES}${rtree%%/*}/tools/run_test.sh" ;;
            esac
            if seal_add "$OUT" "$ROOT" "$rt" "$src" "$content" ${build[@]+"${build[@]}"}; then
                rel="$(seal_src_rel "$ROOT" "$src")"
                seal_find_words "$MANIFEST" "$rel" "${build[*]:-}" "$content"
                SEALED_LINES="${SEALED_LINES}${trimmed}"$'\t'"./run_test.sh --download-only ${SEAL_BIN#"$TOOLS"/} --expect-md5 $SEAL_MD5 --manifest-md5 @MANIFEST_MD5@${run[*]:+ ${run[*]}}"$'\n'
            else
                echo "  NOT SEALED: $SEAL_WHY"
                FAILED=$((FAILED + 1))
            fi
            ;;
        run_regression.sh)
            if _has --help ${args[@]+"${args[@]}"} || _has -h ${args[@]+"${args[@]}"} || _has --compile-only ${args[@]+"${args[@]}"}; then
                echo "  builds nothing on the bench"
                continue
            fi
            _keep ${args[@]+"${args[@]}"}
            rr=()
            while IFS= read -r w; do [[ -n "$w" ]] && rr+=("$w"); done < <(_drop --log ${ARGS_KEPT[@]+"${ARGS_KEPT[@]}"})
            ( cd "$TOOLS" && ./run_regression.sh ${rr[@]+"${rr[@]}"} --seal "$OUT" ${CARD_WORDS[@]+"${CARD_WORDS[@]}"} ) </dev/null 2>&1 \
                | grep -aE 'sealed|NOT SEALED|REFUS|Error|--seal:' | sed 's/^/  /'
            if [[ "${PIPESTATUS[0]}" -eq 0 ]]; then
                SEALED_LINES="${SEALED_LINES}${trimmed}"$'\t'"./run_regression.sh ${ARGS_KEPT[*]:-} --manifest $MANIFEST_REL --manifest-md5 @MANIFEST_MD5@"$'\n'
            else
                FAILED=$((FAILED + 1))
            fi
            ;;
        run_apparatus.sh)
            if _has --list ${args[@]+"${args[@]}"}; then
                echo "  builds nothing on the bench"
                continue
            fi
            _keep ${args[@]+"${args[@]}"}
            ra=()
            for w in ${ARGS_KEPT[@]+"${ARGS_KEPT[@]}"}; do
                [[ "$w" == --build-only || "$w" == --compile-only ]] || ra+=("$w")
            done
            ( cd "$TOOLS" && ./run_apparatus.sh ${ra[@]+"${ra[@]}"} --seal "$OUT" ) </dev/null 2>&1 \
                | grep -aE 'sealed|NOT SEALED|REFUS|COMPILE FAILED|run_apparatus:' | sed 's/^/  /'
            if [[ "${PIPESTATUS[0]}" -eq 0 ]]; then
                SEALED_LINES="${SEALED_LINES}${trimmed}"$'\t'"./run_apparatus.sh${ra[*]:+ ${ra[*]}} --manifest $MANIFEST_REL --manifest-md5 @MANIFEST_MD5@"$'\n'
            else
                FAILED=$((FAILED + 1))
            fi
            ;;
        seed_campaign.sh)
            if _has --summary ${args[@]+"${args[@]}"} || _has --selftest ${args[@]+"${args[@]}"} || _has --dry-run ${args[@]+"${args[@]}"}; then
                echo "  runs nothing on the bench"
                continue
            fi
            if [[ ${#CARDS[@]} -eq 0 ]]; then
                echo "  NOT SEALED: a campaign reformats the card between its pairs, so its formatter is sealed per card: give --card for each card it may run on"
                FAILED=$((FAILED + 1))
                continue
            fi
            _keep ${args[@]+"${args[@]}"}
            sc=()
            for w in ${ARGS_KEPT[@]+"${ARGS_KEPT[@]}"}; do
                [[ "$w" == --resume ]] || sc+=("$w")
            done
            ( cd "$TOOLS" && ./seed_campaign.sh ${sc[@]+"${sc[@]}"} --prebuild "$OUT" "${CARD_WORDS[@]}" ) </dev/null 2>&1 \
                | grep -aE 'sealed|NOT SEALED|REFUS|prebuild:' | sed 's/^/  /'
            if [[ "${PIPESTATUS[0]}" -eq 0 ]]; then
                SEALED_LINES="${SEALED_LINES}${trimmed}"$'\t'"./seed_campaign.sh${ARGS_KEPT[*]:+ ${ARGS_KEPT[*]}} --manifest $MANIFEST_REL --manifest-md5 @MANIFEST_MD5@"$'\n'
            else
                FAILED=$((FAILED + 1))
            fi
            ;;
        run_shipped_programs.sh)
            if _has --list ${args[@]+"${args[@]}"} || _has --self-test ${args[@]+"${args[@]}"} || _has --judge ${args[@]+"${args[@]}"}; then
                echo "  runs nothing on the bench"
                continue
            fi
            _keep ${args[@]+"${args[@]}"}
            sp=()
            for w in ${ARGS_KEPT[@]+"${ARGS_KEPT[@]}"}; do
                [[ "$w" == --card-is-scratch || "$w" == --build-only ]] || sp+=("$w")
            done
            ( cd "$TOOLS" && ./run_shipped_programs.sh ${sp[@]+"${sp[@]}"} --seal "$OUT" ) </dev/null 2>&1 \
                | grep -aE 'BUILT|FAIL|REFUS|Error' | sed 's/^/  /'
            if [[ "${PIPESTATUS[0]}" -eq 0 ]]; then
                SEALED_LINES="${SEALED_LINES}${trimmed}"$'\t'"./run_shipped_programs.sh${ARGS_KEPT[*]:+ ${ARGS_KEPT[*]}} --manifest $MANIFEST_REL --manifest-md5 @MANIFEST_MD5@"$'\n'
            else
                FAILED=$((FAILED + 1))
            fi
            ;;
        catalog_pass.sh)
            if _has --dry-run ${args[@]+"${args[@]}"} || _has --list-binaries ${args[@]+"${args[@]}"} || _has --write-md5-table ${args[@]+"${args[@]}"} \
                    || _has --identity-summary ${args[@]+"${args[@]}"}; then
                echo "  runs nothing on the bench"
                continue
            fi
            # The visit's PSN is its one argument that is not an option (its options take no value but --md5-table,
            # --position and --manifest/--manifest-md5, which are dropped); its seal is the fifteen programs, the formatter
            # for that PSN. An identity-pass line (--identity --position N) names no PSN: its seal is the census alone,
            # the same for every position.
            _keep ${args[@]+"${args[@]}"}
            psn=""
            skip=0
            for w in ${ARGS_KEPT[@]+"${ARGS_KEPT[@]}"}; do
                if [[ $skip -eq 1 ]]; then skip=0; continue; fi
                case "$w" in
                    --md5-table|--position) skip=1 ;;
                    -*) ;;
                    *) psn="$w" ;;
                esac
            done
            psn="${psn//\'/}"
            if _has --identity ${args[@]+"${args[@]}"}; then
                seal_what=(--identity)
            else
                seal_what=("$psn")
            fi
            ( cd "$TOOLS" && ./catalog_pass.sh --seal "$OUT" "${seal_what[@]}" ) </dev/null 2>&1 \
                | grep -aE 'sealed|NOT SEALED|REFUS|catalog_pass' | sed 's/^/  /'
            if [[ "${PIPESTATUS[0]}" -eq 0 ]]; then
                SEALED_LINES="${SEALED_LINES}${trimmed}"$'\t'"./catalog_pass.sh --manifest $MANIFEST_REL --manifest-md5 @MANIFEST_MD5@${ARGS_KEPT[*]:+ ${ARGS_KEPT[*]}}"$'\n'
            else
                FAILED=$((FAILED + 1))
            fi
            ;;
        run_*.sh)
            echo "  NOT SEALABLE: $runner compiles on the bench and has no sealed path"
            UNSEALABLE=$((UNSEALABLE + 1))
            ;;
        *)
            _unconsumed "$kind" "$trimmed" "it names a runner or a .spin2 file, and ./$runner is not a runner seal_build knows"
            ;;
    esac
done <<<"$ITEMS"

echo ""
if ! seal_close "$OUT" "$ROOT"; then
    echo "seal_build: REFUSED at the close -- $SEAL_WHY"
    FAILED=$((FAILED + 1))
fi
ROWS="$(_seal_rows "$MANIFEST" | grep -c . || true)"
MMD5="$(_seal_md5 "$MANIFEST")"
echo "seal_build: $ROWS binary(ies) in $MANIFEST"
echo ""
echo "The sheet's preflight row (from tools/, md5 -q of the manifest):"
echo "| \`$MANIFEST_REL\` | \`$MMD5\` |"
if [[ -n "$SEALED_LINES" ]]; then
    echo ""
    echo "Every runner line, as the sheet runs it from the seal:"
    while IFS="$(printf '\t')" read -r from to; do
        [[ -n "$from" ]] || continue
        echo "  $from"
        echo "    -> ${to//@MANIFEST_MD5@/$MMD5}"
    done <<<"$SEALED_LINES"
fi
echo ""
if [[ $UNCONSUMED -gt 0 ]]; then
    echo "seal_build: $UNCONSUMED span(s) or line(s) name a runner and were not consumed (above): the visit cannot be sent as sealed"
    exit 1
fi
if [[ $UNSEALABLE -gt 0 ]]; then
    echo "seal_build: $UNSEALABLE step(s) run a runner with no sealed path: this visit cannot be sent as sealed"
    exit 1
fi
if [[ $FAILED -gt 0 ]]; then
    echo "seal_build: $FAILED step(s) did not seal (above)"
    exit 1
fi
echo "seal_build: every binary the visit downloads is sealed"
exit 0
