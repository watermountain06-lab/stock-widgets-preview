# KEY 은행 카드 설정 — bank_fill.py(사전 등록 8판). 분기마다 손으로 고치는 값은 없다.
# 자사주 매입은 자본변동표 자기주식 취득액 TreasuryStockValueAcquiredCostMethod(bank_rim.BUY_TAGS — 현금 태그가 2023-12에 멈춤).
# ANALYST는 토요일 실행(fetch_analyst.py)이 고친다.
CIK = '0000091576'
CO = 'KeyCorp'
REV_TAG = ('NoninterestIncome', 'InterestIncomeExpenseNet')   # GAAP 총수익 = 비이자수익 + 순이자수익(Q3 2026 744 + 1,300 = $2,044M, 보도자료 Total revenue) — Revenues 태그($2,052M)는 과세 환산(TE) 조정이 섞였다
PB = ['PNC', 'USB', 'MTB', 'RF', 'CFG', 'HBAN']   # 비교 차트에 그릴 은행 6곳(값이 없으면 빠진다)
COLOR = '#cc0000'
BV_NOTE = "회사 BVPS($15.01)·TBVPS($12.35, 2026-09-30)는 우선주를 자본잉여금 차감 뒤 $1,927M으로 빼고, 우리 값은 재무상태표 우선주 $1,975M을 빼 약 0.3~0.4% 작다. 회사도 TBVPS에 이연법인세를 더하지 않는다"   # Q3 2026 보도자료 TCE 계산표 대조 2026-11-28
TBV_FOOT = 'KEY는 회사도 이연법인세를 더하지 않는다 — 우선주를 재무상태표 금액으로 빼 회사 발표 TBVPS보다 약 0.4% 작다'   # 공통 각주 괄호 대신(bank_fill)
ANALYST = {'rating': 'Buy', 'n': 21, 'nt': 19, 'mean': 24.93, 'median': 24, 'low': 21.5, 'high': 40.08, 'sb': 9, 'b': 3, 'h': 9, 's': 0, 'ss': 0}
ANALYST_ASOF = '2026-12-19'
NEWS = []   # 손 뉴스 없음 — 실적 보도자료 8-K는 news_auto.py가 넣는다
NEWS_DAYS = 400
