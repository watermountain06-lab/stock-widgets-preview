import json, sys
from datetime import date
sys.path[:0] = ["v2", "scripts"]
import build_multiple_history as bmh, fetch_eps_history as feh
dump = json.load(open(sys.argv[1]))
D = lambda a, b: (date.fromisoformat(b) - date.fromisoformat(a)).days
viol = []
for t in sorted(feh.RESTATED_LATEST):
    cik = feh.CIKS[t].zfill(10)
    for key, names in (("FLOW:revenue", bmh.FLOW_TAGS["revenue"]), ("PICK:OperatingIncomeLoss", ["OperatingIncomeLoss"])):
        _, rows = bmh.pick_tag(cik, names)
        latest = {}
        for e in rows:
            if "start" not in e: continue
            k = (e["start"], e["end"])
            if k not in latest or e["filed"] > latest[k]["filed"]: latest[k] = e
        q = {e: v[0] for e, v in dump[t].get(key, {}).items()}
        ends = sorted(q)
        for (s, e), c in latest.items():
            if e < "2019-01-01": continue
            n = D(s, e)
            k = 2 if 160 <= n <= 200 else 3 if 250 <= n <= 290 else 4 if n > 350 else 0
            if not k: continue
            qs = [x for x in ends if x <= e and D(x, e) < n - 40][-k:] if e in q else []
            if len(qs) != k or D(s, qs[0]) > 100: continue
            tot = sum(q[x] for x in qs)
            if abs(tot - c["val"]) > 0.01 * max(abs(c["val"]), 1):
                viol.append((t, key.split(":")[1][:7], s, e, k, round(tot/1e6), round(c["val"]/1e6)))
for v in viol: print(*v)
print("위반", len(viol), file=sys.stderr)
