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


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from refresh_stocks import rsi, macd, boll, adx, sma, flags as chip_flags

LAG = 5   # 1주 전 = 5거래일 전 판정


def r1(x, k=1):
    return None if x is None or x != x else round(float(x), k)


def series(a, dates):
    return pd.Series([np.nan if x is None else float(x) for x in a], index=dates)


def frame(sd, dates, spx):
    """종목 하나의 날짜별 지표(stocks.html 칩과 같은 함수)."""
    c = series(sd.get("pxd") or [], dates).dropna()
    if len(c) < 30: return None
    h = series(sd.get("hd") or [], dates).reindex(c.index); l = series(sd.get("ld") or [], dates).reindex(c.index)
    v = series(sd.get("vd") or [], dates).reindex(c.index)
    c, h, l, v = c.iloc[-400:], h.iloc[-400:], l.iloc[-400:], v.iloc[-400:]
    s50, s200 = sma(c, 50), sma(c, 200); _, _, mh = macd(c); _, _, _, pb, bw = boll(c); ax, _, _ = adx(h.fillna(c), l.fillna(c), c)
    r3 = (c / c.shift(63) - 1) * 100; sp = spx.reindex(c.index).ffill(); sp3 = (sp / sp.shift(63) - 1) * 100
    y = c.index.str[:4]; y0 = c.groupby(y).transform("first"); prev_close = c.shift(1)
    first_i = pd.Series(range(len(c)), index=c.index).groupby(y).transform("min")
    ybase = pd.Series([c.iloc[i - 1] if i > 0 else np.nan for i in first_i], index=c.index)
    return pd.DataFrame({"c": c, "rsi": rsi(c), "pctb": pb, "adx": ax, "d50": (c / s50 - 1) * 100, "d200": (c / s200 - 1) * 100, "macdh": mh,
                         "pos52": c / c.rolling(252, min_periods=200).max() * 100, "bbw": bw, "rvol": v.rolling(5).mean() / v.rolling(60).mean(),
                         "r1w": (c / c.shift(5) - 1) * 100, "r1m": (c / c.shift(21) - 1) * 100, "r3m": r3, "ytd": (c / ybase - 1) * 100,
                         "rs3m": r3 - sp3, "gap": (s50 / s200 - 1) * 100})


def snap(F, d, short):
    """그날 지표 + 칩. 칩 판정은 refresh_stocks.flags() 그대로."""
    if F is None or d not in F.index: return None
    s = {k: v for k, v in F.loc[d].to_dict().items() if v == v}
    if "d200" not in s: return None
    s.update({k: v for k, v in short.items() if v is not None})
    m = {k: r1(s.get(k), 2 if k == "rvol" else 1) for k in ("r1w", "r1m", "r3m", "ytd", "rvol", "d50", "d200", "gap", "bbw", "dtc")}
    m.update(rsi=r1(s.get("rsi"), 0), hi52=r1(s["pos52"] - 100) if "pos52" in s else None, rs3=r1(s.get("rs3m")))
    return m, chip_flags(s)


def rank(rows, k):
    oc, od, _ = ORD[k]
    q = [r for r in rows if k in r["flags"]]
    return sorted([r for r in q if r.get(oc) is not None], key=lambda r: (abs(r[oc]) if od == 0 else -od * r[oc], -(r.get("r3m") or 0))) + [r for r in q if r.get(oc) is None]


def build_json():
    S = json.load(io.open(P("data", "stocks.json"), encoding="utf-8")); dates = S["pxd_dates"]; AS = S["as_of"]
    B = json.load(io.open(P("data", "bench_px.json"), encoding="utf-8"))
    spx = pd.Series(B["series"]["spx"]["px"], index=B["dates"], dtype=float).dropna()
    D0, D1 = dates[-1 - LAG], dates[-1]
    SH = {r["t"]: {"dtc": r.get("dtc"), "sipct": r.get("sip")} for r in json.load(io.open(P("data", "short.json"), encoding="utf-8"))["rows"]}
    now, prev, PX, agree = [], [], {}, [0, 0]
    for s in S["stocks"]:
        f = P("data", "sd", s["t"] + ".json")
        if not os.path.exists(f): continue
        F = frame(json.load(io.open(f, encoding="utf-8")), dates, spx)
        mc = (s.get("fund") or {}).get("mc")
        base = dict(t=s["t"], name=str(s.get("name") or "").title(), sec=KS.get(s.get("sector"), s.get("sector") or ""), idx=s.get("idx") or [],
                    mc=round(mc / 10, 1) if mc else None)
        a, b = snap(F, D1, SH.get(s["t"], {})), snap(F, D0, SH.get(s["t"], {}))
        # 오늘 칩은 stocks.json 판정 그대로(화면과 같게). 다시 계산한 것과 맞는지 센다.
        now.append(dict(base, **(a[0] if a else {}), flags=s.get("flags") or []))
        if a: agree[0] += set(a[1]) == set(s.get("flags") or []); agree[1] += 1
        if b: prev.append(dict(base, **b[0], flags=b[1]))
        if F is not None: PX[s["t"]] = F["c"]
    cols = ("t", "name", "sec", "idx", "mc", "r1w", "r1m", "r3m", "ytd")
    sp = spx.loc[:D1]; sp21 = sp.iloc[-22:]
    nq = pd.Series(B["series"]["ndx"]["px"], index=B["dates"], dtype=float).dropna().loc[:D1]; nq21 = nq.reindex(sp21.index).ffill()
    out = []
    for k, desc, rule, mn, col, fm in CH:
        qn, qp = rank(now, k), rank(prev, k)
        tn, tp = qn[:10], qp[:10]; sn, spv = {r["t"] for r in tn}, {r["t"] for r in tp}
        rp = {r["t"]: i + 1 for i, r in enumerate(tp)}; rn = {r["t"]: i + 1 for i, r in enumerate(tn)}; cur = {r["t"]: r for r in now}
        top = [{x: r.get(x) for x in cols} | {"v": r.get(col), "pr": rp.get(r["t"])} for r in tn]
        drop = [{x: r.get(x) for x in cols} | {"v": r.get(col), "nr": rn.get(r["t"])} for r in tp]
        pavg = {x: r1(np.mean([r[x] for r in drop if r.get(x) is not None])) if any(r.get(x) is not None for r in drop) else None for x in ("r1w", "r1m", "r3m", "ytd")}
        avg = {x: r1(np.mean([r[x] for r in top if r.get(x) is not None])) if any(r.get(x) is not None for r in top) else None for x in ("r1w", "r1m", "r3m", "ytd")}
        # 1개월 차트: 오늘 상위 10, 1주 전 상위 10 각각 동일가중(21거래일 전 = 100), S&P 500
        def ew(ts):
            m = pd.DataFrame({t: PX[t] for t in ts if t in PX}).reindex(sp21.index).ffill()
            if m.empty: return None
            m = m / m.iloc[0]; return [r1(x * 100, 2) for x in m.mean(axis=1)]
        out.append({"k": k, "desc": desc, "rule": rule, "mname": mn, "fmt": fm, "n": len(qn), "n_prev": len(qp), "ord": ORD[k][2], "top": top, "drop": drop, "avg": avg, "pavg": pavg,
                    "ch": {"now": ew(sn), "prev": ew(spv), "spx": [r1(x / sp21.iloc[0] * 100, 2) for x in sp21],
                           "ndx": [r1(x / nq21.iloc[0] * 100, 2) for x in nq21]}})
    J = {"as_of": AS, "prev_as_of": D0, "n_stocks": S["n_stocks"], "dates21": list(sp21.index),
         "spx": {"r1w": r1((sp.iloc[-1] / sp.iloc[-6] - 1) * 100), "r1m": r1((sp.iloc[-1] / sp.iloc[-22] - 1) * 100), "r3m": r1((sp.iloc[-1] / sp.iloc[-64] - 1) * 100),
                 "ytd": r1((sp.iloc[-1] / sp[sp.index < AS[:4]].iloc[-1] - 1) * 100)},
         "ndx": {"r1w": r1((nq.iloc[-1] / nq.iloc[-6] - 1) * 100), "r1m": r1((nq.iloc[-1] / nq.iloc[-22] - 1) * 100), "r3m": r1((nq.iloc[-1] / nq.iloc[-64] - 1) * 100),
                 "ytd": r1((nq.iloc[-1] / nq[nq.index < AS[:4]].iloc[-1] - 1) * 100)}, "lists": out,
         "note": "오늘 칩은 stocks.json 판정, 1주 전 칩은 같은 함수(refresh_stocks.flags)로 5거래일 전 종가까지 다시 판정. 가격 Yahoo(data/sd)."}
    json.dump(J, io.open(P("data", "chip_lists.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("칩 재판정 일치 %d/%d" % tuple(agree))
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
  table.cl.fx{table-layout:fixed} .cl.fx td.nm{overflow:hidden;text-overflow:ellipsis}
  .cl tr.avg td{background:var(--panel-2);font-weight:600}
  .g{color:#1a8f4c} .r{color:#d0453f}
  .sec{margin:0 0 22px;break-inside:avoid}
  .sec h2{font-size:1.1rem;margin:0 0 6px;padding-left:9px;border-left:4px solid var(--accent)} .sec h2 span{font-size:.9rem;color:var(--ink-2);font-weight:400;margin-left:8px}
  .rule{border:1px solid var(--line);background:var(--panel);padding:5px 10px;font-size:.86rem;margin:0 0 6px;display:flex;gap:10px}
  .rule em{margin-left:auto;color:var(--muted);font-style:normal}
  .two{display:grid;grid-template-columns:1fr 1.45fr;gap:12px;align-items:start}
  .tt{font-size:.84rem;font-weight:700;margin:4px 0 3px}
  .mv{font-family:var(--mono);font-size:.78rem}
  .chbox{border:1px solid var(--line);background:var(--panel);padding:8px 10px}
  .chbox .ct{font-size:.8rem;font-weight:700;color:var(--ink-2);margin-bottom:4px}
  .chbox svg{width:100%;height:auto;display:block}
  .lg{display:flex;flex-wrap:wrap;gap:4px 12px;font-size:.74rem;color:var(--muted);margin-top:4px}
  .lg i{display:inline-block;width:14px;height:0;border-top:2px solid;vertical-align:middle;margin-right:4px}
  .lg span b{color:var(--ink)}
  .bg{display:inline-block;font-size:.7rem;font-weight:700;padding:0 6px;border-radius:2px;border:1px solid}
  .bg.in{color:#1a8f4c;border-color:#1a8f4c55;background:#1a8f4c14} .bg.keep{color:var(--muted);border-color:var(--line)} .bg.out{color:#d0453f;border-color:#d0453f55;background:#d0453f12}
  .cl tr.out td{color:var(--muted)} .cl tr.out td b{color:var(--muted)} .cl tr.sep td{background:var(--panel-2);font-size:.76rem;color:var(--muted);font-weight:700;text-align:left}
  @media print{
    @page{size:A4 landscape;margin:8mm 9mm}
    .topnav,.skiplink,.pbtn,footer,.site-foot{display:none!important}
    body{background:#fff!important;color:#1d2330!important;font-size:9pt}
    .wrap{max-width:none!important;padding:0!important}
    .tw{border:0;overflow:visible} table.cl{min-width:0;font-size:8.4pt} .cl th,.cl td{padding:2.6px 5px}
    .cl th{background:#FFF7DC!important;color:#646B74!important;-webkit-print-color-adjust:exact;print-color-adjust:exact}
    .rule,.cl tr.avg td{-webkit-print-color-adjust:exact;print-color-adjust:exact}
    .sec{margin-bottom:14px} #lists .sec{break-after:page} #lists .sec:last-child{break-after:auto} .two{grid-template-columns:1fr 1.45fr!important;gap:10px} .tw{margin-bottom:6px} table.cl{font-size:8.6pt} .sec{break-inside:auto!important;page-break-inside:auto!important} body{zoom:.8} .sec h2{margin-bottom:3px} .rule{padding:3px 8px;margin-bottom:4px} #summary{break-after:page} table.cl{font-size:9pt}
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
</div>
</main>
<script>
(function(){
  function $(i){ return document.getElementById(i); }
  function esc(s){ return String(s==null?'':s).replace(/[&<>"']/g,function(c){ return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]; }); }
  function pc(x){ if(x==null) return '<td class="num">-</td>'; return '<td class="num '+(x>0?'g':x<0?'r':'')+'">'+(x>0?'+':'')+x.toFixed(1)+'%</td>'; }
  function fv(v,f){ if(v==null) return '-'; if(f==='x') return v.toFixed(1)+'배'; if(f==='n') return v.toFixed(0); if(f==='pp') return (v>0?'+':'')+v.toFixed(1)+'%p'; if(f==='d') return v.toFixed(1)+'일'; if(f==='p0') return v.toFixed(1)+'%'; return (v>0?'+':'')+v.toFixed(1)+'%'; }
  function ix(a){ return (a||[]).slice().sort(function(x,y){return x==='SPX'?-1:y==='SPX'?1:0;}).map(function(x){ return x==='SPX'?'S&amp;P 500':x==='NDX'?'나스닥 100':esc(x); }).join(', '); }
  function chart(c,dates){
    var W=440,H=360,L=38,R=8,T=10,B=20,ser=[[c.now,'var(--accent)',''],[c.prev,'#5b7fb5',''],[c.spx,'#8a939d','5 3'],[c.ndx,'#c9a227','5 3']];
    var all=[]; ser.forEach(function(s){ (s[0]||[]).forEach(function(v){ if(v!=null) all.push(v-100); }); });
    var m=Math.max(1,Math.max.apply(null,all.map(Math.abs)))*1.08, st=[1,2,2.5,5,10,20,25,50].find(function(x){return 2*x>=m;})||100, lo=-2*st, hi=2*st;
    var n=(c.spx||[]).length, X=function(i){return L+(W-L-R)*i/(n-1);}, Y=function(v){return T+(H-T-B)*(hi-(v-100))/(hi-lo);};
    var g='<svg viewBox="0 0 '+W+' '+H+'" role="img" aria-label="1개월 누적 수익률">';
    for(var k=-2;k<=2;k++){ var y=Y(100+k*st); g+='<line x1="'+L+'" x2="'+(W-R)+'" y1="'+y+'" y2="'+y+'" stroke="var(--line)" stroke-width="'+(k?0.6:1.2)+'"/><text x="'+(L-4)+'" y="'+(y+3)+'" font-size="9" text-anchor="end" fill="var(--muted)">'+(k>0?'+':'')+(k*st)+'%</text>'; }
    g+='<text x="'+L+'" y="'+(H-5)+'" font-size="9" fill="var(--muted)">'+esc(dates[0].slice(5))+'</text><text x="'+(W-R)+'" y="'+(H-5)+'" font-size="9" text-anchor="end" fill="var(--muted)">'+esc(dates[n-1].slice(5))+'</text>';
    var i5=n-1-5; g+='<line x1="'+X(i5)+'" x2="'+X(i5)+'" y1="'+T+'" y2="'+(H-B)+'" stroke="var(--muted)" stroke-dasharray="2 3" stroke-width="0.8"/><text x="'+X(i5)+'" y="'+(T+8)+'" font-size="8.5" text-anchor="middle" fill="var(--muted)">1주 전</text>';
    ser.forEach(function(s){ if(!s[0]) return; var pts=s[0].map(function(v,i){ return v==null?null:X(i).toFixed(1)+','+Y(v).toFixed(1); }).filter(Boolean);
      g+='<polyline fill="none" stroke="'+s[1]+'" stroke-width="'+(s[1]==='var(--accent)'?2:1.5)+'"'+(s[2]?' stroke-dasharray="'+s[2]+'"':'')+' points="'+pts.join(' ')+'"/>'; });
    var last=function(a){ return a&&a[a.length-1]!=null?a[a.length-1]-100:null; }, lv=function(v){ return v==null?'-':(v>0?'+':'')+v.toFixed(1)+'%'; };
    return g+'</svg><div class="lg"><span><i style="border-color:var(--accent)"></i>오늘 상위 10 <b>'+lv(last(c.now))+'</b></span><span><i style="border-color:#5b7fb5"></i>1주 전 상위 10 <b>'+lv(last(c.prev))+'</b></span><span><i style="border-color:#8a939d;border-top-style:dashed"></i>S&amp;P 500 <b>'+lv(last(c.spx))+'</b></span><span><i style="border-color:#c9a227;border-top-style:dashed"></i>나스닥 100 <b>'+lv(last(c.ndx))+'</b></span></div>';
  }
  $('pbtn').onclick=function(){ var r=document.documentElement, th=r.getAttribute('data-theme'), tt=document.title;
    r.setAttribute('data-theme','light'); document.title='여두_조건별_종목리스트_'+(window._asof||'');
    setTimeout(function(){ window.print(); document.title=tt; if(th) r.setAttribute('data-theme',th); else r.removeAttribute('data-theme'); },50); };
  fetch('data/chip_lists.json',{cache:'no-cache'}).then(function(r){ if(!r.ok) throw new Error(r.status); return r.json(); }).then(function(d){
    var s=d.spx; window._asof=d.as_of;
    $('sub').innerHTML='기준일 '+esc(d.as_of)+' 장 마감, 대상 S&amp;P 500, 나스닥 100 구성종목 '+d.n_stocks+'개, 조건별 세기 상위 10종목, 1주 전 = '+esc(d.prev_as_of);
    var h='<div class="tw"><table class="cl"><thead><tr><th class="l">조건</th><th class="l">쉬운 설명</th><th class="l">판정 기준</th><th>해당 종목</th><th class="l">세기 순서</th><th class="l">상위 5</th></tr></thead><tbody>';
    d.lists.forEach(function(L){ h+='<tr><td class="l"><a href="#c-'+esc(L.k)+'"><b>'+esc(L.k)+'</b></a></td><td class="l">'+esc(L.desc)+'</td><td class="l">'+esc(L.rule)+'</td><td class="num">'+L.n+'</td><td class="l">'+esc(L.ord)+'</td><td class="l">'+L.top.slice(0,5).map(function(r){return esc(r.t);}).join(', ')+'</td></tr>'; });
    h+='</tbody></table></div><div class="rule"><b>S&amp;P 500</b>&nbsp; 1주 '+fv(s.r1w)+', 1개월 '+fv(s.r1m)+', 3개월 '+fv(s.r3m)+', 연초 이후 '+fv(s.ytd)+'&nbsp;&nbsp;|&nbsp;&nbsp;<b>나스닥 100</b>&nbsp; 1주 '+fv(d.ndx.r1w)+', 1개월 '+fv(d.ndx.r1m)+', 3개월 '+fv(d.ndx.r3m)+', 연초 이후 '+fv(d.ndx.ytd)+'</div>';
    $('summary').innerHTML=h;
    $('lists').innerHTML=d.lists.map(function(L){
      var nin=L.top.filter(function(r){return !r.pr;}).length;
      function mv(r){ if(!r.pr) return '<span class="bg in">편입</span>'; var x=r.pr-L.top.indexOf(r)-1; return x>0?'<span class="mv g">▲'+x+'</span>':x<0?'<span class="mv r">▼'+(-x)+'</span>':'<span class="mv" style="color:var(--muted)">-</span>'; }
      function mv0(r,i){ if(!r.nr) return '<span class="bg out">편출</span>'; var x=i+1-r.nr; return x>0?'<span class="mv g">▲'+x+'</span>':x<0?'<span class="mv r">▼'+(-x)+'</span>':'<span class="mv" style="color:var(--muted)">-</span>'; }
      function nm(r){ return '<td class="l"><a href="stocks.html#t='+encodeURIComponent(r.t)+'"><b>'+esc(r.t)+'</b></a></td><td class="l nm">'+esc(r.name)+'</td><td class="c">'+esc(r.sec)+'</td><td class="num">'+(r.mc==null?'-':Math.round(r.mc).toLocaleString())+'</td>'; }
      var t='<section class="sec" id="c-'+esc(L.k)+'"><h2>'+esc(L.k)+'<span>'+esc(L.desc)+'</span></h2><div class="rule"><span><b>판정 기준</b>&nbsp; '+esc(L.rule)+'</span><em>'+esc(L.ord)+', 해당 '+L.n_prev+' → '+L.n+'종목, 편입 '+nin+'</em></div>'+
        '<div class="two"><div class="chbox"><div class="ct">1개월 누적 수익률 (상위 10 동일가중)</div>'+chart(L.ch,d.dates21)+'</div>'+
        '<div><div class="tt">이번 주 상위 10 ('+esc(d.as_of)+')</div><div class="tw"><table class="cl fx"><colgroup><col style="width:6%"><col style="width:8%"><col style="width:8%"><col style="width:25%"><col style="width:11%"><col style="width:8%"><col style="width:11%"><col style="width:7.5%"><col style="width:7.5%"><col style="width:8%"></colgroup><thead><tr><th class="c">순위</th><th class="c">변동</th><th class="l">티커</th><th class="l">종목명</th><th class="c">섹터</th><th>시가총액</th><th>'+esc(L.mname)+'</th><th>1주</th><th>1개월</th><th>연초 이후</th></tr></thead><tbody>';
      L.top.forEach(function(r,i){ t+='<tr><td class="c">'+(i+1)+'</td><td class="c">'+mv(r)+'</td>'+nm(r)+'<td class="num"><b>'+fv(r.v,L.fmt)+'</b></td>'+pc(r.r1w)+pc(r.r1m)+pc(r.ytd)+'</tr>'; });
      var a=L.avg; t+='<tr class="avg"><td class="c" colspan="7">단순 평균</td>'+pc(a.r1w)+pc(a.r1m)+pc(a.ytd)+'</tr></tbody></table></div>';
      t+='<div class="tt">전주 상위 10 ('+esc(d.prev_as_of)+')</div><div class="tw"><table class="cl fx"><colgroup><col style="width:6%"><col style="width:8%"><col style="width:8%"><col style="width:25%"><col style="width:11%"><col style="width:8%"><col style="width:11%"><col style="width:7.5%"><col style="width:7.5%"><col style="width:8%"></colgroup><thead><tr><th class="c">순위</th><th class="c">변동</th><th class="l">티커</th><th class="l">종목명</th><th class="c">섹터</th><th>시가총액</th><th>'+esc(L.mname)+'</th><th>1주</th><th>1개월</th><th>연초 이후</th></tr></thead><tbody>';
      L.drop.forEach(function(r,i){ t+='<tr'+(r.nr?'':' class="out"')+'><td class="c">'+(i+1)+'</td><td class="c">'+mv0(r,i)+'</td>'+nm(r)+'<td class="num"><b>'+fv(r.v,L.fmt)+'</b></td>'+pc(r.r1w)+pc(r.r1m)+pc(r.ytd)+'</tr>'; });
      var b=L.pavg; t+='<tr class="avg"><td class="c" colspan="7">단순 평균</td>'+pc(b.r1w)+pc(b.r1m)+pc(b.ytd)+'</tr></tbody></table></div></div>';
      return t+'</div></section>'; }).join('');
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
