"""Weapon effects table: shot family, fire sound, impact flash (light + hit sound), debris chips and
extra effects for every weapon, read from the player's own disc files (nothing from the disc is stored here).

  python3 -I tools/mapping/weapon_fx.py pp  MENU_FDAT201.bin  VS_FDAT204.bin   > weapon-fx-pp.md
  python3 -I tools/mapping/weapon_fx.py moa MENU_FDAT206.bin  VS_FDAT209.bin   > weapon-fx-moa.md

File names: the FDAT.T entries unpacked by pp-disc/tools/setup.py (unpacked/GG/COM/FDAT/NNN.bin).
Field meanings: docs/research/mapping/weapon-effects.md.
"""
import struct
import sys

GAMES = {
    # menu base, part list (addr, stride, count) for hand / back / weapon arms, detail tables, VS base, tables
    'pp': dict(menu=0x800490D0, vs=0x800490D0,
               lists=[('hand', 0x800B7BBC, 44, 21, 0x800B9D5C), ('back', 0x800B7F58, 52, 59, 0x800B9F54),
                      ('arms', 0x800B76DC + 12 * 52, 52, 12, 0x800B9BDC)],
               A=0x800889A0, B=0x8008A0F4, C=0x8008A394, D=0x8008A004, E=0x8008A0C4, Esz=24, EF=0x10,
               FL=0x8008A888, LA=0x80088A9C, CN=0x800890C8),
    'moa': dict(menu=0x80050DD8, vs=0x80050DD8,
                lists=[('hand', 0x800CFD50, 44, 26, 0x800D1F64), ('back', 0x800D01C8, 52, 60, 0x800D21D4),
                       ('arms', 0x800CF870 + 12 * 52, 52, 12, 0x800D1DE4)],
                A=0x80091198, B=0x80092980, C=0x80092C20, D=0x80092824, E=0x80092910, Esz=28, EF=0x14,
                FL=0x80093114, LA=0x800912B0, CN=0x800918E4),
}
FLASH = {0: 'fireball', 1: 'hot glow', 2: 'spark spray', 3: 'flames', 4: 'blue flare', 5: 'magenta flare',
         6: 'orange flare', 7: 'none'}
LIGHT = {0: 'orange', 1: 'yellow-green', 2: 'blue', 3: 'green', 7: 'none'}
HIT = {0: 'id 6 @90', 1: 'id 6 @50', 2: 'id 22 @90', 3: 'id 22 @50', 31: 'none'}


class Mem:
    def __init__(self, path, base):
        self.d, self.b = open(path, 'rb').read(), base

    def rd(self, a, n):
        return self.d[a - self.b:a - self.b + n]

    def u32(self, a):
        return struct.unpack('<I', self.rd(a, 4))[0]


def flash(w):
    if w is None:
        return ''
    k, light, hit = w & 7, (w >> 10) & 7, w >> 27
    return '%s %d, light %s, hit snd %s' % (FLASH[k], (w >> 17) & 0x3FF, LIGHT.get(light, '%d (past table)' % light),
                                            HIT.get(hit, 'rec %d (past table, silent?)' % hit))


def debris(w):
    return '' if w is None else '%d chips' % ((w >> 18) & 31)


def family(g, t, vs, kind, model):
    """-> (family text, flash word, debris word, extra text, fire sound id)"""
    if kind == 1:
        fk = vs.rd(t['LA'] + 8 * model, 1)[0]
        a = t['FL'] + 40 * fk
        return 'missile, flight kind %d' % fk, vs.u32(a + 0x20), vs.u32(a + 0x24), '', '2 + 12'
    if kind == 2:
        if model == 0:
            return 'chain gun (streak, constants)', vs.u32(t['CN']), vs.u32(t['CN'] + 4), '', 4
        if model in (3, 7):
            return ('timed shell, model %d' % (49 if model == 3 else 56), None, None,
                    'burst: sound 7 @127 + 3 fireballs (explosion #0, first one does splash damage)',
                    0 if model == 3 else 53)
        fam, idx = {1: ('B', 6), 2: ('B', 7), 4: ('B', 5), 5: ('D', 1), 6: ('C', 3)}[model]
        return family(g, t, vs, 0, {'B': 20, 'C': 40, 'D': 60}[fam] + idx)
    if model < 20:
        a = t['A'] + 28 * model
        return 'A #%d streak' % model, vs.u32(a), vs.u32(a + 4), '', vs.rd(a, 28)[21]
    if model < 40:
        i = model - 20
        a = t['B'] + 40 * i
        r = vs.rd(a, 40)
        ex = 'split at 1/4 range into B #11' if (g == 'moa' and i == 10) else ''
        return 'B #%d billboard' % i, vs.u32(a + 32), vs.u32(a + 36), ex, r[10]
    if model < 60:
        i = model - 40
        a = t['C'] + 36 * i
        r = vs.rd(a, 36)
        ex = []
        if r[0x17] != 0xFF:
            ex.append('fireball model, explosion #%d (splash damage)' % r[0x17])
        elif r[0x18]:
            ex.append('white flare size %d' % (r[0x18] * 64))
        light = struct.unpack('<I', r[12:16])[0]
        if light:
            ex.append('lights the area in flight (%d, %02x%02x%02x)' % (light, r[16], r[17], r[18]))
        return ('C #%d model %d' % (i, struct.unpack('<h', r[6:8])[0]), vs.u32(a + 28), vs.u32(a + 32),
                '; '.join(ex), r[8])
    if model < 70:
        i = model - 60
        a = t['D'] + 24 * i
        return 'D #%d streak' % i, vs.u32(a + 16), vs.u32(a + 20), '', vs.rd(a, 24)[10]
    if model < 90:
        i = model - 70
        a = t['E'] + t['Esz'] * i
        r = vs.rd(a, t['Esz'])
        ex = '%d bombs, glow sprite 282' % r[8]
        if g == 'moa':
            ex += ', tint %02x%02x%02x' % (r[14], r[15], r[16])
            if r[17] != 0xFF:
                ex += ', fireball explosion #%d' % r[17]
        return 'E #%d dispenser' % i, vs.u32(a + t['EF']), vs.u32(a + t['EF'] + 4), ex, r[6]
    return ('F #%d mine' % (model - 90), None, None,
            'explodes on touch / proximity / fuse: sound 6 @127 + explosion #19 (splash damage)', 53)


def main():
    g, menu_path, vs_path = sys.argv[1:4]
    t = GAMES[g]
    menu, vs = Mem(menu_path, t['menu']), Mem(vs_path, t['vs'])
    print('| Weapon | Slot | Shot | Fire snd | Impact flash | Debris | Extra | Flash word | Debris word |')
    print('|---|---|---|---|---|---|---|---|---|')
    for cat, parts, stride, count, det in t['lists']:
        for i in range(count):
            name = menu.rd(parts + i * stride, 18).split(b'\0')[0].decode('latin1').strip()
            r = menu.rd(det + i * 24, 24)
            if name in ('DUMMY', 'NO WEAPON', 'M118-TD') or r[0] not in (0, 1, 2) or r[0x12] == 0:
                continue
            fam, fw, dw, ex, snd = family(g, t, vs, r[0], r[1])
            print('| %s | %s %d | %s | %s | %s | %s | %s | %s | %s |' % (
                name, cat, i, fam, snd, flash(fw), debris(dw), ex,
                '' if fw is None else '`%08x`' % fw, '' if dw is None else '`%08x`' % dw))


if __name__ == '__main__':
    main()
