#!/usr/bin/env python3
"""Make the Master of Arena mission pack on the player's PC, from their own Master of Arena and Project Phantasma
discs (docs/moa-import.md).

  python3 -I tools/moaimport/moaimport.py --moa "Disc/MoA/Master of Arena (Disc 1).cue" \\
          --pp "Disc/Project Phantasma.cue" --out RecompData/content [--missions 15] [--test-mission 15]

--moa / --pp take a .cue, a .bin/.iso, or a folder laid out like the disc (the chats' work packs: ma-disc/,
pp-disc/). Writes <out>/moa/ (see PACK below) and prints what it did. Stops without writing a mission while
anything about it is undecided, and lists why.

The pack is game data made from the player's discs: it stays on their PC and never goes on GitHub
(docs/no-game-code.md). The folder is the contract with game/acg_mission_files.c:

  PACK = <out>/moa/
    pack.txt              first line "acg1plus-moa-pack 1", then one line per file: name, size, sha256
    a2-e<5k>.bin          mission code for engine number k = MoA mission + 20 (FDAT 5k on Phantasma's numbering)
    a2-e<5k+4>.bin        its map
    a1-e<k>.bin           its pictures (MoA RTIM n)
    a2-e200.bin           the common file for MoA missions
    values.bin            MoA's per-mission u16 table (20 entries, MoA numbering)
    test-mission.txt      only with --test-mission N: every Phantasma mission runs MoA mission N (testing)
"""
import argparse
import hashlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'ac1import'))
import disc as D            # noqa: E402  (tools/ac1import/disc.py: reads .cue/.bin/.iso or a disc folder)
import moa_code as C        # noqa: E402
import moa_data as MD       # noqa: E402

FORMAT = 'acg1plus-moa-pack 1'
FIRST_ENGINE = 20
PILOT = [15, 0, 13]
FDAT, RTIM = 'GG/COM/FDAT.T', 'GG/COM/RTIM.T'


def exe_name(d, want):
    try:
        cnf = d.file('SYSTEM.CNF').decode('ascii', 'replace')
    except FileNotFoundError:
        return want
    for line in cnf.splitlines():
        if line.upper().startswith('BOOT'):
            return line.split(':\\')[-1].split(';')[0].strip()
    return want


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--moa', required=True)
    ap.add_argument('--pp', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--missions', default=','.join(map(str, PILOT)))
    ap.add_argument('--check', action='store_true', help='convert and report, write nothing')
    ap.add_argument('--test-mission', type=int, help='test switch: every Phantasma mission runs this MoA mission '
                    '(writes moa/test-mission.txt); -1 turns it off')
    a = ap.parse_args()

    moa, pp = D.Disc(a.moa), D.Disc(a.pp)
    moa_exe = exe_name(moa, 'SLUS_010.30')
    pp_exe_name = exe_name(pp, 'SLUS_006.70')
    if moa_exe.upper() != 'SLUS_010.30':
        sys.exit('--moa: boot program %s is not Master of Arena USA disc 1 (SLUS-01030)' % moa_exe)
    if pp_exe_name.upper() != 'SLUS_006.70':
        sys.exit('--pp: boot program %s is not Project Phantasma USA (SLUS-00670)' % pp_exe_name)
    pp_exe = pp.file(pp_exe_name)[0x800:]
    pp_eng = pp.entry(FDAT, 202)
    moa_eng = moa.entry(FDAT, 207)

    files = {}
    files['a2-e200.bin'] = MD.common_file(moa.entry(FDAT, 205), pp.entry(FDAT, 200))
    files['values.bin'] = MD.mission_values(moa_eng)
    print('common file: %d bytes (MoA lines at their own numbers, MoA sound ids 56-255)' % len(files['a2-e200.bin']))

    failed = 0
    for n in map(int, a.missions.split(',')):
        if not 0 <= n < 20:
            print('mission %d: there are 20 (0-19)' % n); failed += 1; continue
        k = n + FIRST_ENGINE
        try:
            code, rep = C.convert(moa.entry(FDAT, 5 * n), n, pp_exe, pp_eng)
            mp, notes = MD.fix_map(moa.entry(FDAT, 5 * n + 4))
        except (C.Undecided, ValueError) as e:
            failed += 1
            print('mission %d: NOT converted:\n  %s' % (n, str(e).replace('\n', '\n  ')))
            continue
        files['a2-e%03d.bin' % (5 * k)] = code
        files['a2-e%03d.bin' % (5 * k + 4)] = mp
        files['a1-e%03d.bin' % k] = moa.entry(RTIM, n)
        print('mission %d -> engine mission %d: %s; map: %s' % (
            n, k, ', '.join('%s %d' % kv for kv in sorted(rep.items())), '; '.join(notes) or 'no changes'))

    if a.check:
        print('check only: nothing written'); return 1 if failed else 0
    out = os.path.join(a.out, 'moa')
    os.makedirs(out, exist_ok=True)
    lines = [FORMAT]
    for name in sorted(files):
        tmp = os.path.join(out, name + '.tmp')
        with open(tmp, 'wb') as f:
            f.write(files[name])
        os.replace(tmp, os.path.join(out, name))
        lines.append('%s %d %s' % (name, len(files[name]), hashlib.sha256(files[name]).hexdigest()))
    with open(os.path.join(out, 'pack.txt'), 'w', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print('wrote %d files to %s' % (len(files), out))
    ts = os.path.join(out, 'test-mission.txt')
    if a.test_mission is not None and a.test_mission >= 0:
        if 'a2-e%03d.bin' % (5 * (a.test_mission + FIRST_ENGINE)) not in files:
            print('test switch NOT set: mission %d was not converted' % a.test_mission)
        else:
            with open(ts, 'w', newline='\n') as f:
                f.write('%d\n' % a.test_mission)
            print('test switch on: every Phantasma mission runs MoA mission %d (delete %s to stop)' % (a.test_mission, ts))
    elif a.test_mission is not None and os.path.exists(ts):
        os.remove(ts); print('test switch off')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
