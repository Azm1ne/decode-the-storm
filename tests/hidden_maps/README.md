# 30 test maps for Decode the Storm

Extra maps for finding weaknesses in a controller before the final. They follow the format and the ranges of the four
official maps (1000 x 1000, 240 ticks, 145-205 orders). **They are not the official hidden maps**, and a score here does
not predict the official score. Nothing in `skyfleet/`, `scenarios/`, `run.py` or `bot.py` was changed.

## Run them

From the repository root (Windows: `py` instead of `python3`):

```bash
# one map, with the viewer
python3 run.py --scenario tests/hidden_maps/maps/hidden_001.json --view

# all 30 maps with your controller: validation, score and problems (about one minute)
python3 tests/hidden_maps/check_maps.py --bot bot.py

# one map only
python3 tests/hidden_maps/check_maps.py --bot bot.py --map hidden_007

# also rewrite validation_report.json and TEST_REPORT.md
python3 tests/hidden_maps/check_maps.py --bot bot.py --write
```

`run.py --all` reads only `scenarios/`, so it does not include these maps.

## Files

| File | Content |
| --- | --- |
| `maps/hidden_001.json` to `hidden_030.json` | the maps |
| `manifest.json` | id, name, seed, difficulty, main challenges and path of every map |
| `TEST_REPORT.md` | counts per map and the results of `bot.py` |
| `validation_report.json` | every check and result, for scripts |
| `generate.py` | builds the maps; fixed seeds, so it always writes the same files |
| `check_maps.py` | validates the maps and benchmarks a controller |

## The maps

| Map | Name | Difficulty | What it tests |
| --- | --- | --- | --- |
| 001 | Twin Rivers | easy | normal play, one storm, one closure |
| 002 | Harbor Loop | easy | short hops between four hubs, small recon zone |
| 003 | Crossroads | medium | central hub goes dark, closure on a main route |
| 004 | Night Shift | hard | small fleet, two storms, two closures, blackout |
| 005 | Sea Breeze Front | medium | strong wind that reverses and drags the storms back and forth |
| 006 | Pincer Fronts | hard | two surging storms meet over the main hub |
| 007 | Cyclone Season | extreme | three storms, five surges, wind around 21 |
| 008 | Long Haul | medium | hubs in the west, customers in the east |
| 009 | Four Corners | hard | hubs in the corners, demand and hazards in the middle |
| 010 | Broken Archipelago | extreme | four one-pad hubs, demand far from the main hub |
| 011 | Rolling Brownout | medium | the power fails at one hub after another |
| 012 | One Pad Town | hard | three pads for the whole fleet, repeated blackouts |
| 013 | Rush Hour | medium | 205 orders in two peaks |
| 014 | Bulk Freight | hard | pallets up to 14 kg, small budget |
| 015 | Quiet Survey | easy | two easy recon zones |
| 016 | Blind Sectors | hard | 28 hidden orders in four zones; one zone is clean only for a scout |
| 017 | Clinic Run | easy | perishables on short trips |
| 018 | Vaccine Rush | medium | all URGENT and CRITICAL cargo decays, short deadlines |
| 019 | Mountain Relay | extreme | long hauls past two relay hubs that lose power in turn |
| 020 | Perfect Storm | extreme | everything at once with the smallest budget |
| 021 | Twin Cities | medium | only two hubs, many customers between them |
| 022 | Six Stations | medium | six hubs with one pad each |
| 023 | Stalled Storm | hard | a storm covers the main hub for all 240 ticks |
| 024 | Headwind Express | medium | wind of about 20 from the west that never turns |
| 025 | Closure Maze | hard | five no-fly zones, up to three at once |
| 026 | Late Surge | hard | most orders come in the second half, with a blackout in the peak |
| 027 | Feather Freight | easy | 200 parcels, none above 3.5 kg |
| 028 | Lost Convoys | extreme | 30 hidden orders in five zones with short, overlapping windows |
| 029 | Critical Ward | hard | over half of the orders are CRITICAL, most of those perishable |
| 030 | Last Light | extreme | six overlapping blackouts, heavy cargo, long hauls |

Difficulty is a design label. `TEST_REPORT.md` shows the measured average score per level.

## What "passed" means

- **Format:** the same fields and types as the official maps; valid ids, references, coordinates, times and fleet.
- **Every order can be delivered:** for each order, one drone starting at the order's hub with a full battery delivers it
  on time in the real engine, without a crash or NFZ violation. Hidden orders are tested after an early, a middle
  and a late scan. This is per order: the fleet cannot deliver all of them, and is not meant to.
- **The engine behaves as documented on this map:** order spawning and expiry, full 240 ticks and end of game, pad queues,
  blackouts, recon scans, NFZ penalties, storm drain, perishable decay, and a real relay (where a relay makes sense).
- **The controller finishes** all 240 ticks. It runs twice, and the report says whether both scores are equal.

"Relay chances" counts orders with a middle hub that adds under 20 % to the distance and cuts the last leg by over 40 %.
Heaviest cargo is 14 kg on map 014, 13 kg on 030 and at most 11 kg elsewhere; the official public maps stay under 12 kg.

## Findings

No rule bug was found in the engine: every mechanic above matched `docs/RULES_AND_SCORING.md` on all 30 maps.
Two small points, neither of which affects these maps:

1. The engine does not check map files. A duplicate order id, an unknown hub, a position outside the map or a 99 kg order
   loads without an error. Check hand-made maps before you trust a result.
2. A blackout that starts at tick 0 sends `HUB_RESTORED` but never `HUB_BLACKOUT`. The power status itself is correct.

Weaknesses of `bot.py` as of commit `b0f844c` (round score 555.28 on these maps):

1. **One crash, on 017 at tick 211.** `D08_H` reaches order O124 at tick 203 with 24 battery, turns back without delivering,
   and still carries 8.3 kg. The way to H2 costs about 3.4 per tick, so the battery is empty just before the hub.
2. **Most lost orders are never picked up.** Expiry after pickup is rare. The lowest scores are the maps with long distances
   (008, 009, 010, 019, 030), heavy cargo (014, 030), few pads (012) and a late demand peak (026).
3. **It never relays.** There is no `UNLOAD` in the controller, so 010, 019 and 030 leave that option unused.
