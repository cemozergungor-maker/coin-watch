#!/usr/bin/env python3
"""
btc_ceo_round2_backtest.py — CEO testi tur 2 (plan: docs/CEO_GUNLUK_YUZDE1/plan.md "Tur 2").

R2a: kesitsel funding taşıma (D=7, n=1/2/3, tur 1 kuralı değiştirilmeden) hiç bakılmamış 10 coinde
     (DOT LTC BCH ATOM ETC XLM FIL NEAR UNI XMR). Günlük perp mum + funding fapi'den .cache_ceo/'ya iner (yerelden).
R2b: gün içi 4 saatlik blok mevsimselliği, 10 ana coin, 6 blok × long/short = 12 varyant; eğitimde seç, testte bak.
Maliyet, çıtalar, 130 USDT simülasyonu: btc_ceo_daily1_backtest.py ile aynı.
Kullanım: python btc_ceo_round2_backtest.py   Çıktı: ekrana + docs/CEO_GUNLUK_YUZDE1/tur2.md + tur2.json
Bilgi amaçlıdır; yatırım tavsiyesi değildir.
"""
import json
import time
from datetime import datetime, timezone

import numpy as np

import btc_ceo_daily1_backtest as c1
import btc_hf_lib as hl

NEW = ["DOTUSDT", "LTCUSDT", "BCHUSDT", "ATOMUSDT", "ETCUSDT", "XLMUSDT", "FILUSDT", "NEARUSDT", "UNIUSDT", "XMRUSDT"]
CACHE = c1.gs.BASE_DIR / ".cache_ceo"
DAY = c1.DAY


def daily_new(sym):
    CACHE.mkdir(exist_ok=True)
    f = CACHE / f"{sym}_1d_fund.npz"
    if f.exists():
        return dict(np.load(f))
    rows, s = [], c1.START
    while s < c1.END:
        part = hl._get("/fapi/v1/klines", {"symbol": sym, "interval": "1d", "limit": 1500, "startTime": s, "endTime": c1.END - 1})
        if not part:
            break
        rows += [(k[0], float(k[1]), float(k[2]), float(k[3]), float(k[4])) for k in part]
        s = part[-1][0] + DAY
        time.sleep(0.25)
    fr, s = [], c1.START
    while s < c1.END:
        part = hl._get("/fapi/v1/fundingRate", {"symbol": sym, "startTime": s, "endTime": c1.END - 1, "limit": 1000})
        if not part:
            break
        fr += [(int(x["fundingTime"]), float(x["fundingRate"])) for x in part]
        s = part[-1]["fundingTime"] + 1
        time.sleep(0.3)
    a, b = np.array(rows).reshape(-1, 5), np.array(fr).reshape(-1, 2)
    d = dict(t=a[:, 0].astype(np.int64), o=a[:, 1], h=a[:, 2], l=a[:, 3], c=a[:, 4], ft=b[:, 0].astype(np.int64), fr=b[:, 1])
    np.savez(f, **d)
    return d


def r2a():
    K, ND = len(NEW), c1.ND
    Cd, Hd, Ld, Fd = (np.full((K, ND, 1), np.nan) for _ in range(4))
    Fd[:] = 0
    got = []
    for k, s in enumerate(NEW):
        d = daily_new(s)
        got.append((s, len(d["t"]), datetime.fromtimestamp(d["t"][0] / 1000, timezone.utc).date().isoformat() if len(d["t"]) else "-",
                    datetime.fromtimestamp(d["t"][-1] / 1000, timezone.utc).date().isoformat() if len(d["t"]) else "-"))
        j = (d["t"] - c1.START) // DAY
        ok = (j >= 0) & (j < ND)
        Cd[k, j[ok], 0], Hd[k, j[ok], 0], Ld[k, j[ok], 0] = d["c"][ok], d["h"][ok], d["l"][ok]
        jf = (d["ft"] - c1.START - 1) // DAY
        okf = (jf >= 0) & (jf < ND)
        np.add.at(Fd[k, :, 0], jf[okf], d["fr"][okf])
    bh_r = Cd[:, 1:, 0] / Cd[:, :-1, 0] - 1
    bh = np.r_[0.0, np.nan_to_num(np.nanmean(np.where(np.isfinite(bh_r), bh_r, np.nan), 0))]
    BH = c1.stats(bh, np.ones(ND, bool), c1.TE)
    BHtr = c1.stats(bh, np.ones(ND, bool), c1.TR)
    out = []
    for n in (1, 2, 3):
        res = c1.Res(f"D=7 n={n}", *c1.h4_carry(Cd, Hd, Ld, Fd, 7, n))
        tr, te = c1.stats(res.r, res.traded, c1.TR), c1.stats(res.r, res.traded, c1.TE)
        ok2 = all(v > 0 for v in te["years"].values()) and te["cagr"] > 0 and te["sharpe"] > BH["sharpe"]
        out.append(dict(name=res.name, tr=tr, te=te, second=ok2))
        print(f"R2a {res.name}: eğitim %{tr['mean']*100:+.3f}/gün Sh {tr['sharpe']:.2f} | test %{te['mean']*100:+.3f}/gün "
              f"Sh {te['sharpe']:.2f} yıllar {te['years']} → {'GEÇTİ' if ok2 else 'geçmedi'}", flush=True)
    return dict(variants=out, bh_test=BH, bh_train=BHtr, data=got, passed=sum(v["second"] for v in out) >= 2)


def r2b(minN):
    O, H, L, C, F = c1.hourly()
    from pandas import DataFrame
    C = DataFrame(C.T).ffill(limit=3).to_numpy().T
    K, ND = c1.K, c1.ND
    rows, best = [], None
    for h0 in range(0, 24, 4):
        for side in (1, -1):
            idx_e = np.arange(ND) * 24 + h0 - 1
            idx_x = idx_e + 4
            okd = idx_e >= 0
            ent, ext = np.full((K, ND), np.nan), np.full((K, ND), np.nan)
            ent[:, okd], ext[:, okd] = C[:, idx_e[okd]], C[:, idx_x[okd]]
            win = np.arange(ND)[:, None] * 24 + h0 + np.arange(4)[None, :]
            fund = F[:, win].sum(2)
            hi = np.nanmax(H[:, win], 2) / ent - 1
            lo = 1 - np.nanmin(L[:, win], 2) / ent
            live = np.isfinite(ent) & np.isfinite(ext)
            w = np.where(live, 0.1 * side, 0.0)
            contrib = np.nan_to_num(w * (ext / ent - 1)) - w * fund - np.abs(w) * 2 * c1.LEG
            mae = np.nan_to_num(np.where(side > 0, lo, hi)) * live
            res = c1.Res(f"{h0:02d}-{h0+4:02d} UTC {'long' if side > 0 else 'short'}", contrib, np.abs(w), mae, live.any(0))
            tr, te = c1.stats(res.r, res.traded, c1.TR), c1.stats(res.r, res.traded, c1.TE)
            rows.append(dict(name=res.name, tr=tr, te=te))
            print(f"R2b {res.name}: eğitim %{tr['mean']*100:+.3f}/gün Sh {tr['sharpe']:.2f} | test %{te['mean']*100:+.3f} "
                  f"Sh {te['sharpe']:.2f}", flush=True)
            if best is None or tr["sharpe"] > best[1]["sharpe"]:
                best = (res, tr, te)
    res, tr, te = best
    sim = c1.simulate(res, c1.TE, 1.0, minN)
    return dict(variants=rows, chosen=dict(name=res.name, tr=tr, te=te, sim1_test=sim))


def sharpe_bound():
    """Günlük ort. %1 olan bir getiri serisi (normal, iid) için yıllık Sharpe'a göre 1 yıl sonucu ve %50 düşüş olasılığı."""
    rng = np.random.default_rng(1)
    out = []
    for S in (0.5, 1, 2, 3, 4, 5, 8):
        sd = 0.01 * np.sqrt(365) / S
        r = np.clip(rng.normal(0.01, sd, (4000, 365)), -0.99, None)
        eq = np.cumprod(1 + r, 1)
        dd = (1 - eq / np.maximum.accumulate(eq, 1)).max(1)
        out.append(dict(S=S, sd=sd, med=float(np.median(eq[:, -1])), p50=float(np.mean(dd > 0.5))))
    return out


def carry_daily(sym):
    """Önceki fonlama arbitrajı (A, L=1: spot long + perp short, yılda 1 aç/kapa) → test dönemi günlük getiri serisi,
    Sharpe ve en büyük düşüş (ikinci çıta karşılaştırması için; kural btc_funding_arb_backtest.py ile aynı)."""
    from btc_funding_arb_backtest import series, COST_SIDE
    ft, fr, S, P = series(sym)
    m = ft >= c1.TEST
    ft, fr, S, P = ft[m], fr[m], S[m], P[m]
    yr = np.array([datetime.fromtimestamp(x / 1000, timezone.utc).year for x in ft])
    step = np.zeros(len(ft))
    step[1:] = (S[1:] - S[:-1]) / S[:-1] - (P[1:] - P[:-1]) / S[:-1] + fr[1:] * P[1:] / S[:-1]
    newy = np.r_[True, yr[1:] != yr[:-1]]
    step[newy] = 0.0                              # yıl başında yeniden açılış: önceki adım getirisi yok
    step -= newy * COST_SIDE * 2                  # açılış + önceki yılın kapanışı
    step /= 2                                     # sermaye = spot + 1x teminat
    d = (ft - c1.START) // DAY
    r = np.zeros(c1.ND)
    np.add.at(r, d, step)
    rt = r[c1.TE]
    eq = np.cumprod(1 + rt)
    return dict(mean=float(rt.mean()), sharpe=float(rt.mean() / rt.std(ddof=1) * np.sqrt(365)),
                cagr=float(eq[-1] ** (365 / len(rt)) - 1),
                maxdd=float(np.max(1 - eq / np.maximum.accumulate(eq))),
                years={int(y): float(np.prod(1 + r[c1.TE & (c1.YEAR == y)]) - 1) for y in (2024, 2025, 2026)})


def main():
    minN = c1.min_notionals()
    A = r2a()
    B = r2b(minN)
    json.dump(dict(r2a=A, r2b=B), open(c1.OUT / "tur2.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    p = lambda x: f"%{x*100:+.3f}"
    P = lambda x: f"%{x*100:+.1f}"
    L = [f"# CEO testi tur 2 — {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC\n",
         "## R2a — funding taşıma, yeni 10 coin (D=7, tur 1 kuralı aynen)\n",
         "Veri: " + ", ".join(f"{s[:-4]} {n} gün ({a}→{b})" for s, n, a, b in A["data"]) + "\n",
         f"Yeni evren eşit ağırlık al-tut: test Sharpe {A['bh_test']['sharpe']:.2f}, yıllar "
         + ", ".join(f"{y}: {P(v)}" for y, v in A["bh_test"]["years"].items()) + "\n",
         "| Varyant | Eğitim ort./gün | Eğitim Sharpe | Test ort./gün | Test medyan | Test Sharpe | Test yıllık | Test yılları | 2. çıta |",
         "|---|---:|---:|---:|---:|---:|---:|---|---|"]
    for v in A["variants"]:
        L.append(f"| {v['name']} | {p(v['tr']['mean'])} | {v['tr']['sharpe']:.2f} | {p(v['te']['mean'])} | {p(v['te']['med'])} | "
                 f"{v['te']['sharpe']:.2f} | {P(v['te']['cagr'])} | " + ", ".join(f"{y}: {P(x)}" for y, x in v['te']['years'].items())
                 + f" | {'GEÇTİ' if v['second'] else 'geçmedi'} |")
    L.append(f"\n**R2a sonucu: {'doğrulandı (≥2/3 varyant)' if A['passed'] else 'doğrulanmadı'}**\n")
    c = B["chosen"]
    L += ["## R2b — 4 saatlik blok (10 ana coin)\n",
          f"Eğitimde seçilen: **{c['name']}** — eğitim {p(c['tr']['mean'])}/gün (Sh {c['tr']['sharpe']:.2f}), test {p(c['te']['mean'])}/gün "
          f"(medyan {p(c['te']['med'])}, Sh {c['te']['sharpe']:.2f}, yıllık {P(c['te']['cagr'])}), test yılları "
          + ", ".join(f"{y}: {P(x)}" for y, x in c['te']['years'].items())
          + f"; 130 USDT 1x test sonu {c['sim1_test']['final']:.1f} USDT\n",
          "| Varyant | Eğitim ort./gün | Eğitim Sharpe | Test ort./gün | Test Sharpe |", "|---|---:|---:|---:|---:|"]
    for v in B["variants"]:
        L.append(f"| {v['name']} | {p(v['tr']['mean'])} | {v['tr']['sharpe']:.2f} | {p(v['te']['mean'])} | {v['te']['sharpe']:.2f} |")
    L += ["\n## Gerekli Sharpe (günde ort. %1 için, 1 yıl, 4000 benzetim)\n",
          "| Yıllık Sharpe | Günlük std | Yıl sonu medyan çarpan | P(yıl içinde >%50 düşüş) |", "|---:|---:|---:|---:|"]
    for b in sharpe_bound():
        L.append(f"| {b['S']} | %{b['sd']*100:.1f} | x{b['med']:.2f} | %{b['p50']*100:.0f} |")
    L += ["\n## İkinci çıta karşılaştırması: önceki fonlama arbitrajı (A, L=1), test 2024–26 günlük seri\n",
          "| Coin | Ort./gün | Yıllık | Sharpe | En büyük düşüş | 2024 | 2025 | 2026 |", "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for s in ("BTCUSDT", "ETHUSDT", "LINKUSDT", "DOGEUSDT"):
        x = carry_daily(s)
        L.append(f"| {s[:-4]} | {p(x['mean'])} | {P(x['cagr'])} | {x['sharpe']:.2f} | %{x['maxdd']*100:.1f} | "
                 + " | ".join(P(x['years'][y]) for y in (2024, 2025, 2026)) + " |")
    L.append("\n> Bilgi amaçlıdır, yatırım tavsiyesi değildir.")
    (c1.OUT / "tur2.md").write_text("\n".join(L), encoding="utf-8")


if __name__ == "__main__":
    main()
