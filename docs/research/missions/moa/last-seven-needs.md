# What the last seven MoA missions still need (2026-12-10)

Missions 3, 5, 6, 7, 13, 16 and 19 have full specs (ACG1PLUS PR #74). This page lists what an engine still needs
to play them, from ACR's spec checker run on those specs, plus two small readings done in this run. Docs only.

## Gaps by mission (ACR checker, specs from PR #74)

| Mission | Missing in the engine | Notes |
|---|---|---|
| m3 Destroy Cannon | `carrier` (drop ships), `flyer-gun-missile`, show_sections, extra_models, screen_flash | drop ship decoded in `drop-ship.md` |
| m5 Enemy Fortress | `carrier`, `drone-missile` | drop ship as m3 (same bytes) |
| m6 Assist Marine Lab | `big-mt`, conditions `all_destroyed_except` and `placement_below_y` | big MT fully read in `enemy-units.md` §8c; conditions read in the spec |
| m7 Retrieve Secret Files | `vehicle` (the Armored Car), `emitter-3` | emitter read (§8, table); its shot is the floating mine (below, 2026-12-17); vehicle read below |
| m13 Assault Transports | `vehicle` (trucks), `flyer-gun-missile`, `carrier` | drop ship differs from m3 in keys 1 and 2 |
| m16 Eliminate Intruders | nothing listed | but see "Boss release" |
| m19 Final Mission | nothing listed | but see "Boss release" |

**Boss release (m16, m19):** both specs freeze the boss and then say only in a note that "its type handler runs
again (it fights)". An engine reading the specs' actions alone would leave the boss frozen. The specs need an
action word for "run the type handler again" (unfreeze), or the engine must treat that note as one. Not changed
here because another thread owns `mission-spec.md`.

## m6: the large MT's per-tick during its entrance (`0x800A5F5C`)

The hook gives the large MT (placement 6) this routine while cutscene 3 films it rising from the water; its real
fighting routines come back afterwards (type handler run again). Each pass it:
- takes two spots on its model (from model points 8 and 11) and, while it is under the water line (y above 0,
  down is +), makes a splash effect at each (`0x80090294`) and sets its +0x42 to 0x20 (as the hook does for the
  player under water; meaning still not read), else +0x42 = 0;
- runs the normal fall / move step (`0x8007E238`) and clears its +0x2E;
- every second pass, when it is within 256 of the water line, starts a spray (`0x8007E120`, 100 / 3 / 300 / 75)
  whose strength grows as it nears the line (about 2.7 x (256 - distance)); within 64 of the line it also plays a
  sound at its position (`0x80052B24`, sound 64).

So it is only the surfacing show: an engine can skip it with the cutscene (as ACR skips cutscenes) and lose
nothing in play.

## m7 / m13: the route vehicle (read 2026-12-10)

Mission 7's Armored Car (type 3, handler `0x800A2720`) and mission 13's trucks (type 2, handler `0x800A30EC`)
are the same code; only the starting point and the speed differ.

- **Handler:** team 2, animation 0, four routines: per-tick `0x800A25F0` (fall / move step, then the engine mover
  `0x8007CEBC` with the vehicle's drive routine `0x800A2350`), messages `0x800A2640` (message 5, "blocked",
  resets its think byte +0x4A; others ignored), `0x800A26A0` (in its +0x49 state it is removed once out of the
  area table at `0x800AB15C`), hit `0x800A26E8` (the common damage routine, only while its +0x168 is 0).
- **Where it heads:** object +0x118 points at a map point record (the engine's point table at `0x801E49D8`,
  52 bytes a point). The handler sets the first one: **point 6** for m7's car (`0x801E4B10`), **point 4** for
  m13's trucks (`0x801E4AA8`).
- **Each pass (drive routine `0x800A2350`):**
  - it snaps to the floor: looks for a floor in a box 50 either side of it, from 200 above to 4,096 below, and
    takes that floor's height;
  - it turns toward the point: the direction to the point is worked out and each of its three angles turns toward
    it by at most **96 a pass**;
  - it moves **straight toward the point, not along its facing** (re-read 2026-12-17, below): the speed is
    **0x600 (1,536)** for the car and **0x400 (1,024)** for the trucks, in 64ths of a unit, so **24 units a pass
    for the car and 16 for the trucks** (528 and 352 a second at 22 passes);
  - it plays its engine sound (129) at its position (volume 100, heard from 8,000 to 8,500);
  - **arrival:** when it is within 64 of the point on x and z and between 72 above and 64 below it, the next point
    is the point record's link byte (+0x28). Link 0 = the end of the route: the mission's event routine is called
    with 0 (m7: the car escaped, the mission fails; m13: a truck reached the tunnel).
- So the route itself is map data: each point names the next. The spec's orders (m7 6 > 7 > 8 > 5 > 14 > 15 > 18 >
  17 > 16 > 19 > 11 > 12 > 13; m13 4 > 5) come from those links.
- The helpers after the handler (`0x800A27D8`-`0x800A2B1C`) and `0x800A2B20` belong to m7's guard MTs (type 4),
  not to the car.

**The speed, read from the disc on 2026-12-17** (corrects "drives along its facing" and fills in "the distance a
pass was not measured"):
- The drive routine hands the boot program's `0x80014714(vector, speed, out)` the **difference point − vehicle**
  (x, y, z, built at `0x800A2404`-`0x800A2450`), the speed (`0x800A2490`: 0x600; m13 `0x800A2E54`: 0x400) and
  object +0xD4 as the place for the answer. That routine (MoA `SLUS_010.30` file +0x3F14) makes the vector one
  unit long (`0x80028FD4`) and multiplies each part by the speed (>> 12). So object +0xD4 … +0xD8 is a velocity of
  that length **pointing at the next point**. The three angle turns (96 a pass) only turn the model.
- The engine mover `0x8007CEBC` (FDAT 207 +0x2C0E4) takes the velocity's x and z parts **divided by 64** (`sll 16`,
  `sra 22` at `0x8007CF28` / `0x8007CF40`) as this pass's step. The y part is not used for the step: height comes
  from the floor snap above. This is the same rule as the drones' "2,000 in 64ths = 31 a step" (`enemy-units.md`
  §4a).
- `0x800541C0` then multiplies the step by a whole number: object byte +0x70 (set to **4** when an object is made
  from its placement, engine `0x8007EC5C`), lowered so that no part of the step is longer than three quarters of
  the object's size words (+0x28 for x / z, +0x2A for y). Which of the two wins for a vehicle was not followed in
  the code. **The route time settles it as 1:** mission 13's first truck has 21,500 units to drive (placement 4
  to point 4 to point 5, from the map file), which is 61 s at 16 a pass and 15 s at 64; in the recomp's converted
  run (PR #102) the trucks reach the tunnel about 60 s in. So 16 and 24 a pass stand (`tested` by that run only,
  a loose timing). Mission 7's car has about 36,900 units from its placement to the last point: about 70 s of
  driving at 24 a pass. A wall met on the way sends message 5 ("blocked"), as for the drones.
- On a slope the x / z part of a unit vector is a little under 1, so the ground speed drops slightly (a 3-D
  aim at a point above or below).

**For an engine:** keep a "next point" per vehicle, starting at 6 (m7) or 4 (m13); each pass move x and z toward
the point by 24 (car) or 16 (truck) units, shortened by the slope as above; follow the floor; turn the model
toward the point at 96 a pass on each angle; when inside the arrival box take the point's link; at link 0 fire
the mission's escape event.

## m7: the emitter's shot is a floating mine (read from the disc 2026-12-17)

The `emitter-3` (mission 7 type 2) was listed with "a MoA-only shot kind, engine `0x8008E794`, not decoded: a
beam or flame `guess`". Read today: **it is the mine of the player's WRR-10** (shot family F,
`../../mapping/weapon-effects.md` §5), the missions engine's copy of the same spawner, fed the **second** mine
record.

- **Spawner** `0x8008E794(owner, start, direction, row, hit record)` (MoA FDAT 207 +0x3D9BC), per-step routine
  `0x8008E4AC`. The engine's own caller is the player's gun fire (`0x80082AF4`: row = shot model code − 90), so
  row 0 is WRR-10's mine and **row 1 is shot code 91, which no player weapon uses: it is this unit's**.
- **Call** (m7 `0x800A21B8`): row 1; start = the muzzle point raised by 32; direction = along the muzzle pair with
  its up / down part set to 0 (level); the hit record is the module's (attack 1,000, impact 4, as
  `enemy-units.md` §8a says); then sound 191.
- **Mine records** (22 bytes each at `0x80097E8C`, FDAT 207 +0x470B4):

  | Off | Row 0 (WRR-10) | Row 1 (the emitter) | Meaning (`weapon-effects.md` §5) |
  |---|---|---|---|
  | +0 | 200 | **24** | launch speed, units a step |
  | +2 | −20 | **0** | speed change a step: row 1 never slows, it drifts on at 24 |
  | +4 | 100 | 100 | trigger radius ÷ 4 (about 400) |
  | +6 | 5 | 5 | bob (its up / down speed swings between about +6 and −6 a step) |
  | +8 | 19 | 19 | explosion kind |
  | +0xA | 200 | **1,000** | life in steps (about 45 s) |
  | +0xC | 10 | **48** | arming delay in steps |
  | +0xE | 0x500 x3 | the same | model scale `?` |

- **What sets it off** (per-step `0x8008E4AC`): the stage in its way (`0x80076284`); a direct touch on anything but
  its owner (the shot hit test `0x800730A4`); once armed, **any object in the 16-slot pool within the radius**,
  its owner and its own side included (`0x8008E650`-`0x8008E6E8`: the differences ÷ 4, squared and summed,
  against 100 squared); its life running out; and **being shot**: the hit test's MoA-only third check
  (`0x8008E3C0`, the "flagged effect records" of ACG1PLUS PR #108) is exactly this: it walks the 256 effect
  records, and one whose byte +0x11 has bit 0 (the mine spawner sets it, with a 50 / 50 box at +0x13 / +0x14) and
  that the shot touches gets byte +0x15 = 1, which makes the mine blow on its next step.
- **The blast:** sound 6 at the mine, then explosion kind 19 carrying the hit record (splash damage,
  `weapon-effects.md` §2b row 19). **Its reach** (record 19 read 2026-12-17: `0x80098C64`, FDAT 207 +
  0x47E8C; the table starts at `0x800988D4`, FDAT 207 + 0x47AFC): scale 100, growth +500 then −50 a step, falloff
  word +0x08 = **2,250**. With the life of 5 steps from `weapon-effects.md` §2b and the rule of its §2c (radius =
  scale ÷ 4) the shell reaches 150, 262, 362, 450 and at last **525 units**; damage falls off linearly to nothing
  at +0x08 ÷ 2 = 1,125 units, so a unit at the very edge still takes about **53 %**. The mine's step hands
  its own hit record (mine +0x34) straight to the explosion spawner (`0x8008D914(0, mine, mine + 0x34, kind,
  1)` at `0x8008E75C`): no cut at the call (model shots pass attack ÷ 8), owner 0 so nobody is exempt, damage
  flag on. Whether the spawner itself changes the record was not read.

**For an engine:** play `emitter-3` with the WRR-10 mine code and row 1's numbers: three mines a 176-step cycle,
each drifting level at 24 a step from its muzzle, live after 48 steps, gone after 1,000. ACR already has the
mine for WRR-10 (`ACR_GEN1_MINE_*`, row 0), so this needs no stand-in shot. An emitter's mines can be shot to
clear a path.

## m16 / m19: how the bosses start fighting

"Its type handler runs again" means: the freeze had cleared the unit's five routines (object +0x54 ... +0x64),
and calling its type handler again puts them all back, so it thinks, moves and fires as made. There is no other
switch. Mission 11 does the same for its intro (freeze for cutscene 0, then the handler again), and its spec writes
the freeze only as a note, so engines never freeze those ACs.

- m16: freeze and release happen in the same step, around cutscene 0 (door 24 opens). An engine that skips the
  film can skip both: Nineball simply fights from the moment the door opens.
- m19: the boss is frozen from load and released at "control", 20 passes after the radio goes quiet.

**Suggested spec word** (for whoever owns `mission-spec.md`): an action `{"unfreeze": [n]}` = "run placement
n's type handler again: its routines come back". Put it in m16's door step after the cutscene and in m19's
control step. Until then, the m16 / m19 specs read by actions alone leave the boss frozen.

## For the ACG1P import (Phantasma's missions engine)

The import plan (`docs/research/mapping/missions-import-pp.md`) converts each MoA mission module to run on
Phantasma's engine. Its §7b lists the MoA-only engine routines (no Phantasma twin, each needs our own small
routine) and the low-confidence twins to read by hand. A scan of the call instructions in the seven modules
(a straight pass over each module, so a stray data word could be counted; treat as a first count):

| Mission | FDAT | Engine calls (routines) | MoA-only routines called | Low-confidence twins called |
|---|---|---|---|---|
| m3 | 15 | 365 (109) | damage level 3, screen rect 2, Raven beaten 1, spark type 4 1 | `0x80053320` 4, `0x80090734` 3, `0x80093844` 3, `0x8008FA6C` 3 |
| m5 | 25 | 307 (95) | damage level 2, Raven beaten 1 | `0x80053320` 2, `0x80093844` 1, `0x8008FA6C` 3 |
| m6 | 30 | 404 (104) | damage level 4, Raven beaten 2 | `0x8008D914` 2, `0x80090294` 3, `0x80093844` 5, `0x8009105C` 1, `0x8008FA6C` 3 |
| m7 | 35 | 335 (103) | damage level 2, screen rect 1, Raven beaten 1, `0x8008E794` 1 | `0x8008D914` 1, `0x80093844` 1, `0x8009105C` 1, `0x8008FA6C` 3 |
| m13 | 65 | 356 (97) | damage level 4, screen rect 1 | `0x80053320` 2, `0x8008FA6C` 3 |
| m16 | 80 | 300 (94) | damage level 3, screen rect 1 | `0x8008D914` 1, `0x8009105C` 1, `0x80093844` 1, `0x8008FA6C` 3 |
| m19 | 95 | 372 (86) | damage level 4, screen rect 1 | `0x8008FA6C` 4, `0x80093844` 2 |

What this means:
- **Correction to the first count:** by MoA-only calls, m13, m16 and m19 look easiest (only the two routines every
  converted mission needs). But the harder part of conversion is the object fields that moved (§7d). Running the
  plan's own tools (`moa_mission_refs.py`, `moa_mission_types.py`) on the work packs:

  | Mission | Live moved-field sites | Decided as object | **Undecided** | Engine calls: low-confidence / MoA-only |
  |---|---|---|---|---|
  | m0 (pilot 1) | 70 | 54 | **12** | 4 / 1 |
  | m15 (pilot 2) | 118 | 109 | **9** | 3 / 1 |
  | m13 | 218 | 184 | **34** | 2 / 2 |
  | m16 | 325 | 168 | **151** | 4 / 2 |
  | m19 | 397 | 275 | **116** | 2 / 2 |

  So **m13 is the next easiest after the two pilots**; m16 and m19 each have 10 times the pilots' undecided sites
  and should wait until the type pass decides more (its rules grow with each pilot).
- Converting any MoA mission needs the pieces in the import plan §6 first (a MoA version of
  `tools/ac1import/mission_code.py`, the file-load redirect hook, the mission rows); none is built for MoA yet, and
  the plan's pilot is m0. The order stays: m0, m15, then m13.
- **m7 is the only one of the seven that needs `0x8008E794`** (one call): the emitter's MoA-only shot kind
  (`enemy-units.md`, `emitter-3`). Decoded 2026-12-17: the mine spawner (section above).
- **m3 is the only one that needs the spark with type 4** (`0x8009043C`).
- m6's three calls to `0x80090294` (low-confidence twin of Phantasma `0x80087BDC`) are the big MT's splashes read
  above: show only, so a wrong twin there would cost a splash, not the mission.
- The route vehicles (m7, m13) and the drop ship call the mission's own event routine through the module header
  pointer (`0x800A0DB4` +8), not an engine routine: the converter must keep that pointer at the same place.
- "Raven beaten" (`0x800907D0`) is owner decision 4 in the import plan (§9): m3, m5, m6 and m7 call it.
