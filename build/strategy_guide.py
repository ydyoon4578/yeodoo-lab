# -*- coding: utf-8 -*-
"""완성 전략 설명서 (2026-12-01 신설).

전략 추적 메뉴의 완성 전략 4개(성장 전환 · 주식 보상 전략 · 잔고 일수 + 무형자산 헤지)를 같은 틀로 보여 준다.
  1) strategies.html  첫 화면 — 전략마다 카드 하나(이번 달 판단 · 표본 밖 추적 · 10년 백테스트) + 공통 설명서
  2) sgc.html · sbc.html · dtck.html 의 <!-- GUIDE:BEGIN --> ~ <!-- GUIDE:END --> 구간 — 같은 설명서(규칙 · 근거 논문 · 약점)

설명서 글은 이 파일의 GUIDES 가 정본이다. 숫자(판단 · 성과)는 페이지가 data/*.json 에서 읽는다.
    python build/strategy_guide.py
"""
import html
import io
import os
import re
import sys

try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B, E = "<!-- GUIDE:BEGIN -->", "<!-- GUIDE:END -->"

GUIDES = [
    {"id": "sgc", "tab": "spx", "file": "sgc.html", "univ": "S&P 500", "fund": "2A81",
     "name": "성장 전환",
     "one": "S&P 500 종목 가운데 앞으로 투자가 늘 것 같은 회사 40종목(기대성장 묶음 E)을 담습니다. 실질금리가 뛰는 달에는 절반을, 금리가 뛰고 시장 추세까지 꺾인 달에는 전부를 싼 회사 40종목(가치 묶음 V)으로 옮깁니다.",
     "rules": [
         ("1. 유니버스", "매달 마지막 거래일(판단일)의 S&P 500 구성 종목"),
         ("2. E 점수", "다음 해 투자가 얼마나 늘지 예측한 기대성장 점수. 재료는 토빈 q(시장 가치 ÷ 장부상 자산), 현금 기준 영업수익성, 최근 투자 변화"),
         ("3. V 점수", "B/P(장부 가치 ÷ 시가총액), E/P(이익 ÷ 시가총액), S/P(매출 ÷ 시가총액) 세 순위의 평균. 높을수록 쌈"),
         ("4. 선정", "E 묶음 = E 점수 상위 40종목, V 묶음 = V 점수 상위 40종목"),
         ("5. 비중", "묶음 안에서 시가총액 가중, 합이 100% 가 되게 다시 나눔. 한 종목 10% 상한"),
         ("6. 스위치", "평소 E 100%. 10년 실질금리(FRED DFII10)가 3개월 전 월말보다 +0.20%p 이상 오르면 E 50% + V 50%(묶음마다 점수 상위 20종목씩). 여기에 S&P 500 TR 이 최근 12개 월말 평균 아래면 V 100%"),
         ("7. 매매", "판단일 종가로 계산, 다음 거래일 종가에 체결. 비용 편도 10bp"),
         ("운용", "펀드 2A81 이 NAV 10% 로 운용(나머지 90% 는 S&P 500 복제)"),
     ],
     "papers": [
         ("Hou, Mo, Xue, Zhang (2021)", "Review of Finance", "다음 해 투자 증가가 높을 것으로 예측되는 회사의 기대수익이 높다(q5 기대성장 요인)", "E 묶음의 점수 정의"),
         ("Hou, Xue, Zhang (2015)", "Review of Financial Studies", "투자 계획과 주가 수익의 관계를 설명하는 q-이론 요인 모형", "왜 투자 증가가 수익을 부르는지의 이론"),
         ("Tobin (1969)", "Journal of Money, Credit and Banking", "시장 가치 ÷ 대체 비용(q)이 높을수록 투자가 늘어난다", "점수 지표 1 (log q)"),
         ("Ball, Gerakos, Linnainmaa, Nikolaev (2016)", "Journal of Financial Economics", "현금 기준 영업수익성이 미래 수익을 예측한다", "점수 지표 2 (현금 영업수익성)"),
     ],
     "weak": [
         "가치주 강세 해(2016, 2022)에 E 묶음이 진다. 실질금리 스위치가 이 손실을 줄이려는 장치지만 금리가 3개월에 0.20%p 넘게 오르지 않고 아주 천천히 오르면 늦게 켜진다.",
         "금리 스위치는 논문이 아니라 하우스 규칙이다(성장주의 금리 민감도라는 상식에 기댄 방어 장치).",
         "2026-12-07 금리 신호를 1개월 +0.10%p 에서 3개월 +0.20%p 로 바꿨다. 저장소 공식 묶음 수익 기준 10년 선별 IR 은 1.42 에서 1.35 로 조금 낮아졌고(앞 5년 손해, 뒤 5년 이득), 나스닥 100 판과 같은 규칙을 쓰려고 택했다.",
     ]},
    {"id": "sgc_ndx", "tab": "ndx", "file": "sgc.html", "univ": "나스닥 100", "fund": "",
     "name": "성장 전환 (나스닥 100)",
     "one": "나스닥 100 종목 가운데 앞으로 투자가 늘 것 같은 회사 40종목(기대성장 묶음 E)을 담습니다. 실질금리가 3개월에 0.20%p 넘게 뛰면 절반을, 여기에 나스닥 100 추세까지 꺾이면 전부를 싼 회사 40종목(가치 묶음 V)으로 옮깁니다.",
     "rules": [
         ("1. 유니버스", "매달 마지막 거래일(판단일)의 나스닥 100 구성 종목"),
         ("2. E 점수", "S&P 500 판과 같은 기대성장 점수(분기 교체 형성 점수)를 섹터 안 z 로. 금융 제외. 점수는 S&P 500 종목에만 있어 나스닥 100 중 S&P 500 밖 종목은 후보 밖"),
         ("3. V 점수", "B/P, E/P, S/P(S&P 팩터, 판단일) 1~99% 절단 z 평균. 높을수록 쌈"),
         ("4. 선정", "E 묶음 = E 점수 상위 40종목(분기마다 교체), V 묶음 = V 점수 상위 40종목(매달)"),
         ("5. 비중", "묶음 안에서 시가총액 가중, 한 종목 20% 상한"),
         ("6. 스위치", "평소 E 100%. 10년 실질금리(FRED DFII10)가 3개월 전 월말보다 +0.20%p 이상 오르면 E 50% + V 50%(묶음마다 상위 20종목씩). 여기에 나스닥 100(QQQ 수정 종가)이 최근 12개 월말 평균 아래면 V 100%. 한 달 변화는 절반까지"),
         ("7. 매매", "판단일 종가로 계산, 다음 거래일 종가에 체결. 비용 편도 10bp"),
         ("단계", "후보. 2026-12 체결부터 표본 밖 추적. 그 전 기록은 같은 규칙의 재구성 백테스트(_research/sgc_improve)"),
     ],
     "papers": [
         ("Hou, Mo, Xue, Zhang (2021)", "Review of Finance", "다음 해 투자 증가가 높을 것으로 예측되는 회사의 기대수익이 높다(q5 기대성장 요인)", "E 묶음의 점수 정의"),
         ("Hou, Xue, Zhang (2015)", "Review of Financial Studies", "투자 계획과 주가 수익의 관계를 설명하는 q-이론 요인 모형", "왜 투자 증가가 수익을 부르는지의 이론"),
     ],
     "weak": [
         "10년 선별 IR 0.62(t 1.95)로 S&P 500 판보다 약하고, 앞 5년(2016-12~2021-10)은 IR 0.04 로 지수와 같았다. 개선분은 거의 다 뒤 5년에서 나왔다.",
         "금리 신호를 1개월 +0.10%p 그대로 쓰면 IR −0.05 였다. 3개월 +0.20%p 문턱은 실질금리 전환 전략 연구에서 같은 10년 자료로 고른 값이라 표본 밖 검증이 아니다.",
         "기대성장 점수가 없는 종목(ASML, MELI 등 S&P 500 밖 약 20%)은 E 후보에서 빠진다.",
     ]},
    {"id": "sbc_spx", "tab": "spx", "file": "sbc.html", "univ": "S&P 500", "fund": "",
     "name": "S&P 500 주식 보상 전략",
     "one": "S&P 500 종목 가운데 직원에게 주식으로 보상을 많이 준 회사 250종목(지수의 절반)을 골라, 많이 준 순서대로 지수보다 비중을 더 얹습니다.",
     "rules": [
         ("1. 유니버스", "매달 마지막 거래일(판단일)의 S&P 500 구성 종목. GOOGL, GOOG 처럼 한 회사의 여러 종류주는 큰 쪽 하나만 남김"),
         ("2. 신호 계산", "주식 보상 발행 = 마지막 회계연도 주식 보상 비용 ÷ (마지막 회계연도 초 주식 수 × 최근 4개 회계연도 말 종가 평균). 보상 비용으로 평균 주가에 준 주식이 회계연도 초 주식의 몇 %인지, 곧 주식이 얼마나 희석됐는지 보는 값(Sloan, Wang 식 그대로). 시점은 회사마다 회계연도에 따라 다름. 예) 애플: 주식 수 2024년 9월 말, 종가 2022 ~ 2025년 각 9월 말. 마이크로소프트: 2024년 6월 말, 2022 ~ 2025년 각 6월 말. 엔비디아: 2025년 1월 말, 2023 ~ 2026년 각 1월 말. 비용은 SEC 10-K 에 처음 공시된 값을 판단일 전날까지 제출된 것만 씀"),
         ("3. 쓸 수 있는 기간", "회계연도가 끝나고 3개월(10-K 제출 기한) 뒤부터 씀. 회계연도 말에서 456일(1년 + 3개월)이 지나도록 새 10-K 가 없으면 낡은 값으로 보고 신호 없음 처리(배수 1)"),
         ("4. 선정", "신호 순위 상위 250종목(지수의 절반). 나머지 종목은 담지 않음"),
         ("5. 비중", "지수 비중 × 배수, 합이 100% 가 되게 다시 나눔. 배수 = 1 + k × (2 × 백분위 − 1). 백분위는 신호 있는 종목 안 순위(1 = 가장 많이 발행). 예) k 1 이면 1등 2배, 중간(백분위 50) 1배, 꼴등 0배. 한 회사 20% 상한"),
         ("6. 세기 k", "늘 1 로 고정(2026-12-04 결정). 금리 · 추세로 세기를 바꾸던 규칙은 10년 검증에서 성과를 더하지 못하고 매매만 늘려 뺐다"),
         ("7. 매매", "판단일 종가로 계산, 다음 거래일 종가에 체결. 새로 들어오거나 빠지는 종목은 늘 매매. 계속 보유 종목은 목표와 차이가 전략 안 1% 이상일 때만 매매하고 아니면 그대로 둠"),
         ("지수 비중", "실제 S&P 500 지수 비중(판단일 기준). 10년 기록은 2020-10 보유 달부터 실제 비중, 그 전은 시가총액 비례로 대신"),
         ("운용", "후보. 펀드 편입 전, 2026-12 체결부터 표본 밖 추적"),
         ("10년 기록", "같은 규칙의 시점정합 백테스트(2016-12 ~ 2026-10)"),
     ],
     "papers": [
         ("Sloan, Wang (2026)", "원고(SSRN), 2026-10", "미국 전체 상장 주식(Compustat · CRSP, 2006 ~ 2023, 주가 5달러 이상, 4만 4,822 회사-해)을 주식 보상 발행으로 <b>십분위</b>로 나눠 회계연도 말 4개월 뒤부터 보유하면, 같은 비중 기준 <b>상위 10% − 하위 10%</b> 3년 누적 수익 차이가 +16.19%(t 3.22). 시가총액 가중 +14.88%, 업종 안 +12.12%", "신호 정의 그대로"),
         ("Hochberg, Lindsey (2010)", "Review of Financial Studies 23(11)", "임원이 아닌 직원에게 넓게 준 스톡옵션의 유인이 클수록 뒤 영업 성과가 좋다. 직원이 적고 성장 기회가 큰 회사에서 뚜렷", "주식 보상이 성과로 이어지는 기전"),
         ("Chang, Fu, Low, Zhang (2015)", "Journal of Financial Economics 115(1)", "일반 직원 스톡옵션이 많은 회사일수록 특허 수와 인용이 많다. 주로 위험을 감수하게 만드는 유인 때문", "주식 보상 → 혁신"),
         ("Eisfeldt, Papanikolaou (2013)", "Journal of Finance 68(4)", "핵심 인재에 붙은 조직 자본이 큰 회사는 인재 이탈 위험만큼 기대수익이 높다", "주식 보상 = 인재 붙잡기 비용, 그 위험 프리미엄"),
         ("Eisfeldt, Falato, Xiaolan (2023)", "NBER Macroeconomics Annual 37", "고숙련 인재는 주식 보상으로 회사의 일부 주주가 된다. 이를 넣으면 고숙련 노동 몫의 감소가 거의 사라진다", "주식 보상이 인적 자본 몫이라는 해석"),
     ],
     "weak": [
         "나스닥 100 판보다 약하다(10년 IR 0.59 대 1.16, 세기 1, 비용 없음 기준). 진 해 2022, 2025.",
         "250종목 규칙은 종목 수와 문턱을 여러 가지 본 뒤 고른 것이라 표본 밖 추적으로 확인해야 한다.",
         "이득의 상당 부분은 규모와 업종(소프트웨어, 기술주) 쏠림이다. 성장 전환과 상관 0.51.",
     ]},
    {"id": "sbc_ndx", "tab": "ndx", "file": "sbc.html", "univ": "나스닥 100", "fund": "2Z30",
     "name": "나스닥 100 주식 보상 전략",
     "one": "나스닥 100 종목 가운데 직원에게 주식으로 보상을 많이 준 회사 50종목(지수의 절반)을 골라, 많이 준 순서대로 지수보다 비중을 더 얹습니다.",
     "rules": [
         ("1. 유니버스", "매달 마지막 거래일(판단일)의 나스닥 100 구성 종목. GOOGL, GOOG 처럼 한 회사의 여러 종류주는 큰 쪽 하나만 남김"),
         ("2. 신호 계산", "주식 보상 발행 = 마지막 회계연도 주식 보상 비용 ÷ (마지막 회계연도 초 주식 수 × 최근 4개 회계연도 말 종가 평균). 보상 비용으로 평균 주가에 준 주식이 회계연도 초 주식의 몇 %인지, 곧 주식이 얼마나 희석됐는지 보는 값(Sloan, Wang 식 그대로). 시점은 회사마다 회계연도에 따라 다름. 예) 애플: 주식 수 2024년 9월 말, 종가 2022 ~ 2025년 각 9월 말. 마이크로소프트: 2024년 6월 말, 2022 ~ 2025년 각 6월 말. 엔비디아: 2025년 1월 말, 2023 ~ 2026년 각 1월 말. 비용은 SEC 10-K 에 처음 공시된 값을 판단일 전날까지 제출된 것만 씀"),
         ("3. 쓸 수 있는 기간", "회계연도가 끝나고 3개월(10-K 제출 기한) 뒤부터 씀. 회계연도 말에서 456일(1년 + 3개월)이 지나도록 새 10-K 가 없으면 낡은 값으로 보고 신호 없음 처리(배수 1)"),
         ("4. 선정", "신호 순위 상위 50종목(지수의 절반). 나머지 종목은 담지 않음"),
         ("5. 비중", "지수 비중 × 배수, 합이 100% 가 되게 다시 나눔. 배수 = 1 + k × (2 × 백분위 − 1). 백분위는 신호 있는 종목 안 순위(1 = 가장 많이 발행). 예) k 1 이면 1등 2배, 중간(백분위 50) 1배, 꼴등 0배. 한 회사 10% 상한(넘는 몫은 나머지에 비중 비례로 나눔, 2026-12-07 결정: 20% 에서 낮춤)"),
         ("6. 세기 k", "늘 1 로 고정(2026-12-04 결정). 금리 · 추세로 세기를 바꾸던 규칙은 10년 검증에서 성과를 더하지 못하고 매매만 늘려 뺐다"),
         ("7. 매매", "판단일 종가로 계산, 다음 거래일 종가에 체결. 새로 들어오거나 빠지는 종목은 늘 매매. 계속 보유 종목은 목표와 차이가 전략 안 1% 이상일 때만 매매하고 아니면 그대로 둠. 10년 평균 매달 1.9종목 매매, 연 회전율(편도) 26%"),
         ("지수 비중", "실제 나스닥 100 지수 비중(판단일 기준). 10년 기록도 전 기간 실제 비중"),
         ("운용", "펀드 2Z30 편입"),
         ("10년 기록", "운용 저장소 엔진 백테스트(2016-12 ~ 2026-10, 지금 규칙) + 실제 보유 달(2026-11 은 그때 규칙 세기 2)"),
     ],
     "papers": [
         ("Sloan, Wang (2026)", "원고(SSRN), 2026-10", "미국 전체 상장 주식(Compustat · CRSP, 2006 ~ 2023, 주가 5달러 이상, 4만 4,822 회사-해)을 주식 보상 발행으로 <b>십분위</b>로 나눠 회계연도 말 4개월 뒤부터 보유하면, 같은 비중 기준 <b>상위 10% − 하위 10%</b> 3년 누적 수익 차이가 +16.19%(t 3.22). 시가총액 가중 +14.88%, 업종 안 +12.12%", "신호 정의 그대로"),
         ("Hochberg, Lindsey (2010)", "Review of Financial Studies 23(11)", "임원이 아닌 직원에게 넓게 준 스톡옵션의 유인이 클수록 뒤 영업 성과가 좋다. 직원이 적고 성장 기회가 큰 회사에서 뚜렷", "주식 보상이 성과로 이어지는 기전"),
         ("Chang, Fu, Low, Zhang (2015)", "Journal of Financial Economics 115(1)", "일반 직원 스톡옵션이 많은 회사일수록 특허 수와 인용이 많다. 주로 위험을 감수하게 만드는 유인 때문", "주식 보상 → 혁신"),
         ("Eisfeldt, Papanikolaou (2013)", "Journal of Finance 68(4)", "핵심 인재에 붙은 조직 자본이 큰 회사는 인재 이탈 위험만큼 기대수익이 높다", "주식 보상 = 인재 붙잡기 비용, 그 위험 프리미엄"),
         ("Eisfeldt, Falato, Xiaolan (2023)", "NBER Macroeconomics Annual 37", "고숙련 인재는 주식 보상으로 회사의 일부 주주가 된다. 이를 넣으면 고숙련 노동 몫의 감소가 거의 사라진다", "주식 보상이 인적 자본 몫이라는 해석"),
     ],
     "weak": [
         "수익이 소수 대형주에 기댄다. TSLA, AVGO, MU 를 빼면 IR 1.27 → 0.66. 한 회사 상한을 20% 에서 10% 로 낮춰 상위 3종목 비중을 38% → 30% 로 줄이고 IR 도 1.14 → 1.27 로 올렸지만 이 의존은 남는다.",
         "실질금리가 빠르게 오를 때 약하다. 3개월 동안 0.25%p 넘게 오른 28달의 월 초과 평균 +0.16%p(그 밖 달 +0.54%p), 2022 −4.7%p 로 10년 중 유일하게 진 해. 상한, 매매 문턱, 종목 수를 바꿔도 고쳐지지 않았다.",
     ]},
    {"id": "dtck", "file": "dtck.html", "univ": "S&P 500 · 나스닥 100", "fund": "",
     "name": "잔고 일수 + 무형자산 헤지",
     "one": "지수 전체를 그대로 들고 가면서, 같은 섹터 안에서 공매도가 적게 몰린 종목과 쌓인 무형자산에 비해 주가가 싼 종목을 조금 더 담고 반대쪽을 덜 담습니다. 공매도 신호는 하락장에 약한데, 무형자산 가치 쪽이 그 약점을 메웁니다.",
     "rules": [
         ("1. 유니버스", "매달 마지막 거래일(판단일)의 지수 구성 종목 전체. S&P 500, 나스닥 100 두 판을 따로 운용"),
         ("2. 잔고 일수", "공매도 잔고 수량 ÷ 최근 60거래일 평균 거래량 = 공매도를 갚는 데 며칠 걸리는지. FINRA 정산일 + 9일이 판단일 전인 가장 최근 값. 같은 섹터 안 순위로 바꿔 낮을수록 좋은 점수(자료 없으면 중간 0.5)"),
         ("3. 무형자산 몫", "(지식 자본 + 0.3 × 조직 자본) ÷ 시가총액. 지식 자본 = 최근 5년 R&D 를 1, 0.8, 0.6, 0.4, 0.2 로 깎아 더한 값, 조직 자본 = 판관비를 해마다 15% 깎으며 쌓은 값. SEC 10-K 연간 값(판단일 전 접수, 450일 넘으면 없음). 같은 섹터 안 순위, 높을수록 좋은 점수"),
         ("4. 기울임 크기", "점수마다 액티브 비중 = 점수 − 같은 섹터 지수 가중 평균 점수에 비례. 섹터마다 더한 몫과 뺀 몫의 합이 0 이라 섹터 비중은 지수와 같음. 지수와 다른 비중의 합 ÷ 2 가 30% 가 되게 크기를 맞춤(잔고 일수, 무형자산 바구니 각각). 2026-12-31 판단부터 30%, 그 전 운용은 10%. 10년 기록은 처음부터 30% 로 다시 계산"),
         ("5. 목표 비중", "지수 비중 + 잔고 일수 기울임 + 0.5 × 무형자산 기울임. 0 아래는 0 으로 두고 합이 100% 가 되게 다시 나눔"),
         ("6. 매매", "판단일 종가로 계산, 다음 거래일 종가에 체결. 기록은 매매 비용 0, 최근 10년 성과 표에만 사고팔 때 한쪽 0.10% 반영 줄"),
         ("지수 비중", "실제 지수 비중(판단일 기준). 10년 기록은 나스닥 100 전 기간, S&P 500 2020-10 보유 달부터 실제 비중, 그 전은 시가총액 비례로 대신"),
     ],
     "papers": [
         ("Hong, Li, Ni, Scheinkman, Yan (2015)", "NBER", "공매도 잔고를 거래량으로 나눈 잔고 일수가 공매도 비율보다 미래 수익을 더 잘 예측한다", "잔고 일수 정의"),
         ("Boehmer, Jones, Zhang (2008)", "Journal of Finance", "공매도자는 정보가 있는 투자자, 공매도가 몰린 종목은 뒤에 진다", "낮은 잔고 일수 쪽에 더 담는 근거"),
         ("Rapach, Ringgenberg, Zhou (2016)", "Journal of Financial Economics", "시장 전체 공매도는 강력한 하락 예측 신호", "하락장에서 잔고 일수 신호가 약해지는 이유"),
         ("Eisfeldt, Kim, Papanikolaou (2022)", "Review of Financial Studies", "무형자산을 장부에 넣으면 가치 요인이 다시 작동한다", "헤지 다리(무형자산 몫)"),
         ("Grinold (1989)", "Journal of Portfolio Management", "같은 신호라면 기울임을 키운 만큼 초과 수익이 커지고 IR 은 그대로", "기울임 크기 10% → 30%"),
         ("Clarke, de Silva, Thorley (2002)", "Financial Analysts Journal", "롱온리 제약이 신호 전달을 깎는 만큼만 IR 이 줄어든다", "30% 에서 멈춘 이유(40% 는 IR 그대로, 회전율만 늘어남)"),
     ],
     "weak": [
         "확인 검정의 부트스트랩은 통과했지만 결합 비율 0.5는 사전에 정한 값 하나뿐이다. 다른 비율은 보지 않았다.",
         "확인 검정은 시가총액 비례 비중 기준 IR S&P 500 1.37, 나스닥 100 1.38. 실제 지수 비중으로 다시 계산하면 1.34, 1.50(나스닥 100 은 구성종목 빈 4달을 DB 명단으로 메운 98개월).",
         "잔고 일수만으로는 하락장에서 약하다(나스닥 100 하락장 월 −1.92%p). 무형자산 다리가 이걸 −0.90%p 로 줄이지만 없애지는 못한다.",
         "기울임을 30% 로 키워 하락 달 초과 손실도 커졌다(비용 뒤 연율, 나스닥 100 −1.2 → −3.3%p, S&P 500 −0.3 → −0.6%p). 연 회전율도 10% 때의 약 2.7배.",
         "FINRA 공매도 잔고가 2 ~ 3주 늦게 공개된다. 월말 판단에는 그 앞 기준일 값을 쓴다.",
     ]},
    {"id": "rd", "file": "rd.html", "univ": "S&P 500", "fund": "",
     "name": "S&P 500 R&D 자본 기울임",
     "one": "S&P 500 전체를 그대로 들고 가면서, 같은 섹터 안에서 지난 5년 R&D 지출을 쌓은 자본이 큰 회사를 조금 더 담고 작은 회사를 덜 담습니다. 회계는 R&D 를 비용으로 털어 내 장부에 안 잡히는데, 시장이 이 무형 투자를 덜 쳐준다는 데 기댑니다.",
     "rules": [
         ("1. 유니버스", "매달 마지막 거래일(판단일)의 S&P 500 구성 종목 전체. 섹터 = GICS 섹터"),
         ("2. R&D 자본", "최근 5년 연간 R&D 를 1, 0.8, 0.6, 0.4, 0.2 로 깎아 더한 값(해마다 20% 상각) ÷ 총자산. SEC 10-K 에 처음 공시된 값, 판단일 전 접수, 450일 넘으면 없음"),
         ("3. 점수", "같은 섹터 안 순위로 바꿔 R&D 자본이 클수록 1 에 가까운 점수. 자료 없으면 중간 0.5"),
         ("4. 기울임 크기", "액티브 비중 = 지수 비중 × (점수 − 같은 섹터 지수 가중 평균 점수). 섹터마다 더한 몫과 뺀 몫의 합이 0 이라 섹터 비중은 지수와 같음. 지수와 다른 비중의 합 ÷ 2 가 10% 가 되게 크기를 맞춤"),
         ("5. 목표 비중", "지수 비중 + 기울임. 0 아래는 0 으로 두고(공매도 없음) 합이 100% 가 되게 다시 나눔"),
         ("6. 매매", "판단일 종가로 계산, 다음 거래일 종가에 체결, 1개월 보유. 비용 편도 10bp"),
         ("지수 비중", "실제 S&P 500 지수 비중(판단일 기준). 10년 기록은 2020-10 보유 달부터 실제 비중, 그 전은 시가총액 비례로 대신"),
     ],
     "papers": [
         ("Lev, Sougiannis (1996)", "Journal of Accounting and Economics", "R&D 를 자본으로 쌓아 상각하면(5년 안팎) 주가와 이익을 더 잘 설명하고, 쌓인 R&D 자본이 뒤 수익을 예측한다", "R&D 자본 정의(5년, 연 20% 상각)"),
         ("Chan, Lakonishok, Sougiannis (2001)", "Journal of Finance", "R&D 집약도가 높은 회사, 특히 과거 주가가 나빴던 회사의 뒤 수익이 높다", "R&D ÷ 규모 신호의 근거"),
         ("Eberhart, Maxwell, Siddique (2004)", "Journal of Finance", "R&D 를 크게 늘린 회사가 뒤 5년 초과수익을 낸다, 시장이 R&D 이득을 늦게 반영", "왜 수익이 늦게 오는지의 근거"),
     ],
     "weak": [
         "14개 신호를 동시에 검정해 하나만 통과했다(IR 0.67, t 2.10, 시가총액 비례 비중 기준). 실제 지수 비중으로 다시 계산하면 IR 0.64, t 2.01. 우연일 가능성이 있어 표본 밖 12개월 누적이 0보다 커야 유지한다(사전등록).",
         "S&P 500 에서만 통과했다. 나스닥 100 은 대부분 R&D 기업이라 차이가 안 난다.",
         "액티브 비중 10% 짜리 기울임이라 초과수익이 연 1%p 안팎으로 작다.",
     ]},
    {"id": "rrot", "file": "rrot.html", "univ": "S&P 500 · 나스닥 100", "fund": "", "noinject": True,
     "name": "실질금리 성장/가치 전환",
     "one": "10년 실질금리가 3개월 동안 크게 오르면 가치 30종목, 크게 내리면 성장 30종목, 그 사이면 지수를 그대로 들고 갑니다. 금리가 오르면 먼 미래 현금흐름에 기대는 성장주가 더 깎인다는 듀레이션 기전에 기댑니다. 후보 전략(2026-12 보유부터 표본 밖 추적).",
     "rules": [
         ("1. 유니버스", "판단 월말 지수 구성 종목(S&P 500 판, 나스닥 100 판 따로). 한 회사의 두 번째 종류주(GOOG, FOX, NWS)는 뺌"),
         ("2. 점수", "가치 = ( z(장부가 ÷ 시가총액) + z(주당이익 ÷ 주가) + z(매출 ÷ 시가총액) + z(잉여현금흐름 ÷ 시가총액) + z(매출총이익 ÷ 자산) ) ÷ 5. 점수 재료는 모두 S&P 스타일 팩터 값. 장부가 ÷ 시가총액 <span style='color:var(--accent);font-family:var(--mono);font-size:.85em'>Book to Price (BP)</span> = 최근 분기 보통주 자본 ÷ 월말 시가총액. 주당이익 ÷ 주가 <span style='color:var(--accent);font-family:var(--mono);font-size:.85em'>Earnings to Price (EP), Forward Earnings to Price (FwdEPC)</span> = (최근 4개 분기 희석 주당이익 합계 + 올해 회계연도 예상 주당이익 컨센서스) ÷ 2 ÷ 월말 주가. 매출 ÷ 시가총액 <span style='color:var(--accent);font-family:var(--mono);font-size:.85em'>Sales to Price Ratio (SP)</span> = 최근 4개 분기 매출 합계 ÷ 최근 4개 분기 평균 시가총액. 잉여현금흐름 ÷ 시가총액 <span style='color:var(--accent);font-family:var(--mono);font-size:.85em'>Free Cash Flow to Price (FCFP)</span> = 최근 4개 분기 (영업현금흐름 − 설비투자 − 배당) 합계 ÷ 최근 4개 분기 평균 시가총액, 금융, 부동산 제외. 매출총이익 ÷ 자산 <span style='color:var(--accent);font-family:var(--mono);font-size:.85em'>Gross Profit to Assets (GrPftToAst)</span> = 최근 4개 분기 매출총이익 합계 ÷ 총자산 / 성장 = ( z(3년 평균 매출 성장률) + z(3년 주당이익 변화 ÷ 주가) + z(12개월 주가 수익률, 최근 1개월 제외) ) ÷ 3. 3년 평균 매출 성장률 <span style='color:var(--accent);font-family:var(--mono);font-size:.85em'>3Y Average Annual Sales Growth (3YAvgAnnSalesGrw)</span> = 최근 3년 각 1년 매출 성장률의 평균(1년 매출 = 4개 분기 합계, 올해 ÷ 1년 전 − 1, 1년 전 ÷ 2년 전 − 1, 2년 전 ÷ 3년 전 − 1 의 평균). 3년 주당이익 변화 ÷ 주가 <span style='color:var(--accent);font-family:var(--mono);font-size:.85em'>3Y Chg in Earnings to Price (PAdjChg3YEPS)</span> = (최근 4개 분기 희석 주당이익 합계 − 3년 전 같은 값) ÷ 기준일 주가. 주당이익은 특별손익 제외. 12개월 주가 수익률, 최근 1개월 제외 <span style='color:var(--accent);font-family:var(--mono);font-size:.85em'>12M - 1M Price Momentum (PM12M1M)</span> = 1개월 전 월말 주가 ÷ 13개월 전 월말 주가 − 1 / z(x) = (x − 지수 안 평균) ÷ 지수 안 표준편차, x 는 상하위 10% 에서 자름"),
         ("3. 바구니", "점수 상위 30종목씩, 시가총액 가중, 한 종목 20% 상한. 비중 1% 미만 종목은 사지 않고 그 몫은 남은 종목에 다시 나눔"),
         ("4. 국면", "DFII10 판단 월말 − 3개월 전 월말 ≥ +0.20%p → 가치 100%, ≤ −0.20%p → 성장 100%, 그 사이 → 지수 그대로. 단, 가치로 나와도 신용 스프레드(FRED BAA10Y: 투자등급 하단 회사채 금리 − 10년 국채 금리)가 판단 월말에 3개월 전보다 +0.20%p 이상 벌어졌으면 가치 바구니를 쉬고 지수 그대로(기업 신용이 나빠질 때 은행, 카드사, 정유 같은 경기 민감 가치주가 더 크게 빠짐)"),
         ("5. 매매", "월말 판단, 다음 달 첫 거래일 종가 체결(첫날 하루는 지난 달 보유). 매매 비용 0"),
         ("6. 수익 계산", "전략 = 종목 총수익(종가 + 배당 재투자, 분할 조정). 지수 = 지수 총수익(TR). 10년 기록과 월별 값은 사내 DB 의 S&P 500 TR(SPXT), 나스닥 100 TR(XNDX) 블룸버그 종가. 날마다 추적은 S&P 500 은 ^SP500TR, 나스닥 100 은 공개 일간 TR 이 없어 QQQ 수정 종가로 잇고 월말에 XNDX 로 바꿔 씀. 지수 국면에 들고 가는 몫은 같은 지수 TR. 10년 기록과 일간 추적 모두 달력 월(월말 종가 → 월말 종가) 기준"),
     ],
     "papers": [
         ("Lettau, Wachter (2007)", "Journal of Finance", "성장주 = 긴 듀레이션 자산이라 할인율 충격에 더 크게 움직인다는 설명으로 가치 프리미엄을 모형화", "금리가 오르면 가치, 내리면 성장의 기전"),
         ("Dechow, Sloan, Soliman (2004)", "Review of Accounting Studies", "재무제표로 잰 주식 듀레이션이 길수록 할인율에 민감", "성장 바구니 = 긴 듀레이션"),
         ("Novy-Marx (2013)", "Journal of Financial Economics", "매출총이익 ÷ 자산으로 잰 수익성이 높은 회사가 수익률이 높고, 가치와 함께 쓰면 가치 전략 성과가 크게 좋아짐", "가치 점수에 총이익 ÷ 자산을 더함"),
     ],
     "weak": [
         "문턱 ±0.20%p 는 랩 확인 검정에서 정한 값이고 바구니 크기, 비중 방식은 변형 8개 중 고른 조합이다.",
         "성장 국면 이득의 상당 부분이 NVDA 한 종목이다(20% 상한 뒤에도).",
         "총이익 ÷ 자산은 여러 수익성 재료 중 10년 기록을 보고 고른 것이라(ROE 를 넣으면 나빠짐) 기록이 조금 낙관적일 수 있다.",
     ]},
]

CSS = """<style>
  .gd{border:1px solid var(--line);background:var(--panel);margin:0 0 22px}
  .gd>summary{cursor:pointer;padding:12px 16px;font-weight:700;list-style:none}
  .gd>summary::-webkit-details-marker{display:none}
  .gd>summary:after{content:'펼치기 ▾';float:right;font-weight:400;font-size:.8rem;color:var(--muted)}
  .gd[open]>summary:after{content:'접기 ▴'}
  .gd .gb{padding:0 16px 14px}
  .gd h3{font-size:.86rem;margin:14px 0 6px;color:var(--ink)}
  .gd table{border-collapse:collapse;width:100%;font-size:.86rem}
  .gd td,.gd th{border-top:1px solid var(--line-soft);padding:7px 8px;text-align:left;vertical-align:top;line-height:1.6}
  .gd th{color:var(--muted);font-weight:600;font-size:.78rem;white-space:nowrap}
  .gd td.k{white-space:nowrap;font-weight:600;width:6.5em}
  .gd ul{margin:4px 0 0;padding-left:1.2em;font-size:.86rem;line-height:1.7}
  .gd .one{font-size:.92rem;margin:0 0 4px}
</style>"""


TREE_ASSET = io.open(os.path.join(ROOT, "build", "tree_asset.html"), encoding="utf-8").read()   # 나무 그림(자료 = build/strategy_tree.py) 2026-12-07


def esc(s):
    return html.escape(s, quote=False)


def guide_html(g, open_=True):
    r = "".join('<tr><td class="k">%s</td><td>%s</td></tr>' % (esc(a), esc(b)) for a, b in g["rules"])
    p = "".join('<tr><td>%s<br><span style="color:var(--muted);font-size:.78rem">%s</span></td><td>%s</td><td>%s</td></tr>'
                % (esc(a), esc(j), f.replace('&', '&amp;') if '<b>' in f else esc(f), esc(u)) for a, j, f, u in g["papers"])
    w = "".join("<li>%s</li>" % esc(x) for x in g["weak"])
    return ('<details class="gd"%s><summary>전략 설명서</summary><div class="gb">'
            '<p class="one">%s</p>'
            '<h3>데이터에서 결과까지</h3><div class="ptree" data-tree="%s"></div>'
            '<h3>규칙</h3><table>%s</table>'
            '<h3>근거 논문</h3><table><tr><th>논문</th><th>찾은 것</th><th>이 전략에서 쓰는 곳</th></tr>%s</table>'
            '<h3>약점, 언제 지나</h3><ul>%s</ul></div></details>') % (" open" if open_ else "", esc(g["one"]), g["id"], r, p, w)


def inject(g, gs=None):
    p = os.path.join(ROOT, g["file"])
    s = io.open(p, encoding="utf-8").read()
    if gs and len(gs) > 1:
        body = "".join('<div class="gu" data-gu="%s"%s>%s</div>' % (x["tab"], "" if j == 0 else " hidden", guide_html(x)) for j, x in enumerate(gs))
    else:
        body = guide_html(g)
    block = B + "\n" + CSS + "\n" + TREE_ASSET + "\n" + body + "\n" + E
    if B in s:
        s = re.sub(re.escape(B) + ".*?" + re.escape(E), lambda m: block, s, flags=re.S)
    else:  # 첫 설치 — 첫 <section 앞에
        i = s.index("<section", s.index('id="main"'))
        s = s[:i] + block + "\n\n  " + s[i:]
    io.open(p, "w", encoding="utf-8", newline="\n").write(s)


HUB_MAIN = """
<main class="wrap wide" id="main">
  <nav class="crumb" aria-label="위치"><a href="index.html">여두 전략 랩</a> · 전략</nav>
  <h1>완성 전략</h1>
  <p class="lede">사전에 정한 확인 검정을 통과하고 <b>표본 밖 추적</b>을 시작한 전략만 여기에 둡니다. 성과는 모두 <b>전략 100% 기준</b>입니다. 성장 전환과 주식 보상 전략은 선별 종목만 들고 간 값이고(펀드는 이를 NAV 10% 로 담음),
    잔고 일수 + 무형자산과 R&amp;D 자본은 지수 전체를 섹터 안에서 기울인 포트폴리오 그 자체입니다. 실질금리 성장/가치 전환은 후보 단계로, 30종목 바구니 그 자체입니다. 아직 후보인 전략은 연구실 메뉴의 <a href="strat.html">후보 전략</a>에 있습니다.</p>
  <h2 class="lbl">전략 결합 나무</h2>
  <p class="lede" style="margin-top:0">전략 여럿을 함께 쓰면 어떻게 되는지 나무 그림으로 봅니다. 데이터에서 전략마다 나무가 자라고, 각 결과를 합쳐 최종 결과가 나옵니다. 지수와 전략을 고르면 결합 성과를 바로 다시 계산합니다.</p>
  <div class="forest" id="forest"><p>불러오는 중…</p></div>
  <h2 class="lbl">전략별 카드</h2>
  <div class="cards" id="cards"><p>불러오는 중…</p></div>
  <h2 class="lbl">전략 설명서</h2>
  @@GUIDES@@
  <p class="foot">백테스트 = 시점정합 구성 종목, 월말 판단 다음 거래일 체결, 비용 차감. 표본 밖 = 체결일 이후 실제 판단으로 쌓은 기록. 운용 참고용이며 투자 권유가 아닙니다.</p>
</main>
<script>
(function(){
  function $(i){ return document.getElementById(i); }
  function f(v,d){ return v==null?'—':(v>0?'+':'')+Number(v).toFixed(d==null?2:d); }
  function esc(s){ return String(s==null?'':s).replace(/[&<>]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;'}[c];}); }
  function live(m){ var a=(m||[]).filter(function(x){return x.src==='live';}); if(!a.length) return null;
    var c=1,b=1; a.forEach(function(x){ c*=1+x.fund/100; b*=1+x.bench/100; }); return {n:a.length, ex:(c-b)*100, from:a[0].m}; }
  function card(o){
    return '<a class="card" href="'+o.file+'"><div class="ct"><span class="u">'+esc(o.univ)+'</span>'+(o.fund?'<span class="u">'+o.fund+'</span>':'')+'</div>'+
      '<h3>'+esc(o.name)+'</h3><p class="st"><b>이번 달</b> '+o.state+'</p>'+
      '<div class="nums"><div><span>표본 밖 누적 초과</span><b>'+o.live+'</b></div><div><span>10년 연 초과</span><b>'+o.ex+'</b></div><div><span>10년 IR</span><b>'+o.ir+'</b></div></div>'+
      '<p class="go">전략 보기 →</p></a>';
  }
  Promise.all(['sgc_track','sbc_track','strat_track','tilt_bt','rrot','sgc_track_ndx','sbc_track_spx'].map(function(n){
    return fetch('data/'+n+'.json',{cache:'no-cache'}).then(function(r){return r.ok?r.json():null;}).catch(function(){return null;}); }))
  .then(function(D){
    var st=D[2],bt=D[3],out=[];
    // 2026-12-07 사용자: 두 지수 판 모두, S&P 500 먼저
    [[D[0],'sgc.html','S&P 500','2A81'],[D[5],'sgc.html#u=ndx','나스닥 100','']].forEach(function(a){ var sg=a[0]; if(!sg) return;
      var sh=sg.shares||{}, l=live(sg.monthly), y=(sg.bt_sum||{}).y10||{}, e=Math.round((sh.E||0)*100), v=Math.round((sh.V||0)*100);
      out.push(card({file:a[1],univ:a[2],fund:a[3],name:'성장 전환',
        state:'기대성장 '+e+'% · 가치주 '+v+'% ('+esc(sg.exec_date||'')+' 체결)',
        live:l?f(l.ex)+'%p <small>'+l.n+'개월</small>':'시작 전', ex:f(y.ex)+'%p', ir:y.ir==null?'—':y.ir.toFixed(2)})); });
    var kd={0:'기울임 끔',1:'세기 1',2:'세기 2'};
    [[D[6],'sbc.html#u=spx','S&P 500',''],[D[1],'sbc.html#u=ndx','나스닥 100','2Z30']].forEach(function(a){ var sb=a[0]; if(!sb) return;
      var l2=live(sb.monthly), y2=(sb.bt_sum||{}).y10||{};
      out.push(card({file:a[1],univ:a[2],fund:a[3],name:'주식 보상 전략',
        state:(kd[sb.k]||('세기 '+sb.k))+' · '+(sb.n_hold||'—')+'종목 ('+esc(sb.exec_date||'')+' 체결)',
        live:l2?f(l2.ex)+'%p <small>'+l2.n+'개월</small>':'시작 전', ex:f(y2.ex)+'%p', ir:y2.ir==null?'—':y2.ir.toFixed(2)})); });
    function tstat(id){ var mm={}; (((bt||{}).s||{})[id]||[]).forEach(function(r){mm[r.m]={f:r.bench+r.ex,b:r.bench};});
      var s=(st.strats||[]).filter(function(x){return x.id===id;})[0]||{}; (s.hist||[]).forEach(function(r){mm[r.m]={f:r.fund,b:r.bench};});
      var ks=Object.keys(mm).sort().slice(-120), n=ks.length; if(n<12) return {s:s};
      var F=1,B=1,ex=[]; ks.forEach(function(k){F*=1+mm[k].f/100;B*=1+mm[k].b/100;ex.push((mm[k].f-mm[k].b)/100);});
      var mu=ex.reduce(function(a,c){return a+c;},0)/n, sd=Math.sqrt(ex.reduce(function(a,c){return a+(c-mu)*(c-mu);},0)/(n-1));
      var lc=1,lb=1,ln=(s.hist||[]).length; (s.hist||[]).forEach(function(r){lc*=1+r.fund/100;lb*=1+r.bench/100;});
      return {s:s, ex:(Math.pow(F,12/n)-Math.pow(B,12/n))*100, ir:sd?mu/sd*Math.sqrt(12):null, from:ks[0], n:n, live:ln?{n:ln,ex:(lc-lb)*100}:null}; }
    function tcard(id,file,univ,name){ var o=tstat(id), s=o.s;
      out.push(card({file:file,univ:univ,fund:'',name:name,
        state:'섹터 중립 기울임 · 액티브 '+(s.active_share!=null?(s.active_share*100).toFixed(1)+'%':'—')+(st.exec_date?' ('+esc(st.exec_date)+' 체결)':''),
        live:o.live?f(o.live.ex)+'%p <small>'+o.live.n+'개월</small>':'시작 전',
        ex:o.ex==null?'—':f(o.ex)+'%p'+(o.n<120?' <small>'+o.from.slice(0,4)+'~</small>':''), ir:o.ir==null?'—':o.ir.toFixed(2)})); }
    if(st&&bt){ tcard('spx_dtck','dtck.html','S&P 500','잔고 일수 + 무형자산 헤지'); tcard('ndx_dtck','dtck.html','나스닥 100','잔고 일수 + 무형자산 헤지');
      tcard('spx_rd','rd.html','S&P 500','R&D 자본 기울임'); }
    var rr=D[4], TXR={'가치':'가치 30종목','성장':'성장 30종목','가치+성장':'지수 그대로'};
    if(rr) [['SPX','S&P 500','spx'],['NDX','나스닥 100','ndx']].forEach(function(a){ var X=rr[a[0]]; if(!X) return;
      var R=X.rows.slice(-120), n=R.length, F=1,B=1,ex=[]; R.forEach(function(r){F*=1+r.fund/100;B*=1+r.bench/100;ex.push((r.fund-r.bench)/100);});
      var mu=ex.reduce(function(x,c){return x+c;},0)/n, sd=Math.sqrt(ex.reduce(function(x,c){return x+(c-mu)*(c-mu);},0)/(n-1));
      var L=X.rows.filter(function(r){return r.src==='추적';}), lc=1,lb=1; L.forEach(function(r){lc*=1+r.fund/100;lb*=1+r.bench/100;}); var d=X.decision||{};
      out.push(card({file:'rrot.html#u='+a[2],univ:a[1],fund:'후보',name:'실질금리 성장/가치 전환',
        state:(TXR[d.pick]||'—')+' · 실질금리 3개월 '+f(d.d3)+'%p ('+esc(d.hold_month||'')+' 보유)',
        live:L.length?f((lc-lb)*100)+'%p <small>'+L.length+'개월</small>':'시작 전',
        ex:f((Math.pow(F,12/n)-Math.pow(B,12/n))*100)+'%p', ir:sd?(mu/sd*Math.sqrt(12)).toFixed(2):'—'})); });
    $('cards').innerHTML=out.join('')||'<p>자료를 불러오지 못했습니다.</p>';
  });
})();
</script>
"""

HUB_CSS = """<style>
  .cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:12px;margin:8px 0 28px}
  .card{display:block;border:1px solid var(--line);background:var(--panel);padding:14px 16px;color:inherit;text-decoration:none}
  .card:hover{border-color:var(--accent)}
  .card .ct{display:flex;gap:6px}
  .card .u{font-size:.72rem;color:var(--muted);border:1px solid var(--line);padding:1px 6px}
  .card h3{font-size:1.05rem;margin:8px 0 6px}
  .card .st{font-size:.84rem;color:var(--ink-2);margin:0 0 10px;min-height:2.6em}
  .card .nums{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;border-top:1px solid var(--line-soft);padding-top:10px}
  .card .nums span{display:block;font-size:.7rem;color:var(--muted)}
  .card .nums b{font-family:var(--mono);font-size:1.02rem}
  .card .nums small{font-size:.68rem;color:var(--muted);font-weight:400}
  .card .go{font-size:.8rem;color:var(--accent);margin:10px 0 0}
  .foot{color:var(--muted);font-size:.8rem;margin-top:14px;line-height:1.7}
</style>"""


def hub():
    src = io.open(os.path.join(ROOT, "short.html"), encoding="utf-8").read()
    s = src.replace("short.html", "strategies.html")
    s = re.sub(r"<title>[^<]*</title>", "<title>여두 · 완성 전략</title>", s, count=1)
    s = re.sub(r'(<meta name="description" content=")[^"]*', r"\1완성 전략 4개의 이번 달 판단, 규칙, 근거 논문, 표본 밖 추적과 약점", s, count=1)
    s = re.sub(r'(<meta property="og:title" content=")[^"]*', r"\1여두 · 완성 전략", s, count=1)
    s = re.sub(r'(<meta property="og:description" content=")[^"]*', r"\1완성 전략 4개의 이번 달 판단, 규칙, 근거 논문, 표본 밖 추적과 약점", s, count=1)
    s = re.sub(r'(<meta name="twitter:title" content=")[^"]*', r"\1여두 · 완성 전략", s, count=1)
    s = re.sub(r'(<meta name="twitter:description" content=")[^"]*', r"\1완성 전략 4개의 이번 달 판단, 규칙, 근거 논문, 표본 밖 추적과 약점", s, count=1)
    # 페이지 전용 마지막 <style> 를 허브 것으로
    i = s.rindex("<style>", 0, s.index("</head>")); j = s.index("</style>", i) + len("</style>")
    s = s[:i] + HUB_CSS + "\n" + CSS + s[j:]
    i = s.index("<main"); j = s.index("</body>")
    guides = "\n  ".join('<h3 style="margin:18px 0 6px">%s</h3>' % esc(g["name"]) + guide_html(g, open_=False) for g in GUIDES)
    s = s[:i] + HUB_MAIN.replace("@@GUIDES@@", guides).strip() + "\n" + TREE_ASSET + "\n\n" + s[j:]
    io.open(os.path.join(ROOT, "strategies.html"), "w", encoding="utf-8", newline="\n").write(s)


if __name__ == "__main__":
    byf = {}
    for g in GUIDES:
        if not g.get("noinject"): byf.setdefault(g["file"], []).append(g)   # rrot.html 은 페이지 안에 자기 설명서가 있음
    for f, gs in byf.items(): inject(gs[0], gs)
    hub()
    import subprocess; subprocess.run([sys.executable, os.path.join(ROOT, "build", "sync_nav.py")], check=True, capture_output=True)   # 허브는 short.html 셸을 복사하므로 메뉴를 정본으로 다시 맞춘다
    import subprocess; subprocess.run([sys.executable, os.path.join(ROOT, "build", "pdf_kit.py")], check=True, capture_output=True)   # PDF 버튼(머리 구간)
    print("strategies.html + 설명서 %d곳 갱신" % len(GUIDES))
