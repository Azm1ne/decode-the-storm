# State (2026-12-28, late night)

**Phase:** `bot.py` is submittable. Public 661.3, official checks pass on all 4 maps. No crashes on the public maps, practice seeds 0-131
or bm_01-30. On the newer bm_31-60 it crashes 3 drones (bm_39, bm_55).

**Running:** nothing. An idle Antigravity session (`agy`) is open and can edit this folder.

**Next**
1. Run the bot once on the teammates' maps, which it has never seen, before changing anything: `tests/hidden_maps/maps/` (ikat, 30),
   `scenarios/trial_*.json` (Akul85, 40), `generated_maps_by_rafi/development/` and `validation/` (Rafi, 38). Keep Rafi's 8 `holdout/`
   maps sealed until the bot is final.
2. Get the team code, then `cp bot.py <team_code>.py` and run `python3 run.py --bot <team_code>.py --check --scenario pub_01_valley_ops` (and pub_02 to 04).
3. Record the 3-5 min video from `EXPLANATION.md` (30% of the final score, no AI voice).
4. Optional: find why bm_39 gives up a delivery at the last moment (notebook, last entry). One attempt, then rerun all checks.
5. Optional score work: pad priority (+3.8 ± 2.2, a few lines, retest first). Do not build refuel or relay planning (0-3% of public value).

**Checks after any bot change** (do not edit `bot.py` while they or Antigravity are running)
- `python3 run.py --check --scenario <pub map>` for the 4 `pub_` maps (`--all` now also runs Akul85's 40 trial maps), and `python3 sim_test.py --edge`
- `python3 benchmark.py bot.py` (60 adversarial maps; for finding bugs, not predicting the score); time bm_30 and bm_60 alone
- Fresh practice seeds start at 132; 0-131 are used. `sim_test.py bot.py N` runs seeds 0 to N-1 only.

**Open:** team code, submission deadline and upload link.

**Claims**

| Claim | Status |
|---|---|
| Public score 661.3, 0 crashes, 0 NFZ hits | VERIFIED (official runner) |
| ~~0 crashes, public 666.9~~ (bot at b0f844c) | RETRACTED: crashes on seeds 44 and 55, KeyError if a storm surges at tick 0. Fixed; the fixes cost 13 public points |
| Safety fixes do not lower the average | SUPPORTED: about +2 on seeds 44-107, within noise (+7.6, +2.0, -4.9 by batch) |
| 562.0 mean, 447.8 worst, 0 crashes on practice seeds 0-131 | VERIFIED on synthetic maps only, and seeds 44, 55, 68, 114 were used to find fixes |
| The bot avoids no-fly zones | MOSTLY: 0 hits on public maps, 21 on the 60 benchmark maps (was 119), 12 on 132 practice maps |
| CPU stays under 30 s | VERIFIED alone on this laptop (worst bm_60: 23 s). NOT SUPPORTED on a busy or about 1.3x slower machine for such extreme maps |
| Tonight's fixes raise the score | NOT SUPPORTED beyond noise; they buy safety |
| Refuel or relay planning is worth building | NOT SUPPORTED: it touches 0-3% of order value on public maps (estimate, calm wind) |
| The spec's other algorithms would help a lot | NOT SUPPORTED: rough ceilings of +11 to +22, see notebook |
| ~~RRSH is the best fleet~~ | NOT SUPPORTED on held-out maps (tie) |

**Remotes:** `origin` = private Azm1ne/decode-the-storm, `upstream` = organisers' starter kit. Branch `main`.
Keep `EXPLANATION.md` in sync with `bot.py`.
