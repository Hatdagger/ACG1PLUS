/* Host test for game/acg_ac1_story.c: plays AC1's story on paper.
 *
 *   cc -O1 -Wall -Wextra -Igame -o /tmp/test_story tools/ac1import/test_story.c game/acg_ac1_story.c
 *   /tmp/test_story                          # rule checks on a small made-up table (no game data needed)
 *   /tmp/test_story <AC1 MIS.T entry 0>      # also plays the whole story with AC1's own table
 *
 * The entry is the 8,192-byte MIS.T entry 0 of the player's AC1 disc (the pack's ac1/missions.bin, or a work
 * pack's unpacked/GG/MS/MIS/000.bin). It is read at run time only; nothing from it is printed beyond slot numbers.
 * Exit code 0 = all checks passed.
 */
#include "acg_ac1_story.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int fails;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); \
                                       printf("\n"); } } while (0)

static uint8_t owned[160], stock[160];
static int p_owned(void* c, int i) { (void)c; return owned[i]; }
static void p_set_owned(void* c, int i, int v) { (void)c; owned[i] = (uint8_t)v; }
static int p_stock(void* c, int i) { (void)c; return stock[i]; }
static void p_set_stock(void* c, int i, int v) { (void)c; stock[i] = (uint8_t)v; }
static const AcgAc1Parts PARTS = { p_owned, p_set_owned, p_stock, p_set_stock, NULL };

static uint32_t u32(const uint8_t* p, int o) { return p[o] | p[o + 1] << 8 | p[o + 2] << 16 | (uint32_t)p[o + 3] << 24; }

/* ---- rules on a made-up table ------------------------------------------------------------------------------- */

static void window(uint8_t* mt, int slot, int lo, int hi, int side)
{
    mt[4 * slot] = (uint8_t)lo; mt[4 * slot + 1] = (uint8_t)hi; mt[4 * slot + 2] = (uint8_t)side; mt[4 * slot + 3] = 0xFF;
}

static void made_up(void)
{
    static uint8_t mt[AC1MT_SIZE];
    uint8_t t[AC1T_SIZE], raven[64];
    int8_t list[64];
    memset(mt, 0, sizeof mt);
    for (int s = 0; s < 64; s++) window(mt, s, -1, -1, 0);
    window(mt, 1, 0, 1, 0);
    window(mt, 2, 0, 0, 0);
    window(mt, 5, 3, 3, 0);
    window(mt, 27, 4, 4, 0);
    window(mt, 50, 4, 4, 0);
    window(mt, 8, 2, 2, 0);
    mt[AC1MT_ADVANCE + 4 * 5] = 0x58; mt[AC1MT_ADVANCE + 4 * 5 + 1] = 0x1B;   /* 7,000 */
    mt[AC1MT_WIN_POINTS + 2] = 100;
    mt[AC1MT_SCORE_STEP + 1] = 2;
    uint8_t start[60] = {0};
    start[0] = 50;
    acg_ac1_new_game(t, raven, start);
    CHECK(t[AC1T_STORY] == 1 && (int8_t)t[AC1T_ACCEPTED] == -1 && u32(t, AC1T_LAUNCHES) == 1, "new game header");
    CHECK(u32(raven, 4) == 50 && u32(raven, 0) == 0, "new game ravens");

    int n = acg_ac1_build_list(t, mt, &PARTS, list);
    CHECK(n == 2 && list[0] == 1 && list[1] == 2 && list[2] == -1, "chapter 0 offers 1 and 2 (got %d)", n);
    CHECK(acg_ac1_accept(t, mt, 1) == 0 && (t[AC1T_FLAGS + 1] & 1), "accept sets bit 0");
    AcgAc1Launch l = acg_ac1_launch(t, mt, NULL, NULL);
    CHECK(t[AC1T_SLOT] == 1 && t[AC1T_CHAPTER] == 1 && u32(t, AC1T_LAUNCHES) == 2, "launch: slot, chapter +1");
    CHECK(l.engine == 0, "engine number from the table");
    AcgAc1Outcome o = acg_ac1_return(t, raven, mt, 0, 7, &PARTS);
    CHECK(o.won && (t[AC1T_FLAGS + 1] & 2) && (int8_t)t[AC1T_SLOT] == -1, "win sets bit 1, clears the slot");
    CHECK(u32(raven, 0) == 107 && (int32_t)u32(t, AC1T_SCORE) == 2, "win: Raven points + tally, score step");
    CHECK(u32(raven, 4) > 50, "rival 1 grew");

    /* chapter 1: 1 is done, 2's window closed -> the list moves on to chapter 2 (slot 8) */
    n = acg_ac1_build_list(t, mt, &PARTS, list);
    CHECK(n == 1 && list[0] == 8 && t[AC1T_CHAPTER] == 2, "chapter moves on to 2 (got %d, ch %d)", n, t[AC1T_CHAPTER]);
    acg_ac1_accept(t, mt, 8);
    acg_ac1_launch(t, mt, NULL, NULL);
    o = acg_ac1_return(t, raven, mt, 1, 0, &PARTS);
    CHECK(!o.won && (t[AC1T_FLAGS + 8] & 4) && u32(t, AC1T_LOSSES) == 1, "loss sets bit 2");

    n = acg_ac1_build_list(t, mt, &PARTS, list);
    CHECK(n == 1 && list[0] == 5, "chapter 3 offers 5");
    CHECK(acg_ac1_accept(t, mt, 5) == 7000, "advance pay 7,000");
    CHECK(acg_ac1_accept(t, mt, 5) == 0, "advance pay only once");
    acg_ac1_launch(t, mt, NULL, NULL);
    acg_ac1_return(t, raven, mt, 0, 0, &PARTS);
    n = acg_ac1_build_list(t, mt, &PARTS, list);
    CHECK(n == 1 && list[0] == 50, "train lost -> AC Battle 50, not 27 (got %d: %d)", n, list[0]);

    /* last missions: chapter only on a win */
    memset(t + AC1T_FLAGS, 0, 64);
    t[AC1T_CHAPTER] = 10; t[AC1T_ACCEPTED] = 21;
    acg_ac1_launch(t, mt, NULL, NULL);
    CHECK(t[AC1T_CHAPTER] == 10, "slot 21: no chapter step at launch");
    acg_ac1_return(t, raven, mt, 1, 0, &PARTS);
    CHECK(t[AC1T_CHAPTER] == 10, "slot 21 lost: no chapter step");
    t[AC1T_ACCEPTED] = 48;
    acg_ac1_launch(t, mt, NULL, NULL);
    acg_ac1_return(t, raven, mt, 0, 0, &PARTS);
    CHECK(t[AC1T_CHAPTER] == 11 && (t[AC1T_FLAGS + 48] & 2) && (t[AC1T_FLAGS + 49] & 2), "48 won: chapter, 48+49 done");
    CHECK(stock[31] == 1 && stock[40] == 1 && stock[55] == 1 && stock[60] == 1, "chapter 11 shop parts");
    CHECK(acg_ac1_chain_next(48) == 49 && acg_ac1_chain_next(47) == -1, "chain 48 -> 49");

    /* gifts and part numbers */
    memset(owned, 0, sizeof owned);
    t[AC1T_ACCEPTED] = 2;
    acg_ac1_launch(t, mt, NULL, NULL);
    o = acg_ac1_return(t, raven, mt, 0, 0, &PARTS);
    CHECK(o.gift_part == 30 && owned[30] == 1, "gift LN-SSVT after slot 2");
    CHECK(acg_ac1_part_to_pp(30) == 54 && acg_ac1_part_to_pp(122) == 201 && acg_ac1_part_to_pp(72) == 112
          && acg_ac1_part_to_pp(142) == 231 && acg_ac1_part_to_pp(95) == 159 && acg_ac1_part_to_pp(2) == 2,
          "AC1 -> PP part numbers (the converter's hidden-part table agrees)");
}

/* ---- the whole story with AC1's own table ------------------------------------------------------------------- */

static int play(const uint8_t* mt, int lose_every, int verbose)
{
    uint8_t t[AC1T_SIZE], raven[64];
    int8_t list[64];
    int order[200], k = 0, seen49 = 0;
    memset(owned, 0, sizeof owned);
    memset(stock, 0, sizeof stock);
    acg_ac1_new_game(t, raven, NULL);
    int last_chapter = 0;
    for (int round = 0; round < 200; round++) {
        int n = acg_ac1_build_list(t, mt, &PARTS, list);
        if (n == 0) break;
        CHECK((int8_t)t[AC1T_CHAPTER] >= last_chapter, "chapter went back (%d -> %d)", last_chapter, t[AC1T_CHAPTER]);
        last_chapter = (int8_t)t[AC1T_CHAPTER];
        for (int i = 0; i < n; i++) CHECK(!(t[AC1T_FLAGS + list[i]] & 2), "completed slot %d offered", list[i]);
        const int slot = list[0];
        acg_ac1_accept(t, mt, slot);
        AcgAc1Launch l = acg_ac1_launch(t, mt, NULL, NULL);
        CHECK(l.engine >= 0 && l.engine < 70, "slot %d engine %d", slot, l.engine);
        const int win = !(lose_every && round % lose_every == lose_every - 1) || slot >= 47;
        order[k++] = slot;
        if (win && acg_ac1_chain_next(l.engine) == 49) { seen49 = 1; order[k++] = 49; }
        acg_ac1_return(t, raven, mt, win ? 0 : 1, 0, &PARTS);
        if (seen49) break;   /* "Destruction of Ravens" won: the end of the story */
    }
    if (verbose) {
        printf("  order:");
        for (int i = 0; i < k; i++) printf(" %d", order[i]);
        printf("\n  missions %d, chapter %d, wins %u, losses %u, score %d\n", k, (int8_t)t[AC1T_CHAPTER],
               u32(t, AC1T_WINS), u32(t, AC1T_LOSSES), (int)u32(t, AC1T_SCORE));
    }
    CHECK(seen49, "the story reaches 48 -> 49 (lose every %d)", lose_every);
    CHECK(stock[99] == 2 && stock[31] == 1, "chapter 11 and 21 shop parts arrived");
    return k;
}

int main(int argc, char** argv)
{
    made_up();
    if (argc > 1) {
        static uint8_t mt[AC1MT_SIZE];
        FILE* f = fopen(argv[1], "rb");
        if (!f || fread(mt, 1, sizeof mt, f) != sizeof mt) { printf("cannot read %s\n", argv[1]); return 2; }
        fclose(f);
        printf("AC1 story, winning everything:\n");
        play(mt, 0, 1);
        printf("AC1 story, losing every third mission:\n");
        play(mt, 3, 1);
        printf("AC1 story, losing every second mission (score goes below 0):\n");
        play(mt, 2, 1);
        /* every slot with a window can be reached by some route: try each first-choice offset */
        int reach[64] = {0};
        for (int pick = 0; pick < 6; pick++) {
            uint8_t t[AC1T_SIZE], raven[64];
            int8_t list[64];
            memset(owned, 0, sizeof owned); memset(stock, 0, sizeof stock);
            acg_ac1_new_game(t, raven, NULL);
            for (int round = 0; round < 200; round++) {
                int n = acg_ac1_build_list(t, mt, &PARTS, list);
                if (!n) break;
                int slot = list[(pick + round) % n];
                reach[slot] = 1;
                acg_ac1_accept(t, mt, slot);
                acg_ac1_launch(t, mt, NULL, NULL);
                acg_ac1_return(t, raven, mt, (pick & 1) && (slot == 8 || (pick > 2 && round % 2)) ? 1 : 0, 0, &PARTS);
                if (slot == 48) break;
            }
        }
        int missing = 0;
        for (int s = 1; s <= 50; s++)
            if ((int8_t)mt[4 * s] != -1 && !reach[s]) { missing++; printf("  slot %d never offered\n", s); }
        printf("  slots offered across 6 routes: %d missing\n", missing);
    }
    printf(fails ? "%d checks FAILED\n" : "all checks passed\n", fails);
    return fails ? 1 : 0;
}
