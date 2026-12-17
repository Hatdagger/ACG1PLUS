# MISSION SELECT (free play)

Pick any mission of the three games in the launcher and play it straight away, away from the story.

## How it works
- **Launcher** (`launcher2/src/missions.*`, page in `menu.cpp`): MISSION SELECT on the main menu. One list per
  game (LEFT / RIGHT or L1 / R1): Project Phantasma 0-16, Master of Arena 0-19, AC1 slots 1-49 (not the
  placeholder 0 or the omitted 16, 29, 39). Phantasma's missions are always ready (the disc); a Master of Arena
  or AC1 mission is ready when its pack in `RecompData/content/<moa|ac1>/` lists its code and map
  (`a2-e<5k>.bin`, `a2-e<5k+4>.bin`) and the common file. Otherwise the row says NOT READY and why. X picks the
  AC: the starting AC or one from a save on memory card 1.
- **Hand-over**: `ACG1PLUS_START=mission`, `ACG1PLUS_START_MISSION=<engine number>` (PP n, MoA 20 + n,
  AC1 50 + slot), plus `_CARD` / `_SAVE` when a save's AC was picked.
- **Game** (`game/acg_quick_start.c`): at the first title open it sets up SCENARIO, puts the AC in the garage
  (the save as LOAD GAME does, or the starting AC), then replays the garage TEST launch (`0x80070BC8`) with the
  mission's number in player block 1 +0x25D (`0x80042745`) instead of 19, slot `0x80043108` = -1, the mission's
  music (`0x8003BC85`, PP's from scenario.md §4b, 0xFF for the others), compile `0x8009A238(0)`, leave the menu
  `0x8005C5E4`. No "back from TEST" flag. The test switches (`test-slot.txt`, `test-mission.txt`) stand aside.
- **After the mission** (menu start `0x80098EF0`): the title flag `0x8003BCD6` is set so no results / hub of a
  half-set-up save run, and, started by launcher2, the game closes (`acg_escape.c`) so the list comes back.
  Nothing is saved.
- **Loading picture** (exe `0x80012B04`): before a mission the exe shows RTIM (number + 40). Phantasma has 63
  pictures for its own missions; MoA and AC1 numbers get RTIM 61 (NOW LOADING) instead of a wrong picture or a
  read past the end.

## Needs
- Master of Arena missions need the MoA loader (PR #97). Without it, engine numbers 20-39 load from the
  Phantasma disc and hang on the loading screen. The launcher only lists them as ready when a MoA pack exists,
  which only #97's converter makes.

## Sandbox runs (2026-12-17, test image from the disc packs, headless)
| Mission | Result |
|---|---|
| PP 0 | starts in the mission; pause, abort, results, then the title |
| PP 3 (windowed, as launcher2 starts it) | after abort and results the game closes: "free-play mission over" |
| AC1 1 (engine 51), AC1 27 AC Battle (77) | start from the pack and play |
| MoA 0 (20), MoA 15 (35), with #97 applied | start from the pack and play |
| engine 17 | refused: the title opens (`acg.start.mission_bad_number`) |
| unreadable save | the starting AC (`acg.start.mission_save_unreadable`) |

Not run: a save's AC (no save on the test card); a win (results with credits shown, but nothing kept).
