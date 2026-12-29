"""FRED 계열 받기 — 공개 CSV(fredgraph.csv)와 같은 모양의 글자를 돌려준다.

🚨 2026-12-19 부터 fredgraph.csv 가 자동 요청에 HTTP 403 을 준다(GitHub 러너 · 사내망 둘 다, 키 없이 쓰던
   refresh-rates · refresh-assets 가 매일 실패 → rrot · 시장판 · 금리가 12-17 에 고착).
   같은 날 FRED API(키)를 쓰는 refresh-regime 은 성공 → FRED_API_KEY 가 있으면 API 를 먼저, 없거나 실패하면 공개 CSV.
   값은 같은 계열(같은 관측)이고 결측은 공개 CSV 처럼 '.' 로 둔다.
"""
import json
import os
import sys
try: sys.stdout.reconfigure(encoding="utf-8")   # Windows 콘솔(cp949) UnicodeEncodeError 방지 (validate_site 관문)
except Exception: pass
import urllib.request

UA = {"User-Agent": "yeodoo-lab ydyoon4578@users.noreply.github.com"}


def csv_text(sid, cosd=None, timeout=60):
    """'DATE,<sid>\\n2026-12-17,4.12\\n…' (공개 CSV 와 같은 모양). 둘 다 실패하면 마지막 예외를 그대로 던진다."""
    err = None
    key = (os.environ.get("FRED_API_KEY") or "").strip()
    if key:
        u = "https://api.stlouisfed.org/fred/series/observations?series_id=%s&file_type=json&api_key=%s" % (sid, key)
        if cosd:
            u += "&observation_start=%s" % cosd
        for _ in range(3):
            try:
                obs = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=timeout).read().decode("utf-8"))["observations"]
                return "DATE,%s\n" % sid + "".join("%s,%s\n" % (o["date"], o["value"]) for o in obs)
            except Exception as e:  # noqa: BLE001
                err = e
    u = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=%s" % sid + ("&cosd=%s" % cosd if cosd else "")
    try:
        return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=timeout).read().decode("utf-8")
    except Exception as e:  # noqa: BLE001
        if err is not None:
            raise RuntimeError("FRED API %s / 공개 CSV %s" % (str(err)[:60], str(e)[:60]))
        raise
