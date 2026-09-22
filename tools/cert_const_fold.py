#!/usr/bin/env python3
"""Certify PNut-TS constant folding of comparison operators.

For every (a, op, b) case, three contexts are compiled and the folded result read
straight out of the binary:
  CON    - `Cn = a op b` in a CON block, emitted as `LONG Cn` in DAT
  DAT    - `LONG a op b` inline in DAT
  METHOD - `if a op b` guarding pinlow(57) in its own PUB; the first bytecode after
           the method's header byte is A0 (push -1: folded TRUE) or A1 (push 0: folded
           FALSE). Anything else means the guard was not folded, and is reported.
Each is compared with the true 32-bit semantics (signed for < <= == <> >= >,
unsigned for +< +<= +> +>=). TRUE is -1.

usage: cert_const_fold.py <compiler> <set: registered|extended> <workdir>
  e.g. tools/cert_const_fold.py pnut-ts extended /tmp/foldcert

Exit status: 0 = PASS, 1 = FAIL, 2 = REFUSED (compile failed, the binary did not parse, or
the live control below did not read back).

NEGATIVE LIMBS.
 (1) LIVE, every run -- CANARIES. Beside the real cases the program carries rows whose value
     involves NO comparison: plain literals -1 and 0, alternating, in all three contexts. They
     must read back exactly, in both polarities, or the run is REFUSED. This proves the reader
     can see TRUE and FALSE in each context, independently of whether the compiler folds
     comparisons correctly -- so a buggy compiler still gets a FAIL, not a refusal.
 (2) HISTORICAL -- the defect itself. PNut-TS v1.55.5 FAILED with exactly 12 wrong per context
     on `registered` and 48 on `extended`, all `>` or `>=` (measured 2026-09-19, the day the
     container's v1.55.5 was replaced by v1.55.8). Re-run against a v1.55.5 binary if one is
     at hand; a harness that passes v1.55.5 is not measuring folding.
History: DOCs/Analysis/PNUT-TS-CONSTANT-FOLD-GT-2026-09-12.md.
"""
import struct, subprocess, sys, os

NEGX, POSX = -2147483648, 2147483647

def u32(v): return v & 0xFFFFFFFF
def s32(v):
    v &= 0xFFFFFFFF
    return v - (1 << 32) if v & 0x80000000 else v

OPS = {
    '<':   lambda a, b: s32(a) <  s32(b),
    '<=':  lambda a, b: s32(a) <= s32(b),
    '==':  lambda a, b: u32(a) == u32(b),
    '<>':  lambda a, b: u32(a) != u32(b),
    '>=':  lambda a, b: s32(a) >= s32(b),
    '>':   lambda a, b: s32(a) >  s32(b),
    '+<':  lambda a, b: u32(a) <  u32(b),
    '+<=': lambda a, b: u32(a) <= u32(b),
    '+>':  lambda a, b: u32(a) >  u32(b),
    '+>=': lambda a, b: u32(a) >= u32(b),
}
CANARIES = [-1, 0, 0, -1, -1, 0, -1, 0]     # literals only: no comparison is folded

def lit(v):
    return {NEGX: 'NEGX', POSX: 'POSX'}.get(v, str(v))

def cases(which):
    if which == 'registered':        # the 2026-09-12 table: 4 x 3 x 8 = 96
        A, B = [-1, 0, 1, -5], [0, -1, 3]
        ops = ['>=', '>', '<=', '<', '==', '<>', '+>=', '+<']
    elif which == 'extended':        # every comparison, boundary operands
        A = B = [-5, -1, 0, 1, 3, NEGX, POSX]
        ops = list(OPS)
    else:
        print(f'unknown set {which!r}'); sys.exit(2)
    return [(a, op, b) for op in ops for a in A for b in B]

def build(rows):
    """rows: list of (expression text, expected value)."""
    con = ['CON', '  _CLKFREQ = 350_000_000']
    con += [f'  C{i} = {e}' for i, (e, _) in enumerate(rows)]
    pubs = []
    for i, (e, _) in enumerate(rows):
        pubs += [f'PUB m{i}()', f'  if {e}', '    pinlow(57)', '']
    dat = ['DAT', 'mark    LONG $DEADBEEF']
    dat += [f'        LONG C{i}' for i in range(len(rows))]
    dat += ['mark2   LONG $CAFEF00D']
    dat += [f'        LONG {e}' for (e, _) in rows]
    return '\n'.join(con + [''] + pubs + dat) + '\n'

def main():
    if len(sys.argv) != 4:
        print(__doc__); sys.exit(2)
    comp, which, wd = sys.argv[1], sys.argv[2], sys.argv[3]
    cs = cases(which)
    rows = [(f'{lit(a)} {op} {lit(b)}', -1 if OPS[op](a, b) else 0) for (a, op, b) in cs]
    rows += [(str(v), v) for v in CANARIES]
    n, ncase = len(rows), len(cs)
    os.makedirs(wd, exist_ok=True)
    src = os.path.join(wd, 'foldt.spin2')
    open(src, 'w').write(build(rows))
    binf = os.path.join(wd, 'foldt.bin')
    if os.path.exists(binf): os.remove(binf)
    r = subprocess.run([comp, 'foldt.spin2'], cwd=wd, capture_output=True, text=True)
    ver = subprocess.run([comp, '--version'], capture_output=True, text=True).stdout.strip()
    if r.returncode != 0 or not os.path.exists(binf):
        print(f'{ver}: COMPILE FAILED rc={r.returncode}\n{r.stdout}{r.stderr}'); sys.exit(2)
    b = open(binf, 'rb').read()
    m1 = b.find(struct.pack('<I', 0xDEADBEEF)); m2 = b.find(struct.pack('<I', 0xCAFEF00D))
    if m1 < 0 or m2 < 0 or m2 != m1 + 4 + 4 * n:
        print(f'{ver}: MARKERS NOT FOUND / table size mismatch (m1={m1} m2={m2}) -- REFUSED'); sys.exit(2)
    # The .bin carries the interpreter ahead of the object. The object image is the method
    # table (n PUB longs + one end long), then DAT -- so DAT's first long fixes the base.
    base = m1 - 4 * (n + 1)
    moffs = [base + (struct.unpack_from('<I', b, base + 4 * i)[0] & 0xFFFFF) for i in range(n)]
    if any(not (0 <= o < len(b) - 1) for o in moffs) or b[moffs[0]] != 0x00:
        print(f'{ver}: METHOD TABLE DOES NOT PARSE (base={base}) -- REFUSED'); sys.exit(2)
    read = {
        'CON':    [s32(struct.unpack_from('<I', b, m1 + 4 + 4 * i)[0]) for i in range(n)],
        'DAT':    [s32(struct.unpack_from('<I', b, m2 + 4 + 4 * i)[0]) for i in range(n)],
        'METHOD': [{0xA0: -1, 0xA1: 0}.get(b[o + 1], f'byte ${b[o + 1]:02X}') for o in moffs],
    }
    print(f'{ver}  set={which}  cases={ncase}  contexts=3  checks={3 * ncase}')

    # LIVE CONTROL: every canary must read back as the literal it is, in every context.
    bad = [(ctx, rows[i][0], read[ctx][i]) for ctx in read for i in range(ncase, n)
           if read[ctx][i] != rows[i][1]]
    print(f'  LIVE CONTROL: {3 * len(CANARIES) - len(bad)} of {3 * len(CANARIES)} canaries '
          f'(literal -1 and 0, all three contexts) read back exactly')
    if bad:
        for ctx, e, got in bad: print(f'           {ctx}: literal {e} read as {got}')
        print('  VERDICT: REFUSED -- the reader cannot be trusted'); sys.exit(2)

    total = 0
    for ctx in ('CON', 'DAT', 'METHOD'):
        w = [i for i in range(ncase) if read[ctx][i] != rows[i][1]]
        total += len(w)
        print(f'  {ctx:<6} wrong: {len(w)}')
        for i in w:
            got = read[ctx][i]
            shown = got if isinstance(got, str) else ('TRUE' if got else 'FALSE')
            print(f'           {rows[i][0]}  folded {shown}  correct {"TRUE" if rows[i][1] else "FALSE"}')
    print(f'  VERDICT: {"PASS" if total == 0 else "FAIL"} ({total} discrepancies)')
    sys.exit(0 if total == 0 else 1)

main()
