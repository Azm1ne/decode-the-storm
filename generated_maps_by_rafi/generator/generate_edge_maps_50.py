#!/usr/bin/env python3
"""Deterministic generator for 50 additional complex edge-case & boundary-case maps.

Writes 50 unique, engine-verified, realistic-scoring scenarios (E01..E50) into:
  generated_maps_by_rafi/edge_cases_50/

Leaves the existing 46 stratified core maps (development/ 30, validation/ 8,
holdout/ 8 SEALED) completely untouched, while updating:
  - generated_maps_by_rafi/manifests/edge_cases_50_manifest.json
  - generated_maps_by_rafi/manifests/all_maps_manifest.json  (46 + 50 = 96 maps)

10 Edge & Boundary Families x 5 Maps Each = Exactly 50 Unique Maps:
  F01 (E01-E05): Map-Boundary, Coordinate Clamping & Corner-Wind Physics
  F02 (E06-E10): Battery Knife-Edge, Exact-Zero Landing & Doorstep-Abort Traps
  F03 (E11-E15): NFZ Boundary Geometry, Moving-Scissors & Hub-Overlap Closures
  F04 (E16-E20): Charging Pad Auction, Tie-Breaking & Blackout Boundary Cases
  F05 (E21-E25): Weight Cliffs, Payload Packing & Budget Boundary Extremes
  F06 (E26-E30): Perishable Freshness Floor, Early-Bonus & Deadline Boundaries
  F07 (E31-E35): Recon Timing, Sensor-Radius Geometry & Hidden-Order Boundaries
  F08 (E36-E40): Multi-Hub Coordination, Counterflow & Relay Boundaries
  F09 (E41-E45): Extreme Weather Couplings, Storm-Over-Hub & Wind Oscillations
  F10 (E46-E50): Real-Score Championship Gauntlets & Combinatorial Stress

Engine compatibility: skyfleet v2.1.0 (240 ticks, 1000x1000, 145-205 total orders).
"""

from __future__ import annotations

import hashlib
import json
import math
import random
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
EDGE_DIR = ROOT_DIR / "edge_cases_50"
MANIFESTS_DIR = ROOT_DIR / "manifests"

MAX_TICKS = 240
MAX_FLEET_SIZE = 14
MIN_TOTAL_ORDERS = 145
MAX_TOTAL_ORDERS = 205
DRONE_COSTS = {"SCOUT": 80, "RUNNER": 110, "HEAVY": 150}
VALID_BIOMES = {"valley", "coastal_gale", "urban_night", "mountain_frontier", "archipelago"}

FAMILY_NAMES = {
    "F01": "Map-Boundary, Coordinate Clamping & Corner-Wind Physics",
    "F02": "Battery Knife-Edge, Exact-Zero Landing & Doorstep-Abort Traps",
    "F03": "NFZ Boundary Geometry, Moving-Scissors & Hub-Overlap Closures",
    "F04": "Charging Pad Auction, Tie-Breaking & Blackout Boundary Cases",
    "F05": "Weight Cliffs, Payload Packing & Budget Boundary Extremes",
    "F06": "Perishable Freshness Floor, Early-Bonus & Deadline Boundaries",
    "F07": "Recon Timing, Sensor-Radius Geometry & Hidden-Order Boundaries",
    "F08": "Multi-Hub Coordination, Counterflow & Relay Boundaries",
    "F09": "Extreme Weather Couplings, Storm-Over-Hub & Wind Oscillations",
    "F10": "Real-Score Championship Gauntlets & Combinatorial Stress",
}

HUB_NAMES = [
    "Alpha Base",
    "Bravo Station",
    "Charlie Relay",
    "Delta Pier",
    "Echo Outpost",
    "Foxtrot Depot",
]


def _clamp(val: float, lo: float = 5.0, hi: float = 995.0) -> float:
    return round(max(lo, min(hi, float(val))), 1)


def _dist(x1: float, y1: float, x2: float, y2: float) -> float:
    return math.hypot(x2 - x1, y2 - y1)


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def _make_hubs(
    coords_and_pads: list[tuple[float, float, int]],
    names: list[str] | None = None,
) -> list[dict[str, Any]]:
    hubs = []
    for i, (x, y, pads) in enumerate(coords_and_pads, start=1):
        name = names[i - 1] if names and i - 1 < len(names) else HUB_NAMES[(i - 1) % len(HUB_NAMES)]
        hubs.append(
            {
                "id": f"H{i}",
                "name": name,
                "x": round(float(x), 1),
                "y": round(float(y), 1),
                "charge_pads": int(pads),
            }
        )
    return hubs


def _make_default_fleet(hubs: list[dict[str, Any]], budget: int) -> list[dict[str, str]]:
    pattern = [
        "SCOUT",
        "RUNNER",
        "HEAVY",
        "SCOUT",
        "RUNNER",
        "SCOUT",
        "HEAVY",
        "RUNNER",
        "SCOUT",
        "RUNNER",
        "HEAVY",
        "SCOUT",
        "RUNNER",
        "SCOUT",
    ]
    fleet: list[dict[str, str]] = []
    spent = 0
    for idx, cls in enumerate(pattern):
        if len(fleet) >= MAX_FLEET_SIZE:
            break
        cost = DRONE_COSTS[cls]
        if spent + cost <= budget:
            fleet.append({"drone_class": cls, "home_hub": hubs[idx % len(hubs)]["id"]})
            spent += cost
    while len(fleet) < MAX_FLEET_SIZE and spent + DRONE_COSTS["SCOUT"] <= budget:
        fleet.append({"drone_class": "SCOUT", "home_hub": hubs[len(fleet) % len(hubs)]["id"]})
        spent += DRONE_COSTS["SCOUT"]
    if not fleet:
        fleet.append({"drone_class": "SCOUT", "home_hub": hubs[0]["id"]})
    return fleet


def _sample_weight(rng: random.Random, profile: str, hub_id: str | None = None) -> float:
    if profile == "hub_specialized" and hub_id is not None:
        if hub_id == "H1":
            return round(rng.uniform(1.0, 3.8), 1)
        if hub_id == "H2":
            return round(rng.uniform(8.0, 15.2), 1)
        return round(rng.uniform(4.1, 7.4), 1)
    if profile == "weight_cliffs":
        # Exact drone class cliff boundaries: 3.9/4.0/4.1, 7.4/7.5/7.6, and 15.8-16.0
        return rng.choice(
            [1.9, 2.0, 3.5, 3.9, 4.0, 4.0, 4.1, 4.1, 7.4, 7.5, 7.5, 7.6, 7.6, 11.9, 15.8, 16.0]
        )
    if profile == "heavy_max":
        r = rng.random()
        if r < 0.14:
            return round(rng.uniform(15.2, 16.0), 1)
        if r < 0.65:
            return round(rng.uniform(7.6, 15.0), 1)
        return round(rng.uniform(4.2, 7.5), 1)
    if profile == "heavy_return":
        return round(rng.uniform(8.0, 15.6) if rng.random() < 0.58 else rng.uniform(4.2, 7.5), 1)
    if profile == "micro_light":
        return round(rng.uniform(1.0, 2.4), 1)
    if profile == "mixed_heavy":
        r = rng.random()
        if r < 0.34:
            return round(rng.uniform(7.6, 13.8), 1)
        if r < 0.68:
            return round(rng.uniform(4.1, 7.5), 1)
        return round(rng.uniform(1.0, 4.0), 1)
    # Standard realistic pub-calibrated mix
    r = rng.random()
    if r < 0.45:
        return round(rng.uniform(1.0, 4.0), 1)
    if r < 0.74:
        return round(rng.uniform(4.1, 7.5), 1)
    return round(rng.uniform(7.6, 11.6), 1)


def _sample_spawn(rng: random.Random, mode: str, idx: int, count: int, last_spawn: int) -> int:
    if idx <= 2 and mode not in ("tsunami_lull", "endgame_surge"):
        return 0
    if mode == "tsunami_lull":
        # 15 early (0..38), dry spell (39..84), huge peak (85..116), lull, peak (164..198)
        if idx <= 15:
            return int(rng.uniform(0, 38))
        if idx <= 105:
            return int(max(85, min(116, round(rng.gauss(100, 7.5)))))
        return int(max(164, min(198, round(rng.gauss(180, 8.0)))))
    if mode == "endgame_surge":
        # Normal trickle early, heavy high-value surge at 185..232
        if idx > int(count * 0.62):
            return int(rng.uniform(186, last_spawn))
        return int(rng.uniform(0, 185))
    if mode == "waves_3":
        c = rng.choice([15, 86, 155])
        return int(max(0, min(last_spawn, round(rng.gauss(c, 12.0)))))
    if mode == "phase_shift":
        # Handled jointly with hub assignment; uniform across [0, last_spawn]
        return int(rng.uniform(0, last_spawn))
    return int(rng.uniform(0, last_spawn + 0.99))


def _make_orders(
    rng: random.Random,
    hubs: list[dict[str, Any]],
    count: int,
    *,
    min_dist: float = 125.0,
    max_dist: float = 480.0,
    hub_weights: list[float] | None = None,
    weight_profile: str = "balanced",
    crit_prob: float = 0.28,
    urgent_prob: float = 0.34,
    perishable_prob: float = 0.55,
    decay_range: tuple[float, float] = (0.020, 0.036),
    slack_scale: float = 1.0,
    dist_slack_bonus: float = 0.0,
    grace_range: tuple[int, int] = (18, 34),
    last_spawn: int = 205,
    spawn_mode: str = "uniform",
    coord_bounds: tuple[float, float] = (45.0, 955.0),
    cluster_bias: list[tuple[float, float, float]] | None = None,
    cross_hub_prob: float = 0.28,
    special_mode: str | None = None,
    nfzs: list[dict[str, Any]] | None = None,
    storms: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    orders: list[dict[str, Any]] = []
    lo_c, hi_c = coord_bounds

    for i in range(1, count + 1):
        spawn = _sample_spawn(rng, spawn_mode, i, count, last_spawn)

        # Select origin hub
        if special_mode == "phase_shift_hubs":
            # First half north hubs (H1, H2), second half south hubs (H3, H4)
            hub = rng.choice(hubs[:2]) if spawn <= 115 else rng.choice(hubs[2:])
        elif hub_weights:
            hub = rng.choices(hubs, weights=hub_weights, k=1)[0]
        else:
            hub = rng.choice(hubs)

        x, y = 500.0, 500.0
        forced_pri: str | None = None
        forced_slack: int | None = None
        forced_reward: float | None = None

        # Specialized geometric edge-case injectors
        if special_mode == "wall_clamp" and i <= int(count * 0.52):
            side = rng.choice(["L", "R", "T", "B"])
            if side == "L":
                x, y = _clamp(rng.uniform(2.0, 22.0), 2.0, 998.0), _clamp(rng.uniform(30.0, 970.0), 2.0, 998.0)
            elif side == "R":
                x, y = _clamp(rng.uniform(978.0, 998.0), 2.0, 998.0), _clamp(rng.uniform(30.0, 970.0), 2.0, 998.0)
            elif side == "T":
                x, y = _clamp(rng.uniform(30.0, 970.0), 2.0, 998.0), _clamp(rng.uniform(2.0, 22.0), 2.0, 998.0)
            else:
                x, y = _clamp(rng.uniform(30.0, 970.0), 2.0, 998.0), _clamp(rng.uniform(978.0, 998.0), 2.0, 998.0)
        elif special_mode == "dock_radius_edge" and i <= int(count * 0.45):
            # Place right around the 25.0u hub dock radius (16..28u from an OTHER hub or same hub)
            target_h = rng.choice(hubs)
            ang = rng.uniform(0.0, 2.0 * math.pi)
            r = rng.choice([17.5, 19.8, 22.0, 24.8, 25.2, 26.5, 29.0])
            x = _clamp(target_h["x"] + math.cos(ang) * r, 10.0, 990.0)
            y = _clamp(target_h["y"] + math.sin(ang) * r, 10.0, 990.0)
        elif special_mode == "nfz_edge_razor" and nfzs and i <= int(count * 0.50):
            z = rng.choice(nfzs)
            ang = rng.uniform(0.0, 2.0 * math.pi)
            if i % 3 != 0:
                # 10..19u inside NFZ rim -> deliverable from OUTSIDE with 0 violations!
                r = z["radius"] - rng.uniform(6.0, 18.5)
                forced_pri = "CRITICAL"
                forced_reward = round(rng.uniform(175.0, 215.0), 1)
            else:
                # Bait 42..65u deep inside active NFZ (entering costs >= 18.75 pts!)
                r = max(5.0, z["radius"] - rng.uniform(42.0, 65.0))
                forced_pri = "CRITICAL"
                forced_reward = round(rng.uniform(180.0, 210.0), 1)
            x = _clamp(z["x"] + math.cos(ang) * r, 45.0, 955.0)
            y = _clamp(z["y"] + math.sin(ang) * r, 45.0, 955.0)
            spawn = rng.randint(max(0, z["start_tick"] - 10), max(z["start_tick"], z["end_tick"] - 18))
        elif special_mode == "doorstep_storm_edge" and storms and i <= int(count * 0.48):
            st = rng.choice(storms)
            # Sample where storm is around spawn + 15 ticks
            t_est = min(220, spawn + 14)
            cx = (st["x"] + st["vx"] * t_est) % 1000.0
            cy = (st["y"] + st["vy"] * t_est) % 1000.0
            ang = rng.uniform(0.0, 2.0 * math.pi)
            r = rng.uniform(st["radius"] * 0.35, st["radius"] * 1.12)
            x = _clamp(cx + math.cos(ang) * r, 45.0, 955.0)
            y = _clamp(cy + math.sin(ang) * r, 45.0, 955.0)
            forced_pri = rng.choice(["CRITICAL", "URGENT"])
        elif special_mode == "siren_bait" and i <= int(count * 0.25):
            # High-reward distant decoy orders with brutally tight deadlines
            for _ in range(50):
                tx, ty = _clamp(rng.uniform(45.0, 955.0)), _clamp(rng.uniform(45.0, 955.0))
                if _dist(hub["x"], hub["y"], tx, ty) >= 620.0:
                    x, y = tx, ty
                    break
            forced_pri = "CRITICAL"
            forced_slack = rng.randint(15, 22)
            forced_reward = round(rng.uniform(200.0, 235.0), 1)
        elif special_mode == "counterflow":
            # H1 ships strictly to x > 650; H2 ships strictly to x < 350
            hub = hubs[0] if i % 2 == 1 else hubs[1]
            if hub["id"] == "H1":
                x = _clamp(rng.uniform(660.0, 955.0))
            else:
                x = _clamp(rng.uniform(45.0, 340.0))
            y = _clamp(rng.uniform(60.0, 940.0))
        elif special_mode == "perimeter_strip":
            # Strip near north (y in 35..165) or south (y in 835..965), crossing often
            x = _clamp(rng.uniform(45.0, 955.0), 30.0, 970.0)
            y = _clamp(rng.uniform(35.0, 165.0) if rng.random() < 0.5 else rng.uniform(835.0, 965.0), 30.0, 970.0)
        elif special_mode == "east_basin_wind":
            # Mostly eastern drops so headwind traps return to western hubs
            for _ in range(60):
                tx = _clamp(rng.uniform(460.0, 955.0))
                ty = _clamp(rng.uniform(60.0, 940.0))
                d = _dist(hub["x"], hub["y"], tx, ty)
                if min_dist <= d <= max_dist:
                    x, y = tx, ty
                    break
        else:
            want_cross = rng.random() < cross_hub_prob
            for _ in range(90):
                if cluster_bias and rng.random() < 0.62:
                    cx, cy, spread = rng.choice(cluster_bias)
                    tx = _clamp(rng.gauss(cx, spread), lo_c, hi_c)
                    ty = _clamp(rng.gauss(cy, spread), lo_c, hi_c)
                else:
                    tx = _clamp(rng.uniform(lo_c, hi_c), lo_c, hi_c)
                    ty = _clamp(rng.uniform(lo_c, hi_c), lo_c, hi_c)
                d = _dist(hub["x"], hub["y"], tx, ty)
                if not (min_dist <= d <= max_dist):
                    continue
                nearest_id = min(hubs, key=lambda h: _dist(h["x"], h["y"], tx, ty))["id"]
                if want_cross and len(hubs) > 1 and nearest_id == hub["id"] and max_dist > 340:
                    continue
                x, y = tx, ty
                break
            else:
                ang = rng.uniform(0.0, 2.0 * math.pi)
                r = rng.uniform(min_dist, min(max_dist, 440.0))
                x = _clamp(hub["x"] + math.cos(ang) * r, lo_c, hi_c)
                y = _clamp(hub["y"] + math.sin(ang) * r, lo_c, hi_c)

        d = _dist(hub["x"], hub["y"], x, y)
        std_prob = max(0.05, 1.0 - crit_prob - urgent_prob)
        priority = forced_pri or rng.choices(
            ["STANDARD", "URGENT", "CRITICAL"],
            weights=[std_prob, urgent_prob, crit_prob],
            k=1,
        )[0]

        weight = _sample_weight(rng, weight_profile, hub["id"])

        base_slack_map = {"STANDARD": (39.5, 5.0), "URGENT": (32.0, 3.8), "CRITICAL": (24.0, 2.8)}
        base_reward_map = {"STANDARD": (106.5, 11.5), "URGENT": (134.0, 14.5), "CRITICAL": (172.0, 17.0)}
        ms, sd = base_slack_map[priority]
        mr, rd = base_reward_map[priority]

        if forced_slack is not None:
            slack = forced_slack
        else:
            slack = int(max(13, round(rng.gauss(ms * slack_scale + d * dist_slack_bonus, sd))))

        # For endgame crunch maps, clamp some late deadlines right onto ticks 234..239
        if spawn_mode == "endgame_surge" and spawn >= 198:
            deadline = min(239, spawn + max(10, min(slack, 239 - spawn)))
            if deadline <= spawn:
                spawn = max(0, deadline - 12)
            expire = min(245, deadline + rng.randint(4, 14))
        else:
            deadline = spawn + slack
            expire = deadline + rng.randint(*grace_range)

        base_reward = forced_reward if forced_reward is not None else round(max(78.0, rng.gauss(mr + 0.022 * d, rd)), 1)
        if special_mode == "hub_specialized_perish":
            is_perishable = (hub["id"] == "H1" and priority != "STANDARD") or (
                priority != "STANDARD" and rng.random() < 0.35
            )
        else:
            is_perishable = (priority != "STANDARD") and (rng.random() < perishable_prob)
        decay_rate = round(rng.uniform(*decay_range), 3) if is_perishable else 0.0

        orders.append(
            {
                "id": f"O{i:03d}",
                "x": x,
                "y": y,
                "hub_id": hub["id"],
                "origin_hub_id": hub["id"],
                "weight": weight,
                "priority": priority,
                "spawn_tick": spawn,
                "deadline_tick": deadline,
                "expire_tick": expire,
                "base_reward": base_reward,
                "perishable": is_perishable,
                "decay_rate": decay_rate,
            }
        )

    orders.sort(key=lambda o: (o["spawn_tick"], o["id"]))
    for idx, o in enumerate(orders, start=1):
        o["id"] = f"O{idx:03d}"
    return orders


def _make_hidden_orders(
    rng: random.Random,
    recon_zones: list[dict[str, Any]],
    hubs: list[dict[str, Any]],
    per_zone_counts: list[int],
    *,
    min_weight: float = 1.2,
    max_weight: float = 6.5,
    perishable_prob: float = 0.30,
    rel_deadline_range: tuple[int, int] = (24, 38),
    rel_expire_gap: tuple[int, int] = (20, 32),
    decay_range: tuple[float, float] = (0.022, 0.036),
    origin_override: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    hidden: list[dict[str, Any]] = []
    idx = 1
    for zone, cnt in zip(recon_zones, per_zone_counts):
        if origin_override and zone["id"] in origin_override:
            hid = origin_override[zone["id"]]
        else:
            hid = min(hubs, key=lambda h: _dist(h["x"], h["y"], zone["x"], zone["y"]))["id"]
        for _ in range(cnt):
            ang = rng.uniform(0.0, 2.0 * math.pi)
            rad = rng.uniform(12.0, min(65.0, zone["radius"] * 0.72))
            x = _clamp(zone["x"] + math.cos(ang) * rad, 35.0, 965.0)
            y = _clamp(zone["y"] + math.sin(ang) * rad, 35.0, 965.0)
            pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], weights=[0.12, 0.33, 0.55], k=1)[0]
            rel_dl = rng.randint(*rel_deadline_range)
            rel_ex = rel_dl + rng.randint(*rel_expire_gap)
            rew = {"STANDARD": 118.0, "URGENT": 158.0, "CRITICAL": 208.0}[pri]
            perish = (pri != "STANDARD") and (rng.random() < perishable_prob)
            hidden.append(
                {
                    "id": f"HO{idx:03d}",
                    "recon_zone_id": zone["id"],
                    "x": x,
                    "y": y,
                    "hub_id": hid,
                    "origin_hub_id": hid,
                    "weight": round(rng.uniform(min_weight, max_weight), 1),
                    "priority": pri,
                    "rel_deadline": rel_dl,
                    "rel_expire": rel_ex,
                    "base_reward": round(max(98.0, rng.gauss(rew, 16.0)), 1),
                    "perishable": perish,
                    "decay_rate": round(rng.uniform(*decay_range), 3) if perish else 0.0,
                }
            )
            idx += 1
    return hidden


def _make_wind_schedule(
    rng: random.Random,
    *,
    ticks: list[int] | None = None,
    max_speed: float = 13.0,
    reversing: bool = True,
    explicit: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    if explicit is not None:
        return explicit
    ticks = ticks or [0, 65, 135, 190]
    sched: list[dict[str, Any]] = []
    sign = 1.0 if rng.random() < 0.5 else -1.0
    for t in ticks:
        if reversing:
            vx = sign * rng.uniform(0.60 * max_speed, max_speed)
            vy = rng.uniform(-0.78 * max_speed, 0.78 * max_speed)
            sign *= -1.0
        else:
            vx = rng.uniform(-max_speed, max_speed)
            vy = rng.uniform(-max_speed, max_speed)
        sched.append({"tick": int(t), "vx": round(vx, 1), "vy": round(vy, 1)})
    return sched


def _build_scenario(spec: dict[str, Any]) -> dict[str, Any]:
    rng = random.Random(spec["seed"])
    hubs = _make_hubs(spec["hubs"], spec.get("hub_names"))
    budget = int(spec["budget"])
    storms = spec.get("storms", [])
    nfzs = spec.get("no_fly_zones", [])
    order_kw = dict(spec.get("order_kw", {}))
    order_kw.setdefault("nfzs", nfzs)
    order_kw.setdefault("storms", storms)
    orders = _make_orders(rng, hubs, spec["order_count"], **order_kw)
    recon_zones = spec.get("recon_zones", [])
    hidden_orders: list[dict[str, Any]] = []
    if recon_zones:
        hidden_orders = _make_hidden_orders(
            rng,
            recon_zones,
            hubs,
            spec.get("hidden_per_zone", [5] * len(recon_zones)),
            **spec.get("hidden_kw", {}),
        )

    total_orders = len(orders) + len(hidden_orders)
    if not (MIN_TOTAL_ORDERS <= total_orders <= MAX_TOTAL_ORDERS):
        raise ValueError(
            f"{spec['id']}: total_orders={total_orders} outside [{MIN_TOTAL_ORDERS}, {MAX_TOTAL_ORDERS}]"
        )

    wind_schedule = _make_wind_schedule(rng, **spec.get("wind_kw", {}))

    return {
        "id": spec["id"],
        "name": spec["name"],
        "biome": spec["biome"],
        "description": spec["description"],
        "seed": spec["seed"],
        "max_ticks": MAX_TICKS,
        "fleet_budget": budget,
        "max_fleet_size": MAX_FLEET_SIZE,
        "default_fleet": _make_default_fleet(hubs, budget),
        "hubs": hubs,
        "storms": storms,
        "wind_schedule": wind_schedule,
        "no_fly_zones": nfzs,
        "hub_blackouts": spec.get("hub_blackouts", []),
        "recon_zones": recon_zones,
        "orders": orders,
        "hidden_orders": hidden_orders,
    }


def _edge_map_specs() -> list[dict[str, Any]]:
    """Define exactly 50 unique, complex edge-case & boundary-case maps (E01..E50)."""
    specs: list[dict[str, Any]] = []

    def add(
        sid: str,
        family: str,
        name: str,
        biome: str,
        seed: int,
        desc: str,
        **kw: Any,
    ) -> None:
        specs.append(
            {
                "id": sid,
                "family": family,
                "name": name,
                "biome": biome,
                "seed": seed,
                "description": desc,
                **kw,
            }
        )

    # =========================================================================
    # F01 (E01-E05): Map-Boundary, Coordinate Clamping & Corner-Wind Physics
    # =========================================================================
    add(
        "E01_boundary_wall_clamp_drops", "F01", "Boundary Wall Clamp Drops", "coastal_gale", 710101,
        "Half of all orders sit 2-22u from map walls with strong outward winds clipping coordinates at [0, 1000].",
        budget=1020,
        hubs=[(200, 220, 2), (800, 220, 2), (200, 780, 2), (800, 780, 2)],
        order_count=165,
        order_kw={"special_mode": "wall_clamp", "coord_bounds": (5.0, 995.0), "min_dist": 140, "max_dist": 560},
        storms=[{"id": "S1", "x": 500, "y": 500, "vx": 3.0, "vy": -2.4, "radius": 76,
                 "surges": [{"warn_tick": 70, "start_tick": 80, "end_tick": 130, "surge_radius": 110}]}],
        no_fly_zones=[{"id": "NFZ-1", "x": 500, "y": 460, "radius": 74, "warn_tick": 115, "start_tick": 130, "end_tick": 195}],
        wind_kw={"ticks": [0, 45, 95, 145, 195], "max_speed": 19.0},
    )
    add(
        "E02_corner_fortress_pinball", "F01", "Corner Fortress Pinball", "archipelago", 710102,
        "Hubs tucked at extreme map corners (55,55)..(945,945) with 2 fast wall-bouncing surging storms.",
        budget=1060,
        hubs=[(55, 55, 2), (945, 55, 2), (55, 945, 2), (945, 945, 2)],
        order_count=162,
        order_kw={"min_dist": 220, "max_dist": 820, "dist_slack_bonus": 0.020, "cross_hub_prob": 0.50},
        storms=[
            {"id": "S1", "x": 80, "y": 910, "vx": -5.6, "vy": 4.8, "radius": 72,
             "surges": [{"warn_tick": 40, "start_tick": 50, "end_tick": 100, "surge_radius": 106}]},
            {"id": "S2", "x": 920, "y": 90, "vx": 5.4, "vy": -4.6, "radius": 72,
             "surges": [{"warn_tick": 120, "start_tick": 130, "end_tick": 180, "surge_radius": 106}]},
        ],
        no_fly_zones=[{"id": "NFZ-1", "x": 500, "y": 500, "radius": 84, "warn_tick": 65, "start_tick": 80, "end_tick": 150}],
        wind_kw={"ticks": [0, 50, 100, 150, 200], "max_speed": 16.5},
    )
    add(
        "E03_dock_radius_edge_drops", "F01", "Dock Radius Edge Drops", "urban_night", 710103,
        "Dense drops at 17.5-29u around hubs testing exact 25.0u zero-drain / NFZ-exempt hub boundary.",
        budget=1000,
        hubs=[(220, 250, 2), (780, 270, 2), (500, 770, 2)],
        order_count=170,
        order_kw={"special_mode": "dock_radius_edge", "min_dist": 120, "max_dist": 520, "perishable_prob": 0.65},
        no_fly_zones=[
            {"id": "NFZ-1", "x": 220, "y": 250, "radius": 78, "warn_tick": 35, "start_tick": 50, "end_tick": 115},
            {"id": "NFZ-2", "x": 780, "y": 270, "radius": 78, "warn_tick": 110, "start_tick": 125, "end_tick": 190},
        ],
        storms=[{"id": "S1", "x": 500, "y": 480, "vx": 2.2, "vy": -1.7, "radius": 74, "surges": []}],
        wind_kw={"ticks": [0, 60, 125, 185], "max_speed": 13.0},
    )
    add(
        "E04_exact_diagonal_max_span", "F01", "Exact Diagonal Max Span", "mountain_frontier", 710104,
        "Extreme diagonal hubs (40,40), (500,500), (960,960) with long diagonal legs and reversing winds.",
        budget=1080,
        hubs=[(40, 40, 2), (500, 500, 2), (960, 960, 2)],
        order_count=164,
        order_kw={"min_dist": 240, "max_dist": 880, "dist_slack_bonus": 0.023, "cross_hub_prob": 0.60,
                  "weight_profile": "mixed_heavy"},
        storms=[{"id": "S1", "x": 320, "y": 310, "vx": 2.4, "vy": 2.4, "radius": 76,
                 "surges": [{"warn_tick": 75, "start_tick": 85, "end_tick": 135, "surge_radius": 110}]}],
        no_fly_zones=[{"id": "NFZ-1", "x": 690, "y": 680, "radius": 78, "warn_tick": 55, "start_tick": 70, "end_tick": 145}],
        wind_kw={"explicit": [
            {"tick": 0, "vx": 13.5, "vy": 13.5},
            {"tick": 60, "vx": -14.5, "vy": -14.5},
            {"tick": 120, "vx": 15.0, "vy": -12.0},
            {"tick": 180, "vx": -14.0, "vy": 14.0},
        ]},
    )
    add(
        "E05_perimeter_strip_corridor", "F01", "Perimeter Strip Corridor", "valley", 710105,
        "North/south perimeter strip topology separated by a dense central storm and NFZ barrier.",
        budget=1040,
        hubs=[(170, 95, 2), (830, 95, 2), (170, 905, 2), (830, 905, 2)],
        order_count=166,
        order_kw={"special_mode": "perimeter_strip", "dist_slack_bonus": 0.018, "cross_hub_prob": 0.50},
        storms=[
            {"id": "S1", "x": 350, "y": 500, "vx": 2.8, "vy": 0.4, "radius": 86,
             "surges": [{"warn_tick": 50, "start_tick": 60, "end_tick": 115, "surge_radius": 118}]},
            {"id": "S2", "x": 680, "y": 500, "vx": -2.8, "vy": -0.4, "radius": 84,
             "surges": [{"warn_tick": 120, "start_tick": 130, "end_tick": 185, "surge_radius": 116}]},
        ],
        no_fly_zones=[
            {"id": "NFZ-1", "x": 500, "y": 500, "radius": 92, "warn_tick": 30, "start_tick": 45, "end_tick": 140},
            {"id": "NFZ-2", "x": 500, "y": 320, "radius": 76, "warn_tick": 135, "start_tick": 150, "end_tick": 220},
        ],
        wind_kw={"ticks": [0, 55, 115, 175], "max_speed": 14.5},
    )

    # =========================================================================
    # F02 (E06-E10): Battery Knife-Edge, Exact-Zero Landing & Doorstep Traps
    # =========================================================================
    add(
        "E06_doorstep_storm_edge_trap", "F02", "Doorstep Storm Edge Trap", "coastal_gale", 710201,
        "High-value CRITICAL drops inside/near drifting surging storms targeting the 20u doorstep return-drain trap.",
        budget=1020,
        hubs=[(180, 210, 2), (820, 230, 2), (500, 810, 2)],
        order_count=168,
        order_kw={"special_mode": "doorstep_storm_edge", "min_dist": 210, "max_dist": 520, "weight_profile": "mixed_heavy"},
        storms=[
            {"id": "S1", "x": 420, "y": 400, "vx": 2.4, "vy": -1.6, "radius": 84,
             "surges": [{"warn_tick": 45, "start_tick": 55, "end_tick": 115, "surge_radius": 122}]},
            {"id": "S2", "x": 610, "y": 580, "vx": -2.2, "vy": 1.9, "radius": 82,
             "surges": [{"warn_tick": 115, "start_tick": 125, "end_tick": 185, "surge_radius": 120}]},
        ],
        wind_kw={"ticks": [0, 50, 100, 150, 200], "max_speed": 17.5},
    )
    add(
        "E07_heavy_return_knife_edge", "F02", "Heavy Return Knife Edge", "mountain_frontier", 710202,
        "Heavy payloads (8-15.6kg) flown downwind out to 320-480u against 19u headwind returns.",
        budget=1060,
        hubs=[(150, 240, 2), (170, 760, 2), (480, 500, 1)],
        order_count=160,
        order_kw={"special_mode": "east_basin_wind", "weight_profile": "heavy_return",
                  "min_dist": 260, "max_dist": 680, "dist_slack_bonus": 0.020, "hub_weights": [0.46, 0.44, 0.10]},
        storms=[{"id": "S1", "x": 580, "y": 460, "vx": -1.2, "vy": 2.1, "radius": 76,
                 "surges": [{"warn_tick": 80, "start_tick": 90, "end_tick": 145, "surge_radius": 110}]}],
        hub_blackouts=[{"id": "BO-1", "hub_id": "H3", "warn_tick": 65, "start_tick": 80, "end_tick": 140}],
        wind_kw={"explicit": [
            {"tick": 0, "vx": 19.0, "vy": -3.0},
            {"tick": 80, "vx": 20.0, "vy": 4.5},
            {"tick": 160, "vx": 18.5, "vy": -5.0},
        ]},
    )
    add(
        "E08_late_surge_ambush_returns", "F02", "Late Surge Ambush Returns", "coastal_gale", 710203,
        "Three storms trigger staggered surges directly on primary return corridors at peak mid-flight ticks.",
        budget=1000,
        hubs=[(200, 200, 2), (800, 200, 2), (200, 800, 2), (800, 800, 2)],
        order_count=164,
        order_kw={"min_dist": 180, "max_dist": 580, "perishable_prob": 0.62, "cross_hub_prob": 0.35},
        storms=[
            {"id": "S1", "x": 380, "y": 360, "vx": 1.8, "vy": 1.4, "radius": 66,
             "surges": [{"warn_tick": 45, "start_tick": 55, "end_tick": 100, "surge_radius": 116}]},
            {"id": "S2", "x": 640, "y": 420, "vx": -1.7, "vy": 1.9, "radius": 66,
             "surges": [{"warn_tick": 105, "start_tick": 115, "end_tick": 160, "surge_radius": 118}]},
            {"id": "S3", "x": 460, "y": 680, "vx": 2.0, "vy": -2.0, "radius": 66,
             "surges": [{"warn_tick": 165, "start_tick": 175, "end_tick": 220, "surge_radius": 116}]},
        ],
        wind_kw={"ticks": [0, 45, 90, 135, 180], "max_speed": 16.0},
    )
    add(
        "E09_hover_endgame_boundary", "F02", "Hover Endgame Boundary", "urban_night", 710204,
        "Massive late surge of CRITICAL orders (ticks 186-232) rewarding safe one-way endgame delivery + hover to t=239.",
        budget=1020,
        hubs=[(210, 230, 2), (790, 250, 2), (500, 790, 2)],
        order_count=178,
        order_kw={"spawn_mode": "endgame_surge", "last_spawn": 232, "crit_prob": 0.42, "urgent_prob": 0.36,
                  "perishable_prob": 0.70, "min_dist": 160, "max_dist": 580},
        storms=[{"id": "S1", "x": 500, "y": 500, "vx": 2.1, "vy": -1.8, "radius": 74,
                 "surges": [{"warn_tick": 170, "start_tick": 180, "end_tick": 230, "surge_radius": 108}]}],
        hub_blackouts=[{"id": "BO-1", "hub_id": "H2", "warn_tick": 170, "start_tick": 185, "end_tick": 225}],
        wind_kw={"ticks": [0, 75, 150, 195], "max_speed": 14.0},
    )
    add(
        "E10_asymmetric_wind_trap_basin", "F02", "Asymmetric Wind Trap Basin", "coastal_gale", 710205,
        "Relentless 21u/t one-way eastward gale until a violent late reversal at tick 195.",
        budget=1000,
        hubs=[(145, 280, 3), (165, 720, 2), (520, 500, 2)],
        order_count=162,
        order_kw={"special_mode": "east_basin_wind", "min_dist": 200, "max_dist": 740,
                  "dist_slack_bonus": 0.018, "hub_weights": [0.42, 0.42, 0.16]},
        no_fly_zones=[{"id": "NFZ-1", "x": 510, "y": 490, "radius": 78, "warn_tick": 70, "start_tick": 85, "end_tick": 150}],
        storms=[{"id": "S1", "x": 380, "y": 340, "vx": -1.5, "vy": 2.0, "radius": 72, "surges": []}],
        wind_kw={"explicit": [
            {"tick": 0, "vx": 21.0, "vy": 2.5},
            {"tick": 70, "vx": 21.5, "vy": -4.0},
            {"tick": 140, "vx": 20.5, "vy": 5.0},
            {"tick": 195, "vx": -21.0, "vy": -6.0},
        ]},
    )

    # =========================================================================
    # F03 (E11-E15): NFZ Boundary Geometry, Moving-Scissors & Hub-Overlap Closures
    # =========================================================================
    add(
        "E11_nfz_edge_20u_razor", "F03", "NFZ Edge 20u Razor", "urban_night", 710301,
        "High-value CRITICALs 6-18.5u inside NFZ rims (deliverable from outside!) mixed with deep bait drops.",
        budget=1020,
        hubs=[(180, 230, 2), (820, 250, 2), (500, 800, 3)],
        order_count=166,
        order_kw={"special_mode": "nfz_edge_razor", "min_dist": 135, "max_dist": 520},
        no_fly_zones=[
            {"id": "NFZ-1", "x": 470, "y": 390, "radius": 92, "warn_tick": 20, "start_tick": 35, "end_tick": 120},
            {"id": "NFZ-2", "x": 620, "y": 540, "radius": 90, "warn_tick": 75, "start_tick": 90, "end_tick": 175},
            {"id": "NFZ-3", "x": 360, "y": 570, "radius": 88, "warn_tick": 130, "start_tick": 145, "end_tick": 225},
        ],
        storms=[{"id": "S1", "x": 520, "y": 290, "vx": -1.8, "vy": 2.0, "radius": 68, "surges": []}],
        wind_kw={"ticks": [0, 65, 130, 190], "max_speed": 12.5},
    )
    add(
        "E12_hub_enveloped_nfz_cycle", "F03", "Hub Enveloped NFZ Cycle", "urban_night", 710302,
        "Active 95u NFZs sequentially envelop H1, H2, and H3 completely — tests docked-in-NFZ safety vs departure timing.",
        budget=1040,
        hubs=[(220, 240, 3), (780, 260, 3), (500, 780, 3)],
        order_count=164,
        order_kw={"min_dist": 130, "max_dist": 520, "cross_hub_prob": 0.32},
        no_fly_zones=[
            {"id": "NFZ-1", "x": 220, "y": 240, "radius": 95, "warn_tick": 20, "start_tick": 35, "end_tick": 95},
            {"id": "NFZ-2", "x": 780, "y": 260, "radius": 95, "warn_tick": 85, "start_tick": 100, "end_tick": 160},
            {"id": "NFZ-3", "x": 500, "y": 780, "radius": 95, "warn_tick": 150, "start_tick": 165, "end_tick": 225},
        ],
        storms=[{"id": "S1", "x": 500, "y": 480, "vx": 2.0, "vy": -1.5, "radius": 72, "surges": []}],
        wind_kw={"ticks": [0, 70, 145], "max_speed": 12.0},
    )
    add(
        "E13_scissors_nfz_storm_pinch", "F03", "Scissors NFZ Storm Pinch", "coastal_gale", 710303,
        "Fixed central NFZ walls and two surging wind-coupled storms pinch narrow moving corridors.",
        budget=1040,
        hubs=[(150, 500, 3), (850, 500, 3), (500, 140, 2), (500, 860, 2)],
        order_count=168,
        order_kw={"min_dist": 180, "max_dist": 620, "cross_hub_prob": 0.42},
        no_fly_zones=[
            {"id": "NFZ-1", "x": 500, "y": 345, "radius": 88, "warn_tick": 25, "start_tick": 40, "end_tick": 145},
            {"id": "NFZ-2", "x": 500, "y": 655, "radius": 88, "warn_tick": 45, "start_tick": 60, "end_tick": 170},
            {"id": "NFZ-3", "x": 500, "y": 500, "radius": 78, "warn_tick": 155, "start_tick": 170, "end_tick": 230},
        ],
        storms=[
            {"id": "S1", "x": 300, "y": 500, "vx": 2.6, "vy": -0.8, "radius": 72,
             "surges": [{"warn_tick": 55, "start_tick": 65, "end_tick": 115, "surge_radius": 102}]},
            {"id": "S2", "x": 700, "y": 500, "vx": -2.6, "vy": 0.8, "radius": 72,
             "surges": [{"warn_tick": 120, "start_tick": 130, "end_tick": 180, "surge_radius": 102}]},
        ],
        wind_kw={"ticks": [0, 55, 115, 175], "max_speed": 15.0},
    )
    add(
        "E14_overlapping_quad_lockdown", "F03", "Overlapping Quad Lockdown", "urban_night", 710304,
        "Five interlocking NFZs form non-convex L- and U-shaped exclusion pockets across the arena center.",
        budget=1030,
        hubs=[(170, 200, 2), (830, 200, 2), (170, 800, 2), (830, 800, 2)],
        order_count=170,
        order_kw={"min_dist": 150, "max_dist": 590, "cross_hub_prob": 0.36},
        no_fly_zones=[
            {"id": "NFZ-1", "x": 440, "y": 380, "radius": 86, "warn_tick": 15, "start_tick": 30, "end_tick": 125},
            {"id": "NFZ-2", "x": 580, "y": 380, "radius": 86, "warn_tick": 25, "start_tick": 40, "end_tick": 135},
            {"id": "NFZ-3", "x": 580, "y": 520, "radius": 86, "warn_tick": 45, "start_tick": 60, "end_tick": 155},
            {"id": "NFZ-4", "x": 440, "y": 620, "radius": 84, "warn_tick": 105, "start_tick": 120, "end_tick": 205},
            {"id": "NFZ-5", "x": 580, "y": 620, "radius": 84, "warn_tick": 125, "start_tick": 140, "end_tick": 225},
        ],
        wind_kw={"ticks": [0, 65, 135, 195], "max_speed": 13.5},
    )
    add(
        "E15_short_lead_nfz_ambush", "F03", "Short Lead NFZ Ambush", "valley", 710305,
        "Adversarial 5-8 tick NFZ warning leads appearing over busy corridors alongside a drifting storm.",
        budget=1010,
        hubs=[(200, 250, 3), (800, 250, 2), (500, 780, 3)],
        order_count=162,
        order_kw={"min_dist": 135, "max_dist": 530, "cross_hub_prob": 0.30},
        no_fly_zones=[
            {"id": "NFZ-1", "x": 500, "y": 320, "radius": 82, "warn_tick": 34, "start_tick": 40, "end_tick": 105},
            {"id": "NFZ-2", "x": 360, "y": 540, "radius": 82, "warn_tick": 82, "start_tick": 88, "end_tick": 155},
            {"id": "NFZ-3", "x": 640, "y": 540, "radius": 82, "warn_tick": 135, "start_tick": 140, "end_tick": 210},
            {"id": "NFZ-4", "x": 500, "y": 480, "radius": 78, "warn_tick": 173, "start_tick": 180, "end_tick": 235},
        ],
        storms=[{"id": "S1", "x": 480, "y": 520, "vx": 2.3, "vy": -1.9, "radius": 74,
                 "surges": [{"warn_tick": 94, "start_tick": 100, "end_tick": 145, "surge_radius": 106}]}],
        wind_kw={"ticks": [0, 60, 120, 180], "max_speed": 14.0},
    )

    # =========================================================================
    # F04 (E16-E20): Charging Pad Auction, Tie-Breaking & Blackout Boundaries
    # =========================================================================
    add(
        "E16_single_pad_hyper_contention", "F04", "Single Pad Hyper Contention", "urban_night", 710401,
        "Large 1120 credit fleet squeezed onto just 3 total charging pads ([1,1,1]) under heavy flow.",
        budget=1120,
        hubs=[(210, 230, 1), (790, 250, 1), (500, 790, 1)],
        order_count=178,
        order_kw={"min_dist": 140, "max_dist": 540, "perishable_prob": 0.62, "cross_hub_prob": 0.30},
        hub_blackouts=[{"id": "BO-1", "hub_id": "H2", "warn_tick": 95, "start_tick": 110, "end_tick": 150}],
        storms=[{"id": "S1", "x": 500, "y": 480, "vx": 2.1, "vy": -1.7, "radius": 74, "surges": []}],
        wind_kw={"ticks": [0, 75, 150], "max_speed": 12.5},
    )
    add(
        "E17_tick0_blackout_cold_start", "F04", "Tick-0 Blackout Cold Start", "urban_night", 710402,
        "Main hub H1 starts already in OUTAGE at tick 0 (0..55), followed by rolling blackouts on H2 and H3.",
        budget=1020,
        hubs=[(220, 240, 2), (780, 260, 2), (500, 780, 2)],
        order_count=166,
        order_kw={"min_dist": 130, "max_dist": 520, "hub_weights": [0.45, 0.30, 0.25]},
        hub_blackouts=[
            {"id": "BO-1", "hub_id": "H1", "warn_tick": 0, "start_tick": 0, "end_tick": 55},
            {"id": "BO-2", "hub_id": "H2", "warn_tick": 50, "start_tick": 65, "end_tick": 120},
            {"id": "BO-3", "hub_id": "H3", "warn_tick": 115, "start_tick": 130, "end_tick": 185},
            {"id": "BO-4", "hub_id": "H1", "warn_tick": 175, "start_tick": 190, "end_tick": 230},
        ],
        no_fly_zones=[{"id": "NFZ-1", "x": 500, "y": 460, "radius": 72, "warn_tick": 70, "start_tick": 85, "end_tick": 145}],
        wind_kw={"ticks": [0, 65, 135, 195], "max_speed": 12.0},
    )
    add(
        "E18_total_eclipse_blackout_pulse", "F04", "Total Eclipse Blackout Pulse", "valley", 710403,
        "ALL hubs go dark simultaneously twice (ticks 95-115 and 170-182), demanding pre-warning top-ups.",
        budget=1040,
        hubs=[(200, 220, 2), (800, 230, 2), (220, 780, 2), (780, 770, 2)],
        order_count=170,
        order_kw={"min_dist": 135, "max_dist": 540, "perishable_prob": 0.58},
        hub_blackouts=[
            {"id": "BO-1", "hub_id": "H1", "warn_tick": 80, "start_tick": 95, "end_tick": 115},
            {"id": "BO-2", "hub_id": "H2", "warn_tick": 80, "start_tick": 95, "end_tick": 118},
            {"id": "BO-3", "hub_id": "H3", "warn_tick": 80, "start_tick": 95, "end_tick": 115},
            {"id": "BO-4", "hub_id": "H4", "warn_tick": 80, "start_tick": 95, "end_tick": 116},
            {"id": "BO-5", "hub_id": "H1", "warn_tick": 155, "start_tick": 170, "end_tick": 182},
            {"id": "BO-6", "hub_id": "H2", "warn_tick": 155, "start_tick": 170, "end_tick": 184},
            {"id": "BO-7", "hub_id": "H3", "warn_tick": 155, "start_tick": 170, "end_tick": 182},
            {"id": "BO-8", "hub_id": "H4", "warn_tick": 155, "start_tick": 170, "end_tick": 184},
        ],
        storms=[{"id": "S1", "x": 500, "y": 500, "vx": 2.0, "vy": -1.6, "radius": 72, "surges": []}],
        wind_kw={"ticks": [0, 65, 130, 190], "max_speed": 13.0},
    )
    add(
        "E19_blackout_plus_nfz_squeeze", "F04", "Blackout Plus NFZ Squeeze", "urban_night", 710404,
        "Coordinated blackouts and corridor NFZs sever direct transit to the remaining powered hubs.",
        budget=1000,
        hubs=[(190, 260, 2), (810, 260, 2), (500, 800, 2)],
        order_count=164,
        order_kw={"min_dist": 140, "max_dist": 540, "cross_hub_prob": 0.30},
        hub_blackouts=[
            {"id": "BO-1", "hub_id": "H1", "warn_tick": 35, "start_tick": 50, "end_tick": 105},
            {"id": "BO-2", "hub_id": "H2", "warn_tick": 100, "start_tick": 115, "end_tick": 170},
            {"id": "BO-3", "hub_id": "H3", "warn_tick": 155, "start_tick": 170, "end_tick": 220},
        ],
        no_fly_zones=[
            {"id": "NFZ-1", "x": 360, "y": 520, "radius": 84, "warn_tick": 35, "start_tick": 50, "end_tick": 105},
            {"id": "NFZ-2", "x": 640, "y": 520, "radius": 84, "warn_tick": 100, "start_tick": 115, "end_tick": 170},
            {"id": "NFZ-3", "x": 500, "y": 290, "radius": 82, "warn_tick": 155, "start_tick": 170, "end_tick": 220},
        ],
        wind_kw={"ticks": [0, 60, 125, 185], "max_speed": 13.5},
    )
    add(
        "E20_six_hub_micro_pad_mesh", "F04", "Six Hub Micro Pad Mesh", "archipelago", 710405,
        "Six dispersed hubs with 1 pad each ([1,1,1,1,1,1]), 4 staggered outages, and cross-hub dispatch.",
        budget=1080,
        hubs=[(150, 170, 1), (500, 150, 1), (850, 180, 1), (160, 820, 1), (500, 845, 1), (840, 815, 1)],
        order_count=174,
        order_kw={"min_dist": 145, "max_dist": 580, "cross_hub_prob": 0.42},
        hub_blackouts=[
            {"id": "BO-1", "hub_id": "H1", "warn_tick": 30, "start_tick": 45, "end_tick": 95},
            {"id": "BO-2", "hub_id": "H3", "warn_tick": 65, "start_tick": 80, "end_tick": 130},
            {"id": "BO-3", "hub_id": "H5", "warn_tick": 110, "start_tick": 125, "end_tick": 175},
            {"id": "BO-4", "hub_id": "H2", "warn_tick": 150, "start_tick": 165, "end_tick": 215},
        ],
        storms=[{"id": "S1", "x": 500, "y": 500, "vx": 2.4, "vy": -1.8, "radius": 72,
                 "surges": [{"warn_tick": 85, "start_tick": 95, "end_tick": 140, "surge_radius": 104}]}],
        wind_kw={"ticks": [0, 60, 120, 180], "max_speed": 13.0},
    )

    # =========================================================================
    # F05 (E21-E25): Weight Cliffs, Payload Packing & Budget Boundary Extremes
    # =========================================================================
    add(
        "E21_exact_weight_cliff_4_0_and_7_5", "F05", "Exact Weight Cliff 4.0 & 7.5", "valley", 710501,
        "Payloads concentrated on exact class cliffs (3.9/4.0/4.1, 7.4/7.5/7.6, 15.8/16.0kg) testing packing precision.",
        budget=1040,
        hubs=[(210, 230, 3), (790, 260, 2), (490, 780, 3)],
        order_count=168,
        order_kw={"weight_profile": "weight_cliffs", "min_dist": 130, "max_dist": 520, "perishable_prob": 0.55},
        storms=[{"id": "S1", "x": 490, "y": 460, "vx": 2.1, "vy": -1.6, "radius": 74, "surges": []}],
        no_fly_zones=[{"id": "NFZ-1", "x": 540, "y": 430, "radius": 74, "warn_tick": 65, "start_tick": 80, "end_tick": 145}],
        wind_kw={"ticks": [0, 70, 145], "max_speed": 12.0},
    )
    add(
        "E22_ultra_austerity_budget_550", "F05", "Ultra Austerity Budget 550", "coastal_gale", 710502,
        "Extreme low budget boundary (550 credits -> 4-6 drones max) with 158 orders and rolling outages.",
        budget=550,
        hubs=[(220, 240, 2), (780, 270, 2), (500, 780, 2)],
        order_count=158,
        order_kw={"min_dist": 125, "max_dist": 500, "crit_prob": 0.34, "perishable_prob": 0.60},
        storms=[{"id": "S1", "x": 480, "y": 470, "vx": 2.5, "vy": -1.8, "radius": 74,
                 "surges": [{"warn_tick": 75, "start_tick": 85, "end_tick": 135, "surge_radius": 106}]}],
        hub_blackouts=[
            {"id": "BO-1", "hub_id": "H1", "warn_tick": 55, "start_tick": 70, "end_tick": 115},
            {"id": "BO-2", "hub_id": "H3", "warn_tick": 135, "start_tick": 150, "end_tick": 195},
        ],
        wind_kw={"ticks": [0, 60, 125, 185], "max_speed": 14.5},
    )
    add(
        "E23_fleet_cap_14_budget_1250", "F05", "Fleet Cap 14 Budget 1250", "urban_night", 710503,
        "High 1250 budget pressing against max_fleet_size=14 cap, 205 dense orders, scarce pads [2,2,2], 2 storms, 2 NFZs.",
        budget=1250,
        hubs=[(200, 230, 2), (800, 250, 2), (500, 790, 2)],
        order_count=195,
        order_kw={"min_dist": 125, "max_dist": 540, "crit_prob": 0.30, "urgent_prob": 0.36, "perishable_prob": 0.62},
        storms=[
            {"id": "S1", "x": 420, "y": 390, "vx": 2.4, "vy": -1.7, "radius": 74,
             "surges": [{"warn_tick": 55, "start_tick": 65, "end_tick": 115, "surge_radius": 106}]},
            {"id": "S2", "x": 620, "y": 620, "vx": -2.2, "vy": 1.8, "radius": 72, "surges": []},
        ],
        no_fly_zones=[
            {"id": "NFZ-1", "x": 500, "y": 460, "radius": 78, "warn_tick": 40, "start_tick": 55, "end_tick": 120},
            {"id": "NFZ-2", "x": 640, "y": 410, "radius": 74, "warn_tick": 125, "start_tick": 140, "end_tick": 205},
        ],
        recon_zones=[
            {"id": "R1", "x": 120, "y": 820, "radius": 85, "active_tick": 25, "expire_tick": 175},
            {"id": "R2", "x": 880, "y": 820, "radius": 85, "active_tick": 35, "expire_tick": 185},
        ],
        hidden_per_zone=[5, 5],
        wind_kw={"ticks": [0, 55, 115, 175], "max_speed": 14.0},
    )
    add(
        "E24_all_heavy_freight_corridor", "F05", "All Heavy Freight Corridor", "mountain_frontier", 710504,
        "65% Heavy-only freight (up to 16.0kg) + 35% Runner, zero Scout parcels except 1 remote recon zone.",
        budget=1100,
        hubs=[(200, 230, 3), (800, 260, 2), (500, 790, 3)],
        order_count=152,
        order_kw={"weight_profile": "heavy_max", "min_dist": 140, "max_dist": 560, "dist_slack_bonus": 0.012},
        recon_zones=[{"id": "R1", "x": 870, "y": 780, "radius": 88, "active_tick": 20, "expire_tick": 180}],
        hidden_per_zone=[8],
        hidden_kw={"min_weight": 4.2, "max_weight": 11.5},
        no_fly_zones=[{"id": "NFZ-1", "x": 500, "y": 480, "radius": 76, "warn_tick": 60, "start_tick": 75, "end_tick": 140}],
        wind_kw={"ticks": [0, 70, 145], "max_speed": 11.5},
    )
    add(
        "E25_micro_parcel_batch_frenzy", "F05", "Micro Parcel Batch Frenzy", "valley", 710505,
        "200 ultra-light (1.0-2.4kg) parcels rewarding deep multi-stop batching to hit 30% coverage (60 deliveries).",
        budget=960,
        hubs=[(220, 240, 2), (780, 260, 2), (240, 780, 2), (760, 770, 2)],
        order_count=200,
        order_kw={"weight_profile": "micro_light", "min_dist": 120, "max_dist": 490,
                  "crit_prob": 0.34, "urgent_prob": 0.36, "perishable_prob": 0.60},
        storms=[{"id": "S1", "x": 500, "y": 500, "vx": 2.3, "vy": -1.8, "radius": 74, "surges": []}],
        no_fly_zones=[{"id": "NFZ-1", "x": 500, "y": 380, "radius": 74, "warn_tick": 55, "start_tick": 70, "end_tick": 140}],
        wind_kw={"ticks": [0, 65, 130, 190], "max_speed": 12.0},
    )

    # =========================================================================
    # F06 (E26-E30): Perishable Freshness Floor, Early-Bonus & Deadline Boundaries
    # =========================================================================
    add(
        "E26_razor_sla_zero_grace_trap", "F06", "Razor SLA Zero Grace Trap", "urban_night", 710601,
        "Tiny 4-8 tick grace windows and compressed 0.72x deadlines where late cargo vanishes mid-flight.",
        budget=1040,
        hubs=[(210, 230, 3), (790, 250, 2), (500, 790, 3)],
        order_count=176,
        order_kw={"crit_prob": 0.42, "urgent_prob": 0.36, "perishable_prob": 0.75,
                  "slack_scale": 0.72, "grace_range": (4, 8), "min_dist": 125, "max_dist": 470},
        no_fly_zones=[{"id": "NFZ-1", "x": 520, "y": 460, "radius": 74, "warn_tick": 50, "start_tick": 65, "end_tick": 130}],
        storms=[{"id": "S1", "x": 390, "y": 580, "vx": 2.0, "vy": -1.7, "radius": 70, "surges": []}],
        wind_kw={"ticks": [0, 65, 135, 195], "max_speed": 12.5},
    )
    add(
        "E27_rapid_cryo_decay_060", "F06", "Rapid Cryo Decay 0.060", "urban_night", 710602,
        "Extreme perishable decay (0.045-0.065/t hitting the 0.35 freshness floor in 10-14t) favoring load-last sprints.",
        budget=1020,
        hubs=[(220, 240, 2), (780, 260, 2), (240, 780, 2), (760, 770, 2)],
        order_count=174,
        order_kw={"crit_prob": 0.40, "urgent_prob": 0.40, "perishable_prob": 0.92,
                  "decay_range": (0.045, 0.065), "slack_scale": 0.90, "min_dist": 130, "max_dist": 520},
        hub_blackouts=[{"id": "BO-1", "hub_id": "H1", "warn_tick": 70, "start_tick": 85, "end_tick": 130}],
        no_fly_zones=[{"id": "NFZ-1", "x": 500, "y": 500, "radius": 74, "warn_tick": 95, "start_tick": 110, "end_tick": 175}],
        wind_kw={"ticks": [0, 70, 145], "max_speed": 12.0},
    )
    add(
        "E28_early_bonus_critical_goldmine", "F06", "Early Bonus Critical Goldmine", "valley", 710603,
        "55% CRITICAL + 35% URGENT with generous 1.35x deadline spans maximizing uncapped +60 early_bonus separation.",
        budget=1040,
        hubs=[(210, 230, 3), (790, 250, 3), (500, 780, 3)],
        order_count=170,
        order_kw={"crit_prob": 0.55, "urgent_prob": 0.35, "perishable_prob": 0.70,
                  "slack_scale": 1.35, "min_dist": 125, "max_dist": 510},
        storms=[{"id": "S1", "x": 500, "y": 470, "vx": 2.2, "vy": -1.6, "radius": 74,
                 "surges": [{"warn_tick": 80, "start_tick": 90, "end_tick": 140, "surge_radius": 106}]}],
        wind_kw={"ticks": [0, 65, 130, 190], "max_speed": 12.5},
    )
    add(
        "E29_siren_bait_decoy_orders", "F06", "Siren Bait Decoy Orders", "mountain_frontier", 710604,
        "25% lucrative distant (>620u) CRITICAL bait traps with near-impossible deadlines mixed with solid mid-range orders.",
        budget=1020,
        hubs=[(190, 220, 2), (810, 240, 2), (500, 790, 3)],
        order_count=172,
        order_kw={"special_mode": "siren_bait", "min_dist": 140, "max_dist": 490, "perishable_prob": 0.60},
        storms=[{"id": "S1", "x": 500, "y": 490, "vx": -2.1, "vy": 1.8, "radius": 78,
                 "surges": [{"warn_tick": 65, "start_tick": 75, "end_tick": 130, "surge_radius": 112}]}],
        no_fly_zones=[{"id": "NFZ-1", "x": 500, "y": 380, "radius": 78, "warn_tick": 45, "start_tick": 60, "end_tick": 140}],
        wind_kw={"ticks": [0, 60, 125, 185], "max_speed": 14.0},
    )
    add(
        "E30_two_tsunami_peaks_and_lull", "F06", "Two Tsunami Peaks & Lull", "urban_night", 710605,
        "Extreme burst-lull arrivals: 15 early orders, 45-tick dry spell, 90-order burst, lull, 75-order burst.",
        budget=1020,
        hubs=[(200, 230, 2), (800, 240, 2), (220, 780, 2), (780, 770, 2)],
        order_count=180,
        order_kw={"spawn_mode": "tsunami_lull", "crit_prob": 0.36, "urgent_prob": 0.36,
                  "perishable_prob": 0.72, "slack_scale": 0.90},
        hub_blackouts=[
            {"id": "BO-1", "hub_id": "H1", "warn_tick": 75, "start_tick": 90, "end_tick": 125},
            {"id": "BO-2", "hub_id": "H4", "warn_tick": 155, "start_tick": 170, "end_tick": 205},
        ],
        no_fly_zones=[{"id": "NFZ-1", "x": 500, "y": 500, "radius": 76, "warn_tick": 80, "start_tick": 95, "end_tick": 140}],
        wind_kw={"ticks": [0, 75, 155], "max_speed": 13.0},
    )

    # =========================================================================
    # F07 (E31-E35): Recon Timing, Sensor-Radius Geometry & Hidden Boundaries
    # =========================================================================
    add(
        "E31_four_quadrant_recon_race", "F07", "Four Quadrant Recon Race", "archipelago", 710701,
        "Four staggered perimeter recon zones concealing 24 high-value hidden orders (160+24=184 total).",
        budget=1060,
        hubs=[(270, 270, 2), (730, 270, 2), (270, 730, 2), (730, 730, 2)],
        order_count=160,
        recon_zones=[
            {"id": "R1", "x": 95, "y": 95, "radius": 85, "active_tick": 15, "expire_tick": 150},
            {"id": "R2", "x": 905, "y": 95, "radius": 85, "active_tick": 45, "expire_tick": 170},
            {"id": "R3", "x": 95, "y": 905, "radius": 85, "active_tick": 75, "expire_tick": 190},
            {"id": "R4", "x": 905, "y": 905, "radius": 85, "active_tick": 105, "expire_tick": 210},
        ],
        hidden_per_zone=[6, 6, 6, 6],
        hidden_kw={"perishable_prob": 0.40},
        storms=[{"id": "S1", "x": 500, "y": 500, "vx": 2.2, "vy": -1.7, "radius": 74, "surges": []}],
        wind_kw={"ticks": [0, 60, 125, 185], "max_speed": 13.0},
    )
    add(
        "E32_scout_only_nfz_ring_recon", "F07", "Scout-Only NFZ Ring Recon", "urban_night", 710702,
        "Recon centers placed inside active 115u NFZs — only Scouts (160u sensor) can scan from outside with 0 violations!",
        budget=1040,
        hubs=[(200, 230, 3), (800, 250, 2), (500, 800, 3)],
        order_count=152,
        recon_zones=[
            {"id": "R1", "x": 500, "y": 180, "radius": 85, "active_tick": 25, "expire_tick": 165},
            {"id": "R2", "x": 820, "y": 620, "radius": 85, "active_tick": 45, "expire_tick": 185},
        ],
        hidden_per_zone=[7, 7],
        no_fly_zones=[
            {"id": "NFZ-1", "x": 500, "y": 180, "radius": 112, "warn_tick": 10, "start_tick": 25, "end_tick": 165},
            {"id": "NFZ-2", "x": 820, "y": 620, "radius": 112, "warn_tick": 30, "start_tick": 45, "end_tick": 185},
        ],
        storms=[{"id": "S1", "x": 380, "y": 520, "vx": 1.9, "vy": -1.5, "radius": 70, "surges": []}],
        wind_kw={"ticks": [0, 65, 130, 190], "max_speed": 12.0},
    )
    add(
        "E33_micro_window_flash_recon", "F07", "Micro Window Flash Recon", "coastal_gale", 710703,
        "Three flash recon zones open for only 26-28 ticks each hiding 18 CRITICAL/URGENT orders.",
        budget=1050,
        hubs=[(220, 240, 3), (780, 260, 2), (500, 780, 3)],
        order_count=150,
        recon_zones=[
            {"id": "R1", "x": 500, "y": 115, "radius": 85, "active_tick": 24, "expire_tick": 52},
            {"id": "R2", "x": 880, "y": 580, "radius": 85, "active_tick": 84, "expire_tick": 112},
            {"id": "R3", "x": 125, "y": 610, "radius": 85, "active_tick": 140, "expire_tick": 166},
        ],
        hidden_per_zone=[6, 6, 6],
        hidden_kw={"rel_deadline_range": (20, 30)},
        storms=[{"id": "S1", "x": 500, "y": 460, "vx": 2.4, "vy": 1.8, "radius": 74, "surges": []}],
        wind_kw={"ticks": [0, 50, 105, 160], "max_speed": 15.5},
    )
    add(
        "E34_late_recon_anchor_trap", "F07", "Late Recon Anchor Trap", "mountain_frontier", 710704,
        "Perishable heavy hidden orders (rel_deadline 18-24t) anchored at hubs experiencing blackouts at t=50..105.",
        budget=1060,
        hubs=[(220, 250, 2), (780, 260, 2), (500, 780, 2)],
        order_count=152,
        recon_zones=[
            {"id": "R1", "x": 110, "y": 590, "radius": 88, "active_tick": 20, "expire_tick": 175},
            {"id": "R2", "x": 890, "y": 560, "radius": 88, "active_tick": 25, "expire_tick": 185},
        ],
        hidden_per_zone=[8, 8],
        hidden_kw={"min_weight": 3.5, "max_weight": 8.8, "perishable_prob": 0.75, "rel_deadline_range": (18, 24)},
        hub_blackouts=[
            {"id": "BO-1", "hub_id": "H1", "warn_tick": 35, "start_tick": 50, "end_tick": 100},
            {"id": "BO-2", "hub_id": "H2", "warn_tick": 45, "start_tick": 60, "end_tick": 110},
        ],
        wind_kw={"ticks": [0, 65, 135, 195], "max_speed": 13.0},
    )
    add(
        "E35_docked_vs_remote_hybrid_recon", "F07", "Docked vs Remote Hybrid Recon", "archipelago", 710705,
        "R1 sits 156u from H1 (auto-scanned by a docked Scout at t=20!) while R2/R3 lie at remote corners.",
        budget=1040,
        hubs=[(220, 220, 2), (780, 240, 2), (500, 790, 3)],
        order_count=150,
        recon_zones=[
            {"id": "R1", "x": 220, "y": 376, "radius": 80, "active_tick": 20, "expire_tick": 160},
            {"id": "R2", "x": 895, "y": 865, "radius": 88, "active_tick": 25, "expire_tick": 180},
            {"id": "R3", "x": 105, "y": 875, "radius": 88, "active_tick": 35, "expire_tick": 190},
        ],
        hidden_per_zone=[6, 6, 6],
        no_fly_zones=[{"id": "NFZ-1", "x": 500, "y": 500, "radius": 76, "warn_tick": 50, "start_tick": 65, "end_tick": 135}],
        storms=[{"id": "S1", "x": 650, "y": 520, "vx": -2.1, "vy": 1.7, "radius": 72, "surges": []}],
        wind_kw={"ticks": [0, 60, 125, 185], "max_speed": 13.0},
    )

    # =========================================================================
    # F08 (E36-E40): Multi-Hub Coordination, Counterflow & Relay Boundaries
    # =========================================================================
    add(
        "E36_monopoly_feeder_85pct", "F08", "Monopoly Feeder 85%", "mountain_frontier", 710801,
        "85% of 175 orders spawn at western hub H1 while 3 eastern forward hubs serve as recharge/relay stations.",
        budget=1080,
        hubs=[(135, 500, 3), (470, 270, 2), (470, 730, 2), (760, 500, 2)],
        order_count=175,
        order_kw={"hub_weights": [0.85, 0.05, 0.05, 0.05], "min_dist": 230, "max_dist": 850,
                  "dist_slack_bonus": 0.022, "cross_hub_prob": 0.72, "weight_profile": "mixed_heavy"},
        storms=[{"id": "S1", "x": 520, "y": 500, "vx": -1.6, "vy": 2.1, "radius": 74,
                 "surges": [{"warn_tick": 80, "start_tick": 90, "end_tick": 140, "surge_radius": 106}]}],
        hub_blackouts=[{"id": "BO-1", "hub_id": "H4", "warn_tick": 95, "start_tick": 110, "end_tick": 155}],
        wind_kw={"ticks": [0, 65, 130, 190], "max_speed": 13.0},
    )
    add(
        "E37_counterflow_dual_monopoly", "F08", "Counterflow Dual Monopoly", "archipelago", 710802,
        "H1 ships strictly east (>660), H2 ships strictly west (<340), and central H3 has 3 pads and 0 origin orders.",
        budget=1060,
        hubs=[(140, 500, 2), (860, 500, 2), (500, 500, 3)],
        order_count=164,
        order_kw={"special_mode": "counterflow", "dist_slack_bonus": 0.022, "weight_profile": "mixed_heavy"},
        no_fly_zones=[{"id": "NFZ-1", "x": 500, "y": 350, "radius": 76, "warn_tick": 55, "start_tick": 70, "end_tick": 140}],
        storms=[{"id": "S1", "x": 500, "y": 660, "vx": 2.0, "vy": -1.8, "radius": 72, "surges": []}],
        wind_kw={"ticks": [0, 60, 120, 180], "max_speed": 14.0},
    )
    add(
        "E38_island_chain_forced_refuel", "F08", "Island Chain Forced Refuel", "archipelago", 710803,
        "Five diagonal islands spanning 1140u end-to-end with cross-chain hauls testing recharge-hops and range limits.",
        budget=1080,
        hubs=[(95, 95, 2), (300, 300, 2), (500, 500, 2), (700, 700, 2), (905, 905, 2)],
        order_count=162,
        order_kw={"hub_weights": [0.36, 0.10, 0.08, 0.10, 0.36], "min_dist": 260, "max_dist": 880,
                  "dist_slack_bonus": 0.024, "cross_hub_prob": 0.72, "weight_profile": "mixed_heavy"},
        storms=[{"id": "S1", "x": 460, "y": 540, "vx": 2.2, "vy": -2.2, "radius": 74,
                 "surges": [{"warn_tick": 70, "start_tick": 80, "end_tick": 130, "surge_radius": 106}]}],
        hub_blackouts=[{"id": "BO-1", "hub_id": "H3", "warn_tick": 85, "start_tick": 100, "end_tick": 145}],
        wind_kw={"ticks": [0, 65, 130, 190], "max_speed": 13.5},
    )
    add(
        "E39_hub_isolation_dynamic_shift", "F08", "Hub Isolation Dynamic Shift", "valley", 710804,
        "Orders spawn exclusively in North (H1/H2) for ticks 0-115, then flip to South (H3/H4) as North blacks out.",
        budget=1040,
        hubs=[(220, 180, 2), (780, 180, 2), (220, 820, 2), (780, 820, 2)],
        order_count=170,
        order_kw={"special_mode": "phase_shift_hubs", "spawn_mode": "phase_shift", "min_dist": 130, "max_dist": 520},
        hub_blackouts=[
            {"id": "BO-1", "hub_id": "H1", "warn_tick": 100, "start_tick": 115, "end_tick": 175},
            {"id": "BO-2", "hub_id": "H2", "warn_tick": 105, "start_tick": 120, "end_tick": 180},
        ],
        no_fly_zones=[{"id": "NFZ-1", "x": 500, "y": 500, "radius": 84, "warn_tick": 95, "start_tick": 110, "end_tick": 165}],
        storms=[{"id": "S1", "x": 380, "y": 480, "vx": 2.4, "vy": 0.8, "radius": 72, "surges": []}],
        wind_kw={"ticks": [0, 65, 125, 185], "max_speed": 13.0},
    )
    add(
        "E40_split_weight_hub_specialization", "F08", "Split Weight Hub Specialization", "urban_night", 710805,
        "H1 spawns light perishable CRITICALs (<=3.8kg), H2 only Heavy freight (8-15.2kg), H3 only Runner cargo (4.1-7.4kg).",
        budget=1080,
        hubs=[(200, 240, 2), (800, 250, 3), (500, 790, 2)],
        order_count=168,
        order_kw={"weight_profile": "hub_specialized", "special_mode": "hub_specialized_perish",
                  "min_dist": 135, "max_dist": 540, "crit_prob": 0.34, "urgent_prob": 0.36},
        storms=[{"id": "S1", "x": 500, "y": 460, "vx": -2.0, "vy": 1.8, "radius": 74, "surges": []}],
        no_fly_zones=[{"id": "NFZ-1", "x": 500, "y": 320, "radius": 74, "warn_tick": 70, "start_tick": 85, "end_tick": 150}],
        wind_kw={"ticks": [0, 70, 145], "max_speed": 12.5},
    )

    # =========================================================================
    # F09 (E41-E45): Extreme Weather Couplings, Storm-Over-Hub & Wind Oscillations
    # =========================================================================
    add(
        "E41_stalled_storm_over_main_hub", "F09", "Stalled Storm Over Main Hub", "coastal_gale", 710901,
        "Slow stalled storm parked directly over central depot H1 with two surges (r=92->128) penalizing every sortie.",
        budget=1040,
        hubs=[(500, 500, 3), (180, 220, 2), (820, 780, 2)],
        order_count=164,
        order_kw={"hub_weights": [0.52, 0.24, 0.24], "min_dist": 140, "max_dist": 540},
        storms=[
            {"id": "S1", "x": 500, "y": 500, "vx": 0.0, "vy": 0.0, "radius": 92,
             "surges": [
                 {"warn_tick": 35, "start_tick": 45, "end_tick": 100, "surge_radius": 128},
                 {"warn_tick": 135, "start_tick": 145, "end_tick": 200, "surge_radius": 128},
             ]},
        ],
        no_fly_zones=[{"id": "NFZ-1", "x": 340, "y": 350, "radius": 72, "warn_tick": 75, "start_tick": 90, "end_tick": 150}],
        wind_kw={"explicit": [
            {"tick": 0, "vx": 4.0, "vy": -3.0},
            {"tick": 60, "vx": -4.0, "vy": 3.0},
            {"tick": 120, "vx": 4.0, "vy": 3.0},
            {"tick": 180, "vx": -4.0, "vy": -3.0},
        ]},
    )
    add(
        "E42_converging_pincer_cyclones", "F09", "Converging Pincer Cyclones", "coastal_gale", 710902,
        "Two massive surging cyclones converge from NW and SE directly over the central arena during ticks 75-150.",
        budget=1050,
        hubs=[(190, 210, 2), (810, 220, 2), (210, 800, 2), (790, 790, 2)],
        order_count=166,
        order_kw={"min_dist": 140, "max_dist": 550, "perishable_prob": 0.60},
        storms=[
            {"id": "S1", "x": 240, "y": 240, "vx": 2.9, "vy": 2.9, "radius": 82,
             "surges": [{"warn_tick": 65, "start_tick": 75, "end_tick": 135, "surge_radius": 122}]},
            {"id": "S2", "x": 760, "y": 760, "vx": -2.9, "vy": -2.9, "radius": 82,
             "surges": [{"warn_tick": 75, "start_tick": 85, "end_tick": 145, "surge_radius": 122}]},
        ],
        no_fly_zones=[{"id": "NFZ-1", "x": 500, "y": 260, "radius": 74, "warn_tick": 115, "start_tick": 130, "end_tick": 195}],
        wind_kw={"ticks": [0, 45, 95, 145, 195], "max_speed": 18.5},
    )
    add(
        "E43_hyper_wind_oscillation_12shifts", "F09", "Hyper Wind Oscillation (12 Shifts)", "coastal_gale", 710903,
        "12 violent wind shifts every 20 ticks (exact WIND_FORECAST_HORIZON) flipping up to +-23 u/t.",
        budget=1030,
        hubs=[(200, 240, 3), (800, 260, 2), (500, 790, 3)],
        order_count=162,
        order_kw={"min_dist": 135, "max_dist": 540, "dist_slack_bonus": 0.010},
        storms=[
            {"id": "S1", "x": 450, "y": 460, "vx": 2.2, "vy": -2.0, "radius": 80,
             "surges": [{"warn_tick": 60, "start_tick": 70, "end_tick": 125, "surge_radius": 116}]},
        ],
        wind_kw={"ticks": [0, 20, 40, 60, 80, 100, 120, 140, 160, 180, 200, 220], "max_speed": 23.0},
    )
    add(
        "E44_quad_storm_archipelago_weave", "F09", "Quad Storm Archipelago Weave", "archipelago", 710904,
        "Four agile surging storms weaving across four island depots forcing constant route re-evaluation.",
        budget=1060,
        hubs=[(175, 190, 2), (825, 200, 2), (190, 815, 2), (815, 805, 2)],
        order_count=164,
        order_kw={"min_dist": 150, "max_dist": 590, "cross_hub_prob": 0.36},
        storms=[
            {"id": "S1", "x": 340, "y": 300, "vx": 2.8, "vy": 1.6, "radius": 62,
             "surges": [{"warn_tick": 30, "start_tick": 40, "end_tick": 85, "surge_radius": 92}]},
            {"id": "S2", "x": 680, "y": 320, "vx": -2.4, "vy": 2.2, "radius": 62,
             "surges": [{"warn_tick": 75, "start_tick": 85, "end_tick": 130, "surge_radius": 92}]},
            {"id": "S3", "x": 320, "y": 700, "vx": 2.5, "vy": -2.1, "radius": 62,
             "surges": [{"warn_tick": 120, "start_tick": 130, "end_tick": 175, "surge_radius": 92}]},
            {"id": "S4", "x": 670, "y": 690, "vx": -2.7, "vy": -1.7, "radius": 62,
             "surges": [{"warn_tick": 160, "start_tick": 170, "end_tick": 215, "surge_radius": 92}]},
        ],
        wind_kw={"ticks": [0, 50, 100, 150, 200], "max_speed": 17.0},
    )
    add(
        "E45_tick0_triple_hazard_shock", "F09", "Tick-0 Triple Hazard Shock", "urban_night", 710905,
        "Tick-0 active surging storm, tick-0 active NFZ, and tick-0 blackout warning all active at frame 0.",
        budget=1020,
        hubs=[(210, 230, 2), (790, 240, 2), (500, 780, 2)],
        order_count=164,
        order_kw={"min_dist": 130, "max_dist": 540, "crit_prob": 0.34, "perishable_prob": 0.65},
        storms=[
            {"id": "S1", "x": 470, "y": 430, "vx": 2.5, "vy": -1.8, "radius": 76,
             "surges": [
                 {"warn_tick": 0, "start_tick": 0, "end_tick": 52, "surge_radius": 110},
                 {"warn_tick": 115, "start_tick": 125, "end_tick": 175, "surge_radius": 112},
             ]},
        ],
        no_fly_zones=[
            {"id": "NFZ-1", "x": 520, "y": 540, "radius": 80, "warn_tick": 0, "start_tick": 0, "end_tick": 65},
            {"id": "NFZ-2", "x": 380, "y": 360, "radius": 76, "warn_tick": 110, "start_tick": 125, "end_tick": 195},
        ],
        hub_blackouts=[
            {"id": "BO-1", "hub_id": "H1", "warn_tick": 0, "start_tick": 15, "end_tick": 65},
            {"id": "BO-2", "hub_id": "H3", "warn_tick": 120, "start_tick": 135, "end_tick": 180},
        ],
        recon_zones=[{"id": "R1", "x": 875, "y": 760, "radius": 85, "active_tick": 15, "expire_tick": 170}],
        hidden_per_zone=[8],
        wind_kw={"ticks": [0, 45, 95, 145, 195], "max_speed": 16.5},
    )

    # =========================================================================
    # F10 (E46-E50): Real-Score Championship Gauntlets & Combinatorial Stress
    # =========================================================================
    add(
        "E46_combinatorial_205_dense_gauntlet", "F10", "Combinatorial 205 Dense Gauntlet", "urban_night", 711001,
        "Max-density 205 orders (193+12), 5 hubs, 1200 budget (11-13 drones), 2 storms, 3 NFZs, 2 outages, 8 wind shifts.",
        budget=1200,
        hubs=[(170, 190, 2), (830, 200, 2), (500, 500, 2), (185, 815, 2), (815, 805, 2)],
        order_count=193,
        order_kw={"min_dist": 130, "max_dist": 600, "crit_prob": 0.34, "urgent_prob": 0.36,
                  "perishable_prob": 0.68, "weight_profile": "mixed_heavy", "cross_hub_prob": 0.36},
        storms=[
            {"id": "S1", "x": 380, "y": 350, "vx": 2.6, "vy": -2.0, "radius": 74,
             "surges": [{"warn_tick": 45, "start_tick": 55, "end_tick": 105, "surge_radius": 108}]},
            {"id": "S2", "x": 640, "y": 650, "vx": -2.4, "vy": 2.1, "radius": 74,
             "surges": [{"warn_tick": 125, "start_tick": 135, "end_tick": 185, "surge_radius": 108}]},
        ],
        no_fly_zones=[
            {"id": "NFZ-1", "x": 500, "y": 330, "radius": 74, "warn_tick": 25, "start_tick": 40, "end_tick": 105},
            {"id": "NFZ-2", "x": 340, "y": 620, "radius": 74, "warn_tick": 85, "start_tick": 100, "end_tick": 165},
            {"id": "NFZ-3", "x": 670, "y": 540, "radius": 74, "warn_tick": 145, "start_tick": 160, "end_tick": 220},
        ],
        hub_blackouts=[
            {"id": "BO-1", "hub_id": "H3", "warn_tick": 60, "start_tick": 75, "end_tick": 120},
            {"id": "BO-2", "hub_id": "H2", "warn_tick": 130, "start_tick": 145, "end_tick": 190},
        ],
        recon_zones=[
            {"id": "R1", "x": 500, "y": 105, "radius": 85, "active_tick": 20, "expire_tick": 170},
            {"id": "R2", "x": 500, "y": 895, "radius": 85, "active_tick": 35, "expire_tick": 185},
        ],
        hidden_per_zone=[6, 6],
        wind_kw={"ticks": [0, 30, 60, 90, 120, 150, 180, 210], "max_speed": 17.5},
    )
    add(
        "E47_championship_gale_cold_relay", "F10", "Championship Gale Cold Relay", "coastal_gale", 711002,
        "Coastal gale + 75% perishable cold-chain + long cross-hub frontiers + 2 storms + 2 NFZs + 2 outages + 2 recons.",
        budget=1020,
        hubs=[(155, 220, 2), (175, 780, 2), (560, 500, 2), (845, 230, 2)],
        order_count=173,
        order_kw={"hub_weights": [0.40, 0.34, 0.14, 0.12], "min_dist": 180, "max_dist": 760,
                  "dist_slack_bonus": 0.020, "crit_prob": 0.36, "urgent_prob": 0.36,
                  "perishable_prob": 0.75, "decay_range": (0.026, 0.042), "cross_hub_prob": 0.56},
        storms=[
            {"id": "S1", "x": 420, "y": 380, "vx": 2.9, "vy": -2.1, "radius": 78,
             "surges": [{"warn_tick": 50, "start_tick": 60, "end_tick": 115, "surge_radius": 114}]},
            {"id": "S2", "x": 680, "y": 640, "vx": -2.7, "vy": 2.2, "radius": 74,
             "surges": [{"warn_tick": 130, "start_tick": 140, "end_tick": 190, "surge_radius": 108}]},
        ],
        no_fly_zones=[
            {"id": "NFZ-1", "x": 490, "y": 500, "radius": 78, "warn_tick": 35, "start_tick": 50, "end_tick": 120},
            {"id": "NFZ-2", "x": 650, "y": 360, "radius": 74, "warn_tick": 120, "start_tick": 135, "end_tick": 200},
        ],
        hub_blackouts=[
            {"id": "BO-1", "hub_id": "H3", "warn_tick": 70, "start_tick": 85, "end_tick": 130},
            {"id": "BO-2", "hub_id": "H1", "warn_tick": 140, "start_tick": 155, "end_tick": 200},
        ],
        recon_zones=[
            {"id": "R1", "x": 885, "y": 780, "radius": 88, "active_tick": 25, "expire_tick": 175},
            {"id": "R2", "x": 500, "y": 115, "radius": 85, "active_tick": 40, "expire_tick": 185},
        ],
        hidden_per_zone=[6, 6],
        wind_kw={"ticks": [0, 45, 90, 135, 180], "max_speed": 19.0},
    )
    add(
        "E48_championship_austerity_blackout_chaos", "F10", "Championship Austerity Blackout Chaos", "urban_night", 711003,
        "Tight 840 budget, scarce [1,2,1] pads, 4 cascading outages, 3 NFZs, 2 surging storms, heavy freight, 2 recons.",
        budget=840,
        hubs=[(200, 230, 1), (800, 250, 2), (500, 790, 1)],
        order_count=166,
        order_kw={"weight_profile": "mixed_heavy", "min_dist": 135, "max_dist": 560,
                  "crit_prob": 0.34, "urgent_prob": 0.35, "perishable_prob": 0.65},
        storms=[
            {"id": "S1", "x": 410, "y": 410, "vx": 2.4, "vy": -1.8, "radius": 74,
             "surges": [{"warn_tick": 55, "start_tick": 65, "end_tick": 115, "surge_radius": 106}]},
            {"id": "S2", "x": 630, "y": 600, "vx": -2.3, "vy": 1.9, "radius": 72,
             "surges": [{"warn_tick": 130, "start_tick": 140, "end_tick": 185, "surge_radius": 104}]},
        ],
        no_fly_zones=[
            {"id": "NFZ-1", "x": 500, "y": 380, "radius": 76, "warn_tick": 30, "start_tick": 45, "end_tick": 105},
            {"id": "NFZ-2", "x": 380, "y": 580, "radius": 74, "warn_tick": 85, "start_tick": 100, "end_tick": 160},
            {"id": "NFZ-3", "x": 640, "y": 540, "radius": 74, "warn_tick": 145, "start_tick": 160, "end_tick": 215},
        ],
        hub_blackouts=[
            {"id": "BO-1", "hub_id": "H2", "warn_tick": 30, "start_tick": 45, "end_tick": 90},
            {"id": "BO-2", "hub_id": "H1", "warn_tick": 75, "start_tick": 90, "end_tick": 135},
            {"id": "BO-3", "hub_id": "H3", "warn_tick": 120, "start_tick": 135, "end_tick": 180},
            {"id": "BO-4", "hub_id": "H2", "warn_tick": 165, "start_tick": 180, "end_tick": 220},
        ],
        recon_zones=[
            {"id": "R1", "x": 125, "y": 620, "radius": 85, "active_tick": 25, "expire_tick": 175},
            {"id": "R2", "x": 875, "y": 620, "radius": 85, "active_tick": 40, "expire_tick": 185},
        ],
        hidden_per_zone=[6, 6],
        wind_kw={"ticks": [0, 50, 100, 150, 200], "max_speed": 16.5},
    )
    add(
        "E49_championship_endgame_crunch_239", "F10", "Championship Endgame Crunch 239", "mountain_frontier", 711004,
        "Bursty spawns up to tick 233 with tick-239 deadlines, late recon, late surging storm, and late NFZ.",
        budget=1050,
        hubs=[(190, 210, 2), (810, 230, 2), (210, 790, 2), (790, 780, 2)],
        order_count=178,
        order_kw={"spawn_mode": "endgame_surge", "last_spawn": 233, "min_dist": 145, "max_dist": 600,
                  "crit_prob": 0.38, "urgent_prob": 0.36, "perishable_prob": 0.72},
        storms=[
            {"id": "S1", "x": 480, "y": 480, "vx": 2.6, "vy": -2.0, "radius": 76,
             "surges": [
                 {"warn_tick": 60, "start_tick": 70, "end_tick": 115, "surge_radius": 108},
                 {"warn_tick": 165, "start_tick": 175, "end_tick": 225, "surge_radius": 114},
             ]},
        ],
        no_fly_zones=[
            {"id": "NFZ-1", "x": 490, "y": 390, "radius": 76, "warn_tick": 45, "start_tick": 60, "end_tick": 120},
            {"id": "NFZ-2", "x": 520, "y": 590, "radius": 78, "warn_tick": 150, "start_tick": 165, "end_tick": 235},
        ],
        hub_blackouts=[
            {"id": "BO-1", "hub_id": "H1", "warn_tick": 80, "start_tick": 95, "end_tick": 140},
            {"id": "BO-2", "hub_id": "H4", "warn_tick": 160, "start_tick": 175, "end_tick": 220},
        ],
        recon_zones=[
            {"id": "R1", "x": 500, "y": 110, "radius": 85, "active_tick": 30, "expire_tick": 150},
            {"id": "R2", "x": 500, "y": 890, "radius": 85, "active_tick": 110, "expire_tick": 215},
        ],
        hidden_per_zone=[6, 6],
        wind_kw={"ticks": [0, 50, 100, 150, 195], "max_speed": 16.0},
    )
    add(
        "E50_championship_omega_all_mechanics", "F10", "Championship Omega All Mechanics", "archipelago", 711005,
        "Ultimate realistic 200-order Final Round crucible combining every engine mechanic simultaneously.",
        budget=980,
        hubs=[(165, 200, 2), (835, 215, 1), (195, 805, 2), (815, 790, 1)],
        order_count=185,
        order_kw={"spawn_mode": "waves_3", "min_dist": 140, "max_dist": 630, "dist_slack_bonus": 0.012,
                  "crit_prob": 0.36, "urgent_prob": 0.36, "perishable_prob": 0.74,
                  "decay_range": (0.025, 0.042), "weight_profile": "mixed_heavy", "cross_hub_prob": 0.42},
        storms=[
            {"id": "S1", "x": 390, "y": 360, "vx": 2.9, "vy": -2.1, "radius": 78,
             "surges": [
                 {"warn_tick": 35, "start_tick": 45, "end_tick": 95, "surge_radius": 112},
                 {"warn_tick": 140, "start_tick": 150, "end_tick": 200, "surge_radius": 114},
             ]},
            {"id": "S2", "x": 650, "y": 640, "vx": -2.6, "vy": 2.2, "radius": 74,
             "surges": [
                 {"warn_tick": 85, "start_tick": 95, "end_tick": 145, "surge_radius": 108},
             ]},
        ],
        no_fly_zones=[
            {"id": "NFZ-1", "x": 500, "y": 460, "radius": 80, "warn_tick": 25, "start_tick": 40, "end_tick": 105},
            {"id": "NFZ-2", "x": 790, "y": 265, "radius": 74, "warn_tick": 85, "start_tick": 100, "end_tick": 160},
            {"id": "NFZ-3", "x": 380, "y": 620, "radius": 76, "warn_tick": 145, "start_tick": 160, "end_tick": 220},
        ],
        hub_blackouts=[
            {"id": "BO-1", "hub_id": "H1", "warn_tick": 40, "start_tick": 55, "end_tick": 100},
            {"id": "BO-2", "hub_id": "H3", "warn_tick": 95, "start_tick": 110, "end_tick": 155},
            {"id": "BO-3", "hub_id": "H4", "warn_tick": 145, "start_tick": 160, "end_tick": 205},
        ],
        recon_zones=[
            {"id": "R1", "x": 500, "y": 105, "radius": 85, "active_tick": 20, "expire_tick": 155},
            {"id": "R2", "x": 895, "y": 500, "radius": 85, "active_tick": 45, "expire_tick": 175},
            {"id": "R3", "x": 500, "y": 895, "radius": 85, "active_tick": 70, "expire_tick": 195},
        ],
        hidden_per_zone=[5, 5, 5],
        hidden_kw={"max_weight": 8.4, "perishable_prob": 0.45},
        wind_kw={"ticks": [0, 35, 70, 105, 140, 175, 210], "max_speed": 18.5},
    )

    return specs


def _verify_specs(specs: list[dict[str, Any]], core_ids: set[str], core_seeds: set[int]) -> None:
    if len(specs) != 50:
        raise ValueError(f"Expected exactly 50 edge-case specs, got {len(specs)}")
    seen_ids = set(core_ids)
    seen_seeds = set(core_seeds)
    fam_counts = {f: 0 for f in FAMILY_NAMES}
    for idx, s in enumerate(specs, start=1):
        expected_prefix = f"E{idx:02d}_"
        if not s["id"].startswith(expected_prefix):
            raise ValueError(f"Spec #{idx} id '{s['id']}' must start with '{expected_prefix}'")
        if s["id"] in seen_ids:
            raise ValueError(f"Duplicate scenario ID: {s['id']}")
        if s["seed"] in seen_seeds:
            raise ValueError(f"Duplicate seed: {s['seed']}")
        if s["biome"] not in VALID_BIOMES:
            raise ValueError(f"Invalid biome '{s['biome']}' in {s['id']}")
        seen_ids.add(s["id"])
        seen_seeds.add(s["seed"])
        fam_counts[s["family"]] += 1
    if any(v != 5 for v in fam_counts.values()):
        raise ValueError(f"Expected 5 maps per family F01..F10, got {fam_counts}")


def main() -> None:
    # Load existing 46-map core manifests to guarantee 100% uniqueness & zero collisions
    dev_m = json.loads((MANIFESTS_DIR / "development_manifest.json").read_text())
    val_m = json.loads((MANIFESTS_DIR / "validation_manifest.json").read_text())
    hold_m = json.loads((MANIFESTS_DIR / "holdout_manifest.json").read_text())
    core_entries = dev_m["scenarios"] + val_m["scenarios"] + hold_m["scenarios"]
    if len(core_entries) != 46:
        raise RuntimeError(f"Expected 46 core maps in D/V/H manifests, found {len(core_entries)}")

    core_ids = {e["id"] for e in core_entries}
    core_seeds = {e["seed"] for e in core_entries}
    core_hashes = {e["sha256_16"] for e in core_entries}

    specs = _edge_map_specs()
    _verify_specs(specs, core_ids, core_seeds)

    EDGE_DIR.mkdir(parents=True, exist_ok=True)
    for old in EDGE_DIR.glob("*.json"):
        old.unlink()

    edge_entries: list[dict[str, Any]] = []
    seen_hashes = set(core_hashes)

    for spec in specs:
        scenario = _build_scenario(spec)
        out_path = EDGE_DIR / f"{scenario['id']}.json"
        out_path.write_text(json.dumps(scenario, indent=2) + "\n", encoding="utf-8")
        digest = _sha256_file(out_path)
        if digest in seen_hashes:
            raise ValueError(f"Duplicate content hash detected for {scenario['id']} ({digest})")
        seen_hashes.add(digest)

        hmap = {h["id"]: h for h in scenario["hubs"]}
        orders = scenario["orders"]
        cross_hub_count = sum(
            1
            for o in orders
            if min(scenario["hubs"], key=lambda h: _dist(h["x"], h["y"], o["x"], o["y"]))["id"] != o["hub_id"]
        )
        mean_dist = round(
            sum(_dist(hmap[o["hub_id"]]["x"], hmap[o["hub_id"]]["y"], o["x"], o["y"]) for o in orders)
            / max(1, len(orders)),
            1,
        )
        edge_entries.append(
            {
                "id": scenario["id"],
                "name": scenario["name"],
                "group": "edge_cases_50",
                "category": spec["family"],
                "category_name": FAMILY_NAMES[spec["family"]],
                "path": f"edge_cases_50/{out_path.name}",
                "seed": scenario["seed"],
                "biome": scenario["biome"],
                "fleet_budget": scenario["fleet_budget"],
                "hubs": len(scenario["hubs"]),
                "total_pads": sum(h["charge_pads"] for h in scenario["hubs"]),
                "visible_orders": len(orders),
                "hidden_orders": len(scenario["hidden_orders"]),
                "total_orders": len(orders) + len(scenario["hidden_orders"]),
                "light_orders": sum(1 for o in orders if o["weight"] <= 4.0),
                "heavy_orders": sum(1 for o in orders if o["weight"] > 7.5),
                "perishable_orders": sum(1 for o in orders if o["perishable"]),
                "cross_hub_orders": cross_hub_count,
                "mean_order_dist": mean_dist,
                "recon_zones": len(scenario["recon_zones"]),
                "storms": len(scenario["storms"]),
                "storm_surges": sum(len(s.get("surges", [])) for s in scenario["storms"]),
                "no_fly_zones": len(scenario["no_fly_zones"]),
                "hub_blackouts": len(scenario["hub_blackouts"]),
                "wind_shifts": len(scenario["wind_schedule"]),
                "max_wind_component": max(
                    max(abs(w["vx"]), abs(w["vy"])) for w in scenario["wind_schedule"]
                ),
                "sha256_16": digest,
                "description": scenario["description"],
            }
        )

    edge_entries.sort(key=lambda e: e["id"])
    edge_manifest = {
        "suite_version": "2.1",
        "engine_version": "2.1.0",
        "group": "edge_cases_50",
        "count": len(edge_entries),
        "sealed_scores": False,
        "family_counts": {f: sum(1 for e in edge_entries if e["category"] == f) for f in sorted(FAMILY_NAMES)},
        "scenario_ids": [e["id"] for e in edge_entries],
        "scenarios": edge_entries,
    }
    (MANIFESTS_DIR / "edge_cases_50_manifest.json").write_text(
        json.dumps(edge_manifest, indent=2) + "\n", encoding="utf-8"
    )

    # Update all_maps_manifest.json to reflect 46 core + 50 edge_cases_50 = 96 total unique maps
    all_manifest_path = MANIFESTS_DIR / "all_maps_manifest.json"
    all_m = json.loads(all_manifest_path.read_text())
    all_m["suite_version"] = "2.1"
    all_m["core_46_maps"] = 46
    all_m["edge_cases_50_maps"] = 50
    all_m["total_maps"] = len(core_entries) + len(edge_entries)
    all_m["group_counts"] = {
        "development": dev_m["count"],
        "validation": val_m["count"],
        "holdout": hold_m["count"],
        "edge_cases_50": len(edge_entries),
    }
    all_m["edge_family_counts"] = edge_manifest["family_counts"]
    all_m["scenarios"] = core_entries + edge_entries
    all_manifest_path.write_text(json.dumps(all_m, indent=2) + "\n", encoding="utf-8")

    print(f"Generated {len(edge_entries)} unique complex edge/boundary maps in {EDGE_DIR}")
    print(f"Total unique maps in generated_maps_by_rafi: {all_m['total_maps']} (46 core D/V/H + 50 edge_cases_50)")
    for f in sorted(FAMILY_NAMES):
        cnt = sum(1 for e in edge_entries if e["category"] == f)
        print(f"  {f} ({FAMILY_NAMES[f]}): {cnt}")


if __name__ == "__main__":
    main()
