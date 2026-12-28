<div align="center">

# Decode the Storm: Drone Fleet Controller

**An autonomous controller that flies a mixed drone fleet through storms, no-fly zones and power cuts, and plans again on every tick.**

![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)
![Dependencies](https://img.shields.io/badge/dependencies-none-2ea44f)
![Public score](https://img.shields.io/badge/public_score-661.3-f5c542)
![Crashes](https://img.shields.io/badge/crashes_on_public_maps-0-2ea44f)

<img src="docs/images/valley-live.png" alt="Replay of our bot on Valley Ops at tick 100: nine drones deliver around a surging storm and an active no-fly zone, with no crashes" width="100%">

*Our bot on Valley Ops, tick 100. A storm surges over hub H2 and a no-fly zone is active: no crashes, no zone hits.*

</div>

[Results](#results) · [Quick start](#quick-start) · [Approach](#our-approach) · [Algorithm](#the-algorithm) · [Testing](#how-we-tested-it) · [Limits](#honest-limits) · [Repository](#repository-map)

## The problem

A 1000 × 1000 disaster zone, 240 ticks, and more orders than any fleet can deliver. The controller drafts a fleet within a budget, then gives
every drone an order on every tick. Wind pushes drones around, storms move and suddenly grow, no-fly zones open and close, hubs lose power,
medicine loses value with time, and an empty battery destroys the drone.

The final maps are hidden, so the bot has to work on maps it has never seen. This is our entry for the Decode December final round (engine 2.1.0).

## Results

Measured with the official runner on the four public maps:

| Map | Starter bot | **Our bot** | Delivered | Crashes (starter → ours) |
|---|---:|---:|---:|---:|
| Valley Ops | 201.0 | **722.6** | 101 of 145 | 9 → **0** |
| Gale Corridor | 176.9 | **661.6** | 103 of 155 | 8 → **0** |
| Cold Chain Surge | 215.9 | **651.9** | 111 of 160 | 9 → **0** |
| Frontier Relay | 100.2 | **642.0** | 76 of 145 | 10 → **0** |
| **Round score** (70% average + 30% worst) | 151.5 | **661.3** | | 36 → **0** |

No-fly zone hits and invalid actions: 0 on all four maps.

<img src="docs/images/ours-vs-starter.png" alt="Compare mode at the final tick of Valley Ops: our bot scores 722.64, the starter bot 200.95 with wrecked drones on the map" width="100%">

*The same map at the last tick: ours on the left (722.64), the starter bot on the right (200.95, with its wrecks on the map).*

On 132 randomly generated practice maps the average is 562, the worst 448, with no crashes.

## Quick start

Python 3.9 or newer. Nothing to install.

```bash
# play one map and open the replay viewer
python3 run.py --scenario pub_01_valley_ops --view

# official checks: sandbox, fleet, CPU time, determinism
python3 run.py --check --scenario pub_01_valley_ops
```

On Windows use `py` instead of `python3`. In the viewer, **Space** plays, the **arrow keys** step, **L** shows what each drone is doing, and **V** opens
presentation mode.

## Our approach

We split one large problem into smaller ones and connected them with a single currency: **expected score points**. Deliveries earn points; time,
battery and zone hits cost points. Every decision is a comparison of two numbers.

| Question | Our answer |
|---|---|
| What will the weather do? | Project wind, storms, zones and blackouts forward with the engine's own rules |
| How does a drone get there? | Simulate the flight tick by tick, and try detours around the hazard it meets |
| Which orders go together? | Beam search over trips of up to three stops |
| Who takes which order? | Shuffled greedy assignment with local improvement |
| Can the drone get home? | A trip without a safe way back is never offered |
| What if the forecast was wrong? | Throw the plan away and make a new one next tick |

## The algorithm

```mermaid
flowchart LR
    S([State at tick t]) --> F[1 Forecast<br/>wind, storms, zones]
    F --> L[2 Flight model<br/>time, battery, detours]
    L --> T[3 Trip search<br/>beam search per drone]
    T --> G{Safe way<br/>home?}
    G -- no --> X[Drop the trip]
    G -- yes --> A[4 Team assignment<br/>250 shuffles]
    A --> C[5 One action per drone]
    C -- next tick --> S
```

**0. Draft the fleet.** Repeat Runner, Runner, Scout, Heavy until the budget runs out, starting at the hubs with the most charging pads. Scouts are fast
with small urgent orders, Runners do most of the work, and only Heavies lift orders above 7.5 kg.

**1. Forecast.** Every tick, wind, storm positions, surges and zones are projected 80 ticks ahead.

**2. Flight model.** A closed formula prices flights with no hazard near them. All others are simulated tick by tick with drift, storm slowdown and storm
drain. If the direct line meets a hazard, the bot also tries four waypoints, two on each side, and keeps the cheapest way.

**3. Trip search.** For each drone the bot looks at trips of the form *go to a hub, charge for a while, load, deliver up to three orders, get home*. A beam
search of width 3 keeps the best partial trips. Each trip is worth:

```text
points = delivery value + on-time value + early bonus + work credit
       - 0.18  × (ticks used + ticks needed to recharge)
       - 0.011 × battery used
       - 6.25  × no-fly zone hits
```

The price per tick matters most: it makes a drone choose two quick deliveries over one slow, slightly richer one.

**4. Team assignment.** Two drones cannot carry the same order. Drones pick their best free trip one after another, and the picking order is shuffled 250 times,
keeping every change that does not lower the team's total. An idle drone costs 3 points, so nobody waits without a reason. Drones that are out delivering
already reserve their next load.

**5. Act and repeat.** Only the first action of each trip is carried out. New orders and warnings change the plan on the next tick.

<img src="docs/images/decision-labels.png" alt="Gale Corridor at tick 88 with labels showing each drone's current decision, such as deliver CRITICAL, pickup H1 and return H4" width="100%">

*Each drone shows its decision (Gale Corridor, tick 88): `deliver CRITICAL`, `pickup H1`, `return H4`, `top up`.*

### Safety rules

- **Always a way home.** A trip counts only if the drone can reach a hub afterwards with battery to spare. Near a storm that could still surge, the reserve
  grows by 60% of the flight home. The only exception: near the end, a drone may hover until the run is over.
- **Keep the detour.** A drone flying home remembers its detour. Two drones once crashed because they chose a new one every tick.
- **Know the time limit.** Bots cannot read a clock, so ours counts its own work and plans less deeply when a map gets too expensive.
- **Never stop playing.** If the planner fails, every drone flies to its nearest hub and charges.

<table>
<tr>
<td width="50%"><img src="docs/images/cold-chain-blackout.png" alt="Cold Chain Surge at tick 110 with hub H1 without power and a no-fly zone next to it"></td>
<td width="50%"><img src="docs/images/frontier-hazards.png" alt="Frontier Relay at tick 110 with a surging storm, an active no-fly zone and hub H3 without power"></td>
</tr>
<tr>
<td><em>Cold Chain Surge: hub H1 has no power, beside an active no-fly zone.</em></td>
<td><em>Frontier Relay: storm surge, no-fly zone and blackout at once.</em></td>
</tr>
</table>

## How we tested it

- **Many maps, not four.** Generated practice seeds, 60 maps built to break the bot, and separate map packs from team members.
- **Paired comparison.** Old and new bot play the same maps. A change counts when its average gain is clearly larger than its standard error.
- **Unused maps for the final word.** Maps used to find an idea are not used to prove it.
- **Failures are written down.** Rejected ideas and withdrawn claims are in the [lab notebook](LAB_NOTEBOOK.md).

```bash
python3 sim_test.py --edge          # regression checks for past crashes
python3 sim_test.py bot.py 16       # public maps and 16 practice seeds
python3 benchmark.py bot.py         # the 60 stress maps
```

**What we learned:** safety was worth its price. An earlier version scored 667 on the public maps but crashed drones on new ones; we kept the safer bot at 661.
Most crashes came from small measuring mistakes, such as pricing the flight home from slightly the wrong spot.

## Honest limits

- **Very harsh maps still hurt.** On the 60 stress maps the bot loses 3 drones and enters no-fly zones 21 times.
- **No planned recharging halfway.** Orders too far for one charge are skipped.
- **CPU time.** Public maps take about 4 to 8 s of the allowed 30 s. The two heaviest stress maps take 17 and 23 s, and can pass 30 s on a busy computer.
- **Practice maps are our guess** at the hidden ones, so practice scores do not predict the final score.

**In progress, not in `bot.py` yet:** [pull request #1](https://github.com/Azm1ne/decode-the-storm/pull/1) fixes the known crashes and most zone hits, and
`experiments/bot_candidate.py` adds relays and a different fleet mix.

## Repository map

| Path | Contents |
|---|---|
| [`bot.py`](bot.py) | The controller, the only file that is submitted |
| [`EXPLANATION.md`](EXPLANATION.md) | The bot in simple words |
| [`LAB_NOTEBOOK.md`](LAB_NOTEBOOK.md), [`STATE.md`](STATE.md) | Every experiment, and the current status |
| `run.py`, `skyfleet/`, `viewer/` | Official runner, engine and replay viewer (unchanged) |
| `scenarios/` | The 4 public maps (`pub_`) and 40 practice maps (`trial_`) |
| `sim_test.py`, `benchmark.py`, `benchmark_scenarios/` | Our tests and stress maps |
| [`tests/hidden_maps/`](tests/hidden_maps/README.md), `generated_maps_by_rafi/` | More practice maps |
| `experiments/` | Ideas being tested |
| [`docs/PARTICIPANT_GUIDE.md`](docs/PARTICIPANT_GUIDE.md) | The organisers' original guide, with links to the rules and the API |

## Use of AI

Claude Code wrote the bot and its test tools and ran the experiments, under the team's direction. AI assistants also made some of the practice maps.
