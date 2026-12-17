# Stages (FDAT 0–199) — Project Phantasma

Mapping round 2, topic 2 (2026-11-26). Disc **PP** (Project Phantasma USA) unless a line says **MoA-US**. Static read
of the fight engines' stage loaders and the stage files. Tool: `tools/mapping/stages/stage_survey.py` (prints sizes,
counts and record fields; rerun, don't commit its output).

## In plain words

- **A stage is two kinds of file in FDAT.T**: a small **code file per fight engine** (4–6 KB: the stage's own
  behaviour, such as area boxes and moving parts) and one **data file** (110–520 KB on fight stages) that holds
  everything else: the stage's 3D models, its area map, its object list, its sound bank and a few tables, packed as
  13 chunks one after another.
- **Stage numbers 20–29** are the VS stages (all engines have code for them). **30–39** have code only for the
  arena and the link-cable engine. The arena uses 12 of them (20, 23, 24, 25, 28, 29, 30, 32, 33, 34, 35, 36).
  **0–19** are the mission maps (missions engine). Stage 19 is also the garage test fight.
- **The level geometry is the same kind of model as the AC parts** (TMD-style), split into up to 128 pieces, one
  per area. The stage is cut into **areas** (boxes that know their neighbours), which drive what is drawn and
  what collides.
- **The "stage objects" the arena AI looks for are invisible marker boxes** (class 248) placed by the level
  designers: on stages **23 and 29** pairs of markers at ledges (param 10 / 11) switch on AI behaviour 12 ("go
  there and boost up"); on stage **32** one big marker (param 20) feeds behaviour 2. All other arena stages have
  none, so those behaviours stay off there. **Area boxes** (class 249, the player-block area bits) are objects too.
- **MoA keeps the same format** with one extra chunk at the front. 9 of PP's 20 fight stages are on MoA under
  other numbers (3 byte-identical, 6 with small edits); MoA has 11 fight stages PP doesn't, and PP has 11 MoA
  dropped. Importing a MoA stage means: its data file (drop the extra chunk), its textures (RTIM), and **new PP
  builds of its code files** (MoA's call MoA's engine addresses).

## 1. Files and numbering (code)

FDAT entry **5 × stage + k**. Which k each engine loads, read from the loaders (same order in every engine:
RTIM 60, RTIM stage, FDAT 200, then the stage code, then the stage data):

| k | Engine | PP loader call | Loaded to |
|---|---|---|---|
| 0 | **missions** (stages 0–19) and **link** (stages 20–39) | missions `0x8004DD20`, link `0x8004E658` | missions 0x80097A38, link `0x800904B0` |
| 1 | VS | `0x8004E0B4` | `0x8008F5D0` |
| 2 | arena | `0x8004E8B0` | `0x800956F0` |
| 3 | VS replay | `0x8004DFDC` | `0x8008F828` |
| 4 | stage data (every engine) | VS `0x8004E0D4` | the engine's load buffer (VS from `0x800A2C88`) |

So the stage files are: 0–19 mission maps (k 0 + 4; slots 17 and 18 empty), 20–29 all of k 0–4, 30–39 k 0, 2, 4.
The stage number comes from player block +0x25D (VS: P1's choice on even rounds, P2's on odd; arena:
table `0x800BD6D4`; test fight: 19). **Corrections:** k = 0 is shared by missions and link (not "VS 1, link 1"
as `boot-loads.md` PP-10 says), and FDAT 100 is stage 20's **link** code, so the box handler `battle-system.md`
places at `0x80090070` "in FDAT 100" is really FDAT 101 +0xAA0 (VS); FDAT 100 has the same routine for the link engine.

**Stage code file** (data at its start, read by the loaders): words +0x00 … +0x1C = 8 handlers (on every fight
stage all 8 point to one `jr ra`; the loader calls +0x14 as the stage's init after the data is in, VS `0x8004E228`),
then from **+0xA0 one init routine per object type** (0 = none). The link files also use word +0x60.

**Never-loaded arena files (round 3 topic 1, `performance.md` §7):** the arena code files (k = 2) of the 7 stages the
arena doesn't use (21, 22, 26, 27, 31, 37, 38) were built for another address (about `0x801C9DD8`), not the arena's
`0x800956F0`, so they would crash if loaded. Adding one of these stages to the arena needs a fresh arena file. (code)

## 2. The stage data file: 13 chunks (data; consumers code)

Each chunk is `u32 size` + data. VS reads them in this order at `0x8004E0D4` … `0x8004E214` (the arena does the same
at `0x8004E8D0` …):

| # | Size (fight stages) | Consumer (VS) | What | Lands |
|---|---|---|---|---|
| 0 | 9–226 KB | `0x80050C50(0x104, …)` | **Area models**: u16 count (128), then models (u32 size, model; size < 5 = empty). TMD-style, the same model format as PA part models (`pa-archives.md` §3), fixed up by `0x800548C0`. 6–57 real pieces per stage | model table `0x80199F24`[0x104 + n] |
| 1 | 8 | `0x80050C50(0x80, …)` | model list for slot 0x80: empty on fight stages (mission maps put models here) | |
| 2 | 0–6 KB | `0x80050C50(0xA0, …)` | **Object models**, one per object type | model table [0xA0 + type] |
| 3 | 3–45 KB | `0x80054D78(0, …)` | one model without a list header (sky / backdrop `guess`) | `0x80199F1C` |
| 4 | 0–176 B | stored as a pointer | unknown; no VS code reads the pointer except the store (stage code `guess`) | `0x801E84A0` |
| 5 | 2.6–81 KB | `0x8004AF28` | **Sound bank** (VAB, "pBAV"); 10 different banks over the 20 fight stages; 2,608 bytes = the smallest, shared by 6 | sound memory |
| 6 | 10–53 KB | copied, then `0x8006A700` | **Area finder**: 1,024 pairs of offsets (8 KB) + bit-packed data, read by the bit reader `0x8006C784` to find which area a point is in (used by the collision sweep `0x8006D1F8` and three other VS routines) | `0x801A56F0` |
| 7 | 28–87 KB | `0x8006EA18` | **Areas**: 512 records of 52 bytes, then extra data (neighbour lists, collision `guess`; 2–60 KB). At load each record becomes 64 bytes (the words at +0x28 / +0x2C move to +0x30 / +0x34, the draw-distance limit is squared) | records `0x801B46F0`, extra `0x801BC6F0` |
| 8 | 28–148 B | `0x8006FF68` | **Object types**: u32 count, then 24 bytes each (12 halfwords) | `0x801D1318` |
| 9 | 16,384 | `0x8006FDF8` | **Objects**: 512 × 32 bytes (§3) | `0x801D1618`, 52 bytes each |
| 10 | 14,336 | `0x80053E0C` | a fixed-size table (pairs of offsets / counts), the same bytes on 11 of 20 stages; MoA name: "record read by the view-cone test" `?` | |
| 11 | 4 | skipped | | |
| 12 | 10,240 | `0x8007046C` | per-stage records for the fight heap (`vs_loaded_files` records 2 / 3), mostly zeros `?` | `0x801D8088` … |

## 3. Stage objects (data + code)

**On the disc** (chunk 9, 32 bytes): +0 / +2 / +4 centre (s16), +6 **type index** (−1 = unused slot), +8 … +0x0F
copied as is, +0x10 … +0x15 **box** as signed bytes × 256 around the centre (min x, y, z, max x, y, z), +0x1A
**parameter byte**, rest copied. **In RAM** (52 bytes): disc +0 … +0x0F at +0, disc +0x10 … +0x1F at +0x22 …
(so the box is +0x22 … +0x27 and the parameter **+0x2C**); +0x1C / +0x1E / +0x20 = type halfwords 0 / 1 / 2;
+0x14 = behaviour block from the type's init. Loader `0x8006FDF8` (arena `0x800719C8`) then calls the stage code's
init for that type (table +0xA0 + 4 × type). Model = model table [0xA0 + type].

**Type record** (chunk 8, 24 bytes): +0 draw flags (bit 15 = not drawn; `renderer.md` "Stage objects"), +2 / +4,
**+6 class**. Classes seen on the 20 fight stages (`stage_survey.py objects`):

| Class | How many | What (how we know) |
|---|---|---|
| **249** | 3 per stage on most stages | **Area box**: its init (e.g. FDAT 101 `0x80090160`) installs the box handler (FDAT 101 `0x80090070`) that sets player block +0x10 bit n while the AC is inside (`battle-system.md` "Stage area boxes") `code` |
| **248** | stages 23 (4), 29 (4), 32 (1) | **AI marker**, invisible (flags 0xC044), no init: read only by the arena AI (`0x80082DA8`, `0x800820F0`) `code` |
| 250, 241, 247, 242, 246, 240, 245 | one or a few per stage | unknown; 250 is on every stage (object 0) |
| 230, 40, 34 | many | scenery pieces (class 40 on stage 20: live objects that blow up when walked into, most likely the trees, 2026-12-17: see below the table) (stage 20 has 90 of class 40; 21, 24, 34 only class 230) |

**Stage 20's 90 class-40 pieces are live objects (sandbox, versus, 2026-12-17).** In RAM they are 52-byte records
from `0x801D171C` (after three other stage objects at `0x801D1680`): +0x00 / +0x02 / +0x04 position, +0x14 a pointer
(one per piece, 16 apart from `0x801BDC64`), +0x1A flags (0x20), +0x1C / +0x1E = 50 / 50, +0x20 = 0x1E09, +0x22 = 6,000.
An AC that walks into one destroys it: an explosion with splash at the piece's position (about 1,680 AP off the HUD for
the AC that touched it, 1,316 for an AC 1,100 away), +0x14 becomes 0 and +0x1A becomes 0xE0. The piece at
(121, 0, 1,094) stands on the line between the two start spots, so the first AC to walk straight at the other sets it
off (`pa-archives.md` §8c, test 380). What +0x1C … +0x22 mean (AP, blast strength) is not read from code yet.

**AI markers by stage** (class 248; parameter = the byte the AI calls "kind"):

| Stage | In the arena? | Markers | AI effect |
|---|---|---|---|
| 23 | yes | two pairs: param 10 at y −3,000 with a small box, param 11 just below with a tall box, on both sides of the map | behaviour 12 on ("go to the nearest param-10 marker, boost up") |
| 29 | yes | one 10 / 11 pair, two param 0 | behaviour 12 on |
| 32 | yes | one param 20 with a box ~23,000 wide around the centre | behaviour 2 on |
| 28 | yes | none (behaviour 3 is hard-wired to stage 28 in code) | |
| 20, 24, 25, 30, 33, 34, 35, 36 | yes | none | behaviours 2 and 12 off |

So `ai.md`'s "kinds 0x0A / 0x14" are the parameter byte of class-248 markers: 10 = the spot to climb from, 11 =
its partner below `guess`, 20 = a big zone on stage 32 `guess`.

## 4. Areas and drawing (data; the MoA reading carried over)

The 64-byte RAM area record (box min +0 / +2 / +4, max +8 / +0xA / +0xC, centre +0x10, model +0x1E, neighbour count
+0x26 / list +0x28, flags +0x30, limits +0x34) and how the stage is drawn from the eye's area through its neighbours,
with a near and a far level, are in `renderer.md` ("Stage") and the `vs_stage_areas` row. PP's draw routines pair
one to one with MoA's (one area: PP `0x80059BCC`, 0.99). Area model numbers on PP run 0 … 56 (+0x1E; 0xFFFF = none).

## 5. MoA stages (data)

**Format:** MoA's stage data has **one extra 80-byte chunk in front** (14 chunks); the other 13 line up with PP's
(chunk 4 is always empty on MoA). Stage numbering differs. Matched by the size of the geometry chunk
(`stage_survey.py moa-map`):

| PP | MoA-US | Geometry |
|---|---|---|
| 20 | 33 | byte-identical (whole data file except the extra chunk) |
| 25 | 37 | byte-identical geometry |
| 27 | 38 | byte-identical geometry |
| 21, 22, 23, 33, 38, 39 | 34, 35, 36, 31, 32, 27 | same size, a few bytes changed |
| 24, 26, 28, 29, 30, 31, 32, 34, 35, 36, 37 | none (not among MoA 0–39) | PP only |
| — | 20–26, 28–30, 39 | MoA only (11 stages) |

**To bring a MoA stage over:** its data file minus the first chunk; its stage textures (RTIM entry = stage number on
MoA); and its code files rebuilt for PP, because they call engine routines by MoA address (e.g. the per-type
inits allocate behaviour blocks through the engine). The 4–6 KB code files are small; the function map
(`docs/research/xdisc/functions.tsv`) gives the PP address for each engine call. A stage slot: below 40 only mission slots 17
and 18 are free (no files), so a MoA stage needs a number ≥ 40 (checks on the
stage byte in the engines: open) or replaces a PP stage. For the disc patch track: FDAT.T would need new entries.

## 5a. Collision polygons and surface flags (round 2 review, 2026-11-26)

**Where the stage's collision lives (code + data).** Not in the area models: in **chunk 6** (the area finder;
mission maps block 6 too, MoA one later). Its 1,024 offset pairs are turned into pointers at load (`0x8006A700`);
the second of each pair points at a **collision block**: u16 polygon count at +0, three 32-byte bit masks at
+4 / +0x24 / +0x44 (x / y / z slices, tested by `0x8006C3CC`), then the **polygons, 20 bytes each from +0x64**.
An area record's +0x1E picks its block. The hit-list builder (`0x8006E6E4`, VS) walks the block (`0x8006E368`)
and fills the hit list `0x801CC6FC` (28-byte records, +0 = polygon). **Polygon +0x0E bits 0–2 = surface flags.**

**Two walkers read the flags (code, VS; same in every engine):**
- `0x8006E958` (via `0x8006E9D0`): nearest hit, **skipping** surfaces that share a bit with the mask. The AC
  passes its +0x3A (PP 7) / +0x43 (MoA 5); one missions-engine caller passes a fixed 7 (PP `0x8008A148`) / 5
  (MoA `0x8009331C`). So: flags 1 and 4 are passed through on both discs; **flag 2 stops MoA ACs, PP ACs pass it.**
- `0x8006A23C` (via `0x80074B44`, missions `0x800762F4` / MoA `0x8007E238`): the opposite, nearest hit
  **with** flag 1 (called with mask 1, next to a ground-height query). Flag 1 = some special ground `?`.

**Which maps have which flags (data; `tools/mapping/stages/surface_flags.py`, polygon counts):**
- **Flag 2 appears only on MoA mission maps**: 1 Defend Submarine (15), 2 Destroy Berserk MTs (32), 7 Retrieve
  Secret Files (6), 9 Enter Abandoned Mine (2), **15 Destroy Giant Tank (104)**, 18 Enter Factory (22),
  19 Final Mission (4). **No PP map and no fight stage on either disc has any.** What they are in the level
  (invisible walls, barriers `guess`) is not read yet.
- Flag 1: on many maps of both discs (e.g. PP 13: 557 of 1,261). Flag 4: mission maps of both, PP 21 / MoA 34.

**What it means.** PP's mask 7 against MoA's 5 changes nothing on any PP map or any fight stage (so imported
MoA *fight* stages feel the same). It matters only for **imported MoA missions**: on PP's engine the AC would pass
surfaces MoA built to stop it. Simplest fix in the import: rewrite flag 2 → 0 in those polygons of our converted
map (data only; no other reader of bit 2 found so far `?`), instead of patching the engine's masks.

## 5b. Round 3 topic 5: fight-stage leftovers, object classes, stage numbers 40 and up (2026-12-06)

Overnight static read, nothing run. Disc **PP** unless a line says MoA-US. Module addresses: disc offset = address −
`0x800490D0` inside the named FDAT entry. Stage-code addresses: VS files load at `0x8008F5D0`, arena `0x800956F0`, link
`0x800904B0` (§1). Tool: `tools/mapping/stages/stage_extras.py` (prints counts only).

**In plain words.** MoA's extra chunk on a fight stage is an empty list and can simply be dropped. PP's fight stages
still carry a few mission-style cutscene scripts in chunk 4 that no fight engine ever plays. Chunk 12 holds the two
players' start spots, chunk 10 small decorations on 9 stages. The object "class" numbers are labels from the level
editor; what an object does comes from its draw flags and the stage code. **Stage numbers 40 and up do not work on
PP without help**: the file number is 5 × stage + k, so stage 40 would load the shared stage file and the engine
modules as if they were stage files.

### (a) MoA's extra chunk on fight stages (data; loader code in `mission-spec.md` §6)
On every MoA fight stage (20–39) it is the same 80 bytes: count 19, then 19 empty entries (size 4). It feeds model
slots 72 + n, which no fight stage uses. **Drop it** when converting a MoA fight stage (what `stage_survey.py`
already does). `data`

### (b) Chunks 4, 10, 12 on fight stages
- **Chunk 4 = leftover cutscene scripts (data + code).** On PP fight stages it is 0–176 bytes in the mission
  cutscene format (`../missions/moa/mission-spec.md` §3.8: u16 offsets, then per cutscene mode, track count, length,
  track offsets; tracks of `1003 n` "take placement n", `0310`, `FFFF`). Every fight engine stores the pointer and
  nothing reads it: VS `0x801E84A0` (written `0x8004E144`), arena `0x801E9B18` (`0x8004E940`), link `0x801D91C0`
  (`0x8004E6E8`), VS replay `0x801E8538` (`0x8004E06C`). The only player of the format is the missions engine's
  `0x8008A3E8` (reads its pointer at `0x801F4588` + 0x20 = `0x801F45A8`, FDAT 202 +0x41318), and it has no copy in
  FDAT 203–206. MoA emptied chunk 4 on all its fight stages. So: **dead data on fight stages; drop it or keep it,
  nothing changes** `code` (searched by address and by the player's instruction pattern; a fully indirect read is not
  ruled out, unverified).
- **Chunk 10 = decoration records** (14 bytes on the disc, s16 x, y, z, u16 kind, 3 bytes). VS copies them to
  16-byte records at `0x801A1394` (`0x80053E0C`) and the per-view draw step `0x8005EA2C` reads them (row
  `vs_cone_setup`, corrected below). **9 PP fight stages fill it**: 20 (243 records, kind 0), 23 (101), 28 (258,
  kind 2), 29 (185), 30 (32), 31 (175), 33 (256), 34 (51), 35 (179); the rest are all kind 0xFFFF (empty). Stage 20
  is the forest and 33 the snowy forest, so **plant / ground sprites** `guess` (the same table only Eliminate
  Fugitive fills on MoA; MoA's fight stages have none). `data`; what each kind looks like: test 302.
- **Chunk 12 = placements; on fight stages exactly 3 records** (40 bytes, +6 = type, 0xFFFF = empty). VS
  `0x8007046C` skips record 0 and copies records **1 and 2** (20 halfwords each) to `0x801D8088` + 4 and + 0x30, the
  two players' records (`vs_loaded_files` 2 / 3). They sit facing each other (stage 20: z +2,200 and −2,200; stage
  28: (−3,750, −3,750) and (3,750, −3,750)), so they are **the two start spots** `guess` (what reads the copies is
  not read). Record 0 is mostly the stage centre. `code` for the copy, `data` for the values.

### (b2) Object classes (type record +6) on PP fight stages
**No engine code reads the class halfword**: the VS type loader `0x8006FF68` keeps it in the type table
(`0x801D1318`), objects copy only type halfwords 0–2, and no read of type +6 was found in FDAT 204 or the stage code
files `code` (unverified for indirect reads). So the class is an editor label; behaviour comes from **the draw
flags (type +0, object RAM +0x1C) and the stage code's per-type init** (§3). Read per class:

| Class | Stages | Flags | Init in stage code | What it is |
|---|---|---|---|---|
| 250 | 12 stages | `0x4007` | none | **Sky gradient**: flag bit 0 = drawn only while the camera is inside its box (stage-size box), bit 1 = draw path `0x8005BAE0`, which fills the background from three colours at disc +0x17 … +0x1F (object RAM +0x29 …) with a horizon from the camera's pitch. Stage 20: blue, blue, grey-green; stage 35: pale snow colours. `code` (path), `guess` (colour order top → bottom) |
| 241 | 10 stages | `0x400D` | none | camera-in-box model, drawn by `0x8005B49C` with the area's light (flag bit 3): a **backdrop model** around the stage `guess` |
| 242, 240 | 22, 33, 36 / 39 | `0x4005` | none | camera-in-box model drawn by `0x8005B3D0`: backdrop `guess` |
| 249 | all but 21, 25, 34, 39 | `0xE004` (not drawn) | yes | area box (§3) `code` |
| 248 | 23, 29, 32 | `0xC044` (not drawn) | none | AI marker (§3) `code` |
| **247** | 13 stages | `0xC004` (not drawn) | yes | **Sound box**: its handler builds the box and calls `0x8004BD44` (`ambient-sound.md` §1; the wind and hum boxes are these) `code` |
| 246, 245 | 27, 28 / 37 | `0xC000` / `0xC004` | yes | **timed effect emitter**: init sets a random countdown from byte +0x28, then a kind byte (+0x22, 0–6) picks an effect spawned through `0x80082DF4` (VS stage 28 `0x8008F70C`). Stage 28's one has kind 7, outside the switch, so it does nothing in VS `code`; which effects `?` |
| 0 | 30, 32 | `0x0000` (type hw 1 / 2 = 200 / 550) | arena / link only | **spinning prop**: per frame +0xA (a rotation) += 32 (arena stage 30 `0x800958F0`) `code` |
| 230, 40, 34 | many | `0xC004` / `0x2000` | some | scenery pieces (§3) |

**Draw flag bits** (stage object draw loop `0x8005E2C8`, VS, `code`): bit 15 = not drawn; **bit 0 = draw only while
the camera is inside the object's box**, then bit 1 → `0x8005BAE0` (sky), bit 3 → `0x8005B49C`, bit 5 → the normal
model path, else `0x8005B3D0`; without bit 0 the object is drawn when its area is in view and passes the cone test.

### (c) Stage numbers 40 and up (code + data)
- Each engine keeps the stage as **one byte** in its own file state (missions `0x80097A18`, link `0x80090490`, VS
  `0x8008F5B0`, arena `0x800956D0`, replay `0x8008F808`), copied from player block +0x25D. The byte itself allows
  0–255.
- **File numbers break at 40.** All five loaders ask for FDAT **5 × stage + k** (VS `0x8004E0B4` / `0x8004E0D4`,
  arena `0x8004E8B0` / `0x8004E8D0`, link `0x8004E658` / `0x8004E678`, missions `0x8004DD20` / `0x8004DD40`, replay
  `0x8004DFDC` / `0x8004DFFC`). FDAT.T has 207 entries (0–206): stage 40 would load **FDAT 200** (the shared stage
  file) as its code and **FDAT 204** (the VS engine) as its data; stage 41 lands on FDAT 205 / beyond the end. `code`
- **Textures**: RTIM entry = stage byte (`0x8004DFB0` VS, same in every engine). RTIM.T has 63 entries; 40–59 are
  not stage textures (20 small files, 14 / 26 KB), 60 is the shared fight set, 61 NOW LOADING, 62 mission results.
  So RTIM 40+ is taken too. `data`
- **Per-stage tables with 40 entries**: the sprite-page table (VS `0x8008ADE8`, missions `0x8008F874`; topic 7,
  `missions-import-pp.md` §11b) — stage 40 would read the junk value 74 behind it. The arena's own stage list
  `0x800BD6D4` and the menu's stage pictures (MENU_TIM 52 + (stage − 20)) are per-list, not a limit.
- **How MoA did it**: MoA moved the shared stage file to FDAT 205 and the modules to 206–211 to free FDAT
  200–204 for **stage 40 = its test map** (a missions-engine map: FDAT 200 code, 204 data, RTIM 40; MoA-US), and
  its sprite-page table has 41 entries. PP keeps the old layout.
- **What this means for 0.7 (MoA arena stages):** MoA's 11 own fight stages need new numbers, and PP has only
  mission slots 17 and 18 free below 40. Options: (1) the recomp's file loader serves FDAT / RTIM for stage ≥ 40
  from our own pack (one hook on the loader call `0x800171B4` for archive 1 / 2, or on the five loaders) plus 40+
  entries for the sprite-page table; (2) extend FDAT.T on a patched disc (needs the same shift MoA did, much larger);
  (3) replace PP stages. **Default taken: (1), host-side redirect** (no disc change, nothing to undo); listed for the
  owner in the PR.

### (d) Flags 1 and 2
- **Flag 1 = water surface** (`ambient-sound.md` §3: footsteps below the flag-1 height splash; the ground query with
  mask 1 is the water-height lookup). This answers §6's "what flag 1 is" `code`.
- **Flag 2** (only on 7 MoA mission maps): what it is in the level is still not read (it needs a view of the
  polygons); the import rule in §5a stands. Test 303 asks for a look.

### Row corrections (copied rows, fixed in place under the copied-rows rule)
- `vs_cone_setup` (`0x801A1394`): really the chunk-10 decoration records, 1,024 × 16 bytes (size 16,384).

## 6. Open

- ~~What chunk 4, 10 and 12 hold~~ (2026-11-30, `../missions/moa/mission-spec.md` §6; fight stages §5b).
  ~~What classes 250, 241, 247 … are~~ (§5b; 241 / 242 / 240 backdrop `guess`, 246 / 245 effect kinds `?`).
- The extra data after the 512 area records (neighbour lists) and the area finder's bit format (the collision
  blocks behind it are read, §5a); what MoA's flag-2 surfaces are in the level (test 303). ~~What flag 1 is~~ (water).
- ~~The 80-byte chunk MoA added~~ (see above).
- ~~Whether the engines accept stage numbers ≥ 40~~ (no: §5b (c); default = host-side redirect).
- What reads the start-spot copies at `0x801D8088`; what the chunk-10 kinds 0 / 2 look like (test 302).
- Mission maps (0–19) follow the same chunk scheme with more chunks (16 on PP) — topic 4.

## Tests (added to `ROUND1.md`)

- **#10** AI marker check: arena on stage 23 or 29 vs stage 20, opponent with any AI: on 23 / 29 the AI should
  sometimes run to a ledge and boost up; never on 20.
- **#300–303, 308** (round 3 topic 5, §5b): start spots, sky gradient poke, chunk-10 decorations, flag-2 surfaces, dead chunk 4.

## Handed over to the build chat (routine starts for PP module seeds; all `code`)

- FDAT 204 (VS): `0x80050C50`, `0x80054D78`, `0x8004AF28`, `0x8006A700`, `0x8006EA18`, `0x8006FF68`, `0x8006FDF8`,
  `0x80053E0C`, `0x8007046C`, `0x8006C784`, `0x8006D1F8`, `0x8004DECC`.
- FDAT 205 (arena): `0x800705E8`, `0x80071B38`, `0x800719C8`, `0x80071950`.

## Handed over (other docs)

- `boot-loads.md` PP-10 (Lane 3): stage code k = 0 is missions **and link**; link does not use k = 1.
- `battle-system.md` (Lane 4): the box handler `0x80090070` is FDAT 101 +0xAA0 (VS code of stage 20), installed by
  the class-249 type init; FDAT 100 is the link copy.
- `ai.md` (Lane 6): open item 1 answered in §3 above.
- `renderer.md` (Lane 7): PP stage objects are 512 (not 128); stage geometry = chunk 0 model list (§2).
