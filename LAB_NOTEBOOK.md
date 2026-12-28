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
