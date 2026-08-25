# Internal use — versioned, deliberately unlinked

**Nothing in this folder is referenced from the top-level `README.md`, and nothing here
should be.** That is the whole definition of the folder: it is tracked in git so it has
history and survives a machine, and it is unreachable by following links from the project's
front door.

## Why it exists

`DOCs/cards/` is **public**. The top-level README links `CARD-CATALOG.md` as *"All tested
cards with register data and throughput"*, so a reader arriving at the repo is meant to land
there and decide **which cards to buy and use with this driver**. That is its job.

Bench material fails that job in both directions:

- **It is useless to a buyer.** A unit of ours that died, or one that must never be powered,
  tells nobody which card to purchase.
- **It is worse than useless — it misleads.** A record saying a Samsung EVO 64GB died, or
  that a Kingston 2GB overheats, reads as a verdict on the *product* when it is an
  observation about **one physical unit we happen to own**, n=1. Publishing that next to
  genuine comparative data invites exactly the wrong inference.

So: cards a reader could act on stay public. Units that only the bench needs to track live
here.

## What belongs here

- **Bench and catalog health tracking** — `BENCH-STATUS.md`, the green/planned/blocked view
  of every physical unit and what is queued for it.
- **Records for units excluded from the catalog** — dead units, and hazards that must never
  be seated.
- Anything else that is about **our drawer** rather than about **cards**.

## What does NOT belong here

- Measurements. Those are generated into [`../cards/CARD-STATE.md`](../cards/CARD-STATE.md)
  from a census transcript. **Never copy a number into this folder** — the catalog already
  carries the scar of copied numbers, a table whose rows came from two different instruments
  with nothing saying so. A number in two places eventually disagrees with itself.
- Anything a driver user would benefit from. If it helps someone choose or use a card, it
  belongs in `DOCs/cards/` or `DOCs/SD-CARD-PERFORMANCE.md`.

## Rules that keep the boundary real

1. **Do not link into this folder from `README.md`, `DOCs/cards/`, or any shipped document.**
   Links out of here into the public tree are fine and expected.
2. **Records here are still real records.** `tools/build_card_state.sh` reads this folder as
   well as `DOCs/cards/`, so a unit whose record lives here is still named in the generated
   state page rather than reported as owing a record.
3. **They are NOT in the public label master.** `CARD-LABELS.md` is catalog infrastructure;
   an entry there must be referenced by a public card record or it is orphaned. Records here
   carry their label text inline instead.
4. **Nothing here ships.** The release workflow copies the tutorial, theory, performance,
   utilities and the two Research case studies — this folder is not among them, and must not
   be added.
