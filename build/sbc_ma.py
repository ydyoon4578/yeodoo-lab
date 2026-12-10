# -*- coding: utf-8 -*-
"""2026-12-10 사용자 «Use 50/200 cross»: 나스닥 주식 보상 하락 방어 = 판단일 나스닥 100 TR 50거래일 평균 < 200거래일 평균이면 그달 나스닥 100 ETF(QQQM).
사내 DB public.price_index XNDX INDEX 일간 종가 → data/sbc/ndx_ma.json(판단 월말 종가, 50일, 200일 평균)
사용: venv_fr python build/sbc_ma.py   (매달 ops/strat_month/run.py 가 돌림)"""
import os, sys, json
import pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, r"C:\Projects\Yeouido\strategy"); from _common import conn  # noqa: E402
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "sbc", "ndx_ma.json")


def series(upto=None):
    q = pd.read_sql("select dt, px_last from public.price_index where bb_ticker='XNDX INDEX' and dt >= '2018-01-01' order by dt", conn())
    q["dt"] = pd.to_datetime(q.dt); s = q.set_index("dt").px_last.dropna(); s = s[s.index.day_of_week < 5]
    if upto: s = s[s.index <= pd.Timestamp(upto)]
    return s, s.rolling(50).mean(), s.rolling(200).mean()


def state(d):
    """판단일 d(그날까지 자료): 50일, 200일 평균과 켜짐(50 < 200)."""
    s, a, b = series(d)
    return {"date": s.index[-1].strftime("%Y-%m-%d"), "close": round(float(s.iloc[-1]), 2), "ma50": round(float(a.iloc[-1]), 2), "ma200": round(float(b.iloc[-1]), 2), "on": bool(a.iloc[-1] < b.iloc[-1])}


if __name__ == "__main__":
    s, a, b = series(); last = s.index[-1]
    me = [d for d in s.groupby(s.index.to_period("M")).tail(1).index if d >= pd.Timestamp("2020-06-01")]
    full = [d for d in me if d.to_period("M") < last.to_period("M") or last.is_month_end]
    J = {"source": "사내 DB public.price_index XNDX Index(나스닥 100 TR, 블룸버그 PX_LAST) 일간 종가, 50, 200거래일 단순 평균",
         "m": [d.strftime("%Y-%m") for d in full], "d": [d.strftime("%Y-%m-%d") for d in full],
         "close": [round(float(s[d]), 2) for d in full], "ma50": [round(float(a[d]), 2) for d in full], "ma200": [round(float(b[d]), 2) for d in full],
         "last": {"d": last.strftime("%Y-%m-%d"), "close": round(float(s.iloc[-1]), 2), "ma50": round(float(a.iloc[-1]), 2), "ma200": round(float(b.iloc[-1]), 2)}}
    json.dump(J, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("저장", J["m"][0], "~", J["m"][-1], "최신", J["last"], "| 10-30", state("2026-10-30"), "| 11-30", state("2026-11-30"))
