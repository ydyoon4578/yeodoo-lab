# -*- coding: utf-8 -*-
"""S&P 500 비교 기준 = ^SP500TR 일간(data/sgc/sp500tr_daily.json, sgc_track.py 가 매일 이어 붙임).
2026-12-07 사용자 «TR로 통일»: SPY 수정 종가 대신. 나스닥 100 은 공개 일간 TR 이 없어(야후 ^XNDX 비어 있음) QQQ 그대로.
assets.json 의 SPY 칸을 같은 날짜의 TR 로 바꿔 끼운다(없는 날은 SPY 수익률로 이어 붙임)."""
import os, sys, json
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")


def sp_tr_into(ast):
    tr = json.load(open(os.path.join(DATA, "sgc", "sp500tr_daily.json"), encoding="utf-8"))
    T = dict(zip(tr["dates"], tr["px"])); spy = ast["px"]["SPY"]; out = []; last = None
    for d, v in zip(ast["dates"], spy):
        if d in T: x = T[d]
        elif last is not None and v and last[1]: x = last[0] * v / last[1]
        else: x = None
        out.append(x)
        if x is not None and v: last = (x, v)
    ast["px"]["SPY"] = out
    return ast
