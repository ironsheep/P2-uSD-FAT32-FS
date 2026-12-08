#!/usr/bin/env bash
# check_bus_cs_raises.sh -- C1 of the bus rework: fail when the driver raises CS outside an end method.
#
# WHY THIS EXISTS.  A transaction ends with CS high and one byte clocked (endTransaction*, endCard, sampleLine), and a
# bare pinh(cs) is how a call used to leave a card deselected in the middle of a block, or with no byte clocked after
# it, which the card answers by driving the line until something clocks it. So every pinh(cs) in the driver is either
# inside one of the methods that own the end, or is a site classified here, by method and ordinal, with its reason.
#
# WHAT IT ALLOWS, by location, never by text:
#   - every pinh(cs) inside PRI endTransaction, PRI endTransactionClocked, PRI endCard, PRI recoverToIdle (the clock
#     helper) and PRI sampleLine;
#   - the sites on C1_ALLOW in check_bus_lib.py, keyed by method name and the ordinal of the pinh(cs) within that
#     method, each with the reason it is not an end that needs this rule. A key that no longer matches a pinh(cs)
#     fails as STALE, so a moved or removed site cannot leave a silent exemption behind.
#
# WHAT IT IGNORES: ' comments, '' doc lines, { } and {{ }} block comments, the text of string literals, DEBUG
# statements and preprocessor lines (both branches of an #ifdef are read; see check_bus_lib.py).
#
# The scan is check_bus_lib.py's, shared with the other bus checkers; this file is its bash entry point.
# Usage: ./check_bus_cs_raises.sh [file]   (default: the driver; exits 0 clean, 1 on a hit)
#        ./check_bus_cs_raises.sh --self-test
# Bash 3.2 compatible.

set -u
here="$(cd "$(dirname "$0")" && pwd)"
exec python3 -I "$here/check_bus_lib.py" cs_raises "$@"
