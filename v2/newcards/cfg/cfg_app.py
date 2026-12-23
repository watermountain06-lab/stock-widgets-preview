CIK = '0001751008'
BUILD = {'cover_shares': True,   # 다중 클래스(A·B) — SEC dei 주식 수가 없어 표지 주식 수(10-Q: 10-31 기준 A 301,258천 + B 30,064천)를 쓴다(OKTA·DDOG 방식)
         'eps_tag': 'IncomeLossFromContinuingOperationsPerDilutedShare,EarningsPerShareDiluted',   # 앱 사업 매각(2025-06-30, 2025 2분기부터 중단사업) — 계속사업 EPS가 없는 기간만 총 EPS로(EW·OXY 방식)
         'no_dcf': '미완성 — 2024년부터 설비투자를 현금흐름표에 따로 적지 않아(기타 투자 활동에 합침) 현금흐름 칸과 PCR을 계산하지 않는다'}   # 보류 목록 D군("그 뒤는 0으로 본다" 결정, ABNB와 같음) — 2026-11-03 사용자 결정대로 미완성 카드로
# APP(앱러빈) v2 카드 설정 — 자동 카드(AUTO), 미완성(판정 보류). 회계연도 = 역년. 모바일·웹 광고 플랫폼(AXON 광고 엔진), Class A·B 다중 클래스(표지 주식 수는 차원 없는 합계도 있음).
# 매각 종목(2025-06-30 앱(게임) 사업을 Tripledot에 매각, 2025 2분기부터 중단사업) — EW·OXY 방식: RESTATED_LATEST, 계속사업 EPS 태그,
#   기본적 분석 성장률은 재작성된 2023년 연간부터(build_fundamental_score.GROWTH_FROM), 자기 이력 창은 2026-02-19부터(build_multiple_history.HISTORY_START — 2024년 1분기 재작성 값이 SEC 자료에 없다).
#   이자비용: 표준 InterestExpense 태그가 없어(InterestExpenseNonoperating) 엔진이 '미공시'로 읽었다 → v2/interest_extra.json 손입력(Q3 2026 $51.1M).
# 미완성 이유: 설비투자(유형자산 취득)를 2024년부터 현금흐름표 '기타 투자 활동'에 합쳐 SEC 자료의 설비투자 태그가 2023-12에서 끊겼다 — 보도자료 FCF 표에는 분기 값이 있다(Q3 2026 $7.5M).
#   0으로 보는 규칙(보류 목록 D군)이 정해지지 않아, 2026-11-03 사용자 결정(C·D·E는 미완성 카드로)대로 현금흐름 칸을 기권시킨다.
# 일회성(E54): 회사 조정은 조정 EBITDA 기준뿐(조정 EPS 없음). 일회성 성격은 거래 관련 비용 $15.5M·구조조정 $0.8M(9개월), 비상장 지분 평가이익 $97.5M(9개월, 기타 수익) 정도 —
#   최근 4분기 계속사업 순이익 1,102 + 3,911 = $5,013M. Q4 2025(거래 11.3·구조조정 0.2·기타 수익 28.9) + 9개월(15.5·0.8·185.7) 전부 = 242 → 약 4.8% — 일회성 기준(30%)에 걸리지 않는다(Codex·Fable r1).
# 출처: SEC XBRL, Q3 2026 10-Q(2026-11-04 22:05Z 접수 → 첫 세션 11-05, 카드 기준일 12-04 종가), 실적 보도자료(8-K 2.02항 — 모두 장 마감 뒤 → 다음 날), 경영진 승계 8-K(2026-04-07 20:35Z → 4/8).
NI_TAGS = ['IncomeLossFromContinuingOperations']   # 분기 차트 순이익 = 계속사업 순이익(2025년 1·2분기 보고 순이익에는 앱 사업 중단사업 손실이 섞인다)
CUR, YO, QO = '2026-09-30', '2025-09-30', '2026-06-30'
QLABEL, YL, QQL = 'Q3 2026', 'Q3 2025', 'Q2 2026'
L8 = ['Q4 2024', 'Q1 2025', 'Q2 2025', 'Q3 2025', 'Q4 2025', 'Q1 2026', 'Q2 2026', 'Q3 2026']
FY_ENDS, FY_LABEL = ('2025-12-31', '2024-12-31'), 'FY2025'
VOTES, VERDICT = (0, -1, 0), '판정 보류'
CO = 'AppLovin'
S_ = 'https://www.sec.gov/Archives/edgar/data/1751008/'
SEC = S_
TENQ = S_ + '000175100826000069/app-20260930.htm'; TENQ_NAME = 'Q3 2026 10-Q'
PR = {'q3': S_ + '000175100826000068/exhibit991-3q26earningspre.htm', 'q2': S_ + '000175100826000057/exhibit991-2q26earningspre.htm',
      'q1': S_ + '000175100826000042/exhibit991-1q26earningspre.htm', 'q4': S_ + '000175100826000005/exhibit991-4q25earningspre.htm',
      'q3p': S_ + '000175100825000079/exhibit991-3q25earningspre.htm', 'succ': S_ + '000175100826000014/exhibit991-pressreleasexsu.htm',
      'tenq': S_ + '000175100826000069/app-20260930.htm'}
LINKS = {}
FAIRBAND_TITLE = 'id="appFairBand" title="미완성 카드라 PER 구간으로 낸 적정주가를 표시하지 않는다(SEC 전자 자료에 설비투자 값이 없어 현금흐름 칸 보류)."'
HEADER_REQ_LABEL = '<span class="meta-label">현재가 요구 성장 (5년)</span>'
SELF_SPAN = '2026-02부터 약 0.8년'   # 자기 이력 창(최근 4분기가 모두 계속사업인 FY2025 10-K부터 — build_multiple_history.HISTORY_START)
Y2 = (0, 100)
ACT_REASON = ''
NONOP_WHAT = '지분 투자'
MODEL_NOTE = ('미완성 카드다. AppLovin은 2024년부터 설비투자(유형자산 취득)를 현금흐름표에 따로 적지 않고 기타 투자 활동에 합쳐, SEC 전자 자료에서 설비투자 값이 2023년 말에 끊겼다 — '
              '보도자료 FCF 표에는 분기 값이 있지만(Q3 2026 $7.5M, 영업현금흐름 $1.43B의 약 0.5%) 엔진 입력(SEC 전자 자료)에 없는 값을 어떻게 채울지 정한 규칙이 없어, 참고로만 적고 FCF가 필요한 PCR과 현금흐름 내재가치는 계산하지 않는다. '
              '2025년 6월 30일 앱(모바일 게임) 사업을 Tripledot에 팔아 그 뒤로는 광고 사업만 남았다. FY2025 10-K(2026-02-19)가 2023·2024년 연간을 광고 사업만으로 다시 작성해(2024년 매출 $4.71B → $3.22B), '
              '최근 4분기가 모두 계속사업인 배수 이력은 그날부터 약 0.8년만 본다. 영업이익률 이력은 재작성 FY2024 연간(2024-12)부터 최근 4분기 합 8개 시점, 기본적 분석의 매출·영업이익 성장률은 재작성된 2023년 연간부터 잰다. '
              '실적 발표 때 주가가 크게 흔들렸다 — 배수 이력이 시작되기 직전 Q4 2025 실적 다음 날 −19.7%, 그 뒤 Q2 2026 실적 다음 날 −19.7%, Q3 2026 실적 다음 날 +31.0%. '
              '영업이익률이 매우 높고(Q3 2026 {opm[7]:.1f}%) 매출 증가율도 50%대라, 짧은 이력 안에서 지금 배수가 낮은 편으로 나오는 것은 대부분 이익이 늘어난 몫이다 — 배수 이력이 시작된 2026-02-19 종가 $412.00에서 주가는 약 6% 내렸고, 최근 4분기 계속사업 희석 EPS는 FY2025 $10.04에서 ${eps_ttm}로 약 48% 늘었다. '
              '분기 차트의 순이익은 계속사업 순이익이다. 회사는 조정 EPS를 내지 않는다. 최근 4분기 조정 EBITDA 조정표의 거래 비용 $27M·구조조정 $1M과 기타 수익 $215M(2026년 9개월분에 비상장 지분 평가이익 $97.5M)을 열거한 항목의 세전 절댓값을 모두 더해도 같은 기간 계속사업 순이익 약 $5.01B의 5% 안팎이다. '
              '차입금은 선순위채(원금 $3.6B, 장부가 $3.52B)뿐이고, 9월 말 현금은 $3.17B다. 9개월 동안 자사주 매입에 $2.81B를 썼고, 매입 한도를 $3.2B 늘려 10월 말 남은 한도가 $3.6B다. '
              '2026년 9월 16일 새 주주 집단소송이 제기됐다 — 2026-02-12~08-05 사이 광고 모델 개선 속도와 광고 생성 도구 개발 일정에 대한 진술이 거짓이었다는 주장이다(회사는 근거 없다고 반박, 10-Q). 2025년 3월부터 제기된 집단소송은 피고 측 기각 신청이 계류 중이고, 관련 주주 대표소송은 그 결정이 날 때까지 정지돼 있다(10-Q).')
PH = ['CRWD', 'PANW', 'CRM', 'MSFT', 'ORCL', 'PLTR']   # IT 비교군 파일이 없어 연구 가격 캐시 경로(DDOG·WDAY·OKTA와 같은 6곳)
PEER_FILE = None
CHART_CAP, SELF_CAP, CHART_NOTE = {}, {}, {}
CHART_TITLES = {'per': '소프트웨어 6곳 PER 비교 (점수는 카드 유니버스 IT 기준)', 'pbr': '소프트웨어 PBR 비교', 'psr': '소프트웨어 PSR 비교',
                'pcr': '소프트웨어 PCR(FCF) 비교', 'evebitda': '소프트웨어 EV/EBITDA 비교'}
PEER_NAME_TITLE = '카드 유니버스 IT 종목들보다 배수가 얼마나 낮은가. 높을수록 싸다.'
PEER_COMMENT = '카드 유니버스 IT 종목 대비 배수 순위'
PEER_TIP = ('카드 유니버스 IT 종목(APP 제외)과 배수 순위를 매긴 값이다.',
            '반도체·하드웨어·소프트웨어가 섞여 있다. 차트에는 소프트웨어 6곳만 보인다.')
SEG = [('광고', 2184.8, '#0b1f44')]
SEG_ADJ = 0
SEG_TITLE = '매출 구성'
# 손 뉴스: 실적 5건(EPS는 계속사업 GAAP 희석, 1년 전도 계속사업 — 조정 EBITDA·가이던스는 쓰지 않는다) + 경영진 승계 + 집단소송(10-Q).
# 반응일: 실적 8-K는 모두 장 마감 뒤(20:0xZ·21:0xZ) → 다음 거래일, 승계 8-K 4/7 20:35Z → 4/8, 집단소송은 법원 제출일(9/16).
NEWS_RANGE = '2025.11 ~ 2026.11'
NEWS = [
    ('green', '2026년 11월 4일 — Q3 2026 실적', '2026-11-05',
     '매출 $2.18B(+55%) · 계속사업 희석 EPS $4.30(1년 전 $2.45) · 자사주 매입 한도 $3.2B 증액(10월 말 남은 한도 $3.6B)', 'q3', 'AppLovin 실적 보도자료 (SEC 8-K)'),
    ('red', '2026년 9월 16일 — 새 주주 집단소송 제기', '2026-09-16',
     '2026-02-12~08-05 광고 모델 개선 속도·광고 생성 도구 일정 진술이 거짓이었다는 주장 — 회사는 근거 없다고 반박', 'tenq', 'AppLovin Q3 2026 10-Q (SEC)'),
    ('red', '2026년 8월 5일 — Q2 2026 실적', '2026-08-06',
     '매출 $1.92B(+53%) · 계속사업 희석 EPS $3.76(1년 전 $2.26)', 'q2', 'AppLovin 실적 보도자료 (SEC 8-K)'),
    ('green', '2026년 5월 6일 — Q1 2026 실적', '2026-05-07',
     '매출 $1.84B(+59%) · 계속사업 희석 EPS $3.56(1년 전 $2.10)', 'q1', 'AppLovin 실적 보도자료 (SEC 8-K)'),
    ('neutral', '2026년 4월 7일 — 경영진 승계 계획', '2026-04-08',
     'CTO와 최고관리법무책임자 교체(7·8월), Craig Billings 독립 이사회 의장 — Adam Foroughi CEO 유임', 'succ', 'AppLovin 공시 (SEC 8-K)'),
    ('red', '2026년 2월 11일 — Q4 2025 실적', '2026-02-12',
     '매출 $1.66B(+66%) · 계속사업 희석 EPS $3.24(1년 전 $1.72) · FY2025 계속사업 매출 $5.48B(+70%)·희석 EPS $10.04', 'q4', 'AppLovin 실적 보도자료 (SEC 8-K)'),
    ('neutral', '2025년 11월 5일 — Q3 2025 실적', '2025-11-06',
     '매출 $1.41B(+68%) · 계속사업 희석 EPS $2.45(1년 전 $1.24)', 'q3p', 'AppLovin 실적 보도자료 (SEC 8-K)'),
]
ANALYST = {'rating': 'Buy', 'n': 36, 'nt': 26, 'mean': 509.96, 'median': 520, 'low': 340, 'high': 710, 'sb': 24, 'b': 6, 'h': 6, 's': 0, 'ss': 0}
ANALYST_ASOF = '2026-12-19'
# 미완성 카드 표시(2026-11-08 사용자 규칙, OXY·EW 방식).
INCOMPLETE_SHORT = 'SEC 전자 자료에 설비투자 값이 없어 현금흐름 칸 보류'
INCOMPLETE_WHY = '2024년부터 설비투자를 현금흐름표에 따로 적지 않아(기타 투자 활동에 합침) SEC 전자 자료에 값이 없다 — 보도자료 값은 있지만 엔진 입력에 없는 값을 어떻게 채울지 정한 규칙이 없어 PCR·현금흐름 내재가치와 종합 판정을 보류한다'
POST = [r"""
import re as _re0
_w = '2024년부터 설비투자를 현금흐름표에 따로 적지 않아(기타 투자 활동에 합침) SEC 전자 자료에 값이 없다 — 보도자료 값은 있지만 엔진 입력에 없는 값을 어떻게 채울지 정한 규칙이 없어 PCR·현금흐름 내재가치와 종합 판정을 보류한다'
_hv = '<span class="meta-value" data-verdict style="font-size:22px;color:var(--gold);">판정 보류</span>'
if _hv in h and 'data-incomplete' not in h:
    h = h.replace(_hv, _hv + '<span data-incomplete style="display:block;font-size:12px;line-height:1.35;color:var(--text3);margin-top:2px;">미완성 — SEC 전자 자료에 설비투자 값이 없어 현금흐름 칸 보류</span>', 1)
h = h.replace('이 종목은 현금흐름 내재가치를 계산하지 않는다(보험사 등 — 영업이익·설비투자 구조가 맞지 않는다).', '미완성 카드다 — ' + _w + '(자기 이력·동종업 점수는 참고로 둔다).')
h = h.replace('이 종목은 현금흐름 내재가치를 계산하지 않는다.', '미완성 — SEC 전자 자료에 설비투자 값이 없어 현금흐름 칸 보류. 미완성 카드 규칙에 따라 종합 판정과 함께 현금흐름 내재가치도 보류했다.')
h = _re0.sub(r'<div class="note">미완성 카드다 — .*?</div>', '', h, count=1, flags=_re0.S)
h = h.replace("if (r) r.textContent = '내재가치를 계산하지 못했다 — ' + (D.unavailable || '입력 부족');", "if (r) r.textContent = '';")
h = h.replace('현금흐름 미적용', '현금흐름 보류(미완성)')
h = h.replace('내재가치를 계산하지 못했다 — 판정 보류 — ', '미완성 카드 — ')
h = h.replace('계산 불가 — 판정 보류 — ', '미완성 — ')
h = h.replace('계산 불가 — 미완성 — ', '미완성 — ')
h = h.replace("c.title = '계산 불가 — ' + why;", "c.title = why;")
h = _re0.sub(r'(<div class="verdict-summary-head">[^<]*)<span class="tag">[^<]*</span>', r'\1<span class="tag">SEC 전자 자료에 설비투자 값이 없어 현금흐름 칸 보류</span>', h, count=1)
h = _re0.sub(r'<div class="bb-row bear"><span class="bb-icon">▼</span><span class="bb-head">밸류</span>.*?</div>\n?', '', h, count=1, flags=_re0.S)
h = _re0.sub(r'<div class="bb-row bull"><span class="bb-icon">▲</span><span class="bb-head">밸류</span>.*?</div>\n?', '', h, count=1, flags=_re0.S)
"""]


# ── 자동 카드 — 단일 보고 부문(광고, 앱 사업 매각 뒤). seg_map_propose 1판 '전부 맞음'(2026-12-06) ──
AUTO = True
SEG_MAP = {
 "concepts": ["us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax"],
 "axis": "us-gaap:StatementBusinessSegmentsAxis",
 "extra": {},
 "members": {"app:ReportableSegmentMember": ["광고", "#0b1f44"]},
 "ignore": []
}
