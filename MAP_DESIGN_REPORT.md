# Competition map design report

The completed authored suite contains 40 maps and 4,125 orders. The official baseline checks passed on all 40 and the four public practice maps. This report records the progression from isolated hazards to fleet scheduling and interacting constraints.

## Batch 1 summary

Batch 1 adds ten 240-tick scenarios. The ten use only existing map fields and engine behavior. Across 901 orders, each order had an independently demonstrated on-time delivery and safe recovery. The existing controller completed all ten maps with zero crashes, NFZ hits, and invalid actions, and scored from 437.79 to 698.91.

## Map architecture and constraints

`run.py` loads a JSON object from a scenario ID or an explicit path. The filename stem and root `id` match. `SimulationEngine` constructs the world, the drone data, and the order pools. There is no dedicated map schema or scenario validator. The existing validators cover drafts and tick actions. The loader accepts some values by coercion or default, so map authoring needs explicit type, range, uniqueness, and reference checks. [Runner](run.py), [engine](skyfleet/engine.py), [validators](skyfleet/validator.py).

| Object | Format used by Batch 1 and supported extensions |
| --- | --- |
| Scenario | `id`, `name`, `biome`, `description`, `seed`, `max_ticks`, `fleet_budget`, `max_fleet_size`, and the arrays below. The engine requires `id` and `hubs` at the root, and reads the other fields when present. Batch 1 follows the explicit public-map convention with 240 ticks, a fleet cap of 14, and viewer-supported biomes. |
| Hubs and fleet | `hubs[]` uses `id`, `name`, `x`, `y`, `charge_pads`. `default_fleet[]` uses `drone_class`, `home_hub`. Every fleet is nonempty and within its quoted budget. Scouts, Runners, and Heavies cost 80, 110, and 150 and carry up to 4, 7.5, and 16 kg, respectively. |
| Visible orders | `orders[]` uses `id`, `x`, `y`, `hub_id`, `origin_hub_id`, `weight`, `priority`, `spawn_tick`, `deadline_tick`, `expire_tick`, `base_reward`, `perishable`, and `decay_rate`. The origin and pickup references agree at creation. Spawn precedes deadline and expiry. Any grace time after tick 239 has no effect on the run. |
| Weather | `wind_schedule[]` uses `tick`, `vx`, `vy`. Supply a nonempty schedule beginning at tick 0 with distinct ascending ticks. `storms[]` uses `id`, `x`, `y`, `vx`, `vy`, `radius`, and optional `surges[]` with `warn_tick`, `start_tick`, `end_tick`, `surge_radius`. |
| Closures | `no_fly_zones[]` uses `id`, `x`, `y`, `radius`, `warn_tick`, `start_tick`, `end_tick`. `hub_blackouts[]` uses a valid `hub_id` in place of coordinates and radius. Warnings lead NFZ and blackout starts by 15 ticks and storm surges by 10 ticks. Active windows include both endpoints. Batch 1 keeps the entire docking and delivery radius clear of NFZs. |
| Recon and hidden orders | `recon_zones[]` uses `id`, `x`, `y`, `radius`, `active_tick`, `expire_tick`. `hidden_orders[]` substitutes `recon_zone_id`, `rel_deadline`, and `rel_expire` for the absolute spawn, deadline, and expiry fields. Both arrays are empty in Batch 1. The public maps and the Batch 2 reservations provide recon cases. |

Coordinates are finite and inclusive from 0 through 1,000 on each axis. Actions use a 25-unit docking radius and a 20-unit delivery radius. Batch 1 uses distinct local object IDs, legal priority values, positive pad counts and cargo weights, and finite numeric values. Legacy `drones` entries are read by the engine and unused in these fixtures. [Public example](scenarios/pub_04_frontier_relay.json), [constructor](skyfleet/engine.py#L48), [class specs and physics constants](skyfleet/helpers.py).

The constructor defaults to seed 42, 240 ticks, a 1,000-credit budget, and a 14-drone cap when absent. A missing wind schedule defaults to still air. An explicit empty schedule fails during initialization. When both order hub fields are absent, the engine chooses the nearest hub. The shipped maps use explicit origin and pickup references so nearby hubs can serve as recovery options without redirecting pickup. [Constructor](skyfleet/engine.py#L48).

## Guide versus implementation

The guide is the competition reference. The table describes what can execute locally in engine 2.1.0. No guide mechanic needed by the ten scenarios is blocked on implementation. [Official final-round guide](Decode_the_Storm_Final_Round_Guide.pdf), [repository rules](docs/RULES_AND_SCORING.md), [controller API](docs/API_REFERENCE.md).

| Mechanic | Classification | Guide expectation and code behavior |
| --- | --- | --- |
| Map bounds, tick loop and draft | Implemented | Guide §§2, 4, 7. A run uses ordered validation, per-drone execution, pad arbitration, recording, and environment advance. Custom draft IDs encode insertion order and honor cost, maximum fleet size, and valid starting hubs. Batch 1 sets the competition's 14-drone cap. |
| Action validation, priorities, and payload | Implemented | Guide §§3 and 7. Six actions, one per drone, hub and delivery ranges, payload enforcement across batches, and 1×/2×/4× priorities. The public runner requires plain lists for both draft and action responses, and treats a non-list controller response as a runtime failure. Malformed entries within a list can instead count as invalid actions. |
| Wind and storms | Implemented | Guide §§3 and 5. Wind is global, forecast 20 ticks ahead, and adds 0.35× drift to movement. Storms drift with 0.15× wind coupling, expand and contract on a five-tick ramp, and are forecast via surge warnings. Starting inside a storm applies 0.55× speed and segment contact applies 2.4× move drain. |
| NFZ timing and penalties | Partially implemented as worded in the guide | Guide §§3 and 5 describe entering as slowing the drone. The warning, activation, segment intersection, +6 drain, and safety counter all execute. A drone that starts outside crosses at its current speed on the entry tick. The 0.5× speed multiplier applies to subsequent moves that start inside an active circle. Movement charges for the first intersected active zone per tick. |
| Charging contention and outages | Implemented | Guide §§3–5. Powered pads grant up to 9 battery per tick, lowest battery percentage first with ID tie-breaks. Warnings precede outages. A dark hub still allows cargo actions and zero-drain docking. |
| Battery drain and stranded drones | Implemented | Guide §§5 and 7. Move cost includes base, moved distance and carried weight, with hazard modifiers. Battery is checked before a landing or airborne delivery is treated as safe. Insufficient energy causes permanent loss and failed cargo. Exact zero can survive while docked. |
| Spawn, SLA, grace, expiry, and freshness | Implemented | Guide §§3, 5 and 10. Orders become available at spawn and expire immediately after the inclusive expiry tick, including while aboard. Grace deliveries earn half adjusted value and zero SLA. Freshness decays from first pickup to a 35% floor, including time spent at a relay hub. |
| Relay and fleet order | Implemented | Guide §4. `UNLOAD` makes cargo available at the receiving hub. A later drone in execution order can load it in the same tick. Original hub and first-pickup time persist. A relay is a controller choice using actions and geometry. |
| Passive recon and hidden scoring | Implemented | Guide §§3 and 5. Recon metadata is available in initial configuration and zones can be scanned during their active windows. Sensor range to the center drives scans and the zone's radius is visual. Revealed orders get relative deadlines and expirations. Unrevealed orders count in the score denominator once the zone activates. The existing public maps exercise this feature. |
| Scenario score | Implemented with a guide wording ambiguity | Guide §10. The engine computes delivery value, SLA, coverage-adjusted energy efficiency, safety, and early bonus. Efficiency points asymptotically approach 175. The guide also says a crash only zeroes that map, but its safety breakdown charges 20% of the safety component per drone crash. Local execution follows the safety breakdown. |
| Evaluation and composite | Partially implemented in local tooling | Guide §§8–10. The local runner performs draft, timing, source, and determinism checks and aggregates a map set as 70% average plus 30% worst. A library function computes private, public, and video weights. The CLI does not assemble the official leaderboard, its hidden map set, video results, eligibility, or tie-breaks. |
| Viewer and replay comparison | Implemented | Guide §12. The runner exports replay frames and events. Viewer v2 loads runs, renders relevant world state, and can compare two replays. |
| Spatial wind, hub destruction, required transfer chains, refrigeration or terrain collisions | Unspecified or unclear | The guide supplies no map rules for these concepts. The engine has global wind, static hubs with timed charging outages, voluntary hub relays, simple first-load decay, and visual biomes. Batch 1 uses those supported behaviors. |

There are no wholly unimplemented guide mechanics needed for Batch 1. The two partial items above affect interpretation or tooling. The NFZ fixtures test safe navigation and implemented penalties. Official evaluation concerns can be checked against the organizer's judging copy when available. [NFZ, charge and relay execution](skyfleet/engine.py#L721), [scoring and aggregation](skyfleet/scoring.py), [runner checks](run.py#L453), [Viewer v2](viewer/index.html).

## Designs and evidence

| Map | Strategic decision and evidence |
| --- | --- |
| 01 · The Perfect Storm | Two storm tracks cross the estuary at different times. Select a side, defer a crossing, charge at an intermediate hub, or serve local work during a surge. Baseline moves included 27 storm intersections during surges by replay geometry. Removing the storms while keeping wind changed the baseline from 45 to 50 on-time deliveries and from 605.49 to 697.18 points. |
| 02 · Battery Nightmare | Cross-flows from the two end depots can recover at the central Saddle Pad. A Scout dispatched at 70% charge delivered O001 at tick 14 and docked at H2 with 11.37 battery. Turning back to H1 from the same drop ran out of charge at tick 24. The baseline recorded 91 waiting-pad drone-ticks. Three pads per hub increased on-time deliveries from 43 to 48 with the same total delivery count. |
| 03 · Cold Chain Crisis | Overlapping narrow windows make first-pickup time and load size material. At the same delivery tick 10, O001 retained 51.0% freshness when picked up at tick 0 and 75.5% when picked up at tick 5. A separate loaded wait expired the order and cleared the payload at tick 21. The baseline's 71 delivered perishables averaged 69.2% freshness. |
| 04 · Blackout Network | Five outages rotate through three depots, with overlapping two-hub outages and an online alternative throughout. Baseline replay contains five outage and five restoration events and 260 no-power drone-ticks. A probe loaded and rested at a dark hub, gained zero battery during the outage, then charged on restoration tick 82. With outages removed, on-time deliveries rose from 53 to 68. |
| 05 · The Forbidden Corridor | One central circle splits the banks and timed north and south circles alter passage choices. The straight O035 route hit an active zone. A Runner via `(320, 643)` and `(655, 643)` delivered at tick 106 with zero hits. Removing the zones increased the score from 689.55 to 744.89, even though the change in on-time count was 55 to 54. Timing and efficiency also affect the score. |
| 06 · Remote Frontier | Heavy deliveries originate west of two staging hubs. A full Heavy on O001 crashed at tick 42 in a direct-flight probe. With a loaded recharge at H3, the Heavy delivered at tick 66 and returned to H3 with 68.33 battery by tick 80. Nine independent successful witnesses used a loaded recharge stop. |
| 07 · The Relay Puzzle | A Heavy can carry the opening 14.4 kg bundle to H2 for two Scouts and a Runner to split across three drops. They transferred on tick 17 and delivered on ticks 25, 24, and 27, with all three recovered by tick 37. Reversing the draft order produced three rejected same-tick loads. The same four-drone draft with direct dispatch also made the opening deadlines but used 267.37 battery through recovery, compared with 174.59 via relay. The baseline controller emits no unload actions, so the dedicated probe supplies the relay evidence. |
| 08 · Critical Priority | Mixed base prices, pickup depots, weights, and slack reward more than a sort by label. At H2, urgent O004 is worth 388 on time versus critical O003's 340 before timing bonuses, but O004 requires a larger drone. The baseline delivered 41 Critical, 20 Urgent and 13 Standard orders, and 21 deliveries earned only grace-window credit. |
| 09 · Wind Maze | Eight global wind phases favor different headings and change the recovery leg as the next shift approaches. Still air improved the baseline from 47 to 50 on-time deliveries and from 669.81 to 713.41 points. The map uses shifting global wind. |
| 10 · Infrastructure Collapse | Only two west-side hubs remain, each with one pad. Eastbound departures require a viable return to one of those hubs and both routes compete for the same recovery capacity. The baseline waited 49 drone-ticks for pads. With three pads per surviving hub, deliveries rose from 55 to 57 and on-time deliveries from 49 to 53. |

The tests distinguish charger competition (02), interrupted charging (04), a distant staging chain (06), and sparse fixed infrastructure (10). Maps 01, 05, and 09 target separate aspects of path selection. Maps 03, 07, and 08 emphasize freshness, cargo ownership, and dispatch value, respectively.

## Validation and baseline results

The structure check rejected duplicate JSON keys and validated expected object keys and types, finite coordinates, ID uniqueness within each scenario, matching filename and scenario IDs, valid fleet budgets, all references, and consistent timing. Hub layouts differ across all 14 files. Both loader identifiers resolved to each file. Default fleets initialized and completed a 240-tick idle run with no errors, while all orders activated and expired on schedule.

Each independent route probe started one eligible, fully charged drone at the origin with the actual map weather and hazards. It loaded and delivered through normal actions on or before the deadline, then reached a powered dock by tick 239 with at least five battery units. A probe could use detours, wait before pickup or at a dock, or charge with cargo aboard. These probes establish individual feasibility, while shared deadlines, fleet budgets, and pad conflicts create the competitive workload.

The stock `bot.py` ran through the official CLI checks. Each scenario passed draft validation, the local timing limits, and twice-run determinism for scores, frames, and events. All four public scenarios also passed. The runner emitted ten 240-frame replay files, and Viewer v2 loaded each in headless Chrome. `sim_test.py bot.py 0` also ran all 14 scenarios without an exception. Its summary labels scenarios after the four public files as synthetic even when the synthetic generator is disabled.

| Map | Structure, load, default init, CLI, replay | Safe isolated routes | Baseline deliveries | On time | Late | Score |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 01 · The Perfect Storm | Pass | 88/88 | 49/88 | 45 | 4 | 605.49 |
| 02 · Battery Nightmare | Pass | 88/88 | 50/88 | 43 | 7 | 592.44 |
| 03 · Cold Chain Crisis | Pass | 104/104 | 84/104 | 72 | 12 | 603.76 |
| 04 · Blackout Network | Pass | 96/96 | 57/96 | 53 | 4 | 698.91 |
| 05 · The Forbidden Corridor | Pass | 96/96 | 57/96 | 55 | 2 | 689.55 |
| 06 · Remote Frontier | Pass | 70/70 | 34/70 | 34 | 0 | 566.79 |
| 07 · The Relay Puzzle | Pass | 77/77 | 36/77 | 36 | 0 | 437.79 |
| 08 · Critical Priority | Pass | 96/96 | 74/96 | 53 | 21 | 657.38 |
| 09 · Wind Maze | Pass | 98/98 | 60/98 | 47 | 13 | 669.81 |
| 10 · Infrastructure Collapse | Pass | 88/88 | 55/88 | 49 | 6 | 663.45 |

Every baseline row recorded **0 crashes, 0 NFZ violations, and 0 invalid actions**. Worst new-map timing in the official checks was 3.96 s total decision CPU and 86 ms single-tick wall time. Counterfactuals above were one-map scratch copies run with the same controller. All shipped JSON files contain the tested competitive settings.

The table uses the controller at `b0f844c`. Integration checks with the controller at `cff0b88` passed on all ten maps with zero crashes, NFZ violations, and invalid actions. Delivery counts matched the table, and the Blackout Network score changed from 698.91 to 698.75 due to its energy-efficiency component.

From the repository root, run the current controller's automated checks and export fresh replays. To reproduce the original table on a Git checkout, export `bot.py` from `b0f844c` with `git show b0f844c:bot.py` and pass that file to `run.py --bot`.

```bash
set -e
replays=$(mktemp -d)
for scenario in scenarios/trial_{01..10}_*.json; do
  python3 run.py --bot bot.py --scenario "$scenario" --check
  python3 run.py --bot bot.py --scenario "$scenario" --no-snapshots \
    --save-replay "$replays/${scenario##*/}"
done
python3 sim_test.py bot.py 0
```

The official check covers all files selected by the command. `--check --all` selects the four public files and all authored maps. Use a specific `--scenario` ID when comparing a result against the original public set.

## Batch 1 limits and future-ready specifications

- Batch 1 used one baseline, targeted alternate policies, and one-variable counterfactuals. Batch 2 adds a second fleet composition across every new map and direct tests of recon timing and pad queues. Full-fleet optimal scores and independent playtesting remain unverified.
- Recon is implemented and exercised by the public replays. Slots 11 and 20 now test active windows, hub placement, scan-and-recovery approaches, and relative hidden-order windows. See the Batch 2 results below.
- Slots 21 and 35 exercise different relay constraints. The completed probes verify first-pickup freshness through a timed transfer and cargo handling at a dark exchange. See the Batch 3 designs below.
- The guide wording about NFZ entry slowdown and the local start-inside implementation remain distinct. If the organizer changes entry-tick speed, rerun detour, battery reserve, and deadline checks on maps that use NFZs.
- Spatial wind, destruction of hubs, mandatory transfer rules, and temperature-control fields have no documented map contract. Any future proposal for those rules belongs in a guide/API specification before it becomes executable data. There is no pending scenario dependency on such a feature.

The reserved names and differentiating mechanics are in the [roadmap](MAP_ROADMAP.md). Status and file paths are in [map progress](MAP_PROGRESS.md).

## Batch 2 schema and implementation check

The current loader, engine 2.1.0, validator, scoring code, and official guide still support the map architecture described above. Batch 2 uses the public map format, including `recon_zones` and `hidden_orders` on maps 11 and 20. A real sensor sweep during the active window releases the orders. Hidden deadlines and expiry are relative to the engine's scan tick. The recon radius is a display field, and the drone's sensor radius determines whether the flight segment reveals cargo.

The NFZ entry-speed wording remains partially implemented as described above. The active closure adds drain on segment contact and slows moves starting inside. Batch 2 preserves a clear docking and delivery radius around every hub and drop point. The engine supports timed blackout windows, fixed pad counts, and optional controller-managed handoffs. Spatial wind, terrain collisions, enforced relays, hub destruction, and refrigeration still have no documented scenario contract. No Batch 2 map requires a pending guide mechanic. [Official guide](Decode_the_Storm_Final_Round_Guide.pdf), [engine](skyfleet/engine.py), [rules](docs/RULES_AND_SCORING.md).

The ten maps contain 31 timed NFZs, 18 storms, and 19 blackouts. Each map has at least three NFZs, at least one pair of overlapping activation windows, at least one surging storm, multiple wind phases, and an outage. Credits range from 500 to 550, and most hubs have one pad. Tight, overlapping dispatch waves and those bottlenecks drive difficulty. The batch has 1,038 orders, compared with 901 in Batch 1 and fewer per map than the public practice set. Its ten hub layouts differ from the completed Batch 1 and public layouts.

## Batch 2 designs

| Map | Decision and evidence |
| --- | --- |
| 11 · The Scout's Dilemma | Two narrow signal windows favor west and east Scout staging while Critical visible jobs compete for those drones. The baseline scanned R1 at tick 15 and missed R2. The scenario's alternate default draft scanned both at ticks 10 and 57, increasing hidden deliveries from four to seven. |
| 12 · Weight Class | Opening orders formed exactly 4.00, 7.50, and 16.00 kg bundles. Controlled loads rejected the single 4.01 kg and 7.51 kg parcels on a Scout and Runner respectively. Rounding those borderline weights down in a scratch copy raised baseline on-time deliveries from 31 to 45. |
| 13 · The Slack Auction | Twenty long-grace freight orders compete with short-window medical dispatch. The baseline delivered eleven of the premium freight jobs, two in grace. Adding six ticks to the short waves' deadlines and expiry increased on-time deliveries from 30 to 42. |
| 14 · Counterflow | Opposite loops place drop sites beside the next supplier and use four closures to change the viable sequence. One Runner delivered O001 at tick 9, loaded O002 at H2 at tick 11, and delivered by its tick-25 deadline. Returning to H1 first delayed the second pickup to tick 30. The direct chain recovered at H3 with 50.47 battery. |
| 15 · Reserve Fleet | An inexpensive courier opening gives way to Heavy-only jobs from three depots. The stock draft delivered 35 early orders and four Heavy-only orders from the late phase. The two-Heavy default draft delivered 28 early orders and nine of those late-phase Heavy-only jobs. |
| 16 · Pad Auction | In a controlled same-tick request at H1, a Heavy at 46/155 won over a Runner at 35/115 and a Scout at 40/85. At identical 50% charge the lowest drone ID won, even with requests listed in reverse order. Three pads in a scratch variant cut waiting-pad drone-ticks from 82 to 11. The shipped map also produced 41 no-power drone-ticks. |
| 17 · Last-Mile Sort | Heavy and fast-decaying orders share short branches, with other drops pulling the load away. A Heavy carrying O001 and O002 together delivered at ticks 11 and 13 and returned on 66.00 total battery used. A separate-sortie policy used 110.22 through recovery and lost O002 to expiration. The baseline delivered 28 perishables at 64.5% mean freshness. |
| 18 · Staggered Shift | Pickup bursts migrate around a horseshoe. A Runner repositioned from H1 ahead of O023's release, loaded at tick 41, and delivered at 48. Leaving H1 at release instead loaded at 58 and delivered at 65 in grace. The stock baseline recorded 95 waiting-pad drone-ticks. |
| 19 · Deadline Echo | The older O001 expires at tick 39 despite spawning four ticks before O005, which expires at 21. A carrying probe cleared O005 and its payload at tick 22 while airborne, with the drone surviving. Extending Critical expiry by 15 ticks raised baseline deliveries from 43 to 49. |
| 20 · Recon Dividend | The baseline scanned both sectors. In two complete scan-to-delivery runs for HO014, scans at ticks 67 and 146 gave deadlines of 85 and 164. The Runner delivered at ticks 81 and 160 and recovered safely in both runs. The opening and late schedules expose the same order to different visible work and hazard phases. |

## Batch 2 validation and results

The structure checks covered strict JSON keys and types, finite coordinates and bounds, IDs and references, timing, legal default drafts, and NFZ clearance around every docking and delivery circle. Each map loaded by ID and by file path and completed 240 idle ticks with the default fleet. A legal solo route proved on-time delivery and powered recovery with at least five battery units for each of the 1,008 visible orders. Each of the 30 hidden orders also had a solo route at both a tested early and late reveal time. Those timestamps came from actual Scout flights, with the scan setting relative order windows in the engine. The separate HO014 probe then used the actual revealed order end to end.

| Map | Visible routes | Hidden routes | Baseline delivered / total | On time | Late | Baseline score | Default-draft score |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 11 · The Scout's Dilemma | 88/88 | 14/14 | 44/102 | 34 | 10 | 540.78 | 605.32 |
| 12 · Weight Class | 120/120 | — | 54/120 | 31 | 23 | 506.06 | 528.46 |
| 13 · The Slack Auction | 97/97 | — | 45/97 | 30 | 15 | 467.43 | 536.29 |
| 14 · Counterflow | 88/88 | — | 48/88 | 31 | 17 | 569.76 | 567.23 |
| 15 · Reserve Fleet | 104/104 | — | 46/104 | 33 | 13 | 480.66 | 507.11 |
| 16 · Pad Auction | 96/96 | — | 51/96 | 34 | 17 | 567.32 | 505.69 |
| 17 · Last-Mile Sort | 104/104 | — | 48/104 | 41 | 7 | 452.07 | 467.54 |
| 18 · Staggered Shift | 112/112 | — | 49/112 | 30 | 19 | 437.26 | 448.08 |
| 19 · Deadline Echo | 108/108 | — | 43/108 | 38 | 5 | 427.99 | 363.10 |
| 20 · Recon Dividend | 91/91 | 16/16 | 46/107 | 34 | 12 | 495.21 | 549.68 |

All ten passed `run.py --check`, including timing and deterministic scores, events, and 240-frame replays. Viewer v2 opened every replay in headless Chrome. The baseline and alternate draft recorded zero crashes, NFZ violations, and invalid actions across the ten. `python3 sim_test.py bot.py 0` completed all 24 regular scenarios with zero crashes and no planner fallback failures. The baseline delivered 474 orders, 336 on time. Its mean score fell from 618.52 on the same controller in Batch 1 to 494.45 in Batch 2. The alternate used the scenario default fleet with the same planner. The score change, validated routes, and tactical probes together characterize difficulty. These checks establish individual feasibility and specific fleet interactions. Full-fleet optimal scores and external playtesting remain unverified.

Reproduce the Batch 2 official checks and export replays from the repository root.

```bash
set -e
replays=$(mktemp -d)
for scenario in scenarios/trial_{11..20}_*.json; do
  python3 run.py --bot bot.py --scenario "$scenario" --check
  python3 run.py --bot bot.py --scenario "$scenario" --no-snapshots \
    --save-replay "$replays/${scenario##*/}"
done
python3 sim_test.py bot.py 0
```

Batch 3 builds on these results with dark exchanges, decay across transfers, and wind changes that arrive after launch. See the [suite maintenance procedure](MAP_ROADMAP.md#suite-maintenance).

## Batch 3 schema and difficulty

The shipped files use the same engine 2.1.0 schema. Batch 3 uses same-tick `UNLOAD` and `LOAD` as a controller tactic, persistent first pickup for decay, timed blackout at static hubs, global scheduled wind, bounded movement, timed circular NFZs, and existing active-window recon. NFZ contact charges move drain immediately and the speed penalty applies to moves starting inside. The local CLI aggregates map results and tests timing and determinism. Official composite ranking still depends on organizer-held inputs. No Batch 3 design depends on a documented mechanic awaiting implementation. Spatial wind, terrain collisions, mandatory relays, and variable pad capacity have no scenario contract. [Final-round guide](Decode_the_Storm_Final_Round_Guide.pdf), [engine](skyfleet/engine.py), [scoring](skyfleet/scoring.py).

The final 20 maps contain 98 timed NFZs, 49 storms, and 93 blackout windows. Each uses four to six NFZs, at least two storm tracks, scheduled wind changes, and multiple outages. At least one hub stays powered at each tick. Tight 455–540 credit budgets and mostly single-pad recovery make overlapping demand matter. Several maps deliberately expose the opposite side of the previous phase's favorable route, so a good first sortie can leave a bad starting position for the next wave.

## Batch 3 designs

| Map | New decision and measured evidence |
| --- | --- |
| 21 · The Relay Clock | First pickup at tick 0 continued to govern decay after a same-tick relay at 14. Three receivers delivered at 23 with 49.4–56.3% freshness and docked by 32. The decision includes how much freshness to spend on the feeder leg. |
| 22 · Blind Crossing | An active radar window can be reached through a surge-exposed west approach or from the lee. Controlled sweeps of R1 from H1 and H4 consumed 25.2 and 6.7 battery through the scan respectively and found safe recovery. From H4 the alternate late scan at tick 49 still recovered within the tested reserve. |
| 23 · The Second Hub | O017 delivered at tick 42. The nearer H2 could be reached at 45 but charged only at 79. The longer return reached H3 powered at 54, adjacent to the next release. |
| 24 · Rolling Reserve | Three of the five hubs were dark at tick 73, then the powered pair changed as outages rolled outward. The stock run recorded 121 no-power drone-ticks. A scratch run with power interruptions removed increased deliveries from 40 to 47. |
| 25 · Fault Line | The northwest passage gained a required waypoint between test departures at ticks 20 and 53. The southwestern crossing gained one between ticks 53 and 110. A dedicated west-side staging pad provides a contingency with its own outage. |
| 26 · Crossload | Four parcels transferred on tick 15 across two simultaneous exchanges. Each Runner picked up exactly 7.5 kg. They delivered both first drops at 22 and both second drops at 25, with safe recovery by 32. |
| 27 · Margin Call | O027 releases at 50, two ticks before the forecast can reveal the wind reversal at 72. The direct probe hit the active lane restriction. A loaded H2 stop and detour delivered at 139, exactly on deadline, and reached H3 at 150. |
| 28 · The Narrow Buffer | A four-parcel 4 kg bundle fits a Scout. At 40 battery, the three-stop probe recovered with 7.41. Adding the fourth finished the drops but fell short of the five-unit recovery margin in the tested paths. This isolates repeated airborne work from the weight cap. |
| 29 · After the Surge | A Runner staged toward H3 from tick 115 and delivered O070 at 155, ahead of its tick-171 deadline. A release-time departure delivered the same order at 177 in grace. The on-time run recovered with 36.69 battery. |
| 30 · Two Returns | After O023, both return pads were reachable at tick 60 during outages. H2 offered an earlier recharge at 66 with 3.56 battery on arrival, and H3 offered a later recharge at 89 with 7.26 battery on arrival. |
| 31 · Signal vs. Supply | The default two-Heavy, two-Scout draft delivered 18 Heavy-only orders and eight hidden orders. The stock draft delivered seven of each. Both drafts revealed both sectors, so the difference includes hauling capacity after the scan. |
| 32 · Edge Effect | The west approach moved a Scout to x = 1.9 on the first tick and clamped x to 0 on the second and third despite outward drift. The shipped map uses exact edge drops on all four sides. Still air raised the stock score from 447.95 to 492.11. |
| 33 · Close of Business | The final release O104 at tick 221 delivered at 226 and docked at 230 with 66.56 battery. Longer routes face late NFZ closures and two outages, so local work can be left until just before cutoff. |
| 34 · Bottleneck Swap | At tick 75 only the shared pad has power. Later, the H2-to-H4 probe requires an NFZ waypoint where the earlier departure flies directly. Controllers must plan around both changes to the binding resource. |
| 35 · Relay Without Power | The feeder unloaded at dark H2 on tick 58. Receivers loaded the same tick. A concurrent recovery attempt at H2 gained zero battery, while both receiver deliveries succeeded at 70 and recovered by 81. |
| 36 · Full or Fresh | A Heavy charged with cargo, delivered the opening batch at ticks 30–32 at 35% freshness, and recovered by 52. Separate Scout sorties delivered at ticks 15–16 with 64.8–67.0% freshness and each found safe recovery. |
| 37 · The Missing Leg | The uninterrupted full-Heavy route for O001 ran out of energy at tick 36. The staged route used H2 and H5, delivered at tick 82, and docked powered by 85. The intermediate H3 power window is only ticks 66–82 between its first two outages. |
| 38 · Early Credit | Matched trials delivered O001 on time at ticks 10 and 19, producing 0.48 and 0.25 end-of-map early-bonus points for that one order. Later waves make the aggressive launch compete with reserve capacity. |
| 39 · Signal Chain | West and east Scouts revealed cargo at ticks 30 and 31. Dispatched carriers picked up from the opposite depots and delivered both tested hidden orders at 40, recovering by 48. |
| 40 · Last Lift | Exact loads give way to concentrated outages and then short closing runs. A dark exchange relayed three orders at 75. Two earned on-time credit and one earned grace at 97. All receivers recovered by 103. The default draft also scanned both signals and improved the stock score from 352.78 to 385.87. |

## Batch 3 validation and results

The strict schema check covered duplicate JSON keys, required object shapes, finite coordinates, unique IDs, legal draft budgets, origin and recon references, time windows, and clear NFZ boundaries around every docking and drop circle. Both loader entry points and a complete 240-tick idle run with the default fleet passed for all 20 maps.

Independent witnesses completed all 2,124 visible orders on time and reached a powered dock by tick 239 with at least five battery remaining. All 62 hidden orders passed at both tested early and late reveal times, using timestamps from actual Scout flights. The tactical probes above cover combined mechanics using normal engine actions. For example, the Signal Chain probe included scouting, loading the actual revealed orders, two deliveries, and recovery.

| Map | Visible routes | Hidden routes | Baseline delivered / total | On time | Late | Baseline score | Default-draft score |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 21 · The Relay Clock | 99/99 | — | 37/99 | 35 | 2 | 412.59 | 361.98 |
| 22 · Blind Crossing | 96/96 | 14/14 | 40/110 | 28 | 12 | 411.70 | 409.40 |
| 23 · The Second Hub | 99/99 | — | 39/99 | 30 | 9 | 455.35 | 414.54 |
| 24 · Rolling Reserve | 104/104 | — | 40/104 | 27 | 13 | 426.11 | 435.08 |
| 25 · Fault Line | 104/104 | — | 37/104 | 24 | 13 | 417.14 | 451.55 |
| 26 · Crossload | 100/100 | — | 43/100 | 35 | 8 | 466.35 | 445.33 |
| 27 · Margin Call | 99/99 | — | 34/99 | 25 | 9 | 435.71 | 403.09 |
| 28 · The Narrow Buffer | 100/100 | — | 65/100 | 27 | 38 | 496.63 | 552.88 |
| 29 · After the Surge | 112/112 | — | 39/112 | 25 | 14 | 383.78 | 370.17 |
| 30 · Two Returns | 107/107 | — | 40/107 | 28 | 12 | 421.21 | 422.22 |
| 31 · Signal vs. Supply | 104/104 | 20/20 | 31/124 | 23 | 8 | 336.38 | 394.32 |
| 32 · Edge Effect | 116/116 | — | 45/116 | 34 | 11 | 447.95 | 453.62 |
| 33 · Close of Business | 104/104 | — | 45/104 | 32 | 13 | 463.65 | 459.97 |
| 34 · Bottleneck Swap | 112/112 | — | 33/112 | 24 | 9 | 384.13 | 394.36 |
| 35 · Relay Without Power | 99/99 | — | 32/99 | 22 | 10 | 404.09 | 404.83 |
| 36 · Full or Fresh | 99/99 | — | 31/99 | 28 | 3 | 361.35 | 344.40 |
| 37 · The Missing Leg | 99/99 | — | 31/99 | 25 | 6 | 387.32 | 389.25 |
| 38 · Early Credit | 128/128 | — | 40/128 | 29 | 11 | 418.66 | 429.76 |
| 39 · Signal Chain | 104/104 | 16/16 | 47/120 | 31 | 16 | 433.30 | 410.28 |
| 40 · Last Lift | 139/139 | 12/12 | 41/151 | 31 | 10 | 352.78 | 385.87 |

Both the stock controller and the same planner with each scenario's default fleet recorded zero crashes, NFZ violations, and invalid actions on Batch 3. The stock controller delivered 790 orders, 563 on time. All stock runs were deterministic across repeated checks. The longest Batch 3 check used 4.71 s total decision CPU and the largest single-tick wall time was 132 ms. Viewer v2 opened all twenty 240-frame replays in headless Chrome.

## Cross-batch audit

| Authored set | Maps | Orders | Timed NFZs | Storms | Blackout windows | Mean baseline score |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Batch 1 | 10 | 901 | 3 | 2 | 5 | 618.52 |
| Batch 2 | 10 | 1,038 | 31 | 18 | 19 | 494.45 |
| Batch 3 | 20 | 2,186 | 98 | 49 | 93 | 415.81 |
| Total | 40 | 4,125 | 132 | 69 | 117 | 486.15 |

- **Structure and loader consistency.** All 40 files passed the same strict schema, ID, reference, default-draft and time checks and the same 240-tick idle run. Scenario filenames, IDs and display names match the forty roadmap slots. All scenario IDs, names, and seeds are distinct across the 44 regular files including public practice.
- **Duplication checks.** Across those 44 files, all absolute hub layouts, scale-normalized sorted hub-distance signatures, and demand signatures were distinct. Distance signatures are invariant under rotation, reflection, and scale. The demand signature uses pickup hub position, 50-unit drop bins, 12-tick spawn bins, priority, and the Heavy-only threshold. All nonempty hazard geometries and all scenario payloads compared without top-level identifying metadata were distinct. A follow-up screen at normalized hub-distance RMS below 0.025 found nine close spacings among earlier public or authored maps. None involved Batch 3. The phase decisions in the design tables distinguish the new maps that use some of the same mechanics.
- **Regression.** Every regular scenario passed the official runner check with the same current `bot.py`. The full `python3 sim_test.py bot.py 0` run completed all 44 with zero crashes and no planner fallback failures. Existing public and Batch 1–2 scenario files, simulator, scoring, and teammate evaluation files match the pre-Batch-3 checkout.

Batch 3's mean stock score is 15.9% below Batch 2's on the same controller. The isolated witnesses and controlled interaction probes show routes and policies that can improve on the stock result. Simultaneous service of every order and globally optimal scores remain outside the verification performed here.

For repeatable baseline checks, replay commands, and suite boundaries, see [suite maintenance](MAP_ROADMAP.md#suite-maintenance). For the individual scenario files, see [map progress](MAP_PROGRESS.md).
