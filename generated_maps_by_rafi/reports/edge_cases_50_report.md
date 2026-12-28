# Complex Edge & Boundary Suite Report — 50 Additional Maps (`E01`–`E50`)

- **Location:** `generated_maps_by_rafi/edge_cases_50/` (added alongside the intact 46-map D/V/H core suite -> **96 unique maps total**).
- **Generator:** [`generator/generate_edge_maps_50.py`](../generator/generate_edge_maps_50.py) (100% deterministic, unique seeds `710101`–`711005`, zero collisions with `D01`–`D30`, `V01`–`V08`, or `H01`–`H08`).
- **Manifest:** [`manifests/edge_cases_50_manifest.json`](../manifests/edge_cases_50_manifest.json) (and indexed in [`manifests/all_maps_manifest.json`](../manifests/all_maps_manifest.json)).
- **Design Goal:** Maximize realistic competition complexity (`145–205` orders, `240` ticks, `1000 x 1000` arena, real `skyfleet` v`2.1.0` physics & scoring) while thoroughly testing engine edge cases and boundary conditions so scores reflect genuine championship performance.

## 1. Aggregate Benchmark Summary (`E01`–`E50`)

| Controller | Completed | Mean | Min | Max | `0.7*Mean + 0.3*Min` | 7-Map Bootstrap | Crashes | NFZ Hits | Invalid | Recon | Max CPU | Max Tick |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Starter (`b1cb0b7`) | 50/50 | 83.56 | 20.91 | 217.19 | **64.77** | 67.82 | 428 | 234 | 0 | 16/29 | 0.01s | 3ms |
| `bot.py` (`0ab01ba`) | 50/50 | 496.69 | 310.12 | 655.01 | **440.72** | **470.03** | **0** | 3 | 0 | **29/29** | 22.24s | 1422ms |

## 2. Ten Edge & Boundary Families Breakdown

| Family | Focus | Maps | Starter Mean | `bot.py` Mean | `bot.py` Min | Crashes | NFZ Hits | Max CPU |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **F01** | Map-Boundary, Coordinate Clamping & Corner-Wind Physics | 5 | 55.5 | **496.4** | 452.4 | 0 | 3 | 7.43s |
| **F02** | Battery Knife-Edge, Exact-Zero Landing & Doorstep-Abort Traps | 5 | 59.5 | **432.6** | 310.1 | 0 | 0 | 11.39s |
| **F03** | NFZ Boundary Geometry, Moving-Scissors & Hub-Overlap Closures | 5 | 65.6 | **498.1** | 416.4 | 0 | 0 | 15.06s |
| **F04** | Charging Pad Auction, Tie-Breaking & Blackout Boundary Cases | 5 | 107.1 | **505.1** | 460.0 | 0 | 0 | 4.63s |
| **F05** | Weight Cliffs, Payload Packing & Budget Boundary Extremes | 5 | 120.2 | **526.7** | 428.8 | 0 | 0 | 20.92s |
| **F06** | Perishable Freshness Floor, Early-Bonus & Deadline Boundaries | 5 | 118.5 | **486.9** | 430.6 | 0 | 0 | 6.87s |
| **F07** | Recon Timing, Sensor-Radius Geometry & Hidden-Order Boundaries | 5 | 130.4 | **582.0** | 549.5 | 0 | 0 | 22.24s |
| **F08** | Multi-Hub Coordination, Counterflow & Relay Boundaries | 5 | 48.6 | **441.8** | 410.6 | 0 | 0 | 12.02s |
| **F09** | Extreme Weather Couplings, Storm-Over-Hub & Wind Oscillations | 5 | 67.5 | **533.9** | 485.1 | 0 | 0 | 20.47s |
| **F10** | Real-Score Championship Gauntlets & Combinatorial Stress | 5 | 62.8 | **463.4** | 415.7 | 0 | 0 | 17.13s |

## 3. Hardest Real-Score Maps & Diagnostic Hotspots (`bot.py` `0ab01ba`)

### Lowest-Scoring Complex Maps (Highest Score-Gain Opportunity)

| Rank | Scenario ID | Family | Score | Deliv | Eff | Key Challenge |
| :-: | :--- | :---: | :---: | :---: | :---: | :--- |
| 1 | `E07_heavy_return_knife_edge` | F02 | **310.12** | 22/160 | 49.2 | Heavy payloads (8-15.6kg) flown downwind out to 320-480u against 19u headwind returns. |
| 2 | `E10_asymmetric_wind_trap_basin` | F02 | **400.10** | 41/162 | 88.4 | Relentless 21u/t one-way eastward gale until a violent late reversal at tick 195. |
| 3 | `E40_split_weight_hub_specialization` | F08 | **410.59** | 47/168 | 95.3 | H1 spawns light perishable CRITICALs (<=3.8kg), H2 only Heavy freight (8-15.2kg), H3 only Runner cargo (4.1-7.4kg). |
| 4 | `E36_monopoly_feeder_85pct` | F08 | **411.55** | 45/175 | 92.7 | 85% of 175 orders spawn at western hub H1 while 3 eastern forward hubs serve as recharge/relay stations. |
| 5 | `E50_championship_omega_all_mechanics` | F10 | **415.70** | 66/200 | 112.9 | Ultimate realistic 200-order Final Round crucible combining every engine mechanic simultaneously. |
| 6 | `E11_nfz_edge_20u_razor` | F03 | **416.38** | 75/166 | 110.5 | High-value CRITICALs 6-18.5u inside NFZ rims (deliverable from outside!) mixed with deep bait drops. |
| 7 | `E22_ultra_austerity_budget_550` | F05 | **428.83** | 53/158 | 105.9 | Extreme low budget boundary (550 credits -> 4-6 drones max) with 158 orders and rolling outages. |
| 8 | `E29_siren_bait_decoy_orders` | F06 | **430.64** | 82/172 | 110.6 | 25% lucrative distant (>620u) CRITICAL bait traps with near-impossible deadlines mixed with solid mid-range orders. |

### Residual NFZ Hits & CPU Hotspots

- **Maps with NFZ violations:** `E03_dock_radius_edge_drops` (3 hits)
- **Top 5 CPU-heavy maps:** `E32_scout_only_nfz_ring_recon` (22.24s, max tick 1422ms), `E23_fleet_cap_14_budget_1250` (20.92s, max tick 748ms), `E41_stalled_storm_over_main_hub` (20.47s, max tick 553ms), `E42_converging_pincer_cyclones` (17.84s, max tick 696ms), `E44_quad_storm_archipelago_weave` (17.34s, max tick 429ms)

## 4. Complete 50-Map Results Table (`E01`–`E50`)

| ID | Fam | Biome | Budget | Orders | Starter | `bot.py` | Val | SLA | Eff | Safe | Early | Deliv | Recon | Cr | NFZ | CPU | MaxT |
| :--- | :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `E01_boundary_wall_clamp_drops` | F01 | `coastal_gale` | 1020 | 165 | 72.3 | **489.7** | 165.3 | 83.6 | 109.0 | 125.0 | +6.8 | 69/165 | 0/0 | 0 | 0 | 4.94s | 136ms |
| `E02_corner_fortress_pinball` | F01 | `archipelago` | 1060 | 162 | 25.6 | **452.4** | 139.9 | 72.0 | 109.2 | 125.0 | +6.3 | 48/162 | 0/0 | 0 | 0 | 7.43s | 184ms |
| `E03_dock_radius_edge_drops` | F01 | `urban_night` | 1000 | 170 | 90.2 | **539.1** | 204.4 | 107.0 | 112.3 | 106.2 | +9.2 | 93/170 | 0/0 | 0 | 3 | 5.94s | 291ms |
| `E04_exact_diagonal_max_span` | F01 | `mountain_frontier` | 1080 | 164 | 52.7 | **505.6** | 169.0 | 89.7 | 113.2 | 125.0 | +8.7 | 60/164 | 0/0 | 0 | 0 | 5.21s | 163ms |
| `E05_perimeter_strip_corridor` | F01 | `valley` | 1040 | 166 | 36.8 | **495.3** | 161.6 | 85.1 | 116.6 | 125.0 | +6.9 | 76/166 | 0/0 | 0 | 0 | 6.98s | 211ms |
| `E06_doorstep_storm_edge_trap` | F02 | `coastal_gale` | 1020 | 168 | 42.8 | **455.1** | 144.2 | 75.6 | 103.7 | 125.0 | +6.6 | 65/168 | 0/0 | 0 | 0 | 6.55s | 211ms |
| `E07_heavy_return_knife_edge` | F02 | `mountain_frontier` | 1060 | 160 | 41.2 | **310.1** | 84.7 | 47.1 | 49.2 | 125.0 | +4.2 | 22/160 | 0/0 | 0 | 0 | 2.16s | 62ms |
| `E08_late_surge_ambush_returns` | F02 | `coastal_gale` | 1000 | 164 | 99.5 | **518.1** | 181.3 | 93.5 | 111.0 | 125.0 | +7.3 | 77/164 | 0/0 | 0 | 0 | 11.39s | 270ms |
| `E09_hover_endgame_boundary` | F02 | `urban_night` | 1020 | 178 | 56.9 | **479.4** | 156.3 | 83.9 | 108.4 | 125.0 | +5.8 | 78/178 | 0/0 | 0 | 0 | 2.66s | 55ms |
| `E10_asymmetric_wind_trap_basin` | F02 | `coastal_gale` | 1000 | 162 | 57.1 | **400.1** | 120.8 | 62.1 | 88.4 | 125.0 | +3.8 | 41/162 | 0/0 | 0 | 0 | 9.14s | 314ms |
| `E11_nfz_edge_20u_razor` | F03 | `urban_night` | 1020 | 166 | 34.7 | **416.4** | 122.5 | 53.9 | 110.5 | 125.0 | +4.5 | 75/166 | 0/0 | 0 | 0 | 8.65s | 198ms |
| `E12_hub_enveloped_nfz_cycle` | F03 | `urban_night` | 1040 | 164 | 82.8 | **518.7** | 185.1 | 94.2 | 106.8 | 125.0 | +7.7 | 81/164 | 0/0 | 0 | 0 | 6.45s | 123ms |
| `E13_scissors_nfz_storm_pinch` | F03 | `coastal_gale` | 1040 | 168 | 46.1 | **491.4** | 169.1 | 82.1 | 110.5 | 125.0 | +4.7 | 80/168 | 0/0 | 0 | 0 | 15.06s | 688ms |
| `E14_overlapping_quad_lockdown` | F03 | `urban_night` | 1030 | 170 | 75.3 | **479.8** | 159.6 | 79.5 | 111.0 | 125.0 | +4.7 | 68/170 | 0/0 | 0 | 0 | 9.00s | 336ms |
| `E15_short_lead_nfz_ambush` | F03 | `valley` | 1010 | 162 | 89.0 | **584.0** | 222.2 | 117.2 | 109.4 | 125.0 | +10.2 | 87/162 | 0/0 | 0 | 0 | 6.98s | 175ms |
| `E16_single_pad_hyper_contention` | F04 | `urban_night` | 1120 | 178 | 142.7 | **522.6** | 188.5 | 94.0 | 108.0 | 125.0 | +7.2 | 89/178 | 0/0 | 0 | 0 | 4.55s | 92ms |
| `E17_tick0_blackout_cold_start` | F04 | `urban_night` | 1020 | 166 | 123.9 | **460.0** | 153.1 | 69.6 | 106.9 | 125.0 | +5.4 | 70/166 | 0/0 | 0 | 0 | 2.08s | 76ms |
| `E18_total_eclipse_blackout_pulse` | F04 | `valley` | 1040 | 170 | 95.4 | **508.7** | 180.3 | 87.9 | 108.4 | 125.0 | +7.1 | 86/170 | 0/0 | 0 | 0 | 2.39s | 57ms |
| `E19_blackout_plus_nfz_squeeze` | F04 | `urban_night` | 1000 | 164 | 116.1 | **512.5** | 177.9 | 91.3 | 110.6 | 125.0 | +7.7 | 81/164 | 0/0 | 0 | 0 | 3.55s | 85ms |
| `E20_six_hub_micro_pad_mesh` | F04 | `archipelago` | 1080 | 174 | 57.5 | **521.6** | 188.3 | 92.5 | 110.2 | 125.0 | +5.7 | 76/174 | 0/0 | 0 | 0 | 4.63s | 144ms |
| `E21_exact_weight_cliff_4_0_and_7_5` | F05 | `valley` | 1040 | 168 | 100.0 | **576.5** | 215.8 | 114.4 | 111.7 | 125.0 | +9.6 | 87/168 | 0/0 | 0 | 0 | 3.56s | 122ms |
| `E22_ultra_austerity_budget_550` | F05 | `coastal_gale` | 550 | 158 | 172.0 | **428.8** | 132.1 | 61.5 | 105.9 | 125.0 | +4.3 | 53/158 | 0/0 | 0 | 0 | 2.01s | 49ms |
| `E23_fleet_cap_14_budget_1250` | F05 | `urban_night` | 1250 | 205 | 83.9 | **563.9** | 211.2 | 109.5 | 109.0 | 125.0 | +9.2 | 111/205 | 2/2 | 0 | 0 | 20.92s | 748ms |
| `E24_all_heavy_freight_corridor` | F05 | `mountain_frontier` | 1100 | 160 | 27.9 | **432.1** | 125.5 | 67.5 | 108.3 | 125.0 | +5.8 | 46/160 | 1/1 | 0 | 0 | 0.84s | 37ms |
| `E25_micro_parcel_batch_frenzy` | F05 | `valley` | 960 | 200 | 217.2 | **632.1** | 258.4 | 137.7 | 101.4 | 125.0 | +9.7 | 126/200 | 0/0 | 0 | 0 | 16.42s | 536ms |
| `E26_razor_sla_zero_grace_trap` | F06 | `urban_night` | 1040 | 176 | 124.7 | **500.9** | 174.3 | 93.0 | 101.8 | 125.0 | +6.8 | 80/176 | 0/0 | 0 | 0 | 2.10s | 39ms |
| `E27_rapid_cryo_decay_060` | F06 | `urban_night` | 1020 | 174 | 181.4 | **434.3** | 132.8 | 65.3 | 105.8 | 125.0 | +5.4 | 94/174 | 0/0 | 0 | 0 | 2.67s | 70ms |
| `E28_early_bonus_critical_goldmine` | F06 | `valley` | 1040 | 170 | 149.0 | **586.2** | 223.8 | 120.9 | 106.1 | 125.0 | +10.4 | 97/170 | 0/0 | 0 | 0 | 6.42s | 196ms |
| `E29_siren_bait_decoy_orders` | F06 | `mountain_frontier` | 1020 | 172 | 20.9 | **430.6** | 130.3 | 60.1 | 110.6 | 125.0 | +4.6 | 82/172 | 0/0 | 0 | 0 | 6.87s | 187ms |
| `E30_two_tsunami_peaks_and_lull` | F06 | `urban_night` | 1020 | 180 | 116.6 | **482.6** | 163.8 | 79.1 | 108.2 | 125.0 | +6.5 | 78/180 | 0/0 | 0 | 0 | 2.95s | 98ms |
| `E31_four_quadrant_recon_race` | F07 | `archipelago` | 1060 | 184 | 174.5 | **549.5** | 205.3 | 105.3 | 106.8 | 125.0 | +7.0 | 99/184 | 4/4 | 0 | 0 | 10.40s | 431ms |
| `E32_scout_only_nfz_ring_recon` | F07 | `urban_night` | 1040 | 166 | 32.9 | **559.4** | 211.7 | 108.3 | 106.9 | 125.0 | +7.5 | 89/166 | 2/2 | 0 | 0 | 22.24s | 1422ms |
| `E33_micro_window_flash_recon` | F07 | `coastal_gale` | 1050 | 168 | 160.3 | **655.0** | 269.1 | 140.2 | 110.1 | 125.0 | +10.5 | 105/168 | 3/3 | 0 | 0 | 3.77s | 111ms |
| `E34_late_recon_anchor_trap` | F07 | `mountain_frontier` | 1060 | 168 | 161.8 | **591.1** | 229.6 | 120.5 | 106.6 | 125.0 | +9.5 | 89/168 | 2/2 | 0 | 0 | 1.83s | 38ms |
| `E35_docked_vs_remote_hybrid_recon` | F07 | `archipelago` | 1040 | 168 | 122.4 | **554.9** | 206.9 | 110.4 | 104.4 | 125.0 | +8.2 | 88/168 | 3/3 | 0 | 0 | 9.76s | 314ms |
| `E36_monopoly_feeder_85pct` | F08 | `mountain_frontier` | 1080 | 175 | 32.2 | **411.6** | 122.8 | 68.0 | 92.7 | 125.0 | +3.0 | 45/175 | 0/0 | 0 | 0 | 12.02s | 404ms |
| `E37_counterflow_dual_monopoly` | F08 | `archipelago` | 1060 | 164 | 36.6 | **445.8** | 127.3 | 68.8 | 120.3 | 125.0 | +4.4 | 49/164 | 0/0 | 0 | 0 | 9.03s | 292ms |
| `E38_island_chain_forced_refuel` | F08 | `archipelago` | 1080 | 162 | 23.7 | **476.1** | 154.3 | 84.8 | 106.7 | 125.0 | +5.2 | 48/162 | 0/0 | 0 | 0 | 7.25s | 187ms |
| `E39_hub_isolation_dynamic_shift` | F08 | `valley` | 1040 | 170 | 101.8 | **465.0** | 148.7 | 81.2 | 104.8 | 125.0 | +5.4 | 53/170 | 0/0 | 0 | 0 | 7.26s | 371ms |
| `E40_split_weight_hub_specialization` | F08 | `urban_night` | 1080 | 168 | 48.6 | **410.6** | 121.5 | 65.1 | 95.3 | 125.0 | +3.7 | 47/168 | 0/0 | 0 | 0 | 7.61s | 264ms |
| `E41_stalled_storm_over_main_hub` | F09 | `coastal_gale` | 1040 | 164 | 55.2 | **485.1** | 167.1 | 90.1 | 95.1 | 125.0 | +7.7 | 62/164 | 0/0 | 0 | 0 | 20.47s | 553ms |
| `E42_converging_pincer_cyclones` | F09 | `coastal_gale` | 1050 | 166 | 48.5 | **526.2** | 189.6 | 99.3 | 106.6 | 125.0 | +5.7 | 85/166 | 0/0 | 0 | 0 | 17.84s | 696ms |
| `E43_hyper_wind_oscillation_12shifts` | F09 | `coastal_gale` | 1030 | 162 | 131.1 | **614.5** | 244.8 | 126.1 | 108.7 | 125.0 | +9.9 | 93/162 | 0/0 | 0 | 0 | 8.08s | 279ms |
| `E44_quad_storm_archipelago_weave` | F09 | `archipelago` | 1060 | 164 | 44.6 | **510.4** | 181.1 | 89.4 | 108.4 | 125.0 | +6.6 | 73/164 | 0/0 | 0 | 0 | 17.34s | 429ms |
| `E45_tick0_triple_hazard_shock` | F09 | `urban_night` | 1020 | 172 | 58.1 | **533.2** | 194.0 | 98.1 | 108.9 | 125.0 | +7.2 | 90/172 | 1/1 | 0 | 0 | 12.13s | 518ms |
| `E46_combinatorial_205_dense_gauntlet` | F10 | `urban_night` | 1200 | 205 | 116.5 | **529.4** | 195.1 | 92.1 | 110.8 | 125.0 | +6.3 | 103/205 | 2/2 | 0 | 0 | 17.13s | 676ms |
| `E47_championship_gale_cold_relay` | F10 | `coastal_gale` | 1020 | 185 | 30.2 | **450.7** | 136.6 | 73.8 | 111.0 | 125.0 | +4.3 | 66/185 | 2/2 | 0 | 0 | 16.02s | 769ms |
| `E48_championship_austerity_blackout_chaos` | F10 | `urban_night` | 840 | 178 | 59.6 | **443.4** | 137.7 | 67.2 | 109.3 | 125.0 | +4.2 | 62/178 | 2/2 | 0 | 0 | 9.18s | 518ms |
| `E49_championship_endgame_crunch_239` | F10 | `mountain_frontier` | 1050 | 190 | 72.6 | **478.0** | 158.7 | 76.5 | 110.9 | 125.0 | +6.9 | 81/190 | 2/2 | 0 | 0 | 8.75s | 291ms |
| `E50_championship_omega_all_mechanics` | F10 | `archipelago` | 980 | 200 | 34.8 | **415.7** | 112.9 | 59.5 | 112.9 | 125.0 | +5.4 | 66/200 | 3/3 | 0 | 0 | 13.31s | 731ms |

## 5. Evaluation & Regeneration Commands

```bash
# Regenerate the 50 complex edge/boundary maps deterministically
python3 generated_maps_by_rafi/generator/generate_edge_maps_50.py

# Verify all 96 maps (46 core D/V/H + 50 edge_cases_50), uniqueness, and determinism
python3 generated_maps_by_rafi/generator/evaluate_maps.py --verify-suite

# Evaluate a controller across all 50 edge & boundary maps
python3 generated_maps_by_rafi/generator/evaluate_maps.py --group edge_cases_50 --bot bot.py

# Inspect any edge-case map visually in Viewer v2
python3 run.py --scenario generated_maps_by_rafi/edge_cases_50/E50_championship_omega_all_mechanics.json --view
```
