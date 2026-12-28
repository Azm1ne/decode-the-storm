"""Parallel bot test on public + synthetic maps.  python3 sim_test.py [bot.py] [n_synthetic] [key=value ...]
--edge instead runs the regression checks."""
import json, math, os, random, statistics, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import run
from skyfleet.engine import SimulationEngine
from skyfleet.validator import validate_fleet_draft


def synth(seed):
    """A random map using the order statistics measured on the public maps."""
    r = random.Random(seed)
    far = seed % 3 == 0  # frontier-style long hauls
    small, crit = r.choice([0.45, 0.65, 0.3]), r.choice([0.2, 0.25, 0.38])
    hubs = []
    while len(hubs) < r.choice([3, 3, 4, 5]):
        x, y = r.uniform(130, 870), r.uniform(130, 870)
        if all(math.hypot(x - h["x"], y - h["y"]) > 300 - 20 * len(hubs) for h in hubs):
            hubs.append({"id": f"H{len(hubs) + 1}", "x": x, "y": y, "charge_pads": r.choice([1, 2, 2, 3])})

    def order(i, hidden=False):
        while True:
            h, x, y = r.choice(hubs), r.uniform(30, 970), r.uniform(30, 970)
            d = math.hypot(x - h["x"], y - h["y"])
            if 130 < d < (900 if far else 440):
                break
        pri = r.choices(["STANDARD", "URGENT", "CRITICAL"], [0.65 - crit, 0.35, crit])[0]
        slack, dev, rew = {"STANDARD": (38, 5, 105), "URGENT": (32, 4, 132), "CRITICAL": (23, 3, 168)}[pri]
        slack = int(r.gauss(slack + (0.02 * d - 4 if far else 0), dev))
        o = {"id": f"{'X' if hidden else 'O'}{i:03d}", "x": x, "y": y, "hub_id": h["id"], "priority": pri,
             "weight": round(r.uniform(1, 4) if r.random() < small else r.uniform(4, 11), 1),
             "base_reward": round(r.gauss(rew, 14), 1),
             "perishable": pri != "STANDARD" and r.random() < 0.55, "decay_rate": 0.0}
        if o["perishable"]:
            o["decay_rate"] = round(r.uniform(0.02, 0.035), 3)
        if hidden:
            return {**o, "recon_zone_id": "R1", "rel_deadline": r.randint(24, 38), "rel_expire": r.randint(52, 68)}
        t = int(r.uniform(0, 205))
        return {**o, "spawn_tick": t, "deadline_tick": t + slack, "expire_tick": t + slack + r.randint(20, 32)}

    nfzs, storms, outs = [], [], []
    for i in range(r.choice([1, 1, 2])):
        s = r.randint(40, 140)
        nfzs.append({"id": f"Z{i}", "x": r.uniform(300, 700), "y": r.uniform(300, 700), "radius": r.uniform(70, 90),
                     "warn_tick": s - 15, "start_tick": s, "end_tick": s + 65})
    for i in range(r.choice([1, 1, 2])):
        s, rad = r.randint(60, 140), r.uniform(70, 90)
        storms.append({"id": f"S{i}", "x": r.uniform(200, 800), "y": r.uniform(200, 800), "vx": r.uniform(-2.5, 2.5),
                       "vy": r.uniform(-2.5, 2.5), "radius": rad, "surges": [
                           {"warn_tick": s - 10, "start_tick": s, "end_tick": s + 45, "surge_radius": rad + 30}]})
    for i in range(r.choice([0, 1, 2])):
        s = 60 + 70 * i + r.randint(0, 20)
        outs.append({"id": f"B{i}", "hub_id": hubs[i]["id"], "warn_tick": s - 15, "start_tick": s, "end_tick": s + 45})
    zone = r.random() < 0.7
    return {"id": f"syn_{seed}", "seed": seed, "fleet_budget": r.choice([850, 900, 950, 1000, 1050, 1100]), "hubs": hubs,
            "default_fleet": [{"drone_class": "SCOUT", "home_hub": "H1"}],
            "orders": [order(i) for i in range(r.randint(140, 195))], "no_fly_zones": nfzs, "storms": storms,
            "hub_blackouts": outs, "hidden_orders": [order(i, True) for i in range(8)] if zone else [],
            "recon_zones": [{"id": "R1", "x": r.uniform(150, 850), "y": r.uniform(150, 850), "radius": 85,
                             "active_tick": 25, "expire_tick": 185}] if zone else [],
            "wind_schedule": [{"tick": t, "vx": r.uniform(-14, 14), "vy": r.uniform(-14, 14)} for t in (0, 60, 125, 185)]}


def play(job, fail_at=()):
    bot, scenario, over = job
    cls, _, mod, _ = run._load_controller_class(Path(bot), sandboxed=True)
    for k, v in over.items():
        if k == "fleet":
            mod.FLEET[:] = [{"S": "SCOUT", "R": "RUNNER", "H": "HEAVY"}[c] for c in v]
        else:
            mod.P[k] = type(mod.P[k])(float(v))
    meta = SimulationEngine(scenario, record_replay=False)
    cfg = meta.get_init_config()
    draft, errors = validate_fleet_draft(cls(cfg).select_fleet(cfg), meta.fleet_budget, meta.max_fleet_size,
                                         {h["id"] for h in meta.hubs})
    assert not errors, errors
    eng = SimulationEngine(scenario, record_replay=False, fleet_draft=draft)
    ctrl, cpu, worst = cls(eng.get_init_config()), 0.0, 0.0
    for _ in range(eng.max_ticks):
        obs, c = eng.get_observation(), time.process_time()
        ctrl.plan = broken if obs["tick"] in fail_at else type(ctrl).plan.__get__(ctrl)
        actions = ctrl.decide(obs)
        c = time.process_time() - c
        cpu, worst = cpu + c, max(worst, c)
        eng.step(actions)
    assert len(ctrl.failures) == len(fail_at), ctrl.failures
    crashes = [(e["tick"], e["drone_id"]) for e in eng.events if e["type"] == "CRASH"]
    return scenario["id"], eng.get_score(), cpu, worst, crashes


def broken(state):
    raise RuntimeError("injected")


def edge(bot="bot.py"):
    valley = json.loads(run._list_all_scenarios()[0].read_text())
    surge0 = json.loads(json.dumps(valley))
    surge0["storms"][0]["surges"] = [{"warn_tick": -10, "start_tick": 0, "end_tick": 45, "surge_radius": 120}]
    cases = {"surge at tick 0": (surge0, ()), "planner fails for 30 ticks": (valley, range(90, 120)),
             "doorstep abort (seed 44)": (synth(44), ()), "endgame hover (seed 55)": (synth(55), ()),
             "lost detour (seed 68)": (synth(68), ()), "lost detour (seed 114)": (synth(114), ()),
             "work limit (bm_30)": (json.loads(next(Path("benchmark_scenarios").glob("bm_30*")).read_text()), ())}
    with ProcessPoolExecutor(len(cases)) as pool:
        res = list(pool.map(play, [(bot, m, {}) for m, _ in cases.values()], [f for _, f in cases.values()]))
    for name, (_, s, cpu, _, crashes) in zip(cases, res):
        print(f"{name:28} {s['total_score']:6.1f} crashes {crashes} cpu {cpu:.1f}s")
        assert not crashes and cpu < 30, name


def main():
    args = sys.argv[1:]
    if args == ["--edge"]:
        return edge()
    over = dict(a.split("=") for a in args if "=" in a)
    args = [a for a in args if "=" not in a]
    maps = [json.loads(p.read_text()) for p in run._list_all_scenarios() if p.name.startswith("pub_")]
    maps += [synth(s) for s in range(int(args[1]) if len(args) > 1 else 16)]
    with ProcessPoolExecutor(max(1, os.cpu_count() - 1)) as pool:
        res = list(pool.map(play, [(args[0] if args else "bot.py", m, over) for m in maps]))
    for sid, s, cpu, worst, cr in res:
        c, st = s["components"], s["stats"]
        print(f"{sid:24} {s['total_score']:7.1f}  val {c['delivery_value']:5.1f} sla {c['ontime_sla']:5.1f} "
              f"eff {c['energy_efficiency']:5.1f} safe {c['fleet_safety']:5.1f} n {st['delivered_orders']}/{st['total_orders']} "
              f"late {st['late_orders']} nfz {st['nfz_violations']} inv {st['invalid_actions']} cpu {cpu:4.1f}s max {worst * 1000:.0f}ms {cr}")
    score = lambda rs: 0.7 * statistics.mean(rs) + 0.3 * min(rs)
    tot = [r[1]["total_score"] for r in res]
    print(f"{over} public {score(tot[:4]):.1f} | synthetic mean {statistics.mean(tot[4:] or [0]):.1f} "
          f"min {min(tot[4:] or [0]):.1f} | crashes {sum(len(r[4]) for r in res)} | cpu max {max(r[2] for r in res):.1f}s")
    assert max(r[2] for r in res) < 30 and max(r[3] for r in res) < 2, "over the CPU limit"


if __name__ == "__main__":
    main()
