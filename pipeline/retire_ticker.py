#!/usr/bin/env python3
"""거래가 끝난 종목(인수·합병 완료, 상장폐지)의 카드를 내린다 (2026-12-09, AES·TECH).

    python3 pipeline/retire_ticker.py AES --date 2026-12-02 --reason "GIP·EQT 컨소시엄 인수 완료(주당 15달러 현금)"
    python3 pipeline/build_index.py && python3 pipeline/validate_site_data.py     # 그다음 홈 다시 만들고 검사

왜: 거래가 끝난 종목은 가격이 더 오지 않아 홈에 "갱신 지연"으로 남고 건강 검사가 계속 알린다. 보관 카드(v2/newcards/cfg_hold/)와
같은 방식으로 매일 실행에서 빼되, 링크가 깨지지 않게 루트 카드는 "거래 종료" 표시를 달아 그 자리에 둔다.

하는 일
1. site_data/stocks.json에서 그 종목을 빼고 뒤 종목의 cardRank를 하나씩 당긴다(검사기는 1..N 빈틈 없는 번호를 요구한다).
2. site_data/retired.json에 적는다(이름·종료일·사유·마지막 세션). 검사기와 타임라인 추출이 이 목록의 루트 카드를 건너뛴다.
3. v2/newcards/cfg/cfg_{t}.py와 v2/{T}_full_widget.html을 v2/newcards/retired/로 옮긴다 — 매일 실행·ETF 서명·새 공시 점검은
   cfg/와 v2/*_full_widget.html을 보므로 거기서 빠진다. 재무·배수 자료(v2/{T}_*.json, scripts/{T}_eps_history.json)는 그대로 둔다
   (다른 카드가 동종업 비교로 읽을 수 있다).
4. 루트 {T}_full_widget.html 맨 위에 거래 종료 띠를 넣는다(표식 주석 사이 — 다시 돌려도 한 번만).
5. 이 카드를 이전/다음으로 가리키던 이웃 카드(meta와 루트·v2 카드 파일)의 링크를 이 카드의 이전/다음으로 잇는다.
은행 카드(v2/newcards/bank/cfg/)는 아직 다루지 않는다 — 그 경우 멈춘다.
라이브(stock-widgets-redesign)는 자동 승격이 빠진 종목의 카드를 지운다(scripts/auto_promote.sh) — 거래 종료 띠가 달린 카드는 preview에만 남는다.
(2026-12-11부터 라이브는 내렸고 자동 승격은 꺼져 있다 — pipeline/site_ui/UI_DIFF.md 머리말.)
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
V2 = ROOT / "v2"
NEW = V2 / "newcards"
RETIRED_DIR = NEW / "retired"
RETIRED = ROOT / "site_data" / "retired.json"
START, END = "<!-- retired -->", "<!-- /retired -->"


def banner(name, T, date, reason, last):
    return (f'{START}\n<div style="background:#5c2b2b;color:#fff;padding:12px 18px;font:600 14px/1.5 \'Noto Sans KR\',sans-serif;'
            f'text-align:center">{name}({T})은 {date} {reason}로 거래가 끝났다. 아래 내용은 마지막 거래일 {last} 기준으로 멈춘 기록이고 '
            f'더 갱신하지 않는다.</div>\n{END}')


def git_mv(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "mv", str(src), str(dst)], cwd=ROOT, check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ticker")
    ap.add_argument("--date", required=True, help="거래가 끝난 날(YYYY-MM-DD)")
    ap.add_argument("--reason", required=True, help='"… 인수 완료(주당 15달러 현금)"처럼 "~로 거래가 끝났다" 앞에 올 말')
    a = ap.parse_args()
    T, t = a.ticker.upper(), a.ticker.lower()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", a.date):
        sys.exit("--date는 YYYY-MM-DD")
    cfg, v2card, rootcard = NEW / "cfg" / f"cfg_{t}.py", V2 / f"{T}_full_widget.html", ROOT / f"{T}_full_widget.html"
    sp = ROOT / "site_data" / "stocks.json"
    data = json.loads(sp.read_text(encoding="utf-8"))
    row = next((x for x in data["tickers"] if x["ticker"] == T), None)
    if row is None:
        sys.exit(f"{T}: 홈 목록에 없다")
    for p in (cfg, v2card, rootcard):
        if not p.exists():
            sys.exit(f"{T}: {p.relative_to(ROOT)} 없음 — 은행 카드이거나 이미 내린 카드다(이 스크립트는 일반 카드만 다룬다)")

    # 1. 홈 목록
    data["tickers"] = [x for x in data["tickers"] if x["ticker"] != T]
    for x in data["tickers"]:
        if x["cardRank"] > row["cardRank"]:
            x["cardRank"] -= 1
    sp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # 2. 내린 종목 목록
    last = (row.get("price") or {}).get("session") or row.get("cardAsOf")
    ret = json.loads(RETIRED.read_text(encoding="utf-8")) if RETIRED.exists() else {}
    ret[T] = {"name": row.get("name"), "href": row.get("href"), "retiredOn": a.date, "reason": a.reason, "lastSession": last}
    RETIRED.write_text(json.dumps(ret, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    # 5. 이웃 링크(옮기기 전에 meta를 읽는다)
    meta_dir = NEW / "meta"
    mine = json.loads((meta_dir / f"{t}.json").read_text(encoding="utf-8"))
    href = f'href="{T}_full_widget.html"'
    relinked = []
    for mp in sorted(meta_dir.glob("*.json")):
        if mp.stem == t:
            continue
        m = json.loads(mp.read_text(encoding="utf-8"))
        swaps = [(m[k], mine[k]) for k in ("prev", "next") if href in str(m.get(k, ""))]
        if not swaps:
            continue
        for k in ("prev", "next"):
            if href in str(m.get(k, "")):
                m[k] = mine[k]
        mp.write_text(json.dumps(m, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        N = mp.stem.upper()
        for card in (ROOT / f"{N}_full_widget.html", V2 / f"{N}_full_widget.html"):
            if not card.exists():
                continue
            h = card.read_text(encoding="utf-8")
            for old, new in swaps:
                if h.count(old) != 1:
                    sys.exit(f"{card.name}: 고칠 링크가 정확히 한 번 나와야 한다({h.count(old)}번) — {old[:60]}")
                h = h.replace(old, new)
            card.write_text(h, encoding="utf-8")
        relinked.append(N)

    # 3. 매일 실행에서 빼기
    git_mv(cfg, RETIRED_DIR / cfg.name)
    git_mv(v2card, RETIRED_DIR / v2card.name)

    # 4. 루트 카드에 띠
    h = rootcard.read_text(encoding="utf-8")
    b = banner(row.get("name") or T, T, a.date, a.reason, last)
    if START in h:
        h = re.sub(re.escape(START) + r".*?" + re.escape(END), lambda _m: b, h, count=1, flags=re.S)
    else:
        if h.count("<body>") != 1:
            sys.exit(f"{rootcard.name}: <body>가 정확히 하나여야 한다")
        h = h.replace("<body>", "<body>\n" + b, 1)
    rootcard.write_text(h, encoding="utf-8")

    print(f"{T}: 내렸다 — 홈 목록 {len(data['tickers'])}종목, 이웃 링크 고침 {relinked or '없음'}")
    print("다음: python3 pipeline/build_index.py && python3 pipeline/validate_site_data.py")


if __name__ == "__main__":
    main()
