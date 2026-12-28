# Map progress

**10 of 40 planned competition maps complete.** The four public practice maps are outside this count.

| Batch | Planned | Completed | Status |
| --- | ---: | ---: | --- |
| 1 | 10 | 10 | Validated |
| 2 | 10 | 0 | Pending |
| 3 | 20 | 0 | Pending |

| Map | ID and scenario file | Implemented mechanics used | Missing mechanics required | Validation |
| --- | --- | --- | --- | --- |
| The Perfect Storm | [`trial_01_the_perfect_storm`](scenarios/trial_01_the_perfect_storm.json) | Staggered storm surges, drift, forecast wind, storm drain and speed, staged charging | None | Pass, 88/88 isolated routes |
| Battery Nightmare | [`trial_02_battery_nightmare`](scenarios/trial_02_battery_nightmare.json) | Single-pad contention, lowest-battery arbitration, optional one-way recovery | None | Pass, 88/88 isolated routes |
| Cold Chain Crisis | [`trial_03_cold_chain_crisis`](scenarios/trial_03_cold_chain_crisis.json) | First-pickup decay, strict deadlines, expiry, payload and batching | None | Pass, 104/104 isolated routes |
| Blackout Network | [`trial_04_blackout_network`](scenarios/trial_04_blackout_network.json) | Rotating outages, pad allocation, offline loading and docking | None | Pass, 96/96 isolated routes |
| The Forbidden Corridor | [`trial_05_the_forbidden_corridor`](scenarios/trial_05_the_forbidden_corridor.json) | Timed circular NFZs, warnings, segment penalties, detours | None | Pass, 96/96 isolated routes |
| Remote Frontier | [`trial_06_remote_frontier`](scenarios/trial_06_remote_frontier.json) | Loaded recharge stops, heavy-payload range, forward recovery | None | Pass, 70/70 isolated routes |
| The Relay Puzzle | [`trial_07_the_relay_puzzle`](scenarios/trial_07_the_relay_puzzle.json) | Ordered hub unload and reload, feeder batching, last-mile split | None | Pass, 77/77 isolated routes and opening three-order relay |
| Critical Priority | [`trial_08_critical_priority`](scenarios/trial_08_critical_priority.json) | Priority weights, different base rewards, freshness-independent SLA and grace value, class thresholds | None | Pass, 96/96 isolated routes |
| Wind Maze | [`trial_09_wind_maze`](scenarios/trial_09_wind_maze.json) | Global wind schedule, 20-tick forecast, heading-dependent drift | None | Pass, 98/98 isolated routes |
| Infrastructure Collapse | [`trial_10_infrastructure_collapse`](scenarios/trial_10_infrastructure_collapse.json) | Sparse fixed hub topology, single-pad recovery, cargo and fleet trade-offs | None | Pass, 88/88 isolated routes |

Each pass includes structure and reference checks, both loader entry points, default-fleet initialization, a 240-tick idle run, the official baseline check, and loading a 240-frame baseline replay in Viewer v2. See the results and scope of the isolated route tests in the [design report](MAP_DESIGN_REPORT.md). Pick up Batch 2 from the [roadmap handoff](MAP_ROADMAP.md#batch-2-handoff).
