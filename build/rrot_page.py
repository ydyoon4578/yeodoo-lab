# -*- coding: utf-8 -*-
"""build/rrot_page.py — rrot.html(실질금리 성장/가치 전환 전략) 조립: sbc.html 의 머리(셸·내비) + build/rrot_body.html.
데이터 data/rrot.json 은 연구 쪽 C:/Projects/_research/rotation_all/export_lab.py 가 만든다(사내 팩터 → 종목·비중·월수익만 공개).
"""
import io, os, re, sys
try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = io.open(os.path.join(ROOT, "sbc.html"), encoding="utf-8").read().split("\n")
i = next(k for k, l in enumerate(src) if l.startswith('<main class="wrap wide"'))
head = "\n".join(src[:i])
# 2026-12-07: sbc.html 머리의 공통 성과 구역(std_layout.py STD:BEGIN ~ END)은 sbc 자료를 그려 rrot 성과 표를 숨기므로 뺀다
head = re.sub(r"<!-- STD:BEGIN -->.*?<!-- STD:END -->\n?", "", head, flags=re.S)
head = re.sub(r"<script>/\* 2026-12-10 S&P 500 판 뺌[^\n]*?</script>\n?", "", head)   # sbc 머리에서 따라온 «늘 나스닥 100» 넘김 빼기(rrot 는 두 지수 다, 2026-12-10)
D = "실질금리 성장/가치 전환 전략 — 10년 실질금리 3개월 변화로 가치 30, 성장 30 바구니를 갈아타는 S&amp;P 500, 나스닥 100 후보 전략"
head = head.replace("sbc.html", "rrot.html").replace("여두 · 주식 보상 전략", "여두 · 실질금리 성장/가치 전환")
head = re.sub(r'(<meta (?:name|property)="(?:description|og:description|twitter:description)" content=")[^"]*"', lambda m: m.group(1) + D + '"', head)
body = io.open(os.path.join(ROOT, "build", "rrot_body.html"), encoding="utf-8").read()
# 2026-12-07: 설명서 맨 앞에 «데이터에서 결과까지» 나무(build/tree_asset.html, 자료 data/strategy_tree.json 의 trees.rrot)
k = '<details class="gd" open><summary>전략 설명서</summary><div class="gb">'
assert body.count(k) == 1, "rrot 설명서 머리 못 찾음"
tree = io.open(os.path.join(ROOT, "build", "tree_asset.html"), encoding="utf-8").read()
body = body.replace(k, tree + "\n  " + k + '\n    <div class="ptree" data-tree="rrot"></div>', 1)
io.open(os.path.join(ROOT, "rrot.html"), "w", encoding="utf-8", newline="\n").write(head + "\n" + body)
import subprocess; subprocess.run([sys.executable, os.path.join(ROOT, "build", "sync_nav.py")], check=True, capture_output=True)   # 머리를 sbc.html 에서 가져오므로 메뉴 정본으로 다시 맞춤
print("rrot.html ok")
import subprocess; subprocess.run([sys.executable, os.path.join(ROOT, "build", "pdf_kit.py")], check=True, capture_output=True)   # PDF 버튼(머리 구간)
