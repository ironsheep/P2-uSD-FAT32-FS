# Counterfeit, Dummy-CRC and Fake-Capacity Cards

How to recognise a card that is not what its label says, which cards in the [catalog](CARD-CATALOG.md) are known examples, and what the driver does about them. The short version: **the driver copes with a card that sends a dummy read CRC, but it does not score, flag or verify counterfeits for you.** Recognising one is a reading of the card's registers and a few measurements, described below.

---

## Why it matters

A counterfeit card is usually a cheap controller wearing someone else's name, or a small flash part whose registers claim a larger size. Three things go wrong with them, and they cluster -- a card that does one of them very often does the others:

| Symptom | What it means for a driver user |
|---|---|
| Registers that describe a card that cannot exist (a 2025 build date on an original-generation SDSC card, a manufacturer ID no one has been assigned, a product name like `asdfg`) | Identification is not trustworthy. Everything derived from the CSD -- capacity, maximum clock -- is a claim, not a fact |
| A **dummy data-block CRC** on reads | The card's read CRC cannot be used to detect corruption (see below) |
| A **lying CSD**: capacity or `TRAN_SPEED` larger than the silicon delivers | A full-capacity write may lose data; the card may corrupt reads at the clock it advertises |

---

## Recognising a counterfeit

No single indicator is conclusive; combinations are. The catalog applies this rubric by hand to the output of `SD_card_identify` (its `L1`-`L3` lines show the CID fields, the CSD-claimed maximum clock and `cardWarnings()`). **The driver itself computes no score.**

| # | Indicator | Weight |
|:---:|---|:---:|
| 1 | Product name (PNM) not printable alphanumerics, or gibberish such as `"asdfg"` | +3 |
| 2 | PNM all zeros (`"00000"`) or all spaces, *alone* -- several legitimate budget OEMs use it | +2 |
| 3 | **Major-brand MID with a placeholder PNM** -- the silicon says SanDisk/Samsung/etc., but the product name does not follow that brand's conventions | **+4** |
| 4 | MID not in the known-manufacturer list ([Known Manufacturer IDs](CARD-CATALOG.md#known-manufacturer-ids-heuristic)) | +2 |
| 5 | CID CRC-7 field is `$00` -- genuine silicon computes it | +2 |
| 6 | CSD v1.0 (SDSC) with a manufacturing year after 2012 -- real SDSC silicon ended around 2010 | +3 |
| 7 | CSD claims 25 MHz `TRAN_SPEED` but the card will not read cleanly that fast | +3 |
| 8 | `cardWarnings()` carries `CW_NO_DATA_CRC` (dummy data-block CRC) | +2 |
| 9 | SD spec 1.x + Class 4 + CSD v1.0 together | +1 |
| 10 | Capacity: CSD-claimed size is not the usable size (needs a full-capacity write and read-back) | +5 |

Thresholds used in the catalog: under 3 legitimate; 3-5 suspected; 6-8 likely; 9 or more confirmed.

Two cautions when reading a score:

- **Indicator 3 catches forged brand silicon; indicators 1, 4 and 5 catch unbranded fakes.** A card can be one kind without tripping the other's indicators.
- **A clean CID proves little.** A counterfeit that copies a real card's MID and product-name format scores zero from the CID alone. Only the measured indicators (7, 8, 10) can expose it.

**Fake capacity** is the one indicator the driver cannot help with. The driver reports the size the CSD claims and does not test that the flash behind the top of that range exists. The only conclusive test is to write distinguishable data across the whole claimed range and read it all back. The Cloudisk record notes that it has not had this test, and no other catalog entry reports one, so no card here is *confirmed* fake-capacity.

---

## Dummy data-block CRC

On a read, an SD card sends a start token, 512 data bytes and a 16-bit CRC computed over them. Some cards -- older SDSC controllers and counterfeits especially -- skip the computation and send a constant (`$0000` on the cards in the catalog; `$FFFF` is the other value seen). **The 512 data bytes are correct; only the trailing CRC field is a placeholder.**

### Recognising one

1. A tolerant read (no hard failure on a CRC mismatch) returns valid, structured data -- for example sector 0 ending in the `55 AA` boot signature.
2. The CRC read from the card does not match the CRC computed over those bytes, and is exactly `$0000` or `$FFFF`.
3. It is the same value on different sectors. A real CRC varies with the data; a placeholder does not. Genuine corruption looks the opposite way: a varying, real-looking CRC and wrong data.

### What the driver does

At every `mount()` or `initCardOnly()`, `probeDataCrc` reads sector 0 byte-by-byte, without the streamer, and compares the card's CRC with the one it calculates:

| Result | Driver response |
|---|---|
| CRCs match | Read-CRC validation stays on |
| CRCs differ and the card's value is `$0000` or `$FFFF` | Sets `CW_NO_DATA_CRC`; read-CRC validation is skipped **for this card only** |
| CRCs differ and the card's value is anything else | Treated as a genuine fault: validation stays on and sector 0 is not trusted, so mount re-reads it through the normal retry path |

The decision is per card, not per read. A rule of "accept a zero CRC on any read" would let a corrupted block whose CRC bytes happened to be zero pass on a card that does compute real CRCs.

Because such a card has lost its corruption detector, the driver also runs `probeSpiCeiling` on it:

1. Reads sector 0 byte-by-byte at 1 MHz to capture ground truth.
2. If the normal clock landed exactly on the 25 MHz target, with no rounding margin, it steps one half-period slower first.
3. Walks to slower clocks (larger SCK half-period, up to 32 system clocks) until a streamer read matches the ground truth on **every one of `PROBE_SCK_SAMPLES` (8)** consecutive reads; the first mismatch rejects that clock.
4. If no clock is clean (or the reference read in step 1 gets no start token), the driver sets SCK to the 400 kHz identification rate, the one rate this card was identified at, and sets `CW_SPI_UNVALIDATED` ($20) in `cardWarnings()`. It also drops its cached copy of sector 0, so mount reads the card again. On such a card `attemptHighSpeed()` declines and `setSPISpeed()` is held to 400 kHz.

Checked consequences of `CW_NO_DATA_CRC`:

- **A CRC-mismatch count of zero is zero by construction, not by health.** `cardWarnings()` documents this.
- **The driver does not switch the card's own CRC checking (CMD59) on for it.** Whether such a card checks the CRC it *receives* on writes is unmeasured. The driver still computes and sends a real CRC on every write; the card is simply not asked to enforce it. On a card with CMD59 off, a read-back is the only write-integrity detector.
- **CRC validation and CRC error-injection regression suites assume a real-CRC card.** On a dummy-CRC card those checks are inapplicable, not failures.
- **A misaligned read raises no CRC error on these cards.** A streamer sample point that is a bit early delivers a bit-shifted sector with no mismatch to report, so timing margin has to be proactive (see [SD-CARD-DRIVER-THEORY.md](../SD-CARD-DRIVER-THEORY.md), *Receive Alignment and Socket Timing*).

---

## Known examples in this catalog

| Card | Verdict | Basis |
|---|---|---|
| ["Cloudisk" 2 GB](cloudisk-asdfg-2gb.md) | **Confirmed counterfeit** | MID `$05` unassigned, PNM `asdfg`, CRC-7 `$00`, SDSC built 2025/11, CSD claims 25 MHz but reads were clean at 22.9 MHz and corrupt at 24.3 MHz, `CW_NO_DATA_CRC`. Classifier 12-16 |
| ["Lerdisk" 1 GB](lerdisk-asdfg-1gb.md) | **Confirmed counterfeit** | Silicon twin of the Cloudisk: same MID/PNM/PRV, sequential serial and build date, `CW_NO_DATA_CRC`. Classifier 15 |
| [Unlabeled 8 GB "Chinese Made" #2](samsung-00000-8gb.md) | **Likely counterfeit** (6) | Samsung MID `$1B` with placeholder PNM `"00000"`; real Samsung cards use product codes such as `GD4QT` and `JD1Y7` |
| ["Chinese Made" #1 8 GB](sandisk-su08g-8gb.md) | **Suspect, unconfirmed** | CID looks like a genuine SanDisk part; the suspicion is physical. Needs the measured indicators (7, 8) to confirm or clear it |
| SanDisk SU01G 1 GB | **Suspected dummy CRC** | A genuine old industrial SDSC (build 2007, so indicator 6 correctly does not fire) that fails streamer reads the same way the dummy-CRC cards did; not yet re-tested for `CW_NO_DATA_CRC` |

The two `asdfg` cards also wedged on every driver start after the first on the P2 Edge socket, until power was removed. That was boot-time traffic on pins the socket shares with the boot flash, not a property of the counterfeit silicon, and is fixed by a CMD12 before CMD0 at card initialization; the full account is [SD-CARD-WEDGE-CASE-STUDY.md](../Research/SD-CARD-WEDGE-CASE-STUDY.md). Both cards now run in either socket.

---

## What to do with a suspect card

1. Run `SD_card_identify` and score the CID/CSD fields above.
2. Check `cardWarnings()` for `CW_NO_DATA_CRC` ($04).
3. If the card is to hold data you care about, **verify what you write** -- read it back -- since the card's own read CRC cannot referee corruption.
4. For a full-capacity claim you are relying on, do the full-range write-and-read-back; nothing else establishes it.
5. Add a verified card to the catalog following [CATALOG-PROCEDURE.md](CATALOG-PROCEDURE.md).
