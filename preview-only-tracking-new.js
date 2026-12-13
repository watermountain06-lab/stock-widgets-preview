// Tracking의 "저평가" 목록 — preview 전용(pipeline/site_ui/UI_DIFF.md 1절 tracking-new).
// 지금 판정(적정~저평가 이상)과 보수 기준(새 기준, 시범)을 모두 통과한 종목이 '저평가'다(2026-12-13 사용자 결정, 홈의 저평가 탭과 같은 종목).
// today.js의 화면을 그대로 쓰고 자료만 바꿔 준다: 지금 판정 기록(TrackingData)과 같은 모양으로, 날마다 목록을 그날 보수 기준에도 든 종목으로 줄인다.
// 보수 기준 기록(preview-only-tracking-new-data.js, pipeline/site_ui/build_tracking_new.py)은 N.start부터라 그 전 날짜는 없다.
// 성적표(calls)와 일지도 줄인 목록에서 다시 만든다(들어온 날 종가 → 나간 날 또는 오늘 종가).
// 지금 판정만 통과한 옛 목록은 '저평가 후보'로, 판정 성적표 칸의 탭(also)에서 본다. 기록이 없으면 아무것도 하지 않아 옛 화면 그대로다.
(function(){
 const N=window.NewTracking,T0=window.TrackingData;
 if(!N||!N.asOf||!T0||!window.trackingUse)return;
 const onNew=(t,s)=>s===N.asOf?N.list.some(x=>x.ticker===t&&!x.err):N.calls.some(c=>c.kind==='list'&&c.ticker===t&&c.start<=s&&(!c.end||s<c.end));
 const days=T0.days.filter(d=>d.session>=N.start).map(d=>({...d,list:d.list.filter(t=>onNew(t,d.session)),watch:[]}));
 const nm=t=>((window.StockData.stocks.find(x=>x.ticker===t)||{}).name)||t,cl=(t,s)=>(T0.closes[t]||{})[s];
 const calls=[],journal=[],lastS=days.length?days[days.length-1].session:null;
 [...new Set(days.flatMap(d=>d.list))].sort().forEach(t=>{
  let cur=null;
  days.forEach((d,i)=>{
   const on=d.list.includes(t);
   if(on&&!cur){cur={ticker:t,name:nm(t),verdict:d.cards[t].verdict,start:d.session,startClose:cl(t,d.session),fromStart:i===0,end:null};calls.push(cur);
    if(i>0)journal.push({session:d.session,list:'list',move:'in',ticker:t,name:nm(t),from:'저평가 후보',to:'저평가',votes:[],close:cl(t,d.session)});}
   else if(!on&&cur){cur.end=d.session;cur.endClose=cl(t,d.session);cur.endVerdict='저평가 아님';cur=null;
    journal.push({session:d.session,list:'list',move:'out',ticker:t,name:nm(t),from:'저평가',to:'저평가 아님',votes:[],close:cl(t,d.session)});}
  });
 });
 calls.forEach(c=>{c.now=cl(c.ticker,lastS);c.sinceStart=c.now/c.startClose-1;c.onList=(c.end?c.endClose:c.now)/c.startClose-1;c.result=!c.end?'open':c.onList>0?'up':'down';});
 journal.sort((a,b)=>a.session<b.session?1:a.session>b.session?-1:a.ticker<b.ticker?-1:1);
 window.trackingUse({...T0,firstSession:N.start,sessions:T0.sessions.filter(x=>x>=N.start),days,calls:calls.filter(c=>c.startClose!=null&&c.now!=null),journal,noWatch:true,also:{data:T0,label:'저평가 후보'}},'저평가');
})();
