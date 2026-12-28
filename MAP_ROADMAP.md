# Competition map roadmap

The 40 slots cover three batches of local authoring. The public practice maps and separately maintained evaluation suites are outside this count. Scenario filenames use the IDs below with a `.json` extension.

| Batch | Slots | Difficulty progression |
| --- | --- | --- |
| 1 | 01–10 · Complete | Isolate a main decision on each map. Start with weather, endurance and dispatch, then test timing around hazards, relays, and physical infrastructure. |
| 2 | 11–20 · Complete | Overlap multiple timed hazards while testing fleet-wide recon allocation, payload packing, slack management, and reserve capacity. |
| 3 | 21–40 · Complete | Combine mechanics around shared resources and evolving information. Finish with adversarial timing and a capstone that changes its bottleneck between phases. |

## Batch 1

| Slot | ID | Map | Scenario and mechanics |
| --- | --- | --- | --- |
| 01 | `trial_01_the_perfect_storm` | The Perfect Storm | Crossing routes run between two drifting storms with staggered surge windows and shifting wind. |
| 02 | `trial_02_battery_nightmare` | Battery Nightmare | A single-pad saddle links two depots. Alternating out-and-back sorties put battery reserve and pad contention in tension. |
| 03 | `trial_03_cold_chain_crisis` | Cold Chain Crisis | Clinic waves pit rapid single drops against batched, fast-decaying cargo and strict SLA windows. |
| 04 | `trial_04_blackout_network` | Blackout Network | A triangle of depots loses power on a rotating schedule. Orders continue arriving at dark hubs. |
| 05 | `trial_05_the_forbidden_corridor` | The Forbidden Corridor | Staggered circles change which passages between two banks are safe. |
| 06 | `trial_06_remote_frontier` | Remote Frontier | One-way staging and turnarounds on a dogleg reach isolated outposts. |
| 07 | `trial_07_the_relay_puzzle` | The Relay Puzzle | A feeder groups cargo into a transfer hub from which Scout and Runner legs can split toward separate drops. |
| 08 | `trial_08_critical_priority` | Critical Priority | Critical, urgent, and standard waves compete across three depots. Rewards and slack complicate priority-only dispatch. |
| 09 | `trial_09_wind_maze` | Wind Maze | Reversing global wind changes the cost and timing of legs on different headings around an oblique hub layout. |
| 10 | `trial_10_infrastructure_collapse` | Infrastructure Collapse | Two functioning single-pad depots sit on one side of the service area. Alternate landing and charging opportunities are sparse. |

## Batch 2

| Slot | ID | Map | Scenario and mechanics |
| --- | --- | --- | --- |
| 11 | `trial_11_the_scouts_dilemma` | The Scout's Dilemma | Two narrow scans depart from opposite sides, each while visible Critical work and overlapping closures compete for the Scout. |
| 12 | `trial_12_weight_class` | Weight Class | Exact 4, 7.5, and 16 kg bundles compete with fractional overloads as freight lanes shift and a pad loses power. |
| 13 | `trial_13_the_slack_auction` | The Slack Auction | Long-slack premium freight survives into grace. Medical rushes, timed crossings, and staggered outages push dispatch into different windows. |
| 14 | `trial_14_counterflow` | Counterflow | Opposing loops link four pickup hubs. Four closures and dark junctions make the choice of next pickup consequential. |
| 15 | `trial_15_reserve_fleet` | Reserve Fleet | Scout-friendly opening work gives way to simultaneous Heavy-only waves at three depots as power shifts. |
| 16 | `trial_16_pad_auction` | Pad Auction | Mixed classes converge on one exchange pad. Percentage-based priority and short outages reward pacing arrivals. |
| 17 | `trial_17_last_mile_sort` | Last-Mile Sort | Dense two-branch drops rotate among three hubs. Packing, first-pickup decay, and detour geometry affect stop order. |
| 18 | `trial_18_staggered_shift` | Staggered Shift | Three depots peak in sequence. Staging a roaming reserve early avoids relocation through a newly closed or dark leg. |
| 19 | `trial_19_deadline_echo` | Deadline Echo | Later Critical waves expire first. Loaded expiry, freshness, and changing routes reward reassignment. |
| 20 | `trial_20_recon_dividend` | Recon Dividend | Two broad scan windows allow delayed hidden-order release. Surge and outage timing changes the best reveal tick. |

## Batch 3

| Slot | ID | Map | Scenario and mechanics |
| --- | --- | --- | --- |
| 21 | `trial_21_the_relay_clock` | The Relay Clock | Perishable same-tick relay, immutable first pickup, storm-window dispatch. |
| 22 | `trial_22_blind_crossing` | Blind Crossing | Surge-exposed recon crossing, short scan windows, leeward recovery. |
| 23 | `trial_23_the_second_hub` | The Second Hub | Recovery pad choice, reopened power, next-dispatch positioning. |
| 24 | `trial_24_rolling_reserve` | Rolling Reserve | Rotating five-hub outages, reserve staging, overlapping supply bursts. |
| 25 | `trial_25_fault_line` | Fault Line | Staggered closure windows, two crossing sides, contingency staging hub. |
| 26 | `trial_26_crossload` | Crossload | Simultaneous transfers at two exchanges, reciprocal feeder flows, exact Runner capacity. |
| 27 | `trial_27_margin_call` | Margin Call | Delayed wind forecast, storm surge, loaded diversion and recharge. |
| 28 | `trial_28_the_narrow_buffer` | The Narrow Buffer | Exact 4 kg bundle, airborne delivery costs, low-charge recovery margin. |
| 29 | `trial_29_after_the_surge` | After the Surge | Storm-peak reserve positioning, late Heavy wave, powered recovery. |
| 30 | `trial_30_two_returns` | Two Returns | Two returns from one drop, different restoration windows and charge margins. |
| 31 | `trial_31_signal_vs_supply` | Signal vs. Supply | Opposite-side recon and heavy freight, constrained alternative drafts. |
| 32 | `trial_32_edge_effect` | Edge Effect | Boundary stops, outwards wind drift and coordinate clamping. |
| 33 | `trial_33_close_of_business` | Close of Business | Late closure, short last-wave grace, powered recovery before cutoff. |
| 34 | `trial_34_bottleneck_swap` | Bottleneck Swap | Shared charging followed by a forced detour, changing bottlenecks. |
| 35 | `trial_35_relay_without_power` | Relay Without Power | Dark exchange, same-tick transfer, zero charging during blackout. |
| 36 | `trial_36_full_or_fresh` | Full or Fresh | Perishable Heavy batch, faster Scout sorties, loaded recharge. |
| 37 | `trial_37_the_missing_leg` | The Missing Leg | Multi-leg loaded charging, short power window, long-haul battery limit. |
| 38 | `trial_38_early_credit` | Early Credit | Early bonus versus launch pressure, later opposing dispatch peaks. |
| 39 | `trial_39_signal_chain` | Signal Chain | Cross-sourced hidden cargo, distinct scanners and carriers, overlapping signals. |
| 40 | `trial_40_last_lift` | Last Lift | Phase-shifting load limits, dark relay, late reconnaissance and tight approach windows. |

## Suite maintenance

All 40 scenario IDs are assigned. Keep the existing files as a stable competitive suite. Recheck structure, isolated recovery, and full simulator runs whenever a rule or map setting changes. In particular, retest the handoff maps after fleet-order changes, recon maps after sensor or scoring changes, and the closure maps after movement or NFZ changes.

Run the baseline checks and export Batch 3 replays from the repository root.

```bash
set -e
python3 run.py --bot bot.py --check --all
python3 sim_test.py bot.py 0
replays=$(mktemp -d)
for scenario in scenarios/trial_{21..40}_*.json; do
  python3 run.py --bot bot.py --scenario "$scenario" --no-snapshots \
    --save-replay "$replays/${scenario##*/}"
done
```

Compare scores only between runs using the same controller and engine revision. Keep the four public practice maps and the separately maintained evaluation suites outside the 40-map count. See the [complete report](MAP_DESIGN_REPORT.md#cross-batch-audit) for replay results, interaction probes, and the duplication audit.
