# İlerleme günlüğü

- 01:20 UTC — plan.md yazıldı (tur 1: H1–H5, 59 varyant, çıtalar). Araştırmacı alt ajan başlatıldı.
- 01:34 UTC — Tur 1 bitti (`btc_ceo_daily1_backtest.py`, `sonuclar.md`). Seçilen 4 varyantın 4'ü testte negatif:
  H1 kesitsel k=28 n=2 mom −%0.005/gün, H2 gün içi h=1 rev +%0.027/gün (test yıllık −%0.6, 2026 −%52), H3 hacim tersi
  −%0.008/gün (işlemli gün %18), H4 funding D=3 n=2 −%0.031/gün. Eğitimde en iyi varyant bile +%0.32/gün.
  %1/gün için H2'ye 36x kaldıraç gerekir → 130 USDT 1.25 USDT'ye iner, 53 tasfiye.
- Araştırmacı: hakemli kaynaklarda maliyet sonrası Sharpe ~1–2 (çoğu haftalık, çok coinli). Kenar kaynakları: momentum,
  taşıma (funding). Günlük %1'e yaklaşan hakemli sonuç yok.
- 01:40 UTC — Tur 2 planı yazıldı (R2a evren dışı funding taşıma, R2b saat bloğu).
- 01:45 UTC — Tur 2 bitti (`btc_ceo_round2_backtest.py`, `tur2.md`): R2a yeni 10 coinde doğrulanmadı (0/3), R2b saat bloğu
  eğitimde bile ~0, testte −%0.13/gün. Gerekli Sharpe tablosu: %1/gün için ≥4–5.
- Risk ajanı: sonuç geçerli; yanlış negatif hatası yok. Fonlama arbitrajının Sharpe ~10'u şişkin (8 saatlik örnekleme,
  1x short 2024'te tasfiye riski) → "küçük, kırılgan".
- Karar: 2 turda dur. Hedef farkı 30–100x; yeni kenar kaynağı kalmadı (önceki ~10.000 kural dahil). Rapor yazıldı.
