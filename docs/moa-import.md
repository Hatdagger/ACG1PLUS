# Master of Arena missions on Phantasma: build side

Master of Arena (MoA) missions running on Phantasma's missions engine, the same way AC1 missions do
(`ac1-import.md`). Research behind it: `research/missions/moa/` (`last-seven-needs.md`, `pilot-unsorted-spots.md`,
`drop-ship.md`) and the cross-disc tables in `research/xdisc/`.

**Status (2026-12-10):** missions 15 and 0 convert with nothing undecided. Mission 13 has 6 open spots (below).
The game side loads a MoA pack beside the AC1 one. **Both play in the sandbox** (below).

## Sandbox run (2026-12-10)

Linux build from this branch in a throwaway copy (test disc from the packs), pack made with `--missions 15,0`,
game started headless (`ACG1PLUS_START=new`, `PSX_DEBUG_SERVER=1`), driven by pad input and screenshots:
New Game → hub → MISSION → first Phantasma mission, which the test switch turns into the MoA mission.

**Fixed on the way:** the first m15 run crashed right after the start. MoA's effect records (smoke puffs and
the like) are 4 bytes longer than Phantasma's, and m15 wrote a smoke puff's size into what Phantasma uses as
the puff's per-tick routine. The converter now moves effect-record fields too (`fx_field` in `moa_code.py`,
from three engine routines that are the same on both discs apart from these offsets).

**Checked (seen on screen / in the log):**
- the pack is found, the test switch fires, engine missions 35 (m15) and 20 (m0) load from the pack;
- m15: the desert map and the big flying ship are drawn, the HUD is up, the AC moves and fires (ammo counts down),
  no crash over a minute of play;
- m0: the tunnel map is drawn, MoA's own radio line shows with the name bracket right
  ("<Lana Nielsen> As this is your first job..."), the AC moves through the tunnel.

**Not checked:** fighting to the end (results, money), enemies firing back, cutscenes (skipped by the converter),
the 38 → 39 chain, music and voices (the test disc has none), speed with the background compiler (not available
in the sandbox, so the mission code ran in the slower interpreter).

## In plain words

- A **converter** on the player's PC reads their own MoA and Phantasma discs and writes a pack of
  Phantasma-ready MoA mission files into the game folder (`RecompData/content/moa/`). Nothing from the discs goes
  on GitHub.
- It **refuses** a mission while anything is unsure, and lists why.
- **Engine numbers:** MoA mission + 20 (mission 15 = engine mission 35). AC1 stays at slot + 50.
- **Messages:** the common file carries MoA's message blocks, so MoA missions keep MoA's own line numbers. The
  engine's few fixed lines are pointed at MoA's numbers when a MoA mission runs (155 → 157, 171 → 155, 151 → 151).
- **Chain:** MoA's Enter Factory → Final Mission (38 → 39) is in the chain table.
- Until MoA has its own mission list, a **test switch** makes every Phantasma mission you pick run one MoA mission.
  If both the AC1 and MoA switches are on, AC1 wins.

## Making the pack (for testing)

    python3 -I tools/moaimport/moaimport.py --moa "<MoA .cue>" --pp "<Phantasma .cue>" \
        --out "<game folder>/RecompData/content" --missions 15,0 --test-mission 15

- `--missions` picks missions (MoA numbers 0-19). Missions that don't convert are listed and skipped.
- `--test-mission N` turns the test switch on (writes `content/moa/test-mission.txt`); delete that file to stop.
- `--check` converts and reports without writing.

The game looks in `RecompData/content/moa/` (or `$ACG1PLUS_CONTENT_DIR/moa/`). Log lines start with
`[acg missions]`.

## What's in it

| Piece | Where | What it does |
|---|---|---|
| Converter | `tools/moaimport/moaimport.py` | writes `content/moa/`: per mission `a2-e<5k>.bin` code, `a2-e<5k+4>.bin` map, `a1-e<k>.bin` pictures; `a2-e200.bin` common file; `values.bin`; `pack.txt` |
| Mission code | `tools/moaimport/moa_code.py` | moves the code from MoA's 0x800A0DD0 to Phantasma's 0x80097A38, points calls and data at Phantasma's engine, moves object and player-block fields |
| Map, common file, values | `tools/moaimport/moa_data.py` | drops MoA's extra front model list, clears MoA-only surface flag 2, hidden parts; common file = Phantasma's plus MoA's message blocks and sound ids; MoA's per-mission values |
| Loader | `game/acg_mission_files.c` | serves both packs (`ac1`, `moa`) through the same file hook |
| Chain + test switch | `game/acg_mission_chain.c` | 38 → 39; MoA test switch |

## What the code converter decides, and why

- **Engine calls and data** use the MoA → Phantasma tables in `research/xdisc/`. Low-confidence pairs are refused
  unless checked by hand (`CHECKED_LOW` in `moa_code.py`, each with its reason).
- **Object fields** (MoA objects are 376 bytes, Phantasma 368) use `struct-ac-object.tsv`, with hand fixes where the
  table's pairing was wrong (`FIELD_FIX`, each with the routine pair that proves it).
- **Which register holds an object** comes from `tools/mapping/missions/moa_mission_types.py`; spots it can't
  decide are settled by hand in its `HAND` table.
- **Player block:** MoA's sits 8 bytes earlier from +0x8 on. Its first 8 bytes are four 16-bit pad words; Phantasma
  has four 32-bit ones there (same routine on both engines), so those offsets double and the load or store widens.
- **Code nothing points at** is left as it is (it never runs); the report counts it.

## Stand-ins and limits

- **Cutscene calls are skipped** (`SKIP_CALLS`): Phantasma's cutscene runner reads its records differently.
- **No verify pass yet** like AC1's: the converter checks each spot it changes, but doesn't re-read the result.
- **Effect records:** offsets +0x11..+0x15 are refused (the 4 extra MoA bytes sit somewhere in there).
- **m3 and m4** are refused by the map step (their front model list isn't empty); **m8** carries hidden part 212
  (WX-ED2), whose Phantasma number is undecided.
- **m0's effect spawner** (0x8008D914): same as Phantasma's for effect kinds 0-18. MoA adds kind 19. m0 passes a
  byte from its event records; that it never passes 19 is not checked yet.

## Mission 13: what's left (6 spots)

- 3 calls to engine routines only MoA has: 0x8007B354 (AP damage level) twice, 0x8005CCF0 (screen rectangle) once.
  These need small replacements on the game side.
- 2 calls to 0x80053320, whose Phantasma twin 0x8004B80C takes its arguments in a different order.
- 1 spot (0x800A4214) reads placement records through MoA's global block 0x801E65E8 at +0x160. Phantasma's
  placement records sit at a different distance from that block (likely +0x580: 0x801DFC60 → 0x801E01E0, medium
  confidence). Needs a check before it's turned into a rule.

(The 23 field spots in 0x800A1CD8 and 0x800A2D14 are settled: both routines get the object in a0, by reading
how they are handed over; `ROOTS` in `moa_mission_types.py`.)

## All 20 missions today (open spots per mission)

| Converts | 0, 15 |
|---|---|
| Few spots | 12 (6), 13 (6), 2 (11), 1 (28) |
| 100+ spots | 3, 4, 5, 6, 7, 8, 9, 10, 11, 14, 16, 17, 18, 19 |

Most of the large counts are object fields in routines the type pass can't place yet, as in m13 before `ROOTS`.
