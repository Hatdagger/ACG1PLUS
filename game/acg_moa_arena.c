/* Master of Arena's main arena as a second ladder on Phantasma's arena screen.
 *
 * Phantasma's arena screen (menu FDAT 201, opener 0x800AE330) shows 49 opponents and the player. Each opponent
 * has a fixed number n = 0 .. 48 that picks its name pair (MENU_TIM 482), prize (483), build (382) and AI record
 * (arena engine FDAT 205, 0x8008E498 + 60 n). Master of Arena's main arena also has 49 Ravens, so its roster fits
 * the same screen line for line (docs/research/mapping/moa-arena.md). This file puts it there:
 *
 * 1. Switch: L1 or R1 (each new press) on the arena list flips between Phantasma's ladder and MoA's (only when the pack is
 *    there). The list is built again at once; the header's CHALLENGE reads "MoA ARENA" while MoA's is shown.
 * 2. Roster: after the list builder 0x800AE59C has run with its files loaded, the name and prize buffers it
 *    uses (task +0xAC / +0xA8) get MoA's (names.bin, rewards.bin); Phantasma's are kept to put back on a flip.
 *    Before the opponent's part textures load (0x800B1538(builds, n)) the build buffer (MENU_TIM 382) gets
 *    MoA's builds (builds.bin), so the textures, the compile and the fight all use MoA's AC.
 * 3. AI: when a MoA ladder fight starts, the arena engine's AI setup 0x8004DDBC finds MoA's record for that
 *    Raven (ai.bin, converted to Phantasma's 60-byte form) in its table slot n. The engine is loaded from the
 *    disc for every fight, so the slot is Phantasma's again next time.
 * 4. Rank: the ladders keep separate ranks. Phantasma's rank (0x80043A78) and beaten flags (0x80042E60) are in
 *    RAM everywhere except on the arena screen while MoA's ladder is shown; MoA's are kept in
 *    content/moa-arena/ladder.txt (one MoA ladder for the PC, not per memory card save: a first step). So a save
 *    made anywhere keeps Phantasma's own rank.
 * 5. Prizes: the game pays MoA's prize money itself. A MoA part prize whose part Phantasma has (arena.txt
 *    "prize" lines) is added to the owned parts when the payout starts, without the picture window: Phantasma's
 *    prize screen only knows its own 9 pictures.
 * 6. Opponent panel: ✕ on a line opens the panel with the Raven's description, emblem and pilot portrait. The
 *    list input reads the text through its own small loader 0x800AF46C(entry) and the two pictures through the
 *    menu's picture loader 0x8004F4D4(4, entry), all from MENU_TIM (232 + n text, 282 + n emblem, 332 + n
 *    portrait; the player's line: 432 + line text, 381 portrait). MoA keeps the same four groups in the same
 *    forms (same picture sizes and screen places), so while MoA's ladder is shown both loaders hand over MoA's
 *    (text.bin, emblems.bin, portraits.bin) instead of queueing a disc read: the text goes into a buffer from
 *    the menu's own allocator, a picture goes through the menu's own "picture arrived" routine 0x8004F900.
 *    These three files are optional: without them the panel keeps Phantasma's for the same line.
 *
 * Files in content/moa-arena/, made on the player's PC from their own discs by tools/arenaimport/
 * moa_arena_pack.py. No files = nothing changes. Project Phantasma USA addresses; every hook checks its code
 * words first, so another disc or module leaves the game alone. Stands aside during netplay.
 */
#include "acg_mission_files.h"   /* acg_content_dir */

#include "cpu_state.h"
#include "func_override.h"
#include "mod_netplay.h"
#include "mod_plugins.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* menu (FDAT 201) */
#define G_OPENER        0x800AE330u   /* arena screen opener */
#define G_BUILDER       0x800AE59Cu   /* list builder state (books a fight that just ended) */
#define G_PAYOUT        0x800AE84Cu   /* prize money state */
#define G_LIST_INPUT    0x800AEEA8u
#define G_EXIT          0x800AF418u   /* ○ -> hub */
#define G_LAUNCH        0x800B13C0u   /* fight launch state */
#define G_TEXTURES      0x800B1538u   /* (builds, n): opponent part textures */
#define T_STATE         0x74u         /* task: current state routine */
#define T_PRIZES        0xA8u         /* task +0x7C +0x2C: prize records, 50 x 8 */
#define T_NAMES         0xACu         /* task +0x7C +0x30: name pairs, 100 x 24 */
#define HDR_TEXT        0x8004BDF0u   /* "CHALLENGE" (12 bytes with padding) */
#define G_PANEL_TEXT    0x800AF46Cu   /* (entry): MENU_TIM entry -> new heap buffer (queued read), returns it */
#define G_PANEL_TEXT_RA 0x800AF494u   /* its return address after the allocator call */
#define G_TIM_QUEUE     0x8004F4D4u   /* (archive, entry): queue a picture read; 0x8004F900 shows it */
#define G_TIM_QUEUE_RA  0x8004F4FCu
#define G_TIM_ARRIVED   0x8004F900u   /* (buffer): picture into video memory, wait, free the buffer */
#define G_MENU_ALLOC    0x8004F0C4u   /* (bytes) -> buffer; waits until there is room */
#define ARC_MENU_TIM    4u
#define E_TEXT          232u          /* 50: opponent n; 281 = opponent 0 once beaten */
#define E_EMBLEM        282u
#define E_PORTRAIT      332u          /* 50: opponent n; 381 = the player */
#define E_OWN_TEXT      432u          /* 50: the player's own, by ladder line */

/* arena engine (FDAT 205) */
#define G_AI_SETUP      0x8004DDBCu
#define AI_TABLE        0x8008E498u   /* 49 x 60 */

/* exe RAM */
#define RANK            0x80043A78u   /* u32: 50 - opponents beaten */
#define BEATEN          0x80042E60u   /* u8 per opponent number */
#define OPPONENT        0x8003BD2Eu   /* opponent number of the next / last fight */
#define AI_PICK         0x80042AECu   /* player block 2 +0x25C: AI record number */
#define OWNED           0x800342F0u
#define MENU_HELD       0x8019CEA4u   /* menu pad: held (P1 low half) */
#define PAD_L1          0x0004u
#define PAD_R1          0x0008u

#define OPPONENTS       49
#define LINES           50
#define NAMES_BYTES     4096u
#define PRIZE_BYTES     (LINES * 8u)
#define BUILD_BYTES     (LINES * 64u)
#define AI_BYTES        (OPPONENTS * 60u)
#define TEXT_SLOT       160u
#define TEXT_BYTES      (2 * LINES * TEXT_SLOT)
#define EMBLEM_BYTES    2112u
#define PORTRAIT_BYTES  15904u

enum { LADDER_PP = 0, LADDER_MOA = 1 };

static void note(const char* what) { fprintf(stderr, "[acg moa arena] %s\n", what); }

/* ---- the pack ------------------------------------------------------------------------------------------- */

static int s_pack = -1;                       /* -1 not read, 0 missing / bad, 1 ready */
static uint8_t s_names[NAMES_BYTES], s_prizes[PRIZE_BYTES], s_builds[BUILD_BYTES], s_ai[AI_BYTES];
static int s_prize_part[OPPONENTS];           /* owned index, or -1 */
static uint8_t* s_text;                       /* panel: 100 x 160, or NULL */
static uint8_t* s_emblems;                    /* 50 x 2,112, or NULL */
static uint8_t* s_portraits;                  /* 50 x 15,904, or NULL */

static FILE* open_pack(const char* name, const char* mode)
{
    char p[1200];
    snprintf(p, sizeof p, "%smoa-arena/%s", acg_content_dir(), name);
    return fopen(p, mode);
}

static int read_exact(const char* name, uint8_t* out, size_t n)
{
    FILE* f = open_pack(name, "rb");
    if (!f) return 0;
    size_t got = fread(out, 1, n, f);
    int extra = fgetc(f) != EOF;
    fclose(f);
    if (got != n || extra) fprintf(stderr, "[acg moa arena] %s is not %u bytes\n", name, (unsigned)n);
    return got == n && !extra;
}

/* An optional file of exactly n bytes, kept for the session; NULL when it is absent or another size. */
static uint8_t* read_optional(const char* name, size_t n)
{
    FILE* f = open_pack(name, "rb");
    if (!f) return NULL;
    fclose(f);
    uint8_t* p = (uint8_t*)malloc(n);
    if (p && !read_exact(name, p, n)) { free(p); p = NULL; }
    return p;
}

static int pack_ready(void)
{
    if (s_pack >= 0) return s_pack;
    s_pack = 0;
    for (int i = 0; i < OPPONENTS; i++) s_prize_part[i] = -1;
    FILE* f = open_pack("arena.txt", "r");
    if (!f) return 0;
    char line[512];
    if (!fgets(line, sizeof line, f) || strncmp(line, "acg1plus-moa-arena 1", 20) != 0) {
        note("arena.txt is not format 1, the MoA ladder is off");
        fclose(f);
        return 0;
    }
    while (fgets(line, sizeof line, f)) {
        int n, idx;
        if (sscanf(line, "prize %d %d", &n, &idx) == 2 && n >= 0 && n < OPPONENTS && idx > 0 && idx < 256)
            s_prize_part[n] = idx;
    }
    fclose(f);
    if (!read_exact("names.bin", s_names, sizeof s_names) || !read_exact("rewards.bin", s_prizes, sizeof s_prizes)
        || !read_exact("builds.bin", s_builds, sizeof s_builds) || !read_exact("ai.bin", s_ai, sizeof s_ai)) {
        note("pack incomplete, the MoA ladder is off");
        return 0;
    }
    s_text = read_optional("text.bin", TEXT_BYTES);
    s_emblems = read_optional("emblems.bin", LINES * EMBLEM_BYTES);
    s_portraits = read_optional("portraits.bin", LINES * PORTRAIT_BYTES);
    if (!s_text || !s_emblems || !s_portraits)
        note("no MoA panel texts / pictures in the pack (run moa_arena_pack.py again): Phantasma's are shown");
    s_pack = 1;
    note("pack ready: L1 / R1 on the arena list switches to Master of Arena's ladder");
    return 1;
}

/* ---- ladder state --------------------------------------------------------------------------------------- */

typedef struct { uint32_t rank; uint8_t beaten[LINES]; } Ladder;

static int s_mode = LADDER_PP;                /* the ladder the player chose */
static int s_in_ram = LADDER_PP;              /* whose rank / beaten flags are in RAM now */
static Ladder s_pp_saved;                     /* Phantasma's, while MoA's is in RAM */
static Ladder s_moa;
static int s_moa_loaded;
static int s_fight_moa;                       /* the fight that runs / just ran is a MoA ladder fight */
static int s_screen_open;                     /* between the arena screen's opener and its way out */
static uint32_t s_last_held = PAD_L1 | PAD_R1;   /* a button already down on open doesn't count */

static void load_moa_ladder(void)
{
    if (s_moa_loaded) return;
    s_moa_loaded = 1;
    s_moa.rank = LINES;
    memset(s_moa.beaten, 0, sizeof s_moa.beaten);
    FILE* f = open_pack("ladder.txt", "r");
    if (!f) return;
    char line[256];
    if (!fgets(line, sizeof line, f) || strncmp(line, "acg1plus-moa-ladder 1", 21) != 0) {
        fclose(f);
        note("ladder.txt is not format 1, starting the MoA ladder from the bottom");
        return;
    }
    while (fgets(line, sizeof line, f)) {
        unsigned r;
        char flags[LINES + 8];
        if (sscanf(line, "rank %u", &r) == 1 && r >= 1 && r <= LINES) s_moa.rank = r;
        else if (sscanf(line, "beaten %58s", flags) == 1)
            for (int i = 0; i < LINES && flags[i]; i++) s_moa.beaten[i] = flags[i] == '1';
    }
    fclose(f);
}

static void save_moa_ladder(void)
{
    FILE* f = open_pack("ladder.txt", "w");
    if (!f) { note("could not write ladder.txt; the MoA rank is kept until the game closes"); return; }
    char flags[LINES + 1];
    for (int i = 0; i < LINES; i++) flags[i] = s_moa.beaten[i] ? '1' : '0';
    flags[LINES] = 0;
    fprintf(f, "acg1plus-moa-ladder 1\n# Master of Arena ladder rank (50 = bottom) and beaten opponents 0-49\n"
               "rank %u\nbeaten %s\n", (unsigned)s_moa.rank, flags);
    fclose(f);
}

static void read_ram(Ladder* l)
{
    l->rank = psx_mod_read_word(RANK);
    for (uint32_t i = 0; i < LINES; i++) l->beaten[i] = psx_mod_read_byte(BEATEN + i);
}

static void write_ram(const Ladder* l)
{
    psx_mod_write_word(RANK, l->rank);
    for (uint32_t i = 0; i < LINES; i++) psx_mod_write_byte(BEATEN + i, l->beaten[i]);
}

static const char k_challenge[12] = "CHALLENGE";
static const char k_moa_label[12] = "MoA ARENA";

static int header_is(const char* text)
{
    for (uint32_t i = 0; i < 12; i++)
        if (psx_mod_read_byte(HDR_TEXT + i) != (uint8_t)text[i]) return 0;
    return 1;
}

static void set_header(const char* from, const char* to)
{
    if (!header_is(from)) return;
    for (uint32_t i = 0; i < 12; i++) psx_mod_write_byte(HDR_TEXT + i, (uint8_t)to[i]);
}

/* MoA's rank and flags into RAM (Phantasma's kept aside). Safe to call again. */
static void swap_in(void)
{
    if (s_in_ram == LADDER_MOA) return;
    load_moa_ladder();
    read_ram(&s_pp_saved);
    write_ram(&s_moa);
    s_in_ram = LADDER_MOA;
    set_header(k_challenge, k_moa_label);
}

/* Phantasma's rank and flags back into RAM (MoA's saved). Safe to call again. */
static void swap_out(void)
{
    set_header(k_moa_label, k_challenge);
    if (s_in_ram != LADDER_MOA) return;
    read_ram(&s_moa);
    write_ram(&s_pp_saved);
    s_in_ram = LADDER_PP;
    save_moa_ladder();
}

/* ---- the screen's buffers ------------------------------------------------------------------------------- */

static uint32_t s_task;                        /* arena screen task whose buffers we track */
static uint32_t s_buf_names, s_buf_prizes;
static int s_buf_holds;                        /* -1 fresh from the disc (Phantasma's), else LADDER_* */
static uint8_t s_pp_names[NAMES_BYTES], s_pp_prizes[PRIZE_BYTES];

static void copy_out(uint32_t at, uint8_t* out, uint32_t n)
{
    for (uint32_t i = 0; i < n; i++) out[i] = psx_mod_read_byte(at + i);
}

static void copy_in(uint32_t at, const uint8_t* in, uint32_t n)
{
    uint32_t i = 0;
    if ((at & 3u) == 0)
        for (; i + 4 <= n; i += 4)
            psx_mod_write_word(at + i, (uint32_t)in[i] | (uint32_t)in[i + 1] << 8 | (uint32_t)in[i + 2] << 16
                               | (uint32_t)in[i + 3] << 24);
    for (; i < n; i++) psx_mod_write_byte(at + i, in[i]);
}

static int guest_ptr(uint32_t p) { return p >= 0x80010000u && p < 0x801FF000u; }

/* Put the chosen ladder's names and prizes into the screen's buffers (loaded by now). */
static void fill_buffers(uint32_t task)
{
    const uint32_t names = psx_mod_read_word(task + T_NAMES), prizes = psx_mod_read_word(task + T_PRIZES);
    if (!guest_ptr(names) || !guest_ptr(prizes)) return;
    if (task != s_task || names != s_buf_names || prizes != s_buf_prizes) {
        s_task = task; s_buf_names = names; s_buf_prizes = prizes; s_buf_holds = -1;
    }
    if (s_buf_holds < 0) {                      /* Phantasma's, straight from the disc: keep a copy */
        copy_out(names, s_pp_names, NAMES_BYTES);
        copy_out(prizes, s_pp_prizes, PRIZE_BYTES);
        s_buf_holds = LADDER_PP;
    }
    if (s_mode == s_buf_holds) return;
    if (s_mode == LADDER_MOA) {
        copy_in(names, s_names, NAMES_BYTES);
        copy_in(prizes, s_prizes, PRIZE_BYTES);
    } else {
        copy_in(names, s_pp_names, NAMES_BYTES);
        copy_in(prizes, s_pp_prizes, PRIZE_BYTES);
    }
    s_buf_holds = s_mode;
}

/* ---- hooks ---------------------------------------------------------------------------------------------- */

static int active(void) { return !psx_mod_netplay_is_active() && pack_ready(); }

static int opener(struct CPUState* cpu)
{
    (void)cpu;
    if (!active()) return 0;
    s_task = 0;                                 /* new screen: buffers come fresh from the disc */
    s_screen_open = 1;
    s_last_held = PAD_L1 | PAD_R1;
    if (s_mode == LADDER_MOA) set_header(k_challenge, k_moa_label);
    return 0;
}

static int builder(struct CPUState* cpu)
{
    if (!active()) return 0;
    const uint32_t task = cpu->gpr[4];
    if (s_mode == LADDER_MOA) swap_in(); else swap_out();   /* a fight that just ended books into its ladder */
    s_fight_moa = 0;
    func_override_call_original(cpu);
    if (psx_mod_read_word(task + T_STATE) != G_BUILDER) fill_buffers(task);   /* files were in: list built */
    return 1;
}

static int list_input(struct CPUState* cpu)
{
    if (!active()) return 0;
    const uint32_t task = cpu->gpr[4];
    /* Our own edge on the held bits: the menu's "pressed" word stays set while the list is rebuilt, so one
     * press flipped the ladder several times (sandbox test 1). */
    const uint32_t held = psx_mod_read_word(MENU_HELD) & 0xFFFFu;
    const uint32_t down = held & ~s_last_held & (PAD_L1 | PAD_R1);
    s_last_held = held;
    if (!down) return 0;
    s_mode = s_mode == LADDER_MOA ? LADDER_PP : LADDER_MOA;
    if (s_mode == LADDER_MOA) swap_in(); else swap_out();
    fprintf(stderr, "[acg moa arena] ladder: %s\n", s_mode == LADDER_MOA ? "Master of Arena" : "Phantasma");
    psx_mod_write_word(task + T_STATE, G_BUILDER);         /* build the list again next frame */
    return 1;                                              /* this frame's input is used up */
}

static int exit_screen(struct CPUState* cpu)
{
    (void)cpu;
    s_screen_open = 0;
    if (active()) swap_out();
    return 0;
}

static int launch(struct CPUState* cpu)
{
    (void)cpu;
    s_screen_open = 0;
    if (!active()) return 0;
    if (s_in_ram == LADDER_MOA) {
        s_fight_moa = 1;
        swap_out();                             /* Phantasma's rank stays in RAM outside the screen */
    }
    return 0;
}

static int textures(struct CPUState* cpu)
{
    if (!active() || s_mode != LADDER_MOA) return 0;
    const uint32_t builds = cpu->gpr[4];
    if (guest_ptr(builds)) copy_in(builds, s_builds, BUILD_BYTES);
    return 0;
}

/* ---- opponent panel: MoA's texts and pictures ------------------------------------------------------------ */

static int panel_on(void) { return s_screen_open && s_mode == LADDER_MOA && active(); }

/* The panel's text loader: (entry) -> buffer. Ours: a buffer from the same allocator (the panel frees it as
 * usual), filled at once; no disc read is queued. */
static int panel_text(struct CPUState* cpu)
{
    if (!panel_on() || !s_text) return 0;
    const uint32_t entry = cpu->gpr[4] & 0xFFFFu;
    uint32_t slot;
    if (entry >= E_TEXT && entry < E_TEXT + LINES) slot = entry - E_TEXT;
    else if (entry >= E_OWN_TEXT && entry < E_OWN_TEXT + LINES) slot = LINES + entry - E_OWN_TEXT;
    else return 0;
    const uint8_t* text = s_text + TEXT_SLOT * slot;
    if (!text[0]) return 0;                     /* not in the pack: Phantasma's */
    cpu->gpr[4] = 2048u;                        /* the size of the disc entry the panel expects */
    func_override_guest_call(cpu, G_MENU_ALLOC, G_PANEL_TEXT_RA);
    const uint32_t buf = cpu->gpr[2];
    if (!guest_ptr(buf)) return 1;
    copy_in(buf, text, TEXT_SLOT);
    return 1;                                   /* v0 = the buffer */
}

/* The menu's picture loader: (archive, entry). Ours: the picture goes straight through the routine that runs
 * when a read arrives (into video memory, then the buffer is freed). */
static int panel_picture(struct CPUState* cpu)
{
    if ((cpu->gpr[4] & 0xFFFFu) != ARC_MENU_TIM || !panel_on()) return 0;
    const uint32_t entry = cpu->gpr[5] & 0xFFFFu;
    const uint8_t* tim;
    uint32_t bytes;
    if (entry >= E_EMBLEM && entry < E_EMBLEM + LINES && s_emblems) {
        tim = s_emblems + EMBLEM_BYTES * (entry - E_EMBLEM); bytes = EMBLEM_BYTES;
    } else if (entry >= E_PORTRAIT && entry < E_PORTRAIT + LINES && s_portraits) {
        tim = s_portraits + PORTRAIT_BYTES * (entry - E_PORTRAIT); bytes = PORTRAIT_BYTES;
    } else return 0;
    if (tim[0] != 0x10) return 0;               /* not in the pack: Phantasma's */
    cpu->gpr[4] = bytes;
    func_override_guest_call(cpu, G_MENU_ALLOC, G_TIM_QUEUE_RA);
    const uint32_t buf = cpu->gpr[2];
    if (!guest_ptr(buf)) return 1;
    copy_in(buf, tim, bytes);
    cpu->gpr[4] = buf;
    func_override_guest_call(cpu, G_TIM_ARRIVED, G_TIM_QUEUE_RA);
    cpu->gpr[2] = 0;
    return 1;
}

static int payout(struct CPUState* cpu)
{
    (void)cpu;
    if (!active() || s_mode != LADDER_MOA) return 0;
    const uint32_t n = psx_mod_read_byte(OPPONENT);
    if (n >= OPPONENTS || s_prize_part[n] < 0) return 0;
    const uint32_t at = OWNED + (uint32_t)s_prize_part[n];
    const uint32_t have = psx_mod_read_byte(at);
    if (have < 126) psx_mod_write_byte(at, (uint8_t)(have + 1));
    fprintf(stderr, "[acg moa arena] prize part for opponent %u: owned index %d\n", n, s_prize_part[n]);
    return 0;                                   /* the game pays the money as usual */
}

static int ai_setup(struct CPUState* cpu)
{
    (void)cpu;
    if (!s_fight_moa || !active()) return 0;
    const uint32_t n = psx_mod_read_byte(AI_PICK);
    if (n >= OPPONENTS) return 0;
    copy_in(AI_TABLE + 60u * n, s_ai + 60u * n, 60u);
    fprintf(stderr, "[acg moa arena] fight: MoA Raven %u with its own AI record\n", n);
    return 0;                                   /* the engine reads the record as usual */
}

PSX_MOD_CONSTRUCTOR(acg_moa_arena_register)
{
    /* First two instructions of each routine, checked before every call. */
    static const uint32_t g_opener[2] = { 0x27BDFFC0u, 0x00002021u };
    static const uint32_t g_builder[2] = { 0x27BDFFE0u, 0xAFB10014u };
    static const uint32_t g_payout[2] = { 0x27BDFFD0u, 0xAFB10024u };
    static const uint32_t g_input[2] = { 0x27BDFFC0u, 0xAFB30034u };
    static const uint32_t g_exit[2] = { 0x27BDFFE8u, 0xAFB00010u };
    static const uint32_t g_launch[2] = { 0x27BDFFE0u, 0xAFB20018u };
    static const uint32_t g_tex[2] = { 0x27BDFFE0u, 0x30A500FFu };
    static const uint32_t g_ai[2] = { 0x27BDFFC0u, 0x3C048004u };
    static const uint32_t g_ptext[2] = { 0x27BDFFD8u, 0x3085FFFFu };
    static const uint32_t g_ptim[2] = { 0x27BDFFD8u, 0x3084FFFFu };
    static const struct { const char* id; uint32_t at; FuncOverrideFn fn; const uint32_t* g; int32_t credit; } hooks[] = {
        { "acg:moa-arena:opener", G_OPENER, opener, g_opener, 0 },
        { "acg:moa-arena:builder", G_BUILDER, builder, g_builder, FO_CREDIT_SELF },
        { "acg:moa-arena:payout", G_PAYOUT, payout, g_payout, 0 },
        { "acg:moa-arena:input", G_LIST_INPUT, list_input, g_input, 0 },
        { "acg:moa-arena:exit", G_EXIT, exit_screen, g_exit, 0 },
        { "acg:moa-arena:launch", G_LAUNCH, launch, g_launch, 0 },
        { "acg:moa-arena:textures", G_TEXTURES, textures, g_tex, 0 },
        { "acg:moa-arena:ai", G_AI_SETUP, ai_setup, g_ai, 0 },
        { "acg:moa-arena:panel-text", G_PANEL_TEXT, panel_text, g_ptext, 0 },
        { "acg:moa-arena:panel-picture", G_TIM_QUEUE, panel_picture, g_ptim, 0 },
    };
    for (size_t i = 0; i < sizeof hooks / sizeof hooks[0]; i++)
        if (func_override_add_guarded(hooks[i].id, hooks[i].at, hooks[i].fn, hooks[i].g, 2, hooks[i].credit) != FO_OK)
            fprintf(stderr, "[acg moa arena] could not register %s\n", hooks[i].id);
}
