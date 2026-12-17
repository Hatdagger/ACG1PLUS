# Draw distance

## What the player gets

Launcher, **SETTINGS > DISPLAY**:

| Row | Choices | Default | What it does |
|---|---|---|---|
| DRAW DISTANCE | ORIGINAL, FAR | ORIGINAL | FAR draws far parts of a stage and its objects from further away instead of letting them pop in as you get close, in fights and missions. Online versus is always ORIGINAL. |

At ORIGINAL nothing new runs: no instruction is changed and no hook is registered.

## What the game leaves out, and what FAR changes

Project Phantasma USA (SLUS-00670), fight engines FDAT 202-206 (all load at `0x800490D0`). Code
findings, read from the disc 2026-12-17; the routines are the ones in
`docs/research/mapping/renderer.md` ("Stage", "Distance cut-offs").

| What the original does | Where (202 missions / 203 / 204 VS / 205 arena / 206 VS replay) | FAR |
|---|---|---|
| **Stage area distance cut-off.** An area whose flag word (+0x30) has bit 12 set is drawn only while the eye is nearer than the area's own limit (+0x34 & 0xFFF). The test is `andi v0, v0, 1` after `srl v0, v0, 12` | `0x8005B1E0` / `0x8005AEA0` / `0x8005A200` / `0x8005C254` / `0x8005A638` | the bit reads as 0: no cut-off |
| **VS stage objects** are drawn only within 4,000 (`addiu a0, zero, 0xFA0`, the view test's far limit). The other engines pass 65,535 | 204 `0x8005E4D0` | 32,767 |
| **Mission objects**: when the area record the routine starts from (the eye's area, `guess`) has flag bit 14, objects are limited to that area's distance ((+0x34 & 0xFFF) << 4) | 202 `0x8005F2F0` | no limit (65,535, as everywhere else) |

These are `[mod_immediate]` sites in `game.toml` (group 1): the framework keeps the original
instruction as selector 0 and compiles the FAR one beside it; the plugin picks selector 1 only when
the launcher asked for FAR. Each address holds its word in exactly one of the 207 FDAT entries, and a
site is only changed where the whole word matches.

Left alone on purpose:
- **Screen-edge tests** (what is outside the picture). Nothing off screen can be seen, so dropping
  them would only fill the drawing memory. Widescreen already widens them (`docs/widescreen.md`).
- **Areas the stage itself hides** (flag bit 11, and neighbours hidden by another area's bit 8):
  these are how a stage closes doors and hides rooms behind walls, not distance.
- **The near / far model switch** (an area more than 1,300 away is drawn with its simpler model) and
  **fog** (far scenery fades to the stage's fog colour). Both are a look, not missing scenery, and
  the detailed models cost far more drawing memory. Possible later steps.
- The corner test that drops an area more than 16,384 behind the camera.

## Why it can't glitch the PlayStation side

Two fixed-size things could overflow when more is drawn:

1. **The drawing buffer.** Each frame's drawing commands go into a fixed buffer: 114,688 bytes in
   missions / arena, 135,168 in versus (both views). ACs and stage objects check for room and skip
   themselves; **the stage draw does not**. So the plugin (`game/acg_draw_distance.c`) sits at the
   entry of each engine's "draw one stage area" routine (`0x8005ABAC` / `0x8005A86C` / `0x80059BCC`
   / `0x8005BC20` / `0x8005A004`). For an area the original would have left out (it repeats the
   game's own distance test), it reads how full the buffer is (the record at render block +0x10C,
   +0x284 in versus: start, end, next free) and lets the area through only while 32 KB is still
   free for everything the original draws afterwards. Otherwise the area is left out, exactly as
   the original would. Areas the original draws are never touched.
2. **The ordering table** (8,192 depth slots; each polygon is filed by its distance). Far areas use
   the stage's far level, whose view is scaled down so distances stay small, and their slot is the
   average depth divided by 4 or more (`renderer.md` "Sorting"): the largest possible depth, 65,535,
   lands inside the table. Nothing to guard.

Stage objects check the buffer themselves, so the 512-object list needs no guard either.

## Tested in the sandbox (2026-12-17, headless, test disc image)

| Where | ORIGINAL buffer peak | FAR buffer peak | Notes |
|---|---|---|---|
| VS forest map (1st) | 77,040 of 135,168 | 80,112 | has areas with a distance cut-off; FAR draws them |
| VS cave map (5th) | 71,016 | 95,740 (71 %) | the same; the biggest change seen |
| VS, the other 8 maps | | up to 91,012 | all load and run with FAR; none has an area with a distance cut-off, so FAR draws nothing extra there |
| First mission (202) | 78,420 of 114,688 | 75,988 (66 %) | a far plateau the original leaves out is drawn (`draw-distance/mission1-original-vs-far.png` in the project files). The two runs' fights went differently, so these two peaks are not like for like |
| Guard forced (reserve raised to 114,688 on the cave map) | | 79,740 | extra areas held back, match keeps running |

Each run: start, then walk forward for 5 to 12 seconds. Not a full match or a full mission.

The peak is the game's own high-water mark (the value behind its "PRIM OVER" warning; 204
`0x800888BC`, 202 `0x8008D410`). Not seen on screen yet: arena (205), engine 203, VS replay (206),
later missions, and FAR together with 16:9. Same routines at other addresses, found by the same
word patterns.

### Testing

`ACG1PLUS_DRAW_DISTANCE=far` in the environment (the launcher sets it). The game prints
`[acg] draw distance far`, then once each `drawing areas the original leaves out` and, if the guard
ever acts, `buffer N of M bytes used, extra areas held back`. `ACG1PLUS_DRAW_DISTANCE_RESERVE=0x1C000`
(testing only, can only raise the reserve) makes the guard act on a small stage.
