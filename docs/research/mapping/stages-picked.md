# The owner's picked fight stages: disc layout and what loading them takes

2026-12-10. Disc **PP** = Project Phantasma USA (SLUS-00670), **MoA** = Master of Arena USA disc 1 (SLUS-01030).
Static read of the work packs, nothing run. Tool: `tools/mapping/stages/picked_stages.py` (prints numbers only;
rerun, don't commit its output). Background: `stages.md` (chunk format §2, objects §3, MoA §5, numbers 40+ §5b (c)).
Written for both this recomp and ACR, which already plays these stages from its own importer (ACR ids: PP stage + 50).

## In plain words

- The owner picked 17 fight stages: 8 from MoA (20, 21, 22, 24, 26, 28, 29, 32) and 9 from PP (25, 26, 27, 28,
  29, 31, 32, 34, 35). PP 25–29 already play in PP's own versus; 25, 28, 29, 32, 34, 35 already in PP's arena.
- **A stage needs three things from the disc**: its data file (models, areas, objects, sound, start spots), its
  picture file (RTIM, the stage textures) and one small **code file per mode** (versus, arena, link, replay).
  Many picked stages are missing the code file for a mode the owner wants (table 2). Those have to be written
  fresh for PP, but they are small (4–6 KB) and almost empty: on the simple stages the only engine call is the one
  that sets up the area boxes.
- **MoA stages bring their own code files, but those call MoA's engine.** Every call in them has a PP match in
  `maps/moa-to-pp-functions.tsv` except one on stage 29 (table 3). So a converter can retarget them; it still has to
  move the file's own addresses (they load at a different place on PP) and any engine *data* addresses.
- **Light:** PP and MoA share most of the 32 light sets, but sets **1, 14, 15, 16, 17, 25, 26** differ. MoA stages
  **26, 29 and 32 use set 1**, so on PP's engine they would be lit with PP's set 1 unless the MoA set comes along.
- **Start spots** for all 17 are in table 4 (chunk 12 records 1 and 2: position and facing).
- **Stage numbers:** PP has no free fight numbers. MoA's stages need numbers 40+ and the host-side redirect chosen in
  `stages.md` §5b (c). Plan for that hook: §5 below.

## 1. Where the files are (data)

Disc sector = archive start + entry sector. Archive starts: **PP** FDAT.T 71,793, RTIM.T 81,290, MENU_TIM.T 94,280;
**MoA** FDAT.T 132,530, RTIM.T 141,180, MENU_TIM.T 153,834. Data file = FDAT 5 × stage + 4; code files FDAT
5 × stage + k (k 0 link, 1 versus, 2 arena, 3 versus replay). RTIM entry = stage. Menu picture: PP MENU_TIM
52 + (stage − 20), MoA MENU_TIM 10 + (stage − 20) (project note `pp-stages-grid.md`). sha256 = first 16
hex digits of the whole data file (for a pack maker to check it read the right disc).

| Disc | Stage | Owner's name | Data: FDAT / sector / sectors / bytes | sha256 (16) | RTIM sector / sectors | Picture: entry / sector |
|---|---|---|---|---|---|---|
| MoA | 20 | Lunar Base | 104 / 5,407 / 78 / 159,744 | 33cef2feb2227594 | 2,953 / 86 | 10 / 369 |
| MoA | 21 | Space Ice Floes | 109 / 5,491 / 99 / 202,752 | 428cb8395d118228 | 3,039 / 59 | 11 / 375 |
| MoA | 22 | Pillar Hall | 114 / 5,598 / 55 / 112,640 | 298ab1d7c4331d49 | 3,098 / 98 | 12 / 381 |
| MoA | 24 | Scaffold Yard | 124 / 5,722 / 117 / 239,616 | 87b9aca1a96bef6c | 3,295 / 88 | 14 / 393 |
| MoA | 26 | Dark Warehouse | 134 / 5,927 / 122 / 249,856 | bcd93e1bb54df959 | 3,471 / 49 | 16 / 405 |
| MoA | 28 | Red Dusk Town | 144 / 6,159 / 86 / 176,128 | 6ff2ccbc86da565d | 3,561 / 106 | 18 / 417 |
| MoA | 29 | Seabed | 149 / 6,251 / 80 / 163,840 | e1aea7080cbd07ce | 3,667 / 63 | 19 / 423 |
| MoA | 32 | Snow Bunkers | 164 / 6,491 / 159 / 325,632 | a85c54950c85055c | 3,875 / 96 | 22 / 441 |
| PP | 25 | Dark Cavern | 129 / 6,301 / 95 / 194,560 | 2221ca57e4767104 | 3,068 / 77 | 57 / 350 |
| PP | 26 | Flooded City | 134 / 6,407 / 134 / 274,432 | eeb3a55e994e0ce9 | 3,145 / 97 | 58 / 356 |
| PP | 27 | Castle Towers | 139 / 6,553 / 128 / 262,144 | e9423bfe22629603 | 3,242 / 122 | 59 / 362 |
| PP | 28 | River Plains | 144 / 6,693 / 153 / 313,344 | 84cc396bdc9215d5 | 3,364 / 67 | 60 / 368 |
| PP | 29 | Floating Islands | 149 / 6,858 / 104 / 212,992 | 09507cd56413ac5d | 3,431 / 67 | 61 / 374 |
| PP | 31 | Sundown Desert | 159 / 7,080 / 144 / 294,912 | 36d6e5dc2458bf76 | 3,606 / 109 | 63 / 386 |
| PP | 32 | Abandoned Factory | 164 / 7,228 / 102 / 208,896 | cf38ced290cb7c14 | 3,715 / 103 | 64 / 392 |
| PP | 34 | Chrome Test Lab | 174 / 7,426 / 124 / 253,952 | ac109cb05630eecb | 3,922 / 110 | 66 / 404 |
| PP | 35 | Snow Town | 179 / 7,554 / 159 / 325,632 | 585ce7c95630d000 | 4,032 / 106 | 67 / 410 |

Names are the owner's (2026-12-02 / 12-03); MoA 22 / 26 / 29 / 32 are the 2026-12-02 picks. The disc has no names.

## 2. Which modes each stage can already run, and what is missing (data + code)

"Has" = the code file exists on that stage's own disc. **Owner wants**: A = arena (and Rogue Arena), V = versus.
Link play uses k 0, which every picked stage has.

| Stage | Has (k) | Owner wants | Missing for PP's engine |
|---|---|---|---|
| MoA 20 | 0 1 2 3 | A V | all four retargeted from MoA (table 3) |
| MoA 21 | 0 1 3 | V | versus + replay retargeted; no arena file (not wanted) |
| MoA 22 | 0 1 2 3 | A V | none of its files call the engine: only the load address moves |
| MoA 24 | 0 2 | A V | **versus + replay written fresh** |
| MoA 26 | 0 | A V | **arena, versus, replay written fresh** |
| MoA 28 | 0 2 | A V | **versus + replay written fresh** |
| MoA 29 | 0 2 | A V | **versus + replay written fresh**; its arena file has the most engine calls (table 3) |
| MoA 32 | 0 | A V | **arena, versus, replay written fresh** |
| PP 25 | 0 1 2 3 | A V | nothing (already in both) |
| PP 26 | 0 1 2 3 | V | nothing (already in versus) |
| PP 27 | 0 1 2 3 | V | nothing |
| PP 28 | 0 1 2 3 | A V | nothing |
| PP 29 | 0 1 2 3 | A V | nothing |
| PP 31 | 0 2 | A V | **versus + replay: built from its link file** (§6b); arena still needs a fresh file (its own is built for the wrong address) |
| PP 32 | 0 2 | A V | **versus + replay: built from its arena file** (§6) |
| PP 34 | 0 2 | A V | **versus + replay: built from its arena file** (§6) |
| PP 35 | 0 2 | A V | **versus + replay: built from its arena file** (§6) |

PP's versus engine also only offers stages 20–29 in its menu, and PP's arena list is the table at `0x800BD6D4`
(`stages.md` §1), so new stages also need menu entries (the recomp's own stage picker, per the owner: pictures
only, no names).

## 3. Engine calls in MoA's stage code files (code)

Every `jal` in each file that leaves the file, with its PP match from `maps/moa-to-pp-functions.tsv` (MoA address →
PP module and address; "same" = identical, "≈" = same shape, numbers differ, a number = similarity):

| MoA stage, k | Calls (MoA → PP) |
|---|---|
| 20 k0 / 21 k0 | `0x80078830` → FDAT 203 `0x80070AA8` (0.903) |
| 20 k1 / 21 k1 | `0x80077F9C` → FDAT 204 `0x8007028C` (0.903) |
| 20 k2 | `0x80079C2C` → FDAT 205 `0x80071E5C` (0.903) |
| 20 k3 / 21 k3 | `0x80077F70` → FDAT 206 `0x80070230` (0.903) |
| 22 all, 26 k0 | none |
| 24 k0 | `0x8005394C` → 203 `0x8004BEF4` (same), `0x80078830` → 203 `0x80070AA8`, `0x800788D0` → 203 `0x80070B4C` (same) |
| 24 k2 | `0x80053C20` → 205 `0x8004C1DC` (same), `0x80079C2C` → 205 `0x80071E5C`, `0x80079CCC` → 205 `0x80071F00` (same) |
| 28 k0 / 32 k0 | `0x8005394C` → 203 `0x8004BEF4`, `0x80078830` → 203 `0x80070AA8` |
| 28 k2 | `0x80053C20` → 205 `0x8004C1DC`, `0x80079C2C` → 205 `0x80071E5C` |
| 29 k0 | 12 calls: exe `0x80028E74` → `0x80029760` (≈), `0x80014E9C` → `0x800154D8`, `0x800136E0` → `0x80013D28`, `0x80014714` → `0x80014D44` (same); 203 `0x8008C958` → `0x8008437C` (≈), `0x80072768` → `0x8006AAD0` (**0.571**), `0x80073A50` → `0x8006BC28`, `0x80078324` → `0x8007059C` (≈), `0x8008D4B0` → `0x80084ED4` (0.966), `0x8008D858` → `0x8008527C` (0.943), `0x80078830` → `0x80070AA8`; **exe `0x8002C0F4`: no PP match** |
| 29 k2 | the same exe calls (incl. unmatched `0x8002C0F4`); 205 `0x80073B64` → `0x8006BE84` (**0.571**), `0x80074E4C` → `0x8006CFDC`, `0x80079720` → `0x80071950` (≈), `0x80079C2C` → `0x80071E5C` |

The 0.903 target is the same routine on every engine (the area-box setup the class-249 init calls, `stages.md` §3).
MoA 29 (Seabed) is the odd one: 40 class-248 markers with parameter 0 and a much busier stage file (moving water or
sea life `guess`), so it is the hardest to bring over and the best one to leave for last. Not yet checked: `lui` /
`addiu` pairs that point at engine data rather than routines (needed before a converter is trusted).

## 4. Start spots, light sets, objects (data)

Chunk 12 records 1 and 2 (`stages.md` §5b (b)): x, y, z (y down), facing in degrees (+0xA, 4,096 = a full turn),
and halfword +0xE (an area number `guess`). Light sets = the distinct area-record bytes +0x28 (`renderer.md`; ACR
`gen1-stages.md` "Stage lights"). Objects by class (`stages.md` §5b (b2)). VAB = sound bank size in bytes.

| Stage | Start 1 (x, y, z, facing, +0xE) | Start 2 | Light sets | Object classes (count) | VAB |
|---|---|---|---|---|---|
| MoA 20 | −3000, −2000, −3000, 272°, 156 | 5000, −2000, −3000, 90°, 151 | 0 | 220 (1), 241 (1), 249 (3) | 19,904 |
| MoA 21 | −2000, −1000, −2000, 315°, 15 | 2000, −1004, 2000, 135°, 21 | 0 | 241, 249 (3), 250 | 75,280 |
| MoA 22 | 2620, 0, 393, 135°, 6 | −2625, 0, −4875, 315°, 5 | 0, 3 | 230 (11) | 2,608 |
| MoA 24 | 6528, −2048, 2483, 90°, 110 | −6529, −2048, 2483, 270°, 109 | 0 | 241, 247, 249 (3), 250 | 41,280 |
| MoA 26 | 2608, −875, −3350, 45°, 31 | −6013, −125, 3388, 225°, 29 | 0, **1** | 230 (16) | 71,488 |
| MoA 28 | −1707, 0, −349, 90°, 94 | −654, 0, −349, 270°, 94 | 0, 2 | 247, 249 (3), 250 | 41,280 |
| MoA 29 | 0, 0, −2541, 0°, 0 | 0, 0, 2591, 180°, 2 | 0, **1** | 56 (4), 230 (6), 248 (40, param 0), 250 | 19,904 |
| MoA 32 | −3261, 0, 4361, 180°, 32 | −3328, 0, −4224, 0°, 25 | 0, **1** | 230 (46), 241, 247, 249 (3), 250 (3) | 41,280 |
| PP 25 | 6200, 50, 11000, 180°, 21 | 6200, 50, 1400, 0°, 34 | 0, 1 | 230 (5), 247 (4) | 34,528 |
| PP 26 | −3000, −1750, 2500, 225°, 85 | 2500, −1750, −2500, 45°, 111 | 0 | 241, 247, 249 (3), 250 | 71,488 |
| PP 27 | 7500, −125, 3000, 180°, 7 | 7500, −125, −3000, 0°, 6 | 0 | 246 (4), 247, 249 (3), 250 | 50,112 |
| PP 28 | −3750, 0, −3750, 270°, 1 | 3750, 0, −3750, 90°, 24 | 0 | 241, 246, 247 (5), 249 (3), 250 | 51,312 |
| PP 29 | −4972, −2941, −936, 225°, 13 | −1672, −2941, −4832, 45°, 35 | 0 | 241, 247, 248 (4: 10, 11, 0, 0), 249 (3), 250 | 19,904 |
| PP 31 | 2446, −3563, 2554, 180°, 40 | 2446, −3563, −2504, 0°, 40 | 0, 1, 4 | 34 (14), 230 (39), 241, 247, 249 (3), 250 | 19,904 |
| PP 32 | 8, 0, −7424, 0°, 7 | −12, 0, 7476, 180°, 3 | 0 | 0 (6), 241, 248 (1: 20), 249 (3), 250 | 2,608 |
| PP 34 | 1500, 0, 0, 90°, 12 | −15000, 0, 750, 270°, 16 | 0 | 230 (10) | 2,608 |
| PP 35 | 454, 0, −5454, 0°, 7 | 454, 0, 5494, 180°, 4 | 0 | 241, 247, 249 (3), 250 | 50,112 |

**Light sets that differ** between PP (FDAT 200 chunk 7) and MoA (FDAT 205 chunk 7): **1, 14, 15, 16, 17, 25, 26**
(the earlier note said "1 and 14–26"; 18–24 are the same). Byte by byte (2026-12-10, `picked_stages.py lights`):
- **Set 1 differs only in its last halfword, +0x2A, the fog value**: PP 15,000, MoA 20,000. The light matrix,
  colour matrix and back colour are identical. Set 26 differs only at +0x12 / +0x13 (the last light-matrix entry).
  Sets 14–17 and 25 differ throughout (different lights), but no picked stage uses them (MoA uses 17 and 25 on
  mission maps only; sets used by any MoA stage 0–39: 0, 1, 2, 3, 10, 17, 25; by PP: 0, 1, 3, 4, 6, 8–13, 31).
- So **Dark Warehouse (MoA 26), Seabed (29) and Snow Bunkers (32) light the same on PP's engine**; the only change
  is the fog value. MoA's stage draw doesn't use fog (ACR `gen1-stages.md`, "Stage lights": "Fog isn't used by the
  stage draw"); whether PP's does is not read yet (`?`). **Carry-over plan:** none needed for the colours. If test 368
  shows a fog difference, the stage hook writes 20,000 to set 1 +0x2A while one of these three stages runs and puts
  15,000 back after (one halfword, our own constant, no disc bytes). Where PP keeps the copied sets in RAM: open
  (MoA: `0x800B51C8`).

**Stages without area boxes** (no class 249): MoA 22, 26, 29; PP 25, 34. Their stage code has nothing to set up,
which is why MoA 22 / 26 have no engine calls. **MoA 20's class 220** is on no PP stage (what it does: open).

## 5. Plan: loading these in the recomp (first plan; what was built for MoA is §8)

Same pattern as `game/acg_mission_files.c` (hook the loader `0x800171B4` by return address, serve the entry from a
content pack made on the player's PC). For fight stages:

1. **Pack maker** (`tools/stageimport/`, new): from the player's MoA disc, per picked MoA stage, write
   `content/moa-stages/a2-e<5n+4>.bin` (data file minus MoA's first 80-byte chunk, `stages.md` §5b (a)),
   `a1-e<n>.bin` (RTIM) and the code files retargeted by table 3 (moved to PP's load address, calls swapped).
   Fresh code files for the missing modes (table 2) are our own code: a stage file whose eight handlers return and
   whose type inits call the area-box setup for class 249 and the sound-box setup for class 247 (both PP routines,
   `stages.md` §5b (b2)). These can be written as instructions in our tool, not copied bytes.
2. **Numbers:** MoA stage n → recomp stage 40 + (n − 20) (so 40, 41, 42, 44, 46, 48, 49, 52). The hook sees the
   engine's stage byte (VS `0x8008F5B0`, arena `0x800956D0`, link `0x80090490`, replay `0x8008F808`) at the two
   load calls (VS `0x8004E0B4` / `0x8004E0D4`, arena `0x8004E8B0` / `0x8004E8D0`, link `0x8004E658` / `0x8004E678`,
   replay `0x8004DFDC` / `0x8004DFFC`) and the RTIM call (VS `0x8004DFB0`), and serves the pack file in place of
   FDAT 5n + k / RTIM n. Return addresses: call + 8, to be checked against the module words like the missions hook.
3. **Sprite-page table** (VS `0x8008ADE8`, 40 entries): stage ≥ 40 reads past the end; the hook gives those stages
   the value of the stage the file came from.
4. **Stage picker:** the recomp's own list for arena and versus (owner: picture only, "n / N", moving preview at the
   disc picture's angle; ACR's `stage_preview.c` table `k_shots` has the angles for all of these).
5. Order: PP stages first (only fresh versus files and menu entries, no pack), then MoA 22 / 20 / 21 (simplest),
   then 24, 28, 26, 32, and Seabed (29) last.

## 6. Versus files for PP 32, 34, 35 from their arena files (code; tool `tools/stageimport/arena_to_vs.py`)

**In plain words:** a stage's versus file and arena file are the same program built for two places. On the six
stages that have both (20, 23, 24, 25, 28, 29) they differ only in (a) addresses inside the file itself (arena
`0x800956F0`, versus `0x8008F5D0`, 0x6120 apart), (b) calls into the engine (arena FDAT 205 → versus FDAT 204) and
(c) a few engine variables. So a versus file can be **built from the arena file** on the player's PC. The tool
rebuilds all six existing versus files **word for word** from their arena files (`--check`; only each file's last
word differs on the disc between every pair, a build leftover `guess`), then builds stages 32, 33, 34, 35, 36.

**Engine twins (FDAT 205 → 204), learned from the six pairs** (`code`): calls `0x8004B97C` → `0x8004B4BC`,
`0x8004C1DC` → `0x8004BD44` (sound box), `0x8006BCF8` → `0x8006A128`, `0x8006CFDC` → `0x8006B40C`, `0x80070918` →
`0x8006ED48`, `0x800711DC` → `0x8006F60C`, `0x80071950` → `0x8006FD80`, `0x80071E5C` → `0x8007028C` (area box),
`0x800881A0` → `0x80082DF4` (effect spawn), `0x80088434` → `0x80083088`, `0x800885E0` → `0x80083234`, `0x80088F8C` →
`0x80083BE0`, `0x80089334` → `0x80083F88`, `0x8008A51C` → `0x80085170`, `0x8008B640` → `0x80086294`, `0x8008B8B8` →
`0x8008650C`, `0x8008BA7C` → `0x800866D0`, `0x8008BC24` → `0x80086878`. Variables `0x800956E2` → `0x8008F5C2` (stage
byte − 2), `0x80193A70` → `0x80199C90`, `0x8019A008` → `0x801A03A0`, `0x801CAF58` → `0x801D1318` (object types),
`0x801CB258` → `0x801D1618` (objects), `0x801D1C70` → `0x801D8030`, `0x801D1D20` → `0x801D80E0`.

**Three more needed by 32 / 33 / 35 / 36 (not on any pair; matched by code):** calls `0x8006BDB0` → `0x8006A1E0`
(37 of 40 instructions the same after ignoring addresses, best match in all of FDAT 204) and `0x8008C048` →
`0x80086C9C` (39 of 40, best match); variable `0x801E9AF8` → `0x801E8480` (`guess`: the same distance as the chunk-4
pointers `0x801E9B18` / `0x801E84A0`, and both are used twice by their engine). Stage 34 needs none of these.

**Stage 30** builds since 2026-12-17 (§6c; `0x801AE330` → `0x801B46F0`). **Sundown Desert (31)** is built from its
**link** file instead (below), because its arena file is built for `0x801C9DD8` against another engine build. **Versus replay files** (k 3, load `0x8008F828`, calls FDAT 206) are built the same way from the built versus file
(`--replay`): a second table (versus → replay), learned from all ten stages 20–29, rebuilds every one of the disc's
ten replay files word for word. It also confirms two §6 guesses: the replay files' versus twins include `0x8006A1E0`,
`0x80086C9C` and `0x801E8480`. Words moved by the switch-arm rule in the first step are moved again in the second
(a versus file's small displacements can't be told from field offsets on their own). The recomp serves them too: the replay engine
(FDAT 206) loads FDAT 5s + 3 with call `0x8004DFDC` (return `0x8004DFE4`, a2 = `0x8008F828`), stage byte `0x8008F808`
(`lbu v0, -0x7F8(s2)` at `0x8004DFCC`, both words checked).

**Does the versus engine mind stages 30–39? (code)** FDAT 204 reads the stage byte `0x8008F5B0` (`lbu -0xA50(…)`)
in exactly four places: the three loads (`0x8004DFB0`, `0x8004E0A4`, `0x8004E0C0`) and the sprite-page lookup at
`0x8007FD10` (u16 table `0x8008ADE8`, 40 entries, value 56 for every stage 30–39, like most others). So nothing else
in the engine depends on the stage number: once the files are there, 30–39 should play (test 367).

**In the recomp** (`game/acg_stage_files.c`, called first from the file-load hook in `acg_mission_files.c`): when
the versus engine loads FDAT 5s + 1 for a stage 30–39 (call `0x8004E0B4`, return `0x8004E0BC`, a0 = 2, a2 =
`0x8008F5D0`; checked against the `lbu -0xA50(s2)` words at `0x8004DFB0` / `0x8004E0A4` and both `jal`s), it serves
`content/pp-stages/a2-e<5s+1>.bin` if the tool built one. Each of the three versus loads reads the stage byte
`0x8008F5B0` again, so a **test switch** (`content/pp-stages/vs-test-stage.txt`, one number 20–39) sets that byte at
the first load (RTIM, call `0x8004DFB4`) and every versus match plays that stage. Off during netplay. Still to do:
the versus stage picker listing 30+ (§5 step 4) so the switch can go. Test 367.

## 7. PP's versus SELECT MAP and how to list stages 30+ (code; FDAT 201, read 2026-12-10)

**In plain words:** on Phantasma the map number in SELECT MAP *is* the stage number, kept in one byte, and the
arrows just add or take 1 with a wrap from 29 to 20 (MoA used a separate 1–10 list). So listing the new stages
needs only a different wrap, not a new table.

- **Map byte `0x8003BCDC`** (`lui 0x8004` + `-0x4324`), read / written in 37 places in FDAT 201 (the VS menu, the
  link menu, VS START). It holds the stage, 20–29.
- **SELECT MAP `0x800A744C`**: Right (two copies, `0x800A74B4` and `0x800A7544`) does byte + 1, and when it reaches
  **30** (`addiu v1, zero, 0x1E`) writes **20**; Left (`0x800A75B4`) does byte − 1, and at **19** writes **29**. Both
  then go to `0x800A75D8`, which calls **`0x800A777C`** (the preview reload `guess`: it runs after every change) and
  the disc wait `0x8004F860`. The ○ path (`0x800A7720`) puts the old byte back and calls `0x800A777C` too.
- **Plan for the recomp's picker step** (not built): a pre-hook on `0x800A777C` (a function entry, so it fits
  `func_override`) that remembers the last value it saw. When the byte just wrapped (29 → 20 or 20 → 29) or stepped
  onto a stage with no built versus file, it moves the byte on to the next stage in the list "20–29, then each 30–39
  whose `content/pp-stages/a2-e<5s+1>.bin` exists", in the direction of travel, before the preview is drawn. The
  preview is the disc's own MENU_TIM 52 + (stage − 20), which exists for all 20 stages (project note
  `pp-stages-grid.md`). With that in place the test switch in `acg_stage_files.c` can go. Open: confirm that
  `0x800A777C` reads the byte to pick the picture (if it reads a copy, hook the copy instead), and that VS START
  (`0x800A4720` … `0x800A4750` read the byte) passes it unchanged to player block +0x25D.
- The owner wants stage pickers by picture only with "n / N"; PP's SELECT MAP already shows only the picture.

## 6c. Stages 30 and 37: the last missing table rows (code; read 2026-12-17, PP disc)

Both stages now build with `arena_to_vs.py --stage N --replay`. Sandbox 2026-12-17 (`testrun.py --only stage:30,37,38`): all three load in versus, both ACs move and fire, the match clock runs, 30 s without a crash. Not tried: replay, a full match, play by a person.

- **Stage 30** (arena file FDAT 152, +0x128 / +0x12C: `lui` + `addiu` = `0x801AE330`). The stage's link file (FDAT 150)
  has `0x801A5438` at the same instruction, and the link table already gives `0x801A5438` → versus `0x801B46F0`. The
  distance (+0x63C0) is the same as for the neighbouring arena → versus rows. Check: the versus file built from the
  arena file and the one built from the link file are the same program (0 lined-up words differ, 18 not lined up,
  which is the usual link / versus layout difference).
- **Stage 37** (arena file FDAT 187 opens with `0x801CA54C`, so it is built from link file FDAT 185, 6 KB). It calls
  three link-engine (FDAT 203) routines no other stage calls. Twins by code match against all of FDAT 204 and 206:

| Link (203), called at | Versus (204) | Replay (206) | Match |
|---|---|---|---|
| `0x80054620`, file +0x35C | `0x80053854` | `0x80053DB8` | 273 instructions, all the same after ignoring addresses |
| `0x80084A2C`, file +0x3AC | `0x80083738` | `0x800839B8` | 79 instructions, all the same |
| `0x80081024`, file +0x2A8 | `0x8007FD44` | `0x8007FFC4` | 0.81 (204 ↔ 206: all the same); every difference is the link engine going through the player pointers `0x8003BD04` / `0x8003BD08` where versus uses the blocks |

## 6b. Sundown Desert (PP 31): versus file from its link file (code; `arena_to_vs.py --from-link`)

**In plain words:** a stage's link-play file is the same program as its versus file, except for one or two
routines that reach the two players differently. The link files go through two pointers in memory (`0x8003BD04`,
`0x8003BD08`); the versus files use the two player blocks directly (`0x800424E8`, `0x80042890`). So the tool moves
the link file to the versus address (`0x800904B0` → `0x8008F5D0`), swaps link engine addresses (FDAT 203) for
versus ones (FDAT 204), and turns each "load the player pointer" into "take the player block's address" (same
length, so nothing else moves). The file keeps the link file's layout; nothing in it depends on the versus
file's layout.

**Check** (`--check`, 2026-12-10): built from the link files of stages 20–29 and compared with the disc's versus
files, lining the two up by instruction shape. Every lined-up word matches (same word, same engine address, or a
pointer to the same place / same bytes in its own file) on all ten. Not compared: the routines that use the
player pointers (18–46 words per stage), which the versus build writes with other registers; on stage 31 that is
only the area-box handler (two pointer loads).

**Link → versus twins** (`code`, learned from the ten pairs, none ambiguous): 22 calls (e.g. area-box setup
`0x80070AA8` → `0x8007028C`, sound box `0x8004BEF4` → `0x8004BD44`, effect spawn `0x800840E8` → `0x80082DF4`), and
variables `0x800904A2` → `0x8008F5C2`, `0x8018AB78` → `0x80199C90`, `0x80191110` → `0x801A03A0`, `0x801A5438` →
`0x801B46F0`, `0x801C2060` → `0x801D1318`, `0x801C2360` → `0x801D1618`, `0x801C8D78` → `0x801D8030`, `0x801C8E28` →
`0x801D80E0`, `0x801D91A0` → `0x801E8480`. Stage 31 also needs `0x801C8DD0`, on no pair: → `0x801D8088` (`guess`, the
same distance as its two neighbours; it is the start-spot copy area of §5b (b) in `stages.md`), and for its replay
file `0x801D8088` → `0x801C8148` (same reasoning). Full table in the tool.

**Converter fixes found on the way** (they keep the arena and replay checks exact): a lui in a branch's delay slot
also serves the branch target; in link files a jump-table `jr` starts switch arms that reuse a hoisted lui.

**Assumption to test (364):** `0x8003BD04` / `0x8003BD08` hold the two player blocks in link play. The area-box
handler tests both players either way, so a swapped order changes nothing.

## 8. MoA stages in versus: the pack and the recomp hooks (code; `tools/stageimport/moa_stage_pack.py`)

**What changed from the §5 plan.** Moving MoA's own stage code files over does not work: MoA's AC and player
blocks are laid out differently (fields shift by 8 bytes, e.g. +0x398 → +0x3A0; player block 1 is `0x80045198` on
MoA, `0x800424E8` on PP), so a moved file would read the wrong fields. Instead every MoA stage runs **PP's own stage
code**, taken from a **donor stage (PP 20)**, with only its type table changed.

**Why the donor works (checked by `--check`, all four engines, every PP stage 20–39):**
- A stage code file is 8 handler words (+0x00…+0x1C, all point at a "return" stub) and a **type table at +0xA0**: one
  word per object type in the data file, pointing at that type's set-up routine (0 = none).
- Every set-up routine on PP is one shared routine per object kind: area box (class 249), sound box (247) and
  swaying scenery (class 40). Same instructions and same installed handlers on every PP stage, per engine.
- MoA's picked stages only ask for set-up on classes 247, 249 and 56. MoA 29's class 56 runs the same set-up
  routine as PP 20's class 40 (same shape), so class 56 gets the donor's class 40 routine. One of its handlers
  differs on MoA (167 instructions against PP's 138): **a guess**, see test 369.
- The donor files have 32 free table slots; the MoA picks use at most 5 types.
- Not covered by the donor (none are MoA picks): PP 27/28 class 246, PP 30/32 class 0, PP 31 class 34, PP 37 class 245.

| MoA stage | Recomp stage | Object classes by type | Set up on MoA | Sprite pool | Replay camera |
|---|---|---|---|---|---|
| 20 | 40 | 220, 241, 249 | 249 | 56 | 0 |
| 21 | 41 | 241, 249, 250 | 249 | 56 | 0 |
| 22 | 42 | 230 | none | 56 | 1 |
| 24 | 44 | 241, 247, 249, 250 | 247, 249 | 56 | 0 |
| 26 | 46 | 230 | none | 56 | 1 |
| 28 | 48 | 247, 249, 250 | 247, 249 | 56 | 0 |
| 29 | 49 | 56, 230, 248, 250 | 56 | 56 | 1 |
| 32 | 52 | 230, 241, 247, 249, 250 | 247, 249 | 24 | 1 |

**The pack** (written on the player's PC into `content/pp-stages/`, never into the repo), for each pick, with
n = 40 + (s − 20): `a1-e<n>.bin` (MoA RTIM s), `a2-e<5n+4>.bin` (MoA FDAT 5s+4 without its first 80-byte chunk,
padded to whole sectors), `a2-e<5n+k>.bin` for k = 0–3 (donor code, type table pointed by class), and
`moa-stages.txt` (two numbers per stage, below).

**Two PP tables stop at stage 39.** Both are read by small routines the recomp now does itself for 40–52, with
MoA's own value for the stage (read from MoA's engines by the pack maker):
- **Sprite pool** (versus `0x8007FCF8`, table `0x8008ADE8` u16 → `0x800893EA`, then 256 slots of 0xE0 bytes from
  `0x801DA47C` get −1 at +6; replay twin `0x8007FF78`, table `0x8008B03C` → `0x8008963E`, slots `0x801CA514`).
  MoA's twin: FDAT 209 `0x800881D0`, table `0x800936F4` (MoA engines load at `0x80050DD8`). The mission engine
  has the same routine (`acg_mission_files.c`).
- **Replay camera cycle** (replay `0x800751E4`, u8 table `0x80088BCC`, counter `0x801CA4C4`): unless either AC has
  flag bit 20 at player block +0x258, the counter goes up by one; kind 0 wraps at 3, kind 1 jumps 2 → 3 and wraps
  at 5. MoA's twin: FDAT 211, table read at `0x8007D33C`, table `0x800913CC`; MoA adds a kind 2 (2 → 0) that no pick uses.

**Recomp loads** (`game/acg_stage_files.c`), by loader return address, stage byte 40–52 and stage listed in
`moa-stages.txt`: versus RTIM `0x8004DFBC`, code `0x8004E0BC`, data `0x8004E0DC`; replay RTIM `0x8004DEE4`, code
`0x8004DFE4`, data `0x8004E004`. Size limits: code 8 KB, pictures 256 KB, data 512 KB (PP's largest are 244 KB and
508 KB; the MoA picks are at most 212 KB and 244 KB).

**SELECT MAP:** the arrows now run 20–29, the built 30–39, then the MoA stages in the pack (40–52), and wrap. The
preview for 40+ would be MENU_TIM n + 32 (72–84 are paint colour sets, not stage pictures), so the game's load is
skipped and the hook shows the pack's `preview-<n>.tim` instead (2026-12-17):
- **Data.** MoA's own SELECT MAP picture for stage s is MoA MENU_TIM 10 + (s − 20) (`menus-screens.md`, MoA VS
  menu). Both discs' pictures are 8-bit TIMs with 256 colours at VRAM (0, 506) and the picture at (896, 0), 100
  rows; PP's are 50 halfwords wide (100 pixels, all 20 of PP's stages 20–39, `--check`), MoA's 52 (104 pixels). The
  pack maker cuts one halfword (2 pixels) off each side so the MoA picture fills exactly PP's spot and nothing
  next to it in VRAM is touched. Written on the player's PC like every other pack file.
- **Code.** The preview routine `0x800A777C` waits for the picture queue (`0x8004F860` busy, `0x8004F690` once),
  then queues MENU_TIM byte + 32 (`0x8004F4D4`, archive 4). The queue's finish callback `0x8004F900` and PICTURE
  `0x8004EA2C` both upload with **`0x8004EA78` (TIM in RAM → VRAM)**, then DrawSync `0x8002D27C`. For 40+ the
  hook does the same wait, puts the file in a menu buffer (`0x8004F0C4` / free `0x8004F114`), calls `0x8004EA78`
  and DrawSync. Without the file (older pack) the last picture stays, as before.
- **Names:** PP's SELECT MAP shows no stage names (picture only, which is what the owner asked for), so none
  were added for 40+.
The menu takes a held arrow as a new press every few frames, and on the disc's stages the picture load in between
slows that down; with no load a held arrow flew past the MoA stages (seen in the sandbox), so a change away from a
MoA stage sooner than 180 ms after the last one is ignored.

**Sandbox run (2026-12-10, test disc image rebuilt from the packs, headless):** all 8 MoA stages load in versus
(pictures, code and data from the pack) and the fight runs (timer counting, both ACs standing on the stage, the
sky / floor of each stage as on MoA). SELECT MAP steps 20–29, 31–36, then 40, 41, 42, 44, 46, 48, 49, 52. Not run
yet: the replay of a MoA stage, area / sound boxes, Seabed's scenery (test 369).

**Not done yet:** MoA's light sets (§4, only the fog value of set 1 differs). Arena and link: §8b.

## 8b. MoA stages in the arena and in link play; replay; Seabed (code; 2026-12-17)

**In plain words:** the arena and link-play engines load a stage exactly like versus, so the same pack files serve
them (the pack already had the arena and link code files, k 2 and k 0). They also have their own copies of the two
small per-stage lists that stop at 39, and the recomp now answers those for 40–52 too. All four engines load at
the same place (FDAT file offset + `0x800490D0`).

| Engine | Stage byte | Picture / code / data load (`jal` loader) | Code to | Sprite pool routine → out, slots | Camera routine, counter |
|---|---|---|---|---|---|
| 204 versus | `0x8008F5B0` | `0x8004DFB4` / `0x8004E0B4` / `0x8004E0D4` | `0x8008F5D0` | `0x8007FCF8` → `0x800893EA`, `0x801DA47C` | none |
| 206 replay | `0x8008F808` | `0x8004DEDC` / `0x8004DFDC` / `0x8004DFFC` | `0x8008F828` | `0x8007FF78` → `0x8008963E`, `0x801CA514` | `0x800751E4`, `0x801CA4C4` |
| 205 arena | `0x800956D0` | `0x8004E7B0` / `0x8004E8B0` / `0x8004E8D0` | `0x800956F0` | `0x80085068` → `0x8008F506`, `0x801DBAF4` | `0x800771C8`, `0x801DB830` |
| 203 link | `0x80090490` | `0x8004E55C` / `0x8004E658` / `0x8004E678` | `0x800904B0` | `0x80080FD8` → `0x8008A676`, `0x801CB19C` | `0x80075FE0`, `0x801CB14C` |

Tables (u16 sprite pool / u8 camera kind, indexed by stage): arena `0x80090F04` / `0x8008DCE8`, link `0x8008C074` /
`0x80089C04`. For 20–39 every engine's tables hold the **same values** (checked 2026-12-17), so the pack's one value
per stage (read from MoA's versus / replay engines) serves all four. Past 39 they read unrelated bytes (e.g. 209
as a camera kind), which is why the hooks are needed. Each engine copies its stage byte from player block +0x25D
(`0x80042745` P1 / `0x80042AED` P2 by a flag) as it starts; the arena's other stage read (`0x800822C8`) only tests
for stage 28. Every other read of the four stage bytes is one of the loads above.

**Recomp** (`game/acg_stage_files.c`): one table of the four engines; arena and link serve only 40–52 (their 30–39
files are the disc's). Link play is served during netplay too (it is two machines by nature: both need the same
pack); versus, replay and arena stand aside during netplay as before.

**Picking a MoA stage in the arena:** not designed yet (owner's call: which rank fights where). For now a test
switch like versus: `content/pp-stages/arena-test-stage.txt` with a stage number makes every arena fight use it.
Both test switches now also write player block +0x25D, because the replay engine reads the stage from there:
before this, a versus test-switch match replayed on the menu's stage (seen in the sandbox).

**Seabed (MoA 29) class 56 compared with PP 20 class 40** (MoA arena file FDAT 147 `0x8009F798`, PP FDAT 102
`0x80095E2C`): the set-up routine is the same instruction for instruction (MoA's unmatched exe call `0x8002C0F4`
is PP's `0x8002CC30`, a random number: `& 0x1F`). Three of the four handlers it installs are the same length and
shape. The fourth (MoA `0x8009F234`, 167 instructions; PP `0x8009593C`, 138) differs in two ways:
- **Turn:** MoA turns the model by **+0x400** (a quarter turn) where PP turns it by **−0x400**. The pack maker now
  writes +0x400 in the donor's copy for a stage whose swaying scenery is class 56 only (one word, found once per
  file: `addiu a1, a1, -0x400` → `+0x400`, all four k). `guess` that this makes the sway match MoA; test 371.
- **Touch test:** MoA's handler also calls arena `0x80073B64` (a collision test; PP's nearest is `0x8006BE84`, which
  lacks MoA's third test `0x80093EF0`) and, when something touches it, calls the object's own handler at record
  +4 with the halfword at file `0x8009F8AE`. PP's class 40 has none of this, so on our build touching Seabed's
  scenery does nothing. Not built: it would mean writing new code into the donor file; left for after test 371.

**Sandbox run (2026-12-17, test image, headless):** Seabed (49) picked in SELECT MAP (Left from 20 → 52 → 49; before the preview change of the stacked PR #99, whose own first-Left fix replaces the one tried here),
versus fight runs; its replay (START on CONTINUE?) loads picture, replay code (k 3) and data from the pack and
plays on Seabed. Arena with the test switch on 49: fight against rank 49 runs on Seabed (AI attacks, AP drops), and
the arena's own replay reloads Seabed. Versus on Snow Bunkers (52): loads, sprite pool 24 written. **Not run:**
link play (Link Versus is ladder 0.5, not built yet); the replay's view change (○ changed nothing on PP's own
stage 20 either, so the sandbox's pad input doesn't reach it; can't tell the camera hook works from here).

## 8c. Picking the arena stage, MoA stages included (code; 2026-12-17)

**In plain words:** Phantasma already lets you pick the arena stage: in the window with the stage picture just
before an arena fight, Left / Right step through 13 stages. The owner wants the MoA stages there too, for any
arena fight (either ladder). Now the list goes on past those 13 into each MoA stage in the pack, with MoA's own
picture, and the fight loads the one picked.

- Window (FDAT 201): opened by `0x800B064C`, run each frame by `0x800B08E0`. Right (pad bit `0x2000`) adds 1 to the
  index **`0x8003BCD4`** and wraps 13 → 0; Left (`0x8000`) takes 1 and wraps −1 → 12; then `0x800B0CC4` queues the
  picture MENU_TIM table[index].1 + 0x34. ○ (`0x20`) puts back the index kept at window task +0x7C +0x48; ×
  (`0x40`) goes on. The launch (`0x800B147C`) writes table[index].0 to both player blocks +0x25D.
- Table **`0x800BD6D4`** has **13** pairs, not 12: 20, 23, 24, 25, 28, 29, 30, 32, 33, 34, 35, 36, **39**. (data)
- Recomp (`acg_stage_files.c`): a frame hook notes the index; the picture hook (only for the arrow call, `ra
  0x800B09E8`) sees where the game stepped. Wrapping off either end steps into the MoA stages (Left from the first
  entry → the last MoA stage; Right from the last → the first); while a MoA stage is picked the game's index stays
  parked, the pack's picture (`preview-<n>.tim`, PR #99) is shown, and stepping off the MoA end goes back into the
  game's list. The arena's first stage load then uses the pick (stage byte and both +0x25D, as the test switch),
  once. Opening the window starts again from the game's own entry. A held arrow gets the same 180 ms brake as
  SELECT MAP (first sandbox run: one press went 52 → 40).
- No compatibility fallback was needed: every MoA stage loads in the arena engine from the pack (§8b).
- Sandbox (2026-12-17): rank 49 fight; Left from stage 20 → Snow Bunkers (52) → Seabed (49) →
  Red Dusk Town (48), pictures right; Right ×3 back to 20; Left ×2 to Seabed, × → the fight runs on Seabed.

## Tests (added to `ROUND1.md`)

- **#360** (needs the owner's PC): after the PP-stage step, versus on Snow Town (PP 35): both ACs start at the
  table-4 spots facing each other, the arena's sound boxes hum, no crash on exit.
- **#367**: versus on Abandoned Factory (PP 32), Chrome Test Lab (34), Snow Town (35) with the built files: the
  stage loads, both ACs start at the table-4 spots, area boxes and sound boxes work (32 / 35), no crash on exit.
- **#366**: MoA Pillar Hall (22) through the pack: lit like MoA (set 0 and 3 are shared), area boxes absent on purpose.
- **#368**: MoA Snow Bunkers (or Dark Warehouse / Seabed) once MoA stages load: compare the far distance with
  ACR or MoA. Same look = PP ignores the fog value, nothing to carry over.
- **#369**: each MoA stage 40–52 in versus through the pack (§8): loads, both ACs start where they do on MoA,
  area / sound boxes work (40, 41, 44, 48, 52), Seabed (49) scenery moves, the replay plays.
- **#364**: versus on Sundown Desert (PP 31) with the file `arena_to_vs.py --stage 31 --from-link --replay` builds:
  loads, both ACs start at the table-4 spots, stepping out of the play area works as on other stages, replay plays.

## Open

- Engine *data* addresses inside MoA's stage code files (lui / addiu); MoA's load address for each k.
- Does PP's stage draw use the light set's fog value (+0x2A)? Where the copied sets live in PP RAM.
- MoA 29's unmatched exe call `0x8002C0F4` and the two 0.571 matches.
- What class 220 (MoA 20) and class 56 (MoA 29) do; what start-record +0xE is.
