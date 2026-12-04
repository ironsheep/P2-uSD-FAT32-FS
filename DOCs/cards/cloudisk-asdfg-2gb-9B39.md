# Card: Cloudisk 2GB (counterfeit, 2nd unit)

**Verified:** 2026-12-03 against the catalog identity pass (driver v1.8.0 pre-release, source a94bec20, 2026-11-29), position 27: CID, CSD, SCR identical; classes as read from its SD status: Class 4, U0, V0 (none), no application class (A0).

**Label:** [`cloudisk-microsd-2gb-class4`](CARD-LABELS.md#cloudisk-microsd-2gb-class4) — printed text is mastered there, not here
**Disposition:** `retained`
**Unique ID:** `$05_asdfg_2.2_00019B39_202511`
**Physical mark:** unmarked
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
| Silicon key | `$05_asdfg_2.2` |
| PSN | `$00019B39` |
| Manufacture date | 2025/11 |
| Capacity (decoded from CSD) | 2 GB |

**MID is not brand.** `$05` is the manufacturer ID as read; a vendor name is an
interpretation of it. This drawer contains `$74` decoding to Transcend on a Gigastone
label, and a "PNY pair" that is `$27` Phison and `$01` Panasonic. **The record carries
both the label and the silicon key precisely because neither implies the other.**

## Capability — measured, not claimed

**High speed: switches and verifies at 40 MHz under the v1.8.0 driver.** The August census reading below (`hs_ok`
0/0) came from a driver that did not ask an SD_SPEC 1 card. The v1.8.0 driver asks any card of version 1.10 or
later. This card offers High-Speed in its CMD6 check (`$8003`), switches, and passes the verify at 320 MHz
(`tools/logs/catalog/_identity/pos-27/census.log`, `hs_ok=1 hs_err=0 hs_hz=40000000`). Its read band and its
anomalies are in `DOCs/Analysis/HIGH-SPEED-TIMING-CHARACTERIZATION.md` §3.4.

| Field | Value | Note |
|---|---|---|
| `hs_ok` / `hs_err` | 0 / 0 | August census; superseded by the identity pass (above) |
| CSD `PERM_WRITE_PROTECT` | 0 | CSD[13:13] |
| CSD `TMP_WRITE_PROTECT` | 0 | CSD[12:12] |
| `cardWarnings()` | `$04` | |
| `cardCapabilities()` | `$00` | `$02` = CMD23 accepted at init |
| CRC retries/mismatch, 25 MHz | 0/0 | ranges A+B |
| CRC retries/mismatch, HS attempt | 0/0 | the attempt itself |
| `getLastInitProbe()` miso/resp/flush | 0 / 1 / 2929 | |

> **`hs_ok=1` does NOT mean the card is proven at 43.75 MHz.** It means CMD6 succeeded
> and a 32 KB **read-only** verify passed. Proof under write load is a separate
> measurement and this record does not claim it.

## Read timing — three cold ranges, A→B is the control

A→B has nothing between the two reads, so it is this card's own run-to-run floor.
B→C carries the high-speed attempt. **A B→C shift only means something if it exceeds
A→B.** Single-sector reads are extremely noisy — judge each size against its own control.

| Size | A (µs) | B (µs) | C (µs) |
|---|---|---|---|
| 512 B | 736 | 877 | 884 |
| 32768 B | 13954 | 14101 | 14101 |

## Raw Registers

```
CID: $05 $00 $0C $61 $73 $64 $66 $67 $22 $00 $01 $9B $39 $01 $9B $00
CSD: $00 $0E $00 $32 $5B $5A $83 $BF $DD $FF $FF $9F $0A $80 $40 $00
SCR: $01 $85 $00 $00 $00 $00 $00 $00
```

**SCR decode** (SD 9.10 Tables 5-17 and 5-19): SD_SPEC=1, SD_SPEC3=0, SD_SPEC4=0, SD_SPECX=0, so **SD 1.10**; CMD_SUPPORT [36:32] = `$00` (none advertised). **ACMD13 (SD status), read at the catalog identity pass (position 27, source a94bec20, 2026-11-29): Class 4, UHS grade U0, Video Speed Class V0 (none), Application Performance Class 0 (none)** (SD-status bytes 8, 14, 15, 21 = `$02`, `$00`, `$00`, `$00`; `tools/logs/catalog/_identity/pos-27/census.log` REG-SDSTAT-LO). The first Cloudisk unit `$0000_1680` also has one, recorded in `cloudisk-asdfg-2gb.md`; both agree with the label's Class 4.

## Still owed

- **Throughput.** Read-only census only; no write-tier figures exist for this unit.
- **A live label binding.** The printed text here was reported, not confirmed
  against a PSN read at binding time.

