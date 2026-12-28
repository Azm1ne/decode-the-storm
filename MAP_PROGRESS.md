# Map progress

**40 of 40 planned competition maps complete.** The public practice maps and separately maintained evaluation suites are outside this count.

| Batch | Planned | Completed | Status |
| --- | ---: | ---: | --- |
| 1 | 10 | 10 | Validated |
| 2 | 10 | 10 | Validated |
| 3 | 20 | 20 | Validated |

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
| The Relay Clock | [`trial_21_the_relay_clock`](scenarios/trial_21_the_relay_clock.json) | Perishable same-tick relay, immutable first pickup, storm-window dispatch | None | Pass, 99/99 isolated routes and three on-time relayed drops |
| Blind Crossing | [`trial_22_blind_crossing`](scenarios/trial_22_blind_crossing.json) | Surge-exposed recon crossing, short scan windows, leeward recovery | None | Pass, 96/96 visible and 14/14 hidden routes and energy comparison for opposite scan approaches |
| The Second Hub | [`trial_23_the_second_hub`](scenarios/trial_23_the_second_hub.json) | Recovery pad choice, reopened power, next-dispatch positioning | None | Pass, 99/99 isolated routes and two recovery paths from the same drop |
| Rolling Reserve | [`trial_24_rolling_reserve`](scenarios/trial_24_rolling_reserve.json) | Rotating five-hub outages, reserve staging, overlapping supply bursts | None | Pass, 104/104 isolated routes and three simultaneous dark hubs |
| Fault Line | [`trial_25_fault_line`](scenarios/trial_25_fault_line.json) | Staggered closure windows, two crossing sides, contingency staging hub | None | Pass, 104/104 isolated routes and timed safe detours on both sides |
| Crossload | [`trial_26_crossload`](scenarios/trial_26_crossload.json) | Simultaneous transfers at two exchanges, reciprocal feeder flows, exact Runner capacity | None | Pass, 100/100 isolated routes and four on-time relay drops |
| Margin Call | [`trial_27_margin_call`](scenarios/trial_27_margin_call.json) | Delayed wind forecast, storm surge, loaded diversion and recharge | None | Pass, 99/99 isolated routes and staged long-haul delivery |
| The Narrow Buffer | [`trial_28_the_narrow_buffer`](scenarios/trial_28_the_narrow_buffer.json) | Exact 4 kg bundle, airborne delivery costs, low-charge recovery margin | None | Pass, 100/100 isolated routes and three- versus four-stop reserve test |
| After the Surge | [`trial_29_after_the_surge`](scenarios/trial_29_after_the_surge.json) | Storm-peak reserve positioning, late Heavy wave, powered recovery | None | Pass, 112/112 isolated routes and staging versus release-time departure |
| Two Returns | [`trial_30_two_returns`](scenarios/trial_30_two_returns.json) | Two returns from one drop, different restoration windows and charge margins | None | Pass, 107/107 isolated routes and same-drop battery and power comparison |
| Signal vs. Supply | [`trial_31_signal_vs_supply`](scenarios/trial_31_signal_vs_supply.json) | Opposite-side recon and heavy freight, constrained alternative drafts | None | Pass, 104/104 visible and 20/20 hidden routes and alternate fleet and hidden-delivery comparison |
| Edge Effect | [`trial_32_edge_effect`](scenarios/trial_32_edge_effect.json) | Boundary stops, outwards wind drift and coordinate clamping | None | Pass, 116/116 isolated routes and exact arena-edge clamp |
| Close of Business | [`trial_33_close_of_business`](scenarios/trial_33_close_of_business.json) | Late closure, short last-wave grace, powered recovery before cutoff | None | Pass, 104/104 isolated routes and tick-226 delivery and tick-230 recovery |
| Bottleneck Swap | [`trial_34_bottleneck_swap`](scenarios/trial_34_bottleneck_swap.json) | Shared charging followed by a forced detour, changing bottlenecks | None | Pass, 112/112 isolated routes and power concentration and increased waypoint count |
| Relay Without Power | [`trial_35_relay_without_power`](scenarios/trial_35_relay_without_power.json) | Dark exchange, same-tick transfer, zero charging during blackout | None | Pass, 99/99 isolated routes and two on-time drops after dark transfer |
| Full or Fresh | [`trial_36_full_or_fresh`](scenarios/trial_36_full_or_fresh.json) | Perishable Heavy batch, faster Scout sorties, loaded recharge | None | Pass, 99/99 isolated routes and staged batch versus separate delivery freshness |
| The Missing Leg | [`trial_37_the_missing_leg`](scenarios/trial_37_the_missing_leg.json) | Multi-leg loaded charging, short power window, long-haul battery limit | None | Pass, 99/99 isolated routes and two staged recharge stops before delivery |
| Early Credit | [`trial_38_early_credit`](scenarios/trial_38_early_credit.json) | Early bonus versus launch pressure, later opposing dispatch peaks | None | Pass, 128/128 isolated routes and matched on-time deliveries with different early credit |
| Signal Chain | [`trial_39_signal_chain`](scenarios/trial_39_signal_chain.json) | Cross-sourced hidden cargo, distinct scanners and carriers, overlapping signals | None | Pass, 104/104 visible and 16/16 hidden routes and two simultaneous on-time hidden deliveries |
| Last Lift | [`trial_40_last_lift`](scenarios/trial_40_last_lift.json) | Phase-shifting load limits, dark relay, late reconnaissance and tight approach windows | None | Pass, 139/139 visible and 12/12 hidden routes and dark relay, dual recon and complete receiver recovery |

Each pass includes structure and reference checks, both loader entry points, default-fleet initialization, a 240-tick idle run, the official baseline check, and loading a 240-frame baseline replay in Viewer v2. All 92 hidden orders across Batches 2 and 3 passed isolated route checks at two actual reveal times. See the [Batch 3 results](MAP_DESIGN_REPORT.md#batch-3-validation-and-results), [cross-batch audit](MAP_DESIGN_REPORT.md#cross-batch-audit), and [suite maintenance](MAP_ROADMAP.md#suite-maintenance).
