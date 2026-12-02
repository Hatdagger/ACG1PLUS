#!/usr/bin/env python3
"""Back cannon mounting on Project Phantasma bodies (two-legged, four-legged, caterpillar): a read-only survey.

Reads the player's own extracted work pack (pp-disc/ after its setup.py) from the folder in ACG_WORK. Prints
numbers only: nothing from the disc is stored and the output must not be committed (rerun it instead).
Notes: docs/research/mapping/back-cannons-quad-cat.md.

  python3 -I cannon_mounts.py tables      # cannon aim tables 3/4, recoil layers 1/2, layer lengths, per body family
  python3 -I cannon_mounts.py pieces      # where each cannon's two pieces sit, stowed and in the stance (sets 0, 6, 1)
"""
import glob, math, os, struct, sys, collections

W = os.environ.get("ACG_WORK", ".").rstrip("/") + "/pp-disc/unpacked/GG/"
u16 = lambda d, o: struct.unpack_from("<H", d, o)[0]
u32 = lambda d, o: struct.unpack_from("<I", d, o)[0]
CANNONS = {27: "WC-CN35", 28: "WC-ST120", 29: "WC-LN350", 30: "WC-GN230", 31: "WC-XP4000", 32: "WC-XC8000",
           33: "WC-01QL", 34: "WC-SPGUN", 35: "WC-IR24"}


def ent(s, e):
    p = glob.glob(W + "P*/PA%02d/%03d.bin" % (s, e))
    return open(p[0], "rb").read() if p else None


def joint_table(d):
    p, end, slot, par = u32(d, 12) + 2, u32(d, 16), {}, {}
    while p < end:
        w = u16(d, p); op, j = w & 15, w >> 8; p += 2
        if op in (2, 3):
            a = u16(d, p); p += 2
            if op == 2: slot[j] = a
            else: par[j] = None if a == 0xFFFF else a
        elif op != 8: break
    return slot, par


def aim_table(d, i):
    o = u32(d, u32(d, 20) + 4 * i); n = u16(d, o)
    head = [struct.unpack_from("<3h", d, o + k) for k in (2, 8, 14)]
    joints = [(u16(d, o + 20 + 20 * k),) + tuple(struct.unpack_from("<3h", d, o + 22 + 20 * k + 6 * m) for m in range(3))
              for k in range(n)]
    return head, joints


def layer(d, i):
    o = u32(d, u32(d, 24) + 4 * i); n = u16(d, o)
    js = struct.unpack_from("<%dH" % n, d, o + 2); p = o + 2 + 2 * n
    last, count, _ = struct.unpack_from("<3h", d, p); p += 6
    durs = struct.unpack_from("<%dh" % (count - 1), d, p) if count > 1 else (); p += 2 * max(count - 1, 0)
    keys, t = [], 0
    for f in range(count):
        m = u16(d, p); p += 2
        for _ in range(m):
            desc = u16(d, p); fl = desc & 0xFF; p += 2; r = None
            if (fl >> 2) & 3 == 1: r = struct.unpack_from("<3h", d, p); p += 6
            elif (fl >> 2) & 3 == 2: r = struct.unpack_from("<3b", d, p); p += 4
            if (fl >> 6) & 3 == 1: p += 6
            elif (fl >> 6) & 3 == 2: p += 4
            keys.append((t, desc >> 8, r))
        t += durs[f] if f < len(durs) else 0
    return js, last, keys


def layer_lengths(s):
    e = ent(s, 1); return struct.unpack_from("<3H", e, 4 + u32(e, 12))


def tables():
    groups = collections.defaultdict(list)
    for s in range(72):
        d = ent(s, 0)
        key = (d[5],) + tuple(repr(aim_table(d, i)) for i in (3, 4)) + tuple(repr(layer(d, i)) for i in (1, 2)) + (layer_lengths(s),)
        groups[key].append(s)
    for key, sets in groups.items():
        d = ent(sets[0], 0); slot, par = joint_table(d)
        print("sets %s: %d joints, layer length table %s (the game uses entry 0 + layer number)" % (sets, d[5], key[-1]))
        for i in (3, 4):
            (rest, mn, mx), js = aim_table(d, i)
            print("  aim table %d: rest %s  min %s  max %s" % (i, rest, mn, mx))
            for j, r, wn, wp in js:
                print("    joint %2d (parent %s)  rest %s  weight -%s +%s" % (j, par.get(j), r, wn, wp))
        for i in (1, 2):
            js, last, keys = layer(d, i)
            print("  layer %d: joints %s, %d steps, keys %s" % (i, js, last, keys or "none"))


def rot(r):
    if r is None: return [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
    a, b, c = [x * 2 * math.pi / 4096 for x in r]
    X = [[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]]
    Y = [[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]]
    Z = [[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]]
    mul = lambda A, B: [[sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    return mul(mul(X, Y), Z)


def frame0(d):
    """Joint rotations and positions of main animation 0, frame 0 (standing), the stowed pose."""
    base = u32(d, 16); o = base + u32(d, base); p = o + 6; st = {}
    count = struct.unpack_from("<3h", d, o)[1]; p += 2 * max(count - 1, 0)
    n = u16(d, p); p += 2
    for _ in range(n):
        desc = u16(d, p); fl = desc & 0xFF; p += 2; r = q = None
        if (fl >> 2) & 3 == 1: r = struct.unpack_from("<3h", d, p); p += 6
        elif (fl >> 2) & 3 == 2: r = struct.unpack_from("<3b", d, p); p += 4
        if (fl >> 6) & 3 == 1: q = struct.unpack_from("<3h", d, p); p += 6
        elif (fl >> 6) & 3 == 2: q = struct.unpack_from("<3b", d, p); p += 4
        st[desc >> 8] = [r, q]
    return st


def place(par, st, node, v):
    while node is not None:
        r, q = st.get(node, [None, None]); R = rot(r); q = q or (0, 0, 0)
        v = [sum(R[i][k] * v[k] for k in range(3)) + q[i] for i in range(3)]
        node = par.get(node)
    return v


def pieces():
    # (set, mount joint, barrel joint, mount angle in the stance); two-legged = after the crouch (anim 45 adds 1024)
    for s, mount, barrel, up, name in ((0, 39, 40, 1024, "two-legged"), (6, 46, 47, 0, "four-legged"), (1, 30, 31, 0, "caterpillar")):
        d = ent(s, 0); slot, par = joint_table(d); inv = {v: k for k, v in slot.items()}
        for tag, over in (("stowed", {}), ("stance", {mount: (up, 0, 0), barrel: (0, 0, 0)})):
            st = frame0(d)
            for j, r in over.items(): st.setdefault(j, [None, None])[0] = r
            for pid, pname in CANNONS.items():
                m = ent(s, 150 + pid); nobj = u32(m, 20); row = []
                for k in range(u32(m, 12)):
                    o = 0x18 + 28 * k; vt, nv = u32(m, o), u16(m, o + 4)
                    pts = [place(par, st, inv[u16(m, o + 0x16)], struct.unpack_from("<3h", m, 0x18 + vt + 8 * i)) for i in range(nv)]
                    row.append("piece %d: front(-)/back(+) %5d..%5d  height above hips %5d..%5d" % (
                        k, min(p[2] for p in pts), max(p[2] for p in pts), -max(p[1] for p in pts), -min(p[1] for p in pts)))
                print("%-11s %-6s %-10s %s" % (name, tag, pname, " | ".join(row)))


if __name__ == "__main__":
    {"tables": tables, "pieces": pieces}.get(sys.argv[1] if len(sys.argv) > 1 else "", lambda: print(__doc__))()
