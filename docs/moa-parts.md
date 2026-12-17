# Master of Arena parts in Phantasma (0.7 parts, first step)

**What it does:** 14 Master of Arena parts show up in Phantasma's shop and garage, can be bought, fitted and taken
into fights, and can be given as mail or mission prizes (they have ordinary Phantasma owned-part numbers).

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

    python3 -I tools/parts/moa_parts_pack.py --disc WORK/ma-disc --out CONTENT [--stock shop|moa]

`--stock shop` (default) puts 1 of each in the shop on a new game. `--stock moa` keeps MoA's own rule: only XXL-D0 is
sold, the rest are prizes. The mail pack's `earned.txt` (HD-HELM, P/CV, LS-1000W) still keeps those out of the shop,
and `tools/mail/moa_mail_pack.py --with-part-gifts` can now give LS-1000W as the chapter-5 gift.

**How it works:** `game/acg_parts.c` (top comment). Part records go into Phantasma's empty (DUMMY) slots when the
menu module loads; the fight-body lists get MoA's additions (rules checked against MoA's own lists: identical, and
every list has room); XXL-D0 uses the XCA-00 bodies like on MoA; garage / shop models, textures and fight models are
served from the pack when the game reads those archive entries.

**Tested** (sandbox, headless, test disc image from the packs, 2026-12-17): the shop lists the MoA heads, core, arms
and legs with their 3D models and textures; buying works; the garage fits them; a test sortie with XXL-D0 + AN-891-S +
LN-S3 + HD-4004 loads body set 8 (heavy legs, so LN-S3's move worked) with all four MoA models; AW-R/4 + LC-HTP-H5 loads
body set 69 and AW-R/4 fires as a cannon. Not looked at yet: LB-H230, LF-TR-0, B-PT000, LS-1000W, P/CV in a fight.

**Things to know:**
- MoA made Phantasma's generators stronger (GPS-VVA 4,728 -> 6,000 energy output, `content-data.md` 1b). Its parts
  were balanced for that, so with Phantasma's starting generator a build of MoA parts is often over the energy limit
  and the game won't let it sortie. A bigger generator fixes it. Taking MoA's generator numbers is an owner choice.
- Old saves keep their shop: the new parts are only stocked on a new game (same rule as the mail work).
- Not in yet: MoA's 5 hand weapons and 7 back weapons (Phantasma's tables are full there, they need new homes),
  SP-DEtq (Phantasma's option 11 is a different part) and SP-ABS_Re (its effect is not in Phantasma's stat code).
