# -*- coding: utf-8 -*-
"""기울임형 완성 전략 페이지 (2026-12-01) — dtck.html(잔고 일수 + 무형자산 헤지) · rd.html(S&P 500 R&D 자본).

성장 전환(sgc.html)과 같은 틀: 판단 줄 → 핵심 4칸 → 설명서 → 이번 달 기울임 → 체결 이후 성과 → 10년 성과 → 기간별 누적 → 월별 기록.
셸(머리 · 메뉴 · 공통 CSS)은 sgc.html 에서 복사하고 <main> 과 스크립트만 갈아 끼운다. 설명서는 build/strategy_guide.py 가 채운다.
자료: data/strat_track.json(체결 이후 · 기울임 · 표본 밖 달 hist) + data/tilt_bt.json(백테스트 월 기록).
기울임형은 지수 전체를 들고 비중만 바꾸는 100% 포트폴리오다(전략 수익 = 지수 TR + 초과).
    python build/tilt_pages.py   (그 뒤 build/strategy_guide.py)
"""
import io
import json
import os
import re
import sys

try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PAGES = [
    {"file": "dtck.html", "ids": ["spx_dtck", "ndx_dtck"], "title": "잔고 일수 + 무형자산 헤지",
     "desc": "S&P 500, 나스닥 100 섹터 중립 기울임 — 공매도 적은 종목과 무형자산 대비 싼 종목을 더 담는 완성 전략의 이번 달 기울임, 표본 밖 추적, 10년 성과",
     "lede": "지수 전체를 그대로 들고 가되, 섹터 안에서 <b>잔고 일수(공매도 잔고 ÷ 60일 거래량)가 낮은 종목</b>과 <b>무형자산(R&amp;D, 판관비로 쌓은 자본)에 비해 싼 종목</b>의 비중을 늘리고 반대쪽을 줄입니다. "
             "그 자체로 <b>100% 포트폴리오</b>이고 지수와 다른 비중(액티브 비중)은 약 30% 입니다(2026-12-31 판단부터, 그 전 10%). 월말에 판단해 다음 거래일 종가에 체결합니다. 나스닥 100, S&amp;P 500 두 판을 따로 운용합니다.",
     "foot": "기울임 = 확인 검정(사전등록 PREREG_DTCK) 규칙 그대로 · 일간 평가 <code>build/strat_track.py</code> · 백테스트 월 기록 <code>data/tilt_bt.json</code> · 공매도 잔고 FINRA"},
    {"file": "rd.html", "ids": ["spx_rd"], "title": "S&P 500 R&D 자본 기울임",
     "desc": "S&P 500 섹터 중립 기울임 — 쌓인 R&D 자본이 큰 종목을 더 담는 완성 전략의 이번 달 기울임, 표본 밖 추적, 10년 성과",
     "lede": "S&amp;P 500 전체를 들고 가되, 섹터 안에서 <b>지난 5년 R&amp;D 지출을 쌓은 자본(총자산 대비)이 큰 종목</b>의 비중을 늘리고 작은 종목을 줄입니다. "
             "그 자체로 <b>100% 포트폴리오</b>이고 액티브 비중은 10% 입니다. 월말에 판단해 다음 거래일 종가에 체결합니다. 2026-10 판단부터 표본 밖으로 추적하고 있습니다.",
     "foot": "규칙 = 사전등록(PREREG_TRACK, 2026-11-25 고정) · 일간 평가 <code>build/strat_track.py</code> · 백테스트 월 기록 <code>data/tilt_bt.json</code> · R&amp;D SEC 10-K"},
]

MAIN = r"""<main class="wrap wide" id="main">
  <nav class="crumb" aria-label="위치"><a href="index.html">여두 전략 랩</a> · <a href="strategies.html">전략</a> · @@TITLE@@</nav>
  <h1>@@TITLE@@</h1>
  <p class="lede">@@LEDE@@</p>
  <div class="pbtn" id="utab"@@TABHIDE@@></div>
  <div class="note" id="hd">불러오는 중…</div>
  <div class="tally" id="kpi"></div>

  <section aria-labelledby="b-h">
    <h2 class="lbl" id="b-h">최근 10년 성과 <span class="sub" id="b-sub"></span></h2>
    <p class="lblnote">월말 판단 다음 거래일 체결, 비용 편도 10bp. 비교 기준 지수 TR.</p>
    <div class="tblwrap"><table class="gt" id="bt"></table></div>
  </section>

  <section aria-labelledby="p-h">
    <h2 class="lbl" id="p-h">기간별 누적 성과 <span class="sub" id="p-sub"></span></h2>
    <p class="lblnote">월별 기록을 이어 붙인 누적 수익입니다. 실선 전략, 점선 지수 TR, 아래 막대는 달마다 초과(%p).</p>
    <div class="pbtn" id="pbtn"></div>
    <div class="chartbox" id="pchart"></div>
    <div class="tblwrap" style="margin-top:10px"><table class="gt" id="ptbl"></table></div>
  </section>

  <!-- GUIDE:BEGIN -->
  <!-- GUIDE:END -->

  <section aria-labelledby="m-h">
    <h2 class="lbl" id="m-h">지수 대비 비중 <span class="sub" id="m-sub"></span></h2>
    <p class="lblnote">지수 대비 비중 차이가 큰 종목입니다. + 는 지수보다 더 담은 것, − 는 덜 담은 것. 기여 = 비중 차이 × 체결 이후 수익(%p).</p>
    <div class="tblwrap"><table class="gt" id="hold"></table></div>
    <button class="more" id="morebtn" hidden>전체 보기</button>
  </section>

  <section aria-labelledby="c-h">
    <h2 class="lbl" id="c-h">체결일 이후 성과 <span class="sub" id="c-sub"></span></h2>
    <p class="lblnote">체결일 종가 = 0%. 실선 전략, 점선 지수 TR(S&amp;P 500 은 ^SP500TR, 나스닥 100 은 월중 QQQ 수정 종가로 잇고 월말 나스닥 100 TR), 아래 막대는 날마다 누적 초과(%p).</p>
    <div class="chartbox" id="chart"></div>
  </section>


  <section aria-labelledby="r-h">
    <h2 class="lbl" id="r-h">월별 기록 <span class="sub" id="r-sub"></span></h2>
    <div class="tblwrap"><table class="gt" id="mon"></table></div>
    <button class="more" id="monbtn">전체 보기</button>
  </section>

  <footer>
    <a href="strategies.html">← 완성 전략</a> · <a href="strat.html">후보 전략</a>
  </footer>
</main>

<script>
(function(){
  var IDS=@@IDS@@, UN={NDX:'나스닥 100',SPX:'S&P 500'};
  var el=function(i){return document.getElementById(i);};
  function esc(x){return (x==null?'':String(x)).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
  function pct(v,d){return v==null?'—':(v>0?'+':'')+(v*100).toFixed(d==null?2:d)+'%';}
  function pp(v,d){return v==null?'—':(v>0?'+':'')+(v*100).toFixed(d==null?2:d)+'%p';}
  function w(v,d){return v==null?'—':(v*100).toFixed(d==null?2:d)+'%';}
  function cls(v){return v==null?'':(v>0?'up':(v<0?'dn':''));}
  var T=null,BT=null,cur=IDS[0];
  function get(u){return fetch(u,{cache:'no-cache'}).then(function(r){return r.ok?r.json():null;}).catch(function(){return null;});}
  Promise.all([get('data/strat_track.json'),get('data/tilt_bt.json')]).then(function(a){T=a[0];BT=a[1];
    if(!T||!BT){el('hd').innerHTML='<b>불러오지 못했습니다</b>';return;}
    if(IDS.length>1){el('utab').innerHTML=IDS.map(function(id){var s=strat(id);return '<button data-id="'+id+'">'+esc(UN[s.univ]||s.univ)+'</button>';}).join('');
      [].forEach.call(el('utab').querySelectorAll('button'),function(b){b.onclick=function(){cur=b.getAttribute('data-id');draw();};});}
    draw();});
  function strat(id){return (T.strats||[]).filter(function(x){return x.id===id;})[0];}

  function draw(){
    var s=strat(cur); if(!s){el('hd').innerHTML='자료 없음';return;}
    [].forEach.call(el('utab').querySelectorAll('button'),function(b){b.className=b.getAttribute('data-id')===cur?'on':'';});
    var UNm=UN[s.univ]||s.univ, ser=s.series||[], L=ser.length?ser[ser.length-1]:null;
    el('hd').innerHTML='기준일 <b>'+esc(T.decision_date)+'</b> 종가로 판단, <b>'+esc(T.exec_date)+'</b> 종가에 체결'+(T.started&&L?', 성과는 '+esc(T.as_of)+' 종가까지':'')+'. 비교 '+esc(UNm)+' TR ('+esc(s.bench_proxy==='QQQ'?'월중 QQQ 수정 종가로 잇고 월말 나스닥 100 TR':s.bench_proxy)+').';
    var ex=L?L.ex/100:null, b=L&&L.bench!=null?L.bench/100:null;
    var P0=ser.length>1?ser[ser.length-2]:null, D1=null; if(L&&P0&&L.bench!=null&&P0.bench!=null){var bb=(1+L.bench/100)/(1+P0.bench/100)-1, ff=(1+(L.bench+L.ex)/100)/(1+(P0.bench+P0.ex)/100)-1; D1={f:ff,b:bb};}
    el('kpi').innerHTML=[
      ['체결 이후 수익률',L?pct((b||0)+ex):'—','',L?'지수 '+pct(b)+', 차이 <b class="'+cls(ex)+'">'+pp(ex)+'</b>':'체결 대기'],
      ['오늘 수익률',D1?pct(D1.f):'—','',D1?'지수 '+pct(D1.b)+', 차이 <b class="'+cls(D1.f-D1.b)+'">'+pp(D1.f-D1.b)+'</b>':''],
      ['액티브 비중',w(s.active_share,1),'','지수와 다른 비중의 합 ÷ 2'],
      ['보유 종목',s.n_hold+'종','',UNm+' 전체 (섹터 중립)']
    ].map(function(k){return '<div class="ty"><span>'+k[0]+'</span><b class="'+k[2]+'">'+k[1]+'</b><em>'+k[3]+'</em></div>';}).join('');

    // 이번 달 기울임
    var R=s.rows||{}, big=(R.big||[]), all=false;
    el('hold').setAttribute('data-neutral','1');el('hold').setAttribute('data-bmix',s.univ);el('hold').setAttribute('data-bmnm',UNm);el('hold').removeAttribute('data-sw');   // 섹터 중립: 업종 비중 = 지수(layout_kit)
    el('m-sub').textContent='기준일 '+T.decision_date+' · 지수 대비 차이 큰 '+big.length+'종';
    function sumrow(){var up=0,dn=0,c=0,c1=0;big.forEach(function(r){if(r.a>0)up+=r.a;else dn+=r.a;c+=r.c||0;c1+=r.ret_1d==null?0:r.a*r.ret_1d;});
      return '<tr style="font-weight:700;border-bottom:2px solid var(--line)"><td>합계 <span class="mu">(아래 '+big.length+'종)</span></td><td class="mu">액티브 비중 '+w(s.active_share,1)+'</td><td class="r">더 담음 <span class="up">+'+(up*100).toFixed(2)+'%p</span> / 덜 담음 <span class="dn">'+(dn*100).toFixed(2)+'%p</span></td><td></td><td class="r '+cls(c1)+'">'+pp(c1/100,3)+'</td><td></td><td class="r '+cls(c)+'">'+pp(c/100,3)+'</td></tr>';}
    function drawHold(){var rows=all?big:big.slice(0,10);
      el('hold').innerHTML='<thead><tr><th>종목</th><th>섹터</th><th class="r">지수 대비 비중</th><th class="r">전일 %</th><th class="r">전일 초과 기여 %p</th><th class="r">누적 %<br><span class="mu">체결 이후</span></th><th class="r">누적 초과 기여 %p</th></tr></thead><tbody>'+sumrow()+
        rows.map(function(r){return '<tr><td><a href="stocks.html#t='+encodeURIComponent(r.t)+'"><b>'+esc(r.t)+'</b></a> <span class="mu">'+esc(r.name)+'</span></td><td class="mu">'+esc(r.sector)+'</td>'+
          '<td class="r '+cls(r.a)+'"><b>'+(r.a>0?'+':'')+(r.a*100).toFixed(2)+'%p</b></td><td class="r '+cls(r.ret_1d)+'">'+(r.ret_1d==null?'—':pct(r.ret_1d/100))+'</td><td class="r '+cls(r.ret_1d==null?null:r.a*r.ret_1d)+'">'+(r.ret_1d==null?'—':pp(r.a*r.ret_1d/100,3))+'</td>'+
          '<td class="r '+cls(r.ret)+'">'+(r.ret==null?'—':pct(r.ret/100))+'</td><td class="r '+cls(r.c)+'">'+(r.c==null?'—':pp(r.c/100,3))+'</td></tr>';}).join('')+'</tbody>';
      el('morebtn').hidden=big.length<=10; el('morebtn').textContent=all?'상위 10만 보기':'전체 '+big.length+'종 보기';}
    el('morebtn').onclick=function(){all=!all;drawHold();}; drawHold();

    // 체결 이후 차트
    var n=ser.length;
    if(n<2){el('chart').innerHTML='<p class="lblnote" style="padding:30px;text-align:center">체결 후 거래일이 쌓이면 그려집니다.</p>';el('c-sub').textContent='';}
    else{var S=ser.map(function(r){var bb=(r.bench||0)/100;return {d:r.d,f:bb+r.ex/100,b:bb};});
      var W=900,H=280,pl=52,pr=14,pt=14,pb=64,exh=56,ys=[0];S.forEach(function(r){ys.push(r.f,r.b);});
      var M0=Math.max(Math.abs(Math.min.apply(null,ys)),Math.abs(Math.max.apply(null,ys)),.0005)*1.05,stp=[.0005,.001,.002,.0025,.005,.01,.02,.025,.05,.1,.2,.25,.5].find(function(x){return 2*x>=M0;})||1,lo=-2*stp,hi=2*stp;   // 2026-12-08 사용자: 0 가운데, 간격 일정
      var X=function(i){return pl+(W-pl-pr)*i/(n-1);},Y=function(v){return pt+(H-pt-pb)*(1-(v-lo)/(hi-lo));},g='';
      for(var k=-2;k<=2;k++){var v=k*stp;g+='<line x1="'+pl+'" x2="'+(W-pr)+'" y1="'+Y(v)+'" y2="'+Y(v)+'" class="'+(k?'gl':'zl')+'"/><text x="'+(pl-6)+'" y="'+(Y(v)+4)+'" class="ax" text-anchor="end">'+(v>0?'+':'')+(v*100).toFixed(stp<.001?2:1)+'%</text>';}
      function path(key){return S.map(function(r,i){return (i?'L':'M')+X(i).toFixed(1)+' '+Y(r[key]).toFixed(1);}).join('');}
      g+='<path d="'+path('b')+'" class="l2"/><path d="'+path('f')+'" class="ln"/>';
      var exs=S.map(function(r){return r.f-r.b;}),em=Math.max.apply(null,exs.map(Math.abs).concat([1e-4])),by=H-pb+22+exh/2,bw=Math.max(2,(W-pl-pr)/n*.6);
      g+='<line x1="'+pl+'" x2="'+(W-pr)+'" y1="'+by+'" y2="'+by+'" class="zl"/><text x="'+(pl-6)+'" y="'+(by+4)+'" class="ax" text-anchor="end">초과</text>';
      exs.forEach(function(v,i){var h=Math.abs(v)/em*(exh/2-4);g+='<rect x="'+(X(i)-bw/2)+'" y="'+(v>=0?by-h:by)+'" width="'+bw+'" height="'+Math.max(h,.5)+'" class="'+(v>=0?'bu':'bd')+'"><title>'+S[i].d+' '+pp(v)+'</title></rect>';});
      var st=Math.max(1,Math.ceil(n/8));S.forEach(function(r,i){if(i%st===0||i===n-1)g+='<text x="'+X(i)+'" y="'+(H-pb+14)+'" class="ax" text-anchor="middle">'+r.d.slice(5)+'</text>';});
      el('chart').innerHTML='<svg class="ch" viewBox="0 0 '+W+' '+(H+exh)+'" role="img">'+g+'</svg>';
      el('c-sub').textContent=T.exec_date+' ~ '+T.as_of+' · '+(n-1)+'거래일';}

    // 월 기록 = 백테스트 + 표본 밖(hist 가 덮음)
    var mm={}; ((BT.s||{})[cur]||[]).forEach(function(r){mm[r.m]={m:r.m,fund:r.bench+r.ex,bench:r.bench,ex:r.ex,src:'bt'};});
    (s.hist||[]).forEach(function(r){mm[r.m]={m:r.m,fund:r.fund,bench:r.bench,ex:r.ex,src:'live'};});
    var MA=Object.keys(mm).sort().map(function(k){return mm[k];});
    function summ(rows){if(rows.length<12)return null;var n=rows.length,f=1,b=1,mf=1,mb=1,df=0,db=0,ex=[];
      rows.forEach(function(r){f*=1+r.fund/100;b*=1+r.bench/100;mf=Math.max(mf,f);mb=Math.max(mb,b);df=Math.min(df,f/mf-1);db=Math.min(db,b/mb-1);ex.push((r.fund-r.bench)/100);});
      var mu=ex.reduce(function(a,c){return a+c;},0)/n,sd=Math.sqrt(ex.reduce(function(a,c){return a+(c-mu)*(c-mu);},0)/(n-1));
      var cf=Math.pow(f,12/n)-1,cb=Math.pow(b,12/n)-1;
      return {from:rows[0].m,to:rows[n-1].m,n:n,cagr:cf,b_cagr:cb,ex:cf-cb,te:sd*Math.sqrt(12),ir:sd?mu/sd*Math.sqrt(12):null,win:ex.filter(function(v){return v>0;}).length/n,mdd:df,b_mdd:db,live:rows.filter(function(r){return r.src==='live';}).length};}
    var y10=summ(MA.slice(-120)),y3=summ(MA.slice(-36));
    if(y10){el('b-sub').textContent=y10.from+' ~ '+y10.to+' ('+y10.n+'개월'+(y10.n<120?', 검정 기간 전부':'')+')';
      function c2(f){return '<td class="r">'+f(y10)+'</td><td class="r">'+(y3?f(y3):'—')+'</td>';}
      el('bt').innerHTML='<thead><tr><th>'+esc(UNm)+' TR 대비</th><th class="r">'+(y10.n<120?'전체':'최근 10년')+' '+y10.from+' ~ '+y10.to+'</th><th class="r">최근 3년 '+(y3?y3.from+' ~ '+y3.to:'')+'</th></tr></thead><tbody>'+
        '<tr><td>연 수익률 (전략 / 지수 TR)</td>'+c2(function(o){return w(o.cagr)+' / '+w(o.b_cagr);})+'</tr>'+
        '<tr><td>연 초과수익</td>'+c2(function(o){return pp(o.ex);})+'</tr>'+
        '<tr><td>추적오차</td>'+c2(function(o){return w(o.te);})+'</tr>'+
        '<tr><td>정보비율</td>'+c2(function(o){return o.ir==null?'—':o.ir.toFixed(2);})+'</tr>'+
        '<tr><td>월 승률 (지수 대비)</td>'+c2(function(o){return (o.win*100).toFixed(1)+'%';})+'</tr>'+
        '<tr><td>상승월 승률 (지수 오른 달)</td><td class="r">'+udw(MA.slice(-120)).up+'</td><td class="r">'+(y3?udw(MA.slice(-36)).up:'—')+'</td></tr>'+
        '<tr><td>하락월 승률 (지수 내린 달)</td><td class="r">'+udw(MA.slice(-120)).dn+'</td><td class="r">'+(y3?udw(MA.slice(-36)).dn:'—')+'</td></tr>'+
        '<tr><td>최대 낙폭 (전략 / 지수 TR)</td>'+c2(function(o){return pct(o.mdd)+' / '+pct(o.b_mdd);})+'</tr></tbody>';}
    else{el('bt').innerHTML='';}

    // 기간별 누적
    var PER=[['1개월',1],['3개월',3],['6개월',6],['1년',12],['3년',36],['5년',60],['전체',MA.length]];
    var ytdN=MA.length?MA.filter(function(r){return r.m.slice(0,4)===MA[MA.length-1].m.slice(0,4);}).length:0; PER.splice(2,0,['올해',ytdN]);
    var pc=MA.length;
    function udw(rows){var u=rows.filter(function(r){return r.bench>0;}),d=rows.filter(function(r){return r.bench<=0;});function w_(a){return a.length?(a.filter(function(r){return r.fund>r.bench;}).length/a.length*100).toFixed(0)+'% <span class="mu">('+a.length+'달)</span>':'—';}return {up:w_(u),dn:w_(d)};}
    function pstat(rows){var f=1,b=1,mx=1,mb=1,dd=0,db=0;rows.forEach(function(r){f*=1+r.fund/100;b*=1+r.bench/100;mx=Math.max(mx,f);mb=Math.max(mb,b);dd=Math.min(dd,f/mx-1);db=Math.min(db,b/mb-1);});
      var ex=rows.map(function(r){return (r.fund-r.bench)/100;}),n=ex.length,mu=ex.reduce(function(a,c){return a+c;},0)/n,sd=Math.sqrt(ex.reduce(function(a,c){return a+(c-mu)*(c-mu);},0)/Math.max(n-1,1));
      return {f:f-1,b:b-1,ir:sd?mu/sd*Math.sqrt(12):null,win:ex.filter(function(v){return v>0;}).length/n,dd:dd,db:db,n:n};}
    function pdraw(){var rows=MA.slice(-pc),n=rows.length;if(!n)return;
      el('pbtn').innerHTML=PER.map(function(p){return '<button data-n="'+p[1]+'" class="'+(p[1]===pc?'on':'')+'">'+p[0]+'</button>';}).join('');
      [].forEach.call(el('pbtn').querySelectorAll('button'),function(b){b.onclick=function(){pc=+b.getAttribute('data-n');pdraw();};});
      var W=900,H=260,pl=52,pr=14,pt=14,pb=60,exh=56,cf=[0],cb=[0],a=1,c=1;rows.forEach(function(r){a*=1+r.fund/100;c*=1+r.bench/100;cf.push(a-1);cb.push(c-1);});
      var ys=cf.concat(cb),lo=Math.min.apply(null,ys),hi=Math.max.apply(null,ys),pad=(hi-lo)*.1||.01;lo-=pad;hi+=pad;
      var X=function(i){return pl+(W-pl-pr)*i/n;},Y=function(v){return pt+(H-pt-pb)*(1-(v-lo)/(hi-lo));},g='';
      for(var k=0;k<=4;k++){var v=lo+(hi-lo)*k/4;g+='<line x1="'+pl+'" x2="'+(W-pr)+'" y1="'+Y(v)+'" y2="'+Y(v)+'" class="gl"/><text x="'+(pl-6)+'" y="'+(Y(v)+4)+'" class="ax" text-anchor="end">'+(v*100).toFixed(Math.abs(v*100)>=100?0:1)+'%</text>';}
      g+='<line x1="'+pl+'" x2="'+(W-pr)+'" y1="'+Y(0)+'" y2="'+Y(0)+'" class="zl"/>';
      function path(a){return a.map(function(v,i){return (i?'L':'M')+X(i).toFixed(1)+' '+Y(v).toFixed(1);}).join('');}
      g+='<path d="'+path(cb)+'" class="l2"/><path d="'+path(cf)+'" class="ln"/>';
      var exs=rows.map(function(r){return (r.fund-r.bench)/100;}),em=Math.max.apply(null,exs.map(Math.abs).concat([1e-4])),by=H-pb+22+exh/2,bw=Math.max(1.5,(W-pl-pr)/n*.7);
      g+='<line x1="'+pl+'" x2="'+(W-pr)+'" y1="'+by+'" y2="'+by+'" class="zl"/><text x="'+(pl-6)+'" y="'+(by+4)+'" class="ax" text-anchor="end">초과</text>';
      exs.forEach(function(v,i){var h=Math.abs(v)/em*(exh/2-4);g+='<rect x="'+(X(i+.5)-bw/2)+'" y="'+(v>=0?by-h:by)+'" width="'+bw+'" height="'+Math.max(h,.5)+'" class="'+(v>=0?'bu':'bd')+'"><title>'+rows[i].m+' '+pp(v)+'</title></rect>';});
      var st=Math.max(1,Math.ceil(n/8));rows.forEach(function(r,i){if(i%st===0)g+='<text x="'+X(i+.5)+'" y="'+(H-pb+14)+'" class="ax" text-anchor="middle">'+(n>24?r.m.slice(0,4):r.m.slice(2))+'</text>';});
      var yf=Y(cf[n]),yb=Y(cb[n]),up=cf[n]>=cb[n];if(Math.abs(yf-yb)<20){var md=(yf+yb)/2;yf=up?md-10:md+10;yb=up?md+10:md-10;}
      g+='<text x="'+(X(n)-6)+'" y="'+(up?yf-8:yf+16)+'" class="lab" text-anchor="end" style="fill:var(--accent)">전략 '+pct(cf[n],1)+'</text><text x="'+(X(n)-6)+'" y="'+(up?yb+16:yb-8)+'" class="lab" text-anchor="end" style="fill:var(--ink-2)">TR '+pct(cb[n],1)+'</text>';
      el('pchart').innerHTML='<svg class="ch" viewBox="0 0 '+W+' '+(H+exh)+'" role="img">'+g+'</svg>';
      el('p-sub').textContent=rows[0].m+' ~ '+rows[n-1].m+' · '+n+'개월';}
    el('ptbl').innerHTML='<thead><tr><th>기간</th><th class="r">전략</th><th class="r">지수 TR</th><th class="r">초과</th><th class="r">정보비율</th><th class="r">월 승률</th><th class="r">상승월 승률</th><th class="r">하락월 승률</th><th class="r">최대 낙폭 (전략 / TR)</th></tr></thead><tbody>'+
      PER.filter(function(p){return p[1]>0;}).map(function(p){var rr=MA.slice(-p[1]),q=pstat(rr);return '<tr><td>'+p[0]+' <span class="mu">('+rr[0].m+'~)</span></td><td class="r '+cls(q.f)+'">'+pct(q.f)+'</td><td class="r '+cls(q.b)+'">'+pct(q.b)+'</td><td class="r '+cls(q.f-q.b)+'"><b>'+pp(q.f-q.b)+'</b></td><td class="r">'+(q.n>=12&&q.ir!=null?q.ir.toFixed(2):'—')+'</td><td class="r">'+(q.win*100).toFixed(0)+'%</td><td class=\"r\">'+udw(rr).up+'</td><td class=\"r\">'+udw(rr).dn+'</td><td class="r">'+pct(q.dd,1)+' / '+pct(q.db,1)+'</td></tr>';}).join('')+'</tbody>';
    pdraw();

    // 월별 기록
    var ml=MA.slice().reverse(); if(L) ml.unshift({m:T.exec_date.slice(0,7)+' (진행 중)',fund:((L.bench||0)+L.ex),bench:L.bench||0,ex:L.ex,src:'live'});
    var allM=false;
    function drawMon(){var rows=allM?ml:ml.slice(0,12);
      el('mon').innerHTML='<thead><tr><th>보유 달</th><th>구분</th><th class="r">전략</th><th class="r">지수 TR</th><th class="r">초과</th></tr></thead><tbody>'+
        rows.map(function(h){return '<tr><td>'+esc(h.m)+'</td><td class="mu">'+(h.src==='live'?'표본 밖':'백테스트')+'</td><td class="r '+cls(h.fund)+'">'+pct(h.fund/100)+'</td><td class="r '+cls(h.bench)+'">'+pct(h.bench/100)+'</td><td class="r '+cls(h.ex)+'"><b>'+pp(h.ex/100)+'</b></td></tr>';}).join('')+'</tbody>';
      el('monbtn').textContent=allM?'최근 12개월만 보기':'전체 '+ml.length+'개월 보기';}
    el('monbtn').onclick=function(){allM=!allM;drawMon();}; drawMon();
    el('r-sub').textContent='최신순';
  }
})();
</script>
"""


def build(pg):
    src = io.open(os.path.join(ROOT, "sgc.html"), encoding="utf-8").read()
    s = src.replace("sgc.html", pg["file"])
    t = "여두 · " + pg["title"] + " 전략"
    s = re.sub(r"<title>[^<]*</title>", "<title>%s</title>" % t, s, count=1)
    for k in ('property="og:title"', 'name="twitter:title"'):
        s = re.sub(r'(<meta %s content=")[^"]*' % k, lambda m: m.group(1) + t, s, count=1)
    for k in ('name="description"', 'property="og:description"', 'name="twitter:description"'):
        s = re.sub(r'(<meta %s content=")[^"]*' % k, lambda m: m.group(1) + pg["desc"], s, count=1)
    i = s.index('<main'); j = s.index("</body>")
    body = (MAIN.replace("@@TITLE@@", pg["title"].replace("&", "&amp;")).replace("@@LEDE@@", pg["lede"])
            .replace("@@FOOT@@", pg["foot"]).replace("@@IDS@@", json.dumps(pg["ids"]))
            .replace("@@TABHIDE@@", "" if len(pg["ids"]) > 1 else " hidden"))
    s = s[:i] + body + "\n" + s[j:]
    io.open(os.path.join(ROOT, pg["file"]), "w", encoding="utf-8", newline="\n").write(s)


if __name__ == "__main__":
    for pg in PAGES:
        build(pg)
    # 2026-12-08: MAIN 의 설명서 자리는 비어 있다. 바로 strategy_guide 로 채운다(전에는 따로 안 돌리면 dtck, rd 설명서가 빠진 채 남았음, 12-07 ~ 12-08)
    import subprocess
    subprocess.run([sys.executable, os.path.join(ROOT, "build", "strategy_guide.py")], check=True, capture_output=True)
    print("dtck.html · rd.html 생성 + 설명서 채움")
