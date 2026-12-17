# Widescreen and internal resolution

## What the player gets

Launcher, **SETTINGS > DISPLAY**:

| Row | Choices | Default | What it does |
|---|---|---|---|
| ASPECT | 4:3 ORIGINAL, 16:10, 16:9 | 4:3 | 16:10 / 16:9 draw more of the stage at the sides in fights and missions (not a stretched picture). Menus, the hub, the garage screens and movies stay 4:3 with bars. Online versus is always 4:3 for both players. |
| INTERNAL RESOLUTION | NATIVE, 720P … 8K, MATCH SCREEN | 1440P (game.toml) | How finely the 3D picture is drawn. NATIVE is the PlayStation's own 240 lines. Already there before widescreen; unchanged. |

At 4:3 nothing new runs: the plugin returns at once and every widened test below is an exact
no-op, so the original picture is unchanged.

## How it fits together

- **Launcher** (`launcher2/src/settings.cpp`, `play.cpp`): the ASPECT row is saved as
  `[acg1plus] aspect_ratio` in `settings.toml` and handed to the game as `ACG1PLUS_ASPECT`.
  It is our own line on purpose: on the PlayStation build the framework ignores
  `[video] aspect_ratio` (widescreen belongs to each game's mods; psxrecomp `docs/WIDESCREEN.md`).
- **Mod package** `mods/preloaded/packages/acg1plus.display/1.0.0`: on for everyone, hidden. It
  only switches the plugin on; the plugin decides from `ACG1PLUS_ASPECT`. Netplay clears every mod,
  which is why online versus stays 4:3.
- **Plugin** `game/acg_widescreen.c`: `psx_mod_set_fixed_display_aspect(16, 9)` (or 16, 10) and the
  framework's native-wide projection correction (polygons past the PlayStation's screen-position
  limit are drawn from their real position instead of folding; picture only).
- **game.toml `[widescreen]`**: `gte_game_mode = true` (a frame that projects 3D is drawn wide;
  pure 2D screens get bars), a **fight-only gate** and `[widescreen.cull]`, the fight engines'
  screen-edge tests.
  - Gate: `gameplay_state_addr = 0x800490D4` is the second word of whichever module is loaded at
    `0x800490D0`. Each fight engine (FDAT 202-206) has its own fixed word there
    (`gameplay_state_values`); the menu module (201) has another. Only while a fight engine is
    loaded is a 3D frame drawn wide. Without it the hub's sliding titles showed up in the side
    strips.
- **Framework patch** `patches/psxrecomp/0003-native-wide-inset-views.patch` (applied to the
  psxrecomp submodule at configure time, like 0001/0002). The framework only widened a picture whose
  drawing area starts at a screen-buffer edge. VS draws its two views at x = 2 and x = 160, so the
  sides stayed empty. The patch lets a game opt in (`gpu_ws_set_inset_views(1)`, the plugin does it)
  to treat such an inset view as part of the buffer it sits in, and clears the side strips when the
  game clears its screen. Off unless a game asks; nothing else changes.

## The screen-edge tests (`[widescreen.cull]`)

The fight engines throw away stage areas, stage-object polygons, ACs and shots that fall outside the
4:3 picture before they reach the graphics chip. In a wider picture those would vanish in the new side
strips, so each test is widened by the strip's width while widescreen is on (framework helpers; 0 at
4:3). Found with `tools/research/scan_screen_edges.py` on FDAT 202-206 (all load at `0x800490D0`);
the VS (204) addresses match the mapping in `docs/research/mapping/renderer.md` "PP 5" exactly.

| Test | Per engine | 202 missions | 203 | 204 VS | 205 arena | 206 VS replay |
|---|---|---|---|---|---|---|
| Stage-object vertices (bgez + slti, 2 each) | `bgez_sites`, `slti_sites` | `0x800587DC`, `0x8005889C` | `0x8005849C`, `0x8005855C` | `0x800577FC`, `0x800578BC` | `0x80059850`, `0x80059910` | `0x80057C34`, `0x80057CF4` |
| Area box corner | `bgez_sites`, `slti_sites` | `0x8005A9BC` | `0x8005A67C` | `0x800599DC` | `0x8005BA30` | `0x80059E14` |
| Object cone (ACs, models, shots) | `slti_lower_sites`, `slti_sites` | `0x8005FFC4` / `D0` | `0x8005F574` / `80` | `0x8005E8AC` / `B8` | `0x80060928` / `34` | `0x8005ED0C` / `18` |
| Stage near-level vertices (4 each) | `bgez_sites`, `slti_sites` | `0x80065D6C`… | `0x80065508`… | `0x80064CEC`… | `0x800668BC`… | `0x80064C90`… |

(bgez address shown; its slti is the next word.) Each address holds the expected instruction word in
exactly one of FDAT 201-206, and the framework only widens a site where the whole word matches, so one
list serves every engine without touching the others.

Left out on purpose:
- 202 has two more `bgez + slti 0x140` pairs at `0x8008AA98` and `0x8008B5F4` whose purpose isn't
  known; they stay 4:3 until someone reads them.
- The eight depth tests that compare against 0x141 / 161 (renderer.md: they split near polygons).
- Full-width boxes: the sky / fade bands are handled by the band hooks below. Any other box drawn
  at the old width would still stop at the old edges; none was seen in testing.

## Hooks in the plugin (only while widescreen is on)

| What | Where | Why |
|---|---|---|
| View setup (`SetDefDrawEnv`, start of function) | `0x8002CE10` (boot executable) | VS views are set up as x = 2 / x = 160, width 158. Left as is, the 2-pixel gaps show as dark lines in the middle of the wide picture. Widened to 0..160 and 160..320. |
| Sky and fade bands (flat + gradient routine per engine) | 202 `0x8005C958`/`0x8005C794`, 203 `0x8005C448`/`0x8005C284`, 204 `0x8005B780`/`0x8005B5BC`, 205 `0x8005D7FC`/`0x8005D638`, 206 `0x8005BBE0`/`0x8005BA1C` | These draw the sky from x = 0 to the old edge (158 or 320). The band's left end is moved out by the strip width and its right end in by the same (+2 so VS has no sliver at the far right). |
| Cloud row start | `0x8005CE84` (202), `0x8005C974` (203), `0x8005BCAC` (204), `0x8005DD28` (205), `0x8005C10C` (206) | The cloud tiles start at x = 0. One instruction per engine: the row now starts 64 px further left so the left strip has clouds too. |

Each hook first checks the instruction words it expects, so on a different module or disc it does
nothing. The band and cloud addresses were found with the debug server's draw trace (`wtrace_range`).

## HUD at the screen edges: not done yet, what is known (2026-12-17)

The framework can move a HUD piece without touching the game: `psx_mod_tag_hud_primitive(packet
address, -1 left / +1 right)` (psxrecomp `mod_plugins.h`) shifts that one drawing packet out by the
side strip's width when the picture is put together. The config switch `[widescreen]
nw_hud_corners` is **not** usable here: without a per-sprite marker it would also shift the 3D
world's polygons that happen to sit in the outer thirds.

So a plugin has to say which packets are HUD. Found by script on FDAT 202-206 (the call just before
each engine's stage routine, in the per-view draw):

| | 202 missions | 203 | 204 VS | 205 arena | 206 VS replay |
|---|---|---|---|---|---|
| Stage routine | `0x8005B0D4` | `0x8005AD94` | `0x8005A0F4` | `0x8005C148` | `0x8005A52C` |
| HUD routine (called right before it) | `0x80051670` `?` (a different shape: may be only part of the HUD) | `0x8005FC48` | `0x8005EF80` | `0x80060FFC` | `0x8005F3E0` |
| Sight / lock box inside it | `?` | `0x80050A48` `?` (called twice) | `0x8004FC6C` | `0x80050B18` `?` | `0x800501E0` `?` |

(`?` on the sight rows: placed by its distance from the neighbouring routines, which matches 204's
layout; not read.) 204 and 205 agree with `renderer.md`.

What stopped it: the HUD routine draws fixed pieces (AP, energy, radar, ammo) and pieces that follow
things in the world (the sight, the lock box, markers put through `RotTrans`) one after the other.
A world-following piece must not be shifted, or the lock box would jump sideways whenever it enters
the outer third of the screen. Each sub-routine has to be looked at in a run (which pieces it draws)
before it is marked "fixed". Plan: hook the entry of each sub-routine in call order; the packets a
fixed one wrote (drawing buffer "next free" at its entry to "next free" at the next entry) are
tagged left or right by where they sit; in versus only the outer side of each view is moved.

## VS split screen

VS draws two 160-wide views side by side. In a wider picture the left view gains a strip on its
left and the right view on its right; the inner edges stay where they were. The HUD (energy, radar,
ammo) keeps its 4:3 position, so it sits inward from the new picture edges.

## Testing in the sandbox

The test build and run in the project memory (`moa-import-acg1plus`), plus `ACG1PLUS_ASPECT=16:9`
in the environment. `present_shot` (debug server) captures the picture as the player sees it; it
needs a window, so run under Xvfb instead of `--headless`.

Checked (2026-12-17): VS at 16:9, 16:10 and 4:3 (4:3 looks the same as before), the first mission
(202) at 16:9, name entry / hub / mission list stay 4:3 with bars at 16:9, launcher builds.
Not checked yet: arena (205), engine 203, VS replay (206). Same kind of addresses as VS, found by
the same scan, but not seen on screen.

Known limits:
- HUD stays at its 4:3 place (centred), not pinned to the new edges.
- Movies and all 2D screens stay 4:3.
