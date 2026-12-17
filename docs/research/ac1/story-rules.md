# AC1 story rules: what AC1's menu does around a mission

Read from AC1 USA (SCUS-94182) FDAT 201 (menu module, loaded at `0x8004ADA0`), December 2026, with
`tools/xdisc/ac1_dis.py`. Mission table **T = `0x801F3750`** (PP `0x80186A40`), its saved copy `0x80041B10` (PP
`0x80043108`); same header layout as PP (`../mapping/scenario.md` §4a). Built as `game/acg_ac1_story.c`; how it
runs in the hub: `../../ac1-story.md`. Status words as elsewhere: `code` = read in the code.

## 1. New game (`0x80086EC8`) `code`

T+0 = 0, T+1 = −1, chapter T+2 = 0, T+3 = 0, **story mode T+4 = 1**, T+5 = 0, T+6 = T+8 = 0, the 15 rival growth
words T+0x0A … +0x26 = 0, launches T+0x2C = **1**, score T+0x28, successes, failures = 0, all 64 flags = 0, the
shown list T+0x84 = −1. The Raven record `0x80049E70` (64 bytes: own points + 15 rival words) is seeded by
`0x800B1F20`: words 1 … 15 from a 15-word table at FDAT 201 `0x800BE0C8`, word 0 = 0. The converter copies that
table into the pack (`ravens.bin`), so no numbers are in this repo.

## 2. Mission list (`0x80086FFC`) `code`

For slots 0 … 63, in story mode (T+4 = 1):
- window (MIS.T 0 +0x000, 4 bytes per slot): lo ≤ chapter ≤ hi (signed);
- **slot 17** "Guard Wharf Warehouse": skipped while part **122** (AC1 owned index; RZT-333, the mission's prize,
  PP index 201) is owned or in the shop (`0x80031B0E`, `+0xA0`);
- **slot 27** "AC Battle": skipped when slot 8 "Guard Freight Train" failed and was never won (flag bit 2 set,
  bit 1 clear); **slot 50** (the other "AC Battle", engine 60) is offered only in that case;
- **from chapter 26**, the window's third byte ("side") is checked against the score T+0x28:
  score > 0 → side 0, 1 or 2; score < 0 → side 0, −1 or −2; score = 0 → side 0, 1, 3 or −1. This is how the
  late branches (20 / 23, 21 / 22, 41 / 43) are chosen;
- not completed (flag bit 1 clear). Failed missions stay on the list while their window lasts.

Free mode (T+4 ≠ 1): every slot whose window lo ≠ −1. If nothing is offered the chapter moves on by one (wrapping
at 64) and the list is built again; story mode stores the chapter it stopped at. Going all the way round calls the
new-game routine (not copied: `acg_ac1_build_list` returns an empty list instead).

## 3. Accept (`0x8008A558`) and launch (`0x8008A698`) `code`

- Accept: flag bit 0 (for 48 or 49, on both); the first time only, advance pay (MIS.T 0 +0x900) to the credits
  `0x80039CA4`, capped at 99,999,999. Same as PP.
- Launch: T+0 = slot, T+1 = −1, launches + 1 (cap 999); T+6 = u16 at +0x13C0 (Raven points for a win), T+8 = u16 at
  +0x1440 (for a loss). **Rival growth**, rival r = 14 … 0: points = T+6 × (0x8000 + (0x4000 − rand()) / 4) / 0x8000
  (±12.5 %); chance = byte at **+0x14C0 + 64 r + chapter**, compared as `rand() < chance × 0x7FFF / 256`: full
  points if so, a tenth if not; into T+0x0A + 2 r. Score step T+5 = s8 at **+0x1380** (PP never sets it: its
  table is there but unused). **Chapter + 1 at launch, except slots 21, 22, 47, 48, 49**; wrap at 64. Then engine
  number (+0xB00) to `0x800411F8`, music (+0xB40), reward (+0xA00) to `0x8004860C`, and the AC's value.

So in AC1 the chapter counts missions *taken*, won or lost; PP's counts wins (PP `0x80085854` adds 1 on a win).

## 4. Back from the fight (`0x80086838`) `code`

Restores T from the saved copy; result word `0x80048610` (PP `0x8003BF28`), 0 = success.

**Won:** story mode and slot 21, 22, 47, 48 or 49 → chapter + 1. Flag bit 1 (48 and 49 together). Successes + 1
(cap 999). `0x800867C4`: every slot 1 … 50 except 16, 29, 39 completed → byte `0x80039D22` = 1. Gift parts, owned
count 1 when neither owned nor in the shop: **slot 2 → part 30 (LN-SSVT), slot 13 → 80 (SP-SAP), slot 36 → 82
(SP-AXL)** (import-outlook §5 had all three after slot 2). Story mode: slot 26 → Raven word 8 = 0, slot 27 → word
3 = 0, slot 47 → word 13 = 0 (rivals beaten for good); Raven points word 0 += T+6 + destruction tally
`0x80048614` (PP `0x8003BF2C`, which PP never reads); score += T+5.

**Lost:** flag bit 2 (48 and 49 together), failures + 1; story mode: Raven points += T+8, score −= T+5.

**Both, story mode:** chapter ≥ 11 → shop stock 1 for parts 31, 40, 55, 60 (LN-3001, LN-D-8000R, LFH-X5X,
LC-MOS4545); chapter ≥ 21 → stock 2 for 99, 112, 115 (WM-L201, WC-LN350, WC-XC8000); each only if neither owned
nor in stock. Every rival word that isn't 0 grows by its T+0x0A + 2 r. Then T+0 = −1, saved T+0 = −1.

Part numbers are AC1 owned-count indices (`0x80031A94`, stock `0x80031B34`); `acg_ac1_part_to_pp()` turns them
into PP's (content.md §3 bases and id moves; it gives the same answers as the converter's hidden-part table).

## 5. The end of the story `code` + `guess`

Won 48 → the engine's chain starts 49 (`game/acg_mission_chain.c`). The ending path (`0x8009BA90` …,
`0x8004FDF4`) stores 0 into the saved T+4 (`0x8004FE48`): story mode ends and free mode starts, like PP's ending.
Which result value and missions lead there (`0x8009BB20` tests the result word for 2) is not fully read: the hub
side switches to free mode when "Destruction of Ravens" (engine 49) is won (`guess`, until the endings are
done, decision §9.3). AC1 shows no results screen for 48 and 49; PP's engine shows one for each, so the hub side
gives the chained mission its own reward (0) instead of 48's a second time.

## 6. What a whole story looks like (host test)

`tools/ac1import/test_story.c` plays the rules with the real table: winning everything takes 35 missions
(chapter 0 → 37) and ends 21, 47, 48 → 49; losing some repeats missions but still reaches 48 → 49; over a few
routes every slot with a window is offered except one side of the either-or picks.
