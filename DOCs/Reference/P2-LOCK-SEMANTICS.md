# P2 Lock Semantics — state versus allocation

**Why a stopped cog's lock comes free, why it is not `COGSTOP` that does it, and why the lock
number is leaked even though the lock is not.**

---

## Provenance

⭐ **Author: Stephen, 2026-09-08**, from a new P2 silicon study reading the hub RTL. Recorded
as given; the RTL line references are his.

⛔ **This SUPERSEDES this project's own prior explanation** — not its observation. Our measured
result (a held `api_lock` reads FREE immediately after the owner cog is stopped, 3/3 on
2026-08-31) stands unchanged. What was wrong was the *mechanism* we attached to it. See §4.

---

## 1 · The hardware

A lock's clear condition (`hub.sv:684-687`) is three terms OR'd together:

```systemverilog
lock_clr[i] = lock_rel && sys_d[3:0]==i && lock_cog[i]==cogid_r   // the owner released it
            || !lock_ena[i]                                        // ..or the owner cog is inactive
            || !lock_e[i]                                          // ..or the lock is unallocated
```

and `lock_ena[i] = cog_ena[lock_cog[i]]` (`hub.sv:670`) — the enable of whichever cog currently
owns it. The source's own comment on that middle term reads *"or owner cog is inactive (if lock
set, clears on next clock)"*.

⭐ **So the lock is not released by `COGSTOP`.** The ownership condition simply **stops holding,
continuously and in hardware**, the moment that cog's enable drops — **for any reason, not just
`COGSTOP`**. It clears on the next clock.

---

## 2 · ⭐⭐ Two different things, and only one of them is released

This is the distinction the whole page exists for.

| | What it is | What clears it |
|---|---|---|
| **Lock state** (held / free) | Whether anyone currently holds the lock | `LOCKREL` by the owner, **or the owner cog's enable dropping**, or the lock being unallocated — continuously, in hardware |
| **Lock allocation** (`lock_e`) | The `LOCKNEW` inventory — whether the lock number is issued | ⛔ **Only `LOCKNEW` and `LOCKRET`** (`hub.sv:658-660`) |

**Stopping a cog does not touch the allocation.**

> ⛔⛔ **`COGSTOP` frees the lock, but leaks the lock number.**
>
> A cog that `LOCKNEW`s and is then stopped leaves that lock **permanently allocated** — nobody
> else can be *issued* it, though anybody can now *take* it. **Sixteen of those and `LOCKNEW`
> returns nothing forever.**

---

## 3 · The two consequences, stated separately because they fail differently

⚠ **Consequence A — a free lock with a stale owner.** Because the clear is a standing condition
rather than an event, `lock_cog[i]` is **not** updated when the state falls away. A "who owns
this?" reading therefore returns a plausible cog id for a lock nobody holds. This is the
`lock_cog` staleness noted in `P2-INTER-COG-CHANNELS.md`; §1 is its mechanism.

⚠ **Consequence B — a leaked allocation that fails far from its cause.** The leak is silent and
cumulative. It does not fail at the leaking call; it fails at the **seventeenth** `LOCKNEW`,
arbitrarily later, in unrelated code, as a `-1` return.

⛔ **And a `-1` from `LOCKNEW` is easy to degrade into silence.** The idiom
`if lock <> -1 : locktry(lock)` turns lock exhaustion into **serialization quietly switched
off** rather than an error. That is a data-correctness failure wearing a null check.

---

## 4 · What this corrects in this project

Our observation was right and our explanation was wrong.

**Still true, unchanged:** a held `api_lock` reads FREE immediately after the owner cog is
stopped. Measured 2026-08-31, 3/3, recorded at `src/micro_sd_fat32_fs.spin2:6089-6108`.

**Now corrected:**

- ⛔ **"`COGSTOP` releases a held lock" is the wrong mechanism.** Nothing released it. The
  ownership condition stopped holding because the owner's enable dropped, and it would do the
  same for **any** cause that drops a cog's enable — `COGSTOP` is merely the one we tested.
- ⭐ **We were only ever looking at half of it.** The allocation half — the leak — was never
  measured, never suspected, and is the half with an unbounded failure mode.
- ⭐⭐ **Our own captured evidence already contained Consequence A and nobody read it.** The
  driver comment records the raw `LOCKCHK` values:
  `api_lock WHILE the victim held it: HELD by cog 2 (raw $8000_0002)` /
  `api_lock immediately after cogstop: FREE (raw $0000_0002)`.
  **The owner field still reads 2 after the state cleared.** That is a stale `lock_cog` on a
  free lock, measured by us on 2026-08-31, sitting in a source comment unremarked.

⚠ **The published `COGSTOP` page remains wrong in the direction that matters for design.**
`p2kbSpin2Cogstop` states "Locks owned by cog are NOT released" and advises releasing locks
before stopping. The advice is right; the stated reason is not. **Do the `LOCKRET` anyway** —
per §2 it is the *only* thing that reclaims the number.

---

## 5 · The rule to code by

1. **Always `LOCKRET` a lock you `LOCKNEW`ed**, including on every error and shutdown path.
   Nothing else returns the number, and a stopped cog returns nothing.
2. **Never allocate in a method that can be called twice** without guarding on the existing
   handle — `if lock == -1 : lock := locknew()`. A second allocation overwrites the handle and
   leaks the first number irrecoverably.
3. ⛔ **Treat `LOCKNEW` returning `-1` as a hard error**, never as a reason to skip locking.
4. **Do not trust `LOCKCHK`'s owner field on a free lock.** It is stale by construction.

---

*Recorded 2026-09-08. Cross-references: `P2-INTER-COG-CHANNELS.md` (the lock row this explains),
`../Plans/ext-agents/P2-DEVELOPMENT-TECHNIQUES.md` §7.1 (the entry this supersedes).*
