# RSI stopsuz giriş + kademeli kâr stopu testi — 2026-12-04 11:52 UTC

Kural: RSI(14) < alt eşik → long, > üst eşik → short; başta stop yok; kâr A% olunca stop girişe, sonra en iyi fiyattan T% geride iz süren stop. 1x kaldıraç, tek pozisyon. Maliyet: giriş 6 bp + çıkış 8 bp + funding.

- Veri: BTCUSDT futures 15m mum, 2020-01 → 2026-12. Eğitim 2020–2023 (A/T burada seçildi), test 2024–2026 (1068 gün).
- Aynı dönemde al-tut: eğitim +489%, test +25%.
- 'En kötü ara zarar': stopsuz bekleyişte pozisyonun gördüğü en büyük zarar. 1x'te bile hesabın bu kadarı geçici olarak eriyor; 5x kaldıraçta −%20'yi geçen her değer tasfiye demek.

## 1. Test dönemi 2024–2026 (A/T eğitimde seçildi)

| Kural | İşlem | Kazanan | Net/işlem | t | Toplam (bileşik) | Maks. düşüş | En kötü ara zarar | En uzun tutma (gün) | Sonda | Yıllar (net toplam) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| 15m RSI<10 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | 11 | %82 | -8.42% | -0.9 | -100% | %100 | -100% | 1043 | TASFİYE | 2024: -93% |
| 15m RSI<10 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 | 10 | %60 | -9.75% | -1.0 | -100% | %100 | -100% | 1030 | TASFİYE | 2024: -97% |
| 15m RSI<20 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | 10 | %70 | -9.38% | -0.9 | -100% | %100 | -100% | 1030 | TASFİYE | 2024: -94% |
| 15m RSI<20 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 | 75 | %56 | -0.01% | -0.0 | -8% | %73 | -73% | 456 | açık kaldı | 2024: +21%, 2026: -22% |
| 15m RSI<30 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | 17 | %82 | -5.26% | -0.9 | -100% | %100 | -100% | 1029 | TASFİYE | 2024: -89% |
| 15m RSI<30 long / >80 short, kâr %3'de girişe stop, iz %5 | 36 | %39 | +1.20% | +0.5 | -0% | %58 | -58% | 420 | açık kaldı | 2024: +90%, 2025: -46% |
| 1h RSI<10 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | 12 | %58 | -7.95% | -0.9 | -100% | %100 | -100% | 1030 | TASFİYE | 2024: -95% |
| 1h RSI<10 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 | 32 | %78 | +0.55% | +2.6 | +19% | %40 | -39% | 210 | - | 2024: +8%, 2025: +5%, 2026: +5% |
| 1h RSI<20 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | 12 | %58 | -7.95% | -0.9 | -100% | %100 | -100% | 1030 | TASFİYE | 2024: -95% |
| 1h RSI<20 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 | 66 | %65 | +0.41% | +3.3 | +30% | %39 | -39% | 210 | - | 2024: +8%, 2025: +9%, 2026: +9% |
| 1h RSI<30 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | 12 | %67 | -7.87% | -0.9 | -100% | %100 | -100% | 1030 | TASFİYE | 2024: -94% |
| 1h RSI<30 long / >80 short, kâr %2'de girişe stop, iz %5 | 35 | %29 | +0.91% | +0.4 | -8% | %57 | -57% | 419 | açık kaldı | 2024: +70%, 2025: -38% |
| 4h RSI<10 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | 11 | %64 | -8.75% | -1.0 | -100% | %100 | -100% | 1030 | TASFİYE | 2024: -96% |
| 4h RSI<10 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 | 2 | %0 | -50.06% | -1.0 | -100% | %100 | -100% | 1029 | TASFİYE | 2024: -100% |
| 4h RSI<20 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | 11 | %64 | -8.75% | -1.0 | -100% | %100 | -100% | 1030 | TASFİYE | 2024: -96% |
| 4h RSI<20 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 | 2 | %0 | -50.06% | -1.0 | -100% | %100 | -100% | 1029 | TASFİYE | 2024: -100% |
| 4h RSI<30 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | 17 | %76 | -5.39% | -0.9 | -100% | %100 | -100% | 1030 | TASFİYE | 2024: -92% |
| 4h RSI<30 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 | 8 | %75 | -11.94% | -0.9 | -100% | %100 | -100% | 1029 | TASFİYE | 2024: -96% |
| 1d RSI<10 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | 2 | %0 | -50.01% | -1.0 | -100% | %100 | -100% | 1027 | TASFİYE | 2024: -100% |
| 1d RSI<10 long / >80 short, kâr %0.5'de girişe stop, iz %5 | 16 | %6 | +0.61% | +0.8 | +10% | %22 | -20% | 86 | - | 2024: -2%, 2026: +12% |
| 1d RSI<20 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | 2 | %0 | -50.01% | -1.0 | -100% | %100 | -100% | 1027 | TASFİYE | 2024: -100% |
| 1d RSI<20 long / >80 short, kâr %0.5'de girişe stop, iz %5 | 20 | %5 | +0.39% | +0.6 | +7% | %23 | -20% | 86 | - | 2024: -2%, 2026: +10% |
| 1d RSI<30 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | 2 | %0 | -50.01% | -1.0 | -100% | %100 | -100% | 1027 | TASFİYE | 2024: -100% |
| 1d RSI<30 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 | 42 | %64 | -0.41% | -0.6 | -19% | %29 | -29% | 84 | açık kaldı | 2024: +4%, 2025: +2%, 2026: -23% |

## 2. Eğitim dönemi 2020–2023 (seçimin yapıldığı veri — iyimser)

| Kural | İşlem | Kazanan | Net/işlem | t | Toplam (bileşik) | Maks. düşüş | En kötü ara zarar | En uzun tutma (gün) | Sonda | Yıllar (net toplam) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| 15m RSI<10 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | 11 | %73 | -7.91% | -0.8 | -100% | %100 | -100% | 1382 | TASFİYE | 2020: -87% |
| 15m RSI<10 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 | 11 | %55 | -8.60% | -0.9 | -100% | %100 | -100% | 1369 | TASFİYE | 2020: -95% |
| 15m RSI<20 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | 17 | %65 | -4.34% | -0.7 | -100% | %100 | -100% | 1382 | TASFİYE | 2020: -74% |
| 15m RSI<20 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 | 24 | %62 | -2.71% | -0.6 | -100% | %100 | -100% | 1369 | TASFİYE | 2020: -65% |
| 15m RSI<30 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | 30 | %47 | -3.10% | -0.9 | -100% | %100 | -100% | 1382 | TASFİYE | 2020: -93% |
| 15m RSI<30 long / >80 short, kâr %3'de girişe stop, iz %5 | 71 | %51 | +2.58% | +2.6 | +352% | %77 | -77% | 781 | açık kaldı | 2020: +177%, 2021: +7% |
| 1h RSI<10 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | 34 | %47 | -2.53% | -0.8 | -100% | %100 | -100% | 1342 | TASFİYE | 2020: -86% |
| 1h RSI<10 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 | 14 | %79 | -6.47% | -0.9 | -100% | %100 | -100% | 1342 | TASFİYE | 2020: -91% |
| 1h RSI<20 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | 31 | %77 | -2.80% | -0.9 | -100% | %100 | -100% | 1259 | TASFİYE | 2020: -87% |
| 1h RSI<20 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 | 18 | %56 | -5.18% | -0.9 | -100% | %100 | -100% | 1259 | TASFİYE | 2020: -93% |
| 1h RSI<30 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | 47 | %79 | -1.73% | -0.8 | -100% | %100 | -100% | 1259 | TASFİYE | 2020: -81% |
| 1h RSI<30 long / >80 short, kâr %2'de girişe stop, iz %5 | 68 | %43 | +1.41% | +1.5 | +103% | %76 | -76% | 776 | açık kaldı | 2020: +108%, 2021: -12% |
| 4h RSI<10 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | 20 | %70 | -4.29% | -0.8 | -100% | %100 | -100% | 1342 | TASFİYE | 2020: -86% |
| 4h RSI<10 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 | 14 | %57 | -7.06% | -1.0 | -100% | %100 | -100% | 1166 | TASFİYE | 2020: -99% |
| 4h RSI<20 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | 28 | %71 | -2.83% | -0.8 | -100% | %100 | -100% | 1342 | TASFİYE | 2020: -79% |
| 4h RSI<20 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 | 23 | %65 | -3.96% | -0.9 | -100% | %100 | -100% | 1166 | TASFİYE | 2020: -91% |
| 4h RSI<30 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | 39 | %74 | -2.05% | -0.8 | -100% | %100 | -100% | 1254 | TASFİYE | 2020: -80% |
| 4h RSI<30 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 | 37 | %73 | -2.41% | -0.9 | -100% | %100 | -100% | 1166 | TASFİYE | 2020: -89% |
| 1d RSI<10 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | 43 | %77 | -1.65% | -0.7 | -100% | %100 | -100% | 1152 | TASFİYE | 2020: -71% |
| 1d RSI<10 long / >80 short, kâr %0.5'de girişe stop, iz %5 | 32 | %16 | +0.14% | +0.2 | +1% | %32 | -31% | 64 | açık kaldı | 2020: +5%, 2021: +21%, 2023: -21% |
| 1d RSI<20 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | 44 | %75 | -1.64% | -0.7 | -100% | %100 | -100% | 1152 | TASFİYE | 2020: -72% |
| 1d RSI<20 long / >80 short, kâr %0.5'de girişe stop, iz %5 | 35 | %14 | +0.08% | +0.1 | -1% | %32 | -31% | 64 | açık kaldı | 2020: +3%, 2021: +21%, 2023: -21% |
| 1d RSI<30 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | 49 | %71 | -1.52% | -0.7 | -100% | %100 | -100% | 1152 | TASFİYE | 2020: -75% |
| 1d RSI<30 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 | 82 | %78 | +0.22% | +0.7 | +16% | %32 | -32% | 65 | açık kaldı | 2020: +10%, 2021: +14%, 2022: +9%, 2023: -14% |

## 3. Test döneminde long / short ayrımı

| Kural | İşlem | Kazanan | Net/işlem | t | Toplam (bileşik) | Maks. düşüş | En kötü ara zarar | En uzun tutma (gün) | Sonda | Yıllar (net toplam) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| 15m RSI<10 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 — sadece long | 0 | %0 | +0.00% | +0.0 | +0% | %0 | +0% | 0 | - |  |
| 15m RSI<10 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 — sadece short | 11 | %82 | -8.42% | -0.9 | -100% | %100 | -100% | 1043 | TASFİYE | 2024: -93% |
| 15m RSI<10 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 — sadece long | 0 | %0 | +0.00% | +0.0 | +0% | %0 | +0% | 0 | - |  |
| 15m RSI<10 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 — sadece short | 10 | %60 | -9.75% | -1.0 | -100% | %100 | -100% | 1030 | TASFİYE | 2024: -97% |
| 15m RSI<20 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 — sadece long | 2 | %50 | +0.02% | +0.0 | +0% | %13 | -13% | 26 | - | 2024: +0% |
| 15m RSI<20 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 — sadece short | 8 | %75 | -11.73% | -0.9 | -100% | %100 | -100% | 1030 | TASFİYE | 2024: -94% |
| 15m RSI<20 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 — sadece long | 26 | %50 | -1.08% | -0.8 | -30% | %35 | -35% | 97 | açık kaldı | 2024: +1%, 2026: -29% |
| 15m RSI<20 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 — sadece short | 49 | %59 | +0.55% | +2.4 | +30% | %73 | -73% | 456 | - | 2024: +21%, 2026: +6% |
| 15m RSI<30 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 — sadece long | 8 | %88 | +0.50% | +1.7 | +4% | %14 | -14% | 27 | - | 2024: +4% |
| 15m RSI<30 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 — sadece short | 9 | %78 | -10.37% | -0.9 | -100% | %100 | -100% | 1029 | TASFİYE | 2024: -93% |
| 15m RSI<30 long / >80 short, kâr %3'de girişe stop, iz %5 — sadece long | 30 | %37 | +1.00% | +0.4 | -12% | %58 | -58% | 420 | açık kaldı | 2024: +76%, 2025: -46% |
| 15m RSI<30 long / >80 short, kâr %3'de girişe stop, iz %5 — sadece short | 6 | %50 | +2.25% | +1.3 | +14% | %6 | -6% | 5 | - | 2024: +13% |
| 1h RSI<10 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 — sadece long | 0 | %0 | +0.00% | +0.0 | +0% | %0 | +0% | 0 | - |  |
| 1h RSI<10 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 — sadece short | 12 | %58 | -7.95% | -0.9 | -100% | %100 | -100% | 1030 | TASFİYE | 2024: -95% |
| 1h RSI<10 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 — sadece long | 0 | %0 | +0.00% | +0.0 | +0% | %0 | +0% | 0 | - |  |
| 1h RSI<10 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 — sadece short | 32 | %78 | +0.55% | +2.6 | +19% | %40 | -39% | 210 | - | 2024: +8%, 2025: +5%, 2026: +5% |
| 1h RSI<20 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 — sadece long | 0 | %0 | +0.00% | +0.0 | +0% | %0 | +0% | 0 | - |  |
| 1h RSI<20 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 — sadece short | 12 | %58 | -7.95% | -0.9 | -100% | %100 | -100% | 1030 | TASFİYE | 2024: -95% |
| 1h RSI<20 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 — sadece long | 40 | %57 | +0.28% | +2.4 | +12% | %26 | -26% | 93 | - | 2024: -0%, 2025: +4%, 2026: +7% |
| 1h RSI<20 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 — sadece short | 26 | %77 | +0.61% | +2.4 | +17% | %40 | -39% | 210 | - | 2024: +8%, 2025: +5%, 2026: +2% |
| 1h RSI<30 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 — sadece long | 7 | %71 | +0.30% | +1.6 | +2% | %12 | -12% | 26 | - | 2024: +2% |
| 1h RSI<30 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 — sadece short | 5 | %60 | -19.32% | -1.0 | -100% | %100 | -100% | 1030 | TASFİYE | 2024: -97% |
| 1h RSI<30 long / >80 short, kâr %2'de girişe stop, iz %5 — sadece long | 31 | %26 | +0.82% | +0.3 | -14% | %57 | -57% | 419 | açık kaldı | 2024: +63%, 2025: -38% |
| 1h RSI<30 long / >80 short, kâr %2'de girişe stop, iz %5 — sadece short | 4 | %50 | +1.57% | +1.0 | +6% | %6 | -6% | 2 | - | 2024: +6% |
| 4h RSI<10 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 — sadece long | 0 | %0 | +0.00% | +0.0 | +0% | %0 | +0% | 0 | - |  |
| 4h RSI<10 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 — sadece short | 11 | %64 | -8.75% | -1.0 | -100% | %100 | -100% | 1030 | TASFİYE | 2024: -96% |
| 4h RSI<10 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 — sadece long | 0 | %0 | +0.00% | +0.0 | +0% | %0 | +0% | 0 | - |  |
| 4h RSI<10 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 — sadece short | 2 | %0 | -50.06% | -1.0 | -100% | %100 | -100% | 1029 | TASFİYE | 2024: -100% |
| 4h RSI<20 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 — sadece long | 0 | %0 | +0.00% | +0.0 | +0% | %0 | +0% | 0 | - |  |
| 4h RSI<20 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 — sadece short | 11 | %64 | -8.75% | -1.0 | -100% | %100 | -100% | 1030 | TASFİYE | 2024: -96% |
| 4h RSI<20 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 — sadece long | 0 | %0 | +0.00% | +0.0 | +0% | %0 | +0% | 0 | - |  |
| 4h RSI<20 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 — sadece short | 2 | %0 | -50.06% | -1.0 | -100% | %100 | -100% | 1029 | TASFİYE | 2024: -100% |
| 4h RSI<30 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 — sadece long | 6 | %100 | +0.77% | +3.0 | +5% | %3 | -3% | 1 | - | 2024: +5% |
| 4h RSI<30 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 — sadece short | 11 | %64 | -8.75% | -1.0 | -100% | %100 | -100% | 1030 | TASFİYE | 2024: -96% |
| 4h RSI<30 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 — sadece long | 6 | %100 | +0.77% | +3.0 | +5% | %3 | -3% | 1 | - | 2024: +5% |
| 4h RSI<30 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 — sadece short | 2 | %0 | -50.06% | -1.0 | -100% | %100 | -100% | 1029 | TASFİYE | 2024: -100% |
| 1d RSI<10 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 — sadece long | 0 | %0 | +0.00% | +0.0 | +0% | %0 | +0% | 0 | - |  |
| 1d RSI<10 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 — sadece short | 2 | %0 | -50.01% | -1.0 | -100% | %100 | -100% | 1027 | TASFİYE | 2024: -100% |
| 1d RSI<10 long / >80 short, kâr %0.5'de girişe stop, iz %5 — sadece long | 0 | %0 | +0.00% | +0.0 | +0% | %0 | +0% | 0 | - |  |
| 1d RSI<10 long / >80 short, kâr %0.5'de girişe stop, iz %5 — sadece short | 16 | %6 | +0.61% | +0.8 | +10% | %22 | -20% | 86 | - | 2024: -2%, 2026: +12% |
| 1d RSI<20 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 — sadece long | 0 | %0 | +0.00% | +0.0 | +0% | %0 | +0% | 0 | - |  |
| 1d RSI<20 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 — sadece short | 2 | %0 | -50.01% | -1.0 | -100% | %100 | -100% | 1027 | TASFİYE | 2024: -100% |
| 1d RSI<20 long / >80 short, kâr %0.5'de girişe stop, iz %5 — sadece long | 4 | %0 | -0.49% | -1.4 | -2% | %8 | -7% | 3 | - | 2026: -2% |
| 1d RSI<20 long / >80 short, kâr %0.5'de girişe stop, iz %5 — sadece short | 16 | %6 | +0.61% | +0.8 | +10% | %22 | -20% | 86 | - | 2024: -2%, 2026: +12% |
| 1d RSI<30 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 — sadece long | 0 | %0 | +0.00% | +0.0 | +0% | %0 | +0% | 0 | - |  |
| 1d RSI<30 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 — sadece short | 2 | %0 | -50.01% | -1.0 | -100% | %100 | -100% | 1027 | TASFİYE | 2024: -100% |
| 1d RSI<30 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 — sadece long | 26 | %73 | -0.78% | -0.8 | -22% | %29 | -29% | 28 | açık kaldı | 2024: +3%, 2025: +2%, 2026: -25% |
| 1d RSI<30 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 — sadece short | 16 | %50 | +0.20% | +1.4 | +3% | %20 | -20% | 84 | - | 2024: +1%, 2026: +2% |

## 4. Her yıl ayrı, sıfırdan başlayan hesap (aynı A/T)

Kural her yıl başında yeni bir hesapla çalıştırılır; 'T' = o yıl hesap tasfiye oldu.

| Kural | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | Tasfiye olan yıl |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 15m RSI<10 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | **T** | **T** | +75% | **T** | **T** | +32% | +32% | 4 / 7 |
| 15m RSI<10 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 | **T** | **T** | -55% | **T** | **T** | +17% | +15% | 4 / 7 |
| 15m RSI<20 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | **T** | **T** | -44% | **T** | **T** | +39% | +29% | 4 / 7 |
| 15m RSI<20 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 | **T** | -21% | -57% | **T** | -16% | +21% | -46% | 2 / 7 |
| 15m RSI<30 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | **T** | +122% | -54% | **T** | **T** | +16% | -42% | 3 / 7 |
| 15m RSI<30 long / >80 short, kâr %3'de girişe stop, iz %5 | +382% | +6% | -68% | +37% | +103% | -14% | -44% | 0 / 7 |
| 1h RSI<10 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | **T** | **T** | +35% | **T** | **T** | +21% | +19% | 4 / 7 |
| 1h RSI<10 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 | **T** | +8% | +4% | **T** | +9% | +5% | +5% | 2 / 7 |
| 1h RSI<20 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | **T** | **T** | -51% | **T** | **T** | +25% | +18% | 4 / 7 |
| 1h RSI<20 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 | **T** | -25% | -55% | **T** | +8% | +10% | +9% | 2 / 7 |
| 1h RSI<30 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | **T** | -8% | -61% | **T** | **T** | +26% | -44% | 3 / 7 |
| 1h RSI<30 long / >80 short, kâr %2'de girişe stop, iz %5 | +174% | -0% | -62% | **T** | +68% | +5% | -47% | 1 / 7 |
| 4h RSI<10 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | **T** | +17% | +16% | **T** | **T** | +5% | +11% | 3 / 7 |
| 4h RSI<10 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 | **T** | +4% | +1% | **T** | **T** | +4% | +2% | 3 / 7 |
| 4h RSI<20 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | **T** | +20% | +30% | **T** | **T** | +4% | +12% | 3 / 7 |
| 4h RSI<20 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 | **T** | +8% | +16% | **T** | **T** | +4% | +3% | 3 / 7 |
| 4h RSI<30 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | **T** | +32% | -64% | **T** | **T** | +14% | -44% | 3 / 7 |
| 4h RSI<30 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 | **T** | +20% | -63% | **T** | **T** | +15% | -45% | 3 / 7 |
| 1d RSI<10 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | **T** | +12% | +1% | **T** | **T** | +4% | +2% | 3 / 7 |
| 1d RSI<10 long / >80 short, kâr %0.5'de girişe stop, iz %5 | +4% | +22% | +0% | -21% | -2% | +0% | +12% | 0 / 7 |
| 1d RSI<20 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | **T** | +12% | +1% | **T** | **T** | +4% | +1% | 3 / 7 |
| 1d RSI<20 long / >80 short, kâr %0.5'de girişe stop, iz %5 | +3% | +22% | +0% | -21% | -2% | +0% | +10% | 0 / 7 |
| 1d RSI<30 long / >70 short, kâr %0.5'de girişe stop, iz %0.5 | **T** | +21% | +10% | **T** | **T** | +6% | -24% | 3 / 7 |
| 1d RSI<30 long / >80 short, kâr %0.5'de girişe stop, iz %0.5 | +10% | +15% | +9% | -16% | +4% | +2% | -24% | 0 / 7 |

## 5. Karar

Çıta (önceden sabit): testte ≥30 işlem, bileşik toplam > 0, işlem başı t ≥ 2.0, testteki yılların ≥2'si pozitif.

- Çıtayı geçen: **2 / 24**: 1h RSI<10 long / >80 short, kâr %0.5'de girişe stop, iz %0.5; 1h RSI<20 long / >80 short, kâr %0.5'de girişe stop, iz %0.5
  - 1h RSI<10 long / >80 short, kâr %0.5'de girişe stop, iz %0.5: aynı kural eğitim hesabını TASFİYE etti; yıllık ayrı hesaplarda 2 / 7 yıl tasfiye; testte en kötü ara zarar -39% (bu, 2.6x ve üstü kaldıraçta tasfiye demek).
  - 1h RSI<20 long / >80 short, kâr %0.5'de girişe stop, iz %0.5: aynı kural eğitim hesabını TASFİYE etti; yıllık ayrı hesaplarda 2 / 7 yıl tasfiye; testte en kötü ara zarar -39% (bu, 2.6x ve üstü kaldıraçta tasfiye demek).
- En sık işlem açan varyant testte günde 0.07 işlem açtı (hedef: günde onlarca).
- 24 varyantın 20'i en az bir yıl hesabı tasfiye etti (1x kaldıraçta bile).

**Sonuç: stopsuz giriş, fiyat aylarca ters gittiğinde hesabı sıfırlıyor (özellikle boğa yıllarında short). Testte geçen varyantlar da aynı kuralla başka yıllarda tasfiye oldu; tutarlı ve güvenli bir kural yok.**

> Bilgi amaçlıdır, yatırım tavsiyesi değildir.