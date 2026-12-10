# -*- coding: utf-8 -*-
"""월 기록의 비교 기준(bench)을 사내 DB 지수 TR 로 다시 쓴다 (2026-12-07 사용자 «TR로 통일 · db에 지수 데이터도 있지않나»).

지수 = public.price_index 의 SPXT Index(S&P 500 TR), XNDX Index(나스닥 100 TR). 블룸버그 PC 의 bbu_update 가 매일 채움.
이 PC 에서만 돈다(사내 DB). ops/strat_month/run.py 가 월말 갱신 끝에 부른다. 몇 번 돌려도 결과 같음.

줄마다 원래 bench 와 가장 가까운 월 구간을 쓰고, 무엇을 고정할지는 아래와 같다.
  sbc_track(_spx).json monthly, data/sbc/inputs(_spx).json bt_monthly   달력 월   초과 고정(지수 비중 대비 기울임. inputs 는 NAV 10% 기준 값)
  sgc_track_ndx.json monthly, data/sgc/inputs_ndx.json bt_monthly       첫 거래일 → 다음 달 첫 거래일   초과 고정(지수 90% + 바구니 10%)
  tilt_bt.json                                                         달력 월   초과 고정(지수 비중 대비 기울임 수익)
  rrot.json rows                                                       달력 월   전략 수익 고정(30종목 바구니)
  strat_track.json hist, data/strat/inputs.json hist                   체결 → 다음 체결(첫 달 2026-10 은 판단일 9-30 부터)   초과 고정
  fund90 = 지수 + 0.1 × 초과 (펀드 NAV 10% 운용 기준)
sgc_track.json(S&P 500 성장 전환)은 원래 ^SP500TR 이라 건드리지 않는다.
  python build/bench_tr.py --export   이 PC: DB → data/bench_tr_monthly.json, bench_tr_daily.json 만들고 덮어쓰기(--export-only 면 표만)
  python build/bench_tr.py            어디서나(클라우드 포함): 표로 덮어쓰기만. 추적 스크립트 뒤에 돌린다
  --check = 쓰지 않고 바뀔 양만
"""
import os, sys, json
import pandas as pd
try:
    import sys as _s; _s.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
TAB = os.path.join(DATA, "bench_tr_monthly.json")
WINS = ("cal", "fd", "live")
if "--export" in sys.argv:   # 이 PC(사내 DB)에서만: 월 구간별 지수 TR 수익률 표를 만든다
    sys.path.insert(0, r"C:\Projects\Yeouido\strategy")
    from _common import conn  # noqa: E402

    q = pd.read_sql("select bb_ticker, dt, px_last from public.price_index where bb_ticker in ('SPXT INDEX','XNDX INDEX')", conn())
    q = q.pivot(index="dt", columns="bb_ticker", values="px_last").rename(columns={"SPXT INDEX": "SPX", "XNDX INDEX": "NDX"})
    q.index = pd.to_datetime(q.index); q = q.sort_index()
    assert q.index.min() <= pd.Timestamp("2016-02-01") and q.notna().all().all(), "DB 지수 TR 과거치가 모자람 — bbu_update --start 2016-01-01 --tickers 먼저"
    LAST = q.index.max()
    mon = q.index.strftime("%Y-%m")


    def cal(ix, m):
        """달력 월: 앞달 마지막 거래일 종가 → 그 달 마지막 거래일 종가."""
        s = q[ix]; cur = s[mon == m]; prev = s[mon < m]
        if cur.empty or prev.empty or (m == LAST.strftime("%Y-%m") and not _month_done(m)): return None
        return (cur.iloc[-1] / prev.iloc[-1] - 1) * 100


    def _month_done(m):
        return (pd.Period(m, "M") + 1).start_time <= LAST + pd.Timedelta(days=4) and LAST.strftime("%Y-%m") > m


    def fd(ix, m):
        """첫 거래일 종가 → 다음 달 첫 거래일 종가."""
        s = q[ix]; a = s[mon == m]; b = s[mon == str(pd.Period(m, "M") + 1)]
        if a.empty or b.empty: return None
        return (b.iloc[0] / a.iloc[0] - 1) * 100


    def live(ix, m):
        """표본 밖 추적 달 = 체결 → 다음 체결. 첫 달(2026-10)은 판단일 9-30 종가부터."""
        s = q[ix]
        if m == "2026-11":   # 이 달 기록은 11-02 체결 → 11-30 종가로 잰 값(12-01 체결 전에 닫음)
            a = s[mon == m]; return (a.iloc[-1] / a.iloc[0] - 1) * 100 if len(a) else None
        b = s[mon == str(pd.Period(m, "M") + 1)]
        if b.empty: return None
        a = s[mon == ("2026-09" if m == "2026-10" else m)]
        if a.empty: return None
        return (b.iloc[0] / (a.iloc[-1] if m == "2026-10" else a.iloc[0]) - 1) * 100



    T = {"source": "사내 DB public.price_index SPXT Index, XNDX Index(블룸버그 PX_LAST) 월 수익률 %", "as_of": str(LAST.date()), "windows": {
        "cal": "앞달 마지막 거래일 → 그 달 마지막 거래일", "fd": "그 달 첫 거래일 → 다음 달 첫 거래일", "live": "표본 밖 추적 달(체결 → 다음 체결)"}}
    ms = sorted(set(mon))
    for ix in ("SPX", "NDX"):
        T[ix] = {w: {m: round(float(v), 4) for m in ms for v in [globals()[w](ix, m)] if v is not None} for w in WINS}
    json.dump(T, open(TAB, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("표 저장", TAB, "기준일", T["as_of"])
    # 2026-12-09 사용자 «일간도 바꿔»: 이번 달 일간 차트 지수도 DB TR. 최근 400 거래일만(사이트 가볍게)
    dq = q[q.index >= q.index[-400]]
    json.dump({"source": "사내 DB public.price_index SPXT Index, XNDX Index(블룸버그 PX_LAST) 일간 종가", "as_of": str(LAST.date()),
               "dates": [d.strftime("%Y-%m-%d") for d in dq.index], "SPX": [round(float(v), 4) for v in dq["SPX"]], "NDX": [round(float(v), 4) for v in dq["NDX"]]},
              open(os.path.join(DATA, "bench_tr_daily.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("일간 저장 bench_tr_daily.json", len(dq), "일")
    if "--export-only" in sys.argv: sys.exit(0)
T = json.load(open(TAB, encoding="utf-8"))
def W(name): return lambda ix, m: T[ix][name].get(m)
cal, fd, live = W("cal"), W("fd"), W("live")


def R4(x): return round(float(x), 4)


def fix(rows, ix, win, keep, tag):
    """줄마다 원래 bench 와 가장 가까운 구간(달력 월, 첫 거래일, 추적 체결)을 골라 그 구간의 TR 로 바꾼다.
    (파일마다 대부분 한 구간이지만 마지막 달들은 체결 구간인 경우가 있다 — 예: sbc S&P 500 2026-10.) 다시 돌려도 같은 구간이 골라진다.
    win = 그 파일의 기본 구간(가까운 게 0.5%p 안에 없으면 이걸 씀)."""
    n = 0; dmax = 0.0; used = {}
    for r in rows:
        old = r.get("bench")
        if old is None: continue
        cand = {w: f(ix, r["m"]) for w, f in (("cal", cal), ("fd", fd), ("live", live))}
        cand = {w: v for w, v in cand.items() if v is not None}
        if not cand: continue
        w = min(cand, key=lambda k: abs(cand[k] - old))
        if abs(cand[w] - old) > 0.5: w = win if win in cand else w
        v = cand[w]; used[w] = used.get(w, 0) + 1
        dmax = max(dmax, abs(v - old)); r["bench"] = R4(v); n += 1
        if keep == "fund" and r.get("fund") is not None:
            if "ex" in r: r["ex"] = R4(r["fund"] - v)
        else:   # 초과 고정: 지수 대비 기울임, 지수 90% + 바구니 10% 같은 전략은 전략 수익에 지수가 들어 있다
            ex = r.get("ex")
            if ex is None and r.get("fund") is not None: ex = r["fund"] - old
            if ex is not None and "fund" in r: r["fund"] = R4(v + ex)
        if r.get("fund90") is not None:
            ex = r["ex"] if "ex" in r else r["fund"] - r["bench"]
            r["fund90"] = R4(r["bench"] + 0.1 * ex)
    print(f"  {tag:34s} {n:4d}달 · 구간 {used} · bench 최대 변화 {dmax:.2f}%p")


def rw(path, fn):
    p = os.path.join(DATA, path); d = json.load(open(p, encoding="utf-8")); d0 = json.dumps(d, sort_keys=True); fn(d)
    # 값이 그대로면 쓰지 않음(다른 스크립트가 들여쓰기로 쓴 파일을 서식만 바꿔 ci_push 누락 검사에 걸리던 일, 2026-12-10)
    if "--check" not in sys.argv and json.dumps(d, sort_keys=True) != d0:
        json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


SRC = "사내 DB 지수 TR(SPXT Index, XNDX Index, 블룸버그)"
print("지수 TR 표 기준일", T["as_of"])
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sbc_track import summ  # noqa: E402   같은 요약식(sgc_track 안의 것과 같고 n_live 만 더 있음)


def resum(d):
    ml = d["monthly"]; y = {"y10": summ(ml[-120:]), "y3": summ(ml[-36:])}
    for k, v in y.items():
        if v and isinstance((d.get("bt_sum") or {}).get(k), dict) and "n_live" in d["bt_sum"][k]:
            v["n_live"] = sum(1 for r in ml[-120 if k == "y10" else -36:] if r.get("src") == "live")
    d["bt_sum"] = y


for f, ix in (("sbc_track.json", "NDX"), ("sbc_track_spx.json", "SPX")):
    rw(f, lambda d, ix=ix, f=f: (fix(d["monthly"], ix, "cal", "ex", f), d.update(bench_src=SRC), resum(d)))
for f, ix in (("sbc/inputs.json", "NDX"), ("sbc/inputs_spx.json", "SPX")):
    rw(f, lambda d, ix=ix, f=f: fix(d.get("bt_monthly", []), ix, "cal", "ex", f))
rw("sgc_track_ndx.json", lambda d: (fix(d["monthly"], "NDX", "fd", "ex", "sgc_track_ndx.json"), d.update(bench_src=SRC), resum(d)))
rw("sgc/inputs_ndx.json", lambda d: fix(d.get("bt_monthly", []), "NDX", "fd", "ex", "sgc/inputs_ndx.json"))
rw("tilt_bt.json", lambda d: [fix(v, "NDX" if k.startswith("ndx") else "SPX", "cal", "ex", "tilt_bt." + k) for k, v in d["s"].items()])
rw("rrot.json", lambda d: [fix(d[ix]["rows"], ix, "cal", "fund", "rrot." + ix) for ix in ("SPX", "NDX") if ix in d])
for f in ("strat_track.json", "strat/inputs.json"):
    rw(f, lambda d, f=f: [fix(s.get("hist", []), "NDX" if s["id"].startswith("ndx") else "SPX", "live", "ex", f + "." + s["id"]) for s in d["strats"]])
