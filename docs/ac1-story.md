# AC1's story in the hub: winning, losing and what comes next

AC1 missions picked from the hub's MISSION list, with AC1's own rules for success, failure, rewards and which
missions open next. Rules read from AC1's disc: `research/ac1/story-rules.md`. Mission files and loading:
`ac1-import.md`. AC1 progress in the save: `game/acg_ac1_save.*` (the AC1 save block work).

## In plain words

- With the **AC1 campaign switch** on, the hub's MISSION entry shows **AC1's mission list** instead of
  Phantasma's: AC1's names, AC1's chapters, AC1's rewards and advance pay. Phantasma's own story is kept aside
  untouched and comes back when the switch is off.
- After each mission AC1's rules run: a win marks it done and pays the reward, a loss marks it failed (it stays on
  the list while its window lasts), the chapter moves on with every mission taken, the score picks the late branches,
  the Raven ranking points move, gift parts and new shop parts arrive when AC1 gives them.
- "Destroy Floating Mines" (48) leads straight into "Destruction of Ravens" (49). Winning that ends the story; then
  every AC1 mission stays open to replay (free mode, as in AC1 and Phantasma).
- AC1's progress lives in its own block of the save, apart from Phantasma's.

## Turning it on (testing)

    python3 -I tools/ac1import/ac1import.py --ac1 "<AC1 .cue>" --pp "<Phantasma .cue>" \
        --out "<game folder>/RecompData/content" --slots 1,...,50 --campaign 1

`--campaign 1` writes `content/ac1/campaign.txt`; `--campaign 0` removes it. `ACG1PLUS_AC1_CAMPAIGN=1` / `=0` in
the environment overrides the file. The pack also needs `missions.bin` (AC1's mission table) and `ravens.bin`
(the starting Raven points); the converter writes both every time. Log lines start with `[acg ac1 story]`.

Off in netplay and in free play (missions started from the launcher's mission select).

## How it sits on Phantasma's menu

| Phantasma routine (FDAT 201) | What happens with the switch on |
|---|---|
| mission list `0x80085C54` | first time: Phantasma's mission-table header and table copy are kept aside, AC1's go in (engine numbers + 50); AC1's list is built (`acg_ac1_build_list`) |
| accept / launch (unchanged) | Phantasma's code runs on AC1's table: AC1's advance pay, reward, music and engine number |
| T → saved copy `0x800856FC`, twin `0x800857A4` (the launch's) | T goes to AC1's progress; the saved copy keeps Phantasma's header, only the "mission out" byte is AC1's slot. A save made now still holds Phantasma's own story |
| saved copy → T `0x80085750` | AC1's list goes out again (T to AC1's progress first, Phantasma's table back) |
| missions start-up `0x8004DAD4` | AC1's launch extras: chapter step, score step, rival growth (`acg_ac1_campaign_startup`) |
| back from the fight `0x80085854` | AC1's return rules on AC1's progress (`acg_ac1_return`), then Phantasma's header back |

Phantasma's mail and its ending check run in the hub after the swap back, so they never see AC1's header.

## Tests

- **Host test** (no game needed for the rule checks; with AC1's table it plays the whole story):

      cc -O1 -Wall -Wextra -Igame -o /tmp/test_story tools/ac1import/test_story.c game/acg_ac1_story.c
      /tmp/test_story [<AC1 MIS.T entry 0, e.g. content/ac1/missions.bin>]

- **Headless sandbox:** see "Sandbox runs" below.
- **Needs a person:** a real story run on a PC (ROUND1 test list).

## Not done yet

- A source picker in the MISSION menu (today: the switch file).
- AC1's briefings (MIS.T pages): the list shows AC1's names, the briefing pages are still Phantasma's.
- AC1's mail (MIS.T 818), the endings and movies (decision §9.3), the Raven ranking screen.
- AC1's "all missions cleared" byte (`0x80039D22`) is reported in the log only.

## Sandbox runs
