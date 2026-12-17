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

Stock on a new game (--stock): "shop" (default) = 1 of each in the shop, like Phantasma's own parts. "moa" = as on
MoA's disc: only XXL-D0 is sold, the rest are prizes / hidden parts (stock 0). The mail pack's earned.txt
(tools/mail/moa_mail_pack.py) still takes its parts out of the shop either way.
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
}
TEX_DIR = {7: 'CORE_T', 8: 'LEG_T', 9: 'ARMS_T', 10: 'HEAD_T', 11: 'BST_T', 14: 'WEL_T', 16: 'COMP_T'}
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


def entry(disc, archive_dir, n):
    p = os.path.join(disc, 'unpacked', 'GG', archive_dir, '%03d.bin' % n)
    return open(p, 'rb').read() if os.path.isfile(p) else None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[1])
    ap.add_argument('--disc', required=True, help='unpacked MoA work pack folder (ma-disc)')
    ap.add_argument('--out', required=True, help='content folder; the pack goes into OUT/parts')
    ap.add_argument('--stock', choices=('shop', 'moa'), default='shop', help='new-game shop stock (see above)')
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

    for kind, pid, want in PARTS:
        own0, table, stride, tex_arc, tex_count, tmd_pp, tmd_moa, pa = KINDS[kind]
        o = table - MOA_BASE + stride * pid
        rec = menu[o:o + stride]
        name = rec[:18].split(b'\0')[0].decode('ascii', 'replace').strip()
        if name != want:
            sys.exit('%s %d is "%s" on this disc, expected %s: not MoA-US disc 1 v1.0?' % (kind, pid, name, want))
        tag = '%s%02d' % (kind, pid)
        put('rec-%s.bin' % tag, rec)
        index = own0 + pid
        if a.stock == 'moa':
            stock = menu[MOA_NEWGAME_STOCK - MOA_BASE + index]
        else:
            stock = 1
        words = ['part', kind, str(pid), str(index), str(stock), 'rec=rec-%s.bin' % tag]
        if kind == 'arms' and pid >= 12:
            d = MOA_WARMS_DETAIL - MOA_BASE + 24 * (pid - 12)
            put('det-%s.bin' % tag, menu[d:d + 24])
            words.append('detail=det-%s.bin' % tag)
        lines.append(' '.join(words) + '  # ' + name)

        # garage / shop model
        m = entry(a.disc, os.path.join('MS', 'MENU_TMD'), tmd_moa + pid)
        if m:
            put('tmd-%s.bin' % tag, m)
            lines.append('file 5 %d tmd-%s.bin' % (tmd_pp + pid, tag)); nfiles += 1
        else:
            print('note: %s has no garage model on this disc' % name)

        # textures: one per paint pattern for body parts, else one
        for pat in range(16 if tex_count else 1):
            e = pat * tex_count + pid if tex_count else pid
            t = entry(a.disc, os.path.join('MS', TEX_DIR[tex_arc]), e)
            if not t:
                continue
            fn = 'tex-%s-%02d.bin' % (tag, pat)
            put(fn, t)
            lines.append('file %d %d %s' % (tex_arc, e, fn)); nfiles += 1

        # fight models: MoA's entry in MoA's body file of the same number fits Phantasma's file (pa-archives.md §5)
        if pa:
            pp_e, moa_e = pa[0] + pid, pa[1] + pid
            for s in range(72):
                d = entry(a.disc, os.path.join('P%d' % (s // 20), 'PA%02d' % s), moa_e)
                if not d:
                    continue
                fn = 'pa/PA%02d-e%03d.bin' % (s, pp_e)
                put(fn, d)
                lines.append('file 0 %d %s set=%d' % (pp_e, fn, s)); nfiles += 1

    open(os.path.join(out, 'parts.txt'), 'w', newline='\n').write('\n'.join(lines) + '\n')
    print('wrote %s: %d parts, %d files (stock: %s)' % (out, len(PARTS), nfiles, a.stock))


if __name__ == '__main__':
    main()
