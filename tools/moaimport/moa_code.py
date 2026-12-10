"""Turn one Master of Arena (MoA-US) mission code file (FDAT 5n, linked at 0x800A0DD0) into a file Phantasma's
missions engine can run (loaded at 0x80097A38). Runs on the player's PC from their own discs; the result is game
code and never goes on GitHub (docs/no-game-code.md).

Same idea as tools/ac1import/mission_code.py (whose walk and address-site finder it reuses), plus the part AC1
didn't need: MoA's mission object is 376 bytes and Phantasma's 368, so every load / store through an object
pointer at a field that moved gets Phantasma's offset (docs/research/mapping/missions-import-pp.md §1b, §7d).
What it changes:
  - every address inside the file moves by -0x9398 (calls, jumps, lui/lo pairs, pointer words in data)
  - every call into MoA's engine or boot program goes to the Phantasma twin (docs/research/xdisc/functions.tsv,
    plus CHECKED_LOW below); MoA-only routines get our own small replacement appended to the file (MOA_ONLY)
  - every engine data address goes to the Phantasma address (record arrays, player blocks, globals, runs)
  - object fields: offsets from struct-ac-object.tsv, decided per site by moa_mission_types.py (+ its HAND table)
The checker refuses to write a file while anything is undecided and lists what stopped it.
"""
import collections
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(TOOLS, 'ac1import'))
sys.path.insert(0, os.path.join(TOOLS, 'mapping', 'missions'))
import mission_code as C          # noqa: E402  walk, sites, Image (base-agnostic)
import moa_mission_refs as R      # noqa: E402  MoA -> PP tables
import moa_mission_types as TY    # noqa: E402  which record each load / store goes through

MOA_BASE, PP_BASE = R.MOA_BASE, R.PP_BASE
DELTA = PP_BASE - MOA_BASE
PP_ROOM = 55296
Undecided = C.Undecided

# Low-confidence routine pairs read side by side (each with the reason). Only these low pairs are accepted.
CHECKED_LOW = {
    0x8008D914: (0x800852EC, 'effect spawner (kind = a3, entry of the 48-byte table MoA 0x800988D4 = PP 0x8008F4DC). '
                 'Kinds 0-18: the tables are byte-identical and the code is the same; MoA adds kind 19 (table entry '
                 'and an extra branch). m0 passes a byte from its event records; kind 19 there is not ruled out yet'),
    0x8009105C: (0x80088760, 'start sequence ("combat system engaged"): same code with addresses moved; MoA adds '
                             'one branch that shows line 152 instead of 151 when the mission number is 40 (MoA\'s '
                             'arena test), never true for engine numbers 20-39'),
}

# Engine data tables the code takes the address of (MoA -> PP), read by hand.
DATA_FIX = {0x80096740: 0x8008D42C}            # 28-byte effect records, same bytes (import plan §7b)
BIOS = {0x8002C0F4: 0x8002CC30, 0x8002C0E4: 0x8002CC20}   # A0:2F rand, A0:2B (import plan §7b)
PLAYER_BLOCK = (0x80045198, 0x800424E8)
PAD_HALVES = (0, 2, 4, 6)
WIDEN = {0x21: 0x23, 0x25: 0x23, 0x29: 0x2B}     # lh, lhu -> lw; sh -> sw

ACCEPT_CONF = ('high', 'medium')


def field_map():
    """MoA object offset -> PP offset, from struct-ac-object.tsv. Offsets up to +0x39 not in the table stay."""
    out = {}
    for l in open(os.path.join(R.X, 'struct-ac-object.tsv')):
        if l.startswith('#') or l.startswith('moa_off'):
            continue
        f = l.split('\t')
        out[int(f[0], 16)] = (int(f[1], 16), float(f[4]))
    return out


# Corrections to struct-ac-object.tsv, read from the engines (2026-12-10). The table pairs instructions by
# position, and around the placement copy the two engines store in a different order, so a few rows are off:
#   MoA spawn copy 0x8007EBE0..: record +0x22..+0x2B -> object +0x104..+0x10D, record +0x0C..+0x13 -> +0x10..+0x17
#   PP  spawn copy 0x80076970..: record +0x22..+0x2B -> object +0xFC..+0x105,  record +0x0C..+0x13 -> +0x10..+0x17
FIELD_FIX = {
    0x10: (0x10, 'placement copy: record +0x0C.. lands at +0x10 on both engines'),
    0x13: (0x13, 'as +0x10'),
    0x104: (0xFC, 'placement copy: record +0x22 lands at MoA +0x104, PP +0xFC'),
    0x106: (0xFE, 'as +0x104'),
    0x107: (0xFF, 'as +0x104'),
    0x108: (0x100, 'as +0x104'),
    0x10A: (0x102, 'as +0x104'),
    0x10C: (0x104, 'placement copy: record +0x2A'),
    0x4B: (0x42, 'PP m0 0x8009B684 is the same player-start routine as MoA m13 0x800A4964: sb +0x4B / sh +0x4C '
                 'there are +0x42 / +0x44 (the -9 run ends at +0x4B, the -8 run starts at +0x4C)'),
    0x4C: (0x44, 'as +0x4B'),
    0x7E: (0x76, 'PP mission 7 0x8009A2FC is the same gun-turning routine as MoA m15 0x800A1550: +0x7E / +0x80 '
                 'there are +0x76 / +0x78'),
}
# Object offsets that need care: refused until a person decides (reason given).
FIELD_HOLD = {
    0x81: 'the table says -4, from the same kind of position pairing that was wrong for +0x104: check',
}


def fx_field(im):
    """effect records (MoA 0x8008CA14 / 0x8008D0C4 / 0x8008D914 = PP 0x800843EC / 0x80084A9C / 0x800852EC, same
    routines with field offsets moved): +0x10 is the same, from +0x16 on Phantasma's sit 4 bytes earlier
    (+0x16 -> +0x12, +0x18 -> +0x14 the per-tick routine, +0x1C -> +0x18, +0xBC -> +0xB8, +0xC4 -> +0xC0).
    The 4 bytes go somewhere in +0x11..+0x15, not settled."""
    if im <= 0x10:
        return im, 'fx same'
    if im >= 0x16:
        return im - 4, 'fx -4'
    return None, 'effect record +0x%X: between the same part and the moved part' % im


def object_field(im, fields):
    """(PP offset, how) or (None, why not)"""
    if im in FIELD_FIX:
        return FIELD_FIX[im][0], 'fixed'
    if im in FIELD_HOLD:
        return None, FIELD_HOLD[im]
    if 0x3A <= im <= 0x42:
        return None, 'MoA-only object field'
    if im in fields:
        return fields[im][0], 'table'
    if im <= 0x39:
        return im, 'same'
    lo = max((o for o in fields if o < im), default=None)
    hi = min((o for o in fields if o > im), default=None)
    if lo is not None and hi is not None and lo >= 0x50:
        d0, d1 = fields[lo][0] - lo, fields[hi][0] - hi
        if d0 == d1 == -8:
            return im - 8, 'between'
    return None, 'not in struct-ac-object.tsv and no rule'


def routine_start(t, pp_exe, pp_eng):
    if C.pp_routine_start(t, pp_exe, pp_eng):
        return True
    buf, base = (pp_exe, 0x80011000) if t < 0x800490D0 else (pp_eng, 0x800490D0)
    o = t - base
    for k in range(1, 6):                       # jr ra; delay slot; then only zero words up to t
        if o - 4 * k < 0:
            return False
        w = struct.unpack_from('<I', buf, o - 4 * k)[0]
        if w == 0x03E00008:
            return k >= 2
        if w != 0 and k >= 2:
            return False
    return False


# Calls into MoA routines that are replaced by nothing (the call becomes a nop), with the reason. A stand-in:
# the mission runs without what the routine did. Only for calls whose result the mission code doesn't read.
SKIP_CALLS = {
    0x80093844: 'play a cutscene (map block 4): Phantasma\'s runner 0x8008A558 reads its records differently '
                '(not read yet), so cutscenes are skipped for now',
}


def lui_dataflow(img, code, labels):
    """for lui values that reach their uses across labels: use addr -> set of lui addrs that reach it (all luis
    of one register on every path). Only loads, stores, addiu and ori count as uses; returns (uses, bad) where bad
    lists luis whose register is read by anything else before being overwritten."""
    succ = {}
    for a in code:
        w = img.word(a); op = w >> 26; rt = (w >> 16) & 31; fn = w & 63
        prev = img.word(a - 4) if (a - 4) in code else 0
        pop = prev >> 26; prt = (prev >> 16) & 31; pfn = prev & 63
        in_delay = (a - 4) in code and (pop in (2, 3, 4, 5, 6, 7) or (pop == 0 and pfn in (8, 9))
                                        or (pop == 1 and prt in (0, 1, 16, 17)))
        if in_delay:
            if pop == 2:
                t = [((prev & 0x3FFFFFF) << 2) | (a & 0xF0000000)]
            elif pop == 0 and pfn == 8:
                t = []
            elif pop == 3 or (pop == 0 and pfn == 9):
                t = [a + 4]
            else:
                t = [a + 4 + 4 * C.s16(prev & 0xFFFF) - 4 + 0, a + 4]
                t[0] = (a - 4) + 4 + 4 * C.s16(prev & 0xFFFF)
                if pop == 4 and (prev >> 16) & 0x3FF == 0:
                    t = [t[0]]
            succ[a] = [x for x in t if x in code]
        else:
            succ[a] = [a + 4] if a + 4 in code else []
    calls_ret = {a + 8 for a in code if img.word(a) >> 26 == 3 or (img.word(a) >> 26 == 0 and img.word(a) & 63 == 9)}
    INF = None
    def merge(x, y):
        out = {}
        for r in set(x) | set(y):
            out[r] = (x.get(r, frozenset([INF])) | y.get(r, frozenset([INF])))
        return out
    preds = collections.Counter(b for a in code for b in succ[a])
    called = {((img.word(a) & 0x3FFFFFF) << 2) | 0x80000000 for a in code if img.word(a) >> 26 == 3}
    state = {a: None for a in code}
    for a in code:
        if (a in labels and preds[a] == 0) or a in called or (img.word(a) >> 16) == 0x27BD:
            state[a] = {}                       # a routine entry: nothing known about any register
    order = sorted(code)
    changed = True
    while changed:
        changed = False
        for a in order:
            st = state[a]
            if st is None:
                continue
            st = dict(st)
            if a in calls_ret:
                for r in list(st):
                    if r not in C.CALLEE_SAVED:
                        st[r] = frozenset([INF])
            w = img.word(a)
            rd = C.dest_reg(w)
            if rd:
                st[rd] = frozenset([a]) if w >> 26 == 15 else frozenset([INF])
            for b in succ[a]:
                old = state[b]
                new = st if old is None else merge(old, st)
                if new != old:
                    state[b] = new; changed = True
    uses, bad = {}, set()
    for a in order:
        st = state[a]
        if not st:
            continue
        if a in calls_ret:
            st = {r: (v if r in C.CALLEE_SAVED else frozenset([INF])) for r, v in st.items()}
        w = img.word(a); op = w >> 26; rs = (w >> 21) & 31; rt = (w >> 16) & 31
        reads = []
        if op in C.LOADSTORE or op in (9, 13):
            reads = [(rs, True)]
            if op in C.LOADSTORE and op not in C.LOADS:
                reads.append((rt, False))
        elif op == 0 and (w & 63) not in (0x0C, 0x0D):
            reads = [(rs, False), (rt, False)]
        elif op in (4, 5):
            reads = [(rs, False), (rt, False)]
        elif op in (1, 6, 7, 8, 10, 11, 12, 14):
            reads = [(rs, False)]
        for r, ok in reads:
            v = st.get(r)
            if not v or r == 0:
                continue
            luis = {x for x in v if x is not None}
            if not luis:
                continue
            if ok and INF not in v:
                uses[a] = luis
            else:
                bad.update(luis)
    return uses, bad


class Mapper:
    def __init__(self, mod):
        self.mod = mod
        self.funcs, self.starts = R.load_funcs()
        self.glob, self.runs = R.load_globals()

    def classify(self, v):
        if self.mod.inside(v):
            return 'internal', v + DELTA, 'internal'
        if not (0x80000000 <= v < 0x80200000 or 0x1F800000 <= v < 0x1F800400):
            return 'const', v, 'const'
        if v in DATA_FIX:
            return 'data', DATA_FIX[v], 'engine table (by hand) high'
        if v in BIOS:
            return 'code', BIOS[v], 'bios stub high'
        o = v - PLAYER_BLOCK[0]
        if 0 <= o < 0x3B8:
            # MoA's player block sits 8 bytes earlier in its own layout: +0x8 .. +0x3B0 = PP +8
            # (struct-player-block.tsv, and the run of high pairs in globals.tsv for 0x800451A0 .. 0x80045548)
            if o in PAD_HALVES:
                # the first 8 bytes are four 16-bit pad words in MoA and four 32-bit words in PP
                # (MoA 0x8007F4C0 = PP 0x80077244, same routine): +2k -> +4k, and the access widens
                return 'data', PLAYER_BLOCK[1] + 2 * o, 'player block pad +0x%X high' % o
            if 8 <= o <= 0x3B0:
                return 'data', PLAYER_BLOCK[1] + o + 8, 'player block +0x%X high' % o
            return 'data?', None, 'player block +0x%X (not mapped)' % o
        return R.classify(v, self.mod, self.funcs, self.starts, self.glob, self.runs)

    def map(self, v, call=False):
        cl, pp, note = self.classify(v)
        if cl in ('internal', 'const'):
            return pp, cl
        if v in CHECKED_LOW:
            return CHECKED_LOW[v][0], 'checked low'
        if cl in ('data?', 'mid', 'unknown') or pp is None:
            raise Undecided('%08X: %s %s' % (v, cl, note))
        conf = note.split()[-1]
        if cl == 'code' and conf not in ACCEPT_CONF:
            raise Undecided('%08X: %s pair %08X not checked (%s)' % (v, conf, pp, note))
        if cl == 'data' and note.startswith('globals') and conf not in ACCEPT_CONF and not self.block_ok(v, pp):
            raise Undecided('%08X: globals pair %08X at %s confidence' % (v, pp, conf))
        if call and cl != 'code':
            raise Undecided('%08X: called but is %s' % (v, note))
        return pp, note

    def block_ok(self, v, pp):
        """a low globals pair inside a block whose nearest neighbours on both sides (within 8 bytes) are high
        pairs with the same shift"""
        d = pp - v
        lo = [a for a in range(v - 8, v) if a in self.glob]
        hi = [a for a in range(v + 1, v + 9) if a in self.glob]
        if not lo or not hi:
            return False
        a, b = self.glob[max(lo)], self.glob[min(hi)]
        return a[1] == b[1] == 'high' and a[0] - max(lo) == d and b[0] - min(hi) == d

    def uniform(self, v):
        if self.mod.inside(v):
            return True
        cl, _, note = self.classify(v)
        return cl == 'data' and note.split()[0] in ('point', 'section', 'placement', 'run', 'engine')


def convert(data, mission, pp_exe, pp_eng):
    """returns (converted bytes, report); raises Undecided listing every problem"""
    src = C.Image(data, MOA_BASE)
    if src.end - MOA_BASE > PP_ROOM:
        raise Undecided('file uses %d bytes, PP room is %d' % (src.end - MOA_BASE, PP_ROOM))
    code, labels = C.walk(src)
    if C.walk.uncovered:
        raise Undecided('code area has %d words the walk could not follow, first at %08X' % (
            len(C.walk.uncovered), C.walk.uncovered[0]))
    mod = R.Mod(data)
    mod.mission = mission
    dead = set()
    live = R.descend(mod, dead) - dead          # routines nothing points at are never run: fields left as they are
    bases = TY.analyse(mod, code)
    fields = field_map()
    luis, derived, jumps, gp = C.sites(src, code, labels)
    M = Mapper(mod)
    out = list(src.w)
    problems, rep = [], collections.Counter()

    def put(a, w):
        out[(a - MOA_BASE) // 4] = w

    def widen(u, v):
        """a load or store of one of MoA's 16-bit pad words becomes a 32-bit access in PP"""
        if not 0 <= v - PLAYER_BLOCK[0] < 8:
            return
        w = out[(u - MOA_BASE) // 4]; op = w >> 26
        if op in WIDEN:
            put(u, (w & 0x03FFFFFF) | (WIDEN[op] << 26))
            rep['pad words widened 16 -> 32 bit'] += 1
        elif 0x20 <= op <= 0x2E:
            problems.append('use at %08X: pad word access of a width the converter does not widen' % u)

    if gp:
        problems.append('gp-relative accesses at %s' % ', '.join('%08X' % a for a in gp[:8]))
    for a, op, t in jumps:
        if op == 3 and t in SKIP_CALLS:
            put(a, 0)
            rep['calls skipped (stand-in)'] += 1
            continue
        try:
            nt, why = M.map(t, call=True)
        except Undecided as e:
            problems.append('call at %08X -> %s' % (a, e)); continue
        if why not in ('internal',) and not why.startswith('bios') and not routine_start(nt, pp_exe, pp_eng):
            problems.append('call at %08X -> PP %08X is not a routine start' % (a, nt)); continue
        put(a, (src.word(a) & 0xFC000000) | ((nt >> 2) & 0x3FFFFFF))
        rep['calls internal' if why == 'internal' else 'calls to engine'] += 1
    # luis whose uses sit past a label: follow them with a dataflow pass and handle each connected group at once
    flow_uses, flow_bad = lui_dataflow(src, code, labels)
    by_lui = collections.defaultdict(set)
    for u, ls in flow_uses.items():
        for l in ls:
            by_lui[l].add(u)
    grouped = set()
    groups = []
    for l, uses in sorted(luis.items()):
        h = (src.word(l) & 0xFFFF) << 16
        if uses or l in grouped or not (0x80000000 <= h < 0x80200000 or h == 0x1F800000) or not by_lui.get(l):
            continue
        ls, us, todo = set(), set(), [l]
        while todo:
            x = todo.pop()
            if x in ls:
                continue
            ls.add(x)
            for u in by_lui.get(x, ()):
                if u not in us:
                    us.add(u); todo.extend(flow_uses[u])
        grouped |= ls
        groups.append((ls, us))
    for l, uses in sorted(luis.items()):
        h = (src.word(l) & 0xFFFF) << 16
        if not (0x80000000 <= h < 0x80200000 or h == 0x1F800000) or l in grouped:
            continue
        if not uses or any(k == 'other' for _, k, _ in uses):
            try:
                nt, _ = M.map(h)
            except Undecided:
                nt = None
            if nt == h and not uses:
                continue
            problems.append('lui at %08X (0x%04X): uses not all found (%s)' % (
                l, h >> 16, ', '.join('%08X %s' % (u, k) for u, k, _ in uses) or 'none'))
            continue
        new = []
        try:
            for u, k, v in uses:
                nt, why = M.map(v)
                if k == 'idx' and not M.uniform(v):
                    raise Undecided('indexed access at %08X through %08X (%s) does not move as one piece' % (u, v, why))
                new.append((u, k, v, nt))
        except Undecided as e:
            problems.append('lui at %08X: %s' % (l, e)); continue
        ori = [src.word(u) >> 26 == 13 for u, _, _, _ in new]
        his = {(nt >> 16) if o else ((nt + 0x8000) >> 16) & 0xFFFF for (_, _, _, nt), o in zip(new, ori)}
        if len(his) != 1:
            problems.append('lui at %08X: its uses now need different high halves %s' % (
                l, ', '.join('%04X' % x for x in sorted(his)))); continue
        nh = his.pop()
        put(l, (src.word(l) & 0xFFFF0000) | nh)
        for (u, k, v, nt), o in zip(new, ori):
            lo = (nt - (nh << 16)) & 0xFFFFFFFF
            if (o and lo > 0xFFFF) or (not o and not (lo < 0x8000 or lo >= 0xFFFF8000)):
                problems.append('use at %08X: low half out of range' % u); continue
            put(u, (out[(u - MOA_BASE) // 4] & 0xFFFF0000) | (lo & 0xFFFF))
            widen(u, v)
        rep['address pairs'] += 1
    for allls, us in groups:
        us = sorted(us)
        hs = {(src.word(l) & 0xFFFF) for l in allls}
        if len(hs) != 1 or allls & flow_bad:
            problems.append('luis %s: reach shared uses with different values, or a use the pass cannot follow' % (
                ', '.join('%08X' % l for l in sorted(allls))))
            continue
        h = hs.pop() << 16
        try:
            new = []
            for u in us:
                w = src.word(u); v = (h + ((w & 0xFFFF) if w >> 26 == 13 else C.s16(w & 0xFFFF))) & 0xFFFFFFFF
                nt, _ = M.map(v)
                new.append((u, w >> 26 == 13, nt, v))
        except Undecided as e:
            problems.append('luis %s: %s' % (', '.join('%08X' % l for l in sorted(allls)), e)); continue
        nhs = {(nt >> 16) if o else ((nt + 0x8000) >> 16) & 0xFFFF for _, o, nt, _ in new}
        if len(nhs) != 1:
            problems.append('luis %s: uses need different high halves' % ', '.join('%08X' % l for l in sorted(allls)))
            continue
        nh = nhs.pop()
        for l in allls:
            put(l, (src.word(l) & 0xFFFF0000) | nh)
        for u, o, nt, v in new:
            put(u, (out[(u - MOA_BASE) // 4] & 0xFFFF0000) | ((nt - (nh << 16)) & 0xFFFF))
            widen(u, v)
        rep['address pairs across labels'] += 1
    for u, v, off in derived:
        try:
            a0, _ = M.map(v)
            a1, _ = M.map((v + off) & 0xFFFFFFFF)
        except Undecided as e:
            problems.append('pointer use at %08X: %s' % (u, e)); continue
        if (a1 - a0) & 0xFFFFFFFF != off & 0xFFFFFFFF:
            # the register holds the mapped base; give the instruction the offset that reaches the mapped target
            no = ((a1 - a0 + 0x80000000) & 0xFFFFFFFF) - 0x80000000
            if not -0x8000 <= no < 0x8000:
                problems.append('pointer use at %08X: %08X%+d -> PP %08X, too far from the base' % (u, v, off, a1)); continue
            put(u, (src.word(u) & 0xFFFF0000) | (no & 0xFFFF))
            rep['pointer offsets rewritten'] += 1
        widen(u, (v + off) & 0xFFFFFFFF)
    rep['pointer uses checked'] = len(derived)
    # object fields
    for a in sorted(code):
        w = src.word(a); op = w >> 26; rs = (w >> 21) & 31; im = w & 0xFFFF
        if op not in R.LOADSTORE or rs in (0, 28, 29) or im >= 0x400:
            continue
        if a not in live:
            rep['field sites in unreached code, left'] += 1
            continue
        t = TY.HAND.get((mission, a), (None,))[0] or bases.get(a)
        if t == 'FX':
            pf, how = fx_field(im)
            if pf is None:
                problems.append('field at %08X: %s' % (a, how)); continue
            rep['effect record fields (%s)' % how] += 1
            if pf != im:
                put(a, (out[(a - MOA_BASE) // 4] & 0xFFFF0000) | pf)
            continue
        if t != 'OBJ':
            if t in (None, 'MIX') and object_field(im, fields)[0] != im:
                problems.append('field at %08X: +0x%X through a register of unknown type' % (a, im))
            continue
        # lwl / swl name the last byte of an unaligned word (+3): map the word's first byte
        adj = 3 if op in (0x22, 0x2A) else 0
        pf, how = object_field(im - adj, fields)
        if pf is not None:
            pf += adj
        if pf is None:
            problems.append('field at %08X: object +0x%X: %s' % (a, im, how)); continue
        rep['object fields (%s)' % how] += 1
        if pf != im:
            put(a, (out[(a - MOA_BASE) // 4] & 0xFFFF0000) | pf)
    # object pool strides: MoA steps from one object to the next by 376 bytes, Phantasma by 368
    pool = (0x801E7248, 0x801E7248 + 16 * 376)
    pool_refs = sorted(u for l, uses in luis.items() for u, k, v in uses if v is not None and pool[0] <= v < pool[1])
    for a in sorted(live):
        w = src.word(a); op = w >> 26; rs = (w >> 21) & 31; rt = (w >> 16) & 31; im = C.s16(w & 0xFFFF)
        if op != 9 or im not in (376, -376):
            continue
        near = [u for u in pool_refs if abs(u - a) < 0x200]
        if rs == rt and rs != 0 and near:
            put(a, (w & 0xFFFF0000) | ((368 if im > 0 else -368) & 0xFFFF))
            rep['object strides 376 -> 368'] += 1
        else:
            problems.append('addiu at %08X: %d (a MoA object size?) not next to a pool address' % (a, im))
    for a in sorted(live):                       # other uses of the size: multiplications, shifts
        w = src.word(a)
        if w >> 26 in (9, 13) and (w >> 21) & 31 == 0 and (w & 0xFFFF) == 376:
            problems.append('constant 376 loaded at %08X: an object index times the MoA size?' % a)
    # pointer words in data
    for i, v in enumerate(src.w):
        a = MOA_BASE + 4 * i
        if a in code or not (0x80010000 <= v < 0x80200000):
            continue
        try:
            nt, why = M.map(v)
        except Undecided as e:
            problems.append('data word at %08X: %s' % (a, e)); continue
        out[i] = nt
        rep['data words'] += 1
    rep['code words'] = len(code)
    rep['unreached words that look like calls (left)'] = sum(
        1 for i, w in enumerate(src.w) if MOA_BASE + 4 * i not in code and w >> 26 == 3
        and 0x80011000 <= (((w & 0x3FFFFFF) << 2) | 0x80000000) < 0x80200000)
    if problems:
        raise Undecided('\n'.join(problems))
    res = C.Image(struct.pack('<%dI' % len(out), *out)[:src.size], PP_BASE)
    return res.bytes(), dict(rep)
