#!/usr/bin/env python3
"""
btc_scalp_backtest.py — "Sabit dolar hedefiyle çık, hemen tekrar gir" sistemini geçmiş veride test eder.

Kurgu (kullanıcının istediği):
  - Başlangıç bakiyesi BAL (130 USDT); her girişte bakiyenin tamamı teminat, pozisyon = bakiye x LEV
  - Giriş: mum kapanışında. Yön: rastgele / 1h trend yönü / 4h trend yönü
  - Çıkış: +TP_USD kâr (varsayılan 5 $) veya -SL_USD zarar (stop). "stopsuz" = likidasyona kadar
  - Çıkınca bir sonraki mumda tekrar girer
  - Maliyet: "piyasa" (giriş+çıkış %0.05 taker) veya "limit" (giriş ve hedef %0.02 maker, stop %0.05)
  - Aynı mumda hem stop hem hedef görülürse önce stop sayılır (temkinli)
  - Pozisyon büyüklüğü Binance'in en küçük emrinin (~100 USDT) altına düşerse "battı" sayılır

Kullanım: python btc_scalp_backtest.py --days 365
"""
import argparse
import bisect
import json
import os
import random
import statistics
import time

import btc_signals as bs

BAL = 130.0
TP_USD = 5.0


def trend_dirs(K, tf_K):
    st = bs.supertrend_series(tf_K)
    ct = [k["ct"] for k in tf_K]
    out = []
    for k in K:
        j = bisect.bisect_right(ct, k["ct"]) - 1
        out.append(st[j][1] if j >= 0 and st[j] else None)
    return out


def run(K, dirs, lev, sl_usd, cost, seed=None):
    """Her girişte bakiyenin tamamı teminat: pozisyon = bakiye x kaldıraç."""
    fee_in = 0.0002 if cost == "limit" else 0.0005
    fee_tp = 0.0002 if cost == "limit" else 0.0005
    fee_sl = 0.0005
    rng = random.Random(seed)
    eq, peak, dd = BAL, BAL, 0.0
    n = wins = 0
    i, pos = 0, None
    bust_t = None
    while i < len(K):
        k = K[i]
        if pos is None:
            d = dirs[i] if dirs is not None else rng.choice((1, -1))
            if d is None:
                i += 1
                continue
            notional = eq * lev
            if notional < 100:            # Binance BTCUSDT en küçük emir ~100 USDT -> battı
                bust_t = k["t"]
                break
            tp = TP_USD / notional
            sl = min(sl_usd / notional, 0.9 / lev) if sl_usd else 0.9 / lev  # stopsuz: ~likidasyon
            pos = (d, k["c"], notional, tp, sl)
            i += 1
            continue
        d, e, notional, tp, sl = pos
        adverse = (k["l"] - e) / e if d == 1 else (e - k["h"]) / e
        favor = (k["h"] - e) / e if d == 1 else (e - k["l"]) / e
        res = None
        if adverse <= -sl:
            res = -sl * notional - notional * (fee_in + fee_sl)
        elif favor >= tp:
            res = tp * notional - notional * (fee_in + fee_tp)
            wins += 1
        if res is not None:
            eq += res
            n += 1
            peak = max(peak, eq)
            dd = min(dd, eq - peak)
            pos = None
        i += 1
    open_pnl = 0.0
    if pos is not None:  # dönem sonunda açık kalan pozisyonu son fiyattan değerle (gizli zarar kalmasın)
        d, e, notional, tp, sl = pos
        open_pnl = (K[-1]["c"] - e) / e * d * notional - notional * fee_in
        eq += open_pnl
        dd = min(dd, eq - peak)
    days = (K[-1]["t"] - K[0]["t"]) / 86400_000
    return dict(n=n, win=wins / n * 100 if n else 0, eq=eq, dd=dd, per_day=n / days if days else 0, open_pnl=open_pnl,
                bust_days=(bust_t - K[0]["t"]) / 86400_000 if bust_t else None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=365)
    a = ap.parse_args()
    now = time.time() * 1000
    K = [k for k in bs.history("BTCUSDT", "5m", a.days) if k["ct"] < now]
    H1 = [k for k in bs.history("BTCUSDT", "1h", a.days + 15) if k["ct"] < now]
    H4 = [k for k in bs.history("BTCUSDT", "4h", a.days + 45) if k["ct"] < now]
    print(f"5m: {len(K)} mum, {K[0]['c']:.0f} -> {K[-1]['c']:.0f}")
    entries = {"Rastgele yön": None, "1h trend yönü": trend_dirs(K, H1), "4h trend yönü": trend_dirs(K, H4)}

    lines = [f"## 'Al 5$ kârla çık, tekrar gir' backtest — BTCUSDT 5m, son {a.days} gün",
             f"Başlangıç {BAL:.0f} USDT, her girişte bakiyenin tamamı teminat. Aynı mumda stop ve hedef varsa önce stop. "
             "Dönem sonunda açık pozisyon son fiyattan değerlenir. Rastgele yön: 10 farklı denemenin ortancası.",
             "", "| Giriş | Kaldıraç | Stop | Maliyet | İşlem | Günde | İsabet | Son bakiye | Maks. düşüş | Battı mı |",
             "|---|---|---|---|---:|---:|---:|---:|---:|---|"]
    best = []
    for ename, dirs in entries.items():
        for lev in (5, 10):
            for sl_usd in (5, 10, 3, None):
                for cost in ("piyasa", "limit"):
                    if dirs is None:
                        rs = [run(K, None, lev, sl_usd, cost, seed) for seed in range(10)]
                        r = sorted(rs, key=lambda x: x["eq"])[len(rs) // 2]
                        busts = sum(x["bust_days"] is not None for x in rs)
                        bust_txt = f"{busts}/10 denemede" if busts else "hayır"
                    else:
                        r = run(K, dirs, lev, sl_usd, cost)
                        bust_txt = f"{r['bust_days']:.0f}. günde" if r["bust_days"] is not None else "hayır"
                    stop_txt = f"-{sl_usd}$" if sl_usd else "yok (likidasyon)"
                    eq_txt = f"{r['eq']:.0f}" + (f" (açık poz. {r['open_pnl']:+.0f})" if abs(r["open_pnl"]) >= 1 else "")
                    lines.append(f"| {ename} | {lev}x | {stop_txt} | {cost} | {r['n']} | {r['per_day']:.1f} | "
                                 f"%{r['win']:.0f} | {eq_txt} | {r['dd']:.0f} | {bust_txt} |")
                    best.append((r["eq"], ename, lev, stop_txt, cost, r))
    best.sort(key=lambda x: -x[0])
    lines += ["", "### En iyi 5 varyant",
              *[f"- {b[1]}, {b[2]}x, stop {b[3]}, {b[4]}: son bakiye {b[0]:.0f} USDT, {b[5]['n']} işlem" for b in best[:5]],
              "", "Geçmiş sonuç gelecekte aynı sonucu garanti etmez."]
    text = "\n".join(lines)
    print(text)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(text + "\n")


if __name__ == "__main__":
    main()
