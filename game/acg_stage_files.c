/* Extra fight stages in versus: files the disc doesn't have, made on the player's PC.
 *
 * Phantasma's versus engine (FDAT 204) loads a stage as RTIM n (pictures), then FDAT 5n + 1 (the stage's versus
 * code, to 0x8008F5D0), then FDAT 5n + 4 (the stage data), each time reading the stage byte 0x8008F5B0 again.
 * The versus replay engine (FDAT 206) does the same with FDAT 5n + 3 (to 0x8008F828), stage byte 0x8008F808.
 *
 * Stages 30-39 (Phantasma's own): no versus / replay code file on the disc. tools/stageimport/arena_to_vs.py builds
 * them from the arena (or link) file (docs/research/mapping/stages-picked.md §6) into content/pp-stages/
 * a2-e<5n+1>.bin and a2-e<5n+3>.bin; this serves them when the engine asks. Pictures and data come from the disc.
 *
 * Stages 40-52 (Master of Arena stage s plays as n = 40 + (s - 20)): everything comes from
 * tools/stageimport/moa_stage_pack.py (stages-picked.md §8): pictures a1-e<n>, code a2-e<5n+k> (Phantasma's own
 * stage code from a donor stage, its type table pointed at the MoA stage's objects), data a2-e<5n+4> and
 * moa-stages.txt. Phantasma's engines also index two small tables by stage that stop at 39: the sprite-pool
 * routine (versus 0x8007FCF8, replay 0x8007FF78) and the replay camera cycle (0x800751E4). For 40-52 those
 * routines are done here with MoA's own value for the stage (from moa-stages.txt).
 *
 * SELECT MAP (menu, FDAT 201): the map byte 0x8003BCDC is the stage; the arrows step it by one and wrap 29 -> 20 /
 * 20 -> 29, then call 0x800A777C, which loads MENU_TIM stage + 32 as the preview. A pre-hook there moves the byte on to
 * the next stage that can be played: 20-29, then each 30-39 whose versus file is built, then each MoA stage 40-52
 * in the pack (stages-picked.md §7, §8). For a MoA stage the disc's preview entry would be a paint colour set, so the
 * hook skips the game's load and puts the pack's preview-<n>.tim (MoA's own SELECT MAP picture, cut to Phantasma's
 * size by the pack maker) into VRAM with the game's own TIM upload; without that file the last picture stays.
 *
 * Test switch (kept for now, overrides the picker): content/pp-stages/vs-test-stage.txt with a stage number
 * (20-52) makes every versus match load that stage (the byte is set at the first stage load, the RTIM one).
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
#include <time.h>

#define G_LOADER        0x800171B4u
#define JAL(t)          (0x0C000000u | (((t) >> 2) & 0x03FFFFFFu))

#define FIRST_BUILT     30
#define FIRST_MOA       40
#define LAST_STAGE      52

/* FDAT 204 (versus) stage start-up */
#define VS_STAGE_BYTE   0x8008F5B0u   /* lbu -0xA50(s2), s2 = 0x80090000 */
#define VS_LBU_STAGE    0x9242F5B0u   /* lbu v0 / a1, -0xA50(s2): v0 form */
#define VS_LBU_STAGE_A1 0x9245F5B0u
#define VS_RTIM_JAL     0x8004DFB4u   /* loader(1, stage, buffer) */
#define VS_CODE_JAL     0x8004E0B4u   /* loader(2, 5 * stage + 1, 0x8008F5D0) */
#define VS_CODE_DEST    0x8008F5D0u
#define VS_DATA_JAL     0x8004E0D4u   /* loader(2, 5 * stage + 4, buffer) */
#define VS_SPRITES      0x8007FCF8u   /* sprite pool set-up: u16 table 0x8008ADE8[stage] -> 0x800893EA, 256 slots */

/* FDAT 206 (versus replay) stage start-up, stage byte 0x8008F808 */
#define RP_STAGE_BYTE   0x8008F808u
#define RP_LBU_STAGE    0x9242F808u   /* lbu v0, -0x7F8(s2) */
#define RP_LBU_STAGE_A1 0x9245F808u
#define RP_RTIM_JAL     0x8004DEDCu   /* loader(1, stage, buffer) */
#define RP_CODE_JAL     0x8004DFDCu   /* loader(2, 5 * stage + 3, 0x8008F828) */
#define RP_CODE_DEST    0x8008F828u
#define RP_DATA_JAL     0x8004DFFCu   /* loader(2, 5 * stage + 4, buffer) */
#define RP_SPRITES      0x8007FF78u   /* as VS_SPRITES: table 0x8008B03C -> 0x8008963E, slots from 0x801CA514 */
#define RP_CAMERA       0x800751E4u   /* replay camera cycle: u8 table 0x80088BCC[stage], counter 0x801CA4C4 */

static void note(const char* what) { fprintf(stderr, "[acg stages] %s\n", what); }

static int vs_engine_resident(void)
{
    return psx_mod_read_word(VS_RTIM_JAL) == JAL(G_LOADER) && psx_mod_read_word(VS_RTIM_JAL - 4u) == VS_LBU_STAGE_A1
        && psx_mod_read_word(VS_CODE_JAL) == JAL(G_LOADER) && psx_mod_read_word(0x8004E0A4u) == VS_LBU_STAGE
        && psx_mod_read_word(VS_DATA_JAL) == JAL(G_LOADER) && psx_mod_read_word(0x8004E0C0u) == VS_LBU_STAGE;
}

static int replay_engine_resident(void)
{
    return psx_mod_read_word(RP_CODE_JAL) == JAL(G_LOADER) && psx_mod_read_word(0x8004DFCCu) == RP_LBU_STAGE
        && psx_mod_read_word(RP_RTIM_JAL) == JAL(G_LOADER) && psx_mod_read_word(RP_RTIM_JAL - 4u) == RP_LBU_STAGE_A1
        && psx_mod_read_word(RP_DATA_JAL) == JAL(G_LOADER) && psx_mod_read_word(0x8004DFE8u) == RP_LBU_STAGE;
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
        if (fscanf(f, "%d", &s) == 1 && s >= 20 && s <= LAST_STAGE) s_test_stage = s;
        fclose(f);
        if (s_test_stage >= 0) fprintf(stderr, "[acg stages] versus test switch: every match on stage %d\n", s_test_stage);
    }
    return s_test_stage;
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

/* One engine's three stage loads. ra_* are the return addresses of the three loader calls. */
static int serve_stage(struct CPUState* cpu, uint32_t stage, uint32_t ra, uint32_t ra_rtim, uint32_t ra_code,
                       uint32_t k, uint32_t code_dest, const char* what)
{
    if (stage < FIRST_BUILT || stage > LAST_STAGE) return 0;   /* 20-29 have all their files on the disc */
    const int moa = stage >= FIRST_MOA;
    if (moa && !moa_stage(stage)) {
        fprintf(stderr, "[acg stages] %s stage %u: not in the MoA stage pack (moa_stage_pack.py)\n", what, stage);
        return 0;
    }
    if (ra == ra_code) {
        if (cpu->gpr[6] != code_dest) return 0;
        return serve(cpu, 2u, 5u * stage + k, CODE_LIMIT, stage, what);
    }
    if (!moa) return 0;                           /* 30-39: pictures and data are on the disc */
    if (ra == ra_rtim) return serve(cpu, 1u, stage, RTIM_LIMIT, stage, what);
    return serve(cpu, 2u, 5u * stage + 4u, DATA_LIMIT, stage, what);
}

int acg_stage_files_load(struct CPUState* cpu)
{
    const uint32_t ra = cpu->gpr[31];
    if (ra == RP_RTIM_JAL + 8u || ra == RP_CODE_JAL + 8u || ra == RP_DATA_JAL + 8u) {   /* versus replay */
        if (psx_mod_netplay_is_active() || !replay_engine_resident()) return 0;
        return serve_stage(cpu, psx_mod_read_byte(RP_STAGE_BYTE), ra, RP_RTIM_JAL + 8u, RP_CODE_JAL + 8u,
                           3u, RP_CODE_DEST, "replay");
    }
    if (ra != VS_RTIM_JAL + 8u && ra != VS_CODE_JAL + 8u && ra != VS_DATA_JAL + 8u) return 0;
    if (psx_mod_netplay_is_active() || !vs_engine_resident()) return 0;

    if (ra == VS_RTIM_JAL + 8u) {                 /* first load of the stage: the test switch picks it */
        const int t = test_stage();
        if (t >= 0 && (cpu->gpr[4] & 0xFFFFu) == 1u) {
            psx_mod_write_byte(VS_STAGE_BYTE, (uint8_t)t);
            cpu->gpr[5] = (uint32_t)t;
        }
    }
    return serve_stage(cpu, psx_mod_read_byte(VS_STAGE_BYTE), ra, VS_RTIM_JAL + 8u, VS_CODE_JAL + 8u,
                       1u, VS_CODE_DEST, "versus");
}

/* ---- the two per-stage tables that stop at 39 ------------------------------------------------------------- */

/* Sprite pool set-up (same routine in both engines, its own addresses in each):
 *   *(u16*)out = table[stage]; for 256 slots of 0xE0 bytes from slots: *(s16*)(slot + 6) = -1  */
static int sprites(struct CPUState* cpu, uint32_t stage_byte, uint32_t out, uint32_t slots)
{
    const uint32_t s = psx_mod_read_byte(stage_byte);
    if (psx_mod_netplay_is_active() || !moa_stage(s)) return 0;   /* the game's own routine */
    psx_mod_write_half(out, (uint16_t)s_moa_sprite[s]);
    for (uint32_t i = 0; i < 256u; i++) psx_mod_write_half(slots + 6u + 0xE0u * i, 0xFFFFu);
    cpu->gpr[2] = 0x80090000u;                    /* what the routine leaves in v0 (nothing reads it) */
    return 1;
}

static int vs_sprites(struct CPUState* cpu)
{
    if (!vs_engine_resident()) return 0;
    return sprites(cpu, VS_STAGE_BYTE, 0x800893EAu, 0x801DA47Cu);
}

static int rp_sprites(struct CPUState* cpu)
{
    if (!replay_engine_resident()) return 0;
    return sprites(cpu, RP_STAGE_BYTE, 0x8008963Eu, 0x801CA514u);
}

/* Replay camera cycle, called as the replay plays: unless either AC has flag bit 20 set (+0x258 of each player
 * block), count up 0x801CA4C4; kind 0 wraps it at 3, kind 1 jumps 2 -> 3 and wraps at 5 (Phantasma has no kind 2:
 * it leaves the counter alone, as here). */
static int rp_camera(struct CPUState* cpu)
{
    (void)cpu;
    const uint32_t s = psx_mod_read_byte(RP_STAGE_BYTE);
    if (psx_mod_netplay_is_active() || !replay_engine_resident() || !moa_stage(s)) return 0;
    if ((psx_mod_read_word(0x800424E8u + 0x258u) >> 20) & 1u) return 1;
    if ((psx_mod_read_word(0x800424E8u + 0x600u) >> 20) & 1u) return 1;
    const uint32_t c = psx_mod_read_word(0x801CA4C4u) + 1u;
    psx_mod_write_word(0x801CA4C4u, c);
    const int kind = s_moa_camera[s];
    if (kind == 0) {
        if ((int32_t)c >= 3) psx_mod_write_word(0x801CA4C4u, 0);
    } else if (kind == 1) {
        if (c == 2u) psx_mod_write_word(0x801CA4C4u, 3);
        else if ((int32_t)c >= 5) psx_mod_write_word(0x801CA4C4u, 0);
    }
    return 1;
}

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

PSX_MOD_CONSTRUCTOR(acg_stage_files_register)
{
    static const uint32_t menu[2] = { 0x27BDFFE8u, 0xAFBF0010u };
    static const uint32_t vs_spr[2] = { 0x3C02801Eu, 0x2445A47Cu };
    static const uint32_t rp_spr[2] = { 0x3C02801Du, 0x2445A514u };
    static const uint32_t rp_cam[2] = { 0x3C028004u, 0x244324E8u };
    if (func_override_add_guarded("acg:stages:select-map", MENU_PREVIEW, preview, menu, 2, 0) != FO_OK)
        note("could not register the SELECT MAP hook");
    if (func_override_add_guarded("acg:stages:vs-sprites", VS_SPRITES, vs_sprites, vs_spr, 2, 0) != FO_OK)
        note("could not register the versus sprite-pool hook");
    if (func_override_add_guarded("acg:stages:replay-sprites", RP_SPRITES, rp_sprites, rp_spr, 2, 0) != FO_OK)
        note("could not register the replay sprite-pool hook");
    if (func_override_add_guarded("acg:stages:replay-camera", RP_CAMERA, rp_camera, rp_cam, 2, 0) != FO_OK)
        note("could not register the replay camera hook");
}
