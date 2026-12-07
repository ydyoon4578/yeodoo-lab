# -*- coding: utf-8 -*-
"""추적 전략 페이지 성과 구역을 rrot.html(실질금리 성장/가치 전환) 틀로 맞춘다 (2026-12-07 사용자 «실질금리 페이지 기준으로 다 맞춰줘»).

대상: sgc.html, sbc.html, dtck.html, rd.html. 각 페이지의 기존 스크립트는 그대로 두고, <head> 의 STD:BEGIN ~ STD:END 블록이
  1) 맨 위 요약 카드 = 이번 달 상태 1칸 + 연수익률, 지수 대비 연 초과(IR, t), 샤프, 최대 낙폭 (rrot 와 같은 5칸)
     기존 카드(체결 이후 초과, 오늘 초과 …)는 «체결일 이후 성과» 구역 머리로 옮김
  2) 최근 10년 성과 표(rrot 열 구성), 기간별 성과 표, 누적 성과(기간 버튼 + 시작/끝 달), 해마다(+ 국면/세기별) 를 새로 그리고
  3) 같은 내용의 기존 구역(10년 요약, 기간별 누적, 누적, 해마다)은 숨긴다.
월 기록 = 각 페이지가 쓰는 자료 그대로(sgc_track.monthly, sbc_track[_spx].monthly, tilt_bt + strat_track hist).
layout_kit 보다 먼저 돌아야 하므로 LAYOUT:BEGIN 바로 앞에 넣는다. pdf_kit.py 가 끝에 부른다. 멱등.
"""
import io, os, re, sys
try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = ["sgc.html", "sbc.html", "dtck.html", "rd.html"]
B, E = "<!-- STD:BEGIN -->", "<!-- STD:END -->"

BLOCK = r"""<style>
  html:root{--vcol:#4F86D0;--gcol:#8A5CC2}
  html[data-theme="dark"]:root{--vcol:#8FB4E8;--gcol:#B99BE6}
  #sbt tr.cst td{color:var(--muted);font-size:.92em}
  .std-two{display:grid;grid-template-columns:1fr 1fr;gap:16px}
  @media (max-width:760px){.std-two{grid-template-columns:1fr}}
</style>
<script>
(function(){
  var FN=(location.pathname.split('/').pop()||'').toLowerCase();
  var UN={SPX:'S&P 500 TR',NDX:'나스닥 100 TR'};
  // 페이지별 자료와 첫 칸(이번 달 상태)
  var CFG={
    'sgc.html':{tabs:'u',src:function(u){return [u==='ndx'?'data/sgc_track_ndx.json':'data/sgc_track.json'];},
      rows:function(a){return (a[0].monthly||[]).map(function(r){return {m:r.m,fund:r.fund,bench:r.bench,g:r.shares?(r.shares.V>=.99?'V':r.shares.V>0?'H':'E'):null};});},
      ix:function(u){return u==='ndx'?'나스닥 100 TR':'S&P 500 TR';},
      tile:function(a){var s=a[0].shares||{};return {edge:s.V>0?'vcol':'gcol',v:'E '+Math.round((s.E||0)*100)+' / V '+Math.round((s.V||0)*100),l:(a[0].exec_date||'').slice(0,7)+' 구성',e:'기대성장 / 가치주 (%)'};},
      band:function(r){return r.g==='V'?['var(--vcol)',.22]:r.g==='H'?['var(--vcol)',.10]:r.g==='E'?['var(--gcol)',.10]:null;},
      legend:'배경: 진한 파랑 = 가치주 100%, 연한 파랑 = 반반, 흰 배경 = 기대성장 100%',
      grp:{t:'구성',keys:[['E','기대성장 100%'],['H','반반'],['V','가치주 100%']]},
      cost:'비용 편도 0.10% 반영된 기록입니다(월말 판단, 다음 거래일 체결).'},
    'sbc.html':{tabs:'u',src:function(u){return [u==='ndx'?'data/sbc_track.json':'data/sbc_track_spx.json'];},
      rows:function(a){return (a[0].monthly||[]).map(function(r){return {m:r.m,fund:r.fund,bench:r.bench,g:r.k==null?null:String(Math.round(r.k))};});},
      ix:function(u){return u==='ndx'?'나스닥 100 TR':'S&P 500 TR';},
      tile:function(a){var j=a[0];return {edge:'accent',v:'세기 '+j.k,l:(j.exec_date||'').slice(0,7)+' 기울임',e:'지난달 세기 '+(j.k_prev==null?'—':Math.round(j.k_prev))};},
      band:function(r){return r.g==='2'?['var(--champ)',.18]:r.g==='1'?['var(--champ)',.08]:null;},
      legend:'배경: 진한 색 = 세기 2, 연한 색 = 세기 1, 흰 배경 = 세기 0',
      grp:{t:'세기',keys:[['2','세기 2'],['1','세기 1'],['0','세기 0']]},
      cost:'매매 비용 없음 기준입니다(월말 판단, 다음 거래일 체결).'},
    'dtck.html':{tabs:'id',ids:['spx_dtck','ndx_dtck'],src:function(){return ['data/strat_track.json','data/tilt_bt.json'];},
      rows:tiltRows,ix:function(u){return /^ndx/.test(u)?'나스닥 100 TR':'S&P 500 TR';},tile:tiltTile,band:null,grp:null,
      cost:'비용 편도 0.10% 반영된 기록입니다(월말 판단, 다음 거래일 체결).'},
    'rd.html':{tabs:'id',ids:['spx_rd'],src:function(){return ['data/strat_track.json','data/tilt_bt.json'];},
      rows:tiltRows,ix:function(){return 'S&P 500 TR';},tile:tiltTile,band:null,grp:null,
      cost:'비용 편도 0.10% 반영된 기록입니다(월말 판단, 다음 거래일 체결).'}
  };
  var C=CFG[FN]; if(!C) return;
  var U=null;
  function tiltRows(a,u){var s=(a[0].strats||[]).filter(function(x){return x.id===u;})[0]||{}, mm={};
    (((a[1]||{}).s||{})[u]||[]).forEach(function(r){mm[r.m]={m:r.m,fund:r.bench+r.ex,bench:r.bench};});
    (s.hist||[]).forEach(function(r){mm[r.m]={m:r.m,fund:r.fund,bench:r.bench};});
    return Object.keys(mm).sort().map(function(k){return mm[k];});}
  function tiltTile(a,u){var s=(a[0].strats||[]).filter(function(x){return x.id===u;})[0]||{};
    return {edge:'accent',v:s.active_share==null?'—':(s.active_share*100).toFixed(1)+'%',l:(a[0].exec_date||'').slice(0,7)+' 액티브 비중',e:(s.n_hold||0)+'종 보유, 지수 대비 비중 차이 합 ÷ 2'};}
  var el=function(i){return document.getElementById(i);};
  function esc(x){return (x==null?'':String(x)).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
  function p1(v){return v==null||isNaN(v)?'—':(v>0?'+':'')+v.toFixed(1)+'%';}
  function pp(v){return v==null||isNaN(v)?'—':(v>0?'+':'')+v.toFixed(1)+'%p';}
  function cls(v){return v>0?'up':(v<0?'dn':'');}
  function st(rows){var f=rows.map(function(r){return r.fund/100;}),b=rows.map(function(r){return r.bench/100;}),n=f.length,e=f.map(function(v,i){return v-b[i];});
    var cg=function(x){return (Math.pow(x.reduce(function(a,v){return a*(1+v);},1),12/x.length)-1)*100;};
    var mean=function(x){return x.reduce(function(a,v){return a+v;},0)/x.length;};
    var sd=function(x){var m=mean(x);return Math.sqrt(x.reduce(function(a,v){return a+(v-m)*(v-m);},0)/(x.length-1));};
    var mdd=function(x){var l=1,p=1,m=0;x.forEach(function(v){l*=1+v;p=Math.max(p,l);m=Math.min(m,l/p-1);});return m*100;};
    var a=e.filter(function(v){return Math.abs(v)>1e-12;});
    return {n:n,cagr:cg(f),bcagr:cg(b),vol:sd(f)*Math.sqrt(12)*100,bvol:sd(b)*Math.sqrt(12)*100,sh:mean(f)/sd(f)*Math.sqrt(12),bsh:mean(b)/sd(b)*Math.sqrt(12),
      mdd:mdd(f),bmdd:mdd(b),ex:mean(e)*1200,te:sd(e)*Math.sqrt(12)*100,ir:mean(e)/sd(e)*Math.sqrt(12),t:mean(e)/sd(e)*Math.sqrt(n),win:a.length?a.filter(function(v){return v>0;}).length/a.length*100:null};}
  var SEC='<section aria-labelledby="sb-h" id="std-bt"><h2 class="lbl" id="sb-h">최근 10년 성과 <span class="sub" id="sb-sub"></span></h2><p class="lblnote" id="sb-note"></p><div class="tblwrap"><table class="gt" id="sbt"></table></div></section>'+
    '<section class="half" aria-labelledby="sq-h" id="std-per"><h2 class="lbl" id="sq-h">기간별 성과 <span class="sub" id="sq-sub"></span></h2><div class="tblwrap"><table class="gt" id="sper"></table></div></section>'+
    '<section class="half" aria-labelledby="sy-h" id="std-yr"><h2 class="lbl" id="sy-h">해마다</h2><div class="std-two"><div class="tblwrap"><table class="gt" id="syr"></table></div><div class="tblwrap"><table class="gt" id="srg"></table></div></div></section>';
  var SECP='<section aria-labelledby="sp-h" id="std-cum" data-cat="point"><h2 class="lbl" id="sp-h">누적 성과 <span class="sub" id="sp-sub"></span></h2><div class="chartbox" id="spc"></div></section>';
  function setup(){
    var main=el('main'); if(!main) return;
    // 같은 내용의 기존 구역 숨기기
    ['bt','pchart','ptbl','per','yr','rg'].forEach(function(i){var x=el(i);var s=x&&x.closest('section');if(s&&!/^std-/.test(s.id))s.hidden=true;});
    var mon=el('mon'), ms=mon&&mon.closest('section'), t=document.createElement('div'); t.innerHTML=SEC+SECP;
    [].slice.call(t.children).forEach(function(n){main.insertBefore(n,ms||null);});
    // 요약 카드: 새 5칸을 기존 자리에, 기존 카드는 체결일 이후 구역 머리로(sbc 는 같은 내용이라 숨김)
    var k=el('kpi'), sk=document.createElement('div'); sk.className='tally'; sk.id='skpi';
    if(k){k.parentNode.insertBefore(sk,k);
      var cs=el('chart')&&el('chart').closest('section');
      if(FN==='sbc.html'||!cs){k.hidden=true;k.style.display='none';} else {k.id='kpi';cs.insertBefore(k,cs.querySelector('.chartbox')||null);}}
  }
  function cur(){
    if(C.tabs==='u'){return (location.hash.match(/u=(ndx|spx)/)||[])[1]||'spx';}
    if(C.tabs==='id'){var b=document.querySelector('#utab button.on');return b?b.getAttribute('data-id'):C.ids[0];}
    return null;}
  var CACHE={};
  function get(u){return CACHE[u]||(CACHE[u]=fetch(u,{cache:'no-cache'}).then(function(r){return r.ok?r.json():null;}));}
  function render(){var u=cur(); U=u;
    Promise.all(C.src(u).map(get)).then(function(a){if(!a[0])return; if(U!==u)return;
      var ALL=C.rows(a,u).filter(function(r){return r.fund!=null&&r.bench!=null;}), R=ALL.slice(-120), IX=C.ix(u); if(R.length<13)return;
      var S=st(R), H=st(R.slice(-36)), T=C.tile(a,u);
      function ty(edge,v,l,e){return '<div class="ty" style="--edge:var(--'+edge+')"><b>'+v+'</b><span>'+l+'</span><em>'+e+'</em></div>';}
      document.getElementById('skpi').innerHTML=ty(T.edge,T.v,T.l,T.e)+ty('deploy',S.cagr.toFixed(1)+'%','연수익률','지수 '+S.bcagr.toFixed(1)+'%')+ty('champ',pp(S.ex),'지수 대비 연 초과','IR '+S.ir.toFixed(2)+', t '+S.t.toFixed(2))+
        ty('rp',S.sh.toFixed(2),'샤프','지수 '+S.bsh.toFixed(2))+ty('hot',S.mdd.toFixed(1)+'%','최대 낙폭','지수 '+S.bmdd.toFixed(1)+'%');
      el('sb-sub').textContent=R[0].m+' ~ '+R[R.length-1].m+' · '+R.length+'개월';
      el('sb-note').textContent=C.cost+' 비교 기준 '+IX+'.';
      el('sbt').innerHTML='<thead><tr><th>구간</th><th class="r">전략 연수익</th><th class="r">'+esc(IX)+'</th><th class="r">연 초과</th><th class="r">추적오차</th><th class="r">IR</th><th class="r">t</th><th class="r">월 승률</th><th class="r">샤프 (지수)</th><th class="r">변동성 (지수)</th><th class="r">최대 낙폭 (지수)</th></tr></thead><tbody>'+
        [['최근 10년',S],['최근 3년 '+R[Math.max(0,R.length-36)].m+'~',H]].map(function(x){var s=x[1];return '<tr><td>'+x[0]+'</td><td class="r">'+p1(s.cagr)+'</td><td class="r">'+p1(s.bcagr)+'</td><td class="r '+cls(s.ex)+'">'+pp(s.ex)+'</td><td class="r">'+s.te.toFixed(1)+'%</td><td class="r">'+s.ir.toFixed(2)+'</td><td class="r">'+s.t.toFixed(2)+'</td><td class="r">'+(s.win==null?'—':s.win.toFixed(0)+'%')+'</td><td class="r">'+s.sh.toFixed(2)+' ('+s.bsh.toFixed(2)+')</td><td class="r">'+s.vol.toFixed(1)+'% ('+s.bvol.toFixed(1)+'%)</td><td class="r">'+s.mdd.toFixed(1)+'% ('+s.bmdd.toFixed(1)+'%)</td></tr>';}).join('')+'</tbody>';
      var last=R[R.length-1].m, PER=[['1개월',1],['3개월',3],['6개월',6],['올해',+last.slice(5)],['1년',12],['3년',36],['5년',60],['10년',R.length]];
      el('sq-sub').textContent=last+' 말까지';
      el('sper').innerHTML='<thead><tr><th>기간</th><th class="r">전략</th><th class="r">'+esc(IX)+'</th><th class="r">초과</th><th class="r">전략 연율</th><th class="r">'+esc(IX)+' 연율</th><th class="r">연율 초과</th></tr></thead><tbody>'+
        PER.map(function(x){var k=Math.min(x[1],R.length), sub=R.slice(-k), f=sub.reduce(function(q,r){return q*(1+r.fund/100);},1)-1, b=sub.reduce(function(q,r){return q*(1+r.bench/100);},1)-1;
          var an=k>12, fa=an?(Math.pow(1+f,12/k)-1)*100:null, ba=an?(Math.pow(1+b,12/k)-1)*100:null;
          return '<tr><td>'+x[0]+(x[0]==='10년'||x[0]==='올해'?' <span class="mu">('+k+'개월)</span>':'')+'</td><td class="r '+cls(f)+'">'+p1(f*100)+'</td><td class="r '+cls(b)+'">'+p1(b*100)+'</td><td class="r '+cls(f-b)+'">'+pp((f-b)*100)+'</td><td class="r '+(an?cls(fa):'')+'">'+(an?p1(fa):'—')+'</td><td class="r '+(an?cls(ba):'')+'">'+(an?p1(ba):'—')+'</td><td class="r '+(an?cls(fa-ba):'')+'">'+(an?pp(fa-ba):'—')+'</td></tr>';}).join('')+'</tbody>';
      // 누적 성과: 기간 버튼 + 시작/끝 달(rrot drawCum 과 같음)
      var PB=[['1년',12],['3년',36],['5년',60],['10년',0]], CR=window._SCR&&window._SCR.u===u&&window._SCR.n===R.length?window._SCR:(window._SCR={u:u,a:0,b:R.length-1,n:R.length,k:'10년'});
      el('sp-sub').textContent=C.legend||'';
      function drawCum(){var A0=CR.a,B0=CR.b,RR=R.slice(A0,B0+1);
        var W=900,Hh=300,pad=40,lf=1,lb=1,F=[1],Bb=[1];RR.forEach(function(r){lf*=1+r.fund/100;lb*=1+r.bench/100;F.push(lf);Bb.push(lb);});
        var all=F.concat(Bb),mx=Math.max.apply(null,all),mn=Math.min.apply(null,all),lhi=Math.log(mx)+.02,llo=Math.log(mn)-.02,N=RR.length;
        var xs=function(i){return pad+i*(W-pad-10)/N;},ys=function(v){return Hh-24-((Math.log(v)-llo)/(lhi-llo))*(Hh-40);};
        var bg=C.band?RR.map(function(r,i){var c=C.band(r);return c?'<rect x="'+xs(i)+'" y="8" width="'+((W-pad-10)/N+.5)+'" height="'+(Hh-32)+'" fill="'+c[0]+'" opacity="'+c[1]+'"/>':'';}).join(''):'';
        var path=function(A){return A.map(function(v,i){return (i?'L':'M')+xs(i).toFixed(1)+' '+ys(v).toFixed(1);}).join('');};
        function pp0(x){var v=(x-1)*100;return (v>=0?'+':'')+v.toFixed(Math.abs(v)<10?1:0);}
        var rg=(mx-mn)*100, stp=[1,2,5,10,20,25,50,100,200,500].find(function(x){return rg/x<=6;})||1000, cand=[]; for(var t0=Math.ceil((mn-1)*100/stp)*stp;t0<=(mx-1)*100;t0+=stp)cand.push(1+t0/100);
        var yt=cand.map(function(v){var t=Math.round((v-1)*100);return '<line x1="'+pad+'" x2="'+(W-10)+'" y1="'+ys(v)+'" y2="'+ys(v)+'" stroke="'+(v===1?'var(--muted)':'var(--line-soft)')+'"/><text x="'+(pad-6)+'" y="'+(ys(v)+4)+'" text-anchor="end" font-size="9" fill="var(--muted)">'+(t>0?'+':'')+t+'%</text>';}).join('');
        var st_=N<=18?1:N<=40?3:12, xt=RR.map(function(r,i){var mm=+r.m.slice(5);var show=st_===12?mm===1:(mm-1)%st_===0;return show?'<text x="'+xs(i)+'" y="'+(Hh-6)+'" font-size="9" fill="var(--muted)">'+(st_===12?r.m.slice(0,4):r.m.slice(2).replace('-','.'))+'</text>':'';}).join('');
        var opt=function(sel){return R.map(function(r,i){return '<option value="'+i+'"'+(i===sel?' selected':'')+'>'+r.m+'</option>';}).join('');};
        var ctl='<div class="pctl" style="display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:0 0 8px;font-size:12px">'+PB.map(function(x){var on=CR.k===x[0];return '<button type="button" data-k="'+x[0]+'" data-n="'+x[1]+'" style="padding:3px 10px;border:1px solid var(--line);border-radius:6px;cursor:pointer;background:'+(on?'var(--panel-2)':'transparent')+';color:var(--ink);font-weight:'+(on?'700':'400')+'">'+x[0]+'</button>';}).join('')+
          '<span class="mu" style="margin-left:8px">직접</span><select id="spc-a" style="font-size:12px">'+opt(A0)+'</select><span class="mu">~</span><select id="spc-b" style="font-size:12px">'+opt(B0)+'</select>'+
          '<span class="mu" style="margin-left:auto">'+RR[0].m+' ~ '+RR[N-1].m+', '+N+'개월, 누적 차이 '+pp((lf-lb)*100)+'</span></div>';
        el('spc').innerHTML=ctl+'<svg viewBox="0 0 '+W+' '+Hh+'" width="100%" role="img" aria-label="누적 성과">'+bg+yt+xt+'<path d="'+path(Bb)+'" fill="none" stroke="var(--muted)" stroke-width="1.6" stroke-dasharray="4 3"/><path d="'+path(F)+'" fill="none" stroke="var(--accent)" stroke-width="2.2"/><text x="'+(W-12)+'" y="'+(ys(lf)-6)+'" text-anchor="end" font-size="10" font-weight="700" fill="var(--accent)">전략 '+pp0(lf)+'%</text><text x="'+(W-12)+'" y="'+(ys(lb)+16)+'" text-anchor="end" font-size="10" fill="var(--muted)">'+esc(IX)+' '+pp0(lb)+'%</text></svg>';
        [].forEach.call(el('spc').querySelectorAll('button[data-k]'),function(b){b.onclick=function(){var n=+b.dataset.n;CR.k=b.dataset.k;CR.b=R.length-1;CR.a=n?Math.max(0,R.length-n):0;drawCum();};});
        el('spc-a').onchange=function(){CR.a=Math.min(+this.value,CR.b);CR.k='';drawCum();};
        el('spc-b').onchange=function(){CR.b=Math.max(+this.value,CR.a);CR.k='';drawCum();};}
      drawCum();
      var Y={};R.forEach(function(r){(Y[r.m.slice(0,4)]=Y[r.m.slice(0,4)]||[]).push(r);});
      el('syr').innerHTML='<thead><tr><th>해</th><th class="r">전략</th><th class="r">'+esc(IX)+'</th><th class="r">초과</th></tr></thead><tbody>'+Object.keys(Y).sort().map(function(y){var a=Y[y],f=a.reduce(function(s,r){return s*(1+r.fund/100);},1)-1,b=a.reduce(function(s,r){return s*(1+r.bench/100);},1)-1;
        return '<tr><td>'+y+(a.length<12?' <span class="mu">('+a.length+'개월)</span>':'')+'</td><td class="r '+cls(f)+'">'+p1(f*100)+'</td><td class="r '+cls(b)+'">'+p1(b*100)+'</td><td class="r '+cls(f-b)+'">'+pp((f-b)*100)+'</td></tr>';}).join('')+'</tbody>';
      function rgrow(lab,a,sub){if(!a.length)return '';var f=a.reduce(function(s,r){return s+r.fund;},0)/a.length,b=a.reduce(function(s,r){return s+r.bench;},0)/a.length,
        w=a.filter(function(r){return Math.abs(r.fund-r.bench)>1e-9;}),wn=w.length?(w.filter(function(r){return r.fund>r.bench;}).length/w.length*100).toFixed(0)+'%':'—';
        return '<tr'+(sub?' class="mu"':'')+'><td>'+(sub?'&nbsp;&nbsp;└ ':'<b>')+lab+(sub?'':'</b>')+'</td><td class="r">'+a.length+'</td><td class="r '+cls(f)+'">'+p1(f)+'</td><td class="r '+cls(b)+'">'+p1(b)+'</td><td class="r '+cls(f-b)+'">'+pp(f-b)+'</td><td class="r">'+wn+'</td></tr>';}
      var G=C.grp||{t:'지수 방향',keys:[]}, ups=function(a){return a.filter(function(r){return r.bench>0;});}, dns=function(a){return a.filter(function(r){return r.bench<=0;});};
      el('sy-h').textContent=C.grp?'해마다, '+G.t+'마다':'해마다, 지수 방향별';
      el('srg').innerHTML='<thead><tr><th>'+esc(G.t)+'</th><th class="r">개월</th><th class="r">전략 월평균</th><th class="r">'+esc(IX)+' 월평균</th><th class="r">월 초과</th><th class="r">월 승률</th></tr></thead><tbody>'+
        (C.grp?G.keys.map(function(x){var a=R.filter(function(r){return r.g===x[0];});return rgrow(esc(x[1]),a,0)+rgrow(esc(IX)+' 상승 달',ups(a),1)+rgrow(esc(IX)+' 하락 달',dns(a),1);}).join('')
          :rgrow('전체',R,0)+rgrow(esc(IX)+' 상승 달',ups(R),1)+rgrow(esc(IX)+' 하락 달',dns(R),1))+'</tbody>';
    });}
  function ready(f){if(document.readyState!=='loading')f();else document.addEventListener('DOMContentLoaded',f);}
  ready(function(){setup();render();
    document.addEventListener('click',function(e){var b=e.target.closest&&e.target.closest('#utab button');if(b)setTimeout(render,30);});
    window.addEventListener('hashchange',render);});
})();
</script>"""


def apply(fn):
    p = os.path.join(ROOT, fn)
    if not os.path.exists(p): return False
    s = io.open(p, encoding="utf-8").read()
    blk = B + "\n" + BLOCK + "\n" + E
    if B in s:
        n = re.sub(re.escape(B) + ".*?" + re.escape(E), lambda m: blk, s, flags=re.S)
    else:
        i = s.find("<!-- LAYOUT:BEGIN -->")
        if i < 0: i = s.find("</head>")
        n = s[:i] + blk + "\n" + s[i:]
    if n != s:
        io.open(p, "w", encoding="utf-8", newline="\n").write(n)
    return True


if __name__ == "__main__":
    for f in FILES: print(f, apply(f))
