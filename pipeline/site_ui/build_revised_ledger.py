#!/usr/bin/env python3
"""Write site_data/revised_ledger/<session>.json: 날짜별 전체 카드의 새 기준(시범) 상태 (2026-12-11 사용자 결정, preview only).

Portfolio 탭이 회차 기록과 같은 날짜의 이 파일을 읽어 매수 재확인("해당"인가)에 쓴다. Tracking 자료
(preview-only-tracking-new-data.js)에는 "해당" 목록만 있어 비해당·보류·자료 오류를 가릴 수 없다.

  - 자료는 v2/revised_status.json의 git 이력이다(build_tracking_new와 같은 읽기). 세션마다 전체 실행 가운데 가장 늦게 끝난 것을 쓴다.
  - 첫 기록 세션(2026-12-10)부터 쌓고 과거는 채우지 않는다.
  - 한 번 쓴 날짜 파일은 고치지 않는다(strategy_ledger와 같다). 같은 세션을 뒤에 다시 돌려도 처음 쓴 파일이 남는다.
  - 파일마다 만든 시각(generatedAt)을 적는다. 빠진 날짜를 나중에 채울 수는 있지만, 읽는 쪽은 주문일 전에 만들어진 파일만 그 회차에 쓴다.
  - 상태는 그날 실행의 날것이다: 해당 / 비해당 / 보류(why) / 자료 오류. 이어 쓰지 않는다 — 자료 오류인 날은 "해당"이 아니다.
    그 실행에 없는 카드는 파일에도 없다(읽는 쪽에서 "카드 없음").
  - 공개 시장 자료만 들어간다(보유·금액 없음).

Usage: python3 pipeline/site_ui/build_revised_ledger.py [--check] [--files a.json ...] [--out DIR]
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_tracking_new as tn  # noqa: E402  (runs_from_git, sessions)

OUT = REPO / "site_data" / "revised_ledger"
STATES = (tn.YES, tn.NO, tn.HOLD, tn.ERR)


def record(d, now=None):
    """실행 기록 하나 → 날짜 파일. 모르는 상태 값은 자료 오류로 적는다(읽는 쪽이 사지도 팔지도 않는다).
    generatedAt = 이 파일을 만든 시각(UTC). Portfolio 탭은 주문일 장이 열리기 전에 만들어진 파일만 그 회차에 쓴다 —
    뒤늦게 채운 날짜가 지난 회차 계산을 바꾸지 않게 한다(dr r1)."""
    cards = {}
    for t in sorted(d["cards"]):
        c = d["cards"][t]
        st = c.get("state") if c.get("state") in STATES else tn.ERR
        row = {"kind": "rim" if c.get("kind") == "rim" else "dcf", "state": st}
        if st == tn.HOLD and c.get("why"):
            row["why"] = c["why"]
        if st in (tn.YES, tn.NO) and isinstance(c.get("ratio"), (int, float)):
            row["ratio"] = c["ratio"]
        cards[t] = row
    at = (now or datetime.now(timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"session": d["session"], "generatedAt": at, "finished": d.get("finished"), "rule": d.get("rule"), "cards": cards}


def text_of(rec):
    return json.dumps(rec, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n"


def as_of():
    return re.search(r'"asOf":\s*"([\d-]+)"', (REPO / "stock-data.js").read_text(encoding="utf-8"))[1]


def build(runs, out, limit):
    """아직 없는 세션 파일만 쓴다. (새로 쓴 세션 목록, 전체 세션 목록)을 돌려준다."""
    by = tn.sessions(runs, limit)
    out.mkdir(parents=True, exist_ok=True)
    wrote = []
    for s, d in by.items():
        p = out / f"{s}.json"
        if p.exists():
            continue
        tmp = out / f".{s}.json.tmp"   # 쓰다 멈춘 반쪽 파일이 "있는 날짜"로 남지 않게 다 쓴 뒤 이름을 바꾼다
        tmp.write_text(text_of(record(d)), encoding="utf-8")
        json.loads(tmp.read_text(encoding="utf-8"))
        os.replace(tmp, p)
        wrote.append(s)
    have = sorted(p.stem for p in out.glob("*.json") if re.fullmatch(r"\d{4}-\d{2}-\d{2}", p.stem))
    (out / "index.json").write_text(json.dumps({"sessions": have}) + "\n", encoding="utf-8")
    return wrote, have


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="쓰지 않고, 이력에 있는데 파일이 없는 세션이 있으면 실패")
    ap.add_argument("--files", nargs="*", help="시험용: git 이력 대신 이 파일들을 실행 기록으로 쓴다")
    ap.add_argument("--out", help="시험용: 쓸 폴더")
    a = ap.parse_args()
    runs = [json.load(open(f, encoding="utf-8")) for f in a.files] if a.files else tn.runs_from_git()
    out = Path(a.out) if a.out else OUT
    if a.check:
        miss = [s for s in tn.sessions(runs, as_of()) if not (out / f"{s}.json").exists()]
        if miss:
            print("STALE - revised_ledger에 없는 세션:", ", ".join(miss))
            sys.exit(1)
        print("OK - revised_ledger")
        return
    wrote, have = build(runs, out, as_of())
    print(f"revised_ledger: wrote {wrote or 'nothing'} ({len(have)} sessions)")


if __name__ == "__main__":
    main()
