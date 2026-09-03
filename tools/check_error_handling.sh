#!/usr/bin/env bash
#
# check_error_handling.sh — find places where a fallible call's status is thrown away.
#
# Fifth of the audit scripts. The other four look at documentation — numbers
# (check_doc_counts.sh), output strings (check_doc_claims.sh), the API surface
# (check_doc_api.sh) and source style (check_style.sh). None of them looks at whether
# the driver notices its own failures, and that gap is the cross-cutting root cause
# behind the July 2026 error-reporting audit
# (DOCs/Analysis/ERROR-REPORTING-AUDIT-2026-07-31.md).
#
# THE PATTERN THIS EXISTS TO CATCH. `writeSector()`, `readSector()`,
# `allocateCluster()` and `searchDirectory()` all return a status a call site may
# silently drop, and Spin2 issues no warning for an unused return value. Four of the
# five Tier-1 findings in that audit are the same mistake made in four places:
#
#     writeSector(fat_sec + result >> 7, BUF_FAT)      ' FAT write — status discarded
#
# The card rejects the write, the in-memory buffer says the cluster is allocated, the
# card says it is free, and the next allocation hands the same cluster to a second
# file. Two successful-looking writes, one cross-linked FAT. Nothing in the toolchain
# says a word. Hence a grep-able convention, so the class is checkable instead of
# re-auditable.
#
# THE FOUR RULES
#
#   1. DISCARDED STATUS — a call to one of the four functions written as a bare
#      statement (the call is the whole line) discards its result. Consume it, or
#      declare the omission deliberate with a trailing comment of exactly this form:
#
#          writeSector(n_sec, BUF_DIR)   ' status intentionally ignored: <reason>
#
#      The reason is mandatory. An exemption you have to justify in the diff is a
#      different act from an omission nobody noticed, which is the whole point.
#
#   2. UNCHECKED allocateCluster() RESULT — `allocateCluster()` returns E_DISK_FULL
#      (-60) or E_IO_ERROR (-7) on failure. Assigning that to a variable counts as
#      "consuming" it under rule 1 while still being the audit's finding A5: passing
#      -60 to `clearCluster()` computes `clus2sec(-60)` and writes zeros at a wild
#      address. So the assignment must be followed immediately by a negativity test
#      on the same variable. `do_create()` already does this correctly and is the
#      pattern to copy.
#
#   3. searchDirectory() FAILURE SIGNAL — searchDirectory() returns a bare boolean,
#      so an I/O error during the scan is indistinguishable from "not found" (finding
#      B1). The fix (plan §14.3, OQ-4 Option A) adds a companion field,
#      `search_io_status`, following the established `initCard()` / `last_init_error`
#      precedent. This rule therefore ACTIVATES ONLY ONCE THAT FIELD EXISTS: until
#      then there is no signal to consult and flagging every call site would be noise.
#      Once the field lands, every method calling searchDirectory() must read it.
#
#   6. A LITERAL CODE SUBSTITUTED WHERE THE REAL ONE IS ALREADY IN HAND -- rules 1 and 5
#      both watch CALL SITES, and that is where they stop. Once a branch has captured a
#      status (`if (wr_status := writeSector(..)) < 0`), the code is IN A VARIABLE, and
#      nothing was watching what the branch then reported. On 2026-09-03 the bench found
#      two live defects of exactly that shape, in a driver that had passed rules 1-5 clean:
#
#          if (wr_status := flushHandleBuffer(handle)) < 0
#              bytes_written := wr_status          ' the real code, correctly surfaced
#              setHandleError(handle, E_IO_ERROR)  ' ...and a DIFFERENT one, one line later
#
#      That shipped `writeHandle()` returning -5 while `handleError()` said -7 for the SAME
#      call, and `lastFlushError()` disagreeing with `closeFileHandle()` about one flush.
#      Punch (w) could not see them: they are plain ASSIGNMENTS, not call sites, and one of
#      them carried a long comment correctly defending its inline placement while assigning
#      the wrong constant.
#
#      So: inside a branch whose condition captured a status, a literal `E_*` constant is a
#      finding. The captured variable holds what actually happened; a constant there is a
#      second, unsourced opinion about the same failure. Exempt with
#      `' code intentionally substituted: <reason>` where the branch genuinely reports a
#      DIFFERENT condition from the one the call reported.
#
#      MEASURED BEFORE BEING ADOPTED: 2 findings on the pre-fix tree -- exactly the two real
#      defects -- and 0 on the fixed one, across 13_578 lines. Precision 2 of 2, no false
#      positives. A rule that fires only where the defect is is worth more than a broader
#      one nobody trusts.
#
#   4. BOOLEAN XOR STATUS CODE — the governing convention for the driver (plan §14.4)
#      is that a method returns EITHER a boolean OR a status code, never both, with
#      failure detail in a companion field. The hybrid is not a style preference: in
#      Spin2 `TRUE` is -1 and `E_TIMEOUT` is -1, the identical 32 bits, so the two
#      channels literally collide and no comparison can separate them. `eofHandle()`
#      on a bad handle reports "at EOF"; `isFileContiguous()` on an I/O error reports
#      "contiguous". Both are the most dangerous wrong answer for their caller. This
#      rule flags any method that assigns its return variable both a comparison result
#      and an error code (or tests that same variable for negativity, which proves it
#      can hold one).
#
# WHAT IT DOES NOT CHECK, and why. This paragraph used to say `clearCluster()` and
# `readNextSector()` have no return value at all, so there was nothing to grep -- they
# were C3 in the audit -- and it ended "once they have one, add them to WATCHED below".
# BOTH HAVE ONE NOW, and only clearCluster was ever added. readNextSector carried a
# status for weeks while no list named it, so its two call sites flattened it
# unobserved; they were found by hand on 2026-09-03, not by this gate. It is in
# PROPAGATE from that date. THE LESSON IS THE LIST, NOT THE FUNCTION: a note that says
# "add it later" is not a mechanism, and this file is where the omission hides.
#
# Advisory exit code (always 0), matching check_doc_counts.sh and check_doc_claims.sh,
# so it can sit in a release checklist without failing the build. It never edits
# anything and never needs hardware. Run it from tools/.

# PORTABILITY: bash 3.2 (macOS system bash) has no `mapfile`/`readarray` and no
# `${var,,}` case expansion. The bench runs these on macOS, so both are avoided
# here deliberately -- a gate that cannot run in the environment that needs it is
# not a gate. Do not "simplify" the read loops back to mapfile.

set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$ROOT"

GREEN=$'\033[0;32m'; RED=$'\033[0;31m'; YELLOW=$'\033[1;33m'; CYAN=$'\033[0;36m'; NC=$'\033[0m'

# The fallible primitives whose status a call site can silently drop.
WATCHED='writeSector|readSector|allocateCluster|searchDirectory'

# Rule 5's list. DELIBERATELY WIDER THAN $WATCHED, and it includes the multi-block
# siblings: writeSector and writeSectors are different functions, `writeSector\(` cannot
# match `writeSectors(`, and on 2026-09-02 the multi-block path was found missing a guard
# the single-block path had carried for five days. Where an API has a batched sibling,
# both belong in every list that names either.
PROPAGATE='writeSector|writeSectors|readSector|readSectors|allocateCluster|freeClusterChain|clearCluster|flushHandleBuffer|readNextSector'

# ---------------------------------------------------------------------------
# ALLOWLIST — legitimate predicates, exempt from rule 4.
#
# These eleven answer a yes/no question about state and cannot meaningfully fail, so a
# boolean IS the right return type for them (audit §F2, plan §14.1). Without this
# list the boolean-XOR-status rule flags them all on every run, and sooner or later
# somebody "fixes" a method that was never broken. The reason is recorded per entry
# so it survives without the plan document:
#
#   isLeapYear           — arithmetic on a year; no I/O, no failure mode
#   validateHandle       — range + in-use check on an index; no I/O
#   isFileOpenForWrite   — scans the in-memory handle table; no I/O
#   isFileOpenAny        — same, for the compaction open-file check
#   isFileOpen           — same, for do_delete's open-handle refusal (v1.7.0)
#   handleReferencesEntry — the shared core the three isFileOpen* wrappers call
#   isComplete           — reads two in-memory async fields; no I/O
#   isHighSpeedActive    — compares the cached spi_freq against a constant
#   getLastCMD23Used     — returns a recorded flag from the last transfer
#   getCmd23Supported    — returns a capability decoded from SCR at init time
#   checkStackGuard      — inspects guard bytes in hub RAM; boolean is correct here.
#                          Audit §A7 is about escalating what the CALLER does with
#                          the result, NOT about changing this return type.
# ---------------------------------------------------------------------------
PREDICATE_ALLOWLIST='isLeapYear validateHandle isFileOpenForWrite isFileOpenAny isFileOpen handleReferencesEntry isComplete isHighSpeedActive getLastCMD23Used getCmd23Supported checkStackGuard'

SRCS=(); while IFS= read -r __l; do SRCS+=("$__l"); done < <(git -C "$ROOT" ls-files --full-name 'src/*.spin2' 'src/**/*.spin2' 2>/dev/null | sort)

if [[ ${#SRCS[@]} -eq 0 ]]; then
    echo -e "${RED}No Spin2 sources discovered via git ls-files — aborting.${NC}"
        echo "  A gate that discovers nothing has not passed -- it has not run. Exiting NON-ZERO" >&2
    echo "  so a discovery failure can never be mistaken for a clean result." >&2
    exit 2
fi

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

# Does the searchDirectory companion field exist yet? Rule 3 is gated on this.
if grep -qE '^[[:space:]]+search_io_status[[:space:]]+LONG' "${SRCS[@]}" 2>/dev/null; then
    SEARCH_FIELD_PRESENT=1
else
    SEARCH_FIELD_PRESENT=0
fi

: > "$TMP/findings.txt"
: > "$TMP/exempt.txt"

for f in "${SRCS[@]}"; do
    [[ -f "$f" ]] || continue
    awk -v file="$f" -v watched="$WATCHED" -v propagate="$PROPAGATE" -v allow="$PREDICATE_ALLOWLIST" \
        -v have_field="$SEARCH_FIELD_PRESENT" -v exemptfile="$TMP/exempt.txt" '
    # Index of the comment-opening apostrophe — the first one not inside a
    # double-quoted string, or 0 if the line is all code. Spin2 has no
    # apostrophe-quoted strings, so quote state is the only thing to track.
    # Code and comment both derive from this one scan.
    function splitat(line,   i, c, inq) {
        inq = 0
        for (i = 1; i <= length(line); i++) {
            c = substr(line, i, 1)
            if (c == "\"") inq = !inq
            else if (c == "'"'"'" && !inq) return i
        }
        return 0
    }
    function trim(s) { gsub(/^[[:space:]]+|[[:space:]]+$/, "", s); return s }
    function emit(rule, ln, msg) { printf "%s\t%d\t%s\t%s\n", file, ln, rule, msg }

    # Close out the method we were accumulating rule-4 state for.
    function flush_method() {
        if (m_name == "") return
        if (m_ret != "" && m_has_cmp && (m_has_status || m_has_negtest)) {
            # Spin2 is case-INSENSITIVE (p2kbLanguageCaseSensitivity), so the
            # allowlist is stored and looked up folded — the same treatment
            # check_doc_api.sh gives the PUB surface.
            if (!(tolower(m_name) in allowed)) {
                emit("R4", m_cmp_line, m_name "() returns a boolean AND a status code" \
                     " (comparison at :" m_cmp_line ", error code at :" m_evidence_line \
                     ") -- a method returns one or the other, never both (plan 14.4)")
            }
        }
        m_name = ""; m_ret = ""; m_has_cmp = 0; m_has_status = 0; m_has_negtest = 0
    }

    BEGIN {
        n = split(allow, a, " ")
        for (i = 1; i <= n; i++) allowed[tolower(a[i])] = 1
        m_name = ""
    }

    {
        at = splitat($0)
        code[NR] = (at ? substr($0, 1, at - 1) : $0)
        cmt[NR]  = (at ? substr($0, at)        : "")
    }

    END {
        for (ln = 1; ln <= NR; ln++) {
            c = code[ln]
            bare = trim(c)

            # ---- method tracking (for rule 4) --------------------------------
            if (bare ~ /^(PUB|PRI|pub|pri)[[:space:]]+[A-Za-z_]/) {
                flush_method()
                hdr = bare
                sub(/^(PUB|PRI|pub|pri)[[:space:]]+/, "", hdr)
                m_name = hdr
                sub(/[[:space:](:|].*$/, "", m_name)
                # return variable: the token after the colon that follows the
                # parameter list, before any local-variable list.
                m_ret = ""
                if (match(hdr, /\)[[:space:]]*:[[:space:]]*[A-Za-z_][A-Za-z0-9_]*/)) {
                    r = substr(hdr, RSTART, RLENGTH)
                    sub(/^\)[[:space:]]*:[[:space:]]*/, "", r)
                    m_ret = r
                }
                m_has_cmp = 0; m_has_status = 0; m_has_negtest = 0
                continue
            }

            # ---- rule 4 accumulation -----------------------------------------
            if (m_ret != "") {
                if (match(bare, "^" m_ret "[[:space:]]*:=")) {
                    rhs = substr(bare, RSTART + RLENGTH)
                    if (rhs ~ /<>|==|>=|<=|=<|=>/ || rhs ~ /(^|[^A-Za-z0-9_])(TRUE|true|FALSE|false)([^A-Za-z0-9_]|$)/) {
                        if (!m_has_cmp) { m_has_cmp = 1; m_cmp_line = ln }
                    }
                    if (rhs ~ /pb_status/ || rhs ~ /(^|[^A-Za-z0-9_])E_[A-Z0-9_]+/) {
                        if (!m_has_status) { m_has_status = 1; m_evidence_line = ln }
                    }
                }
                if (bare ~ ("(^|[^A-Za-z0-9_])" m_ret "[[:space:]]*(<|>)=?[[:space:]]*0([^0-9]|$)")) {
                    if (!m_has_negtest) { m_has_negtest = 1; if (!m_has_status) m_evidence_line = ln }
                }
            }

            # ---- rule 1: bare-statement call, status discarded ---------------
            if (match(bare, "^(" watched ")\\(")) {
                fn = substr(bare, RSTART, RLENGTH - 1)
                if (cmt[ln] ~ /'"'"'[[:space:]]*status intentionally ignored:[[:space:]]*[^[:space:]]/) {
                    exempt++
                } else {
                    emit("R1", ln, fn "() status discarded -- consume it, or add" \
                         " \"'"'"' status intentionally ignored: <reason>\"")
                }
            }

            # ---- rule 5: fallible call tested as a BOOLEAN, real code discarded --
            # `if writeSector(...) < 0` consumes the status -- as a boolean -- so rule 1
            # is satisfied and the branch below is free to substitute any code it likes.
            # That is how 30 call sites came to report E_IO_ERROR ("the card failed") for
            # a metadata-floor refusal that means the card is fine and an address was
            # computed wrong.
            #
            # THE TEST IS "WAS THE VALUE CAPTURED", not "which constant was substituted",
            # and that is the point: the flatten collapses everything to one code, so the
            # code that was lost NEVER APPEARS at the call site and cannot be grepped for.
            # Capture it -- `if (st := writeSector(...)) < 0` -- and the branch has the
            # real value to propagate.
            #
            # Deliberately broader than the defect that prompted it. The narrow rule would
            # be "flag only where the callee return set spans more than one error band",
            # which needs that set computed and re-computed as the driver changes;
            # a call site that captures its value is correct under both rules and needs no
            # such bookkeeping.
            if (bare ~ ("^(if|elseif|ifnot)[[:space:]]+(.*[^A-Za-z0-9_])?(" propagate ")\\(")) {
                if (bare !~ /:=/) {
                    if (match(bare, "(" propagate ")\\(")) fn5 = substr(bare, RSTART, RLENGTH - 1)
                    else fn5 = "call"
                    if (cmt[ln] ~ /'"'"'[[:space:]]*status intentionally flattened:[[:space:]]*[^[:space:]]/) {
                        exempt++
                    } else {
                        emit("R5", ln, fn5 "() is tested as a boolean -- its actual code is" \
                             " discarded and the branch substitutes a fixed one. Capture it" \
                             " (\"if (st := " fn5 "(..)) < 0\") and propagate, or add" \
                             " \"'"'"' status intentionally flattened: <reason>\"")
                    }
                }
            }

            # ---- rule 6: a literal code substituted inside a capture branch ---
            # The branch below a capture already HOLDS what happened. A literal E_* there is
            # a second opinion about the same failure, and the two shipped as -5 and -7 for
            # one call. See the header for the measurement that justified this rule.
            if (match(bare, "^(if|elseif|ifnot)[[:space:]]*\\([[:space:]]*[A-Za-z_][A-Za-z0-9_]*[[:space:]]*:=[[:space:]]*[A-Za-z_][A-Za-z0-9_]*\\(")) {
                capvar = bare
                sub(/^(if|elseif|ifnot)[[:space:]]*\([[:space:]]*/, "", capvar)
                sub(/[[:space:]]*:=.*$/, "", capvar)
                capind = match(c, /[^ ]/) - 1
                for (k = ln + 1; k <= NR; k++) {
                    kb = trim(code[k])
                    if (kb == "") continue
                    kind = match(code[k], /[^ ]/) - 1
                    if (kind <= capind) break
                    if (kb !~ /:=/ && kb !~ /setHandleError|recordFlushError/) continue
                    if (match(kb, /(^|[^A-Za-z0-9_])E_[A-Z0-9_]+([^A-Za-z0-9_]|$)/)) {
                        konst = substr(kb, RSTART, RLENGTH)
                        gsub(/[^A-Za-z0-9_]/, "", konst)
                        if (cmt[k] ~ /'"'"'[[:space:]]*code intentionally substituted:[[:space:]]*[^[:space:]]/) {
                            exempt++
                        } else {
                            emit("R6", k, konst " substituted inside a branch that already captured `" capvar "` at :" ln " -- that variable holds what actually happened, and two codes for one failure is how writeHandle() returned -5 while handleError() said -7. Use `" capvar "`, or add \"'"'"' code intentionally substituted: <reason>\"")
                        }
                    }
                }
            }

            # ---- rule 2: unchecked allocateCluster() result -------------------
            if (match(bare, "^[A-Za-z_][A-Za-z0-9_]*(\\[[^]]*\\])?[[:space:]]*:=[[:space:]]*allocateCluster\\(")) {
                v = bare; sub(/[[:space:]]*:=.*$/, "", v); sub(/\[.*$/, "", v)
                # next line carrying actual code
                nx = 0
                for (j = ln + 1; j <= NR; j++) {
                    if (trim(code[j]) != "") { nx = j; break }
                }
                ok = 0
                if (nx && trim(code[nx]) ~ ("(^|[^A-Za-z0-9_])" v "[[:space:]]*(<|>)=?[[:space:]]*0([^0-9]|$)")) ok = 1
                if (!ok)
                    emit("R2", ln, "allocateCluster() result in `" v "` is not tested for" \
                         " failure before use -- E_DISK_FULL (-60) reaches clus2sec()" \
                         " (audit A5; do_create() has the correct guard)")
            }

            # ---- rule 3: searchDirectory() failure signal ---------------------
            if (have_field == 1 && bare ~ /searchDirectory\(/ && m_name != "" && m_name != "searchDirectory") {
                sd_line[m_name] = ln
                sd_seen[m_name] = 1
            }
            if (have_field == 1 && bare ~ /search_io_status/ && m_name != "")
                sd_consults[m_name] = 1
        }
        flush_method()

        if (have_field == 1)
            for (nm in sd_seen)
                if (!(nm in sd_consults))
                    emit("R3", sd_line[nm], nm "() calls searchDirectory() without consulting" \
                         " search_io_status -- an I/O failure reads as \"not found\" (audit B1)")

        if (exempt > 0) printf "%d\n", exempt >> exemptfile
    }
    ' "$f" >> "$TMP/findings.txt"
done

# ---- report ----------------------------------------------------------------

exempt_total=$(awk '{ n += $1 } END { print n + 0 }' "$TMP/exempt.txt" 2>/dev/null || echo 0)
total=$(wc -l < "$TMP/findings.txt" | tr -d ' ')

echo ""
echo -e "${CYAN}Error-handling audit — ${#SRCS[@]} Spin2 source(s)${NC}"
echo ""

if [[ "$total" -eq 0 ]]; then
    echo -e "  ${GREEN}Every fallible call site consumes its status, and no method mixes a boolean with a status code.${NC}"
else
    for rule in R1 R2 R3 R4 R5; do
        case "$rule" in
            R1) hdr="Discarded status" ;;
            R2) hdr="Unchecked allocateCluster() result" ;;
            R3) hdr="searchDirectory() failure signal not consulted" ;;
            R4) hdr="Boolean and status code in one return" ;;
            R5) hdr="Fallible call tested as a boolean -- real error code discarded" ;;
        esac
        n=$(grep -c $'\t'"$rule"$'\t' "$TMP/findings.txt" || true)
        [[ "$n" -eq 0 ]] && continue
        echo -e "  ${YELLOW}${hdr}${NC} (${n})"
        while IFS=$'\t' read -r file ln r msg; do
            [[ "$r" == "$rule" ]] || continue
            printf "    ${RED}%-34s${NC} %s\n" "$file:$ln" "$msg"
        done < "$TMP/findings.txt"
        echo ""
    done
fi

echo ""
if [[ "$SEARCH_FIELD_PRESENT" -eq 0 ]]; then
    echo -e "  ${CYAN}Rule 3 inactive${NC} — no \`search_io_status\` companion field in the sources yet."
    echo -e "  It arms itself automatically once that field lands (plan §14.3 / OQ-4)."
fi
[[ "$exempt_total" -gt 0 ]] && \
    echo -e "  ${CYAN}${exempt_total} call site(s) exempted${NC} by an explicit \"status intentionally ignored:\" (rule 1), \"status intentionally flattened:\" (rule 5) or \"code intentionally substituted:\" (rule 6) comment."

echo ""
if [[ "$total" -eq 0 ]]; then
    echo -e "${GREEN}Clean.${NC}"
else
    echo -e "${YELLOW}${total} finding(s). Each is a place the driver can fail and report success.${NC}"
fi
echo ""

# Advisory only — never fails a build. Same posture as check_doc_counts.sh.
exit 0
