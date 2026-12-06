# Paint and emblem on Project Phantasma (round 3 topic 6, 2026-12-06)

Overnight static read, nothing run. Disc **PP** (SLUS-00670) unless a line says MoA-US. Menu module = FDAT 201,
loads at `0x800490D0` (disc offset = address − `0x800490D0` inside FDAT 201); boot program `SLUS_006.70` loads at
`0x80011000` (file offset = address − `0x80011000` + 0x800). The MoA reading this builds on is `menus-screens.md` §2l
(CHANGE COLOR) and §2m (EDIT EMBLEM); the link exchange and the player 2 VRAM slots are in `boot-loads.md` PP-10a and
PP-14. This doc checks those against PP's own code and fills in what differs.

## In plain words

- **An AC's colours are 48 bytes**: 4 body parts (head, core, arms, legs) × 4 colours (base, optional, detail,
  joint) × red, green, blue, each 0–64. Plus two small numbers: the **pattern** (0 = custom colours, 1–15 = a
  camouflage set with its own textures) and the **scheme** (0–3, which ready-made colour set of that pattern).
- **An emblem is a 64 × 64 picture with 16 colours** (colour 0 = see-through): 2,048 bytes of pixels and 32 bytes
  of colours. It only lives in video memory; the save holds a copy.
- So **sending "my colours and emblem" to the other player costs 50 + 2,080 bytes**, and the link-cable mode already
  does exactly that (`boot-loads.md` PP-14). For netplay (0.6) and the Extra Garage (0.7) nothing new has to be
  invented: write those bytes where the game keeps them and call the game's own colour builder.
- PP's code is the same as MoA's here, with **one difference**: PP's ready-made colour sets are **MENU_TIM 68 + 4 ×
  pattern + scheme** (MoA: 26 + …).

## 1. The 48-byte paint record (data; layout from code)

Garage copy **`0x800342C0`** (save +712; first part of `save_block_main`). Default values are in the boot program at
that address (`SLUS_006.70` +0x23AC0) and again in the menu at **`0x8004A8A4`** (FDAT 201 +0x17D4; the DEFAULT
button's copy). Byte layout, read from the palette builder `0x80073324` (FDAT 201 +0x2A254; identical to MoA
`0x80082530`) and its row table `0x800B5868` (FDAT 201 +0x6C798) `code`:

| Bytes | Part | Palette row it builds (VRAM y, x 0–255) |
|---|---|---|
| +0 … +11 | **head** | 490 |
| +12 … +23 | **core** | 486 |
| +24 … +35 | **arms** | 489 |
| +36 … +47 | **legs** | 488 |

Inside each part: +0 **BASE** R, G, B; +3 **OPTIONAL**; +6 **DETAIL**; +9 **JOINT**. Each channel **0–64** (the colour
editor stops at 0 and 64: PP `0x8007DABC`, `0x8007DB88`, `0x8007DC50`). Each colour becomes 64 palette entries
(32 shades, each twice); values 32–64 keep lighter shadows (the ramp is in `menus-screens.md` §2l, same code).
Default for every part: BASE (32, 36, 28), OPTIONAL (16, 20, 12), DETAIL (18, 24, 12), JOINT (12, 18, 12) `data`.

The same 48 bytes also sit in: VS slots **`0x80043BC0`** (player 1) and **`0x80043BF0`** (player 2), moved to and
from the garage copy only by the menu (`0x800A4ADC`, `0x800A5224`, `0x800A6BB8`, `0x800A8028`, `0x800A971C`); the
arena opponent builds (MENU_TIM 382, record +16, `content-data.md` §3) `code`.

## 2. Pattern and scheme (code + data)

- **Pattern `0x8003BCCE`** (save +572), **scheme `0x8003BCCF`** (+573). VS players: `0x8003BD2C` / `0x8003BD18`
  (+player; existing rows).
- Pattern loader `0x80080044` (FDAT 201 +0x36F74; twin of MoA `0x8008E70C`) reads the garage loadout
  (`0x800342B4`: core +0, head +2, arms +3, legs +0x0B) and queues (archive, entry):
  - **HEAD_T head + 18 v**, **CORE_T core + 11 v**, **ARMS_T arms + 24 v**, **LEG_T legs + 40 v** (v = pattern;
    archives 10, 7, 9, 8). PP's archives hold exactly 16 sets: 288, 176, 384, 640 entries `data`.
  - for v ≠ 0: **MENU_TIM 68 + 4 v + scheme** (archive 4; `addiu a1, a1, 0x44`). PP's entries 72–131 are those 60
    colour sets: 4,096-byte TIMs whose colour table goes to row 486 and whose "picture" is rows 488–490, as on MoA
    `code` + `data`. **MoA-US uses 26 + 4 v + scheme**, so an imported MoA colour set needs PP's numbers (or our own
    pack).
- v = 0 (CUSTOM): the plain textures (entry = part id) and the builder `0x80073324` makes the four rows from the 48
  bytes (callers `0x8007FBAC`, the colour editor `0x8007D020`, VS setup `0x800A3C44` …).
- Switching back to CUSTOM keeps the 48 bytes (they are never overwritten by a pattern) `code`.

## 3. The emblem (code + data)

- **Pixels**: 64 × 64, 4 bits each = 2,048 bytes at VRAM **(544, 384)**, 16 × 64 VRAM units. **Colours**: 16 PSX
  colours (u16: R | G << 5 | B << 10 | solid bit 15) = 32 bytes at VRAM **(256, 510)**. Colour 0 = see-through;
  a black in any other slot needs the solid bit (the editor sets it) `code`.
- PP's rects for these are in FDAT 201 at `0x800B48A4` / `0x800B48AC` (save LOAD, `boot-loads.md`), and again at
  `0x800B52B0` / `0x800B52B8`, `0x800B53F0` / `0x800B53F8` and `0x800BD4F4` … `0x800BD7A4` (users not read; the
  editor and the link / VS swaps are the likely ones `guess`). Same spots as MoA. `data`
- **Save**: +1272 (2,048 bytes) and +3320 (32 bytes) (`boot-loads.md` PP-4 table).
- **Player 2 in a fight**: emblem (560, 384), colours (256, 511); P2's part colours rows 495–503 (`boot-loads.md`
  PP-10a). The fight engines never touch the paint bytes or rebuild colours: no fight module (FDAT 202–206) reads
  `0x800342C0` / `0x80043BC0`, and none has a copy of the builder (searched by address and by its code) `code`. So
  **everything a fight shows comes from VRAM as the menu left it**.
- Editor work copies (only while EDIT EMBLEM is open): picture (922, 0), undo (922, 64), colours (944, 0); RGB table
  `0x80185CA0` (existing row). The editor is the same code as MoA's (`menus-screens.md` §2m, twins in
  `menus-screens-pp.tsv`).

## 4. What this means

- **0.6 netplay colours / emblem**: per player send pattern, scheme, 48 paint bytes and the 2,080 emblem bytes
  (exactly the link exchange's content). On arrival: player 2's colours and emblem have to end up in P2's VRAM slots
  (rows 495–503, (560, 384), (256, 511)); the simplest is to do what link does: put them in the player 1 slots, build
  with `0x80073324` / load the pattern set, then the game's own swap moves them to player 2.
- **0.7 Extra Garage / MoA AC import**: a MoA AC's paint record is byte for byte the same layout; only the pattern
  colour sets move (MENU_TIM 26 → 68 base). A MoA emblem is the same 2,080 bytes.
- **Launcher previews**: rows and order already match (`menus-screens.md` §2l "For the launcher").

## Tests (added to `ROUND1.md`)

- **#304** paint bytes: in the garage, EDIT COLOR → HEAD → BASE, raise R by 1: byte `0x800342C0` goes up by 1;
  ARMS → JOINT changes `0x800342C0` + 24 + 9. DEFAULT puts back (32, 36, 28) …
- **#305** PP colour sets: pick pattern WOODLAND, scheme 3: the disc read should be MENU_TIM entry 75 (68 + 4 + 3).
- **#306** fight colours come from VRAM: start a VS fight, then (memory edit) change `0x800342C0`: the AC in the
  fight does not change colour; in the menu after the fight it does once a colour page rebuilds.
- **#307** emblem in VRAM: VRAM viewer at (544, 384) shows the emblem in the garage; in VS the second player's at
  (560, 384).

## Handed over

- Build chat / netplay: §4 recipe; the builder `0x80073324` and pattern loader `0x80080044` are menu routines
  (FDAT 201), so a netplay hook has to run them while the menu is loaded (as link does), not inside a fight.
