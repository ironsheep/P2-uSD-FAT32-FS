# Card Behaviours — what specific cards do that the driver has to account for

**This file owns the list of card-specific behaviours.** A card's own sheet links here for its behaviours rather
than restating them. The per-card index (§3) is the view by card; the swap log (§4) records how often seating a card
we had not run recently showed us something new.

## Why it exists

- **Knowing we handle it.** Each behaviour names the driver or test site that handles it, or the punch-list entry
  that is still open for it.
- **Knowing what a card can do.** A card that shows a behaviour once can show it again in a user's hands, and a new
  card from the same family may share it.
- **A voice of worry.** If every card we seat after a while shows something new, the driver has not met the card
  population yet. §4 keeps that rate in front of us.

## How it is kept

1. **At every bench return**, each observation that is specific to one card or card family is either added here as
   a new behaviour or added to an existing one's "seen on" list. A behaviour starts as `OPEN` and points at its
   punch-list entry until the driver or the tests handle it.
2. **At every bench visit that seats a card which has not run in the last few visits, or ever**, one row is added to
   §4, saying whether the card showed something new. A "no" row counts as much as a "yes" row.
3. **A driver defect first seen on one card is not a card behaviour.** It goes in §2, so it still counts in the swap
   history but nobody reads it as the card's fault.

Status words: `HANDLED` (the driver or the tests account for it, site named), `OPEN` (a punch-list entry is open),
`EXCLUDED` (the card is kept off the bench, reason named), `RECORDED` (seen, and nothing in the driver depends on it).

Sources harvested 2026-11-18 from the card sheets, `CARD-STATE.md`, `src/regression-tests/isp_rt_cards.spin2`, the
punch list and its resolved archives, and the bench run notes and their archives. Line numbers are as of that date.

---

## 1. Card behaviours

| ID | Behaviour | How it shows | Seen on | Status and where it is handled |
|---|---|---|---|---|
| B1 | **CMD23 advertised but refused in SPI mode.** The SCR lists CMD23, and a real CMD23 gets R1 `$04`. Compliant: SPI mode has no CMD23. | `CMD23: not supported in SPI mode`; capabilities bit `$02` clear; `REC SETUP cmd23=0` | violet `$0000_0F14`, Gigastone 8 GB `$0001_B9D5`, red Lexar `$3189_9471`, Silicon Power Elite `$0094_0105` | HANDLED. `probeCmd23()` sends a real CMD23 and sets support only on R1 `$00` (`micro_sd_fat32_fs.spin2:25041-25074`); tests `SD_RT_multiblock_tests`, `SD_RT_crc_validation_tests` against the card table |
| B2 | **CMD23 accepted in SPI mode.** Multi-block reads take the CMD23 path: no CMD12 at the end. | `cmd23=1`; capabilities bit `$02` set | SanDisk Ultra 32 GB `$43694009`, MAX Endurance `$5BFECCD8`, Extreme 64 `$7E650771`, Industrial 16 `$93E9C0A1`, Nintendo Switch `$F79E34F6`, Extreme PRO 64 `$DD1C1144` and 128 `$E05C352B`, WD Purple `$EEBAD6C0`, Sony SR-16UY `$DA00094B` | HANDLED on reads (`readSectors()`, `:22326-22329`, `:22590-22610`). Only the SanDisk Ultra has run the regression. The Industrial 16 is in the card table (entry 11, from 2026-12-02), so the CMD23 test limbs run on it; the others are not, and the limbs are NOT RUN on them |
| B3 | **After a stalled multi-block write, the card stays in the write's data phase.** It answers neither CMD13 nor CMD18 afterwards. | no R1 to CMD13 (`last_cmd13_error=$0000`), fail path 7; recovery read fails | red Lexar `$3189_9471` (recovered by itself later). Not on the Gigastone 8 GB | HANDLED as a reported failure: an expired burst is torn down with nothing more of the block clocked, the card is recovered with `recoverToIdle()` (deselect, 80 clocks, MISO check), and the call returns E_TIMEOUT (`getWriteDiag()` code 10 for a single block; `getLastCMD25FailPath()` 10 for a multi-block write). `recoverToIdle()` does not end the card's data phase, so the card may still be in it at its next select. The stalled-write tests that showed it are removed (the stall is a host spec break); a stalled read's next call is a bench item (punch `STALL-EXPIRY-DESELECT-MID-BLOCK`) |
| B4 | **Misframed CMD13 reply after the same stalled write.** | `last_cmd13_error=$3308` (`$33` is no plausible R1) | Gigastone 8 GB `$0001_B9D5` (before the fix for B3) | HANDLED with B3: a CMD13 reply whose R1 is not `$00` is E_IO_ERROR from `checkCardStatus()`, and no R1 at all is E_TIMEOUT; not seen since |
| B5 | **After refusing a block in a multiple-block write, needs CMD12 (or CMD0) to close the write, as specification §7.3.3.1 says.** It ignores `$FD` as a stop; `$FD`'s low bits start a junk command, and its replies go out of step until that frame ends. The first data command sent before CMD12 or CMD0 fails, and the card is then unreachable until power is cycled. | `$EB` reject; no busy after `$FD`; CMD13 `C2 3F` (`$08` two bits late); then the read fails -1 and init returns -8 | SanDisk Ultra 32 GB `$43694009` (crossings 144–146). Violet survives `$FD`, idle bytes and CMD12 alike | **OPEN**: punch `CMD25-STALL-WEDGES-A-CMD23-CARD`. Measured: CMD12 in place of `$FD` keeps it healthy; an init before the next data command also clears it. Built, not yet measured in the current form: the stop of a block answered `$0B` or `$0D` is CMD12, taken as an R1b command: its R1 is the first byte with bit 7 clear in the 16 after the frame, and its busy is waited out (`stopWriteAfterError()`); a block answered with any other token keeps the `$FD` stop |
| B6 | **Dummy data CRC.** The card sends a placeholder CRC-16 after read blocks; the data itself is good. | warning bit `$04` (`CW_NO_DATA_CRC`) | Lerdisk 1 GB `$0000_01F4`, Cloudisk 2 GB `$0001_9B39` and `$0000_1680` (the latter read `$00` once); suspected on SanDisk SU01G `$006CD5B2` | HANDLED: `probeDataCrc()` (`:22992-23079`) turns read-CRC checking off for that card; `probeSpiCeiling()` drops it to 400 kHz if no rate validates (`CW_SPI_UNVALIDATED`, `:704`). No dummy-CRC card is in the card table |
| B7 | **Left out of step by the P2 Edge's boot flash traffic** on the shared pins, on every start after the first. | mount #2 returns -8 | Lerdisk and Cloudisk (asdfg) cards, Edge socket only | HANDLED: an unconditional CMD12 before CMD0 at init (`:18710`). Partly a host-side cause |
| B8 | **Declines high speed cleanly.** CMD6 is asked and the card says no. | `HS = decline` in `CARD-STATE.md` | 9 cards, every SanDisk among them (MAX Endurance, Extreme 64, Industrial 16, Nintendo Switch, Extreme PRO 64/128, Ultra 32), WD Purple, Chinese #1 | HANDLED: `attemptHighSpeed()` returns FALSE with no error. The card table's high-speed column is a baseline, not the card's CMD6 bytes (punch `CARD-TABLE-HS-COLUMN-NEEDS-RAW-CMD6`) |
| B9 | **Pre-2.0 card: no CMD6 at all.** | SCR `SD_SPEC < 2` | the three asdfg cards | HANDLED: never asked; reported as "no high speed" |
| B10 | **Recovery flush saturates at mount.** The init's flush loop reaches its 65,536-clock bound, about 1.3 s per mount; the card then works. | `flush_extra` 65536+ in `CARD-STATE.md` | MAX Endurance, Extreme 64, Nintendo Switch, PNY 16 GB `$01CD5CF5`, WD Purple, Maxell NCard, Chinese #1, Chinese #2 | **OPEN**, on the release acceptance list (punch, recovery flush). The bound is `RECOVERY_BUSY_TIMEOUT_CLKS` (`:1202`) |
| B11 | **Silent on a read one sector past the end.** No R1 and no error token. | E_TIMEOUT from older builds | Gigastone 8 GB `$0001_B9D5`. Violet refuses at once with an R1 error | HANDLED: the driver refuses a past-end sector before sending it (`:19394`, `:19852`) |
| B12 | **This unit reads but cannot write; multi-block fails; goes busy mid-write.** A unit fault: violet has the same silicon. | CMD24 → -6 → -3 → -8 → power cycle | unmarked Gigastone 64 GB `$0000_0E2F` | EXCLUDED from formatting (seat and read only); it is the on-demand reproducer for B13 |
| B13 | **A card that goes busy mid-write and never comes back without a power cycle.** | silent CMD0s, `E_CARD_NEEDS_POWER_CYCLE` (-11, formerly `E_CARD_WEDGED`) | shown by `$0000_0E2F`; not specific to one card by design | HANDLED: a busy that reaches the busy ceiling leaves the card state at `CST_NEEDS_POWER_CYCLE`, reported as `E_CARD_NEEDS_POWER_CYCLE` with power-cycle advice; error_injection #56–#59 |
| B14 | **A residual byte with bit 7 set before CMD13's R1.** | R1 `$C1`, STATUS `$3F`, E_IO_ERROR on the first MBR read | an external user's AData 16 GB | HANDLED: R1 bit-7 test in every R1 loop; `CW_CMD13_UNRELIABLE` backstop (`:701`). Every byte passed over that is not `$FF` is also recorded (`getLastReplyFault()`, `RF_OFF_GRID`, the command and the byte, with a count), so how often a card sends one is measured. No flag is set and nothing else changes |
| B15 | **Garbled R1 to CMD12 while the data is perfect.** | CMD12 R1 error with every sector received | Silicon Power Elite `$0094_0105` | HANDLED: a stop whose reply is not a clean R1 is not confirmed, so the read fails on its path 3; the driver recovers the card and reads the range once more. The garbled stop reply is recorded (`RF_READ_STOP`) |
| B16 | **Tight write setup: streamer writes shift one bit at exact-division half-periods.** | consistent 1-bit left shift at hp 8 and 4 | PNY 16 GB `$01CD5CF5`, Gigastone 32 GB `$0000_01C7`; SP Elite immune | HANDLED (the write NCO is set one lower for exact divisions). The cause is P2 write timing; the card decides whether it shows |
| B17 | **Streamer reads return all zeros** on an SDSC card. | all-`$00` sectors; CMD13 `CSR_CC_ERROR` | SanDisk SU01G `$006CD5B2` (a user's card, not held) | **OPEN**, unreproducible here: no genuine SDSC card is held (punch `SDSC-TIMEOUTS-UNEXERCISED`) |
| B18 | **Never initialises and heats up when powered.** | no answer in either socket; warm | Kingston-labelled 2 GB | EXCLUDED: never seated |
| B19 | **Dead card: all-zero CID.** | SCR read fails, -7 | Samsung EVO 64 GB marked faulty, CID `$00000000` | EXCLUDED from the certification set |
| B20 | **This unit became unreadable.** | `initCardOnly()` -1 on five identifies | red Lexar `$3354_9024` | EXCLUDED: unit retired, replaced by `$3189_9471`; cause unknown |
| B21 | **A mis-seated card reads all `$FF`.** | `mid=$FF` after an 8 s init retry ladder | red Lexar `$3354_9024` on first insertion | RECORDED: a contact failure, not the card. The identify tool printed a full record from it (a tool defect noted in the run notes) |
| B22 | **Occasional controller stalls on large reads.** | a 256 KB read peaks at 1,002 ms against about 344 ms | Sony SR-16UY `$DA00094B`; the slowest PNY single-block | RECORDED: no handling needed |
| B23 | **The first write run differs from later runs.** | violet 101 kB/s then 327, 396 | violet, `$0000_0E83` | RECORDED: the catalog procedure reports ranges and never a single write run |
| B24 | **Arrives formatted exFAT.** | mount fails until formatted | Lexar Silver Plus, `$0000_0E83`, Lexar PLAY, SP Elite, Maxell NCard | HANDLED by procedure: identity is read through `initCardOnly()`; formatting only with permission |
| B25 | **A refused single-block write leaves the card unusable.** After a CMD24 block it refused with `$0B` (the streamer-expiry close), the next read returned success with `$00` where the old data stood, the next write timed out busy, and from then on the card answers CMD0 with a byte that is not idle, across new sessions. | error_injection #53 onwards, crossing 147 step 130; every later init `E_BAD_RESPONSE` | SanDisk MAX Endurance `$5BFE_CCD8` | **OPEN** (punch `MAX-ENDURANCE-CMD24-REFUSAL-WEDGE`). Init retries CMD0; when no CMD0 is answered it returns E_NO_CARD, or E_CARD_NEEDS_POWER_CYCLE while the card state is `CST_NEEDS_POWER_CYCLE`. A CMD0 answered with a byte that is not idle returns E_BAD_RESPONSE, or E_CARD_NEEDS_POWER_CYCLE in the same state. Whether a re-init can bring this card back is measured on the card as it was left |
| B26 | **Long busy after the CMD12 stop of a refused block.** The busy starts 6 bits into the CMD12 frame (`MISO $FC`, case (b)) and outlasts the 229 KB capture window; the card answers afterwards. | crossing 147 step 125 teardown | red Lexar `$3189_9471` | HANDLED: the stop is confirmed as case (b) and the busy is waited out (error_injection #52 green) |
| B27 | **Lost after crc_validation #11's two writes.** Both writes end `$05` and SUCCESS, then the read-back fails: -1 on the Samsungs, status 0 with `$00` on the MAX Endurance. Whether the forced block was refused is not yet shown. | crossing 158, every run | Samsung EVO Select `$5597_6740`, `$4AC8_5F42`, `$C030_5565`; SanDisk MAX Endurance `$5BFE_CCD8` | **OPEN** (punch `CRCV-11-WRITE-LANDS-THEN-READ-FAILS`) |
| B28 | **Lost after a short-clocked read.** A read left 4 clock transitions short (an input the spec forbids) leaves the card owing bits. The retry's R1 carries a fatal bit, and the card ends with MISO held low. A fully clocked CRC mismatch is retried cleanly on the same cards. | error_injection #42, crossing 158, 8 runs of 8 | the stage-4 group (D1): Lexar Silver Plus `$300E_D10C`, `$300E_D3B0`, Lexar Blue `$3449_0F1E`, Amazon Basics `$3584_1E2E` | **OPEN** (punch `ERRINJ-42-SHORT-CLOCK-LOSES-STAGE4-CARDS`) |
| B29 | **Goes silent about 55 s after power-up, in two runs of two.** It still answers CMD0 idle but does not finish init, and power brings it back. | crossing 158, multiblock 3c | red Lexar `$3189_9471` | **OPEN** (punch `MULTIBLOCK-22-RED-LEXAR-READS-FAIL`); time against traffic not yet separated |
| B30 | **CMD6 status reports max current 0** (the spec's "Error" value), and the rest of the block is consistent. | speed #26, crossing 158 | SanDisk Ultra `$4369_4009` | RECORDED: the test is to class it card-dependent (punch `SPEED-26-MAX-CURRENT-ZERO-SCORED-AS-FAILURE`) |
| B31 | **CID byte 13's reserved high nibble is not zero** (`$71`, `$A1`), and the date is valid. | identify, crossing 158 | Lexar Silver Plus, Lexar Blue, Amazon Basics | RECORDED: a host need not check reserved bits; the identify utility's rule is the defect (punch `IDENTIFY-CID-DATE-CHECKS-RESERVED-BITS`) |
| B32 | **Stops answering in or after the recorded High-Speed pass.** Reads and High-Speed attempts fail in mixed order first, then every init returns -8 and CMD0 gets `$FF`. Power cycles brought it back before crossing 180. | crossing 180, first download after power-up: setup read-back -1; `attemptHighSpeed()` -3, then 0, 0, 0, then -7, -1; then `initCardOnly()` -8 from recovery 16 on; next init `cmd12_r1=$FF cmd0_tries=5 cmd0_r1s=$FFFF_FFFF` (`SD_bus_transaction_audit_261204-165958.log`, `…-170055.log:44`) | Samsung PRO Endurance 128 GB `$D276_54A6` (crossings 177, 179, 180) | **OPEN**, unexplained (punch `CARD-22-READS-FAIL-AFTER-A-GOOD-FORMAT-THEN-SILENT`). The capture's wire content is not yet read |
| B33 | **The write after a CRC-refused write is accepted on the wire and is not what reads back.** After three refusals of a forced bad-CRC block, the next CMD24 carries the expected block, gets data response `$E5`, and the read-back differs; the card then stops initialising. | crc_validation #34. Crossing 177: an all-zero block. Crossing 179: the refused block at 506 of 512 bytes. Crossing 180: `got $00 expected $95` at byte 0, with the wire showing the expected block sent and accepted (`SD_RT_crc_validation_tests_261204-170424.log:291-305`, recorder segment #132); init -8 from test 35 on | SanDisk MAX Endurance `$5BFE_CCD8` | **OPEN**, unexplained (punch `MAX-ENDURANCE-ZERO-READ-AFTER-REFUSED-WRITES`). The host resending the refused block is ruled out by the wire |
| B34 | **Format's capacity check fails at 22.857 MHz and the card is silent in the next program.** A read-back fails -3, ten put-backs fail (-7, two -5), and the next program's init returns -3 with every read -7. Ten capacity-check sectors were left not put back. | crossing 180, FP34 at 320 MHz: `format_ok=0 probes_proven=0` (`SD_bus_transaction_audit_261204-171019.log:60-90`); then `init=-3` (`…-171047.log:41-45`) | Lerdisk 1 GB `$0000_01F4`. Not on Cloudisk `$0001_9B39`, which formatted and read clean at 22.857 and 21.429 MHz the same day | **OPEN**, unexplained (punch `LERDISK-SILENT-AFTER-A-FAILED-FORMAT-TEN-SECTORS-NOT-RESTORED`). The 300 MHz pair was not run |
| B35 | **Does not format in the Edge socket, on the v1.6.1 release's programs as on the current driver.** | crossing 180, v1.6.1 formatter at 250 MHz (SPI 20 MHz): `MBR read status: -1`, `MBR READBACK MISMATCH`, `Failed to write VBR`, `DIAG: result=2 R1=$00 dresp=$FF sector=8_192` (`SD_format_card_261204-171715.log:53-60`); at 350 MHz `mount() failed: error -8` and `Could not initialize SD card!`. Crossings 177 and 179 on the current driver: data response `$03` on the capacity write, failed audit reads, failed capacity check | Cloudisk 2 GB `$0000_1680` (violet-marked, card 24). Its May 2026 passes were on the External header | **OPEN**, unexplained (punch `CLOUDISK-1680-UNDEFINED-DATA-RESPONSE-AND-AUDIT-READS`) |
| B36 | **CID product name is "SD" and three NUL bytes; MID `$74`; serial number `$0000_0187`.** The other card of the same brand reads MID `$27`, `SD32G`. | crossing 180, first seating: CID `$74 $4A $60 $53 $44 $00 $00 $00 $61 $00 $00 $01 $87 $01 $AA $FD`; the census prints `SD___` (`tools/logs/catalog/_identity/pos-26/census.log:24`, `:53`) | PNY Elite 64 GB `$0000_0187` (card 26) | **OPEN**, unexplained (punch `PNY-64-CID-NUL-PRODUCT-NAME-AND-MID-74`). The census was clean and High-Speed verified |
| B37 | **After a switch back from high speed that took, the mode query still reports function 1 until the next CMD0.** The switch back's own CMD6 answer reports function 0; a logic analyzer shows the card's output at default-mode timing, the same as a card never switched. Every in-spec form of the query (tail clocks, a delay, every group named) answers function 1. | crossings 168 and 169 (characterization §8.6 item 4, §8.7 item 2); crossing 177 speed #31 "switch status 0, group 1 result 1"; crossing 195 speed #31–#33 when the rule was dropped | red Lexar 64 GB `$3189_9471` (card 25), Lexar 128 GB `$3449_0F1E` (card 33) | HANDLED: `defaultSpeedConfirmed()` accepts function 1 when the switch back reported function 0 (`micro_sd_fat32_fs.spin2`, its *THE RULE* paragraph); a seeded fault removes that limb. A rewrite of this method must keep it |
| B38 | **The CMD12 R1 arrives 1 to 3 bits late, and it is `$08` (command CRC error).** Read on the byte grid the stop's reply was `$7F`, `$3F` or `$1F`; the whole captures show the byte before it: `$84 $7F` is `$08` one bit late, `$E1 $1F` is `$08` three bits late. Some stops answer `$08` on the grid. | crossing 195: lifecycle, raw_sector, error_injection stop notes (symptom ledger S60); crossing 196 whole captures (error_injection [stalled read], lifecycle [hand-back after ceiling], multiblock [no data response]) | SanDisk Industrial 16 GB `$93E9_C0A1` (card 11) | **PARTLY HANDLED:** the driver reads a stop's reply from its first 0 bit (`sendStopTransmission()`, counted by `getStopReplyShifts()`), so the R1 is read as the card sent it. A `$08` still does not confirm the stop. **OPEN:** why the card reports a CRC error on our stop; `diagnostic-tests/SD_stop_capture.spin2` records it |
**Checked and found uniform, so not a behaviour:** command CRC-7 checking. All eight cards scanned on 2026-08-31
enforce it, and no card carries `CW_NO_CMD_CRC`.

---

## 2. Driver defects first seen on one card

These were ours, not the card's. They are listed because they are part of what a new card has shown us.

| ID | Defect | First card | First seen | Status |
|---|---|---|---|---|
| D1 | The high-speed verify read fails after the card switched (`crc_hs=2/3`, -7): the "stage-4 group" | Lexar Silver Plus `$300ED3B0` and `$300ED10C`, Lexar Blue `$34490F1E`, Amazon Basics `$35841E2E` | 2026-08-24 | OPEN (`CARD-STATE.md`, the stage-4 group) |
| D2 | `attemptHighSpeed()` returns -7 on a healthy card that already declared 25 MHz | Lexar Silver Plus | 2026-08-24 | OPEN |
| D3 | Write-pad alignment at hp 8 / hp 4 (B16) | PNY, Gigastone 32 GB | 2026-03-09 | fixed |
| D4 | The other data pin left in smart mode after a misaligned burst; the next program could not init the card | red Lexar `$3354_9024` | 2026-10-02 | fixed (`CLAUDE.md`, prohibition 5) |
| D5 | After a stalled multi-block write, `$FD` sent while the card was mid-block (B3) | red Lexar `$3189_9471` | 2026-10-29 | fixed |
| D6 | A residual byte taken as R1 (B14) | AData 16 GB | 2026-03-06 | fixed |
| D7 | The benchmark needs `mount()`, so a card with no FAT32 volume loses its raw rows | `$0000_0E83` | 2026-08-21 | unknown whether fixed |
| D8 | High-speed single-sector writes 52–55 % slow | Samsung EVO 128 `$4AC85F42` | 2026-08-18 | later fixed at the pad band; final attribution unknown |
| D9 | A corrupt FAT[0] and a sector written to LBA 0 | violet `$0000_0F14` | 2026-08-28 | fixed |
| D10 | ACMD13's R2 status byte taken as the data token: every SD Status read failed, and its block was left owed on the bus | every card (violet and the SanDisk Ultra measured) | 2026-11-19 | fixed after `c30a702` |
| D11 | CW_R1_LEADING_BYTE (`$40`) reported for healthy cards: a byte with bit 7 set before an R1 was learned. Its source is unknown, and probably D10's leftover block. The learning rule is removed: a byte passed over before an R1 is recorded (`RF_OFF_GRID`) and sets no flag | five cards | 2026-11-19 | fixed by removing the rule; what healthy cards send there is read from the record at the next visit (punch `T2-LEADING-BYTE-ON-EVERY-CARD`) |

---

## 3. By card

| PSN | Card | Behaviours and defects |
|---|---|---|
| `$0000_0F14` | violet, Gigastone Camera Plus 64 GB | B1, B23, D9 |
| `$0001_B9D5` | Gigastone High Endurance 8 GB | B1, B4, B11 |
| `$0000_0E2F` | unmarked Gigastone Camera Plus 64 GB | B12, B13 |
| `$0000_0E83` | Gigastone Camera Plus 64 GB, unit 3 | B23, B24, D7 |
| `$0000_01C7` | Gigastone 32 GB | B16, D3 |
| `$3189_9471` | red Lexar 64 GB, in service | B1, B3, B26, D5 |
| `$3354_9024` | red Lexar 64 GB, retired | B20, B21, D4 |
| `$300E_D3B0`, `$300E_D10C` | Lexar Silver Plus 128 GB | B24, D1, D2 |
| `$3449_0F1E` | Lexar Blue 128 GB | D1 |
| `$3584_1E2E` | Amazon Basics 64 GB | D1 |
| `$4369_4009` | SanDisk Ultra 32 GB | B2, **B5 (open)**, B8 |
| `$5BFE_CCD8` | SanDisk MAX Endurance 32 GB | B2, B8, B10, B25, B27, **B33 (open)** |
| `$7E65_0771` | SanDisk Extreme 64 GB | B2, B8, B10 |
| `$93E9_C0A1` | SanDisk Industrial 16 GB | B2, B8 |
| `$F79E_34F6` | SanDisk Nintendo Switch 128 GB | B2, B8, B10 |
| `$DD1C_1144`, `$E05C_352B` | SanDisk Extreme PRO 64 / 128 GB | B2, B8 |
| `$006C_D5B2` | SanDisk SU01G 1 GB (a user's card) | B6 (suspected), B17 |
| `$EEBA_D6C0` | WD Purple 64 GB | B2, B8, B10 |
| `$DA00_094B` | Sony SR-16UY 16 GB | B2, B22 |
| `$01CD_5CF5` | PNY 16 GB (Phison) | B10, B16, D3 |
| `$0094_0105` | Silicon Power Elite 64 GB | B1, B15, B24 |
| `$0AA8_1F11` | "Chinese Made" #1 8 GB | B8, B10 |
| `$D9FB_539C` | "Chinese Made" #2 8 GB (Samsung inside) | B10 |
| `$0000_058F` | Maxell NCard 4 GB | B10, B24 |
| `$0000_1680`, `$0001_9B39` | Cloudisk 2 GB | B6, B7, B9; **B35 (open)** on `$0000_1680` only |
| `$0000_01F4` | Lerdisk 1 GB | B6, B7, B9, **B34 (open)** |
| `$4AC8_5F42` | Samsung EVO Select 128 GB | D8 |
| `$D276_54A6` | Samsung PRO Endurance 128 GB (card 22) | **B32 (open)** |
| `$6D94_23B9` | PNY Elite 32 GB (card 23, first seated 2026-12-04) | none yet: census clean, High-Speed verified |
| `$0000_0187` | PNY Elite 64 GB (card 26, first seated 2026-12-04) | **B36 (open)** |
| `$0000_0000` | Samsung EVO 64 GB, faulty | B19 |
| — | Kingston-labelled 2 GB | B18 |
| — | AData 16 GB (a user's card) | B14, D6 |

---

## 4. Card swaps — how often a card we had not run recently showed something new

⚠ **As of 2026-12-04: 16 of 28 swap visits showed something new for certain (57 %), and one more possibly (R10b).**
The arithmetic: 14 of 24 as of 2026-11-19, plus crossing 180's four rows (cards 23, 26, 27 and 34), two of them
"yes" (26 and 34): 14 + 2 = 16 of 24 + 4 = 28. Cards 22, 8, 24 and 11 were also seated at crossing 180 and get no
row, because each ran at crossing 179, the visit before; what they showed is in §1 (B32, B33, B35). **The table holds
no rows for crossings 158 to 179**, so the count leaves those visits' swaps out.
Crossing 147 added four swaps; two cards new to the error_injection suite, the red Lexar and the MAX Endurance, each
showed something new, and the MAX Endurance stopped answering.
Three others are uncertain. The c106–c116 row stands for about seven swaps, one of which showed something new. The most
recent case is the SanDisk Ultra 32 GB: in the drawer since the 2026-08-24 census, first put through the regression on
2026-11-18, and it stopped answering. **What would ease the worry:** the rate falling as the regression reaches more of
the drawer, and the certification set (`DOCs/Plans/V1.8.0-CERT-CARD-SET.md`) running every card through the same
suites.

| Date | Visit | Card seated | New? | What |
|---|---|---|---|---|
| 2026-08-17 | R2b | Cloudisk / Lerdisk | no | B7 reproduced |
| 2026-08-18 | R9 | SanDisk MAX Endurance, Samsung EVO, red Lexar, PNY, the asdfg pair | yes | B8 |
| 2026-08-18 | R10a | Kingston-labelled 2 GB | yes | B18 |
| 2026-08-18 | R10b | Samsung EVO 128, PNY, Lexar | yes (uncertain) | D8 |
| 2026-08-19 | R16 s1 | Amazon Basics | no (uncertain) | D1 came later |
| 2026-08-21 | s8–10 | `$0000_0E2F` | yes | B12, B13 |
| 2026-08-21 | s12 | MAX Endurance, then `$0000_0E83` | yes | D7, B23, B24 |
| 2026-08-23 | s25 | Lexar Silver Plus | yes | D1, D2 (at s26e and s30b) |
| 2026-08-24 | s36 | the whole drawer, 35 cards (census) | yes | B8, B9, B10, B19, D1 |
| 2026-08-24 | s39 | Lexar Blue, Amazon Basics | yes | D1 on more cards |
| 2026-08-25 | s47 | SanDisk Extreme | no | |
| 2026-08-31 | round 18 | 8 cards, including Cloudisk and `$0000_0E2F` | yes (partial) | B6 on one of three, B21 |
| 2026-09-05 | c23 | red Lexar `$3354_9024` | no | |
| 2026-10-02 | c52–c60 | red Lexar `$3354_9024` | yes | D4 |
| 2026-10-04 | c65–c66 | red Lexar, Gigastone 8 GB | no (uncertain) | rates attributed to the rig |
| 2026-10-29 | c78 | red Lexar `$3189_9471`, Gigastone 8 GB | yes | B3, B4, B20 |
| 2026-11-09 | c106–c116 | violet and the 8 GB, about 7 swaps | yes (one of seven) | B11 at c112 |
| 2026-11-16 | c136 | Gigastone 8 GB | uncertain | three reds; attribution not recorded |
| 2026-11-17 | c140 | violet | no | |
| 2026-11-18 | c144 | SanDisk Ultra 32 GB | yes | B2 in the regression, B5 |
| 2026-11-19 | c147 | SanDisk Ultra 32 GB (again, after violet) | no | B5's dead state recovered without power three times |
| 2026-11-19 | c147 | Gigastone 8 GB | no | |
| 2026-11-19 | c147 | red Lexar `$3189_9471` | yes | B26, and FSInfo staleness inside error_injection (punch `LEXAR-ERRINJ-FSINFO-STALE`) |
| 2026-11-19 | c147 | SanDisk MAX Endurance | yes | B25 |
| 2026-12-04 | c180 | PNY Elite 32 GB `$6D94_23B9` (card 23, never seated before) | no | census clean; High-Speed claimed, accepted, verified |
| 2026-12-04 | c180 | PNY Elite 64 GB `$0000_0187` (card 26, never seated before) | yes | B36 (the CID); census clean otherwise |
| 2026-12-04 | c180 | Cloudisk 2 GB `$0001_9B39` (card 27, last run at crossing 171) | no | format and reads clean at 320 and 300 MHz |
| 2026-12-04 | c180 | Lerdisk 1 GB `$0000_01F4` (card 34, last run at crossing 168) | yes | B34 |

Crossing 145 (2026-11-18) kept the SanDisk seated, so it is not a swap. It reproduced B5 and ran 21 more suites green.
