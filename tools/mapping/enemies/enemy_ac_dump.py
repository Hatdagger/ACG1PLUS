#!/usr/bin/env python3
"""Dump the enemy-AC "brain records" of a Master of Arena (or Project Phantasma) mission module as readable text.

  python3 -I tools/mapping/enemies/enemy_ac_dump.py --work WORK [--disc ma|pp] [--mis 11] [--raw] [--json OUT]

--json OUT writes OUT/<disc>-mNN-ac.json per mission: every record as plain numbers (the "data half" an engine
loads next to the mission spec). OUT must be outside the repo: it is made from the disc and is never committed.

WORK holds ma-disc/ and/or pp-disc/ (work packs extracted, setup.py run). Reads the player's own disc files at run
time; nothing from the disc is stored in the repo. No third-party modules needed.

An enemy AC in a mission is an object whose type handler stores a pointer to a 1,348-byte record in the module's
data at object +0x110 (MoA; PP +0x108) and then calls the shared AC library's set-up. The record is a parameter
table, not bytecode: movement numbers, blade, up to 3 weapons, up to 8 distance "modes" each with 12 weighted
"move sets", and a list of up to 32 action codes with one weight row per move set.
Layout and meaning: docs/research/missions/moa/enemy-ac.md.
"""
import argparse, os, struct

CFG = {'ma': dict(dir='ma-disc', mod=0x800A0DD0, field=0x110),
       'pp': dict(dir='pp-disc', mod=0x80097A38, field=0x108)}
REC = 0x544

ACTIONS = {0x00: 'stand'}
_DIR_G = {1: 'forward', 2: 'forward +512', 3: 'forward -512', 4: 'side +1024', 5: 'side -1024', 6: 'back', 7: 'back +1536', 8: 'back +2560'}
_DIR_A = {1: 'forward', 2: 'forward +512', 3: 'forward -512', 4: 'back', 5: 'back +1536', 6: 'back +2560', 7: 'side +1024', 8: 'side -1024'}
for k, v in _DIR_G.items():
    ACTIONS[k] = 'walk ' + v
    ACTIONS[0x2F + k] = 'boost ' + v
for k, v in _DIR_A.items(): ACTIONS[0x40 + k] = 'air ' + v
ACTIONS.update({0x38: 'boost brake / follow drift', 0x40: 'jump / climb', 0x49: 'air (glider only) 49', 0x4A: 'air (glider only) 4A',
                0x4B: 'fall', 0x20: 'blade swing (ground)', 0x21: 'blade swing (air)', 0x22: 'kneel (cannon stance)',
                0x23: 'stand up from kneel', 0x60: 'stagger', 0x61: 'knock-down', 0x80: 'hit recoil (ground)', 0x81: 'hit recoil (air)'})
KIND = {0: 'gun (aimed, arm)', 0x80: 'gun (aimed, arm)', 1: 'lock-on launcher (missiles)', 2: 'cannon (special shot, kneel if biped)'}
LEGS = {0: 'biped (kneels for cannons)', 1: 'no kneel (1)', 2: 'no kneel (2)', 3: 'no kneel (3)'}

def u16(b, o): return struct.unpack_from('<H', b, o)[0]
def s16(b, o): return struct.unpack_from('<h', b, o)[0]
def s32(b, o): return struct.unpack_from('<i', b, o)[0]

def find_records(d, base, field):
    """type handlers (module +0x24..+0x5C) that do: lui r,hi / addiu r,r,lo ... sw r,field(obj)."""
    out = []
    for t in range(1, 16):
        h = struct.unpack_from('<I', d, 0x20 + 4 * t)[0]
        if not (base <= h < base + len(d)): continue
        regs = {}; rec = team = None; o = h - base
        for k in range(64):
            w = struct.unpack_from('<I', d, o + 4 * k)[0]
            op, rs, rt, imm = w >> 26, (w >> 21) & 31, (w >> 16) & 31, w & 0xFFFF
            simm = imm - 0x10000 if imm & 0x8000 else imm
            if op == 0x0F: regs[rt] = imm << 16
            elif op == 0x09: regs[rt] = ((regs.get(rs, 0) if rs else 0) + simm) & 0xFFFFFFFF
            elif op == 0x0D: regs[rt] = (regs.get(rs, 0) if rs else 0) | imm
            elif op == 0x2B and imm == field and base <= regs.get(rt, 0) < base + len(d): rec = regs[rt]
            elif op == 0x29 and imm == 0x36: team = regs.get(rt)
            if w == 0x03E00008: break                    # jr ra
        if rec is not None: out.append((t, h, rec, team, ''))
    # a type can swap between records at run time (missions 7 and 17): look for code constants one record away
    consts = set(); regs = {}
    for o in range(0, len(d) - 3, 4):
        w = struct.unpack_from('<I', d, o)[0]; op, rs, rt, imm = w >> 26, (w >> 21) & 31, (w >> 16) & 31, w & 0xFFFF
        if op == 0x0F: regs[rt] = imm << 16
        elif op == 0x09 and rs in regs and rs:
            consts.add((regs[rs] + (imm - 0x10000 if imm & 0x8000 else imm)) & 0xFFFFFFFF)
    known = {r[2] for r in out}
    for t, h, rec, team, _ in list(out):
        for alt in (rec - REC, rec + REC):
            B = d[alt - base: alt - base + REC] if base <= alt <= base + len(d) - REC else b''
            sane = len(B) == REC and 1 <= u16(B, 0xC8) <= 8 and 1 <= u16(B, 0xCA) <= 12 and 1 <= u16(B, 0xCC) <= 32 and u16(B, 0x4C) <= 3
            if alt in consts and alt not in known and sane:
                known.add(alt); out.append((t, h, alt, team, ' (second record of this type, swapped in by the mission code)'))
    return out

def placements(path, disc):
    try: d = open(path, 'rb').read()
    except FileNotFoundError: return {}
    o, bl = 0, []
    while o + 4 <= len(d) and len(bl) < 25:
        n = struct.unpack_from('<I', d, o)[0]
        if o + 4 + n > len(d): break
        bl.append((o + 4, n)); o += 4 + n
    if disc == 'ma': bl = bl[1:]
    if len(bl) < 13: return {}
    po, pn = bl[12]; by = {}
    for k in range(pn // 40):
        r = d[po + 40 * k: po + 40 * k + 40]; typ = s16(r, 6)
        if typ > 0: by.setdefault(typ, []).append((k, u16(r, 0x16), (u16(r, 0x10) >> 8) & 0xF))
    return by

def as_data(B):
    """the record as a dict of plain numbers (field names follow enemy-ac.md section 3)"""
    nw, nm, ns, na = min(u16(B, 0x4C), 3), min(u16(B, 0xC8), 8), min(u16(B, 0xCA), 12), min(u16(B, 0xCC), 32)
    W = lambda k: B[0x4E + 40 * k: 0x4E + 40 * k + 40]
    M = lambda m: B[0xD8 + 88 * m: 0xD8 + 88 * m + 88]
    def sub(S): return {'weights': list(S[:ns]), 'keep_refreshes': [u16(S, 0xC + 2 * k) for k in range(ns)]}
    return {
        'legs_class': B[0], 'sound_cues': [list(B[1 + 4 * k: 4 + 4 * k]) for k in range(5)],
        'lift': u16(B, 0x16), 'max_climb': u16(B, 0x18), 'air_accel': u16(B, 0x1A), 'air_max': u16(B, 0x1C),
        'boost_accel': u16(B, 0x1E), 'boost_max': u16(B, 0x20), 'turn_step': u16(B, 0x22), 'recoil_factor': u16(B, 0x24),
        'blade': {'joints': [B[0x2C], B[0x2D]], 'hit_flags': B[0x3C], 'attack': u16(B, 0x3E), 'impact': B[0x40],
                  'reach': u16(B, 0x42) & 0xFFF, 'area': bool(u16(B, 0x42) & 0x8000), 'wait_ticks': u16(B, 0x44),
                  'ground_frames': [B[0x46], B[0x47]], 'air_frames': [B[0x48], B[0x49]], 'sound': B[0x4A]},
        'dust_joints': [[B[0x30 + 2 * k], B[0x31 + 2 * k]] for k in range(4)], 'dust_pairs_glider': B[0x2F],
        'flame_mask': u16(B, 0x38), 'boost_sounds': [B[0x3A], B[0x3B]], 'explosion_set': B[0x4B],
        'weapons': [{'kind': u16(W(k), 0), 'shot_code': u16(W(k), 2), 'shot_arg': W(k)[4], 'muzzles': [list(W(k)[5:7]), list(W(k)[7:9])],
                     'arm_pose': struct.unpack_from('<b', W(k), 0xB)[0], 'fire_anim': W(k)[0xC], 'weight': W(k)[0xD],
                     'keep_seconds': W(k)[0xE], 'fire_chance_256': W(k)[0xF] + 1, 'burst': W(k)[0x10], 'lead': W(k)[0x11],
                     'range': s16(W(k), 0x12), 'pitch_down': u16(W(k), 0x14), 'pitch_up': s16(W(k), 0x16),
                     'yaw_left': u16(W(k), 0x18), 'yaw_right': s16(W(k), 0x1A), 'max_locks': s16(W(k), 0x1C),
                     'ticks_per_lock': s16(W(k), 0x1E), 'wait_ticks': W(k)[0x20], 'hit_flags': W(k)[0x22],
                     'attack': u16(W(k), 0x24), 'impact': W(k)[0x26]} for k in range(nw)],
        'obstacle_command': B[0xCE],
        'modes': [{'weight': B[0xCF + m], 'enter_distance_x2': s32(M(m), 0), 'stay_distance_x2': s32(M(m), 4),
                   'near_distance_x2': s32(M(m), 8), 'max_refreshes': u16(M(m), 0xC),
                   'far': sub(M(m)[0xE:0x32]), 'near': sub(M(m)[0x32:0x56])} for m in range(nm)],
        'actions': list(B[0x398:0x398 + na]),
        'move_sets': [{'nothing': B[0x3B8 + 33 * k], 'weights': list(B[0x3B9 + 33 * k: 0x3B9 + 33 * k + na])} for k in range(ns)],
    }

def dump(B, raw):
    L = []
    P = L.append
    P('  body      legs class %d = %s; explosion set %d' % (B[0], LEGS.get(B[0], '?'), B[0x4B]))
    P('  sounds    step/land/jump cues %s; boost start %d, boost loop %d' % (
        ' '.join('(%d,%d,%d)' % (B[1 + 4 * k], B[2 + 4 * k], B[3 + 4 * k]) for k in range(5)), B[0x3A], B[0x3B]))
    P('  air       lift %d a tick, max climb %d, side accel %d, max side speed %d   (speed units: 64 = 1 world unit a tick; gravity 256, max fall 9600)'
      % (u16(B, 0x16), u16(B, 0x18), u16(B, 0x1A), u16(B, 0x1C)))
    P('  ground    boost/glide accel %d, max speed %d; turn step %d a tick; cannon recoil factor %d' % (u16(B, 0x1E), u16(B, 0x20), u16(B, 0x22), u16(B, 0x24)))
    P('  joints    blade %d-%d, feet %s, flame mask 0x%04X (bit %d added while slashing)' % (
        B[0x2C], B[0x2D], ' '.join('%d-%d' % (B[0x30 + 2 * k], B[0x31 + 2 * k]) for k in range(B[0x2F] if 0 < B[0x2F] <= 4 else 2)), u16(B, 0x38), B[0x2D]))
    if u16(B, 0x3E):
        r = u16(B, 0x42)
        air = 'no air swing' if B[0x48] == 0xFF else 'air frames %d-%d' % (B[0x48] + 1, B[0x49] - 1)
        P('  blade     attack %d, impact %d, hit flags 0x%02X, reach %d%s%s, wait %d ticks after a swing; hits on ground frames %d-%d, %s; sound %d'
          % (u16(B, 0x3E), B[0x40], B[0x3C], r & 0xFFF, ' (area hit)' if r & 0x8000 else '', ' (never swings)' if not r & 0xFFF else '',
             u16(B, 0x44), B[0x46] + 1, B[0x47] - 1, air, B[0x4A]))
    else: P('  blade     none')
    nw = u16(B, 0x4C)
    for k in range(min(nw, 3)):
        W = B[0x4E + 40 * k: 0x4E + 40 * k + 40]; kind = u16(W, 0); code = u16(W, 2)
        fl = [n for b, n in ((0x10, 'whole burst in one tick'), (0x20, 'needs full lock' if kind == 1 else 'flag 0x8000'), (0x40, 'alternates muzzles'), (0x80, 'fan index')) if code & b]
        P('  weapon %d  %s; shot code 0x%04X%s' % (k, KIND.get(kind, 'kind %d' % kind), code, (' [' + ', '.join(fl) + ']') if fl else ''))
        P('            attack %d, impact %d, hit flags 0x%02X; range %d; pitch -%d..+%d, yaw -%d..+%d' % (
            u16(W, 0x24), W[0x26], W[0x22], s16(W, 0x12), u16(W, 0x14), s16(W, 0x16), u16(W, 0x18), s16(W, 0x1A)))
        lock = ('lock %d ticks each, up to %d locks; ' % (s16(W, 0x1E), s16(W, 0x1C))) if kind == 1 else ''
        P('            fires %d/256 a tick when ready; burst %s; wait %d ticks after; lead %d; %spick weight %d, kept at least %d s; muzzles %d-%d%s; arm pose %d; +4 %d, +9 %d, +A %d, +C %d'
          % (W[0xF] + 1, 'one per lock' if kind == 1 else W[0x10], W[0x20], W[0x11], lock, W[0xD], W[0xE], W[5], W[6],
             (' / %d-%d' % (W[7], W[8])) if code & 0x40 else '', struct.unpack_from('<b', W, 0xB)[0], W[4], W[9], W[0xA], W[0xC]))
    nm, ns, na = u16(B, 0xC8), u16(B, 0xCA), u16(B, 0xCC)
    P('  modes %d, move sets %d, actions %d; obstacle action 0x%02X (%s)' % (nm, ns, na, B[0xCE], ACTIONS.get(B[0xCE], '?')))
    acts = [B[0x398 + k] for k in range(min(na, 32))]
    for m in range(min(nm, 8)):
        M = B[0xD8 + 88 * m: 0xD8 + 88 * m + 88]
        dd = lambda v: 'any distance' if v >= 0x40000000 else 'under %d' % (v // 2)
        P('  mode %d    pick weight %d; enter %s, stay %s, "near" under %d (world units; file values are doubled); re-pick after %d/60 s'
          % (m, B[0xCF + m], dd(s32(M, 0)), dd(s32(M, 4)), s32(M, 8) // 2, u16(M, 0xC)))
        for near in (0, 1):
            S = M[0xE + 36 * near: 0xE + 36 * near + 36]
            ws = [S[k] for k in range(min(ns, 12))]; ds = [u16(S, 0xC + 2 * k) for k in range(min(ns, 12))]
            P('            %s  move set weights %s  kept (1/60 s) %s' % ('near' if near else 'far ', ws, ds))
    for s in range(min(ns, 12)):
        R = B[0x3B8 + 33 * s: 0x3B8 + 33 * s + 33]
        tot = sum(R[:na + 1])
        if not tot: continue
        parts = ['nothing %d' % R[0]] if R[0] else []
        parts += ['%s %d' % (ACTIONS.get(acts[k], '0x%02X' % acts[k]), R[k + 1]) for k in range(len(acts)) if R[k + 1]]
        P('  move set %-2d each think (every 16 ticks), weights of %d: %s' % (s, tot, '; '.join(parts)))
    if raw:
        for o in range(0, REC, 32): P('  +%03X  %s' % (o, B[o:o + 32].hex(' ')))
    return L

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--work', default='/home/claude/work')
    ap.add_argument('--disc', default='ma'); ap.add_argument('--mis', default=None); ap.add_argument('--raw', action='store_true')
    ap.add_argument('--json', default=None, help='folder outside the repo for the per-mission record data')
    a = ap.parse_args(); c = CFG[a.disc]
    if a.json:
        import json
        here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
        if os.path.abspath(a.json).startswith(here + os.sep): raise SystemExit('--json must point outside the repo (disc data is never committed)')
        os.makedirs(a.json, exist_ok=True)
    root = os.path.join(a.work, c['dir'], 'unpacked/GG/COM/FDAT')
    for mis in ([int(x) for x in a.mis.split(',')] if a.mis else range(20)):
        try: d = open(os.path.join(root, '%03d.bin' % (5 * mis)), 'rb').read()
        except FileNotFoundError: continue
        if not d: continue
        plc = placements(os.path.join(root, '%03d.bin' % (5 * mis + 4)), a.disc)
        recs = find_records(d, c['mod'], c['field'])
        if a.json and recs:
            out = {'format': 'acg1-enemy-ac-data/1', 'disc': a.disc, 'mission': mis, 'records': [
                dict(type=t, record_ram='0x%08X' % rec, record_offset='0x%X' % (rec - c['mod']), second_record=bool(note),
                     placements=[p[0] for p in plc.get(t, [])], **as_data(d[rec - c['mod']: rec - c['mod'] + REC])) for t, h, rec, team, note in recs]}
            json.dump(out, open(os.path.join(a.json, '%s-m%02d-ac.json' % (a.disc, mis)), 'w'), indent=1)
        for t, h, rec, team, note in recs:
            off = rec - c['mod']
            who = ', '.join('placement %d AP %d energy class %d' % p for p in plc.get(t, [])) or 'no placement'
            print('== %s mission %d, object type %d%s (%s)' % (a.disc.upper(), mis, t, note, who))
            print('  record    RAM 0x%08X = FDAT %d +0x%X; handler 0x%08X; team %d, flag 0x100 %s' % (
                rec, 5 * mis, off, h, (team or 0) & 7, 'set' if (team or 0) & 0x100 else 'clear'))
            print('\n'.join(dump(d[off:off + REC], a.raw)))
