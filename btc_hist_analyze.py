#!/usr/bin/env python3
"""
btc_hist_analyze.py — btc_hist_build.py'nin hazırladığı 3 yıllık arşiv örneğinde, canlı kayıtla aynı
analizi (btc_rec_analyze.evaluate) yapar. Yöntem ve çıta değişmez; tek fark bölme:
  Yıl 1 (en eski) eğitim, yıl 2-3 test. Testin 1./2. yarısı kabaca yıl 2 ve yıl 3'e denk gelir.
Arşivde tasfiye ve Coinbase olmadığı için o özellikler yok; defter dengesizliği ±%1/2/3/5 bantlarından,
~30 sn'de bir.

Kullanım:  python btc_hist_analyze.py
Çıktı: ekrana ve docs/ARSIV_ANALIZ_RAPORU.md

Bilgi amaçlıdır; yatırım tavsiyesi değildir.
"""
from datetime import date, datetime, timezone

import numpy as np

import btc_hist_build as hb
import btc_rec_analyze as ra

GAP = 1000          # günler arası boşluk (sn): en uzun pencere (300) + tutma (300) + gecikmeden uzun
REPORT = hb.BASE_DIR / "docs" / "ARSIV_ANALIZ_RAPORU.md"
KEYS = ("mid", "spread", "buyv", "sellv", "oi", "obi1", "obi2", "obi3", "obi5")


def load():
    files = sorted(hb.SEC_DIR.glob("*.npz"))
    blocks = []
    for f in files:
        d = date.fromisoformat(f.stem)
        y = hb.year_index(d)
        if y is not None:
            z = np.load(f)
            blocks.append((y, int(z["start"]), {k: z[k] for k in KEYS}))
    if not blocks:
        raise SystemExit("Önce: python btc_hist_build.py")
    n = len(blocks) * (86400 + GAP)
    S = {k: np.full(n, np.nan) for k in KEYS}
    S["buyv"][:], S["sellv"][:] = 0.0, 0.0
    t = np.zeros(n, dtype=np.int64)
    year = np.full(n, -1)
    for j, (y, start, A) in enumerate(blocks):
        o = j * (86400 + GAP)
        for k in KEYS:
            S[k][o:o + 86400] = A[k]
        t[o:o + 86400 + GAP] = start + np.arange(86400 + GAP)
        year[o:o + 86400] = y
    S["t"] = t
    return S, year, blocks


def main():
    S, year, blocks = load()
    t = S["t"]
    mid, spread, F = ra.features(S, book_limit=60, oi_limit=400)
    train, test = year == 0, year >= 1
    nd = [sum(1 for y, _, _ in blocks if y == k) for k in range(hb.YEARS)]
    dates = [[datetime.fromtimestamp(s, timezone.utc).date() for y, s, _ in blocks if y == k] for k in range(hb.YEARS)]
    first = [min(d, default=None) for d in dates]
    last = [max(d, default=None) for d in dates]
    info = [f"- Veri: Binance arşivi, {len(blocks)} örnek gün "
            + ", ".join(f"Yıl {k+1}: {nd[k]} gün ({first[k]} → {last[k]})" for k in range(hb.YEARS)) + ".",
            f"- Bölme: Yıl 1 eğitim ({nd[0]} gün), Yıl 2-3 test ({sum(nd[1:])} gün).",
            f"- Fiyat: saniyenin son işlem fiyatı; spread arşivde yok, {hb.SPREAD_BP} bp varsayıldı "
            "(canlı kayıtta ölçülen ~0.03 bp). Defter ±%1/2/3/5 bantları ~30 sn'de bir; OI 5 dk'da bir, 5 dk gecikmeyle.",
            "- Kullanılmayan: tasfiye emirleri, Coinbase, saniye altı en iyi alış/satış (arşivde yok); "
            "Bybit (indirmesi ev internetinde saatler sürüyor, btc_hist_build.py --bybit)."]
    text = ra.evaluate("Arşiv analizi (3 yıl, örnek günler)", info, mid, spread, F, t, train, test,
                       nd[0], sum(nd[1:]), enough=sum(nd[1:]) >= ra.PASS_MIN_TEST_DAYS)
    REPORT.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
