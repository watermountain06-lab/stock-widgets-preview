#!/usr/bin/env python3
"""v2 시안: 내재가치(DCF)로 적정주가를 구한다.

왜 DCF인가
----------
카드가 지금 쓰는 두 지표는 모두 **상대 평가**다. 백분위는 "배수가 자기 과거보다
낮은가", 피어 판정은 "배수가 남들보다 낮은가"를 잰다. 둘 다 "이 회사가 그 값을
받을 만한가"에는 답하지 않는다. 그레이엄·버핏 방식은 회사가 앞으로 벌어들일
현금의 현재가치를 먼저 구하고, 주가가 거기서 얼마나 할인돼 있는지(안전마진)를
본다. 이 스크립트가 그 계산을 한다.

구조는 사용자가 기관에서 받은 Dechra DCF 모델(`~/Downloads/Dechra DCF Model (1).xlsx`)을
그대로 따른다:

    매출 → EBITDA → 감가상각 차감 → EBIT → 세금 → NOPAT
         → 설비투자·운전자본 증감 차감 → 무차입 잉여현금흐름
         → 할인 → 영구성장(GGM)과 출구배수 두 방법으로 기업가치
         → 두 값을 평균 → 순부채 차감 → 주주가치 → 주당 내재가치

Dechra 모델이 두 방법을 나란히 놓고 평균하는 이유는 둘이 크게 다르기 때문이다
(그 모델에서 £1,722m 대 £2,398m, 39% 차이). 그 격차 자체가 불확실성의 크기다.

가정은 숨기지 않는다
--------------------
DCF 결과는 성장률과 할인율에 크게 흔들린다. 그래서 (1) 모든 가정을 인자로 받아
출력에 그대로 찍고, (2) 할인율과 영구성장률을 바꿔가며 만든 민감도 표를 함께
낸다. 표의 폭이 좁으면 값을 믿을 만하고, 넓으면 그 자체가 경고다.

기초 수치는 `build_multiple_history.py`와 같은 방식으로 SEC XBRL에서 받는다
(그날까지 공시된 것만 쓰는 규칙도 같다).

사용법
------
    python3 v2/build_dcf.py NVDA --growth 45,30,22,16,12 --wacc 0.10 \
        --terminal 0.025 --exit-multiple 25
"""
import argparse
import json
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_multiple_history as bmh  # noqa: E402
import eps_oneoff as _eo  # noqa: E402  일회성 손익 장치(안건 E54)
import share_claims as _sc  # noqa: E402  카드별 전환·교환 증권 표(안건 E44 §3)
import fetch_eps_history as feh  # noqa: E402

# 이력 창 시작일. 중앙값은 창 선택에 흔들린다 — NVDA 마진 중앙값이 창을
# 2021-01로 잡으면 49.4%, 2021-07로 잡으면 56.6%다. 한곳에 고정해 둔다.
# 예외 하나: 카드 차트 시점별 띠에서 이 창으로 13분기가 안 차는 앞쪽 점(2024년 가을 이전)은 그날 최근 13분기 창을 쓴다
# (build_dcf_track.front_window_start, 2026-10-08). 헤더·판정(build_dcf_block)은 이 고정 창 그대로다.
WINDOW_START = "2021-07-01"
# 분사로 이력이 짧아진 종목의 (최근 4분기 시작 결산일, 최소 개수). GE: 계속사업(GE 에어로스페이스 단독) 재작성 값이
# 2023년 2분기부터 있어 최근 4분기 끝 2024-03-31부터 10개(2026-06까지). 3년·5년 성장률이 같은 약 2.25년 CAGR이 된다
# (2026-09-30 사용자 결정 "분사 뒤 단독 숫자만").
# SNDK: 2025-02 WDC에서 분사. 회사 공시의 단독(carve-out) 분기가 2023-10부터 있어 최근 4분기 끝 2024-09-27부터
# 8개(2026-07까지). 3년·5년 성장률이 같은 약 1.8년 CAGR이 된다(2026-10-01, GE 선례 적용).
# GEV: 2024-04 GE에서 분사. 단독(carve-out) 분기가 2023-01부터 있어 최근 4분기 끝 2023-12-31부터 11개(2026-06까지),
# 약 2.5년 CAGR(2026-10-01, SNDK와 같은 방식).
# IBM: 2021-11 Kyndryl 분사 — 2021년 분기는 재작성(계속사업) 값이 있지만 2020년 4분기는 원공시라 최근 4분기 끝 2021-12-31부터 19개,
# 약 4.5년 CAGR(2026-10-01, GE 방식).
# 1년 전 같은 기간 인수 줄이 없는(인수 없음) 종목 — 올해 누계를 최근 4분기 인수 대금으로(위 base_inputs).
# MSI: 현금흐름표 "Acquisitions and investments, net"이 회사 고유 태그 — 최근 4분기 = 2025년 4,916 − 2025 상반기 464 + 2026 상반기 224 = $4,676M
# (2025-08 Silvus $4.4B 포함, 소액 투자 포함 순액; 10-K 2025·Q2 2026 10-Q, Codex 2026-10-21). 새 분기마다 원문으로 줄을 더한다.
ACQ_FIXED = {"MSI": [{"end": "2026-07-04", "filed": "2026-08-06", "value": 4676000000}],   # MSI filed = 공시 뒤 첫 세션(10-Q 8/5 20:53 동부 접수 → 8/6, Codex r2)
             # TEL: FY26 1분기 10-Q에 인수 줄이 없어 분기 값을 못 만들었다 — 최근 4분기 = FY25 2,628 + FY26 9개월 200 − FY25 9개월 2,628 = $200M(Codex r1, 2026-10-23). filed = 10-Q 7/24 장중 접수 → 7/27
             "TEL": [{"end": "2026-06-26", "filed": "2026-07-27", "value": 200000000}],
             # KEYS: 최근 4분기 인수 $2,052M에서 Spirent 일부 사업을 Viavi에 판 대금 $399M(같은 인수의 일부, 10-Q 주석)을 뺀다 = $1,653M(Codex r1, 2026-10-23). filed = 10-Q 9/2 장 마감 뒤 → 9/3
             "KEYS": [{"end": "2026-07-31", "filed": "2026-09-03", "value": 1653000000}],
             # HII: 2026 상반기 10-Q 현금흐름표에 인수 줄이 없어 엔진이 2025년 4분기 기준 최근 4분기 $132M(2025 상반기 인수)을 썼다 — 원문 기준 최근 4분기 = FY25 132 + 0 − 2025 상반기 133 ≈ 0(2026-10-25) [엔진수정대기]
             "HII": [{"end": "2026-06-30", "filed": "2026-07-30", "value": 0}],
             # ALLE: 인수 대금을 PaymentsToAcquireBusinessesAndInterestInAffiliates로만 낸다 — 최근 4분기 = FY25 592.2 + 2026 9개월 74.7 − 2025 9개월 594.0 = $72.9M(2026-10-25). filed = 10-Q 10/22 장 전 → 10/22
             "ALLE": [{"end": "2026-09-30", "filed": "2026-10-22", "value": 72900000}],
             # AVY: 인수 대금을 PaymentsToAcquireBusinessesAndInterestInAffiliates로만 낸다 — 최근 4분기 = FY25 401.8 + 2026 상반기 75.5 − 2025 상반기 10.7 = 466.6에서
             # Wiliot 소수 지분 투자 약 $75M(비연결 지분 투자, 사업 인수 아님)을 뺀 $391.6M(Taylor Adhesives $390M 포함, 2026-10-25). filed = 10-Q 8/4 장 마감 뒤 → 8/5
             "AVY": [{"end": "2026-06-30", "filed": "2026-08-05", "value": 391600000}],
             # VEEV: FY26에는 인수가 없고(현금흐름표 인수 줄 없음) FY27 상반기 Ostro·Copli $81.8M — 분기 값을 못 만들어 0이었다(Codex r1, 2026-10-23). filed = 10-Q 8/27 장 마감 뒤 → 8/28
             "VEEV": [{"end": "2026-07-31", "filed": "2026-08-28", "value": 81833000}],
             # CIEN: 최근 4분기 = FY25 연간 $231.1M(2025-10 Nubis) + FY26 9개월 0 − FY25 9개월 0 — 분기 값을 못 만들어 0이었다(2026-10-23). filed = 10-Q 9/3 장 마감 뒤 → 9/4
             "CIEN": [{"end": "2026-08-01", "filed": "2026-09-04", "value": 231100000}],
             # P: 최근 4분기 = FY26 $4.263M + FY27 상반기 $125.308M(1touch 등) − FY26 상반기 0 = $129.571M — 분기 공백으로 0이었다(Codex r1, 2026-10-24). filed = 10-Q 9/4 장 마감 뒤 → 9/5
             "P": [{"end": "2026-08-02", "filed": "2026-09-05", "value": 129571000}],
             # FFIV: 최근 4분기 = FY25 연간 $171.059M(CalypsoAI 등) + FY26 9개월 $47.619M − FY25 9개월 $24.170M = $194.508M — 분기 공백으로 0이었다(Codex r1, 2026-10-30). filed = 10-Q 8/6 장중 → 8/6
             "FFIV": [{"end": "2026-06-30", "filed": "2026-08-06", "value": 194508000}]}
# 원문 현금흐름표로 "인수 줄 없음 = 인수 0"을 확인한 (시작, 끝) 기간(위 base_inputs). 달력 회계연도 종목만. 새 분기마다 확인한 기간을 더한다.
ACQ_FIXED_FORCE = {"KEYS", "HII"}
ACQ_MISSING_AS_ZERO = {# MMM: 2025 Q3 10-Q(9개월)·2025 10-K(연간) 현금흐름표에 인수 줄 없음 → 2026 9개월 Madison $1,910M이 최근 4분기(2026-10-21)
                       "MMM": {("2025-01-01", "2025-09-30"), ("2025-01-01", "2025-12-31")},
                       # EOG: 2025·2026 상반기 10-Q 현금흐름표에 인수 줄 없음 → 2025년 Encino $4,451M(8월)이 최근 4분기(2026-10-21)
                       "EOG": {("2025-01-01", "2025-06-30"), ("2026-01-01", "2026-06-30")},
                       # CHD: 인수 줄은 모두 있지만(2025 상반기 0, 연간 $656.0M Touchland, 2026 상반기 $300.0M) 분기 값을 못 만들어 최근 4분기가 0이었다 → 연간 + 올해 누계 − 작년 누계 = $956M(Codex r1, 2026-10-25) [엔진수정대기]
                       "CHD": set()}
HISTORY_WINDOW = {# CRH: 2024년 미국 상장 이전(10-K·10-Q 전환) — 미국 회계 분기 이력이 2023년 말부터(최근 4분기 합 11개)라 기본 13개 조건에 못 미쳤다. 있는 이력만 쓴다(사용자 결정 2026-10-24 "짧은 이력은 CEG 방식")
                  "CRH": ("2023-12-31", 11),
# DAL: 2021-09 최근 4분기 합($24.4B)은 코로나 저점 — 5년 성장률 24.1%가 기저효과 가드(g5>30%)를 비켜 기본·보수가 부풀었다. 네 분기가 모두 회복 뒤인 첫 합 2022-12-31부터(Fable·Codex r1, 2026-10-23, T·DHR 방식)
                  "DAL": ("2022-12-31", 13),
                  "LUV": ("2022-12-31", 13),   # LUV: 2021 최근 4분기 합은 코로나 저점 — 5년 성장률 19.9%가 기저효과 가드(g5>30%)를 비켰다(2019→2025 연 3.8%). 첫 회복 합 2022-12-31부터(Fable r1 2026-11-09, DAL 방식)
                  "DLTR": ("2025-02-01", 7),   # DLTR: Family Dollar 중단사업(2025-07 매각) — 재작성 값(RESTATED_LATEST)으로도 영업이익 재작성 분기는 Q1 FY24(2024-05)부터라, 네 분기가 모두 계속사업인 첫 합은 FY24 말(2025-02-01). 그 전엔 Family Dollar가 섞여 5년 성장률이 −4.9%였다(Codex r1 2026-11-09, FIS·HAS 방식)
                  "LVS": ("2023-12-31", 12),
                  "WYNN": ("2023-12-31", 12),   # WYNN: 마카오 봉쇄(2020~2022, 2023-01 재개장) 기저 — 재개장 뒤 첫 최근 4분기 합 2023-12-31부터(LVS 방식, 2026-11-06)
                  "HAS": ("2024-12-29", 8),
                  "J": ("2024-06-28", 10),   # J: Amentum 분사(2024-09) — FY24 10-K가 Q4 FY23부터 분기를 계속사업으로 재작성, 네 분기가 모두 재작성인 첫 최근 4분기 합 2024-06-28부터(MMM 방식, 2026-12-06)
                  "FIS": ("2024-06-30", 10),   # FIS: 2024-01 Worldpay 과반 지분 매각 — 그 전 매출에 Worldpay가 섞여 5년 성장률이 −0.9%였다. 네 분기가 모두 매각 뒤인 첫 합부터(Codex r1 2026-11-05, HAS 방식)
                  "NCLH": ("2023-12-31", 12),   # NCLH: 코로나 운항 중단(2020~2022) — 2021 최근 4분기 합 기저. 첫 연간 흑자 FY2023 말 합부터(LVS 방식, 2026-11-04)   # HAS: eOne(영화·TV) 2023-12-27 매각 — 그 전 매출에 eOne이 있어 5년 성장이 −3.3%로 나왔다. 네 분기가 모두 매각 뒤인 첫 합 2024-12-29부터(2026-11-03)   # LVS: 마카오 봉쇄(2020~2022, 2023-01 재개장) — 2021-09 최근 4분기 합 $4.3B 기저로 5년 성장 25.5%. 재개장 뒤 첫 합 2023-12-31부터(DAL·EXPE 방식, 2026-11-03)
                  "EXPE": ("2022-12-31", 15),   # EXPE: 2021 최근 4분기 합은 코로나 여행 저점 — 5년 성장률 17.7%가 기저효과로 부풀었다. 2022-12-31 합부터(DAL 방식) — 이때도 2019 매출 아래지만 더 늦게 잡으면 더 비싸져 판정에 유리하지 않다(Fable 창 민감도 1.31~1.56, 2026-11-03)
                  "MMM": ("2024-03-31", 11),   # MMM: Solventum 분사(2024-04). 영업이익 재작성 값은 2023년 2분기부터(1분기는 원공시뿐) — 네 분기가 모두 계속사업인 첫 최근 4분기 합은 2024-03-31(2026-10-21)
                  "AMT": ("2023-12-31", 11),   # AMT: 2023년 분기부터 계속사업 재작성 값 — 네 분기가 모두 계속사업인 첫 최근 4분기 합은 2023년 말(2022년 분기는 재작성 없음, 2026-10-21)
                  "APP": ("2024-12-31", 8),   # APP: 앱 사업 매각(2025-06-30, 중단사업) — FY2025 10-K가 2023·2024 연간만 재작성해 그 전 최근 4분기 합은 앱 사업 포함·제외가 섞인다(2024-09 영업이익률 96.5%). 재작성 FY2024 연간(2024-12-31)부터(EW 방식, 2026-12-06)
                  "EW": ("2024-03-31", 11),   # EW: Critical Care 매각(2024-09, 중단사업) — 영업이익 재작성 분기는 Q2 2023부터(Q1 2023은 원공시뿐)라 네 분기가 모두 계속사업인 첫 최근 4분기 합은 2024-03-31(MMM 방식, 2026-12-06)
                  "BDX": ("2025-09-30", 5),   # BDX: Waters 분사(2026-02) — 재작성 분기(R2 포함)가 FY25 1분기부터라 네 분기가 모두 계속사업인 첫 최근 4분기 합이 2025-09; FY24 이전은 연간만 재작성(2026-12-05)
                  "LH": ("2023-06-30", 13),   # LH: Fortrea 분사(2023-06) — 2022 Q2부터 계속사업 재작성 분기, 2022 Q1은 원공시(Fortrea 포함)라 5년 성장률이 −3.0%였다(2026-10-30)
                  "VRSK": ("2022-12-31", 15),   # VRSK: 에너지(Wood Mackenzie) 중단사업 — 2022년 분기부터 계속사업 재작성 값, 2021년 분기는 원공시(에너지 포함)라 5년 성장률이 1.1%로 낮았다(2026-10-30)
                  "NWSA": ("2024-09-30", 8),   # NWSA: Foxtel 매각(2025-04). 매출은 2023-09 분기부터 재작성됐지만 세전이익·순이자·기타는 Q1 FY24(2023-09)가 원공시뿐(합성 영업이익 153, 재작성 연간 기준 약 134 — Codex r1) — 네 분기가 모두 계속사업인 첫 최근 4분기 합은 2024-09-30. 그 전 원공시로는 5년 성장률이 −1.6%였다(2026-10-30)
                  "GE": ("2024-03-31", 9), "SNDK": ("2024-09-27", 8), "GEV": ("2023-12-31", 11), "IBM": ("2021-12-31", 18),
                  # WDC: SanDisk 분사(2025-02). 분기 매출은 FY24부터 재작성 값이 있지만 영업이익은 FY25 1·2분기 10-Q가 비교 수치로 낸
                  # FY24 분기가 분사 전 원공시라(−596·−210·+94·−91, 계속사업 연간은 −403 — Codex) 네 분기가 모두 계속사업인 첫 최근
                  # 4분기 합은 FY25 말(2025-06-27)이다. 그 전 창은 5년 성장률 −5.3%(원공시)·57%(섞인 합)로 나왔다(2026-10-02, GE 방식).
                  # 이력이 1년(합 5개)뿐이라 3년·5년 성장률이 같은 값이다.
                  "WDC": ("2025-06-27", 5),
                  # T: WarnerMedia 분사(2022-04). 네 분기가 모두 분사 뒤인 첫 최근 4분기 합은 2023-03-31(2026-10-02).
                  "T": ("2023-03-31", 13),
                  # DHR: Veralto 분사 — 재작성 값으로 네 분기가 모두 계속사업인 첫 최근 4분기 합은 2022년 말(2026-10-02).
                  "DHR": ("2022-12-31", 13),
                  # EMR: Copeland 매각 — 재작성 값으로 네 분기가 모두 계속사업인 첫 최근 4분기 합은 FY22 말(2022-09-30, 2026-10-18).
                  "EMR": ("2022-09-30", 13),
                  # JCI: RLC 매각 — 재작성 값으로 네 분기가 모두 계속사업인 첫 최근 4분기 합은 FY24 말(2024-09-30, FY24 1~3분기는 FY25 10-Q 비교 열). FY23 분기는 재작성 없음(2026-12-11)
                  "JCI": ("2024-09-30", 9)}


def newest(series, asof=None):
    """그 시점까지 공개된 행 가운데 **결산일이 가장 늦은 행**(같은 결산일이면 늦게 공개된 정정값, 그다음 시리즈 순서).

    component_sum·ev_component 시리즈는 공개일 순서라 마지막 원소가 최신 결산이 아닐 수 있다 — ADI ShortTermBorrowings는
    2014-07-22 행(2014-12-10 공개)이 2014-08-02 행(2014-08-26 공개) 뒤에 와서 옛 결산 값이 골라졌다(Codex 2026-10-25).
    """
    # 결산일이 공개일보다 늦은 행은 오태깅(WMT 2012-12-31 현금을 2012-03-27 10-K에, ROP 2015-12-31을 2015-05-06에 — Fable r2)이라 고르지 않는다
    ok = [(i, e) for i, e in enumerate(series or []) if (asof is None or e.get("available", e.get("end")) <= asof)
          and e.get("end", "") <= e.get("available", e.get("end", ""))]
    if not ok:
        return None
    return max(ok, key=lambda p: (p[1].get("end", ""), p[1].get("available", p[1].get("end", "")), p[0]))[1]


_HOLD_NAME = {"debt": "차입금", "cash": "현금", "sti": "단기투자", "nci": "비지배지분", "preferred": "우선주"}


def latest(series, asof=None):
    """그 시점까지 **공개돼 있던** 가장 최근 값. asof가 없으면 최신값.

    백테스트가 각 체크포인트에서 당시 공시만 쓰는 것과 같은 규칙이다. 이게
    없으면 내재가치가 시점마다 어떻게 변했는지 재현할 수 없고, 오늘 값 하나를
    과거 전체에 가로줄로 긋게 된다.
    """
    # 그날까지 공개된 행 중 결산일이 가장 늦은 행(newest) — 공개일 순서의 마지막 원소가 아니다(2026-10-25).
    e = newest(series, asof)
    return e["val"] if e else None


# 투자자산이 영업 자산인 회사(CIK) — 투자 수익이 영업이익 안에 있다. 값은 근거.
INVESTMENTS_OPERATING = {"0000065984": "ETR — LongTermInvestments $7,645M = 원자력 해체 신탁 $6,722M(해체 부채 전용) + 비유틸리티 부동산 $480M(영업 자산) + 폭풍 대비 예치금 $314M(용도 제한) + 기타 $129M — 주주 몫 비영업 자산이 아니라 더하지 않는다(DUK·AEE는 별도 태그라 0; 전부 더해도 주당 +$1.98, Codex·Fable r1 2026-10-28)",
                         "0000731766": "UNH — 10-Q 손익계산서 Revenues에 'Investment and other income'(2026 Q2 $1,223M), Earnings from operations에 포함",
                         "0000040545": "GE — 런오프 보험 투자증권 $37.9B가 보험 부채 $36.2B를 받친다. 투자수익은 'Insurance revenue'(2026 Q2 $715M)로 매출·영업이익 안(2026-09-30 사용자 결정)",
                         "0001156039": "ELV — 10-Q 손익계산서 Total revenues에 'Net investment income'(2026 Q2 $704M) — 영업이익을 세전 + 이자로 합성해 투자수익을 넣고(DERIVED_OPINC) 투자자산은 영업 자산(UNH·CVS와 같은 처리, 2026-10-17)",
                         "0001060391": "RSG — 기타 장기투자 $715M의 대부분은 세액공제 투자(지분법, 장부가가 손실로 줄어든다). 그 가치는 예측기간의 낮은 실효세율로 이미 모델에 들어가므로 비영업 자산으로 또 더하지 않는다(Codex r2, 2026-10-23)",
                         "0000064803": "CVS — 10-Q 손익계산서 Total revenues에 'Net investment income'(2026 Q2 $641M), Operating income에 포함 — 장기투자 $33.2B는 Aetna 보험 자산(UNH와 같은 처리, 2026-10-15)"}


# 장기투자 합계 태그에 영업 자산이 섞인 회사 — 합계를 버리고 v2/nonop_extra.json의 tag 항목(원문 차원 값은 adapters/dim_fact_feed.py가
# overlay에 싣는 이름 붙인 태그)만 비영업 자산으로 더한다. PWR: LongTermInvestments $433.9M 중 통합 지분법 투자 $283.3M은 이익이 영업이익 안
# (영업 자산) — 비통합 지분법 + 비시장성 지분증권만(2026-10-17 dr, 분기마다 손입력 없음).
NONOP_FROM_EXTRA = {"0001050915": "PWR — 비통합 지분법 투자(차원 값, dim_fact_feed) + 비시장성 지분증권(EquitySecuritiesWithoutReadilyDeterminableFairValueAmount)",
                    # CEG: LongTermInvestments는 10-K에만 있어 2025년 말 $307M이 Q2에도 쓰였다 — 10-Q 주석 18 "Investments" 합계($353M, 분기마다 태깅)로(2026-10-18 Codex)
                    "0001868275": "CEG — 투자 합계(Investments: 지분법·직원복지 신탁·상장·비상장 지분·채권)"}


_ic_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "invest_current.json")
INVEST_CURRENT = {k: v for k, v in json.load(open(_ic_path)).items() if not k.startswith("_")}   # 없으면 멈춘다 — 조용히 전 종목 0이 되지 않게(Codex E69)


def base_inputs(ticker, asof=None):
    """기초 연도 수치를 SEC에서 모은다. 전부 최근 12개월(TTM) 기준이다."""
    cik = feh.CIKS[ticker]
    out = {}

    def ttm(tags):
        tag, rows = bmh.pick_tag(cik, tags)
        if not rows:
            return None
        return latest(bmh.ttm_series(bmh.quarterly_flow(rows, ticker)), asof)

    out["revenue"] = ttm(bmh.FLOW_TAGS["revenue"])
    out["opinc"] = ttm(bmh.EBITDA_TAGS["opinc"])
    _, dda_series = bmh.dda_ttm(cik, ticker)
    out["dda"] = latest(dda_series, asof) if dda_series else None
    out["capex"] = ttm(bmh.FLOW_TAGS["capex"])
    # 금융리스로 취득한 자산은 현금 설비투자에 안 잡힌다. 부채는 순부채에서
    # 차감하면서 그 부채가 산 자산의 취득은 투자로 세지 않으면 앞뒤가 안 맞는다.
    # MSFT는 TTM $24.6B로 주당 약 $7이다(Fable 계산).
    fl_capex = ttm(["RightOfUseAssetObtainedInExchangeForFinanceLeaseLiability"])
    # 금융리스 취득 태그는 분기 이력이 끊기는 회사가 많다 — 최근 4분기 매출보다 200일 넘게 뒤처진 값은 버린다(세전이익과 같은 규칙).
    # 버리기 전에는 HLT가 2020-03 TTM $30M을, WMT $1.08B·NEM $731M·META $588M·VZ $564M 등 19장이 2019~2024년 값을 지금 설비투자에 더했다(Codex 2026-10-21).
    # 분기 TTM을 못 만드는 해(10-K에만 싣는 회사 — WMT FY2021 $1,547M)는 직전 연간 값을 최근 1년으로 쓴다(매출 TTM보다 400일 안, 리스 잔액과 같은 문턱).
    # 버리기만 하면 연간 값이 있는데 0이 됐다(WMT 2021-10 $1,081M → 0, Codex 2026-10-25). 연간 대용은 dq fl_capex_annual로 남긴다.
    _, _flr = bmh.pick_tag(cik, ["RightOfUseAssetObtainedInExchangeForFinanceLeaseLiability"])
    if _flr:
        _, _rvr = bmh.pick_tag(cik, bmh.FLOW_TAGS["revenue"])
        _fs = newest(bmh.ttm_series(bmh.quarterly_flow(_flr, ticker)), asof)
        _rs = newest(bmh.ttm_series(bmh.quarterly_flow(_rvr, ticker)), asof) if _rvr else None
        _fa = [e for e in _flr if "start" in e and e.get("filed") and (asof is None or e["filed"] <= asof) and feh.days_between(e) > 350
               and e["end"] <= e["filed"]]
        _fa = max(_fa, key=lambda e: (e["end"], e["filed"])) if _fa else None
        # 매출 TTM이 없으면 신선도를 잴 수 없다 — 연간 대용 없이 예전 처리(Codex r2)
        _lag = (lambda e: (date.fromisoformat(_rs["end"]) - date.fromisoformat(e["end"])).days) if _rs else (lambda e: 0)
        if not _rs or (_fs and _lag(_fs) <= 200):
            pass
        elif _fa and (not _fs or _fa["end"] >= _fs["end"]) and _lag(_fa) <= 400:   # 같은 결산일이면 연간 값(TDG — Fable r2)
            fl_capex = _fa["val"]
            out["_fl_annual"] = _fa["end"]
        elif _fs and _rs:
            fl_capex = None
    out["capex_finance_lease"] = fl_capex or 0
    if fl_capex:
        out["capex"] = (out["capex"] or 0) + fl_capex
    # 인수 대금 — 한계 매출/자본(현금흐름 기준)의 재투자에 넣는다. 인수로 산 매출도 자본이 든다.
    # 태그가 끊긴 회사는 마지막 TTM이 몇 년 전 값이다(INTC: 2017년 Mobileye $14.5B가 "최근 1년"으로 쓰였다, Fable 2026-09-29).
    # 매출 TTM보다 200일 넘게 뒤처진 인수 대금은 최근 인수가 없던 것으로 보고 0으로 둔다(EV 구성요소 신선도 규칙과 같은 문턱).
    def ttm_fresh(tags, ref_tags):
        _, rows = bmh.pick_tag(cik, tags)
        _, rrows = bmh.pick_tag(cik, ref_tags)
        if not rows or not rrows:
            return None
        s = [e for e in bmh.ttm_series(bmh.quarterly_flow(rows, ticker)) if asof is None or e.get("available", e["end"]) <= asof]
        r = [e for e in bmh.ttm_series(bmh.quarterly_flow(rrows, ticker)) if asof is None or e.get("available", e["end"]) <= asof]
        if not s or not r:
            return None
        if (date.fromisoformat(r[-1]["end"]) - date.fromisoformat(s[-1]["end"])).days > 200:
            return None
        return s[-1]["val"]
    out["acquisitions"] = ttm_fresh(["PaymentsToAcquireBusinessesNetOfCashAcquired"], bmh.FLOW_TAGS["revenue"]) or 0
    # 인수가 없던 기간에 회사가 인수 줄을 아예 내지 않으면 분기 값을 못 만들어 최근 4분기가 0이 된다(안건 E33 ⑥).
    # 원문 현금흐름표로 "인수 줄 없음 = 0"을 확인한 기간(ACQ_MISSING_AS_ZERO의 (시작, 끝))만 빈 값을 0으로 보고
    # 최근 4분기 = 직전 연간 + 올해 누계 − 작년 같은 누계로 만든다. 확인하지 않은 연도가 비면 계산하지 않는다(Codex r2).
    # 인수 대금을 회사 고유 태그로만 내는 종목(요약 자료에 없음)은 10-Q·10-K 원문으로 계산한 최근 4분기 값을 공시일과 함께 적어 쓴다(ACQ_FIXED).
    # ACQ_FIXED_FORCE: 태그 값이 있어도 원문 계산 값으로 바꾸는 종목(KEYS — 같은 인수의 일부 사업 매각 대금을 빼야 인수로 늘어난 매출과 범위가 맞다)
    if ticker in ACQ_FIXED and (not out["acquisitions"] or ticker in ACQ_FIXED_FORCE):
        _af = [x for x in ACQ_FIXED[ticker] if asof is None or x["filed"] <= asof]
        if _af:
            out["acquisitions"] = sorted(_af, key=lambda x: x["end"])[-1]["value"]
    if ticker in ACQ_MISSING_AS_ZERO and not out["acquisitions"]:
        _ok = ACQ_MISSING_AS_ZERO[ticker]
        _, arows = bmh.pick_tag(cik, ["PaymentsToAcquireBusinessesNetOfCashAcquired"])
        arows = [r for r in arows or [] if r.get("start") and (asof is None or r["filed"] <= asof)]
        _rev = [e for e in bmh.ttm_series(bmh.quarterly_flow(bmh.pick_tag(cik, bmh.FLOW_TAGS["revenue"])[1], ticker))
                if asof is None or e.get("available", e["end"]) <= asof]
        if _rev and _rev[-1]["end"][5:] != "12-31":
            _end = _rev[-1]["end"]; _y = int(_end[:4])
            def _val(start, end):
                c = [r for r in arows if r["start"] == start and r["end"] == end]
                if c:
                    return sorted(c, key=lambda r: r["filed"])[-1]["val"]
                return 0 if (start, end) in _ok else None
            parts = [_val(f"{_y-1}-01-01", f"{_y-1}-12-31"), _val(f"{_y}-01-01", _end), _val(f"{_y-1}-01-01", f"{_y-1}{_end[4:]}")]
            if None not in parts:
                out["acquisitions"] = parts[0] + parts[1] - parts[2]
    out["tax"] = ttm(["IncomeTaxExpenseBenefit"])
    # 회사가 밝힌 일회성 법인세 항목은 세율에서 뺀다(v2/tax_oneoff.json, META). 같은 시점의 TTM 결산일 기준.
    _, trows = bmh.pick_tag(cik, ["IncomeTaxExpenseBenefit"])
    tser = [e for e in bmh.ttm_series(bmh.quarterly_flow(trows, ticker)) if asof is None or e["available"] <= asof] if trows else []
    if out["tax"] is not None and tser:
        out["tax"] -= bmh.oneoff_in_ttm(ticker, tser[-1]["end"], "tax", asof)
    # 세전이익도 매출보다 200일 넘게 뒤처지면 쓰지 않는다 — ORCL은 표준 태그가 2018-08에서 멈춰 2018년 TTM($12.8B)이
    # "최근 4분기"로 쓰였다(2026-10-01). 커밋된 카드 중 이 규칙에 걸리는 종목은 ORCL뿐이다(PG는 태그가 원래 없음).
    out["pretax"] = ttm_fresh(["IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
                               "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments"],
                              bmh.FLOW_TAGS["revenue"])
    if cik in PRETAX_TAG_BY_CIK:   # 세전이익을 다른 이름의 태그로만 내는 회사(PSX)
        out["pretax"] = ttm_fresh([PRETAX_TAG_BY_CIK[cik]], bmh.FLOW_TAGS["revenue"])
    if cik in PRETAX_FROM_NI_TAX:
        # 세전이익을 표준 태그로 내지 않는 회사는 순이익 + 법인세로 만든다(ORCL Q1 FY27: 4,760 + 847 = 10-Q 5,607).
        ni_ttm, tx_ttm = ttm_fresh(["NetIncomeLoss"], bmh.FLOW_TAGS["revenue"]), ttm_fresh(["IncomeTaxExpenseBenefit"], bmh.FLOW_TAGS["revenue"])
        out["pretax"] = ni_ttm + tx_ttm if ni_ttm is not None and tx_ttm is not None else None

    # 비과세 일회성 세전 이익(tax_oneoff.json pretax — GEV Prolec 재평가 $3,992M)은 세율 분모에서 뺀다(본업 이익 세율과 같게, 2026-10-04)
    if out["pretax"] is not None and tser:
        out["pretax"] -= bmh.oneoff_in_ttm(ticker, tser[-1]["end"], "pretax", asof)
        # 반복적 비공제 영업외 항목(v2/tax_rate_addback.json — ABBV 조건부 대가 평가손)은 세율 분모에 되돌려 더한다(2026-10-05)
        out["pretax"] += bmh.rate_addback(ticker, cik, tser[-1]["end"], asof or "9999-12-31")
    # 일회성 손익(v2/eps_oneoff.json, 안건 E54): 그 결산일에 적용된 항목을 세율에서도 뺀다 — 세금·세전이익 TTM 결산일이 같을 때만,
    # 엔진이 고른 세전 태그가 항목 선언(tags.pretax_dcf)과 같고 그 태그가 항목을 담을 때만(설계 e54_v2_design §6). 영업이익은 그대로(§12).
    if out["tax"] is not None and out["pretax"] is not None and tser and _eo.has(ticker):
        if cik in PRETAX_FROM_NI_TAX:
            _ptag, _ptags = "NI+TAX", ["NetIncomeLoss"]
        elif cik in PRETAX_TAG_BY_CIK:
            _ptag, _ptags = PRETAX_TAG_BY_CIK[cik], [PRETAX_TAG_BY_CIK[cik]]
        else:
            _ptags = ["IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
                      "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments"]
            _ptag = bmh.pick_tag(cik, _ptags)[0]
        _, _prow = bmh.pick_tag(cik, _ptags)
        _pq = bmh.quarterly_flow(_prow, ticker) if _prow else []
        _pser = [e for e in bmh.ttm_series(_pq)
                 if asof is None or e.get("available", e["end"]) <= asof] if _prow else []
        _E = tser[-1]["end"]
        if _pser and _pser[-1]["end"] == _E:
            # 세금·세전 TTM의 구성 분기(v1 3.1) — 항목 분기가 그 안에 있어야 세율에 넣는다
            _tq = [_eo.ttm_quarters(bmh.quarterly_flow(trows, ticker), _E),
                   _eo.ttm_quarters(_pq, _E)]
            _ea = _eo.tax_adjust(ticker, _eo.eps_rows_for(ticker), _E, _ptag, "dcf",
                                 asof or bmh._approved().get(str(cik).zfill(10)),
                                 tax_quarters=set(_tq[0]) & set(_tq[1]) if None not in _tq else set())
            if _ea:
                out["pretax"] += _ea[0]
                out["tax"] += _ea[1]
                out["_eps_oneoff_tax"] = _ea[2]
        else:
            _eo._warn(f"{ticker}: 세금 TTM {_E}와 세전이익 TTM {_pser[-1]['end'] if _pser else '없음'} 결산일이 달라 일회성 세율 조정 건너뜀")

    # 연간 보고 항목 판정용 회계연도 결산일(그날까지 공개된 연간 매출 행의 결산일)
    _, _fy_rows = bmh.pick_tag(cik, bmh.FLOW_TAGS["revenue"])
    # 10-K 행만 — 10-Q에 실린 인수 대상의 연간 매출(EMR 2023-08 NI pro-forma 2022-12-31)이 회계연도 말로 섞이지 않게(Fable r2)
    _fy_ends = sorted({e["end"] for e in (_fy_rows or []) if "start" in e and e.get("filed") and (asof is None or e["filed"] <= asof)
                       and feh.days_between(e) > 350 and str(e.get("form", "10-K")).startswith("10-K") and e["end"] <= e["filed"]})
    _stale, _annual, _alt = {}, {}, {}

    def _fresh(ser, name):
        """(그날 최신 행, 판정) — 판정은 'ok'(문턱 안), 'annual'(연간 보고 항목의 직전 10-K 값, 400일 안), 'stale'."""
        row = newest(ser, asof)
        eqr = newest(bmh.component_sum(cik, ["StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"]), asof)
        if not row or not eqr:
            return row, "ok"
        re_ = date.fromisoformat(row["end"])
        lag = (date.fromisoformat(eqr["end"]) - re_).days
        if lag <= (400 if name == "lease" else 200):
            return row, "ok"
        near_fy = lambda d: any(abs((d - date.fromisoformat(f)).days) <= 7 for f in _fy_ends)
        recent = [date.fromisoformat(x["end"]) for x in ser if (asof is None or x.get("available", x["end"]) <= asof)
                  and x.get("end", "") <= x.get("available", x.get("end", "")) and (re_ - date.fromisoformat(x["end"])).days <= 730]
        if (_fy_ends and all(near_fy(d) for d in recent) and abs((re_ - date.fromisoformat(_fy_ends[-1])).days) <= 7 and lag <= 400):
            return row, "annual"
        return row, "stale"
    _obs = {}   # EV 구성요소마다 그 시점 관측의 결산일 — 카드별 증권 표의 짝 금액을 같은 결산일로 찾는다(E44 §3.3)
    for name, tags in bmh.EV_COMPONENTS.items():
        # asof를 빠뜨리면 과거 시점 계산에 오늘 대차대조표가 섞인다
        # (현금·단기투자·차입금·리스가 그랬다 — Codex 지적으로 발견).
        ser = bmh.ev_component(cik, name, tags)
        if (name in bmh.EV_TAGS_BY_CIK.get(cik, {}) and newest(ser, asof) is None and name not in bmh.EV_ZERO_FROM_BY_CIK.get(cik, {})
                and name not in bmh.EV_TAGS_NO_DEFAULT.get(cik, set())):
            # 회사별 태그가 그 시점에 아직 없으면(TT 지정 현금 태그는 2020-12부터 — 2013~2021 현금이 표식 없이 0, Fable r4) 기본 태그로
            _d = bmh.EV_TAGS_BY_CIK.get(cik, {})[name]
            if _d:
                ser = (bmh.pick_instant(cik, tags) if name in bmh.PICK_COMPONENTS else bmh.component_sum(cik, tags))
        out[name] = latest(ser, asof)
        _obs[name] = (newest(ser, asof) or {}).get("end")
        # 재무상태표 항목도 낡은 값을 버린다 — 그 시점 자기자본 결산일보다 200일(리스는 연간 보고서에만 싣는 회사가 많아 400일) 넘게
        # 뒤처지면 없는 것으로 본다. MSI는 2015-10 단기투자 $276M을, LMT·PH·LLY는 멈춘 단기투자·비지배를 지금 값처럼 더했다(2026-10-21).
        # 연간 보고 항목(그 항목의 최근 2년 결산일이 모두 회계연도 말)은 직전 10-K 값이면 다음 10-K까지 둔다 — 200일 문턱만 쓰면
        # 해마다 3분기 10-Q부터 다음 10-K까지 빠졌다(SO 비지배지분 $4,402M, TGT 단기투자, HAL 현금 — Codex 2026-10-25).
        # 버린 값은 0으로 계산되므로 _stale에 남겨 아래 dq 표식으로 드러낸다(결측과 확인된 0을 가른다).
        _row, _st = _fresh(ser, name)
        if out[name] and _st == "annual":
            _annual[name] = _row["end"]
        elif out[name] and _st == "stale":
            _stale[name] = (out[name], _row["end"])
            out[name] = None
        # 현금: 기본 태그가 없거나 낡으면 현금 + 제한현금 합계(재무상태표·현금흐름표 기말 현금)로 — 기본 태그를 끊고 합계 태그로 옮긴
        # 회사가 많다(CF·GLW·EL·LULU·MDLZ·INTC·MMM: 패널 30개월 현금 0, 카드 세션 ALLE·DOV·BIIB 종목별 우회와 같은 처리, 2026-10-25).
        # 단기투자 대용으로는 쓰지 않는다(TGT 합계에 단기투자가 겹친다 — Codex r1). 회사별 현금 태그를 지정한 종목도 그 태그가 낡았을 때만
        # (MMM: 지정 태그가 2019-09-30 $7,731M에서 멈춰 패널 18개월 보류였다, r4 회귀 2026-10-25).
        if name == "cash" and not out[name]:
            _cs = bmh.pick_instant(cik, ["CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
                                         "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalentsIncludingDisposalGroupAndDiscontinuedOperations"])
            _crow, _cst = _fresh(_cs, name)
            # 같은 결산일이어도 기본 태그 쪽이 낡음 판정이면 합계 태그로(TT 2022-12-31 연간값이 r6에서 보류로 바뀌었다, 2026-10-25)
            if _crow and _cst != "stale" and (not _row or _crow["end"] > _row["end"] or (_crow["end"] == _row["end"] and _st == "stale")):
                # 같은 결산일의 제한현금이 태깅돼 있으면 뺀다 — 합계에는 다른 자산 줄의 제한현금이 들어 있다(MDLZ 2026-03 합계 1,631 = 현금 1,524 + 제한 107, Codex r3).
                # 총계 태그가 없으면 유동 + 비유동. 둘 다 없으면 합계 그대로(표식 cash_total_tag로 남는다).
                _rc = {e["end"]: e["val"] for e in bmh.pick_instant(cik, ["RestrictedCashAndCashEquivalents", "RestrictedCash",
                                                                          "RestrictedCashAndCashEquivalentsAtCarryingValue"])
                       if asof is None or e["available"] <= asof}
                if _crow["end"] not in _rc:
                    _rp = [{e["end"]: e["val"] for e in bmh.component_sum(cik, [t]) if asof is None or e["available"] <= asof}
                           for t in ("RestrictedCashCurrent", "RestrictedCashAndCashEquivalentsCurrent")] + \
                          [{e["end"]: e["val"] for e in bmh.component_sum(cik, [t]) if asof is None or e["available"] <= asof}
                           for t in ("RestrictedCashNoncurrent", "RestrictedCashAndCashEquivalentsNoncurrent")]
                    _cur = next((p[_crow["end"]] for p in _rp[:2] if _crow["end"] in p), None)
                    _non = next((p[_crow["end"]] for p in _rp[2:] if _crow["end"] in p), None)
                    if _cur is not None or _non is not None:
                        _rc[_crow["end"]] = (_cur or 0) + (_non or 0)
                _r = max(_rc.get(_crow["end"], 0), 0)
                # 제한현금 태그에 합계와 같은 값을 넣는 회사가 있다(DVN 22개 날짜, CPRT FY19~22 — Fable r4) — 합계의 90% 이상이면 빼지 않는다(표식은 cash_total_tag)
                out[name] = _crow["val"] - (_r if _r < 0.9 * _crow["val"] else 0)
                _alt[name] = _crow["end"]
                _stale.pop(name, None)
                if _cst == "annual":
                    _annual[name] = _crow["end"]
        if name == "debt":   # F4 표식 — 그 시점에 쓴 차입금 점이 총계 대체면 dq에 남긴다(필터에는 쓰지 않는다)
            out["_debt_fallback"] = bool(_row and _row.get("_note"))
    # 금융리스부채는 운용리스와 별개 태그라 EV_COMPONENTS["lease"]에 안 잡힌다.
    # MSFT는 $66.6B가 순부채에서 통째로 빠져 있었다(주당 약 $9).
    # 총계 태그가 있으면 그것만 쓴다. 셋을 모두 더하면 총계와 세부가 겹쳐
    # 금융리스가 두 배로 잡히는 회사가 나온다(Codex 지적).
    # 총계 태그가 세부(유동 + 비유동)보다 오래된 결산일에 멈췄으면 세부를 쓴다 — TMUS는 총계를 10-K에만 내
    # 2026-06-30에도 2025-12-31 $2,270M이 쓰였다(10-Q 세부 $1,178M + $1,121M = $2,299M, Codex, 2026-10-01).
    def _last_end(rows):
        e = newest(rows, asof)
        return e["end"] if e else ""
    _fl_tot = bmh.component_sum(cik, ["FinanceLeaseLiability"])
    _fl_parts = bmh.component_sum(cik, ["FinanceLeaseLiabilityCurrent", "FinanceLeaseLiabilityNoncurrent"])
    fin_lease = latest(_fl_tot, asof)
    if not fin_lease or _last_end(_fl_parts) > _last_end(_fl_tot):
        fin_lease = latest(_fl_parts, asof) or fin_lease
    fin_lease = fin_lease or 0
    # GWW: FinanceLeaseLiability가 2019-01-01(ASC 842 도입일) 한 번뿐 — 10-Q 재무상태표에 금융리스 줄이 없다. 낡은 $205M을 쓰지 않는다(Codex·Fable r1, 2026-10-23).
    # 금융리스에 낡음 필터가 없는 것은 전 카드 공통(안건 E49)
    # F: 회사(Ford Credit 제외) 차입금 $23,689M에 금융리스가 이미 들어 있다("Other debt (including finance leases)", 10-Q 주석 12) — 따로 더하면 $0.9B 이중(Codex r1, 2026-11-18)
    # PCG: 2026-09-30 금융리스 0인데 2023-12의 세부 태그 $813M이 되살아났다 — 차입금 $65.0B가 $65.8B로(Codex r1, 2026-11-18)
    if cik in ("0000277135", "0001393052", "0001564708", "0001058090", "0001097149", "0001004980", "0000037996") or (cik == "0000879101" and (asof is None or asof >= "2025-05-02")):   # ALGN: FinanceLeaseLiability가 2019-03($56.1M)에 멈춤 — Q3 2026 10-Q 리스 주석은 운용리스 $146.5M뿐(Codex r1, 2026-11-08)   # CMG: FinanceLeaseLiability가 2021-12($1.5M)에 멈춤 — 10-Q에 금융리스 없음(Fable r1, 2026-11-03)   # VEEV: FinanceLeaseLiability가 2020-10($0.6M)에 멈춤(Codex r1, 2026-10-23)
        # NWSA: 2026-06-30 금융리스 0(nil)인데 2024-09 10-Q의 FinanceLeaseLiabilityCurrent $16M을 집어 리스가 $942M(원문 운용 $926M)이 됐다(Fable r1, 2026-10-30)
        # KIM: 금융리스부채 $24.2M은 2025년 두 부동산 매입으로 없어졌다(Q3 2026 10-Q 주석 8) — 마지막 태그 값 2024-12가 되살아났다 — 그 태그가 처음 빠진 Q1 2025 10-Q(2025-05-02) 뒤 시점만 0(Codex r1·r2, 2026-11-21)
        fin_lease = 0
    # 총차입금 태그를 지정한 회사(bmh.DEBT_TOTAL_TAG, MU = DebtAndCapitalLeaseObligations)는 금융리스가
    # 차입금에 이미 들어 있다 — 리스에 또 더하면 두 번 뺀다(MU 2026-05 $2.67B, 2026-09-26).
    # 합계 태그가 금융리스를 포함하는지는 태그 이름으로 가른다(LLY의 DebtCurrent+LongTermDebtNoncurrent는 불포함 — Fable).
    _tt = bmh.DEBT_TOTAL_TAG.get(cik)
    # 목록이면 태그 중 하나라도 CapitalLease를 담으면 포함으로 본다 — XOM의 LongTermDebtAndCapitalLeaseObligations는
    # 금융리스를 담는데 목록이라 빠져 금융리스 $2.66B가 두 번 빠졌다(Fable, 2026-09-29).
    _flat = [x for t in ([_tt] if isinstance(_tt, str) else (_tt or [])) for x in (t if isinstance(t, tuple) else (t,))]   # 튜플 묶음(KO)도 펼친다
    # DE: 장비 부문 차입금(보충 표 원문, 회사 고유 이름)은 금융리스를 이미 담는다(10-K 주석 24) — 이름으로 못 가려 목록에 둔다(Codex, 2026-10-01)
    # MCD: 재무상태표 리스부채(OperatingLeaseLiabilityCurrent·Noncurrent 태그)가 운용 + 금융리스 합계라(10-K 리스 주석 표, 2025-12 $694M·$14,147M)
    # 금융리스를 또 더하면 $2.35B가 두 번 빠진다(2026-10-02) — 같은 목록에 둔다.
    # MCK: 총차입금(10-Q 차입금 주석 Total debt $9,729M)에 "Lease and other obligations" $164M이 이미 들어 있다(Codex 2026-10-14).
    # AMT: 기본 차입금 태그 합계에 금융리스($14.4M, 10-Q 차입금 표 "Finance lease obligations")가 이미 들어 있다(Codex 2026-10-21).
    # EOG: 10-K 차입금 표 "Finance Leases (see Note 17) 117"이 Total Long-Term Debt 안 — 10-Q 1년 안 만기 $27M = 금융리스 1년 안 분(Codex 2026-10-21).
    # TRGP: 10-Q 차입금 주석 Total debt obligations $19,578M에 금융리스(유동 107.0 + 비유동 687.1)가 이미 들어 있다(Codex 2026-10-22).
    # CASY: 재무상태표 "Long-term debt and finance lease obligations"(1년 안·장기 모두 LongTermDebtCurrent·Noncurrent 태그)에 금융리스 $113.8M이 이미 들어 있다(Fable r1, 2026-10-25).
    FL_IN_DEBT = ("0000315189", "0000063908", "0000927653", "0001053507", "0000821189", "0001389170", "0000726958", "0000040533", "0000874761", "0000915913", "0000063754", "0001100682", "0001748790", "0000092380", "0001020569", "0001705696")   # VICI: 금융리스 $860.6M은 차입금 밖이지만 같은 금액의 전대 리스 자산($830.9M)과 짝이라 더하지 않는다(2026-11-22)   # IRM: LongTermDebt $17,972.2M(10-Q 주석 차입금 표)에 금융리스 $571M 포함(2026-11-22)   # AES: 비소구 차입금에 금융리스 포함(2026-11-07)   # ALB: 10-Q 주석 6 Total long-term debt $1,881M에 금융리스 $103.8M 포함(Codex r1, 2026-11-08)   # MKC: 금융리스 $73.1M이 1년 안 만기($13.1M)·장기차입금($60.0M)에 포함(Codex r1, 2026-11-08)   # CRL: Total debt and finance leases에 금융리스 $9.7M 포함(2026-11-08)   # AMCR: 금융리스 $44M이 1년 안 만기·장기차입금에 포함(10-K 주석 15, 2026-11-08)
      # GD: 리스 태그(330·1,633)가 운용 + 금융 합계(10-K 주석 합 = 10-Q 비교값, Fable r1 2026-10-25)
    fl_in_debt = any("CapitalLease" in t or "FinanceLease" in t for t in _flat) or cik in FL_IN_DEBT   # DE(장비 부문 차입금에 금융리스 포함)·MCD(리스 태그가 운용 + 금융 합계)·MCK
    if out.get("_debt_fallback"):
        # F4로 총계(합계 태그 또는 LongTermDebt + 단기 차입)를 쓴 시점에는 회사별 목록의 리스 포함 태그가 아니므로 금융리스를 따로 더한다(Codex 2026-10-10)
        fl_in_debt = cik in FL_IN_DEBT
    # 운용리스(B16, 2026-10-03 사용자 결정): US GAAP 영업이익은 운용리스 비용(임차료)을 이미 뺐다. 그 부채를 순부채로 또 빼고
    # 투하자본에 넣으면 같은 비용이 두 번 든다(Codex·Fable DCF 검증). DCF는 운용리스를 영업비용으로 일관되게 보고
    # run_dcf·invested_capital에서 op_lease를 뺀다. "lease"는 총리스 그대로 둔다(카드 문장의 순차입금 표시가 쓴다).
    # MCD는 운용리스 태그가 금융리스 합계라 금융리스분을 뺀다. IFRS 16 회사(TSM·SKHY)는 리스 비용이 감가상각 + 이자라
    # 영업이익이 임차료를 빼지 않았으므로 리스를 빚으로 두는 지금 처리가 맞다 — 0.
    op_lease = out.get("lease") or 0
    if cik in bmh.LEASE_INCLUDES_FINANCE:   # MCD·GD: 리스 태그가 운용 + 금융 합계 — 금융리스분은 빚으로 남긴다(GD는 E61에서 추가)
        op_lease = max(op_lease - fin_lease, 0)
    out["op_lease"] = 0 if ticker in IFRS_LEASE else op_lease
    if not fl_in_debt:
        out["lease"] = (out.get("lease") or 0) + fin_lease
    out["finance_lease"] = fin_lease

    _, srows = bmh.pick_tag(cik, ["CommonStockSharesOutstanding"], "us-gaap")
    _, drows = bmh.pick_tag(cik, ["EntityCommonStockSharesOutstanding"], "dei")
    _sh_ser = bmh.instant_series(srows + drows, ticker, is_share_count=True)
    out["shares"] = latest(_sh_ser, asof)
    _sh_end = (newest(_sh_ser, asof) or {}).get("end")
    _sh_wa = None    # 주식 수를 희석 가중평균으로 바꿨으면 그 분기(시작, 결산일) — 카드별 증권 표가 그 분기 wa_shares를 뺀다

    # 지배주주 자본 태그가 멈추고 비지배지분 포함 총계만 내는 회사가 있다. AVGO는
    # StockholdersEquity가 2019-11($24.9B)에서 끝나고 그 뒤로는 포함 총계만 낸다
    # (2026-08 $99.7B). 멈춘 값을 쓰면 투하자본이 $75B 작게 잡혀 매출/자본이 부풀었다(2026-09-25).
    # 그 시점에 공개된 두 계열의 마지막 결산일을 비교해 총계가 200일 넘게 앞서면 총계 − 비지배지분.
    se_rows = bmh.component_sum(cik, ["StockholdersEquity"])
    incl_rows = bmh.component_sum(cik, ["StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"])

    def _last(series):
        return newest(series, asof)

    se_last, incl_last = _last(se_rows), _last(incl_rows)
    if incl_last and (not se_last or (date.fromisoformat(incl_last["end"])
                                      - date.fromisoformat(se_last["end"])).days > 200):
        # 포함 총계에서는 **자본 안** 비지배지분만 뺀다 — 상환 가능(임시자본) 비지배지분은 원래 그 총계 밖이라 빼면 두 번 빠진다
        # (TEL $147M: 13,246 → 13,099, 안건 E48 2026-11-05). nci를 지정한 회사는 그 목록에서 임시자본 태그를 빼고 다시 합한다.
        _nci_tags = bmh.EV_TAGS_BY_CIK.get(cik, {}).get("nci")
        if _nci_tags:
            _inside = [tg for tg in _nci_tags if not (("Redeemable" in tg and "Nonredeemable" not in tg) or tg.startswith("TemporaryEquity"))]
            _nci_in = 0
            if _inside:
                # 지정이 튜플이면 날짜마다 앞 태그(대체 태그), 리스트면 합 — _ev_component와 같게. 낡은 값은 EV 구성요소와 같은 기준(_fresh)으로
                # 버리고, 그 시점 관측이 없으면 기본 태그(MinorityInterest)로(Codex E48 r1)
                _ser = (bmh.pick_instant(cik, list(_inside)) if isinstance(_nci_tags, tuple) else bmh.component_sum(cik, _inside))
                if newest(_ser, asof) is None:
                    _ser = bmh.component_sum(cik, ["MinorityInterest"])
                _row, _st = _fresh(_ser, "nci")
                _nci_in = (_row["val"] if _row and _st != "stale" else 0) or 0
        else:
            _nci_in = out.get("nci")
        out["equity"] = incl_last["val"] - (_nci_in or 0)
        eq_rows = incl_rows
    else:
        out["equity"] = se_last["val"] if se_last else None
        eq_rows = se_rows
    # 비영업 투자자산 — 영업에 쓰이지 않는 지분·장기투자
    # Apple은 장기 채권 투자를 LongTermInvestments가 아니라 MarketableSecuritiesNoncurrent로
    # 보고한다(2026-06-27 $84.1B). 이 태그를 안 보면 그 자산이 주주가치에서 통째로 빠진다.
    # 그 태그를 예전에 쓰다 그만둔 회사(AMD 2014년 값 등)의 낡은 값을 집지 않도록,
    # 그 시점(asof)에 공개돼 있던 자기자본보다 200일 넘게 뒤처진 값은 버린다.
    # 판정은 반드시 asof 시점 기준이다. 전체 계열의 마지막 날짜로 판정하면 나중에 태그를
    # 그만둔 사실이 과거 계산에서 그때 유효했던 값까지 지운다(Codex 지적, 2026-09-24).
    def as_of_rows(series):
        if asof is None:
            return series
        return [e for e in series if e.get("available", e.get("end")) <= asof]

    def fresh_latest(series, annual_ok=False):
        s, eq = newest(series, asof), newest(eq_rows, asof)
        if not s:
            return None
        limit = 200
        # 최근 관측 결산일 간격이 모두 1년(330~400일)인 태그는 최신 자기자본 결산일과 380일까지 허용한다 — COP 장기 매도가능 채권
        # (2025-12 $1,148M)이 해마다 3분기부터 0이 됐다(안건 D53, 2026-11-06). 장기 시장성 증권(lt_marketable)에만 쓴다 —
        # 다른 태그에 일괄로 붙이면 끊긴 값을 되살린다(Codex D14).
        if annual_ok:
            ends = sorted({e["end"] for e in as_of_rows(series) if e.get("end", "") <= e.get("available", e.get("end", ""))})[-3:]
            if len(ends) >= 2 and all(330 <= (date.fromisoformat(y) - date.fromisoformat(x)).days <= 400 for x, y in zip(ends, ends[1:])):
                limit = 380
        if eq and (date.fromisoformat(eq["end"]) - date.fromisoformat(s["end"])).days > limit:
            return None
        return s["val"]

    # 순현금 표시(build_fundamental_score.net_cash)가 채권성 장기투자만 따로 쓰므로 분리해 둔다.
    # MU는 같은 자산(10-Q "Long-term marketable investments", 2026-05 $4,106M)을 매도가능 채권 태그로만 낸다.
    # 앞 태그가 없거나 낡았을 때만 쓴다(AAPL은 앞 태그가 있어 불변 — Codex 지적, 2026-09-26).
    out["lt_marketable"] = (fresh_latest(bmh.component_sum(cik, ["MarketableSecuritiesNoncurrent"]), annual_ok=True)
                            or fresh_latest(bmh.component_sum(cik, ["AvailableForSaleSecuritiesDebtSecuritiesNoncurrent"]), annual_ok=True) or 0)
    # Alphabet은 비상장 지분을 OtherLongTermInvestments("Non-marketable securities",
    # 2026-06-30 $131.5B)로 보고한다. 모든 태그에 같은 신선도 필터를 건다 — 필터가 없던
    # 동안 GOOGL은 2025-09-30에 끊긴 EquitySecuritiesFvNi $7.1B를 계속 쓰고 있었다(2026-09-24).
    # 장기투자 태그(LongTermInvestments·OtherLongTermInvestments)는 지분증권을 포함해 보고하는
    # 경우가 많다. 둘 다 더하면 같은 자산이 두 번 들어가므로(Codex 지적), 장기투자 태그가
    # 있으면 그것만, 없을 때만 EquitySecuritiesFvNi를 쓴다. NVDA는 FvNi만, GOOGL은 OtherLTI만.
    lti_vals = [fresh_latest(bmh.component_sum(cik, [tag]))
                for tag in ("LongTermInvestments", "OtherLongTermInvestments")]
    # 장기투자 태그가 없으면 지분증권을 두 갈래로 더한다 — 공정가치 지분(FvNi)과 **시가 없는
    # 비상장 지분**(측정 대안, EquitySecuritiesWithoutReadilyDeterminableFairValueAmount).
    # AMZN은 비상장 지분 $122.3B가 이 태그뿐이라 주주가치에서 통째로 빠졌고, NVDA도 $47.9B가
    # 빠져 있었다(2026-09-24 사용자 결정으로 포함, NVDA 갱신). GOOGL·MSFT는 장기투자 태그 안에
    # 같은 자산이 있어 그쪽만 쓴다(이중계상 방지).
    equity_vals = [fresh_latest(bmh.component_sum(cik, [tag]))
                   for tag in ("EquitySecuritiesFvNi", "EquitySecuritiesWithoutReadilyDeterminableFairValueAmount")]
    # 존재는 None으로 판정한다 — 장기투자 값이 정상적인 0이어도 지분 태그로 넘어가면 안 된다(Codex 2차).
    has_lti = any(v is not None for v in lti_vals)
    # 장기투자 태그가 장기 채권과 **같은 자산**이면(값이 0.5% 안에서 같다) 한 번만 더한다 — SBUX OtherLongTermInvestments $313.2M =
    # AvailableForSaleSecuritiesDebtSecuritiesNoncurrent $313.2M(10-Q "Long-term investments" 한 줄)이 두 번 들어갔다(2026-10-16, 기존 카드 중 해당 0장).
    # 결산일까지 같아야 같은 자산으로 본다(값만 비교하면 다른 시점 잔액이 우연히 같을 때도 걸린다 — Codex 2026-10-16).
    def _last(tag):
        return newest(bmh.component_sum(cik, [tag]), asof)
    _lm = out["lt_marketable"]
    # 비교 날짜는 lt_marketable이 실제로 고른 태그의 행에서(앞 태그가 낡아 버려졌으면 대체 태그 — Codex 2차)
    _lm_row = (_last("MarketableSecuritiesNoncurrent") if fresh_latest(bmh.component_sum(cik, ["MarketableSecuritiesNoncurrent"]), annual_ok=True)
               else _last("AvailableForSaleSecuritiesDebtSecuritiesNoncurrent"))
    _dup = bool(_lm) and has_lti and _lm_row is not None and any(
        r and r["end"] == _lm_row["end"] and abs(r["val"] - _lm) < 0.005 * abs(_lm)
        for r in (_last("LongTermInvestments"), _last("OtherLongTermInvestments")))
    out["nonop_assets"] = (sum(v or 0 for v in lti_vals) if has_lti
                           else sum(v or 0 for v in equity_vals)) + (0 if _dup else _lm)
    # 투자 수익을 매출·영업이익에 넣는 회사(보험 — UNH "Investment and other income")는 그 투자가 영업 자산이다.
    # 비영업 자산으로 또 더하면 수익을 두 번 센다(2026-09-30 사용자 결정 "장기투자는 빼고 현금은 두기").
    # 투하자본 계산에서도 영업 자산으로 남는다. 현금·단기투자는 다른 회사처럼 순현금에 둔다.
    if cik in INVESTMENTS_OPERATING or cik in NONOP_FROM_EXTRA:
        out["nonop_assets"] = 0.0
    # 종목 지정 비영업자산(v2/nonop_extra.json). 같은 태그가 회사마다 다른 자산을 담아
    # (AvailableForSaleSecuritiesDebtSecurities는 흔히 단기 시장성 채권 전체다) 일괄 적용하면
    # 현금·단기투자와 겹친다. 10-Q 주석으로 확인한 종목만 목록에 올린다(AMZN Anthropic 전환사채).
    extra_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "nonop_extra.json")
    extra = json.load(open(extra_path)).get(ticker, []) if os.path.exists(extra_path) else []
    out["nonop_extra"] = sum(fresh_latest(bmh.component_sum(cik, [x["tag"]])) or 0 for x in extra if "tag" in x)
    # 표준 태그가 없는 자산은 10-Q 값으로 적는다({"value", "end", "filed"}). 공시일 이전 시점에는 쓰지 않고,
    # 더 새 값이 있으면 그것만 쓴다(같은 "name"끼리). TSLA SpaceX 지분·비트코인(2026-09-25).
    fixed = {}
    for x in extra:
        if "value" in x and (asof is None or x["filed"] <= asof):
            if x["name"] not in fixed or x["end"] > fixed[x["name"]]["end"]:
                fixed[x["name"]] = x
    # "kind": "preferred"는 비영업 자산이 아니라 보통주 앞 청구권(우선주)이다 — 주주가치에서만 빼고 투하자본은 건드리지 않는다
    # (음수 비영업 자산으로 넣으면 invested_capital이 그만큼 커졌다 — HPE Series C 의무전환 우선주, Codex 2026-10-21; 쓰는 종목 HPE뿐).
    _pref_fixed = sum(x["value"] for x in fixed.values() if x.get("kind") == "preferred")
    out["nonop_extra"] += sum(x["value"] for x in fixed.values() if x.get("kind") != "preferred")
    if _pref_fixed:
        out["preferred"] = (out.get("preferred") or 0) + _pref_fixed
    out["nonop_assets"] += out["nonop_extra"]
    # 이미 단기투자에 든 태그(META 상장주식 — 10-Q 공정가치 표의 시장성 증권 합계 안)는 뺀다
    excluded = {x["exclude"] for x in extra if "exclude" in x}
    if "EquitySecuritiesFvNi" in excluded and not has_lti:
        out["nonop_assets"] -= equity_vals[0] or 0

    # 운전자본은 재고·매출채권처럼 영업에 묶인 돈만 본다. 현금과 차입금은 뺀다
    # (그 둘은 순부채 쪽에서 따로 계산되므로 여기 넣으면 두 번 센다).
    ac = latest(bmh.component_sum(cik, ["AssetsCurrent"]), asof)
    lc = latest(bmh.component_sum(cik, ["LiabilitiesCurrent"]), asof)
    if ac and lc:
        cash = (out.get("cash") or 0) + (out.get("sti") or 0)
        st_debt = current_debt(cik, asof)
        # 유동자산에는 상장주식 같은 투자자산도 들어 있다. 영업에 묶인 돈이
        # 아니므로 운전자본에서 뺀다. NVDA는 EquitySecuritiesFvNi $42.8B가
        # 섞여 운전자본이 매출의 32.6%로 잡혔다(실제 18.5% 수준).
        # 비영업 자산 쪽과 같은 신선도 확인 — 지분증권 태그가 끊긴 회사는 몇 년 전 값이 운전자본에서 빠지고 있었다
        # (AMAT 2022-10 $771M·KO 2024-03 $2,106M, 안건 D14 2026-11-06)
        # 태그는 유·비유동을 가르지 않는다 — 원문으로 '유동자산 안·단기투자 줄 밖'이 확인된 종목(v2/invest_current.json)의 그 결산일부터만 뺀다.
        # 아니면 비유동 투자(DAL·JNJ·ABT)를 유동자산에서 빼거나, 단기투자·현금 줄에 이미 든 금액(PFE·CSCO·FTNT·VRTX·WDAY)을 두 번 뺐다(안건 E69, 2026-11-07)
        _ic = INVEST_CURRENT.get(ticker)
        _fv = newest(bmh.component_sum(cik, ["EquitySecuritiesFvNi"]), asof) if _ic and _ic.get("class") == "current" else None
        invest_assets = 0 if ("EquitySecuritiesFvNi" in excluded or not _ic or _ic.get("class") != "current" or not _fv or _fv["end"] < _ic["from"]) else (
            fresh_latest(bmh.component_sum(cik, ["EquitySecuritiesFvNi"])) or 0)
        if (not _ic or _ic.get("class") == "unresolved") and "EquitySecuritiesFvNi" not in excluded and (fresh_latest(bmh.component_sum(cik, ["EquitySecuritiesFvNi"])) or 0) > 0:
            out["_ic_unclassified"] = True   # 신선한 지분증권이 있는데 위치 미확인 — dq로 드러내 조사 목록에(Codex E69)
        # 10-Q 값으로 적은 자산 중 유동자산 안에 든 것("current": true — MMM Solventum 지분, 기타 유동자산)도 운전자본에서 뺀다.
        # 표준 태그가 3월에 멈춰 1년 전 시점에는 0으로 잡혀 운전자본 변화가 왜곡됐다(Codex 2026-10-21, 해당 종목 MMM뿐).
        invest_assets += sum(x["value"] for x in fixed.values() if x.get("current"))
        out["invest_assets"] = invest_assets
        out["nwc"] = (ac - cash - invest_assets) - (lc - st_debt)
        _ac = newest(bmh.component_sum(cik, ["AssetsCurrent"]), asof)
        out["nwc_end"] = _ac["end"] if _ac else None
    out["ticker"], out["asof"] = ticker, asof   # 한계 매출/자본 계산용(scenarios)

    # ── 데이터 품질(2026-09-25 사용자 결정) — 유니버스 427종목 중 34%가 아래 신호 하나 이상 ──
    out["dq"] = []
    if out.pop("_ic_unclassified", False):
        out["dq"].append("invest_unclassified")   # 운전자본 지분증권 위치 미확인(invest_current.json에 없음) — 차감 0으로 계산
    if out.pop("_debt_fallback", False):
        out["dq"].append("debt_total_fallback")
    # 주식 수: 표지·재무상태표 값이 없거나 희석 가중평균(분할 보정)의 0.5~2배 밖이면 희석 가중평균으로.
    # SPG는 한 클래스만 잡혀 8,000주로 주당 $6,834가 나왔다.
    import splits as _splits
    _, wrows = bmh.pick_tag(cik, ["WeightedAverageNumberOfDilutedSharesOutstanding"])
    wq = sorted([e for e in wrows if "start" in e and e.get("filed") and (asof is None or e["filed"] <= asof)
                 and 80 <= (date.fromisoformat(e["end"]) - date.fromisoformat(e["start"])).days <= 100],
                key=lambda e: (e["end"], e["filed"])) if wrows else []
    if wq:
        wd = wq[-1]["val"] * feh.split_ratio(wq[-1]["filed"], _splits.for_ticker(ticker))
        # 희석 가중평균을 백만 주 단위 숫자로 잘못 태깅한 회사(MCD 2026년 "711.1"주)는 대조값으로 쓸 수 없다 — 백만 배로 되돌린다
        # (100만 주 미만은 S&P500 기업으로 불가능). 그대로 두면 표지 주식 수 7.08억 주를 711주로 바꿔 주당 가치가 9천만 달러가 됐다(2026-10-02).
        # F3 (b)(2026-10-10): 천 단위로 낸 WA(TER 164,050·DLR·CCL)와 천 단위 오타로 큰 WA(WAT 2026)도 — 배율은 표지에 가장 가까운 것.
        sh = out.get("shares")
        wd, _unit = bmh.wa_unit(wd, sh)
        if _unit:
            out["dq"].append(f"weighted_shares_unit:{wq[-1]['val']}{_unit}")
        if (_unit and sh and not (0.5 <= sh / wd <= 2.0)) or (sh is not None and sh < 1e5 and wd < 1e5):
            out["dq"].append("shares_suspect")   # F3 (b): 배율을 골라도 표지와 안 맞거나 둘 다 터무니없이 작다
        if not sh or not (0.5 <= sh / wd <= 2.0):
            out["dq"].append(f"shares_fallback:{sh}->{wd:.0f}")
            out["shares"] = wd
            _sh_wa = (wq[-1]["start"], wq[-1]["end"])
    elif not out.get("shares") or out["shares"] < 1e7:
        # 대조할 희석 가중평균도 없는데 주식 수가 없거나 1,000만 주 미만(S&P500 기업으로는 불가능)이면
        # 계산하지 않는다(SPG는 2013년 이후 주식 수를 표준 태그로 내지 않아 8,000주가 잡혔다).
        out["dq"].append(f"shares_missing:{out.get('shares')}")
        out["shares"] = None
    # 카드별 전환·교환 증권 표(v2/share_claims.json, E44 §3)가 있는 종목은 카드 모드에서 표만 쓰고 아래 상수(ECON_SHARES·SHARES_ADD)는
    # 읽지 않는다(이중 금지 — 상수는 연구 모드 전용, §3.2). 연구 모드(ASOF_REF)에서는 표가 꺼져 지금처럼 상수.
    _sc_card = _sc.has(ticker)
    _sc_hold = None
    # Up-C 구조(지주회사 주식 + 교환 가능한 파트너십 지분)는 영업이익 전체를 쓰므로 주식 수를 회사가 밝힌 경제적 전체 주식 수
    # (보통주·파트너십 지분, 미가득 참여분 포함 — BX "Distributable Earnings Shares Outstanding")로 바꾼다. 그대로 두면 BX는
    # Blackstone Holdings 지분(이익의 약 43%) 몫까지 Class A 7.5억 주에 몰려 주당 가치가 약 1.66배가 됐다(2026-10-02, Codex 1차 반영).
    if ticker in ECON_SHARES and out.get("shares") and not _sc_card:
        rows = sorted(ECON_SHARES[ticker], key=lambda x: x["end"])
        ok = [x for x in rows if asof is None or x["filed"] <= asof]
        u = (ok[-1] if ok else rows[0])["value"]   # 공시 전 시점은 가장 이른 값(2024-09-30, 이후 값과 1% 안쪽)
        out["dq"].append(f"econ_shares:{out['shares']:.0f}->{u}")
        out["shares"] = u
    # 보통주와 똑같이 이익에 참여하는 전환우선주(회사가 기본 EPS에도 전환된 것으로 넣는다)는 전환 주식 수를 더한다 — 표지 주식 수에는 없다.
    if ticker in SHARES_ADD and out.get("shares") and not _sc_card:
        add = sum(x["shares"] for x in SHARES_ADD[ticker] if asof is None or x["filed"] <= asof)
        if add:
            out["dq"].append(f"shares_add:{out['shares']:.0f}+{add}")
            out["shares"] += add
    if _sc_card and out.get("shares"):
        _d = asof or date.today().isoformat()
        _daily = [b for b in bmh.load_daily(ticker) if b[0] <= _d]
        _px = _daily[-1][4] if _daily else None
        _wa = _sh_wa
        # 관측 결산일은 최종 채택된 값에만 — 낡아서 버린(0·None) 구성요소의 결산일로 표 금액을 빼면 버린 청구권을 다시 뺀다(Codex)
        _ob = lambda k: None if k in _stale else _obs.get(k)    # 채택된 0은 관측으로 둔다(소멸·상환된 구성요소, Codex r2)
        _pf = [x["end"] for x in fixed.values() if x.get("kind") == "preferred"]
        try:
            _sh_new = _sc.adjusted_shares(ticker, _d, _px, out["shares"], _sh_end, base_is_wa=bool(_wa),
                                          wa_start=_wa[0] if _wa else None, wa_end=_wa[1] if _wa else None)
            _c = _sc.claims(ticker, _d, _px, {"equity": (newest(eq_rows, asof) or {}).get("end"), "nci": _ob("nci"),
                                             "preferred": _ob("preferred"), "debt": _ob("debt"),
                                             "dcf_pref": max(_pf) if _pf else _ob("preferred")})
        except _sc.ClaimHold as _ex:
            # 표 짝 금액이 그 결산일에 없다 — 그 종목 DCF만 계산 보류(dq claim_hold, 설계 §3.3)
            out["dq"].append(f"claim_hold:{_ex}")
            _sc_hold = "카드별 증권 표 짝 금액 없음"
        else:
            out["shares"] = _sh_new
            for _k, _f in (("preferred", "dcf_pref"), ("nci", "nci_remove"), ("debt", "principal_in_debt")):
                if _c[_f] and _c[_f] > (out.get(_k) or 0) + 1:
                    # 표가 빼는 금액이 엔진에 실린 잔액보다 크다 — 짝 금액 배분 오류(음수 잔액이 된다, Codex r2) → 보류
                    _sc_hold = "카드별 증권 표 짝 금액 > 엔진 잔액"
                    out["dq"].append(f"claim_hold:{_k} 표 {_c[_f]:,.0f} > 엔진 {out.get(_k) or 0:,.0f}")
                elif _c[_f]:
                    out[_k] = (out.get(_k) or 0) - _c[_f]
            # 보통주로 본 증권의 장부가는 투하자본에도 자본으로 남긴다 — 내가격 전환사채(차입금에서 뺀 만큼)·교환 단위(ce_add, 지배주주 자본 밖).
            # 빼기만 하면 투하자본이 그만큼 사라져 ROIC가 튄다(BE 7.4% → 37.1%, Codex·Fable). 우선주(pref_in_p)는 투하자본에 원래 없다.
            _eq_add = _c["principal_in_debt"] + _c["ce_add"]
            if _eq_add and out.get("equity") is not None:
                out["equity"] += _eq_add
            out["dq"].append("share_claims")
    # 차입금: 최근 4분기 이자비용 ÷ 차입금이 15%를 넘거나, 이자비용이 $1억 넘는데 차입금이 0이면
    # 차입금이 빠졌을 가능성(회사 자체 태그 — CMCSA 장기차입금). 고치지 않고 표시만 한다(검증 패널 제외).
    interest = ttm(["InterestExpense", "InterestExpenseNonoperating", "InterestExpenseDebt"])
    debt_all = (out.get("debt") or 0)
    if interest and interest > 1e8 and (debt_all <= 0 or interest / debt_all > 0.15):
        out["dq"].append(f"debt_suspect:interest={interest / 1e9:.2f}B,debt={debt_all / 1e9:.2f}B")
    if effective_tax(out) != (out["tax"] / out["pretax"] if out.get("tax") is not None and out.get("pretax") else None):
        out["dq"].append("tax_fallback")
    # 재무상태표 항목을 낡아서 버렸으면(0으로 계산) 표식 — 총자산의 1% 이상이면 bs_stale, 미만이면 bs_stale_minor(2026-10-25)
    _assets_rows = [e for e in bmh.component_sum(cik, ["Assets"]) if asof is None or e["available"] <= asof]
    _hold = []
    for _n, (_v, _e) in sorted(_stale.items()):
        # 문턱은 그 시점(asof) 총자산의 1%. 옛 결산일 총자산으로 재면 10년 넘게 전에 없어진 작은 값(FAST 2012 단기투자 $30M, FIX 2015 비지배 $20M,
        # SO 2009 우선주)이 커 보여 카드 판정이 통째로 보류됐다(r3 회귀 2026-10-25) — 지금 규모에서 1% 미만이면 bs_stale_minor로 표시만.
        _ar = newest(_assets_rows, asof)
        _big = bool(_ar and _ar["val"]) and abs(_v) >= 0.01 * _ar["val"]
        out["dq"].append(f"{'bs_stale' if _big else 'bs_stale_minor'}:{_n}={_v / 1e9:.2f}B@{_e}")
        if _big and _n in ("debt", "cash", "sti", "nci", "preferred"):   # 비지배지분·우선주도(APA 이집트 합작 비지배 $0.9B, SRE — Fable r3)
            _hold.append((_n, _e))
    for _n, _e in sorted(_annual.items()):
        out["dq"].append(f"bs_annual:{_n}@{_e}")
    for _n, _e in sorted(_alt.items()):
        out["dq"].append(f"cash_total_tag@{_e}")
    # 큰 차입금·현금·단기투자·비지배지분·우선주를 그 시점 공시에서 못 찾으면(낡아서 버림 — 0으로 두면 차입금 누락은 가치가 부풀고 현금 누락은 줄어든다)
    # DCF를 보류한다: 카드는 '계산 보류 · 사유', 연구 패널은 dq 필터로 뺀다(2026-10-25 사용자 결정). 실제로 없어진 것을 원문으로
    # 확인한 항목은 bmh.EV_ZERO_FROM_BY_CIK에 0으로 적어 보류에서 뺀다.
    if _hold or _sc_hold:
        out["dcf_hold"] = ", ".join([f"{_HOLD_NAME[n]}(마지막 값 {e})" for n, e in _hold] + ([_sc_hold] if _sc_hold else []))
        out["dq"].append("dcf_hold:" + ",".join([n for n, _ in _hold] + (["claim_hold"] if _sc_hold else [])))
    if out.get("_fl_annual"):
        out["dq"].append(f"fl_capex_annual:{out.pop('_fl_annual')}")
    return out


# 세전이익을 표준 태그로 내지 않는 회사(CIK) — 순이익 + 법인세로 만든다. ORCL은 2018-08 뒤로 회사 고유 태그만 쓴다.
# MRVL: 세전이익을 연간에만 태그해 분기 TTM이 없다 → 순이익 + 법인세(2026-10-01, 본업 기준 PER·순이익률·DCF 세율)
# CASY: 분기 세전은 표준 태그, 10-K 연간 세전은 IncomeLossAttributableToParent에만 있어 4분기가 비고 세율이 21%로 떨어졌다 → 순이익 + 법인세(Codex r1, 2026-10-25)
PRETAX_FROM_NI_TAX = {"0001341439", "0001835632", "0000726958"}
# 세전이익을 다른 이름의 태그로 내는 회사. PSX는 손익계산서 "Income before income taxes"(Q2 2026 4,971, 비지배지분 몫 포함)를
# IncomeLossIncludingPortionAttributableToNoncontrollingInterest로만 낸다 — 다른 회사에선 순이익 태그라 목록에 일괄로 넣지 않는다.
# 순이익(귀속) + 법인세로 만들면 비지배지분 몫만큼 작다(4,939, Codex 2026-10-13).
PRETAX_TAG_BY_CIK = {"0001633917": "IncomeLossAttributableToParent",   # PYPL: 손익계산서 "Income before income taxes"를 이 태그로 낸다(Q3 2026 $1,374M, 표준 세전 태그 없음, 2026-10-28)
                     "0001534701": "IncomeLossIncludingPortionAttributableToNoncontrollingInterest",
                     # PNW: 10-Q가 세전이익("Income before income taxes", Q2 2026 $212.1M)을 이 태그로 낸다(10-K 연간도 같은 값 738.4) — 표준 태그는 10-K만이라 세율이 21%로 떨어졌다(2026-10-25)
                     "0000764622": "IncomeLossIncludingPortionAttributableToNoncontrollingInterest",
                     # NI: 손익계산서 "Income before income taxes"(상반기 2026 $689.1M, 비지배지분 몫 포함)를 이 태그로만 낸다 — 표준 세전 태그가 없어 세율이 21%로 떨어졌다(2026-10-25)
                     "0001111711": "IncomeLossFromContinuingOperationsBeforeIncomeTaxesDomestic",
                     "0000822416": "IncomeLossFromContinuingOperationsBeforeIncomeTaxesDomestic",
                     "0001383312": "IncomeLossAttributableToParent",   # BR: 손익계산서 "Earnings before income taxes"(Q1 FY27 $109.7M)를 이 태그로 낸다 — 표준 세전 태그는 2020-03에 멈춤(2026-11-09)
                     "0000910521": "IncomeLossAttributableToParent",   # DECK: 손익계산서 "Income before income taxes"(Q2 FY27 $403.5M)를 이 태그로 낸다 — 표준 세전 태그는 10-K 연간 국내·해외 분리뿐(2026-11-03)   # PHM: 표준 세전 태그는 2022-03에 멈춤(Q3 2026 $625.2M, 2026-11-03)
                     # ITW: 손익계산서 "Income Before Taxes"(Q2 2026 $1,080M)를 이 태그로 낸다 — 표준 세전 태그는 2021-06에 멈춰 세율이 법정 21%로 떨어졌다(2026-10-22)
                     "0000049826": "IncomeLossIncludingPortionAttributableToNoncontrollingInterest"}


S2C_MAX = 10.0   # 매출/자본 상한 — 자본을 거의 안 쓰는 회사의 발산 방지
S2C_MIN_GROWTH = 0.02   # 한계 매출/자본을 재는 최소 1년 매출 증가율(2026-11-05 사용자 결정)


IFRS_LEASE = bmh.IFRS_LEASE     # IFRS 16 — 리스 비용이 영업이익 밖이라 리스부채는 빚(B16) — 목록은 배수 엔진과 하나(E61)


CURRENT_DEBT_FRESH_DAYS = 200
# 단기차입(ShortTermBorrowings) 태그가 유동 장기차입을 이미 담은 합계인 회사 — 같은 결산일 두 값이 2% 안(Fable 감사 2026-10-03).
# IBM(5.775 대 5.772)·PM·DVN·LITE·DOV·COO·HWM·APTV. 숫자가 비슷하다는 것만으로 일반화하지 않는다(Codex — 우연히 같을 수 있음).
STB_INCLUDES_CURRENT_LTD = {"0001932393", "0000051143", "0001413329", "0001090012", "0001633978", "0000029905", "0000711404", "0000004281", "0001521332"}


def current_debt(cik, asof):
    """운전자본에서 되돌릴 유동 차입(B17, 2026-10-03 사용자 결정 — 사전 등록 V1).

    예전에는 `LongTermDebtCurrent`(장기차입금 1년 내 만기분) 하나만 되돌려, 기업어음·단기차입·유동 금융리스가 늘면 운전자본이
    줄고 순투자가 작게 잡혔다(Codex). 유동자산 결산일(`AssetsCurrent`)을 기준으로 두 후보를 만든다.
      A = DebtCurrent(유동 차입 합계 — 유동 금융리스 포함)
      B = 유동 장기차입(LongTermDebtAndCapitalLeaseObligationsCurrent, 없으면 LongTermDebtCurrent)
          + 단기차입(ShortTermBorrowings, 없으면 CommercialPaper) + 유동 금융리스(합계 태그를 안 쓴 경우만)
    각 태그는 그 결산일 값, 없으면 결산일 이전 200일 안의 마지막 값(연말에만 공시하는 회사 — MCD). **결산일이 더 최근인 후보가
    이기고**(이어 쓴 옛 값이 같은 결산일 값을 이기지 않게 — Fable: VZ 2025-12 $18.6B 대 2026-06 $21.8B), 결산일이 같으면 큰 쪽.
    B의 결산일은 구성요소 중 가장 오래된 것으로 본다. 단기차입이 유동 장기차입을 이미 담은 회사(IBM·BMY)는 더하지 않는다.
    한계: 유동부채(LiabilitiesCurrent)는 base_inputs가 따로 latest로 고른다 — 유동자산과 결산일이 다를 수 있다(카드에서는 일치 확인).
    """
    ac_rows = [e for e in bmh.component_sum(cik, ["AssetsCurrent"]) if e.get("available", e["end"]) <= (asof or "9999")]
    if not ac_rows:
        return 0
    end = max(e["end"] for e in ac_rows)   # 공개일 순서의 마지막이 아니라 가장 늦은 결산일(2026-10-25)

    def pick(tag):
        rows = [e for e in bmh.component_sum(cik, [tag]) if e.get("available", e["end"]) <= (asof or "9999")
                and e["end"] <= end and (date.fromisoformat(end) - date.fromisoformat(e["end"])).days <= CURRENT_DEBT_FRESH_DAYS]
        if not rows:
            return None
        r = sorted(rows, key=lambda e: (e["end"], e.get("available", "")))[-1]
        return r["end"], r["val"]

    def fresher(a, b):      # 결산일이 더 최근인 쪽, 같으면 a
        if a is None:
            return b
        if b is None:
            return a
        return a if a[0] >= b[0] else b

    A = pick("DebtCurrent")
    comb, ltd = pick("LongTermDebtAndCapitalLeaseObligationsCurrent"), pick("LongTermDebtCurrent")
    lt = fresher(comb, ltd)
    _stb, _cp = pick("ShortTermBorrowings"), pick("CommercialPaper")
    stb = fresher(_stb, _cp)
    stb_is_tag = stb is not None and stb is _stb        # 기업어음은 합계 태그가 될 수 없다 — "포함" 판단은 ShortTermBorrowings일 때만(Fable: PH 우연 일치)
    same = lambda x, y: x and y and x[0] == y[0] and abs(x[1] - y[1]) <= 0.02 * max(abs(x[1]), abs(y[1]), 1)
    # 단기차입 태그가 이미 유동 장기차입을 담은 합계인 회사가 있다(Fable 감사 2026-10-03). 같은 결산일에 유동 차입 합계(DebtCurrent)와
    # 같으면(BMY $1.027B) 합계로 본다 — 그 합계는 유동 금융리스까지 담는다. 유동 장기차입과만 비슷한 경우는 우연일 수 있어(Codex) 감사로
    # 확인한 회사만 명단(STB_INCLUDES_CURRENT_LTD)으로 처리한다.
    by_total = stb_is_tag and same(stb, A)
    inclusive = by_total or (stb_is_tag and cik in STB_INCLUDES_CURRENT_LTD and lt is not None)
    parts = [x for x in (lt, stb) if x]
    B = None
    if parts:
        B_val = max(x[1] for x in parts) if inclusive else sum(x[1] for x in parts)
        B_end = min(x[0] for x in parts)       # 가장 오래된 구성요소의 결산일로 비교 — 이어 쓴 옛 값이 같은 결산일 합계(A)를 이기지 않게(Codex)
    if (lt is not comb or comb is None) and not by_total:
        fl = pick("FinanceLeaseLiabilityCurrent")       # 금융리스만 있는 회사(REGN)도 넣는다
        if fl:
            B_val = (B_val if parts else 0) + fl[1]
            B_end = min(B_end, fl[0]) if parts else fl[0]
            parts = parts + [fl]
    if parts:
        B = (B_end, B_val)
    if A is None and B is None:
        return 0
    if A is None or B is None:
        return (A or B)[1]
    if A[0] != B[0]:
        return (A if A[0] > B[0] else B)[1]
    return max(A[1], B[1])


def invested_capital(base):
    """영업에 묶인 투하자본 = 자기자본 + 차입금 + 리스 − 현금·단기투자 − 비영업자산.

    운용리스(op_lease)는 뺀다 — 영업이익이 임차료를 이미 뺐으므로 사용권자산도 투하자본에 넣지 않는다(B16)."""
    return ((base.get("equity") or 0) + (base.get("debt") or 0) + (base.get("lease") or 0) - (base.get("op_lease") or 0)
            - (base.get("cash") or 0) - (base.get("sti") or 0) - (base.get("nonop_assets") or 0))


# 본국 법정세율. 실효세율이 뜻을 잃을 때(세전이익 ≤ 0, 0~40% 밖) 대신 쓴다(2026-09-25 사용자 결정).
STATUTORY_TAX = {"TSM": 0.20,
                 # RCL: 라이베리아 법인, 국제 해운 소득은 미국 세법 883조로 면세 — 실효세율 약 1~2%(Q2 2026 세전 $1,150M에 세금 $14M). 세금 태그가 듬성해 TTM을 못 만들면 21%로 떨어졌다(2026-10-22)
                 "RCL": 0.02,
                 # NCLH: 버뮤다 법인, 법인세 거의 없음(세전 ≈ 순이익) — TTM 세금이 음수라 21%로 떨어져 기본이 −$14.10이 됐다(0~1%면 약 −$3, 표는 −2 그대로, Codex r1 2026-11-04)
                 "NCLH": 0.01}
TERMINAL_STATUTORY = True   # 예측기간 세율을 법정세율로 수렴, 잔존은 법정세율(2단계, 2026-09-25)
TAX_OK = (0.0, 0.40)


def effective_tax(base):
    """최근 4분기 실효세율. 세전이익이 0 이하이거나 세율이 0~40% 밖이면 본국 법정세율.

    TRMB는 세전이익이 약 0이라 세율이 음수가 되어 세후 영업이익이 부풀었다(유니버스 55곳, 2026-09-25)."""
    tax, pre = base.get("tax"), base.get("pretax")
    if tax is not None and pre and pre > 0 and TAX_OK[0] <= tax / pre <= TAX_OK[1]:
        return tax / pre
    return STATUTORY_TAX.get(base.get("ticker"), 0.21)


# 경제적 전체 주식 수(분기 실적 보도자료 "Distributable Earnings Shares Outstanding" = 참여 보통주 + 참여 파트너십 지분, 분기 말).
ECON_SHARES = {"BX": [{"end": "2024-09-30", "value": 1221580941, "filed": "2024-10-17"},
                      {"end": "2024-12-31", "value": 1221171137, "filed": "2025-01-30"},
                      {"end": "2025-03-31", "value": 1221507649, "filed": "2025-04-17"},
                      {"end": "2025-06-30", "value": 1230142232, "filed": "2025-07-24"},
                      {"end": "2025-09-30", "value": 1229184102, "filed": "2025-10-23"},
                      {"end": "2025-12-31", "value": 1228769322, "filed": "2026-01-29"},
                      {"end": "2026-03-31", "value": 1230169747, "filed": "2026-04-23"},
                      {"end": "2026-06-30", "value": 1243813031, "filed": "2026-07-23"}]}


# 보통주 동등 전환우선주(전환 주식 수, 발행 8-K 접수일부터). LITE: NVIDIA Series A 2,876,415주($695.31, $2.0B, 2026-03-02 8-K) —
# 배당 없이 전환 기준으로 참여해 회사가 기본·희석 EPS 모두 전환 주식을 넣는다(10-K 주당이익 주석). 재무상태표 우선주 2.9M주(2026-10-22).
# SPG(UPREIT): 운영 파트너십 외부 파트너 유닛 55,826,340(2026-06-30, 지분 14.7%) — 보통주와 1:1 교환되고 같은 분배를 받아 회사 FFO 주당 값도
# 주식 + 유닛으로 나눈다. 주식에 더하고, 비지배지분은 부동산 비지배분(OtherMinorityInterests)만 뺀다(유닛 장부가 $758M를 또 빼면 이중 차감, 2026-10-22).
SHARES_ADD = {"LITE": [{"shares": 2876415, "filed": "2026-03-02", "src": "8-K 2026-03-02 3.02항"}],
              "SPG": [{"shares": 55826340, "filed": "2026-08-10", "src": "Q2 2026 10-Q 운영 파트너십 재무상태표(외부 파트너 유닛)"}]}


def run_dcf(base, growth, wacc, terminal, exit_mult, years=5,
            margin_path=None, s2c=None, tax_rate=None, roic_fade=0.5):
    """무차입 DCF — **매출/자본 비율(sales-to-capital)** 재투자 (2026-09-24 사용자 결정).

    FCF = NOPAT − 재투자,  NOPAT = 매출 × 영업이익률 × (1 − 세율),
    재투자 = 그 해 매출 증가분 ÷ 매출/자본 비율.

    예전 구조(설비투자 비율을 감가상각 수준으로 5년에 걸쳐 내리고, 감가상각은 투자를
    따라 올리고, EBITDA 마진은 고정)에는 두 결함이 있었다.
      1. 투자 비용(늘어난 상각)은 영업이익을 깎는데 그 투자가 버는 이익은 0이었다.
         AMZN "현재 마진 유지" 시나리오의 영업이익률이 12.1% → 7~10%로 떨어져 카드 문구와
         계산이 어긋났다(MSFT 46.8% → 38~43%).
      2. 영업이익률만 고정하면(중간 시도) 반대로 상각이 늘수록 현금이 남고, 4~5년차 순투자가
         음수가 되는 이음새가 생겼다(Fable·재계산 확인: AMZN −$19B, MSFT −$21B).
    성장을 자본으로 "사게" 하면 새 자본이 마진을 버는 것이 가정이 아니라 구조가 되고,
    잔존 재투자율 g/ROIC와 같은 식(한계 ROIC = 영업이익률 × (1−세율) × 매출/자본)이라
    이음새가 없다. 설비투자·감가상각·운전자본은 투하자본 안에 함께 들어 있어 따로 두지 않는다.

    `s2c`를 비우면 매출 ÷ 현재 투하자본(이력 평균 효율)을 쓴다.
    """
    rev0 = base["revenue"]
    margin0 = base["opinc"] / rev0
    # 세율 경로(2026-09-25 사용자 결정, 다모다란): 예측기간은 실효세율에서 법정세율로 선형 수렴하고
    # 잔존은 법정세율. 실효세율(AVGO 5%)이 잔존가치에 영구히 들어가던 문제를 막는다.
    # 세율을 직접 넘기면(tax_rate=) 경로 없이 그 값 하나를 쓴다.
    if tax_rate is None:
        t0 = effective_tax(base)
        t_stat = STATUTORY_TAX.get(base.get("ticker"), 0.21) if TERMINAL_STATUTORY else t0
        tax_path = [t0 + (t_stat - t0) * i / (years - 1) for i in range(years)] if years > 1 else [t_stat]
        tax_rate, tax_term = t0, t_stat
    else:
        tax_path, tax_term = [tax_rate] * years, tax_rate
    margins = margin_path or [margin0] * years
    invested = invested_capital(base)
    if s2c is None:
        # 투하자본이 0에 가깝거나 음수(순현금·비영업자산이 자본보다 큼)면 비율이 무한대로
        # 튄다. 상한 S2C_MAX로 막는다 — 0 경계 양쪽에서 값이 이어지게(Codex: 투하자본
        # 0.001→0에 가치가 78→−5로 뒤집히던 폴백 1.0을 대체). AAPL이 7.9로 가장 높다.
        s2c = min(rev0 / invested, S2C_MAX) if invested > 0 else S2C_MAX
    # 연도별 경로도 받는다(기본 시나리오: 최근 효율 → 평균). 잔존은 마지막 해 값을 쓴다.
    s2c_path = list(s2c) if isinstance(s2c, (list, tuple)) else [s2c] * years

    rows, rev = [], rev0
    for i in range(years):
        new_rev = rev * (1 + growth[i])
        ebit = new_rev * margins[i]
        nopat = ebit * (1 - tax_path[i])
        if REINVEST_LEAD:
            # 올해 투자가 **다음 해** 매출 증가를 만든다(잔존 고든 공식과 같은 시점 규약). 같은 해로 두면
            # ROIC = 할인율인데도 성장이 가치를 만든다 — 사전 등록 엔진 단위검정 ①에서 성장 30%에 +31%(2026-09-26).
            g_next = growth[i + 1] if i + 1 < years else terminal
            reinvest = new_rev * g_next / s2c_path[i]
        else:
            reinvest = (new_rev - rev) / s2c_path[i]
        fcf = nopat - reinvest
        rev = new_rev
        # 기중 할인(Dechra 모델과 같은 0.5년 관행)
        disc = 1 / (1 + wacc) ** (i + 0.5)
        rows.append({"year": i + 1, "revenue": rev, "ebit": ebit, "nopat": nopat,
                     "reinvest": reinvest, "fcf": fcf, "pv": fcf * disc})

    pv_sum = sum(r["pv"] for r in rows)
    if REINVEST_LEAD:
        # 1년차 매출 증가를 만들 투자는 지금(0년) 들어간다 — 빠뜨리면 첫해 성장이 공짜가 된다.
        # 기중 할인 규약에서 i년차 흐름은 i−0.5 시점이므로, 1년차 성장을 위한 투자는 −0.5 시점이다.
        reinvest0 = rev0 * growth[0] / s2c_path[0]
        pv_sum -= reinvest0 * (1 + wacc) ** 0.5
    last = rows[-1]

    # 잔존: 재투자율 = 영구성장률 / ROIC. 예측기간의 한계 ROIC는 마진 × (1−세율) × 매출/자본이고,
    # 잔존에서는 경쟁이 초과수익을 깎으므로 할인율 쪽으로 절반 수렴시킨다(roic_fade).
    # NVDA는 현재 ROIC가 78.5%라 그대로 두면 잔존 FCF가 NOPAT의 96.8%가 되고, 이 가정 하나가
    # 주당 $54를 만든다(검증에서 확인).
    roic = margins[-1] * (1 - tax_term) * s2c_path[-1]
    roic_t = wacc + (roic - wacc) * roic_fade if roic > wacc else roic
    # ROIC가 영구성장률 이하면 성장이 가치를 만들지 못한다 — 재투자율을 1로 두어 잔존 현금흐름이 0.
    reinvest_rate = min(max(terminal / roic_t, 0.0), 1.0) if roic_t > terminal else 1.0
    nopat_t = last["revenue"] * (1 + terminal) * margins[-1] * (1 - tax_term)
    fcf_t = nopat_t * (1 - reinvest_rate)

    tv_ggm = fcf_t / (wacc - terminal) if wacc > terminal else float("nan")
    # 예측기간 현금흐름을 기중(i+0.5)으로 할인하므로 잔존가치도 같은 기준으로 맞춘다.
    pv_ggm = tv_ggm / (1 + wacc) ** (years - 0.5)
    # 출구배수는 참고용이다(영업이익 배수). **영구성장 하나만 쓴다** — 두 방법을 평균내지
    # 않는다(2026-09-20 결정). exit_mult=0이면 예측기간 현재가치다.
    ev_exit = pv_sum + last["ebit"] * exit_mult / (1 + wacc) ** (years - 0.5)
    ev = pv_sum + pv_ggm

    net_debt = ((base.get("debt") or 0) + (base.get("lease") or 0) - (base.get("op_lease") or 0)   # 운용리스는 영업비용(B16)
                - (base.get("cash") or 0) - (base.get("sti") or 0))
    equity = (ev - net_debt - (base.get("nci") or 0) - (base.get("preferred") or 0)
              + (base.get("nonop_assets") or 0))
    return {"rows": rows, "pv_sum": pv_sum, "ev_ggm": ev, "ev_exit": ev_exit, "fcf_terminal": fcf_t,
            "ev": ev, "net_debt": net_debt, "equity": equity,
            "per_share": (equity / base["shares"]) if base.get("shares") else None, "tax_rate": tax_rate,
            "tax_terminal": tax_term,
            "margin0": margin0, "s2c": s2c_path[-1], "s2c_path": s2c_path, "invested": invested,
            "roic": roic, "roic_terminal": roic_t, "reinvest_rate": reinvest_rate}


def history(ticker, asof=None, window_start=None):
    """성장률·마진 이력을 SEC에서 뽑는다. 시나리오 가정의 출처다.

    사람이 성장률을 고르면 그게 답을 정하므로(순방향 DCF의 근본 문제),
    가정은 회사 자신의 실적 이력에서만 만든다.
    """
    cik = feh.CIKS[ticker]

    def ttm_map(tags):
        tag, rows = bmh.pick_tag(cik, tags)
        return {e["end"]: e for e in bmh.ttm_series(bmh.quarterly_flow(rows, ticker))} if rows else {}

    rev = ttm_map(bmh.FLOW_TAGS["revenue"])
    op = ttm_map(bmh.EBITDA_TAGS["opinc"])
    dates = sorted(set(rev) & set(op))

    # 한 분기가 **언제 세상에 나왔는지**는 결산일이 아니라 공시일이다. 예전에는
    # 결산일로 asof를 잘라, 2026-08-01 시점 계산에 아직 공시되지 않은 7월 분기
    # (공시 2026-08-26)가 들어갔다(Codex 발견). `base_inputs`는 `latest()`로
    # 공시일을 지키고 있었으므로 한 함수 안에서 두 기준이 섞여 있었다.
    def avail_of(x):
        return max(rev[x]["available"], op[x]["available"])

    # window_start: 과거 시점 재현은 그 시점 기준 약 5년 창을 쓴다(research/point_in_time_replay.py).
    hw = HISTORY_WINDOW.get(ticker, (WINDOW_START, 13))
    # 연구용 시점 재현(bmh.ASOF_REF)에서는 분사 이력 시작일이 평가일보다 뒤면 쓰지 않는다 — 나중에 정한 날짜라 그 전 평가일에는
    # 미래 정보다(WDC 2025, C8 — Codex). 카드 경로는 그대로.
    if bmh.ASOF_REF and asof and hw[0] > asof:
        hw = (WINDOW_START, 13)
    ws = window_start or hw[0]
    dates = [x for x in dates if x >= ws
             and (asof is None or avail_of(x) <= asof)]
    if len(dates) < hw[1]:
        return None
    # 영업이익률 이력 — run_dcf의 마진 경로와 같은 정의(2026-09-24, 전에는 EBITDA 마진).
    margins = {x: op[x]["val"] / rev[x]["val"] for x in dates}
    k = sorted(margins)

    def cagr(quarters):
        """실제 경과 연수로 나눈다. 분기 수가 모자라면 그만큼 짧은 기간의 CAGR이
        되므로(MSFT는 창 안 분기가 20개라 4.75년) 라벨이 아니라 실제 값을 쓴다.
        시작점은 **날짜로** 고른다 — 끝에서 quarters/4년(45일 여유) 이상 떨어진 가장 늦은 점, 없으면 가장 이른 점.
        예전엔 "quarters개 앞 점"이라 영업이익이 빈 분기가 있으면 3년 성장률이 4.75년 구간이 됐다(COP 2022년, Codex 2026-10-02).
        빈 분기가 없으면 결과가 같다."""
        # 성장률은 매출만 쓰므로 매출 최근 4분기 합 날짜(같은 창·공시일 조건)에서 고른다 — 영업이익이 빈 분기 때문에 빠지지 않게(COP).
        rk = sorted(x for x in rev if x >= ws and x <= k[-1] and (asof is None or rev[x]["available"] <= asof))
        if len(rk) - 1 < 4:
            return None
        d1 = date.fromisoformat(rk[-1])
        far = [x for x in rk[:-1] if (d1 - date.fromisoformat(x)).days >= quarters / 4 * 365.25 - 45]
        start = far[-1] if far else rk[0]
        if len(rk) - 1 - rk.index(start) < 4:
            return None
        d0 = date.fromisoformat(start)
        yrs = (d1 - d0).days / 365.25
        if yrs <= 0:
            return None
        gspan[quarters] = [start, rk[-1]]   # 실제로 쓴 매출 구간 — 문장 라벨용(Codex 2026-10-18)
        return (rev[rk[-1]]["val"] / rev[start]["val"]) ** (1 / yrs) - 1

    import statistics as st
    gspan = {}
    g3, g5 = cagr(12), cagr(20)
    # 기저효과: 창 시작(2021-07)이 코로나 저점이라 5년 성장이 부푼 회사(NCLH 137%·CCL 119%)는
    # 5년이 3년보다 15%p 넘게 높고 30%를 넘으면 3년 성장으로 바꾼다(2026-09-25 사용자 결정).
    base_effect = g3 is not None and g5 is not None and g5 > 0.30 and g5 > g3 + 0.15
    return {
        "margin_now": margins[k[-1]],
        "margin_2y": st.median([margins[x] for x in k[-8:]]),
        "margin_5y": st.median(margins.values()),
        "growth_3y": g3, "growth_5y": g3 if base_effect else g5,
        "growth_5y_raw": g5, "growth_base_effect": base_effect,
        "quarters": len(k),
        "span": [k[0], k[-1]],   # 마진 이력 창의 첫·끝 결산일 — 문장의 기간 라벨(auto_card, 2026-10-18)
        # 성장률마다 실제로 쓴 매출 구간 — 기저효과면 growth_5y 자리에 3년 값을 쓰므로 그 구간(Codex dr 2026-10-18)
        "growth_3y_span": gspan.get(12), "growth_5y_span": gspan.get(12) if base_effect else gspan.get(20),
    }


SCENARIO_MARGIN_END = {"보수": "margin_5y", "기본": "margin_2y", "낙관": "margin_now"}


def margin_path_for(hist, scenario="기본", years=5):
    """`scenarios()`가 쓰는 마진 경로를 그대로 돌려준다.

    역방향 DCF를 특정 시나리오의 내재가치와 나란히 보여줄 때 쓴다. 여기에
    한 벌만 두는 이유는 두 곳에 같은 식을 적어두면 한쪽만 고쳐지기 때문이다.
    """
    m0 = hist["margin_now"]
    m_end = hist[SCENARIO_MARGIN_END[scenario]]
    return [m0 + (m_end - m0) * (i + 1) / years for i in range(years)]


def marginal_s2c(base):
    """최근 1년의 **한계** 매출/자본 — 현금흐름 기준(2026-09-24 사용자 결정).

        1년간 매출 증가 ÷ (설비투자 − 감가상각 + 운전자본 증가 + 인수)

    평균 비율(매출 ÷ 투하자본)에는 자본을 적게 쓰던 과거가 섞여 있다. 지금의 투자 파동
    (AI 데이터센터)의 효율을 따로 잰다(Fable 권고). 투하자본 증가(대차대조표)로 재면
    지분 평가이익과 태그 공백에 흔들렸다 — AMZN은 1년 전 공시에 Anthropic 전환사채
    태그가 없어 1년 전 투하자본이 약 $20B 부풀고 효율이 1.65로 나왔다(현금흐름 기준 1.38).
    매출 증가가 작으면(아래 2% 문턱) 정의하지 않는다(None → 평균 비율, 결과에 기록).

    2026-11-05 사용자 결정(Codex·Fable 검토 — 수정 채택):
      · 매출 증가가 1년 전 매출의 2% 미만이면 None(평균) — 작은 수끼리 나눈 비율은 잡음이다(QCOM 1.8% 성장에서 10, DAL 순투자 양수 쪽에서 0.5).
      · 매출이 2% 이상 늘었는데 순투자가 0 이하면 S2C_MAX — 순투자 +ε에서 상한, −ε에서 평균으로 뒤집히던 경계를 잇는다(FDS 순투자 −$123M에 평균 0.80).
      · 인수 대금이 음수면(CPAY −$2,088M — 매각 상계·부호 문제, 원문 미검증) 정의하지 않는다(neg_acquisitions → 평균, Codex 2차).
      · 사유를 base["_s2c_reason"]에 남긴다: measured · capped · nonpos_structural(설비 + 인수 ≤ 감가상각) · nonpos_nwc(운전자본 감소가 밀어냄) · low_growth · neg_acquisitions · missing.
    """
    t, asof = base.get("ticker"), base.get("asof")
    base["_s2c_reason"] = "missing"
    if not t:
        return None
    # 기준일이 없으면 실행일이 아니라 카드 일봉의 마지막 날(종가일)이다(Codex).
    if not asof:
        try:
            asof = bmh.load_daily(t)[-1][0]
        except Exception:
            asof = date.today().isoformat()
    # 비교 시점은 날짜 − 365일이 아니라 **같은 분기의 1년 전 분기가 공시된 날**이다. 날짜로
    # 빼면 공시일이 하루만 어긋나도(AMZN 2026-07-31 대 2025-08-01) 한 분기 전과 비교해
    # 5분기 매출 증가를 4분기 투자로 나누게 된다(트랙 마지막 점 $89.2 ≠ 카드 $87.6에서 발견).
    cik = feh.CIKS[t]
    _, rrows = bmh.pick_tag(cik, bmh.FLOW_TAGS["revenue"])
    rev_ttm = bmh.ttm_series(bmh.quarterly_flow(rrows, t)) if rrows else []
    seen = [e for e in rev_ttm if e["available"] <= asof]
    if not seen:
        return None
    end_now = date.fromisoformat(seen[-1]["end"])
    prior = [e for e in rev_ttm
             if abs((end_now - date.fromisoformat(e["end"])).days - 365) <= 10 and e["available"] <= asof]   # 그날까지 공시분만(Codex)
    if not prior:
        return None
    try:
        b1 = base_inputs(t, prior[-1]["available"])
    except Exception:
        return None
    if not b1.get("revenue") or base.get("capex") is None or base.get("dda") is None:
        return None
    # 매출 증가는 1년 전 **같은 분기의 TTM 값**으로 잰다. b1(그 값이 공시된 날의 입력)의 매출은 그날 최신 TTM이라, 재공시로 분기
    # 공시일이 한꺼번에 늦게 찍힌 회사(UBER)는 3분기 전 TTM이 됐다(Fable, B17).
    d_rev = base["revenue"] - prior[-1]["val"]
    # 운전자본이 한쪽 시점에만 있으면 변화분을 0으로 본다 — 예전에는 (nwc or 0)이라 변화분이 운전자본 전체가 됐다(B17).
    d_nwc = (base["nwc"] - b1["nwc"]) if (base.get("nwc") is not None and b1.get("nwc") is not None) else 0.0
    # 두 운전자본의 결산일이 1년(±20일) 간격이 아니면 변화분을 0으로 본다 — 재공시로 분기 매출 공시일이 한꺼번에 늦게 찍힌 회사
    # (UBER 2025 분기가 모두 2026-01-12)는 "1년 전" 기준일의 대차대조표가 3분기 전이 돼 운전자본 변화가 3분기치만 잡혔다(Fable).
    e0, e1 = base.get("nwc_end"), b1.get("nwc_end")
    if not (e0 and e1) or abs((date.fromisoformat(e0) - date.fromisoformat(e1)).days - 365) > 20:
        d_nwc = 0.0
    if (base.get("acquisitions") or 0) < 0:
        base["_s2c_reason"] = "neg_acquisitions"
        return None
    struct_inv = base["capex"] - base["dda"] + (base.get("acquisitions") or 0)
    net_inv = struct_inv + d_nwc
    if d_rev <= 0 or prior[-1]["val"] <= 0 or d_rev < S2C_MIN_GROWTH * prior[-1]["val"]:
        base["_s2c_reason"] = "low_growth"
        return None
    if net_inv <= 0:
        base["_s2c_reason"] = "nonpos_nwc" if struct_inv > 0 else "nonpos_structural"
        return S2C_MAX
    # 평균 비율과 같은 상한 — 순투자가 작은 해에 비율이 발산한다(Codex: NVDA 2025-05 시점 14.4).
    base["_s2c_reason"] = "capped" if d_rev / net_inv >= S2C_MAX else "measured"
    return min(d_rev / net_inv, S2C_MAX)


def s2c_path_for(base, scenario="기본", years=5):
    """시나리오별 연도별 매출/자본. 보수 = 최근·평균 중 나쁜 쪽 유지, 기본 = 최근 → 평균으로 5년 회복,
    낙관 = 평균(2026-09-24 사용자 결정). 최근 효율을 못 구하면 평균만 쓴다."""
    avg = run_dcf(base, [0.0] * years, 0.10, 0.025, 0.0, years=years)["s2c_path"][0]
    # 1년 전 입력을 다시 모으는 계산이라 무겁다. 격자(25칸 × 3 시나리오)가 매번 부르므로 base에 캐시한다.
    if "_s2c_marginal" not in base:
        base["_s2c_marginal"] = marginal_s2c(base)
        base["_s2c_marginal_reason"] = base.get("_s2c_reason")   # 캐시 값과 사유를 함께 둔다(Codex 2차)
    m = base["_s2c_marginal"]
    if m is None or scenario == "낙관":
        return [avg] * years, (m is None)
    if scenario == "보수":
        # 최근 효율이 평균보다 **좋으면**(NVDA 3.46 대 2.51) 그걸 보수에 쓰면 보수가 아니다.
        # 둘 중 나쁜 쪽(자본이 더 드는 쪽)을 쓴다.
        return [min(m, avg)] * years, False
    return [m + (avg - m) * (i + 1) / years for i in range(years)], False


# ③ 10년 2단계 경로(research/two_stage_prereg.md). 채택 전까지 기본값은 지금 모델("fade").
PATH_MODE = "fade"
REINVEST_LEAD = True   # 재투자 시점 규약(엔진 단위검정 ①, 2026-09-26 사용자 결정으로 적용)
TWO_STAGE = {"years": 10, "hold": 3, "cap": 0.20, "roic_fade": 0.0}


def scenarios(base, hist, wacc, terminal, years=5, path=None):
    """보수·기본·낙관 세 시나리오. 가정은 전부 회사 자기 이력에서 온다.

    성장과 마진을 함께 움직인다. 성장만 흔들면 마진 위험이 빠진 범위가 되고,
    NVDA에서는 그 차이가 주당 $224 대 $150이었다.

    path="two_stage": 10년 예측, 1~hold년 g0(상한 cap) 유지 후 10년차까지 영구성장으로 선형 수렴,
    마진·매출/자본은 5년 경로 뒤 유지, 잔존 ROIC는 할인율로 완전 수렴(roic_fade 0).
    """
    path = path or PATH_MODE
    two = path == "two_stage"
    n = TWO_STAGE["years"] if two else years

    def fade(g0):
        g0 = max(g0, terminal)
        if not two:
            return [g0 + (terminal - g0) * i / (years - 1) for i in range(years)]
        g0 = min(g0, TWO_STAGE["cap"])
        h = TWO_STAGE["hold"]
        # 1~h년 g0, h+1년부터 n년차에 정확히 영구성장률이 되도록 선형
        return [g0 if i < h else g0 + (terminal - g0) * (i - h + 1) / (n - h) for i in range(n)]

    def extend(xs):
        return list(xs) + [xs[-1]] * (n - len(xs))

    plans = [
        ("보수", (hist["growth_5y"] or terminal) / 2, "5년 CAGR의 절반 · 마진 5년 중앙값"),
        ("기본", hist["growth_5y"] or terminal, "5년 CAGR · 마진 최근 2년 중앙값"),
        ("낙관", hist["growth_3y"] or terminal, "3년 CAGR · 마진 현재 유지"),
    ]
    out = []
    for name, g0, desc in plans:
        m_path = extend(margin_path_for(hist, name, years))
        s_path, fell_back = s2c_path_for(base, name, years)
        s_path = extend(s_path)
        r = run_dcf(base, fade(g0), wacc, terminal, 0.0, years=n, margin_path=m_path, s2c=s_path,
                    roic_fade=TWO_STAGE["roic_fade"] if two else 0.5)
        # 실제로 쓴 매출/자본을 남긴다 — 최근 효율을 못 구해 평균으로 떨어지면 조용히 바뀌지 않게(Fable).
        out.append({"name": name, "desc": desc, "growth0": max(g0, terminal),
                    "margin_end": m_path[-1], "per_share": r["per_share"], "roic": r["roic"],
                    "tv_share": ((r["ev"] - r["pv_sum"]) / r["ev"]) if r["ev"] and r["ev"] > 0 else None,
                    "s2c_path": s_path, "s2c_fallback": fell_back, "s2c_reason": base.get("_s2c_marginal_reason", base.get("_s2c_reason")),
                    "nonop_per_share": ((base.get("nonop_assets") or 0) / base["shares"]) if base.get("shares") else 0.0})
    return out


def implied_growth(base, price, wacc, terminal, years=5, lo=-0.5, hi=2.0,
                   margin_path=None, s2c=None):
    """역방향 DCF — **현재가가 요구하는 매출 성장률**을 되찾는다.

    순방향 DCF는 내가 넣은 성장 경로를 계산기에 통과시켜 다시 나에게 보여준다.
    성장 경로가 답을 정한다면 결국 입력의 재진술이다. 반대로 돌리면 사람이
    실제로 판단할 수 있는 질문이 된다 — "이 회사가 5년간 연 X%씩 클 수 있나?"

    예측기간 내내 같은 성장률을 쓰고 이후 영구성장률로 넘어간다고 두고,
    주당 내재가치가 현재가와 같아지는 X를 이분법으로 찾는다.

    `margin_path`를 비우면 현재 마진을 그대로 유지한다. 그런데 이 값을 어떤
    시나리오의 내재가치와 나란히 보여줄 거라면 **그 시나리오의 마진 경로를
    같이 넘겨야 한다.** NVDA에서 마진 가정만 바꿔도 요구 성장률이 23.9%(현재
    마진 유지) / 25.3%(기본 시나리오) / 27.3%(보수 시나리오)로 갈린다. 서로
    다른 전제의 두 숫자를 한 화면에 붙이면 비교가 성립하지 않는다.
    """
    def value_at(g):
        return run_dcf(base, [g] * years, wacc, terminal, 0.0, years=years,
                       margin_path=margin_path, s2c=s2c)["per_share"]

    # 매출/자본 재투자에서는 가치가 성장률에 대해 단조 증가한다는 보장이 없다 — ROIC가
    # 할인율보다 낮으면 성장할수록 재투자가 가치를 깎는다(Codex 지적). 그래서 전 구간을
    # 1%p 간격으로 훑어 현재가를 처음 가로지르는 구간을 찾고, 그 안에서만 이분법을 쓴다.
    # 가로지르는 곳이 없으면 None(어떤 일정 성장률로도 현재가가 설명되지 않는다).
    steps = int(round((hi - lo) / 0.01))
    grid = [lo + (hi - lo) * i / steps for i in range(steps + 1)]
    vals = [value_at(g) for g in grid]
    for (g0, v0), (g1, v1) in zip(zip(grid, vals), zip(grid[1:], vals[1:])):
        if v0 == price:
            return g0
        if (v0 - price) * (v1 - price) < 0:
            a_, b_, fa = g0, g1, v0 - price
            for _ in range(50):
                mid = (a_ + b_) / 2
                fm = value_at(mid) - price
                if fa * fm <= 0:
                    b_ = mid
                else:
                    a_, fa = mid, fm
            return (a_ + b_) / 2
    return None


def implied_margin(base, price, wacc, terminal, growth, years=5, s2c=None, lo=-0.5, hi=1.0):
    """역방향 DCF (마진판) — 성장 경로를 고정하고 **현재가가 요구하는 영업이익률**을 찾는다.

    자본수익률이 할인율에 가까운 종목은 성장이 가치를 거의 만들지 못해 요구 성장률이
    발산한다(AMZN: ROIC 약 16% 대 할인율 10%, 요구 성장 53%, 보수 141%). 그런 가격은
    성장이 아니라 마진 확대에 대한 베팅이라 이 질문이 맞다(2026-09-24 사용자 결정).
    마진이 오르면 NOPAT과 한계 ROIC가 함께 오르므로 가치는 마진에 대해 단조 증가한다.
    """
    def value_at(m):
        return run_dcf(base, growth, wacc, terminal, 0.0, years=years,
                       margin_path=[m] * years, s2c=s2c)["per_share"]

    if value_at(lo) > price or value_at(hi) < price:
        return None
    for _ in range(60):
        mid = (lo + hi) / 2
        if value_at(mid) < price:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


# 요구 성장률이 최근 5년 실제 성장의 이 배수를 넘으면 "성장만으로는 설명 불가"로 보고
# 요구 마진을 대신 보인다(2026-09-24 사용자 결정).
REQ_GROWTH_MULTIPLE = 3.0


def past_growth(ticker, years=3):
    """실제 매출 성장률(연평균). 요구 성장률과 비교할 기준점이다."""
    cik = feh.CIKS[ticker]
    tag, rows = bmh.pick_tag(cik, bmh.FLOW_TAGS["revenue"])
    ttm = bmh.ttm_series(bmh.quarterly_flow(rows, ticker))
    if len(ttm) < years * 4 + 1:
        return None
    now, then = ttm[-1]["val"], ttm[-1 - years * 4]["val"]
    return (now / then) ** (1 / years) - 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ticker")
    ap.add_argument("--growth", default="45,30,22,16,12",
                    help="5년 매출성장률(%%), 쉼표 구분. 기본값은 예시일 뿐 근거가 아니다")
    ap.add_argument("--wacc", type=float, default=0.10)
    ap.add_argument("--terminal", type=float, default=0.025)
    ap.add_argument("--exit-multiple", type=float, default=25.0)
    ap.add_argument("--price", type=float, help="비교할 현재가 (생략하면 카드에서 읽는다)")
    ap.add_argument("--json", help="결과 저장 경로")
    args = ap.parse_args()

    t = args.ticker.upper()
    growth = [float(x) / 100 for x in args.growth.split(",")]
    base = base_inputs(t)
    hist = history(t)
    price_usd = args.price or bmh.load_daily(t)[-1][4]
    # 재무가 현지 통화(TSM 대만달러)면 계산은 현지 통화 가격으로, 주당 가치 표시는 달러로(v2/fx.py, Codex).
    import fx
    r_fx = fx.rate(t, bmh.load_daily(t)[-1][0])
    price = price_usd * r_fx

    print(f"{t} 기초 수치 (TTM)")
    print(f"  매출 {base['revenue']/1e9:.1f}B · 영업이익 {base['opinc']/1e9:.1f}B"
          f" · 투하자본 {invested_capital(base)/1e9:.1f}B · 주식수 {base['shares']/1e9:.2f}B")
    print(f"  현금+단기투자 {((base.get('cash') or 0)+(base.get('sti') or 0))/1e9:.1f}B"
          f" · 차입금+리스 {((base.get('debt') or 0)+(base.get('lease') or 0))/1e9:.1f}B"
          f" (그중 운용리스 {(base.get('op_lease') or 0)/1e9:.1f}B는 영업비용으로 보고 순부채에서 뺌 — B16)")

    r = run_dcf(base, growth, args.wacc, args.terminal, args.exit_multiple)
    print(f"\n가정: 성장 {args.growth}% · 할인율 {args.wacc:.1%} · 영구성장 {args.terminal:.1%}"
          f" · 출구배수 {args.exit_multiple}x · 실효세율 {r['tax_rate']:.1%}")
    print(f"      영업이익률 {r['margin0']:.1%} 유지 · 매출/자본 {r['s2c']:.2f}"
          f" (투하자본 {r['invested']/1e9:.0f}B) · 한계 ROIC {r['roic']:.1%}")
    print("\n연도별 무차입 잉여현금흐름 (B$)")
    for row in r["rows"]:
        print(f"  {row['year']}년차  매출 {row['revenue']/1e9:8.1f}  영업이익 {row['ebit']/1e9:7.1f}"
              f"  재투자 {row['reinvest']/1e9:6.1f}"
              f"  FCF {row['fcf']/1e9:7.1f}  현재가치 {row['pv']/1e9:7.1f}")
    print(f"\n  예측기간 현재가치 합 {r['pv_sum']/1e9:.0f}B")
    print(f"  기업가치 {r['ev']/1e9:.0f}B (영구성장 기준)"
          f" · 잔존 ROIC {r['roic_terminal']:.1%} → 재투자율 {r['reinvest_rate']:.1%}")
    print(f"  순부채 {r['net_debt']/1e9:.0f}B → 주주가치 {r['equity']/1e9:.0f}B")
    print(f"\n  주당 내재가치 ${r['per_share'] / r_fx:.2f}   현재가 ${price_usd:.2f}")
    margin = (r["per_share"] - price) / r["per_share"] * 100
    upside = (r["per_share"] - price) / price * 100
    print(f"  안전마진(내재가치 대비 할인율) {margin:+.1f}%"
          f" · 현재가 대비 수익률 {upside:+.1f}%  ({'저평가' if margin > 0 else '고평가'})")

    print("\n민감도 — 주당 내재가치 ($)")
    waccs = [args.wacc - 0.02, args.wacc - 0.01, args.wacc, args.wacc + 0.01, args.wacc + 0.02]
    terms = [args.terminal - 0.01, args.terminal - 0.005, args.terminal,
             args.terminal + 0.005, args.terminal + 0.01]
    print("   영구성장↓/할인율→ " + "".join(f"{w:>9.1%}" for w in waccs))
    for g in terms:
        cells = []
        for w in waccs:
            v = run_dcf(base, growth, w, g, args.exit_multiple)["per_share"] / r_fx
            cells.append(f"{v:9.0f}")
        print(f"   {g:>16.1%} " + "".join(cells))

    # 역방향 — 현재가가 요구하는 성장률
    #
    # 마진 가정마다 답이 달라지므로 시나리오별로 전부 찍는다. 카드에 한 숫자만
    # 실을 거라면 **옆에 나란히 놓일 내재가치와 같은 시나리오**의 값을 써야 한다.
    past3 = past_growth(t, 3)
    past5 = past_growth(t, 5)
    print("\n역방향 — 현재가가 요구하는 것")
    print(f"  {'가정':22s} {'요구 매출 성장률(5년)':>18s}")
    for name in ["낙관", "기본", "보수"]:
        mp = margin_path_for(hist, name)
        req = implied_growth(base, price, args.wacc, args.terminal, margin_path=mp,
                             s2c=s2c_path_for(base, name)[0])
        label = f"{name} (마진 {mp[-1]:.1%}로 수렴)"
        print(f"  {label:22s} " + (f"{req:>17.1%}" if req is not None else f"{'범위 밖':>18s}"))
    print(f"  ↑ ${price_usd:.2f} 기준 · 이후 영구 {args.terminal:.1%} · 할인율 {args.wacc:.1%}")
    if past3:
        print(f"  실제 최근 3년 연평균 매출 성장률 {past3:+.1%}"
              + (f" · 5년 {past5:+.1%}" if past5 else ""))
    print("  → 이 성장률이 달성 가능해 보이면 현재가는 정당하고, 무리해 보이면 비싸다")

    if args.json:
        json.dump({"ticker": t, "price": price_usd, "per_share": r["per_share"] / r_fx,
                   "margin_pct": margin, "assumptions": {
                       "growth": growth, "wacc": args.wacc, "terminal": args.terminal,
                       "exit_multiple": args.exit_multiple, "tax_rate": r["tax_rate"],
                       "model": "sales-to-capital (2026-09-24)", "margin": "operating (EBIT)",
                       "s2c": r["s2c"]}},
                  open(args.json, "w"), ensure_ascii=False, indent=1)
        print("\n저장:", args.json)


if __name__ == "__main__":
    main()
