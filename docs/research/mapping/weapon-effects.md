# Weapon effects: model shots, dispensers, mines, the split shot, debris, hit lighting and hit sounds

Mapping topic asked for on 2026-11-28 (for ACG1PLUS and for Armored-CoreR). **Static read only**: Project
Phantasma USA (SLUS-00670) VS engine **FDAT 204** (loads at `0x800490D0`, so disc offset = address −
`0x800490D0`) and menu module FDAT 201; Master of Arena USA (SLUS-01030) VS engine FDAT 209 (`0x80050DD8`) for the
MoA-only weapons. Nothing run yet; live checks are tests 62–65 in `ROUND1.md`. `?` = a guess.
The older MoA write-up is `../weapon-map.md`; everything here was re-read on PP, and where PP and MoA
agree byte for byte it says so. The table in §10 is made by `tools/mapping/weapon_fx.py` from the player's own
disc files.

Units: a **step** = one game tick (about 22 a second). Angles 4096 = 360°.

## In plain words

- Phantasma has **5 gun shot families** (bullet streak, billboard, 3D model, energy streak, dispenser), not 4 as
  `battle-system.md` says; MoA added a 6th (the mine). All the effect tables PP has are **byte-identical to MoA's**
  for the weapons both games share.
- **3D-model shots** (snipers, bazookas, rockets, grenades, weapon-arm cannons) work out where they will hit the
  stage *the moment they are fired*, then fly there. On the way they can light the ground under them; on impact
  they flash, throw chips off whatever they hit, and the big ones leave a **growing fireball model that does
  splash damage**.
- **Timed shells** (WC-GN230, WC-IR24) are in Phantasma too (the routine-matching tool missed them): they burst near
  the locked target with the big explosion sound and three quick fireballs.
- **Dispenser bombs** fall faster and faster and burst on the first thing they touch. **Mines (WRR-10), the plasma
  dispenser (WM-X15-EX) and WG-HG770's split shot are Master of Arena only**: Phantasma has neither the data nor
  the code, so importing those weapons needs our own code hooks (§5–§6).
- Every hit's look, light colour and sound come from one packed number per weapon (the flash word, §8–§9); the
  chips from a second one (the debris word, §7).

## 1. Shot families on PP

Arena (FDAT 205) and missions (FDAT 202) addresses for every address in this doc: `engine-copies.md`.

Gun fire `0x80078B8C` (FDAT 204 + `0x2FABC`) picks the family by the weapon's model id (weapon detail +1):

| Model id | Family | Spawner / update | Table (record) | Disc (FDAT 204 +) | Flash / debris word at |
|---|---|---|---|---|---|
| 0–19 | A bullet streak | `0x80082740` / `0x800801A4` | `0x800889A0` (28 B) | `0x3F8D0` | +0 / +4 |
| 20–39 | B billboard | `0x80085170` / `0x80084E20` | `0x8008A0F4` (40 B) | `0x41024` | +0x20 / +0x24 |
| 40–59 | C 3D model | `0x800858EC` / `0x80085460` | `0x8008A394` (36 B) | `0x412C4` | +0x1C / +0x20 |
| 60–69 | D energy streak | `0x80084BD4` / `0x8008488C` | `0x8008A004` (24 B) | `0x40F34` | +0x10 / +0x14 |
| 70+ | E dispenser | `0x800845BC` / `0x8008439C` | `0x8008A0C4` (24 B) | `0x40FF4` | +0x10 / +0x14 |

MoA has the same five plus **F mine (90+)**, and checks **id 30** (WG-HG770) for the split shot; PP's fire routine
has neither (it keeps the id 8 WA-Finger 5-shot rule). PP's B table has 4 empty records (#10–#13, zeros) right
where MoA keeps HG770's two records, so the data has room; the code does not.

Cannons (`0x800796D4`, jump table `0x800494B0` = FDAT 204 + `0x3E0`), same cases as MoA: 0 chain gun (streak with
constants at `0x800890C4`: tint `fa3200`, flash `0x800890C8`, debris `0x800890CC`), 1 B #6, 2 B #7, **3 timed
shell model 49**, 4 B #5, 5 D #1, 6 C #3, **7 timed shell model 56**.

Missiles: launcher table `0x80088A9C` (FDAT 204 + `0x3F9CC`, models 0–10; MoA adds 11), flight table
`0x8008A888` (+ `0x417B8`, 40 B per kind): flash word +0x20, debris word +0x24.

## 2. 3D-model shots (family C)

Used on PP by WG-RF/5, WG-RF/P (C #4, #5), WG-B2120, WR-M50, WR-M70 (#1), WG-B2180, WR-L24 (#2), WR-S50,
WR-S100, AW-RF105, AW-RF120 (#0), AW-XC5500 and WC-01QL (#3), WG-PB26 (#8), AW-DC/2 (#9). Records 0–9 are
byte-identical to MoA's; MoA adds #10 (AW-R/4), #12 (WX-ED2), #13 (WX-C/4) and uses #0 for WG-FGI-00.

**Record (36 bytes, `0x8008A394` + 36 × (model − 40))**

| Off | Size | Meaning |
|---|---|---|
| +0x00 | s16 | speed (units a step) |
| +0x02 | s16 | scale, rigid-model shots only (#6, #7 on PP; none in use) |
| +0x06 | s16 | **model number** drawn (48 sniper slug, 49 grenade, 53 small rocket, 54 rocket / bazooka, 56 plasma ball) |
| +0x08 | u8 | fire sound id (played at the muzzle, volume 100) |
| +0x0A | u8 | extra impact flashes (silent, no light) |
| +0x0B | u8 | their random spread |
| +0x0C | u32 | **light in flight**: strength (0 = none). 1000 for rockets and bazookas, 600 for #3 |
| +0x10 | 3 × u8 | light colour in flight (`646464` grey-white; `80f080` green for #3) |
| +0x13, +0x19–0x1B | u8 | exhaust puff (smoke sprite 293, or 295 for #6) `?` |
| +0x17 | u8 | **explosion model** index on impact (255 = none, §2b) |
| +0x18 | u8 | if no explosion model: white flare (sprite 35) of size × 64 (0 = none) |
| +0x1C | u32 | flash word (§8) |
| +0x20 | u32 | debris word (§7) |

**Firing** (`0x800858EC`): the shot is a posed model (pool draw kind 0) that spins slowly (`0x80085440` on +0xCC…).
Velocity = direction × speed. Then **`0x800823A8` casts the whole path ahead against the stage** (`0x8006D1F8`,
in two halves when the range is ≥ 15,001): if it meets a polygon, the shot's **life = steps to that point** and
its end state (+0x2E) = **1**, or **2** when that polygon has flag bit 0 set (a special surface, likely water `?`);
the polygon's object goes to +0x38. No hit: life = range ÷ speed, end state 0.

**Each step** (`0x80085460`), while life > 0:
1. Sweep this step's move against units and objects (`0x8006A2B4`). A unit hit → chips (debris word) and damage
   (`0x8007FD44`), then the end effects below.
2. Otherwise move, and if +0x0C ≠ 0 **add a light to the area** (`0x80053E8C`, the same per-area light list the
   flashes use) and an exhaust puff.

**At the end** (life runs out on the pre-cast wall / floor, or after a unit hit):
- state 2 (special surface): a blast ring (pool kind 5, `0x800834BC`) with the stage's own sound **65** (a
  map-bank sound, so it differs per stage), size from the flash word;
- state 1: the **explosion model** if +0x17 ≠ 255, else the white flare; then the impact flash (`0x80083234` →
  `0x80083088`, §8) plus the extra silent ones; then chips and damage on the stage object at +0x38 (breakable
  stage parts).
- Life 0 with state 0 (flew its full range into nothing): it just disappears.

### 2b. Explosion models (`0x8008AA50`, FDAT 204 + `0x41980`, 48 bytes, 19 records; byte-identical to MoA 0–18)

Spawner `0x80083F88(owner, &pos, &hit record, index, damage flag)` makes a **rigid model** (pool kind 4), update
`0x80081E60`. Each step its scale grows (+0x02 start, +0x04 growth a step, +0x06 change of growth), its colour
fades (+0x22 start, +0x26 per step), it **lights the area** (strength +0x14, rising by +0x16, that rate changing by
+0x18; colour blends from +0x1A to +0x1E over its life unless +0x1D = 255 → no light), and it trails a flare
sprite (+0x2C: 36 orange, 37 blue). With the damage flag it **does splash damage** (`0x8007FEC8`): radius = scale
÷ 4 (+0x08…+0x10 more blast values `?`), each unit at most once (mask at pool +0x20).

| # | Model | Life | Scale: start, growth, growth change | Light | Used by |
|---|---|---|---|---|---|
| 0 | 50 | 15 | 100, +512, −26 a step | 2000, `fffadc` → `f0b400` | WG-PB26, AW-DC/2, timed shells |
| 4 | 50 | 5 | 100, +300, −40 | 1000 | MoA WX-C/4 |
| 5 | 50 | 10 | 100, +400, −40 | 1500 | WG-B2180, WR-L24, AW-XC5500, WC-01QL |
| 10 | 50 | 5 | 100, +300, −40 | none | MoA WM-X15-EX |
| 17 | 61 | 10 | 100, +400, −40 | 1500, `c8fafa` → `20c0f0` (blue) | no weapon `?` |
| 19 (MoA only) | 50 | 5 | 100, +500, −50 | none | MoA WRR-10 mine |

(Records 1–3, 6–9, 11–16 and 18 are size and colour variants of these; none is used by a PP weapon.)

### 2c. Splash damage: the blast radius (read 2026-11-28, for Armored-CoreR)

Static read of PP FDAT 204 plus the EXE (`SLUS_006.70`), from the owner's disc files. `code` unless marked `?`.

**Where.** Explosion-model update `0x80081E60` → splash `0x8007FEC8` (its only caller) → object query
`0x8006A620` / walker `0x8006A3A0` → per-object test EXE `0x80013130`; distance by EXE `0x80029760`
(GTE square root, `SquareRoot0`).

**The ring, every step.** Each step the update grows the model (`+0xC4` scale += growth `+0x24`; growth +=
record `+0x06`) and, while the damage flag (`+0x18`, set by the spawner's last argument) is on, calls the splash
with **inner radius = last step's scale ÷ 4** and **outer radius = this step's scale ÷ 4** (`sra 2` on both; the
first step's inner radius is 0, `+0x2A` starts at 0). So the blast is a **growing shell**: an object is caught on
the step the shell passes over it. Each object is hit **at most once per blast** (bit mask kept at `+0x20`). The
walker skips one object, the blast's `+0x08` (`0x8006A620` stores it); the model-shot, dispenser and other callers
pass **0** there, so **no one is exempt: the shooter can be caught in its own blast** (owner, from play,
2026-11-28; an earlier version of this section said the reverse). **Exception: blade waves** never hurt their own
AC (owner, from play); where the code spares it is not traced yet.

**What is measured.** The test (`0x80013130`) is a **sphere around the blast point** against **one point of the
target: its middle** (`x`, `y − height ÷ 2` with height at object `+0x6C`, `z`): a cube reject by the outer
radius, then (dx/2)² + (dy/2)² + (dz/2)² against (outer/2)² and (inner/2)². No cylinder and no target radius: an
AC counts as inside once its middle is.

**Damage falls off linearly** (`0x80080010`…`0x80080060`): with `d` = the distance (in halves, from the
square root of the test's value) and `R` = record `+0x08` ÷ 4,
factor = 4,096 − d × 4,096 ÷ R; attack and impact are each × factor ÷ 4,096. In world units the factor reaches
0 at **record +0x08 ÷ 2**, far beyond the shell, so the falloff is mild. Each object caught also gets the
record's flash (`+0x0C`) and debris (`+0x10`) at its middle, then the normal hit dispatcher `0x8007FD44`.

**Attack fed in.** Model shots (`0x80085614`), the `0x800818E8` / `0x8008125C` / `0x800849E0` spawners: the
shot's hit record with **attack ÷ 8 and impact ÷ 4** (`srl 3`, `srl 2`). Timed shells (`0x80080130` →
`0x800800C0`): the shell's own record copied unchanged (no shift seen in the spawner `0x80082CBC`): **full
attack** `?` (worth a live check), and only the burst's first fireball has the damage flag.

| Explosion | Life | Scale: start, growth, change | Outer radius by step (world units) | Final radius | +0x08 | Damage at the final edge |
|---|---|---|---|---|---|---|
| **#0** (WG-PB26, AW-DC/2, timed shells) | 15 | 100, +512, −26 | 153, … 867 (step 7) … **1,262** | **1,262** | 9,000 | **≈ 72 %** |
| **#5** (WG-B2180, WR-L24, AW-XC5500, WC-01QL) | 10 | 100, +400, −40 | 125, … 475 (step 5) … **575** | **575** | 4,600 | **≈ 75 %** |

(Radius after step n = (100 + Σₖ₌₀ⁿ (growth + k × change)) ÷ 4. Edge damage = 1 − (r ÷ 2) ÷ (+0x08 ÷ 4).)

**In plain words.** A big blast (#0) reaches about 1,260 units over 15 steps (≈ 0.7 s), a medium one (#5) about
575 over 10 steps (≈ 0.45 s); an AC whose middle is inside takes one hit of ⅛ of the shot's attack (¼ of its
impact), from 100 % at the centre down to about three quarters at the edge; the shooter can be caught in its
own blast (blade waves excepted). A shot that hits an AC directly also catches it in its blast (the mask starts empty).

Open: the timed-shell full-attack reading (`?`); the arena engine (FDAT 205) copy (same code expected).

## 3. Timed shells (cannon cases 3 and 7: WC-GN230, WC-IR24) — on PP too

Spawner **`0x80082CBC`** (the tool listed MoA's `0x8008B1C0` as "MoA only"; PP's copy is here), update
`0x8008169C`, record `0x8008AA40` (FDAT 204 + `0x41970`, 14 bytes, one record): +0 20 and +2 40 (gravity and hit
size `?`), +4 light strength 1600, +6 / +7 / +8 burst count 3, explosion model 0, every 3 steps, +9 light colour
`fac896`.
- Fired at the cannon's speed with the shot model 49 (grenade, fire sound 0) or 56 (laser cannon, sound 53).
- **Owner note (2026-11-28): in play WC-IR24 is a three-barrel cannon that fires 3 projectiles per shot, WC-GN230 a
  single barrel firing one grenade; the two are balanced against each other.** The code read so far does not show
  where IR24's three come from: the weapon routine runs once per step (`0x8007AD6C`), each pull spawns **one** shell
  and takes **one** round of ammo (slot +0x10) in both PP (`0x80079D60`) and MoA (`0x800821A4`), and cases 3 and 7
  differ only in model (49 / 56), fire sound and the detail stats. Leads: model 56 may itself be three shells in one
  mesh `?`, or the three come from code outside the cannon routine not found yet. Test 63 checks it.
  **Owner follow-up (same day): damage and explosion feel like one unit with no spread, so the "3 shots" is most
  likely the weapon's three-barrel look (and/or a three-shell model 56), not three projectiles.** Working rule: IR24 =
  one shell, like GN230; the balance comes from the stats (speed, attack, reload, ammo) and look.
- **Fuse** = the flight time to the lock target's lead point (`0x80015C18`) when locked, else range ÷ speed.
- Each step it moves (`0x80081454`), lights the area warm-white and trails a flare (sprite 35, size 500).
- When it touches something **or the fuse runs out**: sound **7** (the big explosion) at volume 127 and it turns
  into a burst (`0x80080130` → `0x800800C0`): **3 fireball models (explosion #0), 3 steps apart; the first one
  does the splash damage**. So these weapons damage by blast, with no flash word and no chips of their own.

## 4. Dispensers (family E: WM-X5-AA, WM-X10)

Record (24 bytes on PP, 28 on MoA): +0 drop speed 70, +4 life 100 steps, +6 fire sound 4 (once per volley,
volume 90), +8 **bombs per volley** (8 / 16), +0x0A yaw spread mask (511), +0x0C yaw offset, +0x10 flash word,
+0x14 debris word. Detail +2 bit 2 makes the fire routine use the fixed-direction path (no lock).
- Each bomb leaves along the AC's facing with a random yaw, plus **a quarter of the firing AC's own motion**.
- Drawn as a **white round glow (sprite 282, size 56)**, a billboard; PP fixes the picture in code, MoA reads a
  tint from the record (+14…+16: `808080` normal, `404080` for X15-EX).
- Each step its fall speed grows by 8, up to 500; it sweeps units (`0x8006A2B4`) and casts its step against the
  stage. **The first touch ends it**: chips + damage to what it touched, then the flash (normal surface) or the
  blast ring + sound 65 (special surface). Life runs out → it disappears.
- **MoA's WM-X15-EX** (E #2, MoA only): speed 120, 4 bombs, spread 255, blue-violet tint, and record +17 = 10 →
  on impact also the **explosion model #10 with splash damage** before the flash. PP's E #2 slot holds other,
  unused numbers.

## 5. Mines (MoA only: WRR-10, family F, model id 90)

Not in Phantasma at all. MoA FDAT 209: fire routine `0x80081248` (plays sound 53, volume 100), spawner
`0x8008D38C`, update `0x8008D0A4`, record `0x800928E4` (FDAT 209 + `0x41B0C`, 22 bytes):

| Off | Value | Meaning |
|---|---|---|
| +0 | 200 | launch speed, along the aim |
| +2 | −20 | speed change a step (it slides to a stop after about 10 steps, ≈ 1,100 units) |
| +4 | 100 | **trigger radius** ÷ 4 (≈ 400 units) |
| +6 | 5 | bob height (the mine floats up and down by ±5) |
| +8 | 19 | explosion model (MoA explosion #19, FDAT 209 + `0x428E4`) |
| +10 | 200 | **fuse**: life in steps (≈ 9 s) |
| +12 | 10 | arming delay in steps (no proximity trigger before) |
| +14… | 0x500 ×3 | model scale `?` |

Drawn as rigid model 63 (pool kind 4). It explodes when: it touches the stage, **touches a unit other than its
owner**, **any AC (owner included) comes within the trigger radius** once armed, or the fuse runs out. The
explosion: sound **6** at 127 + explosion #19 **with splash damage** (no flash word, no chips).

**To import on PP**: a recomp hook in the gun fire for model ids ≥ 90 calling our own mine code (spawner +
update written fresh from this description), the 22-byte record and explosion #19 kept in our own data (PP's
explosion table has no room past 18), and model 63 served from our pack if PP's model set lacks it `?`.

## 6. WG-HG770's split shot (MoA only)

MoA fire `0x80081398`: for model id 30 the B shot gets **¼ of the weapon's range**. MoA B update `0x8008DCFC`:
when a **B #10** shot's life runs out in mid-air (no pre-cast stage hit), it spawns **B #11** at that point, same
direction, range = 3 × that quarter (so the whole trip is the full range), owner and hit record copied.
- B #10 (FDAT 209 + `0x41D38`): speed 720, no spread, size 80, sprite 36 (orange flare), fire sound 4, 1 pellet.
- B #11: speed **512**, spread mask **511** (≈ ±22°), size 80, sprite 36, sound id 0 (`?` heard at the split),
  **3 pellets** — so the round splits into three slower, spreading shots.
- Flash: #10 spark spray 200, #11 spark spray 150, both no light, hit sound id 6 at 50; debris 6 chips.
- If the first stage hits a unit or wall before the split, it just hits (no split).

**To import on PP**: put B #10 / #11 into PP's empty B records 10 and 11 (`0x8008A0F4` + 400, FDAT 204 +
`0x411B4`), plus two hooks: range ÷ 4 for id 30 in the gun fire (`0x80078FE4`), and the respawn at life end in
the B update (`0x80084E20`). The hit record and pellet loop already exist in PP's B spawner.

## 7. Debris chips (debris word)

`0x80083BE0(target, &point, spread, life, count, flag)`, spawner `0x80083874` (pool kind 3: textured
triangles). Word: bits 0–9 spread, 10–17 life, 18–22 **count** (≤ 31; the routine caps at 64). Only ACs
(`0x801D80E0…`) and stage objects shed chips; an AC with +0x32 bit 0 set sheds none. Each chip is a **random
triangle of the target's own model** (so it has the target's paint), starts at the hit point, flies off with a
random push (sideways ±25, up −35…+15 `?`) and spin, and lives *life* to 1.25 × *life* steps. Counts: 2 (WA-Finger,
FG99), 4–8 (guns, rockets), 10 (missiles), 12 (B2180, L24), 16 (bombs), **31 (AW-XC65)**.

## 8. Hit lighting (flash word, plus the lights in flight)

**Flash word** (`0x80083088`, same as MoA): bits 0–2 flash kind (7 = none; table `0x8008A850`, FDAT 204 +
`0x41780`: 0 fireball, 1 hot glow, 2 spark spray, 3 flames, 4 blue, 5 magenta, 6 orange flare), 3–4 frame rate,
5–9 length, **10–12 light colour** (table `0x80089FF4`, + `0x40F24`: 0 orange `ff8250`, 1 yellow-green `e6ff64`,
2 blue `4080f0`, 3 green `40f0a0`, 7 none), 13–16 delay, 17–26 size, **27–31 hit sound** (§9). The light goes into
the per-area light list `0x80053E8C` with strength following the flash's size curve.

Other light sources found here: 3D-model shots in flight (§2, C +0x0C / +0x10), explosion models (§2b), timed
shells (§3, 1600 `fac896`). Energy weapons light blue or green; HG235 / HG1 / HG770 / RS7 hits cast no light.

## 9. Hit sounds

Flash word bits 27–31 pick a record in `0x8008A814` (FDAT 204 + `0x41744`, 8 bytes: id, —, volume; same as MoA):
0 = id 6 at 90, 1 = id 6 at 50, 2 = id 22 at 90, 3 = id 22 at 50, 31 = none. **Record 7** (AW-DC/2; MoA also
WX-C/4, AW-R/4) reads past the 4 records and gets id 2048, which is outside the 256-id sound table: **most likely
silent** `?`. Pattern: bullets A and missiles play id 6 at 90, billboards / energy / model shots at 50; nothing in
PP uses id 22. Other weapon sounds: timed shell burst id 7 at 127, mine burst id 6 at 127, special-surface ring
stage sound 65. Sound names: `../sound-map.md` (MoA ids; PP's fight bank not re-read `?`).

## 10. Every PP weapon

Made by `tools/mapping/weapon_fx.py pp`. Shot = family and record; fire sound = sound id; impact flash = kind and
size, light colour, hit sound (id @ volume); extra = §2–§4 effects. Radars and the M118-TD leftover left out.

| Weapon | Slot | Shot | Fire snd | Impact flash | Debris | Extra | Flash word | Debris word |
|---|---|---|---|---|---|---|---|---|
| WG-RF35 | hand 1 | A #0 streak | 4 | hot glow 160, light orange, hit snd id 6 @90 | 5 chips |  | `014000d1` | `00147810` |
| WG-MGA1 | hand 2 | A #1 streak | 48 | spark spray 160, light orange, hit snd id 6 @90 | 4 chips |  | `0140004a` | `00105010` |
| WG-MG500 | hand 3 | A #2 streak | 48 | spark spray 260, light orange, hit snd id 6 @90 | 4 chips |  | `0208004a` | `00107810` |
| WG-AR1000 | hand 4 | B #1 billboard | 4 | hot glow 160, light orange, hit snd id 6 @50 | 4 chips |  | `09400109` | `00107810` |
| WG-HG235 | hand 5 | B #2 billboard | 4 | spark spray 200, light none, hit snd id 6 @50 | 6 chips |  | `09901c4a` | `00187810` |
| WG-RF/5 | hand 6 | C #4 model 48 | 4 | hot glow 320, light orange, hit snd id 6 @50 | 6 chips |  | `0a800149` | `00186018` |
| WG-RF/P | hand 7 | C #5 model 48 | 4 | hot glow 288, light green, hit snd id 6 @50 | 6 chips | white flare size 640 | `0a400d49` | `0018781e` |
| WG-HG512 | hand 8 | B #0 billboard | 4 | fireball 200, light orange, hit snd id 6 @50 | 7 chips |  | `09900108` | `001c7810` |
| WG-FG99 | hand 9 | B #3 billboard | 52 | fireball 240, light orange, hit snd id 6 @50 | 2 chips |  | `09e00090` | `00086010` |
| WG-B2120 | hand 10 | C #1 model 54 | 53 | fireball 280, light orange, hit snd id 6 @50 | 8 chips | white flare size 576; lights the area in flight (1000, 646464) | `0a300188` | `00207820` |
| WG-B2180 | hand 11 | C #2 model 54 | 53 | fireball 512, light orange, hit snd id 6 @50 | 12 chips | fireball model, explosion #5 (splash damage); lights the area in flight (1000, 646464) | `0c000188` | `00307820` |
| WG-XP1000 | hand 12 | B #4 billboard | 50 | hot glow 160, light blue, hit snd id 6 @50 | 4 chips |  | `094008d1` | `00107810` |
| WG-XP2000 | hand 13 | B #5 billboard | 50 | hot glow 160, light blue, hit snd id 6 @50 | 4 chips |  | `094008d1` | `00107810` |
| WG-XC4 | hand 14 | D #0 streak | 51 | hot glow 140, light blue, hit snd id 6 @50 | 5 chips |  | `091808e9` | `00147808` |
| WG-1-KARASAWA | hand 15 | D #1 streak | 51 | hot glow 256, light green, hit snd id 6 @50 | 5 chips |  | `0a000c91` | `00147808` |
| WG-RFM118 | hand 16 | A #0 streak | 4 | hot glow 160, light orange, hit snd id 6 @90 | 5 chips |  | `014000d1` | `00147810` |
| WG-XFwPPk | hand 17 | D #1 streak | 51 | hot glow 256, light green, hit snd id 6 @50 | 5 chips |  | `0a000c91` | `00147808` |
| WG-HG1 | hand 18 | B #2 billboard | 4 | spark spray 200, light none, hit snd id 6 @50 | 6 chips |  | `09901c4a` | `00187810` |
| WG-PB26 | hand 19 | C #8 model 54 | 53 | fireball 280, light orange, hit snd id 6 @50 | 8 chips | fireball model, explosion #0 (splash damage); lights the area in flight (1000, 646464) | `0a300188` | `00207820` |
| WA-Finger | hand 20 | A #8 streak | 4 | hot glow 160, light orange, hit snd id 6 @90 | 2 chips |  | `014000d1` | `00083c0c` |
| WM-S40/1 | back 0 | missile, flight kind 0 | 2 + 12 | fireball 400, light orange, hit snd id 6 @90 | 10 chips |  | `03200188` | `00284010` |
| WM-S40/2 | back 1 | missile, flight kind 0 | 2 + 12 | fireball 400, light orange, hit snd id 6 @90 | 10 chips |  | `03200188` | `00284010` |
| WM-S60/4 | back 2 | missile, flight kind 0 | 2 + 12 | fireball 400, light orange, hit snd id 6 @90 | 10 chips |  | `03200188` | `00284010` |
| WM-S60/6 | back 3 | missile, flight kind 0 | 2 + 12 | fireball 400, light orange, hit snd id 6 @90 | 10 chips |  | `03200188` | `00284010` |
| WM-MVG404 | back 4 | missile, flight kind 1 | 2 + 12 | fireball 600, light orange, hit snd id 6 @90 | 10 chips |  | `04b00188` | `00285010` |
| WM-MVG802 | back 5 | missile, flight kind 1 | 2 + 12 | fireball 600, light orange, hit snd id 6 @90 | 10 chips |  | `04b00188` | `00285010` |
| WM-L201 | back 6 | missile, flight kind 2 | 2 + 12 | fireball 900, light orange, hit snd id 6 @90 | 10 chips |  | `07080188` | `00287810` |
| WM-X201 | back 7 | missile, flight kind 3 | 2 + 12 | fireball 900, light orange, hit snd id 6 @90 | 10 chips |  | `07080188` | `00287810` |
| WM-X5-AA | back 8 | E #0 dispenser | 4 | fireball 512, light orange, hit snd id 6 @90 | 16 chips | 8 bombs, glow sprite 282 | `04000188` | `00407820` |
| WM-X10 | back 9 | E #1 dispenser | 4 | fireball 512, light orange, hit snd id 6 @90 | 16 chips | 16 bombs, glow sprite 282 | `04000188` | `00407820` |
| WM-P4001 | back 10 | missile, flight kind 0 | 2 + 12 | fireball 400, light orange, hit snd id 6 @90 | 10 chips |  | `03200188` | `00284010` |
| WM-PS-2 | back 11 | missile, flight kind 0 | 2 + 12 | fireball 400, light orange, hit snd id 6 @90 | 10 chips |  | `03200188` | `00284010` |
| WM-AT | back 12 | missile, flight kind 5 | 2 + 12 | fireball 900, light orange, hit snd id 6 @90 | 10 chips |  | `07080188` | `00287810` |
| WM-TO100 | back 13 | missile, flight kind 0 | 2 + 12 | fireball 400, light orange, hit snd id 6 @90 | 10 chips |  | `03200188` | `00284010` |
| WM-SMSS24 | back 14 | missile, flight kind 4 | 2 + 12 | fireball 900, light orange, hit snd id 6 @90 | 10 chips |  | `07080188` | `00287810` |
| WR-S50 | back 17 | C #0 model 53 | 53 | fireball 240, light orange, hit snd id 6 @50 | 8 chips | lights the area in flight (1000, 646464) | `09e00188` | `00207820` |
| WR-S100 | back 18 | C #0 model 53 | 53 | fireball 240, light orange, hit snd id 6 @50 | 8 chips | lights the area in flight (1000, 646464) | `09e00188` | `00207820` |
| WR-M50 | back 19 | C #1 model 54 | 53 | fireball 280, light orange, hit snd id 6 @50 | 8 chips | white flare size 576; lights the area in flight (1000, 646464) | `0a300188` | `00207820` |
| WR-M70 | back 20 | C #1 model 54 | 53 | fireball 280, light orange, hit snd id 6 @50 | 8 chips | white flare size 576; lights the area in flight (1000, 646464) | `0a300188` | `00207820` |
| WR-L24 | back 21 | C #2 model 54 | 53 | fireball 512, light orange, hit snd id 6 @50 | 12 chips | fireball model, explosion #5 (splash damage); lights the area in flight (1000, 646464) | `0c000188` | `00307820` |
| WC-CN35 | back 27 | chain gun (streak, constants) | 4 | hot glow 160, light orange, hit snd id 6 @90 | 5 chips |  | `014000d1` | `00147810` |
| WC-ST120 | back 28 | B #7 billboard | 4 | hot glow 240, light orange, hit snd id 6 @50 | 4 chips |  | `09e00129` | `00107818` |
| WC-LN350 | back 29 | B #6 billboard | 4 | hot glow 240, light orange, hit snd id 6 @50 | 6 chips |  | `09e00129` | `00187818` |
| WC-GN230 | back 30 | timed shell, model 49 | 0 |  |  | burst: sound 7 @127 + 3 fireballs (explosion #0, first one does splash damage) |  |  |
| WC-XP4000 | back 31 | B #5 billboard | 50 | hot glow 160, light blue, hit snd id 6 @50 | 4 chips |  | `094008d1` | `00107810` |
| WC-XC8000 | back 32 | D #1 streak | 51 | hot glow 256, light green, hit snd id 6 @50 | 5 chips |  | `0a000c91` | `00147808` |
| WC-01QL | back 33 | C #3 model 56 | 53 | fireball 340, light orange, hit snd id 6 @90 | 8 chips | fireball model, explosion #5 (splash damage); lights the area in flight (600, 80f080) | `02a80188` | `00207820` |
| WC-SPGUN | back 34 | B #7 billboard | 4 | hot glow 240, light orange, hit snd id 6 @50 | 4 chips |  | `09e00129` | `00107818` |
| WC-IR24 | back 35 | timed shell, model 56 | 53 |  |  | burst: sound 7 @127 + 3 fireballs (explosion #0, first one does splash damage) |  |  |
| WX-S800/2 | back 51 | missile, flight kind 0 | 2 + 12 | fireball 400, light orange, hit snd id 6 @90 | 10 chips |  | `03200188` | `00284010` |
| WX-S800-GF | back 52 | missile, flight kind 1 | 2 + 12 | fireball 600, light orange, hit snd id 6 @90 | 10 chips |  | `04b00188` | `00285010` |
| XCS-9900 | back 53 | missile, flight kind 3 | 2 + 12 | fireball 900, light orange, hit snd id 6 @90 | 10 chips |  | `07080188` | `00287810` |
| AW-MG25/2 | arms 0 | A #2 streak | 48 | spark spray 260, light orange, hit snd id 6 @90 | 4 chips |  | `0208004a` | `00107810` |
| AW-GT2000 | arms 1 | B #1 billboard | 4 | hot glow 160, light orange, hit snd id 6 @50 | 4 chips |  | `09400109` | `00107810` |
| AW-RF105 | arms 2 | C #0 model 53 | 53 | fireball 240, light orange, hit snd id 6 @50 | 8 chips | lights the area in flight (1000, 646464) | `09e00188` | `00207820` |
| AW-30/3 | arms 3 | missile, flight kind 0 | 2 + 12 | fireball 400, light orange, hit snd id 6 @90 | 10 chips |  | `03200188` | `00284010` |
| AW-RF120 | arms 4 | C #0 model 53 | 53 | fireball 240, light orange, hit snd id 6 @50 | 8 chips | lights the area in flight (1000, 646464) | `09e00188` | `00207820` |
| AW-S60/2 | arms 5 | missile, flight kind 0 | 2 + 12 | fireball 400, light orange, hit snd id 6 @90 | 10 chips |  | `03200188` | `00284010` |
| AW-XC5500 | arms 6 | C #3 model 56 | 53 | fireball 340, light orange, hit snd id 6 @90 | 8 chips | fireball model, explosion #5 (splash damage); lights the area in flight (600, 80f080) | `02a80188` | `00207820` |
| AW-XC65 | arms 7 | D #2 streak | 51 | hot glow 256, light yellow-green, hit snd id 6 @50 | 31 chips |  | `0a000491` | `007c7818` |
| AW-DC/2 | arms 8 | C #9 model 49 | 0 | fireball 280, light orange, hit snd rec 7 (past table, silent?) | 8 chips | fireball model, explosion #0 (splash damage); lights the area in flight (1000, 646464) | `3a300188` | `00207820` |

**Master of Arena only** (same tool, `moa`; MoA records read with PP's field rules, which hold for the shared
records; HG770, WRR-10 and X15-EX checked by hand, §4–§6):

| Weapon | Slot (MoA) | Shot | Fire snd | Impact flash | Debris | Extra | Flash word | Debris word |
|---|---|---|---|---|---|---|---|---|
| WG-HG770 | hand 21 | B #10 billboard | 4 | spark spray 200, light none, hit snd id 6 @50 | 6 chips | split at 1/4 range into B #11 | `09901c4a` | `00187810` |
| WG-XW11 | hand 22 | D #6 streak | 51 | hot glow 140, light yellow-green, hit snd id 6 @50 | 5 chips |  | `091804e9` | `00147808` |
| WG-FGI-00 | hand 23 | C #0 model 53 | 53 | fireball 240, light orange, hit snd id 6 @50 | 8 chips | lights the area in flight (1000, 646464) | `09e00188` | `00207820` |
| WG-RF/E | hand 24 | D #5 streak | 51 | hot glow 140, light yellow-green, hit snd id 6 @50 | 5 chips |  | `091804e9` | `00147808` |
| WG-MG500/E | hand 25 | A #9 streak | 48 | spark spray 260, light orange, hit snd id 6 @90 | 4 chips |  | `0208004a` | `00107810` |
| WM-MVG812 | back 16 | missile, flight kind 11 | 2 + 12 | fireball 400, light orange, hit snd id 6 @90 | 10 chips |  | `03200188` | `00284010` |
| WM-X15-EX | back 17 | E #2 dispenser | 4 | hot glow 256, light orange, hit snd id 6 @90 | 16 chips | 4 bombs, glow sprite 282, tint 404080, fireball explosion #10 | `02000189` | `00407820` |
| WR-RS7 | back 23 | B #12 billboard | 53 | spark spray 150, light none, hit snd id 6 @50 | 6 chips |  | `092c1c4a` | `00187810` |
| WRR-10 | back 24 | F #0 mine | 53 |  |  | explodes on touch / proximity / fuse: sound 6 @127 + explosion #19 (splash damage) |  |  |
| WX-ED2 | back 55 | C #12 model 60 | 0 | hot glow 320, light orange, hit snd id 6 @90 | 20 chips | lights the area in flight (600, 808080) | `02800189` | `00505014` |
| WX-C/4 | back 56 | C #13 model 65 | 0 | fireball 280, light orange, hit snd rec 7 (past table, silent?) | 8 chips | fireball model, explosion #4 (splash damage); lights the area in flight (1000, 646464) | `3a300188` | `00205014` |
| AW-R/4 | arms 9 | C #10 model 54 | 53 | fireball 180, light orange, hit snd rec 7 (past table, silent?) | 12 chips |  | `39680108` | `00307820` |

Two shared weapons differ: WG-FG99's fire sound is 52 on PP, 53 on MoA; WA-Finger's flash and debris words
differ (`014000d1` / `00083c0c` PP, `01400071` / `0008140c` MoA: same look, shorter flash and chip life on MoA).

## 11. For Armored-CoreR (engine-neutral summary)

- Model shots: ray-cast the full path at fire time to find the stage hit and set the fuse from it; per step only
  units are tested. Optional moving light under rockets / bazookas. On impact: flash + light + hit sound, N chips
  cut from the target's mesh (target colours), and for big shells a growing, fading fireball mesh (15 or 10
  steps) whose radius ÷ 4 does splash damage once per unit.
- Timed shells: fuse = time to the target's lead point; WC-IR24 is one shell like GN230 (its three barrels are looks; §3); burst of 3 fireballs 3 steps apart, first one damages;
  sound = big explosion.
- Bombs: inherit ¼ of the shooter's velocity, gravity +8 a step (cap 500), burst on first contact.
- Mines: slide 200 → 0 at −20 a step, bob ±5, arm after 10 steps, trigger at ~400 units (owner too), fuse 200.
- HG770: one orange flare shot to ¼ range, then 3 slower pellets with ±22° random spread for the rest.
- Per-weapon numbers: the tables above (flash / debris words decode as §7–§8).

## 12. Corrections for other docs, and open items

- `battle-system.md` (Lane 4): PP gun fire has **5** families (A–E), MoA **6** (A–F); the missing one is the mine.
- `xdisc` match table: MoA `0x8008B1C0` (timed shell) has a PP twin, `0x80082CBC` (it was listed "MoA only").
- Open (live, tests 62–65): which polygons set flag bit 0 (water?) and sound 65 per stage; the exhaust-puff fields
  (C +0x13, +0x19–0x1B); explosion-model blast fields +0x08–+0x10 (now §2c: +0x08 falloff, +0x0C flash, +0x10 debris); whether hit-sound record 7 is really silent;
  the timed shell's +0 / +2 (gravity, hit size); PP's sound bank names for ids 0, 4, 6, 7, 48, 50–53; the arena
  engine (FDAT 205) copies of these tables (same code, other addresses, not located).
