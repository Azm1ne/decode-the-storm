# Lab notebook (append only)

## 2026-12-28: starter bot to planner

Score = 0.7 mean + 0.3 min. "Public" = 4 public maps. Synthetic maps = `sim_test.synth(seed)`; seeds 0-19 were used for tuning,
seeds 20-43 were held out until the end. The bot is deterministic, so there is one run per map; the spread is across maps.

| Step | Public | Synthetic mean / min | Crashes |
|---|---|---|---|
| Starter bot | 151.5 | not run | 36 (public only) |
| First planner, wide search, fleet SRSH | 551.9 | 508.6 / 315.2 (16 maps) | 8 |
| Cargo weight fix, mu 0.15, fleet SRH | 616.1 | 532.9 / 457.8 (12 maps) | 3 |
| Doorstep fix and surge reserve | 638.7 | 539.0 / 414.6 (12 maps) | 1 |
| mu 0.18 | 626.2 | 560.0 / 467.4 (20 maps) | 0 |
| Fleet RRSH (still 60 rounds) | 665.1 | 564.1 / 482.9 (20 maps) | 0 |
| Final: RRSH, 250 rounds | **666.9** | held out: 547.1 / 454.4 (24 maps) | 0 |

**Held-out fleet comparison** (seeds 20-43, 250 rounds): RRSH 547.1 / 454.4, SRH 553.1 / 471.0, RRS 551.3 / 435.3. This is a tie
within noise. RRSH was chosen for its public score, so its public lead is partly selection.

**Official check:** all 4 maps pass (sandbox, timing, determinism). CPU alone is 4.7-8.0 s per map; up to 18.7 s was seen with
11 maps in parallel.

**Bugs and root causes**
- Battery estimates ignored cargo aboard but not on the route, so heavy drones were stranded.
- Trips home were measured from the order centre, but drones deliver up to 20 units away. The home check then failed on arrival
  and the drone left with its cargo. Fixed with a worst-case edge distance and a smaller reserve once under way.
- Surges have 10 ticks of warning and stranded drones on tight returns. Fixed with the `shock` reserve.
- With no trip and too little battery to reach a hub near the end, drones flew and crashed. They now hover.

**Tried, no gain (removed or left at default):** lower time cost for Heavies, fading time cost near the end, pull towards busy hubs,
beam 5 / depth 4, idle 6, margin 3, kappa 0.7, fleets S, R, H, RH, RRH, SRHH, SRHR, SRHSH, SRHSRHR. Parameter differences of about
10 points are noise.

## 2026-12-28 (evening): spec review, safety fixes, adversarial benchmark

One deterministic run per map. "Fresh" = `sim_test.synth` seeds 44-107. ± is the standard error of per-map differences.

**Corrects the entry above.** "0 crashes" did not hold on new maps: the 666.9 bot (commit b0f844c) crashed 2 drones on seeds 44-67.

**Tarit's spec** (`decode-the-storm-engineering-spec_from_tarit.md`, one folder above the repo) was tested against that bot, seeds 44-67
(base 572.7 / min 486.1, public 666.9). Rows marked ceiling remove the problem completely, so they roughly bound any algorithm for it.

| Variant | Fresh | Public |
|---|---|---|
| No storms or NFZs (ceiling) | +22.0 ± 5.1 | 665.4 |
| 14 pads per hub (ceiling) | +11.3 ± 3.6 | 662.9 |
| No blackouts (ceiling) | +14.0 ± 3.5 | 667.9 |
| True total reward known (ceiling) | +13.6 ± 4.0 | 653.3 |
| Spec's online estimate of the total | +3.3 ± 3.6 | 665.0 |
| Pad priority: trip chargers first, at most `pads` requests | +3.8 ± 2.2 | 666.9 |
| mu 0.10 (spec) / mu 0.14 | -0.7 ± 5.4 / +4.6 ± 5.2 | 625.5 / 655.2 |
| zone 510 (spec's hidden order value) | +3.5 ± 1.8 | 653.9 |
| depth 5, beam 6 | +3.6 ± 2.6 | 662.5 |

None of the buildable variants is clearly better. The spec's fleet at budget 1000 (3S/4R/2H) equals ours. Beam router, set packing and
relays were not built.

**Safety fixes made in `bot.py`**
- `decide()` had no fallback and `run.py` does not catch bot errors. Now errors go to `safe()` (nearest hub, charge) and `failures`.
- `KeyError` when a storm is surging without a warning seen (tick 0). Fixed with `setdefault`.
- Seed 55: at tick 230 a drone could hover to the end but flew for an unreachable hub (rule was 1.5 per tick). Now `hover()` computes it.
- Seed 44: doorstep abort. At the edge of the delivery circle the home check still used docking radius 5, which already allows for the
  19-unit edge offset, so the offset was counted twice. Now 24 there. My first guess (home check ignores cargo weight) was wrong.
- The first version of the doorstep fix also applied to scans, hubs and look-ahead bookings (public 651.9). It was narrowed to cargo aboard.

| Bot | Public | Seeds 44-67 | 68-87 | 88-107 | Crashes |
|---|---|---|---|---|---|
| Before | 666.9 | 572.7 | 560.4 | 552.3 | 2 |
| After | 654.0 | 580.3 (+7.6 ± 2.9) | 562.5 (+2.0 ± 2.0) | 547.4 (-4.9 ± 2.1) | 0 |

Overall about +1.9, within noise. Seeds 44 and 55 were used to find the fixes; 68-107 were not. The public loss (Gale 663 to 623) was
accepted, not tuned away. After: seeds 0-19 566.1 / 475.2, seeds 20-43 546.7 / 454.4, no crashes. CPU 2.6-6.1 s per map when idle.

**Antigravity's benchmark** (`benchmark.py`, `generate_benchmarks.py`, `benchmark_scenarios/`, 30 adversarial maps). Its reported figures
(519.6 mean, 403.5 min, 2 crashes, 40 NFZ hits) are from the unfinished 651.9 bot, because it ran during the edits. `generate_benchmarks.py`
was only skimmed, not reviewed.

| Bot | Realistic 26 mean / min | Edge 4 mean | NFZ hits | Crashes |
|---|---|---|---|---|
| Before (b0f844c) | 518.0 / 430.3 | 388.8 (bm_28 fails with KeyError) | 33 | 4 |
| Current | 519.0 / 403.5 | 534.6 | 40 | 2 (bm_25, bm_30) |
| Current + `docs/pending_nfz_fix.patch` | 524.7 / 430.3 | 540.6 | 2 (bm_27) | 1 (bm_30) |

- **NFZ root cause:** drones enter on purpose to deliver CRITICAL orders. `trips()` charges 6.25 for inbound hits but not for the delivery
  tick or the flight home. The report blamed the detour planner; most traced hits do not support that. With the patch, public stays 654.0
  and seeds 44-67 change by -0.4 ± 0.4. Largest drops: bm_04 547 to 518, bm_12 543 to 526. **Not applied yet.**
- **bm_30 CPU:** 33.3 s total and 1308 ms worst tick when run alone. Over the 30 s limit (14 drones, budget 1450, 205 orders).
- **bm_30 crash:** D10_R, tick 78. It delivered inside a surging storm, set off for a second order there, then turned home at tick 72 with
  28 battery and ran out. Exact cause not found.
- Low scores on single-pad and blackout maps (bm_06, bm_10, bm_19, bm_26) were not investigated.

## 2026-12-28 (night): no-fly pricing, work limiter, two crash causes

"Before" is commit cff0b88. One deterministic run per map; ± is the standard error of per-map differences.

**Corrects the entry above.** "No crashes on seeds 0-107" was luck in part: the same bot crashes on fresh seed 114.

- **No-fly pricing:** applied `docs/pending_nfz_fix.patch` as it was (file removed, it is in git history).
- **bm_30 crash (cause found):** the get-home check left from the order's centre with docking radius 5, but drones drop from the edge of the
  circle, up to 19 units farther. In a storm those units cost 2.4x battery at 0.55x speed: predicted 25.9, real 29.4, available 28.0. The
  check now leaves from the real drop point when a storm covers it. Effect: benchmark +2.5 ± 2.0, seeds 108-131 -1.6 ± 2.0.
- **Seeds 114 and 68:** `leg()` redraws detours from each new position, so a drone flying home can lose the safe one. On 114 it switched
  H1, H2, H1 and ran out (cause traced). On 68 it was thrown off around an NFZ (same pattern, not traced as closely; it appeared only after
  the bm_30 fix changed the drone's schedule). `act()` now keeps the last detour as a candidate. Seeds 0-131: +0.95 ± 0.49.
- **CPU limiter:** `self.work` counts simulated flight ticks plus order checks, about 1.6-2.1 us each when idle. Over `cap` (10M per map,
  paced) or `tick_cap` (400k), it plans one stop ahead with fewer charging times and 12 orders per hub. The first two versions were too weak
  (floors of 13.6M on bm_30 and 14.3M on bm_60). Public and practice maps are unchanged by it (highest 8.2M). bm_30 score 629 to 599.

| Bot | Public | Seeds 0-131 mean / min | bm_01-30 | bm_31-60 | Crashed drones | CPU alone |
|---|---|---|---|---|---|---|
| Before | 654.0 | not run in full | 521.1, 40 NFZ, 2 crashes | 434.0, 79 NFZ, 5 crashes | seed 114 | bm_30 33 s |
| Final | 661.3 | 562.0 / 447.8, 12 NFZ | 528.0, 2 NFZ, 0 crashes | 432.1, 19 NFZ, 3 crashes | none on seeds | bm_30 17 s, bm_60 23 s |

- bm_31-60 were added by someone else (probably Antigravity) at 20:02 while this work was going on; not reviewed. Only bm_60 was used for
  tuning (the limiter). Remaining crashes: bm_39 (1 drone), bm_55 (2 drones). Not investigated.
- With 11 processes running, bm_30 and bm_60 measured 31-32.5 s of CPU. Time them alone.

## 2026-12-28 (late night): review of the bm_31-60 report, crash traces, teammate maps

`bot.py` did not change after the entry above. **Corrects it:** bm_31-60 were made by Gemini (Antigravity), confirmed by the user. Its
`benchmark.py` change (adds `--pack v1|v2`) was read; `generate_benchmarks.py` was not reviewed. bm_01-30 are unchanged in git.

- **Gemini's report** (V2 realistic mean 425.9, 3 crashes, 19 NFZ hits) matches our run. Its "bm_60 33.4 s CPU" is from the bot before the last
  limiter step (score 457.5; the final bot scores 446.3 and takes 23 s alone, 31 s with 11 processes running).
- **Refuel or relay planning:** the bot cannot plan "load, recharge at another hub, deliver". Share of order value that no drone can deliver
  and get home on one charge (calm wind, 5 battery reserve): public maps 0 / 0 / 0 / 3%; bm_36 78%, bm_37 63%, bm_38 49%, bm_39 6%,
  bm_40 42%. Decision: do not build it for the public-style maps.
- **bm_39 crash** (D04_H, tick 87): with two orders aboard and 12.3 battery it gave up on O124 at tick 85, just short of the delivery circle,
  turned for H3 and ran out. Same pattern as seed 44 and bm_30; exact trigger not found. No storm covered it, so the bm_30 fix does not apply.
- **bm_55** (2 crashes, 10 NFZ) and **bm_56** (9 NFZ): 120-radius zones close over drones or hubs. Traced only briefly.
- **Teammate maps:** ikat pushed branch `hidden-test-maps` (30 generated maps in `tests/hidden_maps/`, generator, checker). Only the file list
  was read. The bot has not been run on them, so they are a clean test set.
- **Merged teammates' maps from `main`** (ikat, Akul85, Md Mashrafi); only file lists were read, and the bot has not been run on them. The 40
  `trial_` maps are in `scenarios/`, so `sim_test.py` and `benchmark.py --suite public` now count only `pub_*` files as public.

## 2026-12-28 (22:00): unseen teammate maps, relays, fleet mix, A*, two crash fixes

**`bot.py` did not change.** All work is in `experiments/`: `bot_candidate.py` (tested), `relay_fixes_UNTESTED.patch` (not run),
`astar_rejected.patch`, and the tools `eval_maps.py` / `compare_maps.py`. "Old" = `bot.py` (commit 0ab01ba). One deterministic run per map;
± is the standard error of per-map differences. Tests were run by Claude Code, four parts of them by subagents (marked).

**Old bot on maps it had never seen: 0 crashes on 108.** ikat 30 maps: mean 596.6 / min 447.2, 1 NFZ hit. Akul85 40: 486.4 / 337.7. Rafi
development + validation 38: 549.2 / 320.6, 4 NFZ hits. Akul85's maps have 70-120 orders and budgets around 500; the official private maps have
145-205 orders, so ikat's and Rafi's are the better guide. Rafi's `holdout/` stays sealed. `edge_cases_50/` arrived later and was not run by us.

**Relays.** Order value that no drone can fly directly (calm wind): pub 1.2%, ikat 0.2%, Akul85 0.8%, Rafi 1.4%; above 5% on 4 of 112 maps.
`relays()` carries only such orders to a hub from which they can be flown. Relaying reachable orders too lost 10 points on pub_04.
- Relays alone vs old: pub+ikat+akul+rafi -0.2 ± 0.3 (hidden_008 523 to 496, D03 421 to 440). bm_36 288 to 358. So: insurance, not a gain.
- Review (subagent, 120 variants of 5 relay maps, so the errors are optimistic): of 952 relayed orders 619 were delivered, 325 expired. The
  relay was charged 30% of the second flight, which later costs 100%. Charging 100%: +6.05 ± 1.54, worst map -32. Two more fixes (relay under way
  dropped by the work limiter; full margin demanded in flight): +0.37 ± 0.34, kept for safety. All three are in the UNTESTED patch.
- Known risk, not fixed: on one variant a relay drone crashed where the old bot did not (likely a wind change beyond the 20-tick forecast).

**Fleet.** Nine cyclic mixes on 74 official-like maps: none clearly beats RRSH (best +4.4 ± 4.1, RRH -16.9 ± 3.6). Few pads per budget seemed to
favour fewer Heavies. Rules fixed in advance, then tested on unused seeds 132-203: one Heavy (R S H R S R S R S) **+10.1 ± 2.8**; no Heavy +11.2 ± 3.3 but lower
minimum; pad-count rule +8.2 ± 2.8, no better than always one Heavy, so **the pad rule is rejected**. The mix adapts to the budget only.
Costs: public 661 to 651; heavy-cargo stress maps fall (bm_46 374 to 300, bm_16 564 to 505, bm_47 435 to 355). D29 (no order of 4 kg or less) scores 417
with RRH and about 320 with the others, but order weights are not visible in `select_fleet()`.

**A\* rejected.** Time-aware grid A* wherever the detour still met a hazard, no CPU limit, 20 hazard maps: +2.7 ± 3.1 against the same bot without the
limiter, CPU up to 128 s on normal maps and 442 s on bm_30 (limit 30 s), no crash fixed. It was not optimised for speed.

**Crash causes (subagents)**
- bm_39: at the edge of the delivery circle D04_H had 11.96 battery left after the drop and needed 11.04 to H3, but the 1.0 reserve made it 12.04. The drop
  was rejected by 0.08, and it flew off with all its cargo and ran out. Fix: no reserve at the doorstep.
- bm_55: `home()` allowed "hover until the end" at 1.5 battery per tick and ignored the 6 per tick inside a no-fly zone. Fix: also ask `hover()`.
- bm_56's hits are not fixed; waiting for a closed hub to reopen gave no reliable gain.

**Early recon (subagent), rejected:** every zone is already scanned (median 27 ticks after opening). Seeing zones from tick 0: +0.5 ± 3.7. Free instant scans
would give +9.8 ± 4.1. Hidden orders are really worth 295-574, not 130 (`zone`); zone=250 gave +4.9 ± 3.6 and +1.5 ± 1.2 on synthetic maps: unproven.

**`experiments/bot_candidate.py` = relays + one Heavy + both crash fixes, vs old**

| Maps | Difference | 70/30 | Crashes | NFZ hits |
|---|---|---|---|---|
| Unused seeds 204-275 | **+13.8 ± 2.5** (52 better, 20 worse) | 524.9 to 541.4 | 0 to 0 | 6 to 7 |
| pub 4 | +1.9 ± 19.6 | 661.3 to 651.3 | 0 to 0 | 0 to 0 |
| ikat 30 | +2.0 ± 5.4 | 551.8 to 553.5 | 0 to 0 | 1 to 1 |
| Akul85 40 | -2.9 ± 4.6 | 441.8 to 437.4 | 0 to 0 | 0 to 0 |
| Rafi 38 | +11.0 ± 3.9 | 480.6 to 483.7 | 0 to 0 | 4 to 2 |
| Stress 60 | +9.3 ± 4.0 | 422.3 to 429.0 | 3 to 0 | 21 to 10 |

70/30 over 7 random maps: +12.1 on the unused seeds, +4.3 on pub+ikat+rafi. ikat and Rafi maps were used to choose the fleet; seeds 204-275 were not used for
anything. CPU alone: bm_30 17.0 s, bm_60 20.8 s (old 17.1 and 23.1); 38.7 s for bm_60 with nine maps running. Not run on the candidate: `run.py --check`,
`sim_test.py --edge`. The final test of the patched candidate was stopped by the user before it began.

## 2026-12-28 (night): the 18-point bug report

Branch `fix/bot-bug-report`. "Before" is the bot of c4d8357. One deterministic run per map; ± is the standard error of per-map differences.
Each reported bug first got a test on the real engine (`tests/test_bot_bugs.py`): 19 of its 22 tests fail on the old bot, all pass now.

**Fixed:** hovering at the end counts storms and zones; the choice of detour counts the cargo; going home avoids closed and dark hubs and waits
outside a zone; docked drones wait inside a zone; exact flight model (strong wind, walls, overlapping zones, tailwind reach); delivery
drain by place; radii 24.998 and 19.998; surge forecast (second surges, short warnings, shrinking storms); several blackouts per hub;
charging during an outage; look-ahead with cargo left aboard; weight filter before the 12-order cut; safer fallback; tighter work limit;
one CHARGE per pad, trip chargers first; a Heavy in small fleets.

**Found on the way, not in the report**
- After a recon scan the flight home was planned from the zone's centre, but the drone turns at sensor range, up to 150 units away.
- The plan "hover until the end" had no reserve, so a small error made drones turn away one move before the drop (bm_33, seed 214).
- A stranded drone now hovers beside a coming storm, or delivers what is in reach if it is lost anyway.
- A first version ranked ways home by time with 1 battery to spare and crashed 2 drones on ikat's maps. It now needs the normal reserve.
- Planning every flight home from the exact drop point is right but took 4x the CPU: shared points let results be reused. The exact
  point is used after scans, at the doorstep and in storms.

| Suite | Before | After | Change | Crashes | NFZ hits |
|---|---|---|---|---|---|
| Public round score | 661.3 | 664.4 | mean +6.5 ± 6.7 | 0 to 0 | 0 to 0 |
| bm_01-60 mean | 480.0 | 489.0 | +9.0 ± 3.5 | 3 to 0 | 21 to 2 |
| Seeds 200-223, 300-329 and 40 trial maps, mean | 528.3 | 529.1 | +0.8 ± 1.8 | 0 to 0 | 3 to 2 |
| ikat's 30 maps and the public 4, mean | 605.2 | 603.0 | -2.2 ± 3.3 | 0 to 0 | 1 to 1 |
| Seeds 0-131 mean / min | 562.0 / 447.8 | 565.9 / 448 | not paired | 0 to 0 | 12 to 4 |

- **Not seen while fixing:** seeds 300-329 and the trial maps. The others were used to find crash causes.
- **CPU** with 2-3 processes: bm_30 16 s, bm_53 11-16 s, bm_60 12 s, public 4-9 s. With 10 processes the worst map measures about 31 s.
- **The remaining zone hits** (traced on bm_56, seed 202 and hidden_013, not explained in depth): on the first two a drone was on its way to
  an order, where a hit is priced at 6.25 points; on hidden_013 it was flying home on a low battery.
- **Official check** (`run.py --check`): passes on all 104 maps in `scenarios/` and `benchmark_scenarios/`.
- **Not done:** recharge or relay legs in trips, two-waypoint detours, dropping undeliverable cargo, live estimate of the reward total, lower
  time price near the end, a guaranteed Scout. Earlier tests of the detour, total and time-price ideas showed no gain beyond noise.
