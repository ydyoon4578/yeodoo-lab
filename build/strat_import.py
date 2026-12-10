# -*- coding: utf-8 -*-
"""build/strat_import.py — 완성 전략들의 월말 목표를 랩으로 옮긴다(월 1회, 사람이 돌림).

각 전략은 월말 종가로 판단하고 다음 거래일 종가에 체결한다. 판단 결과(종목별 목표 비중 − 지수 비중
= 적극 비중)를 data/strat/inputs.json 에 얇게 담는다. 지수 비중 자체는 담지 않는다 — 적극 비중의 합이 0
이라 일간 초과수익은 적극 비중과 종목 가격만으로 셀 수 있다(build/strat_track.py).

  python build/strat_import.py --src <월말 목표 CSV 폴더> --decision 2026-11-30 --exec 2026-12-01 [--hist result.json]

  CSV 이름: tgt<MMDD>_<키>.csv  열: (종목), w, bench, active, sector
"""
from __future__ import annotations
import argparse
import json
import os
import sys

try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "strat", "inputs.json")

# 키 → 화면 정보. hist = 지난 달 기록의 전략 이름(같은 규칙의 재생성 성과)
STRATS = [
    dict(id="ndx_sbc", key="2Z30_F3_v1.2", name="나스닥 100 주식 보상 전략", univ="NDX", status="운용",
         rule="주식 보상 발행 순위 상위 50종목, 지수 비중을 순위로 기울임(선별 몫 안 1% 미만은 지수로), 실질금리와 추세 신호로 세기 조절",
         repo="SBC-Tilt-Strategy", hist="2Z30 나스닥100 주식 보상 기울임 F3", scale=0.10),
    dict(id="ndx_dtc", key="DTC_NDX_V60T", name="나스닥 100 잔고 일수 기울임", univ="NDX", status="표본 밖 추적",
         rule="섹터 안에서 잔고 일수(공매도 잔고 ÷ 60일 거래량) 낮은 종목 비중 확대, 기울임 1%",
         repo="Days-To-Cover-Tilt-Strategy", hist="잔고 일수 NDX V60T"),
    dict(id="spx_dtc", key="DTC_SPX_V60T", name="S&P 500 잔고 일수 기울임", univ="SPX", status="표본 밖 추적",
         rule="섹터 안에서 잔고 일수 낮은 종목 비중 확대, 기울임 1%",
         repo="Days-To-Cover-Tilt-Strategy", hist="잔고 일수 SPX V60T"),
    dict(id="ndx_dtck", key="DTC_NDX_V60NK", name="나스닥 100 잔고 일수 + 무형자산 헤지", univ="NDX", status="표본 밖 추적",
         rule="잔고 일수 점수 + 0.5 × 무형자산 몫 점수, 섹터 중립",
         repo="Days-To-Cover-Tilt-Strategy", hist=None),
    dict(id="spx_dtck", key="DTC_SPX_V60NK", name="S&P 500 잔고 일수 + 무형자산 헤지", univ="SPX", status="표본 밖 추적",
         rule="잔고 일수 점수 + 0.5 × 무형자산 몫 점수, 섹터 중립",
         repo="Days-To-Cover-Tilt-Strategy", hist=None),
    dict(id="spx_rd", key="SPX_RDcap", name="S&P 500 R&D 자본 기울임", univ="SPX", status="표본 밖 추적",
         rule="R&D 누적 자본 ÷ 총자산 높은 종목 비중 확대, 섹터 중립",
         repo="RD-Capital-Strategy", hist="S&P500 R&D 자본 기울기"),
    dict(id="spx_sbc", key="SPX_SBC_issuance_S1", name="S&P 500 주식 보상 발행", univ="SPX", status="후보",
         rule="주식 보상 ÷ 시가총액 상위 30종목, 시가총액 비례, 종목 상한 20%",
         repo="SBC-Tilt-Strategy", hist="S&P500 주식 보상 발행 S1"),
    dict(id="spx_inrev", key="SPX_INREV", name="S&P 500 업종 안 이익 전망 리비전", univ="SPX", status="표본 밖 추적",
         rule="산업그룹 비중은 지수와 같게, 그룹 안에서 FY1 EPS 전망 3개월 변화 상위 1/3 종목을 시가총액 비중으로, 최근 3번 판단을 1/3씩 겹쳐 보유",
         repo=None, hist=None),
    dict(id="ndx_dtc_top", key="DTC_NDX_TOP3C", name="나스닥 100 잔고 일수 집중", univ="NDX", status="추적만(쓰지 않음)",
         rule="잔고 일수 낮은 종목 위주 집중 포트폴리오, 종목 상한 10%",
         repo="Days-To-Cover-Tilt-Strategy", hist="잔고 일수 NDX TOP3C"),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--decision", required=True)
    ap.add_argument("--exec", dest="ex", required=True)
    ap.add_argument("--hist")
    a = ap.parse_args()
    tag = a.decision[5:7] + a.decision[8:10]
    hist = {}
    if a.hist and os.path.exists(a.hist):
        for r in json.load(open(a.hist, encoding="utf-8"))["results"]:
            if r.get("excess_pct") is not None:
                hist.setdefault(r["strategy"], []).append(
                    {"m": r["month"], "fund": r["strategy_ret_pct"], "bench": r["bench_ret_pct"], "ex": r["excess_pct"]})
    prev = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else {}
    prev_hist = {s["id"]: s.get("hist", []) for s in prev.get("strats", [])}
    # 지난 보유 달의 실현 기록을 추적 결과에서 옮겨 적는다(체결일 종가 → 마지막 종가)
    tp = os.path.join(ROOT, "data", "strat_track.json")
    if prev and os.path.exists(tp) and prev.get("exec_date") != a.ex:
        tr = json.load(open(tp, encoding="utf-8"))
        if tr.get("exec_date") == prev.get("exec_date"):
            hm = prev["exec_date"][:7]
            for s in tr["strats"]:
                if s["series"]:
                    L = s["series"][-1]
                    fund = None if L["bench"] is None else round(L["bench"] + L["ex"], 3)
                    prev_hist.setdefault(s["id"], [])
                    prev_hist[s["id"]] = [x for x in prev_hist[s["id"]] if x["m"] != hm] + [
                        {"m": hm, "fund": fund, "bench": L["bench"], "ex": round(L["ex"], 3), "live": True}]
    out = []
    for s in STRATS:
        p = os.path.join(a.src, f"tgt{tag}_{s['key']}.csv")
        if not os.path.exists(p):
            print("⚠ 없음:", p); continue
        t = pd.read_csv(p, index_col=0)
        if s.get("floor"):                          # 선별 몫 안 비중 하한 미만은 지수 줄로(2026-12-01 사용자 결정 1%)
            wf = t["w"].where(t["w"] >= s["floor"], 0.0)
            t["w"] = wf + (1 - wf.sum()) * t["bench"]; t["active"] = t["w"] - t["bench"]
        held = t[t["w"] > 0]
        # 집중형(적극 비중 30% 넘음)은 보유 비중만 담는다 — 적극 비중을 담으면 지수 비중이 통째로 드러난다.
        #   그때 초과 = Σ w·(P/P0) − 지수 대용(SPY·QQQ) 수익.
        mode = "long" if (t["active"].abs().sum() / 2 > 0.3 or s.get("force_long")) else "tilt"
        col = t["w"] if mode == "long" else t["active"]
        col = col * s.get("scale", 1.0)          # 선별 몫만 기울이는 전략(NAV 90 지수 + 10 선별)은 NAV 기준으로
        act = {k.replace("-", "."): round(float(v), 6) for k, v in col.items() if abs(v) >= 5e-6}
        sec = {k.replace("-", "."): v for k, v in t["sector"].items() if k.replace("-", ".") in act}
        h = {x["m"]: x for x in prev_hist.get(s["id"], [])}
        for x in hist.get(s["hist"], []) if s["hist"] else []:
            h[x["m"]] = x
        d = {k: v for k, v in s.items() if k not in ("key", "hist", "force_long", "scale", "floor")}
        d.update(mode=mode, n_hold=int(len(held)), active_share=round(float(t["active"].abs().sum() / 2) * s.get("scale", 1.0), 4),
                 active=act, sector=sec, hist=[h[m] for m in sorted(h)])
        out.append(d)
        print(f"{s['id']:12s} 보유 {len(held):3d} 적극 {len(act):3d} 적극 비중 {d['active_share']:.1%}")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump({"note": "완성 전략 월말 목표의 적극 비중(목표 − 지수). 지수 비중은 담지 않음.",
               "decision_date": a.decision, "exec_date": a.ex, "strats": out},
              open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("→", OUT)


if __name__ == "__main__":
    main()
