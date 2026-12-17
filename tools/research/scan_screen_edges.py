"""List the screen-edge tests in Project Phantasma's fight engines (for game.toml [widescreen.cull]).

    python3 -I tools/research/scan_screen_edges.py FDAT/202.bin FDAT/203.bin ...

Reads engine files unpacked from YOUR disc (GG/COM/FDAT.T entries 202-206, which load at 0x800490D0)
and prints addresses only. Nothing from the disc is written anywhere. docs/widescreen.md says what
each kind is and how the lists in game.toml were made from this output.

Kinds printed:
  bgez+slti  a vertex / box-corner left-edge test (bgez) with its right-edge test (slti) in the delay
             slot; right edge 0x9E / 0x9F (VS, a 160-wide half) or 0x140 / 0x141 (one 320-wide view)
  cone       the object cone: slti -W then slti +W on the same register (W = 79 VS, 160 otherwise)
  boxw       addiu a2, zero, 0x9E / 0x140: full-width fade / band boxes (not widened yet)
"""
import struct
import sys

BASE = 0x800490D0
EDGES = (0x9E, 0x9F, 0x140, 0x141)
CONES = (0x4F, 0xA0)


def s16(x):
    return x - 0x10000 if x & 0x8000 else x


def scan(path):
    data = open(path, 'rb').read()
    n = len(data) // 4
    w = struct.unpack('<%dI' % n, data[:n * 4])
    print('== %s  0x%08X-0x%08X' % (path, BASE, BASE + n * 4))
    for i in range(n - 1):
        a, b = w[i], w[i + 1]
        op = a >> 26
        if op == 1 and ((a >> 16) & 31) == 1 and (b >> 26) == 0x0A:      # bgez rs + slti rt, rs, imm
            rs = (a >> 21) & 31
            if ((b >> 21) & 31) == rs and s16(b & 0xFFFF) in EDGES:
                print('bgez+slti 0x%08X 0x%08X  words %08X %08X  edge 0x%X'
                      % (BASE + i * 4, BASE + i * 4 + 4, a, b, s16(b & 0xFFFF)))
        if op == 0x0A and -s16(a & 0xFFFF) in CONES:                       # slti rt, rs, -W
            width = -s16(a & 0xFFFF)
            for j in range(1, 6):
                if i + j >= n:
                    break
                c = w[i + j]
                if (c >> 26) == 0x0A and s16(c & 0xFFFF) == width and ((c >> 21) & 31) == ((a >> 21) & 31):
                    print('cone      0x%08X 0x%08X  words %08X %08X  half-width %d'
                          % (BASE + i * 4, BASE + (i + j) * 4, a, c, width))
        if op == 0x09 and ((a >> 21) & 31) == 0 and ((a >> 16) & 31) == 6 and (a & 0xFFFF) in (0x9E, 0x140):
            print('boxw      0x%08X  word %08X' % (BASE + i * 4, a))


if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for p in sys.argv[1:]:
        scan(p)
