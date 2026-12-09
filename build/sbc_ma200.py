# -*- coding: utf-8 -*-
"""2026-12-10 사용자 «200일 이평선 차트도 보여줘야지 (rrot 실질금리, 신용 스프레드처럼)»: 나스닥 주식 보상 하락 방어 재료.
사내 DB public.price_index XNDX INDEX(나스닥 100 TR, 블룸버그) 일간 종가 → 판단 월말 종가와 200거래일 평균. → data/sbc/ndx_ma200.json
사용: venv_fr python build/sbc_ma200.py"""
import os, sys, json
import pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, r"C:\Projects\Yeouido\strategy"); from _common import conn  # noqa: E402
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "sbc", "ndx_ma200.json")
q = pd.read_sql("select dt, px_last from public.price_index where bb_ticker='XNDX INDEX' and dt >= '2019-01-01' order by dt", conn())
q["dt"] = pd.to_datetime(q.dt); s = q.set_index("dt").px_last.dropna(); s = s[s.index.dayofweek < 5]
ma = s.rolling(200).mean()
me = s.groupby(s.index.to_period("M")).tail(1).index   # 달마다 마지막 거래일
me = [d for d in me if d >= pd.Timestamp("2020-06-01")]
last = s.index[-1]; full = [d for d in me if d.to_period("M") < last.to_period("M") or last.is_month_end]
J = {"source": "사내 DB public.price_index XNDX Index(나스닥 100 TR, 블룸버그 PX_LAST) 일간 종가, 200거래일 단순 평균",
     "m": [d.strftime("%Y-%m") for d in full], "d": [d.strftime("%Y-%m-%d") for d in full],
     "close": [round(float(s[d]), 2) for d in full], "ma": [round(float(ma[d]), 2) for d in full],
     "last": {"d": last.strftime("%Y-%m-%d"), "close": round(float(s.iloc[-1]), 2), "ma": round(float(ma.iloc[-1]), 2)}}
json.dump(J, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("저장", OUT, J["m"][0], "~", J["m"][-1], "최신", J["last"])
