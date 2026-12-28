# State (2026-12-28, late night)

**Phase:** `bot.py` is submittable. Public 664.4, official checks pass on all 4 maps. No crashes on the public maps, practice seeds 0-131,
200-223 and 300-329, the 60 benchmark maps, the 40 trial maps or ikat's 30 maps (branch `fix/bot-bug-report`, see the last notebook entry).

**Running:** nothing. An idle Antigravity session (`agy`) is open and can edit this folder.

**Next**
1. Run the bot once on Rafi's maps, which it has never seen: `generated_maps_by_rafi/development/` and `validation/` (38). Keep the 8
   `holdout/` maps sealed until the bot is final. ikat's 30 maps are no longer unseen: two of them were used to find crash causes.
2. Get the team code, then `cp bot.py <team_code>.py` and run `python3 run.py --bot <team_code>.py --check --scenario pub_01_valley_ops` (and pub_02 to 04).
3. Record the 3-5 min video from `EXPLANATION.md` (30% of the final score, no AI voice).
4. Do not build refuel or relay planning for public-style maps (0-3% of public value). It is what the bm_36-40 maps lack.

**Checks after any bot change** (do not edit `bot.py` while they or Antigravity are running)
- `python3 run.py --check --scenario <pub map>` for the 4 `pub_` maps (`--all` now also runs Akul85's 40 trial maps), `python3 sim_test.py --edge`
  and `python3 tests/test_bot_bugs.py`
- `python3 benchmark.py bot.py` (60 adversarial maps; for finding bugs, not predicting the score); time bm_30 and bm_60 alone
- Fresh practice seeds start at 330; 0-131, 200-223 and 300-329 are used. `sim_test.py bot.py N` runs seeds 0 to N-1 only.

**Open:** team code, submission deadline and upload link.

**Claims**

| Claim | Status |
|---|---|
| Public score 664.4, 0 crashes, 0 NFZ hits | VERIFIED (official runner) |
| ~~0 crashes, public 666.9~~ (bot at b0f844c) | RETRACTED: crashes on seeds 44 and 55, KeyError if a storm surges at tick 0. Fixed; the fixes cost 13 public points |
| Safety fixes do not lower the average | SUPPORTED: about +2 on seeds 44-107, within noise (+7.6, +2.0, -4.9 by batch) |
| 565.9 mean, 448 worst, 0 crashes on practice seeds 0-131 | VERIFIED on synthetic maps only, and seeds 44, 55, 68, 114 were used to find fixes |
| The bot avoids no-fly zones | MOSTLY: 0 hits on public maps, 2 on the 60 benchmark maps (was 119, then 21), 4 on practice seeds 0-131 (was 12) |
| CPU stays under 30 s | VERIFIED with 2-3 processes on ikat's laptop (worst 16 s). With all cores busy a few maps measure 30-31 s |
| The bug-report fixes raise the score | SUPPORTED on the benchmark maps (+9.0 ± 3.5); NOT SUPPORTED elsewhere (+0.8 ± 1.8 on 94 maps, -2.2 ± 3.3 on ikat's 30 and the public 4) |
| Refuel or relay planning is worth building | NOT SUPPORTED: it touches 0-3% of order value on public maps (estimate, calm wind) |
| The spec's other algorithms would help a lot | NOT SUPPORTED: rough ceilings of +11 to +22, see notebook |
| ~~RRSH is the best fleet~~ | NOT SUPPORTED on held-out maps (tie) |

**Remotes:** `origin` = private Azm1ne/decode-the-storm, `upstream` = organisers' starter kit. Branch `main`.
Keep `EXPLANATION.md` in sync with `bot.py`.
