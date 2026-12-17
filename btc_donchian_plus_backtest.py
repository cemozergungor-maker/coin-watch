#!/usr/bin/env python3
"""
btc_donchian_plus_backtest.py — Donchian 20/10'u geliştirme denemesi: ayar topluluğu + oynaklığa göre büyüklük.

Veri, evren, maliyet ve sinyal motoru btc_donchian_pit_backtest.py ile aynı (Binance spot 1d, delist dahil, her ay
önceki 30 günün hacmine göre top 10, kaldıraç yok, funding yok, karar kapanışta / getiri ertesi gün).

ÖNCEDEN YAZILAN KURALLAR (17 Aralık 2026, sonuç görülmeden):
  A  Temel: Donchian 20/10, coin başı 1/10 (karşılaştırma).
  B  Topluluk: N ∈ {10, 20, 40, 80}, çıkış M = N/2. Coinin sinyali = 4 sinyalin ortalaması (0, .25, .5, .75, 1).
     Ağırlık = sinyal / 10.
  C  Oynaklık: Donchian 20/10, ağırlık = sinyal × min(1, %60 / σ) / 10. σ = son 30 günün günlük log getirisi std'si
     × √365 (kapanışta bilinen). Sadece küçültür; toplam ağırlık ≤ 1, kaldıraç yok.
  D  Topluluk + oynaklık: B'nin sinyali × C'nin ölçeği.
  Seçim: B, C, D'den EĞİTİMDE (2020–23, %0.06) Sharpe'ı en yüksek olan "seçilen" olur. Test (2024–) sadece ona karar
    için bakılır; diğerleri bilgi.
  Çıta (seçilen, test 2024–, nokta-zamanlı, %0.06):
    1) Eski çıta: Sharpe ≥ 0.5, yıllık > 0, düşüş < al-tut düşüşü, test yıllarının ≥ 2'si pozitif.
    2) Geliştirme şartı: test Sharpe ≥ A'nın test Sharpe'ı VE test düşüşü ≤ A'nın test düşüşü.
    3) Maliyet %0.20'de test Sharpe ≥ 0.5.
  Hepsi geçerse "geliştirme kabul", yoksa canlıda A kalır.

Kullanım: python btc_donchian_plus_backtest.py   Çıktı: ekrana ve docs/DONCHIAN_PLUS_TESTI.md
Bilgi amaçlıdır; yatırım tavsiyesi değildir.
"""
import sys

import numpy as np

import btc_donchian_pit_backtest as pit
import btc_pro_portfolio_backtest as pp
import btc_strategy_gen_slow as gs
import btc_trend_portfolio_backtest as tp

REPORT = gs.BASE_DIR / "docs" / "DONCHIAN_PLUS_TESTI.md"
ENS = (10, 20, 40, 80)
VOL_TGT = 0.60
VOL_WIN = 30


def vol_scale(C):
    lr = np.full_like(C, np.nan)
    lr[:, 1:] = np.log(C[:, 1:] / C[:, :-1])
    sig = np.full_like(C, np.nan)
    for t in range(VOL_WIN, C.shape[1]):
        w = lr[:, t - VOL_WIN + 1:t + 1]
        ok = (~np.isnan(w)).sum(1) >= VOL_WIN - 2
        s = np.nanstd(w, axis=1, ddof=1) * np.sqrt(365)
        sig[ok, t] = s[ok]
    return np.nan_to_num(np.minimum(1.0, VOL_TGT / sig), nan=0.0)


def tstat(r):
    return float(r.mean() / r.std(ddof=1) * np.sqrt(len(r))) if r.std() else 0.0


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    data = pit.load_all()
    days, names, bases, C, Q = pit.matrices(data)
    R = np.nan_to_num(np.r_["1", np.zeros((C.shape[0], 1)), C[:, 1:] / C[:, :-1] - 1])
    M, _ = pit.membership(days, C, Q, bases)

    base = pit.donchian_sig(C)
    ens = sum(pit.donchian_sig(C, n, n // 2) for n in ENS) / len(ENS)
    vs = vol_scale(C)
    W = {"A temel 20/10": base, "B topluluk 10-80": ens, "C oynaklık": base * vs, "D topluluk+oynaklık": ens * vs}
    W = {k: v * M / pit.TOPN for k, v in W.items()}
    BH = M / pit.TOPN

    start = days >= gs.START // pp.DAY
    tr = start & (days < gs.TEST_FROM // pp.DAY)
    te = days >= gs.TEST_FROM // pp.DAY

    res = {}
    lines = ["# Donchian geliştirme testi — ayar topluluğu + oynaklığa göre büyüklük", "",
             "Kurallar, seçim yöntemi ve çıta `btc_donchian_plus_backtest.py` başında, sonuç görülmeden yazıldı. "
             "Nokta-zamanlı top 10 (delist dahil), Binance spot 1d, kaldıraç yok. Bilgi amaçlıdır; yatırım tavsiyesi "
             "değildir.", "",
             "| varyant | maliyet | dönem | yıllık | Sharpe | t | düşüş | ort. maruziyet | yıllar |",
             "|---|---:|---|---:|---:|---:|---:|---:|---|"]
    for k, w in list(W.items()) + [("Al-tut EW", BH.astype(float))]:
        for cost in ((0.0006, 0.0020) if k != "Al-tut EW" else (0.0006,)):
            r = pit.run(w, R, cost)
            for pname, m in (("eğitim 2020–23", tr), ("test 2024–", te)):
                s = tp.stats(r[m], days[m])
                s["t"] = tstat(r[m])
                res[(k, cost, pname)] = s
                yrs = " / ".join(f"{y}: %{v * 100:+.0f}" for y, v in s["years"].items())
                lines.append(f"| {k} | %{cost * 100:.2f} | {pname} | %{s['cagr'] * 100:+.1f} | {s['sharpe']:.2f} | "
                             f"{s['t']:.1f} | %{s['dd'] * 100:.0f} | %{w[:, m].sum(0).mean() * 100:.0f} | {yrs} |")
    print("\n".join(lines))

    cands = ["B topluluk 10-80", "C oynaklık", "D topluluk+oynaklık"]
    pick = max(cands, key=lambda k: res[(k, 0.0006, "eğitim 2020–23")]["sharpe"])
    s = res[(pick, 0.0006, "test 2024–")]
    a = res[("A temel 20/10", 0.0006, "test 2024–")]
    bh = res[("Al-tut EW", 0.0006, "test 2024–")]
    s2 = res[(pick, 0.0020, "test 2024–")]
    checks = [("Sharpe ≥ 0.5", s["sharpe"] >= 0.5), ("yıllık > 0", s["cagr"] > 0),
              ("düşüş < al-tut", s["dd"] < bh["dd"]),
              ("test yıllarının ≥ 2'si pozitif", sum(v > 0 for v in s["years"].values()) >= 2),
              (f"Sharpe ≥ temel ({a['sharpe']:.2f})", s["sharpe"] >= a["sharpe"]),
              (f"düşüş ≤ temel (%{a['dd'] * 100:.0f})", s["dd"] <= a["dd"]),
              ("%0.20 maliyette Sharpe ≥ 0.5", s2["sharpe"] >= 0.5)]
    ok = all(c for _, c in checks)
    lines += ["", f"## Seçilen (eğitim Sharpe'ı en yüksek): **{pick}**", ""] + \
             [f"- {n}: {'GEÇTİ' if c else 'KALDI'}" for n, c in checks] + \
             ["", f"**Sonuç: {'geliştirme KABUL' if ok else 'geliştirme REDDEDİLDİ, canlıda 20/10 kalır'}.**", ""]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[-12:]))
    print(f"\nRapor: {REPORT}")


if __name__ == "__main__":
    sys.exit(main())
