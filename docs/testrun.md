# Test run: every imported mission and stage in one go

`tools/testrun/testrun.py` builds the headless game in a throwaway folder, makes the content packs from the disc
work packs, then plays **every converted AC1 mission, every converted MoA mission and every picked stage** one after
another, takes pictures and writes a pass / fail report. Run it after a change to see at a glance what broke.

It runs on Linux (the sandbox, or a Linux PC / Steam Deck). It writes nothing into this repository: the game, the
packs and the report go where the arguments point, and all of them hold game data, so they never go on GitHub
(`docs/no-game-code.md`; the report's screenshots are pictures of the game too).

## In plain words

- For each mission it starts a fresh game, picks New Game, walks to MISSION and takes the first request. A
  **test switch** (a small file in the content folder) turns that request into the AC1 or MoA mission being
  tested. Then the AC walks forward and fires, turns and fires, and stands still.
- For each stage it starts the game in the versus menu and presses VS START; the versus test switch puts the
  match on that stage.
- **PASS** means: the mission's code came from the pack (the game says so in its log), or the match is on the right
  stage; the game is still running at the end; it kept drawing frames; and the screen isn't one flat colour.
- It does **not** check winning, results screens, money, cutscenes, sound or the mission chain. Those still need a
  person playing.

## One command

Extract the work packs (`pp-work`, and `ac1-work` / `ma-work` for those imports) into one folder `W` and run
each pack's `tools/setup.py` once. Then:

    python3 -I tools/testrun/testrun.py all --work W --game-dir /tmp/acg-game --out /tmp/acg-report --jobs 2

The first build takes about 25 minutes (compiler pack download and the full translation); the test run takes
about a minute per item (about 35 minutes for 67 items with `--jobs 2`). The result:

- `report.md`: failures first, then one line per item with its frame count, notes and picture links
- `index.html`: all the pictures on one page, green = pass, red = fail
- `report.json`: the same for tools; give it to the next run as `--baseline` to list what changed
- `runs/<item>/`: pictures, the full game log and the `[acg ...]` lines of that run

The exit code is 0 only when everything passed.

## The steps on their own

| Step | What it does |
|---|---|
| `sandbox --work W --game-dir G` | clones this checkout's **committed** HEAD into `G/RecompData/build/source` with its submodules, rebuilds a test disc image from the pp-disc packs (`tools/build/packs_to_test_image.py`), puts the image's md5 into the copy's `game.toml` / `aot/overlays.json`, fetches libwebp with git (or `--libwebp DIR`), runs `scripts/linux/build.sh` |
| `content --work W --content C` | runs `tools/ac1import` (slots 1-69), `tools/moaimport` (missions 0-19), `tools/stageimport/arena_to_vs.py` (PP 30-39, 31 from its link file) and `moa_stage_pack.py` into `C`; removes any test switch left on |
| `run --game-dir G --content C --out R` | plays everything found in `C` and writes the report |

`all` puts the content in `G/RecompData/content` unless `--content` says otherwise.

To test a branch that isn't merged yet: check it out (or merge it into a local test branch), commit, run `sandbox`.

Useful `run` options:

- `--only ac1:1,3 moa stage:42,49` plays just those (a kind with no numbers = all of that kind)
- `--jobs N` plays N games at once (each uses about one core; 2 is fine on 4 cores)
- `--play 20 --idle 10 --settle 8` seconds of moving / standing / waiting after the load
- `--min-frames 150` frames the game must draw during play and idle to count as running
- `--baseline OLD/report.json` adds "NEW FAIL" / "fixed" marks

## What gets played

- **AC1**: every slot whose mission code file (`a2-e<5k>.bin`) is in `content/ac1/pack.txt`.
- **MoA**: the same for `content/moa/` (only missions the converter accepted).
- **Stages**: the owner's picks: PP 25-29 (on the disc already), each PP 30-39 whose versus file is built, and each
  MoA stage 40-52 listed in `content/pp-stages/moa-stages.txt`. PP 25-29 have no file of ours to watch for, so the
  run reads the versus stage byte `0x8008F5B0` instead.

## How it drives the game

The game runs with `--headless --debug-port P` and `PSX_DEBUG_SERVER=1`; `ACG1PLUS_START=new` (missions) or `vs`
(stages) skips the title. Each run gets its own content folder made of links to the real packs plus only its own
test switch, and its own memory card folder, so runs can't disturb each other or the real packs. Input goes
through the debug server (one connection per command; `set_input` with `0xFFFF` releases, `clear_input` isn't
used because it drops the connection in this build).

Menu path for a mission: name entry Cross, Start, Cross; three text pages Cross; hub GARAGE, Right x4 = MISSION,
Cross, Cross; then Cross every 2 s through the briefing until the log says `[acg missions] <game> mission N from the
pack`.

## What a failure looks like

Each failure says what was seen, and where the game itself explained it, quotes the game's log line:

- `the mission never loaded from the pack ... game says "ac1 pack: a2-e255.bin is missing or the wrong size"`
- `the stage code never loaded from content/pp-stages: game says "... a2-e211.bin not built"`
- `the game closed right after loading (exit 0): game says "... execution completed, PC=0x00000000"` (the game
  jumped into nothing: a crash)
- `only N frames in 30 s (hang or crawl)`, `the screen is one flat colour`, `versus stage byte is X, not N`

Notes that are not failures: `mission ended by ... (end code N)` (the scripted walking lost or left the area, so
the results screen is up: the mission's own rule), `every picture has under 40 colours` (a very dark map; look at
the picture), `start refused once ... tried again` (two games started at the same moment).

These were tried on purpose (a cut-short mission file, a removed stage file, a game killed mid-run) and each one
shows as FAIL.

## Runs so far (sandbox, 2026-12-17)

Built from main plus the two open PRs the missions and MoA stages need (#96 MoA stages, #97 MoA missions).

| Run | Items | Result |
|---|---|---|
| 1 (packs made by hand) | 46 AC1, 2 MoA, 19 stages | 67 pass, 42 min with `--jobs 2` |
| 2 (`all`, from an empty folder: build 5 min with the compiler pack cached, packs 2 min, run 43 min) | 46 AC1, 2 MoA, 21 stages | 68 pass, 1 fail |

- **The one failure: Phantasma stage 38 in versus.** The built versus file loads, then the game jumps to address 0
  and closes. Same result on a second try. 38 is not one of the owner's picks (`arena_to_vs.py` builds it without
  complaint, so the test run plays it). Stage 39, the other non-pick, runs. Not looked into further here.
- AC1 slot 14 ends in the results screen during the scripted walk (known from the 2026-12-10 run: the mission's
  own rule). Slot 22 is a dark map: HUD and timer show, almost nothing else.
- On main alone (without #96 / #97) the MoA missions and MoA stages are skipped, and the rest still runs.

Fixed while testing the script itself: the build step emptied `aot/overlays.json` in the throwaway copy before
reading it; an importer that refuses some missions (normal) stopped the whole run; two games starting in the same
second could refuse to start.
