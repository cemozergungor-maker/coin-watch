#!/usr/bin/env python3
"""
btc_bb_backtest.py — Kullanıcının Bollinger bandı kurallarını geçmiş BTCUSDT verisinde test eder.

Bollinger (20, 2), sadece kapanmış mumlarla:
  1) Alt banda İKİNCİ kez değme (orta banda dönmeden, ayrı iki temas)  -> LONG
  2) Alt banttan gelip orta banda değme                               -> SHORT
  3) Orta banttan gelip üst banda değme                               -> SHORT
  4) Üst banttan gelip orta banda değme                               -> LONG

Çıkış modları:
  - "5$ hedef":   +5 $ kârda çık (veya stopta), sonra yeni sinyal bekle
  - "ters sinyal": ters yönlü sinyalde çık ve ters yöne dön (veya stopta)
Filtre: yok / ADX(14) < 20 (sadece yatay piyasada işlem)

130 USDT, her girişte bakiyenin tamamı teminat, kaldıraç 5x (en iyiler 10x ile de).
Maliyet: piyasa emri %0.05 + %0.05 (limit varyantı: giriş/hedef %0.02, stop %0.05).
Aynı mumda stop ve hedef görülürse önce stop. Dönem sonunda açık pozisyon son fiyattan değerlenir.
"""
import argparse
import math
import os
import time

import btc_signals as bs

BAL = 130.0
TP_USD = 5.0


def bands(K, n=20, k=2.0):
    out = [None] * len(K)
    s = s2 = 0.0
    c = [x["c"] for x in K]
    for i, v in enumerate(c):
        s += v
        s2 += v * v
        if i >= n:
            s -= c[i - n]
            s2 -= c[i - n] ** 2
        if i >= n - 1:
            m = s / n
            sd = math.sqrt(max(s2 / n - m * m, 0))
            out[i] = (m - k * sd, m, m + k * sd)
    return out


def signals(K, B, adx=None, adx_max=None):
    """Her mum için +1 (LONG), -1 (SHORT) veya 0."""
    sig = [0] * len(K)
    last = None          # son temas: 'L' alt bant, 'M' orta bant, 'U' üst bant
    lower_eps = 0
    prev_low_touch = prev_up_touch = False
    for i in range(1, len(K)):
        if B[i] is None or B[i - 1] is None:
            continue
        lo, mid, up = B[i]
        k, pc = K[i], K[i - 1]["c"]
        s = 0
        low_touch, up_touch = k["l"] <= lo, k["h"] >= up
        mid_from_below = pc < B[i - 1][1] and k["h"] >= mid
        mid_from_above = pc > B[i - 1][1] and k["l"] <= mid
        if low_touch and not prev_low_touch:           # yeni alt bant teması
            lower_eps += 1
            if lower_eps == 2:
                s = 1                                   # kural 1
            last = 'L'
        elif mid_from_below and last == 'L':
            s = -1                                      # kural 2
            last, lower_eps = 'M', 0
        elif up_touch and not prev_up_touch and last == 'M':
            s = -1                                      # kural 3
            last = 'U'
        elif mid_from_above and last == 'U':
            s = 1                                       # kural 4
            last, lower_eps = 'M', 0
        elif up_touch:
            last = 'U'
        elif mid_from_below or mid_from_above:
            last, lower_eps = 'M', 0
        prev_low_touch, prev_up_touch = low_touch, up_touch
        if s and adx_max and (adx[i] is None or adx[i] >= adx_max):
            s = 0
        sig[i] = s
    return sig


def run(K, sig, lev, sl_usd, cost, mode):
    fee_in = 0.0002 if cost == "limit" else 0.0005
    fee_tp = 0.0002 if cost == "limit" else 0.0005
    fee_x, fee_sl = 0.0005, 0.0005
    eq, peak, dd = BAL, BAL, 0.0
    n = wins = 0
    pos = None
    bust_t = None

    def close(pnl_pct, notional, fee_out):
        nonlocal eq, n, wins, peak, dd
        r = pnl_pct * notional - notional * (fee_in + fee_out)
        eq += r
        n += 1
        wins += r > 0
        peak = max(peak, eq)
        dd = min(dd, eq - peak)

    for i in range(len(K)):
        k = K[i]
        if pos:
            d, e, notional, tp, sl, i0 = pos
            if i > i0:
                adverse = (k["l"] - e) / e if d == 1 else (e - k["h"]) / e
                favor = (k["h"] - e) / e if d == 1 else (e - k["l"]) / e
                if adverse <= -sl:
                    close(-sl, notional, fee_sl)
                    pos = None
                elif mode == "5$ hedef" and favor >= tp:
                    close(tp, notional, fee_tp)
                    pos = None
                elif mode == "ters sinyal" and sig[i] == -d:
                    close((k["c"] - e) / e * d, notional, fee_x)
                    pos = None
        if pos is None and sig[i]:
            notional = eq * lev
            if notional < 100:
                bust_t = k["t"]
                break
            tp = TP_USD / notional
            sl = min(sl_usd / notional, 0.9 / lev) if sl_usd else 0.9 / lev
            pos = (sig[i], k["c"], notional, tp, sl, i)
    open_pnl = 0.0
    if pos:
        d, e, notional, *_ = pos
        open_pnl = (K[-1]["c"] - e) / e * d * notional - notional * fee_in
        eq += open_pnl
    days = (K[-1]["t"] - K[0]["t"]) / 86400_000
    return dict(n=n, win=wins / n * 100 if n else 0, eq=eq, dd=dd, per_day=n / days,
                bust=(bust_t - K[0]["t"]) / 86400_000 if bust_t else None, open_pnl=open_pnl)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=365)
    a = ap.parse_args()
    now = time.time() * 1000
    lines = [f"## Bollinger kuralları backtest — BTCUSDT, son {a.days} gün",
             f"Başlangıç {BAL:.0f} USDT, her girişte bakiyenin tamamı teminat. Aynı mumda stop ve hedef varsa önce stop.",
             "", "| Zaman dilimi | Filtre | Çıkış | Stop | Kaldıraç | Maliyet | İşlem | Günde | İsabet | Son bakiye | Maks. düşüş | Battı mı |",
             "|---|---|---|---|---|---|---:|---:|---:|---:|---:|---|"]
    allres = []
    for tf in ("5m", "15m", "1h"):
        K = [k for k in bs.history("BTCUSDT", tf, a.days) if k["ct"] < now]
        B = bands(K)
        adx = bs.adx_series(K)
        raw = signals(K, B)
        print(f"{tf}: {len(K)} mum, {sum(1 for s in raw if s)} sinyal")
        for fname, amax in (("yok", None), ("ADX<20", 20)):
            sig = raw if not amax else signals(K, B, adx, amax)
            for mode in ("5$ hedef", "ters sinyal"):
                for sl_usd in (5, 10, None):
                    for lev, cost in ((5, "piyasa"), (5, "limit"), (10, "piyasa")):
                        r = run(K, sig, lev, sl_usd, cost, mode)
                        stop_txt = f"-{sl_usd}$" if sl_usd else "yok"
                        allres.append((r["eq"], tf, fname, mode, stop_txt, lev, cost, r))
                        if (lev, cost) != (5, "piyasa"):
                            continue
                        bust = f"{r['bust']:.0f}. günde" if r["bust"] is not None else "hayır"
                        eq_txt = f"{r['eq']:.0f}" + (f" (açık {r['open_pnl']:+.0f})" if abs(r["open_pnl"]) >= 1 else "")
                        lines.append(f"| {tf} | {fname} | {mode} | {stop_txt} | {lev}x | {cost} | {r['n']} | "
                                     f"{r['per_day']:.1f} | %{r['win']:.0f} | {eq_txt} | {r['dd']:.0f} | {bust} |")
    allres.sort(key=lambda x: -x[0])
    lines += ["", "Tablo 5x ve piyasa emri içindir. Tüm kombinasyonlar (5x limit, 10x dahil) içinde en iyi 8:", ""]
    for eq, tf, fname, mode, st, lev, cost, r in allres[:8]:
        bust = f", {r['bust']:.0f}. günde battı" if r["bust"] is not None else ""
        lines.append(f"- {tf}, filtre {fname}, {mode}, stop {st}, {lev}x, {cost}: **{eq:.0f} USDT**, "
                     f"{r['n']} işlem, isabet %{r['win']:.0f}{bust}")
    profitable = [x for x in allres if x[0] > BAL]
    lines += ["", f"Kârla biten kombinasyon: {len(profitable)} / {len(allres)}",
              "", "Geçmiş sonuç gelecekte aynı sonucu garanti etmez."]
    text = "\n".join(lines)
    print(text)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(text + "\n")


if __name__ == "__main__":
    main()
