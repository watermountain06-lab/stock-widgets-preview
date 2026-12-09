#!/usr/bin/env python3
"""은행 사전 등록 7판 초안(11-2·11-3·11-7, 2026-10-11) — companyfacts에 없는 값을 10-Q·10-K 원문 인라인 XBRL에서 분기별로 모은다.

companyfacts(SEC 요약 자료)에는 표준 태그만 있다. 우선주 장부금액을 회사 고유 태그로 적는 은행(BAC 10-Q),
무형자산을 회사 고유 태그로 적거나 아예 표시하지 않는 은행(WFC·PNC·JPM 10-Q), CET1 비율 태그는 원문을 봐야 한다.
값마다 그 공시의 접수번호·접수일을 붙여 가용일 규칙(11-0)을 지킨다. 결과는 커밋하는 파일이라 Actions 캐시와 상관없이 이어진다.

    python3 v2/adapters/bank_sec_values.py            # 카드 9곳 + 동종업 13곳, 없는 분기만 더한다
    python3 v2/adapters/bank_sec_values.py BAC WFC

결과: v2/research/bank_sec_values.json
  {T: {분기말: {"form", "accn", "filed", "pref", "pref_tag", "ia", "ia_tag", "cet1", "cet1_tag"}}}
  pref·ia·cet1이 None이면 그 공시 원문에 없다는 뜻(0이 아니다). 받기·읽기에 실패한 분기는 적지 않는다(다음 실행에서 다시).
  8판 §1(research/bank_v8_design.md): bank_sec_tags.json 우선주 항목에 equity_member가 있는 은행(PNC)은 "pref_member"·"apic"도 적는다.
"""
import html as htmlmod
import json
import os
import re
import sys
import time
import urllib.request
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.dirname(HERE)
OUT = os.path.join(V2, "research", "bank_sec_values.json")
TAGS = os.path.join(V2, "research", "bank_sec_tags.json")
CACHE = os.path.join(V2, ".sec_cache", "ixbrl_bank")
import pathlib as _pl, sys as _sys   # SEC User-Agent는 scripts/sec_ua.py 한 곳에서 읽는다 — 메일 주소를 저장소에 적지 않는다(2026-12-09)
_sys.path.append(str(next(p for p in _pl.Path(__file__).resolve().parents if (p / "scripts" / "sec_ua.py").exists()) / "scripts"))
import sec_ua   # noqa: E402
UA = sec_ua.ua()
EXTRACT_VERSION = 2   # 8판 §1-3: 캐시에 단위(measure)도 저장 — 1판 캐시(판 키 없는 목록)는 단위가 없다
SINCE = "2020-06-30"   # 5년 자기 이력 + 출발 TTM·기초 자본
CARDS = {"JPM": "0000019617", "BAC": "0000070858", "WFC": "0000072971", "GS": "0000886982", "MS": "0000895421",
         "C": "0000831001", "AXP": "0000004962", "SCHW": "0000316709", "COF": "0000927628", "BNY": "0001390777", "USB": "0000036104", "SYF": "0001601712", "RJF": "0000720005", "MTB": "0000036270", "PNC": "0000713676", "RF": "0001281761", "CFG": "0000759944", "KEY": "0000091576", "TFC": "0000092230", "FITB": "0000035527", "HBAN": "0000049196"}
IA_STD = ["us-gaap:IntangibleAssetsNetExcludingGoodwill", "us-gaap:FiniteLivedIntangibleAssetsNet",
          "us-gaap:IndefiniteLivedIntangibleAssetsExcludingGoodwill", "us-gaap:OtherIntangibleAssetsNet"]
IA_CUSTOM = re.compile(r"^(?!us-gaap:)\w+:\w*Intangible\w*$", re.I)
IA_SKIP = re.compile(r"MortgageServicing|IncludingGoodwill|Gross|Accumulated|Amortization|Impairment|Acquired|Addition|DeferredTax|Useful|Goodwill(?!$)|AndGoodwill|Translation", re.I)


def _get(url, raw=False):
    for k in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            b = urllib.request.urlopen(req, timeout=90).read()
            time.sleep(0.12)
            return b if raw else b.decode("utf-8", "ignore")
        except Exception:
            if k == 3:
                raise
            time.sleep(2 + 3 * k)


def filings(cik):
    """10-Q·10-K(정정 제외) [(분기말, 접수일, 접수번호, 주 문서)] — 최근 목록과 옛 목록 페이지 모두."""
    sub = json.loads(_get(f"https://data.sec.gov/submissions/CIK{cik}.json"))["filings"]
    pages = [sub["recent"]] + [json.loads(_get(f"https://data.sec.gov/submissions/{f['name']}")) for f in sub.get("files", [])
                                if f.get("filingTo", "9999") >= SINCE]
    out = {}
    for p in pages:
        for i, form in enumerate(p["form"]):
            rd = p["reportDate"][i]
            if form in ("10-Q", "10-K") and rd and rd >= SINCE and rd[5:] in ("03-31", "06-30", "09-30", "12-31"):
                key = rd
                cand = (rd, p["filingDate"][i], p["accessionNumber"][i], p["primaryDocument"][i], form)
                if key not in out or cand[1] < out[key][1]:   # 가장 먼저 접수된 원 공시
                    out[key] = cand
    return [out[k] for k in sorted(out)]


def _parse(h):
    ctx = {}
    for m in re.finditer(r'<xbrli:context id="([^"]+)">(.*?)</xbrli:context>', h, re.S):
        body = m.group(2)
        dims = tuple(sorted(re.findall(r'<xbrldi:explicitMember dimension="([^"]+)">\s*([^<\s]+)\s*</xbrldi:explicitMember>', body)))
        s = re.search(r"<xbrli:startDate>([^<]+)", body)
        e = re.search(r"<xbrli:endDate>([^<]+)", body) or re.search(r"<xbrli:instant>([^<]+)", body)
        ctx[m.group(1)] = (s.group(1) if s else None, e.group(1) if e else None, dims)
    out = []
    for m in re.finditer(r"<ix:nonFraction([^>]*)>(.*?)</ix:nonFraction>", h, re.S):
        a = m.group(1)
        if 'xsi:nil="true"' in a:
            continue
        name = re.search(r'name="([^"]+)"', a).group(1)
        c = ctx.get(re.search(r'contextRef="([^"]+)"', a).group(1))
        if not c:
            continue
        txt = htmlmod.unescape(re.sub(r"<[^>]+>", "", m.group(2))).replace(",", "").strip()
        fmt = re.search(r'format="([^"]+)"', a)
        if fmt and ("zerodash" in fmt.group(1) or "fixed-zero" in fmt.group(1)):
            v = 0.0
        else:
            try:
                v = float(txt)
            except ValueError:
                continue
        sc = re.search(r'scale="(-?\d+)"', a)
        v *= 10 ** int(sc.group(1) if sc else 0)
        if 'sign="-"' in a:
            v = -v
        out.append((name, c[0], c[1], c[2], v))
    return out


def _parse_instance(x):
    """XBRL 인스턴스(EDGAR가 인라인 원문에서 뽑아 둔 {문서}_htm.xml) — 사실이 한 파일에 다 있다(여러 문서로 나뉜 10-K도)."""
    units = {}
    for m in re.finditer(r'<(?:xbrli:)?unit id="([^"]+)">(.*?)</(?:xbrli:)?unit>', x, re.S):
        ms = [u.strip() for u in re.findall(r"<(?:xbrli:)?measure>([^<]+)<", m.group(2))]
        units[m.group(1)] = "/".join(ms) if "divide" in m.group(2) else "*".join(ms)
    ctx = {}
    for m in re.finditer(r'<(?:xbrli:)?context id="([^"]+)">(.*?)</(?:xbrli:)?context>', x, re.S):
        body = m.group(2)
        dims = tuple(sorted(re.findall(r'<xbrldi:explicitMember dimension="([^"]+)">\s*([^<\s]+)\s*</xbrldi:explicitMember>', body)))
        if "typedMember" in body:
            dims += (("typed", "typed"),)
        s_ = re.search(r"<(?:xbrli:)?startDate>([^<]+)", body)
        e_ = re.search(r"<(?:xbrli:)?endDate>([^<]+)", body) or re.search(r"<(?:xbrli:)?instant>([^<]+)", body)
        ctx[m.group(1)] = (s_.group(1).strip() if s_ else None, e_.group(1).strip() if e_ else None, dims)
    out = []
    for m in re.finditer(r'<([A-Za-z][\w-]*:[A-Za-z]\w*)\s([^>]*contextRef="([^"]+)"[^>]*)>([^<]*)</\1>', x):
        name, attrs, cref, txt = m.groups()
        if "unitRef=" not in attrs or cref not in ctx:
            continue
        try:
            v = float(txt.strip())
        except ValueError:
            continue
        c = ctx[cref]
        u = re.search(r'unitRef="([^"]+)"', attrs)
        out.append((name, c[0], c[1], c[2], v, units.get(u.group(1))))
    return out


def cache_version(accn):
    """캐시 판 — 없으면 None, 판 키 없는 목록(옛 캐시)은 1."""
    p = os.path.join(CACHE, f"{accn}.json")
    if not os.path.exists(p):
        return None
    raw = json.load(open(p))
    return raw.get("v", 1) if isinstance(raw, dict) else 1


INC = "us-gaap:StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"


def _has_se(fs, end, alt_se):
    """결산일·차원 없음 자본이 있는가 — alt_se(9판 §1-3, se_incl_nci 표의 은행)면 포함 자본(USD)도 인정."""
    return any(not x[1] and x[2] == end and not x[3] and (x[0] == "us-gaap:StockholdersEquity" or
               (alt_se and x[0] == INC and len(x) > 5 and x[5] == "iso4217:USD")) for x in fs)


def facts6(cik, accn, primary, end, refetch=False, alt_se=False):
    """그 공시의 XBRL 사실 (이름, 시작, 끝, 차원, 값, 단위). 접수번호마다 한 번 받아 둔다 — 1판 캐시면 단위 None.
    refetch면 캐시를 무시하고 원문을 다시 받는다(8판 §1-3 — 판단은 main이 한다)."""
    os.makedirs(CACHE, exist_ok=True)
    p = os.path.join(CACHE, f"{accn}.json")
    # 그 결산일 자본이 인스턴스에 없던 공시 — 결산일이 1년 넘게 지난 옛 분기만 표식으로 다시 받지 않는다(TFC 2021~2025 22건이 수집마다
    # 다시 받아 실패, 안건 E73). 최근 분기는 일시적 결함일 수 있어 매번 다시 받고, 정상 캐시가 있으면 그쪽이 먼저(Codex 2026-11-19)
    nose = os.path.join(CACHE, f"{accn}.noSE")
    _old = (date.today() - date.fromisoformat(end)).days > 365
    # 9판 §1-3: alt_se 은행은 포함 자본 경로로 아직 확인하지 않은 표식(alt 줄 없음)만 한 번 다시 받는다
    _alt_tried = os.path.exists(nose) and "alt" in open(nose).read().split()
    if os.path.exists(nose) and not refetch and _old and not os.path.exists(p) and (not alt_se or _alt_tried):
        raise ValueError(f"{accn}: {end} 자본이 인스턴스에 없다(표식)")
    if os.path.exists(p) and not refetch:
        raw = json.load(open(p))
        rows = raw["facts"] if isinstance(raw, dict) else raw
        return [tuple(x[:3]) + (tuple(tuple(d) for d in x[3]), x[4], x[5] if len(x) > 5 else None) for x in rows]
    base = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accn.replace('-', '')}/"
    names = [x["name"] for x in json.loads(_get(base + "index.json"))["directory"]["item"]]
    inst = [n for n in names if n.endswith("_htm.xml")] or [n for n in names if re.search(r"\d{8}\.xml$", n) and not re.search(r"_(cal|def|lab|pre)\.xml$", n)]
    if not inst:
        raise ValueError(f"{accn}: XBRL 인스턴스 파일이 없다")
    fs = _parse_instance(_get(base + inst[0]))
    if not _has_se(fs, end, alt_se):
        if _old:
            open(nose, "w").write(end + ("\nalt\n" if alt_se else "\n"))
        raise ValueError(f"{accn}: {end} 자본이 인스턴스에 없다")
    json.dump({"v": EXTRACT_VERSION, "facts": fs}, open(p, "w"))
    if os.path.exists(nose):
        os.remove(nose)
    return fs


def facts(cik, accn, primary, end, refetch=False):
    """그 공시의 XBRL 사실 (이름, 시작, 끝, 차원, 값) — 단위 없이(7판 값 계산용)."""
    return [x[:5] for x in facts6(cik, accn, primary, end, refetch)]


def member_values(fs6, end, em):
    """8판 §1-2: concept·결산일 시점·차원이 정확히 그 축·멤버 하나이고 단위 USD인 사실, 차원 없는 AdditionalPaidInCapital(USD).
    같은 결산일 값이 여럿이면 모두 같을 때만 그 값, 다르면 None."""
    one = lambda vs: vs[0] if vs and len(set(vs)) == 1 else None
    pm = [v for n, s, e, d, v, u in fs6 if n == em["concept"] and not s and e == end and d == ((em["axis"], em["member"]),) and u == "iso4217:USD"]
    ap = [v for n, s, e, d, v, u in fs6 if n == "us-gaap:AdditionalPaidInCapital" and not s and e == end and not d and u == "iso4217:USD"]
    return {"pref_member": one(pm), "apic": one(ap)}


def incl_nci_se(fs6, end, cik, filed):
    """9판 §1-2: (se, inc, nci, 경로, 버린 사유). 차원 없는 StockholdersEquity가 없는 분기만 부른다.
    값이 여럿이면 모두 같을 때만. ③(0)은 인스턴스에 MinorityInterest·비지배지분 멤버가 전혀 없고, 그 공시 접수일까지 접수된
    companyfacts MinorityInterest의 결산일 이전 가장 늦은 값이 0(또는 없음)일 때만."""
    def one(vs):
        return (None, "없음") if not vs else ((vs[0], None) if len(set(vs)) == 1 else (None, "충돌"))
    usd = lambda u: u == "iso4217:USD"
    fs6 = [(n, s_, e, tuple(tuple(x) for x in d), v, u) for n, s_, e, d, v, u in fs6]   # 차원을 튜플로 정규화(c2 Fable 사소)
    inc, why = one([v for n, s, e, d, v, u in fs6 if n == INC and not s and e == end and not d and usd(u)])
    if inc is None:
        return None, None, None, None, "포함 자본 " + why
    m1, w1 = one([v for n, s, e, d, v, u in fs6 if n == "us-gaap:MinorityInterest" and not s and e == end and not d and usd(u)])
    m2, w2 = one([v for n, s, e, d, v, u in fs6 if n == INC and not s and e == end and usd(u)
                  and d == (("us-gaap:StatementEquityComponentsAxis", "us-gaap:NoncontrollingInterestMember"),)])
    if "충돌" in (w1, w2) or (m1 is not None and m2 is not None and m1 != m2):
        return None, inc, None, None, "비지배지분 충돌"
    if m1 is not None or m2 is not None:
        nci, path = (m1, "①") if m1 is not None else (m2, "②")
    else:
        any_mi = any(n == "us-gaap:MinorityInterest" for n, s, e, d, v, u in fs6)
        any_mem = any(e == end and not s and any(m_ == "us-gaap:NoncontrollingInterestMember" for _, m_ in d) for n, s, e, d, v, u in fs6)
        sys.path.insert(0, HERE)
        import bank_rim as br
        cf = [f for f in br._facts(cik, "MinorityInterest") if "start" not in f and f["end"] <= end and f["filed"] <= filed]
        last = max((f["end"] for f in cf), default=None)
        if any_mi or any_mem or (last and any(f["val"] != 0 for f in cf if f["end"] == last)):
            return None, inc, None, None, "비지배지분 미확인"
        nci, path = 0.0, "③"
    if not (0 <= nci < 0.05 * inc):
        return None, inc, nci, path, "값 검사"
    return inc - nci, inc, nci, path, None


def pick(fs, end, names):
    for n in names:   # 태그 이름 대소문자가 해마다 다르다(BAC RedeemableandNonRedeemable → RedeemableAndNonRedeemable)
        v = [x for nm, s, e, d, x in fs if nm.lower() == n.lower() and e == end and not s and not d]
        if v:
            return v[0], n
    return None, None


def values(T, cik, fs, end, tags):
    pt = tags["preferred"].get(T, {})
    pref, ptag = (None, None) if pt.get("path") or not pt.get("tags") else pick(fs, end, pt["tags"])
    ia, itag = pick(fs, end, IA_STD[:1])
    if ia is None:   # 유한 + 비한정을 함께 적은 은행은 둘을 더한다(1-2와 같다 — 첫 태그만 쓰면 비한정만큼 TCE가 커진다, Codex 2차)
        f_, _ = pick(fs, end, ["us-gaap:FiniteLivedIntangibleAssetsNet"])
        i_, _ = pick(fs, end, ["us-gaap:IndefiniteLivedIntangibleAssetsExcludingGoodwill"])
        ia, itag = ((f_ or 0) + (i_ or 0), "Finite+Indefinite") if (f_ is not None or i_ is not None) else pick(fs, end, IA_STD[3:])
    if ia is None:   # 11-3: 회사 고유 무형자산 태그(MSR·영업권 포함 이름 제외)
        cust = sorted({n for n, s, e, d, x in fs if e == end and not s and not d and IA_CUSTOM.match(n) and not IA_SKIP.search(n)})
        ia, itag = pick(fs, end, cust) if cust else (None, None)
    # 11-3 TCE는 무형자산에서 MSR을 뺀 값 — 무형자산 태그에 MSR을 함께 담는 은행은 지정한 태그만큼 덜어 낸다(USB "Other intangible assets"
    # $4,999M 안에 MSR $3,177M, 2026-06-30 — Fable 2026-10-17). 지정이 없으면 그대로.
    for mt in tags.get("ia_minus", {}).get(T, []):
        m_, _ = pick(fs, end, [mt])
        if ia is not None and m_ is not None:
            ia, itag = ia - m_, f"{itag} − {mt}"
    ct = tags["cet1"].get(T, tags["cet1"]["_default"])["tag"]
    cet1, ctag = pick(fs, end, [ct, "us-gaap:CommonEquityTierOneCapitalRatio"])
    if cet1 is None:   # 표준방식(Standardized) 값 — 지주회사(연결·모회사) 것만, 은행 자회사 값은 뺀다(WFC 2026-06 10.26%, 자회사 12.07%)
        v = [x for nm, s, e, d, x in fs if nm.lower() in (ct.lower(), "us-gaap:commonequitytieronecapitalratio") and e == end and not s and d
             and any(re.search(r"Standardized", m_, re.I) for _, m_ in d)
             and all(re.search(r"Standardized|ParentCompany|Consolidated", m_, re.I) for _, m_ in d)]
        cet1, ctag = (v[0], ct + " (Standardized)") if len(set(v)) == 1 else (None, None)
    iss, _ = pick(fs, end, ["us-gaap:CommonStockSharesIssued"])
    tr, _ = pick(fs, end, ["us-gaap:TreasuryStockCommonShares", "us-gaap:TreasuryStockShares", "wfc:TreasuryStockCommonAndPreferredShares"])   # WFC는 회사 고유 태그(보통주·우선주 합 — 우선주 자기주식은 없다고 보고 대조로 확인)
    so, _ = pick(fs, end, ["us-gaap:CommonStockSharesOutstanding"])
    sh = iss - tr if iss and tr and iss > tr else so   # 1-6과 같은 순서(발행 − 자기주식, 없으면 유통) — companyfacts에 늦게 들어온 분기(WFC 2023~2024)용
    se, _ = pick(fs, end, ["us-gaap:StockholdersEquity"])
    gw, _ = pick(fs, end, ["us-gaap:Goodwill"])
    return {"pref": pref, "pref_tag": ptag, "ia": ia, "ia_tag": itag, "cet1": cet1, "cet1_tag": ctag, "shares": sh, "se": se, "gw": gw}


def peers():
    sys.path.insert(0, HERE)
    sys.path.insert(0, V2)
    import bank_card as bc
    return {r["ticker"]: str(r["cik"]).zfill(10) for r in bc.su.sp500_rows() if r.get("subIndustry") in bc.SUBS}


def main():
    args = sys.argv[1:]
    stamp = args[args.index("--stamp") + 1] if "--stamp" in args else None   # 실패가 없을 때만 남기는 완료 표식(rebuild.sh 하루 한 번 전체 수집, Codex r2)
    want = [a.upper() for a in args if not a.startswith("--") and a != stamp]
    banks = {**peers(), **CARDS}
    if want:
        banks = {t: banks[t] for t in want}
    tags = json.load(open(TAGS))
    data = json.load(open(OUT)) if os.path.exists(OUT) else {}
    fails = []   # 목록·원문 실패 요약(마지막 줄 — rebuild.sh의 tail -1이 보여 준다, Codex 2026-11-06)
    new_alt = []   # 9판 §1-5: 새로 쓴 incl_nci 레코드(은행·분기·경로)
    for T, cik in sorted(banks.items()):
        have = data.setdefault(T, {})
        em = tags["preferred"].get(T, {}).get("equity_member")
        try:
            fl = filings(cik)
        except Exception as e:
            print(f"{T}: 목록 실패 {type(e).__name__}")
            fails.append(f"{T} 목록")
            continue
        alt = T in tags.get("se_incl_nci", {})   # 9판 §1: 표에 적힌 은행만 포함 자본 경로
        added = 0
        for end, filed, accn, primary, form in fl:
            # 8판 §1-3: equity_member 은행은 레코드에 pref_member가 없거나 캐시가 단위 없는 옛 판이면 건너뛰지 않고, 옛 판 캐시는 다시 받는다
            refetch = bool(em) and cache_version(accn) != EXTRACT_VERSION
            if end in have and have[end].get("accn") == accn and not (em and ("pref_member" not in have[end] or refetch)):
                continue
            try:
                fs6 = facts6(cik, accn, primary, end, refetch, alt)
                if alt and not refetch and cache_version(accn) != EXTRACT_VERSION and not _has_se(fs6, end, False):
                    fs6 = facts6(cik, accn, primary, end, True, alt)   # 9판 §1-3: 단위 없는 옛 캐시 — 포함 자본 경로는 단위가 필요
            except Exception as e:
                print(f"  {T} {end}: 받기 실패 {type(e).__name__}")
                if end >= max(have or [""]):   # 저장된 최신 분기보다 새 분기 실패만 요약에 — 옛 분기 반복 실패(TFC 2021~2025 SE 없음)는 로그에만
                    fails.append(f"{T} {end}")
                continue
            rec = {"form": form, "accn": accn, "filed": filed, **values(T, cik, [x[:5] for x in fs6], end, tags)}
            if alt and rec["se"] is None:   # 9판 §1-2: 포함 자본 경로 — 못 얻으면 레코드를 쓰지 않는다
                try:
                    se_, inc_, nci_, path_, why_ = incl_nci_se(fs6, end, cik, filed)
                except Exception as e:   # companyfacts 읽기 실패 등 — 수집 전체를 죽이지 않는다(c1 Fable R3)
                    se_, why_ = None, f"오류 {type(e).__name__}"
                if se_ is None:
                    print(f"  {T} {end}: 포함 자본 경로 버림({why_})")
                    if end >= max(have or [""]):
                        fails.append(f"{T} {end}")
                    continue
                rec.update(se=se_, se_src="incl_nci", se_path=path_, inc=inc_, nci=nci_)
                new_alt.append(f"{T} {end} {path_}")
            have[end] = rec
            if em:
                have[end].update(member_values(fs6, end, em))
            added += 1
        print(f"{T}: 분기 {len(have)}개(새로 {added})", flush=True)
        json.dump(data, open(OUT, "w"), ensure_ascii=False, indent=0, sort_keys=True)
    # 9판 §1-5: 새 incl_nci 레코드는 요약 줄(rebuild.sh가 tail -1로 보는 마지막 줄)에 함께 — 카드 최신 분기가 되면 손 대조 뒤에 올린다
    alt_note = f" · 새 incl_nci 레코드 {len(new_alt)}건: {', '.join(new_alt)}(손 대조 필요)" if new_alt else ""
    print(f"원문 값 수집: 은행 {len(banks)}곳 — " + (f"새 분기 실패 {len(fails)}건: {', '.join(fails)}(완료 표식 안 남김 — 다음 카드가 다시 받는다)" if fails else "새 분기 실패 없음") + alt_note, flush=True)
    if stamp and not fails:
        open(stamp, "w").close()


if __name__ == "__main__":
    main()
