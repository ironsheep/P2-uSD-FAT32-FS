# How the export diagnosis wandered off its own method — 2026-09-07

**Requested by Stephen, 2026-09-06 night, verbatim:** *"I want a full analysis document produced on
our work today and also explaining how you wandered down this path and what you were trying to fix.
I thought yesterday's rework of how to use the bench correctly, how to do a new plan, and how to
specify tasks correctly would have prevented this. Apparently, we didn't cover this well, and we
still let ourselves wander. I want a full explanation of how that happened in this report, please."*

He then told me to save context and stop, so the document was owed rather than cancelled. This is
it, written first thing the next session, before any other work.

**Scope.** Sprint 1 of `INSTRUMENT-REPAIR-SPRINT-PLAN.md`, task «#182» (diagnose the `.cap` export
failure to a named cause), bench crossings 28–31 on 2026-09-07, commits `447eaea`..`1954880`.

⛔ **This is not a list of wins with a caveat.** The findings section exists because the findings are
real and Stephen needs them, but it sits *after* the failure analysis and it does not excuse it.

---

## 1. What I was trying to fix

«#182» is the last Sprint 1 bench task other than documentation. Its job: name a cause for the
`.cap` export failure. The task record and the governing plan section (§1.3) both state the method
plainly — **seven candidates A–G, three already refuted by measurement, each live one paired with
the specific observation that settles it, and one named blocking prerequisite.**

That is a good method. It was not the method I ran.

---

## 2. The wander, crossing by crossing

Four bench crossings were authored on 2026-09-07. The run sheet shows the chain directly:

| crossing | PLAN ITEM line it carried | where its design actually came from |
|---|---|---|
| 28 | «#181» B-cert, «#178» silicon limb, «#183» observer gate | the previous crossing's hand-back |
| 29 | «#183» observer gate, «#182» export diagnosis | **crossing 28's hand-back** |
| 30 | «#183» observer gate, «#182» intermittency rate | **crossing 29's hand-back** |
| 31 | «#182» — separate a STOPPED producer from a SLOWED one | **crossing 30's hand-back** |

⛔ **Not one of the four was designed from «#182»'s candidate table.** Each was designed from the
artifact the previous crossing produced. That is **P7 inverted** — *design forward from capability,
never backward from artifacts* — and it is the exact failure mode P7 exists to name. The chain is
legible in the sheet's own headings: crossing 30 opens with *"WHAT YOUR CALIBRATION BOUGHT"* — the
calibration being crossing 29's product — and crossing 31 opens with *"WHAT CROSSING 30 BOUGHT,
ANALYSED CONTAINER-SIDE AT ZERO BENCH COST"*. Each crossing took the previous one's output as its input and asked what
to do next, which is a locally sound question and a globally unanchored one.

⛔ **The worst artifact of it was crossing 31**: a `-t 18000` — five hour — bench run, justified to
myself as "nearly free, because `--end-marker` exits early on success." Stephen's response was
correct on all three counts: *"why in the world would you plan a bench run with a long wait... why
would you bench run many tries hoping a random hang will actually occur... this is wasting my time...
where is your root cause investigation?"*

Nothing was in fact burned — four attempts at 13, 12, 13 and 12 seconds, about fifty seconds of board
time. ⚠ **But that was luck, not design.** The run that pays the five hours is precisely the run the
arm was built to catch. A design whose cost is bounded only by the failure not occurring is not a
cheap design; it is an unpriced one.

---

## 3. The mechanism — a false premise inherited from a governing document, never checked

This is the part worth keeping, because everything above follows from it.

§1.3 of the sprint plan, and «#182» quoting it, both assert:

> *"PNut-Term-TS decodes invalid bytes to U+FFFD, and `run_test.sh:485-491` then substitutes `~` for
> control bytes. **The wire bytes are destroyed twice over and are not recoverable from any existing
> log.**"*

**I took that as fact and never checked it.** Stephen: *"you are wrong... pnut-term-ts transfers
whatever it gets without loss."*

⭐ **Checked against the tree this morning, the claim fails in two different ways, and the second is
the one that did the damage:**

1. **The `run_test.sh` half is half-true.** `CTRL_SET` at `tools/run_test.sh:476` is
   `\000-\010\013\014\016-\037\177` — control bytes only. The substitution is destructive in place
   (`mv -f` at `:513`), so those bytes are genuinely unrecoverable. ⚠ Credit where due: it is
   honestly built — 1:1 so offsets survive, and it writes its own banner into the log.
2. ⛔ **But `CTRL_SET` does not include `\200-\377`.** The corruption under investigation does not
   arrive as control bytes; it arrives as U+FFFD. `tr` performs a 1:1 byte map and **cannot
   synthesise a three-byte sequence** — so `run_test.sh` did not create those and did not destroy
   them. Measured on the known-bad log `SD_bus_capture_260903-180635.log`: 7 020 U+FFFD sequences,
   21 084 high bytes total (7 020 × 3 = 21 060, so essentially all of them), and the sanitiser
   banner present exactly once. **Both facts are true of that file and they are about different
   bytes.**

⭐⭐⭐ **This is the whole causal chain of the wander.** Because I believed the evidence was
destroyed, *analysis looked impossible* — and when analysis looks impossible the only remaining move
is **sampling**: run it until a hang happens. Every one of the four crossings is downstream of that
substitution. A false premise, inherited from a high-precedence document and never tested, converted
a solvable analysis problem into an unbounded bench spend.

⛔ **And the root-cause evidence was on disk since 2026-09-03.** The analysis that finally named the
MODE C cause used only logs that already existed. It could have been done on day one, with no bench
time at all.

⚠ **The precedence rule did not fail me — I failed to apply it.** Doctrine ranks *tree → governing
document → task record → context key → memory*. The false claim sat at rank two, which is high, and
that is exactly why it went unexamined. But rank two is still an **assertion about the tree**, and
the tree was one `grep` away.

---

## 4. Why yesterday's rework did not catch it — a gate defect, not a discipline failure

Stephen's question is the sharpest one in the request, and the answer is not "I was careless."

`tools/baton_flip.sh` carries a third local precondition (`:94-166`) added on 2026-09-03, after five
consecutive crossings ran ~25 hardware runs and advanced zero campaign tasks. It **refuses a flip
whose live run-order block names no plan item.** It is a well-built gate: scoped to the live block
only (a spent block's line is invisible to it), anchored to a Markdown heading so the detector cannot
be steered by prose in the document it parses, and it refuses on silence rather than on the answer.

⛔ **All four of my crossings named a plan item. All four passed. Crossing 31 named «#182»
explicitly.**

⭐⭐ **Naming a plan item is not serving it.** The gate checks the *label*; it never checks whether
the run executes the task's stated method. So four crossings drifted off «#182»'s own approach while
satisfying the only mechanism we had pointed at exactly this problem.

⭐ **That is precisely the class «#177» already catalogued** — *"a gate should state the CLAIM IT IS
ENTITLED TO MAKE from what it measured."* The plan-item precondition claims plan adherence and
measures string presence. It is the sixth instance of that class in a week, and it is the first one
where the gate was ours, recent, and written specifically to prevent the failure it then permitted.

⚠ **The tasks were not badly specified, and I want that on the record because it is the natural place
to lay blame and it would be wrong.** «#182» is an excellent task record — candidates, prior
refutations, an outcome table, a named prerequisite. §1.3 is a good plan section. **The failure was
that I stopped reading the task as the method once the bench went live.** The pull was real-time
hand-backs: each one made the next step feel obvious, and four obvious next steps walked off the
plan. A live bench creates a tempo, and tempo is what displaces method.

---

## 5. Candidate fix — proposed, not implemented

⛔ **Not implemented, and deliberately so: this is a process change and it is Stephen's call.**

**Pre-registration at the flip.** A crossing must name not only *which plan item* it serves but
**which candidate or limb of that task it tests, and what outcome would refute it.** The gate can
refuse on silence exactly as it does today — same shape, same "none, because ..." escape.

*Pros:* it closes the label-vs-method gap with the mechanism already in place and already trusted;
it makes sampling arms self-evidently inadmissible, because "repeat until it hangs" cannot state a
refuting outcome; it costs one line per crossing.
*Cons:* it is still a text field and still steerable by a determined author — it raises the floor
rather than closing the hole; and a legitimately exploratory crossing now has to argue for itself,
which is friction on the one kind of run that sometimes earns its keep.

*My recommendation:* **adopt it.** The friction lands on exactly the arms that need it, and the
"none, because ..." escape is already the proven pattern for the legitimate exception.

---

## 6. What the wander produced — stated honestly, and it does not excuse anything

⛔ **These are real results, and none of them justifies the path.** The root cause in particular came
from log analysis that needed no bench time whatsoever.

- «#183» closed — observer gate certified.
- «#178» — owed silicon limb closed.
- «#181» closed — reporter certified.
- `[[CAP-DONE]]` marker verified.
- ⭐ **MODE C root cause named** (`1954880`, written up in
  `DOCs/Analysis/EXPORT-HANG-FAILURE-SHAPE-2026-09-07.md` §5).

**The MODE C finding, briefly, because it is the sprint's real output:** the corruption is confined
to the base64 *payload* in 220/220 lines while the 6-digit sequence and 4-digit CRC fields are clean
across 2 200 framing characters, and sequence numbers ascend with no gaps. ⛔ A wire, UART or
receiver fault cannot tell payload from framing — **only the emitter can.** It lands exclusively at
payload position 3 mod 4 (7 020 of 7 020), the fourth character of every base64 quartet, emitted as
`capB64Alpha[trio & $3F]`. That index is masked to 0..63 and therefore always resolves inside a
64-entry ASCII table, so corrupt *source* data would select a different **valid** character, never an
invalid one. ⭐ **The byte can only be non-ASCII if the table is wrong at read time.** Position 3 mod
4 in a byte array is the top byte of each long — the signature of long-strided writes with the high
byte set landing on the emitter's DAT region. ⚠ The buffer guard read `intact` on that run, so it is
not a simple overrun past the capture buffer; that constrains the search without ending it.

⛔ **MODE S is untouched by this.** The three silent hangs carry zero corrupted bytes. A cause for one
mode need not explain the other, and must not be stretched to.

⭐ **A claim the record wrongly wrote off, restored.** «#182» recorded that the *"base64 `f` destroyed
for 220 consecutive lines"* signature "did not survive checking." **The refutation was the faulty
half.** It counted `f` *anywhere* in the payload — where `f` legitimately appears at the other three
positions — against a corruption that only ever hits one. Restricted to the corrupting slot, clean
lines read `f` 12 598 times and dominate it. **A position-specific claim checked with a
position-blind count.** The original claim stands as evidence; the refutation does not.

---

## 7. My own error pattern this session

Four mechanical errors, and they are one thing:

- (a) Non-ASCII typed into `.spin2` three times — `check_style --strict` caught every one.
- (b) Anchored new code inside a conditional block twice without mapping the guard stack; it compiled
  into nothing.
- (c) Copied a driver SHA out of a hand-back instead of reading the tree; the four-SHA banner caught
  it.
- (d) Took §1.3's byte-destruction claim as fact — the subject of this whole report.

⭐ **All four are borrowed claims or unchecked context. The pattern is single: I trust records over
the tree when I am moving fast.** The gates caught three of the four. The fourth had no gate, cost
four crossings, and is the reason this document exists.

---

## 8. Corrections owed to the record

Routed to «#184», which is the documentation-blast-radius task and is ordered last by design:

1. §1.3 and «#182»'s text — strike the "wire bytes destroyed twice over" claim; replace with the
   two-part finding in §3 above.
2. «#182»'s text — restore the `f` signature; strike the position-blind refutation.
3. `SD-CAP-FORMAT.md` / `BENCH-CERTIFICATION-RECORD.md` — MODE C cause named; MODE S still open.
4. ⛔ **Stephen's ruling, recorded so it is not re-litigated:** pnut-term-ts transfers what it gets
   **without loss**. Do not re-assert otherwise, and do not name a component in the host chain — that
   is his to rule on. The position analysis names the fault without needing the byte.

---

## 9. ⭐ The axis we are not drawing

Every gate in this project checks an **artifact** — a string is present, a count matches, a marker
survives. **None of them checks a *decision*.** The plan-item gate is the closest thing we have to a
decision check and it degenerates to a string test. So the honest statement of the gap is not "the
gate was too weak" but: **we have no mechanism at all that can tell whether a chosen action serves
the question it claims to serve, and pre-registration is a proxy for one rather than the thing
itself.** Whether that mechanism can exist short of a human reading the crossing is the open
question, and I do not think this document settles it.
