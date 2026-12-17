"""Data side of a Master of Arena mission on Phantasma: the map fixes, the common file and the per-mission value
(docs/research/mapping/missions-import-pp.md §2-§5, §11; stages.md §5a).

Map (MoA FDAT 5n+4): 20 blocks of [u32 size][bytes] = Phantasma's 19 with one model list in front (model slots
0x48 ...). Records keep their layout and the arrays are the same size as Phantasma's.
  - block 0 (the front model list): empty in 18 maps -> dropped. Missions 3 and 4 have models there: refused for
    now (they go into our own common file at entries 32+, not built yet).
  - collision polygons (block 6 after the drop, the area finder's blocks): surface flag 2 stops MoA's AC and not
    Phantasma's (masks 5 / 7), so flag 2 -> 0 (stages.md §5a)
  - event points with a hidden part (event 1 kind 7, part at +0x12): owned-parts index MoA -> Phantasma (only the
    ones that keep their number are known; WX-ED2, mission 8, is refused until it has a Phantasma slot)
Common file (FDAT 200 for a MoA mission) = Phantasma's FDAT 200 with
  - blocks 4-6 (message sets, one per COM voice) = MoA's lines at MoA's own numbers, the two name-bracket glyphs
    converted (F0 81 -> 9A, F0 82 -> 9B, §11a). The engine's own fixed lines are asked for by Phantasma's numbers:
    game/acg_mission_files.c turns them into MoA's (155 -> 157 and so on) while a MoA mission runs.
  - block 3 sound-id records 56-255 = MoA's (ids 0-55 stay Phantasma's, as for AC1; 6 records differ)
"""
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'ac1import'))
import mission_data as MD     # noqa: E402  blocks(), join(), message_table() are shared with the AC1 import

MOA_BLOCKS = 20
COLLISION = 6                  # block number after the front list is dropped
POLY_AT, POLY_SIZE, POLY_FLAGS = 0x64, 20, 0x0E
HIDDEN_PART = {12: 12, 118: 118}   # HD-HELM, P/CV keep their numbers (missions-import-pp.md §2); WX-ED2 (212): open
NO_HOME_PART = {212: 'WX-ED2'}         # MoA back weapon: Phantasma's back-weapon table is full (docs/moa-parts.md)
ITEM_KIND, ITEM_KIND_AT, ITEM_PART_AT = 7, 0x10, 0x12   # event 1 of the point: kind 7 = give part (spec §3.7)
MESSAGE_SETS = (4, 5, 6)
SOUND_BLOCK, SOUND_TABLE_AT, SOUND_RECORD, SOUND_SHARED = 3, 448, 10, 56
MOA_VALUES_AT, MOA_ENGINE_BASE = 0x80098C9C, 0x80050DD8     # MoA's per-mission u16 table (41 entries)


def fix_map(data):
    """returns (new map bytes, notes); raises ValueError on anything it doesn't know"""
    bl, tail = MD.blocks(data, MOA_BLOCKS)
    notes = []
    front = bl[0]
    w = struct.unpack_from('<%dI' % (len(front) // 4), front) if len(front) % 4 == 0 else (0,)
    if len(front) != 80 or w[0] != 19 or any(x != 4 for x in w[1:]):   # 19 entries, every one 4 bytes = empty
        raise ValueError('the front model list is not empty (missions 3 and 4): their models need our common file')
    bl = bl[1:]
    notes.append('front model list dropped')
    c6 = bytearray(bl[COLLISION])
    seen, cleared = set(), 0
    for i in range(1024):
        b = struct.unpack_from('<I', c6, i * 8 + 4)[0]
        if not b or b >= len(c6) or b in seen:
            continue
        seen.add(b)
        n = struct.unpack_from('<H', c6, b)[0]
        if b + POLY_AT + n * POLY_SIZE > len(c6):
            raise ValueError('collision block at +0x%X runs past its chunk' % b)
        for k in range(n):
            o = b + POLY_AT + k * POLY_SIZE + POLY_FLAGS
            f = struct.unpack_from('<H', c6, o)[0]
            if f & 2:
                struct.pack_into('<H', c6, o, f & ~2); cleared += 1
    bl[COLLISION] = bytes(c6)
    if cleared:
        notes.append('%d collision polygons: surface flag 2 cleared' % cleared)
    pts = bytearray(bl[9])
    for i in range(len(pts) // 32):
        if struct.unpack_from('<h', pts, 32 * i + 6)[0] == -1:
            continue
        if pts[32 * i + ITEM_KIND_AT] == ITEM_KIND:
            ix = struct.unpack_from('<H', pts, 32 * i + ITEM_PART_AT)[0]
            if ix in NO_HOME_PART:
                # stand-in: the pickup is taken off the map (a point with -1 at +6 is an unused point)
                struct.pack_into('<h', pts, 32 * i + 6, -1)
                notes.append('event point %d: hidden part %d (%s) has no Phantasma number yet, pickup left out'
                             % (i, ix, NO_HOME_PART[ix]))
                continue
            if ix not in HIDDEN_PART:
                raise ValueError('event point %d gives part %d: its Phantasma number is not decided' % (i, ix))
            struct.pack_into('<H', pts, 32 * i + ITEM_PART_AT, HIDDEN_PART[ix])
            notes.append('event point %d: hidden part %d kept' % (i, ix))
    bl[9] = bytes(pts)
    out = MD.join(bl, tail)
    return out + b'\0' * (-len(out) % 2048), notes      # the disc read fills whole 2048-byte sectors


def convert_line(t):
    return t.replace(b'\xF0\x81', b'\x9A').replace(b'\xF0\x82', b'\x9B')


def message_table(moa, pp, count=250):
    """MoA message block -> a block with PP's header and `count` entries, MoA line n at n, glyphs converted"""
    if moa[:0x14] != pp[:0x14]:
        raise ValueError('message header differs')
    first = struct.unpack_from('<H', moa, 0x14)[0]
    n = (first - 0x14) // 2
    o = [struct.unpack_from('<H', moa, 0x14 + 2 * i)[0] for i in range(n)] + [len(moa)]
    lines = [convert_line(moa[o[i]:o[i + 1]]) for i in range(n)]
    if len(lines) > count:
        raise ValueError('%d MoA lines' % len(lines))
    lines += [b'\0'] * (count - len(lines))
    pos = 0x14 + 2 * count
    offs, body = [], b''
    for t in lines:
        offs.append(pos); body += t; pos += len(t)
    if pos > 0xFFFF:
        raise ValueError('message block too big (%d bytes)' % pos)
    out = pp[:0x14] + struct.pack('<%dH' % count, *offs) + body
    return out + b'\0' * (-len(out) % 4)


def common_file(moa_205, pp_200):
    mbl, _ = MD.blocks(moa_205, 8)
    pbl, _ = MD.blocks(pp_200, 8)
    out = list(pbl)
    for k in MESSAGE_SETS:
        out[k] = message_table(mbl[k], pbl[k])
        if len(out[k]) > len(pbl[k]):
            raise ValueError('message set %d: %d bytes, PP has room for %d' % (k - 4, len(out[k]), len(pbl[k])))
    s = bytearray(pbl[SOUND_BLOCK])
    a = mbl[SOUND_BLOCK]
    if len(a) != len(s):
        raise ValueError('sound block sizes differ')
    lo = SOUND_TABLE_AT + SOUND_RECORD * SOUND_SHARED
    s[lo:SOUND_TABLE_AT + SOUND_RECORD * 256] = a[lo:SOUND_TABLE_AT + SOUND_RECORD * 256]
    out[SOUND_BLOCK] = bytes(s)
    data = MD.join(out)
    return data + b'\0' * (-len(data) % 2048)


def mission_values(moa_eng, count=20):
    """MoA's per-mission u16 (sprite 40's texture page, §11b) for missions 0-19"""
    o = MOA_VALUES_AT - MOA_ENGINE_BASE
    return moa_eng[o:o + 2 * count]
