# -*- coding: utf-8 -*-
"""완성 전략을 «100% 전략» 기준으로 바꾼다 (2026-12-01 사용자 결정: «10% 말고 그냥 다 100% 전략 기준»).

펀드는 NAV 90% 지수 + 10% 선별 몫으로 운용하지만, 사이트에 보이는 성과는 선별 몫만 100% 들고 갔을 때 기준이다.
  일간  전략 NAV = (펀드 NAV − 지수 몫 × 지수) ÷ 선별 몫        (선별 몫 = 실제 보유 비중 합, 정확)
  월간  전략 수익 = 지수 + (펀드 − 지수) ÷ 0.1                    (월말마다 90/10 으로 되돌리는 기록에서 되풀어 냄, 근사)
비용은 펀드 기록에 이미 빠져 있으므로 ÷ 0.1 로 전략 몫에 그대로 실린다. 펀드 기준 값은 fund90 에 남긴다.
"""
import math
import sys

try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass

W_SLEEVE_NOMINAL = 0.10


def summ(rows):
    if len(rows) < 12:
        return None
    fr = [r["fund"] / 100 for r in rows]; br = [r["bench"] / 100 for r in rows]; ex = [a - b for a, b in zip(fr, br)]
    n = len(rows); cg = lambda x: (math.prod(1 + v for v in x) ** (12 / n) - 1) * 100
    mu = sum(ex) / n; sd = (sum((v - mu) ** 2 for v in ex) / (n - 1)) ** .5

    def mdd(x):
        lv = pk = 1.0; m = 0.0
        for v in x:
            lv *= 1 + v; pk = max(pk, lv); m = min(m, lv / pk - 1)
        return m * 100
    return {"from": rows[0]["m"], "to": rows[-1]["m"], "n": n, "cagr": round(cg(fr), 2), "b_cagr": round(cg(br), 2),
            "ex": round(cg(fr) - cg(br), 2), "te": round(sd * 12 ** .5 * 100, 2), "ir": round(mu / sd * 12 ** .5, 2) if sd else None,
            "win": round(sum(1 for v in ex if v > 0) / n * 100, 1), "mdd": round(mdd(fr), 2), "b_mdd": round(mdd(br), 2),
            "n_live": sum(1 for r in rows if r.get("src") == "live")}


def to_strategy(out):
    """빌더 출력(dict)을 제자리에서 100% 전략 기준으로 바꾼다."""
    w_idx = out["w_index"]; ws = 1 - w_idx
    out["fund90"] = {"w_index": w_idx, "w_sleeve": ws, "since": out.get("since"), "bt_sum": out.get("bt_sum")}
    out["basis"] = "strategy100"
    ser = out.get("series") or []
    if ser and ws > 0:
        for p in ser:
            p["fund"] = round((p["fund"] - w_idx * p["bench"]) / ws, 6)
        f, b = ser[-1]["fund"], ser[-1]["bench"]
        out["since"] = {"fund": f - 1, "bench": b - 1, "excess": f - b}
        out["day"] = ({"fund": f / ser[-2]["fund"] - 1, "bench": b / ser[-2]["bench"] - 1} if len(ser) > 1 else None)
    nav = ser[-1]["fund"] if ser else 1.0
    for h in out.get("holdings") or []:
        h["w0"] = h["w0"] / ws if ws else None
        if h.get("ret") is not None and h["w0"] is not None:
            h["w_now"] = h["w0"] * (1 + h["ret"]) / nav
            h["contrib"] = h["w0"] * h["ret"]
    for m in out.get("monthly") or []:
        if "fund90" in m:
            continue
        m["fund90"] = m["fund"]
        m["fund"] = round(m["bench"] + (m["fund"] - m["bench"]) / W_SLEEVE_NOMINAL, 4)
        m["ex"] = round(m["fund"] - m["bench"], 4)
    ml = out.get("monthly") or []
    out["bt_sum"] = {"y10": summ(ml[-120:]), "y3": summ(ml[-36:])}
    out["w_index"], out["w_sleeve"] = 0.0, 1.0
    return out
