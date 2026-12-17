# AC1 missions on Phantasma: build side

Winning, losing and the mission chain in the hub (AC1's own story rules): `ac1-story.md`.

Armored Core 1 missions running on Phantasma's missions engine. Plan and research: `research/ac1/import-outlook.md`
(§8 the pieces, §9 the owner's decisions). This page is what is built, how to use it, and what is left.

**Status (2026-11-26, evening): the pilot runs in the sandbox.** "Stop Terrorist Threat" (AC1 slot 1) converts,
loads from the pack and plays on Phantasma's missions engine (headless sandbox build, test disc). What that run
did and didn't check: "Sandbox run" below. Still waiting for a real PC: tests 71 and 72 in `research/mapping/ROUND1.md`.

## Sandbox run (2026-11-26)

Built with `scripts/linux/build.sh` in a throwaway copy (test disc from the packs), pack made with
`--test-slot 1`, game started headless with the debug server (`PSX_DEBUG_SERVER=1`), driven by injected pad
input and screenshots: New Game → hub → MISSION → first Phantasma mission, which the test switch turns into AC1
slot 1.

**Fixed:** the hooks never switched on at first. The return address of the pictures load was 4 bytes off
(`0x8004DB68` → `0x8004DB6C`; the jal is at `0x8004DB64`), so the "is the missions engine loaded?" check always
failed and every hook stood aside. Found by reading the engine in RAM; all other hook addresses and code words were
checked the same way and match.

**Checked (seen on screen / in the log):**
- the pack is found (`RecompData/content/ac1/`), the test switch fires, the mission code, map, pictures and common
  file come from the pack, engine number 51 runs;
- the AC1 map is drawn (the tunnel and the hangar with crates), the AC moves and fires;
- AC1 enemies are there: they lock on, shoot and take damage;
- the engine's fixed lines show AC1's text through the message hooks: "COM: SYSTEM ENGAGED" (151 → 101) and
  "Do you want to abort?" (149 → 99);
- aborting goes back to the hub cleanly, and starting the mission again loads it again;
- savestates work during the AC1 mission.

**Not checked (needs a person playing, or a later run):**
- winning: the mission end, results screen and money (blind play didn't get far enough);
- the 98 → 99 chain (only slots 1 and 3 convert, so it can't run yet);
- AC1 voices and music (not built yet; the test disc has no music anyway);
- speed: the sandbox can't fetch the background compiler (tcc), so the AC1 mission code ran in the slow
  interpreter here. On a player's PC the background compiler handles it.

**New open question: the "FRIENDLY UNIT" label.** AC1's MTs in this mission show Phantasma's "FRIENDLY UNIT"
label next to them, although they attack. Either AC1 has friendlies here too (unlikely) or the object type
records mean something different on Phantasma for that label. Added to the test list below; the label's code
isn't mapped yet (test 72).

## AC1's own save block (2026-12-17, decision §9.4)

**What it is:** AC1's story progress is kept apart from Phantasma's. One record in the game program
(`game/acg_ac1_save.h`): AC1's mission table (120 bytes, AC1 layout), AC1's Raven ranking record (64 bytes) and
AC1's mail state (196 bytes). The story rules (chain, wins, chapters) read and write it through
`acg_ac1_progress_get()` / `acg_ac1_progress_dirty()`.

**Where it is saved:** in the same memory card file as the Phantasma save. A save file is one 8 KB card block,
but Phantasma only writes and reads the first 3,968 bytes (read from SAVE `0x80065ECC` / LOAD `0x80066C44`:
BIOS write / read of `0xF80` bytes). The AC1 block is 512 bytes right after that, at block +0xF80: "AC1B", version,
a sum, then the three parts. A hook on the two closes (`0x80066ADC` in SAVE after a good write, `0x80066DE0` in
LOAD) does one more 512-byte BIOS write / read there, through the first 512 bytes of the game's own buffer, which
are put back at once. So the game's own save, read-back check and checksum are unchanged. Old saves have no
block: they load as "AC1 not started". NEW GAME clears it. The launcher's direct LOAD reads it from the card too.

**During an AC1 mission:** AC1 mission code keeps the Raven record at AC1 `0x80049E70`, the place where
Phantasma keeps its **arena** record. The converter now points those 64 bytes at `0x800A51F8` instead (last bytes
of the mission code room; files must end before `0x800A51F0`, all 47 do). The game puts the record there when the
AC1 code loads and reads it back before the next start-up or the menu. **This unblocked slot 49** ("Destruction of
Ravens"): it writes 0 to rival 0 after its two targets go down (then message 92). All 47 AC1 missions convert.

**Checked in the sandbox (headless, test disc):**
- an old save loads ("no AC1 block"), SAVE then writes the block, LOAD reads it back ("started");
- slot 49 loads from the pack, the record sits in its window; a change there (written by hand at the same
  address the mission writes, the two kills weren't played) comes back on abort, is saved and loads again;
  Phantasma's arena record (rank 50, 9,000, 7,500 …) stays as it was;
- after a LOAD with AC1 progress, EXIT GAME → NEW GAME → SAVE writes "not started";
- the launcher's direct LOAD (`ACG1PLUS_START=load`) brings the block into the mission window too;
- the game's own save list, overwrite and read-back check work as before.

**Not checked:** slot 49's own store firing (needs the two kills, a person playing); a real memory card image
from another emulator (the block lives in bytes the game never uses, so it should simply copy with the file);
savestates bring the mission window back but not the program's record (a savestate taken before a change and
loaded after it shows the newer record until the next load).

## In plain words

- A **converter** on the player's PC reads their own AC1 and Phantasma discs and writes a small pack of
  Phantasma-ready AC1 mission files into the game folder. Nothing from the discs goes on GitHub.
- The converter **refuses** to write a mission while anything about it is unsure, and lists why. For the pilot
  that list is empty. For the other 45 missions it isn't yet (see "Left to do").
- **Hooks in the game** load those files when an AC1 mission runs, fix the engine's own few message lines, give
  AC1 missions their own per-mission value, and handle the 48 → 49 chain (AC1 98 → 99) with a small table.
- **Engine numbers:** AC1 slot + 50 (slot 1 = mission 51). Phantasma's own are 0–19, Master of Arena's will be
  20–39.
- Until AC1 has its own mission list, a **test switch** makes every Phantasma mission you pick run an AC1
  mission instead.

## Making the pack (for testing)

On the PC with the game folder, from the source folder:

    python3 -I tools/ac1import/ac1import.py --ac1 "<AC1 .cue>" --pp "<Phantasma .cue>" \
        --out "<game folder>/RecompData/content" --test-slot 1

- `--ac1` / `--pp`: a `.cue`, `.bin` or `.iso` of your disc (or a folder laid out like the disc).
  AC1 must be the USA disc (SCUS-94182) or the 2000 rerelease (SLUS-01323).
- `--test-slot 1` turns the test switch on. Run again with `--test-slot 0` (or delete
  `content/ac1/test-slot.txt`) to turn it off.
- `--check` converts and reports without writing. `--slots 1,3` picks slots (default: the pilot).

The game looks for the pack in `RecompData/content/ac1/` (or `$ACG1PLUS_CONTENT_DIR/ac1/`). Its log lines start
with `[acg missions]`.

Later the launcher's first-run build should run this step itself when it finds an AC1 disc (build chat).

## What's in it

| Piece | Where | What it does |
|---|---|---|
| Converter | `tools/ac1import/ac1import.py` | makes `content/ac1/`: per mission `a2-e<5k>.bin` code, `a2-e<5k+4>.bin` map, `a1-e<k>.bin` pictures; `a2-e200.bin` common file; `values.bin`; `pack.txt` (sizes, sha256) |
| Mission code | `tools/ac1import/mission_code.py` | moves the code to Phantasma's address, points calls and data at Phantasma's engine, self-check |
| Map and common file | `tools/ac1import/mission_data.py` | pads map block 10 to 1,024 records, hidden-part numbers, AC1 messages and AC1 sound ids 56–255 |
| Disc reader | `tools/ac1import/disc.py` | reads `.cue`/`.bin`/`.iso` or a disc folder (ours) |
| File-load hook | `game/acg_mission_files.c` | on Phantasma's loader `0x800171B4`, only for the 4 loads in the missions start-up: RTIM *n*, FDAT 200, 5*n*, 5*n*+4. Keyed by game (Phantasma / MoA / AC1); MoA's numbers still load from the disc until its pack exists |
| Message hook | same file | the engine's own lines 151, 155, 171 (and the question 149) are taken from 50 lower while an AC1 mission runs |
| Per-mission value | same file | `0x8008108C` gets AC1's own value (56, or 24 for AC1 missions 8 and 11) instead of reading past Phantasma's 40-entry table |
| Chain table | `game/acg_mission_chain.c` | 98 → 99 now; MoA's 38 → 39 goes in the same table |
| Test switch | same file | `content/ac1/test-slot.txt` |

## Things the build found (and how the plan changed)

1. **Messages stay at AC1's own numbers, not 50 later.** The outlook (§4) said "AC1 line *n* = PP line *n* + 50,
   no code change". That holds for the engine's own lines only. AC1 mission code, its scripts and its timer
   record ask for lines by AC1's numbers (slot 1 asks for lines 1 and 104), so lines placed 50 later would show
   the wrong text. Instead AC1's lines keep their numbers and the hook moves only the engine's few fixed lines.
2. **The survey missed about 40% of the mission code.** `ac1_mission_refs.py` finds routines through the
   module's table and stack frames only; jump tables (switch statements) and small routines without a frame were
   not followed. Slot 1: 1,152 code words counted, 1,990 real. The converter follows jump tables and walks every
   gap in the code area, and refuses if any gap is left. Its counts replace the outlook's §3 numbers.
3. **One engine routine behaves differently.** AC1 `0x8004EBF8` ("animation at its end?") also answers for
   animations playing backwards; Phantasma's twin `0x8004D1EC` only checks forwards. The converter copies AC1's
   own little routine to the end of the mission file and points the calls there (`HELPERS` table).
4. **Low-confidence pairs checked by eye** for slot 1 (9 of them, listed with a reason in `CHECKED_LOW`). Only
   checked low pairs are accepted.
5. **One address means two things.** AC1 `0x801AC860` is paired with PP `0x801A15B8` in `globals.tsv`, which is
   right for a register base; read with an index it is a bit set at PP `0x801A8000` (`INDEXED` table, new
   ram-map row `mission_id_bits`).
6. **The chain needs no code patch.** Just before the results screen, a won mission listed in the table is shown
   to the game's own 48 → 49 check as 48; at the next start-up the 49 becomes the table's next. Two plain
   function hooks, no instruction hooks (those need a mod package).

## Not done yet

- **AC1 radio voices and music (TALK / BGM).** The game finds these by name once at boot and keeps their disc
  position (table at `0x80033FE0`, 0x24 bytes per file). Until plan A below is built, AC1 missions play
  Phantasma's voices and the Phantasma mission's music.
- The AC1 mission list (source picker, AC1 `MIS.T` 0, briefings), endings and movies (later, decision §9.3).
  AC1 progress has its own save block now (below); the story rules that fill it are the chain/wins work.
- The other missions: see "Plan for the rest" below.
- Pre-compiling: converted mission code isn't in the first-run build's pre-compile list yet, so it runs on the
  framework's slower fallback (build chat, `aot/overlays.json`).
- The pack is checked by size only at start; `pack.txt` carries sha256 for a later check.
- The loading picture: before a missions start the boot program shows RTIM *n* + 40 (*n* = the next mission
  number). Phantasma's RTIM has 63 pictures, so any number above 22 reads past the end: AC1's 51+ and Master of
  Arena's 20–39 (whose 60–62 would show the wrong pictures). The test switch and the chain don't hit this
  (the number changes after the picture), but a real AC1 / MoA mission list will need a small hook there.

## Plan for the rest (2026-11-26, not started; owner decides the order)

### A. AC1 radio voices and music

What the framework allows: a mod package may add sectors to the virtual disc
(`psx_mod_append_disc_extent`), but only from a **verified file**: one whose size and sha256 the package's
manifest names. The AC1 audio files (`TALK*.XA`, `CPU*.XA`, `BGM*.XA`) are form-2 sectors, 2,336 bytes each,
which is exactly what that call takes.

1. **Converter** (mine): copy AC1's audio files from the player's .bin/.cue into one file in the pack,
   `ac1/audio.xa` (2,336 bytes per sector), with a small index (file name, first sector, sector count). An .iso
   has no form-2 sectors, so audio needs a .bin/.cue (the converter says so and carries on without audio).
2. **Package** `mods/preloaded/packages/acg.ac1-audio/` (new, would be mine; the folder is empty and unowned
   today): a manifest naming `audio.xa` as a hidden, verified resource (size + sha256: numbers only, no game
   data; one pair per supported AC1 disc, US and the 2000 rerelease, if their audio differs), and a small plugin
   in `game/` that appends it at start and keeps the new sector numbers.
3. **Swap while an AC1 mission runs** (mine): at the missions start-up, point the TALK / BGM entries of the table
   at `0x80033FE0` to the appended sectors; put Phantasma's back when the engine returns. Off in netplay.
4. **Needs the launcher chat:** packages are normally switched on and prepared by the framework's own launcher;
   we start the game with `--no-launcher` from our launcher. Question for them: how our launcher enables a
   package and points it at the pack (the framework's "automatic preparation", format 9, or a fixed path).
   Until that is settled, steps 1–3 can be built and tested in the sandbox with the package switched on by hand.

Unknowns to check first: which AC1 audio files the missions really open (by name at boot vs per mission), and
whether the voice lines' order inside AC1's TALK files matches what AC1 mission code asks for (it should, since
the code is AC1's own).

### B. The other missions

`--check --slots 1,…,69` (2026-11-26; the 22 empty slots are now skipped instead of stopping the converter):
**47 tried (60, AC Battle, included), 2 convert (1 and 3), 45 don't.** What stops them (sites / missions):

| Blocker | Sites | Missions | Fix |
|---|---|---|---|
| calls to PP `0x80029760` "not a routine start" | 203 | 39 | find the real PP twin of this AC1 library routine (likely a pairing slip; compare the code) |
| AC1 `0x801A5DC0` / `C4` low-confidence global | 156 + 36 | 40 | confirm PP `0x801E64E8` / `EC` by reading the users on both sides (the +0x40728 block suggests it's right) |
| low-confidence call pairs: `0x800889B4`, `0x80075BC0`, `0x800784F8`, `0x80027480`, `0x8004D178`, `0x8008C2FC`, and 8 smaller ones | 94, 71, 68, 29, 14, 12, … | up to 35 | check each pair by eye (`CHECKED_LOW`, as for slot 1) |
| indexed reads through engine tables `0x8008FB58` / `FC48` / `FEE8` | 29 each | 29 | compare record counts per table; allow the index range the missions use |
| indexed reads through `0x80031A94` / `0x80031B34` | 14 each | 14 | same |
| PP `0x8002AFC0`, `0x80029520` "not a routine start" | 27 + 1 | 27 | as the first row |
| 4 more single globals and one "mid inside" address | ≤ 4 | ≤ 4 | by eye |

Order: the first two rows unblock most missions at once; then the call pairs (each one is a small, separate
check); then the table indexes. After each step, run `--check` again and try one newly converted mission in the
sandbox (headless, as above). Missions with the 48 → 49 chain (AC1 48/49) go last, since they need everything.

#### Progress 2026-12-10 (AC1 content thread)

`--check` over slots 0–69: **5 convert (1, 3, 11, 32, 37), 42 don't** (was 2 / 45). What changed:

- **"Not a routine start" rows are gone** (PP `0x80029760`, `0x8002AFC0`, `0x80029520`; 231 sites). They were
  false alarms: these are 16-byte aligned leaf routines, and the words before them are `jr ra`, delay slot, then
  one or two zero words of padding, which the start check did not allow. AC1's twins have the same layout and
  the same bytes. `pp_routine_start` in `mission_code.py` now accepts that padding.
- **Globals `0x801A5DC0` / `C4` confirmed** as PP `0x801E64E8` / `EC`: the pair `0x800784F8` / `0x80076258`
  loads it, adds 7,936 and passes it on the stack on both sides. In `CHECKED_LOW` (data).
- **Call pairs checked by eye and added to `CHECKED_LOW`:** `0x800889B4` (94 sites), `0x80075BC0` (71),
  `0x800784F8` (68), `0x80027480` (29), `0x80071DC4` (6), `0x80089C30` (7). Reasons are in the table.
- Seen on the way: functions.tsv pairs AC1 `0x80089ECC` with PP `0x80087E88`, but PP's twin of `0x800889B4`
  calls `0x80087E60` at the same spot, and so does PP's twin of `0x80089C30`: the real twin is `0x80087E60`
(functions.tsv is 0x28 off; not changed there).

Still open, by sites: `0x8004D178` (14; not the same: PP's record loop steps 16 bytes where AC1 steps 10, and
PP's routine is 36 bytes shorter; needs a real read, maybe a helper copy), `0x8008C2FC` (12), `0x80089C30` (7),
`0x8008A798` (6), `0x8008A778` (5), three with 1–2 sites; then the indexed reads through
`0x8008FB58` / `FC48` / `FEE8`, global `0x801E8B6C` (4) and the "mid inside" address `0x8008DCC4` (2).
Slots 11, 32 and 37 are converted but not run in the sandbox yet. Slot 35 now stops only at its map: event
point 0 is item kind 5 with owned index 40 (legs base 29 + 11, so leg id 11; PP index would be 64 if legs keep
their ids), which is not in import-outlook §2's hidden-part table. Slot 14 stops the same way (event point 1, kind 5, "index" 51,250), so **kind 5 is probably not a
hidden-part point** at all (§2's table only has kinds 7 and 6); `ITEM_KINDS` in `mission_data.py` likely should
not include 5. Read what kind 5 is before changing it; that would unblock 14 and 35. One blocker away: 12 and 18
(`0x8008C2FC`).

#### With the hidden-part fixes and engine tables (2026-12-10, PRs #81, #82, #83)

- **Hidden-part events were read at the wrong offsets** (#81): events sit at +16 / +24 of a point (kind, arg
  byte, part u16 at +18 / +26) and only on pickup classes (block 8 class below 0xF0). Now exactly the 11 parts of
  import-outlook §2 are translated; the kind-5 "blockers" of slots 14 and 35 were box limits, not parts.
- **Engine tables `0x8008FB58` / `FC48` / `FEE8`** (#82): same bytes as PP's for every field the missions read.
- **Owned / stock reads** (#83): one identical hidden-part check in 14 missions; reads PP's arrays once #81
  has translated the index.
- `--check` with all four PRs: **24 of 47 convert** (1, 3, 9, 11, 14, 17, 23, 24, 25, 28, 30, 31, 32, 33, 34,
  35, 37, 38, 40, 41, 43, 44, 45, 47).

**Update (PR #84):** `0x8008C2FC` (cutscene play) read in full and accepted: same steps in the same order; PP's
extra vibration stop and 0x800 branch don't matter for AC1 (its 12 call sites never pass 0x800). With all five
PRs: **33 of 47 convert**; left: 2, 5, 6, 7, 8, 15, 19, 20, 21, 22, 26, 36, 42, 49. Most need `0x8004D178`,
`0x8008A798` / `A778` or global `0x801E8B6C`.

**`0x8008A778`** (cutscene setter, PR #85): same three stores to paired fields; accepted. **`0x8008A798`** is not
the same as PP `0x80088718`: AC1 clamps its argument (≥ 21: does nothing; 20: sets byte `0x801AC8A3` to 0), and
PP always computes (`((20 − n) × 256 − 10) / 20` into 4 bytes, mode 2). Six AC1 call sites pass a counter that
counts up, so at 20 and beyond PP would leave the effect on. Fixed in PR #87: AC1's routine is copied into the mission as a
helper (`HELPERS` entries may now allow `lui`; its byte stores are mapped like any other mission address and
pass `verify`). With a scratch stand-in for `0x8004D178`, slots 2, 6, 21, 26 and 36 convert with the helper in
place, so **`0x8004D178` is now the last blocker for those five**.

**`0x8004D178` = play sound** (PR #89): same steps as PP `0x8004B80C`; only the voice-slot array inside the
engine differs (AC1 22 × 10 B, PP 23 × 16 B), and MoA's play sound already goes to the same PP routine. Accepted.
With the whole stack: **39 of 47 convert** (40 with PR #91, global `0x801E8B6C` by its block shift; slot 5). Left: 5, 7, 15, 42 (global `0x801E8B6C`, plus `0x80086DDC` in 7 / 15),
8 (`0x80074280`), 20 / 42 ("mid inside" `0x8008DCC4`), 22 (`0x80086BC4`), 49 (global `0x80049E74`; last, it needs
the 48 → 49 chain anyway).

**PR #93:** `0x80086DDC` and `0x80086BC4` read side by side and accepted (same code, stack args at the same
arg numbers); `0x80074280` is AC1's own pointer check, which also accepts event-point pointers where PP's only
knows the object pool, so it is copied in as a helper. With the whole stack: **42 of 47 convert**. Slots 7 and 15 also
convert: their pointer `0x801D0B28` is `0x801D0B68 − 64`, the lower bound of a range check over that 64-byte
record array (PP `0x801BC328`, high), whose upper bound uses the count `0x801E8B6C`; so PP `0x801BC2E8`, and the
count's pair in #91 is confirmed by the same code. **44 of 47 convert.** (Slots 20 and 42, PR #94: the "mid inside" address `0x8008DCC4` is an 8-word colour ramp
they overwrite before a cutscene; the same 32 bytes sit once in PP at `0x8008C3A4`. **46 of 47.**) Left before
that: 20 and 42 ("mid
inside" `0x8008DCC4`), 49 (global `0x80049E74` and the 48 → 49 chain).

Earlier note: `0x8008C2FC` → PP `0x8008A558` alone stops 10 missions (4, 10, 12, 13, 18, 27, 46,
48, 60 and more). It is the same big routine, but PP added two calls to `0x800179B0` (a0 = 16) at the start,
keeps its state 16 bytes further into a record at `0x801E4588`, and copies AC1's 16-byte block at
`0x801AD66C` through registers instead of the stack. That needs a real read, not a quick sign-off. Then
`0x8004D178` (slots 2, 6, 36), `0x8008A798` / `A778`, global `0x801E8B6C` (slots 5, 15).

#### Headless run of every converted mission (2026-12-10)

Built from main (all PRs through #94) with `scripts/linux/build.sh` on a test disc from the packs, pack made with
the converter, then for each slot: test switch on that slot, load a hub savestate, MISSION → briefing → accept,
wait 12 s, hold forward + fire for 10 s, wait 15 s, screenshots and log (script runner, not committed).

- **All 44 converted missions (2–48 except 49 and the empty ones) load from the pack, draw their own map, and keep
  running** for the whole window: no crash, no hang, the frame counter keeps moving (700–2,200 frames in 25 s,
  interpreted mission code; slowest 42 and 15).
- AC1 enemies, radio lines and timers show (e.g. 43's radio text, 06 / 22 / 28's countdowns).
- Three ended early on the scripted input: 14 *Repulse Enemy Attack*, 17 and 24 show the results screen with no
  reward. 14 run again with no input keeps going, so walking forward blind failed the mission (left the area /
  fell); it's the mission's own rule, not a converter fault. 31 *Eliminate Squatters* lost all AP in 40 s
  (enemies shooting a player who stands still).
- Not checked: winning, the results screen after a win, money, the 48 → 49 chain, hidden-part pickups by hand,
  speed with the background compiler (the sandbox can't fetch it). These need a person playing.

#### Slot 49 (the last mission) and AC1's ranking record (2026-12-10)

Slot 49's only blocker is one store: `sw zero, 0x80049E74`. What lives there (read from AC1's menu module,
FDAT 201 `0x800B1ED0` / `0x800B219C` / `0x800B2398`):

- `0x80049E70` u32 + `0x80049E74` 15 × u32 is AC1's **Raven ranking record** (saved at card +0xD08,
  `records.md`). The menu builds the ranking list from it: 15 rivals plus the player (the player's entry takes
  the pilot name and the u32 at `0x80049E70`), 16 bytes each, at `0x800BDFD4`. A rival whose word is 0 is left
  out (`0x800B1ED0` counts the non-zero ones).
- So slot 49 **removes rival 0 (the top of the ranking) from the list** when it runs. That is story progress.
- PP keeps its **arena** record in the same place (`0x80043A78`: rank + 15 words, save +3528). globals.tsv pairs
  the two by position, but mapping the store there would wipe a word of the player's Phantasma arena record.

Decision needed with the endings work, not a converter pair: per §9 ("AC1 progress in its own block of the
save"), AC1's 64-byte ranking record belongs in that block. Then `0x80049E70 .. 0x80049EAF` map to it (data,
`CHECKED_LOW`), and the Raven ranking screen (MENU_TIM 11–51 portraits, on the import list) can read the same
block. Until that block exists, slot 49 stays blocked on purpose.

### C. Running the converter in the launcher's first-run build

1. **Launcher chat:** a new optional stage after "translate": if an AC1 disc (.cue/.bin, US or 2000 rerelease)
   is found (beside the Phantasma disc, in `Disc/`, or picked), run `tools/ac1import/ac1import.py` with the
   compiler pack's Python: `--ac1 <cue> --pp <cue> --out RecompData/content`. No AC1 disc: skip, no error.
2. **Mine:** a machine-readable result for the launcher (exit code + a short summary line: converted /
   not converted / audio yes-no), and keep the converter fast (it takes seconds per mission now).
3. **Build chat (later):** pre-compiling the converted code. The pre-compile list (`aot/overlays.json`) only
   reads from the disc today; converted code lives in the pack. Until there is a way to list pack files, the
   background compiler takes it while playing (on the player's PC; the sandbox can't fetch that compiler).

## File border (this build chat)

Mine: `tools/ac1import/`, `game/acg_mission_files.*`, `game/acg_mission_chain.c`, this page, project doc
`claude/ac1-import.md`. One block in `CMakeLists.txt` (build chat's file) adds the two game files.
Appended only: `research/ram-map.toml`, `research/mapping/ROUND1.md` tests 71–72 (renumbered after main filled 37–70).
Imported, not changed: `tools/xdisc/ac1_mission_refs.py`.
