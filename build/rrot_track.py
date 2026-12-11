# -*- coding: utf-8 -*-
"""build/rrot_track.py — 실질금리 성장/가치 전환(rrot.html) 보유 달의 **일간 누적 성과**.

data/rrot.json 의 {SPX,NDX}.book[hold_month].w (보유 비중, 'IDX' = 지수 몫) 를 직전 달 마지막 거래일 종가에서 출발시켜
매 거래일 평가한다(월별 기록과 같은 월말 → 월말 기준).
  NAV_t = w_IDX · B_t/B_0 + Σ w_i · P_i,t / P_i,0      B = SPY · QQQ 수정 종가, P = data/sd/<t>.json pxd
그달 둘째 거래일 종가까지는 지난 달 보유, 둘째 거래일 종가에 새 바구니로(2026-12-11 바꿈) 리밸런싱(2026-12-03 사용자 운용 규칙). 가격 없는 종목은 제외 후 비례(missing). 바구니가 잠정(팩터 적재 중)이면 그 비중 그대로, 확정되면 다음 실행부터 새 비중.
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
    """판단 월말(d0) 종가 = 0%. 그달 둘째 거래일(df) 종가까지는 지난 달 보유(가격 따라 움직인 비중), df 종가에 새 바구니로 바꿈(2026-12-03 사용자 규칙)."""
    hm = X.get("hold_month"); book = X.get("book") or {}; bk = book.get(hm)
    if not bk: return None
    Q = dict(zip(A["dates"], A["px"][ETF]))
    prior = [d for d in pdates if d < hm and d in Q]
    if not prior: return None
    d0 = prior[-1]; days = [d0] + [d for d in pdates if d[:7] == hm and d in Q]
    pm = str(int(hm[:4]) - (hm[5:] == "01")) + "-" + ("12" if hm[5:] == "01" else "%02d" % (int(hm[5:]) - 1))
    pf = ([d for d in pdates if d[:7] == pm and d in Q][1:2] or [d0])[0]   # 2026-12-11 사용자: 체결 = 둘째 거래일 종가(월말 FRED 값 공개 뒤)
    def norm(ww): sw = sum(ww.values()) or 1.0; return {t: v / sw for t, v in ww.items()}
    w = norm(bk["w"]); pw = norm((book.get(pm) or {}).get("w") or {"IDX": 1.0})
    cache, miss = {}, []
    def P(t, d):
        if t == "IDX": return Q.get(d)
        if t not in cache:
            s = sdpx(t); cache[t] = dict(zip(pdates[len(pdates) - len(s):], s)) if s else None
            if not s: miss.append(t)
        s = cache[t]
        if not s: return None
        ks = [k for k in s if k <= d and s[k] is not None]; return s[max(ks)] if ks else None
    def grow(ww, a, b, frm=None):   # a → b 수익(비중은 frm → a 가격 변동 반영)
        num = den = 0.0
        for t, v in ww.items():
            pa, pb = P(t, a), P(t, b)
            if not pa or not pb: pa = pb = 1.0 if t != "IDX" else None
            if pa is None: continue
            if frm:
                p0 = P(t, frm); v = v * pa / p0 if p0 else v
            num += v * pb / pa; den += v
        return num / den if den else 1.0
    df = days[2] if len(days) > 2 else None; ser = []   # 둘째 거래일 종가에 새 바구니
    # 2026-12-04 사용자 요청: 가치 달엔 성장 바구니, 성장 달엔 가치 바구니를 샀다면 어땠을지(비교용, 첫 거래일까지는 같은 지난 달 보유)
    alt = {"가치": "성장", "성장": "가치"}.get(bk.get("pick")); aw = None
    if alt:
        aw = {h["t"]: h["w"] for h in ((X.get("hold") or {}).get(alt) or []) if h.get("w")}
        aw = norm(aw) if aw else None
    for d in days:
        if df is None or d <= df: nav = grow(pw, d0, d, pf); anv = nav
        else:
            nav = grow(pw, d0, df, pf) * grow(w, df, d); anv = grow(pw, d0, df, pf) * grow(aw, df, d) if aw else None
        ser.append({"d": d, "fund": round((nav - 1) * 100, 3), "bench": round((Q[d] / Q[d0] - 1) * 100, 3), **({"alt": round((anv - 1) * 100, 3)} if aw else {})})
    nav_df = (1 + ser[2]["fund"] / 100) if df else 1.0
    hold = []
    SK = {h["t"]: h.get("raw", 0.0) for h in ((X.get("hold") or {}).get(bk.get("pick")) or []) if h.get("skip")}   # 1% 미만이라 안 산 종목: 수익만 보여줌(비중 0)
    RW = dict(w); RW.update({t: 0.0 for t in SK})
    for t, v in sorted(RW.items(), key=lambda kv: (kv[0] == "IDX", -(SK.get(kv[0]) or kv[1]))):   # 지수 몫(1% 미만 종목 몫 · 지수 국면)은 맨 아래
        dr = []
        for k in range(1, len(days)):
            pa, pb = P(t, days[k - 1]), P(t, days[k]); dr.append(round((pb / pa - 1) * 100, 2) if pa and pb else None)
        a_, b_ = (P(t, df), P(t, days[-1])) if df else (None, None)
        cum = (b_ / a_ - 1) * 100 if a_ and b_ else None
        hold.append({"t": t, "w": round(v, 5), "d": dr, "cum": round(cum, 2) if cum is not None else None,
                     "ctb": round(v * cum * nav_df, 3) if cum is not None else None,
                     **({"skip": True, "raw": round(SK[t], 5), "ctb": None} if t in SK else {})})
    bd = [round((Q[days[k]] / Q[days[k - 1]] - 1) * 100, 2) for k in range(1, len(days))]
    first = {"d": df, "fund": ser[2]["fund"] if df else None, "prev_pick": (book.get(pm) or {}).get("pick"), "prev_idx": list(pw) == ["IDX"]}
    return {"hold": hold, "bench_d": bd, "days": days[1:], "first": first, "w_idx": w.get("IDX", 0), "month": hm, "pick": bk.get("pick"), "base": d0,
            "as_of": ser[-1]["d"], **({"alt_pick": alt} if aw else {}), "series": ser, "missing": sorted(set(miss)), "prov": X.get("basket_prov")}


def main():
    R = load(os.path.join(DATA, "rrot.json")); pdates = load(os.path.join(DATA, "stocks.json"))["pxd_dates"]
    A = load(os.path.join(DATA, "assets.json"))
    from _dbtr import db_tr_into; db_tr_into(A)   # 2026-12-09 일간 지수 = 사내 DB TR(SPXT, XNDX), ETF 안 씀
    out = {"generated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    for ix, etf in (("SPX", "SPY"), ("NDX", "QQQ")):
        o = one(R.get(ix) or {}, etf, pdates, A); out[ix] = o
        if o: print("%s %s %s 기준 %s → %s 전략 %+.2f%% 지수 %+.2f%% 없음 %s" % (ix, o["month"], o["pick"], o["base"], o["as_of"], o["series"][-1]["fund"], o["series"][-1]["bench"], o["missing"]))
    json.dump(out, open(os.path.join(DATA, "rrot_track.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
