# -*- coding: utf-8 -*-
"""build/inrev_track.py — S&P 500 업종 안 이익 전망 리비전(inrev.html) 보유 달의 일간 누적 성과.
rrot_track.one() 를 그대로 쓴다(직전 달 마지막 거래일 종가 = 0%, 첫 거래일 종가까지 지난 달 보유, 그날 종가에 새 바구니).
  python build/inrev_track.py   → data/inrev_track.json      refresh-rates · refresh-assets 잡(rrot_track 뒤)에서 매일.
"""
import datetime as dt, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rrot_track as RT

def main():
    J = RT.load(os.path.join(RT.DATA, "inrev.json")); pdates = RT.load(os.path.join(RT.DATA, "stocks.json"))["pxd_dates"]
    A = RT.load(os.path.join(RT.DATA, "assets.json"))
    from _dbtr import db_tr_into; db_tr_into(A)
    out = {"generated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    o = RT.one(J.get("SPX") or {}, "SPY", pdates, A); out["SPX"] = o
    if o: print("SPX %s 기준 %s → %s 전략 %+.2f%% 지수 %+.2f%% 없음 %s" % (o["month"], o["base"], o["as_of"], o["series"][-1]["fund"], o["series"][-1]["bench"], o["missing"]))
    json.dump(out, open(os.path.join(RT.DATA, "inrev_track.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))

if __name__ == "__main__":
    main()
