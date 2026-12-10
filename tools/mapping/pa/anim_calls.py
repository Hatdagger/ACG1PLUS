#!/usr/bin/env python3
"""Which code starts which AC animation, in one fight engine (round 3 topic 8, pa-archives.md §8a-8b).

Usage: python3 -I anim_calls.py <path to GG/COM/FDAT.T> [engine=204]

Reads the FDAT.T archive (u16 count, then u16 sector starts) and takes the engine entry (loads at 0x800490D0).
Finds the two low animation setters by the VS engine's copy of their first bytes (VS: 0x8004D038 cut,
0x8004D13C cross-fade), then follows every call back through the wrappers that pass the number on (a1, or a
saved register filled from an argument) until a constant turns up. Prints, per animation number, the chains
"outer call < wrapper < setter". Numbers that come from memory (hit tables, the kneel's player block +0x1A)
are printed as such. Addresses and numbers only; nothing from the disc is written.
"""
import collections
import struct
import sys

BASE = 0x800490D0
VS_SETTERS = (0x8004D038, 0x8004D13C)
REG = ['zero', 'at', 'v0', 'v1', 'a0', 'a1', 'a2', 'a3', 't0', 't1', 't2', 't3', 't4', 't5', 't6', 't7',
       's0', 's1', 's2', 's3', 's4', 's5', 's6', 's7', 't8', 't9', 'k0', 'k1', 'gp', 'sp', 'fp', 'ra']


def entry(raw, n):
    cnt = struct.unpack_from('<H', raw, 0)[0]
    st = struct.unpack_from('<%dH' % (cnt + 1), raw, 2)
    return raw[st[n] * 2048:st[n + 1] * 2048]


class Engine:
    def __init__(self, data):
        self.w = [int.from_bytes(data[i:i + 4], 'little') for i in range(0, len(data) - 3, 4)]

    def calls(self, target):
        j = 0x0C000000 | ((target & 0x0FFFFFFF) >> 2)
        return [i for i, x in enumerate(self.w) if x == j]

    def fstart(self, i):
        for j in range(i, max(i - 2000, 0), -1):
            if self.w[j] >> 16 == 0x27BD and self.w[j] & 0x8000:   # addiu sp, sp, -N
                return j
        return None

    def src(self, i, reg, depth=0):
        """What register reg holds at the call at word i (delay slot included)."""
        w = self.w
        for j in range(i + 1, max(i - 40, 0), -1):
            y = w[j]
            op, rs, rt, rd = y >> 26, (y >> 21) & 31, (y >> 16) & 31, (y >> 11) & 31
            if op == 0 and (y & 63) in (0x21, 0x25) and rd == reg:          # addu / or rd, rs, rt
                if rs == 0 and rt == 0:
                    return ('const', 0)
                r = rt if rs == 0 else rs if rt == 0 else None
                if r is None:
                    return ('expr',)
                if 4 <= r <= 7:
                    return ('arg', r)
                return self.src(j - 1, r, depth + 1) if depth < 3 else ('expr',)
            if op in (9, 0xD) and rt == reg:
                return ('const', y & 0xFFFF) if rs == 0 else ('expr',)
            if op in (0x20, 0x21, 0x23, 0x24, 0x25) and rt == reg:
                return ('mem', '%s+0x%X' % (REG[rs], y & 0xFFFF))
            if (op == 0 and rd == reg) or (op in (8, 0xA, 0xB, 0xC, 0xF) and rt == reg):
                return ('expr',)
        return ('?',)

    def entry_arg(self, f, reg):
        for j in range(f, f + 40):
            y = self.w[j]
            if y >> 26 == 0 and (y & 63) == 0x21 and (y >> 11) & 31 == reg and (y >> 16) & 31 == 0 \
                    and 4 <= (y >> 21) & 31 <= 7:
                return (y >> 21) & 31
        return reg if 4 <= reg <= 7 else None


def census(eng, setters):
    res = collections.defaultdict(set)

    def trace(target, reg, path, depth):
        for i in eng.calls(target):
            site = '%08X' % (BASE + 4 * i)
            v = eng.src(i, reg)
            if v[0] == 'const':
                res[v[1]].add(path + (site,))
                continue
            f = eng.fstart(i)
            r = v[1] if v[0] == 'arg' else None
            if r is None and v[0] != 'mem':
                for j in range(i + 1, max(i - 40, 0), -1):   # a saved register: find the argument it came from
                    y = eng.w[j]
                    if y >> 26 == 0 and (y & 63) == 0x21 and (y >> 11) & 31 == reg:
                        r = eng.entry_arg(f, (y >> 21) & 31 or (y >> 16) & 31)
                        break
            if r and f is not None and depth < 3:
                trace(BASE + 4 * f, r, path + (site,), depth + 1)
            else:
                res['%s %s' % v if len(v) > 1 else v[0]].add(path + (site,))

    for t in setters:
        trace(t, 5, (), 0)
    return res


def main():
    raw = open(sys.argv[1], 'rb').read()
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 204
    vs = entry(raw, 204)
    data = entry(raw, n)
    setters = []
    for a in VS_SETTERS:
        k = data.find(vs[a - BASE:a - BASE + 0x20])
        if k < 0:
            raise SystemExit('setter %08X not found in engine %d' % (a, n))
        setters.append(BASE + k)
    print('engine %d, setters %s' % (n, ' '.join('%08X' % a for a in setters)))
    res = census(Engine(data), setters)
    for k in sorted(res, key=lambda z: (isinstance(z, str), z)):
        chains = sorted(res[k])
        print('anim %-14s' % k, ' '.join('<'.join(reversed(p)) for p in chains))


if __name__ == '__main__':
    main()
