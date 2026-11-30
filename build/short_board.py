# -*- coding: utf-8 -*-
"""공매도 현황 탭(short.html) 자료 — data/short.json (2026-12-01 신설).

종목 잡(refresh-stocks.yml)이 data/sd/<티커>.json 에 싣는 FINRA 공매도 지표(잔고 일수 dtc, 유통주식 대비 비율 sipct)를
한 파일로 모으고, FINRA 기준일이 바뀔 때마다 data/short_hist.json 에 이력을 쌓는다(격주, 원본 FINRA).

    python build/short_board.py              # 모으기 + 이력 갱신
    python build/short_board.py --backfill   # (한 번만) git 이력에서 지난 FINRA 기준일 값을 채운다
"""
import io
import json
import os
import subprocess
import sys

try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(DATA, "short.json")
HIST = os.path.join(DATA, "short_hist.json")
KEEP = 26                       # 이력은 최근 26개 기준일(약 1년)만
SECKR = {"Information Technology": "IT", "Communication Services": "커뮤니케이션", "Consumer Discretionary": "경기소비재",
         "Consumer Staples": "필수소비재", "Health Care": "헬스케어", "Financials": "금융", "Industrials": "산업재",
         "Energy": "에너지", "Materials": "소재", "Real Estate": "부동산", "Utilities": "유틸리티"}


def rd(p):
    return json.load(io.open(p, encoding="utf-8"))


def load_hist():
    try:
        return rd(HIST)
    except Exception:
        return {"note": "FINRA 기준일별 종목 공매도 지표 이력 — build/short_board.py 가 쌓는다. v[티커][기준일] = [잔고 일수, 유통주식 대비 %]", "v": {}}


def backfill(H):
    """git 이력에서 FINRA 기준일이 다른 sd 판을 찾아 값을 채운다(한 번만)."""
    log = subprocess.run(["git", "log", "--format=%H", "-200", "--", "data/sd/AAPL.json"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    seen = {}
    for c in log:
        o = subprocess.run(["git", "show", "%s:data/sd/AAPL.json" % c], cwd=ROOT, capture_output=True)
        try:
            dt_ = json.loads(o.stdout.decode("utf-8"))["sig"]["dtc"]["dt"]
        except Exception:
            continue
        seen.setdefault(dt_, c)                 # 그 기준일이 처음(가장 최근 커밋) 보인 판
    files = [f[:-5] for f in os.listdir(os.path.join(DATA, "sd")) if f.endswith(".json")]
    for dt_, c in sorted(seen.items()):
        req = "".join("%s:data/sd/%s.json\n" % (c, t) for t in files)
        p = subprocess.run(["git", "cat-file", "--batch"], cwd=ROOT, input=req.encode("utf-8"), capture_output=True)
        buf, i, n = p.stdout, 0, 0
        for t in files:
            hdr_end = buf.index(b"\n", i); hdr = buf[i:hdr_end].decode()
            if hdr.endswith("missing"):
                i = hdr_end + 1; continue
            size = int(hdr.split()[2]); body = buf[hdr_end + 1:hdr_end + 1 + size]; i = hdr_end + 1 + size + 1
            try:
                sg = json.loads(body.decode("utf-8")).get("sig") or {}
                d, s = sg.get("dtc"), sg.get("sipct")
                if d and d.get("dt") == dt_:
                    H["v"].setdefault(t, {})[dt_] = [d.get("v"), (s or {}).get("v")]; n += 1
            except Exception:
                pass
        print("  이력 채움 %s (%s) %d종목" % (dt_, c[:9], n))


def main():
    st = rd(os.path.join(DATA, "stocks.json"))
    H = load_hist()
    if "--backfill" in sys.argv:
        backfill(H)
    rows, asof = [], None
    for s in st["stocks"]:
        t = s["t"]; p = os.path.join(DATA, "sd", "%s.json" % t)
        if not os.path.exists(p):
            continue
        sg = (rd(p).get("sig") or {})
        d, sp = sg.get("dtc"), sg.get("sipct")
        if not d:
            continue
        asof = max(asof or "", d.get("dt") or "")
        H["v"].setdefault(t, {})[d["dt"]] = [d.get("v"), (sp or {}).get("v")]
        rows.append({"t": t, "name": s.get("name"), "sec": SECKR.get(s.get("sector"), s.get("sector") or ""), "idx": s.get("idx") or [],
                     "mc": (s.get("fund") or {}).get("mc"), "dtc": d.get("v"), "dtc_pct": d.get("pct"),
                     "sip": (sp or {}).get("v"), "sip_pct": (sp or {}).get("pct")})
    dates = sorted({k for v in H["v"].values() for k in v})[-KEEP:]
    for t in list(H["v"]):
        H["v"][t] = {k: v for k, v in H["v"][t].items() if k in dates}
        if not H["v"][t]:
            del H["v"][t]
    prev = dates[-2] if len(dates) > 1 else None
    for r in rows:
        h = H["v"].get(r["t"], {})
        r["h"] = [h.get(k, [None])[0] for k in dates]
        r["dtc_prev"] = h.get(prev, [None])[0] if prev else None
    out = {"note": "공매도 현황 탭 — build/short_board.py 가 종목 잡에서 굽는다. 원천 FINRA 공매도 잔고(격주), 잔고 일수 = 잔고 ÷ 일평균 거래량.",
           "as_of": asof, "prev_as_of": prev, "dates": dates, "n": len(rows), "rows": rows}
    with io.open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n")
    with io.open(HIST, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(H, ensure_ascii=False, separators=(",", ":")) + "\n")
    print("short.json %d종목 · 기준일 %s · 이력 %d개 기준일" % (len(rows), asof, len(dates)))


if __name__ == "__main__":
    main()
