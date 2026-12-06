import json, sys
from collections import defaultdict
b = json.load(open(sys.argv[1])); a = json.load(open(sys.argv[2]))
changed = []
for t in sorted(set(b) | set(a)):
    for k in sorted(set(b.get(t, {})) | set(a.get(t, {}))):
        x, y = b.get(t, {}).get(k, {}), a.get(t, {}).get(k, {})
        if isinstance(x, str) or isinstance(y, str):
            if x != y: changed.append((t, k, "ERR", x, y))
            continue
        for e in sorted(set(x) | set(y)):
            if x.get(e) != y.get(e):
                changed.append((t, k, e, x.get(e), y.get(e)))
by = defaultdict(list)
for c in changed: by[c[0]].append(c)
print("바뀐 칸", len(changed), "종목", {t: len(v) for t, v in by.items()})
for c in changed[:400]:
    print(*c)
