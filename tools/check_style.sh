#!/usr/bin/env bash
#
# check_style.sh — audit .spin2 sources against the Spin2 authoring guide this
# script is the reference implementation of (located by $GUIDE below).
#
# All P2 code in this tree conforms to that guide, and a release does
# not ship with a finding outstanding.
#
# WHERE THIS RUNS IN THE CYCLE: after the feature is complete, BEFORE regression
# testing. Not on every edit. The reason is the same one that cost this project four
# re-runs in v1.6.1 -- any change to source must precede the verification that
# certifies that source. Conform first, compile, then regression test, then hardware.
# Reformatting after a green run silently invalidates it.
#
# This script is TIER 1 of a four-tier model:
#
#   T0  compiler already enforces it        (e.g. 1.6 local/DAT name collision)
#   T1  script-checkable, gates             <- THIS SCRIPT
#   T2  reviewer-auditable: semantic judgement, but repeatable and citable
#   T3  the maintainer's own: architectural intent (5.8, 5.9)
#
# What this script does NOT check is mostly T2, NOT "a human read": "a shell script
# cannot check this" is not "a human must". The T2 rules are naming correspondence (does the name describe what is
# stored / returned), doc-comment SYNC (does it describe what the code does today --
# not "is it good"), CON grouping, magic-number judgement.
#
# ⛔ NO RULE TALLY IS WRITTEN HERE, DELIBERATELY. This script DERIVES every count from
# the guide's own tier tags at run time and prints them; a number copied into this
# comment would be a second, unversioned answer that goes stale the first time the
# guide moves.
# Run it to see the counts. Do not transcribe them back.
#
# Exit codes: 0 = no FAIL findings (REVIEW items may still be listed), 1 = at least
# one FAIL. Unlike the doc checks, this one CAN fail a release gate.

# PORTABILITY: bash 3.2 (macOS system bash) has no `mapfile`/`readarray` and no
# `${var,,}` case expansion. These run on macOS, so both are avoided
# here deliberately -- a gate that cannot run in the environment that needs it is
# not a gate. Do not "simplify" the read loops back to mapfile.

set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$ROOT"

GREEN=$'\033[0;32m'; RED=$'\033[0;31m'; YELLOW=$'\033[1;33m'; CYAN=$'\033[0;36m'; NC=$'\033[0m'

# Scope: EVERY tracked .spin2 in the tree, wherever it lives.
#
# Restricting this to src/ on the rationale that diagnostic-tests/ holds throwaway probes
# that never ship does not survive contact: an ungated tree accumulates violations, and a
# new file modelled on an ungated one inherits them. Style is a property of the language,
# not of the audience.
#
# Every tracked .spin2 gates identically wherever it lives. Findings outside src/ were once
# reported as non-gating DEBT; that tier no longer exists.
# --strict is kept as an accepted no-op because it is now the only behaviour, and older notes,
# transcripts and checklists still name it.
#
# --changed audits only the files that differ from HEAD (staged, unstaged or untracked): the
# .spin2 files in pass 1, and the user-facing Markdown in pass 2. It is the gate for an edit in
# progress. Each rule judges one file at a time, with one exception: pass 2's rule 2.4 reads an
# object's CON names, so a changed constant can newly flag an UNCHANGED document's example.
# The full run, with no option, therefore stays the gate before a flip and at a release.
CHANGED_ONLY=false
case "${1:-}" in
    "")         ;;
    --strict)   ;;   # no-op: strict IS the behaviour now. Retained so old invocations work.
    --changed)  CHANGED_ONLY=true ;;
    -h|--help)
        echo "Usage: $0 [--strict | --changed]"
        echo ""
        echo "  Tier 1 style audit over every tracked .spin2 file."
        echo "  EVERY finding gates, wherever the file lives."
        echo ""
        echo "  --changed  Audit only files that differ from HEAD (staged, unstaged, untracked)."
        echo "             The full run stays the gate before a flip and at a release."
        echo "  --strict   Accepted and ignored. The grace period it opted out of was"
        echo "             retired at v2.0.0; strict is now the only behaviour."
        echo ""
        echo "  Exit: 0 = no FAIL findings, 1 = at least one FAIL."
        exit 0 ;;
    *)
        echo "Unknown option: $1" >&2
        echo "Usage: $0 [--strict | --changed]   (try --help)" >&2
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
        echo "check_style --changed: no .spin2 file differs from HEAD; pass 1 has nothing to audit."
    fi
else
    FILES=(); while IFS= read -r __l; do FILES+=("$__l"); done < <(tree_paths '*.spin2')
fi

if [[ ${#FILES[@]} -eq 0 ]] && ! $CHANGED_ONLY; then
    echo -e "${RED}No tracked .spin2 files found -- aborting.${NC}"
        echo "  A gate that discovers nothing has not passed -- it has not run. Exiting NON-ZERO" >&2
    echo "  so a discovery failure can never be mistaken for a clean result." >&2
    exit 2
fi

fails=0
reviews=0

# Every finding gates, wherever the file lives. There is no DEBT class any more.
fail() {
    printf "  ${RED}FAIL${NC}    %-52s %s\n" "$1" "$2"; fails=$((fails + 1))
}
review() { printf "  ${YELLOW}REVIEW${NC}  %-52s %s\n" "$1" "$2"; reviews=$((reviews + 1)); }

echo ""
echo -e "${CYAN}Spin2 style audit — ${#FILES[@]} tracked .spin2 files (all gate)${NC}"
echo ""

# --- Rule 1.1: ASCII only -------------------------------------------------------
#
# The guide forbids non-ASCII in code, strings and signatures, and explicitly
# PERMITS Unicode box-drawing (U+2500-U+257F) and block elements (U+2580-U+259F)
# inside comments for diagrams. A blanket non-ASCII grep therefore over-reports
# massively -- this project's sources carry ~4000 box-drawing characters in comment
# diagrams, all of them legal.
#
# The guide (rule 1.1, "The general rule, stated unambiguously") makes this absolute: the box-drawing (U+2500-U+257F) and block-element
# (U+2580-U+259F) ranges are the ONLY non-ASCII permitted anywhere in a .spin2 file.
# Every other codepoint above 127 is a FAIL wherever it appears, COMMENTS INCLUDED.
#
# The decisive reason is the VSCode Spin2 extension, which flags these characters as
# illegal in comments too. A conformant file must not light up the supported editor
# with errors -- that teaches authors to ignore its diagnostics.
#
# The box-drawing exception is NOT negotiable and is NOT an aesthetic preference:
# those characters ship with the original Propeller Tool on Windows and a large part
# of the user-created P1/P2 code base uses them. We actively preserve them so our
# source reads as ordinary Propeller source to the community. Do not "simplify" this
# check by dropping the two ranges.
#
# This check used to emit REVIEW items for comment prose, because the guide's
# forbidden-character table was scoped to "code, strings, and method signatures" and
# said nothing about comments. That silence is now resolved in the guide, so there is
# nothing left for the script to hedge about.
echo -e "${CYAN}Rule 1.1 — ASCII only (box-drawing excepted)${NC}"
for f in "${FILES[@]}"; do
    # Every codepoint above 127 anywhere in the file, except the two diagram ranges.
    # Reported with the offending character named, so the fix is obvious.
    hits=$(perl -CSD -ne '
        while (/([^\x00-\x7F])/g) {
            my $c = $1; my $o = ord($c);
            next if ($o >= 0x2500 && $o <= 0x257F) || ($o >= 0x2580 && $o <= 0x259F);
            printf("%d:U+%04X", $., $o); print " $c\n";
        }' "$f" 2>/dev/null | head -3)
    [[ -n "$hits" ]] && fail "$f" "illegal non-ASCII: $(echo "$hits" | tr '\n' ' ')"
done
[[ $fails -eq 0 ]] && echo -e "  ${GREEN}ASCII throughout, apart from box-drawing diagrams in comments.${NC}"

# --- Rule 1.8: @"" is invalid ---------------------------------------------------
echo ""
echo -e "${CYAN}Rule 1.8 — no empty string literal @\"\"${NC}"
found=0
for f in "${FILES[@]}"; do
    n=$(grep -c '@""' "$f" 2>/dev/null)
    [[ "${n:-0}" -gt 0 ]] && { fail "$f" "$n occurrence(s) of @\"\""; found=1; }
done
[[ $found -eq 0 ]] && echo -e "  ${GREEN}None.${NC}"

# --- Rule 2.1: no single-letter variable names ----------------------------------
#
# Checks method signatures only: parameters, return names, and locals. A
# single-letter name inside a body is not reliably distinguishable from a constant.
echo ""
echo -e "${CYAN}Rule 2.1 — no single-letter variable names in signatures${NC}"
found=0
for f in "${FILES[@]}"; do
    hits=$(grep -nE '^(PUB|PRI)[[:space:]]+[A-Za-z_][A-Za-z0-9_]*[[:space:]]*\(' "$f" 2>/dev/null \
        | awk -F: '{ ln=$1; $1=""; sig=substr($0,2)
            # Keep only the parameter list, return list and locals.
            gsub(/^[^(]*\(/, "", sig)
            n = split(sig, parts, /[(),|:]/)
            for (i = 1; i <= n; i++) {
                gsub(/^[[:space:]]+|[[:space:]]+$/, "", parts[i])
                gsub(/\).*$/, "", parts[i])
                if (parts[i] ~ /^[A-Za-z]$/) { print ln": "parts[i]; }
            } }')
    if [[ -n "$hits" ]]; then
        total=$(echo "$hits" | wc -l | tr -d ' ')
        shown=$(echo "$hits" | head -4 | tr '\n' ' ')
        more=""
        [[ $total -gt 4 ]] && more="(+$((total - 4)) more; $total in all)"
        fail "$f" "single-letter name(s): $shown$more"
        found=1
    fi
done
[[ $found -eq 0 ]] && echo -e "  ${GREEN}None.${NC}"

# --- Rule 4.1: no '' doc comments on CON/DAT/VAR declaration lines --------------
#
# pnut-ts extracts '' comments into the interface document; on a declaration line
# they land in the wrong place. Permitted inside #IFDEF blocks per the guide.
echo ""
echo -e "${CYAN}Rule 4.1 — no '' doc comments on CON/DAT/VAR declaration lines${NC}"
found=0
for f in "${FILES[@]}"; do
    hits=$(grep -nE "^[[:space:]]*(CON|DAT|VAR)[[:space:]]+.*''" "$f" 2>/dev/null | head -3)
    [[ -n "$hits" ]] && { fail "$f" "$(echo "$hits" | cut -d: -f1 | tr '\n' ' ')"; found=1; }
done
[[ $found -eq 0 ]] && echo -e "  ${GREEN}None.${NC}"

# --- Rule 3.2: PUB before PRI ---------------------------------------------------
echo ""
echo -e "${CYAN}Rule 3.2 — all PUB methods precede the first PRI${NC}"
found=0
for f in "${FILES[@]}"; do
    firstPri=$(grep -nE '^PRI[[:space:]]' "$f" 2>/dev/null | head -1 | cut -d: -f1)
    lastPub=$(grep -nE '^PUB[[:space:]]' "$f" 2>/dev/null | tail -1 | cut -d: -f1)
    [[ -z "$firstPri" || -z "$lastPub" ]] && continue
    if [[ "$lastPub" -gt "$firstPri" ]]; then
        fail "$f" "PUB at :$lastPub follows first PRI at :$firstPri"
        found=1
    fi
done
[[ $found -eq 0 ]] && echo -e "  ${GREEN}Ordering correct.${NC}"

# ================================================================================
# PASS 2 — Spin2 example code inside user-facing Markdown
# ================================================================================
#
# Policy: example code in the documents conforms to
# the same guide as the shipped source. A reader copies what we print; an example
# that violates the guide teaches the violation.
#
# Scope is the same user-facing Markdown set check_doc_claims.sh audits, discovered
# from git for the same reason: a hand-listed set goes stale exactly the way the
# documents do.
#
# Only rules that are meaningful for a FRAGMENT are applied. Rule 3.2 (PUB before
# PRI) is deliberately NOT applied: an excerpt legitimately shows one method, and
# the ordering of a file cannot be judged from a slice of it.

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

DOCS=(); while IFS= read -r __l; do DOCS+=("$__l"); done < <(
    if $CHANGED_ONLY; then changed_paths '*.md'; else tree_paths '*.md'; fi \
    | grep -vE '^(DOCs/Plans/|DOCs/Agent-Reports/|DOCs/Analysis/|DOCs/procedures/|\.claude/|diagnostic-tests/)' \
    | sort
)

# Flatten every fenced spin2 block to "doc:line:code", keeping the line number the
# reader would see in the document so a finding is directly actionable. A block id
# is carried too, so rule 2.4 can reason about one fragment at a time.
: > "$TMP/frag.txt"
blocks=0
for d in "${DOCS[@]}"; do
    [[ -f "$d" ]] || continue
    n=$(awk -v doc="$d" '
        /^[[:space:]]*```/ {
            if (inblk) { inblk = 0; next }
            tag = $0; sub(/^[[:space:]]*```[[:space:]]*/, "", tag)
            if (tolower(tag) == "spin2") { inblk = 1; blk++ ; emitted++ }
            next
        }
        inblk { printf "%s:%d:%d:%s\n", doc, FNR, blk, $0 }
        END { print emitted+0 > "/dev/stderr" }
    ' "$d" 2>>"$TMP/counts.txt" >> "$TMP/frag.txt")
done
blocks=$(awk '{ s += $1 } END { print s+0 }' "$TMP/counts.txt" 2>/dev/null)

echo ""
echo -e "${CYAN}Spin2 examples in Markdown — ${blocks:-0} fenced block(s) across ${#DOCS[@]} user-facing document(s)${NC}"

if [[ ! -s "$TMP/frag.txt" ]]; then
    echo -e "  ${GREEN}No fenced spin2 examples to audit.${NC}"
else
    # --- Rule 1.1: ASCII only (code and string literals) ------------------------
    echo ""
    echo -e "${CYAN}Rule 1.1 — ASCII only${NC}"
    found=0
    hits=$(LC_ALL=C awk -F: '
        { doc = $1; ln = $2; code = $0
          sub(/^[^:]*:[0-9]+:[0-9]+:/, "", code)
          if (code ~ /^[[:space:]]*'"'"'/) next            # comment line
          line = code
          while (match(line, /"[^"]*"/)) {
              s = substr(line, RSTART, RLENGTH)
              if (s ~ /[^\x00-\x7F]/) { print doc":"ln": "s; break }
              line = substr(line, RSTART + RLENGTH)
          } }
    ' "$TMP/frag.txt" 2>/dev/null)
    if [[ -n "$hits" ]]; then
        while IFS= read -r h; do fail "${h%%:*}" "non-ASCII in an example string literal: ${h#*:}"; done <<< "$hits"
        found=1
    fi
    [[ $found -eq 0 ]] && echo -e "  ${GREEN}None.${NC}"

    # --- Rule 1.8: @"" is invalid ----------------------------------------------
    echo ""
    echo -e "${CYAN}Rule 1.8 — no empty string literal @\"\"${NC}"
    found=0
    hits=$(grep -F '@""' "$TMP/frag.txt" 2>/dev/null | awk -F: '{ print $1":"$2 }')
    if [[ -n "$hits" ]]; then
        while IFS= read -r h; do fail "${h%%:*}" "@\"\" at :${h##*:}"; done <<< "$hits"
        found=1
    fi
    [[ $found -eq 0 ]] && echo -e "  ${GREEN}None.${NC}"

    # --- Rule 2.1: no single-letter names in a shown signature ------------------
    echo ""
    echo -e "${CYAN}Rule 2.1 — no single-letter variable names in signatures${NC}"
    found=0
    hits=$(awk -F: '
        { doc = $1; ln = $2; sig = $0
          sub(/^[^:]*:[0-9]+:[0-9]+:/, "", sig)
          if (sig !~ /^(PUB|PRI)[[:space:]]+[A-Za-z_][A-Za-z0-9_]*[[:space:]]*\(/) next
          gsub(/^[^(]*\(/, "", sig)
          n = split(sig, parts, /[(),|:]/)
          for (i = 1; i <= n; i++) {
              gsub(/^[[:space:]]+|[[:space:]]+$/, "", parts[i])
              gsub(/\).*$/, "", parts[i])
              if (parts[i] ~ /^[A-Za-z]$/) print doc":"ln": "parts[i]
          } }
    ' "$TMP/frag.txt" 2>/dev/null)
    if [[ -n "$hits" ]]; then
        while IFS= read -r h; do fail "${h%%:*}" "single-letter name in an example signature at :$(echo "$h" | cut -d: -f2) — $(echo "$h" | cut -d: -f3-)"; done <<< "$hits"
        found=1
    fi
    [[ $found -eq 0 ]] && echo -e "  ${GREEN}None.${NC}"

    # --- Rule 2.4: object constants referenced through the object ---------------
    #
    # Flagged only when the SAME fragment both declares an object and defines a CON
    # name that object already defines. That pairing is the actual defect the rule
    # describes — a second source of truth in the reader's file. A fragment that
    # merely defines a constant, with no object in view, is not judged: the excerpt
    # does not show enough to know.
    echo ""
    echo -e "${CYAN}Rule 2.4 — no local copy of an object's constant${NC}"
    found=0
    hits=$(awk -F: -v root="$ROOT" '
        function loadconsts(objname,   path, line, nm, cmd) {
            if (objname in loaded) return
            loaded[objname] = 1
            cmd = "git -C \"" root "\" ls-files --cached --others --exclude-standard --full-name \"src/*/" objname ".spin2\" \"src/" objname ".spin2\" 2>/dev/null"
            path = ""
            while ((cmd | getline line) > 0) { if (path == "") path = line }
            close(cmd)
            if (path == "") return
            inCon = 0
            while ((getline line < (root "/" path)) > 0) {
                if (line ~ /^(CON|con)([[:space:]]|$)/) { inCon = 1; continue }
                if (line ~ /^(PUB|PRI|DAT|VAR|OBJ|pub|pri|dat|var|obj)([[:space:]]|$)/) { inCon = 0; continue }
                if (!inCon) continue
                # A constant the object DOCUMENTS as user-overridable is not a
                # second source of truth -- redefining it in the consuming CON
                # block IS the configuration mechanism the object provides, and
                # showing that in a document is correct. MAX_OPEN_FILES is the
                # live case.
                if (tolower(line) ~ /user-overridable/) continue
                if (match(line, /^[[:space:]]*[A-Za-z_][A-Za-z0-9_]*[[:space:]]*=/)) {
                    nm = substr(line, RSTART, RLENGTH)
                    gsub(/[[:space:]]|=/, "", nm)
                    consts[objname, nm] = 1
                }
            }
            close(root "/" path)
        }
        { doc = $1; ln = $2; blk = $3; code = $0
          sub(/^[^:]*:[0-9]+:[0-9]+:/, "", code)
          sub(/'"'"'.*$/, "", code)
          key = doc SUBSEP blk

          if (code ~ /^(OBJ|obj)([[:space:]]|$)/) { sect[key] = "OBJ"; next }
          if (code ~ /^(CON|con)([[:space:]]|$)/) { sect[key] = "CON"; next }
          if (code ~ /^(PUB|PRI|DAT|VAR|pub|pri|dat|var)([[:space:]]|$)/) { sect[key] = "OTHER"; next }

          if (sect[key] == "OBJ" && match(code, /"[^"]+"/)) {
              o = substr(code, RSTART + 1, RLENGTH - 2)
              sub(/\.spin2$/, "", o)
              objs[key, ++nobj[key]] = o
              loadconsts(o)
              next
          }
          if (sect[key] == "CON") {
              # Each comma-separated definition on the line is judged on its own. Two are not
              # copies: one whose value refers to a constant of an object (NAME = obj.NAME, or an
              # expression of one), which derives the value instead of restating it; and a DEBUG_
              # symbol (DEBUG_MASK, DEBUG_COGS, DEBUG_PIN_*, DEBUG_BAUD), which the compiler reads
              # from the CON block of each object, so every object that sets one must define it.
              # A literal is not a copy either when the same fragment also derives that name from
              # the object: the two are the branches of a build-time choice (an #ifdef selecting
              # another socket), and the derived branch keeps the object the source of truth.
              rest = code
              while (match(rest, /[A-Za-z_][A-Za-z0-9_]*[[:space:]]*=[^,]*/)) {
                  def = substr(rest, RSTART, RLENGTH)
                  rest = substr(rest, RSTART + RLENGTH)
                  nm = def; sub(/[[:space:]]*=.*$/, "", nm)
                  val = def; sub(/^[^=]*=[[:space:]]*/, "", val); sub(/[[:space:]]+$/, "", val)
                  if (nm ~ /^DEBUG_/) continue
                  if (val ~ /[A-Za-z_][A-Za-z0-9_]*\.[A-Za-z_]/) { derived[key, nm] = 1; continue }
                  cname[key, ++ncon[key]] = nm; cline[key, ncon[key]] = ln
              }
          } }
        END {
            for (k in nobj)
                for (i = 1; i <= nobj[k]; i++)
                    for (j = 1; j <= ncon[k]; j++)
                        if (((objs[k, i], cname[k, j]) in consts) && !((k, cname[k, j]) in derived)) {
                            split(k, kk, SUBSEP)
                            print kk[1] ":" cline[k, j] ": " cname[k, j] " duplicates " objs[k, i] "." cname[k, j]
                        }
        }
    ' "$TMP/frag.txt" 2>/dev/null | sort -u)
    if [[ -n "$hits" ]]; then
        while IFS= read -r h; do fail "${h%%:*}" "at :$(echo "$h" | cut -d: -f2) —$(echo "$h" | cut -d: -f3-)"; done <<< "$hits"
        found=1
    fi
    [[ $found -eq 0 ]] && echo -e "  ${GREEN}None.${NC}"
fi

# --- Rule 4.11: comments describe the code, never how it was built or tested ----
# A comment in shipped source is documentation. Work-tracking identifiers, development
# schedule words and recorded test results describe our process, not the code, and go stale the day
# they are written. tools/check-source-annotations.sh is a verbatim copy of the central
# checker (it skips itself by content). The one driver copy it excludes is an earlier
# release kept VERBATIM (v1.6.1), so its comments are history, not ours to edit.
echo ""
echo -e "${CYAN}Source annotations — no task ids, punch ids, sprint words or test results in comments${NC}"
ANNOT_EXCLUDE="diagnostic-tests/micro_sd_fat32_fs_v161.spin2"
annot_hits=$(SOURCE_ANNOTATION_EXCLUDE="$ANNOT_EXCLUDE" bash "$ROOT/tools/check-source-annotations.sh" \
    --include '*.spin2' --include '*.spin2h' "$ROOT" 2>"$TMP/annot.err")
annot_rc=$?
case $annot_rc in
    0)  echo -e "  ${GREEN}None.${NC} $(grep -m1 'examined' "$TMP/annot.err" | sed 's/^check-source-annotations: //')" ;;
    1)  while IFS= read -r h; do fail "${h%%:*}" "at :$(echo "$h" | cut -d: -f2) —$(echo "$h" | cut -d: -f3-)"; done <<< "$annot_hits" ;;
    *)  fail "tools/check-source-annotations.sh" "did not run (exit $annot_rc): $(head -1 "$TMP/annot.err")" ;;
esac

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
if [[ $fails -eq 0 && $reviews -eq 0 ]]; then
    echo -e "${GREEN}Conformant on every mechanical rule.${NC}"
elif [[ $fails -eq 0 ]]; then
    echo -e "${GREEN}No FAIL findings.${NC} ${YELLOW}${reviews} REVIEW item(s) — a judgement call, see notes above.${NC}"
else
    echo -e "${RED}${fails} FAIL finding(s)${NC}, ${YELLOW}${reviews} REVIEW item(s)${NC}."
fi
echo ""

# --- COVERAGE: what passed, what was not checked, what is ASSIGNED BUT UNWRITTEN ---
#
# A gate command must report THREE things, and the third is the one that hides: an
# unimplemented T1 rule looks exactly like a rule with nothing to say, so the gate reads
# green over rules it never wrote.
#
# ⛔ EVERY NUMBER BELOW IS DERIVED AT RUN TIME -- from the guide's own tier tags and
# from this script's own "# --- Rule N.N:" markers. Nothing is transcribed. A second
# hand-maintained list would drift against a guide that moves.
GUIDE="$HOME/.claude/skills-docs/guides/spin2-authoring-guide.md"

if [ -r "$GUIDE" ]; then
    # Rule ids by tier, straight off the guide headings: "### 2.1.3 Title  ·  **T1**"
    t1_ids=$(grep -E '^#{2,4} [0-9]+(\.[0-9]+)* .*\*\*T1' "$GUIDE" \
             | sed -E 's/^#+ ([0-9]+(\.[0-9]+)*) .*/\1/' | sort -u)
    t2_ids=$(grep -E '^#{2,4} [0-9]+(\.[0-9]+)* .*\*\*T2\*\*' "$GUIDE" \
             | sed -E 's/^#+ ([0-9]+(\.[0-9]+)*) .*/\1/' | sort -u)
    t3_ids=$(grep -E '^#{2,4} [0-9]+(\.[0-9]+)* .*\*\*T3' "$GUIDE" \
             | sed -E 's/^#+ ([0-9]+(\.[0-9]+)*) .*/\1/' | sort -u)
    # What THIS script actually implements, from its own section markers.
    # ⛔ NOT "$0": this script cd's to $ROOT above, so a relative $0 no longer
    # resolves and grep fails -- which rendered the count as a clean "0 of 32",
    # a DISCOVERY FAILURE PRESENTED AS A ZERO.
    SELF="$SCRIPT_DIR/$(basename "${BASH_SOURCE[0]}")"
    impl_ids=$(grep -oE '^[[:space:]]*# --- Rule [0-9]+(\.[0-9]+)*:' "$SELF" \
             | sed -E 's/.*Rule ([0-9]+(\.[0-9]+)*):/\1/' | sort -u)
    if [ ! -r "$SELF" ]; then
        echo "  ${RED}CANNOT READ SELF ($SELF) -- coverage not computable. Refusing${NC}"
        echo "  ${RED}to print a count, because an undiscovered rule and an${NC}"
        echo "  ${RED}unimplemented one would be indistinguishable zeros.${NC}"
        exit 2
    fi

    n_t1=$(printf '%s\n' "$t1_ids" | grep -c '[0-9]')
    n_t2=$(printf '%s\n' "$t2_ids" | grep -c '[0-9]')
    n_t3=$(printf '%s\n' "$t3_ids" | grep -c '[0-9]')
    n_impl=$(printf '%s\n' "$impl_ids" | grep -c '[0-9]')
    missing=$(comm -23 <(printf '%s\n' "$t1_ids" | grep '[0-9]') \
                       <(printf '%s\n' "$impl_ids" | grep '[0-9]') | tr '\n' ' ')
    n_missing=$(printf '%s\n' "$missing" | tr ' ' '\n' | grep -c '[0-9]')

    echo "  ${CYAN}COVERAGE${NC} (derived from the guide, not transcribed):"
    echo "    T1 implemented here ... $n_impl of $n_t1"
    echo "    T2 not checked here .... $n_t2 rules -- agent-auditable, NOT \"a human read\"."
    echo "                             Semantic judgement, performed repeatably and with"
    echo "                             citations. Evidence goes to the audit_record named"
    echo "                             in .claude/skill-conventions.md."
    [ "$n_t3" -gt 0 ] && \
    echo "    T3 ........................ $n_t3 rules -- Stephen's, architectural intent."
    if [ "$n_missing" -gt 0 ]; then
        echo "    ${YELLOW}T1 ASSIGNED BUT UNWRITTEN  $n_missing rules: $missing${NC}"
        echo "    ${YELLOW}  ^ a tier is an ASSIGNMENT, not a state. These are script-checkable,${NC}"
        echo "    ${YELLOW}    classified as such, and implemented by nothing -- so this gate is${NC}"
        echo "    ${YELLOW}    silently green over them. Not a FAIL; a declared hole.${NC}"
    else
        echo "    ${GREEN}T1 assigned but unwritten  none -- every T1 rule has a checker.${NC}"
    fi
else
    echo "  ${RED}COVERAGE UNKNOWN -- guide not readable at $GUIDE${NC}"
    echo "  ${RED}A verdict whose scope cannot be computed does not get to claim one.${NC}"
fi
echo "  Rules: the central Spin2 authoring guide (tiers live on each rule's heading)."
echo ""

[[ $fails -gt 0 ]] && exit 1
exit 0
