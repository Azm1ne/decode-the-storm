#!/usr/bin/env python3
"""Generate 30 adversarial & edge-case benchmark scenarios for Decode the Storm.

Outputs JSON files and MANIFEST.json into ./benchmark_scenarios/ without modifying
scenarios/, skyfleet/, run.py, sim_test.py, or bot.py.
"""

from __future__ import annotations

import json
import math
import random
import statistics
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from skyfleet.engine import SimulationEngine
from skyfleet.helpers import DRONE_SPECS
from skyfleet.scoring import PRIORITY_WEIGHTS
from skyfleet.validator import validate_fleet_draft

OUT_DIR = ROOT / "benchmark_scenarios"
MAX_TICKS = 240
VALID_BIOMES = frozenset(
    {"valley", "coastal_gale", "urban_night", "mountain_frontier", "archipelago"}
)


def clip(val: float, lo: float = 35.0, hi: float = 965.0) -> float:
    return round(max(lo, min(hi, float(val))), 1)


def dist(x1: float, y1: float, x2: float, y2: float) -> float:
    return math.hypot(x2 - x1, y2 - y1)


def make_hub(hid: str, name: str, x: float, y: float, pads: int) -> dict[str, Any]:
    return {
        "id": hid,
        "name": name,
        "x": round(float(x), 1),
        "y": round(float(y), 1),
        "charge_pads": int(pads),
    }


def make_storm(
    sid: str,
    x: float,
    y: float,
    vx: float,
    vy: float,
    radius: float,
    surges: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "id": sid,
        "x": round(float(x), 1),
        "y": round(float(y), 1),
        "vx": round(float(vx), 2),
        "vy": round(float(vy), 2),
        "radius": round(float(radius), 1),
        "surges": [
            {
                "warn_tick": int(sg["warn_tick"]),
                "start_tick": int(sg["start_tick"]),
                "end_tick": int(sg["end_tick"]),
                "surge_radius": round(float(sg["surge_radius"]), 1),
            }
            for sg in (surges or [])
        ],
    }


def make_nfz(
    zid: str,
    x: float,
    y: float,
    radius: float,
    start_tick: int,
    end_tick: int,
    warn_lead: int = 15,
    warn_tick: int | None = None,
) -> dict[str, Any]:
    wt = int(start_tick - warn_lead if warn_tick is None else warn_tick)
    return {
        "id": zid,
        "x": round(float(x), 1),
        "y": round(float(y), 1),
        "radius": round(float(radius), 1),
        "warn_tick": wt,
        "start_tick": int(start_tick),
        "end_tick": int(end_tick),
    }


def make_blackout(
    bid: str,
    hub_id: str,
    start_tick: int,
    end_tick: int,
    warn_lead: int = 15,
    warn_tick: int | None = None,
) -> dict[str, Any]:
    wt = int(start_tick - warn_lead if warn_tick is None else warn_tick)
    return {
        "id": bid,
        "hub_id": hub_id,
        "warn_tick": wt,
        "start_tick": int(start_tick),
        "end_tick": int(end_tick),
    }


def make_recon_zone(
    zid: str,
    x: float,
    y: float,
    radius: float,
    active_tick: int,
    expire_tick: int,
) -> dict[str, Any]:
    return {
        "id": zid,
        "x": round(float(x), 1),
        "y": round(float(y), 1),
        "radius": round(float(radius), 1),
        "active_tick": int(active_tick),
        "expire_tick": int(expire_tick),
    }


def make_order(
    oid: str,
    x: float,
    y: float,
    hub_id: str,
    weight: float,
    priority: str,
    spawn_tick: int,
    deadline_tick: int,
    expire_tick: int,
    base_reward: float,
    perishable: bool = False,
    decay_rate: float = 0.0,
) -> dict[str, Any]:
    sp = max(0, min(MAX_TICKS - 2, int(spawn_tick)))
    dl = max(sp + 1, min(MAX_TICKS - 1, int(deadline_tick)))
    ex = max(dl, min(MAX_TICKS - 1, int(expire_tick)))
    wt = round(max(0.8, min(16.0, float(weight))), 1)
    dr = round(float(decay_rate), 3) if perishable else 0.0
    return {
        "id": oid,
        "x": clip(x),
        "y": clip(y),
        "hub_id": hub_id,
        "origin_hub_id": hub_id,
        "weight": wt,
        "priority": priority,
        "spawn_tick": sp,
        "deadline_tick": dl,
        "expire_tick": ex,
        "base_reward": round(max(10.0, float(base_reward)), 1),
        "perishable": bool(perishable),
        "decay_rate": dr,
    }


def make_hidden_order(
    oid: str,
    recon_zone_id: str,
    x: float,
    y: float,
    hub_id: str,
    weight: float,
    priority: str,
    rel_deadline: int,
    rel_expire: int,
    base_reward: float,
    perishable: bool = False,
    decay_rate: float = 0.0,
) -> dict[str, Any]:
    rd = max(10, int(rel_deadline))
    re = max(rd + 10, int(rel_expire))
    wt = round(max(0.8, min(16.0, float(weight))), 1)
    dr = round(float(decay_rate), 3) if perishable else 0.0
    return {
        "id": oid,
        "recon_zone_id": recon_zone_id,
        "x": clip(x),
        "y": clip(y),
        "hub_id": hub_id,
        "origin_hub_id": hub_id,
        "weight": wt,
        "priority": priority,
        "rel_deadline": rd,
        "rel_expire": re,
        "base_reward": round(max(10.0, float(base_reward)), 1),
        "perishable": bool(perishable),
        "decay_rate": dr,
    }


def make_default_fleet(
    hubs: list[dict[str, Any]], budget: int, max_fleet_size: int
) -> list[dict[str, str]]:
    """Build a valid mixed default fleet within budget and max_fleet_size."""
    pattern = ["SCOUT", "RUNNER", "HEAVY", "RUNNER", "SCOUT", "RUNNER", "HEAVY"]
    left = int(budget)
    fleet: list[dict[str, str]] = []
    i = 0
    while len(fleet) < max_fleet_size:
        cls = pattern[i % len(pattern)]
        cost = int(DRONE_SPECS[cls]["cost"])
        if cost > left:
            if left >= int(DRONE_SPECS["RUNNER"]["cost"]):
                cls = "RUNNER"
                cost = int(DRONE_SPECS["RUNNER"]["cost"])
            elif left >= int(DRONE_SPECS["SCOUT"]["cost"]):
                cls = "SCOUT"
                cost = int(DRONE_SPECS["SCOUT"]["cost"])
            else:
                break
        fleet.append({"drone_class": cls, "home_hub": hubs[i % len(hubs)]["id"]})
        left -= cost
        i += 1
    assert fleet, f"Could not construct default fleet for budget={budget}"
    return fleet


def base_scenario(
    sid: str,
    name: str,
    biome: str,
    seed: int,
    budget: int,
    max_fleet_size: int,
    hubs: list[dict[str, Any]],
    orders: list[dict[str, Any]],
    wind_schedule: list[dict[str, Any]],
    storms: list[dict[str, Any]] | None = None,
    no_fly_zones: list[dict[str, Any]] | None = None,
    hub_blackouts: list[dict[str, Any]] | None = None,
    recon_zones: list[dict[str, Any]] | None = None,
    hidden_orders: list[dict[str, Any]] | None = None,
    description: str = "",
) -> dict[str, Any]:
    return {
        "id": sid,
        "name": name,
        "biome": biome,
        "description": description,
        "seed": int(seed),
        "max_ticks": MAX_TICKS,
        "fleet_budget": int(budget),
        "max_fleet_size": int(max_fleet_size),
        "hubs": hubs,
        "default_fleet": make_default_fleet(hubs, budget, max_fleet_size),
        "storms": storms or [],
        "no_fly_zones": no_fly_zones or [],
        "hub_blackouts": hub_blackouts or [],
        "recon_zones": recon_zones or [],
        "wind_schedule": wind_schedule,
        "orders": orders,
        "hidden_orders": hidden_orders or [],
    }


def sample_point_in_ring(
    rng: random.Random,
    cx: float,
    cy: float,
    r_min: float,
    r_max: float,
    lo: float = 35.0,
    hi: float = 965.0,
) -> tuple[float, float]:
    for _ in range(200):
        ang = rng.uniform(0.0, 2.0 * math.pi)
        rad = rng.uniform(r_min, r_max)
        x = cx + rad * math.cos(ang)
        y = cy + rad * math.sin(ang)
        if lo <= x <= hi and lo <= y <= hi:
            return round(x, 1), round(y, 1)
    return clip(cx + r_min, lo, hi), clip(cy, lo, hi)


def sample_order_pos(
    rng: random.Random,
    hub: dict[str, Any],
    d_min: float,
    d_max: float,
    lo: float = 40.0,
    hi: float = 960.0,
) -> tuple[float, float]:
    for _ in range(300):
        x = rng.uniform(lo, hi)
        y = rng.uniform(lo, hi)
        d = dist(hub["x"], hub["y"], x, y)
        if d_min <= d <= d_max:
            return round(x, 1), round(y, 1)
    return sample_point_in_ring(rng, hub["x"], hub["y"], d_min, d_max, lo, hi)


def standard_order_params(
    rng: random.Random,
    pri: str,
    distance: float,
    *,
    perish_prob: float = 0.45,
    decay_range: tuple[float, float] = (0.020, 0.035),
    allow_std_perish: bool = False,
    wt_range_small: tuple[float, float] = (1.2, 4.0),
    wt_range_big: tuple[float, float] = (4.1, 11.5),
    small_prob: float = 0.45,
    slack_bonus: float = 0.0,
    slack_scale: float = 1.0,
    grace_range: tuple[int, int] = (18, 34),
    rew_scale: float = 1.0,
) -> dict[str, Any]:
    base_slack, dev, base_rew = {
        "STANDARD": (36, 5, 106),
        "URGENT": (30, 4, 134),
        "CRITICAL": (23, 3, 172),
    }[pri]
    slack = int(round((rng.gauss(base_slack, dev) + slack_bonus) * slack_scale))
    slack = max(14, min(78, slack))
    grace = rng.randint(grace_range[0], grace_range[1])
    weight = (
        rng.uniform(*wt_range_small)
        if rng.random() < small_prob
        else rng.uniform(*wt_range_big)
    )
    perish = (allow_std_perish or pri != "STANDARD") and (rng.random() < perish_prob)
    decay = rng.uniform(*decay_range) if perish else 0.0
    rew = max(40.0, rng.gauss(base_rew, 14.0) * rew_scale)
    return {
        "weight": round(weight, 1),
        "base_reward": round(rew, 1),
        "slack": slack,
        "grace": grace,
        "perishable": perish,
        "decay_rate": round(decay, 3),
    }


def make_wind(entries: list[tuple[int, float, float]]) -> list[dict[str, Any]]:
    return [
        {"tick": int(t), "vx": round(float(vx), 1), "vy": round(float(vy), 1)}
        for t, vx, vy in entries
    ]


# ---------------------------------------------------------------------------
# Family 1 — Extreme Weather, Wind Shear & Multi-Hazard Geometry (bm_01..bm_05)
# ---------------------------------------------------------------------------


def build_bm01() -> dict[str, Any]:
    rng = random.Random(3001)
    hubs = [
        make_hub("H1", "West North Gate", 140, 260, 3),
        make_hub("H2", "West South Gate", 140, 740, 3),
        make_hub("H3", "East Bastion", 860, 500, 3),
    ]
    orders = []
    for i in range(175):
        cross = rng.random() < 0.65
        h = rng.choice(hubs)
        if cross:
            if h["id"] in ("H1", "H2"):
                x, y = rng.uniform(620, 940), rng.uniform(70, 930)
            else:
                x, y = rng.uniform(60, 380), rng.uniform(70, 930)
        else:
            x, y = sample_order_pos(rng, h, 140, 420)
        d = dist(h["x"], h["y"], x, y)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.40, 0.35, 0.25])[0]
        p = standard_order_params(
            rng, pri, d, perish_prob=0.65, slack_bonus=max(0.0, 0.03 * (d - 280))
        )
        t = rng.randint(0, 200)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], p["weight"], pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                p["base_reward"], p["perishable"], p["decay_rate"],
            )
        )
    storms = [
        make_storm("S1", 500, 500, 1.6, -1.8, 80, [{"warn_tick": 65, "start_tick": 75, "end_tick": 125, "surge_radius": 118}]),
        make_storm("S2", 320, 500, 1.5, 2.0, 70, []),
    ]
    nfzs = [
        make_nfz("NFZ-1", 480, 310, 105, 50, 140),
        make_nfz("NFZ-2", 520, 690, 105, 70, 165),
        make_nfz("NFZ-3", 500, 500, 90, 170, 225),
    ]
    wind = make_wind([(0, 15, -12), (55, -16, 13), (110, 14, 15), (165, -15, -14), (215, 13, -12)])
    return base_scenario(
        "bm_01_scissors_corridor", "Scissors Corridor", "coastal_gale", 3001, 1000, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="Staggered scissors NFZs and dual storms choking the sole east-west corridor.",
    )


def build_bm02() -> dict[str, Any]:
    rng = random.Random(3002)
    hubs = [
        make_hub("H1", "NW Beacon", 180, 220, 3),
        make_hub("H2", "NE Beacon", 820, 220, 3),
        make_hub("H3", "SW Beacon", 180, 780, 2),
        make_hub("H4", "SE Beacon", 820, 780, 2),
    ]
    orders = []
    for i in range(170):
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 160, 480)
        d = dist(h["x"], h["y"], x, y)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.35, 0.35, 0.30])[0]
        p = standard_order_params(
            rng, pri, d, perish_prob=0.70, wt_range_small=(1.5, 4.0), wt_range_big=(4.1, 11.0),
            slack_bonus=0.015 * max(0.0, d - 250),
        )
        t = rng.randint(0, 200)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], p["weight"], pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                p["base_reward"], p["perishable"], p["decay_rate"],
            )
        )
    wind_entries = []
    for idx, t in enumerate(range(0, 221, 22)):
        sign_x = 1.0 if idx % 2 == 0 else -1.0
        sign_y = -1.0 if (idx // 2) % 2 == 0 else 1.0
        wind_entries.append((t, sign_x * rng.uniform(20, 27), sign_y * rng.uniform(20, 27)))
    storms = [
        make_storm("S1", 110, 480, -3.0, 2.2, 82, [
            {"warn_tick": 45, "start_tick": 55, "end_tick": 95, "surge_radius": 118},
            {"warn_tick": 135, "start_tick": 145, "end_tick": 185, "surge_radius": 120},
        ]),
        make_storm("S2", 890, 520, 3.0, -2.4, 80, [
            {"warn_tick": 85, "start_tick": 95, "end_tick": 135, "surge_radius": 116},
            {"warn_tick": 175, "start_tick": 185, "end_tick": 220, "surge_radius": 116},
        ]),
    ]
    nfzs = [make_nfz("NFZ-1", 500, 500, 85, 90, 155)]
    return base_scenario(
        "bm_02_hurricane_whiplash", "Hurricane Whiplash", "coastal_gale", 3002, 1050, 14,
        hubs, orders, make_wind(wind_entries), storms=storms, no_fly_zones=nfzs,
        description="Severe +/-27 wind reversals every 22 ticks driving bouncing wind-coupled storms.",
    )


def build_bm03() -> dict[str, Any]:
    rng = random.Random(3003)
    hubs = [
        make_hub("H1", "North Ridge", 220, 250, 3),
        make_hub("H2", "East Ridge", 780, 270, 3),
        make_hub("H3", "South Valley", 500, 800, 2),
    ]
    orders = []
    for i in range(180):
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 150, 450)
        d = dist(h["x"], h["y"], x, y)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.35, 0.35, 0.30])[0]
        p = standard_order_params(rng, pri, d, perish_prob=0.70, small_prob=0.45)
        t = rng.randint(0, 200)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], p["weight"], pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                p["base_reward"], p["perishable"], p["decay_rate"],
            )
        )
    storms = [
        make_storm("S1", 450, 320, 2.2, 1.2, 72, [
            {"warn_tick": 25, "start_tick": 35, "end_tick": 70, "surge_radius": 116},
            {"warn_tick": 95, "start_tick": 105, "end_tick": 140, "surge_radius": 120},
            {"warn_tick": 165, "start_tick": 175, "end_tick": 210, "surge_radius": 118},
        ]),
        make_storm("S2", 620, 580, -2.0, -1.5, 74, [
            {"warn_tick": 55, "start_tick": 65, "end_tick": 100, "surge_radius": 118},
            {"warn_tick": 130, "start_tick": 140, "end_tick": 175, "surge_radius": 122},
        ]),
        make_storm("S3", 350, 620, 1.8, -2.0, 70, [
            {"warn_tick": 80, "start_tick": 90, "end_tick": 125, "surge_radius": 114},
            {"warn_tick": 175, "start_tick": 185, "end_tick": 220, "surge_radius": 116},
        ]),
    ]
    nfzs = [make_nfz("NFZ-1", 500, 480, 75, 110, 165)]
    wind = make_wind([(0, 11, -7), (60, -13, 9), (120, 12, 11), (180, -10, -12)])
    return base_scenario(
        "bm_03_double_surge_gauntlet", "Double Surge Gauntlet", "valley", 3003, 950, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="Three storms patrolling the central triangle with 7 total overlapping surges.",
    )


def build_bm04() -> dict[str, Any]:
    rng = random.Random(3004)
    hubs = [
        make_hub("H1", "West District", 180, 500, 2),
        make_hub("H2", "North District", 500, 180, 3),
        make_hub("H3", "East District", 820, 500, 2),
        make_hub("H4", "South District", 500, 820, 3),
    ]
    nfzs = [
        make_nfz("NFZ-1", 360, 360, 98, 35, 105),
        make_nfz("NFZ-2", 640, 360, 98, 80, 150),
        make_nfz("NFZ-3", 640, 640, 98, 125, 195),
        make_nfz("NFZ-4", 360, 640, 98, 160, 220),
    ]
    orders = []
    oid = 1

    def nearest(x: float, y: float) -> dict[str, Any]:
        return min(hubs, key=lambda h: dist(h["x"], h["y"], x, y))

    # 55 edge-skim orders placed at distance r - 16 .. r - 5 inside active NFZ (deliverable from outside!)
    for _ in range(55):
        z = rng.choice(nfzs)
        x, y = sample_point_in_ring(rng, z["x"], z["y"], z["radius"] - 16.0, z["radius"] - 5.0)
        h = nearest(x, y)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.30, 0.40, 0.30])[0]
        p = standard_order_params(rng, pri, dist(h["x"], h["y"], x, y), perish_prob=0.50)
        t = rng.randint(max(0, z["start_tick"] - 5), z["end_tick"] - 10)
        orders.append(
            make_order(
                f"O{oid:03d}", x, y, h["id"], p["weight"], pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                p["base_reward"], p["perishable"], p["decay_rate"],
            )
        )
        oid += 1

    # 20 deep-NFZ trap orders (high CRITICAL bait that expire before NFZ lifts)
    for _ in range(20):
        z = rng.choice(nfzs)
        x, y = sample_point_in_ring(rng, z["x"], z["y"], 5.0, z["radius"] - 42.0)
        h = nearest(x, y)
        t = rng.randint(z["start_tick"], z["start_tick"] + 15)
        dl = min(z["end_tick"] - 18, t + 20)
        ex = min(z["end_tick"] - 6, dl + 12)
        orders.append(
            make_order(
                f"O{oid:03d}", x, y, h["id"], round(rng.uniform(2.0, 8.0), 1), "CRITICAL",
                t, dl, ex, round(rng.uniform(190, 235), 1), False, 0.0,
            )
        )
        oid += 1

    # 20 deep-NFZ patient orders (spawn during NFZ, deadline after NFZ ends)
    for _ in range(20):
        z = rng.choice(nfzs)
        x, y = sample_point_in_ring(rng, z["x"], z["y"], 5.0, z["radius"] - 40.0)
        h = nearest(x, y)
        t = rng.randint(z["start_tick"], z["end_tick"] - 20)
        dl = min(MAX_TICKS - 10, z["end_tick"] + 12)
        ex = min(MAX_TICKS - 1, z["end_tick"] + 32)
        pri = rng.choice(["URGENT", "CRITICAL"])
        orders.append(
            make_order(
                f"O{oid:03d}", x, y, h["id"], round(rng.uniform(2.0, 8.5), 1), pri,
                t, dl, ex, round(rng.uniform(150, 200), 1), False, 0.0,
            )
        )
        oid += 1

    # 70 normal urban orders outside all NFZ interiors
    while len(orders) < 165:
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 120, 380)
        if any(dist(x, y, z["x"], z["y"]) < z["radius"] + 10 for z in nfzs):
            continue
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.45, 0.35, 0.20])[0]
        p = standard_order_params(rng, pri, dist(h["x"], h["y"], x, y), perish_prob=0.55)
        t = rng.randint(0, 200)
        orders.append(
            make_order(
                f"O{oid:03d}", x, y, h["id"], p["weight"], pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                p["base_reward"], p["perishable"], p["decay_rate"],
            )
        )
        oid += 1

    storms = [
        make_storm("S1", 500, 500, 1.8, -1.6, 72, [
            {"warn_tick": 90, "start_tick": 100, "end_tick": 145, "surge_radius": 105}
        ])
    ]
    wind = make_wind([(0, 10, -8), (65, -12, 7), (130, 11, 9), (190, -9, -10)])
    return base_scenario(
        "bm_04_nfz_edge_razor", "NFZ Edge Razor", "urban_night", 3004, 1000, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="Edge-skim deliveries inside active NFZs, deep trap bait, and patient post-NFZ orders.",
    )


def build_bm05() -> dict[str, Any]:
    rng = random.Random(3005)
    hubs = [
        make_hub("H1", "NW Cliff", 90, 200, 3),
        make_hub("H2", "NE Cliff", 910, 200, 3),
        make_hub("H3", "South Saddle", 500, 910, 2),
    ]
    orders = []
    for i in range(160):
        h = rng.choice(hubs)
        if rng.random() < 0.55:
            # Perimeter edge orders
            band = rng.choice(["left", "right", "top", "bottom"])
            if band == "left":
                x, y = rng.uniform(45, 160), rng.uniform(45, 955)
            elif band == "right":
                x, y = rng.uniform(840, 955), rng.uniform(45, 955)
            elif band == "top":
                x, y = rng.uniform(45, 955), rng.uniform(45, 160)
            else:
                x, y = rng.uniform(45, 955), rng.uniform(840, 955)
            d = dist(h["x"], h["y"], x, y)
            if d < 150 or d > 620:
                x, y = sample_order_pos(rng, h, 180, 560)
        else:
            x, y = sample_order_pos(rng, h, 180, 560)
        d = dist(h["x"], h["y"], x, y)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.40, 0.35, 0.25])[0]
        p = standard_order_params(
            rng, pri, d, perish_prob=0.55, slack_bonus=0.025 * max(0.0, d - 280)
        )
        t = rng.randint(0, 200)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], p["weight"], pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                p["base_reward"], p["perishable"], p["decay_rate"],
            )
        )
    nfzs = [
        make_nfz("NFZ-1", 105, 520, 105, 45, 130),
        make_nfz("NFZ-2", 895, 520, 105, 75, 160),
        make_nfz("NFZ-3", 500, 105, 105, 120, 205),
    ]
    storms = [
        make_storm("S1", 500, 480, -2.2, 1.9, 80, [
            {"warn_tick": 80, "start_tick": 90, "end_tick": 135, "surge_radius": 115}
        ])
    ]
    wind = make_wind([(0, -18, 12), (45, 18, -14), (90, -17, -15), (135, 19, 13), (180, -18, 10)])
    return base_scenario(
        "bm_05_wall_trap_labyrinth", "Wall Trap Labyrinth", "mountain_frontier", 3005, 1050, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="Wall-pinned NFZs blocking perimeter lanes under strong boundary-pushing winds.",
    )


# ---------------------------------------------------------------------------
# Family 2 — Hub Blackouts, Pad Starvation & Bottlenecks (bm_06..bm_10)
# ---------------------------------------------------------------------------


def build_bm06() -> dict[str, Any]:
    rng = random.Random(3006)
    hubs = [
        make_hub("H1", "Solo Pad NW", 220, 260, 1),
        make_hub("H2", "Solo Pad NE", 780, 280, 1),
        make_hub("H3", "Solo Pad S", 500, 790, 1),
    ]
    orders = []
    for i in range(185):
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 220, 460)
        d = dist(h["x"], h["y"], x, y)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.35, 0.35, 0.30])[0]
        p = standard_order_params(
            rng, pri, d, perish_prob=0.68, wt_range_small=(1.5, 4.0), wt_range_big=(4.1, 11.0)
        )
        t = rng.randint(0, 200)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], p["weight"], pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                p["base_reward"], p["perishable"], p["decay_rate"],
            )
        )
    storms = [
        make_storm("S1", 500, 480, 2.0, -1.8, 76, [
            {"warn_tick": 85, "start_tick": 95, "end_tick": 140, "surge_radius": 108}
        ])
    ]
    nfzs = [make_nfz("NFZ-1", 480, 420, 78, 75, 135)]
    wind = make_wind([(0, 12, -6), (65, -13, 8), (130, 11, 10), (190, -10, -9)])
    return base_scenario(
        "bm_06_single_pad_gridlock", "Single Pad Gridlock", "urban_night", 3006, 1050, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="Only 3 charge pads total across the entire map under high energy demand.",
    )


def build_bm07() -> dict[str, Any]:
    rng = random.Random(3007)
    hubs = [
        make_hub("H1", "Grid Alpha", 200, 240, 2),
        make_hub("H2", "Grid Beta", 800, 240, 2),
        make_hub("H3", "Grid Gamma", 200, 760, 2),
        make_hub("H4", "Grid Delta", 800, 760, 1),
    ]
    blackouts = [
        make_blackout("BO-1", "H1", 35, 85),
        make_blackout("BO-2", "H2", 70, 125),
        make_blackout("BO-3", "H3", 110, 165),
        make_blackout("BO-4", "H4", 150, 205),
        make_blackout("BO-5", "H1", 190, 230),
        make_blackout("BO-6", "H2", 190, 230),
    ]
    # Intentionally spawn heavier load at each hub during its blackout window
    bo_windows = [
        ("H1", 30, 82, 22),
        ("H2", 65, 122, 22),
        ("H3", 105, 162, 22),
        ("H4", 145, 202, 22),
        ("H1", 185, 215, 10),
        ("H2", 185, 215, 10),
    ]
    orders = []
    oid = 1
    for hid, t0, t1, count in bo_windows:
        h = next(x for x in hubs if x["id"] == hid)
        for _ in range(count):
            x, y = sample_order_pos(rng, h, 140, 400)
            d = dist(h["x"], h["y"], x, y)
            pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.25, 0.35, 0.40])[0]
            p = standard_order_params(rng, pri, d, perish_prob=0.60)
            t = rng.randint(t0, t1)
            orders.append(
                make_order(
                    f"O{oid:03d}", x, y, h["id"], p["weight"], pri,
                    t, t + p["slack"], t + p["slack"] + p["grace"],
                    p["base_reward"], p["perishable"], p["decay_rate"],
                )
            )
            oid += 1
    while len(orders) < 180:
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 140, 420)
        d = dist(h["x"], h["y"], x, y)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.40, 0.35, 0.25])[0]
        p = standard_order_params(rng, pri, d, perish_prob=0.55)
        t = rng.randint(0, 200)
        orders.append(
            make_order(
                f"O{oid:03d}", x, y, h["id"], p["weight"], pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                p["base_reward"], p["perishable"], p["decay_rate"],
            )
        )
        oid += 1
    storms = [
        make_storm("S1", 500, 500, 2.1, 1.7, 76, [
            {"warn_tick": 95, "start_tick": 105, "end_tick": 150, "surge_radius": 110}
        ])
    ]
    nfzs = [make_nfz("NFZ-1", 500, 500, 80, 65, 120)]
    wind = make_wind([(0, 10, 6), (70, -13, -7), (140, 12, -9), (195, -9, 10)])
    return base_scenario(
        "bm_07_domino_blackout", "Domino Blackout", "urban_night", 3007, 1000, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs, hub_blackouts=blackouts,
        description="Six rolling/overlapping blackouts synchronized with surges of orders at dark hubs.",
    )


def build_bm08() -> dict[str, Any]:
    rng = random.Random(3008)
    hubs = [
        make_hub("H1", "West Solar", 220, 280, 2),
        make_hub("H2", "East Solar", 780, 280, 2),
        make_hub("H3", "South Solar", 500, 780, 2),
    ]
    blackouts = [
        make_blackout("BO-1A", "H1", 70, 105),
        make_blackout("BO-1B", "H2", 70, 105),
        make_blackout("BO-1C", "H3", 70, 105),
        make_blackout("BO-2A", "H1", 155, 185),
        make_blackout("BO-2B", "H2", 155, 185),
        make_blackout("BO-2C", "H3", 155, 185),
    ]
    orders = []
    for i in range(165):
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 140, 420)
        d = dist(h["x"], h["y"], x, y)
        if i < 45:
            t = rng.randint(65, 105)
            pri = rng.choices(["URGENT", "CRITICAL"], [0.35, 0.65])[0]
        elif i < 85:
            t = rng.randint(150, 185)
            pri = rng.choices(["URGENT", "CRITICAL"], [0.35, 0.65])[0]
        else:
            t = rng.randint(0, 200)
            pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.50, 0.30, 0.20])[0]
        p = standard_order_params(rng, pri, d, perish_prob=0.55)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], p["weight"], pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                p["base_reward"], p["perishable"], p["decay_rate"],
            )
        )
    storms = [
        make_storm("S1", 500, 470, -2.2, 1.5, 76, [
            {"warn_tick": 70, "start_tick": 80, "end_tick": 115, "surge_radius": 108}
        ])
    ]
    wind = make_wind([(0, -11, 5), (75, 14, -7), (150, -12, -8)])
    return base_scenario(
        "bm_08_total_eclipse", "Total Eclipse", "mountain_frontier", 3008, 1000, 14,
        hubs, orders, wind, storms=storms, hub_blackouts=blackouts,
        description="Two simultaneous ALL-hub blackout waves with CRITICAL bursts spawning in darkness.",
    )


def build_bm09() -> dict[str, Any]:
    rng = random.Random(3009)
    hubs = [
        make_hub("H1", "Central Monopoly", 500, 500, 1),
        make_hub("H2", "NW Outpost", 200, 260, 3),
        make_hub("H3", "NE Outpost", 800, 260, 3),
        make_hub("H4", "South Outpost", 500, 840, 3),
    ]
    orders = []
    for i in range(190):
        if rng.random() < 0.85:
            h = hubs[0]
            x, y = sample_order_pos(rng, h, 180, 460)
        else:
            h = rng.choice(hubs[1:])
            x, y = sample_order_pos(rng, h, 130, 380)
        d = dist(h["x"], h["y"], x, y)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.40, 0.35, 0.25])[0]
        p = standard_order_params(rng, pri, d, perish_prob=0.55)
        t = rng.randint(0, 200)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], p["weight"], pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                p["base_reward"], p["perishable"], p["decay_rate"],
            )
        )
    blackouts = [make_blackout("BO-1", "H1", 105, 150)]
    storms = [
        make_storm("S1", 620, 420, -2.0, 2.2, 74, [
            {"warn_tick": 65, "start_tick": 75, "end_tick": 115, "surge_radius": 106}
        ])
    ]
    nfzs = [make_nfz("NFZ-1", 360, 420, 75, 140, 195)]
    wind = make_wind([(0, 10, -5), (65, -12, 8), (135, 11, 9)])
    return base_scenario(
        "bm_09_hub_spoke_monopoly", "Hub Spoke Monopoly", "valley", 3009, 1000, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs, hub_blackouts=blackouts,
        description="85% of orders originate at a single 1-pad central hub that blacks out mid-game.",
    )


def build_bm10() -> dict[str, Any]:
    rng = random.Random(3010)
    hubs = [
        make_hub("H1", "West Sector", 200, 500, 2),
        make_hub("H2", "North Sector", 540, 260, 2),
        make_hub("H3", "SE Sector", 760, 740, 1),
    ]
    blackouts = [
        make_blackout("BO-1", "H1", 80, 135),
        make_blackout("BO-2", "H2", 160, 210),
    ]
    nfzs = [
        make_nfz("NFZ-1", 370, 380, 95, 90, 150),
        make_nfz("NFZ-2", 650, 500, 90, 160, 215),
    ]
    storms = [
        make_storm("S1", 520, 620, -2.0, -1.5, 80, [
            {"warn_tick": 80, "start_tick": 90, "end_tick": 135, "surge_radius": 116}
        ])
    ]
    orders = []
    for i in range(170):
        if i < 40:
            h, t = hubs[0], rng.randint(75, 130)
            pri = rng.choices(["URGENT", "CRITICAL"], [0.40, 0.60])[0]
        elif i < 80:
            h, t = hubs[1], rng.randint(155, 205)
            pri = rng.choices(["URGENT", "CRITICAL"], [0.40, 0.60])[0]
        else:
            h, t = rng.choice(hubs), rng.randint(0, 200)
            pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.45, 0.35, 0.20])[0]
        x, y = sample_order_pos(rng, h, 140, 440)
        d = dist(h["x"], h["y"], x, y)
        p = standard_order_params(rng, pri, d, perish_prob=0.60)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], p["weight"], pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                p["base_reward"], p["perishable"], p["decay_rate"],
            )
        )
    wind = make_wind([(0, 11, -7), (70, -13, 9), (140, 12, 8), (195, -11, -6)])
    return base_scenario(
        "bm_10_blackout_nfz_squeeze", "Blackout NFZ Squeeze", "urban_night", 3010, 950, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs, hub_blackouts=blackouts,
        description="NFZs sever the escape corridor from each hub directly during its blackout.",
    )


# ---------------------------------------------------------------------------
# Family 3 — Long-Range Frontier, Relays & Archipelago (bm_11..bm_15)
# ---------------------------------------------------------------------------


def build_bm11() -> dict[str, Any]:
    rng = random.Random(3011)
    hubs = [
        make_hub("H1", "Origin Atoll", 110, 120, 3),
        make_hub("H2", "West Cay", 370, 360, 2),
        make_hub("H3", "East Cay", 640, 620, 2),
        make_hub("H4", "Far Reef", 890, 880, 2),
    ]
    orders = []
    for i in range(165):
        if rng.random() < 0.55:
            h = hubs[0]
            target = rng.choice([hubs[2], hubs[3]])
            x, y = sample_point_in_ring(rng, target["x"], target["y"], 25, 190)
            d = dist(h["x"], h["y"], x, y)
            if d < 600:
                x, y = sample_order_pos(rng, h, 620, 1020)
                d = dist(h["x"], h["y"], x, y)
            wt_range = (4.0, 12.5)
            slack = rng.randint(42, 75)
            small_p = 0.0
        else:
            h = rng.choice(hubs)
            x, y = sample_order_pos(rng, h, 180, 480)
            d = dist(h["x"], h["y"], x, y)
            wt_range = (2.5, 10.5)
            slack = rng.randint(28, 52)
            small_p = 0.35
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.40, 0.35, 0.25])[0]
        p = standard_order_params(
            rng, pri, d, perish_prob=0.35, wt_range_big=wt_range, small_prob=small_p
        )
        t = rng.randint(0, 190)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], p["weight"], pri,
                t, t + slack, t + slack + p["grace"],
                p["base_reward"] * 1.15, p["perishable"], p["decay_rate"],
            )
        )
    storms = [
        make_storm("S1", 500, 490, 2.2, -2.2, 76, [
            {"warn_tick": 70, "start_tick": 80, "end_tick": 125, "surge_radius": 112}
        ])
    ]
    nfzs = [make_nfz("NFZ-1", 510, 500, 82, 140, 195)]
    wind = make_wind([(0, -14, -12), (60, 15, 13), (120, -14, -12), (180, 15, 13)])
    return base_scenario(
        "bm_11_archipelago_chain", "Archipelago Chain", "archipelago", 3011, 1100, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="Diagonal island chain with 620-1020u hauls demanding mid-route charge or relay.",
    )


def build_bm12() -> dict[str, Any]:
    rng = random.Random(3012)
    hubs = [
        make_hub("H1", "West North Base", 110, 220, 3),
        make_hub("H2", "West South Base", 110, 780, 2),
        make_hub("H3", "Pass Outpost", 470, 500, 2),
    ]
    orders = []
    for i in range(155):
        if rng.random() < 0.60:
            h = rng.choice([hubs[0], hubs[1]])
            x, y = rng.uniform(760, 955), rng.uniform(65, 935)
            d = dist(h["x"], h["y"], x, y)
            if d < 660:
                x = rng.uniform(820, 955)
                d = dist(h["x"], h["y"], x, y)
            slack = rng.randint(40, 72)
        else:
            h = rng.choice(hubs)
            x, y = sample_order_pos(rng, h, 150, 440)
            d = dist(h["x"], h["y"], x, y)
            slack = rng.randint(25, 48)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.40, 0.35, 0.25])[0]
        p = standard_order_params(rng, pri, d, perish_prob=0.40)
        t = rng.randint(0, 190)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], p["weight"], pri,
                t, t + slack, t + slack + p["grace"],
                p["base_reward"] * 1.15, p["perishable"], p["decay_rate"],
            )
        )
    recon_zones = [make_recon_zone("R1", 880, 500, 95, 25, 185)]
    hidden_orders = []
    for i in range(10):
        x, y = sample_point_in_ring(rng, 880, 500, 10, 65)
        pri = rng.choices(["URGENT", "CRITICAL"], [0.35, 0.65])[0]
        hidden_orders.append(
            make_hidden_order(
                f"HO{i+1:03d}", "R1", x, y, "H3",
                round(rng.uniform(1.5, 6.0), 1), pri,
                rng.randint(28, 42), rng.randint(55, 70),
                round(rng.uniform(170, 225), 1), False, 0.0,
            )
        )
    blackouts = [make_blackout("BO-1", "H3", 120, 160)]
    storms = [
        make_storm("S1", 680, 350, -1.6, 2.4, 78, [
            {"warn_tick": 65, "start_tick": 75, "end_tick": 120, "surge_radius": 114}
        ])
    ]
    nfzs = [make_nfz("NFZ-1", 310, 500, 82, 70, 130)]
    wind = make_wind([(0, -16, 4), (80, 15, -5), (160, -17, -4)])
    return base_scenario(
        "bm_12_one_way_frontier", "One Way Frontier", "mountain_frontier", 3012, 1050, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        hub_blackouts=blackouts, recon_zones=recon_zones, hidden_orders=hidden_orders,
        description="No hub east of x=470; 60% of orders drop 680-930u deep into the eastern frontier.",
    )


def build_bm13() -> dict[str, Any]:
    rng = random.Random(3013)
    hubs = [
        make_hub("H1", "West Freight Port", 110, 500, 3),
        make_hub("H2", "Midway Transfer", 520, 500, 2),
        make_hub("H3", "East Transfer", 880, 500, 2),
    ]
    orders = []
    oid = 1
    # 70% (112 orders) in tight time-synchronized batches of 4 from H1 -> H2/H3 clusters
    for batch_idx in range(28):
        target = hubs[2] if batch_idx % 3 != 0 else hubs[1]
        t_batch = int(5 + batch_idx * 6.6)
        for _ in range(4):
            x, y = sample_point_in_ring(rng, target["x"], target["y"], 30, 140)
            pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.35, 0.40, 0.25])[0]
            wt = round(rng.uniform(1.8, 3.8), 1)
            slack = rng.randint(44, 68)
            grace = rng.randint(20, 34)
            orders.append(
                make_order(
                    f"O{oid:03d}", x, y, "H1", wt, pri,
                    t_batch, t_batch + slack, t_batch + slack + grace,
                    round(rng.uniform(115, 190), 1), False, 0.0,
                )
            )
            oid += 1
    while len(orders) < 160:
        h = rng.choice(hubs[1:])
        x, y = sample_order_pos(rng, h, 120, 340)
        d = dist(h["x"], h["y"], x, y)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.45, 0.35, 0.20])[0]
        p = standard_order_params(rng, pri, d, perish_prob=0.30)
        t = rng.randint(0, 195)
        orders.append(
            make_order(
                f"O{oid:03d}", x, y, h["id"], p["weight"], pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                p["base_reward"], p["perishable"], p["decay_rate"],
            )
        )
        oid += 1
    storms = [
        make_storm("S1", 320, 360, 1.5, 2.2, 72, [
            {"warn_tick": 80, "start_tick": 90, "end_tick": 130, "surge_radius": 104}
        ])
    ]
    nfzs = [make_nfz("NFZ-1", 700, 420, 76, 130, 185)]
    wind = make_wind([(0, 12, -4), (70, -13, 6), (140, 11, 5)])
    return base_scenario(
        "bm_13_heavy_relay_bridge", "Heavy Relay Bridge", "archipelago", 3013, 1100, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="Synchronized 4-order batches (1.8-3.8kg) from H1 bound for H2/H3 clusters — relay textbook.",
    )


def build_bm14() -> dict[str, Any]:
    rng = random.Random(3014)
    hubs = [
        make_hub("H1", "NW Corner", 130, 130, 2),
        make_hub("H2", "NE Corner", 870, 130, 2),
        make_hub("H3", "SW Corner", 130, 870, 2),
        make_hub("H4", "SE Corner", 870, 870, 2),
    ]
    opp = {"H1": hubs[3], "H2": hubs[2], "H3": hubs[1], "H4": hubs[0]}
    orders = []
    for i in range(170):
        h = rng.choice(hubs)
        if rng.random() < 0.70:
            target = opp[h["id"]]
            x, y = sample_point_in_ring(rng, target["x"], target["y"], 25, 180)
            d = dist(h["x"], h["y"], x, y)
            if d < 740:
                x, y = sample_order_pos(rng, h, 750, 1020)
                d = dist(h["x"], h["y"], x, y)
            slack = rng.randint(40, 66)
        else:
            x, y = sample_order_pos(rng, h, 180, 480)
            d = dist(h["x"], h["y"], x, y)
            slack = rng.randint(26, 48)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.40, 0.35, 0.25])[0]
        p = standard_order_params(rng, pri, d, perish_prob=0.35)
        t = rng.randint(0, 190)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], p["weight"], pri,
                t, t + slack, t + slack + p["grace"],
                p["base_reward"] * 1.1, p["perishable"], p["decay_rate"],
            )
        )
    storms = [
        make_storm("S1", 450, 450, 2.4, -2.0, 80, [
            {"warn_tick": 55, "start_tick": 65, "end_tick": 110, "surge_radius": 115}
        ]),
        make_storm("S2", 550, 550, -2.4, 2.0, 76, [
            {"warn_tick": 135, "start_tick": 145, "end_tick": 190, "surge_radius": 112}
        ]),
    ]
    nfzs = [make_nfz("NFZ-1", 500, 500, 92, 100, 165)]
    wind = make_wind([(0, 13, 11), (60, -14, -10), (120, 13, -12), (180, -12, 11)])
    return base_scenario(
        "bm_14_cross_map_diagonal", "Cross Map Diagonal", "archipelago", 3014, 1000, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="70% of orders cross straight diagonally through dual storms and a central NFZ.",
    )


def build_bm15() -> dict[str, Any]:
    rng = random.Random(3015)
    hubs = [
        make_hub("H1", "West Island", 140, 500, 3),
        make_hub("H2", "East Island", 860, 500, 3),
    ]
    orders = []
    for i in range(150):
        h = rng.choice(hubs)
        for _ in range(100):
            if rng.random() < 0.75:
                y = rng.uniform(60, 240) if rng.random() < 0.5 else rng.uniform(760, 940)
                x = rng.uniform(180, 820)
            else:
                x, y = rng.uniform(360, 640), rng.uniform(220, 780)
            d_near = min(dist(x, y, z["x"], z["y"]) for z in hubs)
            if 320 <= d_near <= 620:
                break
        else:
            x, y = 500.0, 120.0 if i % 2 == 0 else 880.0
        d = dist(h["x"], h["y"], x, y)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.40, 0.35, 0.25])[0]
        p = standard_order_params(rng, pri, d, perish_prob=0.35)
        slack = rng.randint(34, 60)
        t = rng.randint(0, 190)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], p["weight"], pri,
                t, t + slack, t + slack + p["grace"],
                p["base_reward"] * 1.1, p["perishable"], p["decay_rate"],
            )
        )
    storms = [
        make_storm("S1", 500, 300, 1.8, 2.6, 84, [
            {"warn_tick": 70, "start_tick": 80, "end_tick": 125, "surge_radius": 120}
        ])
    ]
    nfzs = [make_nfz("NFZ-1", 500, 500, 85, 125, 185)]
    wind = make_wind([(0, -15, 8), (80, 16, -9), (160, -14, -10)])
    return base_scenario(
        "bm_15_sparse_island_refuel", "Sparse Island Refuel", "archipelago", 3015, 950, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="Only 2 hubs 720u apart with open-ocean orders 320-620u from the nearest refuel pad.",
    )


# ---------------------------------------------------------------------------
# Family 4 — Fleet Composition, Weights & Budget Starvation (bm_16..bm_20)
# ---------------------------------------------------------------------------


def build_bm16() -> dict[str, Any]:
    rng = random.Random(3016)
    hubs = [
        make_hub("H1", "Foundry West", 210, 260, 3),
        make_hub("H2", "Foundry East", 790, 260, 2),
        make_hub("H3", "Foundry South", 500, 780, 3),
    ]
    orders = []
    for i in range(160):
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 140, 420)
        d = dist(h["x"], h["y"], x, y)
        u = rng.random()
        if u < 0.65:
            wt = rng.uniform(7.8, 15.6)
        elif u < 0.90:
            wt = rng.uniform(4.2, 7.4)
        else:
            wt = rng.uniform(1.5, 3.8)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.40, 0.35, 0.25])[0]
        p = standard_order_params(rng, pri, d, perish_prob=0.40)
        slack = rng.randint(28, 55)
        t = rng.randint(0, 195)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], round(wt, 1), pri,
                t, t + slack, t + slack + p["grace"],
                p["base_reward"], p["perishable"], p["decay_rate"],
            )
        )
    storms = [
        make_storm("S1", 500, 480, 2.0, -1.6, 78, [
            {"warn_tick": 75, "start_tick": 85, "end_tick": 130, "surge_radius": 112}
        ])
    ]
    nfzs = [make_nfz("NFZ-1", 460, 440, 78, 130, 185)]
    wind = make_wind([(0, 9, -6), (75, -11, 8), (150, 10, 7)])
    return base_scenario(
        "bm_16_iron_freight", "Iron Freight", "mountain_frontier", 3016, 1000, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="65% ultra-heavy cargo (7.8-15.6kg) punishing light Scout/Runner fleets.",
    )


def build_bm17() -> dict[str, Any]:
    rng = random.Random(3017)
    hubs = [
        make_hub("H1", "Micro NW", 220, 240, 3),
        make_hub("H2", "Micro NE", 780, 240, 3),
        make_hub("H3", "Micro SW", 220, 760, 2),
        make_hub("H4", "Micro SE", 780, 760, 2),
    ]
    orders = []
    for i in range(205):
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 130, 370)
        wt = rng.uniform(0.9, 3.8) if rng.random() < 0.88 else rng.uniform(4.1, 6.5)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.25, 0.40, 0.35])[0]
        slack = rng.randint(14, 23)
        grace = rng.randint(10, 16)
        perish = pri != "STANDARD" and rng.random() < 0.55
        decay = round(rng.uniform(0.020, 0.035), 3) if perish else 0.0
        base_rew = {"STANDARD": 100, "URGENT": 130, "CRITICAL": 168}[pri] + rng.gauss(0, 12)
        t = rng.randint(0, 205)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], round(wt, 1), pri,
                t, t + slack, t + slack + grace, base_rew, perish, decay,
            )
        )
    storms = [
        make_storm("S1", 500, 500, 2.5, -2.1, 76, [
            {"warn_tick": 65, "start_tick": 75, "end_tick": 115, "surge_radius": 108}
        ])
    ]
    nfzs = [make_nfz("NFZ-1", 520, 480, 80, 120, 180)]
    wind = make_wind([(0, 12, -5), (60, -14, 7), (120, 13, 9), (180, -11, -8)])
    return base_scenario(
        "bm_17_micro_swarm_blitz", "Micro Swarm Blitz", "urban_night", 3017, 1000, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="205 light express orders (88% <= 3.8kg) with razor-tight 14-23 tick deadlines.",
    )


def build_bm18() -> dict[str, Any]:
    rng = random.Random(3018)
    hubs = [
        make_hub("H1", "West Lean Hub", 230, 250, 2),
        make_hub("H2", "East Lean Hub", 770, 290, 2),
        make_hub("H3", "South Lean Hub", 490, 780, 2),
    ]
    orders = []
    for i in range(175):
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 140, 420)
        d = dist(h["x"], h["y"], x, y)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.40, 0.35, 0.25])[0]
        p = standard_order_params(
            rng, pri, d, perish_prob=0.55, wt_range_small=(1.2, 4.0), wt_range_big=(4.1, 10.5)
        )
        t = rng.randint(0, 200)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], p["weight"], pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                p["base_reward"], p["perishable"], p["decay_rate"],
            )
        )
    storms = [
        make_storm("S1", 490, 470, 2.0, -1.7, 78, [
            {"warn_tick": 70, "start_tick": 80, "end_tick": 125, "surge_radius": 110}
        ])
    ]
    nfzs = [make_nfz("NFZ-1", 520, 420, 78, 125, 180)]
    blackouts = [make_blackout("BO-1", "H2", 95, 135)]
    wind = make_wind([(0, 10, -5), (70, -12, 7), (140, 11, 8)])
    return base_scenario(
        "bm_18_austerity_budget", "Austerity Budget", "valley", 3018, 550, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs, hub_blackouts=blackouts,
        description="Severe budget 550 (4-6 drones) needing 53 deliveries for 100% efficiency coverage.",
    )


def build_bm19() -> dict[str, Any]:
    rng = random.Random(3019)
    hubs = [
        make_hub("H1", "NW Berth", 190, 240, 2),
        make_hub("H2", "NE Berth", 810, 240, 2),
        make_hub("H3", "SW Berth", 190, 760, 2),
        make_hub("H4", "SE Berth", 810, 760, 2),
    ]
    orders = []
    oid = 1
    while len(orders) < 175:
        h = rng.choice(hubs)
        cx, cy = sample_order_pos(rng, h, 150, 400)
        batch_n = rng.choice([2, 3])
        t_base = rng.randint(0, 195)
        for _ in range(batch_n):
            if len(orders) >= 175:
                break
            x, y = sample_point_in_ring(rng, cx, cy, 0, 32)
            u = rng.random()
            if u < 0.40:
                wt = rng.uniform(7.6, 13.5)
            elif u < 0.75:
                wt = rng.uniform(4.1, 7.4)
            else:
                wt = rng.uniform(1.5, 3.8)
            pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.35, 0.35, 0.30])[0]
            p = standard_order_params(rng, pri, dist(h["x"], h["y"], x, y), perish_prob=0.45)
            t = min(202, t_base + rng.randint(0, 3))
            orders.append(
                make_order(
                    f"O{oid:03d}", x, y, h["id"], round(wt, 1), pri,
                    t, t + p["slack"], t + p["slack"] + p["grace"],
                    p["base_reward"], p["perishable"], p["decay_rate"],
                )
            )
            oid += 1
    storms = [
        make_storm("S1", 460, 460, 2.3, -1.8, 80, [
            {"warn_tick": 65, "start_tick": 75, "end_tick": 120, "surge_radius": 114}
        ])
    ]
    nfzs = [make_nfz("NFZ-1", 500, 500, 82, 130, 185)]
    wind = make_wind([(0, 13, -7), (65, -14, 9), (130, 12, 10), (190, -11, -8)])
    return base_scenario(
        "bm_19_fleet_cap_squeeze", "Fleet Cap Squeeze", "coastal_gale", 3019, 1100, 5,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="High budget (1100) capped at max_fleet_size=5, rewarding payload-heavy batching.",
    )


def build_bm20() -> dict[str, Any]:
    rng = random.Random(3020)
    hubs = [
        make_hub("H1", "Cliff Depot A", 220, 260, 3),
        make_hub("H2", "Cliff Depot B", 780, 260, 2),
        make_hub("H3", "Cliff Depot C", 500, 780, 3),
    ]
    orders = []
    for i in range(180):
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 140, 420)
        d = dist(h["x"], h["y"], x, y)
        u = rng.random()
        if u < 0.45:
            wt = rng.uniform(4.1, 4.4)
        elif u < 0.80:
            wt = rng.uniform(7.6, 8.2)
        else:
            wt = rng.uniform(2.8, 3.2)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.40, 0.35, 0.25])[0]
        p = standard_order_params(rng, pri, d, perish_prob=0.50)
        t = rng.randint(0, 200)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], round(wt, 1), pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                p["base_reward"], p["perishable"], p["decay_rate"],
            )
        )
    storms = [
        make_storm("S1", 500, 490, -2.1, 1.9, 76, [
            {"warn_tick": 80, "start_tick": 90, "end_tick": 130, "surge_radius": 108}
        ])
    ]
    nfzs = [make_nfz("NFZ-1", 500, 420, 76, 70, 125)]
    wind = make_wind([(0, 10, -6), (70, -11, 7), (140, 10, 8)])
    return base_scenario(
        "bm_20_weight_cliff_packing", "Weight Cliff Packing", "valley", 3020, 950, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="Adversarial bin-packing weights right above Scout/Runner/half-Heavy thresholds.",
    )


# ---------------------------------------------------------------------------
# Family 5 — Cold-Chain, Priority Traps & Wave Bursts (bm_21..bm_24)
# ---------------------------------------------------------------------------


def build_bm21() -> dict[str, Any]:
    rng = random.Random(3021)
    hubs = [
        make_hub("H1", "Cryo Central", 480, 480, 2),
        make_hub("H2", "Cryo West", 180, 280, 2),
        make_hub("H3", "Cryo East", 820, 720, 2),
    ]
    orders = []
    for i in range(185):
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 140, 420)
        d = dist(h["x"], h["y"], x, y)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.25, 0.35, 0.40])[0]
        p = standard_order_params(
            rng, pri, d,
            perish_prob=0.90,
            decay_range=(0.040, 0.065),
            allow_std_perish=True,
            wt_range_small=(1.0, 4.0),
            wt_range_big=(4.1, 10.0),
        )
        t = rng.randint(0, 200)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], p["weight"], pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                p["base_reward"], p["perishable"], p["decay_rate"],
            )
        )
    blackouts = [make_blackout("BO-1", "H1", 90, 135)]
    storms = [
        make_storm("S1", 380, 600, 2.2, -1.8, 76, [
            {"warn_tick": 110, "start_tick": 120, "end_tick": 160, "surge_radius": 108}
        ])
    ]
    nfzs = [make_nfz("NFZ-1", 650, 430, 76, 60, 120)]
    wind = make_wind([(0, 11, 6), (80, -13, -6), (160, 12, -8)])
    return base_scenario(
        "bm_21_cryo_meltdown", "Cryo Meltdown", "urban_night", 3021, 1000, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs, hub_blackouts=blackouts,
        description="90% perishable (including STANDARD) decaying at 4.0-6.5% per tick.",
    )


def build_bm22() -> dict[str, Any]:
    rng = random.Random(3022)
    hubs = [
        make_hub("H1", "West Siren", 200, 260, 2),
        make_hub("H2", "East Siren", 800, 260, 2),
        make_hub("H3", "South Siren", 500, 780, 2),
    ]
    orders = []
    oid = 1
    # 35 bait CRITICAL orders: far, heavy, extreme decay, near-impossible on-time
    for _ in range(35):
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 640, 840)
        t = rng.randint(5, 195)
        slack = rng.randint(17, 23)
        orders.append(
            make_order(
                f"O{oid:03d}", x, y, h["id"], round(rng.uniform(9.0, 12.5), 1), "CRITICAL",
                t, t + slack, t + slack + 25,
                round(rng.uniform(165, 210), 1), True, 0.055,
            )
        )
        oid += 1
    # 145 clustered high-ROI URGENT/STANDARD orders
    while len(orders) < 180:
        h = rng.choice(hubs)
        cx, cy = sample_order_pos(rng, h, 140, 290)
        cluster_n = rng.randint(4, 6)
        t_base = rng.randint(0, 198)
        for _ in range(cluster_n):
            if len(orders) >= 180:
                break
            x, y = sample_point_in_ring(rng, cx, cy, 0, 28)
            pri = rng.choices(["STANDARD", "URGENT"], [0.45, 0.55])[0]
            wt = round(rng.uniform(1.4, 5.5), 1)
            slack = rng.randint(26, 44)
            grace = rng.randint(18, 30)
            rew = rng.uniform(100, 130) if pri == "STANDARD" else rng.uniform(125, 160)
            t = min(202, t_base + rng.randint(0, 3))
            orders.append(
                make_order(
                    f"O{oid:03d}", x, y, h["id"], wt, pri,
                    t, t + slack, t + slack + grace, rew, False, 0.0,
                )
            )
            oid += 1
    storms = [
        make_storm("S1", 500, 500, 1.8, -1.8, 82, [
            {"warn_tick": 70, "start_tick": 80, "end_tick": 125, "surge_radius": 114}
        ])
    ]
    nfzs = [make_nfz("NFZ-1", 500, 480, 80, 130, 185)]
    wind = make_wind([(0, 10, -5), (75, -12, 7), (150, 11, 8)])
    return base_scenario(
        "bm_22_siren_bait_trap", "Siren Bait Trap", "valley", 3022, 950, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="35 poisoned long/heavy CRITICAL baits masking 145 clustered high-ROI orders.",
    )


def build_bm23() -> dict[str, Any]:
    rng = random.Random(3023)
    hubs = [
        make_hub("H1", "Harbor NW", 190, 230, 3),
        make_hub("H2", "Harbor NE", 810, 230, 3),
        make_hub("H3", "Harbor SW", 190, 770, 2),
        make_hub("H4", "Harbor SE", 810, 770, 2),
    ]
    wave_specs = [
        (30, 40, 58),
        (110, 120, 62),
        (180, 190, 60),
    ]
    orders = []
    oid = 1
    for t0, t1, count in wave_specs:
        for _ in range(count):
            h = rng.choice(hubs)
            x, y = sample_order_pos(rng, h, 140, 420)
            d = dist(h["x"], h["y"], x, y)
            pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.35, 0.35, 0.30])[0]
            p = standard_order_params(rng, pri, d, perish_prob=0.60)
            t = rng.randint(t0, t1)
            orders.append(
                make_order(
                    f"O{oid:03d}", x, y, h["id"], p["weight"], pri,
                    t, t + p["slack"], t + p["slack"] + p["grace"],
                    p["base_reward"], p["perishable"], p["decay_rate"],
                )
            )
            oid += 1
    # 20 trickle orders in lulls
    for _ in range(20):
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 140, 420)
        d = dist(h["x"], h["y"], x, y)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.50, 0.30, 0.20])[0]
        p = standard_order_params(rng, pri, d, perish_prob=0.45)
        t = rng.choice([rng.randint(0, 25), rng.randint(55, 100), rng.randint(135, 172)])
        orders.append(
            make_order(
                f"O{oid:03d}", x, y, h["id"], p["weight"], pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                p["base_reward"], p["perishable"], p["decay_rate"],
            )
        )
        oid += 1
    storms = [
        make_storm("S1", 450, 450, 2.4, -2.0, 78, [
            {"warn_tick": 25, "start_tick": 35, "end_tick": 70, "surge_radius": 114},
            {"warn_tick": 105, "start_tick": 115, "end_tick": 150, "surge_radius": 116},
        ]),
        make_storm("S2", 600, 580, -2.2, 1.9, 74, [
            {"warn_tick": 175, "start_tick": 185, "end_tick": 218, "surge_radius": 110},
        ]),
    ]
    nfzs = [make_nfz("NFZ-1", 500, 500, 84, 110, 165)]
    wind = make_wind([(0, 14, -6), (55, -16, 8), (115, 15, 11), (175, -14, -9)])
    return base_scenario(
        "bm_23_tsunami_waves", "Tsunami Waves", "coastal_gale", 3023, 1050, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="200 orders in 3 brutal tsunami bursts (58/62/60) synchronized with storm surges.",
    )


def build_bm24() -> dict[str, Any]:
    rng = random.Random(3024)
    hubs = [
        make_hub("H1", "West Metro", 180, 500, 3),
        make_hub("H2", "North Metro", 500, 180, 3),
        make_hub("H3", "East Metro", 820, 500, 3),
    ]
    clusters = [(120, 120), (880, 120), (120, 880), (880, 880), (500, 900), (500, 520)]
    orders = []
    for i in range(205):
        cx, cy = rng.choice(clusters)
        x, y = sample_point_in_ring(rng, cx, cy, 0, 35)
        h = min(hubs, key=lambda hh: dist(hh["x"], hh["y"], x, y))
        wt = round(rng.uniform(1.2, 3.4), 1)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.15, 0.40, 0.45])[0]
        p = standard_order_params(rng, pri, dist(h["x"], h["y"], x, y), perish_prob=0.50)
        rew = round(rng.uniform(145, 235), 1)
        t = rng.randint(0, 200)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], wt, pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                rew, p["perishable"], p["decay_rate"],
            )
        )
    storms = [
        make_storm("S1", 500, 540, 2.0, -1.5, 76, [
            {"warn_tick": 80, "start_tick": 90, "end_tick": 130, "surge_radius": 108}
        ])
    ]
    nfzs = [make_nfz("NFZ-1", 500, 500, 78, 140, 195)]
    wind = make_wind([(0, 9, -5), (75, -10, 6), (150, 11, 7)])
    return base_scenario(
        "bm_24_cluster_bonanza_high_T", "Cluster Bonanza (High T)", "valley", 3024, 1050, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="High-denominator (T > 100k) dense remote town clusters testing batch depth & P['total'] scaling.",
    )


# ---------------------------------------------------------------------------
# Family 6 — Recon Intelligence & Compound Final Boss (bm_25..bm_26)
# ---------------------------------------------------------------------------


def build_bm25() -> dict[str, Any]:
    rng = random.Random(3025)
    hubs = [
        make_hub("H1", "Recon NW", 180, 240, 3),
        make_hub("H2", "Recon NE", 820, 240, 2),
        make_hub("H3", "Recon SW", 180, 760, 2),
        make_hub("H4", "Recon SE", 820, 760, 3),
    ]
    orders = []
    for i in range(130):
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 140, 400)
        d = dist(h["x"], h["y"], x, y)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.45, 0.35, 0.20])[0]
        p = standard_order_params(rng, pri, d, perish_prob=0.45)
        t = rng.randint(0, 200)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], p["weight"], pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                p["base_reward"], p["perishable"], p["decay_rate"],
            )
        )
    recon_zones = [
        make_recon_zone("R1", 500, 180, 80, 15, 55),
        make_recon_zone("R2", 860, 500, 85, 30, 140),
        make_recon_zone("R3", 100, 500, 80, 50, 190),
        make_recon_zone("R4", 500, 880, 85, 120, 165),
    ]
    hidden_orders = []
    hid_idx = 1
    # R1: 10 CRITICAL hidden orders (origin H1) — NFZ-1 covers R1 center!
    for _ in range(10):
        x, y = sample_point_in_ring(rng, 500, 180, 10, 60)
        hidden_orders.append(
            make_hidden_order(
                f"HO{hid_idx:03d}", "R1", x, y, "H1",
                round(rng.uniform(1.6, 5.5), 1), "CRITICAL", 26, 52,
                round(rng.uniform(175, 225), 1), False, 0.0,
            )
        )
        hid_idx += 1
    # R2: 10 CRITICAL perishable hidden orders (origin H2 — NOT nearest hub H4!)
    for _ in range(10):
        x, y = sample_point_in_ring(rng, 860, 500, 10, 60)
        hidden_orders.append(
            make_hidden_order(
                f"HO{hid_idx:03d}", "R2", x, y, "H2",
                round(rng.uniform(1.8, 5.2), 1), "CRITICAL", 24, 48,
                round(rng.uniform(175, 220), 1), True, 0.035,
            )
        )
        hid_idx += 1
    # R3: decoy with 2 low-reward STANDARD hidden orders
    for _ in range(2):
        x, y = sample_point_in_ring(rng, 100, 500, 10, 50)
        hidden_orders.append(
            make_hidden_order(
                f"HO{hid_idx:03d}", "R3", x, y, "H3",
                round(rng.uniform(3.0, 5.0), 1), "STANDARD", 32, 60,
                round(rng.uniform(60, 80), 1), False, 0.0,
            )
        )
        hid_idx += 1
    # R4: 14 high-value CRITICAL/URGENT hidden orders (origin H4)
    for _ in range(14):
        x, y = sample_point_in_ring(rng, 500, 880, 10, 60)
        pri = rng.choices(["URGENT", "CRITICAL"], [0.35, 0.65])[0]
        hidden_orders.append(
            make_hidden_order(
                f"HO{hid_idx:03d}", "R4", x, y, "H4",
                round(rng.uniform(1.5, 5.8), 1), pri, 28, 54,
                round(rng.uniform(160, 215), 1), False, 0.0,
            )
        )
        hid_idx += 1
    blackouts = [make_blackout("BO-1", "H2", 40, 85)]
    nfzs = [
        make_nfz("NFZ-1", 500, 180, 88, 25, 85),
        make_nfz("NFZ-2", 500, 760, 82, 125, 180),
    ]
    storms = [
        make_storm("S1", 500, 500, 2.0, -1.8, 76, [
            {"warn_tick": 90, "start_tick": 100, "end_tick": 140, "surge_radius": 110}
        ])
    ]
    wind = make_wind([(0, 10, -5), (70, -12, 7), (140, 11, 8)])
    return base_scenario(
        "bm_25_phantom_recon_web", "Phantom Recon Web", "mountain_frontier", 3025, 1050, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        hub_blackouts=blackouts, recon_zones=recon_zones, hidden_orders=hidden_orders,
        description="4 recon zones (36 hidden orders) with NFZ-masked scan, decoy zone, and non-nearest origin.",
    )


def build_bm26() -> dict[str, Any]:
    rng = random.Random(3026)
    hubs = [
        make_hub("H1", "Gauntlet NW", 150, 220, 2),
        make_hub("H2", "Gauntlet NE", 840, 210, 1),
        make_hub("H3", "Gauntlet SW", 210, 790, 2),
        make_hub("H4", "Gauntlet SE", 830, 770, 1),
    ]
    orders = []
    for i in range(195):
        h = rng.choice(hubs)
        if rng.random() < 0.35:
            x, y = sample_order_pos(rng, h, 500, 800)
            slack_b = 14.0
        else:
            x, y = sample_order_pos(rng, h, 150, 350)
            slack_b = 0.0
        d = dist(h["x"], h["y"], x, y)
        u = rng.random()
        if u < 0.25:
            wt = rng.uniform(7.6, 14.5)
        elif u < 0.60:
            wt = rng.uniform(4.1, 7.4)
        else:
            wt = rng.uniform(1.2, 4.0)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.30, 0.38, 0.32])[0]
        p = standard_order_params(
            rng, pri, d, perish_prob=0.75, decay_range=(0.025, 0.045), slack_bonus=slack_b
        )
        t = rng.randint(0, 200)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], round(wt, 1), pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                p["base_reward"], p["perishable"], p["decay_rate"],
            )
        )
    recon_zones = [
        make_recon_zone("R1", 500, 150, 85, 25, 120),
        make_recon_zone("R2", 500, 850, 85, 100, 185),
    ]
    hidden_orders = []
    for i in range(5):
        x, y = sample_point_in_ring(rng, 500, 150, 10, 55)
        hidden_orders.append(
            make_hidden_order(
                f"HO{i+1:03d}", "R1", x, y, "H1", round(rng.uniform(1.5, 5.5), 1),
                "CRITICAL", 26, 54, round(rng.uniform(175, 220), 1), True, 0.030,
            )
        )
    for i in range(5):
        x, y = sample_point_in_ring(rng, 500, 850, 10, 55)
        hidden_orders.append(
            make_hidden_order(
                f"HO{i+6:03d}", "R2", x, y, "H4", round(rng.uniform(1.5, 5.5), 1),
                "CRITICAL", 26, 54, round(rng.uniform(175, 220), 1), True, 0.030,
            )
        )
    storms = [
        make_storm("S1", 400, 400, 2.5, -2.0, 78, [
            {"warn_tick": 40, "start_tick": 50, "end_tick": 90, "surge_radius": 114},
            {"warn_tick": 135, "start_tick": 145, "end_tick": 185, "surge_radius": 116},
        ]),
        make_storm("S2", 620, 620, -2.4, 2.1, 76, [
            {"warn_tick": 85, "start_tick": 95, "end_tick": 135, "surge_radius": 112},
            {"warn_tick": 170, "start_tick": 180, "end_tick": 215, "surge_radius": 114},
        ]),
    ]
    nfzs = [
        make_nfz("NFZ-1", 480, 420, 82, 35, 95),
        make_nfz("NFZ-2", 520, 560, 82, 90, 150),
        make_nfz("NFZ-3", 500, 490, 84, 145, 205),
    ]
    blackouts = [
        make_blackout("BO-1", "H1", 60, 105),
        make_blackout("BO-2", "H3", 130, 175),
    ]
    wind = make_wind([(0, 17, -11), (45, -19, 13), (95, 16, 15), (145, -18, -14), (195, 15, -12)])
    return base_scenario(
        "bm_26_perfect_storm_gauntlet", "Perfect Storm Gauntlet", "archipelago", 3026, 950, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        hub_blackouts=blackouts, recon_zones=recon_zones, hidden_orders=hidden_orders,
        description="Every mechanic maxed simultaneously: 4 surges, 3 NFZs, 2 blackouts, 2 recon zones, 205 orders.",
    )


# ---------------------------------------------------------------------------
# Family 7 — Dedicated Adversarial Edge-Case Suite (bm_27..bm_30, edge_case)
# ---------------------------------------------------------------------------


def build_bm27() -> dict[str, Any]:
    rng = random.Random(3027)
    hubs = [
        make_hub("H1", "Lockdown West", 240, 300, 3),
        make_hub("H2", "Lockdown East", 760, 300, 3),
        make_hub("H3", "Open South", 500, 780, 2),
    ]
    nfzs = [
        make_nfz("NFZ-1", 240, 300, 95, 50, 115),
        make_nfz("NFZ-2", 760, 300, 95, 130, 195),
    ]
    orders = []
    oid = 1
    # 25 free hub-dock-radius orders (12-23u from a hub)
    for _ in range(25):
        h = rng.choice(hubs)
        x, y = sample_point_in_ring(rng, h["x"], h["y"], 12.0, 23.0)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.40, 0.35, 0.25])[0]
        p = standard_order_params(rng, pri, 20.0, perish_prob=0.40)
        t = rng.randint(45, 195)
        orders.append(
            make_order(
                f"O{oid:03d}", x, y, h["id"], p["weight"], pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                p["base_reward"], p["perishable"], p["decay_rate"],
            )
        )
        oid += 1
    # 20 orders within 5-16u inside the hub-NFZ boundary
    for _ in range(20):
        z, h = rng.choice([(nfzs[0], hubs[0]), (nfzs[1], hubs[1])])
        x, y = sample_point_in_ring(rng, z["x"], z["y"], z["radius"] - 16.0, z["radius"] - 5.0)
        pri = rng.choices(["URGENT", "CRITICAL"], [0.45, 0.55])[0]
        p = standard_order_params(rng, pri, z["radius"], perish_prob=0.45)
        t = rng.randint(z["start_tick"], z["end_tick"] - 10)
        orders.append(
            make_order(
                f"O{oid:03d}", x, y, h["id"], p["weight"], pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                p["base_reward"], p["perishable"], p["decay_rate"],
            )
        )
        oid += 1
    while len(orders) < 165:
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 140, 420)
        d = dist(h["x"], h["y"], x, y)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.40, 0.35, 0.25])[0]
        p = standard_order_params(rng, pri, d, perish_prob=0.50)
        t = rng.randint(0, 200)
        orders.append(
            make_order(
                f"O{oid:03d}", x, y, h["id"], p["weight"], pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                p["base_reward"], p["perishable"], p["decay_rate"],
            )
        )
        oid += 1
    storms = [
        make_storm("S1", 500, 500, 2.0, -1.5, 76, [
            {"warn_tick": 80, "start_tick": 90, "end_tick": 130, "surge_radius": 108}
        ])
    ]
    wind = make_wind([(0, 10, -5), (75, -11, 7), (150, 9, 8)])
    return base_scenario(
        "bm_27_edge_hub_inside_nfz", "EDGE: Hub Inside NFZ", "urban_night", 3027, 1000, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="Active NFZs directly engulfing hubs H1 and H2, plus free 12-23u dock-radius deliveries.",
    )


def build_bm28() -> dict[str, Any]:
    rng = random.Random(3028)
    hubs = [
        make_hub("H1", "Alert NW", 200, 260, 3),
        make_hub("H2", "Alert NE", 800, 260, 2),
        make_hub("H3", "Alert S", 500, 780, 3),
    ]
    orders = []
    for i in range(170):
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 140, 420)
        d = dist(h["x"], h["y"], x, y)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.35, 0.35, 0.30])[0]
        p = standard_order_params(rng, pri, d, perish_prob=0.55)
        t = rng.randint(0, 200)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], p["weight"], pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                p["base_reward"], p["perishable"], p["decay_rate"],
            )
        )
    storms = [
        make_storm("S1", 460, 440, 2.5, -1.8, 80, [
            {"warn_tick": 0, "start_tick": 0, "end_tick": 45, "surge_radius": 120},
            {"warn_tick": 105, "start_tick": 110, "end_tick": 155, "surge_radius": 122},
        ]),
        make_storm("S2", 620, 600, -2.2, 2.0, 76, [
            {"warn_tick": 55, "start_tick": 60, "end_tick": 100, "surge_radius": 116},
        ]),
    ]
    nfzs = [make_nfz("NFZ-1", 500, 500, 85, 80, 145, warn_lead=5)]
    blackouts = [make_blackout("BO-1", "H2", 100, 145, warn_lead=5)]
    wind_entries = [
        (t, (1.0 if (t // 10) % 2 == 0 else -1.0) * rng.uniform(14, 20),
            (-1.0 if (t // 20) % 2 == 0 else 1.0) * rng.uniform(14, 20))
        for t in range(0, 231, 10)
    ]
    return base_scenario(
        "bm_28_edge_tick0_surge_and_short_warn", "EDGE: Tick-0 Surge & Short Warn", "coastal_gale", 3028, 1000, 14,
        hubs, orders, make_wind(wind_entries), storms=storms, no_fly_zones=nfzs, hub_blackouts=blackouts,
        description="Storm already surging at tick 0 (0 warning), 5-tick warning leads, wind shift every 10 ticks.",
    )


def build_bm29() -> dict[str, Any]:
    rng = random.Random(3029)
    hubs = [
        make_hub("H1", "Dry NW", 200, 260, 2),
        make_hub("H2", "Dry NE", 800, 260, 2),
        make_hub("H3", "Dry S", 500, 780, 2),
    ]
    orders = []
    oid = 1
    # ZERO orders in ticks 0..19! 100 sparse low-reward mid-game orders (ticks 20..199)
    for _ in range(100):
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 140, 400)
        pri = rng.choices(["STANDARD", "URGENT"], [0.65, 0.35])[0]
        t = rng.randint(20, 199)
        slack = rng.randint(26, 42)
        grace = rng.randint(18, 28)
        orders.append(
            make_order(
                f"O{oid:03d}", x, y, h["id"], round(rng.uniform(1.5, 9.5), 1), pri,
                t, min(238, t + slack), min(239, t + slack + grace),
                round(rng.uniform(45, 75), 1), False, 0.0,
            )
        )
        oid += 1
    # 50 massive endgame CRITICAL orders (ticks 205..232, expire_tick = 239)
    for _ in range(50):
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 160, 460)
        t = rng.randint(205, 232)
        dl = rng.randint(max(t + 1, 232), 239)
        orders.append(
            make_order(
                f"O{oid:03d}", x, y, h["id"], round(rng.uniform(1.5, 8.5), 1), "CRITICAL",
                t, dl, 239, round(rng.uniform(130, 180), 1), False, 0.0,
            )
        )
        oid += 1
    storms = [
        make_storm("S1", 500, 480, 1.8, -1.6, 74, [
            {"warn_tick": 170, "start_tick": 180, "end_tick": 225, "surge_radius": 110}
        ])
    ]
    nfzs = [make_nfz("NFZ-1", 480, 520, 78, 200, 239)]
    wind = make_wind([(0, 9, -5), (90, -11, 7), (185, 13, 9)])
    return base_scenario(
        "bm_29_edge_dry_spell_endgame_crunch", "EDGE: Dry Spell & Endgame Crunch", "mountain_frontier", 3029, 900, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="Zero orders at ticks 0..19, low-T midgame, then 50 huge CRITICAL orders spawning ticks 205..232.",
    )


def build_bm30() -> dict[str, Any]:
    rng = random.Random(3030)
    hubs = [
        make_hub("H1", "Mega NW", 180, 200, 3),
        make_hub("H2", "Mega NE", 820, 200, 3),
        make_hub("H3", "Mega SW", 180, 800, 3),
        make_hub("H4", "Mega SE", 820, 800, 3),
        make_hub("H5", "Mega Core", 500, 500, 2),
    ]
    orders = []
    # Heavy overlapping waves so 70-95 orders are simultaneously AVAILABLE
    wave_centers = [(0, 15, 70), (65, 80, 65), (140, 160, 55)]
    oid = 1
    for t0, t1, count in wave_centers:
        for _ in range(count):
            h = rng.choice(hubs)
            x, y = sample_order_pos(rng, h, 140, 440)
            d = dist(h["x"], h["y"], x, y)
            pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.35, 0.35, 0.30])[0]
            p = standard_order_params(
                rng, pri, d, perish_prob=0.55, slack_bonus=10.0, grace_range=(28, 38)
            )
            t = rng.randint(t0, t1)
            orders.append(
                make_order(
                    f"O{oid:03d}", x, y, h["id"], p["weight"], pri,
                    t, t + p["slack"], t + p["slack"] + p["grace"],
                    p["base_reward"], p["perishable"], p["decay_rate"],
                )
            )
            oid += 1
    recon_zones = [
        make_recon_zone("R1", 500, 140, 85, 20, 160),
        make_recon_zone("R2", 140, 500, 85, 35, 175),
        make_recon_zone("R3", 860, 500, 85, 50, 190),
    ]
    hidden_orders = []
    hidx = 1
    for rz, hid in [(recon_zones[0], "H2"), (recon_zones[1], "H1"), (recon_zones[2], "H4")]:
        for _ in range(5):
            x, y = sample_point_in_ring(rng, rz["x"], rz["y"], 10, 55)
            hidden_orders.append(
                make_hidden_order(
                    f"HO{hidx:03d}", rz["id"], x, y, hid,
                    round(rng.uniform(1.5, 5.8), 1), "CRITICAL", 30, 58,
                    round(rng.uniform(170, 220), 1), True, 0.025,
                )
            )
            hidx += 1
    storms = [
        make_storm("S1", 340, 340, 2.3, -1.9, 76, [
            {"warn_tick": 30, "start_tick": 40, "end_tick": 80, "surge_radius": 112},
            {"warn_tick": 120, "start_tick": 130, "end_tick": 170, "surge_radius": 114},
        ]),
        make_storm("S2", 660, 360, -2.1, 2.2, 74, [
            {"warn_tick": 55, "start_tick": 65, "end_tick": 105, "surge_radius": 112},
            {"warn_tick": 145, "start_tick": 155, "end_tick": 195, "surge_radius": 114},
        ]),
        make_storm("S3", 500, 680, 1.9, -2.1, 74, [
            {"warn_tick": 85, "start_tick": 95, "end_tick": 135, "surge_radius": 110},
            {"warn_tick": 175, "start_tick": 185, "end_tick": 220, "surge_radius": 112},
        ]),
    ]
    nfzs = [
        make_nfz("NFZ-1", 380, 380, 82, 35, 110),
        make_nfz("NFZ-2", 620, 380, 82, 70, 145),
        make_nfz("NFZ-3", 620, 620, 82, 105, 180),
        make_nfz("NFZ-4", 380, 620, 82, 140, 215),
    ]
    blackouts = [
        make_blackout("BO-1", "H5", 50, 95),
        make_blackout("BO-2", "H1", 105, 150),
        make_blackout("BO-3", "H4", 160, 205),
    ]
    wind = make_wind([(0, 13, -9), (50, -14, 10), (100, 12, 12), (150, -15, -10), (200, 11, -11)])
    return base_scenario(
        "bm_30_edge_max_cpu_combinatorial", "EDGE: Max CPU Combinatorial", "urban_night", 3030, 1450, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        hub_blackouts=blackouts, recon_zones=recon_zones, hidden_orders=hidden_orders,
        description="Max 14 drones, 5 hubs, 3 surging storms, 4 NFZs, 3 blackouts, 3 recon zones, 70-95 concurrent orders.",
    )


# ---------------------------------------------------------------------------
# PACK V2 — 30 Even Harder Adversarial & Edge-Case Maps (bm_31..bm_60)
# ---------------------------------------------------------------------------

# V2 Family 1 — Multi-Obstacle Hazard Labyrinths (bm_31..bm_35, realistic)


def build_bm31() -> dict[str, Any]:
    rng = random.Random(4031)
    hubs = [
        make_hub("H1", "West Entry", 110, 500, 3),
        make_hub("H2", "NE Exit", 890, 250, 2),
        make_hub("H3", "SE Exit", 890, 750, 2),
    ]
    orders = []
    for i in range(175):
        h = rng.choice(hubs)
        if rng.random() < 0.80:
            if h["id"] == "H1":
                x, y = rng.uniform(720, 950), rng.uniform(60, 940)
            else:
                x, y = rng.uniform(50, 260), rng.uniform(60, 940)
        else:
            x, y = sample_order_pos(rng, h, 140, 400)
        d = dist(h["x"], h["y"], x, y)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.35, 0.35, 0.30])[0]
        p = standard_order_params(
            rng, pri, d, perish_prob=0.68, wt_range_small=(1.5, 4.0), wt_range_big=(4.1, 12.0),
            slack_bonus=0.03 * max(0.0, d - 300.0),
        )
        t = rng.randint(0, 195)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], p["weight"], pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                p["base_reward"], p["perishable"], p["decay_rate"],
            )
        )
    nfzs = [
        make_nfz("NFZ-1", 360, 220, 135, 30, 145),
        make_nfz("NFZ-2", 360, 420, 120, 40, 155),
        make_nfz("NFZ-3", 640, 780, 135, 50, 175),
        make_nfz("NFZ-4", 640, 580, 120, 60, 185),
        make_nfz("NFZ-5", 500, 500, 110, 165, 225),
    ]
    storms = [
        make_storm("S1", 500, 500, 1.4, -2.2, 80, [
            {"warn_tick": 65, "start_tick": 75, "end_tick": 120, "surge_radius": 120},
            {"warn_tick": 155, "start_tick": 165, "end_tick": 210, "surge_radius": 122},
        ])
    ]
    wind = make_wind([(0, 15, -10), (55, -16, 12), (115, 16, 14), (175, -15, -13)])
    return base_scenario(
        "bm_31_chicane_slalom", "Chicane Slalom", "coastal_gale", 4031, 950, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="Overlapping S-curve double-baffle NFZs and late center seal forcing multi-turn detours.",
    )


def build_bm32() -> dict[str, Any]:
    rng = random.Random(4032)
    hubs = [
        make_hub("H1", "Siege NW", 200, 260, 2),
        make_hub("H2", "Siege NE", 800, 260, 2),
        make_hub("H3", "Siege S", 500, 800, 2),
    ]
    orders = []
    for i in range(170):
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 180, 480)
        d = dist(h["x"], h["y"], x, y)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.30, 0.35, 0.35])[0]
        p = standard_order_params(rng, pri, d, perish_prob=0.72, wt_range_big=(4.1, 12.0))
        t = rng.randint(0, 198)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], p["weight"], pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                p["base_reward"], p["perishable"], p["decay_rate"],
            )
        )
    storms = [
        make_storm("S1", 420, 340, 2.2, 1.5, 68, [
            {"warn_tick": 10, "start_tick": 20, "end_tick": 36, "surge_radius": 82},
            {"warn_tick": 60, "start_tick": 70, "end_tick": 115, "surge_radius": 145},
            {"warn_tick": 160, "start_tick": 170, "end_tick": 215, "surge_radius": 148},
        ]),
        make_storm("S2", 600, 560, -2.1, -1.6, 68, [
            {"warn_tick": 14, "start_tick": 24, "end_tick": 40, "surge_radius": 82},
            {"warn_tick": 110, "start_tick": 120, "end_tick": 165, "surge_radius": 144},
        ]),
        make_storm("S3", 360, 620, 1.9, -2.1, 68, [
            {"warn_tick": 18, "start_tick": 28, "end_tick": 44, "surge_radius": 82},
            {"warn_tick": 85, "start_tick": 95, "end_tick": 140, "surge_radius": 142},
            {"warn_tick": 175, "start_tick": 185, "end_tick": 225, "surge_radius": 146},
        ]),
    ]
    nfzs = [
        make_nfz("NFZ-1", 480, 460, 85, 55, 125),
        make_nfz("NFZ-2", 520, 540, 85, 130, 200),
    ]
    wind = make_wind([(0, 14, -9), (50, -16, 11), (100, 15, 13), (150, -17, -11), (200, 14, -12)])
    return base_scenario(
        "bm_32_storm_prison_siege", "Storm Prison Siege", "coastal_gale", 4032, 900, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="Small decoy surges silence shock reserve before massive r=142..148 storm surges hit.",
    )


def build_bm33() -> dict[str, Any]:
    rng = random.Random(4033)
    hubs = [
        make_hub("H1", "Jet West", 160, 280, 3),
        make_hub("H2", "Jet East", 840, 280, 2),
        make_hub("H3", "Jet South", 500, 800, 2),
    ]
    orders = []
    for i in range(165):
        h = rng.choice(hubs)
        if rng.random() < 0.70:
            for _ in range(100):
                x, y = sample_order_pos(rng, h, 320, 620)
                if abs(x - h["x"]) >= 320:
                    break
        else:
            x, y = sample_order_pos(rng, h, 160, 420)
        d = dist(h["x"], h["y"], x, y)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.35, 0.35, 0.30])[0]
        p = standard_order_params(
            rng, pri, d, perish_prob=0.58, small_prob=0.30,
            wt_range_small=(2.0, 4.0), wt_range_big=(4.1, 13.0),
            slack_bonus=0.025 * d,
        )
        t = rng.randint(0, 195)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], p["weight"], pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                p["base_reward"], p["perishable"], p["decay_rate"],
            )
        )
    wind_entries = []
    for idx, t in enumerate(range(0, 226, 25)):
        sx = 1.0 if idx % 2 == 0 else -1.0
        sy = -1.0 if (idx // 2) % 2 == 0 else 1.0
        wind_entries.append((t, sx * rng.uniform(31, 36), sy * rng.uniform(6, 12)))
    storms = [
        make_storm("S1", 300, 420, 2.6, 1.8, 84, [
            {"warn_tick": 50, "start_tick": 60, "end_tick": 105, "surge_radius": 124},
            {"warn_tick": 145, "start_tick": 155, "end_tick": 200, "surge_radius": 126},
        ]),
        make_storm("S2", 700, 560, -2.6, -1.8, 82, [
            {"warn_tick": 90, "start_tick": 100, "end_tick": 145, "surge_radius": 122},
        ]),
    ]
    nfzs = [make_nfz("NFZ-1", 500, 460, 88, 75, 155)]
    return base_scenario(
        "bm_33_jet_stream_wall", "Jet Stream Wall", "mountain_frontier", 4033, 950, 14,
        hubs, orders, make_wind(wind_entries), storms=storms, no_fly_zones=nfzs,
        description="Brutal +/-36 jet-stream reversals every 25 ticks causing 11-12.6u/tick drift.",
    )


def build_bm34() -> dict[str, Any]:
    rng = random.Random(4034)
    hubs = [
        make_hub("H1", "Cage NW", 140, 140, 2),
        make_hub("H2", "Cage NE", 860, 140, 2),
        make_hub("H3", "Cage SW", 140, 860, 2),
        make_hub("H4", "Cage SE", 860, 860, 2),
    ]
    nfzs = [
        make_nfz("NFZ-1", 500, 310, 105, 30, 135),
        make_nfz("NFZ-2", 690, 500, 105, 45, 165),
        make_nfz("NFZ-3", 500, 690, 105, 65, 195),
        make_nfz("NFZ-4", 310, 500, 105, 95, 220),
        make_nfz("NFZ-5", 500, 310, 105, 150, 230),
    ]
    orders = []
    for i in range(175):
        h = rng.choice(hubs)
        if rng.random() < 0.75:
            x, y = rng.uniform(350, 650), rng.uniform(350, 650)
            pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.20, 0.30, 0.50])[0]
            rew = rng.uniform(175, 275)
        else:
            x, y = sample_order_pos(rng, h, 160, 440)
            pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.35, 0.35, 0.30])[0]
            rew = rng.uniform(110, 190)
        d = dist(h["x"], h["y"], x, y)
        p = standard_order_params(
            rng, pri, d, perish_prob=0.55, slack_bonus=0.02 * max(0.0, d - 320.0)
        )
        t = rng.randint(0, 195)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], p["weight"], pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                rew, p["perishable"], p["decay_rate"],
            )
        )
    storms = [
        make_storm("S1", 500, 500, 1.6, -1.6, 74, [
            {"warn_tick": 80, "start_tick": 90, "end_tick": 140, "surge_radius": 112}
        ])
    ]
    wind = make_wind([(0, 11, -7), (65, -13, 9), (130, 12, 10), (190, -10, -11)])
    return base_scenario(
        "bm_34_nfz_ring_cage", "NFZ Ring Cage", "urban_night", 4034, 950, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="Rotating 4-wall NFZ cage enclosing high-value CRITICAL orders (T ~ 115k).",
    )


def build_bm35() -> dict[str, Any]:
    rng = random.Random(4035)
    hubs = [
        make_hub("H1", "North Coast W", 150, 95, 2),
        make_hub("H2", "North Coast C", 500, 95, 3),
        make_hub("H3", "North Coast E", 850, 95, 2),
    ]
    orders = []
    for i in range(160):
        h = rng.choice(hubs)
        if rng.random() < 0.75:
            x, y = rng.uniform(60, 940), rng.uniform(660, 945)
            d = dist(h["x"], h["y"], x, y)
            slack = rng.randint(44, 74)
        else:
            x, y = sample_order_pos(rng, h, 150, 420)
            d = dist(h["x"], h["y"], x, y)
            slack = rng.randint(24, 46)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.35, 0.35, 0.30])[0]
        p = standard_order_params(rng, pri, d, perish_prob=0.50, wt_range_big=(4.1, 12.0))
        t = rng.randint(0, 190)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], p["weight"], pri,
                t, t + slack, t + slack + p["grace"],
                p["base_reward"] * 1.15, p["perishable"], p["decay_rate"],
            )
        )
    nfzs = [
        make_nfz("NFZ-1", 220, 420, 140, 35, 140),
        make_nfz("NFZ-2", 780, 420, 140, 55, 165),
        make_nfz("NFZ-3", 500, 420, 105, 160, 225),
    ]
    storms = [
        make_storm("S1", 500, 420, 2.0, -1.2, 85, [
            {"warn_tick": 65, "start_tick": 75, "end_tick": 125, "surge_radius": 130},
            {"warn_tick": 155, "start_tick": 165, "end_tick": 210, "surge_radius": 128},
        ])
    ]
    wind = make_wind([(0, 8, -22), (55, -10, 22), (110, 9, -23), (165, -8, 22)])
    return base_scenario(
        "bm_35_razor_coast_pinch", "Razor Coast Pinch", "archipelago", 4035, 900, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="North-coast hubs cut off from southern islands by dual r=140 NFZs and +/-22 N-S shear.",
    )


# V2 Family 2 — Mandatory Relay & Refuel Frontiers (bm_36..bm_40, realistic)


def build_bm36() -> dict[str, Any]:
    rng = random.Random(4036)
    hubs = [
        make_hub("H1", "West Depot", 80, 500, 3),
        make_hub("H2", "Mid Refuel", 490, 500, 3),
        make_hub("H3", "North Refuel", 490, 140, 2),
    ]
    orders = []
    for i in range(160):
        if rng.random() < 0.85:
            h = hubs[0]
            x, y = rng.uniform(830, 960), rng.uniform(120, 880)
            wt = rng.uniform(5.5, 14.5)
            slack = rng.randint(55, 85)
            rew = rng.uniform(150, 230)
            pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.30, 0.40, 0.30])[0]
            perish = False
            decay = 0.0
        else:
            h = rng.choice(hubs[1:])
            x, y = sample_order_pos(rng, h, 140, 360)
            pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.40, 0.35, 0.25])[0]
            p = standard_order_params(rng, pri, dist(h["x"], h["y"], x, y), perish_prob=0.40)
            wt, slack, rew, perish, decay = p["weight"], p["slack"], p["base_reward"], p["perishable"], p["decay_rate"]
        t = rng.randint(0, 178)
        grace = rng.randint(20, 35)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], round(wt, 1), pri,
                t, t + slack, t + slack + grace, rew, perish, decay,
            )
        )
    storms = [
        make_storm("S1", 680, 380, -1.5, 2.2, 76, [
            {"warn_tick": 70, "start_tick": 80, "end_tick": 125, "surge_radius": 114}
        ])
    ]
    nfzs = [make_nfz("NFZ-1", 300, 350, 85, 80, 145)]
    wind = make_wind([(0, -14, 4), (80, -16, -5), (160, 12, 4)])
    return base_scenario(
        "bm_36_impossible_without_refuel", "Impossible Without Refuel", "mountain_frontier", 4036, 1050, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="85% of orders are 5.5-14.5kg hauls 760-940u east of H1 with zero Scout-eligible freight.",
    )


def build_bm37() -> dict[str, Any]:
    rng = random.Random(4037)
    hubs = [
        make_hub("H1", "Chain Start", 90, 90, 3),
        make_hub("H2", "Bridge 1", 360, 360, 2),
        make_hub("H3", "Bridge 2", 640, 640, 2),
        make_hub("H4", "Chain End", 910, 910, 1),
    ]
    orders = []
    for i in range(165):
        if rng.random() < 0.75:
            h = hubs[0]
            x, y = sample_point_in_ring(rng, hubs[3]["x"], hubs[3]["y"], 25, 190)
            d = dist(h["x"], h["y"], x, y)
            if d < 920:
                x, y = sample_order_pos(rng, h, 920, 1200)
            wt = rng.uniform(4.5, 13.5)
            slack = rng.randint(60, 90)
            pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.35, 0.35, 0.30])[0]
            rew = rng.uniform(155, 240)
            perish, decay = False, 0.0
        else:
            h = rng.choice(hubs)
            x, y = sample_order_pos(rng, h, 180, 460)
            pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.40, 0.35, 0.25])[0]
            p = standard_order_params(rng, pri, dist(h["x"], h["y"], x, y), perish_prob=0.35)
            wt, slack, rew, perish, decay = p["weight"], p["slack"], p["base_reward"], p["perishable"], p["decay_rate"]
        t = rng.randint(0, 175)
        grace = rng.randint(20, 34)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], round(wt, 1), pri,
                t, t + slack, t + slack + grace, rew, perish, decay,
            )
        )
    blackouts = [
        make_blackout("BO-1", "H2", 55, 100),
        make_blackout("BO-2", "H3", 105, 150),
        make_blackout("BO-3", "H4", 155, 205),
    ]
    storms = [
        make_storm("S1", 500, 500, 2.2, -2.2, 80, [
            {"warn_tick": 70, "start_tick": 80, "end_tick": 125, "surge_radius": 118}
        ])
    ]
    nfzs = [make_nfz("NFZ-1", 500, 500, 86, 125, 185)]
    wind = make_wind([(0, -15, -13), (60, 15, 13), (120, -16, -14), (180, 14, 12)])
    return base_scenario(
        "bm_37_relay_with_blackout_bridge", "Relay With Blackout Bridge", "archipelago", 4037, 1000, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs, hub_blackouts=blackouts,
        description="920-1200u diagonal relay chain with rolling blackouts disabling each bridge hub in turn.",
    )


def build_bm38() -> dict[str, Any]:
    rng = random.Random(4038)
    hubs = [
        make_hub("H1", "Gorge Mouth", 100, 500, 3),
        make_hub("H2", "Gorge Relay", 520, 500, 2),
        make_hub("H3", "Gorge South", 520, 860, 2),
    ]
    orders = []
    for i in range(155):
        if rng.random() < 0.75:
            h = hubs[0]
            x, y = rng.uniform(780, 955), rng.uniform(100, 900)
            wt = rng.uniform(4.5, 12.5)
            slack = rng.randint(48, 78)
            pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.35, 0.35, 0.30])[0]
            rew = rng.uniform(145, 225)
            perish, decay = False, 0.0
        else:
            h = rng.choice(hubs[1:])
            x, y = sample_order_pos(rng, h, 140, 380)
            pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.40, 0.35, 0.25])[0]
            p = standard_order_params(rng, pri, dist(h["x"], h["y"], x, y), perish_prob=0.40)
            wt, slack, rew, perish, decay = p["weight"], p["slack"], p["base_reward"], p["perishable"], p["decay_rate"]
        t = rng.randint(0, 182)
        grace = rng.randint(20, 34)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], round(wt, 1), pri,
                t, t + slack, t + slack + grace, rew, perish, decay,
            )
        )
    wind = make_wind([(0, -25, 3), (60, -28, -4), (120, -26, 4), (185, 18, -3)])
    storms = [
        make_storm("S1", 700, 500, -1.2, 2.4, 78, [
            {"warn_tick": 65, "start_tick": 75, "end_tick": 120, "surge_radius": 116}
        ])
    ]
    nfzs = [make_nfz("NFZ-1", 320, 620, 84, 75, 140)]
    return base_scenario(
        "bm_38_headwind_gorge_relay", "Headwind Gorge Relay", "mountain_frontier", 4038, 950, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="Sustained -28 headwind slashing Heavy outbound speed in half across an eastern frontier.",
    )


def build_bm39() -> dict[str, Any]:
    rng = random.Random(4039)
    hubs = [
        make_hub("H1", "Mainland N", 120, 240, 3),
        make_hub("H2", "Mainland S", 120, 760, 3),
        make_hub("H3", "Forward 1-Pad", 850, 500, 1),
    ]
    orders = []
    for i in range(165):
        if rng.random() < 0.65:
            h = rng.choice([hubs[0], hubs[1]])
            x, y = rng.uniform(700, 955), rng.uniform(80, 920)
            slack = rng.randint(44, 72)
        else:
            h = hubs[2]
            x, y = rng.uniform(150, 450), rng.uniform(120, 880)
            slack = rng.randint(40, 66)
        d = dist(h["x"], h["y"], x, y)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.35, 0.35, 0.30])[0]
        p = standard_order_params(rng, pri, d, perish_prob=0.45, wt_range_big=(4.1, 12.0))
        t = rng.randint(0, 185)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], p["weight"], pri,
                t, t + slack, t + slack + p["grace"],
                p["base_reward"] * 1.15, p["perishable"], p["decay_rate"],
            )
        )
    blackouts = [
        make_blackout("BO-1", "H3", 50, 105),
        make_blackout("BO-2", "H3", 135, 190),
    ]
    storms = [
        make_storm("S1", 600, 480, 1.8, -2.2, 80, [
            {"warn_tick": 60, "start_tick": 70, "end_tick": 115, "surge_radius": 118},
            {"warn_tick": 145, "start_tick": 155, "end_tick": 195, "surge_radius": 118},
        ])
    ]
    nfzs = [make_nfz("NFZ-1", 520, 500, 88, 95, 160)]
    wind = make_wind([(0, -16, 6), (70, 15, -7), (145, -17, -6)])
    return base_scenario(
        "bm_39_no_return_island_trap", "No Return Island Trap", "archipelago", 4039, 950, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs, hub_blackouts=blackouts,
        description="Forward 1-pad island hub blacks out 110 of 240 ticks, stranding careless outbound runs.",
    )


def build_bm40() -> dict[str, Any]:
    rng = random.Random(4040)
    hubs = [
        make_hub("H1", "NW Pole", 110, 110, 2),
        make_hub("H2", "SE Pole", 890, 890, 2),
    ]
    orders = []
    for i in range(155):
        h = rng.choice(hubs)
        for _ in range(150):
            if rng.random() < 0.60:
                if rng.random() < 0.5:
                    x, y = rng.uniform(650, 940), rng.uniform(60, 350)
                else:
                    x, y = rng.uniform(60, 350), rng.uniform(650, 940)
                d_near = min(dist(x, y, z["x"], z["y"]) for z in hubs)
                if 550 <= d_near <= 780:
                    break
            else:
                x, y = rng.uniform(260, 740), rng.uniform(260, 740)
                d_near = min(dist(x, y, z["x"], z["y"]) for z in hubs)
                if 400 <= d_near <= 620:
                    break
        else:
            x, y = 800.0, 200.0
        d = dist(h["x"], h["y"], x, y)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.35, 0.35, 0.30])[0]
        p = standard_order_params(rng, pri, d, perish_prob=0.40, wt_range_big=(4.1, 12.5))
        slack = rng.randint(44, 72)
        t = rng.randint(0, 185)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], p["weight"], pri,
                t, t + slack, t + slack + p["grace"],
                p["base_reward"] * 1.15, p["perishable"], p["decay_rate"],
            )
        )
    storms = [
        make_storm("S1", 500, 300, 2.0, 2.4, 84, [
            {"warn_tick": 55, "start_tick": 65, "end_tick": 110, "surge_radius": 124},
            {"warn_tick": 150, "start_tick": 160, "end_tick": 200, "surge_radius": 124},
        ]),
        make_storm("S2", 500, 700, -2.0, -2.4, 82, [
            {"warn_tick": 100, "start_tick": 110, "end_tick": 155, "surge_radius": 122},
        ]),
    ]
    nfzs = [make_nfz("NFZ-1", 500, 500, 92, 85, 155)]
    wind = make_wind([(0, 16, -16), (60, -17, 17), (120, 18, 14), (180, -16, -16)])
    return base_scenario(
        "bm_40_twin_pole_ocean", "Twin Pole Ocean", "archipelago", 4040, 850, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="Only 2 corner hubs 1103u apart; 60% of orders lie 550-780u from BOTH hubs.",
    )


# V2 Family 3 — Infrastructure Apocalypse (bm_41..bm_45, realistic)


def build_bm41() -> dict[str, Any]:
    rng = random.Random(4041)
    hubs = [
        make_hub("H1", "West Single", 260, 500, 1),
        make_hub("H2", "East Single", 740, 500, 1),
    ]
    orders = []
    for i in range(190):
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 220, 480)
        d = dist(h["x"], h["y"], x, y)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.35, 0.35, 0.30])[0]
        p = standard_order_params(
            rng, pri, d, perish_prob=0.68, wt_range_small=(1.5, 4.0), wt_range_big=(4.1, 11.5)
        )
        t = rng.randint(0, 200)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], p["weight"], pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                p["base_reward"], p["perishable"], p["decay_rate"],
            )
        )
    storms = [
        make_storm("S1", 500, 480, 2.0, -2.1, 78, [
            {"warn_tick": 70, "start_tick": 80, "end_tick": 125, "surge_radius": 114}
        ])
    ]
    nfzs = [make_nfz("NFZ-1", 500, 500, 82, 115, 175)]
    wind = make_wind([(0, 13, -7), (75, -14, 8), (150, 12, 9)])
    return base_scenario(
        "bm_41_two_pad_famine", "Two Pad Famine", "urban_night", 4041, 1050, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="Only 2 charging pads across the entire map supporting 9-10 drones and 190 orders.",
    )


def build_bm42() -> dict[str, Any]:
    rng = random.Random(4042)
    hubs = [
        make_hub("H1", "Blitz NW", 200, 250, 1),
        make_hub("H2", "Blitz NE", 800, 250, 1),
        make_hub("H3", "Blitz S", 500, 790, 1),
    ]
    blackouts = [
        make_blackout("BO-1", "H1", 25, 75),
        make_blackout("BO-2", "H2", 55, 110),
        make_blackout("BO-3", "H3", 90, 145),
        make_blackout("BO-4", "H1", 125, 180),
        make_blackout("BO-5", "H2", 160, 215),
        make_blackout("BO-6", "H3", 185, 230),
    ]
    bo_windows = [
        ("H1", 20, 70, 22),
        ("H2", 50, 105, 22),
        ("H3", 85, 140, 22),
        ("H1", 120, 175, 22),
        ("H2", 155, 200, 16),
        ("H3", 180, 205, 16),
    ]
    orders = []
    oid = 1
    for hid, t0, t1, count in bo_windows:
        h = next(z for z in hubs if z["id"] == hid)
        for _ in range(count):
            x, y = sample_order_pos(rng, h, 150, 420)
            pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.25, 0.35, 0.40])[0]
            p = standard_order_params(rng, pri, dist(h["x"], h["y"], x, y), perish_prob=0.68)
            t = rng.randint(t0, t1)
            orders.append(
                make_order(
                    f"O{oid:03d}", x, y, h["id"], p["weight"], pri,
                    t, t + p["slack"], t + p["slack"] + p["grace"],
                    p["base_reward"], p["perishable"], p["decay_rate"],
                )
            )
            oid += 1
    while len(orders) < 185:
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 140, 420)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.35, 0.35, 0.30])[0]
        p = standard_order_params(rng, pri, dist(h["x"], h["y"], x, y), perish_prob=0.60)
        t = rng.randint(0, 200)
        orders.append(
            make_order(
                f"O{oid:03d}", x, y, h["id"], p["weight"], pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                p["base_reward"], p["perishable"], p["decay_rate"],
            )
        )
        oid += 1
    storms = [
        make_storm("S1", 500, 460, 2.2, -1.8, 76, [
            {"warn_tick": 80, "start_tick": 90, "end_tick": 135, "surge_radius": 114}
        ])
    ]
    nfzs = [make_nfz("NFZ-1", 500, 440, 80, 75, 140)]
    wind = make_wind([(0, 12, -8), (65, -13, 9), (135, 12, 10), (195, -11, -8)])
    return base_scenario(
        "bm_42_blackout_blitzkrieg", "Blackout Blitzkrieg", "urban_night", 4042, 950, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs, hub_blackouts=blackouts,
        description="1-pad hubs under nonstop overlapping blackouts leaving only 1-2 pads live from tick 25-230.",
    )


def build_bm43() -> dict[str, Any]:
    rng = random.Random(4043)
    hubs = [
        make_hub("H1", "Winter NW", 210, 270, 2),
        make_hub("H2", "Winter NE", 790, 270, 2),
        make_hub("H3", "Winter S", 500, 790, 1),
    ]
    blackouts = [
        make_blackout("BO-1A", "H1", 85, 145),
        make_blackout("BO-1B", "H2", 85, 145),
        make_blackout("BO-1C", "H3", 85, 145),
    ]
    orders = []
    for i in range(170):
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 140, 420)
        if i < 70:
            t = rng.randint(80, 142)
            pri = rng.choices(["URGENT", "CRITICAL"], [0.35, 0.65])[0]
        else:
            t = rng.choice([rng.randint(0, 75), rng.randint(150, 200)])
            pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.50, 0.30, 0.20])[0]
        p = standard_order_params(rng, pri, dist(h["x"], h["y"], x, y), perish_prob=0.60)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], p["weight"], pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                p["base_reward"], p["perishable"], p["decay_rate"],
            )
        )
    storms = [
        make_storm("S1", 500, 480, -2.1, 1.9, 80, [
            {"warn_tick": 80, "start_tick": 90, "end_tick": 140, "surge_radius": 120}
        ])
    ]
    nfzs = [make_nfz("NFZ-1", 500, 500, 82, 100, 155)]
    wind = make_wind([(0, -13, 6), (75, 14, -8), (155, -13, -7)])
    return base_scenario(
        "bm_43_long_dark_winter", "Long Dark Winter", "mountain_frontier", 4043, 900, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs, hub_blackouts=blackouts,
        description="Simultaneous 60-tick ALL-hub blackout during which 70 CRITICAL/URGENT orders spawn.",
    )


def build_bm44() -> dict[str, Any]:
    rng = random.Random(4044)
    hubs = [
        make_hub("H1", "Core Monopoly", 500, 500, 1),
        make_hub("H2", "Rim NW", 210, 250, 2),
        make_hub("H3", "Rim NE", 790, 250, 2),
        make_hub("H4", "Rim S", 500, 840, 2),
    ]
    orders = []
    for i in range(200):
        if rng.random() < 0.95:
            h = hubs[0]
            x, y = sample_order_pos(rng, h, 180, 460)
        else:
            h = rng.choice(hubs[1:])
            x, y = sample_order_pos(rng, h, 130, 350)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.35, 0.35, 0.30])[0]
        p = standard_order_params(rng, pri, dist(h["x"], h["y"], x, y), perish_prob=0.60)
        t = rng.randint(0, 200)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], p["weight"], pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                p["base_reward"], p["perishable"], p["decay_rate"],
            )
        )
    blackouts = [
        make_blackout("BO-1", "H1", 65, 105),
        make_blackout("BO-2", "H1", 155, 195),
    ]
    storms = [
        make_storm("S1", 510, 510, 0.6, -0.5, 82, [
            {"warn_tick": 55, "start_tick": 65, "end_tick": 110, "surge_radius": 122},
            {"warn_tick": 145, "start_tick": 155, "end_tick": 200, "surge_radius": 124},
        ])
    ]
    nfzs = [make_nfz("NFZ-1", 360, 380, 80, 100, 160)]
    wind = make_wind([(0, 9, -6), (70, -10, 7), (145, 11, 8)])
    return base_scenario(
        "bm_44_monopoly_starvation", "Monopoly Starvation", "valley", 4044, 900, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs, hub_blackouts=blackouts,
        description="95% of orders from a single 1-pad hub camped by a surging storm and blacked out twice.",
    )


def build_bm45() -> dict[str, Any]:
    rng = random.Random(4045)
    hubs = [
        make_hub("H1", "Cold NW", 220, 260, 1),
        make_hub("H2", "Cold NE", 780, 260, 1),
        make_hub("H3", "Cold S", 500, 780, 2),
    ]
    orders = []
    for i in range(195):
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 160, 420)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.25, 0.35, 0.40])[0]
        p = standard_order_params(
            rng, pri, dist(h["x"], h["y"], x, y),
            perish_prob=0.85, decay_range=(0.050, 0.070), allow_std_perish=True,
        )
        t = rng.randint(0, 200)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], p["weight"], pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                p["base_reward"], p["perishable"], p["decay_rate"],
            )
        )
    blackouts = [
        make_blackout("BO-1", "H3", 65, 110),
        make_blackout("BO-2", "H1", 130, 175),
    ]
    storms = [
        make_storm("S1", 500, 480, 2.2, -1.9, 78, [
            {"warn_tick": 75, "start_tick": 85, "end_tick": 130, "surge_radius": 114}
        ])
    ]
    nfzs = [make_nfz("NFZ-1", 500, 480, 80, 115, 175)]
    wind = make_wind([(0, 11, 7), (75, -13, -7), (150, 12, -8)])
    return base_scenario(
        "bm_45_pad_contention_cold_chain", "Pad Contention Cold Chain", "urban_night", 4045, 1000, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs, hub_blackouts=blackouts,
        description="4 pads, 2 blackouts, and 85% extreme-decay (5-7%/tick) perishables punishing any queue wait.",
    )


# V2 Family 4 — Extreme Fleet, Capacity & Economic Distortion (bm_46..bm_50, realistic)


def build_bm46() -> dict[str, Any]:
    rng = random.Random(4046)
    hubs = [
        make_hub("H1", "Titan W", 200, 250, 3),
        make_hub("H2", "Titan E", 800, 250, 2),
        make_hub("H3", "Titan S", 500, 790, 2),
    ]
    orders = []
    for i in range(155):
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 150, 420)
        wt = rng.uniform(9.5, 15.8) if rng.random() < 0.90 else rng.uniform(4.5, 7.4)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.35, 0.35, 0.30])[0]
        p = standard_order_params(rng, pri, dist(h["x"], h["y"], x, y), perish_prob=0.45)
        slack = rng.randint(30, 58)
        t = rng.randint(0, 195)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], round(wt, 1), pri,
                t, t + slack, t + slack + p["grace"],
                p["base_reward"], p["perishable"], p["decay_rate"],
            )
        )
    storms = [
        make_storm("S1", 500, 480, 2.1, -1.7, 80, [
            {"warn_tick": 70, "start_tick": 80, "end_tick": 125, "surge_radius": 116}
        ])
    ]
    nfzs = [make_nfz("NFZ-1", 480, 450, 82, 115, 175)]
    wind = make_wind([(0, 10, -6), (75, -12, 8), (150, 11, 7)])
    return base_scenario(
        "bm_46_titan_cargo_only", "Titan Cargo Only", "mountain_frontier", 4046, 950, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="90% ultra-heavy 9.5-15.8kg (1 order per Heavy, 0% Scout-carryable) — leaves 75% of fleet useless.",
    )


def build_bm47() -> dict[str, Any]:
    rng = random.Random(4047)
    hubs = [
        make_hub("H1", "Frugal NW", 240, 260, 2),
        make_hub("H2", "Frugal NE", 760, 260, 2),
        make_hub("H3", "Frugal S", 500, 770, 2),
    ]
    orders = []
    for i in range(165):
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 140, 390)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.40, 0.35, 0.25])[0]
        p = standard_order_params(
            rng, pri, dist(h["x"], h["y"], x, y), perish_prob=0.55,
            wt_range_small=(1.2, 4.0), wt_range_big=(4.1, 9.5),
        )
        t = rng.randint(0, 200)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], p["weight"], pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                p["base_reward"], p["perishable"], p["decay_rate"],
            )
        )
    storms = [
        make_storm("S1", 500, 480, 1.9, -1.8, 78, [
            {"warn_tick": 65, "start_tick": 75, "end_tick": 120, "surge_radius": 112}
        ])
    ]
    nfzs = [make_nfz("NFZ-1", 500, 440, 78, 110, 170)]
    blackouts = [make_blackout("BO-1", "H2", 90, 130)]
    wind = make_wind([(0, 10, -5), (70, -11, 7), (140, 10, 8)])
    return base_scenario(
        "bm_47_micro_budget_350", "Micro Budget 350", "valley", 4047, 350, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs, hub_blackouts=blackouts,
        description="Extreme budget 350 (2-4 drones) trying to hit 50 deliveries for efficiency coverage.",
    )


def build_bm48() -> dict[str, Any]:
    rng = random.Random(4048)
    hubs = [
        make_hub("H1", "Trio NW", 200, 250, 2),
        make_hub("H2", "Trio NE", 800, 250, 2),
        make_hub("H3", "Trio S", 500, 790, 2),
    ]
    orders = []
    oid = 1
    while len(orders) < 170:
        h = rng.choice(hubs)
        cx, cy = sample_order_pos(rng, h, 150, 380)
        n_cl = rng.randint(4, 6)
        t_base = rng.randint(0, 195)
        for _ in range(n_cl):
            if len(orders) >= 170:
                break
            x, y = sample_point_in_ring(rng, cx, cy, 0, 30)
            wt = rng.uniform(1.5, 3.5) if rng.random() < 0.65 else rng.uniform(8.0, 12.0)
            pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.35, 0.35, 0.30])[0]
            p = standard_order_params(rng, pri, dist(h["x"], h["y"], x, y), perish_prob=0.45)
            t = min(202, t_base + rng.randint(0, 3))
            orders.append(
                make_order(
                    f"O{oid:03d}", x, y, h["id"], round(wt, 1), pri,
                    t, t + p["slack"], t + p["slack"] + p["grace"],
                    p["base_reward"], p["perishable"], p["decay_rate"],
                )
            )
            oid += 1
    storms = [
        make_storm("S1", 500, 480, 2.2, -1.8, 80, [
            {"warn_tick": 70, "start_tick": 80, "end_tick": 125, "surge_radius": 114}
        ])
    ]
    nfzs = [make_nfz("NFZ-1", 500, 500, 80, 120, 180)]
    wind = make_wind([(0, 12, -7), (70, -13, 9), (145, 11, 9)])
    return base_scenario(
        "bm_48_three_drone_cap", "Three Drone Cap", "coastal_gale", 4048, 1200, 3,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="Budget 1200 capped at max_fleet_size=3 with 4-6 order clusters demanding max batching.",
    )


def build_bm49() -> dict[str, Any]:
    rng = random.Random(4049)
    hubs = [
        make_hub("H1", "Hyper NW", 200, 240, 2),
        make_hub("H2", "Hyper NE", 800, 240, 2),
        make_hub("H3", "Hyper SW", 200, 760, 2),
        make_hub("H4", "Hyper SE", 800, 760, 2),
    ]
    nfzs = [
        make_nfz("NFZ-1", 380, 380, 96, 35, 110),
        make_nfz("NFZ-2", 620, 380, 96, 85, 160),
        make_nfz("NFZ-3", 500, 620, 96, 130, 205),
    ]
    orders = []
    oid = 1
    # 30 high-reward CRITICAL traps inside active NFZs
    for _ in range(30):
        z = rng.choice(nfzs)
        x, y = sample_point_in_ring(rng, z["x"], z["y"], 5.0, z["radius"] - 35.0)
        h = min(hubs, key=lambda hh: dist(hh["x"], hh["y"], x, y))
        t = rng.randint(z["start_tick"], z["end_tick"] - 22)
        orders.append(
            make_order(
                f"O{oid:03d}", x, y, h["id"], round(rng.uniform(2.0, 7.5), 1), "CRITICAL",
                t, t + 20, min(z["end_tick"] - 2, t + 36),
                round(rng.uniform(260, 320), 1), False, 0.0,
            )
        )
        oid += 1
    while len(orders) < 205:
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 140, 420)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.10, 0.30, 0.60])[0]
        p = standard_order_params(rng, pri, dist(h["x"], h["y"], x, y), perish_prob=0.50)
        rew = rng.uniform(220, 320)
        t = rng.randint(0, 200)
        orders.append(
            make_order(
                f"O{oid:03d}", x, y, h["id"], p["weight"], pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                rew, p["perishable"], p["decay_rate"],
            )
        )
        oid += 1
    storms = [
        make_storm("S1", 500, 500, 2.0, -1.8, 78, [
            {"warn_tick": 80, "start_tick": 90, "end_tick": 135, "surge_radius": 114}
        ])
    ]
    wind = make_wind([(0, 11, -6), (70, -12, 8), (140, 11, 9)])
    return base_scenario(
        "bm_49_hyperinflation_T_150k", "Hyperinflation T~150k", "urban_night", 4049, 950, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="3.5x inflated reward denominator (T > 150k) with CRITICAL baits inside overlapping NFZs.",
    )


def build_bm50() -> dict[str, Any]:
    rng = random.Random(4050)
    hubs = [
        make_hub("H1", "Deflate NW", 220, 260, 3),
        make_hub("H2", "Deflate NE", 780, 260, 2),
        make_hub("H3", "Deflate S", 500, 780, 3),
    ]
    orders = []
    for i in range(150):
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 140, 420)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.70, 0.25, 0.05])[0]
        p = standard_order_params(rng, pri, dist(h["x"], h["y"], x, y), perish_prob=0.35)
        rew = rng.uniform(45, 75)
        t = rng.randint(0, 200)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], p["weight"], pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                rew, p["perishable"], p["decay_rate"],
            )
        )
    storms = [
        make_storm("S1", 500, 480, 2.0, -1.7, 76, [
            {"warn_tick": 75, "start_tick": 85, "end_tick": 130, "surge_radius": 110}
        ])
    ]
    nfzs = [make_nfz("NFZ-1", 500, 440, 78, 115, 175)]
    wind = make_wind([(0, 10, -5), (75, -12, 7), (150, 11, 8)])
    return base_scenario(
        "bm_50_deflation_T_12k", "Deflation T~12k", "valley", 4050, 950, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="Deflated reward pool (T ~ 13k) exposing hardcoded P['total']=45000 vs mu=0.18 refusal.",
    )


# V2 Family 5 — Adversarial Recon & Ultimate Compound Bosses (bm_51..bm_54, realistic)


def build_bm51() -> dict[str, Any]:
    rng = random.Random(4051)
    hubs = [
        make_hub("H1", "Mine NW", 180, 240, 2),
        make_hub("H2", "Mine NE", 820, 240, 2),
        make_hub("H3", "Mine SW", 180, 760, 2),
        make_hub("H4", "Mine SE", 820, 760, 2),
    ]
    orders = []
    for i in range(105):
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 140, 400)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.55, 0.30, 0.15])[0]
        p = standard_order_params(rng, pri, dist(h["x"], h["y"], x, y), perish_prob=0.45)
        t = rng.randint(0, 200)
        orders.append(
            make_order(
                f"O{i+1:03d}", x, y, h["id"], p["weight"], pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                p["base_reward"], p["perishable"], p["decay_rate"],
            )
        )
    recon_zones = [
        make_recon_zone("R1", 500, 170, 80, 10, 45),
        make_recon_zone("R2", 860, 500, 85, 25, 110),
        make_recon_zone("R3", 140, 500, 85, 40, 140),
        make_recon_zone("R4", 500, 860, 85, 110, 150),
        make_recon_zone("R5", 500, 500, 80, 20, 200),
    ]
    hidden_orders = []
    hidx = 1
    for _ in range(12):
        x, y = sample_point_in_ring(rng, 500, 170, 10, 55)
        hidden_orders.append(make_hidden_order(
            f"HO{hidx:03d}", "R1", x, y, "H1", round(rng.uniform(1.6, 5.5), 1),
            "CRITICAL", 24, 48, round(rng.uniform(190, 240), 1), False, 0.0,
        ))
        hidx += 1
    for _ in range(14):
        x, y = sample_point_in_ring(rng, 860, 500, 10, 55)
        hidden_orders.append(make_hidden_order(
            f"HO{hidx:03d}", "R2", x, y, "H2", round(rng.uniform(1.6, 5.2), 1),
            "CRITICAL", 20, 44, round(rng.uniform(185, 235), 1), True, 0.040,
        ))
        hidx += 1
    for _ in range(14):
        x, y = sample_point_in_ring(rng, 140, 500, 10, 55)
        hidden_orders.append(make_hidden_order(
            f"HO{hidx:03d}", "R3", x, y, "H3", round(rng.uniform(9.0, 14.0), 1),
            "CRITICAL", 28, 56, round(rng.uniform(185, 230), 1), False, 0.0,
        ))
        hidx += 1
    for _ in range(13):
        x, y = sample_point_in_ring(rng, 500, 860, 10, 55)
        hidden_orders.append(make_hidden_order(
            f"HO{hidx:03d}", "R4", x, y, "H4", round(rng.uniform(1.6, 5.8), 1),
            "CRITICAL", 25, 50, round(rng.uniform(190, 240), 1), False, 0.0,
        ))
        hidx += 1
    for _ in range(2):
        x, y = sample_point_in_ring(rng, 500, 500, 10, 50)
        hidden_orders.append(make_hidden_order(
            f"HO{hidx:03d}", "R5", x, y, "H1", round(rng.uniform(2.5, 4.5), 1),
            "STANDARD", 32, 60, round(rng.uniform(50, 65), 1), False, 0.0,
        ))
        hidx += 1
    blackouts = [make_blackout("BO-1", "H2", 30, 75)]
    nfzs = [
        make_nfz("NFZ-1", 500, 170, 92, 15, 75),
        make_nfz("NFZ-2", 500, 860, 90, 105, 165),
        make_nfz("NFZ-3", 500, 500, 85, 60, 130),
    ]
    storms = [
        make_storm("S1", 500, 500, 2.0, -1.8, 78, [
            {"warn_tick": 95, "start_tick": 105, "end_tick": 150, "surge_radius": 116}
        ])
    ]
    wind = make_wind([(0, 11, -6), (70, -13, 8), (140, 12, 9)])
    return base_scenario(
        "bm_51_recon_minefield", "Recon Minefield", "mountain_frontier", 4051, 1000, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        hub_blackouts=blackouts, recon_zones=recon_zones, hidden_orders=hidden_orders,
        description="5 NFZ-masked recon zones holding 55 hidden orders (>55% of map value), including Heavy-only R3.",
    )


def build_bm52() -> dict[str, Any]:
    rng = random.Random(4052)
    hubs = [
        make_hub("H1", "Wave NW", 190, 230, 2),
        make_hub("H2", "Wave NE", 810, 230, 2),
        make_hub("H3", "Wave SW", 190, 770, 2),
        make_hub("H4", "Wave SE", 810, 770, 2),
    ]
    orders = []
    oid = 1
    for t0, t1 in [(15, 22), (75, 82), (135, 142), (190, 197)]:
        for k in range(45):
            h = rng.choice(hubs)
            t = rng.randint(t0, t1)
            if k < 14:  # poisoned bait CRITICAL
                x, y = sample_order_pos(rng, h, 680, 880)
                slack = rng.randint(16, 20)
                orders.append(make_order(
                    f"O{oid:03d}", x, y, h["id"], round(rng.uniform(10.0, 13.0), 1), "CRITICAL",
                    t, t + slack, t + slack + 22, round(rng.uniform(175, 220), 1), True, 0.060,
                ))
            else:
                cx, cy = sample_order_pos(rng, h, 140, 290)
                x, y = sample_point_in_ring(rng, cx, cy, 0, 28)
                pri = rng.choices(["URGENT", "CRITICAL"], [0.55, 0.45])[0]
                slack = rng.randint(16, 22)
                rew = rng.uniform(125, 165) if pri == "URGENT" else rng.uniform(160, 200)
                orders.append(make_order(
                    f"O{oid:03d}", x, y, h["id"], round(rng.uniform(1.5, 4.0), 1), pri,
                    t, t + slack, t + slack + 14, rew, False, 0.0,
                ))
            oid += 1
    while len(orders) < 205:
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 140, 380)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.45, 0.35, 0.20])[0]
        p = standard_order_params(rng, pri, dist(h["x"], h["y"], x, y), perish_prob=0.50)
        t = rng.choice([rng.randint(0, 12), rng.randint(35, 65), rng.randint(95, 125), rng.randint(155, 180)])
        orders.append(make_order(
            f"O{oid:03d}", x, y, h["id"], p["weight"], pri,
            t, t + p["slack"], t + p["slack"] + p["grace"],
            p["base_reward"], p["perishable"], p["decay_rate"],
        ))
        oid += 1
    storms = [
        make_storm("S1", 450, 450, 2.3, -2.0, 78, [
            {"warn_tick": 5, "start_tick": 15, "end_tick": 55, "surge_radius": 116},
            {"warn_tick": 125, "start_tick": 135, "end_tick": 175, "surge_radius": 118},
        ]),
        make_storm("S2", 590, 580, -2.2, 1.9, 76, [
            {"warn_tick": 65, "start_tick": 75, "end_tick": 115, "surge_radius": 116},
            {"warn_tick": 175, "start_tick": 185, "end_tick": 220, "surge_radius": 116},
        ]),
    ]
    nfzs = [
        make_nfz("NFZ-1", 460, 460, 86, 50, 125),
        make_nfz("NFZ-2", 540, 540, 86, 120, 195),
    ]
    wind = make_wind([(0, 14, -7), (60, -15, 9), (120, 15, 11), (180, -14, -9)])
    return base_scenario(
        "bm_52_siren_swarm_and_waves", "Siren Swarm & Waves", "coastal_gale", 4052, 950, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="4 synchronized 45-order waves laced with poisoned long-haul CRITICAL baits during surges.",
    )


def build_bm53() -> dict[str, Any]:
    rng = random.Random(4053)
    hubs = [
        make_hub("H1", "Knapsack W", 170, 500, 2),
        make_hub("H2", "Knapsack N", 500, 170, 1),
        make_hub("H3", "Knapsack E", 830, 500, 2),
    ]
    towns = [(100, 100), (900, 100), (100, 900), (900, 900), (500, 910)]
    orders = []
    oid = 1
    while len(orders) < 205:
        cx, cy = rng.choice(towns)
        h = min(hubs, key=lambda hh: dist(hh["x"], hh["y"], cx, cy))
        burst = rng.randint(8, 10)
        t_base = rng.randint(0, 190)
        for _ in range(burst):
            if len(orders) >= 205:
                break
            x, y = sample_point_in_ring(rng, cx, cy, 0, 25)
            wt = round(rng.uniform(1.0, 2.4), 1)
            pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.25, 0.35, 0.40])[0]
            p = standard_order_params(rng, pri, dist(h["x"], h["y"], x, y), perish_prob=0.50, slack_bonus=8.0)
            t = min(200, t_base + rng.randint(0, 2))
            orders.append(make_order(
                f"O{oid:03d}", x, y, h["id"], wt, pri,
                t, t + p["slack"], t + p["slack"] + p["grace"],
                p["base_reward"] * 1.15, p["perishable"], p["decay_rate"],
            ))
            oid += 1
    storms = [
        make_storm("S1", 420, 440, 2.0, -1.8, 78, [
            {"warn_tick": 65, "start_tick": 75, "end_tick": 120, "surge_radius": 114}
        ]),
        make_storm("S2", 580, 580, -1.9, 2.0, 74, [
            {"warn_tick": 140, "start_tick": 150, "end_tick": 195, "surge_radius": 112}
        ]),
    ]
    nfzs = [
        make_nfz("NFZ-1", 360, 500, 80, 55, 125),
        make_nfz("NFZ-2", 640, 500, 80, 135, 205),
    ]
    wind = make_wind([(0, 11, -6), (70, -12, 8), (140, 12, 9)])
    return base_scenario(
        "bm_53_deep_cluster_knapsack", "Deep Cluster Knapsack", "valley", 4053, 900, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="8-10 order synchronized bursts of 1.0-2.4kg parcels in 5 remote towns (rewards depth > 3).",
    )


def build_bm54() -> dict[str, Any]:
    rng = random.Random(4054)
    hubs = [
        make_hub("H1", "Omega NW", 140, 200, 1),
        make_hub("H2", "Omega NE", 860, 200, 1),
        make_hub("H3", "Omega SW", 180, 800, 2),
        make_hub("H4", "Omega SE", 840, 790, 1),
    ]
    orders = []
    for i in range(185):
        h = rng.choice(hubs)
        if rng.random() < 0.40:
            x, y = sample_order_pos(rng, h, 550, 800)
            slack_b = 18.0
        else:
            x, y = sample_order_pos(rng, h, 150, 380)
            slack_b = 0.0
        d = dist(h["x"], h["y"], x, y)
        u = rng.random()
        if u < 0.30:
            wt = rng.uniform(7.6, 15.2)
        elif u < 0.65:
            wt = rng.uniform(4.1, 7.4)
        else:
            wt = rng.uniform(1.2, 4.0)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.25, 0.35, 0.40])[0]
        p = standard_order_params(
            rng, pri, d, perish_prob=0.80, decay_range=(0.030, 0.050),
            allow_std_perish=True, slack_bonus=slack_b,
        )
        t = rng.randint(0, 198)
        orders.append(make_order(
            f"O{i+1:03d}", x, y, h["id"], round(wt, 1), pri,
            t, t + p["slack"], t + p["slack"] + p["grace"],
            p["base_reward"], p["perishable"], p["decay_rate"],
        ))
    recon_zones = [
        make_recon_zone("R1", 500, 160, 85, 20, 100),
        make_recon_zone("R2", 500, 840, 85, 95, 180),
    ]
    hidden_orders = []
    for i in range(10):
        x, y = sample_point_in_ring(rng, 500, 160, 10, 55)
        hidden_orders.append(make_hidden_order(
            f"HO{i+1:03d}", "R1", x, y, "H2", round(rng.uniform(1.5, 5.8), 1),
            "CRITICAL", 24, 50, round(rng.uniform(180, 230), 1), False, 0.0,
        ))
    for i in range(10):
        x, y = sample_point_in_ring(rng, 500, 840, 10, 55)
        hidden_orders.append(make_hidden_order(
            f"HO{i+11:03d}", "R2", x, y, "H1", round(rng.uniform(1.5, 5.8), 1),
            "CRITICAL", 24, 50, round(rng.uniform(180, 230), 1), True, 0.035,
        ))
    storms = [
        make_storm("S1", 380, 380, 2.4, -2.0, 70, [
            {"warn_tick": 12, "start_tick": 22, "end_tick": 38, "surge_radius": 84},
            {"warn_tick": 55, "start_tick": 65, "end_tick": 110, "surge_radius": 135},
        ]),
        make_storm("S2", 620, 620, -2.3, 2.1, 70, [
            {"warn_tick": 16, "start_tick": 26, "end_tick": 42, "surge_radius": 84},
            {"warn_tick": 100, "start_tick": 110, "end_tick": 155, "surge_radius": 138},
        ]),
        make_storm("S3", 500, 500, 1.8, -2.2, 70, [
            {"warn_tick": 18, "start_tick": 28, "end_tick": 44, "surge_radius": 82},
            {"warn_tick": 155, "start_tick": 165, "end_tick": 210, "surge_radius": 132},
        ]),
    ]
    nfzs = [
        make_nfz("NFZ-1", 500, 160, 88, 25, 85),
        make_nfz("NFZ-2", 460, 460, 84, 70, 130),
        make_nfz("NFZ-3", 540, 520, 84, 115, 175),
        make_nfz("NFZ-4", 500, 680, 84, 160, 215),
    ]
    blackouts = [
        make_blackout("BO-1", "H1", 45, 90),
        make_blackout("BO-2", "H3", 100, 145),
        make_blackout("BO-3", "H2", 155, 200),
    ]
    wind_entries = [
        (t, (1.0 if idx % 2 == 0 else -1.0) * rng.uniform(21, 24),
            (-1.0 if (idx // 2) % 2 == 0 else 1.0) * rng.uniform(14, 21))
        for idx, t in enumerate(range(0, 226, 25))
    ]
    return base_scenario(
        "bm_54_apocalypse_omega", "Apocalypse Omega", "archipelago", 4054, 850, 14,
        hubs, orders, make_wind(wind_entries), storms=storms, no_fly_zones=nfzs,
        hub_blackouts=blackouts, recon_zones=recon_zones, hidden_orders=hidden_orders,
        description="Final boss: 5 pads, 3 decoy-then-giant storms, 4 NFZs, 3 blackouts, 2 recon, +/-24 gusts.",
    )


# V2 Family 6 — Extreme Adversarial Edge-Case Torture Suite (bm_55..bm_60, edge_case)


def build_bm55() -> dict[str, Any]:
    rng = random.Random(4055)
    hubs = [
        make_hub("H1", "Hover NW", 180, 240, 2),
        make_hub("H2", "Hover NE", 820, 240, 2),
        make_hub("H3", "Hover S", 500, 800, 2),
    ]
    nfzs = [
        make_nfz("NFZ-1", 360, 460, 120, 224, 239),
        make_nfz("NFZ-2", 640, 460, 120, 224, 239),
        make_nfz("NFZ-3", 500, 560, 120, 224, 239),
    ]
    storms = [
        make_storm("S1", 380, 480, 1.5, -1.2, 80, [
            {"warn_tick": 208, "start_tick": 218, "end_tick": 239, "surge_radius": 130}
        ]),
        make_storm("S2", 620, 500, -1.5, 1.2, 80, [
            {"warn_tick": 208, "start_tick": 218, "end_tick": 239, "surge_radius": 130}
        ]),
    ]
    orders = []
    oid = 1
    for _ in range(120):
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 140, 400)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.40, 0.35, 0.25])[0]
        p = standard_order_params(rng, pri, dist(h["x"], h["y"], x, y), perish_prob=0.45)
        t = rng.randint(0, 195)
        orders.append(make_order(
            f"O{oid:03d}", x, y, h["id"], p["weight"], pri,
            t, t + p["slack"], t + p["slack"] + p["grace"],
            p["base_reward"], p["perishable"], p["decay_rate"],
        ))
        oid += 1
    for _ in range(45):
        z = rng.choice(nfzs)
        x, y = sample_point_in_ring(rng, z["x"], z["y"], 10, z["radius"] - 25)
        h = min(hubs, key=lambda hh: dist(hh["x"], hh["y"], x, y))
        t = rng.randint(205, 222)
        dl = rng.randint(230, 239)
        orders.append(make_order(
            f"O{oid:03d}", x, y, h["id"], round(rng.uniform(1.5, 6.5), 1), "CRITICAL",
            t, dl, 239, round(rng.uniform(180, 240), 1), False, 0.0,
        ))
        oid += 1
    wind = make_wind([(0, 10, -5), (90, -11, 7), (185, 9, 8)])
    return base_scenario(
        "bm_55_edge_endgame_nfz_hover_trap", "EDGE: Endgame NFZ Hover Trap", "urban_night", 4055, 950, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="3 huge r=120 NFZs slam shut at tick 224 over 45 late CRITICAL drops during final hover.",
    )


def build_bm56() -> dict[str, Any]:
    rng = random.Random(4056)
    hubs = [
        make_hub("H1", "Lock NW", 220, 280, 3),
        make_hub("H2", "Lock NE", 780, 280, 3),
        make_hub("H3", "Lock S", 500, 780, 2),
    ]
    nfzs = [
        make_nfz("NFZ-1", 220, 280, 100, 40, 105),
        make_nfz("NFZ-2", 780, 280, 100, 70, 135),
        make_nfz("NFZ-3", 500, 780, 100, 90, 155),
    ]
    orders = []
    oid = 1
    # 30 free dock-radius deliveries (15-24u from hub)
    for _ in range(30):
        h = rng.choice(hubs)
        x, y = sample_point_in_ring(rng, h["x"], h["y"], 15.0, 24.0)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.35, 0.35, 0.30])[0]
        p = standard_order_params(rng, pri, 20.0, perish_prob=0.40)
        t = rng.randint(35, 190)
        orders.append(make_order(
            f"O{oid:03d}", x, y, h["id"], p["weight"], pri,
            t, t + p["slack"], t + p["slack"] + p["grace"],
            p["base_reward"], p["perishable"], p["decay_rate"],
        ))
        oid += 1
    # 25 orders at r-14..r-4 inside hub-NFZ rims
    for _ in range(25):
        z, h = rng.choice(list(zip(nfzs, hubs)))
        x, y = sample_point_in_ring(rng, z["x"], z["y"], z["radius"] - 14.0, z["radius"] - 4.0)
        pri = rng.choices(["URGENT", "CRITICAL"], [0.45, 0.55])[0]
        p = standard_order_params(rng, pri, z["radius"], perish_prob=0.45)
        t = rng.randint(z["start_tick"], z["end_tick"] - 10)
        orders.append(make_order(
            f"O{oid:03d}", x, y, h["id"], p["weight"], pri,
            t, t + p["slack"], t + p["slack"] + p["grace"],
            p["base_reward"], p["perishable"], p["decay_rate"],
        ))
        oid += 1
    while len(orders) < 165:
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 150, 430)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.35, 0.35, 0.30])[0]
        p = standard_order_params(rng, pri, dist(h["x"], h["y"], x, y), perish_prob=0.50)
        t = rng.randint(0, 200)
        orders.append(make_order(
            f"O{oid:03d}", x, y, h["id"], p["weight"], pri,
            t, t + p["slack"], t + p["slack"] + p["grace"],
            p["base_reward"], p["perishable"], p["decay_rate"],
        ))
        oid += 1
    storms = [
        make_storm("S1", 500, 500, 2.0, -1.8, 80, [
            {"warn_tick": 80, "start_tick": 90, "end_tick": 130, "surge_radius": 115}
        ])
    ]
    wind = make_wind([(0, 11, -6), (75, -12, 8), (150, 10, 9)])
    return base_scenario(
        "bm_56_edge_all_hubs_nfz_lockdown", "EDGE: All-Hubs NFZ Lockdown", "urban_night", 4056, 1000, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="ALL 3 hubs engulfed by NFZs simultaneously (ticks 90-105), plus dock-radius freebies.",
    )


def build_bm57() -> dict[str, Any]:
    rng = random.Random(4057)
    hubs = [
        make_hub("H1", "Zero NW", 200, 260, 2),
        make_hub("H2", "Zero NE", 800, 260, 2),
        make_hub("H3", "Zero S", 500, 780, 2),
    ]
    orders = []
    for i in range(175):
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 140, 420)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.35, 0.35, 0.30])[0]
        p = standard_order_params(rng, pri, dist(h["x"], h["y"], x, y), perish_prob=0.58)
        t = rng.randint(0, 200)
        orders.append(make_order(
            f"O{i+1:03d}", x, y, h["id"], p["weight"], pri,
            t, t + p["slack"], t + p["slack"] + p["grace"],
            p["base_reward"], p["perishable"], p["decay_rate"],
        ))
    storms = [
        make_storm("S1", 440, 440, 2.5, -2.0, 76, [
            {"warn_tick": 30, "start_tick": 30, "end_tick": 75, "surge_radius": 130},
            {"warn_tick": 120, "start_tick": 120, "end_tick": 165, "surge_radius": 132},
        ]),
        make_storm("S2", 600, 600, -2.4, 2.1, 76, [
            {"warn_tick": 75, "start_tick": 75, "end_tick": 120, "surge_radius": 128},
            {"warn_tick": 170, "start_tick": 170, "end_tick": 215, "surge_radius": 130},
        ]),
    ]
    nfzs = [
        make_nfz("NFZ-1", 480, 480, 95, 60, 120, warn_tick=60),
        make_nfz("NFZ-2", 540, 520, 95, 135, 195, warn_tick=135),
    ]
    blackouts = [
        make_blackout("BO-1", "H1", 80, 125, warn_tick=80),
        make_blackout("BO-2", "H2", 145, 190, warn_tick=145),
    ]
    wind_entries = [
        (t, (1.0 if (t // 5) % 2 == 0 else -1.0) * rng.uniform(18, 26),
            (-1.0 if (t // 10) % 2 == 0 else 1.0) * rng.uniform(16, 26))
        for t in range(0, 236, 5)
    ]
    return base_scenario(
        "bm_57_edge_zero_warn_chaos", "EDGE: Zero-Warn Chaos", "coastal_gale", 4057, 950, 14,
        hubs, orders, make_wind(wind_entries), storms=storms, no_fly_zones=nfzs, hub_blackouts=blackouts,
        description="Zero-tick warnings on every surge/NFZ/blackout plus +/-26 wind reversals every 5 ticks.",
    )


def build_bm58() -> dict[str, Any]:
    rng = random.Random(4058)
    hubs = [
        make_hub("H1", "Prec NW", 160, 240, 2),
        make_hub("H2", "Prec NE", 840, 240, 2),
        make_hub("H3", "Prec S", 500, 820, 2),
    ]
    exact_wts = [1.3, 1.4, 2.0, 2.5, 3.7, 3.8, 4.0, 5.3, 5.4, 7.5, 8.0, 16.0]
    orders = []
    for i in range(165):
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 420, 620)
        wt = rng.choice(exact_wts)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.35, 0.35, 0.30])[0]
        p = standard_order_params(rng, pri, dist(h["x"], h["y"], x, y), perish_prob=0.45, slack_bonus=10.0)
        t = rng.randint(0, 192)
        orders.append(make_order(
            f"O{i+1:03d}", x, y, h["id"], wt, pri,
            t, t + p["slack"], t + p["slack"] + p["grace"],
            p["base_reward"], p["perishable"], p["decay_rate"],
        ))
    storms = [
        make_storm("S1", 500, 490, 2.0, -1.8, 80, [
            {"warn_tick": 70, "start_tick": 80, "end_tick": 125, "surge_radius": 116}
        ])
    ]
    nfzs = [make_nfz("NFZ-1", 500, 460, 82, 110, 170)]
    wind = make_wind([(0, 11, -7), (70, -12, 8), (145, 11, 8)])
    return base_scenario(
        "bm_58_edge_float_precision_and_zero_bat", "EDGE: Float Precision & Zero Battery", "mountain_frontier", 4058, 900, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="Exact payload-boundary weights (up to 16.0kg) and edge-of-range 420-620u distances.",
    )


def build_bm59() -> dict[str, Any]:
    rng = random.Random(4059)
    hubs = [
        make_hub("H1", "Drought NW", 220, 260, 2),
        make_hub("H2", "Drought NE", 780, 260, 2),
        make_hub("H3", "Drought S", 500, 780, 2),
    ]
    orders = []
    oid = 1
    # ZERO orders ticks 0..35! 90 zero-grace (deadline == expire) razor-short orders ticks 36..195
    for _ in range(90):
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 140, 380)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.35, 0.35, 0.30])[0]
        t = rng.randint(36, 195)
        dl = min(239, t + rng.randint(8, 14))
        orders.append(make_order(
            f"O{oid:03d}", x, y, h["id"], round(rng.uniform(1.2, 8.5), 1), pri,
            t, dl, dl, round(rng.uniform(110, 185), 1), False, 0.0,
        ))
        oid += 1
    for _ in range(40):
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 140, 420)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.40, 0.35, 0.25])[0]
        p = standard_order_params(rng, pri, dist(h["x"], h["y"], x, y), perish_prob=0.40)
        t = rng.randint(40, 200)
        orders.append(make_order(
            f"O{oid:03d}", x, y, h["id"], p["weight"], pri,
            t, t + p["slack"], t + p["slack"] + p["grace"],
            p["base_reward"], p["perishable"], p["decay_rate"],
        ))
        oid += 1
    for _ in range(40):
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 150, 430)
        t = rng.randint(218, 233)
        orders.append(make_order(
            f"O{oid:03d}", x, y, h["id"], round(rng.uniform(1.2, 7.5), 1), "CRITICAL",
            t, 239, 239, round(rng.uniform(150, 210), 1), False, 0.0,
        ))
        oid += 1
    storms = [
        make_storm("S1", 500, 480, 2.1, -1.7, 78, [
            {"warn_tick": 80, "start_tick": 90, "end_tick": 135, "surge_radius": 114}
        ])
    ]
    nfzs = [make_nfz("NFZ-1", 500, 460, 80, 115, 175)]
    wind = make_wind([(0, 10, -5), (80, -12, 7), (160, 11, 8)])
    return base_scenario(
        "bm_59_edge_simultaneous_expiries_and_lulls", "EDGE: Simultaneous Expiries & Lulls", "valley", 4059, 900, 14,
        hubs, orders, wind, storms=storms, no_fly_zones=nfzs,
        description="36-tick opening drought, 90 zero-grace 8-14 tick orders, and 40 tick-239 endgame bursts.",
    )


def build_bm60() -> dict[str, Any]:
    rng = random.Random(4060)
    hubs = [
        make_hub("H1", "Nuke NW", 170, 190, 2),
        make_hub("H2", "Nuke NE", 830, 190, 2),
        make_hub("H3", "Nuke SW", 170, 810, 2),
        make_hub("H4", "Nuke SE", 830, 810, 2),
        make_hub("H5", "Nuke Core", 500, 500, 1),
    ]
    orders = []
    oid = 1
    # 120 visible orders spawning ticks 0..10 with long expiry so 100+ are concurrently AVAILABLE!
    for _ in range(120):
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 140, 450)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.35, 0.35, 0.30])[0]
        p = standard_order_params(rng, pri, dist(h["x"], h["y"], x, y), perish_prob=0.50)
        t = rng.randint(0, 10)
        ex = rng.randint(115, 160)
        dl = min(ex - 20, t + max(35, p["slack"]))
        orders.append(make_order(
            f"O{oid:03d}", x, y, h["id"], p["weight"], pri,
            t, dl, ex, p["base_reward"], p["perishable"], p["decay_rate"],
        ))
        oid += 1
    for _ in range(65):
        h = rng.choice(hubs)
        x, y = sample_order_pos(rng, h, 140, 450)
        pri = rng.choices(["STANDARD", "URGENT", "CRITICAL"], [0.35, 0.35, 0.30])[0]
        p = standard_order_params(rng, pri, dist(h["x"], h["y"], x, y), perish_prob=0.55)
        t = rng.randint(60, 195)
        orders.append(make_order(
            f"O{oid:03d}", x, y, h["id"], p["weight"], pri,
            t, t + p["slack"], t + p["slack"] + p["grace"],
            p["base_reward"], p["perishable"], p["decay_rate"],
        ))
        oid += 1
    recon_zones = [
        make_recon_zone("R1", 500, 130, 85, 15, 160),
        make_recon_zone("R2", 130, 500, 85, 25, 170),
        make_recon_zone("R3", 870, 500, 85, 35, 180),
        make_recon_zone("R4", 500, 870, 85, 45, 190),
    ]
    hidden_orders = []
    hidx = 1
    for rz, hid in [(recon_zones[0], "H2"), (recon_zones[1], "H1"), (recon_zones[2], "H4"), (recon_zones[3], "H3")]:
        for _ in range(5):
            x, y = sample_point_in_ring(rng, rz["x"], rz["y"], 10, 55)
            hidden_orders.append(make_hidden_order(
                f"HO{hidx:03d}", rz["id"], x, y, hid, round(rng.uniform(1.5, 5.8), 1),
                "CRITICAL", 30, 58, round(rng.uniform(175, 225), 1), True, 0.025,
            ))
            hidx += 1
    storms = [
        make_storm("S1", 320, 320, 2.3, -1.9, 76, [
            {"warn_tick": 20, "start_tick": 30, "end_tick": 70, "surge_radius": 114},
            {"warn_tick": 115, "start_tick": 125, "end_tick": 165, "surge_radius": 116},
        ]),
        make_storm("S2", 680, 320, -2.2, 2.1, 74, [
            {"warn_tick": 45, "start_tick": 55, "end_tick": 95, "surge_radius": 114},
            {"warn_tick": 140, "start_tick": 150, "end_tick": 190, "surge_radius": 116},
        ]),
        make_storm("S3", 320, 680, 2.1, -2.0, 74, [
            {"warn_tick": 70, "start_tick": 80, "end_tick": 120, "surge_radius": 112},
            {"warn_tick": 160, "start_tick": 170, "end_tick": 210, "surge_radius": 114},
        ]),
        make_storm("S4", 680, 680, -2.0, -1.9, 74, [
            {"warn_tick": 90, "start_tick": 100, "end_tick": 140, "surge_radius": 112},
            {"warn_tick": 180, "start_tick": 190, "end_tick": 225, "surge_radius": 114},
        ]),
    ]
    nfzs = [
        make_nfz("NFZ-1", 360, 360, 86, 15, 95),
        make_nfz("NFZ-2", 640, 360, 86, 45, 125),
        make_nfz("NFZ-3", 640, 640, 86, 75, 155),
        make_nfz("NFZ-4", 360, 640, 86, 105, 185),
        make_nfz("NFZ-5", 500, 340, 86, 135, 215),
        make_nfz("NFZ-6", 500, 660, 86, 165, 235),
    ]
    blackouts = [
        make_blackout("BO-1", "H5", 35, 80),
        make_blackout("BO-2", "H1", 85, 130),
        make_blackout("BO-3", "H2", 135, 180),
        make_blackout("BO-4", "H4", 180, 220),
    ]
    wind_entries = [
        (t, (1.0 if (t // 20) % 2 == 0 else -1.0) * rng.uniform(12, 18),
            (-1.0 if (t // 40) % 2 == 0 else 1.0) * rng.uniform(10, 16))
        for t in range(0, 221, 20)
    ]
    return base_scenario(
        "bm_60_edge_thermonuclear_cpu_wall", "EDGE: Thermonuclear CPU Wall", "urban_night", 4060, 1500, 14,
        hubs, orders, make_wind(wind_entries), storms=storms, no_fly_zones=nfzs,
        hub_blackouts=blackouts, recon_zones=recon_zones, hidden_orders=hidden_orders,
        description="14 drones, 5 hubs, 4 surging storms, 6 NFZs, 4 blackouts, 4 recon zones, 120 concurrent opening orders.",
    )


SCENARIO_BUILDERS: list[tuple[str, str, str, Any]] = [
    ("v1", "weather_hazard", "realistic", build_bm01),
    ("v1", "weather_hazard", "realistic", build_bm02),
    ("v1", "weather_hazard", "realistic", build_bm03),
    ("v1", "weather_hazard", "realistic", build_bm04),
    ("v1", "weather_hazard", "realistic", build_bm05),
    ("v1", "infra_blackout", "realistic", build_bm06),
    ("v1", "infra_blackout", "realistic", build_bm07),
    ("v1", "infra_blackout", "realistic", build_bm08),
    ("v1", "infra_blackout", "realistic", build_bm09),
    ("v1", "infra_blackout", "realistic", build_bm10),
    ("v1", "frontier_relay", "realistic", build_bm11),
    ("v1", "frontier_relay", "realistic", build_bm12),
    ("v1", "frontier_relay", "realistic", build_bm13),
    ("v1", "frontier_relay", "realistic", build_bm14),
    ("v1", "frontier_relay", "realistic", build_bm15),
    ("v1", "fleet_weight", "realistic", build_bm16),
    ("v1", "fleet_weight", "realistic", build_bm17),
    ("v1", "fleet_weight", "realistic", build_bm18),
    ("v1", "fleet_weight", "realistic", build_bm19),
    ("v1", "fleet_weight", "realistic", build_bm20),
    ("v1", "cold_bait_waves", "realistic", build_bm21),
    ("v1", "cold_bait_waves", "realistic", build_bm22),
    ("v1", "cold_bait_waves", "realistic", build_bm23),
    ("v1", "cold_bait_waves", "realistic", build_bm24),
    ("v1", "recon_compound", "realistic", build_bm25),
    ("v1", "recon_compound", "realistic", build_bm26),
    ("v1", "edge_case", "edge_case", build_bm27),
    ("v1", "edge_case", "edge_case", build_bm28),
    ("v1", "edge_case", "edge_case", build_bm29),
    ("v1", "edge_case", "edge_case", build_bm30),
    ("v2", "v2_labyrinth", "realistic", build_bm31),
    ("v2", "v2_labyrinth", "realistic", build_bm32),
    ("v2", "v2_labyrinth", "realistic", build_bm33),
    ("v2", "v2_labyrinth", "realistic", build_bm34),
    ("v2", "v2_labyrinth", "realistic", build_bm35),
    ("v2", "v2_relay_refuel", "realistic", build_bm36),
    ("v2", "v2_relay_refuel", "realistic", build_bm37),
    ("v2", "v2_relay_refuel", "realistic", build_bm38),
    ("v2", "v2_relay_refuel", "realistic", build_bm39),
    ("v2", "v2_relay_refuel", "realistic", build_bm40),
    ("v2", "v2_infra_apocalypse", "realistic", build_bm41),
    ("v2", "v2_infra_apocalypse", "realistic", build_bm42),
    ("v2", "v2_infra_apocalypse", "realistic", build_bm43),
    ("v2", "v2_infra_apocalypse", "realistic", build_bm44),
    ("v2", "v2_infra_apocalypse", "realistic", build_bm45),
    ("v2", "v2_economic_distortion", "realistic", build_bm46),
    ("v2", "v2_economic_distortion", "realistic", build_bm47),
    ("v2", "v2_economic_distortion", "realistic", build_bm48),
    ("v2", "v2_economic_distortion", "realistic", build_bm49),
    ("v2", "v2_economic_distortion", "realistic", build_bm50),
    ("v2", "v2_recon_boss", "realistic", build_bm51),
    ("v2", "v2_recon_boss", "realistic", build_bm52),
    ("v2", "v2_recon_boss", "realistic", build_bm53),
    ("v2", "v2_recon_boss", "realistic", build_bm54),
    ("v2", "v2_edge_torture", "edge_case", build_bm55),
    ("v2", "v2_edge_torture", "edge_case", build_bm56),
    ("v2", "v2_edge_torture", "edge_case", build_bm57),
    ("v2", "v2_edge_torture", "edge_case", build_bm58),
    ("v2", "v2_edge_torture", "edge_case", build_bm59),
    ("v2", "v2_edge_torture", "edge_case", build_bm60),
]


def validate_scenario(sc: dict[str, Any], tier: str) -> dict[str, Any]:
    """Validate schema, engine execution over 240 ticks, and compute manifest stats."""
    assert sc["biome"] in VALID_BIOMES, f"{sc['id']}: invalid biome {sc['biome']}"
    assert sc["max_ticks"] == MAX_TICKS, f"{sc['id']}: max_ticks != {MAX_TICKS}"
    hub_ids = {h["id"] for h in sc["hubs"]}
    hub_map = {h["id"]: h for h in sc["hubs"]}
    rz_ids = {z["id"] for z in sc["recon_zones"]}
    assert len(hub_ids) >= 2, f"{sc['id']}: need >= 2 hubs"

    for h in sc["hubs"]:
        assert 25.0 <= h["x"] <= 975.0 and 25.0 <= h["y"] <= 975.0, f"{sc['id']}: hub {h['id']} OOB"
        assert h["charge_pads"] >= 1, f"{sc['id']}: hub {h['id']} pads < 1"

    ws = sc["wind_schedule"]
    assert ws and ws[0]["tick"] == 0, f"{sc['id']}: wind_schedule must start at tick 0"
    assert [w["tick"] for w in ws] == sorted(w["tick"] for w in ws), f"{sc['id']}: wind unsorted"

    for s in sc["storms"]:
        for sg in s["surges"]:
            assert sg["warn_tick"] <= sg["start_tick"] <= sg["end_tick"], f"{sc['id']}: bad surge {s['id']}"
            if tier == "realistic":
                assert sg["start_tick"] - sg["warn_tick"] == 10, f"{sc['id']}: surge warn lead != 10"

    for z in sc["no_fly_zones"]:
        assert z["warn_tick"] <= z["start_tick"] <= z["end_tick"], f"{sc['id']}: bad nfz {z['id']}"
        if tier == "realistic":
            assert z["start_tick"] - z["warn_tick"] == 15, f"{sc['id']}: nfz warn lead != 15"

    for b in sc["hub_blackouts"]:
        assert b["hub_id"] in hub_ids, f"{sc['id']}: blackout unknown hub {b['hub_id']}"
        assert b["warn_tick"] <= b["start_tick"] <= b["end_tick"], f"{sc['id']}: bad blackout {b['id']}"
        if tier == "realistic":
            assert b["start_tick"] - b["warn_tick"] == 15, f"{sc['id']}: blackout warn lead != 15"

    all_ord = sc["orders"] + sc["hidden_orders"]
    if tier == "realistic":
        assert 145 <= len(all_ord) <= 205, f"{sc['id']}: total_orders={len(all_ord)} not in [145, 205]"

    seen_oids = set()
    dists = []
    total_weighted = 0.0
    for o in sc["orders"]:
        assert o["id"] not in seen_oids, f"{sc['id']}: duplicate order id {o['id']}"
        seen_oids.add(o["id"])
        assert 25.0 <= o["x"] <= 975.0 and 25.0 <= o["y"] <= 975.0, f"{sc['id']}: order {o['id']} OOB"
        assert 0.0 < o["weight"] <= 16.0, f"{sc['id']}: order {o['id']} weight={o['weight']}"
        assert o["hub_id"] in hub_ids and o["origin_hub_id"] in hub_ids, f"{sc['id']}: bad hub {o['id']}"
        assert o["spawn_tick"] < o["deadline_tick"] <= o["expire_tick"], f"{sc['id']}: bad ticks {o['id']}"
        h = hub_map[o["origin_hub_id"]]
        dists.append(dist(h["x"], h["y"], o["x"], o["y"]))
        total_weighted += o["base_reward"] * PRIORITY_WEIGHTS[o["priority"]]

    for ho in sc["hidden_orders"]:
        assert ho["id"] not in seen_oids, f"{sc['id']}: duplicate hidden id {ho['id']}"
        seen_oids.add(ho["id"])
        assert ho["recon_zone_id"] in rz_ids, f"{sc['id']}: unknown rz {ho['recon_zone_id']}"
        assert 25.0 <= ho["x"] <= 975.0 and 25.0 <= ho["y"] <= 975.0, f"{sc['id']}: hidden {ho['id']} OOB"
        assert 0.0 < ho["weight"] <= 16.0, f"{sc['id']}: hidden {ho['id']} weight={ho['weight']}"
        assert ho["hub_id"] in hub_ids and ho["origin_hub_id"] in hub_ids, f"{sc['id']}: bad hub {ho['id']}"
        h = hub_map[ho["origin_hub_id"]]
        dists.append(dist(h["x"], h["y"], ho["x"], ho["y"]))
        total_weighted += ho["base_reward"] * PRIORITY_WEIGHTS[ho["priority"]]

    assert total_weighted > 0.0, f"{sc['id']}: total_possible_weighted <= 0"

    # Engine dry-run validation
    eng = SimulationEngine(sc, record_replay=False)
    _, draft_errs = validate_fleet_draft(
        sc["default_fleet"], eng.fleet_budget, eng.max_fleet_size, hub_ids
    )
    assert not draft_errs, f"{sc['id']}: default_fleet invalid: {draft_errs}"
    for _ in range(eng.max_ticks):
        errs = eng.step([])
        assert not errs, f"{sc['id']}: engine step errors: {errs}"

    n_heavy = sum(1 for o in all_ord if o["weight"] > 7.5)
    n_perish = sum(1 for o in all_ord if o.get("perishable"))
    return {
        "total_orders": len(all_ord),
        "visible_orders": len(sc["orders"]),
        "hidden_orders": len(sc["hidden_orders"]),
        "total_possible_weighted": round(total_weighted, 1),
        "pct_heavy": round(100.0 * n_heavy / len(all_ord), 1),
        "pct_perishable": round(100.0 * n_perish / len(all_ord), 1),
        "median_dist": round(statistics.median(dists), 1),
        "max_dist": round(max(dists), 1),
        "total_pads": sum(h["charge_pads"] for h in sc["hubs"]),
        "num_hubs": len(sc["hubs"]),
        "num_storms": len(sc["storms"]),
        "num_surges": sum(len(s["surges"]) for s in sc["storms"]),
        "num_nfzs": len(sc["no_fly_zones"]),
        "num_blackouts": len(sc["hub_blackouts"]),
        "num_recon_zones": len(sc["recon_zones"]),
        "fleet_budget": sc["fleet_budget"],
        "max_fleet_size": sc["max_fleet_size"],
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for old in OUT_DIR.glob("bm_*.json"):
        old.unlink()

    manifest = []
    for idx, (pack, family, tier, builder) in enumerate(SCENARIO_BUILDERS, start=1):
        sc = builder()
        stats = validate_scenario(sc, tier)
        filename = f"{sc['id']}.json"
        (OUT_DIR / filename).write_text(json.dumps(sc, indent=2) + "\n", encoding="utf-8")
        entry = {
            "index": idx,
            "pack": pack,
            "id": sc["id"],
            "file": filename,
            "name": sc["name"],
            "family": family,
            "tier": tier,
            "biome": sc["biome"],
            "description": sc["description"],
            **stats,
        }
        manifest.append(entry)
        tag = "REAL" if tier == "realistic" else "EDGE"
        print(
            f"[{idx:02d}] {pack.upper()} {tag} {sc['id']:38} ord={stats['total_orders']:3d} "
            f"(h={stats['hidden_orders']:2d}) T={stats['total_possible_weighted']:8.0f} "
            f"hvy={stats['pct_heavy']:4.1f}% per={stats['pct_perishable']:4.1f}% "
            f"dmed={stats['median_dist']:5.0f} dmax={stats['max_dist']:5.0f} "
            f"pads={stats['total_pads']:2d} bgt={stats['fleet_budget']:4d} cap={stats['max_fleet_size']:2d}"
        )

    (OUT_DIR / "MANIFEST.json").write_text(
        json.dumps({"count": len(manifest), "scenarios": manifest}, indent=2) + "\n",
        encoding="utf-8",
    )
    n_real = sum(1 for m in manifest if m["tier"] == "realistic")
    n_edge = sum(1 for m in manifest if m["tier"] == "edge_case")
    print(f"\nWrote {len(manifest)} validated scenarios ({n_real} realistic, {n_edge} edge_case) to {OUT_DIR}/")


if __name__ == "__main__":
    main()
