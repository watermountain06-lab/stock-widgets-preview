#!/usr/bin/env python3
"""고친 판정(시범)의 오프라인 시험: 상태 절차(v2/build_revised_verdict.py)와 기록 규칙(build_tracking_new.py).
네트워크·SEC 캐시·git 이력을 쓰지 않는다. Usage: python3 pipeline/site_ui/test_tracking_new.py"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "v2"))
import build_revised_verdict as rv   # noqa: E402
import build_tracking_new as tn      # noqa: E402

n = 0


def eq(got, want, what):
    global n
    n += 1
    if got != want:
        raise SystemExit(f"FAIL {what}: {got!r} != {want!r}")


# 1단계: 입력
D = "2026-12-10"
eq(rv.decide_inputs(D, D, 10.0, 1.0, 5.0, 100.0), None, "입력 정상")
eq(rv.decide_inputs("2026-12-09", D, 10.0, 1.0, 5.0, 100.0)[0], rv.ERR, "가격 날짜가 다름")
for bad in (None, 0, -1, float("nan"), float("inf"), True):
    eq(rv.decide_inputs(D, D, bad, 1.0, 5.0, 100.0)[0], rv.ERR, f"가격 {bad}")
    eq(rv.decide_inputs(D, D, 10.0, 1.0, 5.0, bad)[0], rv.ERR, f"매출 {bad}")
# 2~4단계: 이력 → 성장 → 이익률 순서
H = dict(growth_3y=0.08, growth_5y=0.12, margin_now=0.30, margin_5y=0.25)
eq(rv.decide_history(H), (None, 0.08, 0.25), "정상: 낮은 쪽 성장률과 이익률")
eq(rv.decide_history(None)[0], (rv.HOLD, "이력 부족"), "이력 없음")
eq(rv.decide_history({**H, "growth_3y": None})[0], (rv.HOLD, "이력 부족"), "3년 성장률 없음")
eq(rv.decide_history({**H, "margin_5y": None})[0][0], rv.ERR, "이익률 없음은 자료 오류")
eq(rv.decide_history({**H, "growth_5y": 0.0})[0], (rv.HOLD, "매출 감소"), "성장률 0")
eq(rv.decide_history({**H, "growth_5y": -0.1, "margin_now": -0.2})[0], (rv.HOLD, "매출 감소"), "성장이 이익률보다 먼저")
eq(rv.decide_history({**H, "margin_now": 0.0})[0], (rv.HOLD, "이익률"), "이익률 0")
# 6단계: 문턱(반올림 전, 등호 포함)과 성장 경로
eq(rv.classify(90.0, 100.0), rv.YES, "정확히 0.9배는 해당")
eq(rv.classify(90.0001, 100.0), rv.NO, "0.9배를 넘으면 비해당")
eq([round(x, 5) for x in rv.fade(0.20)], [0.20, 0.15625, 0.1125, 0.06875, 0.025], "20%에서 2.5%로")
eq(rv.fade(min(0.01, rv.CAP))[0], 0.01, "하한 2.5%를 두지 않는다")


# 기록 규칙
def run(session, **cards):
    out = {}
    for t, st in cards.items():
        kind = "rim" if t.startswith("B") else "dcf"
        c = {"kind": kind, "state": st.split(":")[0]}
        if ":" in st:
            c["why"] = st.split(":")[1]
        out[t] = c
    return {"session": session, "full": True, "finished": session + "T22:00:00+0000", "cards": out}


runs = [run("2026-12-14", A="해당", C="비해당", E="자료 오류", B1="해당"),
        run("2026-12-15", A="자료 오류", C="해당", E="해당", B1="해당"),
        run("2026-12-16", A="보류:매출 감소", C="자료 오류", E="해당", B1="비해당"),
        {**run("2026-12-16", A="해당"), "full": False},            # 일부 실행은 기록이 아니다
        run("2026-12-17", A="해당", C="해당", E="해당", B1="해당"),
        run("2026-12-18", A="해당", C="해당", B1="해당")]             # E는 사이트에서 빠졌다
by = tn.sessions(runs, "2026-12-18")
eq(list(by), ["2026-12-14", "2026-12-15", "2026-12-16", "2026-12-17", "2026-12-18"], "세션 목록")
eq(list(tn.sessions(runs, "2026-12-15")), ["2026-12-14", "2026-12-15"], "asOf보다 늦은 세션은 쓰지 않는다")
eff, kinds = tn.effective(by)
eq(eff["2026-12-14"]["E"]["state"], tn.NONE, "정상 상태가 없던 카드는 상태 없음")
eq((eff["2026-12-15"]["A"]["state"], eff["2026-12-15"]["A"]["err"]), ("해당", True), "자료 오류인 날은 마지막 상태 + 표시")
eq(eff["2026-12-16"]["A"]["state"], "보류", "보류는 실제 상태")
eq((eff["2026-12-16"]["C"]["state"], eff["2026-12-16"]["C"]["err"]), ("해당", True), "C도 이어 씀")

# 카드 한 장에 그날 종가가 없으면 바로 앞 종가를 쓴다(2026-12-21 SNDK)
eq(tn.bt.close_or_last({"2026-12-18": 9.0, "2026-12-21": 8.0}, "2026-12-21"), (8.0, "2026-12-21"), "그날 종가가 있으면 그대로")
eq(tn.bt.close_or_last({"2026-12-17": 7.0, "2026-12-18": 9.0, "2026-12-22": 5.0}, "2026-12-21"), (9.0, "2026-12-18"), "없으면 바로 앞 종가(뒤 날짜는 쓰지 않는다)")
eq(tn.bt.close_or_last({"2026-12-22": 5.0}, "2026-12-21"), (None, None), "앞 종가도 없으면 없음")

tn.bt.closes = lambda ts: {t: {"close": {"2026-12-14": 100.0, "2026-12-15": 110.0, "2026-12-16": 120.0, "2026-12-17": 90.0, "2026-12-18": 99.0}} for t in ts}
tn.runs_from_git = lambda: runs
_read = Path.read_text
Path.read_text = lambda self, *a, **k: '{"asOf": "2026-12-18"}\n' if self.name == "stock-data.js" else _read(self, *a, **k)
try:
    _, d = tn.build()
finally:
    Path.read_text = _read
calls = {(c["ticker"], c["start"]): c for c in d["calls"]}
eq(sorted(calls), [("A", "2026-12-14"), ("A", "2026-12-17"), ("C", "2026-12-15"), ("E", "2026-12-15")], "들어온 기록(다시 들어오면 새 줄)")
a = calls[("A", "2026-12-14")]
eq((a["fromStart"], a["end"], a["startClose"], a["endClose"], a["change"]), (True, "2026-12-16", 100.0, 120.0, 0.2), "나간 뒤에는 그날 종가에서 멈춘다")
eq(calls[("C", "2026-12-15")]["end"], None, "자료 오류인 날에는 나가지 않는다")
eq(calls[("C", "2026-12-15")]["change"], round(99 / 110 - 1, 4), "진행 중은 마지막 세션 종가까지")
eq((calls[("E", "2026-12-15")]["end"], calls[("E", "2026-12-15")]["endClose"]), ("2026-12-18", 99.0), "빠진 카드는 그날 나간다")
eq([(c["start"], c["end"]) for c in d["bankCalls"]], [("2026-12-14", "2026-12-16"), ("2026-12-17", None)], "은행·보험은 날짜만")
eq("startClose" in d["bankCalls"][0], False, "은행·보험에는 가격을 적지 않는다")
eq([r["ticker"] for r in d["list"]], ["A", "C"], "오늘 목록")
eq((d["start"], d["asOf"], d["counts"]["yes"], d["counts"]["bankAll"]), ("2026-12-14", "2026-12-18", 2, 1), "시작일·기준일·장수")
moves = [(j["session"], j["ticker"], j["move"], j.get("to")) for j in d["journal"]]
eq(("2026-12-16", "A", "out", "보류(매출 감소)") in moves, True, "일지: 해당 → 보류는 나감")
eq(any(m[0] == "2026-12-14" for m in moves), False, "시작일의 들어옴은 일지에 적지 않는다")
# 중간에 새 카드가 추가돼도 멈추지 않는다(2026-12-19 JCI: 앞 날짜에 줄이 없어 KeyError로 12-21~12-30 기록이 쌓이지 않았다)
late = [run("2026-12-14", A="해당"), run("2026-12-15", A="해당", NEWC="해당")]
Path.read_text = lambda self, *a, **k: '{"asOf": "2026-12-18"}\n' if self.name == "stock-data.js" else _read(self, *a, **k)
try:
    ld = tn.build(late)[1]
finally:
    Path.read_text = _read
eq([(c["ticker"], c["start"], c["fromStart"]) for c in ld["calls"]], [("A", "2026-12-14", True), ("NEWC", "2026-12-15", False)], "뒤에 추가된 카드는 처음 나온 날부터 센다")
eq([s["n"] for s in ld["sessions"]], [1, 2], "추가 전 날짜의 종목 수는 그대로")
tn.runs_from_git = lambda: []
Path.read_text = lambda self, *a, **k: '{"asOf": "2026-12-18"}\n' if self.name == "stock-data.js" else _read(self, *a, **k)
try:
    eq(tn.build()[1]["asOf"], None, "기록이 없으면 빈 자료")
finally:
    Path.read_text = _read
# 날짜별 상태 파일(build_revised_ledger, 2026-12-11): 날것 상태, 한 번 쓴 날짜는 고치지 않는다
import json          # noqa: E402
import tempfile      # noqa: E402
import build_revised_ledger as rl   # noqa: E402
r16 = rl.record(by["2026-12-16"])
eq(r16["cards"]["A"], {"kind": "dcf", "state": "보류", "why": "매출 감소"}, "보류는 사유와 함께")
eq(r16["cards"]["C"], {"kind": "dcf", "state": "자료 오류"}, "자료 오류는 이어 쓰지 않는다(날것)")
eq(r16["cards"]["B1"]["kind"], "rim", "은행·보험 종류")
from datetime import datetime, timezone   # noqa: E402
eq(rl.record(by["2026-12-16"], datetime(2026, 12, 17, 3, 5, 9, tzinfo=timezone.utc))["generatedAt"], "2026-12-17T03:05:09Z", "만든 시각(UTC)")
eq("E" in rl.record(by["2026-12-18"])["cards"], False, "그 실행에 없는 카드는 파일에도 없다")
eq(rl.record({"session": "2026-12-14", "cards": {"Z": {"kind": "dcf", "state": "이상한 값"}}})["cards"]["Z"]["state"], "자료 오류", "모르는 상태는 자료 오류")
eq(rl.record({"session": "2026-12-14", "cards": {"Z": {"kind": "dcf", "state": "해당", "ratio": 0.7}}})["cards"]["Z"], {"kind": "dcf", "state": "해당", "ratio": 0.7}, "가격÷가치")
with tempfile.TemporaryDirectory() as td:
    out = Path(td)
    wrote, have = rl.build(runs[:2], out, "2026-12-18")
    eq((wrote, have), (["2026-12-14", "2026-12-15"], ["2026-12-14", "2026-12-15"]), "없는 세션만 쓴다")
    first = (out / "2026-12-14.json").read_text(encoding="utf-8")
    again = [run("2026-12-14", A="비해당"), *runs]   # 같은 세션을 다른 값으로 다시 돌린 이력
    wrote, have = rl.build(again, out, "2026-12-17")
    eq(wrote, ["2026-12-16", "2026-12-17"], "기준일보다 늦은 세션은 쓰지 않고, 있던 날짜는 건너뛴다")
    eq((out / "2026-12-14.json").read_text(encoding="utf-8"), first, "한 번 쓴 날짜 파일은 그대로")
    eq(sorted(q.name for q in out.iterdir() if q.name.startswith(".")), [], "임시 파일이 남지 않는다")
    eq(json.loads((out / "index.json").read_text())["sessions"], ["2026-12-14", "2026-12-15", "2026-12-16", "2026-12-17"], "index")
print(f"OK - {n} checks")
