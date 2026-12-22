"""2026-12-09 사용자 «수익률 차트 아래 전략에 들어가는 종목만»: 2026-12 보유 달을 새 규칙(11-30 판단, 신호 상위 50, 비중 = 지수 비중 x 2p, 한 회사 10% 상한)으로 다시 세운다.
2026-12-10 부터 매달 월말 실행(ops/strat_month/run.py, sbc_month 와 sbc_sig 다음)에서 돈다: 현행 규칙 덮어쓰기.
옛 12월 보유(나스닥 지수 그대로 100, S&P 옛 250)는 prev 로 남고, 첫 거래일 종가까지는 그 보유(rrot 관례)."""
import json, os, sys
sys.stdout.reconfigure(encoding="utf-8")
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
def recap(w, cap):
    for _ in range(100):
        over = sum(v - cap for v in w.values() if v > cap)
        if over < 1e-12: break
        free = sum(v for v in w.values() if v < cap)
        w = {t: (cap if v >= cap else v + over * v / free) for t, v in w.items()}
    return w
for u, f in (("ndx", "inputs.json"),):   # 2026-12-10 S&P 500 판 뺌
    p = os.path.join(D, "sbc", f); inp = json.load(open(p, encoding="utf-8"))
    sg = json.load(open(os.path.join(D, "sbc", "sig_%s.json" % u), encoding="utf-8"))
    assert sg["decision_date"] == inp["decision_date"], (sg["decision_date"], inp["decision_date"])
    iw = inp.get("idxw") or {}
    if "prev_old_rule" not in inp: inp["prev_old_rule"] = inp["hold_nav"]
    rows = sorted([r for r in sg["rows"] if r.get("rank") and iw.get(r["t"])], key=lambda r: r["rank"])[:50]
    raw = {r["t"]: iw[r["t"]] * (1.0 if u == "ndx" else max(0.0, 2 * r["p"])) for r in rows}; s = sum(raw.values())   # 2026-12-09 나스닥 100 = 시가총액(지수) 비중 그대로
    w = recap({t: v / s for t, v in raw.items()}, 1.0 if (u == "ndx" and inp["decision_date"] >= "2026-12-31") else 0.10)  # 2026-12-22 나스닥 100 상한 폐지, 12-31 판단부터
    if u == "ndx":   # 2026-12-21 사용자 «Drop the defense»: 50/200 교차 하락 방어 폐지(방어 없음 IR 1.19 대 1.16, 같은 기준). 늘 50종목
        for k in ("trend200", "vol", "cross", "alt_w"): inp.pop(k, None)
    old = inp["prev_old_rule"]
    inp["prev"] = {t: v for t, v in (inp.get("prev") or {}).items()} or old
    inp["hold_nav"] = {t: round(v, 8) for t, v in w.items()}; inp["tgt"] = dict(inp["hold_nav"])
    pv = inp["prev"]
    inp["trade"] = {t: ("신규" if pv.get(t, 0) <= 0 else ("늘림" if w.get(t, 0) > pv[t] else "줄임")) for t in set(w) | set(pv) if abs(w.get(t, 0) - pv.get(t, 0)) > 1e-9}
    for t in pv:
        if t not in w and pv[t] > 0: inp["trade"][t] = "매도"
    inp["n_trade"] = len(inp["trade"]); inp["k"] = 1; inp["rule"] = "50capw" if u == "ndx" else "50only"
    names = inp.setdefault("names", {})
    for r in rows: names.setdefault(r["t"], {"name": r.get("name"), "sector": r.get("sec")})
    json.dump(inp, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(u, len(w), "최대 %.3f" % max(w.values()), "합 %.4f" % sum(w.values()), "매매", inp["n_trade"])
