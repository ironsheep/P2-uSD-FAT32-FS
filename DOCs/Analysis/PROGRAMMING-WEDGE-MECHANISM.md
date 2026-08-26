# Abandoning a Write Mid-Program Wedges Any Card

The driver's write busy-timeout sits **on** the SD specification's permitted ceiling rather than above it. When it expires the driver deselects the card and returns to the bus while the card may still be programming — and the specification states that a card reselected mid-program rejects every command it is given. The result is the `-6 → -3 → -8` walk that only a power cycle clears.

This document is the mechanism, and the platform it creates: **a route to producing `E_CARD_WEDGED` that needs no presence detection at all.**

**Date:** 2026-08-25 · **Driver:** `b868f7b` (v1.8.0) · **Spec:** Physical Layer Simplified Specification v9.10, `DOCs/Specs/Part1PhysicalLayer.txt`

> **Status.** The mechanism is established from the specification and from the driver source. **The decisive measurement has not been taken** — see §8. Nothing here should be built into the driver before §8.1 is measured.

---

## 1. What this document is, and what it is not

**There are two different wedges in this project's history and they have been conflated,** because both end in `E_NO_CARD (-8)` and both are cleared only by removing power. They are separate faults with separate causes.

| | Boot-traffic wedge | **Programming wedge** — this document |
|---|---|---|
| Trigger | boot-ROM traffic on shared pins P58–P61, **before user code runs** | a write whose busy period outlives our timeout |
| Card is left | mid-**read** (data transfer state) | mid-**program** (Busy state) |
| Spec escape command | **CMD12 — explicitly legal** (§7.2.8) | **none listed** (§7.2.8) |
| Population | 2 of 35 catalog cards, both counterfeit SDSC | **any card that stays busy long enough** |
| Driver present at onset? | **No** — it happens before our code executes | **Yes** — the driver witnesses every step |
| Status | **FIXED** in v1.8.0 by the CMD12 quiesce | **open** |
| Account | [`../Research/SD-CARD-WEDGE-CASE-STUDY.md`](../Research/SD-CARD-WEDGE-CASE-STUDY.md) | this document |

The last two rows are why this one is tractable and interesting. The boot-traffic wedge had to be *inferred* after the fact, because nothing of ours was running when it happened. The programming wedge happens **inside a driver transaction, with the driver watching**.

---

## 2. Applicability

You need all of the following. If any is absent, this document does not describe what you are seeing.

1. **A write was issued** — CMD24 (or CMD25) reached the card and drew a clean R1.
2. **The card accepted the data block** — `waitDataResponse()` returned `DATA_ACCEPTED ($05)`.
3. **The busy period outlived `card_write_timeout_ms`** — the driver returns `E_CARD_BUSY (-6)` with `diag_write_result == 6`.
4. **A subsequent bus operation was attempted** without a power cycle.

**Symptom signature:** `-6` from the write, then `-3 E_BAD_RESPONSE` from the next command, then `-8 E_NO_CARD` from initialization, permanently, until the card's 3.3 V rail is dropped. A serial download reset does **not** drop that rail.

**Condition 2 is not an assumption — it is proved by the return code.** `waitBusyComplete()` is reached only inside `if status == SUCCESS` (`micro_sd_fat32_fs.spin2:9001`), and `status` is still SUCCESS at that point only if `waitDataResponse()` returned exactly `DATA_ACCEPTED`. So `diag_write_result == 6` is a certificate that the card answered the command, accepted the block, reported its CRC good, and said it was programming.

---

## 3. The write transaction, and where the driver can see

`PRI writeSector()` at `micro_sd_fat32_fs.spin2:8784`.

| Stage | Code | MISO observed? | Failure code |
|---|---|---|---|
| CMD24 + R1 | `cmd()` L8285 — CS driven LOW and **kept** low; CMD24 is in the keep-asserted list | polled up to 1000 ms for bit 7 == 0 | `8` R1 timeout · `1` fatal R1 |
| `$FE` start token | `sp_transfer_8` | ignored | — |
| **512-byte payload** | streamer; MOSI smart pin torn down, 8192 SCK transitions via `WYPIN` | **NO — blind window** | *none possible* |
| 2 CRC bytes | MOSI smart pin rebuilt | ignored | — |
| Data response | `waitDataResponse()` L9232, 100 ms | yes | `2` timeout · `3`/`4`/`5` reject |
| **Busy** | `waitBusyComplete()` L9256, `card_write_timeout_ms` | yes | **`6` busy timeout ← the wedge is born here** |
| CMD13 | `checkCardStatus()` L9704 | yes | `E_IO_ERROR` |

Two structural facts fall out of this table.

**The payload is a blind window.** 512 bytes leave the host with zero feedback. A card that stops responding mid-block cannot be noticed until the data-response poll.

**CMD13 never runs on the wedge path.** It sits inside `if status == SUCCESS`, so the one command the specification designates for learning what happened during programming is not sent when programming is exactly what went wrong.

---

## 4. Mechanism

### 4.1 The busy contract

**Spec §7.2.4 (SPI mode, Data Write):**

> After a data block has been received, the card will respond with a data-response token. If the data block has been received without errors, it will be programmed. **As long as the card is busy programming, a continuous stream of busy tokens will be sent to the host (effectively holding the DataOut line low).**

> Once the programming operation is completed, the host should check the results of the programming using the SEND_STATUS command (CMD13). **Some errors (e.g. address out of range, write protect violation etc.) are detected during programming only.** The only validation check performed on the data block, and communicated to the host via the data-response token, is the CRC and general Write Error indication.

Two consequences worth stating plainly:

- **`$05` is not proof the write landed.** It reports CRC and a general write-error indication, nothing more. The driver's own comment at L9010 already says this correctly.
- **A card that is programming is *obliged* to hold DataOut low.** This is the only point in the SPI protocol where a healthy card must actively drive the line. §5.1 is built on this.

### 4.2 Our timeout is on the ceiling, not above it

**Spec §4.6.2.2 (Write), the permitted ceiling:**

> While the card should try to maintain that busy indication of write operation does not exceed 250ms in the case of SDXC and SDUC card, **if the card is not possible to maintain operations with 250ms busy, the card can indicate write busy up to 500ms** including single and multiple block write in the following scenarios:
> a) **The last busy in any write operation up to 500ms** including single and multiple block write.

**And the same section's Application Notes:**

> The host should use a **fixed** timeout for write operations **rather than using a timeout calculated from the R2W_FACTOR parameter**.

> **It is strongly recommended for hosts to implement more than 500ms timeout value** even if the card indicates the 250ms maximum busy length.

**What the driver does:**

| Path | Code | Value | Against the spec |
|---|---|---|---|
| SDHC / SDXC | L9954 | `500` ms, commented **`' 500ms write timeout (2x spec for margin)'`** | ⛔ **Exactly the permitted ceiling — zero margin.** The spec says implement *more than* 500 ms |
| SDSC | L10001 | `(card_read_timeout_ms << r2w_factor) #> 250 <# 30_000` | ⛔ The R2W_FACTOR calculation the Application Note says not to use |

**The comment at L9954 is wrong, and the error is consequential.** 250 ms is the figure a card *should try to maintain*. 500 ms is the ceiling it is *permitted to reach* for the last busy in any write — which is precisely the busy our single-block CMD24 path waits on. We are not at 2× margin. We are sitting on the line, against an Application Note that says to clear it.

*Corroboration on magnitude:* the same section sets UHS-II busy after a Data Burst at a maximum of 1 second. One second is the longest legitimate busy the specification contemplates anywhere.

### ✅ 4.3 CONFIRMED ON HARDWARE, 2026-08-26 (session 79) — **and it survived a false refutation**

**Two-limb test, the delay as the only variable, on card `$0000_0F14`:**

| arm | reselect timing | result |
|---|---|---|
| **A** | prompt — **nothing printed in between** | **`-3 E_BAD_RESPONSE`** |
| **B** | after ~1.3 ms of debug output | **`0` — success** |

**A prompt reselect during programming IS rejected, exactly as §7.2.4 states.** Step 5 is real.

⛔ **SESSION 78 APPEARED TO REFUTE THIS, AND THE REFUTATION WAS AN INSTRUMENT ARTEFACT.** That run
reported the reselect succeeding — because between abandoning the write and issuing the reselect
the instrument printed five debug lines: 262 characters at 2 Mbaud ≈ **1.31 ms**, against a card
abandoned at 43 of a typical 131 polls and holding roughly **0.6 ms** of programming still to run.
**The card finished inside our own transcript.** Arm B reproduces that exactly, which is what
identifies it as the cause rather than merely explaining it away.

*The driver was checked before being blamed: `cmd()` does not wait for not-busy before sending, so
the reselect is genuinely prompt once nothing is printed in front of it.*

### ✅ 4.3b THE WEDGE IS TRANSIENT, NOT TERMINAL — **and this is the actionable half**

`initCardOnly()` returned **0** after the rejected reselect. **This finding never depended on the
timing artefact and survives session 78 intact.**

> **The driver currently returns `-6` and stops, in a situation from which re-initialisation
> recovers.** That is a live opportunity, not a conformance nicety.

### 4.3 The return to the bus is what makes it a wedge

This is the heart of it. **Spec §7.2.4:**

> While the card is busy, resetting the CS signal **will not terminate the programming process**. The card will release the DataOut line (tri-state) and continue with programming. **If the card is reselected before the programming is finished, the DataOut line will be forced back to low and all commands will be rejected.**

**Spec §7.2.8 (Error Conditions):**

> A command may be rejected in any one of the following cases:
> - It is sent while the card is in read operation (except CMD12 which is legal).
> - **It is sent while the card is in Busy.**

Now trace what happens today to a card that legitimately needs 520 ms — which §4.6.2.2 expressly permits:

1. Card asserts busy and programs normally.
2. At exactly 500 ms the driver gives up: `pinh(cs)`, `diag_write_result := 6`, return `-6`.
3. Dropping CS does **not** stop the program. The card tri-states DataOut and keeps going.
4. The caller comes back and issues the next command. The card is reselected mid-program.
5. DataOut is forced low and **the command is rejected** → `-3 E_BAD_RESPONSE`.
6. Initialization is attempted → `-8`. Power cycle required.

**A healthy, slow, conforming card is declared dead at the ceiling and then wedged by our own return to the bus.** The driver's exit is not neutral: deselecting is the specific act that arms step 5.

### 4.4 Why there is no CMD12 equivalent here

The §7.2.8 list carries exactly one exception, and it is on the **read** case: *"except CMD12 which is legal."* That exception is what made the boot-traffic wedge fixable by a single command.

**The Busy case has no listed exception.** §7.2.4 does note that CMD0 *"will terminate any pending or active programming operation. This may destroy the data formats on the card"* — but CMD0 is itself a command, and commands are rejected while busy. That collision is the structural reason this wedge has no one-command fix, and it is consistent with the bench result: the P1.4-R recovery ladder recovered nothing at any rung.

---

## 5. The platform

### 5.1 The busy period is the positive presence assertion D1 has been missing

The D1 campaign has spent the year trying to separate *present but wedged* from *empty socket*, using fields captured at initialization. Normalised to raw MISO, the three states are identical on every field `getLastInitProbe()` captures:

| State | raw MISO after flush | `flush_extra` | `cmd0_response` |
|---|---|---|---|
| Healthy card seated | 1 | 0 | 1 |
| **Wedged card present** (`$0000_0E2F`) | 1 | 0 | **0** |
| **Socket empty, warm** | 1 | 0 | **0** |

`miso_held` is the inverted flag (`miso_held := (pinr(miso) == 0)`), so it reads **0 in all three rows** — the *"presence is certain"* condition documented at L2846 never fires. Wedged and absent are the same observation. This is not a gap in the instrument; it is a property of the bus. A wedged card by definition stops answering CMD0, and a deselected card tri-states DataOut per §7.2.4.

**Every one of those readings is taken from an idle line.** That is the flaw. An idle line is exactly where a present card and an absent one look alike.

**The busy period is the one place in the entire SPI protocol where a healthy card is *required* to actively drive MISO low** (§4.1). And it is already happening, in the write path, every time — recorded nowhere.

### 5.2 The wedge does not need to be detected. It needs to be remembered.

Inside one driver session the driver witnesses this chain:

| | Event | What it establishes |
|---|---|---|
| **W1** | CMD24 clean R1, `waitDataResponse()` returns `$05` | The card actively drove MISO to send that token |
| **W2** | `waitBusyComplete()` runs the full timeout; MISO never releases | **The card held DataOut LOW for the entire timeout — sustained active drive** |
| **W3** | `pinh(cs)`, return `-6`; card may still be programming | We left |
| **W4** | Next command → `-3` (§7.2.8, rejected while Busy) | |
| **W5** | Initialization → `-8`, reported as *no card* | |

**W2 is presence proved by half a second of the card holding a line down.** An empty socket cannot produce it. By W5 the driver has forgotten W2 entirely and tells the user their card is not there.

The driver's own comment at L1292 already names the walk — *"A card that goes busy mid-write and wedges walks -6 -> -3 -> -8"* — and concludes the states are *"not currently distinguishable."* **They are distinguishable. Just not by looking at the card.**

### 5.3 The mix that produces `E_CARD_WEDGED`

Latch at W2 — the abandoned LBA plus the measured busy duration — and consult it on subsequent failure:

| Latch | Current outcome | Report | Meaning |
|---|---|---|---|
| clear | init gets no response | **`-8 E_NO_CARD`** | genuinely indeterminate, and saying so is honest |
| **set** | init gets no response | **`-9 E_CARD_WEDGED`** | card was demonstrably present N ms ago; we left it mid-program |
| set | next command `-3` | `-3`, latch holds | wedge in progress |
| **set** | ⭐ **next command SUCCEEDS** | clear latch; `-6` stands as a warning | **the card finished after we gave up — our timeout was too short** |

**This gives `E_CARD_WEDGED` a contract that can actually be kept:** *"a write was abandoned mid-program in this driver session, and the card has not answered since."* Not "the card is wedged" in general.

**It structurally cannot reproduce the v1.8.0 failure.** That detection told a user with an empty socket that their card was present and wedged. An empty socket cannot produce W1 or W2, so it can never set the latch, so it can never be reported as wedged.

### 5.4 The fourth row is the one that matters

The fourth row does not exist today and cannot be reached today. It requires both the extended timeout **and** not walking away at expiry.

**It is the row that decides whether `-6` describes a card fault or a driver fault.** If cards are observed finishing after we gave up, then `-6` is a false accusation, the wedge is ours, and the fix is the timeout rather than a new error code.

---

## 6. What this does not give

**Coverage.** `-9` would cover only wedges the driver caused or witnessed. The boot-traffic wedge happens before our code runs, so no latch is possible and those correctly remain `-8`. (Largely moot — the CMD12 quiesce fixed that class in v1.8.0.)

**Lifetime.** The latch lives in DAT. It dies when the binary is reloaded, not when the card loses power — and a serial download does **not** drop the card's 3.3 V rail. So a warm reload after a wedge loses the latch and reports `-8` again while the card is still wedged. This is a limitation to document, not to engineer around.

**Finality.** Extending the timeout shrinks the population that ever reaches W2. The `-9` machinery should be built expecting a rare terminal condition, not a common one.

---

## 7. Consequences for open items

### 7.1 D1 (`#110`) stops being shape-determining

D1 was ranked first because `E_CARD_WEDGED`'s existence hung on whether presence could be detected at initialization. **If `-9` is scoped to witnessed wedges, it needs no initialization-time presence detection at all.**

D1 shrinks to a smaller and non-blocking question: *can we improve `-8`'s accuracy for wedges we did **not** witness?* Still worth answering. No longer decides driver shape. No longer gates anything.

### 7.2 This is a release-gate item, not backlog

**Classification: USER-AFFECTING.** A host that times out at the specification's permitted ceiling can declare a conforming card dead and then wedge it by returning to the bus. No counterfeit or damaged card is required — only a card that uses the busy allowance the specification grants it. That is a silent failure reachable in normal use, and it needs a `PUNCH-LIST.md` entry carrying that Class line.

### 7.3 It is a driver change, so it batches

Roster moves, bench re-parades. It belongs with the Phase 2 driver change, not ahead of it. `DBG-COMMENT-RESIDUE` (`#114`) should ride the same roster move.

### 7.4 Recommended shape of the change

Extension and instrumentation are close to worthless separately — extending without recording the actual busy duration moves the cliff and teaches nothing; instrumenting without extending measures a window already known to be too short. **Land them together:**

1. **Fixed 1000 ms** write busy timeout. Above every ceiling in §4.6.2.2 including all four 500 ms scenarios; corroborated by the UHS-II 1 s figure; bounded. Not 30 s — hanging a 350 MHz cog that long is 10.5 billion wasted cycles against the cog-independence principle, for no conformance gain.
2. **Drop the SDSC R2W_FACTOR calculation** in favour of the same fixed value, per the Application Note.
3. **Record the busy duration and poll count** in `waitBusyComplete()` — two LONGs, zero bus time.
4. **Do not deselect-and-return at expiry.** Either stay off the bus until an explicit recovery, or keep CS low and keep clocking, which is the state the card expects during busy. Deselecting is what arms the rejection at step 5 of §4.3.
5. **Latch W2** — abandoned LBA plus measured duration — and produce `-9` per §5.3.

**Cost, stated:** on a genuinely dead card the caller now stalls twice as long. It bites only on failing writes. Correctness wins.

### 7.5 Optional strengthener — the reselect probe

§7.2.4 guarantees that a CS-high/CS-low toggle during busy forces DataOut back low if the card is still programming, and that the toggle **does not abort the program**. That makes it a non-destructive, spec-backed, *active* presence test, available only inside the busy window.

It would upgrade `-9` from *we remember* to *we remember and the card just re-asserted*. The latch alone is sufficient; this is available if `-9` should stand on a live measurement rather than only on session history.

### 7.6 A separate false-green, found on the way

`checkCardStatus()` runs only `if cmd13_reliable OR test_force_cmd13` (L9717). On a card flagged `CW_CMD13_UNRELIABLE` at initialization, the driver **skips the only spec-designated check for programming errors** (§4.1) and returns SUCCESS. Independent of everything above; worth its own punch-list entry. Not applicable to `$0000_0E2F`, whose `cardWarnings()` is `$00`.

---

## 8. What must be measured before any of this ships

### 8.1 How long does `$0000_0E2F` actually stay busy? — THE DECISIVE ONE

**We have never measured this, because we stop asking at exactly the moment the specification says not to stop asking.** Instrument `waitBusyComplete()`, raise the ceiling, and record the number.

| Outcome | Conclusion |
|---|---|
| Releases at any duration | **`-6` was our defect.** The card is slow, not broken. The wedge was manufactured by our timeout |
| Never releases at 1 s, 5 s, 30 s | The card is genuinely gone. `-6` is correct and `-9`'s contract is a card condition |

**Until this number exists, "the write failure is the card" is a conclusion drawn from inside the window we are about to widen.** It should not be treated as settled.

⚠ **This is not a free bench run — there is no instrument for it yet.** `card_write_timeout_ms` has a public getter (`getWriteTimeout()`, L2723) and **no setter**; no `debugSet*` knob reaches it. Measuring §8.1 therefore requires a driver change, which moves the roster and forces a re-parade.

**Recommended sequencing — measure before committing to the fix.** Add `debugSetWriteTimeout(ms)` alongside the existing `debugSet*` family, and land the busy-duration recording (§7.4 item 3) with it. That is a *measurement enabler*, not the fix: it lets §8.1, §8.2 and §8.4 all be answered on real cards before the timeout value, the exit behaviour and the `-9` latch are decided. It mirrors how `debugSetAlignDelayOffset()` opened the phase campaign without pre-committing to an answer. Both changes are debug-surface only and leave the default behaviour identical.

### ✅ 8.2 MEASURED, 2026-08-26 (session 77) — **and the limb is SPIKY, which changes how §4.3 may be argued**

**Two runs, same card (`$0000_0F14`), minutes apart, 20 single-sector writes each:**

| | run 1 | run 2 |
|---|---|---|
| typical | 18/20 at **0–1 ms**, 134–187 polls | same |
| second-worst | 4 ms / 632 polls | 4 ms |
| **worst** | **42 ms / 7,485 polls** | **none above 4 ms** |

**No ordinary write hit the ceiling in either run** — the priority check is clean, and that is the
headline.

⛔ **BUT THE MAXIMUM IS A DRAW FROM A LONG TAIL, NOT A PROPERTY OF THE CARD.** The instrument
originally divided the ceiling by the run's worst sample and called it a *headroom factor*; it
printed **~11×** and **~125×** on those two runs. **A number that swings tenfold between identical
runs reads as a safety margin and is not one.** It has been removed rather than caveated, and the
instrument now quotes **median and percentiles**, with the max labelled as the largest draw.

**Consequences that reach the mechanism argument:**
- **§4.3 assumes a program time you can bracket. This card's varies 42× between samples.** Any
  threshold argued from "typical" must survive the tail.
- **Session 76's single data point (1 ms / 151 polls) was a typical sample and understated the
  tail by 42×.** One measurement was never going to be enough, which is why `N_SAMPLES` is now 100.

### ✅ 8.2b ANSWERED — **program time does NOT scale with sector count**

Eight sectors took **92 and 93 polls** across the two runs — **fewer than a typical single-sector
write** at 134–187. **Multi-block writes pipeline; program time is per-transaction.** Reproduced
twice.

*This refuted a design assumption of the provocation itself*, which used a burst write to buy a
longer busy window and was buying a shorter one.

### ⛔ 8.5 THE MILLISECOND CEILING CANNOT PROVOKE THIS AT ALL — a structural limit, not a tuning miss

Session 77's phase 3 set the ceiling from the observed max (4 ms → 3 ms) and fired at a write that
took 1 ms. The bench read that as *chase the typical, not the max* — right, and the reason is
deeper than the statistic:

> **18 of 20 samples are 0–1 ms; `debugSetWriteTimeout()` floors at 1 ms; the deadline expires only
> AFTER 1 ms has elapsed. So a time ceiling can undercut a 2 ms program and nothing shorter.
> THE AXIS IS TOO COARSE.**

**Poll count is the fine axis** — that same 0–1 ms spans 134–187 polls. `debugSetBusyPollLimit()`
abandons the wait after N polls, landing mid-program on a typical sample **by construction rather
than by luck**. Default 0 leaves shipped behaviour unchanged, and it sets the same
`last_busy_timed_out` flag the real timeout does, because it is reproducing the same event.

### 8.2 The healthy limb

The busy-duration distribution across the drawer. Per [[feedback_measure_both_limbs_before_shipping]], no threshold ships on the pathological limb alone. This rides free on any seating — it is read-adjacent and costs one write per card.

### 8.3 The reselect probe on our hardware

§7.2.4 says the card forces DataOut low on reselect. Confirm it on this bus before building on it.

### 8.4 Does a slow-but-healthy card exist in our drawer?

The entire §4.3 argument predicts one is possible. **We have never observed one.** If the fleet's busy durations all sit far below 250 ms, the conformance defect is real but currently unexercised — which changes its urgency, not its correctness.

---

## 9. Evidence ledger

**Measured at the bench:**

- `$0000_0E2F`: `CMD24 → -6 E_CARD_BUSY → -3 → -8 → -8 → power cycle`, reproducible on demand
- Three cards, two vendors, one socket, one day: only `$0000_0E2F` fails; `$5BFE_CCD8` (independent silicon) passed both writes through the same tool sequence with no power cycle between
- P1.4-R recovery ladder: not recovered at any rung
- D1 field table in §5.1 — wedged, healthy and empty identical on all captured fields
- `$0000_0E2F`: `perm_wp=0`, `tmp_wp=0` (write-protect hypothesis dead); negotiates high speed cleanly at 43 750 kHz with `crc_hs=0/0`
- `$0000_0E2F` anomaly: first 512 B read **19 821 µs** against 754 µs moments later — ~26× its own next read, ~20× every other card in a 35-card census. Recorded, not explained

**Established from the specification (`DOCs/Specs/Part1PhysicalLayer.txt`):**

- §7.2.4 busy contract, CS-reselect behaviour, CMD0-terminates-programming
- §7.2.8 rejection list and the CMD12-only exception
- §4.6.2.2 the 250/500 ms ceilings, both Application Notes, the UHS-II 1 s figure

**Established from the driver source:**

- `diag_write_result == 6` proves `DATA_ACCEPTED` was received (§2)
- The blind payload window and the skipped CMD13 (§3)
- The two timeout paths and the incorrect comment (§4.2)
- The `cmd13_reliable` gate (§7.6)

**Reasoned, NOT measured — flagged as such:**

- That a slow-but-healthy card would be killed by the 500 ms ceiling. No such card has been observed
- That extending the timeout would change any observed outcome
- That the reselect probe behaves on our hardware as §7.2.4 describes
- That `$0000_0E2F` would or would not return at a longer timeout — **§8.1**

---

## 10. Corrections to claims standing in the repository

| Where | Claim | Correction |
|---|---|---|
| `micro_sd_fat32_fs.spin2:9954` | `' 500ms write timeout (2x spec for margin)` | 500 ms is the **permitted ceiling** for the last busy in any write (§4.6.2.2 a), not 2× a 250 ms limit. Margin is zero, and the Application Note asks for more than 500 ms |
| `micro_sd_fat32_fs.spin2:2723` | **`getWriteTimeout()` docstring:** *"SDHC/SDXC: Fixed 250ms per spec"* | ⛔ **A public API docstring that states the opposite of what the code does** — L9954 sets `500`. Same defect class as the `debugClearRootDir()` docstring that shipped in v1.6.0 and motivated the release gate. Fix regardless of the mechanism work |
| `micro_sd_fat32_fs.spin2:10001` | SDSC timeout computed from R2W_FACTOR | §4.6.2.2 Application Note: use a fixed timeout rather than one calculated from R2W_FACTOR |
| `micro_sd_fat32_fs.spin2:1292`, `:2279` | *"The two are not currently distinguishable"* | True of initialization-time observation. **Not true of the session as a whole** — §5.2 |
| `SOCKET-SHMOO-RUN-NOTES.md` §2 (session ~15) | *"The write failure is the card."* Recorded as measured on three units | The three-card comparison stands. But the conclusion is drawn from inside a window §4.2 shows to be at the specification's ceiling, and §8.1 has never been run. **Scope it to: `$0000_0E2F` fails where two other cards succeed, at our current timeout** |
| D1 framing, task `#110` | D1 determines whether `E_CARD_WEDGED` can exist | Only for wedges we did not witness. §7.1 |

---

## 11. Related

- [`../Research/SD-CARD-WEDGE-CASE-STUDY.md`](../Research/SD-CARD-WEDGE-CASE-STUDY.md) — the *other* wedge: boot-traffic, fixed in v1.8.0
- [`SPI-BUS-STATE-ANALYSIS.md`](SPI-BUS-STATE-ANALYSIS.md) — bus state at transaction end. ⚠ Its pin-state table dates from 2026-01-16 against a different driver revision; treat as a claim to re-verify
- [`CMD13-ROOT-CAUSE-ANALYSIS.md`](CMD13-ROOT-CAUSE-ANALYSIS.md) — CMD13 R1 parsing, background to §7.6
- [`../cards/gigastone-astc-64gb-0E2F.md`](../cards/gigastone-astc-64gb-0E2F.md) — the specimen's record
- `DOCs/Plans/PUNCH-LIST.md` — entries owed per §7.2 and §7.6
