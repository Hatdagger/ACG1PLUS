# Mission enemy ACs: the brain record and its command set (Master of Arena)

MoA missions chat 2, 2026-11-30. Static read of **MoA-US** disc 1 (SLUS-01030): missions engine FDAT 207 (loads at
`0x80050DD8`), mission modules FDAT 5n (`0x800A0DD0`), main program. Nothing was run. Tags: `code` = read from code,
`data` = read from disc data, `guess`. Tool: `tools/mapping/enemies/enemy_ac_dump.py` (prints every record from the
player's own disc; `--json` writes the records as the data half for ACR). Live tests: 86–94 in `../../mapping/ROUND1.md`.
Mapping docs named here (`stage-enemies.md`, `missions.md`, `renderer.md`) are in `docs/research/mapping/`. Written for Armored-CoreR (ACR), which cannot run the mission
code and needs this as data plus a small player.

## 0. Plain summary

- **Correction: there is no bytecode.** `stage-enemies.md` §6 (and `mission-spec.md` §4.1 after it) said enemy ACs run "a bytecode script (16-bit words,
  9999 ends a block)". That was a misread. 9999 is the "no route" value of a path search over waypoints, and the data
  the handler points at is a fixed **1,348-byte parameter record**. What looks like a script is a set of weighted
  dice tables. `code`
- **How an enemy AC decides, in one line:** every 16 ticks it rolls dice in three layers: a **mode** (picked by
  distance to its target), inside the mode a **move set** (e.g. "walk toward", "boost away", "fly at you"), inside
  the move set one **action** out of a list of up to 32 **command codes** (the only "opcodes": walk / boost / fly in
  8 directions, jump, stand). Separately it rolls which of its up to 3 **weapons** to hold. Every tick it aims, counts
  down and fires the held weapon and may swing its blade. `code`
- **The same code is in all 20 mission modules** (about 26 KB, more than half of each module), also in missions
  with no enemy AC. So one small player in ACR covers every mission AC; only the records differ. `code`
- **Its clocks are real time, not ticks:** the brain's "how long since" timers count screen refreshes (60 a second),
  so it behaves the same when the game slows down. Weapon and blade waits count ticks. `code`
- **Enemy ACs do lead their shots** (each weapon has a lead value; 0 = none), unlike the other mission enemies.
  They have no random spread on bullets; missiles get a small random start direction. (`stage-enemies.md` said
  "random spread": that is only the missile start.) `code`
- **Enemy ACs take damage like any other mission enemy**: attack in full for solid hits, the energy-class rule for
  energy hits, AP in plain points. Their parts and defence don't exist; the record has no defence value. `code`
- Phantasma uses the same record (checked on PP mission 19 with the tool: it decodes cleanly at object +0x108). `data`
- **An enemy AC has no parts.** Its look is one model number in the map's type list (201–212 for the named Ravens,
  `enemy-units.md` §3); its weapons, blade and speeds are the record. So "which parts does Toll-Keeper carry" has
  no answer on the mission side; only the arena roster has part lists. `data`

## 1. Where it lives

| What | MoA-US | Notes |
|---|---|---|
| Record pointer | object **+0x110** | set by the type handler (module +0x20 + 4 × type) before it calls the set-up |
| Record | 1,348 bytes (0x544) in the module's data | file offset = RAM − `0x800A0DD0` in FDAT 5n; the tool prints both |
| Per-object extras set by the handler | +0x104 u16, +0x106 u8, +0x107 u8 | fly height range, waypoint group (0 = none), fly-height base (§6) |
| Think (message handler, object +0x5C) | per mission, table below | message 0 = think |
| Per tick (object +0x60) | per mission | weapons, blade, death |
| State (object +0x58) | per mission | turns a command into animation + movement routine |
| Hit (object +0x64) | per mission | stagger and death start |
| Weighted pick | main program `0x800151B4(count, weights, stride)` | sum the byte weights, rand × sum >> 15, first running total above it; −1 if all are 0 |
| Refresh counter "now" / "since t" | engine `0x80079508` / `0x80079528` → program `0x80016710` (reads `0x80043C74`) | 16 bits, 60 a second |
| rand() / rand(n) | `0x8002C0F4` / `0x80015138` | 0…32,767 / rand × n >> 15 |

The library is linked into every module at a different address. Reference addresses in this doc are **mission 6**;
the same routine elsewhere = same offset from that mission's "library start":

| Mission | Library start | Think | Per tick | State (biped) | Hit | Set-up | Glider state |
|---|---|---|---|---|---|---|---|
| 0 | `0x800A3084` | `0x800A508C` | `0x800A68E8` | `0x800A7380` | `0x800A6D44` | `0x800A86E4` | — |
| 1 | `0x800A6880` | `0x800A8888` | `0x800AA0E4` | `0x800AAB7C` | `0x800AA540` | `0x800ABEE0` | — |
| 2 | `0x800A3BE0` | `0x800A5BE8` | `0x800A7444` | `0x800A7EDC` | `0x800A78A0` | `0x800A9240` | — |
| 3 | `0x800A5944` | `0x800A794C` | `0x800A91A8` | `0x800A9C40` | `0x800A9604` | `0x800AAFA4` | — |
| 4 | `0x800A3FE4` | `0x800A5FEC` | `0x800A7848` | `0x800A82E0` | `0x800A7CA4` | `0x800A9644` | — |
| 5 | `0x800A4494` | `0x800A649C` | `0x800A7CF8` | `0x800A8790` | `0x800A8154` | `0x800A9AF4` | — |
| 6 | `0x800A6ADC` | `0x800A8AE4` | `0x800AA340` | `0x800AADD8` | `0x800AA79C` | `0x800AC13C` | `0x800AC210` |
| 7 | `0x800A4B6C` | `0x800A6B74` | `0x800A83D0` | `0x800A8E68` | `0x800A882C` | `0x800AA1CC` | `0x800AA2A0` |
| 8 | `0x800A25A0` | `0x800A45A8` | `0x800A5E04` | `0x800A689C` | `0x800A6260` | `0x800A7C00` | — |
| 9 | `0x800A4EA0` | `0x800A6EA8` | `0x800A8704` | `0x800A919C` | `0x800A8B60` | `0x800AA500` | `0x800AA5D4` |
| 10 | `0x800A3F20` | `0x800A5F28` | `0x800A7784` | `0x800A821C` | `0x800A7BE0` | `0x800A9580` | — |
| 11 | `0x800A220C` | `0x800A4214` | `0x800A5A70` | `0x800A6508` | `0x800A5ECC` | `0x800A786C` | `0x800A7940` |
| 12 | `0x800A48BC` | `0x800A68C4` | `0x800A8120` | `0x800A8BB8` | `0x800A857C` | `0x800A9F1C` | — |
| 13 | `0x800A5194` | `0x800A719C` | `0x800A89F8` | `0x800A9490` | `0x800A8E54` | `0x800AA7F4` | — |
| 14 | `0x800A296C` | `0x800A4974` | `0x800A61D0` | `0x800A6C68` | `0x800A662C` | `0x800A7FCC` | — |
| 15 | `0x800A2B3C` | `0x800A4B44` | `0x800A63A0` | `0x800A6E38` | `0x800A67FC` | `0x800A819C` | — |
| 16 | `0x800A3D5C` | `0x800A5D64` | `0x800A75C0` | `0x800A8058` | `0x800A7A1C` | `0x800A93BC` | — |
| 17 | `0x800A20D0` | `0x800A40D8` | `0x800A5934` | `0x800A63CC` | `0x800A5D90` | `0x800A7730` | — |
| 18 | `0x800A2A48` | `0x800A4A50` | `0x800A62AC` | `0x800A6D44` | `0x800A6708` | `0x800A80A8` | — |
| 19 | `0x800A6F3C` | `0x800A8F44` | `0x800AA7A0` | `0x800AB238` | `0x800AABFC` | `0x800AC59C` | — |

"Glider state" exists only in missions 6, 7, 9 and 11: a second state routine for ACs that slide instead of step
(§5). Which is which leg type is `guess` (legs class 1 and 2 use it: Barrel, The Wolf, Lucky Hopper, Goldy, Super Bow).

Enemy ACs on the disc (record address from the tool): mission 3 type 4 (Toll-Keeper), 4:2 (Regulon), 5:5 (Stalker),
6:3 (Barrel, on **your** team: team 1), 7:5 (Lucky Hopper) and 7:4 (four guards, two records), 8:3 (Evil Kiss) and
8:1 (ten units), 9:3 (The Wolf), 10:4 (William), 11:1 / 11:2 (Goldy, Super Bow; which is which `guess`), 14:1
(Hercules), 16:3 (Nine-Ball) and 16:1 (six units), 17:2 (Hustler One) and 17:1 (six gate attackers, two records),
18:1 (the two "???" ACs), 19:1 (final boss, with its own extra code, §9). Names from `missions.md`.

## 2. Timing (code)

- **One game step per frame**, at most 22.0 steps a second (frame end waits 715 scanlines; `enemy-units.md` §1).
- **Think = message 0, once every 16 steps per object**: engine `0x8007F574` sends message 0 to the player every
  step and to exactly one other pool slot, slot = step counter `0x801EA9D4` mod 16 (`0x8007F5F0`). An enemy in slot
  5 thinks on steps 5, 21, 37… So 16 enemies never think on the same step.
- **Per-tick routine every step** for every object (`0x8007E6A8` → object +0x60).
- Other messages the think routine handles: **1–3** (senders not traced; the argument is another object, so
  probably "hit by / bumped by" `guess`): target = that object, then 30% chance (rand < 9,831) to re-pick the move
  set at once; **4** = landed (clears
  vertical speed and the air flag, re-picks the move set); **8** = blocked by a stage box (argument = the box): go
  to the box centre using the record's obstacle command; **9** = reached the current waypoint (§6).

## 3. The record (data layout, code for the meaning)

All offsets from the record start. u16 / s16 / s32 little-endian.

| Offset | Type | Meaning |
|---|---|---|
| +0x00 | u8 | **legs class**: 0 = biped (must kneel to fire a cannon, weapon kind 2); 1, 2, 3 = fires cannons standing. 1 / 2 use the glider state routine `guess` on names |
| +0x01 … +0x14 | 5 × 4 bytes | sound cues {animation frame, sound id, volume, 0} for step, second step, landing, jump, extra `guess` on the order |
| +0x16 | u16 | **lift**: upward speed gained per tick while climbing. 0 = this AC never leaves the ground (no fall check either) |
| +0x18 | u16 | max climb speed |
| +0x1A / +0x1C | u16 | air: sideways acceleration per tick / max sideways speed |
| +0x1E / +0x20 | u16 | ground boost (and glider walk): acceleration per tick / max speed |
| +0x22 | u16 | turn step per tick toward the target (4,096 = full turn); copied to object +0x7A |
| +0x24 | u16 | cannon recoil factor (× the shot type's recoil >> 8, pushed back along the shot) |
| +0x2C, +0x2D | u8 | blade joints (base, tip) |
| +0x2F | u8 | number of ground-dust joint pairs for the glider (0 on bipeds) |
| +0x30 … +0x37 | u8 pairs | foot joint pairs for dust (bipeds use the first two pairs) |
| +0x38 | u16 | which flame / flash bits (object +0x164) may show |
| +0x3A, +0x3B | u8 | boost start sound, boost loop sound |
| +0x3C / +0x3E / +0x40 | u8 / u16 / u8 | **blade** hit flags / attack / impact. Attack 0 = no blade |
| +0x42 | u16 | blade reach in the low 12 bits (0 = never swings); bit 0x8000 = "area" blade (hits anything within reach of the body instead of along the blade) |
| +0x44 | u16 | ticks to wait after a swing |
| +0x46, +0x47 | u8 | ground swing: hits on animation frames between these (stock 6 and 12) |
| +0x48, +0x49 | u8 | air swing: same (stock 5 and 8); 0xFF = no air swing |
| +0x4A | u8 | swing sound |
| +0x4B | u8 | explosion set (index into a 36-byte table in the module) |
| +0x4C | u16 | **number of weapons** (0–3) |
| +0x4E + 40 × k | 40 bytes | **weapon k** (below) |
| +0xC8 / +0xCA / +0xCC | u16 | **number of modes** (≤ 8) / **move sets** (≤ 12) / **actions** (≤ 32) |
| +0xCE | u8 | obstacle command (used on message 8): 0x01, 0x30 or 0x41 |
| +0xCF + m | u8 × 8 | pick weight of mode m |
| +0xD8 + 88 × m | 88 bytes | **mode m** (below) |
| +0x398 + a | u8 × 32 | **action list**: command code of action a |
| +0x3B8 + 33 × s | 33 bytes | **move set s**: weight of "do nothing", then one weight per action |

Not understood: +0x15, +0x26 … +0x2B, +0x2E. `guess`: +0x28 = 0xFFFF everywhere.

**Weapon (40 bytes):**

| Offset | Type | Meaning |
|---|---|---|
| +0x00 | u16 | **kind**: 0 or 0x80 = aimed gun (arm); 1 = lock-on launcher; 2 = cannon |
| +0x02 | u16 | **shot code**. Kind 0: high byte ≠ 0 → top nibble 2 / 4 / 6 picks an engine shot table (`0x80097F28` 24-byte rows, `0x800981C8` 36-byte rows, `0x80097DCC` 24-byte rows), next nibble = row, 7 = fixed speed 600; high byte 0 → bullet table `0x80096740` (28-byte rows) row = low nibble. Kind 1: low nibble < 11 → missile table `0x80096858` (8-byte rows), else special launcher (value − 11). Kind 2: low nibble 0–9 = which cannon shot (ten engine spawners), table `0x800968B8` (6-byte rows: speed, recoil, …, reload). Bits: 0x10 = fire the whole burst in one tick; 0x20 = (kind 1) wait for the full lock count; 0x40 = alternate between the two muzzle pairs; 0x80 = (kind 1) spread index |
| +0x04 | u8 | passed into the shot (meaning per shot type, not read) |
| +0x05, +0x06 / +0x07, +0x08 | u8 | muzzle joints (from, toward) / second pair |
| +0x0B | s8 | arm pose while this weapon is held (object +0x84) |
| +0x0C | u8 | fire animation started after a burst (0xFF = none); firing waits until it ends |
| +0x0D | u8 | pick weight |
| +0x0E | u8 | seconds the weapon is kept before the next pick (× 60 refreshes) |
| +0x0F | u8 | fire chance per tick when ready and on aim: (value + 1) / 256 |
| +0x10 | u8 | burst size (kinds 0 and 2) |
| +0x11 | u8 | **lead**: 0 = aim at the target; else aim ahead using the target's movement since the last tick, the shot speed and this factor (`0x800155DC`, formula not read) |
| +0x12 | s16 | range |
| +0x14 … +0x1A | s16 × 4 | aim box: pitch down, pitch up, yaw left, yaw right (stored positive; e.g. 600 / 600 / 550 / 550) |
| +0x1C, +0x1E | s16 | kind 1: max number of locks, ticks per lock |
| +0x20 | u8 | ticks to wait after a burst (kind 2 uses the shot table's reload instead) |
| +0x22 / +0x24 / +0x26 | u8 / u16 / u8 | hit flags (0x17 solid, 0x27 energy) / **attack** / impact |

So the damage of a mission AC's shot is **the weapon's own attack**, not the placement's (placement +0x18 is 0–200
for ACs and is not read by this code). Damage to the player then follows `stage-enemies.md` §5 (half the VS loss).

**Mode (88 bytes):** +0 s32 enter distance, +4 s32 stay distance, +8 s32 near/far split, +0xC u16 max time in the
mode (refreshes), +0x0E **far table** and +0x32 **near table**, 36 bytes each: 12 move-set weights, then 12 u16
"keep this move set for" times (refreshes). Distances are compared with the target picker's return value, which is
**2 × the flat distance**: halve the file values to get world units. `0x7FFFFFFF` = any distance.

## 4. What it does (code)

**Think (every 16 ticks), `0x800A8AE4` message 0:**
1. Pick the target: nearest object of another team, shared out between team-mates (`0x8007931C`; score = distance ×
   (team-mates already on it + 1) ÷ team size). d = 2 × flat distance, −1 if nobody.
2. If the AC has a waypoint group and the waypoint logic gives a waypoint (§6), the mode comes from that waypoint.
   Otherwise keep the mode while d < its stay distance and its time isn't up; else weighted pick among the modes
   whose enter distance is above d (the current one is tested with its stay distance).
3. near = d < the mode's split. Take that table. If the current move set's time is up, weighted pick of a new move
   set and restart its clock.
4. **Action:** weighted pick over the move set's row ("nothing" + actions). If an action comes up, issue its
   command (§5). Most rows have "nothing" at 100 against 30–90 for everything else, so an AC changes what it is
   doing on roughly one think in two or three.
5. **Weapon:** if the held weapon's keep time is up, weighted pick of the wanted weapon. The swap happens in the
   per-tick routine when no reload wait is running; a kneeling biped stands up first.

**Per tick, `0x800AA340`:**
1. Dying (object +0x49 ≠ 255): dust, explosion sequence, then remove.
2. Inside the current waypoint's box → send itself message 9.
3. **Blade** (if attack ≠ 0 and its wait is 0): target within ±1,000 in height and inside the sight box (range =
   reach, pitch ±512, yaw ±512) → swing (command 0x20, or 0x21 when airborne), wait = record +0x44. No dice.
4. **Weapon** by kind:
   - **Gun (0)** `0x800A9AA4`: aim (sight test from the muzzle with the weapon's range and box; on aim = inside
     the box). If no burst is running: needs on aim, then the fire chance; burst = burst size. Each tick one shot
     (or all at once with bit 0x10), muzzle flash, then after the last shot the wait.
   - **Launcher (1)** `0x800A9E48`: while the target stays in the box a counter runs; every "ticks per lock" it
     adds one lock, up to the max. With at least one lock (or all of them with bit 0x20) and the fire chance: fires
     one missile per lock. A target with status bit 8 (object +0x38) makes each launch tick fail half the time.
     Missiles get a random start direction from the missile table.
   - **Cannon (2)** `0x800A92C8`: a biped first kneels (command 0x22) and fires only once the kneel animation has
     finished; other legs fire at once. Needs on aim and the fire chance, fires one shot, applies recoil, waits the
     shot type's reload.
5. Guns turn the arm toward the aim point (object +0x7E pitch, +0x82 yaw); launchers and cannons don't.

## 5. The command codes (the action "opcodes")

A command is stored in object +0x4A (and +0x45 while it runs) with a target point; the state routine (`0x800AADD8`
biped, `0x800AC210` glider) turns it into an animation and a movement routine. Directions are relative to the AC's
facing, which turns toward its target (or waypoint) by the turn step. Angles in 4,096ths; **which sign is left is
not read** (test 89).

| Code | Meaning | Movement |
|---|---|---|
| 0x00 | stand | stop animation, then idle |
| 0x01 … 0x08 | **walk**: forward, forward +512, forward −512, side +1,024, side −1,024, back (+2,048), back +1,536, back +2,560 | biped: speed comes from the walk animation of the body (start animation 1 / 3 / 5 / 8 / 11 / 14 / 16 / 18, loop = +1). Glider: accelerate by +0x1E a tick up to +0x20. The target point is the target ± a random 250 on x and z |
| 0x30 … 0x37 | **ground boost**, same 8 directions in the same order | accelerate by +0x1E a tick up to +0x20, with flame and boost sound. Biped only |
| 0x38 | **boost brake**: slows by +0x1E a tick, showing the boost animation that matches its drift; under 20 units of speed it stands. Issued instead of a walk action that comes up during a boost | biped only |
| 0x40 | **jump / climb** to a height: target height = (own floor if object +0x107 = 1, else the target's height) − rand(object +0x104) − 100 | jump animation 22, then climbs by lift up to max climb while below the wanted height; gravity 256 a tick, max fall 9,600 |
| 0x41 … 0x48 | **air move**: forward, forward +512, forward −512, back, back +1,536, back +2,560, side +1,024, side −1,024 (note: not the walk order) | accelerate by +0x1A a tick up to +0x1C; no input = brake by +0x1A ÷ 4 |
| 0x49, 0x4A | two more air moves (glider only) | not read |
| 0x4B | fall | set by the code itself when the floor is more than 50 below and nothing is under the feet |
| 0x20 / 0x21 | blade swing on the ground / in the air | air swing flies at the target (4 × lift) |
| 0x22 / 0x23 | kneel for a cannon / stand up | biped only |
| 0x60 / 0x61 | stagger / knock-down | from hits |
| 0x80 / 0x81 | hit recoil on the ground / in the air | from hits with impact |

Speeds are in 64ths of a world unit per tick (the movement step shifts by 6). Example: max boost 7,680 = 120 units
a tick = about 2,640 units a second at full frame rate.

Commands the dice can issue are only the ones in the record's action list; on the disc those are 0x00–0x08,
0x30–0x37, 0x40–0x48 `data`. The issuing routine (`0x800A88A8`) bends them to the AC's state: a walk or boost
action that comes up **while airborne** becomes "air forward, heading down" (it lands); an air action that comes
up **on the ground** becomes a jump (0x40) first; an air action while already flying has a 70% chance to keep the
current height target and 30% to roll a new one. So the move set alone decides the style (see the examples: "walk",
"boost" and "air" move sets).

## 6. Waypoints (code)

Used when the handler sets object +0x106 ≠ 0 (missions 6, 9, 14 and 17). Waypoints are the map's **zone points**
(class 0xF8, `missions.md` "Point classes") whose byte +0x2A equals the group. Per point: +0x28 / +0x29 = up to
two linked points, **+0x2B = the mode to use while heading there**, +0x2C = goal kind, +0x2E / +0x2F = goal values.
- Goal pick (`0x800A83FC`, each think): among the group's points with a goal kind, the best score wins. Kind 1:
  256 − |AP × 256 ÷ full AP − value| (a point "for when I'm at this much health": retreat spots). Kind 3:
  rand(value, plus the second value if it is already the goal).
- Inside the goal's box (point ± signed bytes +0x22 … +0x27 × 256): no waypoint, normal mode rules.
- Else the next waypoint = the nearest linked point that leads to the goal (visible sections preferred), the mode
  is taken from it, and commands aim at the waypoint instead of the target. Arriving sends message 9, which steps
  to the linked point with the shorter route.

## 7. Hits and death (code)

- Damage: engine hit routine `0x8007AF00`: AP (object +0x168, plain points from the placement) −= attack, or
  attack × (8 − energy class) ÷ 8 + 1 for energy hits. Same as every non-player object.
- A hit with impact: kneeling ACs keep kneeling; otherwise recoil command 0x80 (ground) or 0x81 (airborne, or a
  strong hit when lift ≠ 0), pushed by the hit.
- AP 0: death sequence with the record's explosion set, then the object is removed (placement state 3).
- Hit flag 0x40 makes the target smoke; 0x80 sets it burning: damage ÷ 16 per tick for 100 ticks (engine, any object).

## 8. Three records read (data, from the tool)

- **Mission 11 type 1 (Goldy / Super Bow pair, AP 13,000):** legs class 2 (glider), no blade. Weapon 0: gun, attack
  1,530, range 9,800, 51/256 a tick, 2 shots at once from alternating arms, 18 ticks wait, lead 5. Weapon 1:
  launcher, attack 830, 3 locks of 15 ticks, all 3 at once. One mode at any distance, near = under 3,500. Six move
  sets: 0 walk toward, 1 walk away, 2 walk around, 3 fly toward, 4 fly away, 5 fly toward. Far: mostly fly toward
  (weights 40 + 40 of 128); near: only walk away or fly away. Each kept 3 seconds.
- **Mission 16 type 3 (Nine-Ball, AP 15,000):** legs class 3 (fires the cannon standing), blade attack 1,500
  reach 1,000. Gun attack 435 energy, range 18,000, fires every tick it can (6 ticks apart); launcher 2 locks of 5
  ticks; cannon attack 3,520, 16 ticks apart. Boost max 7,680, turn 512. Two modes; nine move sets: walk toward /
  away / around, boost toward / away / toward, fly toward / away / toward. Far favours boost toward and fly toward;
  near allows only "toward" sets: he stays on top of you.
- **Mission 16 type 1 (six units, AP 5,000):** a biped that never jumps high (same lift), two guns attack 528,
  6/256 a tick, bursts of 4, and an "area" blade (reach 500, attack 1,500, 5 ticks between swings, no air swing).
- **Two-record enemies (missions 7 type 4 and 17 type 1):** the mission's own per-tick code swaps the record
  pointer: every 10 ticks, 20% chance to go from the "hold still and shoot" record to the "move" record and 70%
  back; while holding it stands, turns to the player 64 a tick and uses weapon 1. The tool lists both records.

## 9. Mission-specific layers (code, partly read)

- Most handlers only set the record, team (2 = enemy; Barrel 1), fly height range (+0x104 = 3,000 / 4,000 /
  5,000) and waypoint group.
- **Mission 19 (final boss)** replaces the state, think and hit routines with its own (`0x800A4310` 1,443
  instructions, `0x800A2684`, `0x800A599C`) and, **when all 19 other missions are complete (`0x8003EACB` ≠ 0),
  rewrites its record's movement numbers** before the fight: lift 80, max climb 10,240, air 2,048 / 57,344, boost
  1,536 / 32,768. Its own routines are **not read**.
- Mission 17's handler gives each gate attacker a waypoint group from the placement it came from.

## 10. For Armored-CoreR

A player for these records needs: the record (read from the player's disc by offset, §1), a 16-tick think phase per
enemy (offset by its slot), a 60 Hz clock, the weighted pick, the command set of §5 mapped onto ACR's own AC
movement (walk / boost / air in 8 directions, jump to a height, kneel, swing), the three weapon routines of §4, and
the waypoint rule of §6 for missions 6, 9, 14 and 17. Shot speeds, missile turn rates and cannon shot types come
from engine tables (addresses in §3) that this chat did not dump.

## 11. Open

- Shot tables (`0x80096740`, `0x80096858`, `0x800968B8`, `0x80097DCC`, `0x80097F28`, `0x800981C8`) and the ten
  cannon spawners: values per row.
- The lead formula (`0x800155DC`).
- Mission 19's own routines; glider commands 0x49 / 0x4A; which leg type is class 1 / 2 / 3; flag 0x100 in the team
  word (set on most named Ravens, clear on Hercules and the final boss).
- Left / right sign of the direction offsets; record bytes +0x15, +0x26 … +0x2B, +0x2E.
- Mission 6: Barrel's only weapon has range 0 in the file; whether mission code changes it was not checked.

## How we know

Disassembly of the work packs in the sandbox (capstone), a routine fingerprint over all 20 modules (the library
matches in every one), and the dump tool over every record. No game code or disc bytes in this doc.
