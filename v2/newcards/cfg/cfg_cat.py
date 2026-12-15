# CAT v2 카드 설정 — fill.py CAT. 틀 시절 카드를 생성기로 다시 만들기 위해 지금 카드의 내용을 옮겼다(2026-10-05, 틀 통일 G6).
# 재현 모드: python3 v2/newcards/build.py CAT --from-card (일봉·이동평균·백테스트는 지금 카드에서).
BUILD = {}
CIK = '0000018230'
NI_TAGS = ['NetIncomeLossAvailableToCommonStockholdersBasic', 'ProfitLoss']   # NetIncomeLoss는 2011년 뒤 없다(주주 귀속 이익)
CUR, YO, QO = '2026-06-30', '2025-06-30', '2026-03-31'
QLABEL, YL, QQL = 'Q2 2026', 'Q2 2025', 'Q1 2026'
RELEASE = {'rev': 20543, 'op': 4295, 'ni': 3593}   # Q2 2026 보도자료 손익계산서(백만 달러, 순이익은 주주 귀속)
VOTES, VERDICT = (-1, 0, -1), '적정~고평가'
CO = 'Caterpillar'
S_ = 'https://www.sec.gov/Archives/edgar/data/18230/'
SEC = S_
PR = {'q2': S_ + '000001823026000040/ex991toformcat2q2026earnin.htm', 'q1': S_ + '000001823026000017/ex991toformcat1q2026earnin.htm',
      'q4': S_ + '000001823026000003/cat_exx991x4qx2025xearning.htm', 'q3': S_ + '000001823025000043/ex991toformcat3q2025earnin.htm'}
PR_CUR = 'q2'
TENQ = S_ + '000001823026000046/cat-20260630.htm'; TENQ_NAME = 'Q2 2026 10-Q'
LINKS = {'div': S_ + '000110465926072929/tm2617177d1_ex99-1.htm', 'cfo': S_ + '000110465926042062/tm2611571d1_8k.htm'}
FY_ENDS = ('2025-12-31', '2024-12-31')
REQ_MULT_EXACT = True   # 옛 카드는 요구 성장률 배수를 실제 값으로 적었다
L8 = ['Q3 2024', 'Q4 2024', 'Q1 2025', 'Q2 2025', 'Q3 2025', 'Q4 2025', 'Q1 2026', 'Q2 2026']
FAIRBAND_TITLE = 'id="catFairBand"'   # 옛 카드는 적정주가 칸에 설명(title)이 없었다
HEADER_REQ_LABEL = '<span class="meta-label">현재가 요구 영업이익률 (최근 4분기 {pct(HIST[\'margin_now\'])})</span>'
FCF_SUB = '영업현금흐름 − 설비투자(연결)'
CAPEX_SUB = '유형자산 취득(금융 부문 임대 장비 구입 $0.52B는 별도 줄, 제외)'
STAT3 = ('R&amp;D (Q2 2026)', '$0.62B', '매출의 3.0%')
OPM_RANGE, Y2 = (0, 30), (0, 30)
NEXT = ('10월 하순 예상', '일정 · Q3 2026 (회사 미확정)')
NEXT_OP = ('10월 하순', 'Q3 2026 예상')
FY_LABEL = '2025년'
HEALTH_NOTE = '연결 차입금 $45.1B 중 $34.5B는 금융 부문(Cat Financial)이 할부·리스 채권($25.2B)을 대느라 빌린 돈이고, 그 이자는 영업비용에 들어 있다. 그래서 이 카드의 차입금·EV·내재가치는 기계·동력·에너지 부문 빚 $10.7B만 쓴다(2026-09-30 결정). 부채비율 {FR[\'debtToEquity\'][\'value\']:.0f}%는 금융 부문 부채까지 들어간 연결 기준이라 높게 나온다. 현금은 연결 $6.7B(기계·동력 부문 $5.9B, 금융 부문 $0.8B), 수주잔고는 $72.1B(1분기보다 $9.4B 증가)다.'
YOY_EXTRA = ''
FOOT_FCF = 'FCF는 연결 영업현금흐름 − 유형자산 취득(금융 부문 임대 장비 구입은 빼지 않았다 — 회사가 내는 기계·동력 부문 FCF와 다르다)'   # 옛 카드 두 각주의 FCF 정의(연결 기준, 금융 부문 임대 장비 구입)
SEG = [('건설 장비', 8261, '#ffcd11'), ('동력·에너지(발전·엔진)', 6795, '#3498db'), ('광산 장비', 4568, '#e67e22'), ('금융(Cat Financial)', 962, '#9b59b6')]
SEG_ADJ = -43   # 기타 부문·본사 조정(보고 매출 20,543 − 네 부문 외부 매출 합 20,586)
SEG_TITLE = '매출 구성 — 부문별 외부 매출'
SEG_NOTE = '외부 매출 증가율(1년 전 대비): 건설 +35% · 동력·에너지 +17% · 광산 +21% · 금융 +7%. 기타 부문·본사 조정(−$43M) 제외 · 출처: <a href="https://www.sec.gov/Archives/edgar/data/18230/000001823026000040/ex991toformcat2q2026earnin.htm" target="_blank" rel="noopener">Q2 2026 실적 보도자료 (SEC 8-K) →</a>'
CAPITAL = [('자사주 매입 (Q2 2026 · 상반기 $6.5B)', '$1.5B'), ('잔여 바이백 승인 한도 (2026.06.30 기준, 2024년 $20B 한도)', '$8.4B'), ('배당 (Q2 2026)', '6월 분기 $1.63으로 8% 인상', '$0.7B')]
CHECK_WHEN = '2026년 10월 하순 (예상) · Q3 2026'
CHECK = ['수주잔고($72.1B, 2분기에 $9.4B 증가 — 동력·에너지가 가장 많이 늘었다)가 이어지는지', '영업이익률(2분기 20.9%, 관세 환급 예상분 $392M 포함 — 1년 전 17.3%)이 환급 효과 없이 유지되는지', '자사주 한도 잔여 $8.4B 집행(상반기 $6.5B 매입)', '5월 취임한 카일 에플리 CFO 체제의 첫 전망 변화']
NONOP_WHAT = '지분·장기투자'
PH = ['DE', 'PCAR', 'CMI', 'ETN', 'GE', 'PH']
PEER_FILE = 'peer_universe/industrials.json'
CHART_CAP, SELF_CAP, CHART_NOTE = {}, {}, {}
CHART_TITLES = {'per': '기계·장비 대형주 PER 비교', 'pbr': '기계·장비 대형주 PBR 비교', 'psr': '기계·장비 대형주 PSR 비교', 'pcr': '기계·장비 대형주 PCR(FCF) 비교', 'evebitda': '기계·장비 대형주 EV/EBITDA 비교'}
PEER_NAME_TITLE = 'S&amp;P500 산업재 종목들보다 배수가 얼마나 낮은가. 높을수록 싸다.'
PEER_COMMENT = 'S&P500 산업재 대비 배수 순위 (v2/peer_universe/industrials.json)'
FUND_ASOF_NOTE = 'Q2 2026 10-Q (2026-08-05 공시)'
PREMISE = '다섯 배수 모두 자기 5년 이력의 상위 {100 - min(v_[\'percentile\'] for v_ in SM.values()):.0f}% 안이라 {selfsc:.1f}점이다(PER {SM[\'PER\'][\'current\']:.1f}배, 5년 중앙값 {SM[\'PER\'][\'median\']:.1f}배). S&P500 산업재 안에서는 비싼 쪽({peersc:.1f}점)이다. <strong>현금흐름 내재가치(기본 ${DCF[\'base\']:.0f})는 현재가의 {DCF[\'base\'] / px * 100:.0f}%</strong>다. 주가는 1년 새 {ch:.0f}% 올랐다.'
RISK = '매출이 지난 5년 속도(연 {pct(HIST[\'growth_5y\'])})로 크다가 식는다면, 현재가가 정당하려면 영업이익률이 <strong data-vs="req">{pct(DCF[\'requiredMargin\'])}</strong>여야 한다(최근 4분기 {pct(HIST[\'margin_now\'])}, 5년 중앙값 {pct(HIST[\'margin_5y\'])}). 장비 수요는 경기를 타는데, 지금 가격은 2분기의 최대 매출과 수주잔고가 오래 이어진다고 보는 수준이다. 낙관 시나리오가 기본보다 낮은 것은 최근 3년 성장률({pct(HIST[\'growth_3y\'])})이 5년 값보다 낮아서다.'
FUND_TIP = '차입금의존도는 기계·동력 부문 빚만 쓰고, 부채비율은 금융 부문 부채까지 든 연결 기준이다. 이자보상배율은 이자비용 태그가 없어 결측(점수에서 뺌)이다(기계·동력 부문 이자비용은 2분기 $0.14B).'
SELF_TIP = '다섯 배수 모두 5년 백분위 {min(v_[\'percentile\'] for v_ in SM.values()):.0f}~{max(v_[\'percentile\'] for v_ in SM.values()):.0f}%로 가장 비싼 쪽이다. PER {SM[\'PER\'][\'current\']:.1f}배는 5년 중앙값 {SM[\'PER\'][\'median\']:.1f}배의 약 {SM[\'PER\'][\'current\'] / SM[\'PER\'][\'median\']:.0f}배다.'
PEER_TIP = ('S&P500 산업재와 배수 순위를 매긴 값이다(카드 유니버스 산업재가 적어 넓혔다).', '항공·방산·운송·기계·건설·서비스가 섞여 있다. 캐터필러의 배수는 금융 부문 빚을 뺀 EV로 계산했다. 영업이익 태그가 없는 DE·GE·ETN·PCAR 등은 EV/EBITDA 비교에서 빠졌다.')
STORIES = ['5년 성장률의 절반(연 {pct(HIST[\'growth_5y\'] / 2)})에서 식고, 영업이익률이 5년 중앙값 {pct(HIST[\'margin_5y\'])}로 간다.', '5년 성장률(연 {pct(HIST[\'growth_5y\'])})에서 식고, 영업이익률이 최근 2년 중앙값 {pct(HIST[\'margin_2y\'])}로 간다.', '3년 성장률(연 {pct(HIST[\'growth_3y\'])})에서 식고, 최근 4분기 영업이익률 {pct(HIST[\'margin_now\'])}가 이어진다.']
DCF_NOTE = ''
NEWS_RANGE = '2025.10 ~ 2026.09'
NEWS = [('', '2026년 8월 4일 장 전 — Q2 2026 실적', '2026-08-04', '매출 $20.5B(+24%, 첫 $20B 돌파)·EPS $7.77(조정 $8.17) · 영업이익률 20.9% · 수주잔고 $72.1B · 자사주 $1.5B', 'q2', 'Caterpillar 실적 보도자료 (SEC 8-K)'), ('neutral', '2026년 6월 10일 — 배당 8% 인상', None, '분기 배당 $1.51 → $1.63 · 기계·동력 부문 FCF를 대부분 주주에게 돌려준다는 방침 유지', 'div', 'Caterpillar 발표 (SEC 8-K)'), ('', '2026년 4월 30일 장 전 — Q1 2026 실적', '2026-04-30', '매출 $17.4B(+22%)·EPS $5.47(조정 $5.54) · 영업이익률 17.7% · 자사주 $5.0B', 'q1', 'Caterpillar 실적 보도자료 (SEC 8-K)'), ('neutral', '2026년 4월 8일 — CFO 교체 발표', None, '카일 에플리 CFO 선임(5/1부터), 앤드루 본필드 후임', 'cfo', 'Caterpillar 공시 (SEC 8-K)'), ('', '2026년 1월 29일 장 전 — Q4 2025 실적', '2026-01-29', '4분기 매출 $19.1B(+18%)·EPS $5.12 · 2025년 매출 $67.6B(+4%)로 사상 최대 · 연간 EPS $18.81', 'q4', 'Caterpillar 실적 보도자료 (SEC 8-K)'), ('', '2025년 10월 29일 장 전 — Q3 2025 실적', '2025-10-29', '매출 $17.6B(+10%)·EPS $4.88 · 영업이익률 17.3% · 세율 상향과 일회성 세금 비용', 'q3', 'Caterpillar 실적 보도자료 (SEC 8-K)')]
SUMMARY = ('발전·데이터센터용 동력 장비와 건설 장비 수요가 겹쳐 매출이 사상 최대를 경신했다', '수주 호황·밸류 부담', ['2분기 매출이 $20.5B로 1년 전보다 24% 늘어 처음으로 분기 $20B를 넘었다. 건설 +35%, 광산 +21%, 동력·에너지 +17%다.', '수주잔고가 $72.1B로 한 분기에 $9.4B 늘었고, 동력·에너지 부문에서 가장 많이 늘었다.', '상반기 자사주 $6.5B를 사들였고 6월에 배당을 8% 올렸다. 주가는 1년 새 {ch:.0f}% 올랐고, 6월 말 고점(종가 $1,065)보다 {(1 - px / 1064.9) * 100:.0f}% 낮다.'], '장비 수요는 경기를 탄다. PER {SM[\'PER\'][\'current\']:.0f}배는 5년 중앙값({SM[\'PER\'][\'median\']:.0f}배)의 약 두 배다.', 'Q3 2026 실적(10월 하순 예상)의 수주잔고, 관세 환급 효과를 뺀 영업이익률.')
BULL = [('수주', '수주잔고 $72.1B로 한 분기에 $9.4B 늘었다.'), ('성장', '2분기 매출 +24%, 영업이익률 20.9%(관세 환급 예상분 $392M 포함, 1년 전 17.3%)다.'), ('환원', '상반기 자사주 $6.5B, 배당은 32년 연속 늘렸다.')]
BEAR = [('밸류', '다섯 배수 모두 5년 상위 {100 - min(v_[\'percentile\'] for v_ in SM.values()):.0f}% 안이고, 기본 내재가치는 현재가의 {DCF[\'base\'] / px * 100:.0f}%다.'), ('경기', '장비 판매는 건설·광산·에너지 투자 주기를 따른다.'), ('금융', '금융 부문 차입금 $34.5B가 할부·리스 채권을 떠받친다(카드 EV에는 넣지 않았다).')]
ANALYST = {'rating': 'Buy', 'n': 29, 'nt': 19, 'mean': 821.11, 'median': 800, 'low': 664, 'high': 1045, 'sb': 15, 'b': 2, 'h': 11, 's': 0, 'ss': 1}
ANALYST_ASOF = '2026-12-13'
PRE = ["FR = {r_['metric']: r_ for ax_ in FUND['axes'].values() for r_ in ax_['rows']}"]   # 기본적 분석 지표 행(값·점수)
POST = [r'''
for _cmp in ('2025.06.30(Q2 2025)', '2026.03.31(Q1 2026)'):
    one("vs " + _cmp + " · GAAP 기준 · FCF는 영업현금흐름 − 설비투자 · ", "vs " + _cmp + " · GAAP 기준 · " + C.FOOT_FCF + " · ")
one('2025년 말 $98.6B(전년 $87.8B) · 연간 지표</span>', '2025년 말 $98.6B(전년 $87.8B) · 연간 지표, 2026년 마감 전까지 동일</span>')
# 분기 차트 아래 설명(옛 카드)
one('<canvas id="catRevChart"></canvas>\n    </div>\n', '<canvas id="catRevChart"></canvas>\n    </div>\n'
    '    <div class="yoy-footnote" style="margin-top:8px;">매출은 기계·동력·에너지 판매 + 금융 부문 수익이다. 2분기 매출 $20.5B는 회사 첫 분기 $20B 돌파다(보도자료). 2025년 4분기 영업이익률이 낮은 것은 관세로 늘어난 제조원가와 구조조정 비용 때문이고, 2026년 2분기 영업이익에는 IEEPA 관세 환급 예상분 $392M이 들어 있다(빼면 영업이익률 19.0%). 회사가 낸 IEEPA 관세는 약 $1.0B였고 그중 $392M만 환급으로 잡았다(10-Q).</div>\n')
''']


# ── 자동 카드(설계 D, 2026-10-11) — 분기마다 고치던 칸을 auto_card.py가 채운다. 부문 지도는 seg_map_propose2·3 제안(손 표와 숫자 일치 — 여러 축·나머지 줄) ──
AUTO = True
SEG_MAP = {
 "parts": [
  {
   "concepts": [
    "us-gaap:Revenues"
   ],
   "axis": "srt:ConsolidationItemsAxis",
   "extra": {
    "us-gaap:StatementBusinessSegmentsAxis": "cat:PowerEnergyMember"
   },
   "members": {
    "cat:OperatingSegmentsExcludingIntersegmentEliminationMember": [
     "동력·에너지(발전·엔진)",
     "#3498db"
    ]
   }
  },
  {
   "concepts": [
    "us-gaap:Revenues"
   ],
   "axis": "srt:ConsolidationItemsAxis",
   "extra": {
    "us-gaap:StatementBusinessSegmentsAxis": "cat:ResourceIndustriesMember"
   },
   "members": {
    "cat:OperatingSegmentsExcludingIntersegmentEliminationMember": [
     "광산 장비",
     "#e67e22"
    ]
   }
  },
  {
   "concepts": [
    "us-gaap:Revenues"
   ],
   "axis": "srt:ProductOrServiceAxis",
   "extra": {},
   "members": {
    "cat:FinancialProductsMember": [
     "금융(Cat Financial)",
     "#9b59b6"
    ]
   }
  },
  {
   "concepts": [
    "us-gaap:Revenues"
   ],
   "axis": "us-gaap:StatementBusinessSegmentsAxis",
   "extra": {
    "srt:ConsolidationItemsAxis": "cat:OperatingSegmentsExcludingIntersegmentEliminationMember"
   },
   "members": {
    "cat:ConstructionIndustriesMember": [
     "건설 장비",
     "#ffcd11"
    ]
   }
  }
 ]
}
# 손 문구 블록 정리: 화면 구조 고침만 남기고 분기 문장·날짜 박힌 치환·손 데이터 블록은 뺐다(자동 카드는 못 찾으면 건너뜀)
POST = []
