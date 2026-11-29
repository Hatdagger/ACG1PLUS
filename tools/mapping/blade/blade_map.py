#!/usr/bin/env python3
"""Print the blade numbers behind docs/research/mapping/blade.md from the owner's Project Phantasma disc.

Usage: FEELDIFF_WORK=<folder holding pp-disc/ (and ma-disc/)> python3 -I tools/mapping/blade/blade_map.py
Needs the pp-work pack extracted and its tools/setup.py run, plus `pip install capstone` (for tools/feeldiff).
Prints numbers only (blade records, wave rows, explosion rows, root-motion tracks of animations 56 and 47,
the sound ids the swing plays and their samples). Don't commit the output.
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'feeldiff'))
import mdis  # noqa: E402  (feeldiff helpers: RAM-address reads of the VS module / menu module)
import anim  # noqa: E402

BLADE_TABLE = 0x800B8B54      # menu module (FDAT 201), 52 bytes a blade
MODEL_SHOTS = 0x8008A394      # VS (FDAT 204), 36 bytes a row; waves use rows 7 (blades 0-2) and 6 (blade 3)
BLASTS = 0x8008AA50           # VS, 48 bytes a row; row = model-shot row +0x17
WAVE_HITS = {0: 0x80049450, 1: 0x80049458, 3: 0x80049460}   # 6-byte hit records (flags, attack, impact)
SOUND_IDS = (1, 11, 15)       # booster ignite, booster loop, swing


def u16(d, o):
    return struct.unpack_from('<H', d, o)[0]


def blades():
    mdis.setmod('pp', 'menu')
    print('# Blades (menu 0x%08X): id name drain(+0x2C) flags(+0x2E) attack(+0x30) impact(+0x32)' % BLADE_TABLE)
    for i in range(6):
        a = BLADE_TABLE + 52 * i
        d, b = mdis.blob('pp', a)
        r = d[a - b:a - b + 52]
        print(i, r[:16].split(b'\0')[0].decode('latin1'), u16(r, 0x2C), u16(r, 0x2E), u16(r, 0x30), u16(r, 0x32))
    mdis.setmod('pp', 'vs')


def waves():
    print('# Wave hit records (flags, attack, impact) by blade id; blade 2 = three of record 0 at yaw -128 / 0 / +128')
    for k, a in WAVE_HITS.items():
        print(' blade', k, [mdis.rd16('pp', a + 2 * i) for i in range(3)])
    print('# Model-shot rows 6 and 7 (speed, +2, +4, model, fire sound, light value, light rgb, blast row, flash word)')
    for r in (6, 7):
        a = MODEL_SHOTS + 36 * r
        d, b = mdis.blob('pp', a)
        x = d[a - b:a - b + 36]
        fw = struct.unpack_from('<I', x, 0x1C)[0]
        print(' row', r, u16(x, 0), u16(x, 2), u16(x, 4), u16(x, 6), x[8], struct.unpack_from('<I', x, 0xC)[0],
              x[0x10:0x13].hex(), x[0x17], 'flash kind %d light %d size %d sound-rec %d' %
              (fw & 7, (fw >> 10) & 7, (fw >> 17) & 1023, fw >> 27), 'debris %08x' % struct.unpack_from('<I', x, 0x20)[0])
    print('# Blast rows 0 and 17: sprite, life, +2, +4, +0x14, +0x16')
    for r in (0, 17):
        a = BLASTS + 48 * r
        d, b = mdis.blob('pp', a)
        x = d[a - b:a - b + 48]
        print(' row', r, x[0], x[1], u16(x, 2), u16(x, 4), u16(x, 0x14), u16(x, 0x16))


def tracks():
    print('# Root motion (PA entry 1): animation 56 = ground swing, 47 = air slash; keys (frame, x, y, z), z in 1/4 units')
    for n in (0, 1, 6, 8, 9, 48):
        A = anim.anims(anim.ent('pp', n, 1))
        for i in (56, 47):
            print(' set', n, 'anim', i, 'len', A[i]['len'], A[i]['keys'][:12])


def sounds():
    path = os.path.join(mdis.W, 'pp-disc/unpacked/GG/COM/FDAT/200.bin')
    d = open(path, 'rb').read()
    v = d.find(b'pBAV')
    ps = u16(d, v + 18)
    tone_at = v + 32 + 128 * 16
    # the 10-byte id records: (bank slot, program, tone, note 60, weight); found by their note column
    o = next(o for o in range(0, len(d) - 640, 2)
             if all(struct.unpack_from('<h', d, o + 10 * i + 6)[0] == 60 for i in range(64)))
    print('# Sound ids (PP FDAT 200, records at +%d): id -> program, tone, weight -> VAB sample' % o)
    for i in SOUND_IDS:
        slot, prog, tone, note, w = struct.unpack_from('<hhhhH', d, o + 10 * i)
        vag = struct.unpack_from('<h', d, tone_at + (prog * 16 + tone) * 32 + 22)[0]
        print(' id', i, 'program', prog, 'tone', tone, 'weight', w, 'sample v%d' % vag, '(programs %d)' % ps)


if __name__ == '__main__':
    blades()
    waves()
    tracks()
    sounds()
