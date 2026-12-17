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
- Other messages the think routine handles: **1–3** (senders: §12.9: "the player fired at you", the
  argument is the player): target = that object, then 30% chance (rand < 9,831) to re-pick the move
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
| +0x02 | u16 | **shot code**. Kind 0: high byte ≠ 0 → top nibble 2 / 4 / 6 picks an engine shot table (`0x80097F28` **40**-byte rows, `0x800981C8` 36-byte rows, `0x80097DCC` 24-byte rows), next nibble = row, 7 = fixed speed 600; high byte 0 → bullet table `0x80096740` (28-byte rows) row = low nibble. Kind 1: low nibble < 11 → missile table `0x80096858` (8-byte rows), else special launcher (value − 11). Kind 2: low nibble 0–9 = which cannon shot (ten engine spawners), table `0x800968B8` (6-byte rows: speed, recoil, …, reload). Bits: 0x10 = fire the whole burst in one tick; 0x20 = (kind 0) fire along the gun's angles, (kind 1) wait for the full lock count; 0x40 = alternate between the two muzzle pairs; 0x80 = (kind 1) spread index. **Chat 4j: these tables and spawners are the player's weapon shots; the code is a player weapon's model number (§12)** |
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
| 0x80 / 0x81 | hit recoil on the ground / in the air | from hits with impact (§12.9) |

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
  hit pushing it up at all, when lift ≠ 0), pushed by the hit. Line by line: §12.9.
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
  1,536 / 32,768. **Compared with the library 2026-12-17: they are a second, slightly changed copy of it** (§9a).

### 9a. The final boss's routines against the library (mission 19, FDAT 95; read 2026-12-17) `code`

Module 19 holds the enemy-AC library twice: the ordinary one (start `0x800A6F3C`, §1) and, in front of it
(`0x800A1D60`-`0x800A5CDC`), a copy for the boss. Each routine of the copy was matched to its library routine by
instruction shape (addresses masked), then the differences were read where marked.

| Boss routine | Library twin (offset) | Instructions | Result |
|---|---|---|---|
| **hit `0x800A599C`** | +0x3CC0 | 208 / 208 | **the same routine** (two address words differ: they name library movers). So the boss is hit, pushed, knocked into the air and **starts dying at AP 0 (`0x8007B024`) like every enemy AC**: it is not kept alive. The hook then counts 72 passes to the win |
| waypoint pick `0x800A2034`, gun `0x800A2FA8`, `0x800A1D60`, `0x800A1E6C`, `0x800A3A8C`, `0x800A3FF8` | +0x1920, +0x2FC8, +0x164C, +0x1758, +0x41D4, +0x0000 | equal | the same |
| death routine `0x800A3470` with its own sequence `0x800A334C` | +0x380C (which calls the engine's `0x8007B0D8`) | 22 / 22; 73 own | read, below (per tick) |
| command issuer `0x800A2440`, walk mover `0x800A394C` | +0x1DCC, +0x409C | 145 / 143, 80 / 78 | read: where the library tests for the take-off animation 0x16, these also accept the boss's 0x2D (`0x800A2538`, `0x800A3998`). Nothing else |
| **per tick `0x800A34C8`** | +0x3864 | 281 / 279 | read, below: the end of its death, and two more flames |
| weapon aim `0x800A2D50` | +0x2564 | 150 / 162 | read: the library writes the aim angles (object +0x7E … +0x82) one of two ways by the weapon entry's first word (`0x800A9698`); the boss always writes them the first way (+0x7E, +0x80 = 0, +0x82 = −angle, `0x800A2F48`). What the two ways mean was not followed |
| **think `0x800A2684`** | +0x2008 | 435 / 343 | read, below: chained air moves, always reacts to being shot at |
| **state `0x800A4310`** | +0x42FC | 1,443 / 1,241 | read, below: animation swaps for one flying form |
| **blade hit test `0x800A3C04`, ground blade mover `0x800A4078`** | +0x0CF4, +0x0FD8 | 253 / 185, 166 / 112 | read, below: the area blade's centre, and **a MOONLIGHT wave on every ground swing** |
| (none) | cannon +0x27EC, launcher +0x336C, the other movers | | the boss copy has none of its own; where it needs them it calls the ordinary library's (the hit routine names the kneel mover `0x800A83B4`, the state the air mover `0x800A7644`) |

**The switch is object +0x14C.** The boss's handler (`0x800A5CDC`) sets it to 1 (`0x800A5D80`) and nothing in the
module writes it again; every difference read so far is behind a test of it. The handler also sets team 2, the
record `0x800AC5E8`, fly height range 4,000 (+0x104), waypoint group 0 (+0x106), +0x107 = 1 (heights from its own
floor), and a per-tick wrapper `0x800A392C`.

**State: one flying form** (the same commands, other animations):

| When | Library animation | Boss (with +0x14C) | Where |
|---|---|---|---|
| every air move 0x41-0x48 | 0x1A, 0x20, 0x21, 0x1B, 0x22, 0x23, 0x1C, 0x1D by direction | **0x2F for all eight**, with the library's own air mover and turn | `0x800A4FA0` … `0x800A5230` (8 cases); also `0x800A44A0` … `0x800A4580` → `0x800A45B8` |
| take-off (command 0x40) | 0x16 | **0x2D** | `0x800A4F0C` |
| in the air after take-off | 0x19 | **0x2F** | `0x800A4F50` |
| fall (0x4B) | 0x18 | **0x2F** | `0x800A45A0` |
| landing | 0x17 | **0x2E** | `0x800A53D4`, `0x800A5404` |

So it changes shape to fly: 0x2D on the way up, 0x2F while flying whatever the direction, 0x2E coming down
(what the three animations look like on model 179 was not checked). **Every other changed spot of the state
routine was read and is the same thing**: a second landing animation 0x24 also becomes 0x2E (`0x800A54BC`,
`0x800A54EC`); after a ground blade swing (animation 0x38) the take-off uses 0x2D (`0x800A4EA4`); and the tests
that ask "is it taking off / landing" accept the new numbers beside the old (0x16 or 0x2D at `0x800A4354`; 0x17
or 0x2E at `0x800A527C`, `0x800A5384`; 0x24 or 0x2E at `0x800A5474`). One spot differs in kind: at `0x800A57B0`
the boss only clears bit 0x10 of +0x36 and leaves, where the library goes on to look at the running animation.

**Think: air moves are chained, not diced from the move set.** Where the library dices an action from the
current move set, the boss, **while airborne** (+0x46 = 0xC0), instead picks its next air move from a table keyed
by the command it holds (+0x4A), weights in brackets (`0x800A2B90`-`0x800A2CCC`, jump table `0x800A0EF0`, tables
`0x800ACB2C`-`0x800ACB7B`; the dice `0x800151B4` is the library's weighted pick):

| Holding | Next (weight) |
|---|---|
| none (0x00) | forward 0x41 (15), forward +512 0x42 (10), side +1,024 0x47 (10), side −1,024 0x48 (10), forward −512 0x43 (10) |
| forward 0x41 | 0x41 (10), 0x42 (5), 0x43 (5) |
| forward +512 0x42 | 0x41 (15), 0x42 (10), side 0x47 (5) |
| forward −512 0x43 | 0x41 (15), 0x43 (10), side 0x48 (5) |
| back 0x44 | 0x44 (5), back +1,536 0x45 (10), back +2,560 0x46 (10) |
| back +1,536 0x45 | 0x44 (5), side 0x47 (10), 0x45 (5) |
| back +2,560 0x46 | 0x44 (5), side 0x48 (10), 0x46 (5) |
| side +1,024 0x47 | 0x42 (10), 0x47 (5) |
| side −1,024 0x48 | 0x43 (10), 0x48 (5) |
| any other command | nothing new this think |

The pick is set with the engine's command setter (`0x8007B598`) through a boss-only helper (`0x800A23D4`) that
gives it a random goal offset: x and z each rand(8,000) − 4,000, and up to 2,000 **up** (y = −rand(2,000)). On
the ground it dices from its move set as the library does. Also behind the switch: the block just before it that dices a new move set (it stores
object +0x138) is skipped for the boss (`0x800A2B0C`); how its move set changes otherwise was not followed. Two more differences, both read:
- **Shot at, it always reacts.** On messages 1-3 (someone fired at it, §12.9) the library takes the sender as
  its target and then goes on to a new action only 30 % of the time (rand() < 0x2667, library `0x800A9014`). The
  boss's copy has no dice (`0x800A2764`-`0x800A27A8`): **every such message makes it pick a new action at once**
  (in the air: the next link of the chain above).
- On message 4 (landed) the library clears +0x49 when the running command is 0x61 and +0x49 is not 255
  (`0x800A8FE0`); the boss's copy has no such test. What command 0x61 is was not read.

**Blade.** The boss's record has the area blade (+0x42 = 0x9388: reach 904, bit 0x8000).
- *Hit test* (`0x800A3C04`): the library puts the area's centre its reach ahead of the AC; the boss's copy puts
  it a fixed **1,000** ahead (`0x800A3C58`, `0x800A3CA0`). (Its line-blade branch was also rewritten, to two
  fixed joint pairs 10-12 and 6-16 with the half-step sample; the boss never takes that branch.)
- *Ground swing* (`0x800A4078`): a flag (`0x800ACBC4`) is set to 1 on the swing's first frame (`0x800A40B0`).
  On the first pass of the hit frames, right after the hit test, the boss **fires a blade wave** and clears the
  flag (`0x800A4194`-`0x800A423C`): the model-shot spawner `0x8008FA6C` with row **6, the MOONLIGHT wave**
  (`../../mapping/blade.md`: the big fast wave with cyan light), from its position raised by half its height
  (+0x2A ÷ 2), level along its facing (+0x12), range 10,000, hit record `0x800A1064` = flags 7, **attack 5,120**,
  impact 32: the same attack as the player's MOONLIGHT wave. One wave a ground swing. The boss copy has no air-swing
  mover of its own (none matched the library's +0x1198), so no wave was found for the air swing.

**Per tick** (`0x800A34C8`):
- *Its death is its own.* Dying (+0x49 ≠ 255), the library's death routine (+0x380C) makes dust at the feet and
  then runs the engine's death sequence (`0x8007B0D8`). The boss's copy (`0x800A3470`) makes the same dust and
  then runs **a routine of its own, `0x800A334C`**: while +0x49 counts down by one a pass, every second pass an
  explosion at a random spot on the body (x and z within ± its +0x72, up to its +0x74 high; `0x8008CA14` and
  `0x8008D56C` with the numbers of the death table row), and every fourth pass a sound (table row +0x1A, heard
  from 16,000 / 18,000). No final blast: when +0x49 reaches 0 it is over. The hit routine hands the start of dying 60 for this
  record (its +0x4B is 0: the first of the two values); if that is the count (`guess`), the explosions last 60
  passes and the hook's win comes 12 passes after them.
- *The end of its death.* When the sequence is over the library **removes the
  object** (`0x8007EE04`, library `0x800AA840`). The boss's copy instead gives it command 0 (stand) through its
  issuer and clears its think routine (+0x5C = 0) (`0x800A356C`-`0x800A357C`): **the dead boss stays on the map,
  standing**, while the hook counts its 72 passes to the win.
- *Flames.* While the flying animation runs, two more bits (0x11000) are added to the flame mask kept in +0x164
  (`0x800A3510`): two more jets shown.

**For an engine (Armored-CoreR):** play the final boss with the ordinary enemy-AC player and its record; that
is right for the hit, the gun, the waypoints and everything on the ground as far as read. Add: one flying
animation set (0x2D / 0x2F / 0x2E), the air-move chain above while airborne, a MOONLIGHT wave on each ground
swing, its own death (small explosions all over it, no final blast, the body left standing), and the all-19
movement numbers. It also reacts to every shot fired at it
(the library: 30 %). Every difference between the two copies is now accounted for except the meaning of
the aim's two ways and of command 0x61; none of it was watched in play.

- Mission 17's handler gives each gate attacker a waypoint group from the placement it came from.

## 10. For Armored-CoreR

A player for these records needs: the record (read from the player's disc by offset, §1), a 16-tick think phase per
enemy (offset by its slot), a 60 Hz clock, the weighted pick, the command set of §5 mapped onto ACR's own AC
movement (walk / boost / air in 8 directions, jump to a height, kneel, swing), the three weapon routines of §4, and
the waypoint rule of §6 for missions 6, 9, 14 and 17. Shot speeds, missile turn rates and cannon shot types come
from engine tables (addresses in §3) that this chat did not dump.

## 11. Open

- ~~Shot tables (`0x80096740`, `0x80096858`, `0x800968B8`, `0x80097DCC`, `0x80097F28`, `0x800981C8`) and the ten
  cannon spawners: values per row.~~ **Settled in chat 4j (§12):** they are the VS engine's weapon tables and
  spawners, byte for byte; `../../weapon-map.md` §2 describes every field.
- ~~The lead formula (`0x800155DC`).~~ **Chat 4j (§12):** the main program's aim-ahead routine, the one the
  player's own lock uses; the weapon's lead value is its number of passes.
- Open after chat 4j: ~~the think and the issuer line by line~~ (**chat 4l, §12.7**); ~~the weapon routines~~ (**chat 4m, §12.8**); ~~the four-legs state routine and the movement routines, line by line~~ (**read in chat 4k,
  §12.6**; ~~the biped's~~ **chat 4o, §12.10**; the blade movers `0x800A31E4` / `0x800A33A4` and the kneel mover
  `0x800A3684` are still unread);
  cannon numbers 1 and 2 against the player's list; the C spawner's extra argument 0x31 on cannon 6.
- Mission 19's own routines; glider commands 0x49 / 0x4A; which leg type is class 1 / 2 / 3; flag 0x100 in the team
  word (set on most named Ravens, clear on Hercules and the final boss).
- Left / right sign of the direction offsets; record bytes +0x15, +0x26 … +0x2B, +0x2E.
- Mission 6: Barrel's only weapon has range 0 in the file; whether mission code changes it was not checked.

## 12. Chat 4j (2026-12-02): what the weapons fire, the lead, the set-up; mission 11's pair

Read for the enemy-AC player Armored-CoreR needs (first mission: Attack Terrorists). Addresses are **mission 11's**
(library start `0x800A220C`); "+0x…" is the offset from the library start, the same in every module (§1).

### 12.1 Every mission shot is one of the player's weapon shots `code` + `data`

The missions engine (FDAT 207) carries the VS engine's (FDAT 209) weapon-shot spawners and tables unchanged.
Compared in the sandbox: each table byte for byte, and the first 120 instructions of each spawner after masking
link addresses. The spawners sit `0x1408` higher than in the VS engine. Both engines load at `0x80050DD8`, so
FDAT 207 file offset = address − `0x80050DD8`.

| Shot | Missions spawner | VS spawner | Missions table (row) | VS table |
|---|---|---|---|---|
| A bullet streak | `0x8008C038` | `0x8008AC30` | `0x80096740` (28) | `0x80091198` |
| B billboard shot | `0x8008F2C8` | `0x8008DEC0` | `0x80097F28` (**40**, not 24 as §3 said) | `0x80092980` |
| C model shot | `0x8008FA6C` | `0x8008E664` | `0x800981C8` (36) | `0x80092C20` |
| D energy streak | `0x8008ECD4` | `0x8008D8CC` | `0x80097DCC` (24) | `0x80092824` |
| E dispenser | `0x8008DFD4` | `0x8008CBCC` | `0x80097EB8` (28) | `0x80092910` |
| F mine | `0x8008E794` | `0x8008D38C` | — | — |
| timed shell | `0x8008C5C8` | `0x8008B1C0` | — | — |
| seeking missile | `0x8008C478` | `0x8008B070` | types `0x800986BC` (40) | `0x80093114` |
| launcher table | — | — | `0x80096858` (8) | `0x800912B0` |
| cannon table | — | — | `0x800968B8` (6) | `0x80091310` |

So `../../weapon-map.md` §2 (families, every table field, what each player weapon fires) describes mission shots
too, and an engine that already plays the player's weapons has every mission shot.

**The generic spawner `0x8007D774`** (units, and the AC's gun and launcher) picks by the shot record's word +0
(`0x8007D898`…): bits 12–14 = **class**, bits 8–11 = **sub-kind**. Class 0 → by sub-kind: 0 = A (look taken from
the record), 1 = `0x8008C28C`, 8 = seeking missile (type = record +0xA), 9 = E dispenser; class 2 = **B, row =
sub-kind**; class 4 = **C, row = sub-kind**; class 5 = `0x8008FFB4`; class 6 = **D, row = sub-kind**; class 7 =
the timed shell at speed 600. This names the kinds `enemy-units.md` §10 left undecoded: the class-2 "energy
weapon" of 9:2 / 10:1 is a B shot, the class-7 shot of 5:2, 1:2 and 15:3 is the timed shell (the player's
WC-GN230 / WC-IR24 kind), and 7:2's `0x8008E794` is the mine.

**An AC weapon's shot code is a player weapon's model number:**
- **Gun** (`0x800A51D4`, +0x2FC8; mission 6 `0x800A9AA4`): the code's high byte goes into the shot record as
  class and sub-kind (`0x800A54A0`). High byte 0 → A, row = low nibble (model 0–9; the whole look is copied from
  the table row into the record, `0x800A52C0`–`0x800A5354`); `0x2r` → B row r (model 20 + r); `0x4r` → C row r
  (model 40 + r); `0x6r` → D row r (model 60 + r); `0x7…` → timed shell. The speed used for the lead is the
  row's (+8 for A, +0 for B / C / D; 600 for class 7). Low byte: 0x10 = the whole burst in one tick; 0x20 = fire
  along the gun's angles (record bit 15); 0x40 = take the two muzzle pairs in turn (by the parity of the shots
  left). Range handed over = the weapon's range + 400. Hit record = the weapon's flags, attack, impact.
- **Launcher** (`0x800A5578`, +0x336C; mission 6 `0x800A9E48`): low nibble < 11 → row of the launcher table =
  the player's missile model: byte +0 = **missile type** (row of `0x800986BC`), byte +1 → record +0xE, u16 +4 /
  +6 = random start direction (rand(n) − n ÷ 2 on each axis); shot record sub-kind 8. Low nibble ≥ 11 → sub-kind 9
  (the dispenser) with record +0xA = code − 11. Bits: 0x10 = every locked missile in one tick (else one a tick);
  0x20 = waits for the full lock count; 0x40 = muzzle pairs in turn; 0x80 = fan index (missiles left × 2). The
  code's high byte is not read.
- **Cannon** (`0x800A49F8`, +0x27EC; mission 6 `0x800A92C8`): low nibble through a jump table (module 11
  `0x800A0F58`): 0 and 9 = an A streak with its own look (sprite 7, width 20, trail 3, sound 4: WC-CN35's; 9 the
  same with other colours); 1 = B row 7; 2 = B row 6; 3 = timed shell, after a sight-line test (`0x8007DEA4`);
  4 = B row 5; 5 = D row 1; 6 = C row 3 (with an extra argument 0x31, not read); 7 = C row 1; 8 = C row 2. The
  player's cannon models agree for 4, 5 and 6 (WC-XP4000, WC-XC8000, WC-01QL); `weapon-map.md` lists 1 = B #6 and
  2 = B #7, the other way round (which note is right: open).

### 12.2 Aim, lock and lead (`0x800A4770`, +0x2564) `code`

Called by all three weapon routines with (object, weapon, 0, shot speed):
1. Muzzle position from the weapon's first joint pair (`0x8007A1BC`); none → not on aim.
2. Sight test `0x80079828` from the muzzle with the weapon's range and box (+0x12 … +0x1A). Not seen, or the
   "inside the box" bit (result +0x16 bit 1) clear → lock counters cleared, not on aim. **No wall test:** in the
   whole library the sight-line test `0x8007DEA4` has one caller, cannon 3 (`0x800A4DDC`); the think and the
   per-tick routine call none. So an enemy AC fires its gun and its launcher at a target behind a wall (the
   shots then hit the wall).
3. **Lock counter** (every weapon kind): object +0x13B counts up to the weapon's "ticks per lock" (+0x1E); when
   it is there and the weapon is a launcher, object +0x13C (locks) gains one, up to +0x1C, and the counter
   restarts.
4. **Lead**: with weapon +0x11 ≠ 0 it calls the main program's aim-ahead `0x800155DC(muzzle, object +0x10, shot
   speed, target position, target's movement, …, passes = weapon +0x11)`. The target's movement is its position
   now less the position kept at object +0x114 on the last call. With lead 0 it aims straight at the target.
   `0x800155DC` is the routine the player's own lock uses (Armored-CoreR has it: "aiming ahead", refined once per
   pass).
5. Writes the arm angles (+0x7E pitch; yaw to +0x82 for a gun, +0x80 otherwise) and returns 1.

### 12.3 Set-up `code`

- Common set-up `0x800A620C` (+0x4000): mode (+0x4B) and move set (+0x138) = 0; **object +0x16C × 4** (the
  spawn's copy of the placement's AP; what reads it afterwards was not followed, the hit level `0x8007B354`
  `guess`); the three clocks (+0x132, +0x134, +0x4C) = now; lock counters cleared; then one think (message 0)
  and one call of the state routine with the current command.
- Biped set-up `0x800A786C` (+0x5660): state `0x800A6508`, think `0x800A4214`, per tick `0x800A5A70`, hit
  `0x800A5ECC`, then the common set-up.
- Four-legs / tank set-up `0x800A878C` (+0x6580; modules 6, 7, 9, 11): the same with state `0x800A7940` and per
  tick `0x800A86F8` (+0x64EC), which is the plain per tick followed by a sound whose loudness follows object
  +0x12A (it falls by 256 a tick).

### 12.4 Mission 11's pair `code` + `data`

Both type handlers (`0x800A1B00`, `0x800A1B44`): team word 0x102, the record, the four-legs set-up, and then
**per tick = the plain `0x800A5A70`** (written after the set-up, so the sound wrapper is dropped). Neither sets a
fly height or a waypoint group. Radio line 57 calls both "four-legged ACs", so legs class 2 = four legs.

| | **Goldy** (type 1, placement 4; pilot Ideal, arena rank 28) | **Super Bow** (type 2, placement 5; pilot Superb Hunter, rank 24) |
|---|---|---|
| Gun | code `0x4050`: C row 0 = player gun model 40 (AW-RF120's shot), two at once, one from each arm | code `0x2000`: B row 0 = model 20 (WG-HG512's) |
| Launcher | `0x08B8`: launcher row 8 (WM-PS-2's): up to 3 locks, waits for all 3, all leave in one tick, fanned | `0x080A`: row 10 (WM-SMSS24's): up to 4 locks, one missile a tick |
| Cannon | — | `0x0006`: cannon 6 = C row 3 (WC-01QL's) |
| Blade | none | attack set, reach 0: never swings |

Which is which was a `guess` before (and the ranks were the wrong way round in `missions.md`): the arena roster
on the disc has rank 24 = AC Super Bow (hand gun, blade, missiles, cannon) and rank 28 = AC Goldy (weapon arms,
missiles, no blade), and each record's weapon numbers are that build's parts' own (attack, range, reload), with
one exception: Goldy's arms hit for 1,530 in the mission against the part's 2,120.

### 12.5 The library, routine by routine (offsets from the library start)

| Offset | Mission 11 | Instr. | What |
|---|---|---|---|
| +0x0000 … +0x0280 | `0x800A220C` … `0x800A248C` | 32, 10, 28, 7, 45, 38, 109 | seven small helpers (not read; the last two have 17 and 13 callers) |
| +0x0434, +0x0708, +0x09F0, +0x0CF4, +0x0FD8, +0x1198, +0x1478 | `0x800A2640`, `0x800A2914`, `0x800A2BFC`, `0x800A2F00`, `0x800A31E4`, `0x800A33A4`, `0x800A3684` | 181, 186, 193, 185, 112, 184, 65 | **movement routines**, installed by the state routines through the engine (`0x8007D160`, `0x8007D4BC`, `0x8007CEBC`, `0x8007C290`, `0x8007CD04`); `0x800A2914` is the one both state routines install most. Not read |
| +0x157C, +0x164C, +0x1758 | `0x800A3788`, `0x800A3858`, `0x800A3964` | 52, 67, 114 | not read |
| +0x1920 | `0x800A3B2C` | 232 | waypoint goal pick (§6) |
| +0x1CC0, +0x1D1C, +0x1D74 | `0x800A3ECC`, `0x800A3F28`, `0x800A3F80` | 23, 22, 22 | not read |
| +0x1DCC | `0x800A3FD8` | 143 | command issuer (§5) |
| +0x2008 | `0x800A4214` | 343 | think (§4) |
| +0x2564 | `0x800A4770` | 162 | weapon aim, lock, lead (§12.2) |
| +0x27EC | `0x800A49F8` | 503 | cannon |
| +0x2FC8 | `0x800A51D4` | 233 | gun |
| +0x336C | `0x800A5578` | 220 | launcher (then a 21-instruction distance helper at +0x36DC) |
| +0x3730, +0x380C | `0x800A593C`, `0x800A5A18` | 55, 22 | not read |
| +0x3864 | `0x800A5A70` | 279 | per tick (§4) |
| +0x3CC0 | `0x800A5ECC` | 208 | hit (§7) |
| +0x4000 | `0x800A620C` | 39 | common set-up (§12.3) |
| +0x409C | `0x800A62A8` | 78 | the biped's walk mover (installed eight times by the biped state) |
| +0x41D4 | `0x800A63E0` | 74 | not read (10 callers) |
| +0x42FC | `0x800A6508` | 1,241 | biped state (§5) |
| +0x5660 | `0x800A786C` | 19 | biped set-up |
| +0x56AC | `0x800A78B8` | 34 | not read (10 callers) |
| +0x5734 | `0x800A7940` | 878 | four-legs / tank state (modules 6, 7, 9, 11 only): **not read line by line** |
| +0x64EC | `0x800A86F8` | 37 | its per tick (§12.3) |
| +0x6580 | `0x800A878C` | 19 | its set-up |

### 12.6 Chat 4k (2026-12-02): how a four-legged AC moves `code`

Read line by line in module 11 (Goldy, Super Bow): the four-legs state routine `0x800A7940` (+0x5734), its
ground mover `0x800A2640` (+0x0434), the air mover `0x800A2914` (+0x0708) and the command issuer `0x800A3FD8`
(+0x1DCC). Object +0x46 = 0xC0 while airborne; +0x6C = the current animation; +0xD4 / +0xD6 / +0xD8 = speed x / y /
z (64ths of a unit, y down); +0x12 = facing.

- **Ground = glide, never a boost.** Walk commands 0x01-0x08 start the matching walk animation (2, 4, 6, 9, 0xC,
  0xF, 0x11, 0x13 for commands 1, 2, 3, 4, 5, 6, 7, 8; helper `0x800A248C`) and install the ground mover. The
  animation is only the look: each tick the mover turns toward the target (`0x8007BBAC`, object +0x7A), adds
  record +0x1E along facing + the command's offset (table `0x800A0EF0`: 1 = 0, 2 = +0x200, 3 = −0x200, 4 = +0x400,
  5 = −0x400, 6 = +0x800, 7 = +0x600, 8 = +0xA00; direction = (−sin, cos)) and scales the flat speed down to
  record +0x20. Stand (0x00, or any other command in this mover) brakes by record +0x1E a tick to 0
  (`0x80014790`). While moving on the floor it puts down dust from the record's joint pairs, one pair a tick in turn.
- **The boost commands 0x30-0x37 do nothing** in this state routine (jump table `0x800A15F8` sends them to the
  end). The issuer still sends them; mission 11's records have none.
- **Jump (0x40), legs class 2:** stops first if still sliding (`0x800A78B8`), then plays animation 0x16 (crouch)
  with the engine's `0x8007BCBC`; when it ends, the state routine takes the animation's own lift-off speed (× 64)
  and goes airborne with animation 0x19 and the air mover. Legs class 1 (and object +0x46 = 0xC0) skips the
  crouch.
- **Air (0x41-0x4B):** air animations 0x1A, 0x20, 0x21, 0x1B, 0x22, 0x23, 0x1C, 0x1D, 0x1E, 0x1F, 0x18 and the air
  mover, turn = record +0x22. Each tick: the height goal's offset (`0x8007B7B0`) is at or above the AC → speed y
  −= lift (record +0x16), thrust on (flame bits, boost sounds +0x3A / +0x3B: `0x800A220C`, `0x800A22B4`); else (or
  command 0x4B, fall) speed y += 256 up to 9,600 and thrust off (`0x800A228C`). Climb is held to record +0x18.
  Sideways: record +0x1A along the command's offset (table `0x800A0F10`: 0x41 = 0, 0x42 = +0x200, 0x43 = −0x200,
  0x44 = +0x800, 0x45 = +0x600, 0x46 = +0xA00, 0x47 = +0x400, 0x48 = −0x400), held to record +0x1C; no command
  brakes by +0x1A ÷ 4.
- **The height goal** (issuer `0x800A3FD8`): (own floor if object +0x107 = 1 or no target, else the target's
  height) − rand(object +0x104) − 100, fixed when the command is issued. An air command while flying keeps the old
  goal 70 % of the time. A ground command while airborne becomes 0x41 with the goal at +0x7FFF (straight down). An
  air command on the ground is issued as 0x40, and nothing new is taken during the crouch (animation 0x16).
- **Landing = command 0x60 in this routine** (not a stagger, as §5 has it for the biped: `guess` there): from an
  air animation it goes on as the matching ground command (0x1A → 1, 0x20 → 2, 0x21 → 3, 0x1B → 6, 0x22 → 7,
  0x23 → 8, 0x1C → 4, 0x1D → 5, 0x18 / 0x19 → 0) with landing sound 14 (table `0x800A1AD0`).
- **Off a ledge:** more than 50 below the feet with nothing under them (`0x8007AB64`) → command 0x4B, speed (0, 256,
  0); a walking AC instead takes the walk animation's own motion × 128 as its flat speed (not its glide speed:
  `0x80053FEC`, then `<< 7`) and goes on as 0x41 with the matching air animation (`0x800A23F4`).
- 0x61 = animation 0x24 (down) with thrust off; 0x80 / 0x81 = the engine's knock-back (`0x8007D50C`, `0x8007D4BC`
  with the air mover); 0x20 / 0x21 = blade (animations 0x38 / 0x2F, movers `0x800A31E4` / `0x800A33A4`, not read:
  neither mission 11 AC swings).

Mission 11 in numbers: glide 640 a tick up to 3,840 (60 units a tick, top in 6 ticks); air 256 up to 2,048 (32 a
tick: half the glide); lift 64 up to 4,736; turn 512 a tick (a full turn in 8). Neither handler sets +0x104 or
+0x107, so the height goal is 100 above the player's height when the command comes up.

**Goldy's gun:** the player parts with model 40 (C row 0, one shot) are WG-FGI-00, AW-RF105, AW-RF120, WR-S50 and
WR-S100; Goldy's attack 1,530 is AW-RF105's own (§12.4 compared it with AW-RF120's 2,120). So Goldy's arm guns are
most likely AW-RF105's (Armored-CoreR's importer names it so; its #256).

### 12.7 Chat 4l (2026-12-02): the think and the issuer, line by line `code`

Read in module 11 for Armored-CoreR's enemy-AC player (its #257): the think `0x800A4214` (+0x2008), the issuer
`0x800A3FD8` (+0x1DCC) with its helpers `0x800A3ECC` / `0x800A3F28` / `0x800A3F80`, the engine's command setters
`0x8007B598` … `0x8007B6FC` and the goal offset `0x8007B7B0`. Adds to §4, §5 and §12.6:

- **The picker runs for every message**, before the message switch (`0x800A424C`, limit `0x7FFFFFFF`).
- **Mode pick:** each mode's weight counts only if d is under its enter distance (the current mode: its stay
  distance); the clock (+0x4C) restarts on every pick, even of the same mode. All weights 0 → the pick's −1 is
  stored as mode 255 (not guarded on the disc).
- **Near flag** (+0x13E) = d under the current mode's split; 1 takes the table at +0x32, 0 the one at +0x0E.
- **Move set keep time** is read from the table it is in *now* at the slot of the current set, so a set picked from
  the far table is timed by the near table's entry once the AC is near.
- **Set-up:** move set 0 and the clocks = now, then one think: that think keeps move set 0 (no time has passed), so
  every enemy AC starts with its move set 0 for that set's keep time.
- **Message 4 (landed):** clears speed y and +0x46, then picks a new move set from the current table at once (no
  mode or near update), an action, and the weapon check. **Messages 1–3:** target = the argument, then 30 %
  (rand < 9,831) the same re-pick.
- **Weapon pick:** when the time since +0x134 is above the held weapon's keep seconds × 60; weights at weapon +0x0D
  (stride 40) → +0x13A.
- **Command setters:** `0x8007B598`, `0x8007B5D0`, `0x8007B60C`, `0x8007B648`, `0x8007B684`, `0x8007B6C0` (goal
  kinds 0 – 5) store the command (+0x4A), the goal kind (+0xF4), the goal object = the current target (+0xF8) and
  an offset point (+0xFC); `0x8007B6FC` is kind 6 (a point, no object; waypoints). `0x8007B7B0` reads the same
  fields 0x10 lower (+0xE4 kind, +0xE8 object, +0xEC point; who copies them there: `guess`, the state routine) and
  turns them into an offset from the AC: kind 0 = object + point − AC on all three
  axes; kind 4 = object + point − AC on x / z, but **y = the point's y − AC's y** (an absolute height, clamped to 16
  bits). The movers turn toward this offset (`0x8007BBAC`).
- **Issuer:** a walk (0x01 – 0x08) on the ground is kind 0 with the point (rand(500) − 250, 0, rand(500) − 250);
  a boost on the ground is kind 0 with the zero point (`0x8003EA48`); a walk or boost while airborne is 0x41,
  kind 4, y = 0x7FFF. An air command (0x40 and up) is kind 4 with y = the height goal; while airborne it keeps the
  old goal (just stores the command) only when rand ≥ 9,831 **and** the goal kind is already 4. Object +0x46 = 0xB0
  (boosting) turns a walk into 0x38 (boost brake; bipeds only).
- **Air mover** (`0x800A2914`), signs: climb while the goal offset y ≤ 0 (y down: the goal at or above); the climb
  cap (record +0x18) applies after either branch; the fall cap 9,600 only while falling. No command 0x41 – 0x48:
  brake by record +0x1A ÷ 4 with the cap at +0x1C (`0x80014790`: cap the length, then take the step off).

### 12.8 Chat 4m (2026-12-03): the weapons, line by line `code` + `data`

Read in module 11 for Armored-CoreR's enemy-AC player (its #258): the per tick `0x800A5A70` (+0x3864), the aim
`0x800A4770` (+0x2564), the gun `0x800A51D4` (+0x2FC8), the launcher `0x800A5578` (+0x336C) and the cannon
`0x800A49F8` (+0x27EC). Object fields: +0x47 shots left in the burst / missiles left in the salvo, +0x48 the wait,
+0x6D the fire animation (0xFF none), +0x139 the weapon held, +0x13A the one the think wants. Adds to §4 and §12.2:

- **Swap** (`0x800A5C1C`): only with the wait (+0x48) at 0 and held ≠ wanted: held = wanted; a biped kneeling
  (command 0x22, legs class 0) is sent 0x23 (stand); the lock counter, locks and +0x47 are cleared. Then +0x84 =
  −1, nothing more while swinging (0x20 / 0x21), the blade's wait, and the held weapon by its kind (0 / 0x80 gun,
  1 launcher, 2 cannon; none with record +0x4C = 0).
- **Aim:** the lock counter (+0x13B) counts while on aim up to the weapon's ticks per lock (+0x1E); there, **only
  a launcher** gains a lock (up to +0x1C) and the counter restarts; other kinds leave it at the top. Off aim (not
  seen, or outside the box) both are cleared; a missing muzzle joint returns 0 without clearing them. The
  target's movement for the lead is its position now less the one stored at +0x114 on the last on-aim call with a
  lead (stored then). Arm angles are cleared off aim.
- **Gun:** lead speed = the row's (A +8; B / C / D +0; 600 for 0x7…). The fire animation running → nothing (the
  wait does not count down then). A wait → wait − 1, nothing more. No burst: needs on aim, then
  (BIOS rand() & 0xFF) ≤ the fire byte (+0x0F), burst = +0x10. Then one shot (bit 0x10: all left), each: +0x47 − 1,
  and with bit 0x40 the first pair when what is left is odd, else the second; without 0x40 always the first.
  **A running burst does not check the aim again.** After the last: +0x6D = the fire animation (+0x0C), wait =
  +0x20. Every shot also lights the muzzle flash (+0x150 |= 0xF0, colour bytes +0x156..+0x158 = 180 / 160 / 140).
- **Launcher:** arm angles cleared, +0x84 = the pose. A wait → wait − 1. No salvo: aim (speed 0); needs locks,
  the dice, and with bit 0x20 all of them; salvo (+0x47) = the locks, then locks and counter = 0. **The aim is not
  called while a salvo runs.** A target with bit 8 in its +0x38 makes each launch tick fail on rand < 0x4000. Each
  missile: +0x47 − 1, the pair as the gun's, fan index (bit 0x80) = what is left × 2 (with 0x40: & ~1), random
  start turn rand(table +4) − half and rand(table +6) − half, target = +0x50. After the last: wait = +0x20.
- **Cannon:** aim with the cannon table's +0 as the speed. A biped (legs class 0) fires only kneeling (0x22) with
  the kneel animation's last frame shown (`0x800A4A70`-`0x800A4A8C`); otherwise, on aim, not airborne and not
  already kneeling, it is sent 0x22 (`0x800A514C`). An arm-pose animation still moving (the pose's frame flag bit
  4, `0x800A4AA4`-`0x800A4B34`) holds the shot. A wait → wait − 1. No burst: on aim and the dice, +0x47 = +0x10. The
  pair by the parity of +0x47 **before** it is lowered. Push back: record +0x24 × table +2 >> 8 along the unit
  muzzle vector, >> 6, off the speed (+0xD4..); on the ground states 2 / 3 it restarts the walk with the ground
  mover. Then the shot, +0x47 − 1, +0x6D = the fire animation, **wait = the cannon table's +5**, and the wait is
  lowered once more on the same tick (`0x800A5194`).
- **Cannon table `0x800968B8`** (data): +0 speed, +2 kick, +5 the enemy cannon's wait. Rows 0, 1, 2, 4, 5, 6: 500
  / 32 (6: 256) / 2; row 3 (the timed shell): 600 / 256 / 36; row 7: 800 / 256 / 2. So every enemy cannon but the
  grenade type may fire again 2 ticks after a shot (mission 11's Super Bow: chance 121/256 a tick).
- **Gun shot direction:** the spawner `0x8007D774` takes the shot's way from the muzzle pair (toward − from),
  i.e. along the arm the aim has bent; with record bit 15 (code bit 0x20) another branch (not followed).


### 12.9 Chat 4n (2026-12-03): being hit, and being shot at `code` + `data`

Read in module 11 for Armored-CoreR's enemy-AC player (its piece 4): the hit routine `0x800A5ECC` (+0x3CC0) line by
line, with the engine's `0x8007B38C` (push), `0x8007B354` (level), `0x8007D50C` (ground knock), `0x8007D4BC` (air
knock), `0x8007C088` (the ground knock's per tick) and the air mover's hit part `0x800A2940`-`0x800A2974`.
Corrects and adds to §5 and §7:

- **Order:** the damage routine `0x8007AF00` takes the AP, then calls the object's hit routine (+0x64,
  `0x8007B000`). In the hit routine: AP 0 → start dying (`0x8007B024`, with a byte from {0x3C, 0x78} by record
  +0x4B); then, **dead or not**, a hit whose impact (hit record +4) is 0 ends here.
- **The push** (`0x8007B38C`, called with 0xCCC): k = impact × 0xCCC × 8 >> 12 (6.4 a point). The direction is the
  shot's (made 4,096 long) plus a sixteenth of the flat line from the hit point to the AC. Flat parts × k >> 13
  (3.2 world units a tick per point of impact), up / down × k >> 12. Each part is then held to the object's size:
  ±+0x28 on x and z, ±(+0x2A ÷ 2) on y, measured from +0x20 … +0x24 (`guess`: its position, so the push is at most
  the body's size). The caller multiplies by 64 (speed units). The routine also returns the push's angle against
  the facing.
- **Quarter:** ((that angle − 0x200) & 0xFFF) >> 10 picks the hit animation: ground 0x25 / 0x27 / 0x26 / 0x28, air
  0x29 / 0x2B / 0x2A / 0x2C (quarters 0-3; quarter 3 is the front by Armored-CoreR's angle convention, the two side
  ones' left / right is `guess`).
- **Level** `0x8007B354`: impact × 256 ÷ object +0x16C, held to 0-5. +0x16C is the placement's AP (+0x1A, copied by
  the spawn `0x8007EB64`) × 4, stored in 16 bits by the set-up (`0x800A6228`-`0x800A6230`): 13,000 → 52,000;
  19,000 → 76,000 → 10,464. So an enemy AC's level is 0 for any ordinary impact. (Settles the `guess` in §12.3.)
- **Kneeling** (running command +0x45 = 0x22, bipeds): the push becomes its speed and the engine's stepper c
  (`0x8007CD04`) runs the library's `0x800A3684` (not read); nothing else.
- **Air (state 0x81)** when the AC is airborne (+0x46 = 0xC0) or the push points up at all ((push y × 64) as 16 bits
  < −0x1D), **and** record lift (+0x16) is not 0. +0x164 and +0x150 cleared (flame, sound); +0x36 bit 0x10 set;
  speed += push (y halved); the air knock `0x8007D4BC` → stepper a (`0x8007D160`: +0x46 = 0xC0) with the hit
  animation, the air mover `0x800A2914`, and +0xDA = level. In the air mover, while +0x45 = 0x81: with +0xDA above 0
  it counts down and skips the turn and the climb test (straight to the fall branch, gravity); at 0 it clears +0x36
  bit 0x10 and flies as usual, except that sideways it only brakes (0x81 is not an air command). When the animation
  ends (`0x80055190` returns 0) the state routine runs with the waiting command +0x4A. Landing is the usual
  landing (§12.6: an animation not in the air table goes on as command 0).
- **Ground (state 0x80)** otherwise: +0x6C = 0xFF, +0x36 bit 0x10; the ground knock `0x8007D50C` with speed + push:
  speed = that, y = 0, flat speed − 128 once (0 under 128); the hit animation; +0xDA = the smaller of level and the
  animation's frames; then it works out the whole slide (speed × frames) and shortens the speed if a wall is in the
  way (`0x800541C0`, `0x8007A580`). Each tick (`0x8007C088`): turn toward the goal, count +0xDA down (at 0 clear bit
  0x10), step the animation; at its end the state routine runs with +0x4A. No floor or ledge check meanwhile.
- **Commands meanwhile:** the command setters (`0x8007B598` …) only store +0x4A and the goal; nothing starts it
  until the hit animation ends. Every hit with impact starts the hit state again.
- **Map 11's hit animations** (the import's motion set for both handlers): 0x25-0x28 are 16 frames each; 0x29-0x2C
  have length 0 (an air hit is over at once: only the push stays).

**Messages 1-3 = "you are being shot at"** (§2 had "senders not traced"). The missions engine's generic sender
`0x80090808` (a0 = object, a1 = message, a2 = argument; it checks the object lies in the object array) is called
with the object in the player's first lock entry (`0x80045214`, 8 entries of 0x30 bytes, cleared at `0x800819D8`)
and the player object as the argument: message **1** after a gun trigger's shots (`0x80082D54`), **2** after a
missile launch (`0x80083338`), **3** after a model shot (shot C, `0x80083AB4`). A seeking missile also sends message
1 to its own target every 8 refreshes, with its position | 0x80000000 as the argument (`0x8008AC14`). No other
code (engine, FDAT 207, any of the 20 modules) sends 1-3. The think stores the argument as its target (+0x50, the
field the command setters copy to the goal object, `0x8007B598`) and with rand() < 0x2667 (30 %) takes the landing
path: a new move set at once, an action, the weapon check (`0x800A42E4`-`0x800A42F4`). Mission 12's MT (RUNNER a7,
`0x800A237C`) is told by the same calls.

**Blades on the disc's enemy ACs** (dump tool, every record): neither of mission 11's swings (Goldy has no blade
attack; Super Bow's reach is 0). Swinging ACs: m4, m6 (Barrel, the only four-legged one), m8 (both types; type 1
an "area" blade), m14, m16 (both), m17 type 2, m18, m19 (area). The blade movers `0x800A31E4` / `0x800A33A4` are
still unread.

### 12.10 Chat 4o (2026-12-03): the biped, and waypoints `code` + `data`

Read line by line in module 11 for Armored-CoreR's piece 5: the biped state routine `0x800A6508` (+0x42FC, jump
table `0x800A10B0` on the command, one table per walk on the current animation), the walk mover `0x800A62A8`, the
"stop the walk" helper `0x800A63E0`, the boost mover `0x800A2BFC` (+0x09F0), the walk → air helper `0x800A23F4`,
the waypoint routines (`0x800A3788`, `0x800A3858`, `0x800A3964`, `0x800A3B2C`), the think's message 9
(`0x800A43F0`-`0x800A4520`), the per tick's box test (`0x800A5B20`-`0x800A5C18`), and in the engine `0x8007C104`,
`0x8007C134`, `0x8007C290`, `0x8007BCBC`, `0x8007BBFC`, `0x80054AC8`, `0x80054BCC`, `0x80054C04`, `0x80054D24` and
the landing `0x8007D2A0`-`0x8007D3A8`.

**Animations (engine).** `0x80054AC8` (set) does nothing when that animation already plays in that direction;
`0x80054BCC` changes the animation keeping the frame (+0x76); animations loop by themselves, and "ended"
(`0x80054C04`: frame +0x76 = 0; `0x80054D24` the same for a forward one) is the frame back at 0. `0x8007C290` (a
walk): +0x46 = 0x10, the animation (fresh, or keeping the frame with a3 = 1), the mover, one first step.
`0x8007BCBC` (the default walk mover): turn toward the goal (`0x8007BBAC`), the root motion (`0x80055138`), at the
end the state routine with +0x4A. **`0x8007C104`** (every mover install): +0x46 = the state, +0x54 = the mover, and
**copies the goal +0xF4 … +0x100 to +0xE4 … +0xF0** (the "who copies" of §12.7). `0x8007C134` (stand): +0x46 = 0,
the animation with the callback `0x8007BBFC`, +0x6E = 2: the callback plays it and runs the state routine with +0x4A
after two plays. It does not turn.

**Walks 1-8 move by the animation, not by speed.** Start S and loop W per command 1-8: S 1, 3, 5, 8, 0xB, 0xE, 0x10,
0x12; W = S + 1 (§5's "1 / 3 / 5 / 8 / 11 / 14 / 16 / 18" confirmed). Per walk, on the current animation: any loop
(2, 4, 6, 9, 0xC, 0xF, 0x11, 0x13) → W keeping the frame (turn = record +0x22); its own start ended → W fresh with
`0x800A62A8` (dust on frames 5 / 0xC from the record's foot joints, landing dust on the crouch's frame 6); its own
start not ended → set again (no change); one of the two other starts of its group (forward 1 / 3 / 5; back 0xE /
0x10 / 0x12; the side walks 4 / 5 have none) → S keeping the frame; else `0x800A63E0`, then S fresh. `0x800A63E0`
plays the stop of the walk it is in (loops 2 / 4 / 6 → 7, 9 → 0xA, 0xC → 0xD, 0xF / 0x11 / 0x13 → 0x14, table
`0x800A0F80`) and **returns 1 on every path**, so the caller's animation replaces the stop at once.
- **Stand 0x00:** `0x800A63E0`, then animation 0 through `0x8007C134`.
- **Boosts 0x30-0x37:** animations 0x30, 0x34, 0x35, 0x32, 0x33, 0x31, 0x36, 0x37, the boost mover through
  `0x8007CEBC` (turn = record +0x22). The mover (`0x800A2BFC`): clears +0x36 bit 0x10 unless swinging, turns toward
  the goal, thrust on (sounds +0x3A / +0x3B, flame bits), dust on the floor, then by +0x45: 0x30 … 0x37 push record
  +0x1E along facing + the offset of table `0x800A0F30` (0, +0x200, −0x200, +0x400, −0x400, +0x800, +0x600, +0xA00:
  the walks' order), the flat speed held to +0x20; 0x38 brakes by +0x1E (`0x80014790`). The animation only plays
  (`0x80055190`); at its end the state routine.
- **Boost brake 0x38** (the issuer's walk while +0x46 = 0xB0, `0x800A3FF8`; it goes through `0x800A3ECC`: the zero
  point, or the waypoint): |speed x| and |speed z| both under 21 → stand (thrust off); else the drift's angle
  (`0x8002A4B4` on speed x / z) against the facing, (−angle − facing + 0x100) >> 9 & 7, picks the boost animation
  (table `0x800A1530`: 0x31, 0x37, 0x33, 0x35, 0x30, 0x34, 0x32, 0x36) and the boost mover brakes.
- **Jump 0x40:** airborne (0xC0) → animation 0x19 and the air mover. Boosting (+0x4A = 0x40 with +0x46 = 0xB0,
  `0x800A65C4`) → no crouch: table `0x800A0FD0` turns its animation into an air one and `0x800A23F4` goes on as
  0x41 **keeping the boost speed** (a walking AC instead gets the animation's motion × 128, `0x80053FEC` then
  `<< 7`). Else `0x800A63E0`, then the crouch 0x16 through `0x8007C62C` (record +0x0D: the jump sound cue); after a
  blade swing (0x38) the turn is 0x400. At the crouch's end the lift-off as the four legs (§12.6).
- **Off a ledge** (each call of the state routine, only when record lift ≠ 0, not airborne, not 0x60 / 0x61): the
  floor (+0x2C) more than 50 below and nothing within 50 under the feet (`0x8007AB64`) → 0x4B, speed (0, 256, 0),
  and table `0x800A0FD0` on the animation: 1, 2, 0x30 → 0x1A; 3, 4, 0x34 → 0x20; 5, 6, 0x35 → 0x21; 0xE, 0xF, 0x31 →
  0x1B; 0x10, 0x11, 0x36 → 0x22; 0x12, 0x13, 0x37 → 0x23; 8, 9, 0x32 → 0x1C; 0xB, 0xC, 0x33 → 0x1D; 0x2D, 0x2E → 0x18
  (these go on as 0x41 through `0x800A23F4`, which leaves the goal as it was); anything else falls as 0x4B
  (animation 0x18).
- **Air 0x41-0x48, 0x4B:** animations 0x1A, 0x20, 0x21, 0x1B, 0x22, 0x23, 0x1C, 0x1D, 0x18 with the air mover
  `0x800A2914`, as the four legs.
- **Landing** (engine `0x8007D310`): falling at speed y ≥ 0x1181 → **+0x45 = 0x61** (hard; a pad rumble 8 for the
  player), else **0x60**; +0x36 |= 0x10 (busy); message 4 to the think. **Busy, the state routine takes +0x45 as
  the state and its argument as the command** (`0x800A652C`-`0x800A6540`) and stores +0x45 only when not busy
  (`0x800A7834`). 0x60 with a walk 1-8 → that walk's loop at once (table `0x800A1510`, mover `0x800A62A8`), not
  busy; 0x60 otherwise → animation 0x17 (landing sound 0xE unless it already plays), speed 0; when it ends, stand
  (not busy). 0x61 → animation 0x24 (sound cue record +0x09), speed 0, landing dust; when it ends, stand. So §5's
  "0x60 / 0x61 stagger / knock-down from hits" is wrong for the biped too: they are the two landings (§12.6 found
  the same for the four legs).
- **Kneel 0x22 / 0x23** (not played in Armored-CoreR): `0x8007CD04` with animation +0x13D, mover `0x800A3684`,
  forward (0x22, speed 0 unless the animation is 0x2D / 0x2E) or backward (0x23); standing up puts the box (+0x72 /
  +0x74) back from +0x28 / +0x2A and +0x78 = −1.
- **Blade 0x20 / 0x21:** animations 0x38 (ground, mover `0x800A31E4`, turn 0x400) and 0x2F (air, `0x800A33A4`
  through `0x8007D160`), as the four legs. Still unread.
- **Hits 0x80 / 0x81:** `0x8007D50C` with `0x8007C088`, `0x8007D4BC` with the air mover, as §12.9.

**Waypoints (§6, line by line).** Points: 128 entries of 52 bytes at `0x801E49D8` (+0 x / y / z, +6 the type (−1
unused; its class in the 24-byte table at `0x801E46D8`, +6), **+0x0E the point's map section**, +0x22 … +0x2F as
§6). Object +0x12C = the goal point, +0x12E = the waypoint (−1 none).
- **Goal pick** `0x800A3B2C` (each think with +0x106 ≠ 0, messages 0 and 9): if a goal and a waypoint are set and
  the goal's **+0x2D = 1**, keep the goal. Else, over the 128 points of class 0xF8 with +0x2A = the group and goal
  kind +0x2C ≠ 0: kind 1 score = 256 − |AP (+0x168) × 256 ÷ full AP (+0x16A) − +0x2E|; kind 3 score = rand(+0x2E,
  plus +0x2F if the point is the goal already); other kinds are scored with a register left over from before (not a
  value). The highest wins (the first on a tie, starting from −1). None: goal −1, return 0 (normal mode rules).
- **Inside the goal's box** (pos + signed byte × 256 from +0x22 … +0x27, y from 8 lower, 32-bit, inclusive):
  waypoint −1, return 0.
- Else the active sections from the AC's own section (+0x16, `0x80074454`). If the goal changed or there is no
  waypoint, or the waypoint's section (point +0x0E) is not active: the next waypoint `0x800A3964`, the mode = that
  point's +0x2B and the mode clock now. Return 1 (also when no waypoint was found). The think then skips the mode
  pick (`0x800A4544`) and takes near / far, move set and action as usual.
- **Next waypoint** `0x800A3964`: among the group's class-0xF8 points that are the goal or **lead to it**
  (`0x800A3788`: a link at +0x28 / +0x29 is the goal, or a linked point leads to it, depth first; link 0 = none),
  the lowest sum of the squares of (point − AC) >> 2 on all three axes, plus 0x40000000 when the point's section is
  not active.
- **Every command heads for the waypoint** while there is one: the issuer's three helpers `0x800A3ECC` /
  `0x800A3F28` / `0x800A3F80` use the point setter `0x8007B6FC` (goal kind 6, the point's x / y / z) instead of
  their own (the zero point, the absolute height, the ±250 beside the target). So an air move flies to the
  waypoint's height, and a walk or boost in the air goes to the waypoint rather than down.
- **Arriving:** the per tick (`0x800A5B20`) sends message 9 while the AC is inside its waypoint's box (the same box
  test). Message 9: the waypoint's only link; or with two, the one that is the goal, else the one fewer hops from
  it (`0x800A3858`: 9,999 for none; link 1 on a tie); no link → −1 (no mode change). With a new waypoint the mode
  and its clock are set from it. Then the think goes on as message 0 (goal pick included).

**Mission 14's handler** (`0x800A1580`, module 14): team word 2, record `0x800A8018`, the biped set-up `0x800A7FCC`
(library +0x5660; the library starts at `0x800A296C` in this module), per tick `0x800A61D0` (+0x3864, the plain one;
written after the set-up), then **+0x104 = 5,000, +0x106 = 1, +0x107 = 1** (also after the set-up, so its first
think runs with no group). `data`: map 14 has one class-0xF8 point (point 3, group 1, goal kind 1 with value 0, no
links, mode 0, a box about 7,400 × 7,400 across round it), so Hercules always has it as its goal and walks back into
that box whenever it leaves.

**Armored-CoreR** (its PR on top of #261) plays all of this but the kneel and the blade. Its `guess`es: a point's
section is the one its position is in (the import doesn't carry +0x0E); the ledge check every tick; a walk off a
ledge takes its root step a tick as its speed; the left / right of the offsets.

## 13. Phantasma check (night run 2026-12-06) `code` + `data`

The library's think, per-tick and biped state routines on PP (missions 3 and 19) have the same instruction shape as
mission 6's here (1.000 alike, numbers and offsets aside); the record pointer is object **+0x108** on PP. The dump
tool decodes a record for every PP enemy-AC type (18, plus second records in PP missions 1, 3, 8, 9, 13), and all of
them are **legs class 0 (bipeds)**. So this doc holds for PP with PP offsets. Details: `../../mapping/stage-enemies.md`
§4c. Not compared: the mission-specific layers (§9), the hit routine (PP's handlers set no +0x5C hit routine for these
types `guess`: the survey lists none).

## How we know

Disassembly of the work packs in the sandbox (capstone), a routine fingerprint over all 20 modules (the library
matches in every one), and the dump tool over every record. No game code or disc bytes in this doc. Chat 4j: the
same, plus table and routine comparisons between FDAT 207 and FDAT 209, and the arena roster and part numbers as
Armored-CoreR's importer writes them from the same disc (in the sandbox only).
