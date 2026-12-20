"""List every place in Project Phantasma's missions engine that assumes one player.

  python3 -I tools/mapping/coop/one_player_spots.py FDAT_DIR [--md]

FDAT_DIR holds NNN.bin from your own disc (pp-work pack: `tarc.py unpack GG/COM/FDAT.T DIR`).
Reads the missions engine (FDAT 202), the VS engine (FDAT 204) and the mission code files (FDAT 0, 5 ... 80,
loaded at 0x80097A38). A "spot" is an instruction whose address is built from a constant (lui + offset) and
lands in player block 1 (0x800424E8, 0x3A8 bytes) or in object pool slot 0 (0x801E2DE0, 368 bytes, the
player's AC object). The VS engine reaches its players through the current-player pointer 0x8003BD00 instead.
Each routine is matched to its VS twin with engine_copies.code_map (same rule as engine-copies.md).
Prints counts, and with --md the routine table for docs/research/mapping/coop-one-player.md.
Static scan only: register values are followed inside one routine, reset at calls for temporaries.
"""
import bisect
import collections
import os
import sys

import capstone as cs
from capstone import mips

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
sys.path.insert(0, os.path.join(HERE, '..', '..'))
import engine_copies as ec  # noqa: E402

ENGINE_BASE = 0x800490D0
MISSION_BASE = 0x80097A38
B1, BSZ = 0x800424E8, 0x3A8
B2 = B1 + BSZ
P0, PSZ = 0x801E2DE0, 368
CUR_PLAYER = 0x8003BD00
NO_DEST = {'sw', 'sh', 'sb', 'swl', 'swr', 'swc2', 'beq', 'bne', 'jr', 'jalr', 'mtc0', 'mtc2', 'ctc2',
           'blez', 'bgtz', 'bltz', 'bgez'}
SAVED = {'s0', 's1', 's2', 's3', 's4', 's5', 's6', 's7', 'fp', 'gp', 'sp'}

md = cs.Cs(cs.CS_ARCH_MIPS, cs.CS_MODE_MIPS32 + cs.CS_MODE_LITTLE_ENDIAN)
md.detail = True


def const_refs(raw, base):
    """(pc, address) for every load/store/addiu whose address is a known constant."""
    words = [int.from_bytes(raw[i:i + 4], 'little') for i in range(0, len(raw) - 3, 4)]
    starts = {0} | {i + 2 for i, w in enumerate(words) if w == 0x03E00008}
    out, val = [], {}
    for i in range(len(words)):
        if i in starts:
            val = {}
        ins = list(md.disasm(raw[4 * i:4 * i + 4], base + 4 * i))
        if not ins:
            val = {}
            continue
        x = ins[0]
        ops, m = x.operands, x.mnemonic

        def reg(o):
            return x.reg_name(o.reg)
        if m == 'lui':
            val[reg(ops[0])] = (ops[1].imm << 16) & 0xFFFFFFFF
            continue
        if m in ('addiu', 'addi', 'ori') and len(ops) == 3 and ops[1].type == mips.MIPS_OP_REG \
                and reg(ops[1]) in val:
            imm = ops[2].imm & 0xFFFF if m == 'ori' else ops[2].imm
            a = (val[reg(ops[1])] + imm) & 0xFFFFFFFF
            out.append((x.address, a))
            val[reg(ops[0])] = a
            continue
        for o in ops:
            if o.type == mips.MIPS_OP_MEM and x.reg_name(o.mem.base) in val:
                out.append((x.address, (val[x.reg_name(o.mem.base)] + o.mem.disp) & 0xFFFFFFFF))
        if ops and ops[0].type == mips.MIPS_OP_REG and m not in NO_DEST:
            val.pop(reg(ops[0]), None)
        if m in ('jal', 'jalr'):
            val = {r: v for r, v in val.items() if r in SAVED}
    return out, sorted(base + 4 * s for s in starts)


def kind(a):
    if B1 <= a < B2:
        return 'block1'
    if B2 <= a < B2 + BSZ:
        return 'block2'
    if P0 <= a < P0 + PSZ:
        return 'slot0'
    if a == CUR_PLAYER:
        return 'cur'
    return None


def fdat_file(fdat, n):
    for name in ('%d.bin' % n, '%03d.bin' % n):
        if os.path.exists(os.path.join(fdat, name)):
            return os.path.join(fdat, name)
    sys.exit('missing FDAT entry %d in %s' % (n, fdat))


def counts(path, base):
    refs, _ = const_refs(open(path, 'rb').read(), base)
    return collections.Counter(k for k in (kind(a) for _, a in refs) if k)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    fdat = sys.argv[1]
    for n in (202, 203, 204, 205):
        c = counts(fdat_file(fdat, n), ENGINE_BASE)
        print('FDAT %d: block1 %d  block2 %d  slot0 %d  via 0x8003BD00 %d'
              % (n, c['block1'], c['block2'], c['slot0'], c['cur']))
    tot = collections.Counter()
    for n in range(0, 81, 5):
        c = counts(fdat_file(fdat, n), MISSION_BASE)
        tot.update(c)
        print('mission file FDAT %d: block1 %d  slot0 %d' % (n, c['block1'], c['slot0']))
    print('all mission files: block1 %d  slot0 %d' % (tot['block1'], tot['slot0']))

    raw = open(fdat_file(fdat, 202), 'rb').read()
    refs, starts = const_refs(raw, ENGINE_BASE)
    fn = collections.defaultdict(lambda: [0, 0, set(), set()])
    for pc, a in refs:
        k = kind(a)
        f = starts[bisect.bisect_right(starts, pc) - 1]
        if k == 'block1':
            fn[f][0] += 1
            fn[f][2].add(a - B1)
        elif k == 'slot0':
            fn[f][1] += 1
            fn[f][3].add(a - P0)
    src, dst = ec.load(fdat, 202), ec.load(fdat, 204)
    rows = []
    for f, v in sorted(fn.items()):
        m, k, j = ec.code_map(src, dst, f + 8)
        w = ec.window(src, dst, f + 8, m) if m else 0
        twin = m - 8 if m and ((k >= 15 and k >= 2 * max(j, 1)) or w >= 0.8) else None
        rows.append((f, v[0], v[1], twin, sorted(v[2]), sorted(v[3])))
    tw = [r for r in rows if r[3]]
    print('missions engine: %d routines; %d with a VS twin (%d spots), %d missions-only (%d spots)'
          % (len(rows), len(tw), sum(r[1] + r[2] for r in tw), len(rows) - len(tw),
             sum(r[1] + r[2] for r in rows if not r[3])))
    if '--md' in sys.argv:
        print('| Routine (202) | File offset | Block 1 | Slot 0 | VS twin (204) | Block offsets | Object offsets |')
        print('|---|---|---|---|---|---|---|')
        for f, b, o, t, bo, oo in rows:
            def short(xs):
                s = ' '.join('%X' % x for x in xs)
                return s if len(s) < 60 else s[:57] + '…'
            print('| `%08X` | 0x%X | %d | %d | %s | %s | %s |' % (
                f, f - ENGINE_BASE, b, o, '`%08X`' % t if t else '—', short(bo), short(oo)))


if __name__ == '__main__':
    main()
