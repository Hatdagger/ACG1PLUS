/* Armored Core 1 story progress in its own save block. What and where: acg_ac1_save.h.
 *
 * How the card part works (Project Phantasma USA, menu module FDAT 201, read 2026-12-17):
 *   - SAVE (0x80065ECC) builds 3,968 bytes (0xF80) in a heap buffer, opens the card file (one 8 KB block) and
 *     writes them with BIOS write(fd, buf, 0xF80) (stub 0x8002BFF0, called at 0x80066A9C). On a good write it
 *     closes the file at 0x80066ADC. Then it reads the file back to compare.
 *   - LOAD (0x80066C44) reads 0xF80 bytes with BIOS read (stub 0x8002BFE0, at 0x80066DB8), closes at 0x80066DE0,
 *     then checks the sum (0x80065E7C: byte sum of 0xCD8 bytes from +0x230 = the word at +0x200).
 *   So both leave the file position at 0xF80 when they close. On entry to those two closes this file does one more
 *   BIOS write / read of 512 bytes there: block +0xF80 .. +0x117F, which the game never uses. The 512 bytes go
 *   through the first 512 bytes of the game's own buffer (the card header and icon, already written / not yet
 *   used), which are put back straight after. The game's own read-back compare and checksum see nothing else.
 *   The BIOS card code is the real (recompiled) BIOS, so this is an ordinary second write on the same file.
 *
 * Block layout (512 bytes, little-endian):
 *   +0x000  "AC1B"
 *   +0x004  u16 version (1)        +0x006  u16 flags (bit 0: started)
 *   +0x008  u32 sum of bytes +0x010 .. +0x1FF
 *   +0x00C  u32 0
 *   +0x010  table (0x78)  +0x088  raven (0x40)  +0x0C8  mail (0xC4)  +0x18C .. +0x1FF  zero (room for later)
 *
 * The mission window: see acg_ac1_save.h. The 8 bytes before the record hold "AC1W" and a copy count, so a window
 * left by an older run or a savestate is recognised only when it is really ours.
 */
#include "acg_ac1_save.h"

#include "cpu_state.h"
#include "func_override.h"
#include "mod_netplay.h"
#include "mod_plugins.h"

#include <stdio.h>
#include <string.h>

#define B_READ          0x8002BFE0u   /* exe: BIOS B(0x34) read(fd, buf, n) */
#define B_WRITE         0x8002BFF0u   /* exe: BIOS B(0x35) write(fd, buf, n) */
#define B_CLOSE         0x8002C000u   /* exe: BIOS B(0x36) close(fd) */

#define SAVE_WRITE_AT   0x80066A9Cu   /* SAVE: jal write; good write -> 0x80066ADC jal close */
#define SAVE_CLOSE_AT   0x80066ADCu
#define RA_SAVE_CLOSE   0x80066AE4u
#define LOAD_READ_AT    0x80066DB8u   /* LOAD: jal read; then 0x80066DE0 jal close */
#define LOAD_CLOSE_AT   0x80066DE0u
#define RA_LOAD_CLOSE   0x80066DE8u

#define GAME_BYTES      0xF80u
#define SUM_FROM        0x230u
#define SUM_BYTES       0xCD8u
#define SUM_AT          0x200u

#define VERSION         1u
#define WINDOW_MAGIC    0x57314341u   /* "AC1W" */

#define JAL(t) (0x0C000000u | (((t) >> 2) & 0x03FFFFFFu))

static AcgAc1Progress s_p;
static int s_started;

static void note(const char* what) { fprintf(stderr, "[acg ac1 save] %s\n", what); }

/* ---- the record ------------------------------------------------------------------------------------------ */

static int window_live(void)
{
    return psx_mod_read_word(ACG_AC1_WINDOW_FROM) == WINDOW_MAGIC;
}

static void window_read(void)
{
    uint8_t r[sizeof s_p.raven];
    for (uint32_t i = 0; i < sizeof r; i++) r[i] = psx_mod_read_byte(ACG_AC1_RAVEN_WINDOW + i);
    if (memcmp(r, s_p.raven, sizeof r) != 0) {
        memcpy(s_p.raven, r, sizeof r);
        s_started = 1;
        note("Raven record changed by the mission");
    }
}

static void window_write(void)
{
    for (uint32_t i = 0; i < sizeof s_p.raven; i++) psx_mod_write_byte(ACG_AC1_RAVEN_WINDOW + i, s_p.raven[i]);
}

AcgAc1Progress* acg_ac1_progress_get(void)
{
    if (window_live()) window_read();
    return &s_p;
}

void acg_ac1_progress_dirty(void)
{
    s_started = 1;
    if (window_live()) window_write();
}

void acg_ac1_progress_reset(void)
{
    memset(&s_p, 0, sizeof s_p);
    s_started = 0;
}

int acg_ac1_progress_started(void) { return s_started; }

/* ---- the card block ---------------------------------------------------------------------------------------- */

static uint32_t get32(const uint8_t* p) { return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24; }
static void put32(uint8_t* p, uint32_t v) { p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8); p[2] = (uint8_t)(v >> 16); p[3] = (uint8_t)(v >> 24); }

static uint32_t block_sum(const uint8_t* b)
{
    uint32_t s = 0;
    for (uint32_t i = 0x10; i < ACG_AC1_BLOCK_BYTES; i++) s += b[i];
    return s;
}

void acg_ac1_block_to_card(uint8_t* b)
{
    memset(b, 0, ACG_AC1_BLOCK_BYTES);
    memcpy(b, "AC1B", 4);
    b[4] = (uint8_t)VERSION;
    b[6] = (uint8_t)(s_started ? 1u : 0u);
    memcpy(b + 0x010, s_p.table, sizeof s_p.table);
    memcpy(b + 0x088, s_p.raven, sizeof s_p.raven);
    memcpy(b + 0x0C8, s_p.mail, sizeof s_p.mail);
    put32(b + 8, block_sum(b));
}

int acg_ac1_block_from_card(const uint8_t* b)
{
    if (!b || memcmp(b, "AC1B", 4) != 0 || (b[4] | b[5] << 8) != VERSION || get32(b + 8) != block_sum(b)
        || get32(b + 12) != 0) {
        acg_ac1_progress_reset();
        return 0;
    }
    memcpy(s_p.table, b + 0x010, sizeof s_p.table);
    memcpy(s_p.raven, b + 0x088, sizeof s_p.raven);
    memcpy(s_p.mail, b + 0x0C8, sizeof s_p.mail);
    s_started = b[6] & 1;
    return 1;
}

/* ---- the mission window ------------------------------------------------------------------------------------ */

void acg_ac1_window_open(void)
{
    psx_mod_write_word(ACG_AC1_WINDOW_FROM, WINDOW_MAGIC);
    psx_mod_write_word(ACG_AC1_WINDOW_FROM + 4u, 0);
    window_write();
}

void acg_ac1_window_sync(int ends)
{
    if (!window_live()) return;
    window_read();
    if (ends) {
        psx_mod_write_word(ACG_AC1_WINDOW_FROM, 0);
        note("mission window closed");
    }
}

/* ---- the card hooks ----------------------------------------------------------------------------------------- */

static int ram_buffer(uint32_t a)
{
    return a >= 0x80010000u && a + GAME_BYTES <= 0x80200000u && (a & 3u) == 0;
}

/* One extra BIOS call (read or write, 512 bytes) at the current file position, through buf's first 512 bytes. */
static uint32_t extra_io(struct CPUState* cpu, uint32_t fn, uint32_t fd, uint32_t buf, uint8_t* io)
{
    uint8_t keep[ACG_AC1_BLOCK_BYTES];
    uint32_t gpr[32];
    memcpy(gpr, cpu->gpr, sizeof gpr);
    for (uint32_t i = 0; i < ACG_AC1_BLOCK_BYTES; i++) keep[i] = psx_mod_read_byte(buf + i);
    if (fn == B_WRITE)
        for (uint32_t i = 0; i < ACG_AC1_BLOCK_BYTES; i++) psx_mod_write_byte(buf + i, io[i]);
    const uint32_t got = psx_mod_call_guest(cpu, fn, gpr[31], fd, buf, ACG_AC1_BLOCK_BYTES, 0);
    if (fn == B_READ)
        for (uint32_t i = 0; i < ACG_AC1_BLOCK_BYTES; i++) io[i] = psx_mod_read_byte(buf + i);
    for (uint32_t i = 0; i < ACG_AC1_BLOCK_BYTES; i++) psx_mod_write_byte(buf + i, keep[i]);
    memcpy(cpu->gpr, gpr, sizeof gpr);   /* close runs with its own arguments */
    return got;
}

static int game_sum_ok(uint32_t buf)
{
    uint32_t s = 0;
    for (uint32_t i = 0; i < SUM_BYTES; i++) s += psx_mod_read_byte(buf + SUM_FROM + i);
    return s == psx_mod_read_word(buf + SUM_AT);
}

static int close_hook(struct CPUState* cpu)
{
    const uint32_t ra = cpu->gpr[31];
    if (ra != RA_SAVE_CLOSE && ra != RA_LOAD_CLOSE) return 0;     /* every other close in the game */
    if (psx_mod_netplay_is_active()) return 0;
    const uint32_t fd = cpu->gpr[4];
    if (ra == RA_SAVE_CLOSE) {
        const uint32_t buf = cpu->gpr[20];                         /* s4: SAVE's buffer */
        if (psx_mod_read_word(SAVE_CLOSE_AT) != JAL(B_CLOSE) || psx_mod_read_word(SAVE_WRITE_AT) != JAL(B_WRITE)
            || !ram_buffer(buf) || psx_mod_read_half(buf) != 0x4353u /* "SC" */)
            return 0;
        uint8_t b[ACG_AC1_BLOCK_BYTES];
        acg_ac1_progress_get();
        acg_ac1_block_to_card(b);
        const uint32_t n = extra_io(cpu, B_WRITE, fd, buf, b);
        fprintf(stderr, "[acg ac1 save] SAVE: AC1 block written (%s, %u bytes)\n",
                s_started ? "started" : "not started", n);
        if (n != ACG_AC1_BLOCK_BYTES) note("SAVE: the AC1 block write came back short");
        return 0;
    }
    /* LOAD: s3 = buffer, s1 = bytes the game's read returned */
    const uint32_t buf = cpu->gpr[19];
    if (psx_mod_read_word(LOAD_CLOSE_AT) != JAL(B_CLOSE) || psx_mod_read_word(LOAD_READ_AT) != JAL(B_READ)
        || !ram_buffer(buf) || cpu->gpr[17] != GAME_BYTES)
        return 0;
    if (!game_sum_ok(buf)) return 0;                               /* LOAD will refuse it: keep what we have */
    uint8_t b[ACG_AC1_BLOCK_BYTES];
    const uint32_t n = extra_io(cpu, B_READ, fd, buf, b);
    const int ok = n == ACG_AC1_BLOCK_BYTES && acg_ac1_block_from_card(b);
    if (n != ACG_AC1_BLOCK_BYTES) acg_ac1_progress_reset();
    fprintf(stderr, "[acg ac1 save] LOAD: %s\n", ok ? (s_started ? "AC1 block read (started)" : "AC1 block read")
                                                    : "no AC1 block in this save (AC1 not started)");
    return 0;
}

PSX_MOD_CONSTRUCTOR(acg_ac1_save_register)
{
    static const uint32_t g_close[3] = { 0x240A00B0u, 0x01400008u, 0x24090036u };   /* li t2, 0xB0; jr t2; li t1, 0x36 */
    /* Declines cost nothing; the extra 512-byte card access is the BIOS's own time, charged as it runs. */
    if (func_override_add_guarded("acg:ac1:save-close", B_CLOSE, close_hook, g_close, 3, 0) != FO_OK)
        note("could not register the card hook");
}
