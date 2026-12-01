# Mission enemies on Master of Arena: tick rate, kinds by model, every type, pilot missions in full

MoA missions chat 2, 2026-11-30. Static read of **MoA-US** disc 1 (SLUS-01030): missions engine FDAT 207
(`0x80050DD8`), mission modules FDAT 5n (`0x800A0DD0`), maps FDAT 5n + 4. Nothing was run. Companion to
`../../mapping/stage-enemies.md` (Phantasma base, families A–J), `enemy-ac.md` (enemy ACs) and the kind catalogue
in `mission-spec.md` §4, whose kind names are used below. Tags: `code`, `data`, `guess`. Live tests 82–90 in
`../../mapping/ROUND1.md`. For Armored-CoreR (ACR). Mapping docs named here are in `docs/research/mapping/`.

## 0. Plain summary

- **Tick rate: one game step per picture, at most 22.0 steps a second.** Enemy timers count these steps. `code`
- **An enemy only "thinks" once every 16 steps** (about 0.73 s): the engine hands out one think per step, in turn,
  to the 16 object slots. Aiming, counting down and firing run every step. This is why enemies keep walking the same
  way for a while and why the old note said "a decision on events 0 / 3 / 4". `code`
- **Enemy kinds can be told apart by a model number** in the map's type list: the same number means the same
  machine in every mission (181 = the common MT in four missions, 162 = the small drone in two, 206 = Nine-Ball's AC
  in four). `data`; what each number looks like still has to be seen in a model viewer.
- **Phantasma's families F–I are Phantasma's.** MoA shares only two families with it: the light MT (A, `mt-7000`,
  with MoA's taller aim box) and the turret (B, `turret-b`). MoA has about 20 other enemy code sets of its own.
  This chat re-read **the two pilot missions** as a second opinion on chat 1 (they agree except for distances, see
  the next point) and tabulated the numbers and model of every type; **the unread kinds of the catalogue
  (`walker-2gun`, `turret-10000`, `gun-fixed`, `walker-10000`, `big-mt`, m1 type 3, m7 type 2) are still unread**
  (§6): the enemy-AC brain took the whole chat. `code` / `data`
- **Distances around the target picker are doubled.** The engine routine every enemy uses to find its target
  takes a limit that is twice the real distance and returns twice the real distance. So chat 1's "steps toward the
  player when farther than 4,000" is 2,000, the giant tank's guns wake at 7,500 / 10,000 (not 15,000 / 20,000) and
  its missile pod at 12,500 (not 25,000). `code`
- **Eliminate Fugitive has an unarmed Nine-Ball model** (type 3, placed when you reach the last door, no behaviour
  code) and its "fugitive" is the armoured-car model with 1 AP. `data`

## 1. Tick rate and think cadence (code)

| Fact | Where (MoA-US) |
|---|---|
| Main loop: mission hook, points, objects, effects, then draw; **one logic pass per frame** | `0x800525F4` … `0x800527DC` (FDAT 207 +0x181C) |
| Frame end waits until **715 scanlines** have passed since the frame started → 15,734 ÷ 715 = **22.0 a second** at most; slower when the frame takes longer | `0x8005D2CC` (`renderer.md`), counter `0x80016724` |
| Mission clock: the HUD shows timer × 100 ÷ 22 hundredths, so the game itself treats 22 steps as one second | `0x8005681C` (`missions.md`) |
| Step counter, +1 per pass | `0x801EA9D4`, written at `0x8007F6C8` |
| **Think**: message 0 to the player every step, and to pool slot (counter mod 16) if it exists and is not the player | `0x8007F5D8` / `0x8007F5F0` … `0x8007F654` |
| Per-step update of all 16 slots: movement routine (+0x54), per-tick routine (+0x60), smoke and burn | `0x8007E6A8` from `0x8007F668` |
| Other messages to an object's +0x5C: 4 = landed (`0x8007D3A0`), 5 = an animation / move ended (four sites), 7 = bumped (`0x8007A7FC`, `0x8007AAEC`), 0x8100 = used by the player | engine |

So every countdown in the gun rules ("wait 30 ticks") is in steps of 1/22 s, and a reaction to losing or gaining
sight of the player can take up to 16 steps when it depends on the think. Enemy ACs additionally time their mode
and weapon choices in screen refreshes (60 a second), see `enemy-ac.md` §2.

## 2. What an enemy is made of (code, MoA offsets)

Same scheme as `stage-enemies.md` §1–§3; MoA object fields: +0x36 team, +0x47 burst counter, +0x48 wait, +0x49
alive (255), +0x4A current command, +0x50 target, +0x58 state routine, +0x5C message / think routine, +0x60
per-tick routine, +0x64 hit routine, +0x7E / +0x80 gun pitch / yaw, +0x110 … free for the type (enemy ACs: record
pointer), +0x168 AP. Placement (RAM record = disc + 4): +0x1A AP, +0x1C attack, +0x20 impact, +0x14 bits 8–11
energy class.

- **Sight test `0x80079828`** (checked on MoA): target must be on another team and in an active map section; aim
  point = target position with y − height ÷ 2; |dx|, |dy|, |dz| ≤ range and dx² + dz² ≤ range²; returns the
  **3D** distance and the "inside the angle box" bit. Stealth mask 0 at every call read.
- **Target picker `0x8007931C(object, limit)`**: nearest other-team object with flat distance < limit ÷ 2, shared
  out between team-mates; returns **2 × flat distance** (−1 = none). The limits and compares in type code are in
  those doubled units: "under 4,001" means within 2,000 world units.
- **Damage to enemies** `0x8007AF00`: plain attack, or attack × (8 − energy class) ÷ 8 + 1 for energy hits. Hit
  flag 0x40 starts smoke, 0x80 a burn (damage ÷ 16 a step for 100 steps).

## 3. Kinds by model number (data)

Map file block 11 (object types): per type a 36-byte parameter block whose first two s16 are listed in §5 as
"model number, second value". The first is the same for the same machine everywhere, so it is taken here as the
model's number in a shared list `guess` (which list: not traced; the loader copies it to object +0x72 / +0x28).

| Model | Kind (name is a `guess` from behaviour and briefings) | Mission:type |
|---|---|---|
| 181 | **light MT** (family A) | 6:2, 12:1, 13:3, 16:2 |
| 182 | allied MT (same code as 181, team 4) / a prop in 10:3 | 12:2, 10:3 |
| 173 | **turret** (family B) | 8:2, 10:2 |
| 162 | **small flying drone** (§4a) | 0:2, 9:1 |
| 163 / 176 | drone variants (other think tables) | 2:1 / 5:3 |
| 164 | walker with three shot sites | 3:3, 13:1 |
| 161 / 167 / 7 | walkers with two shot sites | 4:1 / 9:2, 10:1 / 1:1 |
| 177 | big MT (two sights; `stage-enemies.md` §7) | 6:1 |
| 171, 172 / 152, 153 / 169 | fixed guns | 5:1, 5:2 / 1:2, 1:3 / 7:2 |
| 186, 188, 189 | **the giant tank's three guns** (§4b) | 15:1, 15:2, 15:3 |
| 174 | armoured car (route follower in 7; the 1-AP "fugitive" in 0) | 7:3, 0:1 |
| 175 | truck (route follower) | 13:2 |
| 57 / 183 / 192 | big scripted objects (carrier, cannon parts, fly-over) | 3:1, 3:2 / 5:4 / 13:4 |
| 199, 200 / 52 | small targets with status bit 0x10 | 1:4, 1:5 / 7:1 |
| 165 / 166 / 178 | **units that run the enemy-AC brain** (MT bodies) | 7:4 / 8:1, 16:1 / 17:1 |
| 179 | final boss | 19:1 |
| 201–205, 207–212 | named Ravens' ACs, one model each | 4:2, 10:4, 5:5, 6:3, 7:5, 8:3, 9:3, 3:4, 11:1, 11:2, 14:1 |
| 206 | **Nine-Ball's AC**: Nine-Ball, Hustler One, the "???" pair, and the silent one in mission 0 | 16:3, 17:2, 18:1, 0:3 |
| 999 / 0 | no model (markers) | 1:6, 6:4, 17:3 / 8:4, 16:4 |

## 4. The two pilot missions, read in full (code)

### 4a. Eliminate Fugitive (mission 0)

- **Type 2 (`mt-short`, model 162)**, 30 placed (800 AP, attack 200, impact 0). Handler `0x800A1EA8`.
  - *Moves at one fixed speed*: 2,000 in 64ths (31 units a step) in the commanded direction, brakes by 1,000 a
    step with no command, body turns 32 a step, looping sound 137 (`0x800A16E4`). No step animation drives it, so
    it glides or hovers rather than walks `guess` on the look. Commands 1–8 = eight directions, 14 / 15 = turn on
    the spot.
  - *Think* (`0x800A1C34`, every 16 steps): farther than 2,000 from its target → command 1 (close in) toward a
    point within ±2,000 of it. Otherwise a weighted pick that depends on the current command (eight small tables of
    4–6 weights and commands at module `0x800A8798`; from standing: forward 15, the rest 10 each). Messages 1–3:
    a coin flip between command 8 and another command (the other branch was not read).
  - *Gun* (`0x800A18F4` + `0x800A1A94`): sight range **4,000**, pitch −512 … +128, yaw ±2,047 (all round); gun
    turns 32 a step on both axes and is on aim when both are within 32; returns to centre at 32. On aim: **5
    shots, one every 2 steps** (counter 10 → 0, fires on even counts), then waits **11–18 steps** (11 + rand & 7).
    No line-of-sight test, no dice. Shot: solid (flags 0x17), attack and impact from the placement, shot record at
    module `0x800A8778` (speed and range fields 900 and 4,000 `guess` on which is which).
  - Player loss per shot with the default AC (shell factor 27): 200 × 27 >> 6 = 84, × 2 ÷ 3 = 56, half = **28 AP**.
- **Type 1** (1 AP, model 174): hit and per-tick routines only, no gun, no movement. **Type 3** (10,000 AP, model
  206): no code at all; `missions.md` has it spawned by the win sequence.
- Win / lose: `missions.md` ("walk up to the door in section 290").

### 4b. Destroy Giant Tank (mission 15)

All three types are guns that sit on the tank: no movement routine, think = "is a target near enough".
- **Type 1 (`cannon-20000`), main guns** ×4 (6,000 AP, attack **9,830**, impact 64, energy class 3). Awake when a
  target is within **7,500** (picker limit 15,000). Sight range 20,000, pitch ±512, yaw ±1,024; gun turns 32 a step (16 back to centre). On aim: **one
  shot, then 30 steps** (the wait only runs while on aim). The shot is given its target, so it is a guided / seeking
  shot type `guess` (record at module `0x800A820C`, not decoded). No line-of-sight test before firing. `0x800A1814`.
  Default AC: 9,830 × 27 >> 6 = 4,147, × 2 ÷ 3 = 2,764, half = **1,382 AP a hit**.
- **Type 2 (`launcher`), missile pod** ×1 (6,000 AP, attack 1,630, impact 30). Every **200 steps**, if a target is
  within **12,500** (picker limit 25,000): a volley of **4 seeking missiles, 8 steps apart**, from four muzzle
  pairs. First volley 200 steps after it appears. `0x800A1AFC`.
- **Type 3 (`cannon-20000`), heavy cannons** ×2 (10,000 AP, attack 3,520, impact 52). Awake within **10,000**
  (picker limit 20,000). Sight 20,000, pitch
  −512 … +384, yaw ±1,024, same turning. Needs line of sight (tested every 10 steps). **One shot, then 120
  steps**; first shot no sooner than 120 steps after it appears. Shot range forced to 20,000. `0x800A200C`.
- When a type 1 or 3 gun dies it moves a map point (number in object +0x106) onto itself and switches it on (a
  wreck / smoke marker `guess`).
- Win: every placement destroyed (`missions.md`).

## 5. Every MoA mission object type (data + survey numbers)

From `enemy_survey.py --disc ma` plus the map's type and placement blocks. "Sight" = arguments of each sight call
(`?` = computed at run time); "AC brain" = `enemy-ac.md`; "moves" = has a state routine (+0x58).

| Mission | Type | Placed (records) | AP | Attack | Impact | Energy class | Kind | Sight: range, pitch box, yaw box | Turn steps | Line of sight test | Shot sites | Model number, second value | Handler |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 Eliminate Fugitive | 1 | 1: 4 | 1 | 0 | 0 | 0 | fixed | — | — | no | — | 174, 176 | `0x800A1680` |
| 0  | 2 | 30: 6,7,8,9,10,11… | 800 | 200 | 0 | 0 | moves | 4000, -512…128, -2047…2047 | 32 x4 | no | 1 | 162, 3 | `0x800A1EA8` |
| 0  | 3 | 1: 5 | 10000 | 0 | 0 | 0 | no code | — | — | no | — | 206, 208 | `0x800A1F50` |
| 1 Defend Submarine | 1 | 3: 4,5,6 | 1000 | 50 | 0 | 0 | moves | 4000, 128…1024, -768…768;; 10000, ?…320, -512…512 | 32 x4 | no | 2 | 7, 9 | `0x800A2D20` |
| 1  | 2 | 2: 10,11 | 8000 | 400 | 16 | 0 | fixed | 20000, -512…256, -2047…2047 | 16 x4 | yes | 1 | 152, 154 | `0x800A3480` |
| 1  | 3 | 1: 12 | 8000 | 240 | 8 | 0 | fixed | — | — | no | 1 | 153, 155 | `0x800A3988` |
| 1  | 4 | 2: 13,14 | 100 | 0 | 0 | 0 | fixed | — | — | no | — | 199, 0 | `0x800A3B80` |
| 1  | 5 | 1: 15 | 100 | 0 | 0 | 0 | fixed | — | — | no | — | 200, 0 | `0x800A3D18` |
| 1  | 6 | 3: 7,8,9 | 0 | 0 | 0 | 0 | no code | — | — | no | — | 999, 0 | `0x800A3D3C` |
| 2 Destroy Berserk MTs | 1 | 31: 4,5,6,7,8,9… | 800 | 100 | 0 | 0 | moves | 4000, -512…128, -1024…1024 | 32 x4 | no | 1 | 163, 8 | `0x800A1DDC` |
| 3 Destroy Cannon | 1 | 2: 6,7 | 20000 | 0 | 0 | 0 | fixed | — | — | no | — | 57, 59 | `0x800A1BD0` |
| 3  | 2 | 1: 4 | 20000 | 0 | 0 | 0 | fixed | — | — | no | — | 57, 59 | `0x800A22E0` |
| 3  | 3 | 8: 8,9,10,11,12,13… | 1200 | 50 | 0 | 0 | moves | 10000, -128…512, -512…512;; 10000, ?…320, -512…512 | 32 x4 | no | 3 | 164, 5 | `0x800A38BC` |
| 3  | 4 | 1: 5 | 13000 | 10 | 0 | 0 | AC brain | from its weapons | — | yes | 3 | 209, 211 | `0x800A395C` |
| 4 Recover Meteorite | 1 | 5: 5,6,7,8,9 | 1600 | 50 | 0 | 0 | moves | 10000, ?…512, -256…256;; 4000, ?…512, -1024…1024 | 32 x4 | no | 2 | 161, 23 | `0x800A294C` |
| 4  | 2 | 1: 4 | 15000 | 10 | 0 | 1 | AC brain | from its weapons | — | yes | 3 | 201, 203 | `0x800A29EC` |
| 5 Enemy Fortress | 1 | 5: 10,11,12,13,14 | 5000 | 100 | 0 | 0 | fixed | 10000, -768…256, -2047…2047 | 16 x4 | no | 1 | 171, 0 | `0x800A19D4` |
| 5  | 2 | 4: 6,7,8,9 | 3000 | 500 | 4–8 | 0 | fixed | 10000, -512…256, -2047…2047 | 16 x4 | yes | 1 | 172, 174 | `0x800A1E18` |
| 5  | 3 | 8: 15,16,17,18,19,20… | 3000 | 300 | 4 | 0 | moves | 10000, -512…128, -512…512 | — | no | 2 | 176, 8 | `0x800A288C` |
| 5  | 4 | 1: 4 | 20000 | 0 | 0 | 0 | fixed | — | — | no | — | 183, 185 | `0x800A2F08` |
| 5  | 5 | 1: 5 | 15000 | 200 | 0 | 0 | AC brain | from its weapons | — | yes | 3 | 203, 205 | `0x800A3014` |
| 6 Assist Marine Lab | 1 | 1: 6 | 18000 | 400 | 2 | 3 | moves | 10000, -512…512, -512…512;; 7000, -2047…2047, -2047…2047 | 16 x4 | yes | 3 | 177, 13 | `0x800A2F3C` |
| 6  | 2 | 5: 7,8,9,10,11 | 5000 | 200 | 0 | 2 | moves | 7000, -256…256, -1024…1024 | 16 x4 | yes | 1 | 181, 4 | `0x800A3E48` |
| 6  | 3 | 1: 4 | 5000 | 10 | 0 | 0 | AC brain | from its weapons | — | yes | 3 | 204, 206 | `0x800A3F24` |
| 6  | 4 | 1: 5 | 0 | 0 | 0 | 0 | no code | — | — | no | — | 999, 0 | `0x800A3F78` |
| 7 Retrieve Secret Files | 1 | 1: 12 | 3000 | 0 | 0 | 0 | fixed | — | — | no | — | 52, 26 | `0x800A1F40` |
| 7  | 2 | 2: 9,10 | 8000 | 1000 | 4 | 0 | fixed | — | — | yes | — | 169, 27 | `0x800A22C4` |
| 7  | 3 | 1: 5 | 3000 | 0 | 0 | 0 | moves | — | — | no | — | 174, 5 | `0x800A2720` |
| 7  | 4 | 5: 6,7,8,11,13 | 3500–4000 | 0 | 0 | 2 | AC brain | from its weapons | 64 x1 | yes | 3 | 165, 19 | `0x800A31A0` |
| 7  | 5 | 1: 4 | 13000 | 10 | 0 | 0 | AC brain | from its weapons | — | yes | 3 | 205, 207 | `0x800A31FC` |
| 8 Cavern Invasion | 1 | 10: 11,12,13,14,15,16… | 4500 | 300 | 1 | 0 | AC brain | from its weapons | — | yes | 3 | 166, 24 | `0x800A1570` |
| 8  | 2 | 6: 5,6,7,8,9,10 | 5000 | 500 | 4 | 0 | moves | ?, -708…1024, -2048…2048 | 32 x2; 16 x2 | yes | 1 | 173, 175 | `0x800A19F0` |
| 8  | 3 | 1: 4 | 18000 | 10 | 0 | 0 | AC brain | from its weapons | — | yes | 3 | 207, 209 | `0x800A1AA0` |
| 8  | 4 | 1: 21 | 0 | 0 | 0 | 0 | no code | — | — | no | — | 0, 11 | `0x800A1AF8` |
| 9 Enter Abandoned Mine | 1 | 10: 6,12,25,27,28,33… | 1000 | 100 | 0 | 0 | moves | 4000, -512…128, -2047…2047 | 32 x4 | no | 1 | 162, 3 | `0x800A23D4` |
| 9  | 2 | 15: 5,7,8,9,14,15… | 2000 | 150 | 0 | 0 | moves | 10000, -512…512, -512…512;; 10000, -512…512, -512…512 | 32 x8 | no | 2 | 167, 25 | `0x800A3BB8` |
| 9  | 3 | 1: 4 | 18000 | 0 | 0 | 2 | AC brain | from its weapons | — | yes | 3 | 208, 210 | `0x800A3C60` |
| 10 Board Spaceship | 1 | 8: 6,7,8,35,36,37… | 2000 | 150 | 0 | 0 | moves | 10000, -512…512, -512…512;; 10000, -512…512, -512…512 | 32 x8 | no | 2 | 167, 25 | `0x800A2D1C` |
| 10  | 2 | 25: 9,10,11,12,13,14… | 1000 | 100 | 0 | 0 | moves | ?, -708…1024, -2048…2048 | 32 x2; 16 x2 | yes | 1 | 173, 175 | `0x800A3200` |
| 10  | 3 | 1: 4 | 5000 | 10 | 0 | 0 | no code | — | — | no | — | 182, 0 | `0x800A32B0` |
| 10  | 4 | 1: 5 | 10000 | 10 | 0 | 0 | AC brain | from its weapons | — | yes | 3 | 202, 204 | `0x800A32E4` |
| 11 Attack Terrorists | 1 | 1: 4 | 13000 | 10 | 0 | 0 | AC brain | from its weapons | — | yes | 3 | 210, 212 | `0x800A1B00` |
| 11  | 2 | 1: 5 | 13000 | 10 | 0 | 0 | AC brain | from its weapons | — | yes | 3 | 211, 213 | `0x800A1B44` |
| 12 Assist MTs | 1 | 6: 4,5,6,7,8,9 | 5000 | 200 | 0 | 2 | moves | 7000, -256…256, -1024…1024 | 16 x4 | yes | 1 | 181, 4 | `0x800A263C` |
| 12  | 2 | 3: 10,11,12 | 10000–15000 | 50 | 0 | 0 | moves | 7000, -256…256, -1024…1024 | 16 x4 | yes | 1 | 182, 4 | `0x800A3724` |
| 13 Assault Transports | 1 | 4: 11,12,13,14 | 950 | 50 | 0 | 0 | moves | 10000, -128…512, -512…512;; 10000, ?…320, -512…512 | 32 x4 | no | 3 | 164, 5 | `0x800A2C74` |
| 13  | 2 | 3: 4,5,6 | 3000 | 0 | 0 | 0 | moves | — | — | no | — | 175, 5 | `0x800A30EC` |
| 13  | 3 | 4: 7,8,9,10 | 4000 | 200 | 0 | 2 | moves | 7000, -256…256, -1024…1024 | 16 x4 | yes | 1 | 181, 4 | `0x800A3FC0` |
| 13  | 4 | 1: 15 | 20000 | 0 | 0 | 0 | fixed | — | — | no | — | 192, 194 | `0x800A4964` |
| 14 Attack Chrome HQ | 1 | 1: 4 | 19000 | 10 | 0 | 2 | AC brain | from its weapons | — | yes | 3 | 212, 214 | `0x800A1580` |
| 15 Destroy Giant Tank | 1 | 4: 4,8,9,10 | 6000 | 9830 | 64 | 3 | fixed | 20000, -512…512, -1024…1024 | 32 x2; 16 x2 | yes | 1 | 186, 188 | `0x800A1A6C` |
| 15  | 2 | 1: 7 | 6000 | 1630 | 30 | 0 | fixed | — | — | no | 1 | 188, 190 | `0x800A1CBC` |
| 15  | 3 | 2: 5,6 | 10000 | 3520 | 52 | 0–2 | fixed | 20000, -512…384, -1024…1024 | 32 x2; 16 x2 | yes | 1 | 189, 191 | `0x800A22D8` |
| 16 Eliminate Intruders | 1 | 6: 5,8,12,14,15,18 | 5000 | 0 | 0 | 0 | AC brain | from its weapons | — | yes | 3 | 166, 24 | `0x800A1700` |
| 16  | 2 | 10: 4,6,7,9,10,11… | 5000 | 200 | 0 | 2 | moves | 7000, -256…256, -1024…1024 | 16 x4 | yes | 1 | 181, 4 | `0x800A2560` |
| 16  | 3 | 1: 30 | 15000 | 10 | 0 | 2 | AC brain | from its weapons | — | yes | 3 | 206, 208 | `0x800A263C` |
| 16  | 4 | 1: 16 | 0 | 0 | 0 | 0 | no code | — | — | no | — | 0, 11 | `0x800A26F4` |
| 17 Defend Laboratory | 1 | 6: 4,5,6,7,8,9 | 5000 | 0 | 0 | 1 | AC brain | from its weapons | 64 x1 | yes | 3 | 178, 180 | `0x800A1A30` |
| 17  | 2 | 1: 10 | 18000 | 0 | 0 | 2 | AC brain | from its weapons | — | yes | 3 | 206, 208 | `0x800A1CC8` |
| 17  | 3 | 3: 11,12,13 | 0 | 0 | 0 | 0 | no code | — | — | no | — | 999, 0 | `0x800A1D28` |
| 18 Enter Factory | 1 | 3: 4,5,7 | 15000–17000 | 100 | 0 | 2 | AC brain | from its weapons | — | yes | 3 | 206, 208 | `0x800A1578` |
| 19 Final Mission | 1 | 1: 4 | 16800 | 0 | 0 | 3 | AC brain | from its weapons | — | yes | 4 | 179, 181 | `0x800A5CDC` |

Same code in several missions (routine fingerprints): 6:2 = 12:1 = 13:3 = 16:2 (12:2 differs only in its think);
8:2 = 10:2; 0:2 = 9:1; 3:3 = 13:1; 9:2 = 10:1; 7:3 = 13:2; 2:1 and 5:3 share their think routine.

## 6. Families: where MoA stands against `stage-enemies.md`

| Family | On MoA |
|---|---|
| A light MT | **yes**: model 181 (and 182). Range 7,000, pitch ±256 (PP ±128), yaw ±1,024, gun 16 a step, line of sight; dice and burst as on PP (`stage-enemies.md` §7) |
| B turret | **yes**: model 173. Pitch −708 … +1,024, yaw ±2,048, turns 32 / 16; MoA's copy adds a line-of-sight call (PP: none) |
| C, D, E | no MoA type has their numbers |
| F, G, H, I | Phantasma-only groupings; not re-read. Their open questions stay in `stage-enemies.md` §9 |
| J enemy AC | yes, 19 types: `enemy-ac.md` |

**Still to read on MoA** (behaviour; the numbers are in §5): drones 2:1 and 5:3; walkers 3:3 / 13:1, 4:1, 9:2 /
10:1, 1:1; big MT 6:1; fixed guns 1:2, 1:3, 5:1, 5:2, 7:2; route vehicles 7:3 / 13:2 (routes are in `missions.md`);
scripted objects 3:1, 3:2, 5:4, 13:4; targets 0:1, 1:4, 1:5, 7:1; the light MT's and turret's MoA copies line by
line. About 14 code sets, 60–240 instructions per routine.

## 7. Corrections to earlier notes

To chat 1 (`mission-spec.md` §4, fixed there in this branch):
- **Target-picker distances are doubled** (§2): `mt-short` closes in beyond **2,000**, not 4,000; `cannon-20000`
  wakes within **7,500** (15:1) / **10,000** (15:3), not 15,000 / 20,000; `launcher` within **12,500**, not 25,000.
- `mt-short` "walks to random spots": it moves at a fixed 31 units a step with no step animation behind it.
- `enemy-ac`: no bytecode (`enemy-ac.md`); the team word is not always 0x102 (Barrel 0x101 = your side; the
  unit types, Hercules and the final boss 0x2); +0x104 is the fly-height range; "parts / looks" = one model number.
- Mission 7's "one more AC type" (type 4) = five guard units with MT bodies (model 165) that swap between two
  records; mission 8 type 1 and 16 type 1 = units with model 166; mission 17 type 1 = the gate attackers (model 178).
- Agreed on a second read: `mt-short` fire rule, `cannon-20000` and `launcher` timing (4 shots 8 steps apart).

To `stage-enemies.md`:
- §6: the enemy-AC "bytecode, 9999 ends a block" is wrong; see `enemy-ac.md` §0.
- §3 / §0: enemy ACs "add a random spread" → only missiles get a random start direction; bullets go along the
  aimed line, **with lead** when the weapon's lead value is not 0.
- §2: "for ACs the placement attack is probably not the damage" → confirmed: the weapon record's attack is used.
- §3: the sight test's distance output is the 3D distance; only the range test is flat.
- §4 "Movement … a decision on events 0 / 3 / 4": event 0 is the think, once every 16 steps per object.
- §9 "kinds by model would need the type table's model data": the type block carries a model number (§3).

## How we know

Disassembly in the sandbox (capstone), routine fingerprints across the 20 modules, the survey tool, and the map
type / placement blocks. No game code or disc bytes in this doc.
