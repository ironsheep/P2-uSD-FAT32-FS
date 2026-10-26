# Hypothesis ledger

The authoring side's append-only record of every candidate cause a diagnosis crossing is
sent to settle. `tools/baton_flip.sh` points central `baton-flip.sh` at this file
(`HYPOTHESIS_DOC`); a diagnosis flip to the bench is refused unless each `SETTLES:` question
on the run sheet has an open line here. The bench never reads it.

**Line form** — one per hypothesis, at the start of a line:

    HYPOTHESIS[open]: <cause> (settles: <the run sheet's SETTLES text>)

**A status change is a new line**, never an edit: append the same cause and the same
`(settles: …)` text as `HYPOTHESIS[disproven]` or `HYPOTHESIS[confirmed]`. Nothing may follow
the closing parenthesis — the flip refuses a line that has text after it — so the crossing
and evidence go on the indented line below. The last line for a `(settles: …)` text governs.
Hypotheses never go on the run sheet.

The symptom rows and candidate causes this ledger draws from live in
`DOCs/Analysis/UNIFIED-SYMPTOM-CAUSE-MAP-2026-10-07.md`.

---

<!-- ledger begins below; append only -->
