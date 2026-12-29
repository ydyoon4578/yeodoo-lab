# -*- coding: utf-8 -*-
"""build/refresh_members.py — 지수 편입 명단(data/members.json) 자동 갱신.

이 파일은 사이트 전체의 출발점이다. 518종목의 티커·이름·GICS 섹터·소속 지수를 담고 있고,
종목 스냅샷·신호·백테스트 유니버스가 전부 여기서 나온다. 그래서 **조용히 틀리는 것이 최악**이다
— 잘못된 명단으로 갱신되면 모든 화면이 함께 틀어지는데 아무도 알려주지 않는다.

그래서 이 스크립트는 '받아서 덮어쓰기'를 하지 않는다. 아래 관문을 전부 통과해야 쓴다.
  1) 두 소스 합의  : S&P 500은 위키백과 목록과 SSGA SPY 보유내역이 겹쳐야 한다(95% 이상).
                     ETF 보유내역은 운용사가 매일 내는 1차 자료라 위키 오타를 걸러준다.
  2) 개수 범위     : SPX 480~520 · NDX 95~105. 벗어나면 파싱이 깨진 것이다.
  3) 변동 상한     : 현재 명단 대비 편입+편출이 SPX 12·NDX 8을 넘으면 **쓰지 않고 실패**한다.
                     지수 리밸런스는 그렇게 크지 않다 — 크면 소스가 바뀐 것이다.
  4) 섹터 완전성   : 모든 종목에 GICS 11개 중 하나가 있어야 한다.

한계 — 숨기지 않고 적는다.
  · 이 명단은 **오늘 스냅샷**이다. 과거 시점의 편입 이력이 아니다. 백테스트의 생존편향은
    그대로 남아 있으며 각 결과 화면에 이미 명시돼 있다.
  · NASDAQ 100 위키 표의 분류는 GICS가 아니라 ICB다. 그래서 섹터는 S&P 500 표(GICS)에서 가져오고,
    NDX 전용 종목은 기존 명단의 섹터를 잇는다. 둘 다 없는 신규 종목이 나오면 관문 4에서 멈춘다
    — 추측해서 채우지 않는다.
  · 위키백과는 누구나 고칠 수 있다. 그래서 SPX는 ETF 보유내역과 교차 확인하고, NDX는 교차할
    1차 자료를 못 찾아 **변동 상한에만 의존한다**. 이 비대칭을 산출물에 적어 둔다.

  python build/refresh_members.py           # 관문 통과 시에만 기록
  python build/refresh_members.py --dry     # 비교만 하고 쓰지 않음
"""
from __future__ import annotations
import html as H
import io, json, os, re, sys, urllib.request, zipfile
import datetime as dt
try: sys.stdout.reconfigure(encoding="utf-8")   # Windows 콘솔(cp949)에서 ⚠·— 출력 시 UnicodeEncodeError 방지
except Exception: pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(DATA, "members.json")
UA = {"User-Agent": "Mozilla/5.0 (compatible; yeodoo-lab/1.0; ydyoon4578@users.noreply.github.com)"}

WIKI_SPX = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
WIKI_NDX = "https://en.wikipedia.org/wiki/List_of_NASDAQ-100_companies"
SPY_XLSX = ("https://www.ssga.com/us/en/intermediary/library-content/products/"
            "fund-data/etfs/us/holdings-daily-us-en-spy.xlsx")
# GICS 4단 구조(섹터 11 → 산업그룹 25 → 산업 74 → 서브산업 163). 위키백과가 코드와 함께
# 전문을 싣는다 — S&P 500 목록 표는 **섹터와 서브산업만** 주므로 그 사이 두 단을 여기서 잇는다.
# ⚠ 정본은 MSCI/S&P 라이선스라 받아올 수 없다. 이 표는 그 구조를 옮겨 적은 공개 문서이고,
#   우리는 서브산업 이름으로 조인만 한다(실측 2026-08-03: 유니버스 127개 전부 조인).
WIKI_GICS = "https://en.wikipedia.org/wiki/Global_Industry_Classification_Standard"

GICS = {"Communication Services", "Consumer Discretionary", "Consumer Staples", "Energy",
        "Financials", "Health Care", "Industrials", "Information Technology", "Materials",
        "Real Estate", "Utilities"}
LIM_SPX, LIM_NDX = (480, 520), (95, 105)
MAXCHG_SPX, MAXCHG_NDX = 12, 8
AGREE_MIN = 0.95


def get(u, timeout=60):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=timeout).read()


def wiki_rows(url):
    doc = get(url).decode("utf-8", "replace")
    out = []
    for tbl in re.findall(r'<table[^>]*class="[^"]*wikitable[^"]*"[^>]*>(.*?)</table>', doc, re.S):
        rows = []
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", tbl, re.S):
            cells = [H.unescape(re.sub(r"<[^>]+>", "", c)).strip()
                     for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
            if cells:
                rows.append(cells)
        if len(rows) > 50:
            out.append(rows)
    return out


def norm(t):
    """위키는 BRK.B, 일부 소스는 BRK-B로 쓴다. 이 저장소 표기는 점이다."""
    return t.strip().upper().replace("-", ".").replace(" ", "")


def spy_symbols():
    """SPY 보유내역 XLSX의 문자열 풀. 정확한 표 파싱 대신 '이 티커가 파일에 있는가'만 본다 —
    교차 확인에는 그걸로 충분하고, 시트 레이아웃이 바뀌어도 안 깨진다."""
    z = zipfile.ZipFile(io.BytesIO(get(SPY_XLSX)))
    name = "xl/sharedStrings.xml"
    if name not in z.namelist():
        return set()
    ss = z.read(name).decode("utf-8", "replace")
    return {norm(s) for s in re.findall(r"<t[^>]*>([^<]*)</t>", ss)
            if re.fullmatch(r"[A-Z]{1,5}(\.[A-Z])?", s.strip().upper())}


def gics_tree():
    """서브산업 이름 → {code, sector, group, industry}. 못 받으면 {} (호출부가 잡는다).

    위키백과 GICS 문서는 4단 구조 전문을 코드와 함께 싣는다(섹터 11 → 산업그룹 25 →
    산업 74 → 서브산업 163). S&P 500 목록 표는 **섹터와 서브산업만** 주므로 그 사이
    두 단을 여기서 잇는다 — 손으로 대응표를 적지 않고 공개된 구조를 그대로 읽는다.
    ⚠ rowspan 때문에 행마다 열 수가 다르다. 열 위치로 읽으면 어긋나므로 **코드 자릿수
      (2/4/6/8)로 어느 단인지 판정**한다.

    🚨 2026-08-10 — 상위 단을 '직전 값 이어쓰기'로 잡던 것을 **코드 앞자리 대조**로 바꿨다.
      이어쓰기는 표의 행 순서를 믿는데, 위키 표에서 한 행이 그 순서를 벗어나면 조용히
      엉뚱한 상위 단이 붙는다. 실제로 그랬다 — `Reinsurance`(40301050, 금융/보험)에
      **섹터 Information Technology · 그룹 Software & Services** 가 붙어 있었다.
      그 결과 EVEREST GROUP(재보험사)이 금융 섹터의 어느 그룹에도 못 들어가 홈 표의
      '그 밖' 줄로 떨어졌다. 163개 중 1개였고, 한 개짜리 오류는 눈으로 안 보인다.
      코드는 자기 자신이 계층을 말한다(앞 2자리=섹터 · 4자리=산업그룹 · 6자리=산업).
      그것을 쓰면 행 순서에 의존하지 않는다.
    """
    try:
        t = get(WIKI_GICS).decode("utf-8", "replace")
    except Exception as e:
        print("  ⚠ GICS 구조 문서 실패: %s" % e)
        return {}
    m = re.search(r"<table[^>]*>.*?</table>", t, re.S)
    if not m:
        return {}
    # ① 표에 나온 (코드 → 이름)을 자릿수별로 전부 모은다. 순서는 보지 않는다.
    nm_of = {2: {}, 4: {}, 6: {}, 8: {}}
    for tr in re.findall(r"<tr.*?</tr>", m.group(0), re.S):
        cs = [H.unescape(re.sub(r"<[^>]+>", "", c)).strip()
              for c in re.findall(r"<t[hd].*?</t[hd]>", tr, re.S)]
        if not cs or cs[0] == "Sector":
            continue
        i = 0
        while i < len(cs):
            c = cs[i]
            if re.fullmatch(r"\d{2}|\d{4}|\d{6}|\d{8}", c) and i + 1 < len(cs):
                nm_of[len(c)].setdefault(c, cs[i + 1]); i += 2
            else:
                i += 1
    # ② 서브산업마다 **자기 코드의 앞자리로** 상위 단을 찾는다. 이어쓰기를 쓰지 않는다.
    out, orphan = {}, []
    for code, sub in nm_of[8].items():
        sec, grp, ind = (nm_of[2].get(code[:2]), nm_of[4].get(code[:4]),
                         nm_of[6].get(code[:6]))
        if not (sec and grp and ind):
            orphan.append("%s %s" % (code, sub))
            continue
        out[sub] = {"code": code, "sector": sec, "group": grp, "industry": ind}
    if orphan:
        # 상위 단이 표에 없으면 **버린다.** 이어쓰기로 메우면 그게 위 사고의 원인이었다.
        print("  ⚠ 상위 단을 못 찾은 서브산업 %d개(싣지 않는다): %s"
              % (len(orphan), " · ".join(orphan[:6])))
    return out


def main() -> int:
    dry = "--dry" in sys.argv
    cur = json.load(io.open(OUT, encoding="utf-8"))
    cur_m = cur["members"]

    # ── 수집 ──────────────────────────────────────────────────────────
    spx = {}
    bad_sym = []
    for rows in wiki_rows(WIKI_SPX):
        head = [h.lower() for h in rows[0]]
        if "symbol" in head and any("gics sector" in h for h in head):
            i_t, i_n = head.index("symbol"), head.index("security")
            i_s = next(k for k, h in enumerate(head) if "gics sector" in h)
            # GICS **서브산업**(4차)도 같이 받는다(2026-08-03). 위키 S&P 500 표가 싣는 GICS 는
            # 섹터(1차)와 서브산업(4차) 둘뿐이다 — 2차(산업그룹 25)·3차(산업 74)는 없다.
            # 그 둘을 만들려면 서브산업→상위 대응표를 손으로 적어야 하는데, 그건 이 표에
            # 없는 것을 지어내는 일이라 하지 않는다. 홈의 섹터-산업 트리가 이 값을 쓴다.
            i_g = next((k for k, h in enumerate(head) if "sub-industry" in h or "sub industry" in h), None)
            for r in rows[1:]:
                if len(r) > max(i_t, i_n, i_s):
                    # 관문 0: 티커 형식. NDX 쪽에는 처음부터 있었는데 여기엔 없었다 —
                    # 위키 심볼 셀에 무엇이 들어오든 members.json → stocks.json → 화면까지
                    # 그대로 흘렀다는 뜻이다. wiki_rows 가 태그를 지운 **뒤** H.unescape 를
                    # 하므로, 엔티티로 적힌 것은 이 지점에서 태그로 되돌아온다.
                    # 아래 관문(개수·교차확인·변동)은 503종 중 한 행이 이상해도 전부 통과한다.
                    # 형식은 여기서만 막을 수 있다.
                    t = norm(r[i_t])
                    if not re.fullmatch(r"[A-Z.]{1,6}", t):
                        bad_sym.append(r[i_t][:40])
                        continue
                    spx[t] = {"name": r[i_n], "sector": r[i_s],
                              "sub": (r[i_g].strip() if i_g is not None and len(r) > i_g else "")}
            break
    ndx = {}
    for rows in wiki_rows(WIKI_NDX):
        head = [h.lower() for h in rows[0]]
        if head and head[0] in ("ticker", "symbol"):
            i_n = 1 if len(head) > 1 else 0
            for r in rows[1:]:
                if len(r) > i_n and re.fullmatch(r"[A-Z.]{1,6}", norm(r[0])):
                    ndx[norm(r[0])] = {"name": r[i_n]}
            break
    print("수집 — SPX %d · NDX %d" % (len(spx), len(ndx)))

    fail = []
    # ── 관문 0: 티커 형식 ──
    # 조용히 버리지 않는다. 원문이 오염됐거나 파싱이 깨진 것인데, 버리고 넘어가면 개수 관문이
    # 잡아 줄 만큼 크게 틀린 날에만 알려지고 한두 건은 영영 안 보인다.
    if bad_sym:
        fail.append("SPX 심볼 형식 위반 %d건: %s — 추측으로 고치지 않는다"
                    % (len(bad_sym), ", ".join(bad_sym[:5])))

    # ── 관문 2: 개수 ──
    if not (LIM_SPX[0] <= len(spx) <= LIM_SPX[1]):
        fail.append("SPX 개수 %d — 정상 범위 %s 밖(파싱이 깨졌을 가능성)" % (len(spx), LIM_SPX))
    if not (LIM_NDX[0] <= len(ndx) <= LIM_NDX[1]):
        fail.append("NDX 개수 %d — 정상 범위 %s 밖" % (len(ndx), LIM_NDX))

    # ── 관문 1: SPX 두 소스 합의 ──
    try:
        spy = spy_symbols()
        hit = len(set(spx) & spy)
        rate = hit / max(1, len(spx))
        print("교차 확인 — SPY 보유내역과 %d/%d 일치 (%.1f%%)" % (hit, len(spx), 100 * rate))
        if rate < AGREE_MIN:
            fail.append("SPX가 SPY 보유내역과 %.1f%%만 일치 — 한쪽이 틀렸다(기준 %.0f%%)"
                        % (100 * rate, 100 * AGREE_MIN))
    except Exception as e:
        fail.append("SPY 보유내역을 못 받아 교차 확인 불가: %s — 확인 없이 쓰지 않는다" % e)

    # ── 조립 ──
    # ⚠ 회사명은 **기존 것을 잇는다**. 위키는 'Apple Inc.', 기존 정본은 'APPLE INC' 꼴이라
    #   그대로 받으면 518개 이름이 한꺼번에 바뀐다 — 요청은 '자동 갱신'이지 '표기 변경'이 아니다.
    #   신규 편입 종목만 위키 이름을 쓴다. 표기를 바꿀 거면 그건 따로 결정할 일이다.
    def nm(t, wiki_name):
        old = cur_m.get(t) or {}
        return old.get("name") or wiki_name

    GT = gics_tree()
    if len(GT) < 150:
        # 163개가 정상이다. 크게 모자라면 파싱이 어긋난 것이라 그 단을 통째로 비운다 —
        # 절반만 붙은 계층은 화면에서 '그 밖'이 부푸는 것으로만 보여 알아채기 어렵다.
        print("  ⚠ GICS 구조 %d개만 파싱됐다(정상 163) — 상위 두 단을 싣지 않는다" % len(GT))
        GT = {}
    else:
        print("GICS 구조 — 서브산업 %d · 산업 %d · 산업그룹 %d"
              % (len(GT), len({v["industry"] for v in GT.values()}),
                 len({v["group"] for v in GT.values()})))

    def gics_of(sub):
        g = GT.get(sub or "")
        return {"grp": g["group"], "ind": g["industry"]} if g else {}

    new = {}
    for t, v in spx.items():
        new[t] = {"name": nm(t, v["name"]), "sector": v["sector"], "idx": ["SPX"],
                  **({"sub": v["sub"]} if v.get("sub") else {}), **gics_of(v.get("sub"))}
    for t, v in ndx.items():
        if t in new:
            new[t]["idx"] = ["NDX", "SPX"]
        else:
            # NDX 전용 — 위키 NDX 표는 ICB 분류라 GICS가 없다. 기존 명단에서 잇는다.
            old = cur_m.get(t) or {}
            # NDX 전용은 서브산업도 없다 — 기존 값이 있으면 잇고, 없으면 비운다(추측 금지).
            new[t] = {"name": nm(t, v["name"]), "sector": old.get("sector", ""), "idx": ["NDX"],
                      **({"sub": old["sub"]} if old.get("sub") else {}),
                      **gics_of(old.get("sub"))}
    name_drift = sorted(t for t in new if t in cur_m
                        and (spx.get(t) or ndx.get(t) or {}).get("name")
                        and cur_m[t].get("name") != (spx.get(t) or ndx.get(t))["name"])
    for t in new:
        new[t]["idx"] = sorted(new[t]["idx"])

    # ── 수기 GICS 산업그룹 — **빈 칸만** 메운다 ────────────────────────
    # 위키 NDX 표가 ICB 라 NDX 전용 종목은 산업그룹이 비고, 홈 표에서 '그 밖' 줄로 모였다
    # (2026-08-10 실측 15종 — ASML·ARM 포함). 그 15종의 산업그룹은 추측이라기보다 회사가
    # 무슨 사업을 하는지로 정해지는 공표된 사실인데, 기계로 확인할 무료 원천이 없다.
    # 그래서 근거와 기입일을 적은 표(build/gics_manual.json)를 두고 여기서 얹는다.
    #   🚨 원천이 이긴다. grp 이 이미 있으면 건드리지 않는다 — 위키·지수사가 나중에 GICS 를
    #     실으면 수기값은 저절로 물러난다. 그래야 두 값이 조용히 싸우지 않는다.
    #   🚨 섹터는 바꾸지 않는다. 산업그룹만 채운다.
    #   🚨 2026-12-29 — 단, NDX 신규 편입 종목은 기존 명단에 없어 섹터 자체가
    #     빈 칸이다(ANT·MDLN). 그때만 수기 표의 sector 로 빈 칸을 메운다.
    #     섹터가 이미 있으면 수기 sector 는 무시한다(원천이 이긴다).
    #   grp_src 를 남겨 화면이 '이 종목은 수기'라고 말할 수 있게 한다.
    man_used, man_stale = [], []
    try:
        _mp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gics_manual.json")
        MAN = (json.load(io.open(_mp, encoding="utf-8")) or {}).get("map") or {}
    except Exception as e:
        MAN = {}
        print("  ⚠ 수기 GICS 표를 못 읽었다: %s" % e)
    for t, mv in MAN.items():
        if t not in new:
            man_stale.append(t)                     # 유니버스에서 빠진 종목의 수기값
            continue
        if new[t].get("grp") and (new[t].get("sector") or not mv.get("sector")):
            man_stale.append(t)                     # 원천이 값을 줬다 — 수기값은 이제 불필요
            continue
        if not new[t].get("sector") and mv.get("sector"):
            new[t]["sector"] = mv["sector"]
        new[t]["grp"] = mv["grp"]
        if mv.get("ind"):
            new[t]["ind"] = mv["ind"]
        new[t]["grp_src"] = "manual"
        man_used.append(t)
    if man_used:
        print("수기 GICS 산업그룹 %d종 적용: %s" % (len(man_used), " ".join(sorted(man_used))))
    if man_stale:
        # 조용히 넘기지 않는다 — 안 쓰이는 수기값은 지워야 표가 사실로 남는다.
        print("  ⚠ 수기 표에서 이제 필요 없는 %d종(원천이 값을 주거나 유니버스에서 빠졌다): %s"
              % (len(man_stale), " ".join(sorted(man_stale))))

    # ── 관문 4: 섹터 완전성 ──
    bad = sorted(t for t, v in new.items() if v["sector"] not in GICS)
    if bad:
        fail.append("GICS 섹터가 없는 종목 %d개: %s — 추측으로 채우지 않는다"
                    % (len(bad), ", ".join(bad[:8])))

    # ── 관문 3: 변동 상한 ──
    add = sorted(set(new) - set(cur_m))
    rem = sorted(set(cur_m) - set(new))
    n_spx_chg = len([t for t in add if "SPX" in new[t]["idx"]]) + \
                len([t for t in rem if "SPX" in (cur_m[t].get("idx") or [])])
    n_ndx_chg = len([t for t in add if "NDX" in new[t]["idx"]]) + \
                len([t for t in rem if "NDX" in (cur_m[t].get("idx") or [])])
    sec_chg = sorted((t, cur_m[t]["sector"], new[t]["sector"]) for t in new
                     if t in cur_m and cur_m[t].get("sector") and cur_m[t]["sector"] != new[t]["sector"])
    print("변동 — 편입 %d %s · 편출 %d %s" % (len(add), add[:6], len(rem), rem[:6]))
    if sec_chg:
        print("섹터 재분류 %d건:" % len(sec_chg))
        for t, o_, n_ in sec_chg[:10]:
            print("   %-6s %s → %s" % (t, o_, n_))
    if name_drift:
        print("표기만 다른 이름 %d건 — 기존 표기를 유지한다(예: %s)"
              % (len(name_drift), ", ".join(name_drift[:4])))
    if n_spx_chg > MAXCHG_SPX:
        fail.append("SPX 변동 %d건 — 상한 %d 초과. 지수 리밸런스가 이렇게 크지 않다"
                    % (n_spx_chg, MAXCHG_SPX))
    if n_ndx_chg > MAXCHG_NDX:
        fail.append("NDX 변동 %d건 — 상한 %d 초과" % (n_ndx_chg, MAXCHG_NDX))

    if fail:
        print("\n❌ 관문 미통과 — 파일을 건드리지 않는다:")
        for f in fail:
            print("   ·", f)
        return 1
    if dry:
        print("\n(--dry) 관문 통과. 쓰지 않고 종료.")
        return 0

    doc = {
        "as_of_members": dt.date.today().isoformat(),
        "note": "지수 편입 명단. 출처 — S&P 500: 위키백과 목록 + SSGA SPY 보유내역 교차 확인, "
                "NASDAQ-100: 위키백과 목록. 오늘 스냅샷이며 과거 편입 이력이 아니다"
                "(백테스트의 생존편향은 각 결과 화면에 별도 명시).",
        "gates": {"spx_n": len(spx), "ndx_n": len(ndx),
                  "added": add, "removed": rem,
                  "cross_check": "SPY 보유내역 대조",
                  "sector_changed": [{"t": t, "from": a, "to": b} for t, a, b in sec_chg],
                  "name_style_kept": len(name_drift),
                  "ndx_caveat": "NASDAQ-100은 교차할 1차 자료를 못 찾아 변동 상한에만 의존한다"},
        "members": dict(sorted(new.items())),
    }
    json.dump(doc, io.open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    io.open(OUT, "a", encoding="utf-8").write("\n")
    print("\n✅ 기록 — %d종목 (SPX %d · NDX %d · 겹침 %d)"
          % (len(new), sum(1 for v in new.values() if "SPX" in v["idx"]),
             sum(1 for v in new.values() if "NDX" in v["idx"]),
             sum(1 for v in new.values() if len(v["idx"]) == 2)))
    return 0


if __name__ == "__main__":
    # 멈춤 사유를 체크런 주석으로 올린다 — 로그 본문은 로컬 PC 에서 못 받는다(build/gate.py 참조)
    import gate
    gate.run(main, "지수 편입 명단")
