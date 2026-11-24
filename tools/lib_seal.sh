#!/usr/bin/env bash
# lib_seal.sh -- the sealed binaries: the container builds every binary a bench visit runs, once, at the seal, and the
# bench downloads those binaries. The one program the bench still builds is run_regression.sh's restore write-back
# vehicle, whose content is the log of the suite that owed the sectors (run_regression.sh, SEALED BINARIES).
#
# A SEAL is a directory (tools/seal_build.sh makes one under tools/logs/seal/, which git ignores) holding the binaries
# and one manifest, manifest.tsv. The manifest's first line that begins "# seal " is its header:
#     # seal head=<40 hex> scope=<40 hex> pnut=<vX.Y.Z> dirty=<0|1> gate=<single-driver|none> made=<UTC time>
#   head    the commit the seal was built at
#   scope   the last commit that changed the seal scope (lib_scope.sh seal_scope_load: the source scope and tools/,
#           less tools/logs/), the source and the tools every row was built with
#   pnut    the compiler that built every row
#   dirty   1 when the seal scope held uncommitted, staged or untracked changes when the seal was opened (allowed only
#           with SEAL_ALLOW_DIRTY=1 in the environment, for a desk test): every bench reader refuses such a seal
#   gate    single-driver when tools/check_single_driver.sh passed on the tree as the seal was opened (every target links
#           exactly one driver): every bench reader requires it
# Every other line that begins "#" is a comment. Each remaining line is one binary, six tab-separated fields:
#   file      the binary, relative to the seal directory: <NNNN>/<program>.bin, the program's own basename kept, so the
#             transcript names the program as a build beside its source would
#   md5       its md5, 32 lower-case hex digits
#   clock_hz  the clock run_test.sh records on its BUILD line for this binary, as run_test.sh --build-only read it at
#             the seal: the clock a clock symbol asked for, or with none, the build listing's CLKFREQ
#   defines   the -D symbols it was built with, comma separated in the order run_test.sh gave the compiler; "-" for none
#   src       its source, relative to the project root: a file in the seal scope, or for a seeded-fault build a file in
#             tools/logs/seed/<tree>/
#   content   what else decides the build: "-" for a source of the tree itself; seed=<edit>,<edit>... for a source in a
#             seeded-fault tree, naming the edits that tree carries (their text is tools/seed_fault_expected.json, in the
#             seal scope)
# A row is found by its src, its defines as a set (order is not part of a build) and its content (seal_find), or by its
# file (seal_row_of_file).
#
# THE CHAIN FROM THE SHEET TO THE P2. The run sheet holds the manifest's md5 (its preflight table, and on every bench
# command as --manifest-md5); every bench reader holds the manifest to it and to the tree (seal_bench_check, the one
# check, run by run_test.sh --download-only and by every runner's --manifest); the manifest holds each binary's md5; and
# run_test.sh compares the binary it downloads with its row and with --expect-md5 before the download.
#
# Rows are added by seal_add, which builds through run_test.sh --build-only (the one compile command, so a sealed
# binary is the build a bench compile would have made), uncached (USE_CACHE=0 CACHE_VERIFY=0: nothing is reused, so a
# bad cache entry cannot reach a seal). A build the manifest holds is not built again, once its binary is found at the
# row's md5. The tree is checked again after every build, before its row is written, and when a sealing command ends
# (seal_close): an edit made while sealing refuses the row, or the command.
#
# Sourced, not run, by callers with and without set -e. Bash 3.2 clean (macOS /bin/bash): no mapfile, no associative
# arrays.
#
#   seal_symbols <words>         the -D symbols a run_test.sh build of these words carries, comma separated: each
#                                word after -D or --define, SD_PINS_EXTERNAL for --external, SD_INCLUDE_STACK_REPORT for
#                                --stack-report (run_test.sh's own translations); other words are ignored. A word after
#                                -D that is not a plain symbol (FOO=1) is refused: 1 with SEAL_WHY, nothing printed
#   seal_key <symbols>           the symbols as a set: sorted, unique, comma separated
#   seal_src_rel <root> <path>   the path relative to the root, its directory resolved; refused (1) outside the root
#   seal_read_header <manifest>  sets SEAL_HEAD SEAL_SCOPE SEAL_PNUT SEAL_DIRTY SEAL_GATE SEAL_MADE; 1 when none
#   seal_find <manifest> <src> <symbols> [<content>]
#   seal_find_words <manifest> <src> <words> [<content>]
#                                seal_find for a caller's run_test.sh build words; 4 when a define is not a symbol
#   seal_row_of_file <manifest> <file>
#                                set SEAL_FILE SEAL_BIN (the binary's absolute path) SEAL_MD5 SEAL_CLOCK SEAL_DEFINES
#                                (comma separated, empty for none) SEAL_SRC SEAL_CONTENT; 0 one row, 1 none, 2 more
#                                than one, 3 a row that is malformed (SEAL_WHY says how)
#   seal_bench_check <manifest> <root> <manifest md5>
#                                the bench's one check of a seal before anything downloads: the manifest's md5 is the
#                                one given (the sheet's), a header with dirty=0 and gate=single-driver, a scope commit
#                                that is the seal scope's last commit in the tree now, and the seal scope clean in the
#                                working tree (nothing modified, staged or untracked). 0 good; 1 with SEAL_WHY
#   seal_open <dir> <root>       makes the seal directory and its header, after check_single_driver.sh passes, or checks
#                                an existing header is this tree's state; refuses a dirty tree unless SEAL_ALLOW_DIRTY=1.
#                                0 good; 1 with SEAL_WHY
#   seal_add <dir> <root> <run_test.sh> <src> <content> [<words>...]
#                                builds <src> with <words> through the given run_test.sh --build-only and appends its
#                                row; 0 sealed (or already sealed), 1 refused (SEAL_WHY): the build failed, the source is
#                                outside the seal scope, a define is not a symbol, the held row's binary is missing or not
#                                its md5, or the tree changed while sealing
#   seal_close <dir> <root>      at the end of a sealing command: the tree is still the header's state. 0 good; 1 with
#                                SEAL_WHY

_seal_md5() {   # _seal_md5 <file> -- 32 hex digits (md5sum on Linux, md5 -q on macOS)
    if command -v md5sum >/dev/null 2>&1; then md5sum "$1" 2>/dev/null | cut -c1-32; else md5 -q "$1" 2>/dev/null; fi
}

seal_symbols() {
    local w prev="" out=""
    for w in $1; do
        if [[ "$prev" == "-D" || "$prev" == "--define" ]]; then
            if [[ ! "$w" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]]; then
                SEAL_WHY="-D $w is not a plain symbol (pnut-ts -D takes a name, no value): refused, not dropped"
                return 1
            fi
            out="${out}${out:+,}$w"
        else
            case "$w" in
                --external)     out="${out}${out:+,}SD_PINS_EXTERNAL" ;;
                --stack-report) out="${out}${out:+,}SD_INCLUDE_STACK_REPORT" ;;
                -D?*|--define=*)
                    SEAL_WHY="$w is a define form a seal does not read (-D and its symbol joined, or a value): pass -D <symbol>"
                    return 1 ;;
            esac
        fi
        prev="$w"
    done
    if [[ "$prev" == "-D" || "$prev" == "--define" ]]; then
        SEAL_WHY="$prev is given no symbol"
        return 1
    fi
    printf '%s' "$out"
}

# The set of a comma list, in awk so that seal_find's reading of a row and seal_key's reading of a caller's words are
# one function.
SEAL_SET_AWK='
function seal_set(d,   n, a, i, j, t, s) {
    if (d == "-" || d == "") return ""
    n = split(d, a, ",")
    for (i = 2; i <= n; i++) { t = a[i]; for (j = i - 1; j >= 1 && a[j] > t; j--) a[j + 1] = a[j]; a[j + 1] = t }
    s = ""
    for (i = 1; i <= n; i++) if (a[i] != "" && (i == 1 || a[i] != a[i - 1])) s = s (s == "" ? "" : ",") a[i]
    return s
}'

seal_key() {
    LC_ALL=C awk -v d="$1" "$SEAL_SET_AWK"' BEGIN { printf "%s", seal_set(d) }'
}

seal_src_rel() {
    local root="$1" path="$2" dir abs
    dir="$(cd "$(dirname "$path")" 2>/dev/null && pwd)" || return 1
    abs="$dir/$(basename "$path")"
    case "$abs" in
        "$root"/*) printf '%s' "${abs#"$root"/}" ;;
        *) return 1 ;;
    esac
}

seal_read_header() {
    local line re='^# seal head=([0-9a-f]{40}) scope=([0-9a-f]{40}) pnut=([^ ]+) dirty=([01]) gate=([a-z-]+) made=([^ ]+)$'
    SEAL_HEAD=""; SEAL_SCOPE=""; SEAL_PNUT=""; SEAL_DIRTY=""; SEAL_GATE=""; SEAL_MADE=""
    [[ -r "$1" ]] || return 1
    line="$(LC_ALL=C grep -a -m1 '^# seal ' "$1" 2>/dev/null)"
    line="${line%$'\r'}"
    [[ "$line" =~ $re ]] || return 1
    SEAL_HEAD="${BASH_REMATCH[1]}"; SEAL_SCOPE="${BASH_REMATCH[2]}"; SEAL_PNUT="${BASH_REMATCH[3]}"
    SEAL_DIRTY="${BASH_REMATCH[4]}"; SEAL_GATE="${BASH_REMATCH[5]}"; SEAL_MADE="${BASH_REMATCH[6]}"
    return 0
}

# _seal_take <manifest> <rows>: the one row the lookup found, into the SEAL_ variables, checked field by field.
_seal_take() {
    local m="$1" rows="$2" n f5
    SEAL_FILE=""; SEAL_BIN=""; SEAL_MD5=""; SEAL_CLOCK=""; SEAL_DEFINES=""; SEAL_SRC=""; SEAL_CONTENT=""; SEAL_WHY=""
    n="$(printf '%s' "$rows" | grep -c . || true)"
    if [[ "$n" -eq 0 ]]; then SEAL_WHY="no row"; return 1; fi
    if [[ "$n" -gt 1 ]]; then SEAL_WHY="$n rows"; return 2; fi
    IFS=$'\t' read -r SEAL_FILE SEAL_MD5 SEAL_CLOCK SEAL_DEFINES SEAL_SRC SEAL_CONTENT f5 <<< "$rows"
    if [[ -n "$f5" || -z "$SEAL_CONTENT" ]]; then SEAL_WHY="the row does not hold six fields"; return 3; fi
    if [[ ! "$SEAL_FILE" =~ ^[0-9]{4}/[A-Za-z0-9_.-]+\.bin$ ]]; then SEAL_WHY="file [$SEAL_FILE] is not <NNNN>/<program>.bin"; return 3; fi
    if [[ ! "$SEAL_MD5" =~ ^[0-9a-f]{32}$ ]]; then SEAL_WHY="md5 [$SEAL_MD5] is not 32 hex digits"; return 3; fi
    if [[ ! "$SEAL_CLOCK" =~ ^[0-9]+$ ]]; then SEAL_WHY="clock_hz [$SEAL_CLOCK] is not a number"; return 3; fi
    [[ "$SEAL_DEFINES" == "-" ]] && SEAL_DEFINES=""
    if [[ -n "$SEAL_DEFINES" && ! "$SEAL_DEFINES" =~ ^[A-Za-z_][A-Za-z0-9_]*(,[A-Za-z_][A-Za-z0-9_]*)*$ ]]; then
        SEAL_WHY="defines [$SEAL_DEFINES] is not a comma list of symbols"; return 3
    fi
    SEAL_BIN="$(cd "$(dirname "$m")" && pwd)/$SEAL_FILE"
    return 0
}

_seal_rows() {   # _seal_rows <manifest>: the row lines, comments dropped, carriage returns cut
    LC_ALL=C awk '{ sub(/\r$/, "") } /^#/ || /^[[:space:]]*$/ { next } { print }' "$1" 2>/dev/null
}

seal_find() {
    local m="$1" src="$2" key content="${4:--}" rows
    key="$(seal_key "$3")"
    rows="$(_seal_rows "$m" | LC_ALL=C awk -F '\t' -v src="$src" -v key="$key" -v content="$content" \
        "$SEAL_SET_AWK"' $5 == src && seal_set($4) == key && $6 == content { print }')"
    _seal_take "$m" "$rows"
}

# seal_find_words <manifest> <src> <words> [<content>]: seal_find for the run_test.sh build words a caller would pass
# (-D, --define, --external, --stack-report); a word after -D that is not a symbol finds nothing (4, SEAL_WHY), never
# the row of the set without it.
seal_find_words() {
    local syms
    seal_symbols "$3" >/dev/null || return 4
    syms="$(seal_symbols "$3")"
    seal_find "$1" "$2" "$syms" "${4:--}"
}

seal_row_of_file() {
    local rows
    rows="$(_seal_rows "$1" | LC_ALL=C awk -F '\t' -v f="$2" '$1 == f { print }')"
    _seal_take "$1" "$rows"
}

# _seal_tree_state <root> [nopnut]: the tree's state now, as a header records it: SEAL_NOW_HEAD, SEAL_NOW_SCOPE,
# SEAL_NOW_PNUT (left empty with nopnut), SEAL_NOW_DIRTY (1 when the seal scope holds a modified, staged or untracked
# path), SEAL_NOW_DIRT (the first such paths). 1 with SEAL_WHY when git or the scope cannot be read.
_seal_tree_state() {
    local root="$1" want_pnut="${2:-pnut}"
    SEAL_NOW_HEAD=""; SEAL_NOW_SCOPE=""; SEAL_NOW_PNUT=""; SEAL_NOW_DIRTY=""; SEAL_NOW_DIRT=""
    if ! declare -F seal_scope_load >/dev/null; then
        . "$root/tools/lib_scope.sh" || { SEAL_WHY="cannot source lib_scope.sh"; return 1; }
    fi
    seal_scope_load "$root" || { SEAL_WHY="the seal scope cannot be read"; return 1; }
    SEAL_NOW_HEAD="$(git -C "$root" rev-parse HEAD 2>/dev/null)"
    SEAL_NOW_SCOPE="$(git -C "$root" log -1 --format=%H -- "${SEAL_PATHS[@]}" 2>/dev/null)"
    if [[ ! "$SEAL_NOW_HEAD" =~ ^[0-9a-f]{40}$ || ! "$SEAL_NOW_SCOPE" =~ ^[0-9a-f]{40}$ ]]; then
        SEAL_WHY="git cannot name the commit or the seal scope's last commit"; return 1
    fi
    # A git status that fails says nothing about the tree: it is a refusal, never read as clean.
    local status_out
    if ! status_out="$(git -C "$root" status --porcelain --untracked-files=all -- "${SEAL_PATHS[@]}" 2>/dev/null)"; then
        SEAL_WHY="git status failed on the seal scope (run it by hand to see why): the tree cannot be shown clean"
        return 1
    fi
    SEAL_NOW_DIRT="$(printf '%s\n' "$status_out" | grep -v '^$' | head -3 | tr '\n' ' ')"
    SEAL_NOW_DIRTY=0
    [[ -n "$SEAL_NOW_DIRT" ]] && SEAL_NOW_DIRTY=1
    # The compiler's version is read only where a seal is made; the bench check never starts pnut-ts.
    [[ "$want_pnut" == pnut ]] && SEAL_NOW_PNUT="$(pnut-ts --version 2>&1 | grep -m1 -oE 'v[0-9]+\.[0-9]+\.[0-9]+' || true)"
    return 0
}

seal_bench_check() {
    local m="$1" root="$2" want="${3:-}" have
    SEAL_WHY=""
    if [[ ! "$want" =~ ^[0-9a-fA-F]{32}$ ]]; then SEAL_WHY="no manifest md5 to hold $m to (--manifest-md5 <32 hex>, the sheet's)"; return 1; fi
    want="$(printf '%s' "$want" | tr 'A-F' 'a-f')"
    have="$(_seal_md5 "$m")"
    if [[ "$have" != "$want" ]]; then SEAL_WHY="$m has md5 ${have:-none (unreadable)}, and the sheet pins $want"; return 1; fi
    if ! seal_read_header "$m"; then SEAL_WHY="$m has no '# seal head=... scope=... pnut=... dirty=... gate=... made=...' header"; return 1; fi
    if [[ "$SEAL_DIRTY" != 0 ]]; then SEAL_WHY="$m was built from a tree with uncommitted changes (dirty=1): a desk seal, never run"; return 1; fi
    if [[ "$SEAL_GATE" != single-driver ]]; then SEAL_WHY="$m does not record the single-driver check (gate=$SEAL_GATE): it was not sealed by a sealing command"; return 1; fi
    _seal_tree_state "$root" nopnut || { SEAL_WHY="the tree cannot be read, so the seal cannot be held to it: $SEAL_WHY"; return 1; }
    if [[ "$SEAL_NOW_SCOPE" != "$SEAL_SCOPE" ]]; then
        SEAL_WHY="the seal was built from the seal scope as last changed at ${SEAL_SCOPE:0:7}, and the tree's last changed at ${SEAL_NOW_SCOPE:0:7}"
        return 1
    fi
    if [[ "$SEAL_NOW_DIRTY" != 0 ]]; then
        SEAL_WHY="the seal scope has uncommitted, staged or untracked changes in the tree (${SEAL_NOW_DIRT% }): the tree is not the one sealed"
        return 1
    fi
    return 0
}

seal_open() {
    local dir="$1" root="$2" m="$1/manifest.tsv" out
    SEAL_WHY=""
    _seal_tree_state "$root" || return 1
    [[ -n "$SEAL_NOW_PNUT" ]] || { SEAL_WHY="pnut-ts reports no version"; return 1; }
    if [[ "$SEAL_NOW_DIRTY" != 0 && "${SEAL_ALLOW_DIRTY:-0}" != 1 ]]; then
        SEAL_WHY="the seal scope has uncommitted, staged or untracked changes (${SEAL_NOW_DIRT% }): a seal is built from a commit"
        return 1
    fi
    if [[ -f "$m" ]]; then
        if ! seal_read_header "$m"; then SEAL_WHY="$m exists and has no seal header"; return 1; fi
        if [[ "$SEAL_HEAD" != "$SEAL_NOW_HEAD" || "$SEAL_SCOPE" != "$SEAL_NOW_SCOPE" || "$SEAL_PNUT" != "$SEAL_NOW_PNUT" || "$SEAL_DIRTY" != "$SEAL_NOW_DIRTY" ]]; then
            SEAL_WHY="$m was opened at head ${SEAL_HEAD:0:7}, pnut $SEAL_PNUT, dirty=$SEAL_DIRTY; the tree is now at ${SEAL_NOW_HEAD:0:7}, pnut $SEAL_NOW_PNUT, dirty=$SEAL_NOW_DIRTY"
            return 1
        fi
        return 0
    fi
    # Every target links exactly one driver: the gate's check, made on the tree being sealed and recorded in the header.
    if [[ ! -x "$root/tools/check_single_driver.sh" ]]; then
        SEAL_WHY="tools/check_single_driver.sh is not there to run: the seal cannot record its gate"
        return 1
    fi
    if ! out="$( cd "$root/tools" && ./check_single_driver.sh </dev/null 2>&1 )"; then
        SEAL_WHY="check_single_driver.sh failed (a target links more than one driver, or the check refused): $(printf '%s\n' "$out" | tail -2 | tr '\n' ' ')"
        return 1
    fi
    mkdir -p "$dir" || { SEAL_WHY="cannot make $dir"; return 1; }
    {
        echo "# seal head=$SEAL_NOW_HEAD scope=$SEAL_NOW_SCOPE pnut=$SEAL_NOW_PNUT dirty=$SEAL_NOW_DIRTY gate=single-driver made=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
        echo "# The sealed binaries of one bench visit (tools/lib_seal.sh). Tab separated:"
        echo "# file	md5	clock_hz	defines	src	content"
    } > "$m" || { SEAL_WHY="cannot write $m"; return 1; }
    return 0
}

# _seal_tree_unchanged <manifest> <root>: the tree is still the state its header records (head, scope, compiler, dirt).
_seal_tree_unchanged() {
    seal_read_header "$1" || { SEAL_WHY="$1 has no seal header"; return 1; }
    _seal_tree_state "$2" || return 1
    if [[ "$SEAL_NOW_HEAD" != "$SEAL_HEAD" || "$SEAL_NOW_SCOPE" != "$SEAL_SCOPE" || "$SEAL_NOW_PNUT" != "$SEAL_PNUT" || "$SEAL_NOW_DIRTY" != "$SEAL_DIRTY" ]]; then
        SEAL_WHY="the tree changed while sealing: the header records head ${SEAL_HEAD:0:7}, scope ${SEAL_SCOPE:0:7}, pnut $SEAL_PNUT, dirty=$SEAL_DIRTY; the tree is now head ${SEAL_NOW_HEAD:0:7}, scope ${SEAL_NOW_SCOPE:0:7}, pnut $SEAL_NOW_PNUT, dirty=$SEAL_NOW_DIRTY${SEAL_NOW_DIRT:+ (${SEAL_NOW_DIRT% })}"
        return 1
    fi
    # A seal opened on a clean tree must still be clean; one opened dirty (a desk seal) must hold the same dirt.
    return 0
}

seal_close() {
    SEAL_WHY=""
    _seal_tree_unchanged "$1/manifest.tsv" "$2"
}

# _seal_in_scope <src rel> <content>: the source is one a seal may hold: in the seal scope (and not in SEAL_GENERATED),
# or, for a seeded-fault row, in SEAL_SEED_TREES (both from lib_scope.sh, the scope's one owner).
_seal_in_scope() {
    local rel="$1" content="$2" p
    if [[ "$content" == seed=* ]]; then
        [[ "$rel" == "$SEAL_SEED_TREES"* ]] && return 0
        SEAL_WHY="$rel is a seeded-fault row's source outside $SEAL_SEED_TREES"
        return 1
    fi
    if [[ "$rel" == "$SEAL_GENERATED"* ]]; then SEAL_WHY="$rel is in $SEAL_GENERATED, which the seal scope excludes"; return 1; fi
    for p in "${SEAL_PATHS[@]}"; do
        case "$p" in :*) continue ;; esac
        [[ "$rel" == "${p%/}"/* ]] && return 0
    done
    SEAL_WHY="$rel is outside the seal scope (${SEAL_PATHS[*]}), so nothing holds its source to the seal's commit"
    return 1
}

seal_add() {
    local dir="$1" root="$2" rt="$3" src="$4" content="${5:--}" m="$1/manifest.tsv" words rel syms out rc path md5 clock defs
    local n file f b note
    shift 5
    words="$*"
    SEAL_WHY=""
    rel="$(seal_src_rel "$root" "$src")" || { SEAL_WHY="$src is not a file under $root"; return 1; }
    seal_symbols "$words" >/dev/null || return 1
    syms="$(seal_symbols "$words")"
    if ! declare -F seal_scope_load >/dev/null; then
        . "$root/tools/lib_scope.sh" || { SEAL_WHY="cannot source lib_scope.sh"; return 1; }
    fi
    seal_scope_load "$root" 2>/dev/null || { SEAL_WHY="the seal scope cannot be read"; return 1; }
    _seal_in_scope "$rel" "$content" || return 1
    if seal_find "$m" "$rel" "$syms" "$content"; then
        if [[ ! -f "$SEAL_BIN" || "$(_seal_md5 "$SEAL_BIN")" != "$SEAL_MD5" ]]; then
            SEAL_WHY="the seal holds a row for $rel, and its binary $SEAL_FILE is $([[ -f "$SEAL_BIN" ]] && echo "not the row's md5" || echo missing): the seal is damaged; make it again"
            return 1
        fi
        echo "  sealed already  $SEAL_FILE  $rel${syms:+  -D ${syms//,/ -D }}$([[ "$content" != - ]] && printf '  %s' "$content")"
        return 0
    elif [[ $? -ne 1 ]]; then
        SEAL_WHY="the manifest's row for $rel is unusable: $SEAL_WHY"
        return 1
    fi
    rc=0
    # shellcheck disable=SC2086  # the words are run_test.sh's own flag words
    out="$(USE_CACHE=0 CACHE_VERIFY=0 "$rt" "$src" --build-only $words </dev/null 2>&1)" || rc=$?
    if [[ $rc -ne 0 ]]; then
        SEAL_WHY="run_test.sh --build-only exit $rc for $rel: $(printf '%s\n' "$out" | grep -aE 'FAIL|REFUSED|[Ee]rror' | head -3 | tr '\n' ' ')"
        return 1
    fi
    path="$(printf '%s\n' "$out" | sed -n 's/^BUILD-ONLY: \(.*\) md5=[0-9a-f]\{32\}$/\1/p' | tail -1)"
    md5="$(printf '%s\n' "$out" | sed -n 's/^BUILD-ONLY: .* md5=\([0-9a-f]\{32\}\)$/\1/p' | tail -1)"
    clock="$(printf '%s\n' "$out" | sed -n 's/^BUILD-CLOCK: clock_hz=\([0-9][0-9]*\) defines=.*$/\1/p' | tail -1)"
    defs="$(printf '%s\n' "$out" | sed -n 's/^BUILD-CLOCK: clock_hz=[0-9][0-9]* defines=\([A-Za-z0-9_,]*\)$/\1/p' | tail -1)"
    # The note run_test.sh prints when a clock symbol and the listing disagree: a download prints none, so the seal does.
    note="$(printf '%s\n' "$out" | grep -a 'Note: *the clock symbol asks' | head -1 | tr -d '\033' | sed 's/\[[0-9;]*m//g; s/^ *//')"
    if [[ -z "$path" || -z "$md5" || -z "$clock" ]]; then
        SEAL_WHY="run_test.sh --build-only printed no BUILD-ONLY or BUILD-CLOCK line for $rel"
        return 1
    fi
    if [[ "$(seal_key "$defs")" != "$(seal_key "$syms")" ]]; then
        SEAL_WHY="$rel: run_test.sh built with defines [$defs], and the words asked for [$syms]"
        return 1
    fi
    # The tree must be the header's still: a change made during the build would put other source under this header.
    _seal_tree_unchanged "$m" "$root" || return 1
    # The next directory number past every one the seal holds, so a new binary never lands in another row's directory.
    n=0
    for f in "$dir"/[0-9][0-9][0-9][0-9]; do
        [[ -d "$f" ]] || continue
        b=$((10#$(basename "$f")))
        [[ $b -gt $n ]] && n=$b
    done
    n="$(printf '%04d' $((n + 1)))"
    file="$n/$(basename "$path")"
    mkdir -p "$dir/$n" && cp "$path" "$dir/$file" || { SEAL_WHY="cannot copy $path into $dir/$n"; return 1; }
    if [[ "$(_seal_md5 "$dir/$file")" != "$md5" ]]; then
        rm -rf "${dir:?}/$n"
        SEAL_WHY="$path changed between its build and its copy (md5 is no longer $md5)"
        return 1
    fi
    printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$file" "$md5" "$clock" "${defs:--}" "$rel" "$content" >> "$m" || { SEAL_WHY="cannot append to $m"; return 1; }
    echo "  sealed          $file  md5=$md5  clock_hz=$clock  $rel${defs:+  -D ${defs//,/ -D }}$([[ "$content" != - ]] && printf '  %s' "$content")"
    [[ -z "$note" ]] || echo "                  $note"
    return 0
}
