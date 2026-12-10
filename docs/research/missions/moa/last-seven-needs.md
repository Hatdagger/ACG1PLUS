# What the last seven MoA missions still need (2026-12-10)

Missions 3, 5, 6, 7, 13, 16 and 19 have full specs (ACG1PLUS PR #74). This page lists what an engine still needs
to play them, from ACR's spec checker run on those specs, plus two small readings done in this run. Docs only.

## Gaps by mission (ACR checker, specs from PR #74)

| Mission | Missing in the engine | Notes |
|---|---|---|
| m3 Destroy Cannon | `carrier` (drop ships), `flyer-gun-missile`, show_sections, extra_models, screen_flash | drop ship decoded in `drop-ship.md` |
| m5 Enemy Fortress | `carrier`, `drone-missile` | drop ship as m3 (same bytes) |
| m6 Assist Marine Lab | `big-mt`, conditions `all_destroyed_except` and `placement_below_y` | big MT fully read in `enemy-units.md` §8c; conditions read in the spec |
| m7 Retrieve Secret Files | `vehicle` (the Armored Car), `emitter-3` | emitter read (§8, table); vehicle partly mapped below |
| m13 Assault Transports | `vehicle` (trucks), `flyer-gun-missile`, `carrier` | drop ship differs from m3 in keys 1 and 2 |
| m16 Eliminate Intruders | nothing listed | but see "Boss release" |
| m19 Final Mission | nothing listed | but see "Boss release" |

**Boss release (m16, m19):** both specs freeze the boss and then say only in a note that "its type handler runs
again (it fights)". An engine reading the specs' actions alone would leave the boss frozen. The specs need an
action word for "run the type handler again" (unfreeze), or the engine must treat that note as one. Not changed
here because another thread owns `mission-spec.md`.

## m6: the large MT's per-tick during its entrance (`0x800A5F5C`)

The hook gives the large MT (placement 6) this routine while cutscene 3 films it rising from the water; its real
fighting routines come back afterwards (type handler run again). Each pass it:
- takes two spots on its model (from model points 8 and 11) and, while it is under the water line (y above 0,
  down is +), makes a splash effect at each (`0x80090294`) and sets its +0x42 to 0x20 (as the hook does for the
  player under water; meaning still not read), else +0x42 = 0;
- runs the normal fall / move step (`0x8007E238`) and clears its +0x2E;
- every second pass, when it is within 256 of the water line, starts a spray (`0x8007E120`, 100 / 3 / 300 / 75)
  whose strength grows as it nears the line (about 2.7 x (256 - distance)); within 64 of the line it also plays a
  sound at its position (`0x80052B24`, sound 64).

So it is only the surfacing show: an engine can skip it with the cutscene (as ACR skips cutscenes) and lose
nothing in play.

## m7 / m13: the route vehicle (m7 type 3, handler `0x800A2720`) — started, not finished

- Handler: team 2, animation 0, its +0x16C multiplied by 4 (likely the speed), +0x118 = `0x801E4B10`; four
  routines: per-tick `0x800A25F0` (fall / move step, then the engine mover `0x8007CEBC` with this unit's state
  routine `0x800A2350`), messages `0x800A2640` (on message 5, "blocked", it resets its think state +0x4A; other
  messages ignored), `0x800A26A0` (in its +0x49 state it is removed once out of the area table at `0x800AB15C`),
  hit `0x800A26E8` (the common damage routine, only while its +0x168 is 0).
- The route following is in the helpers after the handler (`0x800A27D8`-`0x800A2B18`, they call the point
  routines) and the think from `0x800A2B1C`; not read in this run. The spec's route order (points 6 > 7 > 8 > 5 >
  14 > 15 > 18 > 17 > 16 > 19 > 11 > 12 > 13) and "the end of the route calls the event hook with 0" stand.
- Stand-in until read: drive point to point along the spec's route at a fixed speed, and fire the escape at the
  last point.
