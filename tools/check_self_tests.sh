#!/usr/bin/env bash
#
# check_self_tests.sh -- run every host tool's self-test, and fail if any fails or is missing.
#
# WHY THIS EXISTS. The host tools that judge a run (the card gate, the catalog runner and
# generator, the restore replay, the suite-audit gate, the capture decoders) each carry a
# self-test that proves the tool can fail. A self-test that no gate runs proves nothing between
# the edits that break it: the card-gate vectors could drift from the table they are generated
# from, and the apparatus would go green against a stale copy. This script is part of the build
# gate (BUILD_COMMAND), so every one of them runs at every full gate.
#
# Usage:  tools/check_self_tests.sh          run every self-test below, one line each
#         tools/check_self_tests.sh --list   print the list and exit
#
# Exit:   0 every self-test passed | 1 at least one failed | 2 a listed self-test is missing
#
# ADDING ONE. A new tools/test_*.py or tools/test_*.sh, or a new `--check` mode, is added to
# SELF_TESTS below in the same change. The closing check fails when a tools/test_* file exists
# that the list does not name, so a self-test cannot be added and forgotten.
#
# Bash 3.2 clean: no associative arrays, no mapfile.

set -o pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$HERE" || exit 2

# One entry per self-test: the command, run from tools/.
SELF_TESTS=(
    "python3 -I test_bus_audit.py"
    "python3 -I test_cap_attribute.py"
    "python3 -I test_cap_decode.py"
    "python3 -I test_cap_extract.py"
    "python3 -I test_cap_measure.py"
    "python3 -I test_cap_shakeout.py"
    "python3 -I test_cap_synth.py"
    "python3 -I test_capture_inventory.py"
    "python3 -I test_card_gate.py"
    "python3 -I test_catalog_generate.py"
    "python3 -I test_catalog_labels.py"
    "python3 -I test_cmd_crc.py"
    "python3 -I test_cmd_crc_limbs.py"
    "python3 -I test_derive_test_counts.py"
    "python3 -I test_find_singleton_diamonds.py"
    "python3 -I test_hub_diff.py"
    "python3 -I test_log_decode.py"
    "python3 -I test_rec_extract.py"
    "python3 -I test_reconcile_test_counts.py"
    "python3 -I test_restore_replay.py"
    "python3 -I test_tx_verify.py"
    "bash test_catalog_pass.sh"
    "bash test_check_suite_audits.sh"
    "bash test_run_apparatus_keys.sh"
    "bash test_run_apparatus_checks.sh"
    "bash test_harvest_catalog.sh"
    "bash test_seal.sh"
    "bash test_sheet_ready.sh"
    "bash check_runner_verdicts.sh"
    "bash check_suite_declarations.sh"
    "python3 -I check_declared_counts.py --selftest"
    "bash run_shipped_programs.sh --self-test"
    "python3 -I gen_card_vectors.py --check"
    "python3 -I seed_fault.py --check"
    "python3 -I seed_fault.py --selftest"
    "bash seed_campaign.sh --selftest"
    "bash check_bus_cs_raises.sh --self-test"
    "bash check_bus_recover_sites.sh --self-test"
    "python3 -I check_bus_cmd_judged.py --selftest"
    "python3 -I check_bus_exit_state.py --selftest"
    "python3 -I check_debug_results_stored.py --selftest"
)

if [ "${1:-}" = "--list" ]; then
    for t in "${SELF_TESTS[@]}"; do echo "$t"; done
    exit 0
fi
if [ $# -gt 0 ]; then
    sed -n '/^# Usage:/,/^# Exit:/p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//' >&2
    exit 2
fi

# script_of "<command>": the command's script file, its first word ending .py or .sh
script_of() {
    local w
    for w in $1; do
        case "$w" in *.py|*.sh) echo "$w"; return ;; esac
    done
}

OUT_DIR="$(mktemp -d "${TMPDIR:-/tmp}/check_self_tests.XXXXXX")" || exit 2
trap 'rm -rf "$OUT_DIR"' EXIT

n_pass=0; n_fail=0; n_missing=0; i=0
for t in "${SELF_TESTS[@]}"; do
    i=$((i + 1))
    script=$(script_of "$t")
    if [ ! -f "$script" ]; then
        echo "  MISSING  $t"
        n_missing=$((n_missing + 1))
        continue
    fi
    log="$OUT_DIR/$i.log"
    if $t > "$log" 2>&1; then
        echo "  PASS     $t"
        n_pass=$((n_pass + 1))
    else
        rc=$?
        echo "  FAIL     $t  (exit $rc; last lines below)"
        tail -5 "$log" | sed 's/^/             /'
        n_fail=$((n_fail + 1))
    fi
done

# Every tools/test_* file must be on the list.
unlisted=0
for f in test_*.py test_*.sh; do
    [ -f "$f" ] || continue
    found=0
    for t in "${SELF_TESTS[@]}"; do
        [ "$(script_of "$t")" = "$f" ] && found=1
    done
    if [ "$found" -eq 0 ]; then
        echo "  UNLISTED $f  (add it to SELF_TESTS)"
        unlisted=$((unlisted + 1))
    fi
done

echo "check_self_tests: ${#SELF_TESTS[@]} listed, $n_pass passed, $n_fail failed, $n_missing missing, $unlisted unlisted"
[ "$n_missing" -gt 0 ] && exit 2
[ "$n_fail" -gt 0 ] || [ "$unlisted" -gt 0 ] && exit 1
exit 0
