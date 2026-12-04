#!/usr/bin/env python3
"""
btc_bb2_backtest.py — "Bantlar arası gidip gel" Bollinger sistemi (kullanıcı kuralı v2):
  Alt banda dokundu -> LONG aç. Üst banda dokundu -> LONG'u kapat, SHORT aç.
  Alt banda dokundu -> SHORT'u kapat, LONG aç. (Sürekli piyasada.)

Gerçekçilik:
  - Bantlar bir önceki kapanmış mumdan hesaplanır (geleceği görmez).
  - "limit": emir bant seviyesinde bekler, dokununca o fiyattan dolar (maker %0.02).
    "piyasa": dokunuş mumun kapanışında piyasa emriyle (taker %0.05).
  - Aynı mumda iki banda birden dokunursa yeni pozisyon açılmaz.
  - Stop (varsa) piyasa emri; aynı mumda stop ve bant görülürse önce stop.
  - Likidasyon: izole marjin, ~%98/kaldıraç ters harekette teminat gider.
  - 3 ayrı yıl (son 1 yıl, 1-2 yıl önce, 2-3 yıl önce) ayrı ayrı, her biri 130 USDT ile başlar.
"""
import os
import time

import btc_signals as bs
from btc_bb_backtest import bands

BAL = 130.0
DAY = 86400_000


def run(K, B, adx, lev, stop_pct, fill, adx_max):
    fee_e = 0.0002 if fill == "limit" else 0.0005
    fee_s = 0.0005
    eq = BAL
    pos = None            # (yön, giriş, notional, en kötü)
    n = wins = 0
    worst = 0.0
    liq = 0.98 / lev

    def close(px, fee_out):
        nonlocal eq, pos, n, wins, worst
        d, e, notional, w = pos
        pnl = (px - e) / e * d * notional - notional * (fee_e + fee_out)
        eq += pnl
        n += 1
        wins += pnl > 0
        worst = max(worst, w)
        pos = None

    for i in range(1, len(K)):
        if B[i - 1] is None:
            continue
        lo, mid, up = B[i - 1]
        k = K[i]
        tl, tu = k["l"] <= lo, k["h"] >= up
        if pos:
            d, e, notional, w = pos
            adv = (k["l"] - e) / e if d == 1 else (e - k["h"]) / e
            w = max(w, -adv * lev)
            pos = (d, e, notional, w)
            if adv <= -liq:
                eq -= notional / lev
                n += 1
                worst = max(worst, 1.0)
                pos = None
            elif stop_pct and adv <= -stop_pct:
                close(e * (1 - d * stop_pct), fee_s)
            elif d == 1 and tu:
                close(up if fill == "limit" else k["c"], fee_e)
            elif d == -1 and tl:
                close(lo if fill == "limit" else k["c"], fee_e)
        if eq <= BAL * 0.1:
            return dict(n=n, eq=max(eq, 0), win=wins / n * 100 if n else 0, worst=worst, bust=True)
        if pos is None and tl != tu:
            if adx_max and (adx[i - 1] is None or adx[i - 1] >= adx_max):
                continue
            d = 1 if tl else -1
            px = (lo if tl else up) if fill == "limit" else k["c"]
            pos = (d, px, eq * lev, 0.0)
    if pos:
        d, e, notional, w = pos
        eq += (K[-1]["c"] - e) / e * d * notional - notional * fee_e
        worst = max(worst, w)
    return dict(n=n, eq=eq, win=wins / n * 100 if n else 0, worst=worst, bust=eq <= BAL * 0.1)


def main():
    now = time.time() * 1000
    periods = [("Son 1 yıl", now - 365 * DAY, now), ("1-2 yıl önce", now - 730 * DAY, now - 365 * DAY),
               ("2-3 yıl önce", now - 1095 * DAY, now - 730 * DAY)]
    lines = ["## Bollinger 'alt bantta long, üst bantta short' — 3 ayrı yıl", "",
             "Her yıl 130 USDT ile ayrı başlar. Hücre: yıl sonu bakiye (işlem sayısı). 💀 = hesap bitti (%90+ kayıp).", ""]
    summary = []
    for tf in ("5m", "15m", "1h", "4h"):
        K_all = [k for k in bs.history("BTCUSDT", tf, 1095 + 30) if k["ct"] < now]
        B_all = bands(K_all)
        A_all = bs.adx_series(K_all)
        print(f"{tf}: {len(K_all)} mum")
        slices = []
        for pname, t0, t1 in periods:
            idx = [i for i, k in enumerate(K_all) if t0 <= k["t"] < t1]
            slices.append((max(idx[0] - 60, 0), idx[-1] + 1))
        lines += [f"### {tf}", "", "| Filtre | Stop | Emir | Kaldıraç | Son 1 yıl | 1-2 yıl önce | 2-3 yıl önce | 3 yılda da kâr? | En derin açık zarar |",
                  "|---|---|---|---|---:|---:|---:|---|---:|"]
        for fname, amax in (("yok", None), ("ADX<20", 20)):
            for stop in (None, 0.02, 0.04):
                for fill in ("limit", "piyasa"):
                    for lev in (1, 3, 5):
                        cells, ok, worst = [], True, 0.0
                        for a, b in slices:
                            r = run(K_all[a:b], B_all[a:b], A_all[a:b], lev, stop, fill, amax)
                            cells.append(("💀 " if r["bust"] else "") + f"{r['eq']:.0f} ({r['n']})")
                            ok &= r["eq"] > BAL
                            worst = max(worst, r["worst"])
                        st = f"%{stop * 100:.0f}" if stop else "yok"
                        lines.append(f"| {fname} | {st} | {fill} | {lev}x | {' | '.join(cells)} | "
                                     f"{'✅' if ok else '–'} | %{min(worst, 1) * 100:.0f} |")
                        if ok:
                            summary.append(f"- {tf}, filtre {fname}, stop {st}, {fill}, {lev}x: {', '.join(cells)}")
        lines.append("")
    lines += ["## 3 yılın hepsinde kârla biten kombinasyonlar", ""] + (summary or ["- Yok"]) + \
             ["", "Geçmiş sonuç gelecekte aynı sonucu garanti etmez."]
    text = "\n".join(lines)
    print(text)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(text + "\n")


if __name__ == "__main__":
    main()
