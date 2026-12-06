# Mapping — the manual-aim reticle (rocket "aiming guide") (2026-12-01)

Owner request 2026-12-01: how the rockets' manual aiming reticle works, and which other weapons use it.

**Static read only** (nothing run). Disc tags: **PP** = Project Phantasma USA (SLUS-00670), **MoA** = Master of
Arena USA disc 1 (SLUS-01030). PP VS engine = FDAT 204 (loads at `0x800490D0`, disc file offset = address −
`0x800490D0`); PP menu module = FDAT 201 (same base). MoA VS engine = FDAT 209 (base `0x80050DD8`), MoA menu =
FDAT 206. `code` = read from instructions, `data` = read from the disc tables, `?` = a guess or needs a live check.
A **step** = one game tick (22 a second). Angles: 4096 = a full turn.

Builds on: `parts-tables.md` / `stat-block.md` (sight flags byte), `weapon-effects.md` (rocket shots),
`battle-system.md` (lock records), ACR's `docs/research/gen1-hud.md` (sight colours, MoA).

## In plain words

- Rockets (and a few other weapons) have **no lock-on at all**. Instead of the lock box the HUD draws an
  **aiming guide**: **three short dark-red dashes** floating in front of your AC, that **march outward**
  away from you in a loop. They show the line your shot will fly along.
- That line is simply **straight ahead of the AC, tilted up or down by the look buttons (the view tilt)**.
  So you aim rockets by **turning your whole AC** and **looking up / down**. The game never helps: every step
  the rocket code wipes any lock and points the weapon straight ahead.
- The rocket leaves along the **weapon's barrel**, which the animation also points along the facing + view
  tilt. So guide, barrel and shot line all agree.
- The same guide (sight bit 1) also appears on the **energy back cannons and some weapon arms**, but there it
  sits **together with the normal lock box**, and when a target is in the box the dashes **bend toward the
  target** instead of running straight ahead.
- Missiles never get the guide (they have their own lock cursor).

## 1. Where the switch is: the sight flags byte (`data`)

Weapon detail record +0x05 (24-byte records; PP hand `0x800B9D5C`, back `0x800B9F54`, weapon arms `0x800B9BDC`
in FDAT 201; MoA see `parts-tables.md`). Compiled into the weapon slot as **slot +0x0C** (`stat-block.md`).

| Bit | Meaning | Who reads it |
|---|---|---|
| 0 (1) | draw the **lock box** | HUD sight `0x8004FC6C` (PP) |
| 1 (2) | draw the **aiming guide** (the dashes) | HUD sight `0x8004FC6C` (PP) |
| 2 (4) | **fire straight ahead, no lock**: skip the lock routine every step | gun fire routine `0x80078CBC` (PP); per-view HUD `0x8005F058` (no lock marker) |
| 0x80 | SP-M/AUTO on missiles (unrelated) | `stat-block.md` |

So "manual aim" = **6** (guide + straight). Byte value 0 = no sight at all (dispensers, radars).

## 2. Every weapon that uses it (`data`, from `tools/mapping/sight_flags.py`)

### Manual aim — guide only, no lock (sight 6, lock class 4 = none)

| Weapon | Type text | PP | MoA | Detail record PP (file offset in FDAT 201) |
|---|---|---|---|---|
| WR-S50 | SMALL ROCKET | ✔ | ✔ | `0x800BA0EC` (+0x7101C) |
| WR-S100 | SMALL ROCKET | ✔ | ✔ | `0x800BA104` (+0x71034) |
| WR-M50 | ROCKET | ✔ | ✔ | `0x800BA11C` (+0x7104C) |
| WR-M70 | ROCKET | ✔ | ✔ | `0x800BA134` (+0x71064) |
| WR-L24 | LARGE ROCKET | ✔ | ✔ | `0x800BA14C` (+0x7107C) |
| WG-FG99 | FLAMETHROWER (hand) | ✔ | ✔ | `0x800B9E34` (+0x70D64) |
| WR-RS7 | SPECIAL ROCKET (lock jammer) | — | ✔ | MoA `0x800D23FC` (FDAT 206 +0x81624) |
| WRR-10 | MINE DISPENSER | — | ✔ | MoA `0x800D2414` (FDAT 206 +0x8163C) |

So the answer to "which weapons also use it": **all five rockets, the WG-FG99 flamethrower, and on MoA also
WR-RS7 and the WRR-10 mine dispenser.** MoA's other new hand flamer, WG-FGI-00 (FLAME SHELL), is a normal lock
weapon (sight 1).

### Guide on top of the lock box (sight 3)

| Weapon | Kind | PP | MoA |
|---|---|---|---|
| WC-GN230 (grenade launcher), WC-XP4000, WC-XC8000, WC-01QL, WC-IR24 | back cannons | ✔ | ✔ |
| AW-RF105, AW-RF120 (weapon-arm rockets / bazookas), AW-XC5500, AW-XC65 | weapon arms | ✔ | ✔ |
| WX-ED2, WX-C/4 | back (MoA extras) | — | ✔ |
| AW-R/4 | weapon arms | — | ✔ |

These lock on normally; the dashes are an extra line showing where the shot goes (see §4b).

### No sight at all (sight 0)

WM-X5-AA, WM-X10 (dispensers; PP and MoA), MoA's WM-X15-EX, and the radars / M118-TD. Everything else is
sight 1 (lock box only).

PP and MoA agree on every weapon they share (same sight byte). Unrelated differences the table showed: MoA moved
WG-B2120, WG-B2180, WG-PB26 and WG-RFM118 to lock class 2 (PP: 3, 3, 0, 0).

## 3. What the fire code does with a straight weapon (PP `code`)

The gun / cannon routine `0x80078B8C` runs **every step** for the selected gun-kind weapon (dispatch
`0x8007AD4C` by slot +0 kind). Rockets are gun kind (slot +0 = 0).

1. `0x80078CBC`: if **slot +0x0C bit 2** is set it **skips the gun lock** (`0x80077E84`) and instead:
   - AC +0x76 (aim pitch) = player block **+0x220 (view tilt)**, AC +0x78 = AC +0x7A = 0 (no left / right aim);
   - player block **+0x84 = 0**: the first lock record's target is **wiped every step**.
   So a straight weapon can never hold a lock, and the arms / back unit are posed only by the view tilt
   (aim tables, `animation-fields.md`).
2. Fire (cooldown AC +0x3F, post-shot hold AC +0x65 = 255, trigger, ammo slot +0x10): because the lock
   record has no target, the **unlocked path** is taken (`0x80078EA0`): `0x80070B7C(ac, a, b, 2, side, side+1)`
   gives two points on the **weapon's barrel joints**, and the shot direction is b − a (normalised by
   `0x800154D8`). For model ids 40–59 (rockets, bazookas: family C, `weapon-effects.md` §2) the shot is spawned
   by `0x800858EC` along that line.
3. A locked gun (not straight) goes the other way (`0x80078E44`): direction from the lock record's angles
   (+0x18 pitch off the tilt, +0x1A yaw off the facing).

So a rocket flies **along its barrel**, and the barrel points along **facing + view tilt** plus whatever the
current animation does (walking sway, recoil) `?` (how far the sway moves the barrel is not measured).

**The view tilt** (player block +0x220, `0x8007551C`, each step; `code`): the two look buttons (masks at player
block +0x2AC and +0x2A8, one each way) push a rate +0x222 by ±8 a step, up to ±48; let go, the rate falls back by 16 a
step. Tilt += rate, clamped to **±768** (about ±67°). Both buttons together: tilt and rate back to 0, and the
buttons are ignored for 10 steps (+0x224) unless they change. `0x80087314` (called for both players from a set-up routine) turns the tilt back toward level `?`.

## 4. How the HUD draws it (PP `0x8004FC6C`, `code`)

Called once per view by the per-view HUD `0x8005EF80` with the weapon slot and, for guns and cannons only, the
player block's first lock record (`pb + 0x84`); **missiles pass none**, so they never get the guide. The routine
returns at once when slot +0x0C = 0.

Set-up: a matrix that turns by the AC's facing (AC +0x12) and the view tilt (+0x220), placed at the AC's
position (AC +0x08…), through the camera (`0x801A11E4`). Bit 0 then draws the lock box (8 points 16,384 ahead,
one opaque line set, colour `0x80087608`).

**Bit 1, the guide** (`0x8004FE90`…`0x8005007C`):

- **Step counter**: n = (camera record +0x34 & 3) + 1, so **1, 2, 3, 4, 1, …**. The camera record is player
  block +0x3A4; +0x34 is raised by 1 at the end of the chase camera update `0x8007F704` (`0x8007FCDC`), once a
  step `?` (camera per step, not per drawn frame).
- **Direction d** (a unit vector, length 4,096):
  - lock record target set (cannons / weapon arms with a target in the sight): pitch = −(record +0x18) −
    tilt, yaw = record +0x1A, in a frame turned by the **facing only** (`0x8004FED0`): the dashes point at
    the target;
  - no target (always for straight weapons, §3): d = straight ahead (0, 0, 4,096) in the **facing + tilt**
    frame.
- **Dashes**: start = d × n ÷ 4 **+ 1,024 straight ahead in the frame**; each dash runs **150 either side**
  (x − 150 to x + 150: across, level); **3 dashes**, each next one d ÷ 2 = **2,048 further** along d.
  So with no target the dashes sit **1,024 + 1,024·n + 2,048·k** ahead (k = 0, 1, 2):

  | n | dash centres (units ahead) |
  |---|---|
  | 1 | 2,048 · 4,096 · 6,144 |
  | 2 | 3,072 · 5,120 · 7,168 |
  | 3 | 4,096 · 6,144 · 8,192 |
  | 4 | 5,120 · 7,168 · 9,216 |

  They creep out 1,024 a step and jump back every 4 steps: the "marching" look (about 5½ loops a second).
- **Drawing**: each dash is one 2-point line (`0x8005DE6C`, count 1) in colour **`0x80087610` = (80, 10, 10)**
  (dark red; colour 12 of the table at `0x800875E0`, `gen1-hud.md`), **semi-transparent, additive**
  (blend mode 1: screen + colour). So on screen it is a faint red glow, brighter on dark backgrounds.
- Same height as the lock box: both come from the AC's position point, not the muzzle.

### 4b. With the lock box (sight 3)

For the energy cannons and weapon arms the lock routine runs normally, so while the target is in the sight the
first lock record holds it and the dashes **aim at the target** (its middle, as the sight sweep sees it), starting
1,024 along the level facing. Out of the sight they run straight ahead like a rocket's. The dashes follow the
target's direction, **not** the lead point the gun actually fires at.

## 5. MoA vs PP

Same design. MoA's sight routine `0x800576E0` has the same guide code (camera +0x34 via player block +0x39C, ±150,
+1,024, 3 dashes) and the same colour (table `0x8008FDC8` colour 12, `0x8008FDF8`). MoA's fire routine
(`0x80080DF4`, `parts-tables.md`) uses the same bit 2 rule.

Side finding (`code`, **needs a look in game**): **PP draws the lock box always in colour 10** (`0x80087608`,
(160, 80, 50)), while **MoA picks colour 9 (green) or 10 by whether the target is locked** (lock record +0x16
bit 3; MoA `0x800578DC`). ACR follows MoA (green → red when locked).

All five PP engine modules carry the same guide code (the `x ± 150` dash at FDAT 202 `0x8004FDE8`, 203
`0x80050D98`, 204 `0x8004FFCC`, 205 `0x80050E68`, 206 `0x80050530`): missions, arena and replays draw it too.

## 6. For Armored-CoreR (engine-neutral)

1. Weapons with sight bit 1 get the guide; bit 2 = never lock, aim = view tilt only, fire along the facing + tilt.
2. Each step n = (tick & 3) + 1. Three dashes, ±150 across (level), at 1,024 + 1,024·n + 2,048·k along d.
3. d = facing + tilt; or, for a non-straight weapon whose target is in the lock box, toward the target's middle
   (then the 1,024 start offset is along the level facing).
4. Colour (80, 10, 10), additive; same origin as the lock box. Not for missiles; hidden when the weapon is stowed.
Done in ACR 2026-12-01 (`acr_gen1_aim_guide`).

## 7. Live checks still open

1. **Look**: rockets selected in VS, stand still: three faint red dashes straight ahead, marching outward; hold
   look up: they tilt up with the view.
2. Cannon (WC-XP4000) with a target in the box: the dashes bend toward it.
3. Is +0x34 counted per step or per drawn frame? (Count the loop: 4 steps ≈ 0.18 s.)
4. PP lock box colour: does it stay one colour (orange-red) when a lock is made, unlike MoA?
5. Rocket vs guide while walking: does the walk sway move the shot off the dashes?
