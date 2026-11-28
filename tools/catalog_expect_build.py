#!/usr/bin/env python3
"""catalog_expect_build.py -- generate tools/catalog_expect.json, the catalog pass's expectation table
(plan section 5), from DOCs/cards/CARD-STATE.md's August rows.

Usage:  python3 -I tools/catalog_expect_build.py [--card-state P] [--notes P] [--counterfeit P]
                                                 [--cards-dir D] [--out P]

Per PSN the table holds: the identify fields the driver relies on (CID MID/PNM/PRV/MDT, the raw
CID/CSD/SCR, SD_SPEC, CSD version, capacity, cardWarnings(), the CMD23 capability bit), the August
high-speed result and the plan class it predicts, the expected result of the switch the census asks of a card whose
CMD6 check does not offer High-Speed ($F for every card, HS_SWITCH_ANYWAY_EXPECTED), and the scope flags, each with
where it came from.
SD_SPEC is recorded only from a valid SCR (CG.scr_valid(): SD_BUS_WIDTHS bits 0 and 2 set); an SCR that
fails that, an all-zero one included, says nothing of the card's SD_SPEC and records none.

  no_cmd6      SD_SPEC (SCR[59:56]) equal to 0 in the card's August raw SCR, a valid SCR (SD_BUS_WIDTHS bits 0
               and 2 set, CG.scr_valid()) on a card that answered (its August HS is not a stage): version 1.0x,
               the one place probeHighSpeed() stops with "CMD6 not supported". The
               driver asks every card with SD_SPEC >= 1 (spec Part1PhysicalLayer.txt:8770, :9565). No card
               in the August census qualifies. "pre-2.0" survives only as August's HS label, quoted from
               CARD-STATE.md: the three asdfg-class counterfeits carry it with SD_SPEC 1, and the August
               driver never asked them, so their expected class is "no baseline" (hs_august_asked false)
               and no CANARY is raised on the class itself.
  dummy_crc    cardWarnings() bit $04 (CW_NO_DATA_CRC) in the August warn/caps column of CARD-STATE.md,
               the counterfeits COUNTERFEIT-CARDS.md names as sending a dummy read CRC.
  counterfeit  a card COUNTERFEIT-CARDS.md's "Known examples" table lists (Confirmed, Likely or Suspect),
               found through the card record it links and that record's Unique ID; or a CARD-STATE.md name
               that says counterfeit.
  never_format a line of CARD-STATE.md or its notes that carries the PSN and says never format, and the
               floor $0000_0E2F that no table may lift.
  conditional  the MAX Endurance, held to step 1 until the run is given --confirm-conditional, after
               Stephen's power cycle opens its seating (plan sections 3 and 8).
  scope        plan section 3: the three cards that cannot run, the retired Lexar, $0000_0E2F.

A card the notes name only by a list line (the note a generate --write moved under a heading because its card
has no published row) is not built from that line, which holds no identity; when no table row names it either,
the build refuses rather than leave the card out unseen. Build from the archive's notes (--notes) then.

It reads files and writes one file; it touches no hardware. The decoders are catalog_generate's.
"""

import argparse
import importlib.util
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def load_generate():
    spec = importlib.util.spec_from_file_location("catalog_generate", os.path.join(HERE, "catalog_generate.py"))
    module = importlib.util.module_from_spec(spec)
    sys.modules["catalog_generate"] = module
    spec.loader.exec_module(module)
    return module


CG = load_generate()

PLAN = "DOCs/Plans/V1.8.0-CATALOG-PASS-PLAN.md"
CANNOT_RUN = {
    "00000000": "Samsung EVO 64 GB, faulty (" + PLAN + " section 3)",
    "0000058F": "Maxell NCard 4 GB, standing deferral (" + PLAN + " section 3)",
    "D9FB539C": "\"Chinese Made\" #2 8 GB, the \"Samsung 8 GB\", standing deferral (" + PLAN + " section 3)",
}
CONDITIONAL = {"5BFECCD8": "SanDisk MAX Endurance 32 GB is held to step 1 until --confirm-conditional is given, after the power cycle that opens its seating (" + PLAN + " sections 3 and 8)"}
HS_CLASS = {"yes": "holds", "decline": "declines cleanly", "pre-2.0": "no baseline (August never asked: SD_SPEC 1)",
            "stage4": "pending D1"}
# The census asks the CMD6 mode 1 switch to High-Speed of a card whose check-mode block does not offer it. The expected
# group 1 result, for every card, is the specification's answer to a selection the card does not support: $F, the
# selection refused and nothing changed (Physical Layer 4.3.10.3). Any other result is a CANARY at step 4.
HS_SWITCH_ANYWAY_EXPECTED = "$F"


def counterfeit_psns(doc_path, cards_dir):
    """PSNs of the cards COUNTERFEIT-CARDS.md's Known examples table lists, via their card records."""
    found = {}
    if not os.path.isfile(doc_path):
        return found
    with open(doc_path, encoding="utf-8") as handle:
        text = handle.read()
    section = text.split("## Known examples", 1)[-1].split("\n## ", 1)[0]
    for line in section.splitlines():
        m = re.match(r"^\| \[([^\]]+)\]\(([^)]+\.md)\) \| (.*?) \|", line)
        if not m:
            continue
        record = os.path.join(cards_dir, m.group(2))
        if not os.path.isfile(record):
            continue
        with open(record, encoding="utf-8") as handle:
            record_lines = handle.read().splitlines()
        for rec_line in record_lines:
            u = re.match(r"\*\*Unique ID:\*\*\s*`([^`]*)`", rec_line)
            if u:
                parts = u.group(1).split("_")
                if len(parts) >= 4 and re.fullmatch(r"[0-9A-Fa-f]{8}", parts[3]):
                    found[parts[3].upper()] = "COUNTERFEIT-CARDS.md Known examples: \"%s\", verdict %s, via %s" % (
                        m.group(1), re.sub(r"\*", "", m.group(3)).strip(), m.group(2))
                break
    return found


def build(card_state, notes, counterfeit_doc, cards_dir):
    state = CG.parse_card_state(card_state)
    with open(card_state, encoding="utf-8") as handle:
        state_text = handle.read()
    notes_rows = CG.parse_notes(notes)
    fakes = counterfeit_psns(counterfeit_doc, cards_dir)
    cards = {}
    for psn in state["order"]:
        cells = state["rows"][psn]["cells"]
        name = re.sub(r"\*", "", cells[0]).strip()
        hs = re.sub(r"\*", "", cells[4]).strip()
        key = cells[1].strip("`$")
        mid, pnm, prv = key.split("_", 2)
        wc = re.match(r"\$([0-9A-Fa-f]{2})/\$([0-9A-Fa-f]{2})", cells[8])
        warn, caps = int(wc.group(1), 16), int(wc.group(2), 16)
        flush_txt = re.sub(r"[*+]", "", cells[6])
        regs = state["regs"].get(psn, {})
        ident = {"mid": int(mid, 16), "pnm": pnm, "prv": prv, "mdt": cells[3].strip(), "warnings": warn,
                 "caps_cmd23": 1 if caps & 0x02 else 0}
        for reg_name in ("CID", "CSD", "SCR"):
            text = regs.get(reg_name, "").strip()
            if text:
                ident[reg_name.lower()] = text
        # Normalise the dumps to the "$xx $xx" form the transcripts use (upper-case hex).
        for reg_name in ("cid", "csd", "scr"):
            if reg_name in ident:
                ident[reg_name] = " ".join("$%02X" % b for b in CG.reg_bytes(ident[reg_name]))
        flag_src = {}
        flags = {"no_cmd6": False, "dummy_crc": False, "counterfeit": False, "never_format": False, "conditional": False}
        # Only a valid SCR (CG.scr_valid(): SD_BUS_WIDTHS bits 0 and 2 set, so never an all-zero one such as the dead
        # EVO's, HS column stage1) states an SD_SPEC; SD_SPEC 0 in one means a version 1.0x card, when the card answered.
        if "scr" in ident and CG.scr_valid(CG.reg_bytes(ident["scr"])):
            scr = CG.decode_scr(CG.reg_bytes(ident["scr"]))
            ident["sd_spec"] = scr["sd_spec"]
            if scr["sd_spec"] == 0 and not hs.startswith("stage"):
                flags["no_cmd6"] = True
                flag_src["no_cmd6"] = ("CARD-STATE.md raw SCR %s: SD_SPEC 0 (SCR[59:56]), version 1.0x: the driver "
                                       "does not ask for CMD6" % ident["scr"])
        if "csd" in ident and len(CG.reg_bytes(ident["csd"])) == 16:
            csd = CG.decode_csd(CG.reg_bytes(ident["csd"]))
            ident["csd_structure"] = csd["structure"]
            if csd.get("capacity_mb") is not None:
                ident["capacity_mb"] = csd["capacity_mb"]
        if warn & 0x04:
            flags["dummy_crc"] = True
            flag_src["dummy_crc"] = "CARD-STATE.md warn/caps column $%02X/$%02X: cardWarnings() bit $04 CW_NO_DATA_CRC" % (warn, caps)
        if psn in fakes:
            flags["counterfeit"] = True
            flag_src["counterfeit"] = fakes[psn]
        elif "counterfeit" in name.lower():
            flags["counterfeit"] = True
            flag_src["counterfeit"] = "CARD-STATE.md name: \"%s\"" % name
        if psn in CONDITIONAL:
            flags["conditional"] = True
            flag_src["conditional"] = CONDITIONAL[psn]
        cards[psn] = {
            "name": name, "name_source": "CARD-STATE.md August row", "identify": ident,
            "hs_august": hs, "hs_class_expected": HS_CLASS.get(hs, "unclassified (August: %s)" % hs),
            "hs_august_asked": hs != "pre-2.0",       # "pre-2.0" is August's label for a card that was never asked
            "hs_switch_anyway_expected": HS_SWITCH_ANYWAY_EXPECTED,
            "august": {"flush": int(flush_txt) if flush_txt.isdigit() else None, "err": cells[5].strip(),
                       "wp": cells[7].strip(), "crc_std": cells[9].strip(), "crc_hs": cells[10].strip(),
                       "driver": state["driver"], "census_log": state["log"]},
            "flags": flags, "flag_sources": flag_src, "scope": "full", "scope_reason": "",
            "suites": "no FAIL (NOT RUN is fine)",
        }
    # Cards the census table does not carry: the notes rows (retired unit, unit in service).
    listed_only = []
    for row in notes_rows:
        psn = row["psn"]
        if psn in cards:
            if "RETIRED" in row["line"]:
                cards[psn]["scope"] = "retired"
                cards[psn]["scope_reason"] = "CARD-STATE-NOTES.md: retired 2026-10-29, replaced by $31899471"
            continue
        if "cells" not in row:
            # a list line (a superseded or withheld card's hand-kept note) holds no identity to build an entry from;
            # whether a table row names its card is known only once every row is read
            listed_only.append(row)
            continue
        key = row["cells"][1].strip("`$")
        mid, pnm, prv = key.split("_", 2)
        retired = "RETIRED" in row["line"]
        cards[psn] = {
            "name": "Lexar Red 64GB " + ("(RETIRED)" if retired else "(in service)"),
            "name_source": "CARD-STATE-NOTES.md row",
            "identify": {"mid": int(mid, 16), "pnm": pnm, "prv": prv, "mdt": row["cells"][2].strip()},
            "hs_august": "none", "hs_class_expected": "unclassified (never censused: no baseline)",
            "hs_switch_anyway_expected": HS_SWITCH_ANYWAY_EXPECTED,
            "august": {}, "flags": {"no_cmd6": False, "dummy_crc": False, "counterfeit": False, "never_format": False,
                                    "conditional": False},
            "flag_sources": {}, "scope": "retired" if retired else "full",
            "scope_reason": "retired 2026-10-29, replaced by $31899471" if retired else "",
            "suites": "no FAIL (NOT RUN is fine)",
        }
    # The unmarked Gigastone: not in the census table at all (plan section 2).
    cards.setdefault("00000E2F", {
        "name": "Gigastone Camera Plus 64GB, UNMARKED", "name_source": "CLAUDE.md Settled; " + PLAN,
        "identify": {"mid": 0x12, "pnm": "ASTC", "prv": "2.0", "mdt": "2023/6"},
        "hs_august": "none", "hs_class_expected": "unclassified (read-only census in crossing 148)", "august": {},
        "hs_switch_anyway_expected": HS_SWITCH_ANYWAY_EXPECTED,
        "flags": {"no_cmd6": False, "dummy_crc": False, "counterfeit": False, "never_format": True, "conditional": False},
        "flag_sources": {"never_format": "CLAUDE.md Settled: $0000_0E2F may be seated and read, never formatted"},
        "scope": "read-only-elsewhere", "scope_reason": "cold identify and census in crossing 148's study block; never seated in this pass",
        "suites": "not run",
    })
    unbuilt = [row for row in listed_only if row["psn"] not in cards]
    if unbuilt:
        raise ValueError("%s names PSN %s only by a list line (%s), and no table row names the card: its entry cannot be "
                         "built from the line, and leaving the card out would change the table unseen; build from the "
                         "archive's notes (--notes)" % (os.path.basename(notes), ", ".join("$" + r["psn"] for r in unbuilt),
                                                         unbuilt[0]["line"][:120]))
    for psn, reason in CANNOT_RUN.items():
        if psn in cards:
            cards[psn]["scope"] = "cannot-run"
            cards[psn]["scope_reason"] = reason
    # Never-format: any CARD-STATE.md line naming a PSN and saying never format, plus the floor.
    for line in state_text.splitlines() + [r["line"] for r in notes_rows]:
        if re.search(r"never[- ]format", line, re.I):
            for found in re.findall(r"\$([0-9A-Fa-f]{8})\b", line):
                found = found.upper()
                if found in cards:
                    cards[found]["flags"]["never_format"] = True
                    cards[found]["flag_sources"]["never_format"] = "CARD-STATE.md line: " + line.strip()[:120]
    for psn in CG.NEVER_FORMAT_FLOOR:
        cards[psn]["flags"]["never_format"] = True
    return {
        "schema": 1,
        "generated_by": "tools/catalog_expect_build.py",
        "generated_from": {"card_state": os.path.relpath(card_state, ROOT), "driver": state["driver"], "census_log": state["log"],
                           "counterfeit_doc": os.path.relpath(counterfeit_doc, ROOT), "plan": PLAN},
        "meta": {"pnut_version": "v1.55.12",
                 "clock_hz": {"identify": 300000000, "format": 270000000, "census": 320000000, "hs_load": 320000000,
                              "benchmark": 320000000}},
        "never_format_floor": list(CG.NEVER_FORMAT_FLOOR),
        "cards": cards,
    }


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--card-state", default=os.path.join(ROOT, "DOCs", "cards", "CARD-STATE.md"))
    p.add_argument("--notes", default=os.path.join(ROOT, "DOCs", "cards", "CARD-STATE-NOTES.md"))
    p.add_argument("--counterfeit", default=os.path.join(ROOT, "DOCs", "cards", "COUNTERFEIT-CARDS.md"))
    p.add_argument("--cards-dir", default=os.path.join(ROOT, "DOCs", "cards"))
    p.add_argument("--out", default=os.path.join(HERE, "catalog_expect.json"))
    args = p.parse_args(argv)
    table = build(args.card_state, args.notes, args.counterfeit, args.cards_dir)
    CG.write_text(args.out, json.dumps(table, indent=1, sort_keys=True) + "\n")
    print("wrote %s: %d card(s)" % (args.out, len(table["cards"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
