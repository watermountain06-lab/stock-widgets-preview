#!/usr/bin/env python3
"""v2 기준 카드(NVDA)를 복제해 새 종목의 v2 카드 틀을 만든다 — 1단계 70장 변환의 첫 단계.

하는 일은 **기계적 치환뿐**이다. 숫자·문장은 그대로 NVDA 것이 남으므로, 이 스크립트를 돌린
뒤 v2/newcards/build.py가 데이터 블록·배열·문장을 채운다(실행 순서는 newcards/README.md — 2026-10-13. 옛 안내: CARD_ITEMS.md 순서).

치환하는 것
-----------
- 이름: `NVDA_` 상수, `nvdaXxx` id, 제목·배지·aria-label·툴팁의 "NVDA", 갱신 명령 주석
- 머리: 거래소·업종 줄, 회사명, 뒤로가기 막대(시총 순위·이전·다음 링크) — 루트 카드에서 읽는다
- 색: `:root`의 --accent 셋, 그리고 **틀에 박힌 NVDA 초록 리터럴**(차트 막대·선택 버튼·CCC 막대).
  AAPL 첫 변환 때 이 리터럴이 남아 AAPL 카드에 NVDA 초록이 칠해졌다(2026-09-24).

루트 카드({T}_full_widget.html)는 읽기만 한다. 대상 파일이 이미 있으면 멈춘다.

사용법
------
    python3 v2/clone_card.py AAPL
    python3 v2/clone_card.py AAPL --force     # 이미 있는 v2 작업본을 덮어쓴다(주의)
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(HERE, "newcards"))
import head_meta  # noqa: E402 — <head> 제목·description·OG·favicon(2026-11-08). 규칙은 그 파일에
TEMPLATE = os.path.join(HERE, "newcards", "template", "NVDA_template.html")   # 테마 전 NVDA 틀(2026-10-07) — 공개 NVDA 카드는 밝은 테마가 입혀져 cfg 치환 문자열이 맞지 않는다. 틀 수준 수정은 이 파일에

# 틀(NVDA)의 브랜드 색. --accent 셋과, 틀 안에 리터럴로 박힌 초록.
NVDA_ACCENT = ("#76b900", "#aeff20", "#3b5d00")
NVDA_RGB = "118,185,0"
# 루트 카드의 강조색이 회색 계열이라 비교 막대(회색)와 구분이 안 되는 종목은 브랜드 색으로 덮어쓴다(2026-09-30 사용자, LRCX).
ACCENT_OVERRIDE = {"LRCX": ("#0074c8", "#6cb4ea", "#0b2a4a")}
# 화면 표기가 파일 이름과 다른 종목(점 들어간 클래스 주식). 파일·상수 이름은 키 그대로 쓴다.
DISPLAY = {"BRKB": "BRK.B"}



# 어두운 배경(--bg2 #1a1d27)에서 브랜드 색이 글자로 읽히게 밝기만 올린다(색조·채도 유지, 2026-09-29 사용자 지적 — ABBV
# #16294a·V #1a1f71처럼 짙은 남색이 뉴스·내재가치 글자에서 거의 안 보였다). 문턱: --accent 대비 4.5 이상(작은 글자·배지),
# --accent2 대비 7 이상(강조 글자). --accent3(그라데이션·배경용 어두운 색)은 그대로 둔다.
_CARD_BG = "#1a1d27"


def _lum(hx):
    r, g, b = (int(hx[i:i + 2], 16) / 255 for i in (1, 3, 5))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def _contrast(a, b=_CARD_BG):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def _lighten_to(hx, target):
    import colorsys
    r, g, b = (int(hx[i:i + 2], 16) / 255 for i in (1, 3, 5))
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    while _contrast(hx) < target and l < 0.97:
        l = min(0.97, l + 0.01)
        hx = "#%02x%02x%02x" % tuple(round(c * 255) for c in colorsys.hls_to_rgb(h, l, s))
    return hx


def readable_accents(a1, a2, a3):
    return _lighten_to(a1, 4.5), _lighten_to(a2, 7.0), a3

def rgb(hexcol):
    h = hexcol.lstrip("#")
    return ",".join(str(int(h[i:i + 2], 16)) for i in (0, 2, 4))


def root_meta(t):
    """루트 카드에서 새 카드 머리에 쓸 값을 읽는다.
    2026-10-07부터 루트 카드는 v2 카드의 사본이라(홈 카드 교체) 옛 루트 카드에서 한 번 뽑아 둔 값(newcards/legacy_meta)을 먼저 쓴다 —
    cfg가 옛 머리 문구를 찾아 고치므로(ASML·CVX·XOM) v2 사본에서 읽으면 멈춘다."""
    legacy = os.path.join(HERE, "newcards", "legacy_meta", f"{t.lower()}.json")
    if os.path.exists(legacy):
        m = json.load(open(legacy, encoding="utf-8"))
        m["accent"] = tuple(m["accent"])
        return m
    path = os.path.join(REPO, f"{t}_full_widget.html")
    h = open(path, encoding="utf-8").read()
    d = DISPLAY.get(t, t)

    def need(pat, what):
        m = re.search(pat, h, re.S)
        if not m:
            sys.exit(f"루트 카드에서 {what}를 못 찾았다: {path}")
        return m

    acc = need(r"--accent:\s*(#[0-9a-fA-F]{6});\s*--accent2:\s*(#[0-9a-fA-F]{6});\s*--accent3:\s*(#[0-9a-fA-F]{6});", "--accent 셋")
    sub = need(r'<span class="ticker-badge">' + re.escape(d) + r'</span>\s*<span[^>]*>([^<]+)</span>', "거래소·업종 줄")
    name = need(r'<div class="company-name">([^<]+)</div>', "회사명")
    cur = need(r'<span class="back-bar-current">([^<]+)</span>', "뒤로가기 막대 현재 표시")
    prev = re.search(r'<(?:a|span) class="back-bar-nav[^"]*"[^>]*>◀[^<]*</(?:a|span)>', h)
    nxt = re.search(r'<(?:a|span) class="back-bar-nav[^"]*"[^>]*>[^<]*▶</(?:a|span)>', h)
    if not prev or not nxt:
        sys.exit(f"루트 카드의 이전·다음 링크를 못 찾았다: {path}")
    return {"accent": acc.groups(), "sub": sub.group(1), "name": name.group(1),
            "current": cur.group(1), "prev": prev.group(0), "next": nxt.group(0)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ticker")
    ap.add_argument("--force", action="store_true")
    # 루트 카드가 없는 새 종목(71위부터, 2026-10-01): 머리 값(accent 셋·거래소 줄·회사명·현재 표시·이전·다음 링크 HTML)을 JSON으로 준다
    ap.add_argument("--meta", help="루트 카드 대신 쓸 머리 값 JSON 파일")
    t = ap.parse_args().ticker.upper()
    lo = t.lower()
    force = ap.parse_args().force
    meta_json = ap.parse_args().meta
    dst = os.path.join(HERE, f"{t}_full_widget.html")
    if os.path.exists(dst) and not force:
        sys.exit(f"이미 있다: {dst} (덮어쓰려면 --force)")

    meta = json.load(open(meta_json)) if meta_json else root_meta(t)
    h = open(TEMPLATE, encoding="utf-8").read()

    def one(old, new):
        nonlocal h
        n = h.count(old)
        if n != 1:
            sys.exit(f"틀에서 정확히 한 번 나와야 한다 ({n}번): {old[:70]}")
        h = h.replace(old, new)

    # 1. 머리 — 틀의 NVDA 값을 루트 카드 값으로. 링크 치환보다 먼저 이름을 바꾸면
    #    "NVDA_full_widget.html" 이전 링크까지 바뀐다(AAPL 첫 시도에서 실제로 났다).
    h = h.replace("NVDA_", f"{t}_")
    h = re.sub(r"\bnvda(?=[A-Z])", lo, h)
    d = DISPLAY.get(t, t)
    h = head_meta.apply(h, t, d)   # 틀의 head-meta 블록(NVDA 값)을 이 종목 값으로(한글명은 site_data/stocks.json)
    one('<span class="ticker-badge">NVDA</span>', f'<span class="ticker-badge">{d}</span>')
    one("NASDAQ · AI 반도체", meta["sub"])
    one('<div class="company-name">NVIDIA Corporation</div>', f'<div class="company-name">{meta["name"]}</div>')
    one('<span class="back-bar-current">NVDA · 시총 1위</span>', f'<span class="back-bar-current">{meta["current"]}</span>')
    one('<span class="back-bar-nav disabled">◀ 이전</span>', meta["prev"])
    m = re.search(r'<a class="back-bar-nav" href="[A-Z]+_full_widget\.html">다음 [A-Z]+ ▶</a>', h)
    if not m:
        sys.exit("틀의 다음 링크를 못 찾았다")
    h = h[:m.start()] + meta["next"] + h[m.end():]
    h = h.replace('aria-label="NVDA ', f'aria-label="{d} ')
    one("지난 5년 NVDA 자신의 배수", f"지난 5년 {d} 자신의 배수")
    h = re.sub(r"(python3 v2/build_[a-z_]+\.py) NVDA", rf"\1 {t}", h)
    h = h.replace("stockanalysis.com/stocks/nvda/", f"stockanalysis.com/stocks/{d.lower().replace('.', '-')}/")

    # 2. 색
    a1, a2, a3 = readable_accents(*ACCENT_OVERRIDE.get(t, meta["accent"]))
    h = h.replace(f"--accent: {NVDA_ACCENT[0]}; --accent2: {NVDA_ACCENT[1]}; --accent3: {NVDA_ACCENT[2]};",
                  f"--accent: {a1}; --accent2: {a2}; --accent3: {a3};")
    h = h.replace(f"rgba({NVDA_RGB},", f"rgba({rgb(a1)},").replace("#76b900", a1).replace("#9fdb2f", a2)
    # #9fdb2f의 rgba 표기(상세 보기 버튼·활동성 아이콘·선택된 배수 항목) — 놓쳤던 것을 Codex가 MSFT에서 잡았다.
    h = h.replace("rgba(159,219,47,", f"rgba({rgb(a2)},")

    # 4. NVDA 전용 툴팁 문장 — 그대로 복제되면 새 카드에 NVDA 사실이 뜬다(AAPL 첫 변환 때 Codex가 잡음).
    #    "확인 필요"로 바꿔 두고 새 종목 사실로 다시 쓴다. 상수 {T}_SCORES도 다시 채울 것.
    for old in ("장기차입금이 반년 사이 $7.5B → $32.4B로 늘어 차입금의존도가 4.1%에서 10.4%가 됐다.",
                "⚠ PER이 구조적으로 내려오는 중이라 과거 분포는 현재보다 높게 잡힌다 —"):
        if old in h:
            h = h.replace(old, "(확인 필요 — NVDA 문장 자리)")
    h = h.replace(' "자기 역사상 싸다"가 "지금 싸다"를 뜻하지 않는다.', "")
    h = h.replace("분기(Q2 FY27), 성장률은", "분기(확인 필요), 성장률은")

    open(dst, "w", encoding="utf-8").write(h)

    # 3. 남은 NVDA 흔적 — 이전 카드 링크 외에는 전부 이후 단계에서 채울 NVDA 내용이다.
    left = [(i + 1, l.strip()[:110]) for i, l in enumerate(h.split("\n"))
            if re.search(r"nvda|nvidia", l, re.I)]
    print(f"작성: {dst}")
    print(f"남은 NVDA 흔적 {len(left)}줄 (데이터 블록·산문·뉴스는 다음 단계에서 교체):")
    for n, l in left:
        print(f"  {n}: {l}")
    for lit in ("118,185,0", "159,219,47", "#76b900", "#9fdb2f", "#aeff20", "#3b5d00", "#4d7a00"):
        if lit in h:
            print(f"⚠ NVDA 색 리터럴이 남았다: {lit}")


if __name__ == "__main__":
    main()
