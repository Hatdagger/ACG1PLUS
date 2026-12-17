# Mail folders and earned parts on the Phantasma base (plan + disc checks, 2026-12-10)

The mail-folders / earned-parts design (project docs `claude/mail-folders-design.md`,
`claude/mail-earned-parts-handover.md`) was written on 2026-11-17 for the old Master of Arena base (AC1Recomp).
This project has been on **Project Phantasma** since 2026-11-26, and the ladder puts the work at **0.7.x** (MoA mail
comes in with MoA's missions) and **0.8.x** (mail folders, AC1). This file carries the design over to the new
base: what still holds, what changes, what the disc says. **Nothing here is built and nothing was run.**

Discs: Project Phantasma USA (SLUS-00670), Master of Arena USA disc 1 (SLUS-01030). PP addresses unless
marked MoA. PP background: `scenario.md` §5 (mail) and §6 (save), `parts-pp.md`, `content-data.md`,
`missions-import-pp.md`.

## 1. In plain words

- **The folders idea still works, and the base makes it easier.** Phantasma's mail list has **64 slots and uses
  14**, all saved in today's save file (`scenario.md` §5d). MoA's 20 mails fit in the free 50 without growing the
  save. So "where do mail marks live?" (the old open question about spare save bytes) is **answered: in the
  game's own mail block**, which already follows the save, not the card.
- **Earned parts mostly already behave right on Phantasma.** The three parts found inside MoA missions
  (HD-HELM, P/CV, WX-ED2) are MoA-only parts that go into **free** Phantasma slots, so Phantasma's shop has never
  sold them. As long as importing MoA parts does **not** put these three in the shop, their mission pickups will
  appear as on MoA (§3).
- **What still needs building (later):** a folder picker on the Mail screen, a group tag per mail slot, MoA's
  mail texts on the disc side (Phantasma's text entries are full), and a choice about MoA's "chapter" mails.

## 2. Mail on the Phantasma base

### 2a. What carries over unchanged (code, `scenario.md` §5)
- Mail block `S = 0x8018D5D0`: 64 per-mail flags (bit 0 received), 64 trigger
  pairs (kind, value) at S+0x40, count at S+0xC0, the list at S+0xD0. Saved: S+0 … +0xC3 (196 bytes) at save
  +0xE0F (`0x80043AB8`).
- Trigger kinds on PP: 0 chapter, 1 mission slot completed, 2 slot played (completed or failed; slot 6 is a
  special case: failed only), 3 dormant, **4 and up are never delivered by the game**.
- Delivery `0x80093D84` runs when the Mail screen opens (`0x80094774`) and on the menu entry after a fight
  (`0x80099528`).

### 2b. What changes from the old design

| Old design (MoA base) | Phantasma base |
|---|---|
| 32 mail slots, 20 used by MoA | **64 slots, 14 used by PP**: PP 0–13, MoA's 20 can take 14–33, AC1 later from 34 |
| Phantasma's missions ran through one MoA slot, so the plugin had to track them itself | **PP's 17 missions are the game's own slots**: PP's 14 mails keep working with no plugin |
| MoA folder = the game's own mail, AC/PP folders run by our plugin | **PP folder = the game's own mail**; MoA's mail goes into the same table with its own slot numbers and kinds 1 / 2 (missions), so the game delivers it too |
| Mail marks: maybe in spare save bytes | **In the mail block, already saved** (no new file) |
| MoA chapter mails (kind 0) on MoA's chapter count | PP's chapter count means something else (`scenario.md` §4c). MoA's chapter mails need our own kind (≥ 4, never delivered by the game) and a small hook that delivers them on MoA's own rule |

### 2c. Folders: the smallest working shape
1. Keep **one** mail table (the game's), and keep our own **group tag per slot** (0 PP, 1 MoA, 2 AC1) in a small
   table of our own: slots 0–13 PP, 14–33 MoA, 34+ AC1. Nothing in the save changes.
2. The Mail screen opens on a **source picker** (rows for installed sources only, each with its unread count:
   received and not opened, from the flags). Picking a row shows the game's own list filtered to that group.
3. The game's list (S+0xD0) is built from the flags; the filter is the one new piece of screen code.

### 2d. Traps found in the reading (code)
- **The disc's trigger table comes back each time the Mail screen opens**: the hub's Mail entry reloads
  `MIS.T` 818 and its callback `0x80093A58` copies the disc's 64 trigger pairs over S+0x40 (`scenario.md` §5a).
  MoA's (and later AC1's) triggers therefore have to be in **our copy of entry 818** (or written after that
  callback), not only in the save.
- **Text room:** PP mail texts fill `MIS.T` 819 … 832, the last entries. MoA's mail pages (and its two mail
  pictures, "Arena Registration" and "Promotion") need the page loads redirected to our own pack (the screen
  loads file 19, entry 0x333 + n, at six places from `0x80095A00`).
- Mail only works in story mode (T+4 = 1), as on MoA.

## 3. Earned parts on the Phantasma base

### 3a. Hidden parts in MoA missions (checked on both discs, 2026-12-10, code)
- MoA's "is this hidden part here?" test is **not in the missions engine; each mission module carries its own
  copy**. The same 16-instruction routine is in MoA mission modules **2, 8, 9, 12 and 18** (FDAT 10 `0x800A3228`,
  FDAT 40 `0x800A1C6C`, FDAT 45 `0x800A4A44`, FDAT 60 `0x800A441C`, FDAT 90 `0x800A23C0`): for a point event of
  **kind 7** (hidden part) it reads owned[part] (`0x80036FEC` + part) and stock[part] (the same address + 0x100);
  either one not 0 → the point is removed at load. Other kinds always stay.
  (MoA modules 9 and 18 carry the routine though their only stored part events are not kind 7, as far as the
  specs read: m9's container is kind 5.)
- **On Phantasma** the owned and stock tables sit at `0x800342F0` and `0x800343F0`, **also 0x100 apart**, so the
  routine works unchanged once its one hard-coded address (`lui 0x8003` / `addiu 0x6FEC`) is moved to `0x42F0`.
  `tools/mapping/missions/moa_mission_refs.py` sorts every address a MoA module uses; this one belongs
  with the boot-program (exe) addresses an import has to move. (This also settles the `guess` on the shop address in
  `missions-import-pp.md`: the stock table is owned + 0x100 on both discs.)
- Phantasma's own mission modules (FDAT 0 … 80, every 5th) and its missions engine (FDAT 202) **never read the
  owned or stock tables**: the engine's only reference is the "add one part" helper `0x80088008`. Phantasma
  missions have no hidden parts (matches the guide).
- **The three MoA pickups and their PP slots:** HD-HELM head 12, P/CV FCS 10 (both free PP slots, same numbers),
  WX-ED2 back 55 on MoA, a free PP back slot to be chosen (`content-data.md` §5). PP's shop has **never** stocked
  these slots, so the pickups appear **provided our MoA parts import leaves their stock at 0**. Rule for the
  parts import: **HD-HELM, P/CV and WX-ED2 get stock 0** (earned in their missions, never sold).

### 3b. Arena prizes
- PP's prize parts already have **stock 0** (never sold: KARASAWA, MOONLIGHT, WA-Finger …, `parts-pp.md`), and
  prizes go to owned, not stock, in every fight engine. So PP already does what the design wanted.
- MoA's 23 prize parts (`arena-prizes.md`): when MoA's arena comes in (0.7), its prize parts that are MoA-only
  should also get **stock 0**; ones PP already sells stay as PP has them unless the owner decides otherwise
  (question 2 below).

### 3c. MoA's chapter gifts
MoA gives 50,000 credits + LS-1000W at story chapter 5 and 50,000 + WG-RF/E at chapter 14, at the same moment as
the "Arena Registration" and "Promotion" mails. These are in MoA's menu code, not in its missions, so nothing
of it exists on PP. When MoA's mail comes in, these two become **gift mails** of our own (the design's "gift on
arrival"), delivered by the same hook as MoA's chapter mails (§2b).

## 4. Order of work (when the ladder gets there)

| Step | What | When |
|---|---|---|
| 1 | Parts import rule: HD-HELM, P/CV, WX-ED2 (and MoA-only prize parts) at stock 0 | with MoA parts (0.7) |
| 2 | Imported MoA mission modules: move the owned address `0x80036FEC` → `0x800342F0` | with MoA missions (0.7) |
| 3 | MoA mail into slots 14–33: our copy of `MIS.T` 818 (subjects, triggers by PP slot number), page loads redirected to our pack | with MoA missions (0.7) |
| 4 | MoA chapter mails + the two gift mails: kind ≥ 4 + a delivery hook on MoA's rule | with MoA missions (0.7) |
| 5 | Mail source picker and group filter | 0.8.x |
| 6 | AC1 mail (slots 34+) and its shop line-up gifts | with AC1 missions (0.8.x) |

### 4a. Built so far (2026-12-10, compiles, not run)
- **`tools/mail/moa_mail_pack.py`** makes `content/mail/` on the player's PC from their own MoA disc (work pack):
  `mail.txt` (format 2), the 20 subjects (`moa-sNN.bin`, 32 bytes each) and text pages (`moa-pNNN.bin`, MIS.T
  387-406, 2,048 bytes each), and `earned.txt`. Game data: it never goes in the repo. Tried on the work pack:
  20 mails, slots 14-33.
- **`game/acg_mail.c`** (code read for each hook on the PP disc, FDAT 201):
  - MIS.T 818's callback `0x80093A58(buffer)` copies 0x420 words to S+0x110, then the 64 trigger pairs to S+0x40,
    clears the busy byte S+0xC4 and frees the buffer. On its entry our triggers, subjects and page records go into
    the buffer, so the game copies them itself. Triggers are also written on entry to the due-check and the
    delivery (LOAD puts the save's triggers back after the table load).
  - Text pages: the screen loads page n with `0x8004F478(19, 0x333 + n, 0x80095584)` (six call sites from
    `0x80095A00`; pictures use the callback `0x80095708`). The text callback copies the buffer up to `>` into the
    screen's work area and frees it. Our pages are n = 0x100 + k: such a load is turned into a load of entry 819
    (2,048 bytes, the size of every MoA page) and the buffer is overwritten with our page on the callback's entry.
  - Kind 4 = "MoA chapter": in story mode (T+4 = 1), due once that many MoA missions (engine numbers 20-39, read
    from T+0xBC4 per slot, completed = T+0x38 bit 1) are completed. Delivered as the game does (flags = 1 |
    order << 2, S+0xC0 + 1), with the mail's gift on arrival (credits to `0x8003BCD0`, capped at 99,999,999; a
    part to owned). MoA's chapter-5 and chapter-14 gifts ride on the Arena Registration and Promotion mails:
    50,000 credits each; the parts only with `--with-part-gifts` once MoA's parts are in (LS-1000W = PP owned
    241; WG-RF/E has no PP slot yet).
  - Earned parts: the new-game parts init `0x8005895C` (copies `0x800B41D4` / `0x800B42D4` to owned / stock) is
    called only from `0x8009EA6C`; the next call is `0x800AE088`, hooked when it returns to `0x8009EA7C`: every
    index in `earned.txt` gets stock 0 (HD-HELM 12, P/CV 118, LS-1000W 241; WX-ED2 has no PP slot yet). Today these
    are DUMMY slots, already stock 0, so this only matters once MoA's parts are imported.
  - Not done: MoA's extra chapter waits on arena rank; the source picker.
    The page waiting for its callback is kept outside guest RAM, so a rewind in the middle of a page load could
    show a Phantasma page once (netplay: the file stands aside).
- Defaults chosen while the questions below are open (each easy to flip): earned-part shop removal on **new
  games only**; MoA prizes PP already sells **stay in the shop**; unread counts **wanted** on the picker; MoA
  chapter mails **on a MoA-missions-completed count** (kind 4, our hook).

### 4b. First run in the headless sandbox (2026-12-17)
Built with `scripts/linux/build.sh` from a test image (packs), started with the launcher's quick start
(`ACG1PLUS_START=new` / `load`), pack made by `moa_mail_pack.py` from the MoA work pack. MoA missions were stood in
by writing engine numbers 20-33 and "completed" into spare mission-table slots 40-53 (no MoA missions in `main` yet).

| Check | Result |
|---|---|
| New game, hub | "You have new mail." (after fix 1) |
| Mail list / subjects | MoA subjects in the game's own list ("Request", "Arena", "Sponsor", "Arena Registration", ...), newest first, read marks work |
| Text pages | MoA text shows, sender line and all (our page swapped into entry 819's load) |
| Pictures | MoA mails 3 and 9 show their part picture (top right) when the text reaches `%0` |
| Gifts | 50,000 credits on mail 3 and on mail 9, once each; a test `gift_part=` adds the part to owned |
| SAVE, quit, LOAD | All 10 received mails back, read marks kept, no second gift |
| Earned parts | New game: the listed parts' shop stock is 0 (after fix 2); LOAD keeps the save's shop |
| Pack missing, save has MoA mail | No hang: the mails show the disc's placeholder subjects (Japanese "dummy") and an empty body |

Fixes found by running:
1. **The Mail entry stayed shut.** The hub asks `0x80093C04` "is any mail due?" for its new-mail mark
   (`0x8004C42C`) and, while nothing has been received, to decide whether Mail opens at all (`0x8004C6F8`). It knows
   only kinds 0-3, so with only MoA mail due the screen never opened, and delivery (which runs when it opens) never
   happened. Now the hook answers yes when a MoA mail is due.
2. **Earned parts were not taken out of the shop on the launcher's quick start.** The hook checked the return address
   of the title's call (`0x8009EA7C`); the quick start makes the same two calls from its own code. Now a flag set on
   entry to `0x8005895C` is read at the next `0x800AE088`, whoever calls.
3. **Pictures** (new): the screen's text reader treats `%N` as "show picture N of this mail" (`0x8009592C`), loads it
   with `0x8004F478(19, 0x333 + n, 0x80095708)` and the callback sends the TIM to VRAM `0x380,0x80` (palette
   `0,0x1E3`). Phantasma's own mails have none, but the code is all there. Ours are n = 0x100 + k, loaded as entry
   817 (20,480 bytes, the only MIS.T entry big enough for MoA's 12,288-byte pictures) and filled on the callback's entry.

Still to look at: the MoA texts of mails 3 and 9 say "50000C and an AC Part": the part only comes with
`--with-part-gifts` once MoA parts are in. With the pack removed, received MoA mails show as placeholders (could be
hidden from the list later).

## 5. Questions for the owner (from the old handover, still open)
1. Shop removal for earned parts: new games only, or existing saves too? (Owned parts stay owned either way.)
2. MoA arena prizes that PP already sells: take them out of the shop, or leave PP's shop as it is?
3. Unread counts on the picker rows: still wanted?
4. MoA's chapter mails: deliver them on MoA's chapter rule (our hook), or tie each one to a MoA mission instead
   (no hook needed, the game's kind 1 does it)?

## 6. Checks to run later (live; to be numbered in `ROUND1.md`)
- On a PP save with an imported MoA mission 2 / 8 / 12, the hidden part appears while not owned, and is
  gone after it is picked up (owned 1).
- After a LOAD, open Mail once and check an imported MoA mail is still due (trigger table re-copied from
  our 818).
