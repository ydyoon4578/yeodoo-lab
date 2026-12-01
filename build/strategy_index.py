# -*- coding: utf-8 -*-
"""build/strategy_index.py — 전 전략을 한 목록으로 → data/strategy_index.json

왜 만드는가. 전략이 네 군데(배포 원장·종목 랩·자산 랩·기각 재검)에 흩어져 있었다. 그 나눔은
**전략이 무엇을 하는가가 아니라 어느 파일에서 나왔는가**를 따른 것이라, 보는 사람에게는
같은 것을 네 번 다르게 보여주는 셈이었다. 여기서 하나로 합친다.

묶는 축은 **성격(role)** 이다 — strategy_kinds.json의 어휘를 그대로 쓴다.
  수익엔진      무엇을 살지 고르는 전략(초과수익이 목적)
  배분기        얼마씩 담을지 정하는 전략
  위험감축      모전략의 노출을 줄여 낙폭을 관리
  타이밍오버레이 한 자산에 들어갈지 나갈지만 결정

같은 숫자를 세로로 비교하면 안 되기 때문에 성격이 첫 축이다 — 종목을 고르는 전략은 수익으로,
배분기는 샤프로, 오버레이는 낙폭으로 본다.

⚠ 수치는 **원본에서 그대로 옮긴다**. 여기서 새로 계산하지 않는다. 구간·대조군이 전략마다
   다르므로 그 사실을 record마다 싣고, 화면이 "같은 눈금이 아니다"를 말할 수 있게 한다.

  python build/strategy_index.py
"""
from __future__ import annotations
import io, json, os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from asset_backtest import pct1 as _pct1     # 비중 → 소수1자리·합 100.0(최대잔여법)
except Exception:                                # 임포트가 막히면 원값을 그대로 둔다
    def _pct1(w):                                # (틀린 척도로 그리느니 손대지 않는 편이 낫다)
        return [(k, v) for k, v in (w or {}).items() if v is not None]
try: sys.stdout.reconfigure(encoding="utf-8")   # Windows 콘솔(cp949)에서 ⚠·— 출력 시 UnicodeEncodeError 방지
except Exception: pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 논문 참고 — build/strategy_refs.json 을 **리포트와 같은 파일에서** 읽는다.
# 🚨 사본을 만들지 않는다. 같은 사실을 두 곳에 두면 한쪽만 고쳐진다(이 저장소가
#   되풀이 밟은 유형이다). 리포트(strategy_report.py)가 이미 이 파일로 논문 표를 그리는데
#   전략 랩(explorer)만 안 읽고 있었다 — 자료는 있고 그 화면에만 안 실렸다.
# ⚠ URL 은 지어내지 않는다. 저장소가 가진 링크가 아니면 화면이 **제목으로 학술검색
#   질의**를 만들어 건다(결정적이고 항상 열린다). 그 규약은 이 파일의 policy 에 적혀 있고
#   base 주소도 거기서 온다 — 화면에 주소를 박지 않는다.
def _load_refs():
    try:
        return json.load(io.open(os.path.join(ROOT, "build", "strategy_refs.json"),
                                 encoding="utf-8"))
    except Exception:
        return {}


REFS = _load_refs()
REF_PAPERS = REFS.get("papers") or {}
REF_SEARCH = ((REFS.get("search") or {}).get("base")
              or "https://scholar.google.com/scholar?q=")
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(DATA, "strategy_index.json")

# 등급 — '배포북에 넣을 것인가'에 대한 답. 랩 판정은 그 어휘로 옮긴다.
GRADE = {
    "deploy": "배포", "marginal": "제한적 유효", "reject": "미채택",
    "통과 후보": "통과 후보", "관례대로 유효": "통과 후보",
    # 2026-08-13 — 관문을 전부 끄면서 랩 규칙이 받는 등급(build/tech_backtest.py).
    "측정만": "측정만",
    # ⚠ "대조군 열위" 는 2026-08-08 에 정본에서 "열위" 로 통일했다. 옛 산출물을
    #   다시 읽을 때를 위해 매핑은 남긴다(지우면 옛 파일이 조용히 "판정 불가" 가 된다).
    "구별 불가": "구별 불가", "대조군 열위": "열위", "열위": "열위",
    "표본 부족 · 판정 불가": "판정 불가", "판정 불가": "판정 불가",
    "관례와 반대로 유의": "역방향 유의", "소수 사건 의존": "소수 사건 의존",
}
_PRW = None      # 같은 구간 지수(PR) 기준선을 계산하는 함수. main()에서 한 번 만든다.

GRADE_ORDER = ["배포", "제한적 유효", "측정만", "통과 후보", "역방향 유의", "구별 불가",
               "소수 사건 의존", "열위", "미채택", "판정 불가"]
ROLE_ORDER = ["수익엔진", "배분기", "위험방어", "타이밍오버레이", "미분류"]


# ── 대조군을 나란히 볼 수 있는가 ──────────────────────────────────────────
# 같은 표에 있다고 같은 잣대로 볼 수 있는 건 아니다. 대조군이 전략과 **같은 것을 목표로 할 때만**
# Δ샤프·초과수익을 우열로 읽을 수 있다.
#   수익엔진·배분기·타이밍오버레이 → 대조군과 목표가 같다(더 벌거나, 같은 위험에서 더 벌거나)
#   위험감축                      → 목표가 낙폭이다. 상시보유와 CAGR·샤프로 겨루면 지는 게 정상이고,
#                                 그 패배는 전략이 나쁘다는 뜻이 아니다 — 그래서 따로 뺀다.
# 여기에 표본 부족·대조군 현금(샤프 분모가 0에 가까워 Δ가 허수)을 더한다.
# ⚠ 방어보험은 2026-07-27 에 목록에서 사라졌지만(전 종목 제외) 여기에는 남긴다 — 제외를 되돌리면
#   대조군 판정이 먼저 필요해지고, 그때 이 집합에 없으면 CAGR·샤프로 우열을 매기는 오독이 되살아난다.
CMP_OFF_ROLE = {"위험방어", "위험감축", "방어보험"}   # 뒤 둘은 옛 어휘(호환용)


def tier_of(grade, pit, holds):
    """운용 등급 — «어떤 잣대로 쟀나». 문턱이 아니라 잣대의 종류다(위 rec 주석 참조)."""
    if grade == "판정 불가":
        return "판정 불가"
    if pit:
        return "시점정확 측정"
    if holds == "비중":
        return "측정만 (ETF·자산군)"
    return "측정만"


def comparability(role, grade, unstable, n_days=None):
    if unstable:
        return False, "대조군이 현금성이라 샤프 분모가 0에 가깝다 — Δ샤프가 허수가 된다(t만 본다)."
    if grade == "판정 불가":
        return False, "검정 구간이 짧아 어떤 수치가 나와도 실력과 운을 가를 수 없다."
    if role in CMP_OFF_ROLE:
        return False, ("목표가 수익이 아니라 낙폭·보험이다. 상시보유와 CAGR·샤프로 겨루면 지는 것이 "
                       "정상이고, 그 패배는 전략이 나쁘다는 뜻이 아니다 — 낙폭과 위기 구간으로 본다.")
    return True, None


def holds_kind(h):
    """지금 무엇을 들고 있는지 **종목 단위로** 보여줄 수 있는가."""
    if not h:
        return "없음"
    k = h.get("kind")
    if k == "xsec" and h.get("tickers"):
        return "종목"
    # 페어 롱숏 — 보유 단위가 종목이 아니라 **쌍**이다. 티커 목록으로 접으면 'AEE 를
    # 들고 있다'로 읽히는데 실제로 들고 있는 것은 AEE 롱 + CNP 숏이고, 그 방향조차
    # 형성 시점에는 정해져 있지 않다(스프레드가 ±2σ 벌어질 때 정해진다).
    if k == "pair" and h.get("weights"):
        return "페어"
    if k in ("asset", "sleeve") and h.get("weights"):
        return "비중"
    if k == "timing":
        return "노출"
    return "없음"


def load(fn):
    p = os.path.join(DATA, fn)
    if not os.path.exists(p):
        return None
    try:
        return json.load(io.open(p, encoding="utf-8"))
    except Exception:
        return None


def thin(a, k=60):
    """NAV 곡선을 k점으로 줄인다. 목록의 스파크라인은 폭이 320px라 그보다 촘촘할 이유가 없다 —
    원본을 그대로 실으면 290KB가 되고, 그 대부분이 화면에서 같은 픽셀에 찍힌다."""
    if not a or len(a) <= k:
        return a
    step = (len(a) - 1) / (k - 1)
    out = [a[min(len(a) - 1, round(i * step))] for i in range(k)]
    out[-1] = a[-1]          # 끝점은 반드시 실제 마지막 값(수익률이 잘리면 안 된다)
    return out


# ── 같은 구간 지수(PR) 기준선 ─────────────────────────────────────────────
# 전략마다 대조군이 다르다(동일가중 유니버스·SPY·60/40·현금…). 그래서 "그래서 좋은 건가"를
# 물으면 답이 전략마다 다른 잣대로 나온다. 누구나 아는 눈금 하나를 같이 얹는다 —
# **같은 구간의 S&P 500·NASDAQ 100 가격지수(PR)**다.
#
# ⚠ 이 줄은 판정용이 아니다. 전략 수익은 배당을 재투자한 총수익(TR) 기준인데 지수는 PR이라
#   배당이 빠져 있다. 2006년 이후 그 격차가 연 2.0%p다 — PR과 겨루면 전략이 그만큼 유리해
#   보인다.
# 🚨 2026-08-13 — 종전에는 여기에 "판정은 각 전략의 대조군(TR 대 TR)으로 한다"고 적혀 있었다.
#   **그 말이 이제 거짓이다.** 사용자 결정으로 판정 대조군도 전부 PR 이 됐다(자산 랩 SPY→^GSPC,
#   배포 원장 NDX/SPX TR→PR). 즉 이 줄과 판정선이 같은 눈금을 쓰게 됐지만, 그 대신
#   TR(전략) 대 PR(대조군)의 비대칭이 판정 안으로 들어왔다. pr_note 가 화면에 그렇게 적는다.
#
# 🚨 **주기가 곧 눈금이다 — 전략과 같은 주기로 재지 않으면 나란히 못 놓는다.**
#   같은 SPX·같은 구간인데 일간이냐 월말이냐로 값이 이만큼 갈린다(2006~2026 실측):
#     샤프 0.351(일간) vs 0.535(월말) · 변동성 19.35 vs 15.15 · MDD -56.78 vs -52.56.
#   CAGR만 싣던 동안은 티가 안 났지만(9.01 vs 9.00) 나머지 지표는 그대로 거짓 비교가 된다.
#
# ⚠ 그런데 **전략마다 주기가 다르다.** 원천 파일에는 그 사실이 안 적혀 있고 nav·chart 는
#   원천에서 이미 얇게 만들어 길이로도 못 읽는다(종목 전략 448점/8.9년, 13F 156점/13년).
#   실측으로 갈린다 — 12-1 모멘텀의 대조군 SPX 는 vol 18.93·MDD -33.92(일간)인데
#   13F 의 대조군 SPX 는 vol 14.45·MDD -24.77(월말)이다.
#   → 두 주기를 다 계산해 두고, **대조군이 지수인 전략은 그 대조군 수치에 맞는 쪽**을 고른다.
#     고를 근거가 없으면 다수인 일간으로 두고 화면에 그렇게 적는다(pr_basis).
def pr_baseline():
    A = load("assets.json") or {}
    dts, px = A.get("dates") or [], A.get("px") or {}
    if not dts:
        return None
    rf = (load("rf_monthly.json") or {}).get("monthly") or {}
    import sys as _s
    _s.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from tech_backtest import ann_stats            # noqa: E402  일간 — 원천 다수가 쓰는 것
    from strategy_metrics import series_block      # noqa: E402  월말 — 지표표가 쓰는 것

    # 계열은 한 번만 만든다 — 전략마다 다시 만들 이유가 없다.
    DAY, MON = {}, {}
    for tk, lab in (("^GSPC", "spx"), ("^NDX", "ndx")):
        a = px.get(tk)
        if not a:
            continue
        DAY[lab] = [(dts[i], a[i]) for i in range(len(dts)) if a[i]]
        last = {}
        for d, v in DAY[lab]:
            last[d[:7]] = (d, v)
        MON[lab] = [(m, last[m][0], last[m][1]) for m in sorted(last)]

    def window(start, end, rf_from="*"):
        """[start, end] 의 SPX·NDX 가격지수(PR)를 **두 주기 다** 잰다 → {'D':{...}, 'M':{...}}.

        rf_from 은 무위험이자율을 어디부터 평균 낼지다 — 원천이 쓴 규약을 그대로 따른다.
        ⚠ ann_stats 는 건네받은 rf **전체**의 평균을 쓴다. 그래서 어디서부터 잘라 주느냐가
          곧 샤프가 된다. 원천마다 규약이 다르다:
            · 종목 전략(tech_backtest)  rf[k] for k >= 패널 시작(2017-08)
            · 자산배분(asset_backtest) rf[k] for k >= 패널 시작 — 산출물의 rf_from 이 그 값이다
              (2026-08-04 에 그렇게 고쳐졌다. 여기 "파일 전체"라 적혀 있던 것이 낡은 기록이다)
          같은 SPX·같은 구간인데 여기서 다른 규약을 쓰면 대조군 열과 지수 열이 어긋난다
          (실측 0.627 vs 0.557).
          ⚠ 여기 "series_block 은 달마다 찾아 쓰므로 이 문제가 없다"고 적혀 있었는데
            **틀렸다**(2026-08-13). 월말 갈래도 rfw 를 써야 한다 — 아래 참조.
        """
        if not (start and end):
            return None
        # 🚨 2026-08-13 — end 가 **'YYYY-MM'(월 문자열)로 들어오는 원천이 있다**(13F 컨빅션 등
        #   월간 격자). 일간 날짜와 문자열로 비교하면 '2026-07-31' <= '2026-07' 이 False 라
        #   그 달이 통째로 빠진다 — 지수 열만 한 달 짧은 창으로 재게 되고, 같은 카드의
        #   대조군 열과 어긋난다(실측 샤프 0.892 vs 0.741, 차 0.151).
        #   ⚠ start 는 문제없다 — '2016-08-01' >= '2016-08' 은 True 다. end 만 늘린다.
        _endD = (end + "-99") if len(str(end)) == 7 else end
        out = {"D": {}, "M": {}}
        rfw = rf if rf_from == "*" else ({k: v for k, v in rf.items() if k >= rf_from} or rf)
        for lab in DAY:
            sel = [x for x in DAY[lab] if start <= x[0] <= _endD]
            if len(sel) >= 120:                    # 반년도 안 되면 눈금이 못 된다
                base = sel[0][1]
                out["D"][lab] = ann_stats([100.0 * x[1] / base for x in sel],
                                          [x[0] for x in sel], rfw)
            sel = [x for x in MON[lab] if start <= x[1] <= end]
            if len(sel) >= 7:
                base = sel[0][2]
                # 🚨 2026-08-13 — 여기가 **rf(파일 전체) 를 넘기고 있었다.** 위 일간 갈래는
                #   rfw(원천이 쓴 창)를 쓰는데 월말 갈래만 안 썼다. 독스트링이 "series_block 은
                #   달마다 찾아 쓰므로 이 문제가 없다"고 적어 두었는데 **그게 틀렸다** —
                #   실측으로 13F 컨빅션의 지수 샤프가 0.892(원천) vs 0.741(여기)로 갈렸고,
                #   차이 0.151 × 변동성 15.4 ≈ 2.3%p 가 정확히 rf 평균 차(3.72% vs 1.4%)다.
                b = series_block([100.0 * x[2] / base for x in sel], [x[0] for x in sel], rfw)
                for k in ("_ex", "_r", "label"):   # 관계지표용 원계열은 직렬화하지 않는다
                    b.pop(k, None)
                out["M"][lab] = b
        return out if (out["D"] or out["M"]) else None
    return window


# 이 전략의 지표가 어느 주기로 계산됐나 — 대조군이 지수면 그 수치가 답을 알려 준다.
# 변동성·MDD 는 주기에 크게 갈리므로(위 주석 실측) 둘의 합으로 맞춰 보면 판정이 선명하다.
PR_BASIS_TOL = 1.5          # %p 합. 이보다 멀면 '맞춘 것'으로 치지 않는다.


def pick_basis(bench, both, hint="D"):
    """('D'|'M', 실측여부). 못 맞추면 원천이 쓰는 규약(hint)으로 되돌린다.

    hint 는 빌더를 읽어서 정한다 — strategy_metrics.series_block 를 거치는 원천
    (배포 원장·기각 재검·거장 겹침)은 월말이고, tech/asset/ml 은 일간 ann_stats 다.
    이걸 안 주면 배포 원장 7종·기각 재검 2종이 월간 지표인데 일간 지수와 겨루게 된다.
    """
    lab = (bench or {}).get("label") or ""
    key = "spx" if "S&P 500" in lab else ("ndx" if ("NASDAQ" in lab or "NDX" in lab) else None)
    bv, bm = (bench or {}).get("vol"), (bench or {}).get("mdd")
    if key and bv is not None and bm is not None:
        sc = {}
        for b in ("D", "M"):
            ix = (both.get(b) or {}).get(key)
            if ix and ix.get("vol") is not None and ix.get("mdd") is not None:
                sc[b] = abs(bv - ix["vol"]) + abs(bm - ix["mdd"])
        if sc:
            win = min(sc, key=sc.get)
            if sc[win] <= PR_BASIS_TOL:
                return win, True
    if both.get(hint):
        return hint, False
    return ("D" if both.get("D") else "M"), False


def _regime_months():
    """월(YYYY-MM) → 국면 키. data/regime.json 의 history 가 단일 출처다."""
    R = load("regime.json") or {}
    return {h["dt"][:7]: h["r"] for h in (R.get("history") or []) if h.get("dt") and h.get("r")}


def _regime_meta(months):
    """국면별 표본 크기 — **개월 수와 '연속 구간' 수를 둘 다** 싣는다.

    🚨 이것이 이 표의 핵심이다. 과열은 26개월이지만 **전부 한 덩어리**(2021-04~2023-05)이고
      후기사이클은 4개월 한 덩어리다. 즉 '과열에 강한 전략'은 26개의 독립 관측이 아니라
      **사건 하나**에서 좋았던 전략이라는 뜻이다. 개월 수만 적으면 화면이 그 사실을 숨긴다.
    ⚠ 이 랩은 이미 '7국면이 다음 달을 못 가른다'를 정식으로 검정했다(data/regime.json 의
      fwd_note). 그러므로 이 표는 **검정이 아니라 서술**이다 — 국면을 보고 전략을 고르라는
      뜻으로 읽으면 안 된다.
    """
    cyc = load("regime_cycle.json") or {}
    ko = {p["k"]: p.get("ko") or p["k"] for p in (cyc.get("phases") or [])}
    order = [p["k"] for p in (cyc.get("phases") or [])]
    n, runs, prev, eps = {}, {}, None, {}
    for m in sorted(months):
        k = months[m]
        n[k] = n.get(k, 0) + 1
        if k != prev:
            runs[k] = runs.get(k, 0) + 1
            eps.setdefault(k, []).append([m, m])
        else:
            eps[k][-1][1] = m
        prev = k
    return {"order": [k for k in order if k in n] or sorted(n),
            "ko": {k: ko.get(k, k) for k in n},
            "now": (cyc.get("now") or {}).get("r"),
            "now_ko": (cyc.get("now") or {}).get("ko"),
            # 🚨 실제 시기를 같이 싣는다. '과열 26개월'만 적으면 26개의 관측처럼 보이는데
            #   실제로는 2021-04~2023-05 한 덩어리다. 화면이 그 날짜를 그대로 적어야
            #   읽는 사람이 '아 그 인플레 구간 얘기구나' 하고 제대로 값을 깎아 읽는다.
            "episodes": eps,
            "n": n, "runs": runs,
            "span": (min(months) + "~" + max(months)) if months else None,
            "note": "국면별 **월평균 수익**이다. ⚠ 검정이 아니라 서술이다 — 이 랩은 7국면이 "
                    "다음 달을 못 가른다는 것을 이미 검정했다(regime.json 의 fwd_note). "
                    "🚨 개월 수보다 **연속 구간 수**를 먼저 보라. 과열 26개월은 전부 한 덩어리"
                    "(2021-04~2023-05)이고 후기사이클은 4개월 한 덩어리다 — 그 칸의 순위는 "
                    "관측 26개가 아니라 **사건 하나**에서 나온 것이다. 구간이 여럿인 것은 "
                    "골디락스(6)와 회복(6)뿐이다."}


def _monthly_rets(rec_):
    """전략 레코드에서 월별 수익(%) 목록 [(YYYY-MM, r)] 을 꺼낸다.

    두 모양을 받는다 — chart.monthly(랩·자산 랩)와 dates+nav(배포 원장). 배포 쪽은 월별
    수익 배열이 아예 없어서 nav 에서 만든다. ⚠ 여기서 만든 값은 화면에 그리지 않는다.
    국면 평균을 내는 데만 쓴다(그림은 원본 nav 를 그대로 쓴다).
    """
    ch = rec_.get("chart") or {}
    mo = ch.get("monthly") or rec_.get("monthly")
    if mo:
        out = []
        for row in mo:
            if not isinstance(row, dict):
                continue
            m, r = row.get("m") or row.get("dt"), row.get("r")
            if m and isinstance(r, (int, float)):
                out.append((str(m)[:7], float(r)))
        if out:
            return out
    dts, nav = rec_.get("dates") or ch.get("dates"), rec_.get("nav") or ch.get("nav")
    if dts and nav and len(dts) == len(nav) and len(str(dts[0])) == 7:
        return [(str(dts[i])[:7], (nav[i] / nav[i - 1] - 1) * 100.0)
                for i in range(1, len(nav)) if nav[i - 1]]
    return []


def _regime_stats(rets, months, min_n=8):
    """국면별 월평균. 표본이 min_n 미만인 국면은 **넣지 않는다**(칸이 비고 '—' 로 나간다).

    ⚠ 0 이나 전체 평균으로 채우지 않는다 — 후기사이클(4개월)처럼 못 재는 칸을 숫자로 채우면
      화면이 없는 것을 지어내게 된다.
    """
    g = {}
    for m, r in rets:
        k = months.get(m)
        if k:
            g.setdefault(k, []).append(r)
    out = {}
    for k, v in g.items():
        if len(v) >= min_n:
            out[k] = {"v": round(sum(v) / len(v), 2), "n": len(v)}
    return out or None


# ── 최근 구간 수익 ────────────────────────────────────────────────────────
# 홈 맨 아래 '최근 성과 상위' 목록이 쓴다(2026-08-13 사용자 요청).
# 🚨 **여기서만 잴 수 있다.** rec() 이 nav 를 60점으로 얇게 만들기 직전이 원해상도가 남아
#   있는 유일한 자리다(원천은 주간 격자 833~980점). 얇아진 뒤에 재면 한 점이 넉 달을
#   덮어 '최근 1개월'이 실제로는 한 분기가 된다.
# ⚠ 기준일을 목표일에 **가장 가까운 실제 관측**으로 잡고, 그 날짜를 함께 싣는다. 주간
#   격자라 최대 ±7일이 어긋나는데, 그 사실을 안 적으면 화면이 없는 정밀도를 말하게 된다.
# ⚠ 전략마다 계열이 끝나는 날이 다르다(171종 2026-08-12 · 11종은 6~8주 먼저). 그래서
#   end 도 같이 싣는다 — 나란히 세우면 안 되는 줄이 어느 것인지 화면이 알아야 한다.
# ⚠ home_perf.HZ 와 **같은 목록**이어야 한다 — 홈의 두 블록이 같은 기간 버튼을 쓴다.
TR_HOR = [("1W", 7), ("1M", 30), ("3M", 91), ("6M", 181), ("12M", 365)]
# 🚨 월간 격자(배포 원장 8종 + 슬리브 3종)에서는 이보다 짧은 구간을 만들지 않는다.
#   한 점이 한 달이라 "최근 1주"를 물으면 전달 말 대비가 나온다 — 1주가 아니라 한 달이고,
#   그 줄이 주간 격자 전략들과 같은 열에 앉으면 순위가 통째로 거짓이 된다.
MONTHLY_MIN_DAYS = 28


# 지수 일간 계열 — trails 와 **같은 창**에서 재려고 여기 한 번만 만든다.
# 🚨 market_board 의 구간 수익을 가져다 쓰면 안 된다. 그쪽 기준일은 고정인데 전략의 창은
#   줄마다 다르다(기준일 08-07/07-31 · 끝 08-12/08-07/06-30 …). 다른 창의 두 수를 빼면
#   그 차이는 초과수익이 아니라 창 차이다 — 짧은 구간일수록 통째로 그것만 잰다.
_IXPX = None


def _ix_load():
    global _IXPX
    if _IXPX is not None:
        return _IXPX
    A = load("assets.json") or {}
    d, px = A.get("dates") or [], A.get("px") or {}
    _IXPX = {"d": d, "spx": px.get("^GSPC"), "ndx": px.get("^NDX"),
             "pos": {x: i for i, x in enumerate(d)},
             "last": {}}
    for i, x in enumerate(d):
        _IXPX["last"][x[:7]] = i            # 그 달의 마지막 거래일(월간 격자용)
    return _IXPX


def _ix_at(ix, day):
    """그 날짜(또는 그 이전 마지막 거래일)의 위치. 'YYYY-MM' 이면 그 달 말."""
    s_ = str(day)[:10]
    if len(s_) == 7:
        return ix["last"].get(s_)
    i = ix["pos"].get(s_)
    if i is not None:
        return i
    ks = [j for j, x in enumerate(ix["d"]) if x <= s_]
    return ks[-1] if ks else None


def trails_ix_of(base, end):
    """전략의 각 구간 [기준일 ~ 계열 끝] 에서 지수 수익(%). 못 재면 그 칸을 안 만든다."""
    if not base or not end:
        return None
    ix = _ix_load()
    if not ix["d"]:
        return None
    i1 = _ix_at(ix, end)
    if i1 is None:
        return None
    out = {}
    for k, d0 in base.items():
        i0 = _ix_at(ix, d0)
        if i0 is None or i0 >= i1:
            continue
        cell = {}
        for lab in ("spx", "ndx"):
            a = ix.get(lab)
            if a and a[i0] and a[i1]:
                cell[lab] = round((a[i1] / a[i0] - 1) * 100, 2)
        if cell:
            out[k] = cell
    return out or None


# 지수(PR)에 얹는 배당분. 연 2.00%p 는 이 랩의 실측이고 asset_backtest.PR_GAP 과 같은 수다.
PR_GAP = 2.00
PR_GAP_M = (1 + PR_GAP / 100.0) ** (1 / 12.0) - 1


def mdd_ix_of(dates, nav):
    """그 전략의 창에서 지수 최대낙폭(%). 화면이 전략 낙폭 옆에 나란히 놓는다.

    🚨 **전략과 같은 창·같은 산식**으로 잰다. market_board 의 고정 창 낙폭을 가져다 놓으면
       옆자리의 두 수가 다른 기간이 되어, 깊고 얕음이 아니라 기간 차이를 비교하게 된다.
    ⚠ 격자도 맞춘다. strategy_charts 의 idx_dd 는 115점으로 얇아진 격자라 같은 계열에서도
      값이 다르게 나온다(실측: 전략 낙폭 일간 −33.57 vs 얇은 격자 −34.40). 여기서는
      일간 종가로 다시 잰다.
    🚨 여기서 전략 낙폭을 다시 재지 않는다. rec() 가 받는 nav 는 **주간 격자**(833~980점)라
       장중·주중 저점을 놓쳐 낙폭이 얕게 나온다 — 실측 2026-08-14: 같은 전략을 주간으로
       재면 157종 중 156종이 얕아지고 중앙 1.52%p 차이가 났다(200일선 이격도 −38.07 →
       −35.52). 화면이 쓰는 전략 낙폭은 원 빌더가 **일간**으로 낸 metrics.mdd 이고,
       여기서 내는 지수 낙폭도 assets.json 의 **일간** 종가로 잰다. 두 수가 같은 잣대다.
    """
    if not dates or not nav or len(dates) != len(nav) or len(nav) < 3:
        return None
    ix = _ix_load()
    if not ix["d"]:
        return None
    i0, i1 = _ix_at(ix, str(dates[0])[:10]), _ix_at(ix, str(dates[-1])[:10])
    if i0 is None or i1 is None or i1 <= i0:
        return None

    def _mdd(seq):
        pk = None
        wo = 0.0
        for v in seq:
            if not v:
                continue
            pk = v if (pk is None or v > pk) else pk
            wo = min(wo, v / pk - 1.0)
        return round(wo * 100, 2)

    out = {}
    for lab in ("spx", "ndx"):
        a = ix.get(lab)
        if a:
            out[lab] = _mdd(a[i0:i1 + 1])
    return out if ("spx" in out or "ndx" in out) else None


_K4 = None


def _k4_of(name):
    """국면 라벨 재배열 검정 결과(data/regime_k4.json)를 그 전략에 붙인다.

    🚨 화면이 이름으로 다시 맞추지 않게 **여기서** 붙인다. 화면이 맞추면 이름이 한 글자
      바뀌는 날 조용히 안 붙고, 그 사실이 아무 데도 안 남는다.
    ⚠ 이것은 성적 판정이 아니다 — '광고하는 기전이 작동하는가'를 잰 것이다. 등급이 낮아도
      CAGR 은 높을 수 있고, 그때 버는 것은 국면이 아니라 배분·자산 선택이다.
    ⚠ 한 번 잰 값이다(2026-08-15). 재계산이 비싸(전략당 재배열 1000회) 매 빌드에 안 돈다.
      그래서 파일에 measured_at 을 박아 두고 화면이 그 날짜를 함께 적는다.
    """
    global _K4
    if _K4 is None:
        d = load("regime_k4.json") or {}
        _K4 = {x["name"]: x for x in (d.get("items") or [])}
        _K4["__meta__"] = {k: d.get(k) for k in ("measured_at", "n_shuffle", "protocol",
                                                 "grade_note", "window")}
    x = _K4.get(name)
    if not x or not x.get("grade"):
        return None
    return dict(x, **{k: v for k, v in (_K4.get("__meta__") or {}).items() if v})


_TK4 = None


def _tk4_of(sid):
    """타이밍 규칙의 노출 재배열 검정(data/timing_k4.json). 1부(_k4_of)와 같은 성격이다.

    ⚠ 1부는 이름으로 붙였는데 이쪽은 **sid** 로 붙인다 — 종목 랩은 sid 가 정본이고
      이름은 바뀔 수 있다. 붙이는 키는 그 파일이 정한 것을 그대로 쓴다.
    ⚠ 성적이 아니라 기전 검정이다. 22종 전부 초과가 음수이므로(상시보유를 못 이긴다)
      등급이 높다는 것은 '벌었다'가 아니라 **'재배열 대비 덜 잃었다'** 는 뜻이다.
      화면이 그 말을 그대로 적어야 한다.
    """
    global _TK4
    if _TK4 is None:
        d = load("timing_k4.json") or {}
        _TK4 = {x["sid"]: x for x in (d.get("items") or [])}
        _TK4["__meta__"] = {k: d.get(k) for k in ("measured_at", "n_shuffle", "bench",
                                                  "bench_cagr", "protocol")}
    x = _TK4.get(sid)
    if not x or not x.get("grade"):
        return None
    return dict(x, **{k: v for k, v in (_TK4.get("__meta__") or {}).items() if v})


def _pit_dist():
    """게시 중이면서 시점정확(PIT) 레그를 받은 규칙의 **생존편향 분포**.

    소급 초과 − PIT 초과 = 그 규칙의 초과수익 중 생존편향이 만든 몫이다.
    ⚠ 등급을 매기지 않는다 — 세는 것뿐이다. 이 랩은 2026-08-13 에 성적 문턱을 없앴고,
      PIT 초과가 음수인 것은 성적이지 타당성 실패가 아니다(게시 규칙의 42%가 그렇다).
    ⚠ 화면은 이 값을 **전사만** 한다. 화면이 다시 세면 두 곳이 갈린다.
    """
    T = load("tech_strategies.json") or {}
    P = load("pit_strategies.json") or {}
    live = {x["sid"] for x in (T.get("strategies") or [])}
    rows = [x for x in (P.get("strategies") or []) if x.get("sid") in live]
    if not rows:
        return None
    neg = bias = ok = 0
    bs = []
    worst = None
    for x in rows:
        pe = x.get("excess_cagr")
        be = x.get("bias_excess") or 0.0
        if pe is None:
            continue
        bs.append(be)
        if worst is None or be > worst[1]:
            worst = (x["sid"], be, x.get("name"))
        if pe <= 0:
            neg += 1
        elif (pe + be) / pe >= 2.0:
            bias += 1
        else:
            ok += 1
    n = neg + bias + ok
    if not n:
        return None
    bs.sort()
    return {
        "n": n, "n_lab": len(live),
        "neg": neg, "bias": bias, "ok": ok,
        "pct_neg": round(100.0 * neg / n, 1),
        "pct_bias": round(100.0 * bias / n, 1),
        "pct_ok": round(100.0 * ok / n, 1),
        "bias_median": round(bs[len(bs) // 2], 2),
        "bias_max": round(worst[1], 2) if worst else None,
        "bias_max_sid": worst[0] if worst else None,
        "bias_max_name": worst[2] if worst else None,
        "note": ("게시 중이면서 시점정확 레그를 받은 %d종을 센 것이다. '부호 반전'은 "
                 "생존편향을 걷으면 대조군에 진다는 뜻이고, '편향 우세'는 초과의 절반 "
                 "이상이 편향이라는 뜻이다(문턱 2.0 은 PREREG-2026-08-14-FLOW 의 F2 와 "
                 "같은 값). 등급이 아니라 계수다." % n),
    }


def winrate_of(dates, nav):
    """월간 승률 — S&P 500 을 이긴 달의 비율(%)과 그 표본 개월수.

    🚨 잣대를 **S&P 500 하나로 고정한다.** 전략마다 대조군이 다른데 승률만 자기 대조군으로
       재면, 바로 옆 'vs S&P 500' 열과 다른 자를 쓰는 두 숫자가 한 줄에 앉는다.
       (이 랩이 그 사고를 이미 두 번 냈다 — 섹터 샤프 · 지수 샤프.)

    🚨 지수에 **배당을 얹고 나서 비교한다.** 안 그러면 이 열은 전략이 아니라 배당을 잰다 —
       2026-08-14 실측: 보정 전후로 승률이 갈리는 달이 전체 21,309개월 중 10.6% 이고,
       SPY 를 대부분 들고 있는 게이트형 52종은 낙차가 **최대 57%p**(a-ebp-gate 88.4%→31.4%)
       였다. 그런 전략의 월간 초과는 배당분(월 0.165%p)뿐이라 원본 승률은 '지수를 이겼다'가
       아니라 '지수에 배당이 없다'를 세고 있었다. 격차 2.00%p/년은 이 랩이 SPY 11.19% vs
       ^GSPC 9.19%(2006~2026)로 잰 값이고 asset_backtest 의 alpha_adj 가 쓰는 것과 같다.
    ⚠ 그래서 이 열은 **엄격한 쪽으로 틀린다** — 지수를 그대로 복제하는 달은 '진 달'로 센다.
      게이트형이 30%대로 나오는 것은 고장이 아니라 그 전략이 대부분의 달에 지수 그 자체라는
      뜻이다. 그 전략의 값어치는 이 열이 아니라 최대낙폭 열에 있다.
    ⚠ 두 계열을 **같은 두 날짜**로 잰다. 전략의 월말 관측일에 지수를 맞추므로 창이 안 어긋난다.
    ⚠ 달을 건너뛴 구간은 세지 않는다. 인접한 달끼리만 짝지어야 '한 달'이 한 달이다.
    """
    if not dates or not nav or len(dates) != len(nav) or len(nav) < 3:
        return None
    ix = _ix_load()
    spx = ix.get("spx")
    if not ix["d"] or not spx:
        return None
    # SPX·NDX 를 **같은 루프에서** 잰다(사용자 요청 2026-08-29). 두 벌로 나눠 짜면
    #   창·허들·건너뛴 달 처리가 갈릴 자리가 생긴다 — 한 벌로 둔다.
    ndx = ix.get("ndx")
    ends = {}
    for i, d in enumerate(dates):
        ends[str(d)[:7]] = i                  # 그 달의 마지막 관측
    ms = sorted(ends)
    if len(ms) < 14:
        return None                           # 12달을 못 채우면 안 싣는다(0 으로 안 채운다)

    def _nxt(m):
        y, mo = int(m[:4]), int(m[5:7])
        return "%04d-%02d" % ((y + 1, 1) if mo == 12 else (y, mo + 1))

    win = n = 0
    win_n = n_n = 0                            # NDX 대비
    # 첫 달은 건너뛴다 — 전략 시작일이 월 중이면 그 달의 '마지막 관측'이 월말이 아니다.
    for a, b in zip(ms[1:], ms[2:]):
        if b != _nxt(a):
            continue
        i0, i1 = ends[a], ends[b]
        j0, j1 = _ix_at(ix, str(dates[i0])[:10]), _ix_at(ix, str(dates[i1])[:10])
        if j0 is None or j1 is None or not nav[i0] or not spx[j0] or not spx[j1]:
            continue
        n += 1
        _g = nav[i1] / nav[i0]
        if _g > (spx[j1] / spx[j0]) * (1 + PR_GAP_M):
            win += 1
        # ⚠ NDX 는 결측일 수 있으므로 **자기 분모**를 따로 센다. spx 분모를 재활용하면
        #   NDX 가 없는 달이 «진 달» 로 세어져 조용히 낮아진다.
        if ndx and j0 < len(ndx) and j1 < len(ndx) and ndx[j0] and ndx[j1]:
            n_n += 1
            if _g > (ndx[j1] / ndx[j0]) * (1 + PR_GAP_M):
                win_n += 1
    if n < 12:
        return None
    out = {"win": round(win * 100.0 / n, 1), "n": n, "pr_gap": PR_GAP}
    if n_n >= 12:
        out["win_ndx"] = round(win_n * 100.0 / n_n, 1)
        out["n_ndx"] = n_n
    return out


def trails_of(dates, nav):
    """구간별 누적수익(%) 과 그때 실제로 쓴 기준일. 못 재면 그 칸을 안 만든다."""
    if not dates or not nav or len(dates) != len(nav) or len(nav) < 3:
        return None, None
    import datetime as _dt
    # 🚨 격자가 **월말('YYYY-MM')로 들어오기도 한다** — 배포 원장 8종과 슬리브 결합 3종이
    #   그렇다. 그걸 일간으로 파싱하면 fromisoformat 이 터져 11종이 조용히 빠진다
    #   (실제로 그랬다). load_index_tr 이 같은 사유로 같은 분기를 갖고 있다.
    monthly = all(len(str(d)) == 7 for d in dates)
    try:
        d1 = (_dt.date(int(str(dates[-1])[:4]), int(str(dates[-1])[5:7]), 1) if monthly
              else _dt.date.fromisoformat(str(dates[-1])[:10]))
    except Exception:
        return None, None
    last = nav[-1]
    if not last:
        return None, None
    out, base = {}, {}
    tgts = [(k, (d1 - _dt.timedelta(days=nd)).isoformat()) for k, nd in TR_HOR]
    tgts.append(("YTD", "%d-12-31" % (d1.year - 1)))
    _cut = 7 if monthly else 10
    for k, tgt in tgts:
        if monthly and k != "YTD" and dict(TR_HOR).get(k, 999) < MONTHLY_MIN_DAYS:
            continue                      # 월간 격자에 1주 칸을 만들지 않는다(위 주석)
        ks = [i for i, d in enumerate(dates) if str(d)[:_cut] <= tgt[:_cut]]
        if not ks:
            continue                      # 구간이 그만큼 안 된다 — 0 으로 채우지 않는다
        i0 = ks[-1]
        # 🚨 **가장 가까운 관측**을 쓴다. '목표일 이하의 마지막' 만 보면 주간 격자에서
        #   기준일이 최대 한 주 더 뒤로 밀린다 — 실측으로 '1주' 칸이 12일(07-31~08-12)을
        #   재고 있었다. 라벨이 1주인데 12일을 재면 그것이 거짓이다.
        #   ⚠ 미래참조가 아니다. 뒤 후보(i0+1)도 기준일이지 수익 끝점이 아니고, 언제나
        #     오늘보다 과거다. 창이 짧아질 뿐 없는 정보를 쓰지 않는다.
        if k != "YTD" and i0 + 1 < len(dates) - 1:
            _t = _dt.date.fromisoformat(tgt) if not monthly else None
            if _t is not None:
                try:
                    _a = abs((_dt.date.fromisoformat(str(dates[i0])[:10]) - _t).days)
                    _b = abs((_dt.date.fromisoformat(str(dates[i0 + 1])[:10]) - _t).days)
                    if _b < _a:
                        i0 = i0 + 1
                except Exception:
                    pass
        if not nav[i0]:
            continue
        out[k] = round((last / nav[i0] - 1) * 100, 2)
        base[k] = str(dates[i0])[:10]
    # ⚠ 월간 격자는 눈금이 굵다 — '최근 1개월'이 실제로는 한 달 전 월말 대비다.
    #   화면이 기준일을 적으므로 숨겨지지 않는다.
    return (out or None), (base or None)


# 시점정확을 못 잰 규칙의 사유 — data/pit_strategies.json 의 excluded 를 그대로 옮긴다.
# ⚠ 여기서 문장을 짓지 않는다. 원천이 적은 것을 옮기되 t 수치만 뗀다(위 rec 주석 참조).
_PIT_NA = None
_PIT_NA_TIMING = None


def _pit_na(sid, kind=None):
    """시점정확을 못/안 잰 사유. **없으면 None 이고 카드는 그 줄을 안 그린다.**

    🚨 2026-08-14 — 타이밍 규칙 22종이 사유 없이 빈칸으로 나가고 있었다. 화면에는
      "시점정확으로 재지 못했다" 만 찍히고 왜인지가 없었다 — 빈칸은 '해당 없음' 과
      '아직 안 쟀다' 를 구별하지 못한다. 원천(pit_strategies.json)의 na_timing 을
      그 줄에 잇는다. ⚠ 여기서 문장을 짓지 않는다. 원천이 적은 것을 옮길 뿐이다.
    """
    global _PIT_NA, _PIT_NA_TIMING
    if _PIT_NA is None:
        _doc = load("pit_strategies.json") or {}
        _PIT_NA = _doc.get("excluded") or {}
        _PIT_NA_TIMING = _doc.get("na_timing") or ""
    v = _PIT_NA.get(sid)
    if not v:
        # 🚨 2026-08-19 — 원본이 스스로 사유를 실어 보내면 그것을 쓴다(guru_clone 이 첫 사례).
        #   종전에는 사유가 없으면 화면이 «자산배분이라 종목 축이 없다» 는 **일반론을 지어냈고**,
        #   그것이 13F 복제처럼 개별 종목을 사는 규칙에는 거짓이었다.
        for _f in ("guru_clone.json", "asset_strategies.json"):
            _d = load(_f) or {}
            for _r in (_d.get("strategies") or []):
                if isinstance(_r, dict) and _r.get("sid") == sid and _r.get("pit_na"):
                    return {"sid": sid, "why": _r["pit_na"]}
        if kind == "timing" and _PIT_NA_TIMING:
            return {"sid": sid, "why": _PIT_NA_TIMING}
        return None
    why = v if isinstance(v, str) else (v.get("why") or v.get("reason") or "")
    if not why:
        return None
    import re as _re
    why = _re.sub(r"\s*🚨?\s*소급 t [\d.]+ 를[^.]*\.", "", why).strip()
    return {"sid": sid, "why": why}


def rec(**kw):
    # ⚠ thin() 앞에서 잰다(위 주석). 순서를 바꾸면 조용히 값이 뭉개진다.
    # ⚠ dates 는 재고 나서 **버린다.** 원해상도(833~980점)로 실으면 파일이 커지고,
    #   더 나쁘게는 60점으로 얇아진 nav 와 길이가 어긋나 짝이 안 맞는 배열 둘이 남는다.
    # 🚨 구간수익(trails)은 **계열의 끝**에서 잰다 — 그 끝은 2026-08-23 부터 지표 기준일
    #   (전월말)보다 뒤일 수 있다(곡선은 오늘까지 간다). 그래서 아래 지수 대조도 같은
    #   끝을 써야 한다. end(지표 기준일)를 쓰면 «다른 창 둘의 차» 를 초과수익이라 부르게
    #   되는데, 짧은 구간일수록 그 차이만 재게 된다.
    _pxend = kw.get("px_end") or (kw.get("dates") or [None])[-1] or kw.get("end")
    _tr, _trb = trails_of(kw.get("dates"), kw.get("nav"))
    _wr = winrate_of(kw.get("dates"), kw.get("nav"))
    if _wr:
        kw["winrate"] = _wr
    _mi = mdd_ix_of(kw.get("dates"), kw.get("nav"))
    if _mi:
        kw["mdd_ix"] = _mi
    kw.pop("dates", None)
    if _tr:
        kw["trails"], kw["trails_base"] = _tr, _trb
        # 같은 창의 지수 수익 — 화면이 'vs S&P 500' 열을 만들 수 있게(위 _ix_load 주석).
        _ti = trails_ix_of(_trb, _pxend)
        if _ti:
            kw["trails_ix"] = _ti
    for key in ("nav", "bnav"):
        if kw.get(key):
            kw[key] = thin(kw[key])
    # 국면 라벨 재배열 검정 — 해당되는 전략에만 붙는다(2026-08-15 감사).
    _k4 = _k4_of(kw.get("name") or "")
    if _k4:
        kw["k4"] = _k4
    if not _k4:
        # 🚨 종목 전략은 인덱스 sid 가 tech 원본 앞에 "t-" 를 덧붙인 것이다
        #   (t-kelly → t-t-kelly). 감사 파일은 **원본 sid** 를 쓰므로 벗겨서 맞춘다.
        #   ⚠ 이걸 안 하면 조용히 하나도 안 붙는다 — 실제로 그랬다(붙은 것 0종).
        _sid0 = kw.get("sid") or ""
        _t4 = _tk4_of(_sid0) or (_tk4_of(_sid0[2:]) if _sid0.startswith("t-") else None)
        if _t4:
            kw["k4"] = _t4
    kw.setdefault("role", "미분류")
    kw.setdefault("grade", "판정 불가")
    # 🚨 2026-08-23 사용자 지적 «운용 등급 써놓고 구분이 없다». 맞다 — 2026-08-16 에
    #   t·문턱을 전부 걷으면서 랩 규칙이 전부 «측정만» 한 칸에 들어갔고, 그 뒤로 이 칸은
    #   아무것도 안 갈랐다(121종 중 121종이 같은 글자).
    #   ⚠ 문턱을 되살리지 않는다 — 사용자가 없앤 것이고 이 랩은 선을 긋지 않기로 했다.
    #     대신 **«어떤 잣대로 쟀나»** 로 가른다. 그건 판정이 아니라 사실이고, 화면이 그것을
    #     말해야 독자가 서로 다른 눈금의 두 수를 나란히 놓고 안 읽는다.
    #   ⚠ 한 곳에서만 정한다 — 호출부마다 적으면 언젠가 갈린다.
    kw["tier"] = tier_of(kw["grade"], bool(kw.get("pit")), kw.get("holds"))
    # ── 2026-08-25 — 머리 숫자를 시점정확으로 돌린다 ──────────────────────────
    #   사용자 결정(build/PREREG-2026-08-25-DEFAULT-PIT.md) — «시점정확 + 상위 80% 종목으로
    #   전략들을 구성해. 모든 전략에 적용».
    #   종전에는 metrics 가 소급(오늘 518종을 과거로 소급)이고 시점정확은 pit 블록에 따로
    #   있었다. 그 배치가 «소급이 정상이고 시점정확은 참고» 라고 말했는데 측정은 반대였다 —
    #   프로그인더팬은 초과수익의 90%가 편향이었고 12-1 모멘텀도 편향 34.4%p 다.
    #   소급을 지우지 않는다. metrics_retro 로 남긴다 — 기록을 지우지 않는 것이 이 랩의
    #   규약이고, 편향의 크기는 두 수가 다 있어야 읽힌다.
    #   PIT 레그가 없는 규칙(자산배분 ETF·서브산업 3종)은 손대지 않는다. 그쪽은 «종목 편입»
    #   개념이 없거나 자료가 없어 시점정확이 성립하지 않는다.
    _p = kw.get("pit") or {}
    if _p.get("cagr") is not None and _p.get("sharpe") is not None:
        kw["metrics_retro"] = kw.get("metrics")
        kw["metrics"] = {"cagr": _p.get("cagr"), "vol": _p.get("vol"),
                         "sharpe": _p.get("sharpe"), "mdd": _p.get("mdd")}
        if _p.get("bench_cagr") is not None:
            kw["bench_retro"] = kw.get("bench")
            kw["bench"] = {"cagr": _p.get("bench_cagr"), "sharpe": _p.get("bench_sharpe"),
                           "mdd": _p.get("bench_mdd")}
        if _p.get("excess_cagr") is not None:
            kw["excess_cagr_retro"] = kw.get("excess_cagr")
            kw["excess_cagr"] = _p.get("excess_cagr")
        if _p.get("t") is not None:
            kw["t_retro"] = kw.get("t")
            kw["t"] = _p.get("t")
        if _p.get("bench_sharpe") is not None:
            kw["d_sharpe_retro"] = kw.get("d_sharpe")
            kw["d_sharpe"] = round(_p["sharpe"] - _p["bench_sharpe"], 3)
        kw["basis"] = "pit"
    else:
        kw["basis"] = "retro"
    # 🚨 2026-09-22 — 현금 대조군 이름표(tech_backtest.bench_is_cash 가 판정해 bench_cash 로 넘긴다).
    #   숏·시장중립은 랩 본편이 현금(무위험)을 대조군으로 굴리는데 이름표는 파일 머리의
    #   「S&P 500(PR) 매수후보유」 하나가 전 규칙에 붙어 있었다 → 「금리민감 과열 15 숏」 카드가
    #   현금 수치를 «S&P 500 대비» 라고 적었다(explorer 렌더 검사가 CI 에서 잡았다).
    #   ⚠ **화면에 남는 대조군**에만 붙인다. 시점정확(PIT)으로 갈아 끼운 규칙(프로그인더팬 롱숏
    #     4종)은 머리 대조군이 PIT 레그의 것(그때 지수 멤버 동일가중)이라 현금이 아니다 —
    #     그때는 물러난 소급 대조군(bench_retro, 그쪽이 현금)에만 이름을 단다.
    _cash_lab = kw.pop("bench_cash", None)
    if _cash_lab:
        if kw["basis"] == "retro":
            kw["bench_label"] = _cash_lab
            kw["bench"] = dict(kw.get("bench") or {}, label=_cash_lab)
        elif kw.get("bench_retro") is not None:
            kw["bench_retro"] = dict(kw["bench_retro"], label=_cash_lab)
    # 분류는 여기 한 곳에서만 매긴다. 출처마다 따로 계산하면 같은 전략이 화면에서
    # 다른 칸에 들어가는 일이 생긴다.
    kw["holds"] = holds_kind(kw.get("holdings"))
    ok, why = comparability(kw["role"], kw["grade"], kw.get("bench_unstable"))
    kw["cmp_ok"] = ok
    if why:
        kw["cmp_why"] = why
    if _PRW:
        both = _PRW(kw.get("start"), kw.get("end"), kw.pop("rf_from", "*"))
        if both:
            # 대조군 이름은 bench 안에 있기도 하고(종목 전략) 레코드 최상위에만 있기도 하다
            # (자산배분 31종). 주기 판정은 둘 다 봐야 한다.
            _b = dict(kw.get("bench") or {})
            _b.setdefault("label", None)
            if not _b["label"]:
                _b["label"] = kw.get("bench_label")
            _k, _sure = pick_basis(_b, both, kw.pop("pr_hint", "D"))
            pr = both.get(_k) or {}
            if pr:
                kw["pr"] = pr
                kw["pr_basis"] = ("월말" if _k == "M" else "일간") + ("" if _sure else " (원천 규약)")
                _s = pr_split(kw)
                if _s:
                    kw["pr_split"] = _s
    return kw


# ── 대조군 판정 ↔ 지수 눈금이 엇갈리는가 ──────────────────────────────────
# 왜 필요한가. 전략은 자기 대조군(동일가중 유니버스·모전략·같은 풀 1/N …)으로 판정한다.
# 그런데 그 판정과 '세상의 눈금(지수)'이 반대로 나오는 전략이 있다 — 그때 초과수익의 정체가
# 갈린다. 동일가중은 못 이겼는데 지수는 이겼다면 그 초과분은 종목선택이 아니라 **동일가중이
# 만든 사이즈 틸트**일 수 있다. 반대면 고르기는 됐지만 살 수 있는 대안을 못 넘은 것이다.
# 어느 한쪽만 보면 이 구분이 사라지므로, 엇갈릴 때만 표시한다.
#
# ⚠ TR/PR 보정. 전략 수익은 배당 재투자(TR)인데 지수는 가격지수(PR)라 배당이 빠져 있다.
#   보정 없이 비교하면 전략이 연 2%p 유리해 보여 '지수를 이겼다'가 과다 발생한다.
#   pr_baseline()의 주석과 같은 값(연 2.0%p)을 지수 쪽에 더해 TR 근사로 맞춘 뒤 비교한다.
PR_TR_GAP = 2.0        # 지수 PR→TR 근사 보정(%p/년). 2006년 이후 실측 격차.


def pr_split(kw):
    m = kw.get("metrics") or {}
    b = kw.get("bench") or {}
    pr = kw.get("pr") or {}
    sc, bc = m.get("cagr"), b.get("cagr")
    if sc is None or bc is None or not kw.get("cmp_ok"):
        return None                      # 판정 자체가 성립 안 하면 엇갈림도 말하지 않는다
    win_bench = sc > bc
    out = []
    for k, lab in (("spx", "S&P 500"), ("ndx", "NASDAQ 100")):
        ic = (pr.get(k) or {}).get("cagr")
        if ic is None:
            continue
        win_idx = sc > (ic + PR_TR_GAP)
        if win_idx != win_bench:
            out.append({"k": k, "label": lab,
                        "d_bench": round(sc - bc, 2),
                        "d_idx": round(sc - (ic + PR_TR_GAP), 2)})
    if not out:
        return None
    # 🚨 2026-08-13 — 판정 대조군을 전부 PR 로 통일한 뒤로 이 패널의 성격이 **바뀌었다.**
    #   종전에는 '서로 다른 두 기준선'의 엇갈림이었는데, 이제 129종은 기준선도 눈금도 같은
    #   S&P 500(PR)이라 남은 차이가 **배당 하나뿐**이다(d_idx 는 PR_TR_GAP 을 더한 값).
    #   그런데 문구는 여전히 "두 기준이 서로 다른 답을 준다"고 말한다 — 같은 지수를 두 번
    #   비교해 놓고 다른 기준이라 부르면 읽는 사람이 없는 대조군을 상상하게 된다.
    #   대조군 이름에 (PR)이 있으면 **배당이 원인이라고 곧바로 적는다.**
    _bl = (kw.get("bench_label") or (kw.get("bench") or {}).get("label") or "")
    if "(PR)" in _bl:
        why = ("차이는 배당 하나다 — 판정 기준이 배당 없는 지수(PR)라 "
               + ("초과분이 있는 것으로 나오지만, 배당까지 넣은 눈금(연 +%.1f%%p)으로는 못 넘는다. "
                  "즉 이 초과분은 전략이 만든 것이 아니라 대조군이 배당을 못 받아 생긴 것이다."
                  % PR_TR_GAP
                  if win_bench else
                  "초과분이 없는 것으로 나오지만, 배당까지 넣은 눈금으로는 넘는다."))
    else:
        # 🚨 2026-08-12 — '대조군'이라는 말을 화면에서 뺐다(사용자 요청). 두 비교 기준을
        #   각각의 이름으로 부른다: 이 전략이 판정에 쓰는 기준선 vs 실제로 살 수 있는 지수.
        why = ("두 기준이 서로 다른 답을 준다 — "
               + ("이 전략이 쓰는 기준선으로는 초과분이 없는데 실제 살 수 있는 지수는 넘었다. "
                  "기준선 자체의 성격에서 온 이득일 수 있다."
                  if not win_bench else
                  "기준선은 넘었지만 실제 살 수 있는 지수는 못 넘었다."))
    return {"win_bench": win_bench, "vs": out, "why": why}


def main() -> int:
    global _PRW
    _PRW = pr_baseline()
    rows = []

    # 배포 원장의 현재 보유 — 두 파일에 나뉘어 있다(무료 재현본 / 비공개 DB 산출본).
    # 통합 목록이 '구성종목을 볼 수 있는 전략인가'로 나누려면 이걸 같이 봐야 한다.
    # 안 그러면 실제로는 보여줄 수 있는 6건이 '없음' 칸으로 떨어진다.
    HOLD_DEP = {}
    for _f in ("strategy_holdings.json", "strategy_holdings_db.json"):
        for _k, _v in ((load(_f) or {}).get("strategies") or {}).items():
            pos = _v.get("positions") or []
            if not pos:
                continue
            HOLD_DEP[_k] = {
                "kind": {"stocks": "xsec"}.get(_v.get("kind"), "asset"),
                "as_of": _v.get("as_of"), "n": len(pos), "note": _v.get("note"),
                "tickers": sorted(x.get("t") for x in pos if x.get("t")),
                "names": {x["t"]: (x.get("n") or x["t"]) for x in pos if x.get("t")},
                # 🚨 2026-08-10 — 척도를 통일한다. 배포 원장의 w 는 **0~1**(합 1.0)인데
                #   자산 랩에서 오는 weights 는 0~100 이고, 화면(explorer·report)은 둘을
                #   구분 없이 toFixed(1)+'%' 로 그린다. 그래서 배포 6건은 0.0435 → '0.0%'
                #   처럼 **전 종목이 0.0%** 로 나갔다. 한 필드에 척도가 둘이면 언젠가 이렇게 된다.
                #   pct1 은 자산 랩이 쓰는 그 함수다(최대잔여법 · 합이 정확히 100.0).
                #   ⚠ 새로 구현하지 않고 가져다 쓴다 — 같은 식을 두 벌 두면 한쪽만 고쳐진다.
                "weights": _pct1({(x.get("t") or x.get("n")): x.get("w")
                                  for x in pos if x.get("w") is not None}),
            }

    # ── ① 배포 원장 ── 성격은 strategy_detail.json이 들고 있다(화면이 쓰던 축 그대로).
    dep = load("deploy_index.json") or {}
    det = load("strategy_detail.json") or {}
    bt = (load("strategy_backtests.json") or {}).get("strategies") or {}
    for x in (dep.get("items") or []):
        n = x["n"]
        d = det.get(n) or {}
        b = bt.get(n) or {}
        m = (b.get("metrics") or {}).get("s") or {}
        bm = (b.get("metrics") or {}).get("b") or {}
        rows.append(rec(
            sid=x["sid"], name=n, alias=x.get("alias"), aka=x.get("aka") or [],
            role=d.get("kind") or "미분류", grade=GRADE.get(x.get("v"), "판정 불가"),
            src="배포 원장", cat=x.get("c"),
            pr_hint="M",   # strategy_metrics.series_block(월말)이 만든 지표다

            rule=x.get("t"), why=x.get("vt"),
            start=b.get("start"), end=b.get("end"),
            # 곡선이 닿는 마지막 날 — 구간수익의 지수 대조가 이 끝을 쓴다(rec 머리말).
            px_end=b.get("px_end"),
            # 변동성·MDD 도 옮긴다 — 원천(series_block)에 다 있는데 셋만 옮기고 있었다.
            # 화면의 지수 비교표가 '연변동성 —' 로 비고, 주기 판정도 근거를 잃는다.
            metrics={"cagr": m.get("cagr"), "sharpe": m.get("sharpe"), "vol": m.get("vol"),
                     "mdd": b.get("mdd_b") and m.get("mdd") or m.get("mdd")},
            bench={"label": b.get("bench_label"), "cagr": bm.get("cagr"),
                   "sharpe": bm.get("sharpe"), "vol": bm.get("vol"), "mdd": bm.get("mdd")},
            nav=b.get("nav"), bnav=b.get("bench"), dates=b.get("dates"),
            bench_label=b.get("bench_label"),
            # 🚨 2026-08-13 — 보조 대조군을 원장 카드에도 싣는다. 판정선을 지수로 올리면서
            #   원래 대조군('모전략'·'동일 유니버스 균등'·'SPY 원계열')을 보조로 내렸는데,
            #   여기서 안 넘기면 그 질문이 '판정 축' 칸에서 사라진다 — 낙폭 차트 범례에만
            #   남아 있어서는 "이 변형이 원판보다 나은가"를 아무도 못 읽는다.
            #   ⚠ t 가 아니라 z 를 쓴다. 원장 지표는 월간 계열이라 strategy_metrics 가
            #     ΔSharpe 의 z 를 이미 냈고, 여기서 t 를 새로 만들면 채점기가 두 벌이 된다.
            bench_alt=(lambda _v2, _b2: {
                "label": b.get("bench2_label"), "t": _v2.get("d_sharpe_z"), "tlab": "ΔSharpe z",
                "d_sharpe": _v2.get("d_sharpe"),
                "metrics": {"cagr": _b2.get("cagr"), "sharpe": _b2.get("sharpe"),
                            "vol": _b2.get("vol"), "mdd": _b2.get("mdd")},
            } if (b.get("bench2_label") and _v2.get("d_sharpe_z") is not None) else None)(
                ((b.get("metrics") or {}).get("vs2") or {}),
                ((b.get("metrics") or {}).get("b2") or {})),
            holdings=HOLD_DEP.get(n),
        ))

    # ── ② 종목 전략 ──
    t = load("tech_strategies.json") or {}
    # 대조군이 현금인 규칙을 가르는 판정은 랩 본편에 하나만 있다 — 여기서 다시 적지 않는다.
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import tech_backtest as _TB                     # noqa: E402  표준 라이브러리만 쓴다(0.1초)
    # SPX(TR) Sharpe 미달 종목선택 제외는 2026-07-28 에 **되돌렸다**(사용자 결정).
    # 종목 전략은 전부 목록에 싣는다 — 판정(등급)이 이미 그 정보를 담고 있고, 목록에서까지
    # 빼면 '무엇을 재고 무엇을 버렸나'가 화면에서 사라진다.
    _hidden, _hidden_bond, _hidden_sids = [], [], set()
    # 🚨 시가총액 하한 변형 4종을 **목록에서 뺀다**(사용자 결정 2026-08-13).
    #   사용자 사유는 "필터 없는 전략보다 성과가 별로"였고, 나는 그 사유가 뒤집혀 있다고
    #   실측으로 알렸다 — 이 넷은 성과를 노린 전략이 아니라 **생존편향을 재려고 등록한
    #   진단**이고(PREREG-2026-08-12-MCAPFLOOR), CAGR 이 낮은 것은 성적이 나빠서가 아니라
    #   편향이 절반 빠졌기 때문이다(45.24→20.99 · 43.74→17.42 · 31.01→12.59 %p).
    #   즉 39% 쪽이 53% 쪽보다 진짜에 가깝다. 그 설명을 듣고 사용자가 제거를 재확인했다.
    # ⚠ **빌더는 계속 잰다.** tech_backtest 에서 지우지 않는 이유가 둘이다 —
    #   ① MCAPFLOOR 사전등록 결과(편향 반토막·PIT 불변)가 재현 불가가 되면 안 된다.
    #   ② 이 랩의 규약이 "끄는 것과 안 재는 것은 다르다"이다.
    #   되살리려면 이 집합을 비우면 된다.
    # 🚨 2026-09-21 사용자 결정(«다 보이게 해줘») — 이 넷도 되살린다. 주석이 위에 적어 둔
    #   대로 «되살리려면 이 집합을 비우면 된다». 애초에 성적이 나빠서 내려간 것이 아니라
    #   생존편향이 절반 빠져 CAGR 이 낮았던 것이고, 그 점에서 오히려 진짜에 가깝다.
    #   되돌리려면 아래 집합에 네 sid 를 다시 넣으면 된다.
    MCF_HIDE = set()
    _mcf = []
    for r in (t.get("strategies") or []):
        if r.get("sid") in MCF_HIDE:
            _mcf.append(r["name"])
            continue
        rows.append(rec(
            sid="t-" + r["sid"], name=r["name"], role=r.get("role") or "미분류",
            # 개명 전 이름의 슬러그 — explorer 가 #s-<옛 슬러그> 딥링크를 이 카드로 연다.
            #   있는 규칙만 싣는다(tech_backtest.xsec 의 aka).
            **({"aka": r["aka"]} if r.get("aka") else {}),
            grade=GRADE.get(r.get("verdict"), r.get("verdict") or "판정 불가"),
            src="종목 전략", rule=r.get("rule"), why=r.get("why"),
            # 원 논문 — 없으면 **비운다.** 지어 채우면 독자가 원문을 못 찾고 그 사실조차
            # 모른다(strategy_refs.json 의 policy 가 그 규약이다).
            papers=REF_PAPERS.get(r["sid"]) or None,
            # 대조군 이름은 파일 머리에 하나로 있다. 레코드로 안 옮기면 화면이 '무엇과
            # 겨뤘나'를 못 적는다.
            # 🚨 «종목 전략은 전부 같은 대조군» 은 2026-08-23 부터 틀렸다 — 숏·시장중립은 현금을
            #   쓴다. 그 규칙만 rec() 이 이름을 갈아 준다(bench_cash · 위 rec 주석 참조).
            bench_label=t.get("bench_label"),
            bench_cash=(_TB.CASH_BENCH_LABEL if _TB.bench_is_cash(r["sid"]) else None),
            # ⚠ 구간은 **전략별**로 다르다. 펀더멘털이 늦게 채워지는 규칙은 한동안 후보가 없어
            #   실제 시작이 늦다(고ROE 2021-01, 장부가대비저평가 2020-03). 문서 전체 start 를
            #   쓰면 화면이 "2017-08 부터 쟀다"고 잘못 말하고, 같은 표에 놓인 다른 전략과
            #   같은 구간인 것처럼 보인다.
            # 🚨 «end» 는 **지표를 잰 마지막 날**이다(2026-08-23 이후 곡선은 더 간다).
            #   perf_end(규칙별) → perf_as_of(문서) → as_of(옛 판) 순으로 찾는다.
            #   여기에 as_of 를 먼저 쓰면 «10년 성과» 라 적고 안 잰 3주를 포함해 말한다.
            start=r.get("start") or t.get("start"),
            end=(r.get("perf_end") or t.get("perf_as_of") or t.get("as_of")),
            px_end=(r.get("px_end") or t.get("as_of")),
            # 무위험 규약 — tech_backtest 는 rf 를 **패널 시작부터** 평균 낸다(전략별 구간이
            # 아니라). 지수 눈금도 같은 규약으로 재야 대조군 열과 어긋나지 않는다.
            # ⚠ t["start"] 가 아니라 t["rf_from"] 이다(2026-08-13). tech_backtest 는 rf 를
            #   **패널 시작**(2009-01)부터 자르는데 start 는 **전략 시작**(2016-08)이다.
            #   둘을 혼동해 7년치 이자를 더 빼고 있었고, 그만큼 지수 샤프가 갈렸다.
            rf_from=(t.get("rf_from") or (t.get("start") or "")[:7] or "*"),
            metrics=r.get("metrics") or {}, bench=dict(r.get("bench") or {},
                                                       label=t.get("bench_label")),
            d_sharpe=r.get("d_sharpe"), t=r.get("t"), turnover=r.get("turnover"),
            # 🚨 실효 표본 — 회전율과 **다른 물음**이다. 회전율은 «얼마나 자주 거래하나»,
            #   이것은 «몇 번을 걸었나» 다. C14 달러 캐리가 드러낸 함정이라 화면에 같이 낸다
            #   (PREREG-2026-09-02-DOLLARCARRY-RESULT §3 · tech_backtest.regime_episodes).
            episodes=r.get("episodes"),
            # 리밸런스 주기(PREREG-2026-08-13-REBAL). 종전엔 전 규칙이 월말이라 설명문에
            # 글자로 박아 두면 됐는데, 주기가 갈린 뒤로는 화면이 자료에서 읽어야 한다.
            reb=r.get("reb"), reb_label=r.get("reb_label"),
            holdings=r.get("holdings"), nav=r.get("nav"), bnav=r.get("bnav"), dates=r.get("dates"),
            arch=r.get("arch"),
            # 채점 후보 수 — '상위 10종'이 몇 종 중에서 골라진 것인가. 이것도 재 놓고 화면에
            # 안 내면 모은 적 없는 것과 같다(바로 아래 pit 이 그랬던 것과 같은 유형이라
            # 붙여 둔다). narrow 는 '그 규칙 자신의 평소 후보 수 절반에도 못 미친 달'이다.
            pool=r.get("pool"), n_thin=r.get("n_thin"),
            # 실제로 담은 종목 수(2026-08-11). pool 이 '몇 종 중에서'라면 이쪽은 '몇 종을'이다.
            # 랩 규칙이 전부 10종이던 동안은 볼 것이 없었는데, 원 전략 크기 6종이 들어오면서
            # 화면이 '155종 중 155종' 과 '52종 중 30종'을 구별해야 한다. short 가 그 눈금이다.
            bask=r.get("bask"),
            # 시점정확(PIT) 실측 — build/pit_backtest.py 가 같은 창에서 소급 레그와 함께 잰 것.
            # ⚠ 전에는 이 값이 판정 강등에만 쓰이고 **화면에는 숫자가 안 나갔다**. 편향을 재
            #   놓고 안 보여주면 독자는 소급 수치만 보게 된다 — 목록에 실어 카드가 적게 한다.
            pit=r.get("pit"),
            # 🚨 2026-08-13 — **왜 시점정확을 못 쟀는지**도 같이 싣는다(사용자 지적:
            #   "전략별로 양식도 좀 다른거같고"). 종전에는 pit 이 없으면 카드가 이름표 없는
            #   줄 하나만 그렸고, 사유는 pit_strategies.json 의 excluded 에만 있었다 —
            #   재 놓고 안 실으면 잰 적 없는 것과 같다.
            #   ⚠ 하필 랩 샤프 1위(비유동성 Amihud 1.658)가 그 6종 중 하나다. 그 카드가
            #     지금 "왜 검증이 없는지"를 한 글자도 안 적는다.
            #   ⚠ 사유 문장에 박힌 t 수치는 **떼어 낸다.** excluded 에 "소급 t 6.84" 라
            #     적혀 있는데 현재 인덱스 값은 다르다 — 두 수가 갈리면 화면이 낡은 수를 말한다.
            #   ⚠ kind 를 같이 넘긴다 — 타이밍 규칙 22종은 excluded 에 없어서
            #     사유가 빈칸으로 나갔다(원천의 na_timing 이 그 자리다).
            pit_na=_pit_na(r.get("sid"), r.get("kind")),
            # 가장 닮은 규칙 대비 증분 알파 — '이걸 이미 들고 있으면 이게 더 주는 게 있나'.
            # 단독 t 만 보면 같은 베팅을 여러 번 센다(에코 모멘텀 단독 3.80 → 증분 0.85).
            # ⚠ 2026-08-29 — 여기 `nsel=r.get("nsel")` 이 있었다. 바스켓 크기 전수 시험의
            #   선택 기록(«셋 중 샤프가 가장 높은 N 을 골랐다» + 부풀림)을 화면에 넘겨
            #   그 고지로 데이터마이닝이 아니게 만드는 장치였다. 시험 자체가 폐기돼
            #   (PREREG-2026-08-29-ASWRITTEN.md §0) 원천에 이 칸이 더는 안 실린다.
            #   🚨 고지를 걷은 것이 아니라 **고지할 선택이 없어진 것**이다.
            incr=r.get("incr"),
            # 이웃 5개 동시 통제 증분 알파. incr(이웃 1개)만 보면 붐비는 축의 규칙이
            # 실제보다 독립적으로 보인다 — 실측 2026-08-04: incr t≥2 를 넘던 11종 중
            # 이웃 5개에서도 넘는 것은 7종이다. 화면이 둘을 나란히 낼 수 있게 같이 보낸다.
            incr5=r.get("incr5"),
            # 비용 뒤 성적 — metrics·t 는 전부 무비용(gross)이다. 회전율을 싣기만 하고
            # 안 태우면 연 0.2회전 규칙과 연 83회전 규칙이 같은 t 로 겨룬다. 편도 10bp 를
            # 태운 값이 net, 5·10·20bp 전부가 net.sens 다. 화면이 둘을 나란히 낼 수 있게 보낸다.
            # ⚠ 자산배분·ML 원천에는 아직 이 값이 없다 — 있는 것만 실린다(없으면 필드가 빠진다).
            net=r.get("net"),
            # 자산 랩·ML 랩과 같은 이름의 비용 필드 — explorer 의 '비용 후' 줄이 이것을 읽는다.
            # ⚠ cost_bp 는 **왕복**이다(종목 랩 편도 10bp = 왕복 20bp, 자산 랩은 왕복 5bp).
            #   대상이 개별주 10종이냐 ETF 냐가 달라서 그렇다 — 같은 열에서 크기를 겨루면 안 된다.
            metrics_net=r.get("metrics_net"), bench_net=r.get("bench_net"),
            cost_bp=r.get("cost_bp"), cost_drag=r.get("cost_drag"),
            cost_kill=r.get("cost_kill"), cost_sensitive=r.get("cost_sensitive"),
            # 🚨 t_crit 을 안 넘긴다(2026-08-16 "관문, 문턱 다 없애"). 화면이 '비용 뒤에
            #   임계 아래로 내려가는가' 를 말하던 자리인데, 임계가 없으므로 그 말도 없앤다.
            #   ⚠ 비용 민감도 수치(net.sens) 자체는 그대로 싣는다 — 그건 선이 아니라 측정이다.
            # 🚨 자기가 실제로 매매하는 것 대비 성적. 타이밍 규칙은 랩 동일가중 유니버스를
            #   사는데 판정 대조군은 S&P 500(PR)이라 두 자산이 다르다 — 노출 1.0 고정의
            #   '아무것도 안 하는 규칙'조차 그 대조군에는 t 4.90 이 나온다. 이 열이 없으면
            #   독자는 그 몫을 타이밍 실력으로 읽는다.
            vs_traded=r.get("vs_traded"),
        ))

    if _hidden_bond:
        print("  대조군에 채권 ETF 가 섞인 %d종을 목록에서 제외:" % len(_hidden_bond))
        for _n, _b in _hidden_bond:
            print("    · %-34s %s" % (_n[:34], ", ".join(_b)))

    # ── ③ 자산배분 · 머신러닝 · 복제 ──
    # 대조군에 채권 ETF 가 섞인 전략은 목록에서 뺀다(사용자 결정 2026-07-28).
    # ⚠ 라벨로 판정하면 안 된다 — 5자산 이상은 "N자산 동일가중"으로 접혀 티커가 안 보이고,
    #   "동적 배분(4자산)" 뒤에도 TLT 가 숨어 있다. asset_backtest 가 싣는 bench_tickers 로 본다.
    #   (라벨만 봤다면 15종 중 7종을 놓쳤다.)
    BOND_ETF = {"TLT", "IEF", "SHY", "AGG", "BND", "LQD", "HYG", "TIP", "EMB"}
    a = load("asset_strategies.json") or {}
    for r in (a.get("strategies") or []):
        _bt = set(r.get("bench_tickers") or [])
        _hit = _bt & BOND_ETF
        if _hit:
            _hidden.append((r["name"], -1.0))
            _hidden_bond.append((r["name"], sorted(_hit)))
            _hidden_sids.add("a-" + r["sid"])
            continue
        rows.append(rec(
            sid="a-" + r["sid"], name=r["name"], role=r.get("role") or "배분기",
            grade=GRADE.get(r.get("verdict"), r.get("verdict") or "판정 불가"),
            src="자산배분", rule=r.get("rule"), why=r.get("why"), note=r.get("note"),
            # 🚨 2026-08-19 — 자산배분 자리에는 pit_na 를 안 넘기고 있었다(종목 전략 자리에만
            #   있었다). 그래서 화면이 사유를 못 읽고 «자산배분이라 종목 축이 없다» 는
            #   일반론을 지어냈고, 13F 복제처럼 개별 종목을 사는 규칙에는 그게 거짓이었다.
            pit_na=_pit_na(r.get("sid"), r.get("kind")),
            papers=REF_PAPERS.get(r.get("sid")) or None,
            # 🚨 원천이 쓴 무위험 창을 그대로 넘긴다(2026-08-13). 안 넘기면 "*"(파일 전체
            #   1981-09~ · 연 3.7%)로 재서, 같은 카드의 대조군 열과 지수 열이 어긋난다.
            #   ⚠ window() 독스트링이 "자산배분은 rf 파일 전체"라 적고 있었는데 **그게 낡았다** —
            #     asset_backtest 는 2026-08-04 에 이미 패널 구간으로 자르게 고쳐졌다.
            # ⚠ **레코드 자신의 값이 파일 머리보다 우선한다.** 자산 랩 파일에는 다른 빌더가
            #   만든 레코드가 섞여 들어온다(guru_clone 의 13F 컨빅션 — 패널이 2009-01 이라
            #   자산 랩 2006-01 과 다르다). 파일 머리만 보면 그 한 줄이 어긋난다.
            rf_from=(r.get("rf_from") or a.get("rf_from") or "*"),
            pr_hint="D",   # asset_backtest/ml_backtest 는 일간 ann_stats 다

            bench_label=r.get("bench_label"),
            start=r.get("start"), end=r.get("end"),
            # 곡선이 닿는 마지막 날 — 구간수익의 지수 대조가 이 끝을 쓴다(rec 머리말).
            px_end=r.get("px_end"),
            metrics=r.get("metrics") or {}, bench=r.get("bench") or {},
            d_sharpe=r.get("d_sharpe"), t=r.get("t"), turnover=r.get("turnover"),
            bench_unstable=r.get("bench_unstable"), beta=r.get("beta"),
            holdings=r.get("holdings"), nav=r.get("nav"), bnav=r.get("bnav"), dates=r.get("dates"),
            arch=r.get("arch"),
            # 위험 축 — 수익 축(grade)과 다른 질문에 답한다. 같이 실어야 '덜 벌었지만
            # 덜 깨졌다'가 화면에서 읽힌다. 자산 전략에만 있다(다른 원천은 없음).
            risk_verdict=r.get("risk_verdict"), risk=r.get("risk"),
            # 판정 축 넷(2026-08-12) — CAPM 알파·포착률·꾸준함·침체 국면.
            # 🚨 안 넘기면 재 놓고 안 실은 것이 된다. 수익 축 t 하나로 '구별 불가'였던 규칙의
            #   실제 성격이 여기에만 남아 있다(BAA 균형형: 수익 t 0.06 · 알파 t 3.16).
            axes=r.get("axes"),
            # 보조 대조군(2026-08-12) — 판정에는 안 쓴다. 주대조군 하나로는 잣대가 한쪽으로
            # 기우는 것을 읽는 사람이 알 수 없다(실측: 같은 규칙이 SPY 대비 t −2.10,
            # 60/40 대비 t +1.02 — 정반대 인상이다).
            # ⚠ 이름을 bench2 로 두지 않는다. 배포 카드의 bt.bench2 는 **곡선 배열**이라
            #   같은 이름이 두 모양을 갖게 된다.
            bench_alt=r.get("bench2"),
            # 🚨 2026-08-13 — 증분 알파를 여기서 **안 넘기고 있었다.** 자산 랩 71종 전부가
            #   incr·incr5 를 재는데(asset_backtest.attach_incr) 인덱스로 0종이 갔다.
            #   재 놓고 안 실으면 잰 적 없는 것과 같다 — 종목 랩은 같은 값을 714·718 에서
            #   넘긴다. 한 화면에서 어떤 카드는 '이웃 대비 증분'이 있고 어떤 카드는 없었다.
            #   ⚠ 이웃은 같은 랩 안에서만 고른다(attach_incr 규약) — 자산 규칙의 이웃은
            #     자산 규칙이다. 종목 랩 값과 나란히 놓고 크기를 비교하면 안 된다.
            incr=r.get("incr"), incr5=r.get("incr5"),
            # 비용 후 — 회전이 큰 규칙은 무비용 숫자만 보면 안 된다. gross 를 대체하지 않고 함께 싣는다.
            metrics_net=r.get("metrics_net"), bench_net=r.get("bench_net"),
            cost_bp=r.get("cost_bp"), cost_drag=r.get("cost_drag"),
            cost_kill=r.get("cost_kill"), cost_sensitive=r.get("cost_sensitive"),
        ))

    # ── ③-b 페어 트레이딩 ── build/pairs_backtest.py · PREREG-2026-08-12-PAIRS.md
    # 🚨 **대조군이 다른 넷과 다르다.** 앞의 소스는 전부 시장(또는 동일가중 유니버스)과
    #   겨루는데, 페어는 달러중립 롱숏이라 대조군이 **현금**이고 Δ샤프의 분모가 0 이다.
    #   그래서 성격은 수익엔진으로 두되(초과수익이 목적이므로 맞다) `bench_unstable` 로
    #   비교 가능성을 끈다 — 위 comparability() 의 첫 갈래가 정확히 이 경우를 위한 것이다.
    #   ⚠ 새 성격 어휘를 만들지 않았다. strategy_kinds.json 에 '시장중립'을 더하면
    #     strategy_report·strategy_book_pdf·validate_site 의 성격 목록까지 같이 움직여야
    #     하는데, 얻는 것은 라벨 하나이고 잃는 것은 네 파일의 동기화다. 화면이
    #     "같은 눈금이 아니다"를 말할 수 있으면 그것으로 충분하다.
    pz = load("pairs_strategies.json") or {}
    for r in (pz.get("strategies") or []):
        rows.append(rec(
            sid=r["sid"], name=r["name"], role=r.get("role") or "수익엔진",
            grade=GRADE.get(r.get("verdict"), r.get("verdict") or "판정 불가"),
            src="페어 트레이딩", rule=r.get("rule"), why=r.get("why"), note=r.get("note"),
            pr_hint="D",                      # 일간 계열이다(pairs_backtest 의 ann 통계와 같은 주기)
            bench_label=r.get("bench_label") or pz.get("bench_label"),
            bench_unstable=True,
            start=r.get("start"), end=r.get("end"),
            # 곡선이 닿는 마지막 날 — 구간수익의 지수 대조가 이 끝을 쓴다(rec 머리말).
            px_end=r.get("px_end"),
            metrics=r.get("metrics") or {}, bench=r.get("bench") or {},
            d_sharpe=r.get("d_sharpe"), t=r.get("t"), beta=r.get("beta"),
            # 지금의 페어북 — 보유 단위가 쌍이라 holds 가 '페어'로 잡힌다(holds_kind 참조).
            # ⚠ 이걸 안 넘기면 목록에 전략만 있고 **무엇을 사는지가 없다.**
            holdings=r.get("holdings"),
            nav=r.get("nav"), bnav=r.get("bnav"), dates=r.get("dates"),
        ))

    # ── ④ 기각 재검 ── 배포하지 않는 것이므로 등급은 '미채택'으로 못 박는다.
    # 성격은 규칙이 하는 일로 정한다(재검 산출물에는 role이 없다).
    RECHK_ROLE = {
        # vol-targeting-ndx 는 2026-07-30 에 삭제됐다(archive_index·archive_backtests 양쪽에서).
        "low-beta-weight-tilt": "위험방어",
        "bond-trend-gate": "타이밍오버레이", "cross-asset-rp-extended": "배분기",
        "tail-risk-hedge": "위험방어",
    }
    ab = load("archive_backtests.json") or {}
    ai = {x["sid"]: x for x in ((load("archive_index.json") or {}).get("items") or [])}
    for sid, b in (ab.get("strategies") or {}).items():
        x = ai.get(sid) or {}
        m = (b.get("metrics") or {}).get("s") or {}
        bm = (b.get("metrics") or {}).get("b") or {}
        rows.append(rec(
            sid="r-" + sid, name=x.get("n") or sid, role=RECHK_ROLE.get(sid, "미분류"),
            grade="미채택", src="기각 재검", cat=x.get("c"),
            pr_hint="M",   # 배포 원장과 같은 파일·같은 함수에서 온다

            bench_label=b.get("bench_label") or ((b.get("metrics") or {}).get("b") or {}).get("label"),
            rule="기각한 전략을 단독으로 다시 검정한 결과다. 원 기각 사유가 "
                 "'배포 포트폴리오에 얹으면 개선이 없다'는 상대 판정이었기 때문이다.",
            why=x.get("r"),
            start=b.get("start"), end=b.get("end"),
            # 곡선이 닿는 마지막 날 — 구간수익의 지수 대조가 이 끝을 쓴다(rec 머리말).
            px_end=b.get("px_end"),
            metrics={"cagr": m.get("cagr"), "sharpe": m.get("sharpe"),
                     "vol": m.get("vol"), "mdd": m.get("mdd")},
            bench={"label": b.get("bench_label") or (bm.get("label")), "cagr": bm.get("cagr"),
                   "sharpe": bm.get("sharpe"), "vol": bm.get("vol"), "mdd": bm.get("mdd")},
            d_sharpe=(round(m["sharpe"] - bm["sharpe"], 3)
                      if m.get("sharpe") is not None and bm.get("sharpe") is not None else None),
            nav=b.get("nav"), bnav=b.get("bench"), dates=b.get("dates"),
        ))

    # ── ⑤ 거장 겹침 복제 ──────────────────────────────────────────────────
    # 13F 명단 중 K곳 이상이 들고 있는 종목을 동일가중으로 담는 규칙(build/guru_overlap_backtest.py).
    # 변형 10종을 **전부** 싣는다. 좋은 것만 올리면 목록이 다중검정 분모를 숨기게 된다 —
    # 종목 전략 블록에 적어 둔 것과 같은 이유다("무엇을 재고 무엇을 버렸나"가 사라진다).
    # (2026-09-23 압축 — 화면에는 셋만 남긴다. 아래 GURU_COMPRESS. 싣고 재는 것은 그대로다.)
    #
    # 🚨 대조군 — 처음에는 **같은 풀 동일가중**이었다(SPY 를 넘는 것은 동일가중 사이즈 틸트로도
    #   설명되므로 더 어려운 쪽). 2026-08-16 에 S&P 500·나스닥 100 으로 바뀌면서 그 풀이 없어졌다.
    #   그런데 why 문구는 «같은 풀 대비»·«SPY 총수익 대비» 를 그대로 말하고 있었고, 없는 spy 칸을
    #   읽어 카드에 «None%/yr» 가 찍혔다(2026-09-23 발견). 문구를 지금 잣대에 맞추고,
    #   그것이 **쉬운 쪽**이라는 것을 카드에 적는다.
    def _ov_why(grade, ds, alpha, tt, start, end):
        """거장겹침 카드의 why. 원래 창과 재진술 창(아래 «창 재진술») 이 같은 문장을 쓴다."""
        _rt = (_OVR.get("note") or "") if _OVR.get("retro") else ""
        return ("<b>%s%s.</b> %sS&P 500(PR) 매수후보유 대비 Δ샤프 %s · CAPM 알파 %s%%/yr (t %s) · %s~%s. "
                "⚠ 쉬운 잣대다 — 오늘 518종 안의 대형주를 동일가중으로 담는 규칙이라 지수를 넘는 몫에 "
                "사이즈 틸트와 생존 편향이 같이 들어 있다(같은 풀 동일가중 대조군은 2026-08-16 대조군 "
                "교체 때 빠졌다)." % (grade, (" · " + _OVR["retro"]) if _rt else "",
                                    (_rt + " ") if _rt else "", ds, alpha, tt, start, end))

    def _ov_grade(ds, tt):
        """Δ샤프와 t 로 등급을 매긴다. 눈으로 고르지 않으려고 규칙으로 박아 둔다."""
        if ds is None:
            return "판정 불가"
        if ds <= -0.10:
            return "열위"
        if tt is not None and abs(tt) >= 1.96:
            return "통과 후보" if tt > 0 else "역방향 유의"
        return "구별 불가"

    ovd = load("guru_overlap.json") or {}
    # 🚨 2026-09-27 — 명단 변경(사용자 결정 «c» · 설계 D1 의 적용 방식 · GURUFUND 등록 §5-1).
    #   원본이 roster 표지(guru_overlap.json 의 roster.retro)를 실어 보내면 겹침 카드는 **새 명단 카드로 «측정만» 에서
    #   시작한다** — 옛 명단(퀀트·분산 3곳만 뺌) 때 매긴 등급(통과 후보 · 구별 불가 · 열위)을 물려받지 않는다.
    #   곡선이 옛 분기까지 새 명단으로 거슬러 센 것이라(«명단 변경 뒤 소급»), Δ샤프·t 로 배지를 달면 명단을 정한
    #   뒤의 소급 성적에 등급을 주는 것이 된다. 수치(Δ샤프 · 알파 · t)는 그대로 싣는다 — 막는 것은 등급뿐이다.
    #   ⚠ sid 는 그대로 둔다(g-overlap-k2 …). sid 는 규칙(문턱 K · 담는 법)의 이름이지 명단의 이름이 아니고,
    #     새 sid 를 만들면 숨김·압축·재진술·검증의 sid 목록이 전부 같이 바뀌어야 하며 옛 sid 는 가리킬 원본이 없다.
    #     옛 카드 수치는 git 기록과 동결 기록(_guru_cmp.json)에 있다 — 여기서 덮지도 옮기지도 않는다.
    #   ⚠ 표지가 없으면(옛 원본) 종전 규칙(_ov_grade)을 그대로 쓴다.
    _OVR = ovd.get("roster") or {}

    def _ov_grade_d1(ds, tt):
        return "측정만" if _OVR.get("retro") else _ov_grade(ds, tt)

    _ovn = 0
    for v in ((ovd.get("variants") or []) + (ovd.get("tops") or [])):
        # 🚨 2026-08-16 — 대조군을 S&P 500·나스닥 100 으로 바꾸면서 `pool`(풀 동일가중)이
        #   없어졌다. 그런데 이 루프가 pool 을 읽고 있어 **겹침 판이 하나도 안 만들어졌고**,
        #   그러자 아래 제외 검사가 sid 를 못 찾아 strategy_index 가 종료코드 1 로 죽었다.
        #   (파일은 옛것이 남아 '왜 안 바뀌지' 로 보였다 — 관문의 합계 검사가 그것을 잡았다.)
        # ⚠ 판정 잣대는 **S&P 500** 으로 둔다. 이 랩의 다른 표와 같은 대조군이라야 세로로
        #   비교가 된다(나스닥 100 은 산출물에 같이 실려 화면이 나란히 보여 준다).
        m, pl = v.get("metrics") or {}, v.get("spx") or {}
        bm = pl.get("metrics") or {}
        if not m or not bm:
            continue                     # 표본 부족으로 성과가 없는 변형은 싣지 않는다
        ds = (round(m["sharpe"] - bm["sharpe"], 3)
              if m.get("sharpe") is not None and bm.get("sharpe") is not None else None)
        # 🚨 2026-09-27 — 종전에는 원본에 없는 n_managers 를 읽어 늘 «17곳» 이 찍혔다(명단은 46곳 · 셈에 넣는 곳은
        #   43곳이었다). 명단 변경 표지가 셈에 넣는 곳 수(roster.n_on)를 실어 보내므로 그것을 쓴다.
        _nm = _OVR.get("n_on") or ovd.get("n_managers") or 17
        if v.get("rank"):
            sid = "g-overlap-top%d-%s" % (ovd.get("topn") or 10, v["rank"])
            name = "거장 겹침 2곳 이상 · %s" % v.get("label")
            _rule = ("쉽게 말해 — 13F 명단 %d곳 중 2곳 이상이 같이 들고 있는 종목을 추린 뒤, "
                     "그중 %s만 남겨 같은 비중으로 담는다. 같은 회사의 다른 클래스는 하나만 "
                     "담고 밀려난 자리는 다음 순위가 채운다." % (_nm, v.get("label")))
        else:
            # 🚨 2026-08-16 — sid 에 **담는 법(mode)** 을 넣는다. 판이 K 넷에서 여덟으로
            #   늘면서(동일가중·겹침수 가중·신규 합의만) K 만으로는 sid 가 겹쳤다.
            #   겹치면 뒤엣것이 앞엣것을 덮어 판 하나가 조용히 사라진다.
            _mode = v.get("mode") or "eq"
            sid = "g-overlap-k%d" % v["k"] if _mode == "eq" else                   "g-overlap-k%d-%s" % (v["k"], _mode)
            name = "거장 겹침 %d곳 이상 (%s)" % (v["k"], v.get("mode_label") or "동일가중")
            _rule = ("쉽게 말해 — 13F 명단 %d곳 중 %d곳 이상이 같이 들고 있는 종목을 %s."
                     % (_nm, v["k"],
                        {"eq": "전부 같은 비중으로 담는다",
                         "conv": "담되 여러 곳이 겹칠수록 더 많이 담는다",
                         "new": "그 분기에 처음 넘긴 것만 담는다"}.get(_mode, "담는다")))
        rows.append(rec(
            sid=sid, name=name, role="수익엔진", grade=_ov_grade_d1(ds, pl.get("t")),
            src="거장 겹침", cat="13F 복제",
            pr_hint="M",   # 월 리밸 계열이다(대조군도 '같은 풀 동일가중(월 리밸)')

            rule=_rule + " 분기마다 다시 고르고, 공시일이 체결일보다 뒤인 운용사는 그 분기 "
                         "세지 않는다(그때는 아직 알 수 없던 정보다).",
            why=_ov_why(_ov_grade_d1(ds, pl.get("t")), ds, pl.get("alpha"), pl.get("t"),
                        v.get("start"), v.get("end")),
            # 🚨 2026-09-23 — «문턱 4개와 좁힌 판 2개 · 어느 보정으로도 통과 0건» 은 변형이 6개이고
            #   대조군이 같은 풀이던 때의 문장이었다. 지금 분모와 통과 수를 산출물에서 그대로 읽는다.
            note="같은 아이디어의 변형 %s개(겹침 문턱·담는 법 %d판 + 상위 10 좁힌 판 %d) 중 하나다. "
                 "전부를 원래 창의 S&P 500 알파 t 로 다중검정하면 통과가 Bonferroni %s · Holm %s · "
                 "BH(q=.10) %s판이다. 명단이 사후 선택이고 유니버스·CUSIP 매핑이 오늘 스냅샷이라 생존편향은 "
                 "위쪽으로 남는다. 거래비용 0."
                 % ((ovd.get("multiplicity") or {}).get("m", "?"),
                    len(ovd.get("variants") or []), len(ovd.get("tops") or []),
                    (ovd.get("multiplicity") or {}).get("bonferroni", "?"),
                    (ovd.get("multiplicity") or {}).get("holm", "?"),
                    (ovd.get("multiplicity") or {}).get("bh10", "?")),
            bench_label="같은 풀 동일가중(월 리밸)",
            start=v.get("start"), end=v.get("end"),
            # 곡선이 닿는 마지막 날 — 구간수익의 지수 대조가 이 끝을 쓴다(rec 머리말).
            px_end=v.get("px_end"),
            metrics=m, bench=dict(bm, label="같은 풀 동일가중(월 리밸)"),
            d_sharpe=ds, t=pl.get("t"), beta=pl.get("beta"),
            turnover=(v.get("turnover") or {}).get("mean"),
            holdings=({"kind": "xsec", "tickers": (v.get("latest") or {}).get("tickers")}
                      if (v.get("latest") or {}).get("tickers") else None),
        ))
        _ovn += 1
    if _ovn:
        print("  거장 겹침 %d종 추가(대조군 = S&P 500 PR · 2026-08-16 교체)" % _ovn)

    # ── 목록 제외(운용 결정) ────────────────────────────────────────────────
    # 사용자 결정(2026-07-27). 위험감축 5종·방어보험 3종 + 합병차익 1종을 목록에서 뺀다.
    #
    # ⚠ 위와 같은 원칙이다 — **화면 목록에서만 빼고 측정 기록은 그대로 둔다.**
    #   asset_strategies.json·archive_backtests.json·deploy_index.json 은 손대지 않는다.
    #   진 것을 원본에서 지우면 다중검정 N이 줄어 남은 것이 쉽게 통과한다(자기에게 유리한 보정).
    #
    # 🚨 2026-07-30: 위험감축 7종에 대해서만 이 원칙의 **예외**를 두었다(사용자 결정).
    #   목록 제외가 아니라 원본에서 지웠다 — 등록부(asset_backtest 의 s_voltgt·s_ddgate·
    #   s_volregime)와 수기 정본(deploy_index·strategy_detail·strategy_backtests·
    #   archive_index·archive_backtests)에서 전부 제거했다.
    #   그래서 여기 HIDE_SIDS 에 있던 dynamic-vol-target·duration-scaling·
    #   bond-regime-overlay-agg 세 줄도 같이 없앴다(가리킬 대상이 없어 가드가 '제외가 풀렸다'로 죈다).
    #   ⚠ 지우기 전에 위 우려를 실제로 재 봤다 — **문턱은 거의 안 움직인다.**
    #     자산배분 n 57 → 54 · t_crit 3.33 → 3.31 이고, 그 사이(3.31~3.33)에 들어와 판정이
    #     뒤집히는 전략은 **0종**이다(남는 것 중 최고 |t| 는 머신러닝 횡단면 3.02).
    #     종목전략 t_crit 3.33 은 애초에 이 7종을 안 세므로 **불변**이다.
    #   ⚠ archive_backtests 의 n_tests_total(20)은 줄이지 않았다 — 그 값은 '게시 건수'가 아니라
    #     '재검을 몇 번 돌렸나'이고, 지운 것을 빼면 보정 분모가 관대해진다(validate 게이트의 취지).
    #   ⚠ rotation_pool 의 랩 판정 배지 1건('변동성 타게팅' → 변동성 타깃팅 NDX '기각')은 남겼다.
    #     그 판정은 실제로 내려졌던 것이고 배지는 자립 문안이라, 지우면 기록을 과하게 정리하는 쪽이다.
    #   되살리려면 커밋 ff9be49f 다음 커밋의 역패치를 적용하면 된다(git 에 전문이 남아 있다).
    #
    # ⚠⚠ 이 제외는 **성과 판정이 아니다.** 이 전략들의 headline 은 최대낙폭이고, 그 축에서는
    #    낮을수록 좋다 — 빠지는 8종 중 −11.19%·−12.33%·−15.30% 는 전 목록에서 가장 좋은 낙폭이다.
    #    자기 목적(모전략 낙폭 감축) 기준으로는 대체로 성공한 축에 든다:
    #      채권 레짐 오버레이 Sharpe 0.977→0.994 · 듀레이션 스케일링 0.177→0.213 ·
    #      동적 변동성 타깃팅 낙폭 −18.53%→−15.30%(Sharpe −0.021)
    #    벤치 대비 명확히 열위인 것은 3종뿐이다(목표변동성 8% 0.435→0.224 ·
    #    테일 헤지 SPY+VIXY 0.629→0.581 · 테일 헤지 Long-Vol 0.659→0.422).
    #    그럼에도 목록에서 빼는 것은 "이 랩에서 이 계열을 다루지 않는다"는 운용 결정이지
    #    "성과가 나쁘다"는 측정 결과가 아니다. 되살리려면 이 집합에서 sid 를 빼면 된다.
    HIDE_SIDS = {
        # 🚨 2026-09-07 — **전방 검정 중**(PREREG-2026-09-07-CGATEMOM · 커밋 239c1974).
        #   기각이 아니다. A15 의 병행판인데 그 등록이 계산 전에 「좋은 쪽을 고르지 않는다」고
        #   못박아 판정을 안 바꿨고, 이 등록은 **그 결과를 보고 쓴 것**이라 소급 t 2.10 을
        #   근거로 쓸 수 없다(같은 창에서 다시 돌리면 같은 수가 나온다 — 검정이 아니다).
        #   그래서 얼린 경계 2026-09-04 뒤 구간만으로 잰다. 전방 24개월 전에는 판정이 없다.
        #   ⚠ 그동안 «재면서 화면에서만 뺀다» — 그것이 HIDE_SIDS 의 뜻이다(RETIRED 와 다르다).
        #   ⚠ 원장 항목에 readmitted 를 적어 두었다. 안 적으면 verdict_wire 가 막는다.
        "t-x-cgate-mom",
        # 🚨 2026-09-02 — PREREG-2026-09-03-DURSTYLE4 의 러셀판. 등록의 F2(인상 구간 정의
        #   셋 중 둘 이상에서 t ≥ 1.5)에서 0/3 으로 기각됐다(t 1.40 · 0.63 · 1.01).
        #   같은 신호·같은 문턱인데 ETF 계보만 바꾸니 t 가 갈렸다 — 그 사실 자체가 결과라
        #   기록은 tested_not_published 와 -RESULT.md 에 남긴다.
        "a-dur-style-r",
        # 🚨 2026-09-11 — **사용자 결정**: 「CRSP 대형 이거는 일단 빼자. S&P500,
        #   NASDAQ100 전략에 안맞아」. 기각이 아니다 — 성적은 형제 중 가장 좋다
        #   (샤프 0.890 vs 짝인 a-dur-style 0.851 · 러셀판 0.836).
        #   **유니버스가 랩의 축과 안 맞아서 내린다.** 이 랩의 종목 규칙은 전부
        #   S&P 500 ∪ NASDAQ 100 시점정합 멤버 위에서 돌고, 자산 규칙도 그 축을
        #   대표해야 한다. VTV·VUG 는 CRSP US Large Cap Value/Growth 계보라
        #   구성 종목·리밸 규칙이 S&P 스타일 지수와 다르다.
        #   ⚠ 이걸 빼면 dur-style 계보에서 **IVE·IVW(S&P 500 가치/성장) 한 판만 남는다** —
        #     러셀판(IWD·IWF)은 2026-09-02 에 이미 기각으로 내려가 있다. 의도한 결과다.
        #   ⚠ «재면서 화면에서만 뺀다» 다(RETIRED 아님). 엔진은 계속 돌리고 성적도 남는다 —
        #     같은 신호를 세 계보에 얹었을 때 t 가 갈린다는 기록이 DURSTYLE4 의 결과이므로
        #     그 대조가 사라지면 안 된다.
        "a-dur-style-v",
        # 🚨 2026-09-02 — PREREG-2026-09-03-RATE2 의 D8. 등록의 F2(대조군 대비 t ≥ 1.5)에서
        #   기각됐다: AGG 상시보유 대비 Δ샤프 +0.014 · t −0.01 로, 「듀레이션당 캐리가 가장
        #   큰 버킷을 고른 값」이 0 이었다. 게다가 변동성이 두 배(5.4% → 10.1%)이고
        #   MDD 가 −18% → −30% 다. 곡선 정상 구간(94개월)에서도 졌으므로 «역전 탓» 도 아니다.
        #   신호가 죽어서가 아니다 — 전환 13회로 F4 는 넘었다. 골라도 값이 없었다.
        #   사유와 수치는 build/tested_not_published.json 과 -RESULT.md 에 남긴다.
        "a-bond-rolldown",
        # 🚨 2026-09-03 — PREREG-2026-09-03-A1FIX 의 x-a1payout. 등록의 F2(PIT t ≥ 1.5)에서
        #   t **1.24** 로 기각됐고, 판정문이 「게시하지 않는다 … 종전 판의 판정은 철회한다」
        #   「기각. x-a1payout 은 게시 목록에서 빠진다」라고 **두 번** 못박았다(2026-09-02).
        #   ⚠ **그런데 이 줄이 없어서 09-03 까지 게시 48종에 그대로 서 있었다.** 같은 날 같이
        #     기각된 형제 둘(a-dur-style-r · a-bond-rolldown)은 정상 배선됐는데 이것만 빠졌다.
        #     판정문·원장·HIDE_SIDS 셋을 **사람이 손으로 맞춰야** 지켜지는 규약이라 그렇다.
        #     → 새 유형 「판정만 하고 안 배선」. 그물이 없으면 되풀이된다.
        #   기전: 분자(자사주매입+배당)와 분모(시가총액)의 시점이 어긋나 있었고, 맞추자
        #   우위가 사라졌다. 「나쁜 전략」이 아니라 «옛 우위가 시점 불일치였다» 는 결과다.
        #   사유와 수치는 build/tested_not_published.json 과 -RESULT.md 에 남긴다.
        # ⚠ x-a1payout 은 여기 넣지 않는다 — **엔진에서 은퇴**시켰다
        #   (tech_backtest.RETIRED). 은퇴한 규칙은 목록에 아예 안 오르므로 여기 적으면
        #   「제외 대상 sid 를 원본에서 못 찾았다」로 죽는다.
        #   HIDE_SIDS 는 «재면서 화면에서만 뺀다», RETIRED 는 «사전등록 기각» 이다.
        # 🚨 2026-08-29 — 지수 대비 **월별 초과 승률 50% 미만** 72종. 사용자 결정.
        #   🚨 **재적용본이다**(PREREG-2026-08-29-ASWRITTEN.md §4①). 바스켓 크기 전수 시험을
        #     폐기하면서 게시 수치가 통째로 바뀌었고, 그러면 이 컷도 다시 떠야 한다 —
        #     "내려간 것이 되살아나고 남은 것이 내려갈 수 있다" 고 등록에 미리 적었다.
        #     실제로 그랬다: 72종 → 71종. 그 뒤 회전 컷에서 한 종을 넘겨받아 **72종**이 됐다
        #     (t-x-max5low-n52-band — 적힌 회전 10.4배가 낡았고 실제는 9.25배로 문턱 아래였다.
        #      «회전이 많아서» 가 아니라 승률 47.5% 로 내려가는 것이 맞다).
        #       ↑ 되살아난 셋  t-x-agrow-n52 47.5→52.8 · t-x-sugp 48.6→52.8 ·
        #                     t-x-distshape 48.7→51.3
        #       ↓ 새로 내려온 둘  t-x-payout 47.5 · t-x-permen 48.7
        #     ⚠ t-x-agrow-n52 는 이번 등록이 **원문대로 고친** 규칙이다(연 1회 6월 리밸).
        #       규칙을 원문에 맞췄더니 컷 위로 올라온 것이지, 컷을 느슨하게 한 것이 아니다.
        #   ⚠ 아래 수치는 **기계가 다시 뜬 것**이다 — build/strategy_index.py --winrate-audit
        #     가 HIDE_SIDS 적용 전의 전 규칙을 덤프하고, 그것으로 이 목록을 다시 짰다.
        #     손으로 적은 수는 낡는다(이 저장소가 되풀이 밟는 결함이다).
        #   기준은 winrate.win — 그 달 전략이 S&P 지수를 PR_GAP 허들 넘어 이겼나의 비율이고,
        #   화면(index.html 승률 칸)이 찍는 바로 그 값이다.
        #   🚨 2026-08-19 에 «소급 샤프로 걸렀는데 화면은 시점정확을 찍는다» 로 34종을 잘못
        #     거른 적이 있다. 그래서 이번엔 **화면이 쓰는 칸**으로 걸렀다.
        #   ⚠ 이 잣대는 **지수를 벤치로 삼지 않는 규칙에 불리하다.** 자산배분·위험방어는
        #     주식 지수를 이기려고 만든 것이 아니라 변동성·낙폭을 줄이려는 것이라, 상승장이
        #     많은 표본에서 월별 승률이 구조적으로 50% 아래로 간다. 실제로 배분기 14종과
        #     위험방어 1종이 통째로 빠졌다 — a-infl-real(샤프 0.884·승률 39.2%) ·
        #     a-vix-ts(0.839·29.2%) 처럼 «자주 지지만 크게 이기는» 규칙이 여기 걸린다.
        #     사용자에게 그 사실을 알리고 (가)로 진행하기로 결정했다(2026-08-29).
        #   ⚠ 종목 규칙 1위 t-x-sp(시점정확 샤프 0.854·승률 47.5%)도 빠진다.
        #   정의·측정은 남는다 — 막는 것은 게시뿐이다.
        # 🚨 2026-09-01 — 새 규칙. 사전등록 PREREG-2026-09-01-SECREV.md 가 미리 못박은
        #   실패 조건 둘에 다 걸렸고(incr5 이웃 다섯이 전부 sec-* 열 · 증분 t 0.32 ·
        #   보조 대조군 대비 초과 0 근처), 승률도 45.4% 로 컷 아래다. 두 잣대가 같은
        #   방향을 가리킨다. 사유 전문은 build/tested_not_published.json.
        "a-sec-revdrift",          # 승률 45.4% · 샤프 0.680 · 수익엔진
        "a-ebp-gate",               # 승률 27.5% · 샤프 0.692 · 타이밍오버레이
        "a-unrate-trend",           # 승률 27.5% · 샤프 0.568 · 타이밍오버레이
        "a-ml-ridge",               # 승률 28.3% · 샤프 0.629 · 타이밍오버레이
        "a-abs-mom",                # 승률 29.2% · 샤프 0.751 · 타이밍오버레이
        "a-credit-gate",            # 승률 29.2% · 샤프 0.714 · 타이밍오버레이
        "a-golden-cross",           # 승률 29.2% · 샤프 0.625 · 타이밍오버레이
        "a-sma-grid",               # 승률 29.2% · 샤프 0.716 · 타이밍오버레이
        "a-timing-ensemble",        # 승률 29.2% · 샤프 0.738 · 타이밍오버레이
        "a-vix-level",              # 승률 29.2% · 샤프 0.612 · 타이밍오버레이
        "a-vix-ts",                 # 승률 29.2% · 샤프 0.839 · 타이밍오버레이
        "a-sma200-confirm",         # 승률 30.0% · 샤프 0.591 · 타이밍오버레이
        "a-sma200",                 # 승률 30.8% · 샤프 0.613 · 타이밍오버레이
        "a-rp-extended",            # 승률 31.7% · 샤프 0.542 · 배분기
        "a-rp12",                   # 승률 31.7% · 샤프 0.538 · 배분기
        "a-rp12-vw",                # 승률 31.7% · 샤프 0.534 · 배분기
        "a-tail-hedge",             # 승률 31.7% · 샤프 0.770 · 위험방어
        "a-curve-inv",              # 승률 32.5% · 샤프 0.653 · 타이밍오버레이
        "a-real-yield",             # 승률 32.5% · 샤프 0.649 · 타이밍오버레이
        "a-mf-satellite",           # 승률 32.9% · 샤프 0.826 · 배분기
        "a-st-minvar-lw",           # 승률 33.3% · 샤프 0.629 · 배분기
        "a-min-cvar",               # 승률 35.8% · 샤프 0.536 · 배분기
        "a-st-rp-trend",            # 승률 35.8% · 샤프 0.809 · 배분기
        "a-usd-us-intl",            # 승률 35.8% · 샤프 0.667 · 배분기
        "t-x-curvebank",            # 승률 36.2% · 샤프 0.507 · 수익엔진
        "a-rp-cadence",             # 승률 36.7% · 샤프 0.749 · 배분기
        "t-t-breadthc",             # 승률 36.7% · 샤프 0.542 · 타이밍오버레이
        "a-rel-mom3",               # 승률 38.3% · 샤프 0.674 · 타이밍오버레이
        "a-rp-horizon",             # 승률 38.3% · 샤프 0.543 · 타이밍오버레이
        "a-infl-real",              # 승률 39.2% · 샤프 0.884 · 타이밍오버레이
        "a-taa-daa-g6",             # 승률 39.2% · 샤프 0.733 · 수익엔진
        "a-a7-conover",             # 승률 40.8% · 샤프 0.584 · 배분기
        "a-sec-halloween",          # 승률 40.8% · 샤프 0.557 · 수익엔진
        "a-taa-vaa-g4",             # 승률 40.8% · 샤프 0.530 · 수익엔진
        "t-x-revdrift-q",           # 승률 41.2% · 샤프 0.517 · 수익엔진
        "a-fx-trend-gate",          # 승률 41.7% · 샤프 0.558 · 수익엔진
        "a-sec-term",               # 승률 41.7% · 샤프 0.575 · 수익엔진
        "a-taa-baa-b",              # 승률 41.7% · 샤프 0.781 · 수익엔진
        "t-t-semivol",              # 승률 42.5% · 샤프 0.578 · 타이밍오버레이
        "t-x-52wh",                 # 승률 42.9% · 샤프 0.545 · 수익엔진
        "t-x-epsacc",               # 승률 42.9% · 샤프 0.410 · 수익엔진
        "t-x-turn",                 # 승률 43.7% · 샤프 0.544 · 수익엔진
        "t-x-varratio",             # 승률 43.7% · 샤프 0.510 · 수익엔진
        "a-fx-factorsw",            # 승률 44.2% · 샤프 0.632 · 수익엔진
        "t-x-ivol",                 # 승률 44.5% · 샤프 0.536 · 수익엔진
        "t-x-dy",                   # 승률 44.9% · 샤프 0.483 · 수익엔진
        "a-a7b-gate-sector",        # 승률 45.0% · 샤프 0.536 · 배분기
        "a-sec-mom4",               # 승률 45.0% · 샤프 0.658 · 배분기
        "a-sec-vix",                # 승률 45.0% · 샤프 0.510 · 수익엔진
        "t-x-earnvol",              # 승률 45.4% · 샤프 0.446 · 수익엔진
        "a-sec-lowvol",             # 승률 45.8% · 샤프 0.643 · 수익엔진
        "t-x-btp",                  # 승률 45.8% · 샤프 0.548 · 수익엔진
        "t-x-lowvol-n100",          # 승률 46.2% · 샤프 0.678 · 수익엔진
        "t-x-btp-n155",             # 승률 46.6% · 샤프 0.614 · 수익엔진
        "a-st-hurst",               # 승률 46.7% · 샤프 0.553 · 수익엔진
        "t-t-mhvote",               # 승률 46.7% · 샤프 0.594 · 타이밍오버레이
        "a-sec-tsmom",              # 승률 47.5% · 샤프 0.698 · 수익엔진
        "t-x-max5low-n52-band",     # 승률 47.5% · 샤프 0.594 · 수익엔진  ← 2026-08-29 회전 컷에서 옮겨 왔다(적힌 10.4배가 낡았고 실제 9.25배)
        "t-x-payout",               # 승률 47.5% · 샤프 0.621 · 수익엔진
        "t-x-sp",                   # 승률 47.5% · 샤프 0.854 · 수익엔진
        "t-x-fxbeta",               # 승률 47.9% · 샤프 0.405 · 수익엔진
        "t-x-lowvol",               # 승률 47.9% · 샤프 0.618 · 수익엔진
        "a-a7-fidelity",            # 승률 48.3% · 샤프 0.646 · 배분기
        "a-sec-52wh",               # 승률 48.3% · 샤프 0.676 · 수익엔진
        "a-sec-sma200",             # 승률 48.3% · 샤프 0.584 · 수익엔진
        "a-taa-baa-a",              # 승률 48.3% · 샤프 0.683 · 수익엔진
        "t-x-coskew",               # 승률 48.7% · 샤프 0.622 · 수익엔진
        "t-x-kurt",                 # 승률 48.7% · 샤프 0.570 · 수익엔진
        "t-x-permen",               # 승률 48.7% · 샤프 0.751 · 수익엔진
        "a-a2-factor-rot",          # 승률 49.2% · 샤프 0.568 · 배분기
        "a-fx-factorsw-mom",        # 승률 49.2% · 샤프 0.671 · 수익엔진
        "t-t-voltgt",               # 승률 49.2% · 샤프 0.646 · 타이밍오버레이
        "t-x-ecm-band",             # 승률 49.6% · 샤프 0.514 · 수익엔진
        # 🚨 2026-09-14 — 승률 컷 재적용(사용자 결정 2026-08-29 «50% 미만은 내린다» · 사용자 «진행»).
        #   validate_site 가 매 실행 «승률 컷이 표류했다» 로 알린 넷이다. 엔진·자료 갱신으로 수가
        #   움직였는데 목록이 안 움직였다. 넷 다 증분 t 0.4 이하(두 종은 음수)라 게시 집합이 잃는 것이 거의 없다.
        #   ⚠ t-t-ddgate 는 09-10 점검에서 50.0% 경계선이었다 — 50% 근처 규칙은 갱신마다 드나들 수 있다.
        #     완충 구간(내린 뒤 52% 넘으면 되올리는 규칙)은 **넣지 않았다** — 새 규칙이라 사용자 결정이 필요하다.
        "t-x-52wh-n155",            # 승률 46.2% · 샤프 0.719 · 증분 t −1.19
        "t-t-chan",                 # 승률 48.3% · 샤프 0.665 · 증분 t +0.37
        "t-t-ddgate",               # 승률 49.2% · 샤프 0.540 · 증분 t +0.25
        "t-x-cdisc",                # 승률 49.5% · 샤프 0.721 · 증분 t −0.68
        # 🚨 2026-08-29 — 바스켓 크기 선택을 걷자 **새로 넷이 샤프 0.5 아래로 내려왔다**
        #   (사용자 결정 «샤프 0.5 미만은 남기면 안 돼», 08-19 · 08-23).
        #     t-x-rgrow    N30 판 0.511 → 상위 10 판 0.115
        #     t-x-entropy  N20 판 0.573 → 0.350
        #     t-x-realsw   N30 판 0.529 → 0.252
        #     t-x-sugp     N30 판 0.505 → 0.466   ← 문턱을 0.005 차이로 넘고 있던 것이다
        #   🚨 **성적이 나빠진 것이 아니라 재던 자가 바뀌었다.** 종전 수치는 N∈{10,20,30}
        #     셋 중 샤프가 가장 높은 것을 골라 실은 값이고, 그 선택을 폐기했다
        #     (PREREG-2026-08-29-ASWRITTEN.md §0). 즉 이 넷이 문턱을 넘고 있던 것은
        #     상당 부분 «크기를 골라 준 덕» 이었다.
        #   ⚠ t-x-sugp 는 같은 날 **승률 컷에서는 되살아났다**(48.6% → 52.8%). 두 잣대가
        #     서로 반대로 움직였고, 한쪽만 봤으면 못 봤을 자리다. 사유 전문은
        #     build/tested_not_published.json.
        "t-x-rgrow", "t-x-entropy", "t-x-realsw", "t-x-sugp",
        # 🚨 2026-08-26 — 프로그인더팬 롱숏 4종. 샤프 0.022 / −0.006 / 0.400 / 0.245 로
        #   넷 다 0.5 미만이다(사용자 결정 «샤프 0.5 미만은 남기면 안 돼», 08-19 · 08-23).
        #   ⚠ 이 넷은 «좋은 규칙을 찾으려고» 등록한 것이 아니라 «논문의 ID 효과가 업종
        #     쏠림의 다른 이름인가» 를 재려고 등록한 **구조 질문용 측정**이다
        #     (PREREG-2026-08-26-FIPSN.md). 소급에서 부호부터 논문과 반대로 나와
        #     등록이 정한 중단점에서 멈췄다 — 게시할 것이 애초에 없다.
        #   정의는 소스에 그대로 있고 다중검정 가족(115종)에서도 계속 센다. 막는 것은 게시뿐이다.
        "t-x-fipq-cont", "t-x-fipq-disc", "t-x-fipq-cont-sn", "t-x-fipq-disc-sn",
        # 🚨 2026-08-25 오후 — **사용자 결정으로 두 계열을 내렸다.**
        #   «디지털자산 변동성 타깃 위성, 시총가중 개별 상한 전부 삭제.
        #     시총가중 개별 상한 이거는 실제로 활용하기 어려운 거임»
        #   ⚠ 이것은 성적 판정이 **아니다** — 상한 계열 11종은 샤프 0.81~0.89 로
        #     이 랩에서 상위권이고 PIT 도 전부 돈다. 내리는 근거는 **실행 가능성**이다:
        #     지수 전체를 담고 매 리밸 비중을 반복 절단하려면 500종을 실제로 사야 하고,
        #     그건 이 랩을 보는 사람이 할 수 있는 일이 아니다.
        #   ⚠ 상한 계열은 «상한 있음/없음» 한 벌이라 **기준선(x-capw · x-ncapw)과
        #     특별 리밸런스 복제(x-capndx · x-ncapndx)도 같이 내린다.** 기준선은 상한과
        #     견주려고만 있는 것이라 상한이 빠지면 혼자서는 뜻이 없다.
        #   사유 전문·수치는 build/tested_not_published.json. 정의는 소스에 그대로 있고
        #   PIT 레그도 계속 돈다 — 막는 것은 **게시**뿐이다(기록을 지우지 않는다).
        "a-crypto-sat",
        "t-x-capw", "t-x-cap10", "t-x-cap5", "t-x-cap45", "t-x-cap3", "t-x-capndx",
        "t-x-ncapw", "t-x-ncap10", "t-x-ncap5", "t-x-ncap45", "t-x-ncapndx",
        # 🚨 2026-08-25 — 머리 숫자를 시점정확(PIT)으로 바꾸자 **새로 세 종이 걸렸다**
        #   (사용자 결정 «샤프 0.5 미만은 남기면 안 돼», 2026-08-19 · 08-23).
        #     t-x-aci    소급 0.793 → PIT 0.427
        #     t-x-hurst  소급 0.543 → PIT 0.361
        #     t-x-fxweak 소급 0.500 → PIT 0.219
        #   ⚠ 성적이 나빠진 것이 아니라 잣대가 바뀐 것이다 — 셋 다 **소급에서만** 0.5 선을
        #     넘고 있었다. 소급은 오늘 지수에 있는 종목만 과거로 되돌려 고르므로 그 사이
        #     편출된 종목의 부진이 곡선에 안 담긴다. 그 몫이 정확히 이만큼이었다.
        #   사유 전문은 build/tested_not_published.json · PREREG-2026-08-25-DEFAULT-PIT.md.
        "t-x-aci", "t-x-hurst", "t-x-fxweak",
        # (배포 원장의 위험감축 3종은 2026-07-30 에 원본째로 삭제 — 위 주석 참조)
        "a-rp-voltarget", "a-vol-roll",                                        # 자산배분
        "r-low-beta-weight-tilt",                                              # 기각 재검
        # 🚨 2026-08-23 — 테일 리스크 헤지 둘을 되살렸다가 **한 종을 도로 내렸다**(사용자 결정).
        #   되살린 사유: 기각 원장 전수 조사에서 판정문 스스로 «평가창이 배포북 교집합(2016~)
        #   이라 GFC 를 한 번도 관측하지 못했다» 고 적고, 창을 2006-11~ 로 넓히면 GFC 구간
        #   +17.5%(같은 기간 SPY −50.8%)로 방어가 실측된다고 적어 놓았기 때문이다.
        #   🚨 그런데 되살릴 때 **2026-08-19 사용자 결정(«샤프 0.5 미만 전부 삭제»)을 안 봤다.**
        #     그 잣대로 그날 17종이 빠졌는데, 이 둘은 그때 이미 숨김 상태라 안 걸렸고 —
        #     숨김을 풀면서 잣대를 다시 대야 했는데 그러지 않았다. 사용자가 잡았다.
        #     · a-tail-hedge      (SPY 95% + VIXY 5%)  샤프 0.77  → 남긴다
        #     · r-tail-risk-hedge (Long-Volatility)    샤프 0.111 → 도로 내린다
        #   ⚠ «위험 축을 따로 잰다» 는 사유는 지금도 맞다. 다만 그것은 **어느 잣대로 볼
        #     것인가** 의 문제고, 목록에 둘지는 사용자가 정한다 — 그 결정이 이미 있었다.
        #   ⚠ 이 랩에 샤프 문턱은 **없다**(2026-08-13·16 폐지). 0.5 는 랩의 기준이 아니라
        #     사용자가 두 번 적용한 결정이다. 남은 규칙의 문턱을 낮추지도 세우지도 않는다.
        #     validate_site 가 이 결정에 걸리는 종을 **경고만** 한다(자동으로 안 자른다).
        "r-tail-risk-hedge",                                                   # 기각 재검
        # 🚨 2026-08-24 — 금리민감 과열 숏(사전등록 NARRATIVE C1). 샤프 −1.095 로 사용자
        #   결정(«샤프 0.5 미만은 남기지 않는다»)에 걸린다. **측정 실패가 아니라 가설 기각**
        #   이다 — 사유는 build/tested_not_published.json 에 적었다.
        "t-x-ratehot",                                                         # 국면 서술형
        # 🚨 2026-08-24 — 서브산업 롱숏 둘(사전등록 NARRATIVE B1·B2). 샤프 −0.013·−0.595 로
        #   같은 사용자 결정에 걸린다. 짝이 **둘 다 음수**라 «갈렸다» 가 아니라 축 자체가
        #   안 먹혔다는 뜻이다 — 사유는 build/tested_not_published.json 에 적었다.
        #   ⚠ 롱숏 엔진 경로는 남는다. 규칙을 내리는 것이지 경로를 지우는 것이 아니다.
        "t-x-subls", "t-x-subom",                                              # 서브산업 롱숏
        # 🚨 2026-08-24 사용자 결정 — **연 회전율 10배 초과 21종**을 내린다.
        #   바깥 잣대: 국내 공모펀드 평균 매매회전율 약 2.4배(금융투자협회 2023-06 · 47개
        #   운용사 243.80%), 국내 최고 운용사 약 20배. 국제적으로는 2배만 넘어도 투기적으로 본다.
        #   🚨 이 삭제는 다른 삭제와 성질이 다르다 — **성적이 나빠서가 아니라 행동(매매
        #     빈도)이 기준을 넘어서** 빠진다. 실제로 이동평균 합의는 비용 후 샤프 0.984,
        #     주간 반전 0.932, 거래량 급증 0.931 로 멀쩡하다.
        #   🚨 그래서 남은 목록이 **더 나빠진다**(중앙 0.839 → 0.811). 생존 선택으로
        #     유리해지는 보통의 삭제와 반대이고, 그 사실이 이 잣대가 성적이 아니라 행동을
        #     자른다는 증거다. 사유는 build/tested_not_published.json 에 21건 각각 적었다.
        #   ⚠ 되살리려면 이 목록에서 빼면 된다. 저회전 변형은 별도 사전등록으로 만든다.
        # 🚨 2026-08-30 — 사전등록 PREREG-2026-08-30-BASKET2.md 가 **돌리기 전에** 이 결과를
        #   못박았다. E21 카드가 스스로 적은 조건이다 — 「회전율 제약(월 회전 30% 캡).
        #   회전율이 통제되지 않으면 이 전략은 자동 실패로 판정해야 한다」.
        #   실측 리밸당 0.903(월 90.3%)으로 카드 문턱의 **세 배**다. 랩의 10배 컷에도 걸린다
        #   (연 10.84회). 두 잣대가 같은 방향을 가리킨다.
        #   ⚠ 성적은 오히려 짝보다 좋다(샤프 0.913 대 0.780) — 그런데도 내린다. 카드가
        #     정한 실행 조건을 못 맞추면 성적을 읽을 자격이 없다는 것이 그 등록의 요지다.
        "t-x-revdrift-n25",                                              # 회전 10.8배
        "t-x-earngap",                                                   # 회전 10배 초과
        "t-t-disp",                                                      # 회전 10배 초과
        "t-t-kama",                                                      # 회전 10배 초과
        "t-x-max5low",                                                   # 회전 10배 초과
        "t-x-maxlow",                                                    # 회전 10배 초과
        "t-x-rev1m",                                                     # 회전 10배 초과
        "a-tom",                                                         # 회전 10배 초과
        "t-t-macd",                                                      # 회전 10배 초과
        "t-x-max5low-n52",                                               # 회전 10배 초과
        "t-x-maxlow-n52",                                                # 회전 10배 초과
        "t-x-lshock",                                                    # 회전 10배 초과
        "t-t-mavote",                                                    # 회전 10배 초과
        "t-x-pead-sue",                                                  # 회전 10배 초과
        "t-t-volreg",                                                    # 회전 10배 초과
        "t-x-rev1w",                                                     # 회전 10배 초과
        "t-x-revdrift-sn",                                               # 회전 10배 초과
        "t-x-snapback",                                                  # 회전 10배 초과
        "t-x-volsurge",                                                  # 회전 10배 초과
        "t-x-revdrift",                                                  # 회전 10배 초과
        "t-x-pead",                                                      # 회전 10배 초과
        "t-x-ecm",
        # 🚨 2026-08-25 — 같은 사용자 결정(회전 10배)을 **신규 등록분에도** 적용한다.
        #   ⚠ 밴드 변형이 여럿 걸린다. 회전을 낮추려고 만든 것인데 상한을 못 내려갔다 —
        #     사전등록 LOWTURN 의 실패 조건 그대로이고, 그 사실이 곧 결과다.
        "t-x-maxlow-band",                                           # 회전 21.9배
        "t-x-max5low-band",                                          # 회전 20.7배
        "t-x-rev1m-band",                                            # 회전 20.1배
        # ⚠ t-x-fip-base-mcf 는 2026-08-25 에 등록을 그만뒀다(시총 하한이 기본이 됐다) —
        #   목록에 남겨 두면 «삭제 목록 sid 를 산출물에서 못 찾았다» 경고가 매번 뜬다.
        "t-x-fip-base",                                              # 회전 13.4배
        "t-x-maxlow-n52-band",                                       # 회전 11.5배
        "t-x-snapback-band",                                         # 회전 11.4배
        "t-x-volsurge-band",                                         # 회전 11.3배
        "t-x-revdrift-sn-band",                                      # 회전 11.2배
        "t-x-revdrift-band",                                         # 회전 11.2배
        "t-x-rev1w-band",                                            # 회전 11.0배
        # 🚨 2026-08-29 — 여기 있던 "t-x-max5low-n52-band"(# 회전 10.4배)를 **아래 승률 컷으로
        #   옮겼다.** 적힌 10.4배가 낡은 수였다 — 산출물의 실제 회전율은 **9.25배**로
        #   사용자 문턱(10배) 아래다(HEAD 에서도 9.25 였으니 이번 변경이 만든 것이 아니라
        #   손으로 적은 수가 낡아 있던 것이다). 즉 이 규칙은 «회전이 많아서» 내려간 것이
        #   아니었다. 지금 실제로 걸리는 잣대는 승률이다(47.5% < 50%).
        #   ⚠ 사유를 안 고치고 두면 화면·기록이 **틀린 이유로 내려갔다**고 말한다.
        # 합병차익거래(2026-07-27 추가, 사용자 결정). 같은 원칙 — 목록에서만 빼고 기록은 둔다.
        #   실측: CAGR 2.66% · Sharpe −0.109 (대조군 SHY 1.33% · −1.778). Δ샤프 +1.669 는
        #   대조군의 변동성이 1.34%로 극단적으로 작아 생긴 증폭이지 초과수익의 크기가 아니다
        #   (asset_backtest.py 150행에 같은 함정을 적어 뒀다). 절대수익형인데 Sharpe 가 음수다.
        "a-merger-arb",                                                        # 자산배분
        # 섹터 리스크패리티(2026-07-28 추가, 사용자 결정).
        #   실측: CAGR 10.23% vs 대조군(9섹터 동일가중) 10.46% · Sharpe 0.430 vs 0.426 ·
        #   Δ샤프 +0.004 · t −0.96 · MDD −49.24%. 변동성 역수로 가중해도 동일가중과
        #   구별되지 않는다 — 9개 섹터는 서로 충분히 닮아서 가중을 바꿔도 남는 게 없다.
        "a-sector-rp",                                                         # 자산배분
        # 🚨 2026-08-19 사용자 결정 — 13F 컨빅션 복제. **삭제가 아니라 자리 정리다.**
        #   「13F 관련된 건 guru.html#strat 에서 깔끔하게 관리하고 싶다」.
        #   그 화면에 이 전략 판이 이미 있다(규칙·한계·운용사별 복제까지). 여기 남겨 두면
        #   같은 전략이 두 화면에 서고, 바로 아래 거장 겹침 10종은 이미 이 규약으로
        #   숨겨 #strat 한 곳에서 관리하고 있었다 — 이것만 예외였다.
        #   ⚠ 산출(build/guru_clone.py · data/guru_clone.json)과 자산 랩 행은 그대로다.
        #     되살리려면 이 집합에서 빼면 된다.
        "a-guru-clone",                                                        # 13F → guru.html#strat
        # 거장 겹침 계열 전부(2026-07-28 추가, 사용자 결정). K=2~5 네 개와 상위 10 변형 두 개.
        #   '명단 운용사 중 K곳 이상이 들고 있는 종목'이라는 규칙 자체를 explorer 에서 다루지
        #   않기로 한 것이지 성과 판정이 아니다. 실측으로도 판정은 이미 갈려 있었다 —
        #   여섯 중 넷이 '구별 불가', 둘이 '열위'로 통과가 하나도 없다.
        #   ⚠ data/guru_overlap.json 은 손대지 않는다. guru.html#overlap 과 진단물은 그대로다.
        "g-overlap-k2", "g-overlap-k3", "g-overlap-k4", "g-overlap-k5",
        # 2026-08-16 — 담는 법 축을 넓히면서 판이 넷 더 늘었다. 같은 사유로 함께 뺀다
        # (explorer 에서 다루지 않기로 한 규칙이지 성과 판정이 아니다).
        "g-overlap-k2-conv", "g-overlap-k3-conv",
        "g-overlap-k2-new", "g-overlap-k3-new",
        "g-overlap-top10-ov", "g-overlap-top10-mc",                            # 거장 겹침
        # 수익엔진 다섯(2026-07-29 추가, 사용자 결정). 판정은 이미 갈려 있었다 —
        #   회전율 밴드 '제한적 유효' · 오버나이트 보유 '구별 불가' · 나머지 셋 '열위'.
        #   통과는 하나도 없다. 목록에서만 빼고 측정 기록은 원본에 그대로 둔다(다중검정 N 유지).
        # ⚠ 2026-08-19 — eps-revision-turnover-band 는 **원천(deploy_index)에서 빠졌다**.
        #   여기 남겨 두면 «제외 대상을 못 찾았다» 경고가 매번 뜬다(제외가 이중이라 그렇다).
        "a-overnight-ndx", "a-vrp-shortvol", "a-overnight", "a-quality-tilt",  # 자산배분
        # 페어 트레이딩 넷(2026-08-12 추가, 사용자 결정). 같은 날 사전등록해 돌린 배치이고
        #   (build/PREREG-2026-08-12-PAIRS.md) **넷 다 '열위'** 로 통과가 하나도 없다.
        #   목록에서만 빼고 측정 기록은 원본에 그대로 둔다 —
        #   data/pairs_strategies.json·pairs_book.json 과 사전등록·결과 문서는 손대지 않는다.
        #   ⚠ 진 것을 원본에서 지우면 다중검정 N 이 줄어 남은 것이 쉽게 통과한다.
        "p-ggr-top5", "p-ggr-top20", "p-comb-top5", "p-comb-top20",            # 페어 트레이딩
        # 2026-09-03 — 사용자 요청으로 돌린 다섯 번째 페어 규칙(PREREG-2026-09-03-PAIRS-XS,
        #   «가장 가까운 페어 중 가장 벌어진 10쌍 롱숏»). 같은 배치의 넷과 **같은 판정**
        #   (열위 · CAGR −9.52% · t_NW −5.41)이라 같게 다룬다 — 하나만 목록에 남기면
        #   진 넷은 감추고 더 크게 진 하나만 보이는 화면이 된다. 측정 기록은 원본에 남는다.
        "p-xs10-top10",
        # 2026-09-03 — 여섯 번째. C 의 기각 사유(회전율 96%)를 시험하려고 청산만 «수렴»
        #   으로 바꾼 판(PREREG §7). 회전율 가설은 맞았지만(24.6% · 손실 1/3) 비용 전
        #   총수익이 여전히 0(t −0.11)이라 같은 기각이다. 같게 다룬다.
        "p-xs10c-top10",                                                      # 페어 트레이딩
    }
    # ⚠ 이 가드는 'sid 가 바뀌어 제외가 조용히 풀렸나'를 보는 것이다. 그런데 앞의 채권 대조군
    #   필터가 먼저 지운 전략은 rows 에 없어 '못 찾음'으로 오인된다 — 두 제외는 공존해야 한다.
    #   그래서 이미 다른 사유로 빠진 sid 도 찾은 것으로 센다.
    # ── 국면별 성적 — 사용자 요청 2026-08-12(경기 사이클과 전략을 잇는다) ──────────
    # 🚨 이름으로 잇는다. 원천마다 sid 접두사가 다른데(t-·a-·r-·접두사 없음) 그 규칙을 여기
    #   또 적으면 한쪽만 고쳐지는 날이 온다. 이름은 이 파일이 이미 배포 원장 조인에 쓰는 키다.
    _RGM = _regime_months()
    if _RGM:
        _mon = {}
        for _f in ("tech_strategies.json", "asset_strategies.json", "guru_clone.json",
                   "pairs_strategies.json"):
            for _x in ((load(_f) or {}).get("strategies") or []):
                if isinstance(_x, dict) and _x.get("name"):
                    _mon.setdefault(_x["name"], _monthly_rets(_x))
        for _nm, _x in ((load("strategy_backtests.json") or {}).get("strategies") or {}).items():
            _mon.setdefault(_nm, _monthly_rets(_x))
        _hit = 0
        for _r in rows:
            _st = _regime_stats(_mon.get(_r["name"]) or [], _RGM)
            if _st:
                _r["rg"] = _st; _hit += 1
        print("  국면별 성적 %d/%d종 (%s)" % (_hit, len(rows), _regime_meta(_RGM)["span"]))

    # ── 승률 감사 덤프 — `--winrate-audit` ────────────────────────────────
    # 🚨 아래 HIDE_SIDS 의 승률 컷 72종은 **손으로 적은 수**다(«승률 27.5% · 샤프 0.568»).
    #   (2026-08-29 재적용 전에는 72종이었다 — 이 도구가 그 재적용을 위해 생겼다.)
    #   이 저장소가 되풀이 밟는 결함이 정확히 그것이다 — 손으로 적은 수는 낡는다.
    #   엔진이 바뀌면 그 72종의 승률도 바뀌는데, 목록은 안 바뀌므로 «내려간 것이 되살아나고
    #   남은 것이 내려갈» 자리를 아무도 안 본다(PREREG-2026-08-29-ASWRITTEN.md §4①).
    # ⚠ 그래서 **컷을 다시 뜨는 도구**를 둔다. 목록을 자동으로 고치지는 않는다 — 그러면
    #   자료가 한 틱 움직일 때마다 게시 목록이 흔들려 «사용자 결정» 이라는 성질이 사라진다.
    #   기계는 수를 대 주고, 목록을 고치는 것은 사람이다.
    # ⚠ 이 갈래는 기본 경로를 **한 바이트도 안 바꾼다**(플래그가 없으면 통째로 건너뛴다).
    if "--winrate-audit" in sys.argv:
        _aud = sorted(({"sid": r["sid"], "name": r.get("name"), "role": r.get("role"),
                        "hidden": r["sid"] in HIDE_SIDS,
                        "win": (r.get("winrate") or {}).get("win"),
                        "n": (r.get("winrate") or {}).get("n"),
                        "win_ndx": (r.get("winrate") or {}).get("win_ndx"),
                        "sharpe": ((r.get("metrics") or {}).get("sharpe"))}
                       for r in rows),
                      key=lambda x: (x["win"] is None, x["win"] or 0, x["sid"]))
        _p = os.path.join(DATA, "_winrate_audit.json")   # 밑줄 = 로컬 전용(커밋 금지)
        io.open(_p, "w", encoding="utf-8").write(
            json.dumps({"note": "승률 컷 재적용용 덤프 — HIDE_SIDS 적용 **전** 의 전 규칙. "
                                "PREREG-2026-08-29-ASWRITTEN.md §4①.",
                        "rows": _aud}, ensure_ascii=False, indent=1) + chr(10))
        _lo = [x for x in _aud if x["win"] is not None and x["win"] < 50]
        print("  [승률 감사] 전 %d종 · 승률 50%% 미만 %d종(현재 숨김 %d) → %s"
              % (len(_aud), len(_lo), sum(1 for x in _lo if x["hidden"]),
                 os.path.basename(_p)))

    # ── 🚨 2026-09-21 사용자 결정 — 숨김을 **되돌린다** ────────────────────────
    #   «왜 랩에는 42개밖에 없어. 원래 백개넘잖아 다 보이게 해줘»
    #   위 HIDE_SIDS 는 **지우지 않는다.** 그 안의 사유·수치가 «무엇을 왜 뺐나» 의 기록이고,
    #   이 랩의 규약이 "기록을 지우지 않는 것"이다. 대신 여기서 **무엇만 계속 가릴지**를
    #   적는다 — 되돌리려면 KEEP_HIDDEN 을 비우지 말고 위 집합을 그대로 다시 쓰면 된다.
    #
    #   풀리는 것 — 전부 «사용자가 정한 문턱» 이거나 «이 계열은 안 다룬다» 는 운용 결정이다.
    #     · 월별 초과승률 50% 미만 컷 72종 (사용자 결정 2026-08-29 · 09-14 재적용)
    #     · 연 회전율 10배 초과 컷 32종 (사용자 결정 2026-08-24 · 08-25)
    #     · 계열 운용 결정 — 시총가중 11 · 거장겹침 10 · 페어 6 · 위험방어·방어보험 ·
    #       합병차익 · 섹터RP · 13F복제 · 수익엔진 5 · 디지털자산
    #     · 샤프 0.5 미만으로 걸렸던 것들(프로그인더팬 4 · 서브산업 롱숏 2 · 금리민감 숏 1 ·
    #       PIT 전환으로 걸린 3 · 바스켓 크기 걷고 걸린 4) — 그 컷 자체가 풀리므로 같이 선다.
    #   ⚠ 이 해제는 **성적을 좋게 만들지 않는다.** 원장 주석이 이미 적어 둔 대로 회전 컷은
    #     남은 목록을 더 나쁘게 만들었고(중앙 샤프 0.839 → 0.811), 되살리면 그 반대로 간다.
    #     즉 이것은 «숨겨서 좋아 보이게 한 것을 푸는» 방향이지 그 반대가 아니다.
    #
    #   계속 가리는 것 — 사전등록이 **판정문으로 못박은 것**뿐이다. 이걸 게시하면 «기각»
    #   이라고 쓴 문서와 화면이 어긋나고, verdict_wire 가 막는다. 문턱 결정과 성격이 다르다.
    KEEP_HIDDEN = {
        "t-x-cgate-mom",    # 전방 검정 중 — PREREG-2026-09-07-CGATEMOM. 소급 t 를 못 쓴다
        "a-dur-style-r",    # PREREG-2026-09-03-DURSTYLE4 F2 기각 (t 1.40·0.63·1.01 로 0/3)
        "a-bond-rolldown",  # PREREG-2026-09-03-RATE2 D8 F2 기각
        "a-sec-revdrift",   # PREREG-2026-09-01-SECREV 실패조건 둘 다 적중. 입력도 로컬 전용
        "a-dur-style-v",    # 사용자 결정 2026-09-11 «CRSP 대형 이거는 일단 빼자»
        # 🚨 2026-09-21 — 여기 있던 **창 불일치 16종**(페어 6 · 거장겹침 10)은 내렸다.
        #   사용자 «둘다 해결해». build/restate_16.py 가 두 원천의 곡선에서 창만 잘라
        #   10년으로 다시 재고, 그 값을 아래 «창 재진술» 자리에서 이 목록에 덮는다.
        #   ⚠ **원본은 안 건드렸다** — guru_overlap.json·pairs_strategies.json 도,
        #     guru.html#overlap 의 게시 수치도 그대로다. 재진술은 별도 산출물에 낸다.
        #   ⚠ 앵커 — 안 자르고 돌리면 원본 metrics 와 같아야 한다. restate_16 이 검사한다.
        # 🚨 기각 재검 둘 — 이것도 판정이 아니라 **잴 수가 없어서** 가린다.
        #   원천(archive_backtests.json)이 dates·nav 는 주는데 `monthly` 를 안 준다.
        #   strategy_diag 는 chart.monthly 로만 재고, strategy_charts 는 머리말에
        #   «새로 계산하지 않는다 — 랩 백테스트가 이미 만든 monthly 를 그대로 옮긴다» 고
        #   적어 뒀다. 여기서 nav 로 월수익을 지어내면 월수익 계산이 **두 벌**이 된다 —
        #   이 저장소가 되풀이 밟는 결함이 정확히 그것이다(fund_monthly 세 벌 사건).
        #   ⚠ 되살리려면 재검 엔진이 monthly 를 같이 싣게 하는 것이 순서다.
        #   ⚠ 둘 다 등급이 「미채택」이다 — 원래 배포하지 않기로 못박은 것들이다.
        "r-low-beta-weight-tilt", "r-tail-risk-hedge",
    }
    # ── 창 재진술(build/restate_16.py) ──────────────────────────────────────
    # 🚨 페어·거장겹침 16종의 창·성적을 **10년 판으로 덮는다.** 두 엔진이 MAX_YEARS
    #   결정보다 앞서 만들어져 12.9년·16.5년으로 재 놨기 때문이다. 원본은 안 고친다.
    # ⚠ `t` 의 정의는 엔진마다 다르고 재진술이 **각자의 정의를 그대로 따랐다** —
    #   거장겹침 CAPM 알파 t · 페어 NW t. 여기서 섞지 않는다.
    # ⚠ 창을 줄이면 수가 **내려간다**(실측: 거장겹침 t 3.77→3.03 · 3.89→2.75 …).
    #   긴 창이 유리했던 것이고, 그래서 같은 창으로 맞추는 것이 옳다.
    _RS = (load("_restate16.json") or {}).get("rows") or {}
    _rsn, _rsmiss = 0, []
    for _r in rows:
        _q = _RS.get(_r["sid"])
        if not _q:
            continue
        # 🚨 재진술했다는 사실을 **화면이 이미 그리는 칸**에 적는다. 새 필드를 만들면
        #   explorer 가 안 읽어 고아가 되고, 이 랩은 그것을 «재 놓고 안 그린 것» 으로 죈다.
        _w = _q.get("was") or {}
        _note_add = (
            "⚠ 창 재진술 — 원래 %s~%s(%s년)로 재 놨던 것을 이 랩의 상한인 **10년**으로 "
            "다시 읽은 값이다. 두 엔진이 MAX_YEARS=10 결정(2026-08-13)보다 앞서 만들어졌고 "
            "그동안 목록에서 빠져 있어 창을 다시 거는 일이 없었다. 원본(guru_overlap.json · "
            "pairs_strategies.json)과 guru.html#overlap 의 수치는 **그대로 두었다** — "
            "곡선에서 창만 잘라 같은 함수로 다시 쟀다(build/restate_16.py). "
            "창을 줄이면 수가 내려간다 — 이 규칙은 t %s → %s 였다."
            % (_w.get("start"), _w.get("end"),
               ("%.1f" % (((int(str(_w.get("end"))[:4]) * 12 + int(str(_w.get("end"))[5:7]))
                           - (int(str(_w.get("start"))[:4]) * 12 + int(str(_w.get("start"))[5:7]))) / 12.0))
               if _w.get("start") and _w.get("end") else "?",
               "—" if _w.get("t") is None else "%.2f" % _w["t"],
               "—" if _q.get("t") is None else "%.2f" % _q["t"]))
        _r["note"] = ((_r.get("note") + " ") if _r.get("note") else "") + _note_add
        _r["start"], _r["end"] = _q["start"], _q["end"]
        _r["metrics"] = _q["metrics"]
        if _q.get("bench"):
            _r["bench"] = _q["bench"]
        _r["d_sharpe"], _r["t"] = _q.get("d_sharpe"), _q.get("t")
        _r["excess_cagr"] = _q.get("excess_cagr")
        if _q.get("beta") is not None:
            _r["beta"] = _q.get("beta")
        # 🚨 2026-09-23 — 거장겹침은 **등급·why 도 재진술한 수로** 다시 매긴다(같은 _ov_grade).
        #   종전에는 성적만 10년으로 덮고 등급·why 는 원래 창(12.9년) 값이 남아, 카드가 «통과 후보»
        #   옆에 그 기준을 못 넘는 10년 t 를 그릴 수 있었다(09-23 13F 갱신 뒤 g-overlap-k2-new 가
        #   10년 t 1.34 인데 원래 창 t 2.11 로 «통과 후보»). 규칙은 그대로, 잣는 수만 화면의 수로.
        # ⚠ 2026-09-27 — 명단 변경 표지가 있으면 등급은 «측정만»(위 _ov_grade_d1 · 설계 D1). why 에 표지를 같이 적는다.
        if _r["sid"].startswith("g-overlap"):
            _r["grade"] = _ov_grade_d1(_q.get("d_sharpe"), _q.get("t"))
            _r["why"] = _ov_why(_r["grade"], _q.get("d_sharpe"), (_q.get("spx") or {}).get("alpha"),
                                _q.get("t"), _q["start"], _q["end"])
        # 🚨 시점정확 레그가 없는 사유 — 빈칸은 «해당 없음» 과 «아직 안 쟀다» 를 못 가른다.
        _r["pit_na"] = (
            "13F 공시 명단의 겹침으로만 고르는 규칙이라 종목 재무 축이 없다. "
            "13F 는 소급 정정되지 않으므로 시점정확·소급의 구분이 생기지 않는다."
            if _r["sid"].startswith("g-overlap") else
            "가격만 쓰는 시장중립 페어 장부다(재무 축이 없다). 편입은 이미 "
            "시점정확 격자에서 고른다 — pairs_backtest 의 PIT_START 2021-07-30.")
        _rsn += 1
    if _RS and _rsn != len(_RS):
        _rsmiss = sorted(set(_RS) - {r["sid"] for r in rows})
        raise SystemExit("창 재진술 대상 %d종 중 %d종만 목록에 있다 — 없는 것 %s. "
                         "sid 가 바뀌었는지, 원천이 이 환경에 등록됐는지 볼 것"
                         % (len(_RS), _rsn, _rsmiss))
    if _rsn:
        print("  창 재진술 %d종 적용(페어·거장겹침 → 10년)" % _rsn)

    _LIFTED = HIDE_SIDS - KEEP_HIDDEN
    HIDE_SIDS = HIDE_SIDS & KEEP_HIDDEN
    print("  🚨 숨김 해제 %d종(사용자 결정 2026-09-21) — 계속 가리는 것 %d종(사전등록 판정)"
          % (len(_LIFTED), len(HIDE_SIDS)))

    # ── 🚨 2026-09-23 사용자 결정 — 거장 전략 압축 ──────────────────────────────
    #   «거장 전략이 너무 잡다하게 여러갠데 강화해서 압축해». 거장 12종의 월수익 상관이 **세 묶음**이었다
    #   (넓은 합의 0.84~1.00 · 신규 합의는 다른 것과 0.35~0.53 로 독립 · 집중 상위 10 은 0.88~0.93 —
    #   build/PREREG-2026-09-23-GURUCMP.md §0). 묶음마다 **규칙이 가장 단순한 하나**만 남긴다 —
    #   성적으로 고르지 않았다(등록 §1 이 계산 전에 정했다 · 커밋 37778851).
    #     남김  g-overlap-k2(사용자 요청 기본값 K=2) · g-overlap-k2-new(같은 K) · g-overlap-top10-ov(13F 만으로 전 구간)
    #   ⚠ «재면서 화면에서만 뺀다»(HIDE_SIDS 의 뜻)다. 원본 guru_overlap.json·guru.html 의 민감도 표·
    #     측정 기록·다중검정 분모는 그대로 둔다. 되살리려면 이 집합에서 빼면 된다.
    GURU_COMPRESS = {
        "g-overlap-k3", "g-overlap-k4", "g-overlap-k5",            # 넓은 합의 — K 민감도
        "g-overlap-k2-conv", "g-overlap-k3-conv",                   # 넓은 합의 — 겹침수 가중
        "g-overlap-k3-new",                                         # 넓은 합의와 0.92 (신규 합의 묶음은 k2-new 하나)
        "g-overlap-top10-mc",                                       # 집중 상위 10 — 2020-06 부터만 잰다
        "a-guru-clone",                                             # 집중 상위 10 과 0.93
        "t-x-guruacc",                                              # 넓은 합의와 0.84
    }
    GURU_KEEP = {"g-overlap-k2", "g-overlap-k2-new", "g-overlap-top10-ov"}
    HIDE_SIDS = HIDE_SIDS | GURU_COMPRESS
    _gk = (load("_guru_cmp.json") or {}).get("idx") or {}
    _gsp = ((_gk.get("spx") or {}).get("cells") or {}).get("prop") or {}
    _gnd = ((_gk.get("ndx") or {}).get("cells") or {}).get("prop") or {}
    _gsv = (_gk.get("spx") or {}).get("survivor") or {}
    for _r in rows:
        if _r["sid"] not in GURU_KEEP:
            continue
        # 🚨 남은 셋에 압축 사유와 **정직한 재측정**을 화면이 이미 그리는 칸(note)에 적는다.
        _add = ("🚨 거장 전략 압축(2026-09-23) — 같은 베팅의 변형 9종을 목록에서 뺐고(월수익 상관 0.84~1.00) "
                "묶음마다 규칙이 가장 단순한 것만 남겼다. ⚠ 이 계열의 수치는 오늘 518종 안에서만 고른 것이다 — "
                "13F 매핑이 편출 종목을 덮지 않는다%s. 시점정확 패널·시총가중 벤치로 다시 재면 거장 합의 점수 틸트(TE 2%%)의 "
                "IR 이 S&P 500 %s · NASDAQ 100 %s 로 0 과 구별되지 않는다(PREREG-2026-09-23-GURUCMP)."
                % ((" — 오늘 518종 안의 멤버만 동일가중으로 담아도 그때 멤버 전체보다 연 약 %.1f%%p 앞선다"
                    "(고르기 전에 얻는 몫)" % (_gsv["ew_pm"] * 12)) if _gsv.get("ew_pm") is not None else "",
                   ("%+.2f(t %.2f)" % (_gsp["metrics"]["ir"], _gsp["metrics"]["t"])) if _gsp.get("metrics") else "—",
                   ("%+.2f(t %.2f)" % (_gnd["metrics"]["ir"], _gnd["metrics"]["t"])) if _gnd.get("metrics") else "—"))
        _r["note"] = ((_r.get("note") + " ") if _r.get("note") else "") + _add
    print("  🚨 거장 전략 압축 %d종 숨김(사용자 결정 2026-09-23) — 남김 %s" % (len(GURU_COMPRESS), ", ".join(sorted(GURU_KEEP))))

    # ── 🚨 2026-09-24 사용자 결정 — 나스닥 100 시총가중 계열 내림 ──────────────────────
    #   «나스닥 100시총가중 전략도 여러개인데 다 없애버려». 이 여섯은 2026-08-25 «시총가중 개별 상한 전부
    #   삭제» 로 한 번 내렸다가 09-21 일괄 해제(위 KEEP_HIDDEN 만 남김) 때 되살아났다.
    #   이번 지시는 **NASDAQ 100 쪽만**이다 — 풀 전체 시총가중(t-x-capw·cap10·cap5·cap45·cap3)은 그대로 둔다.
    #   t-x-capndx 는 풀에 NDX 특별 리밸런스 규칙을 건 판인데 이름이 «NASDAQ 100 …» 이고, 이 창에서
    #   트리거가 한 번도 효과를 안 내 t-x-capw 와 수치가 전부 같다(중복) — 같이 내린다.
    #   ⚠ 성적 판정이 아니다(샤프 0.82~0.89 · 전부 측정만). 정의·PIT 레그·다중검정 분모·원장
    #     (build/tested_not_published.json 의 rehidden)은 그대로 — 막는 것은 게시뿐이다.
    NDX_CAP_DROP = {"t-x-ncapw", "t-x-ncap10", "t-x-ncap5", "t-x-ncap45", "t-x-ncapndx", "t-x-capndx"}
    HIDE_SIDS = HIDE_SIDS | NDX_CAP_DROP
    print("  🚨 나스닥 100 시총가중 %d종 숨김(사용자 결정 2026-09-24)" % len(NDX_CAP_DROP))

    _found = ({r["sid"] for r in rows if r["sid"] in HIDE_SIDS}
              | {sid for sid in HIDE_SIDS if sid in _hidden_sids})
    _hid2 = [(r["name"], r["role"]) for r in rows if r["sid"] in HIDE_SIDS]
    rows = [r for r in rows if r["sid"] not in HIDE_SIDS]
    if _found != HIDE_SIDS:
        # 원본에서 sid 가 바뀌면 제외가 조용히 풀려 목록에 도로 나타난다. 오타로 처음부터
        # 아무것도 안 지워지는 경우도 같은 방식으로 잡힌다.
        # 🚨 2026-09-03 — 그런데 **환경 따라 없는 sid** 가 있다. 입력이 커밋 금지라
        #   러너가 규칙을 아예 등록하지 못하는 «얼린 측정» 들이다. 그것까지 여기서 죽이면
        #   국소에서는 초록인데 러너에서만 refresh-assets 가 통째로 죽는다 — 실제로 그렇게
        #   됐다(a-sec-revdrift 를 09-01 에 목록에 넣은 뒤 러너 build 전멸).
        #   ⚠ 조용히 넘기지 않는다. **이름을 여기 적은 것만** 봐준다 — 적지 않은 sid 가
        #     빠지면 종전대로 죽는다. 그래야 이 예외가 검사의 이빨을 뽑지 않는다.
        _explained = {
            # sec-revdrift 의 입력 data/_secrev_panel.json 이 .gitignore 다(등록
            # PREREG-2026-09-01-SECREV · 기각). asset_backtest.py 가 패널을 못 읽으면
            # 규칙을 등록하지 않으므로, 러너에서는 **없는 것이 정상**이다.
            # 국소에서는 등록되니 목록에 남겨야 하고, 그래서 지우는 것이 답이 아니다.
            "a-sec-revdrift",
        }
        _missing = HIDE_SIDS - _found
        if _missing - _explained:
            raise SystemExit("제외 대상 sid 를 원본에서 못 찾았다: %s — sid 가 바뀌었는지 확인할 것"
                             % sorted(_missing - _explained))
        print("  ⚠ 제외 대상 %d종은 이 환경에서 규칙 자체가 등록되지 않았다(입력이 로컬 전용): %s"
              % (len(_missing), ", ".join(sorted(_missing))))
    if _hid2:
        print("  목록 제외 %d종(사용자 결정) — 측정 기록에는 남는다:" % len(_hid2))
        for _n, _r in sorted(_hid2, key=lambda x: (x[1], x[0])):
            print("    · [%s] %s" % (_r, _n[:48]))

    # 정렬 — 성격 → 등급 → 이름. 파일 출처가 아니라 역할로 줄 세운다.
    rows.sort(key=lambda r: (ROLE_ORDER.index(r["role"]) if r["role"] in ROLE_ORDER else 99,
                             GRADE_ORDER.index(r["grade"]) if r["grade"] in GRADE_ORDER else 99,
                             r["name"]))

    from collections import Counter
    # 🚨 2026-08-25 — **이웃이 목록에 없는 규칙일 수 있다.** 증분알파의 이웃은 랩 안의
    #   «잰 것 전부» 에서 고른다(asset_backtest.attach_incr) — 겹침은 게시 여부와 상관없이
    #   실재하므로 그게 맞다. 그런데 화면은 그 이름을 그냥 「…와 많이 닮았습니다」로 적어,
    #   독자가 찾을 수 없는 규칙을 가리킨다(상한 계열 11종을 내리자 t-x-sue 가 그렇게 됐다).
    #   ⚠ 이웃을 «게시된 것 중에서» 다시 고르지 않는다 — 그러면 겹침을 숨기는 셈이고,
    #     그 규칙이 실제보다 독립적으로 보인다. 가리키되 **미게시라고 적는다.**
    _pub_names = {r.get("name") for r in rows if r.get("name")}
    _unl = 0
    for _r in rows:
        _ic = _r.get("incr")
        if isinstance(_ic, dict) and _ic.get("vs") and _ic["vs"] not in _pub_names:
            _ic["vs_unlisted"] = True; _unl += 1
        _i5 = _r.get("incr5")
        if isinstance(_i5, dict) and isinstance(_i5.get("vs"), list):
            _u5 = [v for v in _i5["vs"] if v not in _pub_names]
            if _u5:
                _i5["vs_unlisted"] = _u5
    if _unl:
        print("  이웃이 미게시인 규칙 %d종 — 화면이 그 사실을 적는다" % _unl)

    # ── 「PIT 로 통일하면 무엇이 바뀌나」를 **센다** ────────────────────────────
    # 🚨 2026-09-03 — basis='pit' 항목의 승률은 소급 곡선에서 나온다(doc["legs"] 참조).
    #   PIT 곡선으로 다시 재면 값이 내려가고, 사용자 문턱(승률 50% 미만 제외)에 걸리는
    #   규칙이 생긴다. **그 수를 손으로 적지 않고 매 실행 센다** — 결정에 쓰는 수가 낡으면
    #   결정 자체가 낡는다. 문턱 50 은 strategy_index 의 HIDE_SIDS 컷과 같은 값이다.
    _WIN_CUT = 50.0
    _SWITCH = {"cut": _WIN_CUT, "n_pit_rows": 0, "n_below_cut": 0,
               "median_delta_pp": None, "would_publish": None}
    try:
        _pj = {_r["sid"]: _r for _r in ((load("pit_strategies.json") or {}).get("strategies") or [])}
        _dl, _below = [], 0
        for _r in rows:
            if _r.get("basis") != "pit":
                continue
            _sid = _r["sid"][2:] if _r["sid"].startswith("t-") else _r["sid"]
            _c = (_pj.get(_sid) or {}).get("chart") or {}
            if not (_c.get("dates") and _c.get("nav")):
                continue
            _wn = winrate_of(_c["dates"], _c["nav"])
            _wo = _r.get("winrate") or {}
            if not (_wn and _wo.get("win") is not None):
                continue
            _SWITCH["n_pit_rows"] += 1
            _dl.append(_wn["win"] - _wo["win"])
            if _wn["win"] < _WIN_CUT:
                _below += 1
        _SWITCH["n_below_cut"] = _below
        if _dl:
            _dl.sort()
            _SWITCH["median_delta_pp"] = round(_dl[len(_dl) // 2], 2)
        _SWITCH["would_publish"] = len(rows) - _below
    except Exception:
        pass
    _SWITCH_NOTE = (
        "승률·곡선·회전율을 PIT 로 통일하면 승률이 중앙 %s%%p 움직이고, PIT 레그 %d종 중 "
        "%d종이 문턱 %.0f%% 아래로 내려간다(게시 %d → 약 %s종). 문턱은 **소급 승률로 보정된 "
        "값**이라 잣대를 바꾸면 문턱의 뜻도 바뀐다 — 사용자 결정 사항이다."
        % (_SWITCH["median_delta_pp"], _SWITCH["n_pit_rows"], _SWITCH["n_below_cut"],
           _WIN_CUT, len(rows), _SWITCH["would_publish"]))

    # ── 다중검정 분모를 **센다**(아래 doc["trials"] 주석 참조) ──────────────────
    def _sidset(path, key="strategies", pre=""):
        """산출물 하나의 sid 집합. 없으면 빈 집합(원천이 빠져도 죽지 않는다)."""
        _d = load(path) or {}
        _v = _d.get(key) or []
        if isinstance(_v, dict):
            return {pre + str(_k) for _k in _v}
        return {pre + str(_x.get("sid")) for _x in _v if isinstance(_x, dict) and _x.get("sid")}
    _TRIALS_BY, _seen = {}, set()
    for _lab, _args in (("tech_등록", ("tech_strategies.json", "strategies", "")),
                        ("tech_은퇴", ("tech_strategies.json", "retired", "")),
                        ("asset", ("asset_strategies.json", "strategies", "a-")),
                        ("pairs", ("pairs_strategies.json", "strategies", "")),
                        ("intraday", ("intraday_strategies.json", "strategies", "")),
                        ("기각_아카이브", ("archive_index.json", "items", ""))):
        _s = _sidset(*_args)
        _TRIALS_BY[_lab] = len(_s)
        _seen |= _s
    try:
        _lj = json.load(io.open(os.path.join(ROOT, "build", "tested_not_published.json"),
                                encoding="utf-8"))
        _ls = {str(_x["sid"]) for _x in (_lj.get("items") or []) if _x.get("sid")}
    except Exception:
        _ls = set()
    _TRIALS_BY["기각_원장"] = len(_ls)
    _seen |= _ls
    _TRIALS_N = len(_seen)

    # 🚨 2026-12-01 사용자 «샤프가 비교지수보다 낮은 전략 다 없애» — 표시 계층에서만 뺀다.
    #   Δ샤프(전략 − 비교지수) < 0 인 항목. 측정 기록·다중검정 N 은 그대로(원본 파일 불변).
    _lowsh = [r for r in rows if r.get("d_sharpe") is not None and r["d_sharpe"] < 0]
    rows = [r for r in rows if not (r.get("d_sharpe") is not None and r["d_sharpe"] < 0)]
    print("  샤프가 비교지수보다 낮은 %d종을 목록에서 제외" % len(_lowsh))
    doc = {
        "note": "전 전략 통합 목록. 파일 출처가 아니라 **성격**(무엇을 하는 전략인가)으로 묶는다. "
                "수치는 원본에서 그대로 옮긴 것이며 여기서 계산하지 않는다. "
                "구간·대조군이 전략마다 다르므로 같은 숫자를 세로로 비교하면 안 된다.",
        "as_of": (t.get("as_of") or a.get("as_of")),
        # 🚨 2026-09-03 — **한 줄 안에서 레그가 섞인다. 그 사실을 자료가 스스로 말한다.**
        #   basis="pit" 인 항목의 머리 숫자(metrics·d_sharpe·t)는 시점정확인데,
        #   그 옆에 놓이는 곡선·구간수익·승률·회전율은 **소급**이다. 실측(2026-09-03):
        #     · nav 를 역산한 CAGR 이 metrics_retro 와 중앙 0.12%p 로 붙고,
        #       머리의 metrics 와는 중앙 4.50%p·최대 25.38%p 벌어진다 — PIT 43종 중 42종.
        #     · turnover 는 43/43 이 tech(소급) 값과 **소수점까지 같다**(pit 값과 같은 것은 1종).
        #     · trails·winrate·mdd_ix 는 전부 그 소급 nav 에서 파생된다(이 파일 757~761행).
        #   그런데 그 넷에는 *_retro 짝조차 없어서, **자료만 보고는 어느 레그인지 알 수 없었다.**
        #   그래서 읽는 사람도(그리고 나도) 한 카드의 수를 같은 잣대로 읽게 된다.
        # ⚠ 이것을 «PIT 로 통일» 하는 것은 게시 내용이 바뀌는 결정이다 — PIT 곡선으로 승률을
        #   다시 재면 43종 중 17종이 사용자 문턱(50%) 아래로 내려간다(실측). 그래서 여기서
        #   임의로 바꾸지 않고, **무엇이 어느 레그인지부터 자료에 적는다.**
        #   build/validate_site.py 가 이 선언을 실제 값과 대조한다.
        # 🚨 2026-09-03 — **다중검정 분모를 세어서 싣는다.** 종전에는 산문에만 있었고 낡았다:
        #   PREREG-2026-09-03-BMROT-RESULT 는 「311」, build/report_durstyle_pdf.py 는
        #   상수로 「시행 304회」라 적었는데, 전 원천의 sid 합집합을 세면 **440** 이다.
        #   이 랩의 규약은 「성적을 재는 계산이었으면 센다」(LOWCORR) 이므로 기각·은퇴·
        #   아카이브도 분모에 남는다 — 고른 뒤에 세면 selection 을 무시하는 것이다.
        #   ⚠ 손으로 적으면 반드시 낡는다(이 저장소의 되풀이 결함 2번). 읽는 쪽이 이 값을 쓴다.
        "trials": {
            "n": _TRIALS_N,
            "by_source": _TRIALS_BY,
            "note": "다중검정 분모 — 이 랩이 «성적을 재는 계산» 을 돌린 횟수. 게시 건수가 "
                    "아니다. 기각·은퇴·아카이브를 분모에 남기는 것은 규약이다"
                    "(고른 뒤에 세면 보정의 취지에 반한다). 중복 sid 는 한 번만 센다.",
        },
        "legs": {
            "note": "basis='pit' 항목이라도 필드마다 레그가 다르다. 세로로 비교하기 전에 "
                    "이 표를 볼 것 — 머리 숫자와 그 밑 곡선은 **같은 잣대가 아니다**.",
            "pit": ["metrics", "d_sharpe", "t", "excess_cagr", "bench", "pit"],
            "retro": ["nav", "bnav", "trails", "trails_base", "trails_ix",
                      "winrate", "mdd_ix", "turnover", "metrics_retro",
                      "d_sharpe_retro", "t_retro", "excess_cagr_retro", "bench_retro"],
            "measured": {"nav_vs_metrics_pp": {"median": 4.50, "max": 25.38},
                         "nav_vs_metrics_retro_pp": {"median": 0.12, "max": 0.53},
                         "turnover_equals_retro": "43/43", "n_pit_rows": 43,
                         "when": "2026-09-03"},
            # 🚨 손으로 적지 않는다 — 아래에서 **세어** 넣는다. 처음에 "43종 중 17종" 이라고
            #   내가 잰 값을 박아 뒀는데, 그러면 규칙이 늘거나 자료가 바뀔 때 조용히 낡는다
            #   (이 저장소의 되풀이 결함 2번을 그 자리에서 다시 저지르는 것이다).
            "if_switched_to_pit": _SWITCH_NOTE,
            "switch_impact": _SWITCH,
        },
        # 🚨 gates·gates_note 를 안 옮긴다(2026-08-16 "관문, 문턱 다 없애"). 관문이 없으니
        #   그 상태를 실을 것도 없다. 원천(tech_backtest)에서 GATE_* 자체를 걷었다.
        "n": len(rows),
        # 의도적으로 목록에서 뺀 것들. validate 의 '원본 합계와 맞나' 가드가 이 수를 더해
        # 검사하므로, 여기 기록하지 않으면 낡은 목록 검출이 무력해진다.
        "n_hidden": len(_hidden) + len(_hid2) + len(_mcf) + len(_lowsh),
        "hidden": ([{"name": _n, "sharpe": _s} for _n, _s in sorted(_hidden, key=lambda x: -x[1])]
                   + [{"name": _n, "role": _r} for _n, _r in sorted(_hid2, key=lambda x: (x[1], x[0]))]
                   + [{"name": _n, "why": "시총 하한 변형"} for _n in sorted(_mcf)]
                   + [{"name": r["name"], "why": "샤프 < 비교지수", "d_sharpe": r["d_sharpe"]} for r in sorted(_lowsh, key=lambda r: r["d_sharpe"])]),
        "hidden_note_lowsharpe": ("샤프가 비교지수보다 낮은 %d종을 목록에서 뺐다(사용자 결정 2026-12-01). "
                                  "측정 기록에서 지운 것은 아니다 — 원본 파일은 그대로이고 다중검정 N 도 줄이지 않는다."
                                  % len(_lowsh)) if _lowsh else None,
        # ⚠ 이 문구를 반드시 남긴다. 넷이 화면에서 사라지면 다음 사람은 밑동의 CAGR 53% 만
        #   보게 되는데, 그 값의 44%p 가 생존편향이라는 사실이 이 줄에만 남는다.
        "hidden_note_mcf": (
            "시가총액 하한 변형 %d종을 목록에서 뺐다(사용자 결정 2026-08-13). "
            "⚠ 성적이 나빠서가 아니다 — 이 넷은 생존편향을 재려고 등록한 진단이고"
            "(PREREG-2026-08-12-MCAPFLOOR), 편향이 절반 빠진 만큼 CAGR 이 낮게 나온다"
            "(45.24→20.99 · 43.74→17.42 · 31.01→12.59 %%p). 즉 밑동보다 진짜에 가까운 "
            "숫자다. 측정은 계속한다 — tech_strategies.json 에 그대로 있고 다중검정 N 도 "
            "줄이지 않는다." % len(_mcf)) if _mcf else None,
        "hidden_note_defensive": (
            "위험감축·방어보험·합병차익·섹터RP·거장겹침·수익엔진 %d종을 목록에서 뺐다(사용자 결정). "
            "이 계열들을 이 랩에서 다루지 않기로 한 **운용 결정**이지 성과 판정이 아니다 — "
            "방어 계열의 headline 은 최대낙폭이고 그 축에서는 낮을수록 좋아서, 빠지는 8종 중 "
            "−11.19%%·−12.33%%·−15.30%% 는 전 목록에서 가장 좋은 낙폭이다. "
            "합병차익(a-merger-arb)은 낙폭 계열이 아니라 별건이며, 단독 Sharpe −0.109 로 "
            "절대수익형의 목적을 못 채운 쪽이다. "
            "수익엔진 다섯(회전율 밴드·오버나이트 둘·숏볼·퀄리티 틸트)은 판정이 이미 갈려 "
            "있었다 — 제한적 유효 1·구별 불가 1·열위 3 으로 통과가 없다. "
            "여기서도 **측정 기록은 지우지 않는다** — asset_strategies.json·"
            "archive_backtests.json·deploy_index.json 은 그대로 둔다."
            % len(_hid2)) if _hid2 else None,
        "hidden_note": ("대조군에 채권 ETF 가 섞였거나(잣대가 달라진다) 이 랩에서 다루지 않기로 한 "
                        "%d종은 목록에서 뺐다(사용자 결정). **측정 기록에서 지운 것은 아니다** — "
                        "원본 파일은 전부 그대로이고, 다중검정 N 도 줄이지 않는다."
                        % len(_hidden)) if _hidden else None,
        "role_order": ROLE_ORDER, "grade_order": GRADE_ORDER,
        # 학술검색 base — 화면이 주소를 박지 않게 여기서 실어 보낸다(리포트와 같은 규약).
        # 🚨 논문 URL 을 직접 적지 않는다. 저장소가 가진 링크가 아니면 **제목으로 질의**를
        #   만들어 건다 — 결정적이고 항상 열리며, 없는 주소를 지어내지 않는다.
        "refs_search": REF_SEARCH,
        "refs_note": (REFS.get("policy") or "")[:400] or None,
        "by_holds": dict(Counter(r["holds"] for r in rows)),
        "by_cmp": {"가능": sum(1 for r in rows if r["cmp_ok"]),
                   "애매": sum(1 for r in rows if not r["cmp_ok"])},
        "holds_order": ["종목", "비중", "페어", "노출", "없음"],
        "pr_note": "‘같은 구간 지수(PR)’는 판정용이 아니라 세상의 눈금이다. 전략과 같은 함수·같은 "
                   "월말 주기로 재 CAGR·변동성·MDD·샤프를 모두 싣는다. 다만 전략 수익은 배당을 "
                   "재투자한 총수익(TR)인데 지수는 가격지수(PR)라 배당이 빠져 있고, 2006년 이후 "
                   "그 격차가 연 2.0%p다 — 수익 쪽 비교에서 전략이 그만큼 유리해 보인다"
                   "(변동성·MDD·샤프는 이 왜곡이 훨씬 작다). "
                   "🚨 2026-08-13 부터 판정 대조군도 전부 가격지수(PR)다(사용자 결정 — 종전에는 "
                   "종목 랩만 PR, 자산 랩과 배포 원장은 SPY·NDX 총수익이라 한 화면에서 두 표기가 "
                   "갈렸다). 그래서 위 왜곡은 눈금 줄만이 아니라 **판정에도 그대로 들어간다** — "
                   "전략은 배당을 받고 대조군은 못 받는다. 실측으로 자산 랩 35종 중 13종이 그 "
                   "한 가지 때문에 CAGR 열세에서 우위로 바뀌었다. 전략이 좋아진 것이 아니다.",
        "cmp_note": "대조군이 전략과 같은 것을 목표로 할 때만 Δ샤프를 우열로 읽을 수 있다. "
                    "위험감축은 목표가 낙폭이라 상시보유와 CAGR·샤프로 겨루면 "
                    "지는 것이 정상이고, 대조군이 현금성이면 샤프 분모가 0에 가까워 Δ가 허수가 된다. "
                    "그런 전략은 따로 묶어 낙폭·위기 구간으로 본다.",
        # 🚨 2026-08-14 감사(AUDIT-2026-08-14-VOLUME §6) — 랩 전체의 생존편향 분포.
        #   왜 필요한가: 화면이 이 사실을 **규칙마다 따로만** 적고 전체로는 안 적었다.
        #   그래서 홈 각주가 "종목 전략은 오늘의 유니버스를 과거로 소급한 값입니다
        #   (생존편향 상한 연 +6.60%p)" 라고 썼는데, 그 6.60 은 tech_backtest 의
        #   surv_proxy.gap_cagr 이고 **대조군(유니버스) 자신의 편향**이지 규칙별 편향이
        #   아니다. 규칙은 그 유니버스에서 상위 10종을 고르므로 편향이 농축된다 —
        #   실측 최대 +53.79%p(x-amihud)로 그 '상한'의 8배다. 상한이 아닌 것을 상한이라
        #   적으면 읽는 사람이 자기 위험을 8분의 1로 본다.
        # ⚠ 여기서 세는 것뿐이다. 판정도 등급도 매기지 않는다(랩은 성적 문턱을 안 쓴다).
        "pit_dist": _pit_dist(),
        "rg_meta": _regime_meta(_RGM) if _RGM else None,
        "by_role": dict(Counter(r["role"] for r in rows)),
        "by_grade": dict(Counter(r["grade"] for r in rows)),
        "by_src": dict(Counter(r["src"] for r in rows)),
        "items": rows,
    }
    io.open(OUT, "w", encoding="utf-8").write(
        json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n")
    print("전략 통합 %d개 · %.0fKB" % (len(rows), os.path.getsize(OUT) / 1024))
    print("  구성:", doc["by_holds"], "· 대조군 비교", doc["by_cmp"])
    print("  성격:", doc["by_role"])
    print("  등급:", doc["by_grade"])
    print("  출처:", doc["by_src"])
    miss = [r["name"] for r in rows if r["role"] == "미분류"]
    if miss:
        print("  ⚠ 성격 미분류 %d건: %s" % (len(miss), ", ".join(m[:20] for m in miss[:6])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
