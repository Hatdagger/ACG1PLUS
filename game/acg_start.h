/* The launcher's start choice, handed to the game side (ladder 0.3).
 *
 * The launcher (launcher2) starts the game as its own program, so the choice
 * travels in the environment, like ACG1PLUS_LAUNCHER and FULL BOOT do:
 *
 *   ACG1PLUS_START            title | new | load | vs | mission   (missing: normal boot)
 *   ACG1PLUS_START_FULL_BOOT  1 = keep the logos and the intro movie
 *   ACG1PLUS_START_CARD       load: full path of the memory card file
 *   ACG1PLUS_START_SAVE       load: the save's file name on that card
 *   ACG1PLUS_START_MISSION    mission: the engine number to play (acg_mission_files.h);
 *                             with _CARD and _SAVE the mission is played with that save's
 *                             AC, without them with the starting AC
 *
 * game/acg_quick_start.c acts on it when the game would open its title screen
 * for the first time (docs/research/mapping/direct-starts.md):
 *
 *   ACG_START_LOAD   LOAD GAME: the save goes into memory and the hub opens
 *   ACG_START_NEW    NEW GAME: straight to the game's name entry
 *   ACG_START_VS     VERSUS: straight to the game's VS menu
 *   ACG_START_MISSION  MISSION SELECT (free play): the picked mission starts at
 *                    once; when it ends, the game goes back to the launcher (or
 *                    to the title when no launcher started it). Nothing is saved
 *   ACG_START_TITLE  LAUNCH GAME: the title screen; the logos and intro movie
 *                    are skipped unless full_boot is set
 *   ACG_START_NONE   the game boots as it always has
 *
 * acg_start_set() is the same hand-over for a launcher inside the game's
 * program (the old in-game menu, launcher/moa_menu.inc). Offline only: nothing
 * happens while netplay is active.
 */
#ifndef ACG_START_H
#define ACG_START_H

#ifdef __cplusplus
extern "C" {
#endif

enum {
    ACG_START_NONE = 0,
    ACG_START_LOAD = 1,
    ACG_START_NEW = 2,
    ACG_START_TITLE = 3,
    ACG_START_VS = 4,
    ACG_START_MISSION = 5
};

/* What Phantasma's LOAD reads from a save: the first 3,968 bytes of its block. */
#define ACG_SAVE_BYTES 3968u

/* Set the next start. `save` (ACG_SAVE_BYTES, copied) is needed for
 * ACG_START_LOAD and ignored otherwise. full_boot only matters for
 * ACG_START_TITLE. Returns 0 (and sets ACG_START_NONE) if a LOAD has no save
 * or the save doesn't check out. */
int acg_start_set(int mode, int full_boot, const unsigned char* save);

/* MISSION SELECT: set the mission (engine number) the next ACG_START_MISSION
 * start plays. Returns 0 if the number is not a mission: Phantasma 0-16, Master of
 * Arena 20-39, AC1 50-119 (game/acg_mission_files.h). */
int acg_start_set_mission(unsigned number);

/* 1 while a MISSION SELECT (free play) start is in charge: from the start until
 * the menu comes back after the mission. Story code (mission lists, chapter,
 * rewards, the test switches) leaves those missions alone. */
int acg_free_play_active(void);

/* Checks a save block the way Phantasma's LOAD does: the "SC" card header and
 * the checksum (the word at +512 = the sum of the 3,288 bytes from +560).
 * 1 = the game would load it. */
int acg_start_save_ok(const unsigned char* save, unsigned bytes);

#ifdef __cplusplus
}
#endif

#endif
