# The SD-bus write logger: a decoding mode of the bus instrument — design (2026-12-05)

**Revision 1 (2026-12-05).** This is a design. No code has been written for it, and nothing in it has been built or measured.
Every figure is cited to a file and line, to a P2KB key, or to the arithmetic shown beside it. A clock count marked
"estimate" is a sum of per-instruction clocks from P2KB. No build has confirmed it. What was not checked is in §14.

**The owner's goal (Stephen, 2026-12-05):** *"Capture the addresses of all blocks modified on the device, so we can
audit all of those blocks independently. I just need the list of addresses and what command was run against that
address. Anything else that would be useful in that same capture for this kind of analysis would be helpful, but that's
the minimum."* He wants the data blocks left out of the capture. The mode gets a chapter in the instrument's user's
guide, with set-up examples.

**Scope (the owner, relayed by the coordinator, 2026-12-05).** This project builds and certifies the logger for the
**microSD card only**. The SPI flash on the same P2 Edge pins belongs to the flash agent, who will build and test its
decoder. This design therefore:
- keeps a protocol field and an extension point, so a flash decoder can be added later;
- describes flash in one short section (§10);
- puts no flash decoder in the build plan and no flash frames in our certification;
- keeps one hard flash rule for our no-card pattern test, because the flash shares the pins and holds a program
  (§9.1).

**What this builds on.** The bus instrument as built: `src/regression-tests/isp_bus_monitor.spin2` (3,909 lines) and
its design, `DOCs/Plans/BUS-RECORDER-INSTRUMENT-DESIGN-2026-12-04.md` (revision 6, which matches the build). Below,
"the instrument design" means that document, cited by section. A bare `:N` means a line of `isp_bus_monitor.spin2`.
"Spec" means the SD Physical Layer Simplified Specification v9.10, cited by line of its text copy,
`DOCs/Specs/Part1PhysicalLayer.txt`. "Driver" means `src/micro_sd_fat32_fs.spin2`.

---

## 0. The decisions on one page

| # | Decision | Where |
|---|---|---|
| D1 | **A live decoder, not a sampler.** One P_SYNC_RX smart pin, the *receiver*, shifts MOSI in byte by byte on SCK. A cog on cog 7 decodes command frames and data tokens, and it keeps a 16-byte record for each command. It skips data blocks by their length and never stores them. | §1, §5 |
| D2 | **On the stock Edge socket, one jumper wire from P61 (SCK) to P55.** The receiver on P56 takes MOSI from P59 (+3) and SCK from P55 (−1). No pin within 3 of both P59 and P61 is free, and no observer chain helps (§2.3). The other way, a decoder cog behind the ring recorder with no wire, was worked out and rejected (§2.4, §2.5). | §2 |
| D3 | **A build switch, `BUS_LOGGER`, given together with `BUS_INSTRUMENT`.** It cannot be combined with the ring (`BUS_RECORDER`) or the one-shot (`BUS_ONESHOT`): `#error`. All three use cog 7. On the Edge the logger's receivers sit on P56 and P57, the ring's observers. | §3 |
| D4 | **The declaration** carries `LOG_PROTOCOL` (1 = SD, the only value this build takes), `LOG_RX`, `LOG_CLK_PAD`, `LOG_RX_MISO` (−1 = none) and `LOG_DEPTH`, besides the existing `BUS_MOSI`, `BUS_SCK`, `BUS_CS` and `BUS_MISO`. Defaults: the Edge with the jumper. | §3.2 |
| D5 | **Framing.** The receiver is reset at every rise of CS, and SD frames are found again in software at every command, by searching for the start bit after idle `$FF`. A frame whose start cannot be found writes a LOST record and is never read as an address. | §5.3, §5.5 |
| D6 | **The record**: 16 bytes. It holds the CT stamp, the record type, how the command ended, flags, the CRC byte as sent, the opcode, the 32-bit argument, the count of complete blocks, and a 16-bit fold of the CRC16s the host sent with those blocks. Records are written in order into a linear DAT buffer, and are counted, not written, once it is full. Default `LOG_DEPTH` 65,536 bytes holds 4,096 records. | §6 |
| D7 | **The API is the instrument's**: `setOutput`, `arm(TRIG_CALLER, 0)`, `trigger`, `note`, `freeze`, `finish`, `printAll`, `stop`, `adopt`. The error codes are the same, plus `E_PROTOCOL` (−216) and six new pin rules (11–16) under `E_PINS`. | §7 |
| D8 | **The host**: `tools/log_decode.py`. It checks each frame's CRC7, prints one line per command (`CMD25 WRITE_MULTIPLE_BLOCK sector 32768 x8 end=$FD crc7=ok`), and gives the list of addresses changed, merged into ranges and marked complete or INCOMPLETE. Its self-tests live in `tools/test_log_decode.py`. | §8 |
| D9 | **Certification uses known answers only.** (a) A no-card apparatus program drives known SD frames: a bad CRC7, a write cut short by a rise of CS, a CMD25 of k blocks, an erase range. A hard flash-safety rule governs the pattern. (b) A card program makes known raw writes and an erase, and the logger's list must equal the program's own list exactly. | §9 |
| D10 | **Build order**: L1 the cog and API, L2 the host, L3 the apparatus, L4 the card program and the example, L5 the bench certification, L6 the optional MISO receiver, L7 the guide. No existing binary changes. | §12 |

**Recommendation between the two Edge set-ups (§2.6): A, the jumper.** It decodes in real time with margin. It keeps
only records, so it runs for as long as the record memory lasts. It needs no change to the audited ring loop. B
cannot see the ring's write position while a segment is open (the code publishes it only at the close). B could not
keep pace even if it could see it: about 4× slower than the ring fills (an estimate). And the ring cannot hold a
CMD25 run.

---

## 1. What the logger records, and from which wire

### 1.1 MOSI carries everything the minimum needs

**The commands and the write data both travel from the P2 to the card on MOSI.**
- A command is 6 bytes on MOSI. It starts with a start bit 0 and a transmission bit 1, then a 6-bit index, a 32-bit
  argument, a 7-bit CRC7 and an end bit 1 (spec :27855-27888).
- A write's data block also goes out on MOSI:
  - a single-block write is the start-block token `$FE` (spec :29057-29059), 512 data bytes and a 16-bit CRC
    (spec :29061-29062);
  - each block of a multi-block write starts with `$FC` (spec :29064-29067), and the run ends with the Stop Tran
    token `$FD` (spec :29069-29071, :27662-27663).
- Read data comes back on MISO while the host clocks `$FF` on MOSI (spec :27495-27500).

So a receiver on MOSI alone sees every command, every write token, and how many blocks each write carried. MISO adds
only the card's answers (§1.3).

**Byte alignment.** Every command and data token is aligned to 8-clock boundaries counted from the fall of CS (spec
:27218-27221). The driver sends whole bytes only. Commands and polls go through `sp_transfer_8` and
`sp_transfer(-1,8)` (driver :21708, :21716), and data blocks go through the streamer bursts. A burst short by half a
byte did once misframe every later byte (task 209, `CLAUDE.md`, "the other-data-pin clear"), so the logger must
survive a misframed byte (§5.5).

### 1.2 What changes a card, and what the logger does with each

| Command (spec) | What it changes | What the logger does |
|---|---|---|
| CMD24 WRITE_BLOCK (:28429-28432) | one block at the argument | waits for `$FE`, skips 512 + 2 bytes and keeps the 2 CRC bytes; records blocks = 1 |
| CMD25 WRITE_MULTIPLE_BLOCK (:28433-28436) | consecutive blocks from the argument | counts `$FC` blocks, skipping 514 bytes each, until `$FD`, a new command, or a rise of CS |
| ACMD23 SET_WR_BLK_ERASE_COUNT (:28710-28714) | after a CMD25 stopped early, the blocks it named but never received are "undefined (can be either erased or still have the old data)" (spec :6352-6354) | recorded as a command; the host widens the next CMD25's changed range to N blocks, marked "possibly changed" (§8.3) |
| CMD32, CMD33, CMD38 (:28470-28490, :28524, :28545-28547) | the range CMD32..CMD33, erased by CMD38. Any command out of sequence, except SEND_STATUS, resets the sequence (spec :6383-6386) | recorded; the host pairs them (§8.3) |
| CMD27 PROGRAM_CSD (:28437-28438) | the CSD | waits for `$FE` and skips 16 + 2 bytes (the CSD is 16 bytes, spec :27767-27769) |
| CMD42 LOCK_UNLOCK (:28526, :28549-28557) | the lock state; block length set by CMD16 | waits for `$FE` and skips the last CMD16 argument + 2 |
| CMD56 GEN_CMD, argument bit 0 = 0 (:28591-28607) | vendor data | waits for `$FE` and skips 512 + 2 |
| CMD0, CMD6 (mode 1), CMD16, CMD59, CMD12, CMD55 | context: a reset aborts programming in progress (spec :27720-27722); CMD12 stops a run | recorded |
| every other command (CMD17, CMD18, CMD13, …) | nothing | recorded for context unless the keep mask drops it (§3.2) |

**The driver sends only CMD24 and CMD25 among the data writes, plus the erase triple.** Its command table holds no
CMD27, CMD42 or CMD56 (driver :1146-1166). Its write and erase call sites are:
- CMD24 at :23434;
- CMD25 at :24082, and again from the next block after a CRC refusal at :24248;
- CMD32, CMD33 and CMD38 at :27242, :27256 and :27270, reached only from `debugEraseBlock()`. That needs
  `SD_INCLUDE_TEST_HOOKS` and a mounted filesystem (driver :10853-10883).

Each of them sends `sector << hcs`, so an SDSC card gets a byte address. The logger keeps the raw argument, and the
host converts it (§8.2).

**A write is "sent", not "programmed".** With MOSI alone the logger knows a block was sent to the card in full. It
does not know the card accepted it. The card's answer is the data-response token on MISO (spec :29038-29046). That is
what the optional MISO receiver adds (§1.3). The list is meant to be audited independently anyway, by reading each
block back.

### 1.3 The optional MISO receiver

A second receiver on MISO, clocked by the same SCK, adds four things:
- the R1 of each command: the first byte with bit 7 clear after the frame (driver :21665-21667);
- each block's data-response token (`xxx0sss1`, accepted `010`, CRC error `101`, write error `110`; spec
  :29040-29046);
- the busy time after the last block, during which the card holds MISO low (spec :27654-27656);
- the busy time after CMD38 (spec :27724-27727).

It is optional, and it comes after the MOSI-only logger is certified (L6, §12). On the Edge with the jumper it sits
on P57: A = P58 (+1), B = P55 (−2) (§2.2).

---

## 2. Getting SD on the stock Edge socket: two ways compared

### 2.1 The geometry

The Edge card socket is MISO P58, MOSI P59, CS P60 and SCK P61 (`p2kbHwEdgeStandardModuleEdgeStandardModule`,
`microsd_socket`; `:420-423`). A P_SYNC_RX receiver takes its data on A and its clock on B. Each input reaches only
this pin or a pin 1, 2 or 3 above or below it (`p2kbArchSmartPin11101SyncSerialReceive`, `clock_routing`;
`p2kbPasm2Wrpin`, `input_selectors`). So a receiver for MOSI and SCK must lie within 3 of P59 **and** within 3 of
P61, that is in P58..P62:
- P58, P59 and P60 are bus pins. The driver runs P58 as its own P_SYNC_RX and P59 as P_SYNC_TX, and it drives P60 as
  CS (driver :20152-20154, :21710). A receiver there would replace the driver's mode.
- P61 is SCK itself.
- P62 is the debugger's transmit pin, `DEBUG_PIN_TX` (`p2kbSpin2SpecialConfigurationSymbols`, cited at the
  instrument design §1A.1), and the Prop Plug's RX line (`p2kbHwEdgeStandardModuleEdgeStandardModule`,
  `alternative_functions`).

**So the stock socket offers no free receiver pin for SCK and MOSI together.** The two ways below answer that.

### 2.2 Way A: one jumper from P61 to a free pin

A short wire from P61 to P55 brings SCK to a pin the receivers can reach:

| Receiver | Pin | A (data) | B (clock) |
|---|---|---|---|
| MOSI (required) | P56 | P59, relative +3 | P55, relative −1 |
| MISO (optional, §1.3) | P57 | P58, relative +1 | P55, relative −2 |

- **P55 is the best pad.** P54 is the debugger's receive pin in this project's programs (`.claude/rig-state:401-403`).
  P53 is reachable from P56 (−3) but not from P57 (−4).
- **The receivers drive nothing.** In a non-DAC smart-pin mode with TT = %00, the output is "disabled regardless of
  DIR" (`p2kbArchSmartPins`, `tt`, `P_TT_00`). On the P2-EC, P56 and P57 are buffered LED pins whose buffer "presents
  a high-impedance connection" (`p2kbHwEdgeStandardModuleEdgeStandardModule`, `led_pins`). The ring already uses
  them as observers (`:442-443`).
- **The logger never configures P55.** It must be a pin the user's design leaves as a plain input: smart mode off,
  DIR low, which is its state after reset.
- **The jumper touches the bus.** It is a stub on the SCK line. This project once fitted a 100 Ω jumper from P61 to
  P57 (`.claude/rig-state:365-379`; absent now, verified at c78). It also removed its pad wires after "the landed pads
  gave signal trouble" (the instrument design §1A.4). Whether the stub is acceptable is measured in the certification
  (§9.3, item H4). It is not assumed.
- **One timing point the jumper sharpens.** The driver's MOSI is a P_SYNC_TX clocked by SCK (driver :20153). It puts
  each new bit out "two internal clock cycles after registering a positive edge" and holds it steady for those two
  clocks (`p2kbArchSmartPin11100SyncSerialTransmit`, `bit_timing`). The receiver therefore samples **pre-edge**
  (X[5] = 0, "no hold time required of the sender", `p2kbArchSmartPin11101SyncSerialReceive`, `x_register`).
  Through the jumper SCK reaches the receiver later than MOSI does. If that delay exceeded about two sysclks
  (6.25 ns at 320 MHz), the receiver would take the next bit. The apparatus pattern drives MOSI's change at once
  after SCK's rise, the worst case, to measure it (§9.1).
- **The ring is unaffected.** The ring build and the logger build can both run on the jumpered rig, one at a time
  (§3.1).

### 2.3 Can an observer be chained to avoid the wire? (P2KB, and the geometry)

**What P2KB says.**
- Every selector's source is named as a pin's **"read state"**: "x001 relative +1 pin's read state" for A and for B
  (`p2kbArchSmartPins`, `input_routing`; `p2kbPasm2Wrpin`, `input_selectors`).
- What comes out of a pin's own selector and %FFF logic is named separately, as **"the resultant 'A'"**, which "will
  drive the IN signal in non-smart-pin modes" (`p2kbArchSmartPins`, `in_signal_semantics`, `when_smart_pin_mode_is_OFF`).
- The same file names "this pin's read state" as distinct from "this pin's OUT bit", and from "the pin as registered"
  for TESTP (`p2kbArchIoPinTiming`, `reading_a_driven_pin`).
- **Nowhere does P2KB say that a selector sees a neighbour's resultant A.** A chain (pin X observes P61 through its
  A selector, and the receiver's B selects X) is therefore **not documented**. Read literally, a selector sees the
  neighbour's pad. This design assumes no chaining (§14 records it as not measured).

**The geometry, assuming chaining did work.**
- SCK on P61 can be observed only from P62 or P63; P58, P59 and P60 are bus pins.
- A receiver that also reaches MOSI P59 and is not a bus pin or P62 must be P56 or P57.
- P56's selectors reach P53..P59, and P57's reach P54..P60. Neither reaches P62 or P63.
- A second hop would go from P62 or P63 to a pin within 3 of the receiver, which means P59 or P60, both bus pins.

**So no chain, of any length, brings SCK to a MOSI receiver on the stock Edge.** The only no-wire receiver is P62
itself (A = P59 at −3, B = P61 at −1). That takes the debugger's transmit pin and the Prop Plug's line. A program on
it would need its output moved to other pins, and the host would need another link to read it. That is a wire by
another route, so it is not offered.

### 2.4 Way B: no wire; the ring records, and a decoder cog consumes its segments

**The idea.** Keep the certified ring recorder. Its observers see MOSI (P56), MISO (P57), CS (P60) and SCK (P63),
and the streamer samples all four lanes together (the instrument design §1A.2). A second cog reads each closed segment
from the ring as it fills, finds the rising edges of SCK, takes MOSI at each, decodes the frames, keeps only command
records, and drops the samples.

**Worked out from the code:**

1. **The decoder cannot read a segment while it is open.** In the ACTIVE loop the ring's write position lives only in
   the capture cog's own registers. PR6 holds the ring offset and PR7 the last GETPTR (`:2616-2633`). Nothing is
   written to hub until the segment closes: the table entry and `CTL_SEGS`/`CTL_STOPPTR`/`CTL_STOPCT`/`CTL_STOPLEN`
   are written only in `.close` (`:2577-2583`). A segment closes on 500 µs with no edge on CS or SCK, or on the freeze
   (`:2634-2644`; `REC_QUIET_CLKS`, `:736`). Publishing the position while the segment is open means changing the
   ring loop, which the instrument design calls register-saturated and timing-audited (§7, "No register is free";
   §12, "Free longs in the capture cog's code area").

2. **A CMD25 run is one segment, and a long one.** The driver polls the card's busy by clocking `$FF` bytes. Each
   poll is an SCK edge well inside 500 µs, so the segment stays open through every block's busy time. The ring fills
   at one byte per two sysclks the whole while (`REC_XFRQ`, `:725`).
   - The data alone is 28,672 bytes of ring per sector at 320 MHz: 4,096 bits at 7 bytes a bit (the instrument design
     §3.6; `:177-180`).
   - Busy time adds 160 bytes per µs at 320 MHz. The card's busy per block was not measured here (§14). At an assumed
     250 µs it adds 40,000 bytes.
   - At that assumed figure, an 8-block CMD25 is about 8 × (28,672 + 40,000) = 549,376 bytes of one open segment.
     That is more than the hub. The instrument design's measured hub limit is OBJ + VAR ≤ 500,600 bytes (§3.4
     point 5).

3. **A decoder cog falls behind the ring, by an estimate of about 4×.** The cog reads with the FIFO. RFLONG is taken
   as 2 clocks, like WFLONG (`p2kbPasm2Wflong`; RFLONG itself was not looked up). An ALU instruction costs 2 clocks
   and a cog branch 4 (`p2kbSpin2InlinePasm`, `why_it_matters_for_timing`). On the Edge lane map, SCK is bit 7 and
   MOSI bit 0 of each sample byte (`:52-55`). Per long of 4 samples:
   - rising-edge mask, `cur & !(cur << 8 | prev >> 24) & $8080_8080`: about 6 instructions, 12 clocks, plus RFLONG 2
     and a branch 4: 18 clocks;
   - at 7 samples a bit there is one rising edge per 7 samples, 0.57 per long. Each edge costs about 9 instructions
     (find it, shift, take the MOSI bit, accumulate it, count, clear the edge, loop), about 18 clocks: 10 clocks a
     long on average;
   - byte-level work, once per 8 edges: about 2 clocks a long.

   That is about 30 clocks per long, 7.5 clocks per sample byte, against 2 clocks per sample byte written: **about
   3.8× slower than the ring fills while the bus is active.** Even a long with no change cannot be passed in fewer
   than about 8 clocks (RFLONG 2, compare 2, branch 4), which is the ring's own rate. So the decoder never gains
   ground inside a segment. It catches up only while no segment is open.

4. **What happens when it falls behind.** A segment longer than the ring has overwritten its own start, and its
   `CTL_STOPLEN` exceeds the ring length (`:249-256`). The CMD25 frame, and so the address, may be among the bytes
   lost. The decoder must write an OVERFLOW record for that segment and decode only what remains. Any data tokens it
   finds there belong to a command it never saw, so it writes them as LOST and infers no address. That is safe, but
   it means losing exactly the writes the owner wants listed.

5. **Resources.** B needs cog 7 for the ring and another cog for the decoder, and it keeps the ring's full memory
   (245,760 bytes by default, plus 32,896 fixed; the instrument design §3.4).

**What B does well.** It needs no wire. It reuses a certified recorder. For a short window the existing host tools
already decode command frames from a ring dump (`tools/rec_extract.py`, `tools/cap_decode.py`; the instrument design
§1.4). **That short-window, no-wire path exists today and is kept.** The logger is for long captures.

### 2.5 Other no-wire ideas, and why they fail

- **A slower ring.** At 1:4 sampling a byte arrives every 4 sysclks, and 3.5 samples a bit still catch every edge of
  a 14-sysclk bit. The decoder would then need fewer than 4 clocks a sample byte against the estimated 7.5. It still
  could not read an open segment (point 1). And the change touches the audited loop.
- **A receiver on P62** (§2.3): it takes the debugger's pin and the Prop Plug's line.

### 2.6 Recommendation: A

**A, the one jumper from P61 to P55.** The reasons, each from above:
1. It decodes as the bytes arrive, with an estimated margin of about 2× at the driver's 25 MHz class of clock (§5.4).
   It keeps 16 bytes per command and none of the data, so its capture length is set by the record memory, not by bus
   time.
2. It needs no change to the ring's PASM. B needs the open segment's position published (point 1), and even then it
   cannot keep pace (point 3).
3. The ring cannot hold a CMD25 run at its sampling rate (point 2). That is the owner's main case.
4. It is honest about what it lost: a misframed byte writes a LOST record (§5.5), and a full buffer counts what it
   dropped (§6.3). Under B, a segment longer than the ring loses the command frame itself.

**What A costs.** One wire on the rig, fitted with the power off by Stephen
(`memory: power cycles need Stephen`; every swap is made with power off, `.claude/rig-state:133-135`). The bench's record shows P55 as neither used nor
recorded (§14). And the stub on SCK is a measured question, not an assumed one (§9.3, H4).

---

## 3. The logger's place in the instrument

### 3.1 A build switch beside the ring and the one-shot

**Decision:** `BUS_LOGGER`, defined and exported by the top file together with `BUS_INSTRUMENT` (the same two lines
each, the instrument design §2.2). Inside the file:
- `BUS_INSTRUMENT` defines `BUS_ENGINE` as now (`:401-404`).
- With `BUS_LOGGER` it does **not** define `BUS_RECORDER`. Today the file defines `BUS_RECORDER` whenever
  `BUS_ONESHOT` is absent (`:405-413`). The chain becomes: `#ifdef BUS_ONESHOT … #elseifdef BUS_LOGGER … #else
  define BUS_RECORDER`. `#elseifdef` is already used in this file (`:594`, `:3291`).
- `BUS_LOGGER` with `BUS_ONESHOT` or with `BUS_RECORDER` stops the build with `#error`, as `BUS_ONESHOT` with
  `BUS_RECORDER` does now (`:405-408`). So does `BUS_LOGGER` without `BUS_INSTRUMENT`.
- A new internal symbol, `BUS_PRINTS`, is defined when `BUS_RECORDER` or `BUS_LOGGER` is (in an instrument build). It
  guards the print helpers both modes share: `setOutput`, `setCogPrefix`, `insEmit`, `insCogPrefix`, `lineStart`,
  `sendFormat` and `sendRows` (`:1568-1599`, `:3109-3110`, `:3813-3876`). They sit under `BUS_RECORDER` today. This
  wraps them in place without moving any text, so a ring build sees the same text in the same order (§12, L1).

**Why it cannot coexist with the ring in one build:**
- **Pins.** On the Edge the logger's receivers sit on P56 and P57, which are the ring's MOSI and MISO observers
  (`:442-443`).
- **The cog.** All three capture modes run on cog 7 (`CAPTURE_COG`, `:542`), through one launch record
  (`:777-787`).
- This follows the instrument design's Q4 (a mode is a build choice), whose reversal condition, "a program that
  needs both modes in one build", no program meets.

### 3.2 The declaration

Every constant below is defined in every build, outside every `#ifdef`, as the instrument design §3.0 requires. That
way an override never names a symbol the child lacks. None of the left-hand names is a name a declaring program
defines: the m190 rule, the instrument design §2.2.

| Name | Kind | Default | Meaning |
|---|---|---|---|
| `BUS_LOGGER` | switch, `#define` + `#pragma exportdef` (or `-D`) | absent | the logger mode, with `BUS_INSTRUMENT` |
| `LOG_PROTOCOL` | `OBJ` override | 1 | 1 = SD. 2 is reserved for a flash decoder (§10), and this build refuses it with `E_PROTOCOL`. Any other value is refused too |
| `BUS_MISO`, `BUS_MOSI`, `BUS_CS`, `BUS_SCK` | existing overrides (`:420-423`) | 58, 59, 60, 61 | the bus wires, used for the pin rules |
| `LOG_RX` | `OBJ` override | 56 | the MOSI receiver: a free pin within 3 of `BUS_MOSI` and of `LOG_CLK_PAD` |
| `LOG_CLK_PAD` | `OBJ` override | 55 | the pin whose level is SCK as the receiver sees it: `BUS_SCK` itself when it is within 3 of the receiver, or a free pin wired to it |
| `LOG_RX_MISO` | `OBJ` override | −1 | the MISO receiver, or −1 for none. Taken only by a build with the MISO option (L6) |
| `LOG_DEPTH` | `OBJ` override | 65,536 | bytes of record memory in DAT; a multiple of 64, at least 64 |
| `LOG_KEEP` | `OBJ` override | `$FFFF_FFFF` | bit g keeps the records of opcodes 8g..8g+7: 16 groups, bits 0..15, opcodes 0..127; bits 16..31 are unused. Indices 0..63 are CMD0..CMD63 and 64..127 are ACMD0..ACMD63 |

`LOG_KEEP` is coarse on purpose: one long, whose bit is folded into each opcode's table entry at set-up so a record's keep test is one `TESTB` (§5.4). A program that wants only the changing
commands gives the groups that hold CMD24/25/27, CMD32–39, CMD40–47, CMD56–63 and ACMD16–23. The host still filters
exactly (§8). The default keeps everything.

**CS is read directly** on `BUS_CS` by TESTP, as the ring reads it. The driver drives CS as plain GPIO (driver
:21710, `pinl(cs)`), so its own IN is its level (the instrument design §1A.1).

**The Edge with the jumper writes no pin:**
```spin2
#define BUS_INSTRUMENT
#pragma exportdef BUS_INSTRUMENT
#define BUS_LOGGER
#pragma exportdef BUS_LOGGER
OBJ
    sd  : "micro_sd_fat32_fs"
#ifdef BUS_INSTRUMENT
    log : "isp_bus_monitor"                    ' Edge socket, jumper P61 -> P55: the defaults
#endif
```
**Other wiring** names the receiver and the clock pad. For the external header (MISO 18, MOSI 19, CS 20, SCK 21;
`SD_RT_mount_tests.spin2:330-334`, cited at the instrument design §1A.3), P20 is CS and P21 SCK. A receiver within 3
of P19 and P21 is P18, P20 or P22. P18 and P20 are bus pins, so the receiver is P22 (A = P19 at −3, B = P21 at −1),
with no jumper:
`log : "isp_bus_monitor" | BUS_MISO = SD_MISO, BUS_MOSI = SD_MOSI, BUS_CS = SD_CS, BUS_SCK = SD_SCK, LOG_RX = 22, LOG_CLK_PAD = SD_SCK`

**The debugger's pins.** The logger uses neither P62 nor P63, so a logger build leaves `DEBUG_PIN_RX` where it is.
The ring moves it off P63 (`SD_bus_recorder_example.spin2:198-204`). The instrument cannot see the debugger's pins,
so the rule that a receiver or a clock pad must not be one is stated in the guide, as it is for observers (the
instrument design §3.6).

### 3.3 The file, with the logger

```
isp_bus_monitor.spin2
  CON   BUS_*, MON_*, PAD_*, MON_DEPTH, MON_CLKFREQ,          always (existing)
        LOG_PROTOCOL, LOG_RX, LOG_CLK_PAD, LOG_RX_MISO,
        LOG_DEPTH, LOG_KEEP                                   always (new; CON costs no image bytes)
  DAT   launch record                                         engine (existing)
  PUB   capArm, launch, capTrigger, waitDone, ...             engine (existing; unchanged text)
  PRI   lengthRefused     #ifdef BUS_RECORDER / #elseifdef BUS_LOGGER (new branch) / #else
  PRI   releaseLanes      #ifdef BUS_LOGGER (new branch: the receivers) / existing branches
  PRI   captureCog        #ifdef BUS_RECORDER / #elseifdef BUS_LOGGER (new: the decoder) / #else one-shot
  #ifdef BUS_INSTRUMENT
        pinCheck, arm, ... (existing; arm gains a BUS_LOGGER branch for the pin check and the launch)
        #ifdef BUS_PRINTS: the shared print helpers (wrapped in place)
        #ifdef BUS_LOGGER: logPinCheck, note, the readouts, printAll/printLabel/printReading/dump,
                           the record memory DAT
```

**The one-shot's pad.** The one-shot build pads itself to the ring's size (`oneShotPad`, `:807-814`, under
`#ifndef BUS_RECORDER`). The logger build would compile the pad too. It gains a nested `#ifndef BUS_LOGGER`, which
changes the text of neither existing build.

---

## 4. The pin model for a receiver

### 4.1 The placement rule (for any wiring)

1. **The receiver** is a free pin within 3 of the data pin (MOSI) and within 3 of the clock pin it reads. The pin
   must not be one of the four bus pins.
2. **The clock pin it reads** is `BUS_SCK` if the receiver can reach it. Otherwise a free pin wired to SCK sits
   within 3 of the receiver, and that pin is `LOG_CLK_PAD`.
3. **CS** is read directly, so it may be any pin the driver drives as plain I/O.
4. **The MISO receiver** (optional) is a second free pin within 3 of `BUS_MISO` and of the same clock pin.
5. **Which pins are free is the user's design**, as for the ring (the instrument design §1A.3). The instrument
   depends on nothing outside the pins it is handed and cannot see what a board wires to a pin.

Unlike the ring, **there is no group-of-8 rule.** The logger samples no group of pins with the streamer. It reads
smart pins one by one with TESTP and RDPIN, whatever their numbers.

### 4.2 The refusals: rules 11–16 under E_PINS

A new public method, `logPinCheck(rx, clkPad, rxMiso, busMiso, busMosi, busCs, busSck) : status`, applies the rules
below. It runs in the order given, and `arm` calls it before anything is cleared, launched or touched, as `pinCheck`
is called now (`:1256-1260`). It is public so that the apparatus reaches every rule in one build, as the instrument
design §3.2 made `pinCheck` public. Rules 1 and 2, the pin range and distinct bus pins, are applied first with their
existing texts (`:3170-3171`). `PIN_RULES` (`:3030`) becomes 16. "rx" is `LOG_RX`, and the MISO-receiver checks apply
only when `rxMiso` ≥ 0.

| # | Rule | Why | `errorText(E_PINS)` says |
|---|---|---|---|
| 11 | No receiver, and no clock pad other than `BUS_SCK`, is a bus pin | the cog would `WRPIN` a pin the driver runs | `E_PINS: receiver P%d is the %s bus pin; a receiver must be a free pin` (for a pad: `E_PINS: clock pad P%d is the %s bus pin; the clock is read on BUS_SCK itself or on a free pin wired to it`) |
| 12 | Each receiver is 1 to 3 pins from its data pin | the A selector reaches ±3 (`p2kbPasm2Wrpin`, `input_selectors`) | `E_PINS: %s receiver P%d is %d pins from its data pin P%d; a receiver reaches 3 pins` |
| 13 | Each receiver is 1 to 3 pins from the clock pad | the B selector reaches ±3 (`p2kbArchSmartPin11101SyncSerialReceive`, `clock_routing`) | `E_PINS: %s receiver P%d is %d pins from the clock it reads, P%d; a receiver reaches 3 pins; wire SCK to a free pin within 3 of the receiver and name it LOG_CLK_PAD` |
| 14 | No receiver route crosses P31/P32 | not documented; refused until measured, as the ring's rule 7 is (`:3176`) | `E_PINS: %s receiver P%d and P%d are on opposite sides of P31/P32, which is not supported` |
| 15 | The receivers and the clock pad are three different pins | one smart pin cannot be two receivers, and a pad that is a receiver is driven by nothing | `E_PINS: %s and %s are both on P%d` |
| 16 | `LOG_RX_MISO` is −1 in a build without the MISO option | the cog of that build has no MISO decoder | `E_PINS: LOG_RX_MISO is P%d, but this build has no MISO receiver; set LOG_RX_MISO = -1` |

`E_PROTOCOL` (−216) is new: `LOG_PROTOCOL` is not 1. Its text is `E_PROTOCOL: LOG_PROTOCOL must be 1 (SD) in this
build; 2 (flash) has no decoder here`. `E_DEPTH` gains a logger text: `E_DEPTH: LOG_DEPTH must be a multiple of 64
and at least 64`. The compiler's hub limit refuses a depth that does not fit, as for `MON_DEPTH` (the instrument
design §3.4 point 5).

**What is not checked, and the guide states instead:**
- that the receivers and the pad are free;
- that the pad really is wired to SCK. A missing jumper gives a receiver that never sees a clock: the record count
  stays 0 and the host says so (§8.2);
- that no receiver is a debugger pin;
- that the driver runs CS as plain I/O.

---

## 5. The cog

### 5.1 Launch and set-up

The logger uses the engine's launch machinery unchanged: `capArm`, the per-launch lock, `waitDone`, the reclaim and
the refusals (`:817-1047`; the instrument design §2.5, §3.2). `captureEntry` takes the lock and calls
`captureCog(pBuf, nSamples, pEvents, pCtl)` (`:2432-2464`). The logger's `captureCog` takes the record memory as
`pBuf`, its length as `nSamples`, and the control block as `pCtl`. `pEvents` is unused.

Its inline PASM, before the trigger poll:
1. `DIRL #LOG_RX`, then `WRPIN ##LOG_RX_MODE, #LOG_RX`, where `LOG_RX_MODE = P_SYNC_RX | ((BUS_MOSI − LOG_RX) & %111)
   << 28 | ((LOG_CLK_PAD − LOG_RX) & %111) << 24`. TT is %00, so the output stays disabled. That is the driver's own
   way of composing a selector, `((sck - mosi) & 7) << 24` (driver :20153).
2. `WXPIN #%0_00111, #LOG_RX`: pre-edge sampling, 8 bits (§2.2).
3. It does not raise DIR yet (§5.3).
4. `WRFAST #0, pBuf`, with no wrap (`p2kbPasm2Wrfast`: "0 = no wrapping until the entire 1MB hub map has been
   sequenced through"). The cog stops writing at capacity itself (§6.3).

It configures while DIR is low, as P2KB requires (`p2kbArchSmartPins`, `reset_before_configure`). At the freeze it
returns the receiver to the default (`WRPIN #0`, `DIRL`), as the ring returns its observers (`:2652-2657`).
`releaseLanes` gets a `BUS_LOGGER` branch that does the same for a cog stopped from outside (`:2409-2418`; header
`:61-65`).

**Code space.** The decoder is a full-cog image (`lgEntry`, ORG 0), loaded by a block read into cog registers
$000.. and entered by a jump, so it is not limited to the inline area's 288 longs. It must fit within $1D8 longs (it now fills them), under
PR0..PR7 and the method variables the capture method keeps (a `FIT $1D8`). Its variables are longs of the image, and
its two tables are built in LUT $000..$17F at set-up (§5.4). The interpreter that held those registers and that LUT is
overwritten, so the cog stops itself as its last act and never returns.

### 5.2 The main loop

```
.idle   TESTP  #BUS_CS  WC        ' CS low?                      2
  if_nc JMP    #.csfell
        DJNZ   hk, #.idle         ' every 4,096 idle passes (8 sysclks each): CT, the freeze flag, the note request
        ...  CS fell: start a transaction (state .sFirst)
.poll   TESTP  #LOG_RX  WC        ' a byte?                      2
  if_c  JMP    #.byte             '                              4 taken
        TESTP  #BUS_CS  WC        ' CS rose?                     2
  if_c  JMP    #.csrose           '                              4
        DJNZ   hk, #.poll         ' every 4,096 passes with no byte (12 sysclks each): ATN flag, CT
        ...  CS rose: reset the receiver (DIRL, DIRH), close the transaction, back to .idle
.byte   RDPIN  rb, #LOG_RX        '                              2
        REV    rb                 ' Z[24] to bit 7               2
        ZEROX  rb, #7             ' the byte as sent             2
        SHL    win, #8            ' the 16-bit raw window        2
        OR     win, rb            '                              2
        JMP    state              ' the state's handler          4
```

The receiver's word is MSB-justified, the first bit received in Z[24] (`p2kbArchSmartPin11101SyncSerialReceive`,
`z_register`, `data_format`). SD bytes go MSB first (spec :29054), so REV puts the first bit received at bit 7 and
ZEROX #7 clears the bits above it, which gives the byte as sent. RDPIN takes 2 clocks and acknowledges the pin
(`p2kbPasm2Rdpin`). The next TESTP comes well over 2 clocks later, so it does not need the NOP that P2KB asks for
directly after an acknowledge.

**Sampling.** WXPIN %0_00111 samples A just before the B edge is registered. The sender's sync-serial transmit changes
MOSI about 2 sysclks after it registers SCK (`p2kbArchSmartPin11100SyncSerialTransmit`, `bit_timing`), so the jumper's
skew plus the pad delay between SCK at the sender and at the receiver's clock pin must stay under about 2 sysclks;
a later sample reads the next bit.

### 5.3 Framing

**The receiver is reset at every rise of CS.** Once the last byte has been read, the cog does `DIRL #LOG_RX` and then
`DIRH #LOG_RX`. That drops any part-word and starts the bit count afresh while the bus is between transactions. The
spec aligns bytes to the fall of CS (spec :27218-27221), and the driver clocks nothing between raising CS and the
next transaction's first byte except whole bytes. `cmdWithCRC` clocks one byte with CS still high, then lowers CS
(driver :21705-21710). So after the reset the receiver's byte boundaries are the bus's.

**A transaction begun before the reset completed is flagged.** After the DIRH, the cog tests CS again. If it is
already low, the next transaction may have started while the receiver was held in reset. Its records carry
`F_ALIGN_RISK`, and §5.5 decides whether its frames are believed. From the poll that sees CS rise to the end of the
DIRH is about 12 clocks (an estimate). The driver spends far longer than that between transactions, since the Spin2
call into `cmdWithCRC` alone takes far more.

**SD frames are found again in software at every command.** In state IDLE (no command open), a raw byte of `$FF` is
idle line and is passed over. A transaction starts in IDLE, so its first byte may itself hold a command: the spec
aligns commands to the fall of CS (spec :27218-27221) and requires no idle byte inside the transaction first. The
driver's hand-built CMD13 is sent that way, after two `$FF` clocked with CS high (driver :25299-25306). Within a
transaction, after a record closes, a non-idle byte with no idle byte before it is LOST (LOST_AT_IDLE). The first raw
byte that is not `$FF` holds a start bit:
- Let n be the number of leading 1 bits in that byte (0..7). The command's start bit is the first 0.
- The aligned byte is then `(win >> (8 − n)) & $FF` from the next byte on, with the window keeping the previous raw
  byte. When n = 0 the aligned byte is the raw byte.
- The bit after the start bit must be 1, the transmission bit (spec :27866-27877). If it is 0, the cog writes a LOST
  record and goes to RESYNC.
- n then holds for the rest of the transaction. Data tokens and data bytes are taken at the same offset.

So a burst that was short by half a byte inside one transaction does not misframe the next command: its start bit
is found again. The command record carries `F_REALIGNED` whenever n ≠ 0, and the host prints it. On a clean bus n is
always 0, so a non-zero n is itself evidence of a fault.

### 5.4 The SD state machine, and its clock budget

**States:**

| State | On a byte | Next |
|---|---|---|
| IDLE | raw `$FF`: nothing. Otherwise: find the start bit (§5.3); op := index; count := 4 | ARG, or LOST |
| ARG | arg := arg << 8 \| aligned byte; after 4 bytes | CRC |
| CRC | keep the CRC byte. If op is CMD55, the next command is an ACMD (64 added to its op); the flag is kept across a rise of CS, because the driver deselects between CMD55 and its ACMD, and any other command frame, and any LOST record, ends it. If op is CMD16, keep the argument as the block length. If op takes a data block (§1.2), hold the record open; otherwise write it now | WAIT_TOKEN, or IDLE |
| WAIT_TOKEN | `$FF`: nothing. `$FE` (single-block commands) or `$FC` (CMD25): count := block length + 2. `$FD` (CMD25): close with end STOP_TRAN. A start bit (`01xxxxxx` aligned): close with end NEXT_CMD, then handle it as IDLE does. Anything else: set `F_UNEXPECTED` and stay | DATA, IDLE or ARG |
| DATA | count down. Keep the last two bytes as the block's CRC16. At 0: blocks += 1 and fold the CRC (§6.1). CMD25 goes back to wait for the next token; a single-block command closes with end SINGLE_DONE | WAIT_TOKEN, or IDLE |
| RESYNC | wait for a raw `$FF`: the idle line before a command inside a transaction (driver :21716), or the clocks with CS high before the next transaction | IDLE |

**At a rise of CS:**
- An open record closes with end CS_RISE.
- A block cut part-way sets `F_PARTIAL` and is not counted. (A card that is busy programming carries on when CS
  rises, spec :27717-27719. A cut block is one the card never fully received.)
- A command frame with fewer than 6 bytes is written as LOST.
- A CS-low with no complete byte writes no record. It is counted as a runt (§6.3).

**Block length.**
- CMD24, CMD25 and CMD56 (write): 512. SDHC and SDXC fix it at 512 whatever CMD16 says (spec :27232-27233,
  :27533-27534).
- CMD27: 16.
- CMD42: the last CMD16 argument (512 until one is seen).
- A CMD16 whose argument is not 512 sets `F_BLOCKLEN` on every later CMD24/25 record. On an SDSC card that length
  would be the real one. The driver sends CMD16 for SDSC (driver :1154), so the host treats such records as suspect.
  The logger cannot tell the card class from MOSI.

**The clock budget per byte (a count, not a measurement).** The figures are ALU 2, cog branch 4 taken and 2 not,
CALL 4, RET 4, RDPIN 2, RDLUT 3, WFLONG 2 with no FIFO stall (`p2kbSpin2InlinePasm`; `p2kbPasm2Rdpin`;
`p2kbPasm2Wflong`). The decoder is a table-driven state machine: every byte jumps through a state address, and the
token and opcode handlers come from two LUT tables built at set-up (LUT $000..$0FF by the aligned byte in WAIT_TOKEN;
LUT $100..$17F by opcode, with the opcode's LOG_KEEP bit in [31]). Each path is counted from its RDPIN to the next
TESTP:

| Path | Clocks |
|---|---|
| DATA, one byte (DJNZ count back to `.poll`) | 18 |
| DATA, a single block's last byte (fold, close and write the record) | 64 |
| DATA, a CMD25 block's last byte | 48 |
| the op byte (`.fA1`) | 44 |
| the third argument byte (`.fA3`), with / without a TIME record | 50 / 30 |
| CRC byte and the opcode's handler (`.fCrc`) | 52 to 62; CMD16 and CMD55 62 |
| a frame starting where a token was awaited (`.tNext`) | 65 |
| the write of a LOST record (`.sLostW`) | 66 |
| the byte that finds a frame lost: `.lostOp` / `.lostCrc` / `.lostIdle`, each with a TIME record (22 fewer without) | 64 / 68 / 70 |

The poll's latency is at most a housekeeping pass, 26, plus the TESTP and the jump, 34 in all with TESTP's early
sample. A TIME record is written once per 2^32 sysclks at most. An attention signal makes one housekeeping round 12
longer and comes only with the freeze.

**Against the byte time.** A byte lasts 16 times the driver's half-period in sysclks, and `applySPISpeed` clamps the
half-period to at least 4, so a byte is 112 sysclks at the default 320 MHz half-period of 7, 102 at 25 MHz SCK and
320 MHz, and 64 at the half-period of 4 that a 200 MHz default or 320 MHz high speed gives. Let d be the sysclks from a
word's completion to the start of its RDPIN: at most 34 when the poll was waiting, and after a path of P clocks the next
byte's d is the larger of 34 and d + P + 8 - (the byte time). A word is lost when d reaches the byte time, since the
next word then completes. The P2KB does not document the receiver as holding a word besides the one in Z, so no slack is
counted.
- **112 and 102:** every path fits within 34 + P, which is 104 for `.lostIdle` with its TIME record, 2 over at 102 and
  borrowed from the byte after it. d never passes 34, so the margin is 68 at 102 and more at 112.
- **64:** the worst d on every path the protocol sends is 43 (`.tNext`, then the op byte), a margin of 21. A fault
  sequence does overrun: a block's last byte (64) or a CMD16 or CMD55 (62), then straight away a byte that is not
  `$FF` (`.lostIdle`, 70), then the LOST record's write (`.sLostW`, 66), gives d of 42, 56 and 66, or of 40, 54 and
  64, so the byte after the LOST write is lost, or is read with no margin. That byte is a resync byte, and the resync
  waits for the next `$FF`, so a command that follows at once can go unrecorded.
- Below 64 sysclks to a byte only the data, idle and argument bytes fit; 50 MHz SCK is not covered.
- None of this is measured. The certification measures the clock ceiling (§9.1, A8).
- The MISO receiver would add a second RDPIN and its own small state machine to every byte, and is not budgeted here.

### 5.5 Lost framing: a record, never a wrong address

A frame is believed only when all of these hold:
- it was found by a start bit after a raw `$FF` (§5.3);
- its transmission bit was 1;
- all 6 of its bytes arrived inside one CS-low;
- on the host, its CRC7 and end bit check out (§8.1).

**Anything else writes a LOST record, never a command record.** A LOST record holds the last four raw bytes, where
the frame was lost, n and the bytes received (long 1 carries END_LOST, 6, on every LOST record). The record is
written at the byte after the frame was found lost (`.sLostW`), or at once when CS rises or the freeze comes. The cog
then goes to RESYNC.
- No CMD record carries END_LOST: an open command is closed before the next frame is decoded (END_NEXT_CMD), at a rise
  of CS or at the freeze.
- A record whose transaction began during the receiver's reset (`F_ALIGN_RISK`, §5.3) is written as usual. The host
  lists its address as SUSPECT unless its CRC7 checks. A frame shifted by even one bit fails CRC7 with near
  certainty, because CRC7 covers op and argument (spec :9847-9849).

**Limits.**
- A byte overrun is not detected. The P2KB gives the receiver no overrun flag, and the decoder cannot tell a lost word
  from one never sent. A lost byte inside a frame fails its CRC7 on the host. A lost byte inside a data block is
  absorbed by the block's byte count: the block ends one byte late with no flag, `F_UNEXPECTED` and LOST do not report
  it, and the CRC16 fold takes the wrong bytes.
- After a LOST record the decoder resyncs on the first raw `$FF` byte. Inside a write's data block that can be a data
  byte, and the byte after it is then taken as a frame's start. The frame's op byte must still have its transmission
  bit and its end bit set, and only the host's CRC7 check stops a false CMD record. This needs a LOST record first.
  No guard is kept (a count of idle bytes, say), because a run of `$FF` bytes of any length is also ordinary data.
- The clock ceiling below which no overrun occurs is established by the certification (§9.1, A8); §5.4 is a count.

### 5.6 Timestamps

**Each record's first long is CT[31:0]**, read with GETCT at the RDPIN of its first byte.
- The low long wraps every 2^32 clocks, 13.4 s at 320 MHz.
- The cog does not read CT[63:32] with GETCT WC. On cog 7, in the four-cog group 4–7, that can return a stale upper
  long after a wrap missed while no cog of the group ran (`p2kbPasm2Getct`, `stale_upper_long_after_missed_wrap`).
- Instead the cog keeps its own epoch. Whenever a CT it reads is below the last one (unsigned), the epoch goes up by
  one. The TIME record is deferred: it is written just before the next record whose epoch differs from the last
  one written, and carries that record's CT in long 0 and the epoch in long 2, so every record's CT, read with the
  TIME records before it, is exact however long a command stays open. A CMD record's TIME record is written at its
  frame's fourth byte, a LOST record's when the frame is found lost, a NOTE record's when the note is taken.
- CT is read at every frame's first byte and in every round of housekeeping: every 4,096 passes of the idle loop
  (8 sysclks a pass, CS high) and every 4,096 passes with no byte waiting in a transaction (12 sysclks a pass), far
  inside 2^32 clocks, so no wrap is missed while the cog waits.

### 5.7 Notes from the caller

`note(tag)` lets the owner put a NOTE record into the stream, for example to mark "window 2 starts". The cog cannot
share its FIFO, so the owner writes the tag into the control block and raises a request long. The cog writes the
NOTE record at its next idle pass (CS high) and clears the request. `note` waits up to `JOIN_MS` (200 ms, `:3071`)
for the clear and returns `E_JOIN_TIMEOUT` if it does not come. That happens only while CS is held low for 200 ms,
which no driver transaction does. One note may be outstanding at a time.

---

## 6. The record and the memory

### 6.1 The record: 16 bytes, four longs

| Long | Bits | CMD record (type 1) |
|---|---|---|
| 0 | 31:0 | CT[31:0] at the frame's first byte |
| 1 | 31:28 | type: 1 CMD, 2 NOTE, 3 LOST, 4 TIME, 5 MISO (L6) |
| | 27:24 | end: 0 NONE (no data expected), 1 CS_RISE, 2 STOP_TRAN, 3 NEXT_CMD, 4 SINGLE_DONE, 5 FREEZE; 6 END_LOST is carried by LOST records only |
| | 23:16 | the CRC byte as sent (CRC7 << 1 \| end bit) |
| | 15:8 | flags: 0 `F_FRAMED`, 1 `F_REALIGNED`, 2 `F_DATA_CMD`, 3 `F_PARTIAL`, 4 `F_UNEXPECTED`, 5 `F_BLOCKLEN`, 6 `F_ALIGN_RISK`, 7 `F_KEEP_DROPPED_BEFORE` (records the keep mask dropped since the last kept one) |
| | 7:0 | op: 0..63 a command, 64..127 an ACMD (after CMD55) |
| 2 | 31:0 | the argument, as sent |
| 3 | 15:0 | complete blocks, saturating at 65,535 |
| | 31:16 | fold: starting from 0, for each complete block, `fold := (fold ROL 1 within 16 bits) XOR crc16`, where crc16 is the CRC the host sent after the block |

**The other types:**
- **NOTE**: long 2 is the tag.
- **LOST**: long 0 is CT at the frame's first byte (LOST_AT_IDLE: at the byte that was not idle). Long 1: type 3,
  end 6 (END_LOST), [23:16] the CRC byte as received when its end bit was 0 (6 bytes received), else 0, [15:8]
  flags (F_FRAMED, F_REALIGNED, F_ALIGN_RISK, F_KEEP_DROPPED; the others 0), [7:0] the op with 64 added after a CMD55
  once the op byte has been checked, else 0. Long 2: the last four raw bytes, [31:24] the oldest, each MSB-first as
  sent. Long 3: [23:16] where (LOST_AT_OP 1, ARG 2, CRC 3, IDLE 4), [15:8] n, [7:0] the frame's bytes received, 0..6.
- **TIME**: long 0 is the CT of the record that follows it, long 2 the epoch of the records that follow.
- **MISO** (follows its CMD record): long 1 holds the R1, the first data response that was not "accepted" (or `$FF`),
  and the accepted count. Long 2 holds the index of the first rejected block. Long 3 holds the busy time in sysclks
  after the last block or after CMD38.

**Why a fold of the sent CRC16s, and not a CRC per block.** The host's CRC16 for each block is already on the wire,
so keeping it costs the cog nothing. The fold lets an auditor check a whole CMD25 range in one comparison: read the k
sectors back, compute each one's CRC16 (CCITT, spec :27526), fold them the same way, and compare. A per-block record
would cost 16 bytes per block. A long capture of writes would then outrun the memory at once, while a CMD25 of any
length costs one record. **A per-block mode is left out of this design.** What would bring it back: an audit that
must name which block of a run differs without reading the run back block by block.

### 6.2 The memory: the instrument's DAT

Following the instrument design §3.4, the memory is class state in DAT, behind one `ALIGNL`, and `arm` clears it:

| DAT | Bytes |
|---|---|
| `logNotes LONG 0[16]` (the fixed fields the host needs: magic `"LOG1"`, the protocol, the pins, `LOG_DEPTH`, `clkfreq`, the keep mask) | 64 |
| `logCtl LONG 0[18]` (CTL_LONGS 18: trigger, done, stage, T0, T1, events, end pointer, mode, reduce as the instrument's longs 0..8; then the logger's longs 9..17: freeze 9, note request 10, note tag 11, records 12, overflow 13, runts 14, losts 15, epoch 16, layout word 17) | 72 |
| `logRecords BYTE 0[LOG_DEPTH]` | `LOG_DEPTH` |
| **`MEMORY_BYTES`** | **`LOG_DEPTH` + 136** |

The layout word (long 17) is `[31:24]` the tag `$B2`, `[23:16]` `LOG_PROTOCOL`, `[15:0]` the bytes of a record. The tag
names this control block and record layout: the logger's fields in longs 9..17, and END_LOST and LOST_AT_IDLE in LOST
records.

The default 65,536 holds **4,096 records**, and the memory is 65,672 bytes. By the instrument design's measured fit
(§3.4 point 4, 12.11 µs a byte, extrapolated), that adds about 0.8 s to a download. The cost of a record is per
command, whatever the data. A capture of 4,096 commands holds, for example, 4,096 CMD25 runs of any length.

### 6.3 Full, runts, and what the printout says

- **Full.** When the record count reaches `LOG_DEPTH / 16`, later records are counted in `CTL_OVERFLOW` and not
  written. The cog keeps decoding, so the count is exact. The buffer is linear, not a ring. An audit needs the first
  write as much as the last, and a ring would silently drop the oldest.
- **Runts.** A CS-low with no complete byte is counted in `CTL_RUNTS`. When the logger runs on the Edge while the
  flash is used, the flash's CS is P61, the SD's SCK, and its clock is P60, the SD's CS. So a flash transaction makes
  CS (P60) toggle while SCK (P61) is held: runts, with no records.
- **Losts.** `CTL_LOSTS` counts LOST records.

The reading line carries all three. The host marks the changed list **INCOMPLETE** whenever overflow or losts are
non-zero (§8.3).

---

## 7. The API

**The calls are the instrument's, with the same states, owner rules and statuses** (the instrument design §3.2,
§3.3). In a `BUS_LOGGER` build:

| Call | As in the ring build? | In the logger |
|---|---|---|
| `setOutput(@emit)`, `setCogPrefix(bOn)` | yes (shared under `BUS_PRINTS`) | |
| `arm(TRIG_CALLER, 0) : status` | yes | checks `LOG_PROTOCOL` (`E_PROTOCOL`), `logPinCheck` (`E_PINS`), `LOG_DEPTH` (`E_DEPTH`) and the trigger (`E_TRIGGER_NOT_BUILT` for any kind but `TRIG_CALLER`); then clears the memory and launches cog 7 through `capArm` |
| `trigger() : status` | yes | the cog raises the receiver's DIR at the next moment CS is high, and decoding starts |
| `note(tag) : status` | new | §5.7; owner only, while RECORDING |
| `freeze() : status` | yes, owner's cog | the cog closes an open record with end FREEZE and stops. A non-owner's freeze is taken while RECORDING, as now |
| `finish(msLimit) : status` | yes | waits for done (`E_NOT_DONE` on time-out), then reads the counters |
| `adopt()`, `stop()` | yes | |
| `records()`, `overflow()`, `runts()`, `losts()` | new | after `finish`; `E_NOT_FROZEN` before |
| `record(index, pRec) : status` | new | copies one record's four longs; `E_RANGE` outside |
| `printAll(seq, pTail) : status` | yes (its own lines) | `printLabel`, `printReading`, `dump` |
| `logPinCheck(...) : status` | new | §4.2 |
| `lastError()`, `lastErrorCog()`, `errorText(code)` | yes | `errorText` adds rules 11–16 and `E_PROTOCOL` |

`mark`, `freezeAfter`, `cancelTimed`, `watcherBody`, `setWatcher`, `setAnchors` and `dumpHub` are ring calls, and a
logger build does not compile them. A call to one is a compile error, as a ring readout in a one-shot build is (the
instrument design §3.5).

**The transcript:**
- `LOG CAPTURE seq=<n> clk=<clkfreq> proto=SD rx=<LOG_RX> data=<BUS_MOSI> clkpad=<LOG_CLK_PAD> cs=<BUS_CS> rxmiso=<n>
  depth=<LOG_DEPTH> ` followed by the caller's words.
- `LOG READING seq=<n> records=<n> overflow=<n> runts=<n> losts=<n> stage=<n> done=<0|1> frozen_by=<caller|watcher|end>
  epoch=<n>`.
- `** LOG META #$len:`, the notes and the control block.
- `** LOG RECORDS #$len:`, `records × 16` bytes.

The dump rows are the instrument's row format (`sendRows`, `:3844`). That is the one the host's `render_dump` already
reads (`tools/rec_extract.py:128-135`, cited at the instrument design §4).

---

## 8. The host

### 8.1 `tools/log_decode.py`

It reads a transcript, finds the `LOG` blocks with `rec_extract`'s dump-block reader, imported and not copied (one
consumer of the row format), and decodes each record. For each CMD record:
- **CRC7.** It computes the CRC7 of the 40 bits of start bit, transmission bit, index and argument (spec :9847-9860;
  generator x^7 + x^3 + 1) and compares it with the byte as sent. It also checks the end bit. A failure prints
  `crc7=BAD`.
- **One line per record:**
  ```
  #12 t=+12.345678ms CMD25 WRITE_MULTIPLE_BLOCK arg=$0000_8000 sector 32768 x8 end=$FD fold=$1A2B crc7=ok
  #13 t=+12.401220ms CMD13 SEND_STATUS arg=$0000_0000 crc7=ok
  #20 t=+30.100000ms CMD32 ERASE_WR_BLK_START sector 65536 crc7=ok
  #23 LOST at=OP n=0 bytes=2 raw=$FF,$FF,$00,$FF
  ```
  Time comes from CT and the epoch, divided by `clk` from the label.
- **Flags** print as words: `realigned`, `partial`, `unexpected`, `blocklen?`, `align?`.

### 8.2 Addressing, and an empty log

- **Sector numbers.** By default the argument is the sector: SDHC and SDXC use block addresses (spec :28644-28645).
  `--byte-addressed` divides by 512 for an SDSC card, as the driver's `<< hcs` makes the argument (§1.2).
- **When the MISO receiver is fitted.** The OCR's CCS bit in the R3 of CMD58 (driver :1166) decides the addressing
  automatically. That requires the MISO record of CMD58 to carry the OCR's top byte, an L6 detail.
- **An empty log.** A capture with 0 records and 0 runts, whose program's transcript shows card traffic, prints
  `NO CLOCK SEEN: check the receiver and the clock pad`. A missing jumper looks exactly like that.

### 8.3 The addresses-changed list

After the record lines comes the list the owner asked for:

```
CHANGED (complete: overflow=0 losts=0)
  WRITE    sectors 32768..32775   (8)   CMD25 #12   fold=$1A2B
  WRITE    sector  40000          (1)   CMD24 #15   crc16=$7F31
  ERASE    sectors 65536..65663   (128) CMD32/33/38 #20-#22
  POSSIBLY sectors 32776..32799   (24)  ACMD23 #11 named 32, CMD25 #12 stopped at 8 (spec 4.3.4)
SUSPECT
  WRITE    sector  12345          (1)   CMD24 #30   crc7=BAD
NOT CHANGED
  CMD24 #31 sector 500: no data token followed (end=NEXT_CMD)
```

**The rules:**
- **WRITE**: a believed CMD24, CMD25 or CMD56 (write) frame with blocks ≥ 1. The range runs from the argument for
  the blocks counted. A `partial` block is not in the range. It is listed under SUSPECT, since the card may have taken
  part of it.
- **ERASE**: a believed CMD38 whose nearest earlier believed commands are a CMD33 and, before it, a CMD32, with only
  CMD13 between them. Any other command in between resets the sequence (spec :6383-6386), and that CMD38 goes to
  SUSPECT as "out of sequence".
- **POSSIBLY**: an ACMD23 count N followed by a CMD25 that stopped after fewer than N blocks. The blocks it never
  sent are undefined (spec :6352-6354).
- **CSD / LOCK**: CMD27 and CMD42 frames are listed by name, not as sectors.
- **SUSPECT**: CRC7 failed, `align?`, `blocklen?`, partial blocks, and records that ended LOST.
- **NOT CHANGED**: data commands with no complete block.
- **Ranges merge** only when they are contiguous and of the same kind. Each keeps its record numbers, so the auditor
  can go back to the line.
- **The header** says `complete` only when overflow and losts are both 0, and `INCOMPLETE` otherwise, with the
  counts.
- **Without the MISO receiver**, "changed" means "sent in full". With it, a block the card answered with anything
  but "accepted" moves to SUSPECT with its token.

`--changed-only` prints only the list. `--json` writes the records and the list for a program that audits.

### 8.4 Self-tests: `tools/test_log_decode.py` (container, no hardware)

- **CRC7 known answers**:
  - the spec's CMD0 frame, `$40 $00 $00 $00 $00 $95` (spec :27487), gives CRC7 `$4A` and end bit 1;
  - the spec's own CRC7 examples (spec :9864 onward), each one;
  - one bit flipped in each, which must read BAD.
- **One synthetic transcript per end kind and flag**, rendered exactly as the instrument renders through the debugger
  and with the instrument's own `Cog<n>` prefix (the instrument design §8.1's producer-form rule).
- **Lists**:
  - contiguous CMD24s merging;
  - a CMD25 then CMD12;
  - the erase triple, and the triple broken by a CMD17 (SUSPECT);
  - ACMD23 with a short CMD25 (POSSIBLY);
  - `--byte-addressed`.
- **Completeness**: overflow 0 against 1, and a LOST, which must flip the header to INCOMPLETE.
- **The fold**, against a hand-computed example of three CRC16s.
- **The pattern table check** of §9.1: the flash-safety rule over the apparatus's own table.

---

## 9. Certification: known answers only

### 9.1 (a) The apparatus block: `src/regression-tests/apparatus/RT_apparatus_logger.spin2`

**No driver, and no card seated.** The program drives the bus as plain outputs: MOSI P59, CS P60 and SCK P61, with
the jumper P61 → P55 fitted. It never drives MISO P58, as the ring's apparatus design never drives it (the instrument
design §8.2). It runs the logger on cog 7 and compares the records with its own table.

**⛔ The flash rule, which is hard.** On the Edge, P61 (the SD's SCK) is the flash's CS and P60 (the SD's CS) is the
flash's clock (`p2kbArchSpiFlashBoot`, `pin_assignment`; `p2kbHwEdgeStandardModuleEdgeStandardModule`,
`boot_pin_direction_note`). The bench module's flash holds a program (`.claude/rig-state:108`). A pattern must never
let the flash take a write enable (`$06`) under a low P61.

**The rule the pattern keeps is stronger: P60 never changes while P61 is low.** The flash then sees no clock edge at
all while selected. It can receive no opcode, `$06` or any other, so its write-enable latch stays as the boot ROM
left it. The ROM sends write-disable (`$04`) at every boot and checks WEL is low (`p2kbArchSpiFlashBoot`, `autoprobe`).
To keep the rule, the pattern **idles SCK high**:
- P61 goes high before the first step and stays high whenever P60 changes;
- each bit is: P61 low, set P59, P61 high;
- the receiver counts rising edges, 8 per byte, whichever level SCK idles at.

**How the test proves the rule:**
1. **On the desk.** The pattern is a table of steps generated once. `test_log_decode.py` checks every transition of
   that table and fails any step that changes P60 while P61 is low (§8.4). The table is built into the program from
   the file the check read, so the program cannot drive a pattern the check did not see.
2. **At run time.** The pattern routine checks each step before it drives it. A step that would change P60 with P61
   low is not driven, and the run fails with `ERROR: flash rule`.
3. **On the hardware.** Before and after the pattern the program reads the flash's status register 1 with opcode
   `$05`, the read-status command the boot ROM itself uses (`p2kbArchSpiFlashBoot`, `autoprobe`). It requires WEL
   (bit 1) to be 0 both times. The read sends `$05` only, never `$06`, and it is the one place the program clocks the
   flash on purpose. Each read is P61 low, eight P60 rises with `$05` on P59, eight more to read the byte, then P61
   high. Its own steps are in the checked table too, under the same rule except for the eight-clock reads, which the
   check knows by name. Bit 1 of status register 1 being WEL is the W25Q128JV's layout (the part,
   `p2kbHwEdgeStandardModuleEdgeStandardModule`, `flash_part`). The datasheet is not in the tree (§14).

**⛔ No card seated, and addresses no card holds.** The frames are real SD frames. A card left in SPI mode by an
earlier program, with CRC off (spec :27482), would act on a CMD24 if seated. So:
- the bench sheet must assert an empty socket for this run, a human precondition the program cannot verify;
- every write and erase address in the pattern is at or above `$8000_0000`, beyond the last sector of any card in
  the catalog. The largest is 64 GB (`CLAUDE.md`, settled list: #26 = PNY 64 GB; `.claude/rig-state:147`), about
  1.25 × 10^8 sectors, far below 2^31. A seated
  card would refuse the address and not write.

**The frames (each with its expected record):**
- **A1.** CMD0 `$40 00 00 00 00 95` (spec :27487): CMD0, crc7 ok.
- **A2.** CMD24 at `$8000_0010` with `$FE`, 512 bytes and a chosen CRC16: CMD24, x1, end SINGLE_DONE, fold equal to
  that CRC16.
- **A3.** CMD25 at `$8000_0100`, k = 5 blocks (`$FC` × 5), then `$FD`: CMD25, x5, end STOP_TRAN, fold over the 5
  chosen CRC16s.
- **A4.** The same frame as A2 with one argument bit flipped after the CRC was computed: the record is written; the
  host prints `crc7=BAD` and lists it SUSPECT.
- **A5.** CMD25 at `$8000_0200`: 2 full blocks, then CS raised 100 bytes into the third. Expected: x2, `partial`,
  end CS_RISE; the host lists 2 sectors WRITE and the third SUSPECT.
- **A6.** CMD32 `$8000_1000`, CMD33 `$8000_107F`, CMD38 0: three records; the host lists ERASE `$8000_1000..$8000_107F`.
- **A7.** CMD55 then ACMD23 32, then CMD25 at `$8000_2000` with 8 blocks and `$FD`: ACMD23 record (op 64 + 23) and the
  CMD25 record; the host lists WRITE 8 and POSSIBLY 24.
- **A8.** A2 and A3 repeated at stepped clocks from the driver's 22.9 MHz class up to 50 MHz at 320 MHz. The highest
  rate at which every record matches is the measured ceiling, and it goes into the guide. The apparatus clocks with a
  smart pin, as the driver does, so the rate is real.
- **A9.** A frame with a half-byte burst before it inside one CS-low (4 extra clocks): `realigned`, n = 4, the frame
  still believed.
- **A10.** A byte `$3A` where a token is awaited: `unexpected` set, no LOST.
- **A11.** A transmission bit of 0 (`$00` as an op byte after `$FF`): a LOST record, and no CMD record for it.
- **A12.** Overflow, in a build with `LOG_DEPTH = 64` (4 records): 6 frames give records 4, overflow 2, and the host
  prints INCOMPLETE.
- **A13.** MOSI changing 2 sysclks after each SCK rise (the driver's own timing, §2.2) and, separately, at the
  half-period. Both must decode at the driver's rate; this is the jumper-delay measurement.
- **A14.** Refusals: every `logPinCheck` rule 11–16 with its exact text, by calls; `E_PROTOCOL` and `E_DEPTH` each by a
  build of their own (`LOG_PROTOCOL = 2`; `LOG_DEPTH = 100`). `arm` refuses before it touches a pin, as the
  instrument design §8.2 test 1 proves for the ring.
- **A15.** A `note(7)` between A3 and A4: a NOTE record with tag 7, in order.

Its `.expect` and a `tools/run_apparatus.sh` line follow the existing apparatus programs (the instrument design §8.2).

### 9.2 (b) The card block: `diagnostic-tests/SD_logger_known_writes.spin2`

**A card from the formattable catalog (cards 1–35, `.claude/rig-state:101-102`), with the jumper fitted.** The program
knows every write it makes. So the expected changed list is the program's own, printed by the program before the
host compares.

**Window 1, the raw writes** (after `initCardOnly()`, so no filesystem marks are written; driver :6079-6082):
1. It reads sectors S..S+9 into a buffer, with S taken from a constant far into the data area.
2. `note(1)`.
3. `writeSectorRaw(S, pattern)`: CMD24 S.
4. `writeSectorsRaw(S+1, 8, pattern)`: CMD25 S+1 x8.
5. `writeSectorsRaw(S, 10, saved)`, the restore: CMD25 S x10.

Expected changed list: WRITE S (1); WRITE S+1..S+8 (8); WRITE S..S+9 (10). That is three entries, not merged, because
merging keeps each record's own entry when they overlap.

The fold of each is computed by the program from the buffers it sent, with the driver's own CRC16
(`debugCalcCRC16`, driver :7904, over `calcCRC16`, driver :20310). So the fold is known too.

**Window 2, the erase** (an `SD_INCLUDE_TEST_HOOKS` build, after `mount()` returns; `debugEraseBlock` needs both,
driver :10857, :10875):
1. It saves `eraseBlockSectors()` sectors from E (128 on every SDHC/SDXC card, driver :6976-6986).
2. `note(2)`.
3. `debugEraseBlock(E)`: CMD32 E, CMD33 E+n−1, CMD38 (driver :27228-27270).
4. `writeSectorsRaw(E, n, saved)`, the restore.

Expected: ERASE E..E+n−1; WRITE E..E+n−1.

Whether a raw write while mounted adds the FAT[1] session mark (driver :6084-6087) is itself checked here. The
program reads the driver's own count of such marks if it has one, or the run shows the extra WRITE. **An extra WRITE
the program did not expect fails the check until it is explained.** It is never tolerated.

**Pass:**
- the host's CHANGED list equals the program's printed list exactly, entry for entry, fold included;
- no SUSPECT and no LOST;
- overflow 0;
- every CMD record `crc7=ok`.

**A driver retry is a known answer too.** The driver re-sends a block the card refused on CRC (driver :6238-6245).
The program reads the driver's retry count (`getWriteCRCRetryCount`, `SD_INCLUDE_HEALTH`) and adds the CMD12 and the
re-sent write it implies to its expected list.

**Why no ring cross-check in the same run.** On the Edge the logger's receiver is P56 (and P57 with MISO). Those are
the ring's MOSI and MISO observers, both modes need cog 7, and the build allows one (§3.1). MOSI P59 has no third free
observer: P62 is the debugger's. **The cross-check is two runs instead.** The same deterministic program is built
once as the logger and once as the ring. The ring's window, decoded by `rec_extract.py`, must show the same command
frames in the same order as the logger's records for window 1. **Window 1 as written is too long for the ring.** The
default ring keeps 245,760 − 80,128 = 165,632 bytes before a silence's tail (the example's sizing,
`SD_bus_recorder_example.spin2:206-213`), about 5.8 sectors at 28,672 bytes each, while window 1 sends 19. So the
cross-check build shrinks window 1 under a define (`KNOWN_WRITES_SHORT`): CMD24 S, CMD25 S+1 x2, restore CMD25 S x3,
6 sectors in all, with the deepest `MON_DEPTH` that builds. The comparison covers every frame the ring holds whole,
and it must hold at least the last CMD25's. Whether the driver's calls leave gaps of 500 µs, which would split the
window into segments and spare the ring, was not checked (§14).

### 9.3 Certified means

**On the desk, before the bench:**
- **D1**: every new build compiles, and each listing's OBJ + VAR is at most 500,600 (`memory: hub limit`).
- **D2**: the hash check shows no existing binary moved (§12).
- **D3**: `test_log_decode.py` passes, the pattern-table check included.
- **D4**: the `.map` shows one `isp_bus_monitor` image and a long-aligned `logNotes`.

**At the bench:**
- **H1**: A1–A15 all match, with WEL 0 before and after.
- **H2**: the card block passes both windows.
- **H3**: the two-run ring cross-check agrees.
- **H4**: the jumper's effect is measured. `SD_RT_smoke_tests` and the multihandle suite run with the jumper fitted,
  with no other change, and their results must equal their last runs without it on the same card. A13 must pass at
  the driver's rate. If either fails, the jumper or its placement changes before anything else does.
- **H5**: A8's ceiling is recorded in the guide.

---

## 10. Flash: the extension (not built here)

The flash agent will add a flash decoder. This design leaves it four things:
1. **The protocol field.** `LOG_PROTOCOL = 2` is reserved and refused with `E_PROTOCOL` until a flash decoder is
   compiled in. The record's opcode, argument and count fields carry flash meanings unchanged: the opcode byte, the
   address bytes after it (MSB first), and the bytes after the opcode.
2. **The framing hook.** The receiver reset at every rise of CS (§5.3) is the flash's framing, since a flash opcode
   is the first byte after CS falls and has no start bit to search for. The `F_ALIGN_RISK` test applies as it stands.
3. **The Edge set-up, which needs no jumper.** The flash's DI is P59 and its clock P60 (`p2kbArchSpiFlashBoot`,
   `pin_assignment`). A receiver on P57 reaches both (A +2, B +3), with CS read directly on P61:
   `| LOG_PROTOCOL = 2, LOG_RX = 57, LOG_CLK_PAD = 60, BUS_CS = 61, BUS_SCK = 60, BUS_MOSI = 59, BUS_MISO = 58`. No pin
   can receive the flash's DO on the stock Edge: within 3 of P58 and P60 are only bus pins, P57 (taken) and P56,
   which reaches P60 at +4.
4. **The host table.** `log_decode.py` takes opcode semantics from a table. The flash agent supplies the W25Q128JV's
   (the part, `p2kbHwEdgeStandardModuleEdgeStandardModule`, `flash_part`; 24-bit addressing, `protocol_constraints`).
   This project writes no flash opcode into it.

On the P2-EC32MB module P56 and P57 are the PSRAM's CLK and CE (`p2kbHwEdge32mbModuleEdge32mbModule`,
`psram_pins`). So neither Edge set-up applies there as given. The guide says so, and points to the placement rule.

---

## 11. The user's guide chapter (outline)

A new chapter of the instrument's guide, in `src/regression-tests/README.md` and its `.release/` shadow (`memory:
release README shadow tree`), after the ring chapters (the instrument design §5.2):

1. **What the logger is.** It decodes the SD bus as it runs and keeps one 16-byte record per command, with the
   argument, the blocks and how the transaction ended, and none of the data. What it answers: which blocks did this
   program change, by which command. The limit stated plainly: without the MISO receiver, "changed" means "sent in
   full".
2. **How it sees the bus.** One smart pin in synchronous receive mode takes MOSI on A and SCK on B, both within 3
   pins. CS is read directly. Why there is no group-of-8 rule. Why pre-edge sampling.
3. **Set-up 1: SD on the P2 Edge socket, with one jumper.** Why the stock socket offers no receiver pin (§2.1, §2.3).
   The jumper P61 → P55; the receiver P56 (A +3, B −1); the optional MISO receiver P57 (A +1, B −2). The rule that P55
   is left as a plain input. The project's experience with jumpers (the instrument design §1A.4), and the measured
   result of H4. Power off to fit it. The declaration with no overrides.
4. **Set-up 2: flash on the P2 Edge (for the flash decoder).** §10's receiver on P57, no jumper, and the note that
   it needs the flash decoder this release does not carry. The P2-EC32MB note.
5. **Set-up 3: your own wiring.** The placement rule of §4.1 as five steps, with the external header (P22, no jumper)
   worked through, and every `E_PINS` text of rules 11–16.
6. **Declaring and sizing.** The two switch pairs; the overrides of §3.2; `LOG_DEPTH` (16 bytes a command, 4,096 at
   the default); `LOG_KEEP`; declare it once (the instrument design §2.3); `BUS_LOGGER` cannot share a build with the
   ring or the one-shot.
7. **Logging.** `arm`, `trigger`, `note`, `freeze`, `finish`, `stop`, `adopt`; the state diagram (the instrument's).
8. **Reading the result.** `printAll`; `log_decode.py` and its options; every field of a record line; the CHANGED
   list's categories (§8.3); what INCOMPLETE means and that an audit must treat it as a failure; `--byte-addressed`.
9. **Auditing with the fold.** Reading a range back, computing the CRC16s and folding them; a worked example.
10. **Limits.** The measured clock ceiling (A8). The margin at lower sysclks. A byte overrun is not detected, and one inside a data block is silent (§5.5).
    A CS that rises and falls again within about 12 sysclks gives `align?`. The block length on SDSC. The receivers
    drive nothing, but the jumper is a wire on the bus.
11. **Errors.** Every code and text, `E_PROTOCOL` included.
12. **Examples.** `SD_bus_logger_example.spin2` (one raw write logged; §12, L4) and the card block of §9.2 as the
    fuller example.

---

## 12. Build plan

Each step is one commit. The arbiter runs the gates after each. "Logic" means a deep and an adversarial audit,
recorded in `tools/suite_audit_ledger.tsv` (the instrument design §8.3). "Hash check" means the md5 of every
program's `.bin` before and after: the seal's manifest, or the `--compile-only` binaries plus the scratch binaries of
the check_compiles recording entries `#rec`, `#recwrong`, `#recpads`, `#recone`, `#ex*` and `#w34*` (the instrument
design §8.3).

| Step | What | Files | Existing binaries | Audit |
|---|---|---|---|---|
| **L0** | One probe build pair, before L1: wrapping the shared print helpers under `BUS_PRINTS` and adding the `#elseifdef BUS_LOGGER` branches leaves `#rec` and `#recone` byte-identical | scratch only | none | the two md5 pairs |
| **L1** | `BUS_LOGGER` and its `#error`s; `BUS_PRINTS`; the logger's `captureCog`, `lengthRefused` and `releaseLanes` branches; `logPinCheck` and rules 11–16; `E_PROTOCOL`; the API of §7; the DAT of §6.2; the header (THE LOGGER section); three check_compiles entries: `#log` (Edge defaults, compiled into the example of L4, or into a scratch top until it exists), `#logwrong` (`LOG_RX = 52`, refused by rule 12 at run time), `#logdepth` (`LOG_DEPTH = 64`) | `isp_bus_monitor.spin2`, `tools/check_compiles.sh` | **none.** Every new line is under `BUS_LOGGER`; the wrapping is proven neutral by L0 and by the hash check | logic + deep (gate configuration). The audit reads the PASM against §5 (every state, the reset at CS rise, the epoch, the capacity stop, the release); `logPinCheck` against §4.2; each listing's OBJ, VAR and headroom; the `.map`; the inline code size against 288 longs |
| **L2** | `log_decode.py` and its self-tests (§8) | `tools/log_decode.py`, `tools/test_log_decode.py` | none (host only) | deep |
| **L3** | The apparatus program, its pattern table (generated once and committed), its `.expect`, the runner line | `src/regression-tests/apparatus/RT_apparatus_logger.spin2`, `.expect`, `tools/run_apparatus.sh` | none (new) | logic; the flash rule's three proofs read line by line |
| **L4** | The example (one raw write logged, structured as `SD_bus_recorder_example.spin2` is, with the `ERROR:`/ok last line) and the card block of §9.2; their check_compiles entries | `src/regression-tests/SD_bus_logger_example.spin2`, `diagnostic-tests/SD_logger_known_writes.spin2`, `tools/check_compiles.sh` | none (new) | logic (card block), deep (example) |
| **L5** | The bench certification of §9.3: jumper fitted by Stephen with the power off; H1–H5 | the sheet; no source | none | the bench's transcripts, read against §9 |
| **L5'** | Fixes from L5, then L5 again whole | as the fix needs | none outside `BUS_LOGGER` | logic per fix |
| **L6** | The MISO receiver (`LOG_MISO` build option): second receiver, MISO records, the CMD58 OCR byte, apparatus cases with the program driving P58 through a pad of its own (never the flash's DO while P61 is low) | the same files as L1–L3 | none | logic + its bench run |
| **L7** | The guide chapter (§11), written from the certified build | `src/regression-tests/README.md`, `.release/` README if it carries the guide, `.github/workflows/release.yml` (the example's line, the instrument design §5.1) | none (documents) | doc audit |

**Which existing binaries change: none, at any step.** The default builds do not define `BUS_INSTRUMENT`. The ring
and one-shot instrument builds see the same preprocessed text (L0 proves it before L1 relies on it). Everything new is
a new program or a new build.

**What would change that.** If L0 shows the `BUS_PRINTS` wrapping moves `#rec`, the shared helpers are duplicated
under `BUS_LOGGER` instead. That is a second copy of the printer, held to `render_dump` by L2's producer-form cases,
as the instrument design §4 holds its two row producers. Or L1 moves into the fix set ahead of the final
certification, as G1 does (the instrument design §9).

**The estimate, honestly.**
- L1 is the large step: about 1,100 to 1,400 new lines in `isp_bus_monitor.spin2`, of which about 180 longs are
  PASM.
- L2 is about 600 lines of Python with tests. L3 is about 700 lines with its table, and L4 about 500.
- In this project's dispatch terms that is roughly 5 to 8 dispatched tasks of desk work, each with its audit pair.
- Then one bench visit for L5. Plan for a second, since the jumper measurement (H4) and the ceiling (A8) may each
  ask for a change.
- L6 and L7 add 2 to 3 tasks and part of a bench visit.
- `memory: container task estimates run long` says container estimates have run about 4× conservative. These figures
  are not discounted for that, and the bench visits, which are Stephen's time, dominate the calendar.

---

## 13. Risks

| Risk | Mitigation |
|---|---|
| The jumper degrades SCK for the driver | H4 compares two suites with and without it on one card; the result decides before anything else (§9.3) |
| The jumper delays SCK at the receiver beyond the 2-sysclk hold, so the receiver takes the next bit | pre-edge sampling; A13 drives the driver's worst-case timing; if it fails, the fallback is on-edge sampling or a different pad, chosen from A13's results, never assumed |
| A byte overrun goes unseen | the count in §5.4 covers byte times of 112 and 102 sysclks and, with a margin of 21 on protocol paths and an overrun on one fault sequence, 64; none is measured. A lost byte in a frame fails the host's CRC7; one in a data block is silent (§5.5). A8 measures the ceiling, and the guide states it |
| A misframed byte reads as an address | software re-framing per command; the transmission-bit check; CRC7 on the host; LOST records; A9–A11 |
| The record memory fills on a long run | linear buffer with an exact overflow count; INCOMPLETE on the host; `LOG_KEEP` to drop reads; `LOG_DEPTH` sized by the user |
| The pattern test wakes the flash | P60 never changes while P61 is low; the three proofs of §9.1; WEL read before and after |
| The pattern test writes a seated card | empty socket on the sheet; every address at or above `$8000_0000` (§9.1) |
| The `BUS_PRINTS` wrapping moves an existing image | L0 before L1; the hash check after |
| P55 is not free on the bench's carrier | asked at the fitting (§14); the placement rule gives P53 for a MOSI-only logger |
| CT wrap misread on cog 7 | own epoch from low-word wraps, no GETCT WC (§5.6) |

---

## 14. Not checked

- **Whether a selector sees a neighbour's resultant A (chaining).** P2KB names only "read state" and does not say
  (§2.3). The design does not depend on it: no chain reaches on the Edge either way.
- **Every clock count in §5.4 and §2.4.** These are sums of per-instruction figures. No build was made, and no
  listing was read. RFLONG's clocks were not looked up and were taken as WFLONG's 2.
- **The inline code size** of the logger cog against 288 longs (estimated at about 180).
- **Whether P55 is free and reachable on the bench's carrier.** The rig record names P55 only in the retired
  pad-wire layout (`.claude/rig-state:373-374`), and its current notes name P54 alone (`.claude/rig-state:401-403`). The bench asks Stephen when it requests the jumper.
- **The SCK delay through the jumper**, and its effect on the driver (H4, A13).
- **The driver's highest SCK** at 320 MHz in its high-speed path (`SD_INCLUDE_SPEED`). Not read; A8 covers the range
  up to 50 MHz.
- **The card's busy time per block.** Used in §2.4 only as an assumed 250 µs, to size B's ring. It is not a
  measured figure, and B's rejection does not rest on it: points 1 and 3 decide.
- **The W25Q128JV's status-register layout (WEL = bit 1) and opcode table.** The datasheet is not in the tree, and
  P2KB names the part and the boot ROM's `$05`, `$04`, `$66` and `$99` only (`p2kbArchSpiFlashBoot`). The flash agent
  owns the table. This project uses `$05` alone.
- **Whether `debugEraseBlock` while mounted causes a FAT[1] session mark.** `do_erase_block` (driver :27208-27270)
  showed none in the lines read; window 2 settles it (§9.2).
- **That an out-of-range CMD24 is refused without writing** by every catalog card. This is the spec's address check,
  not a measurement here, and it is the second safeguard after the empty socket.
- **The CRC7 examples at spec :9864** were not read line by line for this document. L2's tests take them from there.
- **A relative selector across P31/P32** (rule 14), as for the ring's rule 7.
- **Whether gaps between the card program's driver calls exceed 500 µs**, which decides how the ring segments the
  two-run cross-check (§9.2).
- **Two `#elseifdef` branches in one chain beside an `#ifdef` that defines a symbol** (§3.1). `#elseifdef` is used in
  this file, but not in this shape. L0 builds it.
