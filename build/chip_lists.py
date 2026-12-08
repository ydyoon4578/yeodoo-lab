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
    cols = ("t", "name", "sec", "mc")
    RK = ("r1w", "r1m", "ytd")
    IX = {"SPX": ("S&P 500", spx), "NDX": ("나스닥 100", pd.Series(B["series"]["ndx"]["px"], index=B["dates"], dtype=float).dropna())}
    d21 = list(spx.loc[:D1].index[-22:]); d11 = d21[-11:]   # 2주 = 기준점 + 10거래일

    def iret(x, d):
        x = x.loc[:d]
        return {"r1w": r1((x.iloc[-1] / x.iloc[-6] - 1) * 100), "r1m": r1((x.iloc[-1] / x.iloc[-22] - 1) * 100),
                "ytd": r1((x.iloc[-1] / x[x.index < d[:4]].iloc[-1] - 1) * 100)}

    def rel(r, ib):   # 종목 수익률 − 같은 날 지수 수익률(%p)
        return {k: r1(r[k] - ib[k]) if r.get(k) is not None and ib.get(k) is not None else None for k in RK}

    def avg(L):
        return {k: r1(np.mean([r[k] for r in L if r.get(k) is not None])) if any(r.get(k) is not None for r in L) else None for k in RK}

    def ew(ts, dd):   # 동일가중, 구간 첫날 = 0%
        m = pd.DataFrame({t: PX[t] for t in ts if t in PX}).reindex(dd).ffill()
        if m.empty: return None
        m = m / m.iloc[0]; return [r1((x - 1) * 100, 2) for x in m.mean(axis=1)]

    def seg(x, dd):
        x = x.reindex(dd).ffill(); return [r1((v / x.iloc[0] - 1) * 100, 2) for v in x]
    W0, W1 = d11[:6], d11[5:]   # 앞 주(전주 상위 10) / 뒤 주(이번 주 상위 10)

    U = {}
    ib, uname = IX["SPX"][1], "S&P 500"        # %p 기준 = S&P 500
    i1, i0 = iret(ib, D1), iret(ib, D0)
    out = []
    for k, desc, rule, mn, col, fm in CH:
        qn, qp = rank(now, k), rank(prev, k)
        if len(qn) < 10 or len(qp) < 10: continue        # 10종목이 안 되는 포트는 뺀다
        tn, tp = qn[:10], qp[:10]
        rp = {r["t"]: i + 1 for i, r in enumerate(tp)}; rn = {r["t"]: i + 1 for i, r in enumerate(tn)}
        top = [{x: r.get(x) for x in cols} | {"idx": r.get("idx"), "v": r.get(col), "pr": rp.get(r["t"])} | rel(r, i1) for r in tn]
        pv = [{x: r.get(x) for x in cols} | {"idx": r.get("idx"), "v": r.get(col), "nr": rn.get(r["t"])} | rel(r, i0) for r in tp]
        out.append({"k": k, "desc": desc, "rule": rule, "mname": mn, "fmt": fm, "n": len(qn), "n_prev": len(qp), "ord": ORD[k][2],
                    "top": top, "prev": pv, "avg": avg(top), "pavg": avg(pv),
                    "w0": ew([r["t"] for r in tp], W0), "w1": ew([r["t"] for r in tn], W1)})
    U = {"name": uname, "n": len(now), "ret": i1, "ret_prev": i0, "lists": out,
         "ix": {nm_: {"w0": seg(x, W0), "w1": seg(x, W1)} for nm_, x in (("S&P 500", IX["SPX"][1]), ("나스닥 100", IX["NDX"][1]))}}
    J = {"as_of": AS, "prev_as_of": D0, "d0": d11[0], "dates": d11, "U": U,
         "note": "오늘 칩은 stocks.json 판정, 1주 전 칩은 같은 함수(refresh_stocks.flags)로 5거래일 전 종가까지 다시 판정. 지수별 구성종목 안에서 순위. 수익률은 같은 날 지수 대비 %p. 가격 Yahoo(data/sd)."}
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
  .tt{font-size:.84rem;font-weight:700;margin:8px 0 3px}
  .utab{display:flex;gap:6px;margin:0 0 12px} .utab button{font:inherit;font-size:.88rem;padding:6px 16px;border:1px solid var(--line);background:var(--panel);color:var(--ink-2);cursor:pointer}
  .utab button.on{border-color:var(--accent);color:var(--ink);font-weight:700;box-shadow:inset 0 -2px 0 var(--accent)}
  .cl tr.ixr td{color:var(--muted);font-size:.78rem} .cl td.ixc{font-size:.76rem;color:var(--ink-2)}
  .chw{display:grid;grid-template-columns:1fr 300px;gap:12px;align-items:center}
  .lg2 table{border-collapse:collapse;width:100%;font-size:.78rem} .lg2 th,.lg2 td{padding:2.5px 5px;text-align:right;white-space:nowrap;border-bottom:1px solid var(--line-soft)}
  .lg2 th{color:var(--muted);font-weight:700;font-size:.72rem} .lg2 .l{text-align:left} .lg2 tr.ixl td{font-weight:700}
  .lg2 i{display:inline-block;width:14px;height:0;border-top:2.5px solid;vertical-align:middle;margin-right:5px}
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
    .sec{margin-bottom:14px} #top1{break-after:page} #lists .sec{break-after:page} #lists .sec:last-child{break-after:auto} .utab{display:none} .tw{margin-bottom:4px} table.cl{font-size:8.6pt} .sec{break-inside:auto!important;page-break-inside:auto!important} body{zoom:.8} .sec h2{margin-bottom:3px} .rule{padding:3px 8px;margin-bottom:4px}  table.cl{font-size:9pt}
  }
</style>"""

MAIN = """<main id="main">
<div class="wrap">
  <header class="pghead">
    <div><h1>조건별 종목 리스트</h1><p class="sub" id="sub">불러오는 중…</p></div>
    <button class="pbtn" id="pbtn">PDF로 저장</button>
  </header>
  <section id="top1"></section>
  <div id="lists"></div>
</div>
</main>
<script>
(function(){
  function $(i){ return document.getElementById(i); }
  function esc(s){ return String(s==null?'':s).replace(/[&<>"']/g,function(c){ return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]; }); }
  function pp(x){ if(x==null) return '<td class="num">-</td>'; return '<td class="num '+(x>0?'g':x<0?'r':'')+'">'+(x>0?'+':'')+x.toFixed(1)+'</td>'; }
  function ix(a){ return (a||[]).slice().sort(function(x,y){return x==='SPX'?-1:y==='SPX'?1:0;}).map(function(x){ return x==='SPX'?'S&amp;P':x==='NDX'?'나스닥':esc(x); }).join(', '); }
  function pct(x){ return x==null?'-':(x>0?'+':'')+x.toFixed(1)+'%'; }
  function fv(v,f){ if(v==null) return '-'; if(f==='x') return v.toFixed(1)+'배'; if(f==='n') return v.toFixed(0); if(f==='pp') return (v>0?'+':'')+v.toFixed(1)+'%p'; if(f==='d') return v.toFixed(1)+'일'; if(f==='p0') return v.toFixed(1)+'%'; return (v>0?'+':'')+v.toFixed(1)+'%'; }
  var PAL=['#1f5fa8','#d0453f','#1a8f4c','#8e44ad','#e67e22','#16a2b8','#b5179e','#6b8e23','#795548','#c9a227','#2c3e50','#ff6f91','#00897b'];
  function chart(U,dates){
    var W=1180,H=340,L=46,R=10,T=26,B=22,GAP=26, ls=U.lists.map(function(x,i){ return {k:x.k,w0:x.w0,w1:x.w1,c:PAL[i%PAL.length]}; });
    var IXC={'S&P 500':'var(--ink)','나스닥 100':'#8a6d00'}; Object.keys(U.ix).forEach(function(k){ ls.push({k:k,w0:U.ix[k].w0,w1:U.ix[k].w1,c:IXC[k]||'#666',ix:1}); });
    var all=[]; ls.forEach(function(s){ (s.w0||[]).concat(s.w1||[]).forEach(function(v){ if(v!=null) all.push(Math.abs(v)); }); });
    var m=Math.max(.5,Math.max.apply(null,all))*1.06, st=[.5,1,2,2.5,5,10,20,25,50].find(function(x){return 2*x>=m;})||100;
    var pw=(W-L-R-GAP)/2, X0=function(i){return L+pw*i/5;}, X1=function(i){return L+pw+GAP+pw*i/5;}, Y=function(v){return T+(H-T-B)*(2*st-v)/(4*st);};
    var g='<svg viewBox="0 0 '+W+' '+H+'" role="img" aria-label="2주 누적 수익률">';
    [[L,L+pw,'앞 주: 전주 상위 10 ('+dates[0].slice(5)+' → '+dates[5].slice(5)+')'],[L+pw+GAP,W-R,'뒤 주: 이번 주 상위 10 ('+dates[5].slice(5)+' → '+dates[10].slice(5)+')']].forEach(function(p){
      g+='<text x="'+p[0]+'" y="14" font-size="12" font-weight="700" fill="var(--ink-2)">'+esc(p[2])+'</text>';
      for(var k=-2;k<=2;k++){ var y=Y(k*st); g+='<line x1="'+p[0]+'" x2="'+p[1]+'" y1="'+y+'" y2="'+y+'" stroke="var(--line)" stroke-width="'+(k?0.6:1.3)+'"/>'; } });
    for(var k=-2;k<=2;k++) g+='<text x="'+(L-5)+'" y="'+(Y(k*st)+3.5)+'" font-size="11" text-anchor="end" fill="var(--muted)">'+(k>0?'+':'')+(k*st)+'%</text>';
    for(var i=0;i<6;i++){ g+='<text x="'+X0(i)+'" y="'+(H-5)+'" font-size="10" text-anchor="middle" fill="var(--muted)">'+esc(dates[i].slice(5))+'</text>'+(i?'<text x="'+X1(i)+'" y="'+(H-5)+'" font-size="10" text-anchor="middle" fill="var(--muted)">'+esc(dates[5+i].slice(5))+'</text>':''); }
    function pl(a,X,c,w,da){ if(!a) return ''; var pts=a.map(function(v,i){ return v==null?null:X(i).toFixed(1)+','+Y(v).toFixed(1); }).filter(Boolean); return '<polyline fill="none" stroke="'+c+'" stroke-width="'+w+'"'+(da?' stroke-dasharray="'+da+'"':'')+' points="'+pts.join(' ')+'"/>'; }
    ls.forEach(function(s){ var w=s.ix?2.2:1.6, da=s.ix?'6 4':''; g+=pl(s.w0,X0,s.c,w,da)+pl(s.w1,X1,s.c,w,da); });
    g+='</svg>';
    var last=function(a){ return a&&a[a.length-1]!=null?a[a.length-1]:null; }, sp=U.ix['S&P 500'];
    var rows=ls.slice().sort(function(a,b){ return (last(b.w1)||-99)-(last(a.w1)||-99); });
    var lg='<div class="lg2"><table><thead><tr><th class="l"></th><th>앞 주</th><th>S&amp;P 대비</th><th>뒤 주</th><th>S&amp;P 대비</th></tr></thead><tbody>';
    rows.forEach(function(s){ var a=last(s.w0), b=last(s.w1), ra=s.ix?null:a-last(sp.w0), rb=s.ix?null:b-last(sp.w1);
      lg+='<tr'+(s.ix?' class="ixl"':'')+'><td class="l"><i style="border-color:'+s.c+(s.ix?';border-top-style:dashed':'')+'"></i>'+esc(s.k)+'</td><td>'+pct(a)+'</td><td class="'+(ra>0?'g':ra<0?'r':'')+'">'+(ra==null?'':(ra>0?'+':'')+ra.toFixed(1)+'%p')+'</td><td><b>'+pct(b)+'</b></td><td class="'+(rb>0?'g':rb<0?'r':'')+'">'+(rb==null?'':(rb>0?'+':'')+rb.toFixed(1)+'%p')+'</td></tr>'; });
    return '<div class="chw">'+g+lg+'</tbody></table></div></div>';
  }
  var D=null, cu='SPX';
  function mv(r,i){ if(!r.pr) return '<span class="bg in">편입</span>'; var x=r.pr-i-1; return x>0?'<span class="mv g">▲'+x+'</span>':x<0?'<span class="mv r">▼'+(-x)+'</span>':'<span class="mv" style="color:var(--muted)">-</span>'; }
  function mv0(r,i){ if(!r.nr) return '<span class="bg out">편출</span>'; var x=i+1-r.nr; return x>0?'<span class="mv g">▲'+x+'</span>':x<0?'<span class="mv r">▼'+(-x)+'</span>':'<span class="mv" style="color:var(--muted)">-</span>'; }
  var CG='<colgroup><col style="width:4.5%"><col style="width:6.5%"><col style="width:6.5%"><col style="width:22%"><col style="width:10%"><col style="width:11%"><col style="width:8%"><col style="width:11%"><col style="width:6.8%"><col style="width:6.8%"><col style="width:6.9%"></colgroup>';
  function table(L,rows,av,title,ib,isPrev){
    var t='<div class="tt">'+title+'</div><div class="tw"><table class="cl fx">'+CG+'<thead><tr><th class="c">순위</th><th class="c">변동</th><th class="l">티커</th><th class="l">종목명</th><th class="c">섹터</th><th class="c">지수</th><th>시가총액</th><th>'+esc(L.mname)+'</th><th>1주</th><th>1개월</th><th>연초 이후</th></tr></thead><tbody>';
    rows.forEach(function(r,i){ t+='<tr'+(isPrev&&!r.nr?' class="out"':'')+'><td class="c">'+(i+1)+'</td><td class="c">'+(isPrev?mv0(r,i):mv(r,i))+'</td><td class="l"><a href="stocks.html#t='+encodeURIComponent(r.t)+'"><b>'+esc(r.t)+'</b></a></td><td class="l nm">'+esc(r.name)+'</td><td class="c">'+esc(r.sec)+'</td><td class="c ixc">'+ix(r.idx)+'</td>'+
      '<td class="num">'+(r.mc==null?'-':Math.round(r.mc).toLocaleString())+'</td><td class="num"><b>'+fv(r.v,L.fmt)+'</b></td>'+pp(r.r1w)+pp(r.r1m)+pp(r.ytd)+'</tr>'; });
    return t+'<tr class="avg"><td class="c" colspan="8">단순 평균 (S&amp;P 500 대비 %p)</td>'+pp(av.r1w)+pp(av.r1m)+pp(av.ytd)+'</tr><tr class="ixr"><td class="c" colspan="8">'+'S&amp;P 500 수익률</td><td class="num">'+pct(ib.r1w)+'</td><td class="num">'+pct(ib.r1m)+'</td><td class="num">'+pct(ib.ytd)+'</td></tr></tbody></table></div>';
  }
  function draw(){
    var U=D.U;
    $('sub').innerHTML='기준일 '+esc(D.as_of)+' 장 마감, 전주 '+esc(D.prev_as_of)+', S&amp;P 500, 나스닥 100 구성종목 '+U.n+'개, 조건별 세기 상위 10종목, 수익률은 S&amp;P 500 대비 %p';
    var h='<div class="chbox"><div class="ct">조건별 상위 10 (동일가중) 주간 수익률, 주마다 0% 에서 시작</div>'+chart(U,D.dates)+'</div>';
    h+='<div class="tw" style="margin-top:10px"><table class="cl"><thead><tr><th class="l">조건</th><th class="l">쉬운 설명</th><th class="l">판정 기준</th><th>해당 종목</th><th class="l">세기 순서</th><th>상위 10 1주</th><th>상위 10 1개월</th></tr></thead><tbody>';
    U.lists.forEach(function(L){ h+='<tr><td class="l"><a href="#c-'+esc(L.k)+'"><b>'+esc(L.k)+'</b></a></td><td class="l">'+esc(L.desc)+'</td><td class="l">'+esc(L.rule)+'</td><td class="num">'+L.n_prev+' → '+L.n+'</td><td class="l">'+esc(L.ord)+'</td>'+pp(L.avg.r1w)+pp(L.avg.r1m)+'</tr>'; });
    $('top1').innerHTML=h+'</tbody></table></div>';
    $('lists').innerHTML=U.lists.map(function(L){
      var nin=L.top.filter(function(r){return !r.pr;}).length;
      return '<section class="sec" id="c-'+esc(L.k)+'"><h2>'+esc(L.k)+'<span>'+esc(L.desc)+'</span></h2><div class="rule"><span><b>판정 기준</b>&nbsp; '+esc(L.rule)+'</span><em>'+esc(L.ord)+', 해당 '+L.n_prev+' → '+L.n+'종목, 편입 '+nin+'</em></div>'+
        table(L,L.top,L.avg,'이번 주 상위 10 ('+esc(D.as_of)+')',U.ret,false)+table(L,L.prev,L.pavg,'전주 상위 10 ('+esc(D.prev_as_of)+')',U.ret_prev,true)+'</section>'; }).join('');
  }
  $('pbtn').onclick=function(){ var r=document.documentElement, th=r.getAttribute('data-theme'), tt=document.title;
    r.setAttribute('data-theme','light'); document.title='여두_조건별_종목리스트_'+(D?D.as_of:'');
    setTimeout(function(){ window.print(); document.title=tt; if(th) r.setAttribute('data-theme',th); else r.removeAttribute('data-theme'); },50); };
  fetch('data/chip_lists.json',{cache:'no-cache'}).then(function(r){ if(!r.ok) throw new Error(r.status); return r.json(); }).then(function(d){ D=d; draw(); })
    .catch(function(e){ $('sub').textContent='자료를 불러오지 못했습니다 ('+(e&&e.message)+')'; });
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
    print("chip_lists", J["as_of"], [(L["k"], L["n"]) for L in J["U"]["lists"]])
