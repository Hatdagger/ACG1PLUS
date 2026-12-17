#!/usr/bin/env python3
"""Prototype: decide, for every load/store in a MoA-US mission module, which record its base register points at.

Why: PP's mission objects are 368 bytes, MoA's 376, and most fields from +0x43 on sit 8-9 bytes lower on PP
(docs/research/xdisc/struct-ac-object.tsv). Map sections, event points and placement records keep their layout.
A load at +0x48 means a different PP offset if the register holds an object, and the same offset if it holds a
section. The old PP->MoA converter guessed this per register and missed sites; this tool does a small dataflow
pass and reports how many sites it can decide, so the plan can say how much is left for a person.

Types: OBJ (mission object, pool slot), SEC (map section record), CTL (section/point controller block),
PT (event point), PLC (placement record). Sources:
  * module table roles: hooks +0x10 (obj), type handlers +0x24..+0x5C (obj), section handlers +0x60..+0x9C (sec),
    point handlers +0xA0.. (pt);
  * routines stored into an object's callback slots (+0x54..+0x64) get a0 = OBJ; into a controller's +0/+4 get SEC/PT;
  * engine returns: find-slot / spawn / find-by-record -> OBJ, controller alloc -> CTL;
  * the current-object global; internal calls pass argument types on when every caller agrees.
  python3 -I tools/mapping/missions/moa_mission_types.py [--work DIR] [--mods 0,1] [--show-unknown N]
Counts only (no game bytes are printed except addresses).
"""
import argparse, collections, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import moa_mission_refs as R

CALLER_SAVED = {2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 24, 25, 31, 1}
# MoA-US FDAT 207 engine routines whose return value type we know (missions.md)
RET = {0x8007EA24: 'OBJ', 0x8007ECEC: 'OBJ', 0x8007EACC: 'OBJ', 0x80077D28: 'CTL', 0x8007927C: 'CTL',
       0x8008CA14: 'FX', 0x8008D0C4: 'FX', 0x8008D914: 'FX'}   # spawn smoke puff: its effect record (m15 0x800A24AC sets +0x10, +0x16, +0xBE..+0xC2)
CUR_OBJ = 0x801EA9CC
POOL = (0x801E7248, 0x801E7248 + 16 * 376)
SEC = (0x801CFAB0, 0x801CFAB0 + 512 * 64)
PTS = (0x801E49D8, 0x801E49D8 + 128 * 52)
PLC = (0x801E6748, 0x801E6748 + 64 * 44)
OBJ_CB = {0x54, 0x58, 0x5C, 0x60, 0x64}

def s16(x): return x - 0x10000 if x & 0x8000 else x

def is_delay(w):
    op = w >> 26; fn = w & 63; rt = (w >> 16) & 31
    return op in (2, 3, 4, 5, 6, 7, 20, 21, 22, 23) or (op == 0 and fn in (8, 9)) or (op == 1 and rt in (0, 1, 16, 17))

def switch_cases(m, a, w, code):
    """jr through a jump table (lui/addiu base, sll, addu, lw, jr r): the case labels, which go on with the
    registers as they are at the jr. Found by the base pair in the 10 words before the jr; entries are taken
    while they land on walked code. jr ra and anything else gives no successors."""
    if (w >> 21) & 31 == 31:
        return []
    hi = {}
    for b in range(a - 40, a, 4):
        if not m.inside(b):
            continue
        x = m.word(b)
        if x >> 26 == 15:
            hi[(x >> 16) & 31] = (x & 0xFFFF) << 16
        elif x >> 26 == 9 and (x >> 21) & 31 in hi:
            t = (hi[(x >> 21) & 31] + s16(x & 0xFFFF)) & 0xFFFFFFFF
            if m.inside(t) and t not in code:
                out = []
                while m.inside(t) and t not in code and m.word(t) in code:
                    out.append(m.word(t)); t += 4
                return out
    return []

def run_func(m, entry, argt, code):
    """dataflow over one routine. argt = dict reg->type at entry. Returns base type per memory op,
    argument types passed to internal callees, and callbacks stored into records."""
    st0 = dict(argt)
    for r in (4, 5, 6, 7):
        if r not in st0: st0[('o', r)] = r      # origin: still the value this routine was handed in r
        st0[('v', r)] = ('in', entry, r)        # value id: which definition the register holds (VALUES below)
    states = {entry: st0}; work = [entry]; base = {}; calls = collections.defaultdict(list); cbs = []; ev = []
    vals = {}
    guard = 0
    while work and guard < 300000:
        a = work.pop(); guard += 1
        if not m.inside(a): continue
        st = dict(states[a]); w = m.word(a); op = w >> 26; rt = (w >> 16) & 31; fn = w & 63
        if is_delay(w):
            if m.inside(a + 4): step(m, a + 4, m.word(a + 4), st, base, calls, cbs, ev, vals)
            if op == 3:
                t = ((w & 0x3FFFFFF) << 2) | 0x80000000
                for r in (4, 5, 6, 7):
                    if st.get(('o', r)) is not None: ev.append(('arg', t, r, st[('o', r)], a))
                    if st.get(('v', r)) is not None: ev.append(('val', t, r, st[('v', r)], a))
                if m.inside(t):
                    c = {r: st.get(r) for r in (4, 5, 6, 7)}
                    for r in (4, 5, 6, 7):
                        if st.get(('v', r)) is not None: c[('v', r)] = st[('v', r)]
                    for k in range(4):                  # arguments 5-8 go on the stack at sp+0x10..
                        if st.get(('spf', 0x10 + 4 * k)): c[('stkf', k)] = st[('spf', 0x10 + 4 * k)]
                    calls[t].append(c)
                else:
                    calls[('eng', t)].append({r: st.get(r) for r in (4, 5, 6, 7)})
                    for r in (4, 5, 6, 7):
                        f = st.get(('fn', r))
                        if f: calls[('ext', f)].append(None)
                for r in CALLER_SAVED: drop(st, r)
                if t in RET: st[2] = RET[t]
                st[('v', 2)] = ('ret', a)
                nxt = [a + 8]
            elif op == 0 and fn == 9:
                for r in CALLER_SAVED: drop(st, r)
                nxt = [a + 8]
            elif op == 0 and fn == 8: nxt = switch_cases(m, a, w, code)
            elif op == 2: nxt = [((w & 0x3FFFFFF) << 2) | (a & 0xF0000000)]
            else:
                t = a + 4 + 4 * s16(w & 0xFFFF)
                nxt = [t] if (op == 4 and (w >> 16) & 0x3FF == 0) else [a + 8, t]
        else:
            step(m, a, w, st, base, calls, cbs, ev, vals); nxt = [a + 4]
        for n in nxt:
            if not m.inside(n): continue
            if n in states:
                old = states[n]; new = {r: t for r, t in old.items() if st.get(r) == t}
                if new != old: states[n] = new; work.append(n)
            else:
                states[n] = dict(st); work.append(n)
    m.vals = vals
    return base, calls, cbs, ev

# Mission object +0x110 (REC_SLOT): in every MoA mission it holds either a counter / timer of the mission's own,
# or a pointer the type handler sets to a record in the mission file itself (enemy-ac.md: the enemy AC record).
# The engine's object routines never touch it. A word loaded from there and used as a base is such a record
# ('MREC': part of the mission file, its offsets stay). Only used in a module where every store into the slot
# is checked: zero, a small constant, a counter step, or an address inside the module (rec_check).
REC_SLOT = 0x110


def rec_check(m, evs):
    bad = []
    for f, ev in evs.items():
        for e in ev:
            if e[0] != 'rec': continue
            _, a, rt, k, v, c = e
            if rt == 0 or c or (k is not None and (m.inside(k) or k < 0x10000)):
                continue
            if isinstance(v, int) and m.inside(v):
                dw = m.word(v); dop = dw >> 26; drs = (dw >> 21) & 31; dim = dw & 0xFFFF
                if dop in (9, 13) and drs == 0: continue                    # a constant
                if dop == 9 and dim < 0x100: continue                      # a counter step (load +0x110, +1)
                if dop == 35 and dim == REC_SLOT: continue                  # copied from another object's slot
            bad.append(a)
    return bad


def drop(st, r):
    for k in (r, ('hi', r), ('fn', r), ('k', r), ('o', r), ('v', r), ('c', r)): st.pop(k, None)

def dest(w):
    op = w >> 26
    if op == 0: return (w >> 11) & 31 if (w & 63) not in (8, 24, 25, 26, 27, 17, 19) else None
    if op in (8, 9, 10, 11, 12, 13, 14, 15) or op in (32, 33, 34, 35, 36, 37, 38): return (w >> 16) & 31
    return None

def step(m, a, w, st, base, calls, cbs, ev, vals):
    """one instruction; afterwards a register it wrote that didn't get a value id from a copy gets the id of
    this instruction (VALUES)."""
    rs = (w >> 21) & 31
    if (w >> 26) in R.LOADSTORE and rs not in (0, 28, 29):
        v = st.get(('v', rs))
        old = vals.get(a, v)
        vals[a] = v if old == v else 'MIX'
    c = (st.get(('c', rs)) and (w >> 26) == 9 and abs(s16(w & 0xFFFF)) < 0x100) or \
        ((w >> 26) == 35 and (w & 0xFFFF) == REC_SLOT and st.get(rs) == 'OBJ')
    _step(m, a, w, st, base, calls, cbs, ev)
    d = dest(w)
    # 'c': fine to store into REC_SLOT: a small constant, the slot's own value, or that value stepped by a little
    # (a counter). Kept across joins only when every path agrees.
    if d and ((w >> 26) in (9, 13) and rs == 0 or c): st[('c', d)] = True
    if d and ('v', d) not in st: st[('v', d)] = a

def _step(m, a, w, st, base, calls, cbs, ev):
    op = w >> 26; rs = (w >> 21) & 31; rt = (w >> 16) & 31; rd = (w >> 11) & 31; im = w & 0xFFFF
    if op == 15:
        drop(st, rt); st[('hi', rt)] = im << 16; st[('k', rt)] = im << 16; return
    if op in R.LOADSTORE:
        if op == 43 and im == REC_SLOT and st.get(rs) == 'OBJ':
            ev.append(('rec', a, rt, st.get(('k', rt)), st.get(('v', rt)), st.get(('c', rt))))
        if rs not in (0, 28, 29) and st.get(('o', rs)) is not None:
            ev.append(('use', a, st[('o', rs)], op, im, st.get(('fn', rt)) if op == 43 else None))
        if rs not in (0, 28, 29):
            k = st.get(('k', rs))
            t = ('ABS', (k + s16(im)) & 0xFFFFFFFF) if k is not None else st.get(rs)
            prev = base.get(a)
            base[a] = t if prev in (None, t) else 'MIX'
        if op == 43 and st.get(rs) == 'OBJ' and im in OBJ_CB and st.get(('fn', rt)):
            cbs.append((st[('fn', rt)], 'OBJ'))
        if op == 43 and st.get(rs) == 'CTL' and im in (0, 4) and st.get(('fn', rt)):
            cbs.append((st[('fn', rt)], 'CTLOWNER'))
        if rs == 29 and op == 43:
            st[('sp', im)] = st.get(rt); st[('spo', im)] = st.get(('o', rt)); st[('spf', im)] = st.get(('fn', rt))
            st[('spv', im)] = st.get(('v', rt)); return
        if rs == 29 and op == 35:
            v = st.get(('sp', im)); o = st.get(('spo', im)); f = st.get(('spf', im)); drop(st, rt)
            if v: st[rt] = v
            if o is not None: st[('o', rt)] = o
            if f is not None: st[('fn', rt)] = f
            if st.get(('spv', im)) is not None: st[('v', rt)] = st[('spv', im)]
            return
        if op in (32, 33, 34, 35, 36, 37, 38):
            k = st.get(('k', rs)); obj = st.get(rs) == 'OBJ'; drop(st, rt)
            if op == 35 and im == REC_SLOT and obj and getattr(m, 'rec_ok', False): st[rt] = 'MREC'
            if k is not None and op == 35 and ((k + s16(im)) & 0xFFFFFFFF) == CUR_OBJ: st[rt] = 'OBJ'
        return
    if op == 9 and rs == 29 and rt == 29 and im & 0x8000:
        n = 0x10000 - im                        # addiu sp, sp, -n: caller's stack arguments now sit at sp+n+0x10..
        for k in range(4):
            if st.get(('stkf', k)): st[('spf', n + 0x10 + 4 * k)] = st[('stkf', k)]
        return
    if op in (9, 13):
        k = st.get(('k', rs)); t = st.get(rs)
        if op == 9 and k is None and t and rs not in (0, 28, 29) and 0 < im < 0x8000:
            # the address of something inside a record (addiu a0, s0, 0x6C = the object's animation block):
            # kept under ('lea', address) so the converter can move the offset like a field
            prev = base.get(('lea', a))
            base[('lea', a)] = t if prev in (None, t) else 'MIX'
        drop(st, rt)
        if k is not None:
            v = (k + (im if op == 13 else s16(im))) & 0xFFFFFFFF
            st[('k', rt)] = v
            if m.inside(v): st[('fn', rt)] = v
            elif POOL[0] <= v < POOL[1] and (v - POOL[0]) % 376 == 0: st[rt] = 'OBJ'
            elif SEC[0] <= v < SEC[1] and (v - SEC[0]) % 64 == 0: st[rt] = 'SEC'
            elif PTS[0] <= v < PTS[1] and (v - PTS[0]) % 52 == 0: st[rt] = 'PT'
            elif PLC[0] <= v < PLC[1] and (v - PLC[0]) % 44 == 0: st[rt] = 'PLC'
            return
        o = st.get(('o', rs)) if (op == 9 and im == 0) else None
        v = st.get(('v', rs)) if (op == 9 and im == 0) else None
        if op == 9 and im == 0 and t: st[rt] = t
        if o is not None: st[('o', rt)] = o
        if v is not None: st[('v', rt)] = v
        return
    if op == 0:
        fn = w & 63
        if fn in (33, 37, 32) and (rt == 0 or rs == 0):
            src = rs if rt == 0 else rt
            t = st.get(src); f = st.get(('fn', src)); h = st.get(('hi', src)); k = st.get(('k', src)); o = st.get(('o', src))
            v = st.get(('v', src))
            drop(st, rd)
            if o is not None: st[('o', rd)] = o
            if v is not None: st[('v', rd)] = v
            if t: st[rd] = t
            if f is not None: st[('fn', rd)] = f
            if h is not None: st[('hi', rd)] = h
            if k is not None: st[('k', rd)] = k
            return
        if fn in (8, 9, 24, 25, 26, 27, 17, 19): return
        if fn in (32, 33) and rs and rt and (st.get(('k', rs)) is None) != (st.get(('k', rt)) is None):
            k = st.get(('k', rs)) if st.get(('k', rs)) is not None else st.get(('k', rt))
            drop(st, rd)
            if k & 0xFFFF and not m.inside(k):
                # fixed address + a computed index: an entry of a record array (the start of the mission object
                # pool, map sections, event points, placements) or of some other engine table
                st[rd] = {POOL[0]: 'OBJ', SEC[0]: 'SEC', PTS[0]: 'PT', PLC[0]: 'PLC'}.get(k, ('IDX', k))
            return
        drop(st, rd); return
    if op == 3:
        t = ((w & 0x3FFFFFF) << 2) | 0x80000000
        if m.inside(t): calls[t].append({})
        else:
            for r in (4, 5, 6, 7):
                f = st.get(('fn', r))
                if f: calls[('ext', f)].append(None)
        return
    if op in (8, 10, 11, 12, 14):
        drop(st, rt)

def analyse(m, code):
    # roles from the module's own table
    entry = {}
    for i in range(0, 0xE0 // 4):
        v = m.w[i]
        if not m.inside(v):
            if v != 0: break
            continue
        off = 4 * i
        if off >= 0xA0 and (m.word(v) >> 16) != 0x27BD and m.word(v) != 0x03E00008: break  # past the point slots
        role = 'OBJ' if (0x24 <= off <= 0x5C or off == 0x10) else ('SEC' if 0x60 <= off <= 0x9C else ('PT' if off >= 0xA0 else None))
        entry.setdefault(v, {})
        if role: entry[v][4] = role
    # internal jal targets and data-pointer roots
    for a in sorted(code):
        w = m.word(a)
        if w >> 26 == 3:
            t = ((w & 0x3FFFFFF) << 2) | 0x80000000
            if m.inside(t): entry.setdefault(t, {})
    for i, v in enumerate(m.w):
        if m.inside(v) and v in code and (m.word(v) >> 16) == 0x27BD: entry.setdefault(v, {})
    spilled = {}                                # 'addiu sp' right after argument spills: the routine starts earlier
    for a in code:
        if (m.word(a) >> 16) == 0x27BD and (m.word(a) & 0x8000) and a not in entry:
            entry[a] = {}
            b = a
            while (b - 4) in code and (m.word(b - 4) >> 21) == (43 << 5 | 29) and 4 <= (m.word(b - 4) >> 16) & 31 <= 7:
                b -= 4
            if b != a: spilled[a] = b
    for (mn, f), (role, _why) in ROOTS.items():
        if mn == getattr(m, 'mission', None) or mn is None:
            if m.inside(f) and f in code: entry.setdefault(f, {})[4] = role
    fixed = {k: dict(v) for k, v in entry.items()}
    bases = {}; engargs = collections.defaultdict(list); m.engargs = engargs; m.rec_ok = False
    valty = {}
    for it in range(12):
        callargs = collections.defaultdict(list); cbroles = collections.defaultdict(set)
        bases = {}; evs = {}; engargs.clear(); sitev = {}
        for f, args in entry.items():
            b, calls, cbs, ev = run_func(m, f, args, code)
            evs[f] = ev
            for a, v in m.vals.items():
                if v is None: continue
                sitev[a] = v if sitev.get(a, v) == v else 'MIX'
            for a, t in b.items():
                if t is None: continue          # an entry that doesn't know the register says nothing
                if bases.get(a) is not None and bases[a] != t: bases[a] = 'MIX'
                else: bases[a] = t
            for t, lst in calls.items():
                if isinstance(t, tuple) and t[0] == 'eng':
                    engargs[t[1]].extend(lst); continue
                if isinstance(t, tuple): cbroles[t[1]].add('OBJ'); continue
                lst = [dict(c) for c in lst if c]
                for c in lst:                       # an argument whose value is typed by VALUES
                    for r in (4, 5, 6, 7):
                        if c.get(r) is None and valty.get(c.get(('v', r))) not in (None, 'MIX'):
                            c[r] = valty[c[('v', r)]]
                callargs[t].extend(lst)
            for fn, role in cbs:
                if role == 'CTLOWNER': role = args.get(4) if args.get(4) in ('SEC', 'PT') else 'SEC'
                cbroles[fn].add(role)
        new = {}
        # a routine that only shows up as a callback (stored into a slot) or a call target starts an entry too,
        # also when it opens with argument spills instead of 'addiu sp'
        for f in sorted(set(entry) | {f for f in cbroles if m.inside(f) and f in code}):
            args = dict(fixed.get(f, {}))
            if f in callargs:
                for r in (4, 5, 6, 7):
                    vals = {c.get(r) for c in callargs[f]}
                    if len(vals) == 1 and None not in vals and r not in args: args[r] = vals.pop()
                for k in range(4):
                    vals = {c.get(('stkf', k)) for c in callargs[f]}
                    if len(vals) == 1 and None not in vals: args[('stkf', k)] = vals.pop()
            if f in cbroles and len(cbroles[f]) == 1 and 4 not in args: args[4] = next(iter(cbroles[f]))
            # what the routine itself does with an argument it hasn't changed (USE_RULES): fills in arguments
            # nobody else decided; when it disagrees with what the callers say, the argument is left undecided
            for r, ts in used_as(m, evs.get(f, ()), entry).items():
                if r in fixed.get(f, {}):
                    continue
                if len(ts) > 1 or (r in args and args[r] not in ts):
                    args[r] = 'MIX'
                elif r not in args:
                    args[r] = next(iter(ts))
            new[f] = args
        for a, b in spilled.items():            # once the real start is known, the mid-routine one goes
            if b in new and a in new and not fixed.get(a): del new[a]
        nvt = value_types(m, evs, new, bases, sitev)
        m.rec_bad = rec_check(m, evs)
        rec_changed = (not m.rec_bad) != m.rec_ok
        m.rec_ok = not m.rec_bad                # REC_SLOT rule: switched on for the next round
        if new == entry and nvt == valty and not rec_changed: break
        entry = new; valty = nvt
    m.entry = entry
    for a, v in sitev.items():                  # sites the forward pass left open, typed by their value
        if bases.get(a) is None and valty.get(v) not in (None, 'MIX'):
            bases[a] = valty[v]
    return bases


def value_types(m, evs, entry, bases, sitev):
    """VALUES: a register value (one definition: a load, a return, an argument as handed in) that is passed
    to an ENG_ARG routine, or to a mission routine whose argument is decided, has that type at every place the
    same value is used. Places the forward pass already typed count as evidence too, so a value with two
    different kinds of evidence is 'MIX' (left undecided)."""
    ty = collections.defaultdict(set)
    for f, ev in evs.items():
        for e in ev:
            if e[0] != 'val': continue
            _, t, p, v, _a = e
            if v == 'MIX': continue
            k = ENG_ARG.get((t, p)) if not m.inside(t) else entry.get(t, {}).get(p)
            if k and k != 'MIX' and isinstance(k, str): ty[v].add(k)
    for a, v in sitev.items():
        b = bases.get(a)
        if v != 'MIX' and isinstance(b, str) and b != 'MIX' and v in ty: ty[v].add(b)
    return {v: (next(iter(ts)) if len(ts) == 1 else 'MIX') for v, ts in ty.items()}

# USE_RULES: engine routines that are handed one kind of record in an argument register: (routine, register): type.
# Read from all 20 MoA missions together (every call where the pass knew the type agreed, no call disagreed:
# `--eng-args` prints the counts again) and checked in the engine (FDAT 207) where the routine reads that
# argument at offsets only a mission object has (from +0x40 on: sections are 64 bytes, points 52, placements 44).
# A routine that passes its own, unchanged argument to one of these takes that type itself.
ENG_ARG = {
    (0x8007931C, 4): 'OBJ',   # target picker: 35 calls OBJ; reads +0x50
    (0x80079508, 4): 'OBJ',   # 13 calls OBJ
    (0x8007A1BC, 4): 'OBJ',   # 60 calls OBJ; reads +0x68
    (0x8007A3E4, 4): 'OBJ',   # 15
    (0x8007A580, 4): 'OBJ',   # 15
    (0x8007A870, 4): 'OBJ',   # 6; reads +0x5C, +0x72
    (0x8007AB64, 4): 'OBJ',   # 30; reads +0x72
    (0x8007ABF0, 4): 'OBJ',   # 4; reads +0x43, +0x72
    (0x8007B024, 4): 'OBJ',   # 51
    (0x8007B0D8, 4): 'OBJ',   # 49
    (0x8007B354, 4): 'OBJ',   # 36; reads +0x16C (AP damage level)
    (0x8007B38C, 4): 'OBJ',   # 24
    (0x8007B598, 4): 'OBJ',   # 2; reads +0x4A, +0xF4..+0x103
    (0x8007B684, 4): 'OBJ',   # 1; reads +0x4A, +0xF4..+0x103 (same family as 0x8007B598)
    (0x8007B6FC, 4): 'OBJ',   # 16; reads +0x4A, +0xF4..+0x103
    (0x8007B7B0, 4): 'OBJ',   # 1; reads +0xE4..+0xF0
    (0x8007BBAC, 4): 'OBJ',   # 21
    (0x8007C104, 4): 'OBJ',   # 21; reads +0x46, +0x54, +0xE4..+0x100 (stores a per-tick routine, ROOTS m13)
    (0x8007C134, 4): 'OBJ',   # 14
    (0x8007CD04, 4): 'OBJ',   # 12
    (0x8007CEBC, 4): 'OBJ',   # 5; reads +0x5C, +0x70, +0x78 (the mover, HAND m0)
    (0x8007D160, 4): 'OBJ',   # 24; reads +0x45, +0x5C, +0x70, +0x78
    (0x8007D4BC, 4): 'OBJ',   # 12
    (0x8007D50C, 4): 'OBJ',   # 18
    (0x8007D774, 4): 'OBJ',   # 79
    (0x8007DEA4, 4): 'OBJ',   # 14
    (0x8007DF0C, 4): 'OBJ',   # 20; reads +0x68
    (0x8007E238, 4): 'OBJ',   # 43
    (0x8007EE04, 4): 'OBJ',   # 52
    (0x80082674, 4): 'OBJ',   # 16; reads +0x164
    (0x80072FD0, 4): 'SEC',   # 27 calls SEC
    (0x800785E8, 4): 'SEC',   # 9
    (0x8007ECEC, 4): 'PLC',   # spawn from placement record: 30 calls PLC
}


def used_as(m, ev, entry):
    """argument register -> set of types, from what the routine does with the value it was handed:
    passes it on unchanged to an ENG_ARG routine or to a mission routine whose argument is decided, or stores
    one of its own routines into an object callback slot (+0x54..+0x64) through it."""
    out = collections.defaultdict(set)
    for e in ev:
        if e[0] == 'arg':
            _, t, p, o, _a = e
            ty = ENG_ARG.get((t, p)) if not m.inside(t) else entry.get(t, {}).get(p)
            if ty and ty != 'MIX':
                out[o].add(ty)
    return out


# Routines whose first argument the dataflow pass can't see, read by hand: (mission or None, routine): (a0 type, why).
ROOTS = {
    (13, 0x800A1CD8): ('OBJ', 'stored by the m13 helper 0x800A1714 (a0 = object) through engine 0x8007C104, which '
                              'calls it with the object; callers 0x800A21C0 / 0x800A2BCC pass it as the 6th argument'),
    (12, 0x800A1820): ('OBJ', 'MT step routine (enemy type): stored at 0x800A1B50 and handed to the engine mover with the '
                              'object; the engine calls it with a0 = the object (seen running from PP 0x80076748)'),
    (12, 0x800A2908): ('OBJ', 'the same step routine for the allied MTs (stored at 0x800A2C38, same engine caller)'),
    (12, 0x800A1988): ('OBJ', 'called with a0 = s0 = the object from the enemy MT code (0x800A1BD0, 0x800A1D7C, ...)'),
    (12, 0x800A1AA0): ('OBJ', 'called with a0 = the object from the enemy MT per-tick routine (0x800A1C94, ...)'),
    (12, 0x800A1C24): ('OBJ', 'enemy MT per-tick routine: the type handler 0x800A263C stores it in the object +0x58 slot'),
    (12, 0x800A229C): ('OBJ', 'the +0x5C slot routine 0x800A2290 set by the type handler runs into it; called with a0 = the object (0x800A26B8)'),
    (12, 0x800A2A70): ('OBJ', 'allied MT copy of 0x800A1988'),
    (12, 0x800A2B88): ('OBJ', 'allied MT copy of 0x800A1AA0'),
    (12, 0x800A2D0C): ('OBJ', 'allied MT per-tick routine: the type handler 0x800A3724 stores it in +0x58'),
    (12, 0x800A3384): ('OBJ', 'allied MT copy of 0x800A229C'),
    (13, 0x800A2D14): ('OBJ', 'handed to the engine mover 0x8007CEBC with the object (as m0 0x800A16E4)'),
    (13, 0x800A35A8): ('OBJ', 'MT per-tick routine: stored in object +0x58 at 0x800A3FE0 (s0 = the object being set up)'),
    (13, 0x800A3C14): ('OBJ', 'MT routine stored in object +0x5C at 0x800A3FEC (same object); its first call is the '
                              'target picker 0x8007931C with a0 untouched'),
    (13, 0x800A31A4): ('OBJ', 'MT step: its address is handed out at 0x800A34CC inside 0x800A35A8\'s switch, as m0 '
                              '0x800A16E4 / m12; opens with engine 0x8007BBAC(a0) and reads +0x6C / +0x8 of a0'),
    (13, 0x800A330C): ('OBJ', 'called from 0x800A35A8\'s switch (0x800A3554 ..) with a0 = s0 = the object'),
    (13, 0x800A3424): ('OBJ', 'called from 0x800A35A8\'s switch (0x800A3618 ..) with a0 = s0 = the object'),
}

# Sites the dataflow pass can't decide, settled by reading the code by hand (mission, address): (type, why).
# FX = an effect record, ABS = a fixed engine address (pair it like a global).
# MSG = a message-box record (MoA ring 0x800AE5D8, not a mission object: its offsets don't move).
HAND = {
    # m5 / m10 unit step routines (m5 0x800A4B9C and 0x800A4E84, m10 0x800A4910; addresses stored into object slots
    # at m5 0x800A46E0 / 0x800A988C, m10 0x800A9318). The register is the routine's a0, kept in a saved register
    # for the whole routine: it reads +0x45 state, +0x12 heading, +0x110 record, and after the 9-way switch on
    # state - 0x30 the same register gives +0xD4 / +0xD8 speed, the +0x6C animation block handed to engine
    # 0x80055190 and the +0x58 slot called with a0 = itself. The type pass loses it across the switch.
    (5, 0x800A4D00): ('OBJ', 's0 = a0 of 0x800A4B9C (the unit object, see above)'),
    (5, 0x800A4D10): ('OBJ', 's0 = a0 of 0x800A4B9C (the unit object, see above)'),
    (5, 0x800A4D24): ('OBJ', 's0 = a0 of 0x800A4B9C (the unit object, see above)'),
    (5, 0x800A4D30): ('OBJ', 's0 = a0 of 0x800A4B9C (the unit object, see above)'),
    (5, 0x800A4D4C): ('OBJ', 's0 = a0 of 0x800A4B9C (the unit object, see above)'),
    (5, 0x800A4D6C): ('OBJ', 's0 = a0 of 0x800A4B9C (the unit object, see above)'),
    (5, 0x800A4D8C): ('OBJ', 's0 = a0 of 0x800A4B9C (the unit object, see above)'),
    (5, 0x800A4DAC): ('OBJ', 's0 = a0 of 0x800A4B9C (the unit object, see above)'),
    (5, 0x800A4DB4): ('OBJ', 's0 = a0 of 0x800A4B9C (the unit object, see above)'),
    (5, 0x800A4E50): ('OBJ', 's0 = a0 of 0x800A4B9C (the unit object, see above)'),
    (5, 0x800A4E60): ('OBJ', 's0 = a0 of 0x800A4B9C (the unit object, see above)'),
    (5, 0x800A5004): ('OBJ', 's1 = a0 of 0x800A4E84 (the unit object, see above)'),
    (5, 0x800A5014): ('OBJ', 's1 = a0 of 0x800A4E84 (the unit object, see above)'),
    (5, 0x800A5028): ('OBJ', 's1 = a0 of 0x800A4E84 (the unit object, see above)'),
    (5, 0x800A5034): ('OBJ', 's1 = a0 of 0x800A4E84 (the unit object, see above)'),
    (5, 0x800A5050): ('OBJ', 's1 = a0 of 0x800A4E84 (the unit object, see above)'),
    (5, 0x800A5070): ('OBJ', 's1 = a0 of 0x800A4E84 (the unit object, see above)'),
    (5, 0x800A5090): ('OBJ', 's1 = a0 of 0x800A4E84 (the unit object, see above)'),
    (5, 0x800A50B0): ('OBJ', 's1 = a0 of 0x800A4E84 (the unit object, see above)'),
    (5, 0x800A50B8): ('OBJ', 's1 = a0 of 0x800A4E84 (the unit object, see above)'),
    (5, 0x800A5154): ('OBJ', 's1 = a0 of 0x800A4E84 (the unit object, see above)'),
    (5, 0x800A5164): ('OBJ', 's1 = a0 of 0x800A4E84 (the unit object, see above)'),
    (5, ('lea', 0x800A512C)): ('OBJ', 's1 = a0 of 0x800A4E84: address of a block inside the object'),
    (5, ('lea', 0x800A5140)): ('OBJ', 's1 = a0 of 0x800A4E84: address of a block inside the object'),
    (10, 0x800A4A90): ('OBJ', 's1 = a0 of 0x800A4910 (the unit object, see above)'),
    (10, 0x800A4AA0): ('OBJ', 's1 = a0 of 0x800A4910 (the unit object, see above)'),
    (10, 0x800A4AB4): ('OBJ', 's1 = a0 of 0x800A4910 (the unit object, see above)'),
    (10, 0x800A4AC0): ('OBJ', 's1 = a0 of 0x800A4910 (the unit object, see above)'),
    (10, 0x800A4ADC): ('OBJ', 's1 = a0 of 0x800A4910 (the unit object, see above)'),
    (10, 0x800A4AFC): ('OBJ', 's1 = a0 of 0x800A4910 (the unit object, see above)'),
    (10, 0x800A4B1C): ('OBJ', 's1 = a0 of 0x800A4910 (the unit object, see above)'),
    (10, 0x800A4B3C): ('OBJ', 's1 = a0 of 0x800A4910 (the unit object, see above)'),
    (10, 0x800A4B44): ('OBJ', 's1 = a0 of 0x800A4910 (the unit object, see above)'),
    (10, 0x800A4BE0): ('OBJ', 's1 = a0 of 0x800A4910 (the unit object, see above)'),
    (10, 0x800A4BF0): ('OBJ', 's1 = a0 of 0x800A4910 (the unit object, see above)'),
    (10, ('lea', 0x800A4BB8)): ('OBJ', 's1 = a0 of 0x800A4910: address of a block inside the object'),
    (10, ('lea', 0x800A4BCC)): ('OBJ', 's1 = a0 of 0x800A4910: address of a block inside the object'),
    (5, 0x800A5278): ('OBJ', 'the hit test 0x80073154 result, used only after the two compares that keep it inside '
                             'the object pool (0x801E7248 .. +0x1608); +0x74 is the height as on the firing object'),
    (5, 0x800A696C): ('MREC', 'base = object +0x110 (the unit\'s record in the mission file, loaded at the routine '
                             'start) + a result of engine 0x800151B4: a byte of that record, offsets stay'),
    (5, 0x800A699C): ('MREC', 'same record + its byte +0x13A x 40: a row inside the record'),
    (8, 0x800A3384): ('OBJ', 'the hit test 0x80073154 result, used only after the two compares that keep it inside '
                             'the object pool (0x801E7248 .. +0x1608); +0x74 is the height as on the firing object'),
    (8, 0x800A4A78): ('MREC', 'base = object +0x110 (the unit\'s record in the mission file, loaded at the routine '
                             'start) + a result of engine 0x800151B4: a byte of that record, offsets stay'),
    (8, 0x800A4AA8): ('MREC', 'same record + its byte +0x13A x 40: a row inside the record'),
    (10, 0x800A4D04): ('OBJ', 'the hit test 0x80073154 result, used only after the two compares that keep it inside '
                             'the object pool (0x801E7248 .. +0x1608); +0x74 is the height as on the firing object'),
    (10, 0x800A63F8): ('MREC', 'base = object +0x110 (the unit\'s record in the mission file, loaded at the routine '
                             'start) + a result of engine 0x800151B4: a byte of that record, offsets stay'),
    (10, 0x800A6428): ('MREC', 'same record + its byte +0x13A x 40: a row inside the record'),
    (0, 0x800A1704): ('OBJ', 'routine 0x800A16E4 is the state routine handed to the engine mover 0x8007CEBC with the object'),
    (0, 0x800A1870): ('OBJ', 'same base: +0x58 per-tick slot, +0x6C animation, +0xD4 speed'),
    (0, 0x800A1880): ('OBJ', 'same base as 0x800A1870'),
    (0, 0x800A1C7C): ('OBJ', 'a0 just went to the target picker 0x8007931C; +0x4A is the think byte'),
    (0, 0x800A275C): ('SEC', 'controller +0x38 = its map section record (copied into controller +0x1C..+0x27 next to it)'),
    (0, 0x800A27C0): ('SEC', 'same: controller +0x38 record'),
    (0, 0x800A3048): ('MSG', 'message ring 0x800AE5D8 +0xB0 = the message offset table (u16 per message, engine 0x80058B1C = PP 0x80050ED0 same); +0x13E is message 159, MoA numbering is kept by the common file'),
    (0, 0x800A304C): ('MSG', 'message box ring 0x800AE5D8 +0xA4 = box on screen, +0x10 its text (engine-routines.md)'),
    (15, 0x800A19F4): ('OBJ', 'a0 just went to the target picker 0x8007931C (message-style routine 0x800A19CC)'),
    (15, 0x800A1A04): ('OBJ', 'same base as 0x800A19F4'),
    (15, 0x800A1C30): ('OBJ', 'a0 goes to the target picker 0x8007931C a few lines on (routine 0x800A1C10)'),
    (15, 0x800A1C54): ('OBJ', 'same base as 0x800A1C30'),
    (15, 0x800A2260): ('OBJ', 'a0 just went to the target picker 0x8007931C (routine 0x800A2238)'),
    (15, 0x800A2270): ('OBJ', 'same base as 0x800A2260'),
    (15, 0x800A1858): ('ABS', 'base is 0x801CFAB0 + 0x10000: the engine global 0x801DFAC0, not a field (globals.tsv: PP 0x801D4338, low)'),
    (15, 0x800A2058): ('ABS', 'same global as 0x800A1858'),
    (15, 0x800A24B8): ('FX', 'the record 0x8008CA14 (spawn smoke puff) returns, not a mission object'),
    (13, 0x800A4214): ('TYPEPLC', 't5 = object-type block 0x801E65E8 (set at 0x800A40B8), plus point byte * 44: '
                                  '+0x161 = placement record +1 (its object slot); the pool t6 = t5 + 0xC60 follows'),
    (13, 0x800A3370): ('OBJ', 'switch case of 0x800A330C (table at 0x800A0F38): s0 = a0 = the object, set at entry'),
    (13, 0x800A3400): ('OBJ', 'same switch as 0x800A3370'),
    (13, 0x800A3404): ('OBJ', 'same switch as 0x800A3370'),
    (13, 0x800A340C): ('OBJ', 'same switch as 0x800A3370'),
    (13, 0x800A372C): ('OBJ', 'switch case of 0x800A35A8: s0 = a0 = the object, set at entry'),
    (13, 0x800A3CFC): ('OBJ', 'switch case of 0x800A3C14: s0 = a0 = the object, set at 0x800A3C28'),
    # m2 (2026-12-17)
    (2, 0x800A1628): ('OBJ', 'routine 0x800A1608: a0 (kept in s1) just went to the engine 0x8007BA94 (PP 0x80073BE8); '
                             'the same base has +0x6C/+0x8 to the animation step 0x80055190, +0x58 per-tick slot, '
                             '+0x4A think byte, +0xD4 speed (as m0 0x800A1870)'),
    (2, 0x800A1794): ('OBJ', 'same base as 0x800A1628: +0x58 per-tick slot, called with a0 = the object'),
    (2, 0x800A17A4): ('OBJ', 'same base as 0x800A1628: +0x4A think byte passed to the per-tick slot'),
    (2, 0x800A2F88): ('ABS', 'base is the point-class array 0x801E46D8 + index x 52: +0x306 = event point +6 in the '
                             'point array 0x801E49D8 (block +0x300). PP keeps the same gap (0x801D8F50 / 0x801D9250) '
                             'and the same 52-byte points, so the offset stays'),
    (2, 0x800A324C): ('ABS', 'base is the boot-program byte table 0x80036FEC + index: +0x100 is its second half. '
                             'globals.tsv pairs both 0x80036FEC and 0x800370EC high with the same 0x100 gap on PP'),
    (2, 0x800A3994): ('TYPEPLC', 'a3 = object-type block 0x801E65E8, + index x 44 + 0x174 = placement +0x14 '
                                 '(placement records start at block +0x160 on MoA, +0x580 on PP: moa_code.py)'),
    (2, 0x800A39A4): ('TYPEPLC', 'same store as 0x800A3994'),
    (2, 0x800A3A70): ('MSG', 'message ring 0x800AE5D8 +0xB0 = message offset table; +0x13E is message 159 (as m0 0x800A3048)'),
    (2, 0x800A3AF4): ('MSG', 'same as 0x800A3A70'),
    # m12 (2026-12-17)
    (12, 0x800A28C8): ('OBJ', 'routine 0x800A2718: a0 (s2) is compared with every pool object (skips itself) and its '
                              '+8/+0xC position is read; the nearest object is stored at +0x50 (target slot)'),
    (12, 0x800A417C): ('ABS', 'same point-class base + index x 52 + 0x306 read as m2 0x800A2F88'),
    (12, 0x800A4440): ('ABS', 'same boot-program byte table 0x80036FEC +0x100 as m2 0x800A324C'),
}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--work', default='/home/claude/work'); ap.add_argument('--mods', default=','.join(map(str, range(20))))
    ap.add_argument('--show-unknown', type=int, default=0)
    a = ap.parse_args()
    moved = R.load_fields()
    tot = collections.Counter()
    for n in map(int, a.mods.split(',')):
        m = R.Mod(open(os.path.join(a.work, 'ma-disc/unpacked/GG/COM/FDAT/%03d.bin' % (5 * n)), 'rb').read())
        m.mission = n
        dead = set(); code = R.descend(m, dead); live = code - dead
        bases = analyse(m, code)
        c = collections.Counter(); unk = []
        for ad in sorted(live):
            w = m.word(ad); op = w >> 26; rs = (w >> 21) & 31; im = w & 0xFFFF
            if op in R.LOADSTORE and rs not in (0, 28, 29) and im < 0x400 and (im in moved or 0x3A <= im <= 0x42):
                t = HAND.get((n, ad), (None,))[0] or bases.get(ad) or 'unknown'
                if isinstance(t, tuple): t = 'ABS'
                c[t] += 1
                if t in ('unknown', 'MIX'): unk.append(ad)
        tot.update(c); s = sum(c.values())
        print('mission %2d: %4d moved-field sites | ' % (n, s) + ' '.join('%s %d' % kv for kv in sorted(c.items())))
        if a.show_unknown: print('   unknown e.g.', ' '.join('%08X' % x for x in unk[:a.show_unknown]))
    s = sum(tot.values())
    print('TOTAL %d sites | ' % s + ' '.join('%s %d (%d%%)' % (k, v, 100 * v // s) for k, v in sorted(tot.items())))

if __name__ == '__main__':
    main()
