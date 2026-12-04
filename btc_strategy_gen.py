#!/usr/bin/env python3
"""
btc_strategy_gen.py — Rastgele strateji üreticisi: binlerce bağımsız kural üretir, 1. yılda en iyileri
seçer, 2-3. yılda dokunmadan test eder. Soru: geçmişte iyi görünen üretilmiş bir strateji yeni veride de
kazandırıyor mu, yoksa şans mı?

Veri: btc_hist_build.py'nin 3 yıllık arşiv örneği (60 gün; yıl 1 eğitim, yıl 2-3 test).
Kural: 1-3 koşul (özellik > veya < eşik; eşik eğitim yılının yüzdelik dilimlerinden), long ya da short,
sabit tutma süresi (10 sn – 15 dk). Sinyalden 1 sn sonra giriş, maliyet 2 × taker + spread,
pozisyonlar üst üste binmez. Sadece eğitimde günde >=10 işlem açanlar aday olur (kullanıcının hedefi).

Kullanım:  python btc_strategy_gen.py [--n 5000]
Çıktı: ekrana ve docs/STRATEJI_URETICI_RAPORU.md

Bilgi amaçlıdır; yatırım tavsiyesi değildir.
"""
import argparse
import time
from datetime import datetime, timezone

import numpy as np

import btc_hist_analyze as ha
import btc_hist_build as hb
import btc_rec_analyze as ra

HOLDS = (10, 30, 60, 300, 900)       # en uzun tutma + gecikme < günler arası boşluk (1000 sn)
QS = (0.01, 0.02, 0.05, 0.1, 0.2, 0.3, 0.5, 0.7, 0.8, 0.9, 0.95, 0.98, 0.99)
TOP = 20
SEED = 7
REPORT = hb.BASE_DIR / "docs" / "STRATEJI_URETICI_RAPORU.md"


def add_features(S, mid, F):
    """Arşiv analizindeki özelliklere daha yavaş pencereler ve gün içi saat eklenir."""
    F["mom300"] = ra.lag_ret(mid, 300)
    F["mom900"] = ra.lag_ret(mid, 900)
    b, s = ra.rsum(S["buyv"], 300), ra.rsum(S["sellv"], 300)
    F["akis300"] = np.divide(b - s, b + s, out=np.full(len(b), np.nan), where=(b + s) > 0)
    F["hacim300"] = np.log1p(b + s)
    r1 = np.zeros(len(mid))
    r1[1:] = (mid[1:] / mid[:-1] - 1) * 1e4
    r1 = np.nan_to_num(r1)
    F["oynaklik300"] = np.sqrt(np.maximum(ra.rsum(r1 ** 2, 300) / 300 - (ra.rsum(r1, 300) / 300) ** 2, 0))
    F["saat_utc"] = ((S["t"] % 86400) // 3600).astype(float)


def sim(cand, H, fwd, cost, direction):
    """cand: sinyalin açık olduğu sıralı indeksler. Üst üste binmeyen işlemler (açgözlü)."""
    if len(cand) == 0:
        return cand, np.array([]), np.array([])
    nxt = np.searchsorted(cand, cand + ra.LATENCY + H)
    take, j, n = [], 0, len(cand)
    while j < n:
        take.append(j)
        j = nxt[j]
    idx = cand[take]
    gross = direction * fwd[idx]
    return idx, gross, gross - cost[idx]


def describe(rule, names):
    conds = " VE ".join(f"{names[f]} {'>' if op > 0 else '<'} %{int(q*100)}" for f, op, q in rule["conds"])
    return f"{'LONG' if rule['dir'] > 0 else 'SHORT'} eğer {conds}, {rule['H']} sn tut"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=5000, help="üretilecek strateji sayısı")
    args = ap.parse_args()
    t0 = time.time()

    S, year, blocks = ha.load()
    t = S["t"]
    mid, spread, F = ra.features(S, book_limit=60, oi_limit=400)
    add_features(S, mid, F)
    names = list(F)
    X = [F[k] for k in names]
    cost = 2 * ra.TAKER * 1e4 + spread
    fwds = {H: ra.forward(mid, H) for H in HOLDS}
    train, test = year == 0, year >= 1
    nd_tr = sum(1 for y, _, _ in blocks if y == 0)
    nd_te = len(blocks) - nd_tr
    valid = {H: np.isfinite(fwds[H]) & np.isfinite(cost) for H in HOLDS}
    thr = [{q: np.nanquantile(x[train], q) for q in QS} for x in X]   # eşikler sadece eğitimden
    print(f"veri hazır ({time.time() - t0:.0f} sn), {len(names)} özellik", flush=True)

    rng = np.random.default_rng(SEED)
    results, seen = [], set()
    for i in range(args.n):
        k = int(rng.integers(1, 4))
        conds = [(int(rng.integers(len(names))), int(rng.choice([-1, 1])), float(rng.choice(QS))) for _ in range(k)]
        rule = {"conds": sorted(set(conds)), "dir": int(rng.choice([-1, 1])), "H": int(rng.choice(HOLDS))}
        key = describe(rule, names)
        if key in seen:          # aynı kural ikinci kez üretildiyse sayma
            continue
        seen.add(key)
        m = np.ones(len(t), dtype=bool)
        for f, op, q in rule["conds"]:
            m &= (X[f] > thr[f][q]) if op > 0 else (X[f] < thr[f][q])
        m &= valid[rule["H"]]
        idx_tr, g_tr, n_tr = sim(np.flatnonzero(m & train), rule["H"], fwds[rule["H"]], cost, rule["dir"])
        tpd = len(n_tr) / nd_tr
        if tpd >= ra.PASS_TRADES_PER_DAY:
            idx_te, g_te, n_te = sim(np.flatnonzero(m & test), rule["H"], fwds[rule["H"]], cost, rule["dir"])
            results.append({"rule": rule, "tr": ra.stats(idx_tr, n_tr, g_tr, t, nd_tr),
                            "te": ra.stats(idx_te, n_te, g_te, t, nd_te)})
        if (i + 1) % 1000 == 0:
            print(f"{i + 1}/{args.n} üretildi, aday {len(results)} ({time.time() - t0:.0f} sn)", flush=True)

    def passes(st):
        return (st["gun_islem"] >= ra.PASS_TRADES_PER_DAY and st["net"] > 0 and st["t"] >= ra.PASS_T
                and st["pf"] >= ra.PASS_PF and st["poz_gun"] >= ra.PASS_POS_DAYS and st["yari1"] > 0 and st["yari2"] > 0)

    tr_net = np.array([r["tr"]["net"] for r in results])
    te_net = np.array([r["te"]["net"] for r in results])
    tr_gross = np.array([r["tr"]["brut"] for r in results])
    te_gross = np.array([r["te"]["brut"] for r in results])
    rho = ra.rank_corr(tr_gross, te_gross, step=1)
    top = sorted(results, key=lambda r: -r["tr"]["net"])[:TOP]
    hind = sorted((r for r in results if r["te"]["gun_islem"] >= ra.PASS_TRADES_PER_DAY),
                  key=lambda r: -r["te"]["net"])[:5]
    rank_tr = {id(r): k + 1 for k, r in enumerate(sorted(results, key=lambda r: -r["tr"]["net"]))}

    L = [f"# Rastgele strateji üreticisi — {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC\n",
         f"- Veri: Binance arşivi, {len(blocks)} gün; yıl 1 eğitim ({nd_tr} gün), yıl 2-3 test ({nd_te} gün). "
         f"Özellikler ({len(names)}): {', '.join(names)}.",
         f"- Üretilen strateji: {args.n} (tohum {SEED}), tekrarlar atılınca {len(seen)} farklı kural; eğitimde günde ≥{ra.PASS_TRADES_PER_DAY} işlem açan aday: {len(results)}.",
         f"- Maliyet ort. {np.nanmean(cost):.2f} bp/işlem (2 × taker %{ra.TAKER*100:.2f} + spread), giriş sinyalden {ra.LATENCY} sn sonra.",
         "\n## 1. Genel tablo\n",
         f"- Eğitimde net kârlı aday: **{int((tr_net > 0).sum())} / {len(results)}**; testte net kârlı: **{int((te_net > 0).sum())} / {len(results)}**.",
         f"- Komisyon öncesi (brüt) ortalama: eğitim {np.mean(tr_gross):+.2f} bp, test {np.mean(te_gross):+.2f} bp; "
         f"en yüksek brüt: eğitim {np.max(tr_gross):+.2f} bp, test {np.max(te_gross):+.2f} bp.",
         f"- Eğitimdeki brüt performans testtekini ne kadar öngörüyor (sıra korelasyonu): **ρ = {rho:+.2f}** "
         "(1 = tamamen, 0 = hiç). Pozitifse verideki bir örüntü gerçekten tekrarlanıyor; asıl soru büyüklük: "
         f"eğitimde en iyi {TOP}'nin brüt ortalaması {np.mean([r['tr']['brut'] for r in top]):+.2f} bp → "
         f"testte {np.mean([r['te']['brut'] for r in top]):+.2f} bp (maliyet ~{np.nanmean(cost):.1f} bp).",
         f"\n## 2. Eğitimde en iyi {TOP} strateji → testte (seçim sadece eğitimle yapıldı)\n",
         "| # | Kural | Eğitim işlem/gün | Eğitim brüt / net (bp) | Test işlem/gün | Test brüt / net (bp) | t | PF | Pozitif gün | Çıta |",
         "|---:|---|---:|---|---:|---|---:|---:|---:|---|"]
    for k, r in enumerate(top, 1):
        a, b = r["tr"], r["te"]
        L.append(f"| {k} | {describe(r['rule'], names)} | {a['gun_islem']:.0f} | {a['brut']:+.2f} / {a['net']:+.2f} | "
                 f"{b['gun_islem']:.0f} | {b['brut']:+.2f} / {b['net']:+.2f} | {b['t']:+.1f} | {b['pf']:.2f} | "
                 f"%{b['poz_gun']*100:.0f} | {'GEÇTİ' if passes(b) else 'hayır'} |")
    L.append(f"\n## 3. Sonradan bakış: testte günde ≥{ra.PASS_TRADES_PER_DAY} işlemle en iyi 5 (gerçekte seçilemezdi)\n")
    L.append("Bunlar testi gördükten sonra seçildi; eğitimdeki sıraları, önceden bulunamayacaklarını gösterir.\n")
    L.append("| Kural | Eğitim sırası | Eğitim net (bp) | Test net (bp) | Test işlem/gün |")
    L.append("|---|---:|---:|---:|---:|")
    for r in hind:
        L.append(f"| {describe(r['rule'], names)} | {rank_tr[id(r)]} / {len(results)} | {r['tr']['net']:+.2f} | "
                 f"{r['te']['net']:+.2f} | {r['te']['gun_islem']:.0f} |")
    winners = [r for r in top if passes(r["te"])]
    L.append("\n## 4. Karar\n")
    L.append(f"Çıta (önceden sabit): testte ≥{ra.PASS_TRADES_PER_DAY} işlem/gün, net > 0 ve t ≥ {ra.PASS_T}, PF ≥ {ra.PASS_PF}, "
             f"günlerin ≥%{ra.PASS_POS_DAYS*100:.0f}'i pozitif, testin iki yarısı da pozitif.\n")
    if winners:
        L.append(f"**{len(winners)} strateji çıtayı geçti** — testnet'te canlı doğrulama gerekir, gerçek para değil.")
    else:
        L.append(f"**Eğitimde seçilen {TOP} stratejiden hiçbiri testte çıtayı geçmedi.**")
    L.append("\n> Bilgi amaçlıdır, yatırım tavsiyesi değildir.")
    text = "\n".join(L)
    REPORT.write_text(text, encoding="utf-8")
    print(text)
    print(f"\nsüre {time.time() - t0:.0f} sn")


if __name__ == "__main__":
    main()
