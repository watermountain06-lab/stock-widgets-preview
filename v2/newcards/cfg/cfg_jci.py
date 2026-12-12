CIK = '0000833444'
BUILD = {'bt_start': '2025-11-14',   # RLC 매각 뒤 숫자만(자기 이력 창 HISTORY_START와 같은 날)
         'company_tags': [('jci:NetFinancingCharges', 'NetFinancingChargesJci')],   # 영업이익 합성용 순금융비용(build_multiple_history.DERIVED_OPINC) — us-gaap InterestExpense는 2023 3분기~FY2024가 비어 있다
         'eps_tag': 'IncomeLossFromContinuingOperationsPerDilutedShare,EarningsPerShareDiluted'}   # 계속사업 태그가 없는 원공시(FY2023 분기·FY2024 1~3분기 — 중단사업 없던 때)는 희석 EPS로. 주거·경상업 공조(2025-07 매각) 등 중단사업이 커서 총 EPS와 다르다(FY2025 총 5.03 대 계속사업 2.63)
# JCI(존슨 컨트롤즈) v2 카드 설정 — 자동 카드(AUTO). 회계연도 9월 30일(FY2026 = 2025-10-01~2026-09-30). 건물 공조·소방·보안·제어 설비와 서비스, 지역 부문 3개(미주·EMEA·APAC).
# 출처: SEC XBRL, FY2026 10-K(2026-11-12 접수 → 첫 세션 11-12 장중 접수라 11-13, 첫 빌드 12-10 종가, push 때 12-18 종가로 다시 빌드 — 홈 가격 세션과 같은 날), 실적 보도자료(8-K 2.02항 — 모두 장 전 → 그날).
# 넣지 않은 8-K: 임원·이사 변동(2025-09·2026-05·06·09·12), 주총(2026-03).
# 사업 매각(중단사업 재작성) — README GE 방식: RESTATED_LATEST, 계속사업 EPS(없는 원공시 분기는 희석 EPS), 자기 이력 창 HISTORY_START·백테스트 bt_start = RLC 매각(2025-07-31) 뒤
#   첫 재무상태표 공시(FY2025 10-K, 2025-11-14), DCF 이력 HISTORY_WINDOW = 2024-09-30 합부터. 순이익은 계속사업 귀속(NI_TAGS).
SELF_SPAN = '주거·경상업 공조 매각 뒤 2025-11부터'
GROWTH_SPAN = '계속사업 재작성 이력(2024-09 이후)'
NI_TAGS = ['IncomeLossFromContinuingOperations', 'NetIncomeLoss']   # 분기 순이익: 계속사업 JCI 귀속(FY2024 분기부터 재작성), FY2023 분기는 중단사업이 없어 순이익
CUR, YO, QO = '2026-09-30', '2025-09-30', '2026-06-30'
QLABEL, YL, QQL = 'Q4 FY26', 'Q4 FY25', 'Q3 FY26'
L8 = ['Q1 FY25', 'Q2 FY25', 'Q3 FY25', 'Q4 FY25', 'Q1 FY26', 'Q2 FY26', 'Q3 FY26', 'Q4 FY26']
FY_ENDS, FY_LABEL = ('2026-09-30', '2025-09-30'), 'FY2026'
VOTES, VERDICT = (1, 0, -2), '적정~고평가'
CO = 'Johnson Controls'
S_ = 'https://www.sec.gov/Archives/edgar/data/833444/'
SEC = S_
TENQ = S_ + '000083344426000108/jci-20260930.htm'; TENQ_NAME = 'FY2026 10-K'
PR = {'q4': S_ + '000083344426000101/q4exh991xq4fy26earningsrel.htm', 'q3': S_ + '000083344426000083/q3ex991xq3fy26earningsrele.htm',
      'q2': S_ + '000083344426000047/q2ex991xq2fy26earningsrele.htm', 'q1': S_ + '000083344426000014/q1ex991xq1fy26earningsrele.htm',
      'q4p': S_ + '000083344425000084/q4exh991xq4fy25earningsrel.htm'}
LINKS = {}
FAIRBAND_TITLE = 'id="jciFairBand" title="최근 1년 PER 25~75% 구간({FB[\'per_p25\']:.1f}~{FB[\'per_p75\']:.1f}배) × 최근 4분기 희석 EPS(계속사업) ${eps_ttm}(5달러 단위 반올림). 그 1년의 대부분은 최근 4분기 EPS에 FY2025 구조조정·손상 비용이 남아 PER이 높던 때라, 지금 EPS를 곱한 이 범위는 현재가보다 훨씬 위에 있다. PER만으로 낸 범위라 판정과 따로 읽는다."'
HEADER_REQ_LABEL = '<span class="meta-label">현재가 요구 성장</span>'
Y2 = (0, 30)
ACT_REASON = ''
NONOP_WHAT = '투자'
MODEL_NOTE = ('손익계산서에 영업이익 줄이 없어 영업이익은 세전이익에 순금융비용(이자비용·기타 금융비용·이자수익·금융 관련 환차손익)을 더해 합성했다 — FY2026은 3,426 + 279 = $3,705M이고, 지분법 이익(FY2026 $11M)은 이 안에 남는다. '
              '2025년 7월 주거·경상업 공조(R&LC HVAC) 사업을 Bosch에 매각했고, 회사는 이 사업을 2024년에 중단사업으로 분류했다(네 분기가 모두 계속사업 기준으로 공시된 해는 FY2024부터다) — 판정에 쓰는 숫자는 계속사업 기준이고, 자기 이력 비교는 매각 뒤 첫 연간 보고서(2025-11-14)부터, 현금흐름 모델의 과거 성장률·이익률은 네 분기가 모두 계속사업인 2024년 9월 말 최근 4분기 합부터 쓴다. 분기 표·과거 배수 이력의 FY2023 이전 값은 매각 사업이 들어 있는 원래 공시다. '
              '자기 이력 창에서 PER이 높았던 것은 주가보다 이익 쪽 이유가 크다 — 희석 EPS(계속사업)가 FY2025 $2.63에서 FY2026 $4.72로 올랐고, FY2025에는 구조조정·손상 $546M과 ERP 자산 가속 상각 $102M이 들었다. 그래서 같은 창 안에서 지금 PER이 최저권이고(판정의 자기 이력 +1에도 이 이익 회복이 섞여 있다 — 다만 이익을 쓰지 않는 PBR·PSR도 그 창의 낮은 쪽이라 주가 자체도 창 안에서 낮은 편이다), 최근 1년 PER 구간에 지금 EPS를 곱한 배수 기준 적정주가도 현재가보다 훨씬 높게 나온다. '
              'FY2026 회사 조정표에서 비용 쪽 일회성은 세전 $676M(구조조정·손상 $311M, 전환 비용 $292M, 거래·분리 비용 $73M — 세전 금액으로도 GAAP 순이익 $2,880M의 약 23%), 이익 쪽은 AFFF 보험 회수 $149M·시가평가 $73M·사업 매각 이익 $70M·세금 일회성 $79M이다. 서로 상쇄되고 조정 항목의 세금 효과(−$32M)까지 반영하면 세후 순액은 676 − 292 − 79 − 32 = $273M으로, 조정 순이익 $3,153M은 GAAP보다 약 9.5% 많다(사이트의 일회성 기준 30% 아래라 정식 판정). '
              '현금흐름 내재가치는 GAAP 합성 영업이익률과 할인율 10%로 계산하고 수주 잔고를 따로 반영하지 않는다 — 회사가 밝힌 9월 말 수주 잔고는 $23.0B(인수·매각·환율 제외 1년 전보다 43% 증가)다. '
              '9월 말 차입금은 $9.28B(단기 $678M, 1년 안 만기 장기 $1,066M, 장기 $7,533M), 현금은 $618M이다. FY2026에 자사주 매입 $1.5B·배당 $976M을 썼고, 9월 말 남은 매입 한도는 약 $3.2B(2025년 6월 승인)다.')
PH = ['TT', 'CARR', 'LII', 'ETN', 'EMR', 'HON']
PEER_FILE = 'peer_universe/industrials.json'
CHART_CAP, SELF_CAP, CHART_NOTE = {}, {}, {}
CHART_TITLES = {'per': '공조·전기 설비 6곳 PER 비교 (점수는 S&P500 산업재 기준)', 'pbr': '공조·전기 설비 PBR 비교', 'psr': '공조·전기 설비 PSR 비교',
                'pcr': '공조·전기 설비 PCR(FCF) 비교', 'evebitda': '공조·전기 설비 EV/EBITDA 비교'}
PEER_NAME_TITLE = 'S&P500 산업재 종목들보다 배수가 얼마나 낮은가. 높을수록 싸다.'
PEER_COMMENT = 'S&P500 산업재 대비 배수 순위 (v2/peer_universe/industrials.json)'
PEER_TIP = ('S&P500 산업재(JCI 제외)와 배수 순위를 매긴 값이다.',
            '기계·항공·운송·건설·업무 서비스 회사가 섞여 있다. 차트에는 공조·전기 설비 6곳만 보인다.')
# 부문(Q4 FY26 보도자료) — 미주 4,930 + EMEA 1,312 + APAC 871 = 7,113(연결 매출).
SEG = [('미주', 4930.0, '#0071ce'), ('유럽·중동·아프리카', 1312.0, '#5aa7e6'), ('아시아·태평양', 871.0, '#9cc9f0')]
SEG_ADJ = 0
SEG_TITLE = '매출 구성 — 지역 부문별'
NEWS_RANGE = '2025.11 ~ 2026.10'
# 손 뉴스: 최신 Q4 FY26 실적(10/27)은 news_auto가 SEC 숫자로 붙인다. EPS는 GAAP 희석(계속사업) — 조정 EPS·가이던스는 쓰지 않는다.
# 반응일: 실적 8-K는 모두 장 전(10:5xZ·11:57Z·12:02Z) → 그날.
NEWS = [
    ('green', '2026년 7월 29일 — Q3 FY26 실적', '2026-07-29',
     '매출 $6.61B(+9%) · 희석 EPS(계속사업) $1.23(1년 전 $0.94) · 수주 잔고 $21.0B', 'q3', 'Johnson Controls 실적 보도자료 (SEC 8-K)'),
    ('green', '2026년 5월 6일 — Q2 FY26 실적', '2026-05-06',
     '매출 $6.14B(+8%) · 희석 EPS(계속사업) $0.99(1년 전 $0.71) · 수주 잔고 $20.0B', 'q2', 'Johnson Controls 실적 보도자료 (SEC 8-K)'),
    ('green', '2026년 2월 4일 — Q1 FY26 실적', '2026-02-04',
     '매출 $5.80B(+7%) · 희석 EPS(계속사업) $0.90(1년 전 $0.55) · 수주 잔고 $18.2B', 'q1', 'Johnson Controls 실적 보도자료 (SEC 8-K)'),
    ('neutral', '2025년 11월 5일 — Q4 FY25 실적', '2025-11-05',
     '매출 $6.44B(+3%) · 희석 EPS(계속사업) $0.42(1년 전 $0.80, 구조조정·손상 $400M) · $5.0B 가속 자사주 매입(ASR) — 2025년 8월에 4,310만 주 먼저 받음', 'q4p', 'Johnson Controls 실적 보도자료 (SEC 8-K)'),
]
ANALYST = {'rating': 'Buy', 'n': 23, 'nt': 15, 'mean': 170.27, 'median': 172, 'low': 120, 'high': 200, 'sb': 11, 'b': 1, 'h': 10, 's': 1, 'ss': 0}
ANALYST_ASOF = '2026-12-11'


# ── 자동 카드 — 지역 부문 3개(seg_map_propose 1판 '전부 맞음', 사업 부문 축). 원문 대조: Q4 FY26 4,930/1,312/871 = 7,113, 1년 전 4,325/1,337/780 = 6,442(2026-12-11) ──
AUTO = True
SEG_MAP = {
 "concepts": ["us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax"],
 "axis": "us-gaap:StatementBusinessSegmentsAxis",
 "extra": {},
 "members": {"jci:AmericasSegmentMember": ["미주", "#0071ce"], "jci:EMEASegmentMember": ["유럽·중동·아프리카", "#5aa7e6"], "jci:APACSegmentMember": ["아시아·태평양", "#9cc9f0"]},
 "ignore": []
}
