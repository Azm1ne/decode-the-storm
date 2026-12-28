# Competition map roadmap

The 40 slots cover three batches of local authoring. The four existing public practice maps are outside this count. Scenario filenames use the reserved IDs below with a `.json` extension.

| Batch | Slots | Difficulty progression |
| --- | --- | --- |
| 1 | 01–10 | Isolate a main decision on each map. Start with weather, endurance and dispatch, then test timing around hazards, relays, and physical infrastructure. |
| 2 | 11–20 | Advance from an individual drone's route to fleet-wide scheduling. Favor recon allocation, payload packing, slack management, and reserve capacity. |
| 3 | 21–40 | Combine mechanics around shared resources and evolving information. Finish with adversarial timing and a capstone that changes its bottleneck between phases. |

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

## Batch 2 reservations

| Slot | Reserved ID | Map | Scenario and mechanics |
| --- | --- | --- | --- |
| 11 | `trial_11_the_scouts_dilemma` | The Scout's Dilemma | An early short recon window competes with visible deliveries. A second sector is cheap to scan from a different starting hub. |
| 12 | `trial_12_weight_class` | Weight Class | Threshold weights around 4 and 7.5 kg make class choice and packing affect the value of each loading tick. |
| 13 | `trial_13_the_slack_auction` | The Slack Auction | A block of long-slack jobs offers substantial grace-window value. Short-slack waves force choices about which jobs to defer. |
| 14 | `trial_14_counterflow` | Counterflow | Trips in opposite directions can end near the next pickup. Pair drops with subsequent pickups to reduce empty travel. |
| 15 | `trial_15_reserve_fleet` | Reserve Fleet | An early low-weight workload and later Heavy-only wave give initial fleet composition a delayed cost. |
| 16 | `trial_16_pad_auction` | Pad Auction | One pad receives low-percentage requests from mixed classes. Controllers must pace requests and compare absolute energy with queue priority. |
| 17 | `trial_17_last_mile_sort` | Last-Mile Sort | High-density stops have branching drop order choices, making payload shed and shared flight distance matter. |
| 18 | `trial_18_staggered_shift` | Staggered Shift | Three local routes peak in succession. A roaming reserve competes with dedicated hub staffing. |
| 19 | `trial_19_deadline_echo` | Deadline Echo | Two waves expire in opposite order from their spawn order. Check whether fallback routes remain safe when loaded jobs expire. |
| 20 | `trial_20_recon_dividend` | Recon Dividend | Early vs. late scanning changes relative hidden-order windows and their overlap with visible work. Scan timing is a resource allocation choice. |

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

## Batch 2 handoff

1. Audit the current loader, engine, and guide against the comparison in [MAP_DESIGN_REPORT.md](MAP_DESIGN_REPORT.md). Keep slots 11–20 in order and use the reserved IDs above.
2. Add ten JSON files directly under `scenarios/`. Use the existing keys, assign a legal default fleet, and keep all IDs, references, and time windows consistent. Start from each reserved decision and work backward to schedules and geography that make it matter. Keep slots 21–40 as roadmap entries.
3. Check the structure and run isolated, on-time route-and-recovery probes for each order class and route family. Verify the focal mechanic in actual simulation, for example a recon event with hidden orders revealed or a pad request losing arbitration. Revise map data when feasible tactics fail.
4. Compare baseline outcomes with a targeted alternative policy or a local copy with the focal pressure relaxed. Record on-time and late deliveries, score, safety events, and the tactical evidence. A score alone cannot establish difficulty.
5. From the repository root, run both commands for each Batch 2 file. Keep the default `bot.py` as the baseline for comparisons with Batch 1.

   ```bash
   set -e
   for scenario in scenarios/trial_{11,12,13,14,15,16,17,18,19,20}_*.json; do
     python3 run.py --bot bot.py --scenario "$scenario" --check
     python3 run.py --bot bot.py --scenario "$scenario" --no-snapshots \
       --save-replay "/tmp/${scenario##*/}"
   done
   ```

6. Inspect replays in Viewer v2 with Compare Runs. Update [MAP_PROGRESS.md](MAP_PROGRESS.md) and [MAP_DESIGN_REPORT.md](MAP_DESIGN_REPORT.md) with the IDs, results, and any revised mechanic classifications.
