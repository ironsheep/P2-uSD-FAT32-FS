#!/usr/bin/env bash
#
# check_suite_audits.sh -- has every regression suite had its once-through: a deep audit and an independent
# adversarial audit, each clean (every finding repaired and gated)?
#
# The rule (Stephen, 2026-11-23): every file gets its readings once. A file with a clean deep row and a clean
# adversarial row is checked off for good; a later change to it is verified by its run, the machine checks and the
# seeded-fault campaign, never by another reading. The record is tools/suite_audit_ledger.tsv (its header says how a
# row is made).
#
# Usage:
#   tools/check_suite_audits.sh                every suite in tools/run_regression.sh's SUITES array, plus the
#                                              framework (src/regression-tests/isp_rt_*.spin2), the apparatus
#                                              (src/regression-tests/apparatus/RT_apparatus_*.spin2) and every
#                                              file the ledger's roster lines name: one line each, then a count
#                                              per state
#   tools/check_suite_audits.sh --sheet FILE   every suite or apparatus program the run sheet names
#                                              (SD_RT_*_tests and RT_apparatus_* tokens), and every roster file
#                                              whose name, with or without its extension, the sheet holds as a
#                                              word: one line each. Only the visit being sent is read: the sheet
#                                              up to its first "# DONE" or "# (WITHDRAWN" heading. A runner the
#                                              sheet names stands for what it runs (catalog_pass.sh: each binary
#                                              its --list-binaries prints; run_apparatus.sh: every apparatus
#                                              program), every program brings in the objects it reaches through
#                                              OBJ lines (the driver excepted), and a sheet naming any suite or
#                                              apparatus program is judged on the framework (isp_rt_*.spin2) too.
#                                              A bench sheet must pass this. A run_regression.sh line is read as the
#                                              runner reads it: a trailing backslash joins the next line, every
#                                              --only on it is judged (the runner takes the last), quotes and trailing
#                                              punctuation are stripped, and a list element that is not a plain name
#                                              refuses the sheet (exit 1, the line shown). A line with no --only,
#                                              other than --compile-only, --reformat-only and --help, is judged as
#                                              the runner's whole roster (its SUITES array, plus format and fsck
#                                              with --include-format), so a full-sweep sheet needs every roster suite
#                                              CLEAN
#
# DEBUG-DATA RECORD. Before anything else, --sheet refuses (exit 1, the command to run named) a sheet whose suites have no
# recorded pass of tools/check_debug_cap.sh for the current source scope, compiler and checker: one record per suite the
# sheet names, or the --suites record when it names none (tools/lib_cap_record.sh). A green run of that script at a clean
# source scope writes the record, and the flip to the bench reuses it instead of compiling every suite again.
#
# The survey block (charter section 7.5, the certification batches: one survey run of the next batch's
# uncertified suites comes last in a bench visit, and its reds are evidence, never a verdict). A heading line
# matching "^#+ .*SURVEY RUN" opens one; it runs to the next heading of the same or a higher level, or to the
# first "# DONE" or "# (WITHDRAWN". A suite named only inside a survey block is not judged CLEAN: it is listed as
# "SURVEY <file> (<its audit state>)" and does not fail the sheet. Three rules hold for it:
#   - every line of a survey block that names a suite runs it through run_regression.sh (the host card gate); a
#     line naming a suite and run_test.sh, or a suite and no runner at all, fails the sheet
#   - a suite named both in a survey block and outside one is judged as a certification suite (it must be CLEAN)
#   - the framework and apparatus files are judged exactly as without a survey block (a survey block's suites
#     bring in neither their framework nor their objects)
# UNDECLARED PROGRAMS. A sheet is refused (exit 1, each program named) when a program it names, judged or survey, calls
# ShowTestEndCounts() (prints the totals line) and never calls declareSuite(): tools/lib_verdict.sh fails such a run as
# "EXPECT: undeclared" and run_test.sh exits 5. An apparatus probe (src/regression-tests/apparatus/RT_apparatus_*) is
# excepted, as lib_verdict excepts it. The programs are the ones the sheet already resolves (tokens, roster names, a
# runner's binaries, OBJ closure), and also every diagnostic-tests/*.spin2 whose file stem the sheet holds as a word
# (a path, a .spin2 name, or a sealed <seal>/NNNN/<stem>.bin); only this rule widens, such a diagnostic is not added to
# the audit-judged files. A comment is a single-quote line comment or a { } block (a {{ }} doc block included, nested,
# possibly over many lines); #ifdef arms are not told apart, so a declareSuite() in one arm counts for every arm.
# tools/check_suite_declarations.sh reports the same programs tree-wide as UNDECLARED lines.
# The smoke rule: a judged sheet line holding both run_test.sh and SD_RT_smoke_tests, anywhere on the line, is
# refused, in a survey block or out of one; the smoke suite runs only through run_regression.sh.
#
# SEALED LINES. The bench compiles nothing (tools/lib_seal.sh), so --sheet refuses (exit 1) every bench runner line of
# the visit that does not run from a seal the sheet pins. A bench line of run_test.sh must be --download-only <binary>
# with --manifest-md5; one of run_regression.sh, run_apparatus.sh, seed_campaign.sh, catalog_pass.sh or
# run_shipped_programs.sh must carry --manifest <file> and --manifest-md5; and the --manifest-md5 must be the md5 the
# sheet's own preflight table gives that manifest, in a row "| `<manifest, from tools/>` | `<md5>` |" (run_test.sh's
# manifest is <seal>/manifest.tsv beside its binary's directory). The container and no-hardware forms are not bench
# lines: run_test.sh --build-only; run_regression.sh --compile-only, --help, --seal; run_apparatus.sh --list,
# --build-only, --seal; seed_campaign.sh --summary, --selftest, --dry-run, --prebuild; catalog_pass.sh --dry-run,
# --list-binaries, --write-md5-table, --seal; run_shipped_programs.sh --list, --judge, --self-test, --build-only, --seal.
# Any other run_<name>.sh invocation has no sealed path and is refused. The one program the bench still builds, the
# restore write-back vehicle, is run_regression.sh's own and never a sheet line. An invocation is found as below (the
# runner's name as a path, after bash or sh, at the start of a line, or followed by an option); prose naming a runner is
# not one.
#
# SEALED SOURCES. Each "run_test.sh --download-only <seal>/NNNN/<name>.bin" line of the sheet is resolved through
# <seal>/manifest.tsv (from tools/): the row whose file is NNNN/<name>.bin, column src. That source is judged with the
# sheet, for the audit state and for the undeclared rule. The sheet is refused (exit 1, the line shown) when the manifest
# or the row cannot be found, or the source is none of: a suite (SD_RT_*_tests), an apparatus program, a roster file, or
# a file already in what the sheet is judged on (an object a judged program includes).
#
# The roster lines. A line of the ledger "#roster<TAB><file><TAB><what>" names a file the gate reports
# beside the suites: a utility, a bench instrument, a host tool, or a suite not yet in run_regression.sh.
# It is a comment to the row parser, so a file is listed, as NEVER, before any audit of it exists. A
# suite only finds its way into the default listing through run_regression.sh's SUITES array or a roster
# line; --sheet finds any SD_RT_*_tests token by itself.
#   tools/check_suite_audits.sh --diff FILE    the git diff of FILE since the commit of its latest audit row
#
# The confirm kind. A confirm row records one fresh reader of a repair made during the once-through. It is kept
# as history and never changes a file's state.
#
# States:
#   CLEAN     a clean deep row and a clean adversarial row; the file exists and is tracked. Later edits do not
#             undo it; the line counts changed since the pair are shown for information
#   PARTIAL   some audit is on record, but a kind is missing or no row of it is clean
#   NEVER     no audit row at all, or the file named is not found or not tracked by git
#
# Exit:  0 every file named is CLEAN | 1 at least one is not (or --diff has nothing to diff against)
#        2 the gate could not judge: bad usage, an unreadable roster or ledger, a malformed ledger row, a ledger
#          commit git cannot resolve. Exit 2 is not a pass.
#
# Bash 3.2 clean: no associative arrays, no mapfile, no case-changing expansions, no process substitution.

set -o pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LEDGER="$ROOT/tools/suite_audit_ledger.tsv"
ROSTER="$ROOT/tools/run_regression.sh"
SUITE_DIR="src/regression-tests"
APPARATUS_DIR="src/regression-tests/apparatus"
TAB="$(printf '\t')"

N_CLEAN=0; N_PARTIAL=0; N_NEVER=0
LEDGER_FAULT=0

usage() {
    sed -n '/^# Usage:/,/^# States:/p' "${BASH_SOURCE[0]}" | sed '$d' | sed 's/^# \{0,1\}//' >&2
    exit 2
}

gitr() { git -C "$ROOT" "$@"; }

# resolve_commit <rev> -> full sha on stdout, status 1 when git cannot resolve it
resolve_commit() { gitr rev-parse -q --verify "$1^{commit}" 2>/dev/null; }

# later <shaA> <shaB> -> the later of the two (an empty A yields B). Divergent commits fall back to commit time.
later() {
    local a="$1" b="$2" ta tb
    if [ -z "$a" ]; then echo "$b"; return; fi
    if [ -z "$b" ] || [ "$a" = "$b" ]; then echo "$a"; return; fi
    if gitr merge-base --is-ancestor "$a" "$b" 2>/dev/null; then echo "$b"; return; fi
    if gitr merge-base --is-ancestor "$b" "$a" 2>/dev/null; then echo "$a"; return; fi
    ta=$(gitr log -1 --format=%ct "$a" 2>/dev/null)
    tb=$(gitr log -1 --format=%ct "$b" 2>/dev/null)
    if [ "${tb:-0}" -gt "${ta:-0}" ]; then echo "$b"; else echo "$a"; fi
}

# rank <outcome> -> a number, higher is closer to clean
rank() {
    case "$1" in
        clean) echo 3 ;;
        repaired-unverified) echo 2 ;;
        findings-open) echo 1 ;;
        *) echo 0 ;;
    esac
}

# ---- the ledger ---------------------------------------------------------------------------------------
check_ledger() {
    if [ ! -r "$LEDGER" ]; then
        echo "check_suite_audits: cannot read $LEDGER" >&2
        return 1
    fi
    awk -F'\t' '
        /^#roster/ {
            if ($1 != "#roster" || NF < 2 || $2 == "") { printf "check_suite_audits: ledger line %d is a malformed roster line (#roster<TAB>file<TAB>what)\n", NR > "/dev/stderr"; n++ }
            next
        }
        /^[ \t]*#/ { next }
        /^[ \t]*$/ { next }
        {
            bad = 0
            if (NF != 6) bad = 1
            else {
                for (i = 1; i <= 6; i++) if ($i == "") bad = 1
                if ($2 != "deep" && $2 != "adversarial" && $2 != "confirm") bad = 1
                if ($5 != "clean" && $5 != "repaired-unverified" && $5 != "findings-open") bad = 1
            }
            if (bad) { printf "check_suite_audits: ledger line %d is malformed (6 tab-separated columns, kind deep|adversarial|confirm, outcome clean|repaired-unverified|findings-open)\n", NR > "/dev/stderr"; n++ }
        }
        END { exit (n > 0) }
    ' "$LEDGER"
}

# rows_for <repo-relative file> -> that file's ledger rows
rows_for() {
    awk -F'\t' -v f="$1" '/^[ \t]*#/ { next } $1 == f { print }' "$LEDGER"
}

# ---- the state of one file ----------------------------------------------------------------------------
# audit_state <repo-relative file>  sets STATE and DETAIL, and bumps the counters
audit_state() {
    local file="$1" rows line f kind commit doc outcome note sha
    local deep_best="none" adv_best="none" deep_sha="" adv_sha="" latest="" nrows=0 r
    local how="deep and adversarial clean"
    local at ref added removed numstat

    rows=$(rows_for "$file")
    if [ -n "$rows" ]; then
        while IFS="$TAB" read -r f kind commit doc outcome note; do
            [ -n "$f" ] || continue
            nrows=$((nrows + 1))
            if ! sha=$(resolve_commit "$commit"); then
                echo "check_suite_audits: ledger row for $file ($doc): git cannot resolve commit '$commit'" >&2
                LEDGER_FAULT=1
                continue
            fi
            latest=$(later "$latest" "$sha")
            r=$(rank "$outcome")
            if [ "$kind" = "confirm" ]; then
                :
            elif [ "$kind" = "deep" ]; then
                if [ "$r" -gt "$(rank "$deep_best")" ] || [ "$deep_best" = "none" ]; then deep_best="$outcome"; fi
                if [ "$outcome" = "clean" ]; then deep_sha=$(later "$deep_sha" "$sha"); fi
            else
                if [ "$r" -gt "$(rank "$adv_best")" ] || [ "$adv_best" = "none" ]; then adv_best="$outcome"; fi
                if [ "$outcome" = "clean" ]; then adv_sha=$(later "$adv_sha" "$sha"); fi
            fi
        done <<EOF
$rows
EOF
    fi

    if [ "$nrows" -eq 0 ]; then
        if [ ! -f "$ROOT/$file" ]; then STATE="NEVER"; DETAIL="no audit on record; file not found"
        else STATE="NEVER"; DETAIL="no audit on record"; fi
        N_NEVER=$((N_NEVER + 1))
        return
    fi

    if [ -z "$deep_sha" ] || [ -z "$adv_sha" ]; then
        STATE="PARTIAL"
        DETAIL="deep=$deep_best adversarial=$adv_best"
        N_PARTIAL=$((N_PARTIAL + 1))
        return
    fi

    ref=$(later "$deep_sha" "$adv_sha")
    at=$(gitr rev-parse --short=7 "$ref")

    if [ ! -f "$ROOT/$file" ]; then
        STATE="NEVER"; DETAIL="audited at $at; file not found now (deleted or renamed since)"
        N_NEVER=$((N_NEVER + 1))
        return
    fi
    if ! gitr ls-files --error-unmatch -- "$file" >/dev/null 2>&1; then
        STATE="NEVER"; DETAIL="audited at $at; file is not tracked by git now"
        N_NEVER=$((N_NEVER + 1))
        return
    fi
    STATE="CLEAN"
    if gitr diff --quiet "$ref" -- "$file" 2>/dev/null; then
        DETAIL="$how at $at, unchanged since"
    else
        numstat=$(gitr diff --numstat "$ref" -- "$file" 2>/dev/null | head -1)
        added=$(printf '%s' "$numstat" | cut -f1)
        removed=$(printf '%s' "$numstat" | cut -f2)
        DETAIL="$how at $at; +${added:-?} -${removed:-?} lines since"
    fi
    N_CLEAN=$((N_CLEAN + 1))
}

report_file() {
    audit_state "$1"
    printf '%-8s %s  (%s)\n' "$STATE" "$1" "$DETAIL"
}

print_counts() {
    echo "--"
    echo "CLEAN $N_CLEAN   PARTIAL $N_PARTIAL   NEVER $N_NEVER   (files $((N_CLEAN + N_PARTIAL + N_NEVER)))"
}

# finish: exit 2 on a ledger fault, 1 if anything is not CLEAN, else 0
finish() {
    local total=$((N_CLEAN + N_PARTIAL + N_NEVER))
    if [ "$LEDGER_FAULT" -ne 0 ]; then
        echo "RESULT: UNREAD -- the ledger names a commit git cannot resolve; nothing is proved"
        exit 2
    fi
    if [ "$total" -ne "$N_CLEAN" ]; then
        echo "RESULT: FAIL -- $((total - N_CLEAN)) of $total not CLEAN"
        exit 1
    fi
    echo "RESULT: PASS -- all $total CLEAN"
    exit 0
}

# ---- the roster ---------------------------------------------------------------------------------------
# roster_suites -> one suite file name per line, from the SUITES array of run_regression.sh
roster_suites() {
    awk '/^SUITES=\(/ { on = 1 } /^TOTAL_SUITES=/ { on = 0 } on' "$ROSTER" \
        | grep -E '^[[:space:]]*(SUITES\+=\()?"[A-Za-z0-9_]+\.spin2:[0-9]+"' \
        | sed -E 's/^[[:space:]]*(SUITES\+=\()?"([A-Za-z0-9_]+\.spin2):[0-9]+".*/\2/'
}

# roster_files -> the repo-relative files the ledger's #roster lines name, one per line, in ledger order
roster_files() {
    awk -F'\t' '$1 == "#roster" && $2 != "" { print $2 }' "$LEDGER"
}

# REPORTED holds every file already reported, one per line, so a file named twice is listed once
REPORTED=""
report_once() {
    if printf '%s\n' "$REPORTED" | grep -Fxq -- "$1"; then return; fi
    REPORTED="$REPORTED
$1"
    report_file "$1"
}

# normalize a path argument to repo-relative; prints it
rel_path() {
    local p="$1" d b
    case "$p" in
        "$ROOT"/*) echo "${p#$ROOT/}"; return ;;
    esac
    if [ ! -e "$ROOT/$p" ] && [ -f "$p" ]; then
        d="$(cd "$(dirname "$p")" && pwd)"; b="$(basename "$p")"
        case "$d" in
            "$ROOT") echo "$b" ;;
            "$ROOT"/*) echo "${d#$ROOT/}/$b" ;;
            *) echo "$p" ;;
        esac
        return
    fi
    echo "$p"
}

# ---- modes --------------------------------------------------------------------------------------------
mode_all() {
    local names name f extra
    if [ ! -r "$ROSTER" ]; then
        echo "check_suite_audits: cannot read the roster $ROSTER" >&2; exit 2
    fi
    names=$(roster_suites)
    if [ -z "$names" ]; then
        echo "check_suite_audits: no suite found in the SUITES array of $ROSTER" >&2; exit 2
    fi
    extra=$(roster_files)
    echo "roster: $(printf '%s\n' "$names" | wc -l | tr -d ' ') suites from tools/run_regression.sh, plus the framework and apparatus files, plus $(printf '%s' "$extra" | grep -c . ) file(s) from the ledger's roster lines"
    while IFS= read -r name; do
        [ -n "$name" ] || continue
        report_once "$SUITE_DIR/$name"
    done <<EOF
$names
EOF
    for f in "$ROOT/$SUITE_DIR"/isp_rt_*.spin2 "$ROOT/$APPARATUS_DIR"/RT_apparatus_*.spin2; do
        [ -f "$f" ] || continue
        report_once "${f#$ROOT/}"
    done
    while IFS= read -r f; do
        [ -n "$f" ] || continue
        report_once "$f"
    done <<EOF
$extra
EOF
    print_counts
    finish
}

# obj_find <name> <referencing file>: the repo-relative path of the object a program names, searched where the
# compiler's include paths look (the referencing file's own directory first); empty when it is in none of them
obj_find() {
    local name="$1" from_dir d
    from_dir=$(dirname "$2")
    for d in "$from_dir" src src/UTILS src/DEMO "$SUITE_DIR" diagnostic-tests; do
        if [ -f "$ROOT/$d/$name.spin2" ]; then
            echo "$d/$name.spin2"; return
        fi
    done
}

# obj_closure <newline-separated repo-relative files>: the files, plus every .spin2 object they reach through OBJ
# lines, the driver excepted
obj_closure() {
    local all="$1" todo="$1" next f line name path
    while [ -n "$todo" ]; do
        next=""
        while IFS= read -r f; do
            case "$f" in *.spin2) ;; *) continue ;; esac
            [ -f "$ROOT/$f" ] || continue
            while IFS= read -r line; do
                name=$(printf '%s\n' "$line" | sed -n 's/.*"\([^"]*\)".*/\1/p')
                name=$(basename "$name" .spin2)
                [ -n "$name" ] || continue
                [ "$name" = "micro_sd_fat32_fs" ] && continue
                path=$(obj_find "$name" "$f")
                [ -n "$path" ] || continue
                if ! printf '%s\n' "$all" | grep -qxF -- "$path"; then
                    all="$all
$path"
                    next="$next
$path"
                fi
            done <<EOF
$(grep -E '^[[:space:]]*[A-Za-z_0-9]+(\[[^]]*\])?[[:space:]]*:[[:space:]]*"[^"]+"' "$ROOT/$f")
EOF
        done <<EOF
$todo
EOF
        todo=$(printf '%s\n' "$next" | grep .)
    done
    printf '%s\n' "$all"
}

# report_survey <newline-separated repo-relative files>: each as "SURVEY <file> (<audit state>: <detail>)". A survey
# suite is evidence only, so it is not counted and cannot fail the sheet (a ledger fault still does).
report_survey() {
    local f c p n
    [ -n "$1" ] || return 0
    c=$N_CLEAN; p=$N_PARTIAL; n=$N_NEVER
    while IFS= read -r f; do
        [ -n "$f" ] || continue
        audit_state "$f"
        printf 'SURVEY   %s  (%s: %s)\n' "$f" "$STATE" "$DETAIL"
    done <<EOF
$1
EOF
    N_CLEAN=$c; N_PARTIAL=$p; N_NEVER=$n
}

# sealed_rule_awk: reads the visit's text on stdin and prints one line for each bench runner invocation that does not run
# from a seal the sheet pins (SEALED LINES in the header); nothing when every one does. An invocation is found as the
# --sheet survey reading finds one: the runner's name written as a path (./ or tools/), after bash or sh, at the start of
# a line, or followed by an option; its words run to the end of the line or the first backtick, &&, ; or |.
sealed_rule_awk() {
    awk '
        function trimsp(s) { sub(/^[ \t]+/, "", s); sub(/[ \t]+$/, "", s); return s }
        function has(w,   j) { for (j = 1; j <= nt; j++) if (tk[j] == w) return 1; return 0 }
        function after(w,   j) { for (j = 1; j < nt; j++) if (tk[j] == w) return tk[j + 1]; return "" }
        function dirof(p) { sub(/\/[^\/]*$/, "", p); return p }
        { lines[++nl] = $0 }
        # the preflight table pin rows: | `<path>` | `<32 hex>` |
        match($0, /^\| `[^`]+` \| `[0-9a-f]+` \|/) {
            r = substr($0, RSTART, RLENGTH); split(r, cell, "`"); if (length(cell[4]) == 32) pin[cell[2]] = cell[4]
        }
        END {
            for (i = 1; i <= nl; i++) {
                line = lines[i]; rest = line
                while (match(rest, /(run_[A-Za-z0-9_]+|seed_campaign|catalog_pass)\.sh/)) {
                    name = substr(rest, RSTART, RLENGTH)
                    before = substr(line, 1, length(line) - length(rest) + RSTART - 1)
                    seg = substr(rest, RSTART + RLENGTH)
                    rest = seg
                    cut = length(seg) + 1
                    p = index(seg, "`");  if (p > 0 && p < cut) cut = p
                    p = index(seg, "&&"); if (p > 0 && p < cut) cut = p
                    p = index(seg, ";");  if (p > 0 && p < cut) cut = p
                    p = index(seg, "|");  if (p > 0 && p < cut) cut = p
                    seg = trimsp(substr(seg, 1, cut - 1))
                    nt = split(seg, tk, /[ \t]+/)
                    isinv = 0
                    if (before ~ /(\.\/|\/)$/ || before ~ /(^|[ \t`(])(bash|sh)[ \t]+$/ || before ~ /^[ \t`$>]*$/) isinv = 1
                    for (j = 1; j <= nt; j++) if (tk[j] ~ /^--?[A-Za-z]/) isinv = 1
                    if (!isinv) continue
                    # the container-side and no-hardware forms
                    if (name == "run_test.sh" && has("--build-only")) continue
                    if (name == "run_regression.sh" && (has("--compile-only") || has("--help") || has("-h") || has("--seal"))) continue
                    if (name == "run_apparatus.sh" && (has("--list") || has("--build-only") || has("--compile-only") || has("--seal"))) continue
                    if (name == "seed_campaign.sh" && (has("--summary") || has("--selftest") || has("--dry-run") || has("--prebuild"))) continue
                    if (name == "catalog_pass.sh" && (has("--dry-run") || has("--list-binaries") || has("--write-md5-table") || has("--seal"))) continue
                    if (name == "run_shipped_programs.sh" && (has("--list") || has("--judge") || has("--self-test") || has("--build-only") || has("--seal"))) continue
                    known = (name == "run_test.sh" || name == "run_regression.sh" || name == "run_apparatus.sh" || name == "seed_campaign.sh" || name == "catalog_pass.sh" || name == "run_shipped_programs.sh")
                    if (!known) { print name ": no sealed path: it compiles on the bench: " line; continue }
                    md = after("--manifest-md5")
                    if (name == "run_test.sh") {
                        bin = after("--download-only")
                        if (bin == "") { print "run_test.sh without --download-only compiles on the bench: " line; continue }
                        man = dirof(dirof(bin)) "/manifest.tsv"
                    } else {
                        man = after("--manifest")
                        if (man == "") { print name " without --manifest compiles on the bench: " line; continue }
                    }
                    if (length(md) != 32 || md !~ /^[0-9a-f]+$/) { print name " without --manifest-md5 <32 hex>: " line; continue }
                    if (!(man in pin)) { print name ": the sheet has no preflight row | `" man "` | `<md5>` | for its manifest: " line; continue }
                    if (pin[man] != md) { print name ": --manifest-md5 " md " is not the preflight row of " man " (" pin[man] "): " line; continue }
                }
            }
        }'
}

# prints_totals_undeclared <repo-relative file>: status 0 when the file calls ShowTestEndCounts() and never calls
# declareSuite(). Comments (a single quote outside a string starts one; a { outside a string opens a block comment,
# which nests and may span lines) and the PUB/PRI definition lines are not calls. #ifdef arms are not told apart.
prints_totals_undeclared() {
    [ -f "$ROOT/$1" ] || return 1
    awk '
        {
            s = $0; q = 0; out = ""
            for (i = 1; i <= length(s); i++) {
                c = substr(s, i, 1)
                if (bd > 0) {
                    if (c == "{") bd++
                    else if (c == "}") bd--
                    continue
                }
                if (c == "\"") q = !q
                if (!q && c == "\047") break
                if (!q && c == "{") { bd++; continue }
                out = out c
            }
            if (out ~ /^[ \t]*(PUB|PRI)[ \t]/) next
            if (out ~ /ShowTestEndCounts[ \t]*\(/) totals = 1
            if (out ~ /declareSuite[ \t]*\(/) declared = 1
        }
        END { exit !(totals && !declared) }' "$ROOT/$1"
}

# sheet_cap_record <sheet>: refuses (exit 1) a sheet whose suites have no recorded pass of the DEBUG-data gate for the
# current source scope, compiler and checker (tools/lib_cap_record.sh). The suites are the ones the flip hook checks
# (tools/baton_pre_flip_hook.sh): every SD_RT_*_tests.spin2 name in the sheet, or all of them when it names none.
# A record is written by a green tools/check_debug_cap.sh run at a clean source scope, which is what a flip then reuses.
sheet_cap_record() {
    local sheet="$1" suites suite sha dirty missing=""
    . "$ROOT/tools/lib_scope.sh" || { echo "check_suite_audits: cannot source lib_scope.sh" >&2; exit 2; }
    . "$ROOT/tools/lib_cap_record.sh" || { echo "check_suite_audits: cannot source lib_cap_record.sh" >&2; exit 2; }
    scope_load "$ROOT" || exit 2
    CAP_ROOT="$ROOT"
    dirty=$(cap_scope_dirty "${SOURCE_SCOPE[@]}")
    if [ -n "$dirty" ]; then
        echo "check_suite_audits: the source scope (${SOURCE_SCOPE_JOINED}) is not clean, so no DEBUG-data gate record holds for it:" >&2
        printf '%s\n' "$dirty" >&2
        exit 1
    fi
    sha=$(cap_scope_sha "${SOURCE_SCOPE[@]}")
    if [ -z "$sha" ]; then
        echo "check_suite_audits: git gave no commit for the source scope" >&2; exit 2
    fi
    cap_key "$ROOT/tools" "$sha"
    if [ -z "$CAP_COMPILER" ]; then
        echo "check_suite_audits: the compiler version is unreadable (pnut-ts --version), so no DEBUG-data gate record can match" >&2
        exit 1
    fi
    suites=$(grep -o 'SD_RT_[a-z0-9_]*_tests\.spin2' "$sheet" | sort -u || true)
    if [ -z "$suites" ]; then
        cap_record_matches "$ROOT/tools" ALL-SUITES || missing="$missing
  tools/check_debug_cap.sh --suites"
    else
        for suite in $suites; do
            cap_record_matches "$ROOT/tools" "$suite" || missing="$missing
  tools/check_debug_cap.sh src/regression-tests/$suite"
        done
    fi
    if [ -n "$missing" ]; then
        echo "check_suite_audits: the sheet has no recorded DEBUG-data gate pass for the current source scope ($sha), compiler (${CAP_COMPILER}) and checker; run, then seal again:" >&2
        printf '%s\n' "$missing" | grep . >&2
        exit 1
    fi
}

# sheet_retrospective <sheet>: refuses (exit 1) a sheet whose heading "# CROSSING <N> ..." names a crossing whose
# predecessor, N-1, has no "## Retrospective <dash> crossing <N-1>" heading in the process-velocity audit (the dash a
# hyphen, an en dash or an em dash; text after the number is allowed, a longer number is not the same crossing). Only
# the visit being sent is read: the sheet up to its first "# DONE" or "# (WITHDRAWN" line. The first "#" or "##"
# heading of that text holding the word crossing (any case) must be the "# CROSSING <N>" form, or the sheet is refused
# as a crossing it cannot read. A sheet with no such heading is not judged by this rule.
sheet_retrospective() {
    local sheet="$1" visit first n prev audit="$ROOT/DOCs/Analysis/PROCESS-VELOCITY-AUDIT-2026-11-12.md"
    visit=$(awk '/^# (DONE|\(WITHDRAWN)/ { exit } { print }' "$sheet")
    first=$(printf '%s\n' "$visit" | grep -iE '^##? .*crossing' | head -1 || true)
    [ -n "$first" ] || return 0
    if ! printf '%s\n' "$first" | grep -qE '^# CROSSING [0-9]+([^0-9].*)?$'; then
        echo "check_suite_audits: the sheet has a heading naming a crossing that is not the form '# CROSSING <number> ...', so its previous crossing cannot be read: $first" >&2
        exit 1
    fi
    n=$(printf '%s\n' "$first" | sed -E 's/^# CROSSING ([0-9]+).*$/\1/')
    prev=$((10#$n - 1))
    if [ ! -r "$audit" ] || ! LC_ALL=C grep -qE "^## Retrospective (-|–|—) crossing $prev([^0-9].*)?\$" "$audit"; then
        echo "check_suite_audits: the sheet is crossing $n, and crossing $prev has no retrospective ('## Retrospective — crossing $prev' in ${audit#"$ROOT"/}); write it before this sheet is sent" >&2
        exit 1
    fi
}

mode_sheet() {
    local sheet="$1" toks tok files f base stem text listed smoke_steps unsealed undeclared
    local marked survey_text main_text survey_toks survey_files survey_bad
    if [ ! -r "$sheet" ]; then
        echo "check_suite_audits: cannot read the sheet '$sheet'" >&2; exit 2
    fi
    sheet_retrospective "$sheet"
    sheet_cap_record "$sheet"
    # Only the visit being sent is judged: the sheet up to its first finished or withdrawn block ("# DONE ..." or
    # "# (WITHDRAWN ..."), which are kept below the current one for reference and are not run again.
    # A line ending in a backslash is joined to the next one (the shell reads them as one command line), except that a
    # heading is never joined into the line above it.
    text=$(awk '
        /^# (DONE|\(WITHDRAWN)/ { exit }
        {
            s = $0
            if (pend && s ~ /^#/) { print acc; pend = 0 }
            if (pend) s = acc " " s
            if (s ~ /\\[ \t]*$/) { sub(/\\[ \t]*$/, "", s); acc = s; pend = 1; next }
            pend = 0
            print s
        }
        END { if (pend) print acc }' "$sheet")
    # The smoke suite has a build (no register tier) with no gate on the target, and tools/run_test.sh has none: the
    # card gate is tools/run_regression.sh's. A line that holds both run_test.sh and the smoke suite is refused.
    smoke_steps=$(printf '%s\n' "$text" | grep -n -E 'run_test\.sh.*SD_RT_smoke_tests|SD_RT_smoke_tests.*run_test\.sh' || true)
    if [ -n "$smoke_steps" ]; then
        echo "check_suite_audits: the sheet runs SD_RT_smoke_tests through run_test.sh; it must run through run_regression.sh (--only smoke), which holds the card gate. A --flags <set> line also runs it, and this gate judges such a line as the whole roster:" >&2
        printf '%s\n' "$smoke_steps" | sed 's/^/  sheet line /' >&2
        exit 1
    fi
    # The sealed rule: the bench compiles nothing, so every bench runner line runs from a seal (SEALED LINES in the
    # header), and its --manifest-md5 is the md5 the sheet's own preflight table gives that manifest.
    unsealed=$(printf '%s\n' "$text" | sealed_rule_awk)
    if [ -n "$unsealed" ]; then
        echo "check_suite_audits: the sheet holds bench runner lines that do not run from a seal the sheet pins:" >&2
        printf '%s\n' "$unsealed" | sed 's/^/  /' >&2
        exit 1
    fi
    # A survey block ("^#+ .*SURVEY RUN" heading, to the next heading of the same or a higher level) holds suites run
    # for evidence only. Each line is marked S (inside one) or M (outside), and the two texts are split apart.
    # A run_regression.sh line names its suites by their short names after --only (--only smoke,fsck): each is
    # appended to the line as its SD_RT_<name>_tests token, so it is judged where the line stands, a survey suite
    # inside a survey block and a certification suite outside one. A name already written in full is on the line.
    # The runner takes the last --only on a command line; the gate reads every one, strips quotes and trailing
    # punctuation, and refuses the sheet (exit 1) when an element left is not a plain name. A command line with no
    # --only that runs suites (anything but --compile-only, --reformat-only and --help) stands for the runner's whole
    # roster: every suite of its SUITES array, plus format and fsck with --include-format. An invocation is the
    # runner's name written as a path (./ or tools/), after bash or sh, at the start of a line, or followed by an option.
    sweep_base=$(roster_suites 2>/dev/null | sed 's/\.spin2$//' | grep -v -E '^SD_RT_(format|fsck)_tests$' | tr '\n' ' ' || true)
    marked=$(printf '%s\n' "$text" | awk -v base="$sweep_base" '
        function trimsp(s) { sub(/^[ \t]+/, "", s); sub(/[ \t]+$/, "", s); return s }
        function isq(c) { return (c == "\"" || c == "\047") }
        function stripq(s,   c) {
            s = trimsp(s)
            while (length(s) > 0 && (isq(substr(s, 1, 1)) || substr(s, 1, 1) == "(" || substr(s, 1, 1) == "[")) s = trimsp(substr(s, 2))
            while (length(s) > 0) {
                c = substr(s, length(s), 1)
                if (isq(c) || index(".,;:)]}*!?", c) > 0) s = trimsp(substr(s, 1, length(s) - 1))
                else break
            }
            return s
        }
        function judge(line,   rest, consumed, before, seg, cut, p, isinv, tk, nt, j, t, arg, qc, k, closed, cl, n, el, i, e, incf, skip, hasonly, extra) {
            extra = ""; BADMSG = ""; hasonly = 0; incf = 0; skip = 0
            rest = line
            while (match(rest, /run_regression\.sh/)) {
                consumed = length(line) - length(rest)
                before = substr(line, 1, consumed + RSTART - 1)
                seg = substr(rest, RSTART + RLENGTH)
                rest = seg
                cut = length(seg) + 1
                p = index(seg, "`");  if (p > 0 && p < cut) cut = p
                p = index(seg, "&&"); if (p > 0 && p < cut) cut = p
                p = index(seg, ";");  if (p > 0 && p < cut) cut = p
                p = index(seg, "|");  if (p > 0 && p < cut) cut = p
                seg = substr(seg, 1, cut - 1)
                nt = split(seg, tk, /[ \t]+/)
                isinv = 0
                if (before ~ /(\.\/|\/)$/ || before ~ /(^|[ \t`(])(bash|sh)[ \t]+$/ || before ~ /^[ \t`$>]*$/) isinv = 1
                for (j = 1; j <= nt; j++) if (tk[j] ~ /^--?[A-Za-z]/) isinv = 1
                if (!isinv) continue
                hasonly = 0; incf = 0; skip = 0
                for (j = 1; j <= nt; j++) {
                    t = tk[j]
                    if (t == "") continue
                    if (t == "--include-format") incf = 1
                    else if (t == "--compile-only" || t == "--reformat-only" || t == "--help" || t == "-h") skip = 1
                    else if (t == "--only" || substr(t, 1, 7) == "--only=") {
                        hasonly = 1
                        if (t == "--only") {
                            arg = ""
                            for (j = j + 1; j <= nt; j++) if (tk[j] != "") { arg = tk[j]; break }
                        } else arg = substr(t, 8)
                        if (arg == "") { BADMSG = "--only names no list"; return "" }
                        qc = substr(arg, 1, 1)
                        if (isq(qc)) {
                            closed = (index(substr(arg, 2), qc) > 0)
                            for (k = j + 1; !closed && k <= nt; k++) {
                                arg = arg " " tk[k]; j = k
                                if (index(tk[k], qc) > 0) closed = 1
                            }
                            if (!closed) { BADMSG = "--only has an unterminated quote"; return "" }
                        }
                        cl = stripq(arg)
                        if (cl == "") { BADMSG = "--only names no list"; return "" }
                        n = split(cl, el, ",")
                        for (i = 1; i <= n; i++) {
                            e = stripq(el[i])
                            if (e !~ /^[A-Za-z0-9_]+$/) { BADMSG = "--only element [" e "] is not a suite name"; return "" }
                            if (e !~ /^SD_RT_/) extra = extra " SD_RT_" e "_tests"
                        }
                    }
                }
                if (!hasonly && !skip) {
                    if (base == "") { BADMSG = "a run with no --only needs the roster, and tools/run_regression.sh has none"; return "" }
                    extra = extra " " base
                    if (incf) extra = extra " SD_RT_format_tests SD_RT_fsck_tests"
                }
            }
            return extra
        }
        /^#+ / {
            lvl = 0; while (substr($0, lvl + 1, 1) == "#") lvl++
            if (insv && lvl <= svl) insv = 0
            if (!insv && $0 ~ /^#+ .*SURVEY RUN/) { insv = 1; svl = lvl }
        }
        {
            line = $0
            if (line ~ /run_regression\.sh/) {
                x = judge(line)
                if (BADMSG != "") { print "B " BADMSG ": " line; next }
                line = line x
            }
            print (insv ? "S " : "M ") line
        }')
    survey_bad=$(printf '%s\n' "$marked" | sed -n 's/^B //p')
    if [ -n "$survey_bad" ]; then
        echo "check_suite_audits: the sheet holds a run_regression.sh line whose suites cannot be read, so they cannot be judged:" >&2
        printf '%s\n' "$survey_bad" | sed 's/^/  sheet line: /' >&2
        exit 1
    fi
    survey_text=$(printf '%s\n' "$marked" | sed -n 's/^S //p')
    main_text=$(printf '%s\n' "$marked" | sed -n 's/^M //p')
    survey_bad=$(printf '%s\n' "$survey_text" | grep -E 'SD_RT_[A-Za-z0-9_]+_tests' | grep -F 'run_test.sh' || true)
    if [ -n "$survey_bad" ]; then
        echo "check_suite_audits: a survey block runs a suite through run_test.sh; every survey suite must run through run_regression.sh (the host card gate):" >&2
        printf '%s\n' "$survey_bad" | sed 's/^/  survey line: /' >&2
        exit 1
    fi
    survey_bad=$(printf '%s\n' "$survey_text" | grep -E 'SD_RT_[A-Za-z0-9_]+_tests' | grep -v -F 'run_regression.sh' || true)
    if [ -n "$survey_bad" ]; then
        echo "check_suite_audits: a survey block line names a suite and no runner; every survey suite must run through run_regression.sh (the host card gate):" >&2
        printf '%s\n' "$survey_bad" | sed 's/^/  survey line: /' >&2
        exit 1
    fi
    survey_toks=$(printf '%s\n' "$survey_text" | grep -o -E 'SD_RT_[A-Za-z0-9_]+_tests' | sort -u)
    # what is judged: everything outside survey blocks, and a survey block's non-suite names (apparatus, roster, runners)
    text=$(printf '%s\n%s\n' "$main_text" "$(printf '%s\n' "$survey_text" | sed -E 's/SD_RT_[A-Za-z0-9_]+_tests//g')")
    files=""
    toks=$(printf '%s\n' "$text" | grep -o -E 'SD_RT_[A-Za-z0-9_]+_tests|RT_apparatus_[A-Za-z0-9]+(_[A-Za-z0-9]+)*' | sort -u)
    while IFS= read -r tok; do
        [ -n "$tok" ] || continue
        case "$tok" in
            SD_RT_*) files="$files
$SUITE_DIR/$tok.spin2" ;;
            *)       files="$files
$APPARATUS_DIR/$tok.spin2" ;;
        esac
    done <<EOF
$toks
EOF
    # a roster file the sheet names by its file name, or by that name without its extension
    while IFS= read -r f; do
        [ -n "$f" ] || continue
        base=$(basename "$f"); stem="${base%.*}"
        if printf '%s\n' "$text" | grep -q -w -F -- "$stem"; then
            files="$files
$f"
        fi
    done <<EOF
$(roster_files)
EOF
    # A runner the sheet names stands for every program it runs: catalog_pass.sh for each binary its --list-binaries
    # prints (a suite, a utility or an instrument), run_apparatus.sh for every apparatus program.
    if printf '%s\n' "$text" | grep -q -w -F -- "catalog_pass.sh"; then
        if [ ! -x "$ROOT/tools/catalog_pass.sh" ] || ! listed=$(cd "$ROOT/tools" && ./catalog_pass.sh --list-binaries 2>/dev/null); then
            echo "check_suite_audits: the sheet names catalog_pass.sh, and its --list-binaries could not be read" >&2; exit 2
        fi
        while IFS= read -r f; do
            [ -n "$f" ] || continue
            f="${f#../}"
            files="$files
${f%.bin}.spin2"
        done <<EOF
$listed
EOF
    fi
    if printf '%s\n' "$text" | grep -q -w -F -- "run_apparatus.sh"; then
        for f in "$ROOT/$APPARATUS_DIR"/RT_apparatus_*.spin2; do
            [ -f "$f" ] && files="$files
$APPARATUS_DIR/$(basename "$f")"
        done
    fi
    # Every program is judged on the objects it includes, and on the objects those include: an OBJ line
    # name : "file" (compile_one.sh's rule, matched loosely, so an error only adds a file). The driver is left
    # out, because it is what the programs test, not part of any instrument.
    files=$(obj_closure "$files")
    # Every sealed download resolves to its source: the line "run_test.sh --download-only <seal>/NNNN/<name>.bin" is
    # looked up in <seal>/manifest.tsv (from tools/, as the sheet's own commands run), the row whose file is
    # NNNN/<name>.bin, column src. The source is judged with the sheet. A manifest or row that cannot be found, or a
    # source that is not a suite, an apparatus program, a roster file or a file already in the judged set, refuses the
    # sheet: a program the gate cannot place is one it did not judge.
    dl_bad=""; dl_src=""
    dl_lines=$(printf '%s\n' "$text" | awk '
        {
            line = $0; rest = line
            while (match(rest, /run_test\.sh/)) {
                seg = substr(rest, RSTART + RLENGTH); rest = seg
                cut = length(seg) + 1
                p = index(seg, "`");  if (p > 0 && p < cut) cut = p
                p = index(seg, "&&"); if (p > 0 && p < cut) cut = p
                p = index(seg, ";");  if (p > 0 && p < cut) cut = p
                p = index(seg, "|");  if (p > 0 && p < cut) cut = p
                nt = split(substr(seg, 1, cut - 1), tk, /[ \t]+/)
                build = 0; bin = ""
                for (j = 1; j <= nt; j++) {
                    if (tk[j] == "--build-only") build = 1
                    if (tk[j] == "--download-only" && j < nt) bin = tk[j + 1]
                }
                gsub(/[`"\047,.)]+$/, "", bin); gsub(/^[`"\047(]+/, "", bin)
                if (bin != "" && !build) printf "%s\t%s\n", bin, line
            }
        }')
    roster_list=$(roster_files)
    while IFS="$TAB" read -r bin dl_line; do
        [ -n "$bin" ] || continue
        mfile=$(basename "$bin"); mnum=$(basename "$(dirname "$bin")")
        mpath="$(dirname "$(dirname "$bin")")/manifest.tsv"
        case "$mpath" in /*) ;; *) mpath="$ROOT/tools/$mpath" ;; esac
        if [ "$(dirname "$bin")" = "." ] || [ ! -r "$mpath" ]; then
            dl_bad="$dl_bad
  $dl_line   [no manifest at $mpath for $bin]"
            continue
        fi
        src=$(awk -F'\t' -v f="$mnum/$mfile" '/^[ \t]*#/ { next } $1 == f { print $5; exit }' "$mpath")
        if [ -z "$src" ]; then
            dl_bad="$dl_bad
  $dl_line   [$mpath has no row for $mnum/$mfile]"
            continue
        fi
        sbase=$(basename "$src")
        if printf '%s\n' "$sbase" | grep -q -E '^SD_RT_[A-Za-z0-9_]+_tests\.spin2$' \
            || printf '%s\n' "$src" | grep -q -E "^$APPARATUS_DIR/RT_apparatus_" \
            || printf '%s\n' "$roster_list" | grep -qxF -- "$src" \
            || printf '%s\n' "$files" | grep -qxF -- "$src"; then
            dl_src="$dl_src
$src"
        else
            dl_bad="$dl_bad
  $dl_line   [$bin is built from $src, which is not a suite, an apparatus program, a roster file or an object of a judged program]"
        fi
    done <<EOF
$dl_lines
EOF
    dl_bad=$(printf '%s\n' "$dl_bad" | grep . || true)
    if [ -n "$dl_bad" ]; then
        echo "check_suite_audits: the sheet downloads sealed binaries whose source the gate cannot place (each resolved through its seal's manifest.tsv, column src):" >&2
        printf '%s\n' "$dl_bad" >&2
        exit 1
    fi
    if [ -n "$dl_src" ]; then
        files=$(obj_closure "$files
$dl_src")
    fi
    # Every suite and apparatus program runs on the framework, so a sheet that names one is judged on it too.
    if printf '%s\n' "$files" | grep -q -E "^($SUITE_DIR|$APPARATUS_DIR)/(SD_RT_|RT_apparatus_)"; then
        for f in "$ROOT/$SUITE_DIR"/isp_rt_*.spin2; do
            [ -f "$f" ] && files="$files
$SUITE_DIR/$(basename "$f")"
        done
    fi
    files=$(printf '%s\n' "$files" | grep . | sort -u)
    # the survey-only suites: named in a survey block and nowhere that is judged
    survey_files=""
    while IFS= read -r tok; do
        [ -n "$tok" ] || continue
        if ! printf '%s\n' "$files" | grep -qxF -- "$SUITE_DIR/$tok.spin2"; then
            survey_files="$survey_files
$SUITE_DIR/$tok.spin2"
        fi
    done <<EOF
$survey_toks
EOF
    survey_files=$(printf '%s\n' "$survey_files" | grep . || true)
    # A program the sheet names (judged or survey) that prints the totals line and never declares is refused: the
    # host's reading scores it "EXPECT: undeclared" and the runner exits 5, whatever it passed.
    # The rule also covers every diagnostic the sheet names by its file stem as a word (a path, a .spin2 name, or a
    # sealed <seal>/NNNN/<stem>.bin), whether or not anything above resolved it. Only this rule widens: these programs
    # are not added to the audit-judged files.
    named_diag=""
    for f in "$ROOT/diagnostic-tests"/*.spin2; do
        [ -f "$f" ] || continue
        base=$(basename "$f"); stem="${base%.*}"
        if printf '%s\n' "$text" | grep -q -w -F -- "$stem"; then
            named_diag="$named_diag
diagnostic-tests/$base"
        fi
    done
    undeclared=""
    while IFS= read -r f; do
        [ -n "$f" ] || continue
        case "$f" in
            "$APPARATUS_DIR"/RT_apparatus_*.spin2) continue ;;
        esac
        if prints_totals_undeclared "$f"; then
            undeclared="$undeclared
  $f"
        fi
    done <<EOF
$(printf '%s\n%s\n%s\n' "$files" "$survey_files" "$named_diag" | grep . | sort -u)
EOF
    undeclared=$(printf '%s\n' "$undeclared" | grep . || true)
    if [ -n "$undeclared" ]; then
        echo "check_suite_audits: the sheet names programs that print the totals line (ShowTestEndCounts) and never call declareSuite(); the host scores such a run \"EXPECT: undeclared\" and run_test.sh exits 5. Make each declare, as a suite does (apparatus probes are excepted):" >&2
        printf '%s\n' "$undeclared" >&2
        exit 1
    fi
    if [ -z "$files" ]; then
        echo "sheet $sheet names no regression suite, no apparatus program and no roster file"
        report_survey "$survey_files"
        print_counts
        finish
    fi
    echo "sheet $sheet names $(printf '%s\n' "$files" | wc -l | tr -d ' ') suite, apparatus program or roster file(s)"
    while IFS= read -r f; do
        [ -n "$f" ] || continue
        report_once "$f"
    done <<EOF
$files
EOF
    report_survey "$survey_files"
    print_counts
    finish
}

mode_diff() {
    local file rows f kind commit doc outcome note sha latest="" latest_kind="" latest_doc="" at
    file="$(rel_path "$1")"
    rows=$(rows_for "$file")
    if [ -z "$rows" ]; then
        echo "check_suite_audits: $file has no audit on record; there is no commit to diff against (read the whole file)" >&2
        exit 1
    fi
    while IFS="$TAB" read -r f kind commit doc outcome note; do
        [ -n "$f" ] || continue
        if ! sha=$(resolve_commit "$commit"); then
            echo "check_suite_audits: ledger row for $file ($doc): git cannot resolve commit '$commit'" >&2
            LEDGER_FAULT=1
            continue
        fi
        if [ -z "$latest" ] || [ "$(later "$latest" "$sha")" = "$sha" ]; then
            latest="$sha"; latest_kind="$kind"; latest_doc="$doc"
        fi
    done <<EOF
$rows
EOF
    if [ -z "$latest" ]; then
        echo "check_suite_audits: no row for $file has a commit git can resolve" >&2
        exit 2
    fi
    at=$(gitr rev-parse --short=7 "$latest")
    echo "# $file since $at (the latest audit row: $latest_kind, $latest_doc)"
    gitr diff "$latest" -- "$file"
    exit 0
}

# ---- main ---------------------------------------------------------------------------------------------
check_ledger || exit 2
if ! gitr rev-parse --git-dir >/dev/null 2>&1; then
    echo "check_suite_audits: $ROOT is not a git work tree" >&2; exit 2
fi

case "${1:-}" in
    "")        [ $# -eq 0 ] || usage; mode_all ;;
    --sheet)   [ $# -eq 2 ] || usage; mode_sheet "$2" ;;
    --diff)    [ $# -eq 2 ] || usage; mode_diff "$2" ;;
    *)         usage ;;
esac
