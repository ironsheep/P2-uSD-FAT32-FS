# Card: PNY 16GB (Panasonic silicon)

**Verified:** 2026-12-03 against the catalog identity pass (driver v1.8.0 pre-release, source a94bec20, 2026-11-29), position 18: CID, CSD, SCR identical; classes as read from its SD status: Class 4, U0, V0 (none), no application class (A0).

**Label:** [`pny-microsd-hc-16gb`](CARD-LABELS.md#pny-microsd-hc-16gb) — printed text is mastered there, not here
**Disposition:** `retained`
**Unique ID:** `$01_SD16G_6.0_DADBEF2C_201808`
**Physical mark:** violet (2nd of the PNY pair, PSN `$DADB_EF2C`; it marks the unit within the pair and is not the daily violet card, the Gigastone Camera Plus 64 GB `$0000_0F14`)
**Test Date:** 2026-08-24 (capability census)

> **This record was bootstrapped from the 2026-08-24 whole-drawer capability
> census**, run on driver `v1.8.0`.
> Every figure below is measured; nothing is inferred from a sibling card or a
> catalog row. **No throughput figures**, because the census is read-only and
> spends no rested write state — those belong to a later sweep.
>
> **Label binding: REPORTED.** The tester named the printed text during the run; it was
> *not* confirmed by a live PSN read at binding time. **Weaker evidence than the
> live-bound records, and deliberately not blended with them.**

## Identity

| Field | Value |
|---|---|
| Silicon key | `$01_SD16G_6.0` |
| PSN | `$DADBEF2C` |
| Manufacture date | 2018/8 |
| Capacity (decoded from CSD) | 14 GB |

**MID is not brand.** `$01` is the manufacturer ID as read; a vendor name is an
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
| `cardCapabilities()` | `$00` | `$02` = CMD23 accepted at init |
| CRC retries/mismatch, 25 MHz | 0/0 | ranges A+B |
| CRC retries/mismatch, HS attempt | 0/0 | the attempt itself |
| `getLastInitProbe()` miso/resp/flush | 1 / 1 / 5644 | |

> **`hs_ok=1` does NOT mean the card is proven at 43.75 MHz.** It means CMD6 succeeded
> and a 32 KB **read-only** verify passed. Proof under write load is a separate
> measurement and this record does not claim it.

## Read timing — three cold ranges, A→B is the control

A→B has nothing between the two reads, so it is this card's own run-to-run floor.
B→C carries the high-speed attempt. **A B→C shift only means something if it exceeds
A→B.** Single-sector reads are extremely noisy — judge each size against its own control.

| Size | A (µs) | B (µs) | C (µs) |
|---|---|---|---|
| 512 B | 1157 | 783 | 626 |
| 32768 B | 14077 | 14083 | 9481 |

## Raw Registers

```
CID: $01 $50 $41 $53 $44 $31 $36 $47 $60 $DA $DB $EF $2C $01 $28 $CB
CSD: $40 $0E $00 $32 $5B $59 $00 $00 $73 $67 $7F $80 $0A $40 $00 $F1
SCR: $02 $05 $80 $80 $01 $00 $00 $00
```

**SCR decode** (SD 9.10 Tables 5-17 and 5-19): SD_SPEC=2, SD_SPEC3=1, SD_SPEC4=0, SD_SPECX=2, so **SD 6.xx** (the demo shell's label stops at SD_SPEC4=0 and would print "SD 3.x"); CMD_SUPPORT [36:32] = `$00` (none advertised). SCR byte 4 is `$01`, in the manufacturer-usage bits [31:0]. **ACMD13 (SD status), read at the catalog identity pass (position 18, source a94bec20, 2026-11-29): Class 4, UHS grade U0, Video Speed Class V0 (none), Application Performance Class 0 (none)** (SD-status bytes 8, 14, 15, 21 = `$02`, `$00`, `$00`, `$00`; `tools/logs/catalog/_identity/pos-18/census.log` REG-SDSTAT-LO). The label prints no speed class beyond "HC I". The August census did not read it.

## Still owed

- **Throughput.** Read-only census only; no write-tier figures exist for this unit.
- **A live label binding.** The printed text here was reported, not confirmed
  against a PSN read at binding time.

