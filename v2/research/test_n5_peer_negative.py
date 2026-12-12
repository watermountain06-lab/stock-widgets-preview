"""안건 N5(동종업이 전부 적자면 적자인 본인이 100점) 시험 — build_peer_score.rank_score와 그것을 부르는 peer_score.
  python3 v2/research/test_n5_peer_negative.py            # 시험
  python3 v2/research/test_n5_peer_negative.py --mutate   # 변이 시험: ① rank_score 자리에 예전 식을 넣는다 ② 모듈의 rank_score를 예전 식으로 바꿔 끼운다
                                                          #   — 본인 적자 항목만(정확히 그 이름들만) 빨갛게 되어야 한다
peer_score()의 호출부를 예전 세 줄로 되돌리는 경우는 변이 없이도 '끝까지' 항목(end_to_end)이 잡는다.
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.dirname(HERE)
sys.path.insert(0, V2)
import build_peer_score as bps  # noqa: E402

NEG = bps.NEGATIVE
RESULTS = []


def check(name, cond):
    RESULTS.append((name, bool(cond)))


def old_rule(mine, peers_all):
    """고치기 전 식(3ec075be7의 367~369행) — 변이 시험과 '바뀌지 않는 경우' 대조에 쓴다."""
    peers = sorted(v for v in peers_all if v != NEG)
    cheaper = len(peers) if mine == NEG else sum(1 for x in peers if x < mine)
    return peers, cheaper, 100 - cheaper / len(peers_all) * 100


def run(fn):
    RESULTS.clear()
    pos = [5.0, 10.0, 15.0, 20.0, 25.0, 30.0, 35.0, 40.0]
    # ① N5 본래 경우: 동종업 8곳이 전부 적자이고 본인도 적자 → 0점(예전 100점)
    check("전부 적자 + 본인 적자 → 0점", fn(NEG, [NEG] * 8)[2] == 0.0)
    # ② 동종업 일부만 적자여도 본인 적자는 0점(예전: 8곳 중 4곳 적자면 50점)
    check("절반 적자 + 본인 적자 → 0점", fn(NEG, pos[:4] + [NEG] * 4)[2] == 0.0)
    check("한 곳 적자 + 본인 적자 → 0점", fn(NEG, pos[:7] + [NEG])[2] == 0.0)
    # ③ 동종업이 전부 흑자면 예전에도 0점 — 그대로
    check("전부 흑자 + 본인 적자 → 0점", fn(NEG, pos)[2] == 0.0)
    # ④ 순위는 그대로: 적자 아닌 동종 수 + 1(적자끼리는 같은 순위)
    check("본인 적자의 싼 곳 수 = 흑자 동종 수(순위는 여기에 + 1)", fn(NEG, pos[:5] + [NEG] * 3)[1] == 5)
    # ⑤ 본인이 흑자인 경우는 예전 식과 완전히 같다(동종 적자는 나보다 싸지 않고 분모에 남는다)
    for i, (mine, peers) in enumerate(((12.0, pos), (12.0, pos[:5] + [NEG] * 3), (1.0, [NEG] * 8), (50.0, pos), (20.0, pos))):
        check(f"본인 흑자 #{i + 1}({mine}) — 예전 식과 같음", fn(mine, peers) == old_rule(mine, peers))
    check("본인 흑자 + 전부 적자 → 100점", fn(1.0, [NEG] * 8)[2] == 100.0)
    check("본인 흑자 12, 흑자 8곳 → 싼 곳 2, 75점", fn(12.0, pos)[1:] == (2, 75.0))
    check("본인 흑자 12, 흑자 5·적자 3 → 싼 곳 2, 75점", fn(12.0, pos[:5] + [NEG] * 3)[1:] == (2, 75.0))
    check("같은 값은 나보다 싸지 않다", fn(20.0, pos)[1] == 3)
    # ⑥ 정렬된 흑자 목록을 돌려준다(카드의 중앙값 계산이 쓴다). 본인 적자 점수는 실수 0.0이다(JSON 표기가 0.0으로 남게)
    check("흑자 목록 정렬", fn(NEG, [30.0, NEG, 10.0, 20.0, 5.0, 6.0, 7.0, 8.0])[0] == [5.0, 6.0, 7.0, 8.0, 10.0, 20.0, 30.0])
    check("본인 적자 점수의 형은 실수(float)", type(fn(NEG, pos[:7] + [NEG])[2]) is float and type(fn(NEG, [NEG] * 8)[2]) is float)
    # ⑦ 점수는 언제나 0~100
    check("점수 범위 0~100", all(0.0 <= fn(m, ps)[2] <= 100.0 for m in (NEG, 1.0, 12.0, 20.0, 50.0) for ps in (pos, pos[:5] + [NEG] * 3, [NEG] * 8)))
    end_to_end()
    return [n for n, ok in RESULTS if not ok]


def end_to_end():
    """peer_score()가 실제로 rank_score 규칙을 쓰는지 — 호출부를 예전 식으로 되돌리면 100.0·50.0·12.5가 나와 빨갛게 된다.
    비교군 파일(S&P500 유니버스 모양)과 본인 배수를 임시로 만들어 끝까지 돌린다. 저장소 자료는 읽지 않는다."""
    d = tempfile.mkdtemp()
    me = os.path.join(d, "me.json")
    json.dump({"multiples": {}}, open(me, "w"))
    keep = bps.SECTOR_UNIVERSE, bps.self_multiples
    bps.self_multiples = lambda p: {"pcr": NEG}
    try:
        for name, peer_vals, rank, median in (("전부 적자", [NEG] * 8, 1, None), ("절반 적자", [5.0, 10.0, 15.0, 20.0] + [NEG] * 4, 5, 12.5),
                                              ("한 곳 적자", [5.0, 10.0, 15.0, 20.0, 25.0, 30.0, 35.0, NEG], 8, 20.0)):
            uni = os.path.join(d, name + ".json")
            json.dump({"asOf": "2026-12-10", "tickers": {f"P{i}": {"pcr": v} for i, v in enumerate(peer_vals)}}, open(uni, "w"))
            bps.SECTOR_UNIVERSE = {"X": uni}
            out = bps.peer_score("ZZZT", {"ZZZT": "X"}, {}, self_path=me)
            rows = [r for r in out["metrics"] if r["metric"] == "pcr"]
            check(f"peer_score 끝까지 — {name} + 본인 적자 → 0점", len(rows) == 1 and rows[0]["score"] == 0.0 and out["score"] == 0.0)
            # 순위·표본 수·중앙값은 고치기 전과 같다(순위 = 적자가 아닌 동종 수 + 1 — 전부 적자면 1위로 적히지만 점수는 0점이다)
            check(f"peer_score 끝까지 — {name}: 순위·표본 수·중앙값 그대로",
                  len(rows) == 1 and (rows[0]["rank"], rows[0]["peers"], rows[0]["median"]) == (rank, 8, median))
        # 본인 흑자는 끝까지 돌려도 예전 값: 흑자 5·적자 3, 본인 12 → 싼 곳 2, 75점
        bps.self_multiples = lambda p: {"pcr": 12.0}
        uni = os.path.join(d, "mixed.json")
        json.dump({"asOf": "2026-12-10", "tickers": {f"P{i}": {"pcr": v} for i, v in enumerate([5.0, 10.0, 15.0, 20.0, 25.0] + [NEG] * 3)}}, open(uni, "w"))
        bps.SECTOR_UNIVERSE = {"X": uni}
        out = bps.peer_score("ZZZT", {"ZZZT": "X"}, {}, self_path=me)
        check("peer_score 끝까지 — 본인 흑자 12, 흑자 5·적자 3 → 3위, 75점", [(r["rank"], r["score"]) for r in out["metrics"]] == [(3, 75.0)] and out["score"] == 75.0)
    finally:
        bps.SECTOR_UNIVERSE, bps.self_multiples = keep


def main():
    if "--mutate" in sys.argv:
        unit = {"전부 적자 + 본인 적자 → 0점", "절반 적자 + 본인 적자 → 0점", "한 곳 적자 + 본인 적자 → 0점"}
        e2e = {f"peer_score 끝까지 — {n} + 본인 적자 → 0점" for n in ("전부 적자", "절반 적자", "한 곳 적자")}
        ok = True
        # 변이 ①: 검사 대상 함수 자리에 예전 식을 넣는다(모듈은 그대로라 '끝까지' 항목은 통과해야 한다)
        failed = set(run(old_rule))
        print("변이 ① rank_score 자리에 예전 식:", "정확히 본인 적자 3개만 잡음" if failed == unit else f"기대와 다름 {sorted(failed)}")
        ok &= failed == unit
        # 변이 ②: 모듈의 rank_score를 예전 식으로 바꿔 끼운다(peer_score가 그 함수를 실제로 부르므로 '끝까지' 3개가 잡혀야 한다)
        real = bps.rank_score
        bps.rank_score = old_rule
        try:
            failed = set(run(real))
        finally:
            bps.rank_score = real
        print("변이 ② 모듈의 rank_score를 예전 식으로:", "정확히 '끝까지' 본인 적자 3개만 잡음" if failed == e2e else f"기대와 다름 {sorted(failed)}")
        ok &= failed == e2e
        print("변이 시험", "통과" if ok else "실패")
        sys.exit(0 if ok else 1)
    failed = run(bps.rank_score)
    for n, ok in RESULTS:
        print("OK  " if ok else "FAIL", n)
    print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} 통과")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
