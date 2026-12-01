#!/usr/bin/env python3
"""Print the radar numbers behind docs/research/mapping/radar.md from the owner's Project Phantasma disc.

Usage: FEELDIFF_WORK=<folder holding pp-disc/> python3 -I tools/mapping/radar/radar_map.py [--pictures OUT_DIR]
Needs the pp-work pack extracted and its tools/setup.py run, plus `pip install capstone` (for tools/feeldiff).
Prints numbers only: the radar's sprite and colour records in the VS module (FDAT 204) and the three area boxes
(class-249 stage objects) of every fight stage 20-39. With --pictures, also writes the radar screens, the no-radar
screen and the blips as PNGs (decoded from RTIM 60; needs Pillow). Don't commit the output: it is game-derived.
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'feeldiff'))
import mdis  # noqa: E402

SPRITES = {   # 12-byte records: tpage/clut words, u, v, w, h, r, g, b
    0x800874D0: 'enemy blip, level or above',
    0x800874DC: 'enemy blip, below',
    0x800874E8: 'blip of 0x8004EBF4 (no caller)',
    0x800874F8: 'missile blip',
    0x80087504: 'radar screen, display type 0',
    0x80087510: 'radar screen, display type 1',
    0x8008751C: 'radar screen, display type 2',
    0x80087528: 'radar screen, display type 3',
    0x80087534: 'no radar screen',
}
COLOURS = {   # r, g, b, 0
    0x800874F4: 'missile blip colour',
    0x800875A8: 'radar screen tint',
    0x800875AC: 'boundary line, box bit 1',
    0x800875B0: 'boundary line, box bit 2',
    0x800875B4: 'enemy colour, fully above (4,096 higher)',
    0x800875B8: 'enemy colour, level',
    0x800875BC: 'enemy colour, fully below (4,096 lower)',
    0x800875C0: 'scale square',
}


def rd(a, n):
    d, b = mdis.blob('pp', a)
    return d[a - b:a - b + n]


def tables():
    print('# Radar records (VS, FDAT 204 +offset = address - 0x800490D0)')
    for a, name in SPRITES.items():
        r = rd(a, 12)
        print(' %08X +0x%05X sprite u %d v %d size %dx%d rgb %s  %s'
              % (a, a - 0x800490D0, r[4], r[5], r[6], r[7], tuple(r[8:11]), name))
    for a, name in COLOURS.items():
        print(' %08X +0x%05X rgb %s  %s' % (a, a - 0x800490D0, tuple(rd(a, 3)), name))
    x, y = struct.unpack('<hh', rd(0x800875A4, 4))
    print(' 800875A4 radar screen position (%d, %d) (the routine rewrites x = 20 every frame)' % (x, y))


def s16(v):
    return (v + 0x8000) % 0x10000 - 0x8000   # the box handler stores halfwords, so sums wrap


def boxes():
    print('# Area boxes (class 249) per stage: bit, min (x, y, z), max (x, y, z); y down, so min y = top')
    F = os.path.join(mdis.W, 'pp-disc/unpacked/GG/COM/FDAT/%d.bin')
    for st in range(20, 40):
        p = F % (5 * st + 4)
        if not os.path.exists(p): continue
        d = open(p, 'rb').read()
        o, ch = 0, []
        for _ in range(13):
            n = struct.unpack_from('<I', d, o)[0]
            ch.append(d[o + 4:o + 4 + n]); o += 4 + n
        t = ch[8]
        cnt = struct.unpack_from('<I', t, 0)[0]
        cls = [struct.unpack_from('<h', t, 4 + 24 * i + 6)[0] for i in range(cnt)]
        out = []
        for i in range(512):
            r = ch[9][32 * i:32 * i + 32]
            x, y, z, ty = struct.unpack_from('<4h', r, 0)
            if not 0 <= ty < cnt or cls[ty] != 249: continue
            b = struct.unpack_from('<6b', r, 0x10)
            mn = tuple(s16(c + 256 * e) for c, e in zip((x, y, z), b[:3]))
            mx = tuple(s16(c + 256 * e) for c, e in zip((x, y, z), b[3:]))
            out.append((r[0x16], mn, mx))
        print(' stage', st, ' | '.join('bit %d %s %s' % o for o in sorted(out)) if out else 'no area boxes')


def pictures(out):
    """Decode RTIM 60 into a VRAM copy and cut out the radar sprites (page (896, 256), 4-bit, palettes at (256, 500+))."""
    from PIL import Image
    vram = [[0] * 1024 for _ in range(512)]
    d = open(os.path.join(mdis.W, 'pp-disc/unpacked/GG/COM/RTIM/060.bin'), 'rb').read()
    o = 0
    while o + 8 <= len(d) and struct.unpack_from('<I', d, o)[0] == 0x10:
        fl = struct.unpack_from('<I', d, o + 4)[0]
        p = o + 8
        for _ in range(2 if fl & 8 else 1):
            n, x, y, w, h = struct.unpack_from('<I4H', d, p)
            for j in range(h):
                for i in range(w):
                    vram[y + j][x + i] = struct.unpack_from('<H', d, p + 12 + 2 * (j * w + i))[0]
            p += n
        o = p

    def cut(u, v, w, h, pal, tint):
        im = Image.new('RGBA', (w, h))
        for j in range(h):
            for i in range(w):
                tx = u + i
                idx = (vram[256 + v + j][896 + tx // 4] >> (4 * (tx % 4))) & 15
                c = vram[pal][256 + idx]
                rgb = [((c >> s_) & 31) * 255 // 31 * t // 128 for s_, t in zip((0, 5, 10), tint)]
                im.putpixel((i, j), tuple(min(255, x) for x in rgb) + ((0 if c == 0 else 255),))
        return im.resize((w * 8, h * 8), Image.NEAREST)

    os.makedirs(out, exist_ok=True)
    tint = (20 * 128 // 90, 128, 20 * 128 // 90)   # (20, 90, 20) scaled so the green is visible
    for name, a, pal in (('radar-type0', 0x80087504, 500), ('radar-type1', 0x80087510, 500),
                         ('radar-type2', 0x8008751C, 500), ('radar-type3', 0x80087528, 500),
                         ('no-radar', 0x80087534, 501)):
        r = rd(a, 12)
        cut(r[4], r[5], r[6], r[7], pal, tint).save(os.path.join(out, name + '.png'))
    for name, a, col in (('blip-level-red', 0x800874D0, (255, 0, 0)), ('blip-above-cyan', 0x800874D0, (0, 255, 255)),
                         ('blip-below-yellow', 0x800874DC, (255, 255, 0)), ('blip-missile', 0x800874F8, (255, 0, 255))):
        r = rd(a, 12)
        cut(r[4], r[5], r[6], r[7], 500, tuple(c * 128 // 255 for c in col)).save(os.path.join(out, name + '.png'))
    print('# pictures written to', out)


if __name__ == '__main__':
    tables()
    boxes()
    if '--pictures' in sys.argv:
        pictures(sys.argv[sys.argv.index('--pictures') + 1])
