# Coverage gaps routed to the tier audits

**What this is.** Charter §7.4's proportional rule (Stephen, 2026-11-21): a repair round adds no tests or features, and
a coverage gap an audit finds goes to charter §7.5 step 6's tier audits («#276»). Each gap is listed here when it is
routed, and the tier audit of its file either builds the test, or records with a reason why it is not needed. An item
leaves this list only by one of those two outcomes.

## From the round-6 catalog-file audits (2026-11-21, read at 637256b)

| # | File | Gap | Suggested test |
|---|---|---|---|
| 1 | SD_RT_multiblock_tests.spin2, test 31 | The keep-the-cause rule for a failed CMD18 stop is tested on path 7 only. Path 3 (a short read with no cause whose stop failed) is untested. | A two-sector CMD12-path read with setTestForceStreamerStall() and setTestForceBusyTimeout(1): path 3, E_IO_ERROR, count 0, one CMD12. |
| 2 | SD_RT_multiblock_tests.spin2, test 31 | Path 2 (a data token that did not come, or an error token, on a multi-block read) has no hook that reaches it. | A hook first, then the test. |
| 3 | SD_RT_multiblock_tests.spin2 | The clause that a failed call leaves SU_READ_SECTORS as it was is untested. | mismatchThenStopFails() reads lastStatusUnverified() & SU_READ_SECTORS before and after. |
| 4 | SD_RT_multiblock_tests.spin2, tests 11-14 | No refused write is held to WSC_TOKEN_BUSY or WSC_UNCONFIRMED, so a driver that never reports WSC_UNCONFIRMED passes. | setTestForceWriteStopReply($FE) held to WSC_TOKEN_BUSY; $01 held to WSC_UNCONFIRMED with CS_UNKNOWN and no status check. |
| 5 | SD_RT_raw_sector_tests.spin2 | No check sees an address permutation on a card this driver formatted, because every check, test 21 included, goes through the driver's own argument computation. | An oracle independent of the per-command argument: for example a CMD18 run compared with single CMD17 reads of the same sectors. A design item. |
| 6 | isp_bus_monitor.spin2, launch() 711-724, dropLateLaunch() 987-991 | No apparatus arm reaches the refusal after a second LAUNCH_WAIT_MS while another cog holds the lock, or the msgLateStopped line. | An arm with a second cog holding the launch's lock number. |
| 7 | test_catalog_generate.py, the decoders test | No case for a CCS=1 CSD v1.0 with READ_BL_LEN 8, 9, 11 and 12. | Four decoder cases. |
| 8 | SD_RT_crc_validation_tests.spin2, test 9 | On a card the table does not record as checking, a refused CMD59(0) leaves checking ON and the OFF limb runs on a state it did not set. Its write checks are unaffected. | A premise NOT RUN (card-state) there, as tests 28, 31 and 32 do. |

## From the round-8 audits (2026-11-21, read at 59e8aba)

| # | File | Gap | Suggested test |
|---|---|---|---|
| 9 | SD_RT_crc_validation_tests.spin2, test 25 | Nothing shows that a CMD59(1) refused with a fatal bit and no bit 3 runs no step 5: a driver that ran step 5 there would still end CMD59_REJECT. | A fatal-bit-only forced refusal with setTestForceCtrlR1(…, 2) armed, expecting errCount 1 and CMD59_REJECT. |
| 10 | SD_RT_crc_validation_tests.spin2, test 25 | On a card the table does not record as checking whose unforced probe ends CMD59_REJECT or NO_RESTORE, the whole test is NOT RUN, its fatal-bit and setter limbs included, because a NOT RUN covers a whole test. | Split the limbs that need the real CMD59(0) into their own test. |
| 11 | micro_sd_fat32_fs.spin2, setTestForceCtrlR1() | A refused or unanswered CMD59(0) at step 5 sends no control frame, so an index-2 arming survives into the next mount; nothing reaches that arm (it needs setTestForceR1(CMD59, r1, 2)). | A test of the arm, or a hook disarm at the end of the probe. |

## From the tier-1 batch (2026-11-23, at 41adf63)

| # | File | Gap | Suggested test |
|---|---|---|---|
| 12 | SD_RT_multicog_tests.spin2 (tier 3) | clock_start's old test 29(ii), five cogs contending for the worker while it is idle, left the clock silo because it is a tier-3 test, and no suite holds it now. | Five caller cogs each making a short call against the idle worker in a tight loop; every call answered, none lost, and the worker's wake count consistent. |
| 13 | SD_RT_multihandle_tests.spin2 (tier 3) | file_write's `poolTest()` left the silo (it uses the handle pool), and its raw "nothing created" proof went with it. | The handle-pool exhaustion test with a raw scan proving the refused create wrote no entry. |

## Bench readings (not desk gaps)

- RT_apparatus_busmon check 8.2 assumes nothing holds P58 or P59 at the driven level on the bench socket. Visit 1's
  apparatus run reads it; a failure there is the assumption, not routing.
