"""Build the 30 test maps: hand-placed hubs and hazards, seeded orders. Same code, same files.

python3 tests/hidden_maps/generate.py
"""
from __future__ import annotations

import json
import math
import random
from concurrent.futures import ProcessPoolExecutor

from check_maps import HERE, ROOT, prove, prove_hidden
from skyfleet.helpers import DRONE_SPECS

VALLEY, ISLANDS, GALE, FRONTIER, CITY = "valley", "archipelago", "coastal_gale", "mountain_frontier", "urban_night"


def storm(x, y, vx, vy, radius, *surges):
    """surges: (start, end, radius)."""
    return {"x": x, "y": y, "vx": vx, "vy": vy, "radius": radius, "surges": [
        {"warn_tick": a - 10, "start_tick": a, "end_tick": b, "surge_radius": float(r)} for a, b, r in surges]}


def area(share, hub, x, y, spread):
    """Orders from one hub (or "near": the closest one) scattered around a point."""
    return {"share": share, "hub": hub, "at": (x, y, spread)}


def ring(share, hub, low=130, high=430):
    """Orders from one hub in every direction."""
    return {"share": share, "hub": hub, "ring": (low, high)}


# Fields: hubs (name, x, y, pads); wind (tick, vx, vy); nfz (x, y, radius, start, end); blackouts (hub, start, end);
# recon (x, y, active, expire, hidden orders, origin hub, how far they lie from the zone centre);
# mix = shares of STANDARD, URGENT, CRITICAL; light = share of 1-4 kg orders; perish = share of URGENT/CRITICAL
# that is perishable; rush = (centre tick, spread, share of orders); tight = ticks taken off every deadline.
MAPS = [
    dict(name="Twin Rivers", group="balanced", level="easy", biome=VALLEY, budget=1100, orders=145,
         text="Three well-equipped hubs, one slow storm and one closure in the middle.",
         tags=["mixed priorities", "single storm", "single NFZ"],
         hubs=[("West Mill", 230, 330, 3), ("East Mill", 760, 350, 3), ("South Ferry", 500, 760, 3)],
         storms=[storm(480, 180, 1.6, 1.4, 72, (110, 150, 98))],
         wind=[(0, 6, -3), (80, -7, 4), (165, 5, 6)], nfz=[(500, 480, 75, 80, 140)],
         demand=[ring(1, "H1"), ring(1, "H2"), ring(1, "H3")]),
    dict(name="Harbor Loop", group="balanced", level="easy", biome=ISLANDS, budget=1100, orders=150,
         text="Four hubs around a bay with short hops, a drifting storm and a small recon sector.",
         tags=["short hops", "recon zone", "single storm"],
         hubs=[("North Quay", 500, 190, 3), ("East Quay", 810, 500, 2), ("South Quay", 500, 810, 3), ("West Quay", 190, 500, 2)],
         storms=[storm(500, 500, -1.9, 1.2, 75)],
         wind=[(0, -8, 5), (70, 9, 3), (150, -6, -8)], nfz=[(330, 330, 70, 60, 120)],
         recon=[(700, 700, 30, 190, 6, "H3", 60)],
         demand=[ring(1, "H1", 130, 380), ring(1, "H2", 130, 380), ring(1, "H3", 130, 380), ring(1, "H4", 130, 380)]),
    dict(name="Crossroads", group="balanced", level="medium", biome=VALLEY, budget=1000, orders=165,
         text="A busy central hub, two outer hubs, a closure on the east road and a short central blackout.",
         tags=["central hub blackout", "NFZ on a main route", "storm surge", "recon zone"],
         hubs=[("Junction", 500, 500, 3), ("North Gate", 250, 170, 2), ("South Gate", 780, 820, 2)],
         storms=[storm(780, 300, -2.2, 1.5, 78, (70, 115, 106))],
         wind=[(0, 10, 5), (60, -9, 9), (125, 11, -6), (185, -10, -4)], nfz=[(680, 560, 80, 50, 115)],
         blackouts=[("H1", 130, 170)], recon=[(180, 780, 25, 180, 6, "H1", 70)],
         demand=[ring(2, "H1", 130, 430), ring(1, "H2"), ring(1, "H3")]),
    dict(name="Night Shift", group="balanced", level="hard", biome=CITY, budget=900, orders=175,
         text="A small fleet for the demand, two storms, two closures, one blackout, and a lot of perishable cargo.",
         tags=["tight budget", "two storms", "two NFZs", "blackout", "perishables"],
         hubs=[("Old Town", 210, 700, 2), ("Market", 480, 330, 2), ("Airport", 830, 640, 2)],
         storms=[storm(350, 520, 2.3, -1.6, 80, (60, 105, 112)), storm(700, 850, -1.7, -2.4, 74)],
         wind=[(0, -11, 7), (55, 12, 8), (110, -13, -6), (170, 9, -11)],
         nfz=[(620, 500, 78, 45, 105), (330, 860, 70, 130, 195)], blackouts=[("H2", 95, 140)],
         recon=[(860, 200, 40, 185, 7, "H2", 70)], mix=(0.38, 0.36, 0.26), perish=0.65,
         demand=[ring(1, "H1"), ring(1.3, "H2"), ring(1, "H3")]),
    dict(name="Sea Breeze Front", group="weather", level="medium", biome=GALE, budget=1050, orders=160,
         text="Wind up to 20 that turns around four times and drags two storms back and forth over the coast road.",
         tags=["strong wind", "wind reversals", "storms change direction"],
         hubs=[("Lighthouse", 170, 520, 3), ("Marina", 500, 260, 2), ("Pier Nine", 820, 560, 3)],
         storms=[storm(330, 380, 1.0, 0.4, 80, (90, 130, 108)), storm(660, 700, -0.8, -0.5, 76)],
         wind=[(0, 18, 3), (45, -19, 4), (95, 20, -2), (145, -18, -7), (195, 17, 8)], nfz=[(500, 520, 72, 100, 160)],
         demand=[ring(1, "H1"), ring(1, "H2"), ring(1, "H3")]),
    dict(name="Pincer Fronts", group="weather", level="hard", biome=GALE, budget=950, orders=170,
         text="Two storm fronts close on the central hub from both sides and surge one after the other.",
         tags=["storms meet at the main hub", "back-to-back surges", "crosswind"],
         hubs=[("Centre Base", 500, 480, 3), ("North Base", 520, 130, 2), ("South Base", 470, 860, 2)],
         storms=[storm(120, 470, 3.2, 0.3, 84, (55, 100, 122)), storm(890, 520, -3.1, -0.4, 84, (100, 145, 122))],
         wind=[(0, 3, 14), (65, -4, -16), (120, 5, 17), (180, -14, -6)], nfz=[(740, 330, 76, 60, 125)],
         recon=[(150, 180, 30, 180, 6, "H2", 70)],
         demand=[ring(1.6, "H1", 140, 430), ring(1, "H2"), ring(1, "H3")]),
    dict(name="Cyclone Season", group="weather", level="extreme", biome=GALE, budget=900, orders=180,
         text="Three storms, five surges and wind around 21 that keeps changing direction.",
         tags=["three storms", "repeated surges", "extreme wind", "weather adaptation"],
         hubs=[("Reef", 190, 230, 2), ("Atoll", 790, 270, 2), ("Cay", 250, 780, 2), ("Point", 780, 790, 1)],
         storms=[storm(480, 300, 2.6, 1.9, 86, (40, 80, 124), (150, 190, 130)),
                 storm(300, 560, -1.8, 2.2, 82, (70, 115, 120)),
                 storm(720, 560, -2.5, -1.6, 88, (100, 140, 128), (175, 215, 122))],
         wind=[(0, 19, -9), (40, -21, 6), (85, 14, 17), (130, -20, -10), (175, 21, 5), (215, -15, 14)],
         nfz=[(500, 500, 85, 60, 120)], recon=[(500, 880, 30, 175, 6, "H3", 65)], mix=(0.38, 0.36, 0.26),
         demand=[ring(1, "H1"), ring(1, "H2"), ring(1, "H3"), ring(0.8, "H4")]),
    dict(name="Long Haul", group="geography", level="medium", biome=FRONTIER, budget=1050, orders=150,
         text="All hubs are in the west and most customers in the east. A lone relay post stands half way.",
         tags=["long distances", "recharge stops", "relay post"],
         hubs=[("West Yard", 130, 260, 3), ("South Yard", 160, 740, 3), ("Halfway Post", 530, 490, 3)],
         storms=[storm(430, 250, 1.5, 1.8, 74, (100, 140, 102))],
         wind=[(0, -9, 3), (85, 10, -4), (165, -8, 6)], nfz=[(360, 620, 72, 70, 130)], grace=6,
         demand=[area(1.5, "H1", 780, 300, 110), area(1.5, "H2", 780, 720, 110), area(1, "H3", 830, 500, 100),
                 ring(0.6, "H1"), ring(0.6, "H2")]),
    dict(name="Four Corners", group="geography", level="hard", biome=VALLEY, budget=950, orders=165,
         text="Hubs sit in the corners, the customers in the middle, and the middle is where the hazards are.",
         tags=["central demand cluster", "hazards over the cluster", "long approach"],
         hubs=[("NW Depot", 110, 120, 2), ("NE Depot", 890, 130, 2), ("SW Depot", 120, 880, 1), ("SE Depot", 880, 870, 2)],
         storms=[storm(560, 420, -1.2, 1.4, 80, (80, 125, 112))],
         wind=[(0, 11, 8), (70, -12, 6), (140, 7, -13), (195, -10, -8)],
         nfz=[(460, 540, 85, 40, 100), (580, 460, 80, 130, 190)], recon=[(500, 200, 30, 180, 7, "H1", 60)], grace=4,
         demand=[area(1, "H1", 430, 430, 120), area(1, "H2", 580, 420, 120), area(0.8, "H3", 420, 590, 120),
                 area(1, "H4", 590, 580, 120)]),
    dict(name="Broken Archipelago", group="geography", level="extreme", biome=ISLANDS, budget=900, orders=165,
         text="Five scattered hubs, four of them with one pad. The best-stocked hub is farthest from its customers.",
         tags=["one-pad hubs", "demand far from the main hub", "routing"],
         hubs=[("Mainland", 90, 500, 3), ("Skerry", 360, 170, 1), ("Holm", 420, 830, 1), ("Stack", 670, 480, 1),
               ("Far Isle", 910, 190, 1)],
         storms=[storm(520, 330, 2.0, 1.7, 80, (65, 110, 114)), storm(560, 720, 1.4, -2.0, 76)],
         wind=[(0, -13, 6), (60, 14, 9), (120, -15, -5), (180, 10, -12)],
         nfz=[(270, 470, 78, 50, 115), (790, 350, 72, 120, 180)], blackouts=[("H4", 100, 145)],
         recon=[(870, 820, 35, 185, 7, "H4", 60)], grace=6,
         demand=[area(1.6, "H1", 640, 640, 130), area(1.2, "H1", 560, 300, 120), ring(0.6, "H2"), ring(0.6, "H3"),
                 ring(0.8, "H4"), area(0.6, "H5", 700, 180, 90)]),
    dict(name="Rolling Brownout", group="power", level="medium", biome=CITY, budget=1000, orders=160,
         text="The power fails at one hub after another, so the charging plan has to move with it.",
         tags=["three rolling blackouts", "charging elsewhere"],
         hubs=[("Grid A", 240, 260, 2), ("Grid B", 750, 280, 2), ("Grid C", 500, 740, 3)],
         storms=[storm(500, 420, 1.7, -1.8, 74)],
         wind=[(0, 8, -6), (75, -9, -7), (155, 10, 5)], nfz=[(500, 200, 70, 95, 155)],
         blackouts=[("H1", 45, 90), ("H2", 95, 140), ("H3", 145, 190)],
         demand=[ring(1, "H1"), ring(1, "H2"), ring(1, "H3")]),
    dict(name="One Pad Town", group="power", level="hard", biome=CITY, budget=950, orders=170,
         text="Three pads for the whole fleet, long legs that empty the battery, and the busiest pad goes dark twice.",
         tags=["pad queues", "repeated blackout", "battery planning"],
         hubs=[("Plug One", 260, 520, 1), ("Plug Two", 700, 230, 1), ("Plug Three", 720, 800, 1)],
         storms=[storm(480, 560, 1.9, 1.6, 78, (120, 160, 106))],
         wind=[(0, -10, -8), (60, 12, -5), (130, -11, 9), (190, 8, 10)], nfz=[(470, 380, 76, 55, 120)],
         blackouts=[("H1", 60, 100), ("H1", 150, 190), ("H2", 105, 145)],
         recon=[(130, 150, 30, 185, 6, "H1", 65)],
         demand=[ring(1.4, "H1", 200, 440), ring(1, "H2", 200, 440), ring(1, "H3", 200, 440)]),
    dict(name="Rush Hour", group="demand", level="medium", biome=CITY, budget=1050, orders=205,
         text="The maximum number of orders, most of them in two rush hours. Not everything can be served.",
         tags=["205 orders", "two demand peaks", "order selection"],
         hubs=[("Uptown", 300, 250, 3), ("Downtown", 560, 560, 3), ("Harbour", 820, 260, 2), ("Suburb", 250, 800, 2)],
         storms=[storm(700, 740, -1.8, -1.5, 75)],
         wind=[(0, 7, 7), (80, -9, 5), (160, 8, -8)], nfz=[(560, 330, 72, 85, 145)], rush=[(50, 14, 0.35), (145, 14, 0.35)],
         demand=[ring(1, "H1", 130, 380), ring(1.5, "H2", 130, 380), ring(0.8, "H3", 130, 380), ring(0.8, "H4", 130, 380)]),
    dict(name="Bulk Freight", group="demand", level="hard", biome=FRONTIER, budget=900, orders=195,
         text="Heavy pallets up to 14 kg and a small budget. Scouts can lift only a few of them.",
         tags=["heavy cargo", "fleet choice", "tight budget", "195 orders"],
         hubs=[("Quarry", 220, 420, 2), ("Sawmill", 620, 200, 2), ("Foundry", 700, 760, 2)],
         storms=[storm(430, 640, 2.1, -1.5, 78, (85, 130, 110))],
         wind=[(0, 9, -9), (65, -11, -4), (135, 12, 7), (195, -8, 9)], nfz=[(480, 440, 80, 60, 125)],
         blackouts=[("H3", 110, 150)], light=0.12, heaviest=14.0,
         demand=[ring(1, "H1", 130, 400), ring(1, "H2", 130, 400), ring(1, "H3", 130, 400)]),
    dict(name="Quiet Survey", group="recon", level="easy", biome=VALLEY, budget=1100, orders=150,
         text="Calm weather and two open recon sectors near the hubs. Scouting early pays.",
         tags=["two recon zones", "light weather"],
         hubs=[("Camp Alder", 260, 600, 3), ("Camp Birch", 560, 240, 3), ("Camp Cedar", 780, 700, 3)],
         storms=[storm(150, 180, 1.4, 1.0, 70)],
         wind=[(0, 5, 4), (100, -6, 3), (180, 4, -5)], nfz=[(480, 480, 70, 110, 170)],
         recon=[(250, 330, 20, 185, 8, "H1", 65), (800, 430, 20, 185, 8, "H3", 65)],
         demand=[ring(1, "H1", 130, 400), ring(1, "H2", 130, 400), ring(1, "H3", 130, 400)]),
    dict(name="Blind Sectors", group="recon", level="hard", biome=FRONTIER, budget=950, orders=175,
         text="28 hidden orders in four sectors that open one after another. A closure covers one sector, "
              "so only the long scout sensor can scan it cleanly.",
         tags=["28 hidden orders", "staggered recon windows", "scout-only scan", "scouting against delivering"],
         hubs=[("Base One", 200, 480, 2), ("Base Two", 560, 760, 2), ("Base Three", 700, 280, 2)],
         storms=[storm(420, 200, 1.8, 2.0, 78, (90, 135, 108))],
         wind=[(0, -10, 8), (70, 11, 6), (140, -9, -10)], nfz=[(430, 500, 118, 45, 150)],
         recon=[(430, 500, 45, 150, 7, "H1", 175), (150, 160, 20, 90, 7, "H1", 60), (880, 560, 80, 160, 7, "H3", 60),
                (250, 850, 120, 195, 7, "H2", 60)],
         demand=[ring(1, "H1"), ring(1, "H2"), ring(1, "H3")]),
    dict(name="Clinic Run", group="perishable", level="easy", biome=CITY, budget=1100, orders=150,
         text="Most urgent cargo is perishable, but the clinics are close and the weather is mild.",
         tags=["perishables", "short trips"],
         hubs=[("Blood Bank", 300, 340, 3), ("Pharmacy", 720, 380, 3), ("Lab", 480, 760, 3)],
         storms=[storm(850, 800, -1.6, -1.3, 72)],
         wind=[(0, 6, -5), (90, -7, -4), (170, 6, 6)], nfz=[(510, 540, 70, 70, 130)], perish=0.8,
         demand=[ring(1, "H1", 130, 330), ring(1, "H2", 130, 330), ring(1, "H3", 130, 330)]),
    dict(name="Vaccine Rush", group="perishable", level="medium", biome=CITY, budget=1050, orders=165,
         text="Every URGENT and CRITICAL order decays at 0.020 to 0.035 per tick, deadlines are short, and longer trips lose value fast.",
         tags=["all urgent cargo perishable", "tight deadlines", "freshness against batching", "blackout"],
         hubs=[("Cold Store", 470, 470, 3), ("North Clinic", 700, 150, 2), ("West Clinic", 150, 680, 2)],
         storms=[storm(300, 250, 2.0, 1.7, 76, (75, 115, 100))],
         wind=[(0, 9, 7), (65, -11, 4), (140, 8, -10)], nfz=[(640, 330, 74, 90, 150)], blackouts=[("H1", 120, 160)],
         recon=[(850, 700, 30, 185, 6, "H1", 60)], mix=(0.25, 0.4, 0.35), perish=1.0, light=0.6, tight=4,
         demand=[ring(1.6, "H1", 150, 430), ring(1, "H2"), ring(1, "H3")]),
    dict(name="Mountain Relay", group="mixed", level="extreme", biome=FRONTIER, budget=950, orders=170,
         text="Perishable and heavy cargo crosses the whole map past two relay hubs that lose power in turn, "
              "with a storm in the pass.",
         tags=["relays", "long distances", "blackouts at relay hubs", "perishables", "fleet assignment"],
         hubs=[("Trailhead", 100, 200, 3), ("Pass Camp", 420, 400, 1), ("Ridge Camp", 660, 640, 1), ("Valley Yard", 130, 830, 2)],
         storms=[storm(540, 300, -1.5, 2.1, 80, (60, 110, 116)), storm(800, 500, 1.2, -1.9, 74)],
         wind=[(0, -13, 5), (65, 12, -9), (130, -14, -6), (190, 11, 10)],
         nfz=[(280, 580, 78, 55, 120), (560, 500, 60, 135, 195)], blackouts=[("H2", 80, 125), ("H3", 130, 175)],
         recon=[(890, 280, 30, 180, 8, "H3", 60)], perish=0.6, grace=8,
         demand=[area(1.6, "H1", 720, 330, 130), area(1.4, "H4", 830, 760, 100), area(0.7, "H3", 880, 520, 80),
                 ring(0.6, "H1"), ring(0.6, "H4"), ring(0.6, "H2", 130, 350)]),
    dict(name="Perfect Storm", group="mixed", level="extreme", biome=ISLANDS, budget=850, orders=200,
         text="Everything at once: 200 orders in peaks, the smallest budget, surging storms, closures, blackouts, "
              "hidden and perishable orders.",
         tags=["smallest budget", "200 orders", "order scheduling", "all hazards", "relays"],
         hubs=[("Alpha", 180, 300, 2), ("Bravo", 520, 520, 1), ("Charlie", 850, 240, 2), ("Delta", 640, 870, 1)],
         storms=[storm(350, 700, 2.4, -2.1, 84, (50, 95, 120)), storm(700, 400, -2.0, 1.8, 80, (120, 165, 118))],
         wind=[(0, 15, -8), (50, -16, 9), (105, 13, 13), (160, -17, -7), (205, 12, -12)],
         nfz=[(360, 420, 78, 40, 100), (690, 640, 80, 90, 150), (520, 260, 70, 150, 210)],
         blackouts=[("H2", 70, 115), ("H1", 125, 165)], recon=[(150, 850, 25, 110, 6, "H2", 60), (930, 640, 90, 185, 6, "H4", 60)],
         mix=(0.36, 0.36, 0.28), perish=0.6, rush=[(35, 12, 0.25), (110, 12, 0.25), (175, 12, 0.2)],
         demand=[ring(1, "H1"), ring(1.4, "H2"), ring(1, "H3"), ring(0.8, "H4"), area(0.6, "H1", 640, 600, 100)]),
    dict(name="Twin Cities", group="geography", level="medium", biome=VALLEY, budget=1000, orders=155,
         text="Only two hubs. Many customers sit between them, and either hub can be the better place to land.",
         tags=["two hubs only", "landing choice", "pad queues"],
         hubs=[("Westburg", 270, 480, 3), ("Eastburg", 740, 540, 3)],
         storms=[storm(500, 150, 0.8, 2.0, 76, (80, 125, 104))],
         wind=[(0, 8, 6), (70, -10, 4), (150, 7, -9)], nfz=[(505, 520, 82, 60, 125)],
         demand=[ring(1, "H1"), ring(1, "H2"), area(0.7, "H1", 520, 360, 90), area(0.7, "H2", 480, 680, 90)]),
    dict(name="Six Stations", group="power", level="medium", biome=CITY, budget=1050, orders=170,
         text="Six hubs with one pad each. There is always a hub nearby, but it may be occupied or dark.",
         tags=["six hubs", "one pad each", "fleet spread", "blackouts"],
         hubs=[("Line 1", 200, 220, 1), ("Line 2", 500, 180, 1), ("Line 3", 810, 240, 1),
               ("Line 4", 190, 760, 1), ("Line 5", 500, 800, 1), ("Line 6", 820, 740, 1)],
         storms=[storm(350, 480, 2.2, 0.5, 75)],
         wind=[(0, -7, 8), (80, 9, -5), (165, -8, -6)], nfz=[(660, 460, 74, 70, 135)],
         blackouts=[("H2", 50, 95), ("H5", 115, 160)],
         demand=[ring(1, f"H{i}", 130, 340) for i in range(1, 7)]),
    dict(name="Stalled Storm", group="weather", level="hard", biome=GALE, budget=950, orders=165,
         text="A storm hangs over the main hub for the whole game and surges twice. Leaving and landing there is expensive.",
         tags=["storm parked on the main hub", "two surges", "storm-aware charging"],
         hubs=[("Stormhold", 480, 520, 3), ("Lee Side", 800, 250, 2), ("Windward", 180, 210, 2)],
         storms=[storm(456, 520, 0, 0, 82, (60, 105, 118), (150, 195, 124))],
         wind=[(0, 8, 2), (40, -8, -2), (80, 8, 2), (120, -8, -2), (160, 8, 2), (200, -8, -2)],
         nfz=[(660, 700, 74, 90, 150)], recon=[(820, 820, 40, 185, 6, "H2", 60)],
         demand=[ring(1.8, "H1", 150, 430), ring(1, "H2"), ring(1, "H3")]),
    dict(name="Headwind Express", group="weather", level="medium", biome=GALE, budget=1000, orders=155,
         text="A steady west wind of about 20 that never turns. Flying east is cheap and coming back is not.",
         tags=["one-way wind", "expensive return", "land downwind"],
         hubs=[("Upwind", 140, 330, 3), ("Midway", 470, 700, 2), ("Downwind", 830, 380, 3)],
         storms=[storm(150, 850, -1.6, -1.4, 78, (100, 145, 106))],
         wind=[(0, 19, 2), (80, 21, -4), (160, 18, 5)], nfz=[(480, 360, 76, 80, 140)],
         demand=[ring(1.4, "H1", 150, 440), ring(1, "H2"), ring(1, "H3")]),
    dict(name="Closure Maze", group="mixed", level="hard", biome=CITY, budget=950, orders=170,
         text="Five no-fly zones open and close across the city, up to three at the same time.",
         tags=["five NFZs", "route planning", "timing"],
         hubs=[("Station A", 200, 250, 2), ("Station B", 800, 230, 2), ("Station C", 500, 800, 3)],
         storms=[storm(880, 600, -1.7, 1.1, 72)],
         wind=[(0, 7, -7), (85, -8, 6), (170, 9, 4)],
         nfz=[(400, 380, 82, 25, 90), (620, 420, 80, 55, 120), (500, 600, 78, 85, 150), (330, 600, 80, 125, 190),
              (680, 620, 76, 155, 215)],
         demand=[ring(1, "H1", 150, 440), ring(1, "H2", 150, 440), ring(1.2, "H3", 150, 440)]),
    dict(name="Late Surge", group="demand", level="hard", biome=VALLEY, budget=950, orders=190,
         text="A quiet first half, then most of the orders arrive while the second hub loses power.",
         tags=["back-loaded demand", "prepare batteries early", "blackout in the peak"],
         hubs=[("Granary", 250, 330, 2), ("Stockyard", 740, 330, 2), ("Millpond", 480, 770, 2)],
         storms=[storm(250, 850, 1.9, -1.3, 78, (140, 185, 112))],
         wind=[(0, 6, 8), (75, -9, -5), (135, 12, 6), (190, -10, 9)], nfz=[(500, 480, 78, 130, 195)],
         blackouts=[("H2", 145, 185)], rush=[(150, 16, 0.45), (190, 8, 0.2)],
         demand=[ring(1, "H1"), ring(1.2, "H2"), ring(1, "H3")]),
    dict(name="Feather Freight", group="demand", level="easy", biome=ISLANDS, budget=1050, orders=200,
         text="200 light parcels, none above 3.5 kg, on short routes. Fast drones and good batching win.",
         tags=["light cargo only", "fleet choice", "batching", "200 orders"],
         hubs=[("Parcel One", 280, 280, 3), ("Parcel Two", 730, 300, 3), ("Parcel Three", 500, 730, 3)],
         storms=[storm(880, 880, -1.5, -1.0, 70)],
         wind=[(0, 5, -6), (90, -6, 5), (175, 7, 3)], nfz=[(500, 470, 70, 95, 155)], light=0.0, lightest=0.8, heaviest=3.5,
         demand=[ring(1, "H1", 130, 350), ring(1, "H2", 130, 350), ring(1, "H3", 130, 350)]),
    dict(name="Lost Convoys", group="recon", level="extreme", biome=FRONTIER, budget=900, orders=170,
         text="Five recon zones, 30 hidden orders, short windows that overlap, and a small fleet that must also deliver.",
         tags=["30 hidden orders", "short overlapping windows", "scouting against delivering", "two storms"],
         hubs=[("Outpost", 170, 510, 2), ("Garrison", 520, 230, 2), ("Supply Base", 620, 780, 2)],
         storms=[storm(350, 380, 1.9, 1.5, 80, (70, 115, 114)), storm(850, 650, -1.8, -1.2, 76, (130, 170, 108))],
         wind=[(0, 12, -7), (60, -13, 8), (120, 10, 11), (180, -12, -9)], nfz=[(420, 560, 80, 60, 125), (720, 480, 76, 125, 185)],
         recon=[(180, 180, 20, 75, 6, "H1", 60), (860, 160, 45, 105, 6, "H2", 60), (200, 850, 70, 130, 6, "H1", 60),
                (900, 850, 100, 160, 6, "H3", 60), (850, 400, 130, 190, 6, "H2", 60)], mix=(0.34, 0.36, 0.3),
         demand=[ring(1, "H1"), ring(1, "H2"), ring(1, "H3")]),
    dict(name="Critical Ward", group="perishable", level="hard", biome=CITY, budget=950, orders=165,
         text="More than half of the orders are CRITICAL, most of them perishable, so priority alone does not decide what to fly.",
         tags=["mostly CRITICAL orders", "triage", "perishables", "one-pad hub"],
         hubs=[("General", 460, 420, 2), ("St. Mary", 170, 790, 1), ("Riverside", 820, 720, 2)],
         storms=[storm(620, 200, -1.6, 2.1, 78, (75, 120, 110))],
         wind=[(0, -10, 6), (70, 11, 7), (145, -9, -10)], nfz=[(630, 580, 78, 65, 130)], blackouts=[("H3", 100, 145)],
         mix=(0.18, 0.24, 0.58), perish=0.75, light=0.55,
         demand=[ring(1.4, "H1", 140, 430), ring(1, "H2"), ring(1, "H3")]),
    dict(name="Last Light", group="mixed", level="extreme", biome=FRONTIER, budget=900, orders=180,
         text="Six blackouts overlap so that two of the four hubs are often dark, with heavy cargo and long hauls to the north-east.",
         tags=["overlapping blackouts", "heavy cargo", "long distances", "relays", "battery planning"],
         hubs=[("Lamp", 140, 830, 3), ("Beacon", 420, 540, 2), ("Torch", 160, 260, 2), ("Candle", 720, 720, 1)],
         storms=[storm(620, 380, 1.3, -1.7, 82, (55, 100, 118)), storm(300, 680, -1.4, 1.6, 74, (150, 190, 106))],
         wind=[(0, 11, 9), (55, -12, -8), (115, 14, -5), (175, -10, 11)], nfz=[(560, 640, 70, 45, 105), (330, 380, 72, 120, 185)],
         blackouts=[("H1", 40, 85), ("H2", 65, 110), ("H3", 95, 140), ("H4", 120, 165), ("H1", 145, 190), ("H2", 175, 215)],
         recon=[(880, 880, 30, 180, 7, "H4", 60)], light=0.25, heaviest=13.0, grace=8,
         demand=[area(1.2, "H1", 650, 430, 120), area(1.4, "H2", 800, 260, 100), area(0.8, "H3", 620, 180, 100),
                 ring(0.7, "H1"), ring(0.7, "H3"), ring(0.8, "H4", 130, 380)]),
]

# Ticks to the deadline, extra ticks until expiry, and reward, as measured on the four official maps.
PRIORITY = {"STANDARD": ((38, 5, 28, 50), (22, 36), (107, 9, 85, 126)),
            "URGENT": ((31, 4, 22, 38), (20, 32), (133, 13, 104, 165)),
            "CRITICAL": ((25, 3, 18, 30), (18, 28), (168, 14, 133, 206))}


DRAWS = 200  # attempts per order before the map is reported as badly designed


def clamped(rng, mean, dev, low, high):
    return min(high, max(low, rng.gauss(mean, dev)))


def place(rng, spec, hubs):
    """Hub and position of one order."""
    d = rng.choices(spec["demand"], [d["share"] for d in spec["demand"]])[0]
    hub = hubs[d["hub"]]
    while True:
        if "at" in d:
            cx, cy, spread = d["at"]
            x, y = rng.gauss(cx, spread), rng.gauss(cy, spread)
        else:
            low, high = d["ring"]
            r, a = math.sqrt(rng.uniform(low * low, high * high)), rng.uniform(0, 2 * math.pi)
            x, y = hub["x"] + r * math.cos(a), hub["y"] + r * math.sin(a)
        x, y = round(x, 1), round(y, 1)
        if 30 <= x <= 970 and 30 <= y <= 970 and math.hypot(x - hub["x"], y - hub["y"]) > 120:
            return hub, x, y


def cargo(rng, spec, hub, x, y):
    """The fields that visible and hidden orders share, plus ticks to deadline and expiry."""
    pri = rng.choices(list(PRIORITY), spec.get("mix", (0.42, 0.36, 0.22)))[0]
    slack, grace, reward = PRIORITY[pri]
    far = max(0.0, math.hypot(x - hub["x"], y - hub["y"]) - 300)
    limit = round(clamped(rng, *slack) + 0.02 * far) + (spec.get("grace", 0) if far else 0) - spec.get("tight", 0)
    light = rng.random() < spec.get("light", 0.45)
    perish = pri != "STANDARD" and rng.random() < spec.get("perish", 0.5)
    return {"x": x, "y": y, "hub_id": hub["id"], "origin_hub_id": hub["id"],
            "weight": round(rng.uniform(1, 4) if light else rng.uniform(spec.get("lightest", 4), spec.get("heaviest", 11.0)), 1), "priority": pri,
            "base_reward": round(clamped(rng, *reward) + 0.04 * far, 1), "perishable": perish,
            "decay_rate": round(rng.uniform(0.02, 0.035), 3) if perish else 0.0}, limit, limit + rng.randint(*grace)


def spawn(rng, spec):
    pick = rng.random()
    for centre, spread, share in spec.get("rush", []):
        if pick < share:
            return round(clamped(rng, centre, spread, 0, 205))
        pick -= share
    return rng.randint(0, 205)


def fleet(budget, hubs):
    """Scout, runner, heavy in turn over the hubs until the budget is used, like the official maps."""
    out, order = [], ("SCOUT", "RUNNER", "HEAVY")
    while len(out) < 14:
        cls = next((c for c in (order[len(out) % 3], "RUNNER", "SCOUT") if DRONE_SPECS[c]["cost"] <= budget), None)
        if cls is None:
            break
        out.append({"drone_class": cls, "home_hub": hubs[len(out) % len(hubs)]["id"]})
        budget -= DRONE_SPECS[cls]["cost"]
    return out


def build(number):
    spec, seed = MAPS[number - 1], 910000 + number
    rng = random.Random(seed)
    hubs = [{"id": f"H{i}", "name": n, "x": float(x), "y": float(y), "charge_pads": p}
            for i, (n, x, y, p) in enumerate(spec["hubs"], 1)]
    by_id = {h["id"]: h for h in hubs}
    recon = spec.get("recon", [])
    scn = {
        "id": f"hidden_{number:03d}", "name": spec["name"], "biome": spec["biome"],
        "description": spec["text"] + " Community test map, not an official one.",
        "seed": seed, "max_ticks": 240, "fleet_budget": spec["budget"], "max_fleet_size": 14,
        "default_fleet": fleet(spec["budget"], hubs), "hubs": hubs,
        "storms": [{"id": f"S{i}", **{k: v if k == "surges" else float(v) for k, v in s.items()}}
                   for i, s in enumerate(spec["storms"], 1)],
        "wind_schedule": [{"tick": t, "vx": float(x), "vy": float(y)} for t, x, y in spec["wind"]],
        "no_fly_zones": [{"id": f"NFZ-{i}", "x": float(x), "y": float(y), "radius": float(r), "warn_tick": a - 15,
                          "start_tick": a, "end_tick": b} for i, (x, y, r, a, b) in enumerate(spec["nfz"], 1)],
        "hub_blackouts": [{"id": f"BO-{i}", "hub_id": h, "warn_tick": a - 15, "start_tick": a, "end_tick": b}
                          for i, (h, a, b) in enumerate(spec.get("blackouts", []), 1)],
        "recon_zones": [{"id": f"R{i}", "x": float(z[0]), "y": float(z[1]), "radius": 85.0, "active_tick": z[2],
                         "expire_tick": z[3]} for i, z in enumerate(recon, 1)],
        "orders": [], "hidden_orders": [],
    }

    # Every order is drawn again until one drone can deliver it on time in the real engine.
    for i, (zx, zy, _, _, count, hub_id, away) in enumerate(recon, 1):
        for _ in range(count):
            for _ in range(DRAWS):
                a, r = rng.uniform(0, 2 * math.pi), away * rng.uniform(0.75, 1.15)
                x, y = round(zx + r * math.cos(a), 1), round(zy + r * math.sin(a), 1)
                if not (30 <= x <= 970 and 30 <= y <= 970):
                    continue
                body, limit, expire = cargo(rng, spec, by_id[hub_id], x, y)
                body = {"id": f"HO{len(scn['hidden_orders']) + 1:03d}", "recon_zone_id": f"R{i}", **body,
                        "rel_deadline": limit + 4, "rel_expire": expire + 8}
                if prove_hidden(scn, body):
                    scn["hidden_orders"].append(body)
                    break
            else:
                raise RuntimeError(f"{spec['name']}: no solvable hidden order found for zone R{i}")
    for _ in range(DRAWS * spec["orders"]):
        if len(scn["orders"]) == spec["orders"] - len(scn["hidden_orders"]):
            break
        body, limit, expire = cargo(rng, spec, *place(rng, spec, by_id))
        t = spawn(rng, spec)
        body = {"id": "", **body, "spawn_tick": t, "deadline_tick": t + limit, "expire_tick": t + expire}
        if prove(scn, body):
            scn["orders"].append(body)
    else:
        raise RuntimeError(f"{spec['name']}: not enough solvable orders found")
    scn["orders"].sort(key=lambda o: o["spawn_tick"])
    for i, o in enumerate(scn["orders"], 1):
        o["id"] = f"O{i:03d}"

    (HERE / "maps" / f"{scn['id']}.json").write_text(json.dumps(scn, indent=1) + "\n", encoding="utf-8")
    return {"id": scn["id"], "name": spec["name"], "seed": seed, "difficulty": spec["level"], "group": spec["group"],
            "main_challenges": spec["tags"], "file": str((HERE / "maps" / f"{scn['id']}.json").relative_to(ROOT).as_posix())}


if __name__ == "__main__":
    (HERE / "maps").mkdir(exist_ok=True)
    with ProcessPoolExecutor() as pool:
        maps = list(pool.map(build, range(1, len(MAPS) + 1)))
    (HERE / "manifest.json").write_text(json.dumps(
        {"note": "Community test maps for Decode the Storm. These are not the official hidden maps.", "maps": maps},
        indent=1) + "\n", encoding="utf-8")
    print(f"{len(maps)} maps written")
