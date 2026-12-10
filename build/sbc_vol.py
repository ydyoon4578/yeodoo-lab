# -*- coding: utf-8 -*-
"""2026-12-10 사용자 «Switch to volatility»: 나스닥 주식 보상 하락 방어 재료 = 나스닥 100 TR 21거래일 실현 변동성(연율)과 앞 12개 판단 월말 값 평균.
판단 월말 변동성 > 평균이면 다음 달 나스닥 100 ETF(QQQM). 사내 DB public.price_index XNDX INDEX 일간 종가 → data/sbc/ndx_vol.json
사용: venv_fr python build/sbc_vol.py   (매달 ops/strat_month/run.py 가 돌림)"""
import os, sys, json
import numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, r"C:\Projects\Yeouido\strategy"); from _common import conn  # noqa: E402
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "sbc", "ndx_vol.json")


def series(upto=None):
    q = pd.read_sql("select dt, px_last from public.price_index where bb_ticker='XNDX INDEX' and dt >= '2018-01-01' order by dt", conn())
    q["dt"] = pd.to_datetime(q.dt); s = q.set_index("dt").px_last.dropna(); s = s[s.index.dayofweek < 5]
    if upto: s = s[s.index <= pd.Timestamp(upto)]
    rv = s.pct_change().rolling(21).std() * 252 ** .5 * 100
    me = list(rv.groupby(rv.index.to_period("M")).tail(1).index)
    return s, rv, me


def state(d):
    """판단일 d(그날까지 자료) 기준: 변동성, 앞 12개 월말 평균, 켜짐."""
    s, rv, me = series(d); last = rv.index[-1]
    prev = [x for x in me if x.to_period("M") < last.to_period("M")][-12:]
    a = float(np.mean([rv[x] for x in prev])); v = float(rv.iloc[-1])
    return {"date": last.strftime("%Y-%m-%d"), "rv": round(v, 2), "avg12": round(a, 2), "on": v > a}


if __name__ == "__main__":
    s, rv, me = series(); last = rv.index[-1]
    full = [d for d in me if d.to_period("M") < last.to_period("M") or last == d and last.is_month_end]
    avg = {d: float(np.mean([rv[x] for x in me[k - 12:k]])) for k, d in enumerate(me) if k >= 12}
    full = [d for d in full if d >= pd.Timestamp("2020-06-01") and d in avg]
    lp = [x for x in me if x.to_period("M") < last.to_period("M")][-12:]
    J = {"source": "사내 DB public.price_index XNDX Index(나스닥 100 TR, 블룸버그 PX_LAST) 일간 수익률, 21거래일 표준편차 × √252",
         "m": [d.strftime("%Y-%m") for d in full], "d": [d.strftime("%Y-%m-%d") for d in full],
         "rv": [round(float(rv[d]), 2) for d in full], "avg": [round(avg[d], 2) for d in full],
         "last": {"d": last.strftime("%Y-%m-%d"), "rv": round(float(rv.iloc[-1]), 2), "avg": round(float(np.mean([rv[x] for x in lp])), 2)}}
    json.dump(J, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("저장", OUT, J["m"][0], "~", J["m"][-1], "최신", J["last"], "11월말", state("2026-11-30"))
