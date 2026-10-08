# P2 Inter-Cog Channels

**Every channel by which one cog can affect another — direction, what the receiver must opt
into, and whether the effect can be attributed to its source.**

---

## Provenance

⭐ **Author: Stephen, 2026-09-08.** Recorded verbatim from an outline he is writing — it is
that document's third outline bullet, under a section whose §5.1 *"has already given the
governing rule"*.

⛔ **That governing rule is NOT reproduced here**, because it was not supplied with the
excerpt. This page enumerates *what crosses between cogs and in what direction*; it does not
state the rule that governs when you may rely on any of it. Fetch §5.1 from the source
document before treating this table as design guidance.

⚠ Recorded as given. Nothing below has been re-derived from P2KB or measured in this tree;
where this project has since checked a row against its own vehicles, that is called out in
§"What this project has established", separately and below the table — never mixed into it.

---

## The table

*The third outline bullet.* §5.1 has already given the governing rule; this enumerates what
actually crosses between cogs, and in what direction.

| Channel | Direction | Opt-in | Attribution |
|---|---|---|---|
| Pin `DIR`/`OUT` | all-to-all | none | none |
| Pin commands | all-to-all, per-pin mask | none | none |
| **LUT write mirroring** | `i^1` only, **write-only**, one direction per half | receiver's `SETLUTS` | none — the sender learns nothing |
| LUT event notification | `i^1` only, top four longs only | receiver's `SETSEn` | — |
| 16 locks | all-to-all | allocation | **`lock_cog`, and it is stale for a free lock** |
| `COGATN` | all-to-all doorbell | receiver's `SETSEn`/`POLLATN` | none |
| `COGBRK` | all-to-all | receiver's `brk_mode[08]` **and** hub-side `brk_ena` | none |
| System counter `ctl`/`cth` | hub-to-all, broadcast | — | — |
| RNG | hub-to-all, one permutation per cog | — | — |
| CORDIC | all-to-one-to-all, slotted | — | — |

---

## Why the fourth column is the one that matters

⭐ **Seven of the ten channels have NO attribution.** An effect arrives and the receiver
cannot learn which cog produced it. That single property is what makes multi-cog faults on
this chip present as *"something changed and nothing did it"*.

⛔ **The one channel that appears to offer attribution is the one that will mislead you.**
`lock_cog` names the owning cog — **and it is stale for a free lock**. So a "who holds this
lock?" query returns a plausible cog id for a lock nobody holds. That is the
reading-that-cannot-be-wrong trap in silicon: a field that always answers has not been
checked, it has been read.

⚠ **Two rows are all-to-all with no opt-in AND no attribution** — `Pin DIR/OUT` and
`Pin commands`. Nothing a cog can do protects it from either. Any cog may reach any pin, and
the affected cog has no way to discover which one did.

⭐ **`i^1` is a hardware pairing, not a policy.** LUT write mirroring and LUT event
notification cross only between cog `i` and cog `i^1` — 0↔1, 2↔3, 4↔5, 6↔7. Which cog you
happen to be launched into therefore decides whether these channels exist for you at all,
and cog assignment is not usually something a design controls.

---

## What this project has established against this table

⚠ Kept separate from the table above on purpose: the table is Stephen's, these are ours.

- **LUT write mirroring is EXCLUDED for this tree.** `SETLUTS` appears nowhere in any
  `.spin2` file (checked 2026-09-08), and the table makes it the receiver's required opt-in.
  Neither LUT row can be live here.
- **The lock row now has its mechanism** — see `P2-LOCK-SEMANTICS.md` (2026-09-08). The clear
  is a *standing hardware condition*, `!lock_ena[i]` where `lock_ena[i] = cog_ena[lock_cog[i]]`,
  not an event at `COGSTOP`; that is exactly why `lock_cog` is **stale for a free lock**, as the
  table says. ⭐⭐ And it adds a half the table does not cover: the lock **state** falls away but
  the **allocation** does not, so stopping a cog **leaks the lock number** — sixteen and
  `LOCKNEW` returns nothing forever. Our own 3/3 measurement
  (`src/micro_sd_fat32_fs.spin2:1223`) recorded the observation with the wrong mechanism
  attached.
- **Pin `DIR`/`OUT` merging is a flat OR across all sixteen cog slots**, so the cog holding an
  offending bit need not be the cog you are watching. Recorded 2026-09-08; see also the
  standing note that a streamer-driven pin needs `DRVL` (not `OUTL`, not `FLTL`) before
  `XINIT`, because the streamer's word is ANDed with `DIR` and ORed with `OUT`.
- **`DEBUG_COGS` is the per-cog debug-interrupt enable, so it bears on the `COGBRK` row.** The
  debugger's `HUBSET` carries the per-cog enables, all eight by default. A cog in the mask takes
  a debug interrupt at every `COGINIT` aimed at it, whether or not it ever prints. A cog outside
  it takes none, so clearing a cog's bit removes it from the debug mechanism, not just from
  emitting. See `DOCs/Plans/ext-agents/P2-DEVELOPMENT-TECHNIQUES.md` §2.1. *(Corrected 2026-09-19: this bullet
  previously said `DEBUG_COGS` gates emission only and that a `-d` build installs the ISR in
  every cog regardless.)*

---

*Recorded 2026-09-08. ⛔ The table is Stephen's text and is not to be edited to match later
findings — record a disagreement below it instead.*
