# -*- coding: utf-8 -*-
"""추적 전략 페이지 공통 분류 틀.
2026-12-03 사용자 요청: KB자산운용 펀드 상품 페이지(kbam.co.kr/fund/products/...) 구성과 순서를 따른다. 내용은 그대로.
  머리      - 제목, 태그 칩, 핵심 수치 타일(기존 kpi), 지수 탭
  고정 탭줄 - 전략 이름 + 전략, 투자포인트, 수익률, 자산구성현황 (지금 보는 묶음 강조)
  투자포인트   - 전략 요약(lede), 이번 판단(hd), 신호
  수익률       - 이번 달 성과(일간, 체결일 이후), 최근 10년, 기간별, 누적, 해마다, 월별 기록
  자산구성현황 - 업종별 투자 비중(보유 표에서 계산), 보유 종목(바구니, 선별 종목, 비중과 매매, 지수 대비 비중)
  전략         - 전략 설명서(맨 위)(규칙, 근거 논문, 약점)
각 항목의 h2 글자로 묶음을 정하므로 생성기(tilt_pages, rrot_page, sgc/sbc)는 손대지 않는다.
<head> 의 LAYOUT:BEGIN ~ LAYOUT:END 주석 사이에 넣는다(pdf_kit 과 같은 이유). pdf_kit.py 가 끝에 부른다. 멱등.
"""
import io, os, re, sys
try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = ["sgc.html", "sbc.html", "dtck.html", "rd.html", "rrot.html", "inrev.html"]
B, E = "<!-- LAYOUT:BEGIN -->", "<!-- LAYOUT:END -->"

BLOCK = r"""<style>
  .tagrow{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0 4px}
  .tagrow span{padding:3px 9px;border-radius:6px;background:var(--panel-2,rgba(128,128,128,.12));font-size:.76rem;color:var(--ink-2,inherit)}
  .tagrow span.hot{background:var(--accent);color:#fff}
  .tabbar{position:sticky;z-index:20;display:flex;align-items:center;gap:6px;margin:18px 0;padding:7px 10px;border:1px solid var(--line);
    border-radius:14px;background:var(--panel);box-shadow:0 2px 10px rgba(0,0,0,.06);overflow-x:auto}
  .tabbar .nm{font-weight:800;font-size:.9rem;margin-right:auto;padding:0 8px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:40%}
  .tabbar a{padding:6px 14px;border-radius:999px;font-size:.84rem;color:var(--muted);text-decoration:none;white-space:nowrap}
  .tabbar a:hover{color:inherit}
  .tabbar a.on{background:var(--panel-2,rgba(128,128,128,.14));color:inherit;font-weight:700}
  .cat{margin:0 0 20px;padding:22px 24px;border:1px solid var(--line);border-radius:16px;background:var(--panel);scroll-margin-top:120px}
  .cat > h2.cath{margin:0 0 16px!important;padding:0!important;border:0!important;font-size:1.35rem!important;font-weight:800}
  .cat > section, .cat > details, .cat > div, .cat > p{margin:0 0 22px}
  .cat > :last-child{margin-bottom:0}
  .cat section > h2, .cat .sh2{font-size:1.02rem!important}
  .cat > p.lede{margin-top:0!important}
  .secbars{display:grid;grid-template-columns:minmax(110px,max-content) 1fr 52px;gap:6px 10px;align-items:center;font-size:.82rem}
  .secbars.bm{grid-template-columns:minmax(110px,max-content) 1fr 56px 56px 64px}
  .secbars > b{font-size:.74rem;color:var(--muted);font-weight:600}
  .secbars .bars{display:flex;flex-direction:column;gap:3px}
  .secbars i{display:block;height:9px;border-radius:5px;background:var(--accent);opacity:.9}
  .secbars i.b{background:var(--muted);opacity:.45}
  .secw .lg{float:right;font-weight:400;font-size:.76rem;color:var(--muted)}
  .secw .sw{display:inline-block;width:10px;height:10px;border-radius:3px;margin:0 4px 0 10px;vertical-align:-1px;background:var(--accent)}
  .secw .sw.b{background:var(--muted);opacity:.45}
  .secbars .r{text-align:right}
  @media(min-width:1100px){
    .cat.grid{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);column-gap:22px}
    .cat.grid > *{grid-column:1/-1}
    .cat.grid > .half{grid-column:auto}
    .cat.grid > .half.solo{grid-column:1/-1}
  }
  @media(max-width:640px){ .cat{padding:16px 14px} .tabbar .nm{display:none} }
  @media print{
    .tabbar{display:none!important}
    .cat{margin:0 0 12px;padding:12px 14px;border-radius:8px;box-shadow:none}
    .cat > h2.cath{break-after:avoid;page-break-after:avoid;margin-bottom:8px!important}
    .cat.grid{display:block}
  }
</style>
<script>
(function(){
  var CATS=[{k:'info',t:'전략'},{k:'point',t:'투자포인트'},{k:'ret',t:'수익률'},{k:'hold',t:'자산구성현황'}];
  var TAGS={   // 바뀌지 않는 성격만(수치는 타일에)
    'rrot.html':['국면 전환','실질금리 신호','가치/성장 30종목','시가총액 가중','월간 리밸런싱'],
    'sgc.html':['성장 전환','실질금리/추세 신호','40종목','월간 리밸런싱'],
    'sbc.html':['지수 기울임','주식 보상','월간 리밸런싱'],
    'inrev.html':['산업 고르기','이익 전망 리비전','상위 10개 산업그룹','산업 동일 10%','그룹당 3종목','월간 리밸런싱'],
    'dtck.html':['지수 기울임','잔고 일수','무형자산 헤지','섹터 중립','월간 리밸런싱'],
    'rd.html':['지수 기울임','R&D 자본','섹터 중립','월간 리밸런싱']};
  function h2t(el){var h=el.querySelector('h2,h3,summary');return h?h.textContent.replace(/\s+/g,''):'';}
  function cat(el){
    if(el.dataset&&el.dataset.cat) return el.dataset.cat;   // 2026-12-07 std_layout 구역이 직접 묶음 지정
    if(el.matches('.gd,.gu')) return 'info';
    if(el.matches('details.fold')) return 'hold';
    if(el.matches('p.lede')||el.id==='hd') return 'point';
    var x=h2t(el);
    if(/전략설명서/.test(x)) return 'info';
    if(/신호/.test(x)) return 'point';
    if(/월별기록|일간|체결일이후|10년|이후성과|기간별|누적|해마다|월별초과|국면마다|급등급락/.test(x)) return 'ret';
    if(/바구니|선별종목|비중/.test(x)) return 'hold';
    return null;
  }
  function rank(el){var x=h2t(el);
    if(el.matches('p.lede')) return 0; if(el.id==='hd') return 1;
    var o=[/일간|체결일이후/,/10년|이후성과/,/기간별/,/누적/,/해마다/,/월별초과/,/국면마다/,/급등급락/,/월별기록/,/신호재료/];   // 2026-12-08 rrot: 신호 | 누적 성과 나란히, 그 아래 신호 재료 월말 수준
    for(var i=0;i<o.length;i++) if(o[i].test(x)) return 10+i; return 5;}
  function sectors(box){   // 보유 표에서 업종별 비중(섹터 열과 비중 열이 있는 표)
    var acc={}, tot=0, mb=document.getElementById('morebtn'), be=box.querySelector('[data-bm],[data-bmix]'), neu=be&&be.getAttribute('data-neutral')==='1';
    var bm=null; try{bm=be&&be.getAttribute('data-bm')?JSON.parse(be.getAttribute('data-bm')):null;}catch(e){bm=null;}
    if(!bm&&be&&be.getAttribute('data-bmix')){var ix=be.getAttribute('data-bmix');   // 지수 업종 비중 = rrot.json idx_sec(월말 구성 파일)
      if(IDXSEC===null){IDXSEC='wait';fetch('data/rrot.json',{cache:'no-cache'}).then(function(r){return r.json();}).then(function(j){IDXSEC=j;REDO.forEach(function(f){f();});}).catch(function(){IDXSEC={};});}
      bm=(IDXSEC&&IDXSEC!=='wait'&&IDXSEC[ix])?IDXSEC[ix].idx_sec:null; if(!bm) return null;}
    if(neu&&bm){Object.keys(bm).forEach(function(x){acc[x]=bm[x];tot+=bm[x];});}
    else if(be&&be.getAttribute('data-sw')){try{var sw=JSON.parse(be.getAttribute('data-sw'));Object.keys(sw).forEach(function(x){var y=KO[x]||x;acc[y]=(acc[y]||0)+sw[x];tot+=sw[x];});}catch(e){}}
    else{
    if(mb&&!mb.hidden&&box.contains(mb)) return null;   // 표가 일부만 보이면(상위 N) 업종 합이 틀리므로 안 그림
    [].forEach.call(box.querySelectorAll('table'),function(tb){
      var hs=[].map.call(tb.querySelectorAll('thead th'),function(h){return h.textContent.replace(/\s+/g,'');});
      var si=hs.indexOf('섹터'), wi=-1; ['실행비중','바구니비중','비중'].some(function(k){wi=hs.indexOf(k);return wi>=0;});
      if(si<0||wi<0) return;
      var wr=tb.closest('.tblwrap'), par=wr&&wr.parentNode;
      if(par&&par.querySelector('.tblwrap.act')&&!wr.classList.contains('act')) return;   // rrot: 보유 중인 바구니만
      [].forEach.call(tb.querySelectorAll('tbody tr'),function(tr){
        if(tr.classList.contains('skip')) return; var c=tr.cells; if(!c[si]||!c[wi]) return;
        var sec=c[si].textContent.trim(), v=parseFloat(c[wi].textContent.replace(/[^\d.\-]/g,''));
        if(!sec||sec==='—'||isNaN(v)||/^합계/.test(c[0].textContent.trim())) return; acc[sec]=(acc[sec]||0)+v; tot+=v;});
    });
    }
    if(Object.keys(acc).length<2||!tot) return null;
    var bn=be?be.getAttribute('data-bmnm')||'지수':''; bm=bm||{};
    var hasB=Object.keys(bm).length>0, ks={}; Object.keys(acc).concat(Object.keys(bm)).forEach(function(x){ks[x]=1;});
    var k=Object.keys(ks), S=function(x){return (acc[x]||0)/tot*100;}, Bw=function(x){return (bm[x]||0)*100;};
    k.sort(function(a,b){return hasB?(Bw(b)-Bw(a))||(S(b)-S(a)):S(b)-S(a);});
    var mx=Math.max.apply(null,k.map(function(x){return Math.max(S(x),Bw(x));}));
    var d=document.createElement('section'); d.className='secw';
    var lg=hasB?'<span class="lg"><i class="sw s"></i>전략 <i class="sw b"></i>'+bn.replace(/&amp;/g,'&').replace(/&/g,'&amp;').replace(/</g,'&lt;')+'</span>':'';
    d.innerHTML='<h2 class="sh2" style="margin:0 0 10px">업종별 투자 비중'+(hasB?' — '+bn.replace(/&amp;/g,'&').replace(/&/g,'&amp;').replace(/</g,'&lt;')+' 대비':'')+' <span class="mu" style="font-weight:400;font-size:.8rem">'+(neu?'섹터 중립 규칙이라 업종 비중은 지수와 같음(차이는 업종 안 종목에서)':(be&&be.getAttribute('data-sw')?'보유 전 종목 기준':'아래 보유 표 기준'))+'</span>'+lg+'</h2>'+
      '<div class="secbars'+(hasB?' bm':'')+'">'+(hasB?'<b></b><b></b><b class="r">전략</b><b class="r">'+bn.replace(/&amp;/g,'&').replace(/&/g,'&amp;').replace(/</g,'&lt;')+'</b><b class="r">차이</b>':'')+
      k.map(function(x){var a=S(x),b=Bw(x),df=a-b;
        return '<span>'+x.replace(/&/g,'&amp;').replace(/</g,'&lt;')+'</span><span class="bars"><i style="width:'+(a/mx*100).toFixed(1)+'%"></i>'+(hasB?'<i class="b" style="width:'+(b/mx*100).toFixed(1)+'%"></i>':'')+'</span>'+
          (hasB?'<span class="r">'+a.toFixed(1)+'%</span><span class="r mu">'+b.toFixed(1)+'%</span><span class="r '+(df>0.05?'up':df<-0.05?'dn':'mu')+'"><b>'+(df>=0.05?'+':'')+(Math.abs(df)<0.05?0:df).toFixed(1)+'%p</b></span>':'<span class="r">'+a.toFixed(1)+'%</span>');}).join('')+'</div>';
    return d;
  }
  var IDXSEC=null, REDO=[];
  var KO={'IT':'Information Technology','금융':'Financials','헬스케어':'Health Care','경기소비재':'Consumer Discretionary','산업재':'Industrials','커뮤니케이션':'Communication Services','필수소비재':'Consumer Staples','에너지':'Energy','소재':'Materials','부동산':'Real Estate','유틸리티':'Utilities'};   // sbc_track_spx 는 한글 섹터
  function ready(f){ if(document.readyState!=='loading') f(); else document.addEventListener('DOMContentLoaded',f); }
  ready(function(){
    var main=document.getElementById('main'); if(!main||main.querySelector('.cat')) return;
    var fn=(location.pathname.split('/').pop()||'').toLowerCase(), h1=main.querySelector('h1');
    if(TAGS[fn]&&h1){var tg=document.createElement('div');tg.className='tagrow';
      tg.innerHTML='<span class="hot">추적 중</span>'+TAGS[fn].map(function(x){return '<span>'+x.replace('&','&amp;')+'</span>';}).join('');
      h1.parentNode.insertBefore(tg,h1.nextSibling);}
    var box={}, foot=main.querySelector(':scope > footer');
    [].slice.call(main.children).forEach(function(el){
      if(!/^(SECTION|DETAILS|DIV|P)$/.test(el.tagName)) return;
      var c=cat(el); if(!c) return; (box[c]=box[c]||[]).push(el);});
    if(!Object.keys(box).length) return;
    Object.keys(box).forEach(function(k){box[k].sort(function(a,b){return rank(a)-rank(b);});});
    var bar=document.createElement('nav'); bar.className='tabbar'; bar.setAttribute('aria-label','항목 바로가기');
    bar.innerHTML='<span class="nm"></span>'; bar.firstChild.textContent=h1?h1.textContent.trim():'';
    var frag=document.createDocumentFragment(), cats=[];
    CATS.forEach(function(C){
      var L=box[C.k]; if(!L||!L.length) return;
      var w=document.createElement('div'); w.className='cat'+(L.some(function(e){return e.classList.contains('half');})?' grid':''); w.id='cat-'+C.k;
      w.innerHTML='<h2 class="cath">'+C.t+'</h2>';
      L.forEach(function(e){ w.appendChild(e); });
      var hs=L.filter(function(e){return e.classList.contains('half');}); if(hs.length%2) hs[hs.length-1].classList.add('solo');
      frag.appendChild(w); cats.push(w);
      var a=document.createElement('a'); a.href='#cat-'+C.k; a.textContent=C.t; a.setAttribute('data-c',C.k); bar.appendChild(a);
    });
    main.insertBefore(frag, foot||null);
    var kpi=document.getElementById('kpi'); main.insertBefore(bar, kpi&&kpi.parentNode===main?kpi.nextSibling:cats[0]);
    var tn=document.querySelector('.topnav'), tp=tn?getComputedStyle(tn).position:''; bar.style.top=((tp==='sticky'||tp==='fixed')?tn.offsetHeight+6:6)+'px';
    // 업종별 비중: 보유 표는 데이터를 받은 뒤 그려지므로 표가 바뀔 때마다 다시 계산
    var hb=document.getElementById('cat-hold');
    if(hb){var tm=null; var redo=function(){var o=hb.querySelector('section.secw');var d=sectors(hb);if(o)o.remove();if(d)hb.insertBefore(d,hb.children[1]||null);};
      new MutationObserver(function(m){if(m.some(function(r){return !(r.target.closest&&r.target.closest('.secw'))&&![].some.call(r.addedNodes,function(n){return n.className==='secw';})&&![].some.call(r.removedNodes,function(n){return n.className==='secw';});})){clearTimeout(tm);tm=setTimeout(redo,30);}}).observe(hb,{childList:true,subtree:true});
      REDO.push(redo); redo();}
    // 지금 보는 묶음 강조
    var A=[].slice.call(bar.querySelectorAll('a'));
    function mark(){var y=bar.getBoundingClientRect().bottom+20, on=cats[0];cats.forEach(function(c){if(c.getBoundingClientRect().top<=y)on=c;});
      A.forEach(function(a){a.classList.toggle('on','cat-'+a.getAttribute('data-c')===on.id);});}
    window.addEventListener('scroll',mark,{passive:true}); mark();
    window.dispatchEvent(new Event('resize'));
  });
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
        i = s.index("</head>"); n = s[:i] + blk + "\n" + s[i:]
    if n != s: io.open(p, "w", encoding="utf-8", newline="\n").write(n)
    return n != s


if __name__ == "__main__":
    ch = [f for f in FILES if apply(f)]
    print("분류 틀: %d곳 갱신%s" % (len(ch), (" (" + ", ".join(ch) + ")") if ch else ""))
