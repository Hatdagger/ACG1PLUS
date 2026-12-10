#!/usr/bin/env python3
"""Build a Project Phantasma VERSUS stage code file (FDAT 5s + 1) from the same stage's ARENA file (FDAT 5s + 2).

Phantasma has arena code but no versus code for stages 30-39, so those stages can't be played in versus. The two
kinds of file are the same code built for two places: the arena file loads at 0x800956F0 and calls the arena engine
(FDAT 205), the versus file loads at 0x8008F5D0 and calls the versus engine (FDAT 204). This tool moves the file and
swaps every engine address for its versus twin (table below; how it was found: docs/research/mapping/stages-picked.md §6).
It refuses a file that uses an engine address not in the table.

Runs on the player's PC on their own disc (work pack unpacked by setup.py); writes the new file to --out and never
anywhere in this repo. Self-test: `--check` converts the six stages that have both files on the disc and compares,
then builds each one's versus replay file (FDAT 5s + 3, loads at 0x8008F828, calls FDAT 206) from that and compares.

  python3 -I arena_to_vs.py --work <folder with pp-disc/> --check
  python3 -I arena_to_vs.py --work <folder with pp-disc/> --stage 35 --out <folder> [--replay]   # writes a2-e<5s+1>.bin (and a2-e<5s+3>.bin); put them in content/pp-stages/
"""
import argparse, os, struct, sys

VS, ARENA = 0x8008F5D0, 0x800956F0
SPAN = 0x2000                        # stage code files are 4 or 6 KB
MEMOPS = {9, 32, 33, 34, 35, 36, 37, 38, 40, 41, 42, 43, 46, 50, 58}

# arena engine (FDAT 205) -> versus engine (FDAT 204). Calls learned from stages 20, 23, 24, 25, 28, 29 (both files
# on the disc); the last three rows by code match (stages-picked.md §6).
CALLS = {
    0x8004B97C: 0x8004B4BC, 0x8004C1DC: 0x8004BD44, 0x8006BCF8: 0x8006A128, 0x8006CFDC: 0x8006B40C,
    0x80070918: 0x8006ED48, 0x800711DC: 0x8006F60C, 0x80071950: 0x8006FD80, 0x80071E5C: 0x8007028C,
    0x800881A0: 0x80082DF4, 0x80088434: 0x80083088, 0x800885E0: 0x80083234, 0x80088F8C: 0x80083BE0,
    0x80089334: 0x80083F88, 0x8008A51C: 0x80085170, 0x8008B640: 0x80086294, 0x8008B8B8: 0x8008650C,
    0x8008BA7C: 0x800866D0, 0x8008BC24: 0x80086878,
    0x8006BDB0: 0x8006A1E0, 0x8008C048: 0x80086C9C,
}
DATA = {
    0x800956E2: 0x8008F5C2, 0x80193A70: 0x80199C90, 0x801CAF58: 0x801D1318, 0x801CB258: 0x801D1618,
    0x801D1C70: 0x801D8030, 0x801D1D20: 0x801D80E0,
    0x801E9AF8: 0x801E8480,
    0x8019A008: 0x801A03A0,   # table base + fixed offset (stage 20)
}
# versus engine (FDAT 204) -> versus replay engine (FDAT 206), learned from stages 20-29 (both files on the disc).
# The replay file loads at 0x8008F828. Every versus address above that a built file uses is among these.
REPLAY, REPLAY_CALLS, REPLAY_DATA = 0x8008F828, {
    0x8004B3E8: 0x8004B244, 0x8004B4BC: 0x8004B434, 0x8004BD44: 0x8004BC94, 0x8006A128: 0x8006A0CC,
    0x8006A1E0: 0x8006A184, 0x8006B40C: 0x8006B3B0, 0x8006ED48: 0x8006ECEC, 0x8006EDB0: 0x8006ED54,
    0x8006F60C: 0x8006F5B0, 0x8006FD80: 0x8006FD24, 0x8007028C: 0x80070230, 0x80082DF4: 0x80083074,
    0x80083088: 0x80083308, 0x80083234: 0x800834B4, 0x80083BE0: 0x80083E60, 0x80083F88: 0x80084208,
    0x80085170: 0x800853F0, 0x80086294: 0x80086514, 0x8008650C: 0x8008678C, 0x800866D0: 0x80086950,
    0x80086878: 0x80086AF8, 0x80086C9C: 0x80086F1C,
}, {
    0x8008F5C2: 0x8008F81A, 0x80199C90: 0x80189EF0, 0x801B46F0: 0x801A47B0, 0x801D1318: 0x801C13D8,
    0x801D1618: 0x801C16D8, 0x801D8030: 0x801C80F0, 0x801D80E0: 0x801C81A0, 0x801D80E8: 0x801C81A8,
    0x801D8250: 0x801C8310, 0x801E8480: 0x801D8518,
    0x801A03A0: 0x80190488,   # table base + fixed offset (stages 20, 21)
}
ENGINE = (0x80049000, 0x8008F000)
P = {"src": ARENA, "dst": VS, "calls": CALLS, "data": DATA}   # the step convert() does now


def writes(y):
    """Register an instruction writes (0 = none / unknown)."""
    op = y >> 26
    if op == 0:
        return (y >> 11) & 31
    if op in (8, 9, 10, 11, 12, 13, 14, 15, 32, 33, 34, 35, 36, 37, 38):
        return (y >> 16) & 31
    if op == 3:
        return 31
    return 0


def move(a):
    """New address for an arena-side address, or None if it is not one we move."""
    if P["src"] <= a < P["src"] + SPAN:
        return a - (P["src"] - P["dst"])
    return P["data"].get(a)


def lui_fix(w, out, bad, i):
    """Follow a lui through the instructions after it: the register holds a high half ("hi"), then maybe a whole
    address (after addiu), then maybe address + index (after addu). Every load / store / addiu that adds a
    displacement to one of these is fixed so that it reaches the versus twin of the arena address."""
    x = w[i]
    lui_rt = (x >> 16) & 31
    regs = {lui_rt: ("hi", (x & 0xFFFF) << 16)}
    lui_live = True
    newhi, stop_after = None, None
    for j in range(i + 1, min(i + 40, len(w))):
        if j == stop_after:                         # code after a jump is reached from elsewhere: only a
            regs = {r: v for r, v in regs.items() if v[0] == "hi"}   # hoisted high half can still be live
            if lui_live:                                             # the lui's register, if only addiu changed it
                regs[lui_rt] = ("hi", (x & 0xFFFF) << 16)
            stop_after = None
            if not regs:
                break
        y, o2 = w[j], w[j] >> 26
        if o2 == 2 or (o2 == 0 and (y & 0x3F) == 8):     # j / jr: straight-line code ends after the delay slot
            stop_after = j + 2
        dest = writes(y)
        if o2 in MEMOPS and ((y >> 21) & 31) in regs:
            kind, a0 = regs[(y >> 21) & 31][:2]
            lo = (y & 0xFFFF) - (0x10000 if y & 0x8000 else 0)
            a = (a0 + lo) & 0xFFFFFFFF
            if kind == "hi":
                n = move(a)
                if n is None and 0x80090000 <= a < 0x80200000:
                    bad.append((j * 4, "data", a))
                if n is None:
                    n = a
                if newhi is None:
                    newhi = (n + 0x8000) >> 16
                    out[i] = (x & 0xFFFF0000) | newhi
                nlo = n - (newhi << 16)
                if not -0x8000 <= nlo < 0x8000:
                    bad.append((j * 4, "split", a))
                else:
                    out[j] = (y & 0xFFFF0000) | (nlo & 0xFFFF)
                if o2 == 9 and dest:
                    regs[dest] = ("base", a, n)
                    continue
            else:                                  # base or base + index: a0 = arena base, regs[..][2] = its twin
                nb = regs[(y >> 21) & 31][2]
                n = move(a)
                if n is not None:
                    out[j] = (y & 0xFFFF0000) | ((n - nb) & 0xFFFF)
                elif abs(lo) >= 0x1000:
                    bad.append((j * 4, "table", a))
        elif o2 == 0 and (y & 0x3F) == 0x21 and dest:      # addu: pointer + index keeps the base
            rs, rt2 = (y >> 21) & 31, (y >> 16) & 31
            src = regs.get(rs) or regs.get(rt2)
            if src and src[0] == "base":
                regs[dest] = ("index",) + src[1:]
                continue
        if dest == lui_rt and not (o2 == 9 and ((y >> 21) & 31) == lui_rt):
            lui_live = False
        if dest in regs:
            del regs[dest]
        if not regs:
            break


def convert(arena, src=ARENA, dst=VS, calls=CALLS, data=DATA, arms=None):
    """arms: positions the arena step moved by the switch-arm rule; the replay step moves the same ones."""
    P.update(src=src, dst=dst, calls=calls, data=data)
    moved_arms = []
    w = list(struct.unpack("<%dI" % (len(arena) // 4), arena))
    out, bad = list(w), []
    for i, x in enumerate(w):
        op = x >> 26
        if op in (2, 3):
            t = 0x80000000 | ((x & 0x3FFFFFF) << 2)
            if src <= t < src + SPAN:
                t -= src - dst
            elif ENGINE[0] <= t < ENGINE[1]:
                if op == 3 and t in calls:
                    t = calls[t]
                else:
                    bad.append((i * 4, "call", t)); continue
            out[i] = (x & 0xFC000000) | ((t >> 2) & 0x3FFFFFF)
        elif op == 15:
            lui_fix(w, out, bad, i)
        elif src <= x < src + SPAN:
            out[i] = x - (src - dst)
    # Switch arms: a lui 0x8009 hoisted above a jump table serves loads in arms the walk above can't follow.
    # An untouched displacement that, added to 0x80090000, lands inside this file is moved the same way
    # (the versus file's high half is 0x8009 too). Seen once on the disc (stage 20 +0x7F4).
    for i, x in enumerate(w):
        if (x >> 26) not in MEMOPS:
            continue
        lo = (x & 0xFFFF) - (0x10000 if x & 0x8000 else 0)
        a = 0x80090000 + lo
        if (arms is None and out[i] == x and src == ARENA and ARENA <= a < ARENA + len(arena)) or (arms and i in arms):
            out[i] = (x & 0xFFFF0000) | ((a - (src - dst) - 0x80090000) & 0xFFFF)
            moved_arms.append(i)
    convert.arms = moved_arms
    return struct.pack("<%dI" % len(out), *out), bad


def fdat(work, e):
    p = os.path.join(work, "pp-disc", "unpacked", "GG", "COM", "FDAT", "%03d.bin" % e)
    return open(p, "rb").read() if os.path.exists(p) else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--stage", type=int)
    ap.add_argument("--out")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--replay", action="store_true", help="also write the versus replay file (FDAT 5s + 3)")
    a = ap.parse_args()
    if a.check:
        ok = True
        for s in (20, 23, 24, 25, 28, 29):
            got, bad = convert(fdat(a.work, 5 * s + 2))
            want = fdat(a.work, 5 * s + 1)
            # the file's last word differs between every arena / versus pair on the disc (a build leftover `guess`,
            # nothing found that reads it); it is not compared
            diff = [i for i in range(0, len(want) - 4, 4) if got[i:i + 4] != want[i:i + 4]]
            print("stage %d: %d words differ from the disc's versus file (last word not compared), %d unknown addresses"
                  % (s, len(diff), len(bad)))
            ok &= not diff and not bad
            rep, bad = convert(got, VS, REPLAY, REPLAY_CALLS, REPLAY_DATA, convert.arms)
            want = fdat(a.work, 5 * s + 3)
            diff = [i for i in range(0, len(want) - 4, 4) if rep[i:i + 4] != want[i:i + 4]]
            print("stage %d: replay built from that: %d words differ (last word not compared), %d unknown addresses"
                  % (s, len(diff), len(bad)))
            ok &= not diff and not bad
        sys.exit(0 if ok else 1)
    src = fdat(a.work, 5 * a.stage + 2)
    if src is None:
        sys.exit("no arena file for stage %d" % a.stage)
    got, bad = convert(src)
    if bad:
        sys.exit("stage %d uses engine addresses not in the table: %s" % (a.stage, ", ".join("%s 0x%08X" % (k, v) for _, k, v in bad)))
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "a2-e%03d.bin" % (5 * a.stage + 1)), "wb") as f:
        f.write(got)
    print("stage %d: versus file written (%d bytes)" % (a.stage, len(got)))
    if a.replay:
        rep, bad = convert(got, VS, REPLAY, REPLAY_CALLS, REPLAY_DATA, convert.arms)
        if bad:
            sys.exit("stage %d replay: addresses not in the table: %s" % (a.stage, ", ".join("%s 0x%08X" % (k, v) for _, k, v in bad)))
        with open(os.path.join(a.out, "a2-e%03d.bin" % (5 * a.stage + 3)), "wb") as f:
            f.write(rep)
        print("stage %d: versus replay file written" % a.stage)


if __name__ == "__main__":
    main()
