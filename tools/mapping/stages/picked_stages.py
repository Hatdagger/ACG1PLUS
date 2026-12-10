#!/usr/bin/env python3
"""The owner's picked fight stages (PP and MoA): files, start spots, light sets, stage-code engine calls.

Read-only. Reads the player's extracted work packs (pp-disc/, ma-disc/ after setup.py) from the folder in ACG_WORK and
prints numbers only (sectors, sizes, checksums, positions, counts). Don't commit its output.
Notes: docs/research/mapping/stages-picked.md.

  python3 -I picked_stages.py files     # per stage: code files present, data file sector/size/sha256, RTIM, menu picture
  python3 -I picked_stages.py starts    # the two start spots (chunk 12 records 1, 2), light sets used, object classes
  python3 -I picked_stages.py lights    # light sets that differ between PP (FDAT 200 chunk 7) and MoA (FDAT 205 chunk 7)
  python3 -I picked_stages.py calls     # engine calls in MoA stage code files and their PP match (maps/moa-to-pp-functions.tsv)
"""
import collections, hashlib, os, re, struct, sys

W = os.environ.get("ACG_WORK", ".").rstrip("/") + "/"
ROOT = {"pp": W + "pp-disc/", "ma": W + "ma-disc/"}
NCHUNK = {"pp": 13, "ma": 14}
LIGHT_FILE = {"pp": 200, "ma": 205}
PICKS = [("ma", s) for s in (20, 21, 22, 24, 26, 28, 29, 32)] + [("pp", s) for s in (25, 26, 27, 28, 29, 31, 32, 34, 35)]
u32 = lambda d, o: struct.unpack_from("<I", d, o)[0]


def entry(g, arc, e):
    p = ROOT[g] + "unpacked/GG/%s/%03d.bin" % (arc, e)
    return open(p, "rb").read() if os.path.exists(p) else b""


def toc(g, arc):
    t = open(ROOT[g] + "unpacked/GG/%s/archive.toml" % arc).read()
    return {int(a): (int(b), int(c)) for a, b, c in re.findall(r"index = (\d+)\nsector = (\d+)\nsectors = (\d+)", t)}


def chunks(d, n):
    o, out = 0, []
    for _ in range(n):
        if o + 4 > len(d):
            break
        s = u32(d, o); out.append(d[o + 4:o + 4 + s]); o += 4 + s
    return out


def stage_chunks(g, s):
    return chunks(entry(g, "COM/FDAT", 5 * s + 4), NCHUNK[g])[NCHUNK[g] - 13:]


def light_sets(g):
    c = chunks(entry(g, "COM/FDAT", LIGHT_FILE[g]), 8)[7]
    return [c[44 * k:44 * k + 44] for k in range(32)]


def main(cmd):
    if cmd == "files":
        fd = {g: toc(g, "COM/FDAT") for g in ROOT}; rt = {g: toc(g, "COM/RTIM") for g in ROOT}
        mt = {g: toc(g, "MS/MENU_TIM") for g in ROOT}
        for g, s in PICKS:
            d = entry(g, "COM/FDAT", 5 * s + 4)
            code = "".join(str(k) if entry(g, "COM/FDAT", 5 * s + k) else "-" for k in range(4))
            pic = 52 + s - 20 if g == "pp" else 10 + s - 20
            print(g, s, "code k", code, "data FDAT", 5 * s + 4, "sector/sectors", fd[g][5 * s + 4], len(d),
                  hashlib.sha256(d).hexdigest()[:16], "RTIM", s, rt[g][s], "MENU_TIM", pic, mt[g].get(pic))
    elif cmd == "starts":
        for g, s in PICKS:
            c = stage_chunks(g, s)
            st = [struct.unpack_from("<20h", c[12], 40 * i) for i in (1, 2)]
            ls = sorted({c[7][52 * i + 0x28] for i in range(512)})
            t = c[8]; types = [struct.unpack_from("<12h", t, 4 + 24 * i) for i in range(u32(t, 0))]
            cls = collections.Counter(types[struct.unpack_from("<h", c[9], 32 * i + 6)[0]][3]
                                      for i in range(512) if struct.unpack_from("<h", c[9], 32 * i + 6)[0] >= 0)
            print(g, s, "starts", [(h[0], h[1], h[2], round(h[5] * 360 / 4096), h[7]) for h in st],
                  "light sets", ls, "classes", dict(cls), "vab", len(c[5]))
    elif cmd == "lights":
        a, b = light_sets("pp"), light_sets("ma")
        print("differ:", [k for k in range(32) if a[k] != b[k]])
    elif cmd == "calls":
        m = {}
        for line in open(ROOT["pp"] + "maps/moa-to-pp-functions.tsv"):
            p = line.rstrip("\n").split("\t")
            if len(p) > 4 and re.fullmatch(r"[0-9A-Fa-f]{8}", p[1]):
                m[int(p[1], 16)] = (p[3], p[4], p[6] if len(p) > 6 else "")
        for g, s in PICKS:
            if g != "ma":
                continue
            for k in range(4):
                d = entry("ma", "COM/FDAT", 5 * s + k)
                if not d:
                    continue
                tg = sorted({0x80000000 | ((u32(d, i) & 0x3FFFFFF) << 2) for i in range(0, len(d) - 3, 4)
                             if u32(d, i) >> 26 == 3})
                tg = [a for a in tg if a < 0x8008F000]       # outside the stage file itself
                print("MoA", s, "k", k, len(d), [(hex(a),) + m.get(a, ("?", "?", "?")) for a in tg])


if __name__ == "__main__":
    main(*(sys.argv[1:2] or ["files"]))
