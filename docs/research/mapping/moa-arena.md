# Master of Arena's arena ladder on Phantasma's arena screen

Built 2026-12-17 (`tools/arenaimport/moa_arena_pack.py`, `game/acg_moa_arena.c`). Discs: Phantasma USA
(SLUS-00670), Master of Arena USA disc 1 (SLUS-01030). Builds on `ai.md` §3 / §3a, `arena-prizes.md`,
`content-data.md` §3–§5 and `menus-screens.md` PP-5.

## In plain words (for the owner)

- On the arena screen, **R1 steps forward and L1 back through the ladders**: Phantasma's, Master of Arena's main
  arena, then MoA's eight **Ex Arenas** (Humanoid, Four Legs, Reverse, Caterpillar, Champion, Guest, FromSoft,
  Master). The header's CHALLENGE word shows which one you are on (**MoA ARENA**, **HUMANOID**, **GUEST** …).
- **Ex Arenas are shorter lists** (9, 15, 30 or 19 Ravens, section 1b). You start on the line under the last
  Raven; the rest of the list is empty and the cursor stops at your line. Each has its own Ravens, ACs, AI
  settings, prize money, descriptions, emblems and portraits, and **its own rank** (a `ladder.txt` in its own
  folder).
- **Leg rules** (owner, 2026-12-17): the four leg Ex Arenas keep MoA's rule. Humanoid takes only two-legged
  ACs, Four Legs only four-legged, Reverse only reverse-joint, Caterpillar only caterpillars. With other legs,
  ✕ on that list shows a short message ("Four legs only.") instead of the opponent panel, so no fight can start;
  you can still look through the list. Change legs in the garage and come back. MoA's unlock order is not
  enforced: all eight Ex Arenas are open from the start.
- MoA's main arena has **49 Ravens, the same number as Phantasma's ladder**, so it fits the screen line for line:
  their names, their ACs, their own AI settings and MoA's prize money.
- **The two ladders keep separate ranks.** Phantasma's rank is the one in your memory card save. MoA's is kept
  in a small file beside the content pack (`content/moa-arena/ladder.txt`), so for now it is one MoA ladder per
  PC, not per save.
- **The opponent panel is MoA's too** (added 2026-12-17): ✕ on a MoA Raven shows that Raven's own description,
  emblem and pilot portrait from your MoA disc, and your own line shows MoA's text for your rank and MoA's
  player portrait. Both games use the same picture sizes and screen places, so they fit without any change.
- **Prize parts**: MoA's 10 main-arena prize parts are all parts Phantasma doesn't have yet (AN-891-S,
  B-PT000, HD-H10 …), so for now they pay money only. Once MoA's parts are in the game, the same tool lists them
  and the game hands them out (without the prize picture, see below).
- Everything comes from your own discs on your PC; nothing from the discs is in the repo.

## 1. How the two rosters line up (data, code)

MoA arena *a*: count `0x800D5A08`[a], first ranker `0x800D5A14`[a]; the arena's `MENU_TIM.T` block starts at
entry 140 + 4·start + 4·a and holds 4·count picture / text entries, then builds, names, rewards, AI records.
Main arena (a = 0): entries **340 builds (64 B × 50), 341 names (24 B × 100), 342 rewards (8 B × 50), 343 AI
(36 B × 50)**. Its names are **pairs (pilot, AC)**, same as Phantasma's 482; pair 49 is empty, so **49 Ravens**
(opponent numbers 0–48), exactly Phantasma's 49 + the player. MoA's list is the same order top first (new game
clears the hide flags `0x8004B5D6` + 0x36…, so nothing is hidden at the start).

| What | Phantasma | MoA main arena | Converted how |
|---|---|---|---|
| Names | MENU_TIM 482, '>'-ended | 341, 0-ended | terminator → '>' |
| Prizes | 483, 50 × 8 (money, prize id 0–8) | 342, same record (prize id 0–22) | money copied; prize id → 0xFFFF, part given by our hook |
| Builds | 382, 50 × 64 | 340, same record | part numbers matched **by part name** in the two discs' part tables (back weapons ≥ 17 come out one lower, as `content-data.md` 1a says); a part Phantasma lacks gets a stand-in of the same kind |
| AI | arena engine table `0x8008E498`, 49 × 60 | 343, 50 × 36 | shared fields copied (below); behaviour tuning from Phantasma's record for the same number |

**AI record (60 B) made from MoA's (36 B)**: +0x00–0x0A ← MoA +0x00–0x0A (Human PLUS, desires A/B/C, re-roll,
spreads, +8, blade lunge, blade gate); +0x0C ← MoA +0x10, +0x0E ← MoA +0x12; +0x10 tracking ← MoA +0x0B;
+0x11 reaction delay ← MoA +0x0C (ai.md §3 column "MoA-US off"). +0x12 … +0x3B (behaviours 4–7, 12–14) stay
Phantasma's record n. MoA's fire chance, shot dodge and desperation (+0x0D–0x0F) have no Phantasma field. `guess`
where ai.md marks the pairing `?` (+0x11 ← +0x0C).

On the player's discs (2026-12-17): 39 of 49 builds change only in back-weapon numbers; the one name mismatch
(core XXA-S0 / XXA_S0) is the same part; **no MoA-only part is fitted by any main-arena Raven**, so no stand-ins
are in play today. All 10 part prizes are MoA-only parts.

## 1a. The opponent panel: where the pictures and texts are (data, code)

Both games keep four groups of 50 entries per arena in `GG/MS/MENU_TIM.T` (archive 4), in the same forms:

| Group | Phantasma entry | MoA main arena entry | Form (same on both discs) |
|---|---|---|---|
| Description | 232 + n | 140 + n | 1 sector of text, lines end CR LF. PP ends the text with `>` (then CR LF, ^Z); MoA with 0 |
| Emblem | 282 + n | 190 + n | TIM, 16 colours, 64 × 64 at VRAM (960, 0), colours at (336, 240); 2,112 bytes used of 2 sectors |
| Portrait | 332 + n | 240 + n | TIM, 256 colours, 120 × 128 at VRAM (960, 64), colours at (0, 511); 15,904 bytes used of 8 sectors |
| The player's text | 432 + line | 290 + line | as description; line 0 = top of the ladder … 49 = bottom |

MoA arena *a*: the four groups start at block (§1), block + N, block + 2N, block + 3N (N = the arena's count).
Slot 49 of each group is not an opponent: **description 49 is the top Raven's text once he is beaten** (PP 281
"A good fight, you are now the top ranked AC…"; MoA 189 "I FELL I FELL…"), **portrait 49 is the player's**
(PP 381, MoA 289), emblem 49 is unused (MoA's is empty; the player's emblem is copied from its place in VRAM).

Code, PP menu FDAT 201 (MoA menu FDAT 206 in brackets), list input `0x800AEEA8` on ✕ at `0x800AF1F0`
(`0x800BD5C0`…): n = list record +8 of the line under the cursor (list at task +0x7C+0x34, 12 bytes a line;
50 = the player).

- n ≠ 50: text = **`0x800AF46C(entry)`** (`0x800BDE88`) with 232 + n — or **281 when n = 0 and the line is
  not 0** (he has been beaten); the buffer pointer is kept at task +0x7C+0x3C and drawn by `0x8005A6EC`. Then
  **`0x8004F4D4(4, 282 + n)`** and **`0x8004F4D4(4, 332 + n)`** (`0x800586A0`).
- n = 50 (the player): text 432 + line, the emblem area is filled from VRAM (no read), portrait 381.
- `0x800AF46C`: lookup `0x800168A0(4, entry, info)` → size, buffer from the menu allocator `0x8004F0C4(size)`,
  queued read `0x800167A0(16, info, size, buffer, 0)` (no callback), returns the buffer.
- `0x8004F4D4(archive, entry)`: the same with size + 4 and callback **`0x8004F900(buffer)`** = TIM into video
  memory (`0x8004EA78`), DrawSync, free the buffer.
- The panel states wait for the read queue to drain (`0x8004F860`) before they draw.

Status: code + data, both discs read side by side; the MoA rule for "top Raven beaten" was read at
`0x800BD628` (same shape as PP's).

**Tested headless 2026-12-17** (sandbox build from the disc packs, new game): MoA ladder → ✕ on Gryphon, Flipper,
No Problem and the player's own line shows MoA's text, emblem and AC picture; Phantasma's ladder still shows
its own (Danger / Wasp) after flipping back and forth; stage picker, a MoA fight and the return to the list work
with the panel open again afterwards. Not seen: the "top Raven beaten" text (needs the top of the ladder).

## 1b. The Ex Arenas (data; added 2026-12-17)

MoA's nine arenas share one layout (§1, §1a) and differ only in size. **Each arena keeps its last slot for the
player**: that slot's emblem is empty, its portrait is the player's, its description repeats the top Raven's text
(Master: "He lost, but the battle will live on…", the "beaten" text), and the own-text group has one text per
line including that last one. Some arenas give the slot a place-holder name ("Bipedman 10", "MagMan 31", "From
Man 10"); Champion leaves it empty. So an arena of *count* slots has **count − 1 Ravens**:

| MoA arena | Header word (ours) | Slots | Ravens | MENU_TIM block | Top prize (MoA part) |
|---|---|---|---|---|---|
| 1 Humanoid legs | HUMANOID | 10 | 9 | 344 | LN-S3 |
| 2 Four legs | FOUR LEGS | 10 | 9 | 388 | LF-TR-0 |
| 3 Reverse joint legs | REVERSE | 10 | 9 | 432 | LB-H230 |
| 4 Caterpillar | CATERPILLAR | 10 | 9 | 476 | LC-HTP-H5 |
| 5 Champion | CHAMPION | 16 | 15 | 520 | SP-ABS_Re |
| 6 Guest | GUEST | 31 | 30 | 588 | WRR-10 |
| 7 FromSoft | FROMSOFT | 10 | 9 | 716 | WR-RS7 |
| 8 Master | MASTER | 20 | 19 | 760 | P77-ST (+ HD-12-RADAR, WG-FGI-00, AW-R/4 lower down) |

MoA's own arena names are at `0x800D5A20` (20 bytes each, MoA menu FDAT 206), the rule lines ("Humanoid Legged
ACs only." …) right after. All 12 Ex Arena part prizes are MoA-only parts, so today they pay money only.

**How a short list sits on Phantasma's 50-line screen** (no rewrite of the builder was needed): the builder
`0x800AE59C` puts opponents 0 … rank − 2 above the player and rank − 1 … 48 below, always 50 lines. An Ex Arena of
N Ravens uses opponent numbers 0 … N − 1 and **starts at rank N + 1**, so the player's line comes right after the
last Raven; names N … 48 are empty ('>'), so the lines below are blank. The list input `0x800AEEA8` moves the
cursor inside a 6-line window (cursor task +0xC2 0–5, top task +0xC3 0–44, no wrap-around); our wrap puts the
cursor back when it would land past line N. The panel's special slot 49 (text "top Raven beaten", the player's
portrait) is filled from the arena's last slot.

**AI**: Phantasma's behaviour tuning for Raven n of N comes from Phantasma's record round(n · 48 / (N − 1)), so
an arena's Ravens spread from Phantasma's top record to its last (`guess`: MoA has no such fields).

Stand-ins in play today (parts Phantasma lacks, until MoA's parts work is merged and the pack is rerun with
`--keep-moa-only`): Caterpillar 1 core; FromSoft 12 parts; Master 6 parts. The tool prints each one.

**Leg rule** (code, ours): `arena.txt` carries `legs H|F|R|C` for Ex Arenas 1–4. The list-input wrap, on a
confirm press (`0x8019CEA8` bit 0x40), reads the player's leg part number (build `0x800342B4` +0x0B) and the
first letter of that part's kind text in the menu's leg table (`0x800B6B9C` + 72·n + 18: HUMANOID LEGS, FOUR
LEGS TYPE, REVERSE JOINT, CATERPILLAR). On a mismatch it marks the press used (`0x8019CE90`) and opens the
menu's own message box, the one the prize money uses: `0x8005BBCC(task, state after, text a, text b, 0x50, 0,
6)` with the task parked in the idle state `0x8004EA24`; the box sets "state after" (the list input) when it is
dismissed. Text a ends in 0, text b in '>'. Our text sits in the unused tail of the names buffer (+0xA00).
Tested headless: Four Legs refuses a humanoid AC and lets a four-legged one in; Humanoid the other way round.

## 2. Hooks (Phantasma menu FDAT 201 unless said)

| Where | Kind | Does |
|---|---|---|
| `0x800AE330` opener | pre | new screen: forget the buffers; header text if MoA is chosen |
| `0x800AE59C` list builder | wrap | before: the chosen ladder's rank + beaten flags into RAM (a fight that just ended books into its own ladder); after, once the files are in (state moved on): names / prizes buffers (task +0xAC / +0xA8) ← chosen roster, Phantasma's copies kept |
| `0x800AEEA8` list input | wrap | L1 / R1 newly held (`0x8019CEA4`): next / previous ladder, swap rank state, state ← builder (list rebuilt next frame), frame's input used up. Otherwise the game's own input runs, then the cursor is kept off an Ex Arena's blank lines |
| `0x800AF418` exit to hub | pre | Phantasma's rank back into RAM, MoA's written to `ladder.txt` |
| `0x800B13C0` launch | pre | a MoA fight is marked; Phantasma's rank back into RAM for the fight and the hub |
| `0x800B1538(builds, n)` | pre | build buffer (MENU_TIM 382 copy at task +0xB4) ← MoA builds, before textures / compile read it |
| `0x800AE84C` payout | pre | MoA part prize (arena.txt `prize` line) → owned + 1; the game pays the money |
| `0x800AF46C(entry)` panel text | replace (MoA ladder only) | entry 232–281 / 432–481: a buffer from `0x8004F0C4(2048)` holding MoA's text (`text.bin`), returned as the game would; no disc read |
| `0x8004F4D4(4, entry)` picture | replace (MoA ladder, arena screen open, entries 282–381 only) | buffer from `0x8004F0C4`, MoA's TIM (`emblems.bin` / `portraits.bin`) copied in, then the game's own `0x8004F900(buffer)` |
| arena engine FDAT 205 `0x8004DDBC` AI setup | pre | MoA fight: table slot n (`0x80042AEC`) ← MoA's converted record |

The payout state is only entered on the **first** win over an opponent (the builder checks the beaten flag), so a
prize can't be paid twice. The header word is `0x8004BDF0` ("CHALLENGE", 12 bytes): written only while it holds
the expected text.

## 3. Open / next

- **Ex Arena unlock order**: MoA opens the Ex Arenas step by step; here all are open. The leg rules are in
  (§1b). While the rule is broken ✕ is refused on every line, so the opponent panels can't be read there.
- **Ex Arena rank numbers**: the screen numbers lines 1 … 50, so the blank lines under an Ex Arena still exist
  (just not reachable).
- **Prize picture** (484 + id, MoA 844 + id) is not served yet: MoA part prizes are given without the picture
  window. The panel hooks above show the way (the prize window also loads through `0x8004F4D4`).
- The panel hooks sit on the menu's own two loaders, not on the exe's disc queue (`0x800168A0` / `0x800167A0` /
  `0x8001674C`), because the MoA parts work (`game/acg_parts.c`) already hooks those and one address takes one hook.
- **MoA ladder rank in the save**: now a file per PC. A spare save field or a sidecar per card slot would tie it
  to the save.
- MoA's prize parts need MoA's parts in Phantasma's tables first (`content-data.md` §5).
