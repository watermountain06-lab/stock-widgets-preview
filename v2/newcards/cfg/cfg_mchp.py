# MCHP(마이크로칩) v2 카드 설정 — 자동 카드(AUTO). 회계연도 3월 31일(FY2027 = 2026-04~2027-03). 카드 순위 195. 마이크로컨트롤러·아날로그·FPGA 반도체.
# 출처: SEC XBRL, Q1 FY27 10-Q(2026-08-07T00:21Z), 실적 보도자료(Q2 FY26~Q1 FY27, 8-K 2.02항 — 장 마감 뒤 발표, 5시 ET 콜), 8-K(1/5 실적 사전 발표), StockAnalysis. 사전 조사 자료표 scratchpad pre/MCHP.md.
# 엔진 입력(2026-10-24): 우선주 = 7.5% 의무전환 우선주 청산가치 $1,485M(EV_TAGS — 장부 값 0), EPS는 보통주 귀속(우선주 배당 차감), 4분기 EPS FY2021·2022·2023·2024·2026 보도자료 값, 2021 2:1 분할.
# 차입금 $5,361M(CP $211M + 사채 + 전환사채 $2.19B — 2024 전환사채는 2027-06 주가가 전환가 아래면 되사기 청구 가능). Q2 FY27 실적은 11월 초 예정.
CIK = '0000827054'
CUR, YO, QO = '2026-06-30', '2025-06-30', '2026-03-31'
QLABEL, YL, QQL = 'Q1 FY27', 'Q1 FY26', 'Q4 FY26'
L8 = ['Q2 FY25', 'Q3 FY25', 'Q4 FY25', 'Q1 FY26', 'Q2 FY26', 'Q3 FY26', 'Q4 FY26', 'Q1 FY27']
FY_ENDS, FY_LABEL = ('2026-03-31', '2025-03-31'), 'FY2026'
VOTES, VERDICT = (0, 0, -2), '적정~고평가'
CO = 'Microchip'
S_ = 'https://www.sec.gov/Archives/edgar/data/827054/'
SEC = S_
TENQ = S_ + '000082705426000038/mchp-20260630.htm'; TENQ_NAME = 'Q1 FY27 10-Q'
PR = {'q1': S_ + '000082705426000037/exhibit991q1fy27.htm', 'q4': S_ + '000082705426000012/exhibit991q4fy26.htm',
      'q3': S_ + '000082705426000008/exhibit991q3fy26.htm', 'q2': S_ + '000082705425000182/exhibit991q2fy26.htm'}
LINKS = {'upd': S_ + '000082705426000002/ex991.htm'}
FAIRBAND_TITLE = 'id="mchpFairBand" title="최근 1년 PER 25~75% 구간({FB[\'per_p25\']:.1f}~{FB[\'per_p75\']:.1f}배) × 최근 4분기 희석 EPS ${eps_ttm}(10달러 단위 반올림). PER만으로 낸 범위라 판정과 따로 읽는다."'
HEADER_REQ_LABEL = '<span class="meta-label">현재가 요구 성장 (5년 · 실제 5년 연 {pct(HIST[\'growth_5y\'])})</span>'
Y2 = (-10, 30)
ACT_REASON = ''
NONOP_WHAT = '투자'
# 고정 문장(숫자 없음).
MODEL_NOTE = ('2024~2025년 반도체 재고 조정으로 매출과 이익이 크게 줄었다가 최근 분기에 빠르게 회복하고 있어, 최근 4분기 EPS가 작아 PER이 매우 높게 나온다. '
              '현금흐름 내재가치가 0 이하로 나오는 것은 모델 가정 때문이다 — 과거 성장률이 재고 조정기 때문에 마이너스라 세 시나리오 모두 성장률이 하한에 묶여 회복이 어느 시나리오에도 들어가지 않고, 기본 시나리오의 이익률은 재고 조정기 2년 중앙값이며, 설비투자가 감가상각보다 훨씬 작아 최근 재투자 효율을 못 구해 인수 영업권이 큰 장부 평균을 쓴다. 그래서 보수 시나리오(5년 중앙 이익률)가 오히려 가장 높다. 판정의 현금흐름 표는 이 가정 아래의 값이다. '
              'GAAP 이익에는 과거 인수의 무형자산 상각이 크게 들어 있다. 의무전환 우선주는 내재가치에서 청산가치만큼 빼고(전환 시 희석 대신 쓰는 근사), EPS는 우선주 배당을 뺀 보통주 기준이다. '
              '전환사채가 많고 일부는 주가에 따라 조기 상환 청구가 가능하다.')
# 체크포인트 ③ 배당 범위 보정(Codex·Fable r1 필수) — 템플릿 금액은 보통주 배당만이다
POST = [r'''
h = h.replace('가 배당 지급(연 환산 약 ', '가 보통주 배당(연 환산 약 ', 1)
h = h.replace('을 넘는지</div>', '을 넘는지 — 우선주 배당까지 더하면 FCF와 거의 같다</div>', 1)
''']
PH = ['TXN', 'QCOM', 'AVGO', 'INTC', 'AMD', 'MU']
PEER_FILE = None
CHART_CAP, SELF_CAP, CHART_NOTE = {}, {}, {}
CHART_TITLES = {'per': '반도체 6곳 PER 비교 (점수는 카드 유니버스 IT 기준)', 'pbr': '반도체 PBR 비교', 'psr': '반도체 PSR 비교',
                'pcr': '반도체 PCR(FCF) 비교', 'evebitda': '반도체 EV/EBITDA 비교'}
PEER_NAME_TITLE = '카드 유니버스 IT 종목들보다 배수가 얼마나 낮은가. 높을수록 싸다.'
PEER_COMMENT = '카드 유니버스 IT 종목 대비 배수 순위'
PEER_TIP = ('카드 유니버스 IT 종목(MCHP 제외)과 배수 순위를 매긴 값이다.',
            '반도체·하드웨어·소프트웨어가 섞여 있다. 차트에는 반도체 6곳만 보인다.')
# 매출(Q1 FY27 10-Q 부문) — 반도체 제품 1,442.1 + 기술 라이선스 42.6 = 1,484.7. 1년 전 1,042.5·33.0.
SEG = [('반도체 제품', 1442.1, '#e31837'), ('기술 라이선스', 42.6, '#f07a8e')]
SEG_ADJ = 0
SEG_TITLE = '매출 구성 — 부문별'
# 손 뉴스: 실적 4건(EPS는 GAAP 희석 — 조정 EPS·가이던스는 쓰지 않는다) + 1/5 실적 사전 발표. 반응일: 8-K 장 마감 뒤 접수 → 다음 거래일.
# 넣지 않은 8-K: 이사·임원, 주총.
NEWS_RANGE = '2025.11 ~ 2026.08'
NEWS = [
    ('green', '2026년 8월 6일 — Q1 FY27 실적', '2026-08-07',
     '매출 $1.48B(1년 전 $1.08B) · 보통주 순이익 $202M · 희석 EPS $0.37(1년 전 −$0.09) — 발표 다음 날 주가 +14%', 'q1', 'Microchip 실적 보도자료 (SEC 8-K)'),
    ('neutral', '2026년 5월 7일 — Q4 FY26 실적', '2026-05-08',
     '매출 $1.31B · 보통주 순이익 $116M · 희석 EPS $0.21(1년 전 −$0.29)', 'q4', 'Microchip 실적 보도자료 (SEC 8-K)'),
    ('neutral', '2026년 2월 5일 — Q3 FY26 실적', '2026-02-06',
     '매출 $1.19B · 보통주 순이익 $35M · 희석 EPS $0.06(1년 전 −$0.10)', 'q3', 'Microchip 실적 보도자료 (SEC 8-K)'),
    ('green', '2026년 1월 5일 — Q3 FY26 매출 전망 웃돈 사전 발표', '2026-01-06',
     '분기 매출 약 $1,185M 예상(전망 $1,109~1,149M) — 다음 날 주가 +12%', 'upd', 'Microchip 공시 (SEC 8-K)'),
    ('red', '2025년 11월 6일 — Q2 FY26 실적', '2025-11-07',
     '매출 $1.14B · 보통주 순이익 $14M · 희석 EPS $0.03(1년 전 $0.14)', 'q2', 'Microchip 실적 보도자료 (SEC 8-K)'),
]
ANALYST = {'rating': 'Buy', 'n': 26, 'nt': 22, 'mean': 87, 'median': 85, 'low': 62, 'high': 120, 'sb': 18, 'b': 3, 'h': 5, 's': 0, 'ss': 0}
ANALYST_ASOF = '2026-12-05'


# ── 자동 카드 — 부문 2개(수동 지도). 원문 대조: Q1 FY27 1,442.1/42.6(2026-10-24) ──
AUTO = True
SEG_MAP = {
 "concepts": ["us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax"],
 "axis": "us-gaap:StatementBusinessSegmentsAxis",
 "extra": {},
 "members": {"mchp:SemiconductorProductsMember": ["반도체 제품", "#e31837"], "mchp:TechnologyLicensingMember": ["기술 라이선스", "#f07a8e"]},
 "ignore": []
}
