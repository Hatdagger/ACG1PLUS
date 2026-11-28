# Research recording tools: plan (2026-11-28)

Owner's request: a settings toggle ("Research mode") that turns on tools for recording animation videos
for research. Base: Project Phantasma USA (SLUS-00670). Nothing below is built yet.

## What goes in

| # | Tool | Side | Needs new mapping? |
|---|---|---|---|
| 1 | Button overlay (P1 / P2 pad, lights up while held) | host (framework) | no |
| 2 | Frame counter on screen | host | no |
| 3 | Per-frame log file (CSV: frame, buttons, then game values from #8) | host + game values | partly |
| 4 | Slow motion (100 / 50 / 25 %) plus pause and frame advance | host | no |
| 5 | Input record and replay (same take every time, starts from a savestate) | host | no |
| 6 | HUD toggle (hide the game's sight, gauges, radar; keep our overlay) | game hook | yes: PP HUD draw calls |
| 7 | Camera: locked, orbit around the player's AC, free fly | game hook | yes: PP camera record per engine |
| 8 | Debug readout: animation id + frame, AC state, position, speed, AP, energy | game reads | some: animation player fields |
| 9 | Green screen: stage not drawn, background a flat colour | game hook | yes: PP stage draw call |
| 10 | AC TEST with no enemies (same toggle) | game hook | yes: PP AC TEST enemy spawn |

"Host" means the recomp's own code outside the game (it draws on top of the finished picture and controls
speed and input). It needs no game addresses and does not change the game's timing, so it can be built first.
"Game hook" means we step into the game's own routines, which needs PP addresses first.

## What the framework already has (psxrecomp runtime)
- `host_osd.c`: draws text on top of the picture (status line, two diagnostic rows). Base for #1, #2, #8.
- Savestates and rewind (`psx_rewind.c`, savestate menu). Base for #5 (a replay starts from a savestate).
- Pad input hooks (`pad_external_input.h`, record/replay lock used by selfcheck). Base for #5.
- Frame pacer (`frame_pacing.h`). Slow motion = a longer frame period; frame advance = run one frame, hold.

## Game facts already mapped (PP, from the mapping lanes)
- AC object 368 bytes: position +0x08/+0x0A/+0x0C, facing +0x12, state +0x3C, alive +0x40, AP × 4 +0x160,
  model data +0x68 `?`, animation player +0x6C `?`. VS P1 `0x801D80E0` / P2 `0x801D8250`; arena
  `0x801D1D20` / `0x801D1E90`. AC TEST: not mapped.
- Player blocks P1 `0x800424E8`, P2 `0x80042890` (pad words, 32-bit).
- AC TEST return flag `0x8003BCD7`; the garage test fight is FDAT 5·19 / 5·19+4.
- HUD sight and camera record are known on MoA only (`0x800576E0`, camera record VS `0x801D6EF8`); they have to
  be found on PP through `pp-disc/maps/moa-to-pp-functions.tsv`.

## Update 2026-11-28 (owner): replay viewer instead of in-game camera hooks
Record an A-to-B section in the game: each frame logs buttons plus the AC's position, facing, animation id and
frame, and equipped parts. Our own viewer then redraws that recording with the decoded AC models and animations,
with a free / orbit camera, pause and frame step. It replays the recorded AC state, not the inputs (replaying
inputs would need our own copy of the movement physics).
- Replaces #6 HUD toggle, #7 camera hooks and #9 green screen (the viewer draws no HUD and no stage).
- Background: a colour picker, default **magenta** (the starter AC is green, so green would key it out), plus
  blue, black, white. Also export PNG frames with a **transparent background**, so no keying is needed at all.
- Needs: PP animation player fields (AC +0x6C `?`) mapped and checked; a fresh viewer (the old MoA decoders are
  reference only); a check that PP parts match the decoded models; one recording compared with game footage.
- First version shows the AC only (no stage, shots or effects).

## Order
1. Host tools #1, #2, #4, #5, #3 (buttons only). One toggle in the launcher / pause menu; hotkeys for pause,
   frame advance, speed, record, replay. Can be tested headless in the sandbox.
2. Mapping (small lane): in the AC TEST engine find its AC object, enemy spawn, HUD draw calls, camera
   record, stage draw call, animation player fields. Translate the MoA addresses through the map, check live.
3. Game hooks #10 and #8 (the log gets its game columns), then the replay viewer.

Version ladder: these are developer tools, so they sit beside the ladder (like mapping) and stay off unless the
toggle is on. They need a stock build that runs first (0.0.x).

## Open
- Does PP's AC TEST spawn enemies from the stage file or from code? Decides whether #10 is a data skip or a hook.
- Green screen: the sky may be part of the stage model; may need the clear colour set as well.
