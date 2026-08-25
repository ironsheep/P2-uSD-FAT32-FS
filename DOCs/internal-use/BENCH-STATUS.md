# Bench Status — every physical unit, what is planned, what is done

**This is the bench's page, not the driver's.** It exists to answer three questions at a
glance: *what is in the drawer, what did we last do to it, and what is queued next.*

**Green means nothing is planned.** That inversion is the point — attention is the
exception, not the default. A page where everything demands a look is a page nobody reads.

---

## What this page is, and what it deliberately is not

**It carries INTENT. It does not carry MEASUREMENTS.**

Measured state lives in [CARD-STATE.md](../cards/CARD-STATE.md), which is *generated* from a census
transcript and must not be hand-edited. This page links to it and never copies from it.

*** THAT SEPARATION IS NOT TIDINESS. *** The catalog already carries the scar: a table
titled *"10,000 random single-sector reads"* silently contains raw-1× figures for five
cards, because numbers were copied between documents until nobody could say which
instrument produced which row. **A number that exists in two places will eventually
disagree with itself.** So: measurements in one generated file, plans in this one.

**It includes units that have NO measurement, and that is its main job.** `CARD-STATE.md`
lists what the census saw. Anything the census could not or should not reach is invisible
there — and those are precisely the units that go quiet. On 2026-08-24 the record debt read
"zero" while **two fault cards sat in the drawer unmeasured**, one of them a do-not-seat
hazard. This page is where that can no longer happen.

**Nothing here reaches a driver user.** No `DOCs/cards/` content ships — the release copies
only the tutorial, theory, performance, utilities and the two Research case studies. The
document that *does* carry card guidance to users is **`DOCs/SD-CARD-PERFORMANCE.md`**, so
that is the file which must never carry a dead unit or a bench-only caveat.

---

## How units are told apart physically

**Serials do not identify a card in your hand.** `$0000_0E2F` is a transcript key, not
something anyone can see on a card. Always name a unit the way it can be picked up:
**brand + printed label + marking**.

That matters more than it sounds, because look-alikes are common here. The Gigastone
"Camera Plus" 64GB family is **five visually identical units**, and only one carries the
violet mark — so *"the unmarked Camera Plus 64GB"* describes four cards, not one.

**Stephen's physical protocol closes that gap, and it is part of the method:**

| Convention | Meaning |
|---|---|
| **Violet permanent marker** | Catalogued, do not deploy. *(Marker, not highlighter — the green highlighter rubbed off in handling on 2026-08-20, and a do-not-deploy signal a thumb can remove is not a signal.)* |
| **Special marked container** | Holds the **unmarked Gigastone Camera Plus 64GB write-failure specimen**, so it is retrievable despite being unmarked. |
| **Kept separate** | The three non-catalog Camera Plus 64GB units are stored away from the working set, so they cannot be picked up by mistake. |

*** SO A NAMED CARD IS FINDABLE. *** Do not schedule an identify-and-mark discovery pass to
locate a look-alike — the storage already resolves it. **Just name the card properly.**

## States

| State | Meaning |
|---|---|
| 🟢 **green** | Nothing planned. Measured, current, no open question. **The default.** |
| 🔵 **planned** | Work is queued for this unit. The row says what and why. |
| 🟡 **blocked** | Work is wanted but something prevents it. The row says what. |
| 🔴 **open finding** | This unit is evidence in an unresolved investigation. Handle accordingly. |
| ⚫ **dead** | Does not function. **Safe to seat**; simply produces nothing. |
| ⛔ **DO NOT SEAT** | **A hazard.** Must not be powered. **Not the same as dead** — see below. |

> *** ⛔ AND ⚫ ARE DIFFERENT AND THE DIFFERENCE IS PHYSICAL. *** A dead card is safe to put
> in a socket; it just fails to initialize, and a `CENSUS-NOINIT` row from it is a legitimate
> result. A **do-not-seat** card must never be powered at all. Collapsing the two would
> eventually get one seated "just to confirm", which is the exact reasoning this state exists
> to refuse.

---

## ⛔ Do not seat — hazard

| Unit | Why | Record |
|---|---|---|
| **Kingston 2GB** | **Heats up when plugged in** (Stephen, 2026-08-24). Drawing current it should not — failed die or internal short. **Never seat it, for any reason, including to confirm it is still dead.** | [kingston-2gb-donotseat.md](kingston-2gb-donotseat.md) |

**Its identity has never been read and never will be.** Any capability figure appearing for
this unit in future is an error, because obtaining one requires a forbidden act. The label
text is still recoverable — that needs a look, not a power-up.

---

## ⚫ Dead — safe to seat, produces nothing

| Unit | State | Record |
|---|---|---|
| **Samsung EVO 64GB** | Died **in service** between 2026-08-23 and 2026-08-24. All-zero identity, stage-1 failure on the SCR read; four attempts, two sockets, cleaned contacts, power cycle — byte-identical *and* microsecond-identical each time. | [samsung-evo-64gb-faulty.md](samsung-evo-64gb-faulty.md) |

**Write-path concern checked and cleared, not shrugged off.** The bench flagged that this
project has a recorded history of write-path damage and that a card dying between sessions is
the shape that history would predict. The session record says otherwise: five cards were
seated on 2026-08-23 — `$0000_0E2F`, `$0001_B9D5`, `$300E_D10C`, `$300E_D3B0`, `$3584_1E2E`
— **no Samsung card of any capacity**, and no Samsung EVO 64GB has ever appeared in any of our
logs. Our driver did not touch it that day. *Caveat stated honestly: this rests on our logs,
so use outside this bench is outside our view.*

---

## 🔴 Open findings — units that are evidence

| Unit | Finding | Constraint | Planned next |
|---|---|---|---|
| **Gigastone Camera Plus 64GB `$0000_0E2F`** (unmarked twin) | Writes do not land. The only reproducer for the busy/wedge investigation, and its on-disk state **is** the evidence. | ⛔ **NO FORMAT PERMISSION — ever.** ✅ **Writing is permitted and needed**: the failures *are* the measurement. Presence is not a defence — this is a permission claim, not a capability one. | **Census it, read-only.** It was never seated for the 2026-08-24 sweep, so the one faulty `getLastInitProbe()` reading we have is *cross-session*. We now hold a 35-card healthy baseline; a faulty datum on the same axis is what D1 has never had. `initCardOnly()` needs no volume and writes nothing, so the evidence is untouched. **~1 minute.** |
| **Lexar Silver Plus ×2** (`$300E_D3B0`, `$300E_D10C`) | **stage 4** — the card switches to high speed and *our* 50 MHz verify read fails. Shares the `crc_hs 2/3` fingerprint with two other vendors' cards. | Read-only work is free; the rested write cell is spent on each. | Nothing scheduled. The fix is driver-side and belongs to the rung-ladder question, not to these units. |

---

## 🔵 Planned

| Unit(s) | Work | Why now |
|---|---|---|
| **Lexar Red ×6 (new, unopened)** | Census read-only, then a rested write arm. | Takes the Red from **n=3 to n=9**, turning "negotiates and is our fastest card" from a three-unit observation into a product claim. **Six *fresh* units also give a wear axis** against the used ones, and a clean control against the stage-4 group: 6/6 fresh Reds negotiating against 0/2 Silver Plus is a hard contrast to argue with. ⚠ **Their rested write state is a one-shot each — do not spend it casually.** |
| **All 4 stage-4 units** | Nothing on the cards. | The failure is ours. Work belongs in the driver. |

---

## 🟢 Green — nothing planned

**Everything else.** 33 of the 35 censused units have current measured state, a card record,
a label entry, and no open question. See [CARD-STATE.md](../cards/CARD-STATE.md) for what each one did.

**Not "finished" — just not owed anything today.** The whole drawer still has **no throughput
measurement on the shipping driver**: the census is read-only by design, so it spends no
rested write state and makes no claim about behaviour under write load. That sweep is a
separate pass and it is what the release gate actually asks for.

---

## Standing exclusions — settled, not pending

**These are terminal decisions. They are not gate items and must not be re-raised at a tag.**

| Unit | Disposition |
|---|---|
| **Maxell NCard 4GB** | Standing deferral. *(Brand corrected 2026-08-24: **Maxell**, not Maxwell — the campaign carried the wrong name throughout, including in the changelog.)* Also reports **no recognised filesystem** — `[???]`, 3 GB against a 4 GB label — so it is raw-only in its current state. Negotiates high speed. |
| **Samsung 8GB `$D9FB_539C`** | Standing deferral. Present in the drawer and negotiates high speed; that is a capability datum, **not** grounds to reopen the deferred investigation. |
| **SanDisk SU01G 1GB `$006C_D5B2`** | **Not ours** — a customer's card, in Italy. No write, no format. Historical data only; it cannot be re-measured. |

---

## How to keep this page honest

1. **Never copy a measurement onto it.** Link to `CARD-STATE.md`.
2. **Add a unit the moment it enters the drawer**, before it has been measured — an unmeasured
   unit that is not listed here is one that goes quiet.
3. **Green is the goal.** When work completes, the row goes back to green rather than
   accumulating history. History belongs in the card record and the run notes.
4. **A hazard is never downgraded on inference.** ⛔ leaves only on Stephen's explicit say-so.

*Created 2026-08-25. Bench and catalog health; not a user-facing document.*
