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
| back in the hub (mail due check `0x80093C04`, run each time the hub comes back from a menu) | AC1's header goes out of game memory; Phantasma's mail and SAVE see Phantasma's story |

Phantasma's ending check reads the saved copy, which is always Phantasma's.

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

### 2026-12-17 (headless build from the test disc, all 47 AC1 missions in the pack)

Driven by injected pad input; fights ended by doing what the engine's own end call does (end code 0x80 "complete"
or 0x100 "failed" into M+0xC with its 100-frame countdown), since blind play can't win a mission. The AC1 mission
code ran in the slow interpreter here (no background compiler in the sandbox).

**Seen working**
- New game → hub → MISSION: AC1's list at chapter 1 ("Eliminate Squatters" 14,000, "Eliminate Strikers" 13,000),
  AC1's briefing pages (requester, advance, text, pictures).
- "Eliminate Squatters" won: results screen pays AC1's 14,000; log: won, Raven points 230; the next list is
  chapter 2 with three missions. A second mission won: chapter 3, Raven points 430.
- The same mission lost (AC destroyed, end code 2): counted as a loss, no reward, repair bill, still on the list.
- Story moved to chapter 36 by hand: the list offers only "Destroy Floating Mines". Won → the chain starts
  "Destruction of Ravens" with no menu in between → won → back in the hub: chapter 37, story finished, free mode.
  Credits 100,000 → 150,000 (the 50,000 once).
- Free mode: 46 missions listed; one launched and failed: counted as a loss.
- Leaving the mission list for the hub puts Phantasma's own header back (read from game memory each time).

**Faults found and fixed on the way**
1. Picking a mission froze the list: Phantasma's MIS.T has no briefing pages at AC1's slots and an empty entry
   never finishes loading. AC1's pages now come from the pack.
2. The loading picture before the fight hung: RTIM (number + 40) is past Phantasma's 63 pictures for AC1's 50+
   (the open point in `ac1-import.md`). Now Phantasma's plain picture 61.
3. The pack list stopped at 512 files; with the pages there are 625.
4. The launch stores the mission table through a twin routine (`0x800857A4`); only the first was hooked, so the
   fight started AC1 slot 0's number with the wrong bookkeeping.
5. Back to the hub and into the list again showed AC1's header over Phantasma's table.
6. **The 48 → 49 chain never fired** (it was built on 2026-11-26 but could not be run then): the number set when
   the results screen opens was back at once. Set at the results screen's last call it holds and the game's own
   check chains. What puts it back was not found.
7. The chain paid 48's reward twice (Phantasma shows a results screen for both, AC1 for neither).
8. Winning the chain did not end the story (the chained start was not passed on), and the list then wrapped round
   to chapter 1.
9. Phantasma's mail check could have read AC1's chapter while the hub was up after a visit to the list.

**Not checked**
- The switch off with the final build (Phantasma's own list was checked with an earlier build of this branch).
- Gift parts and the chapter-11 / 21 shop parts in the garage and shop screens (the log reports them; the part
  numbers match the converter's hidden-part table, checked in the host test only).
- Saving and loading in the middle of an AC1 story (the save block has its own tests).
- Any mission won by actually playing it; AC1's music, voices, endings.

## For a person on a real PC

1. Turn the campaign on, start a new game, open MISSION: AC1's two first missions, with AC1's briefing.
2. Win one: reward on the results screen, the list moves on.
3. Lose or abort one: it stays on the list.
4. Save, quit, load: the AC1 list is where it was. Turn the switch off: Phantasma's own list is untouched.
5. Late game: "Destroy Floating Mines" leads straight into "Destruction of Ravens".
