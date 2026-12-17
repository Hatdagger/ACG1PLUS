/* Armored Core 1's story rules (see acg_ac1_story.h). Plain C, no guest access: the host test builds this file
 * on its own. Addresses in comments are AC1 FDAT 201 (USA) routines these functions follow. */
#include "acg_ac1_story.h"

#include <string.h>

/* ---- little-endian fields ------------------------------------------------------------------------------------ */

static int8_t   s8(const uint8_t* p, int o) { return (int8_t)p[o]; }
static uint16_t u16(const uint8_t* p, int o) { return (uint16_t)(p[o] | p[o + 1] << 8); }
static uint32_t u32(const uint8_t* p, int o)
{
    return (uint32_t)p[o] | (uint32_t)p[o + 1] << 8 | (uint32_t)p[o + 2] << 16 | (uint32_t)p[o + 3] << 24;
}
static void put16(uint8_t* p, int o, uint32_t v) { p[o] = (uint8_t)v; p[o + 1] = (uint8_t)(v >> 8); }
static void put32(uint8_t* p, int o, uint32_t v)
{
    p[o] = (uint8_t)v; p[o + 1] = (uint8_t)(v >> 8); p[o + 2] = (uint8_t)(v >> 16); p[o + 3] = (uint8_t)(v >> 24);
}
static void count_up(uint8_t* t, int o, uint32_t cap)
{
    uint32_t v = u32(t, o) + 1u;
    put32(t, o, v < cap ? v : cap - 1u);   /* AC1: +1, then 999 if it reached 1000 */
}

static int story(const uint8_t* t) { return s8(t, AC1T_STORY) == 1; }

/* The story's last missions: their chapter step comes with a win, not at launch. */
static int last_mission(int slot) { return slot == 21 || slot == 22 || slot == 47 || slot == 48 || slot == 49; }

/* 48 and 49 ("Destroy Floating Mines" and the "Destruction of Ravens" it leads to) share their flags. */
static void set_flag(uint8_t* t, int slot, uint8_t bit)
{
    if (slot == 48 || slot == 49) {
        t[AC1T_FLAGS + 48] |= bit;
        t[AC1T_FLAGS + 49] |= bit;
    } else if (slot >= 0 && slot < AC1_SLOTS) {
        t[AC1T_FLAGS + slot] |= bit;
    }
}

/* ---- parts ----------------------------------------------------------------------------------------------------- */

/* Owned-part index bases per category, in the shared order head, core, arms, legs, generator, FCS, option,
 * booster, back, hand, blade (content.md §3: AC1 0x8004CC2C, PP 0x800B5094). */
static const int AC1_BASE[11] = { 0, 10, 13, 29, 61, 68, 76, 87, 93, 127, 143 };
static const int PP_BASE[11]  = { 0, 18, 29, 53, 93, 108, 124, 143, 157, 216, 237 };
enum { CAT_ARMS = 2, CAT_BACK = 8 };

int acg_ac1_part_to_pp(int i)
{
    if (i < 0 || i >= 160) return -1;
    int c = 10;
    while (c > 0 && i < AC1_BASE[c]) c--;
    int id = i - AC1_BASE[c];
    if (c == CAT_ARMS && id >= 8) id += 4;                     /* weapon arms 8-15 -> 12-19 */
    if (c == CAT_BACK) {                                       /* 12-16 +5, 17-23 +10, 24-30 +15, 31+ +20 */
        if (id >= 31) id += 20;
        else if (id >= 24) id += 15;
        else if (id >= 17) id += 10;
        else if (id >= 12) id += 5;
    }
    return PP_BASE[c] + id;
}

static int part_free(const AcgAc1Parts* p, int i)   /* neither owned nor in the shop */
{
    return p && p->owned(p->ctx, i) == 0 && p->stock(p->ctx, i) == 0;
}

/* ---- new game (0x80086EC8, ravens 0x800B1F20) ------------------------------------------------------------------- */

void acg_ac1_new_game(uint8_t t[AC1T_SIZE], uint8_t raven[64], const uint8_t* start)
{
    memset(t, 0, AC1T_SIZE);
    t[AC1T_ACCEPTED] = 0xFF;
    t[AC1T_STORY] = 1;
    put32(t, AC1T_LAUNCHES, 1);
    memset(raven, 0, 64);
    if (start)
        for (int r = 0; r < AC1_RAVENS; r++) put32(raven, 4 + 4 * r, u32(start, 4 * r));
}

/* ---- the mission list (0x80086FFC) ---------------------------------------------------------------------------- */

/* Rival-part rule: "Guard Wharf Warehouse" (17) is only offered while RZT-333 (AC1 part 122, its prize) is neither
 * owned nor in the shop. */
#define SLOT17_PART 122

static int offered(const uint8_t* t, const uint8_t* mt, const AcgAc1Parts* parts, int slot, int chapter)
{
    const uint8_t* w = mt + AC1MT_WINDOWS + 4 * slot;
    if (!story(t)) return (int8_t)w[0] != -1;                 /* free mode: everything with a window */
    if (chapter < (int8_t)w[0] || chapter > (int8_t)w[1]) return 0;
    if (slot == 17 && parts && (parts->owned(parts->ctx, SLOT17_PART) || parts->stock(parts->ctx, SLOT17_PART)))
        return 0;
    const uint8_t f8 = t[AC1T_FLAGS + 8];                       /* "Guard Freight Train" */
    const int train_lost = (f8 & 4) && !(f8 & 2);
    if (slot == 27 && train_lost) return 0;                     /* the two AC Battles: 27 normally, */
    if (slot == 50 && !train_lost) return 0;                    /* 50 after losing the train */
    if (chapter >= 26) {                                        /* from chapter 26 the score picks a side */
        const int8_t side = (int8_t)w[2];
        const int32_t score = (int32_t)u32(t, AC1T_SCORE);
        int ok;
        if (score > 0) ok = side == 0 || side == 1 || side == 2;
        else if (score < 0) ok = side == 0 || side == -1 || side == -2;
        else ok = side == 0 || side == 3 || side == 1 || side == -1;
        if (!ok) return 0;
    }
    return !(t[AC1T_FLAGS + slot] & 2);                         /* not completed yet */
}

int acg_ac1_build_list(uint8_t t[AC1T_SIZE], const uint8_t* mt, const AcgAc1Parts* parts, int8_t list[AC1_SLOTS])
{
    int chapter = s8(t, AC1T_CHAPTER), n = 0, tries = 0;
    for (;;) {
        memset(list, 0xFF, AC1_SLOTS);
        n = 0;
        for (int slot = 0; slot < AC1_SLOTS; slot++)
            if (offered(t, mt, parts, slot, chapter)) list[n++] = (int8_t)slot;
        chapter++;
        if (n) break;
        if (++tries >= 64) return 0;     /* AC1 restarts the story if it goes round once; we leave it be */
        chapter &= 0x3F;
    }
    if (story(t)) t[AC1T_CHAPTER] = (uint8_t)(chapter - 1);
    return n;
}

/* ---- accept (0x8008A558) and launch (0x8008A698) ---------------------------------------------------------------- */

uint32_t acg_ac1_accept(uint8_t t[AC1T_SIZE], const uint8_t* mt, int slot)
{
    if (slot < 0 || slot >= AC1_SLOTS) return 0;
    t[AC1T_ACCEPTED] = (uint8_t)slot;
    if (t[AC1T_FLAGS + slot] & 1) return 0;                    /* advance pay only the first time */
    set_flag(t, slot, 1);
    return u32(mt, AC1MT_ADVANCE + 4 * slot);
}

static int fixed_rand(void* ctx)
{
    uint32_t* s = (uint32_t*)ctx;
    *s = *s * 1103515245u + 12345u;
    return (int)((*s >> 16) & 0x7FFF);
}

AcgAc1Launch acg_ac1_launch(uint8_t t[AC1T_SIZE], const uint8_t* mt, AcgAc1Rand rnd, void* rnd_ctx)
{
    static uint32_t seed = 1;
    if (!rnd) { rnd = fixed_rand; rnd_ctx = &seed; }
    AcgAc1Launch out = { -1, 255, 0 };
    const int slot = s8(t, AC1T_ACCEPTED);
    if (slot < 0 || slot >= AC1_SLOTS) return out;
    t[AC1T_SLOT] = (uint8_t)slot;
    t[AC1T_ACCEPTED] = 0xFF;
    count_up(t, AC1T_LAUNCHES, 1000u);
    put16(t, AC1T_WIN_POINTS, u16(mt, AC1MT_WIN_POINTS + 2 * slot));
    put16(t, AC1T_LOSE_POINTS, u16(mt, AC1MT_LOSE_POINTS + 2 * slot));

    /* Rivals: each gets the win points +-12.5 %, in full with the table's chance for this chapter, else a tenth. */
    const int chapter = s8(t, AC1T_CHAPTER);
    for (int r = AC1_RAVENS - 1; r >= 0; r--) {
        const int32_t jitter = (0x4000 - rnd(rnd_ctx)) / 4 + 0x8000;
        const int32_t pts = (int32_t)(((int64_t)u16(t, AC1T_WIN_POINTS) * jitter) / 0x8000);
        const int odds = mt[AC1MT_RIVAL_ODDS + 64 * r + (chapter & 0x3F)];
        const int32_t bar = (odds * 0x7FFF) / 256;
        put16(t, AC1T_RIVAL_GROW + 2 * r, (uint32_t)(rnd(rnd_ctx) < bar ? pts : pts / 10));
    }
    t[AC1T_SCORE_STEP] = mt[AC1MT_SCORE_STEP + slot];
    if (story(t) && !last_mission(slot)) t[AC1T_CHAPTER]++;
    if (s8(t, AC1T_CHAPTER) >= 64) t[AC1T_CHAPTER] &= 0x3F;

    out.engine = mt[AC1MT_ENGINE + slot];
    out.music = mt[AC1MT_MUSIC + slot];
    out.reward = u32(mt, AC1MT_REWARD + 4 * slot);
    return out;
}

/* ---- back from the fight (0x80086838) --------------------------------------------------------------------------- */

/* Gifts after a won mission: (slot, AC1 part) -> owned 1 if neither owned nor in the shop. LN-SSVT after "Remove
 * Gun Emplacement", SP-SAP after the second "Prototype MT Test", SP-AXL after "Stop Gang, Dark Soul". */
static const struct { int slot, part; } GIFTS[] = { { 2, 30 }, { 13, 80 }, { 36, 82 } };
/* Shop parts from chapter 11 (stock 1: LN-3001, LN-D-8000R, LFH-X5X, LC-MOS4545) and 21 (stock 2: WM-L201,
 * WC-LN350, WC-XC8000), the "New Parts Added" mails. */
static const int SHOP11[] = { 31, 40, 55, 60 };
static const int SHOP21[] = { 99, 112, 115 };
/* Ravens beaten for good in a mission: their record word goes to 0 on a win (and they stop growing). */
static const struct { int slot, rival; } BEATEN[] = { { 26, 7 }, { 27, 2 }, { 47, 12 } };

static int all_cleared(const uint8_t* t)   /* 0x800867C4: every slot 1..50 completed, the three "Omitted" aside */
{
    for (int s = 1; s <= 50; s++)
        if (s != 16 && s != 29 && s != 39 && !(t[AC1T_FLAGS + s] & 2)) return 0;
    return 1;
}

AcgAc1Outcome acg_ac1_return(uint8_t t[AC1T_SIZE], uint8_t raven[64], const uint8_t* mt, uint32_t result,
                             uint32_t tally, const AcgAc1Parts* parts)
{
    (void)mt;
    AcgAc1Outcome o = { -1, 0, 0, 0, -1, 0, 0 };
    const int slot = s8(t, AC1T_SLOT);
    o.chapter_before = o.chapter_after = s8(t, AC1T_CHAPTER);
    if (slot == -1) return o;
    o.slot = slot;
    o.won = result == 0;

    if (o.won) {
        if (story(t) && last_mission(slot)) t[AC1T_CHAPTER]++;
        set_flag(t, slot, 2);
        count_up(t, AC1T_WINS, 1000u);
        o.all_cleared = all_cleared(t);
        for (size_t i = 0; i < sizeof GIFTS / sizeof GIFTS[0]; i++)
            if (GIFTS[i].slot == slot && part_free(parts, GIFTS[i].part)) {
                parts->set_owned(parts->ctx, GIFTS[i].part, parts->owned(parts->ctx, GIFTS[i].part) + 1);
                o.gift_part = GIFTS[i].part;
            }
        if (story(t)) {
            for (size_t i = 0; i < sizeof BEATEN / sizeof BEATEN[0]; i++)
                if (BEATEN[i].slot == slot) put32(raven, 4 + 4 * BEATEN[i].rival, 0);
            put32(raven, 0, u32(raven, 0) + u16(t, AC1T_WIN_POINTS) + tally);
            put32(t, AC1T_SCORE, u32(t, AC1T_SCORE) + (uint32_t)(int32_t)s8(t, AC1T_SCORE_STEP));
        }
    } else {
        set_flag(t, slot, 4);
        count_up(t, AC1T_LOSSES, 1000u);
        if (story(t)) {
            put32(raven, 0, u32(raven, 0) + u16(t, AC1T_LOSE_POINTS));
            put32(t, AC1T_SCORE, u32(t, AC1T_SCORE) - (uint32_t)(int32_t)s8(t, AC1T_SCORE_STEP));
        }
    }

    if (story(t)) {
        const int ch = s8(t, AC1T_CHAPTER);
        if (ch >= 11)
            for (size_t i = 0; i < sizeof SHOP11 / sizeof SHOP11[0]; i++)
                if (part_free(parts, SHOP11[i])) { parts->set_stock(parts->ctx, SHOP11[i], 1); o.shop_parts++; }
        if (ch >= 21)
            for (size_t i = 0; i < sizeof SHOP21 / sizeof SHOP21[0]; i++)
                if (part_free(parts, SHOP21[i])) { parts->set_stock(parts->ctx, SHOP21[i], 2); o.shop_parts++; }
        for (int r = 0; r < AC1_RAVENS; r++) {                 /* rivals still in the ranking grow */
            const uint32_t v = u32(raven, 4 + 4 * r);
            if (v) put32(raven, 4 + 4 * r, v + u16(t, AC1T_RIVAL_GROW + 2 * r));
        }
    }
    t[AC1T_SLOT] = 0xFF;
    o.chapter_after = s8(t, AC1T_CHAPTER);
    return o;
}

int acg_ac1_chain_next(int ac1_engine) { return ac1_engine == 48 ? 49 : -1; }
