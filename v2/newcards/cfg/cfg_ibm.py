# IBM v2 카드 설정 — fill.py IBM. 회계연도 12월 31일. 시총 루트 카드 있음.
# 틀 시절 카드(루트 카드에서 손으로 옮긴 것)를 생성기로 다시 만들기 위해 지금 카드의 내용을 옮겼다(2026-10-05, 틀 통일 G4).
# 출처: SEC XBRL, Q2 2026 10-Q(2026-07-23), 실적 보도자료(Q3 2025~Q2 2026), 8-K(양자 투자 5/28, 예비 실적 서한 7/14), StockAnalysis(2026-10-01).
# 분사 종목(2021-11 Kyndryl, RESTATED_LATEST — GE 방식): 자기 이력 창 2022-02-22부터, 현금흐름 이력도 분사 뒤(약 4.5년).
# 손익계산서에 영업이익 줄이 없어 영업이익 = 매출총이익 − 판관비 − R&D(엔진 합성). 2025년 4분기 세무조사 종결 법인세 혜택 $1.47B는 PER·세율에서 뺀다.
# 재현 모드: python3 v2/newcards/build.py IBM --from-card (일봉·이동평균·백테스트는 지금 카드에서).
BUILD = {'eps_tag': 'IncomeLossFromContinuingOperationsPerDilutedShare,EarningsPerShareDiluted'}   # 분사 종목 — 계속사업 희석 EPS 우선(카드 EPS 파일과 같다; 기본 태그면 2021~2026 EPS가 달라 자기 이력 61.7 → 60.4)
CIK = '0000051143'
CUR, YO, QO = '2026-06-30', '2025-06-30', '2026-03-31'
QLABEL, YL, QQL = 'Q2 2026', 'Q2 2025', 'Q1 2026'
L8 = ['Q3 2024', 'Q4 2024', 'Q1 2025', 'Q2 2025', 'Q3 2025', 'Q4 2025', 'Q1 2026', 'Q2 2026']
RELEASE = {'rev': 17162, 'op': 2615, 'ni': 2165}   # Q2 2026(백만 달러) — 매출·순이익은 보도자료, 영업이익은 합성값. 옛 카드 YoY 막대 $17.16B·$2.62B·$2.17B와 같다
VOTES, VERDICT = (-1, 1, -2), '적정~고평가'
CO = 'IBM'
S_ = 'https://www.sec.gov/Archives/edgar/data/51143/'
SEC = S_
PR = {'q2': S_ + '000005114326000077/ibm-20260722xex991.htm', 'q1': S_ + '000005114326000036/ibm-20260422xex991.htm',
      'q4': S_ + '000005114326000004/ibm-20260128xex991.htm', 'q3': S_ + '000005114325000061/ibm-20251022xex991.htm'}
PR_CUR = 'q2'
TENQ = S_ + '000005114326000078/ibm-20260630.htm'; TENQ_NAME = 'Q2 2026 10-Q'
LINKS = {'prelim': S_ + '000005114326000070/ibm-20260714xex991.htm', 'quantum': S_ + '000005114326000047/ibm-20260528.htm'}
FAIRBAND_TITLE = ('id="ibmFairBand" title="최근 1년 PER 25~75% 구간({FB[\'per_p25\']:.1f}~{FB[\'per_p75\']:.1f}배) × 최근 4분기 희석 EPS ${eps_ttm}'
                  '(회사가 밝힌 2025년 4분기 세무조사 종결 법인세 혜택 $1.47B를 뺀 값, 10달러 단위 반올림). PER만으로 낸 범위라 판정과 따로 읽는다."')
HEADER_REQ_LABEL = '<span class="meta-label">현재가 요구 영업이익률 (최근 4분기 {pct(HIST[\'margin_now\'])})</span>'
OPM_RANGE, Y2 = (0, 25), (0, 25)
FCF_SUB = '영업현금흐름 − 유형자산 취득 · 회사 FCF $2.5B(금융 채권 제외 정의)'
CAPEX_SUB = '유형자산 취득(현금흐름표)'
STAT3 = ('R&amp;D (Q2 2026)', '$2.31B', '연구개발 · 매출의 13.5%')
NEXT = ('10월 하순 예상', '일정 · Q3 2026 (회사 미확정)'); NEXT_OP = ('10월 하순', 'Q3 2026 예상')
FY_ENDS, FY_LABEL = ('2025-12-31', '2024-12-31'), 'FY2025'
HEALTH_NOTE = ('차입금 $62.0B 가운데 $13.0B는 고객 금융(IBM 파이낸싱) 부문 몫이다 — 카드는 규칙대로 총차입금을 쓴다(빼면 주당 약 $14 차이, 판정 불변). '
               '현금·시장성 증권은 $8.2B로 연초보다 $6.3B 줄었다(올해 인수에 $10.5B, Confluent 3월 종결). 유동비율이 낮은 것은 이연수익 $16.2B가 유동부채에 있어서다. '
               '이자보상배율은 2분기 합성 영업이익 ÷ 이자비용 $486M이다.')
ACT_REASON = ''
YOY_EXTRA = ''
SEG = [('소프트웨어', 7761, '#0f6eb4'), ('컨설팅', 5327, '#5aa9e6'), ('인프라', 3835, '#94a3b8'), ('금융·기타', 238, '#f0c040')]
SEG_ADJ = 1   # 부문 합 17,161 — 보고 매출 17,162와 반올림으로 $1M 차이(옛 카드 도넛 그대로)
SEG_TITLE = '매출 구성 — 부문별 매출'
SEG_NOTE = ('1년 전보다 소프트웨어 +5%(Red Hat +11%·데이터 +19%·거래처리 −8%), 컨설팅 0%, 인프라 −7%(IBM Z −42%·분산 인프라 +37%) · '
            '금융·기타는 금융 $0.19B + 기타 $0.05B · 부문 합은 반올림으로 총매출과 $1M 다르다 · '
            '출처: <a href="{PR[\'q2\']}" target="_blank" rel="noopener">Q2 2026 실적 보도자료 (SEC 8-K) →</a>')
CAPITAL = [('자사주 매입 (Q2 2026, 없음)', '$0'),
           ('인수 (올해 상반기, Confluent 등)', '$10.5B'),
           ('배당 (Q2 2026 지급)', '분기 주당 $1.69', '$1.6B')]
CHECK_WHEN = '2026년 10월 하순 (예상) · Q3 2026'
CHECK = ['7월에 낮춘 연간 전망 — 고정환율 매출 +4~5%, FCF 약 $1B 증가',
         '2분기에 놓친 대형 거래가 3분기에 닫히는지와 소프트웨어 거래처리(−8%)',
         '메인프레임(IBM Z −42%) 신제품 주기 뒤 인프라 감소 폭',
         'Confluent 통합과 인수로 줄어든 현금($8.2B)·늘어난 차입금($62.0B)']
NONOP_WHAT = '지분·장기투자'
PH = ['ORCL', 'CSCO', 'MSFT', 'DELL', 'CRM', 'ANET']
PEER_FILE = None
CHART_CAP, SELF_CAP, CHART_NOTE = {}, {}, {}
CHART_TITLES = {'per': '소프트웨어·IT 서비스·하드웨어 6곳 PER 비교 (점수는 IT 카드 유니버스 기준)', 'pbr': '소프트웨어·IT 서비스 PBR 비교',
                'psr': '소프트웨어·IT 서비스 PSR 비교', 'pcr': '소프트웨어·IT 서비스 PCR(FCF) 비교', 'evebitda': '소프트웨어·IT 서비스 EV/EBITDA 비교'}
PEER_NAME_TITLE = '같은 IT 섹터 종목들보다 배수가 얼마나 낮은가. 높을수록 싸다.'
PEER_COMMENT = '카드 유니버스 IT 종목 대비 배수 순위'
FUND_ASOF_NOTE = 'Q2 2026 10-Q (2026-07-23 공시)'
GROWTH_SPAN = '분사 뒤 약 4.5년'   # 현금흐름 역산 설명의 "지난 5년"(분사 뒤 이력)
PREMISE = ('자기 이력(Kyndryl 분사 뒤 2022-02부터)에서 PER {SM[\'PER\'][\'current\']:.1f}배(회사가 밝힌 세무조사 종결 세금 혜택 $1.47B를 뺀 EPS 기준)·PBR {SM[\'PBR\'][\'current\']:.1f}배는 싼 쪽, '
           'PSR·PCR·EV/EBITDA는 중간이라 {selfsc:.1f}점(중간)이다. 카드 유니버스 IT 안에서는 다섯 배수 모두 가장 싼 쪽이라 {peersc:.1f}점(싸다)이다. '
           '<strong>현금흐름 내재가치(기본 ${DCF[\'base\']:.0f})는 현재가의 {DCF[\'base\'] / px * 100:.0f}%</strong>다.')
RISK = ('세 칸이 {sgn(VOTES[0])}·{sgn(VOTES[1])}·{sgn(VOTES[2])}{jo_ro(VOTES[2])} 합계 {TOTAL_TXT} “{VERDICT}”다. 합성 영업이익률이 최근 4분기 {pct(HIST[\'margin_now\'])}, '
        '성장률이 분사 뒤 약 4.5년 연 {pct(HIST[\'growth_5y\'])}라, 현재가를 설명하려면 영업이익률이 {pct(DCF[\'requiredMargin\'])}여야 한다. '
        '차입금 $62.0B(금융 부문 $13.0B 포함)가 주주 몫을 줄인다. 세율은 회사가 밝힌 세무조사 종결 법인세 혜택 $1.47B를 뺀 최근 4분기 실효세율 11.5%다.')
FUND_TIP = '부채비율 1점은 차입금 $62.0B(금융 부문 포함)와 이연수익 때문이다. 영업이익은 손익계산서에 줄이 없어 매출총이익 − 판관비 − R&D로 계산했다.'
SELF_TIP = ('Kyndryl 분사(2021-11) 뒤 이력(2022-02~)만 쓴다. PER {SM[\'PER\'][\'current\']:.1f}배(일회성 세금 혜택 제외)는 이력 중앙값 {SM[\'PER\'][\'median\']:.1f}배보다 낮다 — '
            '2024년 3·4분기 연금 정산 비용($2.7B·$0.4B)으로 GAAP EPS가 작았던 구간이 중앙값을 높였다.')
PEER_TIP = ('같은 GICS 섹터(Information Technology) 안에서 배수 순위를 매긴 값이다.',
            '회계 기준이 다른 종목(IFRS)과 사업모델이 다른 종목(파운드리)이 섞여 있다.')
STORIES = ['분사 뒤 약 4.5년 성장률의 절반(연 {pct(HIST[\'growth_5y\'] / 2)})이 영구성장률 2.5%보다 낮아 5년 내내 2.5%로 두고, 영업이익률이 이력 중앙값 {pct(HIST[\'margin_5y\'])}로 간다.',
           '분사 뒤 약 4.5년 성장률(연 {pct(HIST[\'growth_5y\'])})에서 식고, 영업이익률이 최근 2년 중앙값 {pct(HIST[\'margin_2y\'])}로 간다.',
           '3년 성장률(연 {pct(HIST[\'growth_3y\'])})에서 식고, 최근 4분기 영업이익률 {pct(HIST[\'margin_now\'])}가 이어진다.']
DCF_NOTE = ''
NEWS_RANGE = '2025.10 ~ 2026.07'
NEWS = [
    ('', '2026년 7월 22일 장 마감 후 — Q2 2026 실적', '2026-07-23',
     '매출 $17.2B(+1%)·EPS $2.27 · 연간 매출 전망 고정환율 +4~5%로 조정, FCF 약 $1B 증가 유지', 'q2', 'IBM 실적 보도자료 (SEC 8-K)'),
    ('', '2026년 7월 14일 개장 전 — 2분기 예비 실적 서한', '2026-07-14',
     '소프트웨어·인프라 부진을 미리 밝힘 — 메인프레임과 거래처리 소프트웨어 약세, 대형 거래 지연', 'prelim', 'IBM 투자자 서한 (SEC 8-K)'),
    ('neutral', '2026년 5월 28일 개장 전 — 양자 컴퓨팅 투자 계획', '2026-05-28',
     '앞으로 5년간 양자에 $10B 넘게 투자, 2029년 대규모 오류 허용 양자 컴퓨터 목표', 'quantum', 'IBM 공시 (SEC 8-K)'),
    ('', '2026년 4월 22일 장 마감 후 — Q1 2026 실적', '2026-04-23',
     '매출 $15.9B(+9%)·EPS $1.28 · 3월 Confluent 인수 종결', 'q1', 'IBM 실적 보도자료 (SEC 8-K)'),
    ('', '2026년 1월 28일 장 마감 후 — Q4 2025 실적', '2026-01-29',
     '매출 $19.7B(+12%)·EPS $5.86(세무조사 종결 법인세 혜택 포함)', 'q4', 'IBM 실적 보도자료 (SEC 8-K)'),
    ('', '2025년 10월 22일 장 마감 후 — Q3 2025 실적', '2025-10-23',
     '매출 $16.3B(+9%)·EPS $1.84(H.R. 1 시행에 따른 일회성 법인세 비용 포함)', 'q3', 'IBM 실적 보도자료 (SEC 8-K)'),
]
SUMMARY = ('소프트웨어는 성장하지만 메인프레임 주기가 꺾이고 2분기 대형 거래가 밀려, 주가는 1년 새 {CH_TXT}', '저성장·싼 배수',
           ['2분기 매출 $17.2B(+1%)로 소프트웨어 +5%, 컨설팅 0%, 인프라 −7%(IBM Z −42%)였다.',
            '7월 14일 예비 실적으로 부진을 먼저 알렸고, 연간 매출 전망을 고정환율 +4~5%로 바꿨다.',
            '올해 Confluent 등 인수에 $10.5B를 써 현금이 줄고 차입금이 $62.0B가 됐다. 배당은 분기 $1.69를 이어 간다.'],
           '배수는 IT 종목 가운데 가장 싼 쪽이지만, 합성 영업이익률 {pct(HIST[\'margin_now\'])}와 연 {pct(HIST[\'growth_5y\'])} 성장으로는 현금흐름 모델이 현재가의 {DCF[\'base\'] / px * 100:.0f}%만 설명한다.',
           'Q3 2026 실적(10월 하순 예상)에서 밀린 거래가 닫히는지와 소프트웨어 성장률.')
BULL = [('소프트웨어', '2분기 소프트웨어 +5%(Red Hat +11%·데이터 +19%), 매출의 45%.'),
        ('배수', 'PER {SM[\'PER\'][\'current\']:.1f}배(일회성 세금 혜택 제외) — IT 카드 유니버스에서 가장 싼 쪽.'),
        ('배당', '분기 $1.69, 1916년부터 해마다 배당.')]
BEAR = [('성장', '2분기 매출 +1%, IBM Z −42%·거래처리 소프트웨어 −8%.'),
        ('부채', '차입금 $62.0B, 현금 $8.2B — 올해 인수에 $10.5B.'),
        ('밸류', '현금흐름 기본 ${DCF[\'base\']:.0f} — 합성 영업이익률 {pct(HIST[\'margin_now\'])}로는 현재가를 설명하지 못한다.')]
ANALYST = {'rating': 'Buy', 'n': 26, 'nt': 25, 'mean': 276.88, 'median': 275, 'low': 191, 'high': 375, 'sb': 10, 'b': 3, 'h': 11, 's': 1, 'ss': 1}
ANALYST_ASOF = '2026-12-05'
REV_FOOTNOTE = ('손익계산서에 영업이익 줄이 없어 영업이익은 매출총이익 − 판관비 − R&amp;D로 계산했다(지식재산·주문 개발 수익과 기타 수익은 회사 고유 항목이라 뺐다 — '
                '2분기 $0.17B·$0.19B). 2025년 4분기 순이익 $5.6B에는 세무조사 종결에 따른 법인세 혜택이 들어 있다.')
SELF_SPAN_TITLE = '분사 뒤'   # 자기 이력 카드 제목(옛 카드). fill.py SELF_SPAN은 틀 문장이 바뀌어(E13) 멈춘다 — POST로 같은 세 자리를 고친다

# 카드 한정 패치(fill.py 끝에서 exec) — 틀 시절 카드에 있던 내용을 같은 자리에 되살린다.
POST = [r'''
# 분기 차트 아래 설명(합성 영업이익·세무조사 혜택)
one(f'<canvas id="{t}RevChart"></canvas>\n    </div>\n', f'<canvas id="{t}RevChart"></canvas>\n    </div>\n'
    f'    <div class="yoy-footnote" style="margin-top:8px;">{C.REV_FOOTNOTE}</div>\n')
# 자기 이력 = 분사 뒤(옛 카드의 세 자리 — 카드 제목, 점수 이름 툴팁, 점수 설명 첫 줄)
one('<div class="card-title">배수별 자기 5년 위치</div>', f'<div class="card-title">배수별 자기 이력 위치 ({C.SELF_SPAN_TITLE})</div>')
one(f'title="지난 5년 {T} 자신의 배수보다', f'title="Kyndryl 분사 뒤(2022-02~) {T} 자신의 배수보다')
one('`이 종목 자신의 5년 배수 분포에서 지금과 배수가', '`분사 뒤(2022-02~) 이 종목 자신의 배수 분포에서 지금과 배수가')
# GROWTH_SPAN 뒤 배수 문장: 옛 카드 표현
h = h.replace(f"필요해 {C.GROWTH_SPAN}의 3배", "필요해 분사 뒤 성장의 3배").replace(f"필요해 {C.GROWTH_SPAN} 실제의 3배", "필요해 분사 뒤 실제의 3배")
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
    "us-gaap:StatementBusinessSegmentsAxis": "ibm:ConsultingMember"
   },
   "members": {
    "us-gaap:OperatingSegmentsMember": [
     "컨설팅",
     "#5aa9e6"
    ]
   }
  },
  {
   "concepts": [
    "us-gaap:Revenues"
   ],
   "axis": "srt:ConsolidationItemsAxis",
   "extra": {
    "us-gaap:StatementBusinessSegmentsAxis": "ibm:SoftwareMember"
   },
   "members": {
    "us-gaap:OperatingSegmentsMember": [
     "소프트웨어",
     "#0f6eb4"
    ]
   }
  },
  {
   "concepts": [
    "us-gaap:Revenues"
   ],
   "axis": "us-gaap:StatementBusinessSegmentsAxis",
   "extra": {
    "srt:ConsolidationItemsAxis": "us-gaap:OperatingSegmentsMember"
   },
   "members": {
    "ibm:InfrastructureMember": [
     "인프라",
     "#94a3b8"
    ]
   }
  }
 ],
 "remainder": [
  "금융·기타",
  "#f0c040",
  0.0139
 ]
}
# 손 문구 블록 정리: 화면 구조 고침만 남기고 분기 문장·날짜 박힌 치환·손 데이터 블록은 뺐다(자동 카드는 못 찾으면 건너뜀)
POST = ['# 자기 이력 = 분사 뒤(옛 카드의 세 자리 — 카드 제목, 점수 이름 툴팁, 점수 설명 첫 줄)\none(\'<div class="card-title">배수별 자기 5년 위치</div>\', f\'<div class="card-title">배수별 자기 이력 위치 ({C.SELF_SPAN_TITLE})</div>\')\none(f\'title="지난 5년 {T} 자신의 배수보다\', f\'title="Kyndryl 분사 뒤(2022-02~) {T} 자신의 배수보다\')\none(\'`이 종목 자신의 5년 배수 분포에서 지금과 배수가\', \'`분사 뒤(2022-02~) 이 종목 자신의 배수 분포에서 지금과 배수가\')', '# GROWTH_SPAN 뒤 배수 문장: 옛 카드 표현\nh = h.replace(f"필요해 {C.GROWTH_SPAN}의 3배", "필요해 분사 뒤 성장의 3배").replace(f"필요해 {C.GROWTH_SPAN} 실제의 3배", "필요해 분사 뒤 실제의 3배")']
