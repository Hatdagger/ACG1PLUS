#!/usr/bin/env python3
"""Ambient 'sound box' stage objects on Project Phantasma's fight stages (20-39).

Finds, in each stage code file, the routine that calls the engine's box-sound routine (VS 0x8004BD44,
arena 0x8004C1DC), the object-type init that installs it, and lists the
stage objects of that type with their box and sound bytes. Prints numbers only (no game data kept).
usage: python3 -I tools/mapping/stages/sound_boxes.py pp-disc/unpacked/GG/COM/FDAT
See docs/research/mapping/ambient-sound.md. Prints a table; do not commit its output.
"""
import struct, sys
F = sys.argv[1]

def chunks(d):
    o, out = 0, []
    while o + 4 <= len(d) and len(out) < 14:
        n = struct.unpack_from('<I', d, o)[0]; out.append(d[o + 4:o + 4 + n]); o += 4 + n
    return out

def words(b):
    return [struct.unpack_from('<I', b, i)[0] for i in range(0, len(b) - 3, 4)]

def func_start(w, i):
    # walk back to the stack-frame set-up (addiu sp, sp, -n)
    while i > 0:
        x = w[i]
        if x >> 16 == 0x27BD and x & 0x8000: return i
        i -= 1
    return 0

def consts(w, base):
    """addresses built by lui/addiu pairs -> set"""
    out, hi = set(), {}
    for i, x in enumerate(w):
        op = x >> 26; rt = (x >> 16) & 31; rs = (x >> 21) & 31
        if op == 15: hi[rt] = (x & 0xFFFF) << 16
        elif op == 9 and rs in hi:
            v = (hi[rs] + ((x & 0xFFFF) ^ 0x8000) - 0x8000) & 0xFFFFFFFF; out.add((v, i))
    return out

for s in range(20, 40):
    data = chunks(open('%s/%03d.bin' % (F, 5 * s + 4), 'rb').read())
    types, objs = data[8], data[9]
    nt = struct.unpack_from('<I', types, 0)[0]
    boxtypes = set(); seen = []
    for k, base, tgt in ((1, 0x8008F5D0, 0x8004BD44), (2, 0x800956F0, 0x8004C1DC)):
      try: code = open('%s/%03d.bin' % (F, 5 * s + k), 'rb').read()
      except OSError: continue
      if len(code) < 0x100: continue
      w = words(code); before = set(boxtypes)
      if True:
        calls = [i for i, x in enumerate(w) if x == (0x0C000000 | ((tgt >> 2) & 0x3FFFFFF))]
        cs = consts(w, base)
        for i in calls:
            fs = base + 4 * func_start(w, i)
            users = {base + 4 * func_start(w, j) for v, j in cs if v == fs}
            for t in range(64):
                if 0xA0 + 4 * t + 4 > len(code): break
                if struct.unpack_from('<I', code, 0xA0 + 4 * t)[0] in users: boxtypes.add(t)
      seen.append('VS' if k == 1 else 'arena')
    rows = []
    for k in range(512):
        r = objs[32 * k: 32 * k + 32]
        t = struct.unpack_from('<h', r, 6)[0]
        if t < 0 or t not in boxtypes: continue
        cx, cy, cz = struct.unpack_from('<hhh', r, 0)
        bx = struct.unpack_from('<6b', r, 0x10)
        fade = struct.unpack_from('<H', r, 0x16)[0]
        sid = 110 + r[0x18]
        rows.append('obj%d type%d centre(%d,%d,%d) box x%d..%d y%d..%d z%d..%d fade%d id%d hnd%d vol%d pitch%d wob%d'
                    % (k, t, cx, cy, cz, bx[0] * 256, bx[3] * 256, bx[1] * 256, bx[4] * 256, bx[2] * 256, bx[5] * 256,
                       fade, sid, r[0x19], r[0x1A], struct.unpack_from('<b', r, 0x1B)[0], r[0x1C]))
    print('stage %d (%s code): box types %s, %d box(es)' % (s, '+'.join(seen), sorted(boxtypes), len(rows)))
    for x in rows: print('   ', x)
