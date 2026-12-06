# Stage and mission enemies — how they move, aim, fire and hurt (Project Phantasma base)

Lane "stage enemies", one overnight chat, 2026-11-28. Static read only (no running game). Base disc **PP** (Project
Phantasma USA, SLUS-00670); **MoA-US** (SLUS-01030) and **AC1** (SCUS-94182) notes where they were cheap.
Every address carries its disc. Tags: `code` = read from code, `data` = read from disc data, `guess`, `tested` (none
yet: the live checks are tests 38–42 in `ROUND1.md`).

Decisions taken without the owner (unattended run):
- "Stage enemies" = the enemies of the **missions engine** (PP FDAT 202 with a mission module FDAT 5n). Arena / VS
  stages have no enemies other than ACs (the arena AI is `ai.md`). The stage-code files FDAT 100–199 were not read.
- Enemy **kinds** are named here by their code ("families" A–J below), not by model, because each mission carries its
  own copy of the code and nothing in the data says "helicopter". Names like "MT" or "turret" are `guess` from the
  behaviour (moves or not, turns its body or only a gun, range) and from the briefings.
- The survey tool is new and kept in the repo (`tools/mapping/enemies/enemy_survey.py`); it prints addresses and
  numbers only, like the other mapping tools.

## 0. Plain summary (for the owner)

- **Enemy shots hurt the player half as much in missions as the same attack would in VS.** The missions engine works
  out damage with the AC formula (attack × shell or energy factor ÷ 64 × 2 ÷ 3) but takes only **2 quarter-points per
  damage point** off the player's AP, where VS takes 4. AP is kept in quarters, so a hit shows up as **half** the
  VS number. Same on MoA and on AC1. `code` — **This alone makes Armored-CoreR's mission enemies hurt twice as much
  as they should:** it uses the VS rule for them.
- There is **no difficulty setting and no hidden scaling** found: the attack value in the mission map (per placed
  enemy) goes straight into the shot. `code` for the path read; "nothing else" is `guess` (no other reader found).
- Enemies **don't lead their shots** (they aim at where you are, the middle of your body), and most have **no random
  spread** either: they fire along their gun barrel, and the barrel turns toward you at a fixed speed (16 or 32 units
  a tick, where 4,096 is a full turn). So moving sideways fast makes them miss, because the barrel lags. Enemy ACs are
  the exception: their shots get a random spread. `code`
- An enemy only fires when you're inside a **box of angles and a range** set per kind (7,000 to 30,000 units), it
  usually needs a clear **line of sight**, and the light enemies roll dice each tick before a burst (e.g. the common
  MT: 8% a tick, then 3 shots in 6 ticks). Others simply fire every N ticks while aimed. `code`
- Enemies only **exist near you**: an enemy is created when the map area it belongs to becomes active (you are in it
  or next to it), so far-away enemies don't shoot. Stealth parts don't matter: every enemy's sight test ignores the
  stealth flag. `code`
- **Enemy ACs in missions use neither the arena AI nor shared engine code.** Each mission module carries its own
  ~25-routine AC brain driven by a small **script** (bytecode in the module's data), with its own weapon table.
  Same on MoA (e.g. MoA mission 6's "tank AC"). `code`; the script itself is not decoded yet.

## 1. Where things are (code, PP)

Engine = PP **FDAT 202** loaded at `0x800490D0`. Mission module = PP **FDAT 5n** loaded at `0x80097A38` (n = engine
mission number, `scenario.md` §4a; PP FDAT 85 / 90 are empty, so missions 17–18 don't exist). MoA-US twins from
`pp-disc/maps/moa-to-pp-functions.tsv` (all "same shape" or identical unless said).

| What | PP | MoA-US | Notes |
|---|---|---|---|
| Hit routine (any object) | `0x800730A4` | `0x8007AF00` | player object → AC formula, others → unit formula; AP field +0x160 (MoA +0x168) |
| AC damage formula (player hit) | `0x80072FD8` | `0x8007AE34` | = VS `0x800717F4` with the player block 1 factors +0x27A / +0x27B (`0x80042762/3`) |
| Unit damage formula (enemy hit) | `0x80073048` | `0x8007AEA4` | identical |
| Target pick | `0x800714C0` | `0x8007931C` | nearest object of another team, spreads picks (see Armored-CoreR `gen1-stages.md`) |
| **Sight test** | `0x800719CC` | `0x80079828` | range + angle box, see §3 |
| Line of sight | `0x80075F60` | `0x8007DEA4` | |
| Shot spawn | `0x800758A0` | `0x8007D774` (changed, 0.91) | fires from a gun joint along the joint's direction |
| Set state | `0x800736EC` | `0x8007B598` | |
| Explosion / remove | `0x8007321C` / `0x80076B7C` | `0x8007B0D8` / `0x8007EE04` | |
| rand() 0…32,767 | exe `0x8002CC30` (BIOS A0 0x2F) | | rand(n) = rand × n >> 15 at exe `0x80015774` |
| Turn toward (max step) | exe `0x80013D28` | exe `0x800136E0` | angles in 4,096ths of a turn |

Object fields used by the enemy code (PP; MoA is +9 for +0x3A…+0x41 and +8 from +0x50, `missions-import-pp.md` §1b):

| PP field | Meaning | MoA-US |
|---|---|---|
| +0x00 | pointer to its placement record (44 bytes in RAM = 4-byte header + the 40 on disc) | same |
| +0x12 | facing (yaw) | same |
| +0x36 & 7 | team (enemies 2, player 1 `guess`) | same |
| +0x3E | burst counter | +0x47 |
| +0x3F | wait between bursts / shots | +0x48 |
| +0x40 | 255 = alive; anything else = dying | +0x49 |
| +0x48 | current target object | +0x50 |
| +0x4C | movement routine, run every step before +0x58 (engine `0x800766EC`) — night run 2026-12-06 | +0x54 |
| +0x50 | state routine (turns a command into an animation + mover) — night run | +0x58 |
| +0x54 | **message routine**; message 0 = think (§4c) — night run, corrects the old "+0x5C message" | +0x5C |
| +0x58 | per-step routine (guns, death) | +0x60 |
| +0x5C | hit routine | +0x64 |
| +0x76 / +0x78 | gun pitch / yaw (yaw stored negated) | +0x7E / +0x80 |
| +0x108 | muzzle number (flips with ^2) / AC brain data pointer | +0x110 |
| +0x148, +0x14A…+0x14C | muzzle light time 15, colour 180 / 160 / 140 | +0x150 … |
| +0x160 | AP (units: raw points; player: quarters) | +0x168 |

## 2. Enemy records (data)

Placements = map file (FDAT 5n + 4) **block 12**, 40 bytes each on disc, 256 read on PP (`missions-import-pp.md`
§1a). The fields an enemy uses (disc offsets; RAM record = +4):

| Disc offset | Meaning | Read by | Status |
|---|---|---|---|
| +0x06 s16 | object type (1…15 → module handler at module +0x20 + 4 × type) | spawn | code |
| +0x10 u16 bits 8–11 | **energy class n** (signed): energy hits on this enemy do attack × (8 − n) ÷ 8 + 1 | `0x80073048` | code |
| +0x16 u16 | **AP** (raw points, not quarters) | object setup `0x80076880` | code |
| +0x18 u16 | **attack** of its shots (hit record +2) | the gun routines (`lhu 0x1C(record)`) | code |
| +0x1C u8 | **impact** of its shots (hit record +4; staggers the player) | the gun routines | code |

There is no per-enemy defence: enemies take the raw attack from solid hits, and the energy rule above. No speed or
behaviour field was found in the placement; speed, ranges, turn rates and fire rules are **constants in each
mission's code** (§4). Hit flags of enemy shots are 0x17 (solid) for almost every gun; the common MT picks 0x10 or
0x20 (solid / energy) from its object +0xFC == 2 (`code`, `0x80099748`).

Per mission, the placed enemies (PP, `enemy_survey.py --plc`; type → count × AP / attack / impact / n; type 0 and
AP-0 entries left out) `data`:

| # | Mission | Enemies (type ×count AP/attack/impact[/n]) |
|---|---|---|
| 0 | Infiltrate Amber Base | t1 ×2 6000/4000/60; t2 ×10 1500/150/0; t3 ×3 2500/500/3; t4 ×5 1000/100/0 |
| 1 | Search and Destroy | t1 ×1 5000/100/0 (AC); t2 ×3 3000/800–1000/8–16 |
| 2 | Rescue the Allies | t1 ×5 5000/300/5 (AC); t2 ×1 6000/500/8; t3, t4 ×2 each 4500/0 |
| 3 | Raid the Laboratory | t1 ×23 500/100/0; t3 ×1, t4 ×2 10000/500/16; t5 ×1 20000/2000/4 (AC) |
| 4 | Disrupt Shipping Lanes | t1 ×3 5000/300/5 (AC); t2 ×7 3500/0; t3 ×5 4000/1000/8; t4 ×4 1000/100/0 |
| 5 | Capture the VIP | t1 ×3 5000/500/0; t3 ×3 4000/2500/16; t4 ×2 1000/100/0; t7 ×2 10000/500/16 |
| 6 | Protect the VIP | t1 ×4 1000/100/0; t2 ×1 30000/200/10 (AC); t4 15000/500/4 and 5000/200/4 (AC); t5 ×6 3500/200/0 |
| 7 | Destroy Main Facility | t1 ×27 200/100/3; t2 ×51 500/50/0; t3 ×4 5000/650/20 (AC); t5 ×2 2000/1000/8; t6 ×3 30000/200/10 |
| 8 | Confrontation | t1 ×3 3000/100/0 (AC); t2 ×3 20000/100/0/n1; t3 15000/800/0/n5; t5 ×3 2000/1000/16 |
| 9 | Search the Facility | t1 ×2 3500/1000/8; t2 ×6 3000/400/0; t4 23000/3000/4 (AC); t6 ×3 5000/100/0 (AC) |
| 10 | The Final Battle | t1 60000/2000/0/n5; t2 30000/200/10 |
| 11 | The Underground Maze | t1 ×32 500/150/0; t2 ×11 3500/200/0; t3 ×7 1500/150/0 |
| 12 | Disrupt Military Units | t1 ×3 5500/300/5 (AC); t2 ×2 20000/200/0/n1; t3 ×11 1000–1200/100–200; t4 30000/200/10 (AC) |
| 13 | Destroy Receiving Base | t1 ×2 3500/100/0/n2 (AC); t2 ×9 3000/800/3; t4 ×3 1500/100/0 |
| 14 | Destroy the Detachment | t1 ×7 6000–7000/300–800/5 (AC); t2 ×3 4500/500/0/n2; t3 30000/200/10 (AC) |
| 15 | Intercept Enemy Units | t1 ×4 5000/800/5/n2 (AC); t2 ×8 1000/200/0; t3 30000/200/10 (AC); t4 ×4 5000/300/0 |
| 16 | Destroy Secret Base | t1 ×13 300/300/0; t2 ×2 2000/1000/8; t3 ×4 1500/500/0 |
| 19 | (test mode) | t1 ×2 5200/110/0/n2 (AC) |

"(AC)" = the type runs the enemy-AC brain (family J, §4). For those the placement attack is probably **not** the
damage: the AC brain fires from its own weapon table (hit record at weapon +0x22 flags / +0x24 attack / +0x26 impact,
`0x8009B9C8` in PP mission 19) `code`; whether placement +0x18 is read for ACs at all: `guess` (not seen).

## 3. Noticing and aiming (code, PP `0x800719CC`)

Called by every enemy gun as `sight(target, from, base_yaw, base_pitch, stealth_mask, team, range, pitch_min,
pitch_max, yaw_min, yaw_max, out)`. It says "can see" only if all hold:
1. target exists and is on **another team**;
2. the target's map section is in the **active set** (the player's section and its neighbours; so the player always
   passes, but enemies far away never exist in the first place: placements spawn only when their section is active
   or the player walks into their trigger box, `missions.md` "Spawn rule");
3. if the target carries a bit of `stealth_mask` in +0x38: 50% chance to fail each call. **Every enemy passes mask 0**
   (all call sites read), so stealth does nothing against mission enemies;
4. target point = its position with y raised by half its height (+0x6C ÷ 2): the **middle of the body, no lead**;
5. |dx|, |dy|, |dz| ≤ range, then dx² + dz² ≤ range² (flat distance; the vertical only box-checked).

Out: target, distance (sqrt), yaw and pitch to it; flag bit 1 (value 2) set when pitch ∈ [pitch_min, pitch_max]
(absolute) and yaw − base_yaw ∈ [yaw_min, yaw_max]. The guns act only when bit 2 is set.

**Reaction delay:** none as such. Once in the box, the gun turns at its turn step per tick and counts as "on aim" when
the last tick's turn was under the step (i.e. it has caught up). The time to notice = time to swing the barrel round
(e.g. 1,024 units at 16 a tick = 64 ticks) plus the dice (§4). With nothing in sight the gun swings back to centre
at the same speed.

**Fire direction:** the shot leaves gun joint A along the line joint A → joint B of the model (`0x80072360`, shot
table entry +0 / +2), so it goes where the barrel points, not straight at the target. `code`. Enemy ACs add a random
spread: yaw + rand(w) − w/2 and pitch + rand(h) − h/2 from their aim record +4 / +6 (`0x8009B9A4`, PP mission 19)
`code`; the w / h values per AC not tabulated.

## 4. Enemy families (code, PP; from `enemy_survey.py`)

Each family = the same code and numbers found in several modules. Angles in 4,096ths of a turn; ranges in world units
(an AC is about 212 tall); ticks = engine steps.

| Fam. | Guess at kind | Range | Pitch box | Yaw box | Turn / tick | Fire rule | Where (mission:type) |
|---|---|---|---|---|---|---|---|
| A | **light MT** (walks, gun on body; Armored-CoreR's "MT") | 7,000 | ±128 | ±1,024 | gun 16 | on aim, no burst: **2,622 / 32,768 a tick** (8%) start a burst; line of sight needed except 328 / 32,768 of the time; burst counter 6, a shot on ticks 5, 3, 1 = **3 shots**, muzzles alternate. Wait +0x3F = 10 after a burst is never reached (dead code), so the next roll is the tick after the last shot | 0:3, 7:2, 13:2 |
| B | **turret / gun emplacement** that turns its whole body | 10,000 | −708 … +1,024 | ±2,048 | body 32, gun 32 (back to centre 16) | on aim (within 32): **1 shot, then wait 30 ticks**; no dice, no line-of-sight test; the shot leaves with gun pitch forced to 0 (flat) `guess` on why | 0:2, 7:1, 9:2, 11:3, 16:3 |
| C | **fixed gun** (no turning) | 8,000 | ±800 | ±1,100 | — | needs line of sight; **6 shots, one a tick**, then wait **15 + rand(0…15)** ticks | 3:1, 11:1, 16:1 |
| D | **mobile gun** (turns 32) | 12,000 | −128 … +192 | ±1,024 | 32 | 1 shot, then wait **30 + rand(0…7)**; second shot path with wait 40 `?` | 1:2, 4:3, 5:3 |
| E | **long-range cannon** (narrow cone, turns body) | 20,000 | −256 … +576 | ±64 | 16 | needs line of sight; 1 shot then wait **5 ticks** while on aim; a 17 / 32,768 a tick roll elsewhere (movement `?`) | 0:4, 6:1, 12:3, 15:2 |
| F | **gun + missile volley** (wanders to random points; 4 sub-kinds, §4b) | 10,000 (F1, F3, F4) / 20,000 (F2) | gun 0 … +320 (F1/F3), −384 … +576 (F2); volley box −128 … +512 | gun ±512 (F1/F3), ±832 (F2); volley ±512 | gun 32 | gun: **1 shot every 3 ticks** while on aim; volley: after 20 counts, a pause of 100 (F3: 50) ticks, then 2 seeking shots (F3: 8 over 32 ticks). The "17 / 32,768 roll" was `(rand & 15) < 17`: always true, does nothing | F1 4:4, 5:4, 13:4; F2 7:5, 9:1, 16:2; F3 8:3; F4 10:1 |
| G | **three-mode gun platform** (§4b) | box passed per call (the survey's "7,000" was a misread) | −960 … +256 (twin guns) | ±640 | twin guns 64, body 4 | mode 0: 2 shots every 21 ticks; mode 1: 1 energy shot when you're dead ahead (±30) and in sight; mode 2: 5 salvos of 4 energy shots 7 ticks apart, then 80 ticks rest; modes re-rolled every tick | 6:5, 11:2, 14:2 |
| H | **front + rear gun and missile pod** (§4b) | 8,000 | front −300 … +300, rear ±600 | front ±640, rear ±1,200 (rear box faces backwards) | 64 | front: 1 shot then 15–22 ticks; rear: 3 shots of attack 50 over 6 ticks then 8–15; pod: **1,639 / 32,768 a tick (5%)** → 4 seeking shots 8 ticks apart, then 88–187 ticks | 8:2, 12:2 |
| I | **twin energy gun + close attack** (§4b) | gun 7,000; close 1,000 → 2,000 | gun ±1,408; close ±1,024 | ±512 | 32 | gun: **6,554 / 32,768 (20%) a tick** starts a burst of 6 pairs, one pair a tick (needs line of sight except 328 / 32,768); close: **656 / 32,768 (2%) a tick** within 1,000 → stop, 30-tick wind-up, 2 shots if you're still within 2,000 and in sight | 5:1, 15:4 |
| J | **enemy AC** (own brain: `../missions/moa/enemy-ac.md`, confirmed on PP in §4c) | weapon +0x12 | weapon +0x14 / +0x16 | weapon +0x18 / +0x1A | record +0x22 | weighted dice every 16 ticks; message 1–3 re-pick 9,831 / 32,768 (30%); lead per weapon, missiles get a random start direction | 1:1, 2:1, 3:5, 4:1, 6:2, 6:4, 7:3, 8:1, 9:4, 9:6, 12:1, 12:4, 13:1, 14:1, 14:3, 15:1, 15:3, 19:1 |

Read in full: A (`0x80099650` / `0x800994B0`, PP mission 0), B (`0x80098A04` / `0x80098874`), C (`0x80098430`, mission
11), D (`0x80099208`, mission 5), E (`0x8009A914`, mission 0) `code`. F–I: **read in the night run of 2026-12-06** (§4b) `code`; the numbers in the table are from that read, not the survey. Types not listed have no
sight test (doors, generators, trucks, scenery) `code`.

**Movement** (A, from the MoA read in Armored-CoreR `gen1-stages.md`, PP code same shape): a decision on events
0/3/4: farther than 1,250 → step in, nearer than 500 → step back, else a weighted random step; a hit swaps the step
for its opposite. Uses the unit's own walk animations for speed. Other families' movement not read.

**Every-tick muzzle light:** after each shot +0x148 = 15 ticks, colour 180 / 160 / 140 (same in A–E) `code`.

### 4b. Families F–I, read (night run 2026-12-06) `code`

Static read of PP mission modules (FDAT 5n, loaded at `0x80097A38`; file offset = address − `0x80097A38`). Nothing
run. Each family was read once in full and the copies in the other missions compared by instruction shape
(every copy below is 1.000 alike unless a sub-kind is named). "Tick" = one game step (§4c). Distances the target
picker returns are **doubled** (as on MoA, `../missions/moa/enemy-units.md` §2); they are halved below. Machine
names stay `guess`.

**Shared by F–I:** the per-step routine (object +0x58) also starts a looping engine sound on itself every step
(`0x8004B010`, sound 0x83 / 0x9F, falloff 8,000 `guess` on the meaning of the numbers), plays the explosion and
removes the object once +0x40 ≠ 255. Shots use flags 0x17 (solid) unless said; attack / impact = placement +0x18 /
+0x1C ("weapon 1"), or +0x1A / +0x1D ("weapon 2": RAM record +0x1E / +0x21, read only by F3, G, H, I).

**F — gun and missile volley** (think `0x8009BA88` in mission 5; the same think in all eight copies)
- *Think* (message 0, every 16 ticks): target farther than **10,000** → command 2; else a coin flip (`rand & 0x20`)
  does nothing half the time; else farther than **4,000** → command 2, nearer than **1,000** → command 3, else a
  weighted pick of the next command from a per-command table (module data, e.g. mission 5 `0x8009EAE0`…`0x8009EB2C`:
  after command 0/1 → 2, 4, 6, 7, 5 with weights 15, 10, 10, 10, 10). Commands 1–9 = movement animations 0–8 toward
  a **random point** (x and z ±15,000, height up to 2,000 above; ±4,000 when the unit is "armed", below), set by
  `0x8009B614` → engine set-state. So F roams; what each command looks like on screen: not read.
- *Messages 1 and 2* (shot at): `(rand & 15) < 17` → always "do nothing". This is the "17 / 32,768 roll" of the old
  table: dead code, no roll.
- **F1 (missions 4, 5, 13): placements start unarmed.** The handler arms (+0x108 = 1) only the placements in a
  per-mission list (mission 5: placements 19, 21, 22, list at `0x80097D5C`); unarmed units roam with no weapons and a
  plain think (`0x8009B7E8`). When one is shot at (message 1–3) it arms a second list (mission 5: placements 15 and 18,
  `0x8009EA28`) and calls the mission's event hook with 3 (the mission script's alarm `guess`).
- *Gun* (all F): gun joint turns 32 a tick toward you inside its box; on aim (both turns under 32 last tick) → one
  shot, wait 2 → **one shot every 3 ticks** while you stay in the box. F2 also turns its body toward you, 32 a tick.
- *Volley:* a counter (object +0x3E, starts at 20) goes down by one each tick you're inside the volley box (F1),
  inside it on a coin flip (F2), or on a coin flip anywhere (F3). At 0: the unit faces you and waits **100 ticks**
  (F3: 50), then fires **two seeking shots** at once (shot table entry +0x20 / +0x40 later, target passed;
  muzzles 1→… and 2→3), counter back to 20. F3 fires **8** instead: a pair every 8 ticks for 32 ticks, with
  weapon 2's attack. F2 (missions 7, 9, 16) and F3 call the mission event hook with 1 when they die.
- **F4 = the boss of The Final Battle (10:1, AP 60,000):** same think, its own 598-instruction per-step routine.
  Read only in outline: after its counter it picks one of three attacks with `rand & 0x64` split at 35 / 75
  (weights 3 : 3 : 2 of 8), with waits of 20, 30 and 500 ticks; one attack uses a sweep routine `0x80054F8C`
  (a beam `guess`). Left for a later read.

**G — three-mode gun platform** (per step `0x8009A1DC` in mission 11; 6:5 and 14:2 identical)
- Line of sight re-checked every 10 ticks (cached in +0x120). Mode in +0x108, re-rolled **every tick** with
  rand(100): mode 0 → 0–30 mode 3, 31–50 mode 2; mode 3 → 0–40 mode 2; mode 2, only during its rest → 0–30 mode 3,
  31–60 mode 0. Before that, if you're within ±30 of dead ahead (box helper `0x8009A0DC`) it goes to mode 1.
- **Mode 0:** two gun parts turn 64 a tick toward you (pitch kept to −960 … +256); every **21 ticks**, if you're in
  the box (yaw ±640, pitch up to 256) → **2 shots** (weapon 1), muzzles alternate by tick parity.
- **Mode 1:** the body turns toward you at only **4 a tick**; when its wait is over and you're still dead ahead and
  in sight → **1 energy shot (flags 0x21) with weapon 2**; else back to mode 2.
- **Mode 2:** **5 salvos**, 7 ticks apart, each **4 energy shots** (weapon 1) if you're in the box (yaw ±640, pitch
  ±384); then **80 ticks** of rest.
- Mode 3: no firing (moves `guess`; its mover not read).
- Because the dice run every tick, mode 0 rarely lasts more than a few ticks: in practice G mostly fires mode-2
  salvos with rests between (test 343).

**H — front and rear gun and missile pod** (per step `0x80098F4C` in mission 12; 8:2 identical)
- Think (`0x800992D8`): target picked; fixed commands by distance (thresholds 10,000, 2,500 and 1,000; which command goes
  with which band not noted), else a weighted pick; 50% (rand < 16,384) picks command 7 or 8; a line-of-sight test sets
  +0x108 (gun allowed) and +0x109 (pod allowed `guess`); +0x7C = which gun (0 front, 1 rear) from the bearing
  (`0x800152D4`). Movement target = a random point ±50 around it (`0x80099278`).
- **Front gun** (+0x7C = 0; box yaw ±640, pitch −300 … +300): on aim, in sight and wait over → **1 shot** (weapon
  1), then **15–22 ticks** (15 + rand & 7).
- **Rear gun** (+0x7C = 1; box turned half a turn, 2,048: yaw ±1,200, pitch ±600): burst of 6 counts, a shot on
  every other one = **3 shots with a fixed attack of 50, impact 0** (not the placement's), then **8–15 ticks**.
- **Pod:** when its cooldown (+0x10B) is 0 and +0x109 is set, **1,639 / 32,768 (5%) a tick** starts a volley of 32
  ticks: **one seeking shot every 8 ticks = 4** (weapon 2, target passed), then a cooldown of **88–187 ticks**
  (88 + rand(100)). This is the old "1,639 roll" and "burst with wait 6".

**I — twin energy gun and close attack** (per step `0x80098660` in mission 5; 15:4 identical)
- **Gun** (aim helper `0x800984DC`: 7,000, pitch ±1,408, yaw ±512): when its wait is over, **6,554 / 32,768 (20%)
  a tick** → needs line of sight, except **328 / 32,768 (1%)** that skip the test → burst of 6: **a pair of energy
  shots (flags 0x21, weapon 1) every tick for 6 ticks**. The 10-tick wait after a burst is set only when the counter
  wraps below 0, which never happens (as in family A): the next roll is the tick after the last pair.
- **Close attack:** while unarmed (+0x108 = 0) and you're within **1,000** (pitch ±1,024, yaw ±512): **656 / 32,768
  (2%) a tick** → you must also be in the 10,000 box from joint 3→6 and in sight → it stops (stand animation),
  +0x108 = 1, **30-tick wind-up**; then if you're within **2,000** and in sight → **2 shots (flags 0x11, weapon 2)**.
  Either way it goes back to unarmed.
- Think: rolls 16,384 (50%) between two commands; movement not read.

What is still open for F–I: their movers and what each command looks like (needs the model / animation read or a
live look), F4's three attacks in detail, the shot table entries (their first word does not decode with MoA's
class / sub-kind rule, so PP's shot spawner `0x800758A0`, "changed" against MoA, has its own layout: not read).

### 4c. Tick rate and think cadence on PP (night run 2026-12-06) `code`

- **One logic step per frame, at most 22 a second**, in every PP fight engine: the frame end waits 715 scanlines
  (`slti 0x2CB`: missions `0x80055644`, arena `0x800566C4`, VS `0x80054564`; `performance.md`). Re-checked here for
  the missions engine at `0x80055630`…`0x80055648`. Every count in this doc ("ticks") is one such step.
- **Missions engine (FDAT 202), per step** (`0x800772C0`, called with the step counter bump at `0x80077428`):
  message 0 (think) to the player object every step, then to **one other pool slot, slot = step counter mod 16**
  (object size 0x170; counter `0x801E64EC`, +1 a step at `0x80077448`); then the per-step update `0x800766EC`
  for all 16 slots: movement routine (+0x4C), facing clamp, then the per-step routine (+0x58). **Same scheme as
  MoA** (`enemy-units.md` §1): an enemy thinks once every 16 steps (about 0.73 s at full speed), aims and fires
  every step.
- **PP has no smoke / burn upkeep** in that per-step update (MoA's `0x8007E6A8` has it): on PP nothing smokes or
  burns from hit flags 0x40 / 0x80. Fits the owner's plan to bring MoA's smoke and burn over.
- **Arena (FDAT 205) and VS (FDAT 204):** no stage enemies (decision of the stage-enemies lane, above); the only
  opponents are ACs. The arena AI runs every frame and re-scores its behaviours every 8 frames (`ai.md`), so the
  arena's "enemy tick" is the same one step per frame, ≤ 22 a second.
- **Enemy ACs in missions** time their modes, move sets and weapon keeps in 60-a-second refreshes, not steps
  (`enemy-ac.md` §2; PP's "now" / "since" routines `0x800716AC` / `0x800716CC` are identical to MoA's).

**Enemy-AC brain on PP (confirm of `../missions/moa/enemy-ac.md`):** the think, per-step and biped state routines of
PP's copies (missions 3 and 19: think `0x8009D3C8` / `0x8009A424`, per step `0x8009EBDC` / `0x8009BC38`, state
`0x8009F674` / `0x8009C6D0`) have the **same instruction shape as MoA mission 6's** (343, 279 and 1,241
instructions, 1.000 alike; only numbers and field offsets differ: record pointer at object **+0x108**, MoA +0x110).
`tools/mapping/enemies/enemy_ac_dump.py --disc pp` decodes a record for **every** family-J type above (18 types, plus
second records swapped in by the mission code in missions 1, 3, 8, 9 and 13). **All PP enemy ACs are legs class 0
(bipeds)**: PP has no glider ACs. So the MoA write-up applies to PP as it stands, with the PP offsets; the
mission-specific layers (MoA §9) were not compared. `code` (shape) / `data` (records).

## 5. Damage to the player (code, all three discs)

Hit routine PP `0x800730A4` (MoA `0x8007AF00`, AC1 `0x80075350`), when the target is the player object (PP
`0x801E2DE0`, MoA `0x801E7248`, AC1 `0x801A26B8`):
1. damage = `0x80072FD8(hit)`: shell (flags & 0x30 = 0x10) attack × player block +0x27A >> 6, energy (0x20) ×
   +0x27B >> 6, other kinds attack unchanged; then × 2 ÷ 3. **The same formula as VS.**
2. **AP (+0x160, in quarters) −= damage × 2.** VS (`0x800718D0`, PP 204) subtracts damage × **4**. The player's
   mission AP is the build's AP × 4 (player block +0x278 → object +0x160 at `0x8007C7FC`; the HUD shows (AP + 3) ÷ 4,
   `0x8004EC40`). So **a mission hit costs half its VS cost.** Same on MoA (`sll 1` at `0x8007AF40`) and AC1 (`sll 1`
   at `0x80075390`).
3. Then the object's +0x5C (MoA +0x64) hit routine (stagger by impact, as in VS).

Hits on enemies: AP (raw) −= attack for solid, attack × (8 − n) ÷ 8 + 1 for energy (`0x80073048`). Player weapons
are not scaled by the player's factors here.

Example: family A on PP mission 0 (attack 500, impact 3) against the default AC (shell factor 27): 500 × 27 >> 6 =
210, × 2 ÷ 3 = 140, shown AP loss **70 a shot, 210 a burst**. The VS rule would give 140 / 420.

No difficulty or mission-number scaling of enemy attack was found in the engine path (shot spawn passes the
placement's attack straight into the hit record) `code` for the path, `guess` for "nowhere else".

## 6. Mission enemy ACs (code)

> **Superseded:** the "bytecode script" below was a misread; it is a 1,348-byte parameter record. Read
> `../missions/moa/enemy-ac.md` (MoA, in full) and §4c here (same code on PP). Kept for history.

- The type handler (PP mission 19, `0x800981B8`) sets team 2 and **+0x108 = a pointer into the module's own data**
  (`0x80099A80`), then runs the brain's set-up `0x8009DA34`. That data is a **bytecode script** (16-bit words, 9999
  ends a block) read by an interpreter in the module (`0x8009C3D4` and others). `code`; opcodes not decoded.
- The brain is **~25–30 routines inside each mission module** (the survey counts them per type), not the arena AI
  (`ai.md`: none of its routines are in FDAT 202) and not engine code. The same brain shape appears in PP missions 1,
  2, 3, 4, 6, 7, 8, 9, 12, 13, 14, 15, 19 and in MoA mission 6 ("tank AC", MoA type 3 `0x800A3F24`) `code`.
- Its sight test takes range and angle limits from its weapon record (+0x42 & 0xFFF, +0x14 … +0x1A), it fires
  through the engine's shot spawn with its own hit record (+0x22 / +0x24 / +0x26), and adds a random spread. `code`
- Named ACs (Stalker, Nine-Ball…) are MoA missions (`missions.md`); on PP the boss of The Final Battle (#10 t1, AP
  60,000, n 5) uses a different, smaller brain (family F). Which placement is which named Raven on PP: not read.
- So an AC in a mission does **not** use the 60-byte arena AI record. To match the originals Armored-CoreR needs the
  script per mission (open item).

## 7. MoA and AC1 differences (cheap checks)

- MoA's mission 6 MT (the one Armored-CoreR ported) has pitch box **±256**; PP's family A uses **±128**. Range 7,000,
  yaw ±1,024, turn 16 and the 2,622 / 328 dice are the same. MoA's shot table entry (module `0x800AD13C`) has speed
  700, range 7,000. `code`
- Damage ×2 in missions: same on all three discs (§5). `code`
- MoA mission 6 type 1 (big MT) is close to family A with two sights (10,000 ±512 and 7,000 ±2,047) `code`.

## 8. For Armored-CoreR

| Value | Use | Source |
|---|---|---|
| Player AP loss from any mission hit | **(attack × factor >> 6) × 2 ÷ 3, then ÷ 2** (half the VS loss) | §5 `code` |
| Enemy AP loss | solid: attack; energy: attack × (8 − n) ÷ 8 + 1 | §5 `code` (already right) |
| Attack / impact / AP / n | per placement (map block 12 +0x18 / +0x1C / +0x16 / +0x10 bits 8–11) | §2 `data` |
| Aim point | target centre (y − height ÷ 2), no lead | §3 `code` |
| Shot direction | along the gun barrel (no spread) for non-AC enemies; random spread for ACs | §3 `code` |
| Light MT (A) | range 7,000; pitch ±128 (PP) / ±256 (MoA); yaw ±1,024; gun 16 a tick; 8% a tick on aim; 3 shots in 6 ticks; LOS 99% | §4 `code` |
| Turret (B) | 10,000; −708 … +1,024; ±2,048; body and gun 32 a tick; 1 shot / 31 ticks on aim; no LOS | §4 `code` |
| Fixed gun (C) | 8,000; ±800; ±1,100; 6 shots one a tick, then 15–30 ticks; LOS | §4 `code` |
| Mobile gun (D) | 12,000; −128 … +192; ±1,024; 32 a tick; 1 shot / 31–38 ticks | §4 `code` |
| Cannon (E) | 20,000; −256 … +576; ±64; 16 a tick; 1 shot / 6 ticks; LOS | §4 `code` |
| Stealth | ignored by every enemy | §3 `code` |
| Who is active | only enemies whose map section is active (player's section + linked) or whose trigger box the player entered | §3, `missions.md` |

What in Armored-CoreR today makes stage enemies hurt more (from its `src/gen1/acr_gen1_battle.c` and
`docs/research/gen1-stages.md`): (1) `damage_by` applies the VS loss to the AC, 2× the missions rule; (2) every unit
of the map joins the fight at once (the game spawns them by section as you approach); (3) without a stage the
line-of-sight test is skipped, so units fire through walls. The MT numbers it uses (MoA mission 6) are otherwise right.

## 9. Open

- ~~Families F–I: movement and the meaning of their rolls~~ **fire rules and rolls read (§4b, night run
  2026-12-06)**; still open: their movers / what each command looks like, F4 (final boss) in detail, family E's
  "17 / 32,768" roll (probably the same dead `(rand & 15) < 17` as F: not checked).
- ~~The enemy-AC script~~ **no script: a parameter record, `../missions/moa/enemy-ac.md`; same code on PP (§4c)**.
  Still open: which PP placement is which named Raven.
- The player's +0x5C hit routine in missions (stagger, like VS?) not re-read.
- ~~The missions engine's tick rate~~ **§4c**.
- PP's shot spawner `0x800758A0` record layout (MoA's class / sub-kind rule does not fit PP's shot table words).
- Kinds by model (helicopter, tank, drone): would need the type table's model / animation data (map block 11).

## How we know

Disassembly of the work packs in the sandbox (capstone), the survey tool over all 18 PP mission modules and MoA
mission 6, and `moa-to-pp-functions.tsv` / `xdisc/ac1-pp/functions.tsv` for the pairs. No game code in this doc.

## Handed over (to this lane)

—
