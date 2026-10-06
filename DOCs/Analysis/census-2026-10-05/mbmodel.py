"""Exhaustive interleaving model of the driver's mailbox protocol (send_command / fs_worker).

Mirrors src/micro_sd_fat32_fs.spin2 at 05f0e66:
  caller  :6697 LOCKTRY loop, :6700 pb_caller, :6711 ++mb_next_seq, :6712 mb_seq, :6719 pb_cmd,
          :6722 WAITATN, :6730 wake_cmd := pb_cmd, :6732 mb_wakes++, :6734 echo/caller check, :6768 LOCKREL
  worker  :6170 poll pb_cmd, :6202 mb_worker_seq := mb_seq, command body (reads pb_caller for the CWD),
          :6549 echo, :6551 atn_sent++, :6561 pb_cmd := NONE, :6562 COGATN(1 << pb_caller)
Each numbered step is one hub access (atomic). Every interleaving is explored by DFS.
Reports every reachable desync shape: (callers, stray, wake_cmd==0?, wakes vs atn_sent, echo-seq delta, pb_caller ok?)
and every reachable wrong-CWD event (the worker's mid-command pb_caller read differs from the latched caller).
"""
import sys

CMDS_PER_CALLER = 2

def run(ncallers, stray_atn):
    # state: shared + per-caller pc/locals + worker pc/locals
    init = dict(
        lock=None, pb_caller=0, next_seq=0, mb_seq=0, pb_cmd=0, echo=0,
        atn_sent=0, wakes=0, atn=tuple([0] * ncallers), stray_left=1 if stray_atn else 0,
        c=tuple([(0, 0, None, None, None)] * ncallers),  # (pc, done_cmds, my_seq, tmp, wake_cmd)
        w=(0, None, None),                                  # (pc, worker_seq, latched_caller)
    )
    shapes, cwd_events = set(), set()
    seen = set()

    def key(s):
        return tuple(sorted(s.items()))

    def step_caller(s, i):
        pc, done, my_seq, tmp, wake_cmd = s['c'][i]
        if done >= CMDS_PER_CALLER:
            return None
        n = dict(s)
        c = list(s['c'])
        if pc == 0:                       # LOCKTRY
            if s['lock'] is not None:
                return None
            n['lock'] = i; c[i] = (1, done, my_seq, tmp, wake_cmd)
        elif pc == 1:
            n['pb_caller'] = i; c[i] = (2, done, my_seq, tmp, wake_cmd)
        elif pc == 2:                     # ++mb_next_seq: read
            c[i] = (3, done, my_seq, s['next_seq'] + 1, wake_cmd)
        elif pc == 3:                     # ++mb_next_seq: write; my_seq local
            n['next_seq'] = tmp; c[i] = (4, done, tmp, None, wake_cmd)
        elif pc == 4:
            n['mb_seq'] = my_seq; c[i] = (5, done, my_seq, tmp, wake_cmd)
        elif pc == 5:
            n['pb_cmd'] = 10 + i; c[i] = (6, done, my_seq, tmp, wake_cmd)
        elif pc == 6:                     # WAITATN: blocks until our bit is set, then clears it
            if not s['atn'][i]:
                return None
            a = list(s['atn']); a[i] = 0; n['atn'] = tuple(a)
            c[i] = (7, done, my_seq, tmp, wake_cmd)
        elif pc == 7:
            c[i] = (8, done, my_seq, tmp, s['pb_cmd'])
        elif pc == 8:
            n['wakes'] = s['wakes'] + 1; c[i] = (9, done, my_seq, tmp, wake_cmd)
        elif pc == 9:                     # the check
            if s['echo'] != my_seq or s['pb_caller'] != i:
                shapes.add((ncallers, stray_atn, 'cmd_at_wake=0' if wake_cmd == 0 else 'cmd_at_wake=CMD',
                            'wakes>atn' if s['wakes'] > s['atn_sent'] else ('wakes==atn' if s['wakes'] == s['atn_sent'] else 'wakes<atn'),
                            'echo=seq%+d' % (s['echo'] - my_seq), 'caller ok' if s['pb_caller'] == i else 'caller WRONG'))
            c[i] = (10, done, my_seq, tmp, wake_cmd)
        elif pc == 10:                    # LOCKREL (by whoever runs it -- P2 LOCKREL by non-owner is ignored)
            if s['lock'] == i:
                n['lock'] = None
            c[i] = (0, done + 1, None, None, None)
        n['c'] = tuple(c)
        return n

    def step_worker(s):
        pc, wseq, latched = s['w']
        n = dict(s)
        if pc == 0:
            if s['pb_cmd'] == 0:
                return None
            n['w'] = (1, wseq, latched)
        elif pc == 1:
            n['w'] = (2, s['mb_seq'], s['pb_caller'])        # latch seq; remember who it was for
        elif pc == 2:                                         # command body reads pb_caller (CWD)
            if s['pb_caller'] != latched:
                cwd_events.add((ncallers, stray_atn, 'CWD read with another cog\'s pb_caller'))
            n['w'] = (3, wseq, latched)
        elif pc == 3:
            n['echo'] = wseq; n['w'] = (4, wseq, latched)
        elif pc == 4:
            n['atn_sent'] = s['atn_sent'] + 1; n['w'] = (5, wseq, latched)
        elif pc == 5:
            n['pb_cmd'] = 0; n['w'] = (6, wseq, latched)
        elif pc == 6:
            a = list(s['atn']); a[s['pb_caller']] = 1; n['atn'] = tuple(a)
            n['w'] = (0, None, None)
        return n

    def stray(s, i):
        if not s['stray_left']:
            return None
        n = dict(s)
        if STRAY_KIND == 'atn':
            a = list(s['atn']); a[i] = 1; n['atn'] = tuple(a)
        else:                                   # 'cmd': something writes pb_cmd non-zero (no caller)
            if s['pb_cmd'] != 0:
                return None
            n['pb_cmd'] = 99
        n['stray_left'] = 0
        return n

    stack = [init]
    while stack:
        s = stack.pop()
        k = key(s)
        if k in seen:
            continue
        seen.add(k)
        succ = [step_worker(s)] + [step_caller(s, i) for i in range(ncallers)] + [stray(s, i) for i in range(ncallers)]
        for t in succ:
            if t is not None:
                stack.append(t)
    return shapes, cwd_events, len(seen)

STRAY_KIND = sys.argv[1] if len(sys.argv) > 1 else 'atn'
print(f"stray event kind = {STRAY_KIND}")
for ncallers in (1, 2):
    for stray_atn in (False, True):
        shapes, cwd, n = run(ncallers, stray_atn)
        print(f"callers={ncallers} stray={stray_atn} states={n}")
        for sh in sorted(shapes):
            print("   DESYNC", sh[2:])
        for e in sorted(cwd):
            print("   ", e[2])
        if not shapes and not cwd:
            print("   (no desync, no wrong-caller read reachable)")
