#!/usr/bin/env python3
"""
btc_patterns_backtest.py — Formasyonlar sisteme bir şey katıyor mu? 10 coinde 15m backtest.

Varyantlar (hepsi btc_multi15_backtest.run ile, canlı takip kurallarıyla aynı çıkışlar):
  A  15 indikatör (formasyonsuz), canlıdaki ayar: eşik ±11, stop ≥1.5 ATR, TP2 3R
  B  15 indikatör + 2 formasyon oyu (mum, grafik) = 17 oy. Ayar BTC 2020–2023'te 12 ayardan seçilir
     (eşik {9, 11, 13} × stop {1.0, 1.5} ATR × TP2 {2, 3}R), sonra 10 coine aynen uygulanır.
  G  Sadece grafik formasyonu (21 formasyonun herhangi birinin kırılımı) + 1h trend aynı yönde
  M  Sadece mum formasyonu: yeni yutan / çekiç-kayan yıldız / sabah-akşam yıldızı / üç asker-karga + 1h trend
  G ve M: stop ≥1.5 ATR, TP2 3R (sabit, seçim yok).
  Ayrıca her formasyon tek başına (10 coin test dönemi birleşik): işlem sayısı, ort. R, t.
Coinler (piyasa değeri, stablecoin hariç): BTC ETH BNB SOL XRP DOGE ADA TRX AVAX LINK — USDT perp 15m, 2020–2026.
Maliyet %0.14/işlem. Eğitim 2020–2023, test 2024–2026.
Başarı (önceden sabit): bir varyant ancak 10 coinin ≥7'sinde testte toplam R > 0 VE t ≥ 2 ise "çalışıyor" sayılır.

Kullanım: python btc_patterns_backtest.py   Çıktı: ekrana ve docs/FORMASYON_TESTI.md
Bilgi amaçlıdır; yatırım tavsiyesi değildir.
"""
import time
from datetime import datetime, timezone

import numpy as np

import btc_ind15 as bi
import btc_patterns as bp
import btc_multi15_backtest as mb
import btc_strategy_gen_slow as gs

REPORT = gs.BASE_DIR / "docs" / "FORMASYON_TESTI.md"
COINS = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT", "DOGEUSDT", "ADAUSDT", "TRXUSDT", "AVAXUSDT", "LINKUSDT"]
GRID = [(t, a, p) for t in (9, 11, 13) for a in (1.0, 1.5) for p in (2.0, 3.0)]
PASS_COINS = 7


def prep(sym):
    D = mb.load(sym)
    t = D["t"]
    A, V = bi.indicators(t, D["o"], D["h"], D["l"], D["c"], D["v"], D["tb"], patterns=True)
    tr1 = mb.trend_1h(D)
    ix = lambda ms: int(np.searchsorted(t, ms))
    S, TE, END = ix(gs.START), ix(gs.TEST_FROM), len(t)
    days = lambda a, b: max((t[min(b, len(t)) - 1] - t[a]) / 86_400_000, 1) if b > a else 1
    gv, cv = V[:, 16], V[:, 15]
    new = lambda x, d: (x == d) & (np.r_[0, x[:-1]] != d)
    names = A["pat_names"]
    return dict(D=D, A=A, tr1=tr1, names=names, s15=V[:, :15].sum(1), s17=V.sum(1), S=S, TE=TE, END=END,
                d_tr=days(S, TE), d_te=days(TE, END), t=t,
                G=(new(gv, 1), new(gv, -1)), M=(new(cv, 1), new(cv, -1)))


def evaluate(P, var, thr=11, ma=1.5, tp2=3.0, part="te"):
    i0, i1, d = (P["S"], P["TE"], P["d_tr"]) if part == "tr" else (P["TE"], P["END"], P["d_te"])
    if var == "A":
        tr = mb.run(P["D"], P["A"], P["tr1"], P["s15"], thr, ma, tp2, i0, i1)
    elif var == "B":
        tr = mb.run(P["D"], P["A"], P["tr1"], P["s17"], thr, ma, tp2, i0, i1)
    else:
        up, dn = P[var]
        tr = mb.run(P["D"], P["A"], P["tr1"], None, 0, ma, tp2, i0, i1, up=up, dn=dn)
    return mb.summ(tr, d)


def main():
    t0 = time.time()
    P = {}
    for sym in COINS:
        P[sym] = prep(sym)
        print(f"{sym}: {len(P[sym]['t'])} mum, ilk {datetime.fromtimestamp(P[sym]['t'][0]/1000, timezone.utc):%Y-%m-%d} "
              f"({time.time()-t0:.0f} sn)", flush=True)

    # B ayarını BTC eğitiminde seç
    btc = P["BTCUSDT"]
    grid = [(g, evaluate(btc, "B", *g, part="tr")) for g in GRID]
    bthr, bma, btp = max(grid, key=lambda x: x[1]["R"])[0]
    print(f"B seçimi (BTC 2020–23): eşik ±{bthr}, stop ≥{bma} ATR, TP2 {btp}R", flush=True)

    VARS = [("A", "15 indikatör (formasyonsuz), ±11 / 1.5 ATR / 3R", (11, 1.5, 3.0)),
            ("B", f"15 indikatör + formasyon (17 oy), ±{bthr} / {bma:g} ATR / {btp:g}R", (bthr, bma, btp)),
            ("G", "Sadece grafik formasyonu + 1h trend", (0, 1.5, 3.0)),
            ("M", "Sadece mum formasyonu + 1h trend", (0, 1.5, 3.0))]
    res = {}
    for v, _, prm in VARS:
        for sym in COINS:
            res[v, sym, "tr"] = evaluate(P[sym], v, *prm, part="tr")
            res[v, sym, "te"] = evaluate(P[sym], v, *prm, part="te")
        print(f"{v} bitti ({time.time()-t0:.0f} sn)", flush=True)

    # Her formasyon tek başına (test dönemi, 10 coin birleşik)
    dirs = dict(bp.CHART_PATTERNS)
    dirs.update({"Yutan boğa": 1, "Yutan ayı": -1, "Çekiç": 1, "Kayan yıldız": -1, "Sabah yıldızı": 1,
                 "Akşam yıldızı": -1, "Üç beyaz asker": 1, "Üç kara karga": -1})
    per = []
    for name, d in dirs.items():
        pooled, pooled_tr = [], []
        for sym in COINS:
            Q = P[sym]
            nm = Q["names"]
            hit = np.array([name in nm[i] and (i == 0 or name not in nm[i - 1]) for i in range(len(nm))])
            z = np.zeros(len(hit), bool)
            up, dn = (hit, z) if d > 0 else (z, hit)
            pooled += mb.run(Q["D"], Q["A"], Q["tr1"], None, 0, 1.5, 3.0, Q["TE"], Q["END"], up=up, dn=dn)
            pooled_tr += mb.run(Q["D"], Q["A"], Q["tr1"], None, 0, 1.5, 3.0, Q["S"], Q["TE"], up=up, dn=dn)
        per.append((name, mb.summ(pooled_tr, 1), mb.summ(pooled, 1)))
    print(f"formasyon tek tek bitti ({time.time()-t0:.0f} sn)", flush=True)

    ok = lambda s: s["n"] >= 100 and s["R"] > 0 and s["t"] >= 2
    L = [f"# Formasyon testi — 10 coin, 15m — {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC\n",
         "Formasyonlar: yutan boğa/ayı, çekiç/kayan yıldız, sabah/akşam yıldızı, üç beyaz asker/üç kara karga; "
         "ikili dip/tepe, OBO/ters OBO, üçgen kırılımı (`btc_patterns.py`). Pivotlar 5 mum sonra kesinleşir (ileriye bakılmaz).\n",
         "- Veri: Binance USDT perp 15m, 2020-01 (veya listelenme) → 2026-12. Eğitim 2020–2023, test 2024–2026. "
         "Maliyet %0.14/işlem. Çıkışlar canlı sistemle aynı (stop, TP1→başabaş, TP2, 15m/1h Supertrend dönüşü).",
         f"- B'nin ayarı sadece BTC 2020–2023'te 12 ayar arasından seçildi: eşik ±{bthr}, stop ≥{bma:g} ATR, TP2 {btp:g}R.",
         f"- Çıta (önceden sabit): varyant, 10 coinin ≥{PASS_COINS}'sinde testte ≥100 işlem, toplam R > 0 ve t ≥ 2 ise çalışıyor sayılır.\n"]
    for v, desc, _ in VARS:
        L += [f"## {v} — {desc}\n",
              "| Coin | Eğitim işlem | Eğitim R | **Test işlem** | Günde | **Test R** | Ort. R | t | Kazanan | Test yılları (R) |",
              "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
        for sym in COINS:
            a, b = res[v, sym, "tr"], res[v, sym, "te"]
            yl = ", ".join(f"{y}: {x:+.0f}" for y, x in sorted(b["years"].items()))
            L.append(f"| {sym[:-4]} | {a['n']} | {a['R']:+.0f} | {b['n']} | {b['pd']:.2f} | **{b['R']:+.0f}** | "
                     f"{b['mean']:+.3f} | {b['t']:+.1f} | %{b['win']*100:.0f} | {yl} |")
        n_ok = sum(ok(res[v, s, "te"]) for s in COINS)
        n_pos = sum(res[v, s, "te"]["R"] > 0 for s in COINS)
        tot = sum(res[v, s, "te"]["R"] for s in COINS)
        L.append(f"\nTestte pozitif coin: {n_pos} / 10; çıtayı geçen: **{n_ok} / 10**; 10 coin toplam test: {tot:+.0f}R.\n")
    summary = []
    for v, desc, _ in VARS:
        n_ok = sum(ok(res[v, s, "te"]) for s in COINS)
        summary.append(f"- **{v}** ({desc}): çıtayı geçen {n_ok}/10, toplam test "
                       f"{sum(res[v, s, 'te']['R'] for s in COINS):+.0f}R, ort. işlem başı "
                       f"{np.mean([res[v, s, 'te']['mean'] for s in COINS]):+.3f}R → "
                       + ("**ÇALIŞIYOR**" if n_ok >= PASS_COINS else "çalışmıyor"))
    L += ["## Her formasyon tek başına — 10 coin birleşik (stop ≥1.5 ATR, TP2 3R, 1h trend filtresi)\n",
          "| Formasyon | Yön | Eğitim işlem | Eğitim ort. R | Test işlem | Test ort. R | Test t | Test kazanan |",
          "|---|---|---:|---:|---:|---:|---:|---:|"]
    for name, a, b in sorted(per, key=lambda x: -x[2]["mean"]):
        L.append(f"| {name} | {'LONG' if dirs[name] > 0 else 'SHORT'} | {a['n']} | {a['mean']:+.3f} | {b['n']} | "
                 f"{b['mean']:+.3f} | {b['t']:+.1f} | %{b['win']*100:.0f} |")
    good = [n for n, a, b in per if b["n"] >= 100 and b["mean"] > 0 and b["t"] >= 2 and a["mean"] > 0]
    L.append("\nTek başına çalışan formasyon (eğitim ve testte pozitif, test ≥100 işlem, t ≥ 2): "
             + (", ".join(good) if good else "**yok**") + "\n")
    dA = sum(res["B", s, "te"]["R"] - res["A", s, "te"]["R"] for s in COINS)
    L += ["## Karar\n", *summary,
          f"- Formasyon eklemenin etkisi (B − A, 10 coin test toplamı): {dA:+.0f}R.",
          "\n> Bilgi amaçlıdır, yatırım tavsiyesi değildir."]
    text = "\n".join(L)
    REPORT.write_text(text, encoding="utf-8")
    print(text)
    print(f"\nsüre {time.time()-t0:.0f} sn")


if __name__ == "__main__":
    main()
