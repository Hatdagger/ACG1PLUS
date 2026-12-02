"""Sight flags table: which HUD sight every weapon gets (lock box, aiming guide, straight fire), read from
the player's own disc files (nothing from the disc is stored here).

  python3 -I tools/mapping/sight_flags.py pp  MENU_FDAT201.bin   > sight-flags-pp.md
  python3 -I tools/mapping/sight_flags.py moa MENU_FDAT206.bin   > sight-flags-moa.md

File names: the FDAT.T entries unpacked by pp-disc/tools/setup.py (unpacked/GG/COM/FDAT/NNN.bin).
Field meanings: docs/research/mapping/manual-reticle.md.
"""
import struct
import sys

GAMES = {
    # menu base; part list (name, addr, stride, count, detail table) for hand / back / weapon arms; type names
    'pp': dict(menu=0x800490D0,
               lists=[('hand', 0x800B7BBC, 44, 21, 0x800B9D5C), ('back', 0x800B7F58, 52, 59, 0x800B9F54),
                      ('arms', 0x800B76DC + 12 * 52, 52, 12, 0x800B9BDC)]),
    'moa': dict(menu=0x80050DD8,
                lists=[('hand', 0x800CFD50, 44, 26, 0x800D1F64), ('back', 0x800D01C8, 52, 60, 0x800D21D4),
                       ('arms', 0x800CF870 + 12 * 52, 52, 12, 0x800D1DE4)]),
}
KIND = {0: 'gun', 1: 'missile', 2: 'cannon'}


def sight_text(s):
    if s == 0:
        return 'none'
    out = []
    if s & 1:
        out.append('lock box')
    if s & 2:
        out.append('aiming guide')
    if s & 4:
        out.append('straight fire')
    if s & ~7:
        out.append('other bits %#x' % (s & ~7))
    return ' + '.join(out)


def group(kind, s, pattern):
    """The player's-eye sight group."""
    if s & 4:
        return 'MANUAL (guide, no lock)'
    if s == 0:
        return 'no sight (drops / fixed)' if kind == 0 and pattern & 4 else 'no sight'
    if s & 2:
        return 'lock box + guide'
    return 'lock box'


def main():
    g, menu_path = sys.argv[1:3]
    t = GAMES[g]
    d = open(menu_path, 'rb').read()

    def rd(a, n):
        return d[a - t['menu']:a - t['menu'] + n]

    print('| Weapon | Slot | Kind | Model | Sight byte (+5) | Sight | Lock class (+6) | Group | Detail record |')
    print('|---|---|---|---|---|---|---|---|---|')
    for cat, parts, stride, count, det in t['lists']:
        for i in range(count):
            name = rd(parts + i * stride, 18).split(b'\0')[0].decode('latin1').strip()
            a = det + i * 24
            r = rd(a, 24)
            if name in ('DUMMY', 'NO WEAPON') or r[0] not in KIND or (r[0x12] == 0 and r[5] == 0):
                continue
            print('| %s | %s %d | %s | %d | %d | %s | %d | %s | `0x%08X` (file +0x%X) |' % (
                name, cat, i, KIND[r[0]], r[1], r[5], sight_text(r[5]), r[6], group(r[0], r[5], r[2]),
                a, a - t['menu']))
    _ = struct


if __name__ == '__main__':
    main()
