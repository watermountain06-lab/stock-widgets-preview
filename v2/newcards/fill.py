"""공통 v2 카드 채우기(비은행) — LIN 스크립트(lin_fill.py)를 일반화. 종목별 내용은 설정 모듈(cfg_{t}.py)에 둔다.
사용: python3 v2/newcards/fill.py VZ   (clone + 배열 + 데이터 블록 뒤 — 보통 build.py가 부른다)
설정 문자열 안의 {…}는 이 스크립트의 변수(SM·selfsc·peersc·DCF·HIST·px·FB·pct·b·eps_ttm·ch·FUND 등)로 f-string처럼 채운다."""
import importlib.util, json, math, os, re, sys
T = sys.argv[1]; t = T.lower()
HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location('cfg', os.path.join(HERE, 'cfg', f'cfg_{t}.py')); C = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(C)
os.chdir(os.path.dirname(HERE))   # v2/
sys.path.insert(0, '.')
import build_multiple_history as bmh
import build_dcf as bd
AUTO = getattr(C, 'AUTO', False)   # 자동 카드(설계 D, 2026-10-10) — 분기마다 고치던 칸을 SEC 자료·규칙 문장으로(auto_card.py)
if AUTO:
    import auto_card as _ac
    _ac.apply(C, T)

CIK = C.CIK
p = f'{T}_full_widget.html'; h = open(p, encoding='utf-8').read()


def one(o, n):
    global h
    c = h.count(o); assert c == 1, (c, o[:100]); h = h.replace(o, n)


def one_done(o, n):
    """틀(NVDA)에 이미 같은 수정이 들어가 있으면 건너뛴다 — 2026-10-05 틀 시절 카드 47장(NVDA 포함)에 이 음수 표시 규칙을 넣었다(E25)."""
    if n in h:
        return
    one(o, n)


def sub(pat, new, flags=re.S):
    global h
    m = list(re.finditer(pat, h, flags)); assert len(m) == 1, (len(m), pat[:90])
    h = h[:m[0].start()] + (new(m[0]) if callable(new) else new) + h[m[0].end():]


_SPEC = re.compile(r"^[<>^=]?[+\- ]?,?(\.\d+)?[a-z%]?$")


def F(s):
    """설정 문자열의 {표현식} · {표현식:형식}을 이 스크립트 변수로 채운다(따옴표가 섞여도 되게 f-string 대신 직접 계산)."""
    def rep(m):
        body = m.group(1); expr, spec = body, ''
        if ':' in body:
            e_, s_ = body.rsplit(':', 1)
            if _SPEC.match(s_):
                expr, spec = e_, s_
        return format(eval(expr, globals()), spec)
    return re.sub(r'\{([^{}]+)\}', rep, s)


DISC_NI = ('IncomeLossFromDiscontinuedOperationsNetOfTax', 'IncomeLossFromDiscontinuedOperationsNetOfTaxAttributableToReportingEntity',
           'DiscontinuedOperationIncomeLossFromDiscontinuedOperationNetOfTax')


def continue_rows(rows, tag):
    """계속사업 순이익 태그(NI_TAGS)가 끊긴 뒤의 기간을 tag(NI_CONTINUE, 총순이익)로 잇는다 — 중단사업이 없어진 분기부터 회사가
    계속사업 태그를 싣지 않는다(WDC 2027 회계 1분기 10-Q, 2026-10-23: NetIncomeLoss만 실려 새 분기 순이익이 비고 카드가 멈췄다).
    EPS 이력의 forward_fill(scripts/fetch_eps_history.py)과 같은 규칙: 기간 전체가 마지막 계속사업 기간 뒤인 행만, 그리고 경계까지의
    마지막 중단사업 손익 행이 있고 0이며 받는 기간과 겹치는 0 아닌 중단사업 손익이 없을 때만. 행은 _facts가 승인일까지로 자른다."""
    own = [r for r in rows if 'start' in r]
    if not own:
        return []
    last = max(r['end'] for r in own)
    newer = [r for r in bmh.concept(CIK, tag) if 'start' in r and r['start'] > last
             and r.get('form') in ('10-Q', '10-K', '10-Q/A', '10-K/A')]   # 위임장(DEF 14A)이 다른 값으로 태깅한 연간 행이 4분기를 바꾸지 않게(Fable)
    if not newer:
        return []
    disc = [d for t_ in DISC_NI for d in bmh.concept(CIK, t_) if 'start' in d]
    before = [d for d in disc if d['end'] <= last]
    tail = max((d['end'] for d in before), default=None)
    if tail is None or any(d.get('val') != 0 for d in before if d['end'] == tail):   # 값이 빈 행은 0의 증거가 아니다(Codex)
        raise SystemExit(f'{T}: 계속사업 순이익이 {last}에서 끝났지만 그 직전 중단사업 손익이 0이라는 기록이 없다 — {tag}로 이을 수 없다')
    for r in newer:
        hit = [d for d in disc if d['start'] <= r['end'] and d['end'] >= r['start'] and d.get('val') != 0]
        if hit:
            raise SystemExit(f"{T}: {r['start']}~{r['end']}에 중단사업 손익 {hit[0]['val']}가 있다 — {tag}로 이을 수 없다")
    return newer


def q(tags, cont=None):
    _, rows = bmh.pick_tag(CIK, tags)
    if cont:
        rows = rows + continue_rows(rows, cont)
    return {e['end']: e['val'] for e in bmh.quarterly_flow(rows, T)}


pct = lambda v: f'{v * 100:.1f}%'
rev = q(bmh.FLOW_TAGS['revenue']); op = q(['OperatingIncomeLoss']); ni = q(getattr(C, 'NI_TAGS', ['NetIncomeLoss']), getattr(C, 'NI_CONTINUE', None))
ocf = q(bmh.FLOW_TAGS['ocf']); cap = q(bmh.FLOW_TAGS['capex'])   # 엔진과 같은 태그 목록 — T는 2026년부터 계속사업 영업현금흐름 태그로만 냈다(2026-10-02)
if getattr(C, 'OP_DISPLAY', None):   # 영업이익 줄이 없는 종목의 카드 표시용 영업이익(엔진 배수에는 안 씀) — CB 보험사: 세전이익 + 이자비용(2026-10-02)
    _pt_tags, _adds = C.OP_DISPLAY
    _pt = q(_pt_tags)
    _add = [(q(_t), _sg) for _t, _sg in _adds]
    op = {k: _pt[k] + sum(_sg * _a.get(k, 0) for _a, _sg in _add) for k in _pt}
for _e, _o, _n in getattr(C, 'OVERRIDE_OP_NI', []):   # 회사가 수정값·보도자료 값을 낸 분기(백만 달러)
    op[_e], ni[_e] = _o * 1e6, _n * 1e6
fcf = {k: ocf[k] - cap[k] for k in ocf if k in cap}
# 본업 기준 종목(core_earnings.json)은 분기 차트·YoY/QoQ 순이익도 본업 순이익((영업이익 + 순이자) × (1 − 그 분기 실효세율, 범위 밖이면 21%))으로(2026-09-24 사용자 결정, GEV 방식)
CORE = T in json.load(open('core_earnings.json'))
ni_gaap = dict(ni)
if CORE:
    _tax = q(['IncomeTaxExpenseBenefit'])
    _pt = q(['IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest', 'IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments'])
    for _k in ni_gaap:
        if _k not in _pt and _k in _tax:
            _pt[_k] = ni_gaap[_k] + _tax[_k]   # 분기 세전 태그가 없는 회사(MRVL)
    # 세율 분모에 반복적 비공제 항목(tax_rate_addback.json)을 되돌려 더한다 — 본업 PER·현금흐름과 같은 세율 규칙(ABBV 조건부 대가, 2026-10-05).
    # 일회성 세금(tax_oneoff.json)은 분기 차트에서 빼지 않는다(GEV·WDC 카드가 "분기 차트는 그 분기 세율 그대로"라고 밝힌 기존 규칙, Codex)
    _ptr = {k: _pt[k] + bmh.rate_addback(T, CIK, k, quarter=True) for k in _pt}
    _txr = dict(_tax)
    _rate = lambda k: _txr[k] / _ptr[k] if _ptr.get(k) and _ptr[k] > 0 and k in _txr and 0 <= _txr[k] / _ptr[k] <= 0.40 else 0.21
    # A8(2026-10-04 사용자 결정): 본업 순이익 = (영업이익 + 순이자) × (1 − 세율). 순이자 결측 분기는 영업이익만.
    _nis = bmh.net_interest_series(CIK, T)
    ni_chart = {k: (op[k] + (bmh.net_interest_at(_nis, k, quarter=True) or 0.0)) * (1 - _rate(k)) for k in op}
else:
    ni_chart = ni
ks = sorted(k for k in rev if k <= C.CUR)[-8:]
cur, yo, qo = ks[-1], ks[-5], ks[-2]
assert (cur, yo, qo) == (C.CUR, C.YO, C.QO), ks
for _k, _v in C.RELEASE.items():   # 보도자료·10-Q 대조(백만 달러, 반올림)
    _s = {'rev': rev, 'op': op, 'ni': ni_gaap, 'ocf': ocf, 'cap': cap}[_k]
    assert abs(_s[cur] / 1e6 - _v) <= getattr(C, 'RELEASE_TOL', 1), (_k, _s[cur], _v)
from decimal import Decimal, ROUND_HALF_UP
r1 = lambda v: float(Decimal(str(v / 1e9)).quantize(Decimal('0.01'), ROUND_HALF_UP))
L8 = C.L8
D = json.loads(re.search(rf'const {T}_DAILY\s*=\s*(\[.*?\]);', h, re.S).group(1)); days = {r[0] for r in D}
MUL = json.load(open(f'{T}_multiples.json')); FB = MUL.get('fairBand'); SM = MUL['multiples']   # 최근 4분기 EPS ≤ 0이면 밴드 없음(GILD, 2026-10-01)
HIST = bd.history(T) or {}   # 현금흐름 미적용 종목(CB)은 이력이 없을 수 있다
DCF = json.loads(re.search(rf'^const {T}_DCF = (\{{.*?\}});', h, re.M).group(1))
FUND = json.loads(re.search(rf'^const {T}_FUNDAMENTAL = (\{{.*?\}});', h, re.M).group(1))
VAL = json.loads(re.search(rf'^const {T}_VALUATION = (\{{.*?\}});', h, re.M).group(1))
selfsc, peersc = VAL['self']['score'], VAL['peer']['score']
px = D[-1][4]
b = bd.base_inputs(T)
eps_ttm = (round(SM['PER']['eps'], 2) if SM.get('PER') and SM['PER'].get('eps') else round(px / SM['PER']['current'], 2) if SM.get('PER') and SM['PER'].get('current') else None)   # 엔진이 낸 반올림 전 값 우선(HCA 30.17 → 30.18, 2026-11-16 사용자 승인)
ratio = px / DCF['base'] if DCF.get('base') else None
_vote = lambda s: 1 if s >= 70 else -1 if s < 30 else 0
_dv = (1 if ratio <= 0.9 else 0 if ratio <= 1.1 else -1 if ratio <= 1.5 else -2) if ratio and DCF['base'] > 0 else -2
if DCF.get('unavailable'):   # 현금흐름 미적용(보험사, 2026-10-02 사용자 결정) — 판정은 자기 이력·동종업 두 칸
    _dv = 0
# 기권 규칙(카드 JS와 같게 — 2026-09-25 사용자 결정): 배수 심판은 유효 배수 3개 이상일 때만 표를 던지고, 아니면 None(기권).
# 기권이 있으면 4표 기준으로 늘려 같은 문턱을 쓴다. 예전에는 여기만 기권 없이 셌다 — CME 동종업(유효 배수 2개)이 −1로 들어가
# 문장은 "합계 −3 고평가", 헤더(JS)는 "적정~고평가"로 갈렸다(Codex 2026-10-16). 일반 생성기 카드 중 해당은 CME뿐(은행·BRKB는 따로).
_valid = lambda side: (VAL.get(side) or {}).get('score') is not None and len([m for m in (VAL[side].get('metrics') or []) if m.get('score') is not None]) >= 3
VOTES = (_vote(selfsc) if _valid('self') else None, _vote(peersc) if _valid('peer') else None, _dv)
_seated = [(v, w) for v, w in zip(VOTES, (1, 1, 2)) if v is not None]
TOTAL = sum(v for v, _ in _seated); _maxw = sum(w for _, w in _seated)
_n = TOTAL * 4 / _maxw if _maxw else 0
VERDICT = '저평가' if _n >= 3 else '적정~저평가' if _n >= 1 else '적정' if _n > -1 else '적정~고평가' if _n > -3 else '고평가'
if len(_seated) < 2:
    VERDICT = '판정 보류'
if DCF.get('unavailable'):   # 현금흐름이 기권하면 카드 JS가 '판정 보류'로 덮어쓴다(BRKB 선례, Fable 2026-10-02)
    VERDICT = '판정 보류'
_refresh = None
if (VOTES, VERDICT) != (C.VOTES, C.VERDICT) and os.environ.get('REFRESH') == '1':
    # 갱신 모드(새 가격·자료로 다시 만들 때, 2026-10-06): 멈추지 않고 cfg의 표·판정을 고치고 기록한다 — 판정이 바뀐 카드는 목록으로 사람이 본다.
    # cfg·기록은 카드를 다 쓴 뒤(맨 끝)에 쓴다 — 중간 확인에서 멈추면 아무것도 바꾸지 않는다(Codex 2026-10-06)
    _refresh = {'ticker': T, 'old': [list(C.VOTES), C.VERDICT], 'new': [list(VOTES), VERDICT], 'self': selfsc, 'peer': peersc, 'ratio': ratio}
    print(f'표·판정 변경 {C.VOTES} {C.VERDICT} → {VOTES} {VERDICT}')
else:
    assert (VOTES, VERDICT) == (C.VOTES, C.VERDICT), (VOTES, VERDICT, selfsc, peersc, ratio)
sgn = lambda v: '기권' if v is None else (f'{v:+d}'.replace('-', '−') if v else '0')
# 점수 → 판정 단어(70 이상 싸다 · 30 미만 비싸다) — cfg 문장에 '(중간)' 같은 단어를 손으로 적으면 갱신 때 틀린다(2026-10-06 GILD·META·PFE·PLD·TMO·VRTX)
score_word = lambda sc: '싸다' if sc >= 70 else '비싸다' if sc < 30 else '중간'
# 부호 붙은 정수 뒤 조사(받침 기준 — 0 영·1 일·3 삼·6 육·7 칠·8 팔은 받침, ㄹ 받침(1·7·8)은 '로'): 표가 바뀌면 '−1는'·'0로'가 되던 것(Fable, 2026-10-05)
jo = lambda v, a_, b_: a_ if abs(v) % 10 in (0, 1, 3, 6, 7, 8) else b_
jo_ro = lambda v: '으로' if abs(v) % 10 in (0, 3, 6) else '로'
RIM = DCF.get('model') == 'rim'
DCF_HOLD = DCF.get('base') is None and '계산 보류' in str(DCF.get('unavailable') or '')   # 엔진 r7 — 낡은 재무상태표로 DCF 계산 보류(MSI, 2026-10-26). 보험사 '미적용'과 문구를 가른다(Fable)   # 관리의료 보험 초과이익모형(research/insurer_rim_prereg.md) — 세 번째 심판 이름과 기권 표기
if RIM and not DCF.get('unavailable'):   # 판정 점수: 엔진(insurer_rim.score_of)과 이 파일의 현금흐름 표가 같아야 한다(§5 대조)
    assert _dv == DCF['score'], ('RIM 판정 점수가 엔진과 다르다', _dv, DCF['score'], ratio)
VOTES_TXT = f'자기 이력 {sgn(VOTES[0])} · 동종업 {sgn(VOTES[1])} · ' + ('초과이익 ' if RIM else '현금흐름 ') + (('기권' if RIM else '보류' if DCF_HOLD else '미적용') if DCF.get('unavailable') else sgn(VOTES[2])); TOTAL_TXT = sgn(TOTAL) + (f'(4표 기준 {_n:+.1f})'.replace('-', '−') if _maxw and _maxw < 4 and not DCF.get('unavailable') else '')   # 현금흐름 미적용(판정 보류)은 환산하지 않는다 — 여기선 미적용 칸을 0표(가중 2)로 세어 −1.3, 화면 JS는 −4.0이었다(TRV Codex 2026-10-21; 해당 TRV만)
SEC = C.SEC; PR = C.PR; TENQ = C.TENQ; LINKS = getattr(C, 'LINKS', {})
ch = (px / D[max(-253, -len(D))][4] - 1) * 100   # 일봉이 1년보다 짧으면 첫날부터(SKHY ADR, 2026-10-05)
CH_TXT = ('제자리(' + format(ch, '+.1f') + '%)') if abs(ch) < 1 else format(ch, '+.0f') + '%'
CH_SPAN = '1년 새' if len(D) >= 253 else '상장 이후'   # 문장용 기간(SKHY ADR 2026-07 상장 — '1년 새'가 틀렸다, Fable 2026-10-12)
if AUTO:
    _ac.texts(C, globals())
for _code in getattr(C, 'PRE', []):
    exec(_code, globals())
import e54_text as _e54   # 일회성 손익 장치(안건 E54)가 이 카드에서 뺀 것을 자기 이력·현금흐름 설명에 적는다(설계 §12 카드 문장, 2026-11-05)
E54 = _e54.apply(C, T, CIK, MUL, bmh, bd)

# ── 1. 헤더 ──
if FB:
    h = re.sub(rf'(id="{t}FairBand"[^>]*>)[^<]*(</span>)', lambda m: m.group(1) + f'${FB["low"]:,} ~ ${FB["high"]:,}' + m.group(2), h, count=1)
    _fbt = F(C.FAIRBAND_TITLE)
    # 엔진이 밴드 하한 크기에 따라 $1·$5·$10 단위로 반올림한다(2026-11-22) — cfg 제목의 고정 글자 '10달러 단위 반올림'을 실제 단위로.
    # 제목에 반올림 단위를 적지 않은 cfg는 바꿀 글자가 없다. 치환 뒤에도 일부 비표준 표현의 10달러 반올림 설명이 남으면 멈춰서 알린다.
    if FB.get('unit') and FB['unit'] != 10:
        _fbt = _fbt.replace('10달러 단위 반올림', f"{FB['unit']}달러 단위 반올림")   # '(10달러 단위 반올림)'과 '(본업 기준, 10달러 단위 반올림)' 꼴 모두
        # 표준 치환 뒤에도 10달러 반올림 설명이 남으면 멈춘다. 숫자의 일부인 10은 세지 않는다 — EPS가 $10.37이면 '$10'이 걸려
        # 정상 카드 14장이 멈췄다(TMUS·GOOGL·UAL 등, 2026-11-28~12-01)
        if re.search(r'((?<![\d.,])10\s*달러|\$\s*10(?![\d.,(]))[^"]{0,20}반올림', _fbt):
            sys.exit(f'{T}: FAIRBAND_TITLE의 10달러 반올림 문구가 표준과 달라 실제 단위(${FB["unit"]})로 못 바꾼다 — cfg 확인')
    one(f'id="{t}FairBand" style=', _fbt + ' style=')
else:   # 같은 자리에 '해당 없음'(틀 구조 유지, CRWD 카드 한정 처리를 공통으로)
    sub(rf'id="{t}FairBand" style="[^"]*">[^<]*<', F(C.FAIRBAND_TITLE) + ' style="font-size:22px;color:var(--text3);">해당 없음<')
# 헤더 '실제 5년'은 cfg 고정 글자 — 실제 성장 구간이 5년보다 짧으면(분사·매각·이력 부족 — NEM 4.5년) 그 길이로(Codex dr 2026-10-18)
_gs = HIST.get('growth_5y_span')
_gy = None
if _gs:
    import datetime as _dt
    _y = (_dt.date.fromisoformat(_gs[1]) - _dt.date.fromisoformat(_gs[0])).days / 365.25
    _gy = None if _y >= 4.7 else f'{_y:.1f}년'
one('<span class="meta-label">현재가 요구 성장 (5년 · 실제 3년 +110%)</span>', F(C.HEADER_REQ_LABEL).replace('실제 5년', f'실제 {_gy}') if _gy else F(C.HEADER_REQ_LABEL))

# 루트 카드의 마지막 종목(DE)은 '다음'이 막혀 있다 — 새 종목 meta의 '이전'이 이 종목을 가리키면 그 종목으로 잇는다(ADI 추가 때 카드에 직접 고친 것, 2026-10-05)
_nb = '<span class="back-bar-nav disabled">다음 ▶</span>'
if _nb in h:
    for _mf in sorted(os.listdir(os.path.join(HERE, 'meta'))):
        if f'href="{T}_full_widget.html"' in json.load(open(os.path.join(HERE, 'meta', _mf), encoding='utf-8')).get('prev', ''):
            _nt = _mf[:-5].upper()
            one(_nb, f'<a class="back-bar-nav" href="{_nt}_full_widget.html">다음 {_nt} ▶</a>')
            break

# ── 2. 기본적 분석 ──
if L8[0] != 'Q3 FY25':
    one('분기 매출 / 순이익 / 영업이익률 (Q3 FY25~Q2 FY27)', f'분기 매출 / 순이익 / 영업이익률 ({L8[0]}~{L8[-1]})')
sub(r'const revenue=\[[^\]]*\];', 'const revenue=' + json.dumps([r1(rev[k]) for k in ks]).replace(' ', '') + ';')
sub(r'const netIncome=\[[^\]]*\];', 'const netIncome=' + json.dumps([r1(ni_chart[k]) for k in ks]).replace(' ', '') + ';')
if CORE:
    h = h.replace('분기 매출 / 순이익 / 영업이익률', '분기 매출 / 순이익(본업 기준) / 영업이익률', 1)
opm = [round(op[k] / rev[k] * 100, 1) for k in ks]
assert C.OPM_RANGE[0] < min(opm) and max(opm) < C.OPM_RANGE[1], opm
sub(r'const opm=\[[^\]]*\];', 'const opm=' + json.dumps(opm).replace(' ', '') + ';')
one('const y2min=40, y2max=75;', f'const y2min={C.Y2[0]}, y2max={C.Y2[1]};')
if L8[0] != 'Q3 FY25':
    one("labels:['Q3 FY25','Q4 FY25','Q1 FY26','Q2 FY26','Q3 FY26','Q4 FY26','Q1 FY27','Q2 FY27'],", 'labels:' + json.dumps(L8).replace('"', "'").replace(', ', ',') + ',')
QL = C.QLABEL   # 예: 'Q2 2026'
# 설비투자 태그가 없는 회사(NEE — 회사 고유 태그)는 FCF·Capex 칸을 같은 자리에 "해당 없음"으로(2026-10-02)
for lab, val, subt in [('FCF', f'${r1(fcf[cur])}B' if cur in fcf else '해당 없음', F(C.FCF_SUB)), ('Capex', f'${r1(cap[cur])}B' if cur in cap else '해당 없음', F(C.CAPEX_SUB))]:
    sub(rf'<div class="stat-label">{lab} \(Q2 FY27\)</div>\n      <div class="stat-value">[^<]*</div>\n      <div class="stat-sub">[^<]*</div>',
        f'<div class="stat-label">{lab} ({QL})</div>\n      <div class="stat-value">{val}</div>\n      <div class="stat-sub">{subt}</div>')
_s3 = C.STAT3
sub(r'<div class="stat-label">R&amp;D \(Q2 FY27\)</div>\n      <div class="stat-value">[^<]*</div>\n      <div class="stat-sub">[^<]*</div>',
    f'<div class="stat-label">{F(_s3[0])}</div>\n      <div class="stat-value">{F(_s3[1])}</div>\n      <div class="stat-sub">{F(_s3[2])}</div>')
sub(r'<div class="stat-value">11월 중순 예상</div>\n      <div class="stat-sub">일정 · Q3 FY27</div>',
    f'<div class="stat-value">{C.NEXT[0]}</div>\n      <div class="stat-sub">{C.NEXT[1]}</div>')
one('재무 건전성 — 안정성·활동성 (Q2 FY27 · 2026.07.26 기준)', f'재무 건전성 — 안정성·활동성 ({QL} · {C.CUR.replace("-", ".")} 기준)')
_, arows = bmh.pick_tag(CIK, ['Assets'])
AS = {r['end']: r['val'] / 1e6 for r in sorted(arows, key=lambda r: r['filed']) if r.get('form') == '10-K'}
a1, a0 = AS[C.FY_ENDS[0]], AS[C.FY_ENDS[1]]
sub(r'<span class="diag-label">총자산증가율</span><span class="diag-value">[^<]*</span><span class="diag-note">[^<]*</span>',
    f'<span class="diag-label">총자산증가율</span><span class="diag-value">{(a1 / a0 - 1) * 100:+.1f}%</span><span class="diag-note">{C.FY_LABEL} 말 ${a1 / 1000:.1f}B(전년 ${a0 / 1000:.1f}B) · 연간 지표</span>')
sub(r'<div style="margin-top:14px;font-size:11\.5px;color:var\(--text2\);line-height:1\.6;">유동비율·당좌비율.*?</div>',
    '<div style="margin-top:14px;font-size:11.5px;color:var(--text2);line-height:1.6;">' + F(C.HEALTH_NOTE)
    + f' <a href="{TENQ}" target="_blank" rel="noopener">{C.TENQ_NAME} (SEC) →</a></div>')
class _JsNull:
    def __repr__(self):
        return 'null'
vec = lambda e: [r1(rev[e]), r1(op[e]), r1(ni_chart[e]), (r1(fcf[e]) if e in fcf else _JsNull())]
f = lambda a, b_: '—' if a is None or b_ is None else ('흑자 전환' if a > 0 else '적자 지속') if b_ <= 0 else ('적자 전환' if a <= 0 else ('약 %.0f배' % (a / b_) if a / b_ >= 10 else ('0.0%' if abs(a / b_ - 1) < 0.0005 else '%+.1f%%' % ((a / b_ - 1) * 100))))
yd = [f(rev[cur], rev[yo]), f(op[cur], op[yo]), f(ni_chart[cur], ni_chart[yo]), f(fcf.get(cur), fcf.get(yo))]
qd = [f(rev[cur], rev[qo]), f(op[cur], op[qo]), f(ni_chart[cur], ni_chart[qo]), f(fcf.get(cur), fcf.get(qo))]
tq = lambda a: ', '.join(f"'{x}'" for x in a)
sub(r"curLabel: 'Q2 FY27', cmpLabel: 'Q2 FY26',\n    titleSuffix: '[^']*',\n    chart: \{ cur: \[[^\]]*\], cmp: \[[^\]]*\] \},\n    deltas: \[[^\]]*\],",
    f"curLabel: '{QL}', cmpLabel: '{C.YL}',\n    titleSuffix: 'YoY ({QL} vs {C.YL})',\n    chart: {{ cur: {vec(cur)}, cmp: {vec(yo)} }},\n    deltas: [{tq(yd)}],")
sub(r"curLabel: 'Q2 FY27', cmpLabel: 'Q1 FY27',\n    titleSuffix: '[^']*',\n    chart: \{ cur: \[[^\]]*\], cmp: \[[^\]]*\] \},\n    deltas: \[[^\]]*\],",
    f"curLabel: '{QL}', cmpLabel: '{C.QQL}',\n    titleSuffix: 'QoQ ({QL} vs {C.QQL})',\n    chart: {{ cur: {vec(cur)}, cmp: {vec(qo)} }},\n    deltas: [{tq(qd)}],")
fn = lambda a, extra='': (f"footnote: '기준일: {C.CUR.replace('-', '.')}({QL}) vs {a} · GAAP 기준{(', 순이익은 본업 기준(공시 순이익 ' + QL + ' $' + str(r1(ni_gaap[cur])) + 'B)') if CORE else ''} · FCF는 영업현금흐름 − {getattr(C, 'CAPEX_LABEL', '설비투자')} · {extra}"
                          f"<a href=\"{PR[getattr(C, 'PR_CUR', 'q2')]}\" target=\"_blank\" rel=\"noopener\">{(getattr(C, 'TENQ_NAME', None) or (QL + ' 10-Q')) + ' (SEC)' if PR[getattr(C, 'PR_CUR', 'q2')] == getattr(C, 'TENQ', None) else C.CO + ' ' + QL + ' 실적 보도자료 (SEC 8-K)'} →</a>'")   # 링크가 10-Q면 10-Q 이름(이름은 늘 '실적 보도자료'였다 — Codex FRT r2, 2026-11-21)
sub(r"footnote: '기준일: 2026\.07\.26\(Q2 FY27\) vs 2025\.07\.27\(Q2 FY26\)[^\n]*'", fn(f'{C.YO.replace("-", ".")}({C.YL})', F(C.YOY_EXTRA)))
sub(r"footnote: '기준일: 2026\.07\.26\(Q2 FY27\) vs 2026\.04\.26\(Q1 FY27\)[^\n]*'", fn(f'{C.QO.replace("-", ".")}({C.QQL})'))
if QL != 'Q2 FY27':
    one('<span id="fundPeriodTitle">YoY (Q2 FY27 vs Q2 FY26)</span>', f'<span id="fundPeriodTitle">YoY ({QL} vs {C.YL})</span>')
SEG = C.SEG
tot = sum(v for _, v, _ in SEG)
if AUTO and abs(tot + C.SEG_ADJ - rev[cur] / 1e6) > 1.5:
    # 카드가 쓰는 매출이 엔진 매출과 다른 카드(CVX 총수익 = 판매 + 지분법·기타 수익, WMT 회비 포함 총수익) — 차이를 조정에 넣되,
    # 사람이 확인한 조정값(cfg SEG_ADJ: CVX 2,881·WMT 1,837)과 같은 부호로 0.5~1.5배일 때만(2026-10-11)
    _d = rev[cur] / 1e6 - tot - C.SEG_ADJ
    _h = getattr(C, '_SEG_ADJ_HAND', 0) or 0
    _want = C.SEG_ADJ + _d
    if not (_h and _want * _h > 0 and 0.5 * abs(_h) <= abs(_want) <= 1.5 * abs(_h)):
        raise SystemExit(f'{T}: 부문 합 {tot:,} + 조정 {C.SEG_ADJ:,}이 카드 매출 {rev[cur] / 1e6:,.0f}와 맞지 않는다 — SEG_MAP 확인')
    _old_note = _ac.adj_note(C)
    C.SEG_ADJ = round(_want)
    C.SEG_NOTE = _ac.adj_note(C) + (C.SEG_NOTE[len(_old_note):] if _old_note and C.SEG_NOTE.startswith(_old_note) else C.SEG_NOTE)   # 각주의 조정 설명도 새 값으로(Codex)
assert abs(tot + C.SEG_ADJ - rev[cur] / 1e6) <= 1.5, (tot, C.SEG_ADJ, rev[cur])
leg = ''.join(f'\n          <div style="display:flex;align-items:center;gap:7px;font-size:11px;color:var(--text2);white-space:nowrap;"><span style="width:8px;height:8px;border-radius:50%;background:{c};display:inline-block;flex-shrink:0;"></span>{n} <strong style="color:var(--text);">${v / 1000:.2f}B · {v / tot * 100:.1f}%</strong></div>' for n, v, c in SEG)
sub(r'<div class="card-title">매출 구성 — Market Platform.*?</div>\n\n      <div style="display:flex;align-items:center;justify-content:center;gap:20px;">.*?\n      </div>\n\n      <div class="yoy-footnote" style="margin-top:14px;">.*?</div>',
    f'<div class="card-title">{C.SEG_TITLE} ({QL} · {C.CUR.replace("-", ".")} 기준)</div>\n\n      <div style="display:flex;align-items:center;justify-content:center;gap:20px;">\n        <div class="chart-wrap" style="height:170px;width:170px;flex-shrink:0;">\n          <canvas id="segmentPieChart"></canvas>\n        </div>\n        <div style="display:flex;flex-direction:column;gap:9px;">' + leg +
    '\n        </div>\n      </div>\n\n      <div class="yoy-footnote" style="margin-top:14px;">' + F(C.SEG_NOTE) + '</div>')
sub(r'// ─── 매출 구성 도넛 차트 \([^)]*\) ───', f'// ─── 매출 구성 도넛 차트 ({QL}, 백만 달러) ───')
one('const total = 96221;', f'const total = {tot};')
one("labels:['Hyperscale','AI Clouds·Industrial·Enterprise','Edge Computing'],", 'labels:' + json.dumps([n for n, _, _ in SEG], ensure_ascii=False) + ',')
one('data:[48710, 40313, 7198],', 'data:[' + ', '.join(str(v) for _, v, _ in SEG) + '],')
sub(r"backgroundColor:\['#[0-9a-fA-F]{6}','#4d7a00','#3498db'\],", 'backgroundColor:' + json.dumps([c for _, _, c in SEG]) + ',')
one('<div class="card-title">자본배분 · 주주환원 (Q2 FY27 · 2026.07.26 기준)</div>', f'<div class="card-title">자본배분 · 주주환원 ({QL} · {C.CUR.replace("-", ".")} 기준)</div>')
(z1l, z1v), (z2l, z2v), (z3l, z3t, z3v) = C.CAPITAL
one('<span class="zone-label">자사주 매입 (Q2 FY27)</span>\n          <div style="display:flex;align-items:center;gap:8px;">\n            <span class="zone-val">$19.7B</span>',
    f'<span class="zone-label">{z1l}</span>\n          <div style="display:flex;align-items:center;gap:8px;">\n            <span class="zone-val">{z1v}</span>')
one('<span class="zone-label">잔여 바이백 승인 한도 (2026.07.26 기준)</span>\n          <span class="zone-val">$99.3B</span>',
    f'<span class="zone-label">{z2l}</span>\n          <span class="zone-val">{z2v}</span>')
sub(r'<span class="zone-label">배당 \(Q2 FY27\)</span>\n          <div style="display:flex;align-items:center;gap:8px;">\n            <span class="zone-tag" style="background:rgba\(240,192,64,0\.18\);color:var\(--gold\);">[^<]*</span>\n            <span class="zone-val">\$6\.0B</span>',
    f'<span class="zone-label">{z3l}</span>\n          <div style="display:flex;align-items:center;gap:8px;">\n            <span class="zone-tag" style="background:rgba(240,192,64,0.18);color:var(--gold);">{z3t}</span>\n            <span class="zone-val">{z3v}</span>')
CHECK = (f'<div class="card-title">다음 실적 체크포인트 <span style="color:var(--gold);font-weight:600;">{C.CHECK_WHEN}</span></div>\n    <div style="font-size:12px;color:var(--text2);line-height:1.8;">\n'
         + '\n'.join(f'      <div{" style=\"margin-bottom:8px;\"" if i < 3 else ""}><strong style="color:var(--accent2);">{"①②③④"[i]}</strong> {F(x)}</div>' for i, x in enumerate(C.CHECK)) + '\n    </div>')
sub(r'<div class="card-title">다음 실적 체크포인트 <span[^>]*>[^<]*</span></div>\n    <div style="font-size:12px;color:var\(--text2\);line-height:1\.8;">.*?\n    </div>', CHECK)
_usd = lambda v: ('−$' if v < 0 else '$') + f'{abs(v):.2f}'   # 음수 기본값(BA) — "$-63.51" 대신 "−$63.51"
if (DCF.get('nonopPerShare') or 0) >= 0.5 and not (AUTO and DCF.get('base') is not None and DCF['base'] <= 0):   # 자동 카드: 음수 기본값은 이 줄에서도 드러내지 않는다(BA, Fable)
    one('<div class="note" data-dcf-nonop>기본 시나리오 $314 = 사업 가치 $310 + 비영업 자산 $4(주당, 지분·장기투자)</div>', f'<div class="note" data-dcf-nonop>기본 시나리오 {_usd(DCF["base"])} = 사업 가치 {_usd(DCF["base"] - DCF["nonopPerShare"])} + 비영업 자산 ${DCF["nonopPerShare"]:.2f}(주당, {C.NONOP_WHAT})</div>')
else:
    one('<div class="note" data-dcf-nonop>기본 시나리오 $314 = 사업 가치 $310 + 비영업 자산 $4(주당, 지분·장기투자)</div>', '<div class="note" data-dcf-nonop hidden></div>')

# ── 3. 밸류에이션 ──
PH = C.PH
if C.PEER_FILE:
    U = json.load(open(C.PEER_FILE))['tickers']
    _isnum = lambda tk, k: isinstance(U.get(tk, {}).get(k), (int, float))
    peers = {k: [(tk, round(U[tk][k], 1)) for tk in PH if _isnum(tk, k) and not (k in C.CHART_CAP and U[tk][k] > C.CHART_CAP[k])] for k in ('per', 'pbr', 'psr', 'pcr', 'evebitda')}
    miss = {k: [tk for tk in PH if not _isnum(tk, k)] for k in peers}
    # C9(2026-10-04)로 순이익률 2% 미만·적자 종목의 PER이 perNA로 옮겨져 'negative' 표시가 사라졌다 — 카드가 '적자'로 적은 것은 cfg MISS_WHY로(NEM·BMY·VRTX)
    _why = lambda tk, k: getattr(C, 'MISS_WHY', {}).get((tk, k)) or (' 적자' if U.get(tk, {}).get(k) == 'negative' else ' 값 없음')
    _ua = json.load(open(C.PEER_FILE))['asOf']
    _ld = D[-1][0]   # 카드 막대 날짜 = 카드 마지막 종가(재현 모드에서는 옛 카드 날짜, 2026-10-05 — 예전엔 9/30 고정)
    DT = f'{int(_ua[5:7])}/{int(_ua[8:10])} 종가' + ('' if _ua == _ld else f'({T} 막대는 {int(_ld[5:7])}/{int(_ld[8:10])})')
else:
    import build_peer_score as bps
    PR_ = bps.load_prices()
    now = {tk: bps.multiples_now(tk, PR_) for tk in PH}
    peers = {k: [(tk, round(now[tk][0][k], 1)) for tk in PH if k in now[tk][0] and not (k in C.CHART_CAP and now[tk][0][k] > C.CHART_CAP[k])] for k in ('per', 'pbr', 'psr', 'pcr', 'evebitda')}
    miss = {k: [tk for tk in PH if k not in now[tk][0]] for k in peers}
    _why = lambda tk, k: getattr(C, 'MISS_WHY', {}).get((tk, k), ' 값 없음')
    DT = f'{min(v[1] for v in now.values())[5:].replace("-", "/")}~{max(v[1] for v in now.values())[5:].replace("-", "/")} 카드 기준({T} 막대는 {int(D[-1][0][5:7])}/{int(D[-1][0][8:10])})'
_m = lambda k: f' ({"·".join(tk + _why(tk, k) for tk in miss[k])})' if miss[k] else ''
_cur = lambda k: (SM.get({'per': 'PER', 'pbr': 'PBR', 'psr': 'PSR', 'pcr': 'PCR', 'evebitda': 'EV/EBITDA'}[k]) or {}).get('current') or 0
_mx = lambda k: int(math.ceil(max([v for _, v in peers[k]] + [min(_cur(k), C.SELF_CAP.get(k, 1e9))] + [1]) * 1.15 / 5) * 5)
meta = {k: (C.CHART_TITLES[k] + _m(k) + C.CHART_NOTE.get(k, ''), {'per': 'PER', 'pbr': 'PBR', 'psr': 'PSR(TTM)', 'pcr': 'PCR(FCF)', 'evebitda': 'EV/EBITDA'}[k], _mx(k)) for k in peers}
one('<div class="vs-name" title="같은 IT 섹터 종목들보다 배수가 얼마나 낮은가. 높을수록 싸다.">동종업 대비</div>',
    f'<div class="vs-name" title="{C.PEER_NAME_TITLE}">동종업 대비</div>')
md = 'const MULTIPLE_DATA = {\n' + ',\n'.join(
    f"  {k}: {{\n    title: '{meta[k][0]} · {DT}',\n    unit: '{meta[k][1]}', max: {meta[k][2]}, {t}Value: null,\n    peers: [\n" +
    ',\n'.join(f"      {{ name:'{n}', value:{v}, status:'reference' }}" for n, v in peers[k]) + "\n    ]\n  }" for k in peers) + '\n};'
sub(r'const MULTIPLE_DATA = \{.*?\n\};', md)
one('<div class="card-title"><span id="multipleCompareTitle">글로벌 AI 반도체 PER 비교</span></div>',
    f'<div class="card-title"><span id="multipleCompareTitle">{meta["per"][0]} · {DT}</span></div>')
sub(r'<div class="vs-premise">.*?</div>\n    <div class="verdict-summary-risk">.*?</div>',
    '<div class="vs-premise">' + F(C.PREMISE) + '</div>\n    <div class="verdict-summary-risk">⚠️ ' + F(C.RISK) + '</div>')
SCORES = f"""const {T}_SCORES = {{
  fundamental: {FUND["score"]},   // 재무건전성 + 성장·수익성 (밸류에이션 축 제외)
  peer: {peersc},          // {C.PEER_COMMENT}
  selfHistory: {selfsc},   // 자기 5년 배수 분포 백분위 ({D[0][0]} ~ {D[-1][0]})
  asOf: "{D[-1][0]}",
  fundamentalAsOf: "{C.CUR}",   // {C.FUND_ASOF_NOTE}
}};"""
sub(rf'const {T}_SCORES = \{{.*?\n\}};', SCORES)
sub(r'// 기본적 분석이 98\.1이 아니라 96\.1인 이유\..*?// `--basis annual`로 돌리면 98\.1이 그대로 나온다 — 배점을 안 건드렸다는 확인이다\.\n', '')
_src = getattr(C, 'AUTO_OUTSIDE', None) or {}   # 외국 발행사는 10-Q·10-K가 아니라 6-K 원문(2026-10-11)
one("+ `\\n대차대조표와 마진은 ${S.fundamentalAsOf} 분기(확인 필요), 성장률은 연간 시계열을 쓴다.`",
    ("+ `\\n대차대조표는 ${S.fundamentalAsOf} 시점, 마진·이자보상배율은 " + C.FY_LABEL + f" 연간({_src.get('k_src', '10-K')}), 성장률은 연간 시계열(" + C.FY_LABEL + "까지)을 쓴다.`"
     if FUND.get('periodSource') == '10-K' else   # 최신 공시가 10-K면 분기가 아니라 연간 값이다(STX, Codex 2026-10-01)
     "+ `\\n대차대조표와 마진은 ${S.fundamentalAsOf} 분기(" + QL + f", {_src.get('q_src', '10-Q')}), 성장률은 연간 시계열(" + C.FY_LABEL + "까지)을 쓴다.`"))
one("+ `\\n(확인 필요 — NVDA 문장 자리)`);", "+ `\\n" + F(C.FUND_TIP) + "`);")
one("+ `\\n(확인 필요 — NVDA 문장 자리)`\n", "+ `\\n" + F(C.SELF_TIP) + "`\n")
if '`이 종목 자신의 5년 배수 분포에서 현재값이 하위 몇 %인지를 점수로 쓴 값이다.`' in h:   # 틀(NVDA)은 2026-10-05에 고쳐졌다(E13)
    one('`이 종목 자신의 5년 배수 분포에서 현재값이 하위 몇 %인지를 점수로 쓴 값이다.`', '`이 종목 자신의 5년 배수 분포에서 지금과 배수가 같거나 높았던 날의 비율을 점수로 쓴 값이다.`')
if getattr(C, 'SELF_SPAN', None):   # 자기 이력이 5년보다 짧은 종목(분사·흑자 전환) — "5년" 표기를 실제 이력으로(2026-10-02, DHR Codex)
    one('<div class="card-title">배수별 자기 5년 위치</div>', f'<div class="card-title">배수별 자기 이력 위치 ({C.SELF_SPAN})</div>')
    one(f'title="지난 5년 {T} 자신의 배수보다', f'title="{T} 자신의 배수 이력({C.SELF_SPAN})보다')
    # 틀 문구가 E13(2026-10-05)에서 '지금과 배수가 같거나 높았던 날의 비율'로 바뀌어 옛 앵커('지금보다')가 없어졌다 — 둘 다 받는다
    _sa = '`이 종목 자신의 5년 배수 분포에서 지금보다' if '`이 종목 자신의 5년 배수 분포에서 지금보다' in h else '`이 종목 자신의 5년 배수 분포에서 지금과'
    one(_sa, _sa.replace('5년 배수 분포에서', f'배수 이력({C.SELF_SPAN})에서'))
one("`같은 GICS 섹터(Information Technology) 안에서 배수 순위를 매긴 값이다.`", "`" + F(C.PEER_TIP[0]) + "`")
one("+ `\\n회계 기준이 다른 종목(IFRS)과 사업모델이 다른 종목(파운드리)이 섞여 있다.`);", "+ `\\n" + F(C.PEER_TIP[1]) + "`);")

# ── 4. 내재가치 ──
new = [F(x) for x in C.STORIES]
olds = re.findall(r'<td class="story">(지난 5년 성장 속도의 절반.*?|지난 5년의 성장 속도로.*?|최근 3년의 성장 속도로.*?)</td>', h)
assert len(olds) == 3, len(olds)
for o, n in zip(olds, new):
    assert h.count(o) == 1
    h = h.replace(o, n)
if DCF.get('unavailable'):   # 현금흐름 미적용 — 계산했다는 문구를 빼고 사유만(CB)
    one('<div class="lede">회사가 앞으로 벌어들일 현금만으로 계산한 주당 가치다.</div>', '<div class="lede">' + ('재무상태표 일부 항목이 오래돼 현금흐름 내재가치 계산을 보류했다.' if DCF_HOLD else '이 종목은 현금흐름 내재가치를 계산하지 않는다.') + '</div>')
    one('<div class="note">세 값은 확률이 아니라, 과거 실적에서 서로 다른 가정을 뽑아 계산한 결과다.</div>', '<div class="note">' + F(C.DCF_NOTE) + '</div>')
else:
 one('<div class="note">세 값은 확률이 아니라, 과거 실적에서 서로 다른 가정을 뽑아 계산한 결과다.</div>',
    '<div class="note">세 값은 확률이 아니라, 과거 실적에서 서로 다른 가정을 뽑아 계산한 결과다.' + (' ' + F(C.DCF_NOTE) if getattr(C, 'DCF_NOTE', '') else '') + '</div>')
# 음수·$10 미만 시나리오, 이력 기간 표기(카드 한정 패치 모음 — PANW·TMO·LIN·CRWD에서 쓴 것과 같다)
h = h.replace("'계산 불가(음수)'", "'0 이하'")   # 옛 표기를 단 카드도 새 표기로(2026-10-21 HPE Codex) — 아래 one_done이 새 문구를 찾는다
h = re.sub(r"(Math\.round\((?:d|D)\.(?:low|high)\)\) : )'계산 불가'", r"\1'0 이하'", h)   # 보수·낙관 칸의 옛 '계산 불가'(계산된 음수 값)도
h = h.replace("${d.base <= 0 ? '계산 불가(음수)'", "${d.base <= 0 ? '0 이하'")
one_done("    el.textContent = '$' + D[el.dataset.dcfValue].toFixed(2);", "    const v0 = D[el.dataset.dcfValue]; el.textContent = v0 > 0 ? '$' + v0.toFixed(2) : '0 이하';   // 카드 한정")
one_done("    const v = D[el.dataset.dcfUpside];\n    el.textContent = pct(v); el.style.color = tone(v);",
    "    const v = D[el.dataset.dcfUpside];\n    if (!(v > 0)) { el.textContent = '—'; return; }   // 음수 시나리오(카드 한정)\n    el.textContent = pct(v); el.style.color = tone(v);")
one_done("    + ' · 높은 성장 $' + Math.round(d.high) + '</span>';", "    + ' · 낙관 ' + (d.high > 0 ? '$' + (d.high < 10 ? d.high.toFixed(2) : Math.round(d.high)) : '0 이하') + '</span>';")
one_done("    + '<span class=\"logic-denom\"> · 낮은 성장 $' + Math.round(d.low)", "    + '<span class=\"logic-denom\"> · 보수 ' + (d.low > 0 ? '$' + (d.low < 10 ? d.low.toFixed(2) : Math.round(d.low)) : '0 이하')")
one("m.percentile >= 50 ? `5년 중 상위 ${Math.round(100 - m.percentile)}%` : `5년 중 하위 ${Math.round(m.percentile)}%`;",
    "m.percentile >= 50 ? `${m.days < 1200 ? (m.days / 252).toFixed(1) + '년' : '5년'} 중 상위 ${Math.round(100 - m.percentile)}%` : `${m.days < 1200 ? (m.days / 252).toFixed(1) + '년' : '5년'} 중 하위 ${Math.round(m.percentile)}%`;   // 이력이 짧은 배수는 실제 기간(카드 한정)")
one_done("  const every = SCN.flatMap(s => G.values[s[0]].flat()).concat(price != null ? [price] : []);",
    "  const every = SCN.flatMap(s => G.values[s[0]].flat()).filter(v => v != null && v > 0).concat(price != null ? [price] : []);   // 음수 칸 제외(카드 한정)")
one_done("    pv.textContent = '주당 $' + Math.round(pick); pv.style.color = col;",
    "    pv.textContent = pick > 0 ? '주당 $' + (pick < 10 ? pick.toFixed(2) : Math.round(pick)) : '0 이하'; pv.style.color = col;")
one_done("    if (price != null) { pu.textContent = '현재가 대비 ' + pct(pick); pu.style.color = tone(pick); }",
    "    if (price != null) { pu.textContent = pick > 0 ? '현재가 대비 ' + pct(pick) : '—'; pu.style.color = pick > 0 ? tone(pick) : ''; }")
one_done("      + SCN.map((s, i) => `<div class=\"ruler-pt${i === st.scn ? ' on' : ''}\" style=\"left:${x(vals[i])};color:${s[2]}\">`\n        + `<div class=\"ruler-lab\">${s[0]}<br>$${Math.round(vals[i])}</div><div class=\"ruler-dot\" style=\"background:${s[2]}\"></div></div>`).join('');",
    "      + SCN.map((s, i) => !(vals[i] > 0) ? '' : `<div class=\"ruler-pt${i === st.scn ? ' on' : ''}\" style=\"left:${x(vals[i])};color:${s[2]}\">`\n        + `<div class=\"ruler-lab\">${s[0]}<br>$${vals[i] < 10 ? vals[i].toFixed(2) : Math.round(vals[i])}</div><div class=\"ruler-dot\" style=\"background:${s[2]}\"></div></div>`).join('');")
h = h.replace("'$' + Math.round(d.base)", "'$' + (Math.abs(d.base) < 10 ? d.base.toFixed(2) : Math.round(d.base))")
h = h.replace("'$' + Math.round(D.base)", "'$' + (Math.abs(D.base) < 10 ? D.base.toFixed(2) : Math.round(D.base))")
h = h.replace("${Math.round(d.base)}", "${Math.abs(d.base) < 10 ? d.base.toFixed(2) : Math.round(d.base)}").replace("${Math.round(D.base)}", "${Math.abs(D.base) < 10 ? D.base.toFixed(2) : Math.round(D.base)}")
sub(r'<div class="reverse">.*?</div>', '<div class="reverse">—</div>')   # JS가 문장으로 채운다(틀 NVDA 숫자 제거)
# 기본 내재가치가 0 이하면 헤더·밸류에이션 칸을 "0 이하"·"—"로 — 시나리오 표의 "0 이하"와 맞춘다(옛 표기 "계산 불가(음수)" — 계산된 음수 값이라 2026-10-21 HPE Codex로 바꿈)(T·WELL, Fable 2026-10-02)
one_done("put('dcf', '$' + (Math.abs(D.base) < 10 ? D.base.toFixed(2) : Math.round(D.base)));", "put('dcf', D.base > 0 ? '$' + (Math.abs(D.base) < 10 ? D.base.toFixed(2) : Math.round(D.base)) : '0 이하');")
one_done("    if (D && D.base != null) { const u = (D.base / last[4] - 1) * 100;", "    if (D && D.base != null && D.base > 0) { const u = (D.base / last[4] - 1) * 100;")
one_done("  if (box)  box.innerHTML = '$' + (Math.abs(d.base) < 10 ? d.base.toFixed(2) : Math.round(d.base))", "  if (box)  box.innerHTML = (d.base > 0 ? '$' + (Math.abs(d.base) < 10 ? d.base.toFixed(2) : Math.round(d.base)) : '0 이하')")
one_done("put('low', '$' + Math.round(D.low));", "put('low', D.low > 0 ? '$' + (D.low < 10 ? D.low.toFixed(2) : Math.round(D.low)) : '0 이하');")
# 시나리오 범위·갈림은 세 값 최소·최대(이름 순서가 뒤집힌 카드가 많다 — AXP·CRWD·LIN)
one_done("  const split = D.low > 0 && D.high > 0 && D.low < price && price < D.high;\n  const range = (D.low > 0 && D.high > 0)\n    ? `시나리오 범위: 낙관 기준 ${(price / D.high).toFixed(2)} ~ 보수 기준 ${(price / D.low).toFixed(2)}` : '';",
    "  const _mn = Math.min(D.low, D.base, D.high), _mx = Math.max(D.low, D.base, D.high);   // 세 시나리오 최소·최대(카드 한정)\n  const split = _mn > 0 && _mn < price && price < _mx;\n  const range = _mn > 0\n    ? `시나리오 범위: ${(price / _mx).toFixed(2)} ~ ${(price / _mn).toFixed(2)}(세 시나리오 최대·최소 기준)` : '';")
# 내재가치 추적선 음수 값(카드 한정, LIN)
one_done("      : dcfVisible.flatMap(t => [clipDcf(t.low), clipDcf(t.high)]);", "      : dcfVisible.flatMap(t => [t.low, t.base, t.high].filter(v => v > 0).map(clipDcf));   // 음수는 빼고 기본도 축에 넣는다(카드 한정, Codex)")
one_done("          const yTop = overlapOnly ? py(clipDcf(e.v.base)) - 6 : py(clipDcf(e.v.high));\n          const yBot = overlapOnly ? py(clipDcf(e.v.base)) + 6 : py(clipDcf(e.v.low));",
    "          const _vmx = Math.max(e.v.low, e.v.base, e.v.high), _vmn = Math.max(Math.min(e.v.low, e.v.base, e.v.high), 0);   // 순서가 뒤집힌 시나리오도 잡히게(카드 한정, Codex)\n          const yTop = overlapOnly ? py(clipDcf(e.v.base)) - 6 : py(clipDcf(_vmx));\n          const yBot = overlapOnly ? py(clipDcf(e.v.base)) + 6 : py(clipDcf(_vmn));")
one_done("          const usd = x => (x < 0 ? '−$' : '$') + Math.abs(x).toFixed(0);", "          const usd = x => x < 0 ? '0 이하' : '$' + x.toFixed(0);   // 카드 한정")
# 재고 없는 회사의 회전율·현금순환 문장(카드 한정, CRWD)
# 틀(NVDA)에 2026-10-05 '재고 없음' 가드가 들어갔다(META Infinity회) — 그 줄이면 옛 줄로 되돌린 뒤 아래 교체를 그대로 적용한다
_TPL_TURN = "  document.querySelectorAll('[data-act-turn]').forEach(el => { el.textContent = A.now[el.dataset.actTurn] > 0 ? (365 / A.now[el.dataset.actTurn]).toFixed(2) + '회' : (el.dataset.actTurn === 'dio' ? '재고 없음' : '해당 없음'); });   // 회전기간 0(재고 없음)이면 Infinity회가 찍혔다(META, 2026-10-05)"
if _TPL_TURN in h:
    h = h.replace(_TPL_TURN, "  document.querySelectorAll('[data-act-turn]').forEach(el => { el.textContent = (365 / A.now[el.dataset.actTurn]).toFixed(2) + '회'; });")
one("  document.querySelectorAll('[data-act-turn]').forEach(el => { el.textContent = (365 / A.now[el.dataset.actTurn]).toFixed(2) + '회'; });",
    "  document.querySelectorAll('[data-act-turn]').forEach(el => { const dd = A.now[el.dataset.actTurn]; el.textContent = dd > 0 ? (365 / dd).toFixed(2) + '회' : '해당 없음'; });   // 카드 한정")
h = h.replace("`재고를 사서 판매 대금을 회수하기까지 ${d1(A.now.op)}일이 걸리는데", "`${A.now.dio > 0 ? '재고를 사서 ' : ''}판매 대금을 회수하기까지 ${d1(A.now.op)}일이 걸리는데")
# 계산 어려움 메모 끝 구분점(카드 한정, CRWD)
h = h.replace("D.hard.map(k => (TXT[k] ? TXT[k]() : k).split(' — ')[0]).join(' · ') + ' · ' : '') + tv;", "D.hard.map(k => (TXT[k] ? TXT[k]() : k).split(' — ')[0]).join(' · ') + (tv ? ' · ' : '') : '') + tv;", 1)
# 이 카드에 없는 배수는 같은 자리에 '계산 불가'(카드 한정, CRWD)
_have = {m['metric'] for m in VAL['self']['metrics']}
if len(_have) < 5:
    one(f"  ['peer', 'self'].forEach(k => {{",
        f"""  const haveM = new Set({T}_VALUATION.self.metrics.map(m => m.metric));   // 없는 배수 칸(카드 한정)
  document.querySelectorAll('#valuation .val-item[data-metric]').forEach(item => {{
    if (haveM.has(item.dataset.metric)) return;
    const f = sel => item.querySelector(`[data-hist="${{sel}}"]`);
    if (f('cur')) f('cur').textContent = '—';
    if (f('badge')) {{ f('badge').className = 'hist-badge mid'; f('badge').textContent = '계산 불가'; }}
    if (f('note')) f('note').textContent = {json.dumps(getattr(C, 'MISSING_NOTE', '데이터 없음'), ensure_ascii=False)};
    if (f('fill')) {{ f('fill').className = 'val-fill hist-fill mid'; f('fill').style.width = '0%'; }}
    ['min', 'median', 'max'].forEach(k => {{ if (f(k)) f(k).textContent = '—'; }});
  }});
  ['peer', 'self'].forEach(k => {{""")

# 공통 문구(카드 한정): 요구 영업이익률 라벨 기간, 역산 문장 대시, 비영업 자산 표기, 차트의 시나리오 이름
h = h.replace("`현재가 요구 영업이익률 (현재 ${f1(d.marginNow)})`", "`현재가 요구 영업이익률 (최근 4분기 ${f1(d.marginNow)})`")
h = h.replace("`\\n성장만으로는 설명되지 않는다 — ` + (d.requiredGrowth != null", "`\\n성장만으로는 설명되지 않는다. ` + (d.requiredGrowth != null")
h = h.replace("` 성장만으로는 설명되지 않는다 — ` + (D.requiredGrowth != null", "` 성장만으로는 설명되지 않는다. ` + (D.requiredGrowth != null")
h = h.replace("(주당, 지분·장기투자)`", f"(주당, {C.NONOP_WHAT})`")
# 비영업 자산 줄: 부호 처리식 하나로(양수면 출력이 예전과 같고, 음수 기본값은 '−$59.75' — BA·INTC, 18cf363·Fable 2026-10-05)
h = h.replace('기본 시나리오 $${Math.abs(D.base) < 10 ? D.base.toFixed(2) : Math.round(D.base)} = 사업 가치 $${Math.round(D.base) - Math.round(n)} + 비영업 자산 $${Math.round(n)}', "기본 시나리오 ${(D.base < 0 ? '−$' : '$') + Math.abs(D.base).toFixed(2)} = 사업 가치 ${(D.base - n < 0 ? '−$' : '$') + Math.abs(D.base - n).toFixed(2)} + 비영업 자산 $${n.toFixed(2)}", 1)
h = h.replace("공시 기준 — 낮은 성장 ${usd(e.v.low)}`", "공시 기준 · 보수 ${usd(e.v.low)}`").replace("` · 기본 ${usd(e.v.base)} · 높은 성장 ${usd(e.v.high)}`", "` · 기본 ${usd(e.v.base)} · 낙관 ${usd(e.v.high)}`")
h = h.replace("' · 높은 성장은 화면 밖이라 잘라서 표시'", "' · 낙관은 화면 밖이라 잘라서 표시'").replace("'\\n⚠ 이 시점엔 높은 성장이 가장 낮다 — ", "'\\n⚠ 이 시점엔 낙관이 가장 낮다. ")
h = h.replace("' 낮은·기본·높은 세 가정의 범위.'", "' 보수·기본·낙관 세 가정의 범위.'")

# ── 5. 뉴스 ──
def item(dot, date, react, title, href, src):
    cls = f'tl-dot {dot}'.strip()
    rx_ = f'<span class="tl-reaction flat" data-react="{react}">0.0%</span>' if react else ''
    return (f'      <div class="tl-item">\n        <div class="{cls}"></div>\n        <div class="tl-date">{date}{rx_}</div>\n'
            f'        <div class="tl-title">{title}</div>\n        <a class="tl-source" href="{href}" target="_blank" rel="noopener">{src} →</a>\n      </div>')


items = [(d_, dt, rx, ti, (PR.get(hr) or LINKS.get(hr) or hr), src) for d_, dt, rx, ti, hr, src in C.NEWS]
# 자동 뉴스(news_auto.py, 2026-10-08): 손 뉴스보다 뒤에 나온 실적 발표 8-K — 날짜·제목·보도자료 링크만, 숫자는 분기 반영 때 사람이 쓴다.
# 카드 마지막 종가 날짜까지 접수된 것만(시점 규칙). 손 뉴스에 같은 발표(앞 1일~뒤 3일)가 있으면 넣지 않는다.
_auto_p = os.path.join(os.path.dirname(HERE), "news_auto.json")
_auto = [e for e in (json.load(open(_auto_p)).get(T, []) if os.path.exists(_auto_p) else []) if e.get("results")]
if _auto:
    import datetime as _dt
    import news_auto as _na
    _hand, _last = _na.hand_dates(C), max(days)
    _new = []
    for e in _auto:
        d = _dt.date.fromisoformat(e["date"])
        if e["filed"] > _last or (_hand and d <= max(_hand)) or any(d - _dt.timedelta(days=1) <= x <= d + _dt.timedelta(days=3) for x in _hand):
            continue
        # 주가 반응일: 미국 동부 16시 이후 접수면 다음 거래일 — 카드 일봉에 있는 첫날
        r0 = (d + _dt.timedelta(days=1)).isoformat() if e["after_close"] else e["date"]
        rx = min((x for x in days if x >= r0), default=None)
        # 날짜는 주가가 반응한 거래일로, 장 마감 뒤 접수면 괄호로 밝힌다 — PEP 8-K가 10/7 저녁 접수, 보도·반응은 10/8(Fable 2026-10-10)
        _shown = _dt.date.fromisoformat(rx) if rx else d
        _when = f'{_shown.year}년 {_shown.month}월 {_shown.day}일' + (f' (공시 접수 {d.month}/{d.day} 장 마감 뒤)' if e["after_close"] and rx and rx != e["date"] else '')
        _out = getattr(C, 'AUTO_OUTSIDE', None)   # 외국 발행사(ASML·TSM): 실적 6-K
        _body = ('실적 보도자료 공시(6-K) — 매출·이익 숫자는 분기 재무제표가 나오면 이 카드에 반영된다' if _out else
                 '실적 보도자료 공시(8-K 2.02항) — 매출·이익 숫자는 분기 보고서를 확인한 뒤 이 카드에 반영한다')
        if AUTO and 0 < (d - _dt.date.fromisoformat(C.CUR)).days <= 80 and C.CUR in rev:   # 자동 카드: 이번 분기 실적이면 SEC 숫자로
            _eps = _ac.json.load(open(os.path.join(os.path.dirname(os.path.dirname(HERE)), 'scripts', f'{T}_eps_history.json')))
            _e = {x['quarter_end']: x['quarter_eps'] for x in _eps}
            _rc = _ac.chg(rev[C.CUR], rev.get(C.YO))
            _sym, _ac.SYM = _ac.SYM, ('$' if _out else _ac.SYM)   # 외국 발행사: 여기 매출·이익은 PRE가 달러로 바꾼 값(증감률은 달러 기준)
            _body = (f'{C.QLABEL} 매출 {_ac.B(rev[C.CUR])}' + (f'({_rc})' if _rc else '') + (', 영업이익 ' if _out else ', 합성 영업이익(세전이익 기준) ' if str(C.CIK).zfill(10) in bmh.DERIVED_OPINC else ', 추정 영업이익(세전이익 + 이자비용) ' if getattr(C, 'OP_DISPLAY', None) else ', GAAP 영업이익 ') + _ac.B(op[C.CUR]))
            _ac.SYM = _sym
            _body += ((f', 희석 EPS {_ac.money(_e[C.CUR])}(1년 전 {_ac.money(_e[C.YO])})' if C.CUR in _e and C.YO in _e else '')
                      + (f' · {C.TENQ_NAME} 기준, 매출·이익은 분기 평균 환율로 달러 환산' if _out else ' · SEC 10-K 기준' if C.TENQ_NAME.endswith('10-K') else ' · SEC 10-Q 기준'))   # 실제 문서만(Fable)
        _new.append(('neutral', f'{_when} — 실적 발표', rx, _body, e["url"], f'{C.CO} 실적 보도자료 (SEC {"6-K" if _out else "8-K"})'))
    items = _new + items
    if _new:
        _end = max(e["date"] for e in _auto if e["filed"] <= _last)[:7].replace("-", ".")   # 반응일이 아직 없어도(마지막 날 장 마감 후) 발표 달로
        if _end and _end > C.NEWS_RANGE.split("~")[-1].strip():
            C.NEWS_RANGE = C.NEWS_RANGE.split("~")[0].strip() + " ~ " + _end
for it in items:
    assert it[2] is None or it[2] in days, it[2]
tl = '    <div class="timeline" id="newsTimeline">\n' + '\n'.join(item(*i) for i in items) + '\n    </div>'
sub(r'    <div class="timeline" id="newsTimeline">\n.*?\n    </div>\n    <div class="tl-pager"', tl + '\n    <div class="tl-pager"')
sub(r'<div class="section-title">시계열 주요 뉴스 \([^)]*\)</div>', f'<div class="section-title">시계열 주요 뉴스 ({C.NEWS_RANGE})</div>')
# 숫자 목록이 비면 목록 칸을 통째로 뺀다 — 자동 카드는 목록 없이 머리말·위험·다음 확인만(2026-10-10 사용자 결정)
SUMMARY = (f'<div class="verdict-summary-head">지배적 내러티브 · {F(C.SUMMARY[0])}<span class="tag">{C.SUMMARY[1]}</span></div>\n'
           + (('    <ol class="news-list">\n' + '\n'.join(f'      <li>{F(x)}</li>' for x in C.SUMMARY[2]) + '\n    </ol>\n') if C.SUMMARY[2] else '')
           + f'    <div class="verdict-summary-counter">⚠️ {F(C.SUMMARY[3])}</div>\n    <div class="verdict-summary-next">🔍 다음 확인 포인트 · {F(C.SUMMARY[4])}</div>')
sub(r'<div class="verdict-summary-head">지배적 내러티브.*?<div class="verdict-summary-next">.*?</div>', SUMMARY)
row = lambda k, head, tx: f'<div class="bb-row {k}"><span class="bb-icon">{"▲" if k == "bull" else "▼"}</span><span class="bb-head">{head}</span><span class="bb-text">{tx}</span></div>'
bull = [(a, F(x)) for a, x in C.BULL]; bear = [(a, F(x)) for a, x in C.BEAR]
m = re.search(r'(<div class="bb-title bb-bull">🐂 Bull 요인</div>\n)(.*?)(\n    </div>\n    <div class="bb-box">\n      <div class="bb-title bb-bear">🐻 Bear 요인</div>\n)(.*?)(\n    </div>\n  </div>)', h, re.S)
h = h[:m.start()] + m.group(1) + '\n'.join('      ' + row('bull', *b_) for b_ in bull) + m.group(3) + '\n'.join('      ' + row('bear', *b_) for b_ in bear) + m.group(5) + h[m.end():]
A_ = C.ANALYST
# 애널리스트 인원: 의견 인원 · 목표가 인원(통계 표본)을 나눠 적는다(D48, 2026-10-05) — 주석은 줄 밖에(같은 줄 뒤 문장이 있다)
h = h.replace("put('n', A.n);", "put('n', A.n + (A.nTargets != null && A.nTargets !== A.n ? `명 · 목표가 ${A.nTargets}` : ''));", 1)   # 틀(NVDA) 표시 줄
sub(rf"const {T}_ANALYST = \{{[^}}]*\}};", f"const {T}_ANALYST = {{ asOf: '{getattr(C, 'ANALYST_ASOF', '2026-10-01')}', source: 'StockAnalysis (의견 집계 · 개별 목표가)', rating: '{A_['rating']}', n: {A_['n']}, nTargets: {A_.get('nt', 'null')}, mean: {A_['mean']}, median: {A_['median']},\n  low: {A_['low']}, high: {A_['high']}, strongBuy: {A_['sb']}, buy: {A_['b']}, hold: {A_['h']}, sell: {A_['s']}, strongSell: {A_['ss']} }};")
assert A_['n'] == A_['sb'] + A_['b'] + A_['h'] + A_['s'] + A_['ss']
sub(r'<span class="op-val">11월 중순 <span class="op-sub">Q3 FY27 예상</span></span>', f'<span class="op-val">{C.NEXT_OP[0]} <span class="op-sub">{C.NEXT_OP[1]}</span></span>')
_vc = {'저평가': 'var(--green)', '적정~저평가': 'var(--green)', '적정': 'var(--gold)', '적정~고평가': 'var(--gold)', '고평가': 'var(--red)', '판정 보류': 'var(--gold)'}[VERDICT]
h = h.replace('data-verdict style="font-size:22px;color:var(--gold);">적정~저평가</span>', f'data-verdict style="font-size:22px;color:{_vc};">{VERDICT}</span>', 1)
one('<span class="vs-verdict" data-verdict>적정~저평가</span>', f'<span class="vs-verdict" data-verdict>{VERDICT}</span>')
if getattr(C, 'ACT_REASON', None):   # 활동성 미판정 사유(카드 한정)
    h = h.replace('"status": "N/A", "reason": "5년 비교 이력 부족"}', f'"status": "N/A", "reason": "{C.ACT_REASON}"}}', 1)
    h = h.replace('종합 진단: 판정하지 않음 — 5년 비교 이력 부족', f'종합 진단: 판정하지 않음 — {C.ACT_REASON}', 1)
# 상세 토글 색: 진단 요약 색을 따른다(사용자 요청 2026-10-01)
one("  .detail-toggle.collapsed .chevron { transform: rotate(-90deg); }\n",
    "  .detail-toggle.collapsed .chevron { transform: rotate(-90deg); }\n"
    "  .diag-summary + .detail-toggle .toggle-hint { background: rgba(46,204,113,0.12); border-color: rgba(46,204,113,0.35); }\n"
    "  .diag-summary + .detail-toggle:hover .toggle-hint { background: rgba(46,204,113,0.22); border-color: rgba(46,204,113,0.5); }\n"
    "  .diag-summary + .detail-toggle .toggle-hint-text, .diag-summary + .detail-toggle .chevron { color: var(--green); }\n"
    "  .diag-summary.watch + .detail-toggle .toggle-hint { background: rgba(240,192,64,0.12); border-color: rgba(240,192,64,0.35); }\n"
    "  .diag-summary.watch + .detail-toggle:hover .toggle-hint { background: rgba(240,192,64,0.22); border-color: rgba(240,192,64,0.5); }\n"
    "  .diag-summary.watch + .detail-toggle .toggle-hint-text, .diag-summary.watch + .detail-toggle .chevron { color: var(--gold); }\n"
    "  .diag-summary.alert + .detail-toggle .toggle-hint { background: rgba(231,76,60,0.12); border-color: rgba(231,76,60,0.35); }\n"
    "  .diag-summary.alert + .detail-toggle:hover .toggle-hint { background: rgba(231,76,60,0.22); border-color: rgba(231,76,60,0.5); }\n"
    "  .diag-summary.alert + .detail-toggle .toggle-hint-text, .diag-summary.alert + .detail-toggle .chevron { color: var(--red); }\n"
    "  .diag-summary.none + .detail-toggle .toggle-hint { background: var(--bg3); border-color: var(--border); }\n"
    "  .diag-summary.none + .detail-toggle .toggle-hint-text, .diag-summary.none + .detail-toggle .chevron { color: var(--text2); }\n")
# 성장·마진 모두 해 없음(요구 영업이익률 100%로도 불가) — CRWD에서 쓴 카드 한정 패치를 공통으로(MRVL Fable)
# 해가 있든 없든 margin 모드면 바꾼다 — 아래 문구는 화면에서 해 유무를 다시 가르므로 해가 있는 카드의 표시는 같다.
# 주가에 따라 해가 생겼다 없어졌다 하면 카드 설정(INTC)이 기대하는 문구가 사라져 재빌드가 멈췄다(2026-10-08 종가, Actions)
if DCF.get('reqMode') == 'margin':
    one("                           : mMode ? (d.requiredMargin != null ? f1(d.requiredMargin) : '—')",
        "                           : mMode ? (d.requiredMargin != null ? f1(d.requiredMargin) : '100%로도 불가')   // 해 없음(카드 한정)")
    one("    if (lb) lb.textContent = noSol ? '현재가 요구 성장 (마진 100%로도 불가)' : `현재가 요구 영업이익률 (최근 4분기 ${f1(d.marginNow)})`;",
        "    if (lb) lb.textContent = noSol ? '현재가 요구 성장 (마진 100%로도 불가)' : d.requiredMargin == null ? '현재가 요구 영업이익률' : `현재가 요구 영업이익률 (최근 4분기 ${f1(d.marginNow)})`;")
    one("          + ` 영업이익률이 ${d.requiredMargin != null ? f1(d.requiredMargin) : '(범위 밖)'}여야 한다(현재 ${f1(d.marginNow)}).`",
        "          + (d.requiredMargin != null ? ` 영업이익률이 ${f1(d.requiredMargin)}여야 한다(현재 ${f1(d.marginNow)}).` : ` 영업이익률을 100%로 올려도 모자란다(현재 ${f1(d.marginNow)}).`)")
    one("      + ` 영업이익률이 <b>${D.requiredMargin != null ? pc(D.requiredMargin) : '범위 밖'}</b>여야 한다(지금 ${pc(D.marginNow)}).`",
        "      + (D.requiredMargin != null ? ` 영업이익률이 <b>${pc(D.requiredMargin)}</b>여야 한다(지금 ${pc(D.marginNow)}).` : ` 영업이익률을 <b>100%</b>로 올려도 모자란다(지금 ${pc(D.marginNow)}).`)")
# 동종업 배수 개수(PER·EV/EBITDA가 빠진 카드)
_np = len(VAL['peer']['metrics'])
if _np < 5:
    _miss = [x for x in ('PER', 'PBR', 'PSR', 'PCR', 'EV/EBITDA') if x.lower().replace('/', '') not in {m['metric'] for m in VAL['peer']['metrics']}]
    h = h.replace('뒤집어 점수로 썼고 다섯 개를 평균했다.', f'뒤집어 점수로 썼고 {"·".join(_miss)}를 뺀 {_np}개를 평균했다.', 1)
# 배수 이력 배지: "최근 N년 이력"은 이력이 끊긴 경우(적자·자본 음수 구간 제외, STX PER·PBR)에 틀린다 → "유효 이력"(Fable, 2026-10-01)
h = h.replace("`최근 ${(m.days / 252).toFixed(1)}년 이력`", "`유효 이력 ${(m.days / 252).toFixed(1)}년(적자·결측 구간 제외)`")
# 분모 음수 배지: PBR의 분모는 자본이라 "적자"가 아니라 "자본 음수"(BKNG 흑자·자본 −$10.8B, Codex 2026-10-02)
h = h.replace("f('badge').textContent = neg ? '적자 · 0점'", "f('badge').textContent = neg ? (m.metric === 'pbr' ? '자본 음수 · 0점' : '적자 · 0점')")
_pbr_gap = '자본 음수·결측' if getattr(C, 'PBR_GAP_NEG_EQUITY', True) else '결측'   # 자본이 음수였던 적이 없는 종목(SEC 자본 확인 — APH·DHR·MRVL·T·WDC)은 PBR 공백이 결측뿐(Fable 2026-10-05)
h = h.replace("`유효 이력 ${(m.days / 252).toFixed(1)}년(적자·결측 구간 제외)`", "`유효 이력 ${(m.days / 252).toFixed(1)}년(${m.metric === 'pbr' ? '" + _pbr_gap + "' : '적자·결측'} 구간 제외)`")
# 활동성 — 분기 매입채무가 없는 카드(DPO·CCC null): ABBV 카드 한정 패치를 공통으로(PEP에서 null.toFixed로 스크립트 전체가 멈췄다, Codex·Fable 2026-10-01)
_ACT = re.search(rf'^const {T}_ACTIVITY = (\{{.*?\}});', h, re.M)
if AUTO and _ACT and not (json.loads(_ACT.group(1)).get('now') or {}):
    # 활동성을 계산하지 못한 카드(판정 보류·자료 끊김) — 접힌 세부 칸에 틀(NVDA)의 숫자가 남지 않게 사유 문장으로(GOOGL·MCD·UNH·CB, Fable)
    _why = json.loads(_ACT.group(1)).get('reason') or '계산할 수 없다'
    h = re.sub(r'    <div class="activity-grid">.*?<div class="tl-ccc-span"[^>]*></div>\n      </div>\n    </div>',
               lambda m_: f'    <div style="font-size:12px;color:var(--text2);line-height:1.7;">회전율·회전기간을 계산하지 않는다 — {_why}.</div>',
               h, count=1, flags=re.S)
if _ACT and (json.loads(_ACT.group(1)).get('now') or {}).get('dpo', 0) is None:
    one("  const d1 = v => v.toFixed(1);\n  const cmp = k => {", "  const d1 = v => v == null ? '—' : v.toFixed(1);   // 분기 매입채무 미공시면 dpo·ccc가 null\n  const cmp = k => {")
    one("document.querySelectorAll('[data-act-days]').forEach(el => { el.textContent = d1(A.now[el.dataset.actDays]) + '일'; });",
        "document.querySelectorAll('[data-act-days]').forEach(el => { const v = A.now[el.dataset.actDays]; el.textContent = v == null ? '해당 없음' : d1(v) + '일'; });")
    one("const k = el.dataset.actSub; el.textContent = LEAD[k](d1(A.now[k])) + ' · ' + cmp(k);",
        "const k = el.dataset.actSub;\n    // 분기 매입채무를 따로 공시하지 않는 회사는 지급기간을 계산하지 않는다.\n    el.textContent = A.now[k] == null ? '분기 매입채무를 따로 공시하지 않아 계산하지 않는다' : LEAD[k](d1(A.now[k])) + ' · ' + cmp(k);")
    one("const ex = $('actCccExplain'), cccDiff = A.now.ccc - A.prev.ccc;",
        "const ex = $('actCccExplain'), cccDiff = A.now.ccc - A.prev.ccc;\n  const noAp = A.now.dpo == null;")
    one("  if (ex) ex.innerHTML = lead\n",
        "  if (ex && noAp) {\n    const opDiff = A.now.op - A.prev.op;\n    ex.innerHTML = `재고를 사서 판매 대금을 회수하기까지 ${d1(A.now.op)}일이 걸린다(재고 ${d1(A.now.dio)}일 + 매출채권 ${d1(A.now.dso)}일). `\n      + `분기 매입채무를 따로 공시하지 않아 외상으로 버티는 기간과 현금창출주기는 계산하지 않았다. `\n      + (Math.abs(opDiff) < 0.05 ? '직전 분기와 같다.' : `직전 분기 ${d1(A.prev.op)}일보다 ${d1(Math.abs(opDiff))}일 ${opDiff > 0 ? '길어졌다' : '짧아졌다'}.`);\n  } else if (ex) ex.innerHTML = lead\n")
    one("    const span = Math.max(A.now.op, A.now.dpo);",
        "    const span = noAp ? A.now.op : Math.max(A.now.op, A.now.dpo);\n    if (noAp) bar.querySelectorAll('.tl-marker, .tl-marker-label, .tl-ccc-span').forEach(el => { el.style.display = 'none'; });")
    one("    bar.querySelectorAll('.tl-marker, .tl-marker-label').forEach(el => { el.style.left = pct(A.now.dpo); });",
        "    if (!noAp) bar.querySelectorAll('.tl-marker, .tl-marker-label').forEach(el => { el.style.left = pct(A.now.dpo); });")
    one("    ml.textContent = `매입채무 지급 ${d1(A.now.dpo)}일`;", "    if (!noAp) ml.textContent = `매입채무 지급 ${d1(A.now.dpo)}일`; else ml.style.display = 'none';   // 매입채무 미공시면 틀(NVDA)의 51.8일이 남았다(ABBV·ASML·KO·PEP·FCX, Codex 2026-10-17)")
    one("    cs.style.left = pct(Math.min(A.now.dpo, A.now.op)); cs.style.width = pct(Math.abs(A.now.ccc));",
        "    if (!noAp) { cs.style.left = pct(Math.min(A.now.dpo, A.now.op)); cs.style.width = pct(Math.abs(A.now.ccc)); }")
    one("    if (A.now.ccc < 0) {", "    if (!noAp && A.now.ccc < 0) {")
    one("    } else if (fl) { fl.remove(); cs.style.display = ''; }", "    } else if (fl) { fl.remove(); if (!noAp) cs.style.display = ''; }")
# DCF 추적 툴팁: "낙관이 가장 낮다"는 낙관이 보수·기본 모두보다 낮을 때만(QCOM 2024-11·2025-02는 기본이 최저, Codex 2026-10-01)
h = h.replace("+ (e.v.high < e.v.low ? '\\n⚠ 이 시점엔 낙관이 가장 낮다.", "+ (e.v.high < e.v.low && e.v.high < e.v.base ? '\\n⚠ 이 시점엔 낙관이 가장 낮다.")
# DCF 추적 툴팁: 낙관이 가장 낮은 이유를 "빨리 클수록 가치가 준다"(AVGO, ROIC < 할인율)로 단정하던 템플릿 문구를 중립으로 —
# QCOM은 ROIC 26%라 그 설명이 틀렸다(Fable, 2026-10-01). 투하자본 수익률이 할인율보다 낮을 때만 뒷부분을 붙인다.
_tt_old = '현재 영업이익률이 과거보다 낮아, 그 마진으로 빨리 클수록 재투자가 이익을 넘어 가치가 줄어든다.'
if _tt_old in h:
    _roic = (DCF.get('hardDetail') or {}).get('roic')
    h = h.replace(_tt_old, '현재 영업이익률이 과거보다 낮아, 그 마진을 이어 가는 낙관이 작게 나온다.' + (' 투하자본 수익률이 할인율보다 낮아 빨리 클수록 가치가 더 줄어든다.' if _roic is not None and _roic < 0.10 else ''))
# 요구 성장률 배수: 틀은 "3배를 넘는다"로 고정 — 틀 시절 카드(KO·ABBV·CAT·COST·JNJ·MRK·XOM)는 실제 배수를 적었다(cfg REQ_MULT_EXACT, 2026-10-05)
if getattr(C, 'REQ_MULT_EXACT', False):
    one("가 필요해 지난 5년의 3배를 넘는다.`", "가 필요해 지난 5년의 ${Math.round(d.requiredGrowth / d.growth5y)}배다.`")
    one("가 필요해 지난 5년 실제의 3배를 넘는다.`", "가 필요해 지난 5년 실제의 ${Math.round(D.requiredGrowth / D.growth5y)}배다.`")
# 요구 영업이익률의 성장 경로: build_dcf_block은 5년 성장이 영구성장률(2.5%)보다 낮으면 2.5%에서 시작한다 — "지난 5년 속도로 크다가"는 그때 틀리다.
# 문턱 0.0245 — 화면에 2.5%로 반올림되는 값(DE 2.49%)에 "연 2.5%(지난 5년 연 2.5%가 … 낮아)"가 나오지 않게(2026-10-13).
# 5년 성장이 0 이하면 "지난 5년의 N배"도 뜻이 없다(MO −2.2%·BX, Codex 2026-10-13). 그 경우만 문장이 바뀌고 나머지 카드는 그대로다.
for _v, _f in (("d", "f1"), ("D", "pc")):
    h = h.replace(f"지난 5년 속도(연 ${{{_f}({_v}.growth5y)}})로 크다가 식는 동안`",
                  f"` + ({_v}.growth5y < 0.0245 ? `연 2.5%(지난 5년 연 ${{{_f}({_v}.growth5y)}}가 영구성장률보다 낮아 하한)로 크는 동안` : `지난 5년 속도(연 ${{{_f}({_v}.growth5y)}})로 크다가 식는 동안`)")
for _v, _f, _tail in (("d", "f1", "가 필요해 지난 5년의 "), ("D", "pc", "가 필요해 지난 5년 실제의 ")):
    _m = re.search(re.escape(f"연 ${{{_f}({_v}.requiredGrowth)}}{_tail}") + r"([^`]*)`", h)
    if _m:
        h = h.replace(_m.group(0), f"연 ${{{_f}({_v}.requiredGrowth)}}` + ({_v}.growth5y <= 0 ? `가 필요하다(지난 5년 실제는 연 ${{{_f}({_v}.growth5y)}}로 줄었다).` : `{_tail}{_m.group(1)}`)", 1)
# 현금흐름 이력이 5년보다 짧은 종목(분사) — 역산 설명의 "지난 5년"을 실제 이력으로(2026-10-02, DHR Codex 2차).
# 위 성장 하한·감소 분기를 만든 **뒤**에 바꾼다 — 예전엔 먼저 바꿔 하한 분기 앵커가 사라져, 성장이 2.5% 아래인 종목도
# "지난 … 속도로 크다가"가 나오고 하한 문장의 "지난 5년"은 남았다(MMM Fable 2026-10-21). 이 설정을 쓰는 6장 중 화면이 바뀐 것은 DHR(분사 뒤 성장 −1.7%)뿐 — AMT·CEG·EMR·IBM·GEV 렌더 글자 불변.
if getattr(C, 'GROWTH_SPAN', None):
    for _o in ('지난 5년 속도', '필요해 지난 5년의 ', '필요해 지난 5년 실제의 '):
        assert h.count(_o) >= 1, _o
    for _o in ('지난 5년 속도', '(지난 5년 연 ', '필요해 지난 5년의 ', '필요해 지난 5년 실제의 ', '(지난 5년 실제는 연 '):
        h = h.replace(_o, _o.replace('지난 5년', C.GROWTH_SPAN))
# 현금흐름 칸 쏠림 메모(A0, 86af3f2)는 비금융 카드에만 — 근거 패널에 금융이 없다. GICS Financials면 뺀다(cfg NO_DCF_SKEW는 예전 표시, 남겨 둬도 같음)
_SECT = json.load(open('sectors.json')).get(T)   # GICS 섹터(v2/sectors.json)
if getattr(C, 'NO_DCF_SKEW', False) or 'Financ' in json.dumps(_SECT or ''):   # 금융 섹터는 섹터로 정한다(v2.1 B-3, 2026-10-05 — MA·V에 남아 있었다)
    sub(r'// 이 칸이 대부분 종목에서 "매우 비싸다"라는 사실을 툴팁으로 알린다\.[^\n]*\n// 금융 카드에는 넣지 않는다[^\n]*\nconst DCF_SKEW_NOTE = [^\n]*\n', '')
    one("      + (lv.ratio != null ? '\\n' + DCF_SKEW_NOTE : '')\n", '')
# 해 없음 카드 모델 범위 툴팁(v2.1 B-4, 2026-10-05) — 라벨 줄 뒤에, 해 없음일 때만 실행
_LB = "    if (lb) lb.textContent = noSol ? '현재가 요구 성장 (마진 100%로도 불가)' : d.requiredMargin == null ? '현재가 요구 영업이익률' : `현재가 요구 영업이익률 (최근 4분기 ${f1(d.marginNow)})`;"
if _LB in h and 'v2.1 B-4' not in h:
    h = h.replace(_LB, _LB + "\n    if (d.requiredMargin == null) {   // 해 없음: 모델 범위를 툴팁에(v2.1 B-4, 2026-10-05)\n"
        + f"      const _ps = {json.dumps((SM.get('PSR') or {}).get('current'))};   // 생성 때 PSR(이 줄 위에서 {T}_VALUATION을 부르면 선언 전 접근으로 스크립트가 멈춘다)\n"
        + "      req.title = '영업이익률을 100%로 올려도 이 모델(할인율 10%·영구성장 2.5%, 지난 성장 경로에서 식는 5년)로는 현재가에 닿지 않는다'\n"
        + "        + (_ps ? (_ps > 10 ? ` — 현재가는 매출의 ${_ps.toFixed(1)}배(PSR)로, 모델 상한(세후 이익률 100% ÷ (할인율 − 영구성장) ≈ 매출의 10배)을 넘는 성장·마진 기대가 들어 있다.` : ` — 현재가는 매출의 ${_ps.toFixed(1)}배(PSR)로 모델 상한(≈ 매출의 10배)보다 낮다. 해가 없는 것은 순부채·재투자 가정이 사업 가치를 깎기 때문이다.`) : '.');\n    }", 1)
if AUTO:   # 자동 카드의 종목별 패치는 표기 고침뿐이다 — 찾는 글이 없으면(데이터·분기에 따라 문구가 바뀌면) 건너뛰고 기록만, 카드를 멈추지 않는다(2026-10-10)
    _one_hard, _sub_hard = one, sub
    def one(o, n):
        if h.count(o) == 1:
            _one_hard(o, n)
        else:
            print(f'  POST 건너뜀(글 {h.count(o)}곳): {o[:60]!r}')
    def sub(pat, new, flags=re.S):
        if len(re.findall(pat, h, flags)) == 1:
            _sub_hard(pat, new, flags)
        else:
            print(f'  POST 건너뜀(패턴): {pat[:60]!r}')
try:
    for _code in getattr(C, 'POST', []):   # 종목별 추가 패치
        try:
            exec(_code, globals())
        except Exception as _e:   # 자동 카드: 표기 고침 덩어리의 어떤 오류든(MA requiredGrowth 없음 → pct(None)) 그 덩어리만 건너뛴다(Codex)
            if not AUTO:
                raise
            print(f'  POST 덩어리 건너뜀: {type(_e).__name__} {str(_e)[:80]}')
finally:
    if AUTO:
        one, sub = _one_hard, _sub_hard
# 현금흐름 0 이하 보정(cfg POST의 const _XR — O·유틸리티 등)을 쓴 카드: 헤더는 '해석 부적합'인데 카드 JS의 마진 모드 분기가 역산 문장을
# 다시 써서 본문·요약에 요구 영업이익률(KIM 98.3%)이 남았다 — 내재가치 0 이하일 때는 분기를 건너뛰고 요약 문장도 바꾼다(Codex·Fable 2026-11-21, 사용자 승인)
if 'const _XR' in h and DCF.get('base') is not None and DCF['base'] <= 0:
    h = h.replace("if (D.reqMode === 'margin') document.querySelectorAll('#dcf .reverse')", "if (D.reqMode === 'margin' && D.base > 0) document.querySelectorAll('#dcf .reverse')")
    h = re.sub(r'현재가를 정당화하려면 영업이익률이 [0-9.]+%까지 올라야 한다\([^)]*\)\. ?', '현금흐름 값이 0 이하라 현재가 요구 영업이익률은 해석할 수 없다. ', h)
    h = re.sub(r'현재가를 정당화하는 영업이익률은 [0-9.]+%로, 최근 4분기[^(]*\([^)]*\)\. ?', '현금흐름 값이 0 이하라 현재가 요구 영업이익률은 해석할 수 없다. ', h)
    h = re.sub(r'영업이익률을 100%로 올려도 이 모델로는 현재가에 닿지 않는다\([^)]*\)\. ?', '현금흐름 값이 0 이하라 현재가 요구 영업이익률은 해석할 수 없다. ', h)
    h = h.replace("if (lb) lb.textContent = noSol ? '현재가 요구 성장 (마진 100%로도 불가)'", "if (lb && d.base > 0) lb.textContent = noSol ? '현재가 요구 성장 (마진 100%로도 불가)'", 1)   # 헤더 라벨도 '해석 부적합'과 맞춘다(Codex REG r1)
    h = h.replace("    if (d.requiredMargin == null) {   // 해 없음: 모델 범위를 툴팁에", "    if (d.requiredMargin == null && d.base > 0) {   // 해 없음: 모델 범위를 툴팁에", 1)   # 값 툴팁도(Codex REG r2)
# 미완성 카드(cfg INCOMPLETE_SHORT, 2026-11-03 사용자 결정): 화면 JS가 현금흐름 칸에 다시 쓰는 '계산 불가'와 판정 말풍선의 '심판·합계'를
# '보류(미완성)'·참고 문구로(2026-11-07 사용자 승인 — POST 정적 치환은 JS가 덮어써 FISV·MLM·NSC·PTC·CHRW·SYY·KMB·AWK에 남았다)
if getattr(C, 'INCOMPLETE_SHORT', None):
    _IL = getattr(C, 'INCOMPLETE_LABEL', '미완성')   # 카드별 표시 이름(FOXA '평가 불가', 2026-11-19 사용자 결정) — 기본은 그대로
    for _a in ("box.textContent = '계산 불가'", "dv0.textContent = '계산 불가'", "pv.textContent = '계산 불가'"):
        h = h.replace(_a, _a.replace('계산 불가', '보류(' + _IL + ')'))
    h = h.replace("return { label: '계산 불가', cls: 'mid'", "return { label: '보류(" + _IL + ")', cls: 'mid'")
    h = re.sub(r"\+ `\\n심판 \$\{seated\.length\}/3 · 합계 \$\{sgn\(total\)\}`[^\n]*\n", "+ '\\\\n" + _IL + " 카드 — 두 점수는 참고값이라 합산하지 않는다'\n", h, count=1)
    h = h.replace("    + '\\n(+3 이상 저평가 · +1~+2 적정~저평가 · 0 적정 · −1~−2 적정~고평가 · −3 이하 고평가)'\n", "", 1)
    h = re.sub(r'(<div class="vs-pill[^"]*"[^>]*>)계산 불가(</div>)', r'\1보류(' + _IL + r')\2', h)
    h = h.replace('판정 표에는 넣지 않는다. 미완성 카드다. ', '판정 표에는 넣지 않는다. ')   # cfg 설명 첫 문장과 겹침
    h = h.replace('id="dcfPickValue">계산 불가<', 'id="dcfPickValue">보류(' + _IL + ')<')   # 정적 칸(cfg POST가 이 id를 빠뜨린 MLM·NSC)
    h = re.sub(r'(id="[a-z]+Dcf(?:Verdict|Box)">)계산 불가<', r'\1보류(' + _IL + r')<', h)
    # 2026-11-21 사용자 승인(Fable UDR r1): 미완성 카드의 참고 점수가 판정처럼 읽히지 않게 — 밴드 적중률·예상밴드(일회성이 섞인 EPS로 만든 PER 밴드)를 숨기고,
    # 자기 이력·동종업 말(싼 편·비싼 편)과 판정 말풍선의 표(+1·−1)를 '참고'로 둔다. 판정은 원래 보류라 바뀌지 않는다.
    h = h.replace("  // PER 해당 없음(A3): PER 구간 × EPS로 만든 밴드라", "  if (el) { el.textContent = '해당 없음'; el.style.color = 'var(--text3)'; if (label) { label.textContent = '밴드 적중률'; label.title = '" + _IL + " 카드라 PER 밴드 적중률을 쓰지 않는다(" + C.INCOMPLETE_SHORT.replace("'", "’") + ")'; } const _fb = document.getElementById('" + t + "FairBand'); if (_fb) { _fb.textContent = '해당 없음'; _fb.style.color = 'var(--text3)'; } return; }\n  // PER 해당 없음(A3): PER 구간 × EPS로 만든 밴드라", 1)
    h = re.sub(r'(id="[a-z]+ConfidenceLabel">)밴드 적중률 \([^)<]*\)', r'\1밴드 적중률', h, count=1)
    h = h.replace('data-ma="backtest" style="', 'data-ma="backtest" style="display:none;', 1)
    h = h.replace("val:  ['싼 편', '중간', '비싼 편'],", "val:  ['참고·싼 쪽', '참고·중간', '참고·비싼 쪽'],", 1)
    h = re.sub(r'(class="logic-verdict" id="[a-z]+(?:Self|Peer)Verdict">)(싼 편|중간|비싼 편)<', lambda m: m.group(1) + {'싼 편': '참고·싼 쪽', '중간': '참고·중간', '비싼 편': '참고·비싼 쪽'}[m.group(2)] + '<', h)
    # 2026-11-22(Fable VICI r1): 점수 옆 알약(싸다·중간 등)과 요약 문장 '자기 이력 X점(싸다)'도 참고로 — 위 승인과 같은 미완성 표시
    _ref = lambda w: '참고·' + {'매우 싸다': '싼 쪽', '싸다': '싼 쪽', '싼 편': '싼 쪽', '중간': '중간', '비싼 편': '비싼 쪽', '비싸다': '비싼 쪽', '매우 비싸다': '비싼 쪽'}.get(w, w)
    h = re.sub(r'(<div class="vs-pill" data-vs-pill="(?:self|peer)">)([^<·]+)<', lambda m: m.group(1) + _ref(m.group(2)) + '<', h)
    h = h.replace("const byScore = v => v >= 70 ? ['', '싸다'] : v >= 30 ? ['mid', '중간'] : ['high', '비싸다'];", "const byScore = v => v >= 70 ? ['mid', '참고·싼 쪽'] : v >= 30 ? ['mid', '참고·중간'] : ['mid', '참고·비싼 쪽'];", 1)
    h = re.sub(r'((?:자기 이력|동종업) [0-9.]+점)\((매우 싸다|싸다|싼 편|중간|비싼 편|비싸다|매우 비싸다)\)', lambda m: m.group(1) + '(' + _ref(m.group(2)) + ')', h)
    h = h.replace("+ (j[1] == null ? '기권' : sgn(j[1]))).join('\\n')", "+ (j[1] == null ? '기권' : '참고')).join('\\n')", 1)
    h = re.sub(r'((?:자기 이력|동종업) [0-9.]+ → )(?:[+−]?[0-9]+)(?=\s|&#10;|"|<|$)', r'\1참고', h)

# 숨긴 '추세 구조' 칸: 틀(NVDA)·옛 카드의 52주 저·고점 숫자가 정적 글자로 남지 않게 중립 문장으로(안건 E7·D55, 2026-10-05) — POST의 옛 문장 복원보다 뒤에
h = re.sub(r'(<div class="card" hidden>\n    <div class="card-title">추세 구조</div>\n    <div style="font-size:12\.5px;color:var\(--text2\);line-height:1\.7;">)(.*?)(\n    </div>\n  </div>)',
           lambda m: m.group(1) + '\n      기술적 분석(추세 상태)은 이 사이트의 판단(내재가치 대비)에서 뺐다. 이 칸은 화면에 보이지 않는다.' + m.group(3), h, count=1, flags=re.S)
# 성장 모드 역산 문장: 위에서 .reverse를 '—'로 비우는데 카드 JS는 마진 모드일 때만 문장을 다시 쓴다 — 성장 모드 카드는 '—'만 남았다
# (ACN·APH·BKNG 등, 틀 통일 변환에서 발견, 2026-10-05). cfg REVERSE가 있으면 그 문장, 없으면 틀 시절 카드의 표준 문장(칸은 JS가 갱신).
if '<div class="reverse">—</div>' in h and DCF.get('reqMode') == 'growth' and DCF.get('requiredGrowth') is not None:
    _rev = F(C.REVERSE) if getattr(C, 'REVERSE', None) else (f'지금 가격(<span data-dcf-price>${px:.2f}</span>)이 정당하려면 5년간 매출이 매년 <b data-dcf-req>{pct(DCF["requiredGrowth"])}</b>씩 커야 한다. '
        + f'기본 시나리오(<span data-dcf-basev>${(f'{DCF["base"]:.2f}' if abs(DCF["base"]) < 10 else f'{DCF["base"]:.0f}')}</span>)를 같은 방식으로 환산하면 연 <span data-dcf-baseeq>{pct(DCF["baseEquivGrowth"])}</span>다.')
    one('<div class="reverse">—</div>', '<div class="reverse">' + _rev + '</div>')
if RIM:   # 현금흐름 칸 라벨·탭·헤더를 RIM으로(newcards/rim_card.py — 문턱 대조 포함)
    import rim_card as _rc
    h = _rc.apply(h, T, DCF, px)
if getattr(C, 'AUTO_OUTSIDE', None):   # 외국 발행사: 원문 링크는 모두 6-K다
    h = h.replace(' (SEC) →</a>', f" ({C.AUTO_OUTSIDE.get('link_tag', 'SEC 6-K')}) →</a>")   # SKHY는 한국 정기보고서 원문
open(p, 'w', encoding='utf-8').write(h)
if _refresh:
    _cp = os.path.join(HERE, 'cfg', f'cfg_{t}.py'); _cs = open(_cp, encoding='utf-8').read()
    _cs, _k = re.subn(r'^VOTES, VERDICT = .*$', f'VOTES, VERDICT = {VOTES}, {VERDICT!r}', _cs, count=1, flags=re.M)
    assert _k == 1, 'cfg에 VOTES, VERDICT 한 줄이 없다'
    open(_cp, 'w', encoding='utf-8').write(_cs)
    with open(os.path.join(HERE, 'refresh_changes.jsonl'), 'a', encoding='utf-8') as _f:
        _f.write(json.dumps(_refresh, ensure_ascii=False) + '\n')
print('ok', T, VERDICT, VOTES, 'self', selfsc, 'peer', peersc, 'ratio', round(ratio, 2) if ratio else None, 'YoY', vec(cur), yd, 'QoQ', qd, 'opm', opm, 'ch', round(ch, 1))
print('peers', {k: v for k, v in peers.items()}, 'miss', miss)
