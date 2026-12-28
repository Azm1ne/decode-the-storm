#!/usr/bin/env python3
"""Parallel benchmark runner for Decode the Storm adversarial & edge-case suite.

Usage:
  python3 benchmark.py [bot.py] [--suite all|realistic|edge|public] [--pack all|v1|v2] [--filter SUBSTR] [--workers N] [--json OUT]
"""

from __future__ import annotations

import argparse
import json
import os
import random
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import run
from skyfleet.engine import SimulationEngine
from skyfleet.validator import validate_fleet_draft

BENCH_DIR = ROOT / "benchmark_scenarios"
MAX_CPU_S = 30.0
MAX_TICK_WALL_MS = 2000.0


def _load_jobs(suite: str, pack: str, filt: str | None) -> list[dict[str, Any]]:
    jobs: list[dict[str, Any]] = []
    if suite in ("public",):
        for p in run._list_all_scenarios():
            if not p.name.startswith("pub_"):
                continue
            sc = json.loads(p.read_text(encoding="utf-8-sig"))
            jobs.append({
                "id": sc["id"],
                "pack": "public",
                "family": "public",
                "tier": "public",
                "path": str(p),
            })
    else:
        manifest_path = BENCH_DIR / "MANIFEST.json"
        if not manifest_path.is_file():
            raise FileNotFoundError(
                f"Missing {manifest_path}. Run `python3 generate_benchmarks.py` first."
            )
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for entry in manifest["scenarios"]:
            entry_pack = entry.get("pack", "v1")
            if pack != "all" and entry_pack != pack:
                continue
            if suite == "realistic" and entry["tier"] != "realistic":
                continue
            if suite == "edge" and entry["tier"] != "edge_case":
                continue
            jobs.append({
                "id": entry["id"],
                "pack": entry_pack,
                "family": entry["family"],
                "tier": entry["tier"],
                "path": str(BENCH_DIR / entry["file"]),
            })
    if filt:
        fl = filt.lower()
        jobs = [j for j in jobs if fl in j["id"].lower() or fl in j["family"].lower()]
    return jobs


def _play_one(args: tuple[str, dict[str, Any]]) -> dict[str, Any]:
    bot_path_str, job = args
    bot_path = Path(bot_path_str).resolve()
    scenario = json.loads(Path(job["path"]).read_text(encoding="utf-8-sig"))
    base = {
        "id": job["id"],
        "pack": job["pack"],
        "family": job["family"],
        "tier": job["tier"],
        "total_score": 0.0,
        "components": {
            "delivery_value": 0.0,
            "ontime_sla": 0.0,
            "energy_efficiency": 0.0,
            "fleet_safety": 0.0,
            "early_bonus": 0.0,
        },
        "delivered": 0,
        "total_orders": len(scenario.get("orders", [])) + len(scenario.get("hidden_orders", [])),
        "ontime": 0,
        "late": 0,
        "crashed": 0,
        "nfz_violations": 0,
        "invalid_actions": 0,
        "recon_scanned": 0,
        "recon_total": len(scenario.get("recon_zones", [])),
        "cpu_total_s": 0.0,
        "max_tick_wall_ms": 0.0,
        "cpu_over_limit": False,
        "error": None,
    }
    try:
        cls, _, _, _ = run._load_controller_class(bot_path, sandboxed=True, suppress_output=True)
        meta = SimulationEngine(scenario, record_replay=False)
        cfg = meta.get_init_config()
        draft_ctrl = cls(cfg)
        raw_draft = None
        if hasattr(draft_ctrl, "select_fleet") and callable(draft_ctrl.select_fleet):
            raw_draft = draft_ctrl.select_fleet(meta.get_init_config())
        validated_draft = None
        if raw_draft is not None:
            if type(raw_draft) is not list:
                raise ValueError(f"select_fleet() returned {type(raw_draft).__name__}, expected list or None")
            norm_draft, draft_errors = validate_fleet_draft(
                raw_draft, meta.fleet_budget, meta.max_fleet_size, {h["id"] for h in meta.hubs}
            )
            if draft_errors:
                raise ValueError("Invalid fleet draft: " + "; ".join(draft_errors))
            validated_draft = norm_draft

        eng = SimulationEngine(scenario, record_replay=False, fleet_draft=validated_draft)
        ctrl = cls(eng.get_init_config()) if validated_draft is not None else draft_ctrl
        cpu_total = 0.0
        worst_wall_ms = 0.0
        for tick_idx in range(eng.max_ticks):
            obs = eng.get_observation()
            t_cpu = time.process_time()
            t_wall = time.perf_counter()
            raw_actions = ctrl.decide(obs)
            dt_cpu = time.process_time() - t_cpu
            dt_wall_ms = (time.perf_counter() - t_wall) * 1000.0
            cpu_total += dt_cpu
            if dt_wall_ms > worst_wall_ms:
                worst_wall_ms = dt_wall_ms
            if type(raw_actions) is not list:
                raise TypeError(f"decide() at tick {tick_idx} returned {type(raw_actions).__name__}, expected list")
            eng.step(raw_actions)

        sc = eng.get_score()
        st = sc["stats"]
        base.update({
            "total_score": sc["total_score"],
            "components": sc["components"],
            "delivered": st["delivered_orders"],
            "total_orders": st["total_orders"],
            "ontime": st["ontime_orders"],
            "late": st["late_orders"],
            "crashed": st["crashed_drones"],
            "nfz_violations": st["nfz_violations"],
            "invalid_actions": st["invalid_actions"],
            "recon_scanned": st["recon_scanned"],
            "recon_total": st["recon_total"],
            "cpu_total_s": round(cpu_total, 2),
            "max_tick_wall_ms": round(worst_wall_ms, 1),
            "cpu_over_limit": (cpu_total > MAX_CPU_S or worst_wall_ms > MAX_TICK_WALL_MS),
        })
    except Exception as exc:
        base["error"] = f"{type(exc).__name__}: {exc}"
    return base


def _expected_7_draw(scores: list[float], draws: int = 2000, seed: int = 2026) -> float:
    if not scores:
        return 0.0
    if len(scores) <= 7:
        return 0.7 * statistics.mean(scores) + 0.3 * min(scores)
    rng = random.Random(seed)
    vals = []
    for _ in range(draws):
        sub = rng.sample(scores, 7)
        vals.append(0.7 * (sum(sub) / 7.0) + 0.3 * min(sub))
    return statistics.mean(vals)


def _failure_modes(r: dict[str, Any]) -> str:
    modes = []
    if r["error"]:
        modes.append(f"ERROR({r['error']})")
    if r["crashed"] > 0:
        modes.append(f"crashes={r['crashed']}")
    if r["nfz_violations"] > 0:
        modes.append(f"nfz={r['nfz_violations']}")
    if r["invalid_actions"] > 0:
        modes.append(f"inv={r['invalid_actions']}")
    if r["cpu_over_limit"]:
        modes.append(f"cpu={r['cpu_total_s']:.1f}s/{r['max_tick_wall_ms']:.0f}ms")
    if not modes:
        comp_max = {
            "delivery_value": 450.0,
            "ontime_sla": 250.0,
            "energy_efficiency": 175.0,
            "fleet_safety": 125.0,
        }
        worst_c = min(comp_max, key=lambda k: r["components"][k] / comp_max[k])
        pct = 100.0 * r["components"][worst_c] / comp_max[worst_c]
        modes.append(f"low_{worst_c}={pct:.0f}%")
    return ", ".join(modes)


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark a Decode the Storm bot.")
    parser.add_argument("bot", nargs="?", default="bot.py", help="Path to bot file (default: bot.py)")
    parser.add_argument("--suite", choices=["all", "realistic", "edge", "public"], default="all")
    parser.add_argument("--pack", choices=["all", "v1", "v2"], default="all")
    parser.add_argument("--filter", default=None, help="Substring filter on scenario id or family")
    parser.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    parser.add_argument("--json", dest="json_out", default=None, help="Write JSON results to file")
    args = parser.parse_args()

    jobs = _load_jobs(args.suite, args.pack, args.filter)
    if not jobs:
        print("No scenarios matched.")
        sys.exit(1)

    t0 = time.perf_counter()
    with ProcessPoolExecutor(max_workers=max(1, args.workers)) as pool:
        results = list(pool.map(_play_one, [(args.bot, j) for j in jobs]))
    wall_s = time.perf_counter() - t0

    # Per-map table
    print(f"Benchmark: {args.bot} | suite={args.suite} | pack={args.pack} | maps={len(results)} | workers={args.workers} | wall={wall_s:.1f}s")
    print("-" * 124)
    print(
        f"{'TIER':4} {'SCENARIO':37} {'SCORE':>6}  {'VAL':>5} {'SLA':>5} {'EFF':>5} {'SAF':>5} {'ERL':>4}  "
        f"{'DEL/TOT':>7} {'LATE':>4} {'CR':>2} {'NFZ':>3} {'INV':>3} {'RCN':>3} {'CPU':>5} {'MAXMS':>5}  NOTE"
    )
    print("-" * 124)
    for r in results:
        tier_tag = "REAL" if r["tier"] == "realistic" else ("EDGE" if r["tier"] == "edge_case" else "PUB ")
        c = r["components"]
        rcn = f"{r['recon_scanned']}/{r['recon_total']}" if r["recon_total"] else "-"
        note = ""
        if r["error"]:
            note = r["error"][:30]
        elif r["cpu_over_limit"]:
            note = "CPU!"
        print(
            f"{tier_tag:4} {r['id']:37} {r['total_score']:6.1f}  "
            f"{c['delivery_value']:5.1f} {c['ontime_sla']:5.1f} {c['energy_efficiency']:5.1f} "
            f"{c['fleet_safety']:5.1f} {c['early_bonus']:4.1f}  "
            f"{r['delivered']:3d}/{r['total_orders']:<3d} {r['late']:4d} {r['crashed']:2d} "
            f"{r['nfz_violations']:3d} {r['invalid_actions']:3d} {rcn:>3} "
            f"{r['cpu_total_s']:4.1f}s {r['max_tick_wall_ms']:5.0f}  {note}"
        )

    # Family breakdown
    families: dict[str, list[dict[str, Any]]] = {}
    for r in results:
        families.setdefault(r["family"], []).append(r)
    print("\n--- Per-Family Summary ---")
    print(f"{'FAMILY':18} {'N':>2} {'MEAN':>7} {'MIN':>7} {'CR':>3} {'NFZ':>4} {'INV':>4} {'ERR':>3} {'MAX_CPU':>8} {'MAX_MS':>7}")
    for fam, rs in families.items():
        scores = [x["total_score"] for x in rs]
        print(
            f"{fam:18} {len(rs):2d} {statistics.mean(scores):7.1f} {min(scores):7.1f} "
            f"{sum(x['crashed'] for x in rs):3d} {sum(x['nfz_violations'] for x in rs):4d} "
            f"{sum(x['invalid_actions'] for x in rs):4d} {sum(1 for x in rs if x['error']):3d} "
            f"{max(x['cpu_total_s'] for x in rs):7.1f}s {max(x['max_tick_wall_ms'] for x in rs):6.0f}ms"
        )

    # Pack summary (when running --pack all with both v1 and v2 present)
    packs_present = {r["pack"] for r in results}
    if args.pack == "all" and "v1" in packs_present and "v2" in packs_present:
        print("\n--- Pack Summary ---")
        for pk in ("v1", "v2"):
            prs = [r for r in results if r["pack"] == pk]
            pr_real = [r for r in prs if r["tier"] == "realistic"]
            rs_s = [r["total_score"] for r in pr_real] if pr_real else [r["total_score"] for r in prs]
            d7 = _expected_7_draw(rs_s) if pr_real else 0.0
            print(
                f"{pk.upper()} ({len(prs):2d} maps, {len(pr_real):2d} real): real_mean={statistics.mean(rs_s):.1f}  "
                f"real_min={min(rs_s):.1f}  expected_7_draw={d7:.1f}  "
                f"crashes={sum(r['crashed'] for r in prs)}  nfz={sum(r['nfz_violations'] for r in prs)}  "
                f"inv={sum(r['invalid_actions'] for r in prs)}  errors={sum(1 for r in prs if r['error'])}  "
                f"max_cpu={max(r['cpu_total_s'] for r in prs):.1f}s"
            )

    # Tier aggregates
    print("\n--- Tier Aggregates ---")
    real_rs = [r for r in results if r["tier"] == "realistic"]
    edge_rs = [r for r in results if r["tier"] == "edge_case"]
    if real_rs:
        s = [r["total_score"] for r in real_rs]
        g = 0.7 * statistics.mean(s) + 0.3 * min(s)
        d7 = _expected_7_draw(s)
        print(
            f"Realistic ({len(real_rs):2d}): mean={statistics.mean(s):.1f}  min={min(s):.1f}  "
            f"global(0.7m+0.3min)={g:.1f}  expected_7_draw={d7:.1f}  "
            f"crashes={sum(r['crashed'] for r in real_rs)}  nfz={sum(r['nfz_violations'] for r in real_rs)}  "
            f"inv={sum(r['invalid_actions'] for r in real_rs)}  errors={sum(1 for r in real_rs if r['error'])}"
        )
    if edge_rs:
        s = [r["total_score"] for r in edge_rs]
        print(
            f"Edge-Case ({len(edge_rs):2d}): mean={statistics.mean(s):.1f}  min={min(s):.1f}  "
            f"crashes={sum(r['crashed'] for r in edge_rs)}  nfz={sum(r['nfz_violations'] for r in edge_rs)}  "
            f"inv={sum(r['invalid_actions'] for r in edge_rs)}  errors={sum(1 for r in edge_rs if r['error'])}  "
            f"cpu_over={sum(1 for r in edge_rs if r['cpu_over_limit'])}"
        )
    all_s = [r["total_score"] for r in results]
    print(
        f"All ({len(results):2d}):       mean={statistics.mean(all_s):.1f}  min={min(all_s):.1f}  "
        f"crashes={sum(r['crashed'] for r in results)}  nfz={sum(r['nfz_violations'] for r in results)}  "
        f"inv={sum(r['invalid_actions'] for r in results)}  errors={sum(1 for r in results if r['error'])}  "
        f"max_cpu={max(r['cpu_total_s'] for r in results):.1f}s  max_tick={max(r['max_tick_wall_ms'] for r in results):.0f}ms"
    )

    # Worst 5 diagnostic
    print("\n--- Worst 5 Maps Diagnostic ---")
    worst5 = sorted(results, key=lambda r: (0 if r["error"] else 1, r["total_score"]))[:5]
    for r in worst5:
        print(f"  {r['id']:37} score={r['total_score']:6.1f}  [{r['tier']}]  {_failure_modes(r)}")

    if args.json_out:
        out_path = Path(args.json_out)
        out_path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
        print(f"\nSaved JSON results to {out_path}")


if __name__ == "__main__":
    main()
