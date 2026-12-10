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

## m15's weak address, checked (2026-12-10)

The two "ABS" spots in m15 (`0x800A1858`, `0x800A2058`, the guns' sight routine) do this: take the **section
array's base** (`0x801CFAB0`), read the word at base + 0x10010 = the engine global **`0x801DFAC0`**, and compare
it with base + 0x3980 = **the record of map section 230**. So the global holds a pointer to a map section record,
and the guns check whether it is section 230.

- **The Phantasma address:** `globals.tsv` pairs `0x801DFAC0` with `0x801D4338` on one vote (low). Its
  neighbours in the same block are paired with the same shift (-46,984) on many votes: `0x801DFABC` (24, high)
  and `0x801DFAD8` (10, high). So `0x801D4338` fits the block. **Likely right, not proven:** a search of both
  engines' code for a direct use of the address found none (it is reached through the section base, as here), so
  no second instruction pair confirms it.
- **A trap for the adapter:** one base register serves both values, but they move by different amounts on
  Phantasma (section array `0x801CFAB0` → `0x801BC328`, a shift of -0x13788; the global → `0x801D4338`, a shift of
  -0xB788). Mapping the base alone would make the code read `0x801CC338`, the wrong place. The adapter must
  rewrite these two spots as: load the global from its own Phantasma address (`0x801D4338`) and compare with
  Phantasma's section array + 0x3980. The same pattern (section base + 0x10000 + n) should be searched for in
  every mission before it converts.

## Not done in this run

The MoA version of the mission adapter (`tools/ac1import/mission_code.py` does this for AC1), the file-load
redirect for engine numbers 20-39, and the mission rows are not built. Those come next, after the five spots
above.
