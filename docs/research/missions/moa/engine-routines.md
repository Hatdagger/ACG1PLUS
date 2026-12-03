# Engine routines the 20 MoA missions call

Every routine in the boot exe (SLUS-01030) or the missions engine (MoA-US FDAT 207, loaded at `0x80050DD8`) that a
MoA mission module calls or takes the address of: **127**. Counts from `tools/mapping/missions/moa_mission_refs.py`
(call sites + code pointers, live code only); PP twin and confidence from `docs/research/xdisc/functions.tsv`.
Names: **code** = read (here or in the docs named in `mission-spec.md`), **guess** = from what the routine calls
and its constants only (a one-line profile, not read through), **?** = not named. For ACR each row is something
the mission runner needs its own version of (or can drop, for drawing and sound internals).

| MoA address | Where | Sites | Missions | Plain name | PP twin, match | Name from |
|---|---|---|---|---|---|---|
| `0x80015138` | exe | 284 | 20 | rand(n): random 0..n-1 | `0x80015774` same high | code |
| `0x8002C0F4` | exe | 269 | 20 | BIOS rand() (A0:2F) | `—` inside 8002C054 (mid) | code |
| `0x8007BBAC` | engine | 154 | 20 | turn object toward (uses turn helper) | `0x80073CF4` same high | guess |
| `0x8007A1BC` | engine | 138 | 20 | joint world position | `0x80072360` values high | guess |
| `0x80079508` | engine | 134 | 20 | clock: now (refresh counter `0x80016710`, 16 bits, 60 a second) | `0x800716AC` same high | code |
| `0x80055190` | engine | 133 | 20 | draw-queue helper | `0x8004D63C` same high | guess |
| `0x800136E0` | exe | 113 | 17 | turn angle toward (max step) | `0x80013D28` same high | code |
| `0x80052F78` | engine | 104 | 20 | play sound at a position (fades over 8,000–10,000) | `0x8004B464` same high | guess |
| `0x80058B1C` | engine | 97 | 20 | show radio/COM message n | `0x80050ED0` same high | code |
| `0x8007D774` | engine | 97 | 20 | shot spawn (from gun joint) | `0x800758A0` changed medium | code |
| `0x80052D88` | engine | 93 | 20 | 3D sound volume by distance | `0x8004B274` same high | guess |
| `0x8007B6FC` | engine | 88 | 20 | stepper installer | `0x80073850` values high | guess |
| `0x800151B4` | exe | 87 | 20 | random pick helper (exe) | `0x800157F0` same high | guess |
| `0x8007DF0C` | engine | 81 | 20 | muzzle / shot effect | `0x80075FC8` values high | guess |
| `0x80079828` | engine | 72 | 20 | sight test (range + angle box) | `0x800719CC` values high | code |
| `0x80079528` | engine | 66 | 20 | clock: time since t (now − t, 16 bits) | `0x800716CC` same high | code |
| `0x8007B598` | engine | 61 | 20 | set object state | `0x800736EC` values high | code |
| `0x8007B024` | engine | 60 | 20 | start dying (AP reached 0) | `0x80073168` values high | code |
| `0x8007EE04` | engine | 60 | 20 | destroy object (mark placement destroyed) | `0x80076B7C` same high | code |
| `0x8008D56C` | engine | 60 | 20 | explosion effect | `0x80084F44` changed medium | guess |
| `0x80054AC8` | engine | 58 | 20 | set animation | `0x8004CF74` same high | code |
| `0x80028E74` | exe | 57 | 20 | square root | `0x80029760` values high | code |
| `0x8007B354` | engine | 54 | 20 | AP as damage level 0-5 | `—` only_moa - | code |
| `0x80014790` | exe | 50 | 20 | trig / step helper | `0x80014DC0` same high | code |
| `0x8007B0D8` | engine | 47 | 20 | explosion / dying sequence step | `0x8007321C` values high | code |
| `0x80014AE8` | exe | 46 | 20 | trig / step helper | `0x80015124` same high | code |
| `0x8007B7B0` | engine | 46 | 20 | ? | `0x80073904` values high | guess |
| `0x8007E19C` | engine | 46 | 20 | random effect | `0x80076258` same high | guess |
| `0x80053FEC` | engine | 45 | 20 | ? | `0x8004C498` same high | guess |
| `0x8007D160` | engine | 45 | 20 | stepper installer a | `0x8007528C` values high | guess |
| `0x8007931C` | engine | 44 | 20 | pick target (nearest other-team object) | `0x800714C0` values high | code |
| `0x8007E238` | engine | 44 | 20 | ground query: writes the floor's height to object +0x2C and the floor's map section to +0x30 (0x7FFF and −1 with none within 4,096 below the feet) | `0x800762F4` same high | code |
| `0x800802D0` | engine | 44 | 20 | player hit handling (damage, effects) | `0x80078054` same high | guess |
| `0x8007DFD4` | engine | 40 | 20 | smoke / debris burst | `0x80076090` values medium | guess |
| `0x8008CBC0` | engine | 40 | 20 | smoke puffs (several) | `0x80084598` same high | guess |
| `0x80077D28` | engine | 38 | 16 | allocate section controller | `0x8006FED8` changed medium | code |
| `0x80054C04` | engine | 37 | 20 | queue object model for drawing | `0x8004D0B0` same high | guess |
| `0x8007B38C` | engine | 33 | 20 | ? | `0x800734E0` same high | guess |
| `0x8007AB64` | engine | 32 | 20 | collision helper | `0x80072D08` values high | guess |
| `0x8007927C` | engine | 31 | 14 | allocate point controller | `0x8007141C` changed medium | code |
| `0x8008CA14` | engine | 31 | 13 | spawn smoke puff | `0x800843EC` values high | code |
| `0x80054154` | engine | 28 | 20 | animation step | `0x8004C600` same high | guess |
| `0x800541C0` | engine | 28 | 20 | animation step (variant) | `0x8004C66C` same high | guess |
| `0x8007C104` | engine | 28 | 20 | object animation helper | `0x8007424C` values high | guess |
| `0x80015168` | exe | 27 | 7 | signed random(n): (rand() + rand() − 0x8000) × n >> 15, so −n … n − 1, most often near 0 | `0x800157A4` same medium | code |
| `0x80052490` | engine | 27 | 19 | end mission (result code; starts the 100-tick end countdown) | `0x8004A664` same high | code |
| `0x80055138` | engine | 27 | 20 | draw-queue helper | `0x8004D5E4` same high | guess |
| `0x8007C088` | engine | 27 | 20 | shot callback (mission default) | `0x800741D0` values high | code |
| `0x8007D50C` | engine | 27 | 20 | aim object along vector (knock-back setter) | `0x80075638` values high | code |
| `0x8008D0C4` | engine | 27 | 20 | spawn sprite effect | `0x80084A9C` values high | code |
| `0x8007ECEC` | engine | 24 | 12 | spawn placement record | `0x80076A64` same high | code |
| `0x80090934` | engine | 24 | 13 | event dispatcher (kind, a, b, c, d) | `0x80088030` same high | code |
| `0x80093844` | engine | 24 | 14 | play cutscene (map block 4) | `0x8008A558` changed low | code |
| `0x80054D24` | engine | 22 | 20 | queue object model for drawing (variant) | `0x8004D1D0` same high | guess |
| `0x8007B684` | engine | 22 | 20 | stepper installer | `0x800737D8` values high | guess |
| `0x8007E120` | engine | 22 | 20 | effect helper | `0x800761DC` same high | guess |
| `0x80089654` | engine | 22 | 20 | damage via the damage routine 0x8007AF00 | `0x800810D8` changed medium | guess |
| `0x800155DC` | exe | 21 | 20 | lead-point helper | `0x80015C18` same high | code |
| `0x80028FD4` | exe | 21 | 20 | GTE helper (exe) | `0x800298C0` same high | guess |
| `0x80073154` | engine | 21 | 20 | move with map collision | `0x8006B3B8` changed low | guess |
| `0x80074454` | engine | 21 | 20 | map-section active test? | `0x8006C554` same high | guess |
| `0x8007A3E4` | engine | 21 | 20 | floor test | `0x80072588` values high | guess |
| `0x8007A580` | engine | 21 | 20 | wall test | `0x80072724` values high | guess |
| `0x8007CD04` | engine | 21 | 20 | stepper installer c | `0x80074E4C` values high | guess |
| `0x8007D4BC` | engine | 21 | 20 | stun setter | `0x800755E8` values high | guess |
| `0x80082674` | engine | 21 | 20 | ? | `0x8007A308` values high | guess |
| `0x80096740` | engine | 21 | 20 | bullet type table = the player's A shot table (28-byte rows; `enemy-ac.md` §12.1) | `—` inside 800952D0 (mid) | code |
| `0x800137A8` | exe | 20 | 20 | math helper (exe) | `0x80013DF0` same high | guess |
| `0x8005C5A0` | engine | 20 | 20 | renderer queue | `0x80054954` same high | guess |
| `0x80014E9C` | exe | 16 | 13 | distance / angle helper (exe) | `0x800154D8` same high | guess |
| `0x8008D914` | engine | 15 | 10 | effect | `0x800852EC` changed low | guess |
| `0x8009105C` | engine | 15 | 15 | mission start sequence (36-tick freeze, msg 151, sound 35) | `0x80088760` changed low | code |
| `0x800150F4` | exe | 14 | 7 | random helper (exe) | `0x80015730` same medium | guess |
| `0x8007DEA4` | engine | 14 | 10 | line of sight (clear when nothing is hit, or the section hit has type 0x30: a breakable structure) | `0x80075F60` values high | code |
| `0x80078D70` | engine | 13 | 6 | rebuild touchable point list | `0x80070F10` values high | code |
| `0x80012BAC` | exe | 12 | 12 | box overlap test | `0x800131F4` same high | code |
| `0x800135DC` | exe | 12 | 12 | math helper (exe; vector / angle) | `0x80013C24` same high | guess |
| `0x8007C290` | engine | 12 | 4 | object model / animation setup | `0x800743D8` values high | guess |
| `0x800907D0` | engine | 12 | 10 | Raven beaten in a mission (arena rank n) | `—` only_moa - | code |
| `0x8005CCF0` | engine | 11 | 9 | screen rectangle record + setRECT | `—` only_moa - | code |
| `0x80072F18` | engine | 11 | 9 | remove map section | `0x8006B1A8` same high | code |
| `0x8007438C` | engine | 11 | 8 | recompute object's map section | `0x8006C48C` same high | code |
| `0x800785E8` | engine | 10 | 8 | move a section, carrying objects (lifts) | `0x8007079C` changed medium | guess |
| `0x800537D4` | engine | 9 | 9 | sound box (ambient sound while inside a box) | `0x8004BC80` same high | code |
| `0x80058480` | engine | 9 | 8 | message box idle: the box on screen (+0xA4) has no text, so none waits either (chat 4f) | `0x80050834` same high | code |
| `0x80058770` | engine | — | — | open a message box (corrected chat 4f; chat 4e read "no queue"): 8 boxes in a ring at `0x800AE5D8` (0x14 each: +0x0C flags, +0x0D rank, +0x10 text; +0xA0 next free, +0xA4 on screen). Drops the new line if the next free box is busy (8 waiting) or any box holds the same text or a higher rank (`0x800587A4`–`0x800587D4`); else it **waits** in the next free box. Rank > 0: `0x80058578` clears every lower-rank box (on screen too) and closes the gap. Rank −1 (not used by missions): replaces the box on screen. Args: `0x80058B1C(flags, rank, n)` → layout `0x800588A8` (codes M L W C P) | — | code |
| `0x800592BC` | engine | — | — | message box updater, once a frame (from `0x80068980`): state +0xA8 — 0 open (4 frames, parses B N V X: `X`n plays XA 64 + n, `V`n XA 176 + 64 × type + n), 1 type one letter a frame (drawer `0x80058C4C`: bytes ≥ 0x80 are letters, ≥ 0xF0 two bytes; `W`n waits n), 2 hold ≥ 31 frames and while a play-once XA is playing (`0x80059570`), 3 close (4 frames), then the next box. Life = max(letters + 41, voice + 5) frames | — | code |
| `0x80072FD0` | engine | 9 | 9 | map-section helper | `0x8006B260` same high | guess |
| `0x8007C134` | engine | 9 | 8 | set animation with callback | `0x8007427C` values high | guess |
| `0x80052B24` | engine | 8 | 7 | sound helper | `0x8004B010` same high | guess |
| `0x80014714` | exe | 7 | 7 | math helper (exe) | `0x80014D44` same high | guess |
| `0x8007A870` | engine | 7 | 7 | wall / floor test (variant) | `0x80072A14` values high | guess |
| `0x8007BBFC` | engine | 7 | 7 | model callback (PP 0x80073D44) | `0x80073D44` values high | guess |
| `0x80054DD4` | engine | 6 | 4 | model helper | `0x8004D280` same high | guess |
| `0x8007B60C` | engine | 6 | 6 | stepper installer (walk, wall test) | `0x80073760` values high | guess |
| `0x8007B648` | engine | 6 | 6 | stepper installer | `0x8007379C` values high | guess |
| `0x8008CCA4` | engine | 6 | 6 | effect | `0x8008467C` values high | guess |
| `0x8008CF80` | engine | 6 | 6 | random effect burst | `0x80084958` same high | guess |
| `0x80090734` | engine | 6 | 2 | effect slot allocator | `0x80087E88` changed low | guess |
| `0x80013CF8` | exe | 5 | 2 | rotation from angles (exe, uses rcos/rsin) | `0x80014340` same high | guess |
| `0x8007CEBC` | engine | 5 | 5 | install movement stepper | `0x80075004` changed medium | code |
| `0x8002A4B4` | exe | 4 | 2 | camera-pitch helper (renderer) | `0x8002AFC0` values high | code |
| `0x80053320` | engine | 4 | 3 | play sound effect | `0x8004B80C` changed low | code |
| `0x8007302C` | engine | 4 | 3 | search map sections | `0x8006B2BC` same high | code |
| `0x8007ABF0` | engine | 4 | 3 | section lookup helper | `0x80072D94` values high | guess |
| `0x8007BA94` | engine | 4 | 4 | turn helper | `0x80073BE8` changed medium | guess |
| `0x80013C18` | exe | 3 | 3 | math helper (exe) | `0x80014260` same high | guess |
| `0x8002C0E4` | exe | 3 | 3 | BIOS A0:2B stub | `—` inside 8002C054 (mid) | code |
| `0x800730A4` | engine | 3 | 3 | ? | `0x8006B334` changed low | — |
| `0x8008CE48` | engine | 3 | 2 | effect with sound | `0x80084820` values high | guess |
| `0x80090294` | engine | 3 | 1 | smoke sprite effect | `0x80087BDC` changed low | code |
| `0x80090FF4` | engine | 3 | 3 | screen fade-in | `0x800886F8` same high | code |
| `0x80053CA0` | engine | 2 | 2 | play XA music track | `0x8004C14C` same high | code |
| `0x8005CBD8` | engine | 2 | 2 | renderer queue (PP 0x80054F8C) | `0x80054F8C` values high | guess |
| `0x800779B8` | engine | 2 | 2 | section lookup | `0x8006FB60` same high | guess |
| `0x80078138` | engine | 2 | 2 | move a section, carrying objects | `0x800702EC` values high | guess |
| `0x8007BC5C` | engine | 2 | 2 | model callback (PP 0x80073DA4) | `0x80073DA4` values high | guess |
| `0x80090FD8` | engine | 2 | 2 | start mission timer (ticks, end code, message) | `0x800886DC` same high | code |
| `0x800174E4` | exe | 1 | 1 | pad vibration | `0x800179B0` via_calls medium | code |
| `0x80028C34` | exe | 1 | 1 | rcos | `0x80029520` values high | code |
| `0x800731F4` | engine | 1 | 1 | map collision sweep | `0x8006B420` changed low | guess |
| `0x8007358C` | engine | 1 | 1 | map collision (flags 0x10/0x100/0x200/0x400) | `0x8006B6A0` changed low | guess |
| `0x80079ED0` | engine | 1 | 1 | ? | `0x80072074` values high | guess |
| `0x8008AD24` | engine | 1 | 1 | object movement helper | `0x800827B8` same high | guess |
| `0x8008C5C8` | engine | 1 | 1 | shot: timed shell (VS `0x8008B1C0`; `enemy-ac.md` §12.1) | `0x80084020` via_calls medium | code |
| `0x8008E794` | engine | 1 | 1 | shot F: mine (VS `0x8008D38C`; MoA only) | `—` only_moa - | code |
| `0x8008ECD4` | engine | 1 | 1 | shot D: energy streak (VS `0x8008D8CC`) | `0x80085F38` values high | code |
| `0x8008FA6C` | engine | 1 | 1 | shot C: model shot (VS `0x8008E664`) | `0x80086C50` changed low | code |
| `0x8009043C` | engine | 1 | 1 | spark effect (MoA type 4) | `—` only_moa - | code |
