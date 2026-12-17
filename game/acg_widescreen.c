/* Widescreen (16:9) for ACG1PLUS.
 *
 * The framework draws widescreen "native-wide": the 3D world really is drawn
 * wider (more of the stage at the sides), it is not a stretched 4:3 picture.
 * On the PlayStation build the framework leaves widescreen to each game's
 * mods, so the choice is made here, in a plugin the mod package
 * mods/preloaded/packages/acg1plus.display/ switches on.
 *
 * The plugin does nothing unless the player asked for a wider picture: the
 * launcher's SETTINGS > DISPLAY > ASPECT row is saved in settings.toml as
 * [acg1plus] aspect_ratio, and the launcher hands it to the game in
 * ACG1PLUS_ASPECT ("4:3", "16:10" or "16:9"). Missing, 4:3 or anything else
 * keeps the original 4:3 picture, so the default look is unchanged.
 *
 * What the game itself needs for a wider picture is in game.toml
 * [widescreen] (the fight engines' screen-edge tests, which would otherwise
 * drop scenery and ACs at the old 4:3 edge; docs/widescreen.md). Those are
 * exact no-ops at 4:3.
 *
 * Netplay clears every mod for both players, so versus matches online stay
 * 4:3 for everyone. Menus, the hub and movies keep a 4:3 picture with bars
 * (the framework's own rule for screens with no 3D world). */
#include "mod_plugins.h"   /* PSX_MOD_CONSTRUCTOR, psx_mod_* */

#include "cpu_state.h"     /* CPUState: the hooks below adjust arguments */

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define ACG_WS_PLUGIN_ID "acg1plus.display"

/* Framework patch patches/psxrecomp/0003-native-wide-inset-views.patch: let
 * the VS halves (clip x 2..159 and 160..317) draw into the wide picture. */
void gpu_ws_set_inset_views(int on);

/* "W:H" -> numerator / denominator; 0 when it isn't one we offer. Only the
 * shapes tested in the sandbox are accepted (docs/widescreen.md). */
static int parse_aspect(const char* s, unsigned* num, unsigned* den)
{
    if (!s || !*s) return 0;
    if (!strcmp(s, "16:9"))  { *num = 16; *den = 9;  return 1; }
    if (!strcmp(s, "16:10")) { *num = 16; *den = 10; return 1; }
    return 0;
}

/* 1 once activation chose a wide shape (the hooks change nothing at 4:3). */
static int s_wide = 0;

/* ---- VS views: close the 2-pixel gaps --------------------------------------
 * VS (FDAT 204) and its replay (206) give each half its own drawing area with
 * SetDefDrawEnv(env, x, y, w, h): (2, 5, 158, 230) and (160, 5, 158, 230)
 * (+240 on y for the other buffer; docs/research/mapping/renderer.md "Frame
 * anatomy (VS)"). The four columns they leave out (0-1, 318-319) stay black
 * and, in a wide picture, show as two dark lines where the original 4:3
 * picture used to end. Wide only: the halves become (0, .., 160, ..) and
 * (160, .., 160, ..), so view 1 also moves 2 pixels left. Any other call
 * (menus use 320 x 240) is left alone. */
#define ACG_SETDEFDRAWENV 0x8002CE10u   /* main program; words checked below */

static void on_setdefdrawenv(struct CPUState* cpu, uint32_t address)
{
    (void)address;
    if (!s_wide) return;
    if (psx_mod_read_word(ACG_SETDEFDRAWENV) != 0x27BDFFD8u ||
        psx_mod_read_word(ACG_SETDEFDRAWENV + 4) != 0xAFB20018u) return;
    const int32_t x = (int32_t)cpu->gpr[5], w = (int32_t)cpu->gpr[7];
    const int32_t h = (int32_t)psx_mod_read_word(cpu->gpr[29] + 16u);
    if (w != 158 || h != 230) return;
    if (x == 2)        { cpu->gpr[5] = 0; cpu->gpr[7] = 160; }
    else if (x == 160) { cpu->gpr[7] = 160; }
}

/* ---- full-width bands -------------------------------------------------------
 * Each fight engine draws its sky gradient, some flat bands (horizon / water
 * colour) and full-screen fades as one quad from x = 0 to the view's right
 * edge (158 in a VS half, 320 otherwise), through two routines of its own
 * (one-colour and gradient; same arguments). In a wide picture they
 * would stop at the old 4:3 edges, so the strips at the sides had no sky.
 * Wide only: a band touching an edge is stretched by the side strip's width
 * (the extra part outside the view is cut by the drawing area as before).
 * Addresses per engine (FDAT 202-206 load at 0x800490D0); each routine starts
 * with the same two words, checked before anything changes, because the other
 * engines have other code at these addresses. */
static const uint32_t kBandRoutines[] = {
    /* flat bands (one colour)            gradient bands (sky) */
    0x8005C958u, 0x8005C794u,   /* 202 missions */
    0x8005C448u, 0x8005C284u,   /* 203 */
    0x8005B780u, 0x8005B5BCu,   /* 204 VS */
    0x8005D7FCu, 0x8005D638u,   /* 205 arena */
    0x8005BBE0u, 0x8005BA1Cu,   /* 206 VS replay */
};

static void on_band(struct CPUState* cpu, uint32_t address)
{
    if (!s_wide) return;
    const uint32_t a = address & 0x1FFFFFFFu;
    if (psx_mod_read_word(0x80000000u | a) != 0x27BDFFD0u ||
        psx_mod_read_word((0x80000000u | a) + 4) != 0x00805021u) return;
    const int32_t m = psx_mod_widescreen_x_margin();
    if (m <= 0) return;
    /* a0 = left x, a2 = right x (16-bit in the packet). */
    const int32_t left = (int16_t)cpu->gpr[4], right = (int16_t)cpu->gpr[6];
    if (left <= 0) cpu->gpr[4] = (uint32_t)(left - m);
    if (right == 158 || right == 320) cpu->gpr[6] = (uint32_t)(right + m + 2);   /* +2: VS view 2 now ends at 319 */
}

/* ---- cloud strip ---------------------------------------------------------------
 * The sky's cloud layer is a row of 128-wide texture tiles laid from x = 0
 * rightwards (the first one cut short by the scroll position). It already
 * runs past the right edge (to about x = 320 in a VS half), but nothing is
 * laid left of 0. Wide only: the whole row starts 64 pixels further left, so
 * it covers both side strips (a 16:9 strip is 53 wide); the clouds sit 64
 * pixels left of where 4:3 shows them, which nobody can tell (they scroll).
 * The row has a fixed number of tiles, so starting a full tile (128) earlier
 * would leave the right strip short. Done just after the engine stores its start x
 * of 0 (sh zero, 80(sp)) and before it is used; the next instruction's word
 * (sb s2, 4(s0)) is checked by the framework and the store's word here. */
static const uint32_t kCloudSites[] = {   /* the sb after "sh zero, 80(sp)" */
    0x8005CE84u,   /* 202 */
    0x8005C974u,   /* 203 */
    0x8005BCACu,   /* 204 */
    0x8005DD28u,   /* 205 */
    0x8005C10Cu,   /* 206 */
};
#define ACG_CLOUD_SB  0xA2120004u   /* sb s2, 4(s0) */
#define ACG_CLOUD_SH  0xA7A00050u   /* sh zero, 80(sp) */

static void on_cloud_row(struct CPUState* cpu, uint32_t address)
{
    if (!s_wide || psx_mod_widescreen_x_margin() <= 0) return;
    if (psx_mod_read_word((0x80000000u | (address & 0x1FFFFFFFu)) - 4) != ACG_CLOUD_SH) return;
    psx_mod_write_half(cpu->gpr[29] + 80u, (uint16_t)(int16_t)-64);
}

/* game/acg_draw_distance.c: the DRAW DISTANCE row shares this plugin (the
 * framework allows one activation callback per plugin). */
void acg_draw_distance_activate(void);
void acg_draw_distance_register(const char* plugin_id);

static void acg_display_activate(void)
{
    acg_draw_distance_activate();
    s_wide = 0;
    unsigned num = 4, den = 3;
    const char* want = getenv("ACG1PLUS_ASPECT");
    if (!parse_aspect(want, &num, &den)) {
        if (want && *want && strcmp(want, "4:3") != 0)
            fprintf(stdout, "[acg] ASPECT %s isn't offered; keeping 4:3\n", want);
        return;   /* 4:3: leave the framework's original picture alone */
    }
    if (!psx_mod_set_fixed_display_aspect(num, den)) {   /* 1 = accepted */
        fprintf(stdout, "[acg] the framework refused ASPECT %u:%u; keeping 4:3\n", num, den);
        return;
    }
    /* Polygons that reach past the PlayStation's own screen-position limit
     * at the wide edges are drawn from their real position instead of being
     * folded flat (psxrecomp docs/NATIVE-WIDE-PROJECTION.md). Picture only:
     * the game's own maths are not touched. */
    psx_mod_set_native_wide_projection_correction(1);
    gpu_ws_set_inset_views(1);
    s_wide = 1;
    fprintf(stdout, "[acg] widescreen %u:%u\n", num, den);
    fflush(stdout);
}

PSX_MOD_CONSTRUCTOR(acg_display_register)
{
    psx_mod_register_activation_plugin(ACG_WS_PLUGIN_ID, acg_display_activate);
    /* Listed in game.toml [recompiler] mod_function_entry_funcs. */
    psx_mod_register_function_entry_plugin(ACG_WS_PLUGIN_ID, ACG_SETDEFDRAWENV, on_setdefdrawenv);
    for (unsigned i = 0; i < sizeof kBandRoutines / sizeof kBandRoutines[0]; ++i)
        psx_mod_register_function_entry_plugin(ACG_WS_PLUGIN_ID, kBandRoutines[i], on_band);
    acg_draw_distance_register(ACG_WS_PLUGIN_ID);   /* MODEL DETAIL, FOG DISTANCE */
    /* Listed in game.toml [recompiler] mod_instruction_sites. */
    for (unsigned i = 0; i < sizeof kCloudSites / sizeof kCloudSites[0]; ++i)
        psx_mod_register_instruction_plugin(ACG_WS_PLUGIN_ID, kCloudSites[i], ACG_CLOUD_SB, on_cloud_row);
}
