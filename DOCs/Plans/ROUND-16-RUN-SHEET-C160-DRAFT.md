# (WITHDRAWN 2026-11-27) DRAFT — the visit-2 batch again (bench 2)

> **Withdrawn after crossing 159.** Bench 1 lost the Samsung EVO Select, the MAX Endurance, the Lexar Silver Plus
> and the red Lexar again. Under the one-card-per-family ruling (Stephen, 2026-11-27), re-seating their other members
> would repeat known results. Crossing 160 is the capture crossing in `ROUND-16-RUN-SHEET.md`. This draft is kept as a
> record and is never sent.

**Not a sheet yet.** This becomes the body of `ROUND-16-RUN-SHEET.md` only when crossing 159 (the narrow bench) has
returned and its four tests pass on their cards (Stephen, 2026-11-27: *"the first bench has succeeded before we go to
the second bench"*).
- **If crossing 159 needs no source change**, this visit runs from crossing 159's seal, `logs/seal/c0dc1aa`
  (manifest md5 `ace047e8882831690547933fec7a83c2`). That seal holds all eleven cards' formatter builds for that
  reason, and the lines below are already in its sealed form.
- **If crossing 159 brings a source change**, the change is made, crossing 159's tests are re-run on their cards,
  and this visit is sealed fresh.

Its preamble, *Expected observations*, *When a card does not answer*, *For every step* and the handoff protocol are
crossing 159's, unchanged, except that the cards and the time are this visit's.

# CROSSING 160 — CATALOG VISIT 2 AGAIN: VIOLET, THEN THE TEN CARDS, WITH STEPHEN AT THE BENCH

**What this visit is for.** Crossing 158 lost nine cards, and with them 10–12 catalog fields each, to four tests. With
those tests fixed and proven on one card per family (crossing 159), and the fault suites now run last, this visit
re-runs the same eleven seatings and is expected to complete every card's catalog fields.
- **Fully green:** no card is lost to a test.
- **A card that still fails one of the four tests:** the failure comes after every reading step, so its fields are
  kept. The failure is recorded against that card's family.

**About 3 to 3½ hours:** eleven seatings and ten swaps.

**Stephen's part:** ten swaps, each the card's one power cycle (plan §8).

#### Block 1 — violet `$0000_0F14`

| # | what it is for | command |
|---|---|---|
| 1 | violet's seating | `./catalog_pass.sh --manifest logs/seal/c0dc1aa/manifest.tsv --manifest-md5 ace047e8882831690547933fec7a83c2 00000F14` |

#### Then, one card a block: swap, seat, run

| # | card | command |
|---|---|---|
| 2 | Samsung EVO Select 32 GB `$5597_6740` | `./catalog_pass.sh --manifest logs/seal/c0dc1aa/manifest.tsv --manifest-md5 ace047e8882831690547933fec7a83c2 55976740` |
| 3 | Samsung EVO Select 128 GB `$4AC8_5F42` | `./catalog_pass.sh --manifest logs/seal/c0dc1aa/manifest.tsv --manifest-md5 ace047e8882831690547933fec7a83c2 4AC85F42` |
| 4 | Samsung EVO Select 128 GB `$C030_5565` | `./catalog_pass.sh --manifest logs/seal/c0dc1aa/manifest.tsv --manifest-md5 ace047e8882831690547933fec7a83c2 C0305565` |
| 5 | SanDisk Ultra 32 GB `$4369_4009` | `./catalog_pass.sh --manifest logs/seal/c0dc1aa/manifest.tsv --manifest-md5 ace047e8882831690547933fec7a83c2 43694009` |
| 6 | Lexar red 64 GB `$3189_9471` | `./catalog_pass.sh --manifest logs/seal/c0dc1aa/manifest.tsv --manifest-md5 ace047e8882831690547933fec7a83c2 31899471` |
| 7 | Lexar Silver Plus 128 GB `$300E_D10C` (stage 4) | `./catalog_pass.sh --manifest logs/seal/c0dc1aa/manifest.tsv --manifest-md5 ace047e8882831690547933fec7a83c2 300ED10C` |
| 8 | Lexar Silver Plus 128 GB `$300E_D3B0` (stage 4) | `./catalog_pass.sh --manifest logs/seal/c0dc1aa/manifest.tsv --manifest-md5 ace047e8882831690547933fec7a83c2 300ED3B0` |
| 9 | Lexar Blue 128 GB `$3449_0F1E` (stage 4) | `./catalog_pass.sh --manifest logs/seal/c0dc1aa/manifest.tsv --manifest-md5 ace047e8882831690547933fec7a83c2 34490F1E` |
| 10 | Amazon Basics 64 GB `$3584_1E2E` (stage 4) | `./catalog_pass.sh --manifest logs/seal/c0dc1aa/manifest.tsv --manifest-md5 ace047e8882831690547933fec7a83c2 35841E2E` |
| 11 | SanDisk MAX Endurance 32 GB `$5BFE_CCD8` (conditional) | `./catalog_pass.sh --manifest logs/seal/c0dc1aa/manifest.tsv --manifest-md5 ace047e8882831690547933fec7a83c2 --confirm-conditional 5BFECCD8` |

**Leave violet seated at the end.**

**Hand back** under `SESSION 232 — CROSSING 160 (CATALOG VISIT 2 AGAIN)` in `SOCKET-SHMOO-RUN-NOTES.md`, then flip.

## Cards

Board 2, in run order: violet, then the ten cards of the table, each seated at its swap, then violet again. Never
seat the unmarked Gigastone 64 GB card `$0000_0E2F` or the Kingston 2GB card.
