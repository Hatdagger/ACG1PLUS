# Direct starts from the launcher — Project Phantasma (ladder 0.3)

What the game side has to do so the launcher can start straight into:

| Launcher choice | Lands on |
|---|---|
| START GAME → **NEW GAME** | the game's own name entry (then the hub, as normal) |
| START GAME → **LOAD GAME** (pick a save) | the hub, with that save loaded |
| **VERSUS** | the game's own VS menu (split-screen) |
| START GAME → LAUNCH GAME | the title, logos and intro skipped unless FULL BOOT is on |

- **Status: built and run in the sandbox 2026-12-01 (§9).** Windows, a controller and the real disc still to do.
- **Disc: PP** = Project Phantasma USA, SLUS-00670. Every address is PP. Menu module = FDAT 201 at 0x800490D0
  (file offset = RAM − 0x800490D0); exe file offset = RAM − 0x8000F800.
- **How we know:** static read, 2026-12-01, of FDAT 201 and the exe from the pp-work pack, starting from
  `boot-loads.md` PP-4 … PP-12 (which already maps every road) and the Master of Arena version that worked in
  Armored-Core-Gen-1 0.0.4 (`reference/moa-build/acg_quick_start_moa_us.c`, MoA addresses, idea only).
  New here: the exact task states of the NEW GAME road, the VS row, the hub-picture order problem (§5), the
  PP save check, the hand-over from the launcher. **Nothing here is tested** (status `code` unless marked).

## 1. Plain summary

The menu module has one place every road passes through: **the title open `0x8009E308(skip)`**, called by the
menu start right after power-on. We replace that one call, once per launch:

- **LAUNCH:** call the real title open with skip = 1 (logos and intro movie skipped), or 0 with FULL BOOT.
- **NEW GAME:** do what the title's SCENARIO row does, then what the NEW GAME row does, then let the title's
  own task carry on at the NEW GAME state. The game opens its name entry by itself.
- **LOAD GAME:** do the SCENARIO row, copy the save into memory the way the game's LOAD does, do the card
  screen's finish, then open the hub.
- **VERSUS:** do what the title's VS row does (split-screen branch) and open the VS menu.

Everything after that is the game's own code: the name entry, the hub, the VS menu, Esc, and "back" in the
VS menu (which opens the title, logos skipped).

## 2. Hand-over: launcher → game

launcher2 starts the game as a **separate program** (`play.cpp`, `--no-launcher`), so the old in-process call
`acg_start_set()` (`game/acg_start.h`, written for the old one-program launcher) can't be used as is. Proposed:
environment variables, the way `play.cpp` already passes `PSX_BIOS_HLE_KEEP_INTRO` and `acg_escape.c` reads
`ACG1PLUS_LAUNCHER`:

| Variable | Value |
|---|---|
| `ACG1PLUS_START` | `title` / `new` / `load` / `vs` (missing = boot as normal) |
| `ACG1PLUS_START_FULL_BOOT` | `1` = keep the logos and intro (only with `title`) |
| `ACG1PLUS_START_CARD` | `load` only: full path of the memory card file |
| `ACG1PLUS_START_SAVE` | `load` only: the save's file name on the card (e.g. `BASLUS-00670A`) |

The game reads the card file itself and checks the save (§6) before it changes anything; a bad save → the
normal title. No temp files, nothing written outside the game folder (portable rule).

## 3. The hook: title open `0x8009E308(skip)`

(code) New task in group 0 (`0x8004E3A8(0)`), task +0x70 = 0x8009E308, **+0x74 = state** (0x8009E390 normally;
**0x8009E4DC when skip ≠ 0**), +0x78 = 0x8004EA1C, +0x9F = skip, clears the movie counter 0x800BD39C, returns
the task. Task states are called with a0 = the task. Tasks: 0xD0 bytes each; byte +1 = 1 ends a task.

Callers: the menu start **0x80099380 (skip 1, when 0x8003BCDA) / 0x80099390 (skip 0)**, then
0x8004E240, 0x80050F80, 0x8009944C, 0x800A28F0 (link menu back), 0x800A968C (VS menu back).

- Override with `func_override_add_guarded` (already used by `game/acg_mission_*.c`), first word 0x27BDFFE8.
- Act only when: a start is set and not used yet, **ra is 0x80099388 or 0x80099398** (the menu start, so the
  VS menu's "back" and later returns are left alone), netplay is off, and the guard table (§8) matches.
- After the call returns, the menu start goes on: clears 0x8003BCDA / 0x8003BCD6, then **StoreImage
  (368,225,16,1) → 0x80043B80 and (448,192,16,64) → 0x80043180** (0x800993A0 …). The return value isn't used.

## 4. The roads

### 4a. SCENARIO row (shared by NEW and LOAD) — title state `0x8009E9D0`, row 0xB0
(code, 0x8009EA34 … 0x8009EB2C, in order)
1. menu sound `0x80022F98` (skip it)
2. 0x8003BCF4 = 0xFF; **mode 0x8003BC86 = 0**
3. `0x8005895C` garage = scenario starting AC
4. `0x800AE088` arena reset (rank 50, table, beaten flags)
5. `0x800AA428` settings defaults, `0x800AA4B8` settings apply
6. extras 0x8003BD24 … 0x8003BD2A = 0
7. `0x8004E91C(2)` kill task group 2
8. **PICTURE `0x8004EA2C(4, 0)`, `(4, 1)`, `(4, 4)`** (MENU_TIM 0, 1, 4; synchronous)
9. window `0x80059658(0x5C, 0x60, 0x88, 0x30, 3, 0, 0)` — the NEW/LOAD box. Skip it: the NEW and LOAD rows
   close it again (group 3, `0x80059E94`) and our roads never show the box.
10. title task +0x9E = 0 (row cursor), state = `0x8009ECF8` (NEW / LOAD menu)

### 4b. NEW GAME
The NEW row (`0x8009EF94` … with +0x9E = 1) does: **`0x800730A4`** (queue the AC's part textures), **TIM
queue `0x8004F4D4(4, 7)`** (MENU_TIM 7), kill group 4, close the box (above), **state = `0x8009F158`**.

Then the title task runs by itself:

| State | Does |
|---|---|
| `0x8009F158` | waits until no `0x80059E94` (box closing) task is left; opens two windows (`0x80059658`), sound, **`0x8006844C`** (clears both emblem slots (544,384,32,64) with ClearImage and resets the emblem colours), → `0x8009F344` |
| `0x8009F344` | waits until the windows have opened; **credits 0x8003BCD0 = 100,000**; `0x8005DD30`, `0x8005A79C`, `0x8005E01C`; **name entry `0x80080210(task, callback 0x8009F3C0, 0x50)`**; state = `0x8004EA24` (idle until the callback) |
| `0x8009F3C0` (callback) | window, sound → `0x8009F43C` |
| `0x8009F43C` | waits for the disc queue, ends the `0x8005DD30` task, message `0x8005B100(1, 0x800BD43C, 4, 0, 4)` → `0x8009F4C8` |
| `0x8009F4C8` | waits for a press, kill group 4 → `0x8009F560`: **hub open `0x8004BFA0`**, `0x80085B50`, `0x80093B28`, `0x8008A9B0`, `0x800938E8` |

**Direct NEW, step by step:** in the override, call the real title open with skip = 1 (gets the task, no
movies), do §4a steps 2–8, then 0x800730A4, TIM queue (4, 7), kill group 4, and set **task +0x74 =
0x8009F158**. Return the task. The title picture (MENU_TIM 3, queued only by state 0x8009E4DC) is never
loaded. By the time the hub opens (after the name entry, many frames later) the menu start's StoreImage has
long run, so the hub picture is right without any help (§5).

### 4c. LOAD GAME
The LOAD row sets state `0x8009F220` → card screen `0x800501DC(task, callback 0x8009F274)`; the card state
`0x800531B0` calls **LOAD `0x80066C44(port, file)`** (0x800532B0) and, if it worked, runs the finish inline;
the callback opens the hub (or, when the card screen answers 'N' at task +0x9C, goes to the NEW GAME road).
LOAD itself reads the card through the directory table at 0x801E0548 that the card screen fills, so calling it
directly would mean replaying the card scan too. **Replaying LOAD's copy is simpler and is what worked on MoA.**

**Direct LOAD, step by step** (all addresses in `boot-loads.md` PP-5d / PP-5e):
1. §4a steps 2–8.
2. Copy the save (3,968 bytes read; table in PP-5d): +560 garage → 0x800342B4 … +3795 beaten flags →
   0x80042E60. Re-read for the build (2026-12-01), three rows are longer than PP-5d first said: **names +580 are
   36 bytes** (two of 18), **extras are 7 bytes from +3592 → 0x8003BD24** (not 3 from +3596), **the mail table
   copy is 196 bytes** from +3599. With those the copy has no gaps from +560 to +3847 except +612 … +615.
3. Emblem: through a menu-heap buffer (`0x8004F0C4(0xF80)`; DMA only reaches main RAM), LoadImage
   `0x8002D528` rects 0x800B48A4 (544,384) from +1272 and 0x800B48AC (256,510) from +3320, DrawSync
   `0x8002D27C`, free `0x8004F114`.
4. LOAD's tail: settings apply `0x800AA4B8`, `0x8008A9B0`, `0x80085B50`, `0x80085750`, `0x80093B28`,
   `0x80093830`; **0x8003BCDE = 1**.
5. Card finish, the "opened from the title" branch: owned parts 0x800342F0 → 0x8003BDF8 (256), `0x800829A4`,
   `0x80073F08`, `0x8005C828(1)`, **`0x800730A4`** (queue the AC's textures).
6. **Wait for the disc queue** (`0x8004F860` low 16 bits = 0). The game's own card finish waits the same way:
   a tight loop on that check (0x800533D8 … 0x800533E4), so a loop of calls from the hook is the game's method.
7. Back weapon L or R (garage +6 / +7) ≥ 51 and ≠ 255: MoveImage (384,256,64,64) → (768,448) and
   (320,482,256,1) → rows 493 / 494 (rects 0x800B4080 / 0x800B4088), DrawSync.
8. **Fill the two hub-picture buffers** (§5), then **hub open `0x8004BFA0`**. Return its task.

### 4d. VERSUS → the VS menu
The VS row (`0x8009EB34` …, row 0xC0) has two branches; split-screen is taken when the second pad is in or the
serial status has bit 0x80 (since launcher 0.2.5.2 it always reads 0x85, so split-screen). **Direct VS replays
the split-screen branch:**
1. `0x8006844C` (emblem clear), `0x80058B04` garage = VS default AC
2. extras 0x8003BD24 … 0x8003BD2A = 0; kill group 2
3. PICTURE (4, 0)
4. **mode 0x8003BC86 = 2**, **VS menu open `0x800A42DC()`** (no arguments). Return its task.

The VS menu does the rest itself on a first visit (0x8003BCD9 = 0 at boot): `0x800A45BC` full-screen layer,
**TIM queue MENU_TIM 6**, `0x8005DD30`, `0x8005A79C`, then in state `0x800A460C` the VS defaults (garage, settings,
names, extras, stage 20) and 0x8003BCD9 = 1. The ~20 MoveImage calls in the open only run when coming back from
a VS fight (0x8003BCD9 = 1), so nothing from the title picture is needed. Nothing reads the title task.

### 4e. LAUNCH (logos skipped)
Call the real title open with a0 = 1 (0 with FULL BOOT). Same thing the link engine does through 0x8003BCDA.

## 5. The hub picture: an order problem (why MoA's hub went black)

The hub open `0x8004BFA0` **LoadImages the two buffers at once, inside the open** (0x8004C064 / 0x8004C074,
then DrawSync), not in a later state. The buffers are only filled by the menu start's StoreImage, which runs
**after** the title open returns (§3). So any road that opens the hub from inside the title-open override
(LOAD) shows whatever the buffers held — zeros at power-on = a black hub tile. That matches what the MoA recomp
saw, which it put down to StoreImage reading back black.

Fix for LOAD (either works; do both, disc first):
- **from the disc:** MENU_TIM entry 0 holds `img (448,192,16,64)` and `clut (368,225,16,1)` (checked in the pack:
  entry 0 = clut(0,481) img(368,96,48,96) clut(368,224) img(448,0,64,192) **clut(368,225,16,1) img(448,192,16,64)**
  clut(960,255) img(960,0,64,255)); write them to 0x80043180 (2,048 bytes) and 0x80043B80 (32 bytes).
- **from VRAM:** DrawSync, then StoreImage the two rects (0x800BC350 / 0x800BC358) ourselves before the hub open.
  At that point VRAM holds MENU_TIM 0 just loaded; MENU_TIM 1 and 4 don't touch either rect (checked: 1 uses
  colour rows 224 / 229 / 230 and nothing at x 448; 4 uses (320,240,16,16) and x ≥ 576).

NEW and VS don't need either (NEW opens the hub much later; VS never opens it).

## 6. The save, for the launcher's LOAD GAME list and the game's check

| What | Value | How we know |
|---|---|---|
| File name on the card | `BASLUS-00670` + one letter (menu strings `bu00:BASLUS-00670*`, `bu00:BASLUS-00670`) | code (name); the letter A … O is `guess` from MoA, check against a real PP card |
| Header | "SC", 0x11, 1 (save builder `0x80065ECC`) | code |
| Checksum | u32 at +512 = **plain byte sum** of 3,288 bytes (0xCD8) from +560 (`0x80065E7C`) | code |
| Read size | 3,968 bytes (0xF80) | code |
| For the list | AC name +580 (18), pilot name +598 (18), two bytes a character; credits +576 (u32) | code (36 bytes copied); the 18 / 18 split is from MoA's layout, `guess` until seen on a real save |

The MoA check (the old stand-in `acg_start_none.c`, replaced 2026-12-01: inverted-byte sum at +384 over +432…, version byte at +3672) is **wrong for PP**
and was replaced by `acg_quick_start.c`.

## 7. What was reconsidered (vs the MoA version)
- Hand-over by environment variables instead of an in-process call (launcher2 is a separate program).
- Act only when called from the menu start (ra check), so later title opens are never touched.
- LOAD fills the hub buffers before the hub open (the order problem in §5), instead of re-filling them "just in
  case".
- NEW reuses the real title task and its own states (MoA built a title-like task by hand).
- VS is new: MoA never had a "VS menu" direct start (its netplay one skipped the menu and got stuck).
- The game reads the card file itself; the launcher passes only path + file name.

## 8. Guard words (first code word of every routine used)
All must match before anything is changed; one mismatch → the normal title and a counter in the log. Many start
with the same `addiu sp` word, so also check one more word for those that do (cheap: read 2 words).

| Address | First word | What |
|---|---|---|
| `0x8004BFA0` | 0x27BDFFB8 | hub open |
| `0x8004E91C` | 0x2484FFFE | kill task group |
| `0x8004EA2C` | 0x27BDFFE8 | PICTURE |
| `0x8004F0C4` | 0x27BDFFE0 | heap alloc |
| `0x8004F114` | 0x27BDFFE8 | heap free |
| `0x8004F4D4` | 0x27BDFFD8 | TIM queue |
| `0x8004F860` | 0x27BDFFE8 | disc queue busy |
| `0x8005895C` | 0x00002821 | garage = scenario AC |
| `0x80058B04` | 0x00002821 | garage = VS default AC |
| `0x8005C828` | 0x27BDFFE0 | empty-slot stand-ins |
| `0x80065E7C` | 0x00002821 | save checksum |
| `0x8006844C` | 0x27BDFFE8 | emblem clear |
| `0x800730A4` | 0x27BDFFE0 | queue AC part textures |
| `0x80073F08` | 0x27BDFFE0 | fill empty slots |
| `0x80080210` | 0x27BDFFD0 | name entry |
| `0x800829A4` | 0x27BDFFC8 | owned-part bitmasks |
| `0x80085750` | 0x3C028018 | mission progress copy-back |
| `0x80085B50` | 0x24080040 | after LOAD |
| `0x8008A9B0` | 0x3C028019 | after LOAD |
| `0x80093830` | 0x3C028019 | mail table in |
| `0x80093B28` | 0x27BDFFE8 | after LOAD |
| `0x8009E308` | 0x27BDFFE8 | title open |
| `0x8009F158` | 0x27BDFFD0 | NEW state: windows |
| `0x800A42DC` | 0x27BDFFC0 | VS menu open |
| `0x800AA428` | 0x3C028004 | settings defaults |
| `0x800AA4B8` | 0x27BDFFE0 | settings apply |
| `0x800AE088` | 0x00002821 | arena reset |
| `0x8002D27C` (exe) | 0x3C028004 | DrawSync |
| `0x8002D528` (exe) | 0x27BDFFE0 | LoadImage |
| `0x8002D588` (exe) | 0x27BDFFE0 | StoreImage |
| `0x8002D5E8` (exe) | 0x27BDFFE0 | MoveImage |

## 9. Built and run (2026-12-01)

Built as `game/acg_quick_start.c` + launcher 0.2.5.3 (`launcher2/src/saves.cpp`, START GAME / VERSUS pages).
Run in the sandbox: Linux build from the test disc image (packs; no movies or fight music), headless, driven
through the debug server with screenshots.

| Road | Seen |
|---|---|
| NEW | name entry on screen (same picture as the game's own road from the title), then the hub with its tile; all six hub entries; SYSTEM → SAVE DATA wrote a save |
| LOAD | that save (credits changed to 123,456, AC name TEST) → hub, tile not black, credits 123,456 in RAM, GARAGE shows the AC with its textures, ASSEMBLY opens |
| VS | VS menu with the stage preview; mode byte 2, 0x8003BCD9 = 1; VS START → the fight runs for both players |
| LAUNCH | title picture without logos |
| bad save name | the normal title |
| launcher → game | LOAD GAME list shows the save (name, credits, file); choosing it starts the game and the game logs `load_hub` |

Confirmed on the way: the save's file name is **`BASLUS-00670A`** (first save; letter as on MoA), the checksum
rule, names 18 + 18 bytes. The disc-queue wait finishes inside the hook.

## 10. Still to check on a real PC
1. FULL BOOT on: logos and intro movie play (the test disc has no movies). FULL BOOT off: none.
2. LOAD with a real, played save: paint, emblem, owned parts, arena rank, mail; back weapons with ids ≥ 51;
   then a mission and an arena fight from that start.
3. VS: "back" from the VS menu → the title (no logos); two controllers.
4. NEW: play on from the name entry (first mail, first mission).
5. Esc → launcher from each road. A folder path with non-English letters (Windows) for LOAD.
6. Sorties for the LOAD GAME list (the game's own list shows them; where the save keeps the count isn't mapped).
