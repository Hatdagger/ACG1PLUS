#!/usr/bin/env python3
"""Pull the data half of every Master of Arena (MoA-US) mission out of the player's own disc, as JSON.

A MoA mission is (a) compiled code that decides what happens (read by hand into the specs in
docs/research/missions/moa/) and (b) data in the map file and the mission screen table. This tool writes (b)
for each mission, so a mission spec can refer to placements, event points and map sections by number and
an engine (ACR, or our recomp) can fill in positions, AP, models and texts on the player's PC.

  python3 -I tools/mapping/missions/moa_mission_data.py --disc WORK/ma-disc --out OUT [--missions 0,15]

WORK/ma-disc = the unpacked MoA work pack (ma-disc/tools/setup.py run). OUT must be outside the repo:
the JSON holds game data (positions, texts) and is never committed (docs/no-game-code.md).

Writes OUT/moa-mNN.json per mission and OUT/moa-messages.json (the 250 mission message lines).
Layouts: docs/research/mapping/missions.md (map blocks, placements, event points, sections),
docs/research/missions/moa/mission-spec.md (how the specs use them).
"""
import argparse, json, os, struct

MAP_HEADER_BLOCK = True          # MoA maps: one extra model-list block in front (model slot 72)
N_PLACE, N_POINT, N_SECT = 64, 128, 512   # what MoA's engine reads (PP: 256 / 512 / 512)

def blocks(d):
    out, o = [], 0
    while o + 4 <= len(d) and len(out) < 40:
        n = struct.unpack_from('<I', d, o)[0]
        if o + 4 + n > len(d) or (n == 0 and not d[o + 4:].strip(b'\0')):
            break
        out.append((o + 4, n)); o += 4 + n
    return out

# ---- mission screen table: MIS.T entry 0 (copied to T+80 in the menu) ----
def screen_table(mis0, slot):
    lo, hi = mis0[4 * slot], mis0[4 * slot + 1]
    name = mis0[96 + 32 * slot:128 + 32 * slot].split(b'\0')[0].rstrip(b'>').decode('ascii', 'replace')
    pages = struct.unpack_from('<16h', mis0, 1104 + 32 * slot)
    return {
        'slot': slot, 'name': name,
        'reward': struct.unpack_from('<I', mis0, 960 + 4 * slot)[0],
        'engine_number': mis0[1056 + slot],
        'menu_byte_1160': mis0[1080 + slot],          # T+1160 -> 0x8003EA29 (meaning open)
        'chapter_window': None if lo == 255 else [lo, hi],
        'picture_entries': [p + 1 for p in pages[:8] if p >= 0],   # MIS.T entries
        'text_entries': [p + 1 for p in pages[8:] if p >= 0],
    }

def mis_text(misdir, entry):
    p = os.path.join(misdir, '%03d.bin' % entry)
    if not os.path.exists(p): return None
    t = open(p, 'rb').read().split(b'\0')[0].decode('latin-1')
    return t.replace('\r\n', '\n').rstrip('\n')

# ---- messages (FDAT 205 block 4; blocks 5 and 6 differ only in the COM lines) ----
CH = {0x8B: '-', 0x8E: '.', 0x8F: ',', 0x90: '?', 0x91: '!', 0x98: ':', 0x9E: "'", 0x0A: '\n'}
def decode_msg(b):
    s, i = '', 0
    while i < len(b) and b[i]:
        c = b[i]
        if 0xAA <= c <= 0xC3: s += chr(65 + c - 0xAA)
        elif 0xC4 <= c <= 0xDD: s += chr(97 + c - 0xC4)
        elif 0x80 <= c <= 0x89: s += str(c - 0x80)
        elif c in CH: s += CH[c]
        elif c == 0xF0 and i + 1 < len(b): s += {0x81: '<', 0x82: '>'}.get(b[i + 1], '{f0%02x}' % b[i + 1]); i += 1
        elif 0x20 <= c < 0x7F: s += chr(c)
        else: s += '{%02x}' % c
        i += 1
    return s

def messages(fdat205):
    bl = blocks(fdat205)
    out = {}
    for which, bi in (('com0', 4), ('com1', 5), ('com2', 6)):
        o, n = bl[bi]
        t = struct.unpack_from('<I', fdat205, o)[0]
        offs = struct.unpack_from('<250H', fdat205, o + t)
        out[which] = [decode_msg(fdat205[o + x:o + n]) if x else '' for x in offs]
    return out

# ---- map file ----
def s8(x): return x - 256 if x > 127 else x

def map_data(d):
    bl = blocks(d)
    hdr, body = (bl[0], bl[1:]) if MAP_HEADER_BLOCK else (None, bl)
    r = {'block_sizes': [n for _, n in bl]}
    # extra model list in front (model table slots 72 + n): u32 count, then per entry u32 size
    # (the size counts its own 4 bytes, so 4 = empty) + model
    o, n = hdr
    cnt = struct.unpack_from('<I', d, o)[0]; p = o + 4; sizes = []
    for _ in range(cnt):
        sz = struct.unpack_from('<I', d, p)[0]; sizes.append(sz); p += max(sz, 4)
    r['extra_models'] = {'count': cnt, 'used': [72 + i for i, s in enumerate(sizes) if s > 4],
                         'sizes': [s for s in sizes if s > 4]}

    # block 12: placements (40 bytes on file; RAM record = file shifted by +4)
    o, n = body[12]; pl = []
    for i in range(N_PLACE):
        f = d[o + 40 * i:o + 40 * i + 40]
        typ = struct.unpack_from('<h', f, 6)[0]
        if typ == -1: continue
        x, y, z = struct.unpack_from('<3h', f, 0)
        pl.append({'n': i, 'type': typ, 'pos': [x, y, z],
                   'rot': list(struct.unpack_from('<3h', f, 8)),     # RAM +0x0C..+0x11 -> obj +0x10..+0x15
                   'section': struct.unpack_from('<H', f, 0x0E)[0],
                   'flags': struct.unpack_from('<H', f, 0x10)[0],
                   'zone': struct.unpack_from('<H', f, 0x12)[0],
                   'w14': struct.unpack_from('<H', f, 0x14)[0],
                   'ap': struct.unpack_from('<H', f, 0x16)[0],
                   'w18': list(struct.unpack_from('<3H', f, 0x18)),
                   'extra': f[0x1E:0x28].hex()})                    # RAM +0x22..+0x2B -> obj +0x104..+0x10D
    r['placements'] = pl

    # block 11: object types
    o, n = body[11]; cnt = struct.unpack_from('<H', d, o)[0]; p = o + 4; ty = []
    for t in range(cnt):
        sz = struct.unpack_from('<I', d, p)[0]
        prm = d[p + 4:p + 40]
        ty.append({'type': t + 1, 'params_u16': list(struct.unpack_from('<18H', prm)), 'model_bytes': sz - 36})
        p += 4 + sz
    r['object_types'] = ty

    # block 8: point classes; block 9: event points
    o, n = body[8]; cnt = struct.unpack_from('<I', d, o)[0]; cls = []
    for t in range(cnt):
        f = struct.unpack_from('<12H', d, o + 4 + 24 * t)
        cls.append({'type': t, 'flags': f[0], 'radius': f[1], 'height': f[2], 'class': f[3]})
    r['point_types'] = cls
    o, n = body[9]; pts = []
    for i in range(N_POINT):
        f = d[o + 32 * i:o + 32 * i + 32]
        typ = struct.unpack_from('<h', f, 6)[0]
        if typ == -1: continue
        ev = lambda b: {'kind': b[0], 'a': b[1], 'b': struct.unpack_from('<H', b, 2)[0], 'c': b[4], 'd': b[5]}
        pts.append({'n': i, 'type': typ, 'class': cls[typ]['class'] if 0 <= typ < len(cls) else None,
                    'pos': list(struct.unpack_from('<3h', f, 0)),
                    'w8': list(struct.unpack_from('<3H', f, 8)),
                    'section': struct.unpack_from('<H', f, 0x0E)[0],
                    'box': [s8(x) * 256 for x in f[16:22]],          # min x,y,z, max x,y,z (zones, area boxes)
                    'event1': ev(f[16:22]), 'next_or_once': f[22], 'event2': ev(f[24:30])})
    r['points'] = pts

    # block 7: map sections (512 x 52 bytes, then a heap of u16 lists)
    o, n = body[7]; heap = o + 0x6800; sec = []
    for i in range(N_SECT):
        f = d[o + 52 * i:o + 52 * i + 52]
        if struct.unpack_from('<h', f, 6)[0] == -1 or struct.unpack_from('<h', f, 0x1E)[0] == -1:
            continue
        nlink = struct.unpack_from('<H', f, 0x26)[0] + struct.unpack_from('<H', f, 0x0E)[0]
        links = list(struct.unpack_from('<%dH' % nlink, d, heap)); heap += 2 * nlink
        np_ = f[0x30]; prm = list(struct.unpack_from('<%dH' % np_, d, heap)) if np_ else []
        heap += 2 * np_
        handler = f[0x31]
        if handler != 255 or prm:
            sec.append({'n': i, 'handler': None if handler == 255 else handler, 'params_u16': prm,
                        'flags': struct.unpack_from('<I', f, 0x28)[0],
                        'box_raw': list(struct.unpack_from('<8h', f, 0x18))})
    r['sections_with_handlers'] = sec
    # block 4: cutscenes (played by 0x80093844; code bits 0-7 pick one). u16 offsets, then per cutscene
    # u16 mode (1 = instant), u8 track count, u8, u16 length in ticks, u16 track offsets (track: u16 kind 0/1/2
    # then commands, see docs/research/missions/moa/mission-spec.md "Cutscenes")
    o, n = body[4]; cs = []
    if n >= 2:
        first = struct.unpack_from('<H', d, o)[0]
        for k in range(first // 2):
            off = struct.unpack_from('<H', d, o + 2 * k)[0]
            mode, tracks, length = struct.unpack_from('<HBxH', d, o + off)
            toffs = struct.unpack_from('<%dH' % tracks, d, o + off + 6)
            kinds = [struct.unpack_from('<H', d, o + t)[0] for t in toffs]
            cs.append({'n': k, 'mode': mode, 'ticks': length, 'track_kinds': kinds,
                       'takes_placements': sorted(set(_takes(d, o, toffs)))})
    r['cutscenes'] = cs
    # block 10: 1,024 x 14-byte records (s16 x, y, z, u16 kind, ...); only map 0 uses it (365 records,
    # plants of the botanical zone?); empty = kind 0xFFFF
    o, n = body[10]
    r['block10_used'] = sum(1 for i in range(n // 14) if struct.unpack_from('<H', d, o + 14 * i + 6)[0] != 0xFFFF)
    r['sections_used'] = sum(1 for i in range(N_SECT)
                             if struct.unpack_from('<h', d, o + 52 * i + 6)[0] != -1)
    return r

def _takes(d, o, toffs):
    # command 0x1003 n = 'take placement n' (makes its object if needed); scan the track words
    for t in toffs:
        p = o + t + 2
        for _ in range(4000):
            w = struct.unpack_from('<H', d, p)[0]
            if w == 0xFFFF: break
            if w == 0x1003: yield struct.unpack_from('<H', d, p + 2)[0]
            p += 2

def module_table(code):
    w = lambda k: struct.unpack_from('<I', code, 4 * k)[0]
    return {'every_frame': '%08X' % w(0), 'init': '%08X' % w(1), 'event': '%08X' % w(2),
            'results_hook': '%08X' % w(3), 'on_destroy': '%08X' % w(4), 'map_setup': '%08X' % w(5),
            'object_types': {t: '%08X' % w(9 + t - 1) for t in range(1, 16) if w(9 + t - 1)},
            'section_handlers': {h: '%08X' % w(24 + h) for h in range(16) if 0x800A0DD0 <= w(24 + h) < 0x800AE5D0},
            'point_handlers': {h: '%08X' % w(40 + h) for h in range(16) if 0x800A0DD0 <= w(40 + h) < 0x800AE5D0}}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--disc', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--missions', default=','.join(str(i) for i in range(20)))
    a = ap.parse_args()
    repo = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    if os.path.abspath(a.out).startswith(repo + os.sep):
        raise SystemExit('--out must be outside the repo (this is game data)')
    os.makedirs(a.out, exist_ok=True)
    fd = os.path.join(a.disc, 'unpacked/GG/COM/FDAT/%03d.bin')
    misdir = os.path.join(a.disc, 'unpacked/GG/MS/MIS')
    mis0 = open(os.path.join(misdir, '000.bin'), 'rb').read()
    json.dump(messages(open(fd % 205, 'rb').read()), open(os.path.join(a.out, 'moa-messages.json'), 'w'), indent=1)
    for m in [int(x) for x in a.missions.split(',')]:
        st = screen_table(mis0, m)
        st['briefing'] = [mis_text(misdir, e) for e in st['text_entries']]
        r = {'mission': st, 'module': module_table(open(fd % (5 * m), 'rb').read()),
             'map': map_data(open(fd % (5 * m + 4), 'rb').read())}
        json.dump(r, open(os.path.join(a.out, 'moa-m%02d.json' % m), 'w'), indent=1)
        mp = r['map']
        print('m%02d %-22s placements %2d types %d points %3d handled sections %3d extra models %s' % (
            m, st['name'], len(mp['placements']), len(mp['object_types']), len(mp['points']),
            len(mp['sections_with_handlers']), mp['extra_models']['used']))

if __name__ == '__main__':
    main()
