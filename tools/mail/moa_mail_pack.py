#!/usr/bin/env python3
"""Make the Master of Arena mail pack for ACG1PLUS (content/mail/) from the player's own MoA disc.

    python3 -I tools/mail/moa_mail_pack.py --disc WORK/ma-disc --out CONTENT [--with-part-gifts]

WORK/ma-disc = the unpacked MoA work pack (run ma-disc/tools/setup.py first). CONTENT = the game's content
folder (game/acg_mission_files.h says where the game looks; ACG1PLUS_CONTENT_DIR overrides). The pack lands in
CONTENT/mail/ and is game data: it stays on the player's PC and never goes in the repo.

What it writes (game/acg_mail.c reads it):
  mail.txt          "acg1plus-mail 2", then one line per MoA mail:
                    <slot> <group> <kind> <value> subject=<file> page=<file>... [picture=<file>]...
                    [gift_credits=N] [gift_part=I]
  moa-sNN.bin       the mail's subject, 32 bytes as on the disc (MIS.T 386 +0x40 + 32n)
  moa-pNNN.bin      one text page, 2,048 bytes = MIS.T entry NNN (387 ...)
  moa-iNNN.bin      one mail picture (a TIM, 12,288 bytes) = MIS.T entry NNN (407, 408)
  earned.txt        Phantasma owned-part indexes that must never be in the shop on a new game (earned parts)

Choices (mail-earned-parts-pp.md §4a, each easy to change):
  - MoA mail n goes to Phantasma mail slot 14 + n (group 1).
  - MoA's mails are all timed by its story chapter (kind 0). Phantasma's chapter means something else, so they
    get kind 4 = "MoA chapter": due once that many MoA missions are completed (the game never delivers kind 4;
    acg_mail.c does). MoA's own extra waits on arena rank (chapters 14-21) are not copied.
  - Pictures (MoA mails 3 and 9, "Arena Registration" and "Promotion") come along: Phantasma's mail screen still
    has MoA's picture code, and acg_mail.c feeds it our picture. Picture n goes with page n.
  - Gifts: MoA's chapter 5 and 14 results give 50,000 credits and a part each (missions.md "Mission results and
    chapters"). They ride on the two mails that arrive at that moment (Arena Registration, Promotion) as
    gift_credits. The parts (LS-1000W, WG-RF/E) are added only with --with-part-gifts, which needs the MoA parts
    pack (tools/parts/moa_parts_pack.py, puts LS-1000W in blade slot 4). WG-RF/E has no Phantasma slot yet
    (content-data.md §5), so chapter 14 gives credits only.
"""
import argparse, os, struct, sys

GROUP_MOA = 1
FIRST_SLOT = 14            # Phantasma uses mail slots 0 .. 13
KIND_MOA_CHAPTER = 4
MAIL_ENTRY = 386           # MoA MIS.T: trigger pairs, subjects, page records
PAGE_BASE = 387            # page record value n = MIS.T entry 387 + n

# Phantasma owned-part indexes (content-data.md §4b: head 0, FCS 108, blade 237; content-data.md §5 free slots)
PP_HD_HELM = 12            # head 12, found in MoA mission 2
PP_P_CV = 108 + 10         # FCS 10, found in MoA mission 12
PP_LS_1000W = 237 + 4      # blade 4, the chapter-5 gift
# WX-ED2 (found in MoA mission 8) has no Phantasma back slot chosen yet; WG-RF/E (chapter-14 gift) has no room.
EARNED = [(PP_HD_HELM, 'HD-HELM'), (PP_P_CV, 'P/CV'), (PP_LS_1000W, 'LS-1000W')]

GIFTS = {5: (50000, PP_LS_1000W), 14: (50000, None)}   # chapter -> (credits, part or None)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[1])
    ap.add_argument('--disc', required=True, help='unpacked MoA work pack folder (ma-disc)')
    ap.add_argument('--out', required=True, help='content folder; the pack goes into OUT/mail')
    ap.add_argument('--with-part-gifts', action='store_true', help='also give the gift parts (needs MoA parts in)')
    a = ap.parse_args()

    misdir = os.path.join(a.disc, 'unpacked', 'GG', 'MS', 'MIS')
    path = os.path.join(misdir, '%03d.bin' % MAIL_ENTRY)
    if not os.path.isfile(path):
        sys.exit('%s not found: run ma-disc/tools/setup.py first' % path)
    table = open(path, 'rb').read()
    if len(table) < 0x840:
        sys.exit('MIS.T %d is too short (%d bytes): not a MoA-US disc 1?' % (MAIL_ENTRY, len(table)))

    out = os.path.join(a.out, 'mail')
    os.makedirs(out, exist_ok=True)
    lines = ['acg1plus-mail 2', '# Master of Arena mail, made by tools/mail/moa_mail_pack.py from your own disc.',
             '# slot group kind value subject=FILE page=FILE... [picture=FILE]... [gift_credits=N] [gift_part=INDEX]']
    gifts_given = set()
    count = 0
    for n in range(32):
        kind, value = table[2 * n], table[2 * n + 1]
        if kind == 0xFF:
            continue
        if kind != 0:
            print('mail %d: kind %d, not a chapter mail; left out' % (n, kind))
            continue
        subject = table[0x40 + 32 * n:0x60 + 32 * n]
        rec = struct.unpack_from('<16h', table, 0x440 + 32 * n)
        pages = [p for p in rec[8:] if p >= 0]
        if not pages:
            continue
        sname = 'moa-s%02d.bin' % n
        open(os.path.join(out, sname), 'wb').write(subject)
        words = ['%d %d %d %d' % (FIRST_SLOT + n, GROUP_MOA, KIND_MOA_CHAPTER, value), 'subject=' + sname]
        for p in pages:
            entry = PAGE_BASE + p
            src = os.path.join(misdir, '%03d.bin' % entry)
            data = open(src, 'rb').read()
            if len(data) > 2048:
                sys.exit('MIS.T %d is %d bytes; a text page must fit 2,048' % (entry, len(data)))
            pname = 'moa-p%03d.bin' % entry
            open(os.path.join(out, pname), 'wb').write(data)
            words.append('page=' + pname)
        picts = list(rec[:8])
        while picts and picts[-1] < 0:
            picts.pop()
        if any(p < 0 for p in picts):
            sys.exit('mail %d: a picture after a page with none (%r); acg_mail.c pairs them in order' % (n, rec[:8]))
        for p in picts:
            entry = PAGE_BASE + p
            data = open(os.path.join(misdir, '%03d.bin' % entry), 'rb').read()
            if len(data) > 20480 or data[:1] != b'\x10':
                sys.exit('MIS.T %d: not a TIM picture of at most 20,480 bytes' % entry)
            iname = 'moa-i%03d.bin' % entry
            open(os.path.join(out, iname), 'wb').write(data)
            words.append('picture=' + iname)
        if value in GIFTS and value not in gifts_given:
            credits, part = GIFTS[value]
            gifts_given.add(value)
            words.append('gift_credits=%d' % credits)
            if part is not None and a.with_part_gifts:
                words.append('gift_part=%d' % part)
        lines.append(' '.join(words))
        count += 1
    open(os.path.join(out, 'mail.txt'), 'w', newline='\n').write('\n'.join(lines) + '\n')

    earned = ['acg1plus-earned 1', '# Phantasma owned-part index, then the part. Stock 0 on a new game.']
    earned += ['%d %s' % (i, name) for i, name in EARNED]
    open(os.path.join(out, 'earned.txt'), 'w', newline='\n').write('\n'.join(earned) + '\n')
    print('%d MoA mails written to %s' % (count, out))


if __name__ == '__main__':
    main()
