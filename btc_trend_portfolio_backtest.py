#!/usr/bin/env python3
"""
btc_trend_portfolio_backtest.py — Günlük trend takibi (zaman serisi momentumu), 10 coinlik portföy.

Kural (sonuç görülmeden sabit):
  Her gün UTC kapanışında, her coin için son L günün getirisi > 0 ise LONG, değilse:
    LO varyantı: nakit (pozisyon yok)      LS varyantı: SHORT
  L ∈ {20, 60, 120} gün → 6 varyant. Ağırlık: her coin sermayenin 1/10'u (toplam en fazla 1x, kaldıraçsız).
  İşlem ertesi günün açılışında (≈ kapanış). Maliyet: pozisyon değişiminde |Δağırlık| × (%0.05 taker + %0.01 kayma).
  Funding: perp verisiyle gerçek funding (long öder, short alır). Coin listelenmeden önce o pay nakitte bekler.
  Karşılaştırma: aynı 10 coin eşit ağırlık al-tut (günlük eşit ağırlık, funding yok).
Seçim: 6 varyant içinden eğitim (2020–2023) Sharpe'ı en yüksek olan; test (2024–2026) dokunulmadan.
Çıta (önceden sabit): seçilen varyant testte Sharpe ≥ 0.5, yıllık getiri > 0, en büyük düşüş al-tut'tan küçük
  VE test yıllarının ≥ 2'si pozitif.

Veri: .cache_hist'teki perp 15m mumları (günlüğe çevrilir) + funding önbelleği (btc_funding_arb_backtest.py indirir).
Kullanım: python btc_trend_portfolio_backtest.py   Çıktı: ekrana ve docs/TREND_PORTFOY_TESTI.md
Bilgi amaçlıdır; yatırım tavsiyesi değildir.
"""
from datetime import datetime, timezone

import numpy as np

import btc_funding_arb_backtest as fa
import btc_multi15_backtest as mb
import btc_patterns_backtest as pb
import btc_strategy_gen_slow as gs

REPORT = gs.BASE_DIR / "docs" / "TREND_PORTFOY_TESTI.md"
DAY = 86_400_000
LOOKS = (20, 60, 120)
COST = (0.05 + 0.01) / 100
YEARS = list(range(2020, 2027))


def daily(sym):
    """Perp 15m → günlük (UTC) açılış/kapanış; sadece 96 mumu tam günler. + gün başına funding toplamı."""
    D = mb.load(sym)
    g = D["t"] // DAY
    idx = np.flatnonzero(np.r_[True, g[1:] != g[:-1]])
    last = np.r_[idx[1:], len(g)] - 1
    full = (last - idx + 1) == 96
    days, o, c = g[idx][full], D["o"][idx][full], D["c"][last][full]
    ft, fr = fa.fundings(sym)
    fd = ft // DAY
    fsum = np.zeros(len(days))
    pos = np.searchsorted(days, fd)
    ok = (pos < len(days)) & (days[np.clip(pos, 0, len(days) - 1)] == fd)
    np.add.at(fsum, pos[ok], fr[ok])
    return days, o, c, fsum


def stats(r, days):
    """Günlük portföy getirisi → yıllık getiri, oynaklık, Sharpe, en büyük düşüş, yıl yıl."""
    if len(r) < 2:
        return dict(cagr=0, vol=0, sharpe=0, dd=0, years={})
    eq = np.cumprod(1 + r)
    n_years = len(r) / 365
    cagr = eq[-1] ** (1 / n_years) - 1
    vol = r.std(ddof=1) * np.sqrt(365)
    peak = np.maximum.accumulate(np.r_[1, eq])
    dd = float(np.max(1 - np.r_[1, eq] / peak))
    yrs = {}
    for y in YEARS:
        m = np.array([datetime.fromtimestamp(d * 86400, timezone.utc).year == y for d in days])
        if m.sum() > 20:
            yrs[y] = float(np.prod(1 + r[m]) - 1)
    return dict(cagr=float(cagr), vol=float(vol), sharpe=float(r.mean() / r.std(ddof=1) * np.sqrt(365)) if r.std() else 0,
                dd=dd, years=yrs)


def main():
    data = {s: daily(s) for s in pb.COINS}
    all_days = np.arange(min(d[0][0] for d in data.values()), max(d[0][-1] for d in data.values()) + 1)
    start = gs.START // DAY
    all_days = all_days[all_days >= start]
    T = len(all_days)
    # coin × gün matrisleri (eksik gün: NaN)
    O = np.full((len(pb.COINS), T), np.nan)
    C = np.full((len(pb.COINS), T), np.nan)
    F = np.zeros((len(pb.COINS), T))
    for k, s in enumerate(pb.COINS):
        days, o, c, fs = data[s]
        j = np.searchsorted(all_days, days)
        ok = (j < T) & (j >= 0) & (days >= all_days[0])
        O[k, j[ok]], C[k, j[ok]], F[k, j[ok]] = o[ok], c[ok], fs[ok]
    # gün içi getiri: dünün kapanışından bugünün kapanışına (pozisyon dünün kapanışındaki sinyalle, ertesi açılışta alınır ≈ kapanış)
    R = np.full_like(C, np.nan)
    R[:, 1:] = C[:, 1:] / C[:, :-1] - 1
    w = 1 / len(pb.COINS)

    def run(L, mode):
        sig = np.zeros_like(C)
        for t in range(L, T):
            past = C[:, t] / C[:, t - L] - 1
            s = np.where(past > 0, 1.0, -1.0 if mode == "LS" else 0.0)
            sig[:, t] = np.where(np.isfinite(past), s, 0.0)
        pos = np.zeros_like(sig)
        pos[:, 1:] = sig[:, :-1]            # dünkü kapanışta karar → bugünün getirisi
        r_coin = np.nan_to_num(R) * pos - np.nan_to_num(F) * pos          # long funding öder, short alır
        turn = np.abs(np.diff(np.c_[np.zeros(len(pb.COINS)), pos], axis=1))
        r = (r_coin - turn * COST).sum(0) * w
        trades = turn.sum()
        return r, trades

    def bh():   # al-tut: listelenmiş her coinde 1/10 long (funding hariç, spot gibi), her gün eşit ağırlık
        return np.nan_to_num(R).sum(0) * w, None

    te0 = gs.TEST_FROM // DAY
    tr_m, te_m = all_days < te0, all_days >= te0
    res = {}
    for L in LOOKS:
        for mode in ("LO", "LS"):
            r, tr = run(L, mode)
            res[(L, mode)] = dict(tr=stats(r[tr_m], all_days[tr_m]), te=stats(r[te_m], all_days[te_m]),
                                  trades_pm=tr / (T / 30.4), full=stats(r, all_days))
    rb, _ = bh()
    B = dict(tr=stats(rb[tr_m], all_days[tr_m]), te=stats(rb[te_m], all_days[te_m]), full=stats(rb, all_days))
    best = max(res, key=lambda k: res[k]["tr"]["sharpe"])
    S = res[best]["te"]
    passed = (S["sharpe"] >= 0.5 and S["cagr"] > 0 and S["dd"] < B["te"]["dd"]
              and sum(v > 0 for v in S["years"].values()) >= 2)

    pc = lambda x: f"%{x*100:+.1f}"
    L_ = [f"# Günlük trend takibi — 10 coinlik portföy — {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC\n",
          "- Kural: son L günün getirisi > 0 → LONG; değilse **LO**: nakit, **LS**: SHORT. Her coin sermayenin 1/10'u, kaldıraçsız.",
          "- Maliyet: pozisyon değişiminde %0.06 (taker + kayma). Gerçek funding dahil. Eğitim 2020–2023, test 2024–2026.",
          f"- Seçim: eğitim Sharpe'ı en yüksek varyant → **L={best[0]}, {best[1]}**. Çıta: test Sharpe ≥ 0.5, getiri > 0, "
          "düşüş al-tut'tan küçük, test yıllarının ≥2'si pozitif.\n",
          "| Varyant | Eğitim yıllık | Eğitim Sharpe | Eğitim maks. düşüş | **Test yıllık** | **Test Sharpe** | Test maks. düşüş | "
          + " | ".join(str(y) for y in YEARS) + " | Pozisyon değişimi/ay |",
          "|---|---:|---:|---:|---:|---:|---:|" + "---:|" * len(YEARS) + "---:|"]
    rows = [(f"L={L} {m}", res[(L, m)]) for L in LOOKS for m in ("LO", "LS")] + [("Al-tut (eşit ağırlık)", B)]
    for name, x in rows:
        yrs = x["full"]["years"]
        L_.append(f"| {name}{' ⭐' if name == f'L={best[0]} {best[1]}' else ''} | {pc(x['tr']['cagr'])} | "
                  f"{x['tr']['sharpe']:.2f} | %{x['tr']['dd']*100:.0f} | **{pc(x['te']['cagr'])}** | **{x['te']['sharpe']:.2f}** | "
                  f"%{x['te']['dd']*100:.0f} | " + " | ".join(pc(yrs[y]) if y in yrs else "–" for y in YEARS)
                  + f" | {x.get('trades_pm', 0):.1f} |")
    L_ += ["\n## Karar\n",
           f"- Seçilen L={best[0]} {best[1]}: test yıllık {pc(S['cagr'])}, Sharpe {S['sharpe']:.2f}, maks. düşüş "
           f"%{S['dd']*100:.0f} (al-tut %{B['te']['dd']*100:.0f}), pozitif test yılı "
           f"{sum(v > 0 for v in S['years'].values())}/{len(S['years'])} → " + ("**ÇITAYI GEÇTİ**" if passed else "**çıtayı geçmedi**"),
           "- 130 USDT ile: coin başına 13 USDT. Vadelide BTC (50), ETH ve LINK (20) en küçük emrin altında; "
           "spotta (en küçük ~5 USDT) LO varyantı uygulanabilir ama spot komisyonu daha yüksek (%0.1).",
           "\n> Bilgi amaçlıdır, yatırım tavsiyesi değildir."]
    text = "\n".join(L_)
    REPORT.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
