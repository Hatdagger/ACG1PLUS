# MoA mission spec format (acg1-mission-spec/1)

How a Master of Arena (MoA-US, SLUS-01030) mission is written down as data, so an engine that can't run the
mission's MIPS module (Armored-CoreR "ACR", or a future rebuild in our recomp) can play it. Chat 1 of the
"MoA missions → ACR" plan (Project doc `claude/moa-missions-acr-plan.md`), 2026-11-30.

Tags on every fact: **`code`** = read from the mission module or the missions engine (MoA FDAT 207),
**`data`** = read from the map file or mission tables, **`tested`** = seen in a running game, **`guess`**.
Nothing here is tested yet. Addresses are MoA-US. Background: `../../mapping/missions.md` (the long reading),
`../../mapping/stage-enemies.md`, `../../mapping/stages.md`.

## 1. In plain words

- A mission comes in **two halves**:
  - **Data half**: where things are, how strong they are, the texts. Made on the player's PC from their own disc
    by `tools/mapping/missions/moa_mission_data.py` (one JSON per mission + one with the 250 radio lines).
    It is game data, so it never goes in the repo.
  - **Logic half** (this format, `specs/moa-mNN.json`): what has to happen to win or lose, and the scripted moments.
    It holds only numbers that point into the data half (placement 5, map section 290, radio line 153,
    cutscene 1) and the rules read from the mission code. That is research, not game data, so it lives here.
- An engine loads both and runs the logic with a small **trigger list**: every tick, check each event's
  condition; when it holds, run its actions in order.
- Things every mission shares (how enemies appear, the start sequence, "AC destroyed", "out of area", doors,
  timers) are **engine rules** (§3), not repeated in each spec.

## 2. File layout (logic half)

One JSON object per mission. Field order as below; every field may be missing unless marked required.

```json
{
  "format": "acg1-mission-spec/1",            // required
  "game": "moa", "slot": 15,                  // required; slot = MoA mission number 0-19 (= map / module number)
  "name": "Destroy Giant Tank",               // required (the menu name; the data half has it too)
  "detail": "full",                           // "full" = every hook read; "outline" = objectives + spawns only
  "data": "moa-m15.json",                     // the data half this spec reads
  "player": { "start": { "placement": 0 } },  // where the player drops (see §3.2)
  "units": [ { "type": 1, "kind": "cannon-20000", "role": "target" } ],
  "gimmicks": [ { "section": 290, "kind": "door" } ],
  "points": [ { "point": 4, "role": "exit_box" } ],
  "objectives": [ { "id": "all_down", "text": "Destroy every tank part", "done_when": { "all_destroyed": true } } ],
  "events": [ { "id": "win", "when": { "all_destroyed": true }, "do": [ { "message": 153 }, { "end": "complete" } ] } ],
  "cutscenes": [ { "n": 0, "flags": ["camera_behind_player_after"] } ],
  "effects": [ ... ],
  "raven": [ { "placement": 4, "arena_rank": 22 } ],
  "results": { "extra_lines": null },
  "after": { "next_mission": null },
  "unsure": [ "..." ],
  "src": { "objectives": "code", "...": "..." }
}
```

### 2.1 `units`: object types → behaviour

Placements (map block 12) name an **object type** (1–15). The mission module has one handler per type, so the
type decides what the thing *is* in this mission. `units` maps each used type to a **kind** from the catalogue
(§4) and a **role**:

| Field | Meaning |
|---|---|
| `type` | object type number (placement +0x06 on disc) |
| `kind` | behaviour id from §4 (`enemy-ac`, `mt-short`, `prop` …) |
| `role` | `enemy` (fights, counts for "everything destroyed"), `target` (the objective), `ally`, `prop` (no weapons), `vehicle` (drives a route), `cutscene` (only made by a cutscene / the ending) |
| `brain` | enemy ACs only: module address of the brain data (object +0x110) for chat 2's decoder |
| `name` | who it is when the briefings / radio say (Raven names) |
| `pilot` | the pilot's name where the radio speaks with it (m11: the cutscene's two lines are the pilots') |
| `wreck` | `"placement"`: destroyed, the unit makes the placement that its disc word +0x20 names (object +0x106; 255 = none) on its own spot, with its own angles. m1's cannons and launcher: `0x800A3220` / `0x800A3744` → `0x8007ECEC`, then the copy of object +8…+0x12. The wreck placements carry flag 0x40 (chat 4h) |

Per-placement numbers (position, facing, AP, attack, impact, energy class, map section, trigger zone, flags)
come from the data half, never from the spec. Placement **flag 0x40** = not spawned by the engine (the mission
spawns it); **0x10** = respawns after destruction (production lines); bit 0 = spawn by trigger zone (§3.3).

### 2.2 `gimmicks`, `points`

`gimmicks` = map sections with a section handler (doors, breakable structures, lifts …), by section number,
with the kind from §5 and anything the mission does with them. Section parameters (locked message, sounds, HP,
what breaking it unlocks) come from the data half (`sections_with_handlers`), decoded per kind in §5.

Two keys a gimmick may carry (mission 1, chats 4h / 4i):
- **`"steer"`** on a `ship` gimmick: `{"toward_section": s, "then": {"top_speed": v, "after_ticks": t, "push": p,
  "jitter": j}}`. The first ship listed sails on its own numbers until its x (section word +0x10) reaches section
  s's x. On that tick every listed ship's top speed (data word +0) becomes v. From t ticks later, every tick,
  their push (data word +6) is −p while s's x is below the first ship's x plus a random number from −j to j − 1
  (`0x80015168(j)` = (rand() + rand() − 0x8000) × j >> 15, most often near 0), else +p. m1's hook
  `0x800A6058`–`0x800A615C` `code`.
- **`"broken": "stays"`**: once broken, the listed sections stay where they are, solid; they only take no more
  hits. m1's hull pieces: the hit handler `0x800A51B8` calls `0x800A50BC`, which swaps the section for its wreck
  record (data +0x10 the model, +0x14…+0x23 the box) and clears its controller, and that record is the model and
  box the piece already has `code`. Without the key a broken section is removed or swapped for a different wreck
  (§5).

`points` = event points (map block 9) the mission uses by number, with a role: `exit_box`, `route`,
`pickup`, `bomb`, `smoke`, `marker`, `area` … Their boxes come from the data half. Roles the twenty specs use
(2026-12-10): `area` (out-of-area boxes, §3.6), `cutscene` (a film puts something there), `exit_box`, `marker`,
`none` (nothing in the module reads it), `pickup`, `prop`, `route`, `smoke`, `sound` / `sound_box` (ambient
sound boxes, class 247), `streak_source` (m14), `watcher` (§3.7), `waypoint` and `zone` (class 248: a box a
radio line or event tests). A `waypoint` point may carry **`"group": g`**: the enemy-AC waypoint group (object
+0x106) it serves, from its event word (event 2's kind = the group; m9, m17), and m17's also `"gate"` (the gate it
stands at, as the radio names them). An AC's `ac.waypoint_group` (§4.1) picks the points of one group.

Gimmick kinds that only one or two missions have, described in their specs: `mover` (m6's moving section),
`switch` (m7, m16: using it works the section its link names), `ambush_switch` (m16: a switch that also blows a
wall open and makes the AC behind it), `lift_button` (m18), `bomb_spot` (m3: used by a unit, it calls the
mission's event hook).

**Pickups** (role `pickup`: the hidden parts in missions 2, 8, 12 and mission 9's container) are played from the
spec: `{"point": 4, "role": "pickup", "once": true, "do": [{"message": 165}, {"give_part": 12}]}`. `do` = what
the point's stored event does (the same actions as events, §2.4), written out so the spec reads on its own;
`moa_spec_check.py` checks it against the point's bytes in the data half. `once` = the point is removed after
its first use (point byte +0x28 ≠ 0). How the player uses a point and when a hidden part is not there: §3.7.

### 2.3 Conditions (`when`, `done_when`, `fail_when`)

A condition is one object; several keys in one object must **all** hold. Combine with `all`, `any`, `not`.

| Condition | Holds when | Engine reading |
|---|---|---|
| `{"ticks_after_load": n}` | n ticks after the mission's first tick (before the start sequence) | |
| `{"after_event": "id"}` | event `id` has fired (its actions have run) | |
| `{"ticks_after_control": n}` | n ticks after the start sequence released the player (§3.1) | mission counters |
| `{"ticks_after": {"event": "id", "ticks": n}}` | n ticks after event `id` fired | |
| `{"destroyed": [4, 5]}` | every listed placement is destroyed (record byte +0 = 3) | `0x801E6748 + 44n` |
| `{"all_destroyed": true}` | every used placement 4–63 is destroyed, **spawned or not** | §3.5 |
| `{"left_below": n}` | fewer than n placements 4–63 are not destroyed | m5 |
| `{"all_destroyed_except": [n…]}` | as `all_destroyed`, but the listed placements are skipped (m6: Barrel, Fritz and the large MT, `0x800A65BC`) | §3.5 |
| `{"ap_zero": n}` | placement n's object has AP 0 (it may be kept alive) | m17, m19 |
| `{"damaged": n}` | placement n's object is made and its AP (object +0x168) is not its placement record's AP (record +0x1A), i.e. it has taken a hit (m17: Hustler One's line 75, `0x800A1FB8`–`0x800A2014`). Not made = does not hold | object +0x168 against record +0x1A |
| `{"section_state": {"section": s, "state": k}}` | the section's controller state (doors: 1 = opening) | section +0x2C → +0x10 |
| `{"section_gone": s}` | map section s was removed (broken) | section +0x06 = −1 |
| `{"point_gone": p}` | event point p removed itself (watchers, pickups) | point +0x06 = −1 |
| `{"point_used": p}` | the player used event point p this tick (the blade button with the point in reach, §3.7) | `0x80090E30` |
| `{"player_in_box": {"point": p}}` | the player is strictly inside point p's box (centre ± signed bytes × 256; low < p < high on each axis: m8 `0x800A235C`, m10 `0x800A3CBC`) | missions 8, 10 |
| `{"player_in_section": [s…]}` | the floor under the player AC belongs to one of these map sections (standing on it or in the air above it; §3.10) | player obj +0x30 |
| `{"player_on_floor": n}` | the player's feet are less than n from the floor under them, either way (§3.10) | player obj +0x0A against +0x2C; m1 `0x800A6720` |
| `{"player_below_y": y}` | player y (down is +) is greater than y (fell into the sea) | m1 |
| `{"placement_below_y": {"placement": n, "y": y}}` | placement n's object has y (down is +) greater than y (m6: Barrel fell into the sea, `0x800A686C`) | object +0x0A |
| `{"hook_event": n}` | the mission's event hook (+0x08) was called with n (event points of kind 9, route ends) | §3.7 |
| `{"timer_left_le": n}` | the mission clock has n ticks or fewer left | m3, m14 |
| `{"radio_idle": true}` | no radio / COM line is on screen | `0x80058480` |
| `{"radio_showing": n}` | line n is on screen now | m0 |
| `{"flag": "name"}` | a mission flag set by an action | |
| `{"idle_ticks": {"after_event": "id", "ticks": n}}` | n passes on which no radio / COM line was on screen have gone by since event `id` fired (a counter the hook raises only when `0x80058480` says idle; m4's ending, `0x800A3F80`; m17's gate lines, whose line clock `0x800A8778` counts down only on idle passes, `0x800A1F84`–`0x800A1FA0`) | mission counter |
| `{"every": {"after_event": "id", "first": f, "ticks": n}}` | f ticks after event `id` fired, then every n ticks (a counter the hook raises each pass and resets; m14's volleys, `0x800A28A4`) | mission counter |

**Order.** Events are tested in the order they are listed, and once an `end` has been asked for no further event
runs (§3.6). Where two endings can come true on the same tick, list them in the order the mission's code acts on
them (m1: the fall, then the hull, then the win; `0x800A6764`–`0x800A6824`).

### 2.4 Actions (`do`, run in order)

| Action | Does | Engine reading |
|---|---|---|
| `{"message": n}` | show radio / COM line n (`"box": 200` = the second box style the game passes for COM lines) | `0x80058B1C(0, box, n)` |
| `{"spawn": [n…]}` | make placement n's object now (ignores flag 0x40) | `0x8007ECEC` |
| `{"cutscene": n, "flags": [...], "hook": "..."}` | play map cutscene n while the fight waits (§3.8) | `0x80093844` |
| `{"end": "complete" \| "failed", "code": c}` | request the mission end; the engine waits 100 ticks, then leaves (§3.6) | `0x80052490` |
| `{"set_flag": "name"}` / `{"clear_flag": "name"}` | mission's own flag | |
| `{"start_timer": {"ticks": t, "message": m, "code": c}}` | start the mission clock; at 1 tick left show m and end with c | `0x80090FD8` |
| `{"stop_timer": true}` | stop the clock | M+0x14 = 0 |
| `{"music": id}` | play XA music track id | `0x80053CA0` |
| `{"sound": id}` | play a sound effect | `0x80053320` |
| `{"unlock": {"sections": [s…], "message": m}}` | clear the doors' locked message, show m | event kind 1 |
| `{"section_command": {"sections": [s…], "cmd": k}}` | send command 0x8200 + k (doors: 0 open, 1 open + unlock, 2 close) | event kind 10 |
| `{"lock": {"sections": [s…], "message": m}}` | the doors' locked line = m: from now on using them shows COM line m and they stay shut (the reverse of `unlock`). A word Armored-CoreR's runner already has; here it stands for a film's `1008` command, written after the `cutscene` action so that an engine that skips the film still locks the doors (m16, m6, m18) | film command `1008` (§3.8): params byte +6 |
| `{"respawn_off": [n…]}` | clear placement flag 0x10 (stop respawning) | m2 |
| `{"remove_point": p}` | remove event point p | |
| `{"give_part": i}` | add one of inventory part i | `0x8009090C` |
| `{"raven_beaten": rank}` | mark arena-0 rank `rank` as beaten in a mission (owner rule: removed from the arena list until the game's end, not an arena win) | `0x800907D0` |
| `{"hold_controls": t}` | ignore the pad for t ticks | m10 |
| `{"fade": {"ticks": t, "to": "black" \| "white"}}` | screen fade (`"from": "black"` / `"from": "white"`: from that colour to clear; m4's fade-in after its film is from white, the film's additive fade register, as ACR read 2026-12-07) | m4, m18, m19 |
| `{"break_sections": [s…]}` | send map sections s a hit of 10,000 (message 0x8000): breakables break (and become their wrecks, or go) | m4 `0x800A3C9C` |
| `{"keep_alive": n}` | placement n's object stays at AP 0 without dying (+0x49 = 255). On the disc the hook writes it on the pass it sees AP 0 (m17 `0x800A2038`–`0x800A2044`). An engine whose units die on the hit itself must mark the placement before that hit: Armored-CoreR marks every placement a `keep_alive` names when it is made (`unit.keep`, ACR PR #343) | m17 |
| `{"freeze": [n…]}` | placement n's object stops for good: its five routines (object +0x54 … +0x64) are cleared, so it neither thinks, moves nor fires; a cutscene may still move it | m14 `0x800A24F4`; m11 `0x800A1ECC` does the same for its intro, then gives the routines back |
| `{"unfreeze": [n…]}` | placement n's type handler is run again: the five routines a `freeze` cleared (object +0x54 … +0x64) come back, so it thinks, moves and fires as made. There is no other switch (`last-seven-needs.md`, "how the bosses start fighting"). An engine that skips the film between the two can skip both | m16 door step `0x800A3C0C`–`0x800A3CA0` (placement 30), m19 control step `0x800A6E14`–`0x800A6E6C` (placement 4); m11 does the same after its intro |
| `{"fall": {"model": k, "from_point": a, "to_point": b, "speed": v, "ticks": t}}` | fly extra map model k (map file's front block, model slot 72 + n) on the line from point a to point b at v a pass, for t passes: what m4's intro film hook does with the meteorite (launched at film tick 150 from point 6 toward point 5 at 128 a pass). A word Armored-CoreR added (its `docs/missions/RUNNER.md`, 2026-12-07) when it stopped skipping that film; taken back here with ACR's m4 spec on 2026-12-17 | m4 film 0 hook `0x800A3AB4` → `0x800A39CC` |
| `{"streaks": {"from_points": [p…], "at": "player", "shot": "D", "row": r, "hit": {"flags", "attack", "impact"}, "reach": d}}` | one shot from each point toward the player's position: the engine's shot spawner of that family and table row (look, speed, spread), the given hit record, no owner | m14 `0x800A2564` → `0x8008ECD4` |
| `{"note": "..."}` | something the code does that no action covers yet (left for chat 3 to decide) | |

### 2.5 Other fields

- `start_sequence`: `false` = the mission's hook never calls the start sequence (§3.1): no freeze, no COM 151,
  no sound 35, and control is the first pass the hook runs after any opening cutscene. Missing = `true`.
  `start_sequence_src` says where that was read.
- `player.drop` (m3, m5, m13): the player arrives under a `carrier` (§4) instead of standing on placement 0.
  While the ship's key action is 0 the player is held at the ship's spot each pass; action 1 lowers the player
  (m3 `0x800A1A3C`: +0xD6 grows 0x100 a pass, y = ship y + (+0xD6 >> 6)); action 2 lets go (player +0x4A =
  0x4B, M+0x0C bits 0x2400 cleared, M+0x12 = 0xFFFE) and the hook counts that as control. Text only; an engine
  without a drop ship can start the player on placement 0 under the ship's path, show the ship's two lines on
  its timing and give control at the let-go (about 281 passes in on m3 / m5).
- `sound` may also be an object, `{"id": id, "at_section": s}`: play it at map section s (m19); in m3 s is
  `"154 + n"`, n = the event-hook number (0-3) of the bomb spot used.
- `cutscenes`: every cutscene the mission plays, with the flags in words (§3.8) and which event plays it; where
  read, also what an engine that skips it must still do: `"takes"` (placements it makes), `"radio"` (lines it
  shows) and `"sections"` (commands it sends), each with its tick (§3.8). Also, where read: `"moves"` (what its
  objects track does to a placement: `put_at_point`, `put_at` ([x, y, z]), `rotation`, `key_to_point`, `anim`, each with its tick; an
  engine that skips it leaves the placement where the last key goes) and `"hook_does"` (what the cutscene's
  per-tick hook does at which tick, as actions; m14).
- `effects`: ambient / scripted effects the mission adds (smoke from wrecks, burning, sparks). Owner decision:
  MoA's smoke and burn effects are kept. `{"kind": "wreck_smoke", "types": [t…]}`: units of these object types
  smoke while they stand (m1's wrecks, types 4 and 5: every 8th step while their section is active and the player
  is within 12,000, `0x800A3A0C` / `0x800A3BA4`). The other kinds (`smoke_emitter`, `hull_smoke`, `map_sprites`,
  `solid_props`) are described in each spec's `rule`. `hull_smoke` (m1) also carries the numbers an engine draws it from
  (Armored-CoreR reads them): `pieces` = per hull section its points (the first is where the explosions are, all of
  them smoke), `small_ticks`, `small_every`, `small_reach`, `smoke_every`, `big_sound`. They repeat the hull
  gimmick's note (the hook's tables `0x800AC0B8` / `0x800AC0D0`).
- `raven`: named Ravens and their arena-0 rank.
- `results.extra_lines`: module hook +0x0C (results screen lines). It is a stub (`jr ra`) in all 20 MoA
  modules `code`, so always `null` for MoA.
- `after.next_mission`: Enter Factory (18) chains straight into the Final Mission (19) on a win `code`.
- `unsure`: what is still open for this mission, so nothing guessed passes as read.
- `src`: tag per top-level field (`code` / `data` / `tested` / `guess`), or per event as `"src"` inside it.

## 3. Engine rules every mission shares

### 3.1 Start sequence (`0x8009105C`, called by each mission's every-tick hook) `code`
**Not every hook calls it (chat 4p):** one call in each of modules 0–2, 4, 6–12 and 15–18, none in **3, 5, 13,
14 and 19**, and line 151 is shown from nowhere else (`0x80091100`). Those five missions have no freeze, no
line 151 and no sound 35; their specs say `"start_sequence": false` (§2.5).
**Drop ships (2026-12-07):** in m3, m5 and m13 a drop ship does this job instead: it freezes the fight, shows
its own lines (m3 / m5: 148 and 151; m13: 92 and 151) from a key table, lowers the player and lets go, writing
M+0x12 = 0xFFFE; the hook turns that into control (M+0x12 = 0). m19 freezes and releases the fight from its own
intro states. See those specs' `player.drop` and units.
Tick 0: the fight is frozen (M+0x12 = 0xFFFF, M+0x0C |= 0x2400) and COM line **151** ("combat system engaged";
152 on the test fight, mission number 40). Tick 22: sound **35**. Tick 36: unfrozen (M+0x12 = 0, bits cleared).
"Control" in conditions = the first tick after this. A mission that opens with a cutscene plays it first, then
this sequence (m15).

### 3.2 Player start `guess`
Placement **0** (type 0, with a facing) is the player's drop: ACR found it sits on the floor facing along the
map on 15 of 20 maps, and every cutscene that films the player "takes" placement 0. The engine line that reads
it was not found. **Checked on all 20 maps (2026-12-17):** placement 0 stands inside a section that has a handler on
only three: m1 (lift 58), m6 (the transport, section 151, `"rides_section"`) and m19 (lift 221); on the other 17
the start is plain floor. A start may also name **`"rides_lift": s`** (m1): placement 0 stands on lift section s, which a
cutscene raises before the fight (§3.8); an engine that skips the cutscene must carry the player up with it.
Placements 1–3 (type 0) are camera / cutscene positions (cutscene command `0x8001 n` reads a
placement's position) `code`. The engine never spawns placements 0–3 (`0x8007ECEC` refuses records below 4) `code`.

### 3.3 Who exists (spawn rule `0x8007EEE0`, 4 placements a tick) `code`
A placement 4–63 that is used, not spawned, not destroyed and not flagged 0x40 is made when **its map section is
active** (the player's section or one linked to it) or, with flag bit 0, when the player enters its **trigger
zone** (event point = placement +0x12 on disc, box = centre ± signed bytes × 256). So far-away enemies don't
exist and don't shoot. Destroyed placements never come back unless flag 0x10.

### 3.4 Damage `code`
Mission hits on the player cost **half** a VS hit (AP kept in quarters, ×2 instead of ×4). Enemy AP is raw:
solid hits take the attack, energy hits attack × (8 − n) ÷ 8 + 1. ACR's VS rule makes mission enemies hit twice
too hard (chat 3 fixes this). See `stage-enemies.md` §5.

### 3.5 "Everything destroyed" `code`
Placements 4–63 with a type ≠ −1 and record byte ≠ 3. Unspawned and flag-0x40 placements count, so every placed
thing must die; a flag-0x10 placement blocks it until the mission clears the flag. Objects that remove
themselves (m13's flyover) set byte 3 and don't block.

**Respawning placements (flag 0x10), read in chat 4b:** destroying an object (`0x8007EE04`, called when its
explosion has finished) frees it through `0x8007ED68`, which sets the record's byte 0 back to 0 = "not made". For
an ordinary placement that routine first writes the object's AP, position and angles back into the record and the
caller then sets byte 0 to 3. For a flag-0x10 placement neither happens: the record keeps the placement's own AP
and place and stays "not made", so the spawn rule (§3.3) **makes it again while its map section is active**, at
its placement, with full AP. Clearing the flag (`respawn_off`; m2's hook) makes the next death final; one that is
"not made" at that moment is still made once more and has to be destroyed.
(The write-back for ordinary placements suggests the engine also frees far-away objects and brings them back as
they were; where that happens was not read.)

### 3.6 Endings `code`
- `end` stores the code at M+0x0C (first call only) and starts a **100-tick** countdown, then the engine leaves.
  Complete = 0x80, failed = 0x100. Every-tick hooks stop once M+0x0C has 0x381 or player AP is 0.
- Engine endings every mission has: **AC destroyed** (player AP 0: COM 155, code 0x200), **out of area**
  (player outside every area box, player block +0x08 & 7 = 1: COM 157, code 0x101), **quit** from the pause
  dialog (COM 149 yes → 0x100).
- Area boxes = event points of class 249 (0xF9; three where present): each sets its bit in player block
  +0x08 while the player is inside. Maps without them can't end "out of area".
  **Read in full (chat 4e):** every engine pass clears bits 0–2 (`0x80052604`) before the point handlers; m2's
  handler `0x800A3408` sets bit (runtime +0x28 = file byte +22, i.e. box byte 6) when the player object
  `0x801E7248` +8/+A/+C is inside pos + signed bytes ×256 (file +16..+21 = x, y, z low, then x, y, z high; ends
  included). The check `0x8005273C` is bits & 7 **== 1**: inside box 0 and outside boxes 1 and 2. Outside box 0
  is never out of area. **Corrected in chat 4g:** ten missions have area boxes, not three: **1–8, 13 and 15** (each module has the same
  0x344-byte routine: m1 `0x800A56E0`, m3 `0x800A3CEC`, m4 `0x800A2E8C`, m5 `0x800A3DD4`, m6 `0x800A528C`, m7
  `0x800A42EC`, m8 `0x800A1E38`, m13 `0x800A4B88`, m15 `0x800A2644`). And **the box corners are 16-bit sums**
  (the routine stores them with `sh` and compares them sign-extended, m1 `0x800A570C`…`0x800A5808`): m8's box 0
  and box 2 and m1's box 0 wrap round, so m8's box 0 is *not* empty and **m8 can end out of area** (the earlier
  note read the sums without the wrap). The routine's second half (box 1 only) sends message 8 to objects outside
  the box whose +0x36 has bit 0x100 (`enemy-units.md` §8d). Box 0 inside also sets `0x800A93C8` = 1, and boxes 1 / 2 then copy their limits to player
  block +0x21E / +0x22E (what reads those: not traced).
- After a successful Enter Factory (18) the engine sets the next mission to 19 and starts the Final Mission.

### 3.7 Event points `code`
Each point has a **type** (index into its own map's class table, block 8) and a **class** (stable across maps).
Behaviour per class: `../../mapping/missions.md` "Point classes". Events stored in a point (two of them) run
through the dispatcher `0x80090934(kind, a, b, c, d)`: 1 unlock sections + message, 2 cutscene, 3 message,
4 message + clock, 5 message + part + **complete**, 6 message + part + **failed**, 7 message + part (hidden part),
8 abort dialog, 9 call the mission's hook +0x08 with b, 10 section command. A hidden part's point is removed at
load if the part is owned or in the shop.

**Watcher points** (class 0xF4; m2 `0x800A32DC` / `0x800A3338`, same shape in m3) `code`: every tick; mode byte
+0x22 = 0 watches n (+0x23) map sections from the u16 at +0x24 and counts one as gone when its controller pointer
(section +0x2C) is 0; mode 1 watches n points and counts one as gone when its type is −1. With all gone the
watcher removes itself (type −1, flag 0x8000); n = 0 never does. Mission 2's three (the production line, the two
gate locks) are tested by nothing in its module; what else reads a watcher (a map or radar mark `guess`) is open.

**Solid props** (classes 0x2C–0x2E, flag 0x2000; m2 handler `0x800A2FE0`, bumped `0x800A2E20`; called "mines ?"
in `missions.md`): byte +0x23 picks a per-tick routine (0 none, 1 spin, 2 move toward the point in +0x28, 3
wander). Bumped by any object, once: untouchable, an explosion effect, a blast (`0x8008D914`) only if byte +0x24
is not 0, then either turned into another point type (+0x22) or removed. Mission 2's eight all have zeros: they
just pop. `code`; what they look like was not read.

**Using a point** (read in chat 4b; engine FDAT 207, mission 2's pickup code, the same in 8, 9, 12, 18) `code`:
- The **blade button** uses things. On a fresh press (pad mask at player block +0x29C, `0x800849A4`) the engine
  calls `0x80090E30` first, and only if nothing was used does the blade swing (`0x800849D8`). So a pickup needs no
  blade fitted, and using something costs no swing.
- What is in reach: a spot **250 ahead** of the AC (forward × 125 >> 11, `0x80090E54`), **radius 200, height 575**
  up from the AC's feet, tested against the point's own radius and height from its class record (`0x80078FE4` →
  cylinder overlap `0x80012BAC`). Only touchable points are listed (class flag 0x4000 clear). An object in front
  is tried before points (it gets message 0x8100), a map section (doors) after them.
- A used pickup (`0x800A30E8`, message 0) runs its event 1 through the dispatcher. Kind 7: the COM line
  (`0x800908D4`: not shown once the mission is ending), then **one of the part is added to the inventory at
  once** (`0x8009090C`: byte `0x80036FEC`[part] + 1). Kind 5 (mission 9's container): COM 153 and the mission
  ends complete (nothing if it is already ending). Then, if the point's byte +0x28 is not 0, the point is removed.
- **The part is kept if the mission then fails**: the give routine is the only code in the missions engine that
  touches the inventory table, so nothing takes it back `code`; that the hub doesn't undo it is a `guess` (no
  snapshot of the table was found; live test 106).
- A hidden part is **not there** when the mission loads if the player owns the part or the shop stocks it
  (`0x800A3228`: `0x80036FEC`[part] ≠ 0 or `0x800370EC`[part] ≠ 0).
- **Not read:** what a pickup looks like. The pickup code sets no per-frame routine, so the mission module draws
  nothing for it; whether the engine draws touchable points by class is open (live test 107).

### 3.8 Cutscenes (map block 4; played by `0x80093844(code, hook)`) `code`
Map block 4 = u16 offsets to each cutscene; a cutscene = u16 mode (1 = instant: only its first step runs),
u8 track count, u8, u16 length in ticks, u16 offsets to its tracks; a track = u16 kind (0 general, 1 camera,
2 objects) then u16 commands (`FFF0 n` wait n ticks, `FFFF` end; `1003 n` take placement n, making its object if
needed; `8001 n` = placement n's position as an operand; more in ACR `docs/research/gen1-stages.md` "Mission
script", which this reading confirms for the header and `1003`). The fight waits while a cutscene plays.

Code bits: **0–7** cutscene number; **0x100** call `hook` every cutscene tick; **0x200** keep the cutscene's
last camera (else the old camera comes back); **0x400** after the last tick, wait until the radio is idle;
**0x800** afterwards put the camera behind the player; **0x1000** leave the objects' cutscene marks (+0x32
bit 14) set at the start (else cleared). At the end bits 14–15 of every object's +0x32 are cleared.
The extractor lists each cutscene's length, track kinds and the placements it takes (`cutscenes` in the data
half; the "takes" list is a plain word scan, so treat it as a hint).

An engine may **skip** cutscenes, but it must still do what they change: objects they take (made / moved),
sections they command (`1008` / `1009`), radio they show (`1004 n`). The spec lists those per cutscene where read:
`"radio": [{"tick": t, "line": n}]` and `"sections": [{"tick": t, "section": s, "cmd": k}]` (chat 4g, m1). A
player start may name `"rides_lift": s`: the player stands on that lift, which a cutscene raises before the fight. m6 has the
same with a platform that travels: `"rides_section": 151`, with the platform's move records under its gimmick
(`records`: velocity, change of velocity a tick and ticks per key).
A `ship` gimmick may carry `"steer"` (m1: the hook steers the cruiser alongside the submarine).

**Command table (interpreter `0x80091D88`, MoA FDAT 207 + 0x40FB0, read 2026-12-17; counts are the u16 words
that follow the command word).** Any command word below 0x20 also sets that bit in the cutscene's flag word, so the
bare words 0x10 to 0x17 seen in tracks are flags (bits 16 to 23) with no arguments. The flag word is the track's own
(track record +0x14) and is cleared only when the track starts its next batch of commands, so a flag holds through
the wait that follows it; the player acts on the flags every tick (`0x80093224`-`0x800934B4`, FDAT 207 + 0x4244C):

| Word | Args | Does |
|---|---|---|
| `10` | 0 | the effect records keep running: each live one's own routine is called every tick (`0x8008DACC`) |
| `11` | 0 | the 128 map points' routines are called every tick (`0x800792B8`) |
| `12` | 0 | every map section's step routine is called every tick (`0x80078D04`): doors and lifts move during the film. That is why a track that sends a `1009` command carries `12` beside it (m1's lift, m16's door) |
| `13` | 0 | M+0x0C gets bit 0x400, then `0x8007F6A4`: the fight-held bit the start sequence also sets (§3.1) |
| `14` | 0 | the track's subject is put on the floor under it (floor query `0x800779B8` in a box 50 each side, from 200 above to 4,096 below; its y becomes the floor's) |
| `15` | 0 | fade out: the screen fade bytes (`0x801BA7C0`…, mode byte 2) rise 8 a tick to 255 and the sound level (`0x80044203`) falls 4 a tick, while the track's wait has fewer than 34 ticks left (the two fades were read quickly: which counter each tests was not double-checked) |
| `16` | 0 | fade in: full (255, mode 2, sound 0) on the first tick of the wait that follows, then down 8 a tick and the sound up 4 a tick; clear at its tick 33 |
| `17` | 0 | M+0x0C gets bit 0x8000, then `0x8007F6A4` |
| `0` / `2` | 3 | position / rotation key (`8000 n 0` = toward map point n; `8001 n 0` = placement n's spot; plain x y z otherwise) |
| `8` / `9` | 3 | set the taken object's animation (`0x80054AC8`) |
| `A` | 6 by the code | a second animation form: one word whose place in the track is kept, a byte to object +0x6D, words to +0x84, +0x7E, +0x80, +0x82. **Quirk:** the two films that use it (m14, m17) write only `A n FF FFFF` as the last thing in the track, with no end word after it, so by the code the reader takes the next track's first words as the remaining arguments. A decoder should stop a track at `A n FF FFFF` |
| `B` | 0 | clears flag bits 8 and 9, calls `0x80091CA0` |
| `C`, `D` | 3 | further keys (kept at track +0x1E / +0x24; meaning not read) |
| `E` | 7 | a sound (first argument the sound number: `E B5 …` = 181, the ship engine) |
| `F` | 1 + 2n | n, then n pairs (not read) |
| `18` | 1 | object +0x84 = argument, +0x7E…+0x82 cleared. m0's last use is `18 FFFF` at the very end of its track with no end word after it (same quirk as `A`): stop there |
| `1000 n` | 1 | the track's subject = record n of the 36-byte table at `0x801F8E8C` (camera tracks start with `1000 1`) |
| `1001` / `1002` | 3 | put at a spot / set rotation at once. Position operands (`0x800920E8`): `8000 n 0` map point n; `8001 n 0` placement n's spot (its record, made or not); `8004 0 0` where the game's camera stood and `8005 0 0` what it aimed at (as `100E 1` saved them); anything else is x, y, z as written. When the subject is the player's object the put also stands the player still (action bytes +0x45 / +0x4A and routine +0x54 cleared, pad words cleared). Rotation operands (`0x80092344`): `8000 n` map point n's own angles; `8002 n` turned to face map point n; `8003 n` turned to face placement n's object; `8007 n` the same with only the turn kept (the other two angles 0); anything else is the three angles as written (`0x80014F28` works the facing out) |
| `1003 n` | 1 | take placement n (make its object if needed) |
| `1004 n` | 1 | radio line n (`0x80058B1C(0, 0, n)`) |
| `1005` | 0 | sets bit 15 of +0x32 on every live object of the 16 slots (the cutscene mark §3.8 speaks of; taken as "everything not taken stays out of the film") |
| `1006` | 0 | puts away all 256 effect records (shots in flight) for the film: their kind word is saved in the track and set to -2, and given back at the track's end |
| `1007 n` | 1 | music track n (`0x80053CA0`) |
| `1008 c s v` | 3 | for c sections from s: params byte +6 = v. On a door that byte is its **locked COM line** (§5 `door`: 0 = unlocked), so `1008 1 24 159` **locks door 24 with line 159**; 159 and 161 are the two values the films write. (Read as "animation frame" before 2026-12-17, in ACR's map 6 notes and in spec m18: it is the lock) |
| `1009 c s k` | 3 | for c sections from s: command 0x8200 + k to the section's handler; **a section with no handler ignores it** (m6's `1009 1 5B 1`) |
| `100A n` | 1 | ask for the mission end with code n & 0x7FFF (`0x80052490`); bit 15 also sets M+0x10 = 1 |
| `100B n v` | 2 | map point n's word +0x1C = v, then `0x80078D70` |
| `100C n` | 1 | placement n: record flag 0x40 set and, if its object is made, **the object is removed** (`0x8007ED68`) |
| `100D k n dx dy dz` | 5 | the track follows something, plus an offset: k = 0 placement n's object (only if it is made), k = 1 map point n (`0x80092284`). On a camera or look-at track this is what the camera sits on or aims at, so a placement number after `100D` is not a "take" |
| `100E n` | 1 | n = 1: the game's camera as it stood is kept for this track (copied into the mission camera block `0x801EAA28`); 0: back to the script's camera (read in part) |
| `FFF0 n` | 1 | wait n ticks |
| `FFFF` | 0 | end of track |

`tools/mapping/missions/moa_film_dump.py --disc <unpacked MoA disc> [--missions …] [--brief]` lists any film this
way from a player's own disc (screen output only; all 20 maps' films decode with no unknown word).

The tick of a command = the sum of the `FFF0` waits before it. `2 8003 n 0` (m6, m0) is a rotation key
toward placement n's object. `1001 8001 n 0` on an objects track puts the object on placement n's spot (m16 does this to the player); a spec
writes it as the move `"put_at": [x, y, z]` (the word Armored-CoreR's runner already reads, from m4) with
`"put_at_placement": n` beside it as the source.

### 3.9 Clock `code`
`0x80090FD8(ticks, code, message)`: counts down one per engine pass while the fight runs and the player is
alive; at 1 it shows the message and ends with the code. The HUD shows ticks × 100 ÷ 22 hundredths, so **22
ticks = one HUD second**. Whether the engine pass is one frame or two (the real tick rate) is chat 2's to settle.

### 3.10 The floor under an object, and the sight line `code` (chat 4i)
- **The floor.** The ground routine `0x8007E238` runs the probe `0x8007ABF0` (the object's box, from its top down
  to 4,096 below its feet; a floor found above the feet counts as at the feet) and writes two words on the object:
  **+0x2C = the floor's height** (0x7FFF with none) and **+0x30 = the map section that floor belongs to** (−1 with
  none). So +0x30 is not "the section the object is in": over a moving or breakable part it is that part. The
  conditions `player_in_section` and `player_on_floor` read these two words (m1's win `0x800A66DC`–`0x800A6754`),
  and so does mission 1's picker (`0x800A2F3C`). The engine's other section word (which sections are active,
  §3.3) is found by position (`0x80074040`) and never names a section with flag bit 9, which on mission 1's map
  the hull pieces, the hatch, the lift and the cruiser all carry `data`: an engine must not use that one for these
  conditions.
- **The sight line.** The sight test `0x8007DEA4` is clear when its ray (`0x8007DE28`, from the unit to its target)
  hits nothing, and also when what it hits is a map section of **type 0x30** (section record word +6): the
  breakable structures (`enemy-units.md` §8a has the count per map). A unit therefore sees a target that stands
  in or behind a breakable structure. The hit's section is left at `0x801DFAC0` (`0x80076690`); mission 1's
  cannon reads it there to let its own ship pass too.

## 4. Unit kinds (catalogue)

From the enemy survey (`tools/mapping/enemies/enemy_survey.py --disc ma`) plus the reads named. Numbers `code`;
names `guess`. Angles in 4,096ths of a turn, ranges in world units. "Read" = the fire rule was read by hand. **Chat 2b** read every armed kind (`enemy-units.md` §8) and renamed the ones whose name was wrong.

| Kind | Sight (range, pitch, yaw) | Turn | Fire rule | Where (mission:type) |
|---|---|---|---|---|
| `mt-short` | 4,000; −512…+128; ±2,047 | 32 | **read (m0)**: on aim (both axes within 32), 5 shots one every 2 ticks, then wait 11 + rand(0…7) ticks; no line-of-sight test, no dice; moves at a fixed 31 units a tick (no step animation; model 162) to random spots ±2,000 around its target, closes in when farther than **2,000** (the picker's distance is doubled, `enemy-units.md` §2; corrected by chat 2) | 0:2, 9:1 |
| `mt-short-b` | 4,000; −512…+128; ±1,024 | 32 | **read (chat 2b, `enemy-units.md` §8b)**: the `mt-short` frame; on aim 10 shots one every 3 ticks, then 0–7 ticks (the wait only runs on aim); closes in beyond 2,500, goal ±4,000; removed if it has no floor under it | 2:1 |
| `flyer-gun-missile` (was `walker-2gun`) | gun 10,000; 0…+320; ±512. Missile box 10,000; −128…+512; ±512 | 32 | **read (chat 2b, §8d): it flies** (free flight between 1,000 and 12,000 height, 120 a tick). Gun: a shot every tick, 20-shot burst, 2 ticks' wait. Then faces the target 10 ticks and fires 2 seeking missiles (type 9) | 3:3, 13:1 |
| `hover-gun-shell` (was `walker-2gun`) | gun 4,000; 0…+512; ±1,024. Shell box 10,000; 0…+512; ±256 | 32 | **read (§8d)**: hovers 200 above the floor, 120 a tick. Same gun rule; second weapon = one heavy shell | 4:1 |
| `heli-gun-bomb` (was `walker-2gun`) | gun 10,000; 0…+320; ±512. Drop box 4,000; +128…+1,024; ±768 | 32 | **read (§8d)**: flies 1,500–2,500 above the floor / sea, 60 a tick; same gun rule; faces the target 50 ticks, then drops **8 small bombs** that fall (decoded in chat 4g). Uses mission 1's own target picker (prefers the player) | 1:1 |
| `mt-7000` | 7,000; ±256; ±1,024 | 16 | **checked line by line (chat 2b, §8c)**: PP family A's rule (8% a tick to start a 3-shot burst, line of sight except 1% of the time); solid shot when object byte +0x104 = 2, else energy; walks in beyond 1,250, backs off inside 500 | 6:2, 12:1, 12:2, 13:3, 16:2 |
| `big-mt` | guns 7,000; ±2,047; ±2,047. Missile box 10,000; ±512; ±512 | 16 | **read (§8c)**: light-MT body. Swaps every 128–255 ticks between a gun (3-shot bursts) and a spread gun (3 shots at once, fixed attack 1,000), same 8% dice; plus 4 seeking missiles 5 ticks apart every 120 ticks while the target is in the box (type 11) | 6:1 |
| `cannon-20000` | 20,000; ±512 (m15:3 −512…+384; m1:2 −512…+256, ±2,047); ±1,024 | 32 / 16 | **read (m15:1)**: LOS re-checked every 10 ticks; on aim 1 shot, then 30 ticks (m15:3: 120); awake when a target is within **7,500** (m15:3: **10,000**): the picker limits 15,000 / 20,000 are doubled distances (chat 2) ; **m1:2 (chat 2b, §8a)**: 1 shot then 60 ticks, wakes within 10,000 through mission 1's own picker, leaves a wreck; its sight line also passes its own ship, sections 59 / 60 (chat 4i) | 1:2, 15:1, 15:3 |
| `launcher` | none (picks a target within **12,500**; picker limit 25,000 is a doubled distance, chat 2) | — | **read (m15:2)**: once a target is picked, 4 shots 8 ticks apart from alternating muzzle pairs, then 200 ticks ; **m1:3 (chat 2b)**: same code, 6 missiles per volley, mission 1's picker | 1:3, 15:2 |
| `turret-burst` (was `turret-10000`) | 10,000; −768…+256; ±2,047 | 16 (whole unit) | **read (§8a)**: wakes within 5,000; on aim 5 shots one every 2 ticks, 2 ticks' pause (12-tick cycle); no line-of-sight test | 5:1 |
| `turret-single` (was `turret-10000`) | 10,000; −512…+256; ±2,047 | 16 (whole unit) | **read (§8a)**: wakes within 5,000; line of sight every 10 ticks; 1 shot then 60 ticks | 5:2 |
| `drone-missile` (was `gun-fixed`) | 10,000; −512…+128; ±512 against the body | — | **read (§8b): it moves** (the `mt-short` frame, 30 a tick). After 20 ticks with the target in the box it faces it for 10 ticks and fires 2 seeking missiles (type 9) | 5:3 |
| `turret-b` | range = object +0x104 (per placement); −708…+1,024; ±2,048 | 32 / 16 | **checked line by line (§8a)**: line of sight every 10 ticks, 1 shot then 30 ticks, first shot after 20 ticks | 8:2, 10:2 |
| `flyer-indoor` (was `walker-10000`) | 10,000; ±512; ±512 (both weapons) | 32 | **read (§8d): it flies** 128–384 above the floor, 60 a tick. Every 101 ticks a coin flip swaps gun mode (5 shots one every 2 ticks, then 10) and energy mode (faces the player, 3 shots one every 2 ticks, then 30); read line by line in §8e (chat 4s) | 9:2, 10:1 |
| `enemy-ac` | from its weapon table | — | **read (chat 2): `enemy-ac.md`**. No bytecode: a 1,348-byte parameter record at object +0x110 played by a shared library that is in every module: every 16 ticks dice for mode → move set → action (command codes: walk / boost / fly in 8 directions, jump), weapon dice, per-tick aim and fire with lead. **Its weapons fire the player's weapon shots**: the record's shot code is a player weapon's model number (chat 4j, `enemy-ac.md` §12) | see §4.1 |
| `vehicle` | — | 96 a pass, each of its three angles | **read (2026-12-10, `last-seven-needs.md`)**: follows the floor, moves straight toward its point at **24 units a pass (m7 car) / 16 (m13 trucks)** (velocity 0x600 / 0x400 in 64ths, re-read 2026-12-17), its model turning toward the point; the next point is the point record's link byte +0x28; link 0 = route end = the mission's event hook called with 0. Recipe: §7.2 | 7:3, 13:2 |
| `aim-marker` | — | — | **read (chat 4g)**: no model, no routines, the player's team: what mission 1's picker aims at besides the player (the submarine) | 1:6 |
| `carrier` | — | — | **read (2026-12-07)**: the drop ship. No weapons; plays a key table (16 bytes a key: movement, length in passes, action, line index, angles, sound, animation): action 1 lowers what it carries, action 2 lets go, then it flies off and removes itself past ±32,000 (so it never blocks "everything destroyed"). Brings the player in m3, m5 and m13 (`player.drop`, §3.1); m3's type 2 brings Toll-Keeper the same way | 3:1, 3:2, 5:4, 13:4 |
| `prop` | — | — | no weapons; may be a one-hit target (AP 1) or scenery | 0:1, 0:3, 1:4, 1:5, 3:1, 3:2, 5:4, 6:4, 7:1, 8:4, 10:3, 13:4, 16:4, 17:3 |
| `emitter-3` (was `other`) | none | — | **read (§8a)**: never aims; fires along its three muzzles in turn at tick 0, 50, 100 of a 176-tick cycle (a floating mine: the WRR-10 mine's code, second record, `last-seven-needs.md`; attack 1,000) | 7:2 |

A unit entry may carry `"rules"` (where its behaviour is written up) and `"was"` (its kind name before chat 2b).

### 4.1 Enemy ACs (for chat 2)

Each is an object type whose handler sets the team word (0x102 for most; 0x101 Barrel = your side; 0x2 for the
unit types, Hercules and the final boss), stores a pointer to a **brain record inside the module** at object +0x110
and, for some, +0x104 = fly-height range (3,000 in m3). The brain code is the same library in every module
(`enemy-ac.md` §1 has its address per mission).

| Mission | Type | Brain data (+0x110) | Who (from `missions.md` and briefings) |
|---|---|---|---|
| 3 Destroy Cannon | 4 | `0x800AB2E4` | Toll-Keeper (placement 5, rank 29) |
| 4 Recover Meteorite | 2 | `0x800A9744` | Regulon (placement 4, rank 22) |
| 5 Enemy Fortress | 5 | `0x800A9D64` | Stalker (placement 5, rank 16) |
| 6 Assist Marine Lab | 3 | `0x800AD1E0` | Barrel, the tank-legged AC (placement 4, rank 18) |
| 7 Retrieve Secret Files | 4, 5 | `0x800AB6C4`, `0x800ABC08` | Lucky Hopper (placement 4, rank 27) and one more AC type |
| 8 Cavern Invasion | 1, 3 | `0x800A7C4C`, `0x800A81D4` | Evil Kiss (placement 4, rank 17) and one more |
| 9 Enter Abandoned Mine | 3 | `0x800AB594` | The Wolf (placement 4, rank 14) |
| 10 Board Spaceship | 4 | `0x800A96A4` | William (placement 5, rank 15) |
| 11 Attack Terrorists | 1, 2 | `0x800A87D8`, `0x800A8D1C` | Goldy (placement 4, rank **28**), Super Bow (placement 5, rank **24**). Corrected in chat 4j: the ranks were the other way round; settled by the arena roster and each record's weapons (`enemy-ac.md` §12.4) |
| 14 Attack Chrome HQ | 1 | `0x800A8018` | Hercules (placement 4, rank 21) |
| 16 Eliminate Intruders | 1, 3 | `0x800A9408`, `0x800A99F8` | Nine-Ball (placement 30) and the intruders |
| 17 Defend Laboratory | 1, 2 | `0x800A7CC0`, `0x800A8204` | Hustler One (placement 10) and the waves |
| 18 Enter Factory | 1 | `0x800A80F4` | placements 4 and 5 (radio 107–110 "???") |
| 19 Final Mission | 1 | `0x800AC5E8` | the final opponent (placement 4) |

Which type each named placement uses is in the data half (placement type). **Chat 2:** these ACs have no parts;
the look is the type's model number (`enemy-units.md` §3: 201–212 = one per named Raven, 206 = Nine-Ball's, 165 /
166 / 178 = MT bodies run by the same brain) and everything else is the record (`enemy-ac.md` §3; dump it with
`tools/mapping/enemies/enemy_ac_dump.py`, `--json` for the data half). Each spec's `enemy-ac` unit now carries an
`ac` entry: record offset in the module file, model, team, state routine (biped / glider), waypoint group, fly
height and any mission-specific layer. **`waypoint_group`** is a number when the handler writes one group for
the type (object +0x106), or an object keyed by placement number when the handler picks it by the placement
the unit came from: m17's type 1, `{"4": 3, "5": 3, "6": 1, "7": 1, "8": 2, "9": 2}` (handler `0x800A1A30`
compares the object with each placement record's object slot, `0x801E6748 + 44n` byte +1). Armored-CoreR reads
both forms (PR #343). Model numbers of every other kind: `enemy-units.md` §3 and §5. The menu byte T+1160 (38 / 35 / 52 on missions 2,
5, 8, 255 elsewhere) is still unexplained `?`.

## 5. Section gimmicks (map-section handlers)

Grouped by identical code across the 20 modules (signature of the handler and the routines it installs).

| Kind | Where (mission:handler) | What it does (`code` where read) |
|---|---|---|
| `door` | 0:0, 1:0, 2:0, 5:0, 6:0, 7:0, 9:0, 14:0, 16:0, 18:0, 19:0 | sliding door. Params (bytes): +6 locked COM line (0 = unlocked), +8 / +9 open / close sound, +0x0A stays open, **+0x0B = 1 automatic** (opens when the player's box overlaps the door's, exe `0x80012BAC`), else opens on "use" (message 0x8100). Opening clears section flag 0x100 (solid). Controller state 1 = opening. Commands 0x8200 + 0 open / 1 open and unlock / 2 close state |
| `breakable` | 0:1; 2:1, 12:0, **11:0** (same code as each other, close to 0:1; 11:0 compared instruction for instruction in chat 4j: 13 structures of 5,000, no event, no wreck) | breakable structure: param u16 +0 = HP; shots (message 0x8000) take the hit's damage; at 0 it explodes and is either swapped for a wreck (param +0x10) or removed; then runs the stored event at param +6 (kind, a, u16 b, c, d) through the dispatcher (§3.7). **Kind 1 only unlocks** (`0x80090990`: shows line c, clears the locked line of a doors from b; it sends no door command, so the doors stay shut until used): m0's device (a 2, b 153, c 160), m2's gate locks 69 → 141 and 70 → 72. **Kind 9 calls the mission's hook with b**: m2's production line 143 (b 0). `code` (m0, m2; chat 4b) |
| `lift` | 1:1, 5:1, 7:1, 9:1, 16:1, 18:1, 19:1 | elevator: a section that moves between two heights in steps when used (0x8100) or commanded (0x8200), carrying what stands on it; plays its sound at the ends `code` (m1, shape) |
| `lift-call` | 7:2, 16:2, 18:2 | switch: when the player uses it, calls the lift in its first linked section `code` (m7). **The toggle it calls** (read 2026-12-17 in m16, `0x800A3818`; the same routine, compared with call targets masked, sits in modules 1, 5, 7 (`0x800A39C4`), 9, 16, 18 and 19): the linked lift or door at rest (controller +0x12 = 0) has its state byte (controller +0x10) flipped, with a sound; one that is moving is flipped back only while controller word +0x18 is under half the distance left to the end it is heading for, otherwise the press does nothing |
| `sub-hull` | 1:3 (sections 54, 55, 56) | the submarine's hull in three pieces, 30,000 each (handler `0x800A51B8`): a hit takes its damage off data word +0; at 0 or less the word becomes 0xFFFF and the piece is swapped for its wreck record, which is itself: **it stays, solid** (`"broken": "stays"`, §2.2). Section type 0x30, so sight lines pass it (§3.10). Mission 1's hook then makes the explosions and smoke; only the loss of 56 fails the mission `code` (chats 4g, 4i) |
| one-off | 1:2 (the two ships; mission 1's hook steers them, §2.2 `"steer"`; the handler itself is read only in ACR's notes), 3:0, 4:0, 6:1, 6:2 (the deck nodes 132 / 133), 7:3, 10:0, 16:3 | not read |

## 6. Map file chunks (MoA mission maps, FDAT 5n + 4) — leftovers settled

Block numbers count from the first block after MoA's extra chunk (as `missions.md` does). Stage-doc numbers
(`stages.md` §2, 13 chunks) in brackets.

- **MoA's extra chunk** (in front, 80 bytes on 18 maps): a **model list for model-table slots 72 + n**: u32
  count (19), then per entry u32 size (counting its own 4 bytes, so 4 = empty) + model. Only Destroy Cannon
  (slots 72, 73, 74) and Recover Meteorite (72, 73, 75) fill it. In Destroy Cannon the module's own effect
  routines draw slots 72–74 (`0x800A44D8`, `0x800A4694`, from the cannon sequence) `code`; what they look like
  (blast, beam `guess`) not checked. The engine loads it with `0x8005999C(72, data)` `code`.
- **Block 4 (stage chunk 4) = the cutscenes** (§3.8) `code`. Empty on fight stages because only the missions
  engine plays cutscenes. 2 to 592 bytes; maps 2, 8, 9, 12, 13 have none.
- **Block 10 (stage chunk 10)** = 1,024 records of 14 bytes, copied by `0x8005CB58` to 16-byte records at
  `0x801BB750` (s16 x, y, z, u16 kind at +6, three bytes) `code`. **Only Eliminate Fugitive uses it** (365
  records, kind 2, positions inside the map) `data`; every other mission map and fight stage has all kinds
  0xFFFF. Likely the botanical zone's plant sprites `guess`; no reader found besides the copy (the drawing side
  is open).
- **Block 12 (stage chunk 12) = the placement records** (`missions.md`): 10,240 bytes = 256 × 40, MoA reads
  the first 64. On fight stages it is the same table, mostly zero (no placements) `data`.
- **Surface flags 1 / 2** (collision polygon +0x0E): flag 2 is only on seven MoA mission maps and stops MoA ACs
  (`stages.md` §5a). For ACR: treat flag-2 polygons as walls for the player on MoA missions (what MoA does);
  for an import onto PP's engine they would be cleared instead. Flag 1 is "special ground" picked by the ground
  query `0x8007E238` (mask 1); which surfaces carry it on mission maps and what changes on them is not read.
- Event point fields: disc +0x0E is the point's **map section** (the class 60/61 smoke points in m15 test it).
  For points with no events (classes 253, 254) the event bytes can hold an editor label in ASCII (m0 point 4)
  `data`.

## 7. The seven missions Armored-CoreR does not play yet (3, 5, 6, 7, 13, 16, 19) — 2026-12-17

All seven specs are `full` here. ACR's `main` (2026-12-16) still carries their **outline** copies in
`data/missions/moa/`. This section is the work list for making each one playable from its spec: what ACR's own
checker (`acr-mspec-check`, built from ACR `main` and run on these seven specs on 2026-12-17) says the runner
lacks, and where each missing piece is written up. Nothing here was re-read from the disc today except where a
line says so; each row names the page that did the reading.

Disc locations: mission m's module is `FDAT.T` entry 5m, file offset = address − `0x800A0DD0`; its map is entry
5m + 4. Engine addresses (`0x80050DD8`…`0x800A0DCF`) are MoA's missions engine, entry 207, file offset = address
− `0x80050DD8`. All MoA US disc 1 (SLUS-01030).

### 7.1 Per mission

| Mission (module) | Checker says the runner lacks | Also needed (not seen by the checker) | Order of work |
|---|---|---|---|
| m16 Eliminate Intruders (FDAT 80) | nothing (with `unfreeze` in the spec it now names that action) | `unfreeze` (§2.4, new today): without it Nineball stays frozen after door 24. Shortest path: skip the `freeze` / `unfreeze` pair together with the film. The film also moves the player into the room and shuts door 24 (spec `cutscenes`, read 2026-12-17) | 1 |
| m19 Final Mission (FDAT 95) | nothing | `unfreeze` at "control" (20 passes after the radio goes quiet). The boss's own routines are a changed copy of the enemy-AC library (`enemy-ac.md` §9a, 2026-12-17): the ordinary enemy-AC player is right for it on the ground and when hit (it dies at AP 0 like the others); it adds one flying form, an air-move chain, a MOONLIGHT wave on each ground swing, and its body stays standing after the death sequence. Lines 115 to 118 are in the four intro films | 2 |
| m13 Assault Transports (FDAT 65) | `vehicle`, `flyer-gun-missile`, `carrier` | `player.drop` (§2.5); route end = `hook_event` 0 = "a truck reached the tunnel" | 3 |
| m5 Enemy Fortress (FDAT 25) | `drone-missile`, `carrier` | `player.drop`; `left_below` is already a runner word. Stalker's film opens hatch 182 / 183, raises him on lift 181 and shows line 99 (spec `cutscenes`) | 4 |
| m6 Assist Marine Lab (FDAT 30) | `big-mt`, `all_destroyed_except`, `placement_below_y` | Barrel is on the player's side (team 0x101, §4.1). **The player rides in on the transport (section 151) during the opening film**: 10,550 south and 455 down (spec `player.start`, gimmick `records`); the door film walks the player to point 5; lines 100, 35, 36, 153 are in the films | 5 |
| m7 Retrieve Secret Files (FDAT 35) | `vehicle`, `emitter-3` | the emitter's shot (engine `0x8008E794`) is the **WRR-10 floating mine** with the second mine record (read 2026-12-17); ACR has that mine already, so no stand-in is needed | 6 |
| m3 Destroy Cannon (FDAT 15) | `carrier`, `flyer-gun-missile`, `show_sections`, `extra_models`, `screen_flash` | `player.drop`; Toll-Keeper's own ship (type 2, 18-byte keys at `0x800AB0F8`) is **not tabled**; `bomb_spot` gimmick; the win's line 153 is in film 2 | 7 |

### 7.2 The missing pieces, each once

| Piece | Used by | What to build | Read in | Still open |
|---|---|---|---|---|
| `unfreeze` action | m16, m19 (m11 implied) | run the placement's type handler again; or drop the freeze when the film is skipped | `last-seven-needs.md` "how the bosses start fighting" | none |
| `carrier` + `player.drop` | m3, m5, m13 | play the 16-byte key table (keys 1-13, values blended over each key's length); action 0 carries the player, 1 lowers (y gains 4, 8, 12 … a pass), 2 lets go = control; removed past ±32,000. m3 / m5 share the keys (let-go about pass 281); m13: key 1 = 140 passes, key 2 = 20 (let-go about 381), lines 92 and 151 | `drop-ship.md` (m3 per-tick `0x800A1600`, m13 `0x800A4378`, key table m13 `0x800AAAD4`) | the +0x49 branch; which animation value is which hatch move. (m13's extra sequence `0x800A409C` is its camera script, decoded 2026-12-17 in `drop-ship.md`: show only) |
| `vehicle` | m7 (type 3), m13 (type 2) | a "next point" per vehicle, first 6 (m7) / 4 (m13); follow the floor (box 50 either side, 200 above to 4,096 below); move x and z straight toward the point by 24 units a pass (m7 car) or 16 (m13 trucks); turn each angle of the model toward the point by at most 96 a pass (looks only); inside the arrival box (64 on x and z, 72 above to 64 below) take the point's link byte +0x28; link 0 fires the mission's event hook with 0. Hit only while its +0x168 is 0; engine sound 129 | `last-seven-needs.md` "the route vehicle" (drive routine `0x800A2350` in m7; handlers m7 `0x800A2720`, m13 `0x800A30EC`) | read from the disc 2026-12-17; the whole-number multiplier on the step (object byte +0x70, 4 at spawn, cut down by the object's size) is taken as 1 because the route time fits: m13's first truck has 21,500 units to go = 61 s at 16 a pass, and the recomp's converted run (PR #102) saw about 60 s. m7's car: about 36,900 units, about 70 s |
| `flyer-gun-missile` | m3 type 3, m13 type 1 | free flight 1,000-12,000 high at 120 a pass; gun a shot every pass in 20-shot bursts, 2 passes' wait; then faces the target 10 passes and fires 2 seeking missiles (type 9) | `enemy-units.md` §8d, missiles §9 | none listed |
| `drone-missile` | m5 type 3 | the `mt-short` frame at 30 a pass; after 20 passes with the target in its box it faces it 10 passes and fires 2 seeking missiles (type 9) | `enemy-units.md` §8b | none listed |
| `big-mt` | m6 type 1 | the light MT's state / think / hit routines; swaps every 128-255 passes between a 3-shot burst gun and a 3-at-once spread gun (attack 1,000), plus 4 seeking missiles 5 passes apart every 120 passes (type 11). Its entrance routine is show only | `enemy-units.md` §8c (per step `0x800A2784`); entrance `last-seven-needs.md` (`0x800A5F5C`) | none listed |
| `emitter-3` | m7 type 2 | never aims: a mine along muzzle pairs (0,1), (2,3), (4,5) at step 0, 50, 100 of a 176-step cycle, first cycle 25 steps after it appears. Each mine: level, 24 a step and never slowing, armed after 48 steps, life 1,000, trigger radius about 400, hit record attack 1,000 / impact 4; can be shot | `enemy-units.md` §8a (`0x800A22C4`, `0x800A1F80`); the mine `last-seven-needs.md` (engine `0x8008E794`, record `0x80097EA2`) | the blast's reach |
| `all_destroyed_except`, `placement_below_y` | m6 | §2.3 (hook `0x800A65BC`, `0x800A686C`) | the spec | none |
| `show_sections`, `extra_models`, `screen_flash` | m3 | the cannon sequence's look: the module's own routines draw model slots 72-74 from the map's extra chunk (§6; `0x800A44D8`, `0x800A4694`) | the spec's `effects` rules | measured 2026-12-17 from the map file's front block (FDAT 19): **72 and 74 are the same six-sided tube**, 1,342 wide, 1,600 high and 6,000 long (from z 0 back to -6,000; 12 points, 6 side faces), differing only in which part of the texture they show: the beam, in two looks. **73 is a ball of radius 1,000** (62 points, 72 faces): the blast at the muzzle or the hit. Their textures were not looked at |

### 7.3 What the recomp's converted runs add (2026-12-17)

Missions 13, 12, 2, 1, 0 and 15 now run as converted MoA code on Phantasma's engine (ACG1PLUS PRs #97, #100,
#102, #108; `docs/moa-import.md` on those branches). These runs are the recomp, not the MoA disc, so they
confirm a spec only where the converted code is the mission's own. Seen there:

- **m13:** the drop-ship intro plays, the three trucks drive their route, take damage, shoot back and can be
  destroyed; a truck reaching the end of the route ends the mission with no reward (the spec's `escape`). The
  win path (all trucks down) and the gunship were not played.
- **m13, do not copy:** its 4 MTs are let go by their drop ships and their object slot is cleared about a second
  after touching ground. This is an open fault of the conversion (seen before and after the switch-table fix),
  not a mission rule.
- **Two MoA-only engine routines** were read to stand them in (PR #102; all seven modules call the first, m3,
  m7, m13, m16 and m19 the second, `last-seven-needs.md`): the hit level
  `0x8007B354` (0-5, from the object's max AP at object +0x16C) and the texture scroll starter `0x8005CCF0`
  (m13 uses kind 1 only). ACR already plays the hit level (its `acr_gen1_battle.c`); the scroll is show only.
- **Shot hit test `0x800730A4`** (m12, m2; PR #108): MoA has a third check, shots can also hit some flagged
  effect records (`0x8008E3C0`). The missions only ask "hit or not". An engine that leaves it out loses only
  shots stopped by those effects.
- **m1:** the intro film is what raises lift 58 under the player (section commands hatch 57 open, lift 58 up,
  120 passes); skipped without them the player starts below the sea line and fails at once. ACR already carries
  these as the cutscene's `sections` (its RUNNER.md, chat 4i); the same trap waits in any mission whose film
  moves the floor the player stands on.
- **m12:** the MT step routines are handed out through a switch table; the conversion missed them at first and
  every MT slid and sank. A reminder for hand readings too: routines reached only from a jump table are live.

### 7.4 The seven missions' door, lift, switch and point routines are the played missions' code (2026-12-17)

Each handler a module names (set-up routine, then the message / step routines it installs) was compared with the
13 modules ACR already plays: same instructions in a row from the routine's start, with call targets and address
halves masked (so it is "the same code built at another address", not a byte compare; the count is where the run
of equal instructions ends, often the routine's end).

| Mission | Handler | Routine | Same as | Equal for |
|---|---|---|---|---|
| m5, m7, m16, m19 | section 0 (door) | `0x800A36E8`, `0x800A38BC`, `0x800A2DA4`, `0x800A641C` | m1 `0x800A43C8` | 373 instructions |
| m5, m7, m16, m19 | section 1 (lift): installs two routines | m5 `0x800A3890` / `0x800A3980`, m7 `0x800A3A64` / `0x800A3B54`, m16 `0x800A2F4C` / `0x800A303C`, m19 `0x800A65C4` / `0x800A66B4` | m1 `0x800A4570` / `0x800A4660` | 267 / 207 |
| m7, m16 | section 2 (switch): installs | m7 `0x800A3ADC`, m16 `0x800A2FC4` | m1 `0x800A45E8` | 237 |
| m16 | section 3 (breakable): installs | `0x800A3474` | m1 `0x800A51B8` (the hull pieces' hit handler) | 58 |
| m6 | section 0 (the deck doors 132 / 133): installs two | `0x800A3FDC` / `0x800A44A0` | m14 `0x800A1628` / `0x800A1AEC` (m14's doors) | 462 / 157 |
| m6 | section 1 (the transport, section 151) | `0x800A4CA8` | m1 `0x800A4F34` (m1's ship mover: the cruiser) | 219 |
| m6, m7 | m6 section 2, m7 section 3 (breakables) | `0x800A513C`, `0x800A419C` | m4 `0x800A2D3C` (m4's breakables) | 172 |
| m3, m5, m6, m13 | point handler (m3: 2, m5: 1, m6: 1, m13: 2) | m3 `0x800A3CB4`, m5 `0x800A3D9C`, m6 `0x800A5254`, m13 `0x800A4B50` | m1 `0x800A56A8` (m1's point handler 3) | 102 |
| m7 | point 1 | `0x800A42B4` | m1 `0x800A56A8` | 239 |
| m3, m5, m6, m7, m13 | the routine their other point handler installs | m3 `0x800A3CEC`, m5 `0x800A3DD4`, m6 `0x800A528C`, m7 `0x800A42EC`, m13 `0x800A4B88` | m1 `0x800A56E0` | 88 (m7: 225) |
| m3 | point 1: installs two | `0x800A3AA8` / `0x800A3B04` | m2 `0x800A32DC` / `0x800A3338` | 75 / 52 |
| m3 | section 0 (the bomb spots): installs | `0x800A39B4` | nothing in the played missions | its own code, 43 instructions, already read (spec m3, gimmick `bomb_spot`) |

So for doors, lifts, switches, breakables and the event points' boxes the seven need nothing new: they are the
routines ACR's runner already stands in for on m1, m2, m4 and m14. Two things stand out. **m6's transport runs on
m1's ship mover** (the cruiser's code) with its own two key records (spec m6, gimmick 151). **m3's bomb-spot
section handler is the only routine with no twin** in the played missions, and it is short and already read
(spec m3: used by the player, it fires the mission's event hook once).

**The unit kinds, the same way** (each type's set-up routine followed to the routines it installs; "m12 `…` / 701" =
equal to that routine of mission 12 for 701 instructions from its start):

| Kind | Where | Installed routines and their twins in the played missions |
|---|---|---|
| `mt-7000` | m6 type 2, m13 type 3, m16 type 2 | all four are m12's MT: `0x800A1C24` / 701, `0x800A2290` / 290, `0x800A20A8` / 412, `0x800A24B4` / 153. Nothing new |
| `big-mt` | m6 type 1 | m12's MT for three of four (`0x800A1C24` / 47 then its own, `0x800A2290` / 253, `0x800A24B4` / 116); the per-step routine `0x800A2784` is its own (as `enemy-units.md` §8c says) |
| enemy ACs | m3 type 4, m5 type 5, m7 type 5, m16 types 1 and 3 | the enemy-AC library of the played missions (long equal runs, up to 2,906 instructions); m7 type 4 shares m17's `0x800A1898` / 105 |
| final boss | m19 type 1 | hit routine `0x800A599C` = m0's library hit `0x800A6D44` / 211; state and think equal the library's only for their first 17 / 25 instructions (the changed copy, `enemy-ac.md` §9a); `0x800A392C` its own |
| `flyer-gun-missile` | m3 type 3, m13 type 1 | two of four are m1's (`0x800A20E0` / 33, `0x800A2BEC` / 58); the other two (m3 `0x800A34EC`, `0x800A30BC`; m13 `0x800A28A4`, `0x800A2474`) have no twin |
| `drone-missile` | m5 type 3 | `0x800A262C` = m2's `0x800A1B7C` / 155; `0x800A22F8` and `0x800A23F0` have no twin |
| `turret-burst`, `turret-single`, `emitter-3` | m5 types 1 and 2, m7 type 2 | one routine each is m1's (`0x800A3430` / 23 and 51; `0x800A3938` / 36); the others have no twin |
| `vehicle` | m7 type 3, m13 type 2 | two short routines equal m0's (`0x800A1600` / 33, `0x800A1648` / 15); the two that drive the route (m7 `0x800A25F0`, `0x800A2640`; m13 `0x800A2FBC`, `0x800A300C`) have no twin |
| `carrier` | m3 types 1 and 2, m5 type 4, m13 type 4 | no twin in the played missions (none of them has a drop ship). m3 type 1, m5 and m13 open alike (67 equal instructions between m3 and m5); m3 type 2 (Toll-Keeper's ship) is separate |

A short equal run (under about 40 instructions) can be a shared opening rather than a shared routine; the long runs
are the safe ones.
