#!/usr/bin/env python3
"""
btc_funding_eth_test.py — "Funding düşükken long" ipucunun ETH'de bağımsız testi (ön kayıtlı).

İpucu, BTC 2020–2023'te 4.672 rastgele kural arasından seçilen ve BTC 2024–2026'da pozitif kalan
kurallardan geldi (btc_strategy_gen_slow.py). Çoklu testin şansını ayıklamak için kurallar AYNEN,
hiçbir parametre değiştirilmeden, hiç kullanılmamış bir veride (ETHUSDT futures) test edilir.

ÖN KAYIT — bu dosya ETH verisi görülmeden yazıldı; sonuçtan sonra değiştirilmez:
  Kurallar (eşikler ETH'nin kendi 2020–2023 yüzdeliklerinden, BTC'deki prosedürün aynısı):
    R1 (ana)  LONG eğer funding < %5, 12 saat tut
    R2        LONG eğer funding_3ort < %5, 12 saat tut
    R3        LONG eğer funding < %5, 24 saat tut
    R4        LONG eğer sma72_uzaklik < %20 VE oynaklik_orani < %90 VE funding < %10, 12 saat tut
    R5        LONG eğer sma720_uzaklik < %95 VE hacim_z > %30 VE funding < %10, 24 saat tut
  Karşılaştırma (taban): aynı tutma süresiyle koşulsuz sürekli LONG (ETH'nin genel yükselişini ayırmak için).
  Başarı: R1, ETH 2020-01 → 2026-12 tüm dönemde net > 0, t ≥ 2 (tek ana test), net > tabanın neti,
          2020–2023 ve 2024–2026 yarılarının ikisinde de net toplam > 0;
          VE 5 kuralın en az 3'ü tüm dönemde net > 0.
  Maliyet: işlem başı 12 bp (2 × taker %0.05 + 1 bp kayma) + gerçek funding.

Kullanım: python btc_funding_eth_test.py   Çıktı: ekrana ve docs/FUNDING_ETH_TESTI.md
Bilgi amaçlıdır; yatırım tavsiyesi değildir.
"""
from datetime import datetime, timezone

import numpy as np

import btc_strategy_gen_slow as gs

REPORT = gs.BASE_DIR / "docs" / "FUNDING_ETH_TESTI.md"
RULES = [
    ("R1 (ana)", [("funding", -1, 0.05)], 12),
    ("R2", [("funding_3ort", -1, 0.05)], 12),
    ("R3", [("funding", -1, 0.05)], 24),
    ("R4", [("sma72_uzaklik", -1, 0.2), ("oynaklik_orani", -1, 0.9), ("funding", -1, 0.1)], 12),
    ("R5", [("sma720_uzaklik", -1, 0.95), ("hacim_z", 1, 0.3), ("funding", -1, 0.1)], 24),
]
PASS_T = 2.0


def run(sym):
    D = gs.load(sym)
    t = D["t"]
    F = gs.features(D)
    train = t < gs.TEST_FROM
    years = (t[-1] - t[0]) / (365.25 * 86_400_000)
    halves = {"2020–2023": t < gs.TEST_FROM, "2024–2026": t >= gs.TEST_FROM}
    out = []
    for name, conds, H in RULES:
        gross, fund = gs.trade_returns(D, H)
        m = np.isfinite(gross)
        for f, op, q in conds:
            thr = np.nanquantile(F[f][train], q)
            m &= (F[f] > thr) if op > 0 else (F[f] < thr)
        idx, g, net = gs.sim(np.flatnonzero(m), H, gross, fund, 1)
        st = gs.stats(idx, g, net, t, years)
        st["yarilar"] = {k: float(net[h[idx]].sum()) for k, h in halves.items()}
        bi, bg, bn = gs.sim(np.flatnonzero(np.isfinite(gross)), H, gross, fund, 1)
        st["taban"] = float(bn.mean())
        desc = " VE ".join(f"{f} {'>' if op > 0 else '<'} %{int(q*100)}" for f, op, q in conds)
        out.append((name, f"LONG eğer {desc}, {H} saat tut", st))
    span = f"{datetime.fromtimestamp(t[0]/1000, timezone.utc):%Y-%m-%d} → {datetime.fromtimestamp(t[-1]/1000, timezone.utc):%Y-%m-%d}"
    return out, span, D


def table(rows):
    L = ["| Kural | Tanım | İşlem/yıl | Brüt / net (bp) | t | PF | Taban (sürekli long) net | 2020–23 / 2024–26 net toplam (bp) | Yıllar (bp toplam) |",
         "|---|---|---:|---|---:|---:|---:|---|---|"]
    for name, desc, s in rows:
        yl = ", ".join(f"{y}: {v:+.0f}" for y, v in s["yil"].items())
        h = " / ".join(f"{v:+.0f}" for v in s["yarilar"].values())
        L.append(f"| {name} | {desc} | {s['yil_islem']:.0f} | {s['brut']:+.1f} / {s['net']:+.1f} | {s['t']:+.1f} | "
                 f"{s['pf']:.2f} | {s['taban']:+.1f} | {h} | {yl} |")
    return L


def main():
    eth, eth_span, De = run("ETHUSDT")
    btc, btc_span, _ = run("BTCUSDT")
    r1 = eth[0][2]
    ok_r1 = (r1["net"] > 0 and r1["t"] >= PASS_T and r1["net"] > r1["taban"]
             and all(v > 0 for v in r1["yarilar"].values()))
    n_pos = sum(s["net"] > 0 for _, _, s in eth)
    ok = ok_r1 and n_pos >= 3
    c = De["c"]
    L = [f"# Funding ipucunun ETH'de bağımsız testi — {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC\n",
         "Kurallar BTC 2020–2023'te seçildi; ETH bu seçimde hiç kullanılmadı. Kurallar ve başarı ölçütü "
         "ETH verisi görülmeden `btc_funding_eth_test.py` başında yazıldı.\n",
         f"- ETH verisi: {eth_span}, 1 saatlik futures mum + gerçek funding. ETH al-tut bu dönemde "
         f"%{(c[-1]/c[0]-1)*100:+.0f}.",
         "- Maliyet: işlem başı 12 bp + funding. 'Taban' = aynı tutma süresiyle koşulsuz sürekli long; kural "
         "bundan iyi değilse kazancı sadece ETH'nin genel yükselişidir.\n",
         "## 1. ETHUSDT (bağımsız test)\n", *table(eth),
         f"\n## 2. BTCUSDT (karşılaştırma; 2020–2023 seçim verisiydi, bağımsız değil) — {btc_span}\n", *table(btc),
         "\n## 3. Karar\n",
         f"Ölçüt: R1 ETH'de net > 0, t ≥ {PASS_T}, tabandan iyi, iki yarıda da pozitif; ve 5 kuralın ≥3'ü net pozitif.\n",
         f"- R1: net {r1['net']:+.1f} bp, t {r1['t']:+.1f}, taban {r1['taban']:+.1f} bp, yarılar "
         + " / ".join(f"{v:+.0f}" for v in r1["yarilar"].values()) + f" → {'geçti' if ok_r1 else 'geçmedi'}.",
         f"- Net pozitif kural sayısı (ETH): {n_pos} / 5.",
         f"\n**{'İpucu ETH’de doğrulandı: düşük funding’de long bağımsız veride de çalıştı. Sonraki adım testnet, gerçek para değil.' if ok else 'İpucu ETH’de doğrulanmadı. Diğer kuralların ETH’de pozitif olması zayıf bir yön işareti olabilir, ama t < 1 ile şanstan ayırt edilemiyor; BTC’deki güçlü görünüm büyük ölçüde seçim yanlılığı.'}**",
         "\n> Bilgi amaçlıdır, yatırım tavsiyesi değildir."]
    text = "\n".join(L)
    REPORT.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
