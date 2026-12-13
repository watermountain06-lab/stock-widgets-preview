// preview 전용 기능(2026-10-17). 라이브(stock-widgets-redesign)로 옮기지 않는다 — pipeline/site_ui/UI_DIFF.md.
// index.html은 `preview-only:range` 꼬리표가 붙은 줄로만 이 파일과 연결된다(파일 싣기 2줄, 필터 1줄, 초기화 1줄).
//
// 순위 구간 고르기: [전체] [1~100위] … [401~500위](100위 단위, 2026-10-28 500위까지, 같은 날 드롭다운으로 바꿈). 그날 시총 순위(d.rank)로 행을 거른다. 탭 4개·검색·즐겨찾기와
// 함께 걸리고, 순위 칸 숫자의 기준(전체 등록 종목)은 바꾸지 않는다 — 보이는 행만 줄인다(2026-10-17 dr 합의).
// 고른 구간은 저장하지 않는다(사용자 결정).
// 처음 열면 1~100위다(2026-11-08 사용자 결정 — "전체"가 기본이면 폰에서 홈이 324줄·30,000px로 펼쳐졌다; 벤치마크 1단계).
window.PreviewOnly = (function () {
  // 카드가 아직 없는 구간도 미리 둔다(사용자 결정 2026-10-28 — 카드가 늘어날 것). 500위를 넘으면 여기에 더한다.
  var RANGES = [['all', '전체']];
  for (var lo = 1; lo <= 401; lo += 100) RANGES.push([lo + '-' + (lo + 99), lo + '~' + (lo + 99) + '위']);
  var range = '1-100';

  function filter(d) {
    if (range === 'all') return true;
    var lohi = range.split('-');
    return d.rank >= +lohi[0] && d.rank <= +lohi[1];
  }

  // "분석 대상 N개 종목" 줄을 왼쪽 글자 + 오른쪽 드롭다운으로 바꾼다(2026-10-28 사용자가 고른 시안 B — 구간이 늘어도 한 칸).
  // index.html의 그 줄은 라이브와 같은 모양 그대로 둔다. 구간별 종목 수는 페이지의 공개 데이터(window.StockData)에서 센다.
  function counts() {
    var rows = (window.StockData && window.StockData.stocks) || [];
    var out = { all: rows.length };
    RANGES.slice(1).forEach(function (r) {
      var lohi = r[0].split('-');
      out[r[0]] = rows.filter(function (d) { return d.rank >= +lohi[0] && d.rank <= +lohi[1]; }).length;
    });
    return out;
  }

  // 자리(2026-10-28, /design 시안 A + Fable): 드롭다운은 "즐겨찾기만 보기" 옆에 둔다 → [즐겨찾기][시총 순위 ▾] ··· [검색].
  // "분석 대상 N개 종목" 줄은 숨긴다(개수는 드롭다운이 보여 준다). ETF·ETN 주석 줄은 표 아래 각주로 옮긴다.
  // index.html의 그 줄들은 라이브와 같은 모양 그대로 두고, 이 파일이 화면에서만 옮긴다.
  function init(rerender) {
    var count = document.getElementById('ticker-count');
    if (!count) return;
    var line = count.parentNode;
    line.classList.add('range-count-line');
    var fav = document.querySelector('.fav-toggle');
    var group = document.createElement('div');
    group.className = 'range-group';
    if (fav) { fav.parentNode.insertBefore(group, fav); group.appendChild(fav); }
    else line.parentNode.insertBefore(group, line);
    var note = line.previousElementSibling, panelBox = document.getElementById('data-panel');
    if (note && /ETF/.test(note.textContent) && panelBox) {
      note.classList.add('range-footnote');
      panelBox.parentNode.insertBefore(note, panelBox.nextSibling);
    }

    var n = counts();
    var wrap = document.createElement('div');
    wrap.className = 'range-dd';
    wrap.innerHTML =
      '<button type="button" class="range-dd-btn" aria-haspopup="listbox" aria-expanded="false" aria-controls="range-dd-list">' +
        '<span class="range-dd-key">시총 순위</span><strong class="range-dd-val"></strong><span class="range-dd-n"></span>' +
        '<svg aria-hidden="true" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9l6 6 6-6"/></svg>' +
      '</button>' +
      '<div class="range-dd-list" id="range-dd-list" role="listbox" aria-label="시총 순위 구간" hidden>' +
        RANGES.map(function (r) {
          var empty = r[0] !== 'all' && !n[r[0]];
          return '<button type="button" class="range-dd-opt" role="option" data-range="' + r[0] + '"' +
            (empty ? ' aria-disabled="true"' : '') + ' aria-selected="' + (r[0] === range) + '">' +
            '<span>' + r[1] + '</span><span class="range-dd-count">' + (empty ? '카드 없음' : n[r[0]]) + '</span></button>';
        }).join('') +
      '</div>';
    group.appendChild(wrap);

    var btn = wrap.querySelector('.range-dd-btn'), list = wrap.querySelector('.range-dd-list');
    var opts = [].slice.call(list.querySelectorAll('.range-dd-opt'));
    function paint() {
      var cur = RANGES.filter(function (r) { return r[0] === range; })[0];
      btn.querySelector('.range-dd-val').textContent = cur[1];
      btn.querySelector('.range-dd-n').textContent = n[range];
      opts.forEach(function (o) { o.setAttribute('aria-selected', o.dataset.range === range); });
    }
    function open(v) {
      list.hidden = !v;
      btn.setAttribute('aria-expanded', v);
      if (v) (list.querySelector('[aria-selected="true"]') || opts[0]).focus();
    }
    paint();

    btn.addEventListener('click', function () { open(list.hidden); });
    list.addEventListener('click', function (e) {
      var o = e.target.closest('[data-range]');
      if (!o || o.getAttribute('aria-disabled') === 'true') return;
      open(false);
      btn.focus();
      if (o.dataset.range === range) return;
      range = o.dataset.range;
      paint();
      rerender();
    });
    // 키보드: 목록 안에서 ↑↓로 옮기고 Esc로 닫는다(목록에만 단다)
    list.addEventListener('keydown', function (e) {
      var live = opts.filter(function (o) { return o.getAttribute('aria-disabled') !== 'true'; });
      var i = live.indexOf(document.activeElement);
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        e.preventDefault();
        live[(i + (e.key === 'ArrowDown' ? 1 : live.length - 1)) % live.length].focus();
      } else if (e.key === 'Escape') {
        open(false);
        btn.focus();
      }
    });
    document.addEventListener('click', function (e) { if (!list.hidden && !wrap.contains(e.target)) open(false); });
  }

  // 홈의 "둘 다 통과"(2026-12-13 사용자 결정, preview-only:both): 지금 판정(적정~저평가 이상)과 새 기준(시범)을 모두 통과한 종목.
  // 시총 200위 제한은 Portfolio 구매 후보에만 있고 여기에는 없다. 자료는 Tracking 새 기준 보기와 같은 파일(NewTracking)이고,
  // 지금 판정 쪽은 매수 기준가 칸의 자료(ValueGap)다. 두 자료의 날짜가 다르면 함께 통과했는지 알 수 없어 비운다(Tracking과 같은 규칙).
  var both = (function () {
    var LABEL = '저평가', WIDE = '저평가 후보', st = null;   // 탭 이름(2026-12-13 사용자 결정): 둘 다 통과한 종목이 '저평가', 지금 판정만 통과한 넓은 무리가 '저평가 후보'. 초저평가 탭은 뺀다(index.html 꼬리표 줄)
    // 자료 파일이 이 파일보다 늦게 실릴 수 있어(value-data.js는 본문 끝) 처음 쓸 때 계산한다
    function state() {
      var N = window.NewTracking, V = window.ValueGap;
      if (st || !N || !V) return st || { ok: false, set: {} };
      var ok = !!N.asOf && N.asOf === V.asOf, now = {}, set = {};
      if (ok) {
        V.stocks.forEach(function (s) { now[s.ticker] = 1; });
        N.list.forEach(function (x) { if (!x.err && now[x.ticker]) set[x.ticker] = 1; });
      }
      return (st = { ok: ok, set: set });
    }
    var MISMATCH = '지금 판정과 보수 기준 자료의 날짜가 달라 확인하지 못했습니다';
    return {
      on: !!window.NewTracking, label: LABEL, wide: WIDE,
      is: function (d) { return !!state().set[d.ticker]; },
      // 매수 기준가 칸: value-gap.js가 그리기 전에 목록과 분기 기록을 '저평가'(둘 다 통과) 기준으로 바꾼다.
      // 분기 기록은 보수 기준 기록이 시작된 분기부터만 있고, 그 분기에 보수 기준 목록에 든 적이 있는 종목만 남긴다.
      // 진입일·진입가는 보수 기준에 든 날이 더 늦으면 그날 종가로 바꾼다(둘 다 통과한 첫날)
      gap: function () {
        var V = window.ValueGap, N = window.NewTracking;
        if (!V || !N) return;
        var set = state().set, q = function (d) { return d.slice(0, 4) + 'Q' + Math.ceil(Number(d.slice(5, 7)) / 3); };
        var calls = {};
        (N.calls || []).forEach(function (c) { if (c.kind === 'list' && (!calls[c.ticker] || c.start < calls[c.ticker].start)) calls[c.ticker] = c; });
        V.label = LABEL;
        V.stocks = V.stocks.filter(function (s) { return !!set[s.ticker]; });
        V.history = !N.start ? [] : V.history.filter(function (h) { return h.quarter >= q(N.start); }).map(function (h) {
          var stocks = h.stocks.filter(function (s) { return !!calls[s.ticker]; }).map(function (s) {
            var c = calls[s.ticker];
            if (c.start <= s.entryDate || c.startClose == null) return s;
            var o = {}; for (var k in s) o[k] = s[k];
            o.entryDate = c.start; o.entryPrice = c.startClose; o.change = s.current == null ? null : s.current / c.startClose - 1;
            return o;
          });
          var o = {}; for (var k in h) o[k] = h[k];
          o.stocks = stocks; o.under = stocks.length;
          return o;
        });
      },
      // 그린 뒤: 빈 목록 문구를 이 기준에 맞춘다
      gapText: function () {
        var root = document.getElementById('value-gap'), empty = root && root.querySelector('.vg-empty');
        if (empty) empty.textContent = state().ok ? '오늘은 저평가 종목이 없습니다.' : MISMATCH + '.';
      }
    };
  })();

  return { filter: filter, init: init, both: both };
})();

// Portfolio 메뉴(2026-10-19, preview-only:portfolio). 페이지마다 머리 메뉴 줄은 라이브와 같게 두고, 이 파일이 링크를 덧붙인다.
// index.html은 위 range 꼬리표 줄로, today.html·market-news.html은 `preview-only:portfolio` 꼬리표 줄로 이 파일을 싣는다.
(function () {
  function addLink() {
    var nav = document.querySelector('.site-header nav');
    if (!nav || nav.querySelector('[href="preview-only-portfolio.html"]')) return;
    var a = document.createElement('a');
    a.href = 'preview-only-portfolio.html';
    a.textContent = 'Portfolio';
    // 순서: Home · Tracking · Portfolio · 뉴스·영상(2026-10-22 사용자 결정) — 뉴스 링크 앞에 넣고, 없으면 끝에 붙인다
    var news = nav.querySelector('[href="market-news.html"]');
    nav.insertBefore(a, news);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', addLink);
  else addLink();
})();
