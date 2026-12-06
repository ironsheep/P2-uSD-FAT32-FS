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
#             tools/logs/seed/<tree>/, or for a release build a file in tools/logs/release-trees/<tag>/
#   content   what else decides the build: "-" for a source of the tree itself; seed=<edit>,<edit>... for a source in a
#             seeded-fault tree, naming the edits that tree carries (their text is tools/seed_fault_expected.json, in the
#             seal scope); tag=<tag>@<8 hex>[,seed=<edit>,<edit>...] for a source in a release tree (tools/release_tree.sh),
#             naming the tag, the first 8 hex digits of the commit it names, and the edits that tree carries (their text is
#             tools/release_tree_edits.json, in the seal scope). The tree's marker, .release-tree, must name the same tag,
#             the same edits and the commit the tag names now, its edits_md5 must be the md5 of those edits' text now
#             (release_tree_edit.py --edits-md5), and its digest must be the digest of the tree's files now
#             (seal_tree_digest: every file of src/ but the build's .bin, .lst and .map, and the tree's run_test.sh and
#             lib_*.sh; a tree that holds a symbolic link, or a FILE directive that is not in the one form the seal reads
#             (a label, FILE, one double-quoted plain name, nothing else), or one whose name ends in .bin, .lst or .map in any
#             case, is not a plain file name, is not a regular file beside the including source, or is not the only file of
#             that name (in any case) under the source scope and tools/lib/, is refused: _seal_file_directive)
#             and the digest of the tree rebuilt from the commit (git archive of src/, this tree's run_test.sh and lib_*.sh,
#             the edits applied; release_tree.sh archives the same src/): the marker alone does not make a tree the tag's.
#             The commit the tag names is also pinned in tools/release_tree_edits.json (sealable.<tag>.commit): a tag moved
#             to another commit is refused at the tree's making, at the seal and at the bench. A source is named as it is on
#             disk (seal_src_rel refuses another spelling, which a case-insensitive file system would resolve to the same
#             file, and a symbolic link in any component, which would put another file under the name), and a path class
#             (tools/logs/, tools/logs/release-trees/) is decided on the lower-cased path; a row whose source is in a
#             release tree carries tag= content, and the bench refuses one that does not. The release trees' place is its
#             own (SEAL_RELEASE_TREES), so no seeded-fault tree under tools/logs/seed/ is ever taken for one, whatever its
#             name. seal_add and seal_bench_check hold every
#             such row to it, and seal_add also holds the tree's run_test.sh and lib_*.sh to this tree's and builds only with
#             the tree's own run_test.sh. A release tree seals only the programs its tag lists as sealable in
#             tools/release_tree_edits.json (every other path of the tree is refused, whatever it links), and its build's
#             .map must show exactly one driver (the check of check_single_driver.sh, made on that build's .map). A release
#             tree's formatter (the list's guarded program) is sealed only with the psn_guard edit, the card-identity
#             refusal of its bench build, in the tree and called before the first write of both format paths, and the
#             never-format card's constant, comparison and refusal in the code of the guard's object. A release tree's source
#             is never a seed= row: the edits a release tree carries name the tree, and a row of its sources carries tag=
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
#   seal_src_rel <root> <path>   the path relative to the root, its directory resolved; refused (1) outside the root,
#                                when a component is not spelled as the directory lists it or is a symbolic link, or when
#                                the directory's physical path is not the root's and the logical one's below it
#                                (_seal_canon_spelling). Printed, so a caller in $(...) loses SEAL_WHY:
#   seal_src_rel_set <root> <path>
#                                the same, called directly: sets SEAL_REL, and SEAL_WHY when it refuses (1)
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
#                                working tree (nothing modified, staged or untracked); and for every row of release-tree
#                                content (tag=...), the tree held to the tag by seal_release_check (marker, edits, edit
#                                text, commit, digest, the rebuild) and the row's source on the tag's sealable list.
#                                0 good; 1 with SEAL_WHY
#   seal_marker_load <marker>    reads a release tree's marker, which holds the lines tag=, sha=, edits=, edits_md5= and
#                                digest= once each and nothing else, each value well formed (lower-case hex). Sets
#                                SEAL_MK_TAG, SEAL_MK_SHA, SEAL_MK_EDITS, SEAL_MK_EDITS_MD5, SEAL_MK_DIGEST. 0 good;
#                                1 with SEAL_WHY
#   seal_tree_digest <tree>      prints the md5 of the list "<path><TAB><md5>" (sorted, one line per file) of the tree's
#                                src/ (every file but the build's *.bin, *.lst and *.map) and its tools/run_test.sh and
#                                tools/lib_*.sh; 1 when the tree has no src/. It skips a build's files by suffix in lower
#                                case only (a file X.BIN is read, which is more than a skip would read)
#   seal_release_check <root> <content> [live]
#                                a release row's content is well formed, and the tree it names (tools/logs/release-trees/
#                                <tag>/ under the root) carries a marker with that tag, those edits and the 40-hex
#                                commit the tag names now, whose first 8 digits the content gives, an edits_md5 that is the
#                                md5 of those edits' text now, and a digest that is the tree's digest now and the digest of
#                                the tree rebuilt from the commit. With live (a sealing command), the tree's run_test.sh
#                                and lib_*.sh must also be this tree's. Sets SEAL_REL_TAG, SEAL_REL_SHA8, SEAL_REL_EDITS.
#                                0 good; 1 with SEAL_WHY
#   seal_release_content <root> <rel>
#                                sets SEAL_REL_CONTENT to the content a row of the release-tree source <rel> carries, read
#                                from its tree's marker; 1 when <rel> is not in a release tree or its tree has no usable
#                                marker (SEAL_WHY)
#   seal_open <dir> <root>       makes the seal directory and its header, after check_single_driver.sh passes, or checks
#                                an existing header is this tree's state; refuses a dirty tree unless SEAL_ALLOW_DIRTY=1.
#                                0 good; 1 with SEAL_WHY
#   seal_tree_ready <root>       seal_open's reading of the tree, with nothing made: the seal scope and the commits can
#                                be read, pnut-ts reports a version, and the seal scope is clean (or SEAL_ALLOW_DIRTY=1).
#                                Sets the SEAL_NOW_ variables. 0 good; 1 with SEAL_WHY
#   seal_header_current <manifest>
#                                after seal_tree_ready: the manifest's header is the tree's state now (head, scope,
#                                compiler, dirt). 0 good; 1 with SEAL_WHY
#   seal_add_check <root> <run_test.sh> <src> <content> [<words>...]
#                                everything seal_add refuses before it builds, with nothing built or written: the source's
#                                spelling, the words' symbols, the source's place (the seal scope, a seeded-fault tree, a
#                                release tree held to its tag, its program on the tag's sealable list, the formatter's
#                                guard), and for a release row the tree's own run_test.sh and the formatter's
#                                FORMAT_EXPECT_CID. Sets SEAL_ADD_REL and SEAL_ADD_SYMS. 0 good; 1 with SEAL_WHY
#   seal_add <dir> <root> <run_test.sh> <src> <content> [<words>...]
#                                builds <src> with <words> through the given run_test.sh --build-only and appends its
#                                row; 0 sealed (or already sealed), 1 refused (SEAL_WHY): the build failed, the source is
#                                outside the seal scope, a define is not a symbol, the held row's binary is missing or not
#                                its md5, or the tree changed while sealing; a release row (tag=...) is also refused when
#                                <run_test.sh> is not the tree's own tools/run_test.sh, when a release formatter's words
#                                lack FORMAT_EXPECT_CID, when the source is not on its tag's sealable list, when the
#                                release tree's files are not its marker's digest (or not the rebuilt tree's) before or
#                                after the build, or when a second compile of the build with --map makes another image than
#                                the build's or shows other than one driver (the .map is made beside the source and removed
#                                however the compile ends)
#   seal_close <dir> <root>      at the end of a sealing command: the tree is still the header's state. 0 good; 1 with
#                                SEAL_WHY

# $TMO, the one definition of the compile timeout (lib_timeout.sh, beside this file), for the second compile's watchdog; a
# caller that has sourced it already keeps its own
if [[ -z "${TMO_KIND:-}" ]]; then
    TMO=""
    # shellcheck source=/dev/null
    . "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib_timeout.sh" 2>/dev/null || TMO=""
fi

# _seal_interrupted <status>: an interrupted or terminated step (130, 143) ends the caller with that status, so that no
# sealing command goes on after an interrupt; any other status returns
_seal_interrupted() {
    case "$1" in
        130|143) exit "$1" ;;
    esac
    return 0
}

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

# _seal_lc <text>: the text in lower case (no ${x,,}: bash 3.2)
_seal_lc() {
    printf '%s' "$1" | tr '[:upper:]' '[:lower:]'
}

# _seal_dir_has <directory> <name>: 0 when the directory lists an entry spelled exactly <name>. The directory's own listing
# is matched by the shell's pathname expansion with the case of a name kept (nocaseglob off), the name's first letter or
# digit written as a bracket expression so that the word is a pattern, matched against each listed name, and not a name
# looked up (which a case-insensitive file system resolves whatever the case). No ls, so no ls environment (an alias, a
# quoting or colour setting) is read, and no listing is held in memory. 1 when there is no such entry; 2 when the name holds a
# character a pattern would read (* ? [ ] \) or no letter, digit or underscore to bracket
_seal_dir_has() {
    local parent="$1" comp="$2" i c pat="" got
    case "$comp" in
        *"*"*|*"?"*|*"["*|*"]"*|*"\\"*) return 2 ;;
    esac
    i=0
    while [[ $i -lt ${#comp} ]]; do
        c="${comp:$i:1}"
        case "$c" in
            [A-Za-z0-9_]) pat="${comp:0:$i}[$c]${comp:$((i + 1))}"; break ;;
        esac
        i=$((i + 1))
    done
    [[ -n "$pat" ]] || return 2
    got="$(
        set +f
        unset GLOBIGNORE
        shopt -u nocaseglob nullglob failglob dotglob extglob 2>/dev/null
        IFS=""
        # shellcheck disable=SC2206,SC2086  # the unquoted pattern is the point: it is expanded, never split
        m=("$parent"/$pat)
        [[ "${m[0]}" == "$parent/$comp" && ${#m[@]} -eq 1 ]] && printf 'yes'
    )"
    [[ "$got" == yes ]]
}

# _seal_canon_spelling <root> <rel>: 0 when every component of <rel> is an entry of its parent directory under exactly that
# spelling, and none is a symbolic link. A case-insensitive file system (the macOS host) resolves Logs/ to logs/, so a path
# spelled otherwise names the same file and passes every test of its spelling; a symbolic link puts another file, or
# another tree's, under a name that reads as its own. A source is named as the directory lists it and by real directories
# and files, or it is refused (1, with SEAL_WHY, which says whether the entry is not there or is spelled otherwise)
_seal_canon_spelling() {
    local parent="$1" rest="$2" comp whole="$2" rc
    while [[ -n "$rest" ]]; do
        comp="${rest%%/*}"
        if [[ "$rest" == */* ]]; then rest="${rest#*/}"; else rest=""; fi
        [[ -n "$comp" ]] || continue
        rc=0
        _seal_dir_has "$parent" "$comp" || rc=$?
        if [[ $rc -eq 2 ]]; then
            SEAL_WHY="$whole has a component [$comp] with a character a source name may not hold here (* ? [ ] \\) or no letter or digit: it is not read, so it is refused"
            return 1
        fi
        if [[ $rc -ne 0 ]]; then
            if [[ -e "$parent/$comp" || -L "$parent/$comp" ]]; then
                SEAL_WHY="$whole is not spelled as it is on disk: [$comp] is not an entry of ${parent#"$1"/} under that exact spelling, though another spelling of it resolves (a case-insensitive file system resolves another spelling to the same file, so a source is named as its directory lists it)"
            else
                SEAL_WHY="$whole does not exist: [$comp] is not an entry of ${parent#"$1"/}, under that spelling or any other"
            fi
            return 1
        fi
        if [[ -L "$parent/$comp" ]]; then
            SEAL_WHY="$whole has a symbolic link as a component ([$comp] in ${parent#"$1"/}): a source is named by its real directories and file, so that the name it is sealed under is the file that is built"
            return 1
        fi
        parent="$parent/$comp"
    done
    return 0
}

# seal_src_rel_set <root> <path>: SEAL_REL is the path relative to the root, its directory resolved; 1 with SEAL_WHY outside
# the root, when a component is not spelled as its directory lists it or is a symbolic link, or when the directory named
# reaches the file by a symbolic link (a .. after a link names a place the logical path does not: the physical directory of
# the path as given must be the physical directory of the logical one, and the root's physical path with the relative one)
seal_src_rel_set() {
    local root="$1" path="$2" dir pdir lpdir rootp abs reldir want
    SEAL_REL=""; SEAL_WHY=""
    if ! dir="$(cd "$(dirname "$path")" 2>/dev/null && pwd)"; then
        # a path that does not resolve may be a misspelled one: say so when its spelling is what is wrong
        case "$path" in
            "$root"/*) _seal_canon_spelling "$root" "${path#"$root"/}" || return 1 ;;
        esac
        SEAL_WHY="$path is not a file under $root"
        return 1
    fi
    abs="$dir/$(basename "$path")"
    case "$abs" in
        "$root"/*) ;;
        *) SEAL_WHY="$path is not a file under $root"; return 1 ;;
    esac
    SEAL_REL="${abs#"$root"/}"
    pdir="$(cd -P "$(dirname "$path")" 2>/dev/null && pwd)"
    lpdir="$(cd "$dir" 2>/dev/null && pwd -P)"
    rootp="$(cd "$root" 2>/dev/null && pwd -P)"
    reldir="$(dirname "$SEAL_REL")"
    want="$rootp"
    [[ "$reldir" == . ]] || want="$rootp/$reldir"
    if [[ -z "$pdir" || "$pdir" != "$lpdir" || "$lpdir" != "$want" ]]; then
        SEAL_WHY="$path does not name the directory it reads as: its real directory is [${pdir:-unreadable}], and the path as written would be [$want] (a symbolic link, or a .. after one): a source is named by its real path"
        SEAL_REL=""
        return 1
    fi
    if ! _seal_canon_spelling "$root" "$SEAL_REL"; then SEAL_REL=""; return 1; fi
    return 0
}

seal_src_rel() {
    seal_src_rel_set "$1" "$2" || return 1
    printf '%s' "$SEAL_REL"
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

# _seal_marker_field <marker> <name>: the value of the marker's line "<name>=<value>" (seal_marker_load has found one)
_seal_marker_field() {
    sed -n "s/^$2=//p" "$1" 2>/dev/null | head -1 | tr -d '\r'
}

seal_marker_load() {
    local marker="$1" shape
    SEAL_MK_TAG=""; SEAL_MK_SHA=""; SEAL_MK_EDITS=""; SEAL_MK_EDITS_MD5=""; SEAL_MK_DIGEST=""
    if [[ ! -f "$marker" ]]; then SEAL_WHY="$marker is not there"; return 1; fi
    # counts of the five lines and of every other line: "tag sha edits edits_md5 digest other"
    shape="$(LC_ALL=C awk '
        { sub(/\r$/, "") }
        /^tag=/ { t++; next }
        /^sha=/ { s++; next }
        /^edits=/ { e++; next }
        /^edits_md5=/ { m++; next }
        /^digest=/ { d++; next }
        { o++ }
        END { printf "%d %d %d %d %d %d", t, s, e, m, d, o }' "$marker" 2>/dev/null)"
    if [[ "$shape" != "1 1 1 1 1 0" ]]; then
        SEAL_WHY="$marker is not a release-tree marker: it holds tag= sha= edits= edits_md5= digest= lines [$shape] where 1 1 1 1 1 and no other line are asked (cut short, repeated or foreign lines)"
        return 1
    fi
    SEAL_MK_TAG="$(_seal_marker_field "$marker" tag)"; SEAL_MK_SHA="$(_seal_marker_field "$marker" sha)"
    SEAL_MK_EDITS="$(_seal_marker_field "$marker" edits)"; SEAL_MK_EDITS_MD5="$(_seal_marker_field "$marker" edits_md5)"
    SEAL_MK_DIGEST="$(_seal_marker_field "$marker" digest)"
    if [[ ! "$SEAL_MK_TAG" =~ ^[A-Za-z0-9_-][A-Za-z0-9._-]*$ || ! "$SEAL_MK_SHA" =~ ^[0-9a-f]{40}$ || ! "$SEAL_MK_DIGEST" =~ ^[0-9a-f]{32}$ \
            || ! "$SEAL_MK_EDITS_MD5" =~ ^[0-9a-f]{32}$ || ! "$SEAL_MK_EDITS" =~ ^([A-Za-z0-9_.-]+(,[A-Za-z0-9_.-]+)*)?$ ]]; then
        SEAL_WHY="$marker has a value that is not well formed (tag [$SEAL_MK_TAG], sha [$SEAL_MK_SHA], edits [$SEAL_MK_EDITS], edits_md5 [$SEAL_MK_EDITS_MD5], digest [$SEAL_MK_DIGEST]; the hex digits are lower case)"
        SEAL_MK_TAG=""; SEAL_MK_SHA=""; SEAL_MK_EDITS=""; SEAL_MK_EDITS_MD5=""; SEAL_MK_DIGEST=""
        return 1
    fi
    return 0
}

# The suffixes of the files the digest does not read: a build leaves its .bin, .lst and (a seal's second compile) .map beside
# the source. _seal_tree_list excludes exactly these (case-sensitively, as find -name does) and _seal_file_name_rule refuses a
# FILE name that ends in one (in any case, because a case-insensitive file system resolves another case to the same file)
_SEAL_DIGEST_SKIP="bin lst map"

# THE FILE DIRECTIVE. pnut-ts (PNut-TS v1.55.x, read in its bundled source) reads the operand of FILE as a list: getFilename takes
# elements one after another, each a constant that is one character of the name, for as long as a comma follows, so a quoted
# string, "x.b","in", "x.bi",$6E, a run of numbers and a CON symbol each spell a name; a trailing ... continues the line on the next
# one; a doc comment {{ }} ends at the first }} and a { } comment nests; and a source is any name ending in .spin2 in any case.
# The seal does not parse every spelling. It allows ONE form and refuses every other line that holds the word FILE, so a spelling
# it does not know cannot get past it:
#     <optional label> <blanks> FILE <blanks> "<one plain name>" <optional blanks>      (a ' comment may follow)
# and judges the name: a plain file name (_SEAL_FILE_NAME_RE), not ending in a suffix the digest leaves out, a regular file (not a
# symbolic link) beside the source that holds the directive, and the ONLY entry of that name, in any case, under the tree's
# source scope and tools/lib/ (_seal_scan_dirs). pnut-ts looks for the name in the folder of the top-level program (not the including source's),
# then ./lib of its working directory, then each -I folder; because exactly one entry of the name is in the tree, whichever of those
# it searches it finds that file or none. A tree that holds a symbolic link in those directories is refused whole: the digest lists
# a link by name only, and find does not follow a linked directory, so what it stands for is never read.

# the name of a FILE directive: letters, digits, underscore, dot and hyphen, the first not a dot or a hyphen
_SEAL_FILE_NAME_RE='^[A-Za-z0-9_][A-Za-z0-9_.-]*$'

# _seal_scan_dirs <tree>: sets the array _SEAL_DIRS to the directories of the tree a program is built from or reads a FILE from:
# the source scope and SEAL_FILE_LIB, those that exist, both read from lib_scope.sh, their one owner. The scope is the one
# loaded already, or else read from the tree this library sits in (a release tree or a fixture carries no .claude/). Returns
# 1 when the scope holds no path (unread, or set empty by a caller that could not read it) or when no directory of the
# scope is in the tree: a caller then refuses, since a scan of nothing would find nothing wrong.
_SEAL_LIB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" 2>/dev/null && pwd)"
_seal_scope_count() {   # the number of paths in SOURCE_SCOPE, 0 when it is unset or empty (safe under set -u, bash 3.2)
    if [[ -n "${SOURCE_SCOPE+x}" ]]; then echo "${#SOURCE_SCOPE[@]}"; else echo 0; fi
}
_seal_scan_dirs() {
    local d in_scope=0
    _SEAL_DIRS=()
    if [[ "$(_seal_scope_count)" -eq 0 || -z "${SEAL_FILE_LIB:-}" ]]; then
        declare -F scope_load >/dev/null || . "$_SEAL_LIB_DIR/lib_scope.sh" 2>/dev/null || return 1
        scope_load "$_SEAL_LIB_DIR/.." >/dev/null 2>&1 || return 1
    fi
    [[ "$(_seal_scope_count)" -gt 0 && -n "${SEAL_FILE_LIB:-}" ]] || return 1
    for d in "${SOURCE_SCOPE[@]}"; do
        d="${d%/}"
        if [[ -d "$1/$d" ]]; then _SEAL_DIRS+=("$1/$d"); in_scope=1; fi
    done
    [[ "$in_scope" -eq 1 ]] || { _SEAL_DIRS=(); return 1; }
    d="${SEAL_FILE_LIB%/}"
    [[ -d "$1/$d" ]] && _SEAL_DIRS+=("$1/$d")
    return 0
}

# _seal_file_name_rule <source dir> <kind> <name> <tree>: 0, printing the rule that refuses a FILE directive, when the directive
# is not one the digest has read; 1 when it is allowed. The kind is X (the line is not in the one form), U (the form, but the name
# is empty or holds a tab) or N (the form and a name). The rules, in the order they are tried:
#   e  kind is X: the line holds the word FILE and is not in the one form the seal reads
#   d  kind is U: the name is empty or holds a tab
#   b  the name is not a plain file name (_SEAL_FILE_NAME_RE): a / or \ or : in it, a .., a leading dot or hyphen, a space
#   a  the name ends in a suffix of _SEAL_DIGEST_SKIP, in any case: the digest leaves such a file out
#   c  the name is not a regular file (and is a symbolic link, which the digest lists without reading) in the source's directory
#   f  the name is not the only entry of that name, in any case, under the tree's source scope and tools/lib/ (or the scope
#      cannot be read)
_seal_file_name_rule() {
    local dir="$1" kind="$2" name="$3" tree="$4" lower x list count
    if [[ "$kind" == X ]]; then
        printf 'rule e: the line holds the word FILE and is not in the one form the seal reads (an optional label, FILE, one double-quoted plain file name, and nothing else)'
        return 0
    fi
    if [[ "$kind" == U || -z "$name" ]]; then
        printf 'rule d: the directive'"'"'s name is empty or holds a tab'
        return 0
    fi
    if [[ ! "$name" =~ $_SEAL_FILE_NAME_RE ]]; then
        printf 'rule b: the name is not a plain file name (letters, digits, _ . and -, not beginning with a dot or a hyphen), so it can name a file outside the source'"'"'s directory'
        return 0
    fi
    lower="$(printf '%s' "$name" | LC_ALL=C tr 'A-Z' 'a-z')"
    list=""
    for x in $_SEAL_DIGEST_SKIP; do list="${list}${list:+, }*.$x"; done
    for x in $_SEAL_DIGEST_SKIP; do
        if [[ "$lower" == *".$x" ]]; then
            printf 'rule a: the name ends in .%s, a suffix the digest leaves out (%s), so the file would be pulled into the program unread' "$x" "$list"
            return 0
        fi
    done
    if [[ -L "$dir/$name" || ! -f "$dir/$name" ]]; then
        printf 'rule c: the name is not a regular file beside the source that holds the directive, so the digest has not read it'
        return 0
    fi
    if ! _seal_scan_dirs "$tree"; then
        printf 'rule f: the source scope could not be read or names no directory of this tree (lib_scope.sh), so whether the name is the only one of its name cannot be told'
        return 0
    fi
    count="$(find "${_SEAL_DIRS[@]}" -iname "$name" -print 2>/dev/null | wc -l | tr -d ' ')"
    if [[ "$count" != 1 ]]; then
        printf 'rule f: %s entries of the tree are named %s (in any case), and the one beside the source is allowed only when it is the only one: pnut-ts searches more than one folder, so a second file of the name could be the one it reads' "$count" "$name"
        return 0
    fi
    return 1
}

# The awk the seal's source scans share, one owner (D7). strip(line) returns the line's code: every comment is replaced by one
# blank and the trailing blanks are cut, by the rules of pnut-ts's own comment scan (scanLineComments): a ' ends the line; a "
# starts a string that ends at the next " or the end of the line, and nothing in it counts; a {{ opens a doc comment that the first
# }} closes and in which nothing else counts, braces included; a { opens a comment in which { and } nest, and nothing else counts,
# not a string or a '; after a backtick (DEBUG tick text) a " is plain text and a ' stops the scan, and the rest of the line is
# kept as code, so a word after it is judged and never hidden. The state of a comment that runs on carries to the next line;
# strip_reset() clears it at the start of a file.
_SEAL_AWK_STRIP='
function strip_reset() { doc = 0; depth = 0 }
function strip(s,   out, n, i, c, j, tick) {
    out = ""; n = length(s); tick = 0
    for (i = 1; i <= n; i++) {
        c = substr(s, i, 1)
        if (doc) {
            if (c == "}" && substr(s, i + 1, 1) == "}") { doc = 0; i++ }
            continue
        }
        if (depth > 0) {
            if (c == "{") depth++
            else if (c == "}") depth--
            continue
        }
        if (c == "\"" && !tick) {
            j = index(substr(s, i + 1), "\"")
            if (j == 0) { out = out substr(s, i); break }
            out = out substr(s, i, j + 1); i += j
            continue
        }
        if (c == "\047") { if (tick) out = out substr(s, i); break }
        if (c == "`") tick = 1
        if (c == "{") {
            if (substr(s, i + 1, 1) == "{") { doc = 1; i++ } else depth = 1
            out = out " "
            continue
        }
        out = out c
    }
    sub(/[ \t\r]+$/, "", out)
    return out
}
'

# The awk of _seal_file_directive: reads source files (after _SEAL_AWK_STRIP), joins a line that ends in ... with the next as
# pnut-ts does (what follows the ... on its line is dropped; a next line that begins with ... is skipped), and for every joined
# code line that holds the word FILE (any case, a whole word, outside a string) prints "<file>^_<kind>^_<name>^_<line>" with ^_
# the byte 037: kind N when the line is in the one form and has a name, U when its name is empty or holds a tab, X otherwise
_SEAL_AWK_FILE='
function nfile(s,   n, i, c, w, cnt, j) {
    n = length(s); cnt = 0; w = ""
    for (i = 1; i <= n + 1; i++) {
        c = (i <= n) ? substr(s, i, 1) : " "
        if (c ~ /[A-Za-z0-9_]/) { w = w c; continue }
        if (tolower(w) == "file") cnt++
        w = ""
        if (c == "\"") { j = index(substr(s, i + 1), "\""); if (j == 0) break; i += j }
    }
    return cnt
}
function dots(s,   n, i, j) {
    n = length(s)
    for (i = 1; i <= n; i++) {
        if (substr(s, i, 1) == "\"") { j = index(substr(s, i + 1), "\""); if (j == 0) return 0; i += j; continue }
        if (substr(s, i, 3) == "...") return i
    }
    return 0
}
function judge(s, fname,   name, kind) {
    if (nfile(s) == 0) return
    if (nfile(s) == 1 && s ~ /^[ \t]*([.A-Za-z_][A-Za-z0-9_.]*[ \t]+)?[Ff][Ii][Ll][Ee][ \t]+"[^"]*"[ \t]*$/) {
        name = s; sub(/^[^"]*"/, "", name); sub(/"[ \t]*$/, "", name)
        kind = (name == "" || index(name, "\t") > 0) ? "U" : "N"
        if (kind == "U") name = ""
    } else { kind = "X"; name = "" }
    gsub(/\t/, " ", s); sub(/^[ \t]+/, "", s)
    printf "%s\037%s\037%s\037%s\n", fname, kind, name, s
}
FNR == 1 { if (cont) judge(acc, pf); cont = 0; acc = ""; strip_reset(); pf = FILENAME }
# a plain line (no comment or string character, no ..., no word that holds file) outside a comment and a join has no FILE in it
!doc && !depth && !cont && $0 !~ /[{}`\047"]/ && index($0, "...") == 0 && $0 !~ /[Ff][Ii][Ll][Ee]/ { next }
{
    c = strip($0)
    if (cont) {
        t = c; sub(/^[ \t]+/, "", t)
        if (substr(t, 1, 3) == "...") next
        c = acc " " t; cont = 0
    }
    p = dots(c)
    if (p > 0) { acc = substr(c, 1, p - 1); cont = 1; next }
    judge(c, FILENAME)
}
END { if (cont) judge(acc, pf) }
'

# _seal_file_directive <tree>: 0, printing two lines, when the tree holds what the seal does not allow; 1 when it holds none.
# The first line is "<file>: <what>" and the second the rule that refuses it. Two things are refused, in this order:
#   the tree itself, when the source scope cannot be read or names no directory of the tree (nothing would be scanned);
#   a symbolic link anywhere under the tree's source scope or tools/lib/ (rule g), the first in name order; and
#   a FILE directive, in a source of those directories (a name ending in .spin2 or .spin in any case), that is not in the one
#   form or whose name fails a rule of _seal_file_name_rule: the first in file name order. A directive is any code line with the
#   word FILE (any case, a whole word, outside a string and a comment, after ... lines are joined: _SEAL_AWK_FILE)
# The same check is made on a release tree (release_tree.sh, seal_release_check) and on the live tree a seal row is built from
# (seal_add_check)
_seal_file_directive() {
    local tree="$1" f link out rec kind name line why files=()
    if ! _seal_scan_dirs "$tree"; then
        printf '%s: NOTHING SCANNED, no directive found or judged: the source scope (SOURCE_SHA_SCOPE in %s, read by lib_scope.sh) could not be read or names no directory of this tree\nthe scope names the directories the FILE rule scans; with none scanned, nothing would be found wrong, so the tree is refused' "$tree" "$_SEAL_LIB_DIR/../.claude/baton-flip.conf"
        return 0
    fi
    link="$(find "${_SEAL_DIRS[@]}" -type l -print 2>/dev/null | LC_ALL=C sort | head -1)"
    if [[ -n "$link" ]]; then
        printf '%s: a symbolic link\nrule g: a symbolic link is listed by the digest by its name only and find does not follow a linked directory, so the file or directory it stands for is never read' "${link#"$tree"/}"
        return 0
    fi
    while IFS= read -r f; do
        [[ -n "$f" ]] && files+=("$f")
    done <<< "$(find "${_SEAL_DIRS[@]}" -type f \( -iname '*.spin2' -o -iname '*.spin' \) -print 2>/dev/null | LC_ALL=C sort)"
    [[ ${#files[@]} -gt 0 ]] || return 1
    out="$(LC_ALL=C awk "$_SEAL_AWK_STRIP$_SEAL_AWK_FILE" "${files[@]}" 2>/dev/null || true)"
    [[ -n "$out" ]] || return 1
    while IFS=$'\037' read -r f kind name line; do
        if why="$(_seal_file_name_rule "$(dirname "$f")" "$kind" "$name" "$tree")"; then
            printf '%s: %s\n%s' "${f#"$tree"/}" "$line" "$why"
            return 0
        fi
    done <<< "$out"
    return 1
}

# _seal_file_why <_seal_file_directive output>: the output as one phrase for a refusal message, "<file>: <line>; <rule>"
_seal_file_why() {
    printf '%s; %s' "${1%%$'\n'*}" "${1#*$'\n'}"
}

# seal_tree_digest <tree>: one md5 over the tree's files. A build leaves its .bin, .lst and (a seal's second compile) .map
# beside the source, and nothing else in src/; the tree's tools/ also gathers logs, so only the copied scripts are read there.
seal_tree_digest() {
    [[ -d "$1/src" ]] || return 1
    _seal_tree_list "$1" | if command -v md5sum >/dev/null 2>&1; then md5sum | cut -c1-32; else md5 -q; fi
}

# _seal_tree_list <tree>: the list the digest is the md5 of, "<path><TAB><md5>" sorted, one line per file
_seal_tree_list() {
    local tree="$1"
    (
        cd "$tree" || exit 1
        {
            skip=()
            for x in $_SEAL_DIGEST_SKIP; do skip+=(! -name "*.$x"); done
            find src \( -type f -o -type l \) "${skip[@]}" -print
            for f in tools/run_test.sh tools/lib_*.sh; do
                [[ -f "$f" || -L "$f" ]] && printf '%s\n' "$f"
            done
        } | LC_ALL=C sort | while IFS= read -r f; do
            # a symbolic link is listed as one, so a link standing in for a file never matches the rebuilt tree's file
            if [[ -L "$f" ]]; then
                printf '%s\tsymlink\n' "$f"
            else
                printf '%s\t%s\n' "$f" "$(_seal_md5 "$f")"
            fi
        done
    )
}

# _seal_rebuild <root> <tag> <sha> <edits> <tree>: the tree the tag's commit makes, built here and not read from disk: git
# archive of the commit's src/, this tree's run_test.sh and lib_*.sh in its tools/, and the edits (comma list) applied by
# release_tree_edit.py. Prints "digest <md5 of its list>" or "error <why>", then "differs <path>" for up to five paths whose
# md5 in <tree> is not the rebuilt tree's (a path one has and the other lacks too). The temporary directory is removed
# however this ends; the work is in a subshell, so the caller's traps are its own.
_seal_rebuild() {
    local root="$1" tag="$2" sha="$3" edits="$4" tree="$5"
    (
        d="$(mktemp -d "${TMPDIR:-/tmp}/seal_rebuild.XXXXXX")" || { echo "error cannot make a temporary directory"; exit 0; }
        trap 'rm -rf "${d:?}"' EXIT
        trap 'exit 130' INT
        trap 'exit 143' TERM
        mkdir "$d/t" "$d/t/tools" || { echo "error cannot make $d/t"; exit 0; }
        git -C "$root" archive "$sha" src | tar -x -C "$d/t"
        rcs=("${PIPESTATUS[@]}")
        if [[ "${rcs[0]}" -ne 0 || "${rcs[1]}" -ne 0 || ! -d "$d/t/src" ]]; then
            echo "error git archive of $sha failed (git exit ${rcs[0]}, tar exit ${rcs[1]}) or holds no src/"
            exit 0
        fi
        cp "$root/tools/run_test.sh" "$root"/tools/lib_*.sh "$d/t/tools/" 2>/dev/null || { echo "error cannot copy run_test.sh and lib_*.sh"; exit 0; }
        if [[ -n "$edits" ]]; then
            set -f
            # shellcheck disable=SC2206  # edit names are plain words (the marker's shape was checked)
            names=(${edits//,/ })
            set +f
            if ! out="$(python3 -I "$root/tools/release_tree_edit.py" "$tag" "$d/t" "${names[@]}" 2>&1)"; then
                echo "error the edits $edits of $tag do not apply: $(printf '%s' "$out" | tr '\n' ' ')"
                exit 0
            fi
        fi
        _seal_tree_list "$d/t" > "$d/want" || { echo "error cannot list the rebuilt tree"; exit 0; }
        echo "digest $(_seal_md5 "$d/want")"
        _seal_tree_list "$tree" > "$d/have" 2>/dev/null || exit 0
        diff "$d/want" "$d/have" 2>/dev/null | grep '^[<>] ' | cut -c3- | cut -f1 | LC_ALL=C sort -u | head -5 \
            | while IFS= read -r p; do echo "differs $p"; done
        exit 0
    )
}

# _seal_diff_note <root> <tag> <sha> <edits> <tree>: " (...)" naming up to five files of the tree that differ from the tree
# rebuilt from the tag, and any .DS_Store or ._* file in its src/; empty when it can say nothing
_seal_diff_note() {
    local out strays names=""
    strays="$(find "$5/src" \( -name .DS_Store -o -name '._*' \) -print 2>/dev/null | head -3 | tr '\n' ' ')"
    out="$(_seal_rebuild "$1" "$2" "$3" "$4" "$5")"
    names="$(printf '%s\n' "$out" | sed -n 's/^differs //p' | tr '\n' ' ')"
    [[ -z "$strays" && -z "$names" ]] && return 0
    printf ' (%s%s)' "${names:+files that differ from the tree the tag makes:${names% }}" "${strays:+${names:+; }stray files: ${strays% }}"
}

# _seal_tools_differ <root> <tree>: 0, printing the first name, when the tree's run_test.sh and lib_*.sh are not this
# tree's (a file differs, is missing, or is one this tree does not have); 1 when they are the same files
_seal_tools_differ() {
    local root="$1" tree="$2" f n
    for f in "$root"/tools/run_test.sh "$root"/tools/lib_*.sh; do
        [[ -f "$f" ]] || continue
        n="$(basename "$f")"
        cmp -s "$f" "$tree/tools/$n" || { printf '%s' "$n"; return 0; }
    done
    for f in "$tree"/tools/run_test.sh "$tree"/tools/lib_*.sh; do
        [[ -f "$f" ]] || continue
        n="$(basename "$f")"
        [[ -f "$root/tools/$n" ]] || { printf '%s' "$n"; return 0; }
    done
    return 1
}

# _seal_reaches <tree> <source> <object>: 0 when the source's object closure holds the object: every `name : "object"`
# declaration outside a comment (_seal_code_lines: a ' line comment, a { } block, none read inside a string) is followed, the
# file found beside the declaring file or in the tree's src/, src/UTILS/, src/DEMO/ or src/regression-tests/ (the build's
# include paths). Names are compared in lower case, and a file is found whatever the case of its name. Every branch of a
# conditional counts. A declaration (a name, an optional [count], a colon and a quoted string at the start of a code line)
# whose quoted string is not a plain object name (letters, digits and underscores, an optional .spin2) cannot be followed,
# so it is not read as reaching nothing: 2, with SEAL_WHY. 1 when the closure does not hold the object
_seal_reaches() {
    local tree="$1" start="$2" want queue seen f name dir d hit code
    want="$(_seal_lc "$3")"
    [[ "$(_seal_lc "$(basename "$start")")" == "$want.spin2" ]] && return 0
    queue="$start"; seen=""
    while [[ -n "$queue" ]]; do
        f="${queue%%$'\n'*}"
        if [[ "$queue" == *$'\n'* ]]; then queue="${queue#*$'\n'}"; else queue=""; fi
        case "$seen" in *"|$f|"*) continue ;; esac
        seen="$seen|$f|"
        dir="$(dirname "$f")"
        code="$(_seal_code_lines "$f")"
        while IFS= read -r name; do
            [[ -n "$name" ]] || continue
            if [[ ! "$name" =~ ^[A-Za-z0-9_]+(\.[Ss][Pp][Ii][Nn]2)?$ ]]; then
                SEAL_WHY="$f declares an object by the name [$name], which is not a plain object name (letters, digits, underscores): its object closure cannot be followed, so a program that may reach the formatter's object is not told from one that does not"
                return 2
            fi
        done <<< "$(printf '%s\n' "$code" | grep -E '^[[:space:]]*[A-Za-z_][A-Za-z0-9_]*(\[[^]]*\])?[[:space:]]*:[[:space:]]*"' | sed 's/^[^"]*"\([^"]*\)".*/\1/' | sed 's/^$/(empty)/')"
        while IFS= read -r name; do
            [[ -n "$name" ]] || continue
            [[ "$name" == "$want" ]] && return 0
            for d in "$dir" "$tree/src" "$tree/src/UTILS" "$tree/src/DEMO" "$tree/src/regression-tests"; do
                hit="$(find "$d" -maxdepth 1 -type f -iname "$name.spin2" -print 2>/dev/null | head -1)"
                if [[ -n "$hit" ]]; then queue="${queue}${queue:+$'\n'}$hit"; break; fi
            done
        done <<< "$(printf '%s\n' "$code" | grep -ioE ':[[:space:]]*"[A-Za-z0-9_]+(\.spin2)?"' | sed 's/.*"\(.*\)"/\1/' | tr '[:upper:]' '[:lower:]' | sed 's/\.spin2$//')"
    done
    return 1
}

# _seal_code_lines <file>: the file's lines with every comment taken out and the line count and indentation kept, by the rules
# of pnut-ts's own comment scan (_SEAL_AWK_STRIP: a ' to the end of the line; a { } block that nests; a {{ }} block that the first
# }} ends; none of it read inside a "string"); a comment becomes one blank, and a line that was only comment is empty
_seal_code_lines() {
    LC_ALL=C awk "$_SEAL_AWK_STRIP"'{ print strip($0) }' "$1" 2>/dev/null
}

# _seal_guard_calls <file> <method> <call>: 0 when, in the file's code (no comment), the method holds the line <call> as
# the whole body of an "if ok" that has the indentation of the method's initCardOnly line and follows it, with the one
# preprocessor line "#ifdef FORMAT_EXPECT_CID" between them and "#endif" the next line after the call, and holds its first
# write after the call
_seal_guard_calls() {
    _seal_code_lines "$1" | LC_ALL=C awk -v meth="$2" -v call="$3" '
        function ind(s,  t) { t = s; sub(/[^ \t].*$/, "", t); return length(t) }
        /^(PUB|PRI)[ \t]/ { inm = ($2 == meth "()"); next }
        inm {
            line = $0; sub(/^[ \t]+/, "", line)
            if (line == "") next
            if (wantend) { endok = (line == "#endif"); wantend = 0 }
            if (!init) {
                if (index(line, "initCardOnly(") > 0) { init = NR; iind = ind($0) }
                prevl = line; prevind = ind($0)
                next
            }
            if (line ~ /^#/) { pp++; ppl = line }
            if (!at && line == call) {
                at = NR
                shape = (prevl == "if ok" && prevind == iind && ind($0) > iind && pp == 1 && ppl == "#ifdef FORMAT_EXPECT_CID")
                wantend = 1
            }
            if (!wr && (line ~ /:= (write[A-Za-z]*|initFAT|initRootDirectory)\(/ || index(line, "sd.write") > 0 || index(line, "sd.erase") > 0)) wr = NR
            prevl = line; prevind = ind($0)
        }
        END { exit !(init && at && wr && init < at && at < wr && shape && endok) }'
}

# _seal_formatter_check <guard object> <rel>: 0 when the object, comments left out, calls its guard in both format paths
# (_seal_guard_calls) and holds the never-format card: the constant NEVER_FORMAT_PSN = $0000_0E2F, the comparison of the
# card's serial number with it followed by a return in guardVerdict() (after reason := GUARD_NEVER_FORMAT), and the reason
# string in both paths. 1 with SEAL_WHY
_seal_formatter_check() {
    local fmt="$1" rel="$2" code n
    if ! _seal_guard_calls "$fmt" doFormat 'ok := cardPermitted()'; then
        SEAL_WHY="$rel is a formatter, and its tree's isp_format_utility.spin2 does not call cardPermitted() between initCardOnly and the first write of doFormat() (the call is the whole body of an if ok after the initCardOnly line, inside one #ifdef FORMAT_EXPECT_CID that the next line closes; comments are not read): a formatter that can format any card is not sealed"
        return 1
    fi
    if ! _seal_guard_calls "$fmt" doFormatCog 'ok := cardPermittedCog()'; then
        SEAL_WHY="$rel is a formatter, and its tree's isp_format_utility.spin2 does not call cardPermittedCog() between initCardOnly and the first write of doFormatCog() (the call is the whole body of an if ok after the initCardOnly line, inside one #ifdef FORMAT_EXPECT_CID that the next line closes; comments are not read): a formatter that can format any card is not sealed"
        return 1
    fi
    code="$(_seal_code_lines "$fmt")"
    if ! printf '%s\n' "$code" | grep -Eq '^[[:space:]]*NEVER_FORMAT_PSN[[:space:]]*=[[:space:]]*\$0000_0E2F[[:space:]]*$'; then
        SEAL_WHY="$rel is a formatter, and its tree's isp_format_utility.spin2 does not define NEVER_FORMAT_PSN = \$0000_0E2F in code: a formatter that can format the never-format card is not sealed"
        return 1
    fi
    if ! printf '%s\n' "$code" | LC_ALL=C awk '
            { l = $0; sub(/^[ \t]+/, "", l); if (l == "") next
              if (p2 == "reason := GUARD_NEVER_FORMAT" && p1 == "if guardPsn == NEVER_FORMAT_PSN" && l == "return") ok = 1
              p2 = p1; p1 = l }
            END { exit !ok }'; then
        SEAL_WHY="$rel is a formatter, and its tree's isp_format_utility.spin2 has no code line pair \"if guardPsn == NEVER_FORMAT_PSN\" then \"return\" after \"reason := GUARD_NEVER_FORMAT\": a formatter that can format the never-format card is not sealed"
        return 1
    fi
    # the reason string, counted in the code of each path's own method (the sync path's cardPermitted(), the cog's
    # cardPermittedCog()): one path holding it twice does not stand for the other
    n="$(printf '%s\n' "$code" | LC_ALL=C awk '
        /^(PUB|PRI)[ \t]/ { m = ($2 == "cardPermitted()") ? "s" : (($2 == "cardPermittedCog()") ? "c" : ""); next }
        m != "" && index($0, "FORMAT-REFUSED reason=never-format") > 0 { n[m]++ }
        END { printf "%d %d", n["s"], n["c"] }')"
    if [[ "$n" != "1 1" ]]; then
        SEAL_WHY="$rel is a formatter, and its tree's isp_format_utility.spin2 holds no never-format refusal in both paths (code lines with FORMAT-REFUSED reason=never-format, in cardPermitted() and in cardPermittedCog(): [$n], 1 1 asked): a formatter that can format any card is not sealed"
        return 1
    fi
    return 0
}

# _seal_sealable_load <root> <tag>: reads the tag's sealable list (release_tree_edits.json): SEAL_PROGRAMS (the paths, one per
# line), SEAL_GUARDED (the list's one program that needs the guard), SEAL_GUARD_OBJECT and SEAL_PINNED (the commit the
# tag is pinned to). 1 with SEAL_WHY when the list is missing or unusable
_seal_sealable_load() {
    local root="$1" tag="$2" out kind val
    SEAL_PROGRAMS=""; SEAL_GUARDED=""; SEAL_GUARD_OBJECT=""; SEAL_PINNED=""
    if ! out="$(python3 -I "$root/tools/release_tree_edit.py" --sealable "$tag" 2>&1)"; then
        SEAL_WHY="release tree $tag has no usable list of the programs it may seal ($(printf '%s' "$out" | tr '\n' ' ')): nothing of it is sealed"
        return 1
    fi
    while IFS=$'\t' read -r kind val; do
        case "$kind" in
            program) SEAL_PROGRAMS="$SEAL_PROGRAMS${SEAL_PROGRAMS:+$'\n'}$val" ;;
            guarded) SEAL_GUARDED="$val" ;;
            object) SEAL_GUARD_OBJECT="$val" ;;
            commit) SEAL_PINNED="$val" ;;
        esac
    done <<< "$out"
    if [[ ! "$SEAL_PINNED" =~ ^[0-9a-f]{40}$ ]]; then
        SEAL_WHY="the sealable list of release tree $tag pins no commit (tools/release_tree_edits.json): nothing of it is sealed"
        return 1
    fi
    return 0
}

# _seal_sealable <root> <tag> <path in the tree>: 0 when the tag's sealable list (release_tree_edits.json) holds the path;
# sets SEAL_GUARDED (the list's one program that needs the guard) and SEAL_GUARD_OBJECT. 1 with SEAL_WHY
_seal_sealable() {
    local root="$1" tag="$2" path="$3" p found=""
    _seal_sealable_load "$root" "$tag" || return 1
    while IFS= read -r p; do
        [[ "$p" == "$path" ]] && found=1
    done <<< "$SEAL_PROGRAMS"
    if [[ -z "$found" ]]; then
        SEAL_WHY="$path is not on the sealable list of release tree $tag ($(printf '%s' "$SEAL_PROGRAMS" | tr '\n' ' ')): a release tree seals only the programs its list names"
        return 1
    fi
    return 0
}

# _seal_need_scope <root>: lib_scope.sh is sourced, so SEAL_SEED_TREES and SEAL_RELEASE_TREES (the places of the seeded-fault
# trees and the release trees) are read from their one owner
_seal_need_scope() {
    declare -F seal_scope_load >/dev/null || . "$1/tools/lib_scope.sh"
}

seal_release_check() {
    local root="$1" content="$2" mode="${3:-}" re tree marker mtag msha medits tsha mdigest ndigest stale nmd5 rebuilt names rbrc
    local enames=()
    re='^tag=([A-Za-z0-9_-][A-Za-z0-9._-]*)@([0-9a-f]{8})(,seed=([A-Za-z0-9_.-]+(,[A-Za-z0-9_.-]+)*))?$'
    SEAL_REL_TAG=""; SEAL_REL_SHA8=""; SEAL_REL_EDITS=""
    if [[ ! "$content" =~ $re ]]; then
        SEAL_WHY="content [$content] is not tag=<tag>@<8 hex digits>[,seed=<edit>,...]"
        return 1
    fi
    SEAL_REL_TAG="${BASH_REMATCH[1]}"; SEAL_REL_SHA8="${BASH_REMATCH[2]}"; SEAL_REL_EDITS="${BASH_REMATCH[4]}"
    _seal_need_scope "$root" || { SEAL_WHY="cannot source lib_scope.sh"; return 1; }
    tree="$root/${SEAL_RELEASE_TREES}$SEAL_REL_TAG"
    marker="$tree/.release-tree"
    if [[ ! -f "$marker" ]]; then
        SEAL_WHY="$tree has no .release-tree marker: it is not a release tree (tools/release_tree.sh $SEAL_REL_TAG makes one)"
        return 1
    fi
    seal_marker_load "$marker" || return 1
    mtag="$SEAL_MK_TAG"; msha="$SEAL_MK_SHA"; medits="$SEAL_MK_EDITS"; mdigest="$SEAL_MK_DIGEST"
    tsha="$(git -C "$root" rev-parse --verify -q "refs/tags/$SEAL_REL_TAG^{commit}" 2>/dev/null)"
    if [[ ! "$tsha" =~ ^[0-9a-f]{40}$ ]]; then
        SEAL_WHY="there is no tag $SEAL_REL_TAG in $root, so the release tree $tree cannot be held to it"
        return 1
    fi
    # the commit the release is, written in a tracked file: a tag is a name that can be moved
    _seal_sealable_load "$root" "$SEAL_REL_TAG" || return 1
    if [[ "$tsha" != "$SEAL_PINNED" ]]; then
        SEAL_WHY="the tag $SEAL_REL_TAG names $tsha now, and tools/release_tree_edits.json pins it to $SEAL_PINNED: a moved tag is not the release"
        return 1
    fi
    if [[ "$mtag" != "$SEAL_REL_TAG" ]]; then
        SEAL_WHY="$marker names tag [$mtag], and the row names $SEAL_REL_TAG"
        return 1
    fi
    if [[ "$msha" != "$tsha" ]]; then
        SEAL_WHY="$marker records commit [$msha], and the tag $SEAL_REL_TAG names $tsha now: the tree is not the release"
        return 1
    fi
    if [[ "${tsha:0:8}" != "$SEAL_REL_SHA8" ]]; then
        SEAL_WHY="the row names $SEAL_REL_TAG@$SEAL_REL_SHA8, and the tag names ${tsha:0:8}"
        return 1
    fi
    if [[ "$medits" != "$SEAL_REL_EDITS" ]]; then
        SEAL_WHY="$marker records edits [$medits], and the row names [$SEAL_REL_EDITS]"
        return 1
    fi
    # the edits' text now, in the words the marker names them (none named: no edit)
    set -f
    # shellcheck disable=SC2206  # edit names are plain words (seal_marker_load checked them)
    enames=(${medits//,/ })
    set +f
    nmd5="$(python3 -I "$root/tools/release_tree_edit.py" --edits-md5 "$SEAL_REL_TAG" ${enames[@]+"${enames[@]}"} 2>/dev/null)" || nmd5=""
    if [[ "$nmd5" != "$SEAL_MK_EDITS_MD5" ]]; then
        SEAL_WHY="$marker records edits_md5 [$SEAL_MK_EDITS_MD5], and the text of the edits [${medits:-none}] of $SEAL_REL_TAG in tools/release_tree_edits.json is [${nmd5:-unreadable}] now: the tree was made from other edit text (remove it and make it again with tools/release_tree.sh $SEAL_REL_TAG)"
        return 1
    fi
    if names="$(_seal_file_directive "$tree")"; then
        SEAL_WHY="$tree holds a FILE directive or a symbolic link the seal cannot vouch for ($(_seal_file_why "$names")): a tree with one is not sealed"
        return 1
    fi
    ndigest="$(seal_tree_digest "$tree")" || ndigest=""
    if [[ "$ndigest" != "$mdigest" ]]; then
        SEAL_WHY="$tree's files are not the ones its marker records: the digest of src/ and the tree's run_test.sh and lib_*.sh is [${ndigest:-unreadable}], and the marker has [$mdigest]: the tree was changed after it was made$(_seal_diff_note "$root" "$SEAL_REL_TAG" "$msha" "$medits" "$tree")"
        return 1
    fi
    if [[ "$mode" == live ]]; then
        if stale="$(_seal_tools_differ "$root" "$tree")"; then
            SEAL_WHY="the release tree's tools/$stale is not this tree's tools/$stale: the tree is a stale copy (remove it and make it again with tools/release_tree.sh $SEAL_REL_TAG)"
            return 1
        fi
    fi
    # The marker is the tree's own word. The tree the tag's commit and edits make, built here, is the tag's.
    rbrc=0
    rebuilt="$(_seal_rebuild "$root" "$SEAL_REL_TAG" "$msha" "$medits" "$tree")" || rbrc=$?
    _seal_interrupted "$rbrc"
    case "$rebuilt" in
        "digest "*) ;;
        *) SEAL_WHY="the tree $tree cannot be held to the tag: its rebuild from $SEAL_REL_TAG@${msha:0:8} gave no digest ($(printf '%s' "$rebuilt" | head -1))"; return 1 ;;
    esac
    if [[ "$(printf '%s\n' "$rebuilt" | sed -n '1s/^digest //p')" != "$mdigest" ]]; then
        names="$(printf '%s\n' "$rebuilt" | sed -n 's/^differs //p' | tr '\n' ' ')"
        SEAL_WHY="$tree is not the tree the tag $SEAL_REL_TAG@${msha:0:8} and its edits [${medits:-none}] make: its marker's digest [$mdigest] is not the digest of the tree rebuilt from the commit [$(printf '%s\n' "$rebuilt" | sed -n '1s/^digest //p')]${names:+ (files that differ from it: ${names% })}"
        return 1
    fi
    return 0
}

seal_release_content() {
    local root="$1" rel="$2" name marker
    SEAL_WHY=""; SEAL_REL_CONTENT=""
    _seal_need_scope "$root" || { SEAL_WHY="cannot source lib_scope.sh"; return 1; }
    case "$rel" in
        "${SEAL_RELEASE_TREES}"?*/?*) ;;
        *) SEAL_WHY="$rel is not a file of a release tree (${SEAL_RELEASE_TREES}<tag>/)"; return 1 ;;
    esac
    name="${rel#"${SEAL_RELEASE_TREES}"}"
    name="${name%%/*}"
    marker="$root/${SEAL_RELEASE_TREES}$name/.release-tree"
    if [[ ! -f "$marker" ]]; then
        SEAL_WHY="$marker is not there: $rel is not in a release tree (tools/release_tree.sh $name makes one)"
        return 1
    fi
    seal_marker_load "$marker" || return 1
    if [[ "$SEAL_MK_TAG" != "$name" ]]; then
        SEAL_WHY="$marker names tag [$SEAL_MK_TAG], and $rel is in the tree of tag $name"
        return 1
    fi
    SEAL_REL_CONTENT="tag=$SEAL_MK_TAG@${SEAL_MK_SHA:0:8}${SEAL_MK_EDITS:+,seed=$SEAL_MK_EDITS}"
}

seal_bench_check() {
    local m="$1" root="$2" want="${3:-}" have ct src tag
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
    # A row whose source, in lower case, is in a release tree or in the generated directory carries the content of that kind
    # (tag= for a release tree, seed= for a seeded-fault tree), whatever case the source is spelled in.
    _seal_need_scope "$root" || { SEAL_WHY="cannot source lib_scope.sh"; return 1; }
    local lgen lsrc lrel_trees
    lgen="$(_seal_lc "$SEAL_GENERATED")"
    lrel_trees="$(_seal_lc "$SEAL_RELEASE_TREES")"
    while IFS=$'\t' read -r src ct; do
        [[ -n "$src" ]] || continue
        lsrc="$(_seal_lc "$src")"
        if [[ "$lsrc" == "$lrel_trees"* && "$ct" != tag=* ]]; then
            SEAL_WHY="the row of $src is in $SEAL_RELEASE_TREES (the release trees, in any case) and its content is [$ct], not tag=<tag>@<8 hex>...: a release source is sealed only as a release row"
            return 1
        fi
        if [[ "$lsrc" == "$lgen"* && "$ct" == - ]]; then
            SEAL_WHY="the row of $src is in $SEAL_GENERATED, which the seal scope excludes, and its content is [-]: only seeded-fault and release trees are sealed from there"
            return 1
        fi
    done <<< "$(_seal_rows "$m" | LC_ALL=C awk -F '\t' '{ print $5 "\t" $6 }')"
    # A release row's source is a file of its release tree, which git does not list: the tree's marker is held to the tag.
    # Its program is one its tag lists as sealable.
    while IFS= read -r ct; do
        [[ -n "$ct" ]] || continue
        seal_release_check "$root" "$ct" || return 1
    done <<< "$(_seal_rows "$m" | LC_ALL=C awk -F '\t' '$6 ~ /^tag=/ { print $6 }' | LC_ALL=C sort -u)"
    # The tag's guarded program (its formatter) runs only as built with the card gate and from a tree that carries the
    # guard's edit: the row's defines hold FORMAT_EXPECT_CID and its content's edit list holds psn_guard. An empty field
    # would close up under a tab IFS, so the awk prints a dot for it; a row it shortens is refused, never skipped.
    local defs edits
    while IFS=$'\t' read -r defs src ct; do
        [[ -n "$defs$src$ct" ]] || continue
        if [[ "$defs" == . || "$src" == . || "$ct" == . ]]; then
            SEAL_WHY="a release row of the manifest has an empty defines, source or content field: it is not run"
            return 1
        fi
        tag="${ct#tag=}"
        tag="${tag%%@*}"
        case "$src" in
            "${SEAL_RELEASE_TREES}$tag/"?*) ;;
            *) SEAL_WHY="the row of $src names the release tree of tag $tag, and the source is not a file of ${SEAL_RELEASE_TREES}$tag/"; return 1 ;;
        esac
        _seal_sealable "$root" "$tag" "${src#"${SEAL_RELEASE_TREES}$tag/"}" || return 1
        if [[ "${src#"${SEAL_RELEASE_TREES}$tag/"}" == "$SEAL_GUARDED" ]]; then
            edits=""
            [[ "$ct" == *,seed=* ]] && edits="${ct#*,seed=}"
            if [[ ",$defs," != *,FORMAT_EXPECT_CID,* ]]; then
                SEAL_WHY="the row of $src is its tag's formatter, and it is not built with FORMAT_EXPECT_CID (defines [$defs]): it is not run"
                return 1
            fi
            if [[ ",$edits," != *,psn_guard,* ]]; then
                SEAL_WHY="the row of $src is its tag's formatter, and its tree does not carry the guard's edit psn_guard (content [$ct]): it is not run"
                return 1
            fi
        fi
    done <<< "$(_seal_rows "$m" | LC_ALL=C awk -F '\t' '$6 ~ /^tag=/ {
        d = ($4 == "" ? "." : $4); s = ($5 == "" ? "." : $5); print d "\t" s "\t" $6 }' | LC_ALL=C sort -u)"
    return 0
}

seal_tree_ready() {
    SEAL_WHY=""
    _seal_tree_state "$1" || return 1
    [[ -n "$SEAL_NOW_PNUT" ]] || { SEAL_WHY="pnut-ts reports no version"; return 1; }
    if [[ "$SEAL_NOW_DIRTY" != 0 && "${SEAL_ALLOW_DIRTY:-0}" != 1 ]]; then
        SEAL_WHY="the seal scope has uncommitted, staged or untracked changes (${SEAL_NOW_DIRT% }): a seal is built from a commit"
        return 1
    fi
    return 0
}

seal_header_current() {
    local m="$1"
    if ! seal_read_header "$m"; then SEAL_WHY="$m exists and has no seal header"; return 1; fi
    if [[ "$SEAL_HEAD" != "$SEAL_NOW_HEAD" || "$SEAL_SCOPE" != "$SEAL_NOW_SCOPE" || "$SEAL_PNUT" != "$SEAL_NOW_PNUT" || "$SEAL_DIRTY" != "$SEAL_NOW_DIRTY" ]]; then
        SEAL_WHY="$m was opened at head ${SEAL_HEAD:0:7}, pnut $SEAL_PNUT, dirty=$SEAL_DIRTY; the tree is now at ${SEAL_NOW_HEAD:0:7}, pnut $SEAL_NOW_PNUT, dirty=$SEAL_NOW_DIRTY"
        return 1
    fi
    return 0
}

seal_open() {
    local dir="$1" root="$2" m="$1/manifest.tsv" out
    seal_tree_ready "$root" || return 1
    if [[ -f "$m" ]]; then
        seal_header_current "$m" || return 1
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

# _seal_realpath <file>: the file's directory resolved (symbolic links too) and its name; empty when the directory is not there
_seal_realpath() {
    local dir
    dir="$(cd "$(dirname "$1")" 2>/dev/null && pwd -P)" || return 0
    printf '%s/%s' "$dir" "$(basename "$1")"
}

# _seal_in_scope <src rel> <content> [<root>]: the source is one a seal may hold: in the seal scope (and not in
# SEAL_GENERATED), or, for a seeded-fault row, in SEAL_SEED_TREES (both from lib_scope.sh, the scope's one owner), or, for
# a release row (tag=...), in its release tree, whose marker is held to the tag (seal_release_check, which needs the root).
# A release tree's source is sealed only when its tag's sealable list (release_tree_edits.json) holds it, and a listed
# program other than the guarded one is refused too when it reaches isp_format_utility (the formatter's object). The
# guarded program (the formatter) is sealed only with the psn_guard edit in the tree, its refusal of the never-format
# card, and its call placed after initCardOnly and before the first write in both format paths (_seal_formatter_check):
# a formatter that could format any card is never sealed.
_seal_in_scope() {
    local rel="$1" content="$2" root="${3:-}" p tree fmt lrel rc
    if [[ "$content" == tag=* ]]; then
        seal_release_check "$root" "$content" live || return 1
        if [[ "$rel" != "${SEAL_RELEASE_TREES}${SEAL_REL_TAG}/"* ]]; then
            SEAL_WHY="$rel is not a source of the release tree ${SEAL_RELEASE_TREES}${SEAL_REL_TAG}/ that its content names"
            return 1
        fi
        tree="$root/${SEAL_RELEASE_TREES}${SEAL_REL_TAG}"
        # The allowlist is the gate: a release tree seals only the programs its tag lists, and no other path of the tree.
        _seal_sealable "$root" "$SEAL_REL_TAG" "${rel#"${SEAL_RELEASE_TREES}${SEAL_REL_TAG}/"}" || return 1
        if [[ "$(_seal_lc "${rel#"${SEAL_RELEASE_TREES}${SEAL_REL_TAG}/"}")" != "$(_seal_lc "$SEAL_GUARDED")" ]]; then
            # a second check: a listed program that links the formatter's object is not sealed whatever the list says; one
            # whose objects cannot be followed (_seal_reaches 2) is not sealed either
            rc=0
            _seal_reaches "$tree" "$root/$rel" isp_format_utility || rc=$?
            if [[ $rc -eq 0 ]]; then
                SEAL_WHY="$rel reaches isp_format_utility, the formatter's object, and only the guarded $SEAL_GUARDED of a release tree is sealed with it: a program that can format any card is not sealed"
                return 1
            elif [[ $rc -ne 1 ]]; then
                SEAL_WHY="$rel: $SEAL_WHY"
                return 1
            fi
            return 0
        fi
        fmt="$tree/$SEAL_GUARD_OBJECT"
        case ",$SEAL_REL_EDITS," in
            *,psn_guard,*) ;;
            *) SEAL_WHY="$rel is a formatter without the psn_guard edit (content [$content]): a formatter that can format any card is not sealed"; return 1 ;;
        esac
        _seal_formatter_check "$fmt" "$rel" || return 1
        return 0
    fi
    # A path class is decided on the lower-cased path: Logs/ and Release-Trees/ are the same directories as logs/ and
    # release-trees/ on a case-insensitive file system, and seal_src_rel has refused any spelling but the one on disk besides.
    lrel="$(_seal_lc "$rel")"
    if [[ "$lrel" == "$(_seal_lc "$SEAL_RELEASE_TREES")"* ]]; then
        SEAL_WHY="$rel is in $SEAL_RELEASE_TREES (the release trees, in any case), and its content is [$content]: a release source is sealed only as tag=<tag>@<8 hex>[,seed=<edits>] (not seed=, not -), with the tree's own run_test.sh"
        return 1
    fi
    if [[ "$content" == seed=* ]]; then
        [[ "$rel" == "$SEAL_SEED_TREES"* ]] && return 0
        SEAL_WHY="$rel is a seeded-fault row's source outside $SEAL_SEED_TREES"
        return 1
    fi
    if [[ "$lrel" == "$(_seal_lc "$SEAL_GENERATED")"* ]]; then SEAL_WHY="$rel is in $SEAL_GENERATED, which the seal scope excludes"; return 1; fi
    for p in "${SEAL_PATHS[@]}"; do
        case "$p" in :*) continue ;; esac
        [[ "$rel" == "${p%/}"/* ]] && return 0
    done
    SEAL_WHY="$rel is outside the seal scope (${SEAL_PATHS[*]}), so nothing holds its source to the seal's commit"
    return 1
}

# _seal_map_single_driver <map>: the check of check_single_driver.sh for one build's .map (PNut-TS v1.55.8 format): the
# MEMORY LAYOUT "Images" table holds exactly one image of micro_sd_fat32_fs.spin2 (merged copies are one row), and the
# OBJECT TREE declares it at least once. A .map that is not that format, or shows no driver, is refused, never counted as
# one. 0 one driver; 1 with SEAL_WHY
_seal_map_single_driver() {
    local map="$1" rows decls src="micro_sd_fat32_fs.spin2"
    if [[ ! -f "$map" ]]; then SEAL_WHY="the build's second compile made no .map ($map)"; return 1; fi
    if ! grep -q '^=== OBJECT TREE ===' "$map" || ! grep -q '^=== MEMORY LAYOUT ===' "$map" \
            || ! LC_ALL=C awk '/^=== MEMORY LAYOUT/{m=1;next} /^=== /{m=0} m && /^  Images/{f=1} END{exit !f}' "$map"; then
        SEAL_WHY="$map is not the PNut-TS v1.55.8 .map format the single-driver check parses (OBJECT TREE, MEMORY LAYOUT, Images): no driver count is taken from it"
        return 1
    fi
    rows="$(LC_ALL=C awk -v src="$src" '/^=== MEMORY LAYOUT/{m=1;next} /^=== /{m=0}
        m && /^  Images/{t=1;next} m && /^  VAR blocks/{t=0}
        m && t && $4==src {print $3, $5}' "$map" | wc -l | tr -d ' ')"
    decls="$(LC_ALL=C awk -v src="$src" '/^=== OBJECT TREE/{m=1;next} /^=== /{m=0} m && $3==src {n++} END{print n+0}' "$map")"
    if [[ "$rows" == 0 || "$decls" == 0 ]]; then
        SEAL_WHY="$map shows $decls declaration(s) and $rows image(s) of micro_sd_fat32_fs: every program links the driver, so the parse failed"
        return 1
    fi
    if [[ "$rows" != 1 ]]; then
        SEAL_WHY="$map shows $rows copies of micro_sd_fat32_fs in one binary ($decls declaration(s)): two mailboxes, two locks, two worker cogs, one set of pins"
        return 1
    fi
    return 0
}

# _seal_release_map <bin> <defs> <tree> <md5>: compile the program of the build <bin> (whose md5 is <md5>) again with --map,
# from its directory with the include paths run_test.sh gives (the tree's src/, src/UTILS/, src/DEMO/,
# src/regression-tests/) and the build's -D symbols (comma list, run_test.sh's order), check that the compile made the same
# image, check the .map's driver count (_seal_map_single_driver) and remove the .map. run_test.sh's compile writes none, and
# the one compile that does is made by the compiler the build used, under the compile timeout ($TMO). 0 good; 1 with
# SEAL_WHY; an interrupted or terminated compile ends the caller (_seal_interrupted)
_seal_release_map() {
    local res rc=0
    res="$(_seal_release_map_work "$@")" || rc=$?
    _seal_interrupted "$rc"
    if [[ $rc -ne 0 ]]; then SEAL_WHY="$res"; return 1; fi
    return 0
}

# _seal_release_map_work <bin> <defs> <tree> <md5>: the work of _seal_release_map, run in the command substitution's own
# shell, which prints the reason when it refuses (exit 1). The .map is removed however that shell ends (the traps: its end, an
# interrupt, a termination). The compile writes the .bin too: its md5 must be the build's <md5>, or the map compile made
# another image than the one sealed.
_seal_release_map_work() {
    local bin="$1" defs="$2" tree="$3" want="$4" dir base w map out rc=0 s u d r
    local flags=()
    dir="$(dirname "$bin")"; base="$(basename "$bin" .bin)"; map="$dir/$base.map"
    # shellcheck disable=SC2064  # the path is fixed now, quoted for the trap
    trap "rm -f $(printf '%q' "$map")" EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    for w in ${defs//,/ }; do flags+=(-D "$w"); done
    s="$(python3 -I -c 'import os, sys; print(os.path.relpath(sys.argv[1], sys.argv[2]))' "$tree/src" "$dir")/"
    u="$(python3 -I -c 'import os, sys; print(os.path.relpath(sys.argv[1], sys.argv[2]))' "$tree/src/UTILS" "$dir")/"
    d="$(python3 -I -c 'import os, sys; print(os.path.relpath(sys.argv[1], sys.argv[2]))' "$tree/src/DEMO" "$dir")/"
    r="$(python3 -I -c 'import os, sys; print(os.path.relpath(sys.argv[1], sys.argv[2]))' "$tree/src/regression-tests" "$dir")/"
    rm -f "$map"
    # $TMO is unquoted: it is two words, or none where no timeout(1) is installed (lib_timeout.sh)
    # shellcheck disable=SC2086
    out="$( cd "$dir" && $TMO pnut-ts -d --map ${flags[@]+"${flags[@]}"} -I "$s" -I "$u" -I "$d" -I "$r" "$base.spin2" </dev/null 2>&1 )" || rc=$?
    case "$rc" in
        130|143) exit "$rc" ;;
    esac
    if [[ $rc -ne 0 ]]; then
        if [[ $rc -eq 124 && -n "$TMO" ]]; then
            printf '%s' "the second compile of $base.spin2 with --map timed out ($TMO): its driver count cannot be read"
        else
            printf '%s' "the second compile of $base.spin2 with --map failed (exit $rc), so its driver count cannot be read: $(printf '%s\n' "$out" | tail -2 | tr '\n' ' ')"
        fi
        return 1
    fi
    if [[ "$(_seal_md5 "$bin")" != "$want" ]]; then
        printf '%s' "the map compile produced a different image: $bin is md5 $(_seal_md5 "$bin") after the compile with --map, and the build sealed is $want"
        return 1
    fi
    if ! _seal_map_single_driver "$map"; then
        printf '%s' "$SEAL_WHY"
        return 1
    fi
    return 0
}

seal_add_check() {
    local root="$1" rt="$2" src="$3" content="${4:--}" words rel syms want_rt have_rt ftree names
    shift 4
    words="$*"
    SEAL_WHY=""; SEAL_ADD_REL=""; SEAL_ADD_SYMS=""
    seal_src_rel_set "$root" "$src" || return 1
    rel="$SEAL_REL"
    seal_symbols "$words" >/dev/null || return 1
    syms="$(seal_symbols "$words")"
    if ! declare -F seal_scope_load >/dev/null; then
        . "$root/tools/lib_scope.sh" || { SEAL_WHY="cannot source lib_scope.sh"; return 1; }
    fi
    seal_scope_load "$root" 2>/dev/null || { SEAL_WHY="the seal scope cannot be read"; return 1; }
    _seal_in_scope "$rel" "$content" "$root" || return 1
    if [[ "$content" != tag=* ]]; then
        # The tree a live or seeded-fault row is built from gets the check a release tree gets (seal_release_check): a symbolic
        # link, or a FILE directive the seal does not read, would put bytes into the binary that nothing holds to the commit
        ftree="$root"
        if [[ "$content" == seed=* ]]; then
            ftree="${rel#"$SEAL_SEED_TREES"}"
            ftree="$root/${SEAL_SEED_TREES}${ftree%%/*}"
        fi
        if names="$(_seal_file_directive "$ftree")"; then
            SEAL_WHY="$ftree holds a FILE directive or a symbolic link the seal cannot vouch for ($(_seal_file_why "$names")): a tree with one is not sealed"
            return 1
        fi
    else
        # A release source is built by its own tree's run_test.sh: the include paths a build takes are relative to the
        # run_test.sh that runs, so the same command from this tree's would link this tree's driver.
        want_rt="$root/${SEAL_RELEASE_TREES}${SEAL_REL_TAG}/tools/run_test.sh"
        have_rt="$(_seal_realpath "$rt")"
        if [[ -z "$have_rt" || "$have_rt" != "$(_seal_realpath "$want_rt")" ]]; then
            SEAL_WHY="$rel is a release source, built only by its tree's own tools/run_test.sh ($want_rt), and the build command given is $rt"
            return 1
        fi
        # the list's guarded program (set by _seal_in_scope's read of the list), whatever it is named
        if [[ "$(_seal_lc "${rel#"${SEAL_RELEASE_TREES}${SEAL_REL_TAG}/"}")" == "$(_seal_lc "$SEAL_GUARDED")" && ",$syms," != *,FORMAT_EXPECT_CID,* ]]; then
            SEAL_WHY="$rel is a release formatter (the guarded program of $SEAL_REL_TAG's list) built without -D FORMAT_EXPECT_CID: the build would hold no card refusal"
            return 1
        fi
    fi
    SEAL_ADD_REL="$rel"; SEAL_ADD_SYMS="$syms"
    return 0
}

seal_add() {
    local dir="$1" root="$2" rt="$3" src="$4" content="${5:--}" m="$1/manifest.tsv" words rel syms out rc path md5 clock defs
    local n file f b note
    shift 5
    words="$*"
    seal_add_check "$root" "$rt" "$src" "$content" "$@" || return 1
    rel="$SEAL_ADD_REL"; syms="$SEAL_ADD_SYMS"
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
    out="$(USE_CACHE=0 CACHE_VERIFY=0 "$rt" "$root/$rel" --build-only $words </dev/null 2>&1)" || rc=$?
    _seal_interrupted "$rc"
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
    # A release row's gate=single-driver is this build's own: its .map is read for exactly one driver.
    if [[ "$content" == tag=* ]]; then
        _seal_release_map "$path" "$defs" "$root/${SEAL_RELEASE_TREES}${SEAL_REL_TAG}" "$md5" || { SEAL_WHY="$rel: $SEAL_WHY"; return 1; }
    fi
    # The tree must be the header's still: a change made during the build would put other source under this header. A
    # release tree is held to its marker's digest again: its files are outside git.
    _seal_tree_unchanged "$m" "$root" || return 1
    if [[ "$content" == tag=* ]]; then
        seal_release_check "$root" "$content" live || { SEAL_WHY="after the build: $SEAL_WHY"; return 1; }
    fi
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
