#!/usr/bin/env bash
#
# seal_build.sh -- the container's one command at a sheet's seal: build every binary the run sheet's visit downloads,
# into one seal (tools/lib_seal.sh), so the bench compiles nothing.
#
# Usage (from tools/, or by absolute path):
#   ./seal_build.sh --sheet FILE [--card PSN]... [--out DIR] [--allow-dirty]
#   ./seal_build.sh --check-lines --sheet FILE [--card PSN]... [--out DIR] [--allow-dirty]
#     --check-lines  read and classify every line of the visit as a seal would, and stop there: nothing is built, no seal
#                    is opened or made, and every refusal is printed, not only the first (CHECK-LINES, below)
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
#                                      --manifest-md5 dropped; --help and --compile-only lines build nothing). A
#                                      line that carries its own --seal is the container's sealing command, which
#                                      the sheet gate reads as no bench line: nothing of it is built into this seal.
#                                      A line that carries --seal-check is not consumed (a question, not a run)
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
# CHECK-LINES. With --check-lines the same reader runs over the same items, and each one that names a runner is printed
# as a record, tab separated, with its reason and its remedy on the two lines after it when it is refused:
#     ITEM<TAB><sheet line><TAB><class><TAB><OK|REFUSED|NEEDS-SEAL><TAB><the span or line>
#       tag: <the release tree's tag>          (a record of class release only, before its why line)
#       why: <the reason>
#       fix: <the edit or command that clears it>
# The classes: consumed (a step a seal reads, or a line that builds nothing), not-consumed (a runner named outside a span
# or a fenced line, a compound command, a command that is not ./<runner>, an option a sealed step cannot carry, a runner
# this reader does not know), formatter-symbols (the formatter without its card identity), source (what seal_add refuses
# before a build: the source's spelling, its place, a -D that is no symbol), release (a release-tree source: its tree's
# marker, the tree held to its tag, its program on the tag's sealable list, the formatter's guard), card (a line whose
# formatter is sealed per card, and no --card given: seed_campaign.sh always, run_regression.sh as its own --seal-check
# answers), compiler-pin and catalog-line (catalog_pass.sh --seal-check: the catalog's pinned compiler, and its
# arguments), no-sealed-path (a run_*.sh that compiles on the bench). Three records follow the lines, with "-" for the
# line: tree (the seal scope is clean and committed and pnut-ts answers: seal_tree_ready), seal-dir (a seal already at
# --out is this tree's) and gate (check_single_driver.sh, which compiles and so is judged only when a seal is opened:
# NEEDS-SEAL). A runner sealed by its own --seal (run_apparatus.sh, seed_campaign.sh, run_shipped_programs.sh) reads its
# options only then: its record is NEEDS-SEAL. The builds themselves, and the tree staying unchanged while they run, are
# the seal's.
#
# Exit: 0 every binary the visit downloads is sealed | 1 a build failed, the tree changed while sealing, a span names a
#       runner and is not consumed, or the sheet runs a runner with no sealed path
#       2 usage, an unreadable sheet, or a tree that cannot be sealed (uncommitted source or tools/, a seal of another
#         commit or compiler at --out, check_single_driver.sh failing)
#       with --check-lines: 0 no record is REFUSED | 1 at least one is | 2 usage or an unreadable sheet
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
CHECK_LINES=0
while [[ $# -gt 0 ]]; do
    case "$1" in
        --check-lines) CHECK_LINES=1; shift ;;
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
if [[ $CHECK_LINES -eq 1 ]]; then
    echo "seal_build --check-lines: the visit of $SHEET, read as a seal reads it; nothing is built and no seal is opened"
else
    mkdir -p "$OUT" && OUT="$(cd "$OUT" && pwd)" || { echo "seal_build: cannot make $OUT" >&2; exit 2; }
    if ! seal_open "$OUT" "$ROOT"; then
        echo "seal_build: REFUSED -- $SEAL_WHY" >&2
        exit 2
    fi
    echo "seal_build: sealing the visit of $SHEET into $OUT"
    echo "seal_build: head ${SEAL_NOW_HEAD:0:7}, seal scope last changed at ${SEAL_NOW_SCOPE:0:7}, pnut-ts $SEAL_NOW_PNUT, dirty=$SEAL_NOW_DIRTY, gate=single-driver"
fi
MANIFEST="$OUT/manifest.tsv"
MANIFEST_REL="${MANIFEST#"$TOOLS"/}"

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
    fence { print "fenced\t" NR "\t" $0; next }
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
                print "span\t" NR "\t" s
                rest = rest " " pre
            }
            line = substr(line, RSTART + RLENGTH)
        }
        rest = rest " " line
        if (rest ~ runner) print "bare\t" NR "\t" $0
    }' "$SHEET" | sed "s|<ROOT>|$ROOT|g")"
COMPOUND_RE='(&&|\|\||;|\||>|<|\$\(|`)'

FAILED=0
UNSEALABLE=0
UNCONSUMED=0
CL_REFUSED=0        # --check-lines: the records printed REFUSED
LNO="-"             # the sheet line of the item being read
CL_TAG=""           # --check-lines: the tag of the release tree the item's source is in, for its record's tag line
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

# _item <class> <OK|REFUSED|NEEDS-SEAL> <text> [<why> [<fix>]]: one --check-lines record, for the sheet line LNO
_item() {
    printf 'ITEM\t%s\t%s\t%s\t%s\n' "$LNO" "$1" "$2" "$3"
    [[ "$1" != release || -z "$CL_TAG" ]] || printf '  tag: %s\n' "$CL_TAG"
    [[ -z "${4:-}" ]] || printf '  why: %s\n' "$4"
    [[ -z "${5:-}" ]] || printf '  fix: %s\n' "$5"
    [[ "$2" != REFUSED ]] || CL_REFUSED=$((CL_REFUSED + 1))
}

_unconsumed() {   # _unconsumed <kind> <text> <why> [<--check-lines remedy> [<--check-lines class>]]
    if [[ $CHECK_LINES -eq 1 ]]; then
        _item "${5:-not-consumed}" REFUSED "$2" "NOT CONSUMED ($1): $3" "${4:-write the step as one plain \`./<runner> <words>\` span or fenced line}"
        return 0
    fi
    echo ""
    echo "+ $2"
    echo "  NOT CONSUMED ($1): $3"
    UNCONSUMED=$((UNCONSUMED + 1))
}

# _says <text>: a line that builds nothing (a download step, a --list, a --dry-run): said, or its --check-lines record
_says() {
    if [[ $CHECK_LINES -eq 1 ]]; then _item consumed OK "$trimmed" "$1"; else echo "  $1"; fi
}

while IFS="$(printf '\t')" read -r kind LNO line; do
    [[ -n "$kind" ]] || continue
    CL_TAG=""
    if [[ "$kind" == bare ]]; then
        _unconsumed "$kind" "$line" "the line names a runner or a .spin2 file outside a \`...\` span or a fenced block, so no step of it can be read" \
            "put the command in a \`./<runner> <words>\` span or a fenced block; where the line is prose, name the step by its id and not the runner or the .spin2 file"
        continue
    fi
    printf '%s' "$line" | LC_ALL=C grep -qE "$RUNNER_RE" || continue     # names no runner: not ours to seal
    trimmed="$(printf '%s' "$line" | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')"
    if printf '%s' "$trimmed" | LC_ALL=C grep -qE "$COMPOUND_RE"; then
        _unconsumed "$kind" "$trimmed" "a compound command: only the first part could be sealed, and the rest would run on the bench as written" \
            "write each command as its own \`./<runner> <words>\` span or fenced line: no cd, &&, ;, pipe, redirect or \$(...)"
        continue
    fi
    case "$trimmed" in
        ./*) ;;
        *) _unconsumed "$kind" "$trimmed" "it names a runner or a .spin2 file and is not a ./<runner> command (a cd, an assignment, or prose naming one)" \
               "write the command as ./<runner> <words>, as it runs from tools/; where the span is prose, name the step by its id and not the runner or the .spin2 file"
           continue ;;
    esac
    # shellcheck disable=SC2206  # a sheet command is plain words (the compound check above refused the rest)
    set -f; words=($trimmed); set +f
    runner="${words[0]#./}"
    args=()
    [[ ${#words[@]} -gt 1 ]] && args=("${words[@]:1}")
    if [[ $CHECK_LINES -eq 0 ]]; then
        echo ""
        echo "+ $trimmed"
    fi
    case "$runner" in
        run_test.sh)
            if [[ ${#args[@]} -gt 0 && "${args[0]}" == --download-only ]]; then
                _says "a download step: it names a sealed binary already"
                continue
            fi
            src=""
            [[ ${#args[@]} -gt 0 ]] && src="${args[0]}"
            if [[ "$src" != *.spin2 ]]; then
                _unconsumed "$kind" "$trimmed" "run_test.sh's first word is not a .spin2 source" \
                    "write ./run_test.sh <source>.spin2 <options>, the source first"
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
                    -t|--silence|-p|--plug) run+=("${args[$i]}" "${args[$((i + 1))]:-}"); i=$((i + 2)) ;;
                    -u|--usb-dump) run+=("${args[$i]}"); i=$((i + 1)) ;;
                    *) _unconsumed "$kind" "$trimmed" "run_test.sh option '${args[$i]}' is not one a sealed step can carry" \
                           "a sealed step carries -D <symbol>, --external, --stack-report, -t <s>, --silence <s>, -p <PropPlug> and -u only: take the option off"
                       continue 2 ;;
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
                    _unconsumed "$kind" "$trimmed" "the program formats the card, and the step carries no card identity (-D$fmt_missing): its build would format whatever card is seated" \
                        "add -D FORMAT_EXPECT_CID and the eight -D FORMAT_PSN_<position>_<digit> symbols of the card's serial number (positions 0 to 7) to the step" \
                        formatter-symbols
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
            # A source that does not resolve (a release tree that is not made has no file to name) is still told as a
            # release source, by its path as the line writes it from tools/: its refusal is then the tree's, and names
            # the tag.
            if [[ -z "$rel" ]]; then
                rel="${src#"$ROOT"/}"
                rel="${rel#tools/../}"
                case "$(_seal_lc "$rel")" in
                    "$(_seal_lc "${SEAL_RELEASE_TREES}")"?*) ;;
                    *) rel="" ;;
                esac
            fi
            cl_class=source
            case "$(_seal_lc "$rel")" in
                "$(_seal_lc "${SEAL_RELEASE_TREES}")"?*)
                    cl_class=release
                    rtree="${rel#"${SEAL_RELEASE_TREES}"}"
                    case "$rel" in "${SEAL_RELEASE_TREES}"?*) CL_TAG="${rtree%%/*}" ;; esac
                    # not in $(...): its refusal's reason is SEAL_WHY, which a subshell would keep to itself
                    if ! seal_release_content "$ROOT" "$rel"; then
                        if [[ $CHECK_LINES -eq 1 ]]; then
                            _item release REFUSED "$trimmed" "NOT SEALED: $SEAL_WHY" "make the release tree, then read it: ./release_tree.sh ${rtree%%/*} (./release_tree.sh ${rtree%%/*} --check says whether it is made and current)"
                            continue
                        fi
                        echo "  NOT SEALED: $SEAL_WHY"
                        FAILED=$((FAILED + 1))
                        continue
                    fi
                    content="$SEAL_REL_CONTENT"
                    rt="$ROOT/${SEAL_RELEASE_TREES}${rtree%%/*}/tools/run_test.sh" ;;
            esac
            if [[ $CHECK_LINES -eq 1 ]]; then
                # what seal_add refuses before it builds, and no build
                if seal_add_check "$ROOT" "$rt" "$src" "$content" ${build[@]+"${build[@]}"}; then
                    _item "$cl_class" OK "$trimmed" "a seal builds $SEAL_ADD_REL${SEAL_ADD_SYMS:+ with -D ${SEAL_ADD_SYMS//,/ -D }}$([[ "$content" != - ]] && printf ' as %s' "$content")"
                elif [[ "$cl_class" == release ]]; then
                    _item release REFUSED "$trimmed" "NOT SEALED: $SEAL_WHY" "a release tree seals only a program on its tag's sealable list (tools/release_tree_edits.json), from a tree that ./release_tree.sh ${rtree%%/*} --check finds made and current: put the program on the list, remake the tree, or take the step off the sheet"
                else
                    _item source REFUSED "$trimmed" "NOT SEALED: $SEAL_WHY" "name a source of the seal scope (the source scope and tools/) as it is spelled on disk, and give each -D a plain symbol"
                fi
                continue
            fi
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
                _says "builds nothing on the bench"
                continue
            fi
            # A line with its own --seal is the container's sealing command, which the sheet gate reads as no bench line
            # (check_suite_audits.sh, SEALED LINES): it names its own seal, so nothing of it is built into this one, by
            # the seal and by --check-lines alike.
            if _has --seal ${args[@]+"${args[@]}"}; then
                _says "a container-side sealing command (its own --seal): no bench line, and nothing of it is built into this seal"
                continue
            fi
            # A --seal-check line asks a question of the container and is no run: run_regression.sh refuses it beside
            # the --seal a seal would add, so it is refused here, by the seal and by --check-lines alike.
            if _has --seal-check ${args[@]+"${args[@]}"}; then
                _unconsumed "$kind" "$trimmed" "the line carries --seal-check: it is the container's question about a line, not a step a seal builds for (run_regression.sh does not combine it with --seal)" \
                    "take the line out of the visit, or write the bench run it asks about, without --seal-check and --seal-card: the seal adds its own --seal and the cards given by --card"
                continue
            fi
            _keep ${args[@]+"${args[@]}"}
            rr=()
            while IFS= read -r w; do [[ -n "$w" ]] && rr+=("$w"); done < <(_drop --log ${ARGS_KEPT[@]+"${ARGS_KEPT[@]}"})
            if [[ $CHECK_LINES -eq 1 ]]; then
                # the runner's own answer for this invocation: its options, roster and selection are read as its --seal
                # reads them, and whether it formats a card it has no --seal-card for; it builds nothing
                cl_out="$( cd "$TOOLS" && ./run_regression.sh ${rr[@]+"${rr[@]}"} --seal-check ${CARD_WORDS[@]+"${CARD_WORDS[@]}"} </dev/null 2>&1 )"; cl_rc=$?
                cl_out="$(printf '%s\n' "$cl_out" | tr -d '\033' | sed 's/\[[0-9;]*m//g' | grep -aE 'seal-check|Error|REFUS' | tail -1 | sed 's/^ *//')"
                if [[ $cl_rc -eq 0 ]]; then
                    _item consumed OK "$trimmed" "${cl_out:-run_regression.sh --seal-check accepts the line}"
                elif [[ "$cl_out" == *"no --seal-card"* ]]; then
                    _item card REFUSED "$trimmed" "$cl_out" "give --card <PSN, 8 hex digits> for each card this line may format (the card seated when it runs), or add --no-reformat to the line if it must not format"
                else
                    _item not-consumed REFUSED "$trimmed" "run_regression.sh refuses the line (exit $cl_rc): ${cl_out:-no message}" "correct the line's options (./run_regression.sh --help lists them)"
                fi
                continue
            fi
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
                _says "builds nothing on the bench"
                continue
            fi
            _keep ${args[@]+"${args[@]}"}
            ra=()
            for w in ${ARGS_KEPT[@]+"${ARGS_KEPT[@]}"}; do
                [[ "$w" == --build-only || "$w" == --compile-only ]] || ra+=("$w")
            done
            if [[ $CHECK_LINES -eq 1 ]]; then
                _item consumed NEEDS-SEAL "$trimmed" "a seal runs ./run_apparatus.sh${ra[*]:+ ${ra[*]}} --seal <the seal>, which reads these options itself: they are judged at the seal"
                continue
            fi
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
                _says "runs nothing on the bench"
                continue
            fi
            if [[ ${#CARDS[@]} -eq 0 ]]; then
                if [[ $CHECK_LINES -eq 1 ]]; then
                    _item card REFUSED "$trimmed" "NOT SEALED: a campaign reformats the card between its pairs, so its formatter is sealed per card: give --card for each card it may run on" \
                        "give --card <PSN, 8 hex digits> for each card the campaign may run on"
                    continue
                fi
                echo "  NOT SEALED: a campaign reformats the card between its pairs, so its formatter is sealed per card: give --card for each card it may run on"
                FAILED=$((FAILED + 1))
                continue
            fi
            _keep ${args[@]+"${args[@]}"}
            sc=()
            for w in ${ARGS_KEPT[@]+"${ARGS_KEPT[@]}"}; do
                [[ "$w" == --resume ]] || sc+=("$w")
            done
            if [[ $CHECK_LINES -eq 1 ]]; then
                _item consumed NEEDS-SEAL "$trimmed" "a seal runs ./seed_campaign.sh${sc[*]:+ ${sc[*]}} --prebuild <the seal> for the card(s) ${CARDS[*]}, which reads these options itself: they are judged at the seal"
                continue
            fi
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
                _says "runs nothing on the bench"
                continue
            fi
            _keep ${args[@]+"${args[@]}"}
            sp=()
            for w in ${ARGS_KEPT[@]+"${ARGS_KEPT[@]}"}; do
                [[ "$w" == --card-is-scratch || "$w" == --build-only ]] || sp+=("$w")
            done
            if [[ $CHECK_LINES -eq 1 ]]; then
                _item consumed NEEDS-SEAL "$trimmed" "a seal runs ./run_shipped_programs.sh${sp[*]:+ ${sp[*]}} --seal <the seal>, which reads these options itself: they are judged at the seal"
                continue
            fi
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
                _says "runs nothing on the bench"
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
            if [[ $CHECK_LINES -eq 1 ]]; then
                # catalog_pass.sh's own refusals before it opens a seal: its arguments, and the catalog's pinned compiler
                cl_out="$( cd "$TOOLS" && ./catalog_pass.sh --seal-check "${seal_what[@]}" </dev/null 2>&1 )"; cl_rc=$?
                cl_out="$(printf '%s\n' "$cl_out" | grep -aE 'REFUSED|catalog_pass' | head -1)"
                if [[ $cl_rc -eq 0 ]]; then
                    _item consumed OK "$trimmed" "${cl_out:-catalog_pass.sh --seal-check accepts the line}"
                elif [[ "$cl_out" == *"pnut-ts must report"* ]]; then
                    _item compiler-pin REFUSED "$trimmed" "$cl_out" "install the compiler the catalog pins (PINNED_PNUT in tools/catalog_pass.sh; pnut-ts --version must report it) before anything is built, or move the pin with the catalog's known answers"
                else
                    _item catalog-line REFUSED "$trimmed" "catalog_pass.sh refuses the line (exit $cl_rc): ${cl_out:-no message}" "write the line as ./catalog_pass.sh [options] <PSN>, or ./catalog_pass.sh --identity --position <N>"
                fi
                continue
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
            if [[ $CHECK_LINES -eq 1 ]]; then
                _item no-sealed-path REFUSED "$trimmed" "NOT SEALABLE: $runner compiles on the bench and has no sealed path" \
                    "take the step off the sheet: a visit with a bench compile in it is never sent as sealed"
                continue
            fi
            echo "  NOT SEALABLE: $runner compiles on the bench and has no sealed path"
            UNSEALABLE=$((UNSEALABLE + 1))
            ;;
        *)
            _unconsumed "$kind" "$trimmed" "it names a runner or a .spin2 file, and ./$runner is not a runner seal_build knows" \
                "run the program through a runner a seal reads (./run_test.sh <source>.spin2 <options>), or take the span out of the visit"
            ;;
    esac
done <<<"$ITEMS"

# --check-lines ends here: the tree a seal needs, a seal already at --out, and the gate a new seal runs, as records
if [[ $CHECK_LINES -eq 1 ]]; then
    LNO="-"
    if seal_tree_ready "$ROOT"; then
        _item tree OK "head ${SEAL_NOW_HEAD:0:7}, seal scope last changed at ${SEAL_NOW_SCOPE:0:7}, pnut-ts $SEAL_NOW_PNUT, dirty=$SEAL_NOW_DIRTY"
        if [[ -f "$MANIFEST" ]]; then
            if seal_header_current "$MANIFEST"; then
                _item seal-dir OK "$MANIFEST is a seal of this tree: a seal adds to it"
            else
                _item seal-dir REFUSED "$MANIFEST" "$SEAL_WHY" "seal into another directory (--out DIR), or remove the old seal's directory yourself"
            fi
        else
            _item seal-dir OK "no seal at $OUT yet: a seal makes one"
        fi
    else
        _item tree REFUSED "the seal scope of $ROOT" "$SEAL_WHY" "as the reason says: uncommitted, staged or untracked files of the seal scope (the source scope and tools/, less tools/logs/) are committed first (git status --short lists them; a seal is built from a commit); a scope that cannot be read needs SOURCE_SHA_SCOPE in .claude/baton-flip.conf; a compiler that reports no version needs pnut-ts on PATH"
        _item seal-dir NEEDS-SEAL "$OUT" "a seal already there is held to the tree's state, which could not be read"
    fi
    _item gate NEEDS-SEAL "tools/check_single_driver.sh" "a new seal runs it first and records gate=single-driver; it compiles, so it is judged when the seal is opened"
    echo ""
    if [[ $CL_REFUSED -gt 0 ]]; then
        echo "seal_build --check-lines: $CL_REFUSED record(s) REFUSED (above): the visit cannot be sealed as it stands"
        exit 1
    fi
    echo "seal_build --check-lines: no record is REFUSED; the builds are the seal's"
    exit 0
fi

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
