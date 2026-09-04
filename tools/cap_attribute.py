#!/usr/bin/env python3
"""Where a transaction's time actually goes, named per phase rather than lumped.

Sprint plan section 3, task #134 (B3). R4 already says a read costs about 18x its
payload -- a bus efficiency near 5.5 % -- but a rate is not an attribution, and
"a wrong attribution here misdirects every optimisation that follows" is the
reason that task exists.

*** THE SPLIT THAT MAKES IT AN ATTRIBUTION AND NOT A TABLE. ***

Every byte carries `gap_before`: the idle samples between the previous byte's last
SCK rise and this byte's first. Those gaps are not all the same kind of thing, and
which kind depends ENTIRELY on where the gap sits:

  ENTRY gap -- the gap on the FIRST byte of a phase. The host has just finished the
      previous phase and is waiting for the card to say something. This is dominated
      by CARD LATENCY: it is the card's response time, and the host cannot shorten it.

  INTERNAL gaps -- the gaps BETWEEN bytes inside one phase. The host has already
      decided to keep going and is issuing another $FF. Nothing is being waited for
      except the interpreter itself. This is DRIVER COST, and it is the only part
      any optimisation can touch.

That is the "driver polling $FF versus card holding busy" separation the task asks
for, and it falls straight out of the framing the decoder already does -- which is
the whole reason the task said it "needs the DECODER".

⛔ ONE THING THIS DOES NOT SAY. The NUMBER of poll iterations is set by the card:
the host polls until the card answers. So a poll phase's total cost is
card-determined in its LENGTH and driver-determined in its PER-ITERATION price.
Reporting only one of those would misattribute the whole phase.

Usage:  python3 tools/cap_attribute.py <capture.cap> [...]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cap_decode  # noqa: E402


class PhaseCost(object):
    """One named phase's time, split by who is responsible for it."""

    def __init__(self, name, byte_count, entry_gap, internal_gap, byte_time):
        self.name = name
        self.byte_count = byte_count
        self.entry_gap = entry_gap                  # card latency, samples
        self.internal_gap = internal_gap            # driver loop cost, samples
        self.clocked = byte_count * byte_time       # actual bus time, samples
        self.byte_time = byte_time

    @property
    def total(self):
        return self.entry_gap + self.internal_gap + self.clocked

    @property
    def per_internal_byte(self):
        """Driver cost per byte, over the bytes that HAVE an internal gap."""
        gaps = self.byte_count - 1
        return self.internal_gap / float(gaps) if gaps > 0 else 0.0

    @property
    def driver_multiple(self):
        """How many byte-times of interpreter the driver spends per clocked byte.

        This is the number that explains R4: a poll loop paying N byte-times of
        Spin2 per byte on the wire makes the transaction about N+1 times its payload.
        """
        return self.per_internal_byte / float(self.byte_time) if self.byte_time else 0.0

    def as_dict(self):
        return {"phase": self.name, "bytes": self.byte_count,
                "entry_gap_samples": self.entry_gap,
                "internal_gap_samples": self.internal_gap,
                "clocked_samples": self.clocked,
                "total_samples": self.total,
                "driver_samples_per_byte": round(self.per_internal_byte, 1),
                "driver_byte_time_multiple": round(self.driver_multiple, 2)}


def attribute(transaction, hp):
    """Split one framed transaction's time across its named phases."""
    byte_time = 8 * 2 * hp
    out = []
    for phase in transaction.phases:
        span = transaction.bytes[phase.first:phase.last + 1]
        if not span:
            continue
        entry = span[0].gap_before if (phase.first > 0 and span[0].gap_before > 0) else 0
        internal = sum(b.gap_before for b in span[1:] if b.gap_before > 0)
        out.append(PhaseCost(phase.name, len(span), entry, internal, byte_time))
    return out


def dominant(costs):
    """The phase carrying the most DRIVER cost -- the one an optimisation should target."""
    return max(costs, key=lambda c: c.internal_gap) if costs else None


def render(path, out=sys.stdout):
    decoded = cap_decode.decode_file(path)
    hp = decoded.capture.hp
    if not hp:
        out.write("%s: header carries no hp; every interval below would be in "
                  "samples with no bit-cell meaning. Refusing.\n" % path)
        return 2
    byte_time = 8 * 2 * hp
    out.write("attribution over %s\n" % path)
    out.write("  hp %d, byte time %d samples, payload 512 bytes = %d samples\n\n"
              % (hp, byte_time, 512 * byte_time))
    seen = 0
    for txn in decoded.transactions:
        if txn.kind not in ("read", "write"):
            continue
        seen += 1
        costs = attribute(txn, hp)
        drv = sum(c.internal_gap for c in costs)
        card = sum(c.entry_gap for c in costs)
        clocked = sum(c.clocked for c in costs)
        total = drv + card + clocked
        out.write("  %s  CMD%d\n" % (txn.kind.upper(), txn.command))
        out.write("    %-14s %6s %12s %12s %10s %9s\n"
                  % ("phase", "bytes", "card entry", "driver loop", "per byte", "x byte"))
        for c in costs:
            out.write("    %-14s %6d %12d %12d %10.1f %8.1fx\n"
                      % (c.name, c.byte_count, c.entry_gap, c.internal_gap,
                         c.per_internal_byte, c.driver_multiple))
        out.write("    %-14s %6s %12d %12d\n" % ("", "", card, drv))
        if total:
            out.write("\n    on the wire   %8d samples  %5.1f %%\n"
                      % (clocked, 100.0 * clocked / total))
            out.write("    card latency  %8d samples  %5.1f %%\n"
                      % (card, 100.0 * card / total))
            out.write("    driver loops  %8d samples  %5.1f %%\n"
                      % (drv, 100.0 * drv / total))
        top = dominant(costs)
        if top and drv:
            out.write("\n    *** %s carries %.1f %% of all driver cost, at %.0f samples "
                      "per byte -- %.1f byte-times of interpreter for every byte clocked.\n"
                      % (top.name, 100.0 * top.internal_gap / drv,
                         top.per_internal_byte, top.driver_multiple))
        out.write("\n")
    if not seen:
        out.write("  no read or write transaction in this capture\n")
    return 0


def main():
    if len(sys.argv) < 2:
        sys.stderr.write(__doc__)
        return 2
    rc = 0
    for path in sys.argv[1:]:
        rc = render(path) or rc
    return rc


if __name__ == "__main__":
    sys.exit(main())
