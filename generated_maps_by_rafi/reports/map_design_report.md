# Map Design Report — 46-Map Stratified Suite (v2.0)

- **Engine Compatibility:** `skyfleet` v`2.1.0` (`max_ticks = 240`, `max_fleet_size = 14`, `1000 x 1000` continuous arena, `145–205` total orders per map).
- **Design Grounding:** Calibrated against all 4 official public scenarios (`pub_01`–`pub_04`), `Decode_the_Storm_Final_Round_Guide.pdf`, `decode-the-storm-strategy-development-plan.md`, and `decode-the-storm-engineering-spec.md` (§8 & §13).
- **Generator:** [`generator/generate_maps.py`](../generator/generate_maps.py) (100% deterministic, byte-for-byte reproducible seeds; zero modifications to `scenarios/` or `skyfleet/`).
- **Isolated Evaluator:** [`generator/evaluate_maps.py`](../generator/evaluate_maps.py) (keeps Development, Validation, Public, and sealed Holdout completely separated).

## 1. Exact Allocation Summary (46 Maps)

| Category | Challenge Focus | Development | Validation | Holdout | Total |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **A** | Difficult Geography & Route Optimization | 4 | 1 | 1 | **6** |
| **B** | Extreme Storms & Wind | 4 | 1 | 1 | **6** |
| **C** | No-Fly Zones & Complex Routes | 4 | 1 | 1 | **6** |
| **D** | Charging Scarcity & Blackouts | 4 | 1 | 1 | **6** |
| **E** | Perishable Cargo & Deadline Pressure | 4 | 1 | 1 | **6** |
| **F** | Reconnaissance & Hidden Orders | 4 | 1 | 1 | **6** |
| **G** | Fleet Coordination & Relay Challenges | 3 | 1 | 1 | **5** |
| **H** | Adversarial Edge Cases & Combined Difficulty | 3 | 1 | 1 | **5** |
| **Total** | **All 8 Challenge Categories** | **30** | **8** | **8** | **46** |

## 2. Design Principles & Realism Guards

1. **Strict Competition Order Envelope (`145–205`):** Every single map has `total_orders = visible_orders + hidden_orders` strictly inside `[145, 205]` (matching the official Final Round Guide).
2. **Public-Calibrated Distributions:** Order weights, priorities (`STANDARD 1x`, `URGENT 2x`, `CRITICAL 4x`), perishable decay rates (`0.020–0.048`), grace windows (`18–34t`), cross-hub assignment rates (`22%–72%`), and reward curves are directly anchored to measured `pub_01`–`pub_04` distributions.
3. **All 5 Biomes Covered:** Exercises `valley`, `coastal_gale`, `urban_night`, `mountain_frontier`, and `archipelago` (present in Viewer v2 assets but absent from public maps).
4. **Active Scouting Enforced (Cat F):** Every Category F recon zone center is placed `> 165 u` from all hubs (outside a docked Scout's `160 u` sensor radius) so controllers must genuinely dispatch and time recon flights.
5. **Explicit Engineering-Spec Edge Cases (Cat H):** Directly tests heavy austerity (`budget = 780` with no `<= 4.0 kg` Scout orders on `D29_H`), max density (`205` orders on `D28_H`), tick-0 active storm surge + wall reflection + short 6–8 tick warning leads + late spawns (`t = 232`) + hub-inside-NFZ + brief all-hubs-dark window (`D30_H`).
6. **Zero Hardcoded Leakage:** Unique deterministic seeds (`61xxxx` for Dev, `62xxxx` for Val, `63xxxx` for Holdout), disjoint scenario IDs (`D01`–`D30`, `V01`–`V08`, `H01`–`H08`), and separate directories/manifests.

## 3. Complete 46-Map Inventory

| ID | Group | Cat | Biome | Seed | Budget | Hubs (Pads) | Orders (Vis+Hid=Tot) | Heavy / Perish / CrossHub | Mean Dist | Storms (Surges) / NFZ / Blackouts |
| :--- | :--- | :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `D01_A_archipelago_long_hop` | development | A | `archipelago` | `610101` | 1050 | 4 (10) | 156+0=**156** | 39 / 43 / 149 | 617.3u | 1 (1) / 1 / 0 |
| `D02_A_diagonal_ridge_corridor` | development | A | `mountain_frontier` | `610102` | 1000 | 3 (8) | 152+0=**152** | 43 / 45 / 134 | 578.7u | 1 (0) / 1 / 0 |
| `D03_A_rim_depots_deep_basin` | development | A | `mountain_frontier` | `610103` | 1060 | 3 (7) | 154+0=**154** | 49 / 54 / 136 | 653.2u | 1 (1) / 1 / 0 |
| `D04_A_twin_valley_clusters` | development | A | `valley` | `610104` | 1020 | 5 (9) | 168+0=**168** | 45 / 50 / 160 | 523.3u | 1 (0) / 1 / 0 |
| `D05_B_twin_cyclone_corridor` | development | B | `coastal_gale` | `610201` | 1050 | 4 (10) | 156+0=**156** | 39 / 45 / 106 | 357.3u | 2 (2) / 0 / 0 |
| `D06_B_triple_squall_front` | development | B | `coastal_gale` | `610202` | 1050 | 3 (9) | 152+0=**152** | 44 / 42 / 87 | 349.2u | 3 (3) / 0 / 0 |
| `D07_B_gale_reversal_whiplash` | development | B | `coastal_gale` | `610203` | 1000 | 3 (8) | 154+0=**154** | 30 / 40 / 99 | 374.4u | 1 (2) / 0 / 0 |
| `D08_B_chained_ocean_surges` | development | B | `archipelago` | `610204` | 1040 | 4 (10) | 160+0=**160** | 43 / 43 / 114 | 385.8u | 2 (4) / 0 / 0 |
| `D09_C_central_barrier_nfz` | development | C | `urban_night` | `610301` | 1000 | 3 (8) | 156+0=**156** | 38 / 34 / 109 | 363.9u | 1 (0) / 3 / 0 |
| `D10_C_clockwork_lane_bans` | development | C | `urban_night` | `610302` | 1020 | 4 (8) | 160+0=**160** | 42 / 49 / 107 | 356.6u | 0 (0) / 4 / 0 |
| `D11_C_depot_ring_exclusions` | development | C | `valley` | `610303` | 1000 | 3 (9) | 152+0=**152** | 32 / 45 / 88 | 342.0u | 1 (0) / 3 / 0 |
| `D12_C_slalom_chokepoints` | development | C | `mountain_frontier` | `610304` | 1050 | 4 (10) | 164+0=**164** | 56 / 50 / 130 | 384.4u | 1 (0) / 3 / 0 |
| `D13_D_single_pad_bottleneck` | development | D | `urban_night` | `610401` | 1050 | 4 (4) | 166+0=**166** | 36 / 45 / 108 | 335.2u | 1 (0) / 0 / 1 |
| `D14_D_rolling_grid_blackouts` | development | D | `urban_night` | `610402` | 1020 | 3 (6) | 160+0=**160** | 41 / 51 / 92 | 340.0u | 0 (0) / 1 / 3 |
| `D15_D_overlapping_dual_outage` | development | D | `valley` | `610403` | 1000 | 3 (6) | 156+0=**156** | 36 / 45 / 97 | 354.8u | 1 (0) / 0 / 3 |
| `D16_D_austerity_pad_famine` | development | D | `coastal_gale` | `610404` | 820 | 3 (4) | 152+0=**152** | 40 / 42 / 93 | 342.0u | 1 (0) / 0 / 2 |
| `D17_E_cryo_cold_chain_blitz` | development | E | `urban_night` | `610501` | 1020 | 3 (6) | 172+0=**172** | 38 / 104 / 82 | 310.7u | 0 (0) / 1 / 1 |
| `D18_E_critical_sla_crunch` | development | E | `valley` | `610502` | 1050 | 3 (9) | 176+0=**176** | 36 / 101 / 93 | 315.4u | 1 (0) / 0 / 0 |
| `D19_E_medical_wave_surges` | development | E | `urban_night` | `610503` | 1000 | 4 (8) | 186+0=**186** | 50 / 106 / 118 | 310.8u | 0 (0) / 1 / 0 |
| `D20_E_long_range_cold_chain` | development | E | `mountain_frontier` | `610504` | 1080 | 3 (8) | 162+0=**162** | 51 / 96 / 140 | 512.6u | 1 (1) / 0 / 0 |
| `D21_F_opposite_corner_recon` | development | F | `archipelago` | `610601` | 1050 | 4 (10) | 148+10=**158** | 42 / 27 / 94 | 302.7u | 1 (0) / 0 / 0 |
| `D22_F_tri_sector_intel_sweep` | development | F | `mountain_frontier` | `610602` | 1050 | 3 (8) | 145+12=**157** | 37 / 53 / 86 | 316.8u | 0 (0) / 1 / 0 |
| `D23_F_narrow_window_recon` | development | F | `coastal_gale` | `610603` | 1020 | 3 (8) | 150+12=**162** | 33 / 46 / 76 | 314.9u | 1 (0) / 0 / 0 |
| `D24_F_heavy_hidden_supply` | development | F | `valley` | `610604` | 1080 | 3 (8) | 146+12=**158** | 37 / 43 / 74 | 308.5u | 0 (0) / 1 / 0 |
| `D25_G_central_hub_and_spoke` | development | G | `mountain_frontier` | `610701` | 1100 | 4 (9) | 166+0=**166** | 57 / 54 / 159 | 435.6u | 1 (0) / 0 / 0 |
| `D26_G_heavy_freight_surge` | development | G | `valley` | `610702` | 1100 | 3 (9) | 156+0=**156** | 78 / 37 / 88 | 342.7u | 0 (0) / 1 / 1 |
| `D27_G_linear_relay_spine` | development | G | `archipelago` | `610703` | 1080 | 4 (10) | 162+0=**162** | 49 / 51 / 156 | 526.0u | 1 (1) / 0 / 0 |
| `D28_H_all_hazards_oversubscribed` | development | H | `urban_night` | `610801` | 1000 | 4 (8) | 195+10=**205** | 49 / 99 / 136 | 373.7u | 2 (2) / 3 / 2 |
| `D29_H_austerity_heavy_gale` | development | H | `coastal_gale` | `610802` | 780 | 3 (5) | 180+6=**186** | 63 / 73 / 111 | 381.6u | 1 (1) / 1 / 2 |
| `D30_H_edge_cases_rule_stress` | development | H | `archipelago` | `610803` | 950 | 5 (8) | 162+8=**170** | 37 / 60 / 126 | 402.3u | 1 (2) / 2 / 5 |
| `V01_A_archipelago_strait_hops` | validation | A | `archipelago` | `620101` | 1030 | 4 (9) | 158+0=**158** | 44 / 39 / 141 | 559.3u | 1 (1) / 1 / 0 |
| `V02_B_crosswind_tempest_lanes` | validation | B | `coastal_gale` | `620201` | 1030 | 3 (8) | 156+0=**156** | 32 / 44 / 101 | 376.5u | 2 (2) / 0 / 0 |
| `V03_C_double_lockdown_grid` | validation | C | `urban_night` | `620301` | 1010 | 3 (8) | 158+0=**158** | 46 / 41 / 89 | 354.5u | 1 (0) / 3 / 0 |
| `V04_D_cascading_brownouts` | validation | D | `urban_night` | `620401` | 950 | 3 (4) | 158+0=**158** | 38 / 49 / 95 | 356.8u | 0 (0) / 0 / 3 |
| `V05_E_perishable_rush_waves` | validation | E | `urban_night` | `620501` | 1020 | 3 (6) | 178+0=**178** | 55 / 110 / 98 | 318.5u | 0 (0) / 1 / 0 |
| `V06_F_dual_perimeter_recon` | validation | F | `archipelago` | `620601` | 1040 | 3 (8) | 148+12=**160** | 38 / 41 / 77 | 303.7u | 1 (0) / 0 / 0 |
| `V07_G_corridor_trunk_relay` | validation | G | `archipelago` | `620701` | 1080 | 3 (8) | 160+0=**160** | 81 / 46 / 140 | 489.7u | 0 (0) / 1 / 0 |
| `V08_H_full_spectrum_gauntlet` | validation | H | `coastal_gale` | `620801` | 960 | 4 (7) | 184+8=**192** | 61 / 72 / 138 | 406.1u | 1 (1) / 2 / 2 |
| `H01_A_perimeter_ridge_basin` | holdout | A | `mountain_frontier` | `630101` | 990 | 3 (8) | 160+0=**160** | 35 / 42 / 143 | 614.0u | 1 (1) / 1 / 0 |
| `H02_B_cyclone_triad_gales` | holdout | B | `coastal_gale` | `630201` | 1010 | 4 (10) | 162+0=**162** | 41 / 47 / 107 | 370.6u | 3 (3) / 0 / 0 |
| `H03_C_labyrinth_airspace` | holdout | C | `urban_night` | `630301` | 1000 | 4 (10) | 162+0=**162** | 37 / 50 / 122 | 387.9u | 1 (0) / 4 / 0 |
| `H04_D_dark_grid_rationing` | holdout | D | `urban_night` | `630401` | 970 | 4 (5) | 164+0=**164** | 49 / 58 / 105 | 341.0u | 1 (0) / 0 / 4 |
| `H05_E_thermal_deadline_storm` | holdout | E | `urban_night` | `630501` | 1000 | 4 (8) | 184+0=**184** | 43 / 124 / 99 | 307.2u | 1 (0) / 0 / 1 |
| `H06_F_blind_tri_recon_ops` | holdout | F | `mountain_frontier` | `630601` | 1050 | 4 (10) | 145+15=**160** | 36 / 42 / 100 | 324.9u | 0 (0) / 1 / 0 |
| `H07_G_radial_feeder_network` | holdout | G | `mountain_frontier` | `630701` | 1060 | 5 (10) | 166+0=**166** | 80 / 43 / 165 | 459.5u | 1 (0) / 0 / 0 |
| `H08_H_unseen_apex_stress` | holdout | H | `urban_night` | `630801` | 940 | 4 (7) | 188+10=**198** | 57 / 96 / 138 | 410.4u | 2 (2) / 2 / 2 |

## 4. Isolated Evaluation Commands

```bash
# Regenerate all 46 maps & manifests deterministically
python3 generated_maps_by_rafi/generator/generate_maps.py

# Verify all 10 acceptance criteria & byte-for-byte determinism
python3 generated_maps_by_rafi/generator/evaluate_maps.py --verify-suite

# Development (30 maps) — frequent iteration & debugging
python3 generated_maps_by_rafi/generator/evaluate_maps.py --group development --bot bot.py

# Validation (8 maps) — aggregate version comparison (avoid per-map overfitting)
python3 generated_maps_by_rafi/generator/evaluate_maps.py --group validation --bot bot.py

# Holdout (8 maps) — SEALED sanity check (load, completion, CPU, determinism only)
python3 generated_maps_by_rafi/generator/evaluate_maps.py --group holdout --bot bot.py --determinism

# Dedicated final generalization reveal ONLY (explicit opt-in)
python3 generated_maps_by_rafi/generator/evaluate_maps.py --group holdout --reveal-holdout-final --bot bot.py

# Native Viewer v2 / run.py replay inspection for any generated Development map
python3 run.py --scenario generated_maps_by_rafi/development/D01_A_archipelago_long_hop.json --view
```
