# -*- coding: utf-8 -*-
"""build/inrev_track.py — S&P 500 업종 안 이익 전망 리비전(inrev.html) 보유 달의 일간 누적 성과.
rrot_track.one() 를 그대로 쓴다(직전 달 마지막 거래일 종가 = 0%, 둘째 거래일 종가까지 지난 달 보유, 그날 종가에 새 바구니).
  python build/inrev_track.py   → data/inrev_track.json      refresh-rates · refresh-assets 잡(rrot_track 뒤)에서 매일.
"""
import datetime as dt, json, os, sys
try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rrot_track as RT

def grp_cum(X, o, pdates, A):
    """2026-12-11 사용자 요청: 산업그룹마다 점수 상위 3종목(그룹 안 시총 비중)의 이번 달 누적, 둘째 거래일 종가 → 마지막 종가. 지수 = 같은 구간 TR."""
    df, d1 = (o.get("first") or {}).get("d"), o.get("as_of")
    if not df or not d1 or df >= d1: return None
    Q = dict(zip(A["dates"], A["px"]["SPY"]))
    def P(t, d):
        s = RT.sdpx(t)
        if not s: return None
        m = dict(zip(pdates[len(pdates) - len(s):], s)); ks = [k for k in m if k <= d and m[k] is not None]
        return m[max(ks)] if ks else None
    G = {}
    for g in ((X.get("decision") or {}).get("allg") or []):
        num = den = 0.0
        for t, w in g.get("top") or []:
            t = t.replace("-", "."); a, b = P(t, df), P(t, d1)
            if a and b: num += w * (b / a - 1); den += w
        if den: G[g["grp"]] = round(num / den * 100, 2)
    return {"from": df, "to": d1, "bench": round((Q[d1] / Q[df] - 1) * 100, 2) if Q.get(df) and Q.get(d1) else None, "cum": G}

def main():
    J = RT.load(os.path.join(RT.DATA, "inrev.json")); pdates = RT.load(os.path.join(RT.DATA, "stocks.json"))["pxd_dates"]
    A = RT.load(os.path.join(RT.DATA, "assets.json"))
    from _dbtr import db_tr_into; db_tr_into(A)
    out = {"generated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    o = RT.one(J.get("SPX") or {}, "SPY", pdates, A); out["SPX"] = o
    if o: o["grp"] = grp_cum(J["SPX"], o, pdates, A)
    if o: print("SPX %s 기준 %s → %s 전략 %+.2f%% 지수 %+.2f%% 없음 %s" % (o["month"], o["base"], o["as_of"], o["series"][-1]["fund"], o["series"][-1]["bench"], o["missing"]))
    json.dump(out, open(os.path.join(RT.DATA, "inrev_track.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))

if __name__ == "__main__":
    main()
