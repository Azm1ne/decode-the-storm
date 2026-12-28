"""Regression tests for the bot bug report of 2026-12-28. Each test builds the reported situation in the real engine.

python3 tests/test_bot_bugs.py [bot.py]
"""
from __future__ import annotations

import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import run  # noqa: E402
from skyfleet.engine import SimulationEngine  # noqa: E402

BOT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "bot.py"


def order(i, x, y, hub="H1", weight=2.0, priority="CRITICAL", spawn=0, deadline=60, expire=90):
    return {"id": f"O{i}", "x": x, "y": y, "hub_id": hub, "origin_hub_id": hub, "weight": weight, "priority": priority,
            "spawn_tick": spawn, "deadline_tick": deadline, "expire_tick": expire, "base_reward": 160.0,
            "perishable": False, "decay_rate": 0.0}


def game(drones, hubs=((100, 500),), pads=2, wind=((0, 0, 0),), **scenario):
    """An engine with drones [(class, x, y, battery)] and a controller for it."""
    scn = {"id": "t", "seed": 1, "hubs": [{"id": f"H{i}", "x": x, "y": y, "charge_pads": pads} for i, (x, y) in enumerate(hubs, 1)],
           "drones": [{"drone_class": c, "home_hub": "H1", "x": x, "y": y, "battery": b} for c, x, y, b in drones],
           "wind_schedule": [{"tick": t, "vx": vx, "vy": vy} for t, vx, vy in wind], "orders": [], **scenario}
    eng = SimulationEngine(scn, record_replay=False)
    cls, _, mod, _ = run._load_controller_class(BOT, sandboxed=True)
    return eng, cls(eng.get_init_config()), mod


def zone(x, y, radius, start, end, i=1):
    return {"id": f"Z{i}", "x": x, "y": y, "radius": radius, "warn_tick": start - 15, "start_tick": start, "end_tick": end}


def storm(x, y, radius, vx=0.0, vy=0.0, surges=()):
    return {"id": "S1", "x": x, "y": y, "vx": vx, "vy": vy, "radius": radius, "surges": [
        {"warn_tick": w, "start_tick": a, "end_tick": b, "surge_radius": r} for w, a, b, r in surges]}


def give(eng, order_id, drone=0):
    """Put an order aboard without flying for it."""
    d, o = eng.drones[drone], eng._order_map[order_id]
    o.update(status="LOADED", assigned_drone=d["id"], first_loaded_tick=0)
    d["cargo"].append(order_id)
    d["payload_weight"] += o["weight"]


def play(eng, ctrl, ticks):
    for _ in range(ticks):
        eng.step(ctrl.decide(eng.get_observation()))
    assert not ctrl.failures, ctrl.failures[:2]


def ready(eng, ctrl):
    """Fill the controller's forecast as plan() would, without acting."""
    ctrl.decide(eng.get_observation())
    return ctrl


def act(eng, ctrl):
    acts = ctrl.decide(eng.get_observation())
    assert not ctrl.failures, ctrl.failures[:2]
    return acts


def test_01_endgame_hover_counts_zones():
    eng, ctrl, _ = game([("HEAVY", 700, 500, 40.0)], no_fly_zones=[zone(700, 500, 120, 224, 239)],
                        orders=[order(1, 700, 520, weight=8.0, deadline=235, expire=239)])
    eng.tick = 223
    give(eng, "O1")
    ctrl.forecast(eng.get_observation())
    ctrl.dark = {}
    home = ctrl.home("HEAVY", 700.0, 500.0, 224, 33.6, 0.0, 0.2, *[24.0] * ("dock" in ctrl.home.__code__.co_varnames))
    assert home is None or home[2] > 0, f"hovering in an active zone is treated as free: {home}"


def test_02_loaded_drone_prices_storm_with_its_cargo():
    """Over many layouts the chosen way is never clearly worse for the loaded drone than flying straight or round."""
    rng = random.Random(5)
    for _ in range(60):
        eng, ctrl, _ = game([("HEAVY", 200, 500, 155.0)], storms=[storm(400, 500 + rng.uniform(-70, 70), rng.uniform(60, 110))])
        ready(eng, ctrl)
        q, load = (620.0, 500.0, 24.0), 14.0
        try:
            leg = ctrl.leg("HEAVY", 200.0, 500.0, q, 0, load)
        except TypeError:
            leg = ctrl.leg("HEAVY", 200.0, 500.0, q, 0)
        cost = [w[0] + (w[1] + 0.12 * load * w[2]) / 9.0 for w in (leg, ctrl.fly("HEAVY", 200.0, 500.0, [q], 0))]
        cx, cy, cr = ctrl.storms[0][0]
        for off in (1.15, 1.5, -1.15, -1.5):
            w = ctrl.fly("HEAVY", 200.0, 500.0, [(cx, cy + cr * off, 12.0), q], 0)
            cost.append(w[0] + (w[1] + 0.12 * load * w[2]) / 9.0)
        assert cost[0] <= min(cost[1:]) + 0.6, cost


def test_03_return_waits_outside_a_zone_about_to_end():
    eng, ctrl, _ = game([("SCOUT", 260, 500, 60.0)], no_fly_zones=[zone(100, 500, 110, 20, 45)])
    eng.tick = 43
    play(eng, ctrl, 12)
    assert eng.nfz_violations == 0 and not eng.drones[0]["crashed"], eng.nfz_violations


def test_03_return_prefers_the_open_hub():
    eng, ctrl, _ = game([("SCOUT", 300, 500, 60.0)], hubs=((100, 500), (560, 500)), no_fly_zones=[zone(130, 500, 120, 20, 90)])
    eng.tick = 40
    play(eng, ctrl, 14)
    assert eng.nfz_violations == 0 and not eng.drones[0]["crashed"], eng.nfz_violations


def test_04_full_drone_waits_docked_inside_a_zone():
    eng, ctrl, _ = game([("HEAVY", 100, 500, 155.0)], no_fly_zones=[zone(100, 500, 110, 20, 45)],
                        orders=[order(1, 380, 500, weight=9.0, spawn=0, deadline=90, expire=120)])
    eng.tick = 43
    eng._activate_arrivals()
    play(eng, ctrl, 40)
    assert eng.nfz_violations == 0 and eng._all_orders[0]["status"] == "DELIVERED", eng.nfz_violations


def test_05_tailwind_scout_sees_the_zone_ahead():
    eng, ctrl, _ = game([("SCOUT", 100, 500, 85.0)], wind=((0, 36, 0),), no_fly_zones=[zone(253, 500, 100, 1, 200)])
    eng.tick = 5
    ready(eng, ctrl)
    assert ctrl.fly("SCOUT", 100.0, 500.0, [(154.0, 500.0, 0.5)], 5)[3] == 1


def test_06_uses_the_full_delivery_and_dock_radius():
    eng, ctrl, _ = game([("SCOUT", 480.05, 500, 80.0)], orders=[order(1, 500, 500, deadline=20, expire=20)])
    eng.tick = 20
    give(eng, "O1")
    assert act(eng, ctrl)[0]["type"] == "DELIVER"
    eng, ctrl, _ = game([("SCOUT", 124.95, 500, 1.0)])
    assert act(eng, ctrl)[0]["type"] == "CHARGE"


def test_07_storm_delivery_drain():
    """At a doorstep in a storm the trip's end battery is the engine's battery after DELIVER."""
    for hub, want in ((100, 0.72), (500, 0.0)):
        eng, ctrl, _ = game([("SCOUT", 510, 500, 80.0)], hubs=((hub, 500), (900, 900)), storms=[storm(500, 500, 60)],
                            orders=[order(1, 505, 500)])
        give(eng, "O1")
        seen = []
        ctrl.assign = lambda options, real=ctrl.assign: seen.append(options) or real(options)
        ctrl.decide(eng.get_observation())
        end = next(c[5][3] for c in seen[0][0] if c[2] is None and len(c[4]) == 1)
        assert abs(80.0 - end - want) < 1e-6, (hub, 80.0 - end)


def test_08_fallback_avoids_closed_and_dark_hubs():
    eng, ctrl, _ = game([("SCOUT", 300, 500, 60.0)], hubs=((150, 500), (520, 500)), no_fly_zones=[zone(150, 500, 100, 20, 90)])
    eng.tick = 40
    assert ctrl.safe(eng.get_observation())[0]["x"] > 300
    eng, ctrl, _ = game([("SCOUT", 700, 500, 6.0)])
    eng.tick = 234
    assert not ctrl.safe(eng.get_observation()), "flies for a hub it cannot reach although hovering survives"


def test_10_light_orders_survive_the_work_limit():
    heavy = [order(i, 300, 450 + i, weight=10.0) for i in range(15)]
    light = [order(100 + i, 300, 450 + i, weight=2.0, priority="URGENT") for i in range(15)]
    eng, ctrl, mod = game([("SCOUT", 100, 500, 85.0)], orders=heavy + light)
    mod.P["cap"] = mod.P["tick_cap"] = -1.0
    assert act(eng, ctrl), "scout idles although light orders wait"


def test_11_zone_check_uses_the_real_drop_point():
    eng, ctrl, _ = game([("SCOUT", 100, 500, 85.0)], no_fly_zones=[zone(400, 500, 100, 1, 200)],
                        orders=[order(1, 310, 500, deadline=60, expire=90)])
    eng.tick = 5
    eng._activate_arrivals()
    play(eng, ctrl, 20)
    assert eng._all_orders[0]["status"] == "DELIVERED" and eng.nfz_violations == 0


def test_11_flight_home_after_a_scan_starts_at_sensor_range():
    eng, ctrl, _ = game([("SCOUT", 100, 500, 85.0)], recon_zones=[
        {"id": "R1", "x": 700, "y": 500, "radius": 60, "active_tick": 0, "expire_tick": 200}],
        hidden_orders=[order(9, 700, 500, spawn=10) | {"recon_zone_id": "R1"}])
    seen = []
    ctrl.assign = lambda options, real=ctrl.assign: seen.append(options) or real(options)
    ctrl.decide(eng.get_observation())
    ends = [c[5][0] for c in seen[0][0] if c[4][-1]["zone"]]
    assert ends and max(ends) < 560.0, ends


def test_12_surge_forecast():
    """The forecast radius is never more than a ramp step below the real one, for short warnings and second surges."""
    cases = [[(15, 20, 60, 130)], [(20, 30, 35, 130), (38, 48, 90, 130)], [(20, 30, 50, 120), (45, 55, 90, 140)]]
    for surges in cases:
        eng, ctrl, _ = game([("SCOUT", 100, 500, 85.0)], storms=[storm(800, 200, 70, surges=surges)])
        guess = {}
        for t in range(95):
            ctrl.decide(eng.get_observation())
            if eng.storms[0]["surges"] and any(a <= t <= b for _, a, b, _ in surges) and t in guess:
                assert guess[t] >= eng.storms[0]["radius"] - 0.5, (surges, t, guess[t], eng.storms[0]["radius"])
            if any(a <= t < b - 7 for _, a, b, _ in surges):
                guess[t + 2] = ctrl.storms[2][0][2]
            eng.step([])
        assert ctrl.quiet == [0], "no surge reserve after the first surge"


def test_12_shrinking_storm_is_not_predicted_to_grow():
    eng, ctrl, _ = game([("SCOUT", 100, 500, 85.0)], storms=[storm(800, 200, 70, surges=[(10, 20, 60, 130)])])
    for _ in range(58):
        ctrl.decide(eng.get_observation())
        eng.step([])
    ctrl.decide(eng.get_observation())
    assert ctrl.storms[4][0][2] < 80.0, ctrl.storms[4][0][2]


def test_13_two_blackouts_and_outage_during_charging():
    outs = [{"id": "B1", "hub_id": "H1", "warn_tick": 0, "start_tick": 5, "end_tick": 25},
            {"id": "B2", "hub_id": "H1", "warn_tick": 15, "start_tick": 30, "end_tick": 60}]
    eng, ctrl, _ = game([("SCOUT", 100, 500, 20.0)], hub_blackouts=outs, orders=[order(1, 300, 500)])
    eng.tick = 20
    ready(eng, ctrl)
    dark = ctrl.dark["H1"]
    assert list(dark) == [(5, 25), (30, 60)], dark
    outs = [{"id": "B1", "hub_id": "H1", "warn_tick": 0, "start_tick": 2, "end_tick": 60}]
    eng, ctrl, _ = game([("HEAVY", 100, 500, 20.0)], hub_blackouts=outs, orders=[order(1, 420, 500, weight=8.0)])
    seen = []
    ctrl.assign = lambda options, real=ctrl.assign: seen.append(options) or real(options)
    ctrl.decide(eng.get_observation())
    assert all(c[5][3] <= 38.0 for c in seen[0][0]), "counts on charging during the outage"


def test_14_look_ahead_keeps_undelivered_cargo():
    eng, ctrl, _ = game([("HEAVY", 300, 500, 150.0)], orders=[order(1, 330, 500), order(2, 900, 900, weight=12.0, priority="STANDARD")])
    give(eng, "O1"), give(eng, "O2")
    loads = []
    ctrl.trips = lambda *a, real=ctrl.trips: loads.append(a[5]) or real(*a)
    ctrl.decide(eng.get_observation())
    assert loads[1:] and min(loads[1:]) >= 2.0, loads


def test_15_to_17_flight_matches_the_engine():
    """fly() and clear() against the engine: storms, overlapping zones, strong wind and walls."""
    rng, bad = random.Random(3), []
    for i in range(400):
        wind = [(0, rng.uniform(-36, 36), rng.uniform(-36, 36)), (6, rng.uniform(-36, 36), rng.uniform(-36, 36))]
        cls = rng.choice(["SCOUT", "RUNNER", "HEAVY"])
        pick = (lambda: rng.choice([rng.uniform(0, 15), rng.uniform(985, 1000), rng.uniform(100, 900)]))
        x, y, qx, qy = pick(), pick(), pick(), pick()
        eng, ctrl, _ = game([(cls, x, y, 85.0)], hubs=((999, 1),), wind=wind,
                            storms=[storm(rng.uniform(200, 800), rng.uniform(200, 800), 100, rng.uniform(-3, 3), 2)],
                            no_fly_zones=[zone(500, 500, 120, 1, 99, 1), zone(560, 520, 120, 1, 99, 2)])
        eng.tick = 1
        d = eng.drones[0]
        ctrl.forecast(eng.get_observation())
        plan = ctrl.clear(cls, x, y, (qx, qy, 19.0), 1) or ctrl.fly(cls, x, y, [(qx, qy, 19.0)], 1)
        if not 0 < plan[0] < 999 or plan[1] > 80.0:
            continue
        ticks = 0
        while math.hypot(d["x"] - qx, d["y"] - qy) > 19.0 and not d["crashed"] and ticks < 60:
            ctrl.forecast(eng.get_observation())
            aim = ctrl.fly(cls, d["x"], d["y"], [(qx, qy, 19.0)], eng.tick)[5]
            eng.step([{"type": "MOVE", "drone_id": d["id"], "x": aim[0], "y": aim[1]}])
            ticks += 1
        used = 85.0 - d["battery"]
        if ticks != plan[0] or eng.nfz_violations > plan[3] or used > plan[1] + 0.2:
            bad.append((i, cls, "ticks", ticks, plan[0], "hits", eng.nfz_violations, plan[3], "used", round(used, 2), round(plan[1], 2)))
    assert not bad, f"{len(bad)} mismatches, e.g. {bad[:3]}"


def test_18_storm_that_swings_back():
    eng, ctrl, _ = game([("SCOUT", 100, 460, 85.0)], hubs=((900, 900),), wind=((0, 0, 0),), storms=[storm(500, 350, 80)])
    ready(eng, ctrl)
    path = [350 + 3.75 * min(k, 20 - k) if k <= 20 else 350 for k in range(80)]
    ctrl.storms = [[(500.0, y, 80.0)] for y in path]
    if hasattr(ctrl, "track"):
        ctrl.track = [[sum(abs(path[j + 1] - path[j]) for j in range(k))] for k in range(80)]
    q = (900.0, 460.0, 19.0)
    ctrl.clear("SCOUT", 100.0, 460.0, q, 0)
    real = ctrl.fly("SCOUT", 100.0, 460.0, [q], 0)
    fast = ctrl.clear("SCOUT", 100.0, 460.0, q, 0)
    assert real[4] and fast is None, (real[:4], fast and fast[:4])


def test_pads_trip_chargers_first():
    eng, ctrl, _ = game([("SCOUT", 100, 500, 30.0), ("HEAVY", 100, 500, 60.0)], pads=1,
                        orders=[order(1, 420, 500, weight=12.0, deadline=50, expire=80)])
    acts = [a for a in act(eng, ctrl) if a["type"] == "CHARGE"]
    assert len(acts) <= 1 and (not acts or acts[0]["drone_id"].endswith("H")), acts


def test_02_stranded_drone_still_delivers():
    """bm_33 and seed 214: turned away one move short of the drop and crashed with the order aboard."""
    eng, ctrl, _ = game([("RUNNER", 520, 70, 17.0)], hubs=((100, 900),), orders=[order(1, 560, 60, weight=7.0, spawn=150, deadline=230, expire=239)])
    eng.tick = 211
    eng._activate_arrivals()
    give(eng, "O1")
    play(eng, ctrl, 4)
    assert eng._all_orders[0]["status"] == "DELIVERED"


def test_02_stranded_drone_hovers_beside_the_storm():
    eng, ctrl, _ = game([("RUNNER", 700, 700, 26.0)], hubs=((100, 100),), storms=[storm(600, 700, 60, vx=2.0)])
    eng.tick = 210
    play(eng, ctrl, 30)
    assert not eng.drones[0]["crashed"]


def test_small_fleet_has_a_heavy():
    for budget, size in ((1200, 3), (350, 14), (1000, 14)):
        eng, ctrl, _ = game([("SCOUT", 100, 500, 85.0)], fleet_budget=budget, max_fleet_size=size)
        draft = [d["drone_class"] for d in ctrl.select_fleet(eng.get_init_config())]
        cost = sum({"SCOUT": 80, "RUNNER": 110, "HEAVY": 150}[c] for c in draft)
        assert "HEAVY" in draft and cost <= budget and len(draft) <= size, (budget, size, draft)


if __name__ == "__main__":
    failed = 0
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            try:
                test()
                print("ok  ", name)
            except Exception as exc:  # report every test, then fail
                failed += 1
                print("FAIL", name, "|", type(exc).__name__, str(exc)[:230])
    sys.exit(1 if failed else 0)
