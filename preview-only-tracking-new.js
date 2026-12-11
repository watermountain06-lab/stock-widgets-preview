// Tracking의 "새 기준(시범)" 보기 — preview 전용(pipeline/site_ui/UI_DIFF.md 1절 tracking-new).
// 값은 preview-only-tracking-new-data.js(pipeline/site_ui/build_tracking_new.py). 마크업과 CSS도 이 파일이 넣는다.
(function(){
 const N=window.NewTracking,main=document.querySelector('main'),$=id=>document.getElementById(id);
 if(!N||!main)return;
 const CSS=".nv-switch{display:flex;gap:8px;margin:0 0 14px}.nv-tag{font-size:12px;font-weight:700;padding:2px 8px;border-radius:999px;border:1px dashed var(--line);vertical-align:middle}#view-new .tk-table td.num{text-align:right;font-variant-numeric:tabular-nums}#view-new .tk-block{margin-top:18px}#view-new .tk-more-box{margin-top:14px}.nv-kind{font-size:11px;opacity:.7;margin-left:6px}.nv-err{font-size:11px;font-weight:700;margin-left:6px;padding:1px 6px;border-radius:999px;border:1px solid var(--line)}";
 const VIEW="<section class=\"tracking tk-now\">\n<div class=\"tk-title-row\"><h1>새 기준 목록 <small class=\"nv-tag\">시범</small></h1><span id=\"nv-meta\"></span></div>\n<p class=\"tk-lead\">가격이 보수적으로 계산한 가치보다 10% 넘게 싼 종목만 모읍니다. <b>과거 실적이 이어진다고 가정한 계산값이며 예측이 아닙니다.</b></p>\n<p class=\"tk-change\" id=\"nv-change\"></p>\n<div class=\"tk-block\"><h3>보수 기준 (10% 차이) <span>가격이 계산한 가치의 0.9배 이하</span></h3><div class=\"tk-scroll\"><table class=\"tk-table\" id=\"nv-list\"></table></div><p class=\"tk-score-note\" id=\"nv-buy\"></p></div>\n<div class=\"tk-block\"><h3>은행·보험용 계산 (10% 차이, 호황기 보정 없음) <span>참고만 · 사는 대상 아님</span></h3><div class=\"tk-scroll\"><table class=\"tk-table\" id=\"nv-bank\"></table></div></div>\n<details class=\"tk-more-box\"><summary>전체 카드 상태 ▾</summary><div class=\"tk-scroll\"><table class=\"tk-table\" id=\"nv-states\"></table></div><p class=\"tk-score-note\" id=\"nv-states-note\"></p></details>\n</section>\n<section class=\"tracking tk-panel\">\n<div><h2>새 기준 성적표 <small>들어온 날 종가 → 지금 종가</small></h2><p class=\"tk-score-note\" id=\"nv-score-note\"></p></div>\n<div class=\"tk-block\"><h3>보수 기준 (10% 차이) <span>주가만(배당 제외)</span></h3><div class=\"tk-scroll\"><table class=\"tk-table\" id=\"nv-score\"></table></div></div>\n<div class=\"tk-block\"><h3>은행·보험용 계산 <span>드나든 날짜만 기록</span></h3><div class=\"tk-scroll\"><table class=\"tk-table\" id=\"nv-score-bank\"></table></div></div>\n<details class=\"tk-more-box\"><summary>변화 일지 ▾</summary><ol class=\"tk-journal\" id=\"nv-journal\"></ol></details>\n</section>";
 document.head.appendChild(Object.assign(document.createElement('style'),{textContent:CSS}));
 const now=Object.assign(document.createElement('div'),{id:'view-now'});
 while(main.firstChild)now.appendChild(main.firstChild);
 const sw=document.createElement('div');sw.className='nv-switch';sw.setAttribute('role','group');sw.setAttribute('aria-label','보기 선택');
 sw.innerHTML="<button type=\"button\" class=\"tk-chip\" data-view=\"now\" aria-pressed=\"true\">지금 판정</button><button type=\"button\" class=\"tk-chip\" data-view=\"new\" aria-pressed=\"false\">새 기준 <small>시범</small></button>";
 const nv=Object.assign(document.createElement('div'),{id:'view-new',hidden:true,innerHTML:VIEW});
 main.append(sw,now,nv);
 sw.addEventListener('click',e=>{
  const b=e.target.closest('[data-view]');if(!b)return;const v=b.dataset.view;
  sw.querySelectorAll('[data-view]').forEach(x=>x.setAttribute('aria-pressed',String(x===b)));
  nv.hidden=v!=='new';now.hidden=v!=='now';window.todayFlowPaused=v==='new';
  if(v==='now')window.dispatchEvent(new Event('resize'));
 });
 const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
 const md=d=>Number(d.slice(5,7))+'/'+Number(d.slice(8,10));
 const money=v=>v==null?'—':'$'+Number(v).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2});
 const pct=v=>v==null?'—':(v>0?'+':'')+(v*100).toFixed(1)+'%';
 const who=x=>`<td><a href="${encodeURIComponent(x.ticker)}_full_widget.html"><strong>${esc(x.ticker)}</strong><small>${esc(x.name)}</small></a>${x.err?'<span class="nv-err" title="오늘 자료가 오래됐거나 빠져 계산하지 못했습니다. 마지막으로 계산된 상태를 보여 주며, 오늘은 사는 대상이 아닙니다.">자료 오류</span>':''}</td>`;
 const table=(id,head,rows,empty)=>{$(id).innerHTML='<thead><tr>'+head.map(h=>`<th>${h}</th>`).join('')+'</tr></thead><tbody>'+(rows.length?rows.join(''):`<tr><td colspan="${head.length}"><small>${empty}</small></td></tr>`)+'</tbody>';};
 if(!N.asOf){
  $('nv-meta').textContent='아직 기록 없음';
  $('nv-change').textContent='첫 계산이 끝나면 그날부터 기록을 쌓습니다. 과거 기록은 채우지 않습니다.';
  return;
 }
 const T=window.TrackingData,last=T&&T.days&&T.days[T.days.length-1];
 const sameDay=!!last&&last.session===N.asOf,v0=new Set(sameDay?last.list:[]);
 const ok=x=>!x.err&&v0.has(x.ticker);
 const both=x=>!sameDay?'<small>확인 못 함</small>':x.err?'<small>자료 오류 · 사지 않음</small>':v0.has(x.ticker)?'<span class="tk-badge">통과</span>':'<small>통과 못 함</small>';
 const C=N.counts,nBoth=N.list.filter(ok).length,n=N.sessions.length;
 $('nv-meta').textContent=md(N.asOf)+' 종가 · 해당 '+N.list.length+' · 보류 '+C.hold+' · 자료 오류 '+C.error;
 $('nv-change').textContent='기록 시작 '+md(N.start)+' · '+(n>1?n+'거래일째':'기록 시작일')+' · 과거 기록은 채우지 않고 이날부터 쌓습니다';
 table('nv-list',['종목','가격','계산한 가치','가격 ÷ 가치','지금 판정도 통과','참고 · 가격에 담긴 할인율'],
  N.list.map(x=>`<tr>${who(x)}<td class="num">${money(x.price)}</td><td class="num">${money(x.value)}</td><td class="num"><b>${x.ratio==null?'—':x.ratio.toFixed(2)}</b></td><td>${both(x)}</td><td class="num">${x.rate==null?'—':(x.rate*100).toFixed(1)+'%'}</td></tr>`),'오늘은 해당 종목이 없습니다.');
 $('nv-buy').innerHTML=sameDay?`2027년 4월 시험 결과가 나올 때까지는 <b>지금 판정(적정~저평가 이상)과 이 목록을 모두 통과한 종목만</b> 삽니다. 오늘은 ${N.list.length}개 중 ${nBoth}개입니다. 그런 종목이 없는 달에는 그 몫을 지수 ETF로 돌립니다.`:'지금 판정 자료의 날짜가 달라 두 판정을 함께 통과했는지 확인하지 못했습니다.';
 table('nv-bank',['종목','가격','은행·보험용 계산 가치','가격 ÷ 가치'],
  N.bank.map(x=>`<tr>${who(x)}<td class="num">${money(x.price)}</td><td class="num">${money(x.value)}</td><td class="num"><b>${x.ratio==null?'—':x.ratio.toFixed(2)}</b></td></tr>`),'오늘은 해당 종목이 없습니다.');
 const why={'매출 감소':'매출 감소','이익률':'이익률 0 이하','가치':'계산한 가치 0 이하','이력 부족':'이력 부족'};
 table('nv-states',['상태','카드 수','뜻'],[
  `<tr><td>해당</td><td class="num">${C.yes}</td><td>가격이 계산한 가치의 0.9배 이하</td></tr>`,
  `<tr><td>비해당</td><td class="num">${C.no}</td><td>가격이 계산한 가치의 0.9배보다 높음</td></tr>`,
  `<tr><td>보류</td><td class="num">${C.hold}</td><td>이 계산으로는 판정하지 않음${C.holdWhy.length?' · '+C.holdWhy.map(w=>esc(why[w[0]]||w[0])+' '+w[1]).join(' · '):''}</td></tr>`,
  `<tr><td>자료 오류</td><td class="num">${C.error}</td><td>자료가 오래됐거나 빠져서 계산하지 않음 · 사지 않음</td></tr>`],'');
 $('nv-states-note').textContent='은행·보험 '+C.bankAll+'장을 뺀 일반 카드 '+C.general+'장 기준입니다.';
 $('nv-score-note').textContent='기록 시작 '+md(N.start)+' · '+(n-1)+'거래일 지남. 이 목록의 예측력은 확인되지 않았습니다.';
 const from=c=>`${md(c.start)}${c.startClose==null?'':' · '+money(c.startClose)}${c.fromStart?'<small>기록 시작일</small>':''}`;
 const order=cs=>cs.slice().sort((a,b)=>(a.end?1:0)-(b.end?1:0)||(b.start>a.start?1:b.start<a.start?-1:0)||(a.ticker>b.ticker?1:-1));
 table('nv-score',['종목','들어온 날 · 종가','나간 날 · 종가','들어온 날 → '+'나간 날(없으면 오늘)','결과'],
  order(N.calls).map(c=>`<tr>${who(c)}<td>${from(c)}</td><td>${c.end?md(c.end)+' · '+money(c.endClose):'<small>목록에 있음</small>'}</td><td class="num">${pct(c.change)}</td><td><span class="tk-badge">${c.end?'나감':'진행 중'}</span></td></tr>`),'아직 기록이 없습니다.');
 table('nv-score-bank',['종목','들어온 날','나간 날'],
  order(N.bankCalls).map(c=>`<tr>${who(c)}<td>${md(c.start)}${c.fromStart?'<small>기록 시작일</small>':''}</td><td>${c.end?md(c.end):'<small>목록에 있음</small>'}</td></tr>`),'아직 기록이 없습니다.');
 const lname={list:'보수 기준',bank:'은행·보험용'};
 $('nv-journal').innerHTML=N.journal.length?N.journal.map(j=>`<li class="tk-day"><b>${md(j.session)}</b> ${esc(lname[j.list])} · <strong>${esc(j.ticker)}</strong> ${esc(j.name)} ${j.move==='in'?'들어옴':'나감'+(j.to?' → '+esc(j.to):'')}</li>`).join(''):'<li class="tk-day">아직 목록을 드나든 기록이 없습니다.</li>';
})();
