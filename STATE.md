# State (2026-12-28)

**Phase:** `bot.py` is a complete, submittable planner. Public 666.9, official checks pass on all 4 maps, 0 crashes on 48 maps.

**Running:** nothing.

**Next**
1. Get the team code, then `cp bot.py <team_code>.py` and run `python3 run.py --bot <team_code>.py --check --all`.
2. Record the 3-5 min video from `EXPLANATION.md` (30% of the final score, no AI voice).
3. Add teammates: `gh repo edit` cannot do it; use GitHub Settings > Collaborators, or `gh api -X PUT repos/Azm1ne/decode-the-storm/collaborators/<user>`.
4. Optional score work: Heavies idle a lot and heavy orders are missed; perishables arrive at about 70-80% freshness (both measured
   on the earlier SRH fleet). Test with `python3 sim_test.py bot.py 20 key=value`, then confirm on fresh seeds (44 and up).

**Open:** team code, teammates' GitHub usernames, submission deadline and upload link.

**Claims**

| Claim | Status |
|---|---|
| Public score 666.9 with 0 crashes | VERIFIED (official runner) |
| Bot generalises: 547 mean on 24 held-out synthetic maps | VERIFIED on synthetic maps only; real hidden maps unknown |
| RRSH is the best fleet | ~~suggested by tuning maps~~ NOT SUPPORTED on held-out maps (tie) |
| CPU is safe on the judges' machine | SUGGESTIVE ONLY: 5-8 s here, limit 30 s |

**Remotes:** `origin` = private Azm1ne/decode-the-storm, `upstream` = organisers' starter kit. Branch `main`.
Keep `EXPLANATION.md` in sync with `bot.py`.
