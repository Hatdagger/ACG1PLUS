# Master of Arena missions on Phantasma: build side

Master of Arena (MoA) missions running on Phantasma's missions engine, the same way AC1 missions do
(`ac1-import.md`). Research behind it: `research/missions/moa/` (`last-seven-needs.md`, `pilot-unsorted-spots.md`,
`drop-ship.md`) and the cross-disc tables in `research/xdisc/`.

**Status (2026-12-17):** missions 15, 0, 13, 12 and 2 convert with nothing undecided.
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

## Mission 13 (2026-12-17): converts

All six open spots settled; m13 converts with nothing undecided.

- **AP level 0..5 (MoA 0x8007B354, twice) and texture scroll start (MoA 0x8005CCF0, once)** exist only in MoA's
  engine. Each call now goes to a small routine of our own that the converter puts after the end of the mission
  file (`MOA_ONLY` in `moa_code.py`; written fresh, not copied). The AP one reads the object's max AP, which sits
  at +0x16C on MoA and +0x164 on Phantasma (checked: Phantasma's spawn 0x80076880 copies placement +0x1A there).
  The scroll one hands the call to Phantasma's own starter 0x800550A4, which takes its arguments in another order
  and divides the width per kind, so ours passes the width multiplied back (kind 1: x4). m13 uses kind 1 only.
- **0x80053320 (play a sound effect)** was listed as "arguments in another order". Read side by side, they're
  not: the twin 0x8004B80C keeps them in other saved registers, but uses each one the same way. Only difference:
  MoA won't start the same sound twice in one tick. Accepted (`CHECKED_LOW`).
- **Placement read at 0x800A4214** goes through the object-type block (MoA 0x801E65E8 = PP 0x801DFC60). The
  placement records follow it at +0x160 on MoA and +0x580 on Phantasma (MoA has 8 type records, Phantasma 32;
  both 44 bytes). New hand type `TYPEPLC`: such reads get +0x420.
- **New fix for every mission: object index x 376.** MoA code turns an object number into an address with five
  shift/add instructions that make x376 (MoA's object size). The converter only knew `addiu 376` steps, so these
  stayed x376 on Phantasma (368): any object but the first would be read at the wrong place. Now rewritten to
  x368 when the object pool is nearby (same five instructions, two shift amounts swapped). **This also changed 3
  spots in m0**, which already "played" because its scene starts with object 0.

**Sandbox run (2026-12-17)**, same recipe as above, pack `--missions 15,0,13 --test-mission 13`:
- m13 loads from the pack, the drop-ship intro plays, then the night map with HUD; the AC moves, boosts, fires;
- the three trucks drive their route (the slot table shows our scroll routine filled slot 0 the MoA way, and its
  offset counts up each tick);
- trucks take damage, shoot back, and are destroyed (two killed; AP set low by hand to speed the test up, and the
  AC moved next to them by hand). Trucks that reach the end of the route end the mission with no reward, which is
  MoA's "a truck reached the tunnel";
- m0 after the x368 change: tunnel, radio line, the four enemies appear and lock on; no crash. m15's file is
  byte-identical to before; m0's differs only in the 6 shift words.

**Converter fix found by the m12 / m2 work (2026-12-17):** routines reached only through a switch table were
treated as never run and left unconverted. Now the live-code walk follows switch tables (also tables found late,
and case labels that open with a load), and the type pass carries the registers into each case. m13 has no
unconverted field spots left (was 54); m0 / m15 still convert.

**Open (m13):** the four MTs the drop ships carry are let go near z -15,500 to -17,500, fall, and are removed the
moment they touch the ground (object slot cleared about a second after release). Seen the same before the
switch-table fix, so it is not from it. Next to read: what removes them on landing (the MT state routine
0x800A35A8 reads the on-ground flag +0x36 bit 0x10, then switches on state +0x45 = PP +0x3C), and the drop
ship's let-go keys (`research/missions/moa/drop-ship.md`).

**Not checked:** killing all trucks (the win path) and the gunship; that the AP-level routine's result shows on
screen (it feeds an object field the mission reads later); speed with the background compiler.

## Missions 12 and 2 (2026-12-17): convert

**Mission 12** ("Assist MTs") and **mission 2** ("Destroy Berserk MTs") convert with nothing undecided.
What each open spot was (reasons are beside each row in `moa_mission_types.py` and `moa_code.py`):

- **Shot hit test** (both): MoA 0x800730A4 = Phantasma 0x8006B334, read side by side. The first two checks are
  the same; MoA adds a third one (shots can also hit some flagged effect records, MoA-only 0x8008E3C0). The mission
  code only asks "hit or not", so the stand-in is: those effect records can't be shot (`CHECKED_LOW`).
- **AP level and screen scroll calls** (m12 twice, m2 once): the MoA-only stand-ins from mission 13.
- **Fields** (m12 3, m2 9): a target slot and MT fields through a known object; reads through the event-point
  table and a boot-program byte table whose gaps are the same on both games (left as they are); two m2 placement
  flags through the object-type block (`TYPEPLC`); two message-ring reads (`MSG`).

**Bug found in the sandbox and fixed (all missions):** the converter decides which code can run by following
calls and pointers. It never followed *switch tables* (a list of jump targets the code picks from), so routines
handed out only from inside a switch counted as "never runs" and were left unconverted. The engine does run them:
in m12 the MTs' step routines read MoA field positions on Phantasma objects, and every MT slid along and sank
through the floor. Now switch tables are followed (`descend` in `moa_mission_refs.py`). m0, m2 and m15 still
convert unchanged; m12 and m13 needed their MT routines typed (`ROOTS`). The type pass now carries what it
knows into switch cases, so spots inside them need no hand rows.

**Sandbox run** (headless, test disc, test switch, as above):
- m12: city map at night, HUD up, the AC moves and fires. All 9 MTs load (6 enemy, 3 allied). After the fix the
  MTs run their own code: each picks a target (enemies go for the allies or the player, allies for enemies), no
  sliding or sinking. No crash over several minutes.
- m2: indoor factory map, HUD, the AC moves and fires; MTs appear at the production-line spots over time; the
  routines with the hand-settled spots (MT step, placement flag loop, screen-scroll call) run every tick. No crash
  over several minutes.

**Not checked:** a fight to the end in either mission (driving the AC through the maps blind is slow, and the
MTs did not come into range in these runs, so no hits, AP-level calls or the shot hit test were seen working);
the production-line stop and gates in m2; results and money; music and voices (the test disc has none).

## All 20 missions today (open spots per mission)

| Converts | 0, 2, 12, 13, 15 |
|---|---|
| Few spots | 1 (28) |
| 100+ spots | 3, 4, 5, 6, 7, 8, 9, 10, 11, 14, 16, 17, 18, 19 |

Most of the large counts are object fields in routines the type pass can't place yet, as in m13 before `ROOTS`.
