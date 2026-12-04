# Card: Lexar Silver Plus 128GB

**Verified:** 2026-12-03 against the catalog identity pass, position 01 (current census log is the rerun on driver source fd5c66c5, 2026-12-01 UTC; the a94bec20 run of 2026-11-29 gave identical registers): CID, CSD, SCR identical; classes as read from its SD status: Class 10, U3, V30, A2.

**Label:** [`lexar-silver-plus-128gb`](CARD-LABELS.md#lexar-silver-plus-128gb) — printed text is mastered there, not here
**Disposition:** `retained`
**Unique ID:** `$AD_LX128_2.2_300ED3B0_202602`
**Physical mark:** unmarked (1st of pair)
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
| Silicon key | `$AD_LX128_2.2` |
| PSN | `$300ED3B0` |
| Manufacture date | 2026/2 |
| Capacity (decoded from CSD) | 118 GB |

**MID is not brand.** `$AD` is the manufacturer ID as read; a vendor name is an
interpretation of it. This drawer contains `$74` decoding to Transcend on a Gigastone
label, and a "PNY pair" that is `$27` Phison and `$01` Panasonic. **The record carries
both the label and the silicon key precisely because neither implies the other.**

## Capability — measured, not claimed

**High speed: **stage 4** — the card switched to high speed and *our* 50 MHz verify read failed. **This is a driver-side failure, not a card fault.****

| Field | Value | Note |
|---|---|---|
| `hs_ok` / `hs_err` | 0 / -7 | |
| CSD `PERM_WRITE_PROTECT` | 0 | CSD[13:13] |
| CSD `TMP_WRITE_PROTECT` | 0 | CSD[12:12] |
| `cardWarnings()` | `$00` | |
| `cardCapabilities()` | `$00` | `$02` = CMD23 accepted at init |
| CRC retries/mismatch, 25 MHz | 0/0 | ranges A+B |
| CRC retries/mismatch, HS attempt | 2/3 | the attempt itself |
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
| 512 B | 961 | 485 | 642 |
| 32768 B | 13923 | 13812 | 13811 |

## Raw Registers

```
CID: $AD $4C $53 $4C $58 $31 $32 $38 $22 $30 $0E $D3 $B0 $A1 $A2 $AD
CSD: $40 $0E $00 $32 $DB $79 $00 $03 $AE $07 $7F $80 $0A $40 $00 $27
SCR: $02 $45 $84 $87 $00 $00 $00 $00
```

**SCR decode** (SD 9.10 Tables 5-17 and 5-19): SD_SPEC=2, SD_SPEC3=1, SD_SPEC4=1, SD_SPECX=2, so **SD 6.xx**; CMD_SUPPORT [36:32] = `$07` (CMD20, CMD23 and CMD48/49 advertised). **ACMD13 (SD status), read at the catalog identity pass (position 01, 2026-12-01 rerun): Class 10, UHS grade U3, Video Speed Class V30, Application Performance Class A2** (SD-status bytes 8, 14, 15, 21 = `$04`, `$3A`, `$1E`, `$02`; `tools/logs/catalog/_identity/pos-01/census.log` REG-SDSTAT-LO). The August census did not read it.

**Later high-speed result:** the `hs_ok` / `hs_err` row above (0 / -7, stage 4) is the 2026-08-24 census on the August v1.8.0 driver. The identity-pass rerun of this unit on driver source fd5c66c5 (2026-12-01 UTC, "High-Speed reads choose their read delay per card group") gave `hs_ok=1`, `hs_err=0`, 40 MHz, verify passed at read delay 8. The earlier identity-pass runs of this position (driver source a94bec20, 2026-11-29, and 7a5f4d5b, 2026-11-30) gave `hs_ok=0`, `hs_err=-4` and are superseded (`_identity/_superseded/pos-01-*`).

## Still owed

- **Throughput.** Read-only census only; no write-tier figures exist for this unit.
- **A live label binding.** The printed text here was reported, not confirmed
  against a PSN read at binding time.

