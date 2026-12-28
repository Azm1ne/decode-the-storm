# State (2026-12-28, evening)

**Phase:** `bot.py` is submittable. Public 654.0, official checks pass on all 4 maps. No crashes on 112 maps (4 public, practice seeds
0-107). On the 30-map adversarial benchmark it has 40 NFZ hits, 2 crashes and 1 map over the CPU limit.

**Running:** nothing.

**Next**
1. Bot fixes proposed to the user, **waiting for approval, not applied**:
   a. No-fly pricing: `git apply docs/pending_nfz_fix.patch` (NFZ hits 40 to 2, crashes 2 to 1, public unchanged).
   b. CPU limiter: search less as a deterministic work counter nears the limit (bots cannot read a clock). bm_30 takes 33 s; limit 30 s.
   c. Trace the bm_30 crash (D10_R, tick 78, surging storm) and fix it if the cause is clear.
   d. Then rerun the checks below and update `EXPLANATION.md` and this file.
2. Get the team code, then `cp bot.py <team_code>.py` and run `python3 run.py --bot <team_code>.py --check --all`.
3. Record the 3-5 min video from `EXPLANATION.md` (30% of the final score, no AI voice).
4. Add teammates: GitHub Settings > Collaborators, or `gh api -X PUT repos/Azm1ne/decode-the-storm/collaborators/<user>`.
5. Optional score work: pad priority (+3.8 ± 2.2, a few lines, retest first); fleet-wide planning several trips ahead (untested; keep only
   if it gains 10+ on fresh maps with no new crashes).

**Checks after any bot change** (do not edit `bot.py` while they or Antigravity are running)
- `python3 run.py --check --all` and `python3 sim_test.py --edge`
- `python3 benchmark.py bot.py` (30 adversarial maps; for finding bugs, not predicting the score)
- Fresh practice seeds start at 108; 0-107 are used. `sim_test.py bot.py N` runs seeds 0 to N-1 only.

**Open:** approval for 1a-1c, team code, teammates' GitHub usernames, submission deadline and upload link.

**Claims**

| Claim | Status |
|---|---|
| Public score 654.0, 0 crashes, 0 NFZ hits | VERIFIED (official runner) |
| ~~0 crashes, public 666.9~~ (bot at b0f844c) | RETRACTED: crashes on seeds 44 and 55, KeyError if a storm surges at tick 0. Fixed; the fixes cost 13 public points |
| Safety fixes do not lower the average | SUPPORTED: about +2 on seeds 44-107, within noise (+7.6, +2.0, -4.9 by batch) |
| 555 mean, 463 worst on 40 fresh maps (seeds 68-107); 547 / 454 on seeds 20-43 | VERIFIED on synthetic maps only; real hidden maps unknown |
| The bot avoids no-fly zones | NOT SUPPORTED: 0 hits on public maps, 40 on the benchmark; it enters on purpose because the cost is undercounted |
| The NFZ patch is an improvement | VERIFIED on the benchmark (524.7 vs 519.0), neutral on public and seeds 44-67 |
| CPU stays under 30 s | NOT SUPPORTED at the extreme (bm_30: 33 s); 3-6 s on public and practice maps on an idle machine |
| The spec's other algorithms would help a lot | NOT SUPPORTED: rough ceilings of +11 to +22, see notebook |
| RRSH is the best fleet | ~~suggested by tuning maps~~ NOT SUPPORTED on held-out maps (tie) |

**Remotes:** `origin` = private Azm1ne/decode-the-storm, `upstream` = organisers' starter kit. Branch `main`.
Keep `EXPLANATION.md` in sync with `bot.py`.
