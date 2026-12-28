# Map progress

**20 of 40 planned competition maps complete.** The public practice maps and separately maintained evaluation suites are outside this count.

| Batch | Planned | Completed | Status |
| --- | ---: | ---: | --- |
| 1 | 10 | 10 | Validated |
| 2 | 10 | 10 | Validated |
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
| The Scout's Dilemma | [`trial_11_the_scouts_dilemma`](scenarios/trial_11_the_scouts_dilemma.json) | Narrow recon windows, passive sensor sweeps, split depots, overlapping hazards | None | Pass, 88/88 visible and 14/14 hidden routes |
| Weight Class | [`trial_12_weight_class`](scenarios/trial_12_weight_class.json) | Exact-capacity bundles, fractional overloads, surge-timed freight passages | None | Pass, 120/120 isolated routes |
| The Slack Auction | [`trial_13_the_slack_auction`](scenarios/trial_13_the_slack_auction.json) | Grace-period freight, strict medical windows, lane closures, power interruptions | None | Pass, 97/97 isolated routes |
| Counterflow | [`trial_14_counterflow`](scenarios/trial_14_counterflow.json) | Drop-to-pickup chaining, four timed NFZs, dark transfer hubs | None | Pass, 88/88 isolated routes and chained opening deliveries |
| Reserve Fleet | [`trial_15_reserve_fleet`](scenarios/trial_15_reserve_fleet.json) | Irreversible draft choice, late Heavy-only waves, staggered outages | None | Pass, 104/104 isolated routes and alternate draft |
| Pad Auction | [`trial_16_pad_auction`](scenarios/trial_16_pad_auction.json) | Single-pad arbitration, mixed classes, tie-breaking, rotating power constraints | None | Pass, 96/96 isolated routes and controlled pad arbitration |
| Last-Mile Sort | [`trial_17_last_mile_sort`](scenarios/trial_17_last_mile_sort.json) | Branching multi-stop loads, first-pickup decay, timed detours | None | Pass, 104/104 isolated routes and bundled delivery probe |
| Staggered Shift | [`trial_18_staggered_shift`](scenarios/trial_18_staggered_shift.json) | Successive pickup peaks, roaming reserve, blackout and detour timing | None | Pass, 112/112 isolated routes and advance staging probe |
| Deadline Echo | [`trial_19_deadline_echo`](scenarios/trial_19_deadline_echo.json) | Reverse expiry order, loaded-cargo expiration, freshness and grace | None | Pass, 108/108 isolated routes and in-flight expiry probe |
| Recon Dividend | [`trial_20_recon_dividend`](scenarios/trial_20_recon_dividend.json) | Deliberate reveal timing, relative deadlines, hazard and power interactions | None | Pass, 91/91 visible and 16/16 hidden routes |

Each pass includes structure and reference checks, both loader entry points, default-fleet initialization, a 240-tick idle run, the official baseline check, and loading a 240-frame baseline replay in Viewer v2. The 30 hidden orders each passed isolated route checks at two actual reveal times. See the [Batch 2 results](MAP_DESIGN_REPORT.md#batch-2-validation-and-results) and the [Batch 3 handoff](MAP_ROADMAP.md#batch-3-handoff).
