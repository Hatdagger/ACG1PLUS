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
    states = {entry: dict(argt)}; work = [entry]; base = {}; calls = collections.defaultdict(list); cbs = []
    guard = 0
    while work and guard < 300000:
        a = work.pop(); guard += 1
        if not m.inside(a): continue
        st = dict(states[a]); w = m.word(a); op = w >> 26; rt = (w >> 16) & 31; fn = w & 63
        if is_delay(w):
            if m.inside(a + 4): step(m, a + 4, m.word(a + 4), st, base, calls, cbs)
            if op == 3:
                t = ((w & 0x3FFFFFF) << 2) | 0x80000000
                if m.inside(t): calls[t].append({r: st.get(r) for r in (4, 5, 6, 7)})
                else:
                    for r in (4, 5, 6, 7):
                        f = st.get(('fn', r))
                        if f: calls[('ext', f)].append(None)
                for r in CALLER_SAVED: st.pop(r, None); st.pop(('hi', r), None); st.pop(('fn', r), None); st.pop(('k', r), None)
                if t in RET: st[2] = RET[t]
                nxt = [a + 8]
            elif op == 0 and fn == 9:
                for r in CALLER_SAVED: st.pop(r, None); st.pop(('hi', r), None); st.pop(('fn', r), None); st.pop(('k', r), None)
                nxt = [a + 8]
            elif op == 0 and fn == 8: nxt = switch_cases(m, a, w, code)
            elif op == 2: nxt = [((w & 0x3FFFFFF) << 2) | (a & 0xF0000000)]
            else:
                t = a + 4 + 4 * s16(w & 0xFFFF)
                nxt = [t] if (op == 4 and (w >> 16) & 0x3FF == 0) else [a + 8, t]
        else:
            step(m, a, w, st, base, calls, cbs); nxt = [a + 4]
        for n in nxt:
            if not m.inside(n): continue
            if n in states:
                old = states[n]; new = {r: t for r, t in old.items() if st.get(r) == t}
                if new != old: states[n] = new; work.append(n)
            else:
                states[n] = dict(st); work.append(n)
    return base, calls, cbs

def drop(st, r):
    for k in (r, ('hi', r), ('fn', r), ('k', r)): st.pop(k, None)

def step(m, a, w, st, base, calls, cbs):
    op = w >> 26; rs = (w >> 21) & 31; rt = (w >> 16) & 31; rd = (w >> 11) & 31; im = w & 0xFFFF
    if op == 15:
        drop(st, rt); st[('hi', rt)] = im << 16; st[('k', rt)] = im << 16; return
    if op in R.LOADSTORE:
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
            st[('sp', im)] = st.get(rt); return
        if rs == 29 and op == 35:
            v = st.get(('sp', im)); drop(st, rt)
            if v: st[rt] = v
            return
        if op in (32, 33, 34, 35, 36, 37, 38):
            k = st.get(('k', rs)); drop(st, rt)
            if k is not None and op == 35 and ((k + s16(im)) & 0xFFFFFFFF) == CUR_OBJ: st[rt] = 'OBJ'
        return
    if op in (9, 13):
        k = st.get(('k', rs)); t = st.get(rs)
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
        if op == 9 and im == 0 and t: st[rt] = t
        return
    if op == 0:
        fn = w & 63
        if fn in (33, 37, 32) and (rt == 0 or rs == 0):
            src = rs if rt == 0 else rt
            vals = {k: st.get(k) for k in ('t', 'hi', 'fn', 'k')}
            t = st.get(src); f = st.get(('fn', src)); h = st.get(('hi', src)); k = st.get(('k', src))
            drop(st, rd)
            if t: st[rd] = t
            if f is not None: st[('fn', rd)] = f
            if h is not None: st[('hi', rd)] = h
            if k is not None: st[('k', rd)] = k
            return
        if fn in (8, 9, 24, 25, 26, 27, 17, 19): return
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
    for a in code:
        if (m.word(a) >> 16) == 0x27BD and (m.word(a) & 0x8000) and a not in entry:
            entry[a] = {}
    for (mn, f), (role, _why) in ROOTS.items():
        if mn == getattr(m, 'mission', None) or mn is None:
            if m.inside(f) and f in code: entry.setdefault(f, {})[4] = role
    fixed = {k: dict(v) for k, v in entry.items()}
    bases = {}
    for it in range(6):
        callargs = collections.defaultdict(list); cbroles = collections.defaultdict(set)
        bases = {}
        for f, args in entry.items():
            b, calls, cbs = run_func(m, f, args, code)
            for a, t in b.items():
                if t is None: continue          # an entry that doesn't know the register says nothing
                if bases.get(a) is not None and bases[a] != t: bases[a] = 'MIX'
                else: bases[a] = t
            for t, lst in calls.items():
                if isinstance(t, tuple): cbroles[t[1]].add('OBJ'); continue
                lst = [c for c in lst if c]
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
            if f in cbroles and len(cbroles[f]) == 1 and 4 not in args: args[4] = next(iter(cbroles[f]))
            new[f] = args
        if new == entry: break
        entry = new
    return bases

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
    # m12 MT state routines: sites in switch cases (jump table), where the type pass starts with nothing known.
    # s0 = a0 = the object from the routine's entry (ROOTS), callee-saved, not written before the site.
    (12, 0x800A19EC): ('OBJ', 'switch case in 0x800A1988: s0 = the object'),
    (12, 0x800A1A7C): ('OBJ', 'switch case in 0x800A1988: s0 = the object'),
    (12, 0x800A1A80): ('OBJ', 'switch case in 0x800A1988: s0 = the object'),
    (12, 0x800A1A88): ('OBJ', 'switch case in 0x800A1988: s0 = the object'),
    (12, 0x800A1DA8): ('OBJ', 'switch case in 0x800A1C24: s0 = the object'),
    (12, 0x800A2378): ('OBJ', 'switch case in 0x800A229C: s0 = the object'),
    (12, 0x800A2AD4): ('OBJ', 'switch case in 0x800A2A70: s0 = the object'),
    (12, 0x800A2B64): ('OBJ', 'switch case in 0x800A2A70: s0 = the object'),
    (12, 0x800A2B68): ('OBJ', 'switch case in 0x800A2A70: s0 = the object'),
    (12, 0x800A2B70): ('OBJ', 'switch case in 0x800A2A70: s0 = the object'),
    (12, 0x800A2E90): ('OBJ', 'switch case in 0x800A2D0C: s0 = the object'),
    (12, 0x800A3460): ('OBJ', 'switch case in 0x800A3384: s0 = the object'),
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
