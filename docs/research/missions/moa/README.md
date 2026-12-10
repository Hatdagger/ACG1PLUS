# Master of Arena missions as data (for Armored-CoreR)

Chat 1 of 4 of the plan in Project doc `claude/moa-missions-acr-plan.md` (2026-11-30). Goal: turn each MoA mission
(compiled MIPS, one module per mission) into data an engine can play back.

## What is here

| File | What |
|---|---|
| `mission-spec.md` | the spec format (`acg1-mission-spec/1`), the rules every mission shares, the unit-kind catalogue, section gimmicks, map-chunk leftovers |
| `specs/moa-m00.json` … `moa-m19.json` | the logic half of all 20 missions: **all 20 are full** since 2026-12-07 (every hook read; see the chat sections below) |
| `engine-routines.md` | the 127 engine / exe routines MoA missions call, with plain names (121 named, 6 `?`) |
| `../../../tools/mapping/missions/moa_mission_data.py` | makes the data half on the player's PC (positions, AP, texts, cutscene headers); never commit its output |
| `../../../tools/mapping/missions/moa_spec_check.py` | checks every spec against the data half (all 20 pass) |

How to use (sandbox or player's PC): unpack the MoA work pack, run `ma-disc/tools/setup.py`, then
`python3 -I tools/mapping/missions/moa_mission_data.py --disc WORK/ma-disc --out OUT` (OUT outside the repo) and
`python3 -I tools/mapping/missions/moa_spec_check.py --data OUT`.

## Pilot findings worth knowing (plain words)

- **Eliminate Fugitive is won by reaching the garage door**, not by killing anything: when the automatic door
  of map section 290 starts opening, two cutscenes play (the fugitive's armored car appears), then "Battle
  over" and mission complete. ACR's stand-in ("the Armored Car down wins") is wrong. The locked gates open when
  the control device (section 285, 3,000 HP) is shot; trying a locked gate first makes Lana give a hint, once.
- **Destroy Giant Tank's tank doesn't move**: it is map geometry with 7 gun placements on it (4 cannons, 2 guns,
  1 missile launcher). An intro cutscene shows it first, music 39 starts once the opening radio clears, and the
  mission is won when all 7 are destroyed. Each destroyed gun keeps smoking: its smoke emitter (an event point
  parked under the map) is moved onto the wreck. That is one of MoA's smoke effects the owner wants kept.
- **Every mission starts the same way**: frozen for 36 ticks with "Combat system engaged", a sound at tick 22.
- **Cutscene flags decoded** (keep camera, wait for radio, camera behind the player, hook per tick); the
  cutscene scripts themselves are map block 4 (header decoded, commands partly, see ACR's notes).
- **Map leftovers settled**: MoA's extra chunk = extra models 72+ (used by Destroy Cannon's cannon effects and
  Recover Meteorite); block 4 = cutscenes; block 10 = 365 sprite-like records only in Eliminate Fugitive;
  block 12 = the placements. Details in `mission-spec.md` §6.

## Chat 2 results (enemies, 2026-11-30, branch `missions/moa-enemies`)

- **`enemy-ac.md`: the enemy-AC brain, read in full.** It is not bytecode: every mission AC is a 1,348-byte
  parameter record (movement numbers, blade, up to 3 weapons, distance modes, weighted move sets, a list of command
  codes) played by one library that is in all 20 modules. Record layout, the think and per-tick rules, the command
  set, waypoints, hits, three records explained. `tools/mapping/enemies/enemy_ac_dump.py` prints every record and
  (`--json OUT`) writes them as a data half. Each spec's `enemy-ac` unit has an `ac` entry with the code facts.
- **`enemy-units.md`: tick rate, think cadence, kinds by model, every type's numbers.** 22 steps a second at most,
  one step per picture; each enemy thinks once every 16 steps; the target picker's distances are doubled (three
  catalogue numbers corrected in `mission-spec.md` §4); every type's **model number** (same number = same machine
  across missions).
- **Not done: the unread unit kinds** (`walker-2gun`, `turret-10000`, `gun-fixed`, `walker-10000`, `big-mt`, m1
  type 3, m7 type 2). Their numbers and models are in `enemy-units.md` §5; their fire and movement rules still need
  a read (`enemy-units.md` §6 lists the handlers). The enemy-AC shot tables and the final boss's own routines are
  open too (`enemy-ac.md` §11).
- Live tests 86–94 in `../../mapping/ROUND1.md`; RAM rows at the end of `../../ram-map.toml`.

## Chat 2b results (unit kinds, 2026-11-30, branch `missions/moa-unit-kinds`)

- **`enemy-units.md` §8: every armed unit kind read to the level of `mt-short`** (movement, think, aim box, fire
  rule with its timers, what a hit does). §9: the shot record and the three seeking-missile types. §10: what is open.
- **The four "walker" types fly.** Missions 1, 3, 4, 9, 10 and 13 have a helicopter-like flyer, a free flyer, a
  hover craft and an indoor flyer on one shared frame. `gun-fixed` was a moving missile drone; mission 7's type 2
  fires on a clock and never aims; `turret-10000` was two guns with different rhythms.
- **Kinds renamed** in `mission-spec.md` §4 and in the specs (each changed unit keeps `"was"`): `mt-short-b`,
  `drone-missile`, `flyer-gun-missile`, `hover-gun-shell`, `heli-gun-bomb`, `flyer-indoor`, `turret-burst`,
  `turret-single`, `emitter-3`; 1:3 is a `launcher`. All 20 specs still pass the checker.
- Not done: the final boss's own routines, the enemy-AC shot tables, four shot kinds (`enemy-units.md` §10).
- Live tests 95–104 in `../../mapping/ROUND1.md`; 5 RAM rows at the end of `../../ram-map.toml`.

## Chat 4c results (2026-12-01)
- **Mission 12 is full.** The allied MT (12:2) read in full: the light MT's code with team 4 and its own target
  picker that skips "team 5" (nobody) instead of its own team, so on the disc it goes for the nearest machine of
  any side (`enemy-units.md` §8c-ally). The every-step routine `0x800A4640` re-read: line 101 at control + 20,
  lines 102-104 once per ally, the lost sequence (20 steps, line 59, radio idle, 158, failed).
- **Engine facts** (§2): the target picker's sharing between team-mates; **shots have no sides** (the sweep
  `0x800730A4` / `0x8007A310` skips only the shooter).
- Owner decision 2026-12-01: ACR keeps sides for allies and shots. Live test 112 checks the disc.

## Chat 4b results (2026-11-30, branch `missions/moa-chat4b`)

Audit of chat 4 against the disc, then pickups, the hook, respawning placements, watcher points, the drones' gaps.
Armored-CoreR PRs #172–#176 (stacked). **Mission 2 (Destroy Berserk MTs) is `full`**: three full specs now (0, 2, 15).

- `enemy-units.md` corrected in place (search "chat 4b"): message 5 = a blocked move; the drones' think, goal,
  movement and waits; the tank guns' waits; **light MTs fire energy shots** on every MoA placement;
  **object +0x104 … +0x10D = disc placement bytes 0x1E … 0x27** (`turret-b` range: 8,000 in m8, 5,000 in m10).
- `mission-spec.md`: pickups (`points` with role `pickup` + `do`), condition `point_used`, §3.5 respawning
  placements, §3.7 watcher points, solid props and "Using a point" (the blade button; a found part is added to
  the inventory at once), §5 what a breakable's stored event really does (kind 1 **unlocks**, kind 9 = the hook).
- Specs: m2 full; m8, m9, m12 name their pickup's actions. `moa_spec_check.py` checks a pickup against the
  point's bytes.
- **Still open for m12:** the allied MT's think (`0x800A3378` in module 12; handler `0x800A3724`, hit routine
  `0x800A359C`). The research chat for it never ran.
- Live tests 106–111 in `../../mapping/ROUND1.md`.

## For chat 3 (ACR mission runner + damage fix + the two pilots)

- Build the runner on `mission-spec.md` §2: load spec + data half, run events each tick (conditions §2.3,
  actions §2.4), engine rules §3 (start sequence, spawn by section, "everything destroyed", 100-tick end).
- Damage: mission hits cost **half** of VS (§3.4).
- Enemies: give every unit a think only once every 16 ticks, offset by its slot (`enemy-units.md` §1), and halve
  any distance that goes through the target picker (§2). Unit kinds other than the two pilots': `enemy-units.md` §8
  (the flyers need a flying mover, not the walker one). Enemy ACs: a small player for the record (`enemy-ac.md`
  §10) mapped onto ACR's own AC movement; neither pilot mission has one, so it can wait for chat 4.
- Cutscenes may be skipped, but do their side effects: m15's intro takes placements 4–10 (spawn them),
  m0's ending spawns placement 5 (the action list already does).
- ACR already has hard-coded rules for maps 1, 3, 4, 6, 7, 8, 10, 11, 14, 16, 17, 18 (`acr_gen1_mission.c`);
  the specs supersede them where they differ (m0 and m15 above).
- Player start: placement 0 (guess, test 80).
- Flag-2 surfaces (104 polygons on m15): walls for the player on MoA maps.

## Open questions (all missions)

- The 18 outlines: delays between steps, radio timing, which cutscene plays where, the spawn calls of flag-0x40
  placements in m1, m3, m17, m18 (placement 7 in m18 is in no check).
- Cutscene commands beyond the header (`1003`, `8001`, waits); who reads block 10; what flag-1 surfaces are.
- The menu byte T+1160 (38 / 35 / 52 on missions 2, 5, 8).
- Placement flag 0x80 (trucks, armored car, Fritz's unit) and 0x20 / 0x8000 meanings.
- The six unnamed engine routines (`engine-routines.md`).
- Which engine line puts the player at placement 0.

## Live tests

Tests **73–81** in `../../mapping/ROUND1.md` (pilot wins, radio timing, the gate hint, half damage, the tank's
smoke and missiles, the start sequence, the tick rate, the player drop, block 10). New RAM rows (MoA-US missions
engine) are at the end of `../../ram-map.toml`.

## 2026-12-07: the last seven outlines read (m3, m5, m6, m7, m13, m16, m19)

Every spec is now `full`. All seven every-tick hooks read line by line, plus the parts of each module they lean on;
each step in the specs carries its disc address. What changed against the outlines, in plain words:

- **Drop ships (m3, m5, m13).** These three missions have no start sequence because a drop ship brings the player
  in: it freezes the fight, shows its own lines (148 or 92, then 151 "combat system engaged"), lowers the player and
  lets go, and only then does the mission start (m3's clock starts on that pass). It is one piece of code (m3 type 1,
  m5 type 4, m13 type 4, compared) playing a key table, then it flies off and removes itself. m13's "placement 15
  flyover" was this ship. So line 151 is not only shown by the start sequence (§3.1 note).
- **m3 Destroy Cannon:** the bombs are four map sections you "use" (143 / 146 / 147 / 150); each one shows its
  bomb, removes its radar marker point and gives "bomb planted". Toll-Keeper comes in his own drop ship 360 passes
  after the fourth bomb (line 30 at 160); lines 31 / 32 follow. The win waits 220 passes after his kill (line 33 and
  the clock stop at 40, a fade, then the pick-up ship and cutscene 2). The cannon steals the clock at 10 left.
- **m5 Enemy Fortress:** reinforcements 20 passes after fewer than 10 records are left; Stalker's line 20 at 19 and
  his cutscene at 159 passes after only he is left; line 21 20 passes after; the win 30 passes after his kill. Doors
  182 / 183 and lift 181 sit at his spot.
- **m6 Assist Marine Lab:** the doors open silently once the five MTs are down; opening door 132 plays three
  cutscenes in one go (Fritz leaves, Barrel, the large MT) then line 37. Barrel down or fallen gives line 123 and
  rank 18. If Barrel is still alive at the win there is a different ending (fade, cutscene 4, no line 153).
- **m7 Retrieve Secret Files:** the car is held still until you stand on lift 39; the plane (placement 12) is made by
  the hook at that moment. A fire / smoke effect burns at points 22 / 23 every pass. Line 153 uses the plain box.
- **m13 Assault Transports:** the counting starts from the first pass; the win comes 29 passes after the last one.
- **m16 Eliminate Intruders:** lines 64-66 are on a clock from control (19 / 139 / 259), not tied to the door. Two
  lift switches (31, 37) are an ambush: pressing one blows a wall open and lets out MTs 4-5 or 6-8. Lines 69 / 70
  and the win come 40 / 160 / 300 passes after Nine-Ball's kill.
- **m19 Final Mission:** the intro rides lift 221 down, closes doors 226 / 227, then blows the lift up (no way back)
  and locks the doors, with four cutscenes; the fight starts 20 passes after the radio clears. The win is 72 passes
  after the boss's AP reaches 0 (a 40-pass fade), no line 153.
- New condition words: `all_destroyed_except`, `placement_below_y` (m6), in `mission-spec.md` §2.3 and the checker.
- Not read: the cutscene commands and cutscene hooks, the final boss's own routines, a few point handlers; each
  spec's `unsure` lists them.

## Chat 4u (2026-12-06): Defend Laboratory (m17) read in full

- **`specs/moa-m17.json` is `full`.** Module FDAT 85: the every-tick hook `0x800A1DAC`, the gate attackers'
  handler and per-tick (m7's guard swap between a move and a hold record), Hustler One's handler, the props'.
  Init, event, results, on-destroy and map set-up are stubs; no section or point handlers.
- **Each wave goes to the gate its line names.** The handler gives placements 4-5 waypoint group 3, 6-7 group 1,
  8-9 group 2 (Hustler 4); the map's four waypoints (points 4-7) are one per gate. Lines: 73 Gate Three, 71 Gate
  One, 72 Gate Two, 74 Gate Four.
- **Each wave's line plays twice**, 60 radio-idle passes apart (a counter of 2 per wave); Gate Four's once.
- **The win:** his AP at 0 → kept alive, frozen, cutscene 0 (150 ticks: line 76 at tick 2, the player at point 0
  and Hustler at point 1), COM 153, end 0x80. Line 75 on the first hit. No failure of its own.
- Placements 11-13: no-model props on the player's team at gates 1-3 (aim targets, a guess). Live tests 117-118.

- **Enter Abandoned Mine (m9) is `full` too** (module FDAT 45): Lana's line 45 at control + 19; entering point
  3's box gives 46 and 47 (19 / 139 ticks later); The Wolf (glider, waypoint group 1) destroyed → arena rank 14
  marked and door 169's lock ("Cannot unlock gate") cleared, no line; the door opening → line 48 19 ticks later;
  the container (point 1, kind 5) is the win. The entrance door (section 0) stays locked ("Gate does not move").
  Point 4's box is built and never read; the lift (section 142) is not read.

## Chat 4p (2026-12-03): Attack Chrome HQ (m14) read in full

- **`specs/moa-m14.json` is `full`.** Module FDAT 70's own code (`0x800A1580`–`0x800A296B`, before the shared
  enemy-AC library) was read: the every-tick hook `0x800A26D8`, Hercules's handler, the gate's door code and the
  props' code (both the same as mission 2's), and the time-out's three helpers. Init, event, results, on-destroy
  and map set-up are stubs; `0x800A0EF0`–`0x800A157F` is jump tables.
- **No start sequence** in m14 (nor in m3, m5, m13, m19): no freeze, no line 151 (spec §3.1, new key
  `"start_sequence": false`). The 3-minute clock starts when the opening cutscene ends; lines 60 / 61 come 9 /
  129 ticks later (the outline had both at once).
- **The time-out, in order:** at 3 ticks left the hook stops the clock; 10 ticks later Hercules is frozen and
  cutscene 1 plays (the gate opens, he goes into the HQ, the gate shuts), then line 62; from then on four
  energy streaks (attack 1,000) fire at the player from points 10–13 high above the map every 26 ticks (and once
  in the film); line 158 and failure come once the radio is idle. The outline had line 62 before the film.
- The gate is four locked doors (sections 25–28, locked line 161) that only the time-out film opens.
- New spec keys (§2.3 / §2.4 / §2.5): `every`, `freeze`, `streaks`, `start_sequence`, a cutscene's `moves`
  and `hook_does`; `moa_spec_check.py` knows them. Not read: cutscene 1's commands 0xE, 100C and 1005.

## Chat 4j (2026-12-02): Attack Terrorists (m11) read in full; what enemy ACs fire

The owner picked the enemy ACs as the next job, with Attack Terrorists as the first mission (two ACs, nothing
else on the map). This chat did the reading; nothing is built yet.

- **`specs/moa-m11.json` is `full`.** Module FDAT 55 has only its every-tick hook `0x800A1FB8` (the six others
  are stubs), two AC type handlers and the breakable-structure code. The hook: both ACs are made at once and
  stand still (their routines are cleared) while cutscene 0 shows the two pilots' lines 95 and 96; then their
  handlers are run again; Lana's lines 55–58 come 9, 129, 249 and 369 ticks after control; the win is both ACs
  destroyed, and **only then** are the two Ravens marked beaten, together.
- **Who is who:** placement 4 = **Goldy** (pilot Ideal, arena rank **28**), placement 5 = **Super Bow** (pilot
  Superb Hunter, rank **24**). The ranks were the other way round in `missions.md` and the outline. Settled from
  the arena roster and from each record's weapons (`enemy-ac.md` §12.4).
- **The 13 structures on the map are breakables** (5,000 each): the module's section handler is the same code as
  mission 12's, compared instruction for instruction (`mission-spec.md` §5).
- **Every mission shot is one of the player's weapon shots** (`enemy-ac.md` §12.1). The missions engine carries
  the VS engine's weapon tables byte for byte and its shot spawners 0x1408 higher. An enemy AC's "shot code" is a
  player weapon's model number (gun: 20 + row = B, 40 + row = C, 60 + row = D; launcher row; cannon number). This
  closes `enemy-ac.md`'s "shot tables" gap, and names the shot kinds `enemy-units.md` §10 had as not decoded
  (class 2 = B, class 7 = the timed shell, `0x8008E794` = the mine).
- **The lead** is the main program's aim-ahead `0x800155DC`, the one the player's lock uses, with the weapon's
  lead value as its number of passes (`enemy-ac.md` §12.2). **No wall test** for an enemy AC's gun or launcher.
- `enemy-ac.md` §12.5: the library routine by routine, with offsets that hold in every module.
- `engine-routines.md`: `0x80079508` / `0x80079528` are the clock (now / time since), not "object matrix setup".
- **Not read:** the four-legs state routine (878 instructions) and the movement routines, line by line. That is
  the next chat's reading, done while it builds the player.
- Live tests 113–116 in `../../mapping/ROUND1.md`.

## Chat 4i (2026-12-02): mission 1's spec finished for ACR; four rules read after flying the real map

`specs/moa-m01.json` now carries the keys ACR's runner reads, and ACR flew the mission on its real map for the
first time (in the sandbox, from the owner's disc pack). That run showed four rules the made-up test maps had
hidden; each was read on the disc before anything was changed (`mission-spec.md` §2.2, §2.3, §3.10;
`enemy-units.md` §8a).

- **New keys:** `"wreck": "placement"` on the cannons and the launcher, `"player_on_floor": 10` in the win,
  `"broken": "stays"` on the hull. Documented with the keys chat 4g / 4h introduced (`rides_lift`, a cutscene's
  `radio` / `sections`, `steer`, `wreck_smoke`'s `types`). `moa_spec_check.py` checks them against the data half.
- **"The player's section" is the floor's.** Object +0x30 is the map section of the floor under the object, and
  +0x2C that floor's height: the ground routine `0x8007E238` writes both. Mission 1's win and its picker read
  +0x30, so "on the hull" and "on the cruiser" mean what is under the feet. (+0x2C as the floor's height was
  already in `enemy-units.md` §8b; the spec had called it a guess.)
- **A broken hull piece stays, solid.** Its wreck record is the model and box it already has (`0x800A50BC`).
- **Sight lines pass breakable structures.** The engine's sight test `0x8007DEA4` is clear when what the ray hits
  is a section of type 0x30. That is how the cruiser's cannons come to fire at the aim markers inside the hull.
- **The cannon's own rule, corrected.** `0x801DFAC0` is the section the last hit met (`0x80076690`), not the
  player's section: a sight line stopped by section 59 or 60 (the cruiser itself) counts as clear.
- **Corrections in the spec:** the steering's random number is −500 … +499 (`0x80015168`, two rand() calls), and
  the endings are listed in the order the hook acts on them (the fall, the hull, the win).
- **Still not watched on the disc:** that the lift has arrived when the intro ends (worked out: 112 of the 120
  ticks left); what the markers' +0x32 = 1 does; the hull blast's reach.

## Chat 4g (2026-12-02): Defend Submarine (m1) read in full

`specs/moa-m01.json` is now **full**. Every hook of module FDAT 5 was read (only the every-tick hook `0x800A6058`
does anything; event, results, on-destroy and map set-up are stubs). What changed against the outline:

- **Line 25 is not part of the fall.** It is Lana's warning, 30 ticks after control. Falling into the sea (height
  above 256) gives COM 158 and failed on the same tick.
- **Losing the hull** (piece 56): 41 ticks of explosions, then cutscene 1 (300 ticks), which shows COM 158 itself,
  then failed. Pieces 55 and 54 can break too; they only explode and smoke.
- **The win:** all three guns down → 100 ticks → line 26 → 560 more → line 27 → radio idle and the player standing
  on a hull piece (within 10 of the floor height) → COM 153, complete.
- **Placements 13–15** are the guns' wrecks: each gun makes its wreck when it is destroyed (10 → 14, 11 → 13,
  12 → 15). The wrecks smoke by their own routine. Smoke points 39–41 (classes 0x30 / 0x31) are the same emitter
  as mission 15's but nothing moves them into play.
- **Placements 7–9 (type 6) are aim markers**: no model, the player's team. They are what the enemy fires at when
  it attacks the submarine (mission 1's picker, checked line by line).
- **The player starts on the lift inside the hull**; cutscene 0 opens the hatch and raises it, and shows lines
  22–24.
- **The hook steers the two ships**: the cruiser comes alongside the submarine and stays there.
- **The helicopter's drop** is 8 small bombs that fall (engine `0x8008DFD4` / `0x8008DD50` decoded).
- **Area boxes: ten missions have them (1–8, 13, 15), not three, and their corners are 16-bit sums.** Mission 8
  *can* end out of area (`mission-spec.md` §3.6).

Not settled (in the spec's `unsure`): that the lift has arrived when the intro ends, what the markers' +0x32 = 1
does, who sets the 0x100 bit for message 8, the reach of the hull blast.

## Chat 4r (2026-12-03): Cavern Invasion (m8) read in full

- **`specs/moa-m08.json` is `full`.** The module's own code (`0x800A1550`–`0x800A259F`, before the shared enemy-AC
  library at `0x800A25A0`) is small: the every-tick hook `0x800A2300`, a live init `0x800A21C4`, four type handlers
  and three point handlers. The point handlers are the same code as mission 1's (area boxes, sound box) and
  mission 2's (the WX-ED2 pickup); compared with `cmpfn.py`.
- **Init** builds two boxes from points 3 and 4 (centre ± signed bytes × 256). The hook tests the player strictly
  inside them.
- **Radio:** lines 41, 42 and 43 are not tied to Evil Kiss's death: they come 19, 139 and 259 ticks after the
  player first enters point 3's box (near Evil Kiss's ledge), and are dropped if line 44 comes first.
- **Evil Kiss down:** the arena rank call (17) comes on the kill tick; line 44 ("evacuate") 19 ticks later (the
  outline had it at once), and only from then does the exit box (point 4) win: COM 153, code 0x80.
- No clock and no failure of its own (only AC destroyed and out of area). Placement 21 (flag 0x40, no model) is
  never made. Turret range 8,000 (placement disc +0x1E).


## Chat 4s (2026-12-03): Board Spaceship (m10) read in full

- **`specs/moa-m10.json` is `full`.** The module's own code (`0x800A15E0`–`0x800A3FC4`): the every-tick hook
  `0x800A3BF0`, a live init `0x800A3AB4` (boxes from points 0 and 1, as m8's init), four type handlers, no point
  handlers. The flyer (type 1) is mission 9's type-2 code and the turret (type 2) mission 8's; compared with
  `cmpfn.py`. The flyer is now read line by line: `enemy-units.md` §8e.
- **Radio:** line 49 once, 20 ticks after control. Lines 50 and 51 come 19 and 139 ticks after the player first
  enters point 1's box, and are dropped if William dies first. William's death: arena rank 15 at once, no line.
- **Win:** entering point 0's box (the spaceship) drops the pad for 50 ticks; then the win cutscene (code 0x200:
  lines 52-54 from the survivor), COM 153 and code 0x80. William is optional.
- No clock, no failure of its own and no area boxes: the only way to fail is AC destroyed. Placement 4 (a prop on
  the player's team) is made and filmed by the win cutscene; nothing tests it.
