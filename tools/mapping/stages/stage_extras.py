#!/usr/bin/env python3
"""Round 3 topic 5 checks on the stage files (read-only; prints counts and record fields, nothing is stored).

Reads the player's extracted work packs (pp-disc/, ma-disc/ after setup.py) from the folder in ACG_WORK.
Notes: docs/research/mapping/stages.md §5b. Don't commit the output.

  python3 -I stage_extras.py moa-extra     # MoA fight stages: the extra front chunk (count, non-empty entries)
  python3 -I stage_extras.py chunks        # PP fight stages: chunk 4 size, chunk 10 records in use, chunk 12 records
  python3 -I stage_extras.py classes       # PP fight stages: per object type its class, draw flags, init per engine
  python3 -I stage_extras.py files         # FDAT / RTIM entry counts, and what 5 x stage + k hits for stage 40, 41
"""
import os, struct, sys

W = os.environ.get("ACG_WORK", ".").rstrip("/") + "/"
ROOT = {"pp": W + "pp-disc/", "ma": W + "ma-disc/"}
NCHUNK = {"pp": 13, "ma": 14}
u16 = lambda d, o: struct.unpack_from("<H", d, o)[0]
u32 = lambda d, o: struct.unpack_from("<I", d, o)[0]


def entry(g, arc, e):
    p = ROOT[g] + "unpacked/GG/COM/%s/%03d.bin" % (arc, e)
    return open(p, "rb").read() if os.path.exists(p) else b""


def raw_chunks(g, s):
    d, o, out = entry(g, "FDAT", 5 * s + 4), 0, []
    for _ in range(NCHUNK[g]):
        n = u32(d, o); out.append(d[o + 4:o + 4 + n]); o += 4 + n
    return out


def chunks(g, s):
    return raw_chunks(g, s)[NCHUNK[g] - 13:]


def main(cmd=""):
    if cmd == "moa-extra":
        for s in range(20, 40):
            x = raw_chunks("ma", s)[0]
            n = u32(x, 0); used = sum(1 for i in range(n) if u32(x, 4 + 4 * i) > 4) if len(x) >= 4 + 4 * n else "?"
            print("MoA", s, "bytes", len(x), "entries", n, "non-empty", used)
    elif cmd == "chunks":
        for s in range(20, 40):
            c = chunks("pp", s)
            k10 = sum(1 for i in range(len(c[10]) // 14) if u16(c[10], 14 * i + 6) != 0xFFFF)
            k12 = sum(1 for i in range(len(c[12]) // 40) if u16(c[12], 40 * i + 6) != 0xFFFF)
            print("PP", s, "chunk4 bytes", len(c[4]), "chunk10 used", k10, "chunk12 records", k12)
    elif cmd == "classes":
        for s in range(20, 40):
            c = chunks("pp", s); t = c[8]
            code = {k: entry("pp", "FDAT", 5 * s + k) for k in (0, 1, 2)}
            for ti in range(u32(t, 0)):
                h = struct.unpack_from("<12H", t, 4 + 24 * ti)
                n = sum(1 for i in range(512) if struct.unpack_from("<h", c[9], 32 * i + 6)[0] == ti)
                ini = ["yes" if len(f) > 0xA4 + 4 * ti and u32(f, 0xA0 + 4 * ti) else "-" for f in
                       (code[1], code[2], code[0])]
                print("PP", s, "type", ti, "class", h[3], "flags 0x%04X" % h[0], "objects", n,
                      "init VS/arena/link", "/".join(ini))
    elif cmd == "files":
        for g in ("pp", "ma"):
            for arc in ("FDAT", "RTIM"):
                n = len([f for f in os.listdir(ROOT[g] + "unpacked/GG/COM/" + arc) if f.endswith(".bin")])
                print(g, arc, "entries", n)
        for s in (40, 41):
            print("stage", s, "-> FDAT", [5 * s + k for k in range(5)], "RTIM", s)
    else:
        print(__doc__)


if __name__ == "__main__":
    main(*(sys.argv[1:2]))
