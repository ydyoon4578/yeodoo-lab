# -*- coding: utf-8 -*-
"""build/strat_track.py — 완성 전략들을 **매 거래일** 추적한다(strat.html).

월말 판단 → 다음 거래일 종가 체결 → 다음 판단까지 보유 그대로(표류). 적극 비중 a_i(목표 − 지수, 합 0)만 있으면
  지수 대비 초과(체결일 NAV 기준) = Σ a_i · (P_i,t / P_i,0 − 1)
로 센다. 지수 수익은 SPY·QQQ 수정 종가(배당 포함)로 보여 준다(지수 TR 대용).
  P = data/sd/{T}.json 수정 종가 · 격자 = data/stocks.json pxd_dates

  python build/strat_track.py   → data/strat_track.json
"""
from __future__ import annotations
import datetime as dt
import json
import os
import sys

try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(DATA, "strat_track.json")
PROXY = {"SPX": "SPY", "NDX": "QQQ", "VG": "VG5050"}   # amap 열쇠. SPY 칸은 _sptr 가 ^SP500TR 로 바꿔 끼움
PXNM = {"SPY": "^SP500TR", "QQQ": "QQQ", "VG5050": "VG5050"}


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def main():
    inp = load(os.path.join(DATA, "strat", "inputs.json"))
    stk = load(os.path.join(DATA, "stocks.json"))
    pdates = stk["pxd_dates"]
    meta = {x["t"]: x for x in stk["stocks"]}
    ast = load(os.path.join(DATA, "assets.json"))
    from _sptr import sp_tr_into; sp_tr_into(ast)   # 2026-12-07 S&P 500 = ^SP500TR
    amap = {k: dict(zip(ast["dates"], ast["px"][k])) for k in ("SPY", "QQQ")}
    # 가치·성장 반반(매일 재조정 근사 = 두 ETF 수익 평균 누적)
    _v, _g, _lv = ast["px"]["IVE"], ast["px"]["IVW"], 1.0
    amap["VG5050"] = {}
    for _i, _d in enumerate(ast["dates"]):
        if _i and _v[_i] and _v[_i - 1] and _g[_i] and _g[_i - 1]:
            _lv *= 1 + 0.5 * (_v[_i] / _v[_i - 1] - 1) + 0.5 * (_g[_i] / _g[_i - 1] - 1)
        amap["VG5050"][_d] = _lv
    apx = {k: ast["px"][k] for k in ("IVE", "IVW")}
    agrid = {d: i for i, d in enumerate(ast["dates"])}
    ex = inp["exec_date"]
    cache = {}

    def px(t):
        if t not in cache:
            p = os.path.join(DATA, "sd", t + ".json")
            if not os.path.exists(p):
                p = os.path.join(DATA, "sd", t.replace(".", "-") + ".json")
            if not os.path.exists(p) and t in apx:      # ETF(가치·성장)는 assets.json 에서 격자 맞춤
                cache[t] = [apx[t][agrid[d]] if d in agrid else None for d in pdates]
            elif not os.path.exists(p):
                cache[t] = None
            else:
                s = load(p)["pxd"]
                cache[t] = [None] * (len(pdates) - len(s)) + s
        return cache[t]

    started = ex in pdates
    days = pdates[pdates.index(ex):] if started else []
    out = []
    for s in inp["strats"]:
        act = s["active"]
        miss = [t for t in act if px(t) is None]
        bmap = amap[PROXY[s["univ"]]]
        rec = {k: s[k] for k in ("id", "name", "mode", "univ", "status", "rule", "repo", "n_hold", "active_share", "hist")}
        rec.update(bench_proxy=PXNM[PROXY[s["univ"]]], missing=miss, series=[], rows=[], sectors=[])
        if started:
            i0 = pdates.index(ex)
            last = {}
            for d in days:
                i = pdates.index(d)
                e = 0.0
                for t, a in act.items():
                    p = px(t)
                    if p is None or not p[i0]:
                        continue
                    v = p[i] if p[i] is not None else last.get(t, p[i0])
                    last[t] = v
                    e += a * (v / p[i0] - 1)
                b = (bmap[d] / bmap[ex] - 1) if d in bmap and ex in bmap else None
                if s.get("mode") == "long":            # 보유 비중 → 초과 = 펀드 수익 − 지수 대용
                    e = e - (b or 0.0)
                rec["series"].append({"d": d, "ex": round(e * 100, 4), "bench": None if b is None else round(b * 100, 4)})
            di = pdates.index(days[-1])
            rec_b = (rec["series"][-1]["bench"] or 0.0) / 100
            j = pdates.index(days[-2]) if len(days) > 1 else None
            rows, secs = [], {}
            for t, a in act.items():
                p = px(t)
                if p is None or not p[i0]:
                    continue
                v = p[di] if p[di] is not None else last.get(t, p[i0])
                r = v / p[i0] - 1
                r1 = (v / p[j] - 1) if j is not None and p[j] else None
                c = a * (r - (rec_b or 0.0)) * 100 if s.get("mode") == "long" else a * r * 100
                sec = s["sector"].get(t, meta.get(t, {}).get("sector", ""))
                secs[sec] = secs.get(sec, 0.0) + c
                rows.append({"t": t, "name": meta.get(t, {}).get("name", t), "sector": sec, "a": a,
                             "ret": round(r * 100, 3), "ret_1d": None if r1 is None else round(r1 * 100, 3), "c": round(c, 4)})
            rows.sort(key=lambda x: x["c"])
            big = sorted(rows, key=lambda x: -abs(x["a"]))[:15]
            rec["rows"] = {"worst": rows[:5], "best": rows[::-1][:5], "big": big}
            rec["sectors"] = sorted(([k, round(v, 4)] for k, v in secs.items()), key=lambda x: x[1])
            if len(rec["series"]) > 1:
                rec["day_ex"] = round(rec["series"][-1]["ex"] - rec["series"][-2]["ex"], 4)
        else:
            big = sorted(act.items(), key=lambda kv: -abs(kv[1]))[:15]
            rec["rows"] = {"worst": [], "best": [], "big": [{"t": t, "name": meta.get(t, {}).get("name", t),
                                                           "sector": s["sector"].get(t, ""), "a": a} for t, a in big]}
        out.append(rec)
        tail = rec["series"][-1] if rec["series"] else {}
        print(f"{s['id']:12s} 초과 {tail.get('ex','—')}%  지수 {tail.get('bench','—')}%  누락 {len(miss)}")
    json.dump({"generated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
               "as_of": days[-1] if days else pdates[-1], "decision_date": inp["decision_date"], "exec_date": ex,
               "started": started, "strats": out},
              open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("→", OUT)


if __name__ == "__main__":
    main()
