#!/usr/bin/env python3
"""check_stack_budget.py -- the static stack-budget analyser behind tools/check_stack_budget.sh.

Run it through the wrapper (python3 -I, repo root as cwd). The model, its citations, the
threshold, the exit codes and what this tool does and does not prove are all documented in the
wrapper's header, in one place, so they cannot drift against a second copy here.

Standard library only. Reads source; never compiles, never runs a board, never touches a card.
"""
import os
import re
import sys

sys.setrecursionlimit(20000)

# ---------------------------------------------------------------------------------------------
# Model terms (see the wrapper header for the source of each one)
# ---------------------------------------------------------------------------------------------
ANCHOR_LONGS = 6                 # Spin2_interpreter.spin2:665-693 (setq #6-1 / wrlong v,ptra++)
RETURN_SLOT_LONGS = 1            # :680 "x (tos) <-- dcall", written by callsubh's pusha x :1568
ROOT_HEADER_LONGS = 6            # launch_method :2052-2071
INLINE_LONGS = 16                # inline :2087-2088, :2126-2127
FROM_TO_ITEMS = 4                # repvari/repvarl :336-381: 3 in hub (address, terminal, delta) + x
COUNT_ITEMS = 1                  # the count, held in x; bc_tjz/bc_djnz :829-845
CASE_ITEMS = 2                   # modelled, calibrated against the 134/144 chains
CASE_FAST_ITEMS = 1              # casefi :1180-1184: x holds the address

HEADROOM_LONGS = 32              # the punch-list rule: measured peak + 32 longs ...
ROUND_TO_LONGS = 16              # ... rounded UP to a multiple of 16

TOP_N_PATHS = 5
LARGE_LOCALS_LONGS = 16

# Every recursion must be named here with its bound, or it is a FAIL. `entry_edge` is the edge
# that begins a trip round the cycle; `max_entries` is how many such trips one chain may make.
ALLOWED_CYCLES = [
    # fsck's directory walk calls itself once per directory level. scanDepth counts the levels
    # (the top call is level 1); a call at a level past MAX_DIR_DEPTH (16) reports the warning,
    # marks the walk incomplete and returns without walking, so it makes no further call. So one
    # chain takes the self-call at most MAX_DIR_DEPTH times: levels 2 to 17.
    {'members': {'fsckscandir'}, 'object': 'isp_fsck_utility',
     'entry_edge': ('fsckscandir', 'fsckscandir'), 'max_entries': 16,
     'bound_text': 'at most 16 self-calls (MAX_DIR_DEPTH)',
     'why': 'a call past MAX_DIR_DEPTH returns before it reads the directory',
     'cites': 'src/UTILS/isp_fsck_utility.spin2 MAX_DIR_DEPTH, and the scanDepth test in fsckScanDir()'},
]

ROSTER = [
    'src/regression-tests/SD_RT_lifecycle_tests.spin2',
    'src/regression-tests/SD_RT_raw_sector_tests.spin2',
    'src/regression-tests/SD_RT_multiblock_tests.spin2',
    'src/regression-tests/SD_RT_crc_validation_tests.spin2',
    'src/regression-tests/SD_RT_register_tests.spin2',
    'src/regression-tests/SD_RT_speed_tests.spin2',
    'src/regression-tests/SD_RT_mount_tests.spin2',
    'src/regression-tests/SD_RT_test_hooks_tests.spin2',
    'src/regression-tests/SD_RT_format_tests.spin2',
    'src/regression-tests/SD_RT_file_write_tests.spin2',
    'src/regression-tests/SD_RT_directory_tests.spin2',
]

CALIBRATION = [
    {'label': 'worker, mount test #51 (CMD_MOUNT)',
     'build': 'src/regression-tests/SD_RT_mount_tests.spin2',
     'chain': ['fs_worker', 'do_mount', 'initCard', 'initCardIdentify', 'identifyCard', 'fetchCSD',
               'fetchDataRegister', 'fetchDataRegisterOnce', 'sp_transfer_32'],
     'measured': None, 'previous_measured': 134, 'band': 2},
    # The 134 above was the board's figure when fetchDataRegisterOnce() reached sp_transfer_32()
    # through sp_transfer(); the reply judgements made the call direct and added locals, so it
    # describes the previous shape and awaits a board measurement of this one.
    # 'measured': None means no board figure exists for this chain as the code now stands: the
    # chain is computed and printed, it must still resolve, and it is held to no band. The 144
    # below was the board's figure for this path when the mark sat inside writeSector().
    {'label': 'worker high-water (raw write on a mounted volume)',
     'build': 'src/regression-tests/SD_RT_mount_tests.spin2',
     'chain': ['fs_worker', 'storeSector', 'markVolumeDirty', 'writeVolumeFlags', 'writeSector',
               'writeSectorOnce', 'cmd', 'cmdWithCRC', 'sp_transfer_8'],
     'measured': None, 'previous_measured': 144, 'band': 2},
]
SUITE_MEASURED = [
    {'label': 'suite cog, mount', 'build': 'src/regression-tests/SD_RT_mount_tests.spin2',
     'root': 'runsuitebody', 'measured': 134},
    {'label': 'suite cog, format', 'build': 'src/regression-tests/SD_RT_format_tests.spin2',
     'root': 'runsuitebody', 'measured': 114},
]

BUILTINS = set('''
hubset clkset cogspin coginit cogstop cogid cogchk locknew lockret locktry lockrel lockchk cogatn
pollatn waitatn getrnd getct pollct waitct waitms waitus getms getsec pinw pinwrite pinl pinlow
pinh pinhigh pint pintoggle pinf pinfloat pinr pinread pinstart pinclear wrpin wxpin wypin akpin
rdpin rqpin rotxy polxy xypol qsin qcos muldiv64 nan float trunc round bytemove wordmove longmove
bytefill wordfill longfill byteswap bytecomp wordcomp longcomp getcrc strsize strcomp strcopy
string lstring bytefit wordfit getregs setregs regexec regload call lookup lookupz lookdown
lookdownz taskspin taskstop taskhalt taskcont taskchk taskid tasknext send recv memset
'''.split())

# Reserved words that read as constants or registers rather than variables.
CONSTANT_WORDS = {'true', 'false', 'pi', 'posx', 'negx', 'clkfreq', 'clkmode', 'varbase', 'other',
                  'result'}

DEBUG_FN_RE = re.compile(r'^(?:[us](?:dec|hex|bin)(?:_(?:byte|word|long|reg)(?:_array)?)?'
                         r'|zstr|lstr|bool|fdec|dly|pc_key|pc_mouse|if|ifnot)_?$', re.I)

WORD_BINOPS = {'sar': 3, 'ror': 3, 'rol': 3, 'rev': 3, 'zerox': 3, 'signx': 3, 'sca': 7, 'scas': 7,
               'frac': 7, 'addbits': 10, 'addpins': 10, 'and': 13, 'xor': 14, 'or': 15}
SYM_BINOPS = {'>>': 3, '<<': 3, '&': 4, '^': 5, '|': 6, '*': 7, '*.': 7, '/': 7, '/.': 7, '+/': 7,
              '//': 7, '+//': 7, '+': 8, '+.': 8, '-': 8, '-.': 8, '#>': 9, '<#': 9,
              '<': 11, '+<': 11, '<.': 11, '<=': 11, '+<=': 11, '<=.': 11, '==': 11, '==.': 11,
              '<>': 11, '<>.': 11, '>=': 11, '+>=': 11, '>=.': 11, '>': 11, '+>': 11, '>.': 11,
              '<=>': 11, '&&': 13, '^^': 14, '||': 15}
UNARY_WORDS = {'abs', 'fabs', 'encod', 'decod', 'bmask', 'ones', 'sqrt', 'fsqrt', 'qlog', 'qexp'}
ASSIGN_OPS = {':=', '+=', '-=', '*=', '/=', '//=', '+/=', '+//=', '<<=', '>>=', '&=', '|=', '^=',
              '#>=', '<#=', '&&=', '||=', '^^='}
OPS = sorted(['+//=', '+//', '<=>', '+<=', '+>=', '<=.', '>=.', '==.', '<>.', '+/=', '//=', '<<=',
              '>>=', '#>=', '<#=', '&&=', '||=', '^^=', ':=', '+=', '-=', '*=', '/=', '&=', '|=',
              '^=', '..', '++', '--', '!!', '<<', '>>', '<=', '>=', '<>', '==', '+<', '+>', '+/',
              '//', '&&', '||', '^^', '#>', '<#', '<.', '>.', '+.', '-.', '*.', '/.', '@@', '^@',
              '~~', '\\', '~', '@', '#', '?', ':', ',', '(', ')', '[', ']', '.', '+', '-', '*',
              '/', '%', '&', '|', '^', '!', '<', '>', '='], key=len, reverse=True)
TOKEN_RE = re.compile(
    r'(?P<str>"[^"]*")'
    r'|(?P<num>\$[0-9A-Fa-f_]+|%%[0-3_]+|%[01_]+|\d[\d_]*(?:\.(?!\.)\d[\d_]*)?(?:[eE][+-]?\d+)?)'
    r'|(?P<id>[A-Za-z_][A-Za-z_0-9]*)'
    r'|(?P<op>' + '|'.join(re.escape(o) for o in OPS) + r')'
    r'|(?P<ws>\s+)')


class ParseError(Exception):
    pass


def tokenize(code):
    toks = []
    pos = 0
    while pos < len(code):
        m = TOKEN_RE.match(code, pos)
        if not m:
            raise ParseError('cannot tokenize at %r' % code[pos:pos + 20])
        pos = m.end()
        if m.lastgroup != 'ws':
            toks.append((m.lastgroup, m.group(m.lastgroup)))
    toks.append(('eof', ''))
    return toks


def tok_text(toks):
    return ' '.join(t[1] for t in toks)


class N(object):
    __slots__ = ('k', 'x', 'y', 'z', 'w')

    def __init__(self, k, x=None, y=None, z=None, w=None):
        self.k, self.x, self.y, self.z, self.w = k, x, y, z, w


class Parser(object):
    """Pratt parser over Spin2 expression tokens. Builds N trees; knows nothing of objects except
    how to spell a call."""

    def __init__(self, toks, ctx=None, in_debug=False):
        self.t = toks
        self.i = 0
        self.ctx = ctx
        self.in_debug = in_debug
        self.no_colon_suffix = 0

    def peek(self, k=0):
        i = self.i + k
        return self.t[i] if i < len(self.t) else ('eof', '')

    def advance(self):
        tok = self.peek()
        if tok[0] != 'eof':
            self.i += 1
        return tok

    def at_end(self):
        return self.peek()[0] == 'eof'

    def isop(self, s, k=0):
        tok = self.peek(k)
        return tok[0] == 'op' and tok[1] == s

    def isword(self, word, k=0):
        tok = self.peek(k)
        return tok[0] == 'id' and tok[1].lower() == word

    def accept_op(self, s):
        if self.isop(s):
            self.i += 1
            return True
        return False

    def expect_op(self, s):
        if not self.accept_op(s):
            raise ParseError('expected %s at %r' % (s, self.peek()[1]))

    def assign(self):
        left = self.ternary()
        tok = self.peek()
        if tok[0] == 'op' and tok[1] in ASSIGN_OPS:
            self.advance()
            right = self.assign()
            return N('assign', tok[1], left, right)
        if tok[0] == 'id' and tok[1].lower() in WORD_BINOPS and self.isop('=', 1):
            self.advance()
            self.advance()
            right = self.assign()
            return N('assign', tok[1] + '=', left, right)
        return left

    def ternary(self):
        cond = self.binary(1)
        if self.isop('?'):
            self.advance()
            self.no_colon_suffix += 1
            arm_a = self.assign()
            self.no_colon_suffix -= 1
            self.expect_op(':')
            arm_b = self.assign()
            return N('ternary', cond, arm_a, arm_b)
        return cond

    def binop_level(self):
        tok = self.peek()
        if tok[0] == 'op':
            return SYM_BINOPS.get(tok[1])
        if tok[0] == 'id':
            low = tok[1].lower()
            if low in WORD_BINOPS and not self.isop('=', 1):
                return WORD_BINOPS[low]
        return None

    def binary(self, min_prec):
        left = self.unary()
        while True:
            level = self.binop_level()
            if level is None:
                return left
            prec = 20 - level
            if prec < min_prec:
                return left
            op = self.advance()[1]
            right = self.binary(prec + 1)
            left = N('binary', op, left, right)

    def unary(self):
        tok = self.peek()
        if tok[0] == 'id':
            low = tok[1].lower()
            if low == 'not':
                self.advance()
                return N('unary', 'not', self.binary(20 - 12 + 1))
            if low in UNARY_WORDS:
                self.advance()
                return N('unary', low, self.unary())
        if tok[0] == 'op':
            if tok[1] == '!!':
                self.advance()
                return N('unary', '!!', self.binary(20 - 12 + 1))
            if tok[1] in ('!', '-', '+', '-.', '@', '@@', '^@', '++', '--', '??', '#', '%', '\\', '~', '~~'):
                self.advance()
                return N('unary', tok[1], self.unary())
        return self.postfix(self.primary())

    def primary(self):
        tok = self.peek()
        if tok[0] == 'num':
            self.advance()
            return N('num', tok[1])
        if tok[0] == 'str':
            self.advance()
            return N('str', tok[1])
        if tok[0] == 'op' and tok[1] == '(':
            self.advance()
            self.no_colon_suffix, saved = 0, self.no_colon_suffix
            e = self.assign()
            self.no_colon_suffix = saved
            self.expect_op(')')
            return e
        if tok[0] == 'op' and tok[1] == '[':
            self.advance()
            e = self.assign()
            self.expect_op(']')
            return N('var', None, [e])
        if tok[0] != 'id':
            raise ParseError('unexpected token %r' % (tok[1],))
        name = tok[1]
        low = name.lower()
        self.advance()
        if low in ('byte', 'word', 'long', 'reg') and self.isop('['):
            idxs = self.bracket_list()
            return N('var', low, idxs)
        if self.isop('('):
            return self.call_from(name)
        if self.ctx is not None and self.ctx.has_child(low):
            # obj.method(...) / obj[i].method(...) / obj.CONST
            idx = None
            if self.isop('['):
                self.advance()
                idx = self.assign()
                self.expect_op(']')
            if self.isop('.') and self.peek(1)[0] == 'id':
                self.advance()
                member = self.advance()[1]
                if self.isop('('):
                    return self.call_from(member, objname=low, objidx=idx)
                return N('field', low, member, idx)
            return N('var', name, [idx] if idx else [])
        return N('var', name, [])

    def bracket_list(self):
        out = []
        while self.isop('['):
            self.advance()
            e = self.range_expr()
            self.expect_op(']')
            out.append(e)
        return out

    def range_expr(self):
        a = self.assign()
        if self.accept_op('..'):
            b = self.assign()
            return N('binary', '..', a, b)
        return a

    def call_from(self, name, objname=None, objidx=None):
        self.expect_op('(')
        args, slices = [], []
        self.no_colon_suffix, saved = 0, self.no_colon_suffix
        if not self.isop(')'):
            lookup = name.lower() in ('lookup', 'lookupz', 'lookdown', 'lookdownz')
            while True:
                start = self.i
                args.append(self.assign())
                slices.append((start, self.i))
                if lookup and self.accept_op(':'):
                    continue            # LOOKUP(target : value, value, ...): the colon separates
                if not self.accept_op(','):
                    break
        self.expect_op(')')
        self.no_colon_suffix = saved
        suffix = None
        if not self.no_colon_suffix and self.isop(':') and self.peek(1)[0] == 'num':
            self.advance()
            suffix = self.advance()[1]
        rec = {'name': name, 'obj': objname, 'objidx': objidx, 'args': args, 'slices': slices,
               'suffix': suffix, 'toks': self.t}
        return N('call', rec)

    def postfix(self, node):
        while True:
            if node.k == 'var' and self.isop('['):
                node = N('var', node.x, list(node.y or []) + self.bracket_list())
                continue
            if node.k == 'member' and self.isop('['):
                node = N('bitfield', node, self.bracket_list())
                continue
            if self.isop('.'):
                nxt = self.peek(1)
                if nxt[0] == 'op' and nxt[1] == '[':
                    self.advance()
                    idxs = self.bracket_list()
                    node = N('bitfield', node, idxs)
                    continue
                if nxt[0] == 'id':
                    self.advance()
                    self.advance()
                    node = N('member', node)
                    continue
                return node
            if node.k == 'var' and self.isop('('):
                # a variable called with arguments: a method pointer
                rec_name = node.x if node.x else '[...]'
                call = self.call_from(rec_name)
                call.x['indirect'] = True
                return call
            if self.peek()[0] == 'op' and self.peek()[1] in ('++', '--', '!!', '!', '~', '~~'):
                self.advance()
                node = N('postfix', node)
                continue
            if self.isop('\\'):
                self.advance()
                node = N('binary', '\\', node, self.unary())
                continue
            return node


def parse_expr_only(text):
    p = Parser(tokenize(text))
    return p.assign()


# ---------------------------------------------------------------------------------------------
# Constant evaluation
# ---------------------------------------------------------------------------------------------
class ConstUnknown(Exception):
    pass


def bits32(v):
    return v & 0xFFFFFFFF


def sign32(v):
    v &= 0xFFFFFFFF
    return v - (1 << 32) if v & 0x80000000 else v


def parse_number(text):
    t = text.replace('_', '')
    try:
        if t.startswith('$'):
            return int(t[1:], 16)
        if t.startswith('%%'):
            return int(t[2:], 4)
        if t.startswith('%'):
            return int(t[1:], 2)
        if '.' in t or 'e' in t.lower():
            raise ConstUnknown('float constant ' + text)
        return int(t, 10)
    except ValueError:
        raise ConstUnknown('bad number ' + text)


def eval_const(node, obj, seen=None):
    seen = seen or set()
    if node is None:
        raise ConstUnknown('empty expression')
    k = node.k
    if k == 'num':
        return parse_number(node.x)
    if k == 'str':
        body = node.x.strip('"')
        if len(body) == 1:
            return ord(body)
        raise ConstUnknown('string constant')
    if k == 'var':
        if node.y:
            raise ConstUnknown('indexed name in constant')
        return obj.const_value(node.x, seen)
    if k == 'field':
        child = obj.children.get(node.x.lower()) if hasattr(node.x, 'lower') else None
        if child is None:
            raise ConstUnknown('no child object ' + str(node.x))
        return child.const_value(node.y, set())
    if k == 'unary':
        v = eval_const(node.y, obj, seen)
        op = node.x
        if op == '-':
            return -v
        if op == '+':
            return v
        if op == '!':
            return ~v
        if op in ('not', '!!'):
            return -1 if sign32(v) == 0 else 0
        if op == 'abs':
            return abs(sign32(v))
        if op == 'decod':
            return 1 << (v & 31)
        if op == 'encod':
            return bits32(v).bit_length() - 1 if bits32(v) else 0
        if op == 'bmask':
            return (2 << (v & 31)) - 1
        if op == 'ones':
            return bin(bits32(v)).count('1')
        if op == 'sqrt':
            return int(bits32(v) ** 0.5)
        raise ConstUnknown('unary ' + op)
    if k == 'binary':
        a = eval_const(node.y, obj, seen)
        b = eval_const(node.z, obj, seen)
        op = node.x.lower()
        table = {'+': lambda: a + b, '-': lambda: a - b, '*': lambda: a * b,
                 '<<': lambda: a << (b & 31), '&': lambda: a & b, '|': lambda: a | b,
                 '^': lambda: a ^ b, 'zerox': lambda: bits32(a) & ((2 << (b & 31)) - 1),
                 '#>': lambda: max(a, b), '<#': lambda: min(a, b)}
        if op in table:
            return table[op]()
        if op == '/':
            if b == 0:
                raise ConstUnknown('division by zero')
            quotient = abs(a) // abs(b)
            return -quotient if (a < 0) != (b < 0) else quotient
        if op == '//':
            if b == 0:
                raise ConstUnknown('division by zero')
            remainder = abs(a) % abs(b)
            return -remainder if a < 0 else remainder
        if op == '>>':
            return bits32(a) >> (b & 31)
        if op == 'sar':
            return sign32(a) >> (b & 31)
        if op == 'addbits':
            return (a & 31) | ((b & 31) << 5)
        if op == 'addpins':
            return (a & 63) | ((b & 31) << 6)
        compares = {'==': a == b, '<>': a != b, '<': a < b, '>': a > b, '<=': a <= b, '>=': a >= b}
        if op in compares:
            return -1 if compares[op] else 0
        if op == 'and':
            return -1 if a and b else 0
        if op == 'or':
            return -1 if a or b else 0
        if op == 'xor':
            return -1 if bool(a) != bool(b) else 0
        raise ConstUnknown('binary ' + op)
    if k == 'ternary':
        return eval_const(node.y if eval_const(node.x, obj, seen) else node.z, obj, seen)
    raise ConstUnknown('cannot fold %s' % k)


def split_top_level(text):
    """Split on commas outside brackets and strings."""
    parts, cur, depth, in_str = [], [], 0, False
    for ch in text:
        if in_str:
            cur.append(ch)
            if ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
            cur.append(ch)
            continue
        if ch in '([':
            depth += 1
        elif ch in ')]':
            depth -= 1
        if ch == ',' and depth == 0:
            parts.append(''.join(cur).strip())
            cur = []
            continue
        cur.append(ch)
    tail = ''.join(cur).strip()
    if tail or parts:
        parts.append(tail)
    return parts


def join_continuations(lines):
    """Join `...`-continued lines. Returns [(first_lineno, code)]."""
    out = []
    pending = None
    for lineno, code in lines:
        stripped = code.rstrip()
        if pending is not None:
            first, text = pending
            pending = None
            code = text + ' ' + stripped.lstrip()
            lineno = first
            stripped = code.rstrip()
        if stripped.endswith('...'):
            pending = (lineno, stripped[:-3])
            continue
        out.append((lineno, code))
    if pending is not None:
        out.append(pending)
    return out


# ---------------------------------------------------------------------------------------------
# Program model
# ---------------------------------------------------------------------------------------------
class Method(object):
    def __init__(self, obj, name, line, is_pub):
        self.obj, self.name, self.line, self.is_pub = obj, name, line, is_pub
        self.low = name.lower()
        self.p = self.r = self.l = 0
        self.body = []
        self.inline = False
        self.sites = []
        self.temps = 0
        self.local_names = set()
        self.notes = []

    @property
    def key(self):
        return (self.obj.oid, self.low)

    def frame(self):
        return ANCHOR_LONGS + RETURN_SLOT_LONGS + self.p + self.r + self.l

    def root_frame(self):
        return ROOT_HEADER_LONGS + self.p + self.r + self.l

    def locals_longs(self):
        return self.l


class Site(object):
    def __init__(self, target, e, line, text, callee_name, args_text=None):
        self.target = target
        self.e = e
        self.line = line
        self.text = text
        self.callee_name = callee_name
        self.args_text = args_text or []


class Root(object):
    def __init__(self, obj, method_name, target, stack_text, line, kind='cogspin'):
        self.obj = obj
        self.method_name = method_name
        self.target = target
        self.stack_text = stack_text
        self.line = line
        self.kind = kind
        self.budget = None
        self.stack_symbol = None
        self.guards = []
        self.budget_note = ''


class Obj(object):
    def __init__(self, program, oid, path, display, visible):
        self.program, self.oid, self.path, self.display = program, oid, path, display
        self.visible = visible
        self.const_raw = {}
        self.const_memo = {}
        self.structs = {}
        self.children = {}
        self.methods = {}
        self.symbols = []       # ordered [(lowname, name, longs, line, section)] for VAR/DAT
        self.symbol_map = {}
        self.debug_mask = None

    def has_child(self, low):
        return low in self.children

    def const_value(self, name, seen=None):
        low = name.lower()
        if low in self.const_memo:
            return self.const_memo[low]
        seen = set(seen or ())
        if (self.oid, low) in seen:
            raise ConstUnknown('cycle at ' + name)
        seen.add((self.oid, low))
        builtins = {'true': -1, 'false': 0, 'posx': 0x7FFFFFFF, 'negx': -0x80000000}
        if low in builtins:
            return builtins[low]
        if low not in self.const_raw:
            raise ConstUnknown('unknown constant ' + name)
        raw = self.const_raw[low]
        value = raw if isinstance(raw, int) else eval_const(Parser(tokenize(raw), self).assign(), self, seen)
        self.const_memo[low] = value
        return value


class Program(object):
    def __init__(self, path, defines, debug_on):
        self.root_path = path
        self.defines = {d.lower() for d in defines}
        self.debug_on = debug_on
        self.exports = set()
        self.objects = {}
        self.warnings = []
        self.unresolved = []
        self.roots = []
        self.pasm_cogs = []
        self.next_oid = 1
        self.top = None
        self.predef = {'__propeller__', '__p2__', '__propeller2__', '__pnut_ts__'}
        if debug_on:
            self.predef.add('__debug__')

    def warn(self, msg):
        self.warnings.append(msg)

    def visible_for_child(self):
        return self.defines | self.exports | self.predef


# --- preprocessing --------------------------------------------------------------------------
DIRECTIVE_RE = re.compile(r"^\s*#\s*(define|undef|ifdef|ifndef|elseifdef|elseifndef|else|endif|error|warn|include|pragma)\b[ \t]*(.*)$", re.I)


def read_source(path):
    with open(path, encoding='utf-8', errors='replace') as handle:
        return handle.read().split('\n')


def preprocess(path, visible, exports, program):
    """visible: symbols defined on entry (-D, predefined, exports so far). Returns active
    [(lineno, raw)]. #define is local to this file; #pragma exportdef feeds `exports` and is NOT
    visible to #ifdef in the file that declares it (driver header :192)."""
    lines = read_source(path)
    defined = set(visible)
    stack = []
    out = []
    for lineno, raw in enumerate(lines, 1):
        m = DIRECTIVE_RE.match(raw)
        active = all(entry['on'] for entry in stack)
        if not m:
            if active:
                out.append((lineno, raw))
            continue
        d = m.group(1).lower()
        arg = re.split(r"[ \t'{]", m.group(2).strip(), maxsplit=1)[0] if m.group(2).strip() else ''
        sym = arg.lower()
        if d in ('ifdef', 'ifndef'):
            truth = (sym in defined) if d == 'ifdef' else (sym not in defined)
            stack.append({'on': active and truth, 'taken': truth, 'parent': active})
        elif d in ('elseifdef', 'elseifndef'):
            if not stack:
                raise ParseError('%s:%d: %s with no open conditional' % (path, lineno, d))
            entry = stack[-1]
            truth = (sym in defined) if d == 'elseifdef' else (sym not in defined)
            entry['on'] = entry['parent'] and not entry['taken'] and truth
            entry['taken'] = entry['taken'] or truth
        elif d == 'else':
            if not stack:
                raise ParseError('%s:%d: #else with no open conditional' % (path, lineno))
            entry = stack[-1]
            entry['on'] = entry['parent'] and not entry['taken']
            entry['taken'] = True
        elif d == 'endif':
            if not stack:
                raise ParseError('%s:%d: #endif with no open conditional' % (path, lineno))
            stack.pop()
        elif not active:
            continue
        elif d == 'define':
            defined.add(sym)
        elif d == 'undef':
            defined.discard(sym)
        elif d == 'pragma':
            parts = m.group(2).split()
            if len(parts) >= 2 and parts[0].lower() == 'exportdef':
                exports.add(parts[1].lower())
        elif d == 'include':
            program.warn('%s:%d: #include is not modelled by this tool' % (path, lineno))
        # error / warn: the compiler's concern
    if stack:
        raise ParseError('%s: unclosed conditional' % path)
    return out


def strip_comments(numbered):
    depth = 0
    out = []
    for lineno, raw in numbered:
        res = []
        in_str = False
        i = 0
        while i < len(raw):
            c = raw[i]
            if depth > 0:
                if c == '{':
                    depth += 1
                elif c == '}':
                    depth -= 1
                i += 1
                continue
            if in_str:
                res.append(c)
                if c == '"':
                    in_str = False
                i += 1
                continue
            if c == "'":
                break
            if c == '{':
                depth += 1
                i += 1
                continue
            if c == '"':
                in_str = True
            res.append(c)
            i += 1
        out.append((lineno, ''.join(res)))
    return out


SECTION_RE = re.compile(r'^\s*(con|obj|var|dat|pub|pri)\b(.*)$', re.I)


def split_sections(lines):
    sections, cur = [], None
    for lineno, code in lines:
        m = SECTION_RE.match(code)
        if m:
            cur = {'kind': m.group(1).lower(), 'line': lineno, 'header': m.group(2), 'lines': []}
            sections.append(cur)
            continue
        if cur is not None:
            cur['lines'].append((lineno, code))
    return sections


def resolve_object_file(program, parent_path, name):
    fname = name if name.lower().endswith('.spin2') else name + '.spin2'
    candidates = [os.path.join(os.path.dirname(parent_path), fname)]
    for inc in ('src', 'src/UTILS', 'src/DEMO', 'src/regression-tests'):
        candidates.append(os.path.join(inc, fname))
    for cand in candidates:
        if os.path.isfile(cand):
            return os.path.normpath(cand)
    return None


HDR_RE = re.compile(r'^\s*([A-Za-z_]\w*)\s*\(([^)]*)\)\s*(?::\s*([^|]*?))?\s*(?:\|\s*(.*?))?\s*$')
OBJ_RE = re.compile(r'^\s*([A-Za-z_]\w*)\s*(\[[^\]]*\])?\s*:\s*"([^"]+)"\s*(?:\|(.*))?$')


def load_object(program, path, overrides=None, display=None):
    visible = program.visible_for_child()
    key = (os.path.normpath(path), frozenset(visible), tuple(sorted((overrides or {}).items())))
    if key in program.objects:
        return program.objects[key]
    numbered = preprocess(path, visible, program.exports, program)
    code = strip_comments(numbered)
    oid = program.next_oid
    program.next_oid += 1
    obj = Obj(program, oid, path, display or os.path.basename(path)[:-6], visible)
    program.objects[key] = obj
    sections = split_sections(code)
    for sec in sections:
        if sec['kind'] == 'con':
            parse_con(obj, sec)
    if overrides:
        for name, value in overrides.items():
            obj.const_raw[name.lower()] = value
            obj.const_memo.pop(name.lower(), None)
    for sec in sections:
        if sec['kind'] == 'obj':
            lines = join_continuations(sec['lines'])
            first = (sec['line'], sec['header']) if sec['header'].strip() else None
            for lineno, text in ([first] if first else []) + lines:
                if not text.strip():
                    continue
                m = OBJ_RE.match(text)
                if not m:
                    program.warn('%s:%d: cannot parse OBJ line: %s' % (path, lineno, text.strip()))
                    continue
                name, arr, fname, over_text = m.groups()
                child_path = resolve_object_file(program, path, fname)
                if child_path is None:
                    raise ParseError('%s:%d: cannot find object file %s' % (path, lineno, fname))
                child_over = {}
                if over_text:
                    for item in split_top_level(over_text):
                        if '=' in item:
                            k, v = item.split('=', 1)
                            try:
                                child_over[k.strip()] = eval_const(Parser(tokenize(v), obj).assign(), obj)
                            except (ConstUnknown, ParseError):
                                program.warn('%s:%d: override %s not resolved' % (path, lineno, item))
                child = load_object(program, child_path, child_over, name)
                obj.children[name.lower()] = child
    # After the children exist: a DAT count or a local's size can name a child object's constant.
    for sec in sections:
        if sec['kind'] == 'var':
            parse_var(obj, sec)
        elif sec['kind'] == 'dat':
            parse_dat(obj, sec)
        elif sec['kind'] in ('pub', 'pri'):
            parse_method_header(obj, sec)
    return obj


# --- CON / VAR / DAT ----------------------------------------------------------------------
def parse_con(obj, sec):
    lines = join_continuations(([(sec['line'], sec['header'])] if sec['header'].strip() else []) + sec['lines'])
    enum_val = None
    enum_step = 1
    for lineno, text in lines:
        text = text.strip()
        if not text:
            continue
        if re.match(r'^struct\b', text, re.I):
            parse_struct(obj, text, lineno)
            continue
        for item in split_top_level(text):
            if not item:
                continue
            if item.startswith('#'):
                m = re.match(r'^#\s*(.+?)\s*(?:\[(.*)\])?\s*$', item)
                if m:
                    try:
                        enum_val = eval_const(Parser(tokenize(m.group(1)), obj).assign(), obj)
                        enum_step = (eval_const(Parser(tokenize(m.group(2)), obj).assign(), obj)
                                     if m.group(2) else 1)
                    except (ConstUnknown, ParseError):
                        obj.program.warn('%s:%d: enumeration start not resolved: %s' % (obj.path, lineno, item))
                        enum_val = None
                continue
            m = re.match(r'^([A-Za-z_]\w*)\s*=\s*(.+)$', item)
            if m:
                obj.const_raw[m.group(1).lower()] = m.group(2)
                continue
            m = re.match(r'^([A-Za-z_]\w*)\s*(?:\[(.*)\])?$', item)
            if m and enum_val is not None:
                obj.const_raw[m.group(1).lower()] = enum_val
                count = 1
                if m.group(2):
                    try:
                        count = eval_const(Parser(tokenize(m.group(2)), obj).assign(), obj)
                    except (ConstUnknown, ParseError):
                        count = 1
                enum_val += enum_step * count
    try:
        obj.debug_mask = obj.const_value('DEBUG_MASK')
    except (ConstUnknown, ParseError):
        pass


def parse_struct(obj, text, lineno):
    m = re.match(r'^struct\s+([A-Za-z_]\w*)\s*\((.*)\)\s*$', text, re.I)
    if not m:
        obj.program.warn('%s:%d: cannot parse STRUCT' % (obj.path, lineno))
        return
    total = 0
    for item in split_top_level(m.group(2)):
        size = sized_item_bytes(obj, item, lineno, default_type='long', member=True)
        if size is None:
            obj.program.warn('%s:%d: STRUCT member not resolved: %s' % (obj.path, lineno, item))
            return
        total += size
    obj.structs[m.group(1).lower()] = total


def sized_item_bytes(obj, item, lineno, default_type='long', member=False):
    """Bytes occupied by `TYPE name[count]`. None when it cannot be resolved."""
    item = item.strip()
    m = re.match(r'^(\^?)\s*([A-Za-z_]\w*)\s+([A-Za-z_]\w*)\s*(?:\[(.*)\])?$', item)
    pointer, typ, name, countexpr = None, None, None, None
    if m:
        pointer, typ, name, countexpr = m.groups()
    else:
        m2 = re.match(r'^(\^?)\s*([A-Za-z_]\w*)\s*(?:\[(.*)\])?$', item)
        if not m2:
            return None
        pointer, name, countexpr = m2.groups()
        typ = default_type
    count = 1
    if countexpr is not None and countexpr.strip():
        try:
            count = eval_const(Parser(tokenize(countexpr), obj).assign(), obj)
        except (ConstUnknown, ParseError):
            return None
    low = typ.lower()
    if pointer:
        return 4 * count
    if low == 'byte':
        return count
    if low == 'word':
        return 2 * count
    if low == 'long':
        return 4 * count
    if low in obj.structs:
        return obj.structs[low] * count
    return 4 * count


def parse_var(obj, sec):
    lines = join_continuations(([(sec['line'], sec['header'])] if sec['header'].strip() else []) + sec['lines'])
    for lineno, text in lines:
        text = text.strip()
        if not text:
            continue
        m = re.match(r'^(byte|word|long)\b(.*)$', text, re.I)
        if m:
            typ = m.group(1).lower()
            rest = m.group(2)
            for item in split_top_level(rest):
                nm = re.match(r'^([A-Za-z_]\w*)', item.strip())
                if nm:
                    size = sized_item_bytes(obj, typ + ' ' + item.strip(), lineno) or 0
                    add_symbol(obj, nm.group(1), size, lineno, 'VAR')
        else:
            nm = re.match(r'^([A-Za-z_]\w*)', text)
            if nm:
                size = sized_item_bytes(obj, text, lineno) or 0
                add_symbol(obj, nm.group(1), size, lineno, 'VAR')


def add_symbol(obj, name, size_bytes, lineno, section):
    longs = (size_bytes + 3) // 4
    entry = {'low': name.lower(), 'name': name, 'longs': longs, 'bytes': size_bytes, 'line': lineno,
             'section': section}
    obj.symbols.append(entry)
    obj.symbol_map.setdefault(name.lower(), entry)


DAT_LABEL_RE = re.compile(r'^\s*(\.?[A-Za-z_]\w*)\s+(byte|word|long)\b(.*)$', re.I)
DAT_ANON_RE = re.compile(r'^\s*(byte|word|long)\b(.*)$', re.I)


def dat_item_longs(obj, rest, typ, lineno):
    unit = {'byte': 1, 'word': 2, 'long': 4}[typ]
    total = 0
    for item in split_top_level(rest):
        item = item.strip()
        if not item:
            continue
        m = re.match(r'^(.*)\[(.*)\]\s*$', item)
        count = 1
        if m:
            try:
                count = eval_const(Parser(tokenize(m.group(2)), obj).assign(), obj)
            except (ConstUnknown, ParseError):
                obj.program.warn('%s:%d: DAT count not resolved: %s' % (obj.path, lineno, m.group(2)))
                count = 1
        total += count * unit
    return total


def parse_dat(obj, sec):
    last = None
    for lineno, text in sec['lines']:
        if not text.strip():
            continue
        m = DAT_LABEL_RE.match(text)
        if m and m.group(1).lower() not in ('byte', 'word', 'long'):
            size = dat_item_longs(obj, m.group(3), m.group(2).lower(), lineno)
            add_symbol(obj, m.group(1), size, lineno, 'DAT')
            last = obj.symbols[-1]
            continue
        m = DAT_ANON_RE.match(text)
        if m and last is not None:
            size = dat_item_longs(obj, m.group(2), m.group(1).lower(), lineno)
            last['bytes'] += size
            last['longs'] = (last['bytes'] + 3) // 4
            continue
        m = re.match(r'^\s*([A-Za-z_]\w*)\s*$', text)
        if m and m.group(1).lower() not in ('byte', 'word', 'long', 'alignl', 'alignw', 'org', 'orgh', 'orgf', 'fit', 'end'):
            add_symbol(obj, m.group(1), 0, lineno, 'DAT')
            last = obj.symbols[-1]
            continue
        last = last if m is None and DAT_ANON_RE.match(text) else None if not m else last


def parse_method_header(obj, sec):
    is_pub = sec['kind'] == 'pub'
    lines = join_continuations([(sec['line'], sec['header'])] + sec['lines'])
    header_line, header = lines[0]
    m = HDR_RE.match(header)
    if not m:
        obj.program.warn('%s:%d: cannot parse method header: %s' % (obj.path, header_line, header.strip()))
        return
    name = m.group(1)
    method = Method(obj, name, header_line, is_pub)
    method.body = lines[1:]
    params = [p for p in split_top_level(m.group(2)) if p]
    results = [r for r in split_top_level(m.group(3) or '') if r]
    local_items = [l for l in split_top_level(m.group(4) or '') if l]
    method.p = len(params)
    method.r = len(results)
    locals_bytes = 0
    for item in params + results:
        nm = re.search(r'([A-Za-z_]\w*)\s*(?:\[.*\])?$', item)
        if nm:
            method.local_names.add(nm.group(1).lower())
    for item in local_items:
        nm = re.search(r'([A-Za-z_]\w*)\s*(?:\[.*\])?$', item)
        if nm:
            method.local_names.add(nm.group(1).lower())
        size = sized_item_bytes(obj, item, header_line)
        if size is None:
            obj.program.warn('%s:%d: local size not resolved: %s' % (obj.path, header_line, item))
            size = 4
        locals_bytes += size
    # The compiler packs a method's locals end to end, one byte-counted run, with no alignment
    # between them, and reserves whole longs for the total: verified against the rfvar locals
    # count of 5 probe shapes and of every method in the 9 roster builds by check_map().
    method.l = (locals_bytes + 3) // 4
    if name.lower() in obj.methods:
        obj.program.warn('%s:%d: duplicate method %s' % (obj.path, header_line, name))
    obj.methods[name.lower()] = method


# --- statement walk and stack simulation ---------------------------------------------------------
class Sim(object):
    def __init__(self, analyser, method, line, text, hub, xlive):
        self.an, self.method, self.line, self.text = analyser, method, line, text
        self.hub, self.xlive = hub, xlive
        self.obj = method.obj

    def note(self):
        self.method.temps = max(self.method.temps, self.hub)

    def push(self):
        if self.xlive:
            self.hub += 1
        self.xlive = True
        self.note()

    def consume(self, count):
        for _ in range(count):
            if self.hub > 0:
                self.hub -= 1
            else:
                self.xlive = False

    def sim(self, node, discard=False):
        if node is None:
            return
        k = node.k
        if k in ('num', 'str'):
            self.push()
        elif k == 'var':
            for idx in node.y or []:
                self.sim(idx)
            self.consume(len(node.y or []))
            self.push()
        elif k == 'field':
            if node.z is not None:
                self.sim(node.z)
                self.consume(1)
            self.push()
        elif k == 'member':
            self.sim(node.x)
        elif k == 'bitfield':
            self.sim(node.x)
            for idx in node.y or []:
                self.sim(idx)
            self.consume(len(node.y or []))
        elif k == 'postfix':
            self.sim(node.x)
        elif k == 'unary':
            self.sim(node.y)
        elif k == 'binary':
            self.sim(node.y)
            self.sim(node.z)
            self.consume(2)
            self.push()
        elif k == 'ternary':
            self.sim(node.x)
            self.consume(1)
            self.sim(node.y)
            self.consume(1)
            self.sim(node.z)
        elif k == 'assign':
            self.sim_assign(node, discard)
            return
        elif k == 'call':
            self.sim_call(node, discard)
            return
        elif k == 'multi':
            self.sim_multi(node)
            return
        else:
            raise ParseError('cannot simulate node %s' % k)
        if discard:
            self.consume(1)

    def lhs_indices(self, lhs):
        if lhs is None:
            return []
        if lhs.k == 'var':
            return list(lhs.y or [])
        if lhs.k == 'bitfield':
            return self.lhs_indices(lhs.x) + list(lhs.y or [])
        if lhs.k == 'member':
            return self.lhs_indices(lhs.x)
        if lhs.k == 'postfix':
            return self.lhs_indices(lhs.x)
        return []

    def sim_assign(self, node, discard):
        self.sim(node.z)
        idxs = self.lhs_indices(node.y)
        for idx in idxs:
            self.sim(idx)
        self.consume(len(idxs))
        if discard:
            self.consume(1)

    def sim_multi(self, node):
        rhs = node.x
        lhs = node.y
        if len(rhs) == 1 and rhs[0].k == 'call':
            extra = 0
            callee = self.an.resolve_call(self.obj, rhs[0].x, self.method)
            if isinstance(callee, Method):
                extra = callee.r - 1
            elif rhs[0].x.get('suffix'):
                extra = int(rhs[0].x['suffix'], 0) - 1
            self.sim(rhs[0])
            for _ in range(max(extra, 0)):
                self.push()
        else:
            for item in rhs:
                self.sim(item)
        for item in lhs:
            idxs = self.lhs_indices(item)
            for idx in idxs:
                self.sim(idx)
            self.consume(len(idxs))
            self.consume(1)

    def arg_texts(self, rec):
        toks = rec['toks']
        return [tok_text(toks[start:end]) for start, end in rec['slices']]

    def sim_call(self, node, discard):
        rec = node.x
        name = rec['name']
        low = name.lower()
        target = self.an.resolve_call(self.obj, rec, self.method)
        if target == 'builtin' or (rec['obj'] is None and low in BUILTINS and not isinstance(target, Method)):
            self.sim_builtin(rec, low, discard)
            return
        e = self.hub
        saved_hub, saved_x = self.hub, self.xlive
        self.method.sites.append(Site(target if isinstance(target, Method) else None, e, self.line,
                                      self.text, name, self.arg_texts(rec)))
        if not isinstance(target, Method):
            self.an.note_unresolved(self.method, name, self.line, self.text, target)
        self.hub += ANCHOR_LONGS
        self.xlive = True
        self.note()
        for arg in rec['args']:
            self.sim(arg)
        if rec['objidx'] is not None:
            self.sim(rec['objidx'])
        self.hub, self.xlive = saved_hub, saved_x
        if not discard:
            self.push()

    def sim_builtin(self, rec, low, discard):
        args = rec['args']
        if low in ('cogspin', 'coginit') and len(args) >= 3:
            self.sim_cogspin(rec, low, args, discard)
            return
        for arg in args:
            self.sim(arg)
        self.consume(len(args))
        if not discard:
            self.push()

    def sim_cogspin(self, rec, low, args, discard):
        # COGSPIN(cog, method(params), stackaddr): the method is not called here. Its parameters
        # and a method pointer are pushed; the interpreter builds the new cog's stack
        # (build_stack, Spin2_interpreter.spin2:1912-1932).
        self.sim(args[0])
        inner = args[1]
        pushed = 1
        target = None
        target_name = None
        if inner.k == 'call':
            target = self.an.resolve_call(self.obj, inner.x, self.method)
            target_name = inner.x['name']
            for sub in inner.x['args']:
                self.sim(sub)
                pushed += 1
        else:
            self.sim(inner)
            pushed += 1
        self.sim(args[2])
        pushed += 1
        self.consume(pushed)
        if not discard:
            self.push()
        texts = self.arg_texts(rec)
        stack_text = texts[2] if len(texts) > 2 else ''
        if low == 'coginit' and not isinstance(target, Method):
            self.an.program.pasm_cogs.append((self.method, self.line, self.text))
            return
        if isinstance(target, Method):
            self.an.program.roots.append(Root(self.obj, target_name, target, stack_text, self.line))
        else:
            self.an.program.warn('%s:%d: COGSPIN target not resolved: %s' % (self.obj.path, self.line, self.text.strip()))


class Analyser(object):
    def __init__(self, program):
        self.program = program

    def note_unresolved(self, method, name, line, text, target):
        self.program.unresolved.append({'method': method, 'name': name, 'line': line, 'text': text.strip(),
                                        'kind': 'method pointer' if target == 'indirect' else 'unknown name'})

    def resolve_call(self, obj, rec, method):
        name = rec['name']
        low = name.lower()
        if rec.get('indirect'):
            return 'indirect'
        if rec['obj']:
            child = obj.children.get(rec['obj'])
            if child is None:
                return 'unknown'
            found = child.methods.get(low)
            return found if found is not None else 'unknown'
        if low in obj.methods:
            return obj.methods[low]
        if low in BUILTINS:
            return 'builtin'
        if low in method.local_names or low in obj.symbol_map:
            return 'indirect'
        return 'unknown'

    def debug_compiled(self, obj, channel_toks):
        if not self.program.debug_on:
            return False
        if channel_toks is None:
            return True
        if obj.debug_mask is None:
            return True
        try:
            channel = eval_const(Parser(channel_toks + [('eof', '')], obj).assign(), obj)
        except (ConstUnknown, ParseError):
            return True
        return bool(obj.debug_mask & (1 << channel))

    def walk_method(self, method):
        lines = list(method.body)
        blocks = []
        in_asm = False
        for lineno, code in lines:
            raw = code.expandtabs(8)
            if not raw.strip():
                continue
            indent = len(raw) - len(raw.lstrip())
            text = raw.strip()
            if in_asm:
                if re.match(r'^end\b', text, re.I):
                    in_asm = False
                continue
            if re.match(r'^org[fh]?\b', text, re.I):
                in_asm = True
                method.inline = True
                continue
            while blocks and indent <= blocks[-1]['indent']:
                blocks.pop()
            try:
                self.statement(method, blocks, indent, text, lineno, code)
            except ParseError as exc:
                self.program.warn('%s:%d: %s in %s (statement scanned for calls only): %s'
                                  % (method.obj.path, lineno, exc, method.name, text))
                self.fallback_scan(method, blocks, text, lineno)

    def items(self, blocks):
        return sum(b['items'] for b in blocks)

    def base_state(self, blocks):
        n = self.items(blocks)
        return max(n - 1, 0), n > 0

    def fallback_scan(self, method, blocks, text, lineno):
        try:
            toks = tokenize(text)
        except ParseError:
            return
        hub, _ = self.base_state(blocks)
        for i in range(len(toks) - 1):
            if toks[i][0] == 'id' and toks[i + 1] == ('op', '('):
                low = toks[i][1].lower()
                if low in method.obj.methods:
                    method.sites.append(Site(method.obj.methods[low], hub, lineno, text, toks[i][1]))

    def run_sim(self, method, blocks, lineno, code, node):
        sim = self.make_sim(method, blocks, lineno, code)
        sim.sim(node, discard=True)

    def statement(self, method, blocks, indent, text, lineno, code):
        low_first = re.match(r'^[A-Za-z_]\w*', text)
        first = low_first.group(0).lower() if low_first else ''
        # case values are recognised by indent, before anything else
        if blocks and blocks[-1]['kind'] == 'case':
            block = blocks[-1]
            if block['child'] is None:
                block['child'] = indent
            if indent == block['child']:
                self.case_value_line(method, blocks, text, lineno, code)
                return
        toks = tokenize(text)
        if first in ('if', 'ifnot', 'elseif', 'elseifnot', 'while', 'until'):
            p = Parser(toks[1:], method.obj)
            node = p.assign()
            self.run_sim(method, blocks, lineno, code, node)
            return
        if first == 'else':
            return
        if first == 'repeat':
            self.repeat_stmt(method, blocks, indent, toks, lineno, code)
            return
        if first in ('case', 'case_fast'):
            p = Parser(toks[1:], method.obj)
            node = p.assign()
            items = CASE_FAST_ITEMS if first == 'case_fast' else CASE_ITEMS
            sim = self.make_sim(method, blocks, lineno, code)
            if first == 'case':
                sim.push()
            sim.sim(node)
            blocks.append({'indent': indent, 'kind': 'case', 'items': items, 'child': None})
            return
        if first in ('return', 'abort'):
            rest = toks[1:]
            if rest and rest[0][0] != 'eof':
                sim = self.make_sim(method, blocks, lineno, code)
                for item in self.parse_exprlist(rest, method.obj):
                    sim.sim(item)
                sim.consume(len(self.parse_exprlist(rest, method.obj)))
            return
        if first in ('quit', 'next'):
            return
        if first == 'debug':
            self.debug_stmt(method, blocks, toks, lineno, code)
            return
        self.expression_statement(method, blocks, toks, lineno, code)

    def make_sim(self, method, blocks, lineno, code):
        hub, xlive = self.base_state(blocks)
        sim = Sim(self, method, lineno, code, hub, xlive)
        sim.note()
        return sim

    def parse_exprlist(self, toks, obj):
        p = Parser(toks, obj)
        items = [p.assign()]
        while p.accept_op(','):
            items.append(p.assign())
        return items

    def expression_statement(self, method, blocks, toks, lineno, code):
        p = Parser(toks, method.obj)
        items = [p.ternary()]
        if p.isop(','):
            while p.accept_op(','):
                items.append(p.ternary())
            if not p.accept_op(':='):
                raise ParseError('expected := after a multiple assignment list')
            rhs = [p.ternary()]
            while p.accept_op(','):
                rhs.append(p.ternary())
            sim = self.make_sim(method, blocks, lineno, code)
            sim.sim(N('multi', rhs, items))
            return
        node = items[0]
        tok = p.peek()
        if tok[0] == 'op' and tok[1] in ASSIGN_OPS:
            p.advance()
            right = p.assign()
            node = N('assign', tok[1], node, right)
        sim = self.make_sim(method, blocks, lineno, code)
        sim.sim(node, discard=True)

    def repeat_stmt(self, method, blocks, indent, toks, lineno, code):
        p = Parser(toks[1:], method.obj)
        kind = 'infinite'
        sim = self.make_sim(method, blocks, lineno, code)
        if not p.at_end():
            if p.isword('while') or p.isword('until'):
                p.advance()
                sim.sim(p.assign())
                sim.consume(1)
            else:
                first = p.assign()
                if p.isword('from'):
                    kind = 'var'
                    p.advance()
                    a = p.assign()
                    if not p.isword('to'):
                        raise ParseError('expected TO in REPEAT')
                    p.advance()
                    b = p.assign()
                    step = None
                    if p.isword('step'):
                        p.advance()
                        step = p.assign()
                    # compile order per repvari's comment (:336-341): address, terminal, delta, initial
                    sim.push()
                    sim.sim(b)
                    if step is not None:
                        sim.sim(step)
                    else:
                        sim.push()
                    sim.sim(a)
                else:
                    kind = 'count'
                    sim.sim(first)
        items = {'var': FROM_TO_ITEMS, 'count': COUNT_ITEMS, 'infinite': 0}[kind]
        blocks.append({'indent': indent, 'kind': 'repeat', 'items': items, 'child': None})

    def case_value_line(self, method, blocks, text, lineno, code):
        toks = tokenize(text)
        depth = 0
        split = None
        questions = 0
        for i, tok in enumerate(toks):
            if tok[0] == 'op' and tok[1] in '([':
                depth += 1
            elif tok[0] == 'op' and tok[1] in ')]':
                depth -= 1
            elif tok == ('op', '?') and depth == 0:
                questions += 1
            elif tok == ('op', ':') and depth == 0:
                if questions:
                    questions -= 1
                else:
                    split = i
                    break
        if split is None:
            raise ParseError('case value line with no ":"')
        value_toks = toks[:split] + [('eof', '')]
        items = self.items(blocks)
        hub = max(items - 1, 0)
        xlive = items > 0
        if not (len(value_toks) == 2 and value_toks[0][1].lower() == 'other'):
            sim = Sim(self, method, lineno, code, hub, xlive)
            p = Parser(value_toks, method.obj)
            nodes = [p.range_expr()]
            while p.accept_op(','):
                nodes.append(p.range_expr())
            for node in nodes:
                sim.sim(node)
                sim.consume(1)
        rest = toks[split + 1:]
        if rest and rest[0][0] != 'eof':
            rest_text = tok_text(rest)
            self.statement(method, blocks, blocks[-1]['indent'] + 1000, rest_text, lineno, code)

    def debug_stmt(self, method, blocks, toks, lineno, code):
        obj = method.obj
        i = 1
        channel = None
        if toks[i] == ('op', '['):
            depth = 0
            j = i
            while toks[j][0] != 'eof':
                if toks[j] == ('op', '['):
                    depth += 1
                elif toks[j] == ('op', ']'):
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            channel = toks[i + 1:j]
            i = j + 1
        if toks[i] != ('op', '('):
            return
        if not self.debug_compiled(obj, channel):
            return
        p = Parser(toks[i:], obj, in_debug=True)
        p.expect_op('(')
        args = []
        if not p.isop(')'):
            while True:
                args.append(p.assign())
                if not p.accept_op(','):
                    break
        p.expect_op(')')
        sim = self.make_sim(method, blocks, lineno, code)
        saved = (sim.hub, sim.xlive)
        for arg in args:
            self.sim_debug_arg(sim, arg)
        sim.note()
        sim.hub, sim.xlive = saved

    def sim_debug_arg(self, sim, arg):
        if arg.k == 'str':
            return
        if arg.k == 'call':
            name = arg.x['name']
            target = self.resolve_call(sim.obj, arg.x, sim.method)
            if DEBUG_FN_RE.match(name) and not isinstance(target, Method):
                for sub in arg.x['args']:
                    sim.sim(sub)
                return
        sim.sim(arg)

    def analyse(self):
        seen = set()
        for obj in list(self.program.objects.values()):
            if id(obj) in seen:
                continue
            seen.add(id(obj))
            for method in obj.methods.values():
                self.walk_method(method)


# ---------------------------------------------------------------------------------------------
# Graph, cycles, worst-case depth
# ---------------------------------------------------------------------------------------------
def method_edges(method):
    return [site.target for site in method.sites if site.target is not None]


def reachable_from(root):
    seen = {}
    stack = [root]
    while stack:
        m = stack.pop()
        if m.key in seen:
            continue
        seen[m.key] = m
        stack.extend(method_edges(m))
    return seen


def strong_components(methods):
    """Tarjan over the given {key: method}. Returns SCCs of size > 1 or with a self edge."""
    index = {}
    low = {}
    on_stack = set()
    stack = []
    result = []
    counter = [0]

    def visit(m):
        work = [(m, iter(method_edges(m)))]
        index[m.key] = low[m.key] = counter[0]
        counter[0] += 1
        stack.append(m)
        on_stack.add(m.key)
        while work:
            node, edges = work[-1]
            advanced = False
            for target in edges:
                if target.key not in methods:
                    continue
                if target.key not in index:
                    index[target.key] = low[target.key] = counter[0]
                    counter[0] += 1
                    stack.append(target)
                    on_stack.add(target.key)
                    work.append((target, iter(method_edges(target))))
                    advanced = True
                    break
                if target.key in on_stack:
                    low[node.key] = min(low[node.key], index[target.key])
            if advanced:
                continue
            work.pop()
            if work:
                parent = work[-1][0]
                low[parent.key] = min(low[parent.key], low[node.key])
            if low[node.key] == index[node.key]:
                comp = []
                while True:
                    item = stack.pop()
                    on_stack.discard(item.key)
                    comp.append(item)
                    if item is node:
                        break
                if len(comp) > 1 or any(e.key == node.key for e in method_edges(node)):
                    result.append(comp)

    for m in list(methods.values()):
        if m.key not in index:
            visit(m)
    return result


def obj_label(obj):
    return os.path.basename(obj.path)[:-6]


def fname_line(method_or_obj, line):
    path = method_or_obj.obj.path if isinstance(method_or_obj, Method) else method_or_obj.path
    return '%s:%d' % (path, line)


class Depth(object):
    """Worst-case stack extent from each method, with the bounded recursion table applied."""

    def __init__(self, allowed_edges):
        self.allowed_edges = allowed_edges      # {(caller_low, callee_low): max}
        self.memo = {}
        self.cut_cycles = set()
        self.on_path = {}

    def state_key(self, state):
        return tuple(sorted(state.items()))

    def extent(self, method, frame):
        # inline PASM copies 16 longs starting at dbase (:2087-2127), so its reach is the frame's
        # header (7 for a call, 6 for a cog root) plus 16, whatever the method's own size
        if not method.inline:
            return frame
        header = frame - (method.p + method.r + method.l)
        return max(frame, header + INLINE_LONGS)

    def worst(self, method, state, frame):
        """Longs from this method's frame base to its deepest extent."""
        key = (method.key, self.state_key(state), frame)
        if key in self.memo:
            return self.memo[key]
        if key in self.on_path:
            self.cut_cycles.add(method.key)
            return (0, [])
        self.on_path[key] = True
        best = None
        for site in method.sites:
            if site.target is None:
                continue
            edge = (method.low, site.target.low)
            new_state = dict(state)
            if edge in self.allowed_edges:
                if state.get(edge, 0) >= self.allowed_edges[edge]:
                    continue
                new_state[edge] = state.get(edge, 0) + 1
            sub, chain = self.worst(site.target, new_state, site.target.frame())
            total = site.e + sub
            if best is None or total > best[0]:
                best = (total, [(site, sub)] + chain)
        del self.on_path[key]
        own = method.temps
        value = frame + max(own, best[0] if best else 0)
        value = max(value, self.extent(method, frame))
        chain = (best[1] if best and best[0] >= own else [])
        self.memo[key] = (value, chain)
        return (value, chain)

    def from_root(self, root):
        value, chain = self.worst(root.target, {}, root.target.root_frame())
        return value, chain

    def top_paths(self, root, n):
        out = []
        method = root.target
        frame = method.root_frame()
        for site in method.sites:
            if site.target is None:
                continue
            state = {}
            edge = (method.low, site.target.low)
            if edge in self.allowed_edges:
                state[edge] = 1
            sub, chain = self.worst(site.target, state, site.target.frame())
            out.append((frame + site.e + sub, site, chain))
        best_by_first = {}
        for total, site, chain in out:
            key = site.target.key
            if key not in best_by_first or total > best_by_first[key][0]:
                best_by_first[key] = (total, site, chain)
        ranked = sorted(best_by_first.values(), key=lambda item: -item[0])
        return ranked[:n]


def chain_text(root_method, chain):
    parts = [root_method.name]
    for site, _sub in chain:
        parts.append('%s(E=%d:%d)' % (site.target.name, site.e, site.line))
    return ' > '.join(parts)


def round_up(value, multiple):
    return ((value + multiple - 1) // multiple) * multiple


def required_for(peak):
    return round_up(peak + HEADROOM_LONGS, ROUND_TO_LONGS)


WORKER_STACK_CALL = re.compile(r'workerStack\s*\(\s*@\s*([A-Za-z_]\w*)[^,]*,[^,]*,\s*([A-Za-z_]\w*|\d[\d_]*)\s*\)',
                               re.I)


def stack_argument_text(root):
    """The COGSPIN stack argument as the launch sees it. A call to a method of the launching object
    (cogspin(c, f(), myStack(c))) is read through: the text of that method's body stands for it."""
    text = root.stack_text
    m = re.match(r'\s*([A-Za-z_]\w*)\s*\(', text)
    if m and '@' not in text:
        method = root.obj.methods.get(m.group(1).lower())
        if method is not None:
            return ' '.join(code for _, code in method.body)
    return text


def resolve_stack_symbol(root, program):
    """Find the declared stack and its size from the COGSPIN stack argument text."""
    obj = root.obj
    text = stack_argument_text(root)
    m = re.search(r'@\s*([A-Za-z_]\w*)', text)
    if not m:
        root.budget_note = 'stack argument not resolved: ' + text
        return
    name = m.group(1)
    entry = obj.symbol_map.get(name.lower())
    if entry is None:
        for child in obj.children.values():
            if name.lower() in child.symbol_map:
                entry = child.symbol_map[name.lower()]
                obj = child
                break
    if entry is None:
        root.budget_note = 'stack symbol %s not found' % name
        return
    root.stack_symbol = entry
    budget = entry['longs']
    bracket = re.search(r'@\s*' + re.escape(name) + r'\s*\[(.*)\]', text)
    if bracket:
        # a per-cog slice: the index multiplies a constant stride
        stride = re.search(r'\*\s*([A-Za-z_]\w*|\d[\d_]*)\s*\)?\s*$', bracket.group(1).strip()) \
            or re.search(r'([A-Za-z_]\w*|\d[\d_]*)\s*\*', bracket.group(1))
        if stride:
            try:
                value = eval_const(Parser(tokenize(stride.group(1)), obj).assign(), obj)
                budget = value
                root.budget_note = 'per-cog slice of %s' % entry['name']
            except (ConstUnknown, ParseError):
                pass
    # the framework's utils.workerStack(@array, idx, nLongs) hands one worker nLongs of the array;
    # where the argument names more than one such call (a method choosing between arrays), the least
    slices = []
    for call in WORKER_STACK_CALL.finditer(text):
        try:
            slices.append(eval_const(Parser(tokenize(call.group(2)), obj).assign(), obj))
        except (ConstUnknown, ParseError):
            slices = []
            break
    if slices:
        budget = min(slices)
        root.budget_note = 'per-worker slice of %s (workerStack)' % entry['name']
    root.budget = budget
    root.obj_of_stack = obj
    # guards: consecutive declarations after the stack whose names say guard or end mark
    syms = obj.symbols
    idx = syms.index(entry)
    guards = []
    for later in syms[idx + 1:]:
        if re.search(r'(guard|end_?mark|sentinel)', later['low']) or re.search(r'(guard)', later['name'], re.I):
            guards.append(later)
            continue
        break
    root.guards = guards


GUARD_CHECK_METHODS = {'isstackguardintact', 'checkstack', 'isbyteguardintact', 'firstcorruptoffset', 'checkstackguard'}


def guard_table(program, root):
    """One row per guard of this stack, or a single (none) row. A guard counts as READ if its name
    appears in a method body of the object that declares it, in a non-write position, or -- for
    the long immediately after the stack, the end mark -- if that object passes the stack's address
    to a method that reaches a guard checker (isp_stack_check reads LONG[pStack][nLongs] from the
    pointer it was given). A DAT or VAR name means nothing outside its own object, so a same-named
    stack in another object is not this stack."""
    if not root.guards:
        return [{'guard': '(none)', 'status': 'NO GUARD', 'where': '-'}]
    stack_low = root.stack_symbol['low'] if root.stack_symbol else None
    owner = getattr(root, 'obj_of_stack', root.obj)
    rows = []
    for position, guard in enumerate(root.guards):
        by_name = []
        by_pointer = []
        for method in owner.methods.values():
            for lineno, code in method.body:
                if re.search(r'\b' + re.escape(guard['low']) + r'\b', code.lower()):
                    use = classify_guard_use(code, guard['low'])
                    if use == 'read':
                        by_name.append('%s:%d' % (rel(owner.path), lineno))
            if position == 0 and stack_low:
                for site in method.sites:
                    if site.target is None:
                        continue
                    joined = ' '.join(site.args_text).lower()
                    if re.search(r'@\s*' + re.escape(stack_low) + r'\b', joined) and reaches_checker(site.target):
                        by_pointer.append('%s:%d (%s, by pointer)' % (rel(owner.path), site.line, site.callee_name))
        reads = by_name + by_pointer
        status = 'READ' if reads else 'NEVER READ'
        where = reads[0] if reads else '-'
        if len(reads) > 1:
            where += ' (+%d more)' % (len(reads) - 1)
        rows.append({'guard': guard['name'], 'status': status, 'where': where})
    return rows


def classify_guard_use(code, guard):
    low = code.lower().replace(' ', '')
    g = guard.lower()
    if re.search(r'\b(bytefill|wordfill|longfill)\(@' + re.escape(g) + r'\b', low):
        return 'write (fill)'
    if re.search(r'\b' + re.escape(g) + r'(\[[^]]*\])?:=', low):
        return 'write'
    return 'read'


def reaches_checker(method):
    for m in reachable_from(method).values():
        if m.low in GUARD_CHECK_METHODS:
            return True
    return False


def unique_objects(program):
    seen = []
    for obj in program.objects.values():
        if not any(o is obj for o in seen):
            seen.append(obj)
    return seen


def rel(path):
    return os.path.relpath(path)


# ---------------------------------------------------------------------------------------------
# Build analysis
# ---------------------------------------------------------------------------------------------
class Build(object):
    pass


def analyse_build(path, defines, debug_on=True):
    program = Program(path, defines, debug_on)
    program.top = load_object(program, path, display=os.path.basename(path)[:-6])
    analyser = Analyser(program)
    analyser.analyse()

    # the cog-0 entry: first PUB of the top object
    entry = next((m for m in program.top.methods.values() if m.is_pub), None)
    build = Build()
    build.path = path
    build.defines = defines
    build.program = program
    build.entry = entry
    allowed = {}
    for spec in ALLOWED_CYCLES:
        allowed[tuple(spec['entry_edge'])] = spec['max_entries']
    depth = Depth(allowed)

    for root in program.roots:
        resolve_stack_symbol(root, program)
    # The same COGSPIN target and stack can be launched from two places (or with several stack
    # slices); report each distinct (method, stack text) once.
    distinct = {}
    for root in program.roots:
        distinct.setdefault((root.target.key, root.stack_text), root)
    build.roots = list(distinct.values())

    all_methods = {}
    for root in build.roots:
        all_methods.update(reachable_from(root.target))
    if entry is not None:
        all_methods.update(reachable_from(entry))

    comps = strong_components(all_methods)
    build.cycles = []
    for comp in comps:
        names = {m.low for m in comp}
        objects = {obj_label(m.obj) for m in comp}
        matched = None
        for spec in ALLOWED_CYCLES:
            if names == spec['members'] and spec['object'] in objects:
                matched = spec
                break
        build.cycles.append({'members': sorted(m.name for m in comp), 'objects': sorted(objects),
                             'allowed': matched, 'comp': comp})
    build.unbounded = [c for c in build.cycles if c['allowed'] is None]

    build.stacks = []
    for root in build.roots:
        value, chain = depth.from_root(root)
        rec = {'root': root, 'peak': value, 'chain': chain,
               'budget': root.budget,
               'required': required_for(value)}
        # A root that makes no call of any kind (resolved, method pointer or unknown name) has no
        # depth the model cannot see: there is nothing for the headroom to cover.
        rec['leaf'] = not root.target.sites
        rec['pass'] = (root.budget is not None and value <= root.budget
                       and (rec['leaf'] or root.budget >= rec['required']))
        rec['margin'] = (root.budget - value) if root.budget is not None else None
        rec['top'] = depth.top_paths(root, TOP_N_PATHS)
        build.stacks.append(rec)

    build.depth = depth
    build.large_locals = large_local_methods(build, all_methods)
    return build


def large_local_methods(build, methods):
    roster = list(build.roots)
    if build.entry is not None:
        entry_root = Root(build.entry.obj, build.entry.name, build.entry, '', 0, kind='entry')
        roster.append(entry_root)
    reach = {}
    for root in roster:
        reach[id(root)] = set(reachable_from(root.target).keys())
    out = []
    for m in sorted(methods.values(), key=lambda x: (rel(x.obj.path), x.line)):
        if m.locals_longs() < LARGE_LOCALS_LONGS:
            continue
        reached_by = [r for r in roster if m.key in reach[id(r)]]
        on_worker = any(r.target.low == 'fs_worker' for r in reached_by)
        on_caller = any(r.target.low != 'fs_worker' for r in reached_by)
        placement = 'worker only' if on_worker and not on_caller else (
            'both' if on_worker and on_caller else 'caller cogs')
        in_cycle = any(any(cm.key == m.key for cm in c['comp']) for c in build.cycles)
        reentrant = 'yes (recursive)' if in_cycle else ('yes (reachable from %d cogs)' % len(reached_by)
                                                        if len(reached_by) > 1 else 'no')
        out.append({'method': m, 'placement': placement, 'reentrant': reentrant,
                    'reached_by': reached_by})
    return out


# ---------------------------------------------------------------------------------------------
# Path calibration
# ---------------------------------------------------------------------------------------------
def find_chain_step(method, name):
    low = name.lower()
    return [s for s in method.sites if s.target is not None and s.target.low == low]


def chain_depth(root_method, names):
    """Depth along one named chain: E at each step is the worst site in the caller that calls the
    named callee. Returns (depth, min_depth, steps) or (None, msg)."""
    if names[0].lower() != root_method.low:
        return None, 'chain does not start at root'
    total = root_method.root_frame()
    min_total = total
    cur = root_method
    steps = [(cur.name, total)]
    for name in names[1:]:
        sites = find_chain_step(cur, name)
        if not sites:
            return None, 'no call from %s to %s' % (cur.name, name)
        e = max(s.e for s in sites)
        e_min = min(s.e for s in sites)
        callee = sites[0].target
        frame = callee.frame()
        total += e + frame
        min_total += e_min + frame
        steps.append((callee.name, frame, e, e_min, sites[0].line))
        cur = callee
    # the deepest frame's own inline PASM extent, replacing its plain frame
    if cur.inline:
        extent = max(cur.frame(), INLINE_LONGS + ANCHOR_LONGS + RETURN_SLOT_LONGS)
        total += extent - cur.frame()
        min_total += extent - cur.frame()
    return (total, min_total, steps)


def find_root_method(build, low):
    for root in build.roots:
        if root.target.low == low:
            return root.target
    return None


def run_calibration(verbose=True, roster_cache=None):
    """Returns True when every worker path is within its band. Prints the table."""
    ok = True
    cache = roster_cache if roster_cache is not None else {}
    rows = []
    for spec in CALIBRATION:
        build = cache.get(spec['build']) or analyse_build(spec['build'], [])
        cache[spec['build']] = build
        root = find_root_method(build, spec['chain'][0].lower())
        if root is None:
            rows.append((spec['label'], spec['measured'], None, None, 'ROOT NOT FOUND'))
            ok = False
            continue
        result = chain_depth(root, spec['chain'])
        if result[0] is None:
            rows.append((spec['label'], spec['measured'], None, None, result[1]))
            ok = False
            continue
        predicted, min_pred, steps = result
        if spec['measured'] is None:
            rows.append((spec['label'], 'none', predicted, None,
                         'AWAITING RE-MEASUREMENT ON THE BOARD (%d was measured on the previous shape)'
                         % spec['previous_measured']))
        else:
            diff = predicted - spec['measured']
            within = abs(diff) <= spec['band']
            if not within:
                ok = False
            rows.append((spec['label'], spec['measured'], predicted, diff, 'within +-%d' % spec['band']
                         if within else 'OUTSIDE +-%d' % spec['band']))
        if verbose:
            print('  chain: ' + ' > '.join(s[0] if len(s) == 2 else '%s[+%d frame %d]' % (s[0], s[2], s[1]) for s in steps))
            print('  site E range along chain: worst-site total %d, best-site total %d' % (predicted, min_pred))
    print('  %-52s %8s %9s %6s  %s' % ('calibration point', 'measured', 'predicted', 'diff', 'verdict'))
    for label, measured, predicted, diff, verdict in rows:
        print('  %-52s %8s %9s %6s  %s' % (label, measured, predicted if predicted is not None else '?',
                                           '%+d' % diff if diff is not None else '-', verdict))
    awaiting = sum(1 for spec in CALIBRATION if spec['measured'] is None)
    if awaiting:
        print('  NOTE: %d of %d worker calibration points await a board measurement; until then '
              'the worker model is anchored on the rest.' % (awaiting, len(CALIBRATION)))
    # Suite-cog figures: the static worst case must be at or above what the board measured.
    print('  %-52s %8s %9s %6s  %s' % ('suite-cog point (static worst case vs measured)', 'measured', 'worst', 'excess', 'note'))
    for spec in SUITE_MEASURED:
        build = cache.get(spec['build']) or analyse_build(spec['build'], [])
        cache[spec['build']] = build
        match = next((s for s in build.stacks if s['root'].target.low == spec['root']), None)
        if match is None:
            print('  %-52s %8s %9s %6s  ROOT NOT FOUND' % (spec['label'], spec['measured'], '?', '?'))
            ok = False
            continue
        excess = match['peak'] - spec['measured']
        note = 'static worst case is at or above the measured run'
        if excess < 0:
            note = 'BELOW THE MEASURED DEPTH: the model misses something'
            ok = False
        print('  %-52s %8s %9s %6s  %s' % (spec['label'], spec['measured'], match['peak'], '%+d' % excess, note))
    return ok


# ---------------------------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------------------------
def describe_root(root):
    return root.target.name


def unresolved_on_path(build, root):
    """The number of unresolved call sites reachable from this stack's root."""
    reached = reachable_from(root.target)
    return sum(1 for item in build.program.unresolved if item['method'].key in reached)


def print_build(build, opts):
    print('== %s %s' % (rel(build.path), ('-D ' + ' -D '.join(build.defines)) if build.defines else '(no -D)'))
    prog = build.program
    fail = False
    print('   %-16s %-24s %6s %6s %6s %8s  %s' % ('stack (root)', 'declared as', 'budget', 'peak', 'margin', 'need', 'verdict'))
    for rec in build.stacks:
        root = rec['root']
        decl = root.stack_symbol['name'] if root.stack_symbol else root.stack_text
        unresolved_count = unresolved_on_path(build, root)
        if root.budget is None:
            verdict = 'UNKNOWN BUDGET: ' + root.budget_note
            fail = True
        elif rec['pass']:
            verdict = 'PASS'
            if root.budget < rec['required']:
                verdict += ' (no calls, so no unknown depth: peak fits, headroom does not apply)'
        else:
            verdict = 'FAIL (needs %d, has %d)' % (rec['required'], root.budget)
            fail = True
        if unresolved_count:
            verdict += '  [peak is a lower bound: %d unresolved call(s) on this stack]' % unresolved_count
        budget = root.budget if root.budget is not None else '?'
        margin = rec['margin'] if rec['margin'] is not None else '?'
        print('   %-16s %-24s %6s %6s %6s %8s  %s' % (describe_root(root), decl, budget, rec['peak'], margin, rec['required'], verdict))
        print('      deepest: %s' % chain_text(root.target, rec['chain']))
    print('   top %d paths per stack (one per first-hop callee):' % opts.get('top', TOP_N_PATHS))
    for rec in build.stacks:
        root = rec['root']
        print('    %s:' % describe_root(root))
        for total, site, chain in rec['top'][:opts.get('top', TOP_N_PATHS)]:
            print('      %4d  %s' % (total, chain_text(root.target, [(site, 0)] + chain)))
    if build.cycles:
        print('   recursion:')
        for c in build.cycles:
            if c['allowed']:
                print('      %s  BOUNDED: %s (%s; %s)' % (' -> '.join(c['members']), c['allowed']['bound_text'],
                                                          c['allowed']['why'], c['allowed']['cites']))
            else:
                print('      %s  *** UNBOUNDED ***' % ' -> '.join(c['members']))
                fail = True
    unresolved = {}
    for item in prog.unresolved:
        unresolved.setdefault((rel(item['method'].obj.path), item['line'], item['name'], item['kind']), item)
    if unresolved:
        print('   UNRESOLVED call targets (not followed; any depth below them is not counted):')
        for key in sorted(unresolved):
            path, line, name, kind = key
            print('      %s:%d  %s (%s) in %s' % (path, line, name, kind, unresolved[key]['method'].name))
    if prog.warnings:
        print('   parser warnings (%d):' % len(prog.warnings))
        for w in prog.warnings[:40]:
            print('      ' + w)
        if len(prog.warnings) > 40:
            print('      ... %d more' % (len(prog.warnings) - 40))
    print('   stack guards (P6):')
    print('      %-16s %-22s %-10s %s' % ('stack', 'guard', 'status', 'read at'))
    for rec in build.stacks:
        root = rec['root']
        for row in guard_table(prog, root):
            print('      %-16s %-22s %-10s %s' % (describe_root(root), row['guard'], row['status'], row['where']))
    if build.large_locals:
        print('   locals of 16 longs or more (placement by need):')
        print('      %-34s %5s  %-12s %-28s %s' % ('method', 'longs', 'runs on', 'can re-enter', 'where'))
        for rec in build.large_locals:
            m = rec['method']
            print('      %-34s %5d  %-12s %-28s %s:%d' % (m.name, m.locals_longs(), rec['placement'], rec['reentrant'], rel(m.obj.path), m.line))
    return fail


def parse_args(argv):
    import argparse
    parser = argparse.ArgumentParser(prog='check_stack_budget.sh', add_help=True,
                                     description='Static stack-budget analyser. See the wrapper header.')
    parser.add_argument('file', nargs='?', help='a program .spin2 (repo-relative)')
    parser.add_argument('-D', dest='defines', action='append', default=[], help='preprocessor symbol')
    parser.add_argument('--no-debug', action='store_true', help='model a build compiled without -d')
    parser.add_argument('--suites', action='store_true', help='every SD_RT_*_tests.spin2')
    parser.add_argument('--self-test', action='store_true', help='fixtures must fail correctly; calibration must hold')
    parser.add_argument('--top', type=int, default=TOP_N_PATHS, metavar='N', help='paths printed per stack (default %(default)s)')
    parser.add_argument('--map', help='a .map file; the .bin beside it is then read too')
    return parser.parse_args(argv)


def read_rfvar(data, pos):
    value = 0
    shift = 0
    while True:
        byte = data[pos]
        pos += 1
        value |= (byte & 0x7F) << shift
        shift += 7
        if not byte & 0x80:
            return value


def check_map(build, map_path):
    """Compare the analysis against the compiler's own output: the .map's method names and, when
    the .bin beside it exists, every method's locals count (the rfvar at the method's first
    bytecode, read by callgo at Spin2_interpreter.spin2:713-714) and its parameter and result
    counts (the method pointer table entry: results in bits 23:20, parameters in bits 30:24,
    :1570-1578). Returns a list of problems."""
    problems = []
    if not os.path.isfile(map_path):
        return ['map file not found: ' + map_path]
    with open(map_path, encoding='utf-8', errors='replace') as handle:
        content = handle.read()
    hub_base_match = re.search(r'Hub base\s+\$([0-9A-Fa-f]+)', content)
    hub_base = int(hub_base_match.group(1), 16) if hub_base_match else None
    bin_path = re.sub(r'\.map$', '.bin', map_path)
    image = None
    if hub_base is not None and os.path.isfile(bin_path):
        with open(bin_path, 'rb') as handle:
            image = handle.read()
    sections = re.split(r'^--- #\d+ (\S+) ---$', content, flags=re.M)
    map_methods = {}
    for i in range(1, len(sections), 2):
        name = sections[i]
        body = sections[i + 1]
        head = body.split('Methods', 1)
        if len(head) < 2:
            continue
        methods = {}
        for line in head[1].splitlines():
            m = re.match(r'^\s+([A-Z_0-9]+)\s+\+\$([0-9A-Fa-f]+)\s+\$([0-9A-Fa-f]+)\s*$', line)
            if m:
                methods[m.group(1).lower()] = (int(m.group(2), 16), int(m.group(3), 16))
            elif line.strip() in ('DAT', 'VAR') or line.startswith('  DAT'):
                break
            elif line.strip().startswith('Objects'):
                break
        map_methods[name.lower()] = methods
    checked = 0
    for obj in unique_objects(build.program):
        key = os.path.basename(obj.path).lower()
        if key not in map_methods:
            problems.append('object %s not present in map' % key)
            continue
        parsed = set(obj.methods.keys())
        only_parsed = parsed - set(map_methods[key].keys())
        only_map = set(map_methods[key].keys()) - parsed
        if only_parsed or only_map:
            problems.append('%s: parser-only %s, map-only %s' % (key, sorted(only_parsed), sorted(only_map)))
        if image is None:
            continue
        for low, method in obj.methods.items():
            if low not in map_methods[key]:
                continue
            offset, address = map_methods[key][low]
            file_pos = hub_base + address
            if file_pos >= len(image):
                problems.append('%s.%s: map address past the end of the binary' % (key, method.name))
                continue
            locals_longs = read_rfvar(image, file_pos)
            if locals_longs != method.l:
                problems.append('%s.%s: locals %d parsed, %d in the binary' % (key, method.name, method.l, locals_longs))
            # Find the method-pointer table entry: a long whose low 20 bits are this offset,
            # within the object's first longs (object header plus method table).
            base = hub_base + address - offset
            entry = None
            for slot in range(0, 4 * (len(map_methods[key]) + 64), 4):
                pos = base + slot
                if pos + 4 > len(image):
                    break
                value = image[pos] | image[pos + 1] << 8 | image[pos + 2] << 16 | image[pos + 3] << 24
                if (value & 0xFFFFF) == offset:
                    entry = value
                    break
            if entry is None:
                problems.append('%s.%s: no method table entry found at offset %x' % (key, method.name, offset))
                continue
            results = (entry >> 20) & 0xF
            params = (entry >> 24) & 0x7F
            if results != method.r or params != method.p:
                problems.append('%s.%s: P/R %d/%d parsed, %d/%d in the binary'
                                % (key, method.name, method.p, method.r, params, results))
            checked += 1
    build.map_checked = checked
    return problems


FIXTURE_DIR = 'tools/fixtures/stack_budget'


def run_self_test():
    print('== self-test: fixtures')
    ok = True
    tests = [
        # (file, exit-expected, {root: expected_peak}, required-output substring)
        ('fixture_frame_model.spin2', 0, {'roota': 38, 'rootb': 24, 'rootc': 17}, None),
        ('fixture_over_budget.spin2', 1, {'hungry': 15}, 'FAIL (needs'),
        ('fixture_unbounded_recursion.spin2', 1, {}, '*** UNBOUNDED ***'),
        ('fixture_leaf_root.spin2', 0, {'parked': 8}, 'headroom does not apply'),
        ('fixture_leaf_over_budget.spin2', 1, {'parkedbig': 26}, 'FAIL (needs'),
    ]
    for fname, want_exit, expected, needle in tests:
        path = os.path.join(FIXTURE_DIR, fname)
        build = analyse_build(path, [])
        result = print_build_capture(build)
        fail = result['fail']
        got_exit = 1 if fail else 0
        status = 'ok'
        if got_exit != want_exit:
            status = 'WRONG VERDICT (exit %d wanted %d)' % (got_exit, want_exit)
            ok = False
        for rec in build.stacks:
            name = rec['root'].target.name.lower()
            if name in expected and expected[name] is not None and rec['peak'] != expected[name]:
                status = 'WRONG DEPTH for %s: %d wanted %d' % (name, rec['peak'], expected[name])
                ok = False
        if needle is not None and needle not in result['text']:
            status = 'MISSING OUTPUT %r' % needle
            ok = False
        print('   %-40s exit %d  %s' % (fname, got_exit, status))
    print('== self-test: calibration (the tree must reproduce the bench)')
    if not run_calibration():
        ok = False
    print('RESULT: %s' % ('self-test PASS' if ok else 'self-test FAIL'))
    return ok


def print_build_capture(build):
    import io
    buf = io.StringIO()
    saved = sys.stdout
    sys.stdout = buf
    try:
        fail = print_build(build, {})
    finally:
        sys.stdout = saved
    return {'fail': fail, 'text': buf.getvalue()}


def main(argv):
    opts = parse_args(argv)
    if opts.self_test:
        return 0 if run_self_test() else 1
    files = []
    if opts.file:
        files = [opts.file]
    elif opts.suites:
        files = sorted(os.path.join('src/regression-tests', f) for f in os.listdir('src/regression-tests')
                       if f.startswith('SD_RT_') and f.endswith('_tests.spin2'))
    else:
        files = list(ROSTER)
    any_fail = False
    any_warning = False
    cache = {}
    for path in files:
        if not os.path.isfile(path):
            print('check_stack_budget: no such file: %s (give a repo-relative path)' % path, file=sys.stderr)
            return 2
        try:
            build = analyse_build(path, opts.defines, debug_on=not opts.no_debug)
        except (ParseError, ConstUnknown) as exc:
            print('COULD NOT ANALYSE %s: %s' % (path, exc), file=sys.stderr)
            return 2
        cache[path] = build
        fail = print_build(build, {'top': opts.top})
        if opts.map:
            problems = check_map(build, opts.map)
            if problems:
                print('   MAP CHECK DIFFERS:')
                for prob in problems:
                    print('      ' + prob)
                fail = True
            else:
                print('   map check: every parsed method name matches the compiler map; '
                      'P/R/L of %d methods match the binary' % getattr(build, 'map_checked', 0))
        any_fail = any_fail or fail
        any_warning = any_warning or bool(build.program.warnings)
        print('')
    if files == list(ROSTER):
        print('== calibration (the tree against the bench)')
        if not run_calibration(verbose=False, roster_cache=cache):
            any_fail = True
    print('')
    if any_fail:
        print('RESULT: FAIL -- at least one stack is over its budget, an unbounded recursion exists, '
              'a stack could not be sized, or calibration failed.')
        return 1
    if any_warning:
        print('RESULT: INCOMPLETE -- the parser could not model everything above (see its warnings). '
              'Treat the depths as a lower bound.')
        return 2
    print('RESULT: PASS -- every stack has its headroom.')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
