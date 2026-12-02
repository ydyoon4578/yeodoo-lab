# -*- coding: utf-8 -*-
"""build/rrot_page.py — rrot.html(실질금리 가치/성장 전환 전략) 조립: sbc.html 의 머리(셸·내비) + build/rrot_body.html.
데이터 data/rrot.json 은 연구 쪽 C:/Projects/_research/rotation_all/export_lab.py 가 만든다(사내 팩터 → 종목·비중·월수익만 공개).
"""
import io, os, re, sys
try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = io.open(os.path.join(ROOT, "sbc.html"), encoding="utf-8").read().split("\n")
i = next(k for k, l in enumerate(src) if l.startswith('<main class="wrap wide"'))
head = "\n".join(src[:i])
D = "실질금리 가치/성장 전환 전략 — 10년 실질금리 3개월 변화로 가치 30, 성장 30 바구니를 갈아타는 S&amp;P 500, 나스닥 100 후보 전략"
head = head.replace("sbc.html", "rrot.html").replace("여두 · 주식 보상 전략", "여두 · 실질금리 가치/성장 전환")
head = re.sub(r'(<meta (?:name|property)="(?:description|og:description|twitter:description)" content=")[^"]*"', lambda m: m.group(1) + D + '"', head)
body = io.open(os.path.join(ROOT, "build", "rrot_body.html"), encoding="utf-8").read()
io.open(os.path.join(ROOT, "rrot.html"), "w", encoding="utf-8", newline="\n").write(head + "\n" + body)
print("nav: build/nav_items.json 에 rrot.html 항목, sync_nav.py 로 전파")
print("rrot.html ok")
