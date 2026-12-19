# ORCL(오라클) v2 카드 설정 — fill.py ORCL. 회계연도 5월 31일(Q1 FY27 = 2026-06~08). 시총 루트 카드 있음.
# 틀 시절 카드(루트 카드에서 손으로 옮긴 것)를 생성기로 다시 만들기 위해 지금 카드의 내용을 옮겼다(2026-10-05, 틀 통일 G4).
# 출처: SEC XBRL, Q1 FY2027 10-Q(2026-09-11), 실적 보도자료(Q2 FY26~Q1 FY27), 8-K(자본 조달 2/2, CFO 4/6, 엘리슨 매도 계획 취소 9/12), StockAnalysis(2026-10-01).
# 재현 모드: python3 v2/newcards/build.py ORCL --from-card (일봉·이동평균·백테스트는 지금 카드에서).
BUILD = {}
CIK = '0001341439'
CUR, YO, QO = '2026-08-31', '2025-08-31', '2026-05-31'
QLABEL, YL, QQL = 'Q1 FY27', 'Q1 FY26', 'Q4 FY26'
L8 = ['Q2 FY25', 'Q3 FY25', 'Q4 FY25', 'Q1 FY26', 'Q2 FY26', 'Q3 FY26', 'Q4 FY26', 'Q1 FY27']
RELEASE = {'rev': 19345, 'op': 6728, 'ni': 4760}   # Q1 FY27 손익(백만 달러) — 옛 카드 YoY 막대 $19.34B·$6.73B·$4.76B와 같다
VOTES, VERDICT = (1, 0, -2), '적정~고평가'
CO = 'Oracle'
S_ = 'https://www.sec.gov/Archives/edgar/data/1341439/'
SEC = S_
PR = {'q1': S_ + '000119312526387905/', 'q4': S_ + '000119312526265848/', 'q3': S_ + '000119312526100148/', 'q2': S_ + '000119312525314207/'}
PR_CUR = 'q1'
TENQ = S_ + '000119312526389274/orcl-20260831.htm'; TENQ_NAME = 'Q1 FY2027 10-Q'
LINKS = {'ellison': S_ + '000119312526389753/', 'cfo': S_ + '000119312526142939/', 'capital': S_ + '000119312526039344/'}
FAIRBAND_TITLE = ('id="orclFairBand" title="최근 1년 PER 25~75% 구간({FB[\'per_p25\']:.1f}~{FB[\'per_p75\']:.1f}배) × 최근 4분기 희석 EPS ${eps_ttm}(Q2 FY26 Ampere 매각 이익 포함, 10달러 단위 반올림). '
                  '주가가 1년 새 {-ch:.0f}% 내려 지금 PER이 그 구간 아래라 현재가가 범위보다 낮다. PER만으로 낸 범위라 판정과 따로 읽는다."')
HEADER_REQ_LABEL = '<span class="meta-label">현재가 요구 영업이익률 (최근 4분기 {pct(HIST[\'margin_now\'])})</span>'
OPM_RANGE, Y2 = (25, 40), (25, 40)
FCF_SUB = '영업현금흐름 ${ocf[cur] / 1e9:.1f}B − 설비투자 ${cap[cur] / 1e9:.1f}B'
CAPEX_SUB = '유형자산 취득(현금흐름표) · 1년 전 ${cap[yo] / 1e9:.1f}B'
STAT3 = ('R&amp;D (Q1 FY27)', '$2.40B', '매출의 12%')
NEXT = ('12월 중순 예상', '일정 · Q2 FY27 (회사 미확정)'); NEXT_OP = ('12월 중순', 'Q2 FY27 예상')
FY_ENDS, FY_LABEL = ('2026-05-31', '2025-05-31'), 'FY2026'
HEALTH_NOTE = ('차입금은 $125.3B(유동 $7.6B + 비유동 $117.7B)이고 현금은 $36.4B다. 1분기에 ATM으로 보통주 약 1.41억 주를 발행해 $19.9B를 조달했고, '
               '2026년 2월에는 의무전환 우선주 $5.0B를 발행했다. AI 데이터센터 투자로 1분기 설비투자가 ${cap[cur] / 1e9:.1f}B(1년 전 ${cap[yo] / 1e9:.1f}B)라 FCF가 음수다. '
               '부채비율 354%는 총부채 약 $236B(차입 $125B에 리스·이연수익 등 포함)가 자본 $67B의 3.5배라서다. 활동성은 5년 비교 이력이 부족해 판정하지 않는다.')
ACT_REASON = ''
YOY_EXTRA = 'FCF는 두 분기 모두 음수(설비투자가 영업현금흐름보다 큼) · '
QOQ_EXTRA = 'FCF는 두 분기 모두 음수 · '
SEG = [('클라우드(IaaS+SaaS)', 11607, '#c74634'), ('소프트웨어(라이선스·지원)', 5550, '#f0a87e'), ('서비스', 1414, '#94a3b8'), ('하드웨어', 774, '#64748b')]
SEG_ADJ = 0
SEG_TITLE = '매출 구성 — 사업별 매출'
SEG_NOTE = ('1년 전보다 클라우드 +62%(인프라 IaaS +121%, 애플리케이션 SaaS +10%), 소프트웨어 −3%, 서비스 +5%, 하드웨어 +15% · 남은 계약 잔고(RPO) $664B · '
            '출처: <a href="{PR[\'q1\']}" target="_blank" rel="noopener">Q1 FY2027 실적 보도자료 (SEC 8-K) →</a>')
CAPITAL = [('주식 발행 (Q1 FY27, ATM 약 1.41억 주 · 자사주 매입 없음)', '+$19.9B'),
           ('잔여 바이백 승인 한도 (2026.08.31 기준)', '$6.3B'),
           ('배당 (Q1 FY27 지급, 분기 $0.50)', '우선주 배당 $81M 별도', '$1.48B')]
CHECK_WHEN = '2026년 12월 중순 (예상) · Q2 FY27'
CHECK = ['회사 전망 — Q2 FY27 매출 +30~34%, 클라우드 +65~71%(달러), 비GAAP EPS $1.85~1.93. 연간 매출 $90B 이상',
         '설비투자(1분기 ${cap[cur] / 1e9:.1f}B)와 FCF(−${-fcf[cur] / 1e9:.1f}B)가 언제 다시 양수로 돌아오는지',
         'RPO $664B가 매출로 바뀌는 속도 — 1분기 데이터센터 850MW·GPU 30만 장 이상 인도',
         '추가 자금 조달(차입 $125.3B, ATM 주식 발행 완료) — 회사는 새 계약으로 조달 계획이 늘지 않는다고 했다']
NONOP_WHAT = '지분·장기투자'
PH = ['MSFT', 'IBM', 'CRM', 'CSCO', 'PLTR', 'AVGO']
PEER_FILE = None
CHART_CAP, SELF_CAP, CHART_NOTE = {}, {}, {}
CHART_TITLES = {'per': '소프트웨어·인프라 PER 비교', 'pbr': '소프트웨어·인프라 PBR 비교', 'psr': '소프트웨어·인프라 PSR 비교',
                'pcr': '소프트웨어·인프라 PCR(FCF) 비교 (ORCL은 FCF 음수)', 'evebitda': '소프트웨어·인프라 EV/EBITDA 비교'}
PEER_NAME_TITLE = '같은 IT 섹터 종목들보다 배수가 얼마나 낮은가. 높을수록 싸다.'
PEER_COMMENT = '카드 유니버스 IT 종목 대비 배수 순위'
FUND_ASOF_NOTE = 'Q1 FY27 10-Q (2026-09-11 공시)'
PREMISE = ('주가가 1년 새 {-ch:.0f}% 내려 PER {SM[\'PER\'][\'current\']:.1f}배·EV/EBITDA {SM[\'EV/EBITDA\'][\'current\']:.1f}배가 5년 중 가장 싼 쪽이다. '
           '자기 이력 {selfsc:.1f}점, 카드 유니버스 IT 안에서 {peersc:.1f}점으로 둘 다 싼 쪽이다(FCF 음수인 PCR은 0점). '
           '<strong>현금흐름 내재가치는 기본 ${DCF[\'base\']:.2f}로 현재가의 {DCF[\'base\'] / px * 100:.0f}%다</strong> — 1분기 설비투자 ${cap[cur] / 1e9:.1f}B처럼 매출보다 빠르게 느는 투자가 재투자로 잡혀서다(보수 시나리오는 음수).')
RISK = ('세 칸이 {sgn(VOTES[0])}·{sgn(VOTES[1])}·{sgn(VOTES[2])}{jo_ro(VOTES[2])} 갈려 합계 {TOTAL_TXT} “{VERDICT}”이다. 배수는 지금 이익으로 싸 보이고, '
        '현금흐름 모델은 지금 투자 속도가 이어진다는 가정에서 가치를 현재가의 {DCF[\'base\'] / px * 100:.0f}% 정도로 본다. '
        '현재가가 정당하려면 영업이익률이 {pct(DCF[\'requiredMargin\'])}여야 한다(최근 4분기 {pct(HIST[\'margin_now\'])}). '
        'PER {SM[\'PER\'][\'current\']:.1f}배는 Q2 FY26 Ampere 매각 이익($2.7B 세전)이 든 GAAP EPS 기준이다.')
FUND_TIP = ('부채비율 1점·차입금의존도 2점은 데이터센터 투자 차입($125.3B) 때문이고(활동성은 엔진이 쓰는 분기 재고·매출원가 이력이 5년에 못 미쳐 판정하지 않는다), '
            '영업이익률 30%대·순이익률이 수익성을 받친다.')
SELF_TIP = ('PER {SM[\'PER\'][\'current\']:.1f}배·EV/EBITDA {SM[\'EV/EBITDA\'][\'current\']:.1f}배는 5년 최저 근처다. PBR {SM[\'PBR\'][\'current\']:.1f}배도 최저 쪽인데, '
            '자본이 음수였던 2022년 무렵이 빠져 PBR 이력은 3.3년이고(FCF가 음수인 기간이 빠진 PCR 이력도 짧다) ATM 주식 발행($19.9B)으로 자본이 늘었다. PCR은 FCF 음수라 0점이다.')
PEER_TIP = ('같은 GICS 섹터(Information Technology) 카드 유니버스 안에서 배수 순위를 매긴 값이다.',
            '반도체·하드웨어가 많고 소프트웨어는 일부다. ORCL은 EV/EBITDA가 IT 24곳 중 세 번째로 싸고 PCR은 FCF 음수라 가장 비싼 쪽으로 셈한다.')
STORIES = ['5년 성장률의 절반(연 {pct(HIST[\'growth_5y\'] / 2)})에서 식고, 영업이익률이 5년 중앙값 {pct(HIST[\'margin_5y\'])}로 간다.',
           '5년 성장률(연 {pct(HIST[\'growth_5y\'])})에서 식고, 영업이익률이 최근 2년 중앙값 {pct(HIST[\'margin_2y\'])}로 간다.',
           '3년 성장률(연 {pct(HIST[\'growth_3y\'])})에서 식고, 최근 4분기 영업이익률 {pct(HIST[\'margin_now\'])}가 이어진다.']
DCF_NOTE = ''
NEWS_RANGE = '2025.12 ~ 2026.09'
NEWS = [
    ('neutral', '2026년 9월 12일 — 엘리슨 이사회 의장 주식 매도 계획 취소', '2026-09-14',
     '래리 엘리슨 이사회 의장 겸 CTO가 6월 22일 채택한 최대 5천만 주 매도 계획(10b5-1)을 취소, 계획에 따라 판 주식은 없었다', 'ellison', 'Oracle 공시 (SEC 8-K)'),
    ('', '2026년 9월 10일 장 마감 후 — Q1 FY2027 실적', '2026-09-11',
     '매출 $19.3B(+30%)·EPS $1.56(비GAAP $1.92) · 클라우드 인프라 +121% · RPO $664B · FCF −$5.4B · 연간 매출 $90B 이상 전망', 'q1', 'Oracle 실적 보도자료 (SEC 8-K)'),
    ('', '2026년 6월 10일 장 마감 후 — Q4 FY2026 실적', '2026-06-11',
     '매출 $19.2B(+21%)·EPS $1.45 · FY2026 매출 $67.4B(+17%)', 'q4', 'Oracle 실적 보도자료 (SEC 8-K)'),
    ('neutral', '2026년 4월 6일 — 새 CFO 선임', '2026-04-06',
     '힐러리 맥슨이 CFO로 합류', 'cfo', 'Oracle 공시 (SEC 8-K)'),
    ('', '2026년 3월 10일 장 마감 후 — Q3 FY2026 실적', '2026-03-11',
     '매출 $17.2B(+22%)·EPS $1.27 · 15년 만에 매출·비GAAP EPS 모두 20% 이상 성장 · RPO $553B', 'q3', 'Oracle 실적 보도자료 (SEC 8-K)'),
    ('neutral', '2026년 2월 2일 — 자본 조달 계약(ATM $20B·의무전환 우선주·사채 $25B)', '2026-02-02',
     '보통주 최대 $20B ATM 판매 계약, 6.50% 의무전환 우선주 발행 계약, 2월 4일 사채 $25B 발행 · 데이터센터 투자 자금', 'capital', 'Oracle 공시 (SEC 8-K)'),
    ('', '2025년 12월 10일 장 마감 후 — Q2 FY2026 실적', '2025-12-11',
     '매출 $16.1B(+14%)·EPS $2.10(Ampere 매각 이익 $2.7B 세전 포함) · RPO $523B(메타·엔비디아 등 새 계약)', 'q2', 'Oracle 실적 보도자료 (SEC 8-K)'),
]
SUMMARY = ('AI 클라우드 계약이 쌓이고 매출이 30%대로 빨라졌지만, 투자 자금 부담으로 주가는 1년 새 {-ch:.0f}% 내렸다', 'AI 투자·자금 조달',
           ['Q1 FY27 매출 $19.3B(+30%), 클라우드 인프라 +121%, 남은 계약 잔고 $664B였다.',
            '설비투자가 1분기 ${cap[cur] / 1e9:.1f}B로 늘어 FCF가 −${-fcf[cur] / 1e9:.1f}B였고, 차입 $125.3B에 ATM 주식 $19.9B·의무전환 우선주 $5.0B를 더 조달했다.',
            '주가는 2025년 9월 10일 고점(종가 $328) 뒤 2026년 7월 $115까지 내렸다가 ${px:.0f}이다. 회사는 연간 매출 $90B 이상, 비GAAP EPS $8.10을 전망한다.'],
           '배수는 5년 중 싼 쪽이지만, 현금흐름 모델로는 지금 투자 속도에서 가치가 거의 남지 않는다.',
           'Q2 FY27 실적(12월 중순 예상)의 클라우드 성장(전망 +65~71%)과 설비투자·FCF.')
BULL = [('성장', 'Q1 FY27 매출 +30%, 클라우드 인프라 +121%, RPO $664B.'),
        ('배수', 'PER {SM[\'PER\'][\'current\']:.1f}배·EV/EBITDA {SM[\'EV/EBITDA\'][\'current\']:.1f}배로 5년 최저 근처.'),
        ('전망', '연간 매출 $90B 이상, 비GAAP EPS $8.10.')]
BEAR = [('현금', '1분기 설비투자 ${cap[cur] / 1e9:.1f}B, FCF −${-fcf[cur] / 1e9:.1f}B.'),
        ('부채', '차입금 $125.3B, 주식·우선주 발행으로 희석.'),
        ('내재가치', '현금흐름 모델 기본 ${DCF[\'base\']:.2f}(보수 시나리오 음수).')]
ANALYST = {'rating': 'Strong Buy', 'n': 43, 'nt': 36, 'mean': 204.56, 'median': 205, 'low': 100, 'high': 400, 'sb': 30, 'b': 7, 'h': 5, 's': 0, 'ss': 1}
ANALYST_ASOF = '2026-12-19'
REV_FOOTNOTE = ('회계연도는 5월 31일에 끝난다(Q1 FY27 = 2026년 6~8월). Q2 FY26 순이익 $6.1B에는 Ampere 지분 매각 이익 $2.7B(세전)가 들어 있다. '
                'SEC 데이터의 FY2021·FY2022 4분기 매출 태그 오류(연간 값이 분기 기간으로 태깅)는 엔진에서 걸러 냈다.')

# 카드 한정 패치(fill.py 끝에서 exec) — 틀 시절 카드에 있던 내용을 같은 자리에 되살린다.
POST = [r'''
# 보도자료 링크 글자: 옛 카드는 회계연도 네 자리(Q1 FY2027)
h = h.replace(f"{C.CO} {QL} 실적 보도자료 (SEC 8-K) →", f"{C.CO} Q1 FY2027 실적 보도자료 (SEC 8-K) →")
# 분기 차트 아래 설명(회계연도·Ampere·태그 오류)
one(f'<canvas id="{t}RevChart"></canvas>\n    </div>\n', f'<canvas id="{t}RevChart"></canvas>\n    </div>\n'
    f'    <div class="yoy-footnote" style="margin-top:8px;">{C.REV_FOOTNOTE}</div>\n')
# FCF 음수 표기: "$-5.4B" 대신 "−$5.4B"
one(f'<div class="stat-value">${r1(fcf[cur])}B</div>', f'<div class="stat-value">−${-r1(fcf[cur]):.1f}B</div>')
# QoQ 각주에도 FCF 음수 설명(옛 카드)
one(f"vs {C.QO.replace('-', '.')}({C.QQL}) · GAAP 기준 · FCF는 영업현금흐름 − 설비투자 · <a", f"vs {C.QO.replace('-', '.')}({C.QQL}) · GAAP 기준 · FCF는 영업현금흐름 − 설비투자 · " + C.QOQ_EXTRA + "<a")
# 총자산증가율 메모: 늘어난 이유(옛 카드)
one("(전년 $168.4B) · 연간 지표</span>", "(전년 $168.4B) · 데이터센터 투자 · 연간 지표</span>")
''']


# ── 자동 카드(설계 D, 2026-10-11) — 분기마다 고치던 칸을 auto_card.py가 채운다. 부문 지도는 seg_map_propose2·3 제안(손 표와 숫자 일치 — 여러 축·나머지 줄) ──
AUTO = True
SEG_MAP = {
 "parts": [
  {
   "concepts": [
    "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax"
   ],
   "axis": "us-gaap:StatementBusinessSegmentsAxis",
   "extra": {
    "srt:ConsolidationItemsAxis": "us-gaap:OperatingSegmentsMember"
   },
   "members": {
    "orcl:ServicesBusinessMember": [
     "서비스",
     "#94a3b8"
    ],
    "orcl:HardwareBusinessMember": [
     "하드웨어",
     "#64748b"
    ]
   }
  },
  {
   "concepts": [
    "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax"
   ],
   "axis": "srt:ProductOrServiceAxis",
   "extra": {},
   "members": {
    "orcl:CloudRevenuesMember": [
     "클라우드(IaaS+SaaS)",
     "#c74634"
    ],
    "orcl:SoftwareRevenuesMember": [
     "소프트웨어(라이선스·지원)",
     "#f0a87e"
    ]
   }
  }
 ]
}
# 손 문구 블록 정리: 화면 구조 고침만 남기고 분기 문장·날짜 박힌 치환·손 데이터 블록은 뺐다(자동 카드는 못 찾으면 건너뜀)
POST = ['# FCF 음수 표기: "$-5.4B" 대신 "−$5.4B"\none(f\'<div class="stat-value">${r1(fcf[cur])}B</div>\', f\'<div class="stat-value">−${-r1(fcf[cur]):.1f}B</div>\')']
