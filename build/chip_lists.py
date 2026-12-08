# 조건별 종목 리스트(lists.html) — stocks.json 의 칩 판정 그대로, 조건마다 세기 상위 10종목.
# 입력: data/stocks.json(칩, 섹터, 시가총액 억$), data/sd/<T>.json(일별 종가 pxd, 거래량 vd, Yahoo), data/bench_px.json(S&P 500 가격지수).
# 출력: data/chip_lists.json, lists.html(셸은 short.html 에서 가져옴 — 메뉴는 sync_nav 가 다시 씀).
import io, json, os, re, sys
import numpy as np
try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
P = lambda *a: os.path.join(ROOT, *a)

CH = [("거래급증", "평소보다 거래가 크게 늘어난 종목", "최근 5일 평균 거래량이 60일 평균의 1.5배 이상", "거래량 배율", "rvol", "x"),
      ("과매수", "단기간에 많이 올라 숨 고르기가 나올 수 있는 종목", "RSI(14일) 70 이상 또는 볼린저 %b 0.95 이상", "RSI", "rsi", "n"),
      ("과매도", "단기간에 많이 빠져 반등 여지가 있는 종목", "RSI(14일) 30 이하 또는 볼린저 %b 0.05 이하", "RSI", "rsi", "n"),
      ("52주돌파", "1년 중 가장 높은 가격 근처에서 오름세가 이어지는 종목", "주가가 52주 고점의 92% 이상이고 MACD 상승", "52주 고점 대비", "hi52", "p"),
      ("상승추세", "중기와 장기 추세가 모두 위로 향한 종목", "종가 > 50일선 > 200일선, ADX 20 이상", "50일선 대비", "d50", "p"),
      ("골든임박", "장기 추세가 아래에서 위로 바뀌는 길목의 종목", "50일선이 200일선을 갓 넘었거나 3%p 이내로 근접", "50일선/200일선", "gap", "p"),
      ("시장강세", "최근 3개월 시장보다 크게 앞선 종목", "3개월 수익률이 S&P 500 보다 20%p 이상 높음", "3개월 초과", "rs3", "pp"),
      ("눌림목", "오름세 속에서 잠시 쉬어 가는 종목", "상승추세 중 RSI 45 미만, 볼린저 %b 0.3 미만", "RSI", "rsi", "n"),
      ("깊은눌림", "장기로는 오르는데 단기로 조정 중인 종목", "200일선 위, 50일선 아래, RSI 45 미만", "50일선 대비", "d50", "p"),
      ("약세반등", "장기로는 내리는데 단기로 반등 중인 종목", "200일선 아래, 50일선 위, RSI 55 초과", "50일선 대비", "d50", "p"),
      ("200일이탈", "장기 추세선 아래로 내려간 종목", "종가가 200일 이동평균 아래", "200일선 대비", "d200", "p"),
      ("변동수축", "가격 움직임이 좁아져 큰 방향을 기다리는 종목", "볼린저 밴드폭 8% 이하", "밴드폭", "bbw", "p0"),
      ("과밀숏", "공매도가 몰려 있는 종목", "공매도 커버 일수 7일 이상 또는 공매도 잔량이 유동주식의 15% 이상", "잔고 일수", "dtc", "d")]
# 세기 순서: (정렬 열, 1=큰 값 먼저 / -1=작은 값 먼저 / 0=0에 가까운 순, 화면 문구)
ORD = {"거래급증": ("rvol", 1, "거래량 배율 높은 순"), "과매수": ("rsi", 1, "RSI 높은 순"), "과매도": ("rsi", -1, "RSI 낮은 순"),
       "52주돌파": ("hi52", 1, "52주 고점에 가까운 순(같으면 3개월 수익률 높은 순)"), "상승추세": ("d50", 1, "50일선 위로 많이 오른 순"),
       "골든임박": ("gap", 0, "50일선과 200일선이 가까운 순"), "시장강세": ("rs3", 1, "3개월 초과 수익 큰 순"),
       "눌림목": ("rsi", -1, "RSI 낮은 순"), "깊은눌림": ("d50", -1, "50일선 아래로 많이 빠진 순"),
       "약세반등": ("d50", 1, "50일선 위로 많이 오른 순"), "200일이탈": ("d200", -1, "200일선 아래로 많이 빠진 순"),
       "변동수축": ("bbw", -1, "밴드폭 좁은 순"), "과밀숏": ("dtc", 1, "잔고 일수 긴 순")}
KS = {"Information Technology": "정보기술", "Financials": "금융", "Health Care": "헬스케어", "Industrials": "산업재", "Consumer Discretionary": "경기소비재",
      "Consumer Staples": "필수소비재", "Utilities": "유틸리티", "Real Estate": "부동산", "Materials": "소재", "Communication Services": "커뮤니케이션", "Energy": "에너지"}


def ret(a, n):
    a = [x for x in a if x is not None]
    return (a[-1] / a[-1 - n] - 1) * 100 if len(a) > n and a[-1 - n] else None


def rsi(a, n=14):
    a = np.array([x for x in a if x is not None][-300:], float)
    if len(a) < 30: return None
    d = np.diff(a); u = w = None
    for x in d:
        g, l = max(x, 0), max(-x, 0)
        u = g if u is None else u + (g - u) / n; w = l if w is None else w + (l - w) / n
    return 100.0 if w == 0 else 100 - 100 / (1 + u / w)


def r1(x, k=1):
    return None if x is None or x != x else round(float(x), k)


def metrics(pxd, vd, dates, ytd_i, spx3):
    c = [x for x in pxd if x is not None]
    if len(c) < 30: return None
    v = [x for x in vd if x is not None]
    a = np.array(c, float); ma50 = a[-50:].mean(); ma200 = a[-200:].mean() if len(a) >= 200 else None
    y0 = next((pxd[i] for i in range(ytd_i, -1, -1) if pxd[i] is not None), None)
    r3 = ret(c, 63)
    return {"r1w": r1(ret(c, 5)), "r1m": r1(ret(c, 21)), "r3m": r1(r3), "ytd": r1((c[-1] / y0 - 1) * 100 if y0 else None),
            "rsi": r1(rsi(c), 0), "rvol": r1(np.mean(v[-5:]) / np.mean(v[-60:]) if len(v) >= 60 and np.mean(v[-60:]) > 0 else None, 2),
            "hi52": r1((a[-1] / a[-252:].max() - 1) * 100), "d50": r1((a[-1] / ma50 - 1) * 100),
            "d200": r1((a[-1] / ma200 - 1) * 100 if ma200 else None), "gap": r1((ma50 / ma200 - 1) * 100 if ma200 else None),
            "bbw": r1(4 * a[-20:].std(ddof=1) / a[-20:].mean() * 100), "rs3": r1(r3 - spx3 if r3 is not None and spx3 is not None else None)}


def build_json():
    S = json.load(io.open(P("data", "stocks.json"), encoding="utf-8")); dates = S["pxd_dates"]; AS = S["as_of"]
    ytd_i = max(i for i, d in enumerate(dates) if d < AS[:4])
    B = json.load(io.open(P("data", "bench_px.json"), encoding="utf-8")); bd = B["dates"]; bs = B["series"]["spx"]["px"]
    bs = bs[:bd.index(AS) + 1] if AS in bd else bs
    b0 = next(bs[i] for i in range(max(j for j, d in enumerate(bd[:len(bs)]) if d < AS[:4]), -1, -1) if bs[i] is not None)
    spx = {"r1w": r1(ret(bs, 5)), "r1m": r1(ret(bs, 21)), "r3m": r1(ret(bs, 63)), "ytd": r1(([x for x in bs if x is not None][-1] / b0 - 1) * 100)}
    SH = {r["t"]: r.get("dtc") for r in json.load(io.open(P("data", "short.json"), encoding="utf-8"))["rows"]}
    rows = {}
    for s in S["stocks"]:
        f = P("data", "sd", s["t"] + ".json")
        if not os.path.exists(f): continue
        sd = json.load(io.open(f, encoding="utf-8")); m = metrics(sd.get("pxd") or [], sd.get("vd") or [], dates, ytd_i, spx["r3m"])
        mc = (s.get("fund") or {}).get("mc")
        rows[s["t"]] = dict(t=s["t"], name=str(s.get("name") or "").title(), sec=KS.get(s.get("sector"), s.get("sector") or ""), idx=s.get("idx") or [],
                            mc=round(mc / 10, 1) if mc else None, dtc=SH.get(s["t"]), flags=s.get("flags") or [], **(m or {}))
    out = []
    for k, desc, rule, mn, col, fm in CH:
        oc, od, otx = ORD[k]
        q = [r for r in rows.values() if k in r["flags"]]
        q = sorted([r for r in q if r.get(oc) is not None], key=lambda r: (abs(r[oc]) if od == 0 else -od * r[oc], -(r.get("r3m") or 0))) + [r for r in q if r.get(oc) is None]
        top = [{x: r.get(x) for x in ("t", "name", "sec", "idx", "mc", "r1w", "r1m", "r3m", "ytd")} | {"v": r.get(col)} for r in q[:10]]
        avg = {x: r1(np.mean([r[x] for r in top if r.get(x) is not None])) if any(r.get(x) is not None for r in top) else None for x in ("r1w", "r1m", "r3m", "ytd")}
        out.append({"k": k, "desc": desc, "rule": rule, "mname": mn, "fmt": fm, "n": len(q), "ord": otx, "top": top, "avg": avg})
    J = {"as_of": AS, "n_stocks": S["n_stocks"], "spx": spx, "lists": out,
         "note": "칩 판정은 stocks.json 그대로, 수익률과 지표 값은 Yahoo 일별 종가(data/sd)로 계산. 시가총액 십억 달러."}
    json.dump(J, io.open(P("data", "chip_lists.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    return J


STYLE = """<style>
  .wrap{max-width:var(--w-wide,1280px)}
  .pghead{display:flex;align-items:flex-end;gap:12px;flex-wrap:wrap}
  .pghead h1{font-size:1.6rem;margin:0 0 .2rem}
  .pghead .sub{color:var(--muted);margin:0 0 1rem;font-size:.92rem;flex:1}
  .pbtn{font:inherit;font-size:.86rem;padding:7px 14px;border:1px solid var(--accent);background:var(--panel);color:var(--ink);cursor:pointer;margin-bottom:1rem}
  .tw{overflow-x:auto;border:1px solid var(--line);background:var(--panel);margin-bottom:6px}
  table.cl{border-collapse:collapse;width:100%;min-width:900px;font-size:.86rem}
  .cl th,.cl td{padding:6px 9px;border-bottom:1px solid var(--line-soft);text-align:right;white-space:nowrap}
  .cl th{font-size:.76rem;color:var(--muted);font-weight:700;background:#FFF7DC;border-bottom:1px solid var(--line)}
  :root[data-theme="dark"] .cl th{background:#2A2620}
  .cl td.l,.cl th.l{text-align:left} .cl td.c,.cl th.c{text-align:center}
  .cl td.num{font-family:var(--mono)} .cl .nm{color:var(--muted);font-size:.8rem}
  .cl a{color:inherit;text-decoration:none} .cl a:hover{color:var(--accent)}
  .cl tr.avg td{background:var(--panel-2);font-weight:600}
  .g{color:#1a8f4c} .r{color:#d0453f}
  .sec{margin:0 0 22px;break-inside:avoid}
  .sec h2{font-size:1.1rem;margin:0 0 6px;padding-left:9px;border-left:4px solid var(--accent)} .sec h2 span{font-size:.9rem;color:var(--ink-2);font-weight:400;margin-left:8px}
  .rule{border:1px solid var(--line);background:var(--panel);padding:5px 10px;font-size:.86rem;margin:0 0 6px;display:flex;gap:10px}
  .rule em{margin-left:auto;color:var(--muted);font-style:normal}
  .foot{color:var(--muted);font-size:.8rem;margin-top:10px;line-height:1.7}
  @media print{
    @page{size:A4 landscape;margin:10mm 11mm}
    .topnav,.skiplink,.pbtn,footer,.site-foot{display:none!important}
    body{background:#fff!important;color:#1d2330!important;font-size:9pt}
    .wrap{max-width:none!important;padding:0!important}
    .tw{border:0;overflow:visible} table.cl{min-width:0;font-size:8.4pt} .cl th,.cl td{padding:2.6px 5px}
    .cl th{background:#FFF7DC!important;color:#646B74!important;-webkit-print-color-adjust:exact;print-color-adjust:exact}
    .rule,.cl tr.avg td{-webkit-print-color-adjust:exact;print-color-adjust:exact}
    .sec{margin-bottom:14px} #lists .pp{break-after:page} #lists .pp:last-child{break-after:auto} .sec{break-inside:auto!important;page-break-inside:auto!important} body{zoom:.8} .sec h2{margin-bottom:3px} .rule{padding:3px 8px;margin-bottom:4px} #summary{break-after:page} table.cl{font-size:9pt}
  }
</style>"""

MAIN = """<main id="main">
<div class="wrap">
  <header class="pghead">
    <div><h1>조건별 종목 리스트</h1><p class="sub" id="sub">불러오는 중…</p></div>
    <button class="pbtn" id="pbtn">PDF로 저장</button>
  </header>
  <section id="summary"></section>
  <div id="lists"></div>
  <p class="foot">조건은 <a href="stocks.html">종목 탐색</a> 페이지의 칩과 같은 정의입니다. 조건마다 해당 종목 중 조건이 가장 세게 나타난 순서(조건별 세기 순서 참고)로 10개를 보여 줍니다.
  수익률은 기준일까지의 과거 가격 수익률(배당 제외)이며 앞으로의 성과를 뜻하지 않습니다. 1주 = 5거래일, 1개월 = 21거래일, 3개월 = 63거래일.
  한 종목이 여러 조건에 동시에 해당할 수 있습니다. 시가총액 단위는 십억 달러. 자료: Yahoo Finance.</p>
</div>
</main>
<script>
(function(){
  function $(i){ return document.getElementById(i); }
  function esc(s){ return String(s==null?'':s).replace(/[&<>"']/g,function(c){ return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]; }); }
  function pc(x){ if(x==null) return '<td class="num">-</td>'; return '<td class="num '+(x>0?'g':x<0?'r':'')+'">'+(x>0?'+':'')+x.toFixed(1)+'%</td>'; }
  function fv(v,f){ if(v==null) return '-'; if(f==='x') return v.toFixed(1)+'배'; if(f==='n') return v.toFixed(0); if(f==='pp') return (v>0?'+':'')+v.toFixed(1)+'%p'; if(f==='d') return v.toFixed(1)+'일'; if(f==='p0') return v.toFixed(1)+'%'; return (v>0?'+':'')+v.toFixed(1)+'%'; }
  function ix(a){ return (a||[]).slice().sort(function(x,y){return x==='SPX'?-1:y==='SPX'?1:0;}).map(function(x){ return x==='SPX'?'S&amp;P 500':x==='NDX'?'나스닥 100':esc(x); }).join(', '); }
  $('pbtn').onclick=function(){ var r=document.documentElement, th=r.getAttribute('data-theme'), tt=document.title;
    r.setAttribute('data-theme','light'); document.title='여두_조건별_종목리스트_'+(window._asof||'');
    setTimeout(function(){ window.print(); document.title=tt; if(th) r.setAttribute('data-theme',th); else r.removeAttribute('data-theme'); },50); };
  fetch('data/chip_lists.json',{cache:'no-cache'}).then(function(r){ if(!r.ok) throw new Error(r.status); return r.json(); }).then(function(d){
    var s=d.spx; window._asof=d.as_of;
    $('sub').innerHTML='기준일 '+esc(d.as_of)+' 장 마감, 대상 S&amp;P 500, 나스닥 100 구성종목 '+d.n_stocks+'개, 조건별 세기 상위 10종목';
    var h='<div class="tw"><table class="cl"><thead><tr><th class="l">조건</th><th class="l">쉬운 설명</th><th class="l">판정 기준</th><th>해당 종목</th><th class="l">세기 순서</th><th class="l">상위 5</th></tr></thead><tbody>';
    d.lists.forEach(function(L){ h+='<tr><td class="l"><a href="#c-'+esc(L.k)+'"><b>'+esc(L.k)+'</b></a></td><td class="l">'+esc(L.desc)+'</td><td class="l">'+esc(L.rule)+'</td><td class="num">'+L.n+'</td><td class="l">'+esc(L.ord)+'</td><td class="l">'+L.top.slice(0,5).map(function(r){return esc(r.t);}).join(', ')+'</td></tr>'; });
    h+='</tbody></table></div><div class="rule"><b>같은 기간 S&amp;P 500</b>&nbsp; 1주 '+fv(s.r1w)+', 1개월 '+fv(s.r1m)+', 3개월 '+fv(s.r3m)+', 연초 이후 '+fv(s.ytd)+'</div>';
    $('summary').innerHTML=h;
    $('lists').innerHTML=d.lists.map(function(L){
      var t='<section class="sec" id="c-'+esc(L.k)+'"><h2>'+esc(L.k)+'<span>'+esc(L.desc)+'</span></h2><div class="rule"><span><b>판정 기준</b>&nbsp; '+esc(L.rule)+'</span><em>해당 '+L.n+'종목 중 '+esc(L.ord)+' 상위 '+L.top.length+'</em></div>'+
        '<div class="tw"><table class="cl"><thead><tr><th class="c">순위</th><th class="l">티커</th><th class="l">종목명</th><th class="c">섹터</th><th class="c">지수</th><th>시가총액</th><th>'+esc(L.mname)+'</th><th>1주</th><th>1개월</th><th>3개월</th><th>연초 이후</th></tr></thead><tbody>';
      L.top.forEach(function(r,i){ t+='<tr><td class="c">'+(i+1)+'</td><td class="l"><a href="stocks.html#t='+encodeURIComponent(r.t)+'"><b>'+esc(r.t)+'</b></a></td><td class="l nm">'+esc(r.name)+'</td><td class="c">'+esc(r.sec)+'</td><td class="c">'+ix(r.idx)+'</td>'+
        '<td class="num">'+(r.mc==null?'-':Math.round(r.mc).toLocaleString())+'</td><td class="num"><b>'+fv(r.v,L.fmt)+'</b></td>'+pc(r.r1w)+pc(r.r1m)+pc(r.r3m)+pc(r.ytd)+'</tr>'; });
      var a=L.avg; t+='<tr class="avg"><td class="c" colspan="7">상위 '+L.top.length+'종목 단순 평균</td>'+pc(a.r1w)+pc(a.r1m)+pc(a.r3m)+pc(a.ytd)+'</tr></tbody></table></div></section>';
      return t; }).reduce(function(acc,t,i,a){ return i%2?acc:acc+'<div class="pp">'+t+(a[i+1]||'')+'</div>'; },'');
  }).catch(function(e){ $('sub').textContent='자료를 불러오지 못했습니다 ('+(e&&e.message)+')'; });
})();
</script>
"""


def build_html():
    src = io.open(P("short.html"), encoding="utf-8").read()
    head = src[:src.index("<!-- NAVCSS:END -->") + len("<!-- NAVCSS:END -->")]
    desc = "여두 전략 랩 — 기술적 조건(거래급증, 과매수, 과매도, 52주돌파 등)별 S&amp;P 500, 나스닥 100 세기 상위 10종목 리스트와 1주, 1개월, 3개월 수익률."
    head = re.sub(r'(<meta (?:name|property)="(?:description|og:description|twitter:description)" content=")[^"]*"', lambda m: m.group(1) + desc + '"', head)
    head = head.replace("<title>여두 · 공매도 현황</title>", "<title>여두 · 조건별 종목 리스트</title>").replace("short.html", "lists.html")
    head = re.sub(r'(<meta (?:property="og:title"|name="twitter:title") content=")[^"]*"', lambda m: m.group(1) + '여두 · 조건별 종목 리스트"', head)
    nav = src[src.index("<!-- NAV:BEGIN -->"):src.index("<!-- NAV:END -->") + len("<!-- NAV:END -->")]
    html = head + "\n" + STYLE + "\n</head>\n<body data-tool=\"lists.html\">\n" + nav + "\n\n" + MAIN + "\n</body>\n</html>\n"
    io.open(P("lists.html"), "w", encoding="utf-8", newline="\n").write(html)


if __name__ == "__main__":
    J = build_json()
    if "--html" in sys.argv or not os.path.exists(P("lists.html")): build_html()
    print("chip_lists", J["as_of"], [(L["k"], L["n"]) for L in J["lists"]])
