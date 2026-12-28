"""Validate the 20 test maps in the real engine and benchmark a controller on them.

python3 tests/hidden_maps/check_maps.py [--bot bot.py] [--map hidden_007] [--write]
"""
from __future__ import annotations

import argparse
import collections
import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT))

import run  # noqa: E402
from skyfleet.engine import SimulationEngine  # noqa: E402
from skyfleet.helpers import DRONE_SPECS  # noqa: E402
from skyfleet.validator import validate_fleet_draft  # noqa: E402

LISTS = ("hubs", "default_fleet", "storms", "wind_schedule", "no_fly_zones", "hub_blackouts",
         "recon_zones", "orders", "hidden_orders")
CLASSES = ("SCOUT", "RUNNER", "HEAVY")


def dist(a, b):
    return math.hypot(a["x"] - b["x"], a["y"] - b["y"])


# ---------- flying one drone in the real engine ----------
def engine_with(scn, orders, fleet, hidden=()):
    """The map's hubs, weather, zones and blackouts with only the given orders and drones."""
    return SimulationEngine({**scn, "orders": list(orders), "hidden_orders": list(hidden)},
                            record_replay=False, fleet_draft=fleet)


def fly(eng, drone, x, y, radius, until=240):
    """MOVE to (x, y), correcting for wind. True when within radius."""
    while math.hypot(drone["x"] - x, drone["y"] - y) > radius:
        if drone["crashed"] or eng.tick >= min(until, 240):
            return False
        eng.step([{"type": "MOVE", "drone_id": drone["id"],
                   "x": min(1000.0, max(0.0, x - 0.35 * eng.wind["vx"])),
                   "y": min(1000.0, max(0.0, y - 0.35 * eng.wind["vy"]))}])
    return not drone["crashed"]


def wait(eng, tick):
    while eng.tick < tick:
        eng.step([])


def attempt(scn, order, cls, delay, stop, back):
    """One drone, one plan. stop is None, a hub (recharge there) or a waypoint."""
    eng = engine_with(scn, [order], [{"drone_class": cls, "home_hub": order["origin_hub_id"]}])
    d, spec = eng.drones[0], DRONE_SPECS[cls]
    wait(eng, order["spawn_tick"] + delay)
    eng.step([{"type": "LOAD", "drone_id": d["id"], "hub_id": order["origin_hub_id"], "order_ids": [order["id"]]}])
    if stop:
        if not fly(eng, d, stop["x"], stop["y"], 20.0, order["deadline_tick"]):
            return None
        if "charge_pads" in stop:
            per_unit = (spec["base_drain"] + 0.12 * order["weight"]) / spec["max_speed"] + 0.035
            need = min(spec["max_battery"], 1.2 * per_unit * (dist(stop, order) + dist(order, back)) + 8)
            while d["battery"] < need - 1e-6 and eng.tick < min(240, order["deadline_tick"]):
                eng.step([{"type": "CHARGE", "drone_id": d["id"], "hub_id": stop["id"]}])
    if not fly(eng, d, order["x"], order["y"], 18.0, order["deadline_tick"] + 1):
        return None
    eng.step([{"type": "DELIVER", "drone_id": d["id"], "order_id": order["id"]}])
    done = eng._all_orders[0]
    if done["status"] != "DELIVERED" or done["delivered_tick"] > order["deadline_tick"]:
        return None
    if eng.tick < 240 and not fly(eng, d, back["x"], back["y"], 24.0) and d["crashed"]:
        return None
    return None if eng.nfz_violations else done


def prove(scn, order):
    """Find a plan that delivers the order on time, without a crash or NFZ violation, in the real engine.

    Returns (kind, class, delivered order) with kind direct / detour / recharge, or None.
    """
    hubs = {h["id"]: h for h in scn["hubs"]}
    origin = hubs[order["origin_hub_id"]]
    length = dist(origin, order)
    slack = order["deadline_tick"] - order["spawn_tick"]
    able = [c for c in CLASSES if DRONE_SPECS[c]["max_payload"] >= order["weight"]
            and length / (DRONE_SPECS[c]["max_speed"] + 7) < slack]
    backs = sorted(scn["hubs"], key=lambda h: dist(h, order))[:2]
    ux, uy = (order["x"] - origin["x"]) / length, (order["y"] - origin["y"]) / length
    mx, my = (order["x"] + origin["x"]) / 2, (order["y"] + origin["y"]) / 2
    sides = [{"x": min(990, max(10, mx - uy * s)), "y": min(990, max(10, my + ux * s))} for s in (130, -130, 220, -220)]
    stops = [h for h in scn["hubs"] if h is not origin and dist(origin, h) + dist(h, order) < 1.35 * length]
    for kind, options in (("direct", [None]), ("detour", sides), ("recharge", stops)):
        for delay in (0, 5):
            for stop in options:
                for cls in able:
                    for back in backs:
                        done = attempt(scn, order, cls, delay, stop, back)
                        if done:
                            return kind, cls, done
    return None


def as_scanned(hidden, tick):
    """A hidden order as the engine would release it when its zone is scanned at this tick."""
    o = {k: v for k, v in hidden.items() if k not in ("recon_zone_id", "rel_deadline", "rel_expire")}
    return {**o, "spawn_tick": tick, "deadline_tick": tick + hidden["rel_deadline"],
            "expire_tick": tick + hidden["rel_expire"]}


def prove_hidden(scn, hidden):
    """The hidden order must be deliverable on time after an early, a middle and a late scan."""
    z = next(z for z in scn["recon_zones"] if z["id"] == hidden["recon_zone_id"])
    a, b = z["active_tick"], z["expire_tick"]
    return all(prove(scn, as_scanned(hidden, int(a + f * (b - a)))) for f in (0.15, 0.5, 0.85))


def relays(scn):
    """(order, hub) pairs where a middle hub is nearly on the way and shortens the last leg a lot."""
    hubs = {h["id"]: h for h in scn["hubs"]}
    out = []
    for o in scn["orders"]:
        a = hubs[o["origin_hub_id"]]
        full = dist(a, o)
        near = [h for h in scn["hubs"] if h is not a and dist(h, o) < 0.6 * full
                and dist(a, h) + dist(h, o) < 1.2 * full]
        if near:
            out.append((o, min(near, key=lambda h: dist(h, o))))
    return out


# ---------- static checks ----------
def schema_errors(scn):
    """Same fields and types as the official maps, valid references, coordinates and timings."""
    err = []
    official = [json.loads(p.read_text(encoding="utf-8-sig")) for p in run._list_all_scenarios()]

    def shape(row):
        return {k: "num" if type(v) in (int, float) else type(v).__name__ for k, v in row.items()}

    if shape(scn) != shape(official[0]):
        err.append("top-level fields differ from the official maps")
        return err
    for key in LISTS:
        want = shape(next(m[key][0] for m in official if m[key]))
        err += [f"{key}[{i}] fields differ from the official maps" for i, r in enumerate(scn[key]) if shape(r) != want]
    if err:
        return err

    hubs = {h["id"] for h in scn["hubs"]}
    zones = {z["id"] for z in scn["recon_zones"]}
    ids = [r["id"] for k in ("hubs", "storms", "no_fly_zones", "hub_blackouts", "recon_zones", "orders", "hidden_orders")
           for r in scn[k]]
    err += [f"duplicate id {i}" for i, n in collections.Counter(ids).items() if n > 1]
    for k in ("hubs", "storms", "no_fly_zones", "recon_zones", "orders", "hidden_orders"):
        err += [f"{r['id']} outside the map" for r in scn[k] if not (0 <= r["x"] <= 1000 and 0 <= r["y"] <= 1000)]
    orders = scn["orders"] + scn["hidden_orders"]
    if scn["max_ticks"] != 240 or not 145 <= len(orders) <= 205:
        err.append(f"{scn['max_ticks']} ticks, {len(orders)} orders; expected 240 and 145-205")
    for o in orders:
        if o["origin_hub_id"] not in hubs or o["hub_id"] != o["origin_hub_id"]:
            err.append(f"{o['id']} bad hub")
        if not 0 < o["weight"] <= 16 or o["base_reward"] <= 0 or o["priority"] not in ("STANDARD", "URGENT", "CRITICAL"):
            err.append(f"{o['id']} bad weight, reward or priority")
        if o["perishable"] != (o["decay_rate"] > 0) or not 0 <= o["decay_rate"] <= 0.035:
            err.append(f"{o['id']} bad decay rate")
    err += [f"{o['id']} bad times" for o in scn["orders"]
            if not 0 <= o["spawn_tick"] < o["deadline_tick"] < o["expire_tick"] or o["spawn_tick"] >= 240]
    err += [f"{o['id']} bad times or zone" for o in scn["hidden_orders"]
            if not 0 < o["rel_deadline"] < o["rel_expire"] or o["recon_zone_id"] not in zones]
    err += [f"{z['id']} is an empty zone" for z in scn["recon_zones"]
            if z["id"] not in {o["recon_zone_id"] for o in scn["hidden_orders"]}]
    err += [f"{z['id']} bad window" for z in scn["recon_zones"] if not 0 <= z["active_tick"] < z["expire_tick"] < 240]
    timed = [(b, 15) for b in scn["no_fly_zones"] + scn["hub_blackouts"]]
    timed += [({**g, "id": s["id"]}, 10) for s in scn["storms"] for g in s["surges"]]
    err += [f"{b['id']} bad timing" for b, lead in timed
            if b["warn_tick"] != b["start_tick"] - lead or not 0 <= b["warn_tick"] < b["start_tick"] < b["end_tick"] < 240]
    err += [f"{s['id']} bad radius" for s in scn["storms"]
            if s["radius"] <= 0 or any(g["surge_radius"] <= s["radius"] for g in s["surges"])]
    err += [f"{b['id']} unknown hub" for b in scn["hub_blackouts"] if b["hub_id"] not in hubs]
    err += [f"{z['id']} covers hub {h['id']}" for z in scn["no_fly_zones"] for h in scn["hubs"]
            if dist(z, h) <= z["radius"] + 25]
    if any(h["charge_pads"] < 1 for h in scn["hubs"]):
        err.append("a hub has no charging pad")
    ticks = [w["tick"] for w in scn["wind_schedule"]]
    if ticks[0] != 0 or ticks != sorted(set(ticks)):
        err.append("wind schedule must start at 0 and increase")
    if any(sum(b["start_tick"] <= t <= b["end_tick"] for b in scn["hub_blackouts"]) >= len(hubs) for t in range(240)):
        err.append("every hub is dark at the same time")
    err += validate_fleet_draft(scn["default_fleet"], scn["fleet_budget"], scn["max_fleet_size"], hubs)[1]
    return err


# ---------- engine mechanics, each on this map ----------
def test_idle_game(scn):
    """Loads, spawns every order on its tick, expires them, ends at tick 240 and stays there."""
    eng = SimulationEngine(scn, record_replay=True)
    seen = {}
    for t in range(240):
        for o in eng.get_observation()["orders"]:
            seen.setdefault(o["id"], t)
        eng.step([])
    assert seen == {o["id"]: o["spawn_tick"] for o in scn["orders"]}, "orders did not spawn on their tick"
    for o in eng._all_orders:
        want = "HIDDEN" if o["recon_zone_id"] else "EXPIRED" if o["expire_tick"] < 240 else "AVAILABLE"
        assert o["status"] == want, f"{o['id']} is {o['status']}, expected {want}"
    assert eng.step([]) == [] and eng.tick == 240 and len(eng.frames) == 240
    assert eng.get_score()["total_score"] == 0.0
    json.dumps(eng.get_replay_data())


def test_pads(scn):
    """One drone more than pads: one must wait."""
    hub = min(scn["hubs"], key=lambda h: h["charge_pads"])
    n = hub["charge_pads"]
    eng = engine_with(scn, [], [{"drone_class": "SCOUT", "home_hub": hub["id"]}] * (n + 1))
    for sign in (1, 1, 1, -1, -1, -1, -1, -1):  # out for three ticks, then home
        x, y = (500.0, 500.0) if sign > 0 else (hub["x"], hub["y"])
        eng.step([{"type": "MOVE", "drone_id": d["id"], "x": x, "y": y} for d in eng.drones])
    before = {d["id"]: d["battery"] for d in eng.drones}
    eng.step([{"type": "CHARGE", "drone_id": d["id"], "hub_id": hub["id"]} for d in eng.drones])
    states = collections.Counter(d["status"] for d in eng.drones)
    assert states == {"CHARGING": n, "WAITING_PAD": 1}, dict(states)
    for d in eng.drones:
        want = min(d["max_battery"], before[d["id"]] + 9) if d["status"] == "CHARGING" else before[d["id"]]
        assert abs(d["battery"] - want) < 1e-6


def test_blackouts(scn):
    for b in scn["hub_blackouts"]:
        hub = next(h for h in scn["hubs"] if h["id"] == b["hub_id"])
        eng = engine_with(scn, [], [{"drone_class": "SCOUT", "home_hub": hub["id"]}])
        d = eng.drones[0]
        wait(eng, b["start_tick"] - 12)
        for _ in range(3):
            eng.step([{"type": "MOVE", "drone_id": d["id"], "x": 500.0, "y": 500.0}])
        assert fly(eng, d, hub["x"], hub["y"], 24.0)
        wait(eng, b["start_tick"])
        before = d["battery"]
        while eng.tick <= b["end_tick"]:
            eng.step([{"type": "CHARGE", "drone_id": d["id"], "hub_id": hub["id"]}])
            assert d["status"] == "NO_POWER" and d["battery"] == before
        eng.step([{"type": "CHARGE", "drone_id": d["id"], "hub_id": hub["id"]}])
        assert d["status"] == "CHARGING" and d["battery"] > before


def test_recon(scn):
    """A scout scans each zone; hidden orders are invisible before and timed from the scan after."""
    for z in scn["recon_zones"]:
        mine = [o for o in scn["hidden_orders"] if o["recon_zone_id"] == z["id"]]
        hub = min(scn["hubs"], key=lambda h: dist(h, z))
        eng = engine_with(scn, [], [{"drone_class": "SCOUT", "home_hub": hub["id"]}], mine)
        wait(eng, z["active_tick"])
        assert not eng.get_observation()["orders"], "hidden orders visible before the scan"
        rz = next(r for r in eng.recon_zones if r["id"] == z["id"])
        while not rz["scanned"] and eng.tick <= z["expire_tick"] and not eng.drones[0]["crashed"]:
            eng.step([{"type": "MOVE", "drone_id": eng.drones[0]["id"], "x": z["x"], "y": z["y"]}])
        assert rz["scanned"], f"{z['id']} could not be scanned"
        rows = {o["id"]: o for o in eng.get_observation()["orders"]}
        for o in mine:
            assert rows[o["id"]]["deadline_tick"] == rz["scanned_tick"] + o["rel_deadline"]


def test_nfz(scn):
    for z in scn["no_fly_zones"]:
        hub = min(scn["hubs"], key=lambda h: dist(h, z))
        eng = engine_with(scn, [], [{"drone_class": "SCOUT", "home_hub": hub["id"]}])
        wait(eng, z["start_tick"])
        fly(eng, eng.drones[0], z["x"], z["y"], 10.0, z["end_tick"])
        assert eng.nfz_violations > 0 and any(e["type"] == "NFZ_VIOLATION" for e in eng.events)


def test_storms(scn):
    """Chase each storm; inside it the battery drain is 2.4 times the clear-air drain."""
    for i, s in enumerate(scn["storms"]):
        clear = {**scn, "storms": [s], "no_fly_zones": []}
        hub = min(scn["hubs"], key=lambda h: dist(h, s))
        eng = engine_with(clear, [], [{"drone_class": "SCOUT", "home_hub": hub["id"]}])
        d, st = eng.drones[0], eng.storms[0]
        while math.hypot(d["x"] - st["x"], d["y"] - st["y"]) > 0.7 * st["radius"]:
            assert not d["crashed"] and eng.tick < 60, f"storm {i} not reached"
            eng.step([{"type": "MOVE", "drone_id": d["id"], "x": st["x"], "y": st["y"]}])
        x, y, bat = d["x"], d["y"], d["battery"]
        eng.step([{"type": "MOVE", "drone_id": d["id"], "x": 500.0, "y": 500.0}])
        moved = math.hypot(d["x"] - x, d["y"] - y)
        assert abs(bat - d["battery"] - 2.4 * (0.9 + 0.035 * moved)) < 1e-6


def test_relay(scn):
    """Carry an order to a middle hub, UNLOAD it, and let a second drone deliver it."""
    for o, mid in relays(scn):
        cls = next(c for c in CLASSES if DRONE_SPECS[c]["max_payload"] >= o["weight"])
        eng = engine_with(scn, [o], [{"drone_class": cls, "home_hub": o["origin_hub_id"]},
                                     {"drone_class": cls, "home_hub": mid["id"]}])
        a, b = eng.drones
        wait(eng, o["spawn_tick"])
        loaded = eng.tick
        eng.step([{"type": "LOAD", "drone_id": a["id"], "hub_id": o["origin_hub_id"], "order_ids": [o["id"]]}])
        if not fly(eng, a, mid["x"], mid["y"], 24.0):
            continue
        eng.step([{"type": "UNLOAD", "drone_id": a["id"], "hub_id": mid["id"], "order_ids": [o["id"]]},
                  {"type": "LOAD", "drone_id": b["id"], "hub_id": mid["id"], "order_ids": [o["id"]]}])
        row = eng._all_orders[0]
        if row["assigned_drone"] != b["id"] or not fly(eng, b, o["x"], o["y"], 18.0):
            continue
        eng.step([{"type": "DELIVER", "drone_id": b["id"], "order_id": o["id"]}])
        if row["status"] != "DELIVERED":
            continue
        assert row["first_loaded_tick"] == loaded and row["origin_hub_id"] == o["origin_hub_id"]
        assert row["hub_id"] == mid["id"]
        return
    assert not relays(scn), "no relay could be completed"


def test_freshness(proofs):
    for _, _, o in proofs:
        if o["perishable"]:
            want = max(0.35, 1 - o["decay_rate"] * (o["delivered_tick"] - o["first_loaded_tick"]))
            assert abs(o["delivered_freshness"] - want) < 1e-3


# ---------- one map ----------
def validate(path):
    """All checks on one map file. Returns a report row; "errors" is empty when the map passes."""
    scn = json.loads(path.read_text(encoding="utf-8"))
    row = {"id": scn["id"], "errors": schema_errors(scn), "checks": []}
    if row["errors"]:
        return row
    row["checks"].append("schema")
    proofs = []
    for o in scn["orders"]:
        p = prove(scn, o)
        proofs += [p] if p else []
        if not p:
            row["errors"].append(f"{o['id']} cannot be delivered on time")
    row["errors"] += [f"{o['id']} cannot be delivered on time after a scan"
                      for o in scn["hidden_orders"] if not prove_hidden(scn, o)]
    row["order_plans"] = dict(collections.Counter(p[0] for p in proofs))
    if not row["errors"]:
        row["checks"].append("every order deliverable")
    for test, arg in ((test_idle_game, scn), (test_pads, scn), (test_blackouts, scn), (test_recon, scn),
                      (test_nfz, scn), (test_storms, scn), (test_relay, scn), (test_freshness, proofs)):
        try:
            test(arg)
            row["checks"].append(test.__name__[5:])
        except Exception as exc:  # any failure is reported against this map, the other maps still run
            row["errors"].append(f"{test.__name__}: {type(exc).__name__} {exc}")
    row["counts"] = counts(scn)
    return row


def counts(scn):
    everything = scn["orders"] + scn["hidden_orders"]
    return {"hubs": len(scn["hubs"]), "orders": len(everything), "hidden_orders": len(scn["hidden_orders"]),
            "storms": len(scn["storms"]), "surges": sum(len(s["surges"]) for s in scn["storms"]),
            "no_fly_zones": len(scn["no_fly_zones"]), "charging_pads": sum(h["charge_pads"] for h in scn["hubs"]),
            "blackouts": len(scn["hub_blackouts"]), "recon_zones": len(scn["recon_zones"]),
            "perishable_orders": sum(o["perishable"] for o in everything),
            "relay_opportunities": len(relays(scn)), "fleet_budget": scn["fleet_budget"]}


def play(path, bot):
    """Run a controller with the official runner, twice, and explain what was not delivered."""
    kept = []

    class Kept(SimulationEngine):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            kept.append(self)

    original, run.SimulationEngine = run.SimulationEngine, Kept
    try:
        results = []
        for _ in range(2):
            cls, _, mod, load_ms = run._load_controller_class(bot, sandboxed=True, suppress_output=True)
            results.append(run._run_single_scenario(cls, path, bot_mod=mod, load_cpu_ms=load_ms, suppress_output=True))
    except Exception as exc:  # a controller may raise anything; the official rule is a score of 0
        return {"completed": False, "error": f"{type(exc).__name__}: {exc}", "score": 0.0}
    finally:
        run.SimulationEngine = original
    eng, first = kept[-1], results[0]
    why = collections.Counter()
    for o in eng._all_orders:
        if o["status"] == "HIDDEN":
            why["zone never scanned"] += 1
        elif o["status"] == "FAILED":
            why["lost in a crash"] += 1
        elif o["status"] == "EXPIRED":
            why["expired, never picked up" if o["first_loaded_tick"] is None else "expired after pickup"] += 1
        elif o["status"] != "DELIVERED":
            why["still open at tick 240"] += 1
    st = first["score"]["stats"]
    return {"completed": eng.tick == 240, "deterministic": results[0]["score"] == results[1]["score"],
            "within_time_limits": first["init_cpu_ms"] <= run.MAX_INIT_CPU_MS
            and first["cpu_total_ms"] <= run.MAX_TOTAL_CPU_MS and first["max_tick_ms"] <= run.MAX_TICK_WALL_MS,
            "score": first["score"]["total_score"], "components": first["score"]["components"],
            "delivered": st["delivered_orders"], "on_time": st["ontime_orders"], "late": st["late_orders"],
            "expired": sum(o["status"] == "EXPIRED" for o in eng._all_orders),
            "crashed_drones": st["crashed_drones"], "nfz_violations": st["nfz_violations"],
            "invalid_actions": st["invalid_actions"], "battery_used": st["total_battery_used"],
            "recon": f"{st['recon_scanned']}/{st['recon_total']}", "not_delivered": dict(why.most_common())}


def job(args):
    path, bot = args
    return {**validate(path), "controller": play(path, bot)}


def report(rows, manifest, bot):
    """The benchmark as Markdown."""
    info = {m["id"]: m for m in manifest["maps"]}
    out = ["# Test report", "",
           f"Written by `check_maps.py --write`. Engine {SimulationEngine.ENGINE_VERSION}, controller `{bot.name}`.", "",
           "## Maps", "",
           "| Map | Name | Seed | Difficulty | Hubs | Orders | Hidden | Storms (surges) | NFZs | Pads | Blackouts "
           "| Perishable | Relay chances | Validation | Simulation |", "|" + " --- |" * 15]
    for r in rows:
        m, c = info[r["id"]], r["counts"]
        out.append(f"| {r['id']} | {m['name']} | {m['seed']} | {m['difficulty']} | {c['hubs']} | {c['orders']} | "
                   f"{c['hidden_orders']} | {c['storms']} ({c['surges']}) | {c['no_fly_zones']} | {c['charging_pads']} | "
                   f"{c['blackouts']} | {c['perishable_orders']} | {c['relay_opportunities']} | "
                   f"{'FAILED' if r['errors'] else 'passed'} | {'completed' if r['controller']['completed'] else 'FAILED'} |")
    out += ["", "## Controller", "",
            "| Map | Score | Delivered | On time | Late | Expired | Crashed | NFZ violations | Battery used | Recon "
            "| Main reasons for undelivered orders |", "|" + " --- |" * 11]
    for r in rows:
        p = r["controller"]
        if not p["completed"]:
            out.append(f"| {r['id']} | 0 |" + " - |" * 8 + f" {p.get('error', 'stopped early')} |")
            continue
        out.append(f"| {r['id']} | {p['score']:.1f} | {p['delivered']} | {p['on_time']} | {p['late']} | {p['expired']} | "
                   f"{p['crashed_drones']} | {p['nfz_violations']} | {p['battery_used']:.0f} | {p['recon']} | "
                   + ", ".join(f"{k}: {v}" for k, v in list(p["not_delivered"].items())[:3]) + " |")
    scores = {r["id"]: r["controller"]["score"] for r in rows}
    out += ["", f"Round score (0.70 x average + 0.30 x minimum): "
            f"**{run.aggregate_round_scores(list(scores.values()))['final_score']}**", "",
            "| Difficulty | Average score | Lowest |", "| --- | --- | --- |"]
    for level in ("easy", "medium", "hard", "extreme"):
        s = [scores[i] for i in scores if info[i]["difficulty"] == level]
        if s:
            out.append(f"| {level} | {sum(s) / len(s):.1f} | {min(s):.1f} |")
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bot", type=Path, default=ROOT / "bot.py")
    ap.add_argument("--map", help="only this map id")
    ap.add_argument("--write", action="store_true", help="update validation_report.json and TEST_REPORT.md")
    args = ap.parse_args()
    if args.write and args.map:
        ap.error("--write needs all maps")
    if not args.bot.is_file():
        ap.error(f"controller not found: {args.bot}")
    manifest = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
    paths = [ROOT / m["file"] for m in manifest["maps"] if args.map in (None, m["id"])]
    if not paths:
        ap.error(f"unknown map: {args.map}")
    with ProcessPoolExecutor(max(1, (os.cpu_count() or 2) - 1)) as pool:
        rows = list(pool.map(job, [(p, args.bot.resolve()) for p in paths]))
    for r in rows:
        p = r["controller"]
        print(f"{r['id']}  {'FAIL' if r['errors'] else 'ok  '}  score {p['score']:6.1f}  "
              + (f"delivered {p['delivered']:3}  crashed {p['crashed_drones']}  nfz {p['nfz_violations']}"
                 if p["completed"] else p.get("error", "stopped early")))
        for e in r["errors"]:
            print("      ", e)
    if args.write:
        (HERE / "validation_report.json").write_text(json.dumps(
            {"engine_version": SimulationEngine.ENGINE_VERSION, "controller": args.bot.name, "maps": rows}, indent=1) + "\n",
            encoding="utf-8")
        (HERE / "TEST_REPORT.md").write_text(report(rows, manifest, args.bot), encoding="utf-8")
    bad = [r["id"] for r in rows if r["errors"] or not r["controller"]["completed"]]
    print(f"{len(rows) - len(bad)}/{len(rows)} maps passed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
