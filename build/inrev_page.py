# -*- coding: utf-8 -*-
"""build/inrev_page.py — inrev.html(S&P 500 업종 안 이익 전망 리비전 전략) 조립: sbc.html 머리(셸·내비) + build/inrev_body.html.
본문은 rrot_body.html 과 같은 틀(전략 고유 부분만 다름). 자료 data/inrev.json = ops/strat_month/inrev_month.py, 일간 data/inrev_track.json = build/inrev_track.py.
"""
import io, os, re, sys, subprocess
try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = io.open(os.path.join(ROOT, "sbc.html"), encoding="utf-8").read().split("\n")
i = next(k for k, l in enumerate(src) if l.startswith('<main class="wrap wide"'))
head = "\n".join(src[:i])
head = re.sub(r"<!-- STD:BEGIN -->.*?<!-- STD:END -->\n?", "", head, flags=re.S)
D = "업종 안 이익 전망 리비전 전략 — S&amp;P 500 산업그룹 비중은 지수와 같게, 그룹 안 이익 전망 상향 상위 1/3 종목을 담는 추적 전략"
head = head.replace("sbc.html", "inrev.html").replace("여두 · 주식 보상 전략", "여두 · 업종 안 이익 전망 리비전")
head = re.sub(r"<script>/\* 2026-12-10 S&P 500 판 뺌[^\n]*?</script>\n?", "", head)
head = re.sub(r'(<meta (?:name|property)="(?:description|og:description|twitter:description)" content=")[^"]*"', lambda m: m.group(1) + D + '"', head)
body = io.open(os.path.join(ROOT, "build", "inrev_body.html"), encoding="utf-8").read()
io.open(os.path.join(ROOT, "inrev.html"), "w", encoding="utf-8", newline="\n").write(head + "\n" + body)
subprocess.run([sys.executable, os.path.join(ROOT, "build", "sync_nav.py")], check=True, capture_output=True)
print("inrev.html ok")
subprocess.run([sys.executable, os.path.join(ROOT, "build", "pdf_kit.py")], check=True, capture_output=True)
