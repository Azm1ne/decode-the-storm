# Baseline Performance Report — Starter (`b1cb0b7`) vs Team Planner (`bot.py`, `b0f844c`)

Evaluated inside the official `skyfleet` v`2.1.0` AST sandbox via [`generator/evaluate_maps.py`](../generator/evaluate_maps.py).

> **Important Official Scoring Note:** Under competition rules, an uncaught exception scores `0.0` on that scenario only. In Development, `bot.py` raises `KeyError: 'S1'` on `D30_H_edge_cases_rule_stress` (see Critical Findings below), so both the official judging aggregate (counting `D30_H = 0.0`) and the 29-completed-map aggregate are reported.

## 1. Cross-Group Aggregate Comparison

| Group | Controller | Completed | Mean | Min | Max | `0.7*Mean + 0.3*Min` | Crashes | NFZ Hits | Invalid | Recon | Max CPU |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Public (4)** | Starter (`b1cb0b7`) | 4/4 | 173.49 | 100.22 | 215.88 | **151.51** | 36 | 0 | 0 | 3/3 | 0.01s |
| **Public (4)** | `bot.py` (`b0f844c`) | 4/4 | 678.20 | 640.66 | 729.62 | **666.94** | 0 | 0 | 0 | 3/3 | 7.04s |
| **Development (30)** | Starter (`b1cb0b7`) | 30/30 | 120.34 | 24.33 | 235.76 | **91.54** | 249 | 84 | 0 | 9/13 | 0.01s |
| **Development (30)** | `bot.py` (official, `D30=0`) | 29/30 | 534.17 | 0.00 | 699.53 | **373.92** | 1 | 7 | 0 | 12/12 | 15.21s |
| **Development (29 ok)** | `bot.py` (excl. `D30` crash) | 29/29 | 552.59 | 320.61 | 699.53 | **483.00** | 1 | 7 | 0 | 12/12 | 15.21s |
| **Validation (8)** | Starter (`b1cb0b7`) | 8/8 | 119.69 | 65.83 | 205.89 | **103.53** | 67 | 17 | 0 | 3/3 | 0.01s |
| **Validation (8)** | `bot.py` (`b0f844c`) | 8/8 | 536.92 | 496.06 | 670.88 | **524.66** | 1 | 6 | 0 | 3/3 | 8.22s |
| **Holdout (8)** | Starter / `bot.py` | 8/8 / 8/8 | *SEALED* | *SEALED* | *SEALED* | *SEALED* | *SEALED* | *SEALED* | *SEALED* | *SEALED* | *OK (<30s)* |

## 2. Critical Findings Exposed by the 46-Map Suite

Even though `bot.py` achieved `666.94` with `0` crashes and `0` NFZ violations on the 4 public maps, our stratified suite uncovered **five high-impact generalization vulnerabilities** before submission:

1. **Uncaught `KeyError: 'S1'` on tick-0 surging storms (`D30_H_edge_cases_rule_stress`, `0.0` pts):** In `bot.py:81`, `self.surge_start[o['id']]` is only populated when a storm passes through `surge_status == 'WARNING'`. If a storm starts already in `'SURGE'` at tick 0, `bot.py` crashes with `KeyError` and scores `0.0`.
2. **NFZ violations around hub-overlapping/adjacent closures (`D11_C_depot_ring_exclusions`: 7 NFZ hits, safety `81.2/125`; Validation: 6 NFZ hits):** When an active NFZ covers or borders a depot, leaving or approaching the hub triggers violations that `bot.py` does not fully block.
3. **Battery crashes under rolling blackouts (`D14_D_rolling_grid_blackouts`: 1 crash; Validation: 1 crash):** Sequential hub outages can still strand an airborne drone when its planned landing hub goes dark.
4. **Severe budget + heavy-cargo collapse (`D29_H_austerity_heavy_gale`: `320.61`, only `35/186` delivered):** At `budget = 780` with no `<= 4.0 kg` Scout orders, the fixed `RRSH` draft pattern spends scarce credits on Scouts that cannot carry any cargo.
5. **Long-haul asymmetric geography weakness (`D03_A_rim_depots_deep_basin`: `421.11`, `40/154` delivered):** One-sided rim hub placement without intermediate recharge hops or relays sharply limits throughput and coverage (`eff = 93.2`).

## 3. Development Group Breakdown (30 Maps — `bot.py` vs Starter)

| ID | Cat | Starter | `bot.py` | Val | SLA | Eff | Safe | Early | Deliv | Recon | Cr | NFZ | Inv | CPU | MaxT |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `D01_A_archipelago_long_hop` | A | 24.3 | **530.7** | 182.3 | 97.8 | 118.8 | 125.0 | +6.7 | 70/156 | 0/0 | 0 | 0 | 0 | 10.39s | 347ms |
| `D02_A_diagonal_ridge_corridor` | A | 82.6 | **511.8** | 172.8 | 94.5 | 111.7 | 125.0 | +7.8 | 61/152 | 0/0 | 0 | 0 | 0 | 6.53s | 152ms |
| `D03_A_rim_depots_deep_basin` | A | 26.6 | **421.1** | 128.2 | 68.6 | 93.2 | 125.0 | +6.0 | 40/154 | 0/0 | 0 | 0 | 0 | 10.52s | 443ms |
| `D04_A_twin_valley_clusters` | A | 73.8 | **542.9** | 193.9 | 105.8 | 110.5 | 125.0 | +7.8 | 66/168 | 0/0 | 0 | 0 | 0 | 7.46s | 214ms |
| `D05_B_twin_cyclone_corridor` | B | 202.4 | **610.1** | 245.7 | 122.1 | 107.6 | 125.0 | +9.7 | 97/156 | 0/0 | 0 | 0 | 0 | 5.67s | 130ms |
| `D06_B_triple_squall_front` | B | 62.9 | **621.6** | 247.2 | 130.8 | 107.6 | 125.0 | +10.9 | 81/152 | 0/0 | 0 | 0 | 0 | 9.28s | 225ms |
| `D07_B_gale_reversal_whiplash` | B | 158.0 | **624.2** | 248.8 | 131.5 | 109.8 | 125.0 | +9.0 | 88/154 | 0/0 | 0 | 0 | 0 | 5.86s | 128ms |
| `D08_B_chained_ocean_surges` | B | 71.8 | **572.4** | 220.6 | 110.1 | 107.2 | 125.0 | +9.6 | 79/160 | 0/0 | 0 | 0 | 0 | 8.50s | 216ms |
| `D09_C_central_barrier_nfz` | C | 182.9 | **640.7** | 258.8 | 135.8 | 110.5 | 125.0 | +10.7 | 94/156 | 0/0 | 0 | 0 | 0 | 15.21s | 414ms |
| `D10_C_clockwork_lane_bans` | C | 225.8 | **582.0** | 220.3 | 117.6 | 108.8 | 125.0 | +10.2 | 84/160 | 0/0 | 0 | 0 | 0 | 6.59s | 225ms |
| `D11_C_depot_ring_exclusions` | C | 99.2 | **563.2** | 238.5 | 124.5 | 108.1 | 81.2 | +10.8 | 85/152 | 0/0 | 0 | 7 | 0 | 8.27s | 227ms |
| `D12_C_slalom_chokepoints` | C | 74.6 | **536.2** | 198.1 | 94.9 | 110.2 | 125.0 | +8.0 | 84/164 | 0/0 | 0 | 0 | 0 | 11.16s | 401ms |
| `D13_D_single_pad_bottleneck` | D | 180.5 | **514.0** | 188.5 | 87.0 | 107.1 | 125.0 | +6.4 | 76/166 | 0/0 | 0 | 0 | 0 | 5.01s | 118ms |
| `D14_D_rolling_grid_blackouts` | D | 140.7 | **538.9** | 214.2 | 110.6 | 103.7 | 100.0 | +10.4 | 83/160 | 0/0 | 1 | 0 | 0 | 2.84s | 88ms |
| `D15_D_overlapping_dual_outage` | D | 142.6 | **549.5** | 204.1 | 105.6 | 106.9 | 125.0 | +8.0 | 72/156 | 0/0 | 0 | 0 | 0 | 3.58s | 76ms |
| `D16_D_austerity_pad_famine` | D | 73.8 | **529.6** | 190.3 | 100.2 | 106.7 | 125.0 | +7.4 | 75/152 | 0/0 | 0 | 0 | 0 | 3.64s | 87ms |
| `D17_E_cryo_cold_chain_blitz` | E | 112.3 | **499.6** | 175.3 | 89.2 | 102.8 | 125.0 | +7.2 | 94/172 | 0/0 | 0 | 0 | 0 | 3.97s | 148ms |
| `D18_E_critical_sla_crunch` | E | 136.4 | **553.3** | 208.1 | 107.4 | 105.1 | 125.0 | +7.6 | 102/176 | 0/0 | 0 | 0 | 0 | 6.09s | 144ms |
| `D19_E_medical_wave_surges` | E | 174.2 | **527.8** | 190.8 | 94.5 | 109.8 | 125.0 | +7.6 | 102/186 | 0/0 | 0 | 0 | 0 | 3.90s | 88ms |
| `D20_E_long_range_cold_chain` | E | 40.0 | **481.8** | 152.5 | 83.1 | 115.2 | 125.0 | +6.1 | 73/162 | 0/0 | 0 | 0 | 0 | 4.44s | 132ms |
| `D21_F_opposite_corner_recon` | F | 235.8 | **699.5** | 299.0 | 157.2 | 107.1 | 125.0 | +11.2 | 104/158 | 2/2 | 0 | 0 | 0 | 8.15s | 246ms |
| `D22_F_tri_sector_intel_sweep` | F | 153.8 | **625.0** | 250.9 | 130.1 | 107.8 | 125.0 | +11.2 | 97/157 | 3/3 | 0 | 0 | 0 | 4.74s | 214ms |
| `D23_F_narrow_window_recon` | F | 201.5 | **657.9** | 272.1 | 141.9 | 106.8 | 125.0 | +12.0 | 96/162 | 2/2 | 0 | 0 | 0 | 5.48s | 273ms |
| `D24_F_heavy_hidden_supply` | F | 228.1 | **637.9** | 259.6 | 136.5 | 105.6 | 125.0 | +11.3 | 97/158 | 2/2 | 0 | 0 | 0 | 3.77s | 203ms |
| `D25_G_central_hub_and_spoke` | G | 104.5 | **577.1** | 216.1 | 116.4 | 110.7 | 125.0 | +8.9 | 75/166 | 0/0 | 0 | 0 | 0 | 6.40s | 156ms |
| `D26_G_heavy_freight_surge` | G | 98.5 | **537.6** | 193.0 | 101.7 | 109.6 | 125.0 | +8.3 | 67/156 | 0/0 | 0 | 0 | 0 | 1.97s | 46ms |
| `D27_G_linear_relay_spine` | G | 56.3 | **526.7** | 182.1 | 100.2 | 111.6 | 125.0 | +7.7 | 64/162 | 0/0 | 0 | 0 | 0 | 7.57s | 203ms |
| `D28_H_all_hazards_oversubscribed` | H | 71.5 | **491.4** | 165.5 | 85.8 | 108.7 | 125.0 | +6.4 | 94/205 | 2/2 | 0 | 0 | 0 | 8.66s | 456ms |
| `D29_H_austerity_heavy_gale` | H | 48.5 | **320.6** | 84.3 | 39.0 | 69.6 | 125.0 | +2.7 | 35/186 | 1/1 | 0 | 0 | 0 | 3.67s | 183ms |
| `D30_H_edge_cases_rule_stress` | H | 126.3 | **0.0 (`ERR`)** | — | — | — | — | — | — | — | — | — | — | — | `KeyError: 'S1'` |

### Development Category Summary (`bot.py`)

| Category | Maps | Starter Mean | `bot.py` Mean | `bot.py` Min | Crashes | NFZ Hits | Recon |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **A** — Difficult Geography & Route Optimization | 4 | 51.8 | 501.6 | 421.1 | 0 | 0 | 0/0 |
| **B** — Extreme Storms & Wind | 4 | 123.8 | 607.1 | 572.4 | 0 | 0 | 0/0 |
| **C** — No-Fly Zones & Complex Routes | 4 | 145.6 | 580.5 | 536.2 | 0 | 7 | 0/0 |
| **D** — Charging Scarcity & Blackouts | 4 | 134.4 | 533.0 | 514.0 | 1 | 0 | 0/0 |
| **E** — Perishable Cargo & Deadline Pressure | 4 | 115.7 | 515.6 | 481.8 | 0 | 0 | 0/0 |
| **F** — Reconnaissance & Hidden Orders | 4 | 204.8 | 655.1 | 625.0 | 0 | 0 | 9/9 |
| **G** — Fleet Coordination & Relay Challenges | 3 | 86.4 | 547.1 | 526.7 | 0 | 0 | 0/0 |
| **H** — Adversarial Edge Cases & Combined Difficulty | 3 | 82.1 | 270.7 | 0.0 | 0 | 0 | 3/3 |

## 4. Validation Group Summary (8 Maps — Version Comparison Only)

Use the Validation aggregate (`0.70 * Mean + 0.30 * Min`) to compare controller iterations without overfitting individual Validation maps.

| Metric | Starter (`b1cb0b7`) | `bot.py` (`b0f844c`) |
| :--- | :---: | :---: |
| Aggregate (`0.7*Mean + 0.3*Min`) | 103.53 | **524.66** |
| Mean / Min / Max | 119.69 / 65.83 / 205.89 | 536.92 / 496.06 / 670.88 |
| Crashes / NFZ / Invalid | 67 / 17 / 0 | 1 / 6 / 0 |
| Recon Zones Scanned | 3/3 | 3/3 |
| Max Decide CPU / Max Single Tick | 0.01s / 0ms | 8.22s / 390ms |

## 5. Holdout Group (8 Maps — SEALED)

- **Status:** Initial baseline load & completion check **PASSED (`8/8`)** for both Starter and `bot.py` (`8/8` schema OK, `8/8` 240-tick simulation OK, `8/8` within judging CPU/wall limits, `8/8` 100% deterministic across repeated runs).
- **Sealing Policy:** Individual and aggregate Holdout scores are strictly omitted from this report and must remain sealed until dedicated final generalization evaluation (`evaluate_maps.py --group holdout --reveal-holdout-final`).
