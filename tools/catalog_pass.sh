#!/bin/bash
#
# catalog_pass.sh -- one card's seating of the v1.8.0 catalog pass (DOCs/Plans/V1.8.0-CATALOG-PASS-PLAN.md)
#
# Usage (from tools/, or by path; it finds its own tree):
#   ./catalog_pass.sh [options] <PSN>        run steps 1-7 on the card in the Edge module socket
#   ./catalog_pass.sh --dry-run [options] <PSN>   print the plan for that card; run nothing
#   ./catalog_pass.sh --census-only [options] <PSN>   step 1's identity confirmation, then the census only; no writes
#   ./catalog_pass.sh --list-binaries        print the tools-relative path of every binary the visit builds (once each: the
#                                            benchmark's two builds are one source file)
#   ./catalog_pass.sh --write-md5-table [FILE]   (container) build every binary and write the expected-md5 table
#   ./catalog_pass.sh --manifest FILE --manifest-md5 HEX [options] <PSN>   steps 1-7 from sealed binaries, none compiled
#   ./catalog_pass.sh --seal DIR <PSN>       (container) seal the visit's fifteen binaries, the formatter for <PSN>
#   ./catalog_pass.sh --identity --position N [options]   the identity pass: the census of the card seated as holder
#                                            position N (1-35), matched to its catalog entry; nothing written to it
#   ./catalog_pass.sh --identity-summary     regenerate the identity pass's SUMMARY.md; touches no hardware
#   ./catalog_pass.sh --seal DIR --identity  (container) seal the identity pass's one binary, the census
#
#   <PSN> is the card's product serial number, with or without '$', '_' or 0x: $0000_0F14, 00000F14, f14.
#
# Options
#   --dry-run            plan only
#   --census-only        run step 1 (the cold identify and its identity confirmation, with every refusal a full run
#                        makes) and step 4 (the census), and nothing else: no format, no suite, no writing step,
#                        and no reformat after a census timeout (the read-only identify still runs, to say whether the
#                        card answers). Nothing is written to the card. The other steps are recorded as skipped in
#                        steps.tsv. It ends 0, 10, 11 or 12 as EXIT CODES says (12: a conditional card without
#                        --confirm-conditional gets step 1 only, and no census), 20 for a refusal (before step 1, at
#                        step 1, or a never-format marker file that changed before an identify after a census hang that
#                        answers: a whole answer, or one whose only fault is a failed read), or 30. With --dry-run,
#                        prints that plan
#   --allow-unlisted     run a PSN that catalog_expect.json does not hold (refused by default: the standing
#                        format grant covers the catalog's cards, not an unknown one)
#   --confirm-conditional  run the whole pass on a card catalog_expect.json flags conditional (its conditional_source
#                        says why the card is held back); without it that card gets step 1 only and the visit ends 12
#   --allow-dirty        build from a tree whose source scope or judging code has uncommitted changes (recorded as a
#                        CANARY)
#   --md5-table FILE     the expected-md5 table (default tools/catalog_md5_expected.md)
#   --manifest FILE      the visit's binaries are the seal's (tools/lib_seal.sh; seal them in the container with
#                        --seal, or ./seal_build.sh, which seals a sheet's catalog_pass.sh lines): see BUILD PINNING
#   --seal DIR           (container) build the visit's fifteen programs through run_test.sh --build-only, uncached, the
#                        formatter's bench build for <PSN>, into the seal DIR (a build it holds is not built again); exit 0
#                        every build sealed, 1 a build failed, 20 a tree that cannot be sealed (uncommitted source or
#                        tools/, a seal opened at another commit). Touches no hardware
#   --seal-check         (container) what --seal refuses before it opens a seal, and nothing else: the arguments
#                        (<PSN>, or --identity) and the compiler, which must be the catalog's pin (BUILD PINNING). It
#                        builds nothing and makes no directory; exit 0 a --seal of these arguments can start, 20 the
#                        compiler is not the pin, 64 the arguments are not a seal's
#   --identity           the identity pass (below); needs --position, takes no PSN. With --seal DIR it seals the census only
#   --position N         the holder position of the card seated now, 1 to 35 (--identity only)
#   --identity-summary   write tools/logs/catalog/_identity/SUMMARY.md again from every position's transcript, and exit
#   -p, --plug DEV       the PropPlug every run downloads through ('pnut-term-ts -n' lists them), exported as P2_PLUG
#                        for run_test.sh; with neither, pnut-term-ts selects the device (right only with one P2)
#
# THE IDENTITY PASS (plan section 0, "The identity pass, in Stephen's holder order"). Stephen seats the runnable cards
# one at a time in the order they sit in his holders (10, 10, 10, then 5: positions 1 to 35; catalog_generate.py
# identity-position owns that layout), and each seating is one call:
#     ./catalog_pass.sh --identity --position N --manifest FILE --manifest-md5 HEX     (or unsealed, against the md5 table)
# It pins what a full visit pins before step 1 (pnut-ts or the seal, the source SHA, the judging code, the census's md5),
# runs the census once (step 4's build: -D CENSUS_ONESHOT -D SD_DBG_HSPEED, read-only: initCardOnly(), never mount(), no
# format, no write; the census header says so), and hands the transcript to catalog_generate.py identity-record, which
# reads the CID and names the catalog entry: matched only when catalog_expect.json holds the CID's PSN with that whole CID
# on record (or, for an entry that records no CID, its MID, PNM, PRV and MDT). No PSN is given, because the pass is how
# the card's PSN becomes known: the card names itself, and is never placed on a guess. Nothing is formatted, so no
# never-format refusal is needed: $0000_0E2F is read as any card is and recorded NEVER FORMAT. The folder is
# tools/logs/catalog/_identity/pos-NN/ (census.log, census.console, record.txt, build.txt, md5.tsv, run.log, pinned/); a
# position seated again moves the earlier folder to _identity/_superseded/, and a refused or stopped seating goes to
# _identity/_refused/. Every seating ends by writing _identity/SUMMARY.md again: position | holder.slot | PSN | catalog
# entry | high-speed indicator | identity, each row derived from that position's transcript. The last line printed is
# "IDENTITY: position N ...", the line the bench reads back to Stephen.
#   Exit: 0 matched, the census clean; 10 no identity (the card did not initialize, or no sound CID was read): power-cycle
#   and seat it again at the same position; 11 matched, but the census did not end clean (the record says why): seat it
#   again when convenient; 13 a sound CID the catalog does not hold (unmatched), holds with another identity (mismatch),
#   or another position already read (duplicate): for the desk, the pass goes on; 20 refused before the census ran; 30
#   an infrastructure fault (run_test.sh exit 1, 2, 6, 64 or one lib_verdict.sh does not define, a checker that failed);
#   64 a usage error.
#
# THE STEPS (plan section 4) and what each reads from the card
# EXECUTION ORDER (the ids are names and field keys, not the order): 1, 2, 3b, 3d, 3e, 3f, 3g, 3h, 4, 5 (reformat),
# 5b, 6b, then the suites whose hooks really disturb the card on the wire: 3c (multiblock: streamer stall), 3a
# (crc_validation: forced write CRC), 6 (error_injection: short clock, streamer stall), and 7 last. A card those lose
# costs only them and the closing identify; every reading step and ordinary writing step is already recorded.
# steps.tsv lists the rows in execution order (a skipped step too). Every step keeps its pre-<id> write gate. Each of
# 3c, 3a and 6 starts on the volume the steps before it left: step 5's reformat and 5b's restore leave one, a red or hung
# step is reformatted before the next writing step, and 6b (which destroys the volume) is reformatted before 3c.
#   1   cold identify           read-only. The runner aborts here, before anything writes, unless the transcript is a
#                                complete identify (IDENTIFY-RESULT answers=1, run_test.sh exit 0, 'instrument ok', a STOP
#                                line with status 0 and crc_on_after_stop=0, mid_match=1, every read status on the
#                                ID-READ line 0 with vbr=skipped allowed, and no CID-READ line), the CID's bytes 9-12 (not
#                                only the printed PSN) are the PSN it was given, and the card gate (card_gate.py) permits
#                                the CID: it is on no never-format row, near miss or floor. A failed read (READ-FAILED)
#                                ends it 10 as no answer does, every other fault 20 (EXIT CODES)
#   2   format                   SD_format_card's bench build (-D FORMAT_EXPECT_CID and the visit's PSN as eight
#                                -D FORMAT_PSN_<pos>_<hex digit>): it prints the card's REG-CID, and refuses before its
#                                first write with "FORMAT-REFUSED reason=<word>": unread when the CID is unread or a
#                                stuck line; the card table's own word (isp_rt_cards refusalToken(): never-format-row,
#                                never-format-psn, near-miss, bad-crc, degenerate, bad-table) when its write gate
#                                refuses the CID; wrong-card when the CID carries another serial number. A card it lets
#                                through it names by "FORMAT-PERMITTED expect=$XXXX_XXXX"
#   3a-e crc_validation register multiblock raw_sector mount     (writing)
#   3f  lifecycle                SD_RT_lifecycle_tests, a suite (writing step; the roster's timeout)
#   3g  speed                    SD_RT_speed_tests, a suite (writing step; the roster's timeout)
#   3h  benchmark                src/UTILS/SD_performance_benchmark.spin2 at default speed, a bare build (320 MHz; the
#                                program run_shipped_programs.sh runs; timeout 300 s, CATALOG_BENCH_TIMEOUT); writing:
#                                one 64-sector raw region in the lowest free run of clusters in both FATs, which it saves and
#                                restores, and PERFTEST.BIN, which it deletes. It puts back what it wrote, so a green run
#                                is not followed by a reformat; one that prints an ERROR: line (a region it could not
#                                restore) is. It prints its CLOCK line first, as the suites do, so a run that hangs
#                                before it names the card is still its own transcript and takes the hang path (4.1).
#                                Judged by this runner (benchmark_judge): CATALOG-ROW lines, every one
#                                arm=std with an spi_hz of at most 25 MHz, no ERROR: or TIER SKIPPED: line, a raw_write
#                                and a file_write row, no withheld rows, the card it names the card of the visit; the
#                                figures of a run that does not pass are withheld in fields.tsv
#   4   census                   read-only; built with -D CENSUS_ONESHOT (without it the census never ends) and
#                                -D SD_DBG_HSPEED (without it the driver's high-speed stage lines are absent and a
#                                failed negotiation cannot be classed)
#   5   high-speed load arm      writing; only when step 4 switched and verified; ALWAYS followed by a reformat
#   5b  benchmark-hs             the benchmark again, built -D HIGH_SPEED (its own high-speed arm: it calls
#                                attemptHighSpeed() before every measurement and stamps every CATALOG-ROW with arm=hs_ok,
#                                hs_declined or hs_failed); only when step 4 switched and verified, with step 5's
#                                conditions (a bare build plus -D HIGH_SPEED: 320 MHz, the high-speed verdict's clock);
#                                every row must be arm=hs_ok with an spi_hz above 25 MHz; reformatted after only as 3h is
#   6b  capacity check           counterfeits only; writing; ALWAYS followed by a reformat (before 3c, the next writing step)
#   6   error_injection          writing; runs after 3c and 3a, last of the writing steps
#   7   closing identify         read-only
#
# THE WRITE GATE. Before EVERY step that writes -- each format attempt (a retry included), each suite (3a-3g, 6), each
# benchmark (3h, 5b), the load arm, the capacity check and every reformat -- a read-only identify (step id pre-<step>) runs and must meet step
# 1's whole standard: run_test.sh exit 0, IDENTIFY-RESULT answers=1, 'instrument ok', STOP status 0 with
# crc_on_after_stop=0, mid_match=1, every read status on the ID-READ line 0 (cid, scr, csd, sdstatus, sector0, vbr;
# vbr=skipped allowed) and no CID-READ line, and CID bytes 9-12 that are the visit's PSN (card_gate.py --step1
# --expect-psn), a printed PSN equal to the visit's (the runner's own check, and card_gate.py --same-as for every serial
# number printed), and a CID equal to step 1's (card_gate.py --same-as --require-cid), and the never-format marker files
# must hash as build.txt recorded them. Two identifies are themselves that gate, so no second one runs: step 1 is the gate
# of the first format, and the identify after a hang (R<n>) that is a whole answer is the gate of the reformat that
# follows it.
#   An identify that is not an answer (any run_test.sh exit but 0, or answers=0) blocks every later write: the card is
#   recorded as not answering (exit 10). One that answers but one of whose reads failed (READ-FAILED, the card gate's exit
#   3) is the card's side failing, never an identity refusal: at a write gate the write is not run, the card's remaining
#   steps are skipped and recorded and the next swap is its power cycle (plan section 4.1, exit 3's row, and section 8:
#   exit 10); at R<n> it clears no write: the reformat the hang calls for gets a write gate of its own, and where no
#   reformat follows (--census-only, or writes already blocked) it ends as at a write gate (exit 10). A CID the gate
#   refuses, or one that is not step 1's, stops the visit (exit 30).
#   A marker file that changed (MARKER-FILE-CHANGED) ends the visit with 20 before the write. That check is made at every
#   identify that is a gate, and at the identify after a hang whether a write follows it or not, when that identify is
#   a whole answer from the card of step 1 or a READ-FAILED one: in a --census-only visit, or one whose writes are
#   already blocked, a marker file changed before such an R<n> also ends the visit 20 (its folder goes to _refused/).
#   Between a gate and the write it clears runs only that step's own run_test.sh call, which builds the program (under
#   --manifest: reads its sealed row and copies the sealed binary, nothing compiled), checks its md5 and downloads it.
#   The marker files are hashed once more straight before that call, so a marker added after the gate also refuses the
#   card (20) before that write. The one window left is inside that call: run_test.sh's own compile (or seal check) and
#   md5 check, before its download.
#   An identify takes about 5 s (plan section 4), so a green seating of a card that switches to high speed carries
#   one before each of 3a-3h, 5, 5b and 6 (eleven, about 55 s), and one for the reformat after 5; a card that
#   does not switch has no 5 or 5b, and a counterfeit adds 6b. Each red or hung step adds one more (its reformat), and a
#   format retry one.
#
# POLICY (plan section 4.1; the exit codes are lib_verdict.sh's and are never redefined here)
#   run_test.sh exit 0   goes on
#   4, 5                 a CANARY; a writing step is followed by a reformat before the next writing step; goes on
#   3                    a CANARY; an identify runs (its fresh card init is the software recovery). If it is a whole answer
#                        that passes the write gate, the hang is recorded, the card is reformatted and the pass goes
#                        on; if it answers but a read failed (READ-FAILED), the reformat waits on a write gate of its
#                        own, and where no reformat follows the card's remaining steps are skipped and recorded (10).
#                        If it is not an answer, the card's remaining steps are skipped and recorded
#   6                    the seal refused the binary before the download (run_test.sh's REFUSED line is in the
#                        BINARY-REFUSED CANARY, its log kept as <id>-<name>.refused.log): nothing reached the card, and
#                        it is never retried. An infrastructure fault: the visit STOPS
#   1, 2, 64             an infrastructure fault: the visit STOPS (64 is run_test.sh's usage error). Exit 2 is the
#                        binary not reaching the P2, --expect-md5 refusing a binary before the download, OR a program
#                        that started and did not reach END_SESSION (run_test.sh's partial-run), which may have
#                        written: the step's outcome is unknown, and run_test.sh's EXIT 2 CAUSE line is in the CANARY.
#                        One exit 2 is retried, the same call, up to CATALOG_BOARD_RETRIES (3) more times with a
#                        CATALOG_BOARD_PAUSE (10 s) pause: the one whose own log is a download that never completed
#                        (lib_verdict.sh's download-incomplete) and whose cleaned text says "No Propeller v2 device
#                        found", the board not yet up after a swap. Nothing reached the card, so nothing is owed. Every
#                        attempt is in the step's console; one step row is made
#   any other exit       (137, 143, 126 ...) the same: the visit STOPS, the step's outcome is unknown. This holds for
#                        every identify too: an exit lib_verdict.sh does not define is never read as "no answer"
#   An instrument that prints 'instrument BROKEN' (or no 'instrument ok') is a CANARY and the pass goes on, except
#   step 1 and every write gate, whose identify must be whole before anything is written (see THE WRITE GATE).
#   A format step's exit 5 with FORMAT SUCCESSFUL in its transcript is the vehicle, not a canary.
#   A format whose failure lay on the card's side (no FORMAT SUCCESSFUL, no FORMAT-REFUSED line: the formatter could not
#   initialize the card, or failed after it named it) is a CANARY and is retried once behind its own write gate; a second
#   failure blocks every later write (exit 11). Of a failed format, run_test.sh exit 1, 2, 64 or an undefined code stops
#   the visit by its exit (an exit 2 whose download found no P2 only after the board-not-up retry in run_step); a transcript that names another card or prints a damaged CID, one the transcript checks
#   refuse, and a checker that cannot read its facts stop it as below (exit 30).
#   Every format transcript that shows the formatter read the card (a REG-CID or CID-READ line, or FORMAT SUCCESSFUL)
#   and is not a refusal must carry the bench build's "FORMAT-PERMITTED expect=$XXXX_XXXX" line with the visit's PSN:
#   only a build with the second write guard compiled in prints it. A transcript without it, or with another serial
#   number, is a CANARY (FORMAT-UNGUARDED) and blocks every later write (exit 11). A formatter that could not
#   initialize the card stops before that guard, and is retried as above.
#   A format transcript with a FORMAT-REFUSED line wrote nothing. The refusal's REG-CID, when it printed one (a stuck
#   line reads a CID whose bytes are all equal), is compared with step 1's (card_gate.py --same-as) and the comparison is
#   recorded with the refusal: it is the formatter's own answer, never read as a harness fault. reason=bad-crc or
#   reason=degenerate of a CID that differs from step 1's is a misread: a CANARY, retried once behind its own write gate
#   as a format whose failure lay on the card's side is, and a second failure blocks every later write (exit 11). Any of
#   those words, or never-format-row, never-format-psn, near-miss or bad-table, for step 1's own CID, which the card
#   gate permitted, is the host gate and the formatter's card table disagreeing: a GATE-DISAGREEMENT CANARY, and the
#   visit ends (exit 20). For a CID that cannot be compared, bad-crc and degenerate are not shown to be a misread, and
#   end the visit like every refusal but reason=unread, as below. Any other refusal is never retried: reason=unread blocks every later write (exit 11); never-format-row,
#   never-format-psn, near-miss, bad-table, wrong-card or any other word ends the visit (exit 20).
#   A transcript that says it did its job (an identify with answers=1, a census that exited 0, a format that reports
#   FORMAT SUCCESSFUL) must name the card by its REG-CID, and the CID must be step 1's; a format or census that hung
#   (exit 3), or a format that failed, need not, and the next write gate names the card. Any transcript that names another
#   card (another CID, or a printed serial number that is not step 1's) stops the visit. The suites, the load arm and the
#   capacity check print no CID: the write gate before each names the card, and the next gate finds a swap before the
#   next write.
#   A checker (catalog_generate.py facts) that fails on an identify, a format or the census stops the visit: what is
#   done next is decided from those facts. On a suite it is a CANARY.
#
# SCOPE RULES per card (plan section 3; flags come from tools/catalog_expect.json, with their sources)
#   no CMD6     (SD_SPEC 0, SD 1.0x: the driver does not ask) step 5 is skipped, class "not asked". Every card with
#               SD_SPEC >= 1 is asked, and its load arm runs when the census's facts say it switched and verified
#               (hs_verified=1), whether or not the census then ended clean. Step 5 is skipped by scope only when the
#               census ended clean (exit 0, 'instrument ok', answers=1) and did not switch; a census that did not end
#               clean and does not show a verified switch skips step 5 by failure. Only a census that ended clean can
#               make the card SD_SPEC 0 (no CMD6): an SD_SPEC another census prints is recorded, never acted on
#   dummy-CRC   (the table's flag and the cold identify's warnings bit $04 together: catalog_generate.py check-step decides it
#               from the cold transcript) steps 3 and 6 run. The named data-CRC tests of 3b (register) and 3e (mount)
#               that fail are written to PREMISE-INVALID; every other failure, in every suite, 3a included (it classifies
#               the card's data-CRC kind itself), is a CANARY
#   counterfeit adds step 6b
#   conditional step 1 only, unless --confirm-conditional (plan section 3: the MAX Endurance, whose seating opens with
#               Stephen's power cycle, plan section 8; step 1 alone shows whether that brought it back, and the whole
#               pass is run with --confirm-conditional once it has)
#
# EXIT CODES of this script
#   0   the seating ran to its end, every step ran or was skipped by scope (CANARY lines may exist); a --census-only
#       visit whose census ended clean (exit 0, 'instrument ok', answers=1)
#   10  the card stopped answering: its remaining steps were skipped and recorded (the next swap is its power cycle).
#       Also: no answer at step 1, an identify before a write that is not an answer, a closing identify (step 7) that
#       does not answer, and a --census-only census hang after which the card does not answer. And a card that answers
#       but misbehaves: a read that failed (READ-FAILED: a read status on the ID-READ line that is not 0, vbr=skipped
#       allowed; a failed CID read prints answers=0 and is no answer) at step 1, at any write gate, or at an identify
#       after a hang that no reformat follows (--census-only, or writes already blocked), which plan sections 4.1 and 8
#       end this way
#   11  NOT PUT THROUGH EVERY STEP: some step was skipped by failure, not by scope (the formatter failed twice, a
#       bad-crc or degenerate refusal of a CID that is not step 1's counting as a failure, refused the card unread or
#       printed no FORMAT-PERMITTED line for the visit's PSN, a reformat could not be done, step 5 skipped because the
#       census did not end clean);
#       the skips are in steps.tsv and the CANARY file, and the final line says whether the writes were blocked. Also: a
#       --census-only visit whose census did not end clean (exit 3 with a card whose identify after it is whole, 4, 5, no
#       'instrument ok', or no answers=1)
#   12  PARTIAL BY SCOPE: a conditional card without --confirm-conditional got step 1 only. It is not a seating
#   13  the identity pass only: a card for the desk (THE IDENTITY PASS gives that mode's codes; 0, 10, 11, 20, 30 and 64
#       mean there what it says)
#   20  refused before anything wrote: bad PSN, never-format PSN, a never-format marker file missing, card not in scope,
#       PSN mismatch, build pin failed, judging code or table dirty, the card gate refusing the CID, or a step-1
#       transcript that is not a whole identify for any cause but a failed read (that is 10). Also: a never-format marker
#       file that changed during the visit (MARKER-FILE-CHANGED), found at step 1, at any later write gate or straight
#       before a writing step's run_test.sh call, each before that write, or at an identify after a hang that is a whole
#       answer from the card of step 1 or a READ-FAILED one, whether a write follows it or not (so a --census-only
#       visit, or one whose writes are blocked, can end 20 there too); the formatter's own refusal (never-format-row,
#       never-format-psn, near-miss, bad-table, wrong-card, a word this script does not know, or bad-crc or degenerate
#       of a CID that cannot be compared with step 1's); and a GATE-DISAGREEMENT, the formatter refusing by a card-table
#       word (bad-crc, degenerate, never-format-row, never-format-psn, near-miss or bad-table) the CID of step 1 that
#       the card gate permitted. After each, nothing more is written.
#       A refusal made before step 1 whose folder cannot be moved to _refused/ leaves it at _work-...: its records say
#       20, and the visit exits 20
#   30  infrastructure fault (run_test.sh exit 1, 2, 6, 64 or any code lib_verdict.sh does not define, a binary's md5
#       moved, a judging file or the manifest that changed during the visit, a checker that failed where its facts decide the next
#       step, a transcript that is another step's, one with no CLOCK line, one that names another card, one that must
#       name the card and does not, or a write gate's or R<n>'s identify that the card gate refuses or cannot judge;
#       a failed read there is not this, it is READ-FAILED, the card's side): the visit stops. Also: a visit
#       from step 1 on whose folder could not be moved to where its end belongs (it is left at _work-..., and its
#       records say 30). A refusal before step 1 (the pin copies, the builds, the md5 check) whose folder cannot be
#       moved is not this: it exits 20, as above
#   64  usage error (a malformed PSN, an unknown option, a second PSN, an option without its value, the script outside
#       tools/)
#
# BUILD PINNING. Every binary is built by run_test.sh itself (--build-only), the one build that is downloaded, and
# its md5 is compared with the table before step 1. Every step then passes --expect-md5 to run_test.sh, which compares
# its own fresh build with the expected md5 BEFORE it downloads anything. The md5 each step expects is read once, at the
# start. The table is written with the same --build-only builds (--write-md5-table), so the hash and the download are one
# build. compile_one.sh is not used (it needs bash 4). The table's header carries the FULL source SHA (git %H); the
# runner compares full SHAs.
#   THE FORMATTER is not in the table: its bench build carries the card's serial number (format_card_defs), so its
#   bytes differ per card (plan section 6.3). Its expected md5 is the visit's own pre-flight build of it, made from the
#   same source (its SHA the table's, and without --allow-dirty its scope clean) with the same defines, and every format
#   step passes that md5. The thirteen table binaries matching the container's table show this toolchain builds the same
#   bytes. Under --allow-dirty an edit that only the formatter compiles is not caught by that comparison: nothing from the
#   container is compared with it, and the DIRTY-SOURCE canary is its record.
#   WITH --manifest NOTHING IS COMPILED. The pre-flight builds are replaced by the seal's rows: each program's row (its
#   source and -D set; the formatter's is the one for this visit's PSN) gives its binary and md5, the binary on disk must
#   be that md5, and a program with no row refuses the visit (20) before step 1. The seal's manifest is the one owner of
#   those md5s: each step's expected md5 is its row's (the formatter's, this PSN's row), and the md5 table is neither
#   read, required nor pinned (build.txt says so on its md5_table_source_sha line). The table is kept for the unsealed
#   path: a visit without --manifest compares its own builds with it, and --write-md5-table writes it. --manifest needs
#   --manifest-md5 <hex>, the md5 the sheet gives the manifest. The seal must pass lib_seal.sh's bench check
#   (seal_bench_check: the manifest that md5, a seal header with dirty=0 and gate=single-driver, made at the tree's
#   seal-scope commit with that scope clean), and its compiler, not the bench's (which is not used), must be v1.55.13.
#   Every step is run_test.sh --download-only of its sealed binary with that md5 as --expect-md5 and the manifest's as
#   --manifest-md5; the manifest is pinned with the judging files, so one that changes during the visit stops it (30)
#   before the next step. build.txt records the manifest (path, md5, head). A --dry-run with --manifest prints those
#   download commands and whether the seal passes the bench check. --seal refuses a compiler that is not v1.55.13 (the
#   bench would refuse its seal), and is not combined with --dry-run. Without --manifest the visit builds as above.
# THE JUDGING CODE IS PINNED TOO: catalog_pass.sh, card_gate.py, catalog_generate.py, catalog_labels.py, the expectation table, the card
# table (src/regression-tests/isp_rt_cards.spin2), lib_verdict.sh, lib_scope.sh, lib_baton.sh, lib_seal.sh, run_test.sh,
# run_regression.sh (the roster's timeouts), sheet_md5_table.sh and the md5 table (not under --manifest) are each recorded in build.txt with their
# git hash-object and their state (clean, modified, untracked, outside-repo). Any that is not clean refuses the visit
# without --allow-dirty (recorded as a CANARY), and a table whose header says dirty=1, or says nothing of it, is refused.
# .claude/baton-flip.conf, which declares the source scope and is not tracked, is recorded by its hash. The active
# CATALOG_EXPECT and CATALOG_CARDS_DIR paths are recorded, and either one set is a CANARY.
# THE NEVER-FORMAT MARKER FILES (CARD-STATE.md and CARD-STATE-NOTES.md in the card-state directory) are read live, as
# the safer reading, and are recorded in build.txt by their hash and state (pin-info lines). Their hashes are taken again
# at step 1's marker check, at every later gate identify and identify after a hang (whole_answer), and straight before
# every writing step's run_test.sh call (run_step): a file that changed since build.txt recorded it refuses the visit
# (MARKER-FILE-CHANGED, exit 20). So a marker added during the visit refuses the card before the next write, unless it
# is added inside that write's own run_test.sh call, between its compile and its download (THE WRITE GATE).
# THE VISIT RUNS WHAT IT PINNED. card_gate.py, catalog_generate.py, the expectation table, the card table and the md5
# table (without --manifest) are copied into the work folder's pinned/ (as a tools/ and src/ tree) and every check after the pins runs those
# copies, whose hashes must equal the pins: the md5 each step expects is read from the pinned table, so an edit to the
# tree's table during the pre-flight builds changes nothing. run_test.sh, lib_verdict.sh, lib_baton.sh and lib_seal.sh run from the tree (run_test.sh needs its
# place), so their hashes are taken again before every step and a change stops the visit before that step. This script
# is read whole before it runs (its body is one function, called on its last line), so an edit to the file cannot
# change a visit that is running.
#
# CHECKER FAILURES. Every call of catalog_generate.py is checked for its exit status and for output; a failure is
# recorded as "CANARY: ... checker failed on step N: <stderr tail>" and never silenced.
#
# DRIVER PATHS OF EACH FIELD (charter 7.5 step 6, "Catalog fields"; plan sections 4 and 8). Every driver-dependent field
# a seating records is written to fields.tsv beside its value with the names of the PUB/PRI methods of
# src/micro_sd_fat32_fs.spin2 whose behaviour it depends on, so a later driver change re-measures only the fields its
# diff reaches. THE LABELS ARE DERIVED, NEVER LISTED: tools/catalog_labels.py reads each step's program and follows the
# calls its OBJ tree makes through the driver object, the driver's own call graph and the worker's command dispatch (a
# PUB that queues a command reaches that command's arm of fs_worker, and the worker's always-run text, spiFollowClock()
# included), and the closure is the label. They are derived at --seal (labels.tsv beside the manifest) or, for a visit
# that is not sealed, at its pre-flight by the pinned copy of the tool; a sealed visit reads the seal's labels.tsv and
# refuses one that is missing or short (labels.tsv in the visit folder, one line per program). A tree the tool cannot
# label (it fails loudly: no worker, a command with no arm, an always-run text unreachable, unbalanced comments, a method declared
# twice with different bodies) refuses the seal and the visit: nothing runs on unlabelled fields. field_table() below only says which program or programs each field's step runs: a field that runs two takes the
# union. A card's own facts (CID, CSD, SCR, OCR, SD Status, capacity, counterfeit) carry no label, because they never
# move with the driver. A CANARY line is labelled by the step it names. test_catalog_labels.py holds the derivation
# to synthetic drivers and, on the real tree, to a plain grep of every program's OBJ tree.
#
# OUTPUT. A visit works in tools/logs/catalog/_work-<PSN>-<time>/ until it ends, and nothing earlier is touched until
#   then. When it ends, the folder is moved by what the visit was and how it ended:
#     <PSN>/                       a full visit whose step 1 passed, ending 0, 10 or 11 (an earlier <PSN>/ is then moved
#                                  to _superseded/, never overwritten; an empty one is removed)
#     _census-only/<PSN>-<time>/   a --census-only visit whose step 1 passed: it never supersedes a full seating
#     _step1-only/<PSN>-<time>/    a conditional card's step-1-only visit (exit 12): the same
#     _refused/<PSN>-<time>/       every other end: refused (20), an infrastructure stop (30), no answer or a
#                                  failed read (READ-FAILED) at step 1 (10)
#   A folder holds every transcript (NN-step.log) and run_test.sh console (.console), steps.tsv (step, name, status,
#   run_test.sh exit, seconds, clock, log, start, note; its last row, step "visit" with status "end", carries the
#   visit's exit code), build.txt (ending visit_exit=<code>), md5.tsv, build-<key>.txt (each binary's build output),
#   cksums.txt, fields.tsv (field, step, value, driver paths), CANARY, PREMISE-INVALID, NOTES, run.log, and pinned/ (the
#   checkers and tables the visit ran). build.txt's
#   "table flags" line is the expectation table's; its "card flags" line is what the cold identify's SD_SPEC made of
#   them, and a "card flags after the census" line follows when a census that ended clean says SD_SPEC 0 and so turns
#   no_cmd6 to 1.
#   Folders whose names start with _ are not cards.
#
# Bash 3.2 clean (macOS): no mapfile, no associative arrays, no ${var,,}, no $BASHPID.

set -u

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
if [ "$(basename "$SCRIPT_DIR")" != "tools" ]; then
    echo "catalog_pass.sh: this script must sit in the tree's tools/ directory" >&2
    exit 64
fi
TOOLS="$SCRIPT_DIR"
ROOT="$(cd "$TOOLS/.." && pwd)"

# The verdict logic (run_test.sh's exit codes live there) and the source-SHA scope, read once, here.
. "$TOOLS/lib_verdict.sh" || { echo "catalog_pass.sh: cannot source lib_verdict.sh" >&2; exit 64; }
. "$TOOLS/lib_scope.sh" || { echo "catalog_pass.sh: cannot source lib_scope.sh" >&2; exit 64; }
. "$TOOLS/lib_seal.sh" || { echo "catalog_pass.sh: cannot source lib_seal.sh" >&2; exit 64; }

# The whole body is this one function, called on the file's last line: bash has read all of it before any of it runs.
main() {

EX_DONE=0
EX_WEDGED=10
EX_BLOCKED=11
EX_PARTIAL=12
EX_DESK=13          # the identity pass: a sound CID the catalog does not hold, holds with another identity, or holds twice
EX_REFUSED=20
EX_INFRA=30

PINNED_PNUT="1.55.13"
GEN="$TOOLS/catalog_generate.py"
GATE="$TOOLS/card_gate.py"
EXPECT="${CATALOG_EXPECT:-$TOOLS/catalog_expect.json}"
EXPECT_RUN="$EXPECT"            # the copy every check reads once the visit has pinned it
CARDS_TABLE="$ROOT/src/regression-tests/isp_rt_cards.spin2"
ROSTER="$TOOLS/run_regression.sh"
CARDS_DIR="${CATALOG_CARDS_DIR:-$ROOT/DOCs/cards}"
CATALOG_LOGS="$TOOLS/logs/catalog"
MD5_TABLE="$TOOLS/catalog_md5_expected.md"

# Timeouts the roster does not hold (the census, the load arm, the capacity check). The plan gives the census as
# "measured in visit 1" (seconds in August), the load arm as about 1-2 minutes and the capacity check as about 3
# minutes, so these are generous multiples. Override with the environment.
CENSUS_TIMEOUT="${CATALOG_CENSUS_TIMEOUT:-120}"
HS_LOAD_TIMEOUT="${CATALOG_HS_LOAD_TIMEOUT:-300}"
CAPACITY_TIMEOUT="${CATALOG_CAPACITY_TIMEOUT:-600}"
# The benchmark's: the 300 s run_shipped_programs.sh gives it (its SP_TIMEOUT; test_catalog_pass.sh holds the two equal).
# Measured sessions are 26 s on a 64 GB card and 60 s on an 8 GB one (tools/logs, 2026-11-04, the program before its
# raw region and read-back changes: the new build's time is not measured).
BENCH_TIMEOUT="${CATALOG_BENCH_TIMEOUT:-300}"

DRY_RUN=0; CENSUS_ONLY=0; ALLOW_UNLISTED=0; CONFIRM_COND=0; ALLOW_DIRTY=0; MODE=run; PSN_ARG=""; MD5_OUT=""
SEAL_MANIFEST=""      # --manifest: the seal the visit downloads from
SEAL_DIR=""           # --seal: the seal the container builds the visit's binaries into
SEAL_CHECK=0          # --seal-check: --seal's refusals before a seal is opened, and nothing built
MANIFEST_MD5=""       # --manifest-md5: the md5 the sheet gives the manifest (required with --manifest)
IDENTITY=0            # --identity: the identity pass (THE IDENTITY PASS)
POSITION=""           # --position: the holder position of the card seated now

usage() {
    sed -n '3,19p' "$0" | sed 's/^# \{0,1\}//'
    exit 64
}

while [ $# -gt 0 ]; do
    case "$1" in
        --dry-run) DRY_RUN=1; shift ;;
        --census-only) CENSUS_ONLY=1; shift ;;
        --allow-unlisted) ALLOW_UNLISTED=1; shift ;;
        --confirm-conditional) CONFIRM_COND=1; shift ;;
        --allow-dirty) ALLOW_DIRTY=1; shift ;;
        --md5-table) [ $# -ge 2 ] || usage; MD5_TABLE="$2"; shift 2 ;;
        --manifest) [ $# -ge 2 ] || usage; SEAL_MANIFEST="$2"; shift 2 ;;
        --manifest-md5)
            [ $# -ge 2 ] || usage
            [[ "$2" =~ ^[0-9a-fA-F]{32}$ ]] || { echo "catalog_pass.sh: --manifest-md5 needs 32 hex digits" >&2; usage; }
            MANIFEST_MD5="$(printf '%s' "$2" | tr 'A-F' 'a-f')"; shift 2 ;;
        --seal) [ $# -ge 2 ] || usage; [ "$MODE" = run ] || usage; MODE=seal; SEAL_DIR="$2"; shift 2 ;;
        --seal-check) [ "$MODE" = run ] || usage; MODE=seal; SEAL_CHECK=1; shift ;;
        --list-binaries) [ "$MODE" = run ] || usage; MODE=list; shift ;;
        --write-md5-table) [ "$MODE" = run ] || usage; MODE=writetable; if [ $# -ge 2 ] && [ "${2#-}" = "$2" ]; then MD5_OUT="$2"; shift; fi; shift ;;
        --identity) IDENTITY=1; shift ;;
        -p|--plug)
            # The PropPlug every run downloads through: exported as P2_PLUG, which run_test.sh reads.
            case "${2:-}" in ''|-*|*[[:space:]]*) echo "catalog_pass.sh: $1 needs the PropPlug device, one word as 'pnut-term-ts -n' lists it" >&2; usage ;; esac
            export P2_PLUG="$2"; shift 2 ;;
        --position)
            [ $# -ge 2 ] || usage
            [[ "$2" =~ ^[0-9]{1,2}$ ]] || { echo "catalog_pass.sh: --position needs a holder position, 1 to 35" >&2; usage; }
            POSITION="$((10#$2))"; shift 2 ;;
        --identity-summary) [ "$MODE" = run ] || usage; MODE=idsummary; shift ;;
        -h|--help) usage ;;
        -*) echo "catalog_pass.sh: unknown option $1" >&2; usage ;;
        *) [ -z "$PSN_ARG" ] || usage; PSN_ARG="$1"; shift ;;
    esac
done

# ---------------------------------------------------------------------------------------------
# The programs of a visit, by key. Source paths are relative to the repo root.
# ---------------------------------------------------------------------------------------------
BUILD_KEYS="identify format crc_validation register multiblock raw_sector mount lifecycle speed benchmark benchmark_hs error_injection census hs_load capacity"
# The md5 table holds every binary but the formatter, whose bench build carries the card's serial number and so differs
# per card (see format_card_defs): its md5 is the visit's own pre-flight build's. The high-speed benchmark (benchmark_hs)
# is the second build of the benchmark's one source file, so it has the same binary path as the default-speed build and
# no row of its own in that table (rows are named by path): like the formatter, its md5 is the visit's own pre-flight
# build's (a sealed visit has both rows in the seal, told apart by their -D sets).
TABLE_KEYS="identify crc_validation register multiblock raw_sector mount lifecycle speed benchmark error_injection census hs_load capacity"
SUITE_KEYS=" crc_validation register multiblock raw_sector mount lifecycle speed error_injection "
BENCH_KEYS=" benchmark benchmark_hs "
WRITE_KEYS=" format${SUITE_KEYS}${BENCH_KEYS}hs_load capacity "     # the programs that write to the card

prog_src() {
    case "$1" in
        identify)  echo "src/UTILS/SD_card_identify.spin2" ;;
        format)    echo "src/UTILS/SD_format_card.spin2" ;;
        benchmark|benchmark_hs) echo "src/UTILS/SD_performance_benchmark.spin2" ;;
        census)    echo "diagnostic-tests/SD_card_census.spin2" ;;
        hs_load)   echo "diagnostic-tests/SD_hs_load_arm.spin2" ;;
        capacity)  echo "diagnostic-tests/SD_capacity_check.spin2" ;;
        *)         echo "src/regression-tests/SD_RT_$1_tests.spin2" ;;
    esac
}
# The formatter's bench build: -D FORMAT_EXPECT_CID and the visit's serial number as eight FORMAT_PSN_<pos>_<hex digit>
# symbols, pos 0-7 from the leftmost of the eight upper-case digits (CID bytes 9-12). That build reads the card's CID
# before its first write and refuses, writing nothing, when the CID is unread, when the card table's write gate
# (isp_rt_cards refusalToken()) refuses it, or when it carries another serial number (SD_format_card.spin2, THE BENCH
# BUILD). The gate refuses the never-format card and a misread of it; a failed CRC-7, a manufacturer ID of $00 or $FF
# and a near miss by model, each of which a MAY_FORMAT row equal to the CID in all 16 bytes clears (unless the CID is a
# near miss by model that also fails one of the other two); and every CID when the table cannot be trusted. Empty when
# the visit has no PSN.
format_card_defs() {
    local i=0 d out="FORMAT_EXPECT_CID"
    [ "${#PSN}" -eq 8 ] || return 0
    while [ "$i" -lt 8 ]; do
        d="$(printf '%s' "$PSN" | cut -c$((i + 1)))"
        out="$out FORMAT_PSN_${i}_$d"
        i=$((i + 1))
    done
    echo "$out"
}
prog_defs() {   # the -D symbols a program needs
    case "$1" in
        census) echo "CENSUS_ONESHOT SD_DBG_HSPEED" ;;
        format) format_card_defs ;;
        benchmark_hs) echo "HIGH_SPEED" ;;     # the benchmark's own high-speed arm (#ifdef HIGH_SPEED: attemptHighSpeed(), arm=<outcome>)
        *) echo "" ;;
    esac
}
prog_bin() {    # tools-relative path of the binary
    local src; src="$(prog_src "$1")"
    echo "../${src%.spin2}.bin"
}
# plan_cmd <key> <timeout>: the run_test.sh command a step runs: a compile of the program with its -D set, or under
# --manifest the download of its sealed row (named by the seal, when the manifest can be read).
plan_cmd() {
    local d out syms
    if [ -n "$SEAL_MANIFEST" ]; then
        syms=""
        for d in $(prog_defs "$1"); do syms="$syms${syms:+,}$d"; done
        if [ -r "$SEAL_MANIFEST" ] && seal_find "$SEAL_MANIFEST" "$(prog_src "$1")" "$syms"; then
            echo "./run_test.sh --download-only ${SEAL_BIN#"$TOOLS"/} --expect-md5 $SEAL_MD5 --manifest-md5 $MANIFEST_MD5 -t $2"
        else
            echo "./run_test.sh --download-only <no row in the seal for $(prog_src "$1")> -t $2"
        fi
        return 0
    fi
    out="./run_test.sh $(prog_src "$1") -t $2"
    for d in $(prog_defs "$1"); do out="$out -D $d"; done
    echo "$out"
}
# derive_labels <out file>: the driver methods each program depends on, derived from the sources by catalog_labels.py
# (see DRIVER PATHS OF EACH FIELD): one line per program key, <key> TAB <method,method,...>. 0 when every program was
# derived and the file is written; else 1 with LABELS_WHY naming the first program that could not be (nothing is written).
LABELS_WHY=""
LABELS_PY="$TOOLS/catalog_labels.py"     # a visit runs its pinned copy (set after the pins are copied)
derive_labels() {
    local k csv tmp="$1.tmp"
    LABELS_WHY=""
    : > "$tmp" || { LABELS_WHY="cannot write $1"; return 1; }
    for k in $BUILD_KEYS; do
        if ! csv="$(python3 -I "$LABELS_PY" --driver "$ROOT/src/micro_sd_fat32_fs.spin2" --program "$ROOT/$(prog_src "$k")" --root "$ROOT" --csv 2>&1)"; then
            LABELS_WHY="$k: $csv"
            rm -f "$tmp"
            return 1
        fi
        printf '%s\t%s\n' "$k" "$csv" >> "$tmp"
    done
    mv "$tmp" "$1"
}

if [ "$MODE" = list ]; then
    listed=" "
    for k in $BUILD_KEYS; do
        b="$(prog_bin "$k")"
        case "$listed" in *" $b "*) continue ;; esac     # the benchmark's two builds are one file
        listed="$listed$b "
        echo "$b"
    done
    exit 0
fi

# ---------------------------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------------------------
OUT=""
VISIT_KIND=refused      # what the visit is once step 1 passes: full, census-only or step1-only
VISIT_TS="$(date -u +%y%m%d-%H%M%S)"
fresh_path() {   # fresh_path <path>: the path, or path-2, path-3 ... when it exists (two visits in one second never share a folder)
    local p="$1" n=1
    while [ -e "$p" ] || [ -L "$p" ]; do n=$((n + 1)); p="$1-$n"; done
    echo "$p"
}
say() {
    echo "$*"
    if [ -n "$OUT" ] && [ -d "$OUT" ]; then echo "$*" >> "$OUT/run.log"; fi
}
now_utc() { date -u +%Y-%m-%dT%H:%M:%SZ; }
fact_of() {   # fact_of <key> <facts text>
    printf '%s\n' "$2" | sed -n "s/^$1=//p" | head -1
}
py() { python3 -I "$GEN" "$@"; }
gate_cmd() { python3 -I "$GATE" "$@"; }
count_lines() {   # count_lines <pattern> <file>: the number of matching lines, 0 when there are none or no file
    local n
    n="$(grep -c "$1" "$2" 2>/dev/null)" || true
    echo "${n:-0}"
}
strip_ansi() { tr -d '\033' | sed 's/\[[0-9;]*m//g'; }
# console_log_path <output of one run_test.sh call>: the log that call names on its last "Log file:" line, or nothing.
console_log_path() {
    grep -a 'Log file: ' "$1" 2>/dev/null | tail -1 | tr -d '\033' | sed 's/^.*Log file: //; s/\[[0-9;]*m$//'
}
# board_not_up <log>: 0 when the run_test.sh call that made this log found no P2 and began no download: lib_verdict.sh
# says the exit 2 is a download that never completed (download-incomplete), and the cleaned text of the log (the raw log
# is not reliably greppable) holds "No Propeller v2 device found". Nothing reached the card, so the same call may be made
# again. A call that made no log is not judged by an earlier call's.
board_not_up() {
    [ -n "$1" ] && [ -f "$1" ] || return 1
    [ "$(rv_exit2_cause "$1")" = download-incomplete ] || return 1
    _rv_clean "$1"
    [[ "$RV_CLEAN_TEXT" == *"No Propeller v2 device found"* ]]
}
BOARD_RETRIES="${CATALOG_BOARD_RETRIES:-3}"     # more calls of a step whose board was not up
BOARD_PAUSE="${CATALOG_BOARD_PAUSE:-10}"        # seconds between them

norm_psn() {   # '$0000_0F14', '0xf14', 'f14', '0X0000_0f14' -> 8 upper-case hex digits
    local t
    t="$(printf '%s' "$1" | tr 'a-fx' 'A-FX' | tr -d '_$ ')"
    case "$t" in 0X*) t="${t#0X}" ;; esac
    case "$t" in ''|*[!0-9A-F]*) return 1 ;; esac
    [ "${#t}" -le 8 ] || return 1
    while [ "${#t}" -lt 8 ]; do t="0$t"; done
    echo "$t"
}

roster_timeout() {   # the suite's own entry in run_regression.sh's roster
    grep -o "\"SD_RT_$1_tests.spin2:[0-9]*\"" "$ROSTER" | head -1 | sed 's/.*:\([0-9]*\)"$/\1/'
}
roster_const() {     # roster_const <NAME> -> its number
    sed -n "s/^$1=\\\$(( *\\([0-9][0-9]*\\) *\\* *TIMEOUT_SCALE *))\$/\\1/p;s/^$1=\\([0-9][0-9]*\\)\$/\\1/p" "$ROSTER" | head -1
}

source_state() {   # sets SRC_SHA, SRC_DIRTY (non-empty when the scope has uncommitted changes), SRC_NOTE
    SRC_SHA="unknown"; SRC_DIRTY=""; SRC_NOTE=""
    if scope_load "$ROOT" 2>/dev/null; then
        SRC_SHA="$(git -C "$ROOT" log --format=%H -1 -- "${SOURCE_SCOPE[@]}" 2>/dev/null)" || SRC_SHA=""   # the full SHA: an abbreviation can become ambiguous
        [ -n "$SRC_SHA" ] || SRC_SHA="unknown"
        SRC_DIRTY="$(git -C "$ROOT" status --porcelain -- "${SOURCE_SCOPE[@]}" 2>/dev/null | head -5)"
        SRC_NOTE="scope: $SOURCE_SCOPE_JOINED"
    else
        SRC_NOTE="source-SHA scope unreadable: provenance unknown"
    fi
}

md5_table_sha() { sed -n 's/^<!-- catalog-md5-table source-sha=\([^ ]*\) .*-->$/\1/p' "$MD5_TABLE" 2>/dev/null | head -1; }
md5_table_dirty() { sed -n 's/^<!-- catalog-md5-table .* dirty=\([01]\) *-->$/\1/p' "$MD5_TABLE" 2>/dev/null | head -1; }

# --- the judging code is pinned like the sources ---------------------------------------------------------------------
# pin_file <path>: sets PIN_HASH (git hash-object of the file on disk) and PIN_STATE: clean, modified, untracked, or
# outside-repo (a file the repository does not hold can name no commit). A tool the visit cannot pin is not clean.
PIN_HASH=""; PIN_STATE=""
pin_file() {
    local f="$1" rel
    case "$f" in /*) ;; *) f="$PWD/$f" ;; esac
    PIN_HASH="$(git -C "$ROOT" hash-object "$f" 2>/dev/null)"
    [ -n "$PIN_HASH" ] || PIN_HASH="unreadable"
    case "$f" in
        "$ROOT"/*) rel="${f#"$ROOT"/}" ;;
        *) PIN_STATE="outside-repo"; return 0 ;;
    esac
    if [ "$PIN_HASH" = unreadable ]; then PIN_STATE="unreadable"; return 0; fi
    if ! git -C "$ROOT" ls-files --error-unmatch -- "$rel" >/dev/null 2>&1; then PIN_STATE="untracked"; return 0; fi
    if [ -n "$(git -C "$ROOT" status --porcelain -- "$rel" 2>/dev/null)" ]; then PIN_STATE="modified"; else PIN_STATE="clean"; fi
    return 0
}

judging_files() {   # one path per line: the files whose content decides what is written and what a transcript means
    printf '%s\n' "$TOOLS/catalog_pass.sh" "$TOOLS/card_gate.py" "$TOOLS/catalog_generate.py" "$TOOLS/catalog_labels.py" "$EXPECT" "$CARDS_TABLE" \
        "$TOOLS/lib_verdict.sh" "$TOOLS/lib_scope.sh" "$TOOLS/lib_baton.sh" "$TOOLS/lib_seal.sh" "$TOOLS/run_test.sh" \
        "$TOOLS/run_regression.sh" "$TOOLS/sheet_md5_table.sh"
    [ "${1:-0}" -ne 1 ] || printf '%s\n' "$MD5_TABLE"
}

# pin_tools <1 to include the md5 table>: sets TOOLS_PIN (one "pin: <name> hash=<h> state=<s>" line per file), PIN_TABLE
# (one "<hash> <path>" line per file, for the checks made later in the visit) and TOOLS_DIRTY (the names whose state is
# not clean, with the state).
TOOLS_PIN=""; TOOLS_DIRTY=""; PIN_TABLE=""
pin_tools() {
    local f name
    TOOLS_PIN=""; TOOLS_DIRTY=""; PIN_TABLE=""
    while IFS= read -r f; do
        [ -n "$f" ] || continue
        pin_file "$f"
        name="$(basename "$f")"
        TOOLS_PIN="$TOOLS_PIN${TOOLS_PIN:+
}pin: $name hash=$PIN_HASH state=$PIN_STATE"
        PIN_TABLE="$PIN_TABLE${PIN_TABLE:+
}$PIN_HASH $f"
        [ "$PIN_STATE" = clean ] || TOOLS_DIRTY="$TOOLS_DIRTY${TOOLS_DIRTY:+ }$name($PIN_STATE)"
    done <<EOF
$(judging_files "${1:-0}")
EOF
}
pinned_hash() {   # pinned_hash <path>: the hash pin_tools recorded for it, empty when it was not pinned
    printf '%s\n' "$PIN_TABLE" | awk -v p="$1" '{ h = $1; sub(/^[^ ]* /, ""); if ($0 == p) { print h; exit } }'
}
# The never-format marker files: recorded by hash and state (pin-info, not judged: they are read live), and held to
# those hashes at step 1's marker check, at every later gate identify and identify after a hang, and straight before
# every writing step's run_test.sh call.
MARKER_PINS=""
marker_files() { printf '%s\n' "$CARDS_DIR/CARD-STATE.md" "$CARDS_DIR/CARD-STATE-NOTES.md"; }
marker_pin_info() {   # prints a pin-info line per marker file and sets MARKER_PINS ("<hash> <path>" per line)
    local f
    MARKER_PINS=""
    while IFS= read -r f; do
        pin_file "$f"
        echo "pin-info: $(basename "$f") hash=$PIN_HASH state=$PIN_STATE (a never-format marker file: recorded, read live)"
        MARKER_PINS="$MARKER_PINS${MARKER_PINS:+
}$PIN_HASH $f"
    done <<EOF
$(marker_files)
EOF
}
markers_changed() {   # the marker files whose hash is not the one recorded, empty when none changed
    local f want got changed=""
    while IFS= read -r f; do
        want="$(printf '%s\n' "$MARKER_PINS" | awk -v p="$f" '{ h = $1; sub(/^[^ ]* /, ""); if ($0 == p) { print h; exit } }')"
        got="$(git -C "$ROOT" hash-object "$f" 2>/dev/null)"; [ -n "$got" ] || got="unreadable"
        [ -n "$want" ] && [ "$got" = "$want" ] || changed="$changed $(basename "$f")"
    done <<EOF
$(marker_files)
EOF
    echo "${changed# }"
}
scope_conf_pin() {   # the gitignored scope declaration, recorded by its content: it cannot be clean or dirty
    local h
    h="$(git -C "$ROOT" hash-object "$ROOT/.claude/baton-flip.conf" 2>/dev/null)"
    echo "pin-info: baton-flip.conf hash=${h:-absent} (not tracked: recorded, not judged)"
}
md5_table_get() {  # md5_table_get <tools-relative bin path>
    sed -n "s/^| \`$(printf '%s' "$1" | sed 's/[.[\*^$/]/\\&/g')\` | \`\\([0-9a-f]\\{32\\}\\)\` |\$/\\1/p" "$MD5_TABLE" 2>/dev/null | head -1
}
want_md5() {   # want_md5 <key>: the md5 read from the table at the start of the visit
    eval "echo \"\${WANT_$1:-}\""
}

# --- CANARY bookkeeping -------------------------------------------------------------------
CANARY_N=0; PREMISE_N=0
record_canary() {   # record_canary <step> <text>
    local line="CANARY: $PSN step $1: $2"
    say "$line"
    echo "$line" >> "$OUT/CANARY"
    CANARY_N=$((CANARY_N + 1))
}
take_lines() {   # take_lines <python output>: print and file each CANARY / PREMISE-INVALID / NOTE line
    local line
    [ -n "$1" ] || return 0
    printf '%s\n' "$1" | while IFS= read -r line; do
        case "$line" in
            CANARY:*) echo "$line" >> "$OUT/CANARY"; say "$line" ;;
            PREMISE-INVALID:*) echo "$line" >> "$OUT/PREMISE-INVALID"; say "$line" ;;
            NOTE:*) echo "$line" >> "$OUT/NOTES"; say "$line" ;;
        esac
    done
    CANARY_N=$(grep -c '^CANARY:' "$OUT/CANARY" 2>/dev/null || true)
    PREMISE_N=$(grep -c '^PREMISE-INVALID:' "$OUT/PREMISE-INVALID" 2>/dev/null || true)
    [ -n "$CANARY_N" ] || CANARY_N=0
    [ -n "$PREMISE_N" ] || PREMISE_N=0
}

# py_checked <step id> <catalog_generate.py arguments...>: runs the generator and sets PY_OUT. A non-zero exit or an
# empty answer is a CANARY ("checker failed on step N: ...") and PY_OUT is left empty: a checker that did not run is
# never read as a card with nothing to report. (Every generator command prints something on success: check-step ends
# with its CHECKED line, facts always prints readable=.)
PY_OUT=""; PSN_INVALID=0
py_checked() {
    local id="$1" errf rc why
    shift
    errf="$(mktemp "${TMPDIR:-/tmp}/catalog_py_err.XXXXXX")"
    PY_OUT="$(py "$@" 2>"$errf")"; rc=$?
    why=""
    # facts / psn-of exit 2 with psn_invalid=1 when a printed PSN is not 8 hex digits: the answer is kept (it says so) and
    # the PSN is refused, never read as a serial number
    if [ "$rc" -eq 2 ] && printf '%s\n' "$PY_OUT" | grep -q '^psn_invalid=1$'; then
        rm -f "$errf"
        PSN_INVALID=1
        return 0
    fi
    if [ "$rc" -ne 0 ]; then
        why="exit $rc: $(tail -c 300 "$errf" | tr '\n' ' ')"
    elif [ -z "$PY_OUT" ]; then
        why="no output"
    fi
    rm -f "$errf"
    if [ -n "$why" ]; then
        PY_OUT=""
        record_canary "$id" "checker failed on step $id: $why"
        return 1
    fi
    return 0
}

# ---------------------------------------------------------------------------------------------
# The card's expectation and the refusals
# ---------------------------------------------------------------------------------------------
load_expect_vars() {   # load_expect_vars <expectation table>
    local text
    text="$(py expect-get "$PSN" --expect "$1")" || { echo "catalog_pass.sh: cannot read $1" >&2; refuse "the expectation table $1 cannot be read"; }
    [ -n "$text" ] || refuse "catalog_generate.py printed nothing for $PSN from $1"
    E_KNOWN="$(fact_of known "$text")"; E_FLOOR="$(fact_of never_format_floor "$text")"
    E_NAME="$(fact_of name "$text")"; E_SCOPE="$(fact_of scope "$text")"; E_SCOPE_WHY="$(fact_of scope_reason "$text")"
    E_NOCMD6="$(fact_of no_cmd6 "$text")"; E_FAKE="$(fact_of counterfeit "$text")"; E_DUMMY="$(fact_of dummy_crc "$text")"
    E_NEVER="$(fact_of never_format "$text")"; E_COND="$(fact_of conditional "$text")"
    E_NOCMD6_SRC="$(fact_of no_cmd6_source "$text")"; E_HS_ASKED="$(fact_of hs_august_asked "$text")"; E_FAKE_SRC="$(fact_of counterfeit_source "$text")"
    E_DUMMY_SRC="$(fact_of dummy_crc_source "$text")"; E_COND_SRC="$(fact_of conditional_source "$text")"
    E_HS="$(fact_of hs_august "$text")"; E_CLASS="$(fact_of hs_class_expected "$text")"
}

MARKER_FILES_MISSING=""
card_state_never_format() {   # 0 (true) when CARD-STATE.md or its notes mark this PSN never-format
    # A marker is a line that says never-format and names the PSN as $hhhh_hhhh, $hhhhhhhh or 0xhhhhhhhh (an underscore
    # inside the digits is how this project writes a PSN). Short forms are padded to 8 digits, longer ones are not a PSN.
    # A marker file that is absent is never read as "no marker": MARKER_FILES_MISSING names it and the visit is refused.
    local f hit
    MARKER_FILES_MISSING=""
    for f in "$CARDS_DIR/CARD-STATE.md" "$CARDS_DIR/CARD-STATE-NOTES.md"; do
        if [ ! -f "$f" ]; then MARKER_FILES_MISSING="$MARKER_FILES_MISSING $f"; continue; fi
        hit="$(grep -i 'never[- ]format' "$f" | grep -Eio '(\$|0x)[0-9A-F][0-9A-F_]*' | sed 's/^\$//; s/^0[xX]//' | tr -d '_' | tr 'a-f' 'A-F' \
               | awk 'length($0) <= 8 { while (length($0) < 8) $0 = "0" $0; print }' | grep -x "$1")"
        [ -z "$hit" ] || return 0
    done
    return 1
}

never_format_layer() {   # never_format_layer <PSN>: names the layer that forbids the PSN (empty when none does)
    if [ "$1" = "00000E2F" ]; then echo "the PSN floor, \$0000_0E2F"; return 0; fi
    if card_state_never_format "$1"; then echo "a never-format marker in CARD-STATE.md or CARD-STATE-NOTES.md"; return 0; fi
    if [ -n "$MARKER_FILES_MISSING" ]; then echo "the never-format marker file(s)$MARKER_FILES_MISSING cannot be read, so no marker can be ruled out"; return 0; fi
    return 0
}

# --- how a visit ends: its record and its folder ------------------------------------------------------------------
record_end() {   # record_end <exit code> <message>: the visit's end in build.txt and as steps.tsv's last row
    [ -n "$OUT" ] && [ -d "$OUT" ] || return 0
    { echo "end_utc=$(now_utc)"; echo "visit_exit=$1"; } >> "$OUT/build.txt"
    [ -f "$OUT/steps.tsv" ] && printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' visit "" end "$1" \
        "$(( $(date +%s) - ${VISIT_START:-$(date +%s)} ))" "" "" "$(now_utc)" "$2" >> "$OUT/steps.tsv"
    return 0
}

# place_folder <exit code>: moves the work folder to where a visit of its kind and end belongs. 0 = moved.
place_folder() {
    local code="$1" dest old
    [ -n "$OUT" ] && [ -d "$OUT" ] || return 0
    case "$VISIT_KIND:$code" in
        full:0|full:10|full:11)
            dest="$CATALOG_LOGS/$PSN"
            if [ -e "$dest" ] || [ -L "$dest" ]; then
                if [ -d "$dest" ] && [ ! -L "$dest" ] && [ -z "$(ls -A "$dest" 2>/dev/null)" ]; then
                    rmdir "$dest" || return 1          # an empty folder is no seating: it is removed, never nested into
                else
                    mkdir -p "$CATALOG_LOGS/_superseded" || return 1
                    old="$(fresh_path "$CATALOG_LOGS/_superseded/$PSN-$VISIT_TS")"
                    mv "$dest" "$old" || return 1
                fi
            fi
            ;;
        census-only:0|census-only:10|census-only:11|step1-only:12)
            mkdir -p "$CATALOG_LOGS/_$VISIT_KIND" || return 1
            dest="$(fresh_path "$CATALOG_LOGS/_$VISIT_KIND/$PSN-$VISIT_TS")"
            ;;
        *)
            mkdir -p "$CATALOG_LOGS/_refused" || return 1
            dest="$(fresh_path "$CATALOG_LOGS/_refused/${PSN:-unknown}-$VISIT_TS")"
            ;;
    esac
    mv "$OUT" "$dest" || return 1
    OUT="$dest"
    return 0
}

refuse() {
    echo "REFUSED: $1" >&2
    if [ -n "$OUT" ] && [ -d "$OUT" ]; then
        echo "REFUSED: $1" >> "$OUT/run.log"
        record_end "$EX_REFUSED" "REFUSED: $1"
        VISIT_KIND=refused
        place_folder "$EX_REFUSED" || echo "catalog_pass.sh: the visit folder $OUT could not be moved to _refused/" >&2
    fi
    exit $EX_REFUSED
}

expect_refusals() {   # every refusal the expectation and the marker files make, before anything runs
    local layer
    # Each layer that can forbid the card says so in its own words, so a test and a reader can tell which one fired.
    layer="$(never_format_layer "$PSN")"
    [ -z "$layer" ] || refuse "\$$PSN is on the never-format list ($layer): it is never formatted, and this pass formats every card it seats"
    [ "$E_FLOOR" != 1 ] || refuse "\$$PSN is on the never-format list (the expectation table's never_format_floor flag): it is never formatted, and this pass formats every card it seats"
    [ "$E_NEVER" != 1 ] || refuse "\$$PSN is on the never-format list (the expectation table's never_format flag): it is never formatted, and this pass formats every card it seats"
    if [ "$E_KNOWN" != 1 ] && [ "$ALLOW_UNLISTED" -ne 1 ]; then
        refuse "\$$PSN is not in $(basename "$EXPECT"): the format grant covers the catalog's cards (--allow-unlisted overrides)"
    fi
    if [ "$E_KNOWN" = 1 ] && [ "$E_SCOPE" != full ]; then
        refuse "\$$PSN ($E_NAME) is not in this pass's seatings: scope $E_SCOPE ($E_SCOPE_WHY)"
    fi
    [ "$E_KNOWN" = 1 ] || { E_NAME="(not in the expectation table)"; E_NOCMD6=0; E_HS_ASKED=1; E_FAKE=0; E_DUMMY=0; E_COND=0; E_HS=""; E_CLASS=""; }
}

# ---------------------------------------------------------------------------------------------
# Arguments
# ---------------------------------------------------------------------------------------------
if [ "$MODE" = idsummary ]; then
    # the identity pass's summary, written again from the transcripts on disk: no hardware, no pins
    [ "$IDENTITY" -eq 0 ] && [ -z "$PSN_ARG" ] && [ -z "$POSITION" ] && [ "$DRY_RUN" -eq 0 ] || usage
    py identity-summary --identity-dir "$CATALOG_LOGS/_identity" --expect "$EXPECT"
    exit $?
fi
if [ -n "$POSITION" ] && [ "$IDENTITY" -ne 1 ]; then
    echo "catalog_pass.sh: --position is the identity pass's (--identity)" >&2
    usage
fi
if [ "$IDENTITY" -eq 1 ]; then
    # the card names itself in the identity pass: a PSN is never given, and the full visit's options do not apply
    [ -z "$PSN_ARG" ] || { echo "catalog_pass.sh: --identity takes no PSN: the census reads the card's own" >&2; usage; }
    [ "$CENSUS_ONLY" -eq 0 ] && [ "$ALLOW_UNLISTED" -eq 0 ] && [ "$CONFIRM_COND" -eq 0 ] \
        || { echo "catalog_pass.sh: --identity runs the census only and writes nothing: --census-only, --allow-unlisted and --confirm-conditional do not apply" >&2; usage; }
    case "$MODE" in
        run) [ -n "$POSITION" ] || { echo "catalog_pass.sh: --identity needs --position N, the card's place in the holder order" >&2; usage; } ;;
        seal) [ -z "$POSITION" ] || { echo "catalog_pass.sh: --seal --identity seals the census for every position: no --position" >&2; usage; } ;;
        *) usage ;;
    esac
    if [ -n "$POSITION" ]; then
        ID_POS_FACTS="$(py identity-position --position "$POSITION")" \
            || { echo "catalog_pass.sh: $(printf '%s' "$ID_POS_FACTS" | tail -1)" >&2; usage; }
    fi
    PSN=""
elif [ "$MODE" = writetable ]; then
    PSN=""
else
    [ -n "$PSN_ARG" ] || usage
    PSN="$(norm_psn "$PSN_ARG")" || { echo "catalog_pass.sh: '$PSN_ARG' is not a PSN" >&2; exit 64; }
fi

REFORMAT_TIMEOUT="$(roster_const REFORMAT_TIMEOUT)"
IDENTIFY_TIMEOUT="$(roster_const IDENTIFY_TIMEOUT)"
[ -n "$REFORMAT_TIMEOUT" ] && [ -n "$IDENTIFY_TIMEOUT" ] || { echo "catalog_pass.sh: cannot read REFORMAT_TIMEOUT / IDENTIFY_TIMEOUT from $ROSTER" >&2; exit $EX_REFUSED; }
T_CRC="$(roster_timeout crc_validation)"; T_REG="$(roster_timeout register)"; T_MB="$(roster_timeout multiblock)"
T_RAW="$(roster_timeout raw_sector)"; T_MOUNT="$(roster_timeout mount)"; T_EI="$(roster_timeout error_injection)"
T_LIFE="$(roster_timeout lifecycle)"; T_SPEED="$(roster_timeout speed)"
for t in "$T_CRC" "$T_REG" "$T_MB" "$T_RAW" "$T_MOUNT" "$T_EI" "$T_LIFE" "$T_SPEED"; do
    [ -n "$t" ] || { echo "catalog_pass.sh: a suite timeout is missing from the roster in $ROSTER" >&2; exit $EX_REFUSED; }
done

# ---------------------------------------------------------------------------------------------
# Build pin: pnut-ts version, source SHA, every binary built once and compared with the table
# ---------------------------------------------------------------------------------------------
pnut_version() {
    local v
    v="$(pnut-ts --version 2>&1 | head -1)"
    if [[ "$v" =~ v?([0-9]+\.[0-9]+\.[0-9]+) ]]; then echo "${BASH_REMATCH[1]}"; else echo ""; fi
}

# Every binary is built by run_test.sh --build-only: its own compile command and include paths, which are the build
# that is downloaded. The md5 it prints is held in BUILT_<key>.
build_all() {   # build_all <log dir for the per-program build output> <keys>; sets BUILD_FAIL (empty when all built), BUILT_<key>
    local k src d dargs md5
    BUILD_FAIL=""
    for k in $2; do
        src="$(prog_src "$k")"
        dargs=""
        for d in $(prog_defs "$k"); do dargs="$dargs -D $d"; done
        if [ ! -f "$ROOT/$src" ]; then BUILD_FAIL="$BUILD_FAIL $k(missing source $src)"; continue; fi
        # shellcheck disable=SC2086
        if ! "$TOOLS/run_test.sh" "$ROOT/$src" --build-only $dargs > "$1/build-$k.txt" 2>&1; then
            BUILD_FAIL="$BUILD_FAIL $k(build failed, see build-$k.txt)"
            continue
        fi
        md5="$(sed -n 's/^BUILD-ONLY: .* md5=\([0-9a-f]\{32\}\)$/\1/p' "$1/build-$k.txt" | tail -1)"
        if [ -z "$md5" ]; then
            BUILD_FAIL="$BUILD_FAIL $k(no BUILD-ONLY line, see build-$k.txt)"
        else
            eval "BUILT_$k=\$md5"
        fi
    done
}
built_md5() {   # built_md5 <key>: the md5 build_all recorded for the program, empty when it did not build
    eval "echo \"\${BUILT_$1:-}\""
}

# With --manifest the pre-flight builds are the seal's rows (BUILD PINNING): seal_all reads each program's row (its source
# and -D set) and holds the binary on disk to the row's md5. It sets BUILD_FAIL (empty when every program has a good
# row), BUILT_<key> (the row's md5) and SEALED_<key> (the binary's path), and writes build-<key>.txt saying so.
seal_all() {   # seal_all <log dir> <keys>
    local k src syms d
    BUILD_FAIL=""
    for k in $2; do
        src="$(prog_src "$k")"
        syms=""
        for d in $(prog_defs "$k"); do syms="$syms${syms:+,}$d"; done
        if ! seal_find "$SEAL_MANIFEST" "$src" "$syms"; then
            BUILD_FAIL="$BUILD_FAIL $k(no sealed binary in the manifest: $SEAL_WHY)"
            continue
        fi
        if [ "$(_seal_md5 "$SEAL_BIN")" != "$SEAL_MD5" ]; then
            BUILD_FAIL="$BUILD_FAIL $k(the sealed binary $SEAL_BIN is not its row's md5 $SEAL_MD5)"
            continue
        fi
        echo "SEALED: $SEAL_BIN md5=$SEAL_MD5 clock_hz=$SEAL_CLOCK (row $SEAL_FILE of $SEAL_MANIFEST)" > "$1/build-$k.txt"
        eval "BUILT_$k=\$SEAL_MD5"
        eval "SEALED_$k=\$SEAL_BIN"
    done
}
sealed_bin() {   # sealed_bin <key>: the sealed binary seal_all found for the program
    eval "echo \"\${SEALED_$1:-}\""
}

if [ -n "$SEAL_MANIFEST" ] && [ -z "$MANIFEST_MD5" ]; then
    echo "catalog_pass.sh: --manifest needs --manifest-md5 <hex>, the sheet's md5 of the manifest" >&2
    usage
fi
if [ -n "$MANIFEST_MD5" ] && [ -z "$SEAL_MANIFEST" ]; then
    echo "catalog_pass.sh: --manifest-md5 pins a --manifest, and none is given" >&2
    usage
fi
if [ "$MODE" = seal ] && [ "$DRY_RUN" -eq 1 ]; then
    echo "catalog_pass.sh: --seal builds the seal; --dry-run plans a visit; give one" >&2
    usage
fi
if [ "$MODE" = writetable ] && [ -n "$SEAL_MANIFEST" ]; then
    echo "catalog_pass.sh: --write-md5-table builds the table; --manifest is for a visit" >&2
    usage
fi
if [ "$MODE" = writetable ]; then
    ver="$(pnut_version)"
    [ "$ver" = "$PINNED_PNUT" ] || { echo "REFUSED: pnut-ts must report v$PINNED_PNUT, found '${ver:-nothing}'" >&2; exit $EX_REFUSED; }
    source_state
    if [ -n "$SRC_DIRTY" ] && [ "$ALLOW_DIRTY" -ne 1 ]; then
        echo "REFUSED: the source scope has uncommitted changes, so no SHA names this table:" >&2
        printf '%s\n' "$SRC_DIRTY" >&2
        exit $EX_REFUSED
    fi
    pin_tools 0
    if [ -n "$TOOLS_DIRTY" ] && [ "$ALLOW_DIRTY" -ne 1 ]; then
        echo "REFUSED: the judging code is not committed, so no SHA names this table: $TOOLS_DIRTY" >&2
        exit $EX_REFUSED
    fi
    [ "$SRC_SHA" != unknown ] || { echo "REFUSED: the source SHA is unknown" >&2; exit $EX_REFUSED; }
    scratch="$(mktemp -d "${TMPDIR:-/tmp}/catalog_build.XXXXXX")"
    build_all "$scratch" "$TABLE_KEYS"
    if [ -n "$BUILD_FAIL" ]; then echo "REFUSED: build failed:$BUILD_FAIL" >&2; echo "(build output kept in $scratch)" >&2; exit $EX_REFUSED; fi
    [ -n "$MD5_OUT" ] || MD5_OUT="$MD5_TABLE"
    paths=""
    for k in $TABLE_KEYS; do paths="$paths $(prog_bin "$k")"; done
    {
        echo "<!-- catalog-md5-table source-sha=$SRC_SHA pnut=v$ver dirty=$([ -n "$SRC_DIRTY$TOOLS_DIRTY" ] && echo 1 || echo 0) -->"
        # shellcheck disable=SC2086
        "$TOOLS/sheet_md5_table.sh" $paths
    } > "$MD5_OUT.tmp" || { rm -f "$MD5_OUT.tmp"; echo "REFUSED: the md5 table could not be written" >&2; exit $EX_REFUSED; }
    # the rows hold the hash of the file on disk; it must be the hash run_test.sh printed for its own build
    saved_table="$MD5_TABLE"; MD5_TABLE="$MD5_OUT.tmp"
    for k in $TABLE_KEYS; do
        b="$(prog_bin "$k")"
        row="$(md5_table_get "$b")"
        if [ "$row" != "$(built_md5 "$k")" ]; then
            MD5_TABLE="$saved_table"
            rm -f "$MD5_OUT.tmp"
            echo "REFUSED: $b on disk is $row, run_test.sh's build said $(built_md5 "$k")" >&2
            exit $EX_REFUSED
        fi
    done
    MD5_TABLE="$saved_table"
    mv "$MD5_OUT.tmp" "$MD5_OUT"
    rm -rf "$scratch"
    echo "wrote $MD5_OUT (source $SRC_SHA, pnut-ts v$ver)"
    exit 0
fi

# --seal: the container seals every program a --manifest visit of this PSN downloads (BUILD PINNING).
if [ "$MODE" = seal ]; then
    [ -z "$SEAL_MANIFEST" ] || { echo "catalog_pass.sh: --seal builds a seal; --manifest runs one" >&2; usage; }
    # The bench refuses a seal built by another compiler than the catalog's pin, so the seal does first.
    ver="$(pnut_version)"
    [ "$ver" = "$PINNED_PNUT" ] || { echo "REFUSED: pnut-ts must report v$PINNED_PNUT to seal a catalog visit, found '${ver:-nothing}'" >&2; exit $EX_REFUSED; }
    if [ "$SEAL_CHECK" -eq 1 ]; then
        echo "catalog_pass.sh --seal-check: pnut-ts reports v$ver, the catalog's pin; a --seal of $([ "$IDENTITY" -eq 1 ] && echo "the identity pass's census" || echo "the visit of \$$PSN") can start (nothing is built here)"
        exit 0
    fi
    mkdir -p "$SEAL_DIR" && SEAL_DIR="$(cd "$SEAL_DIR" && pwd)" || { echo "REFUSED: cannot make $SEAL_DIR" >&2; exit $EX_REFUSED; }
    seal_open "$SEAL_DIR" "$ROOT" || { echo "REFUSED: $SEAL_WHY" >&2; exit $EX_REFUSED; }
    sealed_bad=0
    seal_keys="$BUILD_KEYS"
    [ "$IDENTITY" -eq 0 ] || seal_keys="census"     # the identity pass runs the census and nothing else
    for k in $seal_keys; do
        dargs=""
        for d in $(prog_defs "$k"); do dargs="$dargs -D $d"; done
        # shellcheck disable=SC2086
        seal_add "$SEAL_DIR" "$ROOT" "$TOOLS/run_test.sh" "$ROOT/$(prog_src "$k")" - $dargs || { echo "  NOT SEALED $k: $SEAL_WHY"; sealed_bad=1; }
    done
    [ "$sealed_bad" -eq 0 ] || { echo "catalog_pass.sh --seal: some binary is not sealed (above)"; exit 1; }
    seal_close "$SEAL_DIR" "$ROOT" || { echo "catalog_pass.sh --seal: REFUSED at the close -- $SEAL_WHY"; exit 1; }
    if [ "$IDENTITY" -eq 1 ]; then
        # an identity seating records no driver-dependent field, so it needs no labels
        echo "catalog_pass.sh --seal: the identity pass's census is sealed in $SEAL_DIR/manifest.tsv"
        exit 0
    fi
    # the driver methods each program depends on (DRIVER PATHS OF EACH FIELD), derived from the sealed tree's sources
    derive_labels "$SEAL_DIR/labels.tsv" || { echo "REFUSED: catalog_pass.sh --seal: the driver labels cannot be derived -- $LABELS_WHY" >&2; exit $EX_REFUSED; }
    echo "catalog_pass.sh --seal: driver labels derived for $(grep -c . "$SEAL_DIR/labels.tsv") programs ($SEAL_DIR/labels.tsv)"
    echo "catalog_pass.sh --seal: the visit of \$$PSN is sealed in $SEAL_DIR/manifest.tsv"
    exit 0
fi

# ---------------------------------------------------------------------------------------------
# --identity: one seating of the identity pass (THE IDENTITY PASS). It runs the census and nothing else, and ends here.
# ---------------------------------------------------------------------------------------------
if [ "$IDENTITY" -eq 1 ]; then
    ID_DIR="$CATALOG_LOGS/_identity"
    ID_HOLDER="$(fact_of holder "$ID_POS_FACTS")"
    ID_SLOT="$(fact_of slot "$ID_POS_FACTS")"
    ID_NAME="pos-$(printf '%02d' "$POSITION")"
    ID_WHERE="position $POSITION (holder $ID_HOLDER, slot $ID_SLOT)"

    # id_pinned_paths: the checker and the table the seating reads, from its pinned/ copies once they exist
    id_pinned_paths() {
        if [ -n "$OUT" ] && [ -f "$OUT/pinned/tools/catalog_generate.py" ]; then
            GEN="$OUT/pinned/tools/catalog_generate.py"
            EXPECT_RUN="$OUT/pinned/tools/catalog_expect.json"
        fi
    }
    # id_end <exit> <message>: the seating's folder moved to pos-NN/ (an earlier one to _superseded/) for a seating the
    # census reached the card in, or to _refused/ for any other end; the summary written again; then the message, the
    # last line printed; then the seating's end in build.txt, wherever the folder is: the exit recorded is the one the
    # script exits with, so a move or a summary that fails (30) is recorded as 30. A seating that read no identity (10)
    # never takes the place of a record that read a sound CID (result matched, unmatched or mismatch, a duplicate
    # included): that pos-NN/ stays, and this seating is filed under _superseded/; when it cannot be filed there the
    # seating ends 30 and stays at its _work- folder.
    id_end() {
        local code="$1" msg="$2" dest="" out earlier="" aside=0
        if [ -n "$OUT" ] && [ -d "$OUT" ]; then
            case "$code" in
                "$EX_WEDGED")
                    dest="$ID_DIR/$ID_NAME"
                    [ -f "$dest/record.txt" ] && earlier="$(sed -n 's/^result=//p' "$dest/record.txt" | head -1)"
                    if [ "$earlier" = matched ] || [ "$earlier" = unmatched ] || [ "$earlier" = mismatch ]; then
                        aside=1
                        if ! { mkdir -p "$ID_DIR/_superseded" && dest="$(fresh_path "$ID_DIR/_superseded/$ID_NAME-$VISIT_TS-noidentity")"; }; then
                            echo "catalog_pass.sh: this seating could not be filed under _superseded/: it stays at $OUT" >&2
                            dest=""; code=$EX_INFRA
                        fi
                    elif [ -e "$dest" ] || [ -L "$dest" ]; then
                        if ! { mkdir -p "$ID_DIR/_superseded" && mv "$dest" "$(fresh_path "$ID_DIR/_superseded/$ID_NAME-$VISIT_TS")"; }; then
                            echo "catalog_pass.sh: the earlier $dest could not be moved to _superseded/: this seating stays at $OUT" >&2
                            dest=""; code=$EX_INFRA
                        fi
                    fi ;;
                "$EX_DONE"|"$EX_BLOCKED"|"$EX_DESK")
                    dest="$ID_DIR/$ID_NAME"
                    if [ -e "$dest" ] || [ -L "$dest" ]; then
                        if ! { mkdir -p "$ID_DIR/_superseded" && mv "$dest" "$(fresh_path "$ID_DIR/_superseded/$ID_NAME-$VISIT_TS")"; }; then
                            echo "catalog_pass.sh: the earlier $dest could not be moved to _superseded/: this seating stays at $OUT" >&2
                            dest=""; code=$EX_INFRA
                        fi
                    fi ;;
                *)
                    mkdir -p "$ID_DIR/_refused" && dest="$(fresh_path "$ID_DIR/_refused/$ID_NAME-$VISIT_TS")" || dest="" ;;
            esac
            if [ -n "$dest" ]; then
                if mv "$OUT" "$dest"; then
                    OUT="$dest"; id_pinned_paths
                    [ "$aside" -eq 0 ] || msg="$msg. The earlier record of position $POSITION ($earlier) stands; this seating is kept under _identity/_superseded/"
                else
                    echo "catalog_pass.sh: the seating folder $OUT could not be moved to $dest" >&2; code=$EX_INFRA
                fi
            fi
        fi
        if out="$(py identity-summary --identity-dir "$ID_DIR" --expect "$EXPECT_RUN" 2>&1)"; then
            echo "$out"
        else
            echo "catalog_pass.sh: CHECKER-FAULT: the summary could not be written: $(printf '%s' "$out" | tail -1)" >&2
            code=$EX_INFRA
        fi
        [ "$code" = "$1" ] || say "the seating's exit is $code, not $1: its folder or the summary could not be put in place"
        say "$msg"
        if [ -n "$OUT" ] && [ -d "$OUT" ]; then
            { echo "end_utc=$(now_utc)"; echo "visit_exit=$code"; } >> "$OUT/build.txt"
        fi
        exit "$code"
    }
    id_refuse() {   # id_refuse <reason>: nothing reached the card
        if [ -n "$OUT" ] && [ -d "$OUT" ]; then
            id_end "$EX_REFUSED" "REFUSED: $1"
        fi
        echo "REFUSED: $1" >&2
        exit $EX_REFUSED
    }

    if [ "$DRY_RUN" -eq 1 ]; then
        echo "IDENTITY PASS PLAN for $ID_WHERE"
        echo "  the card names itself: no PSN is given. The census's REG-CID is matched to $(basename "$EXPECT"): the whole CID on record, or MID, PNM, PRV and MDT for an entry that records none; any other card is reported as unmatched, mismatched or unidentified, never placed on an entry"
        if [ -n "$SEAL_MANIFEST" ]; then
            echo "  pins before the census: the seal $SEAL_MANIFEST (the bench check, compiler v$PINNED_PNUT), the source SHA, the judging code; the census is its sealed row, nothing compiled"
        else
            echo "  pins before the census: pnut-ts v$PINNED_PNUT, the source SHA, the judging code and $(basename "$MD5_TABLE") ($([ -f "$MD5_TABLE" ] && echo "present, source-sha $(md5_table_sha)" || echo "ABSENT: a real run would refuse")); the census built once and held to the table's md5"
        fi
        echo "  census: $(plan_cmd census "$CENSUS_TIMEOUT")   read-only (initCardOnly(), no mount, no format, no write)"
        echo "  folder: tools/logs/catalog/_identity/_work-$ID_NAME-<time>/ while it runs, then _identity/$ID_NAME/ (an earlier $ID_NAME/ moves to _identity/_superseded/); a refused or stopped seating goes to _identity/_refused/"
        echo "  then: tools/logs/catalog/_identity/SUMMARY.md written again from every position's transcript"
        echo "DRY RUN: nothing was executed"
        exit 0
    fi

    # --- the pins, as a full visit's before step 1 ---
    if [ -n "$SEAL_MANIFEST" ]; then
        [ -f "$SEAL_MANIFEST" ] && SEAL_MANIFEST="$(cd "$(dirname "$SEAL_MANIFEST")" && pwd)/$(basename "$SEAL_MANIFEST")"
        seal_bench_check "$SEAL_MANIFEST" "$ROOT" "$MANIFEST_MD5" || id_refuse "the seal cannot be run here: $SEAL_WHY"
        ver="${SEAL_PNUT#v}"
        [ "$ver" = "$PINNED_PNUT" ] || id_refuse "the seal was built by pnut-ts $SEAL_PNUT; the catalog pins v$PINNED_PNUT"
    else
        ver="$(pnut_version)"
        [ "$ver" = "$PINNED_PNUT" ] || id_refuse "pnut-ts must report v$PINNED_PNUT, found '${ver:-nothing}'"
    fi
    command -v pnut-term-ts >/dev/null 2>&1 || id_refuse "pnut-term-ts is not on PATH"
    source_state
    if [ -n "$SRC_DIRTY" ] && [ "$ALLOW_DIRTY" -ne 1 ]; then
        id_refuse "the source scope has uncommitted changes, so no SHA names this build (--allow-dirty overrides): $(printf '%s' "$SRC_DIRTY" | head -1)"
    fi
    [ "$SRC_SHA" != unknown ] || id_refuse "the source SHA is unknown: provenance cannot be recorded ($SRC_NOTE)"
    if [ -z "$SEAL_MANIFEST" ]; then
        [ -f "$MD5_TABLE" ] || id_refuse "the expected-md5 table $MD5_TABLE is absent: build it in the container with ./catalog_pass.sh --write-md5-table"
        table_sha="$(md5_table_sha)"
        [ "$table_sha" = "$SRC_SHA" ] || id_refuse "the md5 table was written for source $table_sha, this tree is $SRC_SHA"
        [ "$(md5_table_dirty)" = 0 ] || id_refuse "the md5 table $(basename "$MD5_TABLE") was written from a tree with uncommitted changes (dirty=$(md5_table_dirty))"
        TABLE_PINNED=1
    else
        table_sha="not used (--manifest: the expected md5 is the seal's row)"
        TABLE_PINNED=0
    fi
    pin_tools "$TABLE_PINNED"
    if [ -n "$TOOLS_DIRTY" ] && [ "$ALLOW_DIRTY" -ne 1 ]; then
        id_refuse "the judging code is not committed and clean, so no commit names what judged this seating (--allow-dirty overrides): $TOOLS_DIRTY"
    fi

    OUT="$(fresh_path "$ID_DIR/_work-$ID_NAME-$VISIT_TS")"
    mkdir -p "$OUT" || { OUT=""; id_refuse "cannot create the seating folder under $ID_DIR"; }
    VISIT_START=$(date +%s)
    say "identity pass: $ID_WHERE  ($(now_utc))"
    say "  pnut-ts v$ver  source $SRC_SHA ($SRC_NOTE)"
    {
        echo "mode=identity"; echo "position=$POSITION"; echo "holder=$ID_HOLDER"; echo "slot=$ID_SLOT"
        echo "start_utc=$(now_utc)"; echo "pnut_ts=v$ver"; echo "source_sha=$SRC_SHA"; echo "$SRC_NOTE"
        echo "dirty_files=$SRC_DIRTY"; echo "md5_table_source_sha=$table_sha"
        echo "pnut-term-ts: $(pnut-term-ts --version 2>&1 | head -1)"
        printf '%s\n' "$TOOLS_PIN"
        scope_conf_pin
        echo "dirty_tools=$TOOLS_DIRTY"
        echo "catalog_expect_path=$EXPECT$([ -n "${CATALOG_EXPECT:-}" ] && echo ' (set by CATALOG_EXPECT)')"
        if [ -n "$SEAL_MANIFEST" ]; then
            echo "seal_manifest=$SEAL_MANIFEST md5=$(_seal_md5 "$SEAL_MANIFEST") head=$SEAL_HEAD scope=$SEAL_SCOPE pnut=$SEAL_PNUT made=$SEAL_MADE"
        fi
    } > "$OUT/build.txt"
    [ -z "$SRC_DIRTY" ] || say "NOTE: DIRTY-SOURCE: the seating was made on a tree with uncommitted changes in the source scope"
    [ -z "$TOOLS_DIRTY" ] || say "NOTE: DIRTY-TOOLS: the judging code is not clean and committed: $TOOLS_DIRTY"
    [ -z "${CATALOG_EXPECT:-}" ] || say "NOTE: OVERRIDE: CATALOG_EXPECT replaces the expectation table with $EXPECT"

    # the checker and the tables the seating reads are copies of what was pinned
    mkdir -p "$OUT/pinned/tools" || id_refuse "cannot create $OUT/pinned"
    for f in "$TOOLS/catalog_generate.py:catalog_generate.py" "$EXPECT:catalog_expect.json"; do
        want="$(pinned_hash "${f%%:*}")"
        cp "${f%%:*}" "$OUT/pinned/tools/${f##*:}" && [ -n "$want" ] && [ "$(git -C "$ROOT" hash-object "$OUT/pinned/tools/${f##*:}" 2>/dev/null)" = "$want" ] \
            || id_refuse "the pinned copy of $(basename "${f%%:*}") is not the file that was pinned"
    done
    if [ "$TABLE_PINNED" -eq 1 ]; then
        want="$(pinned_hash "$MD5_TABLE")"
        cp "$MD5_TABLE" "$OUT/pinned/tools/catalog_md5_expected.md" && [ -n "$want" ] \
            && [ "$(git -C "$ROOT" hash-object "$OUT/pinned/tools/catalog_md5_expected.md" 2>/dev/null)" = "$want" ] \
            || id_refuse "the pinned copy of $(basename "$MD5_TABLE") is not the file that was pinned"
        MD5_TABLE="$OUT/pinned/tools/catalog_md5_expected.md"
        [ "$(md5_table_sha)" = "$table_sha" ] && [ "$(md5_table_dirty)" = 0 ] || id_refuse "the pinned md5 table is not the one whose source SHA and dirty=0 were checked"
    fi
    id_pinned_paths

    # --- the census's binary: built once and held to the table, or the seal's row ---
    if [ -n "$SEAL_MANIFEST" ]; then
        seal_all "$OUT" census
        [ -z "$BUILD_FAIL" ] || id_refuse "the seal cannot supply the census:$BUILD_FAIL"
        want="$(built_md5 census)"
        printf 'key\tbinary\tmd5\texpected\n%s\t%s\t%s\t%s\n' census "$(sealed_bin census)" "$want" "the seal's row" > "$OUT/md5.tsv"
    else
        build_all "$OUT" census
        [ -z "$BUILD_FAIL" ] || id_refuse "build failed:$BUILD_FAIL"
        want="$(md5_table_get "$(prog_bin census)")"
        printf 'key\tbinary\tmd5\texpected\n%s\t%s\t%s\t%s\n' census "$(prog_bin census)" "$(built_md5 census)" "${want:-none}" > "$OUT/md5.tsv"
        [ -n "$want" ] && [ "$(built_md5 census)" = "$want" ] || id_refuse "the census's md5 differs from the expected table ($(built_md5 census) vs ${want:-no entry})"
    fi

    # --- the census, once; a board not yet up after the swap is called again, as run_step does ---
    for f in "$TOOLS/run_test.sh" "$TOOLS/lib_verdict.sh" "$TOOLS/lib_baton.sh" "$TOOLS/lib_seal.sh"; do
        [ "$(git -C "$ROOT" hash-object "$f" 2>/dev/null)" = "$(pinned_hash "$f")" ] || id_end $EX_INFRA "JUDGING-CODE-CHANGED: $(basename "$f") changed since the seating pinned it: the census is not run"
    done
    if [ -n "$SEAL_MANIFEST" ] && [ "$(_seal_md5 "$SEAL_MANIFEST")" != "$MANIFEST_MD5" ]; then
        id_end $EX_INFRA "JUDGING-CODE-CHANGED: the manifest is no longer md5 $MANIFEST_MD5: the census is not run"
    fi
    console="$OUT/census.console"; callout="$console.call"; : > "$console"
    calls=0; t0=$(date +%s); logpath=""
    while :; do
        calls=$((calls + 1))
        if [ -n "$SEAL_MANIFEST" ]; then
            say "  [census] run_test.sh --download-only $(sealed_bin census) --expect-md5 $want --manifest-md5 $MANIFEST_MD5 -t $CENSUS_TIMEOUT"
            "$TOOLS/run_test.sh" --download-only "$(sealed_bin census)" --expect-md5 "$want" --manifest-md5 "$MANIFEST_MD5" -t "$CENSUS_TIMEOUT" > "$callout" 2>&1
            ID_EXIT=$?
        else
            dargs=""
            for d in $(prog_defs census); do dargs="$dargs -D $d"; done
            say "  [census] run_test.sh $(prog_src census) -t $CENSUS_TIMEOUT$dargs --expect-md5 $want"
            # shellcheck disable=SC2086
            "$TOOLS/run_test.sh" "$ROOT/$(prog_src census)" -t "$CENSUS_TIMEOUT" $dargs --expect-md5 "$want" > "$callout" 2>&1
            ID_EXIT=$?
        fi
        cat "$callout" >> "$console"
        logpath="$(console_log_path "$callout")"
        { [ "$ID_EXIT" -eq "$RV_EXIT_NO_DOWNLOAD" ] && board_not_up "$logpath"; } || break
        [ "$calls" -le "$BOARD_RETRIES" ] || break
        say "  [census] no P2 was found and no download began (call $calls of at most $((BOARD_RETRIES + 1))): nothing reached the card; the same call again in ${BOARD_PAUSE}s"
        sleep "$BOARD_PAUSE"
    done
    rm -f "$callout"
    if [ "$ID_EXIT" -ne "$RV_EXIT_REFUSED" ] && [ -n "$logpath" ] && [ -f "$logpath" ]; then
        cp "$logpath" "$OUT/census.log" || id_end $EX_INFRA "the census transcript $logpath could not be kept"
    fi
    say "  [census] exit $ID_EXIT in $(( $(date +%s) - t0 ))s"
    echo "census_exit=$ID_EXIT" >> "$OUT/build.txt"

    # --- what the census read, matched to the catalog ---
    if ! rec="$(py identity-record --position "$POSITION" --log "$OUT/census.log" --exit "$ID_EXIT" --expect "$EXPECT_RUN" --identity-dir "$ID_DIR" 2>&1)" \
            || [ -z "$(fact_of result "$rec")" ]; then
        id_end $EX_INFRA "CHECKER-FAULT: catalog_generate.py identity-record could not read the census transcript: $(printf '%s' "$rec" | tail -1)"
    fi
    printf '%s\n' "$rec" > "$OUT/record.txt"
    case "$ID_EXIT" in
        "$RV_EXIT_PASS"|"$RV_EXIT_TIMEOUT"|"$RV_EXIT_TERMINAL_ANOMALY"|"$RV_EXIT_NOT_PASSED") ;;
        *)
            # the census did not run to an answer the record can stand on: nothing more is read from it
            id_end $EX_INFRA "INFRASTRUCTURE: run_test.sh exit $ID_EXIT ($(grep -aE 'EXIT 2 CAUSE:|REFUSED:' "$console" 2>/dev/null | tail -1 | strip_ansi | sed 's/^ *//')): the seating of $ID_WHERE stops; its folder goes to _identity/_refused/" ;;
    esac
    r_result="$(fact_of result "$rec")"; r_psn="$(fact_of psn "$rec")"; r_entry="$(fact_of entry "$rec")"
    r_scope="$(fact_of scope "$rec")"; r_why="$(fact_of why "$rec")"; r_hs="$(fact_of hs_indicator "$rec")"
    r_clean="$(fact_of census_clean "$rec")"; r_cwhy="$(fact_of census_why "$rec")"; r_dup="$(fact_of duplicate_of "$rec")"
    r_handling="$(fact_of handling "$rec")"; r_basis="$(fact_of basis "$rec")"
    r_card=""; [ -z "$r_psn" ] || r_card="\$${r_psn:0:4}_${r_psn:4:4}"
    case "$r_result" in
        matched)
            line="IDENTITY: $ID_WHERE: $r_card $r_entry [$r_scope] -- matched by $r_basis; high speed: $r_hs"
            [ "$r_scope" = full ] || line="$line; $r_handling"
            if [ -n "$r_dup" ]; then
                id_end "$EX_DESK" "$line; DUPLICATE: position(s) $r_dup read the same CID: for the desk"
            elif [ "$r_clean" = 1 ]; then
                id_end "$EX_DONE" "$line"
            else
                id_end "$EX_BLOCKED" "$line; the census did not end clean ($r_cwhy): seat it again at position $POSITION when convenient"
            fi ;;
        mismatch|unmatched)
            line="IDENTITY: $ID_WHERE: $r_card -- $(printf '%s' "$r_result" | tr 'a-z' 'A-Z'): $r_why. It is placed on no entry: for the desk"
            id_end "$EX_DESK" "$line; high speed: $r_hs" ;;
        unidentified)
            id_end "$EX_WEDGED" "IDENTITY: $ID_WHERE: no identity -- $r_why. Power-cycle, seat the same card again, and run position $POSITION again; a second answer like this one leaves the position recorded unidentified" ;;
        *)
            id_end $EX_INFRA "CHECKER-FAULT: identity-record gave result '$r_result'" ;;
    esac
fi

# ---------------------------------------------------------------------------------------------
# The card: expectation and refusals (before anything runs, in a dry run too)
# ---------------------------------------------------------------------------------------------
load_expect_vars "$EXPECT"
expect_refusals

# The suites of step 3 in execution order, "<id>:<key>:<timeout>". SUITE_LIST runs after the format and before the
# benchmark (3h). FAULT_LIST (3c, 3a) arms hooks that really disturb the card on the wire (a streamer stall, a forced
# write CRC), so it runs after every reading and ordinary writing step, with step 6 (error_injection) after it and step 7
# last: a card those suites lose costs only the steps after them. Ids, field names and log names do not move.
SUITE_LIST="3b:register:$T_REG 3d:raw_sector:$T_RAW 3e:mount:$T_MOUNT 3f:lifecycle:$T_LIFE 3g:speed:$T_SPEED"
FAULT_LIST="3c:multiblock:$T_MB 3a:crc_validation:$T_CRC"

print_plan() {
    local s id key tmo gate
    gate="identify + card gate, then"
    echo "CATALOG PASS PLAN for \$$PSN -- $E_NAME"
    echo "  scope: full seating, Edge module socket"
    echo "  flags: no_cmd6=$E_NOCMD6 counterfeit=$E_FAKE dummy_crc=$E_DUMMY conditional=$E_COND never_format=${E_NEVER:-0}"
    [ "$E_NOCMD6" = 1 ] && echo "    no_cmd6: $E_NOCMD6_SRC"
    [ "$E_HS_ASKED" = 0 ] && echo "    August never asked this card for high speed (label 'pre-2.0', SD_SPEC 1): no baseline, no CANARY on the class"
    [ "$E_FAKE" = 1 ] && echo "    counterfeit: $E_FAKE_SRC"
    [ "$E_DUMMY" = 1 ] && echo "    dummy_crc: $E_DUMMY_SRC"
    [ "$E_COND" = 1 ] && echo "    conditional: $E_COND_SRC"
    echo "  August high-speed: ${E_HS:-none}, expected class: ${E_CLASS:-none}"
    if [ "$CENSUS_ONLY" -eq 1 ]; then
        echo "  output folder: tools/logs/catalog/_work-$PSN-<time>/ while it runs, then _census-only/$PSN-<time>/ when it ends, if the identity and the card gate passed (a census-only visit never supersedes a full seating)"
    else
        echo "  output folder: tools/logs/catalog/_work-$PSN-<time>/ while it runs; promoted to $PSN/ when it ends (0, 10 or 11) after the pins, the identity and the card gate passed (an older $PSN/ is then moved to _superseded/); a refused or stopped visit goes to _refused/"
    fi
    echo "  judging code pinned (git hash-object and state; dirty, untracked or outside-repo refuses without --allow-dirty): catalog_pass.sh card_gate.py catalog_generate.py catalog_labels.py $(basename "$EXPECT") isp_rt_cards.spin2 lib_verdict.sh lib_scope.sh lib_baton.sh lib_seal.sh run_test.sh run_regression.sh sheet_md5_table.sh$([ -z "$SEAL_MANIFEST" ] && echo " and the md5 table"); the checkers and tables run from the visit's pinned/ copies"
    if [ -n "$SEAL_MANIFEST" ]; then
        echo "  gates before step 1: the seal $SEAL_MANIFEST must be the tree's and its compiler v$PINNED_PNUT; source SHA recorded; every binary is its sealed row (the formatter's for \$$PSN), nothing compiled;"
        echo "    the expected md5s are the seal's rows ($(basename "$MD5_TABLE") is not read); every step is run_test.sh --download-only with --expect-md5"
    else
        echo "  gates before step 1: pnut-ts must report v$PINNED_PNUT; source SHA recorded; every binary built once by run_test.sh --build-only and its md5 compared with"
        echo "    $(basename "$MD5_TABLE") (expected table: $([ -f "$MD5_TABLE" ] && echo "present, source-sha $(md5_table_sha)" || echo "ABSENT: a real run would refuse")); every step passes --expect-md5 to run_test.sh"
    fi
    source_state
    echo "  source SHA now: $SRC_SHA  ($SRC_NOTE)$([ -n "$SRC_DIRTY" ] && echo " -- UNCOMMITTED changes: a real run refuses without --allow-dirty")"
    echo "  binaries:"
    for key in $BUILD_KEYS; do
        echo "    $key: $(prog_src "$key")$(for d in $(prog_defs "$key"); do printf ' -D %s' "$d"; done)"
    done
    echo "  steps:"
    echo "    1   cold identify        $(plan_cmd identify "$IDENTIFY_TIMEOUT")        read-only; ABORT, nothing written, unless the transcript is a whole identify (every read status 0), its CID's bytes 9-12 and its printed SN are $PSN, and card_gate.py permits the CID; a failed read ends the visit $EX_WEDGED, any other fault $EX_REFUSED"
    if [ "$E_COND" = 1 ] && [ "$CONFIRM_COND" -ne 1 ]; then
        echo "    2-7 NOT RUN: conditional card; step 1 only unless --confirm-conditional (the visit ends $EX_PARTIAL)"
        echo "DRY RUN: nothing was executed"
        return
    fi
    if [ "$CENSUS_ONLY" -eq 1 ]; then
        echo "    4   census               $(plan_cmd census "$CENSUS_TIMEOUT")   read-only; expected clock 320 MHz; a timeout is followed by a read-only identify, never by a reformat"
        echo "    2, 3a-3h, 5, 5b, 6b, 6, 7 NOT RUN: --census-only (nothing is written to the card)"
        echo "DRY RUN: nothing was executed"
        return
    fi
    echo "  write gate: before every step that writes, a read-only identify ($(plan_cmd identify "$IDENTIFY_TIMEOUT")) must be a whole answer from the card of step 1 that card_gate.py permits; one whose read failed (READ-FAILED) skips the card's remaining steps (exit $EX_WEDGED)"
    echo "    2   format               $(plan_cmd format "$REFORMAT_TIMEOUT")   writes; step 1 is its gate (a retry gets its own); a FORMAT-REFUSED line is never retried but for bad-crc or degenerate of a CID that is not step 1's, a misread (a card-table word for step 1's own CID is a GATE-DISAGREEMENT, exit $EX_REFUSED)"
    for s in $SUITE_LIST; do
        id="${s%%:*}"; key="${s#*:}"; tmo="${key#*:}"; key="${key%%:*}"
        echo "    $id  $key$(printf '%*s' $((18 - ${#key})) '')$gate $(plan_cmd "$key" "$tmo")"
    done
    echo "    3h  benchmark           $gate $(plan_cmd benchmark "$BENCH_TIMEOUT")   default speed (a bare build, 320 MHz); writes one saved-and-restored raw region and PERFTEST.BIN; every row arm=std"
    echo "    4   census               $(plan_cmd census "$CENSUS_TIMEOUT")   read-only; expected clock 320 MHz"
    if [ "$E_NOCMD6" = 1 ]; then
        echo "    5   SKIPPED: SD 1.0x card (SD_SPEC 0): no CMD6, class not asked"
        echo "    5b  SKIPPED: SD 1.0x card (SD_SPEC 0): no CMD6, class not asked"
    else
        echo "    5   high-speed load arm  $gate $(plan_cmd hs_load "$HS_LOAD_TIMEOUT")   only if step 4 switched and verified; writes; a reformat ALWAYS follows"
        echo "    5b  benchmark-hs         $gate $(plan_cmd benchmark_hs "$BENCH_TIMEOUT")   only if step 4 switched and verified; the benchmark's -D HIGH_SPEED arm (320 MHz); every row arm=hs_ok"
    fi
    if [ "$E_FAKE" = 1 ]; then
        echo "    6b  capacity check       $gate $(plan_cmd capacity "$CAPACITY_TIMEOUT")   counterfeit; writes; a reformat ALWAYS follows, before the next writing step (3c)"
    else
        echo "    6b  SKIPPED: not a counterfeit"
    fi
    echo "  the suites that fault the card run last, after every reading and ordinary writing step (order: 3c, 3a, 6, then 7):"
    for s in $FAULT_LIST; do
        id="${s%%:*}"; key="${s#*:}"; tmo="${key#*:}"; key="${key%%:*}"
        echo "    $id  $key$(printf '%*s' $((18 - ${#key})) '')$gate $(plan_cmd "$key" "$tmo")"
    done
    echo "    6   error_injection      $gate $(plan_cmd error_injection "$T_EI")$([ "$E_DUMMY" = 1 ] && echo '   [dummy-CRC: the named data-CRC tests of 3b and 3e are recorded PREMISE-INVALID]')"
    echo "    7   closing identify     $(plan_cmd identify "$IDENTIFY_TIMEOUT")        compared with step 1; init replies 'CMD0 tries 1' expected"
    echo "  between steps: a red (exit 4/5) on a writing step -> an identify and the card gate, then a reformat ($(plan_cmd format "$REFORMAT_TIMEOUT")) before the next writing step;"
    echo "    a timeout (exit 3) -> identify, reformat if it is a whole answer the gate permits (behind a gate of its own if a read failed), else skip the rest; exit 1/2/6/64 or any other code -> the visit stops (exit $EX_INFRA)"
    echo "    a step skipped by failure ends the visit with exit $EX_BLOCKED, a card that does not answer with exit $EX_WEDGED"
    echo "DRY RUN: nothing was executed"
}

if [ "$DRY_RUN" -eq 1 ]; then
    print_plan
    if [ -n "$SEAL_MANIFEST" ]; then
        # A plan of a sealed visit says whether its seal would be run, before anyone counts on it.
        if seal_bench_check "$SEAL_MANIFEST" "$ROOT" "$MANIFEST_MD5"; then
            echo "  the seal: passes the bench check ($SEAL_MANIFEST, head ${SEAL_HEAD:0:7}, pnut-ts $SEAL_PNUT)"
        else
            echo "  the seal: a real run would REFUSE it: $SEAL_WHY"
        fi
    fi
    exit 0
fi

# ---------------------------------------------------------------------------------------------
# Real run: pins first
# ---------------------------------------------------------------------------------------------
if [ -n "$SEAL_MANIFEST" ]; then
    # Nothing is compiled: the compiler that matters is the one that built the seal.
    [ -f "$SEAL_MANIFEST" ] && SEAL_MANIFEST="$(cd "$(dirname "$SEAL_MANIFEST")" && pwd)/$(basename "$SEAL_MANIFEST")"
    seal_bench_check "$SEAL_MANIFEST" "$ROOT" "$MANIFEST_MD5" || refuse "the seal cannot be run here: $SEAL_WHY"
    ver="${SEAL_PNUT#v}"
    [ "$ver" = "$PINNED_PNUT" ] || refuse "the seal was built by pnut-ts $SEAL_PNUT; the catalog pins v$PINNED_PNUT"
else
    ver="$(pnut_version)"
    [ "$ver" = "$PINNED_PNUT" ] || refuse "pnut-ts must report v$PINNED_PNUT, found '${ver:-nothing}'"
fi
command -v pnut-term-ts >/dev/null 2>&1 || refuse "pnut-term-ts is not on PATH"
source_state
if [ -n "$SRC_DIRTY" ] && [ "$ALLOW_DIRTY" -ne 1 ]; then
    refuse "the source scope has uncommitted changes, so no SHA names this build (--allow-dirty overrides): $(printf '%s' "$SRC_DIRTY" | head -1)"
fi
[ "$SRC_SHA" != unknown ] || refuse "the source SHA is unknown: provenance cannot be recorded ($SRC_NOTE)"
# The md5 table is the expected md5s of an unsealed visit; a --manifest visit's are its seal's rows, the one owner of
# them (BUILD PINNING), and the table is neither read nor pinned.
if [ -z "$SEAL_MANIFEST" ]; then
    [ -f "$MD5_TABLE" ] || refuse "the expected-md5 table $MD5_TABLE is absent: build it in the container with ./catalog_pass.sh --write-md5-table"
    table_sha="$(md5_table_sha)"
    [ "$table_sha" = "$SRC_SHA" ] || refuse "the md5 table was written for source $table_sha, this tree is $SRC_SHA"
    [ "$(md5_table_dirty)" = 0 ] || refuse "the md5 table $(basename "$MD5_TABLE") was written from a tree with uncommitted changes (its header says dirty=$(md5_table_dirty), not dirty=0): write it again from a clean tree"
    TABLE_PINNED=1
else
    table_sha="not used (--manifest: the expected md5s are the seal's rows)"
    TABLE_PINNED=0
fi
# The judging code: the tools that decide what is written to the card and what a transcript means.
pin_tools "$TABLE_PINNED"
if [ -n "$TOOLS_DIRTY" ] && [ "$ALLOW_DIRTY" -ne 1 ]; then
    refuse "the judging code is not committed and clean, so no commit names what judged this visit (--allow-dirty overrides): $TOOLS_DIRTY"
fi

# The work folder. It is moved when the visit ends (see OUTPUT); nothing earlier is touched until then.
OUT="$(fresh_path "$CATALOG_LOGS/_work-$PSN-$VISIT_TS")"
mkdir -p "$OUT" || refuse "cannot create $OUT"
: > "$OUT/CANARY"
printf 'step\tname\tstatus\trun_test_exit\tseconds\tclock_hz\tlog\tstart_utc\tnote\n' > "$OUT/steps.tsv"
: > "$OUT/cksums.txt"
VISIT_START=$(date +%s)
say "catalog pass: \$$PSN  $E_NAME  ($(now_utc))"
say "  pnut-ts v$ver  source $SRC_SHA ($SRC_NOTE)"
{
    echo "psn=$PSN"; echo "start_utc=$(now_utc)"; echo "pnut_ts=v$ver"; echo "source_sha=$SRC_SHA"; echo "$SRC_NOTE"
    echo "dirty_files=$SRC_DIRTY"; echo "md5_table_source_sha=$table_sha"
    echo "table flags: no_cmd6=$E_NOCMD6 counterfeit=$E_FAKE dummy_crc=$E_DUMMY conditional=$E_COND"
    echo "mode=$([ "$CENSUS_ONLY" -eq 1 ] && echo census-only || echo full)"
    echo "pnut-term-ts: $(pnut-term-ts --version 2>&1 | head -1)"
    printf '%s\n' "$TOOLS_PIN"
    scope_conf_pin
    marker_pin_info
    echo "dirty_tools=$TOOLS_DIRTY"
    echo "catalog_expect_path=$EXPECT$([ -n "${CATALOG_EXPECT:-}" ] && echo ' (set by CATALOG_EXPECT)')"
    echo "catalog_cards_dir=$CARDS_DIR$([ -n "${CATALOG_CARDS_DIR:-}" ] && echo ' (set by CATALOG_CARDS_DIR)')"
    echo "format_card_defs=$(format_card_defs)"
    if [ -n "$SEAL_MANIFEST" ]; then
        echo "seal_manifest=$SEAL_MANIFEST md5=$(_seal_md5 "$SEAL_MANIFEST") head=$SEAL_HEAD scope=$SEAL_SCOPE pnut=$SEAL_PNUT made=$SEAL_MADE"
    fi
} > "$OUT/build.txt"
[ -z "$SRC_DIRTY" ] || record_canary 0 "DIRTY-SOURCE: the visit was made on a tree with uncommitted changes in the source scope$([ -z "$SEAL_MANIFEST" ] && echo ", and built from it")"
[ -z "$TOOLS_DIRTY" ] || record_canary 0 "DIRTY-TOOLS: the judging code is not clean and committed: $TOOLS_DIRTY"
[ -z "${CATALOG_EXPECT:-}" ] || record_canary 0 "OVERRIDE: CATALOG_EXPECT replaces the expectation table with $EXPECT"
[ -z "${CATALOG_CARDS_DIR:-}" ] || record_canary 0 "OVERRIDE: CATALOG_CARDS_DIR replaces the card-state directory with $CARDS_DIR"

# The checkers and the tables the visit reads from here on are copies of what was pinned, in a tools/ and src/ tree of
# their own so each finds the other where it expects to.
PIN_DIR="$OUT/pinned"
pin_copy() {   # pin_copy <pinned path> <copy>: the copy, which must hash as the pin
    local want got
    want="$(pinned_hash "$1")"
    cp "$1" "$2" || return 1
    got="$(git -C "$ROOT" hash-object "$2" 2>/dev/null)"
    [ -n "$want" ] && [ "$got" = "$want" ]
}
mkdir -p "$PIN_DIR/tools" "$PIN_DIR/src/regression-tests" || refuse "cannot create $PIN_DIR"
pin_copy "$TOOLS/catalog_generate.py" "$PIN_DIR/tools/catalog_generate.py" || refuse "the pinned copy of catalog_generate.py is not the file that was pinned"
pin_copy "$TOOLS/card_gate.py" "$PIN_DIR/tools/card_gate.py" || refuse "the pinned copy of card_gate.py is not the file that was pinned"
pin_copy "$TOOLS/catalog_labels.py" "$PIN_DIR/tools/catalog_labels.py" || refuse "the pinned copy of catalog_labels.py is not the file that was pinned"
pin_copy "$EXPECT" "$PIN_DIR/tools/catalog_expect.json" || refuse "the pinned copy of $(basename "$EXPECT") is not the file that was pinned"
pin_copy "$CARDS_TABLE" "$PIN_DIR/src/regression-tests/isp_rt_cards.spin2" || refuse "the pinned copy of isp_rt_cards.spin2 is not the file that was pinned"
if [ "$TABLE_PINNED" -eq 1 ]; then
    pin_copy "$MD5_TABLE" "$PIN_DIR/tools/catalog_md5_expected.md" || refuse "the pinned copy of $(basename "$MD5_TABLE") is not the file that was pinned"
    # the md5s every step expects are read from the pinned table, after it is held again to what was checked before the pins
    MD5_TABLE="$PIN_DIR/tools/catalog_md5_expected.md"
    [ "$(md5_table_sha)" = "$table_sha" ] && [ "$(md5_table_dirty)" = 0 ] || refuse "the pinned md5 table is not the one whose source SHA and dirty=0 were checked"
fi
GEN="$PIN_DIR/tools/catalog_generate.py"
GATE="$PIN_DIR/tools/card_gate.py"
LABELS_PY="$PIN_DIR/tools/catalog_labels.py"
EXPECT_RUN="$PIN_DIR/tools/catalog_expect.json"
CARDS_TABLE="$PIN_DIR/src/regression-tests/isp_rt_cards.spin2"
# the expectation the visit acts on is the pinned one, and its refusals are made again from it
load_expect_vars "$EXPECT_RUN"
expect_refusals

if [ -n "$SEAL_MANIFEST" ]; then
    seal_all "$OUT" "$BUILD_KEYS"
    [ -z "$BUILD_FAIL" ] || refuse "the seal cannot supply the visit:$BUILD_FAIL"
else
    build_all "$OUT" "$BUILD_KEYS"
    [ -z "$BUILD_FAIL" ] || refuse "build failed:$BUILD_FAIL"
fi
printf 'key\tbinary\tmd5\texpected\n' > "$OUT/md5.tsv"
MD5_BAD=""
for k in $TABLE_KEYS; do
    if [ "$TABLE_PINNED" -eq 1 ]; then
        b="$(prog_bin "$k")"; have="$(built_md5 "$k")"; want="$(md5_table_get "$b")"
        eval "WANT_$k=\$want"
        printf '%s\t%s\t%s\t%s\n' "$k" "$b" "$have" "${want:-none}" >> "$OUT/md5.tsv"
        [ "$have" = "$want" ] || MD5_BAD="$MD5_BAD $k(${have} vs ${want:-no entry})"
    else
        # the seal's row is the expected md5: seal_all held the binary on disk to it
        want="$(built_md5 "$k")"
        eval "WANT_$k=\$want"
        printf '%s\t%s\t%s\t%s\n' "$k" "$(sealed_bin "$k")" "$want" "the seal's row" >> "$OUT/md5.tsv"
    fi
done
[ -z "$MD5_BAD" ] || refuse "binary md5 differs from the expected table:$MD5_BAD"
# The formatter's bench build is this card's own: every format step is pinned to the md5 of this pre-flight build, from
# the same source (its SHA is the table's, and without --allow-dirty its scope clean) and with the same defines. The
# thirteen binaries above, equal to the container's table, show the toolchain here builds the same bytes.
WANT_format="$(built_md5 format)"
[ -n "$WANT_format" ] || refuse "the formatter's bench build printed no md5"
# The high-speed benchmark is the second build of the benchmark's source: the md5 table names binaries by path and holds
# the default-speed build's row, so this one's expected md5 is the visit's own pre-flight build's (a seal's row, when sealed).
WANT_benchmark_hs="$(built_md5 benchmark_hs)"
[ -n "$WANT_benchmark_hs" ] || refuse "the high-speed benchmark's build printed no md5"
if [ -n "$SEAL_MANIFEST" ]; then
    printf '%s\t%s\t%s\t%s\n' benchmark_hs "$(sealed_bin benchmark_hs)" "$WANT_benchmark_hs" "the seal's row (-D HIGH_SPEED)" >> "$OUT/md5.tsv"
else
    printf '%s\t%s\t%s\t%s\n' benchmark_hs "$(prog_bin benchmark_hs)" "$WANT_benchmark_hs" "this visit's build (-D HIGH_SPEED; the path is the default-speed benchmark's)" >> "$OUT/md5.tsv"
fi
if [ -n "$SEAL_MANIFEST" ]; then
    printf '%s\t%s\t%s\t%s\n' format "$(sealed_bin format)" "$WANT_format" "the seal's row for this card ($(format_card_defs))" >> "$OUT/md5.tsv"
    say "  every binary is the seal's ($SEAL_MANIFEST, head ${SEAL_HEAD:0:7}); nothing is compiled; each step's expected md5 is its sealed row's, the formatter's this card's (each step is run_test.sh --download-only with --expect-md5)"
else
    printf '%s\t%s\t%s\t%s\n' format "$(prog_bin format)" "$WANT_format" "this visit's build ($(format_card_defs))" >> "$OUT/md5.tsv"
    say "  every binary built once by run_test.sh --build-only; md5s match the table, the formatter's is this card's own build (each step passes --expect-md5)"
fi
# The driver methods each program depends on, derived from this tree's sources (DRIVER PATHS OF EACH FIELD). A tree whose
# labels cannot be derived still seats the card: the fields are recorded unlabelled and the visit says so (a CANARY).
if [ -n "$SEAL_MANIFEST" ]; then
    # a sealed visit reads the labels the seal was made with (labels.tsv beside its manifest) and refuses one without them
    [ -s "$(dirname "$SEAL_MANIFEST")/labels.tsv" ] || refuse "the seal has no labels.tsv beside its manifest: seal again with --seal"
    cp "$(dirname "$SEAL_MANIFEST")/labels.tsv" "$OUT/labels.tsv" || refuse "cannot copy the seal's labels.tsv"
    for k in $BUILD_KEYS; do
        grep -q "^$k	" "$OUT/labels.tsv" || refuse "the seal's labels.tsv has no line for the program $k"
    done
    say "  driver labels read from the seal ($(grep -c . "$OUT/labels.tsv") programs, labels.tsv)"
else
    derive_labels "$OUT/labels.tsv" || refuse "the driver methods each field depends on cannot be derived: $LABELS_WHY"
    say "  driver labels derived for $(grep -c . "$OUT/labels.tsv") programs (labels.tsv)"
fi
echo "labels_tool=catalog_labels.py hash=$(pinned_hash "$TOOLS/catalog_labels.py")" >> "$OUT/build.txt"

# ---------------------------------------------------------------------------------------------
# Running one step
# ---------------------------------------------------------------------------------------------
STEP_EXIT=0; STEP_LOG=""; STEP_SECS=0; STEP_FACTS=""; STEP_CONSOLE=""; FORMAT_REFUSAL=""; FORMAT_REFUSAL_ID=""
FORMAT_REFUSAL_SAME=""   # card_gate.py --same-as's exit for a refusal's transcript: 0 step 1's CID, 1 another, 2 not judged
GATE_READ_FAILED=3       # card_gate.py --step1's exit for an identify whose read failed (READ-FAILED): the card's side
GATE_LINE=""             # the card gate's line for the identify whole_answer last judged
BLOCKED_WHY="the writes are blocked"     # what blocked them, the note of every writing step skipped for it
WEDGED_WHY="the card stopped answering"  # why the remaining steps are skipped, the note of every step skipped for it
INFRA=0; WEDGED=0; WRITES_BLOCKED=0; NEEDS_REFORMAT=0; REFORMAT_N=0; RECOVER_N=0; SKIPPED_FAIL=0
GATED=0         # 1 only straight after an identify that passed the write gate: the next run_step clears it
COLD_LOG=""; CENSUS_LOG=""; COLD_PSN=""
BENCH_GREEN=" "   # the benchmark steps (3h, 5b) whose run exited 0 and which benchmark_judge passed: only their figures are recorded

add_step_row() {   # add_step_row <id> <name> <status> <exit> <secs> <clock> <log> <start> <note>
    printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$1" "$2" "$3" "$4" "$5" "$6" "$7" "$8" "$9" >> "$OUT/steps.tsv"
}

skip_step() {   # skip_step <id> <name> <reason> <canary 0|1>
    say "  [step $1] $2 SKIPPED: $3"
    add_step_row "$1" "$2" skipped "" "" "" "" "$(now_utc)" "$3"
    if [ "$4" -eq 1 ]; then     # a skip by failure, not by scope: the visit must say it did not put the card through every step
        record_canary "$1" "skipped: $3"
        SKIPPED_FAIL=$((SKIPPED_FAIL + 1))
    fi
}

# The files the tree runs for every step (run_test.sh and what it sources) must still be the ones pinned, and under
# --manifest the manifest must still be the md5 the sheet gives (run_test.sh reads its rows again at every step).
live_pins_unchanged() {   # live_pins_unchanged <id>: 0 when they are; else a CANARY and INFRA
    local f want got changed=""
    for f in "$TOOLS/run_test.sh" "$TOOLS/lib_verdict.sh" "$TOOLS/lib_baton.sh" "$TOOLS/lib_seal.sh"; do
        want="$(pinned_hash "$f")"
        got="$(git -C "$ROOT" hash-object "$f" 2>/dev/null)"
        [ -n "$want" ] && [ "$got" = "$want" ] || changed="$changed $(basename "$f")"
    done
    if [ -n "$SEAL_MANIFEST" ] && [ "$(_seal_md5 "$SEAL_MANIFEST")" != "$MANIFEST_MD5" ]; then
        changed="$changed $(basename "$SEAL_MANIFEST")"
    fi
    [ -n "$changed" ] || return 0
    record_canary "$1" "JUDGING-CODE-CHANGED:$changed changed since the visit pinned it: step $1 is not run and the visit stops"
    INFRA=1
    return 1
}

# A transcript is accepted only when it is this step's: not byte-identical to an earlier step's (a log of another run,
# copied again) and carrying the program's own CLOCK line (every program the visit runs prints one first: the
# instruments "CLOCK: <Hz>", the suites and the benchmark "* CLOCK: clkfreq=<Hz>", the formatter "CLOCK: <Hz>"). A transcript that fails
# is a harness fault: INFRA, the visit stops before the next write.
transcript_identity() {   # transcript_identity <id> <program key>: reads STEP_LOG
    local id="$1" key="${2:-}" sum earlier failure clockre='CLOCK: *(clkfreq=)?[0-9]' clockwhat="CLOCK: <Hz>"
    [ -n "$STEP_LOG" ] || return 0
    sum="$(cksum < "$STEP_LOG" | tr ' ' '_')"
    earlier="$(awk -v s="$sum" '$2 == s { print $1; exit }' "$OUT/cksums.txt" 2>/dev/null)"
    echo "$id $sum" >> "$OUT/cksums.txt"
    if [ -n "$earlier" ]; then
        record_canary "$id" "TRANSCRIPT-IDENTITY: this transcript is byte-identical to step $earlier's: it is not this step's own log. The visit stops."
        INFRA=1
        return 0
    fi
    # The benchmark prints its CLOCK line first, in the suites' form ("* CLOCK: clkfreq=<Hz> RT_CLKFREQ=<Hz>"), before it
    # touches the card: one that hangs before its CATALOG-CARD line is still this program's transcript.
    if ! grep -aqE "$clockre" "$STEP_LOG"; then
        if [ "$STEP_EXIT" -eq "$RV_EXIT_NO_DOWNLOAD" ] && [ "$(rv_exit2_cause "$STEP_LOG")" = download-incomplete ]; then
            # no program ran: the exit is 2 and the terminal never reported the download complete (judged on the cleaned text,
            # the raw log is not reliably greppable), so the transcript holds no CLOCK line
            _rv_clean "$STEP_LOG"
            failure="$(printf '%s\n' "$RV_CLEAN_TEXT" | grep -a 'Download failed' | head -1)"
            record_canary "$id" "NO-DOWNLOAD: the log shows no completed download${failure:+ ($failure)} after $STEP_CALLS call(s) of run_test.sh (exit $STEP_EXIT), so the program never ran and the transcript has no CLOCK line: the binary did not reach the P2 and this step wrote nothing. The visit stops."
        else
            record_canary "$id" "TRANSCRIPT-IDENTITY: the transcript has no CLOCK line ($clockwhat), which every program of the visit prints first: it is not proven to be this program's. The visit stops."
        fi
        INFRA=1
    fi
    return 0
}

# Every transcript is compared with step 1's (card_gate.py --same-as, which fails closed). A transcript that says it did
# its job -- an identify that answers, a format that reports FORMAT SUCCESSFUL, a census that exited 0 -- must name the
# card by a REG-CID equal to the cold identify's. Any transcript that names another card (another CID, or a printed
# serial number that is not the cold CID's) stops the visit, and so does a damaged CID line. A transcript that prints no
# REG-CID line where it need not (a suite, the load arm, the capacity check, a hang, a format that failed) is not the
# same card by default: the write gate before it named the card, and the next gate finds a swap before the next write.
# (A formatter's refusal is compared in run_step and recorded with the refusal.)
identity_against_cold() {   # identity_against_cold <id> <program key>
    local id="$1" key="$2" must=0 out rc
    [ -n "$STEP_LOG" ] && [ -n "$COLD_LOG" ] || return 0
    case "$STEP_EXIT" in
        "$RV_EXIT_PASS"|"$RV_EXIT_TIMEOUT"|"$RV_EXIT_TERMINAL_ANOMALY"|"$RV_EXIT_NOT_PASSED") ;;
        *) return 0 ;;          # every other exit stops the visit in post_step, which names it
    esac
    case "$key" in
        identify) [ "$(fact_of answers "$STEP_FACTS")" != 1 ] || must=1 ;;
        # the bench build prints the CID before it writes; a format whose failure lay on the card's side may have stopped
        # before it (the card did not initialize), and one that hung may too: the next write gate names the card
        format)   [ "$STEP_EXIT" -eq "$RV_EXIT_TIMEOUT" ] || [ "$(fact_of format_ok "$STEP_FACTS")" != 1 ] || must=1 ;;
        census)   [ "$STEP_EXIT" -ne "$RV_EXIT_PASS" ] || must=1 ;;
    esac
    out="$(gate_cmd "$STEP_LOG" --same-as "$COLD_LOG" --require-cid 2>&1)"; rc=$?
    [ "$rc" -ne 0 ] || return 0
    if [ "$rc" -eq 2 ] && [ "$must" -eq 0 ] && ! grep -aq 'REG-CID:' "$STEP_LOG"; then
        return 0                # names no card, and need not: the write gates around it name the card
    fi
    if [ "$rc" -eq 1 ]; then
        record_canary "$id" "IDENTITY-CHANGED: ${out:-the card gate printed nothing} (exit $rc). The visit stops before the next write."
    else
        record_canary "$id" "IDENTITY-UNKNOWN: ${out:-the card gate printed nothing} (exit $rc): this transcript must name the card of step 1 and does not. The visit stops before the next write."
    fi
    INFRA=1
    return 0
}

# format_refusal <log>: the reason word of the formatter's "FORMAT-REFUSED reason=<word>" line, empty when it has none.
# The line is read as catalog_generate.read_lines reads one: its pnut-term-ts timestamp, its CogN prefix and the
# surrounding blanks removed.
format_refusal() {
    sed -E 's/^\[[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:.]+\][[:space:]]?//; s/^\.?Cog[0-7][[:space:]]+//; s/^[[:space:]]+//' "$1" 2>/dev/null \
        | tr -d '\r' | sed -n 's/^FORMAT-REFUSED reason=\([^[:space:]]*\).*/\1/p' | head -1
}
# format_refusal_is_misread <word>: 0 when the formatter's reason word is a card-table rule that refuses a CID it cannot
# trust rather than a card: bad-crc (byte 15 fails the CRC-7 or end bit) and degenerate (a manufacturer ID of $00 or
# $FF, what a floating line reads). Every other word -- unread, never-format-row, never-format-psn, near-miss,
# bad-table, wrong-card, or one this script does not know -- is not. Such a word is a misread only when the CID the
# formatter refused differs from step 1's (FORMAT_REFUSAL_SAME 1), which do_format checks: the card gate permitted
# step 1's CID, so a refusal of that same CID is the host gate and the formatter's table disagreeing, not a misread.
format_refusal_is_misread() {
    case "$1" in
        bad-crc|degenerate) return 0 ;;
    esac
    return 1
}
# format_refusal_is_table_word <word>: 0 when the formatter's reason word is one of the card table's own rules: the two
# of format_refusal_is_misread and never-format-row, never-format-psn, near-miss and bad-table. A refusal by any of them
# of step 1's own CID (FORMAT_REFUSAL_SAME 0), which the card gate permitted, is the host gate and the formatter's table
# disagreeing; only the first two can also be a misread of another CID.
format_refusal_is_table_word() {
    case "$1" in
        bad-crc|degenerate|never-format-row|never-format-psn|near-miss|bad-table) return 0 ;;
    esac
    return 1
}
# format_permitted <log>: the serial numbers of the formatter's "FORMAT-PERMITTED expect=$XXXX_XXXX" lines, as eight
# hex digits, one per line, each once (empty when it printed none). Read as format_refusal reads its line.
format_permitted() {
    sed -E 's/^\[[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:.]+\][[:space:]]?//; s/^\.?Cog[0-7][[:space:]]+//; s/^[[:space:]]+//' "$1" 2>/dev/null \
        | tr -d '\r' | sed -n 's/^FORMAT-PERMITTED expect=\$\([0-9A-F]\{4\}\)_\([0-9A-F]\{4\}\)[[:space:]]*$/\1\2/p' | sort -u
}
# format_reached_card <log>: 0 when the formatter's transcript shows it read the card (a REG-CID or CID-READ line) or
# says FORMAT SUCCESSFUL: its guard ran, so it printed FORMAT-PERMITTED or FORMAT-REFUSED. A formatter that could not
# initialize the card prints neither and stops before the guard.
format_reached_card() {
    grep -aqE 'REG-CID:|CID-READ:|FORMAT SUCCESSFUL' "$1" 2>/dev/null
}

run_step() {   # run_step <id> <name> <program key> <timeout>
    local id="$1" name="$2" key="$3" tmo="$4" src dargs d console callout t0 start logpath want clock out
    GATED=0
    STEP_CALLS=0
    STEP_EXIT=-1; STEP_LOG=""; STEP_FACTS=""; STEP_SECS=0; STEP_CONSOLE=""; FORMAT_REFUSAL=""; FORMAT_REFUSAL_ID=""
    FORMAT_REFUSAL_SAME=""
    if ! live_pins_unchanged "$id"; then
        add_step_row "$id" "$name" not-run "" "" "" "" "$(now_utc)" "the judging code changed during the visit"
        return 0
    fi
    src="$(prog_src "$key")"; dargs=""
    for d in $(prog_defs "$key"); do dargs="$dargs -D $d"; done
    console="$OUT/$id-$name.console"; STEP_CONSOLE="$console"
    start="$(now_utc)"; t0=$(date +%s)
    want="$(want_md5 "$key")"
    # A writing step's last check before its run_test.sh call: the never-format marker files are hashed again, so a
    # marker added after the write gate's own check refuses the card before this write. Inside the call, its compile
    # and md5 check still come before its download, and a change made there is first seen at the next check.
    case "$WRITE_KEYS" in
        *" $key "*)
            out="$(markers_changed)"
            if [ -n "$out" ]; then
                add_step_row "$id" "$name" not-run "" "" "" "" "$start" "a never-format marker file changed during the visit"
                record_canary "$id" "MARKER-FILE-CHANGED: $out changed since the visit recorded it in build.txt, found straight before step $id's run_test.sh call: what marks a card never-format is not the file on record. Step $id is not run, and nothing more is written."
                finish $EX_REFUSED "REFUSED: a never-format marker file changed during the visit ($out); step $id was not run and nothing more was written"
            fi ;;
    esac
    # The call is made again, before the step's row is added, only when the board was not up: exit 2, and a log that says
    # no P2 was found and holds no completed download (board_not_up). Nothing reached the card, so the call is the same.
    # Each call is captured on its own and judged by its own output and log, then appended to the step's console.
    : > "$console"
    callout="$console.call"
    while :; do
        STEP_CALLS=$((STEP_CALLS + 1))
        if [ -n "$SEAL_MANIFEST" ]; then
            # The sealed binary, downloaded with nothing compiled; run_test.sh refuses it (exit 6, nothing downloaded) when
            # the seal fails its bench check, or the binary is not its row's md5 or not the md5 this visit expects.
            say "  [step $id] $name: run_test.sh --download-only $(sealed_bin "$key") --expect-md5 ${want:-none} --manifest-md5 $MANIFEST_MD5 -t $tmo"
            "$TOOLS/run_test.sh" --download-only "$(sealed_bin "$key")" --expect-md5 "${want:-none}" --manifest-md5 "$MANIFEST_MD5" -t "$tmo" > "$callout" 2>&1
            STEP_EXIT=$?
        else
            say "  [step $id] $name: run_test.sh $src -t $tmo$dargs --expect-md5 ${want:-none}"
            # run_test.sh builds the program itself and refuses (exit 2, nothing downloaded) when its build is not the
            # table's: the binary that reaches the card is the one the table names.
            # shellcheck disable=SC2086
            "$TOOLS/run_test.sh" "$ROOT/$src" -t "$tmo" $dargs --expect-md5 "${want:-none}" > "$callout" 2>&1
            STEP_EXIT=$?
        fi
        cat "$callout" >> "$console"
        logpath="$(console_log_path "$callout")"
        { [ "$STEP_EXIT" -eq "$RV_EXIT_NO_DOWNLOAD" ] && board_not_up "$logpath"; } || break
        [ "$STEP_CALLS" -le "$BOARD_RETRIES" ] || break
        say "  [step $id] $name: no P2 was found and no download began (call $STEP_CALLS of at most $((BOARD_RETRIES + 1))): nothing reached the card; the same call again in ${BOARD_PAUSE}s"
        sleep "$BOARD_PAUSE"
    done
    rm -f "$callout"
    STEP_SECS=$(( $(date +%s) - t0 ))
    if [ "$STEP_EXIT" -eq "$RV_EXIT_REFUSED" ]; then
        # The seal refused the binary: nothing reached the card. Its log is the REFUSED record, kept beside the step's
        # console, and never read as a transcript.
        [ -n "$logpath" ] && [ -f "$logpath" ] && cp "$logpath" "$OUT/$id-$name.refused.log"
        record_canary "$id" "BINARY-REFUSED: $(grep -a 'REFUSED:' "$console" | tail -1 | strip_ansi | sed 's/^ *//')"
        INFRA=1
        logpath=""
    fi
    if [ -n "$logpath" ] && [ -f "$logpath" ]; then
        cp "$logpath" "$OUT/$id-$name.log" && STEP_LOG="$OUT/$id-$name.log"
    fi
    if [ -n "$STEP_LOG" ]; then
        if py_checked "$id" facts --step "$id" --log "$STEP_LOG"; then
            STEP_FACTS="$PY_OUT"
        else
            case "$SUITE_KEYS" in
                *" $key "*) ;;          # a suite's facts fill steps.tsv's note only; check-step judges it
                *)
                    # what is done next is decided from these facts: a checker that cannot give them is never read as
                    # a card that does not answer
                    record_canary "$id" "CHECKER-FAULT: the facts of the $name transcript could not be read, and they decide what is done next. The visit stops."
                    INFRA=1 ;;
            esac
        fi
    fi
    clock="$(fact_of clock_hz "$STEP_FACTS")"
    add_step_row "$id" "$name" ran "$STEP_EXIT" "$STEP_SECS" "${clock:-n/a}" "${STEP_LOG:+$(basename "$STEP_LOG")}" "$start" \
        "failed=$(fact_of failed "$STEP_FACTS") not_run=$(fact_of not_run "$STEP_FACTS")"
    say "  [step $id] $name: exit $STEP_EXIT in ${STEP_SECS}s, clock ${clock:-n/a}"
    transcript_identity "$id" "$key"
    if [ "$id" != 1 ] && [ "$(fact_of psn_invalid "$STEP_FACTS")" = 1 ]; then
        record_canary "$id" "PSN-INVALID: the transcript prints a serial number that is not exactly 8 hex digits. The visit stops before the next write."
        INFRA=1
    fi
    [ "$key" != format ] || [ -z "$STEP_LOG" ] || FORMAT_REFUSAL="$(format_refusal "$STEP_LOG")"
    if [ -n "$FORMAT_REFUSAL" ]; then
        # the formatter refused the card by the CID it read (another card's, one the card table refuses, or one it could
        # not read: none at all, or a stuck line's), so that CID is expected not to pass: the comparison is recorded with
        # the refusal, and its exit tells do_format whether the CID refused is step 1's own, never a harness fault
        out="$(gate_cmd "$STEP_LOG" --same-as "$COLD_LOG" --require-cid 2>&1)"
        FORMAT_REFUSAL_SAME=$?
        FORMAT_REFUSAL_ID="$out"
    elif [ "$INFRA" -eq 0 ]; then
        identity_against_cold "$id" "$key"
    fi
    # An unsealed step's own build that is not the expected md5 (exit 2). A sealed binary refused is exit 6, recorded
    # above as BINARY-REFUSED.
    if [ "$STEP_EXIT" -eq "$RV_EXIT_NO_DOWNLOAD" ] && grep -aq 'REFUSED: built binary md5' "$console" 2>/dev/null; then
        record_canary "$id" "BINARY-MD5-MISMATCH: run_test.sh refused its own build of $(prog_bin "$key") before the download: $(grep -a 'REFUSED: built binary md5' "$console" | tail -1 | strip_ansi)"
        INFRA=1
    fi
}

# Exit codes that are the harness failing, never the card's answer: compile failed (1), exit 2 (the binary never
# reached the P2, --expect-md5 refused it, or the program started and did not reach END_SESSION, when it may have
# written), the seal refusing a binary (6: nothing downloaded), run_test.sh's usage error (64).
step_is_infra() {
    case "$STEP_EXIT" in
        "$RV_EXIT_COMPILE"|"$RV_EXIT_NO_DOWNLOAD"|"$RV_EXIT_REFUSED"|"$RV_EXIT_USAGE") return 0 ;;
    esac
    return 1
}
infra_text() {   # what an infrastructure exit means, with run_test.sh's own cause line for an exit 2
    local cause
    case "$STEP_EXIT" in
        "$RV_EXIT_COMPILE") echo "run_test.sh exit 1: the compile failed" ;;
        "$RV_EXIT_REFUSED") echo "run_test.sh exit 6: the seal refused the binary before the download ($(grep -a 'REFUSED:' "$STEP_CONSOLE" 2>/dev/null | tail -1 | strip_ansi | sed 's/^ *//'))" ;;
        "$RV_EXIT_USAGE") echo "run_test.sh exit 64: a usage error" ;;
        "$RV_EXIT_NO_DOWNLOAD")
            cause="$(grep -a 'EXIT 2 CAUSE:' "$STEP_CONSOLE" 2>/dev/null | tail -1 | strip_ansi | sed 's/^ *//')"
            echo "run_test.sh exit 2: the binary never reached the P2, --expect-md5 refused it, or the program started and did not reach END_SESSION and may have written (${cause:-no EXIT 2 CAUSE line})" ;;
        *) echo "run_test.sh exit $STEP_EXIT" ;;
    esac
}

# post_step <id> <writing 0|1> <recover 0|1> <suite 0|1> <vehicle 0|1>
# vehicle 1 is a step whose own transcript says whether it did its job (the formatter's FORMAT SUCCESSFUL): run_test.sh's
# exit 5 over such a transcript is the vehicle's scan, not a canary, when the transcript says the job was done.
post_step() {
    local id="$1" writing="$2" recover="$3" suite="$4" vehicle="${5:-0}"
    [ "$INFRA" -eq 0 ] || return 0       # a transcript already refused as the wrong one is not read further, and no recovery runs on it
    if step_is_infra; then
        record_canary "$id" "INFRASTRUCTURE: $(infra_text): the visit stops"
        INFRA=1
        return
    fi
    if [ -n "$STEP_LOG" ]; then
        # the load arm (5) and the capacity check (6b) are judged against the census (the capacity claim is checked
        # against the census's card); every other step against the cold identify where it has one
        if { [ "$id" = 5 ] || [ "$id" = 6b ]; } && [ -n "$CENSUS_LOG" ]; then
            py_checked "$id" check-step --psn "$PSN" --step "$id" --log "$STEP_LOG" --exit "$STEP_EXIT" --expect "$EXPECT_RUN" \
                --census-log "$CENSUS_LOG" && take_lines "$PY_OUT"
        elif [ -n "$COLD_LOG" ]; then
            py_checked "$id" check-step --psn "$PSN" --step "$id" --log "$STEP_LOG" --exit "$STEP_EXIT" --expect "$EXPECT_RUN" \
                --cold-log "$COLD_LOG" && take_lines "$PY_OUT"
        else
            py_checked "$id" check-step --psn "$PSN" --step "$id" --log "$STEP_LOG" --exit "$STEP_EXIT" --expect "$EXPECT_RUN" \
                && take_lines "$PY_OUT"
        fi
    else
        record_canary "$id" "no transcript was kept (run_test.sh exit $STEP_EXIT)"
    fi
    case "$STEP_EXIT" in
        "$RV_EXIT_PASS") ;;
        "$RV_EXIT_TIMEOUT")
            record_canary "$id" "run_test.sh exit 3: timeout or silence stop; the hang signature is in the transcript"
            [ "$recover" -ne 1 ] || recover_after_timeout "$id" ;;
        "$RV_EXIT_TERMINAL_ANOMALY"|"$RV_EXIT_NOT_PASSED")
            if [ "$suite" -eq 1 ]; then
                :
            elif [ "$vehicle" -eq 1 ] && [ "$STEP_EXIT" -eq "$RV_EXIT_NOT_PASSED" ] && [ "$(fact_of format_ok "$STEP_FACTS")" = 1 ]; then
                say "  [step $id] run_test.sh exit 5 over a transcript that says FORMAT SUCCESSFUL: the vehicle's scan, not a canary"
            else
                record_canary "$id" "run_test.sh exit $STEP_EXIT (ran, did not pass cleanly)"
            fi
            [ "$writing" -ne 1 ] || NEEDS_REFORMAT=1 ;;
        *)
            # an exit lib_verdict.sh does not define (a killed run, a missing interpreter): what the step did to the card is unknown
            record_canary "$id" "INFRASTRUCTURE: run_test.sh exit $STEP_EXIT is not one lib_verdict.sh defines: the visit stops"
            INFRA=1 ;;
    esac
}

# whole_answer <id> <what>: after an identify's run_step and post_step, 0 when it meets the write gate: run_test.sh exit 0,
# answers=1, the printed PSN the visit's, card_gate.py --step1 --expect-psn permitting the CID (a whole identify: answers,
# every read status on its ID-READ line 0 (vbr=skipped allowed) and no CID-READ line, 'instrument ok', STOP status 0 with
# crc_on_after_stop=0, mid_match=1, no truncated line), its CID step 1's (card_gate.py --same-as --require-cid), and the
# never-format marker files the ones build.txt recorded. Sets GATED=1.
# 1: an identify that is not an answer blocks every later write (the card is recorded as not answering); one whose card
# the gate refuses or that is not step 1's card stops the visit (30); a marker file that changed refuses it (20).
# 2: READ-FAILED, an identify that answers and is the card of step 1 as far as it shows, but one of whose reads failed
# (the gate's exit 3; GATE_LINE holds its line). That is the card's side failing, not a refusal of the card: it clears
# no write, and the caller decides what follows. The printed-PSN and same-card checks still stop the visit (30) for a
# READ-FAILED identify that names another card. A failed CID read is never this: SD_card_identify prints answers=1
# only with the CID's L1 line, so such an identify is one that does not answer.
# The identify after a hang runs this too, before it is known whether a write follows: a changed marker file ends the
# visit 20 there, after a whole answer or a READ-FAILED one, in a --census-only visit and in one whose writes are blocked
# as well.
whole_answer() {
    local id="$1" what="$2" out rc seen
    GATE_LINE=""
    [ "$INFRA" -eq 0 ] || return 1
    if [ "$STEP_EXIT" -ne "$RV_EXIT_PASS" ] || [ "$(fact_of answers "$STEP_FACTS")" != 1 ]; then
        WEDGED=1; WRITES_BLOCKED=1
        record_canary "$id" "the card does not answer $what (run_test.sh exit $STEP_EXIT, answers=$(fact_of answers "$STEP_FACTS"); only exit 0 with answers=1 is an answer): nothing more is written; the next swap is this card's power cycle"
        return 1
    fi
    seen="$(fact_of psn "$STEP_FACTS")"
    if [ "$seen" != "$PSN" ]; then
        record_canary "$id" "CARD-GATE: $what prints serial number '$seen', not \$$PSN. Nothing more is written."
        INFRA=1
        return 1
    fi
    # the gate's exit 3 (READ-FAILED) is the card's side failing, not a refusal: it is judged below, once the identify
    # is shown to be step 1's card
    out="$(gate_cmd "$STEP_LOG" --step1 --expect-psn "$PSN" --table "$CARDS_TABLE" 2>&1)"; rc=$?
    if [ "$rc" -ne 0 ] && [ "$rc" -ne "$GATE_READ_FAILED" ]; then
        record_canary "$id" "CARD-GATE: ${out:-the card gate printed nothing}. Nothing more is written."
        INFRA=1
        return 1
    fi
    GATE_LINE="$out"
    if ! out="$(gate_cmd "$STEP_LOG" --same-as "$COLD_LOG" --require-cid 2>&1)"; then
        record_canary "$id" "IDENTITY-CHANGED: ${out:-the card gate printed nothing}. Nothing more is written."
        INFRA=1
        return 1
    fi
    # the never-format marker files must still be the ones build.txt recorded: a marker added since refuses the write
    out="$(markers_changed)"
    if [ -n "$out" ]; then
        record_canary "$id" "MARKER-FILE-CHANGED: $out changed since the visit recorded it in build.txt: what marks a card never-format is not the file on record. Nothing more is written."
        finish $EX_REFUSED "REFUSED: a never-format marker file changed during the visit ($out); nothing more was written"
    fi
    [ "$rc" -ne "$GATE_READ_FAILED" ] || return 2
    GATED=1
    return 0
}

# write_gate <step id>: the identify and the whole card gate before a step that writes, unless the identify that
# immediately precedes it was one (GATED). 0 = the write may run. A READ-FAILED identify (a card that answers but one
# of whose reads failed) is a card that answers but misbehaves, which plan section 4.1 (exit 3's row) and section 8
# give the same end as one that does not recover: the write is not run, the card's remaining steps are skipped and
# recorded, and the next swap is its power cycle (WEDGED: exit 10).
write_gate() {
    local gid="pre-$1" rc     # not rf* or 2-*: the generator reads those ids as formatter steps
    [ "$GATED" -eq 0 ] || return 0
    say "  [step $gid] identify before step $1 writes: the card must be the one of step 1, whole"
    run_step "$gid" "identify-before-$1" identify "$IDENTIFY_TIMEOUT"
    post_step "$gid" 0 0 0 0
    whole_answer "$gid" "the identify before step $1"; rc=$?
    [ "$rc" -eq 2 ] || return "$rc"
    WEDGED=1; WRITES_BLOCKED=1
    WEDGED_WHY="a read of the card failed at the identify before step $1 (READ-FAILED)"
    record_canary "$gid" "READ-FAILED: ${GATE_LINE:-the card gate printed nothing}. The card answers, but a read failed: step $1 is not run and nothing more is written; the card's remaining steps are skipped and recorded, and the next swap is its power cycle (plan section 4.1, exit 3's row, and section 8: exit 10)"
    return 1
}

recover_after_timeout() {   # the identify is the software recovery (it initialises the card afresh)
    local after="$1" id rc
    RECOVER_N=$((RECOVER_N + 1)); id="R$RECOVER_N"
    say "  [step $id] identify after the timeout in step $after"
    run_step "$id" identify-after-$after identify "$IDENTIFY_TIMEOUT"
    post_step "$id" 0 0 0 0          # its own exit is classified as every step's: 1, 2, 64 and undefined codes stop the visit
    # this identify is the gate of the reformat that follows it. A READ-FAILED one answers, so where a reformat follows
    # the hang, plan section 4.1's exit-3 row (the card answers: the hang is recorded, the card is reformatted and the
    # pass goes on) still applies, but this identify clears no write: the reformat gets a write gate of its own, which
    # ends the card's seating (exit 10) if a read fails there too. Where no reformat follows (a --census-only visit, or
    # writes already blocked), it ends as a write gate's READ-FAILED does: the card's remaining steps are skipped and
    # recorded, and the next swap is its power cycle (exit 10)
    whole_answer "$id" "after the hang in step $after (the identify initialised the card afresh)"; rc=$?
    [ "$rc" -eq 0 ] || [ "$rc" -eq 2 ] || return 0
    if [ "$rc" -eq 2 ] && { [ "$CENSUS_ONLY" -eq 1 ] || [ "$WRITES_BLOCKED" -eq 1 ]; }; then
        WEDGED=1; WRITES_BLOCKED=1
        WEDGED_WHY="a read of the card failed at the identify after the hang in step $after (READ-FAILED)"
        record_canary "$id" "READ-FAILED: ${GATE_LINE:-the card gate printed nothing}. The card answers after the hang in step $after, but a read failed, and no reformat follows ($([ "$CENSUS_ONLY" -eq 1 ] && echo 'a --census-only visit writes nothing' || echo 'the writes are blocked')): nothing more is written; the card's remaining steps are skipped and recorded, and the next swap is its power cycle (plan section 4.1, exit 3's row, and section 8: exit 10)"
        return 0
    fi
    if [ "$rc" -eq 2 ]; then
        record_canary "$id" "READ-FAILED: ${GATE_LINE:-the card gate printed nothing}. The card answers after the hang in step $after, but a read failed: this identify clears no write, so the reformat that follows the hang waits on a write gate of its own"
    fi
    if [ "$CENSUS_ONLY" -eq 1 ]; then
        say "  [step $id] the card answers after the hang; a --census-only visit writes nothing, so no reformat"
        return 0
    fi
    if [ "$WRITES_BLOCKED" -eq 1 ]; then
        say "  [step $id] the card answers after the hang; the writes are blocked, so no reformat"
        return 0
    fi
    say "  [step $id] the card answers: the hang is recorded; reformatting and going on"
    do_format "rf-after-$after" reformat-after-hang
}

do_format() {   # do_format <id> <name>: sets FORMAT_OK. Every attempt, a retry included, passes the write gate first.
    local id="$1" name="$2" attempt=1 sid permitted first="" said
    FORMAT_OK=0
    while [ "$attempt" -le 2 ]; do
        sid="$id"; [ "$attempt" -eq 1 ] || sid="$id-retry"
        write_gate "$sid" || return 0
        run_step "$sid" "$name" format "$REFORMAT_TIMEOUT"
        post_step "$sid" 1 0 0 1
        if [ -n "$FORMAT_REFUSAL" ] && format_refusal_is_table_word "$FORMAT_REFUSAL" && [ "$FORMAT_REFUSAL_SAME" = 0 ]; then
            # the CID refused by one of the card table's rules is step 1's own, which the card gate permitted (and the
            # write gate before this format permitted again): the host gate and the formatter's card table disagree on
            # whether this card may be written. That is never a misread, and no retry can settle it.
            record_canary "$sid" "GATE-DISAGREEMENT: FORMAT-REFUSED reason=$FORMAT_REFUSAL: card_gate.py permitted this card's CID and the formatter's card table refused that same CID (${FORMAT_REFUSAL_ID:-no comparison printed}): the host gate and the target gate disagree on whether the card may be written. Nothing was written by this format, it is not retried, and nothing more is written."
            [ "$INFRA" -eq 0 ] || return 0
            finish $EX_REFUSED "REFUSED: the card gate and the formatter's card table disagree on \$$PSN (reason=$FORMAT_REFUSAL); nothing more was written"
        fi
        if [ -n "$FORMAT_REFUSAL" ] && format_refusal_is_misread "$FORMAT_REFUSAL" && [ "$FORMAT_REFUSAL_SAME" = 1 ]; then
            # the bench build refused a CID that is not step 1's and fails its CRC-7 or reads a floating line's
            # manufacturer ID: nothing was written by this attempt, and the CID it refused is a misread, so it is the
            # retry of a format whose failure lay on the card's side
            if [ "$INFRA" -ne 0 ]; then
                said=", and it is not retried: the visit stops (this step's other CANARY says why)"
            elif [ "$attempt" -eq 1 ]; then
                said=", and it is retried once behind its own write gate"
            elif [ "$first" = misread ]; then
                said=", a second time"
            else
                said=" by this attempt; $first"
            fi
            record_canary "$sid" "FORMAT-REFUSED reason=$FORMAT_REFUSAL: the formatter read a CID it could not trust and refused it before its first write; nothing was written to the card$said${FORMAT_REFUSAL_ID:+ ($FORMAT_REFUSAL_ID)}"
            [ "$INFRA" -eq 0 ] || return 0
            first=misread
            attempt=$((attempt + 1))
            continue
        fi
        if [ -n "$FORMAT_REFUSAL" ] && format_refusal_is_misread "$FORMAT_REFUSAL"; then
            # the CID refused cannot be compared with step 1's (no REG-CID line, a damaged one, or two): neither a
            # misread nor a disagreement is shown, so it is ended as every refusal that is not retried is
            record_canary "$sid" "FORMAT-REFUSED reason=$FORMAT_REFUSAL: the CID the formatter refused cannot be compared with step 1's (${FORMAT_REFUSAL_ID:-no comparison printed}), so it is not shown to be a misread"
        fi
        if [ -n "$FORMAT_REFUSAL" ]; then
            # the bench build refused before its first write: nothing was written, and no retry can change its answer
            WRITES_BLOCKED=1
            if [ "$id" = 2 ]; then
                BLOCKED_WHY="the formatter refused the card (FORMAT-REFUSED reason=$FORMAT_REFUSAL), so no volume was written"
            else
                # a reformat: step 2's volume was written and the steps since have written into it
                BLOCKED_WHY="the formatter refused the card (FORMAT-REFUSED reason=$FORMAT_REFUSAL), so the reformat wrote nothing and the volume the steps before it left is not clean"
            fi
            record_canary "$sid" "FORMAT-REFUSED reason=$FORMAT_REFUSAL: the formatter refused the card before its first write; nothing was written to the card, and it is not retried${FORMAT_REFUSAL_ID:+ ($FORMAT_REFUSAL_ID)}"
            [ "$INFRA" -eq 0 ] || return 0
            case "$FORMAT_REFUSAL" in
                unread) return 0 ;;     # the card's CID could not be read: the writes are blocked, the visit goes on read-only
                *) finish $EX_REFUSED "REFUSED: the formatter refused the card (reason=$FORMAT_REFUSAL); nothing more was written" ;;
            esac
        fi
        [ "$INFRA" -eq 0 ] || return 0
        # the bench build names the card it let through by its FORMAT-PERMITTED line: a transcript that shows the
        # formatter read the card and lacks that line for this PSN is not proven to come from a build with the guard
        if [ -n "$STEP_LOG" ] && format_reached_card "$STEP_LOG"; then
            permitted="$(format_permitted "$STEP_LOG" | tr '\n' ' ' | sed 's/ $//')"
            if [ "$permitted" != "$PSN" ]; then
                WRITES_BLOCKED=1
                BLOCKED_WHY="the formatter's transcript does not show its write guard for \$$PSN (no FORMAT-PERMITTED line for it)"
                record_canary "$sid" "FORMAT-UNGUARDED: the formatter read the card and printed $([ -n "$permitted" ] && echo "FORMAT-PERMITTED for $permitted" || echo "no FORMAT-PERMITTED line"), not one for \$$PSN: the transcript does not show the bench build's write guard, so nothing more is written"
                return 0
            fi
        fi
        if [ "$(fact_of format_ok "$STEP_FACTS")" = 1 ] && rv_vehicle_completed "$STEP_EXIT"; then
            FORMAT_OK=1; NEEDS_REFORMAT=0
            return 0
        fi
        # a format whose failure lay on the card's side: what the retry's records say of it is what its transcript shows
        if [ "$STEP_EXIT" -eq "$RV_EXIT_TIMEOUT" ]; then
            first="the first attempt was a format that hung, and it may have written"
        elif [ -z "$STEP_LOG" ]; then
            first="the first attempt was a format that failed and kept no transcript, so whether it wrote is not known"
        elif format_reached_card "$STEP_LOG"; then
            first="the first attempt was a format that read the card and then failed on the card's side, and it may have written"
        else
            first="the first attempt was a format that could not initialize the card and stopped before its write guard, so it wrote nothing"
        fi
        attempt=$((attempt + 1))
    done
    WRITES_BLOCKED=1
    BLOCKED_WHY="the volume is unknown (the formatter failed twice)"
    record_canary "$id" "the formatter failed twice: the volume is unknown, so the writing steps are skipped"
}

maybe_reformat() {   # before a writing step: put a clean volume back if a red or a hang left it unclean
    [ "$NEEDS_REFORMAT" -eq 1 ] || return 0
    REFORMAT_N=$((REFORMAT_N + 1))
    say "  reformatting before the next writing step ($1)"
    do_format "rf$REFORMAT_N" "reformat-$1"
}

# bench_norm <log>: the transcript's lines as catalog_generate.read_lines reads them (the pnut-term-ts timestamp, the CogN
# prefix and the surrounding blanks removed).
bench_norm() {
    sed -E 's/^\[[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:.]+\][[:space:]]?//; s/^\.?Cog[0-7][[:space:]]+//; s/^[[:space:]]+//' "$1" 2>/dev/null | tr -d '\r'
}
# benchmark_judge <id> <program key> <transcript>: what a benchmark run that ended run_test.sh exit 0 must also show
# (catalog_generate.py judges no benchmark step; an ERROR: line, which includes a raw region the program could not
# restore, also leaves the volume unclean: the next writing step reformats): at least one CATALOG-ROW; every row stamped with this build's arm (std for
# the default-speed build, hs_ok for the -D HIGH_SPEED build: hs_declined and hs_failed are the card's answer, a CANARY,
# never a high-speed measurement) and with the SPI clock that arm means (every arm=std row's spi_hz at most 25 MHz, every
# arm=hs_ok row's above it: an arm label alone cannot say which clock a row ran at); no "ERROR:" line (a transfer that was
# not whole; the high-speed negotiation's own failure line is judged as the arm's, not as a transfer) and no
# CATALOG-ROWS-WITHHELD line; no "TIER SKIPPED:" line; at least one raw_write and one file_write row (the builds here are
# never -D READ_ONLY); no "NO FAT32 VOLUME" line; and a CATALOG-CARD line that names the card of the visit (another
# card's stops the visit; none at all is a CANARY, the run having printed its CLOCK line and stopped before it named the
# card). The run is a CANARY, never the seating's end, except the wrong card. Returns 0 when it recorded no CANARY (the
# figures are the card's), 1 when it did (they are withheld from fields.tsv).
SPI_STD_CEILING_HZ=25000000     # the standard-speed clock's ceiling: the SD default-speed bus is 25 MHz, high speed is above it
benchmark_judge() {
    local id="$1" key="$2" log="$3" want=std rows bad errs hserrs seen skipped op n spibad red=0
    [ -n "$log" ] && [ -f "$log" ] || return 1          # post_step recorded the missing transcript
    [ "$key" != benchmark_hs ] || want=hs_ok
    rows="$(bench_norm "$log" | grep -c '^CATALOG-ROW:')"
    bad="$(bench_norm "$log" | grep '^CATALOG-ROW:' | grep -vc " arm=$want[[:space:]]*\$")"
    errs="$(bench_norm "$log" | grep '^ERROR: ' | grep -vc '^ERROR: HIGH-SPEED NEGOTIATION FAILED')"
    hserrs="$(bench_norm "$log" | grep -c '^ERROR: HIGH-SPEED NEGOTIATION FAILED')"
    seen="$(bench_norm "$log" | sed -n 's/^CATALOG-CARD: .*psn=\$\([0-9A-Fa-f_]*\).*/\1/p' | head -1 | tr -d '_' | tr 'a-f' 'A-F')"
    if [ -z "$seen" ]; then
        record_canary "$id" "BENCHMARK: the transcript has no CATALOG-CARD line naming a serial number: no row can be placed on a card"
        red=1
    elif [ "$seen" != "$PSN" ]; then
        record_canary "$id" "CARD-GATE: the benchmark's CATALOG-CARD names serial number '$seen', not \$$PSN. The visit stops."
        INFRA=1
        return 1
    fi
    [ "${rows:-0}" -gt 0 ] || { record_canary "$id" "BENCHMARK: no CATALOG-ROW line: nothing was measured"; red=1; }
    if [ "${bad:-0}" -ne 0 ]; then
        record_canary "$id" "BENCHMARK-ARM: $bad of $rows CATALOG-ROW line(s) are not arm=$want$([ "$want" = hs_ok ] && echo ': the high-speed arm did not negotiate (arm=hs_declined or hs_failed), so those rows are standard-speed measurements')"
        red=1
    fi
    # the clock each arm's rows ran at: a row with no spi_hz= counts against its arm
    spibad="$(bench_norm "$log" | awk -v ceil="$SPI_STD_CEILING_HZ" '
        /^CATALOG-ROW:/ {
            arm = ""; hz = ""
            for (i = 1; i <= NF; i++) {
                if ($i ~ /^arm=/) arm = substr($i, 5)
                if ($i ~ /^spi_hz=/) hz = substr($i, 8)
            }
            if (arm == "std" && !(hz != "" && hz + 0 <= ceil)) std++
            if (arm == "hs_ok" && !(hz != "" && hz + 0 > ceil)) hs++
        }
        END { printf "%d %d", std + 0, hs + 0 }')"
    if [ "${spibad%% *}" -ne 0 ]; then
        record_canary "$id" "BENCHMARK-SPEED: ${spibad%% *} arm=std CATALOG-ROW line(s) have no spi_hz or one above $SPI_STD_CEILING_HZ Hz: a standard-speed row ran at a clock above the standard one (a high-speed mode that outlived the negotiation), so it is not a standard-speed measurement"
        red=1
    fi
    if [ "${spibad##* }" -ne 0 ]; then
        record_canary "$id" "BENCHMARK-SPEED: ${spibad##* } arm=hs_ok CATALOG-ROW line(s) have no spi_hz or one at or below $SPI_STD_CEILING_HZ Hz: a row stamped as a high-speed measurement did not run at a high-speed clock"
        red=1
    fi
    if [ "${errs:-0}" -ne 0 ]; then
        record_canary "$id" "BENCHMARK: $errs ERROR: line(s): a transfer that was not whole has no row, or the raw region was not restored; the card is reformatted before the next writing step"
        NEEDS_REFORMAT=1
        red=1
    fi
    if [ "${hserrs:-0}" -ne 0 ]; then
        # the program's own line for a CMD6 negotiation that ended in an I/O error, not a decline: it transferred nothing, and
        # the arm ran at standard speed (its rows are stamped arm=hs_failed, counted above). Nothing was written by the
        # negotiation, so unlike an ERROR: line of a transfer it forces no reformat (NEEDS_REFORMAT stays as it was).
        record_canary "$id" "BENCHMARK-HS: the high-speed negotiation failed with an error, which is not the card declining it (HIGH-SPEED NEGOTIATION FAILED): this arm ran at standard speed and its rows are not high-speed measurements"
        red=1
    fi
    # a tier the program should run and did not (no raw region, PERFTEST.BIN present, a region past the card's end)
    skipped="$(bench_norm "$log" | grep -c '^TIER SKIPPED: ')"
    if [ "${skipped:-0}" -ne 0 ]; then
        record_canary "$id" "BENCHMARK-TIER: $skipped TIER SKIPPED: line(s): a tier the benchmark should run did not run: $(bench_norm "$log" | grep '^TIER SKIPPED: ' | head -1 | cut -c1-160)"
        red=1
    fi
    # this runner builds the benchmark without -D READ_ONLY, so the write rows must exist
    for op in raw_write file_write; do
        n="$(bench_norm "$log" | grep '^CATALOG-ROW:' | grep -c " op=$op ")"
        [ "${n:-0}" -gt 0 ] || { record_canary "$id" "BENCHMARK-TIER: no op=$op CATALOG-ROW line: the write tier did not produce a figure"; red=1; }
    done
    if bench_norm "$log" | grep -q '^CATALOG-ROWS-WITHHELD'; then
        record_canary "$id" "BENCHMARK: the benchmark withheld its rows (CATALOG-ROWS-WITHHELD): the card could not be identified"
        red=1
    fi
    if bench_norm "$log" | grep -q 'NO FAT32 VOLUME'; then
        record_canary "$id" "BENCHMARK: no FAT32 volume after the format: the file-level rows were skipped"
        red=1
    fi
    return "$red"
}

# writing_step <id> <name> <program key> <timeout> <suite 0|1>: a reformat when one is due, the write gate, then the
# step. 1 when the step did not run (it is recorded as skipped).
writing_step() {
    local id="$1" name="$2" key="$3" tmo="$4" suite="$5" own_log own_exit
    if [ "$WEDGED" -eq 1 ]; then skip_step "$id" "$name" "$WEDGED_WHY" 1; return 1; fi
    if [ "$WRITES_BLOCKED" -eq 1 ]; then skip_step "$id" "$name" "$BLOCKED_WHY" 1; return 1; fi
    maybe_reformat "before-$name"
    stop_if_infra
    if [ "$WEDGED" -eq 1 ]; then skip_step "$id" "$name" "$WEDGED_WHY" 1; return 1; fi
    if [ "$WRITES_BLOCKED" -eq 1 ]; then skip_step "$id" "$name" "$BLOCKED_WHY" 1; return 1; fi
    if ! write_gate "$id"; then
        stop_if_infra
        skip_step "$id" "$name" "$WEDGED_WHY" 1
        return 1
    fi
    run_step "$id" "$name" "$key" "$tmo"
    own_log="$STEP_LOG"; own_exit="$STEP_EXIT"      # post_step's recovery identify replaces both
    post_step "$id" 1 1 "$suite" 0
    case "$BENCH_KEYS" in
        *" $key "*)
            # only a run that exited 0, was not refused as another's, passed the judge and drew no CANARY of the checker
            # (the clock it ran at) records its figures
            if [ "$own_exit" -eq "$RV_EXIT_PASS" ] && [ "$INFRA" -eq 0 ] && benchmark_judge "$id" "$key" "$own_log" \
                && ! grep -q "^CANARY: [^ ]* step $id:" "$OUT/CANARY" 2>/dev/null; then
                BENCH_GREEN="$BENCH_GREEN$id "
            fi ;;
    esac
    stop_if_infra
    return 0
}

# ---------------------------------------------------------------------------------------------
# The field table: which program (or programs, a field whose step runs two takes the union) each recorded field's step
# runs. The driver methods the field depends on are derived from those programs' sources (derive_labels, DRIVER PATHS OF
# EACH FIELD); nothing here lists a method. A new field is one line.
# ---------------------------------------------------------------------------------------------
# field_table: one line per driver-dependent field: <field>|<step id>|<program keys>. A card's own facts are not in it.
field_table() {
    cat <<'EOF'
init_replies.cold|1|identify
init_replies.closing|7|identify
canary.crc_validation|3a|crc_validation
canary.register|3b|register
canary.multiblock|3c|multiblock
canary.raw_sector|3d|raw_sector
canary.mount|3e|mount
lifecycle.outcome|3f|lifecycle
speed.outcome|3g|speed
benchmark.figures|3h|benchmark
hs.class|4|census
hs.load_arm|5|hs_load
benchmark_hs.figures|5b|benchmark_hs
error_injection.outcome|6|error_injection
capacity.outcome|6b|capacity
EOF
}
# step_keys <step id>: the program keys of the field recorded at that step (a CANARY names a step, and takes its field's
# programs); gate identifies (pre-<step>, R<n>) run the identify, the formatter's steps the formatter, and step 0 (the
# runner's own pins and overrides) runs none.
step_keys() {
    case "$1" in
        0) echo ""; return 0 ;;
        pre-*|R[0-9]*) echo "identify"; return 0 ;;
        2|rf*|2-*) echo "format"; return 0 ;;
    esac
    field_table | awk -F'|' -v s="$1" '$2 == s { print $3; exit }'
}
# labelled_methods <program keys>: the union of those programs' derived methods, each once, sorted without case, comma
# separated. Empty for no program. When the visit derived no labels, or a key has none, the answer is UNLABELLED and says why.
labelled_methods() {
    local out
    [ -n "$1" ] || { echo ""; return 0; }
    if [ ! -s "$OUT/labels.tsv" ]; then echo "UNLABELLED: the driver labels were not derived for this visit (see the LABELS CANARY)"; return 0; fi
    out="$(awk -F'\t' -v keys=" $1 " 'index(keys, " " $1 " ") > 0 { n = split($2, a, ","); for (i = 1; i <= n; i++) if (a[i] != "") print a[i] }' "$OUT/labels.tsv" \
        | LC_ALL=C sort -u -f | paste -s -d, -)"
    if [ -z "$out" ]; then echo "UNLABELLED: no derived methods for program(s) $1"; else echo "$out"; fi
}
step_value() {   # step_value <id>: what steps.tsv says the step did: status, run_test.sh exit and the note
    awk -F'\t' -v s="$1" '$1 == s { v = $3 " exit=" ($4 == "" ? "-" : $4) ($9 == "" ? "" : " " $9) } END { print (v == "" ? "not reached" : v) }' "$OUT/steps.tsv" 2>/dev/null
}
step_logfile() {   # step_logfile <id>: the folder's transcript of the step, empty when it has none
    local name
    name="$(awk -F'\t' -v s="$1" '$1 == s && $7 != "" { n = $7 } END { print n }' "$OUT/steps.tsv" 2>/dev/null)"
    [ -n "$name" ] && [ -f "$OUT/$name" ] && echo "$OUT/$name"
}
benchmark_figures() {   # benchmark_figures <log>: rows=<n> arms=<set> and op:bytes:kbps for every CATALOG-ROW
    bench_norm "$1" | awk '
        /^CATALOG-ROW:/ {
            n++; op = ""; by = ""; kb = ""; arm = ""
            for (i = 1; i <= NF; i++) {
                if ($i ~ /^op=/) op = substr($i, 4)
                if ($i ~ /^bytes=/) by = substr($i, 7)
                if ($i ~ /^kbps=/) kb = substr($i, 6)
                if ($i ~ /^arm=/) arm = substr($i, 5)
            }
            figs = figs (figs == "" ? "" : ",") op ":" by ":" kb
            if (index(" " arms " ", " " arm " ") == 0) arms = arms (arms == "" ? "" : "+") arm
        }
        END { printf "rows=%d arms=%s %s", n, (arms == "" ? "none" : arms), figs }'
}
# emit_field_labels: fields.tsv beside the visit's other records: each driver-dependent field the seating recorded, its
# value, and the driver methods it depends on. Best effort: a failure here never changes how the visit ends.
emit_field_labels() {
    local f step keys value log ex out="$OUT/fields.tsv" cs
    [ -f "$OUT/steps.tsv" ] || return 0
    printf 'field\tstep\tvalue\tdriver_paths\n' > "$out" || return 0
    printf 'card.identity (CID CSD SCR OCR SD-Status capacity counterfeit)\t1\tsee the step 1 and step 4 transcripts\t-\n' >> "$out"
    field_table | while IFS='|' read -r f step keys; do
        value="$(step_value "$step")"
        log="$(step_logfile "$step")"
        case "$f" in
            init_replies.*) [ -z "$log" ] || value="$value; $(bench_norm "$log" | sed -n 's/^.*\(init replies: .*\)$/\1/p' | head -1)" ;;
            benchmark*.figures)
                # the figures of a run the judge did not pass are withheld: a red run's numbers are never read as the card's
                if [ -z "$log" ]; then :
                elif case "$BENCH_GREEN" in *" $step "*) true ;; *) false ;; esac; then value="$value; $(benchmark_figures "$log")"
                else
                    ex="$(awk -F'\t' -v s="$step" '$1 == s && $3 == "ran" { e = $4 } END { print e }' "$OUT/steps.tsv" 2>/dev/null)"
                    if [ -n "$ex" ] && [ "$ex" != 0 ]; then value="$value; figures WITHHELD: the run exited $ex, so it was not judged"
                    else value="$value; figures WITHHELD: the run exited 0 and the judge (or the clock check) did not pass step $step"
                    fi
                fi ;;
            hs.class) value="$value; hs_verified=${HS_VERIFIED:-0}" ;;
        esac
        printf '%s\t%s\t%s\t%s\n' "$f" "$step" "$value" "$(labelled_methods "$keys")" >> "$out"
    done
    # a CANARY names the step it was found at: it takes that step's programs' methods
    if [ -s "$OUT/CANARY" ]; then
        sed -n 's/^CANARY: [^ ]* step \([^:]*\):.*$/\1/p' "$OUT/CANARY" | sort -u | while IFS= read -r cs; do
            printf 'canary@%s\t%s\t%s CANARY line(s)\t%s\n' "$cs" "$cs" "$(grep -c "^CANARY: [^ ]* step $cs:" "$OUT/CANARY")" \
                "$(labelled_methods "$(step_keys "$cs")")" >> "$out"
        done
    fi
    return 0
}

finish() {   # finish <exit code> <message>: the visit's end is recorded and its folder moved to where its end belongs
    local code="$1"
    say "$2"
    # the driver paths of every field the visit recorded (a visit that ended before step 1 passed recorded none)
    [ "$VISIT_KIND" = refused ] || emit_field_labels 2>/dev/null || true
    say "visit time $(( $(date +%s) - VISIT_START )) s; CANARY lines: $(count_lines '^CANARY:' "$OUT/CANARY"); PREMISE-INVALID: $(count_lines '^PREMISE-INVALID:' "$OUT/PREMISE-INVALID")"
    # the folder is placed first, so that the exit the records name is the one the script exits with
    if ! place_folder "$code"; then
        say "catalog_pass.sh: the visit folder could not be moved to where a visit that ends $code belongs: it is left at $OUT"
        record_end "$EX_INFRA" "STOPPED: the visit ended $code ($2) and its folder could not be moved to where that end belongs"
        exit $EX_INFRA
    fi
    record_end "$code" "$2"
    say "folder: $OUT"
    exit "$code"
}
# census_ended_clean: 0 when the census step just run ended clean (run_test.sh exit 0, 'instrument ok', answers=1),
# read from STEP_EXIT and STEP_FACTS before post_step replaces them; else 1 with CENSUS_WHY naming what was not.
CENSUS_WHY=""
census_ended_clean() {
    local instr answers
    instr="$(fact_of instrument "$STEP_FACTS")"; answers="$(fact_of answers "$STEP_FACTS")"
    CENSUS_WHY="run_test.sh exit $STEP_EXIT, instrument ${instr:-absent}, answers=${answers:-absent}"
    [ "$STEP_EXIT" -eq "$RV_EXIT_PASS" ] && [ "$instr" = ok ] && [ "$answers" = 1 ]
}
stop_if_infra() { [ "$INFRA" -eq 0 ] || finish $EX_INFRA "STOPPED: infrastructure fault; the visit stops (see CANARY). Card \$$PSN is in an unknown state."; }

# ---------------------------------------------------------------------------------------------
# The seating
# ---------------------------------------------------------------------------------------------
# --- step 1: cold identify and the identity check -----------------------------------------
run_step 1 identify-cold identify "$IDENTIFY_TIMEOUT"
COLD_LOG="$STEP_LOG"
post_step 1 0 0 0 0
stop_if_infra
step1_skips() {   # step1_skips <why>: every later step is recorded as not run
    local s
    for s in 2 3b 3d 3e 3f 3g 3h 4 5 5b 6b 3c 3a 6 7; do add_step_row "$s" "" skipped "" "" "" "" "$(now_utc)" "$1"; done
}
cold_psn="$(fact_of psn "$STEP_FACTS")"
# READ-FAILED at step 1: an identify that answers (run_test.sh exit 0, answers=1) but one of whose reads failed (an
# ID-READ status of scr, csd, sdstatus, sector0 or vbr that is not 0; vbr=skipped allowed: card_gate.py --step1 exits
# 3). It is the card's side failing, never a refusal of the card: plan section 8 (a card that does not answer at step 1)
# and section 4.1 (exit 3's row) end it the same way: nothing is written, the remaining steps are skipped and recorded,
# and a power cycle and one retry are owed (exit 10). A failed CID read (a CID-READ line, cid not 0) is that too, but
# SD_card_identify prints answers=1 only with the CID's L1 line, so it ends at NO ANSWER below, with the same exit.
step1_read_failed() {   # step1_read_failed <the card gate's line>
    step1_skips "a read of the card failed at the cold identify (READ-FAILED)"
    record_canary 1 "READ-FAILED: ${1:-the card gate printed nothing}. The card answers, but a read failed: nothing was written, the seating stops, and a power cycle and one retry are Stephen's (plan section 8, and section 4.1's exit-3 row: exit 10)"
    finish $EX_WEDGED "STOPPED: a read of the card failed at step 1 (READ-FAILED); nothing was written"
}
# NO ANSWER: a hang (exit 3), an identify that says answers=0, or one with no serial number. Nothing was written.
if [ "$STEP_EXIT" -eq "$RV_EXIT_TIMEOUT" ] || [ "$(fact_of answers "$STEP_FACTS")" != 1 ] || [ -z "$cold_psn" ]; then
    step1_skips "card did not answer the cold identify"
    record_canary 1 "the card did not answer the cold identify (its init's CMD0 retries included): the seating stops; a power cycle and one retry are Stephen's"
    finish $EX_WEDGED "STOPPED: no answer at step 1"
fi
# AN INSTRUMENT FAULT: the transcript has an answer but the identify did not end clean (run_test.sh exit 4 or 5). Nothing was written.
if [ "$STEP_EXIT" -ne "$RV_EXIT_PASS" ]; then
    step1_skips "the cold identify did not end clean (run_test.sh exit $STEP_EXIT)"
    record_canary 1 "INSTRUMENT FAULT: run_test.sh exit $STEP_EXIT at step 1: the identify did not end clean, so the card is not identified. Nothing was written."
    finish $EX_REFUSED "REFUSED: the cold identify did not end clean (exit $STEP_EXIT); nothing was written"
fi
if [ -n "$(fact_of psn_invalid "$STEP_FACTS")" ]; then
    step1_skips "the cold identify prints a PSN that is not 8 hex digits"
    printed="$(grep -aoE 'SN:\$[0-9A-Fa-f_]+|psn=\$?[0-9A-Fa-f_]+' "$COLD_LOG" | sort -u | tr '\n' ' ' | sed 's/ $//')"
    record_canary 1 "PSN-INVALID: the transcript prints a serial number that is not exactly 8 hex digits (printed: ${printed:-none found}). Nothing was written."
    finish $EX_REFUSED "REFUSED: the serial number the cold identify prints is not a PSN; nothing was written"
fi
if [ "$cold_psn" != "$PSN" ]; then
    step1_skips "wrong card seated"
    record_canary 1 "PSN-MISMATCH: the card says \$$cold_psn, the argument was \$$PSN. Nothing was written."
    finish $EX_REFUSED "REFUSED: wrong card seated (\$$cold_psn, not \$$PSN); nothing was written"
fi
changed_markers="$(markers_changed)"
if [ -n "$changed_markers" ]; then
    step1_skips "a never-format marker file changed during the visit"
    record_canary 1 "MARKER-FILE-CHANGED: $changed_markers changed since the visit recorded it in build.txt: what marks a card never-format is not the file on record. Nothing was written."
    finish $EX_REFUSED "REFUSED: a never-format marker file changed during the visit ($changed_markers); nothing was written"
fi
layer="$(never_format_layer "$cold_psn")"
if [ -n "$layer" ]; then
    step1_skips "never-format card seated"
    record_canary 1 "NEVER-FORMAT: \$$cold_psn is on the never-format list ($layer). Nothing was written."
    finish $EX_REFUSED "REFUSED: \$$cold_psn is never formatted; nothing was written"
fi
# The card gate judges the CID the identify read and joins it to the PSN of this visit: the transcript must be a whole
# identify (--step1: every read status on its ID-READ line 0, vbr=skipped allowed, and no CID-READ line), the CID must
# pass the card table's rules (no never-format row, near miss or floor) and its bytes 9-12 must equal $PSN (not only the
# printed text). A failed read (the gate's exit 3, READ-FAILED) is the card's side failing, not a refusal: it ends 10
# (step1_read_failed above). Any other exit but 0 refuses (20).
gate_out="$(gate_cmd "$COLD_LOG" --step1 --expect-psn "$PSN" --table "$CARDS_TABLE" 2>&1)"; gate_rc=$?
[ "$gate_rc" -ne "$GATE_READ_FAILED" ] || step1_read_failed "$gate_out"
if [ "$gate_rc" -ne 0 ]; then
    step1_skips "the card gate refused the card"
    record_canary 1 "CARD-GATE: ${gate_out:-the card gate printed nothing}. Nothing was written."
    finish $EX_REFUSED "REFUSED: the card gate refuses \$$cold_psn; nothing was written"
fi
COLD_PSN="$cold_psn"
GATED=1                 # step 1 is the write gate of the first format
say "  identity confirmed: \$$cold_psn (${gate_out#card gate: })"
# The card's own SD_SPEC decides whether the driver asks it for high speed (SD_SPEC 0 only: it is not asked); a table
# that says otherwise is stale, and the disagreement is a CANARY, never a silent skip. (Whether the card sends a dummy
# CRC is decided by catalog_generate.py check-step from the cold transcript and the table, not here.)
cold_spec="$(fact_of sd_spec "$STEP_FACTS")"
if [ -n "$cold_spec" ]; then
    card_nocmd6=0; [ "$cold_spec" -ne 0 ] || card_nocmd6=1
    if [ "$E_KNOWN" = 1 ] && [ "$E_NOCMD6" != "$card_nocmd6" ]; then
        record_canary 1 "NO-CMD6 DISAGREEMENT: the expectation table says no_cmd6=$E_NOCMD6, the card's SCR says SD_SPEC $cold_spec: the card's own register is taken"
    fi
    E_NOCMD6="$card_nocmd6"
fi
echo "card flags: no_cmd6=$E_NOCMD6 (the card's SD_SPEC ${cold_spec:-unread}) counterfeit=$E_FAKE conditional=$E_COND" >> "$OUT/build.txt"

if [ "$E_COND" = 1 ] && [ "$CONFIRM_COND" -ne 1 ]; then
    VISIT_KIND=step1-only
    step1_skips "conditional card: cold identify only"
    finish $EX_PARTIAL "PARTIAL: conditional card, cold identify only ($E_COND_SRC); --confirm-conditional runs the whole pass"
fi

# --- --census-only: the census after the identity confirmation, and nothing that writes -----
if [ "$CENSUS_ONLY" -eq 1 ]; then
    VISIT_KIND=census-only
    run_step 4 census census "$CENSUS_TIMEOUT"
    CENSUS_LOG="$STEP_LOG"
    census_clean=0; census_ended_clean && census_clean=1; census_why="$CENSUS_WHY"
    post_step 4 0 1 0 0              # a hang runs the read-only identify; recover_after_timeout writes nothing here
    stop_if_infra
    for s in 2 3b 3d 3e 3f 3g 3h 5 5b 6b 3c 3a 6 7; do add_step_row "$s" "" skipped "" "" "" "" "$(now_utc)" "census-only run"; done
    if [ "$WEDGED" -eq 1 ]; then
        case "$WEDGED_WHY" in
            *READ-FAILED*) finish $EX_WEDGED "STOPPED: the census hung, and $WEDGED_WHY; nothing was written to the card" ;;
        esac
        finish $EX_WEDGED "STOPPED: the census hung and the card does not answer the identify after it; nothing was written to the card"
    fi
    if [ "$census_clean" -ne 1 ]; then
        record_canary 4 "CENSUS INCOMPLETE: the census did not end clean ($census_why): this census-only visit did not do its job"
        finish $EX_BLOCKED "CENSUS INCOMPLETE: the census did not end clean; nothing was written to the card"
    fi
    finish $EX_DONE "DONE: census only; nothing was written to the card"
fi

VISIT_KIND=full

# --- step 2: format -----------------------------------------------------------------------
do_format 2 format
stop_if_infra
if [ "$FORMAT_OK" -ne 1 ]; then
    if [ "$WEDGED" -eq 1 ]; then
        say "  writing steps will be skipped: $WEDGED_WHY"
    else
        say "  writing steps will be skipped: $BLOCKED_WHY"
    fi
fi

# --- step 3: the default-speed canary suites that do not fault the card (3b, 3d, 3e), lifecycle and speed (3f, 3g), the
# benchmark (3h). 3c and 3a run after step 6b (below): their hooks disturb the card on the wire. ---------------------------
# A red or hung suite or benchmark ends its step: it is recorded, the next writing step reformats, and the seating goes on.
for s in $SUITE_LIST; do
    id="${s%%:*}"; rest="${s#*:}"; key="${rest%%:*}"; tmo="${rest#*:}"
    writing_step "$id" "$key" "$key" "$tmo" 1 || true
done
# the benchmark saves and restores the raw region it writes and deletes its file: no reformat follows unless it says it failed
writing_step 3h benchmark benchmark "$BENCH_TIMEOUT" 0 || true

# --- step 4: census (read-only, needs no clean volume) ------------------------------------
HS_VERIFIED=0; CENSUS_SPEC=""; CENSUS_CLEAN=0; census_why=""
if [ "$WEDGED" -eq 1 ]; then
    skip_step 4 census "$WEDGED_WHY" 1
else
    run_step 4 census census "$CENSUS_TIMEOUT"
    CENSUS_LOG="$STEP_LOG"
    # the census's own facts are taken BEFORE post_step: a hang there runs a recovery identify that replaces STEP_FACTS
    HS_VERIFIED="$(fact_of hs_verified "$STEP_FACTS")"; [ -n "$HS_VERIFIED" ] || HS_VERIFIED=0
    CENSUS_SPEC="$(fact_of sd_spec "$STEP_FACTS")"
    if census_ended_clean; then CENSUS_CLEAN=1; else census_why="$CENSUS_WHY"; fi
    post_step 4 0 1 0 0
    stop_if_infra
    if [ -n "$CENSUS_SPEC" ]; then
        if [ -n "$cold_spec" ] && [ "$CENSUS_SPEC" != "$cold_spec" ]; then
            record_canary 4 "SD_SPEC DISAGREEMENT: the cold identify's SCR says SD_SPEC $cold_spec, the census's says $CENSUS_SPEC"
        fi
        # only a census that ended clean sets the card's scope: an SD_SPEC another census prints is recorded above,
        # and step 5 is then judged by the census's end, never skipped by scope on its word
        if [ "$CENSUS_SPEC" -eq 0 ] && [ "$CENSUS_CLEAN" -eq 1 ] && [ "$E_NOCMD6" != 1 ]; then
            E_NOCMD6=1
            echo "card flags after the census: no_cmd6=1 (a census that ended clean says SD_SPEC 0; step 5 is skipped by scope)" >> "$OUT/build.txt"
        fi
    fi
fi

# --- step 5: the high-speed load arm ------------------------------------------------------
if [ "$WEDGED" -eq 1 ]; then
    skip_step 5 hs_load "$WEDGED_WHY" 1
elif [ "$E_NOCMD6" = 1 ]; then
    skip_step 5 hs_load "SD 1.0x card (SD_SPEC 0): no CMD6, class not asked" 0
elif [ "$HS_VERIFIED" -ne 1 ] && [ "$CENSUS_CLEAN" -eq 1 ]; then
    skip_step 5 hs_load "step 4 did not switch and verify high speed" 0
elif [ "$HS_VERIFIED" -ne 1 ]; then
    skip_step 5 hs_load "step 4 did not end clean ($census_why), so whether it switched and verified high speed is not known" 1
elif writing_step 5 hs_load hs_load "$HS_LOAD_TIMEOUT" 0; then
    NEEDS_REFORMAT=1                # the arm leaves the volume marked in use: a reformat always follows
fi

# --- step 5b: the benchmark at high speed, on the cards that switched and verified (step 5's conditions) ------------------
if [ "$WEDGED" -eq 1 ]; then
    skip_step 5b benchmark-hs "$WEDGED_WHY" 1
elif [ "$E_NOCMD6" = 1 ]; then
    skip_step 5b benchmark-hs "SD 1.0x card (SD_SPEC 0): no CMD6, class not asked" 0
elif [ "$HS_VERIFIED" -ne 1 ] && [ "$CENSUS_CLEAN" -eq 1 ]; then
    skip_step 5b benchmark-hs "step 4 did not switch and verify high speed" 0
elif [ "$HS_VERIFIED" -ne 1 ]; then
    skip_step 5b benchmark-hs "step 4 did not end clean ($census_why), so whether it switched and verified high speed is not known" 1
else
    writing_step 5b benchmark-hs benchmark_hs "$BENCH_TIMEOUT" 0 || true
fi

# --- step 6b: capacity check, counterfeits only -------------------------------------------
# It runs before the faulting suites: it destroys the volume, and the reformat before the next writing step (3c) puts a
# clean one back for the suites that follow.
if [ "$E_FAKE" != 1 ]; then
    skip_step 6b capacity "not a counterfeit" 0
elif writing_step 6b capacity capacity "$CAPACITY_TIMEOUT" 0; then
    NEEDS_REFORMAT=1                # destructive: a reformat always follows, before the next writing step
fi

# --- the suites that fault the card, last: 3c (streamer stall), 3a (forced write CRC), 6 (short clock, streamer stall) ---
# A card these lose costs only the steps after them. Each keeps its write gate and its reformat after a red or a hang.
for s in $FAULT_LIST; do
    id="${s%%:*}"; rest="${s#*:}"; key="${rest%%:*}"; tmo="${rest#*:}"
    writing_step "$id" "$key" "$key" "$tmo" 1 || true
done
# --- step 6: error_injection --------------------------------------------------------------
writing_step 6 error_injection error_injection "$T_EI" 1 || true

# --- step 7: closing identify -------------------------------------------------------------
if [ "$WEDGED" -eq 1 ]; then
    skip_step 7 identify-closing "$WEDGED_WHY" 0
else
    run_step 7 identify-closing identify "$IDENTIFY_TIMEOUT"
    post_step 7 0 0 0 0
    stop_if_infra
    # an unanswered closing identify is a card that stopped answering, not a clean end
    if [ "$STEP_EXIT" -eq "$RV_EXIT_TIMEOUT" ] || [ "$(fact_of answers "$STEP_FACTS")" != 1 ]; then
        WEDGED=1
        record_canary 7 "the closing identify did not answer: the card is wedged; the next swap is its power cycle"
    fi
fi

if [ "$WEDGED" -eq 1 ]; then
    finish $EX_WEDGED "DONE WITH SKIPS: $WEDGED_WHY; remaining steps were skipped and recorded"
fi
if [ "$WRITES_BLOCKED" -eq 1 ] || [ "$SKIPPED_FAIL" -gt 0 ]; then
    finish $EX_BLOCKED "NOT PUT THROUGH EVERY STEP: $SKIPPED_FAIL step(s) were skipped by failure, not by scope$([ "$WRITES_BLOCKED" -eq 1 ] && echo '; the writes were blocked'); the card was not put through every step (see steps.tsv and CANARY)"
fi
finish $EX_DONE "DONE: every step ran or was skipped by scope"
}

main "$@"
exit $?
