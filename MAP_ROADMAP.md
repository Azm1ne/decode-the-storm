# Competition map roadmap

The 40 slots cover three batches of local authoring. The public practice maps and separately maintained evaluation suites are outside this count. Scenario filenames use the IDs below with a `.json` extension.

| Batch | Slots | Difficulty progression |
| --- | --- | --- |
| 1 | 01–10 · Complete | Isolate a main decision on each map. Start with weather, endurance and dispatch, then test timing around hazards, relays, and physical infrastructure. |
| 2 | 11–20 · Complete | Overlap multiple timed hazards while testing fleet-wide recon allocation, payload packing, slack management, and reserve capacity. |
| 3 | 21–40 · Pending | Combine mechanics around shared resources and evolving information. Finish with adversarial timing and a capstone that changes its bottleneck between phases. |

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

## Batch 3 reservations

| Slot | Reserved ID | Map | Scenario and mechanics |
| --- | --- | --- | --- |
| 21 | `trial_21_the_relay_clock` | The Relay Clock | Perishable cargo passes through one exchange with a tight deadline. Draft order and first-pickup decay affect the handoff value. |
| 22 | `trial_22_blind_crossing` | Blind Crossing | A passing storm makes a short recon detour expensive at exactly the time a safer approach approaches expiration. |
| 23 | `trial_23_the_second_hub` | The Second Hub | Low-cost local charging competes with transfer to a distant hub serving the next wave. A blackout changes the preferred end hub. |
| 24 | `trial_24_rolling_reserve` | Rolling Reserve | Recovery pads can be used in either direction, but planned outages and urgent launches make full-fleet repositioning risky. |
| 25 | `trial_25_fault_line` | Fault Line | An opening NFZ and a moving storm make opposite sides of a split attractive at different times. Compare staged with immediate departures. |
| 26 | `trial_26_crossload` | Crossload | Two feeders exchange light parcels between two powered hubs. A dedicated last-mile fleet must decide which cargo to collect in each pass. |
| 27 | `trial_27_margin_call` | Margin Call | A wind reversal and surge warning act on flights already committed. An intermediate hub allows a diversion and costly retiming. |
| 28 | `trial_28_the_narrow_buffer` | The Narrow Buffer | Several small orders fit together exactly, but repeated hover and delivery costs make opportunistic batching a battery risk. |
| 29 | `trial_29_after_the_surge` | After the Surge | A late recovery wave is best served by charging and repositioning during a storm peak earlier in the run. |
| 30 | `trial_30_two_returns` | Two Returns | Each delivery has two viable recovery hubs. Return timing changes pickup value, blackout exposure, and one-way energy. |
| 31 | `trial_31_signal_vs_supply` | Signal vs. Supply | A large hidden workload sits opposite a visible Heavy-only workload. Scout allocation trades against draft credits and pickup distance. |
| 32 | `trial_32_edge_effect` | Edge Effect | Revisits to boundary stops coincide with a crosswind shift. Movement clamping and short drop-radius approaches change the best path. |
| 33 | `trial_33_close_of_business` | Close of Business | A late timed route closure leaves one open exit. Controllers weigh grace deliveries against final-tick recovery. |
| 34 | `trial_34_bottleneck_swap` | Bottleneck Swap | Independent supply streams first share charging capacity, then share an NFZ detour. Launch order must adapt across waves. |
| 35 | `trial_35_relay_without_power` | Relay Without Power | A dark exchange remains usable for loading, unloading, and docking. Feeder and receiver need enough energy to leave it. |
| 36 | `trial_36_full_or_fresh` | Full or Fresh | A remote clinic trades Heavy batching against faster single loads. Tailwinds and shared pads make the choice phase-dependent. |
| 37 | `trial_37_the_missing_leg` | The Missing Leg | An optional third charging stop is only useful during narrow power windows. A forecast change can force a staged route to be shortened. |
| 38 | `trial_38_early_credit` | Early Credit | An early-bonus race across opposite depots tempts repeated high-drain departures that leave the fleet poorly placed for midgame. |
| 39 | `trial_39_signal_chain` | Signal Chain | Two active recon sectors reveal orders sourced from each other's side. Team scheduling must separate scan, pickup, and delivery roles. |
| 40 | `trial_40_last_lift` | Last Lift | Three phases shift the binding constraint from draft mix to contested power to wind/NFZ timing. An optional relay and recon stream reward specialization. |

## Batch 3 handoff

1. When Batch 3 begins, use the reserved IDs 21–40 above. Compare their planned decisions with the completed [Batch 2 designs](MAP_DESIGN_REPORT.md#batch-2-designs) before choosing geography or schedules. Emphasize interactions that change across phases, especially relays with freshness or outages, forecast surprises after departure, and recon coupled to fleet staging.
2. Create scenario JSON files under `scenarios/` using the current schema, a legal default fleet, and consistent IDs, references, and windows. Recheck the guide versus engine notes if a teammate has landed simulator changes.
3. Verify structure, default initialization, and an isolated on-time route with safe recovery for every order. For hidden cargo, test actual reveal near both ends of a window and a complete scan-to-delivery run. For combined mechanics, script a fleet-level probe that exercises the interaction.
4. Compare the stock controller with an alternate draft or focused ablation. Record on-time and late deliveries, crashes, NFZ violations, invalid actions, and tactical evidence. Use a demonstrated feasible route to distinguish a difficult objective from a configuration mistake.
5. Run both commands for each new Batch 3 file from the repository root.

   ```bash
   set -e
   for scenario in scenarios/trial_{21..40}_*.json; do
     python3 run.py --bot bot.py --scenario "$scenario" --check
     python3 run.py --bot bot.py --scenario "$scenario" --no-snapshots \
       --save-replay "/tmp/${scenario##*/}"
   done
   ```

6. Inspect replays in Viewer v2 and run `python3 sim_test.py bot.py 0` for regression coverage. Update [MAP_PROGRESS.md](MAP_PROGRESS.md) and [MAP_DESIGN_REPORT.md](MAP_DESIGN_REPORT.md) with results and any revised mechanics classifications.
