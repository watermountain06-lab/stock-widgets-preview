#!/usr/bin/env python3
"""매일 가격 재빌드 — v2 카드 103장을 새 종가로 다시 만든다(2026-10-06 사용자 결정).

규칙(사용자 결정):
  - 매일: 103장 모두 새 종가로 재빌드. 점수·판정·문장 숫자가 그날 종가에 맞춰진다.
    SEC·EPS·재무·비교군 파일·애널리스트·내재가치 추적선은 받지 않는다(토요일 전체 재빌드 몫).
  - 판정이 바뀐 카드는 그대로 반영하고 목록으로 남긴다.
  - 한 장이 실패하면(문장 전제 확인, 데이터 검사, JS 오류) 그 카드는 전날 상태로 되돌리고 실패로 적는다.

카드 종류별 길:
  생성기 카드(cfg 있는 92장)  REFRESH=1 build.py T --price(새 공시를 승인한 AUTO 카드는 --weekly)
  은행 9장                    기반·카드 배열에 새 종가(price_arrays.py) → bank/rebuild.sh(공통, 사전 등록 7판 — 새 분기·토요일이면 원문 값·비교 은행도)
  NVDA                        2026-10-11부터 생성기 자동 카드(cfg_nvda.py) — 다른 카드와 같다
  BRKB·SPCX(손 카드)          새 종가 → 대체값 동기화(배수·판정 칸은 토요일·손 갱신 몫)

    python3 v2/newcards/daily_price.py                 # 전부
    python3 v2/newcards/daily_price.py KO GILD JPM     # 일부
    python3 v2/newcards/daily_price.py --weekly        # 토요일: 비교군 파일·애널리스트를 새로 받고 → 103장 → 비교군 어긋남 점검 → 새 분기 보고서 점검
결과: v2/daily_status.json(카드별 상태·마지막 봉·판정 전후) — 종료 코드 0 = 처음 보는 문제 없음, 1 = 처음 보는 문제 있음(메일).
같은 원인으로 매일 메일이 오지 않게 아는 문제 원장(v2/known_problems.json)을 쓴다 — alert_new 주석 참고(2026-11-12).

AUTO 카드·은행의 새 10-Q·10-K는 auto_approve가 스스로 승인하고 그 카드를 --weekly로 다시 만든다(2026-10-10). 손 카드와 자동 반영이
멈춘 카드만 `newFilings`에 "확인 대기"로 남는다 (2026-10-13 고침).
"""
import datetime as dt
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import threading
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.dirname(HERE)
REPO = os.path.dirname(V2)
PY = sys.executable
BANKS = ["COF", "AXP", "BAC", "BNY", "C", "GS", "JPM", "MS", "SCHW", "USB", "WFC", "SYF", "RJF", "MTB", "PNC", "RF", "CFG", "KEY", "TFC", "FITB", "HBAN"]   # COF 먼저 — AXP 카드가 COF_bank.json(같은 날짜)을 참고로 읽는다
HAND = ["BRKB", "SPCX"]   # NVDA는 2026-10-11부터 생성기 자동 카드(cfg_nvda.py). BRKB는 2026-10-12부터 전용 생성기(newcards/brkb/)
STATUS = os.path.join(V2, "daily_status.json")
CHANGES = "v2/newcards/refresh_changes.jsonl"
# 매일 실행은 카드를 동시에 몇 장씩 만든다(V2_JOBS, 2026-10-23 — 146장이 2시간을 넘겼다). 카드끼리는 자기 파일만 쓴다:
# 은행 공용 파일(banks.json·bank_sec_values.json, AXP가 COF를 읽음)은 은행만 쓰므로 은행은 한 줄로 차례대로 돈다.
# fill.py가 모든 생성기 카드에서 덧붙이는 refresh_changes.jsonl은 카드별로 되돌리면 남의 줄을 지우므로 끝에 한 번 정리한다.
# 토요일도 같다(2026-10-24 — 190장이 4시간 넘게 걸렸다). 비교 종목 SEC 자료는 weekly_pre가 카드 전에 한 번에 받고, 카드는 매일과
# 같은 길로 만든다(은행만 원문 값까지 — 은행 줄은 차례대로). 동종업 어긋남으로 다시 만드는 카드도 같이 동시에(weekly_post).
PARALLEL = False
_PRINT = threading.Lock()


def say(msg):
    with _PRINT:   # 동시 실행에서 두 카드의 줄이 섞이지 않게(Codex 2차)
        print(msg, flush=True)


def gen_tickers():
    return sorted(f[4:-3].upper() for f in os.listdir(os.path.join(HERE, "cfg"))
                  if f.startswith("cfg_") and f.endswith(".py") and f[4:-3].upper() not in BANKS)


def run(args, env=None, timeout=900):
    """자식 프로세스를 자기 그룹으로 띄워, 시간 초과면 그룹째 끝내고 기다린다 — 남은 렌더·빌드가 되돌린 카드를 덮어쓰지 않게(Codex 2026-10-06)."""
    pr = subprocess.Popen(args, cwd=REPO, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env, start_new_session=True)
    try:
        out, _ = pr.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        os.killpg(pr.pid, signal.SIGKILL)
        pr.communicate()
        raise
    return pr.returncode, out


def run_soft(args, env=None, timeout=900):
    """run()과 같지만 시간 초과를 예외 대신 (124, 사유)로 돌려준다 — 주간 마무리 단계가 한 점검 때문에 죽지 않게(안건 E75, 2026-11-22)."""
    try:
        return run(args, env=env, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 124, f"시간 초과({timeout}초)"


def verdicts():
    rc, out = run(["node", os.path.join(V2, "research", "extract_card_verdicts.js")])
    return json.loads(out) if rc == 0 else {}


def touched(T):
    """실패하면 되돌릴 파일 — 카드, cfg(REFRESH가 표를 고친다), 배수 파일, 은행 기반·은행 자료."""
    t = T.lower()
    paths = [f"v2/{T}_full_widget.html", f"v2/newcards/cfg/cfg_{t}.py", f"v2/{T}_multiples.json",
             f"v2/{T}_bank.json", f"v2/newcards/bank/base/{t}_base.html",
             f"scripts/{T}_eps_history.json", f"v2/{T}_dcf_track.json",
             f"v2/{T}_activity.json", f"v2/fundamental_data/{T}_financials.json",
             f"v2/newcards/bank/cfg/cfg_{t}.py"]   # 자동 카드 분기 전환 때 함께 바뀐다(Codex 2026-10-10)
    if T in BANKS:   # 은행 스크립트만 쓰는 공용 파일 — 다른 카드가 되돌리면 동시에 돌던 은행의 값을 지운다
        paths += ["v2/peer_universe/banks.json", "v2/research/bank_sec_values.json"]
    if not PARALLEL:   # 동시 실행에서는 tidy_changes()가 끝에 정리한다
        paths.append(CHANGES)
    return paths   # 없던 파일은 실패하면 지운다(Codex 2026-10-06 — 되돌린 판정 변경이 기록에 남지 않게)


def restore(bk):
    for p, b in bk.items():
        if b:
            shutil.copy2(b, os.path.join(REPO, p))
        elif os.path.exists(os.path.join(REPO, p)):
            os.remove(os.path.join(REPO, p))


def band_catch_up(T):
    """EPS 이력에 마지막 체크포인트보다 새 실적 공시가 있으면 밴드 백테스트를 다시 만든다(2026-10-08 사용자 결정).
    카드 재빌드는 백테스트를 이전 카드에서 물려받기만 해서(root_arrays.py), 분기 갱신 뒤 refresh_backtest.py를 빠뜨리면
    밴드가 지난 분기에 멈춘다. 빈 배열은 BA·COF 규칙(KEEP_EMPTY)과 EPS 이력이 없는 카드(BRKB·SPCX)만 그대로 두고, 표본이 모자라 빈
    카드(GEV·CRWD·MRVL 등)는 매일 다시 계산해 1년 표본이 차면 저절로 생기게 한다(Fable 2026-10-08). 은행은 카드를 base 파일에서
    다시 만들므로 base에도 같은 배열을 넣는다. GILD·INTC처럼 새 공시가 체크포인트를 만들지 않는 카드는 매일 다시 계산만 하고 바뀌는 것은 없다."""
    sys.path.insert(0, V2)
    import refresh_backtest as rb
    if T in rb.KEEP_EMPTY:
        return 0, ""
    card = os.path.join(V2, f"{T}_full_widget.html")
    eps = os.path.join(REPO, "scripts", f"{T}_eps_history.json")
    _, _, bt = rb.js_array(open(card, encoding="utf-8").read(), f"{T}_BACKTEST")
    if not os.path.exists(eps):
        return 0, ""
    filings = rb.first_filings(json.load(open(eps)))
    # 차트 5년 창(2026-10-08): DAILY가 앞에서 잘려 ① 첫 체크포인트가 차트 밖으로 완전히 나갔거나 ② 환율 카드(저장된 days_*를 씀)의 걸친 구간이
    # 바뀌었으면 새 공시가 없어도 다시 돌린다. 비환율 카드의 걸친 구간은 JS가 DAILY 안 봉만 세므로 매일 돌릴 필요가 없다(Fable M2).
    import fx
    d0 = rb.js_array(open(card, encoding="utf-8").read(), f"{T}_DAILY")[2][0][0]
    first = bt[0] if bt else None
    out_of_window = bool(first) and not first.get("is_open") and (first.get("period_end_date") or "9999") < d0
    fx_stale = bool(first) and T in fx.CURRENCY and first["checkpoint_date"] < d0 and first.get("clipped_from") != d0
    new_filing = bool(filings) and (not bt or filings[-1] > bt[-1]["checkpoint_date"])
    if not new_filing and not (out_of_window or fx_stale):
        return 0, ""
    rc, out = run([PY, "v2/refresh_backtest.py", T])
    if rc == 3 or (rc and not new_filing):
        # 보관 파일 문제이거나 창만 미는 재계산의 실패는 가격 갱신을 막지 않는다 — 백테스트를 그대로 두고 경고만(Fable M1)
        return 0, f"밴드 백테스트 그대로 둠(경고): {out.strip()[-300:]}"
    if rc:
        return rc, out
    if rb.js_array(open(card, encoding="utf-8").read(), f"{T}_BACKTEST")[2] == bt:
        return 0, out   # 새 체크포인트가 생기지 않았다(GILD·INTC, 표본 부족 카드)
    if T in BANKS:
        base = os.path.join(HERE, "bank", "base", f"{T.lower()}_base.html")
        h, b = open(card, encoding="utf-8").read(), open(base, encoding="utf-8").read()
        cs, ce, _ = rb.js_array(h, f"{T}_BACKTEST")
        bs, be, _ = rb.js_array(b, f"{T}_BACKTEST")
        open(base, "w", encoding="utf-8").write(b[:bs] + h[cs:ce] + b[be:])
    rc2, out2 = run([PY, "v2/sync_fallbacks.py", T])   # 헤더 적중률의 HTML 대체값
    return rc2, out + out2


def one(T, work):
    """가격 재빌드 뒤에 밴드를 따라잡는다 — 그날 나온 실적은 새 일봉이 붙은 뒤에야 체크포인트가 된다(Codex 2026-10-08).
    밴드 갱신에서 난 예외도 실패로 돌려 attempt()가 카드·base를 전날 상태로 되돌리게 한다."""
    rc, out = build(T, work)
    if rc:
        return rc, out
    try:
        rc, more = band_catch_up(T)
    except Exception as e:
        rc, more = 1, f"{type(e).__name__}: {e}"
    if rc:
        return rc, out + "\n밴드 백테스트 갱신 실패\n" + more
    return 0, out + more


ET_ZONE = None


def first_session_after(accepted_utc):
    """공시 접수 뒤 첫 종가 세션(미국 동부 16:00 이후 접수면 다음 거래일). 거래일은 홈 가격 파일의 세션으로 확인한다."""
    import datetime as dt
    from zoneinfo import ZoneInfo
    t = dt.datetime.strptime(accepted_utc[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=dt.timezone.utc).astimezone(ZoneInfo("America/New_York"))
    day = t.date() if t.hour < 16 else t.date() + dt.timedelta(days=1)
    while day.weekday() >= 5:
        day += dt.timedelta(days=1)
    return day.isoformat()


FILING_WAIT_ALERT_DAYS = 21   # 새 분기 보고서가 접수 뒤 이만큼 지나도 카드에 없으면 problems로 올린다(2026-12-09)
RETRY_SESSIONS = 3   # 요약 자료에 아직 없는 새 공시로 같은 세션을 다시 도는 기간 — 접수 뒤 첫 세션부터 평일 세션 수(휴일은 세지 않는다)


def auto_approve(status, session, tickers):
    """자동 카드의 새 10-Q·10-K를 기준표(v2/sec_approved.json)에 스스로 올린다(2026-10-10 사용자 결정: 새 공시는 자동 반영).
    조건: 10-Q·10-K(정정 10-Q/A·10-K/A 포함 — 아래 주석, 정정 처리 방침은 사용자 결정 대기), SEC 요약 자료(companyfacts)에 그 공시가 이미 실림, 접수 뒤 첫 종가가 오늘 세션까지 들어옴.
    요약 자료에 아직 없으면 '대기'로 두고 다음 실행에서 다시 본다. 반환: {T: (CIK, 예전 날짜, 새 날짜)} — 카드가 실패하면 되돌린다."""
    import datetime as dt
    import importlib.util
    sys.path.insert(0, V2)
    import auto_card as ac
    import build_multiple_history as bmh
    path = os.path.join(V2, "sec_approved.json")
    table = json.load(open(path))
    moved, waiting = {}, []
    for d_, f in sorted((d_, f) for d_ in ("cfg", os.path.join("bank", "cfg")) for f in os.listdir(os.path.join(HERE, d_))):
        if not f.startswith("cfg_"):
            continue
        sp = importlib.util.spec_from_file_location("cfg", os.path.join(HERE, d_, f))
        C = importlib.util.module_from_spec(sp)
        sp.loader.exec_module(C)
        if d_ == "cfg" and f[4:-3].upper() in BANKS:   # 은행은 bank/cfg로만
            continue
        if not (getattr(C, "AUTO", False) or d_ != "cfg") or getattr(C, "AUTO_OUTSIDE", None):   # 은행 카드(bank/cfg, 사전 등록 7판)도 새 10-Q를 스스로 반영한다(2026-10-11)
            continue
        T, cik = f[4:-3].upper(), str(C.CIK).zfill(10)
        if T not in tickers:   # 이번 실행에서 만드는 카드만 — 안 만드는 카드를 승인하면 곧바로 되돌리며 실패로 남았다(2026-10-10 시험)
            continue
        old = table.get(cik)
        try:
            r = ac._submissions(cik)
        except Exception as e:
            waiting.append(f"{T}: SEC 제출 목록 받기 실패({type(e).__name__})")
            continue
        # 정정(10-Q/A·10-K/A)도 넣는다 — 재무 수집(vendor/fetch_financials)은 기준일과 상관없이 최신 공시를 받으므로,
        # 기준표도 최신 공시를 따라가야 한 카드 안에서 정정 전·후가 섞이지 않는다(Codex 2026-10-10)
        new = sorted(((r["filingDate"][i], r["acceptanceDateTime"][i], form) for i, form in enumerate(r["form"])
                      if form in ("10-Q", "10-K", "10-Q/A", "10-K/A") and old and r["filingDate"][i] > old), reverse=True)
        if not new:
            continue
        pick, facts = None, None
        for filed, accepted, form in new:   # 준비된 것 가운데 가장 최근 — 최신이 아직이면 그 앞의 것(Codex)
            if first_session_after(accepted) > session:
                waiting.append(f"{T}: {filed} {form} — 첫 종가({first_session_after(accepted)}) 전")
                continue
            if facts is None:   # 요약 자료는 캐시가 아니라 새로 받아 확인한다 — 캐시가 그 공시를 빠뜨린 채 머물지 않게(Codex)
                try:
                    facts = bmh.feh.curl_json(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json")
                except Exception as e:
                    waiting.append(f"{T}: SEC 요약 자료 받기 실패({type(e).__name__})")
                    status["autoRetry"] = True
                    break
            have = any(x.get("filed") == filed and x.get("form") == form for tx in facts.get("facts", {}).values()
                       for tg in tx.values() for rows in tg.get("units", {}).values() for x in rows)
            if not have:
                waiting.append(f"{T}: {filed} {form} — SEC 요약 자료에 아직 없음")
                # 같은 세션에서 다시 돌 수 있게(--skip-if-current가 건너뛰지 않게) — 접수 뒤 첫 세션부터 RETRY_SESSIONS세션까지만. 그 뒤에도 없으면 SEC 쪽이
                # 몇 달씩 비우는 경우라(2026-10-24: NEE·SO·DUK·ED·BIIB의 Q2·Q3가 요약 자료에서 빠짐) 매번 전체를 다시 만들지 않는다.
                # '대기'에는 남고, 다음 세션 실행(그날은 건너뛴다)에서 다시 본다 — 실리면 그때 반영된다(2026-10-24 사용자 결정)
                # 달력 날짜로 세면 금요일 접수는 월요일 하루만 다시 돈다 — 첫 세션 뒤 평일 수로(Fable)
                first = dt.date.fromisoformat(first_session_after(accepted))
                gone = sum(1 for i in range(1, (dt.date.fromisoformat(session) - first).days + 1) if (first + dt.timedelta(i)).weekday() < 5)
                if gone < RETRY_SESSIONS:
                    status["autoRetry"] = True
                continue
            pick = filed
            break
        if not pick:
            continue
        json.dump(facts, open(os.path.join(V2, ".sec_cache", f"{cik}_facts.json"), "w"))   # _facts가 새 자료를 쓰게
        filed = pick
        table[cik] = filed
        moved[T] = (cik, old, filed)
        print(f"{T}: 새 공시 {filed} 자동 반영 — 이번 실행에서 새 분기로 다시 만든다", flush=True)
    if moved:
        json.dump(table, open(path, "w"), ensure_ascii=False, indent=1)
    status["autoApproved"] = {T: v[2] for T, v in moved.items()}
    status["autoWaiting"] = waiting
    return moved


OUT_AUTO = {"ASML": 10, "TSM": 25, "SKHY": 25}   # SKHY 분기·반기보고서는 분기 말 뒤 약 45일, 사업보고서 약 76일(OpenDART, 2026-10-12)   # 6-K 자동 카드 — 분기 말 뒤 며칠부터 새 재무제표 6-K를 찾는가(ASML 발표일 동시, TSM 약 45일 뒤)


def outside_approve(status, session, tickers):
    """6-K 자동 카드(ASML·TSM)의 새 재무제표를 받아 어댑터 재무를 다시 만든다(2026-10-11). 반환: {T: 새 분기 말}.
    카드가 끝나면 main이 outside_auto.commit, 실패하면 revert로 예전 재무에 되돌린다."""
    import datetime as dt
    import new_filings as nf
    import outside_auto as oa
    moved = {}
    for T, lag in OUT_AUTO.items():
        if T not in tickers or not os.path.exists(os.path.join(HERE, "cfg", f"cfg_{T.lower()}.py")):
            continue
        try:
            if oa.ensure(T):
                print(f"{T}: 어댑터 재무를 커밋된 manifest에 맞춰 다시 만들었다", flush=True)
        except Exception as e:
            status["problems"].append(f"{T}: 어댑터 재무 맞추기 실패 — {str(e)[:200]}")
            continue
        asof = nf.card_asof(T)[0]
        if not asof or (dt.date.fromisoformat(session) - dt.date.fromisoformat(str(asof)[:10])).days < 91 + lag:
            continue   # 다음 분기 말 + lag일 전에는 새 재무제표가 없다
        try:
            cur, msg = oa.refresh(T, session)
        except Exception as e:
            status["problems"].append(str(e)[:300])
            continue
        if msg and not cur:
            status.setdefault("autoWaiting", []).append(f"{T}: {msg}")
            status["autoRetry"] = True
        if cur:
            moved[T] = cur
            print(f"{T}: 새 재무제표({cur}) 자동 반영 — 이번 실행에서 새 분기로 다시 만든다", flush=True)
    status["outsideApproved"] = moved
    return moved


def auto_quarter_due(T):
    """자동 카드이고, 기준표(v2/sec_approved.json)의 공시 날짜가 카드 재무의 접수일(FUNDAMENTAL.filedAt)보다 뒤인가."""
    import importlib.util
    import new_filings as nf
    p = os.path.join(HERE, "bank", "cfg", f"cfg_{T.lower()}.py")
    bank = os.path.exists(p)   # 은행 카드(bank/cfg)가 먼저 — COF는 생성기 cfg도 남아 있다
    if not bank:
        p = os.path.join(HERE, "cfg", f"cfg_{T.lower()}.py")
        if not os.path.exists(p):
            return False
    sp = importlib.util.spec_from_file_location("cfg", p)
    C = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(C)
    if not (getattr(C, "AUTO", False) or bank):
        return False
    if getattr(C, "AUTO_OUTSIDE", None):   # 6-K 카드: 어댑터 재무의 마지막 분기가 카드보다 새로우면
        import outside_auto as oa
        asof = nf.card_asof(T)[0]
        return bool(asof and oa.latest_end(T) > str(asof)[:10])
    appr = json.load(open(os.path.join(V2, "sec_approved.json"))).get(str(C.CIK).zfill(10))
    filed = nf.card_asof(T)[1]
    return bool(appr and filed and appr > str(filed)[:10])


def build(T, work):
    t = T.lower()
    if T in BANKS:
        for target in (f"v2/newcards/bank/base/{t}_base.html", f"v2/{T}_full_widget.html"):
            rc, out = run([PY, "v2/newcards/price_arrays.py", T, "--card", target])
            if rc:
                return rc, out
        # 은행 공통 재빌드(사전 등록 7판, 2026-10-11): 새 분기(기준표가 카드 재무보다 새로움)이거나 토요일이면 원문 값·비교 은행을 새로, 아니면 가격만
        full = auto_quarter_due(T) or os.environ.get("V2_WEEKLY") == "1"
        return run(["bash", "v2/newcards/bank/rebuild.sh", T], env=dict(os.environ, **({} if full else {"PRICE_ONLY": "1"})))
    if T == "BRKB":   # 전용 생성기(2026-10-12): 새 10-Q·10-K 원문 받기 → 가격 → 분기 숫자·문장 → 숫자 칸 → 대체값(newcards/brkb/rebuild.sh)
        return run(["bash", "v2/newcards/brkb/rebuild.sh"])
    if T in HAND:   # 손 카드: 가격 배열 + 숫자 칸(자기 이력·동종업·밴드, hand_refresh.py — 2026-10-11). 문장은 손으로
        steps = [[PY, "v2/newcards/price_arrays.py", T], [PY, "v2/newcards/hand_refresh.py", T], [PY, "v2/apply_theme.py", T], [PY, "v2/sync_fallbacks.py", T]]
    else:
        # 자동 카드(cfg AUTO)는 기준표의 공시 날짜가 카드 재무보다 새로우면 그날 자료를 전부 새로 받아 분기를 넘긴다 —
        # 가격만 다시 만드는 길(--price)은 EPS·재무를 다시 받지 않아 새 분기로 못 넘어간다(Codex 2026-10-10)
        mode = "--weekly" if auto_quarter_due(T) else "--price"
        return run([PY, "v2/newcards/build.py", T, mode], env=dict(os.environ, REFRESH="1"))
    log = ""
    for s in steps:
        env = dict(os.environ, EPS_HISTORY=f"scripts/{T}_eps_history.json") if "build_multiple_history" in s[1] else None
        rc, out = run(s, env=env)
        log += out
        if rc:
            return rc, log
    return 0, log


PEER_SEC_FROM = "2026-10-16"   # 이 세션(금요일 종가) 뒤 토요일 실행부터 비교 종목 SEC 재무를 새로 받는다


WEEKLY_STATUS = os.path.join(V2, "weekly_status.json")
WEEKLY_KEYS = ("session", "started", "finished", "newFilings", "filingChecksMissed", "peerDrift", "peerFiles", "peerFilesKept",
               "peerSecRefresh", "analystFailed", "analystNoCoverage", "verdictChanges", "failed", "problems", "knownProblems")
OUTSIDE_CAL = os.path.join(HERE, "outside_calendar.json")

# 아는 문제 원장(2026-11-12) — 같은 원인으로 메일이 매일 오던 것을 막는다.
# 카드는 실패해도 attempt()가 이전 분기로 되돌려 그날 갱신을 끝까지 마치므로, 실패가 남아 있어도 사이트는 멀쩡하다.
# 그런데 종료 코드가 1이면 워크플로가 실패로 끝나 (1) 메일이 오고 (2) Site UI data가 건너뛰어진다(홈·Tracking이 하루 묵는다).
# 9/20~11/11 실측: 기록된 실행 71회 중 30회가 메일을 보냈고, 원인 52가지 가운데 51건이 이미 보고한 원인의 반복이었다(BX 6번·PLTR 6번).
# 그래서 메일은 처음 보는 원인, 사흘 넘게 끊겼다 다시 생긴 원인, 안 고쳐진 채 REMIND_DAYS 지난 원인에만 보낸다.
KNOWN = os.path.join(V2, "known_problems.json")
REMIND_DAYS = 7    # 안 고쳐진 원인을 다시 알리는 간격
REGAP_DAYS = 3     # 이만큼 끊겼다 다시 생기면 새 원인으로 본다(고쳐졌다가 돌아온 것)
FORGET_DAYS = 14   # 이만큼 안 보이면 원장에서 지운다


def _norm(s):
    """날짜·숫자·줄번호를 지운 원인 서명 — 같은 원인이 날마다 다른 서명이 되지 않게(실패 기록에는 그날의 DCF 값이 섞여 있다)."""
    return re.sub(r"[0-9][0-9.,:\-]*", "#", str(s))[:200]


def _why(card):
    """실패 기록에서 원인 줄과 서명 — 마지막 두 줄(오류 줄 + 실패한 스크립트)로 만든다."""
    ls = [l.strip() for l in (card.get("why") or []) if l.strip()]
    txt = next((l for l in reversed(ls) if not l.startswith("실패:")), ls[-1] if ls else "")
    return txt[:200], _norm(" / ".join(ls[-2:]))


def alert_new(status, today=None):
    """메일로 알릴 원인만 돌려준다. 보류한 원인은 status["knownProblems"]에 남겨 요약·토요일 보고에 싣는다."""
    today = today or dt.date.today().isoformat()
    cur = {}
    for T in status.get("failed") or []:
        txt, sig = _why(status.get("cards", {}).get(T, {}))
        cur["fail:" + T + ":" + sig] = f"{T} 실패 — {txt}"
    for p in status.get("problems") or []:
        cur["prob:" + _norm(p)] = str(p)[:200]
    led = {}
    if os.path.exists(KNOWN):
        try:
            led = json.load(open(KNOWN))
        except Exception as e:   # 원장이 깨졌으면 새로 시작한다 — 알림이 한 번 더 오는 쪽으로 틀린다
            print(f"아는 문제 원장을 읽지 못했다({e}) — 새로 만든다")
    days = lambda a: (dt.date.fromisoformat(today) - dt.date.fromisoformat(a)).days
    fresh, known = [], []
    for sig, txt in sorted(cur.items()):
        e = led.get(sig)
        if not e or days(e.get("last", today)) >= REGAP_DAYS:
            led[sig] = {"text": txt, "first": today, "last": today, "alerted": today}
            fresh.append(txt + ("" if not e else f" (전에 본 날 {e.get('first')}~{e.get('last')})"))
        elif days(e.get("alerted", today)) >= REMIND_DAYS:
            led[sig] = {**e, "text": txt, "last": today, "alerted": today}
            fresh.append(f"{txt} (처음 본 날 {e.get('first')} — 아직 안 고쳐졌다)")
        else:
            led[sig] = {**e, "text": txt, "last": today}
            known.append(f"{txt} (처음 본 날 {e.get('first')})")
    for sig in [s for s, e in led.items() if s not in cur and days(e.get("last", today)) >= FORGET_DAYS]:
        del led[sig]
    if led or os.path.exists(KNOWN):
        json.dump(led, open(KNOWN, "w", encoding="utf-8"), ensure_ascii=False, indent=1, sort_keys=True)
    status["knownProblems"] = known
    return fresh


def outside_due():
    """SEC 10-Q 점검 밖 카드(ASML·TSM 6-K, SKHY 한국 공시)의 실적 발표가 지났는데 카드 재무가 그 분기보다 앞인 것 — 달력 파일로 본다."""
    if not os.path.exists(OUTSIDE_CAL):
        return []
    import new_filings as nf
    today = time.strftime("%Y-%m-%d")
    due = []
    for T, rows in json.load(open(OUTSIDE_CAL)).items():
        if T.startswith("_") or T in OUT_AUTO:   # 6-K 자동 카드는 outside_approve가 원문으로 직접 본다
            continue
        asof = nf.card_asof(T)[0]
        for r in rows:
            if r["date"] <= today and asof and asof < r["quarterEnd"]:
                due.append({"ticker": T, "quarterEnd": r["quarterEnd"], "announced": r["date"], "cardAsOf": asof, "source": r.get("source")})
    return due


def weekly_pre(status):
    """비교군 파일(S&P500 섹터)과 애널리스트를 기준 세션으로 새로 받는다. 실패하면 멈춘다(카드는 그대로)."""
    session = json.load(open(os.path.join(REPO, "site_data", "stocks.json")))["priceSession"]
    pdir = os.path.join(V2, "peer_universe")
    old = {f: json.load(open(os.path.join(pdir, f))) for f in os.listdir(pdir) if f.endswith(".json") and f != "banks.json"}
    # 비교 종목(카드 아닌 회사)의 SEC 재무·EPS를 새로 받는다 — 10/17 토요일부터(2026-10-08 사용자 결정: 10/10 첫 주간 실행은 그대로 보고 다음 주에 켠다)
    env = None
    if session >= PEER_SEC_FROM:
        env = dict(os.environ, SEC_REFRESH_UNLISTED=session)
        open(os.path.join(V2, ".sec_cache", "_refresh_failed.txt"), "w").close()
    rc, out = run([PY, "v2/adapters/refresh_peer_files.py", "--asof", session], timeout=7200, env=env)
    if env and not rc:
        # 은행 비교군(카드 아닌 CFG·FITB·HBAN·KEY·PNC·RF·TFC)은 섹터 비교군 목록에 없어 SEC 재무·EPS 파일이 처음 받은 뒤로 갱신되지 않았다
        # (순이익 관문 N1·N5, 동종업 PER) — 같은 세션 표식으로 함께 새로 받는다(안건 E73, 2026-11-19). 실패는 _refresh_failed.txt로 아래에서 알린다
        try:
            rc_b, out_b = run([PY, "v2/adapters/refresh_bank_peers.py"], timeout=1800, env=env)
        except subprocess.TimeoutExpired:   # 시간 초과도 알리고 옛 자료로 계속(Codex 2026-11-19)
            rc_b, out_b = 124, "시간 초과(1800초)"
        if rc_b not in (0, 1):   # 1 = 받기 실패를 실패 파일에 적음(아래 집계가 알린다), 그 밖은 스크립트 자체 실패
            status["problems"].append("은행 비교군 재무·EPS 새로 받기 중단: " + out_b.strip()[-200:])
    if env:
        failed = sorted(set(l.strip() for l in open(os.path.join(V2, ".sec_cache", "_refresh_failed.txt")) if l.strip()))
        status["peerSecRefresh"] = {"on": True, "failed": failed}
        if failed:
            status["problems"].append(f"비교 종목 SEC 재무 새로 받기 실패 {len(failed)}곳(옛 자료 사용)")
    status["peerFiles"] = out.strip().splitlines()[-14:]
    if rc:   # 반쯤 받은 파일이 커밋되지 않게 이전 파일로 되돌리고 멈춘다(Codex)
        for f, o in old.items():
            json.dump(o, open(os.path.join(pdir, f), "w"), ensure_ascii=False, indent=1)
        print(out[-2000:]); sys.exit("비교군 파일 갱신 실패 — 이전 파일로 되돌렸고 카드는 건드리지 않았다")
    # Yahoo가 그 세션 봉을 늦게 주는 종목은 "기준일 종가 없음"으로 빠진다(2026-10-06 시험: 저녁 9시에 돌려 섹터마다 7~11종목).
    # 비교군이 줄면 판정이 흔들리므로, 새로 빠진 종목이 3개 이상인 섹터는 이전 파일을 그대로 쓴다.
    kept = []
    for f, o in old.items():
        n = json.load(open(os.path.join(pdir, f)))
        miss = [k for k, v in n.get("skipped", {}).items() if "기준일 종가 없음" in str(v) and k not in o.get("skipped", {})]
        if len(miss) >= 3:
            json.dump(o, open(os.path.join(pdir, f), "w"), ensure_ascii=False, indent=1)
            kept.append(f"{f}: 새로 빠진 {len(miss)}종목 — 이전 파일({o.get('asOf')}) 유지")
    status["peerFilesKept"] = kept
    if kept:
        print("\n".join(kept), flush=True)
    rc, out = run([PY, "v2/newcards/fetch_analyst.py"] + gen_tickers() + BANKS + HAND, timeout=3600)   # 은행·손 카드도(2026-10-11)   # 은행 카드도(bank/cfg, 2026-10-11)
    # fetch_analyst.py가 종목마다 찍는 표식으로 센다 — 사람 문구를 찾으면 예외 메시지에 그 낱말이 섞여 양쪽에 들어갔다(2026-11-08)
    status["analystFailed"] = [l for l in out.splitlines() if "(FAIL)" in l]
    # NO_FORECAST에 적어 둔, 예측 페이지가 없는 것을 확인한 종목 — 받을 자료가 없으니 실패가 아니다. 기록만 남긴다.
    # 목록에 없는 종목의 404는 fetch_analyst가 실패로 내므로 여기 집계에 들어가지 않는다(2026-11-08)
    status["analystNoCoverage"] = [l for l in out.splitlines() if "(NO_COVERAGE)" in l]
    if rc or status["analystFailed"]:   # 실패한 종목은 지난주 값 그대로 — 알림에 넣는다(Codex)
        status["problems"].append(f"애널리스트 받기 실패 {len(status['analystFailed'])}종목(rc {rc})")


def weekly_post(status, work, jobs=1):
    """비교군 파일에 카드 값을 넣고(sync_peer_rows), 동종업 칸이 어긋난 카드를 다시 만들고, 새 분기 보고서를 점검한다."""
    rc, out = run_soft([PY, "v2/adapters/sync_peer_rows.py"])
    if rc:
        status["problems"].append("sync_peer_rows 실패: " + out.strip()[-300:])
    # 카드 한 장에 약 6초(비교군 다시 계산) — 361장이면 한 줄로 36분이라 기본 900초를 넘겨 2026-11-21 주간 실행이 여기서 죽었다(안건 E75).
    # 카드 수에 맞춘 제한 + 동시 실행(V2_JOBS). 그래도 시간 초과면 알리고 계속한다 — 주간 상태 파일은 반드시 쓴다.
    n_cards = len([f for f in os.listdir(V2) if f.endswith("_multiples.json")])
    rc, out = run_soft([PY, "v2/check_peer_drift.py"], timeout=max(900, 12 * n_cards), env=dict(os.environ, V2_JOBS=str(jobs)))
    if rc == 124:
        status["problems"].append("check_peer_drift " + out + " — 동종업 어긋남 점검·다시 만들기를 건너뜀")
    elif rc == 2:   # 0 = 어긋남 없음, 1 = 어긋남 있음(아래에서 다시 만든다), 2 = 계산 실패
        status["problems"].append("check_peer_drift 계산 실패: " + (out.strip().splitlines() or [""])[-1][:300])
    drifted = sorted({l.split(":")[0] for l in out.splitlines() if ": 동종업 " in l})
    status["peerDrift"] = drifted
    for T in drifted:
        print(f"{T}: 동종업 어긋남 — 다시 만든다", flush=True)
    if PARALLEL and drifted:
        # 카드 루프의 정리(tidy_changes)는 끝났다 — 셈을 비워 이 단계를 새 실행으로 센다. 그래야 카드 루프에서 성공한 줄은 남고
        # 이 단계의 실패한 시도 줄만 빠진다(한 장씩일 때 attempt()가 시도마다 이 파일을 되돌리는 것과 같은 결과)
        RUN_FROM.clear(); ATTEMPT_FROM.clear()
        res = {}
        try:
            res = run_cards(drifted, work, jobs)
        finally:   # 루프가 끊겨도 실패한 시도의 줄이 남지 않게 — 카드 루프의 "ok"가 아니라 이 단계의 결과로(Codex·Fable)
            tidy_changes({T for T, v in res.items() if v["status"] == "ok"})
        status["cards"].update(res)
    else:
        for T in drifted:
            status["cards"][T] = attempt(T, work)
    rc, out = run_soft([PY, "v2/newcards/new_filings.py"])
    try:
        nf = json.loads(out.strip().splitlines()[-1])
        status["newFilings"], status["filingChecksMissed"] = nf["pending"], nf["unchecked"]
        # 접수된 지 오래인데 카드가 옛 분기에 머문 것은 알린다 — SEC 요약 자료를 기다리는 것 자체는 그대로 둔다(2026-10-24 사용자 결정).
        # 2026-12-06: 19건이 4~6주째 대기였는데(DUK·SO는 두 분기) 어디에도 알림이 없었다. 아는 문제 원장이 종목별로 한 번, 그 뒤 7일마다만 메일을 보낸다.
        for f in nf["pending"] or []:
            try:
                late = (dt.date.fromisoformat(status["session"]) - dt.date.fromisoformat(f["filed"])).days
            except (KeyError, TypeError, ValueError):
                continue
            if late >= FILING_WAIT_ALERT_DAYS:
                status["problems"].append(f"{f['ticker']}: {f.get('form', '분기 보고서')} 접수 뒤 {FILING_WAIT_ALERT_DAYS}일 넘게 카드 미반영"
                                          f"(접수 {f['filed']}, 카드 {f.get('cardAsOf')}) — overlay 보충이나 손 반영 검토")
        if nf["unchecked"]:
            status["problems"].append(f"새 분기 보고서 점검 못 한 카드 {nf['unchecked']}")
    except Exception:
        status["problems"].append("new_filings 실패: " + out.strip()[-300:])


# 동시 실행: refresh_changes.jsonl에 있던 그 카드의 줄 수 — 실행 전(RUN_FROM)과 마지막 시도 시작 때(ATTEMPT_FROM)
RUN_FROM, ATTEMPT_FROM = {}, {}


def changes_of(T):
    p = os.path.join(REPO, CHANGES)
    n = 0
    for l in (open(p, encoding="utf-8").read().splitlines() if os.path.exists(p) else []):
        try:
            n += json.loads(l).get("ticker") == T
        except ValueError:   # 다른 카드가 쓰는 중인 마지막 줄
            pass
    return n


def attempt(T, work):
    bk = {}
    for p in touched(T):
        if os.path.exists(os.path.join(REPO, p)):
            bk[p] = os.path.join(work, p.replace("/", "__"))
            shutil.copy2(os.path.join(REPO, p), bk[p])
        else:
            bk[p] = None
    t0 = time.time()
    for _ in (1, 2):   # 렌더용 Chrome이 가끔 시간 초과로 멈춘다(2026-10-06 TMUS) — 한 번 더
        if PARALLEL:   # 실패한 시도의 줄은 순서상 앞에 있다 — 마지막 시도의 줄만 남긴다(tidy_changes, Codex)
            ATTEMPT_FROM[T] = changes_of(T)
            RUN_FROM.setdefault(T, ATTEMPT_FROM[T])
        try:
            rc, out = one(T, work)
        except subprocess.TimeoutExpired:
            rc, out = 124, "시간 초과"
        except Exception as e:   # build() 안의 예외(auto_quarter_due 등)도 그 카드를 되돌리고 실패로 — 동시 실행에서 반쯤 고친 카드가 커밋되지 않게(Fable 2026-10-23)
            rc, out = 1, f"{type(e).__name__}: {e}"
        if rc == 0:
            break
        restore(bk)   # 전날 상태로
    if rc:
        tail = [l for l in out.strip().splitlines() if l.strip()][-6:]
        say(f"{T}: 실패 — {tail[-1][:200] if tail else ''}")
        res = {"status": "failed", "seconds": round(time.time() - t0), "why": tail}
        # 카드별 증권 표 짝 금액 결측(ClaimHold)은 그 카드만 보류 — 되돌린 카드 맨 위에 '새 분기 자료 확인 대기' 띠(안건 E71, 2026-11-07).
        # 상태는 failed 그대로(알림·실패 목록 유지), held 표시만 더한다. 다음 성공 빌드가 카드를 다시 만들면 띠는 사라진다.
        _ch = [l for l in out.splitlines() if "ClaimHold" in l]
        if _ch:
            try:
                import held_banner
                held_banner.mark(T, _ch[-1].split("ClaimHold:", 1)[-1].strip())
                res["held"] = True
            except Exception as e:   # 띠를 못 붙여도 실패 기록은 그대로
                res["why"] = tail + [f"보류 띠 실패: {type(e).__name__}: {e}"[:200]]
        return res
    say(f"{T}: ok ({round(time.time() - t0)}초)")
    return {"status": "ok", "seconds": round(time.time() - t0)}


def check_approved():
    """카드 회사가 모두 공시 기준표(v2/sec_approved.json)에 있는지 — 빠진 카드는 새 10-Q·10-K가 그대로 들어간다(Codex 2026-10-08).
    새 카드를 더하면 그 카드가 쓰는 공시 접수일(FUNDAMENTAL.filedAt)을 표에 넣어야 한다."""
    import new_filings as nf
    table = json.load(open(os.path.join(V2, "sec_approved.json")))
    miss = [T for T in sorted(f.split("_")[0] for f in os.listdir(V2) if f.endswith("_full_widget.html"))
            if T not in nf.OUTSIDE and str(nf.cik_of(T)).zfill(10) not in table]
    sys.path.insert(0, V2); import build_multiple_history as bmh
    bmh._approved()   # 날짜 형식까지 여기서 본다 — 토요일 비교군 작업 중간에 종목별 오류로 흩어지지 않게(Codex)
    miss += [T for T in sorted(f.split("_")[0] for f in os.listdir(V2) if f.endswith("_full_widget.html"))
             if T not in nf.OUTSIDE and str(nf.cik_of(T)).zfill(10) in table and not table[str(nf.cik_of(T)).zfill(10)]]
    if miss:
        sys.exit(f"공시 기준표에 없는 카드 {len(miss)}장: {' '.join(miss)} — v2/sec_approved.json에 FUNDAMENTAL.filedAt을 넣을 것")


def close_off_cards(cards, skip=()):
    """Cards whose last bar is on their homepage session but at a different close (the homepage
    replaced a meta-filled close with the served one, or Yahoo revised the bar). Dates match, so
    without this --skip-if-current would skip them until the next session (Fable 2026-10-20). A card
    this can't read counts as off too - better a rebuild than a skip on a guess (Codex 2026-10-20)."""
    sys.path.insert(0, HERE)
    import price_arrays as pa
    uc = pa.uc
    home = {e["ticker"]: e for e in json.load(open(os.path.join(REPO, "site_data", "stocks.json")))["tickers"]}
    off = []
    for T in cards:
        card = os.path.join(V2, f"{T}_full_widget.html")
        if T in skip or T not in home or not os.path.exists(card):
            continue
        try:
            _, arrays = uc.parse_card_arrays(pa.compact(open(card, encoding="utf-8").read(), T))
            if pa.home_close_off(arrays, home[T], home[T]["price"].get("session")):
                off.append(T)
        except Exception:
            off.append(T)
    return off


def run_cards(tickers, work, jobs):
    """카드별 결과를 tickers 순서로 돌려준다. 은행은 한 묶음으로 차례대로(COF 먼저), 나머지는 jobs개씩 동시에."""
    lanes = [[T for T in tickers if T in BANKS]] + [[T] for T in tickers if T not in BANKS]
    lanes = [l for l in lanes if l]
    def safe(T):   # 한 장의 예외가 다른 카드의 결과를 지우지 않게 — 그 카드만 실패로(Codex 2026-10-23)
        try:
            return attempt(T, work)
        except Exception as e:
            say(f"{T}: 실패 — {type(e).__name__}: {e}"[:300])
            return {"status": "failed", "why": [f"{type(e).__name__}: {e}"[:300]]}

    with ThreadPoolExecutor(max_workers=jobs) as ex:
        done = {}
        for res in ex.map(lambda lane: [(T, safe(T)) for T in lane], lanes):
            done.update(res)
    return {T: done[T] for T in tickers}


def tidy_changes(ok):
    """동시 실행 뒤 refresh_changes.jsonl을 한 장씩 돌린 것과 같게: 실패한 카드의 줄과, 성공한 카드라도 실패한 앞 시도의 줄을 뺀다.
    한 장씩일 때는 attempt()가 시도마다 이 파일을 되돌려 같은 결과가 된다."""
    p = os.path.join(REPO, CHANGES)
    if not os.path.exists(p):
        return
    seen, out = {}, []
    for l in open(p, encoding="utf-8").read().splitlines(keepends=True):
        try:
            T = json.loads(l).get("ticker")
        except ValueError:
            T = None
        if T in ATTEMPT_FROM:   # 이번 실행에 돈 카드: 실행 전 줄은 두고, 그 뒤로는 성공한 마지막 시도의 줄만
            k = seen[T] = seen.get(T, 0) + 1
            if k > RUN_FROM[T] and not (T in ok and k > ATTEMPT_FROM[T]):
                continue
        out.append(l)
    open(p, "w", encoding="utf-8").write("".join(out))


def main():
    global PARALLEL
    weekly = "--weekly" in sys.argv
    check_approved()
    session = json.load(open(os.path.join(REPO, "site_data", "stocks.json")))["priceSession"]
    if "--skip-if-current" in sys.argv and not weekly and os.path.exists(STATUS):
        # 가격 작업은 하루 세 번까지 돈다(늦은 봉 대비) — 같은 세션을 이미 실패 없이 끝냈으면 건너뛴다
        old = json.load(open(STATUS))
        # 종목마다 홈 가격 세션이 다르다(Yahoo가 늦게 준 종목은 전날 세션) — 카드 하나라도 자기 세션보다 뒤면 건너뛰지 않는다
        # (2026-10-08: 10/6 실행 때 10/5에 머문 11장이 그 뒤 "이미 끝났다"로 계속 건너뛰어져 건강 점검에 걸렸다)
        own = {e["ticker"]: e["price"].get("session") for e in json.load(open(os.path.join(REPO, "site_data", "stocks.json")))["tickers"]}
        behind = [t for t, v in old.get("cards", {}).items() if own.get(t) and v.get("date") and v["date"] < own[t]]
        behind += close_off_cards(old.get("cards", {}), behind)
        if old.get("session") == session and old.get("full") and not old.get("failed") and not old.get("problems") and old.get("finished") and not behind and not old.get("autoRetry"):
            print(f"{session} 세션은 이미 끝났다({old['finished']}) — 건너뜀"); return
        if behind:
            print(f"자기 세션보다 뒤처졌거나 홈 종가와 다른 카드 {len(behind)}장이 있어 전체를 다시 만든다: {' '.join(sorted(behind))}", flush=True)
    want = list(dict.fromkeys(a.upper() for a in sys.argv[1:] if not a.startswith("--")))   # 같은 종목 두 번이면 동시에 같은 파일을 쓴다(Codex)
    tickers = want or (gen_tickers() + BANKS + HAND)
    work = os.path.join(V2, ".sec_cache", "_work", "daily")
    os.makedirs(work, exist_ok=True)
    # 공시 자동 반영(기준표를 고친다)보다 먼저 — 여기서 실패하면 되돌릴 것이 없게(Codex 2차)
    jobs = max(1, int(os.environ.get("V2_JOBS") or 1))
    PARALLEL = jobs > 1
    # 동종 카드의 PER 해당 없음을 실행 전 값으로 고정한다(build_peer_score.peer_per_na). 한 장씩 돌 때는 앞 차례 카드가 이번에 바꾼
    # 값을 뒤 카드가 보므로, 실행 중 perNA가 바뀐 카드가 있으면 두 방식의 동종업 점수가 다를 수 있다 — 그날은 실행 전 값을 쓴다(dr 2026-10-24)
    if PARALLEL:
        snap = os.path.join(work, "perna_snapshot.json")
        json.dump({f[:-len("_multiples.json")]: bool(json.load(open(os.path.join(V2, f))).get("perNA"))
                   for f in os.listdir(V2) if f.endswith("_multiples.json")}, open(snap, "w"))
        os.environ["V2_PERNA_SNAPSHOT"] = snap
    before = verdicts()
    status = {"mode": "weekly" if weekly else "daily", "session": session, "full": not want, "problems": [], "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "cards": {}}
    if weekly:
        os.environ["V2_WEEKLY"] = "1"   # 은행 카드는 토요일에 비교 은행·원문 값을 새로 받는다
        weekly_pre(status)
    moved = auto_approve(status, session, set(tickers))
    omoved = outside_approve(status, session, set(tickers))
    try:
        if PARALLEL:
            print(f"카드 {len(tickers)}장을 {jobs}장씩 동시에(은행 {len([T for T in tickers if T in BANKS])}장은 차례대로)", flush=True)
            status["cards"].update(run_cards(tickers, work, jobs))
        else:
            for T in tickers:
                status["cards"][T] = attempt(T, work)
    finally:
        if PARALLEL:
            tidy_changes({T for T, v in status["cards"].items() if v["status"] == "ok"})
        # 자동 반영한 카드가 실패했거나(예외로 루프가 끊겨) 돌지 않았으면 그 회사의 기준표 날짜를 되돌린다 —
        # 카드는 attempt()가 이미 이전 분기로 되돌렸다(분기가 섞이지 않게, Codex)
        reverted = [T for T in moved if status["cards"].get(T, {}).get("status") != "ok"]
        if reverted:
            _p = os.path.join(V2, "sec_approved.json")
            _t = json.load(open(_p))
            for T in reverted:
                cik, old, new = moved[T]
                _t[cik] = old
                status["problems"].append(f"{T}: 새 공시({new}) 자동 반영 실패 — 이전 분기에 둠")
            json.dump(_t, open(_p, "w"), ensure_ascii=False, indent=1)
        import outside_auto as _oa
        for T, cur in omoved.items():
            if status["cards"].get(T, {}).get("status") == "ok":
                _oa.commit(T)
            else:
                _oa.revert(T)
                status["problems"].append(f"{T}: 새 재무제표 6-K({cur}) 자동 반영 실패 — 이전 분기에 둠")
    if weekly:
        weekly_post(status, work, jobs)
    after = verdicts()
    changes = []
    for T in tickers:
        o, n = before.get(T), after.get(T)
        if not o or not n:
            continue
        oj, nj = [j[1] for j in o["judges"]], [j[1] for j in n["judges"]]
        status["cards"][T].update({"date": n.get("date"), "verdict": n["verdict"]})
        if o["verdict"] != n["verdict"] or oj != nj:
            changes.append({"ticker": T, "old": [oj, o["verdict"]], "new": [nj, n["verdict"]]})
    status["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    status["verdictChanges"] = changes
    status["failed"] = [T for T, v in status["cards"].items() if v["status"] == "failed"]
    fresh = alert_new(status)   # 처음 보는 원인만 메일로 — 아는 원인은 요약·토요일 보고에만(2026-11-12)
    if weekly:   # 토요일 결과는 따로 남긴다 — daily_status.json은 매일 덮이므로 새 공시 대기 목록이 다음 날 사라졌다(Codex 2026-10-08)
        json.dump({k: status.get(k) for k in WEEKLY_KEYS}, open(WEEKLY_STATUS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    elif os.path.exists(WEEKLY_STATUS):   # 매일 결과에도 지난 토요일의 대기 목록을 싣는다(어느 토요일 점검인지와 함께)
        w = json.load(open(WEEKLY_STATUS))
        status["newFilings"], status["newFilingsAsOf"] = w.get("newFilings"), w.get("finished")
    status["outsideDue"] = outside_due()
    json.dump(status, open(STATUS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"끝 — ok {sum(v['status'] == 'ok' for v in status['cards'].values())} · 실패 {status['failed']} · 판정·표 변경 {len(changes)}")
    for c in changes:
        print("  ", c)
    for p in status["problems"]:
        print("문제:", p)
    for p in status["knownProblems"]:
        print("아는 문제(메일 보류):", p)
    for p in fresh:
        print("새 문제(메일):", p)
    sys.exit(1 if fresh else 0)


if __name__ == "__main__":
    main()
