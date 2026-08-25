# Why every patch in this repo asserts

**Two silent no-op patches in a row cost bench sessions 52 and 53.**

Python's `str.replace()` returns the string **unchanged** when the target is absent. No error,
no warning, exit code 0. A patch script that ends with "patched" has proved nothing.

- **Session 52 → 53.** The banner declaring `SCK_EDGE_SKIP` was patched from the wrong working
  directory. The script failed, the commit and the hand-back both described the line as
  present, and the bench was told to read a line that did not exist.
- **Session 53 → 54.** The SCK edge-skip loop was "added" by a `.replace()` whose anchor did
  not match. **The block was never in the file.** Three skip values produced byte-for-byte
  identical captures, stage 5 never fired, and the bench correctly reasoned that the loop must
  be bypassed entirely — which it was, by absence.

**The rule:** every edit asserts its anchor before writing and asserts its result after, and
where the change is behavioural the *instrument* reports it at runtime too. The edge-skip now
writes stage 6 on entry and stage 7 on exit, so its presence is measured rather than assumed.

**The bench proved the second one only because a control arm was ordered.** `SKIP_NONE`
reproduced `SKIP_SMALL` byte for byte. Two arms would have shown "200 and 32 look alike" and
invited a story about both landing in an idle stretch. The control is what turned a plausible
story into a proof.

---

## The second failure mode: printing a value that was never computed

Two instruments in this campaign returned a **confident number above a broken derivation**, and
both read as internally consistent:

- **`nWritten`** (sessions 52–58) was *used* 47 lines before it was *assigned*. Spin2 locals are
  not initialised, so iteration 0 counted stack garbage and iteration N inherited N−1's value.
  The transcript printed the **correct** byte count above a count computed from a **stale** one.
- **`capEdges`** (session 59) was written to hub only *after* a multi-second spin drained, while
  the reader gave up at 500 ms. It printed `0` every time. **The arm as built could never
  produce a number, whatever the bus did** — a health gate that cannot fail.

**The rule:** a value that may not have been computed this pass must not be printed as though it
were. Initialise such fields to an impossible sentinel (`-1`), report *"NOT WRITTEN — no
measurement was taken"* rather than a plausible zero, and where a long computation feeds a
short-lived reader, **publish incrementally** so a partial result is still a measurement.

**A partial count is a measurement. An unwritten one is not.** That distinction is the fix for
both bugs, and it is why the census now writes on every edge rather than once at the end.

---

## Spin2 gotchas this instrument has paid for

| symptom | cause |
|---|---|
| `Expected a unique parameter name` | `pA`/`pB` — **`PA` and `PB` are cog registers** and Spin2 identifiers are case-insensitive |
| `Expected a unique result name` | result names `dly` and `ns10` rejected; rename to something clearly local |
| `Local variable must be LONG and within first 16 longs` | **inline PASM reaches only the first 16 longs** of a method's params+locals. Pin numbers that are `CON` should be `TESTP #PIN`, not locals |
| silently identical binaries across `-D` arms | arms that change only **constants** produce identical size — **declare the constant in the banner** or a failed flag is invisible |
| `#error` does not fail the build | guards must **execute**, not compile-check |

None of these name their cause in the error text. Each cost at least one edit-compile cycle,
and the 16-long ceiling was reached by adding diagnostic locals to an already-large PASM block.

---

## The rule that failed once: a sentinel is worthless if downstream code can classify it

**Session 59** added a `-1` "not written" sentinel so absence could not masquerade as a
measurement. **Session 61 found that defence nullified by the classifier that read it** — one
session apart, in the same instrument.

```spin2
zstr_(capCsProf[n] > 1000 ? @isBurst : @isFrame)    ' -1 < 1000 -> "(command frame)"
```

The comparison is **signed**, so every unwritten slot was reported as a **measured category**.
48 of 48 cycle lines printed `4_294_967_295` labelled `(command frame)`.

**The fix is not a bigger sentinel. Classification must be gated on writtenness:**

```spin2
if capCsProf[n] < 0
    debug("*** NOT WRITTEN -- no measurement ***")     ' in place of a category, not beside it
else
    ...classify...
```

**No derived label may be reachable for an unwritten input, by construction** — not by the
classifier happening to get its comparison right.

**That makes three instruments in one campaign** printing a confident value that was never
computed: `nWritten` reading stale locals, `capEdges` written after its reader gave up, and this.
The first mitigation lasted exactly one session.

## Assertions must not be stricter than the change

The `ALTS`→`WRLONG` fix threw its own assertion (`"ALTS" not in s`) because the word appeared in
the *explanatory comment* — so the patch was correct and the file was never written. **The
assertion did its job**: a wrong assertion fails loudly, where a missing one fails silently.
Assert on the **presence of the new text and the absence of the old code**, not on a word that
may legitimately appear in prose.

---

## The one that cost eleven sessions: a discarded status code

`sec := sd.readSectorRaw(...)` was **declared, assigned, and read zero times.** The return
status of every read in the capture front was discarded, unexamined, from session 51 to 62.

**If those reads were failing there was no data phase to find** — and an 87-edge bus is exactly
what command-plus-error-response looks like. Eleven sessions of anchor-hunting may have been
aimed at a burst that never occurred.

**This project had already documented, fixed and swept for this exact class.**
`DOCs/Research/SD-CARD-WEDGE-CASE-STUDY.md` §3, verbatim:

> *"A discarded status code does not merely fail to help; it **manufactures false symptoms**."*

`isp_format_utility.doFormat()` discarded `readSectorRaw`'s return and reported a write failure
that had not occurred; the fsck utility carried the same defect. Both were fixed. The standing
project rule `feedback_verify_every_sync_opportunity` exists to stop it.

**It reappeared in a diagnostic instrument** — the one place nobody thinks to apply driver
discipline, because "it is only a probe." A probe that lies is worse than no probe: it
manufactures a research programme.

**The rule:** every device call that returns a status has that status **examined and printed**,
in instruments as much as in shipped code. Where a status can invalidate the whole measurement,
print it **before** the measurement, not after.

---

## Two more this instrument paid for

**An apostrophe inside a Spin2 DAT string starts a comment.** `BYTE "driver's word ", 0` — the
`, 0` is commented out, so the string has **no terminator** and `zstr_` runs to the end of the
whole table. The bench spotted it as ~5,000-char lines falling by a constant **31**, which is
exactly the entry size. This project's run notes had already recorded the same class twice, in
awk.

**A `#ifdef` arm that ends in `next` makes everything after it unreachable.** Both census arms
ended with `next` *before* the read-status print, so the status could not print in either — and
**an absent "READ FAILED" line reads naturally as "no read failed."** The branch was
**unreachable, not untaken.** That was the *fourth* time this front produced an absence that
looked like a result.

**The rule:** anything that must be reported in every arm must print **before the arm branch**,
not merely early in the body. "Print the status first" has to include *first of all*.

---

## Never let a baton flip share a line with a compound that can fail

Session 65's hand-back flipped custody **with the work uncommitted.** A `git add` of the
gitignored punch list failed, breaking the `&&` chain that carried the commit — while the
`baton.sh hold` on its own line ran regardless.

The overlay's rule is that `hold` is the **last** operation of a crossing, so that the token's
existence guarantees everything before it landed. That guarantee is only as good as the shell:
a broken chain silently drops the publish and keeps the flip.

**The rule:** verify the publish (`git log`, `git status`) **before** flipping, and never place
the flip in the same command as a multi-step compound. Also: `DOCs/Plans/PUNCH-LIST.md` and
`DOCs/Agent-Reports/` are **gitignored by design** — adding them to a `git add` fails the whole
command.

---

## Sixth instance, and the escalation: an unwritten value became a claim about hardware

Session 69: the capture-timing report printed **"NOT STAMPED — the streamer never started"**
while, **three lines below in the same block**, it printed `STAGE=4`, a completely filled buffer,
and a histogram with real structure. **The claim and its refutation were three lines apart.**

The first five instances printed an unwritten **value**. This one turned an unwritten value into
an **assertion about the hardware** — and the writtenness guard *fired correctly*, then the
explanatory text gave back exactly what the guard had protected.

**The rule:** **report the absence; do not explain it.** *"No timing was recorded"* is what the
instrument knows. *"The streamer never started"* is a hypothesis about the device, and the
instrument had, three lines away, the evidence to refute it.

Two smaller ones in the same defect: the guard tested `capT0 == 0` while `capT0` was
**initialised to 0** — a sentinel must be a value the measurement cannot legitimately produce
(`GETCT` can return 0) — and the whole PASM patch had **never landed**, because the assertion
checked for text added elsewhere in the same edit rather than for the instructions themselves.

## Assert on the instructions, not on prose — twice now

Both times an assertion has failed spuriously it was `X not in s`, where `X` also appeared in a
newly-added **explanatory comment**. The file is then never written and the change silently does
not exist.

**Assert on the presence of the exact new lines, and on the absence of the exact old line** —
never on a phrase that may legitimately appear in commentary.
