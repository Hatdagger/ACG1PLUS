# The drop ship (MoA missions 3, 5 and 13)

Read from the Master of Arena (US) disc on 2026-12-10, unattended run. Missions 3, 5 and 13 carry the player in
on the same drop ship. Its handler and per-tick routine were already known to be one shared piece of code (the
specs `moa-m03.json` type 1, `moa-m05.json` type 4, `moa-m13.json` type 4). This page decodes what the specs
left "listed by address only": how the key table moves the ship, lowers the player and lets go, so an engine can
fly the ship from the table instead of a stand-in.

Addresses are mission 3's (module FDAT 15, loaded at `0x800A0DD0`); m5 (FDAT 25) and m13 (FDAT 65) have the
same code at other addresses. Per-tick routine: m3 `0x800A1600`.

## The key table

16 bytes a key. Key 0 is only the starting values; the ship begins on key 1. Read from the disc:

| Field | Meaning (read from the per-tick routine) |
|---|---|
| +0x00 | not used by the per-tick routine (0 in every key) |
| +0x02 | vertical speed a pass (positive = down, the PS1's y) |
| +0x04 | forward speed a pass, along the ship's facing (object +0x12) |
| +0x08 | length of the key in passes |
| +0x0A | action (0, 1, 2 or 9; below) |
| +0x0B | radio line: index into the mission's line table (255 = none); said once as the key starts |
| +0x0C, +0x0D | the engine sound's volume and a second sound byte (below; first read as camera angles, corrected 2026-12-17) |
| +0x0E | sound said once as the key starts (0 = none) |
| +0x0F | animation of the ship's model, 0-4 (below) |

**Blending.** Speeds and the two sound bytes are not stepped: on every pass of a key the value used is
`this key's value + (previous key's value - this key's value) x passes left / key length`, so each value slides
from the previous key's to this key's over the key's length. The forward speed is turned by the facing into an x
and z step (sine and cosine in 4096ths); the vertical speed is added to y. After moving, the ship's floor
height (object +0x16) is looked up again.

**Order of a pass.** When the key's counter (object +0x4C) is 0 the next key starts (key number in +0x4B,
counter = its length, its line and sound are said). Then the ship moves, its engine sound is set, the animation runs,
the action runs, and the counter goes down by one.

## Mission 3's keys (m5's are the same bytes)

| Key | Passes | Vertical | Forward | Action | Line | Sound | Anim | What it is |
|---|---|---|---|---|---|---|---|---|
| 1 | 20 | 0 | 100 | 0 | - | - | 0 | flies in |
| 2 | 40 | 0 | 100 | 0 | 0 (148) | - | 0 | the briefing line |
| 3 | 80 | 0 | 50 | 0 | - | - | 0 | slows |
| 4 | 40 | 26 | 0 | 0 | - | - | 1 | stops and sinks |
| 5 | 40 | 0 | 0 | 0 | - | - | 1 | settles (vertical slides to 0) |
| 6 | 40 | 0 | 0 | 0 | 1 (151) | - | 3 | "Combat system engaged" |
| 7 | 20 | 0 | 0 | 1 | - | 183 | 3 | lowers the player |
| 8 | 1 | 0 | 0 | 2 | - | - | 3 | lets go |
| 9 | 20 | 0 | 0 | 9 | - | - | 4 | |
| 10 | 40 | -26 | 8 | 9 | - | - | 2 | climbs away |
| 11 | 40 | -14 | 50 | 9 | - | - | 2 | |
| 12 | 120 | -5 | 100 | 9 | - | - | 0 | |
| 13 | 900 | -3 | 200 | 9 | - | - | 0 | flies off |

Speeds in the table are the key's end values; with blending, key 4 for example goes from 50 forward / 0 down to
0 forward / 26 down over its 40 passes. Sound bytes (+0x0C, +0x0D): 127 / 253 on keys 1-2, 110 / 255 on key 3,
100 / 0 on keys 4-9, then 127 / 254, 253, 252, 251.

**Mission 13 differs in two keys, not one:** key 1 lasts **140** passes and key 2 **20** (m3 / m5: 20 and 40).
So line 92 (m13's first line) starts about 141 passes in, line 151 (key 6) about 321 and the let-go (key 8)
about 381 (keys 1-7 add up to 380; an earlier "261" here was a slip, corrected 2026-12-17). The spec `moa-m13.json` says only
key 1 changes; this corrects it (all other bytes of the 14 keys compared equal). Its line table is 92, 151.

## The actions

- **0, carrying:** every pass the player is put at the ship's x / y / z (the player object, `0x801E65E8`
  +0xC68..+0xC6C) and takes its floor height; the ship's y is kept in its +0x110 for action 1.
- **1, lowering:** the player keeps the ship's x / z. A counter in the ship's +0xD6 gains 256 a pass and the
  player's y is the kept y plus counter / 64, kept again each pass, so the player drops a little faster every
  pass (4, 8, 12 ... a pass: about 840 down over the key's 20 passes). The player's +0xC92 is set to 0 and +0xC96
  to 1 (meaning not read; likely "falling").
- **2, let go:** player byte +0xCAA = 0x4B; the missions-engine word M+0x0C loses bits 0x2400 (the fight's hold);
  the camera flag (`0x801EAA28` +8) loses bit 1, giving the camera back; 8 bytes of the ship (+0xD4..+0xDB) are
  copied to the player's +0xD34; **M+0x12 = 0xFFFE**. The mission hook turns 0xFFFE into control (as the specs
  say). This answers the specs' open question: the let-go key is the one that writes it, on its single pass.
- **9, flying off:** the ship removes itself (`0x8007EE04`) once x or z is past +/-32,000.

## Engine sound and animation

- **Not a camera: the ship's engine sound** (corrected 2026-12-17). Each pass `0x80052D88` is called with
  0xB5 = **sound 181**, the ship's position, the blended byte +0x0C as its **volume** (127 flying in, 110, then
  100 while it hovers, 127 again flying off), the blended byte +0x0D as the last word (253 … 255, 0, 254 … 251:
  small steps around 0, a pitch shift `guess`) and 13,000 / 14,000 as the distances it is heard from (m3
  `0x800A186C`-`0x800A188C`). It is the same routine the floating mine's blast uses for sound 6 at volume 127
  (`0x8008E738`, `last-seven-needs.md`) and `engine-routines.md` lists it as "3D sound volume by distance". So
  the key table's two "camera angle bytes" are sound bytes; the ship's keys hold no camera move. The camera is
  still held from load until the let-go (the flag at `0x801EAA28` +8, below); where it looks meanwhile was not
  read.
- **Animation +0x0F:** 0 none; 1-4 start one of the model's animations through `0x80054AC8` (two animations, each
  one way or back) and step it (`0x80054DD4`). On two of them, once the animation has ended (`0x80054D24`), sound
  182 is played. Which value is which door / hatch move was not matched to the model.

## Mission 13's camera script during the drop (read from the disc 2026-12-17)

Mission 13's ship routine also calls `0x800A409C` on every pass from load until the let-go (while word
`0x800AABB4` is set). It **is** a camera move, now decoded: a small player with **two tracks** of up to 8 steps,
16 bytes a step (track 0 at `0x800AA9C4`, track 1 at `0x800AAA44`; FDAT 65 +0x9BF4 / +0x9C74), each writing one
x / y / z triple in the mission camera block: track 0 → `0x801EAA44`, track 1 → `0x801EAA4C`. Track 1's spots sit
exactly on things and track 0's sit off to the side, so track 0 is taken to be **where the camera is** and track
1 **what it looks at** (`guess` from that shape; the routine that reads the two triples was not followed).

| Byte | Meaning |
|---|---|
| +0 | 0 = leave the triple alone; 1 = set it; 2 = move it toward the spot by (difference >> shift) a pass |
| +1, +2 | the spot: 1 = map point n; 2 = the object of placement n (where it is this pass) |
| +4 u16 | the shift for mode 2 |
| +6 s16 | length in passes (−1 ends the track) |
| +8 … +0xC | x, y, z added to the spot |

| Track | Step | Passes | Does |
|---|---|---|---|
| 0 (camera) | 0 | 200 | set: the drop ship (placement 15) + (−750, −300, 0) |
| | 1 | 100 | ease (shift 5): the drop ship + (2,000, −1,500, −1,500) |
| | 2 | 999 | hold |
| 1 (looks at) | 0 | 100 | set: the middle truck (placement 5) |
| | 1 | 120 | ease (shift 5): map point 26 (by the tunnel end of the trucks' route) |
| | 2 | 150 | ease (shift 5): the drop ship (placement 15) |
| | 3 | 999 | hold |

So for the 381 passes of mission 13's drop the camera rides beside the ship, watches the trucks, swings to the
tunnel they are heading for, then back to the ship, and pulls out wide from pass 200. Missions 3 and 5 have no
such script (their routine has no such call). Clocks at `0x800AAAC4`, step numbers at `0x800AAACC`, two words each.

## Not read

- The branch taken when the ship's +0x49 is not 255: it climbs 50 a pass until its +0x2C height and is removed
  when out of the area table at `0x800AB0D0`. Likely the ship's own "destroyed" or start-up state; not followed.
- Toll-Keeper's ship (m3 type 2, 18-byte keys at `0x800AB0F8`): the same player; not tabled here.

## For an engine

Play keys 1-13 with the blending rule, carry the player with action 0, lower with action 1, hand over control on
the action-2 pass, and remove the ship past +/-32,000. The fight is held from load until that pass.
