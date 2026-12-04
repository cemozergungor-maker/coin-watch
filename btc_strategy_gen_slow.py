#!/usr/bin/env python3
"""
btc_strategy_gen_slow.py — Rastgele strateji üreticisinin yavaş vadeli sürümü: 1h / 4h / 12h / 1d tutma.

Neden ayrı: saniye–dakika vadesinde (btc_strategy_gen.py) brüt kenar ~0.5 bp, maliyet ~10 bp çıktı.
Daha uzun vadede fiyat hareketi büyür (1 gün ~300 bp), sabit maliyet görece küçülür; soru burada
gerçek bir tahmin gücü olup olmadığı.

Veri: Binance USDⓈ-M BTCUSDT 1 saatlik mumlar + gerçek funding, 2020-01-01'den bugüne (fapi; yerelden).
Bölme: 2020–2023 eğitim (4 yıl), 2024-01-01 sonrası test (~3 yıl). Eşikler ve seçim sadece eğitimde.
Kural: 1-3 koşul (özellik > / < eğitim yüzdeliği), long ya da short, sabit tutma 1/4/12/24 saat.
Mum kapanışında sinyal, bir sonraki mumun açılışında giriş, H mum sonra açılışta çıkış.
Maliyet: her bacak taker %0.05 + 1 bp kayma; pozisyon açıkken geçen her funding anında gerçek oran.
Seçim ölçütü: eğitimde t-istatistiği (en az 100 işlem). Günde ≥10 işlem şartı yok (bu vadede imkânsız).

Kullanım:  python btc_strategy_gen_slow.py [--n 5000]
Çıktı: ekrana ve docs/STRATEJI_URETICI_YAVAS_RAPORU.md

Bilgi amaçlıdır; yatırım tavsiyesi değildir.
"""
import argparse
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

import btc_hf_lib as hl

BASE_DIR = Path(__file__).resolve().parent
CACHE = BASE_DIR / ".cache_hist"
REPORT = BASE_DIR / "docs" / "STRATEJI_URETICI_YAVAS_RAPORU.md"
START = int(datetime(2020, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)
END = int(datetime(2026, 12, 4, tzinfo=timezone.utc).timestamp() * 1000)
TEST_FROM = int(datetime(2024, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)
HOUR = 3_600_000
HOLDS = (1, 4, 12, 24)                       # saat
LEG_BP = (hl.TAKER + hl.SLIP) * 1e4          # 6 bp / bacak
QS = (0.02, 0.05, 0.1, 0.2, 0.3, 0.5, 0.7, 0.8, 0.9, 0.95, 0.98)
MIN_TRAIN_TRADES = 100
TOP = 20
SEED = 11
# Önceden belirlenmiş çıta (testte): net > 0, t >= 3, PF >= 1.2, her test yılı net pozitif
PASS_T, PASS_PF = 3.0, 1.2


def load(sym="BTCUSDT"):
    CACHE.mkdir(exist_ok=True)
    f = CACHE / f"{sym}_1h_2020_2026-12-04.npz"
    if f.exists():
        return dict(np.load(f))
    rows, s = [], START
    while s < END:
        part = hl._get("/fapi/v1/klines", {"symbol": sym, "interval": "1h", "limit": 1500,
                                            "startTime": s, "endTime": END - 1})
        if not part:
            break
        rows += [(k[0], float(k[1]), float(k[2]), float(k[3]), float(k[4]), float(k[5]), float(k[9])) for k in part]
        s = part[-1][0] + HOUR
        time.sleep(0.3)
    fr, s = [], START - 86_400_000
    while s < END:
        part = hl._get("/fapi/v1/fundingRate", {"symbol": sym, "startTime": s, "endTime": END, "limit": 1000})
        if not part:
            break
        fr += [(int(x["fundingTime"]), float(x["fundingRate"])) for x in part]
        if len(part) < 1000:
            break
        s = part[-1]["fundingTime"] + 1
        time.sleep(0.3)
    a, b = np.array(rows), np.array(fr)
    d = dict(t=a[:, 0].astype(np.int64), o=a[:, 1], h=a[:, 2], l=a[:, 3], c=a[:, 4], v=a[:, 5], tb=a[:, 6],
             ft=b[:, 0].astype(np.int64), fr=b[:, 1])
    np.savez(f, **d)
    return d


def roll(x, w, fn):
    out = np.full(len(x), np.nan)
    v = np.lib.stride_tricks.sliding_window_view(x, w)
    out[w - 1:] = fn(v, axis=1)
    return out


def features(D):
    c, h, l, v, tb = D["c"], D["h"], D["l"], D["v"], D["tb"]
    r = np.zeros(len(c))
    r[1:] = np.log(c[1:] / c[:-1])
    F = {}
    for k in (1, 4, 12, 24, 72, 168):
        x = np.full(len(c), np.nan)
        x[k:] = c[k:] / c[:-k] - 1
        F[f"getiri_{k}s"] = x
    for k in (24, 72, 168, 720):
        F[f"sma{k}_uzaklik"] = c / roll(c, k, np.mean) - 1
    for k in (24, 168):
        hi, lo = roll(h, k, np.max), roll(l, k, np.min)
        F[f"kanal{k}_konum"] = (c - lo) / np.where(hi > lo, hi - lo, np.nan)
    for k in (14, 56):
        up, dn = roll(np.maximum(r, 0), k, np.mean), roll(np.maximum(-r, 0), k, np.mean)
        F[f"rsi{k}"] = 100 * up / np.where(up + dn > 0, up + dn, np.nan)
    v24, v168 = roll(r, 24, np.std), roll(r, 168, np.std)
    F["oynaklik24"], F["oynaklik_orani"] = v24, v24 / v168
    F["hacim_z"] = np.log(v + 1) - roll(np.log(v + 1), 168, np.mean)
    flow = (2 * tb - v) / np.where(v > 0, v, np.nan)
    F["akis_1s"], F["akis_24s"] = flow, roll(np.nan_to_num(flow), 24, np.mean)
    # bilinen son funding (mum kapanışına kadar): kapanış = t + 1s
    idx = np.searchsorted(D["ft"], D["t"] + HOUR, side="right") - 1
    fund = np.where(idx >= 0, D["fr"][np.clip(idx, 0, None)], np.nan)
    F["funding"] = fund
    F["funding_3ort"] = np.array([np.mean(D["fr"][max(i - 2, 0):i + 1]) if i >= 0 else np.nan for i in idx])
    F["saat_utc"] = ((D["t"] // HOUR) % 24).astype(float)
    F["haftanin_gunu"] = ((D["t"] // 86_400_000 + 3) % 7).astype(float)   # 0 = Pazartesi
    return F


def trade_returns(D, H):
    """Sinyal i (mum kapanışı) -> giriş o[i+1], çıkış o[i+1+H]. Brüt getiri (bp, long) ve funding (bp, long öder)."""
    o, n = D["o"], len(D["o"])
    gross = np.full(n, np.nan)
    gross[:n - 1 - H] = (o[1 + H:] / o[1:n - H] - 1) * 1e4
    # giriş zamanı t[i+1], çıkış t[i+1+H]; aradaki funding anları (giriş < ft <= çıkış)
    cf = np.concatenate([[0.0], np.cumsum(D["fr"])])
    t_in = np.full(n, np.nan)
    t_in[:n - 1] = D["t"][1:]
    t_out = np.full(n, np.nan)
    t_out[:n - 1 - H] = D["t"][1 + H:]
    ok = np.isfinite(t_out)
    fund = np.full(n, np.nan)
    a = np.searchsorted(D["ft"], t_in[ok].astype(np.int64), side="right")
    b = np.searchsorted(D["ft"], t_out[ok].astype(np.int64), side="right")
    fund[ok] = (cf[b] - cf[a]) * 1e4
    return gross, fund


def sim(cand, H, gross, fund, d):
    if len(cand) == 0:
        return cand, np.array([]), np.array([])
    nxt = np.searchsorted(cand, cand + H)       # pozisyon kapanmadan yeni giriş yok
    take, j = [], 0
    while j < len(cand):
        take.append(j)
        j = nxt[j]
    idx = cand[take]
    g = d * gross[idx]
    return idx, g, g - 2 * LEG_BP - d * fund[idx]


def stats(idx, g, net, t, years):
    n = len(net)
    if n < 2:
        return {"n": n, "brut": 0.0, "net": 0.0, "t": 0.0, "pf": 0.0, "isabet": 0.0, "yil": {}, "yil_islem": 0.0}
    pos, neg = net[net > 0].sum(), -net[net < 0].sum()
    yr = np.array([datetime.fromtimestamp(x / 1000, timezone.utc).year for x in t[idx]])
    return {"n": n, "brut": float(g.mean()), "net": float(net.mean()),
            "t": float(net.mean() / (net.std(ddof=1) + 1e-12) * np.sqrt(n)),
            "pf": float(pos / neg) if neg > 0 else float("inf"), "isabet": float((net > 0).mean()),
            "yil": {int(y): float(net[yr == y].sum()) for y in np.unique(yr)}, "yil_islem": n / years}


def describe(rule, names):
    conds = " VE ".join(f"{names[f]} {'>' if op > 0 else '<'} %{int(q*100)}" for f, op, q in rule["conds"])
    return f"{'LONG' if rule['dir'] > 0 else 'SHORT'} eğer {conds}, {rule['H']} saat tut"


def rank_corr(x, y):
    rx, ry = np.argsort(np.argsort(x)), np.argsort(np.argsort(y))
    return float(np.corrcoef(rx, ry)[0, 1])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=5000)
    args = ap.parse_args()
    t0 = time.time()
    D = load()
    t = D["t"]
    F = features(D)
    names = list(F)
    X = [F[k] for k in names]
    R = {H: trade_returns(D, H) for H in HOLDS}
    train = t < TEST_FROM
    test = t >= TEST_FROM
    yrs_tr = (TEST_FROM - t[0]) / (365.25 * 86_400_000)
    yrs_te = (t[-1] - TEST_FROM) / (365.25 * 86_400_000)
    thr = [{q: np.nanquantile(x[train], q) for q in QS} for x in X]
    print(f"{len(t)} mum, {len(names)} özellik ({time.time() - t0:.0f} sn)", flush=True)

    rng = np.random.default_rng(SEED)
    results, seen = [], set()
    for i in range(args.n):
        k = int(rng.integers(1, 4))
        conds = sorted({(int(rng.integers(len(names))), int(rng.choice([-1, 1])), float(rng.choice(QS))) for _ in range(k)})
        rule = {"conds": conds, "dir": int(rng.choice([-1, 1])), "H": int(rng.choice(HOLDS))}
        key = describe(rule, names)
        if key in seen:
            continue
        seen.add(key)
        gross, fund = R[rule["H"]]
        m = np.isfinite(gross)
        for f, op, q in conds:
            m &= (X[f] > thr[f][q]) if op > 0 else (X[f] < thr[f][q])
        a = sim(np.flatnonzero(m & train), rule["H"], gross, fund, rule["dir"])
        if len(a[0]) < MIN_TRAIN_TRADES:
            continue
        b = sim(np.flatnonzero(m & test), rule["H"], gross, fund, rule["dir"])
        results.append({"rule": rule, "tr": stats(*a, t, yrs_tr), "te": stats(*b, t, yrs_te)})

    def passes(st):
        return st["n"] >= 30 and st["net"] > 0 and st["t"] >= PASS_T and st["pf"] >= PASS_PF and \
            all(v > 0 for v in st["yil"].values())

    by_tr = sorted(results, key=lambda r: -r["tr"]["t"])
    top = by_tr[:TOP]
    rank_tr = {id(r): k + 1 for k, r in enumerate(by_tr)}
    hind = sorted((r for r in results if r["te"]["n"] >= 30), key=lambda r: -r["te"]["t"])[:5]
    tr_net = np.array([r["tr"]["net"] for r in results])
    te_net = np.array([r["te"]["net"] for r in results])
    rho = rank_corr(np.array([r["tr"]["brut"] for r in results]), np.array([r["te"]["brut"] for r in results]))
    c = D["c"]
    bh = {}
    for y in range(2024, 2027):
        sel = np.array([datetime.fromtimestamp(x / 1000, timezone.utc).year == y for x in t])
        bh[y] = (c[sel][-1] / c[sel][0] - 1) * 100
    by_h = {H: [r for r in results if r["rule"]["H"] == H] for H in HOLDS}

    L = [f"# Rastgele strateji üreticisi — yavaş vadeler (1h/4h/12h/1d) — {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC\n",
         f"- Veri: Binance futures BTCUSDT 1 saatlik mum + funding, {datetime.fromtimestamp(t[0]/1000, timezone.utc):%Y-%m-%d} → "
         f"{datetime.fromtimestamp(t[-1]/1000, timezone.utc):%Y-%m-%d} ({len(t):,} mum). Eğitim 2020–2023 ({yrs_tr:.1f} yıl), test 2024-01 → ({yrs_te:.1f} yıl).",
         f"- Özellikler ({len(names)}): {', '.join(names)}.",
         f"- Üretilen: {args.n} (tohum {SEED}), {len(seen)} farklı kural; eğitimde ≥{MIN_TRAIN_TRADES} işlem açan aday: {len(results)}.",
         f"- Maliyet: işlem başı {2*LEG_BP:.0f} bp (2 × taker %0.05 + 1 bp kayma) + gerçek funding.",
         f"- BTC al-tut (test yılları): " + ", ".join(f"{y}: %{v:+.0f}" for y, v in bh.items()) + ".",
         "\n## 1. Genel tablo\n",
         f"- Eğitimde net kârlı: **{int((tr_net > 0).sum())} / {len(results)}**; testte net kârlı: **{int((te_net > 0).sum())} / {len(results)}**.",
         f"- Eğitimdeki brüt (komisyon öncesi) getiri testtekini ne kadar öngörüyor (sıra korelasyonu): **ρ = {rho:+.2f}**.",
         f"- Eğitimde en iyi {TOP}: ortalama net {np.mean([r['tr']['net'] for r in top]):+.1f} bp → testte "
         f"{np.mean([r['te']['net'] for r in top]):+.1f} bp/işlem.",
         "\n| Tutma | Aday | Eğitimde kârlı | Testte kârlı | Test net ort. (bp) |", "|---|---:|---:|---:|---:|"]
    for H, rs in by_h.items():
        if rs:
            L.append(f"| {H} saat | {len(rs)} | {sum(r['tr']['net'] > 0 for r in rs)} | {sum(r['te']['net'] > 0 for r in rs)} | "
                     f"{np.mean([r['te']['net'] for r in rs]):+.1f} |")
    L += [f"\n## 2. Eğitimde en iyi {TOP} (t-istatistiğine göre) → testte\n",
          "| # | Kural | Eğitim işlem/yıl | Eğitim net (bp) / t | Test işlem/yıl | Test brüt / net (bp) | Test t | PF | Test yılları net (bp toplam) | Çıta |",
          "|---:|---|---:|---|---:|---|---:|---:|---|---|"]
    for k, r in enumerate(top, 1):
        a, b = r["tr"], r["te"]
        yl = ", ".join(f"{y}: {v:+.0f}" for y, v in b["yil"].items())
        L.append(f"| {k} | {describe(r['rule'], names)} | {a['yil_islem']:.0f} | {a['net']:+.1f} / {a['t']:+.1f} | "
                 f"{b['yil_islem']:.0f} | {b['brut']:+.1f} / {b['net']:+.1f} | {b['t']:+.1f} | {b['pf']:.2f} | {yl} | "
                 f"{'GEÇTİ' if passes(b) else 'hayır'} |")
    L += ["\n## 3. Sonradan bakış: testte en yüksek t (≥30 işlem; gerçekte seçilemezdi)\n",
          "| Kural | Eğitim sırası | Eğitim net (bp) / t | Test net (bp) / t | Test işlem/yıl |", "|---|---:|---|---|---:|"]
    for r in hind:
        L.append(f"| {describe(r['rule'], names)} | {rank_tr[id(r)]} / {len(results)} | {r['tr']['net']:+.1f} / {r['tr']['t']:+.1f} | "
                 f"{r['te']['net']:+.1f} / {r['te']['t']:+.1f} | {r['te']['yil_islem']:.0f} |")
    winners = [r for r in top if passes(r["te"])]
    L.append("\n## 4. Karar\n")
    L.append(f"Çıta (önceden sabit, testte): ≥30 işlem, net > 0, t ≥ {PASS_T}, PF ≥ {PASS_PF}, her test yılı net pozitif.\n")
    if winners:
        L.append(f"**{len(winners)} strateji çıtayı geçti.** Sonraki adım: farklı tohumla tekrar, sonra testnet; gerçek para değil.")
    else:
        L.append(f"**Eğitimde seçilen {TOP} stratejiden hiçbiri testte çıtayı geçmedi.**")
    L.append("\n> Bilgi amaçlıdır, yatırım tavsiyesi değildir.")
    text = "\n".join(L)
    REPORT.write_text(text, encoding="utf-8")
    print(text)
    print(f"\nsüre {time.time() - t0:.0f} sn")


if __name__ == "__main__":
    main()
