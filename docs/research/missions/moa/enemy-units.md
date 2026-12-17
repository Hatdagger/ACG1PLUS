# Mission enemies on Master of Arena: tick rate, kinds by model, every type, pilot missions in full

MoA missions chats 2 and 2b, 2026-11-30. Static read of **MoA-US** disc 1 (SLUS-01030): missions engine FDAT 207
(`0x80050DD8`), mission modules FDAT 5n (`0x800A0DD0`), maps FDAT 5n + 4. Nothing was run. Companion to
`../../mapping/stage-enemies.md` (Phantasma base, families A–J), `enemy-ac.md` (enemy ACs) and the kind catalogue
in `mission-spec.md` §4, whose kind names are used below. Tags: `code`, `data`, `guess`. Live tests 86–94 in
`../../mapping/ROUND1.md` (chat 2b: 95–104). For Armored-CoreR (ACR). Mapping docs named here are in `docs/research/mapping/`.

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
  Chat 2 re-read **the two pilot missions** (§4) and tabulated every type (§5); **chat 2b read the other unit kinds
  in full (§8)**: the four "walker" types are **flying machines**, `gun-fixed` is a missile drone, mission 7's
  type 2 fires on a clock without aiming, and the fixed guns each have their own rhythm. `code` / `data`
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
| Other messages to an object's +0x5C: 4 = landed (`0x8007D3A0`), **5 = a move was blocked** (the walk routines when the step came up short: `0x8007ACC4` → `0x8007AE10`, `0x8007C384` → `0x8007C5FC`, `0x8007C62C`; the drones' mover `0x8007CEBC` → `0x8007D128` on a wall; chat 4b), 7 = bumped (`0x8007A7FC`, `0x8007AAEC`), 0x8100 = used by the player (`0x80090ED8`) | engine |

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
  those doubled units: "under 4,001" means within 2,000 world units. **Sharing** (read in full, chat 4c): n = live
  objects of the caller's team (the caller included); when n ≥ 2 a candidate's distance is scaled by
  (1 + team-mates whose target +0x50 is already that candidate) ÷ n before the nearest is chosen
  (`0x80079424` … `0x80079498`). So six enemy MTs spread over the player and the allies: a machine already picked
  by k others counts (1 + k) ÷ 6 as near.
- **Shots have no sides** (chat 4c): every shot's step calls the sweep `0x800730A4` → `0x8007A310`, which tests all
  16 objects and skips only the shooter (shot +0x8) and objects with bit 4 of +0x32 (the test is `andi 4`,
  `0x8007A374`: value 4; chat 4e: the spawn `0x8007EBC8` only ever sets value 2 there, and the only code setting 4
  is mission 3's, `0x800A21B4` / cleared `0x800A21F0`, on an object that rises while it is set, its cannon `guess`); the hit dispatcher
  `0x80089654` and the damage routine `0x8007AF00` test no team either. So a stray shot hurts anyone it touches,
  enemy MTs included. (ACR keeps sides for shots: owner decision 2026-12-01.)
- **Damage to enemies** `0x8007AF00`: plain attack, or attack × (8 − energy class) ÷ 8 + 1 for energy hits. Hit
  flag 0x40 starts smoke, 0x80 a burn (damage ÷ 16 a step for 100 steps).
- **Smoke and burn, read in full (chat 4e).** Damage `0x8007AF00`: flag 0x40 → object +0x3A = hit record +2 (the
  attack; halved only when the target is the player object `0x801E7248` and bit 0 of `0x8004541C` is clear,
  `0x8007AF70`…`0x8007AF98`); flag 0x80 → +0x3E = loss >> 4, +0x3C = 100 (`0x8007AFAC`…`0x8007AFB8`). Both are
  set before the loss comes off. Per step `0x8007E6A8`: smoke = one sprite 0x11C + rand & 3 a step, then +0x3A − 1;
  burn (`0x8007E85C`…`0x8007EA0C`) = one sprite 0x128 at the middle (y − height ÷ 2) with ±16 jitter on each
  axis, size from the smaller of +0x28 / +0x2A, then AP +0x168 −= +0x3E (no defence, floor 0), then the object's
  hit routine (+0x64) with a record of flags 0x17 and that damage, then +0x3C − 1. A record's +2 is used for both
  the attack (`0x8007AE38`, `0x8007AEAC`) and the smoke length.
- **Who carries the bits in the missions (chat 4e, all 20 modules + FDAT 207):** no one but the player.
  Mission units' own shots are built with flags 0x17 (or 0x27) in code; no other flag constant of that shape
  is stored in any module (the 0x7F / 0x9F / 0xEF hits are colours). The 19 enemy-AC records (spec `brain`)
  have weapon flags (+0x4E + 40k + 0x22) of 0x17 / 0x27 only and blade flags (+0x3C) of 0, 0x07, 0x17 or 0x27.
  On the player side only WR-RS7 (0x40) and WG-FGI-00 (0x80) have them (`../../mapping/parts-tables.md`).
  So in MoA's missions the player never smokes or burns; enemies do when the player's rocket or flame shell
  hits them (or its blast: the blast copies the hit record, `../../mapping/heavy-back-cannons.md`).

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
| 163 / 176 | drone variants: `mt-short-b` (long bursts) / `drone-missile` (§8b) | 2:1 / 5:3 |
| 164 | **flyer** with gun and missiles (§8d; not a walker) | 3:3, 13:1 |
| 161 / 167 / 7 | **hover craft / indoor flyer / helicopter-like flyer** (§8d; none walks) | 4:1 / 9:2, 10:1 / 1:1 |
| 177 | big MT: gun, spread gun and missiles (§8c) | 6:1 |
| 171, 172 / 152, 153 / 169 | fixed guns: burst turret, single-shot turret / cannon, missile launcher / clock-fired emitter (§8a) | 5:1, 5:2 / 1:2, 1:3 / 7:2 |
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
  - *Think* (`0x800A1C34`, every 16 steps): its target is the nearest enemy **at any distance** (picker limit
    `0x7FFFFFFF`; there is no wake range). Farther than 2,000 → command 1 (close in). Otherwise a weighted pick by
    the current command: nine tables of 3–6 weights and commands at module `0x800A8798`, chosen through the jump
    table at module `0x800A0F30` (commands 0–8 → tables 0, 1, 3, 4, 5, 6, 2, 7, 8 in file order; the same tables
    and order as mission 2's, §8b). **Every new command rolls a new goal offset** of ±2,000 on x and z
    (`0x800A1BD4`), and the goal is the target's position *now* plus that offset (engine `0x8007B598` /
    `0x8007BA94`), so it follows the target. Messages 1–3: a coin flip between command 8 and another command (the
    other branch was not read). A blocked move (message 5) runs the whole think again at once. (Chat 4b.)
  - *How it moves* (`0x800A16E4`): the **body** turns 32 a step toward the goal's direction plus the command's
    angle (1: 0; 2 / 3: +512 / −512; 4 / 5: +1,024 / −1,024; 6: 2,048; 7 / 8: +1,536 / −1,536) and it flies
    **straight along its facing**; it does not side-step. Commands 11–13 fly backwards, 14 / 15 turn on the spot.
  - *Gun* (`0x800A18F4` + `0x800A1A94`): sight range **4,000**, pitch −512 … +128, yaw ±2,047 (all round); gun
    turns 32 a step on both axes and is on aim when this step's turn was under 32 on both; returns to centre at
    32. On aim: **5 shots, one every 2 steps** (counter 10 → 0, fires on even counts), then a wait of 11 + rand & 7
    that **loses 2 a step on aim and 1 a step off it** (`0x800A1AFC` and `0x800A1BB0`): 5–9 aimed steps, not
    11–18. Nothing but that wait runs while it is off aim: a burst stops and carries on when the gun is back. Made
    with wait 10 and a full burst counter (`0x800A1EF0`). No line-of-sight test, no dice. (Chat 4b.) Shot: solid (flags 0x17), attack and impact from the placement, shot record at
    module `0x800A8778` (speed and range fields 900 and 4,000 `guess` on which is which).
  - Player loss per shot with the default AC (shell factor 27): 200 × 27 >> 6 = 84, × 2 ÷ 3 = 56, half = **28 AP**.
- **Type 1** (1 AP, model 174): hit and per-tick routines only, no gun, no movement. **Type 3** (10,000 AP, model
  206): no code at all; `missions.md` has it spawned by the win sequence.
- Win / lose: `missions.md` ("walk up to the door in section 290").

### 4b. Destroy Giant Tank (mission 15)

All three types are guns that sit on the tank: no movement routine, think = "is a target near enough".
- **Type 1 (`cannon-20000`), main guns** ×4 (6,000 AP, attack **9,830**, impact 64, energy class 3). Awake when a
  target is within **7,500** (picker limit 15,000). Sight range 20,000, pitch ±512, yaw ±1,024; gun turns 32 a step (16 back to centre). On aim: **one
  shot, then 30 steps** (the wait only runs while on aim; it is made with wait 30, `0x800A1AAC`). The shot is given its target, so it is a guided / seeking
  shot type `guess` (record at module `0x800A820C`, not decoded). No line-of-sight test before firing. `0x800A1814`.
  Default AC: 9,830 × 27 >> 6 = 4,147, × 2 ÷ 3 = 2,764, half = **1,382 AP a hit**.
- **Type 2 (`launcher`), missile pod** ×1 (6,000 AP, attack 1,630, impact 30). Every **200 steps**, if a target is
  within **12,500** (picker limit 25,000): a volley of **4 seeking missiles, 8 steps apart**, from four muzzle
  pairs. First volley 200 steps after it appears. `0x800A1AFC`.
- **Type 3 (`cannon-20000`), heavy cannons** ×2 (10,000 AP, attack 3,520, impact 52). Awake within **10,000**
  (picker limit 20,000). Sight 20,000, pitch
  −512 … +384, yaw ±1,024, same turning. Needs line of sight (tested every 10 steps). **One shot, then 120
  steps** (counted every step, aimed or not, `0x800A2200`; nothing runs while it is asleep, +0x84); first shot no
  sooner than 120 steps after it appears. Shot range forced to 20,000. `0x800A200C`.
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
| F, G, H, I | Phantasma-only groupings; **read on PP in the night run of 2026-12-06** (`../../mapping/stage-enemies.md` §4b). No MoA type has their code |
| J enemy AC | yes, 19 types: `enemy-ac.md` |

**Read since** (chat 2b): every armed kind, §8. What is left: §10.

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

To chats 1 and 2 (chat 2b, fixed in `mission-spec.md` §4 and the specs):
- `walker-2gun` and `walker-10000` do not walk: four flying machines (§8d), now `flyer-gun-missile`,
  `hover-gun-shell`, `heli-gun-bomb`, `flyer-indoor`.
- `gun-fixed` (5:3) moves: it is the drone frame with seeking missiles, now `drone-missile`. 2:1 is not the same
  as mission 0's MT: 10-shot bursts, now `mt-short-b`.
- `turret-10000` was two different guns: 5:1 fires 5-shot bursts with no line-of-sight test (`turret-burst`), 5:2
  one shot every 60 steps with one (`turret-single`). Both wake at 5,000, not 10,000.
- `other` 1:3 is a missile launcher (6 per volley); `other` 7:2 fires on a clock and never aims (`emitter-3`).
- `turret-b`: the range is not fixed, it is per placement (object +0x104).

To `stage-enemies.md`:
- §6: the enemy-AC "bytecode, 9999 ends a block" is wrong; see `enemy-ac.md` §0.
- §3 / §0: enemy ACs "add a random spread" → only missiles get a random start direction; bullets go along the
  aimed line, **with lead** when the weapon's lead value is not 0.
- §2: "for ACs the placement attack is probably not the damage" → confirmed: the weapon record's attack is used.
- §3: the sight test's distance output is the 3D distance; only the range test is flat.
- §4 "Movement … a decision on events 0 / 3 / 4": event 0 is the think, once every 16 steps per object.
- §9 "kinds by model would need the type table's model data": the type block carries a model number (§3).

## 8. The other unit kinds, read in full (chat 2b)

MoA missions chat 2b, 2026-11-30. Same disc, same method, nothing run. Every number below is `code` unless tagged;
names of machines are a `guess` from behaviour. Steps are game steps (22 a second at most); "think" = once every 16
steps (§1). Ranges that go through the target picker are already halved to real distances. Kind names are the ones
now used in the specs (`mission-spec.md` §4); the old name is given where it changed.

**The big correction: none of the four "walker" types walks.** Missions 1, 3, 4, 9, 10 and 13 use four flying /
hovering machines built on one shared frame (§8d). And `gun-fixed` (5:3) is a moving drone that fires seeking
missiles.

Shared by every kind here: alive byte +0x49 = 255; when it is not, the per-step routine plays the explosion and
removes the unit. Shots take attack and impact from the placement (+0x1C / +0x20); a "second weapon" takes them
from the placement's second pair (+0x1E / +0x21). Hit flags 0x17 = solid shot, 0x27 = energy shot `guess` on the
meaning of the 0x10 / 0x20 bit. Muzzle flash is set on the step of a shot.

### 8a. Fixed guns

| Kind (old name) | Type | Wakes when a target is within | Sight: range; pitch; yaw | Turns | Fire rule |
|---|---|---|---|---|---|
| `turret-burst` (`turret-10000`) | 5:1 (model 171) | 5,000 (picker limit 10,000; checked at the think) | 10,000; −768…+256; ±2,047 | 16 a step; **the whole unit turns** (yaw is the object's own yaw) | on aim: **5 shots, one every 2 steps, then 2 steps' pause; the cycle is 12 steps** (counter 10 → 0, a shot on even counts). No line-of-sight test. First shot 1 step after it first aims. Handler `0x800A19D4`, per step `0x800A17D0` |
| `turret-single` (`turret-10000`) | 5:2 (model 172) | 5,000 | 10,000; −512…+256; ±2,047 | 16; whole unit turns | needs line of sight (re-tested every 10 steps); on aim **1 shot, then 60 steps** (the wait runs every step, aimed or not). `0x800A1E18`, `0x800A1C18` |
| `cannon-20000` | 1:2 (model 152) | 10,000, through **mission 1's own picker** (below) | 20,000; −512…+256; ±2,047 | 16; whole unit turns | same rule as `turret-single`: line of sight every 10 steps, **1 shot, then 60 steps**. A sight test that comes back blocked still counts as clear when what stopped it is **map section 59 or 60, the cruiser the gun stands on** (`0x800A31C4`–`0x800A3200`: it reads `0x801DFAC0`, where the engine's hit routine leaves the section of the polygon it met, `0x80076674`–`0x80076690`; read in chat 4i, replacing the earlier `guess` that this was the player's section). With the engine's own rule (a sight line that ends on a breakable structure is clear, §8a note below) this is how the cannons come to fire at the submarine's aim markers. When destroyed it spawns placement number (object +0x106) on its own spot, same position and angles (a wreck) unless +0x106 is 255. `0x800A3480`, `0x800A3198` |
| `launcher` | 1:3 (model 153) | 12,500 (mission 1's picker, limit 25,000) | none | none | first volley 200 steps after it appears; then, once the think has found a target: **6 seeking missiles, one every 8 steps**, from muzzle pairs 0…5, then 200 steps. Missile type 4 (§9). Spawns a wreck like 1:2. Mission 15's launcher (§4b) is the same code with 4 missiles. `0x800A3988`, `0x800A3710` |
| `emitter-3` (`other`) | 7:2 (model 169) | never asleep | none | none | **does not aim and needs no target.** A 176-step cycle: a shot at step 0, 50 and 100 from muzzle pairs (0,1), (2,3), (4,5) in turn, straight along the muzzle (level), then a 76-step pause. First cycle starts 25 steps after it appears. The shot is a MoA-only kind (engine `0x8008E794`): **a floating mine**, the WRR-10 mine's code with the second mine record (drifts at 24 a step, live after 48 steps, life 1,000; read 2026-12-17, `last-seven-needs.md`), attack 1,000, impact 4, sound 191. It computes line of sight every 10 steps and never uses it. `0x800A22C4`, `0x800A1F80` |
| `turret-b` | 8:2, 10:2 (model 173), **checked line by line** | (object +0x104) ÷ 2 | **range = object +0x104**, a per-placement value the engine fills in at spawn (which placement field: not traced, live test 101); −708…+1,024; ±2,048 | 32 to aim, 16 back | line of sight every 10 steps; on aim **1 shot, then 30 steps** (wait runs every step); first shot no sooner than 20 steps after it appears; the shot's range is set to +0x104 too. Command 1 (opened) is set while it has a target in the box. PP's family B has no line-of-sight call. `0x800A19F0`, `0x800A17FC` |

"On aim" for the fixed guns = this step's turn was smaller than a full turn step on both axes. With no target in
the box the gun goes back to centre at the same rate.

**The engine's sight test** (`0x8007DEA4`, read in chat 4i; 14 call sites in 10 mission modules): the ray
routine `0x8007DE28` from the unit to its target (object +0x50). Nothing hit: clear. Something hit: clear only if
the map section that was hit has **type 0x30** (the section record's word +6), else blocked. Type 0x30 marks the
breakable structures `data`: 157 sections on the 20 maps (mission 0's generator, mission 1's three hull pieces,
mission 2's 54, and sections on maps 4, 6, 7, 11, 12 and 16). The other values of that word, counted on the 20
maps: 0 plain (3,404), 0x10 door (116; mission 1's hatch), 0x12 (64) and 0x19 (6) not checked (door and lift
parts `guess`), 0x18 lift (11), 0x1A ship (3), 0x32 (4, map 3 only, not read). So a unit sees a target that stands
in or behind a breakable structure, and its shot then hits the structure.

**Mission 1's own target picker** (`0x800A2DC0`, also at `0x800A34FC`; used by 1:1, 1:2 and 1:3): the engine's
picker with one change. The **player counts four times closer** than it is, so these units prefer the player over
the submarine, **unless the player stands in map section 59 or 60** (player object +0x30: the section of the floor
under the object, written with the floor's height +0x2C by the ground routine `0x8007E238`; so "on the cruiser"
means its deck under the feet, standing or up to 4,096 above it): then the player is never picked. **Checked line by line in chat 4g** (`0x800A2DC0`; three copies in the module: `0x800A18BC` used by the
helicopter's think, `0x800A2DC0`, `0x800A34FC`). It walks the 16 objects from the player's (`0x801E7248`), skips
its own team (+0x36 & 7) and skips the player while the fight is frozen (M+0x0C & 0x400); flat half-distance under
limit ÷ 4; the engine's sharing between team-mates; then for the player only: section 59 or 60 → never, else
score ÷ 4 (`0x800A2F34`–`0x800A2F60`). **What else it can pick: the three type-6 objects** (placements 7–9 on the
submarine). Their handler `0x800A3D3C` sets team 1 and +0x32 = 1 and nothing else (no model, no routines): they
are aim markers, "the submarine" as far as the enemy is concerned.

### 8b. Small drones (the `mt-short` family, model 162 / 163 / 176)

All three glide at one speed with no step animation and use the same think shape as §4a.

| | `mt-short` 0:2, 9:1 (§4a) | `mt-short-b` 2:1 (model 163; was `mt-short`) | `drone-missile` 5:3 (model 176; was `gun-fixed`) |
|---|---|---|---|
| Speed (64ths a step) / brake | 2,000 / 1,000 | 2,000 / 1,000 | **1,900 / 950** (30 units a step) |
| Closes in (command 1) when farther than | 2,000 | **2,500** | **2,500** |
| Goal point (follows the target; offset rolled at every new command) | target ± 2,000 | target ± **4,000** | target ± **4,000** |
| Blocked move (message 5) | the whole think again | half the time: command 1 with a new offset (`0x800A1BB4`) | same |
| Sight | 4,000; −512…+128; ±2,047 | 4,000; −512…+128; **±1,024** | **10,000**; −512…+128; **±512, against the body (no gun turning)** |
| Fire rule | 5 shots, one every 2 steps, then 11–18 steps | **10 shots, one every 3 steps** (counter 30 → 0, a shot when it divides by 3), **then 0–7 steps** (rand & 7); the wait only runs while on aim; first burst after 10 aimed steps | after **20 steps with the target in the box** it snaps its body to face the target for **10 steps**, then fires **2 seeking missiles at once** (muzzle pairs (0,1) and (2,3), missile type 9, §9) and starts over: one pair about every 32 steps in sight |
| Other | made with wait 10 and a full burst counter | made with wait 10 and a full burst counter (`0x800A1E24`); removed at once (no explosion) when it has **no floor under it**: the floor probe `0x8007E238` (reach 4,096 down) writes 0x7FFF to object +0x2C when it finds none, and the per-step routine removes it above 32,000 (`0x800A19E4`) `code` (chat 4b) | body pitch is levelled while not attacking |
| Handler, per step | `0x800A1EA8`, `0x800A1A94` | `0x800A1DDC`, `0x800A19B8` | `0x800A288C`, `0x800A23F0` |

Think of 2:1 and 5:3 (`0x800A1B7C` / `0x800A262C`, same code): inside 2,500 a weighted pick by the current
command. From standing: command 1 ×15, 2, 3, 4, 5 ×10 each. From 1: 1 ×20, 2 ×5, 3 ×5. From 2: 1 ×15, 2 ×10, 4 ×5.
From 3: 1 ×15, 3 ×10, 5 ×5. From 4: 2 ×10, 4 ×5. From 5: 3 ×10, 5 ×5. From 6: 7 ×10, 8 ×10, 6 ×5. From 7: 4 ×10,
6 ×5, 7 ×5. From 8: 5 ×10, 6 ×5, 8 ×5. From 11: 14 or 15 (turn on the spot), a coin flip. From 14 / 15: 1.

### 8c. Light MT and big MT (model 181 / 182 and 177)

- **`mt-7000`** (6:2, 12:1, 13:3, 16:2), **checked line by line** against `stage-enemies.md` family A (and
  again in chat 4b on mission 12: per step `0x800A20A8`, think `0x800A2290`): the fire rule is the same. Each step while the wait is 0 and the gun is on aim (sight 7,000; ±256; ±1,024; gun turns 16):
  with no burst running, 2,622 in 32,768 (8%) to start one, and it then needs line of sight except 328 in 32,768
  of the time; burst counter 6, a shot on 5, 3 and 1 = **3 shots, 2 steps apart**, muzzle pairs alternate. The
  "wait 10" after a burst is never reached on MoA either. **Solid shot when object byte +0x104 is 2, energy shot
  otherwise.** +0x104 is the placement's byte at disc +0x1E (below, §10), and it is **0 on every light MT and
  allied MT on the MoA disc, so they all fire energy shots** (chat 4b). Shot speed value 700, range 7,000.
- Its think (`0x800A3A9C`; only while object +0x4B = 1, which its handler sets when it is made and nothing
  clears: it decides every 16 steps): target farther than **1,250** → command 1 (walk in);
  nearer than **500** → command 6; between: 52 in 80 nothing, else command 1 (6 in 80), 2…8 (2 in 80 each), 9 and
  10 (4 in 80 each). Goal = target ± 50. Messages 1 and 2: one time in three, command 1 or 6 (coin flip). When a
  step is **blocked** (message 5: the walk came up short of what the animation wanted, §1) the command is swapped
  for its opposite: 1↔6, 2↔8, 3↔7, 4↔5. Its hit routine (m12 `0x800A24B4`) staggers it when the hit has impact
  and sends no message 5.
- It walks by step animations (the state routine `0x800A3430` picks animations 1–5 and 12–16 by command; 9 and 10
  play animation 19): the distance covered comes from the animation, as on Phantasma. Not re-measured here.
- **`big-mt`** (6:1; state, think and hit routines are the light MT's; per step `0x800A2784`). Three weapons:
  - **Gun and spread gun, one at a time.** A timer (60 steps at first, then a random 128–255) swaps between them.
    Both aim with one all-round sight: 7,000; ±2,047; ±2,047; gun turns 16; same 8% / line-of-sight dice as the
    light MT. Gun: burst of **3 shots** (counter 6), speed value 700, range 7,000. Spread gun: **one trigger = 3
    shots at once** from one muzzle (a spread `guess`), fixed attack **1,000**, impact 0 (not the placement's), speed value 1,000, range 7,000.
  - **Missiles**, independent of the gun: while the target is in a body-relative box (10,000; ±512; ±512), a
    reload of **120 steps** counts down (only while the target is in the box); then **4 seeking missiles, 5 steps
    apart**, from muzzle pairs 3, 2, 1, 0, with the placement's second attack / impact; missile type 11 (§9, slow
    and long-lived).

### 8c-ally. The allied MT of mission 12 (type 12:2, model 182; read in full, chat 4c)

Routine by routine against the enemy light MT next to it in module 12 (type 1): handler `0x800A3724` vs
`0x800A263C`, state `0x800A2D0C` vs `0x800A1C24`, think `0x800A3378` vs `0x800A2290`, per step `0x800A3190` vs
`0x800A20A8`, gun aim `0x800A2FF0` vs `0x800A1F08`, hit `0x800A359C` vs `0x800A24B4`. Instruction for
instruction the same code (its own copies of the tables: animation, aim and explosion records are byte-identical
where compared), with **three differences**, all `code`:

| | Enemy light MT (12:1) | Allied MT (12:2) |
|---|---|---|
| Team word +0x36 | 2 (`0x800A2650`) | **4** (`0x800A3738`) |
| Target picker | engine `0x8007931C`: nearest object of another team, shared out (§2) | **its own copy `0x800A2718`**: the same code with "my team" replaced by the constant **5**: it skips empty slots, itself, objects of team 5, and object 0 (the player) while M+0x0C has 0x400; sharing counts team-5 objects |
| Sight test's "not this team" argument | its own team | **5** (`0x800A2FF0`: stack argument 5) |

Everything else is the light MT's (§8c): decide every 16 steps, walk in beyond 1,250, back off within 500, the
same 80-way command table (`0x800A1130` = `0x800A0FC8` entry for entry), the same blocked-step swaps, the same gun
(sight 7,000, 8% dice, 3-shot bursts, energy shots since placement byte 0x1E is 0), the same stagger on a hit.
AP 10,000-15,000 and attack 50 come from the placements. Mission 12's every-step routine `0x800A4640` does
nothing to the allies except count them (radio 102-104, the fail).

**What that means on the disc.** The player is team 1 (`0x80084D5C`), the enemy MTs 2, the allies 4; no handler,
module or engine routine found sets team 5 (scan of all 20 modules and the engine, chat 4c). So an ally's picker
and sight test exclude only the ally itself: **it goes for the nearest object of any side** (enemy MT, another
ally, or the player) and fires at it. Sharing never applies (it needs two team-5 objects). Read the same way by
ACR's own notes in 2026-11 (`gen1-stages.md`, map 12). Live test 112.

**Owner decision (2026-12-01): ACR does not copy this.** Its allies target enemies only and shots pass their own
side. The spec keeps the disc's facts in the unit's note.

### 8d. The flying units (the old "walkers")

One frame, four machines. **Movement** (state routine + a movement routine, per step):
- Commands: 1 = hold (brake), 2 = forward, 3 = back, 4 / 5 = forward ± 512, 6 / 7 = sideways ± 1,024, 8 / 9 = back
  ± 1,536 (angles off its own heading; which sign is left: live test 103). The unit keeps turning toward its goal
  point (engine `0x8007BBAC`).
- Each step it adds 2,048 to its speed in the commanded direction and caps the flat speed; with no direction
  command it brakes by 128 a step.
- Goal point = the target plus a random offset (three pick routines: ±4,000 flat and up to 2,000 above the target;
  or ±8,000 flat and up to 2,000 above, taken relative to the target's facing).
- **Heavy hit** (object hit byte +0x46 = 0xC0): the unit is knocked back (engine `0x8007B38C`), goes to command
  0x81 and sinks for as many steps as its damage level (0–5, engine `0x8007B354`), then recovers. If that hit
  took its last AP it keeps falling and blows up when it lands (message 4). An ordinary last hit starts the normal
  dying sequence in the air.

| | `flyer-gun-missile` 3:3, 13:1 (model 164; was `walker-2gun`) | `hover-gun-shell` 4:1 (model 161; was `walker-2gun`) | `heli-gun-bomb` 1:1 (model 7; was `walker-2gun`) | `flyer-indoor` 9:2, 10:1 (model 167; was `walker-10000`) |
|---|---|---|---|---|
| Top flat speed (64ths) | 7,680 (120 a step) | 7,680 (120 a step) | **3,840 (60 a step)** | **3,840 (60 a step)** |
| Height rule | free flight: climbs when its goal is level or above (20 a step²), sinks when it is below (4 a step²); **kept between 1,000 and 12,000 world height**; climb at most 40, sink at most 150 a step | **locked 200 above the floor** under it (eases there) | **between 1,500 and 2,500 above the floor / sea**; sinks toward a lower goal, sink speed held near 19 a step | **between 128 and 384 above the floor** (the player's height when there is no floor under it); climb at most 20 a step |
| Think: far → command 2 | 10,000 | 5,000 | 10,000 (mission 1's picker) | 10,000 |
| Think: half the time keep going; else by distance | > 5,000 → 2; < 2,500 → 5; between → weighted pick | > 2,500 → 2; < 500 → 3; between → pick | > 2,000 → 2; < 500 → 3; between → pick | > 4,000 → 2; < 1,000 → 3; between → pick |
| Gun sight (turret, turns 32) | 10,000; 0…+320; ±512 | 4,000; 0…+512; ±1,024 | 10,000; 0…+320; ±512 | 10,000; ±512; ±512 |
| Gun rule | **a shot every step**, 20-shot burst, then 2 aimed steps | same | same | **5 shots, one every 2 steps**, then about 5 aimed steps (10 unaimed) |
| Second weapon: trigger box (against the body) | 10,000; −128…+512; ±512 | 10,000; 0…+512; ±256 | **4,000; +128…+1,024; ±768** (target well below) | — (mode swap, below) |
| Second weapon | faces the target for 10 steps, then **2 seeking missiles** (type 9) | 2 steps later **one heavy shell** (speed value 900, range 4,000) | faces the target for **50 steps**, then **one drop of 8 small bombs** (shot sub-kind 9, engine `0x8008DFD4`, decoded in chat 4g, below) | faces **the player** and fires an **energy weapon: 3 shots, one every 2 steps, then 30 steps** (class-2 shot, range 10,000) |
| Attack run (while the second weapon is armed) | command by distance: < 3,000 → 5; < 5,000 → 4; else 2 | none | > 5,000 → 2; < 250 → 3; else hold | same as 1:1 |
| Handler, per step | `0x800A38BC`, `0x800A30BC` | `0x800A294C`, `0x800A2228` | `0x800A2D20`, `0x800A256C` | `0x800A3BB8`, `0x800A3324` |

- **One counter serves the gun and the second weapon** (3:3, 4:1, 1:1; object +0x47, 20 at start): every gun shot
  takes 1 off it, and every step the target is inside the second weapon's box takes 1 more. When the box finds it
  at 0 the second weapon is armed and the counter is set back to 20. So with the target in both boxes the unit
  fires about 10 gun shots, then its second weapon, and repeats; with the target only in the second box, the
  second weapon comes every 21 steps plus its delay.
- `flyer-indoor` has no trigger box. Every **101 steps** (§8e) it flips a coin; on heads it changes between gun mode and
  energy mode (and clears its burst and wait). Its running lights blink every step.
- Mission 3 / 13 flyers do not think while the mission word `0x800A0DC2` is 0xFFFF `guess` on what sets it.
- Weighted picks (between the two distances; by current command; hold = 1): from hold: 2 ×15, 4, 5, 6, 7 ×10 each.
  From 2: 2 ×20, 4 ×5, 5 ×5 (9:2: 2 ×10; 3:3: 24 / 3 / 3). From 3: 3 ×5, 8 ×10, 9 ×10 (3:3: always hold). From 4:
  2 ×15, 4 ×10, 6 ×5 (3:3: 21 / 6 / 3). From 5: 2 ×15, 5 ×10, 7 ×5 (3:3: 21 / 6 / 3). From 6: 4 ×10, 6 ×5. From 7:
  5 ×10, 7 ×5. From 8: 6 ×10, 3 ×5, 8 ×5 (3:3: always 6). From 9: 7 ×10, 3 ×5, 9 ×5 (3:3: always 7).
- **The helicopter's drop, decoded (chat 4g).** The shot spawner passes sub-kind 9 to `0x8008DFD4(shooter, muzzle,
  …, row, 0x34, 0)` with row = the shot record's word +0xA (`0x8007DB20`). 1:1's record (`0x800ABF70`) has row 0 of
  the engine table `0x80097EB8` (28-byte rows): **8 bombs** (+8), start speed 70 a step (+0), a spread of up to 511
  angle units (+0xA), no blast (+0x11 = 0xFF). Each bomb leaves along the shooter's aim with a random turn inside
  the spread and a random downward tilt (256…767 angle units less the shooter's own pitch), plus a quarter of the
  shooter's own movement that step (`0x8008E15C`–`0x8008E228`). Stepper `0x8008DD50`: **its fall speed grows by 8 a
  step up to 500**; it stops on the first object or floor it meets, with an explosion effect; an object takes the
  hit (`0x80089654`: attack and impact are the placement's second pair, 100 here); water (surface flag bit 0) gets
  a splash (`0x8008CE48`), ground a smoke puff, and a blast only when the row's +0x11 is not 0xFF. Which way
  "down" the tilt sign goes was read from the stepper's gravity only (`guess` on the exact cone).
- **Message 8 (chat 4g).** Area box 1's routine sends message 8 every step to each object outside the box whose
  word +0x36 has bit 0x100 (m1 `0x800A5958`; the same routine in all ten modules that have area boxes). The
  helicopter's handler (`0x800A297C`) has no case for 8: it falls through to its ordinary think, so such a unit
  thinks every step instead of every 16th. Who sets bit 0x100 was not found.
- Sounds: 129 (3:3), 188 (4:1), 131 (1:1), 190 (9:2) loop while flying. 1:1 spins a model part every step (a
  rotor `guess`).

### 8e. `flyer-indoor` read line by line (mission 10, chat 4s)

Mission 10's type 1 (placements 6-8, 35-39). Its handler `0x800A2D1C`, state `0x800A1F00`, per step `0x800A2488` and
dying `0x800A2BE8` are mission 9's type-2 code (`0x800A3BB8`, `0x800A2D9C`, `0x800A3324`, `0x800A3A84`) but for link
addresses; the think `0x800A297C` differs only in its table addresses (compared with `cmpfn.py`). Addresses below
are module 10's.

- **Made** (`0x800A2D1C`): team 2, burst counter +0x47 = 10, wait +0x48 = 10, mode +0x110 = 0 (gun), mode clock
  +0x114 = 100.
- **Think** (`0x800A297C`, messages 0, 3 and 4; 1 and 2 only roll the dice, 5 and 0x8100 do nothing): the engine
  picker `0x8007931C` at any distance (limit 0x7FFFFFFF); d = its distance value (twice the flat distance).
  d ≥ 20,000 → command 2. Else half the time (rand & 0x20 = 0) it keeps its command; else d > 8,000 → 2, d < 2,000
  → 3, between → a weighted pick by its command (`0x800151B4`, tables `0x800A9610`-`0x800A965F`: weights then
  commands). The tables are the helicopter's (§8d) except from command 2: 2 ×10, 4 ×5, 5 ×5. Message 4 (landing)
  clears +0x49 unless it is 255 and bit 0x10 of +0x36, then thinks.
- **Goal** (`0x800A2838`): every new command rolls the target plus x, z −4,000…+3,999 and 0…1,999 above
  (`0x80015138`), goal kind 0 (`0x8007B598`). The helicopter's.
- **Mover** (`0x800A1BA4`, installed by the state routine through `0x800A15E0`): turns toward the goal
  (`0x8007BBAC`: by the type entry's word +8, which is 64 here if it is `params_u16[2]` as ACR reads it for the
  helicopter, `guess` on the word). Commands 2-9 add half a unit vector (2,048 64ths) along its facing + (table
  `0x800A0EF0`) 0, 0x800, 0x200, −0x200, 0x400, −0x400, 0x600, 0xA00 and cap the flat speed at 3,840 (60 a step);
  any other command brakes by 128 a step (`0x80014790`, cap 0xF00). **Height** (y down): floor = object +0x2C
  (the ground query `0x8007E238`); with no floor (0x7FFF) the player's height (`0x801E7252`). Speed y: +256 when
  the goal offset y (`0x8007B7B0`) is below it, else −128; then +256 more when it is higher than floor − 384, and
  −128 more when it is lower than floor − 128 (only while alive, +0x49 = 255); held to −1,280…+9,600 (climb at most
  20 a step, sink at most 150). A heavy hit (command 0x81) skips the turn and sinks (+256) while +0xDA counts down.
  It also calls `0x8007E19C(obj, 400, 300, 500)` each step (an effect `guess`: smoke when hurt).
- **Per step** (`0x800A2488`): ground query; sound 190 at its position (`0x80052B24`); running lights: +0x164
  bit 0x200 flips every step, colour bytes +0x152..+0x154 = 60, 40, 20 or 180, 160, 140. Not alive (+0x49 ≠ 255):
  the explosion (`0x800A18C4` with record `0x800A95CC`), then removed (`0x8007EE04`).
  - **Mode clock**: while +0x114 is not 0 it loses 1; at 0 it is set to 100 and on rand & 7 < 4 the mode +0x110
    flips and the counter and wait are cleared. So **a coin flip every 101 steps**.
  - **Energy mode** (+0x110 = 1): it turns to face **the player** at once (`0x80014E9C` toward object
    `0x801E7250`, facing +0x12), whatever its target.
  - **Gun mode** aim (`0x800A2134`): joint 5 / 4; sight test `0x80079828` on its target (+0x50): 10,000, pitch
    ±512, yaw ±512; the gun pitch +0x7E and yaw +0x80 turn 32 a step; aimed when both end within 32. Out of the
    box both go back toward 0. On aim: wait > 0 → it loses 1 (and 1 more below); else counter 0 → 10 (no shot); else
    a shot on even counts, then the counter loses 1, and at 0 the wait is 10. So **5 shots, one every 2 steps,
    then wait 10**. Shot record `0x800A95F0`: joint 5, class 0 sub-kind 0 (plain shot A), speed 900, range 10,000.
  - **Energy mode** aim (`0x800A22CC`): joint 8 / 1, the same box; turns the gun pitch and **its whole body**
    (+0x12) 32 a step; aimed when both end within 32. Fire as above but the counter starts at 6 and the wait is 30:
    **3 shots, one every 2 steps, then wait 30**. Shot record `0x800A0F10` (copied to the stack): joint 8, class 2
    sub-kind 6 = **the player's B billboard shot, row 6** (model 26, `enemy-ac.md` §12.1), speed 720, range 10,000.
  - Both shots take attack and impact from its placement record (RAM +0x1C u16, +0x20 byte = disc +0x18, +0x1C).
  - The wait then loses 1 every step, so it counts 2 a step while aimed and 1 while not.

### 8f. `hover-gun-shell` read line by line (mission 4, chat 4u)

Module 4, type 1 (model 161; placements 5-9, AP 1,600). Most of it is the helicopter's frame (§8d) with its own
numbers; `cmpfn.py` says which parts are the same code.

- **Set-up** `0x800A294C`: state `0x800A1E08` (+0x58), think `0x800A25A8` (+0x5C), per step `0x800A2228` (+0x60),
  hit `0x800A2818` (+0x64, = mission 1's `0x800A2BEC`); counter +0x47 = 20, wait +0x48 = 2, +0x36 = 2, shell
  flag +0x110 = 0, +0x16C × 4; then the think with message 0 and the state with its command.
- **Think** `0x800A25B4`: the engine's picker (`0x8007931C`) at any distance (limit 0x7FFFFFFF), which returns
  twice the flat distance. 10,000 or more → command 2. Else on `rand & 0x20` = 0 it keeps its command; else over
  5,000 → 2, under 1,000 → 3, between → a weighted pick by command (tables `0x800A96F4`…`0x800A9743` through the
  jump table `0x800A0F10`): **the same weights and commands as the helicopter's**. So in flat distance: 5,000 /
  2,500 / 500, as the table in §8d. Messages 1 and 2 do nothing (a `rand & 0xF` that always passes), 4 clears
  +0x49 (if not 255) and bit 0x10 of +0x36, 5 and 0x8100 do nothing, anything else (8 included) is a think.
  Every new command rolls a goal (`0x800A2464`, = the helicopter's): the target plus x, z −4,000…+3,999 and
  0…1,999 above.
- **State** `0x800A1E08` → stepper `0x800A15C8` (= mission 1's `0x800A15D8`) with the mover `0x800A1B8C`.
- **Mover** `0x800A1B8C`, each step: an effect under it (`0x8007E19C(obj, 400, 300, 500)`: its spray, `guess`);
  the heavy-hit count (command 0x81, +0xDA); turn toward the goal (`0x8007BBAC`; type 1's entry word 2 = 64,
  taken as the turn speed, `guess` on the word as in §8e). **Height**: the floor under it is +0x2E, or +0x2C when
  +0x2E is 0x7FFF; with neither (both 0x7FFF) its vertical speed +0xD6 is 0, else **+0xD6 = floor − y − 200**. It is
  in 64ths, so the unit closes 1/64 of the gap to 200 above the floor each step: it eases there and follows the
  ground's shape. Flat (jump table `0x800A0EF0`): commands 2-9 add half a unit vector (2,048 64ths) along its
  facing + 0, 0x800, +0x200, −0x200, +0x400, −0x400, +0x600, −0x600 and **cap the flat speed at 7,680** (120 a
  step); anything else brakes by 128 (`0x80014790`, top 7,680).
- **Per step** `0x800A2228`: gun box first (`0x800A1FD4`); the ground query (`0x8007E238`); sound 188 by
  distance (`0x80052D88`, 10,000 / 11,000); dying (+0x49 ≠ 255) → the death routine `0x800A18AC` (= mission 1's
  `0x800A1ACC`) and, when it says so, destroyed.
  - Gun box `0x800A1FD4` (the helicopter's `0x800A2314` but for 5 words): joint 0, sight test `0x80079828`
    **4,000; pitch 0…+512; yaw ±1,024**; gun pitch and yaw turn 32 a step; aimed when both end within 32; out of
    the box both go back toward 0.
  - Shell not armed (+0x110 = 0), +0x84 = 0 and aimed: wait +0x48 > 0 → it loses 1; else counter +0x47 = 0 → 20
    (no shot); else **a gun shot** (record `0x800A96B4`: joint 1, class 0 sub-kind 0, speed 900, **range 4,000**;
    attack and impact = the placement's first pair), a muzzle light, the counter loses 1 and at 0 the wait is 2.
    So 20 shots, one a step, then 2 aimed steps.
  - Shell armed: +0x114 > 0 → it loses 1; at 0 **the shell** (record `0x800A96D4`: joint 0, class 0 sub-kind 0, a
    plain shot with its own look words, speed 900, range 4,000; attack and impact = the placement's **second**
    pair) and disarmed. No gun shot while armed, and it does not turn to the target (no attack run).
  - Then, not armed: shell box `0x800A2170`: **10,000; pitch 0…+512; yaw ±256** (joint 0 / 1). In it: counter 0 →
    armed (+0x110 = 1, +0x114 = 1) and the counter back to 20; else the counter loses 1. So the shell leaves 2 steps
    after the box arms it.
  - +0x84: the think clears it each time; what sets it was not followed (a gun pause, `guess`).
- Not followed: the hit routine's heavy-hit fall (§8d), the death routine's fall and blast, the spray effect.

## 9. Shot records and seeking missiles (code)

Every unit passes the shot spawner `0x8007D774` a small record that sits in its module:

| Offset | What |
|---|---|
| +0 u16 | bits 0–7 muzzle joint; bits 8–11 sub-kind; bits 12–14 class; bit 15 = fire along the gun's angles, not the joint's |
| +2 | second joint number |
| +4 | speed value (plain shots; the unit is not settled, live test 104) |
| +6 | range (the fixed guns overwrite it with their own range before each shot) |
| +0xA | seeking missiles: **missile type** |

| Class, sub-kind | Engine spawner | Used by |
|---|---|---|
| 0, 0 | `0x8008C038` plain shot | every gun here: speed value 900 (light MT and big MT gun: 700), range = the unit's sight range |
| 0, 8 | `0x8008C478` **seeking missile**, given the target | 1:3, 3:3 / 13:1, 5:3, 6:1 (and 15:2) |
| 0, 9 | `0x8008DFD4` **bomb cluster** (chat 4g, §8d) | 1:1's drop: table row 0 = 8 bombs |
| 0, 0xC | plain-shot path with a spread value | big MT's spread gun |
| 2 | `0x8008F2C8` | 9:2 / 10:1 energy weapon: **the player's B billboard shot**, row = the sub-kind (chat 4j, `enemy-ac.md` §12.1) |
| 7 | `0x8008C5C8` | 5:2 and 1:2 cannon shots: **the player's timed shell** (the WC-GN230 / WC-IR24 kind), speed 600 (chat 4j, `enemy-ac.md` §12.1) |
| 0 sub 1 and 0xA, 4, 5, 6 | `0x8008C28C`, `0x8008C5C8`, `0x8008FA6C`, `0x8008FFB4`, `0x8008ECD4` | not used by the kinds read so far. Chat 4j: class 4 = the player's C model shot and class 6 = the D energy streak, row = the sub-kind; enemy ACs use both |

**Missile types**: engine table `0x800986BC`, 40-byte rows (stepped by `0x8008A484`).

| Type | Used by | Seeks for (steps, +0) | +2 (life `guess`) | Top speed (+0xE; gains 8 a step) | Turn a step (+0x10) | Start speed `guess` (+0xC) |
|---|---|---|---|---|---|---|
| 4 | launcher 1:3 | 120 | 160 | 300 | 90 | 60 |
| 9 | flyers 3:3 / 13:1, drone 5:3 | 50 | 60 | 350 | 110 | 80 |
| 11 | big MT 6:1 | 250 | 300 | 100 | 60 | 30 |

## 10. Still open after chat 2b

- The final boss's own three routines (mission 19), the lead formula `0x800155DC`, the enemy-AC shot tables
  (`enemy-ac.md` §11): not started.
- Shot kinds not decoded: `0x8008E794` (7:2), `0x8008DFD4` (1:1), `0x8008F2C8` (9:2 / 10:1), `0x8008C5C8` (5:2,
  1:2); the unit of the plain-shot speed value; missile row fields past +0x12.
- **Chat 4j: these shot kinds are the player's weapon shots.** The missions engine carries the VS engine's
  weapon-shot spawners (0x1408 higher) and tables (byte for byte): the plain shot `0x8008C038` = family A,
  `0x8008F2C8` = B, `0x8008FA6C` = C, `0x8008ECD4` = D, `0x8008DFD4` = E (the dispenser: the helicopter's
  bombs), `0x8008E794` = F (the mine: 7:2's shot), `0x8008C5C8` = the timed shell. Every table field:
  `../../weapon-map.md` §2; the comparison and the class / sub-kind switch: `enemy-ac.md` §12.1. So the stand-in
  shots an engine uses for 5:2, 1:2 and 15:3 can become the real ones. Still open: the unit of the plain-shot
  speed value, missile row fields past +0x12.
- ~~Which placement field becomes object +0x104~~ **settled (chat 4b):** the spawn copy `0x8007EB00` writes the
  RAM record's +0x22 … +0x2B to object +0x104 … +0x10D (`0x8007EC18`), i.e. **disc placement bytes 0x1E … 0x27**
  (already in `../../mapping/missions.md` "Mission objects" as a table row; nobody had joined the two). So:
  `turret-b`'s range (u16 at disc +0x1E) is **8,000 in Cavern Invasion and 5,000 in Board Spaceship** `data`;
  the light MT's byte is 0 everywhere (energy shots); +0x106 (disc +0x20) is the map point a destroyed giant-tank
  gun moves onto itself (15–20) and the wreck placement of mission 1's guns (13, 14, 15). Live test 101 is now
  only a confirmation.
- The flying stepper's collision details (`0x800A235C` in mission 3: floor, wall, landing message 4).
- Left / right sign of the direction commands (tests 89 and 103).
- Not in this chat's list and still unread: allied MT 12:2 (only its think differs from the light MT), route
  vehicles 7:3 / 13:2, scripted objects 3:1, 3:2, 5:4, 13:4, targets 0:1, 1:4, 1:5, 7:1.
- Open after chat 4b: who sends messages 1–3 (the light MT and the drones react to them); the drones' floor
  follow (`0x8007A3E4` inside the mover `0x8007CEBC`): can they leave a floor?; the shot kind `0x8008C5C8` is
  also `turret-single`'s (record `0x800A9BA8`: class 7, speed field 0), so its "900" in older notes was not a
  reading; the target picker's sharing between team-mates (the factor at `0x80079478`).

## How we know

Disassembly in the sandbox (capstone), routine fingerprints across the 20 modules, the survey tool, and the map
type / placement blocks. No game code or disc bytes in this doc.
