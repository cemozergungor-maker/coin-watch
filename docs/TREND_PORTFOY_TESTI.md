# Günlük trend takibi — 10 coinlik portföy — 2026-12-08 20:18 UTC

- Kural: son L günün getirisi > 0 → LONG; değilse **LO**: nakit, **LS**: SHORT. Her coin sermayenin 1/10'u, kaldıraçsız.
- Maliyet: pozisyon değişiminde %0.06 (taker + kayma). Gerçek funding dahil. Eğitim 2020–2023, test 2024–2026.
- Seçim: eğitim Sharpe'ı en yüksek varyant → **L=20, LO**. Çıta: test Sharpe ≥ 0.5, getiri > 0, düşüş al-tut'tan küçük, test yıllarının ≥2'si pozitif.

| Varyant | Eğitim yıllık | Eğitim Sharpe | Eğitim maks. düşüş | **Test yıllık** | **Test Sharpe** | Test maks. düşüş | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | Pozisyon değişimi/ay |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| L=20 LO ⭐ | %+100.6 | 1.69 | %56 | **%+12.4** | **0.51** | %42 | %+131.6 | %+568.5 | %-44.0 | %+86.9 | %+68.7 | %-12.6 | %-4.5 | 29.4 |
| L=20 LS | %+41.1 | 0.86 | %64 | **%+10.9** | **0.46** | %50 | %+123.4 | %+112.3 | %-34.0 | %+26.7 | %+25.0 | %-18.9 | %+33.5 | 58.8 |
| L=60 LO | %+101.8 | 1.51 | %57 | **%+18.2** | **0.63** | %35 | %+64.1 | %+918.8 | %-39.1 | %+63.2 | %+68.6 | %-3.3 | %-0.0 | 16.1 |
| L=60 LS | %+52.7 | 0.98 | %72 | **%+25.3** | **0.70** | %45 | %+3.4 | %+630.5 | %-27.6 | %-0.4 | %+28.4 | %+3.7 | %+45.3 | 32.3 |
| L=120 LO | %+98.7 | 1.48 | %55 | **%+1.1** | **0.24** | %53 | %+73.5 | %+491.3 | %-19.8 | %+89.6 | %+74.9 | %-21.6 | %-24.6 | 8.7 |
| L=120 LS | %+71.2 | 1.17 | %71 | **%-6.2** | **0.13** | %56 | %+51.0 | %+248.0 | %+22.8 | %+33.4 | %+39.4 | %-26.1 | %-19.6 | 17.4 |
| Al-tut (eşit ağırlık) | %+134.2 | 1.45 | %78 | **%-0.6** | **0.29** | %66 | %+119.4 | %+1580.0 | %-69.2 | %+166.0 | %+122.7 | %-25.9 | %-40.5 | 0.0 |

## Karar

- Seçilen L=20 LO: test yıllık %+12.4, Sharpe 0.51, maks. düşüş %42 (al-tut %66), pozitif test yılı 1/3 → **çıtayı geçmedi**
- 130 USDT ile: coin başına 13 USDT. Vadelide BTC (50), ETH ve LINK (20) en küçük emrin altında; spotta (en küçük ~5 USDT) LO varyantı uygulanabilir ama spot komisyonu daha yüksek (%0.1).

> Bilgi amaçlıdır, yatırım tavsiyesi değildir.