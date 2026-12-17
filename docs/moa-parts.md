# Master of Arena parts in Phantasma (0.7 parts, first step)

**What it does:** 14 Master of Arena parts come into Phantasma (garage, fights, prizes; ordinary Phantasma owned-part
numbers), unlocked the way MoA unlocks them. And 27 Phantasma parts that MoA changed are sold a second time with MoA's
numbers ("MoA copies", below).

| Kind | Parts (MoA number = Phantasma number) | Owned-part index |
|---|---|---|
| head | HD-12-RADAR 11, HD-HELM 12, HD-H10 13, HD-4004 14 | 11-14 |
| core | XXL-D0 4 | 22 |
| arms | AN-891-S 8, AW-R/4 21 (weapon arms) | 37, 50 |
| legs | LN-S3 9, LB-H230 20, LF-TR-0 24, LC-HTP-H5 32 | 62, 73, 77, 85 |
| blade | LS-1000W 4 | 241 |
| booster | B-PT000 7 | 150 |
| FCS | P/CV 10 | 118 |

**How to make the pack** (on the player's PC, from their own MoA disc 1; nothing goes in the repo):

    python3 -I tools/parts/moa_parts_pack.py --disc WORK/ma-disc --out CONTENT [--stock moa|shop] [--no-moa-spec]

**Unlocking (owner, 2026-12-17: "as they were in the original game")**: `--stock moa` (default) copies MoA's new-game
shop: only XXL-D0 is sold. On MoA the others come from the arena (prize table, `arena-prizes.md` §4: every one of the 14
except HD-HELM and P/CV), the two mission pickups (HD-HELM mission 2, P/CV mission 12) and mail (LS-1000W, chapter 5;
`tools/mail/moa_mail_pack.py --with-part-gifts`). So they appear as those pieces give them. Note for the MoA arena
prizes: MoA's prize table names MoA owned-part indexes; for these 14 they equal Phantasma's except LS-1000W (MoA 247,
Phantasma 241). `--stock shop` sells 1 of each instead.

## MoA copies of changed parts (owner, 2026-12-17)

MoA changed some Phantasma parts (`content-data.md` 1b). Each such part is sold a second time with MoA's numbers, in a
free slot of the same kind, named `<name> MoA` (or `<name>/M` where the shop's 12 letters don't fit "MoA"). Price: **+20%
for a clear upgrade, -20% for a clear nerf**, unchanged when mixed. Sold when MoA sells the part (or MoA starts you with
it). In a fight a copy uses the original's model; for the stat compile the original's record is swapped for MoA's.

| Kind | Copies (verdict) |
|---|---|
| head | HD-G780 (nerf: lower defences) |
| core | XXA-S0 (nerf) |
| arms | AN-3001, ANKS-1A46J (nerf) |
| legs | LN-1001, LN-1001-PX-0, LN-1001B, LN-D-8000R, LB-4400, LB-4401, LB-4303, LB-1000-P, LBKS-2B45A (upgrade: carry more); LN-3001, LN-SSVR (nerf) |
| generator | GPS-VVA, GPS-V6, GRD-RX5, GRD-RX6, GRD-RX7 (upgrade: more energy) |
| FCS | COMDEX-C7, QX-21, QX-9009, RATOR (upgrade: bigger lock boxes / range); FBMB-18X (mixed) |
| back | WM-AT, WC-IR24 (nerf: heavier; WM-AT also less ammo and range) |

**No room** (every free slot of that kind is used): legs LN-3001C, LN-2KZ-SP, LNKS-1B46J and the 4 caterpillars
LC-MOS18, LC-UKI60, LC-HTP-AAA, LC-MOS4545; FCS COMDEX-G0, COMDEX-G8, QX-AF, TRYX-BOXER, TRYX-QUAD; the changed hand
weapons (WG-1-KARASAWA, WG-XFwPPk, WG-RF/5, WG-RF/P, WG-B2120, WG-B2180, WG-RFM118, WG-PB26, WA-Finger): Phantasma's
hand table is full. Which ones get the slots is a list at the top of the tool (`SPEC`).

Known edge: a build with an original back weapon on one shoulder and its MoA copy on the other gets MoA's numbers on
both for that fight.

**How it works:** `game/acg_parts.c` (top comment). Part records go into Phantasma's empty (DUMMY) slots when the
menu module loads; the fight-body lists get MoA's additions (rules checked against MoA's own lists: identical, and
every list has room); XXL-D0 uses the XCA-00 bodies like on MoA; garage / shop models, textures and fight models are
served from the pack when the game reads those archive entries.

**Tested** (sandbox, headless, test disc image from the packs, 2026-12-17): the shop lists the MoA heads, core, arms
and legs with their 3D models and textures; buying works; the garage fits them; a test sortie with XXL-D0 + AN-891-S +
LN-S3 + HD-4004 loads body set 8 (heavy legs, so LN-S3's move worked) with all four MoA models; AW-R/4 + LC-HTP-H5 loads
body set 69 and AW-R/4 fires as a cannon. Not looked at yet: LB-H230, LF-TR-0, B-PT000, LS-1000W, P/CV in a fight.

**Things to know:**
- MoA made Phantasma's generators stronger (GPS-VVA 4,728 -> 6,000 energy output). Its parts were balanced for that,
  so with Phantasma's own generators a build of MoA parts is often over the energy limit and won't sortie. The
  "GPS-VVA MoA" copy fixes it (tested: the full MoA build sorties with it).
- Old saves keep their shop: the new parts are only stocked on a new game (same rule as the mail work).
- Not in yet: MoA's 5 hand weapons and 7 back weapons (Phantasma's tables are full there, they need new homes),
  SP-DEtq (Phantasma's option 11 is a different part) and SP-ABS_Re (its effect is not in Phantasma's stat code).
