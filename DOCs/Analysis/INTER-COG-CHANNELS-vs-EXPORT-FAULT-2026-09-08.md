# The inter-cog channel table applied to the export fault

**2026-09-08. Container-side analysis, no bench time.** Applies Stephen's inter-cog channel
table (`DOCs/Reference/P2-INTER-COG-CHANNELS.md`) to what crossing 36 measured.

⛔ **This is an analysis, not a finding.** It names candidate mechanisms and the observations
that separate them. Nothing here is asserted as the cause.

---

## 1 · What crossing 36 established, restated as a dependency structure

| Arm | Worker cog | 224 KB buffer | Result |
|---|---|---|---|
| A | — | — | CLEAN, 50 000 records |
| B | — | ✔ | CLEAN, 50 000 records |
| C | ✔ | — | **TRUNCATED at 220**, no corruption |
| D | ✔ | ✔ | **TRUNCATED at 392 AND CORRUPTED** |

- **Truncation depends on the worker cog alone.**
- **Corruption depends on the worker cog AND the buffer.**
- Arm C had **no card and no streamer**. 6 of 6 failed on the worker arm against 17-25 % for a
  real export.
- Arm D's damage is **one table entry**, `txHexDigits[13]`: every corrupted character is the
  hex digit `D`, and **zero base64 fields were malformed** across the same records.

---

## 2 · The table row by row, against this vehicle

| Channel | Status here | Why |
|---|---|---|
| Pin `DIR`/`OUT` | ⭐ **LIVE** | `sd.start()` configures SD smart pins on the worker arm (`SD_transport_soak.spin2:152`). Merging is a flat OR across all sixteen cog slots — no opt-in, no attribution. |
| Pin commands | ⭐ **LIVE** | Same call path; per-pin mask, all-to-all, no attribution. |
| LUT write mirroring | ⛔ **EXCLUDED** | `SETLUTS` appears nowhere in any `.spin2` in this tree (checked 2026-09-08). The table makes it the receiver's required opt-in. |
| LUT event notification | ⛔ **EXCLUDED** | Same — requires the receiver's `SETSEn` on the top four longs. |
| 16 locks | ⚠ **LIVE, and doubly unreliable** | The driver holds `api_lock`. `lock_cog` is **stale for a free lock**, and this project measured that **`COGSTOP` releases a held lock** (3/3) against a doc page saying it does not. Two independent ways to be wrong about ownership. |
| `COGATN` | ⭐ **LIVE** | The driver's mailbox is built on `COGATN`/`WAITATN`. All-to-all doorbell, no attribution. |
| `COGBRK` | ⭐⭐ **LIVE — and it is the debug mechanism itself** | See §3. |
| System counter | not implicated | Broadcast, read-only. |
| RNG | not implicated | One permutation per cog; nothing here consumes it. |
| CORDIC | ⚠ unchecked | "Recovered by arithmetic, not by tag" — a slot mis-count reads another cog's result. Not obviously used by this vehicle; listed so the axis is not silently dropped. |

---

## 3 · ⭐⭐ The strongest TRUNCATION candidate: debug is itself an unattributed cross-cog channel

The `COGBRK` row is not a bystander here. **The debug system is the thing under test and the
thing doing the crossing.**

- Debug is the **highest-priority interrupt** and "can interrupt any code including other
  interrupt service routines" (`p2kbArchDebugInterrupt`).
- **A `-d` build enables the debug interrupt in every cog in `DEBUG_COGS`, which by default is all
  eight.** So by default every cog satisfies the hub-side half of `COGBRK`'s opt-in, and takes a
  debug interrupt at each `COGINIT`, whether or not that cog ever emits. A cog outside
  `DEBUG_COGS` takes no debug interrupt.
- `COGBRK` is **all-to-all with no attribution**.

⭐ **Adding a cog to a `-d` build therefore adds a participant to an all-to-all, unattributed
break mechanism that shares one transmitter — even if the added cog emits nothing.** That is
exactly arm C: a worker cog with no card, no streamer, emitting nothing, and truncation
appears.

⭐⭐ **There is an in-tree precedent with the same dependency structure, recorded long before
this campaign.** `src/DEMO/README.md:40`:

> "Do NOT use the `-d` (debug) flag when compiling the demo shell. The debug runtime emits
> **cog-start frames on pin 62** that **corrupt the serial output when the SD worker cog starts
> mid-session** (e.g., during `mount`)."

**Worker-cog start corrupting debug-channel serial output is already a known, recorded
behaviour of this system.** It was never connected to the export fault.

⚠ **What that precedent does NOT explain on its own.** A cog-start frame is a single event at
`sd.start()`, and the observed stops are at records 11, 13, 15, 26, 220 and 392 — not at
record 0. So either the perturbation is ongoing rather than a start event, or the start event
leaves the channel in a degraded state that fails later. **Not resolved here.**

---

## 4 · ⭐ What the table EXCLUDES, which is the more useful half

**No row in the table writes a single long into another cog's hub data.** Hub is written by
the cog itself; LUT mirroring is the only memory-crossing channel and it is excluded here for
want of `SETLUTS`.

⭐ **So arm D's corruption is almost certainly NOT a cross-cog leak.** It is a **wrong-address
hub write by a cog that legitimately writes hub** — which is what the earlier reading already
suspected: `txHexDigits` sits in a block of string constants nothing in the program ever
writes, so "a stray write there is something computing a wrong address, not an overflow from a
neighbour."

⚠ **And that is why the 224 KB buffer is required for corruption without being its cause.**
Adding 224 KB of `DAT` **moves the hub layout**. A wrong address that lands on nothing
observable in arm C lands on `txHexDigits[13]` in arm D. **The buffer selects the victim; it
does not do the writing.** This is consistent with the buffer already having been exonerated
as a *cause* by 50 000 clean records in arm B.

⛔ **Consequence for the search:** stop looking for a channel by which the worker cog reaches
the emitter's table. Look for **which cog computes an address wrongly**, and note that the
worker cog's presence is required — so it is either the worker's own write, or a write whose
address depends on the worker existing.

---

## 5 · ⚠ A record conflict that just became material

`.claude/rig-state` carries:

> `p62.conflict:` ⚠ UNRESOLVED RECORDS CONFLICT — the run sheet says P62 is the debug TX;
> bench memory (sessions 72/73) says P63 is TX and P62 is SAFE. **Immaterial so far. Resolve
> before designing around either pin.**
> ⭐ This contradiction is the reason this file exists.

**It is no longer immaterial.** The worker arm configures SD pins at **58-61**
(`SD_transport_soak.spin2:112-115`), and `SD_SCK = 61`:

- If the debug TX is **P62**, it is the **immediate neighbour of SCK** — the highest-activity
  SD pin — and the unattributed flat-OR pin merge becomes a first-class truncation candidate.
- If the debug TX is **P63**, SCK is two pins away and the proximity argument weakens. ⛔ Note
  rig-state also carries `p63: ⛔ NEVER configure P63`.

⛔ **This must be resolved before any pin-proximity conclusion is drawn.** It is the bench's
field to resolve, and rig-state already says so.

---

## 6 · Discriminating observations, cheapest first

⭐ **All three are measurements with a named product. None is "run it and see if it fails."**

### D-A · Move the worker cog's pins away from the debug TX — **no card needed, one constant**

The worker arm's pins are four `CON` values (`:112-115`). Point them at a pin group far from
the debug TX and rebuild. Arm C already proves **no card is required** to reproduce
truncation, so this costs one compile and one run.

| Result | Reading |
|---|---|
| Truncation **follows the cog** regardless of pins | ⛔ Pin `DIR`/`OUT` and pin-command merging are **excluded**. Points at `COGBRK`/debug-ISR contention. |
| Truncation **vanishes** with the pins moved | ⭐ Pin proximity or pin merging is implicated, and §5's P62/P63 conflict must be resolved next. |

⚠ **Do not use this to "fix" anything.** It is a discriminator; moving pins to make a symptom
go away would be exactly the regression this project forbids.

### D-B · The `DEBUG_COGS` arm that already exists

`diagnostic-tests/SD_bus_capture.spin2:1336-1337` already carries
`#ifdef DEBUG_COGS_MAIN → DEBUG_COGS = %0000_0001`. ⚠ **It is in the capture vehicle, not in
`SD_transport_soak.spin2`** — porting the two lines is trivial.

⭐ **`DEBUG_COGS` is the per-cog debug-interrupt enable**, not just an emission filter. A cog
outside it takes no debug interrupt at all, including the one at its `COGINIT`
(`DEBUG-COG-PARTICIPATION-2026-09-12.md`). So this arm removes the worker from the debug
mechanism entirely, and both results are informative:

| Result | Reading |
|---|---|
| Truncation **vanishes** with only cog 0 in `DEBUG_COGS` | ⭐ The worker's **debug participation** owns the fault, and `DEBUG_COGS` is the fix |
| Truncation **unchanged** | Debug participation is **eliminated**. What remains is the worker's pin configuration (D-A), its hub traffic, or its `LOCKNEW` |

### D-C · Sweep the alphabet to settle index-31 vs every-4th-byte

Unchanged from the pre-registered arm and still owed: the swept-content soak separates
"alphabet index is corrupt" from "every 4th byte is corrupt", which **no capture log can ever
separate**. ⭐ Arm D's hex/base64 split has already shown the same technique working — the
damage was localised to `txHexDigits[13]` precisely because base64 renders through a different
table.

---

## 7 · What this analysis does NOT establish

- **No mechanism is asserted** for either fault.
- **The truncation candidates are not separated.** `COGBRK`/ISR contention and pin merging both
  predict "appears when a second cog exists"; D-A separates them and has not been run.
- **§3's precedent is a match in dependency structure, not a proven identity.** A start-time
  frame does not by itself explain a stop at record 220.
- **The bimodal stop points remain confounded** — power cycle versus what ran before it. This
  analysis adds nothing to that and does not attempt to.

---

## Revision history

- **2026-09-08** — written.
- **2026-09-19** — §3 and §6 D-B corrected. Both said a `-d` build installs the debug ISR in every
  cog regardless, and that `DEBUG_COGS` gates emission only. `DEBUG_COGS` is the per-cog
  debug-interrupt enable (all eight by default), so a cog outside it takes no debug interrupt, and
  D-B's reading table is restated to match.
