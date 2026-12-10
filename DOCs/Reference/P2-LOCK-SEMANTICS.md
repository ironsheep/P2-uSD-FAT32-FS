# P2 Lock Semantics — state versus allocation

**Why a stopped cog's lock comes free, why it is not `COGSTOP` that does it, and why the lock
number is leaked even though the lock is not.**

---

## Provenance

⭐ **Source: a P2 silicon study reading the hub RTL.** The RTL line references are the study's.

⛔ **This SUPERSEDES the older explanation of the mechanism** — not the observation. The
measured result (a held lock, the driver's former `api_lock`, reads FREE immediately after the owner cog is stopped, 3/3)
stands unchanged. What was wrong in the older explanation was the *mechanism* attached to it.
See §4.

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
arbitrarily later, in unrelated code, as a failed `LOCKNEW`.

⛔ **A failed `LOCKNEW` does not return `-1`. It returns a value with bit 31 set.** The Spin2
interpreter runs `locknew x wc` and then `bitc x,#31` (`Spin2_interpreter.spin2`, the `pushv`
group), so the result is negative and its bits 3:0 name some lock, which another owner holds:
in a `-d` build, the debugger's lock 15. COGINIT and COGSPIN report failure the same way
(`coginit x,y wc`, then `bitc x,#31`). **Test the sign (`< 0`), never `== -1`.** A `== -1` test
misses every failure and goes on to LOCKTRY, LOCKREL and LOCKRET a lock it does not own. This
driver's `start()` did exactly that until 2026-11-08, and its `stop()` then returned the
debugger's lock 15 to the pool, which hung every later `debug()` on every cog.

⛔ **And a failed `LOCKNEW` is easy to degrade into silence.** The idiom
`if lock <> -1 : locktry(lock)` turns lock exhaustion into **serialization quietly switched
off** rather than an error, once the failure has been mapped to `-1`. That is a
data-correctness failure wearing a null check.

---

## 4 · What this means for the driver

The measured observation is right, and the mechanism "`COGSTOP` releases a held lock" is wrong.

**Observation, unchanged:** a held `api_lock` (the driver's single lock before v2.0.0) read FREE
immediately after the owner cog was stopped (measured 3/3 by the lock-orphan probe, retired with the
single lock; it is in the repository history). The queue-primitives probe
(`diagnostic-tests/SD_queue_primitives_probe`) measured it again as its COGSTOP control, and measured
the same for a `COGINIT` over a running holder: the lock reads free at the first read after the
restart.

**How the driver uses this now.** The driver holds two locks per session, both allocated by
`start()` and both returned with `LOCKRET` when the session is over, on every path (`returnPair()`
in `src/micro_sd_fat32_fs.spin2`, whose header restates §2):

- the **queue lock**, held only for the few statements that change the arrival queue, never across
  a command or a wait;
- the **alive lock**, taken by the worker as its first act and released (`LOCKREL`, never
  `LOCKRET`) as its last. It reads held exactly while a worker runs, so a waiting cog reads it
  (from a cog that never holds it, rule 5) to learn that the worker is gone, whatever stopped it:
  this is the observation above, put to work.

So the driver follows rule 1: whenever `stop()` returns after the driver has stopped, both numbers
have been returned, and after a worker stopped some other way the next `stop()` or `start()` returns
them.

**The mechanism:**

- ⛔ **"`COGSTOP` releases a held lock" is the wrong mechanism.** Nothing released it. The
  ownership condition stopped holding because the owner's enable dropped, and it would do the
  same for **any** cause that drops a cog's enable — `COGSTOP` is merely the cause that was tested.
- ⭐ **The state half is only half of it.** The allocation half — the leak — has an unbounded
  failure mode.
- ⭐⭐ **The measured evidence already contains Consequence A.** The driver comment records the
  raw `LOCKCHK` values:
  `api_lock WHILE the victim held it: HELD by cog 2 (raw $8000_0002)` /
  `api_lock immediately after cogstop: FREE (raw $0000_0002)`.
  **The owner field still reads 2 after the state cleared.** That is a stale `lock_cog` on a
  free lock.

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
3. ⛔ **Treat a failed `LOCKNEW` (a negative result, never only `-1`) as a hard error**, never
   as a reason to skip locking.
4. **Do not trust `LOCKCHK`'s owner field on a free lock.** It is stale by construction.
5. ⛔ **Never call `LOCKCHK` from the cog that holds the lock.** The Spin2 interpreter runs
   `LOCKCHK(lock)` as `lockrel x wc` (`Spin2_interpreter.spin2`, the `lockchk_` entry), and
   `LOCKREL` releases a lock its caller holds. It reads the lock without changing it only when
   called from any other cog.

---

*Cross-reference: `P2-INTER-COG-CHANNELS.md` (the lock row this explains).*
