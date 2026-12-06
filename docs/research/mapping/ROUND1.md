# Mapping round 1 — results (2026-11-26)

All 8 lanes of `PLAN.md` finished the same day and were merged into `main` (PRs #1–#8). Everything is a
**static read** of the owner's own discs (Project Phantasma USA = PP, Master of Arena USA = MoA). Nothing was
seen running on PP yet. Lane write-ups: project docs `claude/mapping-<lane>.md`; full notes in this folder.

## Where we stand, in plain words

- **We can find our way around Phantasma.** The disc layout, every code module, where each one loads, and a
  table pairing 4,199 MoA routines with their PP twins at high confidence (521 medium) are in
  `docs/research/xdisc/`. Old MoA research can now be carried over by lookup instead of by hand.
- **The main records are laid out on PP**: the two player blocks, the AC objects, the object pool (bullets,
  missiles), the compiled stat block, the save block, the mission table, the mail block and the hub.
  The rule for moved fields is known (AC object −8/−9 bytes, player block +8, one missing byte in the stat block).
- **How every mode starts is written down** (title, load, new game, hub, VS, arena, missions, test fight, link),
  with the list of what a launcher direct start must replay (`boot-loads.md` PP-12).
- **Why Phantasma feels different is explained from code**: hit stun (almost every hit is a 1-frame flinch on PP
  because PP's stability is ~6× MoA's), weaker generators, smaller lock boxes on rifles, a stronger interceptor,
  locks kept after a blade swing. Kaze lives in animation data (PA11/13/27); MoA replaced those files.
- **Why Phantasma's AI feels stronger is explained from code**: it fires the instant you're lined up. MoA's AI
  rolls dice to shoot, holds shots back 10–20 frames, but aims ahead and dodges. PP's AI records are 49 × 60
  bytes inside the arena module.
- **Room for MoA content**: the save has room (47 free mission slots, 50 free mail slots, 4 KB unused); the
  tight spots are the disc archives and the menu's memory, so MoA content will come from our own pack.
- **Performance**: every fight engine caps itself at about 22 fps by design, and PP never reads VRAM back during
  a fight (good for the render thread). Top suspect for slowness: disc code that isn't pre-compiled.

## Decisions made during the round (owner)
- Kaze as a setting: Original / Both sides / Off (default Original). `feel-diff.md` §8b.
- When MoA opponents come over: a settings toggle between Phantasma-style and MoA-style AI. `ai.md`.
- Import rule: keep PP's animation files, PP's numbers for shared parts, PP's hit stun and stability; add MoA's
  new parts beside them. `feel-diff.md`, `content-data.md` §5.

## Merged at the end of the round
- Lane 3's 43 RAM rows went into the shared `ram-map.toml`. 40 of those addresses were already there, carried over
  from MoA by tool. Lane 3 read them directly on PP, so its size and meaning were taken. 13 rows were renamed
  where the carried-over meaning was wrong (for example 0x800424E8 is player block 1, not a sound flag; Lane 4
  agrees). The old meaning stays in the row's text. 3 rows were new.

## Live tests waiting (none need writing code; most run in DuckStation on the real PP disc)

| # | From | Test | Needs |
|---|---|---|---|
| 1 | Lane 4 | 5 checks in VS: AP, state, energy, clock, stagger (`battle-system.md` PP test list); includes Lane 1's "AC +0xCC changes while boosting" | DuckStation memory view |
| 2 | Lane 8 | Watch the mission table T and mail block S across one mission win and one loss; load a save and check S+0x40 before and after opening Mail | DuckStation |
| 3 | Lane 3 | First boot/load check, `boot-loads.md` PP-14 | DuckStation |
| 4 | Lane 6 | Cheats `801DBA7C 0000` (no lost track) and `801DBA96 1000` (always blade lunge); count one opponent's shots in 30 s, PP vs MoA | DuckStation |
| 5 | Lane 2 | Kaze check (XCA-00 + AN-K1 + LN-1001, standing, Down + R1 without boost); hit stun with WG-RF/5 and WG-HG1; energy refill timing (`feel-diff.md` §7) | real PP, DuckStation |
| 6 | Lane 7 | Test A: 2-minute VS fight on the existing MoA build (Deck + Windows), send `psx_last_run_report.json` and FPS. Test B: Deck FPS with `PSX_RENDER_THREAD=1 %command%` vs without | old MoA build |
| 7 | Lane 7 | Test C: `host_profile.py` in VS and arena | **first PP build** |
| 8 | R2 PA | Hit size from the body file: plain VS; default AC, then XCA-00 + AN-K1 + LN-1001, then any caterpillar. Halfwords at `0x801D8030` / `0x801D8032` should read 100 / 212, 100 / 225, 112 / 150 (`pa-archives.md` §4) | DuckStation memory view |
| 9 | R2 PA | Body number: in VS, byte `0x80042769` (player 1 block + 0x281) = 0 with the default AC, 11 with XCA-00 + AN-K1 + LN-1001 (`pa-archives.md` §1) | DuckStation memory view |
| 10 | R2 stages | AI markers: arena fight on stage 23 or 29, then on stage 20. On 23 / 29 the opponent should now and then run to a ledge and boost up onto it; never on 20 (`stages.md` §3) | any build, eyes only |
| 11 | R2 screens | Garage TEST map: Garage → TEST → yes; the fight should be on mission map 19 (the test map), and byte `0x80042745` = 19 during it (`menus-screens.md` PP-2) | DuckStation memory view |
| 12 | R2 screens | Card names: LOAD DATA with an Armored Core 1 (USA) save on the card → listed; LOAD EMBLEM with an AC1 emblem file → expected *not* listed (PP's emblem list says BASCPS-94182, `menus-screens.md` PP-4) | real PP or DuckStation, an AC1 card |
| 13 | AC1 foundations | AC1 mode byte: `0x80039C5E` = 2 in a VS fight, 0 in a mission, 1 in a link fight (`../ac1/foundations.md` §3) | AC1 disc in DuckStation, memory view |
| 14 | AC1 foundations | AC1 slots: in a VS fight `0x801AB678` is 80–84, in a mission `0x8019F518` is the mission's slot; write down which stage / mission name goes with which number (`../ac1/foundations.md` §4) | AC1 disc in DuckStation, memory view |
| 15 | AC1 foundations | AC1 body number: `0x8004121B` = 0 with the starting AC and changes with core + arms + legs like PP's `0x80042769` (`../ac1/foundations.md` §4) | AC1 disc in DuckStation, memory view |
| 16 | AC1 records | AC1 AC object: in a VS fight, P1 velocity at `0x801AB748` + 0xCC changes while boosting (same place as PP; `../ac1/records.md` §1) | AC1 disc in DuckStation, memory view |
| 17 | AC1 records | AC1 stat block: in a mission `0x800411F8` = the engine mission number (1 for "Stop Terrorist Threat"); in VS P1 energy `0x80040FBE` starts at the capacity `0x80041204` (`../ac1/records.md` §3) | AC1 disc in DuckStation, memory view |
| 18 | AC1 records | AC1 save: in a real AC1 save file, the byte sum of +0x230 … +0xE13 equals the word at +0x200 (`../ac1/records.md` §4) | an AC1 save file (card image) |
| 19 | R2 missions | Placements past 64: play PP mission "Destroy Main Facility" (slot 7, its map has 93 placements). Byte `0x801E01E0` + 44 × 70 = `0x801E09A8` should turn 1 (spawned) or 3 (destroyed) at some point; MoA's engine would never touch it (`missions-import-pp.md` §1a) | DuckStation memory view |
| 20 | R2 missions | Message set byte: byte `0x8004276A` before a mission, once per value of the COM / voice option in the options screen; it should be 0, 1, 2 and the mission's COM lines should change voice with it (`missions-import-pp.md` §1) | DuckStation memory view |
| 21 | R2 leftovers | Volume and vibration bytes: in Options, turn the music volume down one step → `0x80041572` (default 62) changes; turn vibration off → `0x8004132C` = 0. In a VS fight `0x80041573` = the master value `0x80041570` (126) and `0x80041575` = the music value; when the match ends `0x80041573` falls to 0 in steps of 6 (`menus-screens.md` PP-1) | DuckStation memory view |
| 22 | R2 leftovers | AC surface mask: in a VS fight, P1 AC +0x3A = `0x801D811A` reads 7; in an arena fight the player's `0x801D1D5A` reads 7 too (`battle-system.md`, AC object) | DuckStation memory view |
| 23 | AC1 content | AC1 garage test: Garage → TEST → yes; during the fight `0x800411F8` = 70 and `0x8019F518` = 70 (`../ac1/content.md` §1) | AC1 disc in DuckStation, memory view |
| 24 | AC1 content | AC1 new game: right after NEW GAME the 160 bytes at `0x80031B34` equal those at `0x800B7174`, and `0x80031A94` has 1 at index 0 and 10 (`../ac1/content.md` §3) | AC1 disc in DuckStation, memory view |
| 25 | AC1 content | AC1 mail pictures: after "Exterminate Organisms" (slot 7) the mail "Giant Organisms" opens with 2 pictures (`../ac1/content.md` §2) | AC1 disc, a save near chapter 19 |
| 26 | AC1 import | AC1 mission chain: win "Destroy Floating Mines" → "Destruction of Ravens" starts without the menu; `0x8019F518` goes 48 → 49 (`../ac1/import-outlook.md` §1b) | AC1 disc, a save at chapter 36 |
| 27 | AC1 import | PP imports an AC1 save: in PP's LOAD pick an AC1 save; the garage shows the same AC (an AC1 back weapon id 21 WC-XP4000 is PP id 31) and credits are AC1's + 100,000 (`../ac1/import-outlook.md` §6) | PP disc + an AC1 save on the same memory card |
| 28 | AC1 import | AC1 hidden part: in "Secret Factory Recon" pick up the item → `0x80031AF3` (owned index 95, WM-S60/4) becomes 1; note anything drawn from screen-memory pages x 832–959, y 256–511 (`../ac1/import-outlook.md` §2, §4) | AC1 disc, memory view + VRAM view |
| 29 | AC1 import | AC1 gift: after "Remove Gun Emplacement" `0x80031AB2`, `0x80031AE4`, `0x80031AE6` are 1 (LN-SSVT, SP-SAP, SP-AXL); in a mission with an enemy AC, player block 2 `0x8004133C` stays unchanged (`../ac1/import-outlook.md` §2, §5) | AC1 disc, memory view |
| 30 | R3 build helpers | Pre-compile list: in the first PP build's run report (`psx_last_run_report.json`), play one mission, one VS fight and one arena fight; every overlay listed as loaded should be one of the 71 files in `performance.md` §7 or FDAT 201–206, and none of the 7 never-loaded arena files (107, 112, 132, 137, 157, 187, 192) should ever appear | **first PP build** |
| 31 | R3 build helpers | Link roles: in a link fight (two linked sessions), on one side `0x8003BCF0` = 1 and `0x8003BD04` = `0x800424E8`, on the other `0x8003BCF0` = 0 and `0x8003BD04` = `0x80042890`; both screens show each AC with its own paint (if the master's own AC shows the other's colours, the texture guess in `boot-loads.md` PP-8a is wrong); note which controller moves "me" on each side | **Link Versus build (0.5)** or two linked emulators |
| 32 | Build chat (0.0.x) | **Deck build from an exFAT USB drive**: the portable folder on a USB stick (exFAT), built with `bash "Build ACG1PLUS.sh"` and started with `bash "Start ACG1PLUS.sh"` on the Steam Deck, also from Game Mode. The build's step 0 says whether the drive lets programs run; if not, does it work from the Deck's own disk? Do saves, settings and caches stay on the stick? Time and size of the first build (`docs/building.md`) | first Deck build (0.1) + an exFAT USB drive |
| 33 | Build chat (0.0.x) | **Load times from USB**: time boot to title, title to hub, and a VS and an arena fight load, with the folder on the USB drive vs on the internal disk (Windows and Deck) | first PP build + USB drive |
| 34 | R3 MoA rows | VS names on PP: rename player 1 and player 2 in VS and watch `0x8003BDB0` (P1) and `0x8003BDD4` (P2), 36 bytes each (AC name then pilot name); they should change, `0x8003BD2C` should not (`moa-rows-pp.md`) | first PP build |
| 35 | R3 parts | Shop stock on PP: start a NEW GAME, then `0x800343F0` + 157 (WM-S40/1) = 1 and + 158 (WM-S40/2) = 2, `0x800342F0` + 157 = 1; buy one WM-S40/2 and its stock drops to 1 while owned + 158 becomes 1; set a stock byte to 127 (e.g. + 161) and buy: it stays 127 (`parts-pp.md` §2) | PP disc in DuckStation, memory view |
| 36 | R3 parts | Paint pattern textures: in the garage pick CHANGE PATTERN → WOODLAND (pattern 1); the head's texture at VRAM (768, 352) should match HEAD_T entry 18 + head id (`parts-pp.md` §1) | PP disc in DuckStation, VRAM viewer |
| 37 | R3 opponents | Arena line-up on PP (`ai.md` §3a): (a) with a cheat 8-bit write `30042AEC 0000` (opponent uses record 0, the rank 1 AI) fight the rank 49 opponent and strafe fast in front of it: it should keep turning onto you at once, unlike without the cheat; (b) on a fresh save set the rank to 30 once (`80043A78 001E`, then remove the code), challenge the opponent just *below* you and win: the rank should become 29; (c) try to challenge two places above: refused (tone only) | PP disc in DuckStation |
| 38 | Stage enemies | Mission hit = half the VS loss (`stage-enemies.md` §5): in Infiltrate Amber Base with the default AC, let one light MT (AP 2,500) fire one burst; each shot should take **70 AP** off the HUD (not 140). Memory: `0x801E2F40` (player object +0x160, quarters) drops by 280 a shot | PP disc in DuckStation, memory view |
| 39 | Stage enemies | Light MT dice (§4 A): stand still in its sight at about 5,000 units; count ticks between bursts (expect an average of about 12 ticks, 3 shots each, 2 ticks apart), and see it stop firing when a wall is between you | PP disc, frame advance |
| 40 | Stage enemies | No lead (§3): circle-strafe a light MT at full boost at 4,000 units: its shots should land behind you; standing still, every shot hits | PP disc |
| 41 | Stage enemies | Stealth ignored (§3): fit a stealth part (if one is owned) and check mission enemies still turn to you and fire | PP disc, a save with a stealth part |
| 42 | Stage enemies | Turret (§4 B) in Infiltrate Amber Base (type 2, AP 1,500): while aimed, one shot every 31 ticks, and it fires even with a wall between | PP disc, frame advance |
| 54 | Blade | Ground lunge (`blade.md` §4b): default AC vs default AC 1,000 apart, facing; swing without forward → P1 moves ≈ 511 (AC `0x801D80E8` / `0x801D80EC`); holding forward from the press → ≈ 695; while ground-boosting backwards → it stops and still lunges forward ≈ 511. Count steps from the press to the first movement | PP disc in DuckStation, memory view |
| 55 | Blade | Air slash (`blade.md` §5): P1 airborne with P2 in front and in the air → P1 flies at P2, one hit on the default AC ≈ 984 AP (246 × 4; MoA ≈ 738); with P2 behind (no target), boosting backwards → P1 keeps drifting backwards | PP disc in DuckStation |
| 56 | Blade | Wave timing (`blade.md` §7), Human PLUS ≥ 1, LS-2001: hold ✕ from before ○ → no wave; press ○ then tap ✕ ≈ 0.35 s later → wave. LS-3303 → three waves; MOONLIGHT → big fast wave, blue light | PP disc + a Human PLUS save |
| 57 | Blade | Beam look (`blade.md` §8): freeze-frame ground swings with LS-2001 and MOONLIGHT on the same arms: same beam? on/off every other frame? its colour and length against the AC (225 tall) | PP disc in DuckStation, frame advance |
| 58 | Blade | Blade hit sound (`blade.md` §6): which sound plays on each blade hit (ear, or the voice table `0x80041798`) | PP disc in DuckStation |
| 59 | Blade | Wave pass-through (`blade.md` §7): an LS-3303 wave into P2 with P1 lined up behind: does a wave that hits P2 carry on? | PP disc + a Human PLUS save |
| 60 | Blade | Locks around a swing (`blade.md` §9): missile-lock P2, ground-swing and miss: are the locks gone at the press, and do they come back during the swing? Then the same with an air slash (expected: gone at the end too) | PP disc in DuckStation |
| 61 | Blade | Turning through the swing (`blade.md` §4a): P2 strafes sideways during P1's ground swing; P1 should keep turning after step 7 | PP disc in DuckStation |
| 46 | Quad / cat | Drive speed (`quad-caterpillar.md` §3–4): LF-205-SF, hold forward from standing; P1 AC velocity +0xCC / +0xD0 grows 364 a step to length 3,640, eases to 0 in ~10 steps on release; LC-MOS18 84 / 840; a heavy back weapon changes nothing | PP disc in DuckStation, memory view |
| 47 | Quad / cat | Bunny hop: quad, then cat, hold ✕ on the ground for 5 s: a new jump on every landing? | PP disc |
| 48 | Quad / cat | Quad take-off: AC +0xCE on the first air step after the 7-step crouch = minus the rise top (not −16,000) | PP disc, memory view |
| 49 | Quad / cat | Energy: land a quad still holding ✕ and drive on: energy drops half the rise drain a step, no refill | PP disc, memory view |
| 50 | Quad / cat | Landings: drop a cat from high: keeps moving, no hard landing; a quad from the same height stops (anim 36) | PP disc |
| 51 | Quad / cat | Soft landing: quad air-steers forward and lands: drives straight on at speed, no landing animation | PP disc |
| 52 | Quad / cat | Back weapons: a quad can't fire a back cannon mid-air, a cat can; both fire on the ground without crouching | PP disc |
| 53 | Quad / cat | Sounds: quad leg loop (18) / cat tread loop (16) rise with speed; turn-on-the-spot loop; ids 14 / 5 on soft / hard landings | PP disc, ears |
| 62 | Weapon effects | 3D-model shot end effects on PP (`weapon-effects.md` §2): in VS fire WG-B2180 at a wall: a growing white fireball model (explosion #5, ~10 steps) appears; WG-B2120 shows only a flash + white flare, no fireball model; a WG-B2180 shot hitting the floor right next to the other AC still damages it (splash grows with the fireball) | first PP build |
| 63 | Weapon effects | Timed shell on PP (§3): WC-GN230 locked on a target bursts in the air near it with the big explosion sound (id 7) and three quick fireballs; unlocked it bursts at range ÷ speed steps. Then fire WC-IR24 once (owner: three barrels, 3 projectiles): count the shells in flight and pool records with update `0x8008169C`, and watch the ammo (slot +0x10): does one shot take 1 round or 3? | first PP build |
| 64 | Weapon effects | Dispensers (§4): WM-X5-AA bombs are white glows that fall faster each step and burst on the first thing touched; in a stage with water or a special floor (the flag-bit-0 polygons) a ring + stage sound 65 shows instead of the flash | first PP build |
| 65 | Weapon effects | Hit lighting (§8): a WG-RF35 hit lights the ground orange for a moment, WG-XC4 blue, WG-1-KARASAWA green, WG-HG235 not at all; a WG-B2120 rocket lights the ground under it while it flies | first PP build |
| 66 | Heavy cannons | Full-attack blast (`heavy-back-cannons.md` §6.1): one WC-GN230 and one WC-IR24 centre hit on a default AC; AP loss ≈ attack × factor ÷ 64 × ⅔, not ⅛ of it | PP disc, memory view |
| 67 | Heavy cannons | Self-hit (§6.2): fire at a target ~500 away; the shooter loses AP and staggers | PP disc |
| 68 | Heavy cannons | Trigger (§6.3): hold fire; IR24 repeats, GN230 needs a fresh press | PP disc |
| 69 | Heavy cannons | Fuse (§6.4): lock a still target at 6,000; the burst happens just short of it | PP disc, frame advance |
| 70 | Heavy cannons | Hold and cooldown (§6.5): AC +0x6D and +0x3F after a shot, in steps | PP disc, memory view |
| 71 | AC1 import pilot | "Stop Terrorist Threat" on Phantasma: make the pack with `--test-slot 1` (`../../ac1-import.md`), start any Phantasma mission from the menu; the log shows `AC1 mission 1 from the pack`, the mission plays to its end with AC1's radio texts (voices are still Phantasma's), "Combat system engaged" shows at the start, results screen comes up. Note: wrong sounds on enemies or objects, missing textures, anything that freezes | **first PP build** + AC1 disc |
| 72 | AC1 import pilot | **"FRIENDLY UNIT" on AC1 enemies**: in AC1 itself (real PS1 or emulator), play "Stop Terrorist Threat": do the MTs inside have a label next to them? On Phantasma with the pack (test 71) they show Phantasma's "FRIENDLY UNIT" although they attack. If AC1 shows no label, the label is a conversion fault to find (`../../ac1-import.md`, "Sandbox run") | AC1 disc (no build needed) |
| 73 | MoA missions (ACR) | **Eliminate Fugitive win** (`../missions/moa/specs/moa-m00.json`): destroy nothing, drive to the garage door on the far (+x) side (section 290, x ≈ 22,500, z ≈ 24,400): when it starts opening, two cutscenes play (the armored car, placement 5, appears), then COM 153 and "mission complete". Killing MTs is optional | MoA disc 1 in DuckStation |
| 74 | MoA missions (ACR) | Eliminate Fugitive radio: COM 151 at the start, Lana's line 10 a moment after you get control, line 11 about 190 ticks later (`m00_radio_counter` `0x800A87F8` counts) | MoA disc 1, memory view |
| 75 | MoA missions (ACR) | Eliminate Fugitive gate: walk into a locked gate (sections 153 / 154): COM 159 then Lana's hint 119 (once). Shoot the control device (section 285, 3,000 HP): COM 160 and both gates open. If the device is broken first, the hint never plays | MoA disc 1 |
| 76 | MoA missions (ACR) | Half damage in missions (`stage-enemies.md` §5): in Eliminate Fugitive let one MT (attack 200) hit the default AC; HUD AP loss per shot = 200 × shell factor ÷ 64 × ⅔ ÷ 2. Its bursts: 5 shots one every 2 ticks, then 11–18 ticks; no shots from 4,000 away | MoA disc 1, memory view |
| 77 | MoA missions (ACR) | **Destroy Giant Tank** (`moa-m15.json`): an intro cutscene shows the tank first, then the start sequence, then XA music 39 once COM 151 clears. Win = all 7 parts down (placements 4–10). A destroyed cannon keeps smoking where it died (its smoke point moves to the wreck). Placement 7 fires 4 missiles 8 ticks apart, then rests ~200 ticks | MoA disc 1 |
| 78 | MoA missions (ACR) | Start sequence in any mission: frozen for 36 ticks with COM 151, a sound at tick 22 (`mission_start_seq_tick` `0x80098CF4`); M+0x12 (`0x800A0DC2`) is 0xFFFF until release | MoA disc 1, memory view |
| 79 | MoA missions (ACR) | **Mission tick rate**: Destroy Cannon's clock starts at 6,600 ticks and the HUD shows 5:00; time it against a stopwatch (5:00 real = one tick a frame at 22 fps? or 2 frames?). Also watch M+0x14 (`0x800A0DC4`) for 60 frames | MoA disc 1, memory view |
| 80 | MoA missions (ACR) | Player drop = placement 0: at the start of Eliminate Fugitive the player AC (`0x801E7250`) sits at (−22,500, 0, 22,500) facing 2,048; Destroy Giant Tank (0, 0, −11,000) | MoA disc 1, memory view |
| 81 | MoA missions (ACR) | Eliminate Fugitive map block 10 (`mission_block10` `0x801BB750`, 365 records): what are they in the level (plants, lamps)? Poke one record's kind to 0xFFFF and see what disappears | MoA disc 1, memory edit |
| 82 | Ambient sound | Wind: stage 20 (or 26, 29, 30, 33, 35, 36), boost straight up: a gusty wind fades in a few thousand units up (`ambient-sound.md` §2) | PP disc |
| 83 | Ambient sound | Stage 21 the same: no wind at any height | PP disc |
| 84 | Ambient sound | Walk through water on 26, 28, 30 or 33: a splash on every step; on 24 and 35 the steps in water should be silent `?`. Owner: which stage number is the "Ocean Platform"? | PP disc |
| 85 | Ambient sound | Stages 25 / 28, stand on the ground near the low boxes: a low hum (id 122); stage 33 near z −8,640: id 110 | PP disc |
| 86 | MoA enemies (ACR) | **Think every 16 steps** (`../missions/moa/enemy-units.md` §1): in Eliminate Fugitive (MoA) watch one MT's command byte (its object +0x4A; pool = `0x801E7248` + 376 × slot) with `mission_step_counter` `0x801EA9D4`: the command only changes on steps where the counter mod 16 = the MT's slot number | MoA disc in DuckStation, memory view, frame advance |
| 87 | MoA enemies (ACR) | **Target distances are doubled** (§2, §4): in Eliminate Fugitive an MT that is 3,000 away from you keeps closing in (command 1) and only starts side-stepping inside 2,000. In Destroy Giant Tank a main gun's object +0x84 is 0xFFFF (asleep) beyond 7,500 from it and 0 inside; a heavy cannon switches at 10,000; the missile pod only fires within 12,500 | MoA disc, memory view |
| 88 | MoA enemies (ACR) | **Enemy-AC record** (`../missions/moa/enemy-ac.md` §1, §3): in Attack Terrorists, Goldy's object +0x110 = `0x800A87D8` and Super Bow's = `0x800A8D1C` (or the other way round: note which placement has which); +0x4B = mode, +0x138 = move set, +0x13A = wanted weapon, +0x13E flips 0 ↔ 1 as you cross 3,500 from it | MoA disc, memory view |
| 89 | MoA enemies (ACR) | **Direction signs** (`enemy-ac.md` §5): when an enemy AC's command byte (+0x4A) is 4 (walk side +1,024) or 0x33 (boost side +1,024), does it move to **its** left or its right? Same for 2 vs 3. Settles the sign for all 8-direction commands | MoA disc, memory view |
| 90 | MoA enemies (ACR) | **Brain clocks are refreshes, not steps** (§2): watch the move set (+0x138) of an AC whose sets are kept 180: it changes no sooner than 3 seconds apart on a stopwatch, also in a heavy scene where the game drops below 20 steps a second | MoA disc, stopwatch |
| 91 | MoA enemies (ACR) | **Lead** (§3 weapon +0x11): strafe at a steady speed in front of Goldy / Super Bow: gun shots should still land (lead 5), unlike MT shots, which fall behind you. Stop suddenly: the next shot passes ahead of you | MoA disc |
| 92 | MoA enemies (ACR) | **Kneel rule** (§4 cannon): Regulon (Recover Meteorite, legs class 0) kneels before every back-cannon shot; Nine-Ball (Eliminate Intruders, class 3) fires his standing | MoA disc |
| 93 | MoA enemies (ACR) | **Final boss gets faster after 100%** (§9): at the start of the Final Mission, word `0x800AC5FE` is 64 on a first play-through and 80 on a save with all 19 other missions complete (`0x8003EACB` ≠ 0); `0x800AC606` 1,536 instead of the file's value | MoA disc, two saves, memory view |
| 94 | MoA enemies (ACR) | **Kinds by model number** (`enemy-units.md` §3): view models 162, 181, 173, 166 and 206 of a mission map in a model viewer and write down what each is (drone or walker? Nine-Ball?); check that the silent type 3 in Eliminate Fugitive (appears at the last door) is Nine-Ball's AC | MoA work pack + model viewer, or MoA disc |
| 95 | MoA enemies (ACR) | **The "walkers" fly** (`../missions/moa/enemy-units.md` §8d): in Destroy Cannon watch a type-3 unit's y (object +0xA; pool `0x801E7248` + 376 × slot): it stays between −1,000 and −12,000 and the unit never touches the ground while alive. In Enter Abandoned Mine a type-2 unit stays 128–384 above the floor under it | MoA disc in DuckStation, memory view |
| 96 | MoA enemies (ACR) | **Burst turret rhythm** (§8a): in Enemy Fortress a type-1 turret (5,000 AP) fires 5 shots, one every 2 steps, pauses 2 steps and repeats (burst counter +0x47 runs 10 → 0), also when a wall is between you and it. A type-2 turret (3,000 AP) fires once every 60 steps and stops when it cannot see you | MoA disc, frame advance |
| 97 | MoA enemies (ACR) | **Missile drones** (§8b): in Enemy Fortress the type-3 reinforcements move. With you in front of one for 20 steps its +0x110 goes to 1, it snaps to face you, and 10 steps later two missiles leave at once | MoA disc, memory view |
| 98 | MoA enemies (ACR) | **Clock-fired emitter** (§8a): in Retrieve Secret Files a type-2 unit (8,000 AP) fires from its three muzzles in turn at steps 0, 50, 100, pauses 76 steps and repeats, with nobody near it and without turning. Note what the shot looks like (beam, flame, shell?) | MoA disc |
| 99 | MoA enemies (ACR) | **Indoor flyer mode swap** (§8d): a type-2 unit in Enter Abandoned Mine counts +0x114 from 100 to 0; at 0 its +0x110 flips about half the time. In mode 1 it faces you and fires 3 energy shots, in mode 0 bursts of 5 gun shots | MoA disc, memory view |
| 100 | MoA enemies (ACR) | **Big MT weapons** (§8c): in Assist Marine Lab the big MT's +0x118 flips every 128–255 steps (60 the first time) between the gun and a 3-shot spread; while you stand in front of it within 10,000 it launches 4 missiles 5 steps apart, then needs 120 steps | MoA disc, memory view |
| 101 | MoA enemies (ACR) | **Turret range is per placement** (§8a): read object +0x104 (u16) of two different turrets in Cavern Invasion and Board Spaceship; it should equal the distance at which each starts shooting, and twice the distance at which its +0x84 turns from 0xFFFF to 0. Also read byte +0x104 of a light MT in Assist Marine Lab (2 = solid shots) | MoA disc, memory view |
| 102 | MoA enemies (ACR) | **Mission 1's own target rule** (§8a): in Defend Submarine the guns and flyers go for you rather than the submarine while you are within four times its distance; stand on the submarine (map sections 59 / 60, your object +0x30) and they stop targeting you | MoA disc |
| 103 | MoA enemies (ACR) | **Flyer direction signs** (§8d; with test 89): when a Destroy Cannon flyer's command (+0x4A) is 6, does it slide to its left or its right? Settles 4 / 5, 6 / 7 and 8 / 9 | MoA disc, memory view |
| 104 | MoA enemies (ACR) | **Shot speed unit** (§9): the plain shot record's speed value is 900 (700 for the light MT). Frame-advance one MT shot in Eliminate Fugitive and measure how far it moves in one step | MoA disc, frame advance |
| 105 | Link cable default | **VS shows VERSUS (LINK)** (`link-cable-default.md`): on the stock PP build the title offers LINK instead of split-screen VS (owner, Windows, 2026-11-30). Live check: find PP's title VS decision, then try an "idle" serial status (0x05, then 0x05 + 0x80) and see which gives plain VS without breaking the link engine. (number may clash with a parallel chat: renumber on merge) | PP disc, first real build |
| 106 | MoA missions (ACR) | **A found part is kept** (`mission-spec.md` §3.7): in Destroy Berserk MTs pick up HD-HELM (blade button in front of it; "AC Head part acquired"), then abort or lose the mission. It should be in the garage. Static read: the missions engine adds it at once and has no code that takes it back; that the hub doesn't undo it is the guess to check | MoA disc |
| 107 | MoA missions (ACR) | **What a pickup looks like** (§3.7): go to the HD-HELM spot in Destroy Berserk MTs (factory floor past the first gate, far on the left). Is anything drawn there (a box, a wreck, a glint), or is it an empty spot on the floor? Same for P/CV in Assist MTs. Nothing was found that draws it | MoA disc, screenshot |
| 108 | MoA missions (ACR) | **Gate locks unlock, they don't open** (§5): in Eliminate Fugitive destroy the gate's control device: "Gate lock unlocked." and the gates stay shut until you use them (blade button). Also: with no blade fitted the button still opens a door, and a use that opens a door does not swing the blade | MoA disc |
| 109 | MoA missions (ACR) | **Respawning MTs** (§3.5): in Destroy Berserk MTs the four MTs by the production line come back at their spot with full AP while you stay near; after the line is destroyed they stay dead, and line 28 comes about 2 seconds (40 steps) after it breaks | MoA disc |
| 110 | MoA enemies (ACR) | **Drone facts from the chat 4b audit** (`enemy-units.md` §4a, §8b): a mission-0 drone far across the map still comes for you (no wake range); its body always points the way it flies; between two bursts while it keeps you in its sights it waits 5–9 steps (object +0x48 drops by 2 a step); a burst stops when you leave its aim box and goes on when you return | MoA disc, memory view |
| 111 | MoA enemies (ACR) | **Light MT shots are energy** (§8c): an Assist MTs / Assist Marine Lab light MT hit should cost what your energy defence says, not your shell defence (two ACs with very different energy defence take different damage from the same MT). Object byte +0x104 reads 0 | MoA disc, memory view |
| 112 | MoA enemies (ACR) | **Allied MTs and stray shots** (`enemy-units.md` §2, §8c-ally): in Assist MTs, stand near an allied MT with no enemy close by. Does it turn its gun on you (or on another ally next to it) and fire, and do those shots cost you AP? Does an enemy MT's burst that hits another enemy MT damage it? Object +0x50 of an ally = the object it picked | MoA disc, memory view |
| 113 | MoA enemies (ACR) | **Mission ACs fire the player's weapon shots** (`../missions/moa/enemy-ac.md` §12.1, §12.4): in Attack Terrorists, Goldy's two-at-once shots look and sound like AW-RF120's, Super Bow's gun like WG-HG512's and his cannon like WC-01QL's; Goldy's missiles leave three together, Super Bow's one a tick | MoA disc |
| 114 | MoA missions (ACR) | **Attack Terrorists' timing** (spec `moa-m11.json`): in the opening both ACs stand still while Ideal's and Superb Hunter's lines (95, 96) show; Lana's four lines (55–58) come about 0.4, 5.9, 11.3 and 16.8 seconds after you get control (9, 129, 249, 369 ticks) | MoA disc |
| 115 | MoA missions (ACR) | **Both Ravens are marked together** (m11 `0x800A2178`): destroy only one of the two, then fail or quit: neither Goldy nor Super Bow should be missing from the arena. Win: both are | MoA disc, arena list |
| 116 | MoA enemies (ACR) | **No wall test for an enemy AC's gun or launcher** (`enemy-ac.md` §12.2): stand behind a solid wall in a mission with an enemy AC: it keeps firing at you into the wall. (Cannon 3, the grenade type, is the one weapon that tests a sight line first; what it does when the line is blocked isn't read) | MoA disc |
| 117 | MoA missions (ACR) | **Defend Laboratory's gate lines play twice** (spec `moa-m17.json`, hook `0x800A1F0C`): each wave's "Enemy units detected near Gate …" line (Three, then One, then Two) shows twice, about 3 s of quiet radio apart; Gate Four's (Hustler One) only once. Each wave walks to the gate its line names | MoA disc |
| 118 | MoA missions (ACR) | **Hustler One's ending** (m17 `0x800A2018`): when his AP reaches 0 he does not explode; the ending film puts you and him face to face, his line 76 shows right away, then "Battle over" and mission complete. His "Why are you here?" (75) comes on your first hit | MoA disc |

## Open questions left by the lanes
- **Build chat (0.0.x), for the stages topic:** the arena stage code pieces FDAT 107, 112, 132, 137, 157 and 187 don't fit the
  arena slot 0x800956F0: their handler tables and internal calls point near 0x801C9DD8 (static guess), and FDAT 192 holds
  almost no code. Left out of the pre-compile list (`aot/overlays.json`) for now; where do they load, and why?
- **Foundations:** menu module 201 header/entry; disc files 0 and 3; what the 72 PA archives hold (motion,
  skeleton?); seeds for the PP modules (only the boot exe has seeds); a −4 struct family in `fields.tsv`.
- **Battle:** AC +0x3A, +0x60, +0x7C; match +0x16 / +0x1A; the wreck sequence and stagger installers; lock slots,
  missile steering and energy rules were carried over from MoA, not re-read on PP.
- **Feel:** the arena engine's movement (PP 205 / MoA 210) not compared.
- **Content:** PP weapon type-name table; part model archive grouping; shop stock address (likely 0x800343F0,
  Lane 3 agrees); paint and emblem field layout.
- **AI:** stage-object kinds 0x0A / 0x14 and which stages have them; ~~which AI record each arena rank gets~~ (round 3 topic 4: `ai.md` §3a).
- **Boot:** peak menu heap use (live); which side the link engine treats as "me".
- **Renderer:** stage geometry format; arena HUD and screen-edge sites.
- **Scenario:** ~~the screens behind each hub entry in depth~~ (round 2 topic 3: `menus-screens.md` §PP) (garage pages, shop, card screen, arena list, options,
  VS menu); which draw kind each menu draw routine serves.
