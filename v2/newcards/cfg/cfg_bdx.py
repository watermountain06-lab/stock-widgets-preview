CIK = '0000010795'
BUILD = {'eps_tag': 'IncomeLossFromContinuingOperationsPerDilutedShare',   # 분사 종목 — 계속사업 EPS(GE 방식)
         'bt_start': '2026-05-07',   # Waters 분사 뒤 숫자만(자기 이력 창 HISTORY_START와 같은 날)
         'no_dcf': '미완성 — 구조조정(자산 손상 포함)·통합·분사 비용 등 일회성이 최근 4분기 GAAP 이익의 약 61%'}   # 2026-11-07 일회성 크기 기준(30%), 세후(11-22), 반복돼도 회사 분류대로(VTRS·ZBH)
# BDX(벡톤 디킨슨) v2 카드 설정 — 자동 카드(AUTO), 미완성(판정 보류). 회계연도 9월 30일. 주사기·바늘·카테터(Medical Essentials), 약품 자동 분배·주입 펌프(Connected Care),
#   프리필드 주사기(BioPharma Systems), 말초혈관·비뇨·외과(Interventional).
# 분사 종목(2026-02-09 생명과학·진단 사업을 Waters와 결합 — 리버스 모리스 트러스트, Yahoo 1.272) — GE 방식(사용자 결정 2026-11-29 "GE 방식으로 지금 만듦"):
#   RESTATED_LATEST, 계속사업 EPS 태그, 자기 이력 창 HISTORY_START·백테스트 bt_start = 첫 분사 뒤 재무상태표 공시(Q2 FY26 10-Q, 2026-05-07), 약 0.6년(선례 최단 WDC 1.1년).
# 출처: SEC XBRL, FY2026 10-K(2026-11-24 16:16 동부 장 마감 뒤 → 11-25, 카드 기준일 11-27 종가), 실적 보도자료(8-K 2.02항 — 모두 장 전 06:30 동부 → 그날),
#        Waters 결합 완료 8-K(2026-02-09), ChloraPrep 출하 재개 8-K(2026-05-29 08:39 동부 → 그날), 사장 은퇴 8-K(2026-07-22 06:58 동부 → 그날).
# 일회성(E54): FY2026(= 최근 4분기) 계속사업 GAAP 희석 EPS 5.06 대 회사 조정 EPS 12.70(2026-11-05 보도자료 연간 조정표).
#   매입 회계 조정(인수 무형자산 상각 등, 세전 $1,460M · 주당 5.21)은 반복 비용. 일회성(세전, 주당): 구조조정 $642M 2.29(2분기 비현금 자산 손상 $450M 포함)·통합 $165M 0.59·
#   분사 관련 $105M 0.38·제품·소송·기타 $204M 0.73·부채 조기 상환 이익 −$122M −0.43 → 순액 $994M 3.56(GAAP의 약 70%).
#   세후: 회사 세금 행 −$314M(주당 −1.12)은 매입 회계 조정과 묶인 합계라 세전 금액 비례로 배분(994/2,454 → 약 $127M) → 세후 순액 약 $867M, 주당 약 3.1(GAAP의 약 61%).
#   비용만(이익 −$122M 제외) 세후 약 69%. 어느 배분이든 30%를 크게 넘어 경계 사례가 아니다 → 미완성(2026-11-29).
#   4분기 EPS는 보도자료(Q4_EPS_OVERRIDE — Q4 FY26 역산 2.48·보도자료 2.52, Q4 FY25 역산 1.19·보도자료 1.20).
CUR, YO, QO = '2026-09-30', '2025-09-30', '2026-06-30'
QLABEL, YL, QQL = 'Q4 FY26', 'Q4 FY25', 'Q3 FY26'
L8 = ['Q1 FY25', 'Q2 FY25', 'Q3 FY25', 'Q4 FY25', 'Q1 FY26', 'Q2 FY26', 'Q3 FY26', 'Q4 FY26']
FY_ENDS, FY_LABEL = ('2026-09-30', '2025-09-30'), 'FY2026'
VOTES, VERDICT = (-1, 0, 0), '판정 보류'
CO = 'BD(벡톤 디킨슨)'
S_ = 'https://www.sec.gov/Archives/edgar/data/10795/'
SEC = S_
TENQ = S_ + '000001079526000039/bdx-20260930.htm'; TENQ_NAME = 'FY2026 10-K'
PR = {'q4': S_ + '000162828026070511/ex9919302026.htm', 'q3': S_ + '000162828026053790/ex9916302026.htm',
      'q2': S_ + '000162828026031638/ex9913312026.htm', 'q1': S_ + '000162828026006182/ex99112312025.htm',
      'q4p': S_ + '000162828025049835/ex99109302025.htm', 'waters': S_ + '000119312526042827/d104936d8k.htm',
      'chlora': S_ + '000162828026039005/bdx-20260529.htm', 'exec': S_ + '000162828026049103/bdx-20260719.htm'}
LINKS = {}
FAIRBAND_TITLE = 'id="bdxFairBand" title="미완성 카드라 PER 구간으로 낸 적정주가를 표시하지 않는다(구조조정·자산 손상 등 일회성이 최근 4분기 GAAP 이익을 흔든다)."'
HEADER_REQ_LABEL = '<span class="meta-label">현재가 요구 성장 (5년 · 실제 5년 연 {pct(HIST[\'growth_5y\'])})</span>'
Y2 = (0, 25)
ACT_REASON = ''
NONOP_WHAT = '투자'
YOY_NOTE = {'2026-09-30': '1년 전 4분기에는 제품·소송 등 일회성 비용(세전 $250M)이 컸다 — 일회성을 뺀 회사 조정 EPS 증가율은 +27.3%다'}   # Q4 FY25 조정표(Q4 FY26 보도자료)
SELF_SPAN = '2026-05부터 약 0.6년'   # 자기 이력 창(Waters 분사 뒤, bt_start와 같은 날) — 제목·툴팁
MODEL_NOTE = ('미완성 카드다. 이 카드는 일회성 항목이 최근 4분기 GAAP 이익의 30% 이상이면 판정을 보류하는데, BDX는 FY2026(최근 4분기) 계속사업 GAAP 희석 EPS가 $5.06, 회사 조정 EPS가 $12.70이다. '
              '차이 가운데 인수 무형자산 상각 등 매입 회계 조정(세전 $1.46B)은 매년 반복되는 비용이라 카드는 일회성으로 보지 않는다. 나머지 일회성은 세전 $994M이다 — 2분기에 일부 운영 활동·프로젝트를 정리하기로 하며 낸 비현금 자산 손상 $450M을 포함한 구조조정 $642M, '
              '통합 $165M, 분사 관련 $105M, 제품·소송 등 $204M에서 부채 조기 상환 이익 $122M을 뺀 값이다. 세후로는 주당 약 $3.1, GAAP 이익의 약 61%다(회사가 세금을 항목별로 나누지 않아 세전 금액 비례로 나눈 추정). '
              '2026년 2월 9일 생명과학·진단 사업을 떼어 Waters와 합쳤다(리버스 모리스 트러스트) — BDX 주주가 Waters 신주 약 3,854만 주를 받았고, BDX는 결합 직전인 2월 6일 현금 $4B를 받아 자사주 매입과 차입 상환에 $2B씩 쓰겠다고 했다. 2분기에는 자사주 매입 $2.0B(ASR)를 실행했고 차입 $2.1B를 갚았다. '
              '과거 재무는 남은 사업(계속사업) 기준으로 다시 작성됐고, 분사 전 주가는 Yahoo가 1.272로 나눠 이어 붙였다. 카드는 분사 뒤 숫자만 비교하므로 자기 이력 창이 첫 분사 뒤 재무상태표가 나온 2026년 5월 7일부터 약 7개월뿐이다. '
              '본업은 FY2026 매출 $19.5B(+4.9%, 고정환율 +3.9%), 4분기 $5.27B(+5.4%)였다. 조정 EPS는 $12.70(+6.7%), '
              '계속사업 영업현금흐름 $3.6B(+30%)·회사 정의 FCF $2.9B다. 회사는 FY2027 매출을 한 자릿수 초반 증가, 조정 EPS $13.10~13.30으로 전망했다. '
              '4월 30일 받은 FDA 경고장(El Paso 공장)에 따라 5월 6일 소독제 ChloraPrep·PurPrep의 미국 출하를 자발적으로 멈췄고, 추가 평가를 마치고 출하 시험을 시작한 뒤 5월 29일 공시로 ChloraPrep 출하 재개를 알렸다(그때까지 시험 결과 양호, 환자 안전 신호 없음). '
              '미국 정부와 국내 생산 확대 협약을 맺어 여러 해에 걸쳐 $19B(그중 제조 확장 $3B)를 투자할 계획이고, 협약 대상 제품·원재료는 앞으로의 232조 관세가 완화된다(실제 조치의 범위와 합의한 이정표 달성에 달렸다). '
              '자산 손상이 든 2분기(2026년 3월 분기)는 Q2 FY27 실적(2027년 5월 예상) 때 최근 4분기에서 빠지며, 그때 남은 일회성이 30% 아래인지 보고 다시 판정한다.')
PH = ['BSX', 'SYK', 'ABT', 'MDT', 'BAX', 'ZBH']
PEER_FILE = 'peer_universe/health_care.json'
CHART_CAP, SELF_CAP, CHART_NOTE = {}, {}, {}
CHART_TITLES = {'per': '의료기기 6곳 PER 비교 (점수는 S&P500 헬스케어 기준)', 'pbr': 'PBR 비교', 'psr': 'PSR 비교',
                'pcr': 'PCR(FCF) 비교', 'evebitda': 'EV/EBITDA 비교'}
PEER_NAME_TITLE = 'S&P500 헬스케어 종목들보다 배수가 얼마나 낮은가. 높을수록 싸다.'
PEER_COMMENT = 'S&P500 헬스케어 대비 배수 순위 (v2/peer_universe/health_care.json)'
PEER_TIP = ('S&P500 헬스케어(BDX 제외)와 배수 순위를 매긴 값이다.',
            '제약·의료기기·보험이 섞여 있다. 차트에는 의료기기 6곳만 보인다.')
SEG = [('Medical Essentials', 1786, '#d9620b'), ('Interventional', 1472, '#f09a55'), ('Connected Care', 1269, '#8a5a3c'), ('BioPharma Systems', 748, '#c9a27e')]
SEG_ADJ = 0
SEG_TITLE = '매출 구성 — 부문별'
# 손 뉴스: 실적 4건(최신 Q4 FY26은 news_auto) + Waters 결합 + ChloraPrep 출하 재개 + 사장 은퇴. 반응일: 장 전 → 그날. 수치는 그날 주가(분사 전은 1.272 조정 가격).
NEWS_RANGE = '2025.11 ~ 2026.11'
NEWS = [
    ('green', '2026년 8월 6일 장 전 — Q3 FY26 실적', '2026-08-06',
     '매출 $5.0B(+5.4%, 고정환율 +4.4%) · 계속사업 GAAP 희석 EPS $1.64 · 조정 EPS $3.23(+4.9%) · 연간 조정 EPS 전망 $12.62~12.72로 하단 상향 — 그날 주가 +3.8%', 'q3', 'BD 실적 보도자료 (SEC 8-K)'),
    ('neutral', '2026년 7월 22일 장 전 — Medical Essentials·BioPharma Systems 사장 은퇴 예정 발표', '2026-07-22',
     'Michael Garrison 회계연도 말 은퇴 · 후임 물색 · BioPharma Systems는 CEO 직보로 — 그날 주가 −0.4%', 'exec', 'BD 8-K'),
    ('neutral', '2026년 5월 29일 장 전 — ChloraPrep 미국 출하 재개', '2026-05-29',
     'FDA 경고장(El Paso 공장)에 따라 5월 6일 자발적으로 멈춘 출하를, 추가 평가를 마치고 출하 시험을 시작한 뒤 재개 · 그때까지 시험 결과 양호·환자 안전 신호 없음 · PurPrep은 언급 없음 — 그날 주가 −0.9%', 'chlora', 'BD 8-K'),
    ('green', '2026년 5월 7일 장 전 — Q2 FY26 실적(분사 뒤 첫 분기)', '2026-05-07',
     '매출 $4.7B(+5.2%, 고정환율 +2.6%) · 계속사업 GAAP 희석 EPS −$0.13(자산 손상 $450M 등 구조조정) · 조정 EPS $2.90 · 자사주 매입 $2.0B(ASR) 실행·차입 $2.1B 상환 · 연간 조정 EPS 전망 $12.52~12.72로 상향 — 그날 주가 +5.9%', 'q2', 'BD 실적 보도자료 (SEC 8-K)'),
    ('neutral', '2026년 2월 9일 장 전 — Q1 FY26 실적(분사 전 기준) · 같은 날 Waters 결합 완료', '2026-02-09',
     '생명과학 포함 전체 회사 기준 매출 $5.3B(+1.6%)·GAAP 희석 EPS $1.34·조정 EPS $2.91 · 남은 사업 기준 조정 EPS 전망 $12.35~12.65 첫 제시 · 장 마감 뒤 8-K로 결합 완료 공시(주주에게 Waters 신주 약 3,854만 주, BDX는 현금 $4B) — 그날 주가 −1.3%', 'q1', 'BD 실적 보도자료 (SEC 8-K)'),
    ('neutral', '2025년 11월 6일 장 전 — FY2025 4분기 실적(분사 전 기준)', '2025-11-06',
     '생명과학 포함 4분기 매출 $5.9B(+8.3%, 유기 +3.9%) · GAAP 희석 EPS $1.72 · 조정 EPS $3.96 · 분사 전 기준 FY2026 조정 EPS 전망 $14.75~15.05 — 그날 주가 +0.6%', 'q4p', 'BD 실적 보도자료 (SEC 8-K)'),
]
ANALYST = {'rating': 'Buy', 'n': 16, 'nt': 13, 'mean': 211.62, 'median': 220, 'low': 167, 'high': 242, 'sb': 8, 'b': 1, 'h': 6, 's': 1, 'ss': 0}
ANALYST_ASOF = '2026-11-29'
# 파이프라인 자동 재판정용 — 일회성이 든 분기(결산일: 항목, 세전 주당 — 회사 세금 행은 매입 회계 조정과 묶여 있다). Q1 FY26은 연간 − 2~4분기(분사 전 보도자료라 계속사업 분기 표가 없다).
ONEOFF_QUARTERS = {'2025-12-31': '구조조정 0.25 · 통합 0.13 · 제품·소송 등 0.03 (연간 − 2~4분기)',
                   '2026-03-31': '구조조정 1.73(자산 손상 $450M 포함) · 통합 0.16 · 분사 0.14 · 제품·소송 등 0.47 · 부채 조기 상환 이익 −0.43',
                   '2026-06-30': '구조조정 0.18 · 통합 0.15 · 분사 0.12 · 제품·소송 등 0.19',
                   '2026-09-30': '구조조정 0.13 · 통합 0.15 · 분사 0.12 · 제품·소송 등 0.04'}
# 미완성 카드 표시(2026-11-08 사용자 규칙, D·SRE·ZBH 방식).
INCOMPLETE_SHORT = '일회성 비용이 GAAP 이익의 6할 규모'
INCOMPLETE_WHY = '최근 4분기 GAAP 이익에 구조조정(자산 손상 $450M 포함)·통합·분사 비용 등 일회성(세후 주당 약 $3.1, GAAP의 약 61%)이 들어 있다 — 배수 판정이 왜곡돼 보류한다. 재검토는 이르면 2027년 5월(Q2 FY27 실적) — 자산 손상이 든 분기가 빠질 때'
POST = [r"""
import re as _re0
_w = '최근 4분기 GAAP 이익에 구조조정(자산 손상 $450M 포함)·통합·분사 비용 등 일회성(세후 주당 약 $3.1, GAAP의 약 61%)이 들어 있다 — 배수 판정이 왜곡돼 보류한다. 재검토는 이르면 2027년 5월(Q2 FY27 실적) — 자산 손상이 든 분기가 빠질 때'
_hv = '<span class="meta-value" data-verdict style="font-size:22px;color:var(--gold);">판정 보류</span>'
if _hv in h and 'data-incomplete' not in h:
    h = h.replace(_hv, _hv + '<span data-incomplete style="display:block;font-size:12px;line-height:1.35;color:var(--text3);margin-top:2px;">미완성 — 일회성 비용이 GAAP 이익의 6할 규모 · 재검토 이르면 2027년 5월</span>', 1)
h = h.replace('이 종목은 현금흐름 내재가치를 계산하지 않는다(보험사 등 — 영업이익·설비투자 구조가 맞지 않는다).', '미완성 카드다 — ' + _w + '. 그래서 현금흐름 내재가치 칸을 비우고 종합 판정을 보류한다(자기 이력·동종업 점수는 참고로 둔다).')
h = h.replace('이 종목은 현금흐름 내재가치를 계산하지 않는다.', '미완성 — 일회성 비용이 GAAP 이익의 6할 규모. 미완성 카드 규칙에 따라 종합 판정과 함께 현금흐름 내재가치도 보류했다.')
h = _re0.sub(r'(id="bdxFairBand"[^>]*style=")[^"]*(">)[^<]*(<)', r'\1font-size:22px;color:var(--text3);\2해당 없음\3', h, count=1)
h = _re0.sub(r'<div class="note">미완성 카드다 — .*?</div>', '', h, count=1, flags=_re0.S)
h = h.replace("if (r) r.textContent = '내재가치를 계산하지 못했다 — ' + (D.unavailable || '입력 부족');", "if (r) r.textContent = '';")
h = h.replace('현금흐름 미적용', '현금흐름 보류(미완성)')
h = h.replace('내재가치를 계산하지 못했다 — 판정 보류 — ', '미완성 카드 — ')
h = h.replace('계산 불가 — 판정 보류 — ', '미완성 — ')
h = h.replace('계산 불가 — 미완성 — ', '미완성 — ')
h = h.replace("c.title = '계산 불가 — ' + why;", "c.title = why;")
h = _re0.sub(r'(<div class="verdict-summary-head">[^<]*)<span class="tag">[^<]*</span>', r'\1<span class="tag">일회성 비용이 GAAP 이익의 6할 규모</span>', h, count=1)
h = _re0.sub(r'<div class="bb-row bear"><span class="bb-icon">▼</span><span class="bb-head">밸류</span>.*?</div>\n?', '', h, count=1, flags=_re0.S)
h = _re0.sub(r'<div class="bb-row bull"><span class="bb-icon">▲</span><span class="bb-head">밸류</span>.*?</div>\n?', '', h, count=1, flags=_re0.S)
# 순이익 막대는 중단사업 포함 전체 순이익(사용자 결정 2026-11-29)
_a = '<canvas id="bdxRevChart"></canvas>\n    </div>'
assert h.count(_a) == 1
h = h.replace(_a, _a + '\n    <div class="note">순이익 막대는 중단사업(분사한 생명과학·진단 사업)을 포함한 전체 순이익이고, 매출·영업이익률은 계속사업 기준이다. Q2 FY26의 순손실은 대부분 중단사업에서 났다(계속사업 순손실은 $37M).</div>', 1)
"""]

AUTO = True
SEG_MAP = {
 "concepts": ["us-gaap:Revenues"],
 "axis": "us-gaap:StatementBusinessSegmentsAxis",
 "extra": {"srt:ConsolidationItemsAxis": "us-gaap:OperatingSegmentsMember"},
 "members": {"bdx:MedicalEssentialsMember": ["Medical Essentials", "#d9620b"], "bdx:InterventionalMember": ["Interventional", "#f09a55"],
             "bdx:ConnectedCareMember": ["Connected Care", "#8a5a3c"], "bdx:BioPharmaSystemsMember": ["BioPharma Systems", "#c9a27e"]}
}
