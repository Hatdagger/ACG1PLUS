# Co-op missions over the link cable (prototype, 2026-12-20)

Two players in one Project Phantasma mission, each on their own game window (or PC), joined by an emulated
cable that carries only the two controllers. Code: `game/acg_coop.c`. Mapping behind it:
`docs/research/mapping/coop-one-player.md`. **Off unless `ACG1PLUS_COOP=1`**; nothing changes for normal play.

## In plain words

- The disc has no co-op: the missions engine has room for one player. So the second AC is made here: a copy of
  player 1's AC in a free object slot, with its own player record.
- The game's code for "the player" only ever looks at player 1's place in memory. So each step, after the game has
  moved player 1 and everything else, the two players **swap places in memory for a moment**, the game's own player
  code runs once more (now moving player 2), and they swap back. Movement, boosting, firing, lock-on, ammo and the
  look up/down all come from the game's own code this way.
- **The cable** is the framework's netplay link in lockstep: each window sends its controller every frame, both
  windows run the same frame with both controllers, so enemies move the same on both without being sent. On one PC
  the two windows talk over the PC's own network address (127.0.0.1), the same as two PCs on a LAN.
- Enemies already go for "the nearest object of another team", so they see player 2. Player 1's HUD marks player 2
  as **FRIENDLY UNIT**.

## Try it

1. Build the game as usual on this branch.
2. Copy `scripts/windows/coop-test.bat` next to `ACG1PLUS.exe` (Steam Deck / Linux: `scripts/linux/coop-test.sh`
   next to `Start ACG1PLUS.sh`) and double-click it.
3. Two windows open, both straight into mission 0 (Eliminate Fugitive). Player 2 appears beside player 1 about three
   seconds after the mission starts. Window "Player 1" is the first controller (and the keyboard), "Player 2" the
   second controller.

Another mission: set `ACG1PLUS_START_MISSION` (engine number, see `docs/mission-select.md`) before starting.

## Tested (headless sandbox, 2026-12-20)

- Offline, one window, controller 2: player 2 joins in slot 15, walks, fires (rifle 200 → 194 in player 2's own
  record), is drawn, and shows as FRIENDLY UNIT on player 1's screen. With `ACG1PLUS_COOP_VIEW=2` the camera and HUD
  follow player 2.
- Two windows linked (netplay over 127.0.0.1): player 2 joins on the same step in the same slot on both; the second
  window's controller moves player 2; both windows read the same positions; no desync reported.

## Not tested / known gaps

- **Player 2's own view over the cable**: the second window draws player 2's view with the framework's own-view
  sandbox. That needs the OpenGL window, which the headless sandbox doesn't have, so it is untested. If it isn't
  available the second window shows player 1's view (the log says "player 2's own view unavailable").
- Whether the second window reads the second controller when it doesn't have focus (`--net-input-player 1`).
- Hits on player 2 use the enemies' damage rule (no ×2 player rule, no stagger). Player 2 can't pause. When player 2
  is destroyed it just disappears; the mission's win, loss and pay follow player 1 only.
- Mission scripts that check "where is the player" (area triggers, reach-the-point) only look at player 1.
- Player 2's AC is a copy of player 1's (same build). Their own AC and save come later.
- Missions with an intro drop: player 2 copies player 1 at step 60, mid-drop, and waits in the air until the
  mission hands over the controls (mission 0: about 10 seconds).

## Test switches

| Variable | What |
|---|---|
| `ACG1PLUS_COOP=1` | on |
| `ACG1PLUS_COOP_SPAWN` | step player 2 joins at (default 60, about 3 seconds) |
| `ACG1PLUS_COOP_OFFSET` | how far to the side player 2 starts (default 600) |
| `ACG1PLUS_COOP_VIEW=2` | offline only: this window shows player 2's view |
