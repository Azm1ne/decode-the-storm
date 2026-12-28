# Our bot, explained simply

**The problem.** A disaster zone has far more delivery orders than our drones can finish in 240 ticks. The bot must choose
which orders to take, avoid storms and no-fly zones, and never let a battery run out.

**Our idea in one line:** every tick, look into the future, list the good trips for each drone, and pick the best set of trips
for the whole team.

## How it works (`bot.py`)

1. **Pick the fleet.** We repeat Runner, Runner, Scout, Heavy until the budget runs out. Scouts are fast for small urgent
   orders, Runners do most of the work, and Heavies carry what nobody else can. Even a very small fleet gets one Heavy.
2. **Predict the weather.** Wind, storm movement, no-fly zones and blackouts are projected forward using the game's own rules.
3. **Test-fly each route.** The bot works out the time and battery for a flight. If a storm or no-fly zone is in the way, it
   also tries going around either side and keeps the cheapest path for the weight on board.
4. **Build trips.** For each drone it tries "go to a hub, charge a bit, load up to 3 orders, deliver them, get home".
   A trip earns the score points it would bring, minus a cost for the time and battery it uses.
5. **Share the work.** Two drones cannot take the same order. The bot shuffles who chooses first 250 times and keeps the best
   overall result.
6. **Repeat every tick**, so new orders and new warnings change the plan straight away.

**Battery safety.** A trip is allowed only if the drone can still reach a hub with some battery left. It keeps extra when a
nearby storm could suddenly grow. If no hub is in reach, it hovers until the end of the run, moving aside first if a storm is coming.

**No-fly zones and charging pads.** A drone waits outside a closed hub, or docked inside it, until the zone ends. When pads are
short, drones that need charge for a trip go before drones that are only topping up.

**Time safety.** Bots cannot read a clock, so ours counts its own work. If a huge map uses up the allowance, it plans less deeply
instead of running over the 30 s CPU limit. A different drone plans first each tick, so none is always short of planning time.

## Results

| | Starter bot | Our bot |
|---|---|---|
| Public score (70% average + 30% worst map) | 151.5 | **664.4** |
| Valley / Gale / Cold Chain / Frontier | 201 / 177 / 216 / 100 | 720 / 671 / 676 / 637 |
| Crashed drones (4 maps) | 36 | **0** |
| No-fly zone hits, invalid actions | 0, 0 | 0, 0 |

We also tested on 132 random practice maps (`sim_test.py`): average **566**, worst 448, no crashes. Some of these maps helped us find
and fix bugs. CPU is about 3-5 s on a public map and up to about 14 s on practice maps; the limit is 30 s.

## What we learned (good for the video)

- **Safety cost us public points, and we kept it.** Our bot once scored 667 on the public maps, but it crashed drones on new
  maps. The safer bot scores 664 and does not hurt the average on practice maps. We did not tune the bot back to four maps we already know.
- **Small measuring mistakes caused the crashes.** The bot forgot the weight of cargo not on its current route. It also sometimes
  cancelled a delivery at the doorstep, because it had measured the trip home from slightly the wrong spot. Inside a storm, that same small error was
  enough to strand a drone.
- **Changing your mind mid-flight is dangerous.** Two drones ran out of battery because they redrew their detour every tick. Now a
  drone flying home remembers the detour it is on.
- **Doing nothing is not free.** The bot improved once it counted an idle drone as a cost.
- **A mixed fleet wins.** All-Scout and all-Heavy fleets both scored clearly worse than mixed ones.

## Trade-offs and honest limits

- **Zero crashes is a test result, not a promise.** If the planner itself ever fails, drones just fly to the nearest hub and charge.
- **Very harsh maps still hurt us.** On 60 maps built to break the bot, it crashes no drones and enters no-fly
  zones twice. Earlier versions crashed 7 and then 3 drones, and entered zones 119 and then 21 times. Its scores there are still low.
- **The CPU limit depends on the judge's computer.** Our two heaviest test maps take 12 to 16 s on our laptop when little else is
  running, and about 30 s when all its cores are busy.
- **No drone-to-drone relays.** They add waiting, earn no extra work credit, and our drones can usually fly direct.
- **Many heavy orders are skipped.** They are slow to deliver and mostly worth less, so urgent light orders go first.
- **Frontier Relay (637) is our weakest public map.** Its long distances mean fewer deliveries.
- **Our practice maps are guesses** at the hidden ones. On fresh maps three mixed fleets scored about the same, so our exact mix
  is not proven best.
- **Storm surges give only 10 ticks of warning.** We keep spare battery for them but cannot predict them.

## How we used AI

Claude Code (an AI coding assistant) wrote the bot and test script and ran the experiments, with our direction.

## Show it in the video

`python3 run.py --scenario pub_01_valley_ops --view`, then press **V** for presentation mode. Each drone shows a label with its
decision, such as `charge for trip`, `load 2` or `deliver CRITICAL`. Use your own voice or captions; AI voices are not allowed.
