# Donchian 20/10 — nokta-zamanlı (survivorship'siz) evren testi

Kurallar ve çıta: `btc_donchian_pit_backtest.py` başındaki açıklama (sonuç görülmeden yazıldı). Binance spot 1d arşivi, delist edilenler dahil tüm USDT çiftleri; evren her ay önceki 30 günün hacmine göre ilk 10. Funding yok (spot). Bilgi amaçlıdır; yatırım tavsiyesi değildir.

| evren | strateji | maliyet | dönem | yıllık | Sharpe | düşüş | yıllar |
|---|---|---:|---|---:|---:|---:|---|
| Nokta-zamanlı top 10 | Donchian | %0.06 | eğitim 2020–23 | %+63.2 | 1.42 | %44 | 2020: %+109 / 2021: %+201 / 2022: %-29 / 2023: %+58 |
| Nokta-zamanlı top 10 | Donchian | %0.06 | test 2024– | %+14.5 | 0.64 | %27 | 2024: %+43 / 2025: %+14 / 2026: %-9 |
| Nokta-zamanlı top 10 | Donchian | %0.20 | eğitim 2020–23 | %+59.6 | 1.36 | %45 | 2020: %+103 / 2021: %+195 / 2022: %-30 / 2023: %+55 |
| Nokta-zamanlı top 10 | Donchian | %0.20 | test 2024– | %+12.2 | 0.56 | %28 | 2024: %+40 / 2025: %+12 / 2026: %-11 |
| Nokta-zamanlı top 10 | Al-tut EW | %0.06 | eğitim 2020–23 | %+1.5 | 0.48 | %94 | 2020: %+102 / 2021: %+228 / 2022: %-90 / 2023: %+54 |
| Nokta-zamanlı top 10 | Al-tut EW | %0.06 | test 2024– | %-15.9 | 0.09 | %73 | 2024: %+69 / 2025: %-40 / 2026: %-40 |
| Bugünkü sabit 10 coin | Donchian | %0.06 | eğitim 2020–23 | %+127.6 | 2.17 | %36 | 2020: %+118 / 2021: %+736 / 2022: %-24 / 2023: %+93 |
| Bugünkü sabit 10 coin | Donchian | %0.06 | test 2024– | %+20.8 | 0.83 | %29 | 2024: %+91 / 2025: %+4 / 2026: %-12 |
| Bugünkü sabit 10 coin | Donchian | %0.20 | eğitim 2020–23 | %+123.2 | 2.12 | %37 | 2020: %+114 / 2021: %+721 / 2022: %-25 / 2023: %+89 |
| Bugünkü sabit 10 coin | Donchian | %0.20 | test 2024– | %+18.3 | 0.75 | %30 | 2024: %+87 / 2025: %+2 / 2026: %-14 |
| Bugünkü sabit 10 coin | Al-tut EW | %0.06 | eğitim 2020–23 | %+149.2 | 1.52 | %78 | 2020: %+184 / 2021: %+1579 / 2022: %-70 / 2023: %+166 |
| Bugünkü sabit 10 coin | Al-tut EW | %0.06 | test 2024– | %+1.5 | 0.33 | %65 | 2024: %+123 / 2025: %-26 / 2026: %-37 |

## Çıta (nokta-zamanlı, %0.06, test)

- Sharpe ≥ 0.5: GEÇTİ
- yıllık > 0: GEÇTİ
- düşüş < al-tut: GEÇTİ
- test yıllarının ≥ 2'si pozitif: GEÇTİ

**Sonuç: çıtayı GEÇTİ.**

## Evren (yılda bir örnek ay)

- 2020-01: BTC ETH MATIC BNB TRX XRP EOS BCH LTC VET
- 2021-01: BTC ETH XRP LTC BCH LINK BNB ADA DOT XLM
- 2022-01: BTC ETH LUNA BNB MATIC SAND SHIB SOL GALA XRP
- 2023-01: BTC ETH DOGE XRP BNB LTC MATIC SOL HOOK LINK
- 2024-01: BTC ETH SOL ORDI BNB AVAX XRP DOGE ADA OP
- 2025-01: BTC ETH XRP DOGE SOL PEPE BNB SUI TRX ADA
- 2026-01: BTC ETH SOL ZEC XRP BNB DOGE SUI TRX ASTER

Bugünkü listede olmayıp bir dönem top 10'a girenler: 1000SATS APE APT ARB ASTER ATOM AXS BANK BCH BOME BTT CFX CHIP CHZ CYBER DASH DEXE DOGS DOT EDU ENA ENJ EOS ETC FET FF FIL FLOKI FTM FTT GALA GIGGLE GMT HIFI HOOK ID LOOM LRC LTC LUNA LUNC MANA MASK MATIC NEAR NEIRO NOT OG OP ORDI PENGU PEOPLE PEPE RE RNDR SAND SEI SENT SHIB SLP SNDKB SUI SUSHI SXP TAO THETA TLM TRB TRUMP TUT UNI VET WIF WIN WLD WLFI XAUT XLM XPL XTZ YFI YFII YGG ZEC ZIL 币安人生


## Yorum (sonuç görüldükten sonra yazıldı)

- **Survivorship etkisi büyük ama adayı öldürmüyor.** Aynı spot veri ve kodla, bugünkü sabit 10 coinden nokta-zamanlı evrene geçince eğitim yıllığı %+128 → %+63, test Sharpe'ı 0.83 → 0.64, test yıllığı %+21 → %+15'e düşüyor. Test çıtası yine geçiliyor (Sharpe 0.64, düşüş %27 vs al-tut %73, yıllar +43/+14/−9).
- **Al-tut ile fark daha belirgin:** nokta-zamanlı evrende al-tut testte yıllık %−16 (düşüş %73); "o ayın top 10'unu al" stratejisi zarar ederken Donchian filtresi zararın çoğunu kesiyor. Getirinin büyük kısmı kazançtan çok düşüşten kaçınmadan geliyor.
- **Zayıf yanlar:** test Sharpe 0.64, ~2.9 yıl → t ≈ 1.1 (literatürün t ≥ 3 çıtasının çok altında); 2026 yine negatif. Evren hacim vekili (piyasa değeri değil); XAUT (altın token) hariç tutulmadı (PAXG gibi tutulmalıydı, etkisi küçük olmalı). Spot, funding yok; perp'te long funding öder (yılda birkaç %). 
- **Sonuç:** Donchian 20/10 survivorship düzeltmesinden sonra da depodaki tek "aday" olarak kalıyor; kanıt değil. Sanal hesapta ileri test önerisi değişmiyor.
