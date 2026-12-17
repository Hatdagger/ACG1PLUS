/* AC1's story in Phantasma's hub: the MISSION list shows AC1's missions, and winning, losing, rewards and what
 * comes next follow AC1's own rules (acg_ac1_story.c). Plan and findings: docs/ac1-story.md.
 *
 * Switch: content/ac1/campaign.txt (made by `ac1import.py --campaign 1`) or ACG1PLUS_AC1_CAMPAIGN=1. Until AC1
 * gets a source picker in the menu, the switch decides which story the hub's MISSION entry runs.
 *
 * How it sits on Phantasma's menu (FDAT 201, mission table T = 0x80186A40, its saved copy 0x80043108):
 *   - list builder 0x80085C54: the first time, Phantasma's T header and table copy (T+0xC4) are kept aside and
 *     AC1's are put in (AC1's MIS.T 0 from the pack, engine numbers + 50); then AC1's list is built. Phantasma's
 *     own accept / launch code runs unchanged on that: AC1's names, advance pay, reward, music and engine number.
 *   - T -> saved copy 0x800856FC (and its twin 0x800857A4, the one the launch calls): while AC1's list is in, T goes to AC1's progress (acg_ac1_save.h) and the
 *     saved copy keeps Phantasma's header, with only the slot byte showing that a mission is out. So a save made
 *     now still holds Phantasma's own progress.
 *   - saved copy -> T 0x80085750: AC1's list goes out again (T to AC1's progress first, Phantasma's table back).
 *   - missions start-up (acg_mission_chain.c calls acg_ac1_campaign_startup): AC1's own launch bookkeeping
 *     (chapter, rival growth, score step; Phantasma's launch did the rest).
 *   - back from the fight 0x80085854: AC1's return rules on AC1's progress instead of Phantasma's.
 *   - back in the hub (the mail's due check runs each time the hub comes back from a menu; acg_mail.c calls
 *     acg_ac1_campaign_leave_menu): AC1's header goes out, so Phantasma's mail and save see Phantasma's story.
 *
 * Stands aside during netplay, in free play (missions started from the launcher) and with the switch off.
 */
#include "acg_ac1_story.h"
#include "acg_ac1_save.h"
#include "acg_mission_files.h"

#include "cpu_state.h"
#include "func_override.h"
#include "mod_netplay.h"
#include "mod_plugins.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define T_ADDR      0x80186A40u
#define T_SAVED     0x80043108u
#define T_LIST      (T_ADDR + 0x84u)
#define T_TABLE     (T_ADDR + 0xC4u)
#define T_TABLE_LEN 0x1880u          /* the menu copies 0x620 words of MIS.T 0 */

#define PP_OWNED    0x800342F0u
#define PP_STOCK    0x800343F0u
#define PP_REWARD   0x8003BF24u      /* reward of the mission that runs */
#define PP_RESULT   0x8003BF28u      /* end code, 0 = success */
#define PP_TALLY    0x8003BF2Cu      /* destruction tally; AC1 adds it to the Raven points */

#define G_LIST      0x80085C54u
#define G_STORE     0x800856FCu
#define G_STORE2    0x800857A4u      /* a twin of the copy, called by the launch (0x80089298) and the hub */
#define G_RESTORE   0x80085750u
#define G_RETURN    0x80085854u
#define G_ALLOC     0x8004F0C4u      /* menu heap allocation (bytes) -> buffer */
#define MIST_ARCHIVE 0x13u

static void note(const char* s) { fprintf(stderr, "[acg ac1 story] %s\n", s); }

/* ---- the switch and AC1's mission table ---------------------------------------------------------------------- */

static int s_switch = -1;
static uint8_t s_mt[AC1MT_SIZE];
static uint8_t s_ravens[60];
static int s_mt_state;            /* 0 not read, 1 ok, -1 missing */
static int s_have_ravens;

static FILE* open_pack(const char* name, const char* mode)
{
    char p[1200];
    snprintf(p, sizeof p, "%sac1/%s", acg_content_dir(), name);
    return fopen(p, mode);
}

static int campaign_on(void)
{
    if (s_switch < 0) {
        const char* env = getenv("ACG1PLUS_AC1_CAMPAIGN");
        FILE* f = open_pack("campaign.txt", "r");
        int v = 0;
        if (f) { if (fscanf(f, "%d", &v) != 1) v = 1; fclose(f); }
        if (env && *env) v = atoi(env);
        s_switch = v > 0;
        if (s_switch) note("AC1 campaign on: the hub's MISSION list is AC1's story");
    }
    if (!s_switch || psx_mod_netplay_is_active() || !acg_ac1_pack_ready()) return 0;
    const char* start = getenv("ACG1PLUS_START");
    if (start && strcmp(start, "mission") == 0) return 0;     /* free play from the launcher */
    if (s_mt_state == 0) {
        FILE* f = open_pack("missions.bin", "rb");
        s_mt_state = f && fread(s_mt, 1, sizeof s_mt, f) == sizeof s_mt ? 1 : -1;
        if (f) fclose(f);
        f = open_pack("ravens.bin", "rb");
        s_have_ravens = f && fread(s_ravens, 1, sizeof s_ravens, f) == sizeof s_ravens;
        if (f) fclose(f);
        if (s_mt_state < 0) note("missions.bin is not in the pack (run ac1import.py again): campaign off");
    }
    return s_mt_state > 0;
}

/* ---- guest helpers ------------------------------------------------------------------------------------------ */

static void get_bytes(uint32_t a, uint8_t* p, uint32_t n) { for (uint32_t i = 0; i < n; i++) p[i] = psx_mod_read_byte(a + i); }
static void put_bytes(uint32_t a, const uint8_t* p, uint32_t n) { for (uint32_t i = 0; i < n; i++) psx_mod_write_byte(a + i, p[i]); }

static int p_owned(void* c, int i)
{
    (void)c;
    const int k = acg_ac1_part_to_pp(i);
    return k < 0 ? 1 : psx_mod_read_byte(PP_OWNED + (uint32_t)k);   /* unknown part: treat as owned, give nothing */
}
static void p_set_owned(void* c, int i, int v)
{
    (void)c;
    const int k = acg_ac1_part_to_pp(i);
    if (k >= 0) psx_mod_write_byte(PP_OWNED + (uint32_t)k, (uint8_t)v);
}
static int p_stock(void* c, int i)
{
    (void)c;
    const int k = acg_ac1_part_to_pp(i);
    return k < 0 ? 1 : psx_mod_read_byte(PP_STOCK + (uint32_t)k);
}
static void p_set_stock(void* c, int i, int v)
{
    (void)c;
    const int k = acg_ac1_part_to_pp(i);
    if (k >= 0) psx_mod_write_byte(PP_STOCK + (uint32_t)k, (uint8_t)v);
}
static const AcgAc1Parts PARTS = { p_owned, p_set_owned, p_stock, p_set_stock, NULL };

static int guest_rand(void* ctx)
{
    uint32_t* s = (uint32_t*)ctx;
    *s = *s * 1103515245u + 12345u;
    return (int)((*s >> 16) & 0x7FFF);
}

/* ---- state ---------------------------------------------------------------------------------------------------- */

static int s_in;                       /* T holds AC1's header and table */
static int s_out = -1;                 /* AC1 slot out on a fight started from AC1's list */
static int s_launching;                /* the menu's launch has stored T with a slot out; the engine starts next */
static uint32_t s_last_engine;         /* engine number of the last start while that slot is out (the chain's 99) */
static uint8_t s_pp_hdr[AC1T_SIZE];    /* Phantasma's T header while AC1's is in */
static uint8_t s_pp_table[T_TABLE_LEN];

static AcgAc1Progress* progress(void)
{
    AcgAc1Progress* p = acg_ac1_progress_get();
    if (!acg_ac1_progress_started()) {
        acg_ac1_new_game(p->table, p->raven, s_have_ravens ? s_ravens : NULL);
        acg_ac1_progress_dirty();
        note("new AC1 story (no AC1 progress in this save yet)");
    }
    return p;
}

static void put_ac1_table(void)
{
    uint8_t table[T_TABLE_LEN];
    memcpy(table, s_mt, T_TABLE_LEN);
    for (int s = 0; s < AC1_SLOTS; s++)              /* AC1 engine n runs as n + 50 on Phantasma's engine */
        table[AC1MT_ENGINE + s] = (uint8_t)(table[AC1MT_ENGINE + s] + ACG_AC1_FIRST);
    put_bytes(T_TABLE, table, T_TABLE_LEN);
}

static void swap_in(void)
{
    get_bytes(T_ADDR, s_pp_hdr, AC1T_SIZE);
    get_bytes(T_TABLE, s_pp_table, T_TABLE_LEN);
    put_bytes(T_ADDR, progress()->table, AC1T_SIZE);
    s_in = 1;
}

static void capture(void)   /* T -> AC1's progress */
{
    AcgAc1Progress* p = progress();
    get_bytes(T_ADDR, p->table, AC1T_SIZE);
    acg_ac1_progress_dirty();
}

static void swap_out(void)
{
    capture();
    put_bytes(T_TABLE, s_pp_table, T_TABLE_LEN);
    put_bytes(T_ADDR, s_pp_hdr, AC1T_SIZE);
    s_in = 0;
}

/* ---- hooks -------------------------------------------------------------------------------------------------- */

static int list_builder(struct CPUState* cpu)
{
    if (!campaign_on()) return 0;
    if (!s_in) swap_in();
    /* Every time: going back to the hub and in again reloads MIS.T 0 (Phantasma's) into T+0xC4 without the
     * saved copy -> T step, so the header stays AC1's but the table must be put back. */
    put_ac1_table();
    uint8_t t[AC1T_SIZE];
    int8_t list[AC1_SLOTS];
    get_bytes(T_ADDR, t, AC1T_SIZE);
    const int n = acg_ac1_build_list(t, s_mt, &PARTS, list);
    put_bytes(T_ADDR, t, AC1T_SIZE);
    put_bytes(T_LIST, (const uint8_t*)list, AC1_SLOTS);
    fprintf(stderr, "[acg ac1 story] chapter %d: %d mission(s) offered\n", (int8_t)t[AC1T_CHAPTER], n);
    cpu->gpr[2] = 0;
    return 1;
}

static int store(struct CPUState* cpu)
{
    (void)cpu;
    if (!s_in) return 0;
    capture();
    uint8_t saved[AC1T_SIZE];
    memcpy(saved, s_pp_hdr, AC1T_SIZE);
    saved[AC1T_SLOT] = psx_mod_read_byte(T_ADDR + AC1T_SLOT);  /* the hub's "a mission is out" test reads this */
    if ((int8_t)saved[AC1T_SLOT] >= 0) s_launching = 1;
    put_bytes(T_SAVED, saved, AC1T_SIZE);
    return 1;
}

void acg_ac1_campaign_leave_menu(void)
{
    if (s_in && s_out < 0 && !s_launching) swap_out();
}

static int restore(struct CPUState* cpu)
{
    (void)cpu;
    if (s_in) swap_out();
    return 0;   /* Phantasma's own copy runs: saved copy -> T */
}

void acg_ac1_campaign_startup(uint32_t next)
{
    if (s_in && acg_mission_source(next) != ACG_SRC_AC1)
        fprintf(stderr, "[acg ac1 story] warning: Phantasma mission %u started while AC1's list was in\n", next);
    if (!s_in || acg_mission_source(next) != ACG_SRC_AC1 || !campaign_on()) return;
    AcgAc1Progress* p = progress();
    const int slot = (int8_t)p->table[AC1T_SLOT];
    if (slot >= 0) s_last_engine = next;
    if (slot >= 0 && s_out == slot) {
        /* The chain's second start (48 -> 49). Phantasma's engine shows a results screen for both (AC1 shows
         * none for 48 and 49), and the reward word still holds the first mission's: the second pays its own
         * (0 for "Destruction of Ravens"), not the first one's again. */
        for (int s = 0; s < AC1_SLOTS; s++)
            if (s_mt[AC1MT_ENGINE + s] + ACG_AC1_FIRST == next) {
                const uint8_t* r = s_mt + AC1MT_REWARD + 4 * s;
                psx_mod_write_word(PP_REWARD, (uint32_t)r[0] | (uint32_t)r[1] << 8 | (uint32_t)r[2] << 16
                                   | (uint32_t)r[3] << 24);
                break;
            }
        return;
    }
    if (slot < 0) return;                                /* not started from AC1's list */
    /* Phantasma's launch set T+0, the launch count, T+6 / T+8, reward, music and engine number. AC1's own launch
     * also sets the score step, rival growth and the chapter: run it on a copy and keep those. */
    uint8_t t[AC1T_SIZE];
    memcpy(t, p->table, AC1T_SIZE);
    t[AC1T_ACCEPTED] = (uint8_t)slot;
    static uint32_t seed = 0x1234567u;
    seed ^= ((uint32_t)t[AC1T_LAUNCHES] | (uint32_t)t[AC1T_LAUNCHES + 1] << 8) * 2654435761u;
    acg_ac1_launch(t, s_mt, guest_rand, &seed);   /* only its chapter, score step and rival growth are kept */
    p->table[AC1T_CHAPTER] = t[AC1T_CHAPTER];
    p->table[AC1T_SCORE_STEP] = t[AC1T_SCORE_STEP];
    memcpy(p->table + AC1T_RIVAL_GROW, t + AC1T_RIVAL_GROW, 2 * AC1_RAVENS);
    if (slot == 48 || slot == 49) { p->table[AC1T_FLAGS + 48] |= 1; p->table[AC1T_FLAGS + 49] |= 1; }
    acg_ac1_progress_dirty();
    s_out = slot;
    s_launching = 0;
    fprintf(stderr, "[acg ac1 story] launch AC1 slot %d (engine %u), chapter now %d\n", slot, next,
            (int8_t)p->table[AC1T_CHAPTER]);
}

static int mission_return(struct CPUState* cpu)
{
    if (s_out < 0) return 0;
    AcgAc1Progress* p = progress();
    const uint32_t result = psx_mod_read_word(PP_RESULT), tally = psx_mod_read_word(PP_TALLY);
    p->table[AC1T_SLOT] = (uint8_t)s_out;
    AcgAc1Outcome o = acg_ac1_return(p->table, p->raven, s_mt, result, tally, &PARTS);
    /* The result is the last fight's: after the 48 -> 49 chain that is "Destruction of Ravens" (engine 99). */
    if (o.won && s_last_engine == ACG_AC1_FIRST + 49u && p->table[AC1T_STORY] == 1) {
        p->table[AC1T_STORY] = 0;                    /* the story is over: free mode, as AC1's ending does */
        note("\"Destruction of Ravens\" won: AC1 story finished, all AC1 missions open (free mode)");
    }
    acg_ac1_progress_dirty();
    fprintf(stderr, "[acg ac1 story] AC1 slot %d %s (end code %u): chapter %d -> %d, Raven points %u%s%s\n",
            o.slot, o.won ? "won" : "lost", result, o.chapter_before, o.chapter_after,
            (unsigned)(p->raven[0] | p->raven[1] << 8 | p->raven[2] << 16 | (uint32_t)p->raven[3] << 24),
            o.gift_part >= 0 ? ", gift part" : "", o.shop_parts ? ", new shop parts" : "");
    /* Phantasma's own state back, with no mission out */
    uint8_t hdr[AC1T_SIZE];
    memcpy(hdr, s_pp_hdr, AC1T_SIZE);
    hdr[AC1T_SLOT] = 0xFF;
    put_bytes(T_SAVED, hdr, AC1T_SIZE);
    put_bytes(T_ADDR, hdr, AC1T_SIZE);
    if (s_in) put_bytes(T_TABLE, s_pp_table, T_TABLE_LEN);
    s_in = 0;
    s_out = -1;
    s_launching = 0;
    cpu->gpr[2] = 0;
    return 1;
}

/* Briefing pages: while AC1's list is in, MIS.T entries 1-816 (16 per slot) are AC1's, from the pack. Phantasma's
 * menu asks for them with its async load; Phantasma's own MIS.T has nothing at most AC1 slots' entries, and an
 * empty entry never finishes loading (the list froze). The callers set their "loading" flag before the call, so
 * doing the load at once and calling the callback straight away is safe. Called from the mail's hook on the same
 * loader (acg_mail.c), since one address takes one hook. */
int acg_ac1_campaign_page_load(struct CPUState* cpu)
{
    const uint32_t arc = cpu->gpr[4] & 0xFFFFu, entry = cpu->gpr[5] & 0xFFFFu, cb = cpu->gpr[6];
    if (!s_in || arc != MIST_ARCHIVE || entry < 1u || entry > 816u) return 0;
    char name[24];
    uint32_t size = 0;
    snprintf(name, sizeof name, "a19-e%03u.bin", entry);
    if (!acg_ac1_pack_file(name, &size) || size == 0) {
        fprintf(stderr, "[acg ac1 story] briefing page %u is not in the pack: shown empty\n", entry);
        return 0;
    }
    FILE* f = open_pack(name, "rb");
    if (!f) return 0;
    const uint32_t ra = cpu->gpr[31];
    cpu->gpr[4] = size;
    func_override_guest_call(cpu, G_ALLOC, ra);
    const uint32_t buf = cpu->gpr[2];
    uint8_t b[2048];
    uint32_t at = buf, left = size;
    while (left) {
        size_t k = fread(b, 1, left < sizeof b ? left : sizeof b, f);
        if (!k) break;
        put_bytes(at, b, (uint32_t)k);
        at += (uint32_t)k; left -= (uint32_t)k;
    }
    fclose(f);
    cpu->gpr[4] = buf;
    func_override_guest_call(cpu, cb, ra);
    return 1;
}

int acg_ac1_campaign_active(void) { return s_in; }

PSX_MOD_CONSTRUCTOR(acg_ac1_campaign_register)
{
    static const uint32_t g_list[2] = { 0x27BDFFD8u, 0xAFB00010u };
    static const uint32_t g_store[2] = { 0x3C028004u, 0x24433108u };
    static const uint32_t g_restore[2] = { 0x3C028018u, 0x24436A40u };
    static const uint32_t g_return[2] = { 0x27BDFFE8u, 0x3C028018u };
    /* Credits: the list builder walks 64 slots (~1,000 guest instructions); the two copies are ~60; the return
     * routine ~200. The restore hook only declines. */
    if (func_override_add_guarded("acg:ac1story:list", G_LIST, list_builder, g_list, 2, 1000) != FO_OK)
        note("could not register the mission list hook");
    if (func_override_add_guarded("acg:ac1story:store", G_STORE, store, g_store, 2, 60) != FO_OK
        || func_override_add_guarded("acg:ac1story:store2", G_STORE2, store, g_store, 2, 60) != FO_OK)
        note("could not register the store hooks");
    if (func_override_add_guarded("acg:ac1story:restore", G_RESTORE, restore, g_restore, 2, 0) != FO_OK)
        note("could not register the restore hook");
    if (func_override_add_guarded("acg:ac1story:return", G_RETURN, mission_return, g_return, 2, 200) != FO_OK)
        note("could not register the return hook");
}
