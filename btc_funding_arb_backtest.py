#!/usr/bin/env python3
"""
btc_funding_arb_backtest.py — Fonlama (funding) arbitrajı: spot LONG + vadeli (perp) SHORT, eşit miktar.
Fiyat yönünden bağımsız; kazanç = short tarafın aldığı funding − maliyet ± spot/perp fiyat farkı (baz) değişimi.

Veri: Binance gerçek funding geçmişi (/fapi/v1/fundingRate), spot 1h kapanışları (api.binance.com),
perp 15m kapanışları (.cache_hist önbelleği). 10 coin, 2020-01 → 2026-12-04. Sadece yerelde (fapi Türkiye'den).

Strateji (sonuç görülmeden sabit):
  A  Hep açık: her takvim yılı başında aç, yıl sonunda kapat (yılda 1 gidiş-dönüş maliyeti).
  B  Funding filtreli: son 9 funding'in (≈3 gün) ortalaması > %0.01 (8 saatlikte ≈ yıllık %11) ise aç,
     ortalama < 0 olunca kapat. Karar sadece geçmiş funding'le (ileriye bakılmaz).
Maliyet: aç + kapa = spot taker %0.1 ×2 + perp taker %0.05 ×2 = notional'ın %0.3'ü (%0.15 açarken, %0.15 kapatırken).
Sermaye: spot notional N + perp teminatı N/L. L=1 (tasfiye riski yok sayılabilir) ve L=3 (fiyat ~%30 yükselirse
  teminat eklemek gerekir; burada ek maliyet yok sayıldı, iyimser).
Yıllık getiri (APR) = net kâr / sermaye, yıl yıl. Eğitim 2020–2023, test 2024–2026.
Başarı (önceden sabit): L=1'de testte medyan coin APR > %3 (USDT faizi civarı) VE 10 coinin ≥7'sinde test
  yıllarının hepsi net pozitif.
130 USDT pratikliği: L=1'de N = 65 USDT; coinin perp en küçük emir tutarı (exchangeInfo) N'den büyükse açılamaz.

Kullanım: python btc_funding_arb_backtest.py   Çıktı: ekrana ve docs/FUNDING_ARB_TESTI.md
Bilgi amaçlıdır; yatırım tavsiyesi değildir.
"""
import time
from datetime import datetime, timezone

import numpy as np
import requests

import btc_hf_lib as hl
import btc_multi15_backtest as mb
import btc_patterns_backtest as pb
import btc_strategy_gen_slow as gs

REPORT = gs.BASE_DIR / "docs" / "FUNDING_ARB_TESTI.md"
SPOT = "https://api.binance.com"
COST_SIDE = 0.15 / 100          # açarken veya kapatırken notional'a oran
OPEN_AVG, N_AVG = 0.0001, 9      # %0.01 / funding, son 9 funding
YEARS = list(range(2020, 2027))
CAPITAL = 130.0


def fundings(sym):
    f = gs.CACHE / f"{sym}_funding_2020_2026-12-04.npz"
    if f.exists():
        d = np.load(f)
        return d["t"], d["r"]
    fr, s = [], gs.START
    while s < gs.END:
        part = hl._get("/fapi/v1/fundingRate", {"symbol": sym, "startTime": s, "endTime": gs.END - 1, "limit": 1000})
        if not part:
            break
        fr += [(int(x["fundingTime"]), float(x["fundingRate"])) for x in part]
        s = part[-1]["fundingTime"] + 1
        time.sleep(0.3)
    a = np.array(fr)
    t, r = a[:, 0].astype(np.int64), a[:, 1]
    np.savez(f, t=t, r=r)
    return t, r


def spot_1h(sym):
    f = gs.CACHE / f"{sym}_spot1h_2020_2026-12-04.npz"
    if f.exists():
        d = np.load(f)
        return d["t"], d["c"]
    rows, s = [], gs.START - 86_400_000
    while s < gs.END:
        for att in range(6):
            try:
                r = requests.get(SPOT + "/api/v3/klines", params={"symbol": sym, "interval": "1h", "limit": 1000,
                                                                 "startTime": s, "endTime": gs.END - 1}, timeout=30)
                if r.status_code == 200:
                    break
            except requests.RequestException:
                pass
            time.sleep(5 * (att + 1))
        part = r.json()
        if not part:
            break
        rows += [(k[0], float(k[4])) for k in part]
        s = part[-1][0] + 3_600_000
        time.sleep(0.2)
    a = np.array(rows)
    t, c = a[:, 0].astype(np.int64), a[:, 1]
    np.savez(f, t=t, c=c)
    return t, c


def min_notional(sym):
    try:
        info = requests.get(hl.FAPI + "/fapi/v1/exchangeInfo", timeout=30).json()
        for s in info["symbols"]:
            if s["symbol"] == sym:
                return float(next(x for x in s["filters"] if x["filterType"] == "MIN_NOTIONAL")["notional"])
    except Exception:
        pass
    return float("nan")


def series(sym):
    """Her funding anında: funding oranı, spot ve perp fiyatı (funding anında kapanan mumun kapanışı)."""
    ft, fr = fundings(sym)
    st, sc = spot_1h(sym)
    D = mb.load(sym)
    pt, pc = D["t"], D["c"]
    js = np.searchsorted(st + 3_600_000, ft, side="right") - 1      # funding anına kadar kapanmış son spot 1h
    jp = np.searchsorted(pt + mb.M15, ft, side="right") - 1         # ... son perp 15m
    ok = (js >= 0) & (jp >= 0) & (ft >= max(st[0], pt[0]) + 3_600_000)
    ft, fr, S, P = ft[ok], fr[ok], sc[js[ok]], pc[jp[ok]]
    # bayat fiyatları at (spot veya perp mumu 2 saatten eski ise)
    fresh = (ft - st[js[ok]] <= 2 * 3_600_000) & (ft - pt[jp[ok]] <= 2 * 3_600_000)
    return ft[fresh], fr[fresh], S[fresh], P[fresh]


def simulate(ft, fr, S, P, mode, L):
    """Dönüş: {yıl: (net_kâr/sermaye, açık funding sayısı, işlem sayısı)}, toplam açık oranı."""
    yr = np.array([datetime.fromtimestamp(x / 1000, timezone.utc).year for x in ft])
    out = {}
    for y in YEARS:
        idx = np.flatnonzero(yr == y)
        if len(idx) < 30:
            continue
        pnl, held, trades, pos = 0.0, 0, 0, None   # pos: (S0, P0) birim notional başına 1 birim
        for k, i in enumerate(idx):
            if pos is not None:
                # önceki funding anından bu yana: baz değişimi + bu anda ödenen funding (short alır)
                s0, p0 = pos
                pnl += (S[i] - s0) / s0 - (P[i] - p0) / s0 + fr[i] * P[i] / s0
                pos = (S[i], P[i])
                # birim notional'ı koru: oran olarak topladığımız için her adımda yeniden baz alıyoruz
                held += 1
            want = True if mode == "A" else None
            if mode == "B":
                past = fr[max(0, i - N_AVG + 1): i + 1]
                m = past.mean()
                want = m > OPEN_AVG if pos is None else m >= 0
            if mode == "A" and k == len(idx) - 1:
                want = False          # yıl sonu: kapat
            if want and pos is None:
                pos = (S[i], P[i]); pnl -= COST_SIDE; trades += 1
            elif not want and pos is not None:
                pos = None; pnl -= COST_SIDE
        if pos is not None:
            pnl -= COST_SIDE
        out[y] = (pnl / (1 + 1 / L), held / len(idx), trades)
    return out


def main():
    t0 = time.time()
    R = {}
    mins = {}
    for sym in pb.COINS:
        ft, fr, S, P = series(sym)
        mins[sym] = min_notional(sym)
        for mode in ("A", "B"):
            for L in (1, 3):
                R[sym, mode, L] = simulate(ft, fr, S, P, mode, L)
        yrs = R[sym, "A", 1]
        print(f"{sym}: {len(ft)} funding, A L1 " + ", ".join(f"{y}: %{v[0]*100:+.1f}" for y, v in yrs.items())
              + f" ({time.time()-t0:.0f} sn)", flush=True)

    def stats(sym, mode, L, ys):
        v = [R[sym, mode, L][y][0] for y in ys if y in R[sym, mode, L]]
        return v
    test_y, train_y = [2024, 2025, 2026], [2020, 2021, 2022, 2023]
    L_ = [f"# Fonlama arbitrajı testi — spot long + perp short, 10 coin — {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC\n",
          "- Veri: gerçek funding geçmişi, spot 1h ve perp 15m kapanışları (funding anında). 2020-01 → 2026-12-04.",
          f"- Maliyet: açma + kapama notional'ın %{COST_SIDE*200:.1f}'ü (spot taker %0.1 ×2 + perp taker %0.05 ×2). "
          "Baz (spot–perp fiyat farkı) değişimi dahil. Faiz/borç yok.",
          f"- **A** hep açık (yılda 1 gidiş-dönüş). **B** son {N_AVG} funding ortalaması > %{OPEN_AVG*100:.2f} ise aç, < 0 ise kapat.",
          "- Getiri sermayeye göre: L=1 → sermaye = 2N (spot + 1x teminat); L=3 → 1.33N (iyimser, teminat ekleme maliyeti yok).",
          "- Çıta (önceden sabit): L=1'de test (2024–26) medyan coin APR > %3 ve 10 coinin ≥7'sinde test yıllarının hepsi pozitif.\n"]
    for mode, desc in (("A", "Hep açık"), ("B", "Funding filtreli")):
        for L in (1, 3):
            L_ += [f"## {mode} — {desc}, L={L} (yıllık net getiri, sermayeye göre)\n",
                   "| Coin | " + " | ".join(str(y) for y in YEARS) + " | Eğitim ort. | **Test ort.** | Açık kalma (test) | İşlem (test) |",
                   "|---|" + "---:|" * (len(YEARS) + 4)]
            for sym in pb.COINS:
                r = R[sym, mode, L]
                cells = [f"%{r[y][0]*100:+.1f}" if y in r else "–" for y in YEARS]
                tr, te = stats(sym, mode, L, train_y), stats(sym, mode, L, test_y)
                held = np.mean([r[y][1] for y in test_y if y in r]) if te else 0
                ntr = sum(r[y][2] for y in test_y if y in r)
                L_.append(f"| {sym[:-4]} | " + " | ".join(cells) + f" | %{np.mean(tr)*100 if tr else 0:+.1f} | "
                          f"**%{np.mean(te)*100 if te else 0:+.1f}** | %{held*100:.0f} | {ntr} |")
            med = np.median([np.mean(stats(s, mode, L, test_y)) for s in pb.COINS])
            allpos = sum(all(v > 0 for v in stats(s, mode, L, test_y)) for s in pb.COINS)
            L_.append(f"\nTest medyan coin APR: **%{med*100:+.1f}**; test yıllarının hepsi pozitif olan coin: {allpos}/10.\n")
    res = {}
    for mode in ("A", "B"):
        med = np.median([np.mean(stats(s, mode, 1, test_y)) for s in pb.COINS])
        allpos = sum(all(v > 0 for v in stats(s, mode, 1, test_y)) for s in pb.COINS)
        res[mode] = (med, allpos, med > 0.03 and allpos >= 7)
    L_ += ["## 130 USDT ile pratik mi?\n",
           "L=1: 65 USDT spot + 65 USDT perp teminatı → perp short notional 65 USDT.\n",
           "| Coin | Perp en küçük emir (USDT) | 65 USDT ile açılır mı | B, L=1 test APR | Yıllık ≈ USDT (130 sermaye) |",
           "|---|---:|---|---:|---:|"]
    for sym in pb.COINS:
        apr = np.mean(stats(sym, "B", 1, test_y))
        mn = mins[sym]
        L_.append(f"| {sym[:-4]} | {mn:g} | {'evet' if mn <= 65 else 'HAYIR'} | %{apr*100:+.1f} | {apr*CAPITAL:+.1f} |")
    L_ += ["\n## Karar\n"]
    for mode, desc in (("A", "Hep açık"), ("B", "Funding filtreli")):
        med, allpos, ok = res[mode]
        L_.append(f"- **{mode}** ({desc}, L=1): test medyan APR %{med*100:+.1f}, test yıllarının hepsi pozitif {allpos}/10 → "
                  + ("**ÇITAYI GEÇTİ**" if ok else "çıtayı geçmedi"))
    L_.append("\n> Riskler (backtestte yok): borsa riski, perp tarafında ani yükselişte teminat/tasfiye, funding'in uzun süre "
              "negatif kalması, spot ve perp emirlerinin aynı anda dolmaması (kayma). Bilgi amaçlıdır, yatırım tavsiyesi değildir.")
    text = "\n".join(L_)
    REPORT.write_text(text, encoding="utf-8")
    print(text)
    print(f"\nsüre {time.time()-t0:.0f} sn")


if __name__ == "__main__":
    main()
