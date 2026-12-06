#!/usr/bin/env python3
"""Find where a Phantasma VS-engine address (FDAT 204) sits in another PP fight engine.

  python3 -I tools/mapping/engine_copies.py FDAT_DIR 205,202 0x80076A54 0x8008A888 ...

FDAT_DIR holds NNN.bin from your own disc (pp-work pack: pp-disc/unpacked/GG/COM/FDAT). All PP
fight modules load at 0x800490D0. For each address it prints, per target module:
  - "bytes N"  : the N bytes at the address occur exactly once in the target (data tables, and code
                 whose calls all go to the boot program);
  - "code K/J" : local code-shape votes (6- or 4-instruction runs with addresses and field offsets
                 masked, as in engine_xlate.py), K for the winner, J for the runner-up, plus how much
                 of a +-10 instruction window matches ("win NN%").
A result with fewer than 15 votes, or less than twice the runner-up, and a window under 80% is
printed as WEAK: read both copies before using it. Jump tables (code pointers) need their entries
mapped one by one (see engine-copies.md). Prints addresses only; nothing from the disc is written.
"""
import collections
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import engine_xlate as ex  # noqa: E402

BASE = 0x800490D0


def load(fdat_dir, n):
    raw = open(os.path.join(fdat_dir, '%d.bin' % n), 'rb').read()
    words = [int.from_bytes(raw[4 * i:4 * i + 4], 'little') for i in range(len(raw) // 4)]
    norm = [ex.norm(w) for w in words]
    idx = {}
    for k in (6, 4):
        d = collections.defaultdict(list)
        for i in range(len(norm) - k):
            q = tuple(norm[i:i + k])
            if len(set(q)) > 2:
                d[q].append(i)
        idx[k] = d
    starts = {0} | {i + 2 for i, w in enumerate(words) if w == 0x03E00008}
    return dict(raw=raw, norm=norm, idx=idx, n=len(norm), starts=starts)


def _votes(src, dst, i0, span, k):
    v = collections.Counter()
    for j in range(i0 - span, i0 + span):
        if j < 0 or j + k > src['n']:
            continue
        q = tuple(src['norm'][j:j + k])
        ps = dst['idx'][k].get(q, [])
        if 0 < len(ps) <= 3 and len(src['idx'][k].get(q, [])) <= 3:
            for p in ps:
                v[p - j] += 1
    return v


def code_map(src, dst, a):
    i0 = (a - BASE) // 4
    v = _votes(src, dst, i0, 24, 6)
    if not v or v.most_common(1)[0][1] < 10:
        v = _votes(src, dst, i0, 64, 4)
    if not v:
        return None, 0, 0
    best = v.most_common(2)
    j = i0 + best[0][0]
    if i0 in src['starts'] and j not in dst['starts']:
        for e in (-1, 1, -2, 2, -3, 3, -4, 4):
            if j + e in dst['starts']:
                j += e
                break
    return BASE + 4 * j + (a - BASE) % 4, best[0][1], (best[1][1] if len(best) > 1 else 0)


def window(src, dst, a, b, r=10):
    i, j = (a - BASE) // 4, (b - BASE) // 4
    pairs = [(i + k, j + k) for k in range(-r, r + 1) if 0 <= i + k < src['n'] and 0 <= j + k < dst['n']]
    return sum(src['norm'][x] == dst['norm'][y] for x, y in pairs) / max(len(pairs), 1)


def byte_map(src, dst, a):
    off = a - BASE
    for n in (48, 32, 16):
        pat = src['raw'][off:off + n]
        if len(pat) < n or pat.count(0) >= n - 2:
            continue
        hits, i = [], dst['raw'].find(pat)
        while i != -1 and len(hits) < 3:
            if i % 4 == off % 4:
                hits.append(i)
            i = dst['raw'].find(pat, i + 1)
        if len(hits) == 1:
            return BASE + hits[0], n
        if hits:
            return None, n
    return None, 0


def main():
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    fdat, targets = sys.argv[1], [int(x) for x in sys.argv[2].split(',')]
    src = load(fdat, 204)
    dsts = {t: load(fdat, t) for t in targets}
    for a in (int(x, 16) for x in sys.argv[3:]):
        out = ['%08X' % a]
        for t, d in dsts.items():
            m, k, j = code_map(src, d, a)
            b, n = byte_map(src, d, a)
            w = window(src, d, a, m) if m else 0
            if b and (m is None or b == m or w < 0.5):
                out.append('%d: %08X bytes %d' % (t, b, n))
            elif m:
                weak = not ((k >= 15 and k >= 2 * max(j, 1)) or w >= 0.8)
                out.append('%d: %08X code %d/%d win %d%%%s' % (t, m, k, j, w * 100, ' WEAK' if weak else ''))
            else:
                out.append('%d: not found' % t)
        print('   '.join(out))


if __name__ == '__main__':
    main()
