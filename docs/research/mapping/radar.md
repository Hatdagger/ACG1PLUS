# Radar (VS) — Project Phantasma

Static read, 2026-11-30. **Disc: Project Phantasma USA (SLUS-00670), VS engine FDAT 204** (loads at `0x800490D0`;
disc offset = address − 0x800490D0) unless a line says otherwise. Nothing here has been run yet; tests at the end
(the lunar map in VS is fine for all of them). Tool: `tools/mapping/radar/radar_map.py` prints every table and box
below from the owner's disc (numbers only; don't commit its output).

Tags: `code` (read from the routine), `data` (bytes on the disc), `guess`.

## In plain words

- The radar is a 48 × 48 picture at the bottom left, centre at screen (43, 187), **radius 23 pixels = your radar
  range**. It **turns with your AC** (your facing sets the rotation).
- **The enemy is a small blip whose colour shows height**: **red** when level with you, blending to **cyan** as
  it gets higher, to **yellow** as it gets lower. The blend is linear and reaches the full colour at **4,096 units**
  of height difference. Above and level use one blip shape, below uses another.
- **Missiles** (only with a radar that has the missile flag) are small **magenta** dots, no height colour. Your own
  missiles are not shown.
- **Boundaries**: each stage has three area boxes. The radar draws the **two inner ones as rectangles**: an inner
  **yellow** line and an outer **red** line, rotated with you and cut off at the radar's edge. The red box is the
  real limit: leave it (sideways **or above its ceiling**) while still inside the big outer box and you lose by
  "out of area". The yellow box sits inside the red one on every stage, so it is a warning line only.
- The lines show only **while you are inside the big outer box**. Stages **21 and 25 have no area boxes**, so
  they show no lines and have no out-of-area loss.
- **No radar** (head without one, no back radar): an empty square frame with a centre dot, no blips at all, but
  the boundary lines are still drawn, at a fixed scale of 5,000 units to the edge (§5b).
- A **grey square** fixed to the screen (it doesn't turn) is drawn whenever you have a radar: about 7,000 units
  across whatever the range, so a long-range radar shows it smaller. What it stands for: `guess` (test R6).

## 1. Routines (code)

| What | PP address | Disc (FDAT 204) | Notes |
|---|---|---|---|
| HUD per view (gauges, then radar) | `0x8004ED48` | +0x5C78 | radar part `0x8004F504` … `0x8004F778` |
| Enemy blip (wrapper) | `0x8004EBB0` | +0x5AE0 | passes the two enemy sprites |
| Blip of `0x800874E8` (wrapper) | `0x8004EBF4` | +0x5B24 | **no caller** (leftover) |
| Missile blips | `0x8004EC30` | +0x5B60 | object pool scan |
| **One blip**: range test, place, height colour, draw | **`0x8004E9B0`** | +0x58E0 | |
| World → radar position | `0x8004E698` | +0x55C8 | |
| **One area box** → 4 radar lines | **`0x8004E85C`** | +0x578C | |
| One line, clipped, as a GPU line | `0x8004E734` | +0x5664 | |
| Line-vs-circle clip | `0x8004E344` | +0x5274 | radius² 484 (22 px) |
| Colour blend (main program) | `0x80029CB0` | EXE +0x194B0 | out = (a × wa + b × wb) >> 12 per channel |
| Area box handler (stage code, FDAT 101) | `0x80090070` | FDAT 101 +0xAA0 | other stages: same routine at their own offset (`stages.md`) |
| Area box test (stage code, FDAT 101) | `0x8008FF2C` | FDAT 101 +0x95C | sets the bits, copies the boxes |

Correction: `stat-block.md` / `parts-tables.md` give the radar as VS `0x8005707C` / `0x8005713C` → `0x8005663C`;
those addresses are inside PP's 3D model drawer (`0x80056514`), so they are not PP VS addresses (likely from another
module or disc). The missile flag and display type readings there still hold: the PP reads are at `0x8004F6C8`
(+0x27D) and `0x8004F5F4` (+0x27F).

All read the **current player block** (`0x8003BD00` points to it; P1 `0x800424E8`, P2 `0x80042890`) and its AC
(block +0x3A0; AC position +0x08 / +0x0A / +0x0C, facing +0x12).

## 2. What the radar draws, in order (`0x8004F504` …, code)

1. sin / cos of the AC's facing (`0x80029450` / `0x80029520`); the radar screen's x is set to 20.
2. If **radar range** (block +0x276 = stat +0x1E) is **0** → step 7.
3. **Scale square**: half-size = 80,000 ÷ range pixels, around the centre, as a 4-segment line in grey
   (150, 150, 150) (`0x8005DE6C`). In world units that is ≈ 3,478 from the centre whatever the range. Not rotated.
4. **Radar screen**: sprite `0x80087504` + 12 × (block +0x27F & 15) (stat +0x27, the display type), at (20, 163),
   tint (20, 90, 20), drawn semi-transparent (mode 2 `guess`).
5. **Enemy blip** (`0x8004EBB0`): the other player's AC (viewer P1 → P2's AC, viewer P2 → P1's AC).
6. If block **+0x10 bit 0** (inside the outer area box, §4): **box bit 1** (copy at block +0x226) in **yellow
   (160, 160, 0)** and **box bit 2** (block +0x236) in **red (200, 0, 0)** (`0x8004E85C`). Then, if block
   **+0x27D bit 0** (stat +0x25, the missile flag), **missile blips** (`0x8004EC30`). Done.
7. **No radar**: the no-radar picture (`0x80087534`) at the same place. If **P1's** block +0x10 bit 0 is set, the
   two boxes (P1's copies) are drawn with the range set to 5,000 for the call and back to 0 after. No blips.
   Quirk: it tests P1's bit even on P2's view (the boxes are the same for both players, so only "is P1 inside
   the outer box" leaks; in practice always true) `code`, effect `guess`.

## 3. Blips (`0x8004E9B0`, code)

- **Range test**: dx = your x − its x, dz = your z − its z; drawn only if |dx| and |dz| ≤ range and
  dx² + dz² ≤ range² (block +0x204). Height doesn't count for range.
- **Place** (`0x8004E698`, s / c = sin / cos of your facing, 4096 = 1):
  radar x = ((−dz·s − dx·c) >> 12) × 23 ÷ range, radar y = ((dz·c − dx·s) >> 12) × 23 ÷ range;
  screen = (43 + x, 187 + y) minus half the sprite's size. So the radar edge = your range, 23 pixels.
- **Cone option**: if display type bit 0x10 (block +0x27F), only blips with radar y ≤ −|radar x| (a 90° cone ahead)
  are drawn. No part sets that bit (`stat-block.md`).
- **Height colour**: h = your y − its y (y is down, so **h > 0 = it is above you**), clamped to 4,096.

| | Blip sprite | Colour |
|---|---|---|
| h ≥ 0 (above or level) | `0x800874D0`: 5 × 3 at texture (168, 224) | level × (4096 − h) + above × h, >> 12 |
| h < 0 (below) | `0x800874DC`: 5 × 3 at texture (176, 224) | level × (4096 − \|h\|) + below × \|h\|, >> 12 |

  Colours (data): **level (255, 0, 0) red**, **above (0, 255, 255) cyan**, **below (255, 255, 0) yellow**.
  Worked examples (the >> 12 truncates): 1,024 higher → (191, 63, 63); 2,048 higher → (127, 127, 127) grey;
  2,048 lower → (255, 127, 0) orange; 4,096 or more lower → yellow. The blend writes into the sprite record's own colour, then draws it.
  The two blip pictures are different texture cells (decoded: ▲ above-or-level, ▼ below, §5b).
- **Missiles** (`0x8004EC30`): every live object in the pool (256 × 0xE0 at `0x801DA47C`) with object +0x06 = 0, handler
  (+0x14) = the missile one (`0x80080BAC`), +0x12 > 0, and owner (+0x08, top bit masked) not your AC; drawn with the same routine but all three
  colours magenta (255, 0, 255) and sprite `0x800874F8` (3 × 3), so no height colour.
- The enemy blip is drawn even if the enemy is behind a wall; it is not limited to the radar circle other than by
  the range test (range test ⇒ inside the circle anyway).

## 4. Boundaries (code + data)

**Where the boxes come from.** Each fight stage has up to three **area boxes** (class-249 stage objects,
`stages.md` §3): centre + signed bytes × 256, and a **bit number** (disc object +0x16). Every step the stage's box
handler tests each box for both players (`0x8008FF2C`): if the AC is inside on all three axes, block **+0x10 |= 1
<< bit**; for bits **1 and 2** it also **copies the box** (min x, y, z at +0 / +2 / +4, max at +8 / +0xA / +0xC)
into the block at **+0x226 / +0x236**, inside or not. The main loop clears bits 0–2 at the start of every step
(`battle-system.md` "Match flow"). The handler skips everything while the halfword at `0x8008F5C2` is 0xFFFF
(what sets it: open).

**What the bits mean** (with the end rule `+0x10 & 7 == 1` → that player loses, `battle-system.md`):

| Bit | Box | Radar | Meaning |
|---|---|---|---|
| 0 | the big outer box (≈ ±24,000 to ±32,000, full height) | lines shown only while inside it | "in the stage" |
| 1 | inner box (≈ ±9,500 to ±15,000) | **yellow** rectangle | warning line (inside box 2 on every stage) |
| 2 | middle box (≈ ±11,000 to ±19,000) | **red** rectangle | **the limit**: inside box 0 but outside boxes 1 and 2 = **out of area** |

So you lose when you leave the red box **sideways or above its top** (box min y; y is down) while still inside the
big box. The radar only shows the sideways part (x / z); the ceiling is invisible on it.

**How a box is drawn** (`0x8004E85C`): its four corners (min x, min z) → (max x, min z) → (max x, max z) →
(min x, max z) go through the same world → radar step as the blips (so the rectangle **turns and slides** with you,
same scale), then each edge is clipped to a **circle of 22 pixels** (`0x8004E344`, one pixel inside the blip edge)
and drawn as a flat GPU line (LINE_F2, code 0x40) at the centre (43, 187). Edges wholly outside the circle are
skipped. Height plays no part.

**Boxes per VS stage** (data; x, y, z, y down so min y = top; sums wrap at 16 bits as the handler stores them):

| Stage | Bit 0 (outer) | Bit 1 (yellow) | Bit 2 (red limit) |
|---|---|---|---|
| 20 | x −23,552…23,808, y −26,880…0, z −23,648…22,176 | x ±11,264, y −22,784…0, z −11,360…11,168 | x −15,104…14,848, y −25,344…0, z −15,072…15,136 |
| 21 | none | none | none |
| 22 | x −24,308…25,612, y −28,672…29,952, z −23,296…25,856 | x ±9,472, y −25,088…1,280, z −9,616…9,584 | x −11,276…11,252, y −26,368…4,864, z ±11,264 |
| 23 | x −30,988…29,684, y −30,720…0, z −29,479…30,425 | x −12,704…12,384, y −20,480…0, z −8,706…11,262 | x −17,781…17,291, y −29,696…0, z −13,854…16,354 |
| 24 | x −24,335…25,073, y −7,708…−28, z −25,128…25,304 | x −11,337…11,191, same y, z −11,304…11,224 | x −15,290…14,918, same y, z −15,144…15,064 |
| 25 | none | none | none |
| 26 | x −26,659…26,077, y −30,720…11,520, z ±26,112 | x −13,904…12,720, y −21,504…−256, z −12,800…14,336 | x −15,952…14,768, y −24,832…0, z −14,879…16,097 |
| 27 | x −27,374…26,642, y −31,733…11,019, z −26,638…27,122 | x −7,662…12,818, y −12,021…4,107, z −11,790…12,018 | x −11,246…14,610, y −16,373…4,619, z −14,862…15,090 |
| 28 | x −28,992…29,888, y −30,976…13,312, z −28,640…28,448 | x −11,328…11,200, y −11,776…2,816, z −11,488…11,040 | x −15,040…14,912, y −16,640…4,352, z −15,072…15,136 |
| 29 | x −29,568…29,824, y −32,256…4,352, z −28,544…28,032 | x −11,392…11,136, y −18,176…768, z −11,136…11,392 | x −15,104…14,848, y −22,272…1,536, z ±15,104 |

Arena-only stages 30–38 follow the same pattern (`radar_map.py` prints them); 34 and 39 have none. Stage 24 is
flat (all three boxes share y −7,708…−28): flying 7,700 above the floor there is out of area.

## 5. Look (data)

| Record | Texture cell | Use |
|---|---|---|
| `0x80087504` + 12 × type | (160, 16), (208, 16), (160, 64), (208, 64), 48 × 48 (47 wide for 1 and 3) | radar screens, display type 0–3 (every head is 0; Human PLUS without radar 3; back radars their own `stat-block.md`) |
| `0x80087534` | (1, 73) 47 × 48, same page, palette row 501 | no-radar screen (§5b) |
| `0x800874D0` / `0x800874DC` | (168, 224) / (176, 224) 5 × 3 | enemy above-or-level / below |
| `0x800874F8` | (192, 224) 3 × 3 | missile |
| `0x800874E8` | (184, 224) 4 × 4 | unused blip (`0x8004EBF4` has no caller) |

Line and blip colours are in §2–§3. Screen tint (20, 90, 20).

## 5b. No radar equipped (code + data)

When the radar range (block +0x276) is 0, the radar part of the HUD (`0x8004F6EC` … `0x8004F774`) does only this:

1. Draws the **no-radar picture** (`0x80087534`) at the same place (20, 163) with the same green tint (20, 90, 20)
   and draw mode. Looks (decoded from RTIM 60): **a plain square frame, 47 × 48, with one dot in the middle**.
   No rings, no tick marks, no sweep. The same texture page as the radar screens, its own palette row (clut 501
   against 500).
2. **No enemy blip, no missile dots, no grey scale square**: those calls sit in the range-not-0 branch.
3. **Boundary lines are still drawn**, if **P1's** block +0x10 bit 0 is set (P1 inside the stage's outer box): the
   two boxes in yellow and red as usual, placed and clipped the normal way, at a **fixed scale of 5,000 units to the
   radar edge** (the routine writes 5,000 into the current block's range for the two calls and 0 after). So the
   lines still turn and slide with you; the frame works as a small boundary map with you as the centre dot.
4. Quirk (code): the bit-0 test and the box copies both come from **P1's block** (`0x800424E8` +0x10, +0x226,
   +0x236) even on P2's view. The box shapes are the same for both players, so on P2's screen the only difference
   is that P2's lines depend on P1 being inside the outer box. In practice the same thing, since leaving it ends
   the round `guess`.

When it happens: a head with no radar function (head +0x36 = 0) and no back radar. Human PLUS without a radar
part gives range 5,120 and display type 3 instead (`stat-block.md`), so that is the normal radar path with the
grid picture, not this one.

**Pictures** (decoded from RTIM 60, palette rows 500 / 501 at VRAM (256, 500), page at (896, 256), 4-bit):

| Record | Picture |
|---|---|
| type 0 (every head) | a filled disc with a wedge cut out at the top (a 90° notch ahead), corner brackets, centre dot |
| type 1 | tick marks round a circle (long at N / E / S / W), centre dot |
| type 2 | an octagon ring with small marks at the compass points, centre dot |
| type 3 (Human PLUS, no radar part) | a square split into four dotted-grid panes |
| no radar | an empty square frame, centre dot |
| blips | above-or-level **▲**, below **▼** (5 × 3 each), missile **+** (3 × 3) |

All are drawn tinted (20, 90, 20), so white parts show as green. Tool: `radar_map.py --pictures OUT_DIR` writes them
as PNGs (game-derived; don't commit).

## 6. For ACG1PLUS / Armored-CoreR

- To match PP: blip colour = linear blend red → cyan (above) / yellow (below) over 4,096 units, two shapes; range
  test in x / z only; radar turns with the AC; boundaries = boxes 1 (yellow) and 2 (red) of the stage, clipped to
  the circle, only while inside box 0; no-radar shows lines at 5,000 scale and no blips.
- The out-of-area rule and the radar's red box are the same box: if ACR uses one boundary, draw it red; if it adds
  the inner warning box, yellow.
- Widescreen: everything is fixed screen positions (43, 187) / (20, 163); move them together.

## 7. Tests (VS on the lunar map; DuckStation, memory view on the player blocks)

- **R1 Which stage is the lunar map**: read block +0x25D (P1 `0x80042745`). If it is 21 or 25, there are no area
  boxes: expect no lines and no out-of-area; pick another map for R4–R5 (20 has the simplest boxes).
- **R2 Height colour**: P2 stands still; P1 boosts straight up. Watch P2's blip on P1's radar: red level, greying
  around 2,000 higher, cyan from 4,096. Then the reverse (P1 high, P2 on the floor): P1's view of P2 goes
  orange → yellow. Note whether the blip shape flips at level. Read AC y (AC +0x0A) to compare numbers.
- **R3 Range edge**: walk away until the blip vanishes; the distance (from AC +0x08 / +0x0C) should equal the
  radar range (block +0x276), and the blip should sit at the radar edge just before.
- **R4 Lines**: on a map with boxes, from the centre look for the yellow and red rectangles (or their edges once
  you are close); turn on the spot: they rotate. Walk toward one: the yellow edge comes in first, then red.
- **R5 Out of area**: cross the red line → "out of area" loss. Also fly straight up near the centre past the red
  box's top (e.g. stage 20: 25,344 up) → same loss with no line crossed on the radar.
- **R6 Grey square**: with the default head, does a grey square show? Swap to a back radar (longer range): it
  should get smaller. Compare its edge with 3,478 units (guess: a lock or sight range).
- **R7 No radar**: equip a head without radar (if PP has one) and no back radar: no blips; lines still show.
- **R8 Missiles**: with a back radar that has the missile flag (`parts-tables.md`), P2 fires missiles: magenta dots,
  P2's own view doesn't show its own missiles.

## 8. Open

- What `0x8008F5C2` is (box handler off while 0xFFFF).
- The grey square's meaning (R6).
- Draw mode of the radar screen (semi-transparency argument 2).
- Arena (FDAT 205) and link (FDAT 203) copies of these routines: not read; MoA addresses not paired yet.
