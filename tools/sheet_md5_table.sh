#!/bin/sh
# sheet_md5_table.sh -- print a run sheet's "Preflight files" table for the files given.
#
# Usage (from tools/):  ./sheet_md5_table.sh <path> [<path>...]
#
# Each path is relative to tools/, written exactly as the sheet names it. The output is the
# markdown table the bench compares against `md5 -q <path>` on macOS, built here with md5sum,
# which prints the same 32 hex digits. A path that does not exist ends the script with exit 1,
# so a sheet is never written with a hash of nothing.
set -e
cd "$(dirname "$0")"
[ "$#" -gt 0 ] || { echo "usage: ./sheet_md5_table.sh <path> [<path>...]" >&2; exit 64; }
echo '| file | `md5 -q` |'
echo '|---|---|'
for f in "$@"; do
	[ -f "$f" ] || { echo "sheet_md5_table: no such file: $f" >&2; exit 1; }
	h=$(md5sum "$f" | cut -c1-32)
	echo "| \`$f\` | \`$h\` |"
done
