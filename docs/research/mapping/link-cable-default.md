# Link cable "always attached": VS shows VERSUS (LINK) (2026-11-30)

**Found by the owner on the first real Windows run** (launcher 0.2.5.1, stock Project Phantasma build, keyboard):
the title / main menu offers **VERSUS (LINK)** instead of plain split-screen VS, so VS can't be tested. The game
believes a link cable is plugged in. The owner adds: this is common on emulators and FPGA cores, because the
emulated serial port often looks "connected" by default.

Status: **cause is a hypothesis (static + old notes), nothing tested on PP.** No game code in this note.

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
patch in `patches/psxrecomp/` (like `PSX_MEDIA_CACHE_DIR`). Which exact value makes the menu pick plain VS is
**not known**: the old value isn't in the repo. Candidates to try in the live test: transmit-ready bits only
(0x05), and 0x05 plus the 0x80 "other side" line. Pick the one that gives plain VS while the link engine's own
netplay answers (`netplay-notes.md`) still work.

## Reminder for Link Versus (0.5) and netplay (0.6)
Both ride on this same port. A fix that makes the port "idle" must not break the link engine's role negotiation
(`mapping-round3` topic 1: the side that hears nothing first becomes master, waits give up after 30 s / 5 s).
Test the plain VS menu and a Link Versus start together once 0.5 exists.

## Open
- PP's title VS decision (which routine, which status bits and pad bits it reads): find the twin of MoA `0x800AB500`.
- The exact status value the old build used.
- Whether PP shows the same menu text ("VERSUS (LINK)") from this same check.
