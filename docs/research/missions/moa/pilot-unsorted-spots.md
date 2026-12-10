# Pilot missions 0 and 15: the unsorted object-field spots (2026-12-10)

The import plan (`docs/research/mapping/missions-import-pp.md` §7d) converts MoA mission code to Phantasma's
engine. Phantasma's mission object is 8 bytes shorter than MoA's, so every load / store at a moved offset must
know whether its base is a mission object (offset moves) or something else (offset stays).
`tools/mapping/missions/moa_mission_types.py` decides most spots by itself. The ones it couldn't decide are now
read by hand and written into its new `HAND` table, with the reason for each.

| Mission | Spots | Before | After |
|---|---|---|---|
| m0 Eliminate Fugitive | 70 | 12 undecided | **5 undecided** (7 decided: 4 object, 2 map section record, 1 message box) |
| m15 Destroy Giant Tank | 118 | 9 undecided | **0 undecided** (6 object, 2 a fixed engine address, 1 smoke-puff effect record) |

## Still needing a hand check (mission 0)

| Address | What it reads | Lead |
|---|---|---|
| `0x800A1FA4` | byte +0x10 of the record that a section controller's +0x2C points to (write) | +0x2C is cleared when the controller is set up (`0x800A27C4`) and later points at another record; a byte written at +0x10 of a mission object would land in an angle, so it is most likely another controller (offset stays). Confirm what fills +0x2C. |
| `0x800A2044` | the same, read | as above |
| `0x800A21BC` | the same, read | as above |
| `0x800A24C8` | the same, read | as above |
| `0x800A2F68` | byte +0x10 of the record the engine global `0x801D435C` points to | the global isn't in `globals.tsv`; find who sets it (likely the player's object, in which case the offset moves) |

One more item for the converter, from m15: the two "ABS" spots compute the engine address `0x801DFAC0`
(`0x801CFAB0 + 0x10000`, then +0x10), which `globals.tsv` pairs with Phantasma `0x801D4338` at **low**
confidence. It must be checked before m15 converts.

## Not done in this run

The MoA version of the mission adapter (`tools/ac1import/mission_code.py` does this for AC1), the file-load
redirect for engine numbers 20-39, and the mission rows are not built. Those come next, after the five spots
above.
