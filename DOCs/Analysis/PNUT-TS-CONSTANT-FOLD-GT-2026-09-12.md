# pnut-ts folds constant `>` and `>=` as unsigned

**2026-09-12 · container-side · pnut-ts v1.55.5 (Build date 8/30/2026) · measured, not inferred**

> ✅ **FIXED IN v1.55.8 — CERTIFIED 2026-09-19** (see *Certification* at the end). v1.55.8 folds every
> comparison correctly in CON blocks, DAT expressions and method bodies: 1,470 of 1,470 checks. The
> same harness reproduces this document's 12 failures exactly on v1.55.5. **The container runs
> v1.55.8 from 2026-09-19**: the release zip was unpacked over v1.55.5, matching what a devcontainer
> rebuild bakes. The rule below applies only to a machine still on an older compiler.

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

## Certification of the fix — v1.55.8, 2026-09-19

v1.55.8's changelog (2026-09-17) states: *"Constant expressions comparing a negative number with `>`
or `>=` fold as signed compares, as PNut does — `-1 > 0` folded to true."* Measured, not taken from
the changelog, with `tools/cert_const_fold.py`. The harness compiles each case in **three contexts**
and reads the folded result straight out of the `.bin`:

| context | source form | read from |
|---|---|---|
| CON | `Cn = a op b`, emitted as `LONG Cn` | the DAT table after a `$DEADBEEF` marker |
| DAT | `LONG a op b` | the DAT table after a `$CAFEF00D` marker |
| METHOD | `if a op b` guarding `pinlow(57)`, one `PUB` per case | the method's first bytecode: `A0` = folded TRUE, `A1` = folded FALSE, anything else = not folded (reported) |

Each result is checked against true 32-bit semantics: signed for `<` `<=` `==` `<>` `>=` `>`, unsigned
for `+<` `+<=` `+>` `+>=`, with TRUE = -1.

| set | cases | checks | v1.55.5 | v1.55.8 |
|---|---|---|---|---|
| **registered**: this document's table, `{-1,0,1,-5} × {0,-1,3}` × 8 operators | 96 | 288 | ⛔ FAIL: **12 wrong per context**, exactly the 12 above, in CON, DAT *and* METHOD | ✅ **PASS, 0 wrong** |
| **extended**: `{-5,-1,0,1,3,NEGX,POSX}²` × all 10 comparison operators | 490 | 1,470 | ⛔ FAIL: 48 wrong per context, **all 144 of them `>` or `>=`** (72 each) | ✅ **PASS, 0 wrong** |

⭐ **The negative limb fired first.** The harness reproduces the defect on v1.55.5 exactly as registered.
It also shows that DAT expressions were affected, which this document had not tested. Every other
operator, including the unsigned `+` forms, folds correctly on both versions, so the defect was only
ever `>`/`>=`.

**The regression's own shape**, a CON symbol in a method guard (`HEARTBEAT_PIN = -1`,
`if HEARTBEAT_PIN >= 0 : pinlow(HEARTBEAT_PIN)`), from `pnut-ts -l`:

| compiler | method body | meaning |
|---|---|---|
| v1.55.5 | `A0 13 03 A0 35` | push TRUE, jump-if-zero not taken, `pinlow(-1)`: the bytes of §*What it did* |
| v1.55.8 | `A1 13 03 A0 35` | push FALSE, the jump is taken, and `pinlow` is skipped |

**Scope.** Comparison operators only; constant `<=>`, float comparisons and other operators were not in
the table. v1.55.8 was run from its release zip (`.devcontainer/pnut-ts-linux-arm64-015508.zip`).

**Live control.** The harness also compiles canary rows (plain literals `-1` and `0`, no comparison)
in all three contexts, and refuses to give a verdict unless all 24 read back exactly. So it no longer
needs an old compiler to prove it can see TRUE and FALSE. With a deliberately broken reader, it
refused (exit 2), as it should.

**Adoption, 2026-09-19.** v1.55.8 was installed over v1.55.5 in the container (old binary kept at
`/opt/pnut-ts-1.55.5/` until the next rebuild). Checked against its breaking changes:
- the tree has no `#if`/`#elseif` and no `-D SYM=value`;
- every flag the tools pass to `pnut-ts` is one v1.55.8 accepts (unknown options now abort);
- `run_test.sh`'s numeric version gate reads v1.55.8 correctly;
- `tools/check_single_driver.sh` was **rewritten for the new `.map`**: it parses the `MEMORY LAYOUT`
  Images table and the `OBJECT TREE`. It now runs a live self-test every run, in which a two-declaration
  merge fixture must parse as 1 image and a fork fixture as 2. It refuses (exit 2) on any other
  format, as it does on v1.55.5. On v1.55.8 all five roots link exactly one driver.
