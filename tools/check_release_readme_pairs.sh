#!/usr/bin/env bash
#
# check_release_readme_pairs.sh -- relate each .release/ README variant to its src/ twin.
#
# release.yml copies hand-maintained README variants from .release/ over their repo
# counterparts when it builds the bundle, so each has two copies and only the .release one
# ships. check_doc_counts.sh scans both for numbers; nothing compared the rest. A bundle README
# legitimately differs from a repo README (no tools/, no harness paths, different links), so
# the point is not identity -- it is that every divergence in a FACT is intentional and
# recorded.
#
# THE PAIRS are derived, not listed: every `cp .release/<p> "${DEST}/<p>"` line in
# .github/workflows/release.yml is a pair (<p> in .release/ and <p> in the repo). A variant
# under .release/ that release.yml does not copy is reported as an ORPHAN (the way
# .release/src/regression-tests/README.md once sat there for months); so is a copy line whose
# twin is missing.
#
# THE FACTS COMPARED, per pair, as sets (a fact present in one copy and absent from the other
# is a drift):
#   spin2  every *.spin2 file the README names (utilities, demos, examples, suites)
#   doc    every *.md document the README names or links (the documentation table)
#   api    every  sd.<method>(  call in the README, which includes its code samples
# Section headings and prose are not compared: they differ on purpose.
#
# DELIBERATE DIVERGENCE is recorded, with its reason, in tools/release_readme_divergence.txt:
#       <pair>|<kind>|<token>|<side>|<reason>      side is src-only or release-only
# A drift nobody recorded is UNCONFIRMED and fails the check. A recorded divergence that no
# longer drifts is STALE and also fails: a record that outlives its fact reads as protection
# while covering nothing.
#
# Not covered: whether a fact is TRUE (check_doc_api.sh checks that a documented call exists),
# and numeric counts (check_doc_counts.sh).
#
# Usage:  tools/check_release_readme_pairs.sh [--root <repo-root>]
# Exit:   0 every divergence is recorded and current | 1 unconfirmed drift, stale record, or an
#         orphan/missing twin | 2 nothing could be checked (that is not a pass)
# Bash 3.2 clean (macOS): no mapfile, no associative arrays.

set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [ "${1:-}" = "--root" ]; then ROOT="${2:?--root needs a path}"; fi
YML="$ROOT/.github/workflows/release.yml"
DIVERGENCE="$ROOT/tools/release_readme_divergence.txt"

if [ ! -f "$YML" ]; then
    echo "check_release_readme_pairs: $YML not found -- no pairs can be derived. RESULT: UNCHECKED" >&2
    exit 2
fi

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

# pairs from the workflow's own copy lines
grep -oE 'cp \.release/[A-Za-z0-9_./-]*README\.md' "$YML" | sed 's|^cp \.release/||' | sort -u > "$TMP/pairs"
if [ ! -s "$TMP/pairs" ]; then
    echo "check_release_readme_pairs: no 'cp .release/.../README.md' line in release.yml -- derived zero pairs. RESULT: UNCHECKED" >&2
    exit 2
fi

FAIL=0
: > "$TMP/drift"      # pair|kind|token|side

# facts <file> <kind>  -> sorted unique tokens
facts() {
    case "$2" in
        spin2) grep -oE '[A-Za-z0-9_./-]+\.spin2' "$1" | sed 's|.*/||' | sort -u ;;
        doc)   grep -oE '[A-Za-z0-9_./-]+\.md'    "$1" | sed 's|.*/||' | sort -u ;;
        api)   grep -oE '(^|[^A-Za-z0-9_])sd\.[A-Za-z0-9_]+\(' "$1" | sed -E 's/^[^s]*//; s/\($//' | sort -u ;;
    esac
}

# the .release variants that exist but release.yml does not copy
( cd "$ROOT/.release" 2>/dev/null && find . -name 'README*.md' | sed 's|^\./||' | sort -u ) > "$TMP/variants"
while IFS= read -r v; do
    [ -n "$v" ] || continue
    if ! grep -qxF "$v" "$TMP/pairs"; then
        echo "ORPHAN: .release/$v exists but release.yml never copies it -- it ships nowhere"
        FAIL=1
    fi
done < "$TMP/variants"

npairs=0
while IFS= read -r p; do
    npairs=$((npairs + 1))
    rel="$ROOT/.release/$p"; src="$ROOT/$p"
    if [ ! -f "$rel" ]; then echo "MISSING: release.yml copies .release/$p but the file does not exist"; FAIL=1; continue; fi
    if [ ! -f "$src" ]; then echo "MISSING: .release/$p has no repo twin at $p"; FAIL=1; continue; fi
    for kind in spin2 doc api; do
        facts "$src" "$kind" > "$TMP/a"
        facts "$rel" "$kind" > "$TMP/b"
        comm -23 "$TMP/a" "$TMP/b" | while IFS= read -r t; do [ -n "$t" ] && echo "$p|$kind|$t|src-only"; done >> "$TMP/drift"
        comm -13 "$TMP/a" "$TMP/b" | while IFS= read -r t; do [ -n "$t" ] && echo "$p|$kind|$t|release-only"; done >> "$TMP/drift"
    done
done < "$TMP/pairs"

# recorded divergences: first four fields are the key, the fifth is the reason (required)
: > "$TMP/recorded"
if [ -f "$DIVERGENCE" ]; then
    while IFS= read -r line; do
        case "$line" in ''|'#'*) continue ;; esac
        key=$(echo "$line" | cut -d'|' -f1-4)
        reason=$(echo "$line" | cut -d'|' -f5-)
        if [ "$(echo "$line" | awk -F'|' '{print NF}')" -lt 5 ] || [ -z "$(echo "$reason" | tr -d '[:space:]')" ]; then
            echo "BAD RECORD (a reason is required): $line"; FAIL=1; continue
        fi
        echo "$key" >> "$TMP/recorded"
    done < "$DIVERGENCE"
fi
sort -u "$TMP/recorded" -o "$TMP/recorded"
sort -u "$TMP/drift" -o "$TMP/drift"

unconfirmed=$(comm -23 "$TMP/drift" "$TMP/recorded")
stale=$(comm -13 "$TMP/drift" "$TMP/recorded")
ndrift=$(wc -l < "$TMP/drift" | tr -d ' ')
nunc=$(printf '%s' "$unconfirmed" | grep -c . || true)
nstale=$(printf '%s' "$stale" | grep -c . || true)

echo "release README pairs: $npairs derived from release.yml; $ndrift divergence(s) in file/doc/api facts"
if [ "$nunc" -gt 0 ]; then
    echo "UNCONFIRMED drift ($nunc) -- fix one copy, or record it in tools/release_readme_divergence.txt with a reason:"
    printf '%s\n' "$unconfirmed" | awk -F'|' '{ printf "  %-28s %-6s %-44s %s\n", $1, $2, $3, $4 }'
    FAIL=1
fi
if [ "$nstale" -gt 0 ]; then
    echo "STALE records ($nstale) -- recorded in the divergence file but the copies no longer differ there:"
    printf '%s\n' "$stale" | awk -F'|' '{ printf "  %-28s %-6s %-44s %s\n", $1, $2, $3, $4 }'
    FAIL=1
fi

if [ "$FAIL" -eq 0 ]; then
    echo "RESULT: PASS -- every divergence between a .release README and its src twin is recorded and current"
    exit 0
fi
echo "RESULT: FAIL"
exit 1
