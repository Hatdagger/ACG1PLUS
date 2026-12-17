/* Armored Core 1 story progress in its own save block (owner decision 9.4, docs/research/ac1/import-outlook.md §9:
 * "AC1 story progress gets its own block in the save's unused space, apart from Phantasma's").
 *
 * Where it lives:
 *   - On the memory card: in the same 8 KB card block as the Phantasma save, right after the 3,968 bytes
 *     (0xF80) the game itself writes and reads. 512 bytes at block +0xF80. The game never touches those bytes.
 *   - In the program: one AcgAc1Progress record (below), filled by LOAD, written by SAVE, cleared by NEW GAME.
 *   - While an AC1 mission runs: the Raven ranking record (64 bytes) also sits in game memory at
 *     ACG_AC1_RAVEN_WINDOW, the last 64 bytes of the missions engine's code room. The AC1 converter points
 *     AC1's address for that record (0x80049E70 .. 0x80049EAF) there, so mission code reads and writes it
 *     as on AC1 instead of landing on Phantasma's arena record (0x80043A78).
 *
 * Old saves (made before this block existed) have no block: they read as "AC1 not started" (all zero).
 * Project Phantasma USA addresses; every hook checks its code words first. Stands aside during netplay.
 */
#pragma once

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* AC1's own layouts (docs/research/ac1/records.md §4, import-outlook.md §5). */
typedef struct AcgAc1Progress {
    uint8_t table[0x78];   /* AC1 mission table T+0x00 .. +0x77 (AC1 0x80041B10, save +0xC58) */
    uint8_t raven[0x40];   /* AC1 Raven ranking record 0x80049E70: u32 own entry + 15 u32 rivals (save +0xD08) */
    uint8_t mail[0xC4];    /* AC1 mail block S+0x00 .. +0xC3 (AC1 0x80049EC8, save +0xD4F) */
} AcgAc1Progress;

/* The card block: 512 bytes at save block +0xF80. */
#define ACG_AC1_BLOCK_AT     0xF80u
#define ACG_AC1_BLOCK_BYTES  0x200u

/* The mission-time copy of AcgAc1Progress.raven, in game memory (end of the code room 0x80097A38 .. 0x800A5237).
 * tools/ac1import/mission_code.py maps AC1 0x80049E70 + k to ACG_AC1_RAVEN_WINDOW + k and keeps converted
 * mission files below ACG_AC1_WINDOW_FROM. */
#define ACG_AC1_WINDOW_FROM  0x800A51F0u   /* 8-byte marker, then the record */
#define ACG_AC1_RAVEN_WINDOW 0x800A51F8u
#define ACG_AC1_WINDOW_END   0x800A5238u

/* The record. Before returning it, a live mission copy of the Raven record is read back into it. */
AcgAc1Progress* acg_ac1_progress_get(void);
/* Call after changing the record: the mission copy (if one is live) gets the new Raven record, and the
 * block counts as started. */
void acg_ac1_progress_dirty(void);
/* All zero, "not started" (new game). */
void acg_ac1_progress_reset(void);
/* 1 once anything was stored (a mission wrote it, a story rule changed it, or a save brought it). */
int acg_ac1_progress_started(void);

/* Card block in / out (512 bytes). from_card returns 1 if the bytes were a good block (and took it), 0 if not
 * (then the record is reset: an old save). to_card always fills all 512 bytes. */
int acg_ac1_block_from_card(const uint8_t* block);
void acg_ac1_block_to_card(uint8_t* block);

/* For the missions loader (acg_mission_files.c): an AC1 mission's code has just been loaded -> put the Raven
 * record in the window. Any other loader call -> read the window back first; `ends` = the call will overwrite
 * the window or starts something else (the window is closed). */
void acg_ac1_window_open(void);
void acg_ac1_window_sync(int ends);

#ifdef __cplusplus
}
#endif
