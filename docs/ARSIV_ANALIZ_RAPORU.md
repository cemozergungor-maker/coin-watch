# Arşiv analizi (3 yıl, örnek günler) — 2026-12-04 08:56 UTC

- Veri: Binance arşivi, 60 örnek gün Yıl 1: 20 gün (2023-12-07 → 2024-11-21), Yıl 2: 20 gün (2024-12-21 → 2025-11-23), Yıl 3: 20 gün (2025-12-05 → 2026-11-29).
- Bölme: Yıl 1 eğitim (20 gün), Yıl 2-3 test (40 gün).
- Fiyat: saniyenin son işlem fiyatı; spread arşivde yok, 0.2 bp varsayıldı (canlı kayıtta ölçülen ~0.03 bp). Defter ±%1/2/3/5 bantları ~30 sn'de bir; OI 5 dk'da bir, 5 dk gecikmeyle.
- Kullanılmayan: tasfiye emirleri, Coinbase, saniye altı en iyi alış/satış (arşivde yok); Bybit (indirmesi ev internetinde saatler sürüyor, btc_hist_build.py --bybit).
- Maliyet: 2 × taker %0.05 + spread (ort. 0.20 bp) = ort. 10.20 bp/işlem. Giriş sinyalden 1 sn sonra.

## 1. Tanı: özellik ↔ gelecek getiri (tüm veri)

| Özellik | ρ 10s | ρ 60s | ρ 300s | Üst %1 ort. hareket 60s (bp) | Alt %1 ort. hareket 60s (bp) | Kullanılabilir saniye |
|---|---:|---:|---:|---:|---:|---:|
| obi1 | +0.009 | +0.013 | +0.025 | -0.10 | +0.13 | 5,123,172 |
| obi2 | +0.007 | +0.012 | +0.022 | +0.37 | -0.31 | 5,123,172 |
| obi3 | +0.007 | +0.012 | +0.021 | +0.57 | +0.05 | 5,123,172 |
| obi5 | +0.005 | +0.010 | +0.017 | +0.58 | +0.08 | 5,123,172 |
| akis10 | +0.038 | +0.008 | -0.001 | +0.22 | -0.23 | 5,026,810 |
| akis60 | +0.011 | -0.011 | -0.016 | +0.13 | -0.13 | 5,053,303 |
| mom10 | +0.036 | +0.005 | -0.002 | -0.12 | +0.01 | 5,175,985 |
| mom60 | +0.015 | -0.010 | -0.019 | -0.02 | +0.14 | 5,172,995 |
| oi300 | +0.000 | +0.000 | +0.002 | -0.10 | -0.05 | 5,127,734 |

Karşılaştırma: işlem başı maliyet ~10.2 bp. Bir özelliğin uç değerlerindeki hareket bu maliyetin altındaysa o özellik tek başına taker ile kâr ettiremez.

## 2. Adaylar: eğitimde seçildi, testte tek sefer değerlendirildi

Eğitimde denenen ayar sayısı: 144; teste giden aday: 12.

| Aday | H (sn) | Eşik q | Yön | Eğitim işlem/gün | Eğitim net (bp) | Test işlem/gün | Test isabet | Test brüt (bp) | Test net (bp) | t | PF | Pozitif gün | Test 1./2. yarı net | Geçti |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| mom60 | 300 | 0.997 | − | 16.6 | -9.83 | 10.6 | %37 | +0.93 | -9.27 | -6.1 | 0.43 | %30 | -8.11 / -10.42 | hayır |
| obi5 | 300 | 0.97 | + | 20.5 | -8.88 | 26.9 | %15 | +0.48 | -9.72 | -23.2 | 0.14 | %0 | -9.50 / -9.93 | hayır |
| mom10 | 300 | 0.99 | − | 91.2 | -9.61 | 65.6 | %26 | +0.39 | -9.81 | -25.2 | 0.25 | %0 | -10.07 / -9.54 | hayır |
| obi2 | 60 | 0.997 | + | 10.0 | -9.30 | 20.2 | %8 | +0.26 | -9.94 | -36.3 | 0.04 | %0 | -10.09 / -9.80 | hayır |
| akis60 | 300 | 0.9 | − | 219.5 | -9.79 | 224.7 | %14 | +0.24 | -9.96 | -77.9 | 0.11 | %0 | -10.05 / -9.88 | hayır |
| oi300 | 60 | 0.97 | − | 85.4 | -9.98 | 19.8 | %10 | +0.21 | -9.99 | -22.8 | 0.09 | %0 | -9.86 / -10.11 | hayır |
| obi3 | 300 | 0.97 | + | 21.3 | -8.66 | 26.1 | %16 | +0.19 | -10.01 | -22.0 | 0.15 | %23 | -9.47 / -10.55 | hayır |
| birlesik_ols_10s | 10 | 0.997 | + | 94.9 | -9.68 | 62.4 | %5 | +0.03 | -10.17 | -64.0 | 0.05 | %0 | -10.04 / -10.30 | hayır |
| birlesik_ols_60s | 300 | 0.99 | + | 53.0 | -9.19 | 45.6 | %24 | -0.01 | -10.21 | -21.4 | 0.25 | %5 | -10.68 / -9.74 | hayır |
| akis10 | 300 | 0.97 | − | 206.2 | -9.97 | 227.2 | %12 | -0.14 | -10.34 | -90.1 | 0.08 | %0 | -10.35 / -10.33 | hayır |
| obi1 | 300 | 0.99 | + | 11.8 | -9.02 | 28.6 | %12 | -0.23 | -10.43 | -32.2 | 0.07 | %4 | -11.20 / -9.67 | hayır |
| birlesik_ols_300s | 300 | 0.99 | + | 32.5 | -8.59 | 27.6 | %27 | -0.30 | -10.50 | -15.7 | 0.27 | %3 | -11.06 / -9.94 | hayır |

## 3. Karar

Çıta: test ≥10 gün, ≥10 işlem/gün, net > 0 ve t ≥ 3.0, PF ≥ 1.2, günlerin ≥%60'i pozitif, testin iki yarısı da pozitif.

**Çıtayı geçen aday yok.** Bu veride de taker maliyetini yenecek kısa vadeli kenar göstermiyor.

> Bilgi amaçlıdır, yatırım tavsiyesi değildir.