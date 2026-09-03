#!/usr/bin/env bash
# lib_timeout.sh -- one definition of the compile timeout, because three scripts needed it
# and only one of them had it.
#
# ⛔ macOS DOES NOT SHIP `timeout`(1). It is GNU coreutils. A script that calls it
# unconditionally does not time out on the bench -- it fails to invoke the command at all,
# exits 127 before the compiler is reached, and scores EVERY file as a compile failure.
#
# THIS HAS NOW HAPPENED THREE TIMES IN THIS DIRECTORY, and the third is the reason this file
# exists rather than a fourth comment. `check_debug_cap.sh` was fixed on 2026-08-28 and its
# comment records the post-mortem. `check_compiles.sh` and `check_single_driver.sh` then
# called it unconditionally anyway -- so on 2026-09-03 the container reported
# "check_compiles 105/0" from Linux while the bench got "0 pass, 105 fail" on the same SHA,
# with not one invocation reaching pnut-ts, and the singleton-diamond gate blocked a
# regression sweep by reporting five roots as unbuildable when the tree was clean.
#
# ⭐ THE LESSON IS THE SHARED DEFINITION, NOT THE FLAG. A rule written in one script's
# comment does not travel to the next script. Source this instead of re-deriving it:
#
#     . "$SCRIPT_DIR/lib_timeout.sh"      # provides $TMO and tmo_available
#     $TMO pnut-ts ...
#
# `$TMO` is deliberately UNQUOTED at the call site: it must expand to two words, or to
# nothing at all when neither binary is present. Running bare is correct -- a missing
# watchdog is a smaller harm than a gate that cannot run.

if command -v timeout >/dev/null 2>&1; then
    TMO="timeout 300"; TMO_KIND="timeout"
elif command -v gtimeout >/dev/null 2>&1; then
    TMO="gtimeout 300"; TMO_KIND="gtimeout"
else
    TMO=""; TMO_KIND="none"
fi

# A gate calls this when a compile came back 127: distinguishing "the compiler was never
# reached" from "the source does not compile" is the whole difference between a REFUSAL and
# a finding, and reporting the first as the second is what cost the sweep.
tmo_refuse_if_uninvokable() {
    local rc="$1" out="$2" what="${3:-the compiler}"
    if [[ "$rc" -eq 127 ]] || grep -qi "command not found" <<<"$out"; then
        echo ""
        echo "REFUSING -- exit 127: $what was never invoked (watchdog: $TMO_KIND)."
        echo "  This is NOT a compile failure and must not be counted as one."
        echo "  Nothing here says anything about the source. Fix the invocation and re-run."
        return 0
    fi
    return 1
}
