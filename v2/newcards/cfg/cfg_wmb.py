BUILD = {'overlay': True}   # SEC 요약 자료(companyfacts)에 Q3 2026 10-Q가 6주 넘게 실리지 않아 원문 인라인 XBRL로 보충(2026-12-21 사용자 결정)
# WMB(윌리엄스) v2 카드 설정 — 자동 카드(AUTO). 회계연도 12월 31일. 카드 순위 131(시총 129위). 천연가스 수송관(Transco)·집하·처리, 가스·NGL 마케팅, 전력 사업(Power Innovation).
# 출처: SEC XBRL, Q2 2026 10-Q(2026-08-03, Williams·Transco·NWP 결합 공시), 실적 보도자료(Q3 2025~Q2 2026, 8-K 2.02항), 8-K(전력 사업 투자 2025-10-01,
# 이사회 의장 사임 2026-03-26, Blackstone 합작 2026-07-13), StockAnalysis.
# 엔진 입력(2026-10-19): 매출은 손익계산서 Total revenues(Revenues)만 — 계약 매출 태그는 대리·트레이딩 순액 조정 전이라 크다(EXCLUDE_TAGS). 차입금 $30,793M
# (기업어음 $475 + 1년 안 $2,197 + 장기 $28,121) = 원문(DEBT_TOTAL_TAG). 현금 $203M = 원문(합계 태그, EV_TAGS_BY_CIK). 리스는 연간 운용리스 합계($183M, 2025-12).
# 비지배지분 $2,178M·우선주 $35M은 엔진 기본. 장기투자 $4,515M(대부분 지분법 — 이익은 영업이익 아래)은 비영업 자산(nonop_extra.json, KO·MO 규칙).
# 4분기 EPS: 2022·2023·2024는 보도자료 값(Q4_EPS_OVERRIDE). 최근 4분기 잉여현금흐름은 음수(영업현금 $5,994M − 설비투자 $6,102M) — PCR "적자"는 맞다.
# 2026년 7월 Blackstone 합작(전력 사업 지분 49%를 비지배지분으로)은 Q3 10-Q부터 반영된다.
CIK = '0000107263'
# 씨앗값 — quarter_auto가 매번 다시 정한다
CUR, YO, QO = '2026-06-30', '2025-06-30', '2026-03-31'
QLABEL, YL, QQL = 'Q2 2026', 'Q2 2025', 'Q1 2026'
L8 = ['Q3 2024', 'Q4 2024', 'Q1 2025', 'Q2 2025', 'Q3 2025', 'Q4 2025', 'Q1 2026', 'Q2 2026']
FY_ENDS, FY_LABEL = ('2025-12-31', '2024-12-31'), 'FY2025'
VOTES, VERDICT = (-1, -1, -2), '고평가'
CO = 'Williams'
S_ = 'https://www.sec.gov/Archives/edgar/data/107263/'
SEC = S_
TENQ = S_ + '000010726326000026/wmb-20260630.htm'; TENQ_NAME = 'Q2 2026 10-Q'
PR = {'q2': S_ + '000010726326000024/wmb_20260630xer.htm', 'q1': S_ + '000010726326000015/wmb_20260331xer.htm', 'q4': S_ + '000010726326000003/wmb_20251231xer.htm',
      'q3': S_ + '000010726325000143/wmb_20250930xer.htm'}
LINKS = {'jv': S_ + '000119312526301533/d152507dex991.htm', 'chair': S_ + '000010726326000008/wmb-20260326.htm',
         'power': S_ + '000010726325000138/wmb-20251001.htm', 'notes_sep': S_ + '000119312526387359/d113424d8k.htm',
         'notes_jan': S_ + '000119312526007085/d56301d8k.htm',
         'resale': S_ + '000119312526381916/d103778d424b2.htm'}
FAIRBAND_TITLE = 'id="wmbFairBand" title="최근 1년 PER 25~75% 구간({FB[\'per_p25\']:.1f}~{FB[\'per_p75\']:.1f}배) × 최근 4분기 희석 EPS ${eps_ttm}(10달러 단위 반올림). PER만으로 낸 범위라 판정과 따로 읽는다."'
HEADER_REQ_LABEL = '<span class="meta-label">현재가 요구 성장 (5년 · 실제 5년 연 {pct(HIST[\'growth_5y\'])})</span>'
Y2 = (10, 60)
ACT_REASON = '매출원가 합계·매출채권 표준 태그가 없음(가스관 — 상품 원가·운영비를 따로 공시)'
NONOP_WHAT = '투자자산(대부분 지분법)'
# 고정 문장(숫자 없음 — 분기마다 고치지 않는다).
# Codex·Fable 필수(2026-10-19): 기본 시나리오는 재투자 비율을 고정하지 않는다(최근 매출/자본 → 평균, build_dcf.s2c_path_for). 값이 작은 원인은
# 자본수익률 < 할인율(성장이 가치를 깎음)과 사업 EV의 대부분을 차지하는 차입금이다.
MODEL_NOTE = ('수송관·전력 설비 투자가 감가상각보다 훨씬 커 최근 잉여현금흐름이 음수다. 이 모델이 추정한 자본수익률이 할인율 근처나 그 아래라 '
              '추가 성장이 가치를 늘리지 못하거나 낮출 수 있고, 사업 가치의 대부분이 차입금으로 빠져 주당 값이 작게 나온다 — 규제 요금·장기 계약 자산에도 같은 할인율을 쓰고, '
              '공사 중인 사업의 준공 뒤 계약 현금흐름은 따로 넣지 않는다.')
PH = ['KMI', 'OKE', 'TRGP', 'XOM', 'CVX', 'COP']
PEER_FILE = 'peer_universe/energy.json'
CHART_CAP, SELF_CAP, CHART_NOTE = {}, {}, {}
CHART_TITLES = {'per': '가스관·석유 6곳 PER 비교 (점수는 S&P500 에너지 기준)', 'pbr': '가스관·석유 PBR 비교', 'psr': '가스관·석유 PSR 비교',
                'pcr': '가스관·석유 PCR(FCF) 비교', 'evebitda': '가스관·석유 EV/EBITDA 비교'}
PEER_NAME_TITLE = 'S&P500 에너지 종목들보다 배수가 얼마나 낮은가. 높을수록 싸다.'
PEER_COMMENT = 'S&P500 에너지 대비 배수 순위 (v2/peer_universe/energy.json)'
PEER_TIP = ('S&P500 에너지(WMB 제외)와 배수 순위를 매긴 값이다.',
            '석유 생산·정유·서비스·가스관 회사가 섞여 있다. 차트에는 가스관 3곳과 석유 대기업 3곳만 보인다.')
# 매출(Q2 2026 10-Q 주석 10 부문 표 — 부문 간 매출 포함) — 수송·전력·걸프 1,385 + 북동부 집하·처리 547 + 서부 724 + 가스·NGL 마케팅 638 + 기타 151(주석 4)
# = 3,445, 부문 간 상계 −392 → 연결 3,053. 1년 전 1,312/541/676/389/190, 상계 −327 → 2,781.
SEG = [('수송·전력·걸프(Transco 등)', 1385, '#0b3c7d'), ('북동부 집하·처리', 547, '#2e7fc2'), ('서부 집하·처리', 724, '#7fb2e0'),
       ('가스·NGL 마케팅', 638, '#e0a030'), ('기타(상류 등)', 151, '#6b7280')]
SEG_ADJ = -392
SEG_TITLE = '매출 구성 — 사업 부문별(부문 간 매출 포함)'
# 손 뉴스: 최신 실적(Q2 2026, 8/3)도 손으로 쓴다 — 같은 보도자료의 Momentum Midstream 인수(최대 $5.5B)를 넣으려면 자동 항목(같은 날 손 항목이 있으면 빠진다)
# 대신 한 항목으로 합쳐야 한다(Codex 필수 2026-10-19). Q3 실적부터는 다시 자동 항목이 붙는다(손 항목보다 뒤). 가이던스·조정 EPS는 쓰지 않는다.
# 반응일(SEC acceptanceDateTime UTC → 동부): Q2 실적 8-K 8/3 20:18 → 8/4, Q1 5/4 20:18 → 5/5, Q4 2/10 13:08(장 전) → 2/10, Q3 11/3 21:22 → 11/4,
# Blackstone 합작 8-K 7/13 13:20(장 전) → 7/13, 의장 사임 8-K 3/26 20:15 → 3/27, 전력 사업 8-K 10/1 20:15 → 10/2.
# 재매각 등록 8-K 9/3 20:21 → 9/4(424B2: 주식은 Momentum 인수 대가 — 인수는 그 전에 완료, Codex r2 필수). 선순위채 8-K 9/10 13:00 → 9/10(가격 결정 9/8), 1/8 14:09 → 1/8(가격 결정 1/5) — 날짜는 SEC 접수 기준.
# 넣지 않은 8-K: 자회사 채권·신용 계약(Transco 11/20, NWP 12/1), 공동 신용한도 갱신(5/20 — Williams·Transco·NWP 차주), 주총(5/4), 이사 선임(7/1)·퇴임 예정(8/21),
# 선순위채 종결 8-K(9/10 저녁 — 같은 발행).
NEWS_RANGE = '2025.10 ~ 2026.09'
NEWS = [
    ('neutral', '2026년 9월 10일 — 선순위채 $2.75B 발행', '2026-09-10',
     '9월 8일 가격 결정 · 2029년 만기 $500M(연 5.000%) · 2033년 $1.0B(5.600%) · 2036년 $750M(5.800%) · 2056년 $500M(6.400%)', 'notes_sep', 'Williams 공시 (SEC 8-K)'),
    ('neutral', '2026년 9월 3일 장 마감 뒤 — Momentum 인수 대가 주식 재매각 등록', '2026-09-04',
     'Momentum Midstream(M6) 인수 대가로 발행한 Williams 주식 최대 26,874,496주의 재매각 등록(즉시 전량 매각을 뜻하지 않는다) · 인수 완료 뒤 판매자가 지분 보유자에게 분배한 주식, 회사로 들어오는 돈은 없다 · 인수 계약 7월 17일(투자설명서)', 'resale', 'Williams 투자설명서 (SEC 424B2)'),
    ('green', '2026년 8월 3일 장 마감 뒤 — Q2 2026 실적 · Momentum Midstream 인수 계약', '2026-08-04',
     '매출 $3.05B(+10%) · 희석 EPS $0.68(1년 전 $0.45) · 같은 보도자료에 Haynesville 집하·수송관 회사 Momentum Midstream 인수 계약 — 총대가 최대 $5.5B(현금·부채 인수 약 $3.5B + Williams 주식 약 $2B), 연내 완료 예정(10-Q)', 'q2', 'Williams 실적 보도자료 (SEC 8-K)'),
    ('neutral', '2026년 7월 13일 — 전력 사업 합작: Blackstone 등 $5.34B', '2026-07-13',
     'Blackstone이 Apollo·KKR과 함께 발표된 전력 사업 5곳(Socrates 등) 지분 49%를 받고 $5.34B 투자 약정(예상 성장 투자의 49%인 $4.4B + 추가 대가 약 $0.9B) · Williams 51%·운영권 유지, 비지배지분으로 연결', 'jv', 'Williams 보도자료 (SEC 8-K)'),
    ('green', '2026년 5월 4일 장 마감 뒤 — Q1 2026 실적', '2026-05-05',
     '매출 $3.03B(−1%) · 희석 EPS $0.70(1년 전 $0.56) · South Mansfield 상류 지분 매각 이익 $182M 포함(10-Q)', 'q1', 'Williams 실적 보도자료 (SEC 8-K)'),
    ('neutral', '2026년 3월 26일 장 마감 뒤 — 이사회 의장 Armstrong 사임', '2026-03-27',
     'Alan Armstrong 이사회 의장이 미국 상원의원(오클라호마) 임명으로 3월 23일 사임 · Stephen Bergstrom 선임 사외이사가 의장', 'chair', 'Williams 공시 (SEC 8-K)'),
    ('green', '2026년 2월 10일 — Q4 2025 실적', '2026-02-10',
     '매출 $3.20B(+17%) · 희석 EPS $0.60(1년 전 $0.40) · 2025년 매출 $11.95B·EPS $2.14 · 2026년 배당 5% 인상(연 $2.10)', 'q4', 'Williams 실적 보도자료 (SEC 8-K)'),
    ('neutral', '2026년 1월 8일 — 선순위채 $2.75B 발행', '2026-01-08',
     '1월 5일 가격 결정 · 2033년 만기 $500M(연 5.650%) · 2036년 $1.25B(5.150%) · 2056년 $1.0B(5.950%)', 'notes_jan', 'Williams 공시 (SEC 8-K)'),
    ('neutral', '2025년 11월 3일 장 마감 뒤 — Q3 2025 실적', '2025-11-04',
     '매출 $2.92B(+10%) · 희석 EPS $0.53(1년 전 $0.58)', 'q3', 'Williams 실적 보도자료 (SEC 8-K)'),
    ('neutral', '2025년 10월 1일 장 마감 뒤 — 전력 사업 2곳 $3.1B 추가', '2025-10-02',
     '전력망이 부족한 지역의 전력 공급 사업 2곳에 약 $3.1B 투자 · 주로 고정가인 10년 전력 구매 계약 · 전력 사업 약정 투자 약 $5B · 2025년 성장 투자 $875M 상향', 'power', 'Williams 공시 (SEC 8-K)'),
]
# fetch_analyst.py가 채운다(한 줄 dict, 줄 뒤 주석 금지)
ANALYST = {'rating': 'Strong Buy', 'n': 25, 'nt': 22, 'mean': 88, 'median': 87, 'low': 82, 'high': 104, 'sb': 17, 'b': 6, 'h': 2, 's': 0, 'ss': 0}
ANALYST_ASOF = '2026-12-19'


# ── 자동 카드 — 부문 지도는 seg_map_propose.py 1판(보고 부문 축 4개)에 기타 부문을 더하고 연결 항목 축을 free_axes로(부문은 OperatingSegments, 기타는 CorporateNonSegment가 붙는다).
# 원문 대조: Q2 2026 1,385/547/724/638/151(상계 −392 → 3,053), 1년 전 1,312/541/676/389/190(−327 → 2,781), Q1 2026·Q4 2025도 같은 지도로 값이 나옴(2026-10-19) ──
AUTO = True
SEG_MAP = {
 "concepts": [
  "us-gaap:Revenues"
 ],
 "axis": "us-gaap:StatementBusinessSegmentsAxis",
 "extra": {},
 "free_axes": [
  "srt:ConsolidationItemsAxis"
 ],
 "members": {
  "wmb:TransmissionPowerGulfMember": [
   "수송·전력·걸프(Transco 등)",
   "#0b3c7d"
  ],
  "wmb:NortheastGPMember": [
   "북동부 집하·처리",
   "#2e7fc2"
  ],
  "wmb:WestMember": [
   "서부 집하·처리",
   "#7fb2e0"
  ],
  "wmb:GasNGLMarketingServicesMember": [
   "가스·NGL 마케팅",
   "#e0a030"
  ],
  "us-gaap:AllOtherSegmentsMember": [
   "기타(상류 등)",
   "#6b7280"
  ]
 },
 "ignore": [
  "us-gaap:ReportableSegmentAggregationBeforeOtherOperatingSegmentMember"
 ]
}
