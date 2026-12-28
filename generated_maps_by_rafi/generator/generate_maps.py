#!/usr/bin/env python3
"""Deterministic generator for the 46-map Decode the Storm benchmark suite.

Replaces any previously generated scenarios inside ``generated_maps_by_rafi/``
with 46 unique, engine-verified, playable scenarios following the exact
stratified allocation:

  Group       | Count | Prefix
  ------------+-------+--------
  Development |  30   | D01..D30
  Validation  |   8   | V01..V08
  Holdout     |   8   | H01..H08
  Total       |  46   |

  Category                                        | Dev | Val | Hold | Total
  ------------------------------------------------+-----+-----+------+------
  A. Difficult Geography & Route Optimization     |  4  |  1  |  1   |   6
  B. Extreme Storms & Wind                        |  4  |  1  |  1   |   6
  C. No-Fly Zones & Complex Routes                |  4  |  1  |  1   |   6
  D. Charging Scarcity & Blackouts                |  4  |  1  |  1   |   6
  E. Perishable Cargo & Deadline Pressure         |  4  |  1  |  1   |   6
  F. Reconnaissance & Hidden Orders               |  4  |  1  |  1   |   6
  G. Fleet Coordination & Relay Challenges        |  3  |  1  |  1   |   5
  H. Adversarial Edge Cases & Combined Difficulty |  3  |  1  |  1   |   5
  Total                                           | 30  |  8  |  8   |  46

Engine compatibility: skyfleet v2.1.0 (240 ticks, 1000x1000 map, 145-205 total
orders per scenario). Original scenarios/ and skyfleet/ are never modified.
"""

from __future__ import annotations

import hashlib
import json
import math
import random
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
MAX_TICKS = 240
MAX_FLEET_SIZE = 14
MIN_TOTAL_ORDERS = 145
MAX_TOTAL_ORDERS = 205

HUB_NAMES = [
    "North Depot",
    "East Station",
    "South Base",
    "West Relay",
    "Ridge Outpost",
    "Harbor Dock",
]

CATEGORY_NAMES = {
    "A": "Difficult Geography & Route Optimization",
    "B": "Extreme Storms & Wind",
    "C": "No-Fly Zones & Complex Routes",
    "D": "Charging Scarcity & Blackouts",
    "E": "Perishable Cargo & Deadline Pressure",
    "F": "Reconnaissance & Hidden Orders",
    "G": "Fleet Coordination & Relay Challenges",
    "H": "Adversarial Edge Cases & Combined Difficulty",
}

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

DRONE_COSTS = {"SCOUT": 80, "RUNNER": 110, "HEAVY": 150}
VALID_BIOMES = {"valley", "coastal_gale", "urban_night", "mountain_frontier", "archipelago"}


def _clamp(val: float, lo: float = 45.0, hi: float = 955.0) -> float:
    return round(max(lo, min(hi, float(val))), 1)


def _dist(x1: float, y1: float, x2: float, y2: float) -> float:
    return math.hypot(x2 - x1, y2 - y1)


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
    """Build a valid mixed default fleet matching official public map conventions."""
    # Mirrors pub_01..pub_04 default mix (Scouts, Runners, Heavies spread across hubs)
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
    # Top off remaining budget with Scouts if feasible
    while len(fleet) < MAX_FLEET_SIZE and spent + DRONE_COSTS["SCOUT"] <= budget:
        fleet.append({"drone_class": "SCOUT", "home_hub": hubs[len(fleet) % len(hubs)]["id"]})
        spent += DRONE_COSTS["SCOUT"]
    if not fleet:
        fleet.append({"drone_class": "SCOUT", "home_hub": hubs[0]["id"]})
    return fleet


def _make_orders(
    rng: random.Random,
    hubs: list[dict[str, Any]],
    count: int,
    *,
    min_dist: float = 125.0,
    max_dist: float = 450.0,
    hub_weights: list[float] | None = None,
    weight_profile: str = "balanced",
    crit_prob: float = 0.24,
    urgent_prob: float = 0.34,
    perishable_prob: float = 0.50,
    decay_range: tuple[float, float] = (0.020, 0.035),
    slack_scale: float = 1.0,
    dist_slack_bonus: float = 0.0,
    last_spawn: int = 205,
    wave_spawns: bool = False,
    cluster_bias: list[tuple[float, float, float]] | None = None,
    cross_hub_prob: float = 0.22,
    include_edge_drops: list[tuple[float, float, str]] | None = None,
) -> list[dict[str, Any]]:
    """Generate realistic orders calibrated against pub_01..pub_04 statistics."""
    orders: list[dict[str, Any]] = []
    for i in range(1, count + 1):
        if hub_weights:
            hub = rng.choices(hubs, weights=hub_weights, k=1)[0]
        else:
            hub = rng.choice(hubs)

        want_cross_hub = rng.random() < cross_hub_prob
        x, y = 500.0, 500.0

        # Optionally inject targeted edge drops (e.g. drop within 25u of a hub, corner drops)
        if include_edge_drops and i <= len(include_edge_drops):
            ex, ey, ehid = include_edge_drops[i - 1]
            x, y = _clamp(ex), _clamp(ey)
            hub = next((h for h in hubs if h["id"] == ehid), hub)
        else:
            for _ in range(90):
                if cluster_bias and rng.random() < 0.62:
                    cx, cy, spread = rng.choice(cluster_bias)
                    tx = _clamp(rng.gauss(cx, spread))
                    ty = _clamp(rng.gauss(cy, spread))
                else:
                    tx = _clamp(rng.uniform(45.0, 955.0))
                    ty = _clamp(rng.uniform(45.0, 955.0))
                d = _dist(hub["x"], hub["y"], tx, ty)
                if not (min_dist <= d <= max_dist):
                    continue
                nearest_id = min(hubs, key=lambda h: _dist(h["x"], h["y"], tx, ty))["id"]
                if want_cross_hub and len(hubs) > 1 and nearest_id == hub["id"] and max_dist > 340:
                    continue
                x, y = tx, ty
                break
            else:
                # Fallback sample guaranteed within valid map bounds & distance range
                ang = rng.uniform(0.0, 2.0 * math.pi)
                r = rng.uniform(min_dist, min(max_dist, 440.0))
                x = _clamp(hub["x"] + math.cos(ang) * r)
                y = _clamp(hub["y"] + math.sin(ang) * r)

        d = _dist(hub["x"], hub["y"], x, y)
        std_prob = max(0.06, 1.0 - crit_prob - urgent_prob)
        priority = rng.choices(
            ["STANDARD", "URGENT", "CRITICAL"],
            weights=[std_prob, urgent_prob, crit_prob],
            k=1,
        )[0]

        if weight_profile == "light":
            weight = rng.uniform(1.0, 3.9) if rng.random() < 0.72 else rng.uniform(4.1, 8.2)
        elif weight_profile == "heavy":
            r_w = rng.random()
            if r_w < 0.48:
                weight = rng.uniform(7.6, 14.2)
            elif r_w < 0.80:
                weight = rng.uniform(4.1, 7.5)
            else:
                weight = rng.uniform(1.4, 4.0)
        elif weight_profile == "no_scout_light":
            # Adversarial: almost no <=4kg cargo (forces Runners/Heavies)
            weight = rng.uniform(7.6, 13.8) if rng.random() < 0.36 else rng.uniform(4.2, 7.5)
        elif weight_profile == "mixed_heavy":
            r_w = rng.random()
            if r_w < 0.32:
                weight = rng.uniform(7.6, 13.0)
            elif r_w < 0.68:
                weight = rng.uniform(4.1, 7.5)
            else:
                weight = rng.uniform(1.1, 4.0)
        else:
            # Mirrors pub_01/pub_02 (~45% <=4kg, ~29% 4-7.5kg, ~26% >7.5kg up to 11.4kg)
            r_w = rng.random()
            if r_w < 0.45:
                weight = rng.uniform(1.0, 4.0)
            elif r_w < 0.74:
                weight = rng.uniform(4.1, 7.5)
            else:
                weight = rng.uniform(7.6, 11.4)
        weight = round(min(15.5, max(1.0, weight)), 1)

        if wave_spawns:
            wave_center = rng.choice([16, 84, 152])
            spawn = int(max(0, min(last_spawn, round(rng.gauss(wave_center, 13.0)))))
        else:
            # Guarantee 1-3 orders at tick 0 like pub_01..pub_03
            if i <= 2:
                spawn = 0
            else:
                spawn = int(rng.uniform(1, last_spawn + 0.99))

        # Calibrated against pub_01..pub_04 medians
        base_slack_map = {"STANDARD": (39.5, 5.2), "URGENT": (32.0, 3.8), "CRITICAL": (24.0, 2.8)}
        base_reward_map = {"STANDARD": (106.5, 11.5), "URGENT": (133.0, 14.5), "CRITICAL": (169.0, 16.5)}
        ms, sd = base_slack_map[priority]
        mr, rd = base_reward_map[priority]
        slack = int(max(14, round(rng.gauss(ms * slack_scale + d * dist_slack_bonus, sd))))
        grace = rng.randint(18, 34)
        deadline = spawn + slack
        expire = deadline + grace
        base_reward = round(max(78.0, rng.gauss(mr + 0.022 * d, rd)), 1)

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
    perishable_prob: float = 0.25,
    rel_deadline_range: tuple[int, int] = (24, 38),
    rel_expire_gap: tuple[int, int] = (22, 33),
    decay_range: tuple[float, float] = (0.020, 0.034),
) -> list[dict[str, Any]]:
    hidden: list[dict[str, Any]] = []
    idx = 1
    for zone, cnt in zip(recon_zones, per_zone_counts):
        nearest_hub = min(hubs, key=lambda h: _dist(h["x"], h["y"], zone["x"], zone["y"]))
        for _ in range(cnt):
            ang = rng.uniform(0.0, 2.0 * math.pi)
            rad = rng.uniform(12.0, min(65.0, zone["radius"] * 0.72))
            x = _clamp(zone["x"] + math.cos(ang) * rad)
            y = _clamp(zone["y"] + math.sin(ang) * rad)
            pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], weights=[0.16, 0.34, 0.50], k=1)[0]
            rel_dl = rng.randint(*rel_deadline_range)
            rel_ex = rel_dl + rng.randint(*rel_expire_gap)
            rew = {"STANDARD": 115.0, "URGENT": 154.0, "CRITICAL": 202.0}[pri]
            perish = (pri != "STANDARD") and (rng.random() < perishable_prob)
            hidden.append(
                {
                    "id": f"HO{idx:03d}",
                    "recon_zone_id": zone["id"],
                    "x": x,
                    "y": y,
                    "hub_id": nearest_hub["id"],
                    "origin_hub_id": nearest_hub["id"],
                    "weight": round(rng.uniform(min_weight, max_weight), 1),
                    "priority": pri,
                    "rel_deadline": rel_dl,
                    "rel_expire": rel_ex,
                    "base_reward": round(max(95.0, rng.gauss(rew, 16.0)), 1),
                    "perishable": perish,
                    "decay_rate": round(rng.uniform(*decay_range), 3) if perish else 0.0,
                }
            )
            idx += 1
    return hidden


def _make_wind_schedule(
    rng: random.Random,
    ticks: list[int],
    max_speed: float = 12.0,
    reversing: bool = True,
) -> list[dict[str, Any]]:
    sched: list[dict[str, Any]] = []
    sign = 1.0 if rng.random() < 0.5 else -1.0
    for t in ticks:
        if reversing:
            vx = sign * rng.uniform(0.58 * max_speed, max_speed)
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
    orders = _make_orders(rng, hubs, spec["order_count"], **spec.get("order_kw", {}))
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

    # Guarantee Cat F recon zones require active scouting (not auto-scanned by docked Scout at tick 0)
    if spec["category"] == "F":
        for rz in recon_zones:
            nearest_hub_dist = min(_dist(h["x"], h["y"], rz["x"], rz["y"]) for h in hubs)
            if nearest_hub_dist <= 165.0:
                raise ValueError(
                    f"{spec['id']}: recon zone {rz['id']} too close to hub ({nearest_hub_dist:.1f}u <= 165u)"
                )

    wind_schedule = _make_wind_schedule(
        rng, **spec.get("wind_kw", {"ticks": [0, 65, 135, 190], "max_speed": 11.5})
    )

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
        "storms": spec.get("storms", []),
        "wind_schedule": wind_schedule,
        "no_fly_zones": spec.get("no_fly_zones", []),
        "hub_blackouts": spec.get("hub_blackouts", []),
        "recon_zones": recon_zones,
        "orders": orders,
        "hidden_orders": hidden_orders,
    }


def _map_specs() -> list[dict[str, Any]]:
    """Define exactly 46 unique scenarios (30 D, 8 V, 8 H) stratified across A-H."""
    specs: list[dict[str, Any]] = []

    def add(
        group: str,
        sid: str,
        cat: str,
        name: str,
        biome: str,
        seed: int,
        desc: str,
        **kw: Any,
    ) -> None:
        specs.append(
            {
                "group": group,
                "category": cat,
                "id": sid,
                "name": name,
                "biome": biome,
                "seed": seed,
                "description": desc,
                **kw,
            }
        )

    # =========================================================================
    # CATEGORY A: Difficult Geography & Route Optimization (4 D, 1 V, 1 H = 6)
    # =========================================================================
    add(
        "development", "D01_A_archipelago_long_hop", "A", "Archipelago Long Hop", "archipelago", 610101,
        "Four corner island depots with long cross-strait legs (240-860u) and high cross-hub routing.",
        budget=1050,
        hubs=[(145, 155, 3), (855, 165, 2), (160, 845, 2), (850, 835, 3)],
        hub_names=["NW Atoll", "NE Pier", "SW Shoal", "SE Harbor"],
        order_count=156,
        order_kw={"min_dist": 240, "max_dist": 860, "dist_slack_bonus": 0.022, "cross_hub_prob": 0.55},
        storms=[{"id": "S1", "x": 500, "y": 500, "vx": 1.9, "vy": -1.5, "radius": 74,
                 "surges": [{"warn_tick": 85, "start_tick": 95, "end_tick": 140, "surge_radius": 106}]}],
        no_fly_zones=[{"id": "NFZ-1", "x": 500, "y": 310, "radius": 72, "warn_tick": 55, "start_tick": 70, "end_tick": 135}],
        wind_kw={"ticks": [0, 60, 125, 185], "max_speed": 12.0},
    )
    add(
        "development", "D02_A_diagonal_ridge_corridor", "A", "Diagonal Ridge Corridor", "mountain_frontier", 610102,
        "Three diagonal mountain bases serving opposite-corner alpine drop clusters across a central storm.",
        budget=1000,
        hubs=[(145, 830, 3), (500, 500, 2), (855, 170, 3)],
        hub_names=["SW Foothill", "Summit Pass", "NE Crest"],
        order_count=152,
        order_kw={"min_dist": 210, "max_dist": 790, "dist_slack_bonus": 0.021, "cross_hub_prob": 0.48,
                  "cluster_bias": [(165, 165, 78), (835, 835, 78)]},
        storms=[{"id": "S1", "x": 380, "y": 360, "vx": 2.0, "vy": 1.5, "radius": 76, "surges": []}],
        no_fly_zones=[{"id": "NFZ-1", "x": 635, "y": 625, "radius": 74, "warn_tick": 70, "start_tick": 85, "end_tick": 150}],
        wind_kw={"ticks": [0, 70, 140, 200], "max_speed": 11.5},
    )
    add(
        "development", "D03_A_rim_depots_deep_basin", "A", "Rim Depots Deep Basin", "mountain_frontier", 610103,
        "All three depots sit along the north/west rim while demand concentrates deep in the southeast basin.",
        budget=1060,
        hubs=[(130, 160, 3), (520, 120, 2), (140, 560, 2)],
        hub_names=["NW Rim", "North Saddle", "West Ledge"],
        order_count=154,
        order_kw={"min_dist": 260, "max_dist": 890, "dist_slack_bonus": 0.025, "cross_hub_prob": 0.58,
                  "cluster_bias": [(825, 795, 92), (740, 560, 82)]},
        storms=[{"id": "S1", "x": 540, "y": 540, "vx": -1.6, "vy": 1.8, "radius": 75,
                 "surges": [{"warn_tick": 75, "start_tick": 85, "end_tick": 135, "surge_radius": 108}]}],
        no_fly_zones=[{"id": "NFZ-1", "x": 450, "y": 420, "radius": 70, "warn_tick": 45, "start_tick": 60, "end_tick": 125}],
        wind_kw={"ticks": [0, 65, 130, 190], "max_speed": 12.5},
    )
    add(
        "development", "D04_A_twin_valley_clusters", "A", "Twin Valley Clusters", "valley", 610104,
        "Five hubs split into two dense distant clusters (NW vs SE) with heavy inter-valley dispatch.",
        budget=1020,
        hubs=[(165, 205, 2), (295, 155, 1), (185, 330, 2), (795, 775, 2), (865, 645, 2)],
        hub_names=["Upper Mill", "North Creek", "West Bend", "Lower Basin", "East Terrace"],
        order_count=168,
        order_kw={"min_dist": 180, "max_dist": 800, "dist_slack_bonus": 0.019, "cross_hub_prob": 0.50},
        storms=[{"id": "S1", "x": 500, "y": 490, "vx": 2.2, "vy": -1.9, "radius": 76, "surges": []}],
        no_fly_zones=[{"id": "NFZ-1", "x": 515, "y": 505, "radius": 78, "warn_tick": 80, "start_tick": 95, "end_tick": 160}],
        wind_kw={"ticks": [0, 80, 155], "max_speed": 11.0},
    )
    add(
        "validation", "V01_A_archipelago_strait_hops", "A", "Archipelago Strait Hops", "archipelago", 620101,
        "Validation geography map with asymmetric island bases and long diagonal strait crossings.",
        budget=1030,
        hubs=[(145, 500, 3), (855, 185, 2), (825, 830, 2), (465, 145, 2)],
        hub_names=["West Cay", "North Reef", "South Atoll", "Mid Channel"],
        order_count=158,
        order_kw={"min_dist": 235, "max_dist": 870, "dist_slack_bonus": 0.022, "cross_hub_prob": 0.52},
        storms=[{"id": "S1", "x": 490, "y": 520, "vx": 2.0, "vy": -1.6, "radius": 75,
                 "surges": [{"warn_tick": 85, "start_tick": 95, "end_tick": 140, "surge_radius": 106}]}],
        no_fly_zones=[{"id": "NFZ-1", "x": 520, "y": 430, "radius": 72, "warn_tick": 60, "start_tick": 75, "end_tick": 140}],
        wind_kw={"ticks": [0, 65, 130, 190], "max_speed": 12.0},
    )
    add(
        "holdout", "H01_A_perimeter_ridge_basin", "A", "Perimeter Ridge Basin", "mountain_frontier", 630101,
        "Holdout geography map with three wide perimeter depots serving remote interior ridges and corners.",
        budget=990,
        hubs=[(125, 145, 3), (875, 150, 2), (500, 875, 3)],
        hub_names=["NW Bastion", "NE Watch", "South Portal"],
        order_count=160,
        order_kw={"min_dist": 245, "max_dist": 885, "dist_slack_bonus": 0.023, "cross_hub_prob": 0.54,
                  "cluster_bias": [(500, 445, 95), (255, 650, 78)]},
        storms=[{"id": "S1", "x": 510, "y": 385, "vx": -1.9, "vy": 2.1, "radius": 76,
                 "surges": [{"warn_tick": 100, "start_tick": 110, "end_tick": 155, "surge_radius": 106}]}],
        no_fly_zones=[{"id": "NFZ-1", "x": 480, "y": 520, "radius": 76, "warn_tick": 70, "start_tick": 85, "end_tick": 150}],
        wind_kw={"ticks": [0, 60, 120, 180], "max_speed": 12.5},
    )

    # =========================================================================
    # CATEGORY B: Extreme Storms & Wind (4 D, 1 V, 1 H = 6)
    # =========================================================================
    add(
        "development", "D05_B_twin_cyclone_corridor", "B", "Twin Cyclone Corridor", "coastal_gale", 610201,
        "Two large fast-drifting surging cyclones crossing central shipping lanes under 19.5u reversing gales.",
        budget=1050,
        hubs=[(200, 220, 3), (800, 260, 2), (240, 790, 2), (760, 760, 3)],
        order_count=156,
        order_kw={"min_dist": 130, "max_dist": 520, "cross_hub_prob": 0.25},
        storms=[
            {"id": "S1", "x": 380, "y": 380, "vx": 3.5, "vy": -2.4, "radius": 84,
             "surges": [{"warn_tick": 45, "start_tick": 55, "end_tick": 105, "surge_radius": 122}]},
            {"id": "S2", "x": 660, "y": 640, "vx": -3.1, "vy": 2.6, "radius": 82,
             "surges": [{"warn_tick": 115, "start_tick": 125, "end_tick": 175, "surge_radius": 120}]},
        ],
        wind_kw={"ticks": [0, 40, 85, 130, 175, 210], "max_speed": 19.5},
    )
    add(
        "development", "D06_B_triple_squall_front", "B", "Triple Squall Front", "coastal_gale", 610202,
        "Three staggered surging squalls sweeping across the map simultaneously.",
        budget=1050,
        hubs=[(190, 260, 3), (790, 230, 3), (500, 810, 3)],
        order_count=152,
        order_kw={"min_dist": 125, "max_dist": 495, "cross_hub_prob": 0.22},
        storms=[
            {"id": "S1", "x": 280, "y": 320, "vx": 2.6, "vy": 1.8, "radius": 68,
             "surges": [{"warn_tick": 50, "start_tick": 60, "end_tick": 102, "surge_radius": 98}]},
            {"id": "S2", "x": 520, "y": 500, "vx": -2.4, "vy": 2.2, "radius": 72,
             "surges": [{"warn_tick": 95, "start_tick": 105, "end_tick": 150, "surge_radius": 105}]},
            {"id": "S3", "x": 740, "y": 350, "vx": -2.8, "vy": -2.0, "radius": 66,
             "surges": [{"warn_tick": 140, "start_tick": 150, "end_tick": 195, "surge_radius": 98}]},
        ],
        wind_kw={"ticks": [0, 45, 90, 135, 180], "max_speed": 18.0},
    )
    add(
        "development", "D07_B_gale_reversal_whiplash", "B", "Gale Reversal Whiplash", "coastal_gale", 610203,
        "Extreme crosswind reversals every 35 ticks up to 22.0u/t paired with a double-surging super-storm.",
        budget=1000,
        hubs=[(210, 240, 3), (790, 300, 2), (490, 770, 3)],
        order_count=154,
        order_kw={"min_dist": 140, "max_dist": 540, "dist_slack_bonus": 0.010, "cross_hub_prob": 0.25},
        storms=[
            {"id": "S1", "x": 500, "y": 480, "vx": 3.4, "vy": -2.8, "radius": 90,
             "surges": [
                 {"warn_tick": 35, "start_tick": 45, "end_tick": 92, "surge_radius": 128},
                 {"warn_tick": 135, "start_tick": 145, "end_tick": 192, "surge_radius": 128},
             ]},
        ],
        wind_kw={"ticks": [0, 35, 70, 105, 140, 175, 210], "max_speed": 22.0},
    )
    add(
        "development", "D08_B_chained_ocean_surges", "B", "Chained Ocean Surges", "archipelago", 610204,
        "Two ocean storms chaining back-to-back overlapping surges from tick 35 through tick 205.",
        budget=1040,
        hubs=[(180, 180, 2), (820, 210, 3), (200, 810, 3), (810, 790, 2)],
        order_count=160,
        order_kw={"min_dist": 135, "max_dist": 530, "cross_hub_prob": 0.28},
        storms=[
            {"id": "S1", "x": 450, "y": 430, "vx": 2.9, "vy": -2.1, "radius": 80,
             "surges": [
                 {"warn_tick": 25, "start_tick": 35, "end_tick": 82, "surge_radius": 115},
                 {"warn_tick": 100, "start_tick": 110, "end_tick": 160, "surge_radius": 118},
             ]},
            {"id": "S2", "x": 580, "y": 620, "vx": -2.7, "vy": 1.9, "radius": 78,
             "surges": [
                 {"warn_tick": 70, "start_tick": 80, "end_tick": 125, "surge_radius": 112},
                 {"warn_tick": 150, "start_tick": 160, "end_tick": 205, "surge_radius": 116},
             ]},
        ],
        wind_kw={"ticks": [0, 50, 100, 150, 200], "max_speed": 19.0},
    )
    add(
        "validation", "V02_B_crosswind_tempest_lanes", "B", "Crosswind Tempest Lanes", "coastal_gale", 620201,
        "Validation storm map with twin surging systems and 6 rapid crosswind reversals.",
        budget=1030,
        hubs=[(210, 230, 3), (780, 240, 3), (490, 780, 2)],
        order_count=156,
        order_kw={"min_dist": 130, "max_dist": 520, "cross_hub_prob": 0.24},
        storms=[
            {"id": "S1", "x": 420, "y": 400, "vx": 3.2, "vy": 2.1, "radius": 82,
             "surges": [{"warn_tick": 55, "start_tick": 65, "end_tick": 115, "surge_radius": 120}]},
            {"id": "S2", "x": 650, "y": 610, "vx": -3.0, "vy": -2.3, "radius": 78,
             "surges": [{"warn_tick": 125, "start_tick": 135, "end_tick": 185, "surge_radius": 116}]},
        ],
        wind_kw={"ticks": [0, 40, 80, 120, 160, 200], "max_speed": 20.5},
    )
    add(
        "holdout", "H02_B_cyclone_triad_gales", "B", "Cyclone Triad Gales", "coastal_gale", 630201,
        "Holdout weather map with three drifting surging squalls and 6 strong gale shifts.",
        budget=1010,
        hubs=[(175, 210, 3), (825, 220, 2), (195, 805, 2), (805, 795, 3)],
        order_count=162,
        order_kw={"min_dist": 135, "max_dist": 530, "cross_hub_prob": 0.26},
        storms=[
            {"id": "S1", "x": 360, "y": 450, "vx": 3.1, "vy": -2.2, "radius": 76,
             "surges": [{"warn_tick": 40, "start_tick": 50, "end_tick": 98, "surge_radius": 112}]},
            {"id": "S2", "x": 640, "y": 380, "vx": -2.9, "vy": 2.5, "radius": 74,
             "surges": [{"warn_tick": 100, "start_tick": 110, "end_tick": 156, "surge_radius": 110}]},
            {"id": "S3", "x": 500, "y": 720, "vx": 2.5, "vy": -2.8, "radius": 72,
             "surges": [{"warn_tick": 155, "start_tick": 165, "end_tick": 210, "surge_radius": 108}]},
        ],
        wind_kw={"ticks": [0, 35, 75, 115, 155, 195], "max_speed": 21.0},
    )

    # =========================================================================
    # CATEGORY C: No-Fly Zones & Complex Routes (4 D, 1 V, 1 H = 6)
    # =========================================================================
    add(
        "development", "D09_C_central_barrier_nfz", "C", "Central Barrier NFZ", "urban_night", 610301,
        "Overlapping central no-fly zones erect a vertical barrier between east and west depots.",
        budget=1000,
        hubs=[(190, 500, 3), (810, 500, 3), (500, 175, 2)],
        order_count=156,
        order_kw={"min_dist": 140, "max_dist": 560, "cross_hub_prob": 0.30},
        no_fly_zones=[
            {"id": "NFZ-1", "x": 500, "y": 430, "radius": 92, "warn_tick": 25, "start_tick": 40, "end_tick": 135},
            {"id": "NFZ-2", "x": 500, "y": 600, "radius": 88, "warn_tick": 40, "start_tick": 55, "end_tick": 160},
            {"id": "NFZ-3", "x": 500, "y": 510, "radius": 84, "warn_tick": 145, "start_tick": 160, "end_tick": 225},
        ],
        storms=[{"id": "S1", "x": 340, "y": 290, "vx": 1.9, "vy": 1.4, "radius": 68, "surges": []}],
        wind_kw={"ticks": [0, 75, 150], "max_speed": 11.0},
    )
    add(
        "development", "D10_C_clockwork_lane_bans", "C", "Clockwork Lane Bans", "urban_night", 610302,
        "Four rotating corridor NFZs sequentially close the north, east, south, and west transit lanes.",
        budget=1020,
        hubs=[(220, 220, 2), (780, 220, 2), (220, 780, 2), (780, 780, 2)],
        order_count=160,
        order_kw={"min_dist": 130, "max_dist": 510, "cross_hub_prob": 0.28},
        no_fly_zones=[
            {"id": "NFZ-1", "x": 500, "y": 260, "radius": 84, "warn_tick": 15, "start_tick": 30, "end_tick": 88},
            {"id": "NFZ-2", "x": 740, "y": 500, "radius": 84, "warn_tick": 60, "start_tick": 75, "end_tick": 135},
            {"id": "NFZ-3", "x": 500, "y": 740, "radius": 84, "warn_tick": 110, "start_tick": 125, "end_tick": 185},
            {"id": "NFZ-4", "x": 260, "y": 500, "radius": 84, "warn_tick": 160, "start_tick": 175, "end_tick": 230},
        ],
        wind_kw={"ticks": [0, 65, 130, 195], "max_speed": 12.0},
    )
    add(
        "development", "D11_C_depot_ring_exclusions", "C", "Depot Ring Exclusions", "valley", 610303,
        "Timed NFZs encroach directly on and adjacent to hubs, testing docked-in-NFZ safety and exit timing.",
        budget=1000,
        hubs=[(230, 240, 3), (770, 290, 3), (490, 780, 3)],
        order_count=152,
        order_kw={"min_dist": 125, "max_dist": 490, "cross_hub_prob": 0.25},
        no_fly_zones=[
            {"id": "NFZ-1", "x": 255, "y": 265, "radius": 85, "warn_tick": 35, "start_tick": 50, "end_tick": 105},
            {"id": "NFZ-2", "x": 740, "y": 310, "radius": 82, "warn_tick": 95, "start_tick": 110, "end_tick": 165},
            {"id": "NFZ-3", "x": 490, "y": 700, "radius": 78, "warn_tick": 150, "start_tick": 165, "end_tick": 220},
        ],
        storms=[{"id": "S1", "x": 500, "y": 460, "vx": -1.8, "vy": 1.6, "radius": 70, "surges": []}],
        wind_kw={"ticks": [0, 80, 160], "max_speed": 11.5},
    )
    add(
        "development", "D12_C_slalom_chokepoints", "C", "Slalom Chokepoints", "mountain_frontier", 610304,
        "Three offset slalom NFZs plus a central moving storm force continuous S-curve time-dependent paths.",
        budget=1050,
        hubs=[(145, 500, 3), (855, 500, 3), (500, 165, 2), (500, 835, 2)],
        order_count=164,
        order_kw={"min_dist": 150, "max_dist": 560, "cross_hub_prob": 0.34},
        no_fly_zones=[
            {"id": "NFZ-1", "x": 360, "y": 390, "radius": 84, "warn_tick": 20, "start_tick": 35, "end_tick": 140},
            {"id": "NFZ-2", "x": 520, "y": 620, "radius": 88, "warn_tick": 35, "start_tick": 50, "end_tick": 160},
            {"id": "NFZ-3", "x": 670, "y": 380, "radius": 84, "warn_tick": 85, "start_tick": 100, "end_tick": 205},
        ],
        storms=[{"id": "S1", "x": 500, "y": 490, "vx": 2.4, "vy": -1.7, "radius": 72, "surges": []}],
        wind_kw={"ticks": [0, 60, 125, 185], "max_speed": 12.5},
    )
    add(
        "validation", "V03_C_double_lockdown_grid", "C", "Double Lockdown Grid", "urban_night", 620301,
        "Validation NFZ map combining paired central barriers with a late depot-edge exclusion zone.",
        budget=1010,
        hubs=[(195, 260, 3), (805, 260, 3), (500, 800, 2)],
        order_count=158,
        order_kw={"min_dist": 135, "max_dist": 520, "cross_hub_prob": 0.28},
        no_fly_zones=[
            {"id": "NFZ-1", "x": 495, "y": 350, "radius": 86, "warn_tick": 25, "start_tick": 40, "end_tick": 120},
            {"id": "NFZ-2", "x": 495, "y": 555, "radius": 82, "warn_tick": 70, "start_tick": 85, "end_tick": 165},
            {"id": "NFZ-3", "x": 765, "y": 310, "radius": 74, "warn_tick": 135, "start_tick": 150, "end_tick": 215},
        ],
        storms=[{"id": "S1", "x": 360, "y": 600, "vx": 2.0, "vy": -1.8, "radius": 68, "surges": []}],
        wind_kw={"ticks": [0, 70, 145], "max_speed": 12.0},
    )
    add(
        "holdout", "H03_C_labyrinth_airspace", "C", "Labyrinth Airspace", "urban_night", 630301,
        "Holdout NFZ map with four interlocking staggered airspace closures and a drifting storm.",
        budget=1000,
        hubs=[(165, 210, 3), (835, 225, 2), (200, 805, 2), (820, 785, 3)],
        order_count=162,
        order_kw={"min_dist": 140, "max_dist": 540, "cross_hub_prob": 0.30},
        no_fly_zones=[
            {"id": "NFZ-1", "x": 460, "y": 330, "radius": 84, "warn_tick": 20, "start_tick": 35, "end_tick": 115},
            {"id": "NFZ-2", "x": 620, "y": 510, "radius": 88, "warn_tick": 55, "start_tick": 70, "end_tick": 155},
            {"id": "NFZ-3", "x": 390, "y": 640, "radius": 82, "warn_tick": 100, "start_tick": 115, "end_tick": 195},
            {"id": "NFZ-4", "x": 520, "y": 460, "radius": 80, "warn_tick": 155, "start_tick": 170, "end_tick": 228},
        ],
        storms=[{"id": "S1", "x": 280, "y": 440, "vx": 1.8, "vy": 1.5, "radius": 66, "surges": []}],
        wind_kw={"ticks": [0, 60, 125, 185], "max_speed": 13.0},
    )

    # =========================================================================
    # CATEGORY D: Charging Scarcity & Blackouts (4 D, 1 V, 1 H = 6)
    # =========================================================================
    add(
        "development", "D13_D_single_pad_bottleneck", "D", "Single Pad Bottleneck", "urban_night", 610401,
        "Four active hubs with only 1 charging pad each (4 total pads) plus a mid-run outage on H1.",
        budget=1050,
        hubs=[(210, 220, 1), (790, 230, 1), (220, 780, 1), (780, 770, 1)],
        order_count=166,
        order_kw={"min_dist": 125, "max_dist": 490, "cross_hub_prob": 0.25},
        hub_blackouts=[
            {"id": "BO-1", "hub_id": "H1", "warn_tick": 65, "start_tick": 80, "end_tick": 122},
        ],
        storms=[{"id": "S1", "x": 500, "y": 500, "vx": 2.0, "vy": -1.6, "radius": 72, "surges": []}],
        wind_kw={"ticks": [0, 80, 160], "max_speed": 11.0},
    )
    add(
        "development", "D14_D_rolling_grid_blackouts", "D", "Rolling Grid Blackouts", "urban_night", 610402,
        "Sequential 45-tick blackouts rotate across all three hubs in turn while an NFZ blocks the center.",
        budget=1020,
        hubs=[(220, 240, 2), (780, 260, 2), (500, 790, 2)],
        order_count=160,
        order_kw={"min_dist": 125, "max_dist": 485, "cross_hub_prob": 0.25},
        hub_blackouts=[
            {"id": "BO-1", "hub_id": "H1", "warn_tick": 25, "start_tick": 40, "end_tick": 85},
            {"id": "BO-2", "hub_id": "H2", "warn_tick": 75, "start_tick": 90, "end_tick": 135},
            {"id": "BO-3", "hub_id": "H3", "warn_tick": 125, "start_tick": 140, "end_tick": 185},
        ],
        no_fly_zones=[{"id": "NFZ-1", "x": 500, "y": 460, "radius": 70, "warn_tick": 85, "start_tick": 100, "end_tick": 150}],
        wind_kw={"ticks": [0, 70, 145], "max_speed": 11.5},
    )
    add(
        "development", "D15_D_overlapping_dual_outage", "D", "Overlapping Dual Outage", "valley", 610403,
        "Two hubs lose power simultaneously during peak ticks 80-125, funneling the fleet to one powered hub.",
        budget=1000,
        hubs=[(200, 260, 2), (800, 280, 2), (500, 780, 2)],
        order_count=156,
        order_kw={"min_dist": 130, "max_dist": 510, "cross_hub_prob": 0.26},
        hub_blackouts=[
            {"id": "BO-1", "hub_id": "H1", "warn_tick": 55, "start_tick": 70, "end_tick": 125},
            {"id": "BO-2", "hub_id": "H2", "warn_tick": 65, "start_tick": 80, "end_tick": 135},
            {"id": "BO-3", "hub_id": "H3", "warn_tick": 145, "start_tick": 160, "end_tick": 205},
        ],
        storms=[{"id": "S1", "x": 500, "y": 430, "vx": -1.8, "vy": 1.9, "radius": 76, "surges": []}],
        wind_kw={"ticks": [0, 65, 130, 190], "max_speed": 12.0},
    )
    add(
        "development", "D16_D_austerity_pad_famine", "D", "Austerity Pad Famine", "coastal_gale", 610404,
        "Tight 820 credit budget with only 4 pads total and a prolonged 70-tick outage at the main depot.",
        budget=820,
        hubs=[(230, 250, 2), (770, 310, 1), (490, 780, 1)],
        order_count=152,
        order_kw={"min_dist": 125, "max_dist": 490, "cross_hub_prob": 0.25},
        hub_blackouts=[
            {"id": "BO-1", "hub_id": "H1", "warn_tick": 45, "start_tick": 60, "end_tick": 130},
            {"id": "BO-2", "hub_id": "H2", "warn_tick": 135, "start_tick": 150, "end_tick": 195},
        ],
        storms=[{"id": "S1", "x": 420, "y": 530, "vx": 2.3, "vy": -1.8, "radius": 74, "surges": []}],
        wind_kw={"ticks": [0, 75, 150], "max_speed": 13.5},
    )
    add(
        "validation", "V04_D_cascading_brownouts", "D", "Cascading Brownouts", "urban_night", 620401,
        "Validation power map with 4 total pads across 3 hubs and cascading overlapping brownouts.",
        budget=950,
        hubs=[(200, 240, 1), (800, 250, 2), (500, 790, 1)],
        order_count=158,
        order_kw={"min_dist": 125, "max_dist": 500, "cross_hub_prob": 0.24},
        hub_blackouts=[
            {"id": "BO-1", "hub_id": "H2", "warn_tick": 35, "start_tick": 50, "end_tick": 100},
            {"id": "BO-2", "hub_id": "H1", "warn_tick": 90, "start_tick": 105, "end_tick": 155},
            {"id": "BO-3", "hub_id": "H3", "warn_tick": 115, "start_tick": 130, "end_tick": 175},
        ],
        wind_kw={"ticks": [0, 60, 125, 185], "max_speed": 12.0},
    )
    add(
        "holdout", "H04_D_dark_grid_rationing", "D", "Dark Grid Rationing", "urban_night", 630401,
        "Holdout power map with 4 low-pad hubs (1/1/2/1) and four cascading multi-hub outages.",
        budget=970,
        hubs=[(190, 200, 1), (810, 210, 1), (210, 800, 2), (790, 790, 1)],
        order_count=164,
        order_kw={"min_dist": 125, "max_dist": 505, "cross_hub_prob": 0.25},
        hub_blackouts=[
            {"id": "BO-1", "hub_id": "H1", "warn_tick": 30, "start_tick": 45, "end_tick": 95},
            {"id": "BO-2", "hub_id": "H3", "warn_tick": 70, "start_tick": 85, "end_tick": 140},
            {"id": "BO-3", "hub_id": "H2", "warn_tick": 120, "start_tick": 135, "end_tick": 185},
            {"id": "BO-4", "hub_id": "H4", "warn_tick": 155, "start_tick": 170, "end_tick": 215},
        ],
        storms=[{"id": "S1", "x": 500, "y": 500, "vx": 2.1, "vy": -1.7, "radius": 70, "surges": []}],
        wind_kw={"ticks": [0, 65, 135, 195], "max_speed": 12.5},
    )

    # =========================================================================
    # CATEGORY E: Perishable Cargo & Deadline Pressure (4 D, 1 V, 1 H = 6)
    # =========================================================================
    add(
        "development", "D17_E_cryo_cold_chain_blitz", "E", "Cryo Cold Chain Blitz", "urban_night", 610501,
        "Very high perishable ratio (85%) with steep decay (0.032-0.048/t), central NFZ, and H1 blackout.",
        budget=1020,
        hubs=[(220, 260, 2), (780, 280, 2), (500, 770, 2)],
        order_count=172,
        order_kw={"crit_prob": 0.36, "urgent_prob": 0.40, "perishable_prob": 0.85,
                  "decay_range": (0.032, 0.048), "slack_scale": 0.90, "cross_hub_prob": 0.26},
        no_fly_zones=[{"id": "NFZ-1", "x": 560, "y": 460, "radius": 72, "warn_tick": 50, "start_tick": 65, "end_tick": 130}],
        hub_blackouts=[{"id": "BO-1", "hub_id": "H1", "warn_tick": 85, "start_tick": 100, "end_tick": 140}],
        wind_kw={"ticks": [0, 80, 160], "max_speed": 11.5},
    )
    add(
        "development", "D18_E_critical_sla_crunch", "E", "Critical SLA Crunch", "valley", 610502,
        "46% CRITICAL and 34% URGENT orders with compressed 0.78x deadlines rewarding fast turnaround.",
        budget=1050,
        hubs=[(210, 230, 3), (790, 250, 3), (490, 790, 3)],
        order_count=176,
        order_kw={"crit_prob": 0.46, "urgent_prob": 0.34, "perishable_prob": 0.68,
                  "decay_range": (0.025, 0.038), "slack_scale": 0.78, "cross_hub_prob": 0.22},
        storms=[{"id": "S1", "x": 460, "y": 510, "vx": 2.2, "vy": -1.7, "radius": 74, "surges": []}],
        wind_kw={"ticks": [0, 70, 145], "max_speed": 12.0},
    )
    add(
        "development", "D19_E_medical_wave_surges", "E", "Medical Wave Surges", "urban_night", 610503,
        "Three intense synchronized bursts of perishable medical drops (186 orders) across four depots.",
        budget=1000,
        hubs=[(220, 240, 2), (780, 240, 2), (240, 780, 2), (760, 780, 2)],
        order_count=186,
        order_kw={"wave_spawns": True, "crit_prob": 0.38, "urgent_prob": 0.38,
                  "perishable_prob": 0.80, "decay_range": (0.028, 0.044), "slack_scale": 0.88,
                  "cross_hub_prob": 0.25},
        no_fly_zones=[{"id": "NFZ-1", "x": 500, "y": 500, "radius": 74, "warn_tick": 70, "start_tick": 85, "end_tick": 145}],
        wind_kw={"ticks": [0, 65, 130, 190], "max_speed": 11.0},
    )
    add(
        "development", "D20_E_long_range_cold_chain", "E", "Long Range Cold Chain", "mountain_frontier", 610504,
        "Long-distance (210-710u) perishable deliveries forcing tradeoffs between Scout speed and batching.",
        budget=1080,
        hubs=[(170, 200, 3), (830, 240, 2), (500, 820, 3)],
        order_count=162,
        order_kw={"min_dist": 210, "max_dist": 710, "dist_slack_bonus": 0.019,
                  "crit_prob": 0.34, "urgent_prob": 0.38, "perishable_prob": 0.76,
                  "decay_range": (0.024, 0.036), "slack_scale": 0.92, "cross_hub_prob": 0.42},
        storms=[{"id": "S1", "x": 520, "y": 460, "vx": -1.8, "vy": 2.0, "radius": 74,
                 "surges": [{"warn_tick": 80, "start_tick": 90, "end_tick": 135, "surge_radius": 104}]}],
        wind_kw={"ticks": [0, 75, 150], "max_speed": 12.5},
    )
    add(
        "validation", "V05_E_perishable_rush_waves", "E", "Perishable Rush Waves", "urban_night", 620501,
        "Validation perishable map with wave surges, 40% CRITICAL, 82% perishable, and tight 0.85x SLA.",
        budget=1020,
        hubs=[(210, 250, 2), (790, 260, 2), (500, 780, 2)],
        order_count=178,
        order_kw={"wave_spawns": True, "crit_prob": 0.40, "urgent_prob": 0.36,
                  "perishable_prob": 0.82, "decay_range": (0.030, 0.045), "slack_scale": 0.85,
                  "cross_hub_prob": 0.26},
        no_fly_zones=[{"id": "NFZ-1", "x": 520, "y": 450, "radius": 72, "warn_tick": 60, "start_tick": 75, "end_tick": 135}],
        wind_kw={"ticks": [0, 70, 140], "max_speed": 12.0},
    )
    add(
        "holdout", "H05_E_thermal_deadline_storm", "E", "Thermal Deadline Storm", "urban_night", 630501,
        "Holdout cold-chain map with synchronized medical bursts, fast decay, storm, and H2 outage.",
        budget=1000,
        hubs=[(200, 220, 2), (800, 240, 2), (240, 790, 2), (780, 770, 2)],
        order_count=184,
        order_kw={"wave_spawns": True, "crit_prob": 0.42, "urgent_prob": 0.36,
                  "perishable_prob": 0.85, "decay_range": (0.030, 0.046), "slack_scale": 0.82,
                  "cross_hub_prob": 0.25},
        storms=[{"id": "S1", "x": 510, "y": 490, "vx": 2.0, "vy": -1.8, "radius": 70, "surges": []}],
        hub_blackouts=[{"id": "BO-1", "hub_id": "H2", "warn_tick": 80, "start_tick": 95, "end_tick": 135}],
        wind_kw={"ticks": [0, 65, 130, 195], "max_speed": 11.5},
    )

    # =========================================================================
    # CATEGORY F: Reconnaissance & Hidden Orders (4 D, 1 V, 1 H = 6)
    # All recon centers placed > 175u from every hub to require active scouting!
    # =========================================================================
    add(
        "development", "D21_F_opposite_corner_recon", "F", "Opposite Corner Recon", "archipelago", 610601,
        "Two opposite-edge recon zones (>200u from hubs) concealing 10 high-value hidden orders.",
        budget=1050,
        hubs=[(260, 260, 3), (740, 270, 2), (270, 740, 2), (740, 740, 3)],
        order_count=148,
        recon_zones=[
            {"id": "R1", "x": 110, "y": 890, "radius": 90, "active_tick": 20, "expire_tick": 185},
            {"id": "R2", "x": 890, "y": 110, "radius": 90, "active_tick": 30, "expire_tick": 190},
        ],
        hidden_per_zone=[5, 5],
        storms=[{"id": "S1", "x": 500, "y": 500, "vx": 2.0, "vy": -1.6, "radius": 72, "surges": []}],
        wind_kw={"ticks": [0, 65, 135, 190], "max_speed": 11.5},
    )
    add(
        "development", "D22_F_tri_sector_intel_sweep", "F", "Tri-Sector Intel Sweep", "mountain_frontier", 610602,
        "Three dispersed perimeter recon sectors hiding 12 mostly CRITICAL/perishable orders.",
        budget=1050,
        hubs=[(250, 270, 3), (750, 300, 2), (495, 760, 3)],
        order_count=145,
        recon_zones=[
            {"id": "R1", "x": 500, "y": 115, "radius": 85, "active_tick": 15, "expire_tick": 175},
            {"id": "R2", "x": 885, "y": 620, "radius": 85, "active_tick": 25, "expire_tick": 185},
            {"id": "R3", "x": 115, "y": 640, "radius": 85, "active_tick": 35, "expire_tick": 195},
        ],
        hidden_per_zone=[4, 4, 4],
        hidden_kw={"perishable_prob": 0.45},
        no_fly_zones=[{"id": "NFZ-1", "x": 520, "y": 460, "radius": 70, "warn_tick": 55, "start_tick": 70, "end_tick": 135}],
        wind_kw={"ticks": [0, 70, 145], "max_speed": 12.0},
    )
    add(
        "development", "D23_F_narrow_window_recon", "F", "Narrow Window Recon", "coastal_gale", 610603,
        "Two recon sectors with short 85-tick active windows and tight 20-30t relative deadlines in gales.",
        budget=1020,
        hubs=[(230, 250, 3), (770, 265, 2), (500, 780, 3)],
        order_count=150,
        recon_zones=[
            {"id": "R1", "x": 865, "y": 530, "radius": 85, "active_tick": 25, "expire_tick": 110},
            {"id": "R2", "x": 135, "y": 540, "radius": 85, "active_tick": 75, "expire_tick": 160},
        ],
        hidden_per_zone=[6, 6],
        hidden_kw={"rel_deadline_range": (20, 30)},
        storms=[{"id": "S1", "x": 500, "y": 420, "vx": 2.4, "vy": 1.6, "radius": 74, "surges": []}],
        wind_kw={"ticks": [0, 50, 105, 160], "max_speed": 15.0},
    )
    add(
        "development", "D24_F_heavy_hidden_supply", "F", "Heavy Hidden Supply", "valley", 610604,
        "Two recon zones concealing heavier 4.0-9.8 kg cargo requiring Runners/Heavies poised to load.",
        budget=1080,
        hubs=[(240, 255, 3), (755, 300, 3), (500, 770, 2)],
        order_count=146,
        recon_zones=[
            {"id": "R1", "x": 495, "y": 120, "radius": 90, "active_tick": 20, "expire_tick": 180},
            {"id": "R2", "x": 865, "y": 805, "radius": 90, "active_tick": 30, "expire_tick": 190},
        ],
        hidden_per_zone=[6, 6],
        hidden_kw={"min_weight": 4.0, "max_weight": 9.8},
        no_fly_zones=[{"id": "NFZ-1", "x": 530, "y": 520, "radius": 72, "warn_tick": 65, "start_tick": 80, "end_tick": 145}],
        wind_kw={"ticks": [0, 75, 150], "max_speed": 11.0},
    )
    add(
        "validation", "V06_F_dual_perimeter_recon", "F", "Dual Perimeter Recon", "archipelago", 620601,
        "Validation recon map with two opposite perimeter sectors and 12 mixed-weight hidden orders.",
        budget=1040,
        hubs=[(245, 255, 3), (760, 265, 2), (500, 775, 3)],
        order_count=148,
        recon_zones=[
            {"id": "R1", "x": 140, "y": 785, "radius": 88, "active_tick": 20, "expire_tick": 175},
            {"id": "R2", "x": 875, "y": 515, "radius": 88, "active_tick": 30, "expire_tick": 185},
        ],
        hidden_per_zone=[6, 6],
        hidden_kw={"max_weight": 7.4, "perishable_prob": 0.35},
        storms=[{"id": "S1", "x": 500, "y": 480, "vx": -2.1, "vy": 1.7, "radius": 72, "surges": []}],
        wind_kw={"ticks": [0, 65, 130, 190], "max_speed": 12.5},
    )
    add(
        "holdout", "H06_F_blind_tri_recon_ops", "F", "Blind Tri-Recon Ops", "mountain_frontier", 630601,
        "Holdout recon map with three timed perimeter recon sectors concealing 15 high-priority orders.",
        budget=1050,
        hubs=[(240, 245, 3), (760, 255, 2), (255, 765, 2), (745, 755, 3)],
        order_count=145,
        recon_zones=[
            {"id": "R1", "x": 500, "y": 110, "radius": 85, "active_tick": 20, "expire_tick": 160},
            {"id": "R2", "x": 890, "y": 505, "radius": 85, "active_tick": 35, "expire_tick": 175},
            {"id": "R3", "x": 500, "y": 890, "radius": 85, "active_tick": 50, "expire_tick": 190},
        ],
        hidden_per_zone=[5, 5, 5],
        hidden_kw={"max_weight": 7.8, "perishable_prob": 0.40},
        no_fly_zones=[{"id": "NFZ-1", "x": 500, "y": 490, "radius": 70, "warn_tick": 70, "start_tick": 85, "end_tick": 145}],
        wind_kw={"ticks": [0, 65, 135, 195], "max_speed": 12.0},
    )

    # =========================================================================
    # CATEGORY G: Fleet Coordination & Relay Challenges (3 D, 1 V, 1 H = 5)
    # =========================================================================
    add(
        "development", "D25_G_central_hub_and_spoke", "G", "Central Hub-and-Spoke", "mountain_frontier", 610701,
        "70% of orders originate from central depot H1 with long outward spokes toward outer relay pads.",
        budget=1100,
        hubs=[(500, 500, 3), (170, 210, 2), (830, 210, 2), (500, 860, 2)],
        hub_names=["Central Core", "NW Spoke", "NE Spoke", "South Spoke"],
        order_count=166,
        order_kw={"hub_weights": [0.70, 0.10, 0.10, 0.10], "min_dist": 195, "max_dist": 650,
                  "dist_slack_bonus": 0.019, "weight_profile": "mixed_heavy", "cross_hub_prob": 0.65},
        storms=[{"id": "S1", "x": 340, "y": 350, "vx": 1.8, "vy": 1.5, "radius": 70, "surges": []}],
        wind_kw={"ticks": [0, 75, 150], "max_speed": 11.0},
    )
    add(
        "development", "D26_G_heavy_freight_surge", "G", "Heavy Freight Surge", "valley", 610702,
        "Heavy-dominated cargo manifest (48% 7.6-14.2kg) stressing Heavy drone drafting, batching, and range.",
        budget=1100,
        hubs=[(210, 230, 3), (790, 270, 3), (490, 780, 3)],
        order_count=156,
        order_kw={"weight_profile": "heavy", "min_dist": 125, "max_dist": 525, "cross_hub_prob": 0.25},
        no_fly_zones=[{"id": "NFZ-1", "x": 500, "y": 480, "radius": 76, "warn_tick": 60, "start_tick": 75, "end_tick": 140}],
        hub_blackouts=[{"id": "BO-1", "hub_id": "H2", "warn_tick": 90, "start_tick": 105, "end_tick": 145}],
        wind_kw={"ticks": [0, 80, 160], "max_speed": 10.5},
    )
    add(
        "development", "D27_G_linear_relay_spine", "G", "Linear Relay Spine", "archipelago", 610703,
        "Four collinear spine hubs encouraging intermediate recharge stops or same-tick UNLOAD->LOAD relays.",
        budget=1080,
        hubs=[(125, 500, 3), (375, 500, 2), (625, 500, 2), (875, 500, 3)],
        hub_names=["West Terminus", "Mid-West Pier", "Mid-East Pier", "East Terminus"],
        order_count=162,
        order_kw={"hub_weights": [0.42, 0.08, 0.08, 0.42], "min_dist": 250, "max_dist": 850,
                  "dist_slack_bonus": 0.023, "weight_profile": "mixed_heavy", "cross_hub_prob": 0.72},
        storms=[{"id": "S1", "x": 500, "y": 320, "vx": 0.0, "vy": 2.3, "radius": 72,
                 "surges": [{"warn_tick": 80, "start_tick": 90, "end_tick": 140, "surge_radius": 104}]}],
        wind_kw={"ticks": [0, 65, 135, 195], "max_speed": 12.0},
    )
    add(
        "validation", "V07_G_corridor_trunk_relay", "G", "Corridor Trunk Relay", "archipelago", 620701,
        "Validation relay map pairing a three-hub collinear trunk with heavy cargo and long cross-corridor hauls.",
        budget=1080,
        hubs=[(145, 490, 3), (495, 500, 2), (855, 510, 3)],
        hub_names=["West Trunk", "Central Bridge", "East Trunk"],
        order_count=160,
        order_kw={"hub_weights": [0.55, 0.15, 0.30], "min_dist": 215, "max_dist": 795,
                  "dist_slack_bonus": 0.021, "weight_profile": "heavy", "cross_hub_prob": 0.62},
        no_fly_zones=[{"id": "NFZ-1", "x": 500, "y": 360, "radius": 70, "warn_tick": 65, "start_tick": 80, "end_tick": 145}],
        wind_kw={"ticks": [0, 70, 145], "max_speed": 11.5},
    )
    add(
        "holdout", "H07_G_radial_feeder_network", "G", "Radial Feeder Network", "mountain_frontier", 630701,
        "Holdout relay map with a central heavy-feeder hub supplying four perimeter outpost regions.",
        budget=1060,
        hubs=[(500, 490, 2), (160, 175, 2), (840, 175, 2), (160, 825, 2), (840, 825, 2)],
        hub_names=["Core Depot", "NW Outpost", "NE Outpost", "SW Outpost", "SE Outpost"],
        order_count=166,
        order_kw={"hub_weights": [0.66, 0.085, 0.085, 0.085, 0.085], "min_dist": 205, "max_dist": 725,
                  "dist_slack_bonus": 0.021, "weight_profile": "heavy", "cross_hub_prob": 0.68},
        storms=[{"id": "S1", "x": 380, "y": 620, "vx": 2.1, "vy": -1.8, "radius": 72, "surges": []}],
        wind_kw={"ticks": [0, 60, 125, 185], "max_speed": 12.0},
    )

    # =========================================================================
    # CATEGORY H: Adversarial Edge Cases & Combined Difficulty (3 D, 1 V, 1 H = 5)
    # Strictly inside [145, 205] total orders while testing Engineering Spec §8 & §13!
    # =========================================================================
    add(
        "development", "D28_H_all_hazards_oversubscribed", "H", "All Hazards Oversubscribed", "urban_night", 610801,
        "Max-density 205-order map (195+10) combining 2 surging storms, 3 NFZs, 2 blackouts, and 2 recon zones.",
        budget=1000,
        hubs=[(200, 220, 2), (800, 240, 2), (220, 790, 2), (780, 770, 2)],
        order_count=195,
        order_kw={"min_dist": 125, "max_dist": 560, "crit_prob": 0.30, "urgent_prob": 0.35,
                  "perishable_prob": 0.65, "cross_hub_prob": 0.30},
        storms=[
            {"id": "S1", "x": 420, "y": 380, "vx": 2.6, "vy": -2.0, "radius": 76,
             "surges": [{"warn_tick": 45, "start_tick": 55, "end_tick": 105, "surge_radius": 110}]},
            {"id": "S2", "x": 620, "y": 640, "vx": -2.4, "vy": 2.1, "radius": 74,
             "surges": [{"warn_tick": 125, "start_tick": 135, "end_tick": 185, "surge_radius": 108}]},
        ],
        no_fly_zones=[
            {"id": "NFZ-1", "x": 500, "y": 480, "radius": 78, "warn_tick": 30, "start_tick": 45, "end_tick": 110},
            {"id": "NFZ-2", "x": 380, "y": 620, "radius": 72, "warn_tick": 90, "start_tick": 105, "end_tick": 165},
            {"id": "NFZ-3", "x": 650, "y": 360, "radius": 72, "warn_tick": 145, "start_tick": 160, "end_tick": 215},
        ],
        hub_blackouts=[
            {"id": "BO-1", "hub_id": "H1", "warn_tick": 55, "start_tick": 70, "end_tick": 115},
            {"id": "BO-2", "hub_id": "H4", "warn_tick": 120, "start_tick": 135, "end_tick": 180},
        ],
        recon_zones=[
            {"id": "R1", "x": 500, "y": 115, "radius": 85, "active_tick": 25, "expire_tick": 180},
            {"id": "R2", "x": 500, "y": 885, "radius": 85, "active_tick": 35, "expire_tick": 190},
        ],
        hidden_per_zone=[5, 5],
        wind_kw={"ticks": [0, 45, 95, 145, 195], "max_speed": 16.5},
    )
    add(
        "development", "D29_H_austerity_heavy_gale", "H", "Austerity Heavy Gale", "coastal_gale", 610802,
        "Adversarial 780 credit budget with no Scout-sized orders (>4.1kg), 18u gales, surge storm, NFZ, and 2 outages.",
        budget=780,
        hubs=[(210, 230, 2), (790, 260, 1), (490, 780, 2)],
        order_count=180,
        order_kw={"weight_profile": "no_scout_light", "crit_prob": 0.32, "perishable_prob": 0.62,
                  "min_dist": 130, "max_dist": 560, "cross_hub_prob": 0.28},
        storms=[{"id": "S1", "x": 490, "y": 460, "vx": 3.0, "vy": -2.4, "radius": 82,
                 "surges": [{"warn_tick": 65, "start_tick": 75, "end_tick": 125, "surge_radius": 116}]}],
        no_fly_zones=[{"id": "NFZ-1", "x": 560, "y": 490, "radius": 76, "warn_tick": 110, "start_tick": 125, "end_tick": 185}],
        hub_blackouts=[
            {"id": "BO-1", "hub_id": "H1", "warn_tick": 60, "start_tick": 75, "end_tick": 120},
            {"id": "BO-2", "hub_id": "H3", "warn_tick": 135, "start_tick": 150, "end_tick": 195},
        ],
        recon_zones=[{"id": "R1", "x": 865, "y": 640, "radius": 85, "active_tick": 30, "expire_tick": 175}],
        hidden_per_zone=[6],
        hidden_kw={"min_weight": 4.2, "max_weight": 7.5},
        wind_kw={"ticks": [0, 50, 100, 150, 200], "max_speed": 18.0},
    )
    add(
        "development", "D30_H_edge_cases_rule_stress", "H", "Edge Cases Rule Stress", "archipelago", 610803,
        "Rule-stress map: tick-0 surging wall-bouncing storm, short 6-8t warnings, late spawns (t=232), hub-in-NFZ, and brief all-hubs-dark window.",
        budget=950,
        hubs=[(140, 160, 2), (860, 170, 2), (500, 500, 1), (160, 840, 2), (840, 830, 1)],
        order_count=162,
        order_kw={
            "last_spawn": 232,
            "min_dist": 130,
            "max_dist": 600,
            "crit_prob": 0.30,
            "perishable_prob": 0.58,
            "include_edge_drops": [(512.0, 508.0, "H1"), (955.0, 45.0, "H4")],
        },
        storms=[
            # Already surging at tick 0 + fast velocity near wall to force early boundary reflection
            {"id": "S1", "x": 935, "y": 115, "vx": 5.8, "vy": -4.2, "radius": 68,
             "surges": [
                 {"warn_tick": 0, "start_tick": 0, "end_tick": 42, "surge_radius": 96},
                 {"warn_tick": 114, "start_tick": 120, "end_tick": 162, "surge_radius": 98},
             ]},
        ],
        no_fly_zones=[
            # Short 8-tick lead directly over H3 (tests docked-inside-NFZ safety)
            {"id": "NFZ-1", "x": 500, "y": 500, "radius": 72, "warn_tick": 72, "start_tick": 80, "end_tick": 130},
            # Short 6-tick lead
            {"id": "NFZ-2", "x": 340, "y": 340, "radius": 70, "warn_tick": 134, "start_tick": 140, "end_tick": 195},
        ],
        hub_blackouts=[
            # Brief all-hubs-dark window at ticks 110..118 (short 8t warning leads)
            {"id": "BO-1", "hub_id": "H1", "warn_tick": 102, "start_tick": 110, "end_tick": 120},
            {"id": "BO-2", "hub_id": "H2", "warn_tick": 102, "start_tick": 110, "end_tick": 122},
            {"id": "BO-3", "hub_id": "H3", "warn_tick": 92, "start_tick": 100, "end_tick": 130},
            {"id": "BO-4", "hub_id": "H4", "warn_tick": 102, "start_tick": 110, "end_tick": 120},
            {"id": "BO-5", "hub_id": "H5", "warn_tick": 102, "start_tick": 110, "end_tick": 118},
        ],
        recon_zones=[{"id": "R1", "x": 500, "y": 115, "radius": 95, "active_tick": 10, "expire_tick": 210}],
        hidden_per_zone=[8],
        wind_kw={"ticks": [0, 35, 75, 115, 155, 195], "max_speed": 16.5},
    )
    add(
        "validation", "V08_H_full_spectrum_gauntlet", "H", "Full Spectrum Gauntlet", "coastal_gale", 620801,
        "Validation combined stress map (192 orders) combining surge storm, 2 NFZs, 2 blackouts, heavy perishables, and recon.",
        budget=960,
        hubs=[(190, 210, 2), (810, 230, 2), (210, 790, 2), (790, 780, 1)],
        order_count=184,
        order_kw={"min_dist": 130, "max_dist": 580, "crit_prob": 0.32, "urgent_prob": 0.34,
                  "perishable_prob": 0.65, "weight_profile": "mixed_heavy", "cross_hub_prob": 0.30},
        storms=[
            {"id": "S1", "x": 450, "y": 420, "vx": 2.7, "vy": -1.9, "radius": 78,
             "surges": [{"warn_tick": 55, "start_tick": 65, "end_tick": 115, "surge_radius": 112}]},
        ],
        no_fly_zones=[
            {"id": "NFZ-1", "x": 510, "y": 540, "radius": 76, "warn_tick": 40, "start_tick": 55, "end_tick": 120},
            {"id": "NFZ-2", "x": 640, "y": 350, "radius": 72, "warn_tick": 125, "start_tick": 140, "end_tick": 200},
        ],
        hub_blackouts=[
            {"id": "BO-1", "hub_id": "H2", "warn_tick": 65, "start_tick": 80, "end_tick": 125},
            {"id": "BO-2", "hub_id": "H3", "warn_tick": 135, "start_tick": 150, "end_tick": 195},
        ],
        recon_zones=[{"id": "R1", "x": 500, "y": 120, "radius": 85, "active_tick": 25, "expire_tick": 180}],
        hidden_per_zone=[8],
        wind_kw={"ticks": [0, 50, 100, 150, 200], "max_speed": 17.0},
    )
    add(
        "holdout", "H08_H_unseen_apex_stress", "H", "Unseen Apex Stress", "urban_night", 630801,
        "Holdout combined stress map (198 orders) mixing 2 surging storms, 2 NFZs, 2 blackouts, 2 recon zones, and heavy perishables.",
        budget=940,
        hubs=[(175, 205, 2), (825, 220, 1), (200, 800, 2), (800, 785, 2)],
        order_count=188,
        order_kw={"min_dist": 140, "max_dist": 610, "crit_prob": 0.34, "urgent_prob": 0.34,
                  "perishable_prob": 0.70, "weight_profile": "mixed_heavy", "cross_hub_prob": 0.34},
        storms=[
            {"id": "S1", "x": 390, "y": 360, "vx": 2.9, "vy": 2.0, "radius": 78,
             "surges": [{"warn_tick": 45, "start_tick": 55, "end_tick": 105, "surge_radius": 112}]},
            {"id": "S2", "x": 670, "y": 630, "vx": -2.5, "vy": -2.1, "radius": 72,
             "surges": [{"warn_tick": 130, "start_tick": 140, "end_tick": 185, "surge_radius": 104}]},
        ],
        no_fly_zones=[
            {"id": "NFZ-1", "x": 500, "y": 480, "radius": 78, "warn_tick": 35, "start_tick": 50, "end_tick": 115},
            {"id": "NFZ-2", "x": 360, "y": 610, "radius": 72, "warn_tick": 100, "start_tick": 115, "end_tick": 175},
        ],
        hub_blackouts=[
            {"id": "BO-1", "hub_id": "H1", "warn_tick": 50, "start_tick": 65, "end_tick": 110},
            {"id": "BO-2", "hub_id": "H4", "warn_tick": 125, "start_tick": 140, "end_tick": 185},
        ],
        recon_zones=[
            {"id": "R1", "x": 500, "y": 115, "radius": 85, "active_tick": 20, "expire_tick": 170},
            {"id": "R2", "x": 880, "y": 500, "radius": 85, "active_tick": 35, "expire_tick": 185},
        ],
        hidden_per_zone=[5, 5],
        wind_kw={"ticks": [0, 45, 90, 135, 180], "max_speed": 17.5},
    )

    return specs


def _verify_allocation(specs: list[dict[str, Any]]) -> None:
    if len(specs) != 46:
        raise ValueError(f"Expected exactly 46 specs, got {len(specs)}")
    counts: dict[str, dict[str, int]] = {
        c: {"development": 0, "validation": 0, "holdout": 0} for c in EXPECTED_ALLOCATION
    }
    seen_ids: set[str] = set()
    seen_seeds: set[int] = set()
    prefixes = {"development": "D", "validation": "V", "holdout": "H"}
    for s in specs:
        if s["id"] in seen_ids:
            raise ValueError(f"Duplicate scenario ID: {s['id']}")
        if s["seed"] in seen_seeds:
            raise ValueError(f"Duplicate seed: {s['seed']}")
        if s["biome"] not in VALID_BIOMES:
            raise ValueError(f"Invalid biome '{s['biome']}' in {s['id']}")
        if not s["id"].startswith(prefixes[s["group"]]):
            raise ValueError(f"ID {s['id']} does not match group prefix {prefixes[s['group']]}")
        seen_ids.add(s["id"])
        seen_seeds.add(s["seed"])
        counts[s["category"]][s["group"]] += 1
    if counts != EXPECTED_ALLOCATION:
        raise ValueError(f"Allocation mismatch:\nGot     : {counts}\nExpected: {EXPECTED_ALLOCATION}")


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def main() -> None:
    specs = _map_specs()
    _verify_allocation(specs)

    manifests_dir = ROOT_DIR / "manifests"
    reports_dir = ROOT_DIR / "reports"
    group_dirs = {
        "development": ROOT_DIR / "development",
        "validation": ROOT_DIR / "validation",
        "holdout": ROOT_DIR / "holdout",
    }
    for d in (*group_dirs.values(), manifests_dir, reports_dir):
        d.mkdir(parents=True, exist_ok=True)

    # Remove all previously generated map files before writing replacements
    for d in group_dirs.values():
        for old in d.glob("*.json"):
            old.unlink()

    entries_by_group: dict[str, list[dict[str, Any]]] = {
        "development": [],
        "validation": [],
        "holdout": [],
    }
    all_entries: list[dict[str, Any]] = []

    for spec in specs:
        scenario = _build_scenario(spec)
        group = spec["group"]
        out_path = group_dirs[group] / f"{scenario['id']}.json"
        out_path.write_text(json.dumps(scenario, indent=2) + "\n", encoding="utf-8")

        hmap = {h["id"]: h for h in scenario["hubs"]}
        orders = scenario["orders"]
        perishable_count = sum(1 for o in orders if o["perishable"])
        heavy_count = sum(1 for o in orders if o["weight"] > 7.5)
        light_count = sum(1 for o in orders if o["weight"] <= 4.0)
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
        entry = {
            "id": scenario["id"],
            "name": scenario["name"],
            "group": group,
            "category": spec["category"],
            "category_name": CATEGORY_NAMES[spec["category"]],
            "path": f"{group}/{out_path.name}",
            "seed": scenario["seed"],
            "biome": scenario["biome"],
            "fleet_budget": scenario["fleet_budget"],
            "hubs": len(scenario["hubs"]),
            "total_pads": sum(h["charge_pads"] for h in scenario["hubs"]),
            "visible_orders": len(orders),
            "hidden_orders": len(scenario["hidden_orders"]),
            "total_orders": len(orders) + len(scenario["hidden_orders"]),
            "light_orders": light_count,
            "heavy_orders": heavy_count,
            "perishable_orders": perishable_count,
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
            "sha256_16": _sha256_file(out_path),
            "description": scenario["description"],
        }
        entries_by_group[group].append(entry)
        all_entries.append(entry)

    # Sort each group manifest cleanly by scenario ID
    for group, items in entries_by_group.items():
        items.sort(key=lambda e: e["id"])
        manifest = {
            "suite_version": "2.0",
            "engine_version": "2.1.0",
            "group": group,
            "count": len(items),
            "sealed_scores": group == "holdout",
            "category_counts": {c: sum(1 for e in items if e["category"] == c) for c in sorted(CATEGORY_NAMES)},
            "scenario_ids": [e["id"] for e in items],
            "scenarios": items,
        }
        (manifests_dir / f"{group}_manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )

    all_entries.sort(key=lambda e: ({"development": 0, "validation": 1, "holdout": 2}[e["group"]], e["id"]))
    all_manifest = {
        "suite_version": "2.0",
        "engine_version": "2.1.0",
        "total_maps": len(all_entries),
        "group_counts": {g: len(items) for g, items in entries_by_group.items()},
        "category_counts": {c: sum(1 for e in all_entries if e["category"] == c) for c in sorted(CATEGORY_NAMES)},
        "expected_allocation": EXPECTED_ALLOCATION,
        "holdout_policy": "SEALED: Holdout maps are isolated in holdout/ and holdout_manifest.json; keep detailed scores sealed during development and validation.",
        "scenarios": all_entries,
    }
    (manifests_dir / "all_maps_manifest.json").write_text(
        json.dumps(all_manifest, indent=2) + "\n", encoding="utf-8"
    )

    print(f"Replaced and generated {len(all_entries)} unique maps in {ROOT_DIR}:")
    for g in ("development", "validation", "holdout"):
        print(f"  - {g:11s}: {len(entries_by_group[g])} maps")
    print("Stratified category allocation:")
    for c in sorted(CATEGORY_NAMES):
        d_c = sum(1 for e in entries_by_group["development"] if e["category"] == c)
        v_c = sum(1 for e in entries_by_group["validation"] if e["category"] == c)
        h_c = sum(1 for e in entries_by_group["holdout"] if e["category"] == c)
        print(f"  {c} ({CATEGORY_NAMES[c]:44s}): D={d_c} V={v_c} H={h_c} Total={d_c + v_c + h_c}")


if __name__ == "__main__":
    main()
