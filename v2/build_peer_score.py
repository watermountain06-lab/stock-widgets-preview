#!/usr/bin/env python3
"""동종업 대비 밸류에이션 점수 — 같은 GICS 섹터 안에서 배수 순위를 매긴다.

왜 자기 이력만으로는 모자란가
------------------------------
`build_multiple_history.py`는 "이 종목의 배수가 **자기 5년 분포**에서 하위 몇 %인가"를
점수로 준다. NVDA는 89.2점이다(2026-09-23 PCR 짝맞춤 수정 후). 그런데 그 질문은 "다른 회사 대신 이걸 사야 하나"에
답하지 않는다. 계속 비싸지기만 한 종목은 자기 이력 대비로는 영원히 비싸고, 계속
싸지는 종목은 영원히 싸다.

같은 섹터 안에서 다시 세면 답이 달라진다. NVDA는 동종업 대비 47.5점이다. **44점이
벌어진다** — 이익 기준(PER)으로는 25종목 중 6위로 싸지만 자산·매출 기준(PBR·PSR)으로는
하위권이다. 마진이 예외적이라 같은 매출·자산에서 훨씬 많은 이익을 뽑기 때문이다.
두 점수를 평균으로 뭉개면 이 사실이 사라지므로 카드는 둘을 **나란히** 싣는다.

어떻게 세는가
-------------
섹터는 `v2/sectors.json`(GICS 11 분류, 70종목). 배수는 각 종목의
`site_data/valuation_base/{T}.json`에 있는 `value0`을 `site_data/stocks.json`의
현재 종가로 환산해 만든다(`price-ratio`는 비례, `ev-delta`는 EV에 시총 변화분을 더함).
**네트워크를 쓰지 않는다** — 70종목 SEC 조회는 429를 부른다.

점수는 배수마다 `100 - (나보다 싼 동종업 비율)`이다. 배수가 낮을수록 싸므로 점수가
높다. 다섯 배수의 단순평균이 최종값이다.

일부러 하지 않은 것
-------------------
- **피어를 손으로 고르지 않는다.** 카드의 `MULTIPLE_DATA`는 배수마다 AVGO·AMD·TSM을
  손으로 골라 두세 개만 쓰는데, 고르는 근거가 파일에 없고 날짜도 없다. 여기서는
  섹터 전체를 쓴다. 표본이 3개에서 25개로 늘고, 무엇을 넣고 뺄지 고민할 여지가 없다.
- **가중치를 주지 않는다.** 다섯 배수 단순평균이다. 업종별 가중은 근거가 생기면 붙인다.
- **회계 기준 차이를 보정하지 않는다.** IT 섹터에 TSM(IFRS)·ASML이 섞여 있고 파운드리와
  팹리스는 자산집약도가 다르다. 보정하려면 다시 손으로 고르는 일이 되므로, 보정 대신
  **표본 수를 늘려** 개별 차이가 순위에 미치는 영향을 줄였다. 한 종목이 순위를 뒤집지
  못한다는 뜻이지 비교가 공정해졌다는 뜻은 아니다.

무엇을 버리는가
---------------
- `frozen: true`인 배수. 그 값은 일부러 갱신을 멈춘 것이라 현재가로 환산하면 틀린다.
- `value0`이 없거나 0 이하인 배수(적자 종목의 음수 PER 등).
- 남은 표본이 `MIN_PEERS`개 미만인 배수. 서너 종목의 순위는 순위가 아니다.

사용법
------
    python3 v2/build_peer_score.py NVDA
    python3 v2/build_peer_score.py NVDA --json v2/NVDA_peer_score.json
    python3 v2/build_peer_score.py NVDA --self v2/NVDA_multiples.json
    python3 v2/build_peer_score.py NVDA --self v2/NVDA_multiples.json --card   # 카드 블록 교체
"""
import argparse
import json
import os
import statistics
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SECTORS = os.path.join(REPO, "v2", "sectors.json")
SECTOR_BORROW = {"Communication Services": ["Information Technology"],
                 # AMZN·HD·TSLA 3종목뿐(2026-09-24 사용자 결정, AMZN)
                 "Consumer Discretionary": ["Information Technology"]}
# 종목 단위 예외(2026-09-25 사용자 결정). SPCX는 산업재(3~5종목뿐)인데 스타링크·AI 비중이 커 IT를 빌린다.
# 섹터 규칙으로 두면 GE·CAT·DE·RTX·GEV까지 IT 고배수와 비교돼 "싸다"로 기울 수 있어(Fable) 종목만 예외로 했다.
TICKER_BORROW = {"SPCX": ["Information Technology"]}
# 사이트 유니버스로는 표본이 모자란 섹터를 S&P500 같은 섹터 전체로 넓힌다(2026-09-27 사용자 결정, LLY).
# 헬스케어 카드 종목은 7개뿐이라 배수마다 동종업 2~6곳이었다. 파일은 v2/adapters/sector_universe.py가
# 카드와 같은 엔진(build_multiple_history)으로 기준일 배수를 계산해 만든다. 이 섹터는 valuation_base를 섞지 않는다.
SECTOR_UNIVERSE = {"Health Care": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "health_care.json"),
                   # 카드 유니버스 필수소비재 6종목 → S&P500 34종목(2026-09-27 사용자 결정, WMT)
                   "Consumer Staples": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "consumer_staples.json"),
                   "Energy": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "energy.json"),
                   # 카드 유니버스 산업재 2~4종목 → S&P500 81종목(2026-09-30 사용자 결정, CAT)
                   "Industrials": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "industrials.json"),
                   # 카드 유니버스 소재는 LIN 1종목뿐 → S&P500 소재 26종목(2026-10-01, Claude 추천·사용자 위임 — 리뷰 때 확인)
                   "Materials": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "materials.json"),
                   # 부동산·유틸리티는 카드 유니버스에 종목이 없다 → S&P500 섹터(2026-10-02, Claude 추천·사용자 위임 — 리뷰 때 확인).
                   # 부동산 파일은 PSR 60배 초과·0 값을 데이터 오류로 뺐다(파일 note).
                   "Real Estate": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "real_estate.json"),
                   "Utilities": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "utilities.json")}
# 종목별 비교군(섹터 전체가 맞지 않는 종목). V: 카드 유니버스 금융 10곳은 은행·증권이라 결제망과 배수가 맞지 않아
# S&P500 결제 8곳 + 거래소·데이터 9곳(2026-09-27 사용자 결정). 섹터 규칙보다 앞선다.
TICKER_UNIVERSE = {"V": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "payments_exchanges.json"),
                   # MA도 V와 같은 결제·거래소 비교군(2026-09-29)
                   "MA": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "payments_exchanges.json"),
                   # HD: 카드 유니버스 경기소비재+IT 대신 S&P500 경기소비재 47종목(2026-10-01 사용자 결정). 섹터 전체에 걸지 않은 것은
                   # 이미 커밋된 AMZN·TSLA 카드의 비교군을 바꾸지 않기 위해서다(다음 경기소비재 카드 때 다시 묻는다).
                   "HD": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "consumer_discretionary.json"),
                   # DHI: HD와 같은 S&P500 경기소비재 비교군(2026-10-24 사용자 결정 — 카드 유니버스 경기소비재+IT로는 IT와 비교돼 98.6점)
                   "DHI": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "consumer_discretionary.json"),
                   # VZ: 커뮤니케이션 섹터는 IT를 빌려 쓰는데(GOOGL·META) 통신사가 IT와 비교되면 모든 배수가 가장 싸다(98.6점) →
                   # S&P500 커뮤니케이션 22종목(2026-10-01, Claude 추천·사용자 위임). 섹터 전체에 걸지 않은 것은 커밋된 GOOGL·META·NFLX를 바꾸지 않기 위해서다.
                   "VZ": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "communication_services.json"),
                   # TMUS: VZ와 같은 통신사라 같은 비교군(2026-10-01, Claude 추천·사용자 위임). 기본 섹터 34종목이면 모든 배수가 2~3위였다(95.4점).
                   "TMUS": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "communication_services.json"),
                   # DIS: VZ·TMUS와 같은 커뮤니케이션 비교군(2026-10-01, Claude 추천·사용자 위임). 기본 섹터(IT 포함 34종목)면 91.3점.
                   "DIS": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "communication_services.json"),
                   "TTWO": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "communication_services.json"),   # 2026-10-24 사용자 승인(카드 표시와 맞춤)
                   # BLK: 카드 유니버스 금융은 은행·결제라 자산운용사와 맞지 않고 표본도 모자랐다(PER·PBR만 남음) →
                   # S&P500 자산운용·수탁은행 12종목(2026-10-01, Claude 추천·사용자 위임 — 리뷰 때 확인)
                   "BLK": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "asset_managers.json"),
                   # T: VZ·TMUS와 같은 통신사라 같은 비교군(2026-10-02, Claude 추천·사용자 위임 — 리뷰 때 확인)
                   "T": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "communication_services.json"),
                   # MCD: HD와 같은 S&P500 경기소비재 비교군(2026-10-02, Claude 추천·사용자 위임 — 리뷰 때 확인). 카드 유니버스 경기소비재+IT면 외식업이 IT와 섞인다.
                   "MCD": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "consumer_discretionary.json"),
                   # TJX: HD·MCD와 같은 S&P500 경기소비재 비교군(2026-10-02, Claude 추천·사용자 위임 — 리뷰 때 확인). 할인 의류 소매.
                   "TJX": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "consumer_discretionary.json"),
                   # BX: BLK와 같은 S&P500 자산운용·수탁은행 비교군(2026-10-02, Claude 추천·사용자 위임 — 리뷰 때 확인). 대체투자 운용사.
                   "BX": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "asset_managers.json"),
                   # CB: 카드 유니버스 금융은 은행·결제라 보험사와 맞지 않다 → S&P500 손해·종합·생명보험 16곳(중개사 제외, 2026-10-02, Claude 추천 — 리뷰 때 확인)
                   "CB": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "insurers.json"),
                   # MRSH: S&P500 보험 중개사는 5곳뿐(MIN_PEERS 8 미만) → 중개사 + 결제·거래소·금융 데이터(수수료형 자산 경량 서비스) 24곳
                   # (2026-10-18 사용자 결정 — sector_universe.py --sub "Insurance Brokers,Transaction & Payment Processing Services,Financial Exchanges & Data" --name brokers_fees)
                   "MRSH": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "brokers_fees.json"),
                   # PGR: CB와 같은 S&P500 보험사 비교군(2026-10-02)
                   "PGR": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "insurers.json"),
                   # BKNG: HD·MCD·TJX와 같은 S&P500 경기소비재 비교군(2026-10-02, Claude 추천 — 리뷰 때 확인)
                   "BKNG": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "consumer_discretionary.json"),
                   # 2026-10-25 사용자 결정(카드 세션 4번): S&P500 경기소비재(HD·DHI와 같은 비교군)
                   "WYNN": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "consumer_discretionary.json"),
                   # GRMN: 경기소비재 비교군(2026-10-28 — 없으면 옛 경로 경기소비재 + IT 카드 유니버스로 떨어졌다, Fable r1)
                   "GRMN": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "consumer_discretionary.json"),
                   # EBAY: 경기소비재 비교군(2026-10-30 — 없으면 옛 경로 경기소비재 + IT 카드 유니버스로 떨어져 72.7, 지정 파일로는 27.4, Codex r1)
                   "EBAY": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "consumer_discretionary.json"),
                   "NCLH": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "consumer_discretionary.json"),
                   "APTV": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "consumer_discretionary.json"),
                   "LVS": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "consumer_discretionary.json"),
                   "LULU": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "consumer_discretionary.json"),
                   "DPZ": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "consumer_discretionary.json"),
                   "DECK": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "consumer_discretionary.json"),
                   "RL": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "consumer_discretionary.json"),
                   "NVR": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "consumer_discretionary.json"),
                   "LEN": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "consumer_discretionary.json"),
                   "HAS": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "consumer_discretionary.json"),
                   "GPC": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "consumer_discretionary.json"),
                   "TSCO": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "consumer_discretionary.json"),
                   "BBY": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "consumer_discretionary.json"),
                   "TPR": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "consumer_discretionary.json"),
                   "PHM": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "consumer_discretionary.json"),
                   "DRI": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "consumer_discretionary.json"),
                   "ULTA": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "consumer_discretionary.json"),
                   "WSM": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "consumer_discretionary.json"),
                   "EXPE": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "consumer_discretionary.json"),
                   "CCL": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "consumer_discretionary.json"),
                   "CMG": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "consumer_discretionary.json"),
                   # 2026-10-25 사용자 결정(카드 세션 4번): S&P500 커뮤니케이션(VZ·TTWO와 같은 비교군)
                   "FOX": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "communication_services.json"),
                   "FOXA": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "communication_services.json"),
                   "NWSA": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "communication_services.json"),
                   "CHTR": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "communication_services.json"),
                   "ECHO": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "communication_services.json"),
                   "OMC": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "communication_services.json"),
                   "LYV": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "communication_services.json"),
                   # 2026-10-25 사용자 결정(카드 세션 4번): 보험(PGR·CB와 같은 비교군, EG는 파일 밖 재보험사)
                   "AIZ": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "insurers.json"),
                   "WRB": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "insurers.json"),
                   "L": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "insurers.json"),
                   "CINF": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "insurers.json"),
                   "ACGL": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "insurers.json"),
                   "EG": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "insurers.json"),
                   # 2026-10-25 사용자 결정(카드 세션 4번): 보험 중개·수수료(AJG·AON·MRSH가 같은 파일)
                   "BRO": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "brokers_fees.json"),
                   "WTW": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "brokers_fees.json"),
                   # 2026-10-25 사용자 결정(카드 세션 4번): 자산운용(BLK·BX와 같은 비교군, RJF는 파일 밖 — 자산관리 AMP와 가장 가까움)
                   "BEN": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "asset_managers.json"),
                   "IVZ": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "asset_managers.json"),
                   "TROW": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "asset_managers.json"),
                   "RJF": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "asset_managers.json"),
                   # 2026-10-25 사용자 결정(카드 세션 4번): 결제·거래소·데이터(V·MA와 같은 비교군, SYF는 MA와 연결 — 사용자 결정)
                   "GPN": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "payments_exchanges.json"),
                   "FIS": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "payments_exchanges.json"),
                   "FISV": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "payments_exchanges.json"),
                   # PYPL: 결제·거래소 비교군(2026-10-28 사용자 승인 — 없으면 카드 유니버스 금융으로 떨어져 동종업이 기권했다, Fable r1)
                   "PYPL": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "payments_exchanges.json"),
                   "CPAY": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "payments_exchanges.json"),
                   "JKHY": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "payments_exchanges.json"),
                   "XYZ": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "payments_exchanges.json"),
                   "FDS": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "payments_exchanges.json"),
                   "SYF": os.path.join(os.path.dirname(os.path.abspath(__file__)), "peer_universe", "payments_exchanges.json")}
STOCKS = os.path.join(REPO, "site_data", "stocks.json")
VBASE = os.path.join(REPO, "site_data", "valuation_base")

METRICS = ["per", "pbr", "psr", "pcr", "evebitda"]
LABELS = {"per": "PER", "pbr": "PBR", "psr": "PSR",
          "pcr": "PCR", "evebitda": "EV/EBITDA"}
MIN_PEERS = 8          # 이보다 적으면 그 배수는 버린다


def load_sectors():
    d = json.load(open(SECTORS))
    return {k: v for k, v in d.items() if not k.startswith("_")}


def load_prices(session=None):
    """비교 종목 종가(site_data/stocks.json). session을 주면 그 거래일(없으면 그 전 마지막 거래일)의 파일을 git 이력에서 읽는다.

    카드 자신의 배수는 카드를 만든 날(자기 이력 창의 끝) 값인데 비교 종목을 오늘 종가로 환산하면 날짜가 섞여, 카드를
    다시 계산할 때마다 비교 종목 주가 움직임만으로 점수가 바뀌었다(2026-10-04 Fable — 34장 중 30장이 가격 차이뿐, FTNT는
    10/1 가격이면 30.0·10/2면 29.2로 표가 오갔다). 그래서 카드 날짜의 종가로 맞춘다.
    """
    if session is None:
        d = json.load(open(STOCKS))["tickers"]
    else:
        d = _stocks_at(session)["tickers"]
    rows = d.values() if isinstance(d, dict) else d
    return {r["ticker"]: r for r in rows}


_STOCKS_CACHE = {}


def _stocks_at(session):
    """priceSession ≤ session 가운데 가장 늦은 거래일의 stocks.json(작업 트리 파일 포함).

    커밋 순서와 거래일 순서가 다를 수 있어(나중 커밋이 옛 가격을 담는 경우) 모든 판을 보고 거래일로 고른다(Codex).
    """
    import subprocess
    if session in _STOCKS_CACHE:
        return _STOCKS_CACHE[session]
    if "_all" not in _STOCKS_CACHE:
        rel = os.path.relpath(STOCKS, REPO)
        snaps = [json.load(open(STOCKS))]
        for h in subprocess.run(["git", "-C", REPO, "log", "--format=%H", "--", rel], capture_output=True, text=True).stdout.split():
            try:
                snaps.append(json.loads(subprocess.run(["git", "-C", REPO, "show", f"{h}:{rel}"], capture_output=True, text=True).stdout))
            except ValueError:
                continue
        _STOCKS_CACHE["_all"] = [d for d in snaps if isinstance(d.get("priceSession"), str)]
    ok = [d for d in _STOCKS_CACHE["_all"] if d["priceSession"] <= session]
    if not ok:
        raise SystemExit(f"{session} 이전 stocks.json이 git 이력에 없다")
    best = max(ok, key=lambda d: d["priceSession"])      # 같은 거래일이 여럿이면 앞(작업 트리·최근 커밋)이 먼저라 그것
    _STOCKS_CACHE[session] = best
    return best


def multiples_now(ticker, prices):
    """`value0`을 현재 종가로 환산한 배수. 못 구하면 그 배수는 빠진다."""
    path = os.path.join(VBASE, f"{ticker}.json")
    if not os.path.exists(path):
        return {}, None
    base = json.load(open(path))
    p0 = float(base["p0"])
    row = prices.get(ticker) or {}
    close = (row.get("price") or {}).get("close")
    if not close or p0 <= 0:
        return {}, base.get("cardAsOf")
    out = {}
    for m in base.get("metrics", []):
        if m.get("value0") is None or m.get("frozen"):
            continue
        v0 = float(m["value0"])
        if v0 <= 0:
            continue
        if m.get("method") == "ev-delta":
            ev0, mcap0 = float(m["ev0"]), float(m["mcap0"])
            ev = ev0 + (mcap0 * close / p0 - mcap0)
            out[m["metric"]] = ev / (ev0 / v0)       # EBITDA = ev0 / v0
        else:
            out[m["metric"]] = v0 * close / p0
    return out, base.get("cardAsOf")


SELF_KEYS = {"PER": "per", "PBR": "pbr", "PSR": "psr",
             "PCR": "pcr", "EV/EBITDA": "evebitda"}


def self_multiples(path):
    """본인 배수는 카드가 화면에 쓰는 값과 같아야 한다.

    동종업 값은 각 카드의 `valuation_base`에서 오는데, NVDA의 경우 그 기준선이
    **희석 가중평균 주식수**(24.285B)로 만들어져 있고 v2의 내재가치·백분위는
    **발행주식수**(24.100B, SEC dei)를 쓴다. 0.7% 차이지만 PBR이 24.1x와
    24.3x로, PCR이 43.4x와 43.8x로 갈린다. 카드가 한 화면에서 같은 배수를 두
    값으로 보여주는 것보다, 본인만 카드와 같은 기준으로 세는 편이 낫다고 봤다.
    동종업 기준과 0.7% 어긋나지만 순위는 한 칸 안에서 움직인다(실측).
    """
    d = json.load(open(path))["multiples"]
    # 오늘 분모가 0 이하(currentNote "negative")면 값 대신 NEGATIVE — 동종업 꼴찌로 센다.
    # 분모를 못 구한 날("missing")은 넣지 않아 그 배수가 빠진다.
    # PER 해당 없음(A3, currentNote "per_na")·PBR 해당 없음(자본 음수, C11 "pbr_na")은 동종업 비교에도 넣지 않는다.
    return {SELF_KEYS[k]: (v["current"] if v.get("current") is not None else NEGATIVE)
            for k, v in d.items() if k in SELF_KEYS and v.get("currentNote") not in ("per_na", "pbr_na")
            and (v.get("current") is not None or v.get("currentNote") == "negative")}


NEGATIVE = "negative"
PEER_NEG_DROP = {"evebitda", "pbr"}   # C11


def peer_per_na(t, mp):
    """동종 카드의 PER 해당 없음. 매일 실행이 카드를 동시에 만들 때는 실행 전에 떠 둔 값(V2_PERNA_SNAPSHOT)을 읽는다 —
    다른 카드가 쓰는 중이거나 실패로 되돌릴 파일을 읽지 않게, 순서와 상관없이 같은 값이 되게(Codex 2026-10-23)."""
    snap = os.environ.get("V2_PERNA_SNAPSHOT")
    if snap:
        return bool(json.load(open(snap)).get(t))
    return os.path.exists(mp) and bool(json.load(open(mp)).get("perNA"))


UNIVERSE_NAME = {"BFB": "BF.B"}   # 사이트 티커 → 비교군(S&P500) 파일 표기


def rank_score(mine, peers_all):
    """한 배수의 동종업 순위 점수 → (적자가 아닌 동종 값의 정렬 목록, 나보다 싼 동종 종목 수, 점수 0~100).

    본인이 적자(NEGATIVE)면 동종업이 어떻든 0점이다(N5, research/n5_peer_negative_prereg.md — 2026-12-11에 새로 정한 규칙).
    예전에는 본인 적자도 100 − (적자 아닌 동종 수 ÷ 전체 동종 수) × 100으로 계산해서, 동종업에 적자가 섞이면 0보다 높게,
    동종업이 전부 적자면 100점(가장 싸다)이 나왔다. 결정 H(C11, 2026-10-04)는 동종 종목의 적자를 어떻게 셀지만 정했고
    본인 적자의 점수는 정하지 않았다 — 이 규칙은 그 취지(적자는 싸지 않다)를 본인 쪽으로 넓힌 것이다.
    은행 카드(adapters/bank_card.peer_scores)의 본인 적자 0점과 결과가 같다. 순위(cheaper + 1)는 바꾸지 않았다 —
    본인 적자의 순위는 적자가 아닌 동종 수 + 1이고, 동종 적자가 섞이면 순위로 계산한 점수와 이 0점이 다르다.
    본인이 적자가 아니면 그대로다: 동종 종목의 적자는 나보다 싸지 않은 것으로 세고 분모에는 남는다."""
    peers = sorted(v for v in peers_all if v != NEGATIVE)
    if mine == NEGATIVE:
        return peers, len(peers), 0.0
    cheaper = sum(1 for x in peers if x < mine)
    return peers, cheaper, 100 - cheaper / len(peers_all) * 100


def peer_score(ticker, sectors, prices, self_path=None):
    sector = sectors.get(ticker)
    if not sector:
        sys.exit(f"{ticker}: v2/sectors.json에 섹터가 없다")
    # 표본이 작은 섹터는 가까운 큰 섹터를 빌려 온다(2026-09-24 사용자 결정, GOOGL).
    # GICS가 2018년 GOOGL·META를 IT에서 Communication Services로 옮겼고 이 유니버스에서는
    # 그 섹터가 6종목뿐이라 순위가 서지 않는다. 한 방향이다 — IT 종목의 동종업은 IT만 쓴다.
    borrowed = SECTOR_BORROW.get(sector, []) + TICKER_BORROW.get(ticker, [])
    # 종목별로 다른 섹터를 빌리기로 정한 종목(TICKER_BORROW — SPCX는 IT)은 섹터 파일을 쓰지 않는다. 산업재 파일을
    # 등록하자(CAT, 2026-09-30) 섹터가 산업재인 SPCX가 S&P500 산업재와 비교될 뻔했다(Fable).
    uni = TICKER_UNIVERSE.get(ticker) or (None if ticker in TICKER_BORROW else SECTOR_UNIVERSE.get(sector))
    if uni and os.path.exists(uni):
        u = json.load(open(uni))
        # 비교군 파일이 S&P 표기(점 — BF.B)로 담은 같은 회사도 뺀다(사이트 티커 BFB, 2026-11-07)
        data = {t: dict(m) for t, m in u["tickers"].items() if t != ticker and t != UNIVERSE_NAME.get(ticker)}
        asof = {t: u["asOf"] for t in data}
        group = list(data) + [ticker]
        sector = f"{sector} (S&P500 {len(u['tickers'])}종목)"
    else:
        group = [t for t in sectors if sectors[t] == sector or sectors[t] in borrowed]
        data, asof = {}, {}
        for t in group:
            data[t], asof[t] = multiples_now(t, prices)
            # 카드 유니버스 동종 종목도 A3(C9) — 그 카드가 PER 해당 없음이면 기준선 값이 양수여도 PER 비교에서 뺀다
            mp = os.path.join(os.path.dirname(os.path.abspath(__file__)), f"{t}_multiples.json")
            if t != ticker and peer_per_na(t, mp):
                data[t].pop("per", None)
    core = per_na = pbr_na = False
    if self_path and os.path.exists(self_path):
        data[ticker] = {**data.get(ticker, {}), **self_multiples(self_path)}
        # 오늘 분모를 못 구한 배수("missing")는 valuation_base 쪽 값도 지워 순위에서 뺀다(Codex 2차).
        for k, v in json.load(open(self_path))["multiples"].items():
            if k in SELF_KEYS and v.get("currentNote") in ("missing", "pbr_na"):
                data[ticker].pop(SELF_KEYS[k], None)
        core = json.load(open(self_path)).get("perBasis") == "core"
        per_na = bool(json.load(open(self_path)).get("perNA"))
        pbr_na = json.load(open(self_path))["multiples"].get("PBR", {}).get("currentNote") == "pbr_na"
    rows, dropped = [], []
    for m in METRICS:
        # 본인 PER이 본업 기준이면 공시 EPS 기준인 동종업 PER과 잣대가 다르다. 동종업 전체를
        # 본업 기준으로 다시 계산하기 전까지는 PER을 동종업 점수에서 뺀다(Codex 지적, 2026-09-24).
        if m == "per" and per_na:
            dropped.append((m, "본인 PER 해당 없음 — 최근 4분기 GAAP 순이익률 2% 미만(A3)"))
            continue
        if m == "per" and core:
            dropped.append((m, "본인 PER은 본업 기준, 동종업은 공시 EPS 기준이라 비교에서 뺌"))
            continue
        vals = {t: v[m] for t, v in data.items() if m in v}
        # 동종 종목의 음수 EV/EBITDA(영업 적자 — A3와 같은 뜻)·PBR(자본 음수)은 비교에서 뺀다. 음수 PCR(잉여현금흐름 적자)은
        # 실제로 현금이 안 남는다는 뜻이라 그대로 가장 비싼 쪽으로 센다(C11, 2026-10-04 사용자 결정 H). 표본 수도 뺀 뒤로 센다.
        if m in PEER_NEG_DROP:
            vals = {t: v for t, v in vals.items() if t == ticker or v != NEGATIVE}
        if m == "pbr" and pbr_na:
            dropped.append((m, "본인 PBR 해당 없음 — 자본 음수(C11)"))
            continue
        if ticker not in vals:
            dropped.append((m, "본인 값 없음"))
            continue
        if len(vals) - 1 < MIN_PEERS:
            dropped.append((m, f"동종업 {len(vals)-1}개뿐"))
            continue
        mine = vals[ticker]
        # 동종업 쪽 적자(NEGATIVE, S&P500 유니버스 파일에만 있다)는 가장 비싼 쪽으로 센다 — 나보다 싸지 않다.
        # PER은 예외: 동종 종목에도 A3를 적용해(C9, 2026-10-04 사용자 결정) 적자·순이익률 2% 미만 종목은 비교군 파일에서
        # PER을 뺐다(파일의 perNA). 남은 NEGATIVE 가운데 EV/EBITDA·PBR은 위에서 뺐고(C11) PCR만 남는다.
        peers_all = [v for t, v in vals.items() if t != ticker]
        peers, cheaper, score = rank_score(mine, peers_all)
        rows.append({"metric": m, "value": mine, "rank": cheaper + 1,
                     "peers": len(peers_all), "median": statistics.median(peers) if peers else None,
                     "score": round(score, 1)})
    dates = [d for t, d in asof.items() if d and data.get(t)]
    if borrowed and not (uni and os.path.exists(uni)):   # 비교군 파일을 쓰면 빌린 섹터는 섞이지 않는다(HD 라벨, 2026-10-01)
        sector = sector + " + " + " + ".join(borrowed)
    return {"ticker": ticker, "sector": sector, "groupSize": len(group),
            "metrics": rows, "dropped": dropped,
            "score": round(sum(r["score"] for r in rows) / len(rows), 1) if rows else None,
            "peerAsOf": [min(dates), max(dates)] if dates else None}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ticker")
    ap.add_argument("--json", help="결과 저장 경로")
    ap.add_argument("--self", dest="self_path",
                    help="자기 이력 점수를 읽을 build_multiple_history 결과 JSON")
    ap.add_argument("--prices-today", action="store_true",
                    help="비교 종목을 오늘 stocks.json 종가로(기본은 카드 자기 이력 창 끝 날짜의 종가)")
    ap.add_argument("--drop", default="",
                    help="자기 이력·동종업 점수에서 뺄 배수(쉼표, per·pbr·psr·pcr·evebitda) — 보험 RIM 카드의 pcr·evebitda(사전 등록 insurer_rim_prereg §1)")
    ap.add_argument("--drop-self", default="",
                    help="자기 이력 점수에서만 뺄 배수(쉼표) — 과거 이력 데이터 오류로 자기 이력만 못 믿을 때(동종업은 그대로; D psr, 2026-11-07)")
    ap.add_argument("--card", action="store_true",
                    help="v2/<T>_full_widget.html의 VALUATION 블록을 교체한다 (--self 필요)")
    args = ap.parse_args()
    t = args.ticker.upper()

    # 비교 종목 가격은 카드 자신의 배수와 같은 날(자기 이력 창의 끝)로 — --prices-today면 오늘 파일(예전 방식)
    session = None
    if args.self_path and os.path.exists(args.self_path) and not args.prices_today:
        session = (json.load(open(args.self_path)).get("window") or [None, None])[1]
    r = peer_score(t, load_sectors(), load_prices(session), args.self_path)
    drop = {x.strip() for x in args.drop.split(",") if x.strip()}
    drop_self = drop | {x.strip() for x in args.drop_self.split(",") if x.strip()}
    if drop:   # 사전 등록으로 뺀 배수 — 점수 평균과 카드 상자에서 모두 뺀다
        r["dropped"] += [(row["metric"], "사전 등록으로 제외(보험 플로트 왜곡)") for row in r["metrics"] if row["metric"] in drop]
        r["metrics"] = [row for row in r["metrics"] if row["metric"] not in drop]
        r["score"] = round(sum(x["score"] for x in r["metrics"]) / len(r["metrics"]), 1) if r["metrics"] else None
    # 실제로 쓴 파일의 거래일 — S&P500 비교군 파일을 쓰는 카드는 종가를 쓰지 않으므로(파일 asOf 값 그대로) 비워 둔다
    _sec = load_sectors().get(t)
    _uni = TICKER_UNIVERSE.get(t) or (None if t in TICKER_BORROW else SECTOR_UNIVERSE.get(_sec))
    r["priceSession"] = None if (_uni and os.path.exists(_uni)) else \
        (_stocks_at(session) if session else json.load(open(STOCKS))).get("priceSession")
    print(f"{t} — {r['sector']} {r['groupSize']}종목 (본인 포함)")
    if r["peerAsOf"]:
        print(f"  동종업 기준일 {r['peerAsOf'][0]} ~ {r['peerAsOf'][1]}")
    print()
    print(f"  {'배수':10} {'본인':>8} {'동종업중앙':>10} {'순위':>10} {'점수':>7}")
    for row in r["metrics"]:
        vtxt = "적자" if row["value"] == NEGATIVE else f"{row['value']:.1f}"
        print(f"  {LABELS[row['metric']]:10} {vtxt:>8} {(row['median'] or 0):10.1f}"
              f" {row['rank']:4d}/{row['peers']:<5} {row['score']:7.1f}")
    for m, why in r["dropped"]:
        print(f"  {LABELS[m]:10} {'—':>8} {'버림':>10} {why:>16}")
    print(f"\n  동종업 대비 = {r['score']}")

    if args.self_path and os.path.exists(args.self_path):
        d = {k: v for k, v in json.load(open(args.self_path))["multiples"].items() if SELF_KEYS.get(k) not in drop_self}
        sc = [v["score"] for v in d.values() if v.get("score") is not None]
        s = round(sum(sc) / len(sc), 1) if sc else None
        r["selfScore"] = s
        r["selfWindow"] = json.load(open(args.self_path)).get("window")
        print(f"  자기 이력 대비 = {s if s is not None else '—'}  (창 {r['selfWindow'][0]} ~ {r['selfWindow'][1]})")
        if r["score"] is None:
            # 동종업이 MIN_PEERS보다 적은 섹터(GOOGL의 Communication Services 6종목 등)는
            # 동종업 점수가 없다. 카드 블록에는 None으로 싣고 카드가 "표본 부족"으로 보인다.
            print("\n  동종업 점수 없음 — 격차 계산 생략")
        else:
            gap = abs(s - r["score"]) if s is not None else 0
            print(f"\n  두 점수의 격차 {gap:.1f}점"
                  + (" — 평균으로 뭉개지 말 것" if gap >= 20 else ""))

    if args.json:
        json.dump(r, open(args.json, "w"), ensure_ascii=False, indent=1)
        print("\n저장:", args.json)
    if args.card:
        if "selfScore" not in r:
            sys.exit("--card는 --self와 함께 쓴다 (두 점수를 한 블록에 싣는다)")
        sd = json.load(open(args.self_path))
        write_card(t, r, {k: v for k, v in sd["multiples"].items() if SELF_KEYS.get(k) not in drop_self}, sd.get("perBasis", "diluted"), sd.get("perNA"))


SELF_KEYS = {"PER": "per", "PBR": "pbr", "PSR": "psr", "PCR": "pcr", "EV/EBITDA": "evebitda"}
BEGIN, END = "/* VALUATION:BEGIN */", "/* VALUATION:END */"


def write_card(ticker, r, self_multiples, per_basis="diluted", per_na=None):
    """밸류에이션 탭의 두 점수 상자가 읽는 블록. 요약 격자도 같은 값을 쓴다."""
    import re
    out = {
        # asOf = 비교군 재무 날짜, priceSession = 비교 종목을 환산한 종가 날짜(카드 자기 이력 창 끝, 2026-10-04)
        "peer": {"score": r["score"], "sector": r["sector"], "asOf": r["peerAsOf"], "priceSession": r.get("priceSession"),
                 "metrics": [{"metric": m["metric"], "score": m["score"],
                              "rank": m["rank"], "peers": m["peers"]} for m in r["metrics"]]},
        # perBasis "core"면 PER이 본업 이익 기준이다(v2/core_earnings.json). 카드가 라벨을 바꾼다.
        "self": {"score": r["selfScore"], "window": r["selfWindow"], "perBasis": per_basis,
                 # 동종업 상자와 같은 순서(METRICS)로 — 원본 JSON은 PER·PSR·PBR 순이다
                 "metrics": sorted(
                     [{"metric": SELF_KEYS[k], "score": v["score"], "percentile": v["percentile"],
                       "current": v.get("currentFull", v["current"]), "min": v["min"], "median": v["median"],   # 표시용 4자리(2026-11-28)
                       "max": v["max"], "days": v["days"], "currentNote": v.get("currentNote")}
                      for k, v in self_multiples.items()
                      if v.get("score") is not None or v.get("currentNote") in ("missing", "per_na", "pbr_na")],
                     key=lambda m: METRICS.index(m["metric"]))},
    }
    if per_na:
        out["perNA"] = per_na   # A3 — 카드가 적정주가·밴드 적중률·PER 행을 "해당 없음"으로 보인다
    path = os.path.join(REPO, "v2", f"{ticker}_full_widget.html")
    html = open(path, encoding="utf-8").read()
    pat = re.compile(re.escape(BEGIN) + r".*?" + re.escape(END), re.S)
    if len(pat.findall(html)) != 1:
        sys.exit(f"{path}: VALUATION 마커가 정확히 한 쌍이 아니다")
    block = f"{BEGIN}\nconst {ticker}_VALUATION = {json.dumps(out, ensure_ascii=False)};\n{END}"
    open(path, "w", encoding="utf-8").write(pat.sub(lambda _: block, html))
    print("교체:", path)


if __name__ == "__main__":
    main()
