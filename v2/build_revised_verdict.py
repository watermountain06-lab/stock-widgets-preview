#!/usr/bin/env python3
"""고친 판정(시범) — 카드마다 "보수 기준 (10% 차이)" 상태를 매일 계산해 v2/revised_status.json에 쓴다.

규칙의 기준 문서는 v2/research/v21_prereg.md 변경 기록 2026-12-11(요지)과 개인 노트의 확정 규칙이다.
카드의 판정(자기 이력·동종업·현금흐름 세 표)은 바꾸지 않는다. 이 파일은 Tracking의 "새 기준(시범)" 보기만 먹인다.
엔진 파일은 바꾸지 않고 build_dcf의 함수를 그대로 부른다.

일반(DCF) 카드 — 첫 번째로 걸리는 단계에서 끝난다:
  1 입력: 카드 종가의 날짜가 평가일 D가 아니거나, base_inputs·history·환율이 예외를 내거나,
          가격·환율·주식 수·매출이 없거나 유한한 양수가 아니면 "자료 오류"
  2 이력: history()가 None이거나 3년·5년 성장률이 None이면 "보류(이력 부족)", 이익률이 None·비유한이면 "자료 오류"
  3 성장: g_raw = min(3년, 5년 매출 CAGR) ≤ 0 이면 "보류(매출 감소)"
  4 이익률: m = min(최근 4분기, 이력 창 중앙값) ≤ 0 이면 "보류(이익률)"
  5 가치: g0 = min(g_raw, 20%)에서 5년에 걸쳐 2.5%로, 이익률 m 고정, 할인율 10%, 영구 2.5%, 매출/자본 기본 경로.
          예외·None·비유한이면 "자료 오류", V ≤ 0 이면 "보류(가치)"
  6 가격(보고 통화) ≤ 0.9 × V 이면 "해당", 아니면 "비해당" (반올림 전 값으로 비교)
은행·보험용 계산(RIM) 카드 — 카드의 기본 가치(카드에 실린 값)로 같은 0.9배만 본다. 참고 목록이고 매수 대상이 아니다.

Usage: python3 v2/build_revised_verdict.py [--jobs N] [--out PATH] [TICKER ...]
"""
import argparse
import contextlib
import glob
import io
import json
import math
import os
import re
import sys
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "pipeline"))

G = 0.025          # 영구 성장률, 성장률이 내려가 닿는 값
R = 0.10           # 할인율
CAP = 0.20         # 출발 성장률 상한
LINE = 0.9         # 가격 ≤ LINE × 가치 이면 해당
OUT = os.path.join(HERE, "revised_status.json")
STATUS = os.path.join(HERE, "daily_status.json")

YES, NO, HOLD, ERR = "해당", "비해당", "보류", "자료 오류"


def _pos(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and x > 0


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def fade(g0):
    return [g0 + (G - g0) * i / 4 for i in range(5)]


def classify(price, value):
    """6단계: 반올림 전 값으로 비교. 호출 전에 value > 0 이 확인돼 있어야 한다."""
    return YES if price <= LINE * value else NO


def decide_inputs(day_date, session, price, rate, shares, revenue):
    """1단계. 통과하면 None, 아니면 (상태, 사유)."""
    if day_date != session:
        return ERR, "가격 날짜가 평가일과 다름"
    for name, v in (("가격", price), ("환율", rate), ("주식 수", shares), ("매출", revenue)):
        if not _pos(v):
            return ERR, f"{name} 없음"
    return None


def decide_history(hist):
    """2~4단계. 통과하면 (None, g_raw, m), 아니면 ((상태, 사유), None, None)."""
    if not hist:
        return (HOLD, "이력 부족"), None, None
    g3, g5 = hist.get("growth_3y"), hist.get("growth_5y")
    if g3 is None or g5 is None:
        return (HOLD, "이력 부족"), None, None
    mn, m5 = hist.get("margin_now"), hist.get("margin_5y")
    if not (_num(g3) and _num(g5) and _num(mn) and _num(m5)):
        return (ERR, "이력 값 없음"), None, None
    g_raw = min(g3, g5)
    if g_raw <= 0:
        return (HOLD, "매출 감소"), None, None
    m = min(mn, m5)
    if m <= 0:
        return (HOLD, "이익률"), None, None
    return None, g_raw, m


def _bridge(base, ev):
    nd = ((base.get("debt") or 0) + (base.get("lease") or 0) - (base.get("op_lease") or 0)
          - (base.get("cash") or 0) - (base.get("sti") or 0))
    return (ev - nd - (base.get("nci") or 0) - (base.get("preferred") or 0) + (base.get("nonop_assets") or 0)) / base["shares"]


def implied_rate(bd, base, growth, margins, s_path, price):
    """참고 숫자: 가치 = 가격이 되는 할인율(잔존 ROIC는 10% 기준으로 고정). 3~60%를 0.5%p 격자로 보아
    가치가 할인율에 따라 늘어나는 구간이 있으면(단조 감소가 아니면) 내지 않는다."""
    r0 = bd.run_dcf(base, growth, R, G, 0.0, years=5, margin_path=margins, s2c=s_path)
    rows = r0["rows"]
    re0 = base["revenue"] * growth[0] / r0["s2c_path"][0]
    roic = r0["roic"]
    roic_t = R + (roic - R) * 0.5 if roic > R else roic
    rr = min(max(G / roic_t, 0.0), 1.0) if roic_t > G else 1.0
    fcf_t = rows[-1]["revenue"] * (1 + G) * margins[-1] * (1 - r0["tax_terminal"]) * (1 - rr)

    def V(r):
        pv = sum(x["fcf"] / (1 + r) ** (i + 0.5) for i, x in enumerate(rows)) - re0 * (1 + r) ** 0.5
        return _bridge(base, pv + fcf_t / (r - G) / (1 + r) ** 4.5)

    grid = [V(0.03 + 0.005 * i) for i in range(115)]
    if not all(_num(v) for v in grid) or not all(a >= b for a, b in zip(grid, grid[1:])):
        return None
    lo, hi = 0.03, 0.60
    if V(lo) < price or V(hi) > price:
        return None
    for _ in range(60):
        mid = (lo + hi) / 2
        if V(mid) > price:
            lo = mid
        else:
            hi = mid
    return round((lo + hi) / 2, 4)


def card_block(ticker, name):
    """카드(v2/<T>_full_widget.html)의 `const <T>_<name> =` JSON 값."""
    path = os.path.join(HERE, f"{ticker}_full_widget.html")
    h = open(path, encoding="utf-8").read()
    i = h.find(f"const {ticker}_{name} =")
    if i < 0:
        return None
    k = min(x for x in (h.find("{", i), h.find("[", i)) if x >= 0)
    return json.JSONDecoder().raw_decode(h[k:])[0]


def one(arg):
    t, session = arg
    out = {"kind": "dcf"}
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            dcf = card_block(t, "DCF")
            if dcf is None:   # 블록을 못 찾으면 은행·보험 카드인지 알 수 없다 — 일반 카드로 계산하지 않는다
                return t, {**out, "state": ERR, "why": "카드에 DCF 블록 없음"}
            if dcf.get("model") == "rim":
                return t, rim_card(t, session, dcf)
            import build_dcf as bd
            import build_multiple_history as bmh
            import fx
            _memo_approved(bmh)
            day = bmh.load_daily(t)[-1]
            base = bd.base_inputs(t)
            hist = bd.history(t)
            rate = fx.rate(t, day[0])
            close = day[4]
            bad = decide_inputs(day[0], session, close, rate, (base or {}).get("shares"), (base or {}).get("revenue"))
            if bad:
                return t, {**out, "state": bad[0], "why": bad[1]}
            price = close * rate   # 보고 통화
            out["price"] = round(close, 4)
            bad, g_raw, m = decide_history(hist)
            if bad:
                return t, {**out, "state": bad[0], "why": bad[1]}
            growth, margins = fade(min(g_raw, CAP)), [m] * 5
            s_path, _ = bd.s2c_path_for(base, "기본")
            res = bd.run_dcf(base, growth, R, G, 0.0, years=5, margin_path=margins, s2c=s_path)
            v = (res or {}).get("per_share")
            if not _num(v):
                return t, {**out, "state": ERR, "why": "가치 계산 안 됨"}
            if v <= 0:
                return t, {**out, "state": HOLD, "why": "가치"}
            out.update(state=classify(price, v), value=round(v / rate, 2), ratio=round(price / v, 4))
            try:
                out["rate"] = implied_rate(bd, base, growth, margins, s_path, price)
            except Exception:
                out["rate"] = None
            return t, out
    except Exception as e:  # 엔진 예외(승인한 공시 없음, 분할 목록 없음 등)는 자료 오류다
        return t, {**out, "state": ERR, "why": type(e).__name__}   # 문구는 싣지 않는다(경로가 섞일 수 있고 이 파일은 공개 저장소에 커밋된다)


_APPR = {}


def _memo_approved(bmh):
    """엔진의 _approved()는 부를 때마다 sec_approved.json을 다시 읽고 검사한다(카드 한 장에 3만 번, 계산 시간의 대부분).
    이 스크립트 안에서만, 파일의 수정 시각·크기가 같으면 읽어 둔 표를 돌려준다. 엔진 파일은 고치지 않는다."""
    if getattr(bmh._approved, "_rv_memo", False):
        return
    orig = bmh._approved

    def fast():
        st = os.stat(bmh.SEC_APPROVED)
        key = (st.st_mtime_ns, st.st_size)
        if key not in _APPR:
            _APPR.clear()
            _APPR[key] = orig()
        return _APPR[key]
    fast._rv_memo = True
    bmh._approved = fast


def rim_card(t, session, dcf):
    out = {"kind": "rim"}
    daily = card_block(t, "DAILY") or []
    if not daily or daily[-1][0] != session or dcf.get("asOf") != session:
        return {**out, "state": ERR, "why": "가격 날짜가 평가일과 다름"}
    close, v = daily[-1][4], dcf.get("base")
    if not _pos(close) or not _num(v):
        return {**out, "state": ERR, "why": "가격·가치 없음"}
    out["price"] = round(close, 4)
    if v <= 0:
        return {**out, "state": HOLD, "why": "가치"}
    return {**out, "state": classify(close, v), "value": round(v, 2), "ratio": round(close / v, 4)}


def tickers():
    import fetch_eps_history as feh
    ts = sorted(re.sub(r"_full_widget\.html$", "", os.path.basename(p)) for p in glob.glob(os.path.join(HERE, "*_full_widget.html")))
    return [t for t in ts if t in feh.CIKS]


def summarize(cards):
    c = {"dcf": {}, "rim": {}}
    for x in cards.values():
        key = x["state"] if x["state"] != HOLD else f"{HOLD}:{x['why']}"
        c[x["kind"]][key] = c[x["kind"]].get(key, 0) + 1
    return c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tickers", nargs="*")
    ap.add_argument("--jobs", type=int, default=int(os.environ.get("V2_JOBS", "4")))
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    session = json.load(open(STATUS, encoding="utf-8"))["session"]
    ts = a.tickers or tickers()
    started = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S%z")
    from multiprocessing import Pool
    with Pool(a.jobs) as p:
        cards = dict(p.imap_unordered(one, [(t, session) for t in ts], chunksize=4))
    cards = {t: cards[t] for t in sorted(cards)}
    data = {"session": session, "rule": {"line": LINE, "cap": CAP, "discount": R, "terminal": G},
            "full": not a.tickers, "started": started,
            "finished": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S%z"),
            "counts": summarize(cards), "cards": cards}
    if os.path.exists(a.out):   # 같은 세션·같은 결과면 다시 쓰지 않는다(시각만 바뀐 커밋을 만들지 않는다)
        try:
            old = json.load(open(a.out, encoding="utf-8"))
            if all(old.get(k) == data[k] for k in ("session", "rule", "full", "cards")):
                print(f"revised_status {session}: 바뀐 것 없음")
                return
        except (OSError, json.JSONDecodeError):
            pass
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"revised_status {session}: {len(cards)}장 {json.dumps(data['counts'], ensure_ascii=False)}")


if __name__ == "__main__":
    main()
