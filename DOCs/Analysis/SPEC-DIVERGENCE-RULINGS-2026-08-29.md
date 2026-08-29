# Spec divergences that need a ruling, not a fix — 2026-08-29

**C11 («#161»), container half.** Two places where the driver's behaviour differs from the SD
Physical Layer Specification and the difference is a *decision* rather than a defect. Each is
verified here by reading the spec text directly, not by carrying the audit's summary forward.

**Two rulings are queued for Stephen.** They are asked one at a time, per `CLAUDE.md`.

Method note: every line number below was opened and read in `DOCs/Specs/Part1PhysicalLayer.txt`
during this pass. Where the CRC conformance audit's citation did not survive that check, the
correction is recorded in place rather than quietly replaced — three of them did not.

---

## A. `$FD` versus CMD12 on the multi-block write ERROR path

### What the driver does

`writeSectors()` sorts its exits into four paths. Paths 1 (no data response) and 3 (card stuck
busy) skip the stop token entirely and call `recoverToIdle()`, on the stated grounds that the card
state is indeterminate. Path 0 (full success) and **path 2 (a clean per-block rejection)** both send
`$FD` Stop Tran.

So on a rejected block we send `$FD`, then wait busy, then CMD13.

### What the spec says — three passages, and only two of them are about this

**7.2.4 (`:27662-27668`) — the general rule, and it is `$FD`:**

> In a Multiple Block write operation, the stop transmission will be done by sending 'Stop Tran'
> token instead of 'Start Block' token at the beginning of the next block. In case of Write Error
> indication (on the data response) the host **shall** use SEND_NUM_WR_BLOCKS (ACMD22) in order to
> get the number of well written write blocks.

Note what the second sentence does and does not do. It addresses the error case, and what it
prescribes is **accounting** — ACMD22 — not a termination method. 7.2.4 never says how an errored
multi-block write is terminated.

**7.3.3.1 (`:29047-29050`) — the specific rule, and it is CMD12:**

> In case of any error (CRC or Write Error) during Write Multiple Block operation, the host
> **shall** stop the data transmission using CMD12. In case of a Write Error (response '110'), the
> host may send CMD13 (SEND_STATUS) in order to get the cause of the write problem. ACMD22 can be
> used to find the number of well written write blocks.

⛔ **CORRECTION 1 — Table 7-4 note 2 is not evidence here, and the audit listed it as if it were.**
The note (`:28811`) reads:

> Stop Tran Token shall be used to stop the transmission in Write Multiple Block whether the
> pre-erase (ACMD23) feature is used or not.

Its subject is the **pre-erase axis**. It rules out "ACMD23 changes how you terminate". It says
nothing whatever about the error axis, and citing it for an unconditional `$FD` overstates the
support for the driver's current behaviour.

### So is the spec actually inconsistent?

**Two readings survive, and they point opposite ways. This is why it is a ruling.**

**Reading 1 — genuine contradiction.** 7.2.4's first sentence states how a multi-block write ends,
flatly and with no carve-out for errors. 7.3.3.1 states that on error you end it with CMD12. Both
sit in section 7 (SPI mode). A card vendor could implement either.

**Reading 2 — reconcilable, and it goes against us.** 7.2.4's Stop Tran sentence is the *general*
rule; 7.3.3.1 is *specific* to the error case; the specific governs the general. Under this reading
there is no contradiction at all — the spec says `$FD` normally and CMD12 on error, and the driver
simply diverges.

⚠ **An earlier session claimed this was resolved in the driver's favour and retracted it.** That
retraction stands and is not being undone here. What is new is that the strongest remaining
argument for the driver's behaviour — Table 7-4 note 2 — turns out not to be about this at all,
which leaves reading 2 better supported than reading 1.

### ⛔ Regardless of the ruling: the driver's comment cites 7.3.3.1 for the opposite of what it says

At the path-2 branch:

```spin2
' Path 0 (full success) and Path 2 (clean rejection per SD spec
' section 7.3.3.1) require the $FD stop transmission token.
```

**7.3.3.1 is the section that requires CMD12.** It is the one passage in the specification that
addresses this exact case, and the comment names it as the authority for doing the other thing. A
second `failure_path := 2` comment says *"clean rejection; per spec, $FD is the required next
move"*, with no section named.

This is a documentation defect and it is fixed either way the behaviour is ruled. It is not on the
punch list as user-affecting — no shipped behaviour is wrong because of it — but it actively
misleads the next person to audit this path, which is how the original audit came to treat the
question as settled.

### What is at risk if we keep `$FD`

A card implementing 7.3.3.1 literally may not treat `$FD` as terminating a CMD25 whose last block
was rejected. The driver then runs `waitBusyComplete()` and CMD13 against a card still in
receive-data state. `sectors_written` is already forced to 0 on this path, so no *count* is
mis-reported; the exposure is bus desynchronisation carried into the next operation — the same
shape as R2, which C9 has just fixed on the read side.

**No card in the catalog is known to do this.** The path requires a rejected block inside a
multi-block write, which nothing in the regression suite currently produces.

---

## B. CMD6 switch-status CRC — the spec says power cycle, we retry twice

### What the spec says

**§4.3.10, Switch Function Command (`:8778`):**

> If CRC error occurs on the status data, the host **should** issue a power cycle.

**§7.2.13 (`:27824-27827`)** carries §4.3.10 into SPI mode with exactly two exceptions:

> Same as for SD mode with two exceptions:
>  The command is valid under the "not idle state".
>  The switching period is within 8 clocks after the end bit of the R1 response of CMD0.

Neither exception is the CRC rule, so it applies in SPI.

⛔ **CORRECTION 2 — the audit cited `:13148` for this. That line is a table row for
`COM_CRC_ERROR`, not the obligation.** The text is at `:8778`.

⛔ **CORRECTION 3 — it is "should", not "shall".** The audit called it *"the strongest host-side
CRC obligation in the document"*. It is the **only** place the specification prescribes a host-side
recovery action for a CRC error, which is a real distinction and worth keeping — but it is
advisory, and that materially changes how much divergence costs us.

### What the driver does

The CMD6 switch status goes through `fetchDataRegister()`, which retries `MAX_REG_CRC_ATTEMPTS`
(= 2) times and then reports `E_CRC_ERROR` — an ordinary error code, indistinguishable at the API
from any other CRC failure.

**A power cycle is not an action this driver can perform.** It has no control over card power. So
the divergence cannot be closed by doing what the spec says; the only question is what we do
instead, and whether we say so.

---

## The lesser items, and their status after C6-C9

| item | status |
|---|---|
| **D5** — no truncated-response handling | **OPEN.** `:28894-28896`: a multi-byte response collapses to R1 alone on a CRC error. In SPI the consequence is **misclassification, not desync** — the host clocks and reads `$FF` filler — so an SDHC card can read as Ver 1.x with HCS cleared. Bounded and real. |
| **D7** — `CC_CRC_SUPPORTED` survives `CRCP_NO_RESTORE` | ✅ **FIXED** in C9 (`25db225`), together with its `CC_CMD23_SUPPORTED` sibling. Both published capability bits now follow the state they mirror. |
| **D9** — write-path token decoding is inconsistent | **OPEN and confirmed.** `writeSectors` collapses `$0B` and `$0D` into one `(resp & $0F) <> DATA_ACCEPTED` branch, where `writeSector` distinguishes them and now, since C9, treats `$0D` differently. The two paths disagree about a distinction the spec draws. |
| **R6** — ACMD22 absent, well-written count discarded | **OPEN, and stronger than recorded.** 7.2.4 says the host **shall** use ACMD22 after a Write Error — a *shall*, not a *may*, and the SPI chapter's own general section says it. `writeSectors` sets `sectors_written := 0` on path 2, discarding the count the spec tells us to go and fetch. Consequence: a retry rewrites blocks the card already programmed. Harmless for idempotent data, wrong for any caller reasoning about progress. |

---

## Recommendation summary

Both rulings are Stephen's. The container's view, stated so the questions are answerable rather
than open-ended:

- **A:** adopt CMD12 on the error path. Reading 2 is better supported than reading 1 once Table 7-4
  note 2 is set aside, and the driver already treats paths 1 and 3 as "do not send `$FD` into an
  uncertain state" — path 2 is the same argument one step weaker. **Fix the miscited comment
  regardless of the ruling.**
- **B:** record the divergence deliberately and escalate the error distinctly, rather than
  pretending to comply. We cannot power-cycle; a distinct code lets a caller that *can* do so.
