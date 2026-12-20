/* Co-op missions, prototype (docs/coop.md): a second player AC in Project Phantasma's missions engine.
 *
 * The missions engine (FDAT 202) has room for one player: its code reads player 1's block (0x800424E8) and
 * player 1's AC object (pool slot 0, 0x801E2DE0) from fixed addresses, 1,041 places in 91 routines
 * (docs/research/mapping/coop-one-player.md). Rather than change those places, this file moves the data:
 *
 * - Player 2 is a copy of player 1's AC object in a free pool slot, with its own player block in block 2
 *   (0x80042890, which every engine reserves and the missions engine never uses).
 * - While the game runs its step, player 2 is "parked": its four handlers (move +0x4C, think +0x54, per step
 *   +0x58, hit +0x5C) are zero, so the engine's own loops skip it (each one tests the handler first). It still
 *   stands in the pool, so enemies see it, aim at it and hit it.
 * - Right after the step, player 2 gets a turn of its own: the two AC objects and the two player blocks swap
 *   places (pointers inside them are moved along), player 2's handlers come back, its pad words are filled from
 *   controller 2, and the game's own player code runs once for slot 0, which is now player 2. Then everything
 *   swaps back and player 2 is parked again.
 *
 * Controller 2 comes for free: the step's pad read (0x80077244 -> 0x800175AC) already puts port 1 in the low
 * half and port 2 in the high half of player block +0. With netplay, port 2 is the other player's controller,
 * so both PCs run the same thing from the same two controllers (lockstep).
 *
 * Off unless ACG1PLUS_COOP=1. Project Phantasma USA addresses; every hook checks the code words first.
 * Known gaps of the prototype (docs/coop.md): hits on player 2 use the enemy damage rule, not the player's;
 * player 2's death and the mission's end only follow player 1; player 2 can't pause. */
#include "func_override.h"
#include "mod_plugins.h"
#include "cpu_state.h"
#include "gpu.h"           /* gpu_get_display_info: the rect the guest's own view replaces */
#include "psx_netplay.h"   /* psx_netplay_is_running, psx_netplay_local_slot */

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define B1        0x800424E8u   /* player block 1 */
#define B2        0x80042890u   /* player block 2 */
#define BSZ       0x3A8u
#define POOL      0x801E2DE0u   /* missions object pool, slot 0 = player AC */
#define OSZ       0x170u
#define SLOTS     16
#define STEP_CTR  0x801E64ECu   /* +1 a step (0x80077448) */
#define M_FLAGS   0x80097A24u   /* mission state +0x0C */

#define G_STEP    0x800772C0u   /* one logic step: pads, think, per-object update */
#define G_LOOK    0x800770C0u   /* look up / down from the pad */
#define G_UPDATE  0x800766ECu   /* update one object (a0 obj, a1 slot) */
#define G_CAMERA  0x80080B38u   /* camera for the frame (a0 out), then ... */
#define G_RENDER  0x80060C3Cu   /* ... the scene render with it (a0 camera), main loop 0x8004A950 */

#define H_MOVE 0x4Cu
#define H_THINK 0x54u
#define H_STEP 0x58u
#define H_HIT 0x5Cu

static int s_on = -1;
static int s_slot = -1;           /* player 2's pool slot, -1 = not in this mission */
static uint32_t s_h[4];           /* player 2's handlers while parked */
static uint32_t s_last_ctr;
static int s_spawn_at = 60;       /* steps after the mission starts */
static int s_offset = 600;        /* x offset from player 1 */
static int s_view = 1;            /* whose view this window draws */
static int s_view_swapped;        /* the players are swapped for this frame's camera + render */
static int s_in_view;             /* drawing player 2's view inside the netplay sandbox */

static uint32_t rd32(uint32_t a) { return psx_mod_read_word(a); }
static void wr32(uint32_t a, uint32_t v)
{
    psx_mod_write_byte(a, (uint8_t)v);
    psx_mod_write_byte(a + 1, (uint8_t)(v >> 8));
    psx_mod_write_byte(a + 2, (uint8_t)(v >> 16));
    psx_mod_write_byte(a + 3, (uint8_t)(v >> 24));
}
static uint32_t slot_addr(int n) { return POOL + (uint32_t)n * OSZ; }

/* Pointers into player 1's things <-> the same place in player 2's. */
static uint32_t partner(uint32_t v)
{
    const uint32_t p2 = slot_addr(s_slot);
    if (v >= POOL && v < POOL + OSZ) return v - POOL + p2;
    if (v >= p2 && v < p2 + OSZ) return v - p2 + POOL;
    if (v >= B1 && v < B1 + BSZ) return v + BSZ;
    if (v >= B2 && v < B2 + BSZ) return v - BSZ;
    return v;
}

static void relocate(uint32_t base, uint32_t size)
{
    for (uint32_t o = 0; o + 4 <= size; o += 4) {
        const uint32_t v = rd32(base + o);
        const uint32_t w = partner(v);
        if (w != v) wr32(base + o, w);
    }
}

static void swap_bytes(uint32_t a, uint32_t b, uint32_t size)
{
    for (uint32_t o = 0; o < size; o++) {
        const uint8_t x = psx_mod_read_byte(a + o), y = psx_mod_read_byte(b + o);
        psx_mod_write_byte(a + o, y);
        psx_mod_write_byte(b + o, x);
    }
}

/* Exchange player 1 and player 2 (objects and blocks). Its own inverse. */
static void swap_players(void)
{
    const uint32_t p2 = slot_addr(s_slot);
    swap_bytes(POOL, p2, OSZ);
    swap_bytes(B1, B2, BSZ);
    relocate(POOL, OSZ);
    relocate(p2, OSZ);
    relocate(B1, BSZ);
    relocate(B2, BSZ);
}

static void park(uint32_t obj)
{
    for (int i = 0; i < 4; i++) {
        s_h[i] = rd32(obj + H_MOVE + 4u * (uint32_t)i);
        wr32(obj + H_MOVE + 4u * (uint32_t)i, 0);
    }
}

static void unpark(uint32_t obj)
{
    for (int i = 0; i < 4; i++) wr32(obj + H_MOVE + 4u * (uint32_t)i, s_h[i]);
}

static int find_free_slot(void)
{
    for (int n = SLOTS - 1; n >= 1; n--)
        if (rd32(slot_addr(n)) == 0) return n;
    return -1;
}

static void spawn(void)
{
    const int n = find_free_slot();
    if (n < 0) {
        fprintf(stderr, "[acg coop] no free pool slot for player 2\n");
        return;
    }
    s_slot = n;
    const uint32_t p2 = slot_addr(n);
    for (uint32_t o = 0; o < OSZ; o += 4) wr32(p2 + o, rd32(POOL + o));
    for (uint32_t o = 0; o < BSZ; o += 4) wr32(B2 + o, rd32(B1 + o));
    /* The copies still point at player 1's object and block: move those pointers to player 2's. */
    for (uint32_t o = 0; o < OSZ; o += 4) {
        const uint32_t v = rd32(p2 + o);
        if ((v >= POOL && v < POOL + OSZ) || (v >= B1 && v < B1 + BSZ)) wr32(p2 + o, partner(v));
    }
    for (uint32_t o = 0; o < BSZ; o += 4) {
        const uint32_t v = rd32(B2 + o);
        if ((v >= POOL && v < POOL + OSZ) || (v >= B1 && v < B1 + BSZ)) wr32(B2 + o, partner(v));
    }
    const uint16_t x = psx_mod_read_half(p2 + 8);
    psx_mod_write_half(p2 + 8, (uint16_t)(x + s_offset));
    park(p2);
    fprintf(stderr, "[acg coop] player 2 joined in pool slot %d (0x%08X), block 0x%08X\n", n, p2, B2);
}

/* Player 2's pad words, the way 0x80077244 fills player 1's, from controller 2 (high half of
 * player 1's block +0). Called while the players are swapped: player 1's block is at B2. */
static void fill_pad(void)
{
    const uint32_t pad2 = rd32(B2 + 0) >> 16;
    wr32(B1 + 4, rd32(B1 + 0));
    wr32(B1 + 0, pad2);
    wr32(B1 + 0xC, rd32(B1 + 8));
    if (rd32(M_FLAGS) & 0x400u) wr32(B1 + 8, 0);
    else wr32(B1 + 8, psx_mod_read_half(B1 + 0x278) ? pad2 : 0);
}

static void guest(struct CPUState* cpu, uint32_t fn, uint32_t a0, uint32_t a1)
{
    cpu->gpr[4] = a0;
    cpu->gpr[5] = a1;
    func_override_guest_call(cpu, fn, cpu->gpr[31]);
}

static int step(struct CPUState* cpu)
{
    func_override_call_original(cpu);
    if (s_on <= 0) return 1;

    const uint32_t ctr = rd32(STEP_CTR);
    if (ctr < s_last_ctr) s_slot = -1;   /* a new mission */
    s_last_ctr = ctr;
    if (rd32(POOL) == 0) { s_slot = -1; return 1; }

    if (s_slot < 0) {
        if (ctr == (uint32_t)s_spawn_at) spawn();
        return 1;
    }
    const uint32_t p2 = slot_addr(s_slot);
    if (rd32(p2) == 0) {   /* the game removed it (destroyed as an object) */
        fprintf(stderr, "[acg coop] player 2's object is gone\n");
        s_slot = -1;
        s_last_ctr = 0xFFFFFFFFu;   /* stays out until the next mission */
        return 1;
    }

    uint32_t keep[32];
    memcpy(keep, cpu->gpr, sizeof keep);

    swap_players();
    unpark(POOL);
    fill_pad();
    guest(cpu, G_LOOK, 0, 0);
    const uint32_t think = rd32(POOL + H_THINK);
    if (think) guest(cpu, think, POOL, 0);
    guest(cpu, G_UPDATE, POOL, 0);
    park(POOL);
    swap_players();

    memcpy(cpu->gpr, keep, sizeof keep);
    return 1;
}

/* Player 2's own view: camera and scene render run with the players swapped, so the camera follows
 * player 2 and the HUD shows player 2's AP, weapons and lock box.
 *
 * Over the cable (netplay) both PCs must keep identical memory, so the shared frame always shows
 * player 1. The second PC (session slot 1) draws player 2's view a second time inside the framework's
 * sandbox (psx_mod_render_local_view): the whole machine is put back afterwards, and only that PC's
 * window keeps the picture. Offline, ACG1PLUS_COOP_VIEW=2 swaps for the real frame instead (a test
 * switch: the camera smoothing and HUD timers in the block then belong to player 2). */
static int netplay_guest(void)
{
    return psx_netplay_is_running() && psx_netplay_local_slot() == 1;
}

static int camera(struct CPUState* cpu)
{
    (void)cpu;
    if (s_in_view || netplay_guest() || psx_netplay_is_running()) return 0;
    if (s_on > 0 && s_view == 2 && s_slot >= 0 && !s_view_swapped) {
        swap_players();
        s_view_swapped = 1;
    }
    return 0;   /* the game's camera runs as usual */
}

static int draw_p2_view(struct CPUState* cpu, void* user, uint32_t alpha_q16)
{
    (void)alpha_q16;
    const uint32_t cam = (uint32_t)(uintptr_t)user;
    swap_players();
    cpu->gpr[4] = cam;
    func_override_guest_call(cpu, G_CAMERA, cpu->gpr[31]);
    cpu->gpr[4] = cam;
    func_override_guest_call(cpu, G_RENDER, cpu->gpr[31]);
    return 1;   /* the sandbox puts memory back, swap included */
}

static void guest_view(struct CPUState* cpu)
{
    static int said;
    const uint32_t why = psx_mod_render_local_view_status();
    if (why != PSX_MOD_RENDER_PASS_READY) {
        psx_mod_counter_add("acg.coop.p2_view_unavailable", 1);
        if (!said) { fprintf(stderr, "[acg coop] player 2's own view unavailable here (reason %u)\n", why); said = 1; }
        return;
    }
    GpuDisplayInfo d;
    gpu_get_display_info(&d);
    PSXModRenderPass rect;
    memset(&rect, 0, sizeof rect);
    rect.struct_size = sizeof rect;
    rect.x = (uint16_t)d.display_x;
    rect.y = (uint16_t)d.display_y;
    rect.w = (uint16_t)(d.width ? d.width : 320);
    rect.h = (uint16_t)(d.height ? d.height : 240);
    uint32_t keep[32];
    memcpy(keep, cpu->gpr, sizeof keep);
    s_in_view = 1;
    const int ok = psx_mod_render_local_view(cpu, &rect, draw_p2_view, (void*)(uintptr_t)cpu->gpr[4]);
    s_in_view = 0;
    memcpy(cpu->gpr, keep, sizeof keep);
    psx_mod_counter_add(ok ? "acg.coop.p2_view" : "acg.coop.p2_view_failed", 1);
    if (ok && !said) { fprintf(stderr, "[acg coop] drawing player 2's own view on this PC\n"); said = 1; }
}

static int render(struct CPUState* cpu)
{
    if (s_in_view) return 0;
    if (netplay_guest() && s_on > 0 && s_slot >= 0) guest_view(cpu);
    if (!s_view_swapped) return 0;
    func_override_call_original(cpu);
    swap_players();
    s_view_swapped = 0;
    return 1;
}

PSX_MOD_CONSTRUCTOR(acg_coop_register)
{
    const char* on = getenv("ACG1PLUS_COOP");
    s_on = on && *on == '1';
    const char* at = getenv("ACG1PLUS_COOP_SPAWN");
    if (at && *at) s_spawn_at = atoi(at);
    const char* off = getenv("ACG1PLUS_COOP_OFFSET");
    if (off && *off) s_offset = atoi(off);
    const char* view = getenv("ACG1PLUS_COOP_VIEW");
    if (view && *view == '2') s_view = 2;
    if (!s_on) return;
    static const uint32_t g_camera[2] = { 0x27BDFF70u, 0xAFB50084u };
    static const uint32_t g_render[2] = { 0x27BDFFD0u, 0xAFB00018u };
    if (func_override_add_guarded("acg:coop:camera", G_CAMERA, camera, g_camera, 2, 0) != FO_OK
        || func_override_add_guarded("acg:coop:render", G_RENDER, render, g_render, 2, FO_CREDIT_SELF) != FO_OK)
        fprintf(stderr, "[acg coop] could not register the view hooks\n");
    /* 0x800772C0: addiu sp,-0x20; sw ra,0x18(sp); sw s1,0x14(sp); jal 0x80076F84 */
    static const uint32_t g_step[4] = { 0x27BDFFE0u, 0xAFBF0018u, 0xAFB10014u, 0x0C01DBE1u };
    if (func_override_add_guarded("acg:coop:step", G_STEP, step, g_step, 4, FO_CREDIT_SELF) != FO_OK)
        fprintf(stderr, "[acg coop] could not register the step hook\n");
    else
        fprintf(stderr, "[acg coop] co-op prototype on: player 2 joins %d steps into a mission\n", s_spawn_at);
}
