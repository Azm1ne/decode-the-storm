"""Decode the Storm controller: forecast hazards, beam-search trips per drone, pick the best disjoint set."""

from __future__ import annotations

import math
import random

from skyfleet.helpers import DRONE_SPECS, segment_intersects_circle

PRIORITY = {"STANDARD": 1.0, "URGENT": 2.0, "CRITICAL": 4.0}
HORIZON = 80  # ticks of forecast; longer than any battery lasts
P = {
    "total": 45000.0,  # typical total weighted reward on a map: turns reward into score points
    "work": 2.7e-4,  # score points per unit of useful_work
    "drain": 0.011,  # score points lost per unit of battery
    "mu": 0.18,  # score points one drone-tick is worth
    "rounds": 250,  # assignment shuffles per tick
    "kappa": 1.0,  # how much of the recharge time is charged to a trip
    "idle": 3.0,  # score points lost by leaving a drone without a trip
    "margin": 5.0,  # battery kept in reserve
    "shock": 0.6,  # extra fraction of the flight home kept when a storm nearby could still surge
    "zone": 130.0,  # assumed reward per hidden order
    "beam": 3,
    "depth": 3,
    "cap": 10e6,  # planner work allowed per map, about 16 s of CPU on our laptop (limit 30 s)
    "tick_cap": 4e5,  # and per tick, about 0.7 s (limit 2 s)
}
DOCK, DROP = 24.998, 19.998  # the engine's 25 and 20, less the rounding of observed positions
SLACK = 0.998  # flights aim 1 unit deeper (24 and 19); a drone this close has already arrived
FLEET = ["RUNNER", "RUNNER", "SCOUT", "HEAVY"]


class SkyFleetController:
    def __init__(self, config: dict) -> None:
        self.hubs = config["hubs"]
        self.end = config["max_ticks"]
        self.rng = random.Random(7)
        self.legs: dict = {}
        self.work = 0  # flight ticks simulated plus order checks: stands in for CPU time, since bots cannot read a clock
        self.signature = None
        self.surge_start: dict = {}
        self.detour: dict = {}  # drone id: (hub, waypoint) of its flight home
        self.failures: list = []  # planner errors caught by decide(); sim_test.py fails on any

    def select_fleet(self, config: dict) -> list[dict]:
        left, draft, i = config["fleet_budget"], [], 0
        hubs = sorted(config["hubs"], key=lambda h: -h["charge_pads"])
        while len(draft) < config["max_fleet_size"] and left >= DRONE_SPECS["SCOUT"]["cost"]:
            cls = FLEET[i % len(FLEET)]
            if DRONE_SPECS[cls]["cost"] > left:
                cls = "RUNNER" if left >= DRONE_SPECS["RUNNER"]["cost"] else "SCOUT"
            draft.append({"drone_class": cls, "home_hub": hubs[i % len(hubs)]["id"]})
            left -= DRONE_SPECS[cls]["cost"]
            i += 1
        if all(d["drone_class"] != "HEAVY" for d in draft):  # only a Heavy can lift orders above 7.5 kg
            for d in draft:
                extra = DRONE_SPECS["HEAVY"]["cost"] - DRONE_SPECS[d["drone_class"]]["cost"]
                if extra <= left:
                    d["drone_class"] = "HEAVY"
                    break
            else:
                if len(draft) > 1 and draft[-1]["drone_class"] == "SCOUT":  # a Scout's price turns a Runner into a Heavy
                    draft.pop()
                    draft[0]["drone_class"] = "HEAVY"
        return draft

    # ---------- forecast ----------
    def forecast(self, state: dict) -> None:
        t0 = self.t0 = state["tick"]
        # allowance so far: grows with the clock, with 60 ticks' worth up front for busy starts
        self.work_limit = min(self.work + P["tick_cap"], P["cap"] * (t0 + 60) / (self.end + 60))
        self.nfz = state["no_fly_zones"]
        falling = []  # storms whose surge is already ramping down
        for s in state["storms"]:
            sid, status = s["id"], s["surge_status"]
            if status == "CALM":
                self.surge_start.pop(sid, None)
            elif status == "WARNING":
                if self.surge_start.get(sid, -1) <= t0:
                    self.surge_start[sid] = t0 + 10
            else:  # may start earlier than the usual 10 ticks after its warning, or without one
                self.surge_start[sid] = min(self.surge_start.get(sid, t0), t0)
                if t0 - self.surge_start[sid] >= 5 and s["radius"] < s["target_radius"] - 0.1:
                    falling.append(sid)
        self.quiet = [i for i, s in enumerate(state["storms"]) if s["id"] not in self.surge_start]
        sig = (
            tuple(w["tick"] for w in state["wind_forecast"][-1:]),
            tuple(z["id"] for z in self.nfz),
            tuple((s["surge_status"], s["target_radius"]) for s in state["storms"]),
            tuple(falling),
        )
        if sig != self.signature:
            self.signature = sig
            self.legs = {}
        wind = (state["wind"]["vx"], state["wind"]["vy"])
        changes = {w["tick"]: (w["vx"], w["vy"]) for w in state["wind_forecast"]}
        storms = [[s["x"], s["y"], s["vx"], s["vy"], s["radius"]] for s in state["storms"]]
        self.wind, self.storms = [], []
        for t in range(t0, t0 + HORIZON):
            if t > t0:
                wind = changes.get(t, wind)
                for s, o in zip(storms, state["storms"]):
                    for a in (0, 1):
                        p = s[a] + s[a + 2] + 0.15 * wind[a]
                        if p < 0.0 or p > 1000.0:
                            p = -p if p < 0.0 else 2000.0 - p
                            s[a + 2] = abs(s[a + 2]) if p < 500.0 else -abs(s[a + 2])
                        s[a] = p
                    if o["id"] in falling:
                        s[4] = max(o["base_radius"], s[4] - (o["target_radius"] - o["base_radius"]) / 5.0)
                    elif o["surge_status"] != "CALM":
                        # shortcut: surge end is not observable in advance, so assume it persists
                        ramp = min(1.0, max(0.0, (t - self.surge_start[o["id"]]) / 5.0))
                        s[4] = max(o["radius"], o["base_radius"] + ramp * (o["target_radius"] - o["base_radius"]))
            self.wind.append((0.35 * wind[0], 0.35 * wind[1]))
            self.storms.append([(s[0], s[1], s[4]) for s in storms])
        self.gust = [math.hypot(*w) + 2.0 for w in self.wind]
        self.track = [[0.0] * len(storms)]  # distance each storm has moved since t0
        for a, b in zip(self.storms, self.storms[1:]):
            self.track.append([d + math.hypot(p[0] - q[0], p[1] - q[1]) for d, p, q in zip(self.track[-1], a, b)])
        self.calm = [1] * HORIZON  # ticks until the wind next changes
        for k in range(HORIZON - 2, -1, -1):
            if self.wind[k] == self.wind[k + 1]:
                self.calm[k] = self.calm[k + 1] + 1

    # ---------- flight ----------
    def fly(self, cls: str, x: float, y: float, path: list, t: int) -> tuple:
        """Simulate flying through path [(x, y, radius)] with the engine's own movement.

        Returns (ticks, drain, storm-weighted ticks, nfz hits, hazard, first aim, end position).
        """
        spec = DRONE_SPECS[cls]
        vmax, base = spec["max_speed"], spec["base_drain"]
        n = hits = 0
        drain = mults = 0.0
        hazard = aim = None
        for qx, qy, r in path:
            while True:
                dx, dy = qx - x, qy - y
                dist = math.hypot(dx, dy)
                if dist <= r:
                    break
                k = t + n - self.t0
                if k >= HORIZON:
                    return 999, 999.0, 999.0, 9, None, aim, (x, y)
                wx, wy = self.wind[k]
                ex, ey = dx / dist, dy / dist
                v, near = vmax, []
                reach = vmax + self.gust[k]  # farther than this drone can move in the tick
                for c in self.storms[k]:
                    gap = math.hypot(x - c[0], y - c[1]) - c[2]
                    if gap <= 0.0:
                        v = vmax * 0.55
                    if gap <= reach:
                        near.append(c)
                zones, inside = [], False
                for z in self.nfz:
                    if z["start_tick"] <= t + n <= z["end_tick"]:
                        gap = math.hypot(x - z["x"], y - z["y"]) - z["radius"]
                        if gap <= reach:
                            zones.append((z["x"], z["y"], z["radius"]))
                            inside = inside or gap <= 0.0
                if inside:
                    v *= 0.5
                self.work += 1 + len(near) + len(zones)
                cross = wx * ey - wy * ex
                room = v * v - cross * cross
                ground = wx * ex + wy * ey + math.sqrt(room) if room > 0.0 else 0.0
                if ground > 0.1:
                    step = min(dist - r + 0.01, ground)
                    nx, ny = x + ex * step, y + ey * step
                    ax, ay = nx - wx, ny - wy
                else:  # the wind is stronger than the drone here: push against it and see where that leads
                    step, ax, ay = 0.0, qx - wx, qy - wy
                if step < ground - 1e-9 or not (0.0 <= ax <= 1000.0 and 0.0 <= ay <= 1000.0 and step):
                    ax, ay = min(1000.0, max(0.0, ax)), min(1000.0, max(0.0, ay))
                    air = math.hypot(ax - x, ay - y)
                    part = min(1.0, v / air) if air > 1e-6 else 0.0
                    nx = min(1000.0, max(0.0, x + (ax - x) * part + wx))
                    ny = min(1000.0, max(0.0, y + (ay - y) * part + wy))
                    step = math.hypot(nx - x, ny - y)
                if aim is None:
                    aim = (ax, ay)
                mult = 1.0
                for c in near:
                    if segment_intersects_circle(x, y, nx, ny, c[0], c[1], c[2] + 1.0):
                        mult, hazard = 2.4, hazard or c
                for c in zones:
                    if segment_intersects_circle(x, y, nx, ny, c[0], c[1], c[2] + 1.0):
                        hits, drain, hazard = hits + 1, drain + 6.0, c
                        break  # the engine counts one violation per tick, however many zones overlap
                drain += mult * (base + 0.035 * step)
                if drain > spec["max_battery"]:
                    return 999, 999.0, 999.0, 9, hazard, aim, (x, y)
                mults += mult
                n += 1
                x, y = nx, ny
        return n, drain, mults, hits, hazard, aim, (x, y)

    def clear(self, cls: str, x: float, y: float, q: tuple, t: int) -> tuple | None:
        """Closed-form fly() for a direct flight, or None if a hazard, a wall or strong wind might matter."""
        spec, k = DRONE_SPECS[cls], t - self.t0
        dx, dy = q[0] - x, q[1] - y
        dist = math.hypot(dx, dy)
        left = dist - q[2] + 0.01
        if dist <= q[2] + SLACK:
            return 0, 0.0, 0.0, 0, None, None, (x, y)
        ex, ey, v2, n, aim = dx / dist, dy / dist, spec["max_speed"] ** 2, 0, None
        x0, x1, y0, y1 = min(x, q[0]), max(x, q[0]), min(y, q[1]), max(y, q[1])
        while left > 0.0:
            if k + n >= HORIZON:
                return None
            wx, wy = self.wind[k + n]
            if x0 < wx or x1 - wx > 1000.0 or y0 < wy or y1 - wy > 1000.0:
                return None  # the aim point could fall outside the map
            cross = wx * ey - wy * ex
            room = v2 - cross * cross
            ground = wx * ex + wy * ey + math.sqrt(room) if room > 0.0 else 0.0
            if ground < 1.0:
                return None
            step = min(left, ground)
            aim = aim or (x + ex * step - wx, y + ey * step - wy)
            hops = max(1, min(math.ceil(left / ground), self.calm[k + n]))
            left -= hops * ground
            n += hops
        last = min(HORIZON - 1, k + n)
        for a, b, from_, to in zip(self.storms[k], self.storms[last], self.track[k], self.track[last]):
            # a storm that travels d and ends e away from its start was never farther than (d + e) / 2 from it
            away = (to - from_ + math.hypot(a[0] - b[0], a[1] - b[1])) / 2.0
            if segment_intersects_circle(x, y, q[0], q[1], a[0], a[1], max(a[2], b[2]) + away + 10.0):
                return None
        for z in self.nfz:
            if z["start_tick"] <= t + n and t <= z["end_tick"]:
                if segment_intersects_circle(x, y, q[0], q[1], z["x"], z["y"], z["radius"] + 2.0):
                    return None
        edge = q[2] - 0.01
        return (n, n * spec["base_drain"] + 0.035 * (dist - q[2]), float(n), 0, None, aim,
                (q[0] - ex * edge, q[1] - ey * edge))

    def leg(self, cls: str, x: float, y: float, q: tuple, t: int, load: float = 0.0) -> tuple:
        """Best of the direct flight and detours around the hazard it meets; a detour adds its waypoint at the end.

        The drain excludes cargo (0.12 x weight x storm-weighted ticks), but the choice of way includes it.
        """
        key = (cls, x, y, q, t)
        direct = self.legs.get(key)
        if direct is None:
            direct = self.legs[key] = self.clear(cls, x, y, q, t) or self.fly(cls, x, y, [q], t)
        if not direct[4]:
            return direct
        load = 3.0 * math.ceil(load / 3.0)  # few different weights, so that results can be reused
        key += (load,)
        if key in self.legs:
            return self.legs[key]

        def cost(way: tuple) -> float:
            return way[0] + (way[1] + 0.12 * load * way[2]) / 9.0 + 40.0 * way[3]

        best = direct
        cx, cy, cr = direct[4]
        d = max(1.0, math.hypot(q[0] - x, q[1] - y))
        ux, uy = (q[1] - y) / d, (x - q[0]) / d
        for off in (1.15, 1.5, -1.15, -1.5):
            wx, wy = cx + ux * cr * off, cy + uy * cr * off
            if 0.0 <= wx <= 1000.0 and 0.0 <= wy <= 1000.0:
                alt = self.fly(cls, x, y, [(wx, wy, 12.0), q], t)
                if cost(alt) < cost(best) - 0.1:
                    best = alt + ((wx, wy),)
        self.legs[key] = best
        return best

    # ---------- hazards at a point ----------
    def outage(self, hub_id: str, t: int) -> int:
        """Ticks from t until the hub has power again (0 if it has power)."""
        return max((b - t + 1 for a, b in self.dark.get(hub_id, ()) if a <= t <= b), default=0)

    def closed(self, x: float, y: float, t: int) -> bool:
        """Whether an active no-fly zone covers the point at tick t."""
        return any(z["start_tick"] <= t <= z["end_tick"] and math.hypot(x - z["x"], y - z["y"]) <= z["radius"]
                   for z in self.nfz)

    def stormy(self, x: float, y: float, t: int, pad: float = 0.0) -> bool:
        return any(math.hypot(x - a, y - b) <= r + pad for a, b, r in self.storms[min(HORIZON - 1, t - self.t0)])

    def docked(self, x: float, y: float) -> bool:
        return any(math.hypot(h["x"] - x, h["y"] - y) <= 25.0 for h in self.hubs)

    # ---------- trips ----------
    def value(self, o: dict, t: int, loaded: int) -> float:
        """Score points for delivering order o at tick t."""
        if t > o["expire_tick"] or t >= self.end:
            return -1.0
        first = o["first_loaded_tick"] if o["first_loaded_tick"] is not None else loaded
        fresh = max(0.35, 1.0 - o["decay_rate"] * (t - first)) if o["perishable"] else 1.0
        rate = 225.0
        if t <= o["deadline_tick"]:
            rate = 700.0
            if o["priority"] != "STANDARD":
                rate += 60.0 * (o["deadline_tick"] - t) / max(1, o["deadline_tick"] - o["spawn_tick"])
        return rate * fresh * o["val"] / P["total"] + P["work"] * o["work"]

    def trips(self, cls: str, x: float, y: float, t: int, bat: float, load: float, cargo: list, last: bool = False) -> list:
        """Candidate trips [(points, order bitmask, hub or None, charge ticks, route, end state)].

        The end state is (x, y, tick, battery, weight still aboard).
        """
        spec, out, now = DRONE_SPECS[cls], [], t
        cap, full = spec["max_payload"], spec["max_battery"]
        depth, width, waits, waiting = P["depth"], P["beam"], (0, 2, 4, 7, 11), self.waiting
        busy = self.work > self.work_limit
        if busy:  # over budget: one stop ahead, fewer charging times, best 12 orders per hub
            depth, width, waits = 1, 1, (0, 7)
        starts = [(None, 0, x, y, t, bat, cargo + self.zones, 0.0)]
        for h in self.hubs:
            q = (h["x"], h["y"], 24.0)
            n, drain, mults, hits = self.leg(cls, x, y, q, t, load)[:4]
            b = bat - drain - 0.12 * load * mults
            if b < P["margin"] * (n > 0) or t + n >= self.end:
                continue
            fits = [o for o in waiting[h["id"]] if o["weight"] <= cap - load + 1e-6]
            if busy:
                fits = sorted(fits, key=lambda o: -o["val"])[:12]
            pool = cargo + fits + self.zones
            hx, hy = (x, y) if n == 0 else (h["x"], h["y"])
            for c in waits:
                if c and b + 9.0 * (c - 2) >= full:
                    break
                power = sum(not self.outage(h["id"], t + n + i) for i in range(c)) if c and h["id"] in self.dark else c
                if c and not power:
                    break
                starts.append((h, c, hx, hy, t + n + c, min(full, b + 9.0 * power), pool, 6.25 * hits))
            if self.closed(hx, hy, t + n):  # docked drones are safe inside a no-fly zone: leave when it ends
                c = min(z["end_tick"] for z in self.nfz if z["end_tick"] >= t + n
                        and math.hypot(hx - z["x"], hy - z["y"]) <= z["radius"]) + 1 - t - n
                power = sum(not self.outage(h["id"], t + n + i) for i in range(c))
                starts.append((h, c, hx, hy, t + n + c, min(full, b + 9.0 * power), pool, 6.25 * hits))
        for h, c, sx, sy, t1, b1, pool, lost in starts:
            t_load = t1
            go = t1 + (h is not None)
            spare = 0.0 if last else 1.0 if h else 0.2  # a drone already on its way must not abort at the doorstep
            # state: rank, points, x, y, tick, battery, storm-weighted ticks, total loaded, mask, route, weight aboard
            beam = [(0.0, -lost, sx, sy, go, b1, 0.0, load, 0, (), load, None)]
            for _ in range(depth):
                grown = []
                for _, pts, px, py, pt, pb, ms, w, mask, route, aboard, _ in beam:
                    self.work += len(pool)
                    for o in pool:
                        if o in route:
                            continue
                        fresh_load = o["bit"]
                        if fresh_load and w + o["weight"] > cap + 1e-6:
                            continue
                        extra = o["weight"] if fresh_load else 0.0  # was aboard since the hub, so earlier legs pay too
                        n, drain, mults, hits, _, _, end = self.leg(cls, px, py, o["at"], pt, aboard + extra)[:7]
                        td = pt + n
                        if o["zone"]:
                            gain, stop = (o["val"] if o["from"] <= td <= o["to"] else -1.0), 0.0
                        else:
                            gain, stop = self.value(o, td, t_load), 0.0
                            if not self.docked(*end):  # deliveries within reach of a hub are free and safe
                                stop = 0.72 if self.stormy(*end, td) else 0.3
                                if self.closed(*end, td):
                                    hits, drain = hits + 1, drain + 6.0
                        if gain <= 0.0:
                            continue
                        used = drain + 0.12 * ((aboard + extra) * mults + extra * ms) + stop
                        nb = pb - used
                        if nb < P["margin"] * spare:
                            continue
                        np_ = pts + gain - 6.25 * hits - P["drain"] * used
                        ex, ey = o["at"][:2] if n and not o["zone"] else end  # scans end at sensor range, far from the centre
                        done = td + (not o["zone"])
                        # shortcut: the next stop is planned from this one's centre, up to 19 units off, because exact
                        # points make every leg unique and triple the CPU time; the flight home uses the exact point
                        cost = P["mu"] * (done - now + P["kappa"] * (bat - nb) / 9.0)
                        grown.append((np_ - cost, np_, ex, ey, done, nb, ms + mults,
                                      w + extra, mask | o["bit"], route + (o,), aboard + extra - o["weight"], end))
                if not grown:
                    break
                grown.sort(key=lambda g: -g[0])
                for g in grown[:8 if busy else 25]:
                    # Planned from the order's centre with a docking allowance for the 19-unit edge, because shared points
                    # save much CPU time. Exact where that is too rough: at the doorstep, and when a storm covers the drop.
                    at, dock = (g[2], g[3]), 5.0
                    if g[9][-1]["zone"] or h is None and at == (x, y) or self.stormy(*at, g[4], 19.0):
                        at, dock = g[11], 24.0
                    home = self.home(cls, *at, g[4], g[5], g[10], spare, dock, busy)
                    if home is None:
                        if not last:
                            continue
                        home = (0, 0.0, 0)
                    idle = home[0] + P["kappa"] * home[1] / 9.0
                    out.append((g[0] - P["mu"] * idle - 6.25 * home[2], g[8], h, c, g[9], (g[2], g[3], g[4], g[5], g[10])))
                beam = grown[:width]
        out.sort(key=lambda c: -c[0])
        return out

    def home(self, cls: str, x: float, y: float, t: int, bat: float, aboard: float, spare: float,
             dock: float, busy: bool = False) -> tuple | None:
        """(ticks, drain, nfz hits) of the best return to a hub, or None if the drone would be stranded."""
        best, hubs = None, self.hubs
        if busy:
            hubs = sorted(hubs, key=lambda h: math.hypot(h["x"] - x, h["y"] - y))[:2]
        tick = DRONE_SPECS[cls]["base_drain"] + 0.035 * DRONE_SPECS[cls]["max_speed"] + 0.12 * aboard
        for h in hubs:
            n, drain, mults, hits = self.leg(cls, x, y, (h["x"], h["y"], dock), t, aboard)[:4]
            drain += 0.12 * aboard * mults
            later = self.storms[min(HORIZON - 1, t + n - self.t0)]
            risky = any(segment_intersects_circle(x, y, h["x"], h["y"], later[i][0], later[i][1], later[i][2] + 40.0)
                        for i in self.quiet)
            reserve = spare * (P["margin"] + (P["shock"] * drain if risky else 0.0))
            if spare and n:
                reserve = max(reserve, 0.5 * tick)
            cost = n + drain / 9.0 + 30 * hits + self.outage(h["id"], t + n)
            if drain + reserve <= bat and (best is None or cost < best[3]):
                best = (n, drain, hits, cost)
        if best is None:
            if bat > 0.6 * (self.end - t) + 1.0:
                need, hits = self.hover(x, y, t)
                if bat > need + spare * P["margin"]:
                    return 0, 0.0, hits  # the run ends before the battery does
        return best

    def hover(self, x: float, y: float, t: int) -> tuple:
        """(battery needed, nfz hits) to stay airborne at (x, y) from tick t until the run ends."""
        need, hits = 1.0, 0
        for k in range(t, self.end):
            need += 1.44 if self.stormy(x, y, k, 10.0) else 0.6
            if self.closed(x, y, k):
                need, hits = need + 6.0, hits + 1
        return need, hits

    # ---------- decisions ----------
    def decide(self, state: dict) -> list[dict]:
        try:
            return self.plan(state)
        except Exception as exc:  # an uncaught error would lose the whole map
            self.failures.append(f"tick {state['tick']}: {exc!r}")
            return self.safe(state)

    def safe(self, state: dict) -> list[dict]:
        """Fallback without the planner or its forecast: dock at the best hub in reach and charge."""
        acts, t = [], state["tick"]
        zones = [z for z in state["no_fly_zones"] if z["end_tick"] >= t and z["start_tick"] <= t + 10]
        for d in state["drones"]:
            if d["crashed"]:
                continue
            x, y, spec = d["x"], d["y"], DRONE_SPECS[d["drone_class"]]

            def cost(h: dict) -> float:
                crossed = any(segment_intersects_circle(x, y, h["x"], h["y"], z["x"], z["y"], z["radius"]) for z in zones)
                return math.hypot(h["x"] - x, h["y"] - y) + 400.0 * crossed + 200.0 * (h["power_status"] == "OUTAGE")

            def need(h: dict) -> float:
                far = math.hypot(h["x"] - x, h["y"] - y)
                return (spec["base_drain"] + 0.12 * d["payload_weight"]) * math.ceil(far / spec["max_speed"]) + 0.035 * far

            near = min(state["hubs"], key=lambda h: math.hypot(h["x"] - x, h["y"] - y))
            if math.hypot(near["x"] - x, near["y"] - y) <= DOCK:
                if d["battery"] < d["max_battery"] and near["power_status"] != "OUTAGE":
                    acts.append({"type": "CHARGE", "drone_id": d["id"], "hub_id": near["id"], "debug_label": "safe charge"})
                continue
            reachable = [h for h in state["hubs"] if need(h) < d["battery"]]
            if not reachable and d["battery"] > 0.6 * (self.end - t) + 1.0:
                continue  # hovering outlasts the run
            h = min(reachable, key=cost) if reachable else near
            acts.append({"type": "MOVE", "drone_id": d["id"], "x": h["x"], "y": h["y"], "debug_label": "safe return"})
        return acts

    def plan(self, state: dict) -> list[dict]:
        self.forecast(state)
        t = state["tick"]
        self.dark = {}  # hub id: [(first, last tick without power)]
        for b in state["hub_blackouts"]:
            self.dark.setdefault(b["hub_id"], []).append((b["start_tick"], b["end_tick"]))
        hub_at = {h["id"]: h for h in self.hubs}
        self.waiting = {h["id"]: [] for h in self.hubs}
        orders = {}
        for i, o in enumerate(state["orders"]):
            src = hub_at[o["origin_hub_id"]]
            o["val"] = o["base_reward"] * PRIORITY[o["priority"]]
            o["work"] = (o["weight"] + 2.0) * math.hypot(src["x"] - o["x"], src["y"] - o["y"])
            o["at"], o["zone"] = (o["x"], o["y"], 19.0), False
            o["bit"] = 1 << i if o["status"] == "AVAILABLE" else 0
            orders[o["id"]] = o
            if o["bit"]:
                self.waiting[o["hub_id"]].append(o)
        base = len(state["orders"])

        plans = {}  # drone index: [(drone or None for a look-ahead booking, trips)]
        turn = len(state["drones"])
        for i in range(turn):
            i = (i + t) % turn  # a different drone first each tick, so a tight work limit does not always hit the same ones
            d = state["drones"][i]
            if d["crashed"]:
                continue
            cls = d["drone_class"]
            self.zones = [
                {"id": z["id"], "zone": True, "bit": 1 << (base + j), "weight": 0.0,
                 "at": (z["x"], z["y"], d["sensor_radius"] - 8.0), "from": z["active_tick"], "to": z["expire_tick"],
                 "val": 700.0 * P["zone"] * z["hidden_order_count"] / P["total"]}
                for j, z in enumerate(state["recon_zones"])
            ]
            cargo = [orders[c] for c in d["cargo"]]
            found = self.trips(cls, d["x"], d["y"], t, d["battery"], d["payload_weight"], cargo)
            if not found and cargo and self.stranded(d):  # lost either way: at least deliver what is in reach
                found = self.trips(cls, d["x"], d["y"], t, d["battery"], d["payload_weight"], cargo, True)
            plans[i] = [(d, found[:60] + [c for c in found[60:] if not c[1]][:1])]
            direct = next((c for c in found if cargo and c[2] is None), None)
            if direct and self.work <= self.work_limit:
                x, y, tick, bat, aboard = direct[5]
                served = {o["id"] for o in direct[4]}
                ahead = self.trips(cls, x, y, tick, bat, aboard, [o for o in cargo if o["id"] not in served])
                plans[i].append((None, ahead[:40]))
        pilots = [p for i in sorted(plans) for p in plans[i]]
        picks = self.assign([p[1] for p in pilots])
        acts = [(a, trip) for (d, _), trip in zip(pilots, picks) if d and (a := self.act(d, trip))]
        return self.share_pads(acts, state)

    def share_pads(self, acts: list, state: dict) -> list[dict]:
        """At most one CHARGE per pad: the engine serves the emptiest drone first, even if it has nothing to do."""
        battery = {d["id"]: d["battery"] / d["max_battery"] for d in state["drones"]}
        skip = set()
        for h in state["hubs"]:
            ask = [(trip is None, -trip[0] if trip else battery[a["drone_id"]], a["drone_id"])
                   for a, trip in acts if a["type"] == "CHARGE" and a["hub_id"] == h["id"]]
            skip.update(k[2] for k in sorted(ask)[h["charge_pads"]:])
        return [a for a, _ in acts if a["drone_id"] not in skip]

    def assign(self, options: list) -> list:
        """Pick one trip per drone with no order used twice, by shuffled greedy with local re-shuffles."""
        order = sorted(range(len(options)), key=lambda i: -options[i][0][0] if options[i] else 0.0)
        best, best_total = [None] * len(options), -1e9
        for _ in range(P["rounds"]):
            trial = order[:]
            if best_total > -1e9 and len(trial) > 1:
                a = self.rng.randrange(len(trial))
                trial.insert(self.rng.randrange(len(trial)), trial.pop(a))
            used, total, pick = 0, 0.0, [None] * len(options)
            for i in trial:
                for trip in options[i]:
                    if trip[0] <= -P["idle"]:
                        break
                    if not trip[1] & used:
                        pick[i], used, total = trip, used | trip[1], total + trip[0]
                        break
                if pick[i] is None:
                    total -= P["idle"]
            if total >= best_total:
                best, best_total, order = pick, total, trial
        return best

    def refuge(self, d: dict) -> tuple | None:
        """Aim point of the first move to a nearby place where the drone can hover until the run ends, or None."""
        x, y, t, load, bat = d["x"], d["y"], self.t0, d["payload_weight"], d["battery"]
        if bat <= 0.6 * (self.end - t) + 1.0:
            return None
        best = None
        for r in (40.0, 90.0, 150.0):
            for k in range(12):
                qx, qy = x + r * math.cos(k * math.pi / 6), y + r * math.sin(k * math.pi / 6)
                if 0.0 <= qx <= 1000.0 and 0.0 <= qy <= 1000.0:
                    w = self.fly(d["drone_class"], x, y, [(qx, qy, 3.0)], t)
                    if w[0] < 999:
                        need = w[1] + 0.12 * load * w[2] + self.hover(*w[6], t + w[0])[0]
                        if need < bat and (best is None or need < best[0]):
                            best = (need, w[5])
        return best and best[1]

    def stranded(self, d: dict) -> bool:
        """Whether the drone can neither reach a hub nor hover, here or nearby, until the run ends."""
        x, y, t, load, bat = d["x"], d["y"], self.t0, d["payload_weight"], d["battery"]
        ways = (self.leg(d["drone_class"], x, y, (h["x"], h["y"], 24.0), t, load) for h in self.hubs)
        return all(w[1] + 0.12 * load * w[2] > bat for w in ways) and bat <= self.hover(x, y, t)[0] and not self.refuge(d)

    def go_home(self, d: dict) -> dict | None:
        """An airborne drone without a trip: fly to the best hub in reach, or hover while that is better."""
        did, x, y, t, cls = d["id"], d["x"], d["y"], self.t0, d["drone_class"]
        load, bat = d["payload_weight"], d["battery"]
        ways = [(h, self.leg(cls, x, y, (h["x"], h["y"], 24.0), t, load)) for h in self.hubs]
        if did in self.detour:  # detours are redrawn from each position, so the one being flown can drop out
            h, via = self.detour.pop(did)
            ways.append((h, self.fly(cls, x, y, [(*via, 12.0), (h["x"], h["y"], 24.0)], t) + (via,)))

        def need(way: tuple) -> float:
            return way[1][1] + 0.12 * load * way[1][2]

        def cost(way: tuple) -> float:
            n, _, _, hits = way[1][:4]
            return n + need(way) / 9.0 + 30.0 * hits + self.outage(way[0]["id"], t + n)

        reachable = [w for w in ways if need(w) + P["margin"] <= bat]
        best = min(reachable, key=cost) if reachable else min(ways, key=need)
        h, leg = best
        if not reachable and bat > self.hover(x, y, t)[0]:
            return None  # hovering until the end beats the risk of falling short of a hub
        if need(best) > bat and (spot := self.refuge(d)):
            return {"type": "MOVE", "drone_id": did, "x": spot[0], "y": spot[1], "debug_label": "hover aside"}
        if leg[3] and reachable:  # every way crosses a no-fly zone: wait outside if it ends soon
            spent = 0.0
            for k in range(1, 26):
                if self.closed(x, y, t + k - 1) or t + k >= self.end:
                    break
                spent += 1.44 if self.stormy(x, y, t + k - 1, 10.0) else 0.6
                later = self.leg(cls, x, y, (h["x"], h["y"], 24.0), t + k, load)
                if not later[3] and spent + need((h, later)) + P["margin"] <= bat:
                    return None
        if len(leg) > 7:
            self.detour[did] = (h, leg[7])
        return leg[5] and {"type": "MOVE", "drone_id": did, "x": leg[5][0], "y": leg[5][1], "debug_label": "return " + h["id"]}

    def act(self, d: dict, trip: tuple | None) -> dict | None:
        did, x, y, t = d["id"], d["x"], d["y"], self.t0
        cls = d["drone_class"]
        here = next((h for h in self.hubs if math.hypot(h["x"] - x, h["y"] - y) <= DOCK), None)

        def move(q: tuple, label: str) -> dict | None:
            aim = self.leg(cls, x, y, q, t, d["payload_weight"])[5]
            return aim and {"type": "MOVE", "drone_id": did, "x": aim[0], "y": aim[1], "debug_label": label[:32]}

        if trip is not None or here:
            self.detour.pop(did, None)
        if trip is None:
            if here is None:
                return self.go_home(d)
            if d["battery"] < d["max_battery"]:
                return {"type": "CHARGE", "drone_id": did, "hub_id": here["id"], "debug_label": "top up"}
            return None
        _, _, hub, charge, route, _ = trip
        if hub is not None:
            if here is not hub:
                return move((hub["x"], hub["y"], 24.0), "pickup " + hub["id"])
            if charge:
                if d["battery"] >= d["max_battery"]:
                    return None  # full, but waiting for a no-fly zone to end
                return {"type": "CHARGE", "drone_id": did, "hub_id": hub["id"], "debug_label": "charge for trip"}
            new = [o["id"] for o in route if o["bit"] and not o["zone"]]
            if new:
                return {"type": "LOAD", "drone_id": did, "hub_id": hub["id"], "order_ids": new,
                        "debug_label": f"load {len(new)}"}
        nxt = route[0]
        if not nxt["zone"] and math.hypot(nxt["x"] - x, nxt["y"] - y) <= DROP:
            return {"type": "DELIVER", "drone_id": did, "order_id": nxt["id"], "debug_label": "deliver " + nxt["priority"]}
        return move(nxt["at"], ("scan " if nxt["zone"] else "to ") + nxt["id"])
