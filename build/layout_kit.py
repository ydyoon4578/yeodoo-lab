# -*- coding: utf-8 -*-
"""추적 전략 페이지 공통 분류 틀(2026-12-03 사용자 요청: 한눈에 들어오게 분류를 딱딱).

본문 항목을 다섯 묶음으로 다시 줄 세운다. 순서와 이름은 다섯 페이지 모두 같다.
  1 이번 달   — 신호, 이번 달 성과(일간 누적 · 체결일 이후)
  2 보유 종목 — 바구니, 선별 종목 비중, 비중과 매매, 지수 대비 비중
  3 10년 성과 — 최근 10년 성과, 기간별, 누적, 해마다
  4 월별 기록
  5 규칙      — 전략 설명서
맨 위에 묶음 바로가기 칩을 둔다. 각 항목의 h2 글자로 묶음을 정하므로 생성기(tilt_pages · rrot_page · sgc/sbc)는 손대지 않는다.
<head> 의 <!-- LAYOUT:BEGIN --> ~ <!-- LAYOUT:END --> 에 넣는다(pdf_kit 과 같은 이유). pdf_kit.py 가 끝에 부른다. 멱등.
"""
import io, os, re, sys
try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = ["sgc.html", "sbc.html", "dtck.html", "rd.html", "rrot.html"]
B, E = "<!-- LAYOUT:BEGIN -->", "<!-- LAYOUT:END -->"

BLOCK = r"""<style>
  .catnav{display:flex;flex-wrap:wrap;gap:6px;margin:4px 0 18px}
  .catnav a{display:inline-flex;align-items:center;gap:6px;padding:5px 12px;border:1px solid var(--line);border-radius:999px;
    font-size:.82rem;color:inherit;text-decoration:none;background:var(--panel)}
  .catnav a:hover{border-color:var(--accent)}
  .catnav b{display:inline-grid;place-items:center;width:18px;height:18px;border-radius:50%;background:var(--accent);color:#fff;font-size:.7rem}
  .cat{margin:0 0 30px;scroll-margin-top:70px}
  .cathd{display:flex;align-items:baseline;gap:10px;margin:0 0 14px;padding:0 0 8px;border-bottom:2px solid var(--accent)}
  .cathd .no{display:inline-grid;place-items:center;width:26px;height:26px;border-radius:7px;background:var(--accent);color:#fff;font-weight:800;font-size:.9rem;align-self:center}
  .cathd h2{margin:0!important;font-size:1.15rem!important;border:0!important;padding:0!important}
  .cathd .ds{color:var(--muted);font-size:.82rem}
  .cat > section, .cat > details, .cat > div{margin-bottom:18px}
  .cat > :last-child{margin-bottom:0}
  @media(min-width:1100px){
    .cat.grid{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);column-gap:22px}
    .cat.grid > *{grid-column:1/-1}
    .cat.grid > .half{grid-column:auto}
    .cat.grid > .half.solo{grid-column:1/-1}
  }
  @media print{
    .catnav{display:none!important}
    .cat{margin:0 0 14px}
    .cathd{break-after:avoid;page-break-after:avoid;margin-bottom:8px}
    .cat.grid{display:block}
  }
</style>
<script>
(function(){
  var CATS=[
    {k:'now', t:'이번 달', d:'지금 국면 · 신호와 이번 달 성과'},
    {k:'hold',t:'보유 종목', d:'지금 들고 있는 종목과 비중'},
    {k:'perf',t:'10년 성과', d:'백테스트 · 기간별 · 해마다'},
    {k:'rec', t:'월별 기록', d:'달마다 판단 · 성과'},
    {k:'rule',t:'규칙', d:'전략 설명서 · 근거 논문'}];
  function cat(el){
    if(el.matches('.gd,.gu')) return 'rule';
    if(el.matches('details.fold')) return 'hold';
    var h=el.querySelector('h2,h3,summary'), x=h?h.textContent.replace(/\s+/g,''):'';
    if(/전략설명서/.test(x)) return 'rule';
    if(/월별기록/.test(x)) return 'rec';
    if(/일간|체결일이후|신호/.test(x)) return 'now';
    if(/바구니|선별종목|비중과매매|지수대비비중|비중/.test(x)) return 'hold';
    if(/10년|기간별|누적|해마다/.test(x)) return 'perf';
    return null;
  }
  function ready(f){ if(document.readyState!=='loading') f(); else document.addEventListener('DOMContentLoaded',f); }
  ready(function(){
    var main=document.getElementById('main'); if(!main||main.querySelector('.cat')) return;
    var kids=[].slice.call(main.children), box={}, foot=main.querySelector(':scope > footer'), anchor=null;
    kids.forEach(function(el){
      if(!/^(SECTION|DETAILS|DIV)$/.test(el.tagName)) return;
      var c=cat(el); if(!c) return;
      if(!anchor) anchor=el;
      (box[c]=box[c]||[]).push(el);
    });
    if(!anchor) return;
    // 이번 달: 신호 먼저
    if(box.now) box.now.sort(function(a,b){ var f=function(e){return /신호/.test((e.querySelector('h2')||{}).textContent||'')?0:1;}; return f(a)-f(b); });
    var nav=document.createElement('nav'); nav.className='catnav'; nav.setAttribute('aria-label','묶음 바로가기');
    var n=0, frag=document.createDocumentFragment();
    CATS.forEach(function(C){
      var L=box[C.k]; if(!L||!L.length) return; n++;
      var w=document.createElement('div'); w.className='cat'+(L.some(function(e){return e.classList.contains('half');})?' grid':''); w.id='cat-'+C.k;
      w.innerHTML='<div class="cathd"><span class="no">'+n+'</span><h2>'+C.t+'</h2><span class="ds">'+C.d+'</span></div>';
      L.forEach(function(e){ w.appendChild(e); });
      var hs=L.filter(function(e){return e.classList.contains('half');}); if(hs.length%2) hs[hs.length-1].classList.add('solo');   // 짝 없는 반쪽은 넓게
      frag.appendChild(w);
      var a=document.createElement('a'); a.href='#cat-'+C.k; a.innerHTML='<b>'+n+'</b>'+C.t; nav.appendChild(a);
    });
    // 묶음은 바닥글 앞에 넣는다(인라인 스타일 블록은 제자리)
    main.insertBefore(frag, foot||null);
    var kpi=document.getElementById('kpi'); var at=kpi&&kpi.parentNode===main?kpi.nextSibling:main.querySelector('.cat');
    main.insertBefore(nav, at);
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
