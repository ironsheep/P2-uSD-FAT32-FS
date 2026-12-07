#!/bin/bash
# check_flexspin.sh -- prove every shipped program compiles with flexspin.
#
# WHY THIS EXISTS. The conditional-compilation guide says flexspin is compile-checked for the
# programs a user runs and the driver as they configure it: the demo shell, the examples and the
# utilities each build in flexspin's Nu bytecode mode (-2nu) and fit hub RAM, and in its default
# native mode (-2) every one but the demo shell builds and fits. Those sentences stay true only if
# something re-checks them on the code being released, so this script checks those build and fit
# verdicts, and check_compiles.sh runs it. It does not pin the flexspin version the guide names
# (it prints the one it used). The regression suites and the test framework are pnut-ts only and
# are not built here.
#
# The targets are read from .github/workflows/release.yml: every top-level program it copies
# (src/DEMO/SD_*.spin2, src/EXAMPLES/SD_*.spin2, src/UTILS/SD_*.spin2), so a program added to
# the release is checked without editing this file. Nothing is run on hardware.
#
# Usage:  cd tools && ./check_flexspin.sh
# Exit:   0 every claim holds; 1 a claim fails (a build error, or a native build that no longer
#         matches the guide); 2 refusal (flexspin not found, or no target read from release.yml).

set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
RELEASE_YML="$ROOT/.github/workflows/release.yml"
NATIVE_TOO_LARGE="SD_demo_shell"            # the one program the guide says does not fit natively
MIN_TARGETS=11                              # the demo shell, four examples, six utilities
HUB_BYTES=524288                            # the P2's hub RAM: a binary larger than this cannot load

FLEXSPIN="$(command -v flexspin || true)"
if [ -z "$FLEXSPIN" ] && [ -x /opt/flexprop/bin/flexspin ]; then
    FLEXSPIN=/opt/flexprop/bin/flexspin
fi
if [ -z "$FLEXSPIN" ]; then
    echo "REFUSED: flexspin not found (PATH, /opt/flexprop/bin): nothing was checked" >&2
    exit 2
fi

mapfile -t TARGETS < <(grep -oE 'src/(DEMO|EXAMPLES|UTILS)/SD_[A-Za-z0-9_]+\.spin2' "$RELEASE_YML" | sort -u)
if [ "${#TARGETS[@]}" -lt "$MIN_TARGETS" ]; then
    echo "REFUSED: ${#TARGETS[@]} shipped programs read from $RELEASE_YML, fewer than $MIN_TARGETS" >&2
    exit 2
fi
if ! printf '%s\n' "${TARGETS[@]}" | grep -q "/$NATIVE_TOO_LARGE\.spin2$"; then
    echo "REFUSED: $NATIVE_TOO_LARGE is not among the targets read from $RELEASE_YML" >&2
    exit 2
fi

OUT="$(mktemp -d)"
trap 'rm -rf "$OUT"' EXIT
echo "flexspin: $("$FLEXSPIN" --version 2>&1 | grep -m1 -i version)"
echo "targets:  ${#TARGETS[@]} shipped programs (from release.yml)"

fail=0
for rel in "${TARGETS[@]}"; do
    name="$(basename "$rel" .spin2)"
    for mode in -2nu -2; do
        log="$OUT/$name$mode.txt"
        ( cd "$ROOT" && "$FLEXSPIN" "$mode" -I src -I src/UTILS -I src/DEMO \
            -o "$OUT/$name$mode.binary" "$rel" ) > "$log" 2>&1
        rc=$?
        too_large=0
        grep -q "exceeds maximum" "$log" && too_large=1
        size="$(stat -c %s "$OUT/$name$mode.binary" 2>/dev/null || echo 0)"
        [ "$size" -gt "$HUB_BYTES" ] && too_large=1
        verdict="ok"
        if [ "$rc" -ne 0 ]; then
            verdict="FAIL: did not compile"
            fail=1
        elif [ "$mode" = "-2" ] && [ "$name" = "$NATIVE_TOO_LARGE" ] && [ "$too_large" -eq 0 ]; then
            verdict="FAIL: now fits natively; the guide says it does not"
            fail=1
        elif [ "$too_large" -eq 1 ] && ! { [ "$mode" = "-2" ] && [ "$name" = "$NATIVE_TOO_LARGE" ]; }; then
            verdict="FAIL: larger than hub RAM"
            fail=1
        elif [ "$too_large" -eq 1 ]; then
            verdict="ok (larger than hub RAM natively, as the guide says)"
        fi
        printf "  %-5s %-30s %s\n" "$mode" "$name" "$verdict"
        if [ "${verdict#FAIL}" != "$verdict" ]; then
            grep -E "error:|exceeds maximum" "$log" | sed "s#$ROOT/##" | head -5 | sed 's/^/        /'
        fi
    done
done

if [ "$fail" -ne 0 ]; then
    echo "RESULT: FAIL -- a flexspin claim in the conditional-compilation guide does not hold"
    exit 1
fi
echo "RESULT: PASS -- every shipped program compiles with flexspin as the guide says"
exit 0
