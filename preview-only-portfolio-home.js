// preview 전용 Portfolio 탭 — "한눈에" 하위 탭(2026-10-20, 시안 A2 사용자 선택). 라이브로 옮기지 않는다 — pipeline/site_ui/UI_DIFF.md 1절 portfolio.
//
// 내 자산(올린 보유 + 그 뒤 기록한 실제 매매), 실제 매매 기록 칸, 이번 달 할 일, 이번 달 운용(점검일 결정과 회차 진행),
// 전략 비교 도넛(전략마다 지금 들고 있는 종목·현금 비중, 가운데 수익률)을 그린다. 계산은 엔진 결과(replay)를 받아 쓰고,
// 저장은 preview-only-portfolio.js가 넘겨 준 handlers로 한다. 순수 함수(currentHoldings·monthView)는 node 시험이 부른다
// (pipeline/portfolio/test_strategy_view.mjs). 실제 매매 기록은 모의 전략 계산에는 넣지 않고, 전략 비교의 "내 실제 계좌" 줄만 쓴다(preview-only-portfolio-actual.js).
import { el, twoStep, msgLine, usd, pct, pp, shares, label, summarize } from './preview-only-portfolio-strategy.js?v=27';
import { renderManage } from './preview-only-portfolio-records.js?v=18';
import { ENGINE_VERSION, principleFor, tierWeights, PRINCIPLE_FROM, CASH_FROM, cashTarget, PRINCIPLE_SELL, PICK_FROM, PICK_FROM_ROUND, PICK_MAX, pickTop, _internal, depositTiming, twr as engineTwr, openUtcMs } from './preview-only-portfolio-engine.js?v=14';
import { effectiveDeposits, actualAccount } from './preview-only-portfolio-actual.js?v=18';
import { ledgerActive, ledgerDeposits, incomeList, kwState, tradesOf, acctOf, RH, KW, fxSeries, krwPerformance } from './preview-only-portfolio-accounts.js?v=7';
import { renderAccounts } from './preview-only-portfolio-acctview.js?v=9';
import { sectorGroups, catOf, TOPS, SUB_LABEL, EXTRA_LABEL } from './preview-only-portfolio-sectors.js?v=7';

// 미국 동부 날짜(YYYY-MM-DD). 매매 기록 칸의 기본값·미래 날짜 검사와 '이번 달' 판단에 쓴다.
export const etDate = (ms) => new Intl.DateTimeFormat('en-CA', { timeZone: 'America/New_York', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date(ms));
const shareTxt = (r, c) => { const n = c > 0 && r > 0 ? Math.floor((r / c) * 100 + 1e-9) / 100 : 0; return n > 0 ? `약 ${n.toLocaleString('en-US', { maximumFractionDigits: 2 })}주 · ` : c > 0 && r > 0 ? '0.01주 미만 · ' : ''; };   // 보여 주기만(계산은 돈으로)
const usd0 = (v) => (v == null ? '—' : '$' + Math.round(v).toLocaleString('en-US'));
const md = (d) => (d ? d.slice(5).replace('-', '/') : '');
const TIER_CLS = { '초저평가': 'pf-t-low', '저평가': 'pf-t-low', '적정~저평가': 'pf-t-low', '적정': 'pf-t-mid', '고평가~적정': 'pf-t-mid', '고평가': 'pf-t-high', '초고평가': 'pf-t-vhigh' };

// ---- 순수 함수 ----

// 올린 보유(holdings.rows, 기준일 asOf) + 기준일 뒤에 기록한 실제 매매 → 지금 보유
// rows: [{ticker, qty, avgPrice, currency}] — 티커가 빈 줄은 현금(수량 1 × avgPrice = 금액, 2026-10-19 vault 형식)
// trades: {id: {date, ticker, side, qty, price, recordedAt} | {cancels, recordedAt}}
// upTo(YYYY-MM-DD)를 주면 그날 뒤 날짜의 매매는 반영하지 않는다(future). 같은 날은 매수를 먼저, 그다음 기록 순서.
// 올린 보유에 현금 줄이 없으면 현금을 모르는 것으로 보고 매매로 현금을 바꾸지 않는다(hasCash=false).
// 보유보다 많이 판 기록은 가진 만큼만 반영하고 clipped(반영 못 한 주 수)를 남긴다.
export function currentHoldings(rows, asOf, trades, upTo) {
  const base = (asOf || '').slice(0, 10);
  const pos = new Map();
  let cash = 0, hasCash = false;
  for (const r of rows || []) {
    if (r.currency && String(r.currency).toUpperCase() !== 'USD') continue;
    const t = String(r.ticker || '').trim().toUpperCase();
    const q = Number(r.qty) || 0, a = Number(r.avgPrice) || 0;
    if (!t) { cash += q * a; hasCash = true; continue; }
    const p = pos.get(t) || { qty: 0, cost: 0, name: r.name || '' };
    p.qty += q; p.cost += q * a; pos.set(t, p);
  }
  const all = Object.entries(trades || {});
  const cancelled = new Set(all.filter(([, x]) => x.cancels).map(([, x]) => x.cancels));
  const list = all.filter(([id, x]) => !x.cancels && !cancelled.has(id))
    .map(([id, x]) => ({ id, ...x }))
    .sort((x, y) => (x.date !== y.date ? (x.date < y.date ? -1 : 1) : x.side !== y.side ? (x.side === 'buy' ? -1 : 1)
      : (x.recordedAt || '') < (y.recordedAt || '') ? -1 : 1));
  const applied = [], skipped = [], future = [], clipped = [];
  for (const x of list) {
    if (base && x.date <= base) { skipped.push(x); continue; }   // 기준일과 그 전 매매는 올린 보유에 이미 들어 있다
    if (upTo && x.date > upTo) { future.push(x); continue; }
    const p = pos.get(x.ticker) || { qty: 0, cost: 0, name: '' };
    if (x.side === 'buy') { p.qty += x.qty; p.cost += x.qty * x.price; if (hasCash) cash -= x.qty * x.price; }
    else {
      const q = Math.min(x.qty, p.qty), avg = p.qty ? p.cost / p.qty : 0;
      p.qty -= q; p.cost -= q * avg; if (hasCash) cash += q * x.price;
      if (x.qty - q > 1e-9) clipped.push({ id: x.id, ticker: x.ticker, short: x.qty - q });
    }
    pos.set(x.ticker, p);
    applied.push(x);
  }
  const holdings = [...pos.entries()].filter(([, p]) => p.qty > 1e-9)
    .map(([t, p]) => ({ ticker: t, name: p.name, qty: p.qty, avgPrice: p.qty ? p.cost / p.qty : null })).sort((a, b) => (a.ticker < b.ticker ? -1 : 1));
  return { holdings, cash: Math.round(cash * 100) / 100, hasCash, applied, skipped, future, clipped, base };
}

// 손실 한도(새 원칙 4, 2026-10-22 사용자 결정 — 예전 원칙 9 '알림만'에서 바뀜): 한 종목이 평균 단가보다 limit(20%) 넘게 떨어지면 매도 검토를 시작한다.
// 팔지·얼마나는 사용자가 판단한다 — 엔진 계산·자동 매도는 없다.
// holdings: currentHoldings().holdings, close(t): 최근 종가 또는 null. 평균 단가나 가격이 없는 종목은 건너뛴다. 하락이 큰 순.
export const LOSS_LIMIT = 0.2;
// 카드가 없어도 20% 하락 매도 검토를 보는 지수 ETF(원칙 1·6, 사용자 결정 2026-10-22). 카드 없는 개별 종목은 원칙 6으로 뺀다
export const INDEX_ETFS = ['SPY', 'IVV', 'VOO', 'SPLG', 'VTI', 'QQQ', 'QQQM', 'RSP', 'DIA', 'IWM'];
// 20% 하락 매도 검토 대상인가(원칙 4·6): 기록이 있고, 카드가 있으면 holdReason 통과, 카드가 없으면 지수 ETF일 때만
export function lossReviewable(ticker, rec, today) {
  if (!rec) return false;
  const card = rec.cards?.[ticker];
  return card ? !holdReason(card, rec, today) : INDEX_ETFS.includes(ticker) && holdReason(undefined, rec, today) !== 'recordStale';
}
const dropText = (d) => (d * 100).toFixed(1).replace('-', '−') + '%';
export function lossAlerts(holdings, close, limit = LOSS_LIMIT) {
  const out = [];
  for (const x of holdings || []) {
    const c = close(x.ticker);
    if (c == null || !(x.avgPrice > 0)) continue;
    const drop = c / x.avgPrice - 1;
    // "20% 넘게"(원칙 4) — 정확히 20%는 아님, 실수 오차로 경계를 넓히지 않게
    if (drop < -limit - 1e-9) out.push({ ticker: x.ticker, drop, avgPrice: x.avgPrice, close: c });
  }
  return out.sort((a, b) => a.drop - b.drop || (a.ticker < b.ticker ? -1 : 1));
}

// 매주 판정 매도(원칙 4, 2026-10-28 사용자 결정 — 11월 계획부터): 실제 보유(계좌별)를 마지막 완전한 기록의 판정으로 보고
// 고평가면 전부를 그달 남은 회차(다음 회차 포함)에 나눠, 초고평가면 남은 것 전부를 이번 회차에 판다. 고평가~적정 이하로 내려오면 줄이 사라진다(멈춤).
// 놓친 회차는 남은 보유를 남은 회차로 다시 나눈다. 같은 회차에 이미 판 것은 그 회차 몫에서 뺀다(dr — 기록 뒤 몫이 다시 커지지 않게).
// 수량 단위: 보유·판 것이 모두 정수 주면 정수로 올림, 아니면 소수 6자리 올림(dr r1 — 내림이면 적은 보유가 앞 회차에 0주가 된다), 몫이 남은 보유를
// 넘지 않게. 마지막 회차·초고평가는 지금 보유 전부(dr r1). 계좌가 다르면 따로 계산한다. 전략 비교에서 '그대로 두는 보유'(holdOnly)는 빼고(엔진과 같게, dr r1)
// holdings: [{ticker, qty, account}], rounds: 그달 회차 날짜(오름차순), lastSession: 판정을 본 기록 날짜(마지막 완전한 기록), trades: 실제 매매 지도
export function weeklySells({ holdings, rec, today, rounds, lastSession, trades, holdOnly = [] }) {
  if (!rec) return [];
  const nextDate = (rounds || []).find((d) => d > (lastSession || '')) || null;
  const real = Object.entries(trades || {});
  const cancelled = new Set(real.filter(([, x]) => x.cancels).map(([, x]) => x.cancels));
  const out = [];
  for (const h of holdings || []) {
    if (!(h.qty > 1e-9) || holdOnly.includes(h.ticker)) continue;
    const card = rec.cards?.[h.ticker];
    if (!card || holdReason(card, rec, today)) continue;
    if (!PRINCIPLE_SELL.includes(card.tier)) continue;   // 고평가부터 판다(원칙 4, 2026-11-03 되돌림 — 고평가~적정은 보유)
    const base = { ticker: h.ticker, account: h.account, tier: card.tier, round: nextDate };
    if (!nextDate) { out.push({ ...base, shares: null, remaining: 0 }); continue; }   // 이번 달 회차 끝 — 다음 점검일에 다시
    const soldSince = real.filter(([id, x]) => !x.cancels && !cancelled.has(id) && x.side === 'sell' && x.ticker === h.ticker
      && acctOf(x) === h.account && x.date >= nextDate && x.date <= today).reduce((a, [, x]) => a + x.qty, 0);
    const remaining = rounds.filter((d) => d >= nextDate).length;
    const start = h.qty + soldSince;
    const all = card.tier === '초고평가' || remaining <= 1;
    const isInt = (v) => Math.abs(v - Math.round(v)) < 1e-9;
    const whole = isInt(h.qty) && isInt(soldSince);
    const up = (v) => (whole ? Math.ceil(v - 1e-9) : Math.ceil(v * 1e6 - 1e-6) / 1e6);
    const left = all ? h.qty : Math.max(0, Math.min(h.qty, up(start / remaining) - soldSince));
    out.push({ ...base, shares: Math.round(left * 1e6) / 1e6, remaining, sold: soldSince, all });
  }
  return out.sort((a, b) => (a.ticker < b.ticker ? -1 : a.ticker > b.ticker ? 1 : a.account < b.account ? -1 : 1));
}
// 판정이 묵은 보유(원칙 6, 사용자 결정 2026-10-29): 카드는 있는데 판정이 없거나 가격·판정 날짜가 묵어 판정으로 사고팔 수 없는 보유.
// 알림 칸에 '확인 필요'로 보여 준다. 카드가 없는 종목은 넣지 않는다(사용자 결정). 기록 자체가 묵었으면(recordStale) 칸 위 경고 한 줄로 충분해 뺀다
export function staleHoldings({ holdings, rec, today, holdOnly = [] }) {
  if (!rec) return [];
  const out = [];
  for (const h of holdings || []) {
    if (!(h.qty > 1e-9) || holdOnly.includes(h.ticker) || !rec.cards?.[h.ticker]) continue;
    const why = holdReason(rec.cards[h.ticker], rec, today);
    if (why && why !== 'recordStale' && why !== 'noCard') out.push({ ticker: h.ticker, account: h.account, why });
  }
  return out.sort((a, b) => (a.ticker < b.ticker ? -1 : a.ticker > b.ticker ? 1 : a.account < b.account ? -1 : 1));
}
// 매도 안내에 쓸 회차: 마지막 완전한 기록 뒤 회차가 이번 달에 남았으면 이번 달, 아니면 다음 달 회차(10월에도 11/02부터 미리 보여 줌, 2026-10-29)
export function sellRounds(month, ref) {
  const nm = (m) => { const [y, mo] = m.split('-').map(Number); return mo === 12 ? `${y + 1}-01` : `${y}-${String(mo + 1).padStart(2, '0')}`; };
  const cur = monthRounds(month);
  return cur.some((d) => d > ref) ? cur : monthRounds(nm(month));
}
// 환전 기록의 몫 달(2026-11-03 고침 — 입금 칸과 같은 규칙): 반영일 달에 남은 회차가 있으면 그 달, 없으면 다음 달.
// 그 달 계획(planM)이 있으면 계획의 회차(밀린 회차 제외)로, 아직 없으면(점검 전·첫 달 시연) 원칙 2 회차 날짜로 본다.
// 예전에는 계획이 없으면 무조건 반영일 달 몫이라, 10/27 환전(10/29 반영)이 회차가 이미 끝난 10월 몫이 되어 11월 한도에서 빠졌다
// 계획이 지난달 것이면(이번 달 점검 결정 대기) 입금 칸처럼 그 달 몫 — 결정이 늦어져 원칙 2 회차 날짜가 다 지나도 결정 뒤 회차에서 쓴다(dr Fable)
// 현금 10% 목표(원칙 3·5, 2026-11-03): 목표 = 총자산의 10%(센트 반올림, 엔진 cashTarget과 같은 셈), 남은 한도 = max(0, 현금 − 목표 − 이번 달 판 돈 − 다음 달 몫 미리 넣은 돈)
// 현금·총자산을 모르거나 가격 없는 보유가 있으면(missing > 0) 목표를 몰라 한도를 막는다(dr — 엔진의 '평가액 모름 → 그달 안 삼'과 같게). laterOut = 아직 안 나간 출금 예정
export function cashLeft({ cash, total, soldNow = 0, laterIn = 0, laterOut = 0, missing = 0 }) {
  if (!Number.isFinite(cash) || !Number.isFinite(total) || missing > 0) return { target: null, left: 0, short: 0, unknown: true };
  const c = (v) => Math.round((v || 0) * 100);
  const target = cashTarget(c(total));
  const left = Math.max(0, c(cash) - target - c(soldNow) - c(laterIn) - Math.abs(c(laterOut)));   // 출금 예정은 부호와 상관없이 뺀다(dr)
  return { target: target / 100, left: left / 100, short: Math.max(0, target - c(cash)) / 100, unknown: false };
}
export function ledgerMonth(dEff, planM, planRounds) {
  const m = dEff.slice(0, 7);
  if (planM && planM < m) return m;
  const left = planM === m ? (planRounds || []).some((r) => !r.dropped && r.date >= dEff) : monthRounds(m).some((d) => d >= dEff);
  const [y, n] = m.split('-').map(Number);
  return left ? m : nextMonthOf(m) || (n === 12 ? `${y + 1}-01` : `${y}-${String(n + 1).padStart(2, '0')}`);   // 달력 끝이어도 다음 달(dr Codex)
}
// 그달 회차 날짜(원칙 2): 첫 거래일부터 매주 같은 요일, 휴장이면 다음 거래일, 4회
export function monthRounds(month) {
  const S = cal().sessions;
  const d0 = S.find((d) => d.slice(0, 7) === month);
  if (!d0) return [];
  const plus = (d, n) => new Date(Date.parse(d + 'T12:00:00Z') + n * 864e5).toISOString().slice(0, 10);
  return [0, 1, 2, 3].map((k) => S.find((d) => d >= plus(d0, 7 * k))).filter(Boolean);
}

// 다음 할 일 카드에 쓸 시나리오(숨은 원칙 시나리오, 없으면 B나 처음 만든 시나리오)와 그달 계획
// today(미국 동부 날짜)를 주면 '이번 달'은 그 달이다(없으면 lastSession의 달).
// 그 날짜가 든 주의 금요일(YYYY-MM-DD). 토·일이면 그날 그대로(회차 날짜는 늘 거래일이라 생기지 않음)
export function weekEnd(d) {
  const t = Date.parse(d + 'T12:00:00Z'), dow = new Date(t).getUTCDay();
  return dow >= 1 && dow <= 5 ? new Date(t + (5 - dow) * 864e5).toISOString().slice(0, 10) : d;
}
export function monthView(result, lastSession, today) {
  if (!result) return null;
  // 원칙 시나리오(attachActual이 떼어 둔 result.plan)가 있으면 그것, 없으면 예전처럼 B나 처음 만든 시나리오
  const pick = (result.plan && result.plan.started ? result.plan : null) || result.scenarios.find((s) => s.strategy === 'B' && s.started) || result.scenarios.find((s) => s.id !== 'A' && s.id !== 'REAL' && s.started);
  if (!pick) return null;
  const plan = pick.months[pick.months.length - 1] || null;
  if (!plan) return { scenario: pick, plan: null };
  const trades = pick.trades.filter((t) => t.date >= plan.decisionDate);
  const skips = pick.skips.filter((x) => x.date && x.date >= plan.decisionDate);
  const steps = [{ label: '결정', date: plan.decisionDate, state: 'done' }, ...plan.rounds.map((r, i) => {
    const sk = skips.some((x) => x.date === r.date && x.action !== 'carried'), tr = trades.some((t) => t.date === r.date);
    return { label: i + 1 + '회차', date: r.date,
      state: r.dropped ? 'dropped' : r.date > lastSession ? 'todo' : sk && tr ? 'partial' : sk ? 'skip'
        : skips.some((x) => x.date === r.date) ? 'carry' : 'done' };
  })];
  const spent = trades.filter((t) => t.side === 'buy').reduce((a, t) => a + t.amount, 0);
  // 회차 기간(사용자 결정 2026-11-17): 회차 날짜가 든 주의 금요일까지가 그 회차 — 그 주 안에만 사면 된다.
  // 예전에는 회차 날 장 마감 기록이 나오면 바로 지난 회차로 쳐서, 월요일에 못 사면 화요일에 벌써 '놓침'이 되었다
  const next = today
    ? plan.rounds.find((r) => !r.dropped && weekEnd(r.date) >= today) || null
    : plan.rounds.find((r) => !r.dropped && r.date > lastSession) || null;   // 오늘을 모를 때(시험)는 예전 기준
  // 마지막 결정이 지난달이면(이번 달 점검일 결정이 아직 없음) stale — 화면은 '지난달 계획 · 이번 달 결정 대기'로 보여 준다
  const nowMonth = (today || lastSession || '').slice(0, 7);
  const stale = !!nowMonth && plan.decisionDate.slice(0, 7) !== nowMonth;
  return { scenario: pick, plan, steps, spent, next, stale, alerts: (plan.fires || []).filter((f) => f.observed && !f.skip) };
}

// 실제 매매 입력 검사(기록·고치기 공통). 틀리면 사람이 읽을 문구, 맞으면 null.
export function checkTrade(x, today) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(x.date || '')) return '날짜를 고르세요.';
  if (x.date > today) return '미래 날짜는 기록할 수 없습니다(체결한 날, 미국 동부 기준).';
  if (!/^[A-Z][A-Z0-9.-]{0,9}$/.test(x.ticker || '')) return '티커를 넣으세요.';
  if (x.side !== 'buy' && x.side !== 'sell') return '매수·매도를 고르세요.';
  if (!(x.qty > 0) || Math.round(x.qty * 1e6) / 1e6 !== x.qty) return '수량은 0보다 크고 소수 6자리까지입니다.';
  if (!(x.price > 0)) return '체결가를 넣으세요.';
  if (x.qty > 1e7 || x.price > 1e7) return '수량·체결가는 1천만 이하만 기록합니다.';
  return null;
}

// 내 자산 현금에 더할 입금: 모든 묶음의 입금(키 '묶음:id', 끝낸 묶음 포함) 가운데 반영일이 기준일 뒤·오늘까지인 것.
// 입금 기록 하나 = 실제 입금 하나로 센다(반영일·금액만으로는 다시 적은 것인지 알 수 없다 — dr r3). 취소는 묶음 안에서만 찾는다.
export function depositsSince(all, base, today) {
  const byBundle = new Map();
  for (const [k, v] of Object.entries(all || {})) { const b = k.split(':')[0]; if (!byBundle.has(b)) byBundle.set(b, {}); byBundle.get(b)[k] = v; }
  const out = [];
  // 계좌 현금 칸은 기록한 날부터 더한다(2026-10-25 사용자 결정 "바로 더하기") — 전략 비교는 반영일 그대로
  // 올린 보유 기준일도 기록일로 비교한다 — 기준일까지 기록한 입금은 올린 현금에 이미 들어 있다고 본다(dr)
  for (const deps of byBundle.values()) for (const p of effectiveDeposits(deps)) { const d0 = p.rec || p.day; if (d0 > base && d0 <= today) out.push(p); }
  return out.sort((x, y) => (x.day < y.day ? -1 : 1));
}

// 원칙 3 매수 금액(2026-10-22 사용자 결정, dr r1 반영 — 예전 초안 '원칙 10'): 그달 넣은 돈(+지난달 판 돈)만 쓰고, 카드가 보여 준 구매 후보 중 내가 고른 종목에 나눠 산다.
// 나누는 방법은 균등·시총 비중(시가총액 비례)·판정 가중(등급 무게 — 엔진 tierWeights: 옛 판 4:3:2:1, 11월 계획부터 3:2:1) 가운데 고른다(기본값 없음).
// 놓친 회차(사용자 결정 10-22 Q2): 이번 회차 금액 = (그 종목 달 몫 − 이번 달 그 종목에 산 돈) ÷ 남은 회차 수(이번 회차 포함).
// 모든 종목의 남은 몫 합은 남은 돈(쓸 돈 − 이번 달 산 돈 전부)을 넘지 않게 비례로 줄인다. 계산은 끝까지 센트 정수(내림 — 남는 센트는 쓰지 않는다).
// budget·spent·bought 값은 달러. 고른 것 가운데 무게가 없는 종목(시총 없음·무게 밖 판정)이 있으면 그 방법은 null.
// 돌려주는 값(모두 방법별): by(달 몫)·rest(남은 몫)·round(이번 회차 금액, 남은 회차 0이면 null) {티커: 달러}, missed(지난 회차 계획보다 덜 산 종목), capped(남은 돈에 맞춰 줄임),
// skip {티커: {kind, amt}}·sched {티커: [이번 회차, 다음 회차, …] 달러} — 최소 주문(minOrder, 아래),
// why {티커: 'done'|'group'|'left'|null}(못 사는 까닭)·groups [{key, tickers, cap, bought, left}](groupOf를 줬을 때만, 아니면 null).
// 최소 주문(사용자 결정 2026-11-18, 키움, dr 3라운드 합의): 이번 회차에 아직 안 산 종목의 todo가 0보다 크고 minOrder 미만이면 이번엔 사지 않는다(todo 0).
// 돈은 rest에 남아 다음 회차 몫이 저절로 커지고, 그달 회차가 끝나면 잔금(carryIn)으로 다음 달 한도에 더해진다. kind 'month' = 남은 몫 rest 자체가 minOrder 미만
// (마지막 회차 skip은 늘 이것), 'next' = 그 밖. amt = 'next'면 이번 금액, 'month'면 rest. 이번 회차에 조금이라도 산 종목(0.0001주 내림 잔액 포함)은 그대로 둔다.
// sched: 회차별 계획 — [0] = 이번 회차 고정 몫(skip이면 0), 뒤는 이번 회차 뒤 남을 몫을 남은 회차로 나누며 minOrder 미만이면 0(뒤로 넘김). 엔진은 최소 주문이 없다(사용자: 비교 안 함).
export const MIN_ORDER = 10;
export const BUY_METHODS = [['equal', '균등'], ['cap', '시총 비중'], ['tier', '판정 가중']];
// 키움 1주 단위·균등 고정·적립(원칙 3 개정 2026-11-29, kiwoom-trader DESIGN E-1)은 이 달 계획부터. 수수료율은 주문 프로그램과 같은 값(실제 이상으로 잡는다)
export const KIWOOM_FROM = '2026-12';
export const KIWOOM_FEE = 0.0025;
// 적립은 이 달에 못 산 몫부터 넘긴다(2026-11-30 사용자 결정: 11월 몫도 12월로 넘긴다). 11월 몫은 그달 체크 종목 균등 기준으로 다시 계산한다
export const EARMARK_FROM = '2026-11';
// lt 'share' = 1주 값 미만, cand = 그달 한 푼도 안 산 종목의 남은 몫(다음 달에도 고르면 적립)
export const skipTxt = (s) => `${usd(s.amt)} · ${s.lt === 'share' ? '1주 값' : `$${MIN_ORDER}`} 미만, ${s.kind === 'next' ? '다음 회차로' : s.cand ? '적립 후보로' : '다음 달로'}`;
// 회차별 합(달러, 센트로 더함): sched[방법]과 더할 종목 → [이번 회차, 다음, …], sched가 없으면 null
export function roundTotals(sched, tickers) {
  if (!sched) return null;
  const n = Math.max(0, ...tickers.map((t) => sched[t]?.length || 0));
  return Array.from({ length: n }, (_, i) => tickers.reduce((a, t) => a + Math.round((sched[t]?.[i] || 0) * 100), 0) / 100);
}
// 무엇을 언제 사나(2026-12-04 사용자 승인 시안): 1주 단위 계획을 회차별 '살 종목'으로 모은다 — 보여 주는 용도만, 주문 금액 계산(todo)은 그대로다.
// tickers = 지금 살 수 있는 체크 종목, shares = buyPlan의 shares[방법] {t: [{n, amt}]}(회차별 주식 수와 그때 모인 돈), unit(t) = 1주 예상 비용(달러, 모르면 null).
// → rounds [[{t, n, cost, amt}], …](0 = 이번 회차에 더 살 것, 뒤는 예정), plan = 살 예정 합(달러). cost = n × 1주 비용이라 체결가에 따라 달라진다(그래서 '약')
export function buySchedule({ tickers = [], shares = {}, unit }) {
  const len = Math.max(1, ...tickers.map((t) => shares?.[t]?.length || 0));
  const rounds = Array.from({ length: len }, () => []);
  for (const t of tickers) {
    const uC = Math.round((unit(t) || 0) * 100);
    if (!(uC > 0)) continue;
    (shares?.[t] || []).forEach((x, i) => { if (x.n > 0) rounds[i].push({ t, n: x.n, cost: (x.n * uC) / 100, amt: x.amt }); });
  }
  return { rounds, plan: rounds.flat().reduce((a, x) => a + Math.round(x.cost * 100), 0) / 100 };
}
// 후보 줄 순서(사용자 요청 2026-10-25): 시가총액 큰 순, 시총을 모르는 종목은 맨 뒤 티커순 — 보여 주는 순서만, 계산과 무관
export const byCap = (list, caps = {}) => [...list].sort((a, b) => (caps[b] || 0) - (caps[a] || 0) || (a < b ? -1 : 1));
const toC = (v) => Math.max(0, Math.round((v || 0) * 100));
// a × b ÷ c 내림을 정확히(정수만, BigInt — 실수 비율로 하면 3/11 같은 무게에서 1센트가 빠진다, dr r2)
const mulDiv = (a, b, c) => Number((BigInt(a) * BigInt(b)) / BigInt(c));
// 키움 1주 단위(2026-11-29, kiwoom-trader DESIGN E-1): 종목별 최소 주문(달러) = max($10, 올림(종가 × 1.005 × (1 + 수수료율))). 정수 계산(종가 센트, 수수료율 0.0001 단위)
export function minOrderOf(close, fee = 0, floor = MIN_ORDER) {
  const pC = toC(close), fBp = Math.max(0, Math.ceil(fee * 10000 - 1e-9));   // 수수료율은 0.0001 단위로 올림(실제 이상)
  if (!(pC > 0)) return null;
  const num = BigInt(pC) * 1005n * BigInt(10000 + fBp), den = 10000000n;
  return Math.max(toC(floor), Number((num + den - 1n) / den)) / 100;
}
// 적립 후보 E(달러): 지난달 고른 종목 가운데 그달 한 푼도 안 샀고(두 계좌 합) picked에도 있는 종목 → 지난달 남은 몫(적립 포함). 화면은 picked에 지난달 체크 전체를 넘겨 한 번 적어 두고, 쓸 때 지금 체크로 거른다. prevRest·prevBought {티커: 달러}
export function earmarkOf({ prevPicked = [], prevRest = {}, prevBought = {}, picked = [] }) {
  const out = {};
  for (const t of picked) if (prevPicked.includes(t) && !(toC(prevBought[t]) > 0) && toC(prevRest[t]) > 0) out[t] = toC(prevRest[t]) / 100;
  return out;
}
// 적립 상한 E*(달러): 잔금(carry)과 그달 한도(budget) 안에서만. 합이 0이면 모두 0(나눗셈 없음), 넘으면 정수 비례 내림
export function earmarkCap(E = {}, carry = 0, budget = 0) {
  const ks = Object.keys(E), c = Object.fromEntries(ks.map((t) => [t, toC(E[t])])), sum = ks.reduce((a, t) => a + c[t], 0);
  if (!(sum > 0)) return Object.fromEntries(ks.map((t) => [t, 0]));
  const cap = Math.max(0, Math.min(toC(carry), toC(budget)));
  return Object.fromEntries(ks.map((t) => [t, (sum <= cap ? c[t] : mulDiv(c[t], cap, sum)) / 100]));
}
// 자동 주문 기록(trades.autoLog, kiwoom-trader DESIGN E-2 6) 가운데 그달(month 필드) 끝나지 않은 키. 모르는 상태도 끝나지 않은 것으로 본다
const NO_PRICE = 1e9;   // 가격 없는 종목의 최소 주문(달러) — 닿을 수 없는 값이라 buyPlan이 건너뛴다
export const AUTO_DONE = ['REJECTED', 'NOT_SENT', 'DONE', 'RECORDED'];
export const autoOpen = (autoLog, month) => Object.entries(autoLog || {}).filter(([, v]) => v && v.month === month && !AUTO_DONE.includes(v.state)).map(([k]) => k).sort();
// 주문 내보내기의 지문(inputDigest)용 정규화: 키 정렬, 빈칸 없음, 숫자는 백만분의 1 단위 정수(내림(x × 1e6 + 0.5)), undefined는 뺀다.
// 주문 프로그램(Python)이 Firestore에서 같은 자료를 읽어 같은 문자열을 만든다(공통 시험 벡터: test_strategy_view.mjs)
export function canon(v) {
  if (v === null || v === undefined) return 'null';
  if (typeof v === 'number') { if (!Number.isFinite(v)) throw new Error('지문에 넣을 수 없는 숫자'); return String(Math.floor(v * 1e6 + 0.5)); }
  if (typeof v === 'boolean') return String(v);
  if (typeof v === 'string') return JSON.stringify(v);
  if (Array.isArray(v)) return '[' + v.map(canon).join(',') + ']';
  return '{' + Object.keys(v).filter((k) => v[k] !== undefined).sort().map((k) => JSON.stringify(k) + ':' + canon(v[k])).join(',') + '}';
}
export async function sha256Hex(text) {
  const buf = await globalThis.crypto.subtle.digest('SHA-256', new TextEncoder().encode(text));
  return [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, '0')).join('');
}
// 이번 회차 주문 내보내기(DESIGN E-2 1). items [{ticker, order, todoC, roundC, restC, earmarkC, pC, minC, tier, tierDate, priceDate, buyable}] — 금액은 센트.
// source = 계획의 기초 자료(입금·매매 기록·체크·적립) — 지문만 싣는다. 내보낸 뒤 자료가 바뀌면 프로그램이 멈춘다
export async function orderExport({ now, month, round, rounds, fee, engineVersion, items, source }) {
  const settings = { fee, method: 'equal', sector: false, engineVersion };
  const rows = items.map(({ ticker, pC, tier, tierDate, priceDate }) => ({ ticker, pC, tier, tierDate, priceDate }));
  const strip = (m) => Object.fromEntries(Object.entries(m || {}).map(([k, x]) => { const { recordedAt, ...r } = x || {}; return [k, r]; }));
  const src = { v: 1, month, deposits: source.deposits || {}, ledger: strip(source.ledger), entries: strip(source.entries), picks: source.picks || [], earmark: source.earmark || {}, settings, rows };
  return { kind: 'kiwoom-orders', v: 1, createdAt: new Date(now).toISOString(), etDate: etDate(now), month, round, rounds, ...settings, items, inputDigest: await sha256Hex(canon(src)) };
}
// 승인 문서(kiwoom-trader DESIGN '승인 문서'): 새 기준 회차의 이번 주 주문을 Firestore trades.approval 한 칸에 적는다(마지막 승인만 남는다).
// 주문 프로그램(kt/approval.py)이 이 값을 읽어 검사하고, 아래 지문 대상을 Firestore와 사이트 파일에서 따로 만들어 같은 지문이 나오는지 본다.
// items [{ticker, kind:'stock'|'spy', order, todoC, roundC, restC, pC, minC, tier, tierDate, priceDate, buyable, newState:{kind,state}}] — 금액은 센트. SPY 줄은 tier·tierDate가 null이고 newState가 없다.
// excluded = 이번 주만 건너뛰는 종목(금액은 그대로 적고 프로그램이 보내지 않는다). record = 회차 기록(roundRecord), price = 가격을 읽은 마지막 완전한 기록, revised = 회차의 새 기준 날짜 파일(roundRevised).
// source = 계산의 기초 자료(입금·매매 기록·체크·푼 체크·적립). 없는 값은 undefined가 아니라 null로 넣는다(Firestore에 그대로 적히고, 지문에서도 null로 센다)
export const APPROVAL_RULE = 'pool-1';
export async function approvalDoc({ now, month, round, rounds, roundDate, fee, engineVersion, items, excluded = [], record, price, revised, source }) {
  const createdAt = new Date(now).toISOString(), et = etDate(now), ex = [...excluded].sort();
  const strip = (m) => Object.fromEntries(Object.entries(m || {}).map(([k, x]) => { const { recordedAt, ...r } = x || {}; return [k, r]; }));
  const head = (r) => ({ session: r?.session ?? null, generatedAt: r?.generatedAt ?? null });
  const rows = items.map(({ ticker, kind, order, todoC, roundC, restC, pC, tier, tierDate, priceDate, buyable }) => ({ ticker, kind, order, todoC, roundC, restC, pC, tier, tierDate, priceDate, buyable }));
  const states = Object.fromEntries(items.filter((x) => x.kind === 'stock').map((x) => { const st = newState(revised, x.ticker); return [x.ticker, { kind: st?.kind ?? null, state: st?.state ?? null }]; }));
  const src = { v: 2, kind: 'kiwoom-approval', rule: APPROVAL_RULE, month, round, rounds, roundDate, etDate: et, createdAt,
    deposits: source.deposits || {}, ledger: strip(source.ledger), entries: strip(source.entries), picks: source.picks || [], unpicks: source.unpicks || [], earmark: source.earmark || {},
    settings: { fee, engineVersion }, record: head(record), price: head(price), revised: { ...head(revised), states }, rows, excluded: ex };
  return { kind: 'kiwoom-approval', v: 1, rule: APPROVAL_RULE, createdAt, etDate: et, month, round, rounds, roundDate, fee, engineVersion,
    record: head(record), price: head(price), revised: head(revised), items, excluded: ex, inputDigest: await sha256Hex(canon(src)) };
}
// 승인 문서의 종목 줄(화면의 '이번 회차에 살 종목'·SPY 줄과 같은 기준, 금액은 센트). picked = 이번 회차 구매 후보 가운데 체크를 풀지 않은 종목(원칙 3 순서),
// buy = 화면이 이번 회차에 살 종목으로 보이는 것(통과 · 이번 회차에 아직 안 삼 · 1주 값이 모임), bp = poolPlan 결과. SPY 줄은 늘 맨 뒤에 넣는다.
// 금액이 있는 줄은 buy의 종목과 살 차례인 SPY뿐이다 — 나머지는 0으로 적어 프로그램이 보내지 않는다. 없는 값은 null(undefined는 Firestore에 적히지 않는다)
export function approvalItems({ picked, buy, bp, close, minPx, canBuy, tierOf, stateOf, tierDate, priceDate }) {
  const C = (v) => Math.round((v || 0) * 100) + 0, cN = (v) => (v == null ? null : C(v));   // + 0: −0을 0으로(Firestore가 −0을 실수로 적는다)
  const pxC = (v) => (typeof v === 'number' && Number.isFinite(v) && C(v) > 0 ? C(v) : null);   // 0·음수·숫자 아님은 가격 없음(프로그램은 pC ≤ 0인 줄이 하나라도 있으면 승인 전체를 받지 않는다)
  const stocks = [...new Set(picked)].filter((t) => t !== SPY_TICKER);
  const rows = stocks.map((t, i) => {
    const st = stateOf(t);
    return { ticker: t, kind: 'stock', order: i + 1, todoC: buy.includes(t) ? C(bp.todo.equal?.[t]) : 0, roundC: C(bp.round.equal?.[t]), restC: C(bp.rest.equal?.[t]),
      pC: pxC(close(t)), minC: pxC(close(t)) == null ? null : cN(minPx(t)), tier: tierOf(t) ?? null, tierDate: tierDate ?? null, priceDate: priceDate ?? null, buyable: !!canBuy(t), newState: { kind: st?.kind ?? null, state: st?.state ?? null } };
  });
  const sp = bp.spy, pc = pxC(close(SPY_TICKER)) == null ? null : close(SPY_TICKER);
  rows.push({ ticker: SPY_TICKER, kind: 'spy', order: stocks.length + 1, todoC: pc == null ? 0 : C(sp.todo), roundC: C(sp.start), restC: C(sp.pile) + C(sp.left),
    pC: pxC(pc), minC: pc == null || !(sp.min > 0) ? null : C(sp.min), tier: null, tierDate: null, priceDate: priceDate ?? null, buyable: pc != null });
  return rows;
}
// 승인 문서를 적기 전에 주문 프로그램의 검사(kt/approval.py load)를 같은 기준으로 미리 본다 — 한 줄이라도 걸리면 프로그램이 승인 전체를 받지 않으므로,
// 집에서 실행할 때가 아니라 승인하는 순간에 알린다. 걸리면 사유, 괜찮으면 null. 프로그램의 검사를 대신하지 않는다(프로그램은 늘 다시 본다)
export const APPROVAL_BUYABLE = ['초저평가', '저평가', '적정~저평가'];
export function approvalCheck(doc) {
  const int = (v) => Number.isInteger(v) && !Object.is(v, -0), str = (v) => typeof v === 'string' && v !== '';
  if (!doc || doc.kind !== 'kiwoom-approval' || doc.v !== 1 || doc.rule !== APPROVAL_RULE || !Array.isArray(doc.items) || !doc.items.length || !Array.isArray(doc.excluded)) return '승인 문서 모양이 다릅니다.';
  if (![doc.month, doc.etDate, doc.createdAt, doc.inputDigest, doc.roundDate, doc.engineVersion].every(str) || !(doc.roundDate >= NEWRULE_FIRST_ROUND)) return '승인 문서의 날짜·회차 값이 비었거나 새 기준 전 회차입니다.';
  if (!int(doc.round) || !int(doc.rounds) || !(doc.round >= 1 && doc.round <= doc.rounds)) return '승인 문서의 회차가 이상합니다.';
  for (const k of ['record', 'price', 'revised']) if (!str(doc[k]?.session) || !/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?Z$/.test(doc[k]?.generatedAt || '')) return '기록 파일의 날짜·만든 시각을 읽지 못했습니다.';
  if (doc.revised.session !== doc.record.session) return '회차 기록 날짜와 새 기준 파일 날짜가 다릅니다.';
  const seen = new Set();
  for (const it of doc.items) {
    const t = it?.ticker;
    if (!str(t) || seen.has(t)) return '종목 이름이 비었거나 겹칩니다.';
    seen.add(t);
    if (!['stock', 'spy'].includes(it.kind) || (it.kind === 'spy') !== (t === SPY_TICKER)) return `${t}: 줄 종류가 이상합니다.`;
    for (const k of ['order', 'todoC', 'roundC', 'restC']) if (!int(it[k]) || it[k] < 0) return `${t}: ${k} 값이 이상합니다.`;
    if (it.kind === 'spy' && (it.tier != null || it.tierDate != null || 'newState' in it)) return `${t}: SPY 줄에 판정·새 기준 값이 있습니다.`;
    if (it.pC != null && (!int(it.pC) || it.pC <= 0)) return `${t}: 종가 값이 이상합니다.`;
    if (it.todoC > it.restC) return `${t}: 이번 회차 금액이 남은 몫보다 큽니다.`;
    if (!(it.todoC > 0)) continue;
    if (it.buyable !== true || it.pC == null) return `${t}: 살 수 없는 줄이거나 가격이 없는데 금액이 있습니다.`;
    if (it.priceDate !== doc.price.session) return `${t}: 가격 날짜가 가격 기록과 다릅니다.`;
    if (it.todoC < Math.round(minOrderOf(it.pC / 100, doc.fee) * 100)) return `${t}: 이번 회차 금액이 최소 주문보다 작습니다.`;
    if (it.kind === 'stock' && (!APPROVAL_BUYABLE.includes(it.tier) || it.tierDate !== doc.record.session)) return `${t}: 살 단계가 아니거나 판정 날짜가 회차 기록과 다릅니다.`;
    if (it.kind === 'stock' && !(it.newState && Object.keys(it.newState).length === 2 && it.newState.kind === 'dcf' && it.newState.state === NEW_YES)) return `${t}: 새 기준 통과가 아닌데 금액이 있습니다.`;
  }
  const spy = doc.items.find((x) => x.kind === 'spy'), maxStock = Math.max(-1, ...doc.items.filter((x) => x.kind === 'stock').map((x) => x.order));
  if (spy && spy.order <= maxStock) return 'SPY 순서가 개별 종목보다 앞입니다.';
  if (new Set(doc.excluded).size !== doc.excluded.length || !doc.excluded.every((t) => seen.has(t))) return '뺀 종목 목록이 이상합니다.';
  return null;
}
// 승인 칸(trades.approval)이 지금 화면에서 어떤 상태인가. 이 회차(달·회차·회차 날짜)의 승인이 아니면 'none'.
// 'wait' = 승인함(집에서 실행 대기), 'sent' = 이 회차의 주문 기록(autoLog)이 있음, 'expired' = 승인한 뉴욕 날짜가 지났거나 그날 장이 끝남(정규장 6시간 30분 — 일찍 닫는 날은 프로그램이 막는다).
// logs = 이 회차의 주문 기록 {종목: 기록}(시험 주문 제외). live = 승인이 아직 유효한가
export const MARKET_MS = 6.5 * 3600e3;
export function approvalView(ap, { month, round, roundDate, now, autoLog }) {
  const logs = Object.fromEntries(Object.values(autoLog || {}).filter((v) => v && v.kind !== 'test' && v.month === month && v.round === round && typeof v.ticker === 'string').map((v) => [v.ticker, v]));
  const mine = !!ap && ap.kind === 'kiwoom-approval' && ap.month === month && ap.round === round && ap.roundDate === roundDate && Array.isArray(ap.items) && Array.isArray(ap.excluded);
  if (!mine) return { state: 'none', live: false, logs };
  const live = ap.etDate === etDate(now) && now < openUtcMs(ap.etDate) + MARKET_MS;
  return { state: Object.keys(logs).length ? 'sent' : live ? 'wait' : 'expired', live, logs };
}
// 주문 기록 상태의 화면 문구(kiwoom-trader sendflow.LABEL과 같은 뜻)
export const AUTO_LABEL = { SENDING: '보내는 중', UNKNOWN: '결과 모름', ACCEPTED: '주문 나감', OPEN: '주문 나감 · 체결 기다림', PARTIAL: '일부 체결', CANCEL_REQUESTED: '취소 요청함', UNRESOLVED: '취소 확인 안 됨',
  CLOSED: '끝남(확정 대기)', REJECTED: '거절됨', NOT_SENT: '안 나감', DONE: '체결 없이 끝남', RECORDED: '체결' };
// 승인할 수 없는 까닭(없으면 null): 승인은 승인한 뉴욕 날짜의 정규장 안에서만 쓰이고, 프로그램은 가격 기록이 직전 거래일 것일 때만 보낸다
export function approvalBlock({ now, sessions, priceDay }) {
  const today = etDate(now), prev = [...sessions].reverse().find((d) => d < today) || null;
  if (!sessions.includes(today)) return '오늘은 미국 장이 쉬는 날입니다.';
  if (now >= openUtcMs(today) + MARKET_MS) return '오늘 미국 장이 끝났습니다.';
  if (!priceDay || !prev || priceDay < prev) return '직전 거래일 종가 자료가 아직 없습니다. 올라온 뒤 새로 고치세요.';
  if (priceDay > prev) return '가격 자료가 이미 오늘 것입니다. 다음 거래일에 승인하세요.';
  return null;
}
export function buyPlan({ cands, picked, budget, spent = 0, bought = {}, boughtNow = {}, tiers = {}, caps = {}, rounds = 4, roundsLeft = rounds, weights = tierWeights('9999-12'), minOrder = 0, groupOf = null, order = null, earmark = null, minOf = null, unitOf = null }) {
  const sel = cands.filter((t) => picked.includes(t));
  const cents = toC(budget), left = Math.max(0, cents - toC(spent)), passed = Math.max(0, rounds - roundsLeft);
  const plan = (w) => {
    const wt = Object.fromEntries(sel.map((t) => [t, Math.round(w(t))]));   // 시총은 달러 정수로(1e13대까지 안전 정수)
    if (!sel.length || sel.some((t) => !(wt[t] > 0) || !Number.isSafeInteger(wt[t]))) return null;
    const minC = toC(minOrder);
    // 종목별 최소 주문(키움 1주 단위, 2026-11-29): minOf[t](달러)가 있으면 max(minOrder, minOf[t]) — 1주 값이 안 되면 건너뛴다
    const minOfC = (t) => Math.max(minC, toC(minOf?.[t]));
    // 적립(2026-11-29 사용자 결정, dr): earmark[t](달러, 상한 적용 뒤 E*)는 그 종목 몫에 통째로 더하고 1회차부터 쓴다. 업종 먼저 나누기에서는 쓰지 않는다(내보내기도 막음).
    let eC = Object.fromEntries(sel.map((t) => [t, groupOf ? 0 : toC(earmark?.[t])]));
    let eSum = sel.reduce((a, t) => a + eC[t], 0);
    if (eSum > cents) { eC = Object.fromEntries(sel.map((t) => [t, mulDiv(eC[t], cents, eSum)])); eSum = sel.reduce((a, t) => a + eC[t], 0); }   // 방어: 적립 합은 한도를 넘지 않는다
    const boughtC = (t) => toC(bought[t]);
    const nowC = Object.fromEntries(Object.entries(boughtNow).map(([t, v]) => [t, toC(v)])), nowAll = Object.values(nowC).reduce((a, b) => a + b, 0);
    let share, rest, rest0, groups = null;
    const cut = new Set();   // 업종 한도 때문에 줄거나 0이 된 종목(why 'group')
    if (!groupOf) {
      const tot = sel.reduce((a, t) => a + wt[t], 0);
      share = Object.fromEntries(sel.map((t) => [t, mulDiv(cents - eSum, wt[t], tot) + eC[t]]));
      rest = Object.fromEntries(sel.map((t) => [t, Math.max(0, share[t] - boughtC(t))]));
      // 회차 금액은 회차가 시작될 때 고정(사용자 결정 2026-11-09): 이번 회차에 산 돈(boughtNow)을 빼기 전 남은 몫 ÷ 남은 회차.
      // 예전에는 산 뒤 남은 몫을 다시 나눠 같은 회차 금액이 줄었다($333.5 사고 나면 $667÷3 = $222.3). todo = 이번 회차에 더 살 돈
      rest0 = Object.fromEntries(sel.map((t) => [t, Math.max(0, share[t] - boughtC(t) + (nowC[t] || 0))]));
    } else {
      // 업종 먼저 나누기(사용자 결정 2026-11-19, dr v8 합의): 체크한 후보가 든 묶음마다 달 몫을 똑같이 → 묶음 안은 방법의 무게로.
      // 묶음 한도 S = cents ÷ G. 그 묶음에 이번 달 이미 산 돈(체크 안 한 종목·후보 밖 종목 포함)을 빼고 남은 만큼만 나눈다.
      // 누가 얼마를 받을지는 회차 시작 때 한 번 정하고(fit), 회차 안에서는 각자 산 만큼만 뺀다 — 체크한 종목을 사도 다른 종목 몫은 그대로.
      const ord = [...new Set([...(order || []).filter((t) => sel.includes(t)), ...sel])];   // order에 없는 종목은 맨 뒤, 중복은 처음 것만
      const keys = [...new Set(sel.map((t) => groupOf(t)))], G = keys.length, S = Math.floor(cents / G);
      const W = new Map(); for (const t of sel) W.set(groupOf(t), (W.get(groupOf(t)) || 0n) + BigInt(wt[t]));
      share = Object.fromEntries(sel.map((t) => [t, Number((BigInt(cents) * BigInt(wt[t])) / (BigInt(G) * W.get(groupOf(t))))]));
      const sumBy = (obj, keep) => { const m = new Map(); for (const [t, v] of Object.entries(obj)) if (keep(t)) { const g = groupOf(t); m.set(g, (m.get(g) || 0) + toC(v)); } return m; };
      const B = sumBy(bought, () => true), N = sumBy(boughtNow, () => true), O = sumBy(boughtNow, (t) => !sel.includes(t));
      const mem = (g, vals) => ord.filter((t) => groupOf(t) === g && vals[t] > 0);
      // fit: 묶음 값 합이 한도 L을 넘으면 — ① $10 미만 값은 빼고 ② 순위 높은 쪽부터 가능한 한 많은 종목이 각자 $10 이상 받게 비례로 ③ 남은 한도는 다음 순위에. 값을 키우지 않는다
      const fit = (vals, g, L) => {
        const m = mem(g, vals);
        if (m.reduce((a, t) => a + vals[t], 0) <= L) return;
        const before = Object.fromEntries(m.map((t) => [t, vals[t]])), got = Object.fromEntries(m.map((t) => [t, 0]));
        const live = m.filter((t) => minC === 0 || before[t] >= minC);
        for (let k = live.length; k >= 1; k--) {
          const head = live.slice(0, k), hs = head.reduce((a, t) => a + before[t], 0);
          const sc = head.map((t) => (hs <= L ? before[t] : mulDiv(before[t], L, hs)));
          if (minC > 0 && sc.some((v) => v < minC)) continue;
          head.forEach((t, i) => { got[t] = sc[i]; });
          let R = L - sc.reduce((a, v) => a + v, 0);
          for (const t of live.slice(k)) { const x = Math.min(before[t], R); if (x > 0 && (minC === 0 || x >= minC)) { got[t] = x; R -= x; } }
          break;
        }
        for (const t of m) { if (got[t] < before[t]) cut.add(t); vals[t] = got[t]; }
      };
      const base0 = Object.fromEntries(sel.map((t) => [t, Math.max(0, share[t] - boughtC(t) + (nowC[t] || 0))]));
      const B0 = (g) => Math.max(0, (B.get(g) || 0) - (N.get(g) || 0));
      rest0 = { ...base0 };   // 회차 시작 배정(round용)
      for (const g of keys) fit(rest0, g, Math.max(0, S - B0(g)));
      // 지금 배정: 회차 시작 한도에서 '체크 안 한 같은 업종을 이번 회차에 산 돈'만 뺀 한도로 같은 값을 나눈다(체크한 종목 매수에는 안 변한다)
      const alloc = { ...base0 };
      for (const g of keys) fit(alloc, g, Math.max(0, S - B0(g) - (O.get(g) || 0)));
      rest = Object.fromEntries(sel.map((t) => [t, Math.max(0, alloc[t] - (nowC[t] || 0))]));
      // 넘겨 산 경우: 묶음 합이 지금 한도를 넘으면 뒤 순위부터 깎는다(종목을 다시 고르지 않는다)
      for (const g of keys) {
        const m = mem(g, rest);
        let over = m.reduce((a, t) => a + rest[t], 0) - Math.max(0, S - (B.get(g) || 0));
        for (let i = m.length - 1; i >= 0 && over > 0; i--) { const d = Math.min(rest[m[i]], over); rest[m[i]] -= d; over -= d; cut.add(m[i]); }
      }
      groups = keys.map((g) => ({ key: g, tickers: sel.filter((t) => groupOf(t) === g), cap: S, bought: B.get(g) || 0, left: Math.max(0, S - (B.get(g) || 0)) }));
    }
    const pre = { ...rest };
    const sum = sel.reduce((a, t) => a + rest[t], 0);
    const capped = sum > left;   // 남은 돈에 맞춰 비례로 줄였다
    if (capped) rest = Object.fromEntries(sel.map((t) => [t, mulDiv(rest[t], left, sum)]));
    // 못 사는 까닭(화면 문구용): 제 달 몫을 다 삼 → 업종 한도 → 남은 돈
    const why = Object.fromEntries(sel.map((t) => [t, share[t] <= boughtC(t) ? 'done' : cut.has(t) ? 'group' : rest[t] < pre[t] ? 'left' : null]));
    const left0 = Math.min(cents, left + nowAll);
    const sum0 = sel.reduce((a, t) => a + rest0[t], 0);
    if (sum0 > left0) rest0 = Object.fromEntries(sel.map((t) => [t, mulDiv(rest0[t], left0, sum0)]));
    // 회차 금액 = 남은 적립(통째) + 남은 일반 몫 ÷ 남은 회차. 남은 적립 = min(rest0, 적립 − 이번 회차 전까지 산 돈). 적립이 0이면 예전 식과 같다
    const eLeft = Object.fromEntries(sel.map((t) => [t, Math.min(rest0[t], Math.max(0, eC[t] - (boughtC(t) - (nowC[t] || 0))))]));
    const round = roundsLeft > 0 ? Object.fromEntries(sel.map((t) => [t, eLeft[t] + Math.floor((rest0[t] - eLeft[t]) / roundsLeft)])) : null;
    const todo = round ? Object.fromEntries(sel.map((t) => [t, Math.min(rest[t], Math.max(0, round[t] - (nowC[t] || 0)))])) : null;
    // 놓친 몫: 지난 회차까지 계획(달 몫 × 지난 회차 ÷ 회차 수)보다 그 종목에 덜 샀다
    const missed = round && passed > 0 ? sel.filter((t) => Math.max(0, toC(bought[t]) - eC[t]) < mulDiv(share[t] - eC[t], passed, rounds)) : [];   // 일반 몫 기준(적립분은 회차 계획이 아니다)
    const skip = round ? {} : null, sched = round ? {} : null, shares = round && unitOf ? {} : null;
    if (round) for (const t of sel) {
      const fresh = !(nowC[t] > 0);
      const mC = minOfC(t);
      // lt 'share' = $10은 넘지만 1주 값(minOf) 미만(결과에는 이때만 싣는다 — 예전 결과 모양 유지)
      if (mC > 0 && fresh && todo[t] > 0 && todo[t] < mC) { const lt = todo[t] < minC || mC === minC ? 'min' : 'share'; skip[t] = rest[t] < mC ? { kind: 'month', amt: rest[t], lt } : { kind: 'next', amt: todo[t], lt }; todo[t] = 0; }
      // 이번 회차에 산 종목의 남은 todo는 화면에 살 금액으로 안 보이므로(보유 수만) 뒤 회차로 간다고 본다(dr r3 Fable)
      let rem = rest[t] - (fresh ? todo[t] : 0);
      const a = [skip[t] ? 0 : round[t]];
      let eRem = Math.min(rem, fresh ? Math.max(0, eLeft[t] - todo[t]) : Math.max(0, eC[t] - boughtC(t)));   // 이번 회차 뒤 남는 적립
      for (let k = roundsLeft - 1; k >= 1; k--) { const x = eRem + Math.floor((rem - eRem) / k); if (x >= mC) { a.push(x); rem -= x; eRem = 0; } else a.push(0); }
      sched[t] = a;
      // 회차별 살 주식 수(보여 주는 용도, 2026-12-04 — unitOf[t] = 1주 예상 비용(달러)을 줬을 때만): sched는 회차 금액을 통째로 쓴다고 보지만 실제로는 1주 단위로만 쓰고
      // 남는 돈은 몫에 남아 뒤 회차 금액을 키운다(cr). 그래서 '내림(금액 ÷ 1주 비용) × 1주 비용'만 쓴 것으로 치고 같은 식(남은 적립 통째 + 남은 일반 몫 ÷ 남은 회차)을 회차마다 다시 푼다.
      // [{n, amt}] — [0] = 이번 회차에 더 살 것(이미 샀거나 건너뛰면 0주), amt = 그 회차에 모인 돈(센트)
      const uC = toC(unitOf?.[t]);
      if (shares && uC > 0) {
        const n0 = fresh ? Math.floor(todo[t] / uC) : 0, L = [{ n: n0, amt: n0 > 0 ? todo[t] : 0 }];
        let r2 = rest[t] - n0 * uC, e2 = Math.min(r2, fresh ? Math.max(0, eLeft[t] - n0 * uC) : Math.max(0, eC[t] - boughtC(t)));
        for (let k = roundsLeft - 1; k >= 1; k--) {
          const x = e2 + Math.floor((r2 - e2) / k), n = x >= mC ? Math.floor(x / uC) : 0;
          L.push({ n, amt: n > 0 ? x : 0 }); r2 -= n * uC; e2 = Math.max(0, e2 - n * uC);
        }
        shares[t] = L;
      }
    }
    return { share, rest, round, todo, missed, capped, skip, sched, shares, why, groups };
  };
  const out = { sel, by: {}, round: {}, todo: {}, rest: {}, missed: {}, capped: {}, skip: {}, sched: {}, why: {}, groups: {} };
  if (unitOf) out.shares = {};
  const usdOf = (o) => (o ? Object.fromEntries(Object.entries(o).map(([t, c]) => [t, c / 100])) : null);
  for (const [k, w] of [['equal', () => 1], ['cap', (t) => caps[t]], ['tier', (t) => weights[tiers[t]]]]) {
    const r = plan(w);
    out.by[k] = usdOf(r?.share); out.round[k] = usdOf(r?.round); out.todo[k] = usdOf(r?.todo); out.rest[k] = usdOf(r?.rest); out.missed[k] = r ? r.missed : []; out.capped[k] = !!r?.capped;
    out.skip[k] = r?.skip ? Object.fromEntries(Object.entries(r.skip).map(([t, x]) => [t, { kind: x.kind, amt: x.amt / 100, ...(x.lt === 'share' ? { lt: 'share' } : {}) }])) : null;
    out.sched[k] = r?.sched ? Object.fromEntries(Object.entries(r.sched).map(([t, a]) => [t, a.map((c) => c / 100)])) : null;
    if (unitOf) out.shares[k] = r?.shares ? Object.fromEntries(Object.entries(r.shares).map(([t, a]) => [t, a.map((x) => ({ n: x.n, amt: x.amt / 100 }))])) : null;
    out.why[k] = r ? r.why : null;
    out.groups[k] = r?.groups ? r.groups.map((g) => ({ ...g, cap: g.cap / 100, bought: g.bought / 100, left: g.left / 100 })) : null;
  }
  return out;
}

// ── 새 기준 매수(2026-12-11 사용자 결정, NEWRULE_FROM 달 계획부터 · 키움 묶음 화면에서만) ──
// 원칙 1: 그달 돈의 절반은 판정 종목에, 절반은 SPY에. 판정 몫은 회차마다 그 회차 기록에서 지금 판정(살 단계)과 새 기준 "해당"을
// 둘 다 통과한 종목끼리 똑같이 나눈다. 통과한 종목이 없는 회차의 판정 몫은 SPY로 간다. 1주 값에 모자라는 돈은 그 종목 앞으로 쌓아
// 두었다가 1주 값이 되고 그 회차에도 통과하면 산다. 통과하지 못한 회차에는 그 종목에 쌓인 돈을 모두 거둬 통과한 종목끼리 나눈다(2026-12-12). SPY도 같은 적립 방식이다.
// 새 기준 기록이 없는 회차에는 판정 몫을 나누지 않고 다음 회차로 넘긴다(SPY로 돌리지 않는다).
export const NEWRULE_FROM = '2026-12';
export const SPY_TICKER = 'SPY';
export const NEW_YES = '해당';
// 새 기준을 처음 쓰는 회차(2026-12 3회차). 그 앞 회차는 새 기준 파일이 언제 만들어졌는지와 무관하게 "기록 없음"으로 고정한다(dr r2)
export const NEWRULE_FIRST_ROUND = '2026-12-15';
// 넘어온 판정 공동 몫을 적립 스냅샷에 적는 이름(종목 코드가 아니다 — 고를 수 없으므로 다음 달에 released로 풀려 판정 몫에 그대로 더해진다)
export const POOL_KEY = '_POOL';
// 만든 시각과 공개(푸시) 사이의 여유. 기록 파일의 generatedAt에 이만큼을 더한 시각이 주문일 개장보다 앞서야 그 회차가 쓴다
export const PUBLISH_LAG_MS = 30 * 60 * 1000;
// 그 회차의 주문일: 회차 날짜가 든 주의 마지막 거래일(금요일이 휴장이면 그 앞 거래일 — 12/25 주는 12/24)
export function orderDay(roundDate) {
  const end = weekEnd(roundDate);
  let out = null;
  for (const d of cal().sessions) { if (d > end) break; if (d >= roundDate) out = d; }
  return out || roundDate;
}
// 회차 기록: 주문일 장이 열리기 전에 공개된, 주문일보다 앞선 마지막 완전한 기록(판정과 새 기준 상태를 이 한 날짜로 본다).
// 공개 시각은 그 기록 자신의 generatedAt + PUBLISH_LAG_MS로 본다 — 뒤에 기록이 더해져도 같은 회차의 답이 바뀌지 않는다(dr r2).
// 시각을 읽을 수 없는 기록은 쓰지 않는다
export function roundRecord(recs, roundDate) {
  const od = orderDay(roundDate), cut = openUtcMs(od);
  for (let k = (recs || []).length - 1; k >= 0; k--) {
    if (!recs[k].pipelineFull || !(recs[k].session < od)) continue;
    const at = Date.parse(recs[k].generatedAt || '');
    if (!Number.isNaN(at) && at + PUBLISH_LAG_MS < cut) return recs[k];
  }
  return null;
}
// 그 회차가 쓸 수 있는 새 기준 날짜 파일: 회차 기록과 같은 날짜이고 주문일 장이 열리기 전에 만들어진 것만. 날짜 파일은 뒤늦게 채워질 수
// 있어서(파이프라인이 빠진 날을 다음 실행에 채운다) 만든 시각이 없거나 늦으면 그 회차에는 "기록 없음"이다 — 나중에 다시 계산해도 같다(dr r1)
export function roundRevised(revised, rec, roundDate) {
  const day = rec && !(roundDate < NEWRULE_FIRST_ROUND) ? revised?.[rec.session] : null;
  if (!day) return null;
  const at = Date.parse(day.generatedAt || '');
  return !Number.isNaN(at) && at + PUBLISH_LAG_MS < openUtcMs(orderDay(roundDate)) ? day : null;
}
// 새 기준 상태 한 칸: day = 그 회차의 날짜 파일(roundRevised). 없으면 null, 파일에 없는 종목은 '카드 없음'
export function newState(day, t) {
  if (!day) return null;
  return day.cards?.[t] || { kind: null, state: '카드 없음' };
}
// 일반 카드의 "해당"만 통과다(은행·보험용 계산은 참고 목록이라 매수 대상이 아니다)
export const newPass = (st) => !!st && st.kind === 'dcf' && st.state === NEW_YES;
export const newLabel = (st) => (!st ? '기록 없음' : st.kind === 'rim' ? `은행·보험 참고(${st.state})` : st.state === '보류' && st.why ? `보류(${st.why})` : st.state);

// 새 기준 회차에 통과하지 못한 까닭(없으면 통과): 회차 기록의 판정·묵음 → 새 기준. 화면 문구도 이 한 곳에서 낸다.
// 묵음은 주문일 기준으로 본다(주문일 전에 열면 오늘) — 이번 회차와 지난 회차 재현이 같은 날짜를 쓴다(dr r1)
export const roundFailWhy = (rec, day, d, m, today) => (t) => {
  const od = orderDay(d), asOf = today < od ? today : od;
  const c = rec?.cards?.[t], hold = c ? holdReason(c, rec, asOf) : 'noCard';
  if (hold) return `${HOLD_TEXT[hold] || '데이터 문제'} — 보류(원칙 6)`;
  if (!principleFor(m).includes(c.tier)) return '지금 판정 통과 못 함(원칙 2)';
  const st = newState(day, t);
  return newPass(st) ? null : `새 기준 ${newLabel(st)}`;
};
// 그 회차의 구매 후보(사용자 결정 2026-12-12): 그 회차 기록의 카드 가운데 지금 판정과 새 기준을 둘 다 통과하고 그 기록에서 시총 200위 안인
// 종목(원칙 3) — 판정이 싼 순서 → 점수 순. 그 회차가 쓸 새 기준 기록이 없으면 null. buyBox·다음 할 일 카드·기록 창이 같이 쓴다
export function roundCands(model, d, m, today) {
  const rec = roundRecord(model.records || [], d), day = roundRevised(model.revised, rec, d);
  if (!day) return null;
  const why = roundFailWhy(rec, day, d, m, today);
  return pickTop(Object.keys(rec.cards || {}).filter((t) => !why(t)), rec, { max: Infinity });
}

// 회차별 계산(센트 정수). rounds: 그달 회차 날짜(밀린 회차 제외), cur: 이번 회차 번호(0부터, 회차가 다 지났으면 rounds.length),
// pass[i]: i회차에 통과한 종목(picked 가운데 — 새 기준 회차의 화면은 그 회차 구매 후보에서 체크를 푼 종목을 뺀 것을 넘긴다) 또는 null(그 회차의 새 기준 기록 없음), buys: 그달 매수 [{ticker, date, amount}],
// piles: 지난달에서 넘어온 종목별 적립(달러), spyPile: 넘어온 SPY 적립. 돌려주는 모양은 buyPlan의 'equal' 칸과 같고 spy·pool·carry가 더 있다.
// 매수는 그 날짜보다 늦지 않은 마지막 회차(첫 회차 전이면 첫 회차)의 것으로 친다 — 회차 주가 끝난 뒤 산 것도 앞 회차 것이다(nowBought와 같다). 종목에 쌓인 돈보다 더 샀으면 판정 공동 몫 → 다른 종목에 쌓인 돈 → SPY 몫 → SPY 적립 순으로 줄인다.
// 뒤 회차 예상(sched·shares)은 이번 회차의 통과 목록이 이어진다고 보고 그린다.
export function poolPlan({ picked = [], budget = 0, piles = {}, spyPile = 0, released = 0, rounds = [], cur = 0, pass = [], buys = [], unitOf = {}, minOf = {}, spyUnit = null, spyMin = null, minOrder = MIN_ORDER }) {
  const n = rounds.length, sel = [...new Set(picked)], minC = toC(minOrder);
  const pile = Object.fromEntries(sel.map((t) => [t, toC(piles[t])]));
  let spy = toC(spyPile);
  const B = toC(budget);
  // released: 반으로 나누지 않고 판정 공동 몫에 더할 돈(사용자 결정 3, dr r1) — 화면은 지난달에서 넘어온 판정 공동 몫(_POOL)을 넘긴다. 종목에 쌓인 돈은 piles로 넘기고 통과하지 못하면 회차에서 거둔다
  let rel = toC(released);
  let pre = sel.reduce((a, t) => a + pile[t], 0) + spy + rel;
  if (pre > B) {   // 방어: 넘어온 적립의 합은 그달 돈을 넘지 않는다
    for (const t of sel) pile[t] = mulDiv(pile[t], B, pre);
    spy = mulDiv(spy, B, pre); rel = mulDiv(rel, B, pre); pre = sel.reduce((a, t) => a + pile[t], 0) + spy + rel;
  }
  const free = B - pre, half = Math.floor(free / 2);
  let S = half, V = free - half + rel;
  const win = (d) => { let k = 0; for (let i = 0; i < n; i++) if (rounds[i] <= d) k = i; return k; };
  const byRound = rounds.map(() => []);
  // 이번 회차보다 뒤 날짜로 적힌 매수도 이번 회차에서 뺀다(빠뜨리면 그 돈을 두 번 센다, dr r2)
  for (const b of buys) if (n && toC(b.amount) > 0) byRound[Math.min(win(b.date), Math.max(0, Math.min(cur, n - 1)))].push(b);
  // 산 돈을 빼는 순서(dr r1 — 모자란 돈을 지우지 않는다): 판정 종목은 제 쌓인 돈 → 판정 공동 몫 → 다른 종목에 쌓인 돈(비례) → SPY 몫 → SPY 적립,
  // SPY는 SPY 적립 → SPY 몫 → 판정 공동 몫 → 종목에 쌓인 돈(비례). 그달 돈 전체보다 더 산 부분만 버린다(뺄 곳이 없다)
  const takeV = (d) => { const x = Math.min(V, d); V -= x; return d - x; };
  const takeS = (d) => { const x = Math.min(S, d); S -= x; return d - x; };
  const takeSpy = (d) => { const x = Math.min(spy, d); spy -= x; return d - x; };
  const takePiles = (d, skip) => {
    const ks = sel.filter((t) => t !== skip && pile[t] > 0), tot = ks.reduce((a, t) => a + pile[t], 0);
    if (!(d > 0) || !tot) return d;
    const x = Math.min(tot, d);
    let got = 0;
    for (const t of ks) { const c = Math.min(pile[t], mulDiv(pile[t], x, tot)); pile[t] -= c; got += c; }
    for (const t of ks) { if (got >= x) break; const c = Math.min(pile[t], x - got); pile[t] -= c; got += c; }   // 내림 나머지
    return d - got;
  };
  const spend = (b) => {
    let d = toC(b.amount);
    if (b.ticker === SPY_TICKER) { d = takeSpy(d); d = takeS(d); d = takeV(d); takePiles(d, null); return; }
    if (b.ticker in pile) { const own = Math.min(pile[b.ticker], d); pile[b.ticker] -= own; d -= own; }
    d = takeV(d); d = takePiles(d, b.ticker in pile ? b.ticker : null); d = takeS(d); takeSpy(d);
  };
  if (!n) buys.forEach(spend);   // 회차가 없는 달(달력 밖): 나누지 않고 산 돈만 뺀다
  const passAt = (i) => (Array.isArray(pass[i]) ? [...new Set(pass[i])].filter((t) => t in pile) : null);
  const shifts = [];
  const allocate = (i, P) => {
    const left = n - i, potS = Math.floor(S / left), potV = Math.floor(V / left);
    S -= potS; spy += potS;
    let shift = 0, each = 0, back = 0;
    // 통과하지 못한 종목에 쌓인 돈은 회차마다 모두 거둬 그 회차에 통과한 종목끼리 나눈다(사용자 결정 2026-12-12 — 지난달에서 넘어온 적립 포함).
    // 통과한 종목이 없으면 거둔 돈은 그 회차에는 SPY로 가지 않고 판정 공동 몫에 남는다(그 회차 판정 몫만 SPY로). 공동 몫에 섞인 뒤에는 뒤 회차의 판정 몫이 되므로,
    // 통과 없는 회차가 이어지면 그 회차들의 몫으로 SPY에 간다(dr r1 — 사용자 결정 대기). 기록 없는 회차에는 거두지 않는다
    if (P) { const onP = new Set(P); for (const t of sel) if (!onP.has(t) && pile[t] > 0) { back += pile[t]; pile[t] = 0; } V += back; }
    if (P && !P.length) { V -= potV; spy += potV; shift = potV; }
    else if (P) { each = Math.floor((potV + back) / P.length); for (const t of P) pile[t] += each; V -= each * P.length; }
    shifts[i] = shift;
    return { potV: P && P.length ? potV + back : potV, potS, shift, each, back };
  };
  const usdOf = (o) => Object.fromEntries(Object.entries(o).map(([t, c]) => [t, c / 100]));
  const wrap = (x) => ({ equal: x });
  const past = Math.min(cur, n);
  let info = null;
  for (let i = 0; i < past; i++) { info = allocate(i, passAt(i)); byRound[i].forEach(spend); }
  if (cur >= n) {   // 회차가 다 지남: 남은 것은 다음 달로 넘어갈 적립뿐
    return { sel, by: wrap(null), round: wrap(null), todo: wrap(null), rest: wrap(usdOf(pile)), missed: wrap([]), capped: wrap(false), skip: wrap(null), sched: wrap(null), shares: wrap(null), why: wrap(null), groups: wrap(null),
      spy: { pile: spy / 100, left: S / 100, half: half / 100, shifts: shifts.map((c) => c / 100), todo: 0, n: 0, sched: [] }, pool: { left: V / 100, passers: null, noRecord: false, piles: usdOf(pile) },
      carry: { piles: usdOf(Object.fromEntries(sel.filter((t) => pile[t] > 0).map((t) => [t, pile[t]]))), spy: (spy + S) / 100, pool: V / 100 } };
  }
  const P = passAt(cur);
  info = allocate(cur, P);
  const start = { ...pile }, spyStart = spy;
  const nowC = {};
  for (const b of byRound[cur]) nowC[b.ticker] = (nowC[b.ticker] || 0) + toC(b.amount);
  byRound[cur].forEach(spend);
  const on = new Set(P || []);
  const mOf = (t) => Math.max(minC, toC(minOf[t])), uOf = (t) => toC(unitOf[t]);
  const todo = Object.fromEntries(sel.map((t) => [t, on.has(t) && !(nowC[t] > 0) ? pile[t] : 0]));
  const round = Object.fromEntries(sel.map((t) => [t, on.has(t) ? start[t] : 0]));
  // 뒤 회차 예상: 같은 통과 목록, 1주 단위로만 쓰고 남는 돈은 그 종목에 남는다
  const fp = { ...pile }, sched = {}, shares = {}, skip = {}, rest = {};
  let fV = V, fS = S, fspy = spy;
  for (const t of sel) {
    const u = uOf(t), m = mOf(t), ok = todo[t] > 0 && todo[t] >= m, n0 = ok && u > 0 ? Math.floor(todo[t] / u) : 0;
    sched[t] = [ok ? todo[t] : 0]; shares[t] = [{ n: n0, amt: n0 > 0 ? todo[t] : 0 }];
    fp[t] -= n0 * u;
  }
  const sU = toC(spyUnit), sM = Math.max(minC, toC(spyMin)), spyNow = nowC[SPY_TICKER] > 0;
  const spyTodo = spyNow ? 0 : spy, sN0 = sU > 0 && spyTodo >= sM ? Math.floor(spyTodo / sU) : 0;
  const spySched = [{ n: sN0, amt: sN0 > 0 ? spyTodo : 0 }];
  fspy -= sN0 * sU;
  for (let j = cur + 1; j < n; j++) {
    const left = n - j, potS = Math.floor(fS / left), potV = Math.floor(fV / left);
    fS -= potS; fspy += potS;
    let each = 0;
    if (P && !P.length) { fV -= potV; fspy += potV; }
    else if (P) { each = Math.floor(potV / P.length); fV -= each * P.length; }
    for (const t of sel) {
      if (on.has(t)) fp[t] += each;
      const u = uOf(t), m = mOf(t), x = fp[t], k = on.has(t) && u > 0 && x >= m ? Math.floor(x / u) : 0;
      sched[t].push(k > 0 ? x : 0); shares[t].push({ n: k, amt: k > 0 ? x : 0 });
      fp[t] -= k * u;
    }
    const k = sU > 0 && fspy >= sM ? Math.floor(fspy / sU) : 0;
    spySched.push({ n: k, amt: k > 0 ? fspy : 0 }); fspy -= k * sU;
  }
  for (const t of sel) {
    // 남은 몫(화면 문구용) = 지금 쌓인 돈 + 뒤 회차에 받을 것으로 보는 돈
    rest[t] = pile[t] + (on.has(t) ? Math.max(0, fp[t] + shares[t].reduce((a, x) => a + x.n, 0) * uOf(t) - pile[t]) : 0);
    const m = mOf(t);
    if (todo[t] > 0 && todo[t] < m) {
      const later = sched[t].some((x, i) => i > 0 && x > 0);
      skip[t] = { kind: later ? 'next' : 'month', amt: todo[t] / 100, ...(todo[t] >= minC && m > minC ? { lt: 'share' } : {}) };
      todo[t] = 0;
    }
  }
  return { sel, by: wrap(usdOf(rest)), round: wrap(usdOf(round)), todo: wrap(usdOf(todo)), rest: wrap(usdOf(rest)), missed: wrap([]), capped: wrap(false), skip: wrap(skip),
    sched: wrap(Object.fromEntries(sel.map((t) => [t, sched[t].map((c) => c / 100)]))),
    shares: wrap(Object.fromEntries(sel.map((t) => [t, shares[t].map((x) => ({ n: x.n, amt: x.amt / 100 }))]))),
    why: wrap(Object.fromEntries(sel.map((t) => [t, null]))), groups: wrap(null),
    spy: { pile: spy / 100, left: S / 100, start: spyStart / 100, half: half / 100, pot: info.potS / 100, shift: info.shift / 100, shifts: shifts.map((c) => c / 100), bought: (nowC[SPY_TICKER] || 0) / 100,
      todo: (sN0 > 0 ? spyTodo : 0) / 100, n: sN0, unit: sU / 100, min: sM / 100, keep: (fspy + fS) / 100, sched: spySched.map((x) => ({ n: x.n, amt: x.amt / 100 })) },
    pool: { left: V / 100, pot: info.potV / 100, back: info.back / 100, each: info.each / 100, passers: P, noRecord: P === null, piles: usdOf(pile), start: usdOf(start) } };
}

// 업종 먼저 나누기(2026-11-19): 화면이 buyPlan에 넘기는 묶음 키. 기술은 아래 갈래(반도체 등)로, 분류 안 된 종목은 각자 한 묶음
export const buyGroup = (t) => { const c = catOf(t); return c.sub || (c.top === 'none' ? `solo:${t}` : c.top); };
export const groupLabel = (k) => (k.startsWith('solo:') ? `분류 안 됨 · ${k.slice(5)}` : SUB_LABEL[k] || TOPS.find((d) => d.id === k)?.label || EXTRA_LABEL[k] || k);
// 업종 탭 줄. shown = 화면에 보이는 후보(순위 순), picked = 체크한 종목(숨겨진 것 포함), ok = 체크 ∩ 지금 살 수 있음,
// plan = 고른 방법의 { todo, groups }(달러) 또는 null(방법 미선택·무게 오류·회차 끝).
// 돌려줌: [{ key, shownN, pickedN, hiddenN, amount, cap }] — 순서는 shown에서 처음 나온 묶음 순, 숨김뿐인 묶음은 맨 뒤.
// amount = 그 묶음 ok 종목의 todo 합(센트로 더한다. plan이 null이면 null) — 모두 더하면 '이번 주 매수' 칸의 남은 금액과 같다
export function sectorTabs({ shown, picked, ok, groupOf, plan }) {
  const m = new Map();
  const get = (g) => { if (!m.has(g)) m.set(g, { key: g, shownN: 0, pickedN: 0, hiddenN: 0, c: 0, cap: null }); return m.get(g); };
  for (const t of shown) { const r = get(groupOf(t)); r.shownN++; if (picked.includes(t)) r.pickedN++; }
  for (const t of picked) if (!shown.includes(t)) get(groupOf(t)).hiddenN++;
  if (plan) {
    for (const t of ok) get(groupOf(t)).c += Math.round((plan.todo?.[t] || 0) * 100);
    for (const g of plan.groups || []) if (m.has(g.key)) m.get(g.key).cap = g.cap;
  }
  return [...m.values()].map(({ c, ...r }) => ({ ...r, amount: plan ? c / 100 : null }));
}

// 그달 넣은 돈: 모든 묶음의 입금(키 '묶음:id') 가운데 반영일(엔진과 같은 기준 — 기록 시각 다음 장 시작)이 그달인 것(dr r1 — 점검일
// 직전 주말 입금이 그달 몫이 되게). 취소는 묶음 안에서만 찾는다. 반영일이 다음 달 이후면 later로 따로 준다.
export function monthDeposits(all, month) {
  const byBundle = new Map();
  for (const [k, v] of Object.entries(all || {})) { const b = k.split(':')[0]; if (!byBundle.has(b)) byBundle.set(b, {}); byBundle.get(b)[k] = v; }
  const now = [], later = [];
  for (const deps of byBundle.values()) for (const p of effectiveDeposits(deps)) {
    // 미리 넣은 돈(forMonth가 반영일 달보다 뒤)은 그 달 몫 — 앞당기는 것은 받지 않는다(2026-10-25 사용자 결정)
    const m = p.forMonth || p.day.slice(0, 7);   // forMonth는 effectiveDeposits가 '반영일 달보다 뒤'인 것만 남긴다
    if (m === month) now.push(p); else if (m > month) later.push(p);
  }
  const by = (x, y) => (x.day < y.day ? -1 : 1);
  return { now: now.sort(by), later: later.sort(by) };
}

// 이번 달 실제 매수(취소 빼고, 그달 1일부터 오늘까지 — dr r1: 점검일 전 매수도 그달 돈을 쓴 것) — 종목별 {qty, amount}
export function monthBuys(trades, month, today, from = '') {   // from: 그 날짜부터의 매수만(이번 회차에 산 돈, 2026-11-09)
  const real = Object.entries(trades || {});
  const cancelled = new Set(real.filter(([, x]) => x.cancels).map(([, x]) => x.cancels));
  const out = new Map();
  for (const [id, x] of real) {
    if (x.cancels || cancelled.has(id) || x.side !== 'buy' || x.date.slice(0, 7) !== month || x.date > today || x.date < from) continue;
    const o = out.get(x.ticker) || { qty: 0, amount: 0 }; o.qty += x.qty; o.amount = Math.round(o.amount * 100 + Math.round(x.qty * x.price * 100) + Math.round((Number(x.fee) || 0) * 100)) / 100; out.set(x.ticker, o);   // 거래마다 센트(매도와 같은 단위), 수수료 포함(산 돈 = 대금 + fee, 2026-10-28)
  }
  return out;
}

// 그달 실제 매도 대금(취소 빼고, 그달 1일~오늘). 원칙 4: 판 돈은 다음 달 점검일에 그달 돈에 더한다.
// income: [{date, amount}] 배당·이자 — 매도 대금처럼 다음 달 한도로(한국 계좌 설계 3절)
export function monthSells(trades, month, today, income) {
  const real = Object.entries(trades || {});
  const cancelled = new Set(real.filter(([, x]) => x.cancels).map(([, x]) => x.cancels));
  let sum = 0;
  for (const [id, x] of real) {
    if (x.cancels || cancelled.has(id) || x.side !== 'sell' || x.date.slice(0, 7) !== month || x.date > today) continue;
    sum += Math.round(x.qty * x.price * 100) - Math.round((Number(x.fee) || 0) * 100);   // 거래마다 센트, 수수료를 뺀 실제 받은 돈
  }
  for (const p of income || []) if (p.date.slice(0, 7) === month && p.date <= today) sum += Math.round(p.amount * 100);
  return sum / 100;
}
// 원칙 6 보류 이유(엔진 blocked와 같은 판단 — 카드 없음·판정 없음·가격 묵음·판정 날짜 5거래일 넘게 묵음). rec = 일별 기록. 통과하면 null.
// today를 주면 기록 자체가 오늘보다 5거래일 넘게 묵었는지도 본다(파이프라인이 여러 날 실패한 경우 — dr r2. 엔진은 그날 기록이 없으면 안 산다)
let CAL = null;
const cal = () => (CAL ??= _internal.makeCalendar());
const RECORD_STALE = 5;   // 엔진 STALE_SESSIONS와 같은 값
const nextMonthOf = (m) => cal().sessions.find((d) => d.slice(0, 7) > m)?.slice(0, 7) || null;   // m 다음 달(달력에 있는 달)
export function recordGap(rec, today) { return rec ? cal().sessions.filter((d) => d > rec.session && d <= today).length : Infinity; }
export function holdReason(card, rec, today) {
  if (!rec) return 'noRecord';
  if (today && recordGap(rec, today) > RECORD_STALE) return 'recordStale';
  const why = _internal.blocked(card, rec, cal());
  if (why) return why;
  // 판정 날짜도 오늘까지 센다 — 기록 묵음·판정 묵음이 각각 5거래일 이하여도 합쳐 넘으면 묵은 판정이다(dr r3)
  if (today && recordGap({ session: card.verdictAsOf }, today) > RECORD_STALE) return 'stale';
  return null;
}
const HOLD_TEXT = { noRecord: '완전한 기록 없음', recordStale: '마지막 기록 묵음', noCard: '카드 없음', noVerdict: '판정 없음', stale: '가격·판정 묵음' };
export const prevMonth = (m) => { const [y, n] = m.split('-').map(Number); return n === 1 ? `${y - 1}-12` : `${y}-${String(n - 1).padStart(2, '0')}`; };

// 첫 달 시연(사용자 결정 2026-10-22): 일별 기록이 이번 달에 시작해 그달 정기 점검이 없을 때, 그달 첫 거래일에 점검한 것처럼
// 카드를 보여 준다 — 후보는 그달 첫 일별 기록(firstRec)의 판정(원칙 1·6), 회차는 첫 거래일부터 매주 4회. 보여 주기만 하고(기록 버튼 없음)
// 실제 투자는 다음 달 점검부터. monthView와 같은 모양({plan, steps, next, stale, alerts, demo})을 돌려준다.
export function demoMonth(firstRec, month, lastSession) {
  if (!firstRec || firstRec.session.slice(0, 7) !== month) return null;
  const S = cal().sessions;
  const d0 = S.find((d) => d.slice(0, 7) === month);
  if (!d0) return null;
  const plus = (d, n) => new Date(Date.parse(d + 'T12:00:00Z') + n * 864e5).toISOString().slice(0, 10);
  const rounds = [0, 1, 2, 3].map((k) => ({ date: S.find((d) => d >= plus(d0, 7 * k)), dropped: false })).filter((r) => r.date);
  const candidates = Object.keys(firstRec.cards || {}).sort().filter((t) => !holdReason(firstRec.cards[t], firstRec) && principleFor(month).includes(firstRec.cards[t].tier));
  const plan = { decisionDate: d0, record: firstRec.session, rounds, candidates, fires: [] };
  const steps = [{ label: '결정', date: d0, state: 'done' }, ...rounds.map((r, i) => ({ label: i + 1 + '회차', date: r.date, state: r.date > lastSession ? 'todo' : 'done' }))];
  const next = rounds.find((r) => r.date > lastSession) || null;
  if (!next) return null;   // 시연 회차가 다 지나면 시연을 끝내고 다음 점검 미리 보기로(사용자 결정 2026-10-23)
  return { plan, steps, next, stale: false, alerts: [], demo: true };
}

// 살 종목 상한의 실제 계좌 예외(원칙 3, 2026-11-04 사용자 결정): 엔진은 12월 계획부터 5개만 고르지만, 실제 계좌 화면은 11월 2회차부터
// 쓴다. 11월 계획이면 2회차 전 마지막 완전한 기록으로 한 번 골라 그달 고정한다. 그 기록이 아직 없으면(2회차 전) 마지막 기록으로 미리 보기.
// 엔진이 이미 고른 달(12월 이후)·시연 달·지난달 계획은 그대로 둔다. 순수 함수 — 시험이 부른다
export function pickMonth(mv, recs, today) {
  const p = mv?.plan;
  if (!p || mv.demo || mv.stale || p.passed != null) return mv;
  const m = (p.checkDate || p.decisionDate).slice(0, 7);
  if (m >= PICK_FROM || m !== PICK_FROM_ROUND.slice(0, 7)) return mv;
  const full = recs.filter((r) => r.pipelineFull);
  const before = full.filter((r) => r.session < PICK_FROM_ROUND);
  const rec = today >= PICK_FROM_ROUND ? before[before.length - 1] : full[full.length - 1];
  if (!rec) return mv;
  const candidates = pickTop(p.candidates, rec).sort();
  return { ...mv, plan: { ...p, candidates, passed: p.candidates.length, passedList: p.candidates, pickRecord: rec.session, pickProvisional: today < PICK_FROM_ROUND } };
}

// 시작 전 실제 계좌 흐름을 이어 붙인 수익률(사용자 결정 2026-10-22 A안): pre = {from, base, end, endHoldings, endCash, days:[{d, v, f}], spy:{base, end}}
// (볼트 portfolio_site.json의 preStart — Robinhood CSV와 종가로 만든 base(9/30) 장 마감~end(시작 스냅샷일) 일별 평가액·입출금 f).
// 시작 스냅샷과 같은 날·같은 보유일 때만 잇는다: 전체 = (1 + 시작 전 TWR) × (1 + 실제 계좌 TWR) − 1, SPY도 base 종가부터 같은 방식.
// 맞지 않으면 {why}. 입출금은 수익에서 빼고 배당·이자는 평가액에 든다(현금).
export function chainPreStart(pre, real, snapshot, startValue) {
  if (!pre || !real) return null;
  if (!real.started || real.twr == null) return { why: '실제 계좌가 아직 출발 전' };
  if (pre.end !== real.started || !snapshot || snapshot.date !== pre.end) return { why: `시작 전 기록의 끝(${pre.end})과 시작 스냅샷(${snapshot?.date || '없음'})이 다름` };
  const num = (x) => (typeof x === 'number' && Number.isFinite(x) ? x : NaN);   // 빈 값·글자를 0으로 보지 않는다(dr)
  const a = pre.endHoldings || {}, b = snapshot.holdings || {};
  const same = Object.keys({ ...a, ...b }).every((t) => Math.abs(num(a[t]) - num(b[t])) < 1e-6)
    && Math.abs(num(pre.endCash) - num(snapshot.cash)) < 0.01;
  if (!same) return { why: '시작 전 기록의 마지막 보유·현금이 시작 스냅샷과 다름' };
  const days = pre.days || [];
  if (days.length < 2 || days[0].d !== pre.base || days[days.length - 1].d !== pre.end) return { why: '시작 전 기록의 날짜가 맞지 않음' };
  // 이어 붙이는 날의 평가액이 실제 계좌 출발 평가액과 같아야 한다(가격 출처·반올림이 다르면 이음새에 틈 — dr)
  const vEnd = days[days.length - 1].v;
  if (!(Math.abs(vEnd - num(startValue)) <= Math.max(1, vEnd * 1e-4))) return { why: '시작 전 기록의 마지막 평가액이 출발 평가액과 다름' };
  // 입출금 시점은 사이트 실제 계좌와 같은 규칙(엔진 twr — 그날 입출금은 장 시작 전에 들어온 것으로 본다, dr)
  const t = engineTwr(days.map((x) => ({ value: x.v, flow: x.f })));
  const preTwr = t[t.length - 1];
  if (!Number.isFinite(preTwr)) return { why: '시작 전 수익률을 계산하지 못함' };
  const total = (1 + preTwr) * (1 + real.twr) - 1;
  // SPY: 시작 전은 종가 비율, 실제 계좌 구간은 엔진 SPY 기준선(마이크로주로 종가 비율을 따라감)을 역산
  const spyReal = real.vs?.SPY != null ? real.twr - real.vs.SPY / 100 : null;
  const spyPre = pre.spy?.base > 0 && pre.spy?.end > 0 ? pre.spy.end / pre.spy.base - 1 : null;
  const vsSPY = spyReal == null || spyPre == null ? null : (total - ((1 + spyPre) * (1 + spyReal) - 1)) * 100;
  return { from: pre.from, preTwr, twr: total, vsSPY };
}

// 10/01부터의 공통 과거(사용자 결정 2026-10-25 — 전략 비교를 새로 시작해도 모든 줄을 10/01부터): pre(볼트 preStart, 9/30~첫 시작일
// Robinhood 기록) × 끝낸 묶음마다 그 실제 계좌(그 묶음 시작 스냅샷 + 매매·입금 기록, 다음 묶음 시작일까지 — 마지막은 endDate까지).
// endDate = 지금 비교가 출발한 날(평가가 처음 확정된 날). 끝낸 묶음이 없으면 pre만(지금 시작 스냅샷이 pre 끝과 같아야 함).
// 돌려주는 값: {from, twr, spy}(공통 과거의 수익률·같은 구간 SPY) 또는 {why}. 시작하자마자 끝낸 묶음(다음 시작일과 같거나 뒤)은 거치지 않는다.
export function historyPrefix(pre, past, curSnapshot, endDate, curStartValue, { records, trades }) {
  if (!pre || !endDate) return null;
  past = (past || []).filter((b, k) => { const nx = (past[k + 1]?.snapshot || curSnapshot)?.date; return b.snapshot?.date && nx && b.snapshot.date < nx; });
  const spyOn = (d) => { const r = (records || []).find((x) => x.session === d); const v = r?.prices?.SPY ?? r?.cards?.SPY?.close; return typeof v === 'number' && v > 0 ? v : null; };
  let g = 1, gs = 1, first = { snapshot: curSnapshot, startValue: curStartValue, started: endDate };
  for (let k = 0; k < past.length; k++) {
    const b = past[k], end = k + 1 < past.length ? past[k + 1].snapshot.date : endDate;
    let r;
    try { r = actualAccount({ records, snapshot: b.snapshot, deposits: b.deposits || {}, trades }); } catch (e) { return { why: '끝낸 비교 계산 실패' }; }
    const day = (r.days || []).find((x) => x.date === end);
    if (!r.started || !day || day.twr == null) return { why: `끝낸 비교의 ${end} 평가가 없음` };
    const s0 = spyOn(r.started), s1 = spyOn(end);
    g *= 1 + day.twr;
    gs = gs != null && s0 && s1 ? gs * (s1 / s0) : null;
    if (k === 0) first = { snapshot: b.snapshot, startValue: r.startValue, started: r.started };
  }
  const c = chainPreStart(pre, { started: first.started, twr: g - 1, vs: gs == null ? null : { SPY: (g - gs) * 100 } }, first.snapshot, first.startValue);
  if (!c || c.why) return c;
  return { from: pre.from, twr: c.twr, spy: c.vsSPY == null ? null : c.twr - c.vsSPY / 100, n: past.length };
}
// 공통 과거를 앞에 곱한다: (1 + 과거) × (1 + 그 뒤) − 1. SPY 대비도 같은 방식(RSP·QQQ 대비는 과거 자료가 없어 비운다)
export function withPrefix(twr, vsSPY, h) {
  if (twr == null || !h || h.why) return { twr, vsSPY };
  const t = (1 + h.twr) * (1 + twr) - 1;
  const spy = h.spy == null || vsSPY == null ? null : (1 + h.spy) * (1 + (twr - vsSPY / 100)) - 1;
  return { twr: t, vsSPY: spy == null ? null : (t - spy) * 100 };
}

// 수익률을 아는 마지막 날 기준 요약(마지막 기록이 불완전해 그날 평가가 비면 그 전날 값 — 예: 10/21 pipelineFull false)
export function summarizeKnown(s) {
  const m = summarize(s);
  if (m.twr != null || !s.started) return m;
  const k = [...(s.days || [])].reverse().find((d) => d.date >= s.started && d.twr != null);
  return k ? { ...m, twr: k.twr, vs: k.vs || null, asOf: k.date } : m;
}

// 잔금(원칙 3, 사용자 결정 2026-10-23): 4회가 끝나고 쓰지 못한 돈은 다음 달 쓸 돈에 더한다.
// 그달 매수 한도 B(m) = max(0, 그달 입금 − 출금 + 지난달 판 돈 + 잔금(m)), 잔금(m) = max(0, B(m−1) − 산 돈(m−1)).
// 잔금은 회차가 있던 달에서만 생긴다: 첫 실제 점검 달은 시작 달(전략 비교 시작 스냅샷의 달) 다음 달이라, 시작 달 다음 달까지는 잔금 0(dr).
// 점검일이 그달 첫 거래일이고 회차는 7일 간격 4번이라 한 달 안에 끝난다. net(m)·sold(m)·spent(m)는 달 → 달러 함수
export function carryIn(month, startMonth, { net, sold, spent }) {
  const memo = new Map();
  const prev = (m) => { const [y, n] = m.split('-').map(Number); return n === 1 ? `${y - 1}-12` : `${y}-${String(n - 1).padStart(2, '0')}`; };
  const cents = (v) => Math.round(v * 100);
  const carry = (m) => {
    const p = prev(m);
    if (!startMonth || p <= startMonth) return 0;
    if (memo.has(m)) return memo.get(m);
    const B = Math.max(0, cents(net(p)) + cents(sold(prev(p))) + carry(p));
    const c = Math.max(0, B - cents(spent(p)));
    memo.set(m, c);
    return c;
  };
  return carry(month) / 100;
}

// 회차 띠(사용자 결정 2026-10-23 최적안): 회차 날짜들(dates, 오름차순)과 다음 회차(next — 없으면 회차 끝),
// 그달 실제 매수 목록 buys [{date, amount}], 이번·남은 회차 하나당 계획 금액(planEach, 달러|null)으로
// 회차마다 {date, state: 'done'|'missed'|'now'|'plan', amount}과 첫 회차 전 매수(outside)를 낸다.
// 회차 k의 매수 = [dates[k], dates[k+1]) 안의 매수(마지막 회차는 그달 끝까지).
// budget(그달 한도, 달러)을 주면 지난 회차마다 그때 고정 몫 share = (한도 − 그 전까지 산 돈) ÷ 남은 회차와
// 다 못 쓴 돈 left = max(0, share − 산 돈)을 붙인다(사용자 요청 2026-11-17: 지난 회차 칸은 산 돈이 아니라 남은 돈).
export function roundStrip(dates, next, buys, planEach, budget = null) {
  const sum = (a, b) => Math.round(buys.filter((x) => x.date >= a && (!b || x.date < b)).reduce((t, x) => t + x.amount, 0) * 100) / 100;
  const outside = dates.length ? Math.round(buys.filter((x) => x.date < dates[0]).reduce((t, x) => t + x.amount, 0) * 100) / 100 : 0;
  let remC = budget == null ? 0 : Math.max(0, Math.round(budget * 100) - Math.round(outside * 100));
  const out = dates.map((d, k) => {
    const got = sum(d, dates[k + 1]);
    if (next && d > next) return { date: d, state: 'plan', amount: planEach };
    if (next && d === next) return { date: d, state: 'now', amount: planEach, done: got };
    const r = { date: d, state: got > 0 ? 'done' : 'missed', amount: got };
    if (budget != null) {
      const shareC = Math.floor(remC / (dates.length - k));
      r.share = shareC / 100; r.left = Math.max(0, shareC - Math.round(got * 100)) / 100;
      remC = Math.max(0, remC - Math.round(got * 100));
    }
    return r;
  });
  return { rounds: out, outside };
}
// 그달 1일~오늘 실제 매수 목록 [{date, amount}](취소 빼고, 거래마다 센트)
export function monthBuyList(trades, month, today) {
  const real = Object.entries(trades || {});
  const cancelled = new Set(real.filter(([, x]) => x.cancels).map(([, x]) => x.cancels));
  return real.filter(([id, x]) => !x.cancels && !cancelled.has(id) && x.side === 'buy' && x.date.slice(0, 7) === month && x.date <= today)
    .map(([, x]) => ({ date: x.date, amount: Math.round(x.qty * x.price * 100) / 100 })).sort((a, b) => (a.date < b.date ? -1 : 1));
}
// 그달 매수 줄(새 기준 회차 계산용, 2026-12-11): 취소 빼고 [{ticker, date, amount}], 산 돈 = 대금 + 수수료(monthBuys와 같은 센트 셈)
export function monthBuyRows(trades, month, today) {
  const real = Object.entries(trades || {});
  const cancelled = new Set(real.filter(([, x]) => x.cancels).map(([, x]) => x.cancels));
  return real.filter(([id, x]) => !x.cancels && !cancelled.has(id) && x.side === 'buy' && x.date.slice(0, 7) === month && x.date <= today)
    .map(([, x]) => ({ ticker: x.ticker, date: x.date, amount: (Math.round(x.qty * x.price * 100) + Math.round((Number(x.fee) || 0) * 100)) / 100 })).sort((a, b) => (a.date < b.date ? -1 : 1));
}
// 이번 달 판 기록(매도 탭, 2026-11-03): 취소 안 된 매도, 받은 돈 = 수량 × 체결가 − 수수료(monthSells와 같은 센트 셈, 배당은 뺌)
export function monthSellList(trades, month, today) {
  const real = Object.entries(trades || {});
  const cancelled = new Set(real.filter(([, x]) => x.cancels).map(([, x]) => x.cancels));
  return real.filter(([id, x]) => !x.cancels && !cancelled.has(id) && x.side === 'sell' && x.date.slice(0, 7) === month && x.date <= today)
    .map(([, x]) => ({ date: x.date, ticker: x.ticker, account: acctOf(x), qty: x.qty,
      amount: (Math.round(x.qty * x.price * 100) - Math.round((Number(x.fee) || 0) * 100)) / 100 }))
    .sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : a.ticker < b.ticker ? -1 : 1));
}

// ---- 그리기 ----
// model = { main(올린 데이터), trades(실제 매매 지도), result|null, bundle|null, byId, records, now }
// handlers = { trade({date, ticker, side, qty, price}), editTrade(id, …), deleteTrade(id), deposit(amount), pick(month, [티커]), goto(tab) }
export function renderHome(root, model, handlers) {
  root.textContent = '';
  const recs = model.records || [];
  const last = recs[recs.length - 1] || null;
  // 가격·판정은 마지막 '완전한' 기록에서 읽는다(파이프라인 실패 날은 엔진도 값을 쓰지 않는다)
  const lastFull = [...recs].reverse().find((r) => r.pipelineFull) || null;
  const close = (t) => { const c = lastFull && (lastFull.cards?.[t]?.close ?? lastFull.prices?.[t]); return typeof c === 'number' ? c : null; };
  // 내 자산·보유 금액은 가장 최근 종가(불완전한 날 기록이라도 그 종목 종가가 있으면 — 사용자 결정 2026-10-22, 급락이 바로 보이게).
  // 매수·매도 검토 같은 판단은 위의 close(마지막 완전한 기록, 원칙 6)를 그대로 쓴다
  const priceDays = new Set();
  const closeNow = (t) => {
    for (let k = recs.length - 1; k >= 0; k--) {
      const c = recs[k].cards?.[t]?.close ?? recs[k].prices?.[t];
      if (typeof c === 'number' && !recs[k].cards?.[t]?.priceStale) { priceDays.add(recs[k].session); return c; }
    }
    return null;
  };
  const tierOf = (t) => (lastFull && lastFull.cards?.[t] ? lastFull.cards[t].tier : null);
  CARDS = { ...(lastFull?.cards || {}), ...(last?.cards || {}) };   // 카드 링크는 카드가 있는 종목만(tickName)
  const h = model.main?.holdings || {};
  const now = model.now ?? Date.now(), today = etDate(now);
  // 한국 계좌(2026-10-28): 올린 보유표와 그 뒤 매매는 Robinhood만, 키움은 장부·키움 매매로(카드 표시라 기록일 기준)
  const { events: lev } = ledgerActive(model.ledger);
  const inc = incomeList(lev);
  const cur = currentHoldings(h.rows, h.asOf, tradesOf(model.trades, RH), today);
  // 전략 비교에 기록한 입금(실제로 계좌에 넣은 돈)도 올린 보유 기준일 뒤·오늘까지 반영일이면 현금에 더한다(dr r1 — 실제 계좌 줄과 같은 돈).
  // 끝낸 묶음의 입금도 실제 돈이므로 모든 묶음을 본다(dr r2, model.allDeposits — 없으면 지금 묶음)
  const depIn = cur.hasCash ? depositsSince(model.allDeposits || Object.fromEntries(Object.entries(model.bundle?.deposits || {})
    .map(([k, v]) => ['b0:' + k, v.cancels ? { ...v, cancels: 'b0:' + v.cancels } : v])), cur.base || '', today) : [];
  if (depIn.length) cur.cash = Math.round((cur.cash + depIn.reduce((a, p) => a + p.amount, 0)) * 100) / 100;
  const kw = kwState(lev, model.trades, today, 'rec', recs);
  const rhHold = cur.holdings;
  cur.cashBy = { rh: cur.cash, kw: kw.cash };
  cur.kwUsed = lev.length > 0 || kw.holdings.length > 0;
  if (cur.kwUsed) {
    cur.cash = Math.round((cur.cash + kw.cash) * 100) / 100;
    const m = new Map(rhHold.map((x) => [x.ticker, { ...x }]));
    for (const x of kw.holdings) {
      const o = m.get(x.ticker);
      if (!o) m.set(x.ticker, { ...x });
      else { const q = o.qty + x.qty; o.avgPrice = o.avgPrice != null && x.avgPrice != null ? (o.qty * o.avgPrice + x.qty * x.avgPrice) / q : null; o.qty = q; }   // 합산 단가는 참고(원칙 4는 계좌별)
    }
    cur.holdings = [...m.values()].sort((a, b) => (a.ticker < b.ticker ? -1 : 1));
  }
  let mv = monthView(model.result, last ? last.session : '', today);
  // 첫 달 시연: 전략 비교가 출발했고 이번 달 점검 결정이 아직 없으며 일별 기록이 이번 달에 시작했으면(사용자 결정 10-22)
  if (mv && !mv.plan && model.bundle && !model.bundle.closed) mv = demoMonth(recs.find((r) => r.pipelineFull) || null, today.slice(0, 7), last ? last.session : '') || mv;
  mv = pickMonth(mv, recs, today);
  // 새 기준 회차(buyBox의 newRule과 같은 조건)에는 '구매 후보'가 그 회차의 후보다 — 다음 할 일 카드와 기록 창이 예전 점검일 후보를 보이지 않게(2026-12-12)
  if (mv?.plan && !mv.stale && !mv.demo && mv.next) {
    const m0 = today.slice(0, 7);
    if (m0 >= KIWOOM_FROM && m0 >= NEWRULE_FROM && m0 < CASH_FROM && !mv.next.dropped && !(mv.next.date < NEWRULE_FIRST_ROUND))
      mv.nrCands = roundCands(model, mv.next.date, (mv.plan.checkDate || mv.plan.decisionDate || m0).slice(0, 7), today) || [];
  } else if (mv?.plan && !mv.stale && !mv.demo && !mv.next) {
    // 새 기준 달의 회차가 모두 끝난 뒤(buyBox의 nrEnd와 같은 조건, dr r2): 예전 점검일 후보를 '구매 후보'로 보이지 않는다
    const m0 = today.slice(0, 7), act = mv.plan.rounds.filter((r) => !r.dropped);
    if (m0 >= KIWOOM_FROM && m0 >= NEWRULE_FROM && m0 < CASH_FROM && act.length > 0 && !(act[act.length - 1].date < NEWRULE_FIRST_ROUND)) { mv.nrCands = []; mv.nrEnd = true; }
  }
  // 20% 하락 매도 검토(원칙 4). 원칙 6에 걸리면 뺀다 — 카드 없는 종목은 지수 ETF만 본다(사용자 결정 10-22)
  const recStale = !!lastFull && recordGap(lastFull, today) > RECORD_STALE;   // 기록 자체가 묵었으면 사지도 팔지도 않는다(원칙 6)
  // 원칙 4 매도 검토는 계좌별(사용자 결정 2026-10-28 — 매도는 계좌 단위)
  const losses = recStale ? [] : [...lossAlerts(rhHold, close), ...lossAlerts(kw.holdings, close).map((l) => ({ ...l, account: KW }))].filter((l) => lossReviewable(l.ticker, lastFull, today));
  const lossOf = new Map(losses.map((l) => [l.ticker, l]));   // 합산 보유표 행 표시용(어느 계좌인지는 알림 줄에)

  // 2026-10-21 최종 시안(Claude 안 + ChatGPT 안): 자산 요약 띠 → 왼쪽(다음 할 일·보유 자산) | 오른쪽(이번 달 운용·전략과 나란히).
  // 경고 문구는 페이지 맨 아래 한 번(html), 매매 기록 양식은 탭 줄의 "＋ 매매 기록"이 여는 창(어느 탭에서나).
  // 색은 종목에 고정: 7자리를 내 보유 평가액 큰 순으로 먼저 채우고, 남는 자리를 전략 보유 합산 큰 순으로 채운다
  let total = cur.cash, missing = [];
  for (const x of cur.holdings) { const c = closeNow(x.ticker); if (c == null) missing.push(x.ticker); else total += x.qty * c; }
  const myVal = new Map(cur.holdings.map((x) => { const c = closeNow(x.ticker); return [x.ticker, c == null ? 0 : x.qty * c]; }));
  const simW = new Map();
  for (const sc of model.result?.scenarios || []) if (sc.started) for (const t of Object.keys(sc.holdings)) { const c = close(t); simW.set(t, (simW.get(t) || 0) + (c == null ? 0 : sc.holdings[t] * c)); }
  const byVal = (m) => [...m.entries()].filter(([, v]) => v > 0).sort((a, b) => b[1] - a[1]).map(([t]) => t);   // 가격 없는 종목은 색 자리를 받지 않는다
  const named = [...new Set([...byVal(myVal), ...byVal(simW)])].slice(0, SLOTS).sort();
  const color = (t) => (t === '현금' ? 'var(--pf-cash)' : named.includes(t) ? `var(--pf-k${named.indexOf(t) + 1})` : 'var(--pf-other)');
  const has = cur.holdings.length || cur.hasCash;
  const real = model.result?.scenarios?.find((s) => s.id === 'REAL');
  // 띠는 수익률을 아는 마지막 날 기준(마지막 기록이 불완전해 그날 평가가 비면 그 전날 — 예: 10/21 pipelineFull false)
  const rs = real ? summarizeKnown(real) : null;

  // 매매 기록 창: 탭 줄의 "＋ 매매 기록"(html #pf-trade-open)과 아래 "후보로 매수 기록"이 연다
  const dlg = tradeDialog(model, handlers, recs, mv, today);
  const openBtn = document.getElementById('pf-trade-open');
  if (openBtn) openBtn.onclick = () => dlg.open();

  // 1) 자산 요약 띠
  // 요약(2026-12-13 사용자 선택 '자산 크게'): 첫 칸(내 자산)은 왼쪽에 크게, 나머지는 오른쪽 작은 칸. 설명은 마우스를 올리면.
  // '이번 달 남은 돈'은 매수 칸을 그린 뒤 붙인다
  const band = el('section', 'pf-panel pf-bsum'), bandRest = el('div', 'pf-bsrest');
  const cell = (k, v, sub, cls) => {
    const hero = !band.firstChild, d = el('div', hero ? 'pf-bshero' : 'pf-bschip');
    d.appendChild(el('div', 'pf-bsk', k)); d.appendChild(el('div', 'pf-bsv' + (cls ? ' ' + cls : ''), v));
    if (sub) d.title = sub;
    if (hero) { band.appendChild(d); band.appendChild(bandRest); } else bandRest.appendChild(d);
    return d;
  };
  const sgn = (v) => (v > 0 ? 'pf-up' : v < 0 ? 'pf-down' : null);
  cell('내 자산', has ? usd0(total) : '—', !has ? '기록·관리 탭에서 보유를 올리세요'
    : (cur.hasCash ? `주식 ${usd0(total - cur.cash)} · 현금 ${usd0(cur.cash)}` + (cur.kwUsed ? ' · 키움 포함' : '') : '현금 모름(올린 보유에 현금 줄 없음)') + (missing.length ? ` · 가격 없음 ${missing.join(', ')}` : '')
      + (priceDays.size ? ` · ${[...priceDays].sort().map(md).join('·')} 종가` : ''));
  // 한 줄에서도 자산 숫자가 덜 잡힌 경우는 보이게 둔다(가격 없는 보유·현금 모름 — 설명은 마우스를 올리면, dr r1)
  if (!has) band.lastChild.appendChild(el('small', 'pf-blwarn', ' 기록·관리 탭에서 보유를 올리세요'));
  if (has && (missing.length || !cur.hasCash)) band.lastChild.appendChild(el('small', 'pf-blwarn', ' ⚠ ' + [missing.length ? `가격 없음 ${missing.length}` : null, !cur.hasCash ? '현금 모름' : null].filter(Boolean).join(' · ')));
  // 시작 전 실제 계좌 흐름(preStart)이 맞으면 그날부터 이어 붙인다(A안) — 전략 비교는 그대로 시작 스냅샷부터
  // 10/01부터의 공통 과거(끝낸 비교를 거침, 10-25)를 지금 비교의 실제 계좌 수익률 앞에 곱한다
  const hist = rs?.started ? historyPrefix(model.main?.preStart, model.pastBundles, model.bundle?.snapshot, rs.started, real?.startValue, { records: model.records, trades: model.trades }) : null;
  const pre = !model.main?.preStart ? null : !rs?.started || rs.twr == null ? { why: '실제 계좌가 아직 출발 전' } : hist?.why ? hist
    : hist ? (() => { const w = withPrefix(rs.twr, rs.vs?.SPY ?? null, hist); return { from: hist.from, twr: w.twr, vsSPY: w.vsSPY }; })() : null;   // SPY 대비도 10/01부터(10-25 이음에서 빠졌던 것)
  const ok = pre && !pre.why;
  cell('시작 뒤', ok ? pct(pre.twr) : rs?.twr != null ? pct(rs.twr) : '—',
    ok ? `${md(pre.from)}부터 · 비교 시작(${md(rs.started)})부터는 ${pct(rs.twr)}` : rs?.started ? `${md(rs.started)}부터 · 내 실제 계좌` + (pre?.why ? ` · ${md(model.main.preStart.from)} 기록 못 이음: ${pre.why}` : '') : '전략 비교를 시작하면 보입니다', sgn(ok ? pre.twr : rs?.twr));
  if (ok) band.lastChild.title += ' · 내 실제 계좌' + (hist.n ? ` · 끝낸 비교 ${hist.n}개를 거쳐 이음` : ` · ${md(rs.started)}까지는 Robinhood 기록`);   // 두 기간이 왜 다른지(2026-11-19 시안)
  cell('SPY 대비', ok ? (pre.vsSPY != null ? pp(pre.vsSPY) : '—') : rs?.vs?.SPY != null ? pp(rs.vs.SPY) : '—', rs?.asOf ? (ok ? `${md(pre.from)}부터 · ` : '') + `${md(rs.asOf)} 종가 기준` : lastFull ? `${md(lastFull.session)} 종가 기준` : '', sgn(ok ? pre.vsSPY : rs?.vs?.SPY));
  root.appendChild(band);

  const grid = el('div', 'pf-homegrid');
  const left = el('div', 'pf-homecol pf-homemain'), right = el('div', 'pf-homecol pf-homeside');

  // 2) 이번 달, 다음 할 일
  const next = el('section', 'pf-panel pf-next');
  const na = nextAction(mv);
  const nh = el('div', 'pf-nexthead');
  const nt = el('div', 'pf-nextmain');
  const live = !!(mv?.plan && !mv.stale);   // 이번 달 계획이 있으면 아래에 돈·나누는 방법·후보 칸(buyBox)
  const eye = el('div', 'pf-eyerow'); eye.appendChild(el('div', 'pf-eyebrow2', '이번 달, 다음 할 일'));
  if (live && mv.demo) eye.appendChild(el('span', 'pf-badge', '시연 · 실제 투자는 다음 달 점검부터'));
  nt.appendChild(eye);
  nt.appendChild(el('h2', 'pf-nexttitle', na ? na.title : !model.bundle || model.bundle.closed ? '전략 비교를 시작하세요' : '원칙 계산 출발 대기'));
  if (!live || !mv.next) nt.appendChild(el('p', 'pf-sub', na ? na.sub : !model.bundle || model.bundle.closed
    ? '기록·관리 탭에서 시작 스냅샷을 정하면 매달 점검일 결정과 회차 진행이 여기에 보입니다.'
    : '시작 스냅샷의 종목에 모두 그날 가격이 있어야 출발합니다(전략 비교 탭의 출발 대기 이유를 보세요).'));
  nh.appendChild(nt);
  const cands = mv?.nrCands || (mv?.plan && !mv.stale ? mv.plan.candidates : []);
  const buyBtn = el('button', 'pf-btn', '매매 기록'); buyBtn.type = 'button';
  buyBtn.addEventListener('click', () => dlg.open(cands[0]));
  if (!cands.length && !mv?.demo) nh.appendChild(buyBtn);   // 후보가 있으면 아래 줄마다 "기록" 버튼, 시연 달은 매매 기록 버튼 없음
  next.appendChild(nh);
  // 매수 | 매도 탭(사용자 결정 2026-11-03): 처음엔 늘 매수, 기록 뒤 다시 그려도 이 페이지에서 고른 탭은 유지. 팔기 줄은 알림 칸에서 매도 탭으로 옮김
  const tabs = el('div', 'pf-segbox pf-dotabs'); tabs.setAttribute('role', 'tablist'); tabs.setAttribute('aria-label', '다음 할 일');
  const buyPane = el('div', 'pf-dopane'), sellPane = el('div', 'pf-dopane');
  next.appendChild(tabs); next.appendChild(buyPane); next.appendChild(sellPane);
  // 회차 진행은 돈 칸 아래 4회 띠(실제 매매 기록)가 보여 준다 — 모의 계산 기준 진행 막대는 뺐다(사용자 결정 2026-10-23, 둘이 달라 보임)
  const buySlot = el('div', 'pf-buyslot'); buyPane.appendChild(buySlot);
  // 알림 칸(사용자 결정 2026-10-28): 매도 안내·20% 하락 검토·기록 묵음 경고를 '다음 할 일'에서 옮겨 보유 자산 위 칸에 모은다. 없으면 '알림 없음 · 다음 판정 확인'
  // 알림 칸(2026-10-29 사용자 결정 B안): 한 줄 목록 — 배지(팔기·검토·확인) · 종목(계좌 · 이유) · 숫자, 팔기는 아래 작은 설명 한 줄
  const alerts = el('section', 'pf-panel pf-side pf-alerts');
  const ahead = el('div', 'pf-alerthead');
  const ah = el('h2', 'pf-h2s', '알림 '); ahead.appendChild(ah); alerts.appendChild(ahead);
  // 기록 묵음·판정 방식이 바뀐 달 안내는 목록 위 한 줄
  if (recStale) alerts.appendChild(el('p', 'pf-warn', `⚠ 마지막 완전한 기록이 ${md(lastFull.session)}로 ${recordGap(lastFull, today)}거래일 지났습니다. 새 기록이 올 때까지 사지도 팔지도 않습니다(원칙 6).`));
  if (live && mv.plan.ruleChanged) alerts.appendChild(el('p', 'pf-note', '판정 방식이 바뀐 달입니다. 전략 비교의 모의 계산은 이번 달 매매하지 않습니다(바뀐 판정으로 매도가 생기지 않게).'));
  // 원칙 4 개정(2026-10-28): 실제 보유를 매주 회차 기준으로 보고 이번 회차에 팔 양을 보여 준다. 10월에도 11/02 첫 회차부터 팔 양을 미리 보여 준다(2026-10-29)
  const weekly = today.slice(0, 7) >= PRINCIPLE_FROM;
  const allHold = [...rhHold.map((x) => ({ ...x, account: RH })), ...kw.holdings.map((x) => ({ ...x, account: KW }))];
  const holdOnly0 = model.bundle?.snapshot?.holdOnly || [];
  const sRounds = sellRounds(today.slice(0, 7), lastFull ? lastFull.session : today);
  const wSells = !recStale ? weeklySells({ holdings: allHold, rec: lastFull, today, rounds: sRounds,
    lastSession: lastFull ? lastFull.session : '', trades: model.trades, holdOnly: holdOnly0 }) : [];
  const staleH = !recStale ? staleHoldings({ holdings: allHold, rec: lastFull, today, holdOnly: holdOnly0 }) : [];
  const qty = (v) => (Math.abs(v - Math.round(v)) < 1e-9 ? String(Math.round(v)) : String(+v.toFixed(6)));
  const acct = (a) => (a === KW ? '키움' : cur.kwUsed ? 'RH' : '');
  const alist = el('div', 'pf-alertlist');
  const arow = (kind, badge, ticker, sub, val, valCls, detail) => {
    const r = el('div', 'pf-alertrow');
    r.appendChild(el('span', 'pf-abadge pf-ab-' + kind, badge));
    const nm = el('span', 'pf-aname'); nm.appendChild(tickName(ticker)); nm.appendChild(el('small', null, ' ' + sub)); r.appendChild(nm);
    r.appendChild(el('strong', 'pf-aval' + (valCls ? ' ' + valCls : ''), val));
    alist.appendChild(r);
    if (detail) alist.appendChild(el('p', 'pf-adetail', detail));
  };
  const sellList = el('div', 'pf-selllist');
  let sellNow = 0;
  for (const w0 of wSells) {
    const sub = [acct(w0.account), w0.tier].filter(Boolean).join(' · ');
    const val = !w0.round ? '다음 달' : w0.shares > 0 ? qty(w0.shares) + '주' : '팔았음';
    const detail = (!w0.round ? '이번 달 회차가 끝나 다음 점검일 첫 회차부터'
      : w0.shares <= 0 ? `${md(w0.round)} 회차 몫은 이미 팔았음`
      : w0.tier === '초고평가' ? `${md(w0.round)} 회차에 남은 것 전부`
      : w0.all ? `${md(w0.round)} 마지막 회차라 전부`
      : `${md(w0.round)} 회차 · 전부 팔 때까지 남은 ${w0.remaining}회에 나눠서`) + (!weekly && w0.round ? ' · 11월부터' : '');
    const r = el('div', 'pf-sellrow');
    const nm = el('span', 'pf-aname'); nm.appendChild(tickName(w0.ticker)); nm.appendChild(el('small', null, ' ' + sub)); r.appendChild(nm);
    r.appendChild(el('strong', 'pf-aval pf-aval-sell', val));
    const can = weekly && !!w0.round && w0.shares > 0;
    if (can) {
      sellNow++;
      const go = el('button', 'pf-btn pf-btn-quiet', '매도 기록'); go.type = 'button';
      go.addEventListener('click', () => dlg.open(w0.ticker, { side: 'sell', account: w0.account, qty: w0.shares }));
      r.appendChild(go);
    } else r.appendChild(el('span'));
    sellList.appendChild(r);
    sellList.appendChild(el('p', 'pf-adetail', detail));
  }
  for (const l of losses) arow('review', '검토', l.ticker, [acct(l.account), '20% 하락'].filter(Boolean).join(' · '), dropText(l.drop), 'pf-aval-down', null);
  for (const s0 of staleH) arow('check', '확인', s0.ticker, [acct(s0.account), HOLD_TEXT[s0.why] || '데이터 문제'].filter(Boolean).join(' · '), '보류', 'pf-aval-muted', null);
  if (alist.children.length) {
    alerts.appendChild(alist);
    const kinds = [losses.length && '검토는 직접 판단', staleH.length && '확인은 카드 갱신 전까지 사고팔지 않음'].filter(Boolean);
    alerts.appendChild(el('p', 'pf-afoot', kinds.join(' · ')));
  }
  // 예전 점검일 알림(모의 계산의 발동)은 실제 보유 기준 안내(wSells)로 바꿈(2026-10-29)
  // 넣은 돈(원칙 3): 모든 묶음의 입금 가운데 반영일이 이번 달(미국 동부)인 것 — 엔진·기록·관리 탭과 같은 반영일·취소 기준(dr r1)
  const month = today.slice(0, 7);
  const depMap0 = model.allDeposits || Object.fromEntries(Object.entries(model.bundle?.deposits || {})
    .map(([k, v]) => ['b0:' + k, v.cancels ? { ...v, cancels: 'b0:' + v.cancels } : v]));
  // 환전·역환전도 같은 입금 지도로(한도 몫은 저장된 forMonth — 한국 계좌 설계 2절)
  const depMap = { ...depMap0, ...ledgerDeposits(lev) };
  // 잔금 시작 달 = 첫 묶음 달과 가장 이른 몫 달 중 이른 쪽(설계 4절 — 새 묶음을 시작해도 잔금이 끊기지 않게)
  const firstMonth = [...(model.pastBundles || []).map((b) => b.snapshot?.date), model.bundle?.snapshot?.date].filter(Boolean).map((d) => d.slice(0, 7)).sort()[0] || null;
  // 통합 입금 지도 전체(Robinhood 입금 포함)에서 가장 이른 몫 달(dr)
  const earliestFor = Object.values(depMap).filter((d) => d && !d.cancels && d.recordedAt).map((d) => d.forMonth || (depositTiming(d.recordedAt).day || '').slice(0, 7)).filter(Boolean).sort()[0] || null;   // 몫 달이 없으면 반영일 달(한도 계산과 같게)
  const startMonth0 = [firstMonth, earliestFor].filter(Boolean).sort()[0] || null;
  const deps = monthDeposits(depMap, month);
  const canDeposit = !!(model.bundle && !model.bundle.closed);   // 입금은 지금 묶음 문서에 쓴다
  const stats = el('div', 'pf-nextstats');
  const stat = (k, v) => { const s = el('span', null, k + ' '); s.appendChild(el('strong', null, v)); stats.appendChild(s); };
  // 매도 검토 = 판정(고평가·초고평가) 알림 + 20% 하락(원칙 4), 종목 기준 — 알림 칸 제목에 센다
  const sellN = new Set([...losses.map((l) => l.ticker), ...staleH.map((f) => f.ticker)]).size;   // 팔기는 매도 탭에서 센다(2026-11-03)
  if (sellN) ah.appendChild(el('small', null, String(sellN)));
  // 머리 오른쪽: 다음 회차(판정 확인) 날짜. 알림이 없으면 초록 한 줄(B안 공통)
  const nextCheck = sRounds.find((d) => d > (lastFull ? lastFull.session : today)) || null;
  if (nextCheck) ahead.appendChild(el('span', 'pf-anext', `다음 회차 ${md(nextCheck)}`));
  if (!alist.children.length && !recStale) {
    const ok = el('div', 'pf-alertok');
    ok.innerHTML = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12l4 4 10-10"></path></svg>';
    const t = el('div'); t.appendChild(el('strong', null, '지금 할 검토·확인 없음')); if (nextCheck) t.appendChild(el('small', null, `다음 판정 확인 ${md(nextCheck)}`)); ok.appendChild(t);
    alerts.appendChild(ok);
  }
  if (sellNow) alerts.appendChild(el('p', 'pf-afoot', `팔기 ${sellNow}건은 '이번 달, 다음 할 일'의 매도 탭에`));
  // 매도 탭 내용: 이번 회차에 팔 것(줄마다 매도 기록) → 이번 달 판 기록과 판 돈(다음 달 매수로, 원칙 3)
  sellPane.appendChild(el('h3', 'pf-doh', nextCheck ? `${md(nextCheck)} 회차에 팔 것` : '이번 회차에 팔 것'));
  if (recStale) sellPane.appendChild(el('p', 'pf-note', '기록이 묵어 이번에는 팔지 않습니다(원칙 6). 새 기록이 오면 다시 계산합니다.'));
  else if (sellList.children.length) { sellPane.appendChild(sellList); sellPane.appendChild(el('p', 'pf-afoot', '고평가는 남은 회차에 나눠 팔고, 초고평가는 한 번에 · 고평가~적정 이하로 내려오면 멈춤')); }
  else sellPane.appendChild(el('p', 'pf-note', '지금 팔 종목이 없습니다. 보유 종목의 판정이 고평가 이상이 되면 여기에 나옵니다.'));
  const soldList = monthSellList(model.trades, today.slice(0, 7), today);
  sellPane.appendChild(el('h3', 'pf-doh', '이번 달 판 것'));
  if (soldList.length) {
    const sd = el('div', 'pf-soldlist');
    for (const x of soldList) {
      const r = el('div', 'pf-soldrow');
      r.appendChild(el('span', null, md(x.date)));
      const nm = el('span', 'pf-aname'); nm.appendChild(tickName(x.ticker)); nm.appendChild(el('small', null, ' ' + [acct(x.account), qty(x.qty) + '주'].filter(Boolean).join(' · '))); r.appendChild(nm);
      r.appendChild(el('strong', 'pf-aval', usd(x.amount)));
      sd.appendChild(r);
    }
    sellPane.appendChild(sd);
    const sum = Math.round(soldList.reduce((a, x) => a + x.amount * 100, 0)) / 100;
    sellPane.appendChild(el('p', 'pf-afoot', `판 돈 ${usd(sum)} · 다음 달 매수에 씀(원칙 3)`));
  } else sellPane.appendChild(el('p', 'pf-note', '아직 없음 · 판 돈은 다음 달 매수에 씁니다(원칙 3)'));
  const panes = { buy: buyPane, sell: sellPane };
  const tabBtns = {};
  const pick = (k) => { doTab = k; for (const [t, b] of Object.entries(tabBtns)) { b.setAttribute('aria-selected', String(t === k)); b.tabIndex = t === k ? 0 : -1; panes[t].hidden = t !== k; } };
  for (const [k, t] of [['buy', '매수'], ['sell', '매도']]) {
    const b = el('button', 'pf-segbtn', t); b.type = 'button'; b.setAttribute('role', 'tab'); b.id = 'pf-dotab-' + k;
    panes[k].setAttribute('role', 'tabpanel'); panes[k].setAttribute('aria-labelledby', b.id);
    b.addEventListener('click', () => pick(k));
    b.addEventListener('keydown', (e) => { if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') { const o = k === 'buy' ? 'sell' : 'buy'; pick(o); tabBtns[o].focus(); e.preventDefault(); } });
    tabBtns[k] = b; tabs.appendChild(b);
  }
  pick(doTab);
  if (!live && !canDeposit) stat('이번 달 넣은 돈', deps.now.length ? usd0(deps.now.reduce((a, d) => a + d.amount, 0)) : '없음');
  stat('마지막 기록', last ? md(last.session) : '없음');
  next.appendChild(stats);
  // 계획이 있으면 돈·나누는 방법·후보(첫 달은 시연), 계획이 없으면 돈 칸 + 점검 미리 보기(사용자 결정 10-22 Q1·B안)
  if (live || canDeposit) {
    const rec = live ? recs.find((r) => r.session === mv.plan.record) : null;
    const planTier = (t) => rec?.cards?.[t]?.tier ?? null;   // 무게는 점검일 판정으로 고정(dr r1)
    // 지금 살 단계인가(원칙 1·6): 마지막 완전한 기록에서 판정이 살 단계·유효하고 가격이 묵지 않음 — 엔진 회차 재확인의 화면용 근사
    const nowHold = (t) => holdReason(lastFull?.cards?.[t], lastFull, today);   // 원칙 6 — 엔진 회차 재확인과 같은 판단 + 기록 자체의 묵음
    // 원칙 1은 그 계획의 달(진행 중이면 점검일의 달, 미리 보기면 목표 달)의 판으로 — 11월부터 적정 제외(2026-10-28)
    const nowBuyable = (t) => !nowHold(t) && principleFor(live ? (mv.plan.checkDate || mv.plan.decisionDate).slice(0, 7) : target).includes(lastFull.cards[t].tier);
    // 점검일 전 미리 보기(B안): 결정 대기면 이번 달, 아니면 다음 점검일(오늘 뒤 첫 '그달 첫 거래일')의 달을 목표로 한다
    // 목표 달과 점검일을 함께 정한다(dr): 이번 달 점검일이 아직 안 왔으면 이번 달, 지났는데 결정이 없으면(지연·결정 대기) 이번 달을 기다리고,
    // 이번 달 점검일이 전략 비교 시작 전이었으면(첫 달) 다음 달 점검일
    const S = cal().sessions, nextCheckAfter = (m) => S.find((d) => d.slice(0, 7) > m) || null;
    const thisCheck = S.find((d) => d.slice(0, 7) === month) || null;
    const startDay = model.bundle?.snapshot?.date || '';
    const firstMonth = !!thisCheck && thisCheck < today && startDay >= thisCheck && !mv?.plan;
    const waiting = !live && !!thisCheck && thisCheck <= today && !firstMonth;   // 이번 달 점검 결정 대기(지난달 계획 stale 또는 첫 결정 지연)
    const checkDay = live ? null : firstMonth ? nextCheckAfter(month) : thisCheck;
    const target = firstMonth && checkDay ? checkDay.slice(0, 7) : month;
    const preview = !live && !!lastFull && !recStale;
    // 종목별 지금 보유 주식 수(두 계좌 합, 2026-11-09 사용자 결정 — 구매 후보 줄에 '샀음' 대신 보유 주식 수)
    const held = new Map(); for (const x of allHold) held.set(x.ticker, (held.get(x.ticker) || 0) + (Number(x.qty) || 0));
    buySlot.appendChild(buyBox({ model: { ...model, lastCards: lastFull?.cards }, handlers, held, holdVal: myVal, mv: live ? mv : null, dlg, close, tierOf, planTier, hasRec: !!rec, nowBuyable, nowHold,
      waiting, preview, checkDay, month: target, today, cash: cur.hasCash ? cur.cash : null, cashBy: cur.kwUsed ? cur.cashBy : null,
      // 총자산(두 계좌 주식 + 현금, 현금 10% 목표용) — 가격 없는 종목은 빼고 개수를 알린다
      total: cur.hasCash ? Math.round(([...myVal.values()].reduce((a, v) => a + v, 0) + cur.cash) * 100) / 100 : null, totalMissing: cur.holdings.filter((x) => closeNow(x.ticker) == null).length, income: inc, depMap, startMonth: startMonth0, recDay: lastFull?.session || null, deps: target === month ? deps : monthDeposits(depMap, target) }));
    const bb = buySlot.firstChild;
    if (bb?.dataset?.left != null) cell('이번 달 남은 돈', usd0(Number(bb.dataset.left)), '이번 달 쓸 돈에서 이미 산 돈을 뺀 금액');
  } else buySlot.remove();
  if (!buyPane.children.length) buyPane.appendChild(el('p', 'pf-note', '이번 달 살 계획이 아직 없습니다.'));
  left.appendChild(next);

  // 3) 보유 자산(비중 막대 + 접는 목록)
  const hold = el('section', 'pf-panel pf-side');
  const hh = el('h2', 'pf-h2s', '보유 자산 '); hh.appendChild(el('small', null, `${cur.holdings.length}종목`)); hold.appendChild(hh);
  const mine = new Map();
  for (const x of cur.holdings) { const v = myVal.get(x.ticker); if (!v) continue; const k = named.includes(x.ticker) ? x.ticker : '기타'; mine.set(k, (mine.get(k) || 0) + v); }
  // 조각 순서: 평가액 큰 순, 기타·현금은 끝
  const myParts = [...mine.entries()].filter(([t, v]) => v > 0 && t !== '기타').sort((a, b) => b[1] - a[1]);
  if (mine.get('기타') > 0) myParts.push(['기타', mine.get('기타')]);
  if (cur.hasCash && cur.cash > 0) myParts.push(['현금', cur.cash]);
  const myTot = myParts.reduce((a, [, v]) => a + v, 0);
  const share = (v, tot) => { const p = (v / tot) * 100; return p > 0 && p < 1 ? '<1%' : Math.round(p) + '%'; };
  if (myTot > 0) {
    hold.appendChild(mixBlock(myParts.map(([t, v]) => ({ name: t, value: v, color: color(t === '기타' ? '__other' : t) })),
      cur.holdings.map((x) => ({ ticker: x.ticker, value: myVal.get(x.ticker) || 0 })), cur.hasCash ? cur.cash : 0, myTot));
  } else if (!has) hold.appendChild(el('p', 'pf-note', '아직 올린 보유가 없습니다. 기록·관리 탭의 "보유 파일 올리기"로 올리세요.'));
  const fold = el('details', 'pf-holdfold');
  try { fold.open = sessionStorage.getItem('pf-holds-open') === '1'; } catch (_) { /* 기억 못 해도 접힌 채로 */ }
  fold.addEventListener('toggle', () => { try { sessionStorage.setItem('pf-holds-open', fold.open ? '1' : '0'); } catch (_) { /* 무시 */ } });
  fold.appendChild(el('summary', null, `보유 종목 ${cur.holdings.length}개 보기`));
  // 펼친 목록은 평가액 큰 순(가격 없는 종목은 끝), 10종목 넘으면 나머지는 한 번 더 접는다(사용자 결정 10-20)
  const list = el('div', 'pf-holds');
  const sorted = cur.holdings.slice().sort((a, b) => (myVal.get(b.ticker) || 0) - (myVal.get(a.ticker) || 0) || (a.ticker < b.ticker ? -1 : 1));
  let more = null;
  sorted.forEach((x, i) => {
    if (i === HOLD_SHOWN) {
      more = el('details', 'pf-holdfold pf-holdmore');
      more.appendChild(el('summary', null, `나머지 ${sorted.length - HOLD_SHOWN}종목 더 보기`));
      list.appendChild(more);
    }
    const c = closeNow(x.ticker), tier = tierOf(x.ticker);
    const row = el('div', 'pf-hold');
    const nm = el('div');
    const dot = el('i', 'pf-dot'); dot.style.background = color(x.ticker); nm.appendChild(dot);
    nm.appendChild(tickName(x.ticker));
    nm.appendChild(el('small', null, [x.name, shares(x.qty) + '주', x.avgPrice ? '평균 ' + usd(x.avgPrice) : ''].filter(Boolean).join(' · ')));
    const loss = lossOf.get(x.ticker);
    if (loss) { const w = el('span', 'pf-loss', `⚠ 평균 대비 ${dropText(loss.drop)}`); w.title = `원칙 4 매도 검토(20% 하락): 평균 ${usd(loss.avgPrice)} → 종가 ${usd(loss.close)}`; nm.appendChild(w); }
    row.appendChild(nm);
    row.appendChild(el('span', 'pf-chip ' + (TIER_CLS[tier] || 'pf-t-none'), tier || '카드 없음'));
    row.appendChild(el('b', null, c == null ? '가격 없음' : usd0(x.qty * c)));
    (more || list).appendChild(row);
  });
  fold.appendChild(list);
  if (cur.holdings.length) hold.appendChild(fold);
  if (cur.hasCash && cur.cash < 0) hold.appendChild(el('p', 'pf-warn', `⚠ 현금이 ${usd0(cur.cash)}입니다. 빠진 입금이나 잘못 적은 매수가 없는지 확인하세요(막대는 현금을 빼고 그립니다).`));
  if (cur.clipped.length) hold.appendChild(el('p', 'pf-warn', `⚠ 보유보다 많이 판 기록 ${cur.clipped.length}건(${cur.clipped.map((c) => c.ticker + ' ' + shares(c.short) + '주').join(', ')})은 가진 만큼만 반영했습니다. 올린 보유나 빠진 매수 기록을 확인하세요.`));
  if (h.asOf) hold.appendChild(el('p', 'pf-note', `올린 보유 ${h.asOf} + 그 뒤 기록한 매매 ${cur.applied.length}건` + (depIn.length ? ` + 입금 ${depIn.length}건(오늘 반영분 포함)` : '')
    + (cur.future.length ? ` (미래 날짜 ${cur.future.length}건은 그날부터)` : '')));
  right.appendChild(alerts);   // 알림 칸은 보유 자산 위(사용자 결정 2026-10-28)
  // 폰(760px 이하)에서는 알림을 돈 칸·회차 띠 바로 아래(후보 목록 위)로 옮긴다(사용자 결정 2026-11-19: 이번 주 살 돈 → 알림 → 후보 → 보유).
  // 매수 칸은 방법·스위치를 누를 때마다 새로 그려지고(replaceWith) 매도 탭에서는 감춰지므로, 그때마다 자리를 다시 잡는다
  const placeAlerts = () => {
    const strip = !buyPane.hidden ? buyPane.querySelector('.pf-buy > .pf-strip') : null;
    const inBuy = !!(PHONE?.matches && strip);
    if (inBuy) { if (strip.nextSibling !== alerts) strip.after(alerts); } else if (right.firstChild !== alerts) right.insertBefore(alerts, right.firstChild);
    alerts.classList.toggle('pf-alerts-in', inBuy);
  };
  phonePlace = placeAlerts;
  if (typeof MutationObserver === 'function') {
    const mo = new MutationObserver(placeAlerts);
    mo.observe(buySlot, { childList: true }); mo.observe(buyPane, { attributes: true, attributeFilter: ['hidden'] });
  }
  placeAlerts();
  right.appendChild(hold);   // 보유 자산은 오른쪽 단(사용자 결정 10-22): 왼쪽은 할 일, 오른쪽은 현황

  grid.appendChild(left); grid.appendChild(right);
  root.appendChild(grid);
}

const kday = (d) => (d ? `${+d.slice(5, 7)}월 ${+d.slice(8, 10)}일` : '');
// 다음 할 일 카드의 제목·설명과 회차 진행(순수 함수, 시험이 부른다). mv = monthView 결과
export function nextAction(mv) {
  if (!mv) return null;
  if (!mv.plan) return { title: '첫 점검일을 기다리는 중', sub: '매달 1일(휴장이면 다음 거래일)에 구매 후보를 정하고 나눠 삽니다.', done: 0, total: 0 };
  const rounds = mv.plan.rounds, total = rounds.length;
  const done = mv.steps.slice(1).filter((s) => s.state !== 'todo').length;
  const cl = mv.nrCands || mv.plan.candidates, cands = cl.length ? cl.join(' · ') : '없음';
  if (mv.stale) return { title: '이번 달 결정 대기', sub: '점검일 정보가 오면 구매 후보를 정합니다. 회차 막대는 지난달 계획입니다.', done, total };
  if (mv.next) return { title: `${kday(mv.next.date)} 주, ${rounds.indexOf(mv.next) + 1}번째 나눠 사기`, sub: `구매 후보 ${cands} · ${total}회 중 ${done}회 진행`, done, total };
  if (mv.nrEnd) return { title: '이번 달 회차 끝', sub: '구매 후보는 다음 달 회차마다 다시 정합니다 · 다음 점검은 다음 달 1일(휴장이면 다음 거래일)', done, total };
  return { title: '이번 달 회차 끝', sub: `구매 후보 ${cands} · 다음 점검은 다음 달 1일(휴장이면 다음 거래일)`, done, total };
}

// 나누는 방법: 원칙으로 정하기 전이라 이 탭에서만 기억한다(sessionStorage). 저장소가 막혀도 메모리 값으로 동작한다(dr r1)
let buyMethod;
let apUi = { key: '', excl: new Set(), edit: false, busy: false, changed: null };   // 승인 칸의 화면 상태(회차가 바뀌면 새로 만든다): 이번 주 뺀 종목, 고치는 중, 저장 중
let pickSaving = false;   // 체크 저장 중이면 다시 그린 목록·방법 버튼도 잠근다(dr r2)
// 종목 이름 → 그 종목 카드(사용자 결정 2026-11-03). 카드가 있는 종목만 링크, 새 탭으로 열어 이 화면(로그인)은 그대로 둔다
let CARDS = {};
// 보유 비중(2026-11-19 시안): 종목 | 업종 전환 하나, 줄마다 이름·%·칸 폭 전체 막대. 분모는 두 보기 모두 total(주식 + 현금, 음수 현금 제외).
// 업종 묶음은 보기 전용(2026-11-18 dr 합의) — 기술은 하위 줄을 함께, 분류 안 됨은 맨 위 경고색, 지수 ETF·현금은 구분선 아래
let mixView = 'ticker';
try { mixView = sessionStorage.getItem('pf-mix-view') === 'sector' ? 'sector' : 'ticker'; } catch (_) { /* 종목 보기로 */ }
export function mixRows(view, parts, items, cash, total) {
  const p = (s0) => (s0 == null ? '—' : s0 > 0 && s0 < 0.01 ? '<1%' : Math.round(s0 * 100) + '%');
  if (view !== 'sector') return parts.map((x) => ({ name: x.name, share: total > 0 ? x.value / total : null, pct: p(total > 0 ? x.value / total : null), value: x.value, color: x.color, sub: '', cls: '' }));
  const { main, extra } = sectorGroups(items, cash, total);
  const row = (r, cls) => ({ name: r.label + (r.id === 'idx' ? ' · 속 안 셈' : ''), share: r.share, pct: p(r.share), value: r.value, color: null, cls,
    sub: r.tickers.length && !r.subs ? r.tickers.map((x) => `${x.t} ${p(x.share)}`).join(' · ') : '' });
  const out = extra.filter((x) => x.id === 'none').map((r) => row(r, 'pf-mxwarn'));
  for (const r of main) { out.push(row(r, '')); for (const s0 of r.subs || []) out.push(row(s0, 'pf-mxsub')); }
  extra.filter((x) => x.id !== 'none').forEach((r, k) => out.push(row(r, 'pf-mxrest' + (k === 0 ? ' pf-mxsep' : ''))));
  return out;
}
function mixBlock(parts, items, cash, total) {
  const box = el('div', 'pf-mx');
  const seg = el('div', 'pf-mxseg'); seg.setAttribute('role', 'group'); seg.setAttribute('aria-label', '보유 비중 보기');
  const list = el('div', 'pf-mxlist');
  const draw = () => {
    list.textContent = '';
    for (const r of mixRows(mixView, parts, items, cash, total)) {
      const d = el('div', 'pf-mxrow' + (r.cls ? ' ' + r.cls : ''));
      const hd = el('div', 'pf-mxhead');
      hd.appendChild(el('span', 'pf-mxname', r.name));
      if (r.sub) hd.appendChild(el('small', null, r.sub));
      hd.appendChild(el('b', null, r.pct));
      d.appendChild(hd);
      const track = el('span', 'pf-mxtrack'); const fill = el('i'); fill.style.width = Math.max(0, Math.min(100, (r.share || 0) * 100)) + '%';
      if (r.color) fill.style.background = r.color;
      track.appendChild(fill); d.appendChild(track);
      d.title = `${r.name} ${r.pct} · ${usd0(r.value)}`;
      list.appendChild(d);
    }
    seg.querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.v === mixView)));
  };
  for (const [v, t] of [['ticker', '종목'], ['sector', '업종']]) {
    const b = el('button', null, t); b.type = 'button'; b.dataset.v = v;
    b.addEventListener('click', () => { mixView = v; try { sessionStorage.setItem('pf-mix-view', v); } catch (_) { /* 무시 */ } draw(); });
    seg.appendChild(b);
  }
  seg.title = '모든 %는 전체 자산(주식 + 현금) 대비. 업종 보기에서 ETF 속 종목은 세지 않음. 업종 묶음은 보기 전용이고 매수 원칙과 무관';
  box.appendChild(seg); box.appendChild(list);
  draw();
  return box;
}

function tickName(t) {
  if (!CARDS[t]) return el('strong', null, t);
  const a = el('a', 'pf-tlink', t); a.href = `${t.replace(/[^A-Za-z0-9]/g, '').toUpperCase()}_full_widget.html`;
  a.target = '_blank'; a.rel = 'noopener'; a.title = `${t} 카드 열기(새 탭)`;
  return a;
}
let depOpen = false;   // 입금 칸 펼침(이 페이지에서만)
// 폰 폭 판정과 알림 칸 자리 잡기(renderHome이 그릴 때마다 phonePlace를 바꿔 끼운다 — 듣는 쪽은 하나만 둔다)
const PHONE = typeof window !== 'undefined' && window.matchMedia ? window.matchMedia('(max-width:760px)') : null;
let phonePlace = null;
PHONE?.addEventListener?.('change', () => phonePlace?.());
let doTab = 'buy';   // 다음 할 일 탭(매수|매도) — 페이지를 열 때마다 매수, 다시 그릴 때는 유지(sessionStorage 안 씀, 사용자 결정 '항상 매수')
let demoPicks = [];   // 시연 달 체크(저장하지 않음, 이 탭에서만)
try { buyMethod = localStorage.getItem('pf-buy-method') || sessionStorage.getItem('pf-buy-method'); } catch (_) { /* 정하지 않음 */ }   // 고른 방법은 새 탭·새로고침에도 유지(2026-11-10)
if (!BUY_METHODS.some(([k]) => k === buyMethod)) buyMethod = null;
let buySector = false;   // 업종 먼저 나누기(2026-11-19) — 저장값이 없으면 꺼짐
try { buySector = localStorage.getItem('pf-buy-sector') === '1'; } catch (_) { /* 꺼짐 */ }
let moreOpen = false;   // 한눈에 화면(시안 B)의 '종목 고르기 · 회차 보기' 펼침(이 페이지에서만)
let pickOpen = false;   // 키움 달 묶음 화면의 '종목 고르기' 펼침(이 페이지에서만)
let secTab = 'all', secAll = false;   // 고른 업종 탭·'후보 모두 보기' 펼침(이 페이지에서만)
// 스위치 한 줄(매수 칸·미리 보기 공용). list 안 checkbox로 만들지 않는다 — 체크 저장이 list 안 checkbox를 모두 읽는다
function sectorSwitch(rebuild) {
  const b = el('button', 'pf-sgswitch'); b.type = 'button'; b.setAttribute('aria-pressed', String(buySector)); b.disabled = pickSaving;
  b.appendChild(el('i')); b.appendChild(el('span', null, '업종 먼저 나누기'));
  b.title = '새 돈을 업종마다 똑같이 나눈 다음, 업종 안에서 위 방법으로 나눕니다';
  b.addEventListener('click', () => {
    buySector = !buySector;
    try { if (buySector) localStorage.setItem('pf-buy-sector', '1'); else localStorage.removeItem('pf-buy-sector'); } catch (_) { /* 메모리 값으로 */ }
    rebuild();
  });
  return b;
}

// 다음 할 일 카드 안의 "무엇을·얼마나"(2026-10-22 사용자 결정, 디자인 캔버스 최종안, dr r1 반영): 돈(쓸 돈 = 넣은 돈 + 지난달 판 돈, − 이번 달 산 돈 = 남은 돈, 더 넣을 돈),
// 나누는 방법(기본값 없음), 원칙 1·6을 통과한 구매 후보(체크). 넣은 돈 = 반영일이 이번 달인 입금 기록(내 자산 현금·전략 비교에도 들어간다).
// 방법을 고르면 체크한 종목마다 이번 회차 금액(buyPlan — 남은 몫 ÷ 남은 회차)과 기록 버튼이 나온다.
// mv가 null이면(첫 점검일 전·이번 달 결정 대기) 돈 칸과 점검 미리 보기(previewSection)가 보인다(사용자 결정 10-22 Q1·B안).
export function buyBox(args) {
  const { model, handlers, mv, dlg, close, tierOf, planTier, hasRec, nowBuyable, nowHold, today, deps } = args;
  const box = el('div', 'pf-buy');
  const month = args.month || today.slice(0, 7);   // 미리 보기면 다음 점검 달(그달 쓸 돈·체크)
  const ahead = month !== today.slice(0, 7);
  // 쓸 돈 = 반영일이 그달인 입금 + 그 전달에 판 돈(원칙 3·4). 그달에 판 돈은 다음 달 몫
  const soldPrev = monthSells(model.trades, prevMonth(month), today, args.income), soldNow = monthSells(model.trades, month, today, args.income);
  const deposited = Math.round(deps.now.reduce((a, d) => a + d.amount, 0) * 100) / 100;   // 그달 입금 − 그달 출금(음수일 수 있음)
  // 지난달 잔금(원칙 3): 4회가 끝나고 쓰지 못한 돈은 다음 달 쓸 돈에 더한다
  const netOf = (m) => monthDeposits(args.depMap || {}, m).now.reduce((a, d) => a + d.amount, 0);
  const spentOf = (m) => [...monthBuys(model.trades, m, today).values()].reduce((a, b) => a + b.amount, 0);
  const bought = monthBuys(model.trades, month, today);
  const spent = Math.round([...bought.values()].reduce((a, b) => a + b.amount, 0) * 100) / 100;
  // 현금 10%(원칙 3·5, 2026-11-03 사용자 결정): 11월부터 남은 한도 = 지금 현금(두 계좌) − 총자산의 10% − 이번 달 판 돈 − 다음 달 이후 몫으로 미리 넣은 돈.
  // 현금이 10%보다 많으면 넘는 만큼 사고, 적으면 새 돈이 먼저 현금을 채운다. 잔금은 현금으로 남아 다음 달 계산에 저절로 들어간다
  const laterIn0 = Math.round(deps.later.filter((d) => d.amount > 0 && (d.rec || d.day) <= today).reduce((a, d) => a + d.amount, 0) * 100) / 100;
  const laterOut0 = -Math.round([...deps.now, ...deps.later].filter((d) => d.amount < 0 && d.day > today).reduce((a, d) => a + d.amount, 0) * 100) / 100;   // 아직 안 나간 출금 예정(dr)
  const ct = month >= CASH_FROM ? cashLeft({ cash: args.cash, total: args.total, soldNow, laterIn: laterIn0, laterOut: laterOut0, missing: args.totalMissing || 0 }) : null;
  const carry = ct ? 0 : carryIn(month, args.startMonth, { net: netOf, sold: (m) => monthSells(model.trades, m, today, args.income), spent: spentOf });
  const budget = ct ? Math.round((spent + ct.left) * 100) / 100
    : Math.max(0, Math.round((deposited + soldPrev + carry) * 100) / 100);   // (10월까지) 쓸 돈 = 입금 − 출금 + 지난달 판 돈 + 잔금, 0 아래로 안 감
  const leftUsd = Math.round((budget - spent) * 100) / 100;
  if (!ahead) box.dataset.left = String(Math.max(0, leftUsd));   // 맨 위 한 줄의 '이번 달 남은 돈'(renderHome이 읽는다)

  // 1) 돈 세 칸(사용자 결정 2026-10-23 dr 최적안): 이번 달 입금 · 이번 주 매수(체크·방법에 따라 바뀜) · 계좌 현금, 그 아래 4회 띠.
  //    칸은 계획을 계산한 뒤 채운다(fillCells). 이번 달 매수 한도 B = max(0, 입금 − 출금 + 지난달 판 돈), 남은 한도 R = max(0, B − 산 돈)
  const money = el('div', 'pf-receipt');
  const cells = el('div', 'pf-receiptrow');
  money.appendChild(cells);
  const f = el('div', 'pf-receiptadd');
  const lab = el('label'); lab.appendChild(el('span', null, budget > 0 ? '더 넣을 돈' : '넣을 돈'));
  const amt = el('input'); amt.type = 'number'; amt.min = '0.01'; amt.step = '0.01'; amt.placeholder = '$ 금액';
  lab.appendChild(amt); f.appendChild(lab);
  // 몫은 자동(2026-10-25 사용자 결정 — 고르는 칸은 뺐다): 이번 달 회차가 남았으면 이번 달 몫(남은 회차에 나눠 삼),
  // 회차가 없거나 끝났으면(점검 전 미리 보기·시연 달·4회 끝) 다음 회차가 있는 달 몫
  const nowDay = depositTiming(new Date(model.now ?? Date.now()).toISOString()).day;
  // 남은 회차는 입금 반영일 기준으로 본다(마지막 기록 기준 mv.next는 기록이 늦으면 끝난 회차를 남은 것으로 본다 — cr). 저장할 때 다시 계산한다
  const liveDates = mv && !ahead && !mv.demo && mv.plan ? (mv.plan.rounds || []).filter((r) => !r.dropped).map((r) => r.date) : null;
  const autoFor = (dEff) => (ahead ? month : mv?.demo ? nextMonthOf(month) : !liveDates || !dEff ? null
    : liveDates.some((d) => d >= dEff) ? null : nextMonthOf(month));
  const autoMonth = autoFor(nowDay);
  const save = el('button', 'pf-btn pf-btn-dark', '입금 기록'); save.type = 'button';
  const msg = msgLine();
  // 입금 칸은 한 달에 한두 번 쓰므로 접어 둔다(2026-11-19 시안). 적던 금액이 있거나 열어 둔 상태는 다시 그려도 유지
  const depFold = el('details', 'pf-depfold'); depFold.open = depOpen;
  depFold.appendChild(el('summary', null, budget > 0 ? '+ 더 넣기' : '+ 입금 넣기'));
  depFold.addEventListener('toggle', () => { depOpen = depFold.open; });
  f.appendChild(save); depFold.appendChild(f); depFold.appendChild(msg); money.appendChild(depFold);
  twoStep(save, msg, '이 금액을 입금으로 기록합니다. 맞으면 한 번 더 누르세요.', async () => {
    const v = Number(amt.value);
    if (!(v > 0) || Math.round(v * 100) / 100 !== v || v > 1e7) throw new Error('0보다 큰 금액을 센트 단위까지 넣으세요.');
    const d1 = depositTiming(new Date().toISOString()).day;   // 저장 시각 기준으로 다시 본다 — 화면을 열어 둔 사이 달이 바뀌면 다음 달 표시가 뜻을 잃는다(dr)
    const am = autoFor(d1 || nowDay);
    await handlers.deposit(v, 'deposit', am && am > (d1 || nowDay || '').slice(0, 7) ? am : null);
  }, f);
  if (autoMonth) save.addEventListener('click', () => { if (save.dataset.armed) msg.textContent = `${+autoMonth.slice(5)}월 몫 입금으로 기록합니다. 맞으면 한 번 더 누르세요.`; });   // 어느 달 몫인지 확인 단계에 보인다(dr)
  box.appendChild(money);
  // 몫 안내(짧게)
  const D = Math.round(deps.now.filter((d) => d.amount > 0).reduce((a, d) => a + d.amount, 0) * 100) / 100;
  const X = Math.round(-deps.now.filter((d) => d.amount < 0).reduce((a, d) => a + d.amount, 0) * 100) / 100;
  const R = Math.max(0, leftUsd), C = typeof args.cash === 'number' ? args.cash : null, over = Math.max(0, -leftUsd);
  // 계좌 현금에 이미 더한 다음 달 이후 몫 입금 — 이번 달 '쓸 수 있음'에서 뺀다(원칙 5, dr)
  const laterIn = Math.round(deps.later.filter((d) => d.amount > 0 && (d.rec || d.day) <= today).reduce((a, d) => a + d.amount, 0) * 100) / 100;
  const mLabel = ahead ? `${+month.slice(5)}월` : '이번 달';
  const strip = el('div', 'pf-strip');
  // 인자 ahead(뒤 회차 금액 목록)는 안에서 later로 받는다 — 바깥의 ahead(다음 달 미리 보기 여부)를 가려, 종목을 고르면 돈 칸에 '(예상)'이 잘못 붙었다(2026-12-02)
  const fillCells = ({ week, weekLeft = null, weekLabel, weekNote, future, dates, next, preview, pending, ahead: later = null, plan = null, list = null }) => {   // weekLeft: 이번 회차에 더 살 돈(고정 몫 − 산 돈, 2026-11-09)
    // 돈 칸 아래 문장은 뺐다(사용자 결정 2026-11-10) — 제목과 금액만, 설명은 마우스를 올리면
    const cell = (k, v, sub, cls) => { const d = el('div', 'pf-receiptcell' + (cls ? ' ' + cls : '')); d.appendChild(el('span', 'pf-k', k)); d.appendChild(el('strong', null, v)); if (sub) d.title = sub; cells.appendChild(d); return d; };
    const laterSum = deps.later.reduce((a, d) => a + d.amount, 0);
    const p1 = deps.now.filter((d) => d.amount > 0).map((d) => (d.forMonth ? `${md(d.rec)} ${usd(d.amount)} 미리` : `${md(d.day)} ${usd(d.amount)}` + (d.day > today ? ' 예정' : '')));
    if (!p1.length) p1.push('입금 없음');
    if (X > 0) p1.push(`출금 −${usd(X)}`);
    if (!ct && soldPrev > 0) p1.push(`판 돈 +${usd(soldPrev)}`);
    if (carry > 0) p1.push(`잔금 +${usd(carry)}`);
    if (deps.later.length) p1.push(`다음 달 ${laterSum < 0 ? '출금 ' + usd0(-laterSum) : usd0(laterSum)}`);
    if (soldNow > 0) p1.push(`판 돈 ${usd0(soldNow)} 다음 달로`);
    p1.push(`한도 ${usd(budget)}`);
    // 무엇을 언제 사나(2026-12-04 시안): 키움 달 묶음 화면에서는 돈 칸 넷을 '이번 주에 살 것 · 쓸 돈 · 그중 살 것 · 남아서 다음 달로'로 보이고 아래에 나눔 막대를 둔다.
    // 계좌 현금·잔금은 '쓸 돈' 칸의 작은 글씨와 설명(title)으로 옮겼다. 현금 10% 한도(ct)가 켜진 달은 예전 칸 그대로
    const listOn = !!list && !ct;
    if (listOn) {
      const cellS = (k, v, s2, tip, cls) => { const d = cell(k, v, tip, cls); if (s2) d.appendChild(el('span', 'pf-s', s2)); return d; };
      const now0 = list.rounds[0] || [], nowSum = Math.round(now0.reduce((a, x) => a + x.cost * 100, 0)) / 100;
      const willC = Math.round(spent * 100) + Math.round(list.plan * 100), restC = Math.max(0, Math.round(budget * 100) - willC);
      cellS(`이번 주 살 것${next ? ` ${list.idx}/${dates.length}회` : ''}`, !next ? '회차 끝' : now0.length ? '약 ' + usd(nowSum) : '없음',
        !next ? null : now0.length ? now0.map((x) => `${x.t} ${x.n}주`).join(' · ') : list.doneNow.length ? `${list.doneNow.join(' · ')}는 이미 삼` : list.keepSpy != null && weekNote ? weekNote : '1주 값이 모인 종목 없음',
        (weekNote ? weekNote + ' · ' : '') + `산 돈 ${usd(spent)} · 남은 몫 ${future == null ? '—' : usd(future)}`, 'pf-receiptweek');
      const c2 = cellS(`${mLabel} 쓸 돈`, usd(budget), `입금 ${usd0(D)}` + (carry > 0 ? ` + 잔금 ${usd(carry)}` : '') + (soldPrev > 0 ? ` + 판 돈 ${usd0(soldPrev)}` : ''),
        p1.join(' · ') + (C == null ? ' · 계좌 현금 모름' : ` · 계좌 현금 ${usd(C)}`) + (args.cashBy ? ` · 미국 ${usd(args.cashBy.rh)} · 한국 ${usd(args.cashBy.kw)}` : ''));
      if (over > 0) { c2.classList.add('pf-over'); c2.appendChild(el('span', 'pf-s', `한도 초과 ${usd(over)}(원칙 5)`)); }
      cellS('그중 살 것', usd0(willC / 100), `산 돈 ${usd0(spent)} + 살 예정 약 ${usd0(list.plan)}`, `산 돈 ${usd(spent)} + 살 예정 약 ${usd(list.plan)}(1주 값 × 주식 수 — 체결가에 따라 달라짐)`);
      if (list.keepSpy != null) { const ks = Math.min(restC, Math.round(list.keepSpy * 100));   // 새 기준 달: 남는 돈을 SPY 몫과 종목 몫으로 나눠 적는다(2026-12-12)
        cellS('못 쓰고 모아 두는 돈', usd0(restC / 100), restC > 0 ? `SPY ${usd0(ks / 100)} · 종목 ${usd0((restC - ks) / 100)}` : '남는 돈 없음', '1주 값에 못 미쳐 이번 달에 쓰지 못하는 돈입니다(이번 회차의 통과 목록이 남은 회차에도 이어진다고 본 예상). SPY 몫은 다음 달 SPY 적립으로, 종목 몫은 그 종목 앞 적립이나 판정 공동 몫으로 넘어갑니다.'); }
      else cellS('남아서 다음 달로', usd0(restC / 100), restC > 0 ? '1주 값이 안 되는 몫' : '남는 돈 없음', '이번 달 회차가 끝나면 다음 달 쓸 돈에 더합니다(원칙 3). 다음 달에도 고른 종목은 그 종목 적립으로');
      money.querySelector('.pf-split')?.remove();
      if (budget > 0) {
        const sp = el('div', 'pf-split'), bar = el('div', 'pf-splitbar'), pc = (c) => Math.max(0, Math.min(100, (c / Math.round(budget * 100)) * 100)) + '%';
        const b1 = el('i', 'pf-split-done'), b2 = el('i', 'pf-split-plan'); b1.style.width = pc(Math.round(spent * 100)); b2.style.width = pc(Math.round(list.plan * 100)); bar.appendChild(b1); bar.appendChild(b2); bar.setAttribute('aria-hidden', 'true');
        const lg = el('div', 'pf-splitkey'); for (const [c, t] of [['pf-split-done', '산 돈'], ['pf-split-plan', '살 예정'], ['pf-split-rest', '다음 달로']]) { const x = el('span'); x.appendChild(el('i', c)); x.appendChild(document.createTextNode(t)); lg.appendChild(x); }
        sp.appendChild(bar); sp.appendChild(lg); cells.after(sp);
      }
    } else {
      // 매수 완료 A와 앞으로 P는 늘 보이고(P를 모르면 —), 상태 안내는 앞에 붙인다(dr). 가장 중요한 칸이라 맨 앞·강조(2026-11-19 시안)
      const wl = weekLeft != null && week != null && weekLeft !== week;
      cell(weekLabel + (wl ? ' 남음' : ''), week == null ? '—' : usd(wl ? weekLeft : week), (wl ? `회차 몫 ${usd(week)} · ` : '') + (weekNote ? weekNote + ' · ' : '') + `산 돈 ${usd(spent)} · 남음 ${future == null ? '—' : usd(future)}`, 'pf-receiptweek');
      cell(`${mLabel} 입금` + (ahead ? '(예상)' : ''), usd(D), p1.join(' · '));
      const ended = !preview && dates && dates.length && !next;
      const c3 = cell('계좌 현금' + (ahead ? ` (${md(today)} 기준)` : ''), C == null ? '—' : usd(C),
        over > 0 ? `한도 초과 ${usd(over)}(원칙 5)`
          : C == null ? '현금 모름'
          : ct ? (ct.unknown ? '한도 확인 불가 — 오른쪽 현금 목표 칸' : `쓸 수 있음 ${usd(R)} · 총자산의 10%는 현금으로(원칙 5)` + (laterIn > 0 ? ` · 다음 달 몫 ${usd0(laterIn)} 제외` : '') + (laterOut0 > 0 ? ` · 출금 예정 ${usd0(laterOut0)} 제외` : ''))
          : ahead ? (budget > 0 ? `${mLabel}엔 한도 ${usd(budget)}만 씀 · 나머지는 안 쓰는 돈(원칙 5)` : '안 쓰는 돈(원칙 5)')   // 미래 입금을 지금 현금에서 빼지 않는다(dr)
          : ended ? `${usd(R)} 다음 달로 · 나머지는 안 쓰는 돈(원칙 5)`
          : `쓸 수 있음 ${usd(Math.min(R, Math.max(0, C - laterIn)))}` + (laterIn > 0 ? ` · 다음 달 몫 ${usd0(laterIn)} 제외` : '') + ' · 나머지는 안 쓰는 돈(원칙 5)');
      if (over > 0) c3.classList.add('pf-over');
      if (args.cashBy) c3.title += ` · 미국 ${usd(args.cashBy.rh)} · 한국 ${usd(args.cashBy.kw)}`;   // 계좌별 현금(한국 계좌, 2026-10-28) — 한도는 하나지만 산 계좌에 돈이 있어야 한다
      // 잔금 칸: 지난달에서 넘어온 돈, 회차가 끝났으면 이번 달 남은 돈이 다음 달로 간다
      if (ct && ct.unknown) cell('현금 목표(10%)', '—', args.totalMissing ? `가격 없는 보유 ${args.totalMissing}종목이 있어 총자산을 몰라 이번 달 한도를 막음(원칙 6)` : '현금·총자산을 몰라 한도를 막음 — 보유 파일·현금을 확인하세요');
      else if (ct) cell('현금 목표(10%)', usd(ct.target), `총자산 ${usd0(args.total)}의 10% · 지금 현금 ${usd(C)}` + (ct.short > 0 ? ` · ${usd(ct.short)} 모자람` : ''));
      else cell(ended ? '다음 달로 넘길 잔금' : ahead ? `${mLabel}로 넘어올 잔금(예상)` : '지난달 잔금', usd(ended ? R : carry),
        ended ? '다음 달 한도에 더함(원칙 3)' : carry > 0 ? '한도에 포함' + (ahead ? ' · 이번 달 매매로 바뀜' : '') : '4회 뒤 남은 돈은 다음 달로(원칙 3)');
    }
    // 4회 띠
    const TXT0 = { done: '샀음', missed: '놓침', now: '이번 주', plan: '예정' };
    strip.textContent = '';
    if (!dates || !dates.length) return;
    // 방법·종목을 고르기 전에는 남은 한도 ÷ 남은 회차를 '약'으로 보인다(사용자 요청 2026-10-25)
    const nLeft = preview ? dates.length : next ? dates.filter((d) => d >= next).length : 0;
    // 어림값도 회차 안에서 고정(2026-11-10): 이번 회차에 산 돈을 되돌려 놓고 나눈다 — 예전에는 산 뒤 남은 한도를 다시 나눠 2·3·4회가 함께 줄었다
    const mbl = monthBuyList(model.trades, month, today);
    const doneNow = !preview && next ? Math.round(mbl.filter((x) => x.date >= next).reduce((a, x) => a + x.amount, 0) * 100) / 100 : 0;
    const est = pending && week == null && nLeft && R + doneNow > 0 ? Math.floor(((R + doneNow) * 100) / nLeft) / 100 : null;   // 고르기 전일 때만 — 고른 종목을 지금 못 사거나 후보가 없으면 띄우지 않는다(cr)
    const each = week ?? est;
    const leftNow = weekLeft ?? (est != null ? Math.max(0, Math.round((est - doneNow) * 100) / 100) : null);   // 이번 회차에 더 살 돈
    const rs = roundStrip(dates, preview ? null : next, mbl, each, preview ? null : budget);
    if (preview) rs.rounds = rs.rounds.map((r, i) => (r.amount > 0 ? r : { ...r, state: i === 0 ? 'first' : 'plan', amount: plan?.[i] ?? each }));   // 점검 전: 모두 예정(첫 회차만 표시), 금액은 회차별 계획(최소 주문)
    else if (later) { const k0 = rs.rounds.findIndex((r) => r.state === 'now'); if (k0 >= 0) rs.rounds = rs.rounds.map((r, i) => (r.state === 'plan' ? { ...r, amount: later[i - k0 - 1] ?? r.amount } : r)); }   // 예정 칸 = 회차별 계획(0도 그대로)
    if (listOn) {
      // 회차마다 무엇을 사나: 지난·이번 회차는 실제로 산 종목, 이번·남은 회차는 1주 값이 모이는 종목(금액이 아니라 살 것)
      const hd = el('div', 'pf-striphead'); hd.appendChild(el('span', 'pf-k', `${mLabel} ${dates.length}회 매수`)); strip.appendChild(hd);
      const row2 = el('div', 'pf-striprow pf-striplist'), k0 = next ? dates.indexOf(next) : dates.length;
      const qty = (q) => (Number.isInteger(q) ? String(q) : String(Math.round(q * 10000) / 10000));
      dates.forEach((d, i) => {
        const got = list.got[i] || [], gotSum = Math.round(got.reduce((a, x) => a + x.amount * 100, 0)) / 100;
        const todo2 = i >= k0 ? list.rounds[i - k0] || [] : [], todoSum = Math.round(todo2.reduce((a, x) => a + x.cost * 100, 0)) / 100;
        const state = got.length && !todo2.length ? 'done' : todo2.length ? (i === k0 ? 'now' : 'plan') : i === k0 ? 'now' : i > k0 ? 'plan' : 'missed';
        const c = el('div', 'pf-stripcell pf-strip-' + state + (!got.length && !todo2.length ? ' pf-strip-none' : ''));
        const bar = el('i', 'pf-stripbar'), fb = el('b'); fb.style.width = (got.length ? (todo2.length ? Math.max(8, Math.min(92, (gotSum / (gotSum + todoSum)) * 100)) : 100) : 0) + '%'; bar.appendChild(fb); c.appendChild(bar);
        c.appendChild(el('span', 'pf-s', `${i + 1}회 · ${md(d)}` + (i === k0 ? ' · 이번 주' : '')));
        const names = [...got.map((x) => `${x.t} ${qty(x.qty)}주`), ...todo2.map((x) => `${x.t} ${x.n}주`)];
        c.appendChild(el('strong', null, names.length ? names.join(' · ') : i < k0 ? '안 삼' : '살 것 없음'));
        const amt = [got.length ? `${usd(gotSum)} 삼` : null, todo2.length ? `약 ${usd0(todoSum)} ${i === k0 ? '살 차례' : '예정'}` : null].filter(Boolean).join(' · ');
        c.title = TXT0[state] + (amt ? ' · ' + amt : '') + (todo2.length ? ' · ' + todo2.map((x) => `${x.t} 모인 돈 ${usd(x.amt)} → ${x.n}주 약 ${usd(x.cost)}`).join(' · ') : '');
        row2.appendChild(c);
      });
      strip.appendChild(row2);
      return;
    }
    strip.appendChild(el('div', 'pf-k', `${mLabel} ${dates.length}회 매수`));
    const row = el('div', 'pf-striprow');
    const TXT = { done: '샀음', missed: next ? '놓침 → 남은 회차에' : '놓침', now: '이번 주', plan: preview ? '예정(예상)' : '예정', first: '1회차(예상)' };
    rs.rounds.forEach((r, i) => {
      const c = el('div', 'pf-stripcell pf-strip-' + r.state);
      const nowLeft = r.state === 'now' && leftNow != null && r.amount != null;   // 이번 회차: 남은 금액을 크게, 고정 몫은 아래에
      // 진행 막대(2026-11-19 시안): 산 회차는 가득, 이번 회차는 산 만큼, 안 산 회차·예정은 빈 막대
      const bar = el('i', 'pf-stripbar'); const fillB = el('b');
      fillB.style.width = (r.state === 'done' ? 100 : r.state === 'now' && r.amount > 0 ? Math.max(0, Math.min(100, ((r.done || 0) / r.amount) * 100)) : 0) + '%';
      bar.appendChild(fillB); c.appendChild(bar);
      c.appendChild(el('span', 'pf-s', `${i + 1}회 · ${md(r.date)}`));
      const approx = est != null && (r.state === 'plan' || r.state === 'now' || r.state === 'first') ? '약 ' : '';
      c.appendChild(el('strong', null, r.state === 'missed' ? '안 삼' : r.state === 'done' ? `${usd(r.amount)} 삼` : r.amount == null ? '—'
        : nowLeft ? approx + usd(leftNow) + (r.done > 0 ? ' 남음' : '') : approx + usd(r.amount) + (r.state === 'plan' ? ' 예정' : '')));
      if (r.state === 'done' && r.left > 0) c.appendChild(el('span', 'pf-s', `남음 ${usd(r.left)}`));   // 다 못 쓴 돈(사용자 요청 2026-11-17)은 아래 작은 글씨로
      if (r.state === 'first') c.classList.add('pf-strip-now');
      c.title = TXT[r.state] + (r.state === 'done' && r.left != null ? ` · 몫 ${usd(r.share)} 중 ${usd(r.amount)} 삼 · 남은 ${usd(r.left)}는 다음 회차로` : '') + (nowLeft ? ` · 몫 ${usd(r.amount)}` + (r.done > 0 ? ` 중 ${usd(r.done)} 삼` : '') : '');   // 띠 아래 문장은 뺐다(사용자 결정 2026-11-10) — 상태는 색, 자세한 건 마우스를 올리면
      row.appendChild(c);
    });
    strip.appendChild(row);
    // 띠 아래 안내 문장(회차 외 매수·어림값 설명)도 뺐다(사용자 결정 2026-11-10)
  };
  money.after(strip);

  if (!mv) {
    box.appendChild(el('p', 'pf-note', args.waiting ? `이번 달 점검(${md(args.checkDay)}) 결정이 오면 이 돈으로 구매 후보를 확정합니다.` : `${md(args.checkDay)} 점검일에 이 돈으로 구매 후보를 확정합니다.`));
    // 점검 전: 회차는 점검일부터 매주 4회(예정), 이번 주 칸은 1회차 금액(예상)
    const S0 = cal().sessions, plus = (d, n) => new Date(Date.parse(d + 'T12:00:00Z') + n * 864e5).toISOString().slice(0, 10);
    const pdates = args.checkDay ? [0, 1, 2, 3].map((k) => S0.find((d) => d >= plus(args.checkDay, 7 * k))).filter(Boolean) : [];
    const pv = args.preview ? previewSection(args, box, month, budget, pdates.length || 4) : null;   // 회차 수를 띠 칸 수와 맞춘다(dr r3)
    fillCells({ plan: pv?.plan ?? null, week: pv?.week ?? null, weekLabel: `${pdates[0] ? md(pdates[0]) + ' ' : ''}1회차 매수(예상)`, weekNote: pv ? pv.note : '점검 뒤 확정', future: pv ? pv.future : null, dates: pdates, next: pdates[0] || null, pending: !!pv && pv.note === '종목·방법을 고르세요', preview: true });
    return box;
  }
  const { plan } = mv;
  const nowBought = mv.next && !mv.demo ? Object.fromEntries([...monthBuys(model.trades, month, today, mv.next.date)].map(([t, b]) => [t, b.amount])) : {};   // 이번 회차에 산 돈(회차 금액 고정용)
  // 주간 확인에서 ↑로 올린 종목(사용자 결정 2026-11-09): 그달만 구매 후보 뒤에 더한다. 상한(원칙 3)은 막지 않고 체크가 넘으면 알린다(원칙 7)
  // ↓로 내린 점검일 후보(사용자 결정 2026-11-09): 그달만 구매 후보에서 빼고 주간 확인으로 보낸다(↑로 되돌림)
  const kiwoom = month >= KIWOOM_FROM && !mv.demo;
  const active = plan.rounds.filter((r) => !r.dropped);   // 다음 점검일 뒤로 밀린 회차는 빼고 센다
  const wMonth = (plan.checkDate || plan.decisionDate || month).slice(0, 7);
  // 새 기준(2026-12-11): 회차마다 그 회차 기록(주문일 앞 마지막 완전한 기록)에서 지금 판정이 살 단계이고 새 기준이 "해당"인 종목이 통과다.
  // 그 날짜의 새 기준 기록이 없으면 null(그 회차는 판정 몫을 나누지 않는다)
  const recsAll = model.records || [];
  // 묵음은 주문일 기준으로 본다(주문일 전에 열면 오늘) — 이번 회차와 지난 회차 재현이 같은 날짜를 쓴다(dr r1)
  const failWhy = (rec, day, d, m) => roundFailWhy(rec, day, d, m, today);
  // 그 회차의 구매 후보(사용자 결정 2026-12-12): 그 회차 기록의 카드 가운데 둘 다 통과하고 그 기록에서 시총 200위 안인 종목(원칙 3) — 판정이 싼 순서 → 점수 순
  const candsOf = (d, m) => roundCands(model, d, m, today);
  const curI = mv.next ? active.indexOf(mv.next) : -1;
  // 새 기준을 처음 쓰는 회차(NEWRULE_FIRST_ROUND) 앞 회차는 예전 계산 그대로다(dr r4) — 그 회차들에서 산 돈은 뒤 회차의 poolPlan이 buys로 뺀다
  const preNew = !!mv.next && mv.next.date < NEWRULE_FIRST_ROUND;
  // 새 기준 매수(2026-12-11 사용자 결정): 키움 묶음 화면의 진행 중 회차에서만 쓴다. 현금 기준 한도를 쓰는 달은 예전 계산 그대로이고, 회차가 끝난 새 기준 달은 아래 nrEnd가 맡는다.
  // 업종 먼저 나누기는 새 기준 회차에서 잠근다(사용자 결정 2026-12-12 — 켜면 예전 후보·예전 계산으로 돌아가 다른 종목을 사게 되던 것. 새 기준 후보 안의 업종 나누기는 따로 만든다)
  const newRule = kiwoom && !ct && month >= NEWRULE_FROM && curI >= 0 && !preNew;
  // 새 기준 달의 회차가 모두 끝난 뒤(dr r1): 예전 후보 화면으로 돌아가지 않고 다음 달로 넘어가는 돈만 보인다 — 다음 달 재현(freshOf)과 같은 계산
  const nrEnd = kiwoom && !ct && month >= NEWRULE_FROM && !mv.next && active.length > 0 && !(active[active.length - 1].date < NEWRULE_FIRST_ROUND);
  const rr = newRule ? roundRecord(recsAll, mv.next.date) : null;   // 이번 회차 기록(판정과 새 기준을 같은 날짜로 본다)
  const rDay = newRule ? roundRevised(model.revised, rr, mv.next.date) : null;
  const unp = newRule || nrEnd ? model.unpicks?.[month] || [] : [];   // 이번 달에 체크를 푼 종목
  const candNow = newRule ? candsOf(mv.next.date, wMonth) || [] : [];
  const dem0 = (mv.demo ? [] : model.demoted?.[month] || []).filter((t) => plan.candidates.includes(t));
  const pro0 = (mv.demo ? [] : model.promoted?.[month] || []).filter((t) => !plan.candidates.includes(t));
  const cands0 = [...plan.candidates.filter((t) => !dem0.includes(t)), ...pro0];   // 예전 방식의 후보(점검일 후보 − 내린 종목 + 올린 종목)
  const demoted = newRule ? [] : dem0, promoted = newRule ? [] : pro0;
  const base = newRule ? candNow : plan.candidates.filter((t) => !demoted.includes(t));
  const cands = [...base, ...promoted];
  if (!cands.length && !newRule && !nrEnd) { const act0 = plan.rounds.filter((r) => !r.dropped); fillCells({ week: null, weekLabel: '이번 주 매수', weekNote: '후보 없음', future: null, dates: act0.map((r) => r.date), next: mv.next ? mv.next.date : null }); box.appendChild(el('p', 'pf-note', '이번 달 원칙 1·6을 통과한 구매 후보가 없습니다.')); freshSection(args, box, plan, bought); return box; }

  // 2) 나누는 방법(기본값 없음 — 다시 누르면 끈다)
  // 키움 1주 단위·균등 고정·적립은 KIWOOM_FROM 달 계획부터(시연 달 제외)
  const method = kiwoom ? 'equal' : buyMethod;
  const rounds = active.length || 1;
  const roundsLeft = mv.next ? active.filter((r) => r.date >= mv.next.date).length : 0;
  const nextIdx = mv.next ? plan.rounds.indexOf(mv.next) + 1 : 0;   // 밀린(dropped) 회차는 늘 끝쪽이라 번호와 남은 회차가 어긋나지 않는다
  const mh = el('div', 'pf-buysechead');
  mh.appendChild(el('span', 'pf-buylabel', '나누는 방법'));
  const tiers = Object.fromEntries(cands.map((t) => [t, newRule ? rr?.cards?.[t]?.tier ?? null : promoted.includes(t) ? tierOf(t) : planTier(t)]));   // 올린 종목은 점검일 판정이 없어 지금 판정
  const weights = tierWeights(wMonth);
  const wText = Object.values(weights).join(':');
  const picked0 = ((mv.demo ? demoPicks : model.picks?.[month]) || []).filter((t) => cands0.includes(t));   // 예전 방식의 체크(넘어온 적립을 가리는 데도 쓴다)
  const picked = newRule ? candNow.filter((t) => !unp.includes(t)) : picked0;   // 새 기준 회차: 이번 회차 후보 가운데 체크를 풀지 않은 종목
  const ordRec = (model.records || []).find((r) => r.session === (plan.pickRecord || plan.record));
  const ordered = ordRec ? pickTop(base, ordRec, { max: Infinity, rankMax: Infinity }) : [];
  const shownCands = newRule ? candNow : [...ordered, ...byCap(base.filter((t) => !ordered.includes(t)), model.caps || {}), ...promoted].filter((t) => !mv.next || nowBuyable(t) || bought.has(t));
  const hiddenN = cands.length - shownCands.length;
  const hiddenPicked = picked.filter((t) => !shownCands.includes(t));
  // 업종 먼저 나누기: 묶음 키와 순위(화면에 보이는 순서 + 숨겨진 체크 종목)를 모든 계산에 똑같이 넘긴다
  const sectorOn = buySector && !newRule, gOf = sectorOn ? buyGroup : null, gOrder = sectorOn ? byCap([...shownCands, ...hiddenPicked], model.caps || {}) : null;   // 업종 안 순위 = 시총 큰 순(2026-11-19)
  // 적립(DESIGN E-1 1·2): 지난달 고르고 한 푼도 안 산 종목의 남은 몫. 처음 체크를 저장하거나 주문을 내보낼 때 지난달 값을 한 번 적어 두고(trades.earmark.<달>),
  // 그 뒤로는 다시 계산하지 않는다. 쓰는 값 = 적어 둔 값 가운데 지금 체크한 종목 → 잔금·한도 안으로 줄인 E*. 현금 기준 한도(ct)에서는 쓰지 않는다
  const pm = prevMonth(month);
  let em = null;
  if (kiwoom && !ct) {
    const soldOf = (m) => monthSells(model.trades, m, today, args.income);
    const carryOf = (m) => carryIn(m, args.startMonth, { net: netOf, sold: soldOf, spent: spentOf });
    const stored = model.earmark?.[month] || null, open = autoOpen(model.autoLog, pm);
    const amts = (m) => Object.fromEntries(Object.entries(m || {}).filter(([, v]) => v?.amt > 0).map(([t, v]) => [t, v.amt]));
    // freshOf(m): m달에 넘어올 적립 후보 = 지난달(p) 체크 종목 가운데 p달에 한 푼도 안 산 종목의 남은 몫(p달 적립 포함, 균등·회차 끝 기준).
    // p달 적립은 적어 둔 값이 있으면 그것을, 없으면(그달 체크 저장·내보내기가 한 번도 없었던 달) 같은 식으로 거슬러 구한다(dr r14) — EARMARK_FROM에서 멈춘다
    let planMiss = false;   // 재현에 쓴 달 가운데 계획(회차 날짜)을 찾지 못한 새 기준 달이 있다(dr r4) — 적립을 확정하지 않는다
    const planOf = (p) => (mv.scenario?.months || []).find((x) => x.rounds?.[0]?.date?.slice(0, 7) === p) || null;
    const freshMemo = new Map();
    const freshOf = (m) => {
      if (freshMemo.has(m)) return freshMemo.get(m);
      const p = prevMonth(m), pp = p >= EARMARK_FROM ? model.picks?.[p] || [] : [];
      let out = {};
      if (p >= NEWRULE_FROM) {
        // 새 기준 달(2026-12-11): 회차가 끝났을 때 종목별로 쌓여 있던 돈, SPY 적립, 나누지 못한 판정 공동 몫이 그대로 넘어온다.
        // 다음 달에 종목에 쌓인 돈은 그 종목 앞 적립으로(통과하지 못하면 회차에서 거둔다), 판정 공동 몫은 released로 반으로 나누지 않고 판정 몫에 더해진다
        const pG = Math.max(0, Math.round((netOf(p) + soldOf(prevMonth(p)) + carryOf(p)) * 100) / 100);
        // 그달 화면의 snap과 같은 고르기(dr r2): 적어 둔 값 → 그 전달 자동 주문이 아직 열려 있으면 비움 → 다시 계산
        const pS = model.earmark?.[p] ? amts(model.earmark[p]) : autoOpen(model.autoLog, prevMonth(p)).length ? {} : freshOf(p);
        // 새 기준 달은 넘어온 적립을 예전 체크로 가리지 않는다(dr r1 — 그달 화면과 같은 입력. 통과하지 못한 종목의 적립은 회차에서 거둔다)
        const pE = earmarkCap(pS, carryOf(p), pG);
        // 회차 날짜와 판정 달은 그달 화면이 쓴 계획에서 읽는다(밀린 회차 제외) — 계획이 없을 때만 달력으로 구한다(dr r2)
        const pPlan = planOf(p);
        if (!pPlan) planMiss = true;
        const pR = pPlan ? pPlan.rounds.filter((r) => !r.dropped).map((r) => r.date) : monthRounds(p);
        const pW = pPlan ? (pPlan.checkDate || pPlan.decisionDate || p).slice(0, 7) : p;
        // 그달 화면과 같은 입력(2026-12-12): 회차마다의 구매 후보에서 그달 체크를 푼 종목을 뺀 통과 목록, 넘어온 적립은 모두 종목 앞에, 판정 공동 몫만 released
        const pU = model.unpicks?.[p] || [];
        const pPass = pR.map((d) => { const x = candsOf(d, pW); return x && x.filter((t) => !pU.includes(t)); });
        const pPiles = Object.fromEntries(Object.entries(pE).filter(([t]) => t !== SPY_TICKER && t !== POOL_KEY));
        const c = poolPlan({ picked: [...new Set([...pPass.flatMap((x) => x || []), ...Object.keys(pPiles)])], budget: pG, piles: pPiles, spyPile: pE[SPY_TICKER] || 0,
          released: pE[POOL_KEY] || 0, rounds: pR, cur: pR.length,
          pass: pPass, buys: monthBuyRows(model.trades, p, today) }).carry;
        out = { ...c.piles, ...(c.spy > 0 ? { [SPY_TICKER]: c.spy } : {}), ...(c.pool > 0 ? { [POOL_KEY]: c.pool } : {}) };
      } else if (pp.length) {
        const pb = Object.fromEntries([...monthBuys(model.trades, p, today)].map(([t, x]) => [t, x.amount]));
        const pG = Math.max(0, Math.round((netOf(p) + soldOf(prevMonth(p)) + carryOf(p)) * 100) / 100);
        const pS = model.earmark?.[p] ? amts(model.earmark[p]) : freshOf(p);
        const pE = earmarkCap(Object.fromEntries(Object.entries(pS).filter(([t]) => pp.includes(t))), carryOf(p), pG);
        const pr = buyPlan({ cands: pp, picked: pp, budget: pG, spent: spentOf(p), bought: pb, rounds: 4, roundsLeft: 0, earmark: pE }).rest.equal || {};
        out = earmarkOf({ prevPicked: pp, prevRest: pr, prevBought: pb, picked: pp });
      }
      freshMemo.set(m, out);
      return out;
    };
    const fresh = freshOf(month);
    // 새 기준 파일을 받지 못한 채로 구한 적립은 확정하지 않는다(다음에 열면 다시 계산, dr r2)
    // 같은 까닭으로(dr r3): 새 기준 파일이 하나도 없거나, 지난달 계획(회차 날짜)을 찾지 못했거나, 지난달 마지막 회차의 주문일 장이 아직 열리지 않았으면 확정하지 않는다
    const pmPlan = pm >= NEWRULE_FROM ? planOf(pm) : null, pmLast = pmPlan ? pmPlan.rounds.filter((r) => !r.dropped).map((r) => r.date).pop() : null;
    const revBad = pm >= NEWRULE_FROM && ((model.revisedMissing || []).length > 0 || !Object.keys(model.revised || {}).length || !pmPlan || planMiss
      || (!!pmLast && (model.now ?? Date.now()) < openUtcMs(orderDay(pmLast))));
    const snap = stored ? amts(stored) : open.length ? {} : fresh;
    const patch = !stored && !open.length && !revBad ? Object.fromEntries(Object.entries(fresh).map(([t, a]) => [t, { amt: a, from: pm, computedAt: new Date(model.now ?? Date.now()).toISOString(), engineVersion: ENGINE_VERSION }])) : undefined;
    // 새 기준 달에서 넘어온 것(pm이 새 기준 달)이거나 이번 달이 새 기준 계산을 쓰면(dr r1) 예전 체크로 가리지 않고 모두 함께 상한을 잰다 — 새 기준 회차는 아래에서 종목 앞 적립으로 넣고 통과하지 못하면 거둔다
    const fromNew = pm >= NEWRULE_FROM;
    const starAll = earmarkCap(Object.fromEntries(Object.entries(snap).filter(([t]) => fromNew || newRule || nrEnd || picked0.includes(t))), carry, budget);
    em = { all: starAll, stored, open, fresh, patch, amts, revBad, drift: !!stored && canon(amts(stored)) !== canon(fresh),
      star: Object.fromEntries(Object.entries(starAll).filter(([t]) => picked0.includes(t))), spy: starAll[SPY_TICKER] || 0,
      released: Math.round(Object.entries(starAll).filter(([t]) => t !== SPY_TICKER && !picked0.includes(t)).reduce((a, [, v]) => a + Math.round(v * 100), 0)) / 100 };
  }
  // 가격이 없으면 1주 값을 모른다 → 키움 달에는 사지 않는다(NO_PRICE: 닿을 수 없는 최소 주문, dr r14). 화면에는 '가격 없음'으로
  const minPx = (t) => (minOf && minOf[t] < NO_PRICE ? minOf[t] : null);
  const minOf = kiwoom ? Object.fromEntries(cands.map((t) => [t, minOrderOf(close(t), KIWOOM_FEE) ?? NO_PRICE])) : null;
  const planArgs = { cands, budget, spent, bought: Object.fromEntries([...bought].map(([t, b]) => [t, b.amount])), boughtNow: nowBought, tiers, caps: model.caps || {}, rounds, roundsLeft, weights, minOrder: MIN_ORDER, minOf, earmark: em ? em.star : null, unitOf: kiwoom ? Object.fromEntries(cands.map((t) => [t, minOrderOf(close(t), KIWOOM_FEE, 0)])) : null };
  // 새 기준 회차의 계산 입력(2026-12-12): 통과 목록은 회차마다 그 회차의 구매 후보(둘 다 통과 · 200위 안)에서 체크를 푼 종목을 뺀 것.
  // 넘어온 적립은 종목을 가리지 않고 모두 그 종목 앞에 둔다 — 후보가 아니거나 체크를 푼 종목의 돈은 기록이 있는 첫 회차에 거둬 통과한 종목끼리 나눈다.
  // 넘어온 판정 공동 몫(_POOL)만 released로 판정 몫에 더한다
  let selN = null, passN = null;
  if (newRule) {
    em.star = Object.fromEntries(Object.entries(em.all).filter(([t]) => t !== SPY_TICKER && t !== POOL_KEY));
    em.released = em.all[POOL_KEY] || 0;
    passN = active.slice(0, curI + 1).map((r, i) => { const c = i === curI ? (rDay ? candNow : null) : candsOf(r.date, wMonth); return c && c.filter((t) => !unp.includes(t)); });
    selN = [...new Set([...passN.flatMap((x) => x || []), ...Object.keys(em.star)])];
  }
  if (nrEnd) {
    const pilesE = Object.fromEntries(Object.entries(em.all).filter(([t]) => t !== SPY_TICKER && t !== POOL_KEY));
    const passE = active.map((r) => { const c = candsOf(r.date, wMonth); return c && c.filter((t) => !unp.includes(t)); });
    const cy = poolPlan({ picked: [...new Set([...passE.flatMap((x) => x || []), ...Object.keys(pilesE)])], budget, piles: pilesE, spyPile: em.all[SPY_TICKER] || 0, released: em.all[POOL_KEY] || 0,
      rounds: active.map((r) => r.date), cur: active.length, pass: passE, buys: monthBuyRows(model.trades, month, today) }).carry;
    fillCells({ week: null, weekLabel: '이번 주 매수', weekNote: '회차 끝', future: null, dates: active.map((r) => r.date), next: null });
    if (em.revBad || (model.revisedMissing || []).length) box.appendChild(el('p', 'pf-warn', '⚠ 새 기준 파일이나 지난달 기록이 다 갖춰지지 않았습니다. 아래 금액은 바뀔 수 있습니다 — 새로 고쳐 확인하세요.'));
    const ps = Object.entries(cy.piles).sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1));
    box.appendChild(el('p', 'pf-note', `이번 달 회차가 끝났습니다. 다음 달로 넘어가는 돈 — SPY 적립 ${usd(cy.spy)} · 판정 공동 몫 ${usd(cy.pool)}` + (ps.length ? ` · 종목 적립 ${ps.map(([t, v]) => `${t} ${usd(v)}`).join(', ')}` : '')
      + '. 종목 적립은 다음 달 회차에 통과하지 못하면 거둬 그 회차에 통과한 종목끼리 나눕니다. 구매 후보는 다음 달 회차마다 다시 정합니다.'));
    return box;
  }
  const nsOf = (t) => newState(rDay, t);
  const whyNot = newRule ? failWhy(rr, rDay, mv.next.date, wMonth) : () => null;
  const canBuy = newRule ? (t) => !!rDay && !whyNot(t) : nowBuyable;
  const spyU = newRule ? minOrderOf(close(SPY_TICKER), KIWOOM_FEE, 0) : null;
  const bp = newRule ? poolPlan({ picked: selN, budget, piles: em.star, spyPile: em.spy, released: em.released, rounds: active.map((r) => r.date), cur: curI,
    pass: passN,
    buys: monthBuyRows(model.trades, month, today), unitOf: planArgs.unitOf, minOf, spyUnit: spyU, spyMin: minOrderOf(close(SPY_TICKER), KIWOOM_FEE) ?? NO_PRICE })
    : method ? buyPlan({ ...planArgs, picked, groupOf: gOf, order: gOrder }) : null;
  // 체크 안 한 줄에도 '체크하면' 금액을 흐리게(사용자 결정 2026-10-25): 아무것도 안 골랐으면 전부 체크한 것으로, 골랐으면 그 종목을 더한 것으로 계산
  const hintPlans = new Map();
  const hint = (t, c) => {
    if (!method || !mv.next || !(budget > 0) || newRule) return null;
    const hp = picked.length ? [...picked, t] : cands, key = picked.length ? t : '*';
    if (!hintPlans.has(key)) hintPlans.set(key, buyPlan({ ...planArgs, picked: hp, groupOf: gOf, order: gOrder }));
    const r = hintPlans.get(key)?.todo[method]?.[t];
    return r > 0 ? `체크하면 ${shareTxt(r, c)}${usd(r)}` : null;
  };
  const nG = new Set(picked.map(buyGroup)).size;
  if (!kiwoom) mh.appendChild(el('span', 'pf-note', !method ? '아직 원칙으로 정하지 않음' : !mv.next ? '이번 달 회차 끝' + (kiwoom ? ' · 균등(원칙 3)' : '')
    : (sectorOn ? (nG ? `업종 ${nG}개에 똑같이 → ` : '') + `업종 안은 ${BUY_METHODS.find(([k]) => k === method)[1]} · 남은 회차 ${roundsLeft}회에 나눠 · 회차 안에서는 고정`
      : `(종목 달 몫 − 지난 회차까지 산 돈) ÷ 남은 회차 ${roundsLeft}회 · 회차 안에서는 고정`) + (bp?.capped[method] ? ' · 남은 돈에 맞춰 비례로 줄임' : '')
      + (method === 'cap' ? ' · 시총은 오늘 기준' : method === 'tier' ? ` · 무게는 점검일 판정 ${wText}` : '')
      + (kiwoom ? ' · 균등으로 고정(원칙 3) · 1주 값이 모이는 회차에 삼' : '')));
  if (kiwoom && sectorOn && month >= NEWRULE_FROM) box.appendChild(el('p', 'pf-warn', '⚠ 업종 먼저 나누기를 켜면 새 기준(둘 다 통과)과 SPY 절반 나누기가 적용되지 않습니다. 원칙 1대로 보려면 스위치를 끄세요.'));
  if (kiwoom && month >= NEWRULE_FROM && preNew) box.appendChild(el('p', 'pf-note', `새 기준(둘 다 통과한 종목만 · 절반은 SPY)은 ${md(NEWRULE_FIRST_ROUND)} 회차부터 적용합니다. 이번 회차는 예전 계산입니다.`));
  else if (kiwoom && !sectorOn && !!em && month >= NEWRULE_FROM && mv.next && !newRule) box.appendChild(el('p', 'pf-warn', '⚠ 이번 회차를 계획에서 찾지 못해 새 기준 계산을 쓰지 못했습니다. 아래 금액은 예전 계산입니다 — 주문 전에 새로 고쳐 확인하세요.'));
  if (em?.revBad || (newRule && (model.revisedMissing || []).length)) box.appendChild(el('p', 'pf-warn', (model.revisedMissing || []).length ? '⚠ 새 기준 파일 일부를 받지 못했습니다. "기록 없음"으로 보이는 회차가 실제와 다를 수 있습니다 — 새로 고친 뒤 주문하세요. 이 상태에서는 적립을 확정하지 않습니다.'
    : `⚠ ${+pm.slice(5)}월 회차 기록이 아직 다 갖춰지지 않아(새 기준 파일 없음, 그달 계획 없음, 또는 마지막 회차 주문일 전) 넘어올 적립을 확정하지 않습니다. 아래 적립 금액은 바뀔 수 있습니다.`));
  if (newRule) mh.lastChild.textContent = '절반은 SPY, 절반은 판정 종목(원칙 1) · 판정 몫은 회차마다 둘 다 통과한 종목(시총 200위 안)끼리 똑같이 · 1주 값이 모이는 회차에 삼';
  // 키움 달 묶음 화면(시안 A, 2026-11-30 사용자 결정): 살 종목 / 1주 값을 모으는 중 / 이번 달엔 못 삼 세 묶음을 먼저 보이고,
  // 체크 목록과 업종 스위치는 '종목 고르기' 접는 칸에 둔다. 업종 먼저 나누기를 켜면 예전 화면(업종 탭) 그대로다
  const modeA = kiwoom && !sectorOn && !!mv.next;
  const gA = el('div', 'pf-ka'), pickHost = modeA ? el('details', 'pf-kapick') : box;
  if (modeA) {
    box.appendChild(gA);
    pickHost.open = pickOpen || (!newRule && !picked.length);
    pickHost.appendChild(el('summary', null, `종목 고르기 · ${picked.length}개 선택됨`));
    pickHost.addEventListener('toggle', () => { pickOpen = pickHost.open; });
    box.appendChild(pickHost);
  } else box.appendChild(mh);
  const seg = el('div', 'pf-buyseg'); seg.setAttribute('role', 'group'); seg.setAttribute('aria-label', '나누는 방법');
  if (!kiwoom) for (const [k, t] of BUY_METHODS) {
    const btn = el('button', null, t); btn.type = 'button'; btn.setAttribute('aria-pressed', String(k === method)); btn.disabled = pickSaving;
    btn.addEventListener('click', () => {
      buyMethod = k === method ? null : k;
      try { if (buyMethod) localStorage.setItem('pf-buy-method', buyMethod); else localStorage.removeItem('pf-buy-method'); } catch (_) { /* 메모리 값으로 */ }
      const typed = amt.value; const nb = buyBox(args); box.replaceWith(nb);
      const ni = nb.querySelector('.pf-receiptadd input'); if (ni) ni.value = typed;   // 적던 입금액은 그대로
    });
    seg.appendChild(btn);
  }
  if (!kiwoom) box.appendChild(seg);
  const rebuild = () => { const typed = amt.value; const nb = buyBox(args); box.replaceWith(nb); const ni = nb.querySelector('.pf-receiptadd input'); if (ni) ni.value = typed; };
  const swRow = el('div', 'pf-sgrow');
  swRow.appendChild(sectorSwitch(rebuild));
  if (!newRule) pickHost.appendChild(swRow);   // 새 기준 회차에는 업종 먼저 나누기를 쓰지 않아 스위치를 그리지 않는다(2026-12-13 사용자 결정)

  // 3) 내 기준대로 구매 후보
  // 점검일 뒤 판정이 바뀌어 지금 살 단계가 아닌 후보(예: 적정)는 숨긴다(사용자 결정 2026-11-03). 판정이 돌아오면 다시 보이고,
  // 이번 달 이미 산 종목과 회차가 끝난 달은 그대로 둔다. 숨긴 종목의 체크는 저장할 때 지우지 않는다
  // 순서(2026-11-10 사용자 지적): 원칙 순서 — 고른 기록에서 판정이 싼 순서 → 카드 점수 순. 예전에는 시총 순이라 저평가 종목이 아래로 갔다
  const lh = el('div', 'pf-buysechead');
  const hidTxt = hiddenN ? ` · 지금 판정을 통과하지 못한 ${hiddenN}개 숨김` : '';
  if (newRule) {
    // 새 기준 회차의 구매 후보(사용자 결정 2026-12-12): 이번 회차 기록에서 지금 판정과 새 기준을 둘 다 통과하고 시총 200위 안인 종목만
    const offN = candNow.length - picked.length;
    lh.appendChild(el('span', 'pf-buylabel', `구매 후보 ${candNow.length}` + (offN ? ` · 체크 푼 ${offN}` : '')));
    const tags = el('span', 'pf-buytags');
    tags.title = '이번 회차 기록에서 지금 판정과 새 기준을 둘 다 통과하고 시총 200위 안인 종목입니다(원칙 1·3). 후보는 회차마다 다시 정합니다. 새로 통과한 종목은 체크된 채로 나오고, 체크를 푼 종목은 이번 달 동안 풀린 채로 둡니다.';
    tags.appendChild(el('span', 'pf-badge', '둘 다 통과 · 200위 안'));
    tags.appendChild(el('span', 'pf-badge', rr ? `${md(rr.session)} 기록` : '기록 없음'));
    lh.appendChild(tags);
  } else if (plan.passed != null && !mv.demo) {
    // 원칙 3 상한(2026-11-04): 제목에 고른 수와 200위 안 수, 기준·기록 날짜는 꼬리표로(사용자 결정 2026-11-05 — 긴 설명 줄 대신).
    // 2026-11-09: 통과 수(18)를 200위 안 수로 오해해 '5 / 18' 대신 '5 · 200위 안 N'으로 — 200위 안 수는 고른 그 기록으로 센다
    const pRec = (model.records || []).find((r) => r.session === (plan.pickRecord || plan.record));
    const inRange = pRec && plan.passedList ? pickTop(plan.passedList, pRec, { max: Infinity }).length : null;
    lh.appendChild(el('span', 'pf-buylabel', `구매 후보 ${shownCands.length}` + (promoted.length ? ` · 올림 ${promoted.length}` : '') + hidTxt));
    const tags = el('span', 'pf-buytags');
    tags.title = `원칙 1·6 통과 ${plan.passed}개 → 시총 200위 안 ${inRange ?? '?'}개 전부(원칙 3, 2026-11-09 상한 없앰) · 체크한 종목만 삽니다`;
    tags.appendChild(el('span', 'pf-badge', '200위 안 · 판정→점수'));
    tags.appendChild(el('span', 'pf-badge', `${md(plan.pickRecord || plan.record)} 기록${plan.pickProvisional ? ' · 미리 보기' : ''}`));
    lh.appendChild(tags);
  } else {
    lh.appendChild(el('span', 'pf-buylabel', `내 기준대로 구매 후보 ${shownCands.length}` + hidTxt));
    lh.appendChild(el('span', 'pf-note', mv.demo ? `시연 · ${md(plan.decisionDate)} 점검으로 보고 ${md(plan.record)} 첫 기록 판정 · 체크는 저장하지 않음`
      : `원칙 1·6 통과 · ${md(plan.decisionDate)} 점검 · 체크한 종목만 삽니다`));
  }
  pickHost.appendChild(lh);
  if (newRule && !candNow.length) pickHost.appendChild(el('p', 'pf-note', rDay ? '이번 회차에 둘 다 통과한 종목이 없습니다.' : '이번 회차의 새 기준 기록이 없어 후보를 정하지 못했습니다.'));
  const list = el('div', 'pf-buylist');
  const pickMsg = msgLine();
  const rowOf = new Map();
  // 저장하는 동안 목록 전체를 잠그고, 보낼 목록은 지금 화면의 체크 상태로 만든다(dr r1 — 연달아 누르면 앞 체크가 지워지던 문제)
  const bulkBtns = [];
  const saveBoxes = async () => {
    const boxes = [...list.querySelectorAll('input[type=checkbox]')];
    const nx = [...hiddenPicked, ...boxes.filter((c) => c.checked).map((c) => c.value)];
    // 새 기준 회차(2026-12-12): 체크를 푼 종목만 그달 몫으로 적어 둔다 — 새로 통과한 종목은 체크된 채로 나오고, 푼 종목은 후보에서 빠졌다 돌아와도 풀린 채다
    const offN = newRule ? [...unp.filter((t) => !candNow.includes(t)), ...boxes.filter((c) => !c.checked).map((c) => c.value)] : null;
    if (mv.demo) { demoPicks = nx; box.replaceWith(buyBox(args)); return; }   // 시연 달 체크는 저장하지 않고 화면에서만(dr)
    const segBtns = [...seg.querySelectorAll('button'), ...box.querySelectorAll('.pf-sgswitch'), ...bulkBtns];
    pickSaving = true; [...boxes, ...segBtns].forEach((c) => { c.disabled = true; });
    pickMsg.textContent = '저장 중…';
    try { await (newRule ? handlers.unpick?.(month, offN, em?.patch) : handlers.pick?.(month, nx, em?.patch)); pickMsg.textContent = ''; picked.splice(0, picked.length, ...nx); } catch (e) {
      boxes.forEach((c) => { c.checked = picked.includes(c.value); });
      pickMsg.textContent = e.message || '저장하지 못했습니다.';
    } finally {
      // 저장 중에 페이지가 다시 그려지면(실제 페이지는 저장 뒤 다시 불러와 그린 다음에야 끝난다) 잠긴 새 목록이 화면에 있다 —
      // 옛 요소와 지금 화면의 요소를 모두 푼다(dr r3)
      pickSaving = false;
      [...boxes, ...segBtns, ...document.querySelectorAll('.pf-buylist input[type=checkbox], .pf-buyseg button, .pf-sgswitch, .pf-bulk button')].forEach((c) => { c.disabled = !!c.dataset.locked; });
    }
  };
  // 전체 선택·전체 해제(2026-12-02 사용자 요청): 보이는 후보 전부를 한 번에 — 저장은 한 번. 숨긴 종목의 체크는 건드리지 않는다
  if (shownCands.length > 1) {
    const bulk = el('span', 'pf-bulk');
    for (const [txt, val] of [['전체 선택', true], ['전체 해제', false]]) {
      const bb = el('button', 'pf-linkbtn', txt); bb.type = 'button'; bb.disabled = pickSaving;
      bb.addEventListener('click', () => {
        const boxes = [...list.querySelectorAll('input[type=checkbox]')];
        if (boxes.every((x) => x.checked === val)) return;
        boxes.forEach((x) => { x.checked = val; });
        saveBoxes();
      });
      bulkBtns.push(bb); bulk.appendChild(bb);
    }
    lh.insertBefore(bulk, lh.children[1] || null);
  }
  for (const [ri, t] of shownCands.entries()) {
    const on = picked.includes(t);
    const row = el('label', 'pf-buyrow' + (on ? ' pf-on' : ''));
    rowOf.set(t, row);
    const cb = el('input'); cb.type = 'checkbox'; cb.checked = on; cb.value = t; cb.disabled = pickSaving;
    cb.addEventListener('change', saveBoxes);
    row.appendChild(cb);
    const nm = el('span', 'pf-buyname');
    if (sectorOn) nm.appendChild(el('span', 'pf-sgrank', String(ri + 1)));   // 업종 안 시총 순위 — 묶음으로 배열할 때 다시 매긴다
    nm.appendChild(tickName(t));
    nm.appendChild(el('span', 'pf-chip ' + (TIER_CLS[tiers[t]] || 'pf-t-none'), tiers[t] || '판정 없음'));
    const now = tierOf(t);
    if (now && now !== tiers[t]) nm.appendChild(el('span', 'pf-note', `지금 ${now}`));
    if (promoted.includes(t)) nm.appendChild(el('span', 'pf-badge', '올림'));
    if (on && !sectorOn && em?.star[t] > 0) { const eb = el('span', 'pf-badge', `적립 ${usd0(em.star[t])}`); eb.title = `${+pm.slice(5)}월에 사지 못한 몫 ${usd(em.star[t])} — 이번 달 몫에 더해 1회차부터 씁니다`; nm.appendChild(eb); }
    const hq = args.held?.get(t) || 0, heldTxt = hq > 0 ? qty2(hq) + '주' : null;   // 보유 주식 수(소수 둘째 자리)
    if (heldTxt) nm.appendChild(el('span', 'pf-note pf-heldnote', '보유 ' + heldTxt));   // 금액과 붙어 읽히지 않게 이름 옆으로(2026-11-19 시안)
    row.appendChild(nm);
    const act = el('span', 'pf-buyact');
    const note = (x) => act.appendChild(el('span', 'pf-note', x));
    const c = close(t);
    if (!on) { /* 체크 안 한 줄: '체크하면 …' 금액을 빼고 보유 주식 수만(사용자 결정 2026-11-10) */ }
    else if (!mv.next) note('이번 달 회차 끝');
    else if (newRule && !canBuy(t)) note(`${whyNot(t) || '새 기준 기록 없음'} — 이번 회차 건너뜀`);
    else if (!newRule && !nowBuyable(t)) note(nowHold(t) ? `${HOLD_TEXT[nowHold(t)] || '데이터 문제'} — 보류(원칙 6)` : '지금 판정 통과 못 함 — 이번 회차 건너뜀(원칙 2)');
    else if (!bp) note('방법을 고르면 금액');
    else if (!(budget > 0)) note('쓸 돈 없음');
    else if (!bp.by[method]) note(method === 'cap' ? '시총 없는 종목이 있음' : !hasRec ? '점검일 기록이 없어 판정 가중을 못 씀' : '무게 밖 판정이 있음(초저평가~적정만)');
    else {
      const r = bp.todo[method][t], fix = bp.round[method][t], got = nowBought[t] || 0;
      if (got > 0 && fix > 0) note(`${usd(got)} 삼`);   // 이번 회차에 이미 삼 — 남은 몇 센트는 살 수 없던 몫(사용자 결정 2026-11-10), 보유 수는 이름 옆
      else if (modeA && (bp.skip[method]?.[t] || r > 0)) { /* 금액은 위 묶음에서 보여 준다 */ }
      else if (bp.skip[method]?.[t]) {
        // 남은 몫 전체가 최소 주문(1주 값) 미만이고 이번 달 한 푼도 안 샀으면 다음 달 적립 후보(키움 달만)
        const sk = { ...bp.skip[method][t], cand: !!em && !sectorOn && bp.skip[method][t].kind === 'month' && !(bought.get(t)?.amount > 0) };
        const sn = el('span', 'pf-note pf-skipnote', skipTxt(sk)); sn.dataset.amt = usd(sk.amt); act.appendChild(sn); row.dataset.skip = sk.kind; if (sk.cand) row.dataset.cand = '1';
      }   // 최소 주문 미만(2026-11-18) — 아래 묶음으로
      else if (!(r > 0) && sectorOn && bp.why[method]?.[t] === 'done') note('달 몫을 다 샀음');
      else if (!(r > 0) && sectorOn && bp.why[method]?.[t] === 'group') { note('업종 몫이 참'); row.dataset.full = '1'; }
      else if (!(r > 0)) note(bp.rest[method][t] > 0 ? '회차 몫 1센트 미만' : leftUsd <= 0 || bp.capped[method] ? '남은 돈 없음' : '달 몫을 다 샀음');
      else if (c == null) note(`${usd(r)} · 가격 없음`);
      else if (Math.floor((r / c) * 1e4) <= 0) note(`${usd(r)} · 0.0001주 미만`);
      else {
        const amtBox = el('span', 'pf-buyamt');
        amtBox.appendChild(el('strong', null, usd(r) + (got > 0 ? ' 남음' : '')));
        act.appendChild(amtBox);
        if (!mv.demo) {   // 시연 달은 보여 주기만
          const go = el('button', 'pf-btn pf-btn-quiet', '기록'); go.type = 'button';
          go.title = '이 금액으로 매수 기록 창을 엽니다(예상 수량은 최근 종가로 계산, 체결 뒤 실제 값으로 고치세요)';
          go.addEventListener('click', (e) => { e.preventDefault(); dlg.open(t, { qty: Math.floor((r / c) * 1e4) / 1e4, price: c }); });
          act.appendChild(go);
        }
      }
    }
    // ↓ 그달 구매 후보에서 내리기 — 줄 맨 오른쪽(시안 2026-11-09)
    if (!mv.demo && !newRule) act.appendChild(promoted.includes(t) ? moveBtn('down', `${t} 주간 확인으로 내리기`, promoted.filter((x) => x !== t), args, month, pickMsg)
      : moveBtn('down', `${t} 이번 달 구매 후보에서 빼기(주간 확인으로)`, [...demoted, t], args, month, pickMsg, 'demoted'));
    row.appendChild(act);
    list.appendChild(row);
  }
  // 건너뛰는 종목(최소 주문 미만)은 목록 아래 한 묶음으로 — 같은 문구가 줄마다 섞여 반복되지 않게(2026-11-19 시안). 체크 칸은 그대로 list 안
  const skipped = sectorOn ? [] : [...list.children].filter((r) => r.dataset.skip);   // 켠 상태에서는 묶음 제목이 대신 알린다
  if (skipped.length) {
    const allMonth = skipped.every((r) => r.dataset.skip === 'month');
    const sh = el('div', 'pf-skiphead');
    const allCand = allMonth && skipped.every((r) => r.dataset.cand);
    const mixedK = kiwoom && !allMonth && skipped.some((r) => r.dataset.skip === 'month');   // 다음 회차로 갈 것과 이번 달엔 못 살 것이 섞임
    sh.appendChild(el('strong', null, `${allCand ? '적립 후보로' : allMonth ? '다음 달로' : mixedK ? '이번 회차 건너뜀' : '다음 회차로'} ${skipped.length}`));
    sh.appendChild(el('span', 'pf-note', kiwoom ? `이번 금액이 최소 주문($${MIN_ORDER}·1주 값) 미만` : `이번 금액이 $${MIN_ORDER} 미만`));
    list.appendChild(sh);
    // 까닭은 묶음 제목에 한 번만 — 줄에는 금액만(묶음 안에 '다음 달로'가 섞였으면 그 줄에만 붙인다)
    for (const r of skipped) { const sn = r.querySelector('.pf-skipnote'); if (sn) sn.textContent = sn.dataset.amt + (r.dataset.cand && !allCand ? ' · 적립 후보로' : r.dataset.skip === 'month' && !allMonth ? ' · 다음 달로' : mixedK ? ' · 다음 회차로' : ''); list.appendChild(r); }
  }
  // 칸 2: 체크한 종목 가운데 이번 회차에 살 수 있는 종목의 회차 금액 합(체크·방법을 바꾸면 바로 바뀜), 앞으로 = 남은 몫 합
  const ok = bp && bp.round[method] && mv.next ? picked.filter((t) => canBuy(t)) : [];
  if (sectorOn) {
    // 업종 탭(2026-11-19): [전체] + 묶음. 줄은 모두 list 안에 두고 묶음 순서로 다시 배열, 탭에 따라 클래스로 감춘다(hidden 속성은 .pf-buyrow의 display에 진다)
    const sp = bp && bp.todo[method] && mv.next ? { todo: bp.todo[method], groups: bp.groups[method] } : null;
    const tabsData = sectorTabs({ shown: shownCands, picked: [...new Set([...picked, ...hiddenPicked])], ok, groupOf: buyGroup, plan: sp });
    const live = tabsData.filter((g) => g.shownN > 0);
    if (secTab !== 'all' && !live.some((g) => g.key === secTab)) secTab = 'all';
    if (!picked.length) secAll = true;   // 체크가 하나도 없으면 고를 줄이 보여야 한다
    const tabs = el('div', 'pf-sgtabs'); tabs.setAttribute('role', 'group'); tabs.setAttribute('aria-label', '업종');
    const over = el('div', 'pf-sgover');
    const more = el('button', 'pf-sgmore'); more.type = 'button';
    const heads = new Map(), tabBtn = new Map(), tops = new Map();
    // 업종 시총 1위가 후보가 아니면(예: 고평가) 맨 위에 흐린 줄로 보여 주기만 한다(사용자 결정 2026-11-19) — 체크 칸·금액 없음, 계산에 안 들어감
    const allCards = Object.keys(model.lastCards || {}), capOf = model.caps || {};
    // 업종별 지금 보유 비율 = 그 업종 보유 금액(후보가 아닌 보유 종목 포함) ÷ 총자산(보유 막대와 같은 분모). 총자산을 모르면 안 보인다
    const holdBy = new Map(); for (const [t, v] of args.holdVal || []) if (v > 0) holdBy.set(buyGroup(t), (holdBy.get(buyGroup(t)) || 0) + v);
    const holdTxt = (k) => { if (!(args.total > 0) || !args.holdVal) return null; const x = ((holdBy.get(k) || 0) / args.total) * 100; return `보유 ${x > 0 && x < 1 ? '<1' : Math.round(x)}%`; };
    const sub = (g) => (g.shownN === 0 ? `숨김 ${g.hiddenN}종목` : `${g.shownN}종목`);   // 탭에는 종목 수만(사용자 결정 2026-11-19) — 금액은 [전체] 줄에
    const apply = () => {
      for (const [k, b] of tabBtn) b.setAttribute('aria-pressed', String(k === secTab));
      const all = secTab === 'all';
      over.classList.toggle('pf-sghide', !all); more.classList.toggle('pf-sghide', !all);
      more.setAttribute('aria-expanded', String(secAll)); more.lastChild.textContent = secAll ? '후보 접기' : '후보 모두 보기';
      for (const m of [heads, tops]) for (const [k, h] of m) h.classList.toggle('pf-sghide', all ? !secAll : k !== secTab);
      for (const [t, r] of rowOf) r.classList.toggle('pf-sghide', all ? !secAll : buyGroup(t) !== secTab);
    };
    const mkTab = (k, name, small, dead) => {
      const b = el('button', 'pf-sgtab'); b.type = 'button'; b.disabled = !!dead;
      b.appendChild(el('strong', null, name)); if (small) b.appendChild(el('small', null, small));
      b.addEventListener('click', () => { secTab = k; apply(); });
      tabBtn.set(k, b); tabs.appendChild(b);
    };
    mkTab('all', '전체', `${shownCands.length}종목`);
    const maxAmt = Math.max(0, ...tabsData.map((g) => g.amount || 0));
    for (const g of tabsData) {
      const name = groupLabel(g.key), mine = byCap(shownCands.filter((t) => buyGroup(t) === g.key), model.caps || {});   // 업종 안은 시총 큰 순
      mkTab(g.key, name, sub(g), g.shownN === 0);
      // [전체] 탭의 한 줄: 이름·종목, 막대(금액 ÷ 가장 큰 묶음), 금액, 업종 몫
      const row = el(g.shownN ? 'button' : 'div', 'pf-sgline'); if (g.shownN) { row.type = 'button'; row.addEventListener('click', () => { secTab = g.key; apply(); }); }
      const hd = el('span', 'pf-sglinehead');
      hd.appendChild(el('strong', null, name));
      if (holdTxt(g.key)) { const hp = el('span', 'pf-sghold', holdTxt(g.key)); hp.title = '지금 내 자산에서 이 업종이 차지하는 비율'; hd.appendChild(hp); }
      hd.appendChild(el('small', null, !g.shownN ? `숨김 ${g.hiddenN}종목` : g.key.startsWith('solo:') ? '' : mine.join(' · ')));
      // 금액이 0이면 까닭을 한마디로(건너뜀·업종 몫이 참), 체크가 없으면 —
      const sk0 = mine.map((t) => rowOf.get(t).dataset.skip).filter(Boolean), full0 = mine.some((t) => rowOf.get(t).dataset.full);
      if (g.amount > 0) hd.appendChild(el('b', null, usd(g.amount)));
      else if (g.amount != null) hd.appendChild(el('em', null, !(g.pickedN || g.hiddenN) ? '체크 없음' : sk0.length ? (sk0.every((x) => x === 'month') ? '다음 달로' : '다음 회차로') : full0 ? '업종 몫이 참' : '$0'));
      row.appendChild(hd);
      const tr = el('span', 'pf-sgtrack'); const fill = el('i'); fill.style.width = (maxAmt > 0 && g.amount > 0 ? Math.max(2, (g.amount / maxAmt) * 100) : 0) + '%'; tr.appendChild(fill); row.appendChild(tr);
      if (g.cap != null) row.title = `업종 몫 ${usd(g.cap)}(달 몫 ÷ 업종 수)`;
      over.appendChild(row);
      if (!g.shownN) continue;
      // 묶음 제목 + 그 묶음 줄(순위 순)
      const h = el('div', 'pf-sghead');
      h.appendChild(el('strong', null, name));
      if (holdTxt(g.key)) { const hp = el('span', 'pf-sghold', holdTxt(g.key)); hp.title = '지금 내 자산에서 이 업종이 차지하는 비율'; h.appendChild(hp); }
      const gi = sp?.groups?.find((x) => x.key === g.key);
      const sk = mine.map((t) => rowOf.get(t).dataset.skip).filter(Boolean);
      // 제목 옆 한 줄: 업종 몫과 이번 달 산 돈, 건너뛰는 종목 수(까닭은 여기 한 번만)
      if (g.cap != null) { const cp = el('span', 'pf-note', `업종 몫 ${usd(g.cap)}` + (gi && gi.bought > 0 ? ` 중 ${usd(gi.bought)} 삼` : '')); if (gi && gi.bought > 0) cp.title = '이번 달 이 업종에 산 돈(체크 안 한 같은 업종 매수 포함)'; h.appendChild(cp); }
      if (sk.length) h.appendChild(el('span', 'pf-note', `${sk.length}종목 $${MIN_ORDER} 미만 · ${sk.every((x) => x === 'month') ? '다음 달로' : '다음 회차로'}`));
      heads.set(g.key, h); list.appendChild(h);
      const top1 = g.key.startsWith('solo:') ? null : byCap(allCards.filter((t) => buyGroup(t) === g.key && capOf[t] > 0), capOf)[0];
      if (top1 && mine.includes(top1)) rowOf.get(top1).querySelector('.pf-buyname').appendChild(el('span', 'pf-badge', '시총 1위'));
      if (top1 && !mine.includes(top1)) {
        const tr = el('div', 'pf-buyrow pf-sgtop');
        tr.appendChild(el('span'));
        const tn = el('span', 'pf-buyname');
        tn.appendChild(tickName(top1));
        const tt = tierOf(top1);
        tn.appendChild(el('span', 'pf-chip ' + (TIER_CLS[tt] || 'pf-t-none'), tt || '판정 없음'));
        tn.appendChild(el('span', 'pf-badge', '시총 1위'));
        tr.appendChild(tn);
        const ta = el('span', 'pf-buyact'); ta.appendChild(el('span', 'pf-note', demoted.includes(top1) ? '내린 종목' : '지금 판정 통과 못 함'));
        tr.appendChild(ta);
        tr.title = `${name} 시총 1위 — 구매 후보가 아니라 보여 주기만 합니다`;
        tops.set(g.key, tr); list.appendChild(tr);
      }
      const mixed = sk.length && !sk.every((x) => x === sk[0]);
      for (const [mi, t] of mine.entries()) {
        const r = rowOf.get(t), sn = r.querySelector('.pf-skipnote'), rk = r.querySelector('.pf-sgrank');
        if (rk) { rk.textContent = String(mi + 1); rk.title = `${name} 후보 가운데 시총 ${mi + 1}위`; }
        if (sn) sn.textContent = sn.dataset.amt + (r.dataset.skip === 'month' && mixed ? ' · 다음 달로' : '');   // 까닭은 묶음 제목에 한 번만
        list.appendChild(r);
      }
    }
    more.appendChild(chevron('M5 3.5L8.5 7 5 10.5')); more.appendChild(el('span', null, ''));
    more.addEventListener('click', () => { secAll = !secAll; apply(); });
    apply();
    box.appendChild(tabs); box.appendChild(over); box.appendChild(more);
  }
  pickHost.appendChild(list);
  let shownA = null;   // 세 묶음에 나온 종목
  let buyA = [];   // 이번 회차에 살 종목(승인 문서의 금액 있는 줄)
  const apSlots = new Map();   // 승인 칸이 줄마다 '빼기'·주문 상태를 그릴 자리 {종목: {slot, row}}
  // 한눈에 화면(시안 B, 2026-12-13 사용자 결정): 새 기준 회차의 묶음 화면을 카드 둘로 — '이번 주 살 것'(살 줄 + 승인 칸)과 '모으는 중'(막대 + 접는 칸).
  // 배치만 바꾼다(금액·승인 문서는 그대로). 회차 띠·종목 고르기는 '모으는 중' 카드 아래 접는 칸으로 간다
  const B = newRule && modeA;
  const cardA = B ? el('section', 'pf-panel pf-bcard') : null, cardB = B ? el('section', 'pf-panel pf-bcard') : null;
  const estOf = new Map();   // '이번 주 살 것' 제목의 약 금액 = 줄마다 주식 수 × 1주 예상 비용(이번 주에서 뺀 줄은 세지 않는다 — 승인 버튼과 같은 합, dr r1)
  let s1Right = null, setEst = () => {};
  const brow = (t) => { const row = el('div', 'pf-brow'), k = el('span', 'pf-btk'); k.appendChild(t === SPY_TICKER ? el('strong', null, t) : tickName(t)); row.appendChild(k); return row; };
  const bqty = (row, big, small) => { const q = el('span', 'pf-bqty'); q.appendChild(document.createTextNode(big)); if (small) q.appendChild(el('span', 'pf-note', small)); row.appendChild(q); return q; };
  const bsave = (t, a, m, tip, tail) => {   // 모으는 중 한 줄: 종목 · 막대 · 모인 돈 / 1주 값
    const row = brow(t), bar = el('div', 'pf-kabar'), fill = el('i'); fill.style.width = Math.max(2, Math.min(100, m > 0 ? (a / m) * 100 : 0)) + '%'; bar.appendChild(fill); bar.setAttribute('aria-hidden', 'true'); row.appendChild(bar);
    row.appendChild(el('span', 'pf-note pf-bnum', `${usd0(a)} / ${m > 0 ? usd0(m) : '가격 없음'}` + (tail ? ` · ${tail}` : ''))); if (tip) row.title = tip; return row;
  };
  if (modeA) {
    const E = method, live = bp && bp.by[E] && budget > 0 ? picked.filter((t) => canBuy(t)) : [];
    const sk = bp?.skip[E] || {}, sc = bp?.sched[E] || {}, td = bp?.todo[E] || {};
    const left4 = active.filter((r) => r.date >= mv.next.date);
    const sec = (title, right) => { const x = el('section', 'pf-kasec'), h = el('div', 'pf-kahead'); h.appendChild(el('h4', null, title)); if (right) h.appendChild(el('span', 'pf-note', right)); x.appendChild(h); gA.appendChild(x); return x; };
    const nameOf = (t) => {
      const n = el('span', 'pf-buyname'); n.appendChild(tickName(t));
      const tr = newRule ? rr?.cards?.[t]?.tier : tiers[t];   // 새 기준 달은 이번 회차 기록의 판정(통과 여부를 가른 바로 그 값)
      n.appendChild(el('span', 'pf-chip ' + (TIER_CLS[tr] || 'pf-t-none'), tr || '판정 없음'));
      if (newRule) n.appendChild(el('span', 'pf-chip ' + (newPass(nsOf(t)) ? 'pf-t-low' : 'pf-t-none'), `새 기준 ${newLabel(nsOf(t))}`));
      else if (em?.star[t] > 0) { const eb = el('span', 'pf-badge', `적립 ${usd0(em.star[t])}`); eb.title = `${+pm.slice(5)}월에 사지 못한 몫 ${usd(em.star[t])} — 이번 달 몫에 더해 1회차부터 씁니다`; n.appendChild(eb); }
      return n;
    };
    const pair = (a, m) => { const x = el('span', 'pf-kapair'); x.appendChild(el('strong', null, usd0(a))); x.appendChild(el('span', 'pf-note', ` / ${m == null ? '가격 없음' : usd0(m)}`)); return x; };
    const done = live.filter((t) => nowBought[t] > 0), buy = live.filter((t) => !(nowBought[t] > 0) && td[t] > 0 && !sk[t]);
    const later = (t) => (sc[t] || []).findIndex((x, i) => i > 0 && x > 0);   // 1주 값이 모이는 뒤 회차(없으면 −1)
    const saving = live.filter((t) => sk[t] && minPx(t) != null && later(t) > 0), miss = live.filter((t) => sk[t] && minPx(t) != null && !(later(t) > 0));   // 가격 없는 종목은 아래 '해당 없음'으로
    shownA = new Set([...done, ...buy, ...saving, ...miss]); buyA = buy;
    const listShown = !(month >= CASH_FROM);   // 회차 띠가 살 종목을 보여 주는 달(fillCells의 listOn과 같은 조건)
    // 1) 이번 회차에 살 종목
    // 2026-12-04 시안: 이번 회차에 이미 산 종목과 뒤 회차에 살 종목은 회차 띠가 보여 준다 — 이 묶음은 지금 살 것이 있거나 안내할 말이 있을 때만
    const quiet = !buy.length && picked.length && budget > 0 && !(newRule && (bp.pool.noRecord || !bp.pool.passers.length));   // 새 기준: 통과 종목이 없거나 기록이 없으면 그 까닭을 이 묶음에 적는다
    s1Right = newRule ? (bp.pool.noRecord ? '새 기준 기록 없음' : !bp.pool.passers.length ? `이번 회차 판정 몫 ${usd0(bp.pool.pot)} · 통과한 종목 없음` : `이번 회차 판정 몫 ${usd0(bp.pool.pot)} · 통과 ${bp.pool.passers.length}종목에 똑같이 · 1주 단위`) : '균등 · 1주 단위' + (bp?.capped[E] ? ' · 남은 돈에 맞춰 줄임' : '');
    const s1 = B ? cardA : quiet ? el('section') : sec(`이번 회차에 살 종목${done.length + buy.length ? ' · ' + (done.length + buy.length) : ''}`, s1Right);
    if (newRule && bp.pool.noRecord) s1.appendChild(el('p', 'pf-warn', `⚠ 이번 회차 기록(${rr ? md(rr.session) : '없음'})에 새 기준 상태가 없어 판정 종목은 사지 않습니다. 몫은 다음 회차로 넘깁니다.`));
    else if (newRule && !bp.pool.passers.length) s1.appendChild(el('p', 'pf-note', (candNow.length ? '후보의 체크를 모두 풀었습니다.' : '둘 다 통과한 후보가 없습니다.') + ` 판정 몫 ${usd0(bp.spy.shift)}은 SPY로 갑니다.`));
    if (!done.length && !buy.length && !(newRule && (bp.pool.noRecord || !bp.pool.passers.length)) && (!B || !(budget > 0))) s1.appendChild(el('p', 'pf-note', !picked.length ? '아래에서 종목을 고르세요.' : !(budget > 0) ? '쓸 돈이 없습니다.' : '오늘은 1주 값이 모인 종목이 없습니다.'));
    for (const t of [...done, ...buy]) {
      if (B) {   // 시안 B 줄: 종목 · 주식 수 · 약 금액 · 기록 · 빼기 자리
        const row = brow(t);
        if (done.includes(t)) bqty(row, `${usd(nowBought[t])} 삼`);
        else {
          const c = close(t), m = minOrderOf(c, KIWOOM_FEE, 0), n = m ? Math.floor(Math.round(td[t] * 100) / Math.round(m * 100)) : 0;
          bqty(row, c == null ? '가격 없음' : `${n}주 `, c == null ? null : `약 ${usd0(n * m)}`).title = `모인 돈 ${usd(td[t])}`; if (c != null) estOf.set(t, n * m);
          if (c != null && n > 0) {
            const go = el('button', 'pf-btn pf-btn-quiet', '기록'); go.type = 'button'; go.title = '직접 산 경우 매수 기록 창을 엽니다(주문 프로그램으로 사면 체결이 자동으로 기록됩니다)';
            go.addEventListener('click', () => dlg.open(t, { qty: n, price: c })); row.appendChild(go);
          }
          const sl = el('span', 'pf-apslot'); row.appendChild(sl); apSlots.set(t, { slot: sl, row });
        }
        s1.appendChild(row); continue;
      }
      const row = el('div', 'pf-karow'); row.appendChild(nameOf(t));
      const act = el('span', 'pf-buyact');
      if (done.includes(t)) act.appendChild(el('span', 'pf-note', `${usd(nowBought[t])} 삼`));
      else {
        const c = close(t), m = minOrderOf(c, KIWOOM_FEE, 0), n = m ? Math.floor(Math.round(td[t] * 100) / Math.round(m * 100)) : 0;   // m = 1주 예상 비용($10 바닥 없이 — 싼 종목의 주식 수, dr r14)
        const ab = el('span', 'pf-buyamt'); ab.appendChild(el('strong', null, usd(td[t]))); ab.appendChild(el('span', 'pf-s', c == null ? '가격 없음' : `${n}주 · 약 ${usd0(n * m)}`)); act.appendChild(ab);
        if (c != null && n > 0) {
          const go = el('button', 'pf-btn pf-btn-quiet', '기록'); go.type = 'button'; go.title = '직접 산 경우 매수 기록 창을 엽니다(주문 프로그램으로 사면 체결이 자동으로 기록됩니다)';
          go.addEventListener('click', () => dlg.open(t, { qty: n, price: c })); act.appendChild(go);
        }
        if (newRule) { const sl = el('span', 'pf-apslot'); act.appendChild(sl); apSlots.set(t, { slot: sl, row }); }
      }
      row.appendChild(act); s1.appendChild(row);
    }
    // 2) 1주 값을 모으는 중: 이번 회차 금액 / 1주 값 막대와 살 수 있는 회차
    if (B) for (const t of saving) { const i = later(t), d = left4[i]?.date; cardB.appendChild(bsave(t, sk[t].amt, minPx(t), `${nextIdx + i}회차${d ? `(${md(d)})` : ''}에 1주 값이 모입니다`, `${nextIdx + i}회차${d ? ` ${md(d)}` : ''}`)); }
    else if (saving.length && (!listShown || newRule)) {   // 새 기준 달에는 통과했지만 모으는 중인 종목도 상태와 함께 보인다
      const s2 = sec(`1주 값을 모으는 중 · ${saving.length}`, '모인 돈 / 1주 값');
      for (const t of saving) {
        const row = el('div', 'pf-kasave'), top = el('div', 'pf-karow'); top.appendChild(nameOf(t)); top.appendChild(pair(sk[t].amt, minPx(t))); row.appendChild(top);
        const bar = el('div', 'pf-kabar'), fill = el('i'); fill.style.width = Math.max(2, Math.min(100, minPx(t) ? (sk[t].amt / minPx(t)) * 100 : 0)) + '%'; bar.appendChild(fill); row.appendChild(bar);
        const i = later(t), d = left4[i]?.date;
        row.appendChild(el('span', 'pf-note', `${nextIdx + i}회차${d ? `(${md(d)})` : ''}에 1주 값이 모입니다`));
        s2.appendChild(row);
      }
    }
    // 3) 이번 달엔 못 삼: 남은 몫 전체가 1주 값 미만. 이번 달 한 푼도 안 산 종목은 다음 달 적립 후보
    if (B) for (const t of miss) cardB.appendChild(bsave(t, sk[t].amt, minPx(t), `${usd0(Math.ceil(minPx(t) - sk[t].amt))} 모자람 — 이번 달에는 1주 값이 모이지 않습니다`, '이번 달엔 못 삼'));
    else if (miss.length) {
      const cand = (t) => !!em && (newRule || !(bought.get(t)?.amount > 0)), allC = miss.every(cand);
      const s3 = sec(`돈이 모자라 이번 달엔 못 사는 종목${allC ? ' → 다음 달 적립' : ''} · ${miss.length}`, '모인 돈 / 1주 값');
      for (const t of miss) {
        // 2026-12-04 시안: 모인 돈 막대와 모자란 돈(1주 값 − 모인 돈, 달러 올림)
        const row = el('div', 'pf-kashort'); const n = el('span', 'pf-buyname'); n.appendChild(tickName(t));
        if (!newRule && em?.star[t] > 0) n.appendChild(el('span', 'pf-badge', `적립 ${usd0(em.star[t])}`));
        if (!allC) n.appendChild(el('span', 'pf-note', cand(t) ? '다음 달 적립' : '일부 삼 · 다음 달 쓸 돈으로'));
        row.appendChild(n);
        const mid = el('div', 'pf-kashortmid'), bar = el('div', 'pf-kabar'), fill = el('i'); fill.style.width = Math.max(2, Math.min(100, (sk[t].amt / minPx(t)) * 100)) + '%'; bar.appendChild(fill); bar.setAttribute('aria-hidden', 'true');
        mid.appendChild(bar); mid.appendChild(el('span', 'pf-note', `${usd0(sk[t].amt)} / ${usd0(minPx(t))}`)); row.appendChild(mid);
        row.appendChild(el('span', 'pf-kaneed', `${usd0(Math.ceil(minPx(t) - sk[t].amt))} 모자람`)); s3.appendChild(row);
      }
      if (!kiwoom && miss.some(cand)) s3.appendChild(el('p', 'pf-note', '다음 달에도 고르면 모인 돈이 그 종목 몫으로 넘어갑니다(지난달 잔금 안에서). 돈을 더 넣으면 고른 종목에 똑같이 나뉘어 모자란 돈이 줄어듭니다.'));
    }
  }
  if (modeA && bp && bp.by[method] && budget > 0) {
    // 세 묶음 어디에도 없는 체크 종목(살 단계 아님·보류, 달 몫을 다 삼, 남은 돈 없음)도 한 줄로 알린다(dr r14)
    // 새 기준 달: 통과하지 못한 종목은 이 화면에 보이지 않는다(사용자 결정 2026-12-12)
    const rest = picked.filter((t) => !shownA.has(t) && !(newRule && !canBuy(t)));
    if (rest.length) {
      const x = el('section', 'pf-kasec'), h = el('div', 'pf-kahead'); h.appendChild(el('h4', null, `이번 회차 해당 없음 · ${rest.length}`)); x.appendChild(h);
      for (const t of rest) { const row = el('div', 'pf-karow pf-kamiss'); const n = el('span', 'pf-buyname'); n.appendChild(tickName(t));
        const kept = newRule ? bp.pool.piles[t] : em?.star[t]; if (kept > 0) n.appendChild(el('span', 'pf-badge', `${newRule ? '쌓인 돈' : '적립'} ${usd0(kept)}`)); row.appendChild(n);
        row.title = newRule && !canBuy(t) ? (whyNot(t) || '새 기준 기록 없음') : !newRule && !nowBuyable(t) ? (nowHold(t) ? '보류(원칙 6)' : '지금 판정 통과 못 함(원칙 2)') : minPx(t) == null ? '가격 없음 — 가격이 들어오면 다시 계산' : newRule ? '이번 회차에 살 돈 없음' : bp.rest[method][t] > 0 ? '이번 회차 몫 없음' : '달 몫을 다 샀거나 남은 돈 없음'; x.appendChild(row); }
      gA.appendChild(x);
    }
  }
  if (B && budget > 0) {
    // 시안 B: 이번 회차에 살 차례(또는 이미 삼)면 '이번 주 살 것'에, 아니면 '모으는 중'에 막대로
    const sp = bp.spy, li = sp.sched.findIndex((q, i) => i > 0 && q.n > 0), left4 = active.filter((r) => r.date >= mv.next.date);
    if (sp.bought > 0 || sp.n > 0) {
      const row = brow(SPY_TICKER);
      if (sp.bought > 0) bqty(row, `${usd(sp.bought)} 삼`);
      else { bqty(row, `${sp.n}주 `, `약 ${usd0(sp.n * sp.unit)}`).title = `모인 돈 ${usd(sp.pile)}`; estOf.set(SPY_TICKER, sp.n * sp.unit); const sl = el('span', 'pf-apslot'); row.appendChild(sl); apSlots.set(SPY_TICKER, { slot: sl, row }); }
      cardA.appendChild(row);
    } else cardB.appendChild(bsave(SPY_TICKER, sp.pile, sp.unit, !(sp.unit > 0) ? 'SPY 가격이 없어 살 차례를 정하지 못했습니다 — 가격이 들어오면 다시 계산'
      : li > 0 ? `${nextIdx + li}회차${left4[li] ? `(${md(left4[li].date)})` : ''}에 1주 값이 모입니다` : '이번 달에는 1주 값이 모이지 않습니다 — 모인 돈은 다음 달 SPY 적립으로 넘어갑니다', !(sp.unit > 0) ? null : li > 0 ? `${nextIdx + li}회차${left4[li] ? ` ${md(left4[li].date)}` : ''}` : '다음 달로'));
  } else if (modeA && newRule && budget > 0) {
    // SPY 줄(원칙 1·3, 2026-12-11): 그달 돈의 절반을 회차마다 쌓아 1주 값이 되면 산다. 둘 다 통과한 종목이 없는 회차의 판정 몫도 여기로 온다
    const sp = bp.spy, x = el('section', 'pf-kasec'), h = el('div', 'pf-kahead');
    h.appendChild(el('h4', null, 'SPY · 지수 ETF 몫')); h.appendChild(el('span', 'pf-note', `이번 회차 ${usd0(sp.pot)}${sp.shift > 0 ? ` + 판정 몫 ${usd0(sp.shift)}` : ''} · 모인 돈 / 1주 값`)); x.appendChild(h);
    const row = el('div', 'pf-kasave'), top = el('div', 'pf-karow'), n = el('span', 'pf-buyname'); n.appendChild(el('strong', null, SPY_TICKER)); top.appendChild(n);
    const pr = el('span', 'pf-kapair'); pr.appendChild(el('strong', null, usd0(sp.pile))); pr.appendChild(el('span', 'pf-note', ` / ${sp.unit > 0 ? usd0(sp.unit) : '가격 없음'}`)); top.appendChild(pr); row.appendChild(top);
    const bar = el('div', 'pf-kabar'), fill = el('i'); fill.style.width = Math.max(2, Math.min(100, sp.unit > 0 ? (sp.pile / sp.unit) * 100 : 0)) + '%'; bar.appendChild(fill); row.appendChild(bar);
    const li = sp.sched.findIndex((q, i) => i > 0 && q.n > 0), left4 = active.filter((r) => r.date >= mv.next.date);
    row.appendChild(el('span', 'pf-note', sp.bought > 0 ? `이번 회차에 ${usd(sp.bought)} 삼` : sp.n > 0 ? `이번 회차에 ${sp.n}주 살 차례 · 약 ${usd0(sp.n * sp.unit)}`
      : !(sp.unit > 0) ? 'SPY 가격이 없어 살 차례를 정하지 못했습니다 — 가격이 들어오면 다시 계산'
      : li > 0 ? `${nextIdx + li}회차${left4[li] ? `(${md(left4[li].date)})` : ''}에 1주 값이 모입니다` : '이번 달에는 1주 값이 모이지 않습니다 — 모인 돈은 다음 달 SPY 적립으로 넘어갑니다'));
    if (sp.n > 0 && !(sp.bought > 0)) { const sl = el('span', 'pf-apslot'); top.appendChild(sl); apSlots.set(SPY_TICKER, { slot: sl, row }); }
    x.appendChild(row); gA.appendChild(x);
  }
  if (B) {
    if (picked.length && bp && !bp.by[method]) cardA.appendChild(el('p', 'pf-warn', '⚠ 이번 회차 금액을 계산하지 못했습니다. 새로 고쳐 보세요.'));   // 숨긴 '이번 주 살 것' 칸에 적히던 까닭(dr r1)
    if (!cardA.querySelector('.pf-brow, p')) cardA.appendChild(el('p', 'pf-note', '이번 주에는 1주 값이 모인 종목이 없습니다.'));
    if (!cardB.querySelector('.pf-brow')) cardB.appendChild(el('p', 'pf-note', '모으는 중인 종목이 없습니다.'));
    const hA = el('div', 'pf-bhead'), tA = el('h3', null, '이번 주 살 것 '); const sA = el('small'); tA.appendChild(sA); hA.appendChild(tA); cardA.prepend(hA); if (s1Right) hA.title = s1Right;
    setEst = (out) => { let v = 0; for (const [t, a] of estOf) if (!out || !out.has(t)) v += a; sA.textContent = `${+month.slice(5)}월 ${nextIdx}회차(${md(mv.next.date)})` + (estOf.size ? ` · 약 ${usd0(v)}` : ''); };
    setEst(null);
    const hB = el('div', 'pf-bhead'), tB = el('h3', null, '모으는 중 '); tB.appendChild(el('small', null, '1주 값이 되면 삽니다')); hB.appendChild(tB); cardB.prepend(hB);
  }
  box.appendChild(pickMsg);
  if (em) {
    // 적립 경고 한 줄(있을 때만). 묶음 화면에서는 '확정 예정' 안내를 빼고 문제만 알린다
    const eTxt = em.open.length && !em.stored ? `${+pm.slice(5)}월 자동 주문 ${em.open.length}건이 끝나지 않아 적립을 정하지 못했습니다 — 주문 정리 먼저`
      : em.stored && em.drift ? '적립 기록이 지금 계산과 다릅니다(지난달 기록이 바뀜) — 적어 둔 값을 그대로 씁니다'
      : !modeA && !em.stored && Object.keys(em.fresh).filter((t) => t !== POOL_KEY && t !== SPY_TICKER).length ? `${+pm.slice(5)}월에 사지 못한 몫이 있습니다(${Object.keys(em.fresh).filter((t) => t !== POOL_KEY && t !== SPY_TICKER).join(' · ')}) — 체크를 저장하거나 주문을 내보낼 때 적립으로 확정` : null;
    if (eTxt) (B ? cardA : box).appendChild(el('p', 'pf-note pf-emnote', eTxt));
    // 이번 회차 주문 내보내기(kiwoom-trader DESIGN E-2 1): 주문 프로그램이 읽을 JSON 파일. 업종 먼저 나누기에서는 막는다
    if (mv.next && !(month >= NEWRULE_FROM && !preNew)) {   // 새 기준 회차는 주문 프로그램과 맞추기 전이라 내보내기 버튼을 그리지 않는다(2026-12-13 사용자 결정) — 앱에서 직접 주문
      const exRow = el('div', 'pf-exrow'), exMsg = msgLine();
      const seq = [...ordered, ...byCap(base.filter((t) => !ordered.includes(t)), model.caps || {}), ...promoted];   // 원칙 3 순서(판정 → 카드 점수)
      const C = (v) => Math.round((v || 0) * 100);
      const items = bp?.todo.equal ? picked.map((t) => ({ ticker: t, order: (seq.indexOf(t) + 1) || seq.length + 1, todoC: canBuy(t) && !(nowBought[t] > 0) && close(t) != null ? C(bp.todo.equal[t]) : 0,   // 이번 회차에 이미 산 종목·가격 없는 종목은 내보내지 않는다(화면과 같은 기준, dr r14)
        roundC: C(bp.round.equal[t]), restC: C(bp.rest.equal[t]),
        earmarkC: C(em.star[t]), pC: close(t) == null ? null : C(close(t)), minC: minPx(t) == null ? null : C(minPx(t)), tier: tierOf(t), tierDate: args.recDay || null, priceDate: args.recDay || null, buyable: !!canBuy(t) })).sort((a, b) => a.order - b.order) : [];
      const sumC = items.reduce((a, x) => a + x.todoC, 0), nOrd = items.filter((x) => x.todoC > 0).length;
      const no = sectorOn ? '업종 먼저 나누기를 끄면 주문을 내보낼 수 있습니다' : em.open.length ? '지난달 주문 정리 먼저' : null;
      const can = !no && sumC > 0;
      const eb = el('button', 'pf-btn' + (can ? '' : ' pf-btn-quiet'), can ? `주문 ${nOrd}건 내보내기 · ${usd0(sumC / 100)}` : no ? '주문 내보내기' : '오늘은 낼 주문이 없습니다'); eb.type = 'button';
      eb.disabled = !can;   // 체크 저장 중인지는 누를 때 본다(저장 중에 그려진 버튼이 꺼진 채 남지 않게, dr r16)
      exMsg.textContent = (em.open.length && !em.stored ? '' : no) || (can ? '파일을 내려받아 주문 프로그램에서 엽니다. 주문은 종목마다 승인해야 나갑니다.' : '');
      eb.addEventListener('click', async () => {
        eb.disabled = true; exMsg.textContent = '만드는 중…';
        try {
          if (pickSaving) throw new Error('체크를 저장하는 중입니다. 잠시 뒤 다시 누르세요.');
          // 오래 열어 둔 화면은 프로그램의 '같은 ET 날짜·3시간 안' 검사에 걸릴 파일만 만든다 — 미리 막는다(dr r15)
          const t0 = model.now ?? Date.now();
          if (Date.now() - t0 > 3 * 3600e3 || etDate(Date.now()) !== etDate(t0)) throw new Error('화면을 불러온 지 오래됐습니다. 새로 고친 뒤 내보내세요.');
          const picks0 = canon(model.picks?.[month] || []);
          if (!em.stored) {
            // 적립만 먼저 적는다(체크 목록은 다시 저장하지 않는다). 서버가 정한 값을 돌려받아, 이 화면의 계산과 다르면 파일을 만들지 않는다(dr r15)
            const got = await handlers.earmark?.(month, em.patch);
            if (!got) throw new Error('지난달 자동 주문이 끝나지 않아 적립을 정하지 못했습니다. 새로 고친 뒤 확인하세요.');
            if (canon(em.amts(got)) !== canon(em.amts(em.patch))) throw new Error('적립이 다른 값으로 이미 확정돼 있습니다. 새로 고친 뒤 다시 내보내세요.');
            em.stored = got;
            // 기다리는 사이 체크가 바뀌었으면 이 화면의 금액은 옛것이다(dr r16)
            if (pickSaving || canon(model.picks?.[month] || []) !== picks0) throw new Error('체크가 바뀌었습니다. 화면을 확인하고 다시 내보내세요.');
          }
          const doc = await orderExport({ now: model.now ?? Date.now(), month,   // 생성 시각 = 이 화면의 자료를 불러온 시각(오래 열어 둔 탭은 프로그램의 3시간 검사에 걸린다)
            round: nextIdx, rounds, fee: KIWOOM_FEE, engineVersion: ENGINE_VERSION, items,
            source: { deposits: model.allDeposits, ledger: model.ledger, entries: model.trades, picks: model.picks?.[month] || [], earmark: em.stored || em.patch || {} } });
          const name = `kiwoom-orders-${month}-r${nextIdx}.json`;
          const a = el('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify(doc, null, 1)], { type: 'application/json' })); a.download = name;
          document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
          exMsg.textContent = `내보냄: ${name} · ${nOrd}종목 · 합 ${usd(sumC / 100)} · ${new Date(t0 + 3 * 3600e3).toLocaleTimeString('ko-KR', { hour: '2-digit', minute: '2-digit' })}까지 프로그램에서 여세요`;
        } catch (e) { exMsg.textContent = e.message || '내보내지 못했습니다.'; }
        eb.disabled = false;
      });
      exRow.appendChild(eb); box.appendChild(exRow); exMsg.classList.add('pf-exmsg'); box.appendChild(exMsg);
    }

    // 이번 주 주문 승인(kiwoom-trader DESIGN '승인 문서', 2026-12-13): 새 기준 회차의 주문을 trades.approval 한 칸에 적는다. 집의 주문 프로그램이 읽어 검사한 뒤 보낸다.
    // 금액은 이 화면이 보여 주는 값 그대로 적는다(프로그램은 다시 계산하지 않는다). 종목을 빼면 그 종목만 이번 주에 보내지 않는다(금액은 그대로 적는다)
    if (newRule && modeA && method === 'equal' && bp && bp.spy && bp.todo.equal && budget > 0) {   // 화면의 살 종목(bp.todo[method])과 문서의 금액(bp.todo.equal)이 같은 값일 때만(dr r2)
      const rid = `${month}:${nextIdx}:${mv.next.date}`;
      if (apUi.key !== rid) apUi = { key: rid, excl: new Set(model.approval?.month === month && model.approval?.round === nextIdx && model.approval?.roundDate === mv.next.date ? model.approval.excluded || [] : []), edit: false, busy: false, changed: null };   // changed = 자료가 바뀐 것으로 확인된 승인의 지문(그 승인에만 해당)
      const priceRec = [...recsAll].reverse().find((r) => r.pipelineFull) || null;   // 종가를 읽는 기록(renderHome의 lastFull과 같은 식 — close(t)와 args.recDay가 여기서 나온다)
      const items = approvalItems({ picked, buy: buyA, bp, close, minPx, canBuy, tierOf: (t) => rr?.cards?.[t]?.tier, stateOf: nsOf, tierDate: rr?.session, priceDate: priceRec?.session });
      const logs0 = approvalView(null, { month, round: nextIdx, roundDate: mv.next.date, now: Date.now(), autoLog: model.autoLog }).logs;
      // 이 회차에 주문 기록(상태와 상관없이)이 있는 종목은 프로그램이 다시 보내지 않는다(DESIGN E-2 6) — 승인할 건수·금액에서 뺀다(문서의 금액은 그대로 적는다)
      const can = items.filter((x) => x.todoC > 0 && !logs0[x.ticker]);
      // 버튼·상태 줄의 '약 $' = 어제 종가로 살 수 있는 주식 수 × 1주 예상 비용(위 '이번 주 살 것' 칸과 같은 셈). 실제 주문은 프로그램이 보내는 순간 가격으로 다시 센다
      const estC = (x) => { const u = Math.round((minOrderOf((x.pC || 0) / 100, KIWOOM_FEE, 0) || 0) * 100); return u > 0 ? Math.floor(x.todoC / u) * u : 0; };
      for (const t of [...apUi.excl]) if (!can.some((x) => x.ticker === t)) apUi.excl.delete(t);   // 살 줄이 아닌 종목은 뺄 것도 없다
      const srcOf = () => ({ deposits: model.allDeposits, ledger: model.ledger, entries: model.trades, picks: model.picks?.[month] || [], unpicks: model.unpicks?.[month] || [], earmark: em.stored || em.patch || {} });
      const docAt = (now, excluded) => approvalDoc({ now, month, round: nextIdx, rounds, roundDate: mv.next.date, fee: KIWOOM_FEE, engineVersion: ENGINE_VERSION, items, excluded, record: rr, price: priceRec, revised: rDay, source: srcOf() });
      const base0 = () => { try { const s = srcOf(); return canon([s.deposits, s.ledger, s.entries]); } catch (_) { return null; } }, src0 = base0();   // 금액을 계산한 때(그릴 때)의 입금·장부·매매 기록. 적립은 승인 때 확정하므로 뺀다(dr r3)
      const apBox = el('div', 'pf-approve'), apMsg = msgLine(); apMsg.classList.add('pf-exmsg');
      const od = orderDay(mv.next.date);
      const paint = () => {
        const now = Date.now(), ap = model.approval || null, changed = !!ap && apUi.changed === ap.inputDigest + ap.createdAt, vw = approvalView(ap, { month, round: nextIdx, roundDate: mv.next.date, now, autoLog: model.autoLog });
        const open = vw.state === 'none' || vw.state === 'expired' || apUi.edit || (changed && vw.state === 'wait');   // 종목을 빼고 승인할 수 있는 상태
        const live = can.filter((x) => !apUi.excl.has(x.ticker)), sumC = live.reduce((a, x) => a + estC(x), 0);
        // 줄마다: 승인 전에는 빼기·되돌리기, 승인 뒤에는 승인함·주문 상태
        for (const [t, { slot, row }] of apSlots) {
          slot.textContent = ''; const out = open ? apUi.excl.has(t) : (ap?.excluded || []).includes(t), lg = vw.logs[t];
          row.classList.toggle('pf-apout', out && !lg);
          if (lg) slot.appendChild(el('span', 'pf-chip ' + (lg.state === 'RECORDED' ? 'pf-t-low' : 'pf-t-none'), (AUTO_LABEL[lg.state] || '상태 모름') + (lg.state === 'RECORDED' && lg.filledQty ? ` ${lg.filledQty}주` : '')));
          else if (open) {
            if (out) slot.appendChild(el('span', 'pf-chip pf-t-none', '이번 주 뺌'));
            const b = el('button', 'pf-btn pf-btn-quiet', out ? '되돌리기' : '빼기'); b.type = 'button'; b.disabled = apUi.busy; b.title = out ? '이번 주 주문에 다시 넣습니다' : '이번 주만 주문에서 뺍니다(금액은 그대로 남습니다)';
            b.addEventListener('click', () => { if (out) apUi.excl.delete(t); else apUi.excl.add(t); paint(); }); slot.appendChild(b);
          } else slot.appendChild(el('span', 'pf-chip ' + (out ? 'pf-t-none' : 'pf-t-low'), out ? '이번 주 뺌' : vw.live ? '승인함' : '승인 끝남'));
        }
        setEst(new Set(open ? apUi.excl : ap?.excluded || []));   // 카드 제목의 약 금액도 뺀 종목을 빼고 센다(dr r1)
        apBox.textContent = '';
        const leftN = ap && vw.state !== 'none' ? ap.items.filter((x) => x.todoC > 0 && !ap.excluded.includes(x.ticker) && !vw.logs[x.ticker]).length : 0;   // 지금 승인으로 아직 나갈 수 있는 종목
        const stateBox = (cls, title, text) => { const s = el('div', 'pf-apstate ' + cls); s.appendChild(el('strong', null, title)); if (text) s.appendChild(el('span', 'pf-note', text)); apBox.appendChild(s); };
        const note = (text) => apBox.appendChild(el('p', 'pf-note', text));
        const apN = ap && vw.state !== 'none' ? ap.items.filter((x) => x.todoC > 0 && !ap.excluded.includes(x.ticker)) : [];
        const apSum = `${md(ap?.etDate || '')} ${ap ? new Date(ap.createdAt).toLocaleTimeString('en-GB', { timeZone: 'America/New_York', hour: '2-digit', minute: '2-digit' }) + '(뉴욕)' : ''} 승인 · ${apN.length}건 · 약 ${usd0(apN.reduce((a, x) => a + estC(x), 0) / 100)}`;
        if (vw.state === 'sent') {
          const vs = Object.values(vw.logs), nRec = vs.filter((v) => v.state === 'RECORDED').length, nOpen = vs.filter((v) => !AUTO_DONE.includes(v.state)).length;
          stateBox('', '주문 나감', `체결 ${nRec} · 끝나지 않음 ${nOpen} · 체결 없이 끝남 ${vs.length - nRec - nOpen}`);
        } else if (vw.state === 'wait' && !changed) stateBox('pf-apok', '승인함 · 집에서 실행 대기', apSum);
        else if (vw.state === 'wait') stateBox('pf-apwarn', '승인 뒤 자료가 바뀌었습니다', '지금 승인으로는 주문이 나가지 않습니다 — 다시 승인하세요');
        else if (vw.state === 'expired') stateBox('pf-apwarn', '승인이 끝났습니다', apSum + ' · 주문 나간 것 없음');
        const why = pickSaving ? '체크를 저장하는 중입니다.' : em.open.length ? '지난달 주문 정리 먼저' : (model.revisedMissing || []).length ? '새 기준 파일을 다 받지 못했습니다. 새로 고치세요.'
          : !rr || !rDay || !priceRec ? '이번 회차 기록이 아직 없습니다.'
          : args.recDay !== priceRec.session ? '가격 기록이 서로 다릅니다. 새로 고치세요.'
          : rDay.session !== rr.session || !rr.generatedAt || !rDay.generatedAt || !priceRec.generatedAt ? '기록 파일을 읽지 못했습니다. 새로 고치세요.' : approvalBlock({ now, sessions: cal().sessions, priceDay: priceRec.session });
        if (open) {
          const again = vw.state !== 'none', label = why ? '지금은 승인할 수 없습니다' : !live.length ? (can.length ? '승인할 종목이 없습니다(모두 뺌)' : '이번 회차에 낼 주문이 없습니다') : `${live.length}건 ${again ? '다시 승인' : '주문 승인'} · 약 ${usd0(sumC / 100)}`;
          const ok = el('button', 'pf-btn pf-apbig', label); ok.type = 'button'; ok.disabled = !!why || !live.length || apUi.busy;
          ok.addEventListener('click', async () => {
            apUi.busy = true; paint(); apMsg.textContent = '승인을 적는 중…';
            let saved = null;
            try {
              if (!handlers.approve || !handlers.earmark) throw new Error('이 화면에서는 승인을 적을 수 없습니다.');
              if (pickSaving) throw new Error('체크를 저장하는 중입니다. 잠시 뒤 다시 누르세요.');
              const t0 = model.now ?? Date.now();
              if (etDate(Date.now()) !== etDate(t0)) throw new Error('화면을 불러온 뒤 날짜가 바뀌었습니다. 새로 고친 뒤 승인하세요.');
              // 금액이 실리는 줄은 모두 화면에 '빼기' 자리가 있는 줄이어야 한다(보이지 않는 줄에 금액이 실리지 않게, dr r1)
              const hid = items.filter((x) => x.todoC > 0 && !apSlots.has(x.ticker)).map((x) => x.ticker);
              if (hid.length) throw new Error(`화면에 보이지 않는 종목에 금액이 있습니다(${hid.join(' · ')}). 새로 고친 뒤 확인하세요.`);
              const picks0 = canon([model.picks?.[month] || [], model.unpicks?.[month] || []]);
              if (!em.stored) {
                // 적립을 먼저 적는다(주문 내보내기와 같은 순서, dr r15): 서버가 정한 값이 이 화면의 계산과 다르면 승인하지 않는다
                const got = await handlers.earmark(month, em.patch);
                if (!got) throw new Error('지난달 자동 주문이 끝나지 않아 적립을 정하지 못했습니다. 새로 고친 뒤 확인하세요.');
                if (canon(em.amts(got)) !== canon(em.amts(em.patch))) throw new Error('적립이 다른 값으로 이미 확정돼 있습니다. 새로 고친 뒤 다시 승인하세요.');
                em.stored = got;
                if (pickSaving || canon([model.picks?.[month] || [], model.unpicks?.[month] || []]) !== picks0) throw new Error('체크가 바뀌었습니다. 화면을 확인하고 다시 승인하세요.');
              }
              const late = approvalBlock({ now: Date.now(), sessions: cal().sessions, priceDay: priceRec?.session });   // 화면을 그린 뒤 장이 끝났을 수 있다
              if (late) throw new Error(late);
              const doc = await docAt(Date.now(), [...apUi.excl]);
              if (src0 == null || base0() !== src0) throw new Error('승인하는 사이 입금·매매 기록이 바뀌었습니다. 새로 고친 뒤 다시 승인하세요.');   // 금액은 그리던 때의 기록으로 계산한 것이다(dr r2)
              if (pickSaving || canon([model.picks?.[month] || [], model.unpicks?.[month] || []]) !== picks0) throw new Error('체크가 바뀌었습니다. 화면을 확인하고 다시 승인하세요.');   // 이 화면의 금액은 그리던 때의 체크로 계산한 것이다
              const bad = approvalCheck(doc);
              if (bad) throw new Error(`승인 문서를 만들지 못했습니다 — ${bad} 새로 고친 뒤에도 같으면 주문 프로그램이 받지 않는 값입니다.`);
              await handlers.approve(doc);
              model.approval = doc; saved = { approval: doc };   // 이 화면이 받은 model은 복사본이다 — 다시 불러오기 전까지 이 칸이 볼 값
              apUi.edit = false; apMsg.textContent = '';
            } catch (e) { apMsg.textContent = e.message || '승인하지 못했습니다.'; }
            apUi.busy = false; paint(); if (apUi.repaint) apUi.repaint(saved, apMsg.textContent); else check();
          });
          apBox.appendChild(ok);
          if (why) note(why);
          else if (live.length) {
            // 긴 설명은 버튼에 마우스를 올리면 보이게 하고, 아래에는 한 줄만 둔다(사용자 결정 2026-12-13)
            ok.title = `한도는 종목마다 모인 돈(합 ${usd0(live.reduce((a, x) => a + x.todoC, 0) / 100)})입니다. 주문 프로그램이 보내는 순간 가격으로 주식 수를 다시 세므로, 가격이 내리면 이 한도 안에서 더 살 수 있습니다.` + (again && vw.live && !changed ? ' 다시 승인하면 앞 승인을 덮어씁니다.' : '');
            note('오늘 미국 장 마감까지 유효 · 집 컴퓨터에서 주문 프로그램을 실행하면 주문합니다.');
          }
          if (!why && od && etDate(now) !== od) note(`⚠ 오늘은 이 회차의 주문일(${md(od)})이 아닙니다.`);
          if (apUi.excl.size) note('뺀 종목은 이번 주만 건너뜁니다.');
        }
        if (vw.state !== 'none' && !(vw.state === 'expired')) {
          const two = el('div', 'pf-aptwo');
          if (!open && vw.state === 'wait') note('오늘 미국 장 마감까지 유효합니다.');
          if (vw.state === 'sent') { const t = changed ? '자료가 바뀌었습니다. 남은 종목은 다시 승인하세요.' : !vw.live ? '승인이 끝났습니다. 남은 종목은 다시 승인하세요.' : leftN ? `기록이 없는 ${leftN}종목은 프로그램을 다시 실행하면 나갑니다.` : null; if (t) note(t); }   // 주문 기록이 생긴 종목은 이 회차에 다시 보내지 않는다(DESIGN E-2 6)
          if (vw.state === 'sent' && Object.values(vw.logs).some((v) => !AUTO_DONE.includes(v.state))) note('끝나지 않은 주문이 있습니다. 프로그램의 sync를 먼저 돌리세요.');
          if (!open && (vw.state !== 'sent' || can.length)) { const eb = el('button', 'pf-btn pf-btn-quiet', vw.state === 'sent' ? '남은 종목 다시 승인' : '고치기'); eb.type = 'button'; eb.disabled = apUi.busy; eb.addEventListener('click', () => { apUi.edit = true; paint(); }); two.appendChild(eb); }
          else if (apUi.edit) { const bk = el('button', 'pf-btn pf-btn-quiet', '고치기 그만'); bk.type = 'button'; bk.disabled = apUi.busy; bk.addEventListener('click', () => { apUi.edit = false; apUi.excl = new Set((ap?.excluded || []).filter((t) => can.some((x) => x.ticker === t))); paint(); }); two.appendChild(bk); }
          if (vw.live) {
            const cb = el('button', 'pf-btn pf-btn-quiet', '승인 취소'); cb.type = 'button'; cb.disabled = apUi.busy; cb.title = '승인을 지웁니다. 이미 나간 주문은 취소되지 않습니다';
            cb.addEventListener('click', async () => {
              apUi.busy = true; paint(); apMsg.textContent = '승인을 지우는 중…';
              let saved = null;
              try { if (!handlers.cancelApproval) throw new Error('이 화면에서는 승인을 지울 수 없습니다.'); await handlers.cancelApproval(ap); model.approval = null; saved = { approval: null }; apUi.edit = false; apMsg.textContent = vw.state === 'sent' ? '승인을 지웠습니다. 이미 나간 주문은 그대로입니다.' : '승인을 지웠습니다.'; }
              catch (e) { apMsg.textContent = e.message || '승인을 지우지 못했습니다.'; }
              apUi.busy = false; paint(); if (apUi.repaint) apUi.repaint(saved, apMsg.textContent);
            });
            two.appendChild(cb);
          }
          if (two.childNodes.length) apBox.appendChild(two);
        }
      };
      // 승인 뒤 계산의 기초 자료가 바뀌었는지: 승인 시각·뺀 종목은 그대로 두고 지금 화면의 값으로 지문을 다시 만들어 본다(프로그램도 같은 지문을 다시 만든다)
      const check = async () => {
        const ap = model.approval || null, vw = approvalView(ap, { month, round: nextIdx, roundDate: mv.next.date, now: Date.now(), autoLog: model.autoLog });
        if (!(vw.state === 'wait' || (vw.state === 'sent' && vw.live)) || !rr || !rDay || !priceRec) return;
        try { const d = await docAt(Date.parse(ap.createdAt), ap.excluded); if (model.approval === ap && d.inputDigest !== ap.inputDigest) { apUi.changed = ap.inputDigest + ap.createdAt; paint(); } } catch (_) { /* 지문을 만들지 못하면 그대로 둔다 — 프로그램이 다시 본다 */ }
      };
      // 저장이 끝난 옛 화면이 지금 화면을 다시 그리게(저장 중 체크를 바꿔 화면이 새로 그려진 경우, dr r1). 저장에 성공했으면 새 승인 값도 지금 화면의 model 복사본에 넣는다(dr r2)
      apUi.repaint = (set, msg) => { if (set) model.approval = set.approval; if (msg != null) apMsg.textContent = msg; paint(); check(); };   // 결과 글도 지금 화면에 옮긴다(dr r3)
      paint(); check();
      (B ? cardA : box).appendChild(apBox); (B ? cardA : box).appendChild(apMsg);
    }
  }
  // 무엇을 언제 사나(2026-12-04): 회차별 살 종목(예정)과 회차별로 실제 산 종목
  let listA = null;
  if (modeA && bp && bp.by[method]) {
    const ds = active.map((r) => r.date), liveT = budget > 0 ? [...picked.filter((t) => canBuy(t)), ...(newRule ? [SPY_TICKER] : [])] : [];
    const since = ds.map((d) => monthBuys(model.trades, month, today, d));
    const got = ds.map((d, i) => [...since[i]].map(([t, b]) => { const nx = since[i + 1]?.get(t); return { t, qty: Math.round((b.qty - (nx?.qty || 0)) * 1e6) / 1e6, amount: Math.round(b.amount * 100 - (nx?.amount || 0) * 100) / 100 }; }).filter((x) => x.amount > 0));
    listA = { ...buySchedule({ tickers: liveT, shares: newRule ? { ...bp.shares.equal, [SPY_TICKER]: bp.spy.sched } : bp.shares?.[method] || {}, unit: (t) => minOrderOf(close(t), KIWOOM_FEE, 0) }),
      got, idx: nextIdx, doneNow: liveT.filter((t) => nowBought[t] > 0),
      keepSpy: newRule ? bp.spy.keep : null };   // 뒤 회차 예상까지 마친 SPY 쪽 남는 돈(통과 없는 회차의 판정 몫이 SPY로 가는 것 포함, dr r1)
  }
  const spyAmt = newRule ? bp.spy.sched.map((x) => x.amt || 0) : null;   // 회차별 SPY 살 차례의 모인 돈(종목 칸의 sched와 같은 뜻 — 살 회차에만 금액)
  const tot0 = ok.length ? roundTotals(bp.sched[method], ok) : null;   // [이번 회차, 다음, …] — skip 종목은 0
  const tot = spyAmt && spyAmt.some((v) => v > 0) ? spyAmt.map((v, i) => Math.round((v + (tot0?.[i] || 0)) * 100) / 100) : tot0;
  const week = tot ? tot[0] : null;
  const allSkip = week === 0 && ok.some((t) => bp.skip[method]?.[t]);   // 이번 주 $0인 까닭이 최소 주문일 때
  const spyTodo = newRule ? bp.spy.todo || 0 : 0;
  const weekLeft = ok.length || spyTodo > 0 ? Math.round((ok.reduce((a, t) => a + (bp.todo[method][t] || 0), 0) + spyTodo) * 100) / 100 : null;
  const future = bp && bp.rest[method] ? Math.round(picked.reduce((a, t) => a + (bp.rest[method][t] || 0), 0) * 100) / 100 : null;
  fillCells({ week, weekLeft, pending: !!mv.next && (!method || !picked.length) && !newRule, weekLabel: mv.next ? `이번 주 매수(${nextIdx}/${rounds}회)` : '이번 주 매수',
    weekNote: !mv.next ? '회차 끝' : !method || !picked.length ? (newRule ? (bp.spy.n > 0 ? 'SPY만 삽니다 · ' : '') + (bp.pool.noRecord ? '새 기준 기록 없음' : candNow.length ? '후보의 체크를 모두 풂' : '통과한 후보 없음') : '종목·방법을 고르세요')
      : bp && !bp.by[method] ? (method === 'cap' ? '시총 없는 종목이 있음' : '무게 밖 판정이 있음') : allSkip ? (kiwoom ? '최소 주문 미만은 건너뜀' : `$${MIN_ORDER} 미만은 건너뜀`) : null,
    future, ahead: tot ? tot.slice(1) : null, dates: active.map((r) => r.date), next: mv.next ? mv.next.date : null, list: listA });
  if (B) {
    // 지금까지 box에 그린 것(회차 띠·해당 없음·종목 고르기)을 접는 칸으로 옮기고, 돈 칸과 카드 둘만 남긴다
    const more = el('details', 'pf-bmore'), inner = el('div', 'pf-bmorein'); more.open = moreOpen;
    more.appendChild(el('summary', null, '종목 고르기 · 회차 보기'));
    more.addEventListener('toggle', () => { moreOpen = more.open; });
    if (s1Right) inner.appendChild(el('p', 'pf-note', s1Right));   // 이번 회차 몫을 어떻게 나눴는지(예전 묶음 제목 옆 글)
    for (const n of [...box.childNodes]) if (n !== money && !n.matches?.('p.pf-warn')) inner.appendChild(n);   // 경고 글(새 기준 파일 빠짐 등)은 접지 않고 카드 위에 둔다(dr r1)
    money.classList.add('pf-receipt-b');   // 돈 칸은 간단한 모습으로 카드 위에 남긴다(사용자 요청 2026-12-13): 쓸 돈 · 그중 살 것 · 모아 두는 돈 + 나눔 막대 + 더 넣기
    more.appendChild(inner); cardB.appendChild(more); box.appendChild(cardA); box.appendChild(cardB); box.classList.add('pf-buy-b');
  }
  return box;
}

// 점검일 전 미리 보기(사용자 결정 2026-10-22 B안): 첫 점검일 전·이번 달 결정 대기 때 지금 판정 기준 후보(원칙 1·6)를 체크 칸과 함께 보여 준다.
// 확정은 점검일에 한다. 체크는 그 점검 달(month) 몫으로 저장하고, 금액은 그달 쓸 돈을 4회로 나눈 회당 금액(회차 일정은 점검일에 생긴다)
function previewSection(args, box, month, budget, pn = 4) {
  const { model, handlers, tierOf, nowBuyable, close } = args;
  const cands = Object.keys(model.lastCards || {}).sort().filter((t) => nowBuyable(t));
  const ph = el('div', 'pf-buysechead');
  ph.appendChild(el('span', 'pf-buylabel', `${args.checkDay ? md(args.checkDay) + ' 점검 ' : ''}미리 보기 · 지금 판정 기준 후보 ${cands.length}`));
  ph.appendChild(el('span', 'pf-note', `원칙 1·6 통과 · 점검일에 확정 · 체크는 ${+month.slice(5)}월 몫으로 저장`));
  box.appendChild(ph);
  // 새 기준 달(dr r1): 실제 후보는 회차마다 다시 정하고 체크는 unpicks만 읽는다 — 이 미리 보기의 목록·체크가 그대로 쓰이는 것으로 읽히지 않게
  if (month >= KIWOOM_FROM && month >= NEWRULE_FROM) box.appendChild(el('p', 'pf-note', '새 기준 회차에는 구매 후보를 회차마다 그 회차 기록에서 지금 판정과 새 기준을 둘 다 통과한 종목(시총 200위 안)으로 다시 정합니다. 아래는 지금 판정만 본 미리 보기이고, 여기서 한 체크는 새 기준 회차에 쓰이지 않습니다.'));
  if (!cands.length) { box.appendChild(el('p', 'pf-note', '지금 판정을 통과한 종목이 없습니다.')); return { week: null, note: '후보 없음', month: 0 }; }
  const kiwoom = month >= KIWOOM_FROM;   // 균등 고정·1주 최소 주문(적립은 점검 뒤 확정이라 미리 보기에는 넣지 않는다)
  const method = kiwoom ? 'equal' : buyMethod;
  const minOf = kiwoom ? Object.fromEntries(cands.map((t) => [t, minOrderOf(close(t), KIWOOM_FEE) ?? NO_PRICE])) : null;   // 가격이 없으면 사지 않는다(매수 카드와 같은 기준)
  const seg = el('div', 'pf-buyseg'); seg.setAttribute('role', 'group'); seg.setAttribute('aria-label', '나누는 방법');
  if (!kiwoom) for (const [k, t] of BUY_METHODS) {
    const btn = el('button', null, t); btn.type = 'button'; btn.setAttribute('aria-pressed', String(k === method)); btn.disabled = pickSaving;
    btn.addEventListener('click', () => {
      buyMethod = k === method ? null : k;
      try { if (buyMethod) localStorage.setItem('pf-buy-method', buyMethod); else localStorage.removeItem('pf-buy-method'); } catch (_) { /* 메모리 값으로 */ }
      const typed = box.querySelector('.pf-receiptadd input')?.value || ''; const nb = buyBox(args); box.replaceWith(nb);
      const ni = nb.querySelector('.pf-receiptadd input'); if (ni) ni.value = typed;
    });
    seg.appendChild(btn);
  }
  if (kiwoom) box.appendChild(el('p', 'pf-note', '나누는 방법: 균등으로 고정(원칙 3) · 1주 값이 모이는 회차에 삼')); else box.appendChild(seg);
  // 업종 먼저 나누기: 미리 보기는 금액만 바뀐다(탭 없음)
  const swRow = el('div', 'pf-sgrow');
  swRow.appendChild(sectorSwitch(() => { const typed = box.querySelector('.pf-receiptadd input')?.value || ''; const nb = buyBox(args); box.replaceWith(nb); const ni = nb.querySelector('.pf-receiptadd input'); if (ni) ni.value = typed; }));
  box.appendChild(swRow);
  const gOf = buySector ? buyGroup : null, gOrder = buySector ? byCap(cands, model.caps || {}) : null;
  const picked = (model.picks?.[month] || []).filter((t) => cands.includes(t));
  const tiers = Object.fromEntries(cands.map((t) => [t, tierOf(t)]));
  const bought = monthBuys(model.trades, month, args.today);   // 같은 달 결정 대기 중 이미 산 돈은 다시 나누지 않는다(dr)
  const spent = Math.round([...bought.values()].reduce((a, b) => a + b.amount, 0) * 100) / 100;
  const bp = method ? buyPlan({ cands, picked, budget, spent, bought: Object.fromEntries([...bought].map(([t, b]) => [t, b.amount])), tiers, caps: model.caps || {}, rounds: pn, roundsLeft: pn, minOrder: MIN_ORDER, minOf, groupOf: gOf, order: gOrder }) : null;
  const hintPlans = new Map();   // 체크 안 한 줄의 '체크하면' 금액(라이브 카드와 같은 규칙)
  const hint = (t, c) => {
    if (!method || !(budget > 0)) return null;
    const hp = picked.length ? [...picked, t] : cands, key = picked.length ? t : '*';
    if (!hintPlans.has(key)) hintPlans.set(key, buyPlan({ cands, picked: hp, budget, spent, bought: Object.fromEntries([...bought].map(([x, b]) => [x, b.amount])), tiers, caps: model.caps || {}, rounds: pn, roundsLeft: pn, minOrder: MIN_ORDER, minOf, groupOf: gOf, order: gOrder }));
    const r = hintPlans.get(key)?.todo[method]?.[t];
    return r > 0 ? `체크하면 ${shareTxt(r, c)}${usd(r)}` : null;
  };
  const list = el('div', 'pf-buylist');
  const pickMsg = msgLine();
  for (const t of byCap(cands, model.caps || {})) {
    const on = picked.includes(t);
    const row = el('label', 'pf-buyrow' + (on ? ' pf-on' : ''));
    const cb = el('input'); cb.type = 'checkbox'; cb.checked = on; cb.value = t; cb.disabled = pickSaving;
    cb.addEventListener('change', async () => {
      const boxes = [...list.querySelectorAll('input[type=checkbox]')], segBtns = [...seg.querySelectorAll('button'), ...box.querySelectorAll('.pf-sgswitch')];
      const nx = boxes.filter((c) => c.checked).map((c) => c.value);
      pickSaving = true; [...boxes, ...segBtns].forEach((c) => { c.disabled = true; });
      pickMsg.textContent = '저장 중…';
      try { await handlers.pick?.(month, nx); pickMsg.textContent = ''; picked.splice(0, picked.length, ...nx); } catch (e) {
        boxes.forEach((c) => { c.checked = picked.includes(c.value); });
        pickMsg.textContent = e.message || '저장하지 못했습니다.';
      } finally {
        pickSaving = false;
        [...boxes, ...segBtns, ...document.querySelectorAll('.pf-buylist input[type=checkbox], .pf-buyseg button, .pf-sgswitch')].forEach((c) => { c.disabled = false; });
      }
    });
    row.appendChild(cb);
    const nm = el('span', 'pf-buyname'); nm.appendChild(tickName(t));
    nm.appendChild(el('span', 'pf-chip ' + (TIER_CLS[tiers[t]] || 'pf-t-none'), tiers[t]));
    row.appendChild(nm);
    const act = el('span', 'pf-buyact');
    const note = (x) => act.appendChild(el('span', 'pf-note', x));
    if (!on) { /* '체크하면 …' 금액은 뺐다(사용자 결정 2026-11-10) */ }
    else if (!bp) note('방법을 고르면 금액');
    else if (!(budget > 0)) note(`${+month.slice(5)}월 쓸 돈 없음`);
    else if (!bp.by[method]) note(method === 'cap' ? '시총 없는 종목이 있음' : '무게 밖 판정이 있음(초저평가~적정만)');
    else {
      const amtBox = el('span', 'pf-buyamt');
      const r = bp.round[method][t], c = close(t), sk = bp.skip[method]?.[t];
      if (sk) amtBox.appendChild(el('span', 'pf-note', skipTxt(sk)));   // 최소 주문 미만(2026-11-18)
      else amtBox.appendChild(el('strong', null, shareTxt(r, c) + usd(r)));
      amtBox.appendChild(el('span', 'pf-s', `1회차(예상)` + (c ? '' : ' · 가격 없음') + ` · 달 몫 ${usd0(bp.by[method][t])}`));
      act.appendChild(amtBox);
    }
    row.appendChild(act);
    list.appendChild(row);
  }
  box.appendChild(list);
  box.appendChild(pickMsg);
  const tot = bp && bp.sched[method] && picked.length ? roundTotals(bp.sched[method], picked) : null;
  const wk = tot ? tot[0] : null;
  const fu = bp && bp.rest[method] ? Math.round(picked.reduce((a, t) => a + (bp.rest[method][t] || 0), 0) * 100) / 100 : null;
  const allSkip = wk === 0 && picked.some((t) => bp.skip[method]?.[t]);
  return { week: picked.length ? wk : null, plan: tot, future: fu, note: !method || !picked.length ? '종목·방법을 고르세요' : !(budget > 0) ? `${+month.slice(5)}월 입금이 아직 없음` : allSkip ? `$${MIN_ORDER} 미만은 건너뜀` : null };
}

// 끝이 둥근 꺾쇠 아이콘(14px). d = 선 모양
function chevron(d) {
  const NS = 'http://www.w3.org/2000/svg', svg = document.createElementNS(NS, 'svg');
  for (const [k, v] of [['width', '14'], ['height', '14'], ['viewBox', '0 0 14 14'], ['fill', 'none'], ['stroke', 'currentColor'], ['stroke-width', '1.6'], ['stroke-linecap', 'round'], ['stroke-linejoin', 'round'], ['aria-hidden', 'true']]) svg.setAttribute(k, v);
  const p = document.createElementNS(NS, 'path'); p.setAttribute('d', d); svg.appendChild(p);
  return svg;
}
const qty2 = (v) => (Math.round(v * 100) / 100).toFixed(2);   // 주식 수 표시: 소수 둘째 자리(셋째에서 반올림)
// 주간 확인 ↔ 구매 후보 옮기기 버튼(2026-11-09). list = 저장할 그달 올린 종목 전체. 저장 중에는 같은 버튼들을 잠근다
function moveBtn(sym, label, list, args, month, msg, field = 'promoted') {
  const b = el('button', 'pf-btn pf-btn-quiet pf-movebtn'); b.type = 'button';
  b.appendChild(chevron(sym === 'down' ? 'M3.5 5.5L7 9l3.5-3.5' : 'M3.5 8.5L7 5l3.5 3.5'));   // 끝이 둥근 얇은 꺾쇠(사용자 결정 2026-11-09 — ↑↓ 글자가 날카로워 보임)
  b.title = label; b.setAttribute('aria-label', label);
  b.disabled = pickSaving;
  b.addEventListener('click', async (e) => {
    e.preventDefault(); e.stopPropagation();
    const all = [...document.querySelectorAll('.pf-movebtn')];
    pickSaving = true; all.forEach((x) => { x.disabled = true; });
    try { await args.handlers.promote?.(month, list, field); } catch (err) {
      if (msg) msg.textContent = err.message || '저장하지 못했습니다.';
    } finally {
      pickSaving = false;
      document.querySelectorAll('.pf-movebtn').forEach((x) => { x.disabled = false; });
    }
  });
  return b;
}

// 매매 기록 창(<dialog>). 한 페이지에 하나만 두고 그릴 때마다 내용을 바꾼다. open(ticker)는 그 종목·매수로 채워 연다
function tradeDialog(model, handlers, recs, mv, today) {
  let dlg = document.getElementById('pf-tradedlg');
  if (!dlg) { dlg = el('dialog', 'pf-dialog'); dlg.id = 'pf-tradedlg'; dlg.setAttribute('aria-labelledby', 'pf-tradedlg-h'); document.body.appendChild(dlg); }
  dlg.textContent = '';
  const box = tradeForm(model, handlers, recs, mv, today, () => dlg.close());
  const x = el('button', 'pf-btn pf-btn-quiet pf-dlgclose', '닫기'); x.type = 'button'; x.addEventListener('click', () => dlg.close());
  box.insertBefore(x, box.firstChild);
  dlg.appendChild(box);
  return { open: (ticker, pre) => { box.fill?.(ticker, pre); if (!dlg.open) dlg.showModal?.(); } };
}

function tradeForm(model, handlers, recs, mv, today, done) {
  const box = el('div', 'pf-tradebox');
  const hd = el('h2', 'pf-h2', '실제 매매 기록'); hd.id = 'pf-tradedlg-h'; box.appendChild(hd);
  box.appendChild(el('p', 'pf-note', '실제로 사고판 것을 적으면 내 자산과 전략 비교의 "내 실제 계좌" 줄에 들어갑니다. 잘못 적었으면 기록·관리 탭에서 고치거나 지웁니다.'));
  const f = el('div', 'pf-form pf-tradeform');
  const field = (lab, input) => { const l = el('label', 'pf-field'); l.appendChild(el('span', null, lab)); l.appendChild(input); f.appendChild(l); return input; };
  const date = field('날짜(체결일, 미국 동부)', el('input')); date.type = 'date';
  date.value = today; date.max = today;
  const side = field('매매', el('select'));
  for (const [v, t] of [['buy', '매수'], ['sell', '매도']]) { const o = el('option', null, t); o.value = v; side.appendChild(o); }
  const tick = field('종목(티커)', el('input')); tick.setAttribute('list', 'pf-tickers'); tick.className = 'pf-ticker'; tick.autocomplete = 'off';
  const dl = el('datalist'); dl.id = 'pf-tickers';
  const last = recs[recs.length - 1];
  const cands = mv?.nrCands || (mv?.plan && !mv.stale ? mv.plan.candidates : []);
  const names = [...new Set([...cands, ...Object.keys(last?.cards || {}).sort()])];
  for (const t of names) { const o = el('option'); o.value = t; if (cands.includes(t)) o.label = '이번 달 구매 후보'; dl.appendChild(o); }
  f.appendChild(dl);
  if (cands.length) {
    const quick = el('div', 'pf-row');
    quick.appendChild(el('span', 'pf-note', '이번 달 구매 후보:'));
    for (const t of cands) { const b = el('button', 'pf-btn pf-btn-quiet', t); b.type = 'button'; b.addEventListener('click', () => { tick.value = t; side.value = 'buy'; }); quick.appendChild(b); }
    f.appendChild(quick);
  }
  // 계좌(2026-10-28 한국 계좌): Robinhood | 키움. 키움은 수수료(달러)를 함께 적는다
  const acct = field('계좌', el('select'));
  for (const [v, t] of [['rh', 'Robinhood'], ['kw', '키움']]) { const o = el('option', null, t); o.value = v; acct.appendChild(o); }
  const qty = field('수량(주, 소수 가능)', el('input')); qty.type = 'number'; qty.min = '0'; qty.step = 'any';
  const price = field('체결가(USD)', el('input')); price.type = 'number'; price.min = '0'; price.step = '0.0001';
  const fee = field('수수료(USD, 키움만)', el('input')); fee.type = 'number'; fee.min = '0'; fee.step = '0.01';
  const feeLab = fee.closest('label'); const syncFee = () => { feeLab.hidden = acct.value !== 'kw'; if (acct.value !== 'kw') fee.value = ''; };
  acct.addEventListener('change', syncFee); syncFee();   // Robinhood는 수수료 0(카드 보유 계산과 맞게, dr)
  const btn = el('button', 'pf-btn', '기록'); btn.type = 'button';
  const msg = msgLine();
  f.appendChild(btn); f.appendChild(msg);
  twoStep(btn, msg, '이대로 기록합니다. 맞으면 한 번 더 누르세요.', async () => {
    const x = { date: date.value, ticker: tick.value.trim().toUpperCase(), side: side.value, qty: Number(qty.value), price: Number(price.value),
      ...(acct.value === 'kw' ? { account: 'kw' } : {}), ...(Number(fee.value) > 0 ? { fee: Math.round(Number(fee.value) * 100) / 100 } : {}) };
    if (fee.value && !(Number(fee.value) >= 0)) throw new Error('수수료는 0 이상 숫자로 넣으세요.');
    const bad = checkTrade(x, etDate(Date.now()));
    if (bad) throw new Error(bad);
    await handlers.trade(x);
    done?.();
  }, f);
  box.appendChild(f);
  // pre = { qty, price, side, account } — 매도 탭은 매도·계좌·수량만 채우고 체결가는 비운다(2026-11-03)
  box.fill = (t, pre) => {
    if (t) { tick.value = t; side.value = pre?.side || 'buy'; }
    if (pre?.account) { acct.value = pre.account; syncFee(); }
    if (pre?.qty != null) qty.value = String(pre.qty);
    price.value = pre?.price != null ? String(pre.price) : '';
  };
  return box;
}

const HOLD_SHOWN = 10;   // 펼친 보유 목록에 바로 보이는 종목 수
const SLOTS = 7;   // 종목 색 7개(검증된 팔레트) + 현금 회색. 8번째 종목부터는 '기타'로 묶는다

// 세 하위 탭(한눈에·전략 비교·기록·관리)을 한 번에 그린다. preview-only-portfolio.js와 화면 시험 페이지가 같이 쓴다.
// model = renderHome과 같음, smodel = { bundle, bundleNo, closedCount, records, recordsError, calcError, holdingsRows }
// 내 계좌 탭(2026-10-28 C안)의 숫자: 계좌별 평가액·현금·보유(기록일 기준, 한눈에 탭과 같은 계산), 수익률(달러 — 실제 계좌 계좌별 줄,
// Robinhood·합계는 10/01부터의 공통 과거를 곱함), 키움 원화 성과·환율 수익률, 오늘 환율
export function accountsState(model) {
  const recs = model.records || [];
  const now = model.now ?? Date.now(), today = etDate(now);
  const closeNow = (t) => { for (let k = recs.length - 1; k >= 0; k--) { const c = recs[k].cards?.[t]?.close ?? recs[k].prices?.[t]; if (typeof c === 'number' && !recs[k].cards?.[t]?.priceStale) return c; } return null; };
  const { events, conflicts } = ledgerActive(model.ledger);
  const h = model.main?.holdings || {};
  const rh = currentHoldings(h.rows, h.asOf, tradesOf(model.trades, RH), today);
  const depIn = rh.hasCash ? depositsSince(model.allDeposits || Object.fromEntries(Object.entries(model.bundle?.deposits || {})
    .map(([k, v]) => ['b0:' + k, v.cancels ? { ...v, cancels: 'b0:' + v.cancels } : v])), rh.base || '', today) : [];   // 한눈에 탭과 같은 폴백(dr)
  if (depIn.length) rh.cash = Math.round((rh.cash + depIn.reduce((a, p) => a + p.amount, 0)) * 100) / 100;
  const kw = kwState(events, model.trades, today, 'rec', recs);
  const rows = (list) => list.map((x) => { const c = closeNow(x.ticker); return { ticker: x.ticker, qty: x.qty, value: c == null ? null : x.qty * c, vsAvg: c != null && x.avgPrice ? c / x.avgPrice - 1 : null }; })
    .sort((a, b) => (b.value || 0) - (a.value || 0));
  // 가격 없는 종목이 있으면 평가액은 '확인된 부분합'이고 missing에 남긴다(0달러로 합치지 않음을 화면에 알림, dr)
  const val = (r, cash) => r.reduce((a, x) => a + (x.value || 0), 0) + (cash || 0);
  const miss = (r) => r.filter((x) => x.value == null).map((x) => x.ticker);
  const rhRows = rows(rh.holdings), kwRows = rows(kw.holdings);
  const fxAt = fxSeries(recs, model.fxHistory);
  const lastS = recs.length ? recs[recs.length - 1].session : null;
  const fxNow = lastS ? fxAt(lastS) : null;
  const acc = model.result?.accounts || null;
  const real = model.result?.scenarios?.find((s) => s.id === 'REAL');
  const rs = real ? summarizeKnown(real) : null;
  const hist = rs?.started ? historyPrefix(model.main?.preStart, model.pastBundles, model.bundle?.snapshot, rs.started, real?.startValue, { records: recs, trades: model.trades }) : null;
  const pre = (t) => (t == null ? null : hist && !hist.why ? withPrefix(t, null, hist).twr : t);
  // Robinhood 줄은 Robinhood 줄의 출발로 따로 잇는다(키움 시작 상태가 있으면 합계 출발과 달라지므로, dr)
  const rhLine = acc?.rh;
  const histRh = rhLine?.started ? historyPrefix(model.main?.preStart, model.pastBundles, model.bundle?.snapshot, rhLine.started, rhLine.startValue, { records: recs, trades: tradesOf(model.trades, RH) }) : null;
  const rhPre = (t) => (t == null ? null : histRh && !histRh.why ? withPrefix(t, null, histRh).twr : t);
  const rhS = acc?.rh ? summarizeKnown(acc.rh) : null, kwS = acc?.kw ? summarizeKnown(acc.kw) : null;
  const kwValue = val(kwRows, kw.cash);
  const krw = acc?.kw ? krwPerformance(acc.kw, events, fxAt, miss(kwRows).length ? null : kwValue, fxNow) : null;
  return {
    today, fx: fxNow, hasCash: rh.hasCash, from: hist && !hist.why ? hist.from : rs?.started || null,
    total: { value: val(rhRows, rh.cash) + val(kwRows, kw.cash), twr: pre(rs?.twr ?? null) },
    rh: { value: val(rhRows, rh.cash), cash: rh.cash, rows: rhRows, missing: miss(rhRows), twr: rhPre(rhS?.twr ?? null) },
    kw: { value: val(kwRows, kw.cash), cash: kw.cash, rows: kwRows, missing: miss(kwRows), twr: kwS?.twr ?? null, started: (acc?.kw?.days || []).find((x) => (x.value || 0) > 0 || (x.flowUsd || 0) > 0)?.date || null, krw, used: events.length > 0 || kw.holdings.length > 0 },   // started: 첫 돈이 들어온 날(시작 스냅샷 날의 0원은 출발로 보지 않음)
    events, conflicts,
    autoMonth: (dEff) => {   // 환전 기록의 몫 달(카드의 몫 자동 규칙과 같음): 반영일 달에 남은 회차가 있으면 그 달, 없으면 다음 달
      const mv = monthView(model.result, lastS || '', today);
      const planM = mv?.plan && !mv.demo ? mv.plan.decisionDate?.slice(0, 7) : null;
      return ledgerMonth(dEff, planM, mv?.plan?.rounds);
    },
  };
}

export function renderTabs(roots, model, smodel, handlers) {
  renderHome(roots.home, model, handlers);
  if (roots.accounts) renderAccounts(roots.accounts, accountsState(model), handlers);
  // 전략 비교 탭은 뺐다(2026-12-13 사용자 결정: 필수만). 모의 전략 계산(model.result)은 자산 요약과 내 계좌가 계속 쓴다
  const recs = smodel.records || [], lastRec = recs.length ? recs[recs.length - 1].session : null;
  // 시작 폼 미리 채우기: 내 자산과 같은 계산으로 마지막 기록일까지(그 뒤 매매는 빼고)
  const hh = model.main?.holdings || {};
  const pc = currentHoldings(hh.rows, hh.asOf, model.trades, lastRec || etDate(model.now ?? Date.now()));
  smodel = { ...smodel, prefill: { asOf: hh.asOf || null, upTo: lastRec, holdings: pc.holdings, cash: pc.hasCash ? pc.cash : null, clipped: pc.clipped } };
  // 기록·관리: 모든 기록 한 줄 타임라인(2026-10-21 디자인 시안 선택 — -records.js)
  renderManage(roots.manage, model, smodel, handlers, { currentHoldings, checkTrade, etDate, acctName: (x) => (acctOf(x) === KW ? '한국 계좌' : '미국 계좌') });
}
