# Removal specification: the audit's ten unsanctioned bus sends (W1–W10) and the GO fault hooks

**Status.** Specification only. No source has been changed. Line numbers are against HEAD `0a1788c8` for
`src/micro_sd_fat32_fs.spin2`, and against the working tree for the test files. Four test files carry uncommitted
edits at the time of writing: crc_validation, file_write, fsck and register. Where a line number has moved, the
quoted text is the authority.

**Sources.**
- The audit: `DOCs/Analysis/SPEC-CONFORMANCE-AUDIT-2026-12-11.md`. W1–W10 are in §1, KEEP is §2, out of scope is
  §3, and the hooks are §4.
- The v1.7.0 driver, extracted to the scratchpad as `v170/drv.spin2`. Its line numbers are given as `v170 :N`.
- The spec: `DOCs/Specs/Part1PhysicalLayer.txt`. Its line numbers are given as `PL :N`.

**The order (Stephen, 2026-12-11).** Remove W1–W10 and the GO hooks, with the tests that depend on them, and
restore v1.7.0's action at each site. This is a net reduction. Hot paths stay byte-identical. W1 keeps its CMD12.
The KEEP list (§2) stays, and M1–M5 and §3 are out of scope.

**The end-site rule (from the coordinator, measured at crossing 197).** A CMD12 sent to an idle card draws no
defined R1: card 3 answers nothing, card 11 answers `$08` off the byte grid, and card 25 answers `$04`.

| When | What to send |
|---|---|
| A read may still be in progress: the R1 or start token was never seen, the token wait expired, a stream was cut mid-block, or an open CMD18 or CMD23 read | **CMD12** |
| A refused command, a data error token, a block whose CRC was fully clocked, a write context, or a hand-back with no operation open | **CS high and the closing byte**, plus the busy wait when a write may be busy. **CMD13 alone confirms** (endCard rule b) |

## 0. Spec clauses cited

| Clause | `PL` line | Text |
|---|---|---|
| 4.3 | :6107 | "All data read commands can be aborted any time by the stop command (CMD12)." |
| 7.2.2 | :27490-27491 | "The host can turn the CRC option on and off using the CRC_ON_OFF command (CMD59). Host should enable CRC verification before issuing ACMD41." |
| 7.2.3 | :27535-27537 | "In the case of a data retrieval error, the card will not transmit any data. Instead, a special data error token will be sent to the host. Figure 7-4 shows a data read operation that terminated with an error token rather than a data block." |
| 7.2.4 | :27662-27663 | "In a Multiple Block write operation, the stop transmission will be done by sending 'Stop Tran' token instead of 'Start Block' token at the beginning of the next block." |
| 7.2.4 | :27717-27721 | "While the card is busy, resetting the CS signal will not terminate the programming process. … Resetting a card (using CMD0 for SD memory card) will terminate any pending or active programming operation. This may destroy the data formats on the card. It is in the responsibility of the host to prevent…" |
| 7.3.3.2 | :29073-29074 | "Note that this format is used only for Multiple Block Write. In case of a Multiple Block Read the stop transmission is performed using STOP_TRAN Command (CMD12)." |

Figures 7-3 and 7-4 are at `PL :27525` and `:27570`. A refused command has no data phase.

---

## 1. Ordered edit list: driver (`src/micro_sd_fat32_fs.spin2`)

Apply the edits in this order. Each step builds on its own.

### E1. W1: the drain after init's CMD12 (`initCardStartup`, :22928)

- **Keep** the CMD12 at :22995-22997 (`send_unjudged`, the wedge fix `48fa6c14`) and its HEALTH and HOOKS blocks at
  :22998-23017.
- **Delete** :23018-23033. This is the drain comment, `pinl(cs)`,
  `drained, drainByte := drainWriteBlock(-1)`, the `TPC_INIT_DRAIN` count block and
  `diag_init_drain := drained | ((drainByte & $FF) << 8)`.
- **Keep** :23034 `endTransaction()` and :23035 `waitms(CMD_RETRY_DELAY_MS)`. What remains is exactly
  `48fa6c14`'s sequence after the CMD12: deselect, one `$FF`, then the delay.
- **Locals.** Remove `drained` and `drainByte` from the signature at :22928, and their `@local` lines at
  :22944-22945.
- **Dead symbols, removed with the drain:**
  - `diag_init_drain` (DAT :2290) and its reset at :22765;
  - `PUB getInitDrain()` :7928-7943 (approximately, through its last line);
  - `TPC_INIT_DRAIN = 1` (:1302).
- **TPC renumbering.** `TPC_END_CARD`…`TPC_VERIFY_CMD13` become 1…6, and `TPC_COUNT` goes from 8 to 7. Every user
  reads them by name. The judgement call is J9.
- **The InitLine hook (GO).**
  - In `initCardStartup`, delete the block at :23056-23062 (`if test_init_line_ms > 0 AND NOT bBusyChecked` /
    `resp := $00`).
  - In `initBusyWait` (:23848), delete :23881-23883, :23885-23891, :23895-23898 and :23907-23909, the local
    `line_span` and its `@local` line (:23874).
- **Spec.** 7.2.1: SPI mode exists only after CMD0. 7.2.7 lets no stop precede it.
- **v1.7.0 restored.** `v170 :7393-7405`: clocks with CS high, then CMD0. The CMD12 that stays was ruled in by
  Stephen.
- **Healthy path.** See H1.

### E2. W2: a CMD12 after a refused read

- **readSectorOnce, :24133-24145.**
  - Delete the comment at :24135-24142.
  - Replace `endCard(PH_READ_STREAM)` (:24143) with `endTransaction()                  ' a refused command has no
    data phase (Figure 7-3): the transaction is ended`.
  - Restores `v170 :7771`/`:7793` (`pinh(cs)`).
- **readSectorsOnce, :24678-24687.** Delete the comment at :24682-24686, and replace `endAbandonedRead(FALSE)`
  (:24687) with `endTransaction()`. Restores `v170 :7975`.
  - The R1-lost stop at :24676-24677 is **KEEP** (§2).
- **fetchDataRegisterOnce, :29496-29499.** Add the end inside the refused arm:
  ```
  if resp <> $00
    status := (resp & $80) ? E_TIMEOUT : E_BAD_RESPONSE
    if status == E_BAD_RESPONSE
      endTransaction()                                  '  a refused command has no data phase (Figure 7-3)
      return
  ```
  This restores `v170 :9169` (`pinh(cs)`). The judgement call (early return) is J6.
- **Spec.** Figure 7-3 and 7.2.8.

### E3. W3: a CMD12 after a data error token

- **readSectorOnce, :24256.** Replace `endCard((rxByte & $F0) == 0 ? PH_READ_IDLE : PH_READ_STREAM)` with:
  ```
          elseif (rxByte & $F0) == 0
            endTransaction()                                                      ' a data error token: the card sends no block (7.2.3)
          else
            endCard(PH_READ_STREAM)
  ```
  The `else` at :24255 becomes this `elseif`/`else`.
  - Rewrite the comment at :24231-24240 to: *"THE READ IS STOPPED FOR A BYTE THAT IS NO TOKEN. A byte with a
    high-nibble bit is what a start token or the data behind it reads as when the reply arrives a bit late, so the
    card may be sending its block: CMD12 ends the read with CS still low, passing over the stuff byte's slot
    (PH_READ_STREAM). After a data error token the card "will not transmit any data" (7.2.3): the transaction is
    ended and nothing is sent. The status stays E_BAD_RESPONSE either way."*
  - The held-`$00` branch at :24247-24254 is **KEEP**: no token was seen, so a read may still follow the busy.
- **endTokenlessRead, :27700-27703.** Replace with:
  ```
    elseif (rxByte & $F0) == 0
      endTransaction()                                                            ' the line held low, or a data error token: the card sends no block
    else
      endAbandonedRead(rxByte == $FF OR rxByte == RX_EXPIRED)
  ```
  This is safe because `RX_EXPIRED = -1` (:695), so `(RX_EXPIRED & $F0) = $F0`. In the header at :27684-27688,
  change the `$00` bullet to "`$00`, the line held low, or a data error token (`$01..$0F`): the card is deselected
  and nothing is sent into it". Drop "or a data error token" from the `$FF` bullet.
- **fetchDataRegisterOnce, the unified end (:29602-29630).** Replace the dispatch at :29621-29630 with:
  ```
  op_count := 0
  op_write := FALSE
  if (status == E_TIMEOUT AND resp <> $00) OR status == E_BAD_RESPONSE
    endAbandonedRead(status == E_TIMEOUT AND resp <> RX_EXPIRED)
  else
    endTransaction()                                    '  CS HIGH = deselected
  ```
  - The `E_IO_ERROR` arm (`endCard(PH_READ_IDLE)`, :29626) is gone. The remaining `E_BAD_RESPONSE` here is only
    ACMD13's non-zero R2 status byte: the card took the command, the token was never seen, and the stop is KEEP
    (J5).
  - Rewrite the comment at :29602-29620. Drop the "E_BAD_RESPONSE - an R1 with an error bit … read a bit late"
    item. Say that a refused R1 is ended where it is read, that a data error token ends the transaction, and that
    ACMD13's refused R2 status byte is stopped as a read whose token never came.
  - In the method header, change :29430 "as idle (endCard(PH_READ_IDLE))" to "with the transaction ended, nothing
    sent (7.2.3)".
- **v1.7.0 restored.** `v170 :7793` and `:9169`.

### E4. W4, W5, W6, W7 and W8: endCard and its callers (the coordinator's rule)

**E4a. endCard (:27973).**

1. **PH_UNKNOWN changes meaning** (W4). It no longer means "a stream is assumed first". It now means "where the
   card is in the transaction is not known, and no read can be in progress: the busy is waited, and CMD13
   confirms; a write is owed its retry". No phase is added.
   - Delete the branch at :28046-28067.
   - Fold PH_UNKNOWN into the `PH_WRITE_REFUSED OR PH_BUSY` branch at :28105-28114:
     ```
       elseif ph == PH_WRITE_REFUSED OR ph == PH_BUSY OR ph == PH_UNKNOWN
         ' No retry_owed for PH_WRITE_REFUSED or PH_BUSY: a block the write loop read as refused was clocked whole
         ' with its own CRC. PH_UNKNOWN in a write is owed one more attempt: whether its block landed is not known.
         if ph == PH_UNKNOWN AND op_write
           retry_owed := TRUE
         kind := endBusy(WC_WRITE_BUSY)
         if kind == 2
           bCeil := TRUE
         elseif kind == 1
           bOk := FALSE
         if ph <> PH_WRITE_REFUSED
           ph := PH_NONE
     ```
   - Change the CON comment at :1254 to `' The place cannot be told and no read can be in progress: the busy, then
     the status check`.
   - Change the `retry_owed` DAT comment at :1673 to `' TRUE when a write may have left a block finished with
     filler bytes, or a block whose fate is not known, so the operation is owed one more attempt`.
2. **PH_WRITE_MULTI's else-branch** (W5, :28091-28103). Replace it with the following. The CMD12 after `$FD` is
   gone. The `$0B`/`$0D` arm above it, `ph := PH_WRITE_REFUSED` then CMD12, is **KEEP**.
   ```
       else
         kind := endBusy(WC_WRITE_BUSY)
         if kind == 0
           sp_transfer_8(TOKEN_STOP_TRAN)
           sp_transfer_8($FF)
           kind := endBusy(WC_WRITE_BUSY)
         if kind == 2
           bCeil := TRUE
         elseif kind == 1
           bOk := FALSE
         ph := PH_NONE                                   ' $FD ends a CMD25 (7.2.4); the status check confirms it
   ```
3. **PH_READ_STREAM** (:28128-28138).
   - Delete the CS pulse at :28129-28131 (W6).
   - Delete the second stop at :28133-28134 (W7).
   - A stop that drew no R1 is judged by CMD13 (rule b):
     ```
       elseif ph == PH_READ_STREAM AND bOk AND NOT bCeil
         stopSt := endStop(FALSE)
         if stopSt == E_CARD_NEEDS_POWER_CYCLE
           bCeil := TRUE
         elseif last_cmd12_r1 <> -1 AND NOT stopConfirmed()
           bOk := FALSE                                  ' a stop that drew no R1 is left to the status check (rule b)
     ```
     The judgement call is J2.
4. **The header** (:27998-28007 and the `@local ph` line at :28012). Rewrite as:
   - *PH_NONE ends the transaction.*
   - *PH_READ_IDLE stops a read whose card is sending nothing (the stuff byte is the R1).*
   - *PH_READ_STREAM stops a card that may be sending, with the R1 taken in the NCR window; a stop that drew no R1
     is left to the status check.*
   - *PH_WRITE_SINGLE drains the block (drainWriteBlock()) and, when the card answered, waits out its busy.*
   - *PH_WRITE_MULTI drains the block; a $0B or $0D there continues as PH_WRITE_REFUSED, and any other outcome
     waits the busy, sends $FD and one byte, and waits the last busy.*
   - *PH_WRITE_REFUSED waits the busy and sends CMD12.*
   - *PH_BUSY waits the busy.*
   - *PH_UNKNOWN waits the busy as PH_BUSY does, and a write is owed one more attempt.*

   The `@local ph` line becomes "(PH_WRITE_MULTI may continue as PH_WRITE_REFUSED)".

**E4b. The PH_UNKNOWN callers, one by one.** The coordinator's list, plus the stop-retry callers.

| Site | Context | Can a read be in progress? | Replacement | Spec |
|---|---|---|---|---|
| :22547 `recoverCard` R1 | A recovery's first step. A re-init follows, and its kept W1 CMD12 stops any stream | The re-init covers it | **unchanged** `endCard(PH_UNKNOWN)`. It now waits the busy, and an unconfirmed end goes on as before. Header :22476 is unchanged | 4.6.2 recovery |
| :25532 CMD24 R1 lost | A write. The card may wait for its `$FE` | No (write) | **unchanged** `endCard(PH_UNKNOWN)`. Rewrite the comment at :25525-25529: "…ended as a write whose place is not known (endCard(PH_UNKNOWN)): its busy is waited and the status check confirms; the write is owed one more attempt" | 7.2.4 |
| :25575 CMD24 start token expired | The block may be open | No (write) | `endCard(PH_WRITE_SINGLE)`. The block is finished with the §3 wrong-CRC drain, with no `$FD` and no CMD12. Comment :25573 becomes "ended as a block that may be open (endCard(PH_WRITE_SINGLE))" | 7.3.3.2 (`$FD` is CMD25 only) |
| :25842 CMD24 CRC byte expired | The block may be open | No (write) | `endCard(PH_WRITE_SINGLE)`. Same comment edit as above | 7.3.3.2 |
| :25860 CMD24 no data response | The block was fully clocked with its CRC | No (write) | `endCard(PH_UNKNOWN)` for both arms. **W8**: no drain after a complete block. Rewrite the comment at :25856-25859: "the block and its CRC were sent whole: no filler follows it; the busy is waited and the status check confirms" | 7.3.1.1 and 7.3.3.2 (MOSI carries `$FF`, tokens and frames) |
| :26006 CMD24 busy showed a stream | A write after its data response | No | **unchanged** `endCard(PH_UNKNOWN)`. Comment :26001 is unchanged except "the phase is left open" becomes "the place is not known" | 7.2.4 |
| :26271 CMD25 R1 lost | A write. The card may wait for `$FC` | No (write) | **unchanged** `endCard(PH_UNKNOWN)`. Trailing comment becomes `' a card whose R1 was lost may be waiting for a $FC token: its busy is waited and the status check confirms` | 7.3.3.2 |
| :26461 resumed CMD25 R1 lost | The same | No | **unchanged** | 7.3.3.2 |
| :26531 path 5 | A busy that showed a stream, or (new) no data response | No | **unchanged** `endCard(PH_UNKNOWN)` | 7.2.4 |
| :28825 hand-back, not READY | No operation open | No | **unchanged** `st := endCard(PH_UNKNOWN)`. It now sends no `$FD` and no CMD12. Rewrite the header step 2 at :28773-28775 accordingly | 7.3.3.2 |
| :26436 `$0B` stop unconfirmed | A write. The CMD12 (KEEP) drew no clean R1 | No | `endCard(PH_BUSY)` (**W7**: no second CMD12). Trailing comment `' the stop did not confirm: the busy is waited and the status check confirms` | 7.3.3.1 (one stop) |
| :26562 post-loop stop unconfirmed | Path 0 (`$FD`) or path 2 (CMD12 or `$FD`) | No | `endCard(failure_path == 2 ? PH_BUSY : PH_UNKNOWN)` (**W5/W7**). Path 0 keeps `retry_owed` through PH_UNKNOWN, as PH_WRITE_MULTI set it before. Path 2 stays without it, as PH_WRITE_REFUSED had none | 7.2.4 and 7.3.3.1 |

**E4c. writeSectorsOnce: failure_path moves** (no new path).

| Line | Now | After | Why |
|---|---|---|---|
| :26299 | `failure_path := 5` (`$FC` expired) | `failure_path := 1` | The card is in CMD25 with a block possibly open. PH_WRITE_MULTI finishes it and ends with `$FD` (KEEP) |
| :26391 | `failure_path := 5` (CRC byte expired) | `failure_path := 1` | The same |
| :26401 | `failure_path := (resp == E_BAD_RESPONSE) ? 5 : 1` | `failure_path := 5` | **W8**: the block was sent whole, so it is not drained. Trailing comment becomes `' card never sent dresp after a whole block: the busy is waited and the status check confirms (path 5)` |

- Change the :26281 comment to `' 0=ok, 1=an expired burst, token or CRC byte, 2=card answered the block, 3=stuck
  busy, 4=a $0B's transfer stopped in the loop, 5=no data response or a busy that showed a stream`.
- Rewrite the comment at :26494-26501 to: *"Path 1 (a data burst, a $FC token or a CRC byte that expired) may find
  the card still in data reception, so the block is finished with a deliberately wrong CRC and the write is ended
  with $FD (PH_WRITE_MULTI), or with CMD12 when the card refuses that block ($0B or $0D). Path 3 sends nothing but
  the closing byte. Path 5 (no data response after a whole block, or a busy that showed a stream) waits the busy and
  lets the status check confirm (PH_UNKNOWN)."*
- The comments at :26420 and :26487 change "the phase is left open (path 5)" to "the busy is waited and the status
  check confirms (path 5)".
- **writeSectorOnce, :25893-25903.** Replace the `LT_NO_BUSY_AFTER_REFUSAL` hook block with the plain
  `busy_status := waitBusyComplete()` that its `#else` or fall-through holds. Read the exact lines before editing.

**v1.7.0 restored by E4.**
- `v170 :8300`, `:8318` and `:8325` (single write: `pinh(cs)` on every failure).
- `v170 :8478-8499` (multi: path 1/3 recovery; path 0/2 `$FD`, `$FF`, busy, `pinh`, CMD13).
- `v170 :8052`, `:8065` (read stop: CMD12 straight into the stream, no CS pulse, one stop).

### E5. W9: the deliberately wrong CMD16 frame (`probeCommandCrc`, :28526-28685) — **staged; see QUESTION**

The spec text, if Stephen confirms:
- Delete step 4 (:28620-28648), which is the `cmdWithCRC(CMD16, SECTOR_SIZE, calcCommandCRC(...) ^
  CRC7_ONE_BIT_ERROR)` frame and the `test_force_cmd_crc_r1` hook.
- Once step 3 passes, the verdict is CRCP_ENFORCES and CC_CRC_SUPPORTED.
- `CRCP_NO_ENFORCE` (2) and `CRCP_ODD_REJECT` (3) become unreachable. **Keep the CON values**, because they are
  public and `src/UTILS/SD_card_identify.spin2:561-562` prints them. Delete their messages `msg_crcp_no_enforce`
  and `msg_crcp_odd_reject` (:2663-2664).
- Delete `CRC7_ONE_BIT_ERROR` (:1331), `PUB setTestForceCmdCrcR1` (:9330), the DAT `test_force_cmd_crc_r1`
  (:2437) and its clear at :10306.
- Fix the docs at :798, :5891, :7809, :9594 and :28534-28588.
- **v1.7.0** sent no CMD59 at all. The audit's "Instead" is: take the card's checking from CMD59's R1 (7.2.2).

### E6. W10: CMD0 into a card still programming at the ceiling (`do_release_card`, :28759-28880)

- Wrap `resp := cmd(CMD0, 0)` (:28854) and its judging (:28855-28865) in `ifnot bCeil`. At the ceiling,
  `hand_back_cmd0_r1` stays -1.
- `pinh(cs)` and RELEASE_CLOCK_BYTES (:28866-28868) stay on every path.
- In the header, rewrite step 5 (:28784-28790) to: *"5. CMD0, unless a busy reached its ceiling: CMD0 "will
  terminate any pending or active programming operation … It is in the responsibility of the host to prevent this"
  (7.2.4), so a card still programming is sent nothing more; the state stays CST_NEEDS_POWER_CYCLE."*
- Rewrite the comment at :28876 ("CMD0 abandoned the write the card was programming") to "a card still
  programming at the ceiling was sent no CMD0, and is left to its power cycle".
- **v1.7.0** `stop()` (`v170 :993-1021`) sent nothing to the card.
- **Healthy path.** See H7.

### E7. The GO hooks (audit §4), and what goes with each

| Hook | Setter | DAT | Consult sites to delete | quiet/clear | Decision |
|---|---|---|---|---|---|
| ForceDataResponse | :9353 | :2444 `test_force_dresp`, :2445 `_skip` | :26975-26986 (in the data-response wait; read the block's full extent) | clear :10289-10290; quiet [11],[12] | **delete** |
| ForceDataResponseAfter | :9386 | (shared) | (shared) | — | **delete** |
| ForceDrespTimeout | :9420 | (shared); CON `DRESP_FORCE_TIMEOUT` :1422 | :26979 arm | — | **delete** |
| ForceTokenByte | :9473 | :2453 | readSectorOnce :24186-24197; fetchDataRegisterOnce :29508-29521 | clear :10293 | **narrow to `$01..$0F`** (J1). The setter becomes `if value >= $01 AND value <= $0F`; at each site keep only the half-wait arm; rewrite the setter doc :9474-9501 (the stop sentences go: "…ends E_BAD_RESPONSE with the transaction ended and nothing sent (7.2.3)"; delete the high-nibble bullet and the `$C0` register sentence) |
| ForceTokenInBlock | :9508 | :2458, :2459 `test_force_stop_reply_token` | :24198-24204; sendStopTransmission :27549-27554 | clear :10294-10295 | **delete** |
| ForceStopReplyBytes | :9528 | :2460 `test_force_stop_bytes[2]`, plus `_left`, `_lead`, `_stuff` (read the declarations near :2460) | :27423-27427, :27456-27459, :27491-27499, :27586-27588 | clear :10296-10298 | **delete**. The off-grid realignment it tested stays (KEEP, J8) |
| BusyByte | :10397 | :2534 `test_busy_byte_value`, `test_busy_byte_count` | waitBusyLine :27198-27200 | clear :10329; quiet [23] | **delete** |
| LineTiming | :10483 | :2542 `test_line_timing`; CONs `LT_*` :895-899 | sendTokenGap :27606-27609; endTransaction :27636-27639; writeSectorOnce :25893-25903 (E4c) | (not cleared: sticky) | **delete**, with the doc sentence at clearTestErrors :10270 ("and so does setTestLineTiming() …") and the endTransactionClocked header :27643-27646 (that sentence goes; the method stays) |
| InitLine | :10552 | :2553-2554 | E1 | clear :10336 | **delete** |
| ForceCmd23Demotion | :10790 | :2591 `test_force_cmd23_stray`, :2592 `_stop_fail` | readSectorsOnce :24935-24940, :24954-24959 | clear :10348-10349 | **delete** |

- **quietTestHooks and wakeTestHooks** (:20499-20589). Remove slots [11] `test_force_dresp`, [12]
  `test_force_dresp_skip` and [23] `test_busy_byte_count`, with their disarm lines (:20537, :20548-20549).
  Renumber the rest contiguously. `TEST_QUIET_LONGS` (:902) goes from 26 to 23.
- Strike "data responses" from the quietTestHooks header (:20503).
- **W9 only:** ForceCmdCrcR1 (E5).

---

## 2. Bus checkers C1–C5 (`tools/check_bus_lib.py` and the scripts that the BUILD_COMMAND runs)

**C1 `check_bus_cs_raises.sh`.** No change. The only `pinh(cs)` deleted is endCard :28129. It was inside an end
method, so C1 never listed it, and C1_ALLOW (:167-180) keeps `do_release_card` 1.

**C2 `check_bus_recover_sites.sh` (C2_SITES, :240-304).** The table gives the new value for each entry. `None`
means no check.

| Entry | Now | After |
|---|---|---|
| readsectoronce 2 | `("READ_STREAM",)`, "fatal R1…" | `(None, "block", _REQ_REFUSED)` |
| readsectoronce 6 | `("READ_STREAM","READ_IDLE")` | Items unchanged (the held-`$00` branch keeps both). Reason: "a bad token byte: an error token ends the transaction, a byte that is no token stops the stream, a held line as its busy decides" |
| readsectorsonce 3 | `("@endAbandonedRead(",)` | `(None, "block", "CMD18 refused: no data phase (Figure 7-3); the transaction is ended")` |
| writesectoronce 5 | `("UNKNOWN",)` | `("WRITE_SINGLE",)`, "the start token's receive expired: the block is finished with a wrong CRC" |
| writesectoronce 7 | `("UNKNOWN",)` | `("WRITE_SINGLE",)`, "a CRC byte expired: the block is finished with a wrong CRC" |
| writesectoronce 8 | `("UNKNOWN","WRITE_SINGLE")` | `("UNKNOWN",)`, "no data response after a whole block: the busy, then the status check" |
| writesectorsonce 6, 7 | `("UNKNOWN",)` | `("WRITE_MULTI",)`, `_WS_POST_LOOP + " (the $FC token's receive expired: path 1)"` |
| writesectorsonce 10, 11 | `("UNKNOWN",)` | `("WRITE_MULTI",)`, "(a CRC byte expired: path 1)" |
| writesectorsonce 12, 13 | `("UNKNOWN","WRITE_MULTI")` | `("UNKNOWN",)`, "(no data response after a whole block: path 5)" |
| writesectorsonce 14, 15 | `("WRITE_REFUSED",)` | `("@stopWriteAfterError(",)`, method scope. PH_WRITE_REFUSED no longer appears in the method: "(a refused block: the CMD12 stop follows its busy)" |
| writesectorsonce 18 | `("WRITE_REFUSED","NONE")` | `("BUSY","NONE")`, "a $0B refusal: the stop here; when it does not confirm, the busy and the status check" |
| fetchdataregisteronce 5 | `("READ_IDLE",)` | `(None, "method", _UNIFIED_END + " (a data error token: the card sends no block, the transaction is ended)")` |
| fetchdataregisteronce 8 | `("@endAbandonedRead(",)` | `(None, "method", "the forced R1's outcome, applied after the transaction was ended as the real read ended it")`. See E8 |

All other entries are unchanged. The ordinals do not shift: no failure assignment is added or removed, because the
deleted hook blocks hold none (checked for :24186-24204 and :29508-29521). **The C2 checker itself is the guard**: it
fails on a stale or missing ordinal.

**C3 `check_bus_cmd_judged.py`.** The exemption for probeCommandCrc (:44) reads "it reads the R1's CRC-error bit on
purpose". If W9 lands, step 4 is the only wrong-CRC frame, so the reason must change, or the exemption must be
removed if no unjudged command remains. **NOT CHECKED**: whether steps 1–3 still need it.

**C4 `check_bus_exit_state.py`.** No table change is expected. The new `return` in fetchDataRegisterOnce (E2) is
preceded by `endTransaction()`. **NOT CHECKED**: whether C4 accepts an end-then-return inside a method listed in
C4_TABLE "ends".

**C5 `check_debug_results_stored.py`.** No change expected (`diag_init_drain` is not in RESULT_VARS).

**Self-tests, run by `check_self_tests.sh`.**
- `test_bus_audit.py`: no change.
- `test_cmd_crc.py` (:506 step-4 frame text, :594-598 CRC7_ONE_BIT_ERROR, :609-623 the NO_ENFORCE arm) and
  `test_cmd_crc_limbs.py` (mutations :68-86 on the NO_ENFORCE and ODD_REJECT lines) change **only with W9**.
- `bus_audit.py` :230-234 and :402-408 tolerate the probe's deliberate CRC. That tolerance becomes dead under W9;
  leave it (J10).

---

## 3. Test edits

### error_injection (`SD_RT_error_injection_tests.spin2`)

- **#42, the token-byte test** (`ttlTokenBytes` :451, group `grpTokenBytes` :450). CHECKS_TOKEN_BYTES goes from
  60 to **19**. What stays and what goes:
  - **Keep:**
    - the control read (1);
    - the held-low limb (6). Its check at :2382 "at least one CMD12" stays, because the held-`$00` branch is KEEP;
    - `expiryLimb` (5);
    - **one** token-byte limb, for the error token `$09` (7). This is J1. Rewrite `tokenByteLimb` as an error-token
      limb and remove its `maxStops` parameter. The stop check at :2584 becomes `utils.evaluateSubValue(stops,
      @"armed: the read was ended with no CMD12: the card sends no block after an error token (stops sent)", 0)`.
      The drains check at :2585 becomes 0.
  - **Delete:**
    - the `$7F` limb call (:2361);
    - the R1 check at :2363-2364;
    - `tokenInBlockLimb` (:2593-…) and its call;
    - `stopReplyShiftLimb` (:2646-…) and its call, with any helper they alone use (`forgedStopReply`);
    - the CONs `TOKEN_BYTE_NOT_A_TOKEN` (:291), `CHECKS_TOKEN_IN_BLOCK` (:294) and `CHECKS_STOP_SHIFT` (:296).
  - Change the CHECKS_TOKEN_BYTES comment (:297) to `1 + CHECKS_TOKEN_BYTE_LIMB + 6 + CHECKS_TOKEN_EXPIRY`.
  - Rewrite the title and the doc at :2316-2340 to drop the no-token byte, the in-block token and the shifted
    replies.
- **trafficWriteExpiry** (:4432). The count is unchanged. The `badEnd` rule (:4494) becomes `if stops <> 0`. The
  R1-lost case now drains nothing, so the drain requirement goes. The sub-check text at :4513 becomes "... no such
  end sent a CMD12 stop (ends that did)". Rewrite the doc at :4436-4440 to "…ended as a write whose place is not
  known: a lost R1 waits the busy, an open block is finished with a wrong CRC; no CMD12 is sent". The
  `drainBefore`/`drainAfter` locals become unused; remove them.
- **#45 trafficWriteBusy.** TRAFFIC3_CHECKS goes from 10 to 4. Delete the setTestBusyByte limb (:4262-4284) and
  the CONs `POS_BUSY_STREAM` and `POS_BUSY_AFTER`. The title (:468) changes.
- **#49 trafficWriteResponse** (:4519). **Delete** it (14 checks), with `CHECKS_WRITE_RESPONSE` and its only
  helper `waitLineReleased`.
- **#52 trafficDrespTimeout.** **Delete** it (7 checks), with `CHECKS_DRESP_TIMEOUT` and `POS_DRESP_TIMEOUT`.
- **#54 trafficUnmountSteps.** Checks go from 9 to 5. Delete its second limb (:4897-4915). The title (:477) and the
  doc (:4866-4870) change.
- **testTrafficJudgement.** Drop ttlTraffic9 and ttlTraffic12 from its doc (:4014-4025) and from the skipGate lines
  (:4052-4057).
- **Renumber.** 50→49, 51→50, 53→51, and so on through 59→57. `cardDependentTests` (43 only) is unchanged.
- **The disabled, commented-out blocks** compile anyway: testForcedRefusal :2998-3467, trafficRejectedResponse
  :5047-5089, the ttlTraffic6 remnants and :4210-4215. Recommend deleting the TRAFFIC6 remnants (J11).

### multiblock (`SD_RT_multiblock_tests.spin2`)

- **Delete** #23, #27, #28, #33, #34, #42, #43 and #45, which use the dresp, Cmd23Demotion and stop-reply hooks.
  Delete with them the helpers `refusedWriteStop` and `noteLastUnconfirmedStop`, and the CONs `CMD23_STRAY_BYTE`
  (:314) and `DRESP_LOST_BLOCK` (:361).
- **#31 testStalledWriteEnd** (:4192). At :4239, the expected stops become `bChecking ? 1 : 0`: a CMD12 only when
  the drain's block is refused `$0B` (KEEP). The title changes.
- **#32 testStalledWriteEndCheckingOff.** Checks go from 18 to 17. :4339 expects 0 stops ("$FD ends it"). Delete
  :4340. The title (:4287) changes.
- **Renumber.** 24→23, 25→24, 26→25, 29→26, 30→27, 31→28, 32→29, 35→30, 36→31, 37→32, 38→33, 39→34, 40→35,
  41→36, 44→37, 46→38.
- **New cardDependentTests.** 11, 12, 13, 14, 15, 16, 17, 19, 20, 21, 24 (cmd23), 25 (cmd23), 27, 33, 34 (cmd23),
  35 (cmd23), 36.
- **Comments and calls to update.** The text at :489-497 that refers to tests 26/27/28, and the runner calls at
  :833, :846-847, :859-860 and :889-892.
- **Keep** the disabled cmd12PathStopUnconfirmed and its helpers, but move its "Disabled" note (J11).

### mount (`SD_RT_mount_tests.spin2`)

- **Delete** test 98 `initDrainRuns` (:4766-4796) and its call at :1309.
- **Test 103 rawUpgradeAfterFailedRecovery.** Checks go from 7 to 6. Drop the TPC_INIT_DRAIN check (:4975,
  :4980, :4989). The title (:4966) and the doc (:4952) change.
- **Renumber** 99–111 to 98–110. Update the header table (:559-579), and change cardDependentTests (:624) from
  109, 110 to 108, 109.

### crc_validation (`SD_RT_crc_validation_tests.spin2`, uncommitted edits present)

- Remove the `OLD_LINE_TIMING` build arm: its doc at :149 onward and its use at :737-739.
- **Test 35 initBusyCheckTest** (card-dependent). Checks go from 11 to 5. Delete limbs 2–4 (:2854-2879) and the
  CONs `INIT_HELD_MS`, `INIT_PAST_MS` and `INIT_STREAM_BYTE` (:333-337). The title (:2827) and the doc
  (:2797-2816) change.
- **W9 only.** Delete tests 17, 18 and 19 (setTestForceCmdCrcR1; all card-dependent). Rewrite test 16's
  bStep4Reached checks. EXPECT_TESTS goes from 39 to 36. Renumber cardDependentTests (:546) and the table
  (:527-544).

### lifecycle #29 `handBackAfterCeiling` (`SD_RT_lifecycle_tests.spin2` :598)

- The check at :655 becomes `utils.evaluateSubValue(sd.getTestCmd12StopCount() - stopsBefore, @"the end-the-card
  step sent no CMD12: its busy was waited and its status checked", 0)`.
- Title (:625): "…whose line reads $FF ends it with a busy wait and a status check, sends its frames…".
- The doc at :599-605: "the end-the-card step sends a CMD12" becomes "the end-the-card step waits the busy and sends
  a CMD13"; "Without the end, no CMD12 goes out" becomes "no CMD12 goes out".
- The count is unchanged (7).

### raw_sector `testEdgeLastSector` (:3680)

- Its forged read uses Cmd23Demotion (:3807). Delete that line. The read on the CMD23 path then ends normally,
  and its verify CMD13 is the forged `$00/$80`.
- :3839: `rErrs` expected becomes **1** on both paths. :3840: the end-of-card steps become **0** on both paths.
- Rewrite the sub-check texts and the doc at :3697-3711. Delete the clauses about "the byte after its last block
  and the stop forged as test 28 forges them" and "three values forged, one end-of-card step"; the read is then
  held as the CMD12-path read is held.
- Delete the `STRAY_BYTE` CON (:545). The count is unchanged (LAST_SECTOR_CHECKS). The judgement call is J12.

### identify `registerErrorTokenIoError` (`SD_RT_identify_tests.spin2` :685)

- Under J1, delete the `$C0` control (:708-710, :716-717). Checks go from 6 to 4. The title (:699) becomes "A data
  error token in a register read's wait for its data token returns E_IO_ERROR inside the wait, and the next read
  succeeds". The doc (:686-697) drops the control sentence and the `shapeStatus`/`shapeHooks` locals.
- If J1 is overruled (the hook deleted outright), delete the test (6 checks).

### register #23 (the forged register R1)

- No test edit. The driver fix E8 makes it pass: the hook now applies after the end, so no CMD12 goes to an idle
  card, and the status is -1. **NOT CHECKED**: the test's own expectations, beyond the log `_150327:182-238`.

### test_hooks `busyStreamTest` (`SD_RT_test_hooks_tests.spin2` :4273)

- **Delete** it (6 checks; setTestBusyByte). Change the header at :3850, which names setTestBusyByte.
- **NOT CHECKED**: its test number, and whether it is in cardDependentTests (:618).

### Other files

- `tools/seed_fault_expected.json` :5341-5344 and :5669 reference the busyStreamTest title: remove them.
- `diagnostic-tests/SD_refused_write_probe.spin2` is built on setTestLineTiming in every arm. **Delete** it, with
  its README row (`diagnostic-tests/README.md:22`) (J13).
- `diagnostic-tests/SD_stop_capture.spin2`: delete arm R3 (:51, :858, setTestForceDrespTimeout). In README :23,
  delete the R3 sentence ("**R3** (`CAPTURE_R3`) … (4)"), "R3 writes four sectors …", "in R3 so does a card that is
  not READY …", "R3's stop is the write's own …" and the `R3 -t 130`.
- `diagnostic-tests/SD_bus_transaction_audit.spin2`: the references are in comments only. Strike them.

### E8. fetchDataRegisterOnce: the forged-R1 hook moves after the end (driver)

- Move the block at :29586-29593 to after the new dispatch (E3).
- Change its comment to "The forged R1's outcome, applied after the card was ended as the real read ended it: the
  real card answered $00 and sent its block, so nothing is sent into it."
- Delete the forged-token-byte arm per J1 (E7).

---

## 4. Count edits

| Suite | EXPECT_TESTS | EXPECT_FIXED_CHECKS | Header table | README per-suite row |
|---|---|---|---|---|
| error_injection | 59 → **57** | 356 → **284** (J1; 277 if J1 is overruled) | :608-620 renumber, drop 49 and 52 | update |
| multiblock | 46 → **38** | 401 → **310** (181+8+21+15+8+18+17+2+1+22+15+2) | :432-472 | update |
| mount | 111 → **110** | 216 → **210**; HS_ALWAYS 210 → **204** | :559-579 | update |
| identify | 15 (unchanged; 14 if J1 is overruled) | 100 → **98** (94 if overruled) | test's row | update |
| test_hooks | 93 → **92** | 458 → **452** if busyStreamTest is fixed (NOT CHECKED) | :3850 area | update |
| crc_validation | 39 (36 with W9) | unchanged (test 35 is card-dependent) | :527-544 (W9) | update with W9 |
| lifecycle, raw_sector, register | unchanged | unchanged | — | — |

**Not moved, by rule.** The `src/regression-tests/README.md` grand-total row and the counts in `README.md` (×3) and
`.release/README.md` (×2). These move once, at closeout, from a green certification transcript
(`tools/check_doc_counts.sh` header). List them as known drift.

**Not counted here (NOT CHECKED).**
- The tools rosters (`tools/*.sh`). No suite is added or removed, so no roster should move. `SD_refused_write_probe`
  may appear in a diagnostic roster.
- The `check_compiles` lists: the probe's deletion removes a compile target.
- `compiledFeatures`: unaffected, because no flag is added or removed.

---

## 5. User-document edits

- `DOCs/SD-CARD-DRIVER-THEORY.md:908`: delete the sentence "`setTestLineTiming()` (`SD_INCLUDE_TEST_HOOKS`) drops
  the gap byte, …is the framing described here."
- `DOCs/SD-CARD-DRIVER-THEORY.md:2277`: delete the `setTestLineTiming(ltBits)` row. Delete `:2273`
  (`setTestForceCmdCrcR1`) with W9.
- `src/regression-tests/THEORY-OF-OPERATIONS.md`:
  - **:557.** Delete the two sentences from "A forged demotion tests both outcomes (`setTestForceCmd23Demotion()`)."
    through "…one recovery proven and one read retried, the card READY, and records the stop's reply
    (`RF_READ_STOP` …)". Renumber the test references (30 → 27).
  - **:561.** Replace "The arm that leaves the CMD23 path is reached on demand by forging the byte after the last
    block (`setTestForceCmd23Demotion()`). With the CMD12 … as the paragraph above says." with "The arm that leaves
    the CMD23 path is reached only by a card that keeps sending after the last block; no hook forges it."
  - **:1003.** Replace the ForceTokenByte sentence with "A raw read handed a data error token where its start token
    is due (`setTestForceTokenByte()`, `$01..$0F`), after the card's own block was passed over, ends
    `E_BAD_RESPONSE` with no CMD12 sent (7.2.3), is not marked as a card giving no answer, and the next read
    returns the sector."
- **Driver docs in the source.** Every sentence that names a removed send or hook: the setter docs above, the endCard
  header, the readSectorOnce comments (E2, E3), the writeSectorsOnce block (E4c), the do_release_card header (E6),
  and the `clearTestErrors` doc (:10265-10270, the LineTiming sentence).
  - Also grep for "CS high for one byte to put the frame back on the byte grid": this is :24413-24415 in
    readSectorOnce's streamer-late comment. Change it to "the stop with the stuff byte's slot passed over
    (endCard(PH_READ_STREAM))".
  - Also grep for "sends the stop once more in the idle form": :24116 and :27325 area.
- `CHANGELOG.md`, `README.md` and `.release/`: there are no hook-name hits (grep run). A CHANGELOG entry for the
  removal is the release's to write. **NOT CHECKED** for CMD12 or `$FD` behaviour sentences.

---

## 6. Hot-path proof table

| Hot path | Sites changed on it | Reached only on failure? | Wire change on a healthy card |
|---|---|---|---|
| Single-block read (readSectorOnce) | E2 :24143 (fatal R1), E3 :24256 (bad token byte), E4a PH_READ_STREAM (via :24123, :24213, :24416, :24458), E7 hook sites | Yes. Each is under `resp & R1_FATAL_MASK`, `rxByte <> $FF` (not `$FE`), `cmd_r1_ms < 0`, `RX_EXPIRED`, `xfi_late`, or `#ifdef SD_INCLUDE_TEST_HOOKS` | **None** |
| Multi-block read (readSectorsOnce) | E2 :24687; PH_READ_STREAM stops (failure ends only); E7 Cmd23Demotion (hooks only) | Yes. The normal CMD12 path end calls `sendStopTransmission`, which is not edited apart from hook blocks; a confirmed stop ends with `endTransaction()` | **None** |
| Single-block write (writeSectorOnce) | :25532, :25575, :25842, :25860, :25893-25903, :26006 | Yes. Each is under R1 lost, expiry, `waitDataResponse() < 0`, a refusal (the LT block is in the refused arm), or a busy failure | **None** |
| Multi-block write (writeSectorsOnce) | :26271, :26299, :26391, :26401, :26436, :26461, :26531, :26562, PH_WRITE_MULTI | Yes. The normal path 0 (`$FD`, busy, `endTransaction()`, CMD13) is not edited; :26562 is under `resp < 0` | **None** |
| Mount/init (initCardStartup, probeCommandCrc) | E1 (the drain, not conditional); InitLine (hooks); E5 (W9, staged) | **No, for W1**, as ordered | **H1.** After the kept CMD12 and its R1 poll, the healthy mount no longer sends `pinl(cs)` followed by about 523 `$FF` with CS low (`drainWriteBlock(-1)`: 512 data, 2 CRC and up to the response window). What follows is `endTransaction()` (CS high, one `$FF`), then `waitms(CMD_RETRY_DELAY_MS)`, as at `48fa6c14`. **W9, if landed:** the healthy mount no longer sends step 4's CMD16 wrong-CRC frame (6 bytes, plus its R1 poll and end); this breaks byte-identity, hence the QUESTION |
| Unmount/stop (do_release_card) on a healthy idle card | :28825 (only when `card_state <> CST_READY`); W10 (only when `bCeil`) | Yes. Healthy and idle means CST_READY, so endCard is not reached; the busy wait returns at once, `bCeil` is FALSE, and CMD0 is sent as now | **H7: none.** The CMD0 at :28854 still goes out when `bCeil` is FALSE |

**Every endCard or endAbandonedRead reached after a fully clocked block** (the coordinator's list), after the change:

| Site | Status after the change |
|---|---|
| fetchDataRegisterOnce forged R1 (:29591) | Fixed by E8: endTransaction, no stop |
| readSectorOnce CRC mismatch | Already `endTransaction()` |
| writeSectorOnce :25860 | Fixed by E4b: no drain, PH_UNKNOWN is busy plus CMD13 |
| writeSectorsOnce dresp lost (:26401) | Fixed by E4c: path 5 |
| readSectorsOnce CMD23 verify byte not `$FF` (:24953) | KEEP. The card shows it is still sending |
| :24944 expired verify byte | KEEP. Nothing is known, so a read may be running |

None remain.

---

## 7. Crossing-197 reds that ride on a W site

| Card / test | Seen at crossing 197 | Expected after the change |
|---|---|---|
| HK11 raw_sector #34 | CMD17 fatal R1 → CMD12 (W2) drew `$08`; card reads 3 vs 1 (`_150210:917-921`) | endTransaction; one card read; green expected |
| HK11 register #23 | Forged R1 `$80`/`$FF` → status 0 vs -1, 16 sub-fails | E8: -1, no stop; green expected |
| HK11 error_injection #41 (stalled CMD17) | Stop R1 `$08` `$FF $84 $7F`, status 0 vs -1 | No CS pulse (W6). Whether card 11 still answers off-grid is **not shown**. If the R1 is still `$08` it is not confirmed (`$08` ≠ `$00`/`$04`) → unconfirmed → recovery. The test's own expectation is unchanged |
| HK11 error_injection #42 | The `$7F` limb | Limb deleted |
| HK11 and card 3 error_injection #49 | Forced `$00` dresp → TPC_RECOVER 1 vs 0 | Test deleted |
| HK11 multiblock #42 | dresp lost: drain 2 vs 1, recovery 1 | Test deleted |
| HK11 and card 3 lifecycle #29 | `$FD` + CMD12 into a card that needs a power cycle; card 3 R1 `$FF`, stop() -1 (`_162130:217-227`) | PH_UNKNOWN is a busy wait plus CMD13, with no CMD12; the check at :655 now expects 0 stops. SUCCESS expected on a released line |
| Card 3 multiblock #31 (S76) | Drain `$FF`, result 0, drain count 2, recovery ran | The init drain no longer counts, and the W5 end sends no CMD12. May go green; **not shown** |
| Not W-related | crc_validation #34 (S77), file_write #8, fsck #46/#47 (S78), the S75 count reds (register #2, test_hooks #82), the negative-build mount FAILs | Unaffected |

---

## 8. Judgement calls

- **J1. ForceTokenByte is narrowed to `$01..$0F`, not deleted.** §4 marks it GO only "outside `$FE` and
  `$01-$0F`". Keeping the error-token arm keeps the only hardware test of W3's new end (endTransaction after an
  error token).
- **J2. PH_READ_STREAM leaves a stop with no R1 (`last_cmd12_r1 == -1`) to CMD13** (rule b). Without this, every
  card-3-style silent stop would raise UNCONFIRMED where the second stop used to rescue it.
- **J3. PH_UNKNOWN is redefined, not removed and not replaced by a new phase.** This keeps eight caller lines and the
  C2 entries unchanged. The two callers with an open block go to the existing PH_WRITE_SINGLE.
- **J4. Expiry sites keep the §3 drain.** These are the CMD24 start token and CRC (PH_WRITE_SINGLE), and the CMD25
  `$FC` and CRC (path 1 / PH_WRITE_MULTI). A block that may be open is finished, and making the drain conditional
  is §3, out of scope. The W8 sites (a whole block) lose it.
- **J5. ACMD13's non-zero R2 status byte keeps its stop.** The card took the command and its block still follows
  (7.3.2.3), so the token was never seen.
- **J6. fetchDataRegisterOnce ends a refused R1 with an early `return`.** This avoids a new flag to tell it from
  ACMD13's refused R2 at the unified end. C4's acceptance is NOT CHECKED.
- **J7. Losing the "R1 read a bit late" stops is a risk.** The removed W2 stops covered a card whose clean R1 arrives
  late and reads as `$07`…`$7F`. After the change, such a card's block is left streaming under the next command
  until a later failure recovers it. The audit and Fig 7-3 rule this out. No catalogued card is recorded doing it on
  CMD17/CMD18 (NOT CHECKED against the catalog).
- **J8. The off-grid stop realignment in sendStopTransmission stays (KEEP), but loses its test** (the
  stopReplyShift limb).
- **J9. TPC slots are renumbered** rather than leaving a hole.
- **J10. bus_audit.py's probe tolerance is left in place.**
- **J11. Commented-out remnants.** Delete error_injection's TRAFFIC6 remnants. Keep multiblock's disabled
  cmd12PathStopUnconfirmed.
- **J12. raw_sector testEdgeLastSector's forged read is rewritten to expect the plain CMD23 end.** This rests on the
  verify CMD13 at the last sector tolerating `$00/$80`, which the unforged limb already asserts.
- **J13. SD_refused_write_probe is deleted outright.** Every arm depends on setTestLineTiming.
- **W10 conflict, out of scope.** At the ceiling, step 3 still waits a second ceiling after endCard reached one.
  That is existing behaviour (M territory); it is noted, not changed.
- **W9 conflicts with "mount byte-identical"** (H1). It is staged behind the QUESTION.
- **`do_debug_raw_command`'s CMD12 is a debug API**, outside W1–W10, and is untouched.
