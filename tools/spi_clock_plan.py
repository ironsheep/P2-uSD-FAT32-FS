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


if __name__ == "__main__":
    if len(sys.argv) > 1:
        point(float(sys.argv[1]))
    else:
        table()
