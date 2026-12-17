/* Armored Core 1's story rules, for AC1 missions played from Phantasma's hub.
 *
 * What AC1's own menu (AC1 FDAT 201) does around a mission, rewritten as plain functions over AC1's progress
 * (the mission table header and the Raven record; acg_ac1_save.h keeps them in the save). Nothing here touches
 * guest RAM, so the same code runs in the game and in the host test (tools/ac1import/test_story.c).
 *
 * Read from AC1 FDAT 201 (USA, SCUS-94182) in December 2026; docs/research/ac1/story-rules.md has the details:
 *   new game     0x80086EC8   table cleared, T+1 = -1, story mode on, T+0x2C = 1
 *   mission list 0x80086FFC   window lo <= chapter <= hi, not completed, plus three special rules (slot 17, the two
 *                             AC Battles 27 / 50, the alignment byte from chapter 26); the chapter moves on until
 *                             something is offered
 *   accept       0x8008A558   flag bit 0 (48 and 49 together), advance pay
 *   launch       0x8008A698   T+0 = slot, launches + 1, T+6 / T+8 / T+5 from the table, rival growth, chapter + 1
 *                             (not for the last missions 21, 22, 47, 48, 49)
 *   return       0x80086838   won: bit 1, successes, chapter + 1 for the last missions, gift parts after 2 / 13 /
 *                             36, Raven points; lost: bit 2, failures; both: chapter-11 and -21 shop parts, rivals
 *
 * The mission table copy (`mt`) is AC1's MIS.T entry 0, 8,192 bytes, as the converter writes it into the pack
 * (tools/ac1import, ac1/missions.bin). Offsets in it are the entry's own (scenario.md §4b).
 */
#pragma once

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* Header offsets (AC1 T+x, the same layout as Phantasma's T; mapping/scenario.md §4a) */
#define AC1T_SLOT        0x00   /* s8 slot being played, -1 none */
#define AC1T_ACCEPTED    0x01   /* s8 slot just accepted, -1 none */
#define AC1T_CHAPTER     0x02   /* s8 */
#define AC1T_STORY       0x04   /* s8, 1 = story mode */
#define AC1T_SCORE_STEP  0x05   /* s8, from the table at launch */
#define AC1T_WIN_POINTS  0x06   /* u16 Raven points for a win, from the table at launch */
#define AC1T_LOSE_POINTS 0x08   /* u16 Raven points for a loss */
#define AC1T_RIVAL_GROW  0x0A   /* 15 x u16, rival r's points for this mission */
#define AC1T_SCORE       0x28   /* s32 */
#define AC1T_LAUNCHES    0x2C   /* u32 */
#define AC1T_WINS        0x30   /* u32 */
#define AC1T_LOSSES      0x34   /* u32 */
#define AC1T_FLAGS       0x38   /* 64 x u8: bit 0 accepted, bit 1 completed, bit 2 failed */
#define AC1T_SIZE        0x78

/* MIS.T entry 0 offsets */
#define AC1MT_WINDOWS    0x000  /* 64 x {lo, hi, alignment, 0xFF} */
#define AC1MT_ADVANCE    0x900  /* 64 x u32 */
#define AC1MT_REWARD     0xA00  /* 64 x u32 */
#define AC1MT_ENGINE     0xB00  /* 64 x u8 */
#define AC1MT_MUSIC      0xB40  /* 64 x u8 */
#define AC1MT_SCORE_STEP 0x1380 /* 64 x s8 */
#define AC1MT_WIN_POINTS 0x13C0 /* 64 x u16 */
#define AC1MT_LOSE_POINTS 0x1440 /* 64 x u16 */
#define AC1MT_RIVAL_ODDS 0x14C0 /* 15 x 64 u8: chance (/256) that rival r has a full mission at chapter c */
#define AC1MT_SIZE       0x2000

#define AC1_SLOTS 64
#define AC1_RAVENS 15

/* Parts as AC1 numbers them (owned-count / shop-stock index, content.md §3). The game side turns them into
 * Phantasma's index with acg_ac1_part_to_pp(). */
typedef struct AcgAc1Parts {
    int  (*owned)(void* ctx, int ac1_index);
    void (*set_owned)(void* ctx, int ac1_index, int count);
    int  (*stock)(void* ctx, int ac1_index);
    void (*set_stock)(void* ctx, int ac1_index, int count);
    void* ctx;
} AcgAc1Parts;

/* Random numbers 0..32767, like the PS1 library's rand() that AC1 calls. NULL = a fixed sequence. */
typedef int (*AcgAc1Rand)(void* ctx);

/* AC1 owned-part index -> Phantasma's (same category order, other bases; arms and back weapons renumbered). -1 if
 * the index is outside AC1's 160. */
int acg_ac1_part_to_pp(int ac1_index);

/* AC1's new game: the table header cleared for a fresh story, the Raven record seeded from AC1's 15 starting
 * rival points (ravens.bin in the pack; NULL leaves the rivals at 0). */
void acg_ac1_new_game(uint8_t table[AC1T_SIZE], uint8_t raven[64], const uint8_t* start_points /* 15 x u32 */);

/* The mission list as AC1 shows it: fills list[64] with slots (-1 after the last) and returns the count. In story
 * mode the chapter moves on to the first one with something to offer, as AC1 does. */
int acg_ac1_build_list(uint8_t table[AC1T_SIZE], const uint8_t* mt, const AcgAc1Parts* parts, int8_t list[AC1_SLOTS]);

/* Accept a slot from the list: returns the advance pay to add to the credits. */
uint32_t acg_ac1_accept(uint8_t table[AC1T_SIZE], const uint8_t* mt, int slot);

/* What the menu sets for the fight. */
typedef struct AcgAc1Launch {
    int engine;        /* AC1 engine number (MIS.T 0 +0xB00); +50 on Phantasma */
    int music;         /* XA id, 255 none */
    uint32_t reward;
} AcgAc1Launch;

/* Launch the accepted slot (T+1): AC1's bookkeeping. */
AcgAc1Launch acg_ac1_launch(uint8_t table[AC1T_SIZE], const uint8_t* mt, AcgAc1Rand rnd, void* rnd_ctx);

/* What came of the return, for the log and the hub. */
typedef struct AcgAc1Outcome {
    int slot;           /* -1 if no mission was out */
    int won;
    int chapter_before, chapter_after;
    int gift_part;      /* AC1 index of a part given after this mission, -1 none */
    int shop_parts;     /* parts put in the shop this time (chapters 11 / 21) */
    int all_cleared;    /* every mission slot 1..50 completed */
} AcgAc1Outcome;

/* Back from the fight. result = the end code (Phantasma 0x8003BF28, 0 = success); tally = destruction tally
 * (0x8003BF2C, added to the Raven points on a win, as AC1 does). */
AcgAc1Outcome acg_ac1_return(uint8_t table[AC1T_SIZE], uint8_t raven[64], const uint8_t* mt, uint32_t result,
                             uint32_t tally, const AcgAc1Parts* parts);

/* Missions that start the next one straight away after a win (AC1's 48 -> 49, by AC1 engine number). -1 none. */
int acg_ac1_chain_next(int ac1_engine);

#ifdef __cplusplus
}
#endif
