# -*- coding: utf-8 -*-
"""이번 달 일간 차트의 비교 지수 = 사내 DB 지수 TR 일간(data/bench_tr_daily.json, SPXT Index, XNDX Index). 2026-12-09 사용자 «일간도 바꿔, ETF 가격 쓰지 말고».
assets.json 의 SPY, QQQ 칸을 같은 날짜의 TR 로 바꿔 끼운다. TR 이 없는 날(지수 휴일 차이)은 앞 값 그대로, TR 마지막 날 뒤는 잘라 낸다(ETF 로 잇지 않음).
표는 이 PC(사내 DB)에서 ops/strat_month/run.py 가 매일 bench_tr.py --export-only 로 만들어 올린다."""
import os, sys, json
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")


def db_tr_into(ast):
    p = os.path.join(DATA, "bench_tr_daily.json")
    if not os.path.exists(p): return ast
    tr = json.load(open(p, encoding="utf-8")); last = tr["dates"][-1]; first = tr["dates"][0]
    keep = [i for i, d in enumerate(ast["dates"]) if first <= d <= last]
    ast["dates"] = [ast["dates"][i] for i in keep]
    for k in list(ast["px"]):
        v = ast["px"][k]
        if isinstance(v, list) and len(v) >= (keep[-1] + 1 if keep else 0): ast["px"][k] = [v[i] for i in keep]
    for etf, ix in (("SPY", "SPX"), ("QQQ", "NDX")):
        T = dict(zip(tr["dates"], tr[ix])); out, prev = [], None
        for d in ast["dates"]:
            x = T.get(d, prev); out.append(x); prev = x
        ast["px"][etf] = out
    ast["bench_src"] = tr["source"]; ast["tr_as_of"] = last
    return ast
