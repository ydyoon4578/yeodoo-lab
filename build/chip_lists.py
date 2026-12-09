# 조건별 종목 리스트(lists.html) — 판정 기준은 원 논문 또는 지표 창안자가 제시한 값만 쓴다(근거 없는 경계값 금지).
# 입력: data/stocks.json(종목, 섹터, 시가총액 억$), data/sd/<T>.json(일별 종가, 고가, 저가, 거래량, Yahoo), data/bench_px.json(지수), data/short.json(FINRA 잔고 일수).
# 출력: data/chip_lists.json, lists.html(셸은 short.html 에서 가져옴 — 메뉴는 sync_nav 가 다시 씀).
import io, json, os, re, sys
import numpy as np
try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
P = lambda *a: os.path.join(ROOT, *a)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from refresh_stocks import rsi, boll, adx, sma

LAG = 5   # 전주 = 5거래일 전 판정(리스트를 주마다 보므로 그 간격)

# (이름, 쉬운 설명, 판정 기준, 근거, 표 지표 이름, 지표 열, 형식, 세기 정렬 1=큰 값 먼저/-1=작은 값 먼저, 세기 순서 문구)
#   판정은 kind 로: ("abs", 함수) = 종목 하나만 보고 / ("top", 열, 비율) = 전체 종목 중 위쪽 비율 / ("bot", 열, 비율) = 아래쪽 비율
FX = {'거래급증': '평소보다 거래량이 크게 늘었던 종목은 그 뒤 1개월에서 100일 동안 수익률이 높았다(거래량 프리미엄). 관심이 몰리면서 새 매수자가 들어오는 효과로 설명한다.', '과매수': 'RSI 70 이상은 너무 많이 오른 상태로 보고, 오름세가 쉬거나 되돌릴 수 있다는 신호로 쓰라고 제안했다. 책이 정한 기준이다. 수익률을 검증한 연구는 아니다.', '과매도': 'RSI 30 이하는 너무 많이 내린 상태로 보고, 반등할 수 있다는 신호로 쓰라고 제안했다. 책이 정한 기준이다. 수익률을 검증한 연구는 아니다.', '52주 고점 근접': '주가가 52주 고점에 가까운 종목은 그 뒤 6개월에서 12개월 수익률이 높았다. 고점 근처에서는 투자자가 새 소식을 늦게 반영해 오름세가 이어진다고 설명한다. 이 효과는 나중에 되돌려지지 않았다.', '모멘텀': '지난 3개월에서 12개월 동안 많이 오른 종목은 그 뒤 3개월에서 12개월에도 덜 오른 종목보다 월 1% 안팎 더 올랐다. 2년에서 3년 뒤에는 일부 되돌려졌다.', '단기 낙폭': '지난 1개월 수익률이 가장 낮았던 종목은 다음 달 수익률이 높았고, 가장 높았던 종목은 낮았다(1개월 반전). 짧은 기간의 과잉 반응이 되돌려진다고 설명한다.', '강한 상승추세': 'ADX 25 이상이면 추세가 강하다고 보고, +DI 가 −DI 보다 크면 그 추세를 오름세로 읽으라고 제안했다. 책이 정한 기준이다. 수익률을 검증한 연구는 아니다.', '강한 하락추세': 'ADX 25 이상이면 추세가 강하다고 보고, −DI 가 +DI 보다 크면 그 추세를 내림세로 읽으라고 제안했다. 책이 정한 기준이다. 수익률을 검증한 연구는 아니다.', '200일선 아래': '다우지수 90년 자료에서 주가가 200일 이동평균 아래에 있을 때는 위에 있을 때보다 그 뒤 수익률이 낮고 변동성이 컸다.', '골든크로스': '50일선이 200일선을 위로 뚫으면 중장기 오름세가 시작되는 신호로 본다. 책이 정한 기준이다. 수익률을 검증한 연구는 아니다.', '데드크로스': '50일선이 200일선을 아래로 뚫으면 중장기 내림세가 시작되는 신호로 본다. 책이 정한 기준이다. 수익률을 검증한 연구는 아니다.', '밴드 수축': '밴드 폭이 6개월 중 가장 좁아지면(스퀴즈) 곧 크게 움직일 수 있다는 신호로 본다. 방향은 알려주지 않는다. 책이 정한 기준이다. 수익률을 검증한 연구는 아니다.', '공매도 과밀': '공매도 잔고를 하루 거래량으로 나눈 값(잔고 일수)이 높은 종목은 그 뒤 수익률이 낮았다. 상위와 하위의 차이는 월 1% 남짓이었고, 공매도 비율 자체보다 잘 맞았다.'}

CH = [
  ("거래급증", "평소보다 거래가 크게 늘어난 종목", "이번 주 거래량이 직전 49주를 더한 50주 가운데 상위 10%(5위 안)",
   "Gervais, Kaniel, Mingelgrin (2001), The High-Volume Return Premium, Journal of Finance 56(3)",
   "평소 주간 대비", "vx", "x", 1, "평소 주간 거래량 대비 배율 높은 순", ("abs", lambda s: s.get("vrk") is not None and s["vrk"] <= 5)),
  ("과매수", "단기간에 많이 올라 숨 고르기가 나올 수 있는 종목", "RSI(14일) 70 이상",
   "Wilder (1978), New Concepts in Technical Trading Systems, Trend Research",
   "RSI", "rsi", "n", 1, "RSI 높은 순", ("abs", lambda s: s.get("rsi") is not None and s["rsi"] >= 70)),
  ("과매도", "단기간에 많이 빠져 반등 여지가 있는 종목", "RSI(14일) 30 이하",
   "Wilder (1978), New Concepts in Technical Trading Systems, Trend Research",
   "RSI", "rsi", "n", -1, "RSI 낮은 순", ("abs", lambda s: s.get("rsi") is not None and s["rsi"] <= 30)),
  ("52주 고점 근접", "1년 중 가장 높은 가격에 가까운 종목", "주가 ÷ 52주 고점 비율이 전체 종목 중 상위 30%",
   "George, Hwang (2004), The 52-Week High and Momentum Investing, Journal of Finance 59(5)",
   "52주 고점 대비", "hi52", "p", 1, "52주 고점에 가까운 순", ("top", "hi52", .30)),
  ("모멘텀", "지난 1년 동안 가장 많이 오른 종목", "12개월 수익률(최근 1개월 제외) 전체 종목 중 상위 10%",
   "Jegadeesh, Titman (1993), Returns to Buying Winners and Selling Losers, Journal of Finance 48(1)",
   "12개월(1개월 제외)", "mom", "p", 1, "12개월 수익률 높은 순", ("top", "mom", .10)),
  ("단기 낙폭", "최근 한 달 가장 많이 빠진 종목", "1개월 수익률 전체 종목 중 하위 10%",
   "Jegadeesh (1990), Evidence of Predictable Behavior of Security Returns, Journal of Finance 45(3)",
   "1개월 수익률", "m1", "p", -1, "1개월 수익률 낮은 순", ("bot", "m1", .10)),
  ("강한 상승추세", "방향이 뚜렷하게 위로 향한 종목", "ADX(14일) 25 이상이고 +DI 가 −DI 위",
   "Wilder (1978), New Concepts in Technical Trading Systems, Trend Research",
   "ADX", "adx", "n", 1, "ADX 높은 순", ("abs", lambda s: s.get("adx") is not None and s["adx"] >= 25 and s["pdi"] > s["mdi"])),
  ("강한 하락추세", "방향이 뚜렷하게 아래로 향한 종목", "ADX(14일) 25 이상이고 −DI 가 +DI 위",
   "Wilder (1978), New Concepts in Technical Trading Systems, Trend Research",
   "ADX", "adx", "n", 1, "ADX 높은 순", ("abs", lambda s: s.get("adx") is not None and s["adx"] >= 25 and s["mdi"] > s["pdi"])),
  ("200일선 아래", "장기 추세선 아래로 내려간 종목", "종가가 200일 이동평균 아래",
   "Brock, Lakonishok, LeBaron (1992), Simple Technical Trading Rules and the Stochastic Properties of Stock Returns, Journal of Finance 47(5)",
   "200일선 대비", "d200", "p", -1, "200일선 아래로 많이 빠진 순", ("abs", lambda s: s.get("d200") is not None and s["d200"] < 0)),
  ("골든크로스", "이번 주 장기 추세가 위로 돌아선 종목", "이번 주 50일선이 200일선 위로 올라섬",
   "Murphy (1999), Technical Analysis of the Financial Markets, New York Institute of Finance",
   "50일선/200일선", "gap", "p", 1, "50일선이 200일선 위로 많이 올라선 순", ("abs", lambda s: s.get("gap") is not None and s.get("gap0") is not None and s["gap"] > 0 >= s["gap0"])),
  ("데드크로스", "이번 주 장기 추세가 아래로 돌아선 종목", "이번 주 50일선이 200일선 아래로 내려감",
   "Murphy (1999), Technical Analysis of the Financial Markets, New York Institute of Finance",
   "50일선/200일선", "gap", "p", -1, "50일선이 200일선 아래로 많이 내려간 순", ("abs", lambda s: s.get("gap") is not None and s.get("gap0") is not None and s["gap"] < 0 <= s["gap0"])),
  ("밴드 수축", "가격 움직임이 좁아져 큰 방향을 기다리는 종목", "볼린저 밴드폭이 최근 6개월 가장 좁음",
   "Bollinger (2001), Bollinger on Bollinger Bands, McGraw-Hill",
   "밴드폭", "bbw", "p0", -1, "밴드폭 좁은 순", ("abs", lambda s: s.get("sqz") == 1)),
  ("공매도 과밀", "공매도가 몰려 있는 종목", "공매도 잔고 일수 전체 종목 중 상위 10%",
   "Hong, Li, Ni, Scheinkman, Yan (2016), Days to Cover and Stock Returns, NBER Working Paper 21166",
   "잔고 일수", "dtc", "d", 1, "잔고 일수 긴 순", ("top", "dtc", .10)),
]

KS = {"Information Technology": "정보기술", "Financials": "금융", "Health Care": "헬스케어", "Industrials": "산업재", "Consumer Discretionary": "경기소비재",
      "Consumer Staples": "필수소비재", "Utilities": "유틸리티", "Real Estate": "부동산", "Materials": "소재", "Communication Services": "커뮤니케이션", "Energy": "에너지"}


def r1(x, k=1):
    return None if x is None or x != x else round(float(x), k)


def series(a, dates):
    return pd.Series([np.nan if x is None else float(x) for x in a], index=dates)


def frame(sd, dates):
    """종목 하나의 날짜별 지표."""
    c = series(sd.get("pxd") or [], dates).dropna()
    if len(c) < 60: return None
    h = series(sd.get("hd") or [], dates).reindex(c.index).fillna(c); l = series(sd.get("ld") or [], dates).reindex(c.index).fillna(c)
    v = series(sd.get("vd") or [], dates).reindex(c.index)
    c, h, l, v = c.iloc[-600:], h.iloc[-600:], l.iloc[-600:], v.iloc[-600:]
    s50, s200 = sma(c, 50), sma(c, 200); _, _, _, _, bw = boll(c); ax, pdi, mdi = adx(h, l, c)
    gap = (s50 / s200 - 1) * 100
    y = c.index.str[:4]; first_i = pd.Series(range(len(c)), index=c.index).groupby(y).transform("min")
    ybase = pd.Series([c.iloc[i - 1] if i > 0 else np.nan for i in first_i], index=c.index)
    # 주간 거래량: 그날까지 5거래일 합. 같은 요일 간격(5일)으로 직전 49주와 비교 → 50주 중 순위(1 = 가장 큼)
    w = v.rolling(5, min_periods=5).sum(); vrk = pd.Series(np.nan, index=c.index); vx = pd.Series(np.nan, index=c.index)
    wv = w.values
    for i in range(len(wv) - 1, max(len(wv) - 12, 0), -1):   # 최근 며칠만 필요(오늘, 전주)
        idx = [i - 5 * j for j in range(50)]
        if idx[-1] < 0 or any(np.isnan(wv[k]) for k in idx): continue
        arr = wv[idx]; vrk.iloc[i] = 1 + (arr[1:] > arr[0]).sum(); vx.iloc[i] = arr[0] / arr[1:].mean()
    return pd.DataFrame({"c": c, "rsi": rsi(c), "adx": ax, "pdi": pdi, "mdi": mdi, "d200": (c / s200 - 1) * 100,
                         "hi52": (c / c.rolling(252, min_periods=250).max() - 1) * 100, "bbw": bw,
                         "sqz": (bw <= bw.rolling(126, min_periods=126).min() + 1e-12).astype(float).where(bw.rolling(126, min_periods=126).count() == 126),
                         "mom": (c.shift(21) / c.shift(252) - 1) * 100, "m1": (c / c.shift(21) - 1) * 100,
                         "gap": gap, "gap0": gap.shift(5), "vrk": vrk, "vx": vx,
                         "r1w": (c / c.shift(5) - 1) * 100, "r1m": (c / c.shift(21) - 1) * 100, "ytd": (c / ybase - 1) * 100})


def snap(F, d, dtc):
    if F is None or d not in F.index: return None
    s = {k: (float(v) if v == v else None) for k, v in F.loc[d].to_dict().items()}
    s["dtc"] = dtc
    return s


def judge(rows):
    """조건마다 해당 종목 목록. 비율 기준은 그날 전체 종목 안에서."""
    out = {}
    for ch in CH:
        k, kind = ch[0], ch[9]
        if kind[0] == "abs":
            out[k] = [r for r in rows if kind[1](r)]
        else:
            col, q = kind[1], kind[2]; vals = sorted(r[col] for r in rows if r.get(col) is not None)
            if not vals: out[k] = []; continue
            n = len(vals); cut = vals[int(np.ceil(n * (1 - q))) - 1] if kind[0] == "top" else vals[max(int(np.floor(n * q)) - 1, 0)]
            out[k] = [r for r in rows if r.get(col) is not None and (r[col] >= cut if kind[0] == "top" else r[col] <= cut)]
    return out


def rank(q, col, od):
    return sorted([r for r in q if r.get(col) is not None], key=lambda r: -od * r[col]) + [r for r in q if r.get(col) is None]


def build_json():
    S = json.load(io.open(P("data", "stocks.json"), encoding="utf-8")); dates = S["pxd_dates"]; AS = S["as_of"]
    B = json.load(io.open(P("data", "bench_px.json"), encoding="utf-8"))
    D0, D1 = dates[-1 - LAG], dates[-1]
    SH = {r["t"]: r.get("dtc") for r in json.load(io.open(P("data", "short.json"), encoding="utf-8"))["rows"]}
    now, prev, PX = [], [], {}
    for s in S["stocks"]:
        f = P("data", "sd", s["t"] + ".json")
        if not os.path.exists(f): continue
        F = frame(json.load(io.open(f, encoding="utf-8")), dates)
        mc = (s.get("fund") or {}).get("mc")
        base = dict(t=s["t"], name=str(s.get("name") or "").title(), sec=KS.get(s.get("sector"), s.get("sector") or ""), idx=s.get("idx") or [],
                    mc=round(mc / 10, 1) if mc else None)
        a, b = snap(F, D1, SH.get(s["t"])), snap(F, D0, SH.get(s["t"]))
        if a: now.append(dict(base, **a))
        if b: prev.append(dict(base, **b))
        if F is not None: PX[s["t"]] = F["c"]
    Jn, Jp = judge(now), judge(prev)
    spx = pd.Series(B["series"]["spx"]["px"], index=B["dates"], dtype=float).dropna()
    ndx = pd.Series(B["series"]["ndx"]["px"], index=B["dates"], dtype=float).dropna()
    d11 = list(spx.loc[:D1].index[-11:]); W0, W1 = d11[:6], d11[5:]
    RK = ("r1w", "r1m", "ytd"); cols = ("t", "name", "sec", "idx", "mc")

    def iret(x, d):
        x = x.loc[:d]
        return {"r1w": r1((x.iloc[-1] / x.iloc[-6] - 1) * 100), "r1m": r1((x.iloc[-1] / x.iloc[-22] - 1) * 100),
                "ytd": r1((x.iloc[-1] / x[x.index < d[:4]].iloc[-1] - 1) * 100)}

    def rel(r, ib):
        return {k: r1(r[k] - ib[k]) if r.get(k) is not None and ib.get(k) is not None else None for k in RK}

    def avg(L):
        return {k: r1(np.mean([r[k] for r in L if r.get(k) is not None])) if any(r.get(k) is not None for r in L) else None for k in RK}

    def ew(ts, dd):
        m = pd.DataFrame({t: PX[t] for t in ts if t in PX}).reindex(dd).ffill()
        if m.empty: return None
        m = m / m.iloc[0]; return [r1((x - 1) * 100, 2) for x in m.mean(axis=1)]

    def seg(x, dd):
        x = x.reindex(dd).ffill(); return [r1((v / x.iloc[0] - 1) * 100, 2) for v in x]

    RET = {"SPX": iret(spx, D1), "NDX": iret(ndx, D1)}; RET0 = {"SPX": iret(spx, D0), "NDX": iret(ndx, D0)}
    raw = lambda r: {k: r1(r.get(k)) for k in RK}
    out, skipped = [], []
    for k, desc, rule, src, mn, col, fm, od, otx, _ in CH:
        qn, qp = rank(Jn[k], col, od), rank(Jp[k], col, od)
        if len(qn) < 10 or len(qp) < 10: skipped.append((k, len(qp), len(qn))); continue   # 10종목이 안 되는 포트는 뺀다
        tn, tp = qn[:10], qp[:10]
        rp = {r["t"]: i + 1 for i, r in enumerate(tp)}; rn = {r["t"]: i + 1 for i, r in enumerate(tn)}
        top = [{x: r.get(x) for x in cols} | {"v": r1(r.get(col), 2 if fm == "x" else 1), "pr": rp.get(r["t"])} | raw(r) for r in tn]
        pv = [{x: r.get(x) for x in cols} | {"v": r1(r.get(col), 2 if fm == "x" else 1), "nr": rn.get(r["t"])} | raw(r) for r in tp]
        out.append({"k": k, "desc": desc, "rule": rule, "src": src, "fx": FX[k], "mname": mn, "fmt": fm, "n": len(qn), "n_prev": len(qp), "ord": otx,
                    "top": top, "prev": pv, "avg": avg(top), "pavg": avg(pv),
                    "w0": ew([r["t"] for r in tp], W0), "w1": ew([r["t"] for r in tn], W1)})
    U = {"n": len(now), "ret": RET, "ret_prev": RET0, "lists": out,
         "skipped": [{"k": k, "n_prev": a, "n": b} for k, a, b in skipped],
         "ix": {u_: {"w0": seg(x, W0), "w1": seg(x, W1)} for u_, x in (("SPX", spx), ("NDX", ndx))}}
    J = {"as_of": AS, "prev_as_of": D0, "dates": d11, "U": U,
         "note": "판정 기준은 원 논문 또는 지표 창안자가 제시한 값. 비율 기준(상위 10%, 30%)은 그날 S&P 500, 나스닥 100 전체 종목 안에서. 종목 수익률은 원래 값(%), 화면이 고른 지수(S&P 500 또는 나스닥 100)로 %p 를 뺀다. 가격 Yahoo(data/sd), 잔고 일수 FINRA(data/short.json)."}
    json.dump(J, io.open(P("data", "chip_lists.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("빠진 조건(10종목 미만)", skipped)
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
  .cl tr.ixr td{color:var(--muted);font-size:.78rem}
  .src{font-size:.8rem;color:var(--ink-2);margin:-2px 0 8px 2px;line-height:1.5} .cl tr.fxr td{border-top:0;padding-top:0} .cl tr.fxr td.srcs{color:var(--muted)} .cl td.srcs{font-size:.76rem;color:var(--ink-2);white-space:normal} .skp{font-size:.8rem;color:var(--muted);margin:6px 2px} .cl td.ixc{font-size:.76rem;color:var(--ink-2)}
  .chw{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:12px;align-items:center}
  .lg2 table{border-collapse:collapse;font-size:.74rem} .lg2 th,.lg2 td{padding:2.5px 4px;text-align:right;white-space:nowrap;border-bottom:1px solid var(--line-soft)}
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
  <div class="utab" id="utab"><button data-u="SPX">S&amp;P 500</button><button data-u="NDX">나스닥 100</button></div>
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
    var W=1180,H=560,L=46,R=10,T=26,B=22,GAP=26, ls=U.lists.map(function(x,i){ return {k:x.k,w0:x.w0,w1:x.w1,c:PAL[i%PAL.length]}; });
    ls.push({k:IXN[cu],w0:U.ix[cu].w0,w1:U.ix[cu].w1,c:'var(--ink)',ix:1});
    var all=[]; ls.forEach(function(s){ (s.w0||[]).concat(s.w1||[]).forEach(function(v){ if(v!=null) all.push(Math.abs(v)); }); });
    // 축: 위아래를 자료 범위에 맞춰 따로 잡는다(0 은 항상 포함, 눈금 간격 일정, 6칸 안쪽)
    var vs=[]; ls.forEach(function(s){ (s.w0||[]).concat(s.w1||[]).forEach(function(v){ if(v!=null) vs.push(v); }); });
    var vmax=Math.max(0,Math.max.apply(null,vs)), vmin=Math.min(0,Math.min.apply(null,vs));
    var st=[.5,1,2,2.5,5,10,20,25,50].find(function(x){ return Math.ceil(vmax/x)+Math.ceil(-vmin/x)<=6; })||100, KH=Math.max(1,Math.ceil(vmax/st)), KL=Math.max(1,Math.ceil(-vmin/st));
    var pw=(W-L-R-GAP)/2, X0=function(i){return L+pw*i/5;}, X1=function(i){return L+pw+GAP+pw*i/5;}, Y=function(v){return T+(H-T-B)*(KH*st-v)/((KH+KL)*st);};
    var g='<svg viewBox="0 0 '+W+' '+H+'" role="img" aria-label="2주 누적 수익률">';
    [[L,L+pw,'앞 주: 전주 상위 10 ('+dates[0].slice(5)+' → '+dates[5].slice(5)+')'],[L+pw+GAP,W-R,'뒤 주: 이번 주 상위 10 ('+dates[5].slice(5)+' → '+dates[10].slice(5)+')']].forEach(function(p){
      g+='<text x="'+p[0]+'" y="14" font-size="12" font-weight="700" fill="var(--ink-2)">'+esc(p[2])+'</text>';
      for(var k=-KL;k<=KH;k++){ var y=Y(k*st); g+='<line x1="'+p[0]+'" x2="'+p[1]+'" y1="'+y+'" y2="'+y+'" stroke="var(--line)" stroke-width="'+(k?0.6:1.3)+'"/>'; } });
    for(var k=-KL;k<=KH;k++) g+='<text x="'+(L-5)+'" y="'+(Y(k*st)+3.5)+'" font-size="11" text-anchor="end" fill="var(--muted)">'+(k>0?'+':'')+(k*st)+'%</text>';
    for(var i=0;i<6;i++){ g+='<text x="'+X0(i)+'" y="'+(H-5)+'" font-size="10" text-anchor="middle" fill="var(--muted)">'+esc(dates[i].slice(5))+'</text>'+(i?'<text x="'+X1(i)+'" y="'+(H-5)+'" font-size="10" text-anchor="middle" fill="var(--muted)">'+esc(dates[5+i].slice(5))+'</text>':''); }
    function pl(a,X,c,w,da){ if(!a) return ''; var pts=a.map(function(v,i){ return v==null?null:X(i).toFixed(1)+','+Y(v).toFixed(1); }).filter(Boolean); return '<polyline fill="none" stroke="'+c+'" stroke-width="'+w+'"'+(da?' stroke-dasharray="'+da+'"':'')+' points="'+pts.join(' ')+'"/>'; }
    ls.forEach(function(s){ var w=s.ix?2.2:1.6, da=s.ix?'6 4':''; g+=pl(s.w0,X0,s.c,w,da)+pl(s.w1,X1,s.c,w,da); });
    g+='</svg>';
    var last=function(a){ return a&&a[a.length-1]!=null?a[a.length-1]:null; }, sp=U.ix[cu];
    var rows=ls.slice().sort(function(a,b){ return (last(b.w1)||-99)-(last(a.w1)||-99); });
    var lg='<div class="lg2"><table><thead><tr><th class="l"></th><th>앞 주</th><th>지수 대비</th><th>뒤 주</th><th>지수 대비</th></tr></thead><tbody>';
    rows.forEach(function(s){ var a=last(s.w0), b=last(s.w1), ra=s.ix?null:a-last(sp.w0), rb=s.ix?null:b-last(sp.w1);
      lg+='<tr'+(s.ix?' class="ixl"':'')+'><td class="l"><i style="border-color:'+s.c+(s.ix?';border-top-style:dashed':'')+'"></i>'+esc(s.k)+'</td><td>'+pct(a)+'</td><td class="'+(ra>0?'g':ra<0?'r':'')+'">'+(ra==null?'':(ra>0?'+':'')+ra.toFixed(1)+'%p')+'</td><td><b>'+pct(b)+'</b></td><td class="'+(rb>0?'g':rb<0?'r':'')+'">'+(rb==null?'':(rb>0?'+':'')+rb.toFixed(1)+'%p')+'</td></tr>'; });
    return '<div class="chw">'+g+lg+'</tbody></table></div></div>';
  }
  var D=null, cu='SPX', IXN={SPX:'S&P 500',NDX:'나스닥 100'};
  function dp(a,b){ return a==null||b==null?null:a-b; }
  function mv(r,i){ if(!r.pr) return '<span class="bg in">편입</span>'; var x=r.pr-i-1; return x>0?'<span class="mv g">▲'+x+'</span>':x<0?'<span class="mv r">▼'+(-x)+'</span>':'<span class="mv" style="color:var(--muted)">-</span>'; }
  function mv0(r,i){ if(!r.nr) return '<span class="bg out">편출</span>'; var x=i+1-r.nr; return x>0?'<span class="mv g">▲'+x+'</span>':x<0?'<span class="mv r">▼'+(-x)+'</span>':'<span class="mv" style="color:var(--muted)">-</span>'; }
  var CG='<colgroup><col style="width:4.5%"><col style="width:6.5%"><col style="width:6.5%"><col style="width:22%"><col style="width:10%"><col style="width:11%"><col style="width:8%"><col style="width:11%"><col style="width:6.8%"><col style="width:6.8%"><col style="width:6.9%"></colgroup>';
  function table(L,rows,av,title,ib,isPrev){
    var t='<div class="tt">'+title+'</div><div class="tw"><table class="cl fx">'+CG+'<thead><tr><th class="c">순위</th><th class="c">변동</th><th class="l">티커</th><th class="l">종목명</th><th class="c">섹터</th><th class="c">지수</th><th>시가총액</th><th>'+esc(L.mname)+'</th><th>1주</th><th>1개월</th><th>연초 이후</th></tr></thead><tbody>';
    rows.forEach(function(r,i){ t+='<tr'+(isPrev&&!r.nr?' class="out"':'')+'><td class="c">'+(i+1)+'</td><td class="c">'+(isPrev?mv0(r,i):mv(r,i))+'</td><td class="l"><a href="stocks.html#t='+encodeURIComponent(r.t)+'"><b>'+esc(r.t)+'</b></a></td><td class="l nm">'+esc(r.name)+'</td><td class="c">'+esc(r.sec)+'</td><td class="c ixc">'+ix(r.idx)+'</td>'+
      '<td class="num">'+(r.mc==null?'-':Math.round(r.mc).toLocaleString())+'</td><td class="num"><b>'+fv(r.v,L.fmt)+'</b></td>'+pp(dp(r.r1w,ib.r1w))+pp(dp(r.r1m,ib.r1m))+pp(dp(r.ytd,ib.ytd))+'</tr>'; });
    return t+'<tr class="avg"><td class="c" colspan="8">단순 평균 ('+esc(IXN[cu])+' 대비 %p)</td>'+pp(dp(av.r1w,ib.r1w))+pp(dp(av.r1m,ib.r1m))+pp(dp(av.ytd,ib.ytd))+'</tr><tr class="ixr"><td class="c" colspan="8">'+esc(IXN[cu])+' 수익률</td><td class="num">'+pct(ib.r1w)+'</td><td class="num">'+pct(ib.r1m)+'</td><td class="num">'+pct(ib.ytd)+'</td></tr></tbody></table></div>';
  }
  function draw(){
    var U=D.U, R1=U.ret[cu];
    Array.prototype.forEach.call(document.querySelectorAll('#utab button'),function(b){ b.classList.toggle('on',b.getAttribute('data-u')===cu); });
    $('sub').innerHTML='기준일 '+esc(D.as_of)+' 장 마감, 전주 '+esc(D.prev_as_of)+', S&amp;P 500, 나스닥 100 구성종목 '+U.n+'개, 조건별 세기 상위 10종목, 수익률은 '+esc(IXN[cu])+' 대비 %p';
    var h='<div class="chbox"><div class="ct">조건별 상위 10 (동일가중) 주간 수익률과 '+esc(IXN[cu])+', 주마다 0% 에서 시작</div>'+chart(U,D.dates)+'</div>';
    h+='<div class="tw" style="margin-top:10px"><table class="cl"><thead><tr><th class="l">조건</th><th class="l">쉬운 설명</th><th class="l">판정 기준</th><th>해당 종목</th><th>상위 10 1주</th><th>상위 10 1개월</th></tr></thead><tbody>';
    U.lists.forEach(function(L){ h+='<tr><td class="l"><a href="#c-'+esc(L.k)+'"><b>'+esc(L.k)+'</b></a></td><td class="l">'+esc(L.desc)+'</td><td class="l">'+esc(L.rule)+'</td><td class="num">'+L.n_prev+' → '+L.n+'</td>'+pp(dp(L.avg.r1w,R1.r1w))+pp(dp(L.avg.r1m,R1.r1m))+'</tr><tr class="fxr"><td></td><td class="l srcs" colspan="6"><b>근거</b> '+esc(L.src)+'<br>'+esc(L.fx)+'</td></tr>'; });
    if(U.skipped&&U.skipped.length) h+='</tbody></table></div><p class="skp">해당 종목이 10개가 안 돼 뺀 조건: '+U.skipped.map(function(x){return esc(x.k)+' ('+x.n_prev+' → '+x.n+')';}).join(', ')+'</p>'; else h+='</tbody></table></div>';
    $('top1').innerHTML=h;
    $('lists').innerHTML=U.lists.map(function(L){
      var nin=L.top.filter(function(r){return !r.pr;}).length;
      return '<section class="sec" id="c-'+esc(L.k)+'"><h2>'+esc(L.k)+'<span>'+esc(L.desc)+'</span></h2><div class="rule"><span><b>판정 기준</b>&nbsp; '+esc(L.rule)+'</span><em>'+esc(L.ord)+', 해당 '+L.n_prev+' → '+L.n+'종목, 편입 '+nin+'</em></div><div class="src"><b>근거</b> '+esc(L.src)+'<br>'+esc(L.fx)+'</div>'+
        table(L,L.top,L.avg,'이번 주 상위 10 ('+esc(D.as_of)+')',U.ret[cu],false)+table(L,L.prev,L.pavg,'전주 상위 10 ('+esc(D.prev_as_of)+')',U.ret_prev[cu],true)+'</section>'; }).join('');
  }
  $('pbtn').onclick=function(){ var r=document.documentElement, th=r.getAttribute('data-theme'), tt=document.title;
    r.setAttribute('data-theme','light'); document.title='여두_조건별_종목리스트_'+IXN[cu].replace(/ /g,'')+'_'+(D?D.as_of:'');
    setTimeout(function(){ window.print(); document.title=tt; if(th) r.setAttribute('data-theme',th); else r.removeAttribute('data-theme'); },50); };
  function fromHash(){ var m=/u=(spx|ndx)/i.exec(location.hash); cu=m?m[1].toUpperCase():'SPX'; }
  Array.prototype.forEach.call(document.querySelectorAll('#utab button'),function(b){ b.onclick=function(){ location.hash='u='+b.getAttribute('data-u').toLowerCase(); }; });
  window.addEventListener('hashchange',function(){ var o=cu; fromHash(); if(D&&o!==cu) draw(); });
  fromHash();
  fetch('data/chip_lists.json',{cache:'no-cache'}).then(function(r){ if(!r.ok) throw new Error(r.status); return r.json(); }).then(function(d){ D=d; draw(); })
    .catch(function(e){ $('sub').textContent='자료를 불러오지 못했습니다 ('+(e&&e.message)+')'; });
})();
</script>
"""


def build_html():
    src = io.open(P("short.html"), encoding="utf-8").read()
    head = src[:src.index("<!-- NAVCSS:END -->") + len("<!-- NAVCSS:END -->")]
    desc = "여두 전략 랩 — 기술적 조건(거래급증, 과매수, 과매도, 52주 고점, 모멘텀 등, 근거 논문 기준)별 S&amp;P 500, 나스닥 100 세기 상위 10종목 리스트와 1주, 1개월, 3개월 수익률."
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
