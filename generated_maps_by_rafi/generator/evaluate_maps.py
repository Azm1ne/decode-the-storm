#!/usr/bin/env python3
"""Isolated evaluation & integrity CLI for the 46-map Decode the Storm suite.

Enforces strict separation between Development (30), Validation (8), Public (4),
and Holdout (8, SEALED by default):

Examples:
  # Frequent iteration on the 30 Development maps:
  python3 generated_maps_by_rafi/generator/evaluate_maps.py --group development --bot bot.py

  # Version comparison on the 8 Validation maps (aggregate-focused by default):
  python3 generated_maps_by_rafi/generator/evaluate_maps.py --group validation --bot bot.py

  # Initial / sanity check on the 8 Holdout maps (SEALED: verifies load & completion only):
  python3 generated_maps_by_rafi/generator/evaluate_maps.py --group holdout --bot bot.py

  # Dedicated final generalization evaluation (explicit opt-in to reveal Holdout scores):
  python3 generated_maps_by_rafi/generator/evaluate_maps.py --group holdout --reveal-holdout-final --bot bot.py

  # Full suite integrity verification (all 10 acceptance criteria):
  python3 generated_maps_by_rafi/generator/evaluate_maps.py --verify-suite
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import random
import statistics
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

SUITE_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = SUITE_DIR.parent
if str(REPO_DIR) not in sys.path:
    sys.path.insert(0, str(REPO_DIR))

import run as official_run
from skyfleet.engine import SimulationEngine
from skyfleet.scoring import aggregate_round_scores
from skyfleet.security import validate_bot_source
from skyfleet.validator import validate_fleet_draft

REQUIRED_KEYS = {
    "id",
    "name",
    "biome",
    "description",
    "seed",
    "max_ticks",
    "fleet_budget",
    "max_fleet_size",
    "default_fleet",
    "hubs",
    "storms",
    "wind_schedule",
    "no_fly_zones",
    "hub_blackouts",
    "recon_zones",
    "orders",
    "hidden_orders",
}
VALID_PRIORITIES = {"STANDARD", "URGENT", "CRITICAL"}
VALID_BIOMES = {"valley", "coastal_gale", "urban_night", "mountain_frontier", "archipelago"}
EXPECTED_ALLOCATION = {
    "A": {"development": 4, "validation": 1, "holdout": 1},
    "B": {"development": 4, "validation": 1, "holdout": 1},
    "C": {"development": 4, "validation": 1, "holdout": 1},
    "D": {"development": 4, "validation": 1, "holdout": 1},
    "E": {"development": 4, "validation": 1, "holdout": 1},
    "F": {"development": 4, "validation": 1, "holdout": 1},
    "G": {"development": 3, "validation": 1, "holdout": 1},
    "H": {"development": 3, "validation": 1, "holdout": 1},
}


def validate_scenario_schema(path: Path) -> list[str]:
    errs: list[str] = []
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return [f"invalid JSON: {exc}"]

    missing = REQUIRED_KEYS - set(d.keys())
    if missing:
        errs.append(f"missing keys: {sorted(missing)}")
        return errs
    if d["id"] != path.stem:
        errs.append(f"id '{d['id']}' != filename stem '{path.stem}'")
    if d["biome"] not in VALID_BIOMES:
        errs.append(f"invalid biome: {d['biome']}")
    if d["max_ticks"] != 240:
        errs.append(f"max_ticks={d['max_ticks']} != 240")
    if d["max_fleet_size"] != 14:
        errs.append(f"max_fleet_size={d['max_fleet_size']} != 14")

    hub_ids = {h["id"] for h in d["hubs"]}
    if len(hub_ids) != len(d["hubs"]) or not hub_ids:
        errs.append("empty or duplicate hub IDs")
    for h in d["hubs"]:
        if not (0.0 <= h["x"] <= 1000.0 and 0.0 <= h["y"] <= 1000.0):
            errs.append(f"hub {h['id']} out of bounds")
        if int(h["charge_pads"]) < 1:
            errs.append(f"hub {h['id']} has <1 charge pad")

    _, ferrs = validate_fleet_draft(d["default_fleet"], d["fleet_budget"], d["max_fleet_size"], hub_ids)
    if ferrs:
        errs.extend([f"default_fleet: {e}" for e in ferrs])

    total_orders = len(d["orders"]) + len(d["hidden_orders"])
    if not (145 <= total_orders <= 205):
        errs.append(f"total_orders={total_orders} outside [145, 205]")

    oids: set[str] = set()
    for o in d["orders"]:
        if o["id"] in oids:
            errs.append(f"duplicate order id {o['id']}")
        oids.add(o["id"])
        if o["hub_id"] not in hub_ids or o.get("origin_hub_id") not in hub_ids:
            errs.append(f"order {o['id']} bad hub")
        if o["priority"] not in VALID_PRIORITIES:
            errs.append(f"order {o['id']} bad priority")
        if not (0.0 <= o["x"] <= 1000.0 and 0.0 <= o["y"] <= 1000.0):
            errs.append(f"order {o['id']} out of bounds")
        if not (0 <= o["spawn_tick"] < o["deadline_tick"] < o["expire_tick"]):
            errs.append(f"order {o['id']} bad tick window")
        if not (0.5 <= o["weight"] <= 16.0):
            errs.append(f"order {o['id']} weight {o['weight']} outside [0.5, 16.0]")

    rz_ids = {rz["id"] for rz in d["recon_zones"]}
    for rz in d["recon_zones"]:
        if not (0.0 <= rz["x"] <= 1000.0 and 0.0 <= rz["y"] <= 1000.0):
            errs.append(f"recon {rz['id']} out of bounds")
        if not (0 <= rz["active_tick"] < rz["expire_tick"] <= 240):
            errs.append(f"recon {rz['id']} bad window")
    for ho in d["hidden_orders"]:
        if ho["id"] in oids:
            errs.append(f"duplicate hidden order id {ho['id']}")
        oids.add(ho["id"])
        if ho["recon_zone_id"] not in rz_ids:
            errs.append(f"hidden {ho['id']} unknown recon zone")
        if ho["hub_id"] not in hub_ids or ho.get("origin_hub_id") not in hub_ids:
            errs.append(f"hidden {ho['id']} unknown hub")
        if not (0.0 <= ho["x"] <= 1000.0 and 0.0 <= ho["y"] <= 1000.0):
            errs.append(f"hidden {ho['id']} out of bounds")
        if not (0 < ho["rel_deadline"] < ho["rel_expire"]):
            errs.append(f"hidden {ho['id']} bad rel window")
        if not (0.5 <= ho["weight"] <= 16.0):
            errs.append(f"hidden {ho['id']} weight {ho['weight']} outside [0.5, 16.0]")

    for s in d["storms"]:
        for sg in s.get("surges", []):
            if not (0 <= sg["warn_tick"] <= sg["start_tick"] < sg["end_tick"]):
                errs.append(f"storm {s['id']} bad surge window")
            if sg["surge_radius"] < s["radius"]:
                errs.append(f"storm {s['id']} surge_radius < base radius")
    for z in d["no_fly_zones"]:
        if not (0 <= z["warn_tick"] <= z["start_tick"] < z["end_tick"]):
            errs.append(f"nfz {z['id']} bad window")
    for b in d["hub_blackouts"]:
        if b["hub_id"] not in hub_ids:
            errs.append(f"blackout {b['id']} unknown hub")
        if not (0 <= b["warn_tick"] <= b["start_tick"] < b["end_tick"]):
            errs.append(f"blackout {b['id']} bad window")
    if not d["wind_schedule"] or d["wind_schedule"][0]["tick"] != 0:
        errs.append("wind_schedule must start at tick 0")
    return errs


def _eval_one(job: tuple[str, str, str, str, bool, bool]) -> dict[str, Any]:
    bot_str, scenario_str, group, category, sealed, check_det = job
    bot_path = Path(bot_str)
    sc_path = Path(scenario_str)
    schema_errs = validate_scenario_schema(sc_path)
    if schema_errs:
        return {
            "id": sc_path.stem,
            "group": group,
            "category": category,
            "schema_ok": False,
            "schema_errs": schema_errs,
            "sim_ok": False,
        }

    def run_once() -> tuple[dict[str, Any], float, float, float, dict[str, Any], list[dict[str, Any]]]:
        cls, _, mod, load_cpu_ms = official_run._load_controller_class(bot_path, sandboxed=True, suppress_output=True)
        res = official_run._run_single_scenario(
            cls,
            sc_path,
            record_replay=False,
            bot_mod=mod,
            load_cpu_ms=load_cpu_ms,
            suppress_output=True,
        )
        return (
            res["score"],
            res["init_cpu_ms"],
            res["cpu_total_ms"],
            res["max_tick_ms"],
            res["fleet_summary"],
            res["errors_sample"],
        )

    try:
        sc, init_cpu_ms, cpu_total_ms, max_tick_ms, fleet_summary, tick_errors = run_once()
        deterministic = True
        if check_det:
            sc2, _, _, _, _, _ = run_once()
            deterministic = (sc == sc2)
    except Exception as exc:
        return {
            "id": sc_path.stem,
            "group": group,
            "category": category,
            "schema_ok": True,
            "schema_errs": [],
            "sim_ok": False,
            "sim_err": f"{type(exc).__name__}: {exc}",
        }

    cpu_limit_ok = (
        init_cpu_ms <= official_run.MAX_INIT_CPU_MS
        and cpu_total_ms <= official_run.MAX_TOTAL_CPU_MS
        and max_tick_ms <= official_run.MAX_TICK_WALL_MS
    )
    st = sc["stats"]
    clean = (st["crashed_drones"] == 0 and st["invalid_actions"] == 0)

    out: dict[str, Any] = {
        "id": sc_path.stem,
        "group": group,
        "category": category,
        "schema_ok": True,
        "schema_errs": [],
        "sim_ok": True,
        "deterministic": deterministic,
        "cpu_limit_ok": cpu_limit_ok,
        "completed_cleanly": clean,
        "sealed": sealed,
    }
    if sealed:
        # Holdout scores remain strictly sealed unless explicitly revealed
        return out

    out.update(
        {
            "total_score": round(sc["total_score"], 2),
            "components": {k: round(v, 2) for k, v in sc["components"].items()},
            "delivered": st["delivered_orders"],
            "ontime": st["ontime_orders"],
            "late": st["late_orders"],
            "total_orders": st["total_orders"],
            "recon_scanned": st["recon_scanned"],
            "recon_total": st["recon_total"],
            "crashes": st["crashed_drones"],
            "nfz": st["nfz_violations"],
            "invalid": st["invalid_actions"],
            "eff_raw": st["efficiency_raw"],
            "coverage": st["coverage_factor"],
            "init_cpu_ms": round(init_cpu_ms, 2),
            "decide_cpu_s": round(cpu_total_ms / 1000.0, 2),
            "max_wall_ms": round(max_tick_ms, 1),
            "fleet": {
                "S": fleet_summary.get("SCOUT", 0),
                "R": fleet_summary.get("RUNNER", 0),
                "H": fleet_summary.get("HEAVY", 0),
                "cost": fleet_summary.get("total_cost", 0),
                "budget": fleet_summary.get("budget", 0),
            },
        }
    )
    return out


def bootstrap_7map_score(scores: list[float], draws: int = 2000, seed: int = 42) -> float:
    """Estimate expected 7-map private round score (0.7*Avg + 0.3*Min) per Engineering Spec §11."""
    if not scores:
        return 0.0
    rng = random.Random(seed)
    k = min(7, len(scores))
    vals = []
    for _ in range(draws):
        sample = rng.sample(scores, k)
        vals.append(0.70 * statistics.mean(sample) + 0.30 * min(sample))
    return round(statistics.mean(vals), 2)


def verify_suite() -> bool:
    """Verify all 10 final acceptance criteria automatically."""
    ok = True

    def check(cond: bool, msg: str) -> None:
        nonlocal ok
        tag = "PASS" if cond else "FAIL"
        print(f"[{tag}] {msg}")
        if not cond:
            ok = False

    dev_files = sorted((SUITE_DIR / "development").glob("*.json"))
    val_files = sorted((SUITE_DIR / "validation").glob("*.json"))
    hold_files = sorted((SUITE_DIR / "holdout").glob("*.json"))
    edge_files = sorted((SUITE_DIR / "edge_cases_50").glob("*.json"))

    check(len(dev_files) == 30, f"Development map count == 30 (got {len(dev_files)})")
    check(len(val_files) == 8, f"Validation map count == 8 (got {len(val_files)})")
    check(len(hold_files) == 8, f"Holdout map count == 8 (got {len(hold_files)})")
    check(len(dev_files) + len(val_files) + len(hold_files) == 46, "Core stratified D/V/H maps == 46")
    check(len(edge_files) == 50, f"Complex edge/boundary maps == 50 (got {len(edge_files)})")
    check(len(dev_files) + len(val_files) + len(hold_files) + len(edge_files) == 96, "Total unique maps == 96 (46 core + 50 edge)")

    dm = json.loads((SUITE_DIR / "manifests" / "development_manifest.json").read_text())
    vm = json.loads((SUITE_DIR / "manifests" / "validation_manifest.json").read_text())
    hm = json.loads((SUITE_DIR / "manifests" / "holdout_manifest.json").read_text())
    em = json.loads((SUITE_DIR / "manifests" / "edge_cases_50_manifest.json").read_text())
    am = json.loads((SUITE_DIR / "manifests" / "all_maps_manifest.json").read_text())

    dev_ids = [p.stem for p in dev_files]
    val_ids = [p.stem for p in val_files]
    hold_ids = [p.stem for p in hold_files]
    edge_ids = [p.stem for p in edge_files]

    check(dm["scenario_ids"] == dev_ids and dm["count"] == 30, "development_manifest.json matches development/ (30)")
    check(vm["scenario_ids"] == val_ids and vm["count"] == 8, "validation_manifest.json matches validation/ (8)")
    check(hm["scenario_ids"] == hold_ids and hm["count"] == 8 and hm["sealed_scores"] is True, "holdout_manifest.json matches holdout/ (8, sealed)")
    check(em["scenario_ids"] == edge_ids and em["count"] == 50, "edge_cases_50_manifest.json matches edge_cases_50/ (50)")
    check(am["total_maps"] == 96 and len(am["scenarios"]) == 96, "all_maps_manifest.json contains all 96 maps (46 core + 50 edge)")

    # Zero overlap / leakage
    check(not (set(hold_ids) & set(dev_ids)), "Zero Holdout leakage into Development")
    check(not (set(hold_ids) & set(val_ids)), "Zero Holdout leakage into Validation")
    check(not (set(hold_ids) & set(edge_ids)), "Zero Holdout leakage into edge_cases_50")
    check(not (set(dev_ids) & set(val_ids)), "Zero overlap between Development and Validation")
    check(len(set(dev_ids + val_ids + hold_ids + edge_ids)) == 96, "All 96 scenario IDs globally unique")

    # Core 46 category allocation + full 96 uniqueness & schema checks
    alloc = {c: {"development": 0, "validation": 0, "holdout": 0} for c in EXPECTED_ALLOCATION}
    seeds = set()
    hashes = set()
    all_schema_errs: list[str] = []
    for e in am["scenarios"]:
        if e["group"] in ("development", "validation", "holdout"):
            alloc[e["category"]][e["group"]] += 1
        seeds.add(e["seed"])
        hashes.add(e["sha256_16"])
        errs = validate_scenario_schema(SUITE_DIR / e["path"])
        if errs:
            all_schema_errs.append(f"{e['id']}: {errs}")

    check(alloc == EXPECTED_ALLOCATION, "Core 46 maps match exact 8-category stratified allocation")
    check(len(seeds) == 96, f"All 96 maps have unique deterministic seeds (got {len(seeds)})")
    check(len(hashes) == 96, f"All 96 maps have unique SHA-256 content hashes (got {len(hashes)})")
    check(not all_schema_errs, f"All 96 maps pass schema validation ({len(all_schema_errs)} errors)")
    for err in all_schema_errs[:10]:
        print("   ", err)

    # Check original pub_* scenarios and skyfleet/ untouched via git diff
    git_res = subprocess.run(
        ["git", "-C", str(REPO_DIR), "status", "--porcelain", "scenarios/pub_01_valley_ops.json", "scenarios/pub_02_gale_corridor.json", "scenarios/pub_03_cold_chain_surge.json", "scenarios/pub_04_frontier_relay.json", "skyfleet/"],
        capture_output=True,
        text=True,
        check=False,
    )
    check(git_res.stdout.strip() == "", "Original pub_* scenarios and skyfleet/ untouched")

    # Byte-for-byte regeneration determinism check across both generators
    before = {
        str(p.relative_to(SUITE_DIR)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(SUITE_DIR.rglob("*.json"))
    }
    subprocess.run([sys.executable, str(SUITE_DIR / "generator" / "generate_maps.py")], check=True, stdout=subprocess.DEVNULL)
    subprocess.run([sys.executable, str(SUITE_DIR / "generator" / "generate_edge_maps_50.py")], check=True, stdout=subprocess.DEVNULL)
    after = {
        str(p.relative_to(SUITE_DIR)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(SUITE_DIR.rglob("*.json"))
    }
    check(before == after, "Both generators are 100% byte-for-byte deterministic across repeated runs")

    return ok


def main() -> None:
    parser = argparse.ArgumentParser(description="Isolated evaluator for the 46-map Decode the Storm suite.")
    parser.add_argument(
        "--group",
        choices=["development", "validation", "holdout", "edge_cases_50", "public"],
        help="Scenario group to evaluate (strictly isolated; holdout is sealed by default).",
    )
    parser.add_argument("--bot", default="bot.py", help="Path to controller .py file (default: bot.py).")
    parser.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1), help="Parallel worker processes.")
    parser.add_argument("--per-map", action="store_true", help="Print per-map table for validation group.")
    parser.add_argument("--determinism", action="store_true", help="Run each scenario twice to verify 100%% determinism.")
    parser.add_argument(
        "--reveal-holdout-final",
        action="store_true",
        help="Explicit opt-in for dedicated final generalization evaluation on Holdout (reveals detailed Holdout scores).",
    )
    parser.add_argument("--json-out", type=str, default=None, help="Optional path to save evaluation JSON.")
    parser.add_argument("--verify-suite", action="store_true", help="Run full 46-map suite integrity verification.")
    args = parser.parse_args()

    if args.verify_suite:
        ok = verify_suite()
        if not args.group:
            sys.exit(0 if ok else 1)

    if not args.group:
        parser.error("Specify --group {development,validation,holdout,public} or --verify-suite.")

    bot_path = official_run._resolve_bot_path(args.bot)
    source = bot_path.read_text(encoding="utf-8-sig", errors="replace")
    sec_ok, sec_errs = validate_bot_source(source)
    if not sec_ok or sec_errs:
        print(f"[FAIL] AST security check failed for {bot_path}:")
        for e in sec_errs:
            print("  -", e)
        sys.exit(1)

    sealed = (args.group == "holdout" and not args.reveal_holdout_final)
    jobs: list[tuple[str, str, str, str, bool, bool]] = []

    if args.group == "public":
        for p in official_run._list_all_scenarios():
            if not p.name.startswith("pub_"):
                continue
            jobs.append((str(bot_path), str(p), "public", "PUB", False, args.determinism))
    else:
        manifest = json.loads((SUITE_DIR / "manifests" / f"{args.group}_manifest.json").read_text())
        for e in manifest["scenarios"]:
            jobs.append((str(bot_path), str(SUITE_DIR / e["path"]), args.group, e["category"], sealed, args.determinism))

    t0 = time.perf_counter()
    with ProcessPoolExecutor(max_workers=max(1, args.workers)) as pool:
        results = list(pool.map(_eval_one, jobs))
    elapsed = time.perf_counter() - t0

    print(f"=== Group: {args.group.upper()} ({len(results)} maps) | Bot: {bot_path.name} | Wall: {elapsed:.1f}s ===")
    sim_ok = sum(1 for r in results if r["sim_ok"])
    cpu_ok = sum(1 for r in results if r.get("cpu_limit_ok"))
    det_ok = sum(1 for r in results if r.get("deterministic"))
    clean_ok = sum(1 for r in results if r.get("completed_cleanly"))

    if sealed:
        print(f"[SEALED HOLDOUT CHECK] schema_ok={sum(1 for r in results if r['schema_ok'])}/{len(results)} "
              f"sim_ok={sim_ok}/{len(results)} cpu_ok={cpu_ok}/{len(results)} det_ok={det_ok}/{len(results)} "
              f"clean={clean_ok}/{len(results)}")
        print("Detailed Holdout scores are SEALED. Pass --reveal-holdout-final only for dedicated final evaluation.")
    else:
        show_table = (args.group in ("development", "edge_cases_50", "public") or args.per_map or args.reveal_holdout_final)
        if show_table:
            print(f"{'Scenario ID':34s} {'Cat':>3s} {'Score':>7s} {'Val':>5s} {'SLA':>5s} {'Eff':>5s} {'Safe':>5s} {'Early':>6s} {'Deliv':>7s} {'Recon':>5s} {'Cr':>2s} {'NFZ':>3s} {'Inv':>3s} {'CPU':>6s} {'MaxT':>5s}")
            for r in results:
                if not r["sim_ok"]:
                    print(f"{r['id']:34s} {r['category']:>3s}  FAILED: {r.get('sim_err') or r.get('schema_errs')}")
                    continue
                c = r["components"]
                print(
                    f"{r['id']:34s} {r['category']:>3s} {r['total_score']:7.2f} "
                    f"{c['delivery_value']:5.1f} {c['ontime_sla']:5.1f} {c['energy_efficiency']:5.1f} "
                    f"{c['fleet_safety']:5.1f} {c['early_bonus']:+6.1f} "
                    f"{r['delivered']:3d}/{r['total_orders']:<3d} "
                    f"{r['recon_scanned']:2d}/{r['recon_total']:<2d} "
                    f"{r['crashes']:2d} {r['nfz']:3d} {r['invalid']:3d} "
                    f"{r['decide_cpu_s']:5.2f}s {r['max_wall_ms']:4.0f}ms"
                )
        valid_rs = [r for r in results if r["sim_ok"]]
        tots = [r["total_score"] for r in valid_rs]
        agg = aggregate_round_scores(tots)
        b7 = bootstrap_7map_score(tots)
        print(
            f"Summary ({args.group}): n={len(valid_rs)}/{len(results)} | "
            f"Mean={agg['avg_score']:.2f} | Min={agg['min_score']:.2f} | Max={max(tots) if tots else 0:.2f} | "
            f"0.7*Avg+0.3*Min={agg['final_score']:.2f} | 7-map Bootstrap={b7:.2f} | "
            f"Crashes={sum(r['crashes'] for r in valid_rs)} | NFZ={sum(r['nfz'] for r in valid_rs)} | "
            f"Invalid={sum(r['invalid'] for r in valid_rs)} | "
            f"Recon={sum(r['recon_scanned'] for r in valid_rs)}/{sum(r['recon_total'] for r in valid_rs)} | "
            f"MaxCPU={max((r['decide_cpu_s'] for r in valid_rs), default=0):.2f}s"
        )

    if args.json_out:
        Path(args.json_out).write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
