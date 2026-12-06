# PNC 은행 카드 설정 — bank_fill.py(사전 등록 8판). 분기마다 손으로 고치는 값은 없다.
# 우선주는 재무상태표 줄이 없어 자본변동표 차원 값(pref_member)으로 읽는다(8판 §1, research/bank_v8_design.md).
# ANALYST는 토요일 실행(fetch_analyst.py)이 고친다.
CIK = '0000713676'
CO = 'PNC Financial'
REV_TAG = ('NoninterestIncome', 'InterestIncomeExpenseNet')   # GAAP 총수익 = 비이자수익 + 순이자수익(Q3 2026 2,356 + 4,206 = $6,562M, Revenues 태그와 같음)
PB = ['USB', 'TFC', 'FITB', 'MTB', 'HBAN', 'CFG']   # 비교 차트에 그릴 은행 6곳(값이 없으면 빠진다)
COLOR = '#ef7622'
BV_NOTE = "회사 TBVPS($107.64, 2026-09-30)는 영업권 밖 무형자산 $796M(재무상태표 줄 없음)까지 빼고 관련 이연법인세 $400M을 더한다 — 우리 값은 영업권만 빼고 이연법인세는 더하지 않아, 2026-01 FirstBank 인수로 무형자산이 늘어난 뒤 우리 값이 약 1% 크다(1년 전에는 0.1% 작았다). 회사 BVPS $142.17과는 거의 같다"   # Q3 2026 실적 보도자료 TBVPS 계산표 대조 2026-11-28 (dr r1: Codex·Fable)
TBV_FOOT = 'PNC는 영업권 밖 무형자산 줄이 없어 영업권만 뺀다 — 이연법인세를 더하지 않는데도 회사 발표 TBVPS보다 약 1% 크다'   # 공통 각주 괄호 대신(bank_fill, 사용자 승인 2026-11-28)
ANALYST = {'rating': 'Buy', 'n': 23, 'nt': 20, 'mean': 265.35, 'median': 269, 'low': 238, 'high': 285, 'sb': 11, 'b': 5, 'h': 7, 's': 0, 'ss': 0}
ANALYST_ASOF = '2026-12-05'
NEWS = []   # 손 뉴스 없음 — 실적 보도자료 8-K는 news_auto.py가 넣는다
NEWS_DAYS = 400
