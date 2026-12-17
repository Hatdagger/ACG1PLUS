/* Project Phantasma: the launcher's direct starts, on the game side (ladder 0.3).
 *
 * The launcher's choice arrives in the environment (acg_start.h). Nothing
 * changes until the game is about to open its title screen for the first
 * time (0x8009E308, called by the menu module's start-up). There:
 *
 *   NEW GAME     the title's SCENARIO row and NEW GAME row are replayed and
 *                the title's own task carries on from there: the game opens
 *                its name entry, then the hub, by itself
 *   LOAD GAME    the save goes into memory the way the game's LOAD copies it,
 *                the card screen's finish is replayed and the hub opens
 *   VERSUS       the title's VS row (split-screen) is replayed: the game's VS
 *                menu opens
 *   LAUNCH GAME  the title opens, without the logos and intro movie unless
 *                FULL BOOT is on (the title's own "skip" argument)
 *   MISSION      MISSION SELECT (free play): the starting AC, or a save's AC,
 *                is put in the garage and the picked mission starts at once,
 *                the way the garage's TEST does it (0x80070BC8), with the
 *                mission's number in place of the test stage 19, the
 *                mission's music, and no "back from the test" flag. Any game's mission can be picked
 *                (Phantasma 0-16, Master of Arena 20-39, AC1 50-119), as long
 *                as its pack is there (acg_mission_files.c serves the files).
 *                When the menu comes back after it, the game closes so the
 *                launcher's list returns (acg_escape.c), or, when no
 *                launcher started it, the title opens. Nothing is saved.
 *
 * NEW, LOAD, VS and MISSION happen once per start; after that a title is the player's
 * (opened without logos). Every road replays what the game itself does, as
 * mapped in docs/research/mapping/direct-starts.md (and boot-loads.md PP-5).
 * Before anything is changed, the first code word of every routine used is
 * checked, so another disc or module just gets the normal title.
 *
 * Reconsidered against the Master of Arena version (reference/moa-build/,
 * idea only, none of its code): the choice comes from the environment (the
 * launcher is its own program now); only the menu start-up's call is acted
 * on; NEW GAME reuses the real title task instead of building one; the hub's
 * background copies are filled before the hub opens, because the hub draws
 * them the moment it opens (direct-starts.md §5, the old black hub); VS is new.
 *
 * Project Phantasma USA (SLUS-00670) addresses. Stands aside during netplay.
 */
#include "acg_start.h"
#include "acg_ac1_save.h"

#include "cpu_state.h"
#include "func_override.h"
#include "mod_netplay.h"
#include "mod_plugins.h"

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef _WIN32
#include <wchar.h>
#endif

/* ---- the game: boot exe + menu module (FDAT 201), see direct-starts.md -------- */
#define G_TITLE_OPEN      0x8009E308u  /* (skip) -> task: opens the title */
#define RA_MENU_START_A   0x80099388u  /* the menu start-up's two calls of it */
#define RA_MENU_START_B   0x80099398u
#define G_NEW_STATE       0x8009F158u  /* title task state: NEW GAME windows -> name entry */
#define G_VS_MENU         0x800A42DCu  /* () -> task */
#define G_HUB_OPEN        0x8004BFA0u  /* () -> task */
#define G_SCENARIO_AC     0x8005895Cu  /* garage = the scenario starting AC */
#define G_VS_AC           0x80058B04u  /* garage = the VS default AC */
#define G_ARENA_RESET     0x800AE088u
#define G_SETTINGS_DEF    0x800AA428u
#define G_SETTINGS_APPLY  0x800AA4B8u
#define G_KILL_GROUP      0x8004E91Cu  /* (group) */
#define G_PICTURE         0x8004EA2Cu  /* (archive, entry): read, to VRAM, at once */
#define G_TIM_QUEUE       0x8004F4D4u  /* (archive, entry): queued, to VRAM */
#define G_AC_TEXTURES     0x800730A4u  /* queue the garage AC's part textures */
#define G_EMBLEM_CLEAR    0x8006844Cu
#define G_PART_LISTS      0x800829A4u  /* owned-part bitmasks */
#define G_FILL_SLOTS      0x80073F08u  /* fill empty slots */
#define G_EMPTY_SLOTS     0x8005C828u  /* (1): stand-ins for empty slots */
#define G_MENU_ALLOC      0x8004F0C4u  /* (bytes) -> buffer in main RAM */
#define G_MENU_FREE       0x8004F114u  /* (buffer) */
#define G_DISC_BUSY       0x8004F860u  /* low 16 bits non-zero = disc queue busy */
#define G_LOAD_IMAGE      0x8002D528u  /* exe: LoadImage(rect, src) */
#define G_STORE_IMAGE     0x8002D588u  /* exe: StoreImage(rect, dst) */
#define G_MOVE_IMAGE      0x8002D5E8u  /* exe: MoveImage(rect, x, y) */
#define G_DRAW_SYNC       0x8002D27Cu  /* exe: DrawSync(0) */

#define G_MODE            0x8003BC86u  /* byte: 0 scenario, 2 split-screen VS */
#define G_MATCH           0x8003BCF4u  /* byte: 255 on SCENARIO */
#define G_EXTRAS          0x8003BD24u  /* 7 bytes: Human PLUS and the flags after it */
#define G_NO_MAIL_NOTICE  0x8003BCDEu  /* byte: LOAD sets it to 1 */
#define G_GARAGE          0x800342B4u  /* 12 part ids */
#define G_OWNED           0x800342F0u  /* owned parts, 256 bytes */
#define G_OWNED_COPY      0x8003BDF8u  /* the card screen's copy of them */
#define G_EMBLEM_RECT     0x800B48A4u  /* RECT (544,384,16,64) */
#define G_EMBLEM_CLUT     0x800B48ACu  /* RECT (256,510,16,1) */
#define G_WEAPON_RECT     0x800B4080u  /* RECT (384,256,64,64): back weapon block, ids >= 51 */
#define G_WEAPON_CLUT     0x800B4088u  /* RECT (320,482,256,1) */
#define G_HUB_TILE_RECT   0x800BC350u  /* RECT (448,192,16,64): hub background tile */
#define G_HUB_TILE_COPY   0x80043180u
#define G_HUB_CLUT_RECT   0x800BC358u  /* RECT (368,225,16,1): its 16 colours */
#define G_HUB_CLUT_COPY   0x80043B80u
#define G_COMPILE         0x8009A238u  /* (player): the garage AC's stat block */
#define G_LEAVE_MENU      0x8005C5E4u  /* leave the menu for a fight */
#define G_MENU_ENTRY      0x80098EF0u  /* every menu start (boot and after each fight) */
#define G_LOADING_PIC     0x80012B04u  /* exe: loading picture (RTIM n) */
#define G_MISSION_SLOT    0x80043108u  /* byte: mission list slot played, -1 = none */
#define G_NEXT_MISSION    0x80042745u  /* player block 1 +0x25D: engine number to start */
#define G_MUSIC           0x8003BC85u  /* byte: fight music, 0xFF = the mission's own */
#define G_GO_TITLE        0x8003BCD6u  /* byte: the next menu start opens the title */
#define PIC_LOADING       61u          /* RTIM 61: NOW LOADING */
#define PP_PICTURES       63u          /* RTIM pictures on the Phantasma disc */
#define TASK_STATE        0x74u        /* task: the routine run each frame, a0 = the task */
#define ARCH_MENU_TIM     4u

/* After the LOAD copy: what LOAD itself calls (0x80067374 ...). */
static const uint32_t k_after_load[] = {
    G_SETTINGS_APPLY, 0x8008A9B0u, 0x80085B50u, 0x80085750u, 0x80093B28u, 0x80093830u };

/* The first two code words of every routine used below, and the RECTs (x,y
 * as one word). Every module loads at 0x800490D0, so this also proves the
 * menu is the module in memory, and that it is this disc's. */
static const struct { uint32_t at, w0, w1; } k_code[] = {
    { G_TITLE_OPEN,     0x27BDFFE8u, 0xAFB00010u }, { G_NEW_STATE,      0x27BDFFD0u, 0xAFB10024u },
    { G_VS_MENU,        0x27BDFFC0u, 0x00002021u }, { G_HUB_OPEN,       0x27BDFFB8u, 0x00002021u },
    { G_SCENARIO_AC,    0x00002821u, 0x3C028003u }, { G_VS_AC,          0x00002821u, 0x3C028003u },
    { G_ARENA_RESET,    0x00002821u, 0 },           { G_SETTINGS_DEF,   0x3C028004u, 0 },
    { G_SETTINGS_APPLY, 0x27BDFFE0u, 0 },           { G_KILL_GROUP,     0x2484FFFEu, 0 },
    { G_PICTURE,        0x27BDFFE8u, 0 },           { G_TIM_QUEUE,      0x27BDFFD8u, 0 },
    { G_AC_TEXTURES,    0x27BDFFE0u, 0 },           { G_EMBLEM_CLEAR,   0x27BDFFE8u, 0x3C04800Bu },
    { G_PART_LISTS,     0x27BDFFC8u, 0 },           { G_FILL_SLOTS,     0x27BDFFE0u, 0 },
    { G_EMPTY_SLOTS,    0x27BDFFE0u, 0 },           { G_MENU_ALLOC,     0x27BDFFE0u, 0 },
    { G_MENU_FREE,      0x27BDFFE8u, 0 },           { G_DISC_BUSY,      0x27BDFFE8u, 0xAFBF0014u },
    { 0x8008A9B0u,      0x3C028019u, 0 },           { 0x80085B50u,      0x24080040u, 0 },
    { 0x80085750u,      0x3C028018u, 0 },           { 0x80093B28u,      0x27BDFFE8u, 0 },
    { 0x80093830u,      0x3C028019u, 0 },
    { G_LOAD_IMAGE,     0x27BDFFE0u, 0 },           { G_STORE_IMAGE,    0x27BDFFE0u, 0 },
    { G_MOVE_IMAGE,     0x27BDFFE0u, 0 },           { G_DRAW_SYNC,      0x3C028004u, 0x9042B9EEu },
    { RA_MENU_START_A - 8u, 0x0C0278C2u, 0x24040001u },   /* jal title open; a0 = 1 */
    { RA_MENU_START_B - 8u, 0x0C0278C2u, 0x00002021u },   /* jal title open; a0 = 0 */
    { G_EMBLEM_RECT,    0x01800220u, 0 },           { G_EMBLEM_CLUT,    0x01FE0100u, 0 },
    { G_WEAPON_RECT,    0x01000180u, 0 },           { G_WEAPON_CLUT,    0x01E20140u, 0 },
    { G_HUB_TILE_RECT,  0x00C001C0u, 0 },           { G_HUB_CLUT_RECT,  0x00E10170u, 0 },
    { G_COMPILE,        0x27BDFFB8u, 0 },           { G_LEAVE_MENU,     0x27BDFFE0u, 0xAFB00010u },
    /* the garage TEST's launch, which MISSION replays: sb -1 to the slot, sb 19 to the next mission */
    { 0x80070C0Cu,      0x2402FFFFu, 0 },           { 0x80070C20u,      0x24020013u, 0xA0622745u },
};

/* LOAD's copy of a Phantasma save (0x80066E28 .. 0x80067348): every byte it
 * writes comes from the save, unchanged. The emblem goes to VRAM (below). */
static const struct { uint32_t dst; uint16_t from, bytes; } k_unpack[] = {
    { 0x800342B4u,  560,  12 },   /* garage part ids */
    { 0x8003BCCEu,  572,   2 },   /* paint pattern / variant */
    { 0x8003BCCCu,  574,   2 },   /* option parts */
    { 0x8003BCD0u,  576,   4 },   /* credits */
    { 0x800344F0u,  580,  36 },   /* AC name, pilot name */
    { 0x800439E0u,  616,  96 },   /* owned-part bitmasks */
    { 0x800342C0u,  712,  48 },   /* paint */
    { 0x800342F0u,  760, 256 },   /* owned parts */
    { 0x800343F0u, 1016, 256 },   /* shop stock */
    { 0x80043108u, 3352, 120 },   /* mission progress */
    { 0x80043A40u, 3472,  56 },   /* settings */
    { 0x80043A78u, 3528,  64 },   /* arena rank and table */
    { 0x8003BD24u, 3592,   7 },   /* Human PLUS and the flags after it */
    { 0x80043AB8u, 3599, 196 },   /* mail table copy */
    { 0x80042E60u, 3795,  52 },   /* arena "beaten" flags */
};
#define SAVE_SUM_AT    512u        /* u32: plain sum of the bytes below */
#define SAVE_SUM_FROM  560u
#define SAVE_SUM_BYTES 3288u
#define SAVE_EMBLEM    1272u       /* 64x64 4-bit pixels -> (544,384) */
#define SAVE_CLUT      3320u       /* 16 colours -> (256,510) */
#define DISC_WAIT_MAX  20000000u   /* safety cap; each check runs a little game time */

/* ---- the launcher's choice ---------------------------------------------------- */
static int s_mode = ACG_START_NONE;
static int s_full_boot = 0;
static int s_pending = 0;          /* NEW / LOAD / VS not done yet for this start */
static int s_env_read = 0;
static int s_inside = 0;           /* our own call of the real title open */
static uint8_t s_save[ACG_SAVE_BYTES];
static uint8_t s_ac1_block[ACG_AC1_BLOCK_BYTES];   /* AC1 block after the save on the card (acg_ac1_save.h) */
static int s_ac1_have = 0;
static int s_have_save = 0;        /* MISSION: play it with s_save's AC */
static int s_mission = -1;         /* MISSION: engine number */
static int s_free_play = 0;        /* 1 from the MISSION start until the menu is back */
static int s_free_play_ran = 0;    /* the mission was launched */

int acg_free_play_active(void) { return s_free_play; }

static void note(const char* what)
{
    psx_mod_counter_add(what, 1);
    fprintf(stderr, "[acg start] %s\n", what);
}

int acg_start_save_ok(const unsigned char* save, unsigned bytes)
{
    if (!save || bytes < ACG_SAVE_BYTES) return 0;
    if (save[0] != 'S' || save[1] != 'C') return 0;
    uint32_t sum = 0;
    for (uint32_t i = 0; i < SAVE_SUM_BYTES; i++) sum += save[SAVE_SUM_FROM + i];
    const uint32_t want = (uint32_t)save[SAVE_SUM_AT] | (uint32_t)save[SAVE_SUM_AT + 1] << 8 |
                          (uint32_t)save[SAVE_SUM_AT + 2] << 16 | (uint32_t)save[SAVE_SUM_AT + 3] << 24;
    return sum == want;
}

int acg_start_set(int mode, int full_boot, const unsigned char* save)
{
    s_env_read = 1;                /* a choice made in this program wins over the environment */
    s_mode = ACG_START_NONE;
    s_pending = 0;
    s_full_boot = 0;
    s_have_save = 0;
    if (mode == ACG_START_LOAD) {
        if (!acg_start_save_ok(save, ACG_SAVE_BYTES)) return 0;
        memcpy(s_save, save, ACG_SAVE_BYTES);
        s_ac1_have = 0;
    } else if (mode == ACG_START_MISSION) {
        s_ac1_have = 0;                            /* the caller sets it once the card's AC1 block is read */
        if (s_mission < 0) return 0;               /* acg_start_set_mission() first */
        if (save) {                                /* a save that doesn't check out: the starting AC */
            s_have_save = acg_start_save_ok(save, ACG_SAVE_BYTES);
            if (s_have_save) memcpy(s_save, save, ACG_SAVE_BYTES);
        }
    } else if (mode != ACG_START_NEW && mode != ACG_START_TITLE && mode != ACG_START_VS) {
        return mode == ACG_START_NONE;
    }
    s_mode = mode;
    s_pending = mode != ACG_START_TITLE;
    s_free_play = mode == ACG_START_MISSION;
    s_free_play_ran = 0;
    s_full_boot = mode == ACG_START_TITLE && full_boot;
    return 1;
}

/* Engine numbers (game/acg_mission_files.h, not built into every region, so
 * repeated here): Phantasma 0-16 (its 17 missions; 19 is the garage TEST),
 * Master of Arena 20-39, AC1 50-119. */
static int mission_valid(unsigned n) { return n <= 16u || (n >= 20u && n < 40u) || (n >= 50u && n < 120u); }
static int from_phantasma(unsigned n) { return n < 20u; }

/* The fight music the mission list's launch gives each Phantasma mission
 * (MIS.T 0, docs/research/mapping/scenario.md §4b; 0xFF = none). The other
 * games' missions get 0xFF, as the garage TEST does: their music isn't
 * brought over yet, and Phantasma's numbers would play other tracks. */
static const uint8_t k_pp_music[17] = { 6, 5, 0xFF, 0xFF, 0xFF, 4, 1, 18, 0xFF, 19, 23, 22, 0, 5, 19, 3, 0xFF };
static uint8_t mission_music(unsigned n) { return n < 17u ? k_pp_music[n] : 0xFFu; }

int acg_start_set_mission(unsigned number)
{
    s_mission = -1;
    if (!mission_valid(number)) return 0;
    s_mission = (int)number;
    return 1;
}

/* A raw 128 KB memory card image: block 0 holds the directory, one 128-byte
 * frame per block (state 0x51 = in use, first block of its file; the file
 * name at +10); block n's data is at n * 8192. */
static FILE* open_card(void)
{
#ifdef _WIN32
    /* The folder may have letters outside the system's code page. */
    const wchar_t* card = _wgetenv(L"ACG1PLUS_START_CARD");
    return card && card[0] ? _wfopen(card, L"rb") : NULL;
#else
    const char* card = getenv("ACG1PLUS_START_CARD");
    return card && card[0] ? fopen(card, "rb") : NULL;
#endif
}

static int read_card_save(const char* name, uint8_t* out)
{
    FILE* f = open_card();
    if (!f) return 0;
    static uint8_t mc[131072];
    const size_t got = fread(mc, 1, sizeof mc, f);
    fclose(f);
    if (got != sizeof mc || mc[0] != 'M' || mc[1] != 'C') return 0;
    const size_t n = strlen(name);
    if (n == 0 || n > 20) return 0;
    for (int i = 1; i < 16; i++) {
        const uint8_t* fr = mc + i * 128;
        if (fr[0] != 0x51 || memcmp(fr + 10, name, n) != 0 || fr[10 + n] != 0) continue;
        memcpy(out, mc + i * 8192, ACG_SAVE_BYTES);
        memcpy(s_ac1_block, mc + i * 8192 + ACG_AC1_BLOCK_AT, ACG_AC1_BLOCK_BYTES);
        return 1;
    }
    return 0;
}

static void read_env(void)
{
    if (s_env_read) return;
    s_env_read = 1;
    const char* what = getenv("ACG1PLUS_START");
    if (!what || !what[0]) return;
    const char* fb = getenv("ACG1PLUS_START_FULL_BOOT");
    const int full_boot = fb && fb[0] == '1';
    int ok = 0;
    if (!strcmp(what, "title")) ok = acg_start_set(ACG_START_TITLE, full_boot, NULL);
    else if (!strcmp(what, "new")) ok = acg_start_set(ACG_START_NEW, 0, NULL);
    else if (!strcmp(what, "vs")) ok = acg_start_set(ACG_START_VS, 0, NULL);
    else if (!strcmp(what, "mission")) {
        const char* m = getenv("ACG1PLUS_START_MISSION");
        char* end = NULL;
        const long n = m && m[0] ? strtol(m, &end, 10) : -1;
        if (n < 0 || !end || *end || !acg_start_set_mission((unsigned)n)) {
            note("acg.start.mission_bad_number");
            acg_start_set(ACG_START_TITLE, 0, NULL);   /* the title, so the player can go on by hand */
            return;
        }
        const char* name = getenv("ACG1PLUS_START_SAVE");
        static uint8_t save[ACG_SAVE_BYTES];
        const int have = name && name[0] && read_card_save(name, save);
        if (name && name[0] && !have) note("acg.start.mission_save_unreadable");   /* starting AC instead */
        ok = acg_start_set(ACG_START_MISSION, 0, have ? save : NULL);
        s_ac1_have = ok && s_have_save;            /* the save's AC1 block came with it (read_card_save) */
        if (ok) fprintf(stderr, "[acg start] mission select: engine number %ld, %s\n", n,
                        s_have_save ? "the save's AC" : "the starting AC");
    }
    else if (!strcmp(what, "load")) {
        const char* name = getenv("ACG1PLUS_START_SAVE");
        static uint8_t save[ACG_SAVE_BYTES];
        if (name && read_card_save(name, save)) {
            ok = acg_start_set(ACG_START_LOAD, 0, save);
            s_ac1_have = ok;
        }
        if (!ok) {
            note("acg.start.load_save_unreadable");
            acg_start_set(ACG_START_TITLE, 0, NULL);   /* the title, so the player can load by hand */
            return;
        }
    }
    if (ok) fprintf(stderr, "[acg start] launcher asked for: %s%s\n", what, full_boot ? " (full boot)" : "");
    else fprintf(stderr, "[acg start] unknown ACG1PLUS_START=%s: normal boot\n", what);
}

/* ---- helpers ------------------------------------------------------------------ */
static uint32_t call(struct CPUState* cpu, uint32_t fn, uint32_t a0, uint32_t a1, uint32_t a2)
{
    return psx_mod_call_guest(cpu, fn, cpu->gpr[31], a0, a1, a2, 0);
}

static uint32_t le32(const uint8_t* p)
{
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

static void write_bytes(uint32_t dst, const uint8_t* src, uint32_t n)
{
    for (uint32_t i = 0; i < n; i++) psx_mod_write_byte(dst + i, src[i]);
}

static int code_ok(void)
{
    for (size_t i = 0; i < sizeof k_code / sizeof k_code[0]; i++) {
        if (psx_mod_read_word(k_code[i].at) != k_code[i].w0) return 0;
        if (k_code[i].w1 && psx_mod_read_word(k_code[i].at + 4u) != k_code[i].w1) return 0;
    }
    return 1;
}

static int is_task(uint32_t t)
{
    return t >= 0x8019CEC0u && t < 0x801B72D0u && (t & 3u) == 0;
}

/* The menu loads most things through a disc queue; wait until it is empty,
 * the way the game's own card screen does before it relies on them
 * (the loop at 0x800533D8). */
static void wait_disc(struct CPUState* cpu, const char* cap_note)
{
    uint32_t spins = 0;
    while ((call(cpu, G_DISC_BUSY, 0, 0, 0) & 0xFFFFu) != 0u)
        if (++spins >= DISC_WAIT_MAX) { note(cap_note); return; }
}

/* ---- the hub background ------------------------------------------------------- */
/* Every hub open draws its background tile (MENU_TIM entry 0's 16x64 block at
 * VRAM (448,192)) and the tile's 16 colours ((368,225)) from two copies in
 * RAM, at once, inside the open. The game fills those copies from VRAM after
 * the title open returns, which is too late for a hub opened in its place. So
 * they are filled here first, from the disc's own data; if that can't be had,
 * from VRAM (MENU_TIM 0 has just been loaded). Read once per program run. */
#define TILE_BYTES 2048u          /* 16 VRAM words x 64 rows */
#define TILE_CLUT_BYTES 32u
static uint8_t s_tile[TILE_BYTES], s_tile_clut[TILE_CLUT_BYTES];
static int s_tile_state = -1;     /* -1 not read, 0 failed, 1 ok */

static int read_hub_tile(void)
{
    static const char k_file[] = "GG/MS/MENU_TIM.T";
    uint32_t size = 0, got = 0;
    if (!psx_mod_read_disc_file(k_file, NULL, 0, &size) || size < 4096u) return 0;
    uint8_t* f = (uint8_t*)malloc(size);
    if (!f) return 0;
    int got_pix = 0, got_clut = 0;
    if (psx_mod_read_disc_file(k_file, f, size, &got) && got == size) {
        /* Archive header: u16 entry count, then each entry's first sector. */
        const uint32_t a = (uint32_t)f[2] | (uint32_t)f[3] << 8;
        const uint32_t b = (uint32_t)f[4] | (uint32_t)f[5] << 8;
        if (b > a && (uint64_t)b * 2048u <= size) {
            const uint8_t* e = f + a * 2048u;
            const uint32_t n = (b - a) * 2048u;
            uint32_t o = 0;
            /* One TIM after another: id 0x10, flags, [colour block], image block;
             * each block: u32 length, u16 x, y, w, h, then the data. */
            while (o + 8u <= n && le32(e + o) == 0x10u) {
                const uint32_t flags = le32(e + o + 4u);
                int ok = 1;
                o += 8u;
                for (int part = (flags & 8u) ? 0 : 1; part < 2; part++) {
                    if (o + 12u > n) { ok = 0; break; }
                    const uint32_t len = le32(e + o);
                    if (len < 12u || len > n - o) { ok = 0; break; }
                    const uint32_t x = (uint32_t)e[o + 4] | (uint32_t)e[o + 5] << 8;
                    const uint32_t y = (uint32_t)e[o + 6] | (uint32_t)e[o + 7] << 8;
                    const uint32_t w = (uint32_t)e[o + 8] | (uint32_t)e[o + 9] << 8;
                    const uint32_t h = (uint32_t)e[o + 10] | (uint32_t)e[o + 11] << 8;
                    if (part == 1 && x == 448u && y == 192u && w == 16u && h == 64u &&
                        len - 12u >= TILE_BYTES) {
                        memcpy(s_tile, e + o + 12u, TILE_BYTES);
                        got_pix = 1;
                    }
                    if (part == 0 && x == 368u && y == 225u && w == 16u && h == 1u &&
                        len - 12u >= TILE_CLUT_BYTES) {
                        memcpy(s_tile_clut, e + o + 12u, TILE_CLUT_BYTES);
                        got_clut = 1;
                    }
                    o += (len + 3u) & ~3u;
                }
                if (!ok) break;
            }
        }
    }
    free(f);
    return got_pix && got_clut;
}

static void hub_tile(struct CPUState* cpu)
{
    if (s_tile_state < 0) s_tile_state = read_hub_tile();
    if (s_tile_state > 0) {
        write_bytes(G_HUB_TILE_COPY, s_tile, TILE_BYTES);
        write_bytes(G_HUB_CLUT_COPY, s_tile_clut, TILE_CLUT_BYTES);
        return;
    }
    note("acg.start.hub_tile_from_vram");
    call(cpu, G_DRAW_SYNC, 0, 0, 0);
    call(cpu, G_STORE_IMAGE, G_HUB_CLUT_RECT, G_HUB_CLUT_COPY, 0);
    call(cpu, G_STORE_IMAGE, G_HUB_TILE_RECT, G_HUB_TILE_COPY, 0);
    call(cpu, G_DRAW_SYNC, 0, 0, 0);
}

/* ---- the roads ---------------------------------------------------------------- */

static void clear_extras(void)
{
    for (uint32_t i = 0; i < 7u; i++) psx_mod_write_byte(G_EXTRAS + i, 0);
}

/* What the title's SCENARIO row does before NEW / LOAD (0x8009EA5C ...),
 * without its sound and its NEW / LOAD box. */
static void scenario(struct CPUState* cpu)
{
    psx_mod_write_byte(G_MATCH, 255);
    psx_mod_write_byte(G_MODE, 0);
    call(cpu, G_SCENARIO_AC, 0, 0, 0);
    call(cpu, G_ARENA_RESET, 0, 0, 0);
    call(cpu, G_SETTINGS_DEF, 0, 0, 0);
    call(cpu, G_SETTINGS_APPLY, 0, 0, 0);
    clear_extras();
    call(cpu, G_KILL_GROUP, 2, 0, 0);
    call(cpu, G_PICTURE, ARCH_MENU_TIM, 0, 0);
    call(cpu, G_PICTURE, ARCH_MENU_TIM, 1, 0);
    call(cpu, G_PICTURE, ARCH_MENU_TIM, 4, 0);
}

/* NEW GAME: the real title task (opened without logos), then the SCENARIO
 * row, then the NEW GAME row (0x8009EFDC ...), which leaves the task at the
 * state that opens the windows and the name entry. */
static int new_game(struct CPUState* cpu)
{
    s_inside = 1;
    const uint32_t task = call(cpu, G_TITLE_OPEN, 1, 0, 0);
    s_inside = 0;
    if (!is_task(task)) { note("acg.start.new_no_task"); cpu->gpr[2] = task; return 1; }
    scenario(cpu);
    call(cpu, G_AC_TEXTURES, 0, 0, 0);
    call(cpu, G_TIM_QUEUE, ARCH_MENU_TIM, 7, 0);
    call(cpu, G_KILL_GROUP, 4, 0, 0);
    psx_mod_write_word(task + TASK_STATE, G_NEW_STATE);
    cpu->gpr[2] = task;
    note("acg.start.new_name_entry");
    return 1;
}

/* LOAD GAME: the SCENARIO row, LOAD's copy and tail (0x80066E28 ...), the
 * card screen's finish as when opened from the title (0x800532C4 ...), then
 * what LOAD's callback does: the hub. */
/* The save into memory, as LOAD and the card screen's finish leave it, with
 * the AC's textures in VRAM. Shared by LOAD GAME and MISSION. */
static void apply_save(struct CPUState* cpu)
{
    for (size_t k = 0; k < sizeof k_unpack / sizeof k_unpack[0]; k++)
        write_bytes(k_unpack[k].dst, s_save + k_unpack[k].from, k_unpack[k].bytes);
    if (!s_ac1_have || !acg_ac1_block_from_card(s_ac1_block)) acg_ac1_progress_reset();   /* as LOAD's own hook */
    /* The emblem and its colours go to VRAM by DMA, which only reaches main
     * RAM, so they go through a menu heap buffer, as LOAD's own card buffer
     * does. */
    const uint32_t buf = call(cpu, G_MENU_ALLOC, ACG_SAVE_BYTES, 0, 0);
    if (buf >= 0x80000000u && buf + ACG_SAVE_BYTES <= 0x80200000u && (buf & 3u) == 0) {
        for (uint32_t i = 0; i < ACG_SAVE_BYTES; i += 4u) psx_mod_write_word(buf + i, le32(s_save + i));
        call(cpu, G_LOAD_IMAGE, G_EMBLEM_RECT, buf + SAVE_EMBLEM, 0);
        call(cpu, G_LOAD_IMAGE, G_EMBLEM_CLUT, buf + SAVE_CLUT, 0);
        call(cpu, G_DRAW_SYNC, 0, 0, 0);
        call(cpu, G_MENU_FREE, buf, 0, 0);
    } else {
        note("acg.start.load_no_emblem_buffer");
    }
    for (size_t i = 0; i < sizeof k_after_load / sizeof k_after_load[0]; i++)
        call(cpu, k_after_load[i], 0, 0, 0);
    psx_mod_write_byte(G_NO_MAIL_NOTICE, 1);

    /* The card screen's finish. */
    for (uint32_t i = 0; i < 256u; i++)
        psx_mod_write_byte(G_OWNED_COPY + i, psx_mod_read_byte(G_OWNED + i));
    call(cpu, G_PART_LISTS, 0, 0, 0);
    call(cpu, G_FILL_SLOTS, 0, 0, 0);
    call(cpu, G_EMPTY_SLOTS, 1, 0, 0);
    call(cpu, G_AC_TEXTURES, 0, 0, 0);
    /* The AC's textures must be in VRAM before the block below moves and
     * before the hub opens (the hub never loads them itself). */
    wait_disc(cpu, "acg.start.load_disc_wait_cap");
    const uint8_t bl = psx_mod_read_byte(G_GARAGE + 6u), br = psx_mod_read_byte(G_GARAGE + 7u);
    if ((bl != 0xFFu && bl >= 51u) || (br != 0xFFu && br >= 51u)) {
        call(cpu, G_MOVE_IMAGE, G_WEAPON_RECT, 768, 448);
        call(cpu, G_MOVE_IMAGE, G_WEAPON_CLUT, 0, 493);
        call(cpu, G_MOVE_IMAGE, G_WEAPON_CLUT, 0, 494);
        call(cpu, G_DRAW_SYNC, 0, 0, 0);
    }
}

static int load_game(struct CPUState* cpu)
{
    scenario(cpu);
    apply_save(cpu);
    hub_tile(cpu);
    cpu->gpr[2] = call(cpu, G_HUB_OPEN, 0, 0, 0);
    note("acg.start.load_hub");
    return 1;
}

/* MISSION SELECT: the AC into the garage, then what the garage's TEST does
 * (0x80070BC8): mission slot -1, the number in player block 1 +0x25D, the
 * music, compile, leave the menu. The copy-backs TEST makes
 * first (0x800857A4 ...) are left out: the menu's mission tables were never
 * filled on this road, and nothing is saved after a free-play mission. */
static int mission(struct CPUState* cpu)
{
    scenario(cpu);
    if (s_have_save) {
        apply_save(cpu);
    } else {
        /* The starting AC, as NEW GAME leaves it before the name entry. */
        call(cpu, G_AC_TEXTURES, 0, 0, 0);
        wait_disc(cpu, "acg.start.mission_disc_wait_cap");
    }
    psx_mod_write_byte(G_MISSION_SLOT, 0xFFu);
    psx_mod_write_byte(G_NEXT_MISSION, (uint8_t)s_mission);
    psx_mod_write_byte(G_MUSIC, mission_music((unsigned)s_mission));
    call(cpu, G_COMPILE, 0, 0, 0);
    call(cpu, G_LEAVE_MENU, 0, 0, 0);
    s_free_play_ran = 1;
    fprintf(stderr, "[acg start] mission select: starting engine mission %d\n", s_mission);
    note("acg.start.mission_launch");
    cpu->gpr[2] = 0;                    /* the menu start doesn't use the title's task */
    return 1;
}

/* VERSUS: the title's VS row, split-screen branch (0x8009EB68 ...). The VS
 * menu sets itself up on a first visit (default AC, settings, stage). */
static int versus(struct CPUState* cpu)
{
    call(cpu, G_EMBLEM_CLEAR, 0, 0, 0);
    call(cpu, G_VS_AC, 0, 0, 0);
    clear_extras();
    call(cpu, G_KILL_GROUP, 2, 0, 0);
    call(cpu, G_PICTURE, ARCH_MENU_TIM, 0, 0);
    psx_mod_write_byte(G_MODE, 2);
    cpu->gpr[2] = call(cpu, G_VS_MENU, 0, 0, 0);
    note("acg.start.vs_menu");
    return 1;
}

static int title_open(struct CPUState* cpu)
{
    if (s_inside) return 0;
    read_env();
    if (s_mode == ACG_START_NONE || psx_mod_netplay_is_active()) return 0;
    const uint32_t ra = cpu->gpr[31];
    if (s_pending && (ra == RA_MENU_START_A || ra == RA_MENU_START_B)) {
        s_pending = 0;                  /* once: a later title is the player's */
        if (!code_ok()) {
            note("acg.start.code_mismatch");
        } else {
            switch (s_mode) {
                case ACG_START_LOAD: return load_game(cpu);
                case ACG_START_NEW:  return new_game(cpu);
                case ACG_START_VS:   return versus(cpu);
                case ACG_START_MISSION: return mission(cpu);
                default: break;
            }
        }
    }
    if (!s_full_boot) cpu->gpr[4] = 1;  /* the title's own "skip logos and intro" */
    return 0;
}

/* Every menu start. After a free-play mission the title opens in place of the
 * mission results and the hub (nothing of a free-play mission is kept), and
 * the game closes when launcher2 started it, so its mission list comes back. */
extern int acg_escape_mission_over(void);

static int menu_entry(struct CPUState* cpu)
{
    (void)cpu;
    if (!s_free_play || !s_free_play_ran || psx_mod_netplay_is_active()) return 0;
    s_free_play = 0;
    s_free_play_ran = 0;
    psx_mod_write_byte(G_GO_TITLE, 1);
    psx_mod_write_byte(G_MISSION_SLOT, 0xFFu);
    note(acg_escape_mission_over() ? "acg.start.mission_over_quit" : "acg.start.mission_over_title");
    return 0;   /* the menu start runs as usual */
}

/* The loading screen before a mission shows RTIM (number + 40). Phantasma has
 * 63 pictures, made for its own missions 0-19; a mission from another game
 * gets NOW LOADING instead of a wrong picture or a read past the end. */
static int loading_picture(struct CPUState* cpu)
{
    if (psx_mod_netplay_is_active() || psx_mod_read_byte(G_MODE) != 0) return 0;
    const uint32_t n = psx_mod_read_byte(G_NEXT_MISSION);
    if (cpu->gpr[4] == n + 40u && (!from_phantasma(n) || cpu->gpr[4] >= PP_PICTURES))
        cpu->gpr[4] = PIC_LOADING;
    return 0;   /* the game's routine shows it */
}

PSX_MOD_CONSTRUCTOR(acg_quick_start_register)
{
    static const uint32_t guard[2] = { 0x27BDFFE8u, 0xAFB00010u };
    /* Credit 0: a launcher choice, not something the PS1 would spend time on.
     * The game routines it calls charge their own time as they run. */
    if (func_override_add_guarded("acg:start", G_TITLE_OPEN, title_open, guard, 2, 0) != FO_OK)
        fprintf(stderr, "[acg start] could not register the title hook\n");
    static const uint32_t g_menu[2] = { 0x27BDFED0u, 0x3C02801Bu };
    static const uint32_t g_pic[2] = { 0x27BDFF60u, 0xAFB20098u };
    /* Both only change a byte or an argument and let the game's routine run. */
    if (func_override_add_guarded("acg:start:menu", G_MENU_ENTRY, menu_entry, g_menu, 2, 0) != FO_OK)
        fprintf(stderr, "[acg start] could not register the menu start hook\n");
    if (func_override_add_guarded("acg:start:loading", G_LOADING_PIC, loading_picture, g_pic, 2, 0) != FO_OK)
        fprintf(stderr, "[acg start] could not register the loading picture hook\n");
}
