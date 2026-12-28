# State (2026-12-28, 22:15)

**Phase:** `bot.py` is unchanged and submittable (public 661.3, all official checks pass, 0 crashes on 108 new teammate maps). A better bot is
ready to finish in `experiments/`; it needs one patch and a full test before it replaces `bot.py`. The slides have not been started.

**Running:** nothing.

**Next**
1. Finish the new bot (about 10 minutes of runs):
   `cp experiments/bot_candidate.py /tmp/new.py && patch /tmp/new.py experiments/relay_fixes_UNTESTED.patch`, then for old and new:
   `python3 experiments/eval_maps.py BOT.py pub,ikat,akul,rafi OUT.json`, the same with `bench` and `syn204-276`, and `compare_maps.py OLD.json NEW.json`.
   Accept if there are 0 crashes and it is no worse than the candidate (table in the notebook, last entry). Otherwise use the candidate without the patch.
2. Copy it to `bot.py`; run `python3 run.py --check --scenario pub_...` (4 maps) and `python3 sim_test.py --edge`; time bm_30 and bm_60 alone. Update
   `EXPLANATION.md` (fleet, relays, scores, limits). Never edit `bot.py` during runs.
3. Slides and video script (request below). Only after step 2, so the replays show the final bot.
4. Team code: `cp bot.py <team_code>.py`, run the checks on it, submit. Rafi's 8 `holdout/` maps: once, at the very end.

**Slides request (user: "do the slide making later")**
- Launch a subagent. It must run `/ponytail:ponytail ultra` and `/andrej-karpathy-skills:karpathy-guidelines` first. Output goes in a separate folder `presentation`.
- Base prompt: `../slide_prompt.md`. Skill: https://github.com/Kuneosu/make-slide (read at 3b58beb: only templates and instructions, no installer needed).
- Smooth, flashy but meaningful animations. Launch the project and take real screenshots or videos of the viewer for the slides (viewer: `run.py --view`, V hides panels).
- Script of about 4 minutes (limit 3-5) in English; the user presents in Bangla. Plan: English script plus Bangla narration in the speaker notes.
- Story: we saw the problem and split it into smaller ones by priority: 1 order selection, 2 fleet allocation, 3 pathfinding, 4 predictive battery,
  5 recon and hidden orders, 6 relays. Each one: problem, solution, why this solution, compared with other solutions and why ours is best for that job.
- Check the guide PDF. Judges: strategy and trade-offs 35%, replay walkthrough 30%, generalization and edge cases 20%, clarity and honest limits 15% (with AI use).
  Suggested timing: 1:00 approach, 1:30 live replay, 1:00 edge cases, 0:30 limits. No AI voice.
- `slide_prompt.md` is out of date: it says relays were not built, fleet RRSH, 3 crashes and 21 NFZ hits left, exactly 7 slides, and refers to an attached Bangla
  script that is not in this folder. Use final measured numbers, and never show holdout scores.
- Comparison material: A* (rejected), nine fleets, pad rule (rejected), early recon (rejected), relay ceiling; all in the notebook's last entry.

**For teammates tuning parameters:** use `experiments/eval_maps.py` on pub, ikat and rafi, compare map by map with `bot.py`, and accept only gains above twice the
standard error with no new crashes. Synthetic seeds 0-275 are used; fresh ones start at 276. Most useful new maps: heavy cargo, 145-205 orders.

**Open:** team code and name, submission deadline, upload link.

**Claims**

| Claim | Status |
|---|---|
| `bot.py`: public 661.3, 0 crashes, 0 NFZ hits | VERIFIED (official runner) |
| `bot.py`: 0 crashes on 108 unseen teammate maps | VERIFIED |
| Candidate beats `bot.py` by 13.8 ± 2.5 on 72 unused seeds, 0 crashes on 244 maps | VERIFIED, on synthetic maps for the gain; on ikat +2.0 ± 5.4, Akul85 -2.9 ± 4.6 |
| Candidate lowers the public score to 651 | VERIFIED (public counts 10%, private 60%) |
| Candidate is worse on heavy-cargo maps | SUPPORTED (bm_16, bm_46); the guide warns of heavier cargo |
| Relay fixes in the patch help | SUGGESTIVE ONLY: +6 on variants of 5 relay maps; not run elsewhere |
| ~~Relays leave maps that do not need them unchanged~~ | RETRACTED: -0.2 ± 0.3 overall, hidden_008 -27 |
| ~~Few charging pads call for a different fleet~~ | NOT SUPPORTED on unused seeds |
| ~~RRSH is the best fleet~~ | RETRACTED: one Heavy is +10.1 ± 2.8 on unused seeds |
| A* or early recon is worth building | NOT SUPPORTED (+2.7 ± 3.1; +0.5 ± 3.7) |
| CPU stays under 30 s | VERIFIED alone on this laptop (worst 23 s); 38.7 s on a busy one |
| 562.0 mean, 0 crashes on seeds 0-131 (`bot.py`) | VERIFIED on synthetic maps; four of these seeds were used to find fixes |
| ~~0 crashes, public 666.9~~ (bot at b0f844c) | RETRACTED: crashed on seeds 44 and 55 |

**Remotes:** `origin` = private Azm1ne/decode-the-storm, `upstream` = organisers' starter kit. Branch `main`. Keep `EXPLANATION.md` in sync with `bot.py`.
