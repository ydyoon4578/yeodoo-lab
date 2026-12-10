# 조건별 종목 리스트(lists.html) — 판정 기준은 원 논문 또는 지표 창안자가 제시한 값만 쓴다(근거 없는 경계값 금지).
# 입력: data/stocks.json(종목, 섹터, 시가총액 억$), data/sd/<T>.json(일별 종가, 고가, 저가, 거래량, Yahoo), data/bench_px.json(지수), data/short.json(FINRA 잔고 일수).
# 출력: data/chip_lists.json, lists.html(셸은 short.html 에서 가져옴 — 메뉴는 sync_nav 가 다시 씀).
import io, json, os, re, sys
import numpy as np
try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
P = lambda *a: os.path.join(ROOT, *a)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from refresh_stocks import rsi, boll, adx, sma

NW = 13   # 주간 사진 수: 기준일과 그 앞 12주(같은 요일, 7일 간격의 마지막 거래일)
NVR = 75  # 거래량 순위를 계산할 최근 거래일 수(사진 13장을 덮도록)
# 상태 조건 = 지금 그 상태인 종목(몇 주째인지로 정렬), 사건 조건 = 며칠짜리 신호라 지난 4주 발생 기록으로 보여 준다
STATE = ("52주 신고가 근접", "52주 신저가 근접", "모멘텀", "모멘텀 패자", "200일선 위", "200일선 아래", "거래량 상위", "거래량 하위")   # 느린 조건(몇 달 단위)
# 회의표 세트: 같은 재료의 반대 방향 둘(▲ 더 오름, ▼ 덜 오름). 1줄 = 느린 조건(몇 달 단위), 2줄 = 빠른 신호(몇 주 단위)
SETS = [("slow", "52주 신고가/신저가", "52주 신고가 근접", "52주 신저가 근접"), ("slow", "12개월 모멘텀", "모멘텀", "모멘텀 패자"),
        ("slow", "200일 이동평균", "200일선 위", "200일선 아래"), ("slow", "거래량", "거래량 상위", "거래량 하위"),
        ("fast", "1주 반전", "1주 급락", "1주 급등"), ("fast", "RSI", "RSI 과매도", "RSI 과매수"), ("fast", "이동평균 크로스", "골든크로스", "데드크로스")]
# 회의표 10종목 채우기: 기준을 넘은 종목이 10개가 안 되면 기준에 가장 가까운 종목으로 채운다(표에서 회색). (열, 1=큰 값이 가까움/-1=작은 값이 가까움, 채울 수 있는 한계)
FILL = {}   # 2026-12-10 사용자: 채운 칸 대신 판정 기준을 순위로 바꿔 늘 10종목 이상

# (이름, 쉬운 설명, 판정 기준, 근거, 표 지표 이름, 지표 열, 형식, 세기 정렬 1=큰 값 먼저/-1=작은 값 먼저, 세기 순서 문구)
#   판정은 kind 로: ("abs", 함수) = 종목 하나만 보고 / ("top", 열, 비율) = 전체 종목 중 위쪽 비율 / ("bot", 열, 비율) = 아래쪽 비율
FX = {'거래급증': '평소보다 거래량이 크게 늘었던 종목은 그 뒤 1개월에서 100일 동안 수익률이 높았다(거래량 프리미엄). 논문처럼 종목 자기 지난 50주 거래량과 비교해 상위 10% 인 주를 고른다. 관심이 몰리면서 새 매수자가 들어오는 효과로 설명한다.', '과매수': '지난 1~2주 많이 오른 종목은 다음 주에 되밀리는 경향이 있었다(주간 반전, 미국 개별 종목). 논문처럼 1주 수익률로 고른다.', '과매도': '지난 1~2주 많이 빠진 종목은 다음 주에 되오르는 경향이 있었다(주간 반전, 미국 개별 종목). 논문처럼 1주 수익률로 고른다.', '52주 고점 근접': '주가가 52주 고점에 가까운 종목은 그 뒤 6개월에서 12개월 수익률이 높았다. 고점 근처에서는 투자자가 새 소식을 늦게 반영해 오름세가 이어진다고 설명한다. 이 효과는 나중에 되돌려지지 않았다.', '모멘텀': '지난 3개월에서 12개월 동안 많이 오른 종목은 그 뒤 3개월에서 12개월에도 덜 오른 종목보다 월 1% 안팎 더 올랐다. 2년에서 3년 뒤에는 일부 되돌려졌다.', '단기 낙폭': '지난 1개월 수익률이 가장 낮았던 종목은 다음 달 수익률이 높았고, 가장 높았던 종목은 낮았다(1개월 반전). 짧은 기간의 과잉 반응이 되돌려진다고 설명한다.', '200일선 아래': '다우지수 90년 자료에서 주가가 200일 이동평균 아래에 있을 때는 위에 있을 때보다 그 뒤 수익률이 낮고 변동성이 컸다.', '골든크로스': '다우지수 90년 자료에서 이동평균을 위로 뚫은 매수 신호 뒤의 수익이 매도 신호 뒤보다 높았다. 50일선과 200일선 조합은 업계 관행이다.', '데드크로스': '다우지수 90년 자료에서 이동평균을 아래로 뚫은 매도 신호 뒤의 수익이 매수 신호 뒤보다 낮았다. 50일선과 200일선 조합은 업계 관행이다.', '공매도 과밀': '공매도 잔고를 하루 거래량으로 나눈 값(잔고 일수)이 높은 종목은 그 뒤 수익률이 낮았다. 상위와 하위의 차이는 월 1% 남짓이었고, 공매도 비율 자체보다 잘 맞았다.', '52주 고점에서 멂': '주가가 52주 고점에서 멀리 떨어진 종목(하위 30%)은 그 뒤 6개월에서 12개월 수익률이 낮았다. 52주 고점 근접의 반대편이다.', '모멘텀 패자': '지난 3개월에서 12개월 동안 많이 빠진 종목은 그 뒤 3개월에서 12개월에도 많이 오른 종목보다 월 1% 안팎 덜 올랐다. 모멘텀의 반대편이다.', '200일선 위': '다우지수 90년 자료에서 주가가 200일 이동평균 위에 있을 때는 아래에 있을 때보다 그 뒤 수익률이 높고 변동성이 작았다.', '단기 급등': '지난 1개월 수익률이 가장 높았던 종목은 다음 달 수익률이 낮았다(1개월 반전). 짧은 기간의 과잉 반응이 되돌려진다고 설명한다.'}

CH = [
  ("거래량 상위", "평소보다 거래가 크게 늘어난 종목", "이번 주 거래량이 자기 지난 50주 중 상위 10%(5위 안), 배율 큰 순",
   "Gervais, Kaniel, Mingelgrin (2001), The High-Volume Return Premium, Journal of Finance 56(3)",
   "평소 주간 대비", "vx", "x", 1, "평소 주간 거래량 대비 배율 높은 순", ("abs", lambda s: s.get("vrk") is not None and s["vrk"] <= 5)),
  ("1주 급등", "지난 1주 가장 많이 오른 종목", "1주 수익률 전체 종목 중 상위 10%",
   "Lehmann (1990), Fads, Martingales, and Market Efficiency, Quarterly Journal of Economics 105(1)",
   "1주 수익률", "r1w", "p", 1, "1주 수익률 높은 순", ("top", "r1w", .10)),
  ("1주 급락", "지난 1주 가장 많이 빠진 종목", "1주 수익률 전체 종목 중 하위 10%",
   "Lehmann (1990), Fads, Martingales, and Market Efficiency, Quarterly Journal of Economics 105(1)",
   "1주 수익률", "r1w", "p", -1, "1주 수익률 낮은 순", ("bot", "r1w", .10)),
  ("모멘텀", "지난 1년 동안 가장 많이 오른 종목", "12개월 수익률(최근 1개월 제외) 전체 종목 중 상위 10%",
   "Jegadeesh, Titman (1993), Returns to Buying Winners and Selling Losers, Journal of Finance 48(1)",
   "12개월(1개월 제외)", "mom", "p", 1, "12개월 수익률 높은 순", ("top", "mom", .10)),
  ("모멘텀 패자", "지난 1년 동안 가장 많이 빠진 종목", "12개월 수익률(최근 1개월 제외) 전체 종목 중 하위 10%",
   "Jegadeesh, Titman (1993), Returns to Buying Winners and Selling Losers, Journal of Finance 48(1)",
   "12개월(1개월 제외)", "mom", "p", -1, "12개월 수익률 낮은 순", ("bot", "mom", .10)),
  ("200일선 위", "장기 추세선 위에 있는 종목", "종가가 200일 이동평균보다 1% 넘게 위",
   "Brock, Lakonishok, LeBaron (1992), Simple Technical Trading Rules and the Stochastic Properties of Stock Returns, Journal of Finance 47(5)",
   "200일선 대비", "d200", "p", 1, "200일선 위로 많이 오른 순", ("abs", lambda s: s.get("d200") is not None and s["d200"] > 1)),
  ("200일선 아래", "장기 추세선 아래로 내려간 종목", "종가가 200일 이동평균보다 1% 넘게 아래",
   "Brock, Lakonishok, LeBaron (1992), Simple Technical Trading Rules and the Stochastic Properties of Stock Returns, Journal of Finance 47(5)",
   "200일선 대비", "d200", "p", -1, "200일선 아래로 많이 빠진 순", ("abs", lambda s: s.get("d200") is not None and s["d200"] < -1)),
  ("골든크로스", "최근 4주 안에 장기 추세가 위로 돌아선 종목", "50일선이 200일선보다 1% 넘게 위로 올라선 지 20거래일 안, 두 선 간격 큰 순",
   "Brock, Lakonishok, LeBaron (1992), Simple Technical Trading Rules and the Stochastic Properties of Stock Returns, Journal of Finance 47(5), 1% 띠; 50일선과 200일선은 Murphy (1999) 관행",
   "50일선 ÷ 200일선", "gap", "p", 1, "두 선 간격 큰 순", ("abs", lambda s: s.get("bup") is not None and s["bup"] <= 19)),
  ("데드크로스", "최근 4주 안에 장기 추세가 아래로 돌아선 종목", "50일선이 200일선보다 1% 넘게 아래로 내려간 지 20거래일 안, 두 선 간격 큰 순",
   "Brock, Lakonishok, LeBaron (1992), Simple Technical Trading Rules and the Stochastic Properties of Stock Returns, Journal of Finance 47(5), 1% 띠; 50일선과 200일선은 Murphy (1999) 관행",
   "50일선 ÷ 200일선", "gap", "p", -1, "두 선 간격 큰 순", ("abs", lambda s: s.get("bdn") is not None and s["bdn"] <= 19)),
  ("거래량 하위", "평소보다 거래가 크게 줄어든 종목", "이번 주 거래량이 자기 지난 50주 중 하위 10%(46위 아래), 배율 작은 순",
   "Gervais, Kaniel, Mingelgrin (2001), The High-Volume Return Premium, Journal of Finance 56(3)",
   "평소 주간 대비", "vx", "x", -1, "평소 주간 거래량 대비 배율 낮은 순", ("abs", lambda s: s.get("vrk") is not None and s["vrk"] >= 46)),
  ("52주 신고가 근접", "1년 중 가장 높은 가격에 가장 가까운 종목", "주가 ÷ 52주 고점 비율이 전체 종목 중 상위 10%",
   "George, Hwang (2004), The 52-Week High and Momentum Investing, Journal of Finance 59(5)",
   "52주 고점 대비", "hi52", "p", 1, "52주 고점에 가까운 순", ("top", "hi52", .10)),
  ("52주 신저가 근접", "1년 중 가장 낮은 가격에 가장 가까운 종목", "주가 ÷ 52주 저점 비율이 전체 종목 중 하위 10%",
   "George, Hwang (2004), The 52-Week High and Momentum Investing, Journal of Finance 59(5)",
   "52주 저점 대비", "lo52", "p", -1, "52주 저점에 가까운 순", ("bot", "lo52", .10)),
  ("RSI 과매수", "짧은 기간 오름세가 과열된 종목", "RSI(14일) 70 이상, RSI 높은 순",
   "Wilder (1978), New Concepts in Technical Trading Systems; Wong, Manzur, Chew (2003), How Rewarding Is Technical Analysis? Evidence from Singapore Stock Market, Applied Financial Economics 13(7)",
   "RSI", "rsi", "n", 1, "RSI 높은 순", ("abs", lambda s: s.get("rsi") is not None and s["rsi"] >= 70)),
  ("RSI 과매도", "짧은 기간 내림세가 과열된 종목", "RSI(14일) 30 이하, RSI 낮은 순",
   "Wilder (1978), New Concepts in Technical Trading Systems; Wong, Manzur, Chew (2003), How Rewarding Is Technical Analysis? Evidence from Singapore Stock Market, Applied Financial Economics 13(7)",
   "RSI", "rsi", "n", -1, "RSI 낮은 순", ("abs", lambda s: s.get("rsi") is not None and s["rsi"] <= 30)),
]

# 회의표 한 줄 요지: (논문이 말한 그 뒤 방향 1=더 오름, -1=덜 오름, 0=방향 없음 또는 검증 없음, 요지, 짧은 출처)
BR = {"52주 고점 근접": (1, "그 뒤 6~12개월 더 오름. 고점 근처에선 좋은 소식이 늦게 반영된다", "George, Hwang 2004"),
      "52주 고점에서 멂": (-1, "고점에서 먼 하위 30% 는 그 뒤 6~12개월 덜 오름", "George, Hwang 2004"),
      "모멘텀": (1, "그 뒤 3~12개월 월 1% 안팎 더 오름. 2~3년 뒤 일부 되돌림", "Jegadeesh, Titman 1993"),
      "모멘텀 패자": (-1, "지난 1년 가장 많이 빠진 종목은 그 뒤 3~12개월 덜 오름", "Jegadeesh, Titman 1993"),
      "200일선 위": (1, "위에 있을 때 그 뒤 수익이 높고 변동성이 작았다", "Brock 외 1992"),
      "단기 급등": (-1, "지난 1개월 가장 많이 오른 종목은 다음 달 되밀렸다(1개월 반전)", "Jegadeesh 1990"),
      "200일선 아래": (-1, "아래에 있을 때 그 뒤 수익이 낮고 변동성이 컸다", "Brock 외 1992"),
      "공매도 과밀": (-1, "잔고 일수가 긴 종목은 그 뒤 수익이 낮았다(상하위 차 월 1% 남짓)", "Hong 외 2016"),
      "거래급증": (1, "거래가 크게 늘었던 종목은 그 뒤 1개월~100일 더 올랐다", "Gervais 외 2001"),
      "과매수": (-1, "1~2주 많이 오른 종목은 다음 주 되밀렸다(주간 반전)", "Lehmann 1990"),
      "과매도": (1, "1~2주 많이 빠진 종목은 다음 주 되올랐다(주간 반전)", "Lehmann 1990"),
      "단기 낙폭": (1, "지난 1개월 가장 많이 빠진 종목은 다음 달 되올랐다(1개월 반전)", "Jegadeesh 1990"),
      "골든크로스": (1, "이동평균 위로 1% 넘게 뚫은 매수 신호 뒤 수익이 높았다. 50/200일은 관행", "Brock 외 1992"),
      "데드크로스": (-1, "이동평균 아래로 1% 넘게 뚫은 매도 신호 뒤 수익이 낮았다. 50/200일은 관행", "Brock 외 1992")}

# 2026-12-10 조건 바꿈: 양 끝단(상위 10%, 하위 10%)을 보도록. 1개월 반전, 공매도 과밀 뺌
for _o, _n in (("거래급증", "거래량 상위"), ("과매수", "1주 급등"), ("과매도", "1주 급락")):
    FX[_n] = FX.pop(_o); BR[_n] = BR.pop(_o)
for _k in ("단기 낙폭", "단기 급등", "공매도 과밀", "52주 고점 근접", "52주 고점에서 멂"):
    FX.pop(_k, None); BR.pop(_k, None)
FX.update({"거래량 하위": "평소보다 거래량이 크게 줄었던 종목은 그 뒤 수익률이 낮았다(거래량 프리미엄의 반대편). 종목 자기 지난 50주 거래량과 비교해 하위 10% 인 주를 고른다.",
           "52주 신고가 근접": "주가가 52주 고점에 가까운 종목은 그 뒤 6개월에서 12개월 수익률이 높았다. 고점 근처에서는 투자자가 새 소식을 늦게 반영해 오름세가 이어진다고 설명한다. 양 끝단을 보려고 상위 10% 만 고른다.",
           "52주 신저가 근접": "52주 고점에서 가장 먼 종목은 그 뒤 6개월에서 12개월 수익률이 낮았다. 저점 근처 종목이 그 끝단이라 52주 저점에 가장 가까운 하위 10% 를 고른다.",
           "RSI 과매수": "RSI 70 이상은 지표 창안자가 과열로 본 기준이다. 미국 밖 시장 검정에서 RSI 신호의 초과 수익은 작거나 없었다. 방향은 창안자 해석(되밀림)을 따른다.",
           "RSI 과매도": "RSI 30 이하는 지표 창안자가 침체로 본 기준이다. 미국 밖 시장 검정에서 RSI 신호의 초과 수익은 작거나 없었다. 방향은 창안자 해석(되오름)을 따른다."})
BR.update({"거래량 하위": (-1, "거래가 크게 줄었던 종목은 그 뒤 덜 올랐다", "Gervais 외 2001"),
           "52주 신고가 근접": (1, "그 뒤 6~12개월 더 오름. 고점 근처에선 좋은 소식이 늦게 반영된다", "George, Hwang 2004"),
           "52주 신저가 근접": (-1, "고점에서 가장 먼 종목은 그 뒤 6~12개월 덜 오름", "George, Hwang 2004"),
           "RSI 과매수": (-1, "70 이상 = 과열, 되밀림(창안자 해석). 검정 근거는 약함", "Wilder 1978, Wong 외 2003"),
           "RSI 과매도": (1, "30 이하 = 침체, 되오름(창안자 해석). 검정 근거는 약함", "Wilder 1978, Wong 외 2003"),
           "1주 급등": (-1, "1주 가장 많이 오른 종목은 다음 주 되밀렸다(주간 반전)", "Lehmann 1990"),
           "1주 급락": (1, "1주 가장 많이 빠진 종목은 다음 주 되올랐다(주간 반전)", "Lehmann 1990")})

KS = {"Information Technology": "정보기술", "Financials": "금융", "Health Care": "헬스케어", "Industrials": "산업재", "Consumer Discretionary": "경기소비재",
      "Consumer Staples": "필수소비재", "Utilities": "유틸리티", "Real Estate": "부동산", "Materials": "소재", "Communication Services": "커뮤니케이션", "Energy": "에너지"}


def r1(x, k=1):
    return None if x is None or x != x else round(float(x), k)


def series(a, dates):
    return pd.Series([np.nan if x is None else float(x) for x in a], index=dates)


def frame(sd, dates):
    """종목 하나의 날짜별 지표."""
    c = series(sd.get("pxd") or [], dates).dropna()
    if len(c) < 60: return None
    h = series(sd.get("hd") or [], dates).reindex(c.index).fillna(c); l = series(sd.get("ld") or [], dates).reindex(c.index).fillna(c)
    v = series(sd.get("vd") or [], dates).reindex(c.index)
    c, h, l, v = c.iloc[-600:], h.iloc[-600:], l.iloc[-600:], v.iloc[-600:]
    s50, s200 = sma(c, 50), sma(c, 200); _, _, _, _, bw = boll(c); ax, pdi, mdi = adx(h, l, c)
    gap = (s50 / s200 - 1) * 100
    pos = gap > 0; run = pos.astype(int).groupby((pos != pos.shift()).cumsum()).cumcount().astype(float)   # 같은 쪽에 머문 날 수(0 = 오늘 뚫음)
    xup = run.where(pos & gap.notna()); xdn = run.where(~pos & gap.notna())
    # 1% 띠(Brock 외 1992): 50일선이 200일선보다 1% 넘게 위로 가야 위로 돌아섬, 1% 넘게 아래로 가야 아래로 돌아섬. 그 사이에선 직전 상태 유지
    gv = gap.values; stt = np.full(len(gv), np.nan); cur = np.nan
    for i, g in enumerate(gv):
        if g == g:
            if g > 1: cur = 1.0
            elif g < -1: cur = -1.0
        stt[i] = cur
    stt = pd.Series(stt, index=c.index); brun = stt.groupby((stt != stt.shift()).cumsum()).cumcount().astype(float)
    bup = brun.where(stt == 1); bdn = brun.where(stt == -1)
    y = c.index.str[:4]; first_i = pd.Series(range(len(c)), index=c.index).groupby(y).transform("min")
    ybase = pd.Series([c.iloc[i - 1] if i > 0 else np.nan for i in first_i], index=c.index)
    # 주간 거래량: 그날까지 5거래일 합. 같은 요일 간격(5일)으로 직전 49주와 비교 → 50주 중 순위(1 = 가장 큼)
    w = v.rolling(5, min_periods=5).sum(); vrk = pd.Series(np.nan, index=c.index); vx = pd.Series(np.nan, index=c.index)
    wv = w.values
    for i in range(len(wv) - 1, max(len(wv) - NVR, 0), -1):   # 주간 사진 13장(약 65거래일)에 필요한 날만
        idx = [i - 5 * j for j in range(50)]
        if idx[-1] < 0 or any(np.isnan(wv[k]) for k in idx): continue
        arr = wv[idx]; vrk.iloc[i] = 1 + (arr[1:] > arr[0]).sum(); vx.iloc[i] = arr[0] / arr[1:].mean()
    return pd.DataFrame({"c": c, "rsi": rsi(c), "adx": ax, "pdi": pdi, "mdi": mdi, "d200": (c / s200 - 1) * 100,
                         "hi52": (c / c.rolling(252, min_periods=250).max() - 1) * 100, "lo52": (c / c.rolling(252, min_periods=250).min() - 1) * 100, "bbw": bw,
                         "sqz": (bw <= bw.rolling(126, min_periods=126).min() + 1e-12).astype(float).where(bw.rolling(126, min_periods=126).count() == 126),
                         "mom": (c.shift(21) / c.shift(252) - 1) * 100, "m1": (c / c.shift(21) - 1) * 100,
                         "gap": gap, "gap0": gap.shift(5), "vrk": vrk, "vx": vx, "xup": xup, "xdn": xdn, "bup": bup, "bdn": bdn,
                         "r1w": (c / c.shift(5) - 1) * 100, "r1m": (c / c.shift(21) - 1) * 100, "ytd": (c / ybase - 1) * 100})


def snap(F, d, dtc):
    if F is None or d not in F.index: return None
    s = {k: (float(v) if v == v else None) for k, v in F.loc[d].to_dict().items()}
    s["dtc"] = dtc
    return s


def judge(rows):
    """조건마다 해당 종목 목록. 비율 기준은 그날 전체 종목 안에서."""
    out = {}
    for ch in CH:
        k, kind = ch[0], ch[9]
        if kind[0] == "abs":
            out[k] = [r for r in rows if kind[1](r)]
        elif kind[0] == "rank":   # 값이 있는 종목 중 앞쪽, 개수 = 전체 종목 수 × 비율(올림). 같은 값은 시가총액 큰 순
            col, q, sg_ = kind[1], kind[2], kind[3]
            c = sorted([r for r in rows if r.get(col) is not None], key=lambda r: (-sg_ * r[col], -(r.get("mc") or 0)))
            out[k] = c[:int(np.ceil(len(rows) * q))]
        else:
            col, q = kind[1], kind[2]; vals = sorted(r[col] for r in rows if r.get(col) is not None)
            if not vals: out[k] = []; continue
            n = len(vals); cut = vals[int(np.ceil(n * (1 - q))) - 1] if kind[0] == "top" else vals[max(int(np.ceil(n * q)) - 1, 0)]
            out[k] = [r for r in rows if r.get(col) is not None and (r[col] >= cut if kind[0] == "top" else r[col] <= cut)]
    return out


def rank(q, col, od):
    return sorted([r for r in q if r.get(col) is not None], key=lambda r: -od * r[col]) + [r for r in q if r.get(col) is None]


def build_json():
    """회의용: 주간 사진 13장(기준일, 1주 전 … 12주 전)을 같은 규칙으로 다시 판정해 목록 변화를 본다.
    상태 조건은 지금 해당 종목을 «몇 주째 연속» 순(같으면 시가총액 순)으로, 사건 조건은 주마다 발생 종목과 그 뒤 수익으로."""
    S = json.load(io.open(P("data", "stocks.json"), encoding="utf-8")); dates = S["pxd_dates"]; AS = S["as_of"]
    B = json.load(io.open(P("data", "bench_px.json"), encoding="utf-8"))
    SJ = json.load(io.open(P("data", "short.json"), encoding="utf-8"))
    # 잔고 일수 이력: 결제일 + 10일(FINRA 공개 지연) 이 지난 값만 그 사진에서 쓴다
    SD = SJ.get("dates") or []; SHH = {r["t"]: r.get("h") or [] for r in SJ["rows"]}
    def dtc_at(t, d):
        h = SHH.get(t) or []; ok = [i for i, x in enumerate(SD) if str(pd.Timestamp(x) + pd.Timedelta(days=10))[:10] <= d and i < len(h)]
        return h[ok[-1]] if ok else None
    D1 = dates[-1]; SNAP = [D1]
    for k in range(1, NW):
        lim = str(pd.Timestamp(D1) - pd.Timedelta(days=7 * k))[:10]; SNAP.append([d for d in dates if d <= lim][-1])
    FR, BASE = {}, {}
    for s in S["stocks"]:
        f = P("data", "sd", s["t"] + ".json")
        if not os.path.exists(f): continue
        F = frame(json.load(io.open(f, encoding="utf-8")), dates)
        if F is None: continue
        mc = (s.get("fund") or {}).get("mc"); FR[s["t"]] = F
        BASE[s["t"]] = dict(t=s["t"], name=str(s.get("name") or "").title(), sec=KS.get(s.get("sector"), s.get("sector") or ""), idx=s.get("idx") or [],
                            mc=round(mc / 10, 1) if mc else None)
    ROWS = []
    for d in SNAP:
        rows = []
        for t, F in FR.items():
            a = snap(F, d, dtc_at(t, d))
            if a: rows.append(dict(BASE[t], **a))
        ROWS.append({r["t"]: r for r in rows})
    spx = pd.Series(B["series"]["spx"]["px"], index=B["dates"], dtype=float).dropna()
    ndx = pd.Series(B["series"]["ndx"]["px"], index=B["dates"], dtype=float).dropna()
    IXS = {"SPX": spx, "NDX": ndx}

    def px(t, d):
        c = FR[t]["c"].loc[:d]; return float(c.iloc[-1]) if len(c) else None
    def ret(t, d0, d1):   # 종가 d0 → d1 (%)
        a, b = px(t, d0), px(t, d1); return None if not a or b is None else (b / a - 1) * 100
    def iret(x, d0, d1): return float((x.loc[:d1].iloc[-1] / x.loc[:d0].iloc[-1] - 1) * 100)
    def ixr(d0, d1=D1): return {u: r1(iret(x, d0, d1), 2) for u, x in IXS.items()}
    def ewr(ts, d0, d1=D1):
        v = [x for x in (ret(t, d0, d1) for t in ts) if x is not None]; return r1(np.mean(v), 2) if v else None
    def ytd_ix(x, d): x = x.loc[:d]; return float((x.iloc[-1] / x[x.index < d[:4]].iloc[-1] - 1) * 100)
    RET = {u: {"r1w": r1(iret(x, SNAP[1], D1)), "r1m": r1((x.iloc[-1] / x.loc[:D1].iloc[-22] - 1) * 100), "ytd": r1(ytd_ix(x, D1))} for u, x in IXS.items()}
    RK = ("r1w", "r1m", "ytd"); cols = ("t", "name", "sec", "idx", "mc")
    def one(u):
        lists = []
        RU = [[r for r in ROWS[i].values() if u in (r.get("idx") or [])] for i in range(NW)]
        JJ = [judge(RU[i]) for i in range(NW)]
        for k, desc, rule, src, mn, col, fm, od, otx, _ in CH:
            L = [{r["t"] for r in JJ[i][k]} for i in range(NW)]
            ns = [len(x) for x in L]
            new, out = L[0] - L[1], L[1] - L[0]
            def streak(t):
                n = 0
                while n < NW and t in L[n]: n += 1
                return n
            st = "state" if k in STATE else "event"
            o = {"k": k, "kind": st, "exp": BR[k][0], "brief": BR[k][1], "cite": BR[k][2], "desc": desc, "rule": rule, "src": src, "fx": FX[k], "mname": mn, "fmt": fm, "ord": otx,
                 "n": ns, "new": len(new), "out": len(out), "keep4": sum(1 for t in L[0] if streak(t) >= 5),
                 "ew1": ewr(sorted(L[1]), SNAP[1]), "ew4": ewr(sorted(L[4]), SNAP[4])}
            if st == "state":
                mem = [dict({x: ROWS[0][t].get(x) for x in cols}, v=r1(ROWS[0][t].get(col), 2 if fm == "x" else 1), wk=streak(t), w4=int(t in L[4]),
                            **{x: r1(ROWS[0][t].get(x)) for x in RK}) for t in L[0]]
                mem.sort(key=lambda r: (-r["wk"], -(r["mc"] or 0)))
                o["rows"] = mem[:15]
                o["newl"] = [{"t": r["t"], "mc": r["mc"], "v": r["v"]} for r in sorted([m for m in mem if m["wk"] == 1], key=lambda r: -(r["mc"] or 0))[:12]]
                o["outl"] = [{"t": t, "mc": BASE[t]["mc"], "v": r1((ROWS[0].get(t) or {}).get(col), 2 if fm == "x" else 1), "wk": sum(1 for i in range(1, NW) if t in L[i])}
                             for t in sorted(out, key=lambda t: -(BASE[t]["mc"] or 0))[:12]]
            else:
                wk = []
                for i in range(4):   # 0 = 이번 주, 1 = 1주 전 …
                    ts = sorted(L[i], key=lambda t: -(BASE[t]["mc"] or 0))
                    again = {t for t in ts if any(t in L[j] for j in range(i + 1, min(i + 5, NW)))}
                    wk.append({"d": SNAP[i], "n": len(ts), "ew": ewr(ts, SNAP[i]) if i else None, "ix": ixr(SNAP[i]) if i else None,
                               "names": [{"t": t, "mc": BASE[t]["mc"], "r": r1(ret(t, SNAP[i], D1)) if i else None, "rp": int(t in again)} for t in ts[:14]]})
                o["weeks"] = wk
            def stk(t, i):
                n = 0
                while i + n < NW and t in L[i + n]: n += 1
                return n
            o["top"] = {}
            for i in (0, 1, 4):   # 회의표: 이번 주, 1주 전, 4주 전 상위 10(상태 = 머문 주 수 → 시가총액, 사건 = 시가총액)
                if st == "state": ts = sorted(L[i], key=lambda t: (-stk(t, i), -(BASE[t]["mc"] or 0)))[:10]
                else: ts = sorted(L[i], key=lambda t: (-od * (ROWS[i][t].get(col) if ROWS[i][t].get(col) is not None else -od * 1e9), -(BASE[t]["mc"] or 0)))[:10]   # 빠른 신호 = 지표 세기 순
                fl = []
                if len(ts) < 10 and k in FILL:   # 기준에 가장 가까운 종목으로 10개까지
                    fc, sgn, lim = FILL[k]
                    cand = [r for r in RU[i] if r["t"] not in L[i] and r.get(fc) is not None and (lim is None or r[fc] <= lim)]
                    fl = [r["t"] for r in sorted(cand, key=lambda r: -sgn * r[fc])[:10 - len(ts)]]
                o["top"][str(i)] = [{"t": t, "name": BASE[t]["name"], "wk": stk(t, i), "v": r1(ROWS[i][t].get(col), 2 if fm == "x" else 1),
                                     "r": r1(ret(t, SNAP[i], D1)) if i else None, "fill": int(t in fl)} for t in ts + fl]
            lists.append(o)
        # 이번 주 크게 들고 난 종목(상태 조건, 시가총액 큰 순)
        big_in, big_out = {}, {}
        for o in lists:
            if o["kind"] != "state": continue
            for r in o["newl"]: big_in.setdefault(r["t"], []).append(o["k"])
            for r in o["outl"]: big_out.setdefault(r["t"], []).append(o["k"])
        bi = [{"t": t, "name": BASE[t]["name"], "mc": BASE[t]["mc"], "ks": v} for t, v in sorted(big_in.items(), key=lambda x: -(BASE[x[0]]["mc"] or 0))[:10]]
        bo = [{"t": t, "name": BASE[t]["name"], "mc": BASE[t]["mc"], "ks": v} for t, v in sorted(big_out.items(), key=lambda x: -(BASE[x[0]]["mc"] or 0))[:10]]
        return {"n": sum(1 for r in ROWS[0].values() if u in (r.get("idx") or [])), "ret": RET[u], "ix1": ixr(SNAP[1])[u], "ix4": ixr(SNAP[4])[u], "lists": lists, "big_in": bi, "big_out": bo}
    UU = {u: one(u) for u in ("SPX", "NDX")}
    # 회의표 칸 작은 차트: 기준일까지 최근 1개월(22거래일) 종가, 첫날 = 0 기준 %
    SPK = {}
    for u in UU.values():
        for L in u["lists"]:
            for v in L["top"].values():
                for x in v:
                    t = x["t"]
                    if t in SPK or t not in FR: continue
                    c = FR[t]["c"].loc[:D1].iloc[-22:]
                    SPK[t] = [round(float(y / c.iloc[0] - 1) * 100, 1) for y in c]
    J = {"as_of": AS, "snap": SNAP, "spk": SPK, "sets": [{"row": a, "t": b, "up": c, "dn": d} for a, b, c, d in SETS], "U": UU,
         "note": "판정 기준은 원 논문 또는 지표 창안자가 제시한 값. 비율 기준(상위 10%, 30%)은 그날 그 지수(S&P 500 또는 나스닥 100) 구성 종목 안에서. 주간 사진 = 기준일과 7일 간격 같은 요일의 마지막 거래일, 지난 사진도 지금 규칙으로 다시 판정. 구성 종목은 현재 명단. 상위 10 = 상태 조건은 머문 주 수, 같으면 시가총액 순, 사건 조건은 시가총액 순. 가격 Yahoo(data/sd), 잔고 일수 FINRA(data/short.json, 결제일 + 10일 지난 값)."}
    json.dump(J, io.open(P("data", "chip_lists.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    return J

STYLE = """<style>
  .wrap{max-width:var(--w-wide,1280px)}
  .pghead{display:flex;align-items:flex-end;gap:12px;flex-wrap:wrap}
  .pghead h1{font-size:1.6rem;margin:0 0 .2rem}
  .pghead .sub{color:var(--muted);margin:0 0 1rem;font-size:.92rem;flex:1}
  .pbtn{font:inherit;font-size:.86rem;padding:7px 14px;border:1px solid var(--accent);background:var(--panel);color:var(--ink);cursor:pointer;margin-bottom:1rem}
  .tw{overflow-x:auto;border:1px solid var(--line);background:var(--panel);margin-bottom:6px}
  table.cl{border-collapse:collapse;width:100%;min-width:900px;font-size:.86rem}
  .cl th,.cl td{padding:6px 9px;border-bottom:1px solid var(--line-soft);text-align:right;white-space:nowrap}
  .cl th{font-size:.76rem;color:var(--muted);font-weight:700;background:#FFF7DC;border-bottom:1px solid var(--line)}
  :root[data-theme="dark"] .cl th{background:#2A2620}
  .cl td.l,.cl th.l{text-align:left} .cl td.c,.cl th.c{text-align:center}
  .cl td.num{font-family:var(--mono)} .cl .nm{color:var(--muted);font-size:.8rem}
  .cl a{color:inherit;text-decoration:none} .cl a:hover{color:var(--accent)}
  table.cl.fx{table-layout:fixed} .cl.fx td.nm{overflow:hidden;text-overflow:ellipsis}
  .cl tr.avg td{background:var(--panel-2);font-weight:600}
  .g{color:#1a8f4c} .r{color:#d0453f}
  .sec{margin:0 0 22px;break-inside:avoid}
  .sec h2{font-size:1.1rem;margin:0 0 6px;padding-left:9px;border-left:4px solid var(--accent)} .sec h2 span{font-size:.9rem;color:var(--ink-2);font-weight:400;margin-left:8px}
  .rule{border:1px solid var(--line);background:var(--panel);padding:5px 10px;font-size:.86rem;margin:0 0 6px;display:flex;gap:10px}
  .rule em{margin-left:auto;color:var(--muted);font-style:normal}
  .two{display:grid;grid-template-columns:1fr 1.45fr;gap:12px;align-items:start}
  .tt{font-size:.84rem;font-weight:700;margin:8px 0 3px}
  .utab{display:flex;gap:6px;margin:0 0 12px} .utab button{font:inherit;font-size:.88rem;padding:6px 16px;border:1px solid var(--line);background:var(--panel);color:var(--ink-2);cursor:pointer}
  .utab button.on{border-color:var(--accent);color:var(--ink);font-weight:700;box-shadow:inset 0 -2px 0 var(--accent)}
  .cl tr.ixr td{color:var(--muted);font-size:.78rem}
  .src{font-size:.8rem;color:var(--ink-2);margin:-2px 0 8px 2px;line-height:1.5} .cl tr.fxr td{border-top:0;padding-top:0} .cl tr.fxr td.srcs{color:var(--muted)} .cl td.srcs{font-size:.76rem;color:var(--ink-2);white-space:normal} .skp{font-size:.8rem;color:var(--muted);margin:6px 2px} .cl td.ixc{font-size:.76rem;color:var(--ink-2)}
  .chw{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:12px;align-items:center}
  .lg2 table{border-collapse:collapse;font-size:.74rem} .lg2 th,.lg2 td{padding:2.5px 4px;text-align:right;white-space:nowrap;border-bottom:1px solid var(--line-soft)}
  .lg2 th{color:var(--muted);font-weight:700;font-size:.72rem} .lg2 .l{text-align:left} .lg2 tr.ixl td{font-weight:700}
  .lg2 i{display:inline-block;width:14px;height:0;border-top:2.5px solid;vertical-align:middle;margin-right:5px}
  .mv{font-family:var(--mono);font-size:.78rem}
  .chbox{border:1px solid var(--line);background:var(--panel);padding:8px 10px}
  .chbox .ct{font-size:.8rem;font-weight:700;color:var(--ink-2);margin-bottom:4px}
  .chbox svg{width:100%;height:auto;display:block}
  .lg{display:flex;flex-wrap:wrap;gap:4px 12px;font-size:.74rem;color:var(--muted);margin-top:4px}
  .lg i{display:inline-block;width:14px;height:0;border-top:2px solid;vertical-align:middle;margin-right:4px}
  .lg span b{color:var(--ink)}
  .bg{display:inline-block;font-size:.7rem;font-weight:700;padding:0 6px;border-radius:2px;border:1px solid}
  .bg.in{color:#1a8f4c;border-color:#1a8f4c55;background:#1a8f4c14} .bg.keep{color:var(--muted);border-color:var(--line)} .bg.out{color:#d0453f;border-color:#d0453f55;background:#d0453f12}
  .cl tr.out td{color:var(--muted)} .cl tr.out td b{color:var(--muted)} .cl tr.sep td{background:var(--panel-2);font-size:.76rem;color:var(--muted);font-weight:700;text-align:left}
  .chip{display:inline-block;border:1px solid var(--line);background:var(--panel);padding:1px 6px;margin:2px 4px 2px 0;font-size:.78rem;white-space:nowrap}
  .chip.rp{border:2px solid var(--accent)} .chip i{font-style:normal;color:var(--muted);font-size:.72rem}
  .io{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:6px 0 4px;font-size:.82rem} .io>div{border:1px solid var(--line);background:var(--panel);padding:6px 8px;line-height:1.9}
  .io.big{margin-top:10px} .cl td.grp{background:var(--panel-2);vertical-align:top;white-space:normal;width:150px}
  table.sm td.nm{white-space:normal;max-width:320px} table.ev td.chips{white-space:normal;line-height:1.9} table.ev td{vertical-align:top}
  .sec h2 .kd{float:right;font-size:.78rem;color:var(--muted);border:1px solid var(--line);padding:1px 8px}
  svg.spk{display:block;width:100%;max-width:70px;height:12px;margin-top:1px;overflow:visible} svg.spk polyline{fill:none;stroke-width:1.2;vector-effect:non-scaling-stroke} svg.spk line{vector-effect:non-scaling-stroke} svg.spk polyline.u{stroke:#1a8f4c} svg.spk polyline.d{stroke:#d0453f} svg.spk line.z{stroke:var(--line);stroke-width:.8;stroke-dasharray:2 2} svg.spk{-webkit-print-color-adjust:exact;print-color-adjust:exact}
  table.mv td.ot b{color:#d0453f} tr.dtr th{font-size:.72rem;font-weight:600;padding:2px 5px} .tb{white-space:normal;font-size:.74rem;margin-top:3px;color:var(--ink-2);font-weight:400} .tb b{font-weight:700}
  .ixl{display:flex;flex-wrap:wrap;gap:4px 18px;align-items:baseline;margin:-2px 0 12px;padding:8px 12px;border:1px solid var(--line);background:var(--panel);font-size:.92rem} .ixl span{color:var(--ink-2)} .ixl em{font-style:normal;color:var(--ink-3,var(--ink-2));font-size:.82rem;margin-left:auto}
  .ptab{display:flex;gap:6px;margin:-4px 0 10px} .ptab button{font:inherit;font-size:.84rem;padding:5px 14px;border:1px solid var(--line);background:var(--panel);color:var(--ink-2);cursor:pointer}
  .ptab button.on{border-color:var(--accent);color:var(--ink);font-weight:700;box-shadow:inset 0 -2px 0 var(--accent)}
  .mhd{font-size:.84rem;color:var(--ink-2);margin:0 0 6px;line-height:1.5} .mhd b{color:var(--ink);font-size:1rem;margin-right:8px}
  table.mt{border-collapse:collapse;width:100%;table-layout:fixed;font-size:.82rem;border:1px solid var(--line);background:var(--panel)}
  .mt th{font-size:.74rem;color:var(--muted);font-weight:700;background:#FFF7DC;border-bottom:1px solid var(--line);padding:5px 7px;text-align:right}
  :root[data-theme="dark"] .mt th{background:#2A2620}
  .mt td{padding:4px 7px;border-bottom:1px solid var(--line-soft);vertical-align:top;text-align:right} .mt .l{text-align:left} .mt td.num{font-family:var(--mono);vertical-align:middle}
  .mt tr.gh td{background:var(--panel-2);font-size:.78rem;padding:4px 7px;text-align:left} .mt tr.gh span{color:var(--muted);margin-left:6px}
  .mt .ru{font-size:.7rem;color:var(--ink);line-height:1.3;font-weight:600;margin-top:2px;white-space:normal}
  .mc{display:inline-block;min-width:17.5%;margin:1px 0;padding:1px 4px;font-size:.78rem;white-space:nowrap;border:1px solid transparent} .mc .g,.mc .r{font-family:var(--mono);font-size:.74rem}
  .mc.nw{border-color:#1a8f4c66;background:#1a8f4c14}
  .how{font-size:.78rem;border:1px solid var(--line);border-left:3px solid var(--accent);background:var(--panel);padding:4px 8px;margin:0 0 4px;line-height:1.5}
  .mt .br{font-size:.68rem;color:var(--ink-2);line-height:1.3;margin-top:2px;font-weight:400;white-space:normal} .mt .br span{color:var(--muted)}
  table.mv td.fl b,table.mv td.fl{color:var(--muted);font-weight:400;font-style:italic}
  .ex{font-size:.66rem;font-weight:700;margin-left:4px;color:var(--muted)} .ex.g{color:#1a8f4c} .ex.r{color:#d0453f}
  .gt{font-size:.84rem;margin:8px 0 3px} .gt span{color:var(--muted);margin-left:6px;font-size:.78rem}
  table.mv th.st{text-align:left;border-left:3px solid var(--ink-2);font-size:.86rem;color:var(--ink);background:#FBE9A8} :root[data-theme="dark"] table.mv th.st{background:#3A3322}
  table.mv th.ck{text-align:left;border-left:2px solid var(--line);vertical-align:top;font-size:.8rem;color:var(--ink)} table.mv tr.sub th{font-size:.68rem;padding:2px 5px;font-weight:600}
  table.mv td{padding:2.5px 5px;font-size:.78rem;white-space:nowrap;overflow:hidden} table.mv td span{font-family:var(--mono);font-size:.72rem}
  table.mv .pv{border-left:2px solid var(--line)} table.mv td.nw{background:#1a8f4c1c} table.mv tr.ft td{border-top:1px solid var(--line);font-size:.74rem;background:var(--panel-2)} table.mv tr.ft2 td{font-size:.68rem;color:var(--muted)}
  .mft{font-size:.72rem;color:var(--muted);margin:5px 0 0} .pgb{height:10px}
  h2.dh{font-size:1.05rem;margin:26px 0 10px} h2.dh span{font-size:.8rem;color:var(--muted);font-weight:400}
  @media print{
    @page{size:A4 landscape;margin:8mm 9mm}
    .topnav,.skiplink,.pbtn,footer,.site-foot{display:none!important}
    body{background:#fff!important;color:#1d2330!important;font-size:9pt}
    .wrap{max-width:none!important;padding:0!important}
    .tw{border:0;overflow:visible} table.cl{min-width:0;font-size:8.4pt} .cl th,.cl td{padding:2.6px 5px}
    .cl th{background:#FFF7DC!important;color:#646B74!important;-webkit-print-color-adjust:exact;print-color-adjust:exact}
    .rule,.cl tr.avg td{-webkit-print-color-adjust:exact;print-color-adjust:exact}
    .sec{margin-bottom:14px} #top1,#lists,h2.dh,.ptab,.pghead{display:none!important} .mt{font-size:8.2pt} .mt td{padding:2.2px 5px} .mt tr{break-inside:avoid} table.mv td{padding:1.4px 5px} .how{padding:3px 7px} .gt{margin:5px 0 2px} .mhd{margin-bottom:3px} .mc{font-size:7.9pt} .mt th,.mt tr.gh td,table.mv th.st,table.mv td.nw,.mt tr.ft td,.mc.nw{-webkit-print-color-adjust:exact;print-color-adjust:exact} #lists .sec.state{break-before:page} #lists .sec.event{break-inside:avoid!important} #lists .sec.event:first-of-type,#lists .state+.event{break-before:page} .utab{display:none} .tw{margin-bottom:4px} table.cl{font-size:8.6pt} .sec{break-inside:auto!important;page-break-inside:auto!important} body{zoom:.72} .sec h2{margin-bottom:3px} .rule{padding:3px 8px;margin-bottom:4px}  table.cl{font-size:9pt}
  }
</style>"""

MAIN = """<main id="main">
<div class="wrap">
  <header class="pghead">
    <div><h1>조건별 종목 리스트</h1><p class="sub" id="sub">불러오는 중…</p></div>
    <button class="pbtn" id="pbtn">PDF로 저장</button>
  </header>
  <div class="utab" id="utab"><button data-u="SPX">S&amp;P 500</button><button data-u="NDX">나스닥 100</button></div>
  <div class="ixl" id="ixl"></div>
  <section id="meet"></section>
  <h2 class="dh">자세히 보기 <span>(화면 전용, PDF 에는 위 회의표만 나온다)</span></h2>
  <section id="top1"></section>
  <div id="lists"></div>
</div>
</main>
<script>
(function(){
  function $(i){ return document.getElementById(i); }
  function esc(s){ return String(s==null?'':s).replace(/[&<>"']/g,function(c){ return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]; }); }
  function sg(x,u){ return x==null?'-':(x>0?'+':'')+x.toFixed(1)+(u||''); }
  function cls(x){ return x==null?'':x>0?'g':x<0?'r':''; }
  function pp(x){ return '<td class="num '+cls(x)+'">'+sg(x)+'</td>'; }
  function ix(a){ return (a||[]).slice().sort(function(x,y){return x==='SPX'?-1:y==='SPX'?1:0;}).map(function(x){ return x==='SPX'?'S&amp;P':x==='NDX'?'나스닥':esc(x); }).join(', '); }
  function fv(v,f){ if(v==null) return '-'; if(f==='x') return v.toFixed(1)+'배'; if(f==='n') return v.toFixed(0); if(f==='d') return v.toFixed(1)+'일'; if(f==='p0') return v.toFixed(1)+'%'; return (v>0?'+':'')+v.toFixed(1)+'%'; }
  function md(d){ return d.slice(5).replace('-','/'); }
  var D=null, cp=1, cu='SPX', IXN={SPX:'S&P 500',NDX:'나스닥 100'};
  function dp(a,b){ return a==null||b==null?null:a-b; }
  function wk(r){ if(r.wk===1) return '<span class="bg in">신규</span>'; return '<span class="bg keep">'+(r.wk>=13?'13주+':r.wk+'주째')+'</span>'; }
  function chips(a,f,withR,ixr){ if(!a||!a.length) return '<span class="nm">없음</span>'; return a.map(function(x){
      var e=withR&&x.r!=null&&ixr!=null?x.r-ixr:null;
      return '<span class="chip'+(x.rp?' rp':'')+'"><a href="stocks.html#t='+encodeURIComponent(x.t)+'"><b>'+esc(x.t)+'</b></a>'+(f&&x.v!=null?' '+fv(x.v,f):'')+(x.wk?' <i>'+x.wk+'주 있었음</i>':'')+(e!=null?' <span class="'+cls(e)+'">'+sg(e,'%p')+'</span>':'')+'</span>'; }).join(''); }
  var CG='<colgroup><col style="width:4%"><col style="width:7%"><col style="width:6.5%"><col style="width:17%"><col style="width:9.5%"><col style="width:9%"><col style="width:7.5%"><col style="width:13.5%"><col style="width:5.5%"><col style="width:6.8%"><col style="width:6.8%"><col style="width:6.9%"></colgroup>';
  function stateSec(L,ib){
    var S=D.snap, t='<div class="tt">지금 해당하는 종목, 오래 머문 순 (같으면 시가총액 순, 15개까지)</div><div class="tw"><table class="cl fx">'+CG+'<thead><tr><th class="c">#</th><th class="c">머문 기간</th><th class="l">티커</th><th class="l">종목명</th><th class="c">섹터</th><th class="c">지수</th><th>시가총액</th><th>'+esc(L.mname)+'</th><th class="c">4주 전</th><th>1주</th><th>1개월</th><th>연초 이후</th></tr></thead><tbody>';
    L.rows.forEach(function(r,i){ t+='<tr><td class="c">'+(i+1)+'</td><td class="c">'+wk(r)+'</td><td class="l"><a href="stocks.html#t='+encodeURIComponent(r.t)+'"><b>'+esc(r.t)+'</b></a></td><td class="l nm">'+esc(r.name)+'</td><td class="c">'+esc(r.sec)+'</td><td class="c ixc">'+ix(r.idx)+'</td>'+
      '<td class="num">'+(r.mc==null?'-':Math.round(r.mc).toLocaleString())+'</td><td class="num"><b>'+fv(r.v,L.fmt)+'</b></td><td class="c">'+(r.w4?'있음':'<span class="nm">없음</span>')+'</td>'+pp(dp(r.r1w,ib.r1w))+pp(dp(r.r1m,ib.r1m))+pp(dp(r.ytd,ib.ytd))+'</tr>'; });
    t+='</tbody></table></div>';
    t+='<div class="io"><div><b class="g">이번 주 새로 들어옴</b> '+L.new+'종목 (시가총액 큰 순) '+chips(L.newl,L.fmt)+'</div><div><b class="r">이번 주 빠짐</b> '+L.out+'종목 (지금 값, 그 전 12주 중 있었던 주) '+chips(L.outl,L.fmt)+'</div></div>';
    return t;
  }
  function eventSec(L){
    var t='<div class="tt">주마다 해당한 종목 (시가총액 큰 순 14개까지, 옆 숫자 = 그날부터 기준일까지 '+esc(IXN[cu])+' 대비, 테두리 굵음 = 앞 4주 안에도 해당)</div><div class="tw"><table class="cl ev"><thead><tr><th class="l">사진</th><th>종목 수</th><th>그 뒤 평균</th><th class="l">종목</th></tr></thead><tbody>';
    L.weeks.forEach(function(w,i){ var ixr=w.ix?w.ix[cu]:null, e=dp(w.ew,ixr);
      t+='<tr><td class="l">'+(i?i+'주 전':'이번 주')+' <span class="nm">'+md(w.d)+'</span></td><td class="num">'+w.n+'</td><td class="num '+cls(e)+'">'+(i?sg(e,'%p'):'-')+'</td><td class="l chips">'+chips(w.names,null,true,ixr)+'</td></tr>'; });
    return t+'</tbody></table></div>';
  }
  function spk(t){ var v=D.spk&&D.spk[t]; if(!v||v.length<2) return ''; var lo=Math.min.apply(null,v.concat([0])), hi=Math.max.apply(null,v.concat([0])), r=hi-lo||1, W=46, H=14;
    var p=v.map(function(y,i){ return (i*W/(v.length-1)).toFixed(1)+','+(H-1-(y-lo)/r*(H-2)).toFixed(1); }).join(' '), z=(H-1-(0-lo)/r*(H-2)).toFixed(1), e=v[v.length-1];
    return '<svg class="spk" viewBox="0 0 '+W+' '+H+'" preserveAspectRatio="none" aria-label="'+esc(t)+' 1개월 '+sg(e,'%')+'"><line x1="0" x2="'+W+'" y1="'+z+'" y2="'+z+'" class="z"/><polyline points="'+p+'" class="'+(e>=0?'u':'d')+'"/></svg>'; }
  var T10=null, HZ={'52주 위치':'3개월','12개월 모멘텀':'3개월','200일 이동평균':'3개월','수급':'3개월','1주 반전':'1주','이동평균 크로스':'1개월','1개월 반전':'1개월'};
  function tcl(t){ return t==null?'':Math.abs(t)>=2?(t>0?'g':'r'):'nm'; }
  function tk(k,hz){ var o=T10&&T10.U[cu]&&T10.U[cu].k[k]; o=o&&o[hz]; if(!o) return ''; return '<div class="tb">10년 검정 그 뒤 '+hz+' <b class="'+cls(o.m)+'">'+sg(o.m,'%p')+'</b> <span class="'+tcl(o.t)+'">t '+o.t.toFixed(1)+'</span></div>'; }
  function tset(nm){ var hz=HZ[nm], o=T10&&T10.U[cu]&&T10.U[cu].sets[nm]; o=o&&o[hz]; if(!o) return ''; var ok=Math.abs(o.t)>=2;
    return '<div class="tb">10년 검정 ('+esc(T10.U[cu].from.slice(0,7))+'~) 그 뒤 '+hz+' ▲ − ▼ <b class="'+cls(o.m)+'">'+sg(o.m,'%p')+'</b> <span class="'+tcl(o.t)+'">t '+o.t.toFixed(1)+'</span> '+(ok?(o.m>0?'<b class="g">논문대로, 뚜렷</b>':'<b class="r">논문과 반대, 뚜렷</b>'):'<span class="nm">우연과 구분 안 됨</span>')+'</div>'; }
  function arr(e){ return e>0?'<span class="ex g">▲ 논문: 더 오름</span>':e<0?'<span class="ex r">▼ 논문: 덜 오름</span>':'<span class="ex">● 방향 근거 없음</span>'; }
  function meet(){
    var U=D.U[cu], S=D.snap, P=cp, d0=S[P], ixr=P===1?U.ix1:U.ix4;
    var h='<div class="mhd"><b>'+esc(IXN[cu])+' 조건별 상위 10</b> '+md(d0)+' → '+md(S[0])+' <span class="nm">빨간 티커 = 이번 주 목록에서 빠짐, 초록 바탕 = 이번 주 새로 들어옴</span></div>';
    var BY={}; U.lists.forEach(function(L){ BY[L.k]=L; });
    function avg(L){ var v=L.top[String(P)].filter(function(x){return x.r!=null;}).map(function(x){return x.r;}); return v.length?v.reduce(function(a,b){return a+b;},0)/v.length-ixr:null; }
    [['slow','느린 조건 (몇 달 단위 효과)','상위 10 = 그 상태에 오래 머문 순, 같으면 시가총액 순'],['fast','빠른 신호 (몇 주 단위 효과)','상위 10 = 지표가 센 순']].forEach(function(g){
      var st=D.sets.filter(function(x){ return x.row===g[0]; });
      h+='<div class="gt"><b>'+g[1]+'</b> <span>'+g[2]+'</span></div><table class="mt mv"><thead><tr>';
      st.forEach(function(x){ h+='<th colspan="4" class="st">'+esc(x.t)+'</th>'; });
      h+='</tr><tr>';
      st.forEach(function(x){ [BY[x.up],BY[x.dn]].forEach(function(L){ h+='<th colspan="2" class="ck">'+arr(L.exp)+' <b>'+esc(L.k)+'</b><div class="ru">'+esc(L.rule)+'</div><div class="br">'+esc(L.brief)+' <span>'+esc(L.cite)+'</span></div>'+tk(L.k,HZ[x.t])+'</th>'; }); });
      h+='</tr><tr class="dtr">';
      st.forEach(function(){ for(var q=0;q<2;q++) h+='<th class="l pv">'+md(d0)+' 목록 <span class="nm">그 뒤</span></th><th class="l">'+md(S[0])+' 목록</th>'; });
      h+='</tr></thead><tbody>';
      var ls=[]; st.forEach(function(x){ ls.push(BY[x.up],BY[x.dn]); });
      for(var i=0;i<10;i++){ h+='<tr>';
        ls.forEach(function(L){ var pv=L.top[String(P)], nw=L.top['0'], ps={}, ns={}; pv.forEach(function(x){ ps[x.t]=1; }); nw.forEach(function(x){ ns[x.t]=1; }); var a=pv[i], b=nw[i];
          h+='<td class="l pv'+(a&&a.fill?' fl':'')+(a&&!ns[a.t]?' ot':'')+'">'+(a?'<b>'+esc(a.t)+'</b> <span class="'+cls(a.r==null?null:a.r-ixr)+'">'+(a.r==null?'':sg(a.r-ixr))+'</span>'+spk(a.t):'')+'</td>';
          h+='<td class="l'+(b&&!ps[b.t]?' nw':'')+(b&&b.fill?' fl':'')+'">'+(b?'<b>'+esc(b.t)+'</b>'+spk(b.t):'')+'</td>'; });
        h+='</tr>'; }
      h+='<tr class="ft">'; ls.forEach(function(L){ var av=avg(L), ps={}; L.top[String(P)].forEach(function(x){ ps[x.t]=1; }); var nn=L.top['0'].filter(function(x){return !ps[x.t];}).length;
        h+='<td class="l pv">평균 <b class="'+cls(av)+'">'+sg(av,'%p')+'</b></td><td class="l">신규 '+nn+'</td>'; });
      h+='</tr><tr class="ft2">'; st.forEach(function(x){ var u=BY[x.up], d=BY[x.dn], au=avg(u), ad=avg(d), sp=au==null||ad==null?null:au-ad;
        h+='<td class="l pv" colspan="4">▲ − ▼ 차이 <b class="'+cls(sp)+'">'+sg(sp,'%p')+'</b> '+(sp==null?'':sp>0?'<b class="g">논문대로</b>':'<b class="r">논문과 반대</b>')+tset(x.t)+'</td>'; });
      h+='</tr></tbody></table>'; });
    $('meet').innerHTML=h;
  }
  function draw(){
    meet();
    var U=D.U[cu], S=D.snap, ib=U.ret;
    Array.prototype.forEach.call(document.querySelectorAll('#utab button'),function(b){ b.classList.toggle('on',b.getAttribute('data-u')===cu); });
    function iv(x){ return '<b class="'+cls(x)+'">'+sg(x,'%')+'</b>'; }
    $('ixl').innerHTML='<b>'+esc(IXN[cu])+' 지수</b> 1주 ('+md(S[1])+' → '+md(S[0])+') '+iv(U.ix1)+'<span>4주 ('+md(S[4])+' → '+md(S[0])+') '+iv(U.ix4)+'</span><span>1개월 '+iv(ib.r1m)+'</span><span>연초 이후 '+iv(ib.ytd)+'</span><em>아래 %p 는 모두 이 지수 대비 초과 수익</em>';
    $('sub').innerHTML='기준일 '+esc(D.as_of)+' 장 마감, 비교 1주 전 '+esc(S[1])+', 4주 전 '+esc(S[4])+'. S&amp;P 500, 나스닥 100 구성종목 '+U.n+'개, 수익률은 '+esc(IXN[cu])+' 대비 %p';
    var i1=U.ix1, i4=U.ix4;
    var h='<div class="tw"><table class="cl sm"><thead><tr><th class="l">묶음</th><th class="l">조건</th><th class="l">판정 기준</th><th>4주 전</th><th>1주 전</th><th>이번 주</th><th>신규</th><th>빠짐</th><th>4주 이상 유지</th><th>1주 전 목록<br>그 뒤 1주</th><th>4주 전 목록<br>그 뒤 4주</th></tr></thead><tbody>';
    [['state','상태 조건','지금 그 상태인 종목. 몇 주째인지 본다'],['event','사건 조건','며칠짜리 신호. 주마다 발생 기록과 그 뒤 수익을 본다']].forEach(function(g){
      var ls=U.lists.filter(function(L){return L.kind===g[0];});
      ls.forEach(function(L,j){ h+='<tr>'+(j?'':'<td class="l grp" rowspan="'+ls.length+'"><b>'+g[1]+'</b><br><span class="nm">'+g[2]+'</span></td>')+'<td class="l"><a href="#c-'+esc(L.k)+'"><b>'+esc(L.k)+'</b></a></td><td class="l nm">'+esc(L.rule)+'</td><td class="num">'+L.n[4]+'</td><td class="num">'+L.n[1]+'</td><td class="num"><b>'+L.n[0]+'</b></td><td class="num g">'+(L.new||'')+'</td><td class="num r">'+(L.out||'')+'</td><td class="num">'+(g[0]==='state'?L.keep4:'-')+'</td>'+pp(dp(L.ew1,i1))+pp(dp(L.ew4,i4))+'</tr>'; }); });
    h+='<tr class="ixr"><td class="l" colspan="9">'+esc(IXN[cu])+' 같은 구간 수익률</td><td class="num">'+sg(i1,'%')+'</td><td class="num">'+sg(i4,'%')+'</td></tr></tbody></table></div>';
    h+='<p class="skp">그 뒤 수익 = 그 사진의 해당 종목 전부 동일가중, 기준일 종가까지, 지수 대비 %p. 4주 이상 유지 = 4주 전부터 다섯 장의 사진에 모두 있음. 리스트는 매매 신호가 아니다(칩 조건 검정에서 다음 달 지수를 못 이김).</p>';
    function bl(a,c){ return a.length?a.map(function(x){ return '<span class="chip"><a href="stocks.html#t='+encodeURIComponent(x.t)+'"><b>'+esc(x.t)+'</b></a> <span class="nm">'+esc(x.name)+'</span> '+x.ks.map(esc).join(', ')+'</span>'; }).join(''):'<span class="nm">없음</span>'; }
    h+='<div class="io big"><div><b class="g">이번 주 상태 조건에 새로 들어온 큰 종목</b> '+bl(U.big_in)+'</div><div><b class="r">이번 주 상태 조건에서 빠진 큰 종목</b> '+bl(U.big_out)+'</div></div>';
    $('top1').innerHTML=h;
    $('lists').innerHTML=U.lists.map(function(L){
      return '<section class="sec '+L.kind+'" id="c-'+esc(L.k)+'"><h2>'+esc(L.k)+'<span>'+esc(L.desc)+'</span><span class="kd">'+(L.kind==='state'?'상태 조건':'사건 조건')+'</span></h2><div class="rule"><span><b>판정 기준</b>&nbsp; '+esc(L.rule)+'</span><em>해당 종목 4주 전 '+L.n[4]+' → 1주 전 '+L.n[1]+' → 이번 주 '+L.n[0]+'</em></div><div class="src"><b>근거</b> '+esc(L.src)+'<br>'+esc(L.fx)+'</div>'+
        (L.kind==='state'?stateSec(L,ib):eventSec(L))+'</section>'; }).join('');
  }
  $('pbtn').onclick=function(){ var r=document.documentElement, th=r.getAttribute('data-theme'), tt=document.title;
    r.setAttribute('data-theme','light'); document.title='여두_조건별_상위10_'+IXN[cu].replace(/ /g,'')+'_주간_'+(D?D.as_of:'');
    setTimeout(function(){ window.print(); document.title=tt; if(th) r.setAttribute('data-theme',th); else r.removeAttribute('data-theme'); },50); };
  function fromHash(){ var m=/u=(spx|ndx)/i.exec(location.hash); if(m) cu=m[1].toUpperCase(); cp=1; }
  function setHash(){ history.replaceState(null,'','#u='+cu.toLowerCase()); }
  // 조건 이름을 누르면 주소의 #u= 는 그대로 두고 그 칸으로만 내려간다
  document.addEventListener('click',function(e){ var a=e.target.closest&&e.target.closest('a[href^="#c-"]'); if(!a) return; var el=document.getElementById(decodeURIComponent(a.getAttribute('href').slice(1))); if(el){ e.preventDefault(); el.scrollIntoView({behavior:'smooth',block:'start'}); } });
  Array.prototype.forEach.call(document.querySelectorAll('#utab button'),function(b){ b.onclick=function(){ cu=b.getAttribute('data-u'); setHash(); if(D) draw(); }; });
  window.addEventListener('hashchange',function(){ var o=cu; fromHash(); if(D&&o!==cu) draw(); });
  fromHash();
  fetch('data/chip_cond10y.json',{cache:'no-cache'}).then(function(r){return r.ok?r.json():null;}).then(function(j){ T10=j; if(D) draw(); }).catch(function(){});
  fetch('data/chip_lists.json',{cache:'no-cache'}).then(function(r){ if(!r.ok) throw new Error(r.status); return r.json(); }).then(function(d){ D=d; draw(); })
    .catch(function(e){ $('sub').textContent='자료를 불러오지 못했습니다 ('+(e&&e.message)+')'; });
})();
</script>
"""


def build_html():
    src = io.open(P("short.html"), encoding="utf-8").read()
    head = src[:src.index("<!-- NAVCSS:END -->") + len("<!-- NAVCSS:END -->")]
    desc = "여두 전략 랩 — 기술적 조건(52주 신고가와 신저가, 모멘텀, 200일선, 거래량, 1주 반전, RSI, 이동평균 크로스, 근거 논문 기준)별 S&amp;P 500, 나스닥 100 회의용 주간 사진: 상태 조건은 몇 주째 머무는지, 사건 조건은 지난 4주 발생 기록과 그 뒤 수익."
    head = re.sub(r'(<meta (?:name|property)="(?:description|og:description|twitter:description)" content=")[^"]*"', lambda m: m.group(1) + desc + '"', head)
    head = head.replace("<title>여두 · 공매도 현황</title>", "<title>여두 · 조건별 종목 리스트</title>").replace("short.html", "lists.html")
    head = re.sub(r'(<meta (?:property="og:title"|name="twitter:title") content=")[^"]*"', lambda m: m.group(1) + '여두 · 조건별 종목 리스트"', head)
    nav = src[src.index("<!-- NAV:BEGIN -->"):src.index("<!-- NAV:END -->") + len("<!-- NAV:END -->")]
    html = head + "\n" + STYLE + "\n</head>\n<body data-tool=\"lists.html\">\n" + nav + "\n\n" + MAIN + "\n</body>\n</html>\n"
    io.open(P("lists.html"), "w", encoding="utf-8", newline="\n").write(html)


if __name__ == "__main__":
    J = build_json()
    if "--html" in sys.argv or not os.path.exists(P("lists.html")): build_html()
    print("chip_lists", J["as_of"], {u: [(L["k"], L["n"][0]) for L in J["U"][u]["lists"]] for u in J["U"]})
