#!/usr/bin/env python3
"""
btc_ceo_daily1_backtest.py — "10 coinde her gün işlem, günde ≥%1 net" sorusunun testi (plan: docs/CEO_GUNLUK_YUZDE1/plan.md).

Hipotezler (parametre aralıkları test görülmeden plan.md'ye yazıldı, toplam 59 varyant):
  H1 kesitsel momentum / ters dönüş, günlük (30)   H2 gün içi zaman serisi momentumu (12)
  H3 hacim patlaması sonrası ters işlem (8)         H4 kesitsel funding taşıma (9)
  H5 her ailenin seçileninin %1/gün için gereken kaldıraçla 130 USDT simülasyonu.
Maliyet: vadeli taker %0.05 + kayma %0.02 her bacakta; gerçek funding. Eğitim 2020–23, test 2024–26 (2026-12-04'e kadar).
Seçim: aile içinde eğitim Sharpe'ı (günlük ort./std) en yüksek varyant; test sonucu seçimde kullanılmaz.
130 USDT bileşik simülasyon: canlı exchangeInfo MIN_NOTIONAL altındaki bacak açılmaz, izole marj tasfiyesi
gün içi en kötü fiyatla kontrol edilir.

Veri: .cache_hist (btc_multi15_backtest.load → perp 15m, btc_funding_arb_backtest.fundings).
Kullanım: python btc_ceo_daily1_backtest.py   Çıktı: ekrana + docs/CEO_GUNLUK_YUZDE1/sonuclar.md + sonuclar.json
Bilgi amaçlıdır; yatırım tavsiyesi değildir.
"""
import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import requests

import btc_funding_arb_backtest as fa
import btc_hf_lib as hl
import btc_multi15_backtest as mb
import btc_patterns_backtest as pb
import btc_strategy_gen_slow as gs

OUT = gs.BASE_DIR / "docs" / "CEO_GUNLUK_YUZDE1"
HOUR, DAY = 3_600_000, 86_400_000
LEG = 0.0005 + 0.0002            # taker + kayma, bacak başına
CAP = 130.0
COINS = pb.COINS
K = len(COINS)
START, END, TEST = gs.START, gs.END, gs.TEST_FROM
NH = (END - START) // HOUR
ND = NH // 24
DAYS = START // DAY + np.arange(ND)
YEAR = np.array([datetime.fromtimestamp(d * 86400, timezone.utc).year for d in DAYS])
TR, TE = DAYS < TEST // DAY, DAYS >= TEST // DAY


# ---------------------------------------------------------------- veri
def hourly():
    """10 coin × saat matrisleri (o,h,l,c) + saat başına funding (o saatin sonunda ödenen)."""
    O, H, L, C = (np.full((K, NH), np.nan) for _ in range(4))
    F = np.zeros((K, NH))
    for k, s in enumerate(COINS):
        D = mb.load(s)
        i = (D["t"] - START) // HOUR
        m = (i >= 0) & (i < NH)
        i, o, h, l, c = i[m], D["o"][m], D["h"][m], D["l"][m], D["c"][m]
        first = np.r_[True, i[1:] != i[:-1]]
        last = np.r_[i[1:] != i[:-1], True]
        O[k, i[first]] = o[first]
        C[k, i[last]] = c[last]
        H[k] = pd.Series(h).groupby(i).max().reindex(range(NH)).to_numpy()
        L[k] = pd.Series(l).groupby(i).min().reindex(range(NH)).to_numpy()
        ft, fr = fa.fundings(s)
        j = (ft - START) // HOUR - 1          # 08:00'de ödenen funding → 07:00–08:00 saatini tutan öder
        ok = (j >= 0) & (j < NH)
        np.add.at(F[k], j[ok], fr[ok])
    return O, H, L, C, F


def min_notionals():
    try:
        info = requests.get(hl.FAPI + "/fapi/v1/exchangeInfo", timeout=30).json()
        mn = {s["symbol"]: float(next(x for x in s["filters"] if x["filterType"] == "MIN_NOTIONAL")["notional"])
              for s in info["symbols"]}
        return np.array([mn.get(s, 100.0) for s in COINS])
    except Exception:
        return np.array([100.0 if s == "BTCUSDT" else 20.0 for s in COINS])


# ---------------------------------------------------------------- ortak
def day_view(X):
    return X[:, :ND * 24].reshape(K, ND, 24)


class Res:
    """contrib[k,d]: coinin o günkü katkısı (ağırlıklı, net); w[k,d]: brüt ağırlık; mae[k,d]: en kötü ters hareket (oran);
    traded[d]: o gün yeni işlem var mı."""
    def __init__(self, name, contrib, w, mae, traded):
        self.name, self.contrib, self.w, self.mae, self.traded = name, contrib, w, mae, traded
        self.r = contrib.sum(0)


def stats(r, traded, mask):
    x = r[mask]
    yrs = {int(y): float(np.prod(1 + r[mask & (YEAR == y)]) - 1) for y in np.unique(YEAR[mask])}
    sd = x.std(ddof=1)
    return dict(mean=float(x.mean()), med=float(np.median(x)), sd=float(sd),
                sharpe=float(x.mean() / sd * np.sqrt(365)) if sd > 0 else 0.0,
                t=float(x.mean() / sd * np.sqrt(len(x))) if sd > 0 else 0.0,
                traded=float(traded[mask].mean()), years=yrs,
                cagr=float(np.prod(1 + x) ** (365 / len(x)) - 1))


def simulate(res, mask, lev, minN):
    """130 USDT bileşik; en küçük emir altı bacak açılmaz; izole marj: ters hareket ≥ 1/lev − %0.5 → o bacağın marjı gider."""
    eq, peak, out = CAP, CAP, dict(liq=0, skipped=0, legs=0)
    ydd, ypeak, curv = {}, {}, []
    for d in np.flatnonzero(mask):
        y = int(YEAR[d])
        if y not in ypeak:
            ypeak[y] = eq
        r = 0.0
        for k in range(K):
            a = res.w[k, d]
            if a <= 0:
                continue
            out["legs"] += 1
            if eq * a * lev < minN[k]:
                out["skipped"] += 1
                continue
            if res.mae[k, d] >= 1 / lev - 0.005:
                r -= a
                out["liq"] += 1
            else:
                r += lev * res.contrib[k, d]
        eq = max(eq * (1 + r), 0.0)
        curv.append(eq)
        peak, ypeak[y] = max(peak, eq), max(ypeak[y], eq)
        ydd[y] = max(ydd.get(y, 0.0), 1 - eq / ypeak[y] if ypeak[y] > 0 else 1.0)
        if eq < 1:
            break
    c = np.array(curv)
    out.update(final=float(eq), maxdd=float(np.max(1 - c / np.maximum.accumulate(c))) if len(c) else 0.0,
               year_dd={k: float(v) for k, v in ydd.items()})
    return out


# ---------------------------------------------------------------- hipotezler
def h1_xs(Cd, Hd, Ld, Fd, k_look, n, mode):
    """Günlük kesitsel: dünkü kapanışa göre son k günlük getiri sırası; 1 gün tut."""
    close = Cd[:, :, -1]                                     # gün sonu kapanış
    prev = np.full_like(close, np.nan)
    prev[:, 1:] = close[:, :-1]
    past = np.full_like(close, np.nan)
    past[:, k_look + 1:] = close[:, k_look:-1] / close[:, :-k_look - 1] - 1   # gün başına kadar bilinen
    W = np.zeros_like(close)
    for d in range(ND):
        ok = np.isfinite(past[:, d]) & np.isfinite(close[:, d]) & np.isfinite(prev[:, d])
        if ok.sum() < 2 * n + 2:
            continue
        idx = np.flatnonzero(ok)
        order = idx[np.argsort(past[idx, d])]
        lo, hi = order[:n], order[-n:]
        sgn = 1 if mode == "mom" else -1
        W[hi, d] = sgn * 0.5 / n
        W[lo, d] = -sgn * 0.5 / n
    return _daily_hold(W, Cd, Hd, Ld, Fd)


def _daily_hold(W, Cd, Hd, Ld, Fd):
    close = Cd[:, :, -1]
    prev = np.full_like(close, np.nan)
    prev[:, 1:] = close[:, :-1]
    ret = np.nan_to_num(close / prev - 1)
    fund = np.nan_to_num(Fd.sum(2))
    Wp = np.zeros_like(W)
    Wp[:, 1:] = W[:, :-1]
    turn = np.abs(W - Wp)
    contrib = W * ret - W * fund - turn * LEG
    hi = np.nanmax(Hd, 2) / prev - 1
    lo = 1 - np.nanmin(Ld, 2) / prev
    mae = np.nan_to_num(np.where(W > 0, lo, np.where(W < 0, hi, 0.0)))
    traded = (turn.sum(0) > 1e-9)
    return contrib, np.abs(W), mae, traded


def h2_intraday(Cd, Hd, Ld, Fd, h, mode):
    """Her coin: 00→h getirisi yönünde (mom) ya da tersine (rev) h→24 tut. Coin başı 1/10."""
    prev = np.full(Cd.shape[:2], np.nan)
    prev[:, 1:] = Cd[:, :-1, -1]
    ent = Cd[:, :, h - 1]
    ext = Cd[:, :, -1]
    sig = np.sign(ent / prev - 1) * (1 if mode == "mom" else -1)
    sig = np.nan_to_num(sig)
    sig[~np.isfinite(ext / ent)] = 0
    w = 0.1 * sig
    ret = np.nan_to_num(ext / ent - 1)
    fund = np.nan_to_num(Fd[:, :, h:].sum(2))
    contrib = w * ret - w * fund - np.abs(w) * 2 * LEG
    hi = np.nanmax(Hd[:, :, h:], 2) / ent - 1
    lo = 1 - np.nanmin(Ld[:, :, h:], 2) / ent
    mae = np.nan_to_num(np.where(w > 0, lo, np.where(w < 0, hi, 0.0)))
    return contrib, np.abs(w), mae, np.abs(w).sum(0) > 0


def h3_volume(X, m, Hh):
    """15m hacim ≥ X × son 7 gün medyanı ve |mum| ≥ m → sonraki mum açılışında ters yönde, Hh saat. Coin başı 1/10."""
    contrib, w, mae = np.zeros((K, ND)), np.zeros((K, ND)), np.zeros((K, ND))
    traded = np.zeros(ND, bool)
    nb = Hh * 4
    for k, s in enumerate(COINS):
        D = mb.load(s)
        t, o, h, l, c, v = D["t"], D["o"], D["h"], D["l"], D["c"], D["v"]
        med = pd.Series(v).rolling(672, min_periods=672).median().shift(1).to_numpy()
        mv = c / o - 1
        ev = np.flatnonzero((v >= X * med) & (np.abs(mv) >= m) & (t >= START) & (t < END))
        ft, fr = fa.fundings(s)
        busy = -1
        for i in ev:
            if i <= busy or i + nb >= len(t):
                continue
            side = -np.sign(mv[i])
            e, x = o[i + 1], c[i + nb]
            fsum = fr[(ft > t[i + 1]) & (ft <= t[i + nb] + 900_000)].sum()
            net = side * (x / e - 1) - side * fsum - 2 * LEG
            adv = (h[i + 1:i + nb + 1].max() / e - 1) if side < 0 else (1 - l[i + 1:i + nb + 1].min() / e)
            de = (t[i + 1] - START) // DAY
            dx = (t[i + nb] - START) // DAY
            if dx >= ND:
                continue
            contrib[k, dx] += 0.1 * net
            w[k, dx] = 0.1
            mae[k, dx] = max(mae[k, dx], adv)
            traded[de] = True
            busy = i + nb
    return contrib, w, mae, traded


def h4_carry(Cd, Hd, Ld, Fd, D_look, n):
    """Son D günün ortalama funding'i en düşük n coin long, en yüksek n coin short; 1 gün."""
    fday = Fd.sum(2)                                   # gün içi funding toplamı (o gün bilinen = önceki günler)
    avail = np.isfinite(Cd[:, :, -1])
    W = np.zeros(fday.shape)
    for d in range(D_look + 1, ND):
        f = fday[:, d - D_look:d].mean(1)
        ok = avail[:, d] & avail[:, d - 1] & avail[:, d - D_look]
        if ok.sum() < 2 * n + 2:
            continue
        idx = np.flatnonzero(ok)
        order = idx[np.argsort(f[idx])]
        W[order[:n], d] = 0.5 / n
        W[order[-n:], d] = -0.5 / n
    return _daily_hold(W, Cd, Hd, Ld, Fd)


# ---------------------------------------------------------------- ana
def main():
    O, H, L, C, F = hourly()
    Cd, Hd, Ld, Fd = day_view(C), day_view(H), day_view(L), day_view(F)
    # eksik saatleri önceki kapanışla doldur (gün sonu kapanışı için)
    Cd = pd.DataFrame(C.T).ffill(limit=3).to_numpy().T[:, :ND * 24].reshape(K, ND, 24)
    minN = min_notionals()
    fams = {
        "H1 kesitsel": [(f"k={k} n={n} {m}", lambda k=k, n=n, m=m: h1_xs(Cd, Hd, Ld, Fd, k, n, m))
                        for k in (1, 3, 7, 14, 28) for n in (1, 2, 3) for m in ("mom", "rev")],
        "H2 gün içi": [(f"h={h} {m}", lambda h=h, m=m: h2_intraday(Cd, Hd, Ld, Fd, h, m))
                       for h in (1, 6, 12, 18, 22, 23) for m in ("mom", "rev")],
        "H3 hacim tersi": [(f"X={x} m={mm*100:.1f}% H={hh}s", lambda x=x, mm=mm, hh=hh: h3_volume(x, mm, hh))
                           for x in (5, 10) for mm in (0.015, 0.03) for hh in (1, 4)],
        "H4 funding taşıma": [(f"D={dd} n={n}", lambda dd=dd, n=n: h4_carry(Cd, Hd, Ld, Fd, dd, n))
                              for dd in (1, 3, 7) for n in (1, 2, 3)],
    }
    bh = np.nanmean(np.where(np.isfinite(Cd[:, 1:, -1] / Cd[:, :-1, -1]), Cd[:, 1:, -1] / Cd[:, :-1, -1] - 1, np.nan), 0)
    bh = np.r_[0.0, np.nan_to_num(bh)]
    BH = dict(tr=stats(bh, np.ones(ND, bool), TR), te=stats(bh, np.ones(ND, bool), TE))
    allv, chosen = [], {}
    for fam, vs in fams.items():
        best = None
        for name, fn in vs:
            res = Res(name, *fn())
            st_tr, st_te = stats(res.r, res.traded, TR), stats(res.r, res.traded, TE)
            allv.append(dict(fam=fam, name=name, tr=st_tr, te=st_te))
            print(f"{fam:18s} {name:22s} eğitim ort %{st_tr['mean']*100:+.3f} Sh {st_tr['sharpe']:+.2f} | "
                  f"test ort %{st_te['mean']*100:+.3f} Sh {st_te['sharpe']:+.2f}", flush=True)
            if best is None or st_tr["sharpe"] > best[1]["sharpe"]:
                best = (res, st_tr, st_te)
        res, st_tr, st_te = best
        sim1 = simulate(res, TE, 1.0, minN)
        sim_tr = simulate(res, TR, 1.0, minN)
        levx = 0.01 / st_te["mean"] if st_te["mean"] > 0 else None
        simL = simulate(res, TE, levx, minN) if levx else None
        ok = dict(
            traded=st_te["traded"] >= 0.9,
            mean=st_te["mean"] >= 0.01,
            median=st_te["med"] > 0,
            years=all(v > 0 for v in st_te["years"].values()),
            dd=max(sim1["year_dd"].values()) <= 0.5 and sim1["liq"] == 0,
            consistent=st_tr["mean"] > 0 and st_te["mean"] >= st_tr["mean"] / 2,
        )
        second = (all(v > 0 for v in st_te["years"].values()) and st_te["cagr"] > 0
                  and st_te["sharpe"] > BH["te"]["sharpe"])
        chosen[fam] = dict(name=res.name, tr=st_tr, te=st_te, sim1_test=sim1, sim1_train=sim_tr,
                           lev_for_1pct=levx, simL_test=simL, primary=ok, primary_pass=all(ok.values()),
                           secondary_pass=second, n_variants=len(vs))
    json.dump(dict(chosen=chosen, all=allv, bh=BH, min_notional=dict(zip(COINS, minN.tolist())),
                   generated=datetime.now(timezone.utc).isoformat()),
              open(OUT / "sonuclar.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    write_md(chosen, allv, BH, minN)


def write_md(chosen, allv, BH, minN):
    p = lambda x: f"%{x*100:+.3f}"
    P = lambda x: f"%{x*100:+.1f}"
    L_ = [f"# CEO testi sonuçları — {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC\n",
          f"Toplam {len(allv)} varyant. Eşit ağırlık al-tut test: günlük ort. {p(BH['te']['mean'])}, Sharpe {BH['te']['sharpe']:.2f}, "
          f"yıllar " + ", ".join(f"{y}: {P(v)}" for y, v in BH['te']['years'].items()) + "\n",
          "## Ailede eğitimde seçilen varyant\n",
          "| Aile | Seçilen | İşlemli gün (test) | Eğitim ort./gün | Test ort./gün | Test medyan | Test Sharpe | Test yıllık | "
          "Test yılları | 130 USDT 1x test sonu | Yıl içi en büyük düşüş | %1/gün için kaldıraç | O kaldıraçla 130 USDT | Ana çıta | 2. çıta |",
          "|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---|---|---|"]
    for fam, c in chosen.items():
        tr, te, s1, sL = c["tr"], c["te"], c["sim1_test"], c["simL_test"]
        lv = f"{c['lev_for_1pct']:.0f}x" if c["lev_for_1pct"] else "— (test ort. ≤ 0)"
        sl = (f"{sL['final']:.2f} USDT, düşüş %{sL['maxdd']*100:.0f}, tasfiye {sL['liq']}" if sL else "—")
        L_.append(f"| {fam} | {c['name']} | %{te['traded']*100:.0f} | {p(tr['mean'])} | {p(te['mean'])} | {p(te['med'])} | "
                  f"{te['sharpe']:.2f} | {P(te['cagr'])} | " + ", ".join(f"{y}: {P(v)}" for y, v in te['years'].items())
                  + f" | {s1['final']:.1f} USDT (atlanan bacak {s1['skipped']}/{s1['legs']}) | %{max(s1['year_dd'].values())*100:.0f} | "
                  f"{lv} | {sl} | {'GEÇTİ' if c['primary_pass'] else 'geçmedi'} | {'GEÇTİ' if c['secondary_pass'] else 'geçmedi'} |")
    L_ += ["\n## Tüm varyantlar (eğitim / test)\n", "| Aile | Varyant | Eğitim ort. | Eğitim Sharpe | Test ort. | Test Sharpe | Test t |",
           "|---|---|---:|---:|---:|---:|---:|"]
    for v in allv:
        L_.append(f"| {v['fam']} | {v['name']} | {p(v['tr']['mean'])} | {v['tr']['sharpe']:.2f} | {p(v['te']['mean'])} | "
                  f"{v['te']['sharpe']:.2f} | {v['te']['t']:.1f} |")
    L_.append("\nEn küçük emir (canlı exchangeInfo): " + ", ".join(f"{s[:-4]} {m:g}" for s, m in zip(COINS, minN)))
    L_.append("\n> Bilgi amaçlıdır, yatırım tavsiyesi değildir.")
    (OUT / "sonuclar.md").write_text("\n".join(L_), encoding="utf-8")
    print("\n".join(L_[:12]))


if __name__ == "__main__":
    main()
