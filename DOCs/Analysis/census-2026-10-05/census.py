#!/usr/bin/env python3
"""Mechanical symptom census over tools/logs. Read-only on the repo; writes only next to itself."""
import os, re, sys, glob, bisect
from collections import defaultdict, Counter, deque
from datetime import datetime, timedelta

LOGS = '/workspaces/P2-uSD-FAT32-FS/tools/logs'
OUT = os.path.dirname(os.path.abspath(__file__))
CUTOFF = '260912'

ANSI = re.compile(r'\x1b\[[0-9;]*[A-Za-z]')
LINE_RE = re.compile(r'^\[(\d{4}-\d\d-\d\dT[\d:.]+)\] (.*)$', re.S)
COG_RE = re.compile(r'^(Cog\d)\s+(.*)$', re.S)
FNAME_RE = re.compile(r'^(?P<suite>.+)_(?P<d>\d{6})-(?P<t>\d{6})\.log$')
TEST_RE = re.compile(r'\* Test #(\d+):\s*(.*)$')
GROUP_RE = re.compile(r'\* Test Group:\s*(.*)$')
INIT_RE = re.compile(r'INIT (\$[0-9A-Fa-f_]+) (\$[0-9A-Fa-f_]+) (\w+)')
SN_RE = re.compile(r'SN:(\$[0-9A-Fa-f_]+)')
IMPOSS_RE = re.compile(r'4_294_967_295|\b4294967295\b')
OBSERVER = ('SUITE STACK', 'MAILBOX:', 'WORKER:')

def ts_to_dt(s):
    try:
        return datetime.strptime(s[:23], '%Y-%m-%dT%H:%M:%S.%f')
    except Exception:
        try:
            return datetime.strptime(s[:19], '%Y-%m-%dT%H:%M:%S')
        except Exception:
            return None

def name_dt(d, t):
    try:
        return datetime.strptime(d + t, '%y%m%d%H%M%S')
    except Exception:
        return None

def read_text(path):
    with open(path, 'rb') as f:
        b = f.read()
    return b.decode('utf-8', errors='replace')

# ------------------------------------------------------------------ sweeps
sweeps = []   # dicts
for p in sorted(glob.glob(os.path.join(LOGS, 'sweep_26*.txt'))):
    m = re.match(r'sweep_(\d{6})-(\d{6})\.txt$', os.path.basename(p))
    if not m or m.group(1) < CUTOFF:
        continue
    txt = ANSI.sub('', read_text(p))
    lines = txt.split('\n')
    sw = dict(path=p, id=m.group(1) + '-' + m.group(2), start=name_dt(m.group(1), m.group(2)),
              tree='', source='', sns=[], arms=[], failed=[], card_label='', rows={}, total=None,
              reform=None, invocation='', phase_issues=[], compile_line='', lines=len(lines), has_results=False)
    in_banner = True
    for i, l in enumerate(lines, 1):
        s = l.strip()
        if s.startswith('Tree:') and not sw['tree']:
            sw['tree'] = s[5:].strip()
        elif s.startswith('Source:') and not sw['source']:
            sw['source'] = s[7:].strip().split()[0] if s[7:].strip() else ''
        elif s.startswith('Invocation:'):
            sw['invocation'] = s[11:].strip()
        elif s.startswith('Card:') and not sw['card_label']:
            sw['card_label'] = s[5:].strip()
        if in_banner and re.search(r'(^|\s)-D[A-Za-z_]\w*', s) and 'Phase' not in s:
            sw['arms'].append(s[:160])
        if 'Phase 1:' in s:
            in_banner = False
        for sn in SN_RE.findall(l):
            if sn not in sw['sns']:
                sw['sns'].append(sn)
        mm = re.match(r'^\s*\[\s*\d+/\d+\]\s+(SD_\w+)\s+(\d+) pass,\s+(\d+) fail\s+\[\s*(\d+)s\]', s)
        mr = re.match(r'^(\d+)\s+(SD_\w+)\s+(\d+)\s+(\d+)\s+(\d+)s$', s)
        if mr:
            sw['rows'][mr.group(2)] = (int(mr.group(3)), int(mr.group(4)), int(mr.group(5)))
            sw['has_results'] = True
        mt = re.match(r'^TOTAL\s+(\d+)\s+(\d+)\s+(\d+)s', s)
        if mt:
            sw['total'] = (int(mt.group(1)), int(mt.group(2)), int(mt.group(3)))
        mf = re.match(r'^card reformats \((\d+)\)\s+(\d+)s', s)
        if mf:
            sw['reform'] = int(mf.group(2))
        mfl = re.match(r'^- (SD_\w+)\s+\((.*)\)\s*$', s)
        if mfl:
            sw['failed'].append((mfl.group(1), os.path.basename(mfl.group(2).replace('\\', '/'))))
        if 'Compile results:' in s:
            sw['compile_line'] = s
            mc = re.search(r'(\d+) fail', s)
            if mc and int(mc.group(1)) > 0:
                sw['phase_issues'].append((i, s))
        mp = re.match(r'^\[(card|fsck|reformat|audit)\]\s+(.*)$', s)
        if mp:
            rest = mp.group(2)
            if not re.search(r'\bOK\b|clean|\bpass', rest, re.I) or re.search(r'fail|error|dirty|abort|timeout', rest, re.I):
                sw['phase_issues'].append((i, s))
    sweeps.append(sw)
sweeps.sort(key=lambda x: x['start'])
for k, sw in enumerate(sweeps):
    nxt = sweeps[k + 1]['start'] if k + 1 < len(sweeps) else sw['start'] + timedelta(hours=6)
    if sw['total']:
        est = sw['start'] + timedelta(seconds=sw['total'][2] + (sw['reform'] or 0) + 1500)
        sw['end'] = min(nxt, est)
        sw['end_method'] = 'total+margin'
    else:
        sw['end'] = min(nxt, sw['start'] + timedelta(hours=4))
        sw['end_method'] = 'no-TOTAL(aborted?)'
sweep_starts = [s['start'] for s in sweeps]
exact_map = {}
for sw in sweeps:
    for suite, base in sw['failed']:
        exact_map[base] = sw

# identify logs (card SN) from all dates
ident = []
for p in glob.glob(os.path.join(LOGS, '**', 'SD_card_identify_*.log'), recursive=True):
    m = FNAME_RE.match(os.path.basename(p))
    if not m:
        continue
    txt = ANSI.sub('', read_text(p))
    sn = SN_RE.search(txt)
    if sn:
        ident.append((name_dt(m.group('d'), m.group('t')), sn.group(1), os.path.basename(p)))
ident.sort()
ident_ts = [x[0] for x in ident]

def sweep_for(base, ftime):
    if base in exact_map:
        return exact_map[base], 'exact'
    if ftime is None:
        return None, ''
    k = bisect.bisect_right(sweep_starts, ftime) - 1
    if k >= 0 and ftime <= sweeps[k]['end'] + timedelta(seconds=0):
        return sweeps[k], 'window'
    return None, ''

# ------------------------------------------------------------------ per-log analysis
rows = []
unparsed = []
stats = dict(scanned=0, with_symptoms=0, unreadable=0)
log_info = {}

SHA_RE = re.compile(r'(?i)\b(?:build|source|tree|commit|sha|git|rev)\b[^\n]{0,40}?\b((?=[0-9a-f]*[a-f])(?=[0-9a-f]*\d)[0-9a-f]{7,12})\b')
DARM_RE = re.compile(r'(?<![\w-])-D[A-Z][A-Z0-9_]+(?:=\S+)?')
MOUNT_RE = re.compile(r'(?i)could not initiali[sz]e|(?<!un)mount(?:\(\))? (?:failed|FAILED)|mount failed|(?<!un)mount status=-\d+|(?<!un)mount\(\)\s*(?:returned|=)\s*-\d+|initCardOnly\(?\)?\s*(?:failed|returned -)')
UNMOUNT_RE = re.compile(r'unmount\(\)\s*returned\s*-\d+')

def clean_key(s, n=500):
    s = s.replace('\t', ' ').replace('\r', ' ')
    return s if len(s) <= n else s[:n] + '...[+%d chars]' % (len(s) - n)

def analyse(path, relname):
    base = os.path.basename(path)
    m = FNAME_RE.match(base)
    suite = m.group('suite') if m else base
    ftime = name_dt(m.group('d'), m.group('t')) if m else None
    try:
        txt = read_text(path)
    except Exception as e:
        unparsed.append((relname, 'read error %s' % e))
        stats['unreadable'] += 1
        return
    if not txt.strip():
        unparsed.append((relname, 'empty file'))
        return
    stats['scanned'] += 1
    txt = ANSI.sub('', txt)
    ends_nl = txt.endswith('\n')
    lines = txt.split('\n')
    if lines and lines[-1] == '':
        lines.pop()
    sw, swm = sweep_for(base, ftime)
    # context
    build = 'unknown'
    if sw:
        if sw['source'] or sw['tree']:
            build = (sw['source'] or '?') + ' (tree ' + (sw['tree'].split()[0] if sw['tree'] else '?') + ')'
        else:
            build = 'unknown (sweep banner has no Source/Tree)'
    msha = SHA_RE.search(txt[:200000])
    own_sha = msha.group(1) if msha else ''
    if build == 'unknown' and own_sha:
        build = own_sha + ' (in-log)'
    card = 'unknown'
    card_src = ''
    own_sn = SN_RE.search(txt)
    if own_sn:
        card, card_src = own_sn.group(1), 'in-log'
    elif sw and sw['sns']:
        card, card_src = sw['sns'][0], 'sweep'
        if len(sw['sns']) > 1:
            card = '|'.join(sw['sns'])
    elif ftime is not None and ident:
        k = bisect.bisect_right(ident_ts, ftime) - 1
        if k >= 0 and ftime - ident_ts[k] <= timedelta(hours=12):
            card, card_src = ident[k][1] + '?', 'identify-log:' + ident[k][2]
    arms = sorted(set(DARM_RE.findall(txt[:100000])))
    sweep_id = sw['id'] if sw else 'none'
    first_ts = ''
    for l in lines[:40]:
        mm = LINE_RE.match(l)
        if mm:
            first_ts = mm.group(1)
            break
    def ctx(row):
        row.update(date=row.get('ts') or first_ts or (ftime.isoformat() if ftime else ''), log=relname, sweep=sweep_id,
                   build=build, card=card, suite=suite, arms=','.join(arms), swm=swm, cardsrc=card_src)
        return row
    local = []
    def emit(cls, line_no, key, tag='', test=None, sub='', ts=''):
        t = test if test is not None else cur_test
        local.append(ctx(dict(test=t[0], title=t[1], cls=cls, key=clean_key(key), line=line_no, tag=tag, sub=sub, ts=ts)))

    cur_test = ('-', '')
    cur_group = ''
    cur_sub = ''
    last_value = None
    last_results = None
    meaningful = deque(maxlen=3)
    last_observer_ts = ''
    last_observer_line = 0
    last_meaningful_ts = ''
    last_ts = ''
    last_line_no = 0
    has_end = False
    init_events = []
    last_load_dt = None
    test_hdrs = defaultdict(list)
    test_results = defaultdict(int)
    hdr_seen_res = 0
    cur_hdr_key = None
    sanitized = 0
    collapse = {}   # (cls, normkey) -> row index in local
    cur_hdr_line = 0
    for idx, raw in enumerate(lines, 1):
        l = raw.rstrip('\r')
        mm = LINE_RE.match(l)
        ts = ''
        body = l
        if mm:
            ts = mm.group(1)
            body = mm.group(2)
            last_ts = ts
        mc = COG_RE.match(body)
        cog = ''
        text = body
        if mc:
            cog, text = mc.group(1), mc.group(2)
        stext = text.strip()
        last_line_no = idx
        # header/system
        is_system = body.startswith('[SYSTEM]')
        if idx <= 7 and not mm:
            continue
        if 'END_SESSION' in l and not l.startswith('End Markers'):
            if is_system or cog:
                if 'End marker' in l or cog:
                    has_end = True
        # non printable
        np_ = sum(1 for ch in l if (ord(ch) < 32 and ch != '\t') or ch == '�')
        long_line = len(l) > 5000
        if np_ > 20:
            emit('BINARY-FLOOD', idx, '[nonprint=%d len=%d] %s' % (np_, len(l), l[:200]), 'nonprint-line', ts=ts)
        elif long_line:
            nk = ('BINARY-FLOOD', 'long-line')
            if nk in collapse:
                r = local[collapse[nk]]
                r['rep'] = r.get('rep', 1) + 1; r['lastline'] = idx; r['lastts'] = ts
            else:
                emit('BINARY-FLOOD', idx, '[long line len=%d (first occurrence; max-len not tracked)] %s' % (len(l), l[:200]), 'long-line>5000', ts=ts)
                collapse[nk] = len(local) - 1
        ms = re.search(r'SANITIZED BY run_test\.sh: (\d+)', l)
        if ms:
            sanitized = int(ms.group(1))
            if sanitized > 0:
                emit('BINARY-FLOOD', idx, l.strip(), 'sanitized-footer N=%d' % sanitized, ts=ts)
        # observer / meaningful bookkeeping
        if any(o in stext for o in OBSERVER):
            last_observer_ts, last_observer_line = ts, idx
        elif not is_system and stext and not stext.startswith('GROUP STACK') and not stext.startswith('====') \
                and not stext.startswith('---') and mm:
            meaningful.append((idx, clean_key(l, 260)))
            last_meaningful_ts = ts
        # test tracking
        mt = TEST_RE.search(text)
        if mt and stext.startswith('* Test #'):
            num = int(mt.group(1))
            cur_test = (str(num), mt.group(2).strip())
            cur_sub = ''
            last_value = None
            last_results = None
            test_hdrs[num].append(idx)
            cur_hdr_key = (num, idx)
            test_results[cur_hdr_key] = 0
            cur_hdr_line = idx
        elif stext.startswith('* Test #') or re.match(r'^\*?\s*Test #\d*:?\s*$', stext):
            emit('OTHER', idx, l, 'truncated/corrupt-Test#-line (test col = previous test)', ts=ts)
        mg = GROUP_RE.search(text)
        if mg:
            cur_group = mg.group(1).strip()
        if stext.startswith('Sub-Test:'):
            cur_sub = stext[9:].strip()
        if stext.startswith('Value:'):
            last_value = (idx, stext)
        if stext.startswith('Sub-Test Results:'):
            last_results = (idx, stext)
        # ---- results
        if re.search(r'->\s+Sub-FAIL', text):
            emit('FAIL-VALUE', idx, (last_value[1] if last_value else '(no Value line)') ,
                 'Sub-FAIL', sub=cur_sub, ts=ts)
        elif re.match(r'^->\s+FAIL\b', stext):
            kv = []
            if last_results and idx - last_results[0] <= 2:
                kv.append(last_results[1])
            elif last_value and idx - last_value[0] <= 12:
                kv.append(last_value[1])
            else:
                kv.append('(no results/value line nearby)')
            emit('FAIL-VALUE', idx, ' | '.join(kv), 'TEST-FAIL', sub=cur_sub, ts=ts)
            if cur_hdr_key:
                test_results[cur_hdr_key] += 1
        elif re.match(r'^->\s+pass\s*$', stext):
            if cur_hdr_key:
                test_results[cur_hdr_key] += 1
        # ---- desync
        if 'MAILBOX DESYNC' in l or 'DESYNC DETAIL' in l:
            emit('DESYNC', idx, stext, 'DETAIL' if 'DETAIL' in l else 'MAILBOX-DESYNC', ts=ts)
        else:
            md = re.search(r'desyncs:?\s+(\d[\d_]*)', stext)
            if md:
                v = int(md.group(1).replace('_', ''))
                if v >= 1000:
                    emit('IMPOSSIBLE-VALUE', idx, stext, 'desync-count>=1000', ts=ts)
                elif v > 0:
                    emit('DESYNC', idx, stext, 'desync-counter-nonzero', ts=ts)
        # ---- collapsible classes
        def coll(cls, tag, key):
            nk = (cls, tag, re.sub(r'\d', '#', key))
            if nk in collapse:
                r = local[collapse[nk]]
                r['rep'] = r.get('rep', 1) + 1
                r['lastline'] = idx
                r['lastts'] = ts
            else:
                emit(cls, idx, key, tag, ts=ts)
                collapse[nk] = len(local) - 1
        if '*** WEDGE' in l:
            coll('WEDGE', 'WEDGE', stext)
        if 'waitForWorkers TIMEOUT' in l:
            coll('WEDGE', 'waitForWorkers-TIMEOUT', stext)
        if 'cog=STOPPED' in l:
            coll('STOPPED', 'worker-cog=STOPPED', stext)
        if 'STACK GUARD' in l or 'STACK OVERFLOW' in l:
            coll('GUARD', 'STACK-GUARD/OVERFLOW', stext)
        mg2 = re.search(r'guard=(\w+)', l)
        if mg2 and mg2.group(1).lower() not in ('intact',):
            coll('GUARD', 'guard=' + mg2.group(1), stext)
        # ---- content
        is_title = stext.startswith('* Test') or stext.startswith('Sub-Test:')
        if 'VERDICT' in l:
            emit('CONTENT-MISMATCH', idx, stext, 'VERDICT', ts=ts)
        elif 'SHORT WRITE' in l:
            emit('CONTENT-MISMATCH', idx, stext, 'SHORT-WRITE', ts=ts)
        elif 'VERIFY STOPPED' in l:
            emit('CONTENT-MISMATCH', idx, stext, 'VERIFY-STOPPED', ts=ts)
        elif re.search(r'(?i)mismatch', l) and not is_title and not re.search(r'(?i)mismatch\w*[=: ]+0\b', l) \
                and not re.search(r'(?i)(no|0|zero) mismatch', l):
            emit('CONTENT-MISMATCH', idx, stext, 'mismatch-text', ts=ts)
        # ---- impossible values
        if IMPOSS_RE.search(l) and not stext.startswith('Value:') and not long_line:
            emit('IMPOSSIBLE-VALUE', idx, stext, '4_294_967_295', ts=ts)
        # ---- mount
        if not is_title and MOUNT_RE.search(l) and not stext.startswith('Value:'):
            emit('MOUNT-FAIL', idx, stext, 'mount/init-text (incl. in-test expected negative status)', ts=ts)
        elif not is_title and UNMOUNT_RE.search(l):
            emit('OTHER', idx, stext, 'unmount-returned-negative', ts=ts)
        # ---- system trouble
        if is_system and re.search(r'(?i)\b(fail\w*|abort\w*|disconnect\w*|not found|cannot|error)\b', body) \
                and not body.startswith('[SYSTEM] Starting download') and 'Download completed successfully' not in body:
            emit('OTHER', idx, body, 'SYSTEM-line', ts=ts)
        # ---- INIT
        if 'INIT' in l and cog:
            mi = INIT_RE.search(l)
            if mi and ts:
                dtv = ts_to_dt(ts)
                cn = int(cog[3:])
                init_events.append((dtv, cn, mi.group(1), mi.group(2), mi.group(3), idx, ts))
                if cn == 0 and mi.group(3) == 'load':
                    last_load_dt = dtv
    # ---- after loop
    if not has_end:
        obs_cont = 'n/a'
        if last_observer_line:
            obs_cont = ('observer lines continued to end (last %s, line %d of %d)' % (last_observer_ts, last_observer_line, last_line_no)
                        if last_observer_ts >= last_meaningful_ts and last_observer_line >= last_line_no - 6
                        else 'observer lines STOPPED before end (last %s line %d of %d)' % (last_observer_ts, last_observer_line, last_line_no))
        else:
            obs_cont = 'no observer lines in log'
        l3 = ' // '.join('L%d: %s' % (a, b) for a, b in meaningful)
        emit('SILENT', last_line_no, 'no END_SESSION; %s; last test #%s %s; %s; last3: %s' % (
             'harness Timeout expired' if '[SYSTEM] Timeout expired' in txt else 'no harness timeout line', cur_test[0], cur_test[1], obs_cont, l3),
             'no-END_SESSION' + ('' if suite.startswith('SD_RT_') else ' (non-suite log)') + ('' if ends_nl else ' file-not-newline-terminated'),
             ts=last_ts)
    # duplicates
    for num, lst in test_hdrs.items():
        if len(lst) > 1:
            emit('OTHER', lst[1], 'Test #%d header appears %d times at lines %s' % (num, len(lst), lst[:8]), 'duplicate-Test#-header',
                 test=(str(num), ''))
    for (num, hl), c in test_results.items():
        if c > 1:
            emit('OTHER', hl, 'Test #%d (header line %d) has %d result lines' % (num, hl, c), 'duplicated-result-lines', test=(str(num), ''))
    # INIT analysis
    zj = [e for e in init_events if e[1] >= 1 and e[2] == '$0000_0000' and e[4] == 'jump']
    grp = []
    for e in zj:
        tg = 'zero-PTRA-jump(both-zero)' if e[3] == '$0000_0000' else 'zero-first-arg-jump(second-nonzero)'
        if grp and grp[-1][1] == e[1] and grp[-1][4] == tg and (e[0] - grp[-1][0][0]).total_seconds() <= 5:
            grp[-1][0] = e
            grp[-1][2] += 1
        else:
            grp.append([e, e[1], 1, e, tg])
    for last, cn, cnt, first, tg in [(g[0], g[1], g[2], g[3], g[4]) for g in grp]:
        key = 'Cog%d INIT %s %s jump x%d (first line %d %s .. last line %d %s)' % (cn, first[2], first[3], cnt, first[5], first[6], last[5], last[6])
        emit('INIT-STORM', first[5], key, tg, ts=first[6])
    # Cog0 'load' events after the download completed + 3 s = chip (re)load mid-run
    dl_dt = None
    for e in init_events:
        pass
    mdl = re.search(r'\[(\d{4}-\d\d-\d\dT[\d:.]+)\] \[SYSTEM\] Download completed', txt)
    if mdl:
        dl_dt = ts_to_dt(mdl.group(1))
    for e in init_events:
        if e[1] == 0 and e[4] == 'load' and dl_dt and (e[0] - dl_dt).total_seconds() > 3.0:
            emit('INIT-STORM', e[5], 'Cog0 INIT %s %s load  t+%.1fs after download completed' % (e[2], e[3], (e[0] - dl_dt).total_seconds()),
                 'cog0-load-midrun', ts=e[6])
    ev = [e for e in init_events if e[1] >= 1]
    i = 0
    while i < len(ev):
        j = i
        cogs = set()
        while j < len(ev) and (ev[j][0] - ev[i][0]).total_seconds() <= 1.0:
            cogs.add(ev[j][1]); j += 1
        if len(cogs) >= 3:
            off = ''
            phase = '@unknown-phase'
            if last_load_dt:
                dd = (ev[i][0] - last_load_dt).total_seconds()
                off = ' t+%.1fs after last Cog0 load' % dd
                phase = '@program-start' if dd < 3.0 else '@MID-RUN'
            seq = ' '.join('c%d:%s' % (e[1], e[4]) for e in ev[i:j][:14])
            key = 'cluster: %d INIT lines on cogs %s within 1s, lines %d-%d at %s;%s ; seq: %s' % (j - i, sorted(cogs), ev[i][5], ev[j - 1][5], ev[i][6], off, seq)
            emit('INIT-STORM', ev[i][5], key, 'cluster>=3cogs' + phase, ts=ev[i][6])
            i = j
        else:
            i += 1
    log_info[relname] = dict(swm=swm, suite=suite, sweep=sweep_id, card=card, build=build, has_end=has_end, lines=len(lines),
                             n_init=len(init_events), sanitized=sanitized, ftime=ftime, nrows=len(local))
    for r in local:
        r.setdefault('rep', 1)
    rows.extend(local)

# ------------------------------------------------------------------ choose files
SIG = re.compile(r'MAILBOX DESYNC|DESYNC DETAIL|cog=STOPPED|\*\*\* WEDGE|waitForWorkers TIMEOUT|STACK GUARD|STACK OVERFLOW')
INITJ = re.compile(r'Cog[1-7]\s+INIT \$0000_0000 \$0000_0000 jump')
INITL = re.compile(r'\] Cog([0-7])\s+INIT [^\n]*\n')
allfiles = sorted(glob.glob(os.path.join(LOGS, '**', '*.log'), recursive=True))
scopeA, scopeB = [], []
for p in allfiles:
    base = os.path.basename(p)
    m = FNAME_RE.match(base)
    if m and m.group('suite').startswith('SD_RT_') and m.group('suite').endswith('_tests') and m.group('d') >= CUTOFF:
        scopeA.append(p)
        continue
    try:
        t = read_text(p)
    except Exception as e:
        unparsed.append((os.path.relpath(p, LOGS), 'read error %s (signature pre-scan)' % e))
        continue
    hit = bool(SIG.search(t)) or bool(INITJ.search(t))
    if not hit:
        # cluster check: >=3 distinct cogs 1-7 within 1 s
        ev = []
        for mm in re.finditer(r'\[(\d{4}-\d\d-\d\dT[\d:.]+)\] Cog([1-7])\s+INIT ', t):
            d = ts_to_dt(mm.group(1))
            if d:
                ev.append((d, int(mm.group(2))))
        i = 0
        while i < len(ev) and not hit:
            j = i; cg = set()
            while j < len(ev) and (ev[j][0] - ev[i][0]).total_seconds() <= 1.0:
                cg.add(ev[j][1]); j += 1
            if len(cg) >= 3:
                hit = True
            i += 1
    if hit:
        scopeB.append(p)
sel = [(p, 'A') for p in scopeA] + [(p, 'B') for p in scopeB]
print('scopeA', len(scopeA), 'scopeB(signature, any date, non-scopeA)', len(scopeB), file=sys.stderr)
# scope B includes pre-cutoff SD_RT suite logs and non-suite logs; scope A signature logs already included
sigA = 0
for p, sc in sel:
    analyse(p, os.path.relpath(p, LOGS))

# sweep-level rows
for sw in sweeps:
    rel = os.path.basename(sw['path'])
    for (ln, s) in sw['phase_issues']:
        rows.append(dict(date=sw['start'].isoformat(), log=rel, sweep=sw['id'], build=sw['source'], card=(sw['sns'][0] if sw['sns'] else 'unknown'),
                         suite='(sweep-phase)', test='-', title='', cls='OTHER', key=clean_key(s), line=ln, tag='sweep-phase-issue', sub='',
                         arms='', swm='sweep', cardsrc='sweep', rep=1, ts=''))
    for suite, base in sw['failed']:
        exists = os.path.exists(os.path.join(LOGS, base))
        if not exists:
            rows.append(dict(date=sw['start'].isoformat(), log=rel, sweep=sw['id'], build=sw['source'], card=(sw['sns'][0] if sw['sns'] else 'unknown'),
                             suite=suite, test='-', title='', cls='OTHER', key='FAILED SUITES lists %s but log file %s not present' % (suite, base),
                             line=0, tag='sweep-failed-suite-log-missing', sub='', arms='', swm='sweep', cardsrc='sweep', rep=1, ts=''))

# ------------------------------------------------------------------ outputs
cols = ['date', 'log', 'sweep', 'build', 'card', 'suite', 'test', 'title', 'cls', 'key', 'line', 'tag', 'subtest', 'repeats', 'lastline', 'arms', 'sweep_method', 'card_source']
rows.sort(key=lambda r: (r['date'], r['log'], int(r['line'])))
with open(os.path.join(OUT, 'symptoms.tsv'), 'w') as f:
    f.write('\t'.join(['date', 'log', 'sweep', 'build', 'card', 'suite', 'test#', 'title', 'class', 'key_line', 'line#', 'tag', 'subtest', 'repeats', 'last_line#', 'D_arms', 'sweep_assign', 'card_source']) + '\n')
    for r in rows:
        vals = [r['date'], r['log'], r['sweep'], r['build'], r['card'], r['suite'], r['test'], r['title'], r['cls'], r['key'], r['line'],
                r['tag'], r.get('sub', ''), r.get('rep', 1), r.get('lastline', ''), r['arms'], r['swm'], r['cardsrc']]
        f.write('\t'.join(str(v).replace('\t', ' ').replace('\n', ' ') for v in vals) + '\n')

with open(os.path.join(OUT, 'sweeps.tsv'), 'w') as f:
    f.write('sweep\tstart\tsource_sha\ttree\tcard_SNs\tarms\tinvocation\tcard_label\tpass\tfail\ttotal_s\tend_method\tn_failed_suites\tfailed_suites\n')
    for sw in sweeps:
        f.write('\t'.join([sw['id'], sw['start'].isoformat(), sw['source'], sw['tree'], '|'.join(sw['sns']), ';'.join(sw['arms']), sw['invocation'], sw['card_label'],
                           str(sw['total'][0] if sw['total'] else ''), str(sw['total'][1] if sw['total'] else ''), str(sw['total'][2] if sw['total'] else ''),
                           sw['end_method'], str(len(sw['failed'])), ','.join(s for s, _ in sw['failed'])]) + '\n')

with_sym = {r['log'] for r in rows if r['cls'] in ('FAIL-VALUE', 'SILENT', 'DESYNC', 'WEDGE', 'STOPPED', 'INIT-STORM', 'IMPOSSIBLE-VALUE', 'CONTENT-MISMATCH', 'GUARD', 'MOUNT-FAIL', 'BINARY-FLOOD', 'OTHER')}
cnt = Counter(r['cls'] for r in rows)
def table(counter, hdr):
    out = ['| ' + ' | '.join(hdr) + ' |', '|' + '---|' * len(hdr)]
    for k, v in sorted(counter.items(), key=lambda kv: (-kv[1], str(kv[0]))):
        out.append('| ' + ' | '.join(str(x) for x in (list(k) if isinstance(k, tuple) else [k]) + [v]) + ' |')
    return '\n'.join(out)

S = []
S.append('# Symptom census summary\n')
S.append('Generated by census.py. Scope A = SD_RT_*_tests logs dated >= %s (top level + subdirs); scope B = any-date logs carrying a coordination signature.\n' % CUTOFF)
S.append('## Coverage\n')
S.append('- logs scanned: %d (scope A %d + scope B-extra %d); rows without symptoms rows in table: logs with >=1 row: %d' % (stats['scanned'], len(scopeA), len(scopeB), len(with_sym & set(log_info))))
relA = {os.path.relpath(p, LOGS) for p in scopeA}
relB = {os.path.relpath(p, LOGS) for p in scopeB}
S.append('- scope A (SD_RT_*_tests >= %s) logs: %d, with >=1 symptom row: %d, with none: %d' % (CUTOFF, len(relA), len(relA & with_sym), len(relA - with_sym)))
S.append('- scope B-extra (signature logs outside scope A, any date): %d, of which dated >= %s: %d, with >=1 symptom row: %d' % (
    len(relB), CUTOFF, sum(1 for x in relB if (FNAME_RE.match(os.path.basename(x)) or [None]) and FNAME_RE.match(os.path.basename(x)) and FNAME_RE.match(os.path.basename(x)).group('d') >= CUTOFF),
    len(relB & with_sym)))
real = {r['log'] for r in rows if not (r['tag'].startswith('cluster>=3cogs@program-start') or r['tag'].startswith('cluster>=3cogs@unknown'))}
S.append('- scope A logs with >=1 symptom row EXCLUDING INIT launch-pattern clusters: %d ; scope A logs dated >= 2026-10-02: %d, with such rows: %d' % (
    len(relA & real), sum(1 for x in relA if FNAME_RE.match(os.path.basename(x)).group('d') >= '261002'),
    sum(1 for x in relA & real if FNAME_RE.match(os.path.basename(x)).group('d') >= '261002')))
nsil = sum(1 for r in rows if r['cls'] == 'SILENT')
S.append('- SILENT rows (no END_SESSION): %d ; sweeps with a card SN printed: %d of %d ; sweeps with Source SHA: %d' % (
    nsil, sum(1 for s in sweeps if s['sns']), len(sweeps), sum(1 for s in sweeps if s['source'])))
S.append('- logs assigned to a sweep: exact=%d window=%d none=%d' % (
    sum(1 for v in log_info.values() if v['swm'] == 'exact'), sum(1 for v in log_info.values() if v['swm'] == 'window'),
    sum(1 for v in log_info.values() if v['sweep'] == 'none')))
S.append('- sweep transcripts parsed: %d (all >= %s); sweep-level rows: %d' % (len(sweeps), CUTOFF, sum(1 for r in rows if r['swm'] == 'sweep')))
S.append('- unreadable/empty logs: %d\n' % len(unparsed))
S.append('## Rows by class\n')
S.append(table(cnt, ['class', 'rows']) + '\n')
S.append('## class x suite\n')
S.append(table(Counter((r['cls'], r['suite']) for r in rows), ['class', 'suite', 'rows']) + '\n')
S.append('## class x card\n')
S.append(table(Counter((r['cls'], r['card']) for r in rows), ['class', 'card', 'rows']) + '\n')
S.append('## class x build\n')
S.append(table(Counter((r['cls'], r['build']) for r in rows), ['class', 'build', 'rows']) + '\n')
S.append('## class x suite x card x build (rows)\n')
S.append(table(Counter((r['cls'], r['suite'], r['card'], r['build']) for r in rows), ['class', 'suite', 'card', 'build', 'rows']) + '\n')
# distinct types
types = defaultdict(list)
for r in rows:
    types[(r['suite'], r['test'], r['cls'], r['tag'].split(' ')[0])].append(r)
S.append('## Distinct symptom types (suite, test#, class, tag-kind)\n')
S.append('instances = distinct logs affected; rows = row count (a log can carry many rows, collapsed repeats counted once)\n')
S.append('| suite | test# | class | tag | instances(logs) | rows | cards | builds | first | last | example title |')
S.append('|---|---|---|---|---|---|---|---|---|---|---|')
for k, rs in sorted(types.items(), key=lambda kv: (kv[0][2], kv[0][0], str(kv[0][1]))):
    logs = {r['log'] for r in rs}
    cards = sorted({r['card'] for r in rs})
    builds = sorted({r['build'].split(' ')[0] for r in rs})
    dates = sorted(r['date'] for r in rs if r['date'])
    S.append('| %s | %s | %s | %s | %d | %d | %s | %s | %s | %s | %s |' % (k[0], k[1], k[2], k[3], len(logs), len(rs), ','.join(cards)[:60],
             ','.join(builds)[:60], dates[0][:16] if dates else '', dates[-1][:16] if dates else '', (rs[0]['title'] or '')[:50].replace('|', '/')))
S.append('\n## FOCUS: types since 2026-09-12 (excl. INIT launch-pattern clusters and Sub-FAIL duplicates of TEST-FAIL)\n')
S.append('| suite | test# | class | tag | logs | rows | cards | builds | first | last | title |')
S.append('|---|---|---|---|---|---|---|---|---|---|---|')
ft = defaultdict(list)
for r in rows:
    if r['date'] < '2026-09-12':
        continue
    if r['tag'].startswith('cluster>=3cogs@program-start') or r['tag'].startswith('cluster>=3cogs@unknown'):
        continue
    if r['tag'] == 'Sub-FAIL':
        continue
    ft[(r['suite'], r['test'], r['cls'], r['tag'].split(' ')[0])].append(r)
for k, rs in sorted(ft.items(), key=lambda kv: (kv[0][2], kv[0][0], str(kv[0][1]))):
    logs = {r['log'] for r in rs}
    cards = sorted({r['card'].rstrip('?') for r in rs})
    builds = sorted({r['build'].split(' ')[0] for r in rs})
    dates = sorted(r['date'] for r in rs)
    S.append('| %s | %s | %s | %s | %d | %d | %s | %s | %s | %s | %s |' % (k[0], k[1], k[2], k[3], len(logs), len(rs), ','.join(cards)[:40],
             ','.join(builds)[:50], dates[0][5:16], dates[-1][5:16], (rs[0]['title'] or '')[:45].replace('|', '/')))
S.append('\n## Logs not parsed fully\n')
if unparsed:
    for a, b in unparsed:
        S.append('- %s: %s' % (a, b))
else:
    S.append('- none (all selected logs read; undecodable bytes replaced, not skipped)')
S.append('\n## Sweeps\n')
S.append('| sweep | source | tree | card | pass | fail | failed suites | assign-end |')
S.append('|---|---|---|---|---|---|---|---|')
for sw in sweeps:
    S.append('| %s | %s | %s | %s | %s | %s | %d | %s |' % (sw['id'], sw['source'], sw['tree'].split()[0] if sw['tree'] else '', '|'.join(sw['sns']),
             sw['total'][0] if sw['total'] else '-', sw['total'][1] if sw['total'] else '-', len(sw['failed']), sw['end_method']))
S.append('\n## Scope-B extra logs (any-date signature, outside scope A)\n')
for p in scopeB:
    S.append('- %s' % os.path.relpath(p, LOGS))
with open(os.path.join(OUT, 'summary.md'), 'w') as f:
    f.write('\n'.join(S) + '\n')
print('rows', len(rows), dict(cnt), 'scanned', stats, 'unparsed', len(unparsed), file=sys.stderr)
