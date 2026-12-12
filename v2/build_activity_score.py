#!/usr/bin/env python3
"""기본적 분석 탭의 활동성 칸 — 매출채권·재고에 현금이 묶이는 기간과 그 색.

무엇을 재나
-----------
    DSO = 365 × 평균 매출채권 ÷ TTM 매출
    DIO = 365 × 평균 재고     ÷ TTM 매출원가
    DPO = 365 × 평균 매입채무 ÷ TTM 매출원가   (매입액 대신 매출원가를 쓴 근사)
    O   = DSO + DIO                            (영업순환주기)
    CCC = O − DPO

평균 잔액은 TTM 창의 분기별 (기초+기말)/2를 다시 평균한다 —
(X[t-4] + 2X[t-3] + 2X[t-2] + 2X[t-1] + X[t]) / 8. 기초·기말 두 점만 쓰면 한 분기
말 급등에 크게 흔들린다. NVDA Q2 FY27은 매출채권이 $40.7B → $63.1B로 뛰어서
기말잔액 DSO 76.0일 / 두 점 평균 54.7일 / 다섯 점 평균 47.6일이었다.

재고는 원가로 장부에 잡히므로 DIO의 분모는 매출원가다. 매출로 나누면 마진이
오를 때 DIO가 기계적으로 눌린다(NVDA 매출총이익률 63.8% → 74.7%에서 약 30%).

색 — 자기 5년 이력 대비 위치
---------------------------
색은 **O로만** 정한다. DPO는 빼는데, 지급을 늦추면 CCC가 줄어 초록을 얻는
구멍이 생기기 때문이다. CCC는 보여주되 색을 붙이지 않는다.

    점수 = 100 × (직전 20분기 중 O가 지금보다 길었던 수 + 동률 × 0.5) ÷ 20

카드 공통 문턱 30/70을 쓴다(초록 70↑ · 노랑 30~70 · 빨강 30↓). 뜻은 "자기
과거보다 현금이 짧게/길게 묶여 있다"이지 "펀더멘털이 좋다/나쁘다"가 아니다.
재고가 는 게 양산 준비인지 적체인지는 색이 모른다.

점수 숫자는 카드에 싣지 않는다. 이웃 TTM 창은 네 분기 중 세 분기가 겹쳐 20개
값의 1차 자기상관이 0.87이고, 독립 관측은 2~4개 수준이다. 5점 단위 숫자는
가짜 정밀도라서 카드는 "이보다 길었던 적 n번 · 범위"로 적는다.

이 방법이 흔들리는지 (2026-09-23 Fable 검증)
    잔액 방식 4 × 분모 2 × 창 12/20/40분기 = 24개 변형에서 NVDA는 빨강 18 ·
    노랑 6 · 초록 0. 노랑 6개는 전부 매출 분모(부적절)였다.

한계
    - 사업이 그대로여도 5년 전 분기가 창에서 빠지면 색이 바뀐다. 인수로 재고가
      계단식으로 는 회사는 약 2년 빨강이다가 저절로 초록으로 흘러간다.
    - 5년 이력 자체가 비정상이면(코로나, 2021-22 공급망) 초록은 "부풀었던
      과거보다 낫다"에 불과하다.
    - 다른 종목으로 넓힐 때는 태그를 종목마다 점검한다. 금융채권을 가진
      회사(CAT·DE·F·GM)와 비거래 채권이 큰 회사(AAPL)는 DSO 뜻이 다르다.
      태그가 없으면 0으로 채우지 말고 N/A.

사용법
------
    python3 v2/build_activity_score.py NVDA            # SEC에서 받아 카드에 넣는다
    python3 v2/build_activity_score.py NVDA --dry-run
    python3 v2/build_activity_score.py NVDA --facts companyfacts.json
"""
import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CIKS = {"NVDA": "0001045810", "JCI": "0000833444", "ABNB": "0001559720", "APP": "0001751008", "OKTA": "0001660134", "OXY": "0000797468", "EW": "0001099800", "J": "0000052988", "MDT": "0001613103", "AAPL": "0000320193", "GOOGL": "0001652044", "MSFT": "0000789019", "AMZN": "0001018724", "TSM": "0001046179", "SPCX": "0001181412", "AVGO": "0001730168", "META": "0001326801", "TSLA": "0001318605", "MU": "0000723125", "LLY": "0000059478", "SKHY": "0002120882", "WMT": "0000104169", "AMD": "0000002488", "V": "0001403161", "JNJ": "0000200406", "ASML": "0000937966", "XOM": "0002115436", "INTC": "0000050863", "MA": "0001141391", "ABBV": "0001551152", "PLTR": "0001321655", "CVX": "0000093410", "COST": "0000909832", "LRCX": "0000707549", "KO": "0000021344", "CAT": "0000018230", "MRK": "0000310158", "AMAT": "0000006951", "UNH": "0000731766", "GE": "0000040545", "DELL": "0001571996", "MS": "0000895421", "PG": "0000080424", "NFLX": "0001065280", "HD": "0000354950", "GS": "0000886982", "PM": "0001413329", "PANW": "0001327567", "WFC": "0000072971", "ORCL": "0001341439", "BAC": "0000070858", "CSCO": "0000858877", "RTX": "0000101829", "SNDK": "0002023554", "GEV": "0001996810", "ANET": "0001596532", "TXN": "0000097476", "KLAC": "0000319201", "C": "0000831001", "IBM": "0000051143", "TMO": "0000097745", "AXP": "0000004962", "LIN": "0001707925", "CRWD": "0001535527", "VZ": "0000732712", "MRVL": "0001835632", "APH": "0000820313", "AMGN": "0000318154", "CRM": "0001108524", "TMUS": "0001283699", "QCOM": "0000804328", "STX": "0001137789", "PEP": "0000077476", "SCHW": "0000316709", "DIS": "0001744489", "DE": "0000315189", "ADI": "0000006281", "GILD": "0000882095", "BLK": "0002012383", "ETN": "0001551182", "ABT": "0000001800", "WDC": "0000106040", "T": "0000732717", "MCD": "0000063908", "WELL": "0000766704", "UNP": "0000100885", "PFE": "0000078003", "NEE": "0000753308", "COP": "0001163165", "DHR": "0000313616", "BA": "0000012927", "TJX": "0000109198", "BX": "0001393818", "GLW": "0000024741", "NOW": "0001373715", "ISRG": "0001035267", "UBER": "0001543151", "FTNT": "0001262039", "VRTX": "0000875320", "CB": "0000896159", "PLD": "0001045609", "BMY": "0000014272", "PH": "0000076334", "PGR": "0000080661", "BKNG": "0001075531", "NEM": "0001164727", "ACN": "0001467373", "COF": "0000927628", "MPC": "0001510295", "VLO": "0001035002", "MO": "0000764180", "PSX": "0001534701", "LMT": "0000936468", "MCK": "0000927653", "CVS": "0000064803", "ADP": "0000008670", "SYK": "0000310764", "LOW": "0000060667", "SBUX": "0000829224", "CME": "0001156375", "TT": "0001466258", "FCX": "0000831259", "NKE": "0000320187", "EQIX": "0001101239", "ADBE": "0000796343", "BNY": "0001390777", "PWR": "0001050915", "ELV": "0001156039", "USB": "0000036104", "ICE": "0001571949", "EMR": "0000032604", "CSX": "0000277948", "MRSH": "0000062709", "CEG": "0001868275", "INTU": "0000896878", "HWM": "0000004281", "WMB": "0000107263", "MRNA": "0001682852", "WM": "0000823768", "DDOG": "0001561550", "AMT": "0001053507", "SNPS": "0000883241", "MAR": "0001048286", "MMM": "0000066740", "EOG": "0000821189", "VRT": "0001674101", "TRV": "0000086312", "HLT": "0001585689", "HOOD": "0001783879", "REGN": "0000872589", "HPE": "0001645590", "MSI": "0000068505", "SHW": "0000089800", "ROST": "0000745732", "LITE": "0001633978", "CTAS": "0000723254", "CMI": "0000026172", "UPS": "0001090727", "CL": "0000021665", "ECL": "0000031462", "NOC": "0001133421", "ORLY": "0000898173", "ITW": "0000049826", "RCL": "0000884887", "DASH": "0001792789", "TGT": "0000027419", "APD": "0000002969", "AJG": "0000354190", "MNST": "0000865752", "GM": "0001467858", "BSX": "0000885725", "ALL": "0000899051", "COR": "0001140859", "AON": "0000315293", "TRGP": "0001389170", "TDG": "0001260221", "FAST": "0000815556", "MCO": "0001059556", "TEL": "0001385157", "OKE": "0001039684", "GWW": "0000277135", "NUE": "0000073309", "PCAR": "0000075362", "AME": "0001037868", "KEYS": "0001601046", "ADSK": "0000769397", "TER": "0000097210", "XEL": "0000072903", "A": "0001090872", "VEEV": "0001393052", "RSG": "0001060391", "CIEN": "0000936395", "WAB": "0000943452", "NDAQ": "0001120193", "DAL": "0000027904", "MSCI": "0001408198", "IDXX": "0000874716", "WDAY": "0001327811", "FIX": "0001035983", "P": "0001474432", "MCHP": "0000827054", "PAYX": "0000723531", "RMD": "0000943819", "PEG": "0000788784", "CRH": "0000849395", "DHI": "0000882184", "SO": "0000092122", "DUK": "0001326160", "ED": "0001047862", "BIIB": "0000875045", "CBOE": "0001374310", "NTAP": "0001002047", "TTWO": "0000946581", "BE": "0001664703", "ODFL": "0000878927", "MTD": "0001037646", "UAL": "0000100517", "AEE": "0001002910", "DG": "0000029534", "DXCM": "0001093557", "ATO": "0000731802", "OTIS": "0001781335", "WST": "0000105770", "EME": "0000105634", "DOV": "0000029905", "EXPD": "0000746515", "CASY": "0000726958", "IR": "0001699150", "CHD": "0000313927", "CDW": "0001402057", "XYL": "0001524472", "IEX": "0000832101", "EFX": "0000033185", "JBHT": "0000728535", "NDSN": "0000072331", "PNW": "0000764622", "ALLE": "0001579241", "LDOS": "0001336920", "BALL": "0000009389", "ZBRA": "0000877212", "CF": "0001324404", "AVY": "0000008818", "FICO": "0000814547", "ROL": "0000084839", "HII": "0001501585", "AOS": "0000091142", "MDLZ": "0001103982", "PPG": "0000079879", "GD": "0000040533", "CDNS": "0000813672", "STLD": "0001022671", "KMI": "0001506307", "DGX": "0001022079", "ETR": "0000065984", "EXC": "0001109357", "VMC": "0001396009", "AEP": "0000004904", "GRMN": "0001121788", "GEHC": "0001932393", "PYPL": "0001633917", "IQV": "0001478242", "CTSH": "0001058290", "HUBB": "0000048898", "LII": "0001069202", "MAS": "0000062996", "CNP": "0001130310", "TDY": "0001094285", "VRSN": "0001014473", "PODD": "0001145197", "NWSA": "0001564708", "DVA": "0000927066", "EBAY": "0001065088", "FFIV": "0001048695", "VRSK": "0001442145", "EVRG": "0001711269", "LNT": "0000352541", "PPL": "0000922224", "VLTO": "0001967680", "WEC": "0000783325", "LH": "0000920148", "CMG": "0001058090", "WSM": "0000719955", "EXPE": "0001324424", "DRI": "0000940944", "TPR": "0001116132", "LVS": "0001300514", "RL": "0001037038", "PHM": "0000822416", "ULTA": "0001403568", "CCL": "0000815097", "BBY": "0000764478", "TSCO": "0000916365", "GPC": "0000040987", "HAS": "0000046080", "LULU": "0001397187", "DECK": "0000910521", "DPZ": "0001286681", "NCLH": "0001513761", "APTV": "0001521332", "TROW": "0001113169", "BEN": "0000038777", "IVZ": "0000914208", "SYF": "0001601712", "RJF": "0000720005", "FDS": "0001013237", "FIS": "0001136893", "FISV": "0000798354", "CPAY": "0001175454", "BRO": "0000079282", "WTW": "0001140536", "EG": "0001095073", "WRB": "0000011544", "L": "0000060086", "CINF": "0000020286", "ACGL": "0000947484", "JKHY": "0000779152", "GPN": "0001123360", "AIZ": "0001267238", "WYNN": "0001174922", "PKG": "0000075677", "MLM": "0000916076", "MTB": "0000036270", "NSC": "0000702165", "PTC": "0000857005", "CHRW": "0001043277", "SYY": "0000096021", "KMB": "0000055785", "AWK": "0001410636", "AES": "0000874761", "SRE": "0001032208", "D": "0000715957", "UHS": "0000352915", "CHTR": "0001091667", "TECH": "0000842023", "FE": "0001031296", "EIX": "0000827052", "INCY": "0000879169", "BAX": "0000010456", "CARR": "0001783180", "COO": "0000711404", "BFB": "0000014693", "MOS": "0001285785", "HRL": "0000048465", "HSIC": "0001000228", "ALGN": "0001097149", "GNRC": "0001474735", "ALB": "0000915913", "IT": "0000749251", "MKC": "0000063754", "GEN": "0000849399", "CRL": "0001100682", "AMCR": "0001748790", "IP": "0000051434", "VTRS": "0001792044", "TRMB": "0000864749", "SJM": "0000091419", "GIS": "0000040704", "KHC": "0001637459", "NI": "0001111711", "BR": "0001383312", "ZBH": "0001136869", "LUV": "0000092380", "DLTR": "0000935703", "EL": "0001001250", "CNC": "0001071739", "AXON": "0001069183", "RVTY": "0000031791", "ROP": "0000882835", "FANG": "0001539838", "COHR": "0000820318", "ILMN": "0001110803", "ADM": "0000007084", "HPQ": "0000047217", "LYB": "0001489393", "TWLO": "0001447669", "JBL": "0000898293", "HCA": "0000860730", "SLB": "0000087347", "BG": "0001996862", "SWK": "0000093556", "DOW": "0001751788", "OMC": "0000029989", "LYV": "0001335258", "PCG": "0001004980", "F": "0000037996", "FOXA": "0001754301", "TSN": "0000100493", "ES": "0000072741", "O": "0000726728", "XYZ": "0001512673", "COIN": "0001679788", "DLR": "0001297996", "SPG": "0001063761", "KIM": "0000879101", "UDR": "0000074208", "REG": "0000910606", "MAA": "0000912595", "FRT": "0000034903", "INVH": "0001687229", "ARE": "0001035443", "BXP": "0001037540", "CPT": "0000906345", "DOC": "0000765880", "WY": "0000106535", "HST": "0001070750", "ESS": "0000920522", "EXR": "0001289490", "IRM": "0001020569", "SBAC": "0001034054", "VICI": "0001705696", "CSGP": "0001057352", "PNC": "0000713676", "RF": "0001281761", "CFG": "0000759944", "KEY": "0000091576", "TFC": "0000092230", "FITB": "0000035527", "HBAN": "0000049196", "BDX": "0000010795"}
import pathlib as _pl, sys as _sys   # SEC User-Agent는 scripts/sec_ua.py 한 곳에서 읽는다 — 메일 주소를 저장소에 적지 않는다(2026-12-09)
_sys.path.append(str(next(p for p in _pl.Path(__file__).resolve().parents if (p / "scripts" / "sec_ua.py").exists()) / "scripts"))
import sec_ua   # noqa: E402
UA = sec_ua.ua()

# 앞에 있는 태그가 우선한다. 같은 분기에 둘 다 있으면 뒤 태그는 버린다.
TAGS = {
    "revenue": ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "RevenueFromContractWithCustomerIncludingAssessedTax"],   # 마지막은 CRWD(2026-10-01) — 배수 엔진 목록과 같게
    "cogs": ["CostOfRevenue", "CostOfGoodsAndServicesSold"],
    "ar": ["AccountsReceivableNetCurrent"],
    "inventory": ["InventoryNet"],
    "ap": ["AccountsPayableCurrent", "AccountsPayableTradeCurrent"],   # META는 2021~2026-03을 뒤 태그로만 냈다(겹치는 2020-12·2025-12 값 같음)
}
# GWW: 매입채무를 AccountsPayableTradeCurrentAndNoncurrent로만 낸다(10-Q "Trade accounts payable" $1,280M, Codex r1 2026-10-23)
AP_TAG_BY_CIK = {"0000277135": ["AccountsPayableTradeCurrentAndNoncurrent"],
                 "0000882835": ["AccountsPayableCurrentAndNoncurrent"]}   # ROP: 매입채무 $176.3M(2026-09-30)를 이 태그로만 낸다 — 없으면 "분기 매입채무 미공시"로 나왔다(Codex r1 2026-11-13)
AR_TAG_BY_CIK = {"0000804328": ["AccountsAndOtherReceivablesNetCurrent"],   # QCOM — series() 주석
                 "0000077476": ["AccountsNotesAndLoansReceivableNetCurrent"]}   # PEP — 매출채권 단독 태그를 낸 적 없음(“매출채권·어음”), 2026-10-01
# 재고를 InventoryNet이 아닌 이름으로만 내는 회사(2026-10-02, Codex·Fable). BA는 "Inventories"(장기 프로그램 재고에서 고객 선수금·
# 진행 청구를 뺀 순액, 2026-06-30 $88,388M)를 InventoryNetOfAllowancesCustomerAdvancesAndProgressBillings로 낸다 — 없으면 재고 0으로 계산됐다.
# LMT: 2011~2025-12 "Inventories"를 같은 순액 태그로 내다가 2026년부터 InventoryNet으로만 낸다(겹치는 2024-03~2025-12 값 같음) —
# InventoryNet만 읽으면 행이 7개라 활동성이 "5년 비교 이력 부족"이었다(Fable 2026-10-14). 앞 태그 우선, 2026년은 뒤 태그로 잇는다.
INV_TAG_BY_CIK = {"0000012927": ["InventoryNetOfAllowancesCustomerAdvancesAndProgressBillings"],
                  # WM: "Parts and supplies"를 Supplies로 낸다(2026-06-30 $232M) — InventoryNet이 없어 재고 0으로 계산됐다(Codex 2026-10-21)
                  "0000823768": ["Supplies"],
                  "0000936468": ["InventoryNetOfAllowancesCustomerAdvancesAndProgressBillings", "InventoryNet"],
                  # NKE: "Inventories"를 InventoryFinishedGoodsNetOfReserves로만 낸다(InventoryNet은 2011년에 멈춤, 2026-10-17)
                  "0000320187": ["InventoryFinishedGoodsNetOfReserves"]}
# 매출원가를 표준 목록 밖 이름으로만 내는 회사 — NEM 판매원가(감가상각 제외, CostOfGoodsAndServiceExcludingDepreciation…).
# 재고는 회사 고유 태그라 cfg_nem의 company_tags로 InventoryNet에 싣는다(2026-10-02).
COGS_TAG_BY_CIK = {"0001164727": ["CostOfGoodsAndServiceExcludingDepreciationDepletionAndAmortization"],
                   # ITW: CostOfRevenue(Q2 2026 $2,033M)는 부문 주석의 변동원가 — 손익계산서 매출원가는 CostOfGoodsAndServicesSold($2,403M)(Codex 2026-10-22)
                   "0000049826": ["CostOfGoodsAndServicesSold"]}
# 재고를 여러 줄의 합으로 보는 회사 — NEM 재고 + 유동 광석 비축분(둘 다 회사 고유 태그를 company_tags로 실은 이름, 같은 날짜만 더한다).
INV_SUM_BY_CIK = {"0001164727": ["InventoryNet", "InventoryOreStockpilesCurrentNem"],
                  "0000831259": ["InventoryProductFcx", "InventoryRawMaterialsAndSuppliesNetOfReserves", "InventoryStockpilesCurrentFcx"]}   # FCX 재고 세 줄(2026-10-17)
HISTORY = 20            # 비교할 직전 분기 수 (5년)
GREEN, RED = 70, 30     # 카드 공통 문턱

BEGIN, END = "/* ACTIVITY:BEGIN */", "/* ACTIVITY:END */"


def load_facts(ticker, path=None):
    if path:
        return json.load(open(path))
    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{CIKS[ticker]}.json"
    raw = subprocess.run(["curl", "-s", "-A", UA, url], capture_output=True, check=True).stdout
    return json.loads(raw)


def _days(a, b):
    return (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days


def _by_filed(gaap, tag):
    """한 태그의 관측을 공시일 순으로. 같은 날짜의 값은 뒤(정정)가 이긴다.

    SEC는 이전 공시의 값을 다음 보고서에서 고쳐 싣는다. NVDA 2021-01-31
    매입채무는 $1.201B였다가 2022-03-18 공시에서 $1.149B로 정정됐다. 잔액은
    처음 값, 매출은 정정 값을 쓰면 한 비율 안에 두 세대가 섞인다.
    """
    return sorted(gaap.get(tag, {}).get("units", {}).get("USD", []), key=lambda u: u.get("filed", ""))


def quarterly_flow(gaap, tags):
    """분기 흐름값. 4분기는 연간 − 앞 세 분기로 만든다."""
    out = {}
    for tag in tags:
        seen = {}
        for u in _by_filed(gaap, tag):      # 정정 공시가 뒤에 와서 덮어쓴다
            if "start" in u:
                seen.setdefault(u["end"], {})[_days(u["start"], u["end"])] = u["val"]
        for end, by_len in seen.items():
            if end in out:
                continue
            q = [n for n in by_len if 80 <= n <= 100]
            if q:
                out[end] = by_len[q[0]]
        for end in sorted(seen):
            if end in out:
                continue
            fy = [n for n in seen[end] if 350 <= n <= 380]
            prev = [k for k in sorted(out) if k < end][-3:]
            # 앞 세 분기가 같은 회계연도 안이어야 한다 (1분기 말 → 4분기 말 273~280일)
            if fy and len(prev) == 3 and _days(prev[0], end) < 300:
                out[end] = seen[end][fy[0]] - sum(out[k] for k in prev)
    return out


def instant(gaap, tags):
    out = {}
    for tag in tags:
        mine = {}
        for u in _by_filed(gaap, tag):      # 태그 안에서는 가장 늦게 공시된 값
            if "start" not in u:
                mine[u["end"]] = u["val"]
        for end, val in mine.items():       # 태그 사이에서는 앞 태그가 우선
            out.setdefault(end, val)
    return out


def series(facts):
    gaap = facts["facts"]["us-gaap"]
    cogs_tags = COGS_TAG_BY_CIK.get(str(facts.get("cik", "")).zfill(10), TAGS["cogs"])
    rev, cogs = quarterly_flow(gaap, TAGS["revenue"]), quarterly_flow(gaap, cogs_tags)
    ar, inv, ap = (instant(gaap, TAGS[k]) for k in ("ar", "inventory", "ap"))
    # 매출채권을 10-K에서만 따로 내고 10-Q는 "매출채권 + 기타 채권" 합산 태그로만 내는 회사는 합산 태그를 **전 기간** 쓴다 —
    # 점수가 자기 이력 안의 순위라 일관된 기준이 중요하다(분기마다 섞으면 DSO가 1.5배씩 오르내린다). QCOM 2025-09-28
    # 매출채권 $2,855M 대 합산 $4,315M(2026-10-01, Claude 추천·사용자 위임).
    if str(facts.get("cik", "")).zfill(10) in AR_TAG_BY_CIK:
        ar = instant(gaap, AR_TAG_BY_CIK[str(facts["cik"]).zfill(10)])
    if str(facts.get("cik", "")).zfill(10) in AP_TAG_BY_CIK:
        ap = instant(gaap, AP_TAG_BY_CIK[str(facts["cik"]).zfill(10)])
    if str(facts.get("cik", "")).zfill(10) in INV_TAG_BY_CIK:
        inv = instant(gaap, INV_TAG_BY_CIK[str(facts["cik"]).zfill(10)])
    if str(facts.get("cik", "")).zfill(10) in INV_SUM_BY_CIK:
        parts = [instant(gaap, [t]) for t in INV_SUM_BY_CIK[str(facts["cik"]).zfill(10)]]
        inv = {e: sum(p[e] for p in parts) for e in parts[0] if all(e in p for p in parts)}
    # 매출채권 태그를 한 번도 안 낸 회사만 ReceivablesNetCurrent("Receivables, net")를 쓴다 — WMT(2026-09-27).
    # 분기 단위로 섞지 않는다: MU는 두 태그를 다 내고 값이 다르다(RN에 비매출채권 포함, Fable).
    if not ar:
        ar = instant(gaap, ["ReceivablesNetCurrent"])
    # 재고 태그를 한 번도 낸 적 없는 회사(META — 광고 사업)는 재고 0으로 본다(2026-09-25 사용자 결정).
    # 영업순환주기 = 매출채권 회수기간. 한때라도 재고를 낸 회사는 그대로 둔다(빈 분기를 0으로 채우면
    # GOOGL처럼 재고 공시가 끊긴 기간이 조용히 0이 된다).
    if not inv:
        inv = {e: 0.0 for e in rev}
    # 매입채무를 분기마다 따로 적지 않는 회사(ASML — 6-K 요약 재무상태표는 유동부채 한 줄뿐, 반기·연말 보고서에만 있다)는 DPO·현금전환주기를
    # 비워 둔다. 점수는 원래 DSO+DIO(영업순환주기)라 그대로 매긴다(2026-09-28).
    # 10-K에만 있고 10-Q에는 한 번도 없는 매입채무(ABBV — 분기는 "매입채무 + 미지급비용" 합산 태그뿐, 제약사는 미지급 리베이트가
    # 커서 합산으로 DPO를 재면 크게 부푼다)도 분기 매입채무가 없는 것으로 본다(2026-09-29).
    ap_q = any(u.get("form") == "10-Q" for tg in AP_TAG_BY_CIK.get(str(facts.get("cik", "")).zfill(10), TAGS["ap"]) for u in gaap.get(tg, {}).get("units", {}).get("USD", []))
    no_ap = not ap or not ap_q
    qs = [e for e in sorted(rev) if all(e in d for d in (cogs, ar, inv) + (() if no_ap else (ap,)))]

    def avg(x, i):
        k = qs[i - 4:i + 1]
        return (x[k[0]] + 2 * x[k[1]] + 2 * x[k[2]] + 2 * x[k[3]] + x[k[4]]) / 8

    rows = []
    for i in range(4, len(qs)):
        if _days(qs[i - 4], qs[i]) > 400:       # 분기가 비어 있으면 TTM이 아니다
            continue
        r = sum(rev[k] for k in qs[i - 3:i + 1])
        c = sum(cogs[k] for k in qs[i - 3:i + 1])
        dso, dio = 365 * avg(ar, i) / r, 365 * avg(inv, i) / c
        dpo = None if no_ap else 365 * avg(ap, i) / c
        rows.append({"end": qs[i], "dso": dso, "dio": dio, "dpo": dpo,
                     "op": dso + dio, "ccc": None if no_ap else dso + dio - dpo})
    return rows


def rank(values, cur):
    """직전 HISTORY개 중 지금보다 긴 수와 점수(짧을수록 높음)."""
    longer = sum(v > cur for v in values)
    ties = sum(v == cur for v in values)
    return longer, 100 * (longer + 0.5 * ties) / len(values)


def build(ticker, facts):
    rows = series(facts)
    if len(rows) < HISTORY + 1:
        return {"ticker": ticker, "status": "N/A", "reason": "5년 비교 이력 부족"}
    cur, prev, hist = rows[-1], rows[-2], rows[-HISTORY - 1:-1]
    # 최신 매출 분기보다 한참 뒤처진 값은 싣지 않는다. GOOGL은 재고를 2023-12~2025-09에
    # 따로 공시하지 않아 네 항목이 다 있는 마지막 분기가 2023-09였고, 3년 전 값이 그대로
    # 카드에 나왔다(2026-09-24).
    gaap = facts["facts"]["us-gaap"]
    latest_rev = max(quarterly_flow(gaap, TAGS["revenue"]))
    if _days(cur["end"], latest_rev) > 200:
        after = [e for e in quarterly_flow(gaap, TAGS["revenue"]) if e > cur["end"]]
        why = {"ar": "매출채권", "inventory": "재고", "ap": "매입채무", "cogs": "매출원가"}
        have = {k: instant(gaap, TAGS[k]) for k in ("ar", "inventory", "ap")}
        if not have["inventory"]:
            have["inventory"] = {e: 0.0 for e in quarterly_flow(gaap, TAGS["revenue"])}
        have["cogs"] = quarterly_flow(gaap, TAGS["cogs"])
        missing = [why[k] for k in ("ar", "inventory", "ap", "cogs") if any(e not in have[k] for e in after)]
        return {"ticker": ticker, "status": "stale", "asOf": cur["end"],
                "reason": f"{'·'.join(missing) or '일부 항목'} 공시가 끊긴 분기가 있어"
                          f" 최근 4분기를 계산할 수 없다(마지막 계산 가능 {cur['end']})"}
    longer, score = rank([h["op"] for h in hist], cur["op"])
    tone = "green" if score >= GREEN else ("red" if score <= RED else "yellow")
    r1 = lambda v: None if v is None else round(v, 1)
    return {
        "ticker": ticker, "status": "ok", "asOf": cur["end"], "prevAsOf": prev["end"],
        "now": {k: r1(cur[k]) for k in ("dso", "dio", "dpo", "op", "ccc")},
        "prev": {k: r1(prev[k]) for k in ("dso", "dio", "dpo", "op", "ccc")},
        "history": {"n": HISTORY, "from": hist[0]["end"], "to": hist[-1]["end"],
                    "min": r1(min(h["op"] for h in hist)), "max": r1(max(h["op"] for h in hist)),
                    "longer": longer,
                    "dsoLonger": rank([h["dso"] for h in hist], cur["dso"])[0],
                    "dioLonger": rank([h["dio"] for h in hist], cur["dio"])[0]},
        "score": score, "tone": tone,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ticker")
    ap.add_argument("--facts", help="SEC companyfacts JSON (생략하면 받아온다)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    t = args.ticker.upper()

    res = build(t, load_facts(t, args.facts))
    print(json.dumps(res, ensure_ascii=False, indent=1))
    if args.dry_run:
        return
    json.dump(res, open(os.path.join(HERE, f"{t}_activity.json"), "w"), ensure_ascii=False, indent=1)

    path = os.path.join(HERE, f"{t}_full_widget.html")
    html = open(path, encoding="utf-8").read()
    pat = re.compile(re.escape(BEGIN) + r".*?" + re.escape(END), re.S)
    if len(pat.findall(html)) != 1:
        sys.exit(f"{path}: ACTIVITY 마커가 정확히 한 쌍이 아니다")
    block = f"{BEGIN}\nconst {t}_ACTIVITY = {json.dumps(res, ensure_ascii=False)};\n{END}"
    open(path, "w", encoding="utf-8").write(pat.sub(lambda _: block, html))
    print("교체:", path)


if __name__ == "__main__":
    main()
