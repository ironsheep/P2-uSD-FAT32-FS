#!/bin/bash
# lib_test.sh -- the counters and assertions the tools' self-tests share, defined once.
#
# Sourced by test_catalog_pass.sh, test_check_suite_audits.sh, test_harvest_catalog.sh and
# test_run_apparatus_keys.sh. Nothing here runs anything.
#
#   PASS FAIL                  the counters; the caller prints them and decides the exit code
#   ok                         counts one pass
#   bad <message>              counts one failure and prints "FAIL: <message>"
#   expect_eq <name> <got> <want>
#   expect_has <name> <text> <needle>      the text holds the needle; a failure shows the first
#                                          LT_SHOW_BYTES bytes of the text
#   expect_lacks <name> <text> <needle>    the text does not hold it
#
# LT_SHOW_BYTES (default 900) is how much of the text a failed expect_has prints; set it before
# sourcing to change it.
#
# Kept bash 3.2 clean for macOS.

PASS=0; FAIL=0
LT_SHOW_BYTES="${LT_SHOW_BYTES:-900}"
ok()  { PASS=$((PASS + 1)); }
bad() { FAIL=$((FAIL + 1)); echo "FAIL: $1"; }
expect_eq() {    # expect_eq <name> <got> <want>
    if [ "$2" = "$3" ]; then ok; else bad "$1: got [$2] want [$3]"; fi
}
expect_has() {   # expect_has <name> <text> <needle>
    case "$2" in *"$3"*) ok ;; *) bad "$1: [$3] not found in: $(printf '%s' "$2" | head -c "$LT_SHOW_BYTES")" ;; esac
}
expect_lacks() { # expect_lacks <name> <text> <needle>
    case "$2" in *"$3"*) bad "$1: [$3] unexpectedly present" ;; *) ok ;; esac
}
