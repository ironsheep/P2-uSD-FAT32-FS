"""For every inline ORG..END block in the driver, find its enclosing PUB/PRI, lay out the method's
longs (params, then results, then locals; arrays and BYTE/WORD-typed locals counted by size), and report
the long index of every symbol the block references. Index >= 16 is outside $1E0..$1EF."""
import re, sys
src = open(sys.argv[1]).read().split('\n')

def layout(decl):
    # PUB name(p1, p2) : r1, r2 | l1, l2[4], BYTE b, WORD w[3]
    m = re.match(r'\s*(PUB|PRI)\s+\w+\s*\(([^)]*)\)\s*(?::\s*([^|\']*))?(?:\|\s*([^\']*))?', decl, re.I)
    if not m:
        return None
    out, idx = {}, 0
    def add(items, is_local):
        nonlocal idx
        for it in [x.strip() for x in (items or '').split(',') if x.strip()]:
            size_bytes, name = 4, it
            tm = re.match(r'(BYTE|WORD|LONG)\s+(.*)', it, re.I)
            if tm:
                size_bytes = {'BYTE': 1, 'WORD': 2, 'LONG': 4}[tm.group(1).upper()]
                name = tm.group(2).strip()
            am = re.match(r'(\w+)\s*\[\s*(\w+)\s*\]', name)
            count = 1
            if am:
                name = am.group(1)
                try: count = int(am.group(2))
                except ValueError: count = None
            out[name.lower()] = (idx, size_bytes, count)
            if count is None:
                idx += 1000; continue      # unknown array size -> flag
            idx += max(1, (size_bytes * count + 3) // 4)
    add(m.group(2), False); add(m.group(3), False); add(m.group(4), True)
    return out

i, n = 0, len(src)
while i < n:
    line = src[i]
    if re.match(r'^\s*ORG(\s|$)', line) and not line.strip().startswith("'"):
        j = i
        while j >= 0 and not re.match(r'^(PUB|PRI)\s', src[j], re.I):
            j -= 1
        decl = src[j]
        k = j + 1
        while decl.rstrip().endswith('...'):
            decl = decl.rstrip()[:-3] + src[k]; k += 1
        lay = layout(decl)
        start = i
        i += 1
        refs = set()
        while i < n and not re.match(r'^\s*END(\s|$)', src[i]):
            code = src[i].split("'")[0]
            for tok in re.findall(r'[A-Za-z_]\w*', code):
                if lay and tok.lower() in lay:
                    refs.add(tok.lower())
            i += 1
        worst = max((lay[r][0] for r in refs), default=-1) if lay else None
        flag = '  <-- OUTSIDE $1E0..$1EF' if worst is not None and worst >= 16 else ''
        print(f"block @{start+1} in {decl.split('(')[0].strip()}: refs {sorted(refs)} max long index {worst}{flag}")
        if lay and worst is not None and worst >= 16:
            for r in sorted(refs):
                print('     ', r, lay[r])
    i += 1
