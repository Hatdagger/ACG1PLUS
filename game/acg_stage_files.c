/* Extra fight stages in versus: files the disc doesn't have, made on the player's PC.
 *
 * Phantasma's versus engine (FDAT 204) loads a stage as RTIM n (pictures), then FDAT 5n + 1 (the stage's versus
 * code, to 0x8008F5D0), then FDAT 5n + 4 (the stage data), each time reading the stage byte 0x8008F5B0 again.
 * Stages 30-39 have no versus code file on the disc, so they can't be played in versus. tools/stageimport/
 * arena_to_vs.py builds one from the stage's arena file (docs/research/mapping/stages-picked.md §6) into
 * content/pp-stages/a2-e<5n+1>.bin; this serves it when the engine asks for that entry. The versus replay
 * engine (FDAT 206) does the same with FDAT 5n + 3 (to 0x8008F828; built with --replay).
 *
 * SELECT MAP (menu, FDAT 201): the map byte 0x8003BCDC is the stage; the arrows step it by one and wrap 29 -> 20 /
 * 20 -> 29, then call 0x800A777C, which loads MENU_TIM stage + 32 as the preview. A pre-hook there moves the byte on to
 * the next stage that can be played: 20-29, then each 30-39 whose versus file is built (stages-picked.md §7).
 *
 * Test switch (kept for now, overrides the picker): content/pp-stages/vs-test-stage.txt with a stage number
 * (20-39) makes every versus match load that stage (the byte is set at the first stage load, the RTIM one).
 *
 * Project Phantasma USA addresses; the code words around each call are checked first, so another module or disc
 * leaves the game alone. Stands aside during netplay (both sides would need the same files). Nothing here is
 * game data.
 */
#include "acg_mission_files.h"   /* acg_content_dir */
#include "acg_stage_files.h"

#include "cpu_state.h"
#include "func_override.h"
#include "mod_netplay.h"
#include "mod_plugins.h"   /* psx_mod_read/write_* */

#include <stdio.h>
#include <string.h>

#define G_LOADER        0x800171B4u
#define JAL(t)          (0x0C000000u | (((t) >> 2) & 0x03FFFFFFu))

/* FDAT 204 (versus) stage start-up */
#define VS_STAGE_BYTE   0x8008F5B0u   /* lbu -0xA50(s2), s2 = 0x80090000 */
#define VS_LBU_STAGE    0x9242F5B0u   /* lbu v0 / a1, -0xA50(s2): v0 form */
#define VS_LBU_STAGE_A1 0x9245F5B0u
#define VS_RTIM_JAL     0x8004DFB4u   /* loader(1, stage, buffer) */
#define VS_CODE_JAL     0x8004E0B4u   /* loader(2, 5 * stage + 1, 0x8008F5D0) */
#define VS_CODE_DEST    0x8008F5D0u

/* FDAT 206 (versus replay) stage start-up: loader(2, 5 * stage + 3, 0x8008F828), stage byte 0x8008F808 */
#define RP_STAGE_BYTE   0x8008F808u
#define RP_LBU_STAGE    0x9242F808u   /* lbu v0, -0x7F8(s2) at 0x8004DFCC */
#define RP_CODE_JAL     0x8004DFDCu
#define RP_CODE_DEST    0x8008F828u

static void note(const char* what) { fprintf(stderr, "[acg stages] %s\n", what); }

static int vs_engine_resident(void)
{
    return psx_mod_read_word(VS_RTIM_JAL) == JAL(G_LOADER) && psx_mod_read_word(VS_RTIM_JAL - 4u) == VS_LBU_STAGE_A1
        && psx_mod_read_word(VS_CODE_JAL) == JAL(G_LOADER) && psx_mod_read_word(0x8004E0A4u) == VS_LBU_STAGE;
}

static int replay_engine_resident(void)
{
    return psx_mod_read_word(RP_CODE_JAL) == JAL(G_LOADER) && psx_mod_read_word(0x8004DFCCu) == RP_LBU_STAGE;
}

static FILE* open_stage_file(const char* name, const char* mode)
{
    char p[1200];
    snprintf(p, sizeof p, "%spp-stages/%s", acg_content_dir(), name);
    return fopen(p, mode);
}

static int s_test_stage = -2;   /* -2 not read, -1 off */

static int test_stage(void)
{
    if (s_test_stage != -2) return s_test_stage;
    s_test_stage = -1;
    FILE* f = open_stage_file("vs-test-stage.txt", "r");
    if (f) {
        int s;
        if (fscanf(f, "%d", &s) == 1 && s >= 20 && s < 40) s_test_stage = s;
        fclose(f);
        if (s_test_stage >= 0) fprintf(stderr, "[acg stages] versus test switch: every match on stage %d\n", s_test_stage);
    }
    return s_test_stage;
}

/* Copy a whole file into guest RAM; returns bytes copied or -1. */
static long copy_in(FILE* f, uint32_t at)
{
    uint8_t buf[2048];
    long total = 0;
    size_t k;
    while ((k = fread(buf, 1, sizeof buf, f)) > 0) {
        size_t i = 0;
        if ((at & 3u) == 0)
            for (; i + 4 <= k; i += 4)
                psx_mod_write_word(at + (uint32_t)i, (uint32_t)buf[i] | (uint32_t)buf[i + 1] << 8
                                   | (uint32_t)buf[i + 2] << 16 | (uint32_t)buf[i + 3] << 24);
        for (; i < k; i++) psx_mod_write_byte(at + (uint32_t)i, buf[i]);
        at += (uint32_t)k;
        total += (long)k;
        if (total > 0x2000) return -1;            /* stage code files are 4-6 KB; refuse anything bigger */
    }
    return total;
}

/* Serve a built stage code file for stages 30-39 into dest; 1 = served. */
static int serve_code(struct CPUState* cpu, uint32_t stage, uint32_t k, uint32_t dest, const char* what)
{
    const uint32_t arc = cpu->gpr[4] & 0xFFFFu, entry = cpu->gpr[5] & 0xFFFFu;
    if (arc != 2u || entry != 5u * stage + k || cpu->gpr[6] != dest) return 0;
    if (stage < 30u || stage >= 40u) return 0;    /* 20-29 have their own files on the disc */
    char name[24];
    snprintf(name, sizeof name, "a2-e%03u.bin", entry);
    FILE* f = open_stage_file(name, "rb");
    if (!f) {
        fprintf(stderr, "[acg stages] %s on stage %u: %s not built (tools/stageimport/arena_to_vs.py)\n", what, stage, name);
        return 0;
    }
    const long n = copy_in(f, dest);
    fclose(f);
    if (n < 0x200) {
        note("stage file too short or too long, left to the disc");
        return 0;
    }
    fprintf(stderr, "[acg stages] %s stage %u code from content/pp-stages/%s\n", what, stage, name);
    cpu->gpr[2] = 0;                              /* the loader returns 0 once the read is good */
    return 1;
}

int acg_stage_files_load(struct CPUState* cpu)
{
    const uint32_t ra = cpu->gpr[31];
    if (ra == RP_CODE_JAL + 8u) {                 /* versus replay engine (built with --replay) */
        if (psx_mod_netplay_is_active() || !replay_engine_resident()) return 0;
        return serve_code(cpu, psx_mod_read_byte(RP_STAGE_BYTE), 3u, RP_CODE_DEST, "replay");
    }
    if (ra != VS_RTIM_JAL + 8u && ra != VS_CODE_JAL + 8u) return 0;
    if (psx_mod_netplay_is_active() || !vs_engine_resident()) return 0;

    if (ra == VS_RTIM_JAL + 8u) {                 /* first load of the stage: the test switch picks it */
        const int t = test_stage();
        if (t >= 0 && (cpu->gpr[4] & 0xFFFFu) == 1u) {
            psx_mod_write_byte(VS_STAGE_BYTE, (uint8_t)t);
            cpu->gpr[5] = (uint32_t)t;
        }
        return 0;                                 /* the disc reads the pictures as usual */
    }

    return serve_code(cpu, psx_mod_read_byte(VS_STAGE_BYTE), 1u, VS_CODE_DEST, "versus");
}

/* ---- SELECT MAP: list the built stages 30-39 after 20-29 -------------------------------------------------- */

#define MENU_MAP_BYTE   0x8003BCDCu
#define MENU_PREVIEW    0x800A777Cu   /* preview reload; reads the map byte at 0x800A77B4 */

static int built(int stage)
{
    if (stage >= 20 && stage < 30) return 1;
    if (stage < 30 || stage >= 40) return 0;
    char name[24];
    snprintf(name, sizeof name, "a2-e%03d.bin", 5 * stage + 1);
    FILE* f = open_stage_file(name, "rb");
    if (f) fclose(f);
    return f != NULL;
}

static int step(int from, int dir)   /* next playable stage from `from` in direction dir, wrapping 20..39 */
{
    int s = from;
    for (int n = 0; n < 20; n++) {
        s += dir;
        if (s > 39) s = 20;
        if (s < 20) s = 39;
        if (built(s)) return s;
    }
    return from;
}

static int s_last = -1;

static int preview(struct CPUState* cpu)
{
    (void)cpu;
    if (psx_mod_netplay_is_active()) return 0;
    if (psx_mod_read_word(0x800A77B4u) != 0x9045BCDCu || psx_mod_read_word(0x800A77C0u) != 0x24A50020u) return 0;
    const int cur = psx_mod_read_byte(MENU_MAP_BYTE);
    int want = cur;
    if (s_last >= 20 && s_last < 40) {
        if (cur == s_last + 1 || (s_last == 29 && cur == 20)) want = step(s_last, +1);       /* Right */
        else if (cur == s_last - 1 || (s_last == 20 && cur == 29)) want = step(s_last, -1);  /* Left */
    }
    if (want != cur) psx_mod_write_byte(MENU_MAP_BYTE, (uint8_t)want);
    s_last = want;
    return 0;                                     /* the game's routine loads the picture for the byte */
}

PSX_MOD_CONSTRUCTOR(acg_stage_files_register)
{
    static const uint32_t words[2] = { 0x27BDFFE8u, 0xAFBF0010u };
    if (func_override_add_guarded("acg:stages:select-map", MENU_PREVIEW, preview, words, 2, 0) != FO_OK)
        note("could not register the SELECT MAP hook");
}
