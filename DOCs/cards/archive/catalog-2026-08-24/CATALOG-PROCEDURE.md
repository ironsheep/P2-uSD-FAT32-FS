# SD Card Catalog Procedure

The standard sequence for adding a card to the catalog or re-characterizing an
existing entry. All steps run from `tools/` via `run_test.sh`.

## The two tables, and the rule that keeps them apart

The catalog publishes performance in **two tables that are never merged**:

| Table | Instrument | What it measures |
|---|---|---|
| Card capability (random access) | `diagnostic-tests/SD_speed_characterize.spin2` | The **card**. Random single-sector reads pay full internal seek latency, so cards spread ~38x |
| Driver throughput by traffic type | `src/UTILS/SD_performance_benchmark.spin2` | The **driver**. Sequential and file traffic, where the bus limits and cards nearly converge |

**Never compare a number from one against a number from the other.** They ran
different workloads. A comparison across instruments shows a large gain or loss
that is purely an instrument change, and a single mixed table is exactly how the
old catalog produced rows that were not comparable to each other. When you need a
before/after, the comparator is a **same-instrument, same-session** arm.

**Rows are harvested, not transcribed.** Both instruments emit `CATALOG-CARD` and
`CATALOG-ROW` lines. `tools/harvest_catalog.sh` turns a set of logs into the
Markdown tables:

```bash
./harvest_catalog.sh logs/SD_speed_characterize_*.log logs/SD_performance_benchmark_*.log
```

Hand-transcription is what produced three different row labels for one
measurement across eras, and six cards whose data never reached the summary at
all. It also refuses to emit a table spanning two driver versions.

**Every run stamps the driver version.** `driverVersionString()` goes into both
instruments' output and into the harvested banner, because throughput is a
property of the driver as much as of the card.

## Two populations of card, and only one of them gets a record

**A catalog card is committed to this project permanently.** It stays available to
be re-measured for as long as it works, and **dying is the only way out** of the
population. That commitment is the entire basis of the pristine-table format: one
banner naming the driver version, no per-row provenance and no exception table is
only honest because a full re-sweep is one afternoon — which is only true if every
card carrying a performance row is still on the shelf.

**Everything else is working stock**, needed elsewhere. Such a card may be measured
while it is on the test rig, but it then goes into service and never comes back.

| | Catalog card | Working stock |
|---|---|---|
| Card record | **Yes** | **No** |
| Performance row | Yes | Never |
| Re-measurable on the next release | Yes | No |
| Leaves the population when | It dies | It is deployed |

**Measurements from working stock go in the experiment record that produced them**,
not into a card record. A card record asserts re-sweepability; a one-shot number
from a card that has left is an experiment datapoint. Keeping the two apart is what
keeps the card-record population exactly equal to the re-sweepable population, which
is what makes the check mechanical.

### Marking identical units: a violet mark means catalogued

Two units of one product are indistinguishable by eye, and a card record is useless
if nobody can tell which card in the hand it describes. The convention, already in
effect for the 32 GB Gigastone pair and now deliberate:

> **A violet permanent-marker mark means: this is the retained, catalogued unit.**

**Use permanent marker, not highlighter.** A highlighter mark can rub off in handling.
A do-not-deploy signal that can be wiped away by a thumb is not a signal — a
catalogued card reading as unmarked is a retained card in the deploy pile.

That makes the mark carry information rather than being an arbitrary tiebreak, and
it doubles as a **do-not-deploy** signal — a marked card is committed to the project,
and retained cards leave the population only by dying.

#### When BOTH units of a pair are retained, the mark means something narrower

**This applies to the Lexar Silver Plus 128GB pair — a pair where both units are
catalogued from the start.**

The rule above reads the mark as *catalogued vs. not*, which is correct only while
exactly one twin of a pair is in the catalog. Where **both** are retained, that
reading fails in the dangerous direction: the unmarked unit becomes a catalogued,
retained card wearing a "deployable" signal — precisely the state the
do-not-deploy mark exists to prevent.

*** SO THE MARK IS NOT A STATUS SIGNAL AT ALL. IT IS A VISUAL DISAMBIGUATOR AMONG
IDENTICAL CARDS, AND NOTHING ELSE, EVER. *** It is applied only when there is
ambiguity to resolve, which means:

| Situation | Marked? |
|---|---|
| **One** catalogued unit of a product | **No mark** — nothing to tell it apart from. The Lexar Red 64GB is the worked example: catalogued, retained, **unmarked** |
| **Two** catalogued units of one product | **Mark one, leave one unmarked** — the mark says *which of these two*, not *whether this one counts* |

**That is why it cannot mean "catalogued".** Read the two rows together: an
unmarked card is catalogued in the first and is one of two catalogued cards in the
second — while an unmarked twin of a *non*-catalogued pair means something else
again. Three situations, three meanings, one absent mark. The mark simply does not
carry that information and never did reliably.

When two units are paired in the catalog (retained), they must be told apart from
the label; the violet mark is the visual way of telling apart otherwise identical
cards in the catalog.

> *** THE `Disposition:` LINE IN THE RECORD IS THE AUTHORITY ON WHETHER A CARD MAY
> LEAVE. THE MARK NEVER IS. ***

That is the rule that makes both readings safe, and it costs nothing because
`Disposition:` already exists and is validated by `tools/check_card_labels.sh`.
An unmarked card is **not** evidence of anything on its own: read its PSN, find its
record, read its disposition. The mark is a handle for the hand, not a claim about
status — and unlike a record, a mark cannot be validated by a script.

**Practical consequence for a both-retained pair:** mark one, leave one unmarked,
record the state in each card's `Physical mark:` line, and **confirm the mark
against the PSN in a transcript at first seating**. Nothing downstream can recover
which physical card a record describes if that binding is never captured, and the
cards are indistinguishable by every other means — same label, same silicon key,
often the same manufacturing month. Cards bearing a mark record
it in a **`Physical mark:`** line, so the hand-to-record mapping survives outside
the run notes where it currently lives.

Confirm the mark against the PSN once, in a transcript, and state it in the record.
The 32 GB pair is the worked example: the marked unit is `$0000_01C9`, unmarked is
`$0000_01C7`, PSN-confirmed in every socket-comparison run.

### Naming the second unit's record

One record per physical card, not per product — a record that cannot be matched to
a card in the hand is the thing this section exists to prevent. Record *filenames*,
however, are product-level (`gigastone-00000-32gb.md`), so a second unit of the same
product needs a distinguishing name.

> **Suffix the serial: `gigastone-00000-32gb-01C7.md`.**

The serial is what every transcript keys on, it is already the disambiguator this
section relies on, and unlike the physical mark it cannot change — the mark's colour
and medium have both changed once already. Do not suffix with the mark or with
"unmarked" for that reason. A dated suffix means something else and is taken:
`gigastone-00000-32gb-recert-2026-05-24.md` is the *same* unit re-measured.

Both records of a pair reference the same `CARD-LABELS.md` entry; the label master
is product-level and `tools/check_card_labels.sh` requires only that each entry be
referenced by at least one record.

Every card record therefore carries a **`Disposition:`** line, validated by
`tools/check_card_labels.sh`:

| Value | Meaning |
|---|---|
| `retained` | Committed to the project; re-measurable. The normal case |
| `dead` | Was retained, has failed. Record and historical data stay; no new rows |
| `deployed` | Measured once, then went into service. Should rarely have a record at all |
| `not-in-possession` | Never ours, or returned — e.g. a customer's card |
| `not-located` | Believed retained, cannot currently be found |

Availability used to live in prose scattered across three documents. Reading it
that way is how the working 8 GB Kingston came to be annotated with the death of a
different, uncatalogued 2 GB Kingston.

## Arrival protocol — what happens when a card reaches the socket

*Two branches, and which one applies is decided by whether we have seen the card
before — not by what the card appears to contain.*

### Branch 1 — a card already in our catalog

**Audit on arrival, then fsck only if the audit says so.**

```bash
./run_test.sh ../src/UTILS/SD_FAT32_audit.spin2 -t 300
```

A catalogued card has a known-good state to be compared against, so an audit is
meaningful and a divergence is a finding rather than a surprise.

> **The audit-then-fsck rule routes every arriving card through `fsck`, so this branch
> is still NOT safe to adopt as standing procedure — but the reason has changed.**
> Two defects are addressed, and one is not yet verified on hardware:
>
> - *Prints `repaired:` for a write it never verified* — **FIXED and VERIFIED on
>   hardware.** `doRepairWrite()` checks the write status, reports failure, counts an
>   error and returns false; the failure path was exercised on `$0000_0E2F`
>   (`Errors: 2046`, `Repairs: 0`, zero successful writes).
> - *Computes a repair from a read it already reported failed* — **FIXED, NOT YET
>   VERIFIED.** The pass-4 site withholds the sync verdict, declares the free count
>   unmeasured, and leaves FSInfo untouched when the FAT scan aborts. **It has not run
>   on hardware.**
>
> **Adopt this branch only after that hardware verification passes.** Its first real
> exercise would otherwise be on arriving cards, some of them one-shot.

### Branch 2 — a card we have never seen

**Assume nothing about the filesystem. It may be absent, damaged, non-FAT32, or a
foreign format, and none of those mean the card is faulty.**

The rule: *the test sequence for a card never seen before must not depend upon a
usable filesystem.* And the corollary:
**mount()-dependent tests cannot run until the card is formatted — but everything
else can, and it runs first.**

Three tiers, in this order:

| Tier | Needs | What it yields |
|---|---|---|
| **1. Identity** | `initCardOnly()` — **no filesystem** | CID/CSD/SCR/SD-Status, silicon key, PSN. This is what makes the card *known*, and it must never be blocked by filesystem state |
| **2. Raw measurement** | `initCardOnly()` — **no filesystem** | Single- and multi-sector read/write throughput, random access. The whole raw arm of the catalog |
| **3. File-level measurement** | a mounted FAT32 volume | Handle-API throughput, FAT overhead, mount/unmount timing |

**Tier 3 is the only tier that needs a volume.** If the card has none, tiers 1 and 2
still produce a complete, publishable row — the transcript says which tier was
reached, and a missing tier 3 is a recorded state, not a failed run.

### exFAT arrivals — the normal case for SDXC, and the standing rule

**Most never-seen cards above 32 GB arrive as exFAT.** The SD spec ties exFAT to
the SDXC/SDUC classes (SD Physical Layer Simplified Specification v9.10, §4.13.2 —
*"the FAT Update sequence is based on the exFAT file system for SDXC/SDUC"*), and every 64 GB and
128 GB card in this drawer is SDXC. **This driver is FAT32-only.** So an exFAT
arrival is the expected state for most of the catalog, not an anomaly and not a
fault.

**Standing rule: a never-seen card from our own stock that
arrives non-FAT32 is formatted to FAT32, and that is a no-cost operation.** These
are new cards held for deployment; they are formatted again for their purpose when
they are deployed, so **their arrival content is not wanted and nothing is lost by
replacing it.** A catalog row needs both raw and file-level numbers and the
file-level tier cannot exist without a FAT32 volume, so the format is simply part
of onboarding.

**Do not add ceremony here.** Roster membership is the whole check — nothing on
these cards is evidence, and a procedure that treats blank stock as if it were is a
procedure the tester learns to skim, which is exactly how the caution gets missed on
the card where it counts.

**The pre-capture discipline applies where content can matter, and only there:**

| Case | Format | Capture before it |
|---|---|---|
| **Our own new stock** *(these)* | free, on the roster | nothing owed — identity and measurements are captured anyway because that is the point of seating it |
| **A card that is not ours** — customer, returned, sent to diagnose | **never** | its content *is* the evidence |
| **A card whose state is part of an open finding** | **not until released** | the finding. `$0000_0E2F` is the worked example |

> *A note on ordering, for the two rows that are not blank stock.* Raw throughput
> does **not** require a filesystem — every raw arm calls only `readSectorRaw` /
> `writeSectorRaw`, which work under `initCardOnly()`. In `SD_performance_benchmark`
> a failed `mount()` falls back to `initCardOnly()` and the raw arms still yield
> rows, **reads only** (with no mounted volume nothing says which sectors are free, so
> nothing is written), and **`-D READ_ONLY`** runs the benchmark without writing at
> all: the raw read tests then time reads of the region the program would otherwise
> write (free clusters inside the volume's data area, or sector 0 onward with no
> volume), and the file tier does not run. Without `-D READ_ONLY` on a mounted
> volume the benchmark writes one 64-sector region it first reads and keeps, restores
> and reads back, and the file `PERFTEST.BIN` (it refuses to run the file tier if that
> file already exists). So the raw tier is reachable on a card we
> may **not** format — the case where the ordering matters — and it buys nothing
> extra for blank stock, which gets formatted anyway.

### Formatting — permission is granted over a roster, and the roster is closed

**A card is formatted only when FORMAT permission covers it.** Permission is not
per card — that is unworkable at twenty-plus cards and an unworkable safety rule
gets bypassed rather than followed. It is granted **per session, over an
enumerated roster**.

> *** FORMAT PERMISSION AND WRITE PERMISSION ARE NOT THE SAME GRANT, AND THIS ROSTER
> GOVERNS FORMATTING. *** Write tests are not the issue; FORMATTING is the distinction.
> Writing is ordinary test activity;
> **formatting is the destructive act**, because it replaces on-disk state that on some
> cards *is* the evidence and cannot be recreated. A card can therefore be fully
> write-testable and still absolutely not formattable — `$0000_0E2F` is the worked
> example, where provoking a write that FAILS is the whole measurement. Do not read a
> withheld format permission as a prohibition on writing, and do not read a granted one
> as permission to reformat a card whose state is under investigation.

**The grant, in the form that is both practical and safe:**

1. **Enumerate the roster when the grant is given**, not as cards arrive. Name the
   set — *"the five Camera Plus units"*, *"working stock"*, a list of PSNs. Record
   it in the run notes at grant time; that record is what a later transcript is
   audited against.
2. **The roster is closed at grant time.** A card seated afterwards **does not
   inherit the grant** merely by being present in the same session. That is the
   whole failure mode an open-ended session grant has: someone grants *"format as
   needed today"*, a card arrives mid-session that should not be touched, and the
   grant silently stretches to cover it.
3. **Identity precedes permission, and it is now free.** Tier 1 needs no
   filesystem, so the membership check is mechanical: read the PSN, ask whether it
   is on the roster. **Not on the roster → no permission → measure to tier 2 and
   stop.** No judgement call at the socket.
4. **The grant expires with the session.** It is not carried into the next one,
   because the roster that justified it was assembled for this one.

**Never inside a blanket grant, whatever the roster says:**

- **Cards that are not ours** — customer cards, returned units, anything sent to us
  to diagnose. Their content *is* the evidence.
- **Any card whose current on-disk state is part of an open finding.** A card that
  produces a finding **drops out of the grant** the moment it does, and stays out
  until the finding is released. `$0000_0E2F` is the worked
  example: it arrived as ordinary stock and became a live reproducer mid-session,
  at which point formatting it would have destroyed the only instance we have.

**A write grant covers formatting.** A write grant means the content is not needed:
format and complete the test. There is no narrower reading where scratch writes are
permitted but a reformat is not.

**Standing exception:** the regression card. Authorizing a regression run
authorizes destroying and reformatting it.

*Why the shape matters:* permission to **measure** is not permission to **format**.
Seating and identifying a card costs nothing and is reversible; formatting is
neither. The roster is what lets a sweep move at speed without the grant quietly
widening to cover the one card nobody meant to include.

## Shape the measurement by what must be characterized, not by urgency

**Standing instruction: *shape the testing by what needs to be characterized, not by
a sense of urgency.***

Cards bound for deployment are one-shot **at release**, not at seating. While a card
is in hand it can be seated, measured, set aside and seated again. The rule that
nothing may be left uncaptured when a card is released is unchanged; what it does
**not** license is compressing an experiment into a single pass because the card
feels scarce.

Two ways that distortion showed up here before it was named, both worth recognising
again:

- **A defensive capture instead of a design.** "Get everything while it is in the
  socket" produces a complete row and a confounded experiment — which is exactly how
  two units of one product came to be measured in different card states.
- **A weaker instrument chosen because it fits one seating.** A null result from one
  card is a measurement with error bars; uniform conditions across every card is a
  property. Prefer the property when time allows, and time usually allows.

**The canonical state for a catalog row:** formatted by us, `-D REPEAT_3` or better,
publish the runs 2–3 band. Post-format because that is the path every new card takes
into this catalog; runs 2–3 because run 1 is a measured outlier in both directions.
A row taken any other way is not comparable to the rows beside it, and a table of
rows that are not comparable is the defect this catalog already carries once.

## Run variance is measured BEFORE instance variance

One physical card has been measured moving up to **3x between rounds**, with 6x
dispersion inside a single measurement loop, while another arm on the same card
repeated to 0.3%. So:

1. **Repeat one card several times first.** Build with `-D REPEAT_3` (or
   `-D REPEAT_2` / `-D REPEAT_5`); every emitted row carries its run number and the
   harvested table shows the spread as a **range, never an average**. `pnut-ts -D`
   defines a symbol and cannot pass a value, which is why the useful counts are
   named rather than numeric. Do not edit `REPEAT_RUNS` in the source.
2. **Only then compare instances.** Comparing five cards of one model before the
   run-to-run spread is known attributes run noise to units.
3. **Order may matter.** A card's first run can differ from its later ones, so
   record the order runs were taken in.
4. **Any card showing wide dispersion needs repeat runs before a delta is
   believed** — including a delta against a previous release.
4a. **A spread measured on one card family is NOT a threshold for another.**
   Measured: the Gigastone Camera Plus family spreads **17–34 %** on
   writes while the Lexar red spreads **< 0.1 %** and the SanDisk Extreme **< 0.6 %**
   — same instrument, same day. A ~35 % attribution bar taken from the first would
   have dismissed the Lexar's real +43.4 % high-speed gain as noise. **Judge every
   delta against that card's own measured floor**, which is what `-D REPEAT_3`
   produces. And since which family a card belongs to is only knowable *after*
   measuring it, repeat runs cannot be dropped selectively.
5. **The FIRST run is an outlier, and it deviates in either direction.** Measured
   on two units of one product, three runs each:

   | | run 1 | run 2 | run 3 |
   |---|---|---|---|
   | `$0000_0F14` raw_write 512 B | **101** | 327 | 396 |
   | `$0000_0E83` file_write 32 KB | **483** | 361 | 367 |

   Both settle to the same band by runs 2–3; unit 1's first raw write is 3.9x
   **low** and unit 3's first file write 1.3x **high**. So this cannot be corrected
   with a fixed adjustment and it cannot be assumed to be warm-up in one direction.
   **Consequence: never publish a write row from a single pass.** Use `-D REPEAT_3`
   or better on every write measurement, publish the range, and record run order —
   which is what the run-number stamp on each `CATALOG-ROW` exists for.
5a. **NEVER COMPARE TWO ARMS WITHOUT STATING THE CARD'S WRITE HISTORY, AND NEVER
   LEAVE ARM ORDER UNCOUNTERBALANCED.** Rule 5 says the first *run* is an outlier;
   this says the first *arm* is too, and for a different reason. On some cards the
   write rate decays with **cumulative write volume** and recovers with idle, so
   whichever arm runs first measures a more-rested card. A two-armed run that holds the
   order constant — standard first — produces a false finding.

   Measured on a Samsung EVO Select 128 GB, single-sector raw write, KB/s:

   | | card RESTED | card WORKED |
   |---|---:|---:|
   | **standard 25 MHz** | 405 | 187 |
   | **high speed 43.75 MHz** | **463** | 174 |

   High-speed-on-rested is the **fastest of the four cells**, and a second unit run
   high-speed-first decays monotonically **straight through the arm switch with no
   step at the boundary** (463, 457, 442 ‖ 369, 341, 315). The published *"−52 %
   write regression at high speed"* compared rested-standard against worked-high-speed:
   **rest state, not the clock.** On this card the bias outweighs a 1.75× clock change.

   **It is not universal, and that is exactly why it cannot be ignored.** A scan of
   every `REPEAT_3` log on disk: Samsung EVO Select decays deeply (−62 % p1→p3), Lexar
   red and SanDisk are **flat to ±3 %**, Gigastone Camera Plus is noisy rather than
   monotonic. Like rule 4a, which family a card belongs to is only knowable *after*
   measuring it — so the control cannot be dropped selectively.

   **What to do:** counterbalance arm order across the roster (or reverse it on a
   sample and bound the effect), record for every arm how much writing the card has
   taken since it was last idle, and treat a rested card's first arm as a spendable
   one-shot — **a card's rested state can be measured exactly once**, and it *is* the
   measurement. The mechanism consistent with this is an SLC write cache absorbing the
   first burst and then folding once exhausted; cache size scales with capacity, which
   is an open question rather than a settled fact.

## Look-alike units, and what actually distinguishes them

Our set contains **cheap clones**, and **most of them differ by label in ways we can
use — perhaps only two are genuinely identical to each other.** The printed label is
real information for most of the set. The exact set of look-alike pairs is settled as
the sweep runs.

Counterfeits are catalog citizens here — the Lerdisk 1 GB and Cloudisk 2 GB both hold
full records — so this is about telling units apart, not about excluding them.

**So there are three tiers of discrimination, cheapest first:**

| Tier | Distinguishes | Use it when |
|---|---|---|
| **Printed label** | Most of the set | Different products. Real information — do not discard it |
| **Violet permanent mark** | The members of a look-alike pair | Two units are identical to the eye. **Marked = catalogued; unmarked = record owed.** This is the existing convention, already worked for the 32 GB Gigastone pair — it extends to clone pairs unchanged |
| **CID / PSN** | Everything, always | **The roster check, every seating, no exceptions** |

**Why the PSN check is still mandatory even when the label is clear.** Not because labels
are worthless — because **the roster is keyed on PSN, so permission is a PSN question.**
"Read the serial, is it on the list?" is auditable and mechanical; "it looks like the
Lexar red" is a judgement made at the socket with a card already seated. Identity
precedes permission, and identity here means the CID.

**The mark is doing more work than it looks like.** For a look-alike pair it is the only
physical carrier of *which one is catalogued* — the labels agree and nothing else on the
outside differs. That is why a mark that can rub off matters: not untidiness, but a catalogued
card silently returning to the "record owed" pile with nothing to flag it.

### The closed roster stops a card admitting ITSELF — it never outranks catalog admission

Two rules sit next to each other and look like they conflict:

- **The standing grant:** *any card in the catalog is formattable except the known
  exceptions — not our cards, dead cards, and the protected write-failing card.*
- **Closing the set:** *a card whose PSN matched no roster entry does not inherit format
  permission by being present; the roster closed when the grant was given.*

*** THEY DO NOT CONFLICT. The second one governs a card that turns up; it says nothing
about a card the project owner ADMITS. *** Admission to the catalog is the owner's act,
and once a card is admitted the standing grant covers it like any other catalogued card.
The exemption list is what carves out — not the date the card arrived.

**The failure to avoid:** a card that has been explicitly accepted into the catalog, yet is
reported as *"no format permission, needs an explicit grant"* — manufacturing a decision
that has already been made and asking for it again.

**The test, when it is unclear:** *has this card been admitted to the catalog?* If yes,
the standing grant applies unless it is on the exemption list. If it merely appeared in the
drawer, measure to the raw tier and stop. **Do not ask for a re-grant of what the standing
rule already covers** — a question that re-asks a settled decision costs the same attention
as a real one and teaches the reader to skim.

### Censusing serials: one authoritative field per file, never a grep

**This is a recurring trap, so it is written down.** A census that
greps every serial-shaped string and pipes to `uniq -d` reports duplicates that are
not duplicates: records routinely repeat their own PSN in cross-references,
comparison tables and designator blocks. Done that way, the census flagged
**ten** collisions, all spurious.

> **Extract exactly ONE `**Unique ID:**` per record file, then look for repeats
> ACROSS files.** The PSN is field 4 of `MID_PNM_PRV_PSN_MDT`.

The same trap produces a wrong answer when a roster is built — a naive
first-match grep returns a **cross-referenced** serial from another card's table
(`gigastone-astc-64gb` owns `00000F14`; the grep returned `$0001_B9D5`).
`tools/harvest_catalog.sh` extracts this way for that reason.

**What a real duplicate means:** the roster is keyed on PSN, so permission is a PSN
question. Two *distinct units* sharing one PSN would mean the key is no longer unique
and both need a second discriminator. **That has still never been observed** — the
closest-manufactured pair yet seated (Lexar Silver Plus, same product, same month,
serials 676 apart) separated cleanly.

**What a duplicate usually means instead:** one physical card with two record files.
Distinguish before raising an alarm.

### Closing the set, and one thing to watch

A full-catalog sweep reads every roster card's PSN, so its byproduct is a census of the
drawer. **Any physical card whose PSN matched no roster entry is uncatalogued by
definition:** identify it read-only, mark it uniquely in violet, write its record. **It
gets no format permission from the sweep's grant** — that roster closed when it was
given, and a card surfacing afterwards does not inherit permission by being present.
Measure it to the raw tier and stop.

> **Watch for, not yet observed: a duplicate PSN.** Cheap controllers can use naive serial
> counters — several units here carry low sequential values (`$0000_01C7`, `$0000_01C9`,
> `$0000_01F4`, `$0000_03FB`) — so two units reporting the same PSN is plausible even
> though we have never seen it. It costs nothing to catch: **reconcile the physical count
> handled against the number of distinct PSNs captured.** If they disagree, PSN has
> stopped being a unique key for that pair and both need a second discriminator
> (capacity, MDT, measured behaviour) before either is catalogued. That is a finding, not
> a tidy-up.

## Prerequisites

- Card physically inserted in the target socket
  - **P2 Edge socket** (default pins CS=60, MOSI=59, MISO=58, SCK=61) — the production target
  - **External SD header** — `SD_PINS_EXTERNAL` build flag selects pins CS=20, MOSI=19, MISO=18, SCK=21
- Note which socket; performance can vary (Edge has tighter SI margin than the external header)

## Sysclk choices

All tools default to a sysclk from the family "**320 MHz and lower**" (320 MHz is
the documented maximum system clock; tested clean to 340 MHz on two P2 boards, and
at 350 MHz one of the two boards' hub RAM returned wrong bits, so 350 MHz is not
supported). When the
catalog procedure requires multiple sysclk runs of the same tool, at least one
of those sysclks must yield an **exact 25 MHz SCK** so throughput numbers are
directly comparable across cards.

| Sysclk | Default `hp` at target=25 MHz | Actual SCK | Exact 25 MHz? |
|---:|---:|---:|:---:|
| 320 MHz | 7 | 22.857 MHz | no |
| 300 MHz | 6 | 25.000 MHz | **yes** |
| 270 MHz | 6 | 22.500 MHz | no |
| 250 MHz | 5 | 25.000 MHz | **yes** |

Established catalog convention is **300 + 250** for the benchmark sweep. Both
land on exact 25 MHz SCK; 300 MHz samples MISO on-edge (hp 6) and 250 MHz
pre-edge (hp 5), so the pair covers both sampling modes, and the spread isolates
command/overhead-dominated paths (visible at the low-sysclk run) from
bus-bandwidth-dominated paths. Catalog rows taken before the 320 MHz maximum was
set were taken at 350 + 250; those rows stay as recorded.

## Rule: record actual SPI clock when ≠ 25 MHz

**Sysclk alone is sufficient ONLY when `getSPIFrequency()` reports exactly
25_000 kHz.** That's the assumed default; the catalog convention bakes in
"25 MHz unless stated otherwise."

When the driver's probe detunes the SPI clock below 25 MHz (counterfeit /
dummy-CRC / marginal cards), the benchmark entry MUST record both the sysclk
and the actual SPI clock so throughput numbers stay comparable across cards.

| Condition | Catalog notation |
|---|---|
| Both benchmark runs at SPI 25 MHz | `300+250` (bare — 25 MHz assumed) |
| Benchmark detuned at one sysclk | `300@22M+250` (only the detuned row annotated) |
| Both detuned | `300@22M+250@22M` |
| Other SPI target | `300@<N>M+250@<N>M` |

This applies to:

- **`CARD-CATALOG.md` Benchmark column** — short notation as above
- **Per-card data sheets** — record both sysclk AND `getSPIFrequency()` value
  next to each throughput row
- **`CARD-REFERENCE.md` Line 2** — already records SPI MHz; verify it matches
  the benchmark's `getSPIFrequency()` (mismatch is a data-quality bug)

The `SPI Frequency: <N> kHz` line in the benchmark log is the source of truth.
Always read it before transcribing numbers; do not assume 25 MHz silently.

**Why this matters:** Two cards showing the same throughput at the same sysclk
look equivalent — but if one ran at 25 MHz and the other at 21.875 MHz, the
slower-clock card is actually *faster per bus cycle*. Without the SPI annotation,
the catalog conflates "slow card" with "card the driver had to detune."

## Steps

### 1. Identify (fingerprint)

```bash
./run_test.sh ../src/UTILS/SD_card_identify.spin2
```

- Default sysclk: 300 MHz (lands on exact 25 MHz SCK; file-level constant, change if needed)
- Output: L1 to L4 plus the machine lines the SD_card_identify header lists — paste into `CARD-REFERENCE.md`
- Also reports `getSPIFrequency()` (driver's settled operating SPI rate) and
  `cardWarnings()` (CW_NO_DATA_CRC for dummy-CRC cards, etc.)

### 2. Characterize (full register dump)

```bash
./run_test.sh ../src/UTILS/SD_card_characterize.spin2 -t 90
```

- Default sysclk: 300 MHz (lands on exact 25 MHz SCK; file-level constant)
- Output: every CID/CSD/SCR/OCR/MBR/VBR field, marked `[USED]` or `[INFO]`
- Ends with `END_CHARACTERIZATION` **and** `END_SESSION`, so the run exits cleanly
  as soon as it is done. If you see a red `TEST FAILED (Timeout)` on a completed
  characterization, the tool has lost its `END_SESSION` -- that is a defect to
  report, not a normal outcome to work around
- **Was bug `#3240`, fixed in v1.8.0.** `SD_card_characterize` uses
  `initCardOnly()`, and running it after another tool that had used the card
  used to fail to init until the board was power-cycled. The cause was the boot
  sequence leaving the card mid-transfer on boards where the microSD socket
  shares pins with the boot flash; card initialisation now issues a
  stop-transmission command first. **No power cycle is needed between steps on
  v1.8.0 or later.**

### 3. Card capability — random access

```bash
./run_test.sh ../diagnostic-tests/SD_speed_characterize.spin2 -t 300
```

- Populates the **card capability (random access)** table.
- Walks a speed ladder and, at each level that passes, reports random-access
  throughput and latency from 10,000 random single-sector reads.
- **This tool leaves the production speed bound in force** and never clocks the
  card above its ceiling: its ladder runs from 18 to 25 MHz in default speed
  mode, and it says so in its own transcript. It prints the **LANDED** clock
  read back from the driver at each level, not a predicted one — a level whose landed clock differs from the
  request is flagged in place, and its numbers belong to the landed clock.
- Read the `CATALOG-ROW: instr=random_access` lines, or harvest them.

### 4. Performance benchmark — first sysclk (300 MHz)

```bash
./run_test.sh ../src/UTILS/SD_performance_benchmark.spin2 -D SD_TEST_CLK_300 -t 300
```

> **Timeout 300 s, both clocks** (the value `tools/run_shipped_programs.sh` gives the
> benchmark): a FAT scan of at most 4096 sectors per copy (about 4 MB read), the raw tests,
> the region restore with its read-back, and the file tests with their pattern checks.

- Sysclk: 300 MHz (exact 25 MHz SCK), chosen with `-D SD_TEST_CLK_300`. A build with no
  clock symbol runs at 320 MHz (SCK below 25 MHz) and is not the catalog's 300 MHz run;
  `tools/catalog_generate.py` accepts a bare build only at 320 MHz.
- Output: throughput for RAW single-sector, RAW multi-sector (CMD18/CMD25 at
  8/32/64 sectors), and FILE-LEVEL (handle API) at standard sizes
- Capture the log; paste numbers into the card's per-card data sheet
- **Read the `SPI Frequency:` line** in the log. If it's not 25_000 kHz,
  annotate the benchmark entry per the "Rule: record actual SPI clock" above
  (e.g., `300@22M` instead of bare `300`).

### 5. Performance benchmark — second sysclk (250 MHz)

```bash
./run_test.sh ../src/UTILS/SD_performance_benchmark.spin2 -D SD_TEST_CLK_250 -t 300
```

> **Build the arm; do not edit the constant.** Hand-editing `_CLKFREQ` and restoring
> it afterwards has two faults. It requires a source edit for a measurement run, which
> should never need one, and *"restore when done"* is a manual step whose
> omission is silent — every later row would carry the wrong sysclk and read as
> correct data. `-D SD_TEST_CLK_250` cannot be left on by accident, because it lives in
> the command rather than in the file. It is the one `SD_TEST_CLK_<MHz>` symbol family that
> sets the clock in every program; the benchmark's build with no symbol is 320 MHz, and two
> clock symbols together stop the compile.

- Same throughput categories, lower sysclk
- Per-card data sheet records both rows: `300 MHz` and `250 MHz`
- Card-catalog `Benchmark` column annotation: `300+250` (or annotated form
  if SPI detuned — see "Rule: record actual SPI clock" above)
- **Read the `SPI Frequency:` line** at this sysclk too. Both rows must match
  the convention; mismatched assumptions are how throughput comparisons go
  silently wrong.

### 6. Annotate

- Update `DOCs/cards/CARD-REFERENCE.md` with the 2-line designator
- Add per-card data sheet `DOCs/cards/<vendor>-<pnm>-<size>.md` with full data
- **Do NOT hand-type performance rows into `CARD-CATALOG.md`.** Run
  `./harvest_catalog.sh` over the session's logs and paste its output under the
  matching heading. Register and identity data is still entered by hand — it is a
  card property, it never stales, and it carries no version banner.
- Mark the `Benchmark` column with `300+250` (or other sysclk pair if used)

## Full-catalog sweep (release gate)

A release that touches the I/O path re-sweeps every working card, because every
published figure is a measurement of the driver that produced it. This is a
**gate for v1.8.0**: nothing ships until the catalog carries numbers taken on the
shipping driver.

The sweep is roughly one afternoon for the whole drawer, which is why the tables
are pristine — one banner naming the driver version, no per-row provenance and no
exception table. That trade only holds if the sweep actually gets run.

Before starting, confirm `./check_doc_version.sh` passes: it verifies the driver's
version constant, its printable string and the newest changelog heading all agree.
A sweep run under a stale constant mislabels every row it produces, and the
mislabelling is indistinguishable from correct data afterwards.

## Optional / situational steps

- **Counterfeit / dummy-CRC cards**: also capture `cardWarnings()` value and
  any `probeSpiCeiling` debug output. The card-catalog quirks table records
  the SCK ceiling (clean) and forced-corruption (fail) bounds.
- **Edge-vs-external comparison**: when SI margin is suspected, re-run steps 4
  and 5 in both sockets. Differences > a few % point at SI sensitivity.
- **Multi-card-position runs**: if running multiple cards in sequence, power-
  cycle the P2 Edge between cards (serial-download reset does not drop SD VCC).

## Why "320 and lower"

The driver's `hp` is an integer number of sysclks; ceiling-rounded division
means most sysclks land an SCK *below* the target 25 MHz. Only the sysclks
listed above (multiples of `2 × target`) hit exact 25 MHz. Choosing sysclks
from the "320 and lower" family that satisfy this keeps catalog throughput
numbers honest and comparable; running at sysclks that land at e.g. 22.857 MHz
SCK would slightly understate throughput for no good reason.

## Tool sysclk defaults (current)

| Tool | `_CLKFREQ` | Notes |
|------|---:|---|
| `SD_card_identify` | 300 MHz | One-shot register read; aligned with benchmark sysclks (exact 25 MHz SCK) |
| `SD_card_characterize` | 300 MHz | One-shot register dump; aligned with benchmark sysclks (exact 25 MHz SCK) |
| `SD_speed_characterize` | 300 MHz | Capability table instrument; was 270 MHz, which landed 22.5 MHz for a 25 MHz request |
| `SD_performance_benchmark` | 320 MHz (no symbol) | Catalog rows are built with `-D SD_TEST_CLK_300` and `-D SD_TEST_CLK_250` |
| Regression suites | 320 MHz | Standardized across all `SD_RT_*_tests.spin2`; every suite also takes one `-D SD_TEST_CLK_<MHz>` (200, 201, 250, 251, 300, 301, 340) |
