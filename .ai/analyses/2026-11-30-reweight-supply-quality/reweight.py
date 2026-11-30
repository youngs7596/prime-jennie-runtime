"""수급 비중↑·품질 비중↓ 안을 @3 눈금으로 네 국면에서 재합산 (2026-11-30).

인자: CSV 폴더. scores.csv(scores.sql: 날짜별 첫 회차 유니버스 점수 + 그날 첫 게이트의
size_multiplier), prices.csv(prices.sql: 일봉 시가·고가·종가).

@3 이전(10-12 전) 행은 저장 점수의 눈금이 달라서 @3 기준으로 맞춘다.
- 모멘텀: RSI 부품(0~5)을 일봉으로 다시 계산 (10-09 recompute 와 같은 식)
- 가치: 저장값에서 52주 고점 부품(0~5)을 다시 계산해 뺀다 (PER 10 + PBR 5 = 15점)
- 수급: 5-22 이전은 20점 만점이었으므로 절반으로 줄여 10점 눈금에 맞춘다
- 섹터 모멘텀: 6월 이전엔 없으므로 중립 5점
10-12 이후는 저장값이 이미 @3 눈금이라 그대로 쓴다. 재계산 검증용으로 그 기간에도
RSI 를 다시 계산해 저장값과 대조한다.

평가: 날마다 재합산 점수 상위 N 을 새로 뽑아(이월·히스테리시스 없음) 점수일 시가 →
h 거래일째 종가 수익률을 그날 유니버스 평균과 비교한다. t 는 Newey-West(h-1).
"""

import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/youngs75/projects/prime-jennie-runtime")
from prime_jennie_runtime.slow_loop.scout.quant import _compute_rsi

D = sys.argv[1]
sc = pd.read_csv(f"{D}/scores.csv", dtype={"stock_code": str}, parse_dates=["score_date"])
px = pd.read_csv(f"{D}/prices.csv", dtype={"stock_code": str}, parse_dates=["price_date"])
px = px.sort_values(["stock_code", "price_date"])
by = {c: g.reset_index(drop=True) for c, g in px.groupby("stock_code")}


def parts(code, d, is_bull):
    g = by.get(code)
    if g is None:
        return np.nan, np.nan
    w = g[g.price_date < d].tail(150)
    closes = w.close_price.tolist()
    if len(closes) < 20:
        return np.nan, np.nan
    rsi = _compute_rsi(closes, 14)
    if rsi is None:
        r = 2.5
    elif 40 <= rsi <= 70:
        r = 5.0
    elif 70 < rsi <= 80:
        r = 5.0 if is_bull else 3.0
    elif 30 <= rsi < 40:
        r = 3.5
    elif rsi < 30:
        r = 4.0
    else:
        r = 1.0
    dd = (closes[-1] / w.high_price.max() - 1) * 100
    p52 = 1.5 if dd < -30 else 3.5 if dd < -15 else 4.0 if dd < -5 else 5.0
    return r, p52


V3_START = pd.Timestamp("2026-10-12")
sc["bull"] = sc.smul.fillna(0) >= 1.0
res = [parts(c, d, b) for c, d, b in zip(sc.stock_code, sc.score_date, sc.bull, strict=True)]
sc[["rsi_re", "w52_re"]] = res

v3 = sc.score_date >= V3_START
chk = (sc.loc[v3, "mom"] - sc.loc[v3, "rsi_re"]).round(1)
print(f"RSI 재계산 검증(@3 기간 {v3.sum()} 행): 저장값과 같음 {(chk == 0).mean():.1%}")
print(chk.value_counts().head(5).to_string())

sc["m"] = np.where(v3, sc.mom, sc.rsi_re)
sc["v"] = np.where(v3, sc.val, sc.val - sc.w52_re)
sc["s"] = np.where(sc.score_date < "2026-05-22", sc.sd / 2, sc.sd)
sc["sec"] = sc.sect.fillna(5.0)
sc = sc.dropna(subset=["m", "v"])

# @3 재현 확인: 10-12 이후 저장 총점 = 부품합 × 100/70
base = (sc.m + sc.qual + sc.v + sc.news + sc.s + sc.sec) * 100 / 70
print(
    "@3 총점 재현 최대 오차(10-12 이후):",
    round(
        float((base[sc.score_date >= V3_START] - sc.total[sc.score_date >= V3_START]).abs().max()),
        2,
    ),
)

op = px.pivot(index="price_date", columns="stock_code", values="open_price").sort_index()
cl = px.pivot(index="price_date", columns="stock_code", values="close_price").sort_index()
tdays = cl.index
pos = {d: i for i, d in enumerate(tdays)}
sc = sc[sc.score_date.isin(pos)].copy()
for h in (5, 10):
    vals = []
    for d, g in sc.groupby("score_date"):
        i = pos[d]
        if i + h - 1 >= len(tdays):
            vals.append(pd.Series(np.nan, index=g.index))
            continue
        r = cl.iloc[i + h - 1] / op.iloc[i] - 1
        rr = g.stock_code.map(r)
        vals.append(rr - rr.mean())
    sc[f"ex{h}"] = pd.concat(vals) * 100

C = {"m": 1, "qual": 1, "v": 1, "news": 1, "s": 1, "sec": 1}
VARIANTS = {
    "현행 @3": {},
    "수급×2": {"s": 2},
    "수급×3": {"s": 3},
    "품질×0.5": {"qual": 0.5},
    "품질 뺌": {"qual": 0},
    "수급×2·품질×0.5": {"s": 2, "qual": 0.5},
    "수급×3·품질×0.5": {"s": 3, "qual": 0.5},
    "수급×2·품질 뺌": {"s": 2, "qual": 0},
    "수급×3·품질 뺌": {"s": 3, "qual": 0},
    "(참고) 수급만": {"m": 0, "qual": 0, "v": 0, "news": 0, "sec": 0},
}
PERIODS = [
    ("3-18~5-21", "2026-03-18", "2026-05-21"),
    ("5-22~8-14", "2026-05-22", "2026-08-14"),
    ("8-15~10-09", "2026-08-15", "2026-10-09"),
    ("10-12~ @3", "2026-10-12", "2026-12-31"),
]


def nw_t(x, lag):
    x = x[~np.isnan(x)]
    n = len(x)
    e = x - x.mean()
    v = e @ e / n
    for k in range(1, lag + 1):
        v += 2 * (1 - k / (lag + 1)) * (e[k:] @ e[:-k]) / n
    return x.mean() / np.sqrt(v / n)


def run(h, topn):
    print(f"\n상위 {topn} 의 T+{h} 유니버스 대비 %p (t, 날짜 수) — 날마다 새로 뽑음")
    print(f"{'안':18s}" + "".join(f"{p:>22s}" for p, _, _ in PERIODS))
    rows = {}
    for name, w in VARIANTS.items():
        ww = {**C, **w}
        sc["_s"] = sum(ww[k] * sc[k] for k in C)
        line = f"{name:18s}"
        rows[name] = []
        for _, a, b in PERIODS:
            sub = sc[(sc.score_date >= a) & (sc.score_date <= b)]
            daily = []
            for _, g in sub.groupby("score_date"):
                top = g.nlargest(topn, "_s")[f"ex{h}"].dropna()
                if len(top) >= topn // 2:
                    daily.append(top.mean())
            daily = np.array(daily)
            rows[name].append(daily.mean())
            line += f"  {daily.mean():+6.2f} (t{nw_t(daily, h - 1):+5.1f},{len(daily):3d})"
        print(line)
    return rows


r5 = run(5, 20)
run(5, 15)
run(10, 20)

print("\n현행 대비 차이 (상위 20, T+5) — 네 국면 모두 양수인 안에 ✓")
cur = r5["현행 @3"]
for name, v in r5.items():
    d = [x - c for x, c in zip(v, cur, strict=True)]
    ok = "✓" if all(x > 0 for x in d) and name != "현행 @3" else ""
    print(f"{name:18s}" + "".join(f"{x:+8.2f}" for x in d) + f"  {ok}")

# 부품별 유니버스 순위상관 (T+5), 국면별
print("\n부품별 유니버스 순위상관 T+5 (날짜 평균, t)")
print(f"{'부품':8s}" + "".join(f"{p:>18s}" for p, _, _ in PERIODS))
for k in ["m", "qual", "v", "news", "s", "sec"]:
    line = f"{k:8s}"
    for _, a, b in PERIODS:
        sub = sc[(sc.score_date >= a) & (sc.score_date <= b)]
        ics = []
        for _, g in sub.groupby("score_date"):
            g = g.dropna(subset=["ex5"])
            if len(g) > 30:
                ics.append(g[k].rank().corr(g.ex5.rank()))
        ics = np.array(ics)
        line += f"   {ics.mean():+.3f} (t{nw_t(ics, 4):+4.1f})"
    print(line)


# 현행과의 일별 차이(같은 날 짝지음) — 109일(3-18~10-09) 묶음과 @3 기간, NW t
def daily_top(w, h, topn):
    ww = {**C, **w}
    s = sum(ww[k] * sc[k] for k in C)
    out = {}
    for d, g in sc.assign(_s=s).groupby("score_date"):
        top = g.nlargest(topn, "_s")[f"ex{h}"].dropna()
        if len(top) >= topn // 2:
            out[d] = top.mean()
    return pd.Series(out)


print("\n현행 대비 일별 차이 평균 %p (NW t) — [109일 3-18~10-09] / [@3 10-12~]")
for h, topn in [(5, 20), (5, 15), (10, 20)]:
    print(f"-- 상위 {topn}, T+{h}")
    cur_s = daily_top({}, h, topn)
    for name, w in VARIANTS.items():
        if not w:
            continue
        dd = (daily_top(w, h, topn) - cur_s).dropna()
        a = dd[dd.index < V3_START].to_numpy()
        b = dd[dd.index >= V3_START].to_numpy()
        print(
            f"   {name:18s} {a.mean():+6.2f} (t{nw_t(a, h - 1):+5.1f}, {len(a)})"
            f"   {b.mean():+6.2f} (t{nw_t(b, h - 1):+5.1f}, {len(b)})"
        )
