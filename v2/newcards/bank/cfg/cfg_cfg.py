# CFG 은행 카드 설정 — bank_fill.py(사전 등록 8판). 분기마다 손으로 고치는 값은 없다.
# ANALYST는 토요일 실행(fetch_analyst.py)이 고친다.
CIK = '0000759944'
CO = 'Citizens Financial Group'
REV_TAG = ('NoninterestIncome', 'InterestIncomeExpenseNet')   # GAAP 총수익 = 비이자수익 + 순이자수익(Q3 2026 647 + 1,675 = $2,322M, Revenues 태그와 같음)
PB = ['PNC', 'USB', 'MTB', 'RF', 'KEY', 'HBAN']   # 비교 차트에 그릴 은행 6곳(값이 없으면 빠진다)
COLOR = '#008555'
BV_NOTE = "회사 TBVPS($35.78, 2026-09-30)는 영업권·무형자산 관련 이연법인세 $438M을 더해 우리 값보다 약 3% 크다. 회사 BVPS $54.49는 우리 값과 같다"   # Q3 2026 보도자료 TBVPS 계산표 대조 2026-11-28
ANALYST = {'rating': 'Strong Buy', 'n': 20, 'nt': 18, 'mean': 77.58, 'median': 77, 'low': 65, 'high': 90, 'sb': 13, 'b': 5, 'h': 2, 's': 0, 'ss': 0}
ANALYST_ASOF = '2026-12-05'
NEWS = []   # 손 뉴스 없음 — 실적 보도자료 8-K는 news_auto.py가 넣는다
NEWS_DAYS = 400
