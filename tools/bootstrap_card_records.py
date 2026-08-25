#!/usr/bin/env python3
"""
bootstrap_card_records.py -- write the card records the census made writable.

WHY THIS EXISTS, ONCE

Ten cards had full measured state and no record, and had been on the bench repeatedly
without gaining one. The blocker was never effort: every "Raw Registers" block in
DOCs/cards/ was hand-transcribed, because no instrument dumped the bytes. The census now
emits REG-CID / REG-CSD / REG-SCR in the same seating as everything else, so a record can
be written without re-seating the card.

This is a BOOTSTRAP, not a maintained generator. It writes each record once, from the
census transcript plus the label text captured by the bench. After that the records are
ordinary tracked documents that people edit -- which is why it refuses to overwrite.

The ONE hand-entered input is the printed label, because no driver can read it. Each
binding carries the bench's evidence grade: a live SD_card_identify PSN confirmation, or
Stephen's report during the run. Those are kept distinguishable rather than blended.

Usage: python3 tools/bootstrap_card_records.py <census-log>
"""

import os
import re
import sys

# --- the one hand-entered input -------------------------------------------------------
# From bench session 36b's label pass. `live` means the bench confirmed the PSN with an
# SD_card_identify read before binding the label; `reported` means Stephen named it during
# the run. Recorded per card so the two grades never blend.
LABELS = {
    "300ED3B0": dict(name="Lexar Silver Plus 128GB", key="lexar-silver-plus-128gb",
                     printed="Lexar Silver Plus 128GB", mark="unmarked (1st of pair)",
                     grade="reported", disposition="retained"),
    "300ED10C": dict(name="Lexar Silver Plus 128GB", key="lexar-silver-plus-128gb",
                     printed="Lexar Silver Plus 128GB", mark="violet (2nd of pair)",
                     grade="reported", disposition="retained"),
    "000001C7": dict(name="Gigastone Camera Plus 32GB", key="gigastone-microsd-hc-a1-u1-32gb",
                     printed="Gigastone Camera Plus 32GB microSD HC U1 C10 I A1",
                     mark="unmarked (1st of pair)", grade="live", disposition="retained"),
    "4AC85F42": dict(name="Samsung EVO Select 128GB", key="samsung-evo-select-128gb",
                     printed="Samsung 128GB EVO Select microSD XC I U3",
                     mark="unmarked (1st of pair)", grade="live", disposition="retained"),
    "DADBEF2C": dict(name="PNY 16GB (Panasonic silicon)", key="pny-microsd-hc-16gb",
                     printed="PNY 16GB", mark="violet (2nd of pair)",
                     grade="reported", disposition="retained"),
    "55976740": dict(name="Samsung EVO Select 32GB", key="samsung-evo-select-32gb",
                     printed="Samsung 32GB EVO Select microSD HC I U3", mark="—",
                     grade="live", disposition="retained"),
    "0000058F": dict(name="Maxell NCard 4GB", key="maxell-ncard-4gb",
                     printed="Maxell microSD HC 4GB C2", mark="—",
                     grade="live", disposition="retained"),
    "00019B39": dict(name="Cloudisk 2GB (counterfeit, 2nd unit)", key="cloudisk-microsd-2gb-class4",
                     printed='microSD 2GB Class 4 — "Cloudisk"', mark="unmarked",
                     grade="reported", disposition="retained"),
    "00000000": dict(name="Samsung EVO 64GB (FAULTY)", key="samsung-evo-64gb",
                     printed="Samsung EVO 64GB", mark="—",
                     grade="reported", disposition="faulty"),
    "00000E2F": dict(name="Gigastone Camera Plus 64GB (unmarked twin — WRITE-FAILURE SPECIMEN)",
                     key="gigastone-camera-plus-64gb",
                     printed='Gigastone "Camera Plus" microSD XC I, A1 V30 U3 64GB',
                     mark="UNMARKED — kept in the special marked container",
                     grade="live", disposition="retained"),
    "43694009": dict(name="SanDisk Ultra 32GB", key="sandisk-ultra-32gb",
                     printed="SanDisk Ultra 32GB microSD HC I C10", mark="—",
                     grade="live", disposition="retained"),
}

FILENAME = {
    "300ED3B0": "lexar-lx128-128gb.md",
    "300ED10C": "lexar-lx128-128gb-D10C.md",
    "000001C7": "gigastone-00000-32gb-01C7.md",
    "4AC85F42": "samsung-gd4qt-128gb-5F42.md",
    "DADBEF2C": "pny-sd16g-16gb-EF2C.md",
    "55976740": "samsung-gb1qt-32gb.md",
    "0000058F": "maxell-ncard-4gb.md",
    "00019B39": "cloudisk-asdfg-2gb-9B39.md",
    "00000000": "samsung-evo-64gb-faulty.md",
    "43694009": "sandisk-sl32g-32gb.md",
    "00000E2F": "gigastone-astc-64gb-0E2F.md",
}


def fld(line, key):
    m = re.search(re.escape(key) + r"=(\S+)", line)
    return m.group(1) if m else ""


def parse(log_path):
    cards, cur, cid, csd, scr, stage = {}, None, "", "", "", 0
    for line in open(log_path, encoding="utf-8", errors="replace"):
        s = line.rstrip("\n")
        if "REG-CID:" in s:
            cid = s.split("REG-CID:", 1)[1].strip(); continue
        if "REG-CSD:" in s:
            csd = s.split("REG-CSD:", 1)[1].strip(); continue
        if "REG-SCR:" in s:
            scr = s.split("REG-SCR:", 1)[1].strip(); continue
        if "Verify read FAILED" in s or "VERIFICATION FAILED" in s:
            stage = 4; continue
        if "Could not determine high-speed support" in s or "Card does not support high-speed" in s:
            stage = 1; continue
        if "Baseline read FAILED" in s:
            stage = 2; continue
        if "Failed to switch to high-speed" in s:
            stage = 3; continue
        if "CATALOG-CARD:" in s:
            psn = fld(s, "psn").lstrip("$").upper()
            cur = psn
            cards[psn] = dict(psn=psn, mid=fld(s, "mid"), pnm=fld(s, "pnm"),
                              prv=fld(s, "prv"), mdt=fld(s, "mdt"),
                              spi=fld(s, "spi_hz"), sysclk=fld(s, "sysclk"),
                              drv=fld(s, "drv"), cid=cid, csd=csd, scr=scr, us={})
            continue
        if not cur:
            continue
        if "op=capability" in s:
            c = cards[cur]
            c.update(hs_ok=fld(s, "hs_ok"), hs_err=fld(s, "hs_err"),
                     hs_hz=fld(s, "hs_hz"), perm_wp=fld(s, "perm_wp"),
                     tmp_wp=fld(s, "tmp_wp"), warn=fld(s, "warnings"),
                     caps=fld(s, "caps"), stage=stage)
            stage = 0
        elif "op=probe" in s:
            c = cards[cur]
            c.update(miso=fld(s, "miso_held"), resp=fld(s, "cmd0_resp"),
                     flush=fld(s, "flush_extra"), crc_std=fld(s, "crc_std"),
                     crc_hs=fld(s, "crc_hs"), crc_post=fld(s, "crc_post"))
        elif "op=raw_read" in s:
            cards[cur]["us"][(fld(s, "range"), fld(s, "bytes"))] = fld(s, "us")
    return cards


def capacity_mb(csd_hex):
    """Decode capacity from the CSD we captured, rather than leaving it blank or guessing.

    CSD v2 (SDHC/SDXC): C_SIZE is bits [69:48], capacity = (C_SIZE+1) * 512 KB.
    CSD v1 (SDSC): C_SIZE [73:62], C_SIZE_MULT [49:47], READ_BL_LEN [83:80].
    Returns None when the CSD is absent or unreadable -- never a guess.
    """
    try:
        b = [int(x.lstrip("$"), 16) for x in csd_hex.split()]
        if len(b) != 16 or all(v == 0 for v in b):
            return None
        val = 0
        for x in b:
            val = (val << 8) | x

        def bits(hi, lo):
            return (val >> lo) & ((1 << (hi - lo + 1)) - 1)

        if bits(127, 126) >= 1:                       # v2 / v3
            return (bits(69, 48) + 1) // 2            # (C_SIZE+1)*512KB -> MB
        rbl, csize, mult = bits(83, 80), bits(73, 62), bits(49, 47)
        return ((csize + 1) * (1 << (mult + 2)) * (1 << rbl)) // (1024 * 1024)
    except Exception:
        return None


def verdict(c):
    if c.get("hs_ok") == "1":
        return "**negotiates high speed** at %s kHz" % (int(c["hs_hz"]) // 1000)
    if c.get("hs_err") == "0":
        return "**declines CMD6 cleanly** (`ERROR() == 0`) — a real capability difference, not a fault"
    st = c.get("stage", 0)
    if st == 4:
        return ("**stage 4** — the card switched to high speed and *our* 50 MHz verify read "
                "failed. **This is a driver-side failure, not a card fault.**")
    return "**stage %s** — the negotiation did not get that far" % st


def render(c, lab, log_name):
    psn = c["psn"]
    cap = capacity_mb(c["csd"])
    cap_s = ("%d GB" % round(cap / 1024) if cap and cap >= 1024
             else ("%d MB" % cap if cap else "*(CSD unreadable)*"))
    mid = c["mid"].lstrip("$")
    uid = "$%s_%s_%s_%s_%s" % (mid, c["pnm"], c["prv"], psn,
                              c["mdt"].replace("/", "").rjust(6, "0"))
    yr, mo = (c["mdt"].split("/") + ["0"])[:2]
    uid = "$%s_%s_%s_%s_%s%02d" % (mid, c["pnm"], c["prv"], psn, yr, int(mo))

    L = []
    A = L.append
    A("# Card: %s" % lab["name"])
    A("")
    A("**Label:** [`%s`](CARD-LABELS.md#%s) — printed text is mastered there, not here"
      % (lab["key"], lab["key"]))
    A("**Disposition:** `%s`" % lab["disposition"])
    A("**Unique ID:** `%s`" % uid)
    A("**Physical mark:** %s" % lab["mark"])
    A("**Test Date:** 2026-08-24 (capability census)")
    A("")
    A("> **This record was bootstrapped from the whole-drawer capability census** —")
    A("> `tools/bootstrap_card_records.py` against `%s`, driver `v%s`." % (log_name, c["drv"]))
    A("> Every figure below is measured; nothing is inferred from a sibling card or a")
    A("> catalog row. **No throughput figures**, because the census is read-only and")
    A("> spends no rested write state — those belong to a later sweep.")
    A(">")
    if lab["grade"] == "live":
        A("> **Label binding: LIVE.** The bench confirmed this PSN with an `SD_card_identify`")
        A("> read before binding the printed text, so the label is matched to a card the")
        A("> driver actually read.")
    else:
        A("> **Label binding: REPORTED.** Stephen named the printed text during the run; it was")
        A("> *not* confirmed by a live PSN read at binding time. **Weaker evidence than the")
        A("> live-bound records, and deliberately not blended with them.**")
    A("")
    A("## Identity")
    A("")
    A("| Field | Value |")
    A("|---|---|")
    A("| Silicon key | `$%s_%s_%s` |" % (mid, c["pnm"], c["prv"]))
    A("| PSN | `$%s` |" % psn)
    A("| Manufacture date | %s |" % c["mdt"])
    A("| Capacity (decoded from CSD) | %s |" % cap_s)
    A("")
    A("**MID is not brand.** `$%s` is the manufacturer ID as read; a vendor name is an" % mid)
    A("interpretation of it. This drawer contains `$74` decoding to Transcend on a Gigastone")
    A("label, and a \"PNY pair\" that is `$27` Phison and `$01` Panasonic. **The record carries")
    A("both the label and the silicon key precisely because neither implies the other.**")
    A("")
    A("## Capability — measured, not claimed")
    A("")
    A("**High speed: %s**" % verdict(c))
    A("")
    A("| Field | Value | Note |")
    A("|---|---|---|")
    A("| `hs_ok` / `hs_err` | %s / %s | |" % (c.get("hs_ok", "?"), c.get("hs_err", "?")))
    A("| CSD `PERM_WRITE_PROTECT` | %s | CSD[13:13] |" % c.get("perm_wp", "?"))
    A("| CSD `TMP_WRITE_PROTECT` | %s | CSD[12:12] |" % c.get("tmp_wp", "?"))
    A("| `cardWarnings()` | `$%02X` | |" % int(c.get("warn", "0") or 0))
    A("| `cardCapabilities()` | `$%02X` | `$02` = CMD23 confirmed working |" % int(c.get("caps", "0") or 0))
    A("| CRC retries/mismatch, 25 MHz | %s | ranges A+B |" % c.get("crc_std", "?"))
    A("| CRC retries/mismatch, HS attempt | %s | the attempt itself |" % c.get("crc_hs", "?"))
    A("| `getLastInitProbe()` miso/resp/flush | %s / %s / %s | |"
      % (c.get("miso", "?"), c.get("resp", "?"),
         ("**65536+** (censored — the recovery flush timed out, ~1.31 s)"
          if int(c.get("flush", "0") or 0) >= 65536 else c.get("flush", "?"))))
    A("")
    A("> **`hs_ok=1` does NOT mean the card is proven at 43.75 MHz.** It means CMD6 succeeded")
    A("> and a 32 KB **read-only** verify passed. Proof under write load is a separate")
    A("> measurement and this record does not claim it.")
    A("")
    A("## Read timing — three cold ranges, A→B is the control")
    A("")
    A("A→B has nothing between the two reads, so it is this card's own run-to-run floor.")
    A("B→C carries the high-speed attempt. **A B→C shift only means something if it exceeds")
    A("A→B.** Single-sector reads are extremely noisy — judge each size against its own control.")
    A("")
    A("| Size | A (µs) | B (µs) | C (µs) |")
    A("|---|---|---|---|")
    for size in ("512", "32768"):
        A("| %s B | %s | %s | %s |" % (size, c["us"].get(("A", size), "—"),
                                       c["us"].get(("B", size), "—"),
                                       c["us"].get(("C", size), "—")))
    A("")
    A("## Raw Registers")
    A("")
    A("```")
    A("CID: %s" % (c["cid"] or "(not captured)"))
    A("CSD: %s" % (c["csd"] or "(not captured)"))
    A("SCR: %s" % (c["scr"] or "(not captured)"))
    A("```")
    A("")
    A("## Still owed")
    A("")
    A("- **Throughput.** Read-only census only; no write-tier figures exist for this unit.")
    if lab["grade"] != "live":
        A("- **A live label binding.** The printed text here was reported, not confirmed")
        A("  against a PSN read at binding time.")
    A("")
    return "\n".join(L) + "\n"


def main():
    if len(sys.argv) < 2:
        print("Usage: %s <census-log>" % sys.argv[0], file=sys.stderr)
        return 2
    log = sys.argv[1]
    cards = parse(log)
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "DOCs", "cards")
    written = skipped = 0
    for psn, lab in LABELS.items():
        if psn not in cards:
            print("  no census row for $%s -- skipped" % psn, file=sys.stderr)
            continue
        path = os.path.normpath(os.path.join(here, FILENAME[psn]))
        if os.path.exists(path):
            # A bootstrap must never clobber a document people have since edited.
            print("  EXISTS, refusing to overwrite: %s" % FILENAME[psn], file=sys.stderr)
            skipped += 1
            continue
        with open(path, "w", encoding="utf-8") as f:
            f.write(render(cards[psn], lab, os.path.basename(log)))
        written += 1
        print("  wrote %s" % FILENAME[psn])
    print("\n%d written, %d skipped" % (written, skipped))
    return 0


if __name__ == "__main__":
    sys.exit(main())
