/* Draw distance (the launcher's SETTINGS > DISPLAY > DRAW DISTANCE) for ACG1PLUS.
 *
 * The fight engines (FDAT 202-206) leave out scenery by distance, so far parts
 * of a stage pop in as you get close:
 *   - stage areas: an area whose flag word +0x30 has bit 12 set is drawn only
 *     while the eye is closer than its own limit (+0x34 & 0xFFF, squared);
 *   - stage objects in versus (204): drawn only within 4,000;
 *   - stage objects in missions (202): when the current area has flag bit 14,
 *     only within that area's own limit ((+0x34 & 0xFFF) << 4).
 * FAR switches those three off (game.toml [mod_immediate] group 1: the flag
 * tests read as "off" and versus objects get 32,767). The screen-edge tests
 * stay as they are: what is off screen is never drawn anyway, and dropping
 * those tests would only fill the drawing memory with nothing.
 *
 * Safety. The PlayStation builds every frame's drawing commands in a fixed
 * buffer (112 KB, 132 KB in versus), and the stage draw doesn't check for room
 * (ACs and objects do, and skip themselves when it is full). Drawing more
 * areas than the designers planned could overrun it and break the picture or
 * crash. So every area the original game would have left out goes through
 * on_area below first: it is drawn only while the frame has used less than
 * the buffer minus a reserve kept for everything the original draws after it
 * (the rest of the stage, ACs, shots, HUD). Areas the original draws are never
 * touched. The ordering table (where each polygon is sorted by depth) needs
 * nothing: far polygons already land inside it (docs/draw-distance.md).
 *
 * ORIGINAL (the default) selects nothing and registers nothing: the game runs
 * its own code. Netplay clears every mod, so online versus stays original. */
#include "mod_plugins.h"   /* psx_mod_* */

#include "cpu_state.h"     /* CPUState: the area routine's arguments */

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define ACG_DD_GROUP 1u           /* game.toml [mod_immediate] group */

/* Per engine. All load at 0x800490D0; which one is loaded is told by its
 * second word (as game.toml [widescreen] gameplay_state_values). */
struct Engine {
    uint32_t id_word;      /* word at 0x800490D4 */
    uint32_t one_area;     /* "draw one stage area" routine */
    uint32_t base;         /* the engine's render block */
    uint32_t prim_rec;     /* offset of the pointer to this frame's buffer record:
                              +0 start, +4 end, +8 next free (read in a run, 2026-12-17) */
};

static const struct Engine kEngines[] = {
    { 0x8004A68Cu, 0x8005ABACu, 0x801A15B8u, 0x10Cu },   /* 202 missions */
    { 0x8004A2B8u, 0x8005A86Cu, 0x8018AB78u, 0x10Cu },   /* 203 */
    { 0x8004A228u, 0x80059BCCu, 0x80199C90u, 0x284u },   /* 204 versus (two views) */
    { 0x8004A654u, 0x8005BC20u, 0x80193A70u, 0x10Cu },   /* 205 arena */
    { 0x8004A280u, 0x8005A004u, 0x80189EF0u, 0x10Cu },   /* 206 versus replay */
};
#define ACG_DD_ENGINES (sizeof kEngines / sizeof kEngines[0])

/* Bytes kept free for what the original game draws after an extra area (the
 * buffer is 132 KB in versus, 112 KB elsewhere). Measured peaks are in
 * docs/draw-distance.md. */
#define ACG_DD_RESERVE 0x8000u

static int s_far = 0;
static uint32_t s_reserve = ACG_DD_RESERVE;

/* What the guard did this session (printed at a stage change, for testing). */
static uint32_t s_extra_drawn = 0, s_extra_skipped = 0, s_peak_used = 0;

static const struct Engine* loaded_engine(uint32_t address)
{
    const uint32_t id = psx_mod_read_word(0x800490D4u);
    const uint32_t a = 0x80000000u | (address & 0x1FFFFFFFu);
    for (unsigned i = 0; i < ACG_DD_ENGINES; ++i)
        if (kEngines[i].id_word == id && kEngines[i].one_area == a) return &kEngines[i];
    return NULL;
}

/* Would the original game have drawn this area? Its own test, copied from the
 * stage routine (e.g. 204 0x8005A1F4-0x8005A27C): eye minus the area's centre,
 * each halved and squared, summed, >> 18, below the area's limit. */
static int original_draws(uint32_t area, uint32_t eye)
{
    const uint32_t flags = psx_mod_read_word(area + 0x30u);
    if (!((flags >> 12) & 1u)) return 1;
    int32_t d[3];
    for (int i = 0; i < 3; ++i) {
        const int32_t e = (int16_t)psx_mod_read_half(eye + 2u * (uint32_t)i);
        const int32_t c = (int16_t)psx_mod_read_half(area + 0x10u + 2u * (uint32_t)i);
        d[i] = (e - c) >> 1;
    }
    uint32_t sum = 0;
    for (int i = 0; i < 3; ++i) sum += (uint32_t)(d[i] * d[i]);
    const int32_t dist = (int32_t)sum >> 18;
    const int32_t limit = (int32_t)(psx_mod_read_word(area + 0x34u) & 0xFFFu);
    return dist < limit;
}

/* Entry of the "draw one area" routine: a0 = area record, 16(sp) = pointer to
 * the eye's x / y / z (halfwords). Returns 1 (the area is not drawn, as in the
 * original game) only for an extra area when the frame's buffer is too full;
 * 0 runs the game's own routine. */
static int on_area(struct CPUState* cpu, uint32_t address)
{
    if (!s_far) return 0;
    const struct Engine* e = loaded_engine(address);
    if (!e) return 0;
    if (psx_mod_read_word(e->one_area) != 0x27BDFFA8u ||
        psx_mod_read_word(e->one_area + 4u) != 0xAFB10034u) return 0;

    const uint32_t area = cpu->gpr[4];
    const uint32_t eye = psx_mod_read_word(cpu->gpr[29] + 16u);
    if ((area & 0xFF000000u) != 0x80000000u || (eye & 0xFF000000u) != 0x80000000u) return 0;

    /* How full is this frame's buffer? Unknown (a record that doesn't look
     * like one) counts as full: an extra area is then never drawn. */
    uint32_t size = 0, used = 0;
    int known = 0;
    const uint32_t rec = psx_mod_read_word(e->base + e->prim_rec);
    if ((rec & 0xFF000000u) == 0x80000000u) {
        const uint32_t start = psx_mod_read_word(rec), end = psx_mod_read_word(rec + 4u);
        const uint32_t next = psx_mod_read_word(rec + 8u);
        if (end > start && end - start <= 0x40000u && next >= start && next <= end) {
            size = end - start;
            used = next - start;
            known = 1;
            if (used > s_peak_used) s_peak_used = used;
        }
    }
    if (original_draws(area, eye)) return 0;

    if (!known || used + s_reserve > size) {
        if (!s_extra_skipped++)
            fprintf(stdout, "[acg] draw distance: buffer %u of %u bytes used, extra areas held back\n", used, size);
        cpu->gpr[2] = 0;
        return 1;   /* nothing drawn: the area stays out, as in the original */
    }
    if (!s_extra_drawn++) fprintf(stdout, "[acg] draw distance: drawing areas the original leaves out\n");
    return 0;
}

static int parse_far(const char* s)
{
    return s && !strcmp(s, "far");
}

/* Called from the display plugin's activation (game/acg_widescreen.c): the
 * framework allows one activation callback per plugin. */
void acg_draw_distance_activate(void)
{
    if (s_far)
        fprintf(stdout, "[acg] draw distance: %u extra areas drawn, %u held back, peak %u bytes\n",
                s_extra_drawn, s_extra_skipped, s_peak_used);
    s_far = 0;
    s_extra_drawn = s_extra_skipped = s_peak_used = 0;
    const char* want = getenv("ACG1PLUS_DRAW_DISTANCE");
    if (!parse_far(want)) {
        if (want && *want && strcmp(want, "original") != 0)
            fprintf(stdout, "[acg] DRAW DISTANCE %s isn't offered; keeping the original\n", want);
        return;
    }
    if (!psx_mod_set_immediate_selector(ACG_DD_GROUP, 1)) {
        fprintf(stdout, "[acg] the framework refused DRAW DISTANCE FAR (online?); keeping the original\n");
        return;
    }
    for (unsigned i = 0; i < ACG_DD_ENGINES; ++i)
        psx_mod_set_function_replacement(kEngines[i].one_area, on_area);
    /* Testing only: a larger reserve makes the guard act on a small stage
     * (docs/draw-distance.md "Testing"). Never below the built-in one. */
    s_reserve = ACG_DD_RESERVE;
    const char* r = getenv("ACG1PLUS_DRAW_DISTANCE_RESERVE");
    if (r && *r) {
        const unsigned long v = strtoul(r, NULL, 0);
        if (v > ACG_DD_RESERVE && v <= 0x40000ul) s_reserve = (uint32_t)v;
    }
    s_far = 1;
    fprintf(stdout, "[acg] draw distance far\n");
    fflush(stdout);
}
