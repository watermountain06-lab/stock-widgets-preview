#!/usr/bin/env python3
"""카드 <head>의 제목·description·OG·favicon을 한 곳에서 만든다(2026-11-08, 벤치마크 뒤 1단계).

왜: 332장 카드 제목이 전부 "T 종합 분석 위젯 (재설계 조립본 v1)"(개발 꼬리표)였고 description·OG·favicon이 없어서
공유 링크·검색 결과·브라우저 탭에 썰렁하게 보였다. 사이트 대상이 "미국 주식 초보"로 정해져(11-08) 제목은 한글 회사명을 앞에 둔다.

쓰는 곳
- v2/clone_card.py: 틀을 복제할 때 apply()로 그 종목 값으로 바꾼다(매일 재생성되므로 여기만 고치면 전 카드에 간다).
- 틀(newcards/template/NVDA_template.html)·은행 base·BRKB/SPCX(제자리 수정 카드)·루트/v2 카드 일괄: `python3 head_meta.py 파일...`
  (파일 이름의 티커로 값을 만든다. 같은 파일에 다시 돌려도 결과가 같다 — 표식 주석 사이를 통째로 바꾼다.)

규칙
- 제목: "{한글명} {표시 티커} 내재가치·판정 — US stock 가치를 말하다". 한글명은 site_data/stocks.json의 name(없으면 티커만).
- description: 카드에 실제로 있는 것만 적는다(내재가치·판정 7단계·재무 점수·동종업 비교·예상밴드). 판정 결과·숫자는 날마다 바뀌므로 넣지 않는다.
- OG 이미지는 아직 없다(파일을 두면 라이브 승격 관문 3(파일 화이트리스트)에 걸린다 — UI_DIFF.md 2절). favicon은 같은 이유로
  파일이 아니라 data URI(SVG)로 넣는다. 라이브 cards/ 폴더로 그대로 복사돼도 경로가 깨지지 않는다.
- 표식 `<!-- head-meta -->` … `<!-- /head-meta -->` 사이가 이 모듈 소유다. 옛 `<title>…</title>` 한 줄은 처음 적용 때 이 블록으로 바뀐다.
"""
import base64
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
SITE = "US stock 가치를 말하다"
START, END = "<!-- head-meta -->", "<!-- /head-meta -->"

# 브랜드 표시 ◧(왼쪽 반 채운 네모)를 보라(#6851cd, today.css --purple) 둥근 네모 위에 — 32px에서도 읽히게 굵게.
_SVG = ("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'>"
        "<rect width='32' height='32' rx='7' fill='#6851cd'/>"
        "<rect x='7' y='8' width='9' height='16' fill='#fff'/>"
        "<rect x='16' y='9' width='8' height='14' fill='none' stroke='#fff' stroke-width='2'/>"
        "</svg>")
FAVICON = "data:image/svg+xml;base64," + base64.b64encode(_SVG.encode()).decode()

_KO = None


def ko_name(ticker):
    """site_data/stocks.json의 한글 회사명. 없으면 ''."""
    global _KO
    if _KO is None:
        try:
            d = json.load(open(os.path.join(REPO, "site_data", "stocks.json"), encoding="utf-8"))
            _KO = {x["ticker"]: x.get("name", "") for x in d["tickers"]}
        except (OSError, KeyError, ValueError):
            _KO = {}
    return _KO.get(ticker.upper(), "")


def _esc(s):
    return s.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")


def block(ticker, display=None, ko=None):
    """<head>에 들어갈 줄들(표식 포함). display는 화면 표기(BRKB→BRK.B), ko는 한글명."""
    d = display or ticker
    ko = ko if ko is not None else ko_name(ticker)
    who = f"{ko} {d}" if ko else d
    title = f"{who} 내재가치·판정 — {SITE}"
    desc = (f"{who} 공시 기반 분석 카드. 내재가치(DCF 세 시나리오)·판정 7단계·재무 점수·동종업 비교·예상밴드로 "
            f"지금 싼지 비싼지 근거와 함께 봅니다. 매일 갱신.")
    lines = [
        START,
        f"<title>{_esc(title)}</title>",
        f'<meta name="description" content="{_esc(desc)}">',
        f'<meta property="og:type" content="article">',
        f'<meta property="og:site_name" content="{_esc(SITE)}">',
        f'<meta property="og:locale" content="ko_KR">',
        f'<meta property="og:title" content="{_esc(title)}">',
        f'<meta property="og:description" content="{_esc(desc)}">',
        f'<meta name="twitter:card" content="summary">',
        f'<link rel="icon" type="image/svg+xml" href="{FAVICON}">',
        END,
    ]
    return "\n".join(lines)


_OLD_TITLE = re.compile(r"^[ \t]*<title>[^\n]*</title>[ \t]*$", re.M)
_BLOCK = re.compile(re.escape(START) + r".*?" + re.escape(END), re.S)


def apply(html, ticker, display=None, ko=None):
    """옛 <title> 한 줄(또는 이미 있는 표식 블록)을 이 종목의 블록으로 바꾼다. 둘 다 없으면 ValueError."""
    new = block(ticker, display, ko)
    if _BLOCK.search(html):
        return _BLOCK.sub(lambda _m: new, html, count=1)
    if len(_OLD_TITLE.findall(html)) != 1:
        raise ValueError(f"{ticker}: <title> 줄이 정확히 하나여야 한다 ({len(_OLD_TITLE.findall(html))}개)")
    return _OLD_TITLE.sub(lambda _m: new, html, count=1)


def ticker_of(path):
    """파일 이름에서 티커. NVDA_full_widget.html·JPM_base.html·NVDA_template.html → NVDA."""
    return os.path.basename(path).split("_")[0].upper()


DISPLAY = {"BRKB": "BRK.B"}

if __name__ == "__main__":
    paths = sys.argv[1:]
    if not paths:
        sys.exit("사용: head_meta.py 파일...")
    n = 0
    for p in paths:
        t = ticker_of(p)
        h = open(p, encoding="utf-8").read()
        h2 = apply(h, t, DISPLAY.get(t, t))
        if h2 != h:
            open(p, "w", encoding="utf-8").write(h2)
            n += 1
    print(f"고침 {n}/{len(paths)}")
