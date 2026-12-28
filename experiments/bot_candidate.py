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
    "relay_wait": 6.0,  # ticks a relayed order is expected to wait at the second hub
    "relay_cost": 0.3,  # share of the second flight's cost charged to the relay (it is shared with other orders)
    "beam": 3,
    "depth": 3,
    "cap": 10e6,  # planner work allowed per map, about 16 s of CPU on our laptop (limit 30 s)
    "tick_cap": 4e5,  # and per tick, about 0.7 s (limit 2 s)
}
FLEET = ["RUNNER", "SCOUT", "HEAVY", "RUNNER", "SCOUT", "RUNNER", "SCOUT", "RUNNER", "SCOUT"]  # one Heavy: they hog pads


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
        self.classes = sorted({d["drone_class"] for d in config["drones"]})
        self.second: dict = {}  # (order id, hub id): cheapest second flight of a relay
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
        return draft

    # ---------- forecast ----------
    def forecast(self, state: dict) -> None:
        t0 = self.t0 = state["tick"]
        # allowance so far: grows with the clock, with 60 ticks' worth up front for busy starts
        self.work_limit = min(self.work + P["tick_cap"], P["cap"] * (t0 + 60) / (self.end + 60))
        self.nfz = state["no_fly_zones"]
        self.quiet = [i for i, s in enumerate(state["storms"]) if s["id"] not in self.surge_start]
        for s in state["storms"]:
            if s["surge_status"] == "WARNING" and self.surge_start.get(s["id"], -99) < t0 - 10:
                self.surge_start[s["id"]] = t0 + 10
            elif s["surge_status"] == "SURGE":
                self.surge_start.setdefault(s["id"], t0)  # surging with no warning seen, e.g. at tick 0
        sig = (
            tuple(w["tick"] for w in state["wind_forecast"][-1:]),
            tuple(z["id"] for z in self.nfz),
            tuple(s["surge_status"] for s in state["storms"]),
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
                    if o["surge_status"] != "CALM":
                        # shortcut: surge end is not observable in advance, so assume it persists
                        ramp = min(1.0, max(0.0, (t - self.surge_start[o["id"]]) / 5.0))
                        s[4] = max(o["radius"], o["base_radius"] + ramp * (o["target_radius"] - o["base_radius"]))
            self.wind.append((0.35 * wind[0], 0.35 * wind[1]))
            self.storms.append([(s[0], s[1], s[4]) for s in storms])
        self.calm = [1] * HORIZON  # ticks until the wind next changes
        for k in range(HORIZON - 2, -1, -1):
            if self.wind[k] == self.wind[k + 1]:
                self.calm[k] = self.calm[k + 1] + 1

    # ---------- flight ----------
    def fly(self, cls: str, x: float, y: float, path: list, t: int) -> tuple:
        """Simulate flying through path [(x, y, radius)]: (ticks, drain, storm-weighted ticks, nfz hits, hazard, aim)."""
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
                self.work += 1
                if k >= HORIZON:
                    return 999, 999.0, 999.0, 9, None, aim
                wx, wy = self.wind[k]
                ex, ey = dx / dist, dy / dist
                v, near = vmax, []
                for c in self.storms[k]:
                    gap = math.hypot(x - c[0], y - c[1]) - c[2]
                    if gap <= 0.0:
                        v = vmax * 0.55
                    if gap <= 52.0:  # farther than any drone moves in a tick
                        near.append(c)
                zones = []
                for z in self.nfz:
                    gap = math.hypot(x - z["x"], y - z["y"]) - z["radius"]
                    if gap <= 52.0 and z["start_tick"] <= t + n <= z["end_tick"]:
                        zones.append((z["x"], z["y"], z["radius"]))
                        if gap <= 0.0:
                            v *= 0.5
                cross = wx * ey - wy * ex
                ground = wx * ex + wy * ey + math.sqrt(max(1.0, v * v - cross * cross))
                step = min(dist - r + 0.01, ground)
                nx, ny = x + ex * step, y + ey * step
                if aim is None:
                    aim = (min(1000.0, max(0.0, nx - wx)), min(1000.0, max(0.0, ny - wy)))
                mult = 1.0
                for c in near:
                    if segment_intersects_circle(x, y, nx, ny, c[0], c[1], c[2] + 1.0):
                        mult, hazard = 2.4, hazard or c
                for c in zones:
                    if segment_intersects_circle(x, y, nx, ny, c[0], c[1], c[2] + 1.0):
                        hits, drain, hazard = hits + 1, drain + 6.0, c
                drain += mult * (base + 0.035 * step)
                if drain > spec["max_battery"]:
                    return 999, 999.0, 999.0, 9, hazard, aim
                mults += mult
                n += 1
                x, y = nx, ny
        return n, drain, mults, hits, hazard, aim

    def clear(self, cls: str, x: float, y: float, q: tuple, t: int) -> tuple | None:
        """Closed-form fly() for a direct flight, or None if a hazard might be near it."""
        spec, k = DRONE_SPECS[cls], t - self.t0
        dx, dy = q[0] - x, q[1] - y
        dist = math.hypot(dx, dy)
        left = dist - q[2] + 0.01
        if dist <= q[2]:
            return 0, 0.0, 0.0, 0, None, None
        ex, ey, v2, n, aim = dx / dist, dy / dist, spec["max_speed"] ** 2, 0, None
        while left > 0.0:
            if k + n >= HORIZON:
                return None
            wx, wy = self.wind[k + n]
            cross = wx * ey - wy * ex
            ground = wx * ex + wy * ey + math.sqrt(v2 - cross * cross)
            step = min(left, ground)
            aim = aim or (x + ex * step - wx, y + ey * step - wy)
            hops = max(1, min(math.ceil(left / ground), self.calm[k + n]))
            left -= hops * ground
            n += hops
        if not (0.0 <= aim[0] <= 1000.0 and 0.0 <= aim[1] <= 1000.0):
            return None
        last = min(HORIZON - 1, k + n)
        for a, b in zip(self.storms[k], self.storms[last]):
            reach = max(a[2], b[2]) + math.hypot(a[0] - b[0], a[1] - b[1]) + 10.0
            if segment_intersects_circle(x, y, q[0], q[1], a[0], a[1], reach):
                return None
        for z in self.nfz:
            if z["start_tick"] <= t + n and t <= z["end_tick"]:
                if segment_intersects_circle(x, y, q[0], q[1], z["x"], z["y"], z["radius"] + 2.0):
                    return None
        return n, n * spec["base_drain"] + 0.035 * (dist - q[2]), float(n), 0, None, aim

    def leg(self, cls: str, x: float, y: float, q: tuple, t: int) -> tuple:
        """Best of the direct flight and detours around the hazard it meets; a detour adds its waypoint at the end."""
        key = (cls, x, y, q, t)
        if key in self.legs:
            return self.legs[key]
        best = self.clear(cls, x, y, q, t) or self.fly(cls, x, y, [q], t)
        if best[4]:
            cx, cy, cr = best[4]
            d = max(1.0, math.hypot(q[0] - x, q[1] - y))
            ux, uy = (q[1] - y) / d, (x - q[0]) / d
            cost = best[0] + best[1] / 9.0 + 40.0 * best[3]
            for off in (1.15, 1.5, -1.15, -1.5):
                wx, wy = cx + ux * cr * off, cy + uy * cr * off
                if 0.0 <= wx <= 1000.0 and 0.0 <= wy <= 1000.0:
                    alt = self.fly(cls, x, y, [(wx, wy, 12.0), q], t)
                    alt_cost = alt[0] + alt[1] / 9.0 + 40.0 * alt[3]
                    if alt_cost < cost - 0.1:
                        best, cost = alt + ((wx, wy),), alt_cost
        self.legs[key] = best
        return best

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

    def trips(self, cls: str, x: float, y: float, t: int, bat: float, load: float, cargo: list) -> list:
        """Candidate trips [(points, order bitmask, hub or None, charge ticks, route, end state)]."""
        spec, out, now = DRONE_SPECS[cls], [], t
        cap, full = spec["max_payload"], spec["max_battery"]
        depth, width, waits, waiting = P["depth"], P["beam"], (0, 2, 4, 7, 11), self.waiting
        if self.work > self.work_limit:  # over budget: one stop ahead, fewer charging times, best 12 orders per hub
            depth, width, waits = 1, 1, (0, 7)
            waiting = {h: sorted(os, key=lambda o: -o["val"])[:12] for h, os in waiting.items()}
        starts = [(None, 0, x, y, t, bat, cargo + self.zones, 0.0)]
        for h in self.hubs:
            q = (h["x"], h["y"], 24.0)
            n, drain, mults, hits = self.leg(cls, x, y, q, t)[:4]
            b = bat - drain - 0.12 * load * mults
            if b < P["margin"] * (n > 0) or t + n >= self.end:
                continue
            room = cap - load
            pool = cargo + [o for o in waiting[h["id"]] if o["weight"] <= room + 1e-6] + self.zones
            hx, hy = (x, y) if n == 0 else (h["x"], h["y"])
            dark = self.dark.get(h["id"])
            lit = not (dark and dark[0] <= t + n <= dark[1])
            for c in waits if lit else (0,):
                if c and b + 9.0 * (c - 2) >= full:
                    break
                starts.append((h, c, hx, hy, t + n + c, min(full, b + 9.0 * c), pool, 6.25 * hits))
        for h, c, sx, sy, t1, b1, pool, lost in starts:
            t_load = t1
            go = t1 + (h is not None)
            spare = 1.0 if h else 0.2  # a drone already on its way must not abort at the doorstep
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
                        n, drain, mults, hits = self.leg(cls, px, py, o["at"], pt)[:4]
                        td = pt + n
                        if o["zone"]:
                            gain, stop = (o["val"] if o["from"] <= td <= o["to"] else -1.0), 0
                        else:
                            gain, stop = self.value(o, td, t_load), 1
                            sx_, sy_ = o["at"][:2] if n else (px, py)
                            if any(z["start_tick"] <= td <= z["end_tick"]
                                   and math.hypot(sx_ - z["x"], sy_ - z["y"]) <= z["radius"] for z in self.nfz):
                                hits, drain = hits + 1, drain + 6.0  # the delivery tick is inside the zone too
                        if gain <= 0.0:
                            continue
                        extra = o["weight"] if fresh_load else 0.0  # was aboard since the hub, so earlier legs pay too
                        used = drain + 0.12 * ((aboard + extra) * mults + extra * ms) + 0.3 * stop
                        nb = pb - used
                        if nb < P["margin"] * spare:
                            continue
                        np_ = pts + gain - 6.25 * hits - P["drain"] * used
                        ex, ey = (o["at"][0], o["at"][1]) if n else (px, py)
                        cost = P["mu"] * (td + stop - now + P["kappa"] * (bat - nb) / 9.0)
                        grown.append((np_ - cost, np_, ex, ey, td + stop, nb, ms + mults,
                                      w + extra, mask | o["bit"], route + (o,), aboard + extra - o["weight"], (px, py)))
                if not grown:
                    break
                grown.sort(key=lambda g: -g[0])
                for g in grown[:25]:
                    # cargo's delivery circle already reached: (x, y) is exact, so no edge allowance on the way home
                    doorstep = h is None and (g[2], g[3]) == (x, y) and not g[9][-1]["zone"]
                    dx, dy, dock = g[2], g[3], 24.0 if doorstep else 5.0
                    storms = self.storms[min(HORIZON - 1, g[4] - self.t0)]
                    if dock == 5.0 and not g[9][-1]["zone"] and any(
                            math.hypot(dx - a, dy - b) <= r + 19.0 for a, b, r in storms):
                        # a storm makes the last 19 units far dearer than the docking allowance: leave from the real drop point
                        far = math.hypot(g[11][0] - dx, g[11][1] - dy)
                        if far > 0.0:
                            f = min(1.0, 19.0 / far)
                            dx, dy, dock = dx + (g[11][0] - dx) * f, dy + (g[11][1] - dy) * f, 24.0
                    # no reserve at the doorstep: leaving with the cargo still aboard is no safer than dropping it first
                    home = self.home(cls, dx, dy, g[4], g[5], g[10], 0.0 if doorstep else spare, dock)
                    if home is None:
                        continue
                    idle = home[0] + P["kappa"] * home[1] / 9.0
                    out.append((g[0] - P["mu"] * idle - 6.25 * home[2], g[8], h, c, g[9], (g[2], g[3], g[4], g[5])))
                beam = grown[:width]
            if depth > 1:
                self.relays(cls, starts_at=(h, c, sx, sy, go, b1, lost), pool=pool, load=load, now=now, bat=bat, out=out)
        out.sort(key=lambda c: -c[0])
        return out

    def relays(self, cls: str, starts_at: tuple, pool: list, load: float, now: int, bat: float, out: list) -> None:
        """Add trips that carry orders to a hub nearer their drops, where a charged drone (or this one) finishes the job."""
        h, c, x, y, go, b, lost = starts_at
        for hub in self.hubs:
            if hub is h:
                continue
            found = []
            for o in pool:
                self.work += 1
                # only orders no drone can fly directly; once dropped they can be, so they never bounce between hubs
                if not o["zone"] and self.finish(o, self.at[o["hub_id"]])[0] == 999 and self.finish(o, hub)[0] < 999:
                    found.append(o)
            if not found:
                continue
            n, drain, mults, hits = self.leg(cls, x, y, (hub["x"], hub["y"], 24.0), go)[:4]
            t = go + n
            ranked = []
            for o in found:
                fly, cost = self.finish(o, hub)
                gain = self.value(o, int(t + P["relay_wait"] + fly), go) - P["relay_cost"] * P["mu"] * cost
                if gain > 0.0:
                    ranked.append((gain / (o["weight"] if o["bit"] else 0.1), gain, o))
            ranked.sort(key=lambda r: -r[0])
            room, picked, points = DRONE_SPECS[cls]["max_payload"] - load, [], 0.0
            for _, gain, o in ranked:
                if o["bit"]:
                    if o["weight"] > room + 1e-6:
                        continue
                    room -= o["weight"]
                picked.append(o)
                points += gain
            used = drain + 0.12 * (DRONE_SPECS[cls]["max_payload"] - room) * mults
            if not picked or b - used < P["margin"] * (n > 0) or t + 1 >= self.end:
                continue
            points -= 6.25 * hits + lost + P["drain"] * used
            points -= P["mu"] * (t + 1 - now + P["kappa"] * (bat - b + used) / 9.0)
            mask = 0
            for o in picked:
                mask |= o["bit"]
            out.append((points, mask, h, c, tuple(picked), (hub["x"], hub["y"], t + 1, b - used), hub))

    def finish(self, o: dict, hub: dict) -> tuple:
        """(ticks to the drop, ticks out and back plus recharge) of the best calm-weather flight from hub, 999 if none."""
        key = (o["id"], hub["id"])
        if key not in self.second:
            out = max(0.0, math.hypot(hub["x"] - o["x"], hub["y"] - o["y"]) - 19.0)
            back = max(0.0, min(math.hypot(k["x"] - o["x"], k["y"] - o["y"]) for k in self.hubs) - 5.0)
            best = (999, 999.0)
            for cls in self.classes:
                spec = DRONE_SPECS[cls]
                n, m = math.ceil(out / spec["max_speed"]), math.ceil(back / spec["max_speed"])
                used = (n + m) * spec["base_drain"] + 0.035 * (out + back) + 0.12 * o["weight"] * n
                if o["weight"] <= spec["max_payload"] and used + 2 * P["margin"] <= spec["max_battery"]:
                    best = min(best, (n, n + m + 2 + used / 9.0))
            self.second[key] = best
        return self.second[key]

    def home(self, cls: str, x: float, y: float, t: int, bat: float, aboard: float, spare: float,
             dock: float) -> tuple | None:
        """(ticks, drain) of the best return to a hub, or None if the drone would be stranded."""
        best = None
        for h in self.hubs:
            # drones drop from the edge of the delivery circle, up to 19 units farther out than (x, y)
            n, drain, mults, hits = self.leg(cls, x, y, (h["x"], h["y"], dock), t)[:4]
            drain += 0.12 * aboard * mults
            later = self.storms[min(HORIZON - 1, t + n - self.t0)]
            risky = any(segment_intersects_circle(x, y, h["x"], h["y"], later[i][0], later[i][1], later[i][2] + 40.0)
                        for i in self.quiet)
            reserve = spare * (P["margin"] + (P["shock"] * drain if risky else 0.0))
            dark = self.dark.get(h["id"])
            wait = dark[1] - t - n if dark and dark[0] <= t + n <= dark[1] else 0
            if drain + reserve <= bat and (best is None or n + drain / 9.0 + 30 * hits + wait < best[3]):
                best = (n, drain, hits, n + drain / 9.0 + 30 * hits + wait)
        if best is None and bat > 1.5 * (self.end - t) + 1.0 and bat > self.hover(x, y, t):
            return 0, 0.0, 0  # the run ends before the battery does
        return best

    def hover(self, x: float, y: float, start: int) -> float:
        """Battery needed to stay airborne at (x, y) from tick start until the run ends."""
        need = 1.0
        for t in range(start, self.end):
            storms = self.storms[min(t - self.t0, HORIZON - 1)]
            need += 0.6 * (2.4 if any(math.hypot(x - a, y - b) <= r + 10.0 for a, b, r in storms) else 1.0)
            need += 6.0 * any(z["start_tick"] <= t <= z["end_tick"]
                              and math.hypot(x - z["x"], y - z["y"]) <= z["radius"] for z in self.nfz)
        return need

    # ---------- decisions ----------
    def decide(self, state: dict) -> list[dict]:
        try:
            return self.plan(state)
        except Exception as exc:  # an uncaught error would lose the whole map
            self.failures.append(f"tick {state['tick']}: {exc!r}")
            return self.safe(state)

    def safe(self, state: dict) -> list[dict]:
        """Fallback without the planner: dock at the nearest hub and charge."""
        acts = []
        for d in state["drones"]:
            if d["crashed"]:
                continue
            h = min(state["hubs"], key=lambda h: math.hypot(h["x"] - d["x"], h["y"] - d["y"]))
            if math.hypot(h["x"] - d["x"], h["y"] - d["y"]) > 24.9:
                acts.append({"type": "MOVE", "drone_id": d["id"], "x": h["x"], "y": h["y"], "debug_label": "safe return"})
            elif d["battery"] < d["max_battery"]:
                acts.append({"type": "CHARGE", "drone_id": d["id"], "hub_id": h["id"], "debug_label": "safe charge"})
        return acts

    def plan(self, state: dict) -> list[dict]:
        self.forecast(state)
        t = state["tick"]
        self.dark = {b["hub_id"]: (b["start_tick"], b["end_tick"]) for b in state["hub_blackouts"]}
        hub_at = self.at = {h["id"]: h for h in self.hubs}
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

        pilots = []  # (drone or None for a look-ahead booking, trips)
        for d in state["drones"]:
            if d["crashed"]:
                continue
            cls = d["drone_class"]
            self.zones = [
                {"id": z["id"], "zone": True, "bit": 1 << (base + i), "weight": 0.0,
                 "at": (z["x"], z["y"], d["sensor_radius"] - 8.0), "from": z["active_tick"], "to": z["expire_tick"],
                 "val": 700.0 * P["zone"] * z["hidden_order_count"] / P["total"]}
                for i, z in enumerate(state["recon_zones"])
            ]
            cargo = [orders[c] for c in d["cargo"]]
            found = self.trips(cls, d["x"], d["y"], t, d["battery"], d["payload_weight"], cargo)
            pilots.append((d, found[:60] + [c for c in found[60:] if not c[1]][:1]))
            direct = next((c for c in found if cargo and c[2] is None), None)
            if direct:
                ahead = self.trips(cls, *direct[5], 0.0, [])
                pilots.append((None, ahead[:40]))
        return [a for (d, _), trip in zip(pilots, self.assign([p[1] for p in pilots])) if d and (a := self.act(d, trip))]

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

    def act(self, d: dict, trip: tuple | None) -> dict | None:
        did, x, y, t = d["id"], d["x"], d["y"], self.t0
        cls = d["drone_class"]
        here = next((h for h in self.hubs if math.hypot(h["x"] - x, h["y"] - y) <= 24.9), None)

        def move(q: tuple, label: str) -> dict | None:
            aim = self.leg(cls, x, y, q, t)[5]
            return aim and {"type": "MOVE", "drone_id": did, "x": aim[0], "y": aim[1], "debug_label": label[:32]}

        if trip is not None or here:
            self.detour.pop(did, None)
        if trip is None:
            if here is None:
                ways = [(h, self.leg(cls, x, y, (h["x"], h["y"], 24.0), t)) for h in self.hubs]
                if did in self.detour:  # detours are redrawn from each position, so the one being flown can drop out
                    h, via = self.detour[did]
                    ways.append((h, self.fly(cls, x, y, [(*via, 12.0), (h["x"], h["y"], 24.0)], t) + (via,)))

                def need(way: tuple) -> float:
                    return way[1][1] + 0.12 * d["payload_weight"] * way[1][2]

                h, leg = best = min(ways, key=need)
                self.detour.pop(did, None)
                if len(leg) > 6:
                    self.detour[did] = (h, leg[6])
                if need(best) > d["battery"] and d["battery"] > self.hover(x, y, t):
                    return None  # hovering until the end beats crashing short of a hub
                return leg[5] and {"type": "MOVE", "drone_id": did, "x": leg[5][0], "y": leg[5][1],
                                   "debug_label": "return " + h["id"]}
            if d["battery"] < d["max_battery"]:
                return {"type": "CHARGE", "drone_id": did, "hub_id": here["id"], "debug_label": "top up"}
            return None
        hub, charge, route = trip[2:5]
        if hub is not None:
            if here is not hub:
                return move((hub["x"], hub["y"], 24.0), "pickup " + hub["id"])
            if charge and d["battery"] < d["max_battery"]:
                return {"type": "CHARGE", "drone_id": did, "hub_id": hub["id"], "debug_label": "charge for trip"}
            new = [o["id"] for o in route if o["bit"] and not o["zone"]]
            if new:
                return {"type": "LOAD", "drone_id": did, "hub_id": hub["id"], "order_ids": new,
                        "debug_label": f"load {len(new)}"}
        if len(trip) > 6:  # relay
            to = trip[6]
            if here is to:
                return {"type": "UNLOAD", "drone_id": did, "hub_id": to["id"], "order_ids": [o["id"] for o in route],
                        "debug_label": f"relay drop {len(route)}"}
            return move((to["x"], to["y"], 24.0), "relay to " + to["id"])
        nxt = route[0]
        if not nxt["zone"] and math.hypot(nxt["x"] - x, nxt["y"] - y) <= 19.9:
            return {"type": "DELIVER", "drone_id": did, "order_id": nxt["id"], "debug_label": "deliver " + nxt["priority"]}
        return move(nxt["at"], ("scan " if nxt["zone"] else "to ") + nxt["id"])
