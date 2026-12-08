#!/usr/bin/env bash
# check_bus_recover_sites.sh -- C2 of the bus rework: fail when the recovery and the card's end are called from
# the wrong place, or a data-phase failure does not end the card.
#
# WHY THIS EXISTS.  The card's end is one bounded step (endCard) at every failure site that may leave the card not
# idle, and a recovery (recoverCard) runs only from the entry gate, the four sector wrappers and the catch-all. A
# failure site that sets its status and returns without the end, a second path that recovers, a command byte put on
# the wire outside frameStart(), or a hand-back that reads or writes a sector, each reintroduces a card left mid-block.
#
# WHAT IT CHECKS (the driver, PRI by PRI):
#   (a) recoverToIdle() is called only from PRI endCard and PRI recoverCard; recoverCard() only from readSector,
#       readSectors, writeSector, writeSectors, cardGate and catchAll;
#   (b) in readSectorOnce, readSectorsOnce, writeSectorOnce, writeSectorsOnce and fetchDataRegisterOnce, every
#       assignment of a non-zero value to status, failure_path, last_cmd25_fail or last_cmd18_fail is on the site table
#       C2_SITES in check_bus_lib.py (method and ordinal), and a site with a phase has an endCard(PH_<phase>) after it
#       in its own block before the block's exit. An unlisted assignment fails, so a new failure site is classified;
#       a table entry that matches nothing fails as STALE;
#   (c) no sp_transfer_8($40 ...) outside PRI frameStart;
#   (d) catchAll() is called once from the dispatcher's finalisation, once from the CMD_STOP arm, once as the last
#       statement of do_idle_flush and nowhere else; and do_release_card, with the part of fs_worker between
#       handback_active's set and clear, calls none of readSector, writeSector, readSectors, writeSectors, recoverCard
#       or catchAll.
#
# WHAT IT IGNORES: ' comments, '' doc lines, { } and {{ }} block comments, the text of string literals, DEBUG
# statements and preprocessor lines (both branches of an #ifdef are read; see check_bus_lib.py).
#
# The scan is check_bus_lib.py's, shared with the other bus checkers; this file is its bash entry point.
# Usage: ./check_bus_recover_sites.sh [file]   (default: the driver; exits 0 clean, 1 on a hit)
#        ./check_bus_recover_sites.sh --self-test
# Bash 3.2 compatible.

set -u
here="$(cd "$(dirname "$0")" && pwd)"
exec python3 -I "$here/check_bus_lib.py" recover_sites "$@"
