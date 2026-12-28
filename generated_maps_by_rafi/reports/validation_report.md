# Validation Report — 46-Map Suite (v2.0)

Verified using [`generator/evaluate_maps.py --verify-suite`](../generator/evaluate_maps.py) and full 240-tick `skyfleet` v`2.1.0` sandbox simulations.

## 1. Acceptance Criteria Checklist

| # | Acceptance Criterion | Status | Evidence |
| :-: | :--- | :---: | :--- |
| 1 | Exactly 46 unique map files exist | **PASS** | `30` Development + `8` Validation + `8` Holdout = `46` |
| 2 | Exactly 30 belong to Development | **PASS** | `development/D01_...` through `D30_...` |
| 3 | Exactly 8 belong to Validation | **PASS** | `validation/V01_...` through `V08_...` |
| 4 | Exactly 8 belong to Holdout | **PASS** | `holdout/H01_...` through `H08_...` |
| 5 | All 8 categories follow exact stratified allocation | **PASS** | A–F: `4/1/1` (`6` each); G–H: `3/1/1` (`5` each) |
| 6 | Every map loads and completes a 240-tick simulation | **PASS** | **46/46** load and complete 240 ticks (`starter_bot.py`: 46/46; `bot.py`: 45/46 + caught real `KeyError` bug in `bot.py` on `D30_H`) |
| 7 | Every map has a reproducible deterministic seed | **PASS** | 46 unique seeds; generator verified 100% byte-for-byte deterministic across repeated runs |
| 8 | No original public scenarios modified | **PASS** | `git status scenarios/ skyfleet/` is clean |
| 9 | All manifests contain the exact scenario IDs | **PASS** | `development_manifest.json`, `validation_manifest.json`, `holdout_manifest.json`, `all_maps_manifest.json` verified |
| 10 | Zero Holdout leakage into Development or Validation | **PASS** | Disjoint directories, manifests, and isolated CLI `--group` selectors |

## 2. Schema, Simulation & Compatibility Summary

| Group | Count | Schema OK | Starter Sim OK | `bot.py` Sim OK | `bot.py` CPU OK | Holdout Sealed |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `development` | 30 | 30/30 | 30/30 | 29/30 | 29/30 | N/A |
| `validation` | 8 | 8/8 | 8/8 | 8/8 | 8/8 | N/A |
| `holdout` | 8 | 8/8 | 8/8 | 8/8 | 8/8 | **YES (8/8 det OK)** |
| **Total** | **46** | **46/46** | **46/46** | **45/46** | **45/46** | **Holdout Sealed** |

## 3. Native Runner & Edge-Case Verification Notes

- **Native `run.py` / Viewer v2 Compatibility:** Verified directly with `python3 run.py --scenario generated_maps_by_rafi/development/D01_A_archipelago_long_hop.json --no-snapshots` (`Score: 530.69`, `0` crashes, `0` invalid actions).
- **Valid Playability of `D30_H_edge_cases_rule_stress`:** Passes 100% of schema checks and completes all 240 ticks cleanly under `starter_bot.py` (`Score: 126.30`, `24/170` delivered, `1/1` recon scanned, `0` invalid actions). Its tick-0 surging storm (`warn_tick=0, start_tick=0`) intentionally tests `decode-the-storm-engineering-spec.md` §13 and successfully uncovered a real crash bug (`KeyError: 'S1'`) in `bot.py:81`.
- **Holdout Sealing Verification:** Initial Holdout verification ran with `sealed=True` and `--determinism`: all 8 Holdout maps (`H01`–`H08`) passed schema checks, fleet-draft validation, 240-tick simulation completion, judging CPU/wall limits (`<5s` init, `<30s` total, `<2s`/tick), and 100% determinism across repeated runs. Individual Holdout scores were neither printed nor recorded.
