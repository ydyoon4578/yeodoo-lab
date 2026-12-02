# -*- coding: utf-8 -*-
"""build/rrot_track.py — 실질금리 가치/성장 전환(rrot.html) 보유 달의 **일간 누적 성과**.

data/rrot.json 의 {SPX,NDX}.book[hold_month].w (보유 비중, 'IDX' = 지수 몫) 를 직전 달 마지막 거래일 종가에서 출발시켜
매 거래일 평가한다(월별 기록과 같은 월말 → 월말 기준).
  NAV_t = w_IDX · B_t/B_0 + Σ w_i · P_i,t / P_i,0      B = SPY · QQQ 수정 종가, P = data/sd/<t>.json pxd
가격이 없는 종목은 지수 수익으로 채운다(missing 에 남김). 바구니가 잠정(팩터 적재 중)이면 그 비중 그대로, 확정되면 다음 실행부터 새 비중.
  python build/rrot_track.py   → data/rrot_track.json
refresh-rates 잡(sbc_track 뒤)에서 매일 돈다.
"""
import datetime as dt, json, os, sys
try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); DATA = os.path.join(ROOT, "data")
load = lambda p: json.load(open(p, encoding="utf-8"))


def sdpx(t):
    for n in (t, t.replace(".", "-"), t.replace("-", ".")):
        p = os.path.join(DATA, "sd", n + ".json")
        if os.path.exists(p): return load(p)["pxd"]
    return None


def one(X, ETF, pdates, A):
    hm = X.get("hold_month"); bk = (X.get("book") or {}).get(hm)
    if not bk: return None
    Q = dict(zip(A["dates"], A["px"][ETF]))
    prior = [d for d in pdates if d < hm and d in Q]
    if not prior: return None
    d0 = prior[-1]; days = [d0] + [d for d in pdates if d[:7] == hm and d in Q]
    sw = sum(bk["w"].values()) or 1.0; w = {t: v / sw for t, v in bk["w"].items()}; px, miss = {}, []   # 반올림 합 ≠ 1 보정
    for t in w:
        if t == "IDX": continue
        s = sdpx(t)
        if not s: miss.append(t); continue
        px[t] = [None] * (len(pdates) - len(s)) + s
    i0 = pdates.index(d0); last = {}; ser = []
    for d in days:
        i = pdates.index(d); b = Q[d] / Q[d0]; nav = w.get("IDX", 0) * b
        for t, v in w.items():
            if t == "IDX": continue
            s = px.get(t)
            if not s or not s[i0]: nav += v * b; continue
            p = s[i] if s[i] is not None else last.get(t, s[i0]); last[t] = p; nav += v * p / s[i0]
        ser.append({"d": d, "fund": round((nav - 1) * 100, 3), "bench": round((b - 1) * 100, 3)})
    # 종목별: 보유 비중, 날마다 수익률(%), 이번 달 누적, 기여(%p = 비중 × 누적)
    hold = []
    for t, v in sorted(w.items(), key=lambda kv: -kv[1]):
        if t == "IDX": continue
        s = px.get(t); dr = []
        for k in range(1, len(days)):
            a_, b_ = pdates.index(days[k - 1]), pdates.index(days[k])
            pa = s[a_] if s else None; pb = s[b_] if s else None
            dr.append(round((pb / pa - 1) * 100, 2) if pa and pb else None)
        cum = (s[pdates.index(days[-1])] / s[i0] - 1) * 100 if s and s[i0] and s[pdates.index(days[-1])] else None
        hold.append({"t": t, "w": round(v, 5), "d": dr, "cum": round(cum, 2) if cum is not None else None, "ctb": round(v * cum, 3) if cum is not None else None})
    bd = [round((Q[days[k]] / Q[days[k - 1]] - 1) * 100, 2) for k in range(1, len(days))]
    return {"hold": hold, "bench_d": bd, "days": days[1:], "w_idx": w.get("IDX", 0), "month": hm, "pick": bk.get("pick"), "base": d0, "as_of": ser[-1]["d"], "series": ser, "missing": miss,
            "prov": X.get("basket_prov")}


def main():
    R = load(os.path.join(DATA, "rrot.json")); pdates = load(os.path.join(DATA, "stocks.json"))["pxd_dates"]
    A = load(os.path.join(DATA, "assets.json"))
    out = {"generated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    for ix, etf in (("SPX", "SPY"), ("NDX", "QQQ")):
        o = one(R.get(ix) or {}, etf, pdates, A); out[ix] = o
        if o: print("%s %s %s 기준 %s → %s 전략 %+.2f%% 지수 %+.2f%% 없음 %s" % (ix, o["month"], o["pick"], o["base"], o["as_of"], o["series"][-1]["fund"], o["series"][-1]["bench"], o["missing"]))
    json.dump(out, open(os.path.join(DATA, "rrot_track.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
