# -*- coding: utf-8 -*-
"""build/sbc_track.py — 나스닥 100 주식 보상 기울임 전략(sbc.html)을 **매 거래일** 추적한다.

구조(전략 저장소 SBC-Tilt-Strategy/ndx README): NAV 90% 나스닥 100 + 10% 선별 몫(지수 비중을 주식 보상 발행 순위로
기울인 50종목). 기울임 세기 k = 금리(DFII10 1개월 변화 ≥ +0.10%p) · 추세(나스닥 100 TR < 최근 12개 월말 평균)로
둘 다 → k 0(시총 상위 50) · 금리만 → k 1 · 그 밖 → k 2. 월말 판단 · 다음 거래일 종가 체결.
  펀드 NAV_t = (1 − Σw)·Q_t/Q_0 + Σ w_i · P_i,t / P_i,0     w = NAV 대비 종목 비중(data/sbc/inputs.json hold_nav)
  지수 = QQQ 수정 종가(배당 포함, 나스닥 100 TR 대용)
월별 기록 = 저장소 엔진 백테스트(월) + 실제 보유 달(hist). 요약 = 최근 120 · 36개월.
  python build/sbc_track.py   → data/sbc_track.json(나스닥 100) + data/sbc_track_spx.json(S&P 500, 2026-12-02 추가)
S&P 500 판 = 지수 전체 기울임(F3 1.1, 연구 spx_sbc_f3_1020 V0) · 보유 data/sbc/inputs_spx.json(ops/strat_month/sbc_sig.py) · 지수 SPY · 신호 상태는 sgc_track 의 S&P 500 판단 값.
"""
from __future__ import annotations
import datetime as dt
import json
import math
import os
import sys

try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(DATA, "sbc_track.json")


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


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
            "win": round(sum(1 for v in ex if v > 0) / n * 100, 1), "mdd": round(mdd(fr), 2), "b_mdd": round(mdd(br), 2)}


UNIV = {"ndx": ("inputs.json", "QQQ", "sbc_track.json"), "spx": ("inputs_spx.json", "SPY", "sbc_track_spx.json")}


def main(u="ndx"):
    fin, PX_, fout = UNIV[u]
    OUT = os.path.join(DATA, fout)
    inp = load(os.path.join(DATA, "sbc", fin))
    if u == "spx":     # 신호 상태 = 성장 전환(같은 실질금리 · S&P 500 TR 추세) 판단 값
        sd = load(os.path.join(DATA, "sgc_track.json"))["states"]["decision"]
        inp["states"] = {"R": {k: sd["R"][k] for k in ("value", "base", "change", "on", "value_date", "base_date")}, "T": {"gap_pct": sd["TR"]["gap_pct"], "on": sd["TR"]["on"]}}
    stk = load(os.path.join(DATA, "stocks.json")); pdates = stk["pxd_dates"]; meta = {x["t"]: x for x in stk["stocks"]}
    ast = load(os.path.join(DATA, "assets.json"))
    from _dbtr import db_tr_into; db_tr_into(ast)   # 2026-12-09 일간 지수 = 사내 DB TR(SPXT, XNDX), ETF 안 씀
    Q = dict(zip(ast["dates"], ast["px"][PX_]))
    ex = inp["exec_date"]; started = ex in pdates and ex in Q
    i0 = pdates.index(ex) if started else len(pdates) - 1
    days = [d for d in pdates[i0:] if d in Q] if started else []
    hold = inp["hold_nav"]; px, miss = {}, []
    for t in hold:
        if t == "QQQM":   # 2026-12-10 하락 방어 달 = 나스닥 100 ETF 한 줄. 가격 = 같은 비교 지수(사내 DB 나스닥 100 TR)
            px[t] = [Q.get(d) for d in pdates]; continue
        p = next((os.path.join(DATA, "sd", n + ".json") for n in (t, t.replace(".", "-"), t.replace("-", "."))
                  if os.path.exists(os.path.join(DATA, "sd", n + ".json"))), None)
        if not p:
            miss.append(t); continue
        s = load(p)["pxd"]; px[t] = [None] * (len(pdates) - len(s)) + s
    w_idx = 1.0 - sum(hold[t] for t in px)
    series, last = [], {}
    for d in days:
        i = pdates.index(d); b = Q[d] / Q[ex]; nav = w_idx * b
        for t, s in px.items():
            v = s[i] if s[i] is not None else last.get(t, s[i0]); last[t] = v
            nav += hold[t] * v / s[i0] if s[i0] else hold[t] * b
        series.append({"d": d, "fund": round(nav, 6), "bench": round(b, 6)})
    # 2026-12-09 사용자: rrot 와 같은 기준 — 판단 월말(d0) 종가 = 0%, 첫 거래일(체결일) 종가까지는 지난 보유(inp["prev"]), 그 뒤 새 보유.
    pre = [d for d in pdates if d <= inp["decision_date"] and d in Q and Q[d]]
    if started and pre and pre[-1] < ex:
        d0 = pre[-1]; j0 = pdates.index(d0); pw = {t: v for t, v in (inp.get("prev") or {}).items() if v > 0}; sw = sum(pw.values())
        def leg1(d):
            j = pdates.index(d); f = 0.0
            for t, w in pw.items():
                pp = next((os.path.join(DATA, "sd", n + ".json") for n in (t, t.replace(".", "-"), t.replace("-", ".")) if os.path.exists(os.path.join(DATA, "sd", n + ".json"))), None)
                z = load(pp)["pxd"] if pp else None
                if z: z = [None] * (len(pdates) - len(z)) + z
                f += w / sw * (z[j] / z[j0] if z and z[j] and z[j0] else Q[d] / Q[d0])
            return f if sw > 0 else Q[d] / Q[d0]
        ws = 1 - w_idx; S1 = leg1(ex); new = [{"d": d0, "fund": 1.0, "bench": 1.0}]
        for d in [d for d in pdates if d0 < d < ex and d in Q]:
            B = Q[d] / Q[d0]; new.append({"d": d, "fund": round(w_idx * B + ws * leg1(d), 6), "bench": round(B, 6)})
        for q_ in series:
            B = Q[q_["d"]] / Q[d0]; S2 = (q_["fund"] - w_idx * q_["bench"]) / ws if ws > 0 else q_["bench"]
            new.append({"d": q_["d"], "fund": round(w_idx * B + ws * S1 * S2, 6), "bench": round(B, 6)})
        series = new
    # 2026-12-10 사용자 «만약 포트 50종목을 담았으면»: 하락 방어 달이면 같은 구간에 50종목 바구니(alt_w) 를 들었을 때 선(rrot 의 반대 바구니 선과 같은 취지)
    AW = inp.get("alt_w") or {}
    if AW and series and started:
        apx = {}
        for t in AW:
            p_ = next((os.path.join(DATA, "sd", n + ".json") for n in (t, t.replace(".", "-"), t.replace("-", ".")) if os.path.exists(os.path.join(DATA, "sd", n + ".json"))), None)
            if p_: z = load(p_)["pxd"]; apx[t] = [None] * (len(pdates) - len(z)) + z
        sa = sum(AW[t] for t in apx) or 1.0; lastA = {}
        def anav(d):
            i = pdates.index(d); v_ = 0.0
            for t, z in apx.items():
                x = z[i] if z[i] is not None else lastA.get(t, z[i0]); lastA[t] = x
                v_ += AW[t] / sa * (x / z[i0] if z[i0] and x else Q[d] / Q[ex])
            return v_
        bm = {q_["d"]: q_ for q_ in series}; S1a = (series[[q_["d"] for q_ in series].index(ex)]["fund"] / 1.0) if ex in bm else 1.0
        for q_ in series:
            q_["alt"] = round(S1a * anav(q_["d"]), 6) if q_["d"] > ex else q_["fund"]
    di = pdates.index(days[-1]) if days else i0
    rows = []
    for t, w in sorted(hold.items(), key=lambda kv: -kv[1]):
        nm = inp.get("names", {}).get(t, {})
        r = r1 = None
        if started and t in px and px[t][i0]:
            v = px[t][di] if px[t][di] is not None else last.get(t); r = v / px[t][i0] - 1
            if len(days) > 1:
                j = pdates.index(days[-2]); r1 = (v / px[t][j] - 1) if px[t][j] else None
        rows.append({"t": t, "name": nm.get("name") or meta.get(t, {}).get("name", t), "sector": nm.get("sector") or meta.get(t, {}).get("sector", ""),
                     "w0": w, "w_now": (w * (1 + r) / series[-1]["fund"]) if r is not None else None, "ret": r, "ret_1d": r1,
                     "contrib": w * r if r is not None else None, "trade": (inp.get("trade") or {}).get(t)})
    # 매매 표(2026-12-02): 지수 비중(시총 비례 근사, 종류주 묶음) · 목표 · 지난 보유(표류) · 실행 · 필요 매매 — 전략 100% 대비
    IX = "NDX" if u == "ndx" else "SPX"; PAIRS = [("GOOGL", "GOOG"), ("FOXA", "FOX"), ("NWSA", "NWS"), ("UAA", "UA"), ("LBTYA", "LBTYK")]
    mcap = {x["t"]: float((x.get("fund") or {}).get("mc") or 0) for x in stk["stocks"] if IX in (x.get("idx") or [])}
    for a_, b_ in PAIRS:
        if a_ in mcap and b_ in mcap:
            big, small = (a_, b_) if mcap[a_] >= mcap[b_] else (b_, a_); mcap[big] += mcap.pop(small)
    tm = sum(mcap.values()) or 1.0
    tg, pv, fl = inp.get("tgt") or {}, inp.get("prev") or {}, inp.get("trade") or {}
    ws_ = sum(hold.values()) or 1.0; fin = {t: v / ws_ for t, v in hold.items()}
    book = []
    for t in sorted(set(tg) | set(pv) | set(fin)):
        nm = inp.get("names", {}).get(t, {})
        book.append({"t": t, "name": nm.get("name") or meta.get(t, {}).get("name", t), "sector": nm.get("sector") or meta.get(t, {}).get("sector", ""),
                     "idx": round((inp.get("idxw") or {}).get(t, mcap.get(t, 0) / tm), 6), "tgt": tg.get(t, 0.0), "prev": pv.get(t, 0.0), "w": round(fin.get(t, 0.0), 6),
                     "trade": round(fin.get(t, 0.0) - pv.get(t, 0.0), 6), "flag": fl.get(t)})
    book.sort(key=lambda r: -max(r["w"], r["prev"]))
    # 신호 미리보기(오늘 값으로 «지금 월말이라면»)
    rt = load(os.path.join(DATA, "rates.json")); pairs = [(d, v) for d, v in zip(rt["dates"], rt["series"]["DFII10"]) if v is not None]
    rd, rv = pairs[-1]; bd, bv = [p for p in pairs if p[0][:7] < rd[:7]][-1]
    qd = [d for d in ast["dates"] if d in Q and Q[d]]; me = [d for k, d in enumerate(qd) if k + 1 == len(qd) or qd[k + 1][:7] != d[:7]]
    done = [d for d in me if d[:7] < qd[-1][:7]][-11:]; vals = [Q[d] for d in done] + [Q[qd[-1]]]; ma = sum(vals) / len(vals)
    R_on = rv - bv >= 0.10 - 1e-12; T_on = Q[qd[-1]] < ma
    mons = {x["m"]: x for x in inp.get("bt_monthly", [])}
    for x in inp.get("hist", []):
        mons[x["m"]] = x
    ml = [mons[k] for k in sorted(mons) if k >= ("2016-12" if u == "ndx" else "2020-09")]   # 2026-12-09 사용자: rrot 처럼 2020-09 부터 · 2026-12-22 사용자 «같은 전략으로»: 나스닥 100 은 회의 자료처럼 10년(2016-12~)
    f, b = (series[-1]["fund"], series[-1]["bench"]) if series else (1.0, 1.0)
    out = {"generated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "as_of": days[-1] if days else pdates[-1], "started": started,
           "decision_date": inp["decision_date"], "exec_date": ex, "next_decision_month": inp.get("next_decision_month"),
           "k": inp["k"], "k_prev": inp.get("k_prev"), "states": inp["states"], "n_hold": len(px), "missing": miss,
           "w_index": w_idx, "w_sleeve": 1 - w_idx,
           "since": ({"fund": f - 1, "bench": b - 1, "excess": f - b} if series else None),
           "day": ({"fund": f / series[-2]["fund"] - 1, "bench": b / series[-2]["bench"] - 1} if len(series) > 1 else None),
           "series": series, "holdings": rows,
           "preview": {"rate": {"date": rd, "value": rv, "base_date": bd, "base": bv, "change": rv - bv, "on": R_on},
                       "trend": {"date": qd[-1], "gap_pct": (Q[qd[-1]] / ma - 1) * 100, "on": T_on},
                       "k": 1},   # 2026-12-04 세기 1 고정
           "monthly": ml, "bt_sum": {"y10": summ(ml[-120:]), "y3": summ(ml[-36:])},
           "approx": inp.get("approx"), "warn": inp.get("warn", []), "univ": u,
           "book": book, "thr": inp.get("thr"), "n_trade": inp.get("n_trade"), "exits": sorted(t for t, f in (inp.get("trade") or {}).items() if f == "매도"),
           "trade_counts": {f: sum(1 for x in (inp.get("trade") or {}).values() if x == f) for f in ("신규", "늘림", "줄임", "매도")}}
    from sleeve100 import to_strategy; to_strategy(out)   # 2026-12-01 100% 전략 기준
    # 2026-12-09 사용자 «따로 계산한 지수 수익으로 통일, ETF 가격 쓰지 말고»: 월 기록 지수 = 사내 DB TR 표(bench_tr_monthly.json), 초과 고정.
    #   CI 재생성(ci_push REBAKE)이 bench_tr.py 없이 이 파일만 돌려도 QQQ 로 돌아가지 않게 여기서도 바로 씀(bench_tr.py 와 같은 구간 고르기).
    tp = os.path.join(DATA, "bench_tr_monthly.json")
    if os.path.exists(tp):
        TT = load(tp)[{"ndx": "NDX", "spx": "SPX"}[u]]
        for r in out["monthly"]:
            old = r.get("bench")
            if old is None: continue
            cand = {w: TT[w].get(r["m"]) for w in ("cal", "fd", "live") if TT.get(w, {}).get(r["m"]) is not None}
            if not cand: continue
            w = min(cand, key=lambda k: abs(cand[k] - old)); w = w if abs(cand[w] - old) <= 0.5 or "cal" not in cand else "cal"
            xr = r["ex"] if r.get("ex") is not None else r["fund"] - old; r["bench"] = round(cand[w], 4); r["fund"] = round(cand[w] + xr, 4); r["ex"] = round(xr, 4)
            if r.get("fund90") is not None: r["fund90"] = round(r["bench"] + 0.1 * xr, 4)
        ml = out["monthly"]; out["bt_sum"] = {"y10": summ(ml[-120:]), "y3": summ(ml[-36:])}; out["bench_src"] = "지수 공식 총수익 지수(S&P 500 TR, 나스닥 100 TR)"
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"{out['as_of']} · 체결 {ex} {'이후 초과 %+.2f%%p' % ((f - b) * 100) if series else '대기'} · 보유 {len(px)}종 · 없음 {miss}")


if __name__ == "__main__":
    main("ndx")
    # 2026-12-10 사용자 «주식 보상 전략에서 S&P500 빼버리자»: S&P 500 판 추적 중단
