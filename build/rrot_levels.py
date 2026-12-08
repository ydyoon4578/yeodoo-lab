# -*- coding: utf-8 -*-
"""rrot_levels.py — rrot.json 에 월말 10년 실질금리(DFII10)와 신용 스프레드(BAA10Y) 수준을 넣는다(J["lv"]).
2026-12-08 사용자 «월말 기준 실질금리와 신용 스프레드 값도 볼 수 있으면 좋겠어, 각각 차트로도».
원천 = 사내 DB yd_schema.fred_series(로컬에서만 돈다). ops/strat_month/rrot_month.py 끝에서 부른다. 멱등.
월말 값 = 그 달 마지막 관측일 값(판단 월말 값과 같은 정의).
"""
import json, os, sys
try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass
sys.path.insert(0, r"C:\Projects\Yeouido\strategy")
from _common import conn
P = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "rrot.json")
cur = conn().cursor(); out = {}
for s in ("DFII10", "BAA10Y"):
    cur.execute("select dt, value from yd_schema.fred_series where series=%s and value is not null and dt >= '2017-06-01' order by dt", (s,))
    m = {}
    for d, v in cur.fetchall(): m[str(d)[:7]] = (str(d)[:10], round(float(v), 2))
    out[s] = m
ms = sorted(set(out["DFII10"]) & set(out["BAA10Y"]))
J = json.load(open(P, encoding="utf-8"))
J["lv"] = {"note": "월말(그 달 마지막 관측일) 수준, %. DFII10 = 10년 물가연동 국채 금리, BAA10Y = BAA 회사채 − 10년 국채. FRED, 사내 DB yd_schema.fred_series",
           "m": ms, "d": [out["DFII10"][k][0] for k in ms], "dfii": [out["DFII10"][k][1] for k in ms], "baa": [out["BAA10Y"][k][1] for k in ms]}
json.dump(J, open(P, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("rrot 월말 금리 수준 %s ~ %s · %d달 · 마지막 DFII10 %.2f BAA10Y %.2f" % (ms[0], ms[-1], len(ms), J["lv"]["dfii"][-1], J["lv"]["baa"][-1]))
