"""Turn one Master of Arena (MoA-US) mission code file (FDAT 5n, linked at 0x800A0DD0) into a file Phantasma's
missions engine can run (loaded at 0x80097A38). Runs on the player's PC from their own discs; the result is game
code and never goes on GitHub (docs/no-game-code.md).

Same idea as tools/ac1import/mission_code.py (whose walk and address-site finder it reuses), plus the part AC1
didn't need: MoA's mission object is 376 bytes and Phantasma's 368, so every load / store through an object
pointer at a field that moved gets Phantasma's offset (docs/research/mapping/missions-import-pp.md §1b, §7d).
What it changes:
  - every address inside the file moves by -0x9398 (calls, jumps, lui/lo pairs, pointer words in data)
  - every call into MoA's engine or boot program goes to the Phantasma twin (docs/research/xdisc/functions.tsv,
    plus CHECKED_LOW below); MoA-only routines get our own small replacement appended to the file (MOA_ONLY)
  - every engine data address goes to the Phantasma address (record arrays, player blocks, globals, runs)
  - object fields: offsets from struct-ac-object.tsv, decided per site by moa_mission_types.py (+ its HAND table)
The checker refuses to write a file while anything is undecided and lists what stopped it.
"""
import collections
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(TOOLS, 'ac1import'))
sys.path.insert(0, os.path.join(TOOLS, 'mapping', 'missions'))
import mission_code as C          # noqa: E402  walk, sites, Image (base-agnostic)
import moa_mission_refs as R      # noqa: E402  MoA -> PP tables
import moa_mission_types as TY    # noqa: E402  which record each load / store goes through

MOA_BASE, PP_BASE = R.MOA_BASE, R.PP_BASE
DELTA = PP_BASE - MOA_BASE
PP_ROOM = 55296
Undecided = C.Undecided

# Low-confidence routine pairs read side by side (each with the reason). Only these low pairs are accepted.
CHECKED_LOW = {
    0x8008D914: (0x800852EC, 'effect spawner (kind = a3, entry of the 48-byte table MoA 0x800988D4 = PP 0x8008F4DC). '
                 'Kinds 0-18: the tables are byte-identical and the code is the same; MoA adds kind 19 (table entry '
                 'and an extra branch). m0 passes a byte from its event records; kind 19 there is not ruled out yet'),
    0x8009105C: (0x80088760, 'start sequence ("combat system engaged"): same code with addresses moved; MoA adds '
                             'one branch that shows line 152 instead of 151 when the mission number is 40 (MoA\'s '
                             'arena test), never true for engine numbers 20-39'),
    0x80053320: (0x8004B80C, 'play a sound effect (a0 sound id, a1 position or 0, a2 / a3 volumes, 5th word added to '
                 "the table's priority). Read side by side 2026-12-17: the arguments mean the same on both engines and "
                 'reach the same three engine calls in the same order; the twin only keeps them in other saved '
                 'registers (id s3 / fp, a2 s7 / s6, a3 fp / s7), which is what made it look reordered. MoA adds a '
                 'once-per-tick bit set (the same sound id is not started twice in one tick); Phantasma starts it '
                 "again. Sound ids are MoA's, carried by the common file"),
    0x800730A4: (0x8006B334, 'mission shot hit test (m2 0x800A2B64, m12 0x800A3D58: a0 = a1 = the shot object, '
                             'a2 = its move, a3 = hit record). The first two checks are the same on both engines '
                             '(MoA 0x800791A8 = PP 0x80071348 same, 0x8007A310 = 0x800724B4 values) and store '
                             'hit record +6 = 1 the same way. MoA adds a third check, MoA-only 0x8008E3C0: the shot '
                             'can also hit flagged effect records (256 x 228 bytes at 0x801EAA64, flag +0x11 bit 0). '
                             'Callers only test the result for zero, so the stand-in is: shots don\'t hit those '
                             'effect records'),
    0x80073154: (0x8006B3B8, 'hit test along a line (m5 0x800A523C, m8 0x800A3348, m10 0x800A4CC8: a0 object, a1 its '
                             'position, a2 end point, a3 width). Same shape as 0x800730A4 above: the first two checks '
                             'pair (MoA 0x80078FE4 = PP 0x80071184, 0x8007A20C = 0x800723B0, 5th word 0 on both); '
                             'MoA adds a third, MoA-only 0x8008E2BC (flagged effect records). The callers keep the '
                             'result only when it is an address inside the object pool, so the stand-in is: those '
                             'effect records are not hit'),
    0x8008FA6C: (0x80086C50, 'start a flying effect / shot of the 36-byte kind table (MoA 0x800981C8 = PP 0x8008EE20; '
                             'a0-a3, then speed, kind, an unused word, a matrix, a 9th word). Read side by side '
                             '2026-12-17: same code with addresses moved and the record fields 4 bytes down '
                             '(fx_field), except (1) MoA kinds 11 / 12 take the kind 6 / 7 branch with a longer '
                             'table copy, and Phantasma has no kinds past 9 (table rows 0-9 are byte-identical, '
                             'row 10 on is MoA-only); (2) MoA hands the 9th word to 0x8008BCA0 as a3 where '
                             'Phantasma passes 0 to its twin 0x8008370C. So a call is the same on both engines '
                             'when its kind is a constant 0-9 and its 9th word is 0: checked per call below '
                             '(FA6C_CALL), anything else is refused'),
}

# Engine routines only MoA has. Each call goes to a small routine of our own appended to the converted file
# (MOA_ONLY_CODE below builds them; written fresh from what the MoA routine does, not copied).
MOA_ONLY = {
    0x8007B354: 'AP level 0..5 of an object: (a1 * 256) / object max AP (u16 at MoA object +0x16C, set from the '
                'placement record at spawn; Phantasma keeps it at +0x164), below 0 -> 0, above 5 -> 5',
    0x8005CCF0: "start a VRAM texture scroll (a0 x, a1 y, a2 w, a3 h, then speed, a byte, kind): Phantasma has the same "
                "8-slot scroll table and per-tick runner (MoA 0x8005CCB8 / PP 0x8005506C same; runners MoA 0x8005CDAC / "
                "PP 0x8005521C read the slot the same way for kind 1) but its own starter PP 0x800550A4 takes "
                "(x, y, speed, byte, kind, width, height) and sizes the width per kind (kind 1 / 4, kind 3 / 2, kind 2 "
                "as is). Our routine passes the width scaled back so the slot ends up as MoA's. MoA's starter also "
                "copies the strip next to itself in VRAM, Phantasma's reads it into a buffer once instead",
}
PP_SCROLL_START = 0x800550A4

# tiny MIPS encoder for our own routines
_R = {r: i for i, r in enumerate('zero at v0 v1 a0 a1 a2 a3 t0 t1 t2 t3 t4 t5 t6 t7 s0 s1 s2 s3 s4 s5 s6 s7 t8 t9 '
                                 'k0 k1 gp sp fp ra'.split())}


def _i(op, rs, rt, imm):
    return (op << 26) | (_R[rs] << 21) | (_R[rt] << 16) | (imm & 0xFFFF)


def _r(fn, rs='zero', rt='zero', rd='zero', sa=0):
    return (_R[rs] << 21) | (_R[rt] << 16) | (_R[rd] << 11) | (sa << 6) | fn


def moa_only_code(at, which, obj_field):
    """our routine standing in for MoA-only engine routine `which`, placed at PP address `at` (list of words)"""
    NOP = 0
    if which == 0x8007B354:
        maxap = obj_field(0x16C)
        return [
            _i(0x25, 'a0', 'v0', maxap),            # lhu  v0, max AP(a0)
            _r(0x00, rt='a1', rd='a1', sa=8),       # sll  a1, a1, 8
            _r(0x1A, 'a1', 'v0'),                   # div  a1, v0
            _r(0x12, rd='a1'),                      # mflo a1
            NOP,
            _i(0x01, 'a1', 'at', 3),               # bgez a1, +3 (REGIMM, rt 1 = bgez)
            _i(0x0A, 'a1', 'v0', 6),                # slti v0, a1, 6   (delay)
            _i(0x04, 'zero', 'zero', 4),            # b    out
            _r(0x21, 'zero', 'zero', 'a1'),         # move a1, zero    (delay)
            _i(0x05, 'v0', 'zero', 2),              # bnez v0, out
            NOP,
            _i(0x09, 'zero', 'a1', 5),              # li   a1, 5
            _r(0x08, 'ra'),                         # out: jr ra
            _r(0x21, 'a1', 'zero', 'v0'),           # move v0, a1      (delay)
        ]
    if which == 0x8005CCF0:
        return [
            _i(0x09, 'sp', 'sp', -0x28),            # addiu sp, sp, -0x28
            _i(0x2B, 'sp', 'ra', 0x24),             # sw   ra, 0x24(sp)
            _i(0x23, 'sp', 't0', 0x38),             # lw   t0, speed
            _i(0x23, 'sp', 't1', 0x3C),             # lw   t1, byte 3
            _i(0x23, 'sp', 't2', 0x40),             # lw   t2, kind
            _i(0x2B, 'sp', 'a3', 0x18),             # sw   a3, 0x18(sp)  height
            _i(0x2B, 'sp', 't2', 0x10),             # sw   t2, 0x10(sp)  kind
            _i(0x09, 'zero', 't3', 1),              # li   t3, 1
            _i(0x05, 't2', 't3', 3),                # bne  t2, t3, not1
            _r(0x21, 'a2', 'zero', 't4'),           # move t4, a2        (delay) kind 2: width as is
            _i(0x04, 'zero', 'zero', 5),            # b    put
            _r(0x00, rt='a2', rd='t4', sa=2),       # sll  t4, a2, 2     (delay) kind 1: width * 4
            _i(0x09, 'zero', 't3', 3),              # not1: li t3, 3
            _i(0x05, 't2', 't3', 2),                # bne  t2, t3, put
            NOP,
            _r(0x00, rt='a2', rd='t4', sa=1),       # sll  t4, a2, 1     kind 3: width * 2
            _i(0x2B, 'sp', 't4', 0x14),             # put: sw t4, 0x14(sp) width
            _r(0x21, 't0', 'zero', 'a2'),           # move a2, t0        speed
            (3 << 26) | ((PP_SCROLL_START >> 2) & 0x3FFFFFF),   # jal  PP starter
            _r(0x21, 't1', 'zero', 'a3'),           # move a3, t1        (delay) byte 3
            _i(0x23, 'sp', 'ra', 0x24),             # lw   ra, 0x24(sp)
            NOP,
            _r(0x08, 'ra'),                         # jr   ra
            _i(0x09, 'sp', 'sp', 0x28),             # addiu sp, sp, 0x28 (delay)
        ]
    raise KeyError(which)

# Cutscene calls whose cutscene changes the fight, so skipping them (SKIP_CALLS) isn't enough: the call goes to a
# routine of our own that does what the cutscene changed (mission-spec.md §3.8: an engine that skips a cutscene must
# still send the section commands it sends). (mission, call site): (routine, {address: new word}, why).
PP_SECTIONS = 0x801BC328        # map section records, 64 bytes (MoA 0x801CFAB0); +0x2C = the section's controller
CUTSCENE_STANDINS = {
    (1, 0x800A64B4): ('m1_intro', {0x800A64C0: 0},
                      'm1 intro (cutscene 0): the player starts on the lift (section 58) inside the hull, below the '
                      'sea line of the fail rule (y > 256). At its tick 360 the cutscene opens the hatch (section 57, '
                      'command 1) and raises the lift (58, command 0); the lift is up 120 ticks later when the '
                      'cutscene ends. Our routine sends both commands on the first call and returns 0 for 120 calls, '
                      'then 1: the "li v0, 1" before the intro byte is stored becomes a nop, so the intro byte (which '
                      'holds off the fail rule) is our return value and the hook calls us every tick until then. '
                      'While it waits it also marks the player inside the inner area boxes (player block +8 bits 1-2, '
                      'cleared by the engine every tick): the real cutscene holds the engine\'s out-of-area test, '
                      'and the player is still inside the hull'),
    (5, 0x800A43AC): ('m5_stalker_in', {},
                      'm5 film 0 ("Stalker comes in", a plain call when the mission state reaches 0xA0; listed with '
                      'moa_film_dump.py): at its tick 30 it sends section commands 182 / 1 and 183 / 1 (the two hatch '
                      'doors) and 181 / 0 (the lift Stalker, placement 5, stands on), and it shows radio line 99. Our '
                      'routine sends the three commands at once and returns; the line and the camera work are left '
                      'out. The code around the call needs nothing from the result'),
}


def standin_code(at, which):
    """our routine for a cutscene stand-in, placed at PP address `at`; its counter word is the last word"""
    NOP = 0
    if which == 'm1_intro':
        n_body = 48
        cnt = at + 4 * n_body
        hi, lo = ((cnt + 0x8000) >> 16) & 0xFFFF, cnt & 0xFFFF
        def section_cmd(sec, cmd):          # 10 words: dispatcher kind 10 for one section (MoA 0x80090B68 loop)
            rec = PP_SECTIONS + 64 * sec
            return [
                _i(0x0F, 'zero', 'a0', ((rec + 0x8000) >> 16) & 0xFFFF),   # lui  a0, hi(record)
                _i(0x09, 'a0', 'a0', rec & 0xFFFF),                       # addiu a0, a0, lo
                _i(0x23, 'a0', 'v1', 0x2C),                               # lw   v1, controller
                NOP,
                _i(0x04, 'v1', 'zero', 7),                                # beqz v1, next
                NOP,
                _i(0x23, 'v1', 'v0', 4),                                  # lw   v0, its command routine
                NOP,
                _i(0x04, 'v0', 'zero', 3),                                # beqz v0, next
                _i(0x0D, 'zero', 'a1', 0x8200 | cmd),                     # ori  a1, zero, 0x8200|cmd (delay)
            ], [
                _r(0x09, 'v0', rd='ra'),                                  # jalr v0
                _r(0x21, 'zero', 'zero', 'a2'),                           # move a2, zero (delay)
            ]
        pb = PLAYER_BLOCK[1] + 8 + 8        # MoA player block +8 (area box bits) = PP +0x10
        pb_hi, pb_lo = ((pb + 0x8000) >> 16) & 0xFFFF, pb & 0xFFFF
        a1, b1 = section_cmd(57, 1)
        a2, b2 = section_cmd(58, 0)
        body = [
            _i(0x09, 'sp', 'sp', -0x20),            # addiu sp, sp, -0x20
            _i(0x2B, 'sp', 'ra', 0x1C),             # sw   ra
            _i(0x0F, 'zero', 't9', hi),             # lui  t9, hi(counter)
            _i(0x23, 't9', 't0', lo),               # lw   t0, counter
            NOP,
            _i(0x05, 't0', 'zero', len(a1) + len(b1) + len(a2) + len(b2) + 1),   # bnez t0, counting
            NOP,
        ] + a1 + b1 + a2 + b2 + [
            _i(0x0F, 'zero', 't9', hi),             # counting: lui t9, hi(counter)
            _i(0x23, 't9', 't0', lo),               # lw   t0, counter
            NOP,
            _i(0x09, 't0', 't0', 1),                # addiu t0, t0, 1
            _i(0x2B, 't9', 't0', lo),               # sw   t0, counter
            _i(0x0A, 't0', 'v0', 121),              # slti v0, t0, 121
            _i(0x0E, 'v0', 'v0', 1),                # xori v0, v0, 1   (1 once the lift is up)
            _i(0x05, 'v0', 'zero', 5),              # bnez v0, done
            _i(0x0F, 'zero', 't1', pb_hi),          # lui  t1, hi(player block +8)   (delay, harmless)
            _i(0x25, 't1', 't2', pb_lo),            # lhu  t2, player block +8 (area box bits)
            NOP,
            _i(0x0D, 't2', 't2', 6),                # ori  t2, t2, 6: inside the inner boxes while the lift rises
            _i(0x29, 't1', 't2', pb_lo),            # sh   t2
            _i(0x23, 'sp', 'ra', 0x1C),             # done: lw ra
            NOP,
            _r(0x08, 'ra'),                         # jr   ra
            _i(0x09, 'sp', 'sp', 0x20),             # addiu sp, sp, 0x20 (delay)
        ]
        assert len(body) <= n_body, len(body)
        return body + [NOP] * (n_body - len(body)) + [0]
    if which == 'm5_stalker_in':
        def section_cmd(sec, cmd):          # as in m1_intro: dispatcher kind 10 for one section
            rec = PP_SECTIONS + 64 * sec
            return [
                _i(0x0F, 'zero', 'a0', ((rec + 0x8000) >> 16) & 0xFFFF),   # lui  a0, hi(record)
                _i(0x09, 'a0', 'a0', rec & 0xFFFF),                       # addiu a0, a0, lo
                _i(0x23, 'a0', 'v1', 0x2C),                               # lw   v1, controller
                NOP,
                _i(0x04, 'v1', 'zero', 7),                                # beqz v1, next
                NOP,
                _i(0x23, 'v1', 'v0', 4),                                  # lw   v0, its command routine
                NOP,
                _i(0x04, 'v0', 'zero', 3),                                # beqz v0, next
                _i(0x0D, 'zero', 'a1', 0x8200 | cmd),                     # ori  a1, zero, 0x8200|cmd (delay)
                _r(0x09, 'v0', rd='ra'),                                  # jalr v0
                _r(0x21, 'zero', 'zero', 'a2'),                           # move a2, zero (delay)
            ]
        return ([_i(0x09, 'sp', 'sp', -0x20), _i(0x2B, 'sp', 'ra', 0x1C)]
                + section_cmd(182, 1) + section_cmd(183, 1) + section_cmd(181, 0)
                + [_i(0x23, 'sp', 'ra', 0x1C), NOP, _r(0x08, 'ra'), _i(0x09, 'sp', 'sp', 0x20)])
    raise KeyError(which)


# Engine data tables the code takes the address of (MoA -> PP), read by hand.
DATA_FIX = {0x80096740: 0x8008D42C}            # 28-byte effect records, same bytes (import plan §7b)
# engine tables paired at low confidence, compared byte for byte 2026-12-17 (length compared, bytes the same):
DATA_SAME = {
    0x800968B8: (0x8008D580, 0x80),     # cannon table, 6-byte rows 0-9: the same
    0x80097DCC: (0x8008EA90, 0x40),     # energy streak table, 24-byte rows: 0-4 the same, MoA adds rows 5 and 6
    0x80096858: (0x8008D528, 0x58),     # launcher table, 8-byte rows 0-10 the same (the code only indexes it for
                                        # shot codes below 11, enemy-ac.md)
}
# Rows the enemy AC records of m5 / m8 / m10 pick (weapon shot codes read from the three files 2026-12-17):
# m5 0x4070 + launcher row 0; m8 bullets 0 / 2, launcher row 9, cannon 4; m10 0x6100 = streak row 1. All inside
# the rows that are the same. A mission whose record picks streak row 5 / 6 would read zeros on Phantasma.
DATA_FIX.update({k: v[0] for k, v in DATA_SAME.items()})
BIOS = {0x8002C0F4: 0x8002CC30, 0x8002C0E4: 0x8002CC20}   # A0:2F rand, A0:2B (import plan §7b)
PLAYER_BLOCK = (0x80045198, 0x800424E8)
PAD_HALVES = (0, 2, 4, 6)
WIDEN = {0x21: 0x23, 0x25: 0x23, 0x29: 0x2B}     # lh, lhu -> lw; sh -> sw

ACCEPT_CONF = ('high', 'medium')


def field_map():
    """MoA object offset -> PP offset, from struct-ac-object.tsv. Offsets up to +0x39 not in the table stay."""
    out = {}
    for l in open(os.path.join(R.X, 'struct-ac-object.tsv')):
        if l.startswith('#') or l.startswith('moa_off'):
            continue
        f = l.split('\t')
        out[int(f[0], 16)] = (int(f[1], 16), float(f[4]))
    return out


# Corrections to struct-ac-object.tsv, read from the engines (2026-12-10). The table pairs instructions by
# position, and around the placement copy the two engines store in a different order, so a few rows are off:
#   MoA spawn copy 0x8007EBE0..: record +0x22..+0x2B -> object +0x104..+0x10D, record +0x0C..+0x13 -> +0x10..+0x17
#   PP  spawn copy 0x80076970..: record +0x22..+0x2B -> object +0xFC..+0x105,  record +0x0C..+0x13 -> +0x10..+0x17
FIELD_FIX = {
    0x10: (0x10, 'placement copy: record +0x0C.. lands at +0x10 on both engines'),
    0x13: (0x13, 'as +0x10'),
    0x104: (0xFC, 'placement copy: record +0x22 lands at MoA +0x104, PP +0xFC'),
    0x106: (0xFE, 'as +0x104'),
    0x107: (0xFF, 'as +0x104'),
    0x108: (0x100, 'as +0x104'),
    0x10A: (0x102, 'as +0x104'),
    0x10C: (0x104, 'placement copy: record +0x2A'),
    0x4B: (0x42, 'PP m0 0x8009B684 is the same player-start routine as MoA m13 0x800A4964: sb +0x4B / sh +0x4C '
                 'there are +0x42 / +0x44 (the -9 run ends at +0x4B, the -8 run starts at +0x4C)'),
    0x4C: (0x44, 'as +0x4B'),
    0x7E: (0x76, 'PP mission 7 0x8009A2FC is the same gun-turning routine as MoA m15 0x800A1550: +0x7E / +0x80 '
                 'there are +0x76 / +0x78'),
}
# Object offsets that need care: refused until a person decides (reason given).
FIELD_HOLD = {
    0x81: 'the table says -4, from the same kind of position pairing that was wrong for +0x104: check',
}


def fx_field(im):
    """effect records (MoA 0x8008CA14 / 0x8008D0C4 / 0x8008D914 = PP 0x800843EC / 0x80084A9C / 0x800852EC, same
    routines with field offsets moved): +0x10 is the same, from +0x16 on Phantasma's sit 4 bytes earlier
    (+0x16 -> +0x12, +0x18 -> +0x14 the per-tick routine, +0x1C -> +0x18, +0xBC -> +0xB8, +0xC4 -> +0xC0).
    The 4 bytes go somewhere in +0x11..+0x15, not settled."""
    if im <= 0x10:
        return im, 'fx same'
    if im >= 0x16:
        return im - 4, 'fx -4'
    return None, 'effect record +0x%X: between the same part and the moved part' % im


def object_field(im, fields):
    """(PP offset, how) or (None, why not)"""
    if im in FIELD_FIX:
        return FIELD_FIX[im][0], 'fixed'
    if im in FIELD_HOLD:
        return None, FIELD_HOLD[im]
    if 0x3A <= im <= 0x42:
        return None, 'MoA-only object field'
    if im in fields:
        return fields[im][0], 'table'
    if im <= 0x39:
        return im, 'same'
    lo = max((o for o in fields if o < im), default=None)
    hi = min((o for o in fields if o > im), default=None)
    if lo is not None and hi is not None and lo >= 0x50:
        d0, d1 = fields[lo][0] - lo, fields[hi][0] - hi
        if d0 == d1 == -8:
            return im - 8, 'between'
    return None, 'not in struct-ac-object.tsv and no rule'


def routine_start(t, pp_exe, pp_eng):
    if C.pp_routine_start(t, pp_exe, pp_eng):
        return True
    buf, base = (pp_exe, 0x80011000) if t < 0x800490D0 else (pp_eng, 0x800490D0)
    o = t - base
    for k in range(1, 6):                       # jr ra; delay slot; then only zero words up to t
        if o - 4 * k < 0:
            return False
        w = struct.unpack_from('<I', buf, o - 4 * k)[0]
        if w == 0x03E00008:
            return k >= 2
        if w != 0 and k >= 2:
            return False
    return False


# Calls into MoA routines that are replaced by nothing (the call becomes a nop), with the reason. A stand-in:
# the mission runs without what the routine did. Only for calls whose result the mission code doesn't read.
SKIP_CALLS = {
    0x80093844: 'play a cutscene (map block 4): Phantasma\'s runner 0x8008A558 reads its records differently '
                '(not read yet), so cutscenes are skipped for now',
    0x800907D0: 'MoA-only: sets bit 1 of a save-data byte (0x8004B5D5 + a0, a0 = 0x10 in m5 / m8 / m10, unless '
                'byte 0x8003EAC9 is set). Returns nothing; Phantasma\'s save has no such table, so nothing is kept',
}


# Stores into fields only MoA's engine has (object +0x3A..+0x42), through a fixed address, that become a nop: the
# Phantasma engine has nothing there to read them, and writing the MoA offset would hit another field.
DROP_STORES = {
    (1, 0x800A6570): 'player object +0x42 = 0x10 while the player is below y 0 (under water; MoA\'s per-object '
                     'update 0x8007E6A8 reads it, no Phantasma twin; last-seven-needs.md: m6 does the same for '
                     'its large MT). m1 never reads it back',
    (1, 0x800A657C): 'the same field cleared (above the water)',
}


def lui_dataflow(img, code, labels):
    """for lui values that reach their uses across labels: use addr -> set of lui addrs that reach it (all luis
    of one register on every path). Only loads, stores, addiu and ori count as uses; returns (uses, bad) where bad
    lists luis whose register is read by anything else before being overwritten."""
    succ = {}
    for a in code:
        w = img.word(a); op = w >> 26; rt = (w >> 16) & 31; fn = w & 63
        prev = img.word(a - 4) if (a - 4) in code else 0
        pop = prev >> 26; prt = (prev >> 16) & 31; pfn = prev & 63
        in_delay = (a - 4) in code and (pop in (2, 3, 4, 5, 6, 7) or (pop == 0 and pfn in (8, 9))
                                        or (pop == 1 and prt in (0, 1, 16, 17)))
        if in_delay:
            if pop == 2:
                t = [((prev & 0x3FFFFFF) << 2) | (a & 0xF0000000)]
            elif pop == 0 and pfn == 8:
                t = []
            elif pop == 3 or (pop == 0 and pfn == 9):
                t = [a + 4]
            else:
                t = [a + 4 + 4 * C.s16(prev & 0xFFFF) - 4 + 0, a + 4]
                t[0] = (a - 4) + 4 + 4 * C.s16(prev & 0xFFFF)
                if pop == 4 and (prev >> 16) & 0x3FF == 0:
                    t = [t[0]]
            succ[a] = [x for x in t if x in code]
        else:
            succ[a] = [a + 4] if a + 4 in code else []
    calls_ret = {a + 8 for a in code if img.word(a) >> 26 == 3 or (img.word(a) >> 26 == 0 and img.word(a) & 63 == 9)}
    INF = None
    def merge(x, y):
        out = {}
        for r in set(x) | set(y):
            out[r] = (x.get(r, frozenset([INF])) | y.get(r, frozenset([INF])))
        return out
    preds = collections.Counter(b for a in code for b in succ[a])
    called = {((img.word(a) & 0x3FFFFFF) << 2) | 0x80000000 for a in code if img.word(a) >> 26 == 3}
    state = {a: None for a in code}
    for a in code:
        if (a in labels and preds[a] == 0) or a in called or (img.word(a) >> 16) == 0x27BD:
            state[a] = {}                       # a routine entry: nothing known about any register
    order = sorted(code)
    changed = True
    while changed:
        changed = False
        for a in order:
            st = state[a]
            if st is None:
                continue
            st = dict(st)
            if a in calls_ret:
                for r in list(st):
                    if r not in C.CALLEE_SAVED:
                        st[r] = frozenset([INF])
            w = img.word(a)
            rd = C.dest_reg(w)
            if rd:
                st[rd] = frozenset([a]) if w >> 26 == 15 else frozenset([INF])
            for b in succ[a]:
                old = state[b]
                new = st if old is None else merge(old, st)
                if new != old:
                    state[b] = new; changed = True
    uses, bad = {}, set()
    for a in order:
        st = state[a]
        if not st:
            continue
        if a in calls_ret:
            st = {r: (v if r in C.CALLEE_SAVED else frozenset([INF])) for r, v in st.items()}
        w = img.word(a); op = w >> 26; rs = (w >> 21) & 31; rt = (w >> 16) & 31
        reads = []
        if op in C.LOADSTORE or op in (9, 13):
            reads = [(rs, True)]
            if op in C.LOADSTORE and op not in C.LOADS:
                reads.append((rt, False))
        elif op == 0 and (w & 63) not in (0x0C, 0x0D):
            reads = [(rs, False), (rt, False)]
        elif op in (4, 5):
            reads = [(rs, False), (rt, False)]
        elif op in (1, 6, 7, 8, 10, 11, 12, 14):
            reads = [(rs, False)]
        for r, ok in reads:
            v = st.get(r)
            if not v or r == 0:
                continue
            luis = {x for x in v if x is not None}
            if not luis:
                continue
            if ok and INF not in v:
                uses[a] = luis
            else:
                bad.update(luis)
    return uses, bad


class Mapper:
    def __init__(self, mod):
        self.mod = mod
        self.funcs, self.starts = R.load_funcs()
        self.glob, self.runs = R.load_globals()

    def classify(self, v):
        if self.mod.inside(v):
            return 'internal', v + DELTA, 'internal'
        if not (0x80000000 <= v < 0x80200000 or 0x1F800000 <= v < 0x1F800400):
            return 'const', v, 'const'
        if v in DATA_FIX:
            return 'data', DATA_FIX[v], 'engine table (by hand) high'
        if v in BIOS:
            return 'code', BIOS[v], 'bios stub high'
        o = v - PLAYER_BLOCK[0]
        if 0 <= o < 0x3B8:
            # MoA's player block sits 8 bytes earlier in its own layout: +0x8 .. +0x3B0 = PP +8
            # (struct-player-block.tsv, and the run of high pairs in globals.tsv for 0x800451A0 .. 0x80045548)
            if o in PAD_HALVES:
                # the first 8 bytes are four 16-bit pad words in MoA and four 32-bit words in PP
                # (MoA 0x8007F4C0 = PP 0x80077244, same routine): +2k -> +4k, and the access widens
                return 'data', PLAYER_BLOCK[1] + 2 * o, 'player block pad +0x%X high' % o
            if 8 <= o <= 0x3B0:
                return 'data', PLAYER_BLOCK[1] + o + 8, 'player block +0x%X high' % o
            return 'data?', None, 'player block +0x%X (not mapped)' % o
        return R.classify(v, self.mod, self.funcs, self.starts, self.glob, self.runs)

    def map(self, v, call=False):
        cl, pp, note = self.classify(v)
        if cl in ('internal', 'const'):
            return pp, cl
        if v in CHECKED_LOW:
            return CHECKED_LOW[v][0], 'checked low'
        if cl in ('data?', 'mid', 'unknown') or pp is None:
            raise Undecided('%08X: %s %s' % (v, cl, note))
        conf = note.split()[-1]
        if cl == 'code' and conf not in ACCEPT_CONF:
            raise Undecided('%08X: %s pair %08X not checked (%s)' % (v, conf, pp, note))
        if cl == 'data' and note.startswith('globals') and conf not in ACCEPT_CONF and not self.block_ok(v, pp):
            raise Undecided('%08X: globals pair %08X at %s confidence' % (v, pp, conf))
        if call and cl != 'code':
            raise Undecided('%08X: called but is %s' % (v, note))
        return pp, note

    def block_ok(self, v, pp):
        """a low globals pair inside a block whose nearest neighbours on both sides (within 8 bytes) are high
        pairs with the same shift"""
        d = pp - v
        lo = [a for a in range(v - 8, v) if a in self.glob]
        hi = [a for a in range(v + 1, v + 9) if a in self.glob]
        if not lo or not hi:
            return False
        a, b = self.glob[max(lo)], self.glob[min(hi)]
        return a[1] == b[1] == 'high' and a[0] - max(lo) == d and b[0] - min(hi) == d

    def same_run(self, base, v):
        """pointer use base+off where the base pairs at high or medium confidence: every globals row from the base
        up to v (including v) has the base's shift, so the offset stays the same on Phantasma (one record)."""
        if base not in self.glob or v not in self.glob or not 0 < v - base < 0x100:
            return False
        d = self.glob[base][0] - base
        if self.glob[base][1] not in ACCEPT_CONF:
            return False
        rows = [a for a in range(base, v + 1) if a in self.glob]
        return all(self.glob[a][0] - a == d for a in rows)

    def same_shift_near(self, t, d):
        """t (a table entry the code reaches with an index) moves by d too: it sits in a run of globals with shift
        d, or the nearest globals row at or below it (within 0x100) is a high / medium pair with shift d and no row
        between that one and t has another shift"""
        if any(r[0] <= t <= r[1] and r[2] == d for r in self.runs):
            return True
        rows = [a for a in range(t - 0x100, t + 1) if a in self.glob]
        good = [a for a in rows if self.glob[a][1] in ACCEPT_CONF]
        if not good:
            return False
        return all(self.glob[a][0] - a == d for a in rows if a >= max(good))

    def uniform(self, v):
        if self.mod.inside(v):
            return True
        cl, _, note = self.classify(v)
        return cl == 'data' and note.split()[0] in ('point', 'section', 'placement', 'run', 'engine')


def fa6c_call(src, a):
    """CHECKED_LOW 0x8008FA6C: the call is the same on Phantasma when the kind (6th word, 0x14(sp)) is a constant
    0-9 and the 9th word (0x20(sp)) is 0. Both are read from the straight run of code before the call (and its
    delay slot); returns None when that holds, else what is wrong"""
    consts, kind, ninth = {0: 0}, None, None
    words = []
    x = a + 4
    while x >= a - 4 * 24:
        w = src.word(x); op = w >> 26
        if x < a and (op in (2, 3, 4, 5, 6, 7, 1) or (op == 0 and (w & 63) in (8, 9))):
            break
        words.append((x, w)); x -= 4
    for x, w in sorted(words):
        op = w >> 26; rs = (w >> 21) & 31; rt = (w >> 16) & 31; im = w & 0xFFFF
        if op in (9, 13) and rs == 0:
            consts[rt] = im if op == 13 or im < 0x8000 else im - 0x10000
        elif op == 0x2B and rs == 29 and im in (0x14, 0x20):
            v = consts.get(rt)
            if im == 0x14: kind = v if v is not None else 'not a constant'
            else: ninth = v if v is not None else 'not a constant'
        elif op == 0 and w != 0 and ((w >> 11) & 31) in consts and ((w >> 11) & 31) != 0:
            consts.pop((w >> 11) & 31, None)
        elif op not in (0, 0x28, 0x29, 0x2B) and rt in consts and rt != 0:
            consts.pop(rt, None)
    if not isinstance(kind, int) or not 0 <= kind <= 9:
        return 'kind (6th word) is %s, not a constant 0-9' % (kind,)
    if ninth != 0:
        return '9th word is %s, not 0' % (ninth,)
    return None


def convert(data, mission, pp_exe, pp_eng):
    """returns (converted bytes, report); raises Undecided listing every problem"""
    src = C.Image(data, MOA_BASE)
    if src.end - MOA_BASE > PP_ROOM:
        raise Undecided('file uses %d bytes, PP room is %d' % (src.end - MOA_BASE, PP_ROOM))
    code, labels = C.walk(src)
    if C.walk.uncovered:
        raise Undecided('code area has %d words the walk could not follow, first at %08X' % (
            len(C.walk.uncovered), C.walk.uncovered[0]))
    mod = R.Mod(data)
    mod.mission = mission
    dead = set()
    live = R.descend(mod, dead) - dead          # routines nothing points at are never run: fields left as they are
    bases = TY.analyse(mod, code)
    fields = field_map()
    luis, derived, jumps, gp = C.sites(src, code, labels)
    M = Mapper(mod)
    out = list(src.w)
    problems, rep = [], collections.Counter()

    def put(a, w):
        out[(a - MOA_BASE) // 4] = w

    def widen(u, v):
        """a load or store of one of MoA's 16-bit pad words becomes a 32-bit access in PP"""
        if not 0 <= v - PLAYER_BLOCK[0] < 8:
            return
        w = out[(u - MOA_BASE) // 4]; op = w >> 26
        if op in WIDEN:
            put(u, (w & 0x03FFFFFF) | (WIDEN[op] << 26))
            rep['pad words widened 16 -> 32 bit'] += 1
        elif 0x20 <= op <= 0x2E:
            problems.append('use at %08X: pad word access of a width the converter does not widen' % u)

    if gp:
        problems.append('gp-relative accesses at %s' % ', '.join('%08X' % a for a in gp[:8]))
    only_calls = collections.defaultdict(list)
    standin_calls = collections.defaultdict(list)
    for a, op, t in jumps:
        if op == 3 and (mission, a) in CUTSCENE_STANDINS:
            which, patches, _why = CUTSCENE_STANDINS[(mission, a)]
            standin_calls[which].append(a)
            for pa, pw in patches.items():
                put(pa, pw)
            continue
        if op == 3 and t in SKIP_CALLS:
            put(a, 0)
            rep['calls skipped (stand-in)'] += 1
            continue
        if op == 3 and t == 0x8008FA6C:
            bad = fa6c_call(src, a)
            if bad:
                problems.append('call at %08X -> 8008FA6C: %s' % (a, bad)); continue
            rep['effect starts checked (kind 0-9, 9th word 0)'] += 1
        if op == 3 and t in MOA_ONLY:
            only_calls[t].append(a)             # pointed at our own routine once it is placed (end of file)
            continue
        try:
            nt, why = M.map(t, call=True)
        except Undecided as e:
            problems.append('call at %08X -> %s' % (a, e)); continue
        if why not in ('internal',) and not why.startswith('bios') and not routine_start(nt, pp_exe, pp_eng):
            problems.append('call at %08X -> PP %08X is not a routine start' % (a, nt)); continue
        put(a, (src.word(a) & 0xFC000000) | ((nt >> 2) & 0x3FFFFFF))
        rep['calls internal' if why == 'internal' else 'calls to engine'] += 1
    # luis whose uses sit past a label: follow them with a dataflow pass and handle each connected group at once
    flow_uses, flow_bad = lui_dataflow(src, code, labels)
    by_lui = collections.defaultdict(set)
    for u, ls in flow_uses.items():
        for l in ls:
            by_lui[l].add(u)
    grouped = set()
    groups = []
    for l, uses in sorted(luis.items()):
        h = (src.word(l) & 0xFFFF) << 16
        if uses or l in grouped or not (0x80000000 <= h < 0x80200000 or h == 0x1F800000) or not by_lui.get(l):
            continue
        ls, us, todo = set(), set(), [l]
        while todo:
            x = todo.pop()
            if x in ls:
                continue
            ls.add(x)
            for u in by_lui.get(x, ()):
                if u not in us:
                    us.add(u); todo.extend(flow_uses[u])
        grouped |= ls
        groups.append((ls, us))
    for l, uses in sorted(luis.items()):
        h = (src.word(l) & 0xFFFF) << 16
        if not (0x80000000 <= h < 0x80200000 or h == 0x1F800000) or l in grouped:
            continue
        if not uses or any(k == 'other' for _, k, _ in uses):
            try:
                nt, _ = M.map(h)
            except Undecided:
                nt = None
            if nt == h and not uses:
                continue
            problems.append('lui at %08X (0x%04X): uses not all found (%s)' % (
                l, h >> 16, ', '.join('%08X %s' % (u, k) for u, k, _ in uses) or 'none'))
            continue
        new = []
        try:
            for u, k, v in uses:
                nt, why = M.map(v)
                if k == 'idx' and not M.uniform(v):
                    raise Undecided('indexed access at %08X through %08X (%s) does not move as one piece' % (u, v, why))
                new.append((u, k, v, nt))
        except Undecided as e:
            problems.append('lui at %08X: %s' % (l, e)); continue
        ori = [src.word(u) >> 26 == 13 for u, _, _, _ in new]
        his = {(nt >> 16) if o else ((nt + 0x8000) >> 16) & 0xFFFF for (_, _, _, nt), o in zip(new, ori)}
        if len(his) != 1:
            problems.append('lui at %08X: its uses now need different high halves %s' % (
                l, ', '.join('%04X' % x for x in sorted(his)))); continue
        nh = his.pop()
        put(l, (src.word(l) & 0xFFFF0000) | nh)
        for (u, k, v, nt), o in zip(new, ori):
            lo = (nt - (nh << 16)) & 0xFFFFFFFF
            if (o and lo > 0xFFFF) or (not o and not (lo < 0x8000 or lo >= 0xFFFF8000)):
                problems.append('use at %08X: low half out of range' % u); continue
            put(u, (out[(u - MOA_BASE) // 4] & 0xFFFF0000) | (lo & 0xFFFF))
            widen(u, v)
        rep['address pairs'] += 1
    for allls, us in groups:
        us = sorted(us)
        hs = {(src.word(l) & 0xFFFF) for l in allls}
        if len(hs) != 1 or allls & flow_bad:
            problems.append('luis %s: reach shared uses with different values, or a use the pass cannot follow' % (
                ', '.join('%08X' % l for l in sorted(allls))))
            continue
        h = hs.pop() << 16
        try:
            new = []
            for u in us:
                w = src.word(u); v = (h + ((w & 0xFFFF) if w >> 26 == 13 else C.s16(w & 0xFFFF))) & 0xFFFFFFFF
                nt, _ = M.map(v)
                new.append((u, w >> 26 == 13, nt, v))
        except Undecided as e:
            problems.append('luis %s: %s' % (', '.join('%08X' % l for l in sorted(allls)), e)); continue
        nhs = {(nt >> 16) if o else ((nt + 0x8000) >> 16) & 0xFFFF for _, o, nt, _ in new}
        if len(nhs) != 1:
            problems.append('luis %s: uses need different high halves' % ', '.join('%08X' % l for l in sorted(allls)))
            continue
        nh = nhs.pop()
        for l in allls:
            put(l, (src.word(l) & 0xFFFF0000) | nh)
        for u, o, nt, v in new:
            put(u, (out[(u - MOA_BASE) // 4] & 0xFFFF0000) | ((nt - (nh << 16)) & 0xFFFF))
            widen(u, v)
        rep['address pairs across labels'] += 1
    def drop_store(u):
        w = src.word(u)
        if (mission, u) in DROP_STORES and (w >> 26) in (40, 41, 43):
            put(u, 0)
            rep['stores to MoA-only fields dropped (stand-in)'] += 1
            return True
        return False

    for u, v, off in derived:
        if drop_store(u):
            continue
        try:
            a0, _ = M.map(v)
            if M.same_run(v, (v + off) & 0xFFFFFFFF):
                a1 = a0 + off
                rep['pointer uses in one record (same shift run)'] += 1
            else:
                a1, _ = M.map((v + off) & 0xFFFFFFFF)
        except Undecided as e:
            problems.append('pointer use at %08X: %s' % (u, e)); continue
        if (a1 - a0) & 0xFFFFFFFF != off & 0xFFFFFFFF:
            # the register holds the mapped base; give the instruction the offset that reaches the mapped target
            no = ((a1 - a0 + 0x80000000) & 0xFFFFFFFF) - 0x80000000
            if not -0x8000 <= no < 0x8000:
                problems.append('pointer use at %08X: %08X%+d -> PP %08X, too far from the base' % (u, v, off, a1)); continue
            put(u, (src.word(u) & 0xFFFF0000) | (no & 0xFFFF))
            rep['pointer offsets rewritten'] += 1
        widen(u, (v + off) & 0xFFFFFFFF)
    rep['pointer uses checked'] = len(derived)
    # loads / stores through a register that holds a fixed engine address the straight-run finder above lost
    # (it forgets at every label; the type pass doesn't): same rule as a pointer use, base = what the register holds
    seen = {u for l, uses in luis.items() for u, k, v in uses} | {u for u, v, off in derived}
    for a in sorted(live):
        w = src.word(a); op = w >> 26; rs = (w >> 21) & 31
        b = bases.get(a)
        if op not in R.LOADSTORE or rs in (0, 28, 29) or a in seen or not isinstance(b, tuple):
            continue
        if drop_store(a):
            continue
        off = C.s16(w & 0xFFFF)
        if b[0] == 'IDX':
            # engine table + computed index (m1 0x800A5DA8: model table 0x801B3D38, slot at +0x11C + 4 * k):
            # kept when the table address and table + offset sit in one run of globals with one shift
            k = b[1]; t0 = (k + off) & 0xFFFFFFFF
            if (mission, a) in TY.HAND:
                continue                            # settled by hand: the field pass below handles it
            try:
                a0, _ = M.map(k)
            except Undecided as e:
                problems.append('indexed table use at %08X: %s' % (a, e)); continue
            if k in DATA_FIX and 0 <= off < DATA_SAME.get(k, (0, 28))[1]:
                rep['indexed engine-table uses (table read by hand)'] += 1
            elif M.same_shift_near(t0, a0 - k):
                rep['indexed engine-table uses (same shift)'] += 1
            else:
                problems.append('indexed table use at %08X: table %08X +0x%X, no pair near it with the table\'s shift'
                                % (a, k, off))
            continue
        tgt = b[1]; base = (tgt - off) & 0xFFFFFFFF
        if base & 0xFFFF == 0:
            continue                            # a bare lui value: a lui / lo pair, handled with the luis above
        try:
            a0, _ = M.map(base)
            if M.same_run(base, tgt):
                a1 = a0 + off
            else:
                a1, _ = M.map(tgt)
        except Undecided as e:
            problems.append('pointer use across a label at %08X: %s' % (a, e)); continue
        if (a1 - a0) & 0xFFFFFFFF != off & 0xFFFFFFFF:
            no = ((a1 - a0 + 0x80000000) & 0xFFFFFFFF) - 0x80000000
            if not -0x8000 <= no < 0x8000:
                problems.append('pointer use across a label at %08X: too far from the base' % a); continue
            put(a, (src.word(a) & 0xFFFF0000) | (no & 0xFFFF))
            rep['pointer offsets rewritten (across a label)'] += 1
        widen(a, tgt)
        rep['pointer uses across a label checked'] += 1
    # object fields
    for a in sorted(code):
        w = src.word(a); op = w >> 26; rs = (w >> 21) & 31; im = w & 0xFFFF
        if op not in R.LOADSTORE or rs in (0, 28, 29) or im >= 0x400:
            continue
        if a not in live:
            rep['field sites in unreached code, left'] += 1
            continue
        t = TY.HAND.get((mission, a), (None,))[0] or bases.get(a)
        if t == 'TYPEPLC':
            # base register = object-type records (MoA 0x801E65E8 = PP 0x801DFC60), plus a computed index; the
            # placement records follow them at +0x160 on MoA and +0x580 on PP (MoA has 8 type records of 44 bytes,
            # PP 32): same layout after that. MoA 0x80079774 = PP 0x80071918 clears them (44-byte stride both)
            if im < 0x160:
                problems.append('field at %08X: +0x%X through the type block is a type record, not settled' % (a, im))
                continue
            put(a, (out[(a - MOA_BASE) // 4] & 0xFFFF0000) | (im + 0x420))
            rep['placement fields via the type block (+0x420)'] += 1
            continue
        if t == 'FX':
            pf, how = fx_field(im)
            if pf is None:
                problems.append('field at %08X: %s' % (a, how)); continue
            rep['effect record fields (%s)' % how] += 1
            if pf != im:
                put(a, (out[(a - MOA_BASE) // 4] & 0xFFFF0000) | pf)
            continue
        if t != 'OBJ':
            if t in (None, 'MIX') and object_field(im, fields)[0] != im:
                problems.append('field at %08X: +0x%X through a register of unknown type' % (a, im))
            continue
        # lwl / swl name the last byte of an unaligned word (+3): map the word's first byte
        adj = 3 if op in (0x22, 0x2A) else 0
        pf, how = object_field(im - adj, fields)
        if pf is not None:
            pf += adj
        if pf is None:
            problems.append('field at %08X: object +0x%X: %s' % (a, im, how)); continue
        rep['object fields (%s)' % how] += 1
        if pf != im:
            put(a, (out[(a - MOA_BASE) // 4] & 0xFFFF0000) | pf)
    # addresses taken inside an object (addiu a0, s0, 0x6C: the animation block handed to an engine routine;
    # addiu v0, s0, 0xD4: a vector inside the object). The block starts where the field at that offset starts, so
    # the offset moves like the field. Found 2026-12-17 in m13: left at MoA's +0x6C the MT step routine handed
    # Phantasma's mover the wrong block (8 bytes into the animation block) and the MTs slid off the map
    for a in sorted(live):
        w = src.word(a); rs = (w >> 21) & 31; im = w & 0xFFFF
        if w >> 26 != 9 or rs in (0, 28, 29) or not 0 < im < 0x8000:
            continue
        t = TY.HAND.get((mission, ('lea', a)), (None,))[0] or bases.get(('lea', a))
        if t != 'OBJ':
            if t == 'MIX' and object_field(im, fields)[0] != im:
                problems.append('addiu at %08X: +0x%X added to a register that is an object on some paths only' % (a, im))
            continue
        if im >= 376:
            continue                             # a step to the next object: the stride pass below
        pf, how = object_field(im, fields)
        if pf is None:
            problems.append('addiu at %08X: address of object +0x%X: %s' % (a, im, how)); continue
        rep['object addresses (%s)' % how] += 1
        if pf != im:
            put(a, (out[(a - MOA_BASE) // 4] & 0xFFFF0000) | pf)
    # a pointer into the middle of a pool object, kept in a register (m13 0x800A4DE4: addiu s0, s1, 0x5C with
    # s1 = object slot 1, then lhu -0x26(s0) for the object's +0x36 and lw 0(s0) for its +0x5C, in a loop that
    # steps both registers by the object size). The addiu above now makes the Phantasma address of that field, so
    # every access through the register needs the offset from there to the Phantasma place of its own field.
    # Followed in address order to the end of the routine or until the register gets another value
    pool0 = 0x801E7248
    for u, v, off in derived:
        w = src.word(u); p = (v + off) & 0xFFFFFFFF
        if w >> 26 != 9 or not pool0 <= p < pool0 + 16 * 376 or (p - pool0) % 376 == 0:
            continue
        c = (p - pool0) % 376; reg = (w >> 16) & 31
        pc, why = object_field(c, fields)
        if pc is None:
            problems.append('addiu at %08X: pointer to object +0x%X: %s' % (u, c, why)); continue
        a = u + 4
        while a in code:
            x = src.word(a); xop = x >> 26; xrs = (x >> 21) & 31; xim = C.s16(x & 0xFFFF)
            if xop in R.LOADSTORE and xrs == reg:
                adj = 3 if xop in (0x22, 0x2A) else 0
                f = c + xim - adj
                pf, why = object_field(f, fields) if 0 <= f < 376 else (None, 'outside the object')
                if pf is None:
                    problems.append('access at %08X through a pointer to object +0x%X: +0x%X: %s' % (a, c, f, why))
                else:
                    put(a, (x & 0xFFFF0000) | ((pf + adj - pc) & 0xFFFF))
                    rep['accesses through a pointer inside an object'] += 1
            if x == 0x03E00008:
                break
            if C.dest_reg(x) == reg and not (xop == 9 and xrs == reg and xim in (376, -376)):
                break
            a += 4
    # end of the pool as a compare bound: addiu x, pool, 0x1608 (15 x 376) right after the pool address is made
    # (the hit-test callers in m5 / m8 / m10 keep a result only when it lies inside the pool): Phantasma 15 x 368
    for a in sorted(code):
        w = src.word(a)
        if w >> 26 == 9 and (w & 0xFFFF) == 15 * 376 and (w >> 21) & 31 not in (0, 29):
            rs = (w >> 21) & 31
            near = [src.word(x) for x in range(a - 16, a, 4) if x >= MOA_BASE]
            if any(n >> 26 == 9 and (n >> 16) & 31 == rs and (n & 0xFFFF) == 0x7248 for n in near):
                put(a, (w & 0xFFFF0000) | (15 * 368))
                rep['pool end bounds 15 x 376 -> 15 x 368'] += 1
    # object pool strides: MoA steps from one object to the next by 376 bytes, Phantasma by 368
    pool = (0x801E7248, 0x801E7248 + 16 * 376)
    pool_refs = sorted([u for l, uses in luis.items() for u, k, v in uses if v is not None and pool[0] <= v < pool[1]]
                       # a pool address made from another one (m1: placement records 0x801E6748 + 0xB00)
                       + [u for u, v, off in derived if pool[0] <= (v + off) & 0xFFFFFFFF < pool[1]])
    for a in sorted(live):
        w = src.word(a); op = w >> 26; rs = (w >> 21) & 31; rt = (w >> 16) & 31; im = C.s16(w & 0xFFFF)
        if op != 9 or im not in (376, -376):
            continue
        near = [u for u in pool_refs if abs(u - a) < 0x200]
        if rs == rt and rs != 0 and near:
            put(a, (w & 0xFFFF0000) | ((368 if im > 0 else -368) & 0xFFFF))
            rep['object strides 376 -> 368'] += 1
        else:
            problems.append('addiu at %08X: %d (a MoA object size?) not next to a pool address' % (a, im))
    # index * 376 written with shifts: sll d,v,1; addu d,d,v; sll d,d,4; subu d,d,v; sll d,d,3 (= 47 * 8).
    # Phantasma's 368 is 23 * 16: the same five words with the shift amounts 4 / 3 swapped. Only next to the
    # object pool (a pool address, or the type block + 0xC60 that points at it)
    pool_adds = sorted(a for a in live if src.word(a) >> 26 == 9 and src.word(a) & 0xFFFF == 0xC60)
    for a in sorted(live):
        if not all((a + 4 * k) in live for k in range(5)):
            continue
        ws = [src.word(a + 4 * k) for k in range(5)]
        if any(x >> 26 for x in ws):
            continue
        f = [(x & 63, (x >> 21) & 31, (x >> 16) & 31, (x >> 11) & 31, (x >> 6) & 31) for x in ws]
        d, v = f[0][3], f[0][2]
        if not (f[0][0] == 0 and f[0][4] == 1 and f[1][:4] == (0x21, d, v, d) and f[2] == (0, 0, d, d, 4)
                and f[3][:4] == (0x23, d, v, d) and f[4] == (0, 0, d, d, 3)):
            continue
        if not any(abs(u - a) < 0x200 for u in pool_refs + pool_adds):
            problems.append('%08X: index * 376 not next to the object pool' % a); continue
        put(a + 8, (ws[2] & ~(31 << 6)) | (3 << 6))
        put(a + 16, (ws[4] & ~(31 << 6)) | (4 << 6))
        rep['object index * 376 -> * 368'] += 1
    for a in sorted(live):                       # other uses of the size: multiplications, divisions
        w = src.word(a)
        if w >> 26 in (9, 13) and (w >> 21) & 31 == 0 and (w & 0xFFFF) == 376:
            problems.append('constant 376 loaded at %08X: an object index times the MoA size?' % a)
        if w >> 26 == 15 and w & 0xFFFF == 0x677D:
            problems.append('lui 0x677D at %08X: divide by 376 (pointer -> object index)?' % a)
    # pointer words in data
    for i, v in enumerate(src.w):
        a = MOA_BASE + 4 * i
        if a in code or not (0x80010000 <= v < 0x80200000):
            continue
        try:
            nt, why = M.map(v)
        except Undecided as e:
            problems.append('data word at %08X: %s' % (a, e)); continue
        out[i] = nt
        rep['data words'] += 1
    rep['code words'] = len(code)
    rep['unreached words that look like calls (left)'] = sum(
        1 for i, w in enumerate(src.w) if MOA_BASE + 4 * i not in code and w >> 26 == 3
        and 0x80011000 <= (((w & 0x3FFFFFF) << 2) | 0x80000000) < 0x80200000)
    if problems:
        raise Undecided('\n'.join(problems))
    # our routines for MoA-only engine calls and cutscene stand-ins, after the file
    if only_calls or standin_calls:
        out += [0] * (-len(out) % 4)
        for t in sorted(only_calls):
            at = PP_BASE + 4 * len(out)
            body = moa_only_code(at, t, lambda im: object_field(im, fields)[0])
            out += body + [0] * (-len(body) % 4)
            for a in only_calls[t]:
                put(a, (src.word(a) & 0xFC000000) | ((at >> 2) & 0x3FFFFFF))
            rep['calls to our MoA-only stand-ins'] += len(only_calls[t])
        for which in sorted(standin_calls):
            at = PP_BASE + 4 * len(out)
            body = standin_code(at, which)
            out += body + [0] * (-len(body) % 4)
            for a in standin_calls[which]:
                put(a, (src.word(a) & 0xFC000000) | ((at >> 2) & 0x3FFFFFF))
            rep['cutscene calls to our stand-ins'] += len(standin_calls[which])
        if 4 * len(out) > PP_ROOM:
            raise Undecided('file with stand-ins uses %d bytes, PP room is %d' % (4 * len(out), PP_ROOM))
        b = struct.pack('<%dI' % len(out), *out)
        return b + b'\0' * (-len(b) % 2048), dict(rep)     # whole sectors, like the AC1 files with helpers
    res = C.Image(struct.pack('<%dI' % len(out), *out)[:src.size], PP_BASE)
    return res.bytes(), dict(rep)
