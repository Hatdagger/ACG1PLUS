#!/usr/bin/env python3
"""Make the Master of Arena (MoA) fight stages playable on Project Phantasma's (PP) engines: the stage pack.

For each picked MoA stage s it writes, under the recomp's stage number n = 40 + (s - 20):
  a2-e<5n+4>.bin   the stage data (MoA FDAT 5s + 4 without MoA's extra first chunk, stages.md §5b (a))
  a1-e<n>.bin      the stage pictures (MoA RTIM s)
  a2-e<5n+k>.bin   the stage code for k = 0 link, 1 versus, 2 arena, 3 versus replay
  preview-<n>.tim  the SELECT MAP picture (MoA MENU_TIM 10 + (s - 20)), cut to Phantasma's preview size: MoA's are
                   104 x 100, Phantasma's 100 x 100 at the same VRAM spot, so 2 columns go from each side
  moa-stages.txt   one line per stage: n, MoA's sprite-pool value and replay-camera value for it (two small per-stage
                   numbers from MoA's versus / replay engines; PP's tables stop at stage 39, stages-picked.md §8)
The code is NOT MoA's (MoA's calls MoA's engine and reads MoA's player-block layout). It is PP's own stage code from
the donor stage, PP 20, with its type table pointed at MoA's object types by kind (stages-picked.md §8): on every
fight stage of both discs the per-type set-up routines are one shared routine per kind (area box 249, sound box
247, swaying scenery 40), so the donor's routines serve any stage whose types are of those kinds.

Runs on the player's PC on their own discs (work packs unpacked by setup.py); writes only to --out (the recomp's
content/pp-stages/ folder), never into this repo.

  python3 -I moa_stage_pack.py --work <folder with pp-disc/ and ma-disc/> --check
  python3 -I moa_stage_pack.py --work <folder> --out <game>/RecompData/content/pp-stages/ [--stage 22 ...]
"""
import argparse, hashlib, os, struct, sys

PICKS = [20, 21, 22, 24, 26, 28, 29, 32]            # owner's MoA picks (stages-picked.md §1)
DONOR = 20                                            # PP stage whose code serves every picked MoA stage
PP_BASE = {0: 0x800904B0, 1: 0x8008F5D0, 2: 0x800956F0, 3: 0x8008F828}
MOA_BASE = {0: 0x80098E40, 1: 0x80097EC0, 2: 0x8009EFE8, 3: 0x80098118}
TABLE = 0xA0                                          # per-type set-up routine table in a stage code file
TABLE_ROOM = 32                                       # entries free in the donor's files (+0xA0 ... +0x11C are zero)
KIND_OF = {40: 40, 56: 40, 247: 247, 249: 249}        # object class -> routine kind (MoA 29's class 56 runs the same
                                                      # set-up routine as PP 20's class 40, stages-picked.md §8)
# Swaying scenery: the donor's class-40 handler turns its model by -0x400 (a quarter turn) where MoA's class-56 handler
# (Seabed) turns it by +0x400 (stages-picked.md §8b). For a stage whose swaying scenery is class 56 only, the one
# `addiu a1, a1, -0x400` in the donor file becomes +0x400. Our own two constant words, not copied bytes.
SWAY_TURN_PP, SWAY_TURN_MOA = 0x24A5FC00, 0x24A50400
MEMOPS = {9, 32, 33, 34, 35, 36, 37, 38, 40, 41, 42, 43, 46, 50, 58}
u32 = lambda d, o: struct.unpack_from("<I", d, o)[0]

# MoA per-stage tables (MoA USA; engines load at 0x80050DD8). Each is read only after the code that uses it is found.
MOA_ENGINE = 0x80050DD8
SPRITE = (209, 0x800881E8, (0x90427EA0, 0x246336F4), 0x800936F4, 2)   # versus: lhu table[stage] -> 0x80091C0A
CAMERA = (211, 0x8007D33C, (0x904280F8, 0x246313CC), 0x800913CC, 1)   # replay: lbu table[stage], camera cycle kind


def moa_table(work, t, s):
    f, at, words, table, size = t
    d = entry(work, "ma-disc", "COM/FDAT", f)
    if not d or (u32(d, at - MOA_ENGINE), u32(d, at + 4 - MOA_ENGINE)) != words:
        return None
    o = table - MOA_ENGINE + size * s
    return struct.unpack_from("<H" if size == 2 else "<B", d, o)[0]


def entry(work, disc, arc, e):
    p = os.path.join(work, disc, "unpacked", "GG", *arc.split("/"), "%03d.bin" % e)
    return open(p, "rb").read() if os.path.exists(p) else b""


PREVIEW_CLUT = (0, 506, 256, 1)                       # both discs' SELECT MAP pictures: 8-bit, colours at (0, 506)
PREVIEW_IMG = (896, 0, 50, 100)                       # PP's picture spot (x, y, width in halfwords, height)


def tim_rects(d):
    """(clut rect, clut words, image rect, image bytes) of an 8-bit TIM with colours, or None."""
    if len(d) < 20 or u32(d, 0) != 0x10 or u32(d, 4) != 9:
        return None
    n = u32(d, 8)
    clut = struct.unpack_from("<4H", d, 12)
    o = 8 + n
    if o + 12 > len(d):
        return None
    m = u32(d, o)
    img = struct.unpack_from("<4H", d, o + 4)
    if o + m > len(d) or m != 12 + img[2] * img[3] * 2 or n != 12 + clut[2] * clut[3] * 2:
        return None
    return clut, d[20:8 + n], img, d[o + 12:o + m]


def build_preview(work, s):
    """MoA stage s's SELECT MAP picture as a TIM for PP's spot, or (None, why)."""
    d = entry(work, "ma-disc", "MS/MENU_TIM", 10 + s - 20)
    r = tim_rects(d) if d else None
    if r is None:
        return None, "MoA SELECT MAP picture missing or not an 8-bit picture"
    clut, colours, img, pix = r
    if clut != PREVIEW_CLUT or img[:2] != PREVIEW_IMG[:2] or img[3] != PREVIEW_IMG[3] or img[2] < PREVIEW_IMG[2]:
        return None, "MoA SELECT MAP picture not where it was mapped (%r, %r)" % (clut, img)
    w, h = PREVIEW_IMG[2], PREVIEW_IMG[3]
    cut = (img[2] - w) // 2                           # halfwords off the left; the rest off the right
    rows = b"".join(pix[(y * img[2] + cut) * 2:(y * img[2] + cut + w) * 2] for y in range(h))
    out = struct.pack("<II", 0x10, 9)
    out += struct.pack("<I4H", 12 + len(colours), *clut) + colours
    out += struct.pack("<I4H", 12 + len(rows), *PREVIEW_IMG) + rows
    return out, None


def chunks(d, n):
    o, out = 0, []
    for _ in range(n):
        s = u32(d, o)
        out.append((o, s))
        o += 4 + s
    return out


def type_classes(data, n_chunks):
    """Object classes per type index (chunk 8: u32 count, 24-byte records, class at +6)."""
    off, size = chunks(data, n_chunks)[n_chunks - 13 + 8]
    t = data[off + 4:off + 4 + size]
    return [struct.unpack_from("<h", t, 4 + 24 * i + 6)[0] for i in range(u32(t, 0))]


def used_types(data, n_chunks):
    off, size = chunks(data, n_chunks)[n_chunks - 13 + 9]
    o = data[off + 4:off + 4 + size]
    return {struct.unpack_from("<h", o, 32 * i + 6)[0] for i in range(len(o) // 32)} - {-1}


def _norm(x):
    op = x >> 26
    if op in (2, 3):
        return op << 26
    if op == 15 or op in MEMOPS:
        return x & 0xFFFF0000
    if 0x80080000 <= x < 0x80200000:
        return 0x80000000
    return x


def routine_shape(code, base, addr, depth=1):
    """Instruction shape of the routine at addr (addresses and offsets masked), and the shapes of the routines it
    points at in its own file (the handlers it installs; one level deep)."""
    w = [u32(code, i) for i in range(0, len(code) - 3, 4)]
    i, out, regs, inner = (addr - base) // 4, [], {}, []
    while 0 <= i < len(w):
        x = w[i]
        out.append(_norm(x))
        if x >> 26 == 15:
            regs[(x >> 16) & 31] = (x & 0xFFFF) << 16
        elif x >> 26 == 9 and ((x >> 21) & 31) in regs:
            a = (regs[(x >> 21) & 31] + (x & 0xFFFF) - (0x10000 if x & 0x8000 else 0)) & 0xFFFFFFFF
            if depth and base <= a < base + len(code) and a != addr:
                inner.append(routine_shape(code, base, a, 0)[0])
        if x == 0x03E00008:
            out.append(_norm(w[i + 1]))
            break
        i += 1
    return hashlib.md5(repr((out, inner)).encode()).hexdigest()[:8], inner


def donor_routines(work, k):
    code = entry(work, "pp-disc", "COM/FDAT", 5 * DONOR + k)
    classes = type_classes(entry(work, "pp-disc", "COM/FDAT", 5 * DONOR + 4), 13)
    r = {}
    for t, c in enumerate(classes):
        p = u32(code, TABLE + 4 * t)
        if p and c in KIND_OF:
            r[KIND_OF[c]] = p
    return code, r


def build_code(work, k, classes):
    """The donor's code file for engine k with its type table pointed at these classes. Returns (bytes, problems)."""
    code, routines = donor_routines(work, k)
    if len(classes) > TABLE_ROOM:
        return None, ["%d object types, room for %d" % (len(classes), TABLE_ROOM)]
    out = bytearray(code)
    for t in range(TABLE_ROOM):
        c = classes[t] if t < len(classes) else None
        struct.pack_into("<I", out, TABLE + 4 * t, routines.get(KIND_OF.get(c), 0) if c is not None else 0)
    if 56 in classes and 40 not in classes:
        at = [o for o in range(TABLE + 4 * TABLE_ROOM, len(out) - 3, 4) if u32(out, o) == SWAY_TURN_PP]
        if len(at) != 1:
            return None, ["swaying scenery turn found %d times in the donor file, not once" % len(at)]
        struct.pack_into("<I", out, at[0], SWAY_TURN_MOA)
    return bytes(out), []


def needs(work, disc, s, n_chunks, base_of):
    """Per type: the routine kind its own disc's files set it up with (None = no set-up), from all four files."""
    data = entry(work, disc, "COM/FDAT", 5 * s + 4)
    classes = type_classes(data, n_chunks)
    out = {}
    for k in range(4):
        code = entry(work, disc, "COM/FDAT", 5 * s + k)
        if not code:
            continue
        for t, c in enumerate(classes):
            p = u32(code, TABLE + 4 * t)
            if p and base_of[k] <= p < base_of[k] + len(code):
                out.setdefault(t, set()).add((k, c, routine_shape(code, base_of[k], p)[0]))
    return classes, out


def check(work):
    """1) PP 20-39: every set-up routine in PP's own files has the donor's shape for its kind, so the donor's code
    stands in for it. 2) MoA picks: every type MoA sets up is of a kind the donor has."""
    ok = True
    shapes = {}
    for k in range(4):
        code, routines = donor_routines(work, k)
        for kind, p in routines.items():
            shapes[(k, kind)] = routine_shape(code, PP_BASE[k], p)
    for s in range(20, 40):
        classes, got = needs(work, "pp-disc", s, 13, PP_BASE)
        for t, uses in sorted(got.items()):
            for k, c, sh in uses:
                kind = KIND_OF.get(c)
                donor = [shapes[(k, kind)][0]] if (k, kind) in shapes else []
                if kind is None:
                    print("PP %d type %d: class %d set up by a routine the donor lacks" % (s, t, c))
                elif sh not in donor:
                    print("PP %d k %d type %d: class %d routine differs from the donor's" % (s, k, t, c))
                    ok = False
    for s in PICKS:
        classes, got = needs(work, "ma-disc", s, 14, MOA_BASE)
        used = used_types(entry(work, "ma-disc", "COM/FDAT", 5 * s + 4), 14)
        missing = sorted({c for uses in got.values() for _, c, _ in uses if c not in KIND_OF})
        print("MoA %d: types %s, set up on MoA: %s%s" % (
            s, classes, sorted({c for uses in got.values() for _, c, _ in uses}),
            "; NOT COVERED: %s" % missing if missing else ""))
        ok &= not missing and len(classes) <= TABLE_ROOM and max(used | {0}) < len(classes)
        pic, why = build_preview(work, s)
        if why:
            print("MoA %d: preview: %s" % (s, why))
            ok = False
    # 3) PP's own SELECT MAP pictures (MENU_TIM 52-71, stages 20-39) sit exactly where the cut MoA ones go.
    for st in range(20, 40):
        r = tim_rects(entry(work, "pp-disc", "MS/MENU_TIM", 52 + st - 20))
        if r is None or r[0] != PREVIEW_CLUT or r[2] != PREVIEW_IMG:
            print("PP %d: SELECT MAP picture not at the mapped spot (%r)" % (st, r and (r[0], r[2])))
            ok = False
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--out")
    ap.add_argument("--stage", type=int, nargs="*")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.check:
        sys.exit(0 if check(a.work) else 1)
    os.makedirs(a.out, exist_ok=True)
    lines = []
    for s in a.stage or PICKS:
        n = 40 + s - 20
        data = entry(a.work, "ma-disc", "COM/FDAT", 5 * s + 4)
        rtim = entry(a.work, "ma-disc", "COM/RTIM", s)
        if not data or not rtim:
            print("MoA stage %d: data or pictures missing from the MoA work pack" % s)
            continue
        first = u32(data, 0)
        if first != 80:
            print("MoA stage %d: first chunk is %d bytes, not 80: not a fight stage, skipped" % (s, first))
            continue
        sprite, camera = moa_table(a.work, SPRITE, s), moa_table(a.work, CAMERA, s)
        if sprite is None or camera is None:
            print("MoA stage %d: MoA's versus / replay engine not as mapped, skipped" % s)
            continue
        body = data[4 + first:]
        body += bytes(-len(body) % 2048)                  # whole sectors, as a disc read leaves them
        files = {"a2-e%03d.bin" % (5 * n + 4): body, "a1-e%03d.bin" % n: rtim}
        classes = type_classes(data, 14)
        for k in range(4):
            code, problems = build_code(a.work, k, classes)
            if problems:
                print("MoA stage %d, k %d: %s" % (s, k, "; ".join(problems)))
                break
            files["a2-e%03d.bin" % (5 * n + k)] = code
        else:
            pic, why = build_preview(a.work, s)
            if pic:
                files["preview-%d.tim" % n] = pic
            else:
                print("MoA stage %d: %s; SELECT MAP keeps the last picture" % (s, why))
            for name, b in files.items():
                with open(os.path.join(a.out, name), "wb") as f:
                    f.write(b)
            lines.append("%d %d %d\n" % (n, sprite, camera))
            print("MoA stage %d -> recomp stage %d: %d files" % (s, n, len(files)))
    if lines:
        with open(os.path.join(a.out, "moa-stages.txt"), "w") as f:
            f.write("# stage sprite-pool replay-camera (made by moa_stage_pack.py from your MoA disc)\n")
            f.writelines(lines)


if __name__ == "__main__":
    main()
