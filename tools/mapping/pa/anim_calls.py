#!/usr/bin/env python3
"""Census of the AC "start animation" calls in one fight engine (round 3 topic 8).

Usage: python3 -I anim_calls.py <path to GG/COM/FDAT.T> [engine=204] [routine=0x80072C4C]

Reads the FDAT.T archive (u16 count, then u16 sector starts), takes the engine entry
(loads at 0x800490D0), finds every `jal routine` and the constant in a1 (animation
number) and a2 set just before it. Prints addresses and numbers only; nothing from the
disc is written. Default routine: the VS engine's start-animation routine (pa-archives.md §8a).
"""
import collections
import struct
import sys

BASE = 0x800490D0


def main():
    raw = open(sys.argv[1], 'rb').read()
    eng = int(sys.argv[2]) if len(sys.argv) > 2 else 204
    tgt = int(sys.argv[3], 16) if len(sys.argv) > 3 else 0x80072C4C
    cnt = struct.unpack_from('<H', raw, 0)[0]
    st = struct.unpack_from('<%dH' % (cnt + 1), raw, 2)
    d = raw[st[eng] * 2048:st[eng + 1] * 2048]
    w = [int.from_bytes(d[i:i + 4], 'little') for i in range(0, len(d) - 3, 4)]
    jal = 0x0C000000 | ((tgt & 0x0FFFFFFF) >> 2)
    by = collections.defaultdict(list)
    for i, x in enumerate(w):
        if x != jal:
            continue
        v = {}
        for j in range(i + 1, max(i - 14, 0), -1):   # the delay slot, then back up to 14 words
            y = w[j]
            op, rt, rs = y >> 26, (y >> 16) & 31, (y >> 21) & 31
            if op == 9 and rs == 0 and rt in (5, 6) and rt not in v:        # addiu aN, zero, imm
                v[rt] = y & 0xFFFF
            rd = (y >> 11) & 31
            if op == 0 and (y & 63) == 0x21 and rs == 0 and rt == 0 and rd in (5, 6) and rd not in v:
                v[rd] = 0                                                     # addu aN, zero, zero
        by[v.get(5, '?')].append((BASE + 4 * i, v.get(6, '?')))
    print('engine %d, routine %08X: %d calls' % (eng, tgt, sum(len(x) for x in by.values())))
    for k in sorted(by, key=lambda z: (isinstance(z, str), z)):
        print('anim %-3s' % k, ' '.join('%08X(a2=%s)' % a for a in by[k]))


if __name__ == '__main__':
    main()
