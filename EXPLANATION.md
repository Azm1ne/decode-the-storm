# Our bot, explained simply

**The problem.** A disaster zone has far more delivery orders than our drones can finish in 240 ticks. The bot must choose
which orders to take, avoid storms and no-fly zones, and never let a battery run out.

**Our idea in one line:** every tick, look into the future, list the good trips for each drone, and pick the best set of trips
for the whole team.

## How it works (`bot.py`)

1. **Pick the fleet.** We repeat Runner, Runner, Scout, Heavy until the budget runs out. Scouts are fast for small urgent
   orders, Runners do most of the work, and Heavies carry what nobody else can.
2. **Predict the weather.** Wind, storm movement, no-fly zones and blackouts are projected forward using the game's own rules.
3. **Test-fly each route.** The bot works out the time and battery for a flight. If a storm or no-fly zone is in the way, it
   also tries going around either side and keeps the cheapest path.
4. **Build trips.** For each drone it tries "go to a hub, charge a bit, load up to 3 orders, deliver them, get home".
   A trip earns the score points it would bring, minus a cost for the time and battery it uses.
5. **Share the work.** Two drones cannot take the same order. The bot shuffles who chooses first 250 times and keeps the best
   overall result.
6. **Repeat every tick**, so new orders and new warnings change the plan straight away.

**Battery safety.** A trip is allowed only if the drone can still reach a hub with some battery left. It keeps extra when a
nearby storm could suddenly grow.

## Results

| | Starter bot | Our bot |
|---|---|---|
| Public score (70% average + 30% worst map) | 151.5 | **666.9** |
| Valley / Gale / Cold Chain / Frontier | 201 / 177 / 216 / 100 | 730 / 663 / 679 / 641 |
| Crashed drones (4 maps) | 36 | **0** |
| No-fly zone hits, invalid actions | 0, 0 | 0, 0 |

We also made 44 random practice maps (`sim_test.py`). On the 24 we never tuned on, the bot averaged **547** (worst 454) with
no crashes. CPU is about 5-8 s per map; the limit is 30 s.

## What we learned (good for the video)

- **Two battery bugs caused most crashes.** The bot forgot the weight of cargo not on its current route. It also sometimes
  cancelled a delivery at the doorstep, because it had measured the trip home from slightly the wrong spot.
- **Doing nothing is not free.** The bot improved once it counted an idle drone as a cost.
- **A mixed fleet wins.** All-Scout and all-Heavy fleets both scored clearly worse than mixed ones.

## Trade-offs and honest limits

- **No drone-to-drone relays.** They add waiting, earn no extra work credit, and our drones can usually fly direct.
- **Many heavy orders are skipped.** They are slow to deliver and mostly worth less, so urgent light orders go first.
- **Frontier Relay is our weakest public map.** Its long distances mean fewer deliveries.
- **Our practice maps are guesses** at the hidden ones. On fresh maps three mixed fleets scored about the same, so our exact mix
  is not proven best.
- **Storm surges give only 10 ticks of warning.** We keep spare battery for them but cannot predict them.

## How we used AI

Claude Code (an AI coding assistant) wrote the bot and test script and ran the experiments, with our direction.

## Show it in the video

`python3 run.py --scenario pub_01_valley_ops --view`, then press **V** for presentation mode. Each drone shows a label with its
decision, such as `charge for trip`, `load 2` or `deliver CRITICAL`. Use your own voice or captions; AI voices are not allowed.
