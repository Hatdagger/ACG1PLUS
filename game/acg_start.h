/* The launcher's start choice, handed to the game side (ladder 0.3).
 *
 * The launcher (launcher2) starts the game as its own program, so the choice
 * travels in the environment, like ACG1PLUS_LAUNCHER and FULL BOOT do:
 *
 *   ACG1PLUS_START            title | new | load | vs   (missing: normal boot)
 *   ACG1PLUS_START_FULL_BOOT  1 = keep the logos and the intro movie
 *   ACG1PLUS_START_CARD       load: full path of the memory card file
 *   ACG1PLUS_START_SAVE       load: the save's file name on that card
 *
 * game/acg_quick_start.c acts on it when the game would open its title screen
 * for the first time (docs/research/mapping/direct-starts.md):
 *
 *   ACG_START_LOAD   LOAD GAME: the save goes into memory and the hub opens
 *   ACG_START_NEW    NEW GAME: straight to the game's name entry
 *   ACG_START_VS     VERSUS: straight to the game's VS menu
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
    ACG_START_VS = 4
};

/* What Phantasma's LOAD reads from a save: the first 3,968 bytes of its block. */
#define ACG_SAVE_BYTES 3968u

/* Set the next start. `save` (ACG_SAVE_BYTES, copied) is needed for
 * ACG_START_LOAD and ignored otherwise. full_boot only matters for
 * ACG_START_TITLE. Returns 0 (and sets ACG_START_NONE) if a LOAD has no save
 * or the save doesn't check out. */
int acg_start_set(int mode, int full_boot, const unsigned char* save);

/* Checks a save block the way Phantasma's LOAD does: the "SC" card header and
 * the checksum (the word at +512 = the sum of the 3,288 bytes from +560).
 * 1 = the game would load it. */
int acg_start_save_ok(const unsigned char* save, unsigned bytes);

#ifdef __cplusplus
}
#endif

#endif
