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

## Shot down: the branch on +0x49 (read 2026-12-17)

Object byte +0x49 is the engine's "alive" byte (255 = alive; Phantasma keeps it at +0x40). The ship's damage
routine (m3 `0x800A1B58`, m13 `0x800A48EC`) starts the engine's dying sequence (`0x8007B024`) when AP is 0, and
that is what makes +0x49 something other than 255. While M+0x12 is 0xFFFF (the fight is still held) the routine
gives the damage back instead, so the ship can't be shot down while it carries the player.

Once +0x49 is not 255 the per-tick routine plays no more keys. Each pass it:

1. looks up the ceiling over the ship (`0x8007302C`, into +0x2E; 0x7FFF if none);
2. adds 50 to y (y grows downward, so the ship **falls** 50 a pass; the earlier note here said "climbs");
3. once y has reached the floor height kept in +0x2C, sets +0x49 to 0 (on the ground);
4. steps the dying sequence (`0x8007B0D8`) with the ship's explosion table (m3 `0x800AB0D0`, m13 `0x800AABB8`,
   Toll-Keeper's ship `0x800AB208`); when that reports the end, the ship removes itself (`0x8007EE04`).

So this is the ordinary "destroyed" state every MoA unit has (`enemy-units.md`), with a fall added. Nothing here
is needed to fly the ship in.

## Mission 13's camera show during the drop (`0x800A409C`, read 2026-12-17)

Called every pass by m13's ship while word `0x800AABB4` is set (from load until the let-go key clears it). Two
tracks of 8 steps, 16 bytes a step, at `0x800AA9C4`: track 0 writes the camera's own spot (`0x801EAA44`), track 1
the spot it looks at (`0x801EAA4C`). On the disc the tracks are at FDAT 65 +0x9BF4 (track 0) and +0x9C74 (track 1). Missions 3 and 5 have no
such show (their ship routine has no such call). Clocks at `0x800AAAC4`, step numbers at `0x800AAACC` (start at -1).

| Step field | Meaning |
|---|---|
| +0 | 0 = leave the camera value alone, 1 = jump to the target, 2 = ease toward it (each pass: gap >> the +4 shift) |
| +1, +2 | what the target hangs on: 1 = map point number +2, 2 = the object of placement number +2, else nothing |
| +4 | ease shift |
| +6 | length in passes (-1 = the track is over) |
| +8, +0xA, +0xC | x / y / z added to the anchor |

| Track | Step | Does |
|---|---|---|
| camera | 1 | jumps to the drop ship (placement 15) + (-750, -300, 0), 200 passes |
| camera | 2 | eases (shift 5) to the ship + (2000, -1500, -1500), 100 passes |
| camera | 3 | holds, 999 passes |
| look-at | 1 | jumps to truck placement 5, 100 passes |
| look-at | 2 | eases (shift 5) to map point 26, 120 passes |
| look-at | 3 | eases (shift 5) to the drop ship, 150 passes |
| look-at | 4 | holds, 999 passes |

So the camera first shows the trucks from beside the ship, pans along the road, then turns back to the ship
before the player is lowered. It is show only: it moves nothing but the camera.

## Toll-Keeper's ship (m3 type 2, read 2026-12-17)

Handler `0x800A22E0`, per-tick `0x800A1CDC`, damage `0x800A2268`. The same key player as the player's ship
(same blending, same order of a pass, same shot-down branch) with **18-byte keys** at `0x800AB0F8`: one byte was
put in after the action, so everything behind it sits one byte later.

| Field | Meaning |
|---|---|
| +0x02 | vertical speed a pass (positive = down) |
| +0x04 | forward speed a pass |
| +0x08 | length in passes |
| +0x0A | action (0, 1, 2 or 9) |
| +0x0B | **the action's argument: a placement number** (255 = none) |
| +0x0C | radio line: index into the table at `0x800AB22C` (148, 151); 255 in every key, so this ship says nothing |
| +0x0D, +0x0E | camera angle bytes |
| +0x0F | sound said once as the key starts |
| +0x10 | animation of the ship's model, 0-4 |

| Key | Passes | Vertical | Forward | Action | Arg | Sound | Anim | Camera | What it is |
|---|---|---|---|---|---|---|---|---|---|
| 0 | - | 0 | 100 | 0 | - | - | 0 | 127 / 253 | starting values only |
| 1 | 20 | 0 | 100 | 0 | - | - | 0 | 127 / 253 | flies in |
| 2 | 40 | 0 | 100 | 0 | - | - | 0 | 127 / 253 | |
| 3 | 80 | 0 | 50 | 0 | - | - | 0 | 110 / 255 | slows |
| 4 | 40 | 26 | 0 | 0 | - | - | 1 | 100 / 0 | stops and sinks |
| 5 | 40 | 0 | 0 | 0 | - | - | 1 | 100 / 0 | settles |
| 6 | 40 | 0 | 0 | 0 | - | - | 3 | 100 / 0 | |
| 7 | 20 | 0 | 0 | 0 | - | 183 | 3 | 100 / 0 | |
| 8 | 15 | 0 | 0 | 1 | 5 | - | 3 | 100 / 0 | makes and lowers Toll-Keeper (placement 5) |
| 9 | 19 | 0 | 0 | 9 | - | - | 4 | 100 / 0 | |
| 10 | 1 | 0 | 0 | 2 | - | - | 4 | 100 / 0 | lets go |
| 11 | 40 | -26 | 8 | 9 | - | - | 2 | 127 / 254 | climbs away |
| 12 | 40 | -14 | 50 | 9 | - | - | 2 | 127 / 253 | |
| 13 | 120 | -5 | 100 | 9 | - | - | 0 | 127 / 252 | |
| 14 | 900 | -3 | 200 | 9 | - | - | 0 | 127 / 251 | flies off |

The movement is the player's ship key for key; the differences are in what it carries:

- **Action 0 does nothing here.** The ship carries nobody on the way in: Toll-Keeper does not exist until key 8.
- **Action 1 (key 8, argument 5), every pass of the key:** if placement 5 is not made yet (first byte of its
  placement record), it is made (`0x8007ECEC`); the placement's flag 0x40 ("held back") is cleared; its object is
  put at the ship's x / y / z and floor height; its clock +0x4C is set to 20, its think byte +0x4A and state +0x45
  to 0x4B, its +0x46 to 0xC0; the ship's +0x32 gets bit 4. Then the same quickening drop as the player's: the
  object's +0xD6 gains 256 a pass and its y gains +0xD6 / 64, and the engine's per-object update (`0x8007E238`) is
  run on it. Because the position is set from the ship again on every pass, the y gain does not add up from pass
  to pass: over the key's 15 passes Toll-Keeper hangs 4, 8 ... 60 below the ship, then falls by itself.
- **Action 2 (key 10):** clears the ship's +0x32 bit 4. Nothing else: the player keeps control all through (this
  ship is made by cutscene 1 in the middle of the fight), so no M+0x12 and no camera hand-back here.
- **Action 9:** as the player's ship, removed past +/-32,000.
- The camera routine (`0x80052D88`) is called every pass as for the player's ship.

## Not read

- Which animation value is which door / hatch move (not matched to the model).

## For an engine

Play keys 1-13 with the blending rule, carry the player with action 0, lower with action 1, hand over control on
the action-2 pass, and remove the ship past +/-32,000. The fight is held from load until that pass.
