#!/usr/bin/env python3
"""Make the Master of Arena arena pack for ACG1PLUS (content/moa-arena/) from the player's own discs.

    python3 -I tools/arenaimport/moa_arena_pack.py --moa WORK/ma-disc --pp WORK/pp-disc --out CONTENT

WORK/ma-disc and WORK/pp-disc = the unpacked MoA and Phantasma work packs (run each */tools/setup.py first).
CONTENT = the game's content folder (game/acg_mission_files.h says where the game looks; ACG1PLUS_CONTENT_DIR
overrides). Everything lands in CONTENT/moa-arena/ and is game data: it stays on the player's PC and never goes
in the repo. game/acg_moa_arena.c reads it.

It writes MoA's main arena (49 Ravens, the same count as Phantasma's ladder) into CONTENT/moa-arena/ and each of
MoA's eight Ex Arenas (Humanoid, Four Legs, Reverse, Caterpillar, Champion, Guest, FromSoft, Master: 9 to 30
Ravens) into CONTENT/moa-arena/ex1 .. ex8/, the same files in each (--main-only leaves the Ex Arenas out). An
arena's last slot on the disc is the player's own, so an arena of N slots has N - 1 Ravens; arena.txt says so in
a "ravens" line and gives the header word in a "label" line. Lines past the last Raven are empty.

What it writes per arena:
  arena.txt    "acg1plus-moa-arena 1", then the file list and one "prize <opponent> <owned index>" line per
               part prize. Comments say what was changed and why.
  names.bin    4,096 bytes: 50 name pairs of 24 bytes (pilot, AC), '>'-ended as Phantasma's MENU_TIM 482 is.
  rewards.bin  400 bytes: 50 x 8 (u32 money, u16 prize = 0xFFFF, u16 0xFFFF). Money is MoA's. Part prizes are
               not in here: Phantasma's prize screen only knows its own 9 parts and their pictures, so the game
               pays the money and acg_moa_arena.c gives the part (prize lines in arena.txt).
  builds.bin   3,200 bytes: 50 x 64-byte builds (content-data.md section 3), MoA part numbers turned into
               Phantasma's (below).
  ai.bin       2,940 bytes: 49 x 60-byte Phantasma AI records (ai.md section 3), see "AI" below.
  text.bin     16,000 bytes: 100 x 160. The opponent panel's texts, '>'-ended as Phantasma's are: 0-49 = the
               Raven's description (MoA MENU_TIM 140 + n; 49 = the top Raven's text once beaten), 50-99 = the
               player's own text by ladder line (290 + line).
  emblems.bin  105,600 bytes: 50 x 2,112, the Ravens' emblems (MoA MENU_TIM 190 + n), as the disc has them.
  portraits.bin 795,200 bytes: 50 x 15,904, the pilot portraits (240 + n; 49 = the player's), as the disc has them.
               Both games draw these pictures at the same place on the screen and in the same form (emblem
               16-colour 64 x 64, portrait 256-colour 120 x 128), so nothing is converted. A picture of another
               form is left out (all zeros) and the game shows Phantasma's for that line.

Part numbers (content-data.md 1a): matched by part name between the two discs' part tables, so MoA's shifted
back-weapon numbers come out right on their own. A part Phantasma doesn't have yet (MoA-only: HD-12-RADAR,
WG-HG770, WR-RS7 ...) gets a stand-in: the Phantasma part of the same kind (same type text; for arms, weapon arms
only for weapon arms; for legs, the same leg class) closest in weight and price. arena.txt lists every stand-in.
When MoA's parts are added to the game, rerun with --keep-moa-only to keep MoA's numbers (not before: the game
would load DUMMY parts). Option bits: by name too; MoA's SP-DEtq and SP-ABS_Re have no Phantasma part and drop.

AI: Phantasma's AI record is 60 bytes, MoA's 36 (ai.md section 3). The fields both games share are copied
from MoA (Human PLUS level, the three desires, re-roll, spreads, +8, blade lunge and its gate, the two u16 at
MoA +0x10 / +0x12, tracking = MoA +0x0B, reaction delay = MoA +0x0C). Phantasma's behaviour tuning has no
MoA twin field by field, so it comes from Phantasma's own record for the same ladder place (record n for MoA
opponent n), read from the player's FDAT 205. MoA-only fields (fire chance, shot dodge, desperation) have no
place in Phantasma's AI and are left out.
"""
import argparse, os, struct, sys

PP_MENU_BASE = 0x800490D0      # Phantasma FDAT 201 (menu) and 205 (arena engine) load address
MOA_MENU_BASE = 0x80050DD8     # MoA FDAT 206 (menu)
PP_AI_TABLE = 0x8008E498       # FDAT 205: 49 x 60-byte AI records
MOA_COUNTS = 0x800D5A08        # MoA menu: rankers per arena (9 bytes)
MOA_STARTS = 0x800D5A14        # MoA menu: first ranker number per arena
MOA_PRIZE_INDEX = 0x800D5C9C   # MoA menu: prize id -> owned index (23 bytes)

# category: (PP table, MoA table, stride, PP count, MoA count) -- content-data.md section 1
TABLES = {
    'head': (0x800B64FC, 0x800CE690, 60, 18, 18), 'core': (0x800B6934, 0x800CEAC8, 56, 11, 11),
    'legs': (0x800B6B9C, 0x800CED30, 72, 40, 40), 'arms': (0x800B76DC, 0x800CF870, 52, 24, 24),
    'hand': (0x800B7BBC, 0x800CFD50, 44, 21, 26), 'back': (0x800B7F58, 0x800D01C8, 52, 59, 60),
    'blade': (0x800B8B54, 0x800D0DF8, 52, 9, 6), 'booster': (0x800B8D28, 0x800D0F30, 48, 14, 14),
    'fcs': (0x800B8FC8, 0x800D11D0, 96, 16, 16), 'gen': (0x800B95C8, 0x800D17D0, 48, 15, 15),
    'opt': (0x800B9898, 0x800D1AA0, 44, 19, 13),
}
# owned-parts index bases, in owned-table order (content-data.md 4b; arena-prizes.md for MoA)
PP_OWNED = [('head', 0), ('core', 18), ('arms', 29), ('legs', 53), ('gen', 93), ('fcs', 108), ('opt', 124),
            ('booster', 143), ('back', 157), ('hand', 216), ('blade', 237)]
MOA_OWNED = [('head', 0), ('core', 18), ('arms', 29), ('legs', 53), ('gen', 93), ('fcs', 108), ('opt', 124),
             ('booster', 143), ('back', 157), ('hand', 217), ('blade', 243)]
# build record byte -> category (content-data.md section 3)
BUILD_SLOTS = [(0, 'core'), (1, 'head'), (2, 'arms'), (3, 'legs'), (4, 'hand'), (5, 'blade'), (6, 'back'),
               (7, 'back'), (8, 'fcs'), (9, 'gen'), (12, 'booster')]
OPPONENTS = 49                 # Phantasma's ladder: 49 opponents + the player = 50 lines
# The arena screen's header word (11 letters at most) per MoA arena: 0 = main, 1-8 = the Ex Arenas
LEG_RULES = {1: 'H', 2: 'F', 3: 'R', 4: 'C'}     # Ex Arenas 1-4: humanoid, four legs, reverse joint, caterpillar
LABELS = ['MoA ARENA', 'HUMANOID', 'FOUR LEGS', 'REVERSE', 'CATERPILLAR', 'CHAMPION', 'GUEST', 'FROMSOFT', 'MASTER']


class Parts:
    def __init__(self, data, base, which):
        self.recs = {}
        for cat, t in TABLES.items():
            addr, stride, count = (t[0], t[2], t[3]) if which == 'pp' else (t[1], t[2], t[4])
            o = addr - base
            self.recs[cat] = [data[o + stride * i:o + stride * (i + 1)] for i in range(count)]

    def name(self, cat, i):
        return self.recs[cat][i][:18].split(b'\0')[0].strip()

    def kind(self, cat, i):
        return self.recs[cat][i][18:36].split(b'\0')[0].strip()

    def u16(self, cat, i, off):
        return struct.unpack_from('<H', self.recs[cat][i], off)[0]

    def price(self, cat, i):
        return struct.unpack_from('<I', self.recs[cat][i], 0x24)[0]

    def real(self, cat, i):
        n = self.name(cat, i)
        return n and not n.startswith(b'DUMMY')


def leg_class(parts, i):
    # +0x3E: 51 two-legged, 64 four legs / caterpillars; +0x42: can fit a booster (0 on caterpillars)
    return (parts.u16('legs', i, 0x3E), parts.u16('legs', i, 0x42), parts.kind('legs', i))


class Converter:
    def __init__(self, pp, moa, keep_moa_only):
        self.pp, self.moa, self.keep = pp, moa, keep_moa_only
        self.notes = []
        self.cache = {}

    def part(self, cat, m):
        """MoA part number -> Phantasma part number (255 stays 255)."""
        if m == 255:
            return 255
        key = (cat, m)
        if key in self.cache:
            return self.cache[key]
        if m >= len(self.moa.recs[cat]):
            self.notes.append('%s %d: not a MoA part number, left empty' % (cat, m))
            self.cache[key] = 255
            return 255
        name = self.moa.name(cat, m)
        for i in range(len(self.pp.recs[cat])):
            if self.pp.name(cat, i) == name:
                self.cache[key] = i
                return i
        if self.keep:
            self.cache[key] = m
            return m
        self.cache[key] = sub = self.stand_in(cat, m)
        self.notes.append('stand-in: %s %s (MoA %d) -> %s (Phantasma %d)' % (
            cat, name.decode('latin-1'), m, self.pp.name(cat, sub).decode('latin-1'), sub))
        return sub

    def stand_in(self, cat, m):
        cands = [i for i in range(len(self.pp.recs[cat])) if self.pp.real(cat, i)]
        if cat == 'hand':
            cands = [i for i in cands if i != 0]                  # 0 = NO WEAPON
        if cat == 'arms':
            cands = [i for i in cands if (i >= 12) == (m >= 12)]  # weapon arms only for weapon arms
        if cat == 'legs':
            same = [i for i in cands if leg_class(self.pp, i) == leg_class(self.moa, m)]
            cands = same or cands
        same_kind = [i for i in cands if self.pp.kind(cat, i) == self.moa.kind(cat, m)]
        cands = same_kind or cands
        w, p = self.moa.u16(cat, m, 0x28), self.moa.price(cat, m)
        return min(cands, key=lambda i: (abs(self.pp.u16(cat, i, 0x28) - w) / max(w, 1)
                                         + abs(self.pp.price(cat, i) - p) / max(p, 1), i))

    def options(self, mask):
        out = 0
        for bit in range(16):
            if not mask & (1 << bit):
                continue
            if bit >= len(self.moa.recs['opt']):
                continue
            name = self.moa.name('opt', bit)
            hit = [i for i in range(len(self.pp.recs['opt'])) if self.pp.name('opt', i) == name]
            if hit:
                out |= 1 << hit[0]
            elif ('opt', bit) not in self.cache:
                self.cache[('opt', bit)] = None
                self.notes.append('option %s (MoA bit %d): no Phantasma part, dropped' % (name.decode('latin-1'), bit))
        return out

    def build(self, rec):
        if all(b == 0 for b in rec[:16]):
            return bytes(rec)
        r = bytearray(rec)
        for off, cat in BUILD_SLOTS:
            r[off] = self.part(cat, rec[off])
        struct.pack_into('<H', r, 10, self.options(struct.unpack_from('<H', rec, 10)[0]))
        return bytes(r)

    def owned_index(self, moa_index):
        """MoA owned-table index -> Phantasma owned index, or None when Phantasma has no such part."""
        cat, base = max(((c, b) for c, b in MOA_OWNED if b <= moa_index), key=lambda cb: cb[1])
        m = moa_index - base
        if cat == 'opt' and m >= len(self.moa.recs['opt']):
            return None, '%s %d' % (cat, m)
        name = self.moa.name(cat, m)
        hit = [i for i in range(len(self.pp.recs[cat])) if self.pp.name(cat, i) == name]
        label = name.decode('latin-1')
        if not hit:
            return None, label
        return dict(PP_OWNED)[cat] + hit[0], label


def pp_names(raw, count):
    """MoA name pairs (24 bytes, 0-ended) -> Phantasma's ('>'-ended); slots past `count` become '>'."""
    out = bytearray(4096)
    for slot in range(100):
        if slot // 2 < count:
            name = raw[24 * slot:24 * slot + 24].split(b'\0')[0][:22]
        else:
            name = b''
        if name in (b'>',):
            name = b''
        out[24 * slot:24 * slot + len(name) + 1] = name + b'>'
    return bytes(out)


TEXT_SLOT, EMBLEM_BYTES, PORTRAIT_BYTES = 160, 2112, 15904
EMBLEM_HEAD = (0, 336, 240, 16, 1, 960, 0, 16, 64)        # depth, colour row x y w h, picture x y w h (16-bit words)
PORTRAIT_HEAD = (1, 0, 511, 256, 1, 960, 64, 60, 128)


def panel_text(raw):
    """One description: MoA's ends in 0, Phantasma's in '>' (then the line end and ^Z the disc file has)."""
    text = raw.split(b'\0')[0].split(b'\x1a')[0].rstrip(b'\r\n >')
    out = text + b'>\r\n\x1a'
    return out.ljust(TEXT_SLOT, b'\0') if text and len(out) < TEXT_SLOT else None


def panel_tim(raw, size, head):
    """A panel picture exactly as Phantasma's own are laid out, or None."""
    if len(raw) < size or raw[:4] != b'\x10\0\0\0' or not struct.unpack_from('<I', raw, 4)[0] & 8:
        return None
    depth = struct.unpack_from('<I', raw, 4)[0] & 7
    clut_len, cx, cy, cw, ch = struct.unpack_from('<IHHHH', raw, 8)
    if 8 + clut_len + 12 > len(raw):
        return None
    img_len, x, y, w, h = struct.unpack_from('<IHHHH', raw, 8 + clut_len)
    if (depth, cx, cy, cw, ch, x, y, w, h) != head or 8 + clut_len + img_len != size:
        return None
    return raw[:size]


def ai_record(moa, template):
    r = bytearray(template)
    r[0x00:0x0B] = moa[0x00:0x0B]            # Human PLUS, desires, re-roll, spreads, +8, blade, gate
    r[0x0C:0x0E] = moa[0x10:0x12]            # u16 (1000 / 1500)
    r[0x0E:0x10] = moa[0x12:0x14]            # u16 (5000 / 6000)
    r[0x10] = moa[0x0B]                       # tracking skill
    r[0x11] = moa[0x0C]                       # reaction delay (frames)
    return bytes(r)


def read(path, what):
    if not os.path.isfile(path):
        sys.exit('%s not found (%s): run the work pack tools/setup.py first' % (path, what))
    return open(path, 'rb').read()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[1])
    ap.add_argument('--moa', required=True, help='unpacked MoA work pack folder (ma-disc)')
    ap.add_argument('--pp', required=True, help='unpacked Phantasma work pack folder (pp-disc)')
    ap.add_argument('--out', required=True, help='content folder; the pack goes into OUT/moa-arena')
    ap.add_argument('--keep-moa-only', action='store_true',
                    help="keep MoA's numbers for parts Phantasma lacks (only once MoA's parts are in the game)")
    ap.add_argument('--main-only', action='store_true', help="only MoA's main arena, no Ex Arenas")
    a = ap.parse_args()

    moa_menu = read(os.path.join(a.moa, 'FDAT-206-menu.bin'), 'MoA menu module')
    pp_menu = read(os.path.join(a.pp, 'unpacked', 'GG', 'COM', 'FDAT', '201.bin'), 'Phantasma menu module')
    pp_arena = read(os.path.join(a.pp, 'unpacked', 'GG', 'COM', 'FDAT', '205.bin'), 'Phantasma arena engine')
    menu_tim = os.path.join(a.moa, 'unpacked', 'GG', 'MS', 'MENU_TIM')
    if len(moa_menu) != 618496 or len(pp_menu) != 548864:
        sys.exit('menu module sizes are not MoA-US 1.0 / Phantasma USA: another disc version?')

    counts = moa_menu[MOA_COUNTS - MOA_MENU_BASE:MOA_COUNTS - MOA_MENU_BASE + 9]
    starts = moa_menu[MOA_STARTS - MOA_MENU_BASE:MOA_STARTS - MOA_MENU_BASE + 9]
    pp = Parts(pp_menu, PP_MENU_BASE, 'pp')
    moa = Parts(moa_menu, MOA_MENU_BASE, 'moa')
    pp_ai = pp_arena[PP_AI_TABLE - PP_MENU_BASE:PP_AI_TABLE - PP_MENU_BASE + 60 * OPPONENTS]
    prize_table = moa_menu[MOA_PRIZE_INDEX - MOA_MENU_BASE:MOA_PRIZE_INDEX - MOA_MENU_BASE + 23]
    for arena in range(9):
        if arena and a.main_only:
            break
        pack_arena(a, arena, counts, starts, menu_tim, pp, moa, pp_ai, prize_table)


def pack_arena(a, arena, counts, starts, menu_tim, pp, moa, pp_ai, prize_table):
    """One MoA arena -> OUT/moa-arena (main arena) or OUT/moa-arena/ex<arena> (Ex Arenas 1-8)."""
    count = counts[arena]
    block = 140 + 4 * starts[arena] + 4 * arena       # arena-prizes.md / content-data.md section 4
    tail = block + 4 * count                          # builds, names, rewards, AI records
    builds_raw = read(os.path.join(menu_tim, '%03d.bin' % tail), 'MoA builds')
    names_raw = read(os.path.join(menu_tim, '%03d.bin' % (tail + 1)), 'MoA names')
    rewards_raw = read(os.path.join(menu_tim, '%03d.bin' % (tail + 2)), 'MoA rewards')
    ai_raw = read(os.path.join(menu_tim, '%03d.bin' % (tail + 3)), 'MoA AI records')

    # Every MoA arena keeps its last slot for the player (empty emblem, the player's portrait, and as text the
    # top Raven's "beaten" text), so an arena of `count` slots has count - 1 Ravens: 49 in the main arena
    # (exactly Phantasma's ladder), 9 / 15 / 30 / 19 in the Ex Arenas. Some Ex Arenas name that slot
    # ("Bipedman 10", "MagMan 31"): a place holder for the player's line, not an opponent.
    ravens = count - 1
    named = [n for n in range(ravens) if names_raw[48 * n:48 * n + 24].split(b'\0')[0] not in (b'', b'>')]
    if not 1 <= ravens <= OPPONENTS or named != list(range(ravens)) or (arena == 0 and ravens != OPPONENTS):
        sys.exit('MoA arena %d: %d slots, %d named Ravens; not MoA-US disc 1?' % (arena, count, len(named)))

    conv = Converter(pp, moa, a.keep_moa_only)

    builds = bytearray(50 * 64)
    for n in range(ravens):
        builds[64 * n:64 * n + 64] = conv.build(builds_raw[64 * n:64 * n + 64])

    rewards = bytearray()
    prizes = []
    for n in range(50):
        money, prize, _ = struct.unpack_from('<IHH', rewards_raw, 8 * n) if n < count else (0, 0xFFFF, 0)
        if n >= ravens:
            money, prize = 0, 0xFFFF
        rewards += struct.pack('<IHH', money, 0xFFFF, 0xFFFF)
        if prize != 0xFFFF and prize < len(prize_table):
            idx, label = conv.owned_index(prize_table[prize])
            if idx is None:
                conv.notes.append('prize of opponent %d (%s): Phantasma has no such part yet, money only' % (n, label))
            else:
                prizes.append((n, idx, label))

    # Behaviour tuning comes from Phantasma's record of the same strength: the arena's Ravens spread over
    # Phantasma's 49 (top to top, last to last), so a 9-Raven Ex Arena isn't tuned like Phantasma's top 9 only.
    def template(n):
        t = n if ravens == OPPONENTS else round(n * (OPPONENTS - 1) / max(ravens - 1, 1))
        return pp_ai[60 * t:60 * t + 60]
    ai = b''.join(ai_record(ai_raw[36 * n:36 * n + 36], template(n)) if n < ravens else pp_ai[60 * n:60 * n + 60]
                  for n in range(OPPONENTS))

    # The opponent panel: descriptions, emblems, portraits (4 groups of `count` entries from the block start).
    def entry(i):
        path = os.path.join(menu_tim, '%03d.bin' % i)
        return open(path, 'rb').read() if os.path.isfile(path) else b''
    text, emblems, portraits = bytearray(), bytearray(), bytearray()
    missing = []
    # Phantasma's slot 49 of the descriptions / portraits is the special one (top Raven beaten / the player's
    # portrait): MoA's is the arena's last slot. Lines past the arena's own stay empty (never shown).
    def src(k):
        return k if k < ravens else count - 1 if k == 49 else None
    for k in range(50):
        t = panel_text(entry(block + src(k))) if src(k) is not None else None
        if t is None and src(k) is not None:
            missing.append('text %d' % k)
        text += t or bytes(TEXT_SLOT)
    for k in range(50):
        t = panel_text(entry(block + 3 * count + k)) if k < count else None
        if t is None and k < count:
            missing.append('text %d' % (50 + k))
        text += t or bytes(TEXT_SLOT)
    for k in range(50):
        j = src(k)
        e = panel_tim(entry(block + count + j), EMBLEM_BYTES, EMBLEM_HEAD) if j is not None else None
        p = panel_tim(entry(block + 2 * count + j), PORTRAIT_BYTES, PORTRAIT_HEAD) if j is not None else None
        if e is None and k < ravens:
            missing.append('emblem %d' % k)
        if p is None and j is not None:
            missing.append('portrait %d' % k)
        emblems += e or bytes(EMBLEM_BYTES)
        portraits += p or bytes(PORTRAIT_BYTES)
    if missing:
        conv.notes.append("panel: Phantasma's own is shown for: " + ', '.join(missing))

    out = os.path.join(a.out, 'moa-arena', 'ex%d' % arena) if arena else os.path.join(a.out, 'moa-arena')
    os.makedirs(out, exist_ok=True)
    files = {'names.bin': pp_names(names_raw, ravens), 'rewards.bin': bytes(rewards),
             'builds.bin': bytes(builds), 'ai.bin': ai, 'text.bin': bytes(text), 'emblems.bin': bytes(emblems),
             'portraits.bin': bytes(portraits)}
    for name, data in files.items():
        open(os.path.join(out, name), 'wb').write(data)
    lines = ['acg1plus-moa-arena 1',
             "# Master of Arena's main arena for Phantasma's arena screen, made by tools/arenaimport/moa_arena_pack.py",
             '# from your own discs. File lines: file <name> <bytes>. Prize lines: prize <opponent 0-48> <owned index>.']
    lines += ['ravens %d' % ravens, 'label %s' % LABELS[arena]]
    if arena in LEG_RULES:                            # MoA: only ACs on that kind of legs may enter
        lines.append('legs %s' % LEG_RULES[arena])
    lines += ['file %s %d' % (name, len(data)) for name, data in files.items()]
    lines += ['prize %d %d  # %s' % (n, idx, label) for n, idx, label in prizes]
    lines += ['# ' + note for note in conv.notes]
    open(os.path.join(out, 'arena.txt'), 'w', newline='\n').write('\n'.join(lines) + '\n')
    print('MoA arena %d (%s): %d Ravens, %d part prizes, %d notes -> %s' % (
        arena, LABELS[arena], ravens, len(prizes), len(conv.notes), out))
    for note in conv.notes:
        print('  ' + note)


if __name__ == '__main__':
    main()
