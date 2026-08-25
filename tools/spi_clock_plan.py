#!/usr/bin/env python3
"""
spi_clock_plan.py -- what SPI rate this driver can reach at a given P2 sysclk.

WHY THIS EXISTS

A system designer almost never gets to pick sysclk for the SD card. Video timing usually
dictates it, and the SD rate is whatever falls out. So the question this answers is not
"what clock should I choose" but "given the clock my design already needs, what do I get".

*** AND IT DELIBERATELY SHOWS THE WHOLE SPACE, NOT JUST YOUR ROW. ***
An earlier draft split this by design domain -- video-constrained versus video-offloaded.
That was wrong: a reader shown only their own domain learns their number but gets NO
CRITERION FOR DECIDING WHETHER TO LEAVE IT. If you cannot see what a freed clock would buy,
you cannot judge whether offloading video to another component is worth the part. So every
row is always visible, and the last column states what you are leaving on the table.

THE ARITHMETIC

    SPI = sysclk / (2 * hp),  hp an INTEGER count of sysclk ticks, floored at 4 by the driver.

Two consequences that surprise people:

  * *** BELOW 200 MHz THE 25 MHz DEFAULT IS UNREACHABLE AT ALL. *** The hp floor caps SPI at
    sysclk/8, so a 160 MHz design tops out at 20 MHz however it is configured.

  * *** RAISING SYSCLK CAN MAKE THE BUS SLOWER. *** Only multiples of 50 MHz land exactly on
    25 MHz. 240 MHz reaches 96 % of it; 260 MHz reaches 86.7 %. The default rung is a
    sawtooth, not a ramp. (The HIGH-SPEED rung is monotonic -- it is always sysclk/8.)

REACHABLE IS NOT CHARACTERISED, AND THE COLUMNS ARE KEPT APART

Reachability is arithmetic and holds everywhere. Whether the driver's streamer phase pads
have been MEASURED at the resulting hp is a separate question, answered only by bench work.
Merging the two would tell a 250 MHz designer they are fine when the write pad at their hp
is measured LOSING on three of five cards surveyed.

Usage:
    ./spi_clock_plan.py            # the full table
    ./spi_clock_plan.py 320        # one design point, in detail
"""

import math
import sys

HP_FLOOR = 4                 # driver: half_period is clamped to a minimum of 4
DEFAULT_CEIL = 25_000_000    # SD SPI-mode default-speed ceiling
HS_CEIL = 50_000_000         # SD high-speed ceiling

# What the bench has actually MEASURED, indexed by hp. Anything absent is uncharted, and
# uncharted must never be rendered as "fine".
WRITE_PAD = {
    # hp=4 WAS characterised -- SPI-PHASE-MARGIN-API.md:246, "hp=4, measured inside
    # high-speed mode (2026-08-19)". Failures at pads 2, 6, 10 (residue 2 mod 4), repeated
    # four times byte-identical, on three cards, cross-checked by a benchmark that verified
    # 24 of 24 writes clean. This table reported it UNCHARTED until 2026-08-25, which
    # understated what we know and would have sent someone to re-measure a solved cell.
    #
    # CAVEAT THAT SURVIVES THE CORRECTION: that measurement was taken at 43.75 MHz
    # (sysclk 350, high speed). hp=4 is ALSO reached at 31.25 MHz (sysclk 250 HS) and at
    # 25.00 MHz (sysclk 200 std). Whether the residue is a function of hp or of BIT RATE
    # has never been separated -- every residue below came from a different rate. See
    # DOCs/Plans/BIT-CENTERING-RUN-BRIEF.md section 3; the constant-hp row settles it.
    4:  ("safe*", "pad 4 mid-band, 2 clear each side (losing pads 2,6,10); "
                  "measured 2026-08-19 AT 43.75 MHz ONLY -- rate-transfer unverified"),
    5:  ("LOSES", "default pad 4 is on the losing phase; 3 of 5 cards surveyed corrupt"),
    7:  ("safe",  "pad 4 sits mid-band (losing pads 8,15); characterised 2026-08-11"),
    14: ("safe",  "losing pads 8,22"),
}


def rung(sysclk, ceil_hz):
    hp = max(HP_FLOOR, math.ceil(sysclk / (2 * ceil_hz)))
    return hp, sysclk / (2 * hp)


def pad_state(hp):
    return WRITE_PAD.get(hp, ("UNCHARTED", "no write-pad measurement exists at this hp"))


def best_practical(limit_mhz=350):
    """Best DEFAULT-rung sysclk that runs uncooled. Not the mathematical optimum.

    400 MHz would land both ceilings exactly (400 = 8*50 = 16*25, so 0 % waste), and it is
    deliberately NOT offered: sustained high sysclk under real multi-cog load needs cooling,
    and *** THIS DRIVER DOES NOT SPEC BEHAVIOUR THAT REQUIRES COOLING. *** The practical
    ceiling is a thermal budget that depends on how many cogs are working, not a frequency.
    """
    best = None
    for s in range(100, limit_mhz + 1, 10):
        hp, f = rung(s * 1e6, DEFAULT_CEIL)
        hph, fh = rung(s * 1e6, HS_CEIL)
        if best is None or (f, fh) > best[1]:
            best = (s, (f, fh))
    return best[0], best[1][0], best[1][1]


def table():
    bs, bf, bfh = best_practical()
    print("| sysclk | default rung | % ideal | HS rung | % ideal | hp def/HS | write pad @hp | leaving on the table |")
    print("|---|---|---:|---|---:|---|---|---|")
    for s in range(100, 361, 10):
        sy = s * 1e6
        hpd, fd = rung(sy, DEFAULT_CEIL)
        hph, fh = rung(sy, HS_CEIL)
        state, _ = pad_state(hpd)
        gap_d = (bf - fd) / bf * 100
        gap_h = (bfh - fh) / bfh * 100
        gap = "—" if gap_d < 0.05 and gap_h < 0.05 else "%.0f%% def, %.0f%% HS" % (gap_d, gap_h)
        mark = "**" if abs(fd - DEFAULT_CEIL) < 1e3 else ""
        print("| %s%d MHz%s | %.3f MHz | %.1f%% | %.3f MHz | %.1f%% | %d / %d | %s | %s |"
              % (mark, s, mark, fd / 1e6, fd / DEFAULT_CEIL * 100,
                 fh / 1e6, fh / HS_CEIL * 100, hpd, hph, state, gap))
    print()
    print("**Bold** = sysclk is a multiple of 50 MHz, so the 25 MHz default lands exactly.")
    print("Best practical reference used for the last column: **%d MHz** "
          "(%.2f MHz default, %.2f MHz high speed)." % (bs, bf / 1e6, bfh / 1e6))


def point(mhz):
    sy = mhz * 1e6
    hpd, fd = rung(sy, DEFAULT_CEIL)
    hph, fh = rung(sy, HS_CEIL)
    sd, whyd = pad_state(hpd)
    sh, whyh = pad_state(hph)
    bs, bf, bfh = best_practical()
    print("P2 sysclk %g MHz\n" % mhz)
    print("  DEFAULT speed : %.3f MHz  (hp=%d)  = %.1f%% of the 25 MHz the spec allows"
          % (fd / 1e6, hpd, fd / DEFAULT_CEIL * 100))
    print("                  write pad at hp=%d: %s -- %s" % (hpd, sd, whyd))
    print("  HIGH speed    : %.3f MHz  (hp=%d)  = %.1f%% of the 50 MHz the spec allows"
          % (fh / 1e6, hph, fh / HS_CEIL * 100))
    print("                  write pad at hp=%d: %s -- %s" % (hph, sh, whyh))
    if fd < DEFAULT_CEIL - 1e3:
        if hpd == HP_FLOOR:
            print("\n  *** 25 MHz IS UNREACHABLE AT THIS SYSCLK. *** The hp floor of 4 caps SPI at")
            print("      sysclk/8. No configuration reaches the default-speed ceiling here.")
        else:
            print("\n  *** This sysclk is not a multiple of 50 MHz, so 25 MHz cannot be hit exactly.")
            print("      You lose %.1f%% of default-speed bus rate to quantisation alone."
                  % (100 - fd / DEFAULT_CEIL * 100))
    print("\n  If the clock were free (video offloaded), %d MHz would give %.2f MHz / %.2f MHz."
          % (bs, bf / 1e6, bfh / 1e6))
    print("  Difference: %+.1f%% default, %+.1f%% high speed."
          % ((bf - fd) / fd * 100, (bfh - fh) / fh * 100))
    print("\n  Reachable is arithmetic. Characterised is measurement. Read both columns.")


def tradeoff(mhz, span=40):
    """Nearby clocks, and what each one trades.

    *** THE TWO RUNGS ARE OPTIMISED BY OPPOSITE PROPERTIES OF SYSCLK. *** The default rung
    wants a multiple of 50 so 25 MHz lands exactly -- a sawtooth. The high-speed rung wants
    sysclk as high as it will go, since it is always sysclk/8 -- monotonic. So a designer can
    deliberately give up a little of the 25 MHz rung to buy a better high-speed rung, and
    whether that is a good trade depends on something outside this arithmetic entirely:

      * SHIPS WITH A KNOWN CARD THAT NEGOTIATES -> you run in high speed nearly always. The
        default rung matters only for init and fallback. FAVOUR THE HIGH-SPEED RUNG.
      * FIELD-REPLACEABLE / ANY CARD -> 17 of the 35 cards surveyed never negotiate, so the
        default rung IS your throughput for half the population. FAVOUR THE 25 MHz LANDING.

    Neither is the right answer in general, which is why both columns are shown and neither
    is scored.
    """
    lo, hi = max(100, int(mhz - span)), int(mhz + span)
    print("Trade-off window around %g MHz\n" % mhz)
    print("  sysclk   default rung    %%ideal   high-speed rung   vs %g MHz" % mhz)
    print("  ------   -------------   ------   ---------------   ---------")
    _, fd0 = rung(mhz * 1e6, DEFAULT_CEIL)
    _, fh0 = rung(mhz * 1e6, HS_CEIL)
    for s_ in range(lo, hi + 1, 10):
        sy = s_ * 1e6
        hpd, fd = rung(sy, DEFAULT_CEIL)
        hph, fh = rung(sy, HS_CEIL)
        here = "  <-- you" if s_ == int(mhz) else ""
        print("  %3d MHz  %6.3f (hp%d)   %5.1f%%   %6.3f (hp%d)    def %+5.1f%%  HS %+5.1f%%%s"
              % (s_, fd / 1e6, hpd, fd / DEFAULT_CEIL * 100, fh / 1e6, hph,
                 (fd - fd0) / fd0 * 100, (fh - fh0) / fh0 * 100, here))
    print()
    print("  Which column to favour is NOT an arithmetic question:")
    print("    ships with a KNOWN card that negotiates -> favour the high-speed rung")
    print("    ANY card / field-replaceable            -> favour the 25 MHz landing,")
    print("                                               17 of 35 cards never negotiate")


def candidates(mhz_list):
    """Annotate a candidate set the DESIGNER brings.

    *** WE CANNOT BUILD THE VIDEO TABLE AND SHOULD NOT TRY. *** Which sysclks are available
    depends on the resolution and how pixel-accurate the timing has to be, it varies per
    design, and it is not this project's domain. What IS stable is the SD-side desirability
    of any given clock -- so the useful shape is: the designer brings the clocks their video
    already permits, and this says which of them are good for the card, and why.

    No single score is emitted. Two designs with the same candidate set can correctly choose
    differently depending on whether their cards negotiate, so scoring would quietly pick one
    design's answer for everyone.
    """
    print("SD-side assessment of a designer-supplied candidate set\n")
    print("  sysclk   default rung     %ideal  hp   high-speed rung   flags")
    print("  ------   --------------   ------  --   ---------------   -----")
    for mhz in mhz_list:
        sy = mhz * 1e6
        hpd, fd = rung(sy, DEFAULT_CEIL)
        hph, fh = rung(sy, HS_CEIL)
        f = []
        if fd < DEFAULT_CEIL - 1e3 and hpd == HP_FLOOR:
            f.append("*** 25 MHz UNREACHABLE (hp floor) ***")
        elif abs(fd - DEFAULT_CEIL) < 1e3:
            f.append("exact 25 MHz")
        else:
            f.append("25 MHz not exact (-%.1f%%)" % (100 - fd / DEFAULT_CEIL * 100))
        st, _ = pad_state(hpd)
        if st == "LOSES":
            f.append("*** DEFAULT RUNG ON A MEASURED-LOSING WRITE PAD ***")
        elif st == "UNCHARTED":
            f.append("default-rung pad uncharted")
        else:
            f.append("default-rung pad characterised")
        if pad_state(hph)[0] == "UNCHARTED":
            f.append("HS pad uncharted (true at every sysclk today)")
        print("  %6.6g   %6.3f MHz (hp%d)  %5.1f%%  %-2d   %6.3f MHz (hp%d)   %s"
              % (mhz, fd / 1e6, hpd, fd / DEFAULT_CEIL * 100, hpd, fh / 1e6, hph, "; ".join(f)))
    print()
    print("  Choosing between them is NOT arithmetic -- see --trade. Briefly:")
    print("    known card that negotiates -> take the highest sysclk, the HS rung is sysclk/8")
    print("    any card / field-replaceable -> take an exact 25 MHz landing; 17 of 35 never negotiate")
    print("    either way -> prefer a CHARACTERISED hp for the rung you will actually live on")


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--candidates":
        candidates([float(a) for a in sys.argv[2:]])
    elif len(sys.argv) > 2 and sys.argv[1] == "--trade":
        tradeoff(float(sys.argv[2]))
    elif len(sys.argv) > 1:
        point(float(sys.argv[1]))
    else:
        table()
