/* Mail from other games in Phantasma's mail table, and parts that are earned rather than bought.
 *
 * Phantasma's mail block S = 0x8018D5D0 has 64 slots and the disc uses 0 .. 13 (scenario.md §5,
 * mail-earned-parts-pp.md). Master of Arena's 20 mails go to slots 14 .. 33 (Armored Core 1's later from 34), so
 * the game's own mail screen, list and save handle them like its own. What this file adds:
 *
 * 1. The mail table. Each time the Mail screen opens (and at new game / LOAD) the game loads MIS.T 818 and its
 *    callback 0x80093A58(buffer) copies the triggers, subjects and page records into S. On entry to that callback
 *    our triggers, subjects and page records are written into the buffer, so the game copies them in itself.
 *    The triggers are written again on entry to the due-check 0x80093C04 and the delivery 0x80093D84, because
 *    LOAD puts the save's triggers back after the table load.
 * 2. Text pages. A page record names MIS.T entry 819 + n, loaded with the async loader 0x8004F478(19, 0x333 + n,
 *    callback). Ours use n = 0x100 + k. Such a load is turned into a load of entry 819 (a Phantasma mail page,
 *    2,048 bytes like every MoA page), and on entry to the text callback 0x80095584(buffer) the buffer is filled
 *    with our page k before the game reads it.
 *    Pictures work the same way: Phantasma's mail screen still has MoA's picture code (record u16[0..7], loaded
 *    from 0x80095A00 / 0x80096BD0 with the picture callback 0x80095708, which sends the TIM to VRAM 0x380,0x80,
 *    palette 0,0x1E3), its own mails just have none. Ours use n = 0x100 + k too; the load is turned into a load
 *    of entry 817 (20,480 bytes, the only entry big enough for MoA's 12,288-byte pictures) and the buffer is
 *    filled with our picture on entry to the picture callback.
 * 3. "MoA chapter" mails (kind 4, never delivered by the game): in story mode, due once that many Master of Arena
 *    missions (engine numbers 20 .. 39) are completed. Delivered on entry to 0x80093D84 the way the game delivers
 *    (flags = 1 | order << 2, count S+0xC0 + 1), with the mail's gift (credits, a part) on arrival.
 * 4. Earned parts: right after a new game fills the owned and stock tables (0x8005895C, called at 0x8009EA6C),
 *    every part in earned.txt gets stock 0, so it is never sold and its mission pickup / gift is the way to get it.
 *    Old saves keep their shop (owner default, 2026-12-10): LOAD copies the save's tables over these afterwards.
 *    The title (0x8009EA6C) and the launcher's quick start (acg_quick_start.c) both call 0x8005895C and then
 *    0x800AE088, so the stock is cleared at the second call when the first one just ran (the quick start calls
 *    from its own return address, which is why a return-address check missed it in the first run).
 *
 * Files in content/mail/, made on the player's PC from their own disc by tools/mail/moa_mail_pack.py:
 *     mail.txt     "acg1plus-mail 2", then: <slot> <group> <kind> <value> [subject=FILE] [page=FILE]...
 *                  [picture=FILE]... [gift_credits=N] [gift_part=INDEX]   ('#' starts a comment). Slots 14 .. 63 only.
 *                  picture n goes with page n (MoA's mails 3 and 9 have one, on their first page).
 *     earned.txt   "acg1plus-earned 1", then: <owned index> [name]
 * No files = nothing changes. Project Phantasma USA addresses; every hook checks its
 * code words first. Stands aside during netplay.
 */
#include "acg_mail.h"
#include "acg_ac1_save.h"
#include "acg_mission_files.h"

#include "cpu_state.h"
#include "func_override.h"
#include "mod_netplay.h"
#include "mod_plugins.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MAIL_S          0x8018D5D0u   /* mail block */
#define MAIL_FLAGS      MAIL_S                 /* 64 x u8: bit 0 received, bits 2-7 arrival order */
#define MAIL_TRIGGERS   (MAIL_S + 0x40u)       /* 64 x (kind, value) */
#define MAIL_COUNT      (MAIL_S + 0xC0u)       /* mails received so far */
#define MT_TRIGGERS     0x000u                 /* offsets in MIS.T 818 (= in the callback's buffer) */
#define MT_SUBJECTS     0x080u
#define MT_PAGES        0x880u

#define MISSION_T       0x80186A40u   /* mission table */
#define T_STORY         (MISSION_T + 0x04u)
#define T_SLOT_FLAGS    (MISSION_T + 0x38u)    /* 64 x u8: bit 1 completed */
#define T_ENGINE_NUMBER (MISSION_T + 0xBC4u)   /* 64 x u8 (MIS.T 0 +0xB00) */

#define CREDITS         0x8003BCD0u
#define CREDITS_MAX     99999999u
#define OWNED           0x800342F0u
#define STOCK           0x800343F0u   /* owned + 0x100 */

#define G_TABLE_CB      0x80093A58u   /* MIS.T 818 callback(buffer) */
#define G_DUE_CHECK     0x80093C04u
#define G_DELIVER       0x80093D84u
#define G_LOADER        0x8004F478u   /* async loader(archive, entry, callback) */
#define G_TEXT_CB       0x80095584u   /* mail text page callback(buffer) */
#define G_PICT_CB       0x80095708u   /* mail picture callback(buffer): TIM to VRAM */
#define G_PARTS_INIT    0x8005895Cu   /* new-game parts init: owned / stock from 0x800B41D4 / 0x800B42D4 */
#define G_AFTER_PARTS   0x800AE088u   /* the call right after it, from the title and the quick start */

#define ARCHIVE_MIS     19u
#define PAGE_ENTRY0     0x333u        /* entry = 0x333 + page number */
#define OUR_PAGE0       0x100u        /* our page numbers start here */
#define PAGE_BYTES      2048u
#define MAX_PAGES       256
#define PICT_ENTRY      0x331u        /* MIS.T 817: 20,480 bytes, big enough for a MoA picture */
#define PICT_BYTES      20480u
#define MAX_PICTS       32

typedef struct {
    uint8_t used, group, kind, value, has_subject, npages;
    uint8_t subject[32];
    uint16_t page[8];                 /* index into s_pages */
    uint8_t npicts;
    uint16_t pict[8];                 /* index into s_picts */
    uint32_t gift_credits;
    int gift_part;
} Mail;

static Mail s_mail[ACG_MAIL_SLOTS];
static uint8_t* s_pages[MAX_PAGES];
static int s_npages;
static int s_loaded = -1;             /* -1 not read yet, else mails read */
static int s_earned[64];
static int s_nearned = -1;
static int s_pending_page = -1;       /* our page the next text callback gets */
static uint8_t* s_picts[MAX_PICTS];
static uint32_t s_pict_size[MAX_PICTS];
static int s_npicts;
static int s_pending_pict = -1;       /* our picture the next picture callback gets */

static void note(const char* what) { fprintf(stderr, "[acg mail] %s\n", what); }

static FILE* open_mail(const char* name, const char* mode)
{
    char p[1200];
    if (strchr(name, '/') || strchr(name, '\\') || strstr(name, "..")) return NULL;
    snprintf(p, sizeof p, "%smail/%s", acg_content_dir(), name);
    return fopen(p, mode);
}

static int read_file(const char* name, uint8_t* out, size_t max)
{
    FILE* f = open_mail(name, "rb");
    if (!f) return -1;
    size_t n = fread(out, 1, max, f);
    fclose(f);
    return (int)n;
}

static void load(void)
{
    if (s_loaded >= 0) return;
    s_loaded = 0;
    FILE* f = open_mail("mail.txt", "r");
    if (!f) return;
    char line[1024];
    if (!fgets(line, sizeof line, f) || strncmp(line, "acg1plus-mail 2", 15) != 0) {
        note("mail.txt is not format 2, ignored");
        fclose(f);
        return;
    }
    while (fgets(line, sizeof line, f)) {
        char* hash = strchr(line, '#');
        if (hash) *hash = 0;
        unsigned slot, group, kind, value;
        int used = 0;
        if (sscanf(line, "%u %u %u %u%n", &slot, &group, &kind, &value, &used) != 4) continue;
        if (slot < ACG_MAIL_FIRST_FREE || slot >= ACG_MAIL_SLOTS || group == ACG_MAIL_PHANTASMA || group > 255
            || kind > 255 || value > 255) {
            fprintf(stderr, "[acg mail] line skipped: slot %u group %u kind %u value %u\n", slot, group, kind, value);
            continue;
        }
        Mail m;
        memset(&m, 0, sizeof m);
        m.used = 1; m.group = (uint8_t)group; m.kind = (uint8_t)kind; m.value = (uint8_t)value;
        m.gift_part = -1;
        int ok = 1;
        for (char* tok = strtok(line + used, " \t\r\n"); tok && ok; tok = strtok(NULL, " \t\r\n")) {
            if (strncmp(tok, "subject=", 8) == 0) {
                memset(m.subject, 0, sizeof m.subject);
                ok = read_file(tok + 8, m.subject, sizeof m.subject) > 0;
                m.has_subject = (uint8_t)ok;
            } else if (strncmp(tok, "page=", 5) == 0) {
                if (m.npages >= 8 || s_npages >= MAX_PAGES) { ok = 0; break; }
                uint8_t* p = calloc(1, PAGE_BYTES);
                if (!p || read_file(tok + 5, p, PAGE_BYTES) <= 0) { free(p); ok = 0; break; }
                s_pages[s_npages] = p;
                m.page[m.npages++] = (uint16_t)s_npages++;
            } else if (strncmp(tok, "picture=", 8) == 0) {
                if (m.npicts >= 8 || s_npicts >= MAX_PICTS) { ok = 0; break; }
                uint8_t* p = calloc(1, PICT_BYTES);
                const int n = p ? read_file(tok + 8, p, PICT_BYTES) : -1;
                if (n < 16 || p[0] != 0x10) { free(p); ok = 0; break; }   /* not a TIM */
                s_picts[s_npicts] = p;
                s_pict_size[s_npicts] = (uint32_t)n;
                m.pict[m.npicts++] = (uint16_t)s_npicts++;
            } else if (strncmp(tok, "gift_credits=", 13) == 0) {
                m.gift_credits = (uint32_t)strtoul(tok + 13, NULL, 10);
            } else if (strncmp(tok, "gift_part=", 10) == 0) {
                long i = strtol(tok + 10, NULL, 10);
                if (i > 0 && i < 256) m.gift_part = (int)i;
            }
        }
        if (!ok) {
            fprintf(stderr, "[acg mail] slot %u: a file is missing or too many pages; mail left out\n", slot);
            continue;
        }
        s_mail[slot] = m;
        s_loaded++;
    }
    fclose(f);
    fprintf(stderr, "[acg mail] %d mails, %d text pages, %d pictures from mail.txt\n", s_loaded, s_npages, s_npicts);
}

static void load_earned(void)
{
    if (s_nearned >= 0) return;
    s_nearned = 0;
    FILE* f = open_mail("earned.txt", "r");
    if (!f) return;
    char line[256];
    if (!fgets(line, sizeof line, f) || strncmp(line, "acg1plus-earned 1", 17) != 0) {
        note("earned.txt is not format 1, ignored");
        fclose(f);
        return;
    }
    while (fgets(line, sizeof line, f) && s_nearned < (int)(sizeof s_earned / sizeof s_earned[0])) {
        int i;
        if (line[0] == '#' || sscanf(line, "%d", &i) != 1 || i <= 0 || i >= 256) continue;
        s_earned[s_nearned++] = i;
    }
    fclose(f);
}

int acg_mail_group(unsigned slot)
{
    if (slot >= ACG_MAIL_SLOTS) return -1;
    if (slot < ACG_MAIL_FIRST_FREE) return ACG_MAIL_PHANTASMA;
    load();
    return s_mail[slot].used ? s_mail[slot].group : -1;
}

static void write_triggers(uint32_t at)
{
    for (unsigned i = ACG_MAIL_FIRST_FREE; i < ACG_MAIL_SLOTS; i++) {
        if (!s_mail[i].used) continue;
        psx_mod_write_byte(at + 2u * i, s_mail[i].kind);
        psx_mod_write_byte(at + 2u * i + 1u, s_mail[i].value);
    }
}

/* ---- 1. the mail table ------------------------------------------------------------------------------------ */

static int table_callback(struct CPUState* cpu)
{
    if (psx_mod_netplay_is_active()) return 0;
    load();
    const uint32_t buf = cpu->gpr[4];
    if (s_loaded <= 0 || (buf & 3u)) return 0;
    write_triggers(buf + MT_TRIGGERS);
    for (unsigned i = ACG_MAIL_FIRST_FREE; i < ACG_MAIL_SLOTS; i++) {
        const Mail* m = &s_mail[i];
        if (!m->used) continue;
        if (m->has_subject)
            for (unsigned b = 0; b < 32; b++) psx_mod_write_byte(buf + MT_SUBJECTS + 32u * i + b, m->subject[b]);
        const uint32_t rec = buf + MT_PAGES + 32u * i;
        for (unsigned p = 0; p < 8; p++) {                     /* u16[8] pictures */
            const uint32_t v = p < m->npicts ? OUR_PAGE0 + m->pict[p] : 0xFFFFu;
            psx_mod_write_byte(rec + 2u * p, (uint8_t)v);
            psx_mod_write_byte(rec + 2u * p + 1u, (uint8_t)(v >> 8));
        }
        for (unsigned p = 0; p < 8; p++) {                     /* u16[8] text pages */
            const uint32_t v = p < m->npages ? OUR_PAGE0 + m->page[p] : 0xFFFFu;
            psx_mod_write_byte(rec + 16u + 2u * p, (uint8_t)v);
            psx_mod_write_byte(rec + 16u + 2u * p + 1u, (uint8_t)(v >> 8));
        }
    }
    return 0;   /* the game copies the buffer as usual, ours included */
}

/* ---- 2. text pages ---------------------------------------------------------------------------------------- */

static int load_picture(struct CPUState* cpu)
{
    const uint32_t entry = cpu->gpr[5] & 0xFFFFu;
    s_pending_pict = -1;
    if (entry < PAGE_ENTRY0 + OUR_PAGE0) return 0;              /* not ours */
    load();
    const uint32_t k = entry - PAGE_ENTRY0 - OUR_PAGE0;
    if (k >= (uint32_t)s_npicts) return 0;
    s_pending_pict = (int)k;
    cpu->gpr[5] = PICT_ENTRY;
    return 0;
}

static int loader(struct CPUState* cpu)
{
    if (acg_ac1_campaign_page_load(cpu)) return 1;               /* AC1 story: AC1's briefing pages */
    if ((cpu->gpr[4] & 0xFFFFu) != ARCHIVE_MIS || psx_mod_netplay_is_active()) return 0;
    if (cpu->gpr[6] == G_PICT_CB) return load_picture(cpu);
    if (cpu->gpr[6] != G_TEXT_CB) return 0;
    const uint32_t entry = cpu->gpr[5] & 0xFFFFu;
    s_pending_page = -1;
    if (entry < PAGE_ENTRY0 + OUR_PAGE0) return 0;              /* Phantasma's own page */
    load();
    const uint32_t k = entry - PAGE_ENTRY0 - OUR_PAGE0;
    if (k >= (uint32_t)s_npages) return 0;
    s_pending_page = (int)k;
    cpu->gpr[5] = PAGE_ENTRY0;          /* load entry 819 (2,048 bytes); its text is replaced in the callback */
    return 0;
}

static int text_callback(struct CPUState* cpu)
{
    if (s_pending_page < 0) return 0;
    const uint8_t* p = s_pages[s_pending_page];
    s_pending_page = -1;
    const uint32_t buf = cpu->gpr[4];
    for (uint32_t i = 0; i < PAGE_BYTES; i++) psx_mod_write_byte(buf + i, p[i]);
    return 0;   /* the game reads the page as usual */
}

static int picture_callback(struct CPUState* cpu)
{
    if (s_pending_pict < 0) return 0;
    const uint8_t* p = s_picts[s_pending_pict];
    const uint32_t n = s_pict_size[s_pending_pict];
    s_pending_pict = -1;
    const uint32_t buf = cpu->gpr[4];
    for (uint32_t i = 0; i < n; i++) psx_mod_write_byte(buf + i, p[i]);
    return 0;   /* the game sends it to VRAM as usual */
}

/* ---- 3. delivery ------------------------------------------------------------------------------------------ */

static unsigned moa_missions_completed(void)
{
    unsigned n = 0;
    for (uint32_t i = 0; i < 64; i++) {
        const uint32_t eng = psx_mod_read_byte(T_ENGINE_NUMBER + i);
        if (eng >= 20 && eng < 40 && (psx_mod_read_byte(T_SLOT_FLAGS + i) & 2u)) n++;
    }
    return n;
}

static void give_gift(const Mail* m, unsigned slot)
{
    if (m->gift_credits) {
        uint32_t c = psx_mod_read_word(CREDITS);
        c = c > CREDITS_MAX - m->gift_credits ? CREDITS_MAX : c + m->gift_credits;
        psx_mod_write_word(CREDITS, c);
    }
    if (m->gift_part > 0) {
        const uint32_t have = psx_mod_read_byte(OWNED + (uint32_t)m->gift_part);
        if (have < 126) psx_mod_write_byte(OWNED + (uint32_t)m->gift_part, (uint8_t)(have + 1));
    }
    if (m->gift_credits || m->gift_part > 0)
        fprintf(stderr, "[acg mail] mail %u: gift of %u credits, part %d\n", slot, m->gift_credits, m->gift_part);
}

/* Is one of our "MoA chapter" mails due and not received yet? (story mode only, as the game's own kinds) */
static int moa_mail_due(void)
{
    if (psx_mod_read_byte(T_STORY) != 1) return 0;
    unsigned done = 0, have_done = 0;
    for (unsigned i = ACG_MAIL_FIRST_FREE; i < ACG_MAIL_SLOTS; i++) {
        const Mail* m = &s_mail[i];
        if (!m->used || m->kind != ACG_MAIL_KIND_MOA_CHAPTER || (psx_mod_read_byte(MAIL_FLAGS + i) & 1u)) continue;
        if (!have_done) { done = moa_missions_completed(); have_done = 1; }
        if (done >= m->value) return 1;
    }
    return 0;
}

/* 0x80093C04 answers "is any mail due?" for the hub: its blinking new-mail mark (0x8004C42C), and whether the Mail
 * entry opens at all when nothing was received yet (0x8004C6F8). It only knows the game's kinds 0-3, so a due MoA
 * mail must answer yes here, or the Mail screen never opens to deliver it (found in the first run, 2026-12-17). */
static int due_check(struct CPUState* cpu)
{
    acg_ac1_campaign_leave_menu();   /* AC1 story: Phantasma's mission table header back before the mail reads it */
    if (psx_mod_netplay_is_active()) return 0;
    load();
    write_triggers(MAIL_TRIGGERS);
    if (s_loaded <= 0 || !moa_mail_due()) return 0;   /* the game checks its own kinds */
    cpu->gpr[2] = 1;
    return 1;
}

static int deliver(struct CPUState* cpu)
{
    (void)cpu;
    acg_ac1_campaign_leave_menu();
    if (psx_mod_netplay_is_active()) return 0;
    load();
    write_triggers(MAIL_TRIGGERS);
    if (psx_mod_read_byte(T_STORY) != 1) return 0;   /* the game delivers only in story mode too */
    unsigned done = 0, have_done = 0;
    for (unsigned i = ACG_MAIL_FIRST_FREE; i < ACG_MAIL_SLOTS; i++) {
        const Mail* m = &s_mail[i];
        if (!m->used || m->kind != ACG_MAIL_KIND_MOA_CHAPTER) continue;
        if (psx_mod_read_byte(MAIL_FLAGS + i) & 1u) continue;
        if (!have_done) { done = moa_missions_completed(); have_done = 1; }
        if (done < m->value) continue;
        const uint32_t order = psx_mod_read_byte(MAIL_COUNT);
        psx_mod_write_byte(MAIL_FLAGS + i, (uint8_t)(1u | ((order & 0x3Fu) << 2)));
        if (order < 255) psx_mod_write_byte(MAIL_COUNT, (uint8_t)(order + 1));
        give_gift(m, i);
    }
    return 0;   /* then the game delivers its own kinds as usual */
}

/* ---- 4. earned parts -------------------------------------------------------------------------------------- */

static int s_parts_init_ran;

static int parts_init(struct CPUState* cpu)
{
    (void)cpu;
    s_parts_init_ran = 1;
    return 0;   /* the game fills the tables as usual */
}

static int after_new_game_parts(struct CPUState* cpu)
{
    (void)cpu;
    const int ran = s_parts_init_ran;
    s_parts_init_ran = 0;
    if (!ran || psx_mod_netplay_is_active()) return 0;
    acg_ac1_progress_reset();     /* a new game starts AC1's story from nothing too (acg_ac1_save.h) */
    load_earned();
    for (int i = 0; i < s_nearned; i++) psx_mod_write_byte(STOCK + (uint32_t)s_earned[i], 0);
    if (s_nearned > 0) fprintf(stderr, "[acg mail] new game: %d earned parts kept out of the shop\n", s_nearned);
    return 0;
}

PSX_MOD_CONSTRUCTOR(acg_mail_register)
{
    /* First instructions of each routine, checked before every call. */
    static const uint32_t g_table[2] = { 0x27BDFFE0u, 0xAFB10014u };
    static const uint32_t g_due[2] = { 0x3C028018u, 0x24446A40u };
    static const uint32_t g_deliver[2] = { 0x3C028019u, 0x2444D5D0u };
    static const uint32_t g_loader[2] = { 0x27BDFFD0u, 0xAFB10024u };
    static const uint32_t g_text[2] = { 0x27BDFFE8u, 0x3C028019u };
    static const uint32_t g_parts[2] = { 0x00002821u, 0x3C028004u };
    static const uint32_t g_pict[2] = { 0x3C028019u, 0x8C42E760u };
    static const uint32_t g_init[2] = { 0x00002821u, 0x3C028003u };
    static const struct { const char* id; uint32_t at; FuncOverrideFn fn; const uint32_t* g; } hooks[] = {
        { "acg:mail:table", G_TABLE_CB, table_callback, g_table },
        { "acg:mail:due", G_DUE_CHECK, due_check, g_due },
        { "acg:mail:deliver", G_DELIVER, deliver, g_deliver },
        { "acg:mail:loader", G_LOADER, loader, g_loader },
        { "acg:mail:text", G_TEXT_CB, text_callback, g_text },
        { "acg:mail:picture", G_PICT_CB, picture_callback, g_pict },
        { "acg:mail:parts_init", G_PARTS_INIT, parts_init, g_init },
        { "acg:mail:earned", G_AFTER_PARTS, after_new_game_parts, g_parts },
    };
    for (size_t i = 0; i < sizeof hooks / sizeof hooks[0]; i++)
        if (func_override_add_guarded(hooks[i].id, hooks[i].at, hooks[i].fn, hooks[i].g, 2, 0) != FO_OK)
            fprintf(stderr, "[acg mail] could not register %s\n", hooks[i].id);
}
