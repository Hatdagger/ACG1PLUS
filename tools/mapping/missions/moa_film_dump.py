#!/usr/bin/env python3
"""List the commands of a MoA mission's films (cutscenes), tick by tick.

Reads the map file of each mission (FDAT 5m + 4, block 4) from an unpacked MoA disc and prints, per film and
per track, every command with the tick it runs on. The command words and their argument counts are the ones
read from the film interpreter (0x80091D88, FDAT 207) on 2026-12-17: docs/research/missions/moa/mission-spec.md
section 3.8 has the table. Prints to the screen only: the output is read from the game's files, so do not save
it into this repository.

    python3 -I tools/mapping/missions/moa_film_dump.py --disc <unpacked MoA disc> [--missions 5,16] [--brief]

--brief prints only what an engine that skips a film must still do: placements taken or removed, radio lines,
section commands, music, mission end, and where objects are put.
"""
import argparse, os, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import moa_mission_data as M

# word: (name, number of u16 arguments)
CMDS = {0x0: ('key_pos', 3), 0x2: ('key_rot', 3), 0x8: ('anim', 3), 0x9: ('anim', 3), 0xB: ('B', 0),
        0xC: ('key_C', 3), 0xD: ('key_D', 3), 0xE: ('sound', 7), 0x18: ('18', 1),
        0x1000: ('subject', 1), 0x1001: ('put', 3), 0x1002: ('rot', 3), 0x1003: ('take', 1), 0x1004: ('radio', 1),
        0x1005: ('mark_all', 0), 0x1006: ('shots_away', 0), 0x1007: ('music', 1), 0x1008: ('door_lock_line', 3),
        0x1009: ('section_cmd', 3), 0x100A: ('end', 1), 0x100B: ('point_word', 2), 0x100C: ('remove', 1),
        0x100D: ('follow', 5), 0x100E: ('game_camera', 1)}
FLAGS = {0x10: 'effects_run', 0x11: 'points_run', 0x12: 'sections_run', 0x13: 'hold_fight', 0x14: 'on_floor',
         0x15: 'fade_out', 0x16: 'fade_in', 0x17: 'flag_17'}
BRIEF = {'take', 'radio', 'music', 'door_lock_line', 'section_cmd', 'end', 'remove', 'put', 'key_pos', 'rot', 'key_rot'}
KINDS = {0: 'general', 1: 'camera', 2: 'objects'}

def s16(x): return x - 65536 if x > 32767 else x

def operand(a):
    names = {0x8000: 'point %d', 0x8001: 'placement %d', 0x8002: 'face point %d', 0x8003: 'face placement %d',
             0x8007: 'face placement %d (turn only)'}
    if a[0] in names: return names[a[0]] % a[1]
    if a[0] == 0x8004: return 'game camera spot'
    if a[0] == 0x8005: return 'game camera target'
    return '(%d, %d, %d)' % tuple(s16(x) for x in a)

def track(d, p):
    """Yield (tick, name, args). Stops at FFFF, and at the two endings that have no end word (see the table)."""
    tick = 0
    for _ in range(4000):
        w = struct.unpack_from('<H', d, p)[0]; p += 2
        if w == 0xFFFF: return
        if w == 0xFFF0:
            tick += struct.unpack_from('<H', d, p)[0]; p += 2; continue
        if w == 0xA:                                   # written as 'A n FF FFFF' at a track's end
            yield tick, 'anim_A', struct.unpack_from('<2H', d, p); return
        if w == 0xF:
            n = struct.unpack_from('<H', d, p)[0]; p += 2 + 4 * n; yield tick, 'F', (n,); continue
        if w in FLAGS: yield tick, FLAGS[w], (); continue
        if w in CMDS:
            name, n = CMDS[w]; a = struct.unpack_from('<%dH' % n, d, p); p += 2 * n
            yield tick, name, a
            if w == 0x18 and a[0] == 0xFFFF: return    # '18 FFFF' at a track's end (m0)
            continue
        yield tick, 'word_%X' % w, ()

def show(name, a):
    if name in ('put', 'key_pos', 'rot', 'key_rot'): return '%s %s' % (name, operand(a))
    if name in ('section_cmd', 'door_lock_line'):
        return '%s sections %d..%d value %d' % (name, a[1], a[1] + a[0] - 1, a[2])
    if name == 'follow': return 'follow %s %d offset (%d, %d, %d)' % (('placement', 'point')[a[0] & 1], a[1], s16(a[2]), s16(a[3]), s16(a[4]))
    return ('%s %s' % (name, ' '.join(str(x) for x in a))).strip()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--disc', required=True)
    ap.add_argument('--missions', default=','.join(str(i) for i in range(20)))
    ap.add_argument('--brief', action='store_true')
    a = ap.parse_args()
    for m in [int(x) for x in a.missions.split(',')]:
        d = open(os.path.join(a.disc, 'unpacked/GG/COM/FDAT/%03d.bin' % (5 * m + 4)), 'rb').read()
        o, n = M.blocks(d)[1:][4]
        if n < 2: continue
        for k in range(struct.unpack_from('<H', d, o)[0] // 2):
            off = struct.unpack_from('<H', d, o + 2 * k)[0]
            mode, tracks, length = struct.unpack_from('<HBxH', d, o + off)
            print('m%d film %d: mode %d, %d tracks, %d ticks' % (m, k, mode, tracks, length))
            for t in struct.unpack_from('<%dH' % tracks, d, o + off + 6):
                kind = struct.unpack_from('<H', d, o + t)[0]
                rows = [(tk, nm, ar) for tk, nm, ar in track(d, o + t + 2) if not a.brief or nm in BRIEF]
                if a.brief and (kind != 2):            # camera / general tracks: their puts and keys are the camera's
                    rows = [r for r in rows if r[1] not in ('put', 'key_pos', 'rot', 'key_rot')]
                if not rows: continue
                print('  track (%s)' % KINDS.get(kind, kind))
                for tk, nm, ar in rows: print('    tick %-4d %s' % (tk, show(nm, ar)))

if __name__ == '__main__':
    main()
