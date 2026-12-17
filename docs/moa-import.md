# Master of Arena missions on Phantasma: build side

Master of Arena (MoA) missions running on Phantasma's missions engine, the same way AC1 missions do
(`ac1-import.md`). Research behind it: `research/missions/moa/` (`last-seven-needs.md`, `pilot-unsorted-spots.md`,
`drop-ship.md`) and the cross-disc tables in `research/xdisc/`.

**Status (2026-12-17):** missions 0, 1, 2, 5, 8, 10, 12, 13 and 15 convert with nothing undecided (5, 8 and 10 load and run in the
headless test run, see their section). The type pass now places almost
every object field by itself (2,201 undecided spots across the 20 missions → 117; 256 once the switch-table walk
found much more live code), so most missions are down to a handful of shared engine questions (table below).
The game side loads a MoA pack beside the AC1 one. **m1 plays in the sandbox** (below).
m15, m0, m13, m12 and m2 play in the sandbox too (runs below).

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
- **Addresses inside an object** (`addiu` on an object register) move like the field at that offset; accesses
  through a pointer into the middle of a pool object are re-based the same way (both 2026-12-17, see mission 13).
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

**Fixed (m13, 2026-12-17): the four MTs vanished.** They were not dropped by ships (the earlier note here
guessed that): they stand on the ground at placements 7-10, and from the moment they woke up they slid off the map
in a straight line at a steady speed, through the air or under the ground, until the engine removed them. Cause,
found by watching what wrote their position in the sandbox: the converter moved object fields only in loads and
stores. When the code takes the **address** of something inside an object (`addiu a0, s0, 0x6C`, the animation
block handed to an engine routine), the offset stayed MoA's, so Phantasma's mover was given a block 8 bytes into
the real one and stepped the MT with whatever numbers sat there. Two new rules, for every mission:

- **Addresses inside an object move like the field at that offset** (+0x6C → +0x64, +0xD4 → +0xCC; +0x8 and
  +0x10 stay). The type pass now also notes the register's type at such an `addiu`. m13: 33 spots, m0: 3, m15: 3.
- **A pointer into the middle of a pool object kept in a register** (m13 `0x800A4DE4`: slot 1 + 0x5C, then
  `lhu -0x26` for the object's +0x36 inside a loop): the old pass moved the pointer to Phantasma's +0x54 but left
  the offsets read through it, so the loop read the wrong fields. Now each access through such a register gets
  the offset from Phantasma's place of the pointer to Phantasma's place of its own field. m13: 5 spots (its point
  handler that tells units inside a box to react), m15: 5.

**Sandbox run after the fix:** the MTs walk on the ground (their height follows the floor), turn, close in on
the player's landing spot during the drop, shoot (the player's AP falls), take damage (one shot from 4000 to 0)
and blow up and are removed the normal way. The drop ship's hatch animation now gets its real block too. m15
(the big ship, lock-on, firing) and m0 (tunnel, enemies lock on and attack) re-run with their changed spots: no
crash. Screens: project files `moa-import/moa-m13-mts-attack.png`, `moa-m13-mt-destroyed.png`.

**Not checked:** killing all trucks (the win path) and the gunship; that the AP-level routine's result shows on
screen (it feeds an object field the mission reads later); speed with the background compiler.

## Mission 1 in the sandbox (2026-12-17)

Linux build in a throwaway copy (test disc from the packs), pack `--missions 1,0 --test-mission 1`, driven by pad
input, screenshots and RAM reads over the debug port.

- **First runs failed at once** (results screen, no reward). Read from RAM: the player started at height 506 inside
  the submarine's hull, below the sea line of m1's fail rule (height above 256 = fell into the sea), so the mission
  failed itself on its first tick. In MoA the intro cutscene raises the lift the player stands on; the converter
  skips cutscenes, so the lift never moved.
- **Fix: a stand-in for the intro** (`CUTSCENE_STANDINS` in `moa_code.py`): our routine sends the two section
  commands the cutscene sends (hatch 57 open, lift 58 up, as the dispatcher's kind 10 does), holds the fail rule
  for the 120 ticks the lift takes, and keeps the player counted inside the combat area meanwhile (the engine's
  out-of-area test would otherwise end it with 0x101: the cutscene normally holds that test).
- **Now:** the lift carries the player from 617 up to -256 onto the deck, the fight starts (HUD, night sea, the
  cruiser alongside, enemies on the radar), the AC moves and fires, no crash over a minute.
- **Not checked:** the guns attacking, the win (all three guns down, then standing on the hull), the hull-loss end,
  the radio lines the intro would show (22-24, skipped with it).

m0 was played again after the 6 address fixes: the tunnel, the HUD, Lana's radio line, moving and firing all fine.

## Type pass: how it places fields by itself (2026-12-17)

`tools/mapping/missions/moa_mission_types.py` decides, for every load / store, what kind of record the base
register points at. Before, it only followed what callers hand over; now it also looks at what a routine **does**
with a value. Every new rule was checked against the old result: no spot the old pass had decided changed, and
none contradicts a `HAND` row. Missions 0, 13 and 15 come out byte for byte the same (m0 apart from the fix below).

- **Engine routines that take an object** (`ENG_ARG`): 33 engine routines are always handed one kind of record in
  a0 (counted over all 20 missions, no call disagrees; for the object ones the engine code reads offsets only an
  object has). A value passed to one of them is that kind of record everywhere else it is used.
- **Values, not just registers:** each register value gets an id (the instruction that made it, or "argument n of
  routine r"), so evidence found at one use (passed to the target picker, say) types all other uses of it.
- **Arguments 5-8** (on the stack) are followed into the routine, so a routine handed over as the 6th argument and
  passed on to the engine's per-tick setter is known to get the object (what `ROOTS` did by hand for m13).
- **Routines that start with argument spills** are no longer also counted as starting at their `addiu sp`, which
  had hidden the callers' agreement.
- **Object +0x110** holds either the mission's own counter or a pointer to a record inside the mission file (the
  enemy AC record). Loaded and used as a base it's that record (offsets stay). Only switched on per mission after
  every store into +0x110 is checked to be zero, a small number, a counter step or an address in the mission file;
  the engine's own object routines never touch it.
- **Array + index:** a fixed array start plus a computed index is an element of that array (object pool, map
  sections, event points, placements); other engine tables are checked below.

## Converter checks added (2026-12-17)

- **Addresses carried past a branch target:** the straight-run address finder forgot a register's address at
  every branch target, so a load / store after one was never checked. These are now checked like any pointer use.
  **This fixed 6 wrong addresses in mission 0** (player block fields +0x28E, +0x292 x2, +0x294 and the pad word +4,
  and object 0 +0x12 reached through the type block): before, they read the wrong spot on Phantasma.
- **Indexed engine tables:** table + computed index is accepted when the table pairs at high / medium confidence
  and the reached part sits in the same shift (a run of globals, or the nearest pair below it).
- **One record, one shift:** an offset from a well-paired base is kept when every globals row between has the same
  shift (m1's record at 0x800A0DB0, +0x18 / +0x1A).
- **Pool made from placement records:** m1 reaches the object pool as placements + 0xB00; the index * 376 rewrite
  now sees that as next to the pool (Phantasma's distance is 0x2C00 and the address is moved like any pointer use).
- **Dropped stores** (`DROP_STORES`): m1 sets the player object's MoA-only +0x42 to 0x10 under water and 0 above;
  Phantasma has no such field and nothing reads it, so the two stores become nops.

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

## Missions 5, 8 and 10 (2026-12-17): convert and run in the test run

All three share one block of enemy-AC code, so the same few answers settled them. All three pass the headless test
run (`tools/testrun/testrun.py run --only moa:5,8,10`, sandbox build of this branch): the mission loads from the
pack, the game keeps drawing through 20 s of walking and firing and 10 s idle. Seen in the pictures: m5 opens with
the drop ship and ends up in a fight (lock-on, "DAMAGED", AP falling); m8 shows the HUD and radar in the dark
cavern; m10 shows the HUD, a lock-on and Lana's radio line ("It looks like the ship came to rest vertically").
m10 failed once when three games ran at the same time (the menu presses landed on the SYSTEM screen, the mission
was never picked) and passed on its own. **Not checked:** enemy ACs firing each weapon, a win, m5's Stalker
entrance, results.

- **0x8008FA6C (start a flying effect; 3 calls per mission, 43 over all 20):** read side by side with Phantasma's
  0x80086C50. It needs no routine of our own. MoA's takes a 9th word and has two more kinds (11, 12); Phantasma's
  behaves as if the 9th word were 0 and knows kinds 0-9 (those table rows are byte for byte the same). So a call
  is the same on both engines when its kind is a constant 0-9 and its 9th word is 0. The converter now checks
  exactly that at every call (`fa6c_call`) and refuses any other call. m5 / m8 / m10 use kinds 1, 2, 3 with 0.
- **0x80073154 (hit test along a line):** the same case as m12's 0x800730A4: Phantasma's twin lacks only MoA's third
  check against flagged effect records (`CHECKED_LOW`).
- **0x800907D0 (MoA-only):** sets one bit in a MoA save-data byte (a0 = 0x10). Phantasma's save has no such byte, so
  the call is dropped (`SKIP_CALLS`). **Stand-in:** whatever MoA's menu does with that bit doesn't happen.
- **Engine tables 0x800968B8 (cannons), 0x80097DCC (energy streaks), 0x80096858 (launchers):** compared byte for
  byte with their low-confidence pairs (`DATA_SAME`). Cannon rows 0-9 and launcher rows 0-10 are the same; MoA has
  two more streak rows (5, 6) than Phantasma's 0-4. The enemy AC records in the three files pick only shared rows
  (m5: model shot + launcher row 0; m8: bullets 0 / 2, launcher 9, cannon 4; m10: streak row 1).
- **Pool end bound:** the hit-test callers keep a result only if it lies inside the object pool, compared against
  pool + 15 x 376. Now rewritten to 15 x 368 when it follows the pool address.
- **Fields:** the hit object's +0x74 (`OBJ`), two reads through the unit's mission-file record (`MREC`), and in
  m5 / m10 the unit step routines whose object register the type pass loses across a 9-way switch (`HAND` rows).
- **m8's hidden part WX-ED2 (212):** a MoA back weapon with no Phantasma number yet (`moa-parts.md`: Phantasma's
  back-weapon table is full). **Stand-in:** the pickup point is taken off the map (`NO_HOME_PART` in `moa_data.py`).
- **m5's film** is not at the start (m5 starts from the drop ship like m13): it plays when Stalker comes in
  (mission state 0xA0). It opens the two hatch doors (sections 182, 183, command 1) and starts the lift Stalker
  stands on (181, command 0), and shows radio line 99. **Stand-in** (`CUTSCENE_STANDINS`, `m5_stalker_in`): our
  routine sends the three section commands and returns; the line and the camera work are left out. Converted, not
  reached in the test run.

Missions 0, 1, 2, 12, 13 and 15 come out byte for byte as before.

## All 20 missions today (open spots per mission)

| Mission | 2026-12-10 | now | of which object fields |
|---|---|---|---|
| 0, 1, 2, 12, 13, 15 | 0 / 28 / 11 / 6 / 6 / 0 | **converts** (counts below are from before the switch-table walk) | |
| 5, 8, 10 | 116 / 112 / 132 | **converts**, runs in the test run | |
| 14, 16, 18 | 123 / 227 / 227 | 20-21 | 2 |
| 9, 11 | 155 / 138 | 22 | 5 / 2 |
| 19 | 169 | 26 | 4 |
| 17 | 239 | 31 | 2 |
| 6 | 170 | 36 | 2 |
| 7 | 211 | 47 | 8 |
| 3, 4 | 188 / 169 | 58 / 67 | 35 / 42 |

**What blocks most of them now is shared engine work, not fields.** Missions 5, 8, 10 (and most others) stop on
the same few things: engine tables 0x80096858 / 0x800968B8 / 0x80097DCC paired only at low confidence; the routine
0x8008FA6C (43 calls) whose Phantasma twin 0x80086C50 takes one argument fewer, has no kind 11/12 branch, and
writes a record 4 bytes shorter (read side by side 2026-12-17, so it needs a small stand-in, not a pairing);
0x80073154 (low pair); MoA-only 0x800907D0. Settling those few unlocks about ten missions at once.
