// preview 전용 Portfolio 탭(2026-10-19). 라이브로 옮기지 않는다 — pipeline/site_ui/UI_DIFF.md 1절 portfolio.
//
// 나만 쓰기: Google 로그인(Firebase Auth) 뒤 Firestore `users/{uid}/portfolio/main` 문서 하나를 읽는다.
// 누가 읽을 수 있는지는 Firestore 규칙(pipeline/portfolio/firestore.rules)이 정한다 — 이 파일은 보호하지 않는다.
// 내 데이터는 GitHub 저장소에 올라가지 않는다(저장소에는 가짜 sample.json만). 로그인은 이 브라우저에서 로그아웃할 때까지 유지한다
// (2026-10-22 사용자 결정 — 예전 '이 탭에서만'은 Portfolio를 열 때마다 다시 로그인해야 해 바꿈). 데이터를 누가 읽는지는 그대로
// Firestore 보안 규칙(소유자 이메일 한 개)이 정한다. 같은 브라우저를 쓰는 다른 사람이 볼 수 있으니 공용 컴퓨터에서는 로그아웃한다.
// 위 구역(원칙·실제 자산·관심 종목·모의 운용 기록)은 올린 값만 보여 준다. 전략 비교 구역(2026-10-20)은 따로 저장하는 묶음 문서
// users/{uid}/portfolio/strategy_N 과 공개 일별 기록으로 계산한다 — preview-only-portfolio-strategy.js, 설계 STRATEGY_DESIGN.md.
import { initializeApp } from 'https://www.gstatic.com/firebasejs/10.12.2/firebase-app.js';
import { getAuth, GoogleAuthProvider, signInWithPopup, signOut, onAuthStateChanged, setPersistence, browserLocalPersistence }
  from 'https://www.gstatic.com/firebasejs/10.12.2/firebase-auth.js';
import { getFirestore, doc, getDoc, setDoc, updateDoc, deleteField, serverTimestamp, runTransaction }
  from 'https://www.gstatic.com/firebasejs/10.12.2/firebase-firestore.js';
import { toEngineInput } from './preview-only-portfolio-strategy.js?v=27';
import { renderTabs, etDate, autoOpen, prevMonth } from './preview-only-portfolio-home.js?v=105';
import { parseCSV, importTable } from './preview-only-portfolio-import.js?v=1';
import { replay, ENGINE_VERSION } from './preview-only-portfolio-engine.js?v=14';
import { attachActual } from './preview-only-portfolio-actual.js?v=18';
import { firebaseConfig } from './preview-only-portfolio-config.js?v=2';

const $ = (id) => document.getElementById(id);

// ---- 그리기: 모든 글자는 textContent로 넣는다 ----
function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null && text !== '') e.textContent = text;
  return e;
}
const num = (v) => typeof v === 'number' ? v.toLocaleString('ko-KR', { maximumFractionDigits: 4 }) : (v == null ? '' : String(v));
function table(t, heads, rows) {
  t.textContent = '';
  const tr = el('tr');
  heads.forEach((h) => tr.appendChild(el('th', null, h)));
  const thead = el('thead'); thead.appendChild(tr); t.appendChild(thead);
  const tbody = el('tbody');
  if (!rows.length) {
    const r0 = el('tr'), td = el('td', 'pf-empty', '아직 없습니다.');
    td.colSpan = heads.length; r0.appendChild(td); tbody.appendChild(r0);
  }
  rows.forEach((cells) => {
    const r = el('tr');
    cells.forEach((c) => r.appendChild(el('td', typeof c === 'number' ? 'pf-num' : null, num(c))));
    tbody.appendChild(r);
  });
  t.appendChild(tbody);
}

function render(d) {
  $('pf-sample').hidden = !d.sample;
  $('pf-updated').textContent = d.updated ? '갱신 ' + d.updated : '';

  const pr = $('pf-principles'); pr.textContent = '';
  const ol = el('ol', 'pf-principles');
  (d.principles || []).forEach((p) => {
    const li = el('li'); li.appendChild(el('strong', null, p.title)); li.appendChild(el('p', null, p.body)); ol.appendChild(li);
  });
  pr.appendChild((d.principles || []).length ? ol : el('p', 'pf-empty', '아직 없습니다.'));

  const h = d.holdings || {};
  $('pf-holdings-asof').textContent = h.asOf ? h.asOf + ' 기준' : '';
  $('pf-holdings-note').textContent = h.note || '';
  table($('pf-holdings'), ['종목', '티커', '수량', '평균 단가', '통화', '계좌'],
    (h.rows || []).map((r) => [r.name, r.ticker, r.qty, r.avgPrice, r.currency, r.account]));


  const sc = $('pf-scenarios'); sc.textContent = '';
  (d.scenarios || []).forEach((s) => {
    const box = el('article', 'pf-scenario');
    const head = el('h3', null, s.name);
    if (s.start) head.appendChild(el('small', null, s.start + ' 시작'));
    box.appendChild(head);
    box.appendChild(el('p', 'pf-note', s.rule));
    const wrap = el('div', 'pf-scroll'), t = el('table', 'pf-table');
    table(t, ['날짜', '거래', '티커', '수량', '가격', '메모'],
      (s.entries || []).map((x) => [x.date, x.action, x.ticker, x.qty, x.price, x.note]));
    wrap.appendChild(t); box.appendChild(wrap); sc.appendChild(box);
  });
  if (!(d.scenarios || []).length) sc.appendChild(el('p', 'pf-empty', '아직 없습니다.'));
}

// 올릴 데이터의 모양 검사 — 저장 전에 한다. 틀리면 저장하지 않는다.
const MAX_BYTES = 900 * 1024; // Firestore 문서 한도 1 MiB보다 작게
function validate(d) {
  const isObj = (x) => x && typeof x === 'object' && !Array.isArray(x);
  const arr = (x, name) => { if (x != null && !Array.isArray(x)) throw new Error(name + '은(는) 목록이어야 합니다.'); return x || []; };
  if (!isObj(d)) throw new Error('맨 바깥은 { }여야 합니다.');
  // 칸 값은 글자·숫자·참거짓·빈 값만 받는다({ }나 [ ]가 칸에 들어가면 화면에 [object Object]로 나온다)
  const leaf = (o, where) => Object.keys(o).forEach((k) => {
    const v = o[k];
    if (!(v == null || typeof v === 'string' || typeof v === 'boolean' || (typeof v === 'number' && isFinite(v)))) throw new Error(where + '.' + k + ' 값이 글자·숫자가 아닙니다.');
  });
  arr(d.principles, 'principles').forEach((x) => { if (!isObj(x)) throw new Error('principles 항목이 { }가 아닙니다.'); leaf(x, 'principles'); });
  if (d.holdings != null && !isObj(d.holdings)) throw new Error('holdings는 { }여야 합니다.');
  arr(d.holdings && d.holdings.rows, 'holdings.rows').forEach((x) => { if (!isObj(x)) throw new Error('holdings.rows 항목이 { }가 아닙니다.'); leaf(x, 'holdings.rows'); });
  arr(d.watchlist, 'watchlist').forEach((x) => { if (!isObj(x)) throw new Error('watchlist 항목이 { }가 아닙니다.'); leaf(x, 'watchlist'); });
  arr(d.scenarios, 'scenarios').forEach((x) => {
    if (!isObj(x)) throw new Error('scenarios 항목이 { }가 아닙니다.');
    const { entries, ...rest } = x;
    leaf(rest, 'scenarios');
    arr(entries, 'scenarios.entries').forEach((y) => { if (!isObj(y)) throw new Error('scenarios.entries 항목이 { }가 아닙니다.'); leaf(y, 'scenarios.entries'); });
  });
  if (d.sample != null && typeof d.sample !== 'boolean') throw new Error('sample 값은 true/false여야 합니다.');
  if (d.updated != null && typeof d.updated !== 'string') throw new Error('updated 값은 글자(날짜)여야 합니다.');
  if (d.holdings) { const { rows, ...rest } = d.holdings; leaf(rest, 'holdings'); }
  // 시작 전 실제 계좌 흐름(preStart, 2026-10-22 사용자 결정 A안): Robinhood CSV + 종가로 만든 9/30~시작일 일별 평가액·입출금. 개인 문서에만 둔다
  if (d.preStart != null) {
    const p = d.preStart;
    if (!isObj(p) || !isObj(p.endHoldings) || !isObj(p.spy)) throw new Error('preStart 모양이 맞지 않습니다.');
    const { days, endHoldings, spy, ...rest } = p;
    leaf(rest, 'preStart'); leaf(endHoldings, 'preStart.endHoldings'); leaf(spy, 'preStart.spy');
    const isDay = (x) => typeof x === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(x), fin = (x) => typeof x === 'number' && Number.isFinite(x);
    if (!isDay(p.from) || !isDay(p.base) || !isDay(p.end) || !(p.base < p.from && p.from <= p.end)) throw new Error('preStart 날짜(from·base·end)가 맞지 않습니다.');
    if (!fin(p.endCash) || !Object.values(endHoldings).every((q) => fin(q) && q > 0)) throw new Error('preStart 마지막 보유·현금이 숫자가 아닙니다.');
    let prev = '';
    arr(days, 'preStart.days').forEach((x) => {
      if (!isObj(x) || !isDay(x.d) || !(x.d > prev) || !fin(x.v) || !(x.v > 0) || !fin(x.f)) throw new Error('preStart.days 항목이 맞지 않습니다(날짜 오름차순, 평가액·입출금 숫자).');
      prev = x.d;
    });
    if (!days.length || days[0].d !== p.base || days[days.length - 1].d !== p.end) throw new Error('preStart.days의 처음·끝 날짜가 base·end와 다릅니다.');
  }
  return d;
}

function show(state, msg) {
  // state: 'out' 로그인 전 · 'in' 내용 보임. 'out'이면 화면에 남은 내용·계정을 모두 지운다.
  $('pf-lock').hidden = state === 'in';
  $('pf-body').hidden = state !== 'in';
  if (state !== 'in') {
    ['pf-principles', 'pf-holdings', 'pf-scenarios', 'pf-home', 'pf-manage', 'pf-account', 'pf-updated', 'pf-holdings-asof', 'pf-holdings-note', 'pf-upload-msg']
      .forEach((id) => { $(id).textContent = ''; });
    $('pf-sample').hidden = true;
    pending = null;
    $('pf-upload-confirm').hidden = true;
  }
  $('pf-msg').textContent = msg || '';
}

// 덮어쓰기 확인은 화면 안에서 한다(브라우저 확인 창을 쓰지 않는다): 파일을 고르면 무엇을 바꿀지 보여 주고
// "이대로 올리기"를 눌러야 저장한다(2026-10-21 사용자 요청 — 같은 파일을 두 번 고르던 방식에서 바꿈).
let pending = null;   // { save() } — 확인을 기다리는 올리기 하나
function askConfirm(what, save) {
  pending = { save };
  $('pf-upload-msg').textContent = what + ' 맞으면 "이대로 올리기"를 누르세요.';
  $('pf-upload-confirm').hidden = false;
}
function clearConfirm() { pending = null; $('pf-upload-confirm').hidden = true; }

// Excel(.xlsx·.xls)은 고를 때만 SheetJS를 cdnjs에서 불러와 첫 시트를 CSV 글자로 바꾼다(무결성 해시로 고정)
const XLSX_SRC = 'https://cdnjs.cloudflare.com/ajax/libs/xlsx/0.18.5/xlsx.full.min.js';
const XLSX_SRI = 'sha384-vtjasyidUo0kW94K5MXDXntzOJpQgBKXmE7e2Ga4LG0skTTLeBi97eFAXsqewJjw';
let xlsxLoading = null;
function loadXLSX() {
  if (window.XLSX) return Promise.resolve(window.XLSX);
  xlsxLoading ??= new Promise((resolve, reject) => {
    const sc = document.createElement('script');
    sc.src = XLSX_SRC; sc.integrity = XLSX_SRI; sc.crossOrigin = 'anonymous';
    sc.onload = () => (window.XLSX ? resolve(window.XLSX) : reject(new Error('Excel 읽기 도구가 비었습니다.')));
    sc.onerror = () => { xlsxLoading = null; reject(new Error('Excel 읽기 도구를 불러오지 못했습니다(네트워크).')); };
    document.head.appendChild(sc);
  });
  return xlsxLoading;
}
// 올린 파일 → 표 글자(CSV). JSON이면 null
async function fileToCSV(file) {
  const ext = (file.name.split('.').pop() || '').toLowerCase();
  if (ext === 'csv' || file.type === 'text/csv') return file.text();
  if (ext === 'xlsx' || ext === 'xls') {
    const X = await loadXLSX();
    const wb = X.read(new Uint8Array(await file.arrayBuffer()), { type: 'array' });
    const sh = wb.Sheets[wb.SheetNames[0]];
    if (!sh) throw new Error('첫 시트가 비었습니다.');
    return X.utils.sheet_to_csv(sh, { blankrows: false });
  }
  return null;
}
let currentMain = {};    // 지금 올라가 있는 원칙·보유·관심 종목 — CSV·Excel은 이 가운데 보유만 바꾼다
let mainUnreadable = false;   // 저장된 데이터를 읽지 못했다 — 이때 currentMain은 빈 값이라, 보유만 바꾸는 표(CSV·Excel)를 올리면 원칙·관심 종목이 빈 채로 덮어써진다(2026-12-10)
let refreshTabs = null;  // 올린 뒤 한눈에·기록·관리를 새 보유로 다시 그린다

if (!firebaseConfig.apiKey || !firebaseConfig.projectId || !firebaseConfig.authDomain || !firebaseConfig.appId) {
  show('out', '아직 설정 전입니다(pipeline/portfolio/SETUP.md).');
  $('pf-login').disabled = true;
} else {
  const app = initializeApp(firebaseConfig);
  const auth = getAuth(app);
  const db = getFirestore(app);
  const ref = (user) => doc(db, 'users', user.uid, 'portfolio', 'main');
  let gen = 0; // 로그인 상태가 바뀔 때마다 늘린다 — 늦게 끝난 옛 요청은 화면을 건드리지 않는다
  let quietOut = ''; // 다음 로그아웃 화면에 띄울 문구

  async function open(user, g) {
    $('pf-msg').textContent = '불러오는 중…';
    let snap;
    try {
      snap = await getDoc(ref(user));
    } catch (e) {
      if (g !== gen) return;
      if (e.code === 'permission-denied') {
        quietOut = '이 계정은 볼 수 없습니다.';
        try { await signOut(auth); } catch (_) { show('out', quietOut); }
      } else {
        quietOut = '불러오지 못했습니다(' + (e.code || e.message) + '). 다시 로그인해 보세요.';
        try { await signOut(auth); } catch (_) { show('out', quietOut); }
      }
      return;
    }
    if (g !== gen) return;
    show('in');
    $('pf-account').textContent = user.email || '';
    let main = {};
    mainUnreadable = false;
    if (!snap.exists()) { render({}); $('pf-updated').textContent = '아직 올린 데이터가 없습니다'; }
    else {
      try {
        const d = validate(JSON.parse(snap.data().json));
        render(d);
        main = d;
      } catch (e) {
        // 저장된 데이터가 깨져도 올리기 칸은 남겨 둔다 — 새 파일로 바꿔 복구한다
        render({});
        mainUnreadable = true;
        $('pf-upload-msg').textContent = '저장된 데이터를 읽지 못했습니다(' + e.message + '). 전체 데이터 파일(JSON)을 올려 바꾸세요. 표(CSV·Excel)는 원칙·관심 종목을 지우게 되어 받지 않습니다.';
      }
    }
    currentMain = main;
    refreshTabs = (m) => { if (g === gen && auth.currentUser === user) loadAll(user, g, m); };
    loadAll(user, g, main);
  }

  // ---- 전략 비교 ----
  // 묶음 문서 users/{uid}/portfolio/strategy_1, _2, … — 마지막 번호가 지금 묶음이다. 끝낸 묶음 뒤에는 새 번호로 시작한다.
  // 보안 규칙(pipeline/portfolio/firestore.rules)은 나만 읽고 쓰기다. 값은 고치고 지울 수 있다(2026-10-20 사용자 결정).
  const sref = (user, n) => doc(db, 'users', user.uid, 'portfolio', 'strategy_' + n);
  let ledger = null;   // 공개 일별 기록 — 한 번 받으면 이 탭에서 다시 받지 않는다(기록은 고치지 않으므로)
  async function loadLedger() {
    if (ledger) return ledger;
    const base = 'site_data/strategy_ledger/';
    const res = await fetch(base + 'index.json', { cache: 'no-cache' });
    if (!res.ok) throw new Error('index');
    const { sessions } = await res.json();
    const recs = await Promise.all(sessions.map(async (d) => {
      const r = await fetch(base + d + '.json');
      if (!r.ok) throw new Error('record');
      return r.json();
    }));
    ledger = recs;
    return recs;
  }
  // 새 기준(시범)의 날짜별 전체 카드 상태(2026-12-11): { 날짜: 파일 }. 회차 재확인(둘 다 통과)에 쓴다. 못 받은 날짜는 빠진다 —
  // 그 날짜를 쓰는 회차는 "새 기준 기록 없음"이 되어 판정 종목을 사지 않는다. 날짜 파일은 고치지 않으므로 받은 것은 다시 받지 않는다
  const revised = {};
  let revisedMissing = [];
  async function loadRevised() {
    try {
      const base = 'site_data/revised_ledger/';
      const res = await fetch(base + 'index.json', { cache: 'no-cache' });
      revisedMissing = [];
      if (res.status === 404) return revised;   // 아직 한 번도 만들지 않음 — 기록 없음이 맞다
      if (!res.ok) { revisedMissing = ['index']; return revised; }
      const { sessions } = await res.json();
      // 목록에 있는데 받지 못한 날짜는 따로 적는다 — "기록 없음"과 구분해 적립 확정을 막는다(dr r2)
      await Promise.all((sessions || []).filter((d) => !revised[d]).map(async (d) => {
        try { const r = await fetch(base + d + '.json'); if (r.ok) revised[d] = await r.json(); else revisedMissing.push(d); } catch (_) { revisedMissing.push(d); }
      }));
    } catch (_) { revisedMissing = ['index']; }
    return revised;
  }
  // 시가총액(다음 할 일 카드의 "시총 비중"): 공개 카드 데이터 site_data/stocks.json의 미국 기준 주식 수 × 종가. 못 받으면 빈 지도(그 방법만 계산 못 함)
  let caps = null, sharesMap = {};   // sharesMap: 오늘 카드의 미국 기준 주식 수(시총 비중 전략이 10/27 전 기록에 쓴다, 10-25)
  async function loadCaps() {
    if (caps) return caps;
    try {
      const res = await fetch('site_data/stocks.json', { cache: 'no-cache' });
      if (!res.ok) throw new Error('stocks');
      const { tickers } = await res.json();
      caps = Object.fromEntries((tickers || []).map((x) => [x.ticker, (x.shares?.usEquivalent || 0) * (x.price?.close || 0)]).filter(([, v]) => v > 0));
      sharesMap = Object.fromEntries((tickers || []).filter((x) => x.shares?.usEquivalent > 0).map((x) => [x.ticker, x.shares.usEquivalent]));
    } catch (_) { return {}; }
    return caps;
  }
  // 지난 날짜 원/달러(site_data/fx_history.json — 공개 자료, 2026-10-28). 못 받으면 null(그 구간 원화 미확정)
  let fxHist;
  async function loadFx() {
    if (fxHist !== undefined) return fxHist;
    try { const r = await fetch('site_data/fx_history.json', { cache: 'no-cache' }); fxHist = r.ok ? await r.json() : null; } catch (_) { fxHist = null; }
    return fxHist;
  }
  const iso = (v) => (v && typeof v.toDate === 'function' ? v.toDate().toISOString() : v ?? null);
  const plain = (data) => {
    const map = (m, f) => Object.fromEntries(Object.entries(m || {}).map(([k, v]) => [k, f(v)]));
    return {
      snapshot: { ...data.snapshot, createdAt: iso(data.snapshot && data.snapshot.createdAt) },
      deposits: map(data.deposits, (x) => ({ ...x, recordedAt: iso(x.recordedAt) })),
      scenarios: map(data.scenarios, (x) => ({ ...x, createdAt: iso(x.createdAt) })),
      closed: data.closed ? { ...data.closed, at: iso(data.closed.at) } : null,
    };
  };
  const newId = (p) => p + Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
  const why = (e) => (e && e.code === 'permission-denied' ? '규칙이 막았습니다. 새로고침한 뒤 다시 해 보세요.' : '저장하지 못했습니다(' + ((e && (e.code || e.message)) || '알 수 없음') + ').');

  // 실제 매매 기록: users/{uid}/portfolio/trades 문서 하나(고치기·지우기 가능, 규칙 firestore.rules). 모의 운용 계산과는 따로다.
  // 같은 문서의 picks: {'YYYY-MM': [티커…]}는 다음 할 일 카드에서 그달 살 종목으로 체크한 것(원칙 3, 2026-10-22).
  // promoted: {'YYYY-MM': [티커…]}는 주간 확인에서 ↑로 그달 구매 후보에 올린 종목(원칙 2, 2026-11-09).
  const tref = (user) => doc(db, 'users', user.uid, 'portfolio', 'trades');

  async function loadAll(user, g, main) {
    ['pf-home', 'pf-accounts', 'pf-manage'].forEach((id) => { $(id).textContent = '불러오는 중…'; });
    let records = [], recordsError = false;
    try { records = await loadLedger(); } catch (_) { recordsError = true; }
    const capsP = loadCaps();
    let n = 1, cur = null, closedCount = 0, trades = {}, tradesExist = false, picks = {}, unpicks = {}, promoted = {}, demoted = {}, ledger = {}, earmark = {}, autoLog = {}, approval = null;   // ledger: 한국 계좌 장부(2026-10-28)
    const allDeposits = {}, pastBundles = [];   // pastBundles: 끝낸 묶음(시작 뒤 수익률을 10/01부터 잇는 데 씀, 10-25)
    try {
      for (; n < 100; n++) {
        const s = await getDoc(sref(user, n));
        if (!s.exists()) break;
        cur = { no: n, data: s.data({ serverTimestamps: 'estimate' }) };
        if (cur.data.closed) {
          closedCount++;
          pastBundles.push({ no: n, snapshot: cur.data.snapshot, deposits: Object.fromEntries(Object.entries(cur.data.deposits || {}).map(([k, v]) => [k, { ...v, recordedAt: iso(v.recordedAt) }])) });
        }
        // 실제로 넣은 돈은 묶음을 끝내도 사라지지 않는다 — 한눈에 내 자산은 모든 묶음의 입금을 본다(dr r2)
        for (const [k, v] of Object.entries(cur.data.deposits || {})) allDeposits['b' + n + ':' + k] = { ...v, recordedAt: iso(v.recordedAt), ...(v.cancels ? { cancels: 'b' + n + ':' + v.cancels } : {}) };
      }
      const ts = await getDoc(tref(user));
      if (ts.exists()) {
        tradesExist = true;
        const td = ts.data({ serverTimestamps: 'estimate' });
        const e = td.entries || {};
        picks = td.picks || {};
        unpicks = td.unpicks || {};   // 새 기준 회차의 구매 후보 가운데 그달 체크를 푼 종목(2026-12-12)
        promoted = td.promoted || {};
        earmark = td.earmark || {};   // 종목별 적립(2026-11-29, 달 → 티커 → {amt, from, computedAt, engineVersion})
        autoLog = td.autoLog || {};   // 키움 주문 프로그램의 주문 기록(읽기만 — 쓰는 쪽은 프로그램)
        approval = td.approval || null;   // 이번 주 주문 승인(2026-12-13, 마지막 승인만 — 쓰는 쪽은 이 화면, 읽는 쪽은 주문 프로그램)
        demoted = td.demoted || {};   // 구매 후보에서 ↓로 그달 내린 점검일 후보(2026-11-09)
        trades = Object.fromEntries(Object.entries(e).map(([k, v]) => [k, { ...v, recordedAt: iso(v.recordedAt) }]));
        ledger = Object.fromEntries(Object.entries(td.ledger || {}).map(([k, v]) => [k, { ...v, recordedAt: iso(v.recordedAt) }]));
      }
    } catch (e) {
      if (g === gen) ['pf-home', 'pf-accounts', 'pf-manage'].forEach((id) => { $(id).textContent = '불러오지 못했습니다(' + (e.code || e.message) + '). 규칙을 새로 게시했는지 확인하세요(SETUP.md 7절).'; });
      return;
    }
    if (g !== gen) return;
    const bundle = cur ? plain(cur.data) : null;
    const no = !cur ? 1 : cur.data.closed ? cur.no + 1 : cur.no;
    const ref = sref(user, no);
    const byId = (bundle && bundle.scenarios) || {};
    let result = null, calcError = null;
    if (bundle && !bundle.closed && records.length) {
      // 원칙 시나리오(숨김)를 같이 돌리고, 실제 매매 기록으로 "내 실제 계좌" 줄을 A 뒤에 넣는다(사용자 결정 10-21)
      if (Object.values(bundle.scenarios || {}).some((s) => s.params?.buyMode === 'cap')) await loadCaps();   // 시총 비중 전략이 있으면 주식 수를 먼저 받는다
      try { result = attachActual(replay(toEngineInput(bundle, records, { plan: true, shares: sharesMap, ledger, trades })), { records, bundle, trades, ledger }); } catch (e) { calcError = e.message; }
    }
    const reload = async () => { if (g === gen && auth.currentUser === user) await loadAll(user, g, main); };
    const act = (f) => async (...a) => {
      try { await f(...a); } catch (e) { throw new Error(why(e)); }
      await reload();
    };
    const addTrade = async (entry) => {
      if (!tradesExist) { await setDoc(tref(user), { entries: {} }, { merge: true }); tradesExist = true; }   // merge — 체크(picks)만 있는 문서를 지우지 않게   // 다음 단계가 실패해 다시 눌러도 빈 문서를 또 만들지 않게
      const k = newId('t');
      await updateDoc(tref(user), { ['entries.' + k]: { ...entry, recordedAt: serverTimestamp() } });
    };
    // 한국 계좌 장부(2026-10-28): 사건 하나 = ledger.<id>. 정정은 취소 기록과 새 기록(root·replaces)을 한 번의 갱신으로 쓴다(원자적)
    const ensureTrades = async () => { if (!tradesExist) { await setDoc(tref(user), { entries: {} }, { merge: true }); tradesExist = true; } };
    const ledgerAdd = async (ev) => { await ensureTrades(); await updateDoc(tref(user), { ['ledger.' + newId('l')]: { ...ev, recordedAt: serverTimestamp() } }); };
    const ledgerCancel = async (id) => updateDoc(tref(user), { ['ledger.' + newId('x')]: { cancels: id, recordedAt: serverTimestamp() } });
    const ledgerCorrect = async (id, root, ev) => updateDoc(tref(user), {
      ['ledger.' + newId('x')]: { cancels: id, recordedAt: serverTimestamp() },
      ['ledger.' + newId('l')]: { ...ev, root, replaces: id, recordedAt: serverTimestamp() },
    });
    // 지운 입금을 가리키는 예전 취소 기록도 같이 지운다
    const cancelsOf = (id) => Object.entries((bundle && bundle.deposits) || {}).filter(([, d]) => d.cancels === id).map(([k]) => k);
    // 그달 적립을 처음 한 번만 적는다(dr r14): 서버 값을 다시 읽어, 이미 적혀 있으면 그 값을 쓰고, 지난달 자동 주문이 끝나지 않았으면 적지 않는다.
    // 두 탭·두 기기가 동시에 적어도 먼저 적힌 값이 남는다
    const writeEarmark = async (month, em) => {
      const got = await runTransaction(db, async (tx) => {
        const d = await tx.get(tref(user)), cur = d.exists() ? d.data() : {};
        if (cur.earmark && cur.earmark[month]) return cur.earmark[month];
        if (autoOpen(cur.autoLog, prevMonth(month)).length) return null;
        tx.set(tref(user), { earmark: { [month]: em } }, { merge: true });
        return em;
      });
      tradesExist = true;
      if (got) earmark[month] = got;
      return got;
    };
    const handlers = {
      // 모든 값은 고치고 지울 수 있다(사용자 결정 10-20). 기록 시각(recordedAt·createdAt)은 반영일·출발일을 정하므로 고칠 때 그대로 둔다.
      create: act((snap) => setDoc(ref, { snapshot: { ...snap, createdAt: serverTimestamp() }, deposits: {}, scenarios: {} })),
      editSnapshot: act((snap) => updateDoc(ref, { 'snapshot.date': snap.date, 'snapshot.holdings': snap.holdings, 'snapshot.cash': snap.cash, 'snapshot.holdOnly': snap.holdOnly })),
      // 출금은 같은 입금 지도에 kind:'withdraw'(금액은 양수) — 엔진·실제 계좌가 음수 흐름으로 본다(2026-10-22)
      deposit: act((amount, kind, forMonth) => updateDoc(ref, { ['deposits.' + newId(kind === 'withdraw' ? 'w' : 'd')]: { amount, ...(kind === 'withdraw' ? { kind: 'withdraw' } : {}), ...(kind !== 'withdraw' && forMonth ? { forMonth } : {}), recordedAt: serverTimestamp() } })),   // forMonth: 미리 넣은 돈의 몫 달(10-25)
      editDeposit: act((id, amount) => updateDoc(ref, { ['deposits.' + id + '.amount']: amount })),
      deleteDeposit: act((id) => updateDoc(ref, Object.fromEntries([id, ...cancelsOf(id)].map((k) => ['deposits.' + k, deleteField()])))),
      scenario: act((sc) => updateDoc(ref, { ['scenarios.' + newId('s')]: { ...sc, createdAt: serverTimestamp(), engineVersion: ENGINE_VERSION } })),
      deleteScenario: act((id) => updateDoc(ref, { ['scenarios.' + id]: deleteField() })),
      // 전략 고치기: 이름·전략·설정만 바꾸고 만든 시각은 그대로(순서·색 자리 유지). 엔진 판도 지금 것으로
      editScenario: act((id, sc) => updateDoc(ref, { ['scenarios.' + id + '.name']: sc.name, ['scenarios.' + id + '.strategy']: sc.strategy,
        ['scenarios.' + id + '.params']: sc.params, ['scenarios.' + id + '.engineVersion']: ENGINE_VERSION })),
      close: act(() => updateDoc(ref, { closed: { reason: 'correction', at: serverTimestamp() } })),
      trade: act((t) => addTrade(t)),
      // 계좌·수수료는 고치는 폼이 넘길 때만 쓴다(넘기지 않으면 그대로 — 키움 매매가 Robinhood로 바뀌지 않게, dr)
      editTrade: act((id, t) => updateDoc(tref(user), Object.fromEntries([...['date', 'ticker', 'side', 'qty', 'price'].map((f) => ['entries.' + id + '.' + f, t[f]]),
        ...(t.account !== undefined ? [['entries.' + id + '.account', t.account === 'kw' ? 'kw' : 'rh']] : []),
        ...(t.fee !== undefined ? [['entries.' + id + '.fee', Number(t.fee) > 0 ? Number(t.fee) : 0]] : [])]))),
      ledgerAdd: act((ev) => ledgerAdd(ev)),
      ledgerCancel: act((id) => ledgerCancel(id)),
      ledgerCorrect: act((id, root, ev) => ledgerCorrect(id, root, ev)),
      deleteTrade: act((id) => updateDoc(tref(user), Object.fromEntries([id, ...Object.entries(trades).filter(([, x]) => x.cancels === id).map(([k]) => k)].map((k) => ['entries.' + k, deleteField()])))),
      // 그달 살 종목 체크(문서가 없으면 만든다 — merge라 매매 기록은 그대로). 계산에 쓰이지 않으므로 전체를 다시 불러오지 않고
      // 저장한 값만 바꿔 화면을 다시 그린다(2026-10-23 — 체크할 때마다 "불러오는 중…"으로 깜빡이던 것)
      // em(있을 때만): 그달 적립을 처음 적는 조각 — 체크와 한 번에 쓴다(이미 적힌 달에는 넘기지 않는다)
      pick: async (month, list, em) => {
        try { await setDoc(tref(user), { picks: { [month]: list } }, { merge: true }); } catch (e) { throw new Error(why(e)); }
        tradesExist = true;
        picks[month] = list;
        if (em) { try { await writeEarmark(month, em); } catch (_) { /* 체크는 저장됐다 — 적립은 다음 저장·내보내기 때 다시 적는다 */ } }
        if (g === gen && auth.currentUser === user) draw();
      },
      // 새 기준 회차(2026-12-12): 구매 후보 가운데 체크를 푼 종목만 적는다 — 체크(picks)와 같은 방식
      unpick: async (month, list, em) => {
        try { await setDoc(tref(user), { unpicks: { [month]: list } }, { merge: true }); } catch (e) { throw new Error(why(e)); }
        tradesExist = true;
        unpicks[month] = list;
        if (em) { try { await writeEarmark(month, em); } catch (_) { /* 체크는 저장됐다 — 적립은 다음 저장·내보내기 때 다시 적는다 */ } }
        if (g === gen && auth.currentUser === user) draw();
      },
      // 그달 적립만 적는다(주문 내보내기 — 체크 목록은 건드리지 않는다, dr r14)
      earmark: async (month, em) => {
        // 서버가 정한 값(이미 있으면 그 값, 지난달 미완료 주문이 있으면 null)을 돌려준다. 내보내기 안내가 화면에 남도록 다시 그리지 않는다(dr r15)
        try { return await writeEarmark(month, em); } catch (e) { throw new Error(why(e)); }
      },
      // 주간 확인 종목을 그달 구매 후보로 올리고 내리기 — 체크와 같은 방식(merge 저장 후 다시 그리기만)
      // field: 'promoted'(주간 확인에서 올린 종목) 또는 'demoted'(점검일 후보에서 내린 종목)
      promote: async (month, list, field = 'promoted') => {
        if (field !== 'promoted' && field !== 'demoted') throw new Error('알 수 없는 목록');
        try { await setDoc(tref(user), { [field]: { [month]: list } }, { merge: true }); } catch (e) { throw new Error(why(e)); }
        tradesExist = true;
        (field === 'promoted' ? promoted : demoted)[month] = list;
        if (g === gen && auth.currentUser === user) draw();
      },
      // 이번 주 주문 승인(kiwoom-trader DESIGN '승인 문서'): approval 칸 하나를 통째로 바꾼다(merge로 섞지 않는다 — 앞 승인의 칸이 남으면 안 된다). 다시 그리지 않는다(승인 칸이 스스로 그린다)
      approve: async (d) => {
        try { await setDoc(tref(user), { approval: d }, { mergeFields: ['approval'] }); } catch (e) { throw new Error(why(e)); }
        tradesExist = true;
        model.approval = d;
      },
      // 화면이 보던 그 승인만 지운다(다른 탭·기기에서 다시 승인했으면 지우지 않는다, dr r1)
      cancelApproval: async (seen) => {
        let gone = false;
        try {
          gone = await runTransaction(db, async (tx) => {
            const d = await tx.get(tref(user)), cur = d.exists() ? d.data().approval : null;
            if (!cur) return true;
            if (!seen || cur.inputDigest !== seen.inputDigest || cur.createdAt !== seen.createdAt) return false;
            tx.set(tref(user), { approval: deleteField() }, { mergeFields: ['approval'] });
            return true;
          });
        } catch (e) { throw new Error(why(e)); }
        if (!gone) throw new Error('다른 화면에서 승인이 바뀌었습니다. 새로 고친 뒤 확인하세요.');
        model.approval = null;
      },
      goto: (tab) => selectTab(tab),
    };
    const model = { main, trades, result, bundle, byId, records, now: Date.now(), allDeposits, pastBundles, picks, unpicks, promoted, demoted, earmark, autoLog, approval, caps: await capsP, ledger, fxHistory: await loadFx(), revised: await loadRevised(), revisedMissing };
    // 다시 불러오지 않고 다시 그리기(picks처럼 계산과 무관한 값만 바뀐 때)
    function draw() {
      renderTabs({ home: $('pf-home'), accounts: $('pf-accounts'), manage: $('pf-manage') }, model,
        { bundle, bundleNo: no, closedCount, records, recordsError, calcError, holdingsRows: (main.holdings && main.holdings.rows) || [] }, handlers);
    }
    draw();
  }

  // ---- 하위 탭 ----
  const TAB_KEY = 'pf-tab';
  function selectTab(name) {
    // 없어진 탭(원칙·관심 종목은 2026-10-21 한눈에 아래 접는 칸으로 옮김)을 기억하고 있으면 한눈에로
    if (!document.querySelector(`.pf-tabpanel[data-panel="${name}"]`)) name = 'home';
    document.querySelectorAll('.pf-tabs [role=tab]').forEach((b) => b.setAttribute('aria-selected', String(b.dataset.tab === name)));
    document.querySelectorAll('.pf-tabpanel').forEach((p) => { p.hidden = p.dataset.panel !== name; });
    try { sessionStorage.setItem(TAB_KEY, name); } catch (_) { /* 저장 못 해도 탭은 바뀐다 */ }
    window.scrollTo({ top: 0 });
  }
  document.querySelectorAll('.pf-tabs [role=tab]').forEach((b) => b.addEventListener('click', () => selectTab(b.dataset.tab)));
  try { const t = sessionStorage.getItem(TAB_KEY); if (t) selectTab(t); } catch (_) { /* 기본 탭 */ }

  // 로그인 유지 방식(이 브라우저에서 계속 — 사용자 결정 10-22)을 먼저 정하고 나서 로그인 상태를 본다
  let persisted = true;
  try { await setPersistence(auth, browserLocalPersistence); } catch (_) { persisted = false; }
  if (!persisted) {
    show('out', '이 브라우저에서는 로그인을 저장할 수 없어 열지 않습니다(사생활 보호 모드·저장소 차단을 확인하세요).');
    $('pf-login').disabled = true;
  } else onAuthStateChanged(auth, (user) => {
    gen += 1;
    if (user) open(user, gen);
    else { show('out', quietOut); quietOut = ''; }
  });

  if (persisted) $('pf-login').disabled = false; // 준비가 끝난 뒤에만 누를 수 있다(HTML에서는 꺼져 있다)
  if (persisted) $('pf-login').addEventListener('click', async () => {
    $('pf-login').disabled = true;
    $('pf-msg').textContent = '';
    try {
      await signInWithPopup(auth, new GoogleAuthProvider());
    } catch (e) {
      if (e.code !== 'auth/popup-closed-by-user' && e.code !== 'auth/cancelled-popup-request') {
        $('pf-msg').textContent = '로그인하지 못했습니다(' + (e.code || e.message) + ').';
      }
    } finally { $('pf-login').disabled = false; }
  });

  $('pf-logout').addEventListener('click', async () => {
    quietOut = '로그아웃했습니다.';
    try { await signOut(auth); } catch (e) { show('out', '로그아웃하지 못했습니다(' + (e.code || e.message) + ').'); }
  });

  // 데이터 올리기: JSON 파일(형식은 pipeline/portfolio/sample.json)은 내 문서를 통째로 바꾼다. CSV·Excel(2026-10-21)은
  // Robinhood 거래 내역이나 보유 표에서 '올린 보유'만 만들어 바꾸고 원칙·관심 종목은 그대로 둔다(preview-only-portfolio-import.js).
  // 순서: 읽기 → 모양 검사 → 두 번 고르기 확인 → 화면에 그려 보기 → 저장. 앞 단계가 틀리면 저장하지 않는다.
  $('pf-upload').addEventListener('change', async (e) => {
    const input = e.target, file = input.files[0];
    input.value = '';
    const user = auth.currentUser, g = gen;
    if (!file || !user) return;
    clearConfirm();
    if (file.size > MAX_BYTES) { $('pf-upload-msg').textContent = '파일이 너무 큽니다(900KB 이하).'; return; }
    const current = () => g === gen && auth.currentUser === user; // 로그인 상태가 그대로인지 — 아니면 화면을 건드리지 않는다
    let d, text, json, what = null;
    try {
      const csv = await fileToCSV(file);
      if (csv == null) {
        text = await file.text();
        d = validate(JSON.parse(text));
      } else {
        if (mainUnreadable) {   // "원칙·관심 종목은 그대로"라고 안내하면서 실제로는 비우게 된다 — 전체 파일만 받는다
          if (current()) $('pf-upload-msg').textContent = '저장된 데이터를 읽지 못한 상태라 표(CSV·Excel)는 올릴 수 없습니다 — 원칙·관심 종목이 지워집니다. 전체 데이터 파일(JSON)을 올려 주세요.';
          return;
        }
        text = csv;
        const res = importTable(parseCSV(csv));
        const today = etDate(Date.now());
        const holdings = { ...res.holdings, asOf: res.holdings.asOf || today + ' 올린 표 기준' };
        d = validate({ ...currentMain, holdings, updated: today });
        what = res.summary + ' 원칙·관심 종목은 그대로 두고 "올린 보유"만 바꿉니다.' + (res.warnings.length ? ' ⚠ ' + res.warnings.join(' · ') + '.' : '');
      }
      json = JSON.stringify(d);
    } catch (err) {
      if (!current()) return;
      $('pf-upload-msg').textContent = err instanceof SyntaxError ? 'JSON 형식이 아닙니다.' : '읽지 못했습니다: ' + err.message;
      return;
    }
    if (!current()) return;
    if (new TextEncoder().encode(json).length > MAX_BYTES) { $('pf-upload-msg').textContent = '데이터가 너무 큽니다(900KB 이하).'; return; }
    const n = d.holdings?.rows?.filter((r) => r.ticker).length ?? 0;
    askConfirm(what || `${file.name}: 원칙 ${(d.principles || []).length}개 · 보유 ${n}종목 · 관심 종목 ${(d.watchlist || []).length}개로 지금 데이터를 통째로 바꿉니다.`, async () => {
      if (!current()) return;
      input.disabled = true;
      try {
        render(d); // 그려 보다 실패하면 저장하지 않는다
        // 여기까지 오면 저장을 보낸다. 보낸 뒤 로그아웃해도 저장은 취소되지 않고, 결과 문구만 띄우지 않는다.
        await setDoc(ref(user), { json, uploaded: serverTimestamp() });
        currentMain = d;
        mainUnreadable = false;
        if (current()) { $('pf-upload-msg').textContent = file.name + '을(를) 올렸습니다.'; if (refreshTabs) refreshTabs(d); }
      } catch (err) {
        if (current()) $('pf-upload-msg').textContent = '올리지 못했습니다(' + (err.code || err.message) + '). 새로고침하면 저장된 데이터가 보입니다.';
      } finally { input.disabled = false; }
    });
  });
  $('pf-upload-ok').addEventListener('click', async () => {
    const p = pending; clearConfirm();
    if (p) await p.save();
  });
  $('pf-upload-cancel').addEventListener('click', () => { clearConfirm(); $('pf-upload-msg').textContent = '올리지 않았습니다.'; });
}
