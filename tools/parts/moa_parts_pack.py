#!/usr/bin/env python3
"""Make the Master of Arena parts pack for ACG1PLUS (content/parts/) from the player's own MoA disc.

    python3 -I tools/parts/moa_parts_pack.py --disc WORK/ma-disc --out CONTENT [--stock moa|shop]

WORK/ma-disc = the unpacked MoA work pack (run ma-disc/tools/setup.py first). CONTENT = the game's content folder
(game/acg_mission_files.h says where the game looks; ACG1PLUS_CONTENT_DIR overrides). The pack lands in
CONTENT/parts/ and is game data: it stays on the player's PC and never goes in the repo.

Which parts (content-data.md §1a): the 15 MoA-only parts whose number is free (DUMMY) on Project Phantasma, so they
keep MoA's number and Phantasma's shop, garage, saves and prizes handle them like its own:
    head HD-12-RADAR 11, HD-HELM 12, HD-H10 13, HD-4004 14; core XXL-D0 4; arms AN-891-S 8, AW-R/4 21;
    legs LN-S3 9, LB-H230 20, LF-TR-0 24, LC-HTP-H5 32; blade LS-1000W 4; booster B-PT000 7; FCS P/CV 10.
Not yet: MoA's hand weapons 21-25 and 7 back weapons (Phantasma's tables are full there, they need new homes),
SP-DEtq (Phantasma's option 11 is another part) and SP-ABS_Re (its effect isn't in Phantasma's stat code).

What it writes (game/acg_parts.c reads it):
  parts.txt    "acg1plus-parts 1", then
                 part <kind> <id> <owned index> <stock> rec=<file> [detail=<file>] # name
                 file <archive> <entry> <file> [set=<PA set>]
  rec-*.bin    the part's record from MoA's part table (menu module FDAT 206)
  det-*.bin    weapon-arms detail record (AW-R/4)
  tmd-*.bin    garage / shop model (MENU_TMD, archive 5), at Phantasma's entry number
  tex-*.bin    part textures (*_T archives 7-18; 16 paint patterns for head, core, arms, legs)
  pa/PAnn-eEEE.bin  the part's fight model for body set nn, at Phantasma's entry EEE (PA archives, archive 0)

Stock on a new game (--stock): "moa" (default, owner 2026-12-17) = as on MoA's disc: only XXL-D0 is sold, the
rest come as arena prizes, mission pickups and mail gifts. "shop" = 1 of each in the shop. The mail pack's earned.txt
(tools/mail/moa_mail_pack.py) still takes its parts out of the shop either way.

Also "MoA copies" (SPEC below; --no-moa-spec leaves them out): Phantasma parts that MoA changed, sold again with MoA's
numbers. docs/moa-parts.md lists them.
"""
import argparse, os, struct, sys

# kind: (PP owned-index start, MoA menu-module table address, stride, archive of the texture, part count for
#        16-pattern textures or 0, PP MENU_TMD first entry, MoA MENU_TMD first entry, PA entry base PP / MoA or None)
MOA_BASE = 0x80050DD8      # MoA-US FDAT 206 load address
KINDS = {
    'head':    (0,   0x800CE690, 60, 10, 18, 78,  78,  (57, 57)),
    'core':    (18,  0x800CEAC8, 56, 7,  11, 3,   3,   (2, 2)),
    'arms':    (29,  0x800CF870, 52, 9,  24, 54,  54,  (122, 127)),
    'legs':    (53,  0x800CED30, 72, 8,  40, 14,  14,  (15, 15)),
    'fcs':     (108, 0x800D11D0, 96, 16, 0,  199, 202, None),
    'booster': (143, 0x800D0F30, 48, 11, 0,  96,  96,  (81, 81)),
    'blade':   (237, 0x800D0DF8, 52, 14, 0,  169, 170, None),
    'gen':     (93,  0x800D17D0, 48, 18, 0,  234, 237, None),
    'back':    (157, 0x800D01C8, 52, 12, 0,  110, 110, None),   # textures in 12 (left) and 13 (right)
}
TEX_DIR = {7: 'CORE_T', 8: 'LEG_T', 9: 'ARMS_T', 10: 'HEAD_T', 11: 'BST_T', 12: 'BWL_T', 13: 'BWR_T', 14: 'WEL_T',
           16: 'COMP_T', 18: 'GENE_T'}
MOA_BACK_DETAIL = 0x800D21D4    # back-weapon detail, 24 bytes per MoA back id
MOA_WARMS_DETAIL = 0x800D1DE4   # weapon-arms detail, 24 bytes per arms id - 12
MOA_NEWGAME_OWNED = 0x800CBA1C   # MoA new-game owned table (FDAT 206 +0x7AC44); new-game stock is the next 256
MOA_NEWGAME_STOCK = MOA_NEWGAME_OWNED + 0x100

PARTS = [  # kind, id, MoA name (checked against the disc)
    ('head', 11, 'HD-12-RADAR'), ('head', 12, 'HD-HELM'), ('head', 13, 'HD-H10'), ('head', 14, 'HD-4004'),
    ('core', 4, 'XXL-D0'),
    ('arms', 8, 'AN-891-S'), ('arms', 21, 'AW-R/4'),
    ('legs', 9, 'LN-S3'), ('legs', 20, 'LB-H230'), ('legs', 24, 'LF-TR-0'), ('legs', 32, 'LC-HTP-H5'),
    ('blade', 4, 'LS-1000W'), ('booster', 7, 'B-PT000'), ('fcs', 10, 'P/CV'),
]

# "MoA spec" copies (owner, 2026-12-17): Phantasma parts that MoA changed (content-data.md §1b) are sold a second
# time with MoA's numbers, named "<name> MoA", in a free Phantasma slot of the same kind. Price: +20% when MoA's
# change is a clear upgrade, -20% when it is a clear nerf, unchanged when mixed. In fights the copy uses the
# original's models; only its numbers differ (game/acg_parts.c swaps them in for the stat compile).
# kind, Phantasma id of the original, free Phantasma id for the copy, verdict (+1 upgrade, -1 nerf, 0 mixed), name
SPEC = [
    ('head', 10, 15, -1, 'HD-G780'),                                   # defences lower
    ('core', 3, 5, -1, 'XXA-S0'),                                      # defences lower
    ('arms', 4, 9, -1, 'AN-3001'), ('arms', 5, 10, -1, 'ANKS-1A46J'),  # shell defence lower
    # legs: 18 changed, 11 free slots. The 9 carry-limit upgrades, then 2 of the defence nerfs.
    ('legs', 0, 7, +1, 'LN-1001'), ('legs', 3, 15, +1, 'LN-1001-PX-0'), ('legs', 6, 25, +1, 'LN-1001B'),
    ('legs', 11, 29, +1, 'LN-D-8000R'), ('legs', 14, 33, +1, 'LB-4400'), ('legs', 16, 34, +1, 'LB-4401'),
    ('legs', 17, 35, +1, 'LB-4303'), ('legs', 18, 36, +1, 'LB-1000-P'), ('legs', 19, 37, +1, 'LBKS-2B45A'),
    ('legs', 2, 38, -1, 'LN-3001'), ('legs', 5, 39, -1, 'LN-SSVR'),
    # generators: more energy output
    ('gen', 0, 9, +1, 'GPS-VVA'), ('gen', 1, 10, +1, 'GPS-V6'), ('gen', 2, 11, +1, 'GRD-RX5'),
    ('gen', 3, 12, +1, 'GRD-RX6'), ('gen', 4, 13, +1, 'GRD-RX7'),
    # FCS: 10 changed, 5 free slots
    ('fcs', 0, 11, +1, 'COMDEX-C7'), ('fcs', 3, 12, +1, 'QX-21'), ('fcs', 7, 13, +1, 'QX-9009'),
    ('fcs', 8, 14, 0, 'FBMB-18X'), ('fcs', 9, 15, +1, 'RATOR'),
    # back weapons: heavier (WM-AT also less ammo and range)
    ('back', 12, 57, -1, 'WM-AT'), ('back', 35, 58, -1, 'WC-IR24'),
]
# Left out for lack of room: legs LN-3001C, LN-2KZ-SP, LNKS-1B46J and the 4 caterpillars; FCS COMDEX-G0, COMDEX-G8,
# QX-AF, TRYX-BOXER, TRYX-QUAD; every hand weapon (Phantasma's hand table is full).


def spec_name(name):
    """The copy's name: the shop list shows 12 characters, so "<name> MoA" where it fits, else "<name>/M" with
    dashes dropped from the right until it fits (LN-1001-PX-0 -> LN-1001PX0/M)."""
    if len(name) + 4 <= 12:
        return name + ' MoA'
    while len(name) + 2 > 12 and '-' in name:
        k = name.rfind('-')
        name = name[:k] + name[k + 1:]
    return (name + '/M')[:12]


def moa_id(kind, pid):
    return pid + 1 if kind == 'back' and pid >= 17 else pid   # MoA put two back weapons in at 16 / 17


def entry(disc, archive_dir, n):
    p = os.path.join(disc, 'unpacked', 'GG', archive_dir, '%03d.bin' % n)
    return open(p, 'rb').read() if os.path.isfile(p) else None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[1])
    ap.add_argument('--disc', required=True, help='unpacked MoA work pack folder (ma-disc)')
    ap.add_argument('--out', required=True, help='content folder; the pack goes into OUT/parts')
    ap.add_argument('--stock', choices=('shop', 'moa'), default='moa', help='new-game shop stock (see above)')
    ap.add_argument('--no-moa-spec', action='store_true', help='leave out the "MoA" copies of changed parts')
    a = ap.parse_args()

    menu = entry(a.disc, os.path.join('COM', 'FDAT'), 206)
    if menu is None:
        sys.exit('FDAT 206 not found under %s/unpacked: run ma-disc/tools/setup.py first' % a.disc)
    if len(menu) < 0x90000 or menu[MOA_NEWGAME_OWNED - MOA_BASE + 5] != 1:
        sys.exit('FDAT 206 does not look like Master of Arena USA disc 1')
    out = os.path.join(a.out, 'parts')
    os.makedirs(os.path.join(out, 'pa'), exist_ok=True)

    lines = ['acg1plus-parts 1',
             '# part <kind> <id> <owned index> <new-game stock> rec=FILE [detail=FILE]  /  file <archive> <entry> FILE [set=N]']
    nfiles = 0

    def put(name, data):
        open(os.path.join(out, name), 'wb').write(data)

    def stock_for(kind, pid, spec_of=None):
        if a.stock != 'moa':
            return 2 if kind == 'back' else 1
        mi = KINDS[kind][0] + moa_id(kind, pid if spec_of is None else spec_of)
        s = menu[MOA_NEWGAME_STOCK - MOA_BASE + mi]
        if spec_of is not None and s == 0 and menu[MOA_NEWGAME_OWNED - MOA_BASE + mi]:
            s = 1                                  # a starting part: its MoA copy is sold
        return s

    def emit(kind, pid, src, want, spec_of=None, verdict=0):
        """One part at Phantasma id pid, made from MoA id src."""
        nonlocal nfiles
        own0, table, stride, tex_arc, tex_count, tmd_pp, tmd_moa, pa = KINDS[kind]
        o = table - MOA_BASE + stride * src
        rec = bytearray(menu[o:o + stride])
        name = rec[:18].split(b'\0')[0].decode('ascii', 'replace').strip()
        if name != want:
            sys.exit('%s %d is "%s" on this disc, expected %s: not MoA-US disc 1 v1.0?' % (kind, src, name, want))
        if spec_of is not None:
            name = spec_name(name)
            rec[:18] = name.encode('ascii').ljust(18, b'\0')
            price = struct.unpack_from('<I', rec, 0x24)[0]
            price = int(round(price * (1.2 if verdict > 0 else 0.8 if verdict < 0 else 1.0) / 100.0)) * 100
            struct.pack_into('<I', rec, 0x24, price)
        tag = '%s%02d' % (kind, pid)
        put('rec-%s.bin' % tag, bytes(rec))
        words = ['part', kind, str(pid), str(own0 + pid), str(stock_for(kind, pid, spec_of)), 'rec=rec-%s.bin' % tag]
        if kind == 'arms' and src >= 12:
            d = MOA_WARMS_DETAIL - MOA_BASE + 24 * (src - 12)
            put('det-%s.bin' % tag, menu[d:d + 24])
            words.append('detail=det-%s.bin' % tag)
        if kind == 'back':
            d = MOA_BACK_DETAIL - MOA_BASE + 24 * src
            put('det-%s.bin' % tag, menu[d:d + 24])
            words.append('detail=det-%s.bin' % tag)
        if spec_of is not None:
            words.append('spec=%d' % spec_of)
        lines.append(' '.join(words) + '  # ' + name)

        # garage / shop model
        m = entry(a.disc, os.path.join('MS', 'MENU_TMD'), tmd_moa + src)
        if m:
            put('tmd-%s.bin' % tag, m)
            lines.append('file 5 %d tmd-%s.bin' % (tmd_pp + pid, tag)); nfiles += 1
        else:
            print('note: %s has no garage model on this disc' % name)

        # textures: one per paint pattern for body parts, else one (back weapons: left and right)
        for arc in ((12, 13) if kind == 'back' else (tex_arc,)):
            for pat in range(16 if tex_count else 1):
                e_src = pat * tex_count + src if tex_count else src
                e_pp = pat * tex_count + pid if tex_count else pid
                tx = entry(a.disc, os.path.join('MS', TEX_DIR[arc]), e_src)
                if not tx:
                    continue
                fn = 'tex-%s-a%02d-%02d.bin' % (tag, arc, pat)
                put(fn, tx)
                lines.append('file %d %d %s' % (arc, e_pp, fn)); nfiles += 1

        # fight models (MoA-only parts; a MoA copy fights with the original's model): MoA's entry in MoA's body
        # file of the same number fits Phantasma's file (pa-archives.md §5)
        if pa and spec_of is None:
            pp_e, moa_e = pa[0] + pid, pa[1] + src
            for s in range(72):
                d = entry(a.disc, os.path.join('P%d' % (s // 20), 'PA%02d' % s), moa_e)
                if not d:
                    continue
                fn = 'pa/PA%02d-e%03d.bin' % (s, pp_e)
                put(fn, d)
                lines.append('file 0 %d %s set=%d' % (pp_e, fn, s)); nfiles += 1

    for kind, pid, want in PARTS:
        emit(kind, pid, pid, want)
    nspec = 0
    if not a.no_moa_spec:
        for kind, orig, new, verdict, want in SPEC:
            emit(kind, new, moa_id(kind, orig), want, spec_of=orig, verdict=verdict)
            nspec += 1

    open(os.path.join(out, 'parts.txt'), 'w', newline='\n').write('\n'.join(lines) + '\n')
    print('wrote %s: %d MoA parts, %d MoA copies, %d files (stock: %s)' % (out, len(PARTS), nspec, nfiles, a.stock))


if __name__ == '__main__':
    main()
