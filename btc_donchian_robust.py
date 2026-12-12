#!/usr/bin/env python3
"""
btc_donchian_robust.py — btc_pro_portfolio_backtest.py'de çıtayı geçen Donchian 20/10 LO (eşit ağırlık) için
sonradan (çıta görüldükten sonra) yapılan sağlamlık kontrolleri. Bunlar yeni seçim yapmaz; adayın kırılgan olup
olmadığını gösterir.
  1) Maliyet: %0.06 → %0.12, %0.20 (spot komisyonu + kayma)    2) Bir gün gecikmeli uygulama
  3) Komşu parametreler N ∈ {10,15,20,25,30,40}, M ∈ {5,10,15}   4) Coin coin çıkarma (test)
  5) Test günlük getirilerinde 20 günlük blok bootstrap (10.000): yıllık getiri ≤ 0 olasılığı
  6) Funding'siz (spot gibi) + %0.20 maliyet
Kullanım: python btc_donchian_robust.py   Çıktı: ekrana ve docs/PRO_STRATEJI_TESTI.md sonuna eklenir.
Bilgi amaçlıdır; yatırım tavsiyesi değildir.
"""
import sys

import numpy as np

import btc_pro_portfolio_backtest as pp
import btc_strategy_gen_slow as gs
import btc_trend_portfolio_backtest as tp

DAY = pp.DAY


def run_c(W, R, F, cost, delay=1, funding=True):
    pos = np.zeros_like(W)
    pos[:, delay:] = W[:, :-delay]
    turn = np.abs(np.diff(np.c_[np.zeros(W.shape[0]), pos], axis=1))
    r = (R * pos - (F * pos if funding else 0) - turn * cost).sum(0)
    return r


def main():
    days, C, R, F = pp.matrices()
    V = pp.vol20(R)
    te = days >= gs.TEST_FROM // DAY
    W = pp.donchian(C, V, 20, 10, "eq", "LO")

    def line(name, r):
        s = tp.stats(r[te], days[te])
        yrs = " / ".join(f"{y}: %{v * 100:+.0f}" for y, v in s["years"].items())
        return f"| {name} | %{s['cagr'] * 100:+.1f} | {s['sharpe']:.2f} | %{s['dd'] * 100:.0f} | {yrs} |"

    L = ["", "## Sağlamlık kontrolleri — Donchian 20/10 LO eşit (çıta görüldükten SONRA yapıldı)", "",
         "| kontrol | test yıllık | test Sharpe | test düşüş | yıllar |", "|---|---:|---:|---:|---|",
         line("Temel (%0.06, ertesi gün)", run_c(W, R, F, pp.COST)),
         line("Maliyet %0.12", run_c(W, R, F, 0.0012)),
         line("Maliyet %0.20", run_c(W, R, F, 0.0020)),
         line("1 gün gecikmeli", run_c(W, R, F, pp.COST, delay=2)),
         line("Funding'siz (spot), maliyet %0.20", run_c(W, R, F, 0.0020, funding=False))]
    L += ["", "### Komşu parametreler (test Sharpe; eğitim Sharpe parantezde)", "",
          "| N \\ M | 5 | 10 | 15 |", "|---|---:|---:|---:|"]
    for N in (10, 15, 20, 25, 30, 40):
        cells = []
        for M in (5, 10, 15):
            if M >= N:
                cells.append("–")
                continue
            r = run_c(pp.donchian(C, V, N, M, "eq", "LO"), R, F, pp.COST)
            cells.append(f"{tp.stats(r[te], days[te])['sharpe']:.2f} ({tp.stats(r[~te], days[~te])['sharpe']:.2f})")
        L.append(f"| {N} | " + " | ".join(cells) + " |")
    L += ["", "### Bir coin çıkarılınca (test)", "", "| çıkarılan | test yıllık | test Sharpe |", "|---|---:|---:|"]
    for k, c in enumerate(pp.COINS):
        W2 = W.copy()
        W2[k] = 0
        W2 = W2 * 10 / 9
        s = tp.stats(run_c(W2, R, F, pp.COST)[te], days[te])
        L.append(f"| {c} | %{s['cagr'] * 100:+.1f} | {s['sharpe']:.2f} |")
    # Gerçekçi gecikme: sinyal gün kapanışında (00:00 UTC), işlem h saat sonra; pozisyon her gün o saatten o saate.
    L += ["", "### Kapanıştan h saat sonra işlem (15m veriden; pozisyon h saatten h saate tutulur)", "",
          "| h | test yıllık | test Sharpe | test düşüş |", "|---|---:|---:|---:|"]
    for h in (0, 0.25, 1, 4, 12):
        Ch = np.full_like(C, np.nan)
        for k, s in enumerate(pp.COINS):
            D = pp.tp.mb.load(s)
            pos = {int(x): i for i, x in enumerate(D["t"])}
            for j, d in enumerate(days):
                i = pos.get(int((d + 1) * DAY + h * 3_600_000 - 15 * 60_000))
                if i is not None and np.isfinite(C[k, j]):
                    Ch[k, j] = D["c"][i]
        Rh = np.zeros_like(C)
        Rh[:, 1:] = np.nan_to_num(Ch[:, 1:] / Ch[:, :-1] - 1)
        s = tp.stats(run_c(W, Rh, F, pp.COST)[te], days[te])
        L.append(f"| {h:g} | %{s['cagr'] * 100:+.1f} | {s['sharpe']:.2f} | %{s['dd'] * 100:.0f} |")
    r = run_c(W, R, F, pp.COST)[te]
    rng = np.random.default_rng(19)
    n, b = len(r), 20
    neg = 0
    for _ in range(10_000):
        st = rng.integers(0, n - b, size=n // b + 1)
        x = np.concatenate([r[s:s + b] for s in st])[:n]
        neg += np.prod(1 + x) <= 1
    L += ["", f"- Blok bootstrap (test, 20 gün, 10.000, seed 19): toplam getirinin ≤ 0 olma olasılığı **%{neg / 100:.1f}**."]
    txt = "\n".join(L) + "\n"
    with open(pp.REPORT, "a", encoding="utf-8") as f:
        f.write(txt)
    sys.stdout.reconfigure(encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    main()
