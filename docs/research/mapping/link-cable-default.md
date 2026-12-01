# Link cable "always attached": VS shows VERSUS (LINK) (2026-11-30)

**Found by the owner on the first real Windows run** (launcher 0.2.5.1, stock Project Phantasma build, keyboard):
the title / main menu offers **VERSUS (LINK)** instead of plain split-screen VS, so VS can't be tested. The game
believes a link cable is plugged in. The owner adds: this is common on emulators and FPGA cores, because the
emulated serial port often looks "connected" by default.

Status: **cause confirmed from PP code (static); fix in launcher 0.2.5.2 (PR #51); **live test passed** (owner, Windows, launcher 0.2.5.2, 2026-11-30: VS opens split-screen).** No game code in this note.

## PP decision (read 2026-11-30)
Title VS entry, menu module FDAT 201 `0x8009E9D0` (twin of MoA `0x800AB500`): calls `0x800305F8(0,0,0)`, which reads
the halfword at base+4, base = `[0x8003BB44]` = `0x1F801050`, i.e. **serial status 0x1F801054**. Flag =
`status & 0x80` (DSR), forced to 1 if bit 1 of `[0x8019CEA8]` (second controller usable) is set. Flag set:
split-screen VS (mode 2 written to `0x8003BC86`). Flag clear: link-cable menu. The framework returned 0, hence
VERSUS (LINK).

## What we know
- The game reads the serial port to decide. `0x800305F8(mode, sub, value)` on PP (MoA `0x8002F7CC`) is the library's
  serial-port control; **status bit 0x80 is the "other side present" line** (`boot-loads.md`, PP serial-port note).
- On Master of Arena, the title's VS entry (`0x800AB500`, MoA-US; `mode-launch.md` §5) goes to split-screen VS
  (mode 2) if a second controller is usable or that status bit is set, and **otherwise to the link-cable menu
  (mode 1)**. So with nothing "answering" on the serial port, the game offers LINK. PP's own copy of this
  decision is **not mapped yet** (open).
- The old AC1Recomp build solved it with a build setting: `netplay-notes.md` says a fixed "idle" status for the
  unemulated serial port, `PSX_SIO1_IDLE_STAT`, "is also what makes the title menu offer VS Mode instead of
  VS Mode (Link)".
- **ACG1PLUS does not set it.** `PSX_SIO1_IDLE_STAT` appears nowhere in this repo's build files, and the pinned
  framework (`psxrecomp` 44a401b7) has no such option: its serial port 1 (`runtime/src/sio.c`) keeps only MODE,
  CTRL and BAUD latches and **returns 0 for the status register** (0x1F801054). The old fork must have carried
  its own patch for this (not kept in `reference/ac1recomp/`).

## Likely fix (owner reviews before anything is built)
Make the serial port's status register read as a fixed "idle, ready" value, the way the old build did, as a small
patch in `patches/psxrecomp/` (like `PSX_MEDIA_CACHE_DIR`). Done in `patches/psxrecomp/0002-sio1-idle-status.patch`: status reads **0x85** (TX ready, TX empty, DSR). Bit 0x80 is
what the menu needs; 0x05 alone would still give LINK. `PSX_SIO1_IDLE_STAT` overrides it for experiments.

## Reminder for Link Versus (0.5) and netplay (0.6)
Both ride on this same port. A fix that makes the port "idle" must not break the link engine's role negotiation
(`mapping-round3` topic 1: the side that hears nothing first becomes master, waits give up after 30 s / 5 s).
Test the plain VS menu and a Link Versus start together once 0.5 exists.

## Open
- Whether PP shows the same menu text ("VERSUS (LINK)") from this same check.

## How each versus mode gets started (for the launcher's VERSUS menu)
| Mode | Engine | How we start it |
|---|---|---|
| Split-screen VS, one screen (stock) | FDAT 204 VS, mode 2 | Title VS with status bit 0x80 set (the 0.2.5.2 fix) |
| Local Link Versus, two windows (0.5) | FDAT 203 link, mode 1 | Direct start into the link engine on both sessions, roles set opposite (round 3 topic 1); not through the title check |
| LAN / online versus (0.6) | FDAT 203 link, mode 1 | Same link engine with the serial traffic carried over the network (old build: `netplay-notes.md`) |
| **Idea, not planned yet:** widescreen single-screen VS | FDAT 204 VS | Owner 2026-11-30: on a 16:9 monitor, give each player a larger view with a centre split (side by side) instead of the stock top/bottom split. Look into it when VS work comes up; needs the VS viewport / camera setup mapped |

So the 0x85 status only decides what the title menu offers. Link and network modes will be started directly by the
launcher, so the fix doesn't stand in their way.
