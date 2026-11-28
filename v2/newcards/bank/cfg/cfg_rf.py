# RF 은행 카드 설정 — bank_fill.py(사전 등록 8판). 분기마다 손으로 고치는 값은 없다.
# ANALYST는 토요일 실행(fetch_analyst.py)이 고친다.
CIK = '0001281761'
CO = 'Regions Financial'
REV_TAG = ('NoninterestIncome', 'InterestIncomeExpenseNet')   # GAAP 총수익 = 비이자수익 + 순이자수익(Q3 2026 675 + 1,298 = $1,973M, 보도자료 Total revenue (GAAP)와 같음) — Revenues 태그 없음
PB = ['PNC', 'USB', 'MTB', 'HBAN', 'KEY', 'CFG']   # 비교 차트에 그릴 은행 6곳(값이 없으면 빠진다)
COLOR = '#5d9732'
BV_NOTE = "회사 TBVPS($12.65, 2026-09-30)는 영업권·무형자산 관련 이연법인세 $146M을 더해 우리 값($12.49)보다 약 1.3% 크다. 회사 BVPS $19.38은 우리 값과 거의 같다"   # Q3 2026 실적 보충표 대조 2026-11-28
ANALYST = {'rating': 'Hold', 'n': 23, 'nt': 21, 'mean': 31.33, 'median': 31, 'low': 28, 'high': 35, 'sb': 5, 'b': 2, 'h': 13, 's': 1, 'ss': 2}
ANALYST_ASOF = '2026-11-28'
NEWS = []   # 손 뉴스 없음 — 실적 보도자료 8-K는 news_auto.py가 넣는다
NEWS_DAYS = 400
