# XOM(엑손모빌) v2 카드 설정 — fill.py XOM. 회계연도 12월 31일. 루트 카드 있음.
# 틀 시절 카드(2026-09 루트 카드에서 손으로 옮긴 것)를 생성기로 다시 만들기 위해 지금 카드의 내용을 옮겼다(2026-10-05, 틀 통일).
# 출처: SEC XBRL(2분기 10-Q는 companyfacts 지연 — 인라인 XBRL 보충), Q2 2026 10-Q(2026-08-03), 실적 보도자료(Q3 2025~Q2 2026 — Q2는 새 지주사 CIK 2115436),
# 8-K(중동 영향 4/8, 주총 5/27, 텍사스 지주사 재편 7/1), StockAnalysis(2026-09-29).
# 엔진: 영업이익 줄이 없어 DERIVED_OPINC(세전이익 + 이자비용), 차입금 DebtCurrent + LongTermDebtAndCapitalLeaseObligations, 단기투자 없음 — build_multiple_history.
# 재현 모드: python3 v2/newcards/build.py XOM --from-card (마지막 종가 2026-09-25).
BUILD = {'overlay': True, 'sum_tags': True}   # companyfacts에 2분기 10-Q가 없다(인라인 XBRL 보충) · 재고 = 두 태그 합(financials_sum_tags, InventoryNet은 2012년에 멈춤)
CIK = '0002115436'   # 2026-07-01 지주사 재편(ExxonMobil Holdings). 옛 CIK 0000034088의 2026-06-30 이전 행은 overlay로 이어 붙였다(adapters/predecessor_facts.py, 2026-12-10)
CUR, YO, QO = '2026-06-30', '2025-06-30', '2026-03-31'
QLABEL, YL, QQL = 'Q2 2026', 'Q2 2025', 'Q1 2026'
L8 = ['Q3 2024', 'Q4 2024', 'Q1 2025', 'Q2 2025', 'Q3 2025', 'Q4 2025', 'Q1 2026', 'Q2 2026']
RELEASE = {'op': 19651}   # 10-Q: 세전 19,424 + 이자 227
VOTES, VERDICT = (-1, 0, -1), '적정~고평가'
CO = 'ExxonMobil'
S_ = 'https://www.sec.gov/Archives/edgar/data/34088/'
SEC = S_
PR = {'q2': 'https://www.sec.gov/Archives/edgar/data/2115436/000211543626000006/livef8k2q26991.htm',   # 7/1 재편 뒤 새 지주사(ExxonMobil Holdings) CIK
      'q1': S_ + '000003408826000065/livef8k1q26991.htm', 'q4': S_ + '000003408826000033/livef8k4q25991.htm', 'q3': S_ + '000003408825000059/livef8k3q25991.htm'}
PR_CUR = 'q2'
TENQ = S_ + '000003408826000093/xom-20260630.htm'; TENQ_NAME = 'Q2 2026 10-Q'
LINKS = {'holdco': S_ + '000119312526291986/d70995d8k.htm', 'agm': S_ + '000003408826000078/xom-20260527.htm',
         'mideast': S_ + '000003408826000056/f8k1q992040826.htm'}
FAIRBAND_TITLE = 'id="xomFairBand"'   # 옛 카드는 밴드 툴팁이 없었다
HEADER_REQ_LABEL = '<span class="meta-label">현재가 요구 성장 (5년 · 실제 3년 연 {pct(HIST[\'growth_3y\']).replace(\'-\', \'−\')})</span>'
OPM_RANGE, Y2 = (5, 25), (0, 25)
FCF_SUB = '영업현금흐름 − 설비투자'
CAPEX_SUB = '유형자산 취득(현금흐름표)'
STAT3 = ('R&amp;D (Q2 2026)', '해당 없음', '분기 연구개발비를 따로 공시하지 않는다')
NEXT = ('10월 말 예상', '일정 · Q3 2026 (회사 미확정)'); NEXT_OP = ('10월 말', 'Q3 2026 예상')
FY_ENDS, FY_LABEL = ('2025-12-31', '2024-12-31'), '2025년'
HEALTH_NOTE = ('유동비율 113.5%, 재고(원유·제품 $22.4B + 자재 $3.2B)를 뺀 당좌비율 84.7%다. 차입금은 ${b[\'debt\'] / 1e9:.1f}B(단기 차입 $10.1B 포함), 현금은 ${b[\'cash\'] / 1e9:.1f}B다. '
               '2분기 받을어음·미수채권($60.6B, 연초 $44.6B)과 매입채무·미지급금($74.5B, 연초 $60.9B)이 함께 늘었다. '
               '2분기 이자보상배율은 합성 영업이익 ${op[cur] / 1e9:.1f}B ÷ 이자비용 $0.23B다.')
ACT_REASON = '매출원가 줄이 없어(원유·제품 매입·생산비를 회사 고유 항목으로 낸다) 재고·지급 회전을 계산하지 않는다(해당 없음)'
YOY_EXTRA = ''   # 두 각주 모두 같은 꼬리 — POST에서 넣는다
SEG = [('에너지 제품(정제·연료)', 89608, '#e31937'), ('업스트림(원유·가스)', 12680, '#0c479d'), ('화학 제품', 6887, '#3498db'), ('특수 제품(윤활유 등)', 5328, '#f7b600')]
SEG_ADJ = 1514   # 손익계산서 총수익 116,017(지분법 이익·기타 수익 포함) − 네 부문 외부 판매 합 114,503
SEG_TITLE = '매출 구성 — 부문별 외부 판매'
SEG_NOTE = ('판매는 정제 연료가 대부분이지만 이익은 업스트림이 가장 크다 · 2분기 부문 이익(GAAP) 업스트림 $7.9B, 에너지 제품 $5.5B, 화학 $1.1B, 특수 $1.0B, 기업·금융 −$1.0B · '
            '출처: <a href="{TENQ}" target="_blank" rel="noopener">Q2 2026 10-Q 부문 주석 (SEC) →</a>')
CAPITAL = [('자사주 매입 (Q2 2026)', '$5.1B'),
           ('2026년 자사주 계획 $20B 중 남은 몫 (상반기 $10.0B 매입)', '약 $10.0B'),
           ('배당 (Q2 2026)', '분기 $1.03(2025년 4분기 4% 인상)', '$4.3B')]
CHECK_WHEN = '2026년 10월 말 (예상) · Q3 2026'
CHECK = ['중동 차질(카타르 LNG 2개 트레인 피해, 중동은 생산의 약 20%)의 회복 여부와 생산량(2분기 4,514 koebd)',
         '파생상품 타이밍 효과가 다시 이익을 흔드는지(1분기 −$3.9B, 2분기 +$2.5B 되돌림)와 일회성 손실(2분기 −$2.6B)',
         '가이아나 5번째 FPSO의 4분기 가동 일정(용량 +250 kbd)과 퍼미안 생산 기록 행진',
         '2026년 자사주 $20B 계획 중 하반기 $10.0B 집행과 연간 설비투자 $27~29B 범위']
NONOP_WHAT = '지분·장기투자'
PH = ['CVX', 'COP', 'EOG', 'OXY', 'SLB', 'PSX']
PEER_FILE = 'peer_universe/energy.json'
CHART_CAP, SELF_CAP, CHART_NOTE = {}, {}, {}
CHART_TITLES = {'per': '석유 메이저·E&P PER 비교', 'pbr': '석유 메이저·E&P PBR 비교', 'psr': '석유 메이저·E&P PSR 비교',
                'pcr': '석유 메이저·E&P PCR(FCF) 비교', 'evebitda': '석유 메이저·E&P EV/EBITDA 비교'}
PEER_NAME_TITLE = 'S&amp;P500 에너지 21종목보다 배수가 얼마나 낮은가. 높을수록 싸다.'
PEER_COMMENT = 'S&P500 에너지 21종목 대비 배수 순위 (v2/peer_universe/energy.json)'
FUND_ASOF_NOTE = 'Q2 2026 10-Q (2026-08-03 공시)'
# 분기 차트·YoY·QoQ의 매출은 옛 카드처럼 손익계산서 총수익("Total revenues and other income", Revenues 태그 — 지분법 이익·기타 수익 포함).
# 엔진(현금흐름·PSR)은 판매 매출을 쓴다.
PRE = [r'''
rev = q(['Revenues'])
''']
PREMISE = ('다섯 배수 모두 자기 5년 이력의 비싼 쪽(상위 {100 - max(v_[\'percentile\'] for v_ in SM.values()):.0f}~{100 - min(v_[\'percentile\'] for v_ in SM.values()):.0f}%)이라 {selfsc:.1f}점이고, S&P500 에너지 21종목 안에서는 중간({peersc:.1f}점)이다. '
           '<strong>현금흐름 내재가치(기본 ${DCF[\'base\']:.0f})는 현재가의 {DCF[\'base\'] / px * 100:.0f}%</strong>다. '
           '기본 시나리오는 매출이 5년 속도(연 {pct(HIST[\'growth_5y\'])})에서 식고 영업이익률이 최근 {pct(HIST[\'margin_now\'])}에서 2년 중앙값 {pct(HIST[\'margin_2y\'])}로 가는 가정인데, 그래도 현재가에 못 미친다.')
RISK = ('현재가가 정당하려면 5년 매출 성장이 연 <strong data-vs="req">{pct(DCF[\'requiredGrowth\'])}</strong>여야 한다(실제 5년 연 {pct(HIST[\'growth_5y\'])}, 3년 연 {pct(HIST[\'growth_3y\']).replace(\'-\', \'−\')}). '
        '최근 4분기에는 손상·충당금 등 회사가 밝힌 일회성 손실(세후 $4.6B)이 들어 있어 마진이 낮게 잡혔다. '
        '기본(${DCF[\'base\']:.2f})이 보수(${DCF[\'low\']:.2f})·낙관(${DCF[\'high\']:.2f})보다 높은 것은 최근 1년 매출/자본이 상한 10에 걸렸기 때문이다. '
        '최근 4분기 매출이 1년 전보다 $30.7B 늘었는데($338.1B → $368.8B), 설비투자 − 감가상각은 −$0.5B이고 운전자본이 $3.5B 늘어 순투자는 약 $3.0B다. '
        '운전자본 증가분에는 단기 차입(재무상태표 "notes and loans payable") $5.4B → $10.1B를 되돌린 몫이 들어 있다'
        '(2026-10-03 B17 수정 — 전에는 유동 장기차입만 되돌려 순투자가 −$0.4B로 정의되지 않았고 평균 1.27을 썼다). '
        '매출/자본 10.1은 상한 10으로 잘리고, 기본은 거기서 평균으로 내려간다. 판정이 고평가 → 적정~고평가로 바뀐 것도 이 때문이라, 분모가 작은 1년 비율에 기댄 값으로 읽어야 한다.')
FUND_TIP = '영업이익 줄이 없어 세전이익 + 이자비용으로 만들었다. 매출·영업이익 3년 증가율이 음수인 것은 2022년 유가 정점과 비교해서다. SEC companyfacts에 2분기 10-Q가 아직 없어 원문 인라인 XBRL에서 보충했다.'
SELF_TIP = ('다섯 배수 모두 5년 중 상위 {100 - min(v_[\'percentile\'] for v_ in SM.values()):.0f}% 안이다(PBR은 상위 {100 - SM[\'PBR\'][\'percentile\']:.0f}%). PER 이력은 2021년 적자 구간을 빼고 {SM[\'PER\'][\'days\']:,}일이다. '
            '사이클 종목이라 이익 정점(2022~23년)의 배수가 낮게 찍혀 분포의 싼 쪽을 이룬다.')
PEER_TIP = ('S&P500 에너지 21종목과 배수 순위를 매긴 값이다(카드 유니버스 에너지는 XOM·CVX 2곳뿐이라 넓혔다).',
            '통합 석유·E&P·정제·서비스·미드스트림이 섞여 있다. 영업이익 태그가 없는 CVX·COP·OXY·PSX는 EV/EBITDA가 빠져, 남은 13곳은 배수가 높은 미드스트림 비중이 크다.')
STORIES = ['5년 성장률의 절반(연 {pct(HIST[\'growth_5y\'] / 2)})에서 식고, 영업이익률이 5년 중앙값 {pct(HIST[\'margin_5y\'])}로 간다.',
           '5년 성장률(연 {pct(HIST[\'growth_5y\'])})에서 식고, 영업이익률이 최근 2년 중앙값 {pct(HIST[\'margin_2y\'])}로 간다.',
           '3년 성장률(연 {pct(HIST[\'growth_3y\']).replace(\'-\', \'−\')})이 음수라 영구성장 2.5%에서 출발하고, 영업이익률 {pct(HIST[\'margin_now\'])}가 이어진다.']
DCF_NOTE = ''
NEWS_RANGE = '2025.10 ~ 2026.09'
NEWS = [
    ('', '2026년 7월 31일 장 전 — Q2 2026 실적', '2026-07-31',
     'GAAP EPS $3.48(조정 $3.52)·순이익 $14.5B · 일회성 −$2.6B와 타이밍 효과 +$2.5B가 상쇄 · 영업현금 $23.6B · 퍼미안 생산 기록 · 가이아나 5번째 FPSO 출항 · 주주환원 $9.4B', 'q2', 'ExxonMobil 실적 보도자료 (SEC 8-K)'),
    ('neutral', '2026년 7월 1일 — 텍사스 지주사 재편 완료', None,
     'ExxonMobil Holdings Corporation(텍사스)이 상장사를 승계 · 주식 1:1 교환, 7월 2일부터 같은 XOM 티커로 거래(8-K 예정 공시)', 'holdco', 'ExxonMobil 공시 (SEC 8-K)'),
    ('neutral', '2026년 5월 27일 — 주주총회', None,
     '텍사스 재편안 찬성 71.2%로 통과 · 독립 의장 제안 15.2%로 부결', 'agm', 'ExxonMobil 주총 결과 (SEC 8-K)'),
    ('', '2026년 5월 1일 장 전 — Q1 2026 실적', '2026-05-01',
     'GAAP EPS $1.00 · 파생상품 타이밍 효과 −$3.9B·일회성 −$0.7B 제외 시 $2.09 · 골든패스 LNG 첫 생산 · 주주환원 $9.2B', 'q1', 'ExxonMobil 실적 보도자료 (SEC 8-K)'),
    ('', '2026년 4월 8일 장 전 — 중동 분쟁 영향 공시', '2026-04-08',
     '카타르·UAE 자산 생산 차질(중동은 생산의 약 20%) · 카타르 LNG 트레인 2기 피격 · 1분기 생산 약 6% 감소 예상', 'mideast', 'ExxonMobil 공시 (SEC 8-K)'),
    ('', '2026년 1월 30일 장 전 — Q4 2025 실적', '2026-01-30',
     '2025년 순이익 $28.8B·EPS $6.70 · 연간 주주환원 $37.2B · 2026년 자사주 $20B·설비투자 $27~29B 계획', 'q4', 'ExxonMobil 실적 보도자료 (SEC 8-K)'),
    ('', '2025년 10월 31일 장 전 — Q3 2025 실적', '2025-10-31',
     '순이익 $7.5B·EPS $1.76 · 가이아나 총생산 70만 boe/d 돌파 · 4분기 배당 4% 인상($1.03)', 'q3', 'ExxonMobil 실적 보도자료 (SEC 8-K)'),
]
SUMMARY = ('중동 차질 속에 유가가 오르며 2분기 이익이 크게 늘었다', '유가 수혜·밸류 부담',
           ['2분기 순이익이 $14.5B로 1년 전($7.1B)의 두 배였다. 분기 매출(총수익)은 ${rev[cur] / 1e9:.1f}B로 {(rev[cur] / rev[yo] - 1) * 100:.0f}% 늘었다.',
            '3월부터 카타르·UAE 자산 생산이 차질을 빚었다(중동은 생산의 약 20%). 퍼미안·가이아나 증산이 대부분 상쇄했지만 2분기 생산은 4,514 koebd로 1년 전보다 116 koebd 적었다.',
            '7월 1일 텍사스 지주사로 재편했고(주식 1:1), 2026년 자사주 $20B 계획의 절반을 상반기에 집행했다.'],
           '이익이 유가와 파생상품 평가에 크게 흔들린다(1분기 타이밍 효과 −$3.9B). 카타르 LNG 트레인 2기의 복구 시점은 회사도 밝히지 못했다.',
           'Q3 2026 실적(10월 말 예상)의 중동 생산 회복, 타이밍 효과, 하반기 자사주 $10B 집행.')
BULL = [('현금흐름', '2분기 영업현금흐름 $23.6B, 회사 기준 잉여현금흐름 $17.2B였다.'),
        ('생산', '퍼미안이 1.8 Moebd를 넘는 기록을 냈고, 가이아나 5번째 FPSO가 4분기 가동 예정이다.'),
        ('주주환원', '2026년 자사주 $20B 계획을 이어가고 분기 배당 $1.03을 낸다.')]
BEAR = [('밸류', '기본 내재가치가 현재가의 {DCF[\'base\'] / px * 100:.0f}%이고, 다섯 배수가 모두 자기 5년 이력의 비싼 쪽이다.'),
        ('중동', '카타르 LNG 트레인 2기가 피격돼 복구 기간을 알 수 없다(2025년 업스트림 생산의 약 3%).'),
        ('변동성', '파생상품 평가 때문에 1분기 GAAP 이익이 $4.2B로 조정 이익($8.8B)의 절반이었다.')]
ANALYST = {'rating': 'Buy', 'n': 26, 'nt': 22, 'mean': 183.41, 'median': 185, 'low': 155, 'high': 217, 'sb': 6, 'b': 3, 'h': 17, 's': 0, 'ss': 0}
ANALYST_ASOF = '2026-12-05'
REQ_MULT_EXACT = True   # 옛 카드는 요구 성장률 배수를 실제 값으로 적었다

# 카드 한정 패치(fill.py 끝에서 exec) — 틀 시절 카드에 있던 내용을 같은 자리에 되살린다.
POST = [r'''
# YoY·QoQ 각주: 합성 영업이익 설명·회사 FCF와 차이·타이밍 효과·일회성(옛 카드는 두 각주 모두)
_fx = " · GAAP 기준 · FCF는 영업현금흐름 − 설비투자 · <a"
assert h.count(_fx) == 2, h.count(_fx)
h = h.replace(_fx, " · GAAP 기준 · 영업이익은 세전이익 + 이자비용 · FCF는 영업현금흐름 − 설비투자(회사 발표 FCF $17.2B는 자산 매각 대금 등을 더한 값) · 타이밍 효과 1분기 −$3.9B·2분기 +$2.5B, 2분기 일회성 −$2.6B(손상 $1.1B·재무 충당금 $1.4B) · <a")
# 총자산증가율 메모 꼬리(연간 지표라 올해 마감 전까지 같은 값)
sub(r"\(전년 \$[0-9.]+B\) · 연간 지표</span>", lambda m_: m_.group(0).replace("연간 지표</span>", "연간 지표, 2026년 마감 전까지 동일</span>"))
# 회사 이름: 7/1 재편 뒤 상장사는 새 지주사
one('<div class="company-name">Exxon Mobil Corporation</div>', '<div class="company-name">ExxonMobil Holdings Corporation</div>')
# 역산 문장: 성장 모드 카드는 틀의 정적 문장을 JS가 숫자만 바꾼다 — fill.py가 '—'로 비운 것을 되살린다(공통 후보, MSFT와 같음)
one('<div class="reverse">—</div>', f'<div class="reverse">지금 가격(<span data-dcf-price>${px:.2f}</span>)이 정당하려면 5년간 매출이 매년 <b data-dcf-req>{pct(DCF["requiredGrowth"])}</b>씩 커야 한다. 기본 시나리오(<span data-dcf-basev>${DCF["base"]:.0f}</span>)를 같은 방식으로 환산하면 연 <span data-dcf-baseeq>{pct(DCF["baseEquivGrowth"])}</span>다.</div>')
# 헤더 부제(텍사스 지주사 재편)
one('NYSE · 에너지 · 통합 석유·가스 메이저</span>', 'NYSE · 에너지 · 통합 석유·가스 메이저 · 2026-07-01 텍사스 지주사(ExxonMobil Holdings)로 재편</span>')
# 분기 차트 아래 설명(매출 기준·합성 영업이익·타이밍 효과)
one('<canvas id="xomRevChart"></canvas>\n    </div>\n', '<canvas id="xomRevChart"></canvas>\n    </div>\n'
    '    <div class="yoy-footnote" style="margin-top:8px;">매출은 "총수익·기타수익"(판매 + 지분법 이익 + 기타수익)이다. 영업이익 줄이 없어 세전이익 + 이자비용으로 만들었다(지분법 이익은 영업에 포함). 1분기 순이익이 낮은 것은 파생상품 평가(타이밍 효과) −$3.9B 때문이다. 2분기에는 +$2.5B가 되돌았고, 손상 $1.1B·재무 충당금 $1.4B 등 일회성 −$2.6B가 들어갔다.</div>\n')
''']


# ── 자동 카드(설계 D, 2026-10-11) — 분기마다 고치던 칸을 auto_card.py가 채운다. 부문 지도는 seg_map_propose2·3 제안(손 표와 숫자 일치 — 여러 축·나머지 줄) ──
AUTO = True
SEG_MAP = {
 "parts": [
  {
   "concepts": [
    "us-gaap:Revenues"
   ],
   "axis": "srt:StatementGeographicalAxis",
   "extra": {
    "srt:ProductOrServiceAxis": "xom:SalesAndOtherOperatingRevenueMember",
    "us-gaap:StatementBusinessSegmentsAxis": "xom:EnergyProductsMember"
   },
   "members": {
    "country:US": [
     "에너지 제품(정제·연료)",
     "#e31937"
    ],
    "us-gaap:NonUsMember": [
     "에너지 제품(정제·연료)",
     "#e31937"
    ]
   }
  },
  {
   "concepts": [
    "us-gaap:Revenues"
   ],
   "axis": "srt:StatementGeographicalAxis",
   "extra": {
    "srt:ProductOrServiceAxis": "xom:SalesAndOtherOperatingRevenueMember",
    "us-gaap:StatementBusinessSegmentsAxis": "xom:ChemicalProductsMember"
   },
   "members": {
    "country:US": [
     "화학 제품",
     "#3498db"
    ],
    "us-gaap:NonUsMember": [
     "화학 제품",
     "#3498db"
    ]
   }
  },
  {
   "concepts": [
    "us-gaap:Revenues"
   ],
   "axis": "srt:StatementGeographicalAxis",
   "extra": {
    "srt:ProductOrServiceAxis": "xom:SalesAndOtherOperatingRevenueMember",
    "us-gaap:StatementBusinessSegmentsAxis": "xom:UpstreamMember"
   },
   "members": {
    "country:US": [
     "업스트림(원유·가스)",
     "#0c479d"
    ],
    "us-gaap:NonUsMember": [
     "업스트림(원유·가스)",
     "#0c479d"
    ]
   }
  },
  {
   "concepts": [
    "us-gaap:Revenues"
   ],
   "axis": "srt:StatementGeographicalAxis",
   "extra": {
    "srt:ProductOrServiceAxis": "xom:SalesAndOtherOperatingRevenueMember",
    "us-gaap:StatementBusinessSegmentsAxis": "xom:SpecialtyProductsMember"
   },
   "members": {
    "country:US": [
     "특수 제품(윤활유 등)",
     "#f7b600"
    ],
    "us-gaap:NonUsMember": [
     "특수 제품(윤활유 등)",
     "#f7b600"
    ]
   }
  }
 ]
}
# 손 문구 블록 정리: 화면 구조 고침만 남기고 분기 문장·날짜 박힌 치환·손 데이터 블록은 뺐다(자동 카드는 못 찾으면 건너뜀)
POST = ['# 회사 이름: 7/1 재편 뒤 상장사는 새 지주사\none(\'<div class="company-name">Exxon Mobil Corporation</div>\', \'<div class="company-name">ExxonMobil Holdings Corporation</div>\')', '# 역산 문장: 성장 모드 카드는 틀의 정적 문장을 JS가 숫자만 바꾼다 — fill.py가 \'—\'로 비운 것을 되살린다(공통 후보, MSFT와 같음)\none(\'<div class="reverse">—</div>\', f\'<div class="reverse">지금 가격(<span data-dcf-price>${px:.2f}</span>)이 정당하려면 5년간 매출이 매년 <b data-dcf-req>{pct(DCF["requiredGrowth"])}</b>씩 커야 한다. 기본 시나리오(<span data-dcf-basev>${DCF["base"]:.0f}</span>)를 같은 방식으로 환산하면 연 <span data-dcf-baseeq>{pct(DCF["baseEquivGrowth"])}</span>다.</div>\')', "# 헤더 부제(텍사스 지주사 재편)\none('NYSE · 에너지 · 통합 석유·가스 메이저</span>', 'NYSE · 에너지 · 통합 석유·가스 메이저 · 2026-07-01 텍사스 지주사(ExxonMobil Holdings)로 재편</span>')"]
