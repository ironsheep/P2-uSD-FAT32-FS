#!/usr/bin/env bash
# check_worker_deadlines.sh -- fail when the driver reads the counter's upper long outside the clock.
#
# WHY THIS EXISTS.  GETMS() and GETSEC() read the 64-bit counter's upper long, and so does a
# PASM `getct x wc`. On a cog in a group of four (cogs 0-3 or 4-7) that had no running cog at a
# rollover of the lower long, that upper long is stale until the group's next rollover, when it
# jumps by one wrap (13.4 s at 320 MHz): P2 erratum E3. The driver's worker can land in 4-7, and
# the clock's settle rule means every such session meets that rollover within one wrap of
# start(). A deadline armed across it on the upper long expires at once, and a healthy card
# returns E_TIMEOUT. So every card deadline in the driver is a lower-long GETCT() difference
# (DOCs/P2-HAZARD-REGISTER.md, TIM-9), and this check keeps it that way.
#
# Only one test seed covers a reverted deadline (the busy wait's), so this check is what covers
# every other site. It is a tools/check_*.sh, so the crossing gate, which globs them, runs it.
#
# WHAT IT ALLOWS, by location, never by text:
#   - `getct ... wc` inside PRI ct64 and PRI tbRead: the clock's own 64-bit reads, which the
#     settle rule exists to correct;
#   - GETMS() inside the CMD_TEST_LONG_SCAN arm of the worker's dispatch: a TEST_HOOKS command
#     that scans for a requested number of milliseconds, no card deadline. At most two uses.
# Everything else fails: any case of getms/getsec (Spin2 is case-insensitive), anywhere.
#
# WHAT IT IGNORES: ' comments, '' doc lines, { } and {{ }} block comments, the text of string
# literals, and DEBUG statements (a debug statement's text is never a deadline).
#
# Usage: ./check_worker_deadlines.sh [file]   (default: the driver; exits 0 clean, 1 on a hit)
#        ./check_worker_deadlines.sh --self-test
# Bash 3.2 compatible.

set -u
here="$(cd "$(dirname "$0")" && pwd)"

scan() {
  local file="$1" label="$2"
  awk -v label="$label" '
    BEGIN { hits = 0; inblock = 0; method = ""; inscan = 0; scanuses = 0 }
    {
      line = $0
      # block comments: {{ }} and { } (not nested here; the driver does not nest them)
      if (inblock) {
        if (index(line, "}") > 0) { inblock = 0; line = substr(line, index(line, "}") + 1) } else next
      }
      while ((p = index(line, "{")) > 0) {
        rest = substr(line, p + 1)
        if ((q = index(rest, "}")) > 0) { line = substr(line, 1, p - 1) " " substr(rest, q + 1) }
        else { line = substr(line, 1, p - 1); inblock = 1; break }
      }
      gsub(/"[^"]*"/, "\"\"", line)                 # string literal text is never code
      c = index(line, "\047"); if (c > 0) line = substr(line, 1, c - 1)   # drop a comment
      u = toupper(line)
      if (u ~ /^(PUB|PRI|CON|DAT|VAR|OBJ)([ \t]|$)/) {
        method = ""; inscan = 0
        if (u ~ /^(PUB|PRI)[ \t]/) { m = u; sub(/^(PUB|PRI)[ \t]+/, "", m); sub(/[^A-Z0-9_].*$/, "", m); method = m }
      }
      if (u ~ /^[ \t]*CMD_[A-Z0-9_]+[ \t]*:/) { inscan = (u ~ /^[ \t]*CMD_TEST_LONG_SCAN[ \t]*:/) }
      if (u ~ /^[ \t]*DEBUG/) next
      bad = ""
      if (u ~ /GETSEC[ \t]*\(/) bad = "GETSEC()"
      else if (u ~ /GETMS[ \t]*\(/) {
        if (inscan && scanuses < 2) { scanuses++ } else bad = "GETMS()"
      }
      else if (u ~ /(^|[ \t])GETCT[ \t]+[A-Z0-9_]+[ \t]+WC/) {
        if (method != "CT64" && method != "TBREAD") bad = "getct ... wc"
      }
      if (bad != "") {
        printf "  %s at %s:%d: %s\n", bad, label, NR, $0
        hits++
      }
    }
    END { exit (hits > 0) ? 1 : 0 }
  ' "$file"
}

if [ "${1:-}" = "--self-test" ]; then
  t="$(mktemp -d)"
  pass=0; fail=0
  printf "PRI f()\n  t := getms() + 5\n" > "$t/a"
  if scan "$t/a" a >/dev/null; then echo "  self-test: lowercase getms() not caught"; fail=1; else pass=$((pass+1)); fi
  printf "PRI f()\n  s := GETSEC()\n" > "$t/b"
  if scan "$t/b" b >/dev/null; then echo "  self-test: GETSEC() not caught"; fail=1; else pass=$((pass+1)); fi
  printf "PRI f() | x\n  org\n    getct x wc\n  end\n" > "$t/c"
  if scan "$t/c" c >/dev/null; then echo "  self-test: getct wc outside the clock not caught"; fail=1; else pass=$((pass+1)); fi
  printf "PRI ct64() : lo, hi\n  org\n    getct hi wc\n  end\n" > "$t/d"
  if scan "$t/d" d >/dev/null; then pass=$((pass+1)); else echo "  self-test: getct wc in ct64 wrongly flagged"; fail=1; fi
  printf "PRI f()\n  ' t := GETMS()\n  DEBUG(\"GETMS() is not used\")\n  s := @\"GETMS()\"\n{ t := GETMS() }\n" > "$t/e"
  if scan "$t/e" e >/dev/null; then pass=$((pass+1)); else echo "  self-test: a comment, DEBUG or string was flagged"; fail=1; fi
  printf "PRI w()\n  case c\n    CMD_TEST_LONG_SCAN:\n      t0 := GETMS()\n      x := GETMS()\n    CMD_OTHER:\n      y := GETMS()\n" > "$t/f"
  if scan "$t/f" f >/dev/null; then echo "  self-test: GETMS() outside the scan arm not caught"; fail=1; else pass=$((pass+1)); fi
  rm -rf "$t"
  if [ "$fail" -ne 0 ]; then echo "check_worker_deadlines --self-test: FAIL"; exit 1; fi
  echo "check_worker_deadlines --self-test: $pass of 6 cases passed"
  exit 0
fi

target="${1:-$here/../src/micro_sd_fat32_fs.spin2}"
if [ ! -f "$target" ]; then
  echo "check_worker_deadlines: file not found: $target"
  exit 1
fi
if scan "$target" "src/micro_sd_fat32_fs.spin2"; then
  echo "check_worker_deadlines: clean -- no upper-long read in the driver outside the clock (ct64, tbRead) and CMD_TEST_LONG_SCAN's length."
  exit 0
fi
echo "check_worker_deadlines: FAIL -- card deadlines are lower-long GETCT() differences (DOCs/P2-HAZARD-REGISTER.md, TIM-9)."
exit 1
