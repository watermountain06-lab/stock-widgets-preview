#!/usr/bin/env python3
"""Pull structured financials for a US ticker from SEC EDGAR (free, no API key).

SEC EDGAR requires a descriptive User-Agent identifying the requester
(https://www.sec.gov/os/webmaster-faq#developers) - set SEC_USER_AGENT env var
or edit DEFAULT_USER_AGENT below before running at scale.

Usage: python3 fetch_financials.py TICKER [--cik CIK] [--sp500 sp500.json]
Output: JSON with last 3 annual (10-K) periods + latest quarterly (10-Q) for
revenue, cost of revenue, operating income, net income, interest expense, EPS,
assets, current assets/liabilities, inventory, receivables, payables, total
liabilities, short/long-term debt, equity, cash, dividends - enough for the
수익성/성장성/안정성/활동성 ratio set (매출총이익률, ROA, ROE, 유동비율, 당좌비율,
부채비율, 차입금의존도, 이자보상배율, 매출채권/재고자산/매입채무 회전율 등).
"""
import argparse
import json
import os
import sys
import time
import urllib.request

import pathlib as _pl, sys as _sys   # SEC User-Agent는 scripts/sec_ua.py 한 곳에서 읽는다 — 메일 주소를 저장소에 적지 않는다(2026-12-09)
_sys.path.append(str(next(p for p in _pl.Path(__file__).resolve().parents if (p / "scripts" / "sec_ua.py").exists()) / "scripts"))
import sec_ua   # noqa: E402
DEFAULT_USER_AGENT = sec_ua.ua()

# Fallback tag lists: US GAAP tagging isn't fully standardized across filers,
# so try each concept name in order until one has data.
CONCEPTS = {
    "revenue": ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax",
                "SalesRevenueNet", "RevenueFromContractWithCustomerIncludingAssessedTax"],
    "costOfRevenue": ["CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfGoodsSold",
                       "CostOfServices"],
    "operatingIncome": ["OperatingIncomeLoss"],
    "pretaxIncome": ["IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
                      "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments"],
    "netIncome": ["NetIncomeLoss", "ProfitLoss"],
    "netIncomeAttributableToParent": ["NetIncomeLossAvailableToCommonStockholdersBasic", "NetIncomeLoss"],
    "interestExpense": ["InterestExpense", "InterestExpenseNonoperating",
                         "InterestExpenseDebt", "InterestExpenseOther"],
    "epsBasic": ["EarningsPerShareBasic", "EarningsPerShareBasicAndDiluted"],
    "epsDiluted": ["EarningsPerShareDiluted", "EarningsPerShareBasicAndDiluted"],
    "assets": ["Assets"],
    "currentAssets": ["AssetsCurrent"],
    "currentLiabilities": ["LiabilitiesCurrent"],
    "inventory": ["InventoryNet"],
    "accountsReceivable": ["AccountsReceivableNetCurrent", "ReceivablesNetCurrent",
                            "AccountsReceivableNet"],
    "accountsPayable": ["AccountsPayableCurrent", "AccountsPayableTradeCurrent",
                         "AccountsPayableCurrentAndNoncurrent"],
    "totalLiabilities": ["Liabilities"],
    "shortTermDebt": ["ShortTermBorrowings", "DebtCurrent", "LongTermDebtCurrent"],
    "longTermDebt": ["LongTermDebtNoncurrent", "LongTermDebt"],
    "equityAttributableToParent": ["StockholdersEquity",
                                    "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"],
    # 비지배지분 포함 총자본 — 총부채 태그(Liabilities)가 없는 회사의 부채비율 대체 계산(자산 − 총자본)에 쓴다(2026-11-07 사용자 결정, CHTR)
    "totalEquity": ["StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"],
    "cash": ["CashAndCashEquivalentsAtCarryingValue",
             "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"],
    "dividendPerShare": ["CommonStockDividendsPerShareDeclared", "CommonStockDividendsPerShareCashPaid"],
    "operatingCashFlow": ["NetCashProvidedByUsedInOperatingActivities",
                           "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"],
    "capex": ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets", "PaymentsToAcquireOtherPropertyPlantAndEquipment"],
    # dei:EntityCommonStockSharesOutstanding (net of treasury, cover-page "as of
    # filing date" fact) tried first - the us-gaap fallbacks are gross shares
    # issued/outstanding-including-treasury, which can overstate the share count
    # by 20-30%+ for buyback-heavy companies (confirmed on JNJ: 3.12B issued vs
    # 2.41B actually outstanding) and would understate BVPS/overstate PBR.
    "sharesOutstanding": ["EntityCommonStockSharesOutstanding", "CommonStockSharesOutstanding", "CommonStockSharesIssued"],
}

# 종목별로 후보 태그를 바꾸는 개념(CIK). LOW: 이자비용 후보 중 InterestExpenseOther는 순이자 표의 "Other" 한 줄(Q2 2026 $0)이라
# 이자보상배율이 "이자비용 0" 만점이 됐다 — 손익계산서 "Interest – net"(InterestIncomeExpenseNonoperatingNet, 음수로 실림, 소비처는 절댓값)을 쓴다
# (MO·PM 순이자 전례, 2026-10-16). 같은 태그를 쓰는 ANET은 공통 안건으로 남겼다.
CONCEPTS_BY_CIK = {"0001034054": {"interestExpense": ["InvestmentIncomeInvestmentExpense", "InterestExpense"], "totalEquity": ["StockholdersEquity"]},   # SBAC: 손익계산서 "Interest expense"(Q3 2026 $126.8M)가 이 태그로 나온다 — InterestExpense는 2013에 멈춤; 자본 = 주주 결손(−$4,834.8M, 합계 태그는 2013에 멈춤)(2026-11-22)
                   "0001070750": {"interestExpense": ["InterestExpenseNonoperating", "InterestExpense"], "longTermDebt": ["DebtAndCapitalLeaseObligations"]},   # HST: 이자비용이 2023부터 InterestExpenseNonoperating(Q3 2026 $59M) — InterestExpense는 2024-06에 멈춤; 장기 차입금 = 총차입금 $5,084M(기본 태그는 연말만, Codex r1)(2026-11-22)
                   "0000765880": {"capex": ["PaymentsForLeasingCostsCommissionsAndTenantImprovements"]},   # DOC: 설비투자 = 임대 비용·임차인 개선·반복(기본 태그 PaymentsToAcquireProductiveAssets는 2016 연간값, Codex r1 2026-11-22)
                   "0000906345": {"revenue": ["OperatingLeaseLeaseIncome"], "capex": ["PaymentsToDevelopRealEstateAssets"]},   # CPT: 매출 = 부동산 수익(계약 매출 태그는 관리 수수료 $4M뿐), 설비투자 = 개발·개량(비부동산 자산 태그 $6M가 잡혔다, Codex r1 2026-11-22)
                   "0001687229": {"interestExpense": ["InterestExpenseOperating", "InterestExpense"]},   # INVH: 이자비용이 2023부터 InterestExpenseOperating(Q3 2026 $92.0M) — InterestExpense는 2024-03에 멈춤(O와 같다, Codex r1 2026-11-21)
                   "0000910606": {"interestExpense": ["InterestIncomeExpenseNonoperatingNet"], "capex": ["PaymentsToDevelopRealEstateAssets"]},   # REG: 이자는 손익계산서 "Interest expense, net"(음수로 실림, 소비처 절댓값) — InterestExpense는 2023-09에 멈춤; 설비투자 = 개발·개량 지출(현금흐름표 한 줄)(2026-11-21)
                   "0000726728": {"interestExpense": ["InterestExpenseOperating", "InterestExpense"]},   # O: 이자비용이 2022-12부터 InterestExpenseOperating(Q3 2026 $333.6M) — InterestExpense는 2024-09에 멈춰 이자보상배율이 "미공시"로 나왔다(Codex·Fable r1 2026-11-19)
                   "0000779152": {"interestExpense": ["InterestExpenseOperating", "InterestExpense"]},   # JKHY: 이자비용이 2024년부터 InterestExpenseOperating(FY26 $5.4M) — InterestExpense는 2023-12에 멈춤(2026-11-05)
                   "0001140536": {"revenue": ["Revenues"]},   # WTW: 총매출(이자·기타 포함) — 계약 매출 태그와 섞이지 않게(2026-11-05)
                   "0000798354": {"revenue": ["Revenues"]},   # FISV: 위 LATEST_Q_BY_CIK와 짝(2026-11-05)
                   # RJF: 매출은 순매출(RevenuesNetOfInterestExpense) — Revenues는 이자수익을 더한 총수익. 이자비용은 순매출 안에서 빠지는 영업 비용(Q3 FY26 $434M, 예금 이자 포함)이라 비운다 — 기본은 InterestExpenseOther $13M만 잡아 이자보상배율 58배였다(Fable r1·Codex r2, 2026-11-04)
                   "0000720005": {"revenue": ["RevenuesNetOfInterestExpense"], "interestExpense": []},   # 이자비용은 예금 이자가 든 영업 비용이라 이자보상배율을 채점하지 않는다(Codex r2)
                   # RSG: 손익계산서 매출 RevenueFromContractWithCustomerExcludingAssessedTax — Revenues는 부문 간 상계 전 합계(2026-10-23)
                   "0001060391": {"revenue": ["RevenueFromContractWithCustomerExcludingAssessedTax"]},
                   # VEEV: 설비투자 PaymentsForSoftware("Long-term assets") — 기본 태그는 2020-04에 멈춤(2026-10-23)
                   "0001393052": {"capex": ["PaymentsForSoftware"]},
                   # XEL: 총매출 RegulatedAndUnregulatedOperatingRevenue — Revenues 태그는 2019-09에 멈춤(2026-10-23)
                   "0000072903": {"revenue": ["RegulatedAndUnregulatedOperatingRevenue"]},
                   # KEYS: InterestExpense가 FY2025(2025-10)에 멈춤 — InterestExpenseNonoperating(2026-10-23)
                   "0001601046": {"interestExpense": ["InterestExpenseNonoperating", "InterestExpense"]},
                   # AME: InterestExpense가 2024-03에 멈춤 — InterestExpenseNonoperating(2022년부터)(2026-10-23)
                   "0001037868": {"interestExpense": ["InterestExpenseNonoperating", "InterestExpense"]},
                   "0000060667": {"interestExpense": ["InterestIncomeExpenseNonoperatingNet"]},
                   # AJG: 설비투자 "Capital expenditures"(상반기 2026 $87M)는 PaymentsForCapitalImprovements(2026-10-22)
                   "0000849399": {"interestExpense": ["InterestAndDebtExpense"]},   # GEN: 이자비용은 InterestAndDebtExpense(Q2 FY27 $123M) — 기본 태그는 2018년에 멈춰 이자보상배율이 비었다(Codex r1, 2026-11-08)
                   "0000063754": {"inventory": ["InventoryGross"]},   # MKC: 10-Q 재고 합계(완제품 + 원재료·재공품 $1,446.1M)는 InventoryGross로만 — InventoryNet은 연간뿐이라 당좌비율이 유동비율과 같아졌다(Codex r1, 2026-11-08)
                   "0000749251": {"capex": ["PaymentsForCapitalImprovements"], "interestExpense": ["InterestExpenseNonoperating", "InterestExpense"]},   # IT: 설비투자 PaymentsForCapitalImprovements(2026-11-08)
                   "0000354190": {"capex": ["PaymentsForCapitalImprovements"]},
                   # TRGP: 손익계산서 "Interest expense, net"(InterestIncomeExpenseNonoperatingNet)만 분기로 낸다 — InterestExpense는 2014년에 멈춤(2026-10-22, WM 선례)
                   "0001389170": {"interestExpense": ["InterestIncomeExpenseNonoperatingNet"]},
                   "0001539838": {"capex": ["PaymentsToExploreAndDevelopOilAndGasProperties"], "interestExpense": ["InterestIncomeExpenseNonoperatingNet"]},   # FANG: 설비투자는 유정 개발 지출(Q3 2026 누계 $2,955M — 매장지 인수 제외), 이자는 순이자(Q3 −$55M; InterestExpense는 2025 연간에 멈춤)(2026-11-13)
                   # PKG: 이자 후보 중 InterestExpenseOther($9.3M)는 "Other expense, net" 표의 기타 영업비용 — 손익계산서 "Interest expense, net"(InterestIncomeExpenseNonoperatingNet, Q3 2026 $32.3M)을 쓴다(Codex, 2026-11-07, LOW·TRGP 선례)
                   "0000075677": {"interestExpense": ["InterestIncomeExpenseNonoperatingNet"]},
                   # SYY: InventoryNet·InterestExpense가 몇 년 전에 멈춰(재고 $2,047M·이자 $30.5M) 당좌비율·이자보상배율이 틀렸다 — 재고 InventoryFinishedGoodsNetOfReserves(Q1 FY27 $5,455M), 이자 손익계산서 InterestIncomeExpenseNonoperatingNet($261M)(Codex·Fable, 2026-11-07)
                   "0000096021": {"inventory": ["InventoryFinishedGoodsNetOfReserves", "InventoryNet"], "interestExpense": ["InterestIncomeExpenseNonoperatingNet"]},
                   # KMB: Q3 2026 순이익 1,793 중 1,395가 IFP 지분 매각 중단사업 — 순이익률 43%·순이익 +302%로 부풀었다. 계속사업 순이익(398)으로(Fable, 2026-11-07)
                   "0000055785": {"netIncome": ["IncomeLossFromContinuingOperations", "NetIncomeLoss"], "netIncomeAttributableToParent": ["IncomeLossFromContinuingOperations", "NetIncomeLoss"]},
                   # MCO: "Interest expense, net"(InterestIncomeExpenseNonoperatingNet)만 분기로 — InterestExpense 태그는 2024년 이후 없음(2026-10-23, Fable)
                   "0001059556": {"interestExpense": ["InterestIncomeExpenseNonoperatingNet"]},
                   # OKE: InterestExpense 태그가 2024-03에 멈춤 — 손익계산서 "Interest expense (net of capitalized interest)"(InterestExpenseNonoperating, 2022년부터)(2026-10-23, Codex·Fable r1)
                   "0001039684": {"interestExpense": ["InterestExpenseNonoperating"]},
                   # GWW: InterestExpense 태그가 2019-09에 멈춤 — 손익계산서 "Interest expense – net"(InterestIncomeExpenseNet, 음수로 실림)(2026-10-23)
                   "0000277135": {"interestExpense": ["InterestIncomeExpenseNet"],
                                  "accountsPayable": ["AccountsPayableTradeCurrentAndNoncurrent", "AccountsPayableCurrent"]},   # 매입채무 $1,280M(Codex r1)
                   # WM: 손익계산서 "Interest expense, net"(InterestIncomeExpenseNonoperatingNet, Q2 2026 −$233M)만 분기로 낸다 — InterestExpense는 2013년에 멈춤(2026-10-21)
                   "0000823768": {"interestExpense": ["InterestIncomeExpenseNonoperatingNet"], "inventory": ["Supplies"]},   # 재고 = "Parts and supplies"(Supplies)
                   "0001001250": {"totalEquity": ["StockholdersEquity"], "shortTermDebt": ["NotesAndLoansPayableCurrent"], "longTermDebt": ["LongTermDebtAndCapitalLeaseObligations"], "totalLiabilities": []},   # EL: 자본 $4,038M·1년 안 차입 $503M·장기 $6,748M — 기본 태그는 2012~2023에 멈춤. 총부채 태그는 2019에 멈춰 부채비율이 2019년 값(199%)이었다 — 비워서 자산 − 자본(15,925 = 6,255 + 9,670)으로(Codex r1, 2026-11-09)
                   "0001447669": {"capex": ["PaymentsToDevelopSoftware"]},   # TWLO: 설비투자의 큰 몫인 자본화 소프트웨어(Q3 2026 $14.6M, 장기 자산 구입 $5.0M은 따로 — 배수 엔진은 합산). 기본 태그는 2022-09에 멈춤(2026-11-14)
                   "0000820318": {"interestExpense": ["InterestExpenseOperating", "InterestExpense"]},
                   "0000029989": {"longTermDebt": ["NotesPayable"]},   # OMC: 채권 합계 $9,957.8M(1년 안 $568.3M 포함) + 단기차입 $60.5M(기본 ShortTermBorrowings) — 기본 장기 태그 없음(2026-11-18)
                   "0001751788": {"longTermDebt": ["LongTermDebtAndCapitalLeaseObligations"], "shortTermDebt": ["LongTermDebtAndCapitalLeaseObligationsCurrent"], "capex": ["PaymentsToAcquireMachineryAndEquipment"]},   # DOW: 장기 $16,778M·1년 안 $745M — 기본 태그는 2022~2024에 멈춤, 설비투자 태그는 2026년 2분기부터 새 이름(2026-11-18)
                   "0001489393": {"longTermDebt": ["LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities"]},   # LYB: 장기차입(1년 안 몫 포함) $12,084M + 단기차입(ShortTermBorrowings) $247M = $12,331M — 기본 LongTermDebt 태그는 2013에 멈춤. 1년 안 장기 몫은 이 태그에 들어 있어 shortTermDebt는 단기차입만(Codex r1, 2026-11-14)
                   "0001110803": {"totalEquity": ["StockholdersEquity"], "shortTermDebt": ["NotesPayableCurrent"], "longTermDebt": ["LongTermNotesPayable"]},   # ILMN: 자본 $3,145M·1년 안 차입 $0·장기 채권 $1,789M — 기본 태그는 2020~2024에 멈춤(2026-11-13)   # COHR: 이자비용은 손익계산서 비용 합계 안 InterestExpenseOperating(Q1 FY27 $46.3M) — InterestExpense는 2024-03에 멈춤(Codex r1, 2026-11-13)   # ROP: 자본은 StockholdersEquity(기본 첫 태그는 2016에 멈춤), 설비투자는 유형자산분(자본화 소프트웨어는 따로 — 배수 엔진은 합산)(2026-11-13)
                   "0000882835": {"totalEquity": ["StockholdersEquity"], "capex": ["PaymentsToAcquireOtherProductiveAssets"]},   # ROP: 자본은 StockholdersEquity(기본 첫 태그는 2016에 멈춤), 설비투자는 유형자산분(자본화 소프트웨어는 따로 — 배수 엔진은 합산)(2026-11-13)
                   "0000092380": {"inventory": ["AirlineRelatedInventory"]},   # LUV: 재고 = 항공기 부품·소모품($997M, Q3 2026 10-Q) — 없으면 당좌비율에서 빠짐(Codex r1, 2026-11-09)
                   "0000352915": {"inventory": ["Supplies"]},   # UHS: 재고 = 병원 소모품 "Supplies"($235.6M, Q3 2026 10-Q) — 없으면 당좌비율 = 유동비율(Codex r1, 2026-11-07)
                   "0001091667": {"interestExpense": ["InterestIncomeExpenseNonoperatingNet"]},   # CHTR: 손익계산서 "Interest expense, net"(Q3 2026 −$1,341M) — InterestExpense는 2015-03에 멈춤(2026-11-07)
                   "0000842023": {"netIncome": ["ProfitLoss", "NetIncomeLoss"], "shortTermDebt": ["ShortTermBorrowings"]},   # TECH: FY26 10-K 연간 순이익은 ProfitLoss로만, 단기차입금 $200M은 ShortTermBorrowings(LongTermDebtCurrent는 2022-06에 멈춤) — Codex r1, 2026-11-07
                   "0000879169": {"capex": ["PaymentsToAcquireOtherProductiveAssets", "PaymentsToAcquireProductiveAssets"]},   # INCY: 설비투자 태그가 2021-12부터 바뀜(2026-11-07)
                   "0000010456": {"capex": ["PaymentsToAcquireOtherProductiveAssets"], "interestExpense": ["InterestIncomeExpenseNonoperatingNet"], "netIncome": ["IncomeLossFromContinuingOperations", "NetIncomeLoss"]},   # BAX: 설비투자 2026년부터 새 태그(옛 태그를 잡지 않게 하나만), 이자비용은 순이자 InterestIncomeExpenseNonoperatingNet(Q3 2026 −$61M — InterestExpenseNonoperating은 이자수익 −$13M이라 안 됨, 총이자 $74M은 표준 태그 없음, SYY와 같은 방식), 순이익은 계속사업(Vantive 중단사업) — Codex r1, 2026-11-07
                   "0000048465": {"interestExpense": ["InterestExpenseNonoperating"], "accountsReceivable": ["AccountsAndOtherReceivablesNetCurrent"]},   # HRL: 이자비용 InterestExpenseNonoperating(9개월 $59.2M — InterestExpense는 2024-04에 멈춤), 매출채권은 재무상태표 "Accounts and Other Receivables, Net" $733.5M(AccountsReceivableNetCurrent는 2026-01에 멈춤)(2026-11-07)
                   "0000711404": {"interestExpense": ["InterestExpenseNonoperating"]},   # COO: 이자비용 InterestExpenseNonoperating(Q3 FY26 $21.5M) — InterestExpense는 2024-04에 멈춤(2026-11-07)
                   "0001783180": {"netIncome": ["NetIncomeLossFromContinuingOperationsAvailableToCommonShareholdersBasic", "NetIncomeLoss"], "epsDiluted": ["IncomeLossFromContinuingOperationsPerDilutedShare", "EarningsPerShareDiluted"]},   # CARR: 순이익·EPS는 계속사업(과거 매각 사업이 중단사업 — Q3 2025 총 0.50 대 계속 0.47, Codex r1, 2026-11-07)
                   # CME: 이자비용을 "Interest and other borrowing costs"(InterestAndDebtExpense, Q2 2026 $43.6M)로만 낸다(2026-10-16)
                   "0001156375": {"interestExpense": ["InterestAndDebtExpense"]},
                   # SO: 이자비용을 InterestAndDebtExpense(Q1 2026 $778M)로만 낸다 — CME와 같은 경우(Fable r1, 2026-10-24)
                   "0000092122": {"interestExpense": ["InterestAndDebtExpense"]},
                   # DUK: 총매출 RegulatedAndUnregulatedOperatingRevenue(Q1 2026 $9,178M — 고객 계약 매출 $8,995M은 대체 매출 빠짐), 이자비용 InterestExpenseNonoperating($968M — InterestExpense는 연간만)(Codex·Fable r1, 2026-10-24)
                   "0001326160": {"revenue": ["RegulatedAndUnregulatedOperatingRevenue"], "interestExpense": ["InterestExpenseNonoperating"]},
                   # AWK: 총매출 RegulatedAndUnregulatedOperatingRevenue(Q3 2026 $1,510M — 고객 계약 매출 $1,502M은 대체 매출 빠짐), 이자비용 InterestExpenseNonoperating($167M — InterestExpense는 2015-09에 멈춤), 재고 = 재료·소모품 InventoryRawMaterialsAndSupplies($110M — 없으면 당좌비율이 유동비율과 같아짐, Codex r1)(2026-11-07)
                   # SRE: 총매출 RegulatedAndUnregulatedOperatingRevenue(Q3 2026 $3,191M), 이자비용 InterestExpenseNonoperating($298M — InterestExpense는 2024-06에 멈춤),
                   # 설비투자 PaymentsToAcquireProductiveAssets(9개월 $7,327M — 기본 첫 태그는 2023-09에 멈춤)(2026-11-07)
                   "0001032208": {"revenue": ["RegulatedAndUnregulatedOperatingRevenue"], "interestExpense": ["InterestExpenseNonoperating", "InterestExpense"], "capex": ["PaymentsToAcquireProductiveAssets"]},
                   # D: 총매출 Revenues(Q3 2026 $5,617M — 고객 계약 매출 $5,592M은 기타 매출 빠짐), 이자비용 InterestAndDebtExpense($623M — SO와 같음), 설비투자 PaymentsForProceedsFromProductiveAssets(Q3 2026부터 company_tags)(2026-11-07)
                   "0000715957": {"revenue": ["Revenues"], "interestExpense": ["InterestAndDebtExpense"], "capex": ["PaymentsForProceedsFromProductiveAssets"]},
                   "0001410636": {"revenue": ["RegulatedAndUnregulatedOperatingRevenue"], "interestExpense": ["InterestExpenseNonoperating"], "inventory": ["InventoryRawMaterialsAndSupplies"]},
                   # ED: 총매출 Revenues(Q1 2026 $5,095M — 고객 계약 매출 태그 $5,231M은 대체 수익 조정 전)(2026-10-24)
                   "0001047862": {"revenue": ["Revenues"]},
                   # BE: 매출은 Revenues(전력 판매·리스 포함, 고객 계약 매출 태그보다 약간 크다, 2026-10-24)
                   "0001664703": {"revenue": ["Revenues"]},
                   # NTAP: 차원 없는 Revenues 태그에 하이브리드 클라우드 부문 매출만 실렸다(Q1 FY27 $1,819M, FY2026 $6,237M) — 연결 매출은 고객 계약 매출 태그($2,025M)(Codex r1, 2026-10-24)
                   "0001002047": {"revenue": ["RevenueFromContractWithCustomerExcludingAssessedTax"]},
                   # FCX: 손익계산서 "Interest expense, net"(InterestIncomeExpenseNet, Q2 2026 −$95M — 소비처는 절댓값)만 분기로 낸다(2026-10-17)
                   "0000831259": {"interestExpense": ["InterestIncomeExpenseNet"]},
                   # NKE: 재고를 InventoryFinishedGoodsNetOfReserves로만 낸다(InventoryNet은 2011년에 멈춤 — 당좌비율이 유동비율과 같게 나왔다, 2026-10-17)
                   "0000320187": {"inventory": ["InventoryFinishedGoodsNetOfReserves"]},
                   # EMR: 손익계산서 "Interest expense (net of interest income)"(InterestIncomeExpenseNonoperatingNet, Q3 FY26 −$85M — LOW와 같은 방식)만 낸다(2026-10-18)
                   "0000032604": {"interestExpense": ["InterestIncomeExpenseNonoperatingNet"]},
                   # HWM: 손익계산서 "Interest expense, net"(InterestIncomeExpenseNonoperatingNet, Q2 2026 −$51M)만 분기로 낸다 — 총이자 InterestAndDebtExpense는 10-K 연간뿐(2026-10-19)
                   "0000004281": {"interestExpense": ["InterestIncomeExpenseNonoperatingNet"]},
                   # ROST: 이자비용을 장기차입 이자(InterestExpenseLongTermDebt, Q2 FY26 $9.2M)와 기타(InterestExpenseOther, $0.35M)로 나눠 낸다 —
                   # 기본 후보에선 기타 한 줄만 잡혀 이자보상배율이 3,153배였다. 장기차입 이자를 쓴다(자본화 차감 전, 기타 $0.35M은 빠짐; Codex 2026-10-22)
                   "0000745732": {"interestExpense": ["InterestExpenseLongTermDebt"]},
                   # DLTR: 자본 StockholdersEquity($3,425M) — 비지배 포함 태그는 2019에 멈춤(2026-11-09)
                   # DLTR: 재고 RetailRelatedInventoryMerchandise($2,452.2M) — 없으면 당좌비율이 113%로 부풀었다. 순이익·EPS는 계속사업(2025-07 Family Dollar 매각 — 합계로 비교하면 전년에 중단사업 이익이 섞인다)(Codex r1, 2026-11-09)
                   "0000935703": {"totalEquity": ["StockholdersEquity"], "inventory": ["RetailRelatedInventoryMerchandise"],
                                  "netIncome": ["IncomeLossFromContinuingOperations"], "netIncomeAttributableToParent": ["IncomeLossFromContinuingOperations"],
                                  "epsDiluted": ["IncomeLossFromContinuingOperationsPerDilutedShare"], "epsBasic": ["IncomeLossFromContinuingOperationsPerBasicShare"]},
                   # BR: 세전이익을 IncomeLossAttributableToParent로 낸다(Q1 FY27 $109.7M) — 표준 세전 태그는 2020-03에 멈춤(2026-11-09)
                   "0001383312": {"pretaxIncome": ["IncomeLossAttributableToParent"]},
                   # KHC: 차입은 금융리스 포함 태그(1년 안 $918M·장기 $17,085M) — ShortTermBorrowings는 2024, LongTermDebt는 2015에 멈춤(Codex r1, 2026-11-08)
                   "0001637459": {"shortTermDebt": ["LongTermDebtAndCapitalLeaseObligationsCurrent"], "longTermDebt": ["LongTermDebtAndCapitalLeaseObligations"]},
                   # GIS: 이자는 순이자(InterestIncomeExpenseNonoperatingNet, Q1 FY27 −$142.2M — InterestExpense는 2026-02에 멈춤), 장기차입 LongTermDebtAndCapitalLeaseObligations(2026-11-08)
                   "0000040704": {"interestExpense": ["InterestIncomeExpenseNonoperatingNet"], "longTermDebt": ["LongTermDebtAndCapitalLeaseObligations"]},
                   # SJM: 이자비용은 순이자(InterestIncomeExpenseNonoperatingNet, Q1 FY27 −$82.3M) — InterestExpense는 2013에 멈춤(2026-11-08)
                   "0000091419": {"interestExpense": ["InterestIncomeExpenseNonoperatingNet"]},
                   # TRMB: 자본 StockholdersEquity — 비지배 포함 태그는 2022-09에 멈춤(2026-11-08)
                   "0000864749": {"totalEquity": ["StockholdersEquity"]},
                   # VTRS: 보통주 귀속 순이익은 NetIncomeLossAvailableToCommonStockholdersBasic(Q3 2026 −$325.3M) — NetIncomeLoss는 2020에 멈춤(2026-11-08)
                   "0001792044": {"netIncomeAttributableToParent": ["NetIncomeLossAvailableToCommonStockholdersBasic"]},
                   # IP: 자본 StockholdersEquity($13,146M — 비지배 포함 태그는 2025-03에 멈춤), 장기차입 LongTermDebtAndCapitalLeaseObligations($7,488M — LongTermDebtNoncurrent는 2025-12에 멈춤), 주당 배당 선언 기준(지급 태그는 2019에 멈춤)(2026-11-08)
                   "0000051434": {"totalEquity": ["StockholdersEquity"], "longTermDebt": ["LongTermDebtAndCapitalLeaseObligations"], "dividendPerShare": ["CommonStockDividendsPerShareDeclared"]},
                   # CRL: 세전이익은 IncomeLossIncludingPortionAttributableToNoncontrollingInterest(Q3 2026 $170.7M), 장기차입은 금융리스 포함 순액(LongTermDebtAndCapitalLeaseObligations $2,443M) — 기본 후보는 2019·2018년에 멈춘 값(Codex r1, 2026-11-08)
                   "0001100682": {"pretaxIncome": ["IncomeLossIncludingPortionAttributableToNoncontrollingInterest"], "longTermDebt": ["LongTermDebtAndCapitalLeaseObligations"]},
                   # ITW: 세전이익을 IncomeLossIncludingPortionAttributableToNoncontrollingInterest로 낸다(2026-10-22)
                   "0000049826": {"pretaxIncome": ["IncomeLossIncludingPortionAttributableToNoncontrollingInterest"], "costOfRevenue": ["CostOfGoodsAndServicesSold"]}}

# 최신 분기만 다른 태그에서 가져올 개념(CIK). 연간 이력이 있는 옛 태그가 순위에서 이겨, 분기만 새 태그로 옮긴 해에는
# 최신 분기가 멈춘 옛 태그 값이 됐다 — CMI: 2026년부터 매출을 RevenueFromContractWithCustomerExcludingAssessedTax, 이자비용을
# InterestExpenseNonoperating으로 내 Revenues·InterestExpense는 2025-09에 멈췄다(카드 재무 기준이 10-K로 잡혀 preflight가 멈춤, 2026-10-22).
# 연간 이력은 옛 태그 그대로 두고, 새 태그의 최신 분기가 더 새로울 때만 바꾼다.
LATEST_Q_BY_CIK = {"0000798354": {"revenue": ["RevenueFromContractWithCustomerExcludingAssessedTax"]},   # FISV: 연간은 Revenues(FY2025까지), 분기는 2026년부터 이 태그 — 연간 이력이 2021에서 끊겨 매출 CAGR 40.7%가 나왔다(Codex 2026-11-05)
                   "0000026172": {"revenue": ["RevenueFromContractWithCustomerExcludingAssessedTax"],
                                  "interestExpense": ["InterestExpenseNonoperating"]},
                   # ECL: 이자비용 총액이 2025-06부터 InterestExpenseNonoperating(Q2 2026 $95.0M) — InterestExpense는 2026-03에 멈춤(2026-10-22)
                   "0000031462": {"interestExpense": ["InterestExpenseNonoperating"]},
                   # NOC: 이자비용을 InterestAndDebtExpense(Q3 2026 $158M)로만 낸다 — 이자보상배율이 "태그 없음"으로 빠졌다(Codex 2026-10-22)
                   "0001133421": {"interestExpense": ["InterestAndDebtExpense"]}}

# Balance-sheet concepts are point-in-time ("instant": only an "end" date,
# no "start") rather than period durations like income-statement concepts.
INSTANT_CONCEPTS = {"assets", "currentAssets", "currentLiabilities", "inventory",
                     "accountsReceivable", "accountsPayable", "totalLiabilities",
                     "shortTermDebt", "longTermDebt",
                     "equityAttributableToParent", "totalEquity", "cash", "sharesOutstanding"}


def fetch_json(url, user_agent):
    req = urllib.request.Request(url, headers={"User-Agent": user_agent})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def load_cik(ticker, sp500_path):
    with open(sp500_path) as f:
        rows = json.load(f)
    for row in rows:
        if row["ticker"].upper() == ticker.upper():
            return row["cik"]
    return None


def _days(entry):
    from datetime import date
    s = date.fromisoformat(entry["start"])
    e = date.fromisoformat(entry["end"])
    return (e - s).days


def pick_annual_series(entries, n_years=3):
    """Dedupe by reporting period (start, end), not by SEC's 'fy' field.

    A single fiscal period (e.g. FY2023) is re-disclosed as a comparative
    column in every subsequent 10-K for ~2 more years, each time stamped
    with that later filing's 'fy'. Grouping by 'fy' therefore silently
    drops the actual current-year figure. Grouping by the real (start,end)
    period and keeping the latest-filed copy (in case of restatement) is
    the correct dedup key.
    """
    by_period = {}
    for e in entries:
        if e.get("form") != "10-K" or e.get("fp") != "FY":
            continue
        if "start" not in e or _days(e) < 300:  # exclude non-full-year/point-in-time facts
            continue
        key = (e["start"], e["end"])
        prev = by_period.get(key)
        if prev is None or e["filed"] > prev["filed"]:
            by_period[key] = e
    periods = sorted(by_period.keys(), key=lambda k: k[1], reverse=True)[:n_years]
    return [by_period[p] for p in sorted(periods, key=lambda k: k[1])]


def pick_annual_instants(entries, n_years=3):
    """Balance-sheet equivalent of pick_annual_series: dedupe by 'end' date
    only (no 'start'), restricted to fiscal-year-end snapshots reported in
    a 10-K, keeping the latest-filed copy of each date."""
    by_end = {}
    for e in entries:
        if e.get("form") != "10-K":
            continue
        end = e.get("end")
        if not end:
            continue
        prev = by_end.get(end)
        if prev is None or e["filed"] > prev["filed"]:
            by_end[end] = e
    ends = sorted(by_end.keys(), reverse=True)[:n_years]
    return [by_end[d] for d in sorted(ends)]


def pick_latest_quarter(entries):
    """Latest 10-Q entry by period end date.

    A single 10-Q often tags the same duration concept twice for the same
    'end' date: once as the single quarter (~90 days) and once as the
    year-to-date cumulative (~180/270 days) - e.g. Q2 net income vs H1 net
    income both ending the same day. Among ties on 'end', prefer the
    shortest duration so this returns the single-quarter figure, not YTD.
    """
    quarters = [e for e in entries if e.get("form") == "10-Q"]
    if not quarters:
        return None
    latest_end = max(e.get("end", "") for e in quarters)
    candidates = [e for e in quarters if e.get("end") == latest_end]
    if len(candidates) == 1 or "start" not in candidates[0]:
        return candidates[0]
    return min(candidates, key=_days)


def extract_concept(facts, tag_candidates, is_instant=False, n_years=3):
    """Try every fallback tag and keep the one with the most recent data.

    Filers change XBRL tags over time (e.g. Apple's income-statement revenue
    moved from 'Revenues' to 'RevenueFromContractWithCustomerExcludingAssessedTax'
    around ASC 606 adoption). The old tag still returns years-stale data, so
    picking the first candidate with *any* data silently returns outdated
    numbers instead of an error - must compare recency across candidates.

    A candidate can have quarterly data but an empty annual series (e.g. JNJ
    tags its 10-K balance sheet with 'StockholdersEquityIncludingPortion...'
    but only ever reports 'StockholdersEquity' inside 10-Q's) - ranking by
    latest_end alone would silently prefer that annual-less tag whenever its
    quarterly end happens to be newer, so a candidate with a non-empty annual
    series is always ranked above one without, before comparing recency.
    """
    best = None
    for tag in tag_candidates:
        node = facts.get(tag)
        if not node:
            continue
        for unit_entries in node["units"].values():
            annual = (pick_annual_instants(unit_entries, n_years=n_years) if is_instant
                      else pick_annual_series(unit_entries, n_years=n_years))
            quarterly = pick_latest_quarter(unit_entries)
            if not annual and not quarterly:
                continue
            end_dates = [a["end"] for a in annual]
            if quarterly:
                end_dates.append(quarterly["end"])
            latest_end = max(end_dates)
            rank = (bool(annual), latest_end)
            if best is None or rank > best[0]:
                best = (rank, {"tag": tag, "annual": annual, "latestQuarter": quarterly})
    if best is None:
        return {"tag": None, "annual": [], "latestQuarter": None}
    return best[1]


# 안건 E36(2026-10-26, research/e36_d61_design.md): 연간 이력이 있는 옛 태그가 순위에서 이겨 최신 분기가 멈춘 경우,
# 더 새 후보 태그의 3개월 값을 쓴다 — 같은 (start, end) 겹침이 2개 이상이고 0 아닌 값이 있고 모두 2% 안일 때만.
# 분기 점수에 쓰이는 손익 항목만(현금흐름·배당은 XBRL이 누계로 내는 관행이라 대상 아님). LATEST_Q_BY_CIK 지정 키는 건너뛴다.
REFINE_KEYS = {"revenue", "costOfRevenue", "operatingIncome", "pretaxIncome", "netIncome",
               "netIncomeAttributableToParent", "interestExpense", "epsBasic", "epsDiluted"}
PER_SHARE_KEYS = {"epsBasic", "epsDiluted"}


def _norm_by_period(entries):
    """(start, end)마다 filed가 가장 늦은 사실 하나(같으면 accn 사전순 마지막)."""
    by = {}
    for e in entries:
        if "start" not in e or e.get("val") is None:
            continue
        k = (e["start"], e["end"])
        if k not in by or (e.get("filed", ""), e.get("accn", "")) > (by[k].get("filed", ""), by[k].get("accn", "")):
            by[k] = e
    return by


def _latest_3m_10q(entries):
    qs = [e for e in entries if e.get("form") == "10-Q" and "start" in e and e.get("val") is not None and 80 <= _days(e) <= 100]
    return max(qs, key=lambda e: (e["end"], e.get("filed", ""))) if qs else None


def _latest_10q_end(entries):
    ends = [e["end"] for e in entries if e.get("form") == "10-Q" and "start" in e]
    return max(ends) if ends else None


def refine_latest_quarter(facts, tags, res, key):
    """res(extract_concept 결과)의 최신 분기를 더 새 후보 태그에서 가져올 수 있으면 바꾼다. 경고는 res["warnings"]에."""
    a_tag = res.get("tag")
    if not a_tag or a_tag not in facts:
        return res
    unit = "USD/shares" if key in PER_SHARE_KEYS else "USD"
    ua = facts[a_tag]["units"].get(unit, [])
    qa = _latest_3m_10q(ua)
    cands, warns = [], []
    for i, b_tag in enumerate(tags):
        if b_tag == a_tag or b_tag not in facts:
            continue
        ub = facts[b_tag]["units"].get(unit, [])
        qb, le = _latest_3m_10q(ub), _latest_10q_end(ub)
        if le and (not qb or le > qb["end"]) and (not qa or le > qa["end"]):
            warns.append(f"quarter_tag_ytd_only: {a_tag}→{b_tag}")   # 7항: 더 새 10-Q가 누계뿐
            continue
        if qb and (not qa or qb["end"] > qa["end"]):
            cands.append((qb["end"], -i, b_tag, ub, qb))
    na = _norm_by_period(ua)
    for _, _, b_tag, ub, qb in sorted(cands, reverse=True):
        nb = _norm_by_period(ub)
        common = set(na) & set(nb)
        ok = (len(common) >= 2
              and any(na[c]["val"] != 0 or nb[c]["val"] != 0 for c in common)
              and all(abs(na[c]["val"] - nb[c]["val"]) <= 0.02 * max(abs(na[c]["val"]), abs(nb[c]["val"])) for c in common))
        if ok:
            res["latestQuarter"] = qb
            res["latestQuarterTag"] = b_tag
            return res
        warns.append(f"quarter_tag_mismatch: {a_tag}→{b_tag} (겹침 {len(common)})")
    if warns:
        res["warnings"] = warns
    return res


def build_result(facts, cik, n_years=3):
    """facts(us-gaap + dei 표지)에서 개념별 결과를 만든다 — main()과 오프라인 비교(캐시)가 같이 쓴다."""
    result = {}
    for key, tags in CONCEPTS.items():
        tags = CONCEPTS_BY_CIK.get(str(cik).zfill(10), {}).get(key, tags)
        result[key] = extract_concept(facts, tags, is_instant=key in INSTANT_CONCEPTS, n_years=n_years)
        alt_tags = LATEST_Q_BY_CIK.get(str(cik).zfill(10), {}).get(key)
        if alt_tags:
            alt = extract_concept(facts, alt_tags, is_instant=key in INSTANT_CONCEPTS, n_years=n_years)
            q0, q1 = result[key].get("latestQuarter"), alt.get("latestQuarter")
            if q1 and (not q0 or q1["end"] > q0["end"]):
                result[key]["latestQuarter"] = q1
                result[key]["latestQuarterTag"] = alt.get("tag")
        elif key in REFINE_KEYS:
            refine_latest_quarter(facts, tags, result[key], key)
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ticker")
    ap.add_argument("--cik", help="10-digit CIK, skips sp500.json lookup")
    ap.add_argument("--sp500", default="sp500.json")
    ap.add_argument("--out", default=None)
    ap.add_argument("--years", type=int, default=3, help="annual periods to keep (default 3; use 5 for historical multiple averages)")
    args = ap.parse_args()

    user_agent = os.environ.get("SEC_USER_AGENT", DEFAULT_USER_AGENT)

    cik = args.cik
    if not cik:
        if not os.path.exists(args.sp500):
            print(f"error: {args.sp500} not found and no --cik given; "
                  f"run sp500_list.py first or pass --cik", file=sys.stderr)
            sys.exit(1)
        cik = load_cik(args.ticker, args.sp500)
        if not cik:
            print(f"error: {args.ticker} not found in {args.sp500}; pass --cik CIK "
                  f"(look it up at https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany)",
                  file=sys.stderr)
            sys.exit(1)

    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
    data = fetch_json(url, user_agent)
    usgaap = data["facts"].get("us-gaap", {})
    dei = data["facts"].get("dei", {})
    # sharesOutstanding's preferred tag lives in the separate "dei" taxonomy,
    # not "us-gaap" - merge it in under its own name so extract_concept's
    # normal fallback-tag loop can find it without a second code path.
    facts = dict(usgaap)
    if "EntityCommonStockSharesOutstanding" in dei:
        facts["EntityCommonStockSharesOutstanding"] = dei["EntityCommonStockSharesOutstanding"]

    result = {
        "ticker": args.ticker.upper(),
        "cik": cik,
        "entityName": data.get("entityName"),
    }
    result.update(build_result(facts, cik, n_years=args.years))

    out_path = args.out or f"{args.ticker.upper()}_financials.json"
    with open(out_path, "w") as f:
        json.dump(result, f, indent=2)
    print(f"Wrote {out_path}")

    # SEC fair-access guidance: keep to a reasonable request rate when looping
    # over many tickers (e.g. sleep 0.2-0.5s between calls).
    time.sleep(0.2)


if __name__ == "__main__":
    main()
