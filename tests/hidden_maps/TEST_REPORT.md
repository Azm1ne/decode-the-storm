# Test report

Written by `check_maps.py --write`. Engine 2.1.0, controller `bot.py`.

## Maps

| Map | Name | Seed | Difficulty | Hubs | Orders | Hidden | Storms (surges) | NFZs | Pads | Blackouts | Perishable | Relay chances | Validation | Simulation |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| hidden_001 | Twin Rivers | 910001 | easy | 3 | 145 | 0 | 1 (1) | 1 | 9 | 0 | 42 | 0 | passed | completed |
| hidden_002 | Harbor Loop | 910002 | easy | 4 | 150 | 6 | 1 (0) | 1 | 10 | 0 | 40 | 0 | passed | completed |
| hidden_003 | Crossroads | 910003 | medium | 3 | 165 | 6 | 1 (1) | 1 | 7 | 1 | 49 | 3 | passed | completed |
| hidden_004 | Night Shift | 910004 | hard | 3 | 175 | 7 | 2 (1) | 2 | 6 | 1 | 73 | 0 | passed | completed |
| hidden_005 | Sea Breeze Front | 910005 | medium | 3 | 160 | 0 | 2 (1) | 1 | 8 | 0 | 37 | 4 | passed | completed |
| hidden_006 | Pincer Fronts | 910006 | hard | 3 | 170 | 6 | 2 (2) | 1 | 7 | 0 | 64 | 8 | passed | completed |
| hidden_007 | Cyclone Season | 910007 | extreme | 4 | 180 | 6 | 3 (5) | 1 | 7 | 0 | 58 | 0 | passed | completed |
| hidden_008 | Long Haul | 910008 | medium | 3 | 150 | 0 | 1 (1) | 1 | 9 | 0 | 42 | 21 | passed | completed |
| hidden_009 | Four Corners | 910009 | hard | 4 | 165 | 7 | 1 (1) | 2 | 7 | 0 | 59 | 0 | passed | completed |
| hidden_010 | Broken Archipelago | 910010 | extreme | 5 | 165 | 7 | 2 (1) | 2 | 7 | 1 | 40 | 40 | passed | completed |
| hidden_011 | Rolling Brownout | 910011 | medium | 3 | 160 | 0 | 1 (0) | 1 | 7 | 3 | 47 | 0 | passed | completed |
| hidden_012 | One Pad Town | 910012 | hard | 3 | 170 | 6 | 1 (1) | 1 | 3 | 3 | 50 | 0 | passed | completed |
| hidden_013 | Rush Hour | 910013 | medium | 4 | 205 | 0 | 1 (0) | 1 | 10 | 0 | 57 | 0 | passed | completed |
| hidden_014 | Bulk Freight | 910014 | hard | 3 | 195 | 0 | 1 (1) | 1 | 6 | 1 | 71 | 0 | passed | completed |
| hidden_015 | Quiet Survey | 910015 | easy | 3 | 150 | 16 | 1 (0) | 1 | 9 | 0 | 57 | 0 | passed | completed |
| hidden_016 | Blind Sectors | 910016 | hard | 3 | 175 | 28 | 1 (1) | 1 | 6 | 0 | 46 | 1 | passed | completed |
| hidden_017 | Clinic Run | 910017 | easy | 3 | 150 | 0 | 1 (0) | 1 | 9 | 0 | 69 | 0 | passed | completed |
| hidden_018 | Vaccine Rush | 910018 | medium | 3 | 165 | 6 | 1 (1) | 1 | 7 | 1 | 122 | 6 | passed | completed |
| hidden_019 | Mountain Relay | 910019 | extreme | 4 | 170 | 8 | 2 (1) | 2 | 7 | 2 | 55 | 68 | passed | completed |
| hidden_020 | Perfect Storm | 910020 | extreme | 4 | 200 | 12 | 2 (2) | 3 | 6 | 2 | 81 | 26 | passed | completed |

## Controller

| Map | Score | Delivered | On time | Late | Expired | Crashed | NFZ violations | Battery used | Recon | Main reasons for undelivered orders |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| hidden_001 | 696.7 | 102 | 95 | 7 | 38 | 0 | 0 | 3804 | 0/0 | expired, never picked up: 37, still open at tick 240: 5, expired after pickup: 1 |
| hidden_002 | 735.8 | 109 | 102 | 7 | 37 | 0 | 0 | 3665 | 1/1 | expired, never picked up: 37, still open at tick 240: 4 |
| hidden_003 | 665.6 | 103 | 100 | 3 | 57 | 0 | 0 | 3511 | 1/1 | expired, never picked up: 57, still open at tick 240: 5 |
| hidden_004 | 556.7 | 92 | 80 | 12 | 76 | 0 | 0 | 3188 | 1/1 | expired, never picked up: 72, still open at tick 240: 7, expired after pickup: 4 |
| hidden_005 | 705.8 | 106 | 96 | 10 | 44 | 0 | 0 | 3693 | 0/0 | expired, never picked up: 43, still open at tick 240: 10, expired after pickup: 1 |
| hidden_006 | 572.5 | 92 | 83 | 9 | 73 | 0 | 0 | 3399 | 1/1 | expired, never picked up: 70, still open at tick 240: 5, expired after pickup: 3 |
| hidden_007 | 636.8 | 102 | 89 | 13 | 70 | 0 | 0 | 3360 | 1/1 | expired, never picked up: 70, still open at tick 240: 8 |
| hidden_008 | 524.8 | 56 | 53 | 3 | 79 | 0 | 0 | 2780 | 0/0 | expired, never picked up: 78, still open at tick 240: 15, expired after pickup: 1 |
| hidden_009 | 459.4 | 58 | 53 | 5 | 97 | 0 | 0 | 2511 | 1/1 | expired, never picked up: 97, still open at tick 240: 10 |
| hidden_010 | 481.0 | 61 | 54 | 7 | 87 | 0 | 0 | 2605 | 1/1 | expired, never picked up: 87, still open at tick 240: 17 |
| hidden_011 | 591.0 | 91 | 79 | 12 | 62 | 0 | 0 | 3081 | 0/0 | expired, never picked up: 61, still open at tick 240: 7, expired after pickup: 1 |
| hidden_012 | 505.6 | 69 | 58 | 11 | 87 | 0 | 0 | 2571 | 1/1 | expired, never picked up: 86, still open at tick 240: 14, expired after pickup: 1 |
| hidden_013 | 620.9 | 117 | 102 | 15 | 85 | 0 | 0 | 3431 | 0/0 | expired, never picked up: 80, expired after pickup: 5, still open at tick 240: 3 |
| hidden_014 | 517.1 | 79 | 73 | 6 | 109 | 0 | 0 | 2884 | 0/0 | expired, never picked up: 108, still open at tick 240: 7, expired after pickup: 1 |
| hidden_015 | 714.9 | 111 | 105 | 6 | 38 | 0 | 0 | 3625 | 2/2 | expired, never picked up: 38, still open at tick 240: 1 |
| hidden_016 | 561.4 | 89 | 82 | 7 | 78 | 0 | 0 | 3209 | 4/4 | expired, never picked up: 76, still open at tick 240: 8, expired after pickup: 2 |
| hidden_017 | 718.2 | 120 | 117 | 3 | 23 | 1 | 0 | 3974 | 0/0 | expired, never picked up: 23, still open at tick 240: 5, lost in a crash: 2 |
| hidden_018 | 586.7 | 107 | 100 | 7 | 53 | 0 | 0 | 3469 | 1/1 | expired, never picked up: 53, still open at tick 240: 5 |
| hidden_019 | 476.7 | 54 | 51 | 3 | 103 | 0 | 0 | 2147 | 1/1 | expired, never picked up: 102, still open at tick 240: 13, expired after pickup: 1 |
| hidden_020 | 537.5 | 86 | 79 | 7 | 104 | 0 | 0 | 3070 | 2/2 | expired, never picked up: 103, still open at tick 240: 10, expired after pickup: 1 |

Round score (0.70 x average + 0.30 x minimum): **553.08**

| Difficulty | Average score | Lowest |
| --- | --- | --- |
| easy | 716.4 | 696.7 |
| medium | 615.8 | 524.8 |
| hard | 528.8 | 459.4 |
| extreme | 533.0 | 476.7 |
