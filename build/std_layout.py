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
  #skpi.ks,#kpi.tally{display:grid;grid-template-columns:1.3fr repeat(3,1fr);gap:0;margin-top:14px;border:1px solid var(--line);border-radius:6px;background:var(--card,transparent)}
  #kpi.tally{grid-template-columns:repeat(auto-fit,minmax(150px,1fr))}
  #skpi .kc,#kpi .ty{padding:11px 16px 12px;border:0;border-left:1px solid var(--line);border-radius:0;background:transparent;min-width:0;display:flex;flex-direction:column;box-shadow:none}
  #skpi .kc:first-child,#kpi .ty:first-child{border-left:0}
  #skpi .kl,#kpi .ty span{order:1;display:block;font-size:11.5px;letter-spacing:.02em;color:var(--muted);margin:0 0 5px}
  #skpi .kv,#kpi .ty > b{order:2;font-family:inherit!important;letter-spacing:-.01em;display:block;font-size:24px;font-weight:650;line-height:1.1;font-variant-numeric:tabular-nums;color:var(--ink)}
  #skpi .ke,#kpi .ty em{order:3;display:block;font-style:normal;font-size:12px;color:var(--muted);margin-top:6px;font-variant-numeric:tabular-nums;white-space:normal}
  #skpi .ke b{font-weight:600;color:var(--ink)}
  #kpi .ty em b{display:inline;font-family:inherit;font-size:inherit;font-weight:600;color:var(--ink)}
  #skpi .up,#kpi .up{color:#1a8f4c!important} #skpi .dn,#kpi .dn{color:#d0453f!important}
  @media screen and (max-width:760px){#skpi.ks,#kpi.tally{grid-template-columns:1fr 1fr} #skpi .kc,#kpi .ty{border-left:0;border-top:1px solid var(--line)}}
  .ty em i{font-style:normal;font-weight:700}
  .ty em i.up{color:var(--deploy)} .ty em i.dn{color:var(--hot)}
  .tblwrap .up{color:var(--deploy)} .tblwrap .dn{color:var(--hot)}   /* 2026-12-09 rrot 처럼 표 안 증감 색(span 포함) */
  #sbt .gL{border-left:1px solid var(--line-soft)}
  .epiw{display:grid;grid-template-columns:minmax(0,1fr);gap:14px} .epih{font-size:14px;margin:4px 0 2px} .episvg{max-height:96px;display:block;margin:4px 0}
  @media screen{section:has(> #c-h) > .tally:not([hidden]){margin:8px 0 10px} @media (max-width:760px){section:has(> #c-h){display:block}}}
</style>
<script>
(function(){
  var FN=(location.pathname.split('/').pop()||'').toLowerCase();
  var UN={SPX:'S&P 500 TR',NDX:'나스닥 100 TR'};
  // 페이지별 자료와 첫 칸(이번 달 상태)
  var CFG={
    'sgc.html':{tabs:'u',src:function(u){return [u==='ndx'?'data/sgc_track_ndx.json':'data/sgc_track.json'];},
      rows:function(a){return (a[0].monthly||[]).map(function(r){return {m:r.m,fund:r.fund,bench:r.bench,turn:r.turn,g:r.shares?(r.shares.V>=.99?'V':r.shares.V>0?'H':'E'):null};});},
      ix:function(u){return u==='ndx'?'나스닥 100 TR':'S&P 500 TR';},
      tile:function(a){var s=a[0].shares||{};return {edge:s.V>0?'vcol':'gcol',v:'E '+Math.round((s.E||0)*100)+' / V '+Math.round((s.V||0)*100),l:(a[0].exec_date||'').slice(0,7)+' 구성',e:'기대성장 / 가치주 (%)'};},
      band:function(r){return r.g==='V'?['var(--vcol)',.22]:r.g==='H'?['var(--vcol)',.10]:r.g==='E'?['var(--gcol)',.10]:null;},
      legend:'배경: 진한 파랑 = 가치주 100%, 연한 파랑 = 반반, 흰 배경 = 기대성장 100%',
      grp:{t:'구성',keys:[['E','기대성장 100%'],['H','반반'],['V','가치주 100%']]},
      cost:'비용 편도 0.10% 반영된 기록입니다(월말 판단, 다음 거래일 체결).'},
    'sbc.html':{tabs:'u',src:function(u){return [u==='ndx'?'data/sbc_track.json':'data/sbc_track_spx.json'];},
      rows:function(a,u){var R=(a[0].monthly||[]).map(function(r){return {m:r.m,fund:r.fund,bench:r.bench,turn:r.turn,idx:!!r.idx,g:r.k==null?null:String(Math.round(r.k))};});   // 2026-12-10 사용자: 거래비용 반영 줄(rrot 처럼 사고판 금액 × 0.08%, 바구니↔지수 = 200%, 2020-09 첫 달 매수 비용 뺌)
        R.forEach(function(r,i){var p=R[i-1];r.tc=(!p||r.m<=(u==='ndx'?'2016-12':'2020-09'))?0:(p.idx!==r.idx?2:(r.idx?0:(r.turn==null?0:2*r.turn/100)))*0.08;});return R;},costRow:1,
      ix:function(u){return u==='ndx'?'나스닥 100 TR':'S&P 500 TR';},
      tile:function(a,u){var j=a[0],n=+j.n_hold||50,ix=(j.holdings||[]).some(function(h){return h.t==='QQQM';});return {edge:'accent',v:ix?'나스닥 100 ETF':n+'종목',l:(j.exec_date||'').slice(0,7)+' 보유',e:ix?'50일선이 200일선 아래라 이번 달은 QQQM 보유':((u==='ndx'&&(j.exec_date||'')>='2027-01')?'상한 없음, 매달 50종목 맞춤':'한 회사 10% 상한, 매달 50종목 맞춤')};},   // 2026-12-10 하락 방어 켜진 달
      band:null,legend:'',grp:null,
      cost:'기록은 매매 비용 0, 성과 표의 «거래비용 반영» 줄은 사고판 금액 × 0.08%(첫 달 매수 비용 뺌)입니다.'},
    'dtck.html':{tabs:'id',ids:['spx_dtck','ndx_dtck'],src:function(){return ['data/strat_track.json','data/tilt_bt.json'];},
      rows:tiltRows,ix:function(u){return /^ndx/.test(u)?'나스닥 100 TR':'S&P 500 TR';},tile:tiltTile,band:null,grp:null,costRow:1,
      cost:'기록은 매매 비용 0, 성과 표의 «거래비용 반영» 줄은 사고팔 때 한쪽 0.10%(비용 = 그달 비중 변화 합 × 0.10%, 첫 달 매수 비용 뺌)입니다. 월말 판단, 다음 거래일 체결.'},
    'rd.html':{tabs:'id',ids:['spx_rd'],src:function(){return ['data/strat_track.json','data/tilt_bt.json'];},
      rows:tiltRows,ix:function(){return 'S&P 500 TR';},tile:tiltTile,band:null,grp:null,
      cost:'비용 편도 0.10% 반영된 기록입니다(월말 판단, 다음 거래일 체결).'}
  };
  var C=CFG[FN]; if(!C) return;
  var U=null;
  function tiltRows(a,u){var s=(a[0].strats||[]).filter(function(x){return x.id===u;})[0]||{}, mm={};
    (((a[1]||{}).s||{})[u]||[]).forEach(function(r){mm[r.m]={m:r.m,fund:r.bench+r.ex,bench:r.bench,tc:r.tc||0};});
    (s.hist||[]).forEach(function(r){mm[r.m]={m:r.m,fund:r.fund,bench:r.bench};});
    return Object.keys(mm).sort().map(function(k){return mm[k];});}
  function tiltTile(a,u){var s=(a[0].strats||[]).filter(function(x){return x.id===u;})[0]||{};
    return {edge:'accent',v:s.active_share==null?'—':(s.active_share*100).toFixed(1)+'%',l:(a[0].exec_date||'').slice(0,7)+' 액티브 비중',e:(s.n_hold||0)+'종 보유, 지수 대비 비중 차이 합 ÷ 2'};}
  var el=function(i){return document.getElementById(i);};
  // 2026-12-07 사용자: 급등, 급락 구간별 성과(이름난 구간만, S&P 500 과 나스닥 100 같은 구간, 급등 급락 6개씩). 월말 기준.
  var EPI=[['up','백신과 실적 회복','2020-11','2021-12'],['up','2022년 4분기 물가 둔화 반등','2022-10','2022-11'],['up','생성형 AI 상승','2023-01','2023-07'],
    ['up','연준 금리 인하 기대','2023-11','2024-03'],['up','관세 유예 뒤 반등','2025-05','2025-10'],['up','2026년 4~5월 반등','2026-04','2026-05'],
    ['dn','2020년 9~10월 기술주 조정','2020-09','2020-10'],['dn','2022년 긴축 약세장','2022-01','2022-09'],['dn','2023년 가을 금리 급등','2023-08','2023-10'],
    ['dn','2025년 관세 충격','2025-02','2025-04'],['dn','2026년 2~3월 조정','2026-02','2026-03'],['dn','2026년 10~11월 조정','2026-10','2026-11']];
  function epiHTML(R,IX){
    var EP=EPI.filter(function(e){return e[2]>=R[0].m;});   // 2026-12-09 기록 시작 전 구간은 빼고(sbc 2020-09~)
    var M={}; R.forEach(function(r){M[r.m]=r;});
    var nm=function(a,b){return (+b.slice(0,4)*12+ +b.slice(5))-(+a.slice(0,4)*12+ +a.slice(5))+1;};
    var c=function(v){return v>0?'up':(v<0?'dn':'');}, f1=function(v,u){return (v>0?'+':'')+v.toFixed(2)+u;};
    var e_=function(x){return String(x).replace(/[&<>"]/g,function(q){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[q];});};
    function one(k,ttl){
      var rows=EP.filter(function(e){return e[0]===k;}).map(function(e){
        var ms=Object.keys(M).filter(function(m){return m>=e[2]&&m<=e[3];});
        if(ms.length<nm(e[2],e[3]))return {e:e,v:null};
        var f=1,b=1; ms.forEach(function(m){f*=1+M[m].fund/100;b*=1+M[m].bench/100;});
        return {e:e,v:{f:(f-1)*100,b:(b-1)*100,x:(f-b)*100}};});
      var ok=rows.filter(function(r){return r.v;}), n=ok.length, win=ok.filter(function(r){return r.v.x>0;}).length;
      var av=function(k2){return n?ok.reduce(function(s,r){return s+r.v[k2];},0)/n:0;};
      var W=900,H=78,pd=10,bw=(W-2*pd)/rows.length, mx=Math.max.apply(null,ok.map(function(r){return Math.abs(r.v.x);}).concat([0.01])), y0=H/2-4, hh=H/2-16;
      var bars=rows.map(function(r,i){var x=pd+i*bw+bw*.25,w=bw*.5,lab=r.e[1].replace(/^20(\d\d)년 /,'$1 ');
        if(!r.v)return '<text x="'+(x+w/2)+'" y="'+(y0+4)+'" text-anchor="middle" font-size="10" fill="var(--muted)">기록 없음</text><text x="'+(x+w/2)+'" y="'+(H-2)+'" text-anchor="middle" font-size="9.5" fill="var(--muted)">'+e_(lab)+'</text>';
        var v=r.v.x,h=Math.max(1,Math.abs(v)/mx*hh),yy=v>=0?y0-h:y0;
        return '<rect x="'+x+'" y="'+yy+'" width="'+w+'" height="'+h+'" fill="var(--'+(v>=0?'deploy':'hot')+')" opacity=".85"/><text x="'+(x+w/2)+'" y="'+(v>=0?yy-3:yy+h+10)+'" text-anchor="middle" font-size="10" fill="var(--ink-2)">'+(v>0?'+':'')+v.toFixed(2)+'</text><text x="'+(x+w/2)+'" y="'+(H-2)+'" text-anchor="middle" font-size="9.5" fill="var(--muted)">'+e_(lab)+'</text>';}).join('');
      return '<div class="epib"><h3 class="epih">'+ttl+'</h3><p class="lblnote">'+rows.length+'개 구간 중 기록 있는 '+n+'개, 전략이 앞선 구간 <b>'+win+'개</b>, 평균 초과 <b class="'+c(av('x'))+'">'+f1(av('x'),'%p')+'</b></p>'+
        '<svg viewBox="0 0 '+W+' '+H+'" width="100%" role="img" aria-label="'+ttl+'" class="episvg"><line x1="'+pd+'" x2="'+(W-pd)+'" y1="'+y0+'" y2="'+y0+'" stroke="var(--line)"/>'+bars+'</svg>'+
        '<div class="tblwrap"><table class="gt"><thead><tr><th>구간</th><th>기간</th><th class="r">'+e_(IX)+'</th><th class="r">전략</th><th class="r">초과</th></tr></thead><tbody>'+
        rows.map(function(r){var p=r.e[2].slice(2).replace('-','.')+(r.e[3]!==r.e[2]?' ~ '+r.e[3].slice(2).replace('-','.'):'');
          return '<tr><td>'+e_(r.e[1])+'</td><td class="mu">'+p+'</td>'+(r.v?'<td class="r '+c(r.v.b)+'">'+f1(r.v.b,'%')+'</td><td class="r '+c(r.v.f)+'">'+f1(r.v.f,'%')+'</td><td class="r '+c(r.v.x)+'">'+f1(r.v.x,'%p')+'</td>':'<td class="r mu">—</td><td class="r mu">—</td><td class="r mu">—</td>')+'</tr>';}).join('')+
        (n?'<tr><td><b>평균</b></td><td></td><td class="r"><b>'+f1(av('b'),'%')+'</b></td><td class="r"><b>'+f1(av('f'),'%')+'</b></td><td class="r '+c(av('x'))+'"><b>'+f1(av('x'),'%p')+'</b></td></tr>':'')+'</tbody></table></div></div>';}
    return '<div class="epiw">'+one('up','급등 구간 '+EP.filter(function(e){return e[0]==='up';}).length+'개')+one('dn','급락 구간 '+EP.filter(function(e){return e[0]==='dn';}).length+'개')+'</div>';}
  function esc(x){return (x==null?'':String(x)).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
  function p1(v){return v==null||isNaN(v)?'—':(v>0?'+':'')+v.toFixed(1)+'%';}
  function pp(v){return v==null||isNaN(v)?'—':(v>0?'+':'')+v.toFixed(1)+'%p';}
  function cls(v){return v>0?'up':(v<0?'dn':'');}
  function sn(v,d){return (v>0?'+':'')+v.toFixed(d==null?2:d);}
  function wr(a){var w=a.filter(function(r){return Math.abs(r.fund-r.bench)>1e-9;}),k=w.filter(function(r){return r.fund>r.bench;}).length;return w.length?Math.round(k/w.length*100)+'% <span class="mu">('+k+'/'+w.length+')</span>':'—';}
  function st(rows){var f=rows.map(function(r){return r.fund/100;}),b=rows.map(function(r){return r.bench/100;}),n=f.length,e=f.map(function(v,i){return v-b[i];});
    var cg=function(x){return (Math.pow(x.reduce(function(a,v){return a*(1+v);},1),12/x.length)-1)*100;};
    var mean=function(x){return x.reduce(function(a,v){return a+v;},0)/x.length;};
    var sd=function(x){var m=mean(x);return Math.sqrt(x.reduce(function(a,v){return a+(v-m)*(v-m);},0)/(x.length-1));};
    var mdd=function(x){var l=1,p=1,m=0;x.forEach(function(v){l*=1+v;p=Math.max(p,l);m=Math.min(m,l/p-1);});return m*100;};
    var ud=function(up){var q=e.filter(function(v,i){return (up?b[i]>0:b[i]<=0)&&Math.abs(v)>1e-12;}),k=q.filter(function(v){return v>0;}).length;return q.length?{p:k/q.length*100,k:k,n:q.length}:null;};   // 2026-12-10 상승장·하락장 승률(rrot·inrev 와 같은 칸)
    var a=e.filter(function(v){return Math.abs(v)>1e-12;});   // 2026-12-10 차이(ex) = 전략 연수익 − 지수 연수익(옆에 보이는 두 숫자의 차), 옛 월 초과 평균 × 12 는 exm
    var tv=rows.filter(function(r){return r.turn!=null;}), turn=tv.length?tv.reduce(function(q,r){return q+r.turn;},0)/tv.length*12:null;   // 2026-12-09 rrot 처럼 연 회전율(편도)
    return {turn:turn,n:n,cagr:cg(f),bcagr:cg(b),vol:sd(f)*Math.sqrt(12)*100,bvol:sd(b)*Math.sqrt(12)*100,sh:mean(f)/sd(f)*Math.sqrt(12),bsh:mean(b)/sd(b)*Math.sqrt(12),
      mdd:mdd(f),bmdd:mdd(b),ex:cg(f)-cg(b),exm:mean(e)*1200,te:sd(e)*Math.sqrt(12)*100,ir:mean(e)/sd(e)*Math.sqrt(12),t:mean(e)/sd(e)*Math.sqrt(n),win:a.length?a.filter(function(v){return v>0;}).length/a.length*100:null,wup:ud(1),wdn:ud(0)};}
  var SEC='<section aria-labelledby="sb-h" id="std-bt"><h2 class="lbl" id="sb-h">최근 10년 성과 <span class="sub" id="sb-sub"></span></h2><p class="lblnote" id="sb-note"></p><div class="tblwrap"><table class="gt" id="sbt"></table></div></section>'+
    '<section class="half" aria-labelledby="sq-h" id="std-per"><h2 class="lbl" id="sq-h">기간별 성과 <span class="sub" id="sq-sub"></span></h2><div class="tblwrap"><table class="gt" id="sper"></table></div></section>'+
    '<section class="half" aria-labelledby="sy-h" id="std-yr"><h2 class="lbl" id="sy-h">해마다</h2><div class="tblwrap"><table class="gt" id="syr"></table></div></section>'+
    '<section aria-labelledby="sx-h" id="std-mx"><h2 class="lbl" id="sx-h">월별 초과 <span class="sub" id="sx-sub"></span></h2><p class="lblnote">칸 = 그 달 전략 − 지수(%p). 연간 = 그 해 전략 누적 − 지수 누적. 평균 = 그 달 칸들의 평균.</p><div class="tblwrap"><table class="gt" id="smx"></table></div><div class="chartbox" id="sxbar" style="margin-top:12px"></div></section>'+
    '<section aria-labelledby="sg-h" id="std-rg"><h2 class="lbl" id="sg-h">국면마다</h2><div class="tblwrap"><table class="gt" id="srg"></table></div></section>'+
    '<section aria-labelledby="se-h" id="std-epi"><h2 class="lbl" id="se-h">급등 급락 구간 <span class="sub">월말 기준, 두 지수 같은 구간</span></h2><div id="sepi"></div></section>';
  var SECP='<section aria-labelledby="sp-h" id="std-cum" data-cat="point"><h2 class="lbl" id="sp-h">누적 성과 <span class="sub" id="sp-sub"></span></h2><div class="chartbox" id="spc"></div></section>';
  function setup(){
    var main=el('main'); if(!main) return;
    // 같은 내용의 기존 구역 숨기기
    ['bt','pchart','ptbl','per','yr','rg'].forEach(function(i){var x=el(i);var s=x&&x.closest('section');if(s&&!/^std-/.test(s.id))s.hidden=true;});
    var mon=el('mon'), ms=mon&&mon.closest('section'), t=document.createElement('div'); t.innerHTML=SEC+SECP;
    [].slice.call(t.children).forEach(function(n){main.insertBefore(n,ms||null);});
    // 요약 카드: 새 5칸을 기존 자리에, 기존 카드는 체결일 이후 구역 머리로(sbc 는 같은 내용이라 숨김)
    var k=el('kpi'), sk=document.createElement('div'); sk.className='ks'; sk.id='skpi';
    if(k){k.parentNode.insertBefore(sk,k);
      var cs=el('chart')&&el('chart').closest('section');
      if(FN==='sbc.html'||!cs){k.hidden=true;k.style.display='none';} else {k.id='kpi';cs.insertBefore(k,cs.querySelector('.chartbox')||null);}}
  }
  function cur(){
    if(C.tabs==='u'){return (location.hash.match(/u=(ndx|spx)/)||[])[1]||'spx';}
    if(C.tabs==='id'){var b=document.querySelector('#utab button.on');return b?b.getAttribute('data-id'):C.ids[0];}
    return null;}
  function fullTurn(R,isI){var s=[],i;for(i=1;i<R.length;i++){var a=isI(R[i-1]),b=isI(R[i]),t=R[i].turn;s.push(a!==b?100:(b?0:(t==null?null:t)));}s=s.filter(function(v){return v!=null;});return s.length?s.reduce(function(x,y){return x+y;},0)/s.length*12:null;}   // 2026-12-10 사용자 산식: 회전율 = ((기간 매수 금액 + 기간 매도 금액) ÷ 2) ÷ 평균 자산. 바구니끼리 = 편도, 지수로 갈 때(올 때) = (100 + 100) ÷ 2 = 100%, 지수 유지 0
  function teOf(R){var e=R.map(function(r){return (r.fund-r.bench)/100;}),m=e.reduce(function(a,b){return a+b;},0)/e.length,v=e.reduce(function(a,b){return a+(b-m)*(b-m);},0)/(e.length-1);return Math.sqrt(v*12)*100;}
  var CACHE={};
  function get(u){return CACHE[u]||(CACHE[u]=fetch(u,{cache:'no-cache'}).then(function(r){return r.ok?r.json():null;}));}
  function render(){var u=cur(); U=u;
    Promise.all(C.src(u).map(get)).then(function(a){if(!a[0])return; if(U!==u)return;
      var ALL=C.rows(a,u).filter(function(r){return r.fund!=null&&r.bench!=null;}), R=(/sbc/.test(location.pathname)?ALL.filter(function(r){return r.m>=(u==='ndx'?'2016-12':'2020-09');}):ALL.slice(-120)), IX=C.ix(u); if(R.length<13)return;   // 2026-12-09 사용자: sbc 기간 2020-09~(rrot BT0 과 같음)
      var LB=R.length<120?'전체':'최근 10년', S=st(R), H=st(R.slice(-36)), T=C.tile(a,u), nc=function(x){return x.map(function(r){return {m:r.m,bench:r.bench,fund:r.fund-(r.tc||0)};});};   // 2026-12-07 사용자: 비용은 최근 10년 성과 표에만(rrot 처럼)
      function ty(edge,v,l,e){return '<div class="ty" style="--edge:var(--'+edge+')"><b>'+v+'</b><span>'+l+'</span><em>'+e+'</em></div>';}
      var kc=function(l,v,e){return '<div class="kc"><span class="kl">'+l+'</span><span class="kv">'+v+'</span><span class="ke">'+e+'</span></div>';}, gd=function(v,d,u){return '<b class="'+cls(v)+'">'+sn(v,d)+u+'</b>';};   // 2026-12-08 사용자: rrot 와 같은 4칸, 차이 초록/빨강
      document.getElementById('skpi').innerHTML=kc(T.l,T.v,T.e)+kc('연수익률',S.cagr.toFixed(1)+'%','지수 '+S.bcagr.toFixed(1)+'%, 차이 '+gd(S.ex,1,'%p')+', IR <b>'+S.ir.toFixed(2)+'</b>, t '+S.t.toFixed(2))+
        kc('샤프 지수',S.sh.toFixed(2),'지수 '+S.bsh.toFixed(2)+', 차이 '+gd(S.sh-S.bsh,2,''))+kc('최대 낙폭',S.mdd.toFixed(1)+'%','지수 '+S.bmdd.toFixed(1)+'%, 차이 '+gd(S.mdd-S.bmdd,1,'%p'))+kc('연 추적오차',teOf(R).toFixed(1)+'%','최근 3년 '+teOf(R.slice(-36)).toFixed(1)+'%')+(R.some(function(r){return r.turn!=null;})?kc('연 회전율(전체)',Math.round(fullTurn(R,function(r){return r.idx;}))+'%','(매수 + 매도) ÷ 2, 최근 3년 '+Math.round(fullTurn(R.slice(-37),function(r){return r.idx;}))+'%'):''); (function(k){var n=k.children.length; if(window.innerWidth>760) k.style.gridTemplateColumns='1.3fr repeat('+(n-1)+',1fr)';})(document.getElementById('skpi'));
        ty('rp',S.sh.toFixed(2),'샤프','지수 '+S.bsh.toFixed(2)+' · <i class="'+cls(S.sh-S.bsh)+'">'+sn(S.sh-S.bsh)+'</i>')+ty('hot',S.mdd.toFixed(1)+'%','최대 낙폭','지수 '+S.bmdd.toFixed(1)+'% · <i class="'+cls(S.mdd-S.bmdd)+'">'+sn(S.mdd-S.bmdd,1)+'%p</i>');
      el('sb-h').firstChild.textContent=(R.length<120?R[0].m+' 이후 성과 ':'최근 10년 성과 ');
      el('sb-sub').textContent=R[0].m+' ~ '+R[R.length-1].m+' · '+R.length+'개월';
      el('sb-note').textContent=C.cost+' 비교 기준 '+IX+'.';
      el('sbt').innerHTML='<thead><tr><th>구간</th><th class="r">전략 연수익</th><th class="r">'+esc(IX)+'</th><th class="r">연 초과</th><th class="r">IR</th><th class="r">t</th><th class="r">월 승률<br><span class="mu">지수 보유 달 제외</span></th><th class="r">상승장 승률<br><span class="mu">지수 오른 달</span></th><th class="r">하락장 승률<br><span class="mu">지수 빠진 달</span></th><th class="r gL">샤프<br><span class="mu">전략</span></th><th class="r"><br><span class="mu">지수</span></th><th class="r"><br><span class="mu">차이</span></th><th class="r gL">최대 낙폭<br><span class="mu">전략</span></th><th class="r"><br><span class="mu">지수</span></th><th class="r"><br><span class="mu">차이</span></th><th class="r gL">변동성 (지수)</th><th class="r">연 회전율<br><span class="mu">편도</span></th></tr></thead><tbody>'+
        (C.costRow?[[LB,S],[LB+', 거래비용 반영',st(nc(R)),1],['최근 3년 '+R[Math.max(0,R.length-36)].m+'~',H],['최근 3년, 거래비용 반영',st(nc(R.slice(-36))),1]]:[[LB,S],['최근 3년 '+R[Math.max(0,R.length-36)].m+'~',H]]).map(function(x){var s=x[1];return '<tr'+(x[2]?' class="cst"':'')+'><td>'+(x[2]?'&nbsp;&nbsp;└ ':'')+x[0]+'</td><td class="r">'+p1(s.cagr)+'</td><td class="r">'+p1(s.bcagr)+'</td><td class="r '+cls(s.ex)+'">'+pp(s.ex)+'</td><td class="r">'+s.ir.toFixed(2)+'</td><td class="r">'+s.t.toFixed(2)+'</td><td class="r">'+(s.win==null?'—':s.win.toFixed(0)+'%')+'</td><td class="r">'+(s.wup?s.wup.p.toFixed(0)+'% <span class="mu">('+s.wup.k+'/'+s.wup.n+')</span>':'—')+'</td><td class="r">'+(s.wdn?s.wdn.p.toFixed(0)+'% <span class="mu">('+s.wdn.k+'/'+s.wdn.n+')</span>':'—')+'</td><td class="r gL"><b>'+s.sh.toFixed(2)+'</b></td><td class="r mu">'+s.bsh.toFixed(2)+'</td><td class="r '+cls(s.sh-s.bsh)+'">'+sn(s.sh-s.bsh)+'</td><td class="r gL"><b>'+s.mdd.toFixed(1)+'%</b></td><td class="r mu">'+s.bmdd.toFixed(1)+'%</td><td class="r '+cls(s.mdd-s.bmdd)+'">'+sn(s.mdd-s.bmdd,1)+'%p</td><td class="r gL">'+s.vol.toFixed(1)+'% ('+s.bvol.toFixed(1)+'%)</td><td class="r">'+(s.turn==null?'—':s.turn.toFixed(0)+'%')+'</td></tr>';}).join('')+'</tbody>';
      var last=R[R.length-1].m, PER=[['1개월',1],['3개월',3],['6개월',6],['올해',+last.slice(5)],['1년',12],['3년',36],['5년',60],[R.length<120?'전체':'10년',R.length]];
      el('sq-sub').textContent=last+' 말까지';
      el('sper').innerHTML='<thead><tr><th>기간</th><th class="r">전략</th><th class="r">'+esc(IX)+'</th><th class="r">초과</th><th class="r">전략 연율</th><th class="r">'+esc(IX)+' 연율</th><th class="r">연율 초과</th><th class="r">월 승률</th></tr></thead><tbody>'+
        PER.map(function(x){var k=Math.min(x[1],R.length), sub=R.slice(-k), f=sub.reduce(function(q,r){return q*(1+r.fund/100);},1)-1, b=sub.reduce(function(q,r){return q*(1+r.bench/100);},1)-1;
          var an=k>12, fa=an?(Math.pow(1+f,12/k)-1)*100:null, ba=an?(Math.pow(1+b,12/k)-1)*100:null;
          return '<tr><td>'+x[0]+(x[0]==='10년'||x[0]==='전체'||x[0]==='올해'?' <span class="mu">('+k+'개월)</span>':'')+'</td><td class="r '+cls(f)+'">'+p1(f*100)+'</td><td class="r '+cls(b)+'">'+p1(b*100)+'</td><td class="r '+cls(f-b)+'">'+pp((f-b)*100)+'</td><td class="r '+(an?cls(fa):'')+'">'+(an?p1(fa):'—')+'</td><td class="r '+(an?cls(ba):'')+'">'+(an?p1(ba):'—')+'</td><td class="r '+(an?cls(fa-ba):'')+'">'+(an?pp(fa-ba):'—')+'</td><td class="r">'+wr(sub)+'</td></tr>';}).join('')+'</tbody>';
      // 누적 성과: 기간 버튼 + 시작/끝 달(rrot drawCum 과 같음)
      var LA=R.length<120?'전체':'10년', PB=[['1년',12],['3년',36],['5년',60],[LA,0]], CR=window._SCR&&window._SCR.u===u&&window._SCR.n===R.length?window._SCR:(window._SCR={u:u,a:0,b:R.length-1,n:R.length,k:LA});
      el('sp-sub').textContent=C.legend||'';
      function drawCum(){var A0=CR.a,B0=CR.b,RR=R.slice(A0,B0+1);
        var W=1300,Hh=300,pad=40,lf=1,lb=1,F=[1],Bb=[1];RR.forEach(function(r){lf*=1+r.fund/100;lb*=1+r.bench/100;F.push(lf);Bb.push(lb);});
        var all=F.concat(Bb),mx=Math.max.apply(null,all),mn=Math.min.apply(null,all),rgp=(mx-mn)||1,lhi=mx+rgp*.03,llo=mn-rgp*.03,N=RR.length,EH=86;
        var XC=F.map(function(v,i){return (v-Bb[i])*100;}), xmx=Math.max(0,Math.max.apply(null,XC)), xmn=Math.min(0,Math.min.apply(null,XC)), xr=(xmx-xmn)||1, y0=Hh+8, ye=function(v){return y0+4+(xmx-v)/xr*(EH-14);};
        var xs=function(i){return pad+i*(W-pad-10)/N;},ys=function(v){return Hh-24-((v-llo)/(lhi-llo))*(Hh-40);};
        var bg=C.band?RR.map(function(r,i){var c=C.band(r);return c?'<rect x="'+xs(i)+'" y="8" width="'+((W-pad-10)/N+.5)+'" height="'+(Hh-32)+'" fill="'+c[0]+'" opacity="'+c[1]+'"/>':'';}).join(''):'';
        var path=function(A){return A.map(function(v,i){return (i?'L':'M')+xs(i).toFixed(1)+' '+ys(v).toFixed(1);}).join('');};
        function pp0(x){var v=(x-1)*100;return (v>=0?'+':'')+v.toFixed(Math.abs(v)<10?1:0);}
        var rg=(mx-mn)*100, stp=[1,2,5,10,20,25,50,100,200,500].find(function(x){return rg/x<=6;})||1000, cand=[]; for(var t0=Math.ceil((mn-1)*100/stp)*stp;t0<=(mx-1)*100;t0+=stp)cand.push(1+t0/100);
        var yt=cand.map(function(v){var t=Math.round((v-1)*100);return '<line x1="'+pad+'" x2="'+(W-10)+'" y1="'+ys(v)+'" y2="'+ys(v)+'" stroke="'+(v===1?'var(--muted)':'var(--line-soft)')+'"/><text x="'+(pad-6)+'" y="'+(ys(v)+4)+'" text-anchor="end" font-size="12" fill="var(--muted)">'+(t>0?'+':'')+t+'%</text>';}).join('');
        var st_=N<=18?1:N<=40?3:12, xt=RR.map(function(r,i){var mm=+r.m.slice(5);var show=st_===12?mm===1:(mm-1)%st_===0;return show?'<text x="'+xs(i)+'" y="'+(Hh-6)+'" font-size="12" fill="var(--muted)">'+(st_===12?r.m.slice(0,4):r.m.slice(2).replace('-','.'))+'</text>':'';}).join('');
        var opt=function(sel){return R.map(function(r,i){return '<option value="'+i+'"'+(i===sel?' selected':'')+'>'+r.m+'</option>';}).join('');};
        var ctl='<div class="pctl" style="display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:0 0 8px;font-size:12px">'+PB.map(function(x){var on=CR.k===x[0];return '<button type="button" data-k="'+x[0]+'" data-n="'+x[1]+'" style="padding:3px 10px;border:1px solid var(--line);border-radius:6px;cursor:pointer;background:'+(on?'var(--panel-2)':'transparent')+';color:var(--ink);font-weight:'+(on?'700':'400')+'">'+x[0]+'</button>';}).join('')+
          '<span class="mu" style="margin-left:8px">직접</span><select id="spc-a" style="font-size:12px">'+opt(A0)+'</select><span class="mu">~</span><select id="spc-b" style="font-size:12px">'+opt(B0)+'</select>'+
          '<span class="mu" style="margin-left:auto">'+RR[0].m+' ~ '+RR[N-1].m+', '+N+'개월, 누적 차이 '+pp((lf-lb)*100)+'</span></div>';
        var xa='M'+xs(0).toFixed(1)+' '+ye(0).toFixed(1)+XC.map(function(v,i){return 'L'+xs(i).toFixed(1)+' '+ye(v).toFixed(1);}).join('')+'L'+xs(N).toFixed(1)+' '+ye(0).toFixed(1)+'Z';
        var ex='<line x1="'+pad+'" x2="'+(W-10)+'" y1="'+ye(0)+'" y2="'+ye(0)+'" stroke="var(--muted)" stroke-width=".6"/><path d="'+xa+'" fill="var(--muted)" opacity=".32"/><path d="'+XC.map(function(v,i){return (i?'L':'M')+xs(i).toFixed(1)+' '+ye(v).toFixed(1);}).join('')+'" fill="none" stroke="var(--ink-2)" stroke-width="1.2"/><text x="'+(pad+4)+'" y="'+(y0+12)+'" font-size="13" fill="var(--ink-2)">누적 초과</text><text x="'+(W-12)+'" y="'+(ye(XC[N])+(XC[N]>=0?-5:13))+'" text-anchor="end" font-size="13" font-weight="700" fill="var(--ink-2)">'+(XC[N]>=0?'+':'')+XC[N].toFixed(1)+'%p</text><text x="'+(pad-6)+'" y="'+(ye(xmx)+4)+'" text-anchor="end" font-size="12" fill="var(--muted)">'+(xmx>0?'+':'')+xmx.toFixed(0)+'%p</text><text x="'+(pad-6)+'" y="'+(ye(0)+4)+'" text-anchor="end" font-size="12" fill="var(--muted)">0</text>'+(xmn<0?'<text x="'+(pad-6)+'" y="'+(ye(xmn)+4)+'" text-anchor="end" font-size="12" fill="var(--muted)">'+xmn.toFixed(0)+'%p</text>':'');
        el('spc').innerHTML=ctl+'<svg viewBox="0 0 '+W+' '+(Hh+EH+8)+'" width="100%" role="img" aria-label="누적 성과">'+bg+yt+xt+'<path d="'+path(Bb)+'" fill="none" stroke="var(--muted)" stroke-width="1.6" stroke-dasharray="4 3"/><path d="'+path(F)+'" fill="none" stroke="var(--accent)" stroke-width="2.2"/><text x="'+(W-12)+'" y="'+(ys(lf)-6)+'" text-anchor="end" font-size="13" font-weight="700" fill="var(--accent)">전략 '+pp0(lf)+'%</text><text x="'+(W-12)+'" y="'+(ys(lb)+16)+'" text-anchor="end" font-size="13" fill="var(--muted)">'+esc(IX)+' '+pp0(lb)+'%</text>'+ex+'</svg>';
        [].forEach.call(el('spc').querySelectorAll('button[data-k]'),function(b){b.onclick=function(){var n=+b.dataset.n;CR.k=b.dataset.k;CR.b=R.length-1;CR.a=n?Math.max(0,R.length-n):0;drawCum();};});
        el('spc-a').onchange=function(){CR.a=Math.min(+this.value,CR.b);CR.k='';drawCum();};
        el('spc-b').onchange=function(){CR.b=Math.max(+this.value,CR.a);CR.k='';drawCum();};}
      drawCum();
      var Y={};R.forEach(function(r){(Y[r.m.slice(0,4)]=Y[r.m.slice(0,4)]||[]).push(r);});
      el('syr').innerHTML='<thead><tr><th>해</th><th class="r">전략</th><th class="r">'+esc(IX)+'</th><th class="r">초과</th><th class="r">월 승률</th></tr></thead><tbody>'+Object.keys(Y).sort().map(function(y){var a=Y[y],f=a.reduce(function(s,r){return s*(1+r.fund/100);},1)-1,b=a.reduce(function(s,r){return s*(1+r.bench/100);},1)-1;
        return '<tr><td>'+y+(a.length<12?' <span class="mu">('+a.length+'개월)</span>':'')+'</td><td class="r '+cls(f)+'">'+p1(f*100)+'</td><td class="r '+cls(b)+'">'+p1(b*100)+'</td><td class="r '+cls(f-b)+'">'+pp((f-b)*100)+'</td><td class="r">'+wr(a)+'</td></tr>';}).join('')+'</tbody>';
      (function(){var MM=['1월','2월','3월','4월','5월','6월','7월','8월','9월','10월','11월','12월'], cell=function(v,b){return v==null?'<td></td>':'<td class="r '+cls(v)+'">'+(b?'<b>':'')+(v>0?'+':'')+v.toFixed(2)+(b?'</b>':'')+'</td>';}, col=MM.map(function(){return [];});
        var yk=Object.keys(Y).sort(), cp=function(a,k){return a.reduce(function(s,r){return s*(1+r[k]/100);},1)-1;}, xv=yk.map(function(y){return (cp(Y[y],'fund')-cp(Y[y],'bench'))*100;});
        var body=yk.map(function(y,j){var byM={}; Y[y].forEach(function(r){var e=r.fund-r.bench; byM[+r.m.slice(5)]=e; col[+r.m.slice(5)-1].push(e);});
          return '<tr><td>'+y+'</td>'+MM.map(function(_,i){return cell(byM[i+1]);}).join('')+cell(xv[j],1)+'</tr>';}).join('');
        var av='<tr><td><b>평균</b></td>'+col.map(function(c){return cell(c.length?c.reduce(function(s,v){return s+v;},0)/c.length:null,1);}).join('')+'<td></td></tr>';
        el('sx-sub').textContent=R[0].m+' ~ '+R[R.length-1].m+' · %p';
        el('smx').innerHTML='<thead><tr><th>연도</th>'+MM.map(function(m){return '<th class="r">'+m+'</th>';}).join('')+'<th class="r">연간</th></tr></thead><tbody>'+body+av+'</tbody>';
        var W=1400,H=190,pd=40,mx=Math.max.apply(null,xv.concat([0])),mn=Math.min.apply(null,xv.concat([0])),rg=(mx-mn)||1,bw=(W-pd-10)/yk.length, yy=function(v){return 14+(mx-v)/rg*(H-40);};
        el('sxbar').innerHTML='<div class="mu" style="font-size:12px;margin:0 0 4px">해마다 '+esc(IX)+' 대비 초과(%p, 연간 칸과 같음)</div><svg viewBox="0 0 '+W+' '+H+'" width="100%" role="img" aria-label="해마다 초과"><line x1="'+pd+'" x2="'+(W-10)+'" y1="'+yy(0)+'" y2="'+yy(0)+'" stroke="var(--muted)"/>'+
          yk.map(function(y,i){var v=xv[i],x=pd+i*bw+bw*.18,w=bw*.64,t0=yy(Math.max(v,0)),h=Math.abs(yy(v)-yy(0));return '<rect x="'+x+'" y="'+t0+'" width="'+w+'" height="'+Math.max(h,1)+'" fill="var(--'+(v>=0?'deploy':'hot')+')" opacity=".8"/><text x="'+(x+w/2)+'" y="'+(v>=0?t0-4:t0+h+11)+'" text-anchor="middle" font-size="14" fill="var(--ink-2)">'+(v>0?'+':'')+v.toFixed(1)+'</text><text x="'+(x+w/2)+'" y="'+(H-4)+'" text-anchor="middle" font-size="14" fill="var(--muted)">'+y+(Y[y].length<12?'*':'')+'</text>';}).join('')+'</svg><div class="mu" style="font-size:11px">* 열두 달이 안 되는 해</div>';})();
      el('sepi').innerHTML=epiHTML(R,IX);
      function rgrow(lab,a,sub){if(!a.length)return '';var f=a.reduce(function(s,r){return s+r.fund;},0)/a.length,b=a.reduce(function(s,r){return s+r.bench;},0)/a.length,
        w=a.filter(function(r){return Math.abs(r.fund-r.bench)>1e-9;}),wn=w.length?(w.filter(function(r){return r.fund>r.bench;}).length/w.length*100).toFixed(0)+'%':'—';
        return '<tr'+(sub?' class="mu"':'')+'><td>'+(sub?'&nbsp;&nbsp;└ ':'<b>')+lab+(sub?'':'</b>')+'</td><td class="r">'+a.length+'</td><td class="r '+cls(f)+'">'+p1(f)+'</td><td class="r '+cls(b)+'">'+p1(b)+'</td><td class="r '+cls(f-b)+'">'+pp(f-b)+'</td><td class="r">'+wn+'</td></tr>';}
      var G=C.grp||{t:'지수 방향',keys:[]}, ups=function(a){return a.filter(function(r){return r.bench>0;});}, dns=function(a){return a.filter(function(r){return r.bench<=0;});};
      el('sg-h').textContent=C.grp?G.t+'마다':'지수 방향별';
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
