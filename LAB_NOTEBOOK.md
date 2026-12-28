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
