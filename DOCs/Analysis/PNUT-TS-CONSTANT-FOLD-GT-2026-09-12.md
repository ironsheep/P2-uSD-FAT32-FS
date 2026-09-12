# pnut-ts folds constant `>` and `>=` as unsigned

**2026-09-12 · container-side · pnut-ts v1.55.5 (Build date 8/30/2026) · measured, not inferred**

When both operands of `>` or `>=` are compile-time constants and one is negative, pnut-ts
v1.55.5 folds the comparison as if the operands were unsigned. Every other comparison and
arithmetic fold tested is signed and correct, and a comparison with a runtime operand compiles
to a real signed compare.

## Minimal reproduction

```spin2
CON
  _CLKFREQ = 350_000_000
  HP = -1
PUB go()
  if HP >= 0
    pinlow(57)
```

`pnut-ts -l` emits `A0 13 04 42 39 35` for the method body: push **-1 (TRUE)**, jump-if-zero
(not taken), push 57, `PINLOW`. The control `if HP < 0` emits the same bytes — correct — so
`-1 >= 0` and `-1 < 0` both fold TRUE. A plainly false fold (`if 0 >= 1`) emits `A1 13 04 …`
(push 0), and the same guard on a runtime local emits `E1 A1 72 13 03 …`, a real compare.

In a CON block the same happens: `C_GE = -1 >= 0` and `C_GT = -1 > 0` are both `$FFFF_FFFF`.

## Truth table — 96 cases, only the wrong ones

Operands `{-1, 0, 1, -5} × {0, -1, 3}` for `>=` `>` `<=` `<` `==` `<>` `+>=` `+<`:

| expression | folded | signed answer |
|---|---|---|
| `-1 >= 0`, `-1 >= 3`, `-5 >= 0`, `-5 >= 3` | TRUE | FALSE |
| `-1 > 0`, `-1 > 3`, `-5 > 0`, `-5 > 3` | TRUE | FALSE |
| `0 >= -1`, `1 >= -1` | FALSE | TRUE |
| `0 > -1`, `1 > -1` | FALSE | TRUE |

Folded correctly: `<`, `<=`, `==`, `<>`, and the unsigned `+>=`, `+<`; also `<=>`, `#>`, `<#`,
signed `/` and `//`, `SAR`, `>>`, `ABS`, negation.

## What it did in this tree

`src/regression-tests/isp_rt_utilities.spin2` guarded a disabled heartbeat with
`if HEARTBEAT_PIN >= 0` and `HEARTBEAT_PIN = -1`. The guard compiled TRUE, so the suite observer
on cog 0 ran `pinlow(-1)` — a pin field, base 63 plus 31 more, wrapping within P32..P63 — then
`pintoggle(-1)` every 250 ms and `pinfloat(-1)` on exit. That made the SD socket's MISO an output
from cog 0 during every launched-cog suite, which is the mount regression of 2026-09-04..12
(`MOUNT-ROOT-CAUSE-2026-09-12.md` §13). The bytecode is present in every such binary built on
2026-09-12.

Tree sweep, 2026-09-12: those three guards were the only constant `>`/`>=` comparisons with a
negative operand in `src/` or `diagnostic-tests/`. The driver has none.

## Disposition

- This tree: the heartbeat is removed, not re-guarded.
- ⚠ **The compiler defect is not ours to file.** pnut-ts is Iron Sheep's; whether and where it is
  reported is Stephen's call. This document is the repro.
