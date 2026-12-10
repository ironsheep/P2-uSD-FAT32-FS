#!/usr/bin/env bash
# check_stack_budget.sh -- fail the build when a cog's Spin2 stack cannot hold its worst-case call
# chain with the project's headroom. The stack counterpart of check_debug_cap.sh.
#
# WHY THIS EXISTS. A cog's stack is a fixed hub-RAM array. Nothing in the P2 stops a cog from running
# off the end of it, and an overrun corrupts whatever the linker placed next; the symptom is a
# failure somewhere else, later. Hardware watermarks say how deep a run went, not how deep the code
# can go -- every error path that a run did not take is unmeasured. This gate computes the worst
# case from the source, for each build, without a board.
#
# Usage:
#   ./check_stack_budget.sh                         # the nine tier-0/mount-silo builds, then calibration
#   ./check_stack_budget.sh <file.spin2> [-D SYM]... # one program, optionally with -D symbols
#   ./check_stack_budget.sh --suites                # every regression suite, found by name
#   ./check_stack_budget.sh --self-test             # the fixtures must fail correctly, the model must calibrate
#   Options: --top N (paths per stack, default 5), --no-debug (model a build without -d), and
#   --map <file.map> to verify the parse against a compile made by `compile_one.sh --map`: the
#   method names, and, reading the .bin beside the map, every method's P/R/L. That check is what
#   makes a frame figure a fact rather than a guess, but it is opt-in because it needs a fresh
#   compile: a map and binary older than the source compare against the wrong tree.
#
# Paths are repo-relative. The script runs from the repo root. Python is python3 -I, standard library only.
#
# Exit 0  every stack has its headroom, every recursion is bounded, calibration holds.
# Exit 1  a stack is over its budget, a stack cannot be sized, a recursion is unbounded, calibration
#         failed, or (with --map) the parser disagrees with the compiler about what compiled.
# Exit 2  the tool could not analyse the program, or the parser could not model part of it and
#         warned (a path, a parse it could not recover from); treat any depth it printed as a
#         lower bound.
#
# THE THRESHOLD (DOCs/Plans/PUNCH-LIST.md, heading "Shipping worker `STACK_SIZE` was 192, below its
# own headroom rule"; the same rule at src/micro_sd_fat32_fs.spin2:829-831):
#     "The driver's CON block sizes the shipping stack as *max measured watermark + 32, rounded up
#      to 16*"
#   The rule as applied here, to every stack: required = ROUND_UP_16(predicted_peak + 32); PASS iff
#   declared budget >= required. One exception: a root whose method makes no call of any kind has
#   no unknown depth for the headroom to cover, so it passes when its peak fits its budget, and the
#   verdict says so. Builtins (WAITATN and the like) are bytecodes of the method itself, not calls.
#
# THE MODEL. Each term is read from DOCs/REF-NO-COMMIT/pnut-v55/Spin2_interpreter.spin2 (v55) unless
# stated otherwise. Longs throughout.
#   Frame(m) = 7 + P + R + L.
#     The 7 is 6 longs of anchor (drop anchor :665-693, `setq #6-1 / wrlong v,ptra++` :685-686) plus
#     the return slot (dcall in x at :688, pushed by callsubh's `pusha x` :1568 at the latest, then
#     holding the bytecode return address, :1583). Params are pushed by the caller, results zeroed
#     (:1589-1592), locals zeroed by callgo (:713-717).
#     L is the compiler's own rfvar locals count (read at callgo :714): the method's locals packed
#     end to end, with no alignment between them, and the total rounded up to whole longs, so
#     BYTE x[5], LONG y, BYTE z[3] is 12 bytes and 3 longs, and a lone BYTE x[n] is ceil(n/4).
#     Verified by --map against the binary for every method of the roster builds, and for
#     mixed-element shapes against a compiled probe; a per-array ceil(bytes/4) rule overstates L
#     when small arrays of different element sizes sit together.
#   Root of a COGSPIN cog = 6 + P + R + L. launch_method writes 6 longs at stackaddr and sets
#     dbase = stackaddr + 6*4 (:2052-2063); there is no return slot because the "return" is task_return.
#   A method containing inline ORG..END has an extent of at least 7 + 16 = 23, because inline copies
#     16 longs from dbase into cog registers and back (:2087-2088, :2126-2127) whatever the frame's size.
#   Expression stack at a call site, computed by a stack simulation over the parsed expression:
#     x is the cached top of stack, not hub memory (`pusha x` writes it down only when something new
#     is pushed; :850-851). So a pending operand costs a hub long only when another is pushed over
#     it, which is why the formula subtracts one:
#         E_site = 6 * (enclosing calls whose arguments are being evaluated)
#                + max(pending operand longs - 1, 0)
#     The 6 is that enclosing call's anchor (hub longs). dcall joins the pending operands: drophot
#     leaves it in x (:688), and the first argument pushes it down. Each nesting level writes its top
#     operand into the next anchor's v slot, so the "-1" applies at every nesting level; the
#     simulation does this exactly, the single-level formula above is the same arithmetic in the
#     common case. A bare method call and a repeat count do not cost a hub long.
#   REPEAT var FROM a TO b holds 3 longs in hub (address, terminal, delta) plus the current value in x:
#     repvari/repvarl document "x current; ptra[-1] delta; ptra[-2] terminal; ptra[-3] address"
#     (:336-381). Modelled as 4 items, so a call in the body sees E = 3.
#   REPEAT n holds the count in x: bc_tjz / bc_djnz test and pop it (:829-845). 1 item, E = 0 alone.
#   CASE is modelled as 2 items (hub 1 + x). casev's comments (:1187-1212) document the value
#     compare; the body-time shape is CALIBRATED against the 134 and 144 chains below, not read from
#     the compiler. Stated here so a reader does not take it for a verified term.
#   DEBUG(...) costs about one long per pushed value; each is simulated as one push. DEBUG[CH_x]
#     lines are compiled out unless their channel is set in the object's DEBUG_MASK
#     (src/micro_sd_fat32_fs.spin2:337-393; no -D SD_DBG_* is passed by the tools).
#   W(m) = Frame(m) + max(own temporaries, max over call sites (E_site + W(callee))).
#
# RECURSION. Every cycle in the call graph is detected (Tarjan over resolved edges). An unbounded
# cycle is a FAIL. A cycle may pass only if named, with its bound, in the ALLOWED_CYCLES table in the
# .py; the table is empty. The driver's volume-in-use mark does not recurse: storeSector() calls
# markVolumeDirty(), which reaches the FATs through writeVolumeFlags() and writeSector(), and
# neither of those calls storeSector().
#
# THE INPUTS. Each object is preprocessed honouring #ifdef/#ifndef/#elseifdef/#elseifndef/#else/
# #endif/#define/#undef and #pragma exportdef. Symbols: -D args, the predefined set (__propeller__,
# __P2__, __propeller2__, __PNUT_TS__, __DEBUG__ when -d is in force), each file's own #defines
# (file-local), and earlier #pragma exportdef (visible to later files, NOT to the declaring file:
# src/micro_sd_fat32_fs.spin2:192). A duplicated signature inside an #ifdef resolves with the rest
# of the file. Method signatures come from PUB/PRI lines; call sites from the bodies: name(),
# obj.name(), obj[i].name(). A call through a variable is a method pointer and is listed UNRESOLVED.
# Stack roots are found by reading every COGSPIN in the compiled tree, each with its declared stack.
# A stack handed out by the framework's utils.workerStack(@array, idx, nLongs) is sized nLongs, one
# worker's slice, not the array; a stack argument that calls a method of the launching object is read
# through that method's body.
# The roster below is the nine tier-0 and mount-silo builds, the file-write silo and the directory
# silo, listed by hand in the .py: RUN_SUITES-order lifecycle, raw_sector, multiblock,
# crc_validation, register, speed, mount, test_hooks, format, then file_write and directory.
#
# CALIBRATION is the self-test: the mount suite measured the worker at 134 (test #51, CMD_MOUNT:
# do_mount > initCard > identifyCard > fetchCSD > fetchDataRegister > fetchDataRegisterOnce >
# sp_transfer > sp_transfer_32, a shape the code no longer has: init now reaches identifyCard() through
# initCardIdentify(), and the transfer is direct); the two tested suite cogs measured 134 (mount) and 114 (format).
# The worker path must be reproduced within +-2; for the suites the static worst case must be at
# or above the measured depth. Nothing is trusted before that.
#
# A second worker point, the raw write on a mounted volume (storeSector > markVolumeDirty >
# writeVolumeFlags > writeSector > writeSectorOnce > cmd > cmdWithCRC > sp_transfer_8), is computed and
# printed but held to no band: the board measured 144 for this path when the mark sat inside
# writeSector(), a shape the code no longer has, and no board figure exists for the present shape.
# The chain must still resolve. Its row says AWAITING RE-MEASUREMENT until a figure replaces it.
#
# WHAT THIS PROVES: for each build, an upper bound on the depth of each listed stack, given that the
# model above holds and that every call edge was seen.
#
# WHAT THIS DOES NOT PROVE, and where it can be wrong:
#   - A method pointer's callee (UNRESOLVED list). Those calls add only the call's own frame cost.
#   - Whether a path is actually reachable at runtime. The result is a worst case, not an expected case.
#   - The compiler's real code generation for the terms above: everything except the 134/144 chains
#     is read from the interpreter, not measured here. The operator-short-circuit form of AND/OR
#     is modelled as an ordinary binary operator, so it can overstate by one long.
#   - An object array's size, inline PASM's own stack use, or anything run on a cog outside the
#     roots listed (cog 0's entry method has no declared budget and is only reported through).
#   - That the hardware's watermark and this figure mean the same thing: a watermark is what one
#     run touched; this is what the code can touch. The two only approximately agree.

set -u
cd "$(dirname "$0")/.." || exit 2
exec python3 -I "tools/check_stack_budget.py" "$@"
