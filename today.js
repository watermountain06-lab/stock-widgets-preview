// Tracking 탭 (2026-10-09, 이전 Today). 값은 tracking-data.js(scripts/build_tracking.py)에서 온다.
// 위: 날짜 버튼 · 그날의 목록(칩 + 흐르는 카드, flow.js) · 관찰 목록 토글.
// 아래: 판정 성적표(판정일 종가 → 고른 날 종가 막대). 종목 상세 칸과 상세 표·변화 일지는 뺐다(2026-12-13 사용자 결정: 단순하게).
const stocks=window.StockData.stocks;
// T와 LBL은 보기 전환(window.trackingUse, preview-only-tracking-new.js의 '저평가' 보기)에서 바꾼다(2026-12-13)
let LBL='저평가 후보';
// 판정 성적표 탭(2026-12-13 사용자 결정): T.also가 있으면(저평가 보기) 성적표 칸에서 [저평가] [저평가 후보]를 골라 본다.
// 위쪽 목록·날짜는 T 그대로이고, 성적표만 고른 쪽(SX) 자료로 그린다
let scoreAlt=false,showOut=true;   // showOut: 성적표 막대에 그달 목록에서 나간 종목도 보일지(탭 줄 오른쪽 스위치, 2026-12-13 사용자 결정)
const SX=()=>scoreAlt&&T.also?T.also.data:T;
let T=window.TrackingData||{calls:[],journal:[],current:[],watch:[],detail:{},sessions:[],days:[],closes:{},judges:{}};
let day=T.days.length-1,index=0;
const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const md=d=>d?Number(d.slice(5,7))+'/'+Number(d.slice(8,10)):'';
const money=v=>'$'+Number(v).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2});
const pct=r=>r==null?'—':(r>0?'+':r<0?'−':'')+Math.abs(r*100).toFixed(1)+'%';
const cls=r=>r>0?'up':r<0?'down':'';
const name=t=>(stocks.find(s=>s.ticker===t)||{}).name||t;
const rank=t=>{const f=stocks.find(x=>x.ticker===t);return f&&f.rank!=null?Number(f.rank):1e9;};
// 카드 주소는 이 사이트의 stock-data.js href에서 읽는다(preview는 루트, 라이브는 cards/) — 화면 코드에 경로를 박지 않는다(2026-10-17)
const cardBase=(f=>f?f.href.slice(0,f.href.length-(f.ticker+'_full_widget.html').length):'')(stocks[0]);
const card=t=>((stocks.find(s=>s.ticker===t)||{}).href)||cardBase+encodeURIComponent(t)+'_full_widget.html';
// 홈 '평가 · 밴드 점수' 칸과 같은 표기
const bandText=b=>!b||b.pos==='none'?'밴드 없음':b.pos==='na'?'밴드 해당 없음':b.raw<-100?'밴드 표시 불가':'밴드 점수 '+String(b.score).replace('-','−');
const D=()=>T.days[day];
const tickers=()=>D()?D().list:[];
const session=()=>D()?D().session:T.asOf;
// 판정일부터 고른 날까지(그 전에 목록에서 나갔으면 나간 날까지)
// 같은 분기 안에 나갔다 다시 들어온 건은 한 건(gaps: [나간 날, 다시 들어온 날]) — 나가 있던 날을 고르면 그날 기준 '나감'(2026-10-24)
function callOn(c,s,X=T){
 if(c.start>s)return null;
 const gap=(c.gaps||[]).find(g=>g[0]<=s&&s<g[1]),ended=gap?true:!!(c.end&&c.end<=s),at=gap?gap[0]:ended?c.end:s,close=(X.closes[c.ticker]||{})[at];
 const back=(c.gaps||[]).filter(g=>g[1]<=s).map(g=>g[1]);
 return close==null?null:{...c,at,close,back,ret:close/c.startClose-1,open:!ended,days:X.sessions.indexOf(at)-X.sessions.indexOf(c.start)};
}

function renderDays(){
 const d=D(),latest=day===T.days.length-1;
 document.getElementById('tk-title').textContent=latest?'지금 '+LBL+' 목록':md(d.session)+' '+LBL+' 목록';
 document.getElementById('tk-meta').textContent=md(d.session)+' 종가 · '+d.list.length+'종목';
 document.getElementById('tk-days').innerHTML=T.days.map((x,i)=>`<button type="button" aria-pressed="${i===day}" data-day="${i}"><strong>${md(x.session)}</strong><span>${x.list.length}종목</span></button>`).join('');
 keepVisible('tk-days');
 const rows=T.journal.filter(j=>j.session===d.session);
 document.getElementById('tk-change').textContent=day===0?'기록 시작일 · '+d.list.length+'종목이 이미 목록에 있었습니다'
  :rows.length?null:'목록 변화 없음';
 // 그날 변화(2026-10-24): 목록별 한 줄, 종목은 ▲ 들어옴(초록)·▼ 나감(빨강) 배지. 저평가 ↔ 관찰 이동은 '관찰에서'·'관찰로' 꼬리표.
 // 점수 변화는 아래 변화 일지에만 둔다.
 if(day!==0&&rows.length){
  const badge=j=>`<span class="tk-mv ${j.move}">${j.move==='in'?'▲':'▼'} ${esc(j.ticker)}${j.list==='list'&&j.move==='in'&&j.from==='적정'?' <small>관찰에서</small>':j.list==='list'&&j.move==='out'&&j.to==='적정'?' <small>관찰로</small>':''}</span>`;
  document.getElementById('tk-change').innerHTML=[['list',LBL+' 목록'],['watch','관찰 목록']].map(([k,label])=>{
   const g=rows.filter(j=>j.list===k);return g.length?`<span class="tk-mv-row"><b>${label}</b><span>${g.map(badge).join('')}</span></span>`:'';}).join('')
   +'<small class="tk-mv-key">▲ 들어옴 · ▼ 나감</small>';
 }
 document.getElementById('watch-count').textContent=d.watch.length+'종목';
 document.getElementById('tk-watch-list').innerHTML=d.watch.map(t=>`<a class="tk-chip" href="${card(t)}">${esc(t)} <small>${esc(name(t))}</small></a>`).join('')||'<span class="tk-note">없음</span>';
}

function renderChips(){
 document.getElementById('tk-chips').innerHTML=tickers().map((t,i)=>`<button type="button" class="tk-chip" aria-pressed="${i===index}" data-i="${i}">${esc(t)}</button>`).join('');
 keepVisible('tk-chips');
}


// 이달 성적표(2026-11-03 사용자 결정): 고른 날이 속한 달의 첫 거래일에 목록에 있던 종목은 그날 종가에서 출발하고,
// 달 중에 들어온 종목은 들어온 날 종가에서 출발한다. 같은 달 안에 나갔다 다시 들어오면 한 건(gaps).
// 지난달 건은 그달 마지막 거래일 종가로 마감. 처음 판정일부터의 누적은 T.calls(callOn)로 따로 보여 준다.
function monthRows(s,X=T){   // X: 다른 목록의 성적도 같은 식으로 낸다(저평가 보기 아래의 저평가 후보 성적)
 const m=s.slice(0,7),ms=X.days.filter(x=>x.session.slice(0,7)===m&&x.session<=s).map(x=>x.session);
 const on=(t,x)=>X.days.find(y=>y.session===x).list.includes(t);
 const seen=[...new Set(X.days.filter(x=>ms.includes(x.session)).flatMap(x=>x.list))];
 const rows=[];
 for(const t of seen){
  let start=null,gaps=[],out=null;
  for(const x of ms){
   if(on(t,x)){if(start===null)start=x;else if(out){gaps.push([out,x]);out=null;}}
   else if(start!==null&&!out)out=x;
  }
  const cl=X.closes[t]||{},at=out||s;if(cl[start]==null||cl[at]==null)continue;
  const call=X.calls.filter(c=>c.ticker===t&&c.start<=start).sort((a,b)=>a.start<b.start?1:-1)[0],cum=call?callOn(call,s,X):null;
  rows.push({ticker:t,start,startClose:cl[start],at,close:cl[at],ret:cl[at]/cl[start]-1,open:!out,back:gaps.filter(g=>g[1]<=s).map(g=>g[1]),
   days:X.sessions.indexOf(at)-X.sessions.indexOf(start),carried:start===ms[0]&&call&&call.start<start,first:call&&call.start,cum:cum&&cum.ret});
 }
 // 시총 순위 순(2026-11-03 사용자) — 순위가 없는 종목은 맨 뒤
 return rows.sort((a,b)=>rank(a.ticker)-rank(b.ticker)||(a.ticker<b.ticker?-1:1));
}
const monthName=d=>Number(d.slice(5,7))+'월';
function renderBars(){
 const X=SX(),s=session(),all=monthRows(s,X),outN=all.filter(r=>!r.open).length,rows=showOut?all:all.filter(r=>r.open),m=s.slice(0,7),first=X.sessions.find(x=>x.slice(0,7)===m);
 const prevLast=[...X.sessions].reverse().find(x=>x<first),prev=prevLast?monthRows(prevLast,X):[];
 const tabs=document.getElementById('tk-score-tabs');
 if(tabs){tabs.hidden=false;tabs.innerHTML=(T.also?[[false,LBL],[true,T.also.label]].map(([v,l])=>`<button type="button" class="tk-chip" data-alt="${v?1:0}" aria-pressed="${v===scoreAlt}">${esc(l)}</button>`).join(''):'')
  +`<label class="tk-out-toggle"><input type="checkbox" id="tk-show-out"${showOut?' checked':''}${outN?'':' disabled'}> 나간 종목 보기 <small>${outN}건</small></label>`;}
 const tally=r=>`오름 ${r.filter(x=>x.ret>0).length} · 내림 ${r.filter(x=>x.ret<=0).length}`;
 document.getElementById('tracking-note').textContent=`${monthName(s)} 성적 · ${first===s?md(s):md(first)+'~'+md(s)} ${X.sessions.indexOf(s)-X.sessions.indexOf(first)+1}거래일 · ${rows.length}건${rows.every(r=>r.open)?', 모두 진행 중':''} · 시총 순`
  +(prev.length?` · ${monthName(prevLast)} 마감(${md(prevLast)} 종가) ${tally(prev)}`:'')+'. 판정의 예측력은 확인되지 않았습니다.';
 const bars=rows=>{
 const max=Math.max(0.08,...rows.map(r=>Math.abs(r.ret)));
 // 시총 구간(2026-11-05 사용자): 1~100위, 101~200위 … 구간이 바뀌는 곳에 머리줄(건수·오름/내림)
 const band=r=>{const k=rank(r.ticker);return k>=1e9?-1:Math.floor((k-1)/100);};
 const head=b=>{const g=rows.filter(r=>band(r)===b);return `<div class="tk-bar-sep"><b>${b<0?'순위 없음':(b*100+1)+'~'+(b*100+100)+'위'}</b><span>${g.length}건 · 오름 ${g.filter(r=>r.ret>0).length} · 내림 ${g.filter(r=>r.ret<=0).length}</span></div>`;};
 return rows.map((r,i)=>{
  const w=Math.abs(r.ret)/max*36,up=r.ret>=0;
  return (i===0||band(rows[i-1])!==band(r)?head(band(r)):'')+`<div class="tk-bar-row"><a href="${card(r.ticker)}"><strong>${esc(r.ticker)}</strong></a>`
   +`<div class="tk-bar"><i class="zero"></i><i class="fill ${up?'up':'down'}${r.open?' open':''}" style="${up?'left':'right'}:50%;width:${w}%"></i>`
   +`<span class="p0" style="${up?'right:50%':'left:50%'}">${r.carried?'월초':'판정'} ${money(r.startClose)}</span>`
   +`<span class="p1 ${cls(r.ret)}" style="${up?'left':'right'}:${50+w}%">${money(r.close)}</span></div>`
   +`<b class="${cls(r.ret)}">${pct(r.ret)}</b><small>${md(r.start)} · ${r.days}일${r.open?'':' · 나감'}${r.back.length?'<br>다시 들어옴 '+r.back.map(md).join('·'):''}${r.carried&&r.cum!=null?'<br><span title="처음 판정일부터 누적">'+md(r.first)+'부터 '+pct(r.cum)+'</span>':''}</small></div>`;
 }).join('')||'<p class="tk-note">이 날짜까지 기록된 판정이 없습니다.</p>';};
 document.getElementById('tk-bars').innerHTML=bars(rows);
}


// flow.js가 읽는 선택 상태: 카드는 고른 날의 종가·판정·밴드 점수와 판정 뒤 수익률을 보여 준다
function publish(){
 const s=session();
 window.TodaySelection={day,index,tickers:tickers(),session:s,cards:tickers().map(t=>{
  const c=D().cards[t],call=T.calls.map(k=>callOn(k,s)).find(k=>k&&k.ticker===t&&k.open);
  return {ticker:t,name:name(t),close:c.close,verdict:c.verdict,band:bandText(c.band),ret:call?call.ret:null};})};
 window.dispatchEvent(new Event('today-selection'));
}
function select(i,fromFlow){
 index=i;renderChips();
 if(!fromFlow){publish();history.replaceState(null,'','#'+tickers()[i]);}
 else window.TodaySelection.index=i;
}
window.selectTodayStock=t=>{const i=tickers().indexOf(t);if(i>=0)select(i,false);};
// 흐르는 카드가 가운데로 오면 아래 칸도 그 종목으로(2026-10-09 사용자 결정: 원래대로 흐르게)
window.centerTodayStock=i=>{if(i!==index&&i<tickers().length)select(i,true);};

// 날짜 줄(2026-10-20)·종목 칩 줄(2026-10-24): 한 줄로 두고 ◀ ▶로 한 화면씩 넘긴다. 늘어나도 줄은 늘지 않는다.
// ◀ ▶는 각 줄을 감싼 .tk-days-wrap 안의 것만 움직인다.
function keepVisible(id){
 const box=document.getElementById(id),b=box.querySelector('[aria-pressed="true"]');
 if(b){const l=b.offsetLeft-box.offsetLeft,r=l+b.offsetWidth;
  if(l<box.scrollLeft)box.scrollLeft=l;else if(r>box.scrollLeft+box.clientWidth)box.scrollLeft=r-box.clientWidth;}
 navState(id);
}
function navState(id){
 const box=document.getElementById(id),max=box.scrollWidth-box.clientWidth;
 box.parentElement.querySelectorAll('.tk-days-nav').forEach(n=>{n.disabled=n.dataset.dir<0?box.scrollLeft<=1:box.scrollLeft>=max-1;n.hidden=max<=1;});
}
['tk-days','tk-chips'].forEach(id=>{
 const box=document.getElementById(id);
 box.parentElement.querySelectorAll('.tk-days-nav').forEach(n=>n.addEventListener('click',()=>box.scrollBy({left:Number(n.dataset.dir)*box.clientWidth*0.9,behavior:'smooth'})));
 box.addEventListener('scroll',()=>navState(id),{passive:true});
});
window.addEventListener('resize',()=>{keepVisible('tk-days');keepVisible('tk-chips');});
document.getElementById('tk-days').addEventListener('click',e=>{const b=e.target.closest('[data-day]');if(!b)return;day=Number(b.dataset.day);index=0;renderDays();renderChips();renderBars();publish();});
document.getElementById('tk-chips').addEventListener('click',e=>{const b=e.target.closest('[data-i]');if(b)select(Number(b.dataset.i),false);});
document.getElementById('tk-watch-toggle').addEventListener('click',e=>{const b=e.currentTarget,open=b.getAttribute('aria-expanded')!=='true';b.setAttribute('aria-expanded',String(open));b.lastElementChild.textContent=open?'▴':'▾';document.getElementById('tk-watch-list').hidden=!open;});

function start(){
 if(!document.getElementById('tk-score-tabs')){   // 성적표 설명 줄 바로 위
  const box=Object.assign(document.createElement('div'),{id:'tk-score-tabs',className:'tk-score-tabs',hidden:true});box.setAttribute('role','group');box.setAttribute('aria-label','성적표 선택');
  document.getElementById('tracking-note').before(box);
  box.addEventListener('click',e=>{const b=e.target.closest('[data-alt]');if(!b)return;scoreAlt=b.dataset.alt==='1';renderBars();});
  box.addEventListener('change',e=>{if(e.target.id==='tk-show-out'){showOut=e.target.checked;renderBars();}});
 }
 if(!T.also)scoreAlt=false;
 document.querySelector('.tk-watch').hidden=!!T.noWatch;
 if(!T.days.length){document.getElementById('tk-title').textContent='판정 기록이 없습니다';return;}
 const fromHash=tickers().indexOf(decodeURIComponent(location.hash.slice(1)));if(fromHash>=0)index=fromHash;
 renderDays();renderChips();renderBars();publish();
}
start();
// 같은 화면을 다른 목록으로 다시 그린다: data는 TrackingData와 같은 모양, label은 목록 이름('저평가 후보', '저평가')
window.trackingUse=(data,label)=>{T=data;LBL=label;day=T.days.length-1;index=0;start();};
