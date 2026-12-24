# KO(코카콜라) v2 카드 설정 — fill.py KO. 회계연도 12월 31일(분기는 금요일 마감, Q2 2026 = 2026-07-03). 시총 32위(루트 카드 있음).
# 틀 시절 카드(2026-09 루트 카드에서 손으로 옮긴 것)를 생성기로 다시 만들기 위해 지금 카드의 내용을 옮겼다(2026-10-05, 틀 통일 시범).
# 출처: SEC XBRL(2분기 10-Q는 companyfacts 지연 — 인라인 XBRL 보충), Q2 2026 10-Q(2026-07-29), 실적 보도자료(Q3 2025~Q2 2026),
# 8-K(CEO 교체 12/10, fairlife 랜섬웨어 7/16), StockAnalysis(2026-09-28).
# 엔진: 차입금 DEBT_TOTAL_TAG(NotesAndLoansPayable 포함), 단기투자 STI_TAGS(OtherShortTermInvestments·MarketableSecurities) — build_multiple_history.
# 재현 모드: python3 v2/newcards/build.py KO --from-card (일봉·이동평균·백테스트는 지금 카드에서, 마지막 종가 2026-09-28).
BUILD = {'overlay': True}   # companyfacts에 2분기 10-Q가 없다(인라인 XBRL 보충)
CIK = '0000021344'
CUR, YO, QO = '2026-07-03', '2025-06-27', '2026-04-03'
QLABEL, YL, QQL = 'Q2 2026', 'Q2 2025', 'Q1 2026'
L8 = ['Q3 2024', 'Q4 2024', 'Q1 2025', 'Q2 2025', 'Q3 2025', 'Q4 2025', 'Q1 2026', 'Q2 2026']
RELEASE = {'rev': 13380, 'op': 4672, 'ni': 4425}   # Q2 2026 보도자료 손익계산서(백만 달러, 순이익은 주주 귀속)
VOTES, VERDICT = (-1, -1, -2), '고평가'
CO = 'Coca-Cola'
S_ = 'https://www.sec.gov/Archives/edgar/data/21344/'
SEC = S_
PR = {'q2': S_ + '000162828026049922/a2026q2earningsreleaseex-9.htm', 'q1': S_ + '000162828026027723/a2026q1earningsreleaseex-9.htm',
      'q4': S_ + '000162828026006642/a2025q4earningsreleaseex-9.htm', 'q3': S_ + '000162828025045577/a2025q3earningsreleaseex-9.htm'}
PR_CUR = 'q2'
TENQ = S_ + '000162828026050503/ko-20260703.htm'; TENQ_NAME = 'Q2 2026 10-Q'
LINKS = {'fairlife': S_ + '000162828026048466/ko-20260716.htm', 'ceo': S_ + '000155278125000454/e25454_ex99-1.htm'}
FAIRBAND_TITLE = 'id="koFairBand" title="최근 1년 PER 25~75% 구간({FB[\'per_p25\']:.1f}~{FB[\'per_p75\']:.1f}배) × 최근 4분기 희석 EPS ${eps_ttm}(10달러 단위 반올림). PER만으로 낸 범위라 판정과 따로 읽는다."'
HEADER_REQ_LABEL = '<span class="meta-label">현재가 요구 영업이익률 (최근 4분기 {pct(HIST[\'margin_now\'])})</span>'
OPM_RANGE, Y2 = (10, 40), (0, 40)
FCF_SUB = '영업현금흐름 − 설비투자'
CAPEX_SUB = '유형자산 취득(현금흐름표)'
STAT3 = ('R&amp;D (Q2 2026)', '해당 없음', '분기 연구개발비를 따로 공시하지 않는다')
NEXT = ('10월 하순 예상', '일정 · Q3 2026 (회사 미확정)'); NEXT_OP = ('10월 하순', 'Q3 2026 예상')
FY_ENDS, FY_LABEL = ('2025-12-31', '2024-12-31'), '2025년'
HEALTH_NOTE = ('차입금은 $43.5B(단기 차입 $0.05B + 1년 안 만기 $6.5B + 장기 $37.0B)이고, 현금·단기투자·시장성 증권은 $16.4B다. '
               '지분법 투자(병입사·몬스터 등) 장부가 $20.8B는 영업이익 밖의 자산이라 내재가치에 따로 더했다(상장분 공정가치는 2025년 말 $34.3B, 장부가 $14.0B — 10-K). '
               '순현금 계산의 리스부채 $1.7B는 분기 보고에 없어 2025년 말 10-K 값이다. 아프리카 병입 사업 매각이 진행 중이라 "매각 예정 부채" $2.4B가 유동부채에 있다.')
ACT_REASON = ''
YOY_EXTRA = '2025년 1분기 영업현금흐름에는 fairlife 조건부 대가 지급 $6.1B가 들어 있다 · '
SEG = [('북미', 5405, '#f40009'), ('유럽·중동·아프리카', 3087, '#3498db'), ('중남미', 1839, '#f7b600'),
       ('병입 투자', 1525, '#9b59b6'), ('아시아태평양', 1487, '#2ecc71')]
SEG_ADJ = 37   # 보고 매출 13,380 − 다섯 부문 외부 매출 합 13,343(옛 카드 도넛 그대로)
SEG_TITLE = '매출 구성 — 부문별 외부 매출'
SEG_NOTE = ('2분기 부문 영업이익: 북미 $1.70B · 유럽·중동·아프리카 $1.31B · 중남미 $1.18B · 아시아태평양 $0.66B · 병입 투자 $0.09B · '
            '출처: <a href="{TENQ}" target="_blank" rel="noopener">Q2 2026 10-Q 부문 주석 (SEC) →</a>')
CAPITAL = [('자사주 매입 (Q2 2026 · 239만 주, 평균 $78.53)', '$0.19B'),
           ('잔여 바이백 승인 한도 (2026.07.03 기준, 주식 수로 공시)', '5,969만 주'),
           ('배당 (상반기 지급)', '분기 $0.53 · 64년 연속 인상', '$4.56B')]
CHECK_WHEN = '2026년 10월 하순 (예상) · Q3 2026'
CHECK = ['연간 가이던스(유기적 매출 약 +5%, 비교 EPS +9~10%, FCF 약 $12.4B) 유지 여부',
         '아프리카 병입 사업 매각 종결(7/28 보도자료: 3분기 말~4분기 예상, 규제 승인 필요)',
         'fairlife 랜섬웨어(7월) 영향과 북미 조직 개편(8/1부터 CFO가 북미 총괄)',
         '미국 국세청(IRS) 세금 소송 — 회사 전망 세율 19.9%에 소송 결과는 들어 있지 않다']
NONOP_WHAT = '지분법 투자 장부가 $20.8B·비유동 증권 $3.1B 등'
PH = ['PEP', 'MDLZ', 'PG', 'KDP', 'MNST', 'WMT']
PEER_FILE = 'peer_universe/consumer_staples.json'
CHART_CAP, SELF_CAP, CHART_NOTE = {}, {}, {}
CHART_TITLES = {'per': '음료·식품 대형주 PER 비교', 'pbr': '음료·식품 대형주 PBR 비교', 'psr': '음료·식품 대형주 PSR 비교',
                'pcr': '음료·식품 대형주 PCR(FCF) 비교', 'evebitda': '음료·식품 대형주 EV/EBITDA 비교'}
PEER_NAME_TITLE = 'S&amp;P500 필수소비재 34종목보다 배수가 얼마나 낮은가. 높을수록 싸다.'
PEER_COMMENT = 'S&P500 필수소비재 34종목 대비 배수 순위 (v2/peer_universe/consumer_staples.json)'
FUND_ASOF_NOTE = 'Q2 2026 10-Q (2026-07-29 공시, 인라인 XBRL 보충)'
PREMISE = ('자기 5년 이력으로는 중간({selfsc:.1f}점)이다 — PER·PBR·PCR은 5년 중앙값 근처지만 PSR {SM[\'PSR\'][\'current\']:.1f}배는 5년 상위 {100 - SM[\'PSR\'][\'percentile\']:.0f}% 안이다. '
           'S&P500 필수소비재 34종목 안에서는 비싼 쪽({peersc:.1f}점)이다. <strong>현금흐름 내재가치(기본 ${DCF[\'base\']:.0f})는 현재가의 {DCF[\'base\'] / px * 100:.0f}%</strong>다. '
           '주가는 1년 새 {ch:.0f}% 올랐다.')
RISK = ('매출이 지난 5년 속도(연 {pct(HIST[\'growth_5y\'])})로 크다가 식는다면, 현재가가 정당하려면 영업이익률이 <strong data-vs="req">{pct(DCF[\'requiredMargin\'])}</strong>여야 한다'
        '(최근 4분기 {pct(HIST[\'margin_now\'])} — 4분기 2025 BODYARMOR 손상 $960M 포함, 빼면 31.5%; 5년 중앙값 {pct(HIST[\'margin_5y\'])}). '
        '모델은 모든 종목에 할인율 10%를 쓰므로 경기 영향이 작은 필수소비재에는 낮게 잡힐 수 있지만, 8%로 낮춰도 기본 $46로 현재가의 53%다. '
        '낙관 시나리오(${DCF[\'high\']:.2f})는 기본(${DCF[\'base\']:.2f})보다 조금 높다. 최근 3년 성장률({pct(HIST[\'growth_3y\'])})이 5년 값보다 낮지만, '
        '기본이 쓰는 최근 1년 매출/자본이 평균보다 낮아(자본이 더 듦) 그 차이를 넘는다.')
FUND_TIP = '부채비율 {FR[\'debtToEquity\'][\'value\']:.1f}%({FR[\'debtToEquity\'][\'points\']}점)는 차입이 많고 자사주 매입으로 자본이 작아서다. SEC companyfacts에 2분기 10-Q가 아직 없어 원문 인라인 XBRL에서 보충했다.'
SELF_TIP = 'PER·PBR·PCR은 5년 백분위 {min(SM[k_][\'percentile\'] for k_ in (\'PER\', \'PBR\', \'PCR\')):.0f}~{max(SM[k_][\'percentile\'] for k_ in (\'PER\', \'PBR\', \'PCR\')):.0f}%로 중앙값 근처, PSR은 상위 {100 - SM[\'PSR\'][\'percentile\']:.0f}%, EV/EBITDA는 상위 {100 - SM[\'EV/EBITDA\'][\'percentile\']:.0f}%다.'
PEER_TIP = ('S&P500 필수소비재 34종목과 배수 순위를 매긴 값이다(카드 유니버스 필수소비재가 적어 넓혔다).',
            '음료·식품·생활용품 제조사와 유통이 섞여 있다. 원액을 팔고 병입은 협력사에 맡기는 코카콜라는 마진이 높아 PSR이 가장 비싼 쪽으로 나온다.')
STORIES = ['5년 성장률의 절반(연 {pct(HIST[\'growth_5y\'] / 2)})에서 식고, 영업이익률이 5년 중앙값 {pct(HIST[\'margin_5y\'])}로 간다.',
           '5년 성장률(연 {pct(HIST[\'growth_5y\'])})에서 식고, 영업이익률이 최근 2년 중앙값 {pct(HIST[\'margin_2y\'])}로 간다.',
           '3년 성장률(연 {pct(HIST[\'growth_3y\'])})에서 식고, 최근 4분기 영업이익률 {pct(HIST[\'margin_now\'])}가 이어진다.']
DCF_NOTE = ''
NEWS_RANGE = '2025.10 ~ 2026.09'
NEWS = [
    ('', '2026년 7월 28일 장 전 — Q2 2026 실적', '2026-07-28',
     '매출 $13.4B(+7%, 유기적 +6%)·EPS $1.03(+16%, 비교 $0.97) · 영업이익률 34.9% · 연간 가이던스 상향(유기적 약 +5%, 비교 EPS +9~10%)', 'q2', 'Coca-Cola 실적 보도자료 (SEC 8-K)'),
    ('neutral', '2026년 7월 16일 장 마감 후 — fairlife 랜섬웨어', None,
     '자회사 fairlife(유제품) 생산 시스템 일부에 제3자 무단 접근 · 조사 진행 중', 'fairlife', 'Coca-Cola 공시 (SEC 8-K)'),
    ('', '2026년 4월 28일 장 전 — Q1 2026 실적', '2026-04-28',
     '매출 $12.5B(+12%, 분기 일수 6일 많음)·EPS $0.91(+18%) · 영업이익률 35.0% · 브라운 CEO 첫 분기', 'q1', 'Coca-Cola 실적 보도자료 (SEC 8-K)'),
    ('', '2026년 2월 10일 장 전 — Q4 2025 실적', '2026-02-10',
     '2025년 EPS $3.04(+23%) · 4분기 BODYARMOR 상표 손상 $960M · 2025년 배당 지급 $8.8B', 'q4', 'Coca-Cola 실적 보도자료 (SEC 8-K)'),
    ('neutral', '2025년 12월 10일 장 마감 후 — CEO 교체 발표', None,
     '헨리케 브라운 COO가 2026년 3월 31일 CEO 취임, 제임스 퀸시는 이사회 의장으로', 'ceo', 'Coca-Cola 공시 (SEC 8-K)'),
    ('', '2025년 10월 21일 장 전 — Q3 2025 실적', '2025-10-21',
     '매출 $12.5B(+5%)·EPS $0.86(+30%) · 영업이익률 32.0% · 연간 매출·EPS 전망 유지, fairlife 지급 제외 FCF 전망 $9.5B → $9.8B 이상으로 상향', 'q3', 'Coca-Cola 실적 보도자료 (SEC 8-K)'),
]
SUMMARY = ('판매량이 늘고 마진이 올라 이익이 두 자릿수로 늘었다', '안정 성장·밸류 부담',
           ['2026년 상반기 EPS가 1분기 +18%, 2분기 +16% 늘었고, 회사는 7월에 연간 가이던스를 올렸다(비교 EPS +9~10%).',
            '2분기 판매량(unit case)이 5% 늘었고, 영업이익률은 34.9%로 1년 전(34.1%)보다 높다.',
            '3월 31일 헨리케 브라운이 CEO에 취임했고, 주가는 1년 새 {ch:.0f}% 올랐고, 8월 말 고점(종가 $91.99)보다 {(1 - px / 91.99) * 100:.0f}% 낮다.'],
           '이익 증가에는 환율 효과(2분기 EPS 4%p)가 들어 있다. 미국 국세청 세금 소송 결과는 회사 전망에 반영돼 있지 않다.',
           'Q3 2026 실적(10월 하순 예상)의 가이던스 유지, 아프리카 병입 매각 종결, fairlife 영향.')
BULL = [('수익성', '2분기 영업이익률 34.9%, 순이익률 33.1%다(원액을 팔고 병입은 협력사가 맡는 구조).'),
        ('현금흐름', '회사 전망 2026년 잉여현금흐름은 약 $12.4B다.'),
        ('배당', '분기 배당 $0.53으로 64년 연속 올렸다.')]
BEAR = [('밸류', '기본 내재가치가 현재가의 {DCF[\'base\'] / px * 100:.0f}%이고, PSR은 5년 상위 {100 - SM[\'PSR\'][\'percentile\']:.0f}% 안이다.'),
        ('성장', '최근 3년 매출 성장률은 연 {pct(HIST[\'growth_3y\'])}로 5년 값({pct(HIST[\'growth_5y\'])})보다 낮다.'),
        ('부채', '차입금이 $43.5B이고, 부채비율(비지배지분 포함 총부채 ÷ 자본)이 {FR[\'debtToEquity\'][\'value\']:.1f}%다.')]
ANALYST = {'rating': 'Buy', 'n': 27, 'nt': 18, 'mean': 101.22, 'median': 103, 'low': 88, 'high': 112, 'sb': 13, 'b': 7, 'h': 6, 's': 1, 'ss': 0}
ANALYST_ASOF = '2026-12-19'

# 카드 한정 패치(fill.py 끝에서 exec) — 틀 시절 카드에 있던 내용을 같은 자리에 되살린다.
REQ_MULT_EXACT = True   # 요구 성장률 배수를 실제 값으로(fill.py)
PRE = ["FR = {r_['metric']: r_ for ax_ in FUND['axes'].values() for r_ in ax_['rows']}"]   # 기본적 분석 지표 행(값·점수)
POST = [r'''
# 분기 차트 아래 설명(손상·분기 일수·지분법 이익)
one('<canvas id="koRevChart"></canvas>\n    </div>\n', '<canvas id="koRevChart"></canvas>\n    </div>\n'
    '    <div class="yoy-footnote" style="margin-top:8px;">4분기 2025 영업이익률이 낮은 것은 BODYARMOR 상표 손상 $960M(비현금) 때문이다. 1분기 2026은 분기 일수가 6일 많았다. 순이익이 영업이익에 가까운 것은 지분법 이익(상반기 $988M)이 영업이익 아래에 더해지기 때문이다.</div>\n')
# QoQ 각주에도 fairlife 지급 설명(옛 카드는 두 각주 모두)
one("vs 2026.04.03(Q1 2026) · GAAP 기준 · FCF는 영업현금흐름 − 설비투자 · <a", "vs 2026.04.03(Q1 2026) · GAAP 기준 · FCF는 영업현금흐름 − 설비투자 · " + C.YOY_EXTRA + "<a")
# 매입채무 미공시 설명: KO는 재무상태표가 매입채무·미지급비용 한 줄
# 총자산증가율 메모 꼬리(연간 지표라 올해 마감 전까지 같은 값)
one("(전년 $100.5B) · 연간 지표</span>", "(전년 $100.5B) · 연간 지표, 2026년 마감 전까지 동일</span>")
one("분기 매입채무를 따로 공시하지 않아 외상으로 버티는 기간과","분기 매입채무를 따로 공시하지 않아(재무상태표는 매입채무·미지급비용 한 줄) 외상으로 버티는 기간과")
''']


# ── 자동 카드(설계 D, 2026-10-10) — 분기마다 고치던 칸을 auto_card.py가 채운다. 부문 지도는 seg_map_propose.py 제안(손 표와 숫자 일치) ──
AUTO = True
SEG_MAP = {
 "concepts": [
  "ko:RevenueForReportableSegments"
 ],
 "axis": "us-gaap:StatementBusinessSegmentsAxis",
 "extra": {
  "srt:ConsolidationItemsAxis": "us-gaap:OperatingSegmentsMember"
 },
 "members": {
  "ko:NorthAmericaSegmentMember": [
   "북미",
   "#f40009"
  ],
  "ko:EuropeMiddleEastAfricaMember": [
   "유럽·중동·아프리카",
   "#3498db"
  ],
  "ko:LatinAmericaSegmentMember": [
   "중남미",
   "#f7b600"
  ],
  "ko:BottlingInvestmentsMember": [
   "병입 투자",
   "#9b59b6"
  ],
  "ko:A.PacificMember": [
   "아시아태평양",
   "#2ecc71"
  ]
 },
 "ignore": []
}
POST = [r'''
one("분기 매입채무를 따로 공시하지 않아 외상으로 버티는 기간과","분기 매입채무를 따로 공시하지 않아(재무상태표는 매입채무·미지급비용 한 줄) 외상으로 버티는 기간과")
''']   # 손 문구 블록 정리: 구조 표시만 남기고 분기 문장·날짜 박힌 치환은 뺐다
