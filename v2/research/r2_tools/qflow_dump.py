"""재작성 종목(RESTATED_LATEST) × 요약 자료의 모든 us-gaap 기간 태그 → quarterly_flow 분기 값 덤프(전후 비교용).
사용: cd <worktree>; python3 qflow_dump.py OUT.json   (FLOW_TAGS 묶음 pick_tag 결과도 함께)"""
import json, os, sys
sys.path.insert(0, "v2"); sys.path.insert(0, "scripts")
import build_multiple_history as bmh
import fetch_eps_history as feh
out = {}
for t in sorted(feh.RESTATED_LATEST):
    cik = feh.CIKS[t].zfill(10)
    res = {}
    for k, names in bmh.FLOW_TAGS.items():
        _, rows = bmh.pick_tag(cik, names)
        res["FLOW:" + k] = {e["end"]: [e["val"], e["filed"]] for e in bmh.quarterly_flow(rows, t)}
    for extra in (["OperatingIncomeLoss"], ["NetIncomeLoss"], ["DepreciationDepletionAndAmortization"]):
        _, rows = bmh.pick_tag(cik, extra)
        res["PICK:" + extra[0]] = {e["end"]: [e["val"], e["filed"]] for e in bmh.quarterly_flow(rows, t)}
    facts = bmh._facts(cik)
    tags = sorted((facts or {}).get("facts", {}).get("us-gaap", {}).keys()) if facts else []
    for tag in tags:
        rows = bmh.concept(cik, tag, "us-gaap")
        rows = [r for r in rows if "start" in r]
        if len(rows) < 4:
            continue
        try:
            qf = bmh.quarterly_flow(rows, t)
        except Exception as ex:
            res["ERR:" + tag] = str(ex); continue
        res["TAG:" + tag] = {e["end"]: [e["val"], e["filed"]] for e in qf}
    out[t] = res
    print(t, len(res), file=sys.stderr)
json.dump(out, open(sys.argv[1], "w"))
