/* Extra fight stages in versus, its replay, the arena and link play: files the disc doesn't have, made on the
 * player's PC.
 *
 * Each of Phantasma's fight engines (FDAT 204 versus, 206 versus replay, 205 arena, 203 link) loads a stage as
 * RTIM n (pictures), then FDAT 5n + k (the stage code for that engine: k 1, 3, 2, 0), then FDAT 5n + 4 (the stage
 * data), each time reading its own stage byte again (docs/research/mapping/stages-picked.md §8b).
 *
 * Stages 30-39 (Phantasma's own): no versus / replay code file on the disc. tools/stageimport/arena_to_vs.py builds
 * them from the arena (or link) file (stages-picked.md §6) into content/pp-stages/a2-e<5n+1>.bin and
 * a2-e<5n+3>.bin; this serves them when versus or its replay asks. Arena and link use the disc's own files.
 *
 * Stages 40-52 (Master of Arena stage s plays as n = 40 + (s - 20)): everything comes from
 * tools/stageimport/moa_stage_pack.py (stages-picked.md §8): pictures a1-e<n>, code a2-e<5n+k> for all four k
 * (Phantasma's own stage code from a donor stage, its type table pointed at the MoA stage's objects), data
 * a2-e<5n+4> and moa-stages.txt. Every engine also indexes two small tables by stage that stop at 39: the
 * sprite-pool routine and (replay, arena, link) the camera cycle. For 40-52 those routines are done here with
 * MoA's own value for the stage (from moa-stages.txt; Phantasma's four copies agree for 20-39).
 *
 * SELECT MAP (menu, FDAT 201): the map byte 0x8003BCDC is the stage; the arrows step it by one and wrap 29 -> 20 /
 * 20 -> 29, then call 0x800A777C, which loads MENU_TIM stage + 32 as the preview. A pre-hook there moves the byte on to
 * the next stage that can be played: 20-29, then each 30-39 whose versus file is built, then each MoA stage 40-52
 * in the pack (stages-picked.md §7, §8). For a MoA stage the disc's preview entry would be a paint colour set, so the
 * hook skips the game's load and puts the pack's preview-<n>.tim (MoA's own SELECT MAP picture, cut to Phantasma's
 * size by the pack maker) into VRAM with the game's own TIM upload; without that file the last picture stays.
 *
 * Test switches (kept for now): content/pp-stages/vs-test-stage.txt (overrides the picker) and arena-test-stage.txt
 * (the arena has no picker for 40+ yet), each a stage number 20-52, make every fight of that engine load that stage
 * (set at the first stage load, the RTIM one, also into both player blocks +0x25D so the replay follows).
 *
 * Project Phantasma USA addresses; the code words around each call are checked first, so another module or disc
 * leaves the game alone. Versus, replay and arena stand aside during netplay (both sides would need the same
 * files); link play, which is two machines by nature, is served (both need the same pack). Nothing here is game
 * data.
 */
#include "acg_mission_files.h"   /* acg_content_dir */
#include "acg_stage_files.h"

#include "cpu_state.h"
#include "func_override.h"
#include "mod_netplay.h"
#include "mod_plugins.h"   /* psx_mod_read/write_* */

#include <stdio.h>
#include <string.h>
#include <stddef.h>
#include <time.h>

#define G_LOADER        0x800171B4u
#define JAL(t)          (0x0C000000u | (((t) >> 2) & 0x03FFFFFFu))

#define FIRST_BUILT     30
#define FIRST_MOA       40
#define LAST_STAGE      52

#define PLAYER1         0x800424E8u   /* the two player blocks */
#define PLAYER2         0x80042890u

/* Each fight engine loads a stage the same way (stages.md §1): loader(1, stage, buffer) for the pictures, then
 * loader(2, 5 * stage + k, code address) and loader(2, 5 * stage + 4, buffer), each time reading the engine's own
 * stage byte with an lbu just before the call. All four engines load at the same place (file + 0x800490D0). */
struct engine {
    const char* what;
    uint32_t stage_byte;
    uint32_t rtim_jal, rtim_lbu, rtim_lbu_word;   /* lbu a1, stage before the picture load */
    uint32_t code_jal, code_lbu, data_jal, data_lbu, lbu_v0_word;
    uint32_t k, code_dest;
    int built_too;                                /* also serves the built Phantasma 30-39 code files */
    const char* test_file;                        /* test switch file name, or NULL */
};

/* FDAT 204 versus, 206 versus replay, 205 arena, 203 link (link-play loads read 0x80090490, arena 0x800956D0). */
static const struct engine k_vs = { "versus", 0x8008F5B0u, 0x8004DFB4u, 0x8004DFB0u, 0x9245F5B0u,
    0x8004E0B4u, 0x8004E0A4u, 0x8004E0D4u, 0x8004E0C0u, 0x9242F5B0u, 1u, 0x8008F5D0u, 1, "vs-test-stage.txt" };
static const struct engine k_rp = { "replay", 0x8008F808u, 0x8004DEDCu, 0x8004DED8u, 0x9245F808u,
    0x8004DFDCu, 0x8004DFCCu, 0x8004DFFCu, 0x8004DFE8u, 0x9242F808u, 3u, 0x8008F828u, 1, NULL };
static const struct engine k_arena = { "arena", 0x800956D0u, 0x8004E7B0u, 0x8004E7ACu, 0x924556D0u,
    0x8004E8B0u, 0x8004E8A0u, 0x8004E8D0u, 0x8004E8BCu, 0x924256D0u, 2u, 0x800956F0u, 0, "arena-test-stage.txt" };
static const struct engine k_link = { "link", 0x80090490u, 0x8004E55Cu, 0x8004E558u, 0x92450490u,
    0x8004E658u, 0x8004E64Cu, 0x8004E678u, 0x8004E664u, 0x92420490u, 0u, 0x800904B0u, 0, NULL };

/* Per-stage tables that stop at 39, one copy per engine (same values on every engine for 20-39):
 *   sprite pool  routine, u16 written to `out`, 256 slots of 0xE0 bytes from `slots` get -1 at +6
 *   camera cycle routine, counter (replay: the replay's cameras; arena / link: the same routine shape)
 * First two code words of each routine are checked when it is registered. */
struct tables {
    const struct engine* e;
    uint32_t sprites, sprite_out, sprite_slots, sprite_w0, sprite_w1;
    uint32_t camera, camera_counter;
};
static const struct tables k_tables[] = {
    { &k_vs,    0x8007FCF8u, 0x800893EAu, 0x801DA47Cu, 0x3C02801Eu, 0x2445A47Cu, 0, 0 },
    { &k_rp,    0x8007FF78u, 0x8008963Eu, 0x801CA514u, 0x3C02801Du, 0x2445A514u, 0x800751E4u, 0x801CA4C4u },
    { &k_arena, 0x80085068u, 0x8008F506u, 0x801DBAF4u, 0x3C02801Eu, 0x2445BAF4u, 0x800771C8u, 0x801DB830u },
    { &k_link,  0x80080FD8u, 0x8008A676u, 0x801CB19Cu, 0x3C02801Du, 0x2445B19Cu, 0x80075FE0u, 0x801CB14Cu },
};

static void note(const char* what) { fprintf(stderr, "[acg stages] %s\n", what); }

static int engine_resident(const struct engine* e)
{
    return psx_mod_read_word(e->rtim_jal) == JAL(G_LOADER) && psx_mod_read_word(e->rtim_lbu) == e->rtim_lbu_word
        && psx_mod_read_word(e->code_jal) == JAL(G_LOADER) && psx_mod_read_word(e->code_lbu) == e->lbu_v0_word
        && psx_mod_read_word(e->data_jal) == JAL(G_LOADER) && psx_mod_read_word(e->data_lbu) == e->lbu_v0_word;
}

static FILE* open_stage_file(const char* name, const char* mode)
{
    char p[1200];
    snprintf(p, sizeof p, "%spp-stages/%s", acg_content_dir(), name);
    return fopen(p, mode);
}

/* Test switches: a stage number (20-52) in the file makes every fight of that engine load that stage. */
static int s_test_stage[2] = { -2, -2 };   /* versus, arena; -2 not read, -1 off */

static int test_stage(const struct engine* e)
{
    if (!e->test_file) return -1;
    int* t = &s_test_stage[e == &k_arena];
    if (*t != -2) return *t;
    *t = -1;
    FILE* f = open_stage_file(e->test_file, "r");
    if (f) {
        int s;
        if (fscanf(f, "%d", &s) == 1 && s >= 20 && s <= LAST_STAGE) *t = s;
        fclose(f);
        if (*t >= 0) fprintf(stderr, "[acg stages] %s test switch: every fight on stage %d\n", e->what, *t);
    }
    return *t;
}

/* ---- MoA stage values (moa-stages.txt: "n sprite-pool replay-camera" per line) ------------------------------- */

static int s_moa_read = 0;
static int s_moa_sprite[LAST_STAGE + 1], s_moa_camera[LAST_STAGE + 1];   /* -1 = stage not in the pack */

static void read_moa(void)
{
    if (s_moa_read) return;
    s_moa_read = 1;
    for (int i = 0; i <= LAST_STAGE; i++) s_moa_sprite[i] = s_moa_camera[i] = -1;
    FILE* f = open_stage_file("moa-stages.txt", "r");
    if (!f) return;
    char line[128];
    while (fgets(line, sizeof line, f)) {
        int n, sp, cam;
        if (line[0] == '#' || sscanf(line, "%d %d %d", &n, &sp, &cam) != 3) continue;
        if (n < FIRST_MOA || n > LAST_STAGE || sp <= 0 || sp > 256 || cam < 0 || cam > 2) continue;
        s_moa_sprite[n] = sp;
        s_moa_camera[n] = cam;
    }
    fclose(f);
}

static int moa_stage(uint32_t s)
{
    if (s < FIRST_MOA || s > LAST_STAGE) return 0;
    read_moa();
    return s_moa_sprite[s] > 0;
}

/* ---- serving files ---------------------------------------------------------------------------------------- */

/* Copy a whole file into guest RAM; returns bytes copied or -1 (over `limit`). */
static long copy_in(FILE* f, uint32_t at, long limit)
{
    uint8_t buf[2048];
    long total = 0;
    size_t k;
    while ((k = fread(buf, 1, sizeof buf, f)) > 0) {
        if (total + (long)k > limit) return -1;    /* checked before writing: never past the engine's buffer */
        size_t i = 0;
        if ((at & 3u) == 0)
            for (; i + 4 <= k; i += 4)
                psx_mod_write_word(at + (uint32_t)i, (uint32_t)buf[i] | (uint32_t)buf[i + 1] << 8
                                   | (uint32_t)buf[i + 2] << 16 | (uint32_t)buf[i + 3] << 24);
        for (; i < k; i++) psx_mod_write_byte(at + (uint32_t)i, buf[i]);
        at += (uint32_t)k;
        total += (long)k;
    }
    return total;
}

/* Serve content/pp-stages/a<arc>-e<entry>.bin to the loader's destination; 1 = served. */
static int serve(struct CPUState* cpu, uint32_t arc, uint32_t entry, long limit, uint32_t stage, const char* what)
{
    if ((cpu->gpr[4] & 0xFFFFu) != arc || (cpu->gpr[5] & 0xFFFFu) != entry) {
        note("loader arguments not as mapped, left to the disc");
        return 0;
    }
    char name[24];
    snprintf(name, sizeof name, "a%u-e%03u.bin", arc, entry);
    FILE* f = open_stage_file(name, "rb");
    if (!f) {
        fprintf(stderr, "[acg stages] %s on stage %u: %s not built (tools/stageimport/)\n", what, stage, name);
        return 0;
    }
    const long n = copy_in(f, cpu->gpr[6], limit);
    fclose(f);
    if (n < 0x200) {
        fprintf(stderr, "[acg stages] %s: too short or too long, left to the disc\n", name);
        return 0;
    }
    fprintf(stderr, "[acg stages] %s stage %u from content/pp-stages/%s\n", what, stage, name);
    cpu->gpr[2] = 0;                              /* the loader returns 0 once the read is good */
    return 1;
}

#define CODE_LIMIT  0x2000L      /* stage code files are 4-6 KB */
#define RTIM_LIMIT  0x40000L     /* Phantasma's biggest stage pictures (RTIM 27) are 244 KB */
#define DATA_LIMIT  0x80000L     /* Phantasma's biggest stage data (FDAT 189) is 508 KB */

/* One engine's three stage loads (ra = the loader call's return address). */
static int serve_stage(struct CPUState* cpu, const struct engine* e, uint32_t ra)
{
    const uint32_t stage = psx_mod_read_byte(e->stage_byte);
    if (stage < FIRST_BUILT || stage > LAST_STAGE) return 0;   /* 20-29 have all their files on the disc */
    const int moa = stage >= FIRST_MOA;
    if (!moa && !e->built_too) return 0;          /* arena / link: 30-39 use the disc's own files */
    if (moa && !moa_stage(stage)) {
        fprintf(stderr, "[acg stages] %s stage %u: not in the MoA stage pack (moa_stage_pack.py)\n", e->what, stage);
        return 0;
    }
    if (ra == e->code_jal + 8u) {
        if (cpu->gpr[6] != e->code_dest) return 0;
        return serve(cpu, 2u, 5u * stage + e->k, CODE_LIMIT, stage, e->what);
    }
    if (!moa) return 0;                           /* 30-39: pictures and data are on the disc */
    if (ra == e->rtim_jal + 8u) return serve(cpu, 1u, stage, RTIM_LIMIT, stage, e->what);
    return serve(cpu, 2u, 5u * stage + 4u, DATA_LIMIT, stage, e->what);
}

static int arena_pick(void);

static const struct engine* const k_engines[] = { &k_vs, &k_rp, &k_arena, &k_link };

/* Link play is two players by nature, so it is served during netplay too (both sides need the same pack); the
 * one-machine engines stand aside during netplay. */
static int engine_on(const struct engine* e)
{
    return (e == &k_link || !psx_mod_netplay_is_active()) && engine_resident(e);
}

int acg_stage_files_load(struct CPUState* cpu)
{
    const uint32_t ra = cpu->gpr[31];
    for (size_t i = 0; i < sizeof k_engines / sizeof k_engines[0]; i++) {
        const struct engine* e = k_engines[i];
        if (ra != e->rtim_jal + 8u && ra != e->code_jal + 8u && ra != e->data_jal + 8u) continue;
        if (!engine_on(e)) continue;
        if (ra == e->rtim_jal + 8u) {             /* first load of the stage: a test switch picks it */
            int t = e == &k_arena ? arena_pick() : -1;   /* the arena window's pick first */
            if (t < 0) t = test_stage(e);
            if (t >= 0 && (cpu->gpr[4] & 0xFFFFu) == 1u) {
                psx_mod_write_byte(e->stage_byte, (uint8_t)t);
                /* the engines copy the stage from player block +0x25D; the versus replay reads it there again,
                 * so both blocks get it too (else the replay plays on the menu's stage) */
                psx_mod_write_byte(PLAYER1 + 0x25Du, (uint8_t)t);
                psx_mod_write_byte(PLAYER2 + 0x25Du, (uint8_t)t);
                cpu->gpr[5] = (uint32_t)t;
            }
        }
        return serve_stage(cpu, e, ra);
    }
    return 0;
}

/* ---- the two per-stage tables that stop at 39 ------------------------------------------------------------- */

static int table_ok(const struct tables* t)
{
    return engine_on(t->e) && moa_stage(psx_mod_read_byte(t->e->stage_byte));
}

/* Sprite pool set-up (same routine in every engine, its own addresses in each):
 *   *(u16*)out = table[stage]; for 256 slots of 0xE0 bytes from slots: *(s16*)(slot + 6) = -1  */
static int sprites(struct CPUState* cpu, const struct tables* t)
{
    if (!table_ok(t)) return 0;                   /* the game's own routine */
    const uint32_t s = psx_mod_read_byte(t->e->stage_byte);
    psx_mod_write_half(t->sprite_out, (uint16_t)s_moa_sprite[s]);
    for (uint32_t i = 0; i < 256u; i++) psx_mod_write_half(t->sprite_slots + 6u + 0xE0u * i, 0xFFFFu);
    cpu->gpr[2] = 0x80090000u;                    /* what the routine leaves in v0 (nothing reads it) */
    return 1;
}

/* Camera cycle (replay, arena and link have the same routine): unless either AC has flag bit 20 set (+0x258 of
 * each player block), count the counter up; kind 0 wraps it at 3, kind 1 jumps 2 -> 3 and wraps at 5 (Phantasma
 * has no kind 2: it leaves the counter alone, as here). */
static int camera(struct CPUState* cpu, const struct tables* t)
{
    (void)cpu;
    if (!table_ok(t)) return 0;
    const uint32_t s = psx_mod_read_byte(t->e->stage_byte);
    if ((psx_mod_read_word(PLAYER1 + 0x258u) >> 20) & 1u) return 1;
    if ((psx_mod_read_word(PLAYER2 + 0x258u) >> 20) & 1u) return 1;
    const uint32_t c = psx_mod_read_word(t->camera_counter) + 1u;
    psx_mod_write_word(t->camera_counter, c);
    const int kind = s_moa_camera[s];
    if (kind == 0) {
        if ((int32_t)c >= 3) psx_mod_write_word(t->camera_counter, 0);
    } else if (kind == 1) {
        if (c == 2u) psx_mod_write_word(t->camera_counter, 3);
        else if ((int32_t)c >= 5) psx_mod_write_word(t->camera_counter, 0);
    }
    return 1;
}

static int vs_sprites(struct CPUState* c)    { return sprites(c, &k_tables[0]); }
static int rp_sprites(struct CPUState* c)    { return sprites(c, &k_tables[1]); }
static int arena_sprites(struct CPUState* c) { return sprites(c, &k_tables[2]); }
static int link_sprites(struct CPUState* c)  { return sprites(c, &k_tables[3]); }
static int rp_camera(struct CPUState* c)     { return camera(c, &k_tables[1]); }
static int arena_camera(struct CPUState* c)  { return camera(c, &k_tables[2]); }
static int link_camera(struct CPUState* c)   { return camera(c, &k_tables[3]); }

/* ---- SELECT MAP: list the built stages after 20-29 -------------------------------------------------------- */

#define MENU_MAP_BYTE   0x8003BCDCu
#define MENU_PREVIEW    0x800A777Cu   /* preview reload; reads the map byte at 0x800A77B4 */
#define MENU_FROM_ARROW 0x800A75E0u   /* return address of the call after Left / Right (0x800A75D8) */
#define MENU_KEEP_LBU   0x800A7718u   /* ○ path: lbu v1, 0x82(s1), the stage kept from opening SELECT MAP */
#define MENU_DISC_BUSY  0x8004F860u   /* low 16 bits non-zero = picture / disc queue busy */
#define MENU_DISC_KICK  0x8004F690u   /* called once by the preview routine when the queue is busy, before it waits */
#define MENU_ALLOC      0x8004F0C4u   /* (bytes) -> buffer in main RAM */
#define MENU_FREE       0x8004F114u   /* (buffer) */
#define MENU_TIM_UPLOAD 0x8004EA78u   /* (TIM in RAM): colours + picture to VRAM (what PICTURE and the queue use) */
#define GPU_DRAW_SYNC   0x8002D27Cu   /* exe: DrawSync(0) */

static int built(int stage)
{
    if (stage >= 20 && stage < FIRST_BUILT) return 1;
    if (stage < FIRST_BUILT || stage > LAST_STAGE) return 0;
    if (stage >= FIRST_MOA && !moa_stage((uint32_t)stage)) return 0;
    char name[24];
    snprintf(name, sizeof name, "a2-e%03d.bin", 5 * stage + 1);
    FILE* f = open_stage_file(name, "rb");
    if (f) fclose(f);
    return f != NULL;
}

static int step(int from, int dir)   /* next playable stage from `from` in direction dir, wrapping 20..52 */
{
    int s = from;
    for (int n = 0; n <= LAST_STAGE - 20; n++) {
        s += dir;
        if (s > LAST_STAGE) s = 20;
        if (s < 20) s = LAST_STAGE;
        if (built(s)) return s;
    }
    return from;
}

/* MoA stage n's SELECT MAP picture from the pack: the same steps as the game's PICTURE (0x8004EA2C) after its disc
 * read: TIM in a menu buffer, upload, DrawSync, free. First waits out the picture queue the way the preview routine
 * does, so a picture still on its way for the stage before can't land on top. 1 = shown. */
#define PREVIEW_MAX 0x3000

static int show_moa_preview(struct CPUState* cpu, int stage)
{
    char name[24];
    snprintf(name, sizeof name, "preview-%d.tim", stage);
    FILE* f = open_stage_file(name, "rb");
    if (!f) return 0;
    uint8_t tim[PREVIEW_MAX];
    const size_t n = fread(tim, 1, sizeof tim, f);
    const int more = fgetc(f) != EOF;
    fclose(f);
    /* 8-bit TIM with colours at (0, 506) and the picture at Phantasma's preview spot (896, 0), 50 x 100 halfwords */
    static const uint8_t head[8] = { 0x10, 0, 0, 0, 9, 0, 0, 0 };
    if (more || n < 20 || memcmp(tim, head, 8) != 0) { note("preview file is not as the pack maker writes it"); return 0; }
    const uint32_t clut_len = (uint32_t)tim[8] | (uint32_t)tim[9] << 8 | (uint32_t)tim[10] << 16;
    const uint32_t img_at = 8u + clut_len;
    if (img_at + 12u > n) { note("preview file is not as the pack maker writes it"); return 0; }
    const uint8_t* r = tim + img_at + 4;
    if ((r[0] | r[1] << 8) != 896 || (r[2] | r[3] << 8) != 0 || (r[4] | r[5] << 8) != 50 || (r[6] | r[7] << 8) != 100) {
        note("preview file is not at Phantasma's preview spot, left out");
        return 0;
    }
    const uint32_t ra = cpu->gpr[31];
    if (psx_mod_call_guest(cpu, MENU_DISC_BUSY, ra, 0, 0, 0, 0) & 0xFFFFu) {
        (void)psx_mod_call_guest(cpu, MENU_DISC_KICK, ra, 0, 0, 0, 0);
        int spins = 0;
        while (psx_mod_call_guest(cpu, MENU_DISC_BUSY, ra, 0, 0, 0, 0) & 0xFFFFu)
            if (++spins > 1000000) { note("picture queue never emptied: preview left out"); return 0; }
    }
    const uint32_t buf = psx_mod_call_guest(cpu, MENU_ALLOC, ra, (uint32_t)n, 0, 0, 0);
    if (buf < 0x80000000u || buf >= 0x80200000u) { note("no menu buffer for the preview"); return 0; }
    for (size_t i = 0; i + 4 <= n; i += 4)
        psx_mod_write_word(buf + (uint32_t)i, (uint32_t)tim[i] | (uint32_t)tim[i + 1] << 8
                           | (uint32_t)tim[i + 2] << 16 | (uint32_t)tim[i + 3] << 24);
    for (size_t i = n & ~(size_t)3; i < n; i++) psx_mod_write_byte(buf + (uint32_t)i, tim[i]);
    (void)psx_mod_call_guest(cpu, MENU_TIM_UPLOAD, ra, buf, 0, 0, 0);
    (void)psx_mod_call_guest(cpu, GPU_DRAW_SYNC, ra, 0, 0, 0, 0);
    (void)psx_mod_call_guest(cpu, MENU_FREE, ra, buf, 0, 0, 0);
    return 1;
}

static int s_last = -1;
static double s_last_ms = 0;

/* 1 if the game's arrow step (by one, 29 <-> 20 wrap) turns `prev` into `cur` */
static int stepped_from(int prev, int cur)
{
    if (prev < 20 || prev > LAST_STAGE) return 0;
    return cur == prev + 1 || cur == prev - 1 || (prev == 29 && cur == 20) || (prev == 20 && cur == 29);
}

static double now_ms(void)
{
    struct timespec ts;
    if (!timespec_get(&ts, TIME_UTC)) return 0;
    return (double)ts.tv_sec * 1000.0 + (double)ts.tv_nsec / 1e6;
}

/* The menu takes a held arrow as a new press every few frames; on the disc's stages the preview load in between
 * slows that down. MoA stages load no preview, so a held arrow would fly past them: a change from or to a MoA
 * stage sooner than this after the last one is ignored. */
#define MOA_STEP_MS 180.0

static int preview(struct CPUState* cpu)
{
    if (psx_mod_netplay_is_active()) return 0;
    if (psx_mod_read_word(0x800A77B4u) != 0x9045BCDCu || psx_mod_read_word(0x800A77C0u) != 0x24A50020u) return 0;
    const int cur = psx_mod_read_byte(MENU_MAP_BYTE);
    int want = cur;
    if (cpu->gpr[31] == MENU_FROM_ARROW) {
        /* The game stepped the stage before by one and wrapped 29 <-> 20; from 30 and up it didn't wrap. The stage
         * before is the one this hook last saw; on the first arrow after opening SELECT MAP (nothing seen yet, or
         * a stage from an earlier visit) it is the one the menu kept for ○ at task +0x82 (task in s1). */
        int prev = s_last;
        if (!stepped_from(prev, cur) && psx_mod_read_word(MENU_KEEP_LBU) == 0x92230082u) {
            const uint32_t task = cpu->gpr[17];
            if (task >= 0x80000000u && task < 0x80200000u) prev = psx_mod_read_byte(task + 0x82u);
        }
        if (stepped_from(prev, cur)) {
            const int dir = (cur == prev + 1 || (prev == 29 && cur == 20)) ? +1 : -1;
            want = step(prev, dir);
            if (s_last != prev) { s_last = prev; s_last_ms = 0; }   /* no gate on the first step */
        }
    }
    const double t = now_ms();
    int held_back = 0;
    if (want != s_last && s_last >= FIRST_MOA && t - s_last_ms < MOA_STEP_MS) { want = s_last; held_back = 1; }
    if (want != cur) psx_mod_write_byte(MENU_MAP_BYTE, (uint8_t)want);
    if (want != s_last) s_last_ms = t;
    s_last = want;
    /* MENU_TIM want + 32 is no stage preview for 40 and up (72-84 are paint colour sets): skip the picture load and
     * show the pack's picture instead (not when the gate above turned a held arrow back: the picture is already up).
     * The routine has nothing else to do: it waits for the picture queue, then queues. */
    if (want >= FIRST_MOA) {
        if (!held_back) (void)show_moa_preview(cpu, want);
        return 1;
    }
    return 0;                                     /* the game's routine loads the picture for the byte */
}

/* ---- the arena's stage picker: the MoA stages after Phantasma's 13 ----------------------------------------- */

/* Before an arena fight the menu asks to confirm with the stage's picture (FDAT 201 0x800B064C opens it,
 * 0x800B08E0 runs it each frame). Left / Right there already pick the stage: they step 0x8003BCD4, an index into the
 * 13-entry table 0x800BD6D4 (stage, picture) and wrap 12 <-> 0, then call 0x800B0CC4 to load that picture; the
 * launch (0x800B147C) writes table[index] into both player blocks +0x25D. ○ cancels and puts the index back.
 * Here the list goes on past entry 12 into each MoA stage in the pack (stages-picked.md §8c): while one is picked the
 * game's index stays parked where it was, the pack's picture is shown, and the arena's first stage load uses it. */
#define ARENA_INDEX     0x8003BCD4u
#define ARENA_TABLE     0x800BD6D4u
#define ARENA_ENTRIES   13
#define ARENA_OPEN      0x800B064Cu   /* (task): first call opens the window and queues the picture */
#define ARENA_FRAME     0x800B08E0u   /* (task): per frame: arrows, × confirm, ○ cancel */
#define ARENA_PICTURE   0x800B0CC4u   /* (): waits for the picture queue, queues MENU_TIM table[index].1 + 0x34 */
#define RA_ARENA_ARROWS 0x800B09E8u   /* its call after an arrow (0x800B09E0) */

static int s_arena_before = -1;      /* the index as the frame routine started */
static int s_arena_moa = 0;          /* MoA stage picked (40-52), 0 = the game's own list */
static double s_arena_ms = 0;        /* when the pick last changed */

static int arena_menu_ok(void)
{
    return !psx_mod_netplay_is_active() && psx_mod_read_word(0x800B0D00u) == 0x9042BCD4u
        && psx_mod_read_word(0x800B147Cu) == 0x9042BCD4u && psx_mod_read_byte(ARENA_TABLE) == 20u;
}

static int arena_open(struct CPUState* cpu)
{
    /* first call of the window (task +0x7C +0x45 == 0): a new pick starts from the game's own entry */
    const uint32_t task = cpu->gpr[4];
    if (task >= 0x80000000u && task < 0x80200000u && psx_mod_read_byte(task + 0x7Cu + 0x45u) == 0) s_arena_moa = 0;
    return 0;
}

static int arena_frame(struct CPUState* cpu)
{
    (void)cpu;
    if (arena_menu_ok()) s_arena_before = psx_mod_read_byte(ARENA_INDEX);
    return 0;
}

static int moa_next(int from, int dir)   /* next MoA stage in the pack after `from` (0 = from the edge), 0 = none */
{
    for (int s = from ? from + dir : (dir > 0 ? FIRST_MOA : LAST_STAGE); s >= FIRST_MOA && s <= LAST_STAGE; s += dir)
        if (moa_stage((uint32_t)s)) return s;
    return 0;
}

static int arena_picture(struct CPUState* cpu)
{
    if (!arena_menu_ok() || cpu->gpr[31] != RA_ARENA_ARROWS) return 0;
    const int before = s_arena_before, cur = psx_mod_read_byte(ARENA_INDEX);
    if (before < 0 || before >= ARENA_ENTRIES || cur >= ARENA_ENTRIES) return 0;
    const int dir = cur == (before + 1) % ARENA_ENTRIES ? +1 : -1;
    /* A held arrow repeats every few frames; with no disc picture load in between it would fly through the MoA
     * stages (seen in the sandbox: one press went 52 -> 40), so as in SELECT MAP a step from a MoA stage sooner
     * than MOA_STEP_MS after the last change is undone. */
    const double t = now_ms();
    if (s_arena_moa && t - s_arena_ms < MOA_STEP_MS) {
        psx_mod_write_byte(ARENA_INDEX, (uint8_t)before);
        return 1;                                 /* the picture is already up */
    }
    s_arena_ms = t;
    if (s_arena_moa) {                            /* stepping among the MoA stages; the index stays parked */
        const int next = moa_next(s_arena_moa, dir);
        if (next) {
            s_arena_moa = next;
            psx_mod_write_byte(ARENA_INDEX, (uint8_t)before);
        } else {                                  /* off either end: back into the game's list */
            s_arena_moa = 0;
            psx_mod_write_byte(ARENA_INDEX, (uint8_t)(dir > 0 ? 0 : ARENA_ENTRIES - 1));
        }
    } else if ((dir > 0 && before == ARENA_ENTRIES - 1) || (dir < 0 && before == 0)) {   /* the game wrapped */
        const int next = moa_next(0, dir);
        if (next) {
            s_arena_moa = next;
            psx_mod_write_byte(ARENA_INDEX, (uint8_t)before);
        }
    }
    s_arena_before = psx_mod_read_byte(ARENA_INDEX);
    if (!s_arena_moa) return 0;                   /* the game loads the picture for its entry */
    (void)show_moa_preview(cpu, s_arena_moa);     /* no preview file: the last picture stays */
    return 1;
}

/* The arena engine's first stage load: the MoA stage picked in the window, once. */
static int arena_pick(void)
{
    const int s = s_arena_moa;
    s_arena_moa = 0;
    return s && moa_stage((uint32_t)s) ? s : -1;
}

PSX_MOD_CONSTRUCTOR(acg_stage_files_register)
{
    static const uint32_t menu[2] = { 0x27BDFFE8u, 0xAFBF0010u };
    static const uint32_t cam[2] = { 0x3C028004u, 0x244324E8u };
    static int (*const spr_fn[4])(struct CPUState*) = { vs_sprites, rp_sprites, arena_sprites, link_sprites };
    static int (*const cam_fn[4])(struct CPUState*) = { NULL, rp_camera, arena_camera, link_camera };
    static uint32_t spr_words[4][2];
    static char names[8][40];
    if (func_override_add_guarded("acg:stages:select-map", MENU_PREVIEW, preview, menu, 2, 0) != FO_OK)
        note("could not register the SELECT MAP hook");
    static const uint32_t a_open[2] = { 0x27BDFFD0u, 0xAFB00020u };
    static const uint32_t a_frame[2] = { 0x27BDFFC8u, 0xAFB40030u };
    if (func_override_add_guarded("acg:stages:arena-open", ARENA_OPEN, arena_open, a_open, 2, 0) != FO_OK
        || func_override_add_guarded("acg:stages:arena-frame", ARENA_FRAME, arena_frame, a_frame, 2, 0) != FO_OK
        || func_override_add_guarded("acg:stages:arena-picture", ARENA_PICTURE, arena_picture, menu, 2, 0) != FO_OK)
        note("could not register the arena stage picker hooks");
    for (int i = 0; i < 4; i++) {
        const struct tables* t = &k_tables[i];
        spr_words[i][0] = t->sprite_w0;
        spr_words[i][1] = t->sprite_w1;
        snprintf(names[2 * i], sizeof names[0], "acg:stages:%s-sprites", t->e->what);
        if (func_override_add_guarded(names[2 * i], t->sprites, spr_fn[i], spr_words[i], 2, 0) != FO_OK)
            fprintf(stderr, "[acg stages] could not register the %s sprite-pool hook\n", t->e->what);
        if (!cam_fn[i]) continue;
        snprintf(names[2 * i + 1], sizeof names[0], "acg:stages:%s-camera", t->e->what);
        if (func_override_add_guarded(names[2 * i + 1], t->camera, cam_fn[i], cam, 2, 0) != FO_OK)
            fprintf(stderr, "[acg stages] could not register the %s camera hook\n", t->e->what);
    }
}
