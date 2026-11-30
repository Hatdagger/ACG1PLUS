#!/usr/bin/env python3
"""Step-by-step pictures of the Phantasma blade swing with the hit test drawn over them.

Usage: FEELDIFF_WORK=<folder holding pp-disc/> python3 -I tools/mapping/blade/blade_frames.py OUT_DIR
           [--set 0] [--arms 128] [--dist WORLD_UNITS] [--forward-held]

Reads the owner's Project Phantasma disc (pp-work pack, extracted and set up) and writes, for the ground slash
(animation 56) and the air slash (animation 47):
  OUT_DIR/ground-step-NN.png, OUT_DIR/air-step-NN.png   one picture per step (top view + side view)
  OUT_DIR/ground-sheet.png, OUT_DIR/air-sheet.png       every step on one sheet
  OUT_DIR/reach.txt                                     the beam's reach and the farthest target it can touch
The pictures are drawn from the disc, so they are game-derived: don't commit them (docs/no-game-code.md).

What is drawn (all from the disc or from docs/research/mapping/blade.md):
- The AC: every piece of the body set's skeleton (PA entry 0) posed at that step, drawn as the outline of the
  piece's vertices (core 2, legs 18, head 62, arms ARMS of set SET = the starting AC on set 0).
- The beam: the blade line the hit test uses (`0x80052DF4`): two points from the arms part's slot-17 piece
  (the piece's point list, second point of each pair), posed by node 5. Red on hit steps, blue otherwise;
  solid on steps the beam is shown, dotted on steps it is hidden (the line is still tested).
- The hit test on hit steps: the line halfway between last step's line and this one, plus this step's line,
  against the target's upright cylinder (radius 100, height 225, set 0: 212; world units).
- Units: the model is in model units, 4 to a world unit (pa-archives.md §4); the report and --dist are world units.
- Ground slash movement: the root-motion track (PA entry 1) to step 6, then 64 a step along the facing
  (Forward held) or 64, 44, 24, 4, 0 (not held). Air slash: drawn in the AC's own frame (the homing dash
  is not drawn; the target is placed DIST in front at the AC's height).
Guesses: the model's y = 0 is the AC's feet (cylinder from the feet up: centre = y - height/2); the target stands still straight ahead.
"""
import argparse
import math
import os
import struct
import sys

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
from scipy.spatial import ConvexHull  # noqa: E402

W = os.environ.get('FEELDIFF_WORK', '.').rstrip('/') + '/'
BLADE_NODE, BLADE_SLOT = 5, 17
CYL_R = 400     # model units (4 = 1 world unit); 100 world
U = 4
GROUND = dict(name='ground', anim=56, hits=range(7, 12), beam_last=20)
AIR = dict(name='air', anim=47, hits=range(6, 8), beam_last=10)


def u16(d, o): return struct.unpack_from('<H', d, o)[0]
def s16(d, o): return struct.unpack_from('<h', d, o)[0]
def u32(d, o): return struct.unpack_from('<I', d, o)[0]


def entry(setn, e):
    p = W + 'pp-disc/unpacked/GG/P%d/PA%02d/%03d.bin' % (setn // 20, setn, e)
    return open(p, 'rb').read()


# ---- skeleton and animations (PA entry 0) ----------------------------------------------------------------

class Body:
    def __init__(self, d):
        self.d = d
        p = u32(d, 12) + 2
        self.nodes = []
        while d[p] == 8:
            self.nodes.append(d[p + 1]); p += 2
        self.parent, self.slot = {}, {}
        while d[p] in (2, 3):
            a, b = d[p + 1], u16(d, p + 2)
            if d[p] == 2: self.slot[a] = b
            else: self.parent[a] = -1 if b == 0xFFFF else b
            p += 4
        self.list = u32(d, 16)
        self.stop = u32(d, 20)

    def frames(self, a):
        """[(start tick, {node: (rot or None, pos or None)}), ...]; frame 0 absolute, later ones steps."""
        d, lst = self.d, self.list
        off = u32(d, lst + 4 * a)
        p = lst + off
        n = s16(d, p + 2); p += 6
        holds = [s16(d, p + 2 * i) for i in range(n - 1)]; p += 2 * (n - 1)
        out, t = [], 0
        for f in range(n):
            k = s16(d, p); p += 2
            recs = {}
            for _ in range(k):
                desc = u16(d, p); p += 2
                node, fl = desc >> 8, desc & 0xFF
                vals = []
                for m in ((fl >> 2) & 3, (fl >> 6) & 3):
                    if m == 1:
                        vals.append([s16(d, p + 2 * c) for c in range(3)]); p += 6
                    elif m == 2:
                        vals.append([struct.unpack_from('<b', d, p + c)[0] for c in range(3)]); p += 4
                    elif m == 3:
                        vals.append([0, 0, 0])
                    else:
                        vals.append(None)
                recs[node] = tuple(vals)
            out.append((t, recs))
            if f < n - 1: t += holds[f]
        return out

    def pose(self, frames, tick, base=None):
        """Node values at `tick`: base pose, then frame 0 (absolute) and the steps after it up to tick."""
        rot = {n: list(v) for n, v in (base or {}).get('rot', {}).items()}
        pos = {n: list(v) for n, v in (base or {}).get('pos', {}).items()}
        for i, (t, recs) in enumerate(frames):
            if t > tick: break
            for n, (r, q) in recs.items():
                for src, dst in ((r, rot), (q, pos)):
                    if src is None: continue
                    if i == 0: dst[n] = list(src)
                    else:
                        cur = dst.setdefault(n, [0, 0, 0])
                        for c in range(3): cur[c] += src[c]
        return dict(rot=rot, pos=pos)

    def matrices(self, pose):
        rot, pos = pose['rot'], pose['pos']
        out = {}

        def world(n):
            if n in out: return out[n]
            m = np.eye(4)
            par = self.parent.get(n, -1)
            if par >= 0: m = world(par).copy()
            loc = np.eye(4)
            loc[:3, 3] = pos.get(n, [0, 0, 0])
            loc[:3, :3] = rotm(rot.get(n, [0, 0, 0]))
            out[n] = m @ loc
            return out[n]
        for n in self.nodes: world(n)
        return out


def rotm(a):
    """PlayStation RotMatrix: M = Rx * Ry * Rz, 4096 = a full turn."""
    x, y, z = (v * 2 * math.pi / 4096 for v in a)
    cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
    rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return rx @ ry @ rz


# ---- part models (TMD-style object tables) ---------------------------------------------------------------

def pieces(m):
    """{slot: vertex array} for the full-detail group; plus the slot-17 blade points if present."""
    n = u32(m, 12)
    out, blade = {}, None
    for i in range(n):
        o = 0x18 + 28 * i
        vt, nv = u32(m, o), u32(m, o + 4) & 0xFFFF
        slot = u16(m, o + 0x16)
        out[slot] = np.array([struct.unpack_from('<3h', m, 0x18 + vt + 8 * k) for k in range(nv)], float)
        if slot == BLADE_SLOT:
            xt = 0x18 + u32(m, o + 24) + 8     # point pairs (16 bytes) after the centre point
            # vertex ids 0 and 1, second point of each pair (the posed case, `0x80053034`)
            blade = np.array([struct.unpack_from('<3h', m, xt + 16 * k + 8) for k in range(2)], float)
    return out, blade


def root_track(setn, a):
    d = entry(setn, 1)[4:]
    off = u16(d, 12 + 2 * a) + 12
    kc = u16(d, off + 6) & 0x7FFF
    return [struct.unpack_from('<Hhhh', d, off + 8 + 8 * k) for k in range(kc)]


def track_z(keys, step):
    """Root z (model units, forward negative) at `step`, linear between keys, 0 before the first."""
    prev = (0, 0)
    for f, _, _, z in keys:
        if step <= f:
            f0, z0 = prev
            return z0 + (z - z0) * (step - f0) / max(f - f0, 1)
        prev = (f, z)
    return prev[1]


# ---- hit test --------------------------------------------------------------------------------------------

def seg_cyl(a, b, c, r, h):
    """Does segment a-b (game space, y down) touch the upright cylinder at c (feet), radius r, height h?"""
    best = None
    for t in np.linspace(0, 1, 65):
        p = a + (b - a) * t
        if -h <= p[1] - c[1] <= 0:
            dd = math.hypot(p[0] - c[0], p[2] - c[2])
            best = dd if best is None else min(best, dd)
    return best is not None and best <= r, best


# ---- drawing ---------------------------------------------------------------------------------------------

def hull(ax, pts, **kw):
    if len(pts) < 3: return
    try:
        h = ConvexHull(pts)
    except Exception:
        return
    ax.fill(pts[h.vertices, 0], pts[h.vertices, 1], **kw)


def run(args):
    body = Body(entry(args.set, 0))
    parts = {}
    blade = None
    for e in (2, 18, 62, args.arms):
        p, b = pieces(entry(args.set, e))
        parts.update(p)
        if b is not None: blade = b
    if blade is None: sys.exit('the arms part has no slot-17 blade points (weapon arms?)')
    slot_node = {s: n for n, s in body.slot.items()}
    bind = body.pose(body.frames(0), 0)
    cyl_h = (212 if args.set == 0 else 225) * U
    os.makedirs(args.out, exist_ok=True)
    report = []

    for mv in (GROUND, AIR):
        fr = body.frames(mv['anim'])
        last = max(t for t, _ in fr)
        steps = list(range(0, max(last + 1, max(mv['hits']) + 3)))
        keys = root_track(args.set, mv['anim'])
        vel = [v * U for v in ([64] * 5 if args.forward_held else [64, 44, 24, 4, 0])]
        lines, fwd, prev_line, hits = {}, {}, None, []
        for s in steps:
            if mv is GROUND:
                z = -track_z(keys, min(s, 6))
                z += sum(vel[:max(0, min(s, 11) - 6)])
                fwd[s] = z
            else:
                fwd[s] = 0.0
            M = body.matrices(body.pose(fr, s, bind))
            bl = (M[BLADE_NODE] @ np.c_[blade, np.ones(2)].T).T[:, :3]
            bl[:, 2] -= fwd[s]                  # forward = -z
            lines[s] = bl
        # farthest target the swing can touch (target straight ahead, standing still)
        far = 0
        for dw in range(0, 1501, 5):
            tgt = np.array([0.0, 0.0, -dw * U])
            ok = False
            for s in mv['hits']:
                cur = lines[s]; half = (lines[s - 1] + cur) / 2
                ok = ok or seg_cyl(half[0], half[1], tgt, CYL_R, cyl_h)[0] or seg_cyl(cur[0], cur[1], tgt, CYL_R, cyl_h)[0]
            if ok: far = dw
        dist = (args.dist if args.dist else far) * U
        for s in steps:
            if s in mv['hits']:
                cur = lines[s]
                half = (lines[s - 1] + cur) / 2 if s - 1 in lines else cur
                tgt = np.array([0.0, 0.0, -dist])
                h1, d1 = seg_cyl(half[0], half[1], tgt, CYL_R, cyl_h)
                h2, d2 = seg_cyl(cur[0], cur[1], tgt, CYL_R, cyl_h)
                hits.append((s, int(h1) + int(h2)))
        blen = float(np.linalg.norm(blade[1] - blade[0])) / U
        report.append('%s slash (anim %d, %d steps, hit steps %d-%d): beam %.0f long; target %d ahead -> %s; '
                      'farthest centre-to-centre distance at the press that still gets touched: %d'
                      % (mv['name'], mv['anim'], len(steps), mv['hits'][0], mv['hits'][-1], blen, dist // U,
                         ', '.join('step %d: %d line hit(s)' % h for h in hits), far))

        sheet_cols = 6
        rows = math.ceil(len(steps) / sheet_cols)
        sf, sax = plt.subplots(rows, sheet_cols, figsize=(sheet_cols * 2.4, rows * 3.4), squeeze=False)
        for s in steps:
            M = body.matrices(body.pose(fr, s, bind))
            fig, axs = plt.subplots(1, 2, figsize=(9, 5))
            for k, axset in enumerate(((axs[0], axs[1]), (sax[s // sheet_cols, s % sheet_cols], None))):
                draw(axset, body, parts, slot_node, M, fwd[s], lines, s, mv, dist, cyl_h, small=k == 1)
            fig.suptitle('%s slash, step %d' % (mv['name'], s))
            fig.tight_layout()
            fig.savefig(os.path.join(args.out, '%s-step-%02d.png' % (mv['name'], s)), dpi=90)
            plt.close(fig)
        for i in range(len(steps), rows * sheet_cols):
            sax[i // sheet_cols, i % sheet_cols].axis('off')
        sf.suptitle('%s slash top view, forward = up; red = hit step, ring = target r%d at %d)'
                    % (mv['name'], CYL_R // U, dist // U))
        sf.tight_layout()
        sf.savefig(os.path.join(args.out, '%s-sheet.png' % mv['name']), dpi=80)
        plt.close(sf)

    open(os.path.join(args.out, 'reach.txt'), 'w').write('\n'.join(report) + '\n')
    print('\n'.join(report))


def draw(axs, body, parts, slot_node, M, fwd, lines, s, mv, dist, cyl_h, small):
    top, side = axs
    for slot, v in parts.items():
        n = slot_node.get(slot)
        if n is None or len(v) == 0: continue
        w = (M[n] @ np.c_[v, np.ones(len(v))].T).T[:, :3]
        w[:, 2] -= fwd
        hull(top, np.c_[w[:, 0], -w[:, 2]], color='0.6', alpha=0.5, lw=0)
        if side: hull(side, np.c_[-w[:, 2], -w[:, 1]], color='0.6', alpha=0.5, lw=0)
    on = s in mv['hits']
    col = 'red' if on else 'tab:blue'
    if on and s - 1 in lines:   # swept area between last step's line and this one
        a, b = lines[s - 1], lines[s]
        top.fill([a[0, 0], a[1, 0], b[1, 0], b[0, 0]], [-a[0, 2], -a[1, 2], -b[1, 2], -b[0, 2]],
                 color='red', alpha=0.2, lw=0)
    bl = lines[s]
    shown = s % 2 == 0 and s <= mv['beam_last']    # toggled every step from off; even steps show (blade.md §6b)
    ls = '-' if shown else ':'
    top.plot(bl[:, 0], -bl[:, 2], color=col, lw=2.5 if not small else 1.5, ls=ls)
    if side: side.plot(-bl[:, 2], -bl[:, 1], color=col, lw=2.5 if not small else 1.5, ls=ls)
    top.add_patch(plt.Circle((0, dist), CYL_R, fill=False, ec='red' if on else '0.4', ls='--'))
    if side: side.add_patch(plt.Rectangle((dist - CYL_R, 0), 2 * CYL_R, cyl_h, fill=False, ec='red' if on else '0.4', ls='--'))
    for ax, lims in ((top, ((-900, 900), (-300, max(dist + 600, 900)))),
                     (side, ((-300, max(dist + 600, 900)), (-100, 1000)))):
        if ax is None: continue
        ax.set_xlim(*lims[0]); ax.set_ylim(*lims[1]); ax.set_aspect('equal')
        if small:
            ax.set_xticks([]); ax.set_yticks([])
    top.set_title('step %d%s' % (s, ' HIT' if mv and s in mv['hits'] else ''), fontsize=8 if small else 10,
                  color=col if on else 'black')
    if not small:
        top.set_xlabel('top view (forward = up)'); side.set_xlabel('side view (forward = right)')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('out')
    ap.add_argument('--set', type=int, default=0)
    ap.add_argument('--arms', type=int, default=128)
    ap.add_argument('--dist', type=int, default=0, help='target distance (world); default = farthest that still gets touched')
    ap.add_argument('--forward-held', action='store_true')
    run(ap.parse_args())
