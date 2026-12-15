#!/usr/bin/env bash
#
# check-source-annotations.sh — shipped source carries only the product.
#
# Reference implementation for `build-wrapup` (the release gate) and the Spin2
# style gate (`spin2-authoring-guide` §4.11). Searches the COMMENTS of every
# git-tracked source file, in every language it can parse, tests included, for
# annotations that record how the code was built or tested:
#
#   task-id      «#47», or a bare #47 in a comment (also "task#47") — unless the word before it
#                counts something in the code ("write #2", "pin: #8", "SETQ #3"),
#                is issue, bug, PR or test ("pnut-ts issue #12"), or (Spin2/PASM2)
#                a PASM mnemonic stands earlier in the comment, since the
#                immediate follows the operand. The counting words are the list
#                in bare_task_id (pin, cog, step, phase, round, run, ...). The
#                filter is by that word alone: it cannot tell a hardware count
#                from a build step, or whose issue it is, so a reviewer owns those
#   punch-id     S-26, P-3, L-5, K-12, PL-8, ENH-01, BUG-4
#   sprint       the word "sprint", "punch list", "closeout", "retrospective"
#   test-result  a recorded pass/fail: "12/12 pass", "3 tests failed",
#                "verified on the bench", "bench-verified", "2026-09-12: works"
#
# The result and sprint patterns match words, not meaning: a hit on a comment that
# states a fact about the code ("verified against the card response") is removed
# by rewording the comment, never by excluding the file.
#
# Only comments are read. String literals and code are skipped, so a test that
# prints "PASS" or a C `#include` is not a hit, and a comment that only names
# PASS/FAIL as values ("returns FAIL on timeout") is not one either. Markdown is
# not source: README, CHANGELOG and docs are never scanned.
#
# Usage:
#   check-source-annotations.sh [--exclude <path-or-glob>]...
#                               [--include <path-or-glob>]... [repo-dir]
#
# A tracked file with this script's name is skipped only when it is
# byte-identical to the running script (its header names the patterns); it is
# reported as "own copy", not as excluded. A modified copy is scanned.
# Exclusions (vendored code) come from --exclude and from the environment
# variable SOURCE_ANNOTATION_EXCLUDE (the conventions slot of the same name;
# entries separated by spaces or commas). Each entry is a path prefix or a glob
# relative to the repo root, matched the same way whether it arrives by flag or
# by variable, from any working directory. Default: none; a value whose first
# word is `none` (trailing punctuation ignored, prose after it allowed) is the
# default. Never put prose in the slot: any other value is read as entries, and
# the summary lists the entries it parsed.
#
# --include narrows the scan to matching paths (same entry form); the Spin2 style
# gate uses it to examine `.spin2` sources only. Default: every tracked source.
#
# Output: one line per hit, `file:line: kind: comment text`, then a summary on
# stderr naming how many files were examined, and how many tracked files were
# unrecognized (documents, data, images, and any language with no comment style,
# so not read), then a line listing their extensions with counts (`md×3 ino×1`) — a
# result names what it examined.
#
# Comment forms read per language: Lua, SQL, Haskell, Ada and Elm read `--`
# line comments only; PHP reads `//` and `/* */` but not `#`; Ruby and Python read
# `#` line comments only. Block comments (`--[[ ]]`, SQL `/* */`, Ruby `=begin`)
# and docstring text in those languages are not read as such (a docstring line
# containing ` #` with no unbalanced quote before it is read as a comment), yet
# the file counts as examined.
#
# Exit codes: 0 clean · 1 hits found · 2 usage / not a git repo (the gate did
#             not run) · 3 no source files found (nothing examined — report n/a,
#             not a pass; the summary names how many files were excluded) ·
#             4 the scanner failed (the check did not run).
#             Any other status means the check did not run.

set -u

die() { echo "check-source-annotations: $*" >&2; exit 2; }

excludes=()
includes=()
repo="."
while [ $# -gt 0 ]; do
	case "$1" in
		--exclude) [ $# -ge 2 ] || die "--exclude needs a value"; excludes+=("$2"); shift 2 ;;
		--exclude=*) excludes+=("${1#--exclude=}"); shift ;;
		--include) [ $# -ge 2 ] || die "--include needs a value"; includes+=("$2"); shift 2 ;;
		--include=*) includes+=("${1#--include=}"); shift ;;
		-h|--help) awk 'NR > 1 && /^#/ { sub(/^# ?/, ""); print; next } NR > 1 { exit }' "$0"; exit 0 ;;
		-*) die "unknown option: $1" ;;
		*) repo=$1; shift ;;
	esac
done

self_dir=$(cd "$(dirname "$0")" 2>/dev/null && pwd) || die "cannot resolve this script's directory"
self="$self_dir/$(basename "$0")"

exclude_env=${SOURCE_ANNOTATION_EXCLUDE:-}
first=$(printf '%s' "$exclude_env" | tr '[:upper:]' '[:lower:]' | awk '{ print $1; exit }')
while [ -n "$first" ] && [ -z "${first##*[[:punct:]]}" ]; do first=${first%?}; done
[ "$first" = "none" ] && exclude_env=""
if [ -n "$exclude_env" ]; then
	# Globbing off: an entry such as *.min.js must reach is_excluded as written,
	# not as whatever matches in the caller's working directory.
	set -f
	for e in $(printf '%s' "$exclude_env" | tr ',' ' '); do
		case "$e" in none|"") ;; *) excludes+=("$e") ;; esac
	done
	set +f
fi

top=$(git -C "$repo" rev-parse --show-toplevel 2>/dev/null) || die "not a git repository: $repo"
cd "$top" || die "cannot enter $top"

is_excluded() {
	local f=$1 e
	for e in "${excludes[@]+"${excludes[@]}"}"; do
		e=${e%/}
		# Unquoted on purpose: an entry may be a glob.
		# shellcheck disable=SC2254
		case "$f" in $e|$e/*) return 0 ;; esac
	done
	return 1
}

# True when no --include was given, or the path matches one.
is_included() {
	local f=$1 e
	[ "${#includes[@]}" -eq 0 ] && return 0
	for e in "${includes[@]}"; do
		e=${e%/}
		# shellcheck disable=SC2254
		case "$f" in $e|$e/*) return 0 ;; esac
	done
	return 1
}

# Comment syntax by file type. Styles:
#   c      //  and /* */     ' and " and ` are strings
#   cnq    //  and /* */     " only (Swift, Rust: ' is not a string there)
#   hash   #                 ' and " are strings; # must start the line or follow space
#   spin   '   and { } nested (Spin2, PASM2); " is the only string
#   dash   --                (SQL, Lua)
#   html   <!-- -->
style_of() {
	local f=$1 base ext
	base=${f##*/}
	case "$base" in
		Makefile|makefile|GNUmakefile|Dockerfile|Dockerfile.*|*.mk|CMakeLists.txt|Rakefile|Gemfile) echo hash; return ;;
	esac
	case "$base" in
		*.*) ext=$(printf '%s' "${base##*.}" | tr '[:upper:]' '[:lower:]') ;;
		*)
			# No extension: a script with a shebang is hash-commented source.
			if [ "$(head -c 2 "$f" 2>/dev/null)" = "#!" ]; then echo hash; fi
			return ;;
	esac
	case "$ext" in
		spin2|spin|pasm|p2asm|spin2h) echo spin ;;
		c|h|cc|cpp|cxx|hh|hpp|hxx|m|mm|cs|java|kt|kts|scala|go|dart|groovy|gradle|proto|js|mjs|cjs|jsx|ts|tsx|mts|cts|php|css|scss|less|zig) echo c ;;
		swift|rs) echo cnq ;;
		py|sh|bash|zsh|ksh|fish|rb|pl|pm|r|yml|yaml|toml|cmake|ps1|tcl|nim|cfg|conf|ini|properties|tf|nix|awk|sed|bats) echo hash ;;
		sql|lua|hs|ada|adb|ads|elm) echo dash ;;
		html|htm|vue|svelte|xml|xsd|xsl|plist) echo html ;;
		*) ;;
	esac
}

tmp=$(mktemp -d "${TMPDIR:-/tmp}/csa.XXXXXX") || die "cannot create a temp directory"
trap 'rm -rf "$tmp"' EXIT
for s in c cnq hash spin dash html unrec; do : > "$tmp/$s"; done

# "md×3 json×1" for the unrecognized files, or nothing when there are none.
unrec_list() {
	[ -s "$tmp/unrec" ] || return 0
	sort "$tmp/unrec" | uniq -c | awk '{ printf " %s×%s", $2, $1 }'
}

scanned=0
skipped=0
outside=0
owncopy=0
unrecognized=0
while IFS= read -r -d '' f; do
	[ -f "$f" ] && [ ! -L "$f" ] || continue
	# This script's own header describes the patterns; a byte-identical copy is
	# never a hit. A file that merely shares the name is scanned.
	if [ "${f##*/}" = "check-source-annotations.sh" ] && cmp -s "$f" "$self"; then
		owncopy=$((owncopy + 1)); continue
	fi
	if is_excluded "$f"; then skipped=$((skipped + 1)); continue; fi
	if ! is_included "$f"; then outside=$((outside + 1)); continue; fi
	s=$(style_of "$f")
	if [ -z "$s" ]; then
		unrecognized=$((unrecognized + 1))
		case "${f##*/}" in *.*) echo "${f##*.}" ;; *) echo "(none)" ;; esac | tr '[:upper:]' '[:lower:]' >> "$tmp/unrec"
		continue
	fi
	printf '%s\0' "$f" >> "$tmp/$s"
	scanned=$((scanned + 1))
done < <(git ls-files -z)

if [ "$scanned" -eq 0 ]; then
	echo "check-source-annotations: 0 source files found in $top ($skipped excluded, $outside outside --include, $owncopy own copy, $unrecognized unrecognized) — nothing examined; report n/a, not a pass" >&2
	[ "$unrecognized" -eq 0 ] || echo "check-source-annotations: unrecognized:$(unrec_list)" >&2
	exit 3
fi

# The scanner. One pass per line: walk the characters, track string and block
# state, collect comment text, then test the collected text against the patterns.
# POSIX awk only (no gawk extensions), so it runs on macOS and Linux alike.
prog='
function setup() {
	lc = ""; lcws = 0; bo = ""; bc = ""; nest = 0; quotes = "\""; esc = 1
	if (style == "c")    { lc = "//"; bo = "/*"; bc = "*/"; quotes = "\"" sq "`" }
	if (style == "cnq")  { lc = "//"; bo = "/*"; bc = "*/" }
	if (style == "hash") { lc = "#"; lcws = 1; quotes = "\"" sq }
	if (style == "spin") { lc = sq; bo = "{"; bc = "}"; nest = 1; esc = 0 }
	if (style == "dash") { lc = "--"; quotes = "\"" sq }
	if (style == "html") { bo = "<!--"; bc = "-->"; quotes = "" }
}
# A bare #N is a task id unless the last word before it (trailing punctuation
# ignored) counts something in the code or on the bench ("write #2", "pin: #8",
# "cog #1"), or names an upstream report ("pnut-ts issue #12" is a fact about the
# toolchain, not our build id). In Spin2/PASM2 comments a PASM mnemonic anywhere
# earlier in the comment also counts, because the immediate follows the operand,
# never the mnemonic. Those word lists are the whole false-positive filter for this
# pattern; extend them rather than loosening the rule.
function bare_task_id(t,   rest, pre, w, n, i, parts, pasm, off, fn, fparts) {
	rest = t; off = 0
	while (match(rest, /#[0-9]+/)) {
		pre = substr(rest, 1, RSTART - 1)
		w = tolower(pre)
		sub(/[^a-z]+$/, "", w)
		n = split(w, parts, /[^a-z0-9]+/)
		w = (n > 0) ? parts[n] : ""
		if (tolower(pre) ~ /(^|[^a-z0-9_])task$/ && substr(rest, RSTART + RLENGTH, 1) !~ /[0-9A-Za-z_]/) return 1
			if (substr(pre, length(pre), 1) !~ /[A-Za-z0-9_&#\/]/ && substr(rest, RSTART + RLENGTH, 1) !~ /[0-9A-Za-z_]/) {
			if (w !~ /^(write|writes|read|reads|call|calls|pin|pins|cog|cogs|bit|bits|byte|bytes|word|long|port|slot|channel|block|sector|lane|loop|iteration|attempt|pass|step|case|entry|line|row|column|col|arg|param|parameter|buffer|buf|register|reg|bank|unit|no|number|num|rev|version|chip|board|socket|card|pad|round|phase|run|sample|frame|packet|cmd|command|sensor|motor|axis|led|button|key|device|stage|level|layer|index|option|method|object|file|digit|char|field|value|player|hole|test|tests|decision|mount|stall|remount|cause|issue|issues|bug|bugs|pr|prs|setq|setq2|rep|augs|augd|waitx|mov|add|sub|and|or|shl|shr|cmp|djnz|jmp|calla|callb|rdlong|wrlong|rdbyte|wrbyte|rdfast|wrfast|xinit|xcont|xzero|zerox|rdpin|testp|drvl|drvh|dirl|dirh|outl|outh|fltl|getct|waitct|wypin|wxpin|wrpin|setbyte|getbyte|setword|getword|setnib|getnib|rolbyte|rolword|rolnib|movbyts)$/) {
				if (style != "spin") return 1
				pasm = 0
				fn = split(tolower(substr(t, 1, off + RSTART - 1)), fparts, /[^a-z0-9]+/)
				for (i = 1; i < fn; i++) if (fparts[i] ~ /^(mov|cmp|djnz|jmp|calla|callb|rdlong|wrlong|rdbyte|wrbyte|rdfast|wrfast|xinit|xcont|xzero|zerox|rdpin|testp|drvl|drvh|dirl|dirh|outl|outh|fltl|getct|waitct|wypin|wxpin|wrpin|setq|setq2|waitx|augs|augd|shl|shr|rep)$/) pasm = 1
				if (!pasm) return 1
			}
		}
		off += RSTART + RLENGTH - 1
		rest = substr(rest, RSTART + RLENGTH)
	}
	return 0
}
function kind_of(t,   l) {
	if (index(t, "«#") && t ~ /«#[0-9]+»/) return "task-id"
	if (index(t, "#") && bare_task_id(t)) return "task-id"
	if (t ~ /(^|[^A-Za-z0-9_-])([SPLK]|PL|ENH|BUG)-[0-9]+([^0-9A-Za-z_]|$)/) return "punch-id"
	l = tolower(t)
	if (l ~ /(^|[^a-z])sprint([^a-z]|$)/ || l ~ /punch[- ]?list/ || l ~ /(^|[^a-z])(closeout|retrospective)([^a-z]|$)/) return "sprint"
	if (l ~ /[0-9]+ ?\/ ?[0-9]+ (tests? |cases? |checks? )?(pass|passed|passing|fail|failed|failing|green)/) return "test-result"
	if (l ~ /[0-9]+ (of [0-9]+ )?(tests?|cases?|checks?|suites?|runs?) (all )?(pass|passed|passing|fail|failed|failing|green)/) return "test-result"
	if (l ~ /(tested|verified|validated|confirmed|certified|measured|passes|passed|failed) (on|at|against|with|using) (the |a |my |our )?(bench|hardware|rig|board|card|device|target|20[0-9][0-9]-)/) return "test-result"
	if (l ~ /20[0-9][0-9]-[01][0-9]-[0-3][0-9]:? .*(pass|passed|fail|failed|works|verified|confirmed|measured|green)/) return "test-result"
	if (l ~ /(^|[^a-z])(bench|hw|hardware|rig)[- ](verified|tested|validated|confirmed|certified)/) return "test-result"
	if (l ~ /(all|both|every) (tests?|suites?|cases?|checks?) (pass|passed|green)/) return "test-result"
	return ""
}
FNR == 1 { if (!ready) { setup(); ready = 1 } depth = 0; shebang = (substr($0, 1, 2) == "#!") }
{
	line = $0
	if (FNR == 1 && shebang) next
	if (depth == 0) {
		if ((lc == "" || index(line, lc) == 0) && (bo == "" || index(line, bo) == 0)) next
	}
	n = length(line); i = 1; q = ""; cm = ""
	while (i <= n) {
		if (depth > 0) {
			if (substr(line, i, length(bc)) == bc) { depth--; i += length(bc); cm = cm " "; continue }
			if (nest && substr(line, i, length(bo)) == bo) { depth++; i += length(bo); continue }
			cm = cm substr(line, i, 1); i++; continue
		}
		c = substr(line, i, 1)
		if (q != "") {
			if (esc && c == "\\") { i += 2; continue }
			if (c == q) q = ""
			i++; continue
		}
		if (lc != "" && substr(line, i, length(lc)) == lc && (!lcws || i == 1 || substr(line, i - 1, 1) ~ /[ \t;]/)) {
			cm = cm " " substr(line, i + length(lc)); break
		}
		if (bo != "" && substr(line, i, length(bo)) == bo) { depth = 1; i += length(bo); continue }
		if (quotes != "" && index(quotes, c)) { q = c; i++; continue }
		i++
	}
	if (cm == "") next
	k = kind_of(cm)
	if (k == "") next
	gsub(/^[ \t]+|[ \t]+$/, "", cm)
	if (length(cm) > 140) cm = substr(cm, 1, 137) "..."
	print FILENAME ":" FNR ": " k ": " cm
}
'

: > "$tmp/hits"
awk_fail=0
for s in c cnq hash spin dash html; do
	[ -s "$tmp/$s" ] || continue
	xargs -0 awk -v style="$s" -v sq="'" "$prog" < "$tmp/$s" >> "$tmp/hits" || awk_fail=1
done
if [ "$awk_fail" -ne 0 ]; then
	echo "check-source-annotations: the scanner failed; the check did not run" >&2
	exit 4
fi
if [ "${#excludes[@]}" -gt 0 ]; then
	echo "check-source-annotations: exclusion entries: ${excludes[*]}" >&2
fi

hits=$(grep -c '' "$tmp/hits")
files=$(cut -d: -f1 "$tmp/hits" | sort -u | grep -c '')
cat "$tmp/hits"
echo "check-source-annotations: $hits hit(s) in $files file(s); examined $scanned source file(s) in $top ($skipped excluded, $outside outside --include, $owncopy own copy, $unrecognized unrecognized)" >&2
[ "$unrecognized" -eq 0 ] || echo "check-source-annotations: unrecognized:$(unrec_list)" >&2
[ "$hits" -eq 0 ] || exit 1
exit 0
