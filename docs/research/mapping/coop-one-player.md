# Co-op over link cable: where the missions engine assumes one player (PP, 2026-12-20)

**Disc: Project Phantasma USA (SLUS-00670).** Static read only, nothing was run. Tool:
`tools/mapping/coop/one_player_spots.py FDAT_DIR --md` (reads your own disc's FDAT entries and prints every
number and the table below). Disc position of any engine address = FDAT 202 + (address − `0x800490D0`);
mission code files load at `0x80097A38`.

Why: the owner asked for co-op in missions over the link cable (each console runs its own copy, only the
controllers go across, as on a real cable). The disc has no co-op. Its link engine (FDAT 203) is 1v1 versus only,
and the missions engine (FDAT 202) has room for one player. This note measures how much of the missions engine
would have to learn about a second player.

## In plain words

- **The VS engine asks "which player is this?" ; the missions engine never does.** VS reaches a player through
  the current-player pointer `0x8003BD00` (301 places) and runs the per-player work once for each player. The
  missions engine reads player 1's block (`0x800424E8`) and player 1's AC object (pool slot 0, `0x801E2DE0`)
  straight from fixed addresses: **1,041 places in 91 routines, and not one use of the pointer.**
- **Two thirds of that is fight code VS already runs for two players.** 59 of the 91 routines have a twin in the
  VS engine (movement, boosting, turning, blade, guns, missiles, cannons, lock-on, damage, camera, HUD, radar).
  They hold 678 of the 1,041 places. The logic is known to work per player; only the fixed address is in the way.
- **One third is missions-only** (32 routines, 363 places): start-up, the per-step player "think", hit handling
  for scenery, the payout, and some routines nobody has named yet. The biggest unknown is `0x8004E9D4`
  (60 block places + 10 object places, reads AP and many stat-block fields; probably fight set-up).
- **Enemies already choose their target by distance.** The target pick `0x800714C0` takes the nearest object of
  another team (`stage-enemies.md`). A second player AC in the pool on the player's team should be picked up by
  that rule without changes. Not tested.
- **The 17 mission code files also look at the player directly:** 301 block places and 495 object places in
  total. The object reads are almost all position (+0 kind/flags, +8 x, +0xA y, +0xC z) and +0x32: mission
  scripts checking where the player is (area triggers, "reach the point", escort range). For co-op each needs a
  rule: "player 1" (simplest), "either player" or "nearest player". The block reads are mostly one shared run of
  +0x226…+0x245 (14 files) plus +0 / +0x10.

## Counts

| Module | Player block 1 | Player block 2 | Pool slot 0 (player AC) | Via current-player pointer |
|---|---|---|---|---|
| 202 missions | 854 | 0 | 187 | 0 |
| 203 link | 41 | 19 | — | 283 |
| 204 VS | 76 | 58 | — | 301 |
| 205 arena | 157 | 220 | — | 285 |
| mission files 0, 5 … 80 | 301 | 0 | 495 | 0 |

(A "place" is one instruction whose address is built from a constant and lands in that record. The VS / arena
counts for block 1 and 2 are mostly set-up and copies; their fight code goes through the pointer.)

## What co-op would need, in order

1. **Redirect the fixed addresses.** In a recomp this does not have to be 1,041 hand edits: when our build
   translates FDAT 202, the constant `0x800424E8 + offset` (and `0x801E2DE0 + offset` for the AC object) can be
   turned into "current player's block + offset" / "current player's AC + offset", with player 1 as the default.
   One rule in our build step, applied to the 678 fight-code places first. Not built; needs a look at how the
   framework lets us hook the translation (`patches/psxrecomp/`).
2. **A second player AC in the pool** (slot 1 or a free slot, kind 5 like slot 0), with its own block at
   `0x80042890` (block 2, already reserved by every engine), placed beside player 1 at the start.
3. **Run the player part of each step twice**, setting the current player before each run, the way VS does
   (`0x80017E1C` / `0x80017E7C` set the pointer). Camera `0x80080B38` and HUD `0x80060698` run only for the
   console's own player (each console draws one view), which is simpler than VS's split screen.
4. **Mission rules for two:** failure when both are down (or one, owner's choice), mission-file player checks
   (above), payout and results on each player's own save.
5. **The cable: lockstep.** Each console sends its pad every frame; both run the same frame with both pads. The
   link engine already does this for versus (per-frame packet with check bytes, `link_players` `0x8003BD04`,
   role handshake at `0x8004DB20`), so its protocol is the model. Things that must match on both sides:
   - the random number `0x8003BD1C`, stepped every frame by the pad reader `0x80059104` using the pad value:
     both consoles must feed it the same pad in the same slot, and start from the same seed;
   - the same mission, ACs, start frame, and any option that changes game logic rather than the picture
     (check DRAW DISTANCE / MODEL DETAIL before allowing them to differ);
   - a check value each frame (position or AP of both ACs) so a desync is caught at once.

First test once 1–3 exist: two windows on one PC joined by an emulated cable (the planned Link Versus set-up),
one simple mission, both ACs moving and shooting, enemies picking either player.

## Open

- `0x8004E9D4` and the other 34 routines marked `?` below: what they do (most are missions-only).
- 9 missions-only routines touch the player AC object only (`0x80071CD4`, `0x8008BA7C`, `0x80089240` …): likely
  scenery/object rules that treat slot 0 as "the player"; each needs "either player" or "this player".
- Which pad the random step uses in missions (player 1's only, or both).
- Whether the mission scripts' block reads (+0x226…+0x245) are per-player data or mission data kept in block 1.
- Twin matching uses the `engine_copies.py` rule; a routine with no twin may still have a changed one in VS.

## Routines in the missions engine that use player 1 directly

Offsets are hex. "What" comes from `engine-copies.md`, `feel-diff.md`, `radar.md`, `stage-enemies.md` and
`renderer.md`; `?` = not named yet.

| Routine (202) | What | File offset | Block 1 | Slot 0 | VS twin (204) | Block offsets | Object offsets |
|---|---|---|---|---|---|---|---|
| `8004A68C` | engine entry (module start) | 0x15BC | 7 | 0 | `8004A250` | 0 10 25D |  |
| `8004D75C` | pa archive/anim set-up (player 1 only) | 0x468C | 12 | 0 | `8004D820` | 0 281 283 284 285 286 287 288 289 28A |  |
| `8004DAD4` | engine start-up | 0x4A04 | 4 | 1 | — | 0 25D 282 | 0 |
| `8004E330` | radar: world → radar position | 0x5260 | 3 | 0 | `8004E698` | 0 276 |  |
| `8004E4F4` | radar: area box lines | 0x5424 | 0 | 3 | `8004E85C` |  | 0 8 C |
| `8004E644` | ? | 0x5574 | 4 | 4 | — | 0 204 276 27F | 0 8 A C |
| `8004E8C0` | radar: missile blips | 0x57F0 | 0 | 1 | `8004EC30` |  | 0 |
| `8004E9D4` | ? | 0x5904 | 60 | 10 | — | 0 10 19 1E 20 226 236 23A 23E 242 24C 24E 250 252 254 256… | 0 8 C 12 160 162 |
| `8004FA9C` | ? | 0x69CC | 3 | 6 | — | 0 220 | 0 8 A C 12 |
| `80050428` | ? | 0x7358 | 3 | 0 | — | 0 2E 30 |  |
| `80051670` | ? | 0x85A0 | 2 | 0 | — | 0 282 |  |
| `8005F2AC` | model call (draw) | 0x161DC | 0 | 33 | `8005E0D4` |  | 0 8 C E 10 16 2C 30 32 60 64 65 6A 6C 6E 72 74 76 148 15C |
| `80060698` | per-view HUD | 0x175C8 | 11 | 4 | `8005EF80` | 0 18 80 84 B4 2DE 2E0 334 | 0 3C 3D |
| `8006B6A0` | splash: object search | 0x225D0 | 0 | 1 | `8006A620` |  | 0 |
| `800702EC` | move a section, carrying objects | 0x2721C | 0 | 18 | `8006F15C` |  | 0 8 A C 28 2A |
| `8007079C` | move a section, carrying objects (lifts) | 0x276CC | 0 | 18 | `8006F60C` |  | 0 8 A C 28 2A |
| `800714C0` | enemies: target pick (nearest object of another team) | 0x283F0 | 0 | 2 | — |  | 0 |
| `8007196C` | ? | 0x2889C | 0 | 1 | `800704C4` |  | 0 |
| `80071CD4` | ? | 0x28C04 | 0 | 10 | — |  | 0 8 A C 16 36 38 6C |
| `80072018` | ? | 0x28F48 | 0 | 1 | `80070834` |  | 0 |
| `80072074` | ? | 0x28FA4 | 0 | 1 | `80070890` |  | 0 |
| `800723B0` | ? | 0x292E0 | 0 | 3 | `80070BCC` |  | 0 8 |
| `800724B4` | ? | 0x293E4 | 0 | 7 | `80070CD0` |  | 0 8 32 6A 6C |
| `80072FD8` | AC damage formula (player hit) | 0x29F08 | 1 | 0 | `800717F4` | 27B |  |
| `800730A4` | damage routine (hit → AP) | 0x29FD4 | 0 | 1 | `800718D0` |  | 0 |
| `8007528C` | landing decision | 0x2C1BC | 0 | 1 | `80073B00` |  | 0 |
| `80076390` | pause / pad | 0x2D2C0 | 14 | 0 | `80074BE0` | 0 8 C 258 |  |
| `8007684C` | ? | 0x2D77C | 0 | 2 | `80075110` |  | 0 |
| `80076880` | body set copy to AC object | 0x2D7B0 | 0 | 1 | `80075144` |  | 0 |
| `80076F84` | ? | 0x2DEB4 | 0 | 2 | — |  | 0 16 |
| `800770C0` | ? | 0x2DFF0 | 11 | 0 | — | 0 8 C 220 222 224 2A8 2AC |  |
| `8007711C` | ? | 0x2E04C | 6 | 0 | — | 0 220 222 |  |
| `80077244` | ? | 0x2E174 | 9 | 0 | — | 0 4 8 C 278 |  |
| `800772C0` | per step: think message to player object | 0x2E1F0 | 3 | 4 | `8007573C` | 0 8 C | 0 54 |
| `80077460` | ? | 0x2E390 | 8 | 0 | — | 0 28E 290 292 294 2B2 2B3 2C6 |  |
| `800774C0` | turn helper | 0x2E3F0 | 4 | 0 | `80075B8C` | 0 8 29A 29C |  |
| `80077690` | quad crouch root motion | 0x2E5C0 | 8 | 0 | — | 0 4C 214 216 2B6 2B7 2B8 2B9 |  |
| `80077810` | ? | 0x2E740 | 9 | 0 | `80075EDC` | 0 266 |  |
| `80077954` | ? | 0x2E884 | 3 | 0 | `80076020` | 0 214 216 |  |
| `800779B8` | ? | 0x2E8E8 | 3 | 0 | `80076084` | 0 214 216 |  |
| `80077A1C` | turning | 0x2E94C | 3 | 0 | `800760E8` | 0 4C 216 |  |
| `80077B1C` | ? | 0x2EA4C | 3 | 0 | `800761E8` | 0 4C 216 |  |
| `80077C20` | recover turn | 0x2EB50 | 7 | 0 | — | 0 8 4C 218 21A 29A 29C |  |
| `80077D4C` | booster flame off | 0x2EC7C | 1 | 0 | `80076420` | 2C4 |  |
| `80077D78` | booster flame on | 0x2ECA8 | 1 | 0 | `80076450` | 2C4 |  |
| `80077DE8` | beam mesh toggle | 0x2ED18 | 1 | 0 | — | 2B1 |  |
| `80077E08` | beam mesh off | 0x2ED38 | 1 | 0 | `800764EC` | 2B1 |  |
| `80078214` | blade ground sweep | 0x2F144 | 17 | 0 | — | 0 38 3A 3B 3C 3F 40 42 43 44 47 2B0 2B1 |  |
| `80078350` | blade swing step | 0x2F280 | 25 | 0 | `80076A5C` | 0 8 38 48 84 216 25B 28B 296 2A0 2B0 2B1 2BE |  |
| `800787FC` | blade air sweep | 0x2F72C | 17 | 0 | `80076F24` | 0 38 3A 3B 3C 3F 40 42 43 44 47 2B0 2B1 |  |
| `80078990` | air slash step | 0x2F8C0 | 29 | 0 | — | 0 8 20 38 3A 42 84 94 96 97 98 9B 208 20A 20E 216 2A0 2B0… |  |
| `80078DF0` | ground boost | 0x2FD20 | 16 | 0 | `80077560` | 0 20 210 212 214 216 2B6 2B7 2B8 2B9 |  |
| `800791BC` | rise / air / gravity | 0x300EC | 14 | 0 | — | 0 8 20 208 20A 20C 20E 214 216 2A0 |  |
| `8007953C` | ? | 0x3046C | 1 | 0 | `80077CE8` | 2C4 |  |
| `80079678` | drop all locks | 0x305A8 | 15 | 0 | `80077E28` | 0 24 28 2A 2C 2E 80 84 90 92 B4 C0 220 |  |
| `800796CC` | lock-on guns | 0x305FC | 79 | 0 | `80077E7C` | 0 80 84 88 8C 8E 90 92 94 96 97 98 9A 9B 9C 9E A0 A2 A4 A… |  |
| `80079BE8` | lock build-up (missiles) | 0x30B18 | 72 | 1 | `800783D0` | 0 22 24 28 2A 2C 2E 30 32 34 80 84 88 94 96 98 9A 9C 9E A… | 0 |
| `8007A2B0` | ? | 0x311E0 | 3 | 0 | `80078AFC` | 0 1E 20 |  |
| `8007A308` | ? | 0x31238 | 1 | 0 | `80078B54` | 2C4 |  |
| `8007A340` | gun fire | 0x31270 | 11 | 0 | `80078B8C` | 0 8 84 9A 9C 9E 220 28C 2A2 |  |
| `8007A8F4` | missile volley | 0x31824 | 13 | 0 | `80079158` | 0 24 80 84 9A AA B4 CC CE DA |  |
| `8007ABE0` | missile fire | 0x31B10 | 20 | 0 | `80079444` | 0 8 22 24 80 84 9A AA B4 DA 2A2 |  |
| `8007AE64` | cannon fire | 0x31D94 | 38 | 1 | `800796D4` | 0 8 C 1A 84 94 AC 21C 280 28C 296 298 2A0 2A2 2A6 2AA | 0 |
| `8007B714` | hit callback | 0x32644 | 1 | 1 | — | 1A | 0 |
| `8007BAD4` | ? | 0x32A04 | 6 | 0 | — | 0 18 218 21A 21C 2E0 |  |
| `8007BB58` | AC per-step update (swing, energy, interceptor) | 0x32A88 | 73 | 1 | `8007A48C` | 0 8 C 18 19 1E 20 84 94 97 98 9B 220 258 267 268 26A 26C … | 0 |
| `8007C628` | fight-start scale-in | 0x33558 | 54 | 0 | — | 0 18 19 1E 20 4C 204 208 20A 20C 20E 210 212 214 216 21E … |  |
| `8007CA28` | ground handler | 0x33958 | 38 | 0 | `8007B42C` | 0 8 12 1A 20 4C 210 214 216 2A0 |  |
| `8007E2D0` | pad handler | 0x35200 | 11 | 0 | — | 0 8 12 20 296 2A0 2A6 |  |
| `8007E4D4` | ? | 0x35404 | 1 | 0 | — | 12 |  |
| `8007E7E4` | drive handler | 0x35714 | 11 | 0 | `8007D27C` | 0 210 212 214 216 2B5 2B6 |  |
| `8007EE10` | air handler | 0x35D40 | 23 | 0 | `8007D8B8` | 0 20 4C 214 216 280 |  |
| `8007FE0C` | quad / cat pad decider | 0x36D3C | 8 | 0 | `8007E8C0` | 0 8 20 280 296 2A0 2A6 |  |
| `8007FEB4` | ? | 0x36DE4 | 13 | 0 | — | 0 8 12 296 298 29A 29C 2A6 2AA |  |
| `8008019C` | quad / cat body tilt | 0x370CC | 3 | 0 | `8007EC7C` | 0 4C 2B4 |  |
| `8008076C` | ? | 0x3769C | 4 | 0 | — | 0 24 80 258 |  |
| `80080B38` | camera | 0x37A68 | 5 | 9 | `8007F704` | 0 220 258 25A | 0 8 A C 12 60 6C |
| `800810D8` | hit dispatcher | 0x38008 | 1 | 1 | `8007FD44` | 254 | 0 |
| `8008122C` | splash damage | 0x3815C | 0 | 1 | `8007FEC8` |  | 0 |
| `80084F44` | chips (debris) | 0x3BE74 | 0 | 1 | `80083BE0` |  | 0 |
| `80087F04` | notice to a target | 0x3EE34 | 0 | 1 | `80086BA0` |  | 0 |
| `80087F68` | ? | 0x3EE98 | 0 | 1 | `80086C04` |  | 0 |
| `80088324` | ? | 0x3F254 | 0 | 1 | `80086E88` |  | 0 |
| `80088534` | swing-start wall test | 0x3F464 | 0 | 1 | `80087098` |  | 0 |
| `800889B4` | reticle tilt back | 0x3F8E4 | 7 | 0 | `80087314` | 0 220 222 258 |  |
| `80088E30` | mission payout | 0x3FD60 | 9 | 1 | — | 278 2DE 2E0 2EE 2F0 2F2 304 330 | 160 |
| `80089240` | ? | 0x40170 | 5 | 8 | — | 0 8 C 12 2C4 | 0 32 |
| `8008A558` | ? | 0x41488 | 1 | 11 | — | 25A | 0 32 60 148 15C |
| `8008B95C` | ? | 0x4288C | 1 | 0 | — | 27E |  |
| `8008BA7C` | ? | 0x429AC | 1 | 12 | — | 27E | 0 8 B C F 12 2A |
| `8008BD7C` | ? | 0x42CAC | 2 | 0 | — | 8 27E |  |
