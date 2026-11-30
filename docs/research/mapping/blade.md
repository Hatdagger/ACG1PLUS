# Blade mapping round — Project Phantasma (2026-11-28)

One unattended chat, asked for by the owner to give Armored-CoreR (ACR) the original blade feel: ground slash,
air slash, lunge and tracking, how the beam comes on, how it sounds and looks, blade colours, the Human PLUS
waves of each blade, the wave's explosion, the hit box, and movement while swinging (e.g. boosting backwards
while slashing in the air).

**Disc: Project Phantasma USA (SLUS-00670), VS engine FDAT 204** (loads at `0x800490D0`) unless a line says
**MoA** (Master of Arena USA, VS engine FDAT 209). The fight code is shared by the arena engine (FDAT 205), so the
rules hold there too. **Nothing here has been run.** It is a static read of the owner's disc, checked against the
earlier MoA harness measurements (`battle-system.md` "Blade", 2026-11-17) where those exist.

Tool: `tools/mapping/blade/blade_map.py` prints every table number used below (blade records, wave rows, blast
rows, root-motion tracks, sound ids). Disassembly: `tools/feeldiff/mdis.py pp ADDR`.

## Tags

Every line carries one of these, so later tuning can see where facts stop:

| Tag | Meaning |
|---|---|
| `code` | read from the PP instructions today; the behaviour is what the code does, its name/meaning is plain |
| `data` | bytes on the disc (tables, animation tracks) |
| `measured` | seen running earlier (MoA VS harness 2026-11-17; same routines on PP unless noted) |
| `guess` | best effort: what a value means, or how something will look/feel. **Tune or test these first** |
| `conflict` | two readings disagree; a live test decides |

Units: a **step** = one game tick (the game's clock counts **22 steps a second**, `weapon-map.md`; the real rate
can dip, so frame counts below are steps, not milliseconds). Distances in world units; **velocity in 1/64 world
units a step**; angles 4,096 = 360°. "pb" = the swinging AC's player block (pointer `0x8003BD00`), "AC" = its AC
object (368 bytes, `battle-system.md`).

## 1. In plain words

- There are **two different attacks**: the **ground slash** (animation 56, 26 steps) and the **air slash**
  (animation 47, 16 steps). Which one you get is decided by whether the AC is airborne when ○ is pressed. They
  move, aim, hit and sound differently.
- **Ground slash**: the AC **stops dead** (its velocity is not used for the first 7 steps), steps forward with the
  animation's own root motion (≈ 375 units over steps 4–6), then from step 7 is pushed along its facing at 64 a
  step. Holding **forward** keeps that push going through step 11 (≈ 320 more); not holding it lets it bleed
  out (≈ 136). From step 12 it stands still until the animation ends. It **turns toward its target on every step
  of the swing** at the legs' normal top turn rate. Hits land on steps 7–11.
- **Air slash**: a **homing dash**. Every step it predicts where the target will be, turns to it 4× faster than
  normal, and sets its own velocity straight at a point just short of it (capped by the air-boost top speed);
  it climbs or falls to match the target's height. **Without a target it keeps whatever momentum it had** (so
  boosting backwards and air-slashing with nothing in front keeps you flying backwards). Hits on steps 6–7 only,
  at **4× the blade's attack on PP** (MoA: 3×). No Human PLUS wave from an air slash on PP.
- **The target** is picked once, when ○ is pressed: the nearest AC up to 3,000 ahead inside ±45° (sideways and
  up/down). Pressing ○ also **wipes every gun and missile lock** (both discs).
- **The beam** is part of the arms model (one mesh the game shows and hides), so **every blade looks the same**
  on a given arms part; there is no colour or length field in the blade's own record. It **flickers on and off
  every step** while the swing runs. The lunge fires the **boosters** (flame meshes, booster ignition and booster
  loop sounds, a warm glow), then the swing sound plays on step 8 (ground) / 5 (air).
- **Hit test**: a line from the beam's two end points, swept between steps (two samples a step), against the
  target's upright cylinder. There is **no "already hit" guard**, so a close swing hits twice (measured).
- **Human PLUS waves** (ground slash only, any Human PLUS level ≥ 1): LS-2001 one wave (attack 1,024),
  LS-200G one wave (1,792), LS-3303 **three waves** fanned ±11.25° (1,024 each), MOONLIGHT one big fast wave
  (5,120) with its own explosion, blue light and smoke trail. On PP the wave needs **boost pressed during the hit
  window and not held earlier in the swing**.

## 2. Where the code is (PP VS engine)

| What | Address | Tag |
|---|---|---|
| Swing start (inside the AC update `0x8007A48C`) | `0x8007ADD8` … `0x8007AF9C` | code |
| Lunge-target sweep (cone search) | `0x80070524` (+ sorter `0x80015DE8`, compare `0x80070944`) | code |
| Lock clear (all 8 lock slots, pb +0x84 … ) | `0x80077E28` | code |
| Ground-handler case, state 0x20 (animation 56, frame-7 push) | `0x8007CA68` in `0x8007B42C` | code |
| Air-handler cases: 0x20 (ground swing that left the ground) / **0x21 (air slash, animation 47)** | `0x8007E764` / `0x8007E7CC` in `0x8007D8B8` (table `0x80049BCC`) | code |
| **Ground swing step** (anim callback of 56) | `0x80076A54` (MoA `0x8007EB48`) | code |
| **Air slash step** (anim callback of 47) | `0x800770C8` (MoA `0x8007F264`) | code |
| Ground sweep / air sweep | `0x800768F8` / `0x80076F24` (MoA `0x8007E9EC` / `0x8007F0C0`) | code |
| One blade-line test (hit + effects) | `0x80076738` | code |
| Blade line from the posed model | `0x80070B7C` → `0x80052DF4` | code |
| Booster flame on/off + glow (lunge) | `0x8007644C` (on/toggle), `0x80076420` (off) (MoA `0x8007E540` / `0x8007E514`) | code |
| Booster ignite / loop sound | `0x800765A4` (MoA `0x8007E698`) | code |
| Beam mesh toggle / off | `0x800764C0` / `0x800764E4` (MoA `0x8007E5B4` / `0x8007E5D8`) | code |
| Wave spawner (model-shot family C) / its update | `0x800858EC` / `0x80085460` (MoA `0x8008E664` / `0x8008E1B0`) | code |
| Blast object (wave explosion) | `0x80083F88` (MoA `0x8008C50C`) | code |
| Spark burst / flash / chips | `0x80083234` / `0x80083088` / `0x80083BE0` (MoA `0x8008B7B8` / `0x8008B60C` / `0x8008C164`) | code |
| Hit dispatcher → damage | `0x8007FD44` → `0x800718D0` (MoA `0x8008821C` → `0x800795DC`) | code |
| 3D sound play (id, handle, pos, vol, near 8,000, far 10,000, pitch) | `0x8004B3E8`, one-shot wrapper `0x8004B4BC` | code |

Player-block fields used (PP = MoA + 8; stat block base pb +0x258):

| pb | What | Tag |
|---|---|---|
| +0x08 / +0x0C | pad word now / previous step | code |
| +0x1E | energy | code |
| +0x20 bit 0 | energy locked (red zone) | code |
| +0x38 … +0x47 | blade line kept from the previous step (point A +0x38, point B +0x40); also the wave's start point | code |
| +0x48 | wave armed (set on swing step 0) | code |
| +0x84 | lock slot 0 target = **the swing's target** (pointer to an AC object, 0 = none) | code |
| +0x94 … +0x9B | target point remembered from the previous step (air slash uses it as the target's motion) | code |
| +0x208 / +0x20A | rise accel / rise top speed (MoA +0x200 / +0x202) | code |
| +0x20E | air-boost top speed (MoA +0x206); the air slash's per-axis speed cap and its prediction speed (÷ 64) | code; "top" `guess` |
| +0x216 | turn top speed (MoA +0x20E; 38 on the default legs, `battle-system.md`) | code |
| +0x220 | look pitch (the view tilt), centre of the cone's up/down range | `guess` |
| +0x25B | Human PLUS level (stat +0x03) | code |
| +0x274 | blade charge drain (stat +0x1C) | code |
| +0x28B | blade id (stat +0x33) = wave type | code |
| +0x296 | **Forward** button mask (stat +0x3E) | code |
| +0x2A0 / +0x2A4 | boost / blade button masks | code |
| +0x2B0 / +0x2B1 | blade line: joint (5) and mesh slot (17 on two-legged bodies; 11 caterpillar, 19 four-legged; 0 = weapon arms, no blade) — body layout bytes 2/3 | code + data |
| +0x2BE | blade hit record: flags (+0x2BE), attack (+0x2C0), impact (+0x2C2) | code |
| +0x2C4 | booster flame mesh mask (stat +0x6C; slots 1 and 2 on two-legged bodies, layout bytes 16/17) | code + data |

AC fields used: +0x08/+0x0A/+0x0C position, +0x12 facing, +0x28/+0x2A hit radius/height, +0x36 bit 0x10 busy,
+0x3C state (0x20 ground swing, 0x21 air slash), +0x3D movement mode (0x10 animation root motion, 0x12 ground
velocity, 0xC0 airborne velocity, 0xB0 ground boost), +0x41 (anim end flag `guess`), +0x64 animation,
+0x6E step counter of the state, +0x148 / +0x14A glow flags and colour, +0x15C extra-mesh show mask, +0xCC/+0xCE/
+0xD0 velocity.

## 3. Starting a swing (`0x8007ADD8`, both kinds)

Checked in this order; any "no" means no swing (code):

1. ○ newly pressed (pb +0x08 & mask, not in +0x0C).
2. `0x80087098(position, facing)` returns 0. It tests a point ≈ 250 ahead of the AC (facing vector × 125 ÷ 2,048)
   with sizes 200 / 575: **`guess`: no swing with a wall right in front**.
3. Blade attack (pb +0x2C0) ≠ 0 (no blade / weapon arms → never).
4. Energy not locked (pb +0x20 bit 0 clear).
5. Not already busy (AC +0x36 bit 0x10 clear: not mid-swing, not in hit stun).
6. **Energy > charge drain** (strictly greater); then energy −= drain. LS-2001 2,050, LS-200G 1,700, LS-3303 2,630,
   MOONLIGHT 810 (data, blade +0x2C).

Then (code):
- **Target search**: cone from the AC's middle (y − height ÷ 2), along the facing, centred on the look pitch,
  **3,000 deep, ±0x200 (±45°) sideways and ±0x200 up/down**. Best hit picked by `0x80015DE8` with compare
  `0x80070944` (`guess`: nearest). Only an AC object counts (checked against the two AC records); its point goes
  to pb +0x94.
- **All locks cleared** (`0x80077E28`: the 8 lock slots and the lock cursor) *before* the target is written to
  pb +0x84. MoA does the same at its start (`0x8008332C`). So every swing restarts the gun/missile lock.
- State = **0x21 if AC +0x3D = 0xC0** (airborne), else 0x20; busy bit set.
- While in 0x20/0x21 the AC update returns early: **no gun, missile or cannon fire and no new ○ during a swing**
  (`0x8007ACB0`).
- Boost held during a swing: the energy code drains boost only in modes 0xC0 / 0xB0 (`0x8007AA7C`). **Ground swing
  (modes 0x10 / 0x12): no boost drain. Air slash (mode 0xC0): normal boost drain** while boost is held (code).

## 4. Ground slash (state 0x20, animation 56, step routine `0x80076A54`)

### 4a. Timeline (code; frame = AC +0x6E, one per step)

| Step | What happens |
|---|---|
| every step, first | **Turn toward the target** (if pb +0x84 ≠ 0): target angle from x/z only (`0x8002AFC0`), facing moves toward it by at most pb +0x216 (turn top speed) a step (`0x80013D28`). **No step limit**: it keeps turning through the hit window and the wind-down |
| 0 | wave armed (pb +0x48 = 1) |
| 0–20 | beam mesh (slot pb +0x2B1) **toggled every step** (`0x800764C0`); from 21 forced off (`0x800764E4`) |
| 0–6 | **movement = animation root motion only** (mode 0x10, `0x80072C4C`): the AC's velocity is **not applied**. Root track: 0 until step 4, then 125 a step on steps 4, 5, 6 (default body, see 4b) |
| 3–11 | **booster lunge**: booster flame meshes toggled every step, glow colour alternating (60, 40, 20) / (180, 160, 140) (`0x8007644C`); booster **ignite sound id 1** on step 3, then the **booster loop id 11** (a held voice, refreshed each step) (`0x800765A4`); outside 3–11 flames off (`0x80076420`) |
| 6 | blade line stored (pb +0x38) |
| 7 | ground handler **sets velocity = facing × 4,096 (64 a step), y 0** (`0x8007CAF8` → `0x80015124`) and switches to velocity movement (mode 0x12, `0x80076620`: step = velocity ÷ 64 per axis, ground-following, step-size cap `0x8004C730`, collision `0x80070F40`) |
| 7–11 | **hit window**, 5 steps × 2 line tests (§6) |
| 7–11 | if **Forward is not held**: horizontal speed capped to 7,680 then −1,280 a step (`0x80014DC0`); held: speed kept |
| 8 | **swing sound id 15**, volume 120, pitch 0 (`0x8004B4BC`) |
| 7–11 | Human PLUS wave check (§7) |
| 12+ | velocity set to 0 every step (8 zero bytes `0x8003BCA4`) |
| 12+ | when the animation reports its end (AC +0x41 ≠ 0): busy cleared, AC +0x66 = 1 → the next state takes over |
| end of each step | if boost is held: wave disarmed (pb +0x48 = 0) |

### 4b. How far the lunge goes

Root-motion track of animation 56 (PA entry 1; keys = (step, z × 4), z forward; ÷ 4 = world units) (data):

| Body set (example) | Keys | Root part used (steps 0–7) | Whole track |
|---|---|---|---|
| 0 default (XCA-00 + AN-101 + LN-1001) | 4: 0, 5: −499, 6: −999, 7: −1,499, 8: −1,999, 26: −2,097 | **375** | 524 |
| 8 (heavy legs group) | same to step 8, 26: −2,197 | 375 | 549 |
| 9 / 12 (light legs group) | 2: −249, 4: −249, 5: −686, 6: −1,123, 7: −1,560, 8: −1,997, 10: −1,847, 12: −2,197, 13: −2,197, 18: −1,910, 26: −1,851 | **390** (a small hop forward on step 2) | 463 (recoils) |
| 48 (reverse-joint) | 5: −374, 7: −749, 8: −1,124, 10: −1,499, 26: −1,595 | **187** | 399 |
| 1 / 6 (caterpillar / four-legged) | 5: −374 … 8: −1,499, then to −1,999 / −2,247 | 281 | 500 / 562 |

On the ground only steps 0–6 of the track are used; from step 7 the velocity takes over (code). Push from the
velocity (`guess` on the order of the friction and the move inside step 7, which picks 64 or 44 for step 7):

| | Steps 7, 8, 9, 10, 11 | Velocity part | Total, default body |
|---|---|---|---|
| Forward **not** held | 64, 44, 24, 4, 0 | ≈ 136 | **≈ 511** |
| Forward held | 64, 64, 64, 64, 64 | 320 | **≈ 695** |

`measured` (MoA harness, forward not held): 125, 125, 125, 50, 44, 24, 23 = 516. That matches the root part
(three 125s) plus the bleeding velocity (44, 24 exactly), so the reading holds; the 50 / 23 ends are timing
smear in the measurement `guess`. The measurement started the lunge ≈ 330 ms after the press; the data starts
the root motion on animation step 4 (≈ 180 ms at 22 steps a second): the rest is likely input-to-swing delay
`guess`.

The lunge is **fixed in length**: it never stretches to reach the target, and it doesn't stop at the target
(bodies just collide).

### 4c. Momentum in and out (the "boost into a slash" cases)

- Whatever velocity the AC had (ground boost, a dash, a knock-back) is **ignored for steps 0–6** and **replaced on
  step 7**; from step 12 it is zero. So a boosting AC **stops on the spot** when it slashes, lunges forward along
  its facing, and stands after the swing. Boosting **backwards** then slashing: the AC stops, turns toward the
  target and lunges forward (code).
- After the swing the AC starts from zero speed in whatever the next state is (code).
- If the AC walks off a ledge mid-swing, the air handler runs the same animation-56 case (`0x8007E764`): still root
  motion, so **no gravity until the swing ends** (code; how often this happens: `guess` rare).

## 5. Air slash (state 0x21, animation 47, step routine `0x800770C8`)

Movement is the airborne velocity mode (0xC0, `0x80073B00`: step = velocity ÷ 64, collision), with the swing
routine writing the velocity itself every step. Animation 47 has **no root motion** (track: one key at 16) and
lasts **16 steps** (data).

Every step (code):
1. `0x80074AA8(AC, 400, 160, 500)`: something under the AC when within 400 of the floor (`guess`: booster
   dust/scorch effect; it plays map sound 66).
2. **With a target** (pb +0x84):
   - Both centres taken at mid-height (y − height ÷ 2). Target motion = its point now − last step's point
     (pb +0x94); then **5 prediction passes** (`0x80015C18`) at speed pb +0x20E ÷ 64 (air-boost top) → aim point.
   - **Turn** toward the aim point at **4 × turn top** (pb +0x216 × 4) a step.
   - Aim short of it by **(own radius + target radius) × 1.25** along the facing.
   - **Horizontal velocity = gap × 64, each axis clamped to ±air-boost top** (so diagonals can be up to √2
     faster). Set outright, no acceleration.
   - **Vertical**: gap dy = (aim − own) × 64 (y down). If dy ≤ 256 (target level or above): vy = dy, unless the
     target is far above (dy < −4 × rise accel), then vy −= 4 × rise accel (climbs harder each step). Booster
     flames/glow/sounds on (as 4a). If the target is lower (dy > 256): **falls**, vy += 256 a step (max 9,600),
     booster off.
3. **Without a target**: x/z velocity **left as it was** (momentum carries on). Boost held and energy not locked:
   vy −= rise accel (rises, booster on); otherwise falls (+256, max 9,600, booster off).
4. vy never faster upward than the rise top speed (pb +0x20A).
5. Steps 0–10: beam toggled every step; 11+: beam off.
6. Step 5: **swing sound id 15**, volume 120. Blade line stored and **both its points set to the AC's mid-height**
   (a flat cut).
7. **Steps 6–7: hit window**, sweep `0x80076F24` = **two line tests a step** like the ground sweep (the stored
   heights keep the line flat), hit record = the blade's with **attack × 4** (`sll 2`, `0x800774A0`).
   **MoA: attack × 3** (`0x8007F65C`).
8. Ends when animation 47 is done (air-handler case `0x8007E7DC`): busy cleared **and all locks cleared**
   (`0x80077E28`).

There is **no wave call** in PP's air slash: Human PLUS waves come from ground slashes only (code). MoA's air
slash also handles its wave type 4 (LS-1000W, `feel-diff.md` §4.4).

**The owner's example, boosting backwards while slashing in the air** (code; feel `guess`):
- Target in the cone at the press → the backward motion is **overwritten on the first step**: the AC snaps its
  heading round (4× turn) and flies at the target at air-boost top speed, matching its height, cuts on steps 6–7,
  and hangs on its last velocity until step 16 (the routine keeps steering, so it keeps chasing).
- No target (nothing within 3,000 / ±45° in front when ○ was pressed) → it **keeps drifting backwards**, rising if
  boost is held (with the normal boost drain), else falling; the cut happens on steps 6–7 wherever it is.

## 6. Hit test, reach and damage

- **The blade line** (code): two vertices (0 and 1) of the arms model's mesh slot pb +0x2B1 (17 on two-legged
  bodies), posed by joint pb +0x2B0 (5) (`0x80052DF4`). **That mesh is the beam**, the one toggled in 4a. So the
  reach comes from the **arms part's model**, not from the blade (no length in the blade record). Actual length:
  not measured (test 41).
- **Ground sweep** (each of steps 7–11): line A = halfway between last step's line and this step's, line B = this
  step's; each goes to `0x80076738`; then this step's line is kept (pb +0x38). **Air sweep** the same on steps 6–7.
- **One line test** (`0x80076738`):
  1. Objects (`0x8006A2B4`: the ACs and other objects; AC = its upright **cylinder**, radius AC +0x28, height
     +0x2A: 100 × 225 on two-legged bodies, 100 × 212 on set 0, 112 × 150 four-legged / caterpillar,
     `pa-archives.md` §4) → hit dispatcher (damage) + **10 chips** cut from the target's model (`0x80083BE0`:
     spread 20, life 20) + a **spark burst** (`0x80083234`: 1 + 6 flashes, kind 2 spark spray, size 300, random
     within ±500 of the hit point, **no light, flash sound record 31 = none**).
  2. Stage geometry (`0x8006D1F8`); a breakable piece (owner +0x30 bit 17) gets the same chips + sparks + hit.
- **No "already hit" guard**: every line test that touches the cylinder is a full hit (code). Up to 10 a ground
  swing, 4 an air slash in theory. `measured` (MoA, default ACs, forward not held): 2 hits from 650 and closer,
  1 at 700, none at 800.
- **Damage**: the blade's hit record (flags 39 = 0x27, energy bit 0x20 set) → energy defence, same formula as
  guns (`weapon-map.md` §5). `measured`: LS-2001 on the default AC = 246 a hit. Air slash × 4 → 984 a hit on the
  same AC (`guess` until test 39, assuming the formula is linear in attack, which it is in code).
- **Impact** (blade +0x32: 11, 14, 18, 42) → knock-back / stun on the victim as any hit (`feel-diff.md` §3: PP
  impact × 50 ÷ stability, 1–30 steps). A stun ends the victim's own swing (MoA reading in ACR's
  `docs/feel/blade-hit.md`, same hit callback shape on PP `0x80079FE8`, `guess` for PP).
- **Hit sound**: the melee flash word carries no sound. Whatever plays on a blade hit comes from the hit dispatcher
  path, not read here (`conflict` with ACR's "#05 on each hit", test 42).

## 6b. Step pictures and reach (2026-11-30, `tools/mapping/blade/blade_frames.py`)

The tool poses the body set's skeleton (PA entry 0) step by step for animations 56 and 47, draws the AC from its
part models, and puts the blade line and the target cylinder over it (one PNG per step plus a sheet; game-derived,
don't commit them). What it settled:

- **Where the blade line comes from** (code + data): `0x80052DF4` reads the slot-17 record's **+0x18 list**, which
  is the part object's point list (TMD object +0x18), not its vertices. After the 8-byte centre point come 16-byte
  pairs; ids 0 and 1 pick pairs 0 and 1, and the posed case (`0x80053034`, v1 = 1) takes the **second point of
  each pair**. On the starting arms (PA00 entry 128): (236, -362, 0) → (281, 145, 0) model units. The first points
  (210, -360) → (210, 150) are the unposed case.
- **Beam length: 509 model units = 127 world units** (model units are 4 to a world unit, as the hit cylinder's
  400 × 850 in `pa-archives.md` §4). It runs from the left wrist down past the fist in the bind pose.
- **Ground slash reach** (starting AC, set 0, target standing still straight ahead, centre-to-centre at the press):
  Forward not held **680** (2 line hits at 600, 1 at 650, none at 700); Forward held **800**. Only steps 10–11
  actually touch at those ranges; steps 7–9 swing across the AC's left side. `measured` MoA (not held): 2 hits
  to 650, 1 at 700, none at 800, so the tool agrees within about 50 (the same timing smear as §4b).
- **Air slash reach: 260** from the AC's centre at steps 6–7 (the homing dash is not modelled; this is how close the
  dash must have brought it). The swing passes in front of the AC on steps 2–5 too, but those steps don't test.
  So **an air slash whiffs unless the dash has the AC within about 260 (≈ 2.6 cylinder radii) of the target's
  centre on steps 6–7**, and only the end of the cut on step 7 reaches that far.
- **Which steps the beam is visible** (code: `0x800764C0` flips the slot's bit in the show mask AC +0x15C every
  step; `0x800764E4` clears it). The bit is cleared at the end of every swing, so it starts off and the first flip
  turns it on: **shown on even steps, hidden on odd steps**. `guess` only that it is off before the very first swing.
  | Swing | Beam shown | Hidden | Hit steps (shown / hidden) |
  |---|---|---|---|
  | Ground (anim 56) | 0, 2, 4 … 20 | 1, 3 … 19, and 21–25 | 7–11: shown on 8, 10; hidden on 7, 9, 11 |
  | Air (anim 47) | 0, 2, 4, 6, 8, 10 | 1, 3 … 9, and 11–15 | 6–7: shown on 6, **hidden on 7** |
  So the hit test ignores visibility: the line is tested on hidden steps too, and the air slash's farthest touch
  (end of step 7) happens on a step where no beam is drawn. On screen at 22 steps a second this reads as an 11 Hz
  strobe (test 41). The step pictures draw hidden steps dotted.
- `guess`: the model's y = 0 is the AC's feet, and the cylinder runs from the feet up (centre = y − height/2,
  `battle-system.md`). The air numbers assume the target is level with the AC (the dash matches height).

## 7. Human PLUS waves

Fired from the ground swing only (code, `0x80076B8C`…`0x80076DA0`), on a hit-window step (7–11) when **all** of:
Human PLUS level (pb +0x25B) ≠ 0, wave armed (pb +0x48 = 1), **boost held on that step**. Then the wave is
disarmed for this swing.

**Arming on PP** (code): armed on step 0, **disarmed at the end of every step on which boost is held**. So holding
boost from before the swing (or pressing it on steps 0–6) cancels the wave; **the wave needs boost pressed during
steps 7–11 after being released**. **MoA** disarms only after firing (holding boost through the swing works)
(`feel-diff.md` §4.4). Feel of the PP rule: `guess` (test 40).

Waves start at point A of the stored blade line (pb +0x38, the beam's base `guess`), fly **flat along the facing**
(direction from yaw only, y 0, `0x80015124`) and **never steer** (the update `0x80085460` only adds velocity).

| Blade (id = pb +0x28B) | Waves | Hit record (flags, attack, impact) | Shot row | Speed | Range → life | Tag |
|---|---|---|---|---|---|---|
| LS-2001 (0) | 1 | 7, **1,024**, 16 | 7 | 360 | 3,600 → 10 steps | code + data |
| LS-200G (1) | 1 | 7, **1,792**, 16 | 7 | 360 | 3,600 → 10 steps | code + data |
| LS-3303 (2) | **3**, at yaw −128, 0, +128 (±11.25°) | 7, 1,024, 16 each | 7 | 360 | 3,600 → 10 steps | code + data |
| LS-99-MOONLIGHT (3) | 1 | 7, **5,120**, 32 | 6 | **600** | **10,000** → 16 steps | code + data |
| ids 4, 5 (DUMMY on PP) | none | | | | | code |

- Hit-record flags 7 have **no energy bit**: the waves are taken on **shell** defence, unlike the melee hit
  (code + data; `guess` that nothing else reads bits 0–2).
- **Looks** (data, rows of the model-shot table `0x8008A394`): both rows draw **model 60** (the same model MoA's
  WX-ED2 shot uses), a rigid spinning model (spin pattern per wave type from `0x8004A0D4`), size value 3,072
  (row 7) / 3,600 (row 6) (`guess`: ÷ 4,096 scale). A moving light: row 7 grey (128, 128, 128) value 600; row 6
  **cyan (64, 224, 240)** value 800. Trail: smoke-puff sprite 293 (row 7) / 295 (row 6) via `0x80084250`; row 7's
  trail sizes are 0 (`guess`: no visible trail), row 6 (160, 32, 4). Fire sound **id 51** at volume 100.
- **On a direct hit** (code): 20 chips (debris word `0x00505014`) + full hit (dispatcher). Whether the wave stops
  or passes through: not settled (test 43).
- **On a surface hit** (the stage test sets shot +0x2E): two hot-glow flashes (kind 1; row 7 size 320 orange
  light, row 6 size 240 **blue light**; flash sound record 0 = id 6 at 90), MOONLIGHT adds **15 random sparks**
  (`0x80086A18`), chips, and for +0x2E = 1 a **blast object** (`0x80083F88`) from the blast table `0x8008AA50`
  row = shot row +0x17: row 7 → blast row 0 (sprite 50, life 15 steps, sizes 512 / 2,000 / 800), row 6 → blast
  row 17 (sprite 61, life 10, 400 / 1,500 / 600). The blast carries a **splash hit of attack ÷ 8, impact ÷ 4**
  (`guess` on which size is the splash radius); for +0x2E = 2 a different burst (`0x800834BC`, size from the
  flash word) (`guess` on which surface is which).

## 8. Look and sound summary

| Thing | Original (PP) | Tag |
|---|---|---|
| Beam | arms-model mesh (slot 17 two-legged), same for every blade; **toggled every step** while the swing runs (ground steps 0–20, air 0–10), so it strobes at half the step rate | code; strobe look `guess` (test 41) |
| Beam colour | from the arms model's own mesh (texture / vertex colour), not from the blade. **No per-blade colour exists** | code; actual colour not read (test 41) |
| Booster during the lunge | flame meshes toggled every step on ground steps 3–11 (air slash: whenever rising/level), glow ramp colour (60, 40, 20) / (180, 160, 140) alternating (`0x8005A370` builds the AC's glow ramp from it) | code; glow meaning `guess` |
| Sounds, ground | step 3 **id 1** (sample v9, booster ignite, vol 80, pitch −80); steps 4–11 **id 11** (v31, booster loop, held voice, vol 80, pitch −48); step 8 **id 15** (v23, the swing, vol 120) | code + data; sample names `guess` |
| Sounds, air | **id 15** on step 5; booster ignite/loop whenever the booster is on | code |
| Melee hit | 10 chips + spark burst (7 spark-spray flashes, size 300, ±500 spread, no light) | code + data |
| Wave | model 60 spinning, light, (Moonlight) smoke trail, fire sound id 51; explosion as §7 | code + data |

Sound ids are the shared fight bank (PP FDAT 200, program 0, tone = id for these; VAB centre note 72, played at
note 60) (data). Volume/pitch units as the play routine takes them; pitch units `guess`.

## 9. PP vs MoA (blade only)

| Item | PP | MoA | Tag |
|---|---|---|---|
| Air slash attack | × 4 | × 3 | code (both) |
| Wave arming | disarmed by any step with boost held | disarmed only by firing | code (`feel-diff.md` §4.4) |
| Wave types | 0–3 | 0–4 (LS-1000W: wave only, also in the air slash) | code |
| Locks at swing start | all cleared | all cleared | code (both) |
| Locks at swing end | air slash: cleared (air-handler case). Ground: the swing routine clears busy at step 12+ without a lock clear; the ground-handler case clears locks only if it still sees animation 56 finished | MoA's swing routine adds a lock clear where it clears busy (`0x8007EFDC`) | `conflict` (`feel-diff.md` said "PP keeps locks"; the air slash clearly doesn't; test 44) |
| Everything else (start rules, cone, lunge, hit window, sweep, sounds) | same | same | code (pair table similarity + read) |

## 10. Tests (added to `ROUND1.md` as 38–45)

All on the PP disc in DuckStation (VS, unlimited time, both units controlled by the owner), memory view on the P1
player block `0x800424E8` / AC object `0x801D80E0`:

- **38 Ground lunge**: default AC vs default AC 1,000 apart, facing. Swing without forward: P1 moves ≈ 511 (AC
  +0x08/+0x0C). Again holding forward from the press: ≈ 695. Again while ground-boosting backwards: it stops and
  still lunges forward ≈ 511. Count steps from the press to the first movement.
- **39 Air slash**: jump/boost up with P2 in front and in the air: P1 flies at P2, cuts on its steps 6–7; one hit
  on the default AC should take ≈ 984 AP (246 × 4) (MoA: ≈ 738). Again with P2 behind P1 (no target), boosting
  backwards: P1 keeps drifting backwards.
- **40 Wave timing** (Human PLUS ≥ 1, LS-2001): (a) hold ✕ from before ○: no wave; (b) press ○, then tap ✕ about
  0.35 s later: wave. LS-3303: three waves. Moonlight: big fast wave with blue light.
- **41 Beam look**: freeze-frame a ground swing with LS-2001 and MOONLIGHT on the same arms: same beam? On/off every
  other frame? Note its colour and length against the AC's height (225).
- **42 Hit sound**: which sound plays on a blade hit (listen; or watch the voice table `0x80041798`).
- **43 Wave pass-through**: LS-3303 wave into P2 with P1 behind it: does a wave that hits P2 go on?
- **44 Locks**: lock P2 with a missile, ground-swing (miss), watch whether the lock box/count is still there after
  the swing (pb +0x84 etc.); repeat with an air slash (expected: gone).
- **45 Turning through the swing**: P2 strafes sideways during P1's ground swing: P1 keeps turning after step 7
  (code says yes, every step).

## 11. Open

- Beam length: done for the starting arms (§6b); other arms parts not read yet. The beam's colour per arms part (read the arms models' slot-17 mesh: vertices 0/1 and its
  primitive colours; ACR's model loader can do it).
- What `0x80015DE8` / `0x80070944` prefer when two ACs are in the cone (nearest is the guess).
- The swing-start wall test `0x80087098` (sizes 200 / 575).
- Wave direct-hit pass-through, blast sizes (which is the splash radius), +0x2E = 1 vs 2 surfaces.
- The blade-hit sound path in the dispatcher.
- Who sets AC +0x41 at the end of animation 56 (decides the ground lock-clear `conflict`).
- RAM-map rows for the addresses in §2 (not added this round).

## 12. Notes for Armored-CoreR (checked against `Hatdagger/Armored-CoreR` at `9d78c17`, 2026-11-28)

ACR's blade (`src/gen1/acr_gen1_battle.c` `blade_step` / `air_slash_tick` / `blade_wave`, `acr_gen1_sim.c`
swing branch, `src/platform/sdl3/fx.c`, `sfx.c`, notes in `docs/feel/blade-hit.md`) was built from MoA and the
harness. Nothing in ACR was changed by this round. Where ACR and the original differ (ordered by how much they
should change the feel; "PP" = this doc):

| # | Item | Original | ACR now | Tag of the original side |
|---|---|---|---|---|
| 1 | **Momentum into a ground slash** | velocity **ignored** steps 0–6 (root motion only), **replaced** by facing × 4,096 on step 7 (§4a, 4c) | sim keeps *and moves by* the AC's velocity on steps 0–6 and never replaces it; `lunge_move` adds the measured table on top (sim.c ~440, battle.c `lunge_move`) | code |
| 2 | Ground lunge shape | per body set: root track of animation 56 to step 7, then the velocity (light legs hop early, reverse-joint only 187) (§4b) | one measured table for every body, from 330 ms | data |
| 3 | **Ground steering** | turns toward the target **every step** of the swing at turn top | stops after tick 7 | code |
| 4 | **Air slash attack** | PP × 4 (MoA × 3) | × 3 (MoA) | code |
| 5 | Air slash energy | normal boost drain while ✕ is held (mode 0xC0); `0x8007E698` / `0x8007E540` are the booster sound / flame routines, **not** an energy cost | "rise energy cost not modelled" | code |
| 6 | Waves from an air slash | none on PP | `blade_wave` runs for air slashes too | code |
| 7 | Wave arming | PP: any step with ✕ held disarms (press ✕ in steps 7–11); MoA: held ✕ works | MoA rule | code |
| 8 | **Locks** | all locks wiped **at the press** (both discs); air slash also at its end | dropped at the swing's end only | code (end of ground swing: `conflict`, §9) |
| 9 | Target cone | ±45° sideways **and up/down**, from the AC's mid-height, around the look pitch | flat: ahead and side only, no height limit | code |
| 10 | Air sweep | two line tests a step on steps 6–7 (4 samples) | one crossing a tick (2) | code |
| 11 | **Beam look** | arms-model mesh, **on/off every step** (ground steps 0–20, air 0–10), same for every blade | smooth glow 0–1,150 ms, per-blade colour table (MOONLIGHT/3303/"2006"/2001; marked guess there) | code; look `guess` |
| 12 | Booster during the lunge | flames toggled every step on steps 3–11 + glow; air slash: booster shown only while rising/level, off while falling | sounds already match (#9 at 80/−80, #31 held at 80/−48, frames 4–12) | code |
| 13 | Melee hit effect | spark-spray burst (7 flashes, size 300, ±500), 10 chips, no light, no flash sound | energy-hit flash stand-in (glow + flare) | code + data |
| 14 | Hit size | two-legged cylinder radius 100, height 225 (212 set 0); four-legged / caterpillar 112 × 150 | `ACR_GEN1_HIT_RADIUS` 75 (check what it stands for) | data |
| 15 | Wave looks / explosion | model 60 spinning; light grey / cyan (MOONLIGHT); MOONLIGHT smoke trail, blue impact light, 15 sparks; blast rows 0 / 17 with a splash of attack ÷ 8 (§7) | numbers (attack, impact, speed, range, fan) already match | data; sizes `guess` |

Already the same as the original: swing start rules (§3), wave numbers and fan (§7), swing sound frame 8 / 5 at
volume 120, forward-held keeps the ground push, step-12 stop, air slash prediction / 4× turn / aim short by the
radii × 1.25 / per-axis cap / climb and fall rules, no-target momentum kept (the owner's backwards-boost case
should already behave like PP *when there is a target*; if it feels wrong in ACR, check items 8–9 first: a target
that ACR finds but PP wouldn't, or the other way round, changes the whole air slash).
