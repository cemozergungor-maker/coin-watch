#!/usr/bin/env python3
"""
btc_filter_backtest.py — Canlı "multi 15m" sinyaline gürültü filtresi eklemek bir şey katıyor mu? 10 coin, 15m.

Taban (canlıdaki ayar): 15 indikatör + 2 formasyon oyu (17 oy), eşik ±13, stop ≥1.5 ATR, TP2 3R, 1h trend aynı yönde.
Filtreler (sonuç görülmeden sabit, ayar taraması yok):
  T4  4h Supertrend de aynı yönde (kapanmış son 4h mum)
  ADX ADX(14) ≥ 25 (trendli piyasa)
  T4+ADX ikisi birden
Çıkışlar canlı takip kurallarıyla aynı (btc_multi15_backtest.run). Maliyet %0.14/işlem.
Eğitim 2020–2023, test 2024–2026.
Başarı (önceden sabit): filtre ancak 10 coinin ≥7'sinde testte ≥30 işlem, toplam R > 0 ve t ≥ 2 ise "çalışıyor".

Kullanım: python btc_filter_backtest.py   Çıktı: ekrana ve docs/FILTRE_TESTI.md
Bilgi amaçlıdır; yatırım tavsiyesi değildir.
"""
import time
from datetime import datetime, timezone

import numpy as np

import btc_ind15 as bi
import btc_multi15_backtest as mb
import btc_patterns_backtest as pb
import btc_strategy_gen_slow as gs

REPORT = gs.BASE_DIR / "docs" / "FILTRE_TESTI.md"
THR, MA, TP2 = 13, 1.5, 3.0
PASS_COINS, MIN_N = 7, 30


def trend_tf(D, hours):
    """Her 15m kapanışında bilinen son kapanmış `hours` saatlik mumun Supertrend yönü (mb.trend_1h genellemesi)."""
    t = D["t"]
    ms = hours * 3_600_000
    g = t // ms
    idx = np.flatnonzero(np.r_[True, g[1:] != g[:-1]])
    last = np.r_[idx[1:], len(t)] - 1
    full = (last - idx + 1) == 4 * hours
    h = np.maximum.reduceat(D["h"], idx)[full]
    l = np.minimum.reduceat(D["l"], idx)[full]
    idx, last = idx[full], last[full]
    _, d, _ = bi.supertrend(h, l, D["c"][last])
    j = np.searchsorted((g[idx] + 1) * ms, t + mb.M15, side="right") - 1
    out = np.where(j >= 0, d[np.clip(j, 0, None)], 0)
    out[j < 10] = 0
    return out


def main():
    t0 = time.time()
    res = {}
    VARS = [("Taban", "canlı ayar (17 oy, ±13, 1h trend)"), ("T4", "+ 4h Supertrend aynı yönde"),
            ("ADX", "+ ADX ≥ 25"), ("T4+ADX", "+ ikisi birden")]
    for sym in pb.COINS:
        P = pb.prep(sym)
        D, A, s17 = P["D"], P["A"], P["s17"]
        up = (s17 >= THR) & (np.r_[0, s17[:-1]] < THR)
        dn = (s17 <= -THR) & (np.r_[0, s17[:-1]] > -THR)
        t4 = trend_tf(D, 4)
        adx = np.nan_to_num(A["adx"]) >= 25
        masks = {"Taban": (up, dn), "T4": (up & (t4 == 1), dn & (t4 == -1)),
                 "ADX": (up & adx, dn & adx), "T4+ADX": (up & (t4 == 1) & adx, dn & (t4 == -1) & adx)}
        for v, (u, d) in masks.items():
            for part, (i0, i1, days) in {"tr": (P["S"], P["TE"], P["d_tr"]), "te": (P["TE"], P["END"], P["d_te"])}.items():
                res[v, sym, part] = mb.summ(mb.run(D, A, P["tr1"], None, 0, MA, TP2, i0, i1, up=u, dn=d), days)
        print(f"{sym} bitti ({time.time()-t0:.0f} sn): " + ", ".join(
            f"{v} {res[v, sym, 'te']['R']:+.0f}R" for v, _ in VARS), flush=True)

    ok = lambda s: s["n"] >= MIN_N and s["R"] > 0 and s["t"] >= 2
    L = [f"# Gürültü filtresi testi — multi 15m, 10 coin — {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC\n",
         "- Taban: canlı `multi 15m` (15 indikatör + 2 formasyon oyu, eşik ±13, stop ≥1.5 ATR, TP2 3R, 1h trend).",
         "- Filtreler önceden sabit, ayar taraması yok. Maliyet %0.14/işlem. Eğitim 2020–2023, test 2024–2026.",
         f"- Çıta: 10 coinin ≥{PASS_COINS}'sinde testte ≥{MIN_N} işlem, toplam R > 0 ve t ≥ 2.\n"]
    summary = []
    for v, desc in VARS:
        L += [f"## {v} — {desc}\n",
              "| Coin | Eğitim işlem | Eğitim R | **Test işlem** | Günde | **Test R** | Ort. R | t | Kazanan | Test yılları (R) |",
              "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
        for sym in pb.COINS:
            a, b = res[v, sym, "tr"], res[v, sym, "te"]
            yl = ", ".join(f"{y}: {x:+.0f}" for y, x in sorted(b["years"].items()))
            L.append(f"| {sym[:-4]} | {a['n']} | {a['R']:+.0f} | {b['n']} | {b['pd']:.2f} | **{b['R']:+.0f}** | "
                     f"{b['mean']:+.3f} | {b['t']:+.1f} | %{b['win']*100:.0f} | {yl} |")
        n_ok = sum(ok(res[v, s, "te"]) for s in pb.COINS)
        n_pos = sum(res[v, s, "te"]["R"] > 0 for s in pb.COINS)
        tot = sum(res[v, s, "te"]["R"] for s in pb.COINS)
        tot_tr = sum(res[v, s, "tr"]["R"] for s in pb.COINS)
        n_te = sum(res[v, s, "te"]["n"] for s in pb.COINS)
        L.append(f"\nTestte pozitif coin: {n_pos}/10; çıtayı geçen: **{n_ok}/10**; toplam eğitim {tot_tr:+.0f}R, "
                 f"toplam test {tot:+.0f}R ({n_te} işlem).\n")
        summary.append(f"- **{v}** ({desc}): eğitim {tot_tr:+.0f}R, test {tot:+.0f}R / {n_te} işlem "
                       f"(işlem başı {tot / max(n_te, 1):+.3f}R), çıtayı geçen {n_ok}/10 → "
                       + ("**ÇALIŞIYOR**" if n_ok >= PASS_COINS else "çalışmıyor"))
    L += ["## Karar\n", *summary, "\n> Bilgi amaçlıdır, yatırım tavsiyesi değildir."]
    text = "\n".join(L)
    REPORT.write_text(text, encoding="utf-8")
    print(text)
    print(f"\nsüre {time.time()-t0:.0f} sn")


if __name__ == "__main__":
    main()
