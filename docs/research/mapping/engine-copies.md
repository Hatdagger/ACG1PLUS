# Blade, weapon-effect and quad / caterpillar code in the arena and missions engines (PP)

Night run 2026-12-06 (mapping audit step 4, second half). **Disc: Project Phantasma USA (SLUS-00670).**
`blade.md`, `weapon-effects.md` and `quad-caterpillar.md` were read in the **VS engine (FDAT 204)** only. This file
gives, for every PP address those three docs name in the VS module, the same place in the **arena engine
(FDAT 205)** and the **missions engine (FDAT 202)**. All three modules load at `0x800490D0`, so the disc position of
any address is `FDAT n + (address − 0x800490D0)`. Addresses below `0x800490D0` (boot program, e.g. `0x80013D28`,
`0x80015DE8`) are the same in every engine and are left out. Lock-on, missiles and energy (step 4, first half) are
in `battle-system.md`, "Lock-on, missiles and energy (PP, code, 2026-12-06)"; their copies are in §1 here.

Nothing here was run. Tool: `tools/mapping/engine_copies.py` (prints these mappings from the owner's own disc).

## In plain words

- **The arena engine is the VS engine moved.** Every one of the 146 places has a twin in the arena module, found
  with certainty (the same bytes, or the same code shape with a clear winner). The fight rules are the same.
- **The missions engine is the same code, written a little differently.** It has only one player, so it reads
  player 1's block straight from `0x800424E8` instead of through the "current player" pointer `0x8003BD00`.
  The logic is the same, but the instructions differ, so 16 places were harder to match: 9 were checked by
  reading both copies side by side, 7 are marked `unverified` (two automatic methods agree; nobody read them).
- **Every data table is copied into each engine** (shot tables, missile tables, blast table, body records…).
  A data change (say a new missile kind) has to be written into the VS, arena and missions copies (and link /
  replay, not covered here).
- **Jump tables** (lists of code addresses) can't be found by bytes; their entries were mapped one by one.

## How each row was found

| Words | Meaning |
|---|---|
| same bytes | 16–48 bytes at the VS address occur exactly once in the other module, at this address |
| code shape | runs of 6 (or 4) instructions with addresses and field offsets masked point to the same shift: ≥ 15 votes and at least twice the runner-up, or ≥ 80 % of a ±10 instruction window identical |
| table entries | a jump table: each entry mapped as code, then the table of mapped entries found |
| read by hand | the automatic match was weak; both copies were disassembled and compared by eye (2026-12-06) |
| two methods agree, `unverified` | votes and a mnemonic-level alignment agree, not read by eye. Read before hooking |

All **arena** rows are "same bytes", "code shape" or "table entries", so the arena column has no "how" column.
Code rows are routine starts unless the label says otherwise ("case", "check", "read" … are sites inside a routine).

## 1. Lock-on, missiles and energy (from `battle-system.md`)

| What | VS 204 | Arena 205 | Missions 202 | Missions: how found |
|---|---|---|---|---|
| Lock build-up (missiles) | `0x800783D0` | `0x8007A000` | `0x80079BE8` | code shape (also `feel-diff.md` §11.2) |
| SP-JAM chance test (`slti … 0xCCD`) | `0x80078720` | `0x8007A350` | `0x80079F1C` | same bytes |
| Drop all locks | `0x80077E28` | `0x80079A58` | `0x80079678` | read by hand (P1 block `0x8004256C` = +0x84 direct) |
| Missile fire | `0x80079444` | `0x8007B074` | `0x8007ABE0` | same bytes |
| Volley (one launcher side) | `0x80079158` | `0x8007AD88` | `0x8007A8F4` | same bytes |
| Missile spawner | `0x80082B6C` | `0x80087F18` | `0x80083ED0` | same bytes |
| Missile flight (pool update) | `0x80080BAC` | `0x80085F58` | `0x80081F10` | same bytes |
| Direction to target | `0x80080A90` | `0x80085E3C` | `0x80081DF4` | same bytes |
| Thrust, move, collision sweep | `0x80080728` | `0x80085AD4` | `0x80081A8C` | same bytes |
| Notice to a target (calls its AC +0x54) | `0x80086BA0` | `0x8008BF4C` | `0x80087F04` | code shape |
| △ weapon change (drops locks, keeps AC +0x3E) | `0x8007AC08` | `0x8007C818` | `0x8007C28C` | read by hand |
| Energy rules (block in the AC update) | `0x8007A960` | `0x8007C570` | `0x8007C024` | read by hand (P1 block `0x800424E8` direct) |
| Launcher table (data) | `0x80088A9C` | `0x8008DE0C` | `0x8008D528` | same bytes |
| Flight table (data) | `0x8008A888` | `0x800909A4` | `0x8008F314` | same bytes |

**Who the SP-JAM test and the notice cover** (code; the range check before them):
- VS: the two AC objects `0x801D80E0` … `0x801D8250`.
- Arena: player and opponent, `0x801D1D20` … `0x801D1E90`.
- Missions: `0x801E2DE0` … `0x801E4370` (`0x801E2DE0` + 0x1590 = 16 records of 368 bytes). The player's AC is the
  first (`ram-map.toml`). That the other 15 are mission enemy ACs is a `guess` (the enemy AC lane, round 3 step 5,
  can confirm).

## 2. Blade (`blade.md`)

| What | VS 204 | Arena 205 | Missions 202 | Missions: how found |
|---|---|---|---|---|
| AC update (per step; holds swing start, energy, interceptor) | `8007A48C` | `8007C09C` | `8007BB58` | code shape |
| Swing start, first instruction (blade button test) | `8007ADD8` | `8007C9E8` | `8007C444` | read by hand |
| Swing start, last instruction | `8007AF9C` | `8007CBAC` | `8007C5F4` | code shape |
| Lunge-target sweep (cone search; also the lock sight sweep) | `80070524` | `800720F4` | `800719CC` | code shape |
| Lunge-target compare (for the sorter) | `80070944` | `80072514` | `80072128` | same bytes |
| Drop all locks (8 lock slots) | `80077E28` | `80079A58` | `80079678` | code shape |
| Biped ground handler (enter-state routine, AC +0x50) | `8007B42C` | `8007D03C` | `8007CA28` | same bytes |
| Ground-handler case 0x20 (ground swing, frame-7 push) | `8007CA68` | `8007E678` | `8007E030` | same bytes |
| Ground handler sets swing velocity (facing × 4,096) | `8007CAF8` | `8007E708` | `8007E0C0` | same bytes |
| Air handler / quad-cat enter-state routine (AC +0x50) | `8007D8B8` | `8007F4C8` | `8007EE10` | same bytes |
| Air-handler jump table (data, code pointers) | `80049BCC` | `80049FD8` | `80049FB0` | table entries |
| Air-handler case 0x20 (ground swing left the ground) | `8007E764` | `80080374` | `8007FCB0` | same bytes |
| Air-handler case 0x21 (air slash, animation 47) | `8007E7CC` | `800803DC` | `8007FD18` | same bytes |
| Air slash end (busy and all locks cleared) | `8007E7DC` | `800803EC` | `8007FD28` | code shape |
| Ground swing step (animation 56 callback) | `80076A54` | `80078684` | `80078350` | code shape |
| Air slash step (animation 47 callback) | `800770C8` | `80078CF8` | `80078990` | same bytes |
| Air slash hit record, attack × 4 | `800774A0` | `800790D0` | `80078D34` | two methods agree, `unverified` |
| Ground sweep (hit window) | `800768F8` | `80078528` | `80078214` | code shape |
| Air sweep | `80076F24` | `80078B54` | `800787FC` | code shape |
| One blade-line test (hit + effects) | `80076738` | `80078368` | `80078054` | same bytes |
| Wave fire block, start (ground swing only) | `80076B8C` | `800787BC` | `80078480` | read by hand |
| Wave fire block, end | `80076DA0` | `800789D0` | `8007867C` | code shape |
| Joint position from the posed model (blade line, launchers) | `80070B7C` | `8007274C` | `80072360` | same bytes |
| Posed-model joint read (called by the line above) | `80052DF4` | `80054F74` | `80053EF4` | same bytes |
| Booster flame on / toggle + glow (lunge) | `8007644C` | `8007807C` | `80077D78` | code shape |
| Booster flame off | `80076420` | `80078050` | `80077D4C` | read by hand |
| Booster ignite / loop sound | `800765A4` | `800781D4` | `80077EC0` | same bytes |
| Beam mesh toggle | `800764C0` | `800780F0` | `80077DE8` | two methods agree, `unverified` |
| Beam mesh off | `800764E4` | `80078114` | `80077E08` | two methods agree, `unverified` |
| Stepper installer e (swing push) | `80076620` | `80078250` | `80077F3C` | same bytes |
| Root-motion-only movement (mode 0x10) | `80072C4C` | `80074854` | `800743D8` | same bytes |
| Airborne velocity movement (mode 0xC0) / landing decision | `80073B00` | `80075708` | `8007528C` | same bytes |
| Step-size cap | `8004C730` | `8004CBC8` | `8004C66C` | same bytes |
| Wall test | `80070F40` | `80072B10` | `80072724` | code shape |
| Under-AC test during the lunge (booster dust? guess) | `80074AA8` | `800766A8` | `80076258` | same bytes |
| Swing-start wall test (point ahead of the AC) | `80087098` | `8008C444` | `80088534` | same bytes |
| AC update returns early during a swing (no fire) | `8007ACB0` | `8007C8C0` | `8007C32C` | same bytes |
| Energy: boost cost only in modes 0xC0 / 0xB0 | `8007AA7C` | `8007C68C` | `8007C128` | read by hand |
| Model-shot spawner (family C; blade waves) | `800858EC` | `8008AC98` | `80086C50` | same bytes |
| Model-shot update (family C) | `80085460` | `8008A80C` | `800867C4` | same bytes |
| Model-shot table (family C rows, data) | `8008A394` | `800904B0` | `8008EE20` | same bytes |
| Wave spin pattern per wave type (data) | `8004A0D4` | `8004A500` | `8004A4B8` | table entries |
| Smoke-puff trail spawner | `80084250` | `800895FC` | `800855B4` | same bytes |
| Random spark burst (MOONLIGHT wave surface hit) | `80086A18` | `8008BDC4` | `80087D7C` | code shape |
| Explosion-model spawner (blast object) | `80083F88` | `80089334` | `800852EC` | same bytes |
| Explosion-model table (48 B × 19, data) | `8008AA50` | `80090B6C` | `8008F4DC` | code shape |
| Second burst kind (+0x2E = 2) | `800834BC` | `80088868` | `80084820` | same bytes |
| Spark burst | `80083234` | `800885E0` | `80084598` | same bytes |
| Hit flash (flash word) | `80083088` | `80088434` | `800843EC` | same bytes |
| Chips (debris) | `80083BE0` | `80088F8C` | `80084F44` | same bytes |
| Hit dispatcher | `8007FD44` | `800850B4` | `800810D8` | code shape |
| Damage routine (hit → AP) | `800718D0` | `800734A0` | `800730A4` | code shape |
| Object hit test (ACs as cylinders) | `8006A2B4` | `8006BE84` | `8006B334` | same bytes |
| Stage geometry hit test | `8006D1F8` | `8006EDC8` | `8006E388` | same bytes |
| 3D sound play | `8004B3E8` | `8004B8A8` | `8004B390` | code shape |
| 3D sound one-shot wrapper | `8004B4BC` | `8004B97C` | `8004B464` | same bytes |
| Glow ramp builder | `8005A370` | `8005C3C4` | `8005B350` | code shape |

## 3. Weapon effects (`weapon-effects.md`)

| What | VS 204 | Arena 205 | Missions 202 | Missions: how found |
|---|---|---|---|---|
| Gun fire (picks family A–E by model id) | `80078B8C` | `8007A7BC` | `8007A340` | same bytes |
| Gun fire: hook site for a range rule (MoA id-30 split shot) | `80078FE4` | `8007AC14` | `8007A784` | code shape |
| Family A bullet streak spawner (0–19) | `80082740` | `80087AEC` | `80083AA4` | same bytes |
| Family A update | `800801A4` | `80085550` | `80081508` | same bytes |
| Family A shot table (28 B, data) | `800889A0` | `8008DD10` | `8008D42C` | same bytes |
| Family B billboard spawner (20–39) | `80085170` | `8008A51C` | `800864D4` | same bytes |
| Family B update | `80084E20` | `8008A1CC` | `80086184` | same bytes |
| Family B table (40 B, data) | `8008A0F4` | `80090210` | `8008EB80` | same bytes |
| Family D energy streak spawner (60–69) | `80084BD4` | `80089F80` | `80085F38` | same bytes |
| Family D update | `8008488C` | `80089C38` | `80085BF0` | same bytes |
| Family D table (24 B, data) | `8008A004` | `80090120` | `8008EA90` | same bytes |
| Family E dispenser spawner (70+) | `800845BC` | `80089968` | `80085920` | same bytes |
| Family E update | `8008439C` | `80089748` | `80085700` | same bytes |
| Family E table (24 B, data) | `8008A0C4` | `800901E0` | `8008EB50` | same bytes |
| Cannon fire | `800796D4` | `8007B304` | `8007AE64` | same bytes |
| Cannon jump table (data, code pointers) | `800494B0` | `800498BC` | `80049894` | table entries |
| Cannon: one round of ammo per pull | `80079D60` | `8007B980` | `8007B4A4` | code shape |
| Weapon routine call (once per step) | `8007AD6C` | `8007C97C` | `8007C3E8` | code shape |
| Chain-gun tint constant (data) | `800890C4` | `8008E434` | `8008DB50` | same bytes |
| Chain-gun flash word (data) | `800890C8` | `8008E438` | `8008DB54` | same bytes |
| Chain-gun debris word (data) | `800890CC` | `8008E43C` | `8008DB58` | same bytes |
| Missile launcher table (8 B × 11, data) | `80088A9C` | `8008DE0C` | `8008D528` | same bytes |
| Missile flight table (40 B × 11, data) | `8008A888` | `800909A4` | `8008F314` | same bytes |
| Model-shot spin step | `80085440` | `8008A7EC` | `800867A4` | same bytes |
| Model-shot attack fed in | `80085614` | `8008A9C0` | `80086978` | code shape |
| Path cast against the stage | `800823A8` | `80087754` | `8008370C` | same bytes |
| Add a light to the area | `80053E8C` | `8005600C` | `80054F8C` | code shape |
| Explosion-model update (grows, lights, splash) | `80081E60` | `8008720C` | `800831C4` | same bytes |
| Splash damage | `8007FEC8` | `80085268` | `8008122C` | same bytes |
| Splash: object search | `8006A620` | `8006C1F0` | `8006B6A0` | code shape |
| Splash: object walker | `8006A3A0` | `8006BF70` | `8006B420` | code shape |
| Damage fall-off, start | `80080010` | `800853BC` | `80081374` | same bytes |
| Damage fall-off, end | `80080060` | `8008540C` | `800813C4` | same bytes |
| Timed shell: attack ÷ 8, impact ÷ 4 | `80080130` | `800854DC` | `80081494` | same bytes |
| Timed shell: own record copied | `800800C0` | `8008546C` | `80081424` | same bytes |
| Timed-shell spawner | `80082CBC` | `80088068` | `80084020` | same bytes |
| Spawner (attack fed in) | `800818E8` | `80086C94` | `80082C4C` | code shape |
| Spawner (attack fed in) | `8008125C` | `80086608` | `800825C0` | code shape |
| Spawner (attack fed in) | `800849E0` | `80089D8C` | `80085D44` | code shape |
| Timed-shell update | `8008169C` | `80086A48` | `80082A00` | same bytes |
| Timed-shell record (14 B, data) | `8008AA40` | `80090B5C` | `8008F4CC` | same bytes |
| Flare step (moves, lights, trail) | `80081454` | `80086800` | `800827B8` | same bytes |
| Chip spawner | `80083874` | `80088C20` | `80084BD8` | code shape |
| Flash-kind table (data) | `8008A850` | `8009096C` | `8008F2DC` | code shape |
| Light colour table (data) | `80089FF4` | `80090110` | `8008EA80` | same bytes |
| Hit-sound records (8 B, data) | `8008A814` | `80090930` | `8008F2A0` | same bytes |

## 4. Quad / caterpillar (`quad-caterpillar.md`)

| What | VS 204 | Arena 205 | Missions 202 | Missions: how found |
|---|---|---|---|---|
| Match-start scale-in | `8007AFD0` | `8007CBE0` | `8007C628` | two methods agree, `unverified` |
| Scale-in: body-frame read (picks biped / quad-cat init) | `8007B224` | `8007CE34` | `8007C858` | read by hand |
| Biped init | `8007D200` | `8007EE10` | `8007E768` | code shape |
| Quad / cat init | `8007F13C` | `80080D4C` | `80080658` | code shape |
| Biped pad decider (AC +0x54; also gets missile notices) | `8007CD10` | `8007E920` | `8007E2D0` | code shape |
| Quad / cat pad decider (AC +0x54) | `8007E8C0` | `800804D0` | `8007FE0C` | code shape |
| Quad / cat decider: reason 4 → 0x60 for cats | `8007E8D4` | `800804E4` | `8007FE20` | code shape |
| Biped per-step update (AC +0x58) | `8007D1E0` | `8007EDF0` | `8007E748` | two methods agree, `unverified` |
| Quad / cat per-step update (body tilt) | `8007EC7C` | `8008088C` | `8008019C` | same bytes |
| Body-tilt floor probes | `8007EBD8` | `800807E8` | `800800F8` | same bytes |
| Tilt probe points (data) | `80089108` | `8008E478` | `8008DB94` | same bytes |
| On-hit callback (AC +0x5C, shared) | `80079FE8` | `8007BC08` | `8007B714` | code shape |
| Body record table (72 × 20, data) | `80088B24` | `8008DE94` | `8008D5B0` | code shape |
| Drive stepper (states 1–8) | `8007D56C` | `8007F17C` | `8007EAC4` | same bytes |
| Drive handler | `8007D27C` | `8007EE8C` | `8007E7E4` | code shape |
| Quad crouch take-off velocity | `8007D8F8` | `8007F508` | `8007EE50` | code shape |
| State 0x40 (quad crouch) | `8007E0C0` | `8007FCD0` | `8007F618` | code shape |
| Blade during the crouch: cross-fade | `8007E13C` | `8007FD4C` | `8007D7C4` | code shape |
| Quad jump push-off sound | `8007E134` | `8007FD44` | `8007D7BC` | code shape |
| Soft landing 0x60 | `8007E328` | `8007FF38` | `8007F878` | code shape |
| Hard landing 0x61 | `8007E61C` | `8008022C` | `8007FB6C` | code shape |
| Hard-landing thud | `8007E6CC` | `800802DC` | `8007FC18` | two methods agree, `unverified` |
| Air-steer anim → drive state table (data, code pointers) | `8004A0A4` | `8004A4B0` | `8004A488` | table entries |
| Turn helper | `80075B8C` | `800777BC` | `800774C0` | code shape |
| Quad crouch root-motion handler | `80075D5C` | `8007798C` | `80077690` | two methods agree, `unverified` |
| Dust while driving | `80074818` | `80076418` | `80075FC8` | same bytes |
| Dust ring at the feet | `80074A2C` | `8007662C` | `800761DC` | same bytes |
| Floor test | `80070DA4` | `80072974` | `80072588` | same bytes |
| Ledge check (floor 50 below) | `80071524` | `800730F4` | `80072D08` | code shape |
| Turn on the spot set-up (animation 21) | `80072BC8` | `800747D0` | `80074354` | same bytes |
| Turn on the spot handler (class 2) | `800761B8` | `80077DE8` | `80077AEC` | code shape |
| Turn on the spot handler (class 3) | `800762BC` | `80077EEC` | `80077AEC` | code shape |
| Turn-on-the-spot loop sound | `80076290` | `80077EC0` | `80077BC4` | read by hand |
| Turn-on-the-spot sound stop | `8007634C` | `80077F7C` | `80077C78` | code shape |
| Rise / air / gravity (shared) | `80077950` | `80079580` | `800791BC` | code shape |
| Quad crouch (animation 22) | `80072FE8` | `80074BF0` | `80074774` | same bytes |
| Cannon-stance check (body frame) | `8007AC68` | `8007C878` | `8007C2E4` | same bytes |
| Cannon-stance check 2 (body frame) | `8007ADB0` | `8007C9C0` | `8007C420` | read by hand |
| Gun fire: alternate arm pose (frame 0 only) | `80079E94` | `8007BAB4` | `8007B5C8` | read by hand |
| Energy refill: body-frame rule | `8007A98C` | `8007C59C` | `8007C04C` | same bytes |
| Stun setter | `80073E6C` | `80075A64` | `800755E8` | same bytes |
| Knock-back setter | `80073EBC` | `80075AB4` | `80075638` | same bytes |
| Stun countdown handler | `80077C70` | `800798A0` | `800794C4` | same bytes |

## 5. Run-time records (RAM only, no disc copy)

| What | VS | Arena | Missions | Status |
|---|---|---|---|---|
| AC objects (368 B) | `0x801D80E0` / `0x801D8250` | `0x801D1D20` / `0x801D1E90` | `0x801E2DE0` (player) | code (`ram-map.toml` rows; missions range above) |
| AC area used by the quad live test (`quad-caterpillar.md` test 52) | `0x801D8030` | `0x801D1C70` | `0x801DFC60` | `engine_xlate.py` votes 8 (arena) / 3 (missions): missions `unverified` |
| Object pool (256 × 224 B) | `0x801DA47C` | `0x801DBAF4` | `0x801E657C` | code (`ram-map.toml`); missions 5 votes, `unverified` |

## 6. What this means for hooks and patches

- A **code** change to the blade, a weapon effect or quad / cat movement is one change written three times
  (five with link and replay). Arena copies are byte-for-byte; the missions copy needs its own reading where the
  routine touches the player block (it uses `0x800424E8 + offset` instead of the pointer at `0x8003BD00`).
- A **data** change (shot tables, the blast table, missile tables, body records, tilt probes) must be made in each
  module's own copy. Same layout in all three (checked by the byte matches above).
- Jump tables: air handler `0x80049BCC` (arena `0x80049FD8`, missions `0x80049FB0`), cannon cases `0x800494B0`
  (arena `0x800498BC`, missions `0x80049894`), air-steer table `0x8004A0A4` (arena `0x8004A4B0`, missions
  `0x8004A488`). Changing a case means changing the entry in each copy.

## 7. Corrections found on the way

- `quad-caterpillar.md` §6 calls `0x8004A0A4` a table of "anim → drive state" numbers. On the disc it holds
  **code addresses** (12 entries, e.g. `0x8007E38C`): it is a jump table whose cases set those states.
  The doc's state list is still what the cases do (not re-read here).
- `blade.md` §12 row 5 names `0x8007E698` / `0x8007E540` as the booster sound / flame routines. Those are the
  **MoA** addresses; on PP they are `0x800765A4` / `0x8007644C` (§2 of the same doc). Fixed in `blade.md`.
- `feel-diff.md` §4.5 table "Drop all locks: same" — not quite: see `battle-system.md` (PP leaves the slot flags).
  No effect found. Fixed there.
