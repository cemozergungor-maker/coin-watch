#!/usr/bin/env python3
"""
btc_bb_1usd.py — Bollinger konumuna göre long/short, +1 $ kârda çık (kullanıcı fikri v3).

Kural: alt banda dokundu -> LONG, üst banda dokundu -> SHORT (bantlar önceki kapanmış mumdan).
Çıkış: +1 $ net hedef (brüt hedef komisyonu da karşılayacak şekilde) veya stop. Sonra yeni temas beklenir.
130 USDT, her girişte bakiyenin tamamı teminat. 1m / 5m / 15m, iki ayrı yıl.
Maliyet:
  "piyasa": giriş ve çıkış taker %0.05
  "limit" : giriş bantta limit (maker %0.02), hedef limit (maker %0.02), stop taker %0.05
Aynı mumda stop ve hedef görülürse önce stop. Bakiye %90 kaybedilirse "battı".
"""
import os
import time

import btc_signals as bs
from btc_bb_backtest import bands

BAL, NET_TP = 130.0, 1.0
DAY = 86400_000


def run(K, B, lev, sl_usd, cost):
    fe = 0.0002 if cost == "limit" else 0.0005
    fx_tp = 0.0002 if cost == "limit" else 0.0005
    fx_sl = 0.0005
    eq, n, wins, pos = BAL, 0, 0, None
    for i in range(1, len(K)):
        if B[i - 1] is None:
            continue
        lo, _, up = B[i - 1]
        k = K[i]
        if pos:
            d, e, notional, tp, sl = pos
            adv = (k["l"] - e) / e if d == 1 else (e - k["h"]) / e
            fav = (k["h"] - e) / e if d == 1 else (e - k["l"]) / e
            if adv <= -sl:
                eq += -sl * notional - notional * (fe + fx_sl)
                n += 1
                pos = None
            elif fav >= tp:
                eq += tp * notional - notional * (fe + fx_tp)
                n += 1
                wins += 1
                pos = None
            if eq <= BAL * 0.1:
                return dict(n=n, eq=max(eq, 0), win=wins / n * 100 if n else 0, bust=True)
            if pos:
                continue
        tl, tu = k["l"] <= lo, k["h"] >= up
        if tl == tu:
            continue
        d = 1 if tl else -1
        px = (lo if tl else up) if cost == "limit" else k["c"]
        notional = eq * lev
        tp = (NET_TP / notional) + fe + fx_tp          # 1 $ NET kalsın diye komisyon kadar ileri
        sl = min(sl_usd / notional, 0.9 / lev)
        pos = (d, px, notional, tp, sl)
    return dict(n=n, eq=eq, win=wins / n * 100 if n else 0, bust=eq <= BAL * 0.1)


def main():
    now = time.time() * 1000
    periods = [("Son 1 yıl", now - 365 * DAY, now), ("1-2 yıl önce", now - 730 * DAY, now - 365 * DAY)]
    lines = ["## Bollinger + 1 $ net kâr hedefi — BTCUSDT", "",
             "Alt bantta long, üst bantta short, +1 $ NET kârda çık. Her yıl 130 USDT ile ayrı başlar.",
             "Hücre: yıl sonu bakiye (işlem sayısı, isabet). 💀 = hesap bitti.", ""]
    best = []
    for tf in ("1m", "5m", "15m"):
        K = [k for k in bs.history("BTCUSDT", tf, 730 + 2) if k["ct"] < now]
        B = bands(K)
        print(f"{tf}: {len(K)} mum")
        sl_idx = []
        for _, t0, t1 in periods:
            idx = [i for i, k in enumerate(K) if t0 <= k["t"] < t1]
            sl_idx.append((max(idx[0] - 30, 0), idx[-1] + 1))
        lines += [f"### {tf}", "", "| Stop | Kaldıraç | Emir | Son 1 yıl | 1-2 yıl önce | İşlem/gün |",
                  "|---|---|---|---:|---:|---:|"]
        for sl_usd in (1, 2, 5):
            for lev in (5, 10):
                for cost in ("piyasa", "limit"):
                    cells, per_day, tot = [], 0.0, 0.0
                    for (a, b), (_, t0, t1) in zip(sl_idx, periods):
                        r = run(K[a:b], B[a:b], lev, sl_usd, cost)
                        cells.append(("💀 " if r["bust"] else "") + f"{r['eq']:.0f} ({r['n']}, %{r['win']:.0f})")
                        per_day = max(per_day, r["n"] / 365)
                        tot += r["eq"]
                    best.append((tot, tf, sl_usd, lev, cost, cells))
                    lines.append(f"| -{sl_usd}$ | {lev}x | {cost} | {cells[0]} | {cells[1]} | {per_day:.1f} |")
        lines.append("")
    best.sort(key=lambda x: -x[0])
    winners = [b for b in best if all(not c.startswith("💀") and float(c.split(" ")[0]) > BAL for c in b[5])]
    lines += ["## En iyi 5", ""] + [f"- {b[1]}, stop -{b[2]}$, {b[3]}x, {b[4]}: {' / '.join(b[5])}" for b in best[:5]]
    lines += ["", f"İki yılda da kârla biten: {len(winners)} / {len(best)}", "",
              "Geçmiş sonuç gelecekte aynı sonucu garanti etmez."]
    text = "\n".join(lines)
    print(text)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(text + "\n")


if __name__ == "__main__":
    main()
