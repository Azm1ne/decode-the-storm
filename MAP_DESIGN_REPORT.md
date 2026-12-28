# Competition map design report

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
- For slot 21, specify a narrow but achievable handoff window, a feeder and receivers in draft order, a drop that rewards the time saved, and a perishable clock shared across the transfer. For slot 35, use a blackout to remove power from the exchange while retaining cargo actions. Test actual transfer events and post-transfer recovery in both cases.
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

Batch 3 begins from the [roadmap handoff](MAP_ROADMAP.md#batch-3-handoff). The Batch 2 probes leave room for combined challenges around a dark relay exchange, perishable transfers, and timing a reserve fleet's response to evolving weather.
