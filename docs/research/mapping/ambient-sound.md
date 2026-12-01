# Ambient stage sound, high-altitude wind, water splashes (Project Phantasma)

Mapping, 2026-11-30. Disc **PP** (SLUS-00670) unless noted. Static read only, nothing run. VS engine = FDAT 204,
arena engine = FDAT 205, both load at `0x800490D0` (disc offset = address − `0x800490D0`). Stage files: FDAT
5 × stage + k (`stages.md` §1). Tool: `tools/mapping/stages/sound_boxes.py` (prints the table in §2; don't commit
its output). Sound ids, banks and play routines: `../sound-map.md` (MoA addresses; PP pairs given here).

## In plain words

- **Ambient sound and the wind are the same system: invisible "sound boxes" placed in the stage.** A sound box
  is a stage object (like the AI markers) with a box, a sound, a volume and a pitch. While the camera is inside
  the box the sound plays at full volume; outside, it fades out over a set distance. Nothing in the engine
  plays ambience by itself.
- **The wind is one huge box over the whole stage, starting a few thousand units above the ground.** Climb into
  it and the wind loop (sound 112) fades in; its pitch wobbles slowly so it sounds gusty. 10 of the 20 fight
  stages have one. Stages without a box are silent up high.
- **Other ambience**: four stages have low boxes at ground level with a hum or water sound (sounds 110 and 122).
- **The splash is not an ambient sound**: it is the footstep. Every stage knows the height of its water
  (special "flag 1" floor polygons). When an AC walks with its body crossing that height, each footstep
  spawns a splash effect and plays **stage sound 65** at the foot. On dry ground the walk makes no such sound.
- Each stage brings its own sound bank, so a stage only has these sounds if its bank has the tones. Two
  stages with water (24, 35) have no sound 65 in their bank, so their splashes are silent `?`.

## 1. Sound boxes (code + data)

**Engine routine** `0x8004BD44` (VS, FDAT 204 +0x2C74; arena `0x8004C1DC`, FDAT 205 +0x310C; MoA VS
`0x80053738`): arguments box min (x, y, z), box max, fade distance, sound byte, handle byte, volume, pitch,
wobble flag. Each frame (code):
1. Listener = `0x80041548` (camera eyes, s16 x / y / z).
2. Inside the box → volume = full. Outside, but within *fade* on every axis → volume = full × (fade − d) ÷ fade,
   d = the largest distance outside the box on any axis; below 10 it stops.
3. Wobble flag 1 → pitch += sin(frame × 32) ÷ 64 + sin(frame × 16) ÷ 128 (frame counter `0x801DA3CC`; sine
   = exe `0x80029450`).
4. **Sound id = 110 + sound byte** (`addiu a0, s7, 0x6E`); handle = 0x4000 + handle byte (0xFF → 0).
5. Queued with `0x8004BC90` into the 4-slot list at **`0x800424C8`** (8 bytes: id, handle, volume L, R,
   pitch); a second request for the same id + handle in one frame keeps the louder. The list is played
   and cleared once a frame by `0x8004C3DC` (called from `0x8005451C`), through the play routine `0x8004B8D0`.

**Who calls it**: not the engine, the **stage code file** (VS k = 1, arena k = 2). The type's per-frame
handler builds the box from the object and calls the routine. Object fields (RAM object, 52 bytes; disc record
in brackets, chunk 9, 32 bytes, `stages.md` §3):

| RAM | Disc | What |
|---|---|---|
| +0 / +2 / +4 | +0 / +2 / +4 | centre |
| +6 | +6 | object type (which type is the sound box differs per stage, §2) |
| +0x22 … +0x27 | +0x10 … +0x15 | box: min x, y, z, max x, y, z, signed bytes × 256 around the centre |
| +0x28 | +0x16 | fade distance (u16) |
| +0x2A | +0x18 | sound byte: **id = 110 + this** |
| +0x2B | +0x19 | handle byte (0xFF = none) |
| +0x2C | +0x1A | volume (the "parameter byte" of `stages.md`) |
| +0x2D | +0x1B | pitch offset (signed) |
| +0x2E | +0x1C | 1 = wobble pitch (wind) |

Y is down-positive: a box from y −22,000 to −5,600 is the air above the stage.

## 2. Which stages have which (data; `sound_boxes.py`)

Engines that run each stage: 20–29 VS + arena + link, 30–39 arena + link (`stages.md`). Stages 31, 37, 38 have
no usable arena file (never loaded), so their boxes, if any, were not read (link code not checked).

| Stage | Wind (id 112) starts at height ≈ | Other boxes | Water (flag-1 polygons) | Splash tone (id 65) |
|---|---|---|---|---|
| 20 | 5,600, fade 2,000 | — | — | no bank tone |
| 21 | **none** (bank has 112, no box) | — | 4 | yes |
| 22, 23 | none | — | — | no bank at all |
| 24 | none | — | 5 | **no bank (silent `?`)** |
| 25 | none | four ground-level boxes, id **122**, volume 40–48, pitches 0 / −16 / −24 | 10 | yes |
| 26 | 5,600 | — | 16 | yes |
| 27 | **everywhere** (the box reaches below the ground, so the wind always plays) | — | — | no |
| 28 | 3,600 | four flat ground boxes, id **122** (1,280 tall), volume 40–48 | 6 | yes |
| 29 | 5,600 | — | — | no |
| 30 | 5,500, volume 112 (loudest), fade 2,000 | — | 12 | yes |
| 31, 32, 34 | none | — | — | no |
| 33 | 5,700, volume 96, fade 3,000 | one long thin box at ground, z ≈ −8,640, id **110**, volume 80 | 2 | yes |
| 35 | 5,600 | — | 85 | **no (silent `?`)** |
| 36 | 5,600 | — | — | no |
| 37, 38 | not read (link only) | | 10 / 9 | yes |
| 39 | none (no bank at all) | — | — | no |

Wind boxes: volume 64, pitch −4 … −12, wobble on, fade 1,000 unless noted. Sounds 110, 112, 122 are stage-bank
tones (slot 1); every stage that has a wind box carries the same 16,784-byte sample for 112.

## 3. Water and splashes (code)

- **Water height**: `0x80074B44` (VS; called from the per-step AC update at `0x8007A4B8`) asks for the ground
  under the AC (`0x800715B0`, → AC **+0x2C**) and for the nearest **flag-1** surface (`0x8006A23C` with mask 1,
  `stages.md` §5a) → **AC +0x2E = water height** (0x7FFF = no water). So flag 1 = water. (MoA `0x8007C964`.)
- **Footstep splash** `0x80075D5C` (MoA `0x8007DE50`), the walk handler: if water height lies between the AC's
  y (+0x0A) and its top (y − AC +0x2A), i.e. the AC stands in water:
  - normal legs: on the animation frames in leg record bytes +0 and +4 (+1), it calls `0x80074818` with the
    foot points from player block +0x2B6 / +0x2B7 (left) and +0x2B8 / +0x2B9 (right), sizes 80 / 200 and
    **sound 65**. That builds the foot position at water level (`0x80070B7C`) and spawns effect 40 through
    `0x800834BC`, which plays the sound 3D at the foot (`0x8004B3E8`, volume = size ÷ 8 + 50).
  - animation kind 22 at frame 6 (one leg type `?`; hover or tank) → `0x80074A2C`, a different wake.
- Boosting also reads the water height (`0x8007D470`), likely a wake on the water `?`.
- Weapon shots that land on water get the same sound 65 plus a ring (`weapon-effects.md`).

## 4. Other movement sounds found on the way (code)

| Where (VS) | Id from | What |
|---|---|---|
| `0x8007ECF0` | leg record byte +1 | **boost** loop; volume 50 + boost power (AC +0x10E ÷ 128), handle 0x1300 |
| `0x800761A0`, `0x800762A4`, `0x80076360` | leg record byte +0x11 | turning (corrects `sound-map.md`, which calls it the footstep) |
| `0x8004D440` | animation sound list (AC +0x54 …) | sounds keyed to animation frames, 3D at the AC |
| `0x8004C3DC` | camera area (+0x30 bits 18–23) → 7-byte record at `0x80041908` | **reverb per area** (SPU reverb mode, depth, delay, feedback `?`) |

## 5. What this means for the recomp

- More wind / ambience on a stage = add or edit a sound-box object (data only, as long as the stage code has a
  sound-box type). Stages without one (21–24, 31, 32, 34, 39) need a type added to their stage code.
- A MoA stage brought over keeps its own boxes only if its code is rebuilt for PP (`stages.md` §4).
- Better audio later (host-side ambience, louder wind, stereo splashes) can hook `0x8004BD44` / `0x8004C1DC` and
  `0x80074818` instead of touching stage files.
- Splash silent on 24 and 35: add tone 65 to their bank, or point id 65 at a shared-bank splash.

## Open

- Stage names ↔ numbers (which one is the "Ocean Platform"?). The owner can tell from the tests below.
- Link-engine copies (k = 0) not read; stages 31, 37, 38.
- Kind-22 wake `0x80074A2C` and the boost-over-water branch.
- Arena addresses for the splash / water routines (only the box routine was paired).

## Tests (added to `ROUND1.md` as 82–85; first numbered 73–76, renumbered because the MoA missions chat had used 73–81)

- 82: stage 20 (or any with a wind box), hold boost straight up: wind fades in a few thousand units up, gusty.
- 83: stage 21 the same: no wind.
- 84: walk through water on a water stage (26, 28, 30, 33): splash on each step; on 35 / 24: silent?
- 85: stage 25 / 28 at ground level: low hum near the marked boxes (id 122).
