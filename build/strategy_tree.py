# -*- coding: utf-8 -*-
"""완성 전략 나무 자료 (2026-12-07 신설) → data/strategy_tree.json

  python build/strategy_tree.py

1) series: 완성 전략마다 월 초과수익(전략 100% 기준, %, 지수 대비). strategies.html 의 «전략 결합 나무»가
   고른 전략을 같은 위험 또는 같은 금액으로 섞어 결합 성과를 브라우저에서 바로 계산한다.
   원천: sgc_track · sbc_track · sbc_track_spx(monthly.ex) · tilt_bt + strat_track(잔고 일수 + 무형, R&D) · rrot(fund − bench)
2) trees: 전략마다 데이터 → 계산 → 결과 흐름(층 목록). 글은 이 파일이 정본. 페이지 설명서(strategy_guide.py)가 그린다.
"""
import io, json, os, sys

try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DD = os.path.join(ROOT, "data")
L = lambda f: json.load(io.open(os.path.join(DD, f), encoding="utf-8"))


def n(t, d="", p=None, k="step"):
    return {"t": t, "d": d, "p": p or [], "k": k}


# 층마다 노드 목록. p = 바로 위 층 노드 번호. k = data(데이터) · step(계산) · out(결과)
TREES = {
    "sgc": [
        [n("S&P 500 구성 종목", "판단 월말", k="data"), n("SEC 재무 공시", "자산, 투자, 영업현금", k="data"), n("주가, 시가총액", k="data"),
         n("실질금리 DFII10", "FRED", k="data"), n("S&P 500 TR", k="data")],
        [n("E 점수", "토빈 q, 현금 영업수익성, 투자 변화", [0, 1, 2]), n("V 점수", "B/P, E/P, S/P 순위 평균", [0, 1, 2]),
         n("금리 신호", "3개월 +0.20%p 이상", [3]), n("추세 신호", "TR < 12개월 평균", [4])],
        [n("E 묶음", "점수 상위 40종목", [0]), n("V 묶음", "점수 상위 40종목", [1]), n("E, V 섞는 몫", "평소 E 100, 금리 50/50, 금리+추세 V 100", [2, 3])],
        [n("비중", "묶음 안 시가총액 가중, 10% 상한", [0, 1, 2])],
        [n("결과", "월말 판단, 다음 날 체결", [0], k="out")]],
    "sgc_ndx": [
        [n("나스닥 100 구성 종목", "판단 월말", k="data"), n("기대성장 점수", "S&P 500 판과 같은 점수", k="data"), n("S&P 팩터", "B/P, E/P, S/P", k="data"),
         n("실질금리 DFII10", "FRED", k="data"), n("나스닥 100", "QQQ 수정 종가", k="data")],
        [n("E 점수", "섹터 안 z, 금융 제외", [0, 1]), n("V 점수", "1~99% 절단 z 평균", [0, 2]), n("금리 신호", "3개월 +0.20%p 이상", [3]), n("추세 신호", "12개월 평균 아래", [4])],
        [n("E 묶음", "상위 40종목, 분기 교체", [0]), n("V 묶음", "상위 40종목", [1]), n("E, V 섞는 몫", "평소 E 100, 금리 50/50, 금리+추세 V 100", [2, 3])],
        [n("비중", "시가총액 가중, 20% 상한", [0, 1, 2])],
        [n("결과", k="out", p=[0])]],
    "sbc_spx": [
        [n("S&P 500 구성, 지수 비중", "비공개 DB, 판단일", k="data"), n("주식 보상 비용", "SEC 10-K 처음 공시", k="data"),
         n("회계연도 초 발행 주식 수", "SEC, 종류주는 10-K 표지 합", k="data"), n("회계연도 말 종가 4개", "Yahoo", k="data")],
        [n("발행 비율 O", "보상 비용 ÷ (주식 수 × 4년 평균 주가)", [1, 2, 3])],
        [n("선정", "O 상위 50종목", [0])],
        [n("비중", "지수 비중 × 2p, 10% 상한", [0])],
        [n("매매", "매달 50종목 전부 맞춤, 비용 없음", [0])],
        [n("결과", k="out", p=[0])]],
    "sbc_ndx": [
        [n("나스닥 100 구성, 지수 비중", "비공개 DB, 판단일", k="data"), n("주식 보상 비용", "SEC 10-K 처음 공시", k="data"),
         n("회계연도 초 발행 주식 수", "SEC, 종류주는 10-K 표지 합", k="data"), n("회계연도 말 종가 4개", "Yahoo", k="data")],
        [n("발행 비율 O", "보상 비용 ÷ (주식 수 × 4년 평균 주가)", [1, 2, 3])],
        [n("선정", "O 상위 50종목", [0])],
        [n("비중", "지수 비중(시가총액) 그대로, 한 회사 10% 상한", [0])],
        [n("매매", "매달 50종목 전부 맞춤, 비용 없음", [0])],
        [n("결과", k="out", p=[0])]],
    "dtck": [
        [n("지수 구성, 지수 비중", "판단일", k="data"), n("공매도 잔고", "FINRA, 정산일 + 9일", k="data"), n("거래량", "최근 60거래일", k="data"),
         n("R&D, 판관비", "SEC 10-K 연간", k="data"), n("GICS 섹터", k="data")],
        [n("잔고 일수", "잔고 ÷ 평균 거래량, 섹터 안 순위", [1, 2, 4]), n("무형자산 몫", "(지식 + 0.3 × 조직 자본) ÷ 시총, 섹터 안 순위", [3, 4])],
        [n("잔고 일수 기울임", "섹터 중립, 능동 10%", [0]), n("무형 기울임", "섹터 중립, 능동 10%", [1])],
        [n("합치기", "지수 + 잔고 일수 + 0.5 × 무형", [0, 1])],
        [n("결과", k="out", p=[0])]],
    "rd": [
        [n("S&P 500 구성, 지수 비중", "판단일", k="data"), n("R&D 지출", "SEC 10-K 최근 5년", k="data"), n("총자산", "SEC", k="data"), n("GICS 섹터", k="data")],
        [n("R&D 자본", "5년 R&D 20%씩 상각 합 ÷ 총자산", [1, 2])],
        [n("점수", "섹터 안 순위", [0])],
        [n("기울임", "섹터 중립, 능동 10%", [0])],
        [n("결과", k="out", p=[0])]],
    "rrot": [
        [n("지수 구성 종목", "판단 월말", k="data"), n("S&P 스타일 팩터", "가치, 성장 재료", k="data"),
         n("실질금리 DFII10", "FRED", k="data"), n("신용 스프레드 BAA10Y", "FRED", k="data")],
        [n("가치 점수", "BP, EP, SP, FCFP, GPA z 평균", [0, 1]), n("성장 점수", "3년 매출 성장, 3년 EPS 변화, 12개월 모멘텀 z 평균", [0, 1]), n("국면", "DFII10 3개월 ±0.20%p, 신용 스프레드 확인", [2, 3])],
        [n("가치 30종목", "시총 가중, 10% 상한", [0]), n("성장 30종목", "시총 가중, 10% 상한", [1]), n("고르기", "오르면 가치, 내리면 성장, 사이면 지수", [2])],
        [n("이번 달 보유", "1% 미만 빼고 다시 나눔", [0, 1, 2])],
        [n("결과", k="out", p=[0])]],
}

NAMES = {  # 결합 나무에 쓰는 전략 단위(지수별)
    "SPX": [("sgc", "성장 전환", "sgc.html", "sgc"), ("sbc_spx", "주식 보상", "sbc.html#spx", "sbc_spx"),
            ("spx_dtck", "잔고 일수 + 무형", "dtck.html", "dtck"), ("spx_rd", "R&D 자본", "rd.html", "rd"),
            ("rrot_spx", "실질금리 성장/가치", "rrot.html#u=spx", "rrot")],
    "NDX": [("sbc_ndx", "주식 보상", "sbc.html#ndx", "sbc_ndx"), ("ndx_dtck", "잔고 일수 + 무형", "dtck.html", "dtck"),
            ("rrot_ndx", "실질금리 성장/가치", "rrot.html#u=ndx", "rrot")],
}


def series():
    S = {}
    for f, k in (("sgc_track.json", "sgc"), ("sbc_track.json", "sbc_ndx"), ("sbc_track_spx.json", "sbc_spx")):
        S[k] = {r["m"]: round(r["fund"] - r["bench"], 4) for r in L(f)["monthly"] if r.get("fund") is not None}
    tb = L("tilt_bt.json")["s"]; st = {x["id"]: x for x in L("strat_track.json").get("strats", [])}
    for k in ("spx_dtck", "ndx_dtck", "spx_rd"):
        m = {r["m"]: round(r["ex"], 4) for r in tb.get(k, [])}
        for r in (st.get(k) or {}).get("hist", []): m[r["m"]] = round(r["fund"] - r["bench"], 4)
        S[k] = m
    rr = L("rrot.json")
    for u in ("SPX", "NDX"):
        S["rrot_" + u.lower()] = {r["m"]: round(r["fund"] - r["bench"], 4) for r in rr[u]["rows"] if r["m"] >= "2020-09"}   # 2026-12-08 rrot 성과 기간 = 2020-09 부터
    # 최근 120개월만
    return {k: dict(sorted(v.items())[-120:]) for k, v in S.items()}


def main():
    S = series()
    out = {"note": "월 초과수익 = 전략 100% 월 수익 − 지수 월 수익(%), 최근 120개월. 결합은 브라우저에서 계산. build/strategy_tree.py 생성",
           "univ": {u: [{"id": i, "name": nm, "file": f, "tree": t, "n": len(S[i]), "from": min(S[i]), "to": max(S[i])} for i, nm, f, t in v]
                    for u, v in NAMES.items()},
           "series": S, "trees": TREES}
    io.open(os.path.join(DD, "strategy_tree.json"), "w", encoding="utf-8", newline="\n").write(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    for u, v in out["univ"].items():
        print(u, [(x["id"], x["n"], x["from"], x["to"]) for x in v])


if __name__ == "__main__":
    main()
