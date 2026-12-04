# Rastgele strateji üreticisi — 2026-12-04 09:22 UTC

- Veri: Binance arşivi, 60 gün; yıl 1 eğitim (20 gün), yıl 2-3 test (40 gün). Özellikler (15): obi1, obi2, obi3, obi5, akis10, akis60, mom10, mom60, oi300, mom300, mom900, akis300, hacim300, oynaklik300, saat_utc.
- Üretilen strateji: 5000 (tohum 7), tekrarlar atılınca 4695 farklı kural; eğitimde günde ≥10 işlem açan aday: 3758.
- Maliyet ort. 10.20 bp/işlem (2 × taker %0.05 + spread), giriş sinyalden 1 sn sonra.

## 1. Genel tablo

- Eğitimde net kârlı aday: **0 / 3758**; testte net kârlı: **0 / 3758**.
- Komisyon öncesi (brüt) ortalama: eğitim -0.00 bp, test -0.01 bp; en yüksek brüt: eğitim +5.60 bp, test +3.41 bp.
- Eğitimdeki brüt performans testtekini ne kadar öngörüyor (sıra korelasyonu): **ρ = +0.46** (1 = tamamen, 0 = hiç). Pozitifse verideki bir örüntü gerçekten tekrarlanıyor; asıl soru büyüklük: eğitimde en iyi 20'nin brüt ortalaması +2.94 bp → testte +0.50 bp (maliyet ~10.2 bp).

## 2. Eğitimde en iyi 20 strateji → testte (seçim sadece eğitimle yapıldı)

| # | Kural | Eğitim işlem/gün | Eğitim brüt / net (bp) | Test işlem/gün | Test brüt / net (bp) | t | PF | Pozitif gün | Çıta |
|---:|---|---:|---|---:|---|---:|---:|---:|---|
| 1 | SHORT eğer obi3 < %10 VE akis60 > %50 VE mom10 < %99, 900 sn tut | 13 | +5.60 / -4.60 | 17 | +0.65 / -9.55 | -10.3 | 0.32 | %12 | hayır |
| 2 | SHORT eğer obi3 < %10 VE akis10 < %95 VE hacim300 > %1, 900 sn tut | 14 | +5.08 / -5.12 | 18 | +0.68 / -9.52 | -10.8 | 0.31 | %8 | hayır |
| 3 | LONG eğer akis10 > %20 VE mom10 > %5 VE hacim300 > %95, 900 sn tut | 10 | +4.03 / -6.17 | 7 | -0.37 / -10.57 | -4.5 | 0.48 | %19 | hayır |
| 4 | SHORT eğer obi3 < %20 VE mom60 < %98 VE mom900 > %80, 900 sn tut | 14 | +3.81 / -6.39 | 11 | +1.16 / -9.04 | -7.1 | 0.38 | %14 | hayır |
| 5 | LONG eğer hacim300 > %95, 900 sn tut | 10 | +3.58 / -6.62 | 7 | -0.22 / -10.42 | -4.6 | 0.48 | %22 | hayır |
| 6 | LONG eğer obi1 > %50 VE oynaklik300 > %95, 300 sn tut | 12 | +3.12 / -7.08 | 6 | +0.40 / -9.80 | -4.8 | 0.44 | %19 | hayır |
| 7 | SHORT eğer obi2 < %10 VE akis60 < %95 VE akis60 > %80, 900 sn tut | 13 | +2.98 / -7.22 | 17 | +0.52 / -9.68 | -12.0 | 0.27 | %10 | hayır |
| 8 | SHORT eğer obi3 < %30 VE mom60 < %2, 900 sn tut | 12 | +2.95 / -7.25 | 9 | +1.52 / -8.68 | -5.2 | 0.47 | %38 | hayır |
| 9 | SHORT eğer obi3 < %20, 900 sn tut | 25 | +2.75 / -7.45 | 30 | +0.57 / -9.63 | -15.6 | 0.27 | %12 | hayır |
| 10 | SHORT eğer obi1 < %99 VE obi3 < %20, 900 sn tut | 25 | +2.75 / -7.45 | 30 | +0.57 / -9.63 | -15.6 | 0.27 | %12 | hayır |
| 11 | SHORT eğer obi3 < %30 VE oi300 < %70 VE mom900 > %5, 900 sn tut | 30 | +2.56 / -7.64 | 36 | +0.30 / -9.90 | -18.4 | 0.25 | %6 | hayır |
| 12 | SHORT eğer obi2 < %20, 900 sn tut | 29 | +2.47 / -7.73 | 33 | +0.47 / -9.73 | -17.2 | 0.26 | %5 | hayır |
| 13 | SHORT eğer obi2 < %20 VE akis60 < %30 VE mom300 < %99, 900 sn tut | 24 | +2.46 / -7.74 | 30 | +0.18 / -10.02 | -15.7 | 0.25 | %9 | hayır |
| 14 | LONG eğer obi1 < %2 VE oi300 < %95 VE mom900 > %1, 300 sn tut | 10 | +2.40 / -7.80 | 23 | +0.01 / -10.19 | -25.3 | 0.12 | %3 | hayır |
| 15 | SHORT eğer obi2 < %30 VE obi2 > %10, 900 sn tut | 34 | +2.27 / -7.93 | 30 | +0.11 / -10.09 | -15.9 | 0.26 | %8 | hayır |
| 16 | LONG eğer obi1 > %98 VE akis60 > %10 VE oi300 > %1, 300 sn tut | 10 | +2.18 / -8.02 | 18 | -0.45 / -10.65 | -23.9 | 0.09 | %10 | hayır |
| 17 | LONG eğer mom900 < %2, 300 sn tut | 12 | +2.14 / -8.06 | 8 | +2.48 / -7.72 | -5.2 | 0.45 | %17 | hayır |
| 18 | SHORT eğer obi5 < %90 VE hacim300 < %5, 900 sn tut | 11 | +2.01 / -8.19 | 16 | +0.06 / -10.14 | -21.8 | 0.11 | %18 | hayır |
| 19 | SHORT eğer obi2 > %10 VE obi5 < %20, 900 sn tut | 19 | +1.94 / -8.26 | 24 | +1.16 / -9.04 | -11.7 | 0.32 | %7 | hayır |
| 20 | LONG eğer mom60 < %5 VE oynaklik300 > %90, 300 sn tut | 27 | +1.80 / -8.40 | 15 | +0.18 / -10.02 | -8.8 | 0.38 | %14 | hayır |

## 3. Sonradan bakış: testte günde ≥10 işlemle en iyi 5 (gerçekte seçilemezdi)

Bunlar testi gördükten sonra seçildi; eğitimdeki sıraları, önceden bulunamayacaklarını gösterir.

| Kural | Eğitim sırası | Eğitim net (bp) | Test net (bp) | Test işlem/gün |
|---|---:|---:|---:|---:|
| SHORT eğer mom300 > %95 VE mom900 < %70, 900 sn tut | 3746 / 3758 | -12.19 | -8.41 | 11 |
| SHORT eğer mom300 > %95 VE hacim300 > %5, 900 sn tut | 428 / 3758 | -9.95 | -8.58 | 21 |
| LONG eğer obi2 > %70 VE mom60 < %1, 60 sn tut | 851 / 3758 | -10.11 | -8.84 | 11 |
| LONG eğer oi300 < %98 VE mom900 < %1, 60 sn tut | 43 / 3758 | -8.77 | -8.92 | 12 |
| SHORT eğer obi5 < %30 VE mom10 > %99, 300 sn tut | 86 / 3758 | -9.25 | -8.93 | 20 |

## 4. Karar

Çıta (önceden sabit): testte ≥10 işlem/gün, net > 0 ve t ≥ 3.0, PF ≥ 1.2, günlerin ≥%60'i pozitif, testin iki yarısı da pozitif.

**Eğitimde seçilen 20 stratejiden hiçbiri testte çıtayı geçmedi.**

> Bilgi amaçlıdır, yatırım tavsiyesi değildir.