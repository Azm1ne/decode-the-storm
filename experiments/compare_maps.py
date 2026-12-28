import sys, json, statistics as st
a, b = ({(r["suite"], r["id"]): r for r in json.load(open(f))} for f in sys.argv[1:3])
top = int(sys.argv[3]) if len(sys.argv) > 3 else 0
ks = [k for k in a if k in b]
for s in list(dict.fromkeys(k[0] for k in ks)) + ["ALL"]:
    q = [k for k in ks if s in (k[0], "ALL")]; d = [b[k]["score"] - a[k]["score"] for k in q]
    se = st.stdev(d) / len(d) ** .5 if len(d) > 1 else 0
    f = lambda m: (0.7 * st.mean(m[k]["score"] for k in q) + 0.3 * min(m[k]["score"] for k in q))
    print(f"{s:6} n {len(q):3} diff {st.mean(d):+6.2f} ± {se:4.2f}  70/30 {f(a):.1f}->{f(b):.1f}  better/worse {sum(x>.05 for x in d)}/{sum(x<-.05 for x in d)}  crashes {sum(len(a[k]['cr']) for k in q)}->{sum(len(b[k]['cr']) for k in q)} nfz {sum(a[k]['nfz'] for k in q)}->{sum(b[k]['nfz'] for k in q)} inv {sum(a[k]['inv'] for k in q)}->{sum(b[k]['inv'] for k in q)} cpu {max(a[k]['cpu'] for k in q):.0f}->{max(b[k]['cpu'] for k in q):.0f}")
if top:
    ks.sort(key=lambda k: b[k]["score"] - a[k]["score"])
    for k in ks[:top] + ks[-top:]: print(f"  {k[1][:34]:34} {a[k]['score']:.0f} -> {b[k]['score']:.0f}")
