# AC animation fields on Project Phantasma (for the replay viewer), 2026-11-28

Static read of PP USA (SLUS-00670), `GG/COM/FDAT.T` 202 (missions engine) and 204 (VS), both loading at
`0x800490D0` (file offset = address − `0x800490D0`). Live checks run 2026-11-28 (see "Live checks" below). Plan: `docs/research-tools-plan.md`.
MoA layout: `renderer.md` "ACs (VS)" (pose record, joint record).

## AC object fields the pose routine is called with
Same in every engine checked (VS 204 call `0x8005F998`-area, missions 202 call `0x8005F384`). All 8 bytes lower
than MoA, as the rest of this block.

| PP AC + | MoA + | What (from MoA's reading) |
|---|---|---|
| 0x60 | 0x68 | pointer to this AC's pose record (0 = none yet) |
| 0x0E | 0x0E | model number (pose routine gets +0x80) |
| **0x64** (byte) | 0x6C | **main animation number** (0 at spawn) |
| **0x6E** (s16) | 0x76 | **main animation time** (frame + 4.12 fraction) |
| 0x72 (s16) | 0x7A | cross-fade step on a new main animation (0 = cut) |
| **0x65** (byte) | 0x6D | **second-layer animation** (0xFF = none; spawn sets 0xFF) |
| 0x74 (s16) | 0x7C | second-layer time |
| 0x76 / 0x78 / 0x7A | 0x7E… | aim angles (pointer to the three is passed) |

Spawn init (missions engine `0x800769D4`–`0x80076A28`): +0x64 = 0, +0x6E = 0, +0x65 = 0xFF, +0x72 = 0,
+0x60 = 0, aim copied from `0x8003BCA4`.

## Pose routine copies (same first 24 bytes)
| FDAT | Engine | Pose routine | Callers |
|---|---|---|---|
| 202 | missions (AC TEST too: live check A3 below) | `0x80052C44` | `0x8005B81C`, **`0x8005F384`** (player), `0x8005F654`, `0x8005F8B8` |
| 203 | not named | `0x80052910` | |
| 204 | VS | `0x80051B44` | `0x8005A83C`, `0x8005F998`, `0x8007B2C0` |
| 205 | arena | `0x80053CC4` | |

Missions engine player AC object: **`0x801E2DE0`** (read at `0x8005F30C`; fits the crash notes' "player object
+0x160 = `0x801E2F40`").

## What the recorder should log (proposal)
Two levels, both cheap:
1. **Animation state** per AC per frame: +0x64, +0x6E, +0x65, +0x74, +0x72, aim +0x76…+0x7A, position +0x08…,
   facing +0x12, model +0x0E, state +0x3C. The viewer replays this with our own animation decoder.
2. **Joint matrices** (better): after the pose routine runs, each joint record holds its finished model-space
   matrix (MoA joint record +0x28…+0x47, 32 bytes). Logging those means the viewer copies the game's exact pose,
   cross-fades and aim included, and only needs the meshes. About 20 joints × 32 bytes ≈ 640 bytes per AC per frame
   (~2.3 MB a minute).

## Open (live checks)
- A1: in VS, write a value to P1 +0x64 and watch the pose record +0x04 follow; confirm +0x6E counts per frame.
- A2: confirm the pose record and joint record layouts are the MoA ones (record +0x20 joint array, joint +0x28
  matrix) on PP, and find the 202 pose-record addresses (`0x80052C44` builds them from a different base).
- A3: confirm AC TEST runs on the missions engine (FDAT 202) and that `0x801E2DE0` is the player there.
- Where the main animation is chosen each frame (few direct stores to +0x64; the state handlers likely go
  through a helper).

## Live checks (2026-11-28, sandbox, test disc from the packs, headless)
Route: title → Scenario Mode → New Game → name → garage → A.C. TEST.
- **A3 confirmed:** AC TEST runs on the missions engine: RAM at `0x800490D0` matches FDAT 202 byte for byte.
  Player AC object is **`0x801E2DE0`**; its pose record pointer (+0x60) = `0x801A1CE8`.
- **Animation fields confirmed by watching them** (standing → walking forward):
  +0x64 goes 0 (stand) → 1 → 37 / 41 / 23 (start of the step; state +0x3C = 128 / 129 / 96) → **2 = walk**
  (state 1). +0x6E counts **whole frames** (0…15 and wraps for the walk loop), not 4.12 as the table above
  guessed; the fraction lives in the pose record. +0x65 stays 0xFF, +0x72 = 512 or 1024 (cross-fade step).
  Aim +0x76 / +0x7A move while turning.
- **A1 (write test), partly:** writing +0x64 by hand is overwritten by the game the same frame (the state
  handler sets it every step), so it can't force an animation from outside. The link itself is shown
  instead: pose record +0x04 always equals AC +0x64 and pose record +0x06 equals AC +0x6E. Forcing an
  animation would need a hook after the state handler. Not needed for recording.
- **A2 pose record = MoA layout:** +0x04 animation, +0x06 frame, +0x1C model (`0x800DCDA0`, header +5 =
  45 joints), +0x20 joint array (`0x800AA020`), +0x24 owner = AC + 0x60 (= `0x801E2E40`). Same 40 bytes.
- **Joint records: stride 0x7C (124) and the +0x28 matrix hold.** Joints 23…44 have parent pointers
  (+0x48) exactly on the 0x7C grid and their model-space translations (+0x3C…) change every frame of the
  walk. `?` Records 0…22 show parent values 0x10 off the grid; not explained yet (the recorder can log the
  whole array as it is either way).
- Upshot for the recorder: logging 45 × 32 bytes (matrix + translation) per AC per frame from the joint
  array gives the game's exact pose. Address chain to follow each frame: AC +0x60 → record +0x20.

## Still open
- AC TEST enemy spawn (data or code) for "no enemies".
- Why records 0…22 differ (cockpit/hidden joints? a second hierarchy?).
- VS mode (Link) can't be tested alone: it waits for a second console.
