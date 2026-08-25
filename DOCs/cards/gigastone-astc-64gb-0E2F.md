# Card: Gigastone Camera Plus 64GB (unmarked twin — WRITE-FAILURE SPECIMEN)

**Label:** [`gigastone-camera-plus-64gb`](CARD-LABELS.md#gigastone-camera-plus-64gb) — printed text is mastered there, not here
**Disposition:** `retained`
**Unique ID:** `$12_ASTC_2.0_00000E2F_202306`
**Physical mark:** UNMARKED — kept in the special marked container
**Test Date:** 2026-08-24 (capability census)

> **This record was bootstrapped from the whole-drawer capability census** —
> `tools/bootstrap_card_records.py` against `SD_card_census_260824-221359.log`, driver `v1.8.0`.
> Every figure below is measured; nothing is inferred from a sibling card or a
> catalog row. **No throughput figures**, because the census is read-only and
> spends no rested write state — those belong to a later sweep.
>
> **Label binding: LIVE.** The bench confirmed this PSN with an `SD_card_identify`
> read before binding the printed text, so the label is matched to a card the
> driver actually read.

> # 🔴 OPEN FINDING — WRITES DO NOT LAND ON THIS CARD
>
> ⛔ **NO FORMAT PERMISSION, EVER.** Its on-disk state **is** the evidence and cannot be
> recreated. Presence is not a defence: this is a *permission* claim, not a capability one,
> so the card being in hand and initialising cleanly does not release it.
>
> ✅ **Writing IS permitted and needed.** The write failures *are* the measurement. Never read
> a withheld format permission as a ban on writing.
>
> **Everything in this record was taken read-only** (`initCardOnly()` only), so the evidence
> is untouched.
>
> **Three hypotheses died here (bench session 37):**
> - **CSD write protect** — `perm_wp=0 tmp_wp=0`. The bits are **clear**. The run sheet listed
>   this as a possible root cause "never checked". Now checked; it is not it.
> - **A high-speed problem** — it negotiates cleanly at 43_750 kHz, `crc_hs = 0/0`. **The card
>   that fails writes has no high-speed problem at all.**
> - **The `E_CARD_WEDGED` discriminator** — see below.
>
> ⚠ **ANOMALY, RECORDED NOT EXPLAINED.** Its first 512 B read took **19_821 µs** against
> **754 µs** moments later — ~26× its own subsequent read, and ~20× the ~1 ms every other card
> in the 35-card census needed for its first range. A first-access stall on the one specimen
> that fails writes is suggestive; it belongs on the record rather than in a summary.

## D1 — this card against ITSELF, wedged versus healthy

*** THE STRONGEST EVIDENCE THE DISCRIMINATOR QUESTION HAS. *** Every prior comparison was
cross-card or cross-session. This is one physical unit in its own two states:

| state | raw MISO after flush | `flush_extra` | `cmd0_resp` |
|---|---|---|---|
| **wedged** (session 19) | 1 | **0** | 0 |
| **healthy** (session 37) | 1 | **0** | 1 |

**Both discriminator fields are identical.** The only field that moves is `cmd0_response` —
which `initCard()` already uses to return `E_NO_CARD`, so it is not new capability. The
withdrawn `flush_extra` / `miso_held` discriminator has nowhere left to stand.

## Identity

| Field | Value |
|---|---|
| Silicon key | `$12_ASTC_2.0` |
| PSN | `$00000E2F` |
| Manufacture date | 2023/6 |
| Capacity (decoded from CSD) | 58 GB |

**MID is not brand.** `$12` is the manufacturer ID as read; a vendor name is an
interpretation of it. This drawer contains `$74` decoding to Transcend on a Gigastone
label, and a "PNY pair" that is `$27` Phison and `$01` Panasonic. **The record carries
both the label and the silicon key precisely because neither implies the other.**

## Capability — measured, not claimed

**High speed: **negotiates high speed** at 43750 kHz**

| Field | Value | Note |
|---|---|---|
| `hs_ok` / `hs_err` | 1 / 0 | |
| CSD `PERM_WRITE_PROTECT` | 0 | CSD[13:13] |
| CSD `TMP_WRITE_PROTECT` | 0 | CSD[12:12] |
| `cardWarnings()` | `$00` | |
| `cardCapabilities()` | `$00` | `$02` = CMD23 confirmed working |
| CRC retries/mismatch, 25 MHz | 0/0 | ranges A+B |
| CRC retries/mismatch, HS attempt | 0/0 | the attempt itself |
| `getLastInitProbe()` miso/resp/flush | 0 / 1 / 0 | |

> **`hs_ok=1` does NOT mean the card is proven at 43.75 MHz.** It means CMD6 succeeded
> and a 32 KB **read-only** verify passed. Proof under write load is a separate
> measurement and this record does not claim it.

## Read timing — three cold ranges, A→B is the control

A→B has nothing between the two reads, so it is this card's own run-to-run floor.
B→C carries the high-speed attempt. **A B→C shift only means something if it exceeds
A→B.** Single-sector reads are extremely noisy — judge each size against its own control.

| Size | A (µs) | B (µs) | C (µs) |
|---|---|---|---|
| 512 B | 19821 | 754 | 684 |
| 32768 B | 16220 | 16068 | 11500 |

## Raw Registers

```
CID: $12 $34 $56 $41 $53 $54 $43 $00 $20 $00 $00 $0E $2F $01 $76 $A1
CSD: $40 $0E $00 $32 $5B $59 $00 $01 $D1 $EB $7F $80 $0A $40 $00 $A1
SCR: $02 $C5 $84 $83 $00 $00 $00 $00
```

## Still owed

- **Throughput.** Read-only census only; no write-tier figures exist for this unit.

