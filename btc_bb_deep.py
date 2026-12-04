#!/usr/bin/env python3
"""
btc_bb_deep.py — Bollinger "15m, ADX<20, 5$ hedef, stopsuz" varyantının stres testi.

Stopsuz sistemler %100 isabet gösterip zararı açık pozisyonda saklayabilir. Bu script:
  - Her işlemin en derin açık zararını (MAE) bakiyeye oranla ölçer
  - En uzun tutma süresini ölçer
  - Likidasyona ne kadar yaklaşıldığını sayar
  - Aynı kuralı farklı yıllarda (son 1, 2, 3 yıl ayrı ayrı) çalıştırır
  - Kaldıraç 3x / 5x ve likidasyon eşiği varyantları
"""
import os
import time

import btc_signals as bs
from btc_bb_backtest import bands, signals

BAL, TP_USD = 130.0, 5.0


def run(K, sig, lev, fee_in=0.0005, fee_out=0.0005, liq=None):
    liq = liq if liq is not None else 0.98 / lev   # izole marjin, ~%0.4 bakım marjı
    eq = BAL
    n = 0
    pos = None
    worst_mae_eq = 0.0      # en derin açık zarar / o anki bakiye
    max_hold_h = 0.0
    near = 0                # açık zararın bakiyenin %50'sini geçtiği işlem sayısı
    liqs = 0
    eq_min = BAL
    for i, k in enumerate(K):
        if pos:
            d, e, notional, tp, i0, mae = pos
            if i > i0:
                adverse = (k["l"] - e) / e if d == 1 else (e - k["h"]) / e
                favor = (k["h"] - e) / e if d == 1 else (e - k["l"]) / e
                mae = min(mae, adverse)
                if adverse <= -liq:              # likidasyon: teminat gider
                    eq -= notional / lev
                    liqs += 1
                    n += 1
                    pos = None
                elif favor >= tp:
                    eq += tp * notional - notional * (fee_in + fee_out)
                    n += 1
                    hold = (k["t"] - K[i0]["t"]) / 3600_000
                    max_hold_h = max(max_hold_h, hold)
                    m = -mae * lev
                    worst_mae_eq = max(worst_mae_eq, m)
                    near += m >= 0.5
                    pos = None
                else:
                    pos = (d, e, notional, tp, i0, mae)
            eq_min = min(eq_min, eq)
        if pos is None and sig[i]:
            notional = eq * lev
            if notional < 100:
                break
            pos = (sig[i], k["c"], notional, TP_USD / notional, i, 0.0)
    open_txt = ""
    if pos:
        d, e, notional, tp, i0, mae = pos
        unreal = (K[-1]["c"] - e) / e * d * notional
        open_txt = f"açık pozisyon {unreal:+.0f}$ ({(K[-1]['t'] - K[i0]['t']) / 3600_000:.0f} saattir)"
        eq += unreal
    return dict(n=n, eq=eq, worst=worst_mae_eq * 100, hold=max_hold_h, near=near, liqs=liqs, open=open_txt)


def main():
    now = time.time() * 1000
    K = [k for k in bs.history("BTCUSDT", "15m", 3 * 365 + 10) if k["ct"] < now]
    B = bands(K)
    adx = bs.adx_series(K)
    sig = signals(K, B, adx, 20)
    lines = ["## Stres testi — Bollinger 15m, ADX<20, 5$ hedef, STOPSUZ", "",
             "En derin açık zarar: bir işlem açıkken bakiyenin yüzde kaçı eksiye düştü (sonradan kâra dönse bile).", "",
             "| Dönem | BTC değişimi | Kaldıraç | İşlem | Son bakiye | Likidasyon | En derin açık zarar | Bakiyenin %50+ eksiye düştüğü işlem | En uzun bekleme | Dönem sonu |",
             "|---|---:|---|---:|---:|---:|---:|---:|---:|---|"]
    day = 86400_000
    periods = [("Son 1 yıl", now - 365 * day, now), ("1-2 yıl önce", now - 730 * day, now - 365 * day),
               ("2-3 yıl önce", now - 1095 * day, now - 730 * day)]
    for name, t0, t1 in periods:
        idx = [i for i, k in enumerate(K) if t0 <= k["t"] < t1]
        if not idx:
            continue
        a, b = idx[0], idx[-1] + 1
        Ks, ss = K[a:b], sig[a:b]
        chg = (Ks[-1]["c"] / Ks[0]["c"] - 1) * 100
        for lev in (3, 5):
            r = run(Ks, ss, lev)
            lines.append(f"| {name} | {chg:+.0f}% | {lev}x | {r['n']} | {r['eq']:.0f} | {r['liqs']} | %{r['worst']:.0f} | "
                         f"{r['near']} | {r['hold']:.0f} saat | {r['open'] or '-'} |")
    lines += ["", "Geçmiş sonuç gelecekte aynı sonucu garanti etmez."]
    text = "\n".join(lines)
    print(text)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(text + "\n")


if __name__ == "__main__":
    main()
