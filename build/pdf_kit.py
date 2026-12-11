# -*- coding: utf-8 -*-
"""추적 전략 페이지에 'PDF 로 저장' 버튼 + 인쇄용 CSS 를 넣는다(<head> 의 <!-- PDF:BEGIN --> ~ <!-- PDF:END -->).

<head> 에 두는 이유: tilt_pages.py 는 <main> ~ </body> 를, rrot_page.py 는 <main> 이하를 갈아 끼우므로
본문에 넣으면 다음 재생성 때 사라진다. 머리는 sgc.html / sbc.html 에서 그대로 복사되어 살아남는다.
strategy_guide.py 와 rrot_page.py 가 끝에 이 스크립트를 부른다. 멱등.

버튼을 누르면: 접힌 설명서를 다 펴고, 라이트 테마로 바꾸고, 파일 이름을 '여두_전략명_탭_날짜' 로 정한 뒤 인쇄 창을 연다
(인쇄 창에서 대상 = 'PDF 로 저장'). 끝나면 원래대로 되돌린다.
"""
import io, os, re, sys
try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = ["sgc.html", "sbc.html", "dtck.html", "rd.html", "rrot.html", "inrev.html"]
B, E = "<!-- PDF:BEGIN -->", "<!-- PDF:END -->"

BLOCK = r"""<style>
  .pdfbtn{display:inline-flex;justify-self:start;width:max-content;align-items:center;gap:6px;margin:0 0 10px;padding:6px 12px;border:1px solid var(--line,#ccd);
    border-radius:8px;background:transparent;color:inherit;font:inherit;font-size:.85rem;cursor:pointer}
  .pdfbtn:hover{border-color:currentColor}
  @media print{
    @page{size:A4 portrait;margin:8mm 8mm}
    @page rrland{size:A4 landscape;margin:8mm 8mm}   /* 2026-12-04 사용자: rrot 는 가로로 뽑음 */
    /* 2026-12-04 사용자: rrot 는 A4 가로 5쪽 = 1 전략 설명 / 2 투자포인트(신호 | 누적 차트) / 3 이번 달 일간(차트 | 종목) / 4 10년 성과(표 + 기간, 해마다, 국면) / 5 자산구성(업종 + 두 바구니 나란히) */
    /* 2026-12-07 사용자: sgc sbc dtck rd 도 rrot 처럼 A4 가로 */
    html.pzstd body{page:rrland;zoom:.78}
    html.pzstd #cat-point, html.pzstd #cat-ret, html.pzstd #cat-hold{break-before:page;page-break-before:always}
    html.pzstd #cat-info{zoom:.62}
    html.pzstd:has(#utab [data-id="ndx_dtck"]) #cat-info{zoom:.57}   /* 잔고 일수: 설명서가 길어 1쪽에 맞춤 */
    html.pzstd #cat-ret{zoom:.86}
    html.pzstd #spc .pctl{display:none!important}
    html.pzstd #cat-ret{display:grid!important;grid-template-columns:1fr 1fr;gap:0 16px;align-items:start}
    html.pzstd #cat-ret > *{grid-column:1 / -1}
    html.pzstd #cat-ret > #std-per{grid-column:1}
    html.pzstd #cat-ret > #std-yr{grid-column:2}
    html.pzstd #spc svg{max-height:300px}
    html.pzstd #cat-ret > #std-rg{grid-column:1 / -1;order:1}
    html.pzstd #cat-ret > #std-mx{grid-column:1 / -1;order:2;break-before:page;page-break-before:always}
    html.pzstd #cat-ret > #std-mx ~ *:not(#std-rg):not(#std-epi){order:4}
    html.pzstd #cat-ret > #std-epi{grid-column:1 / -1;order:3;break-before:page;page-break-before:always}
    html.pzstd #sxbar svg, html.pz57 #xbar svg{max-height:170px}
    html.pzstd .epiw, html.pz57 .epiw{grid-template-columns:1fr!important;gap:6px}
    html.pzstd .episvg, html.pz57 .episvg{max-height:96px}
    html.pzstd .epiw .gt td, html.pzstd .epiw .gt th, html.pz57 .epiw .gt td, html.pz57 .epiw .gt th{padding-top:5px!important;padding-bottom:5px!important;font-size:14px!important}
    html.pzstd .epiw .lblnote, html.pz57 .epiw .lblnote{font-size:14px!important}
    html.pzstd .epih, html.pz57 .epih{font-size:17px!important}
    html.pzstd #cat-ret > #std-rg{zoom:.9}
    html.pzlong #cat-info{zoom:.52}
    html.pzlong #cat-hold{zoom:.94}
    html.pzlong #cat-ret > #std-rg{zoom:.6}
    html.pzstd #cat-ret > #std-rg{margin-bottom:0!important;padding-bottom:0!important}
    html.pzstd #cat-ret > #std-rg ~ *{margin-top:0!important}
    html.pzlong #cat-ret > #std-bt, html.pzlong #cat-ret > #std-per, html.pzlong #cat-ret > #std-yr{zoom:.92}
    html.pzstd #sxbar svg, html.pz57 #xbar svg{max-height:200px!important}
    html.pzstd #smx td, html.pzstd #smx th{padding-top:7px!important;padding-bottom:7px!important;font-size:14px!important}
    html.pzstd section:has(#c-h):has(> .tally:not([hidden])){display:grid!important;grid-template-columns:1fr 1fr;gap:0 16px;align-items:start}
    html.pzstd section:has(#c-h) > :not(.tally):not(.chartbox){grid-column:1 / -1}
    html.pzstd section:has(#c-h) > .tally{grid-column:1;grid-row:3;grid-template-columns:1fr 1fr!important}
    html.pzstd section:has(#c-h) > .chartbox{grid-column:2;grid-row:3}
    html.pzstd #chart svg{max-height:190px}
    html.pzstd section:has(#r-h){display:none!important}
    html.pzstd .gt td, html.pzstd .gt th{padding-top:1.5px!important;padding-bottom:1.5px!important;line-height:1.25!important}
    html.pz57 body{page:rrland;zoom:.70}   /* 2026-12-11 바구니 표 넘침 고친 뒤 전체 축소가 풀려 .78 → .70 */
    html.pz57 #cat-point, html.pz57 #cat-ret, html.pz57 #cat-hold{break-before:page;page-break-before:always}   /* 2026-12-08 사용자 «1페이지 빈칸 너무 많아»: 성과 표 앞 쪽나눔 뺌 → 1쪽 = 핵심 지표 + 성과 표 + 흐름 그림 + 근거 논문 */
    html.pz57 #kpi.ks .kv{font-size:22px} html.pz57 #kcap{margin-bottom:6px}
    html.pz57 #kpi.ks{grid-template-columns:1.1fr repeat(5,1fr)!important} html.pz57 #kpi.ks .kc{padding:8px 14px 9px}
    html.pz57 #cat-info .ptree svg{max-height:235px!important}   /* 1쪽 안에 흐름 그림 + 근거 논문 */
    html.pz57 #cat-info .gb > table:nth-of-type(2){zoom:1!important}
    html.pz57 #cat-info .gb > table:nth-of-type(2) td{padding-top:3px!important;padding-bottom:3px!important}
    html.pz57 #cat-info{zoom:1.0}   /* 2026-12-07 사용자 «첫페이지 글자 너무 작음, 2배는 키워야»: 한 쪽에 맞추던 .53 → 1, 설명서가 2~3쪽으로 넘어감 */
    html.pz57 .ptree svg{max-height:310px;width:auto}   /* 흐름 그림 글자 5pt → 키움 */
    /* 2026-12-07 «이게 제일 깔끔해?»: 1쪽 = 핵심 숫자 + 흐름 그림 + 근거 논문, 2쪽 = 규칙 전체(규칙이 두 쪽에 걸쳐 2쪽이 거의 비던 것 없앰) */
    html.pz57 #cat-info .gb{display:flex!important;flex-direction:column}
    html.pz57 #cat-info .gb > .ptree{order:1}
    html.pz57 #cat-info .gb > h3:nth-of-type(2){order:2}
    html.pz57 #cat-info .gb > table:nth-of-type(2){order:3;zoom:1.2}
    html.pz57 #cat-info .gb > h3:nth-of-type(1){order:4;break-before:page;page-break-before:always}
    html.pz57 #cat-info .gb > table:nth-of-type(1){order:5;zoom:1.12} html.pz57 #cat-info, html.pz57 #cat-info .gd, html.pz57 #cat-info .gb{padding-bottom:0!important;margin-bottom:0!important}   /* 규칙 쪽을 꽉 채워 글자 키움 */
    html.pz57 #cat-info tr, html.pz57 #cat-hold tr, html.pz57 #dsec tr{break-inside:avoid}
    /* 2026-12-04 사용자: 2~4쪽 빈 곳 줄이기 — 2쪽은 누적 차트(가로로 넓음)를 위, 신호 표를 아래로 */
    html.pz57 section:has(#b-h){zoom:1.0;break-before:page;page-break-before:always}   /* 2026-12-11 «5페이지 공백»: 10년 표 + 기간별|해마다 + 국면 한 쪽 */
    html.pz57 section:has(#q-h), html.pz57 section:has(#y-h){zoom:1.05}
    html.pz57 #cat-ret > section:has(#q-h), html.pz57 #cat-ret > section:has(#y-h){break-before:auto;page-break-before:auto}   /* 2026-12-08 나스닥 100 은 종목 표가 짧아 기간별 머리가 종목 쪽 끝에 걸치던 것 */
    html.pz57 #cat-point{display:grid!important;grid-template-columns:1.5fr 1fr;grid-auto-flow:row dense;gap:0 16px;align-items:start}   /* 2026-12-08 월말 금리 차트 추가 뒤 한 쪽: 왼쪽 = 누적 차트 + 신호 표, 오른쪽 = 금리 차트 둘 */
    html.pz57 #cat-point > *{grid-column:1 / -1}
    html.pz57 #cat-point > section:has(#p-h){order:1;grid-column:1}
    html.pz57 #cat-point > section:has(#lv-h){order:1;grid-column:2;grid-row:span 2}
    html.pz57 #cat-point > section:has(#m-h){order:2;grid-column:1}
    html.pz57 .lvw{grid-template-columns:1fr!important;gap:6px} html.pz57 .lvf{padding:6px 10px 4px} html.pz57 .lvf svg{max-height:none;width:100%} html.pz57 #lv-sub{display:none}
    html.pz57 #pchart svg{max-height:300px;width:100%}   /* 2026-12-07 사용자 «2페이지 차트 더 키워» */
    html.pz57 #pchart .pctl, html.pz57 #dchart .pctl{display:none!important}
    html.pz57 #pchart svg text{font-size:17px!important}   /* 2026-12-07 사용자: 누적 차트 축 글자 4.4pt → 키움 */
    html.pz57 #m-sub{display:none!important}
    html.pz57 #sig td, html.pz57 #sig th{white-space:nowrap}   /* 날짜 한 줄 */
    html.pz57 #sig tbody tr:nth-child(n+11){display:none!important}   /* 인쇄 신호 표 = 최근 12개월 + 이번 달 */
    html.pz57 #cat-ret{display:grid!important;grid-template-columns:1fr 1fr;gap:0 18px;align-items:start}
    html.pz57 #cat-ret > h2, html.pz57 #cat-ret > section:has(#b-h){grid-column:1 / -1}
    html.pz57 #cat-ret > section:has(#x-h){grid-column:1 / -1;break-before:page;page-break-before:always}
    html.pz57 section:has(#x-h){zoom:1}
    html.pz57 #mx td, html.pz57 #mx th{padding-top:9px!important;padding-bottom:9px!important;font-size:15px!important}
    html.pz57 #mx th{font-size:13px!important}
    html.pz57 #cat-ret > section:has(#g-h){grid-column:1 / -1;order:1;zoom:1.0}   /* 4쪽 아래: 국면 */
    html.pz57 #cat-ret > section:has(#x-h){order:2}
    html.pz57 #cat-ret > section:has(#e-h){grid-column:1 / -1;order:3;break-before:page;page-break-before:always}
    html.pz57 #rg{width:100%}
    html.pz57 #dsec{grid-column:1 / -1;display:grid!important;grid-template-columns:1fr 3.2fr;gap:6px 14px;align-items:start}   /* 2026-12-11 사용자 «일간 차트 왜이리 커, 공백 많아»: 카드(왼쪽 세로) | 차트(오른쪽, 낮게), 그 아래 종목 표 같은 쪽 */
    html.pz57 #dsec > h2, html.pz57 #dsec > h3, html.pz57 #dsec > .tblwrap{grid-column:1 / -1}
    html.pz57 #dsec > .tally{grid-column:1 / -1;display:flex!important;gap:10px}
    html.pz57 #dsec > .tally > *{flex:1}
    html.pz57 #dsec > #dkpi.ks{display:grid!important;grid-template-columns:1fr!important;grid-column:1;margin-top:0}
    html.pz57 #dsec > #dkpi.ks .kc{border-left:0;border-top:1px solid var(--line)} html.pz57 #dsec > #dkpi.ks .kc:first-child{border-top:0}
    html.pz57 #dsec > .chartbox{grid-column:2;padding:4px}
    html.pz57 #dsec > h3{margin-top:4px}
    html.pz57 #dsec > .tblwrap{zoom:.82} html.pz57 #dsec tr td, html.pz57 #dsec tr th{padding-top:1px!important;padding-bottom:1px!important}
    html.pz57 #dsec > .chartbox svg{max-height:250px;width:100%}
    html.pz57 #kpi.ks .ke{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-size:11px}   /* 2026-12-11 사용자 «캡처 부분 한 줄로» */
    html.pz57 section:has(#r-h){display:none!important}   /* 월별 기록은 화면 전용(신호 표에 최근 달 있음) */
    html.pz57 .gt td, html.pz57 .gt th{padding-top:1.5px!important;padding-bottom:1.5px!important;line-height:1.25!important}
    html.pz57 #hold{display:grid!important;grid-template-columns:1fr 1fr;gap:0 16px}
    html.pz57 #cat-hold{zoom:1.12}   /* 2026-12-07 사용자 «7페이지 글자 더 키워»: .92 → 1.12, 업종 막대 .72 → 1 */
    html.pz57 #cat-hold .secw{zoom:1.0}   /* 2026-12-11 사용자 «글자 크기 맞추기»: 업종 막대 12pt → 본문 크기 */
    html.pz57 #cat-hold > section:has(#h-h){break-before:page;page-break-before:always}   /* 업종 막대 한 쪽, 바구니 표 한 쪽 */
    html.pz57 #hold{zoom:1.2;grid-template-columns:minmax(0,1fr) minmax(0,1fr)!important}
    html.pz57 #hold .gt{table-layout:fixed;width:100%}
    html.pz57 #hold .gt th{font-size:10px!important;font-weight:600!important;color:#555!important}   /* 2026-12-11 사용자 «열 이름만 유독 큼»: 머리줄 = 본문보다 작게 */
    html.pz57 #hold .gt td{font-size:10.5px!important;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
    html.pz57 #hold .gt th:nth-child(1), html.pz57 #hold .gt td:nth-child(1){width:4%}
    html.pz57 #hold .gt th:nth-child(2), html.pz57 #hold .gt td:nth-child(2){width:40%}
    html.pz57 #hold .gt th:nth-child(3), html.pz57 #hold .gt td:nth-child(3){width:24%}
    html,body{background:#fff!important;color:#111!important}
    body{zoom:.62}   /* A4 세로, 글자 전체를 줄여 쪽수를 줄인다 */
    *{-webkit-print-color-adjust:exact;print-color-adjust:exact}
    .topnav,.skiplink,.pdfbtn,.themebtn,.navtoggle,#monbtn,button.more{display:none!important}
    .crumb,footer,#h-sub{display:none!important}   /* 잠정 주석 · 위아래 안내 빼기 */
    .gd > summary, .gd td:first-child > span{display:none!important}   /* 설명서 제목줄 · 논문 학술지 줄 빼기(설명 본문은 남김) */
    .wrap,main{max-width:none!important;width:auto!important;padding:0!important;margin:0!important}
    tr,.card,.kpi,.tile,canvas,svg,figure,.tally{break-inside:avoid;page-break-inside:avoid}
    /* 쪽수를 줄이려 항목은 쪽 경계에서 이어지게 둔다(행 · 그림 · 카드만 안 자름) */
    #main > section, #main > details, #main > .gu{margin:0 0 8px!important}
    h1,h2,h3{break-after:avoid;page-break-after:avoid}
    .tblwrap{overflow:visible!important;max-height:none!important}
    a{color:inherit!important;text-decoration:none!important}
    canvas{max-width:100%!important;height:auto!important}
  }
</style>
<script>
(function(){
  if(/rrot\.html$/.test(location.pathname)) document.documentElement.classList.add('pz57');
  if(/(sgc|sbc|dtck|rd)\.html$/.test(location.pathname)) document.documentElement.classList.add('pzstd');
  if(/(sgc|sbc)\.html$/.test(location.pathname)) document.documentElement.classList.add('pzlong');   // 설명서와 표가 길어 몇 곳만 줄임
  function ready(f){ if(document.readyState!=='loading') f(); else document.addEventListener('DOMContentLoaded',f); }
  ready(function(){
    var main=document.getElementById('main')||document.body, h=main.querySelector('h1');
    var b=document.createElement('button'); b.type='button'; b.className='pdfbtn'; b.textContent='⤓ PDF 로 저장';
    b.title='인쇄 창에서 대상을 \'PDF 로 저장\' 으로 고르세요';
    if(h&&h.parentNode) h.parentNode.insertBefore(b,h.nextSibling); else main.insertBefore(b,main.firstChild);
    var saved=null;
    function before(){
      var de=document.documentElement, t=document.title, opened=[];
      document.querySelectorAll('details:not([open])').forEach(function(d){ d.setAttribute('open',''); opened.push(d); });
      var tab=document.querySelector('button[data-u].on, [role=tab][aria-selected=true], .tab.on, .tabs .on'), nm=(h?h.textContent:t).trim();
      var d=new Date(), ds=d.getFullYear()+'-'+('0'+(d.getMonth()+1)).slice(-2)+'-'+('0'+d.getDate()).slice(-2);
      saved={theme:de.getAttribute('data-theme'), title:t, opened:opened};
      de.setAttribute('data-theme','light');
      document.title=('여두_'+nm+(tab?'_'+tab.textContent.trim():'')+'_'+ds).replace(/[\\\/:*?"<>|\s]+/g,'_');
      window.dispatchEvent(new Event('resize'));
    }
    function after(){
      if(!saved) return; var de=document.documentElement;
      if(saved.theme==null) de.removeAttribute('data-theme'); else de.setAttribute('data-theme',saved.theme);
      document.title=saved.title; saved.opened.forEach(function(d){ d.removeAttribute('open'); }); saved=null;
      window.dispatchEvent(new Event('resize'));
    }
    window.addEventListener('afterprint',after);
    b.addEventListener('click',function(){ before(); setTimeout(function(){ window.print(); setTimeout(after,500); },300); });
  });
})();
</script>"""

# 2026-12-04 사용자: 전략 페이지 KB 서식(연노랑 · 회색 중심, 파란 강조색 뺌). 밝은 화면과 인쇄만(인쇄 때 버튼이 라이트로 바꾼다), 다크는 그대로.
#   차트: 전략 선(var(--accent)) = KB 진노랑 굵게, 지수(var(--muted)) = 회색, 띠(champ · rp) 는 색만 노랑 · 회색으로(진하기는 각 페이지 그대로).
KB_B, KB_E = "<!-- KB:BEGIN -->", "<!-- KB:END -->"
KB_BLOCK = """<style>
  /* 밝은 화면 = 직접 고른 라이트, 또는 고른 게 없고 기기 설정이 밝을 때. 기기 다크(고른 것 없음)는 사이트 다크 그대로(2026-12-04 다크 확인 때 바로잡음) */
  html:root[data-theme="light"]{--ground:#FAF8F3;--panel:#FFFFFF;--panel-2:#FFF7DC;--line:#D9D4C8;--line-soft:#EEEAE1;--ink:#26221C;--ink-2:#4A453D;--muted:#6F695F;--accent:#60584C;--champ:#8A6A00;--rp:#7A746A;--deploy:#3F6B3A;--hot:#A3352A;--s1:#C98A00;--s2:#A3352A;--s3:#6A9A2A;--s4:#6F695F;--s5:#9C6B8A;--s6:#1A8A9A;--s7:#4F6F96;--s8:#A0447A;--s9:#26221C;--s10:#8A5A2B;--s11:#A39D92;--dim:#BDB6A8;}
  html:root[data-theme="light"] .gd>summary, html:root[data-theme="light"] .gd th{background:#FFF7DC}
  html:root[data-theme="light"] main svg [stroke="var(--accent)"]{stroke:#C98A00;stroke-width:2.8px}
  html:root[data-theme="light"] main svg [fill="var(--accent)"]{fill:#9A6A00}
  html:root[data-theme="light"] main svg [stroke="var(--muted)"]{stroke:#8F897E}
  html:root[data-theme="light"] main svg path.ln{stroke:#C98A00;stroke-width:2.6px}
  html:root[data-theme="light"] main svg path.l2{stroke:#8F897E}
  html:root[data-theme="light"] main svg rect[fill="var(--champ)"]{fill:#E0B000}
  html:root[data-theme="light"] main svg rect[fill="var(--rp)"]{fill:#8F897E}
  html:root[data-theme="light"] main i.sw[style*="--champ"]{background:#F2C94C!important;opacity:.6!important}
  html:root[data-theme="light"] main i.sw[style*="--rp"]{background:#A39D92!important;opacity:.5!important}
  @media (prefers-color-scheme: light){
    html:root:not([data-theme]){--ground:#FAF8F3;--panel:#FFFFFF;--panel-2:#FFF7DC;--line:#D9D4C8;--line-soft:#EEEAE1;--ink:#26221C;--ink-2:#4A453D;--muted:#6F695F;--accent:#60584C;--champ:#8A6A00;--rp:#7A746A;--deploy:#3F6B3A;--hot:#A3352A;--s1:#C98A00;--s2:#A3352A;--s3:#6A9A2A;--s4:#6F695F;--s5:#9C6B8A;--s6:#1A8A9A;--s7:#4F6F96;--s8:#A0447A;--s9:#26221C;--s10:#8A5A2B;--s11:#A39D92;--dim:#BDB6A8;}
    html:root:not([data-theme]) .gd>summary, html:root:not([data-theme]) .gd th{background:#FFF7DC}
    html:root:not([data-theme]) main svg [stroke="var(--accent)"]{stroke:#C98A00;stroke-width:2.8px}
    html:root:not([data-theme]) main svg [fill="var(--accent)"]{fill:#9A6A00}
    html:root:not([data-theme]) main svg [stroke="var(--muted)"]{stroke:#8F897E}
    html:root:not([data-theme]) main svg path.ln{stroke:#C98A00;stroke-width:2.6px}
    html:root:not([data-theme]) main svg path.l2{stroke:#8F897E}
    html:root:not([data-theme]) main svg rect[fill="var(--champ)"]{fill:#E0B000}
    html:root:not([data-theme]) main svg rect[fill="var(--rp)"]{fill:#8F897E}
    html:root:not([data-theme]) main i.sw[style*="--champ"]{background:#F2C94C!important;opacity:.6!important}
    html:root:not([data-theme]) main i.sw[style*="--rp"]{background:#A39D92!important;opacity:.5!important}
  }
  /* 2026-12-04 사용자: 다크도 KB(따뜻한 먹색 바탕 · KB 노랑 강조). 직접 고른 다크, 또는 고른 게 없고 기기 다크일 때 */
  html:root[data-theme="dark"]{--ground:#171512;--panel:#1F1C18;--panel-2:#2A2620;--line:#3A352D;--line-soft:#2C2823;--ink:#EEE9E0;--ink-2:#CFC8BC;--muted:#A39D92;--accent:#FFBC00;--champ:#E0B000;--rp:#A39D92;--deploy:#86BD7E;--hot:#E8887A;--s1:#FFBC00;--s2:#E8887A;--s3:#86BD7E;--s4:#CFC8BC;--s5:#C79BB8;--s6:#5FB8A6;--s7:#8FB0D8;--s8:#D06AA8;--s9:#EEE9E0;--s10:#C49A6C;--s11:#8F897E;--dim:#5A544A;}
  html:root[data-theme="dark"] .gd>summary, html:root[data-theme="dark"] .gd th{background:#2A2620}
  html:root[data-theme="dark"] main svg [stroke="var(--accent)"]{stroke:#FFBC00;stroke-width:2.8px}
  html:root[data-theme="dark"] main svg [fill="var(--accent)"]{fill:#FFBC00}
  html:root[data-theme="dark"] main svg [stroke="var(--muted)"]{stroke:#9A9488}
  html:root[data-theme="dark"] main svg path.ln{stroke:#FFBC00;stroke-width:2.6px}
  html:root[data-theme="dark"] main svg path.l2{stroke:#9A9488}
  html:root[data-theme="dark"] main svg rect[fill="var(--champ)"]{fill:#E0B000}
  html:root[data-theme="dark"] main svg rect[fill="var(--rp)"]{fill:#8F897E}
  @media (prefers-color-scheme: dark){
    html:root:not([data-theme]){--ground:#171512;--panel:#1F1C18;--panel-2:#2A2620;--line:#3A352D;--line-soft:#2C2823;--ink:#EEE9E0;--ink-2:#CFC8BC;--muted:#A39D92;--accent:#FFBC00;--champ:#E0B000;--rp:#A39D92;--deploy:#86BD7E;--hot:#E8887A;--s1:#FFBC00;--s2:#E8887A;--s3:#86BD7E;--s4:#CFC8BC;--s5:#C79BB8;--s6:#5FB8A6;--s7:#8FB0D8;--s8:#D06AA8;--s9:#EEE9E0;--s10:#C49A6C;--s11:#8F897E;--dim:#5A544A;}
    html:root:not([data-theme]) .gd>summary, html:root:not([data-theme]) .gd th{background:#2A2620}
    html:root:not([data-theme]) main svg [stroke="var(--accent)"]{stroke:#FFBC00;stroke-width:2.8px}
    html:root:not([data-theme]) main svg [fill="var(--accent)"]{fill:#FFBC00}
    html:root:not([data-theme]) main svg [stroke="var(--muted)"]{stroke:#9A9488}
    html:root:not([data-theme]) main svg path.ln{stroke:#FFBC00;stroke-width:2.6px}
    html:root:not([data-theme]) main svg path.l2{stroke:#9A9488}
    html:root:not([data-theme]) main svg rect[fill="var(--champ)"]{fill:#E0B000}
    html:root:not([data-theme]) main svg rect[fill="var(--rp)"]{fill:#8F897E}
  }
  @media print{html:root{--ground:#FFFFFF;--panel:#FFFFFF}}
</style>"""


def apply(fn):
    p = os.path.join(ROOT, fn)
    if not os.path.exists(p): return False
    s = io.open(p, encoding="utf-8").read()
    blk = B + "\n" + BLOCK + "\n" + E
    if B in s:
        n = re.sub(re.escape(B) + ".*?" + re.escape(E), lambda m: blk, s, flags=re.S)
    else:
        i = s.index("</head>"); n = s[:i] + blk + "\n" + s[i:]
    kb = KB_B + "\n" + KB_BLOCK + "\n" + KB_E
    if KB_B in n: n = re.sub(re.escape(KB_B) + ".*?" + re.escape(KB_E), lambda m: kb, n, flags=re.S)
    else: i = n.index("</head>"); n = n[:i] + kb + "\n" + n[i:]
    if n != s: io.open(p, "w", encoding="utf-8", newline="\n").write(n)
    return n != s


KB_ONLY = ["strat.html", "index.html"]   # 2026-12-04 사용자: 후보 전략 페이지도 KB 서식(PDF 버튼은 없음)


def kb_apply(fn):
    p = os.path.join(ROOT, fn)
    if not os.path.exists(p): return False
    s = io.open(p, encoding="utf-8").read(); kb = KB_B + "\n" + KB_BLOCK + "\n" + KB_E
    if KB_B in s: n = re.sub(re.escape(KB_B) + ".*?" + re.escape(KB_E), lambda m: kb, s, flags=re.S)
    else: i = s.index("</head>"); n = s[:i] + kb + "\n" + s[i:]
    if n != s: io.open(p, "w", encoding="utf-8", newline="\n").write(n)
    return n != s


if __name__ == "__main__":
    ch = [f for f in FILES if apply(f)]
    print("PDF 버튼: %d곳 갱신%s" % (len(ch), (" (" + ", ".join(ch) + ")") if ch else ""))
    print("KB 서식만: %d곳 갱신" % len([f for f in KB_ONLY if kb_apply(f)]))
    import subprocess; subprocess.run([sys.executable, os.path.join(ROOT, "build", "layout_kit.py")], check=True)   # 공통 분류 틀(2026-12-03)
    subprocess.run([sys.executable, os.path.join(ROOT, "build", "std_layout.py")], check=True)   # 성과 구역 rrot 틀로(2026-12-07)
