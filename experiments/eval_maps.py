"""python3 experiments/eval_maps.py BOT.py SUITES OUT.json [W=workers] [F=id+id] [fleet=RSH] [param=value]
SUITES: pub, ikat, akul, rafi (development + validation, never holdout), bench, synA-B (seeds A..B-1), comma separated.
Compare two outputs map by map with compare_maps.py."""
import sys, json, glob, os, statistics as st
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.argv[1:4:2] = [os.path.abspath(a) for a in sys.argv[1:4:2]]
os.chdir(R); sys.path.insert(0, R)
import sim_test
from concurrent.futures import ProcessPoolExecutor, as_completed

def files(s):
    g = {"pub": ["scenarios/pub_*.json"], "ikat": ["tests/hidden_maps/maps/*.json"], "akul": ["scenarios/trial_*.json"],
         "rafi": ["generated_maps_by_rafi/development/*.json", "generated_maps_by_rafi/validation/*.json"],
         "bench": ["benchmark_scenarios/bm_*.json"]}
    if s.startswith("syn"):
        a, b = s[3:].split("-"); return [("syn", sim_test.synth(i)) for i in range(int(a), int(b))]
    return [(s, json.load(open(f, encoding="utf-8-sig"))) for p in g[s] for f in sorted(glob.glob(p))]

def go(a):
    bot, s, m, over = a
    try:
        i, sc, cpu, worst, cr = sim_test.play((bot, m, over))
        x = sc["stats"]
        return dict(suite=s, id=i, score=sc["total_score"], cr=cr, nfz=x["nfz_violations"], inv=x["invalid_actions"], cpu=cpu,
                    worst=worst, deliv=x["delivered_orders"], n=x["total_orders"], comp=sc["components"], recon=[x["recon_scanned"], x["recon_total"]])
    except Exception as e:
        return dict(suite=s, id=m["id"], score=0, err=repr(e)[:200], cr=[], nfz=0, inv=0, cpu=0, worst=0, deliv=0, n=0, comp={}, recon=[0, 0])

def main():
    bot, suites, out = sys.argv[1:4]
    over = dict(a.split("=") for a in sys.argv[4:]); W = int(over.pop("W", 10)); F = over.pop("F", "").split("+")
    jobs = [(os.path.abspath(bot), s, m, over) for x in suites.split(",") for s, m in files(x) if any(f in m["id"] for f in F)]
    jobs.sort(key=lambda j: -len(j[2]["orders"]) * j[2]["fleet_budget"])
    with ProcessPoolExecutor(W) as p:
        rs = [f.result() for f in as_completed([p.submit(go, j) for j in jobs])]
    rs.sort(key=lambda r: (r["suite"], r["id"])); json.dump(rs, open(out, "w"))
    for s in dict.fromkeys(r["suite"] for r in rs):
        q = [r for r in rs if r["suite"] == s]; v = [r["score"] for r in q]
        print(f"{s:6} n {len(q):3} mean {st.mean(v):6.1f} min {min(v):6.1f} 70/30 {0.7*st.mean(v)+0.3*min(v):6.1f} crashes {sum(len(r['cr']) for r in q)} on {[r['id'][:22] for r in q if r['cr']]} nfz {sum(r['nfz'] for r in q)} inv {sum(r['inv'] for r in q)} cpu max {max(r['cpu'] for r in q):.1f} tick {max(r['worst'] for r in q):.2f}")
        for r in q:
            if r.get("err"): print("   ERR", r["id"], r["err"])
    if len(rs) < 15:
        for r in rs: print(f"   {r['id'][:36]:36} {r['score']:6.1f} {r['deliv']}/{r['n']} cr {r['cr']} nfz {r['nfz']} cpu {r['cpu']:.1f}")
if __name__ == "__main__": main()
