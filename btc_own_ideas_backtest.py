#!/usr/bin/env python3
"""
btc_own_ideas_backtest.py — Kendi ürettiğimiz 5 hipotez (mekanizmadan türetilmiş), 10 coin, Binance vadeli.

Hipotezler ve ızgara (sonuç görülmeden sabit; her fikirde 4 ayar, toplam 20):
  1 COINBASE PRİMİ (sadece BTC): p = Coinbase BTC-USD / (Binance spot BTCUSDT × Coinbase USDT-USD) − 1, saatlik.
    (USDT-USD Coinbase'de Haziran 2021'den önce yok → 1 kabul.) Her gün 00:00 UTC'de son 24 saatin ortalama primi,
    önceki 30 günün günlük ortalamalarına göre z-skoru. Tüm sermaye BTC'de.
    a) z > 0 → LONG, değilse nakit   b) z > 0 → LONG, değilse SHORT   c) z > 1 → LONG, z < −1 → SHORT, arası nakit
    d) z > 1 → LONG, değilse nakit.  Karşılaştırma: BTC al-tut.
  2 BTC ÖNCÜLÜĞÜ (9 altcoin): her H saatte bir karar. BTC'nin son H saatlik log getirisi |g| > k × (BTC H-saatlik
    getirilerinin son 30 gün std'si) ve altcoin aynı yönde BTC'nin yarısından az hareket ettiyse (sign(g)·(g − g_alt)
    > |g|/2) → altcoin sign(g) yönünde, H saat tut. Coin başı 1/9. H ∈ {1, 4} × k ∈ {1.5, 2}.
  3 KALABALIK POZİSYON (10 coin, günlük): f = son 7 günün ortalama funding'i, z = f'nin önceki 90 güne göre z-skoru,
    m = son L günün getirisi.  a) m>0 ve z<0 (yükseliş funding'siz, "sağlıklı") → LONG, değilse nakit (L=7)
    b) a ile aynı, L=30   c) m>0 ve z>2 ("kalabalık long") → SHORT, değilse nakit (L=7)
    d) a + c birlikte (L=7). Coin başı 1/10.
  4 SIKIŞMA + AKIŞ (10 coin, saatlik): son 24 saatin saatlik getiri std'si, önceki 60 günün aynı ölçüsüne göre
    yüzdelik < P ise "sıkışma". Sıkışmada kapanış son 24 saatin en yükseğinin üstüne çıkarsa LONG, en düşüğünün
    altına inerse SHORT; akış filtresinde ayrıca son 24 saat taker alış oranı > 0.5 (long) / < 0.5 (short).
    24 saat tut. P ∈ {%10, %20} × akış filtresi {açık, kapalı}. Coin başı 1/10.
  5 HAFTA SONU BOŞLUĞU (10 coin): hafta sonu hareketi = Cuma 21:00 → Pazar 22:00 UTC getirisi. Pazar 22:00'de ters
    yönde pozisyon, H saat tut. H ∈ {24, 48} × eşik {yok, |hareket| > %2}. Coin başı 1/10.

Ortak: karar bir mumun kapanışında, pozisyon sonraki mumdan. Kaldıraçsız (toplam brüt ≤ 1). Maliyet |Δağırlık| ×
  %0.06 (taker + kayma). Gerçek perp funding (long öder, short alır). Veri: vadeli 15m → 1 saatlik (eksik saat atılır).
Seçim: her fikirde 4 ayar içinden eğitim (2020–2023) Sharpe'ı en yüksek olan; test (2024–2026) dokunulmadan.
Çıta (portföy testleriyle aynı): test Sharpe ≥ 0.5, yıllık getiri > 0, en büyük düşüş karşılaştırmanın (fikir 1: BTC
  al-tut, diğerleri: 10 coin eşit al-tut) düşüşünden küçük, test yıllarının ≥ 2'si pozitif.
  5 fikir denendiği için geçen fikir "aday" sayılır, kanıt değil; sağlamlık testi + sanal hesap gerekir.

Kullanım: python btc_own_ideas_backtest.py   Çıktı: ekrana ve docs/KENDI_FIKIRLER_TESTI.md
Bilgi amaçlıdır; yatırım tavsiyesi değildir.
"""
import sys
import time
from datetime import datetime, timezone

import numpy as np
import requests

import btc_funding_arb_backtest as fa
import btc_multi15_backtest as mb
import btc_patterns_backtest as pb
import btc_strategy_gen_slow as gs
import btc_trend_portfolio_backtest as tp

REPORT = gs.BASE_DIR / "docs" / "KENDI_FIKIRLER_TESTI.md"
HR = 3_600_000
DAY = 86_400_000
COST = 0.0006
COINS = list(pb.COINS)
NC = len(COINS)
BTC = COINS.index("BTCUSDT")
CB_START = datetime(2019, 12, 1, tzinfo=timezone.utc)


# --------------------------------------------------------------------------- veri
def coinbase(product):
    f = gs.CACHE / f"coinbase_{product}_1h.npz"
    if f.exists():
        z = np.load(f)
        return z["t"], z["c"]
    rows, s = {}, CB_START
    end = datetime.fromtimestamp(gs.END / 1000, timezone.utc)
    while s < end:
        e = min(s.timestamp() + 300 * 3600, end.timestamp())
        url = f"https://api.exchange.coinbase.com/products/{product}/candles"
        for _ in range(5):
            r = requests.get(url, params={"granularity": 3600, "start": s.isoformat(),
                                          "end": datetime.fromtimestamp(e, timezone.utc).isoformat()}, timeout=20)
            if r.status_code == 200:
                for k in r.json():
                    rows[int(k[0]) * 1000] = float(k[4])
                break
            time.sleep(2)
        s = datetime.fromtimestamp(e, timezone.utc)
        time.sleep(0.15)
    t = np.array(sorted(rows), dtype=np.int64)
    c = np.array([rows[x] for x in t])
    np.savez(f, t=t, c=c)
    return t, c


def hourly():
    """10 coin × saat matrisleri: C (kapanış), H, L (yüksek/düşük), V, TB (taker alış), F (funding, saatine)."""
    t0, t1 = gs.START // HR, gs.END // HR
    T = t1 - t0
    hours = np.arange(t0, t1)
    M = {k: np.full((NC, T), np.nan) for k in ("C", "H", "L", "V", "TB")}
    F = np.zeros((NC, T))
    for k, s in enumerate(COINS):
        D = mb.load(s)
        g = D["t"] // HR
        idx = np.flatnonzero(np.r_[True, g[1:] != g[:-1]])
        last = np.r_[idx[1:], len(g)] - 1
        full = (last - idx + 1) == 4
        hh = g[idx][full]
        j = hh - t0
        ok = (j >= 0) & (j < T)
        vals = dict(C=D["c"][last][full], H=np.maximum.reduceat(D["h"], idx)[full],
                    L=np.minimum.reduceat(D["l"], idx)[full], V=np.add.reduceat(D["v"], idx)[full],
                    TB=np.add.reduceat(D["tb"], idx)[full])
        for key, v in vals.items():
            M[key][k, j[ok]] = v[ok]
        ft, fr = fa.fundings(s)
        fj = ft // HR - t0
        okf = (fj >= 0) & (fj < T)
        np.add.at(F[k], fj[okf], fr[okf])
    R = np.zeros_like(M["C"])
    R[:, 1:] = np.nan_to_num(M["C"][:, 1:] / M["C"][:, :-1] - 1)
    return hours, M, R, F


# --------------------------------------------------------------------------- motor
def run(W, R, F):
    """W[:, t]: t saatinin kapanışında hedef ağırlık → t+1 saatinin getirisine uygulanır. Saatlik net getiri."""
    pos = np.zeros_like(W)
    pos[:, 1:] = W[:, :-1]
    turn = np.abs(np.diff(np.c_[np.zeros(W.shape[0]), pos], axis=1))
    return (R * pos - F * pos - turn * COST).sum(0), turn.sum()


def to_daily(r, hours):
    d = hours // 24
    idx = np.flatnonzero(np.r_[True, d[1:] != d[:-1]])
    return np.multiply.reduceat(1 + r, idx) - 1, d[idx]


def hold(sig_at, H, T):
    """sig_at: {t: vektör} karar anları → H saat tutulan ağırlık matrisi."""
    W = np.zeros((NC, T))
    for t, v in sig_at.items():
        W[:, t:min(T, t + H)] = v[:, None]
    return W


# --------------------------------------------------------------------------- fikirler
def idea1(hours, M, variant):
    tb, cb = coinbase("BTC-USD")
    tu, cu = coinbase("USDT-USD")
    sp = np.load(gs.CACHE / "BTCUSDT_spot1h_2020_2026-12-04.npz")
    T = len(hours)
    def on_grid(t, c):
        out = np.full(T, np.nan)
        j = t // HR - hours[0]
        ok = (j >= 0) & (j < T)
        out[j[ok]] = c[ok]
        return out
    cbg, usd, bn = on_grid(tb, cb), on_grid(tu, cu), on_grid(sp["t"], sp["c"])
    usd = np.where(np.isfinite(usd), usd, 1.0)
    prem = cbg / (bn * usd) - 1
    W = np.zeros((NC, T))
    days = {}
    for t in range(T):
        if hours[t] % 24 == 23:                    # gün sonu saati kapanışı = 00:00 UTC
            days[t] = np.nanmean(prem[t - 23:t + 1]) if np.isfinite(prem[t - 23:t + 1]).sum() >= 12 else np.nan
    keys = sorted(days)
    vals = np.array([days[k] for k in keys])
    prev = 0.0
    for i, t in enumerate(keys):
        hist = vals[max(0, i - 30):i]
        hist = hist[np.isfinite(hist)]
        if len(hist) < 20 or not np.isfinite(vals[i]):
            s = 0.0
        else:
            z = (vals[i] - hist.mean()) / hist.std(ddof=1) if hist.std(ddof=1) > 0 else 0
            s = {"a": 1.0 if z > 0 else 0.0, "b": 1.0 if z > 0 else -1.0,
                 "c": 1.0 if z > 1 else (-1.0 if z < -1 else 0.0), "d": 1.0 if z > 1 else 0.0}[variant]
        end = keys[i + 1] if i + 1 < len(keys) else T
        W[BTC, t:end] = s
        prev = s
    return W, prem


def idea2(M, H, k):
    C = M["C"]
    T = C.shape[1]
    lc = np.log(C)
    sig = {}
    win = 30 * 24 // H
    for t in range(30 * 24 + H, T, H):
        g = lc[BTC, t] - lc[BTC, t - H]
        past = lc[BTC, t - 30 * 24:t + 1:H]
        past = np.diff(past)
        if not np.isfinite(g) or np.isnan(past).any() or len(past) < win - 1:
            continue
        sd = past.std(ddof=1)
        if sd <= 0 or abs(g) <= k * sd:
            continue
        v = np.zeros(NC)
        for a in range(NC):
            if a == BTC:
                continue
            ga = lc[a, t] - lc[a, t - H]
            if np.isfinite(ga) and np.sign(g) * (g - ga) > abs(g) / 2:
                v[a] = np.sign(g) / (NC - 1)
        if v.any():
            sig[t] = v
    return hold(sig, H, T)


def idea3(hours, M, F, variant):
    """Günlük karar (00:00 UTC), funding günlük toplamlarından."""
    C = M["C"]
    T = C.shape[1]
    ends = [t for t in range(T) if hours[t] % 24 == 23]
    fd = np.array([F[:, max(0, t - 23):t + 1].sum(1) for t in ends]).T          # coin × gün funding toplamı
    cd = C[:, ends]
    L = 30 if variant == "b" else 7
    W = np.zeros((NC, T))
    for i, t in enumerate(ends):
        if i < 97:
            continue
        f7 = fd[:, i - 6:i + 1].mean(1)
        f7_hist = np.array([fd[:, j - 6:j + 1].mean(1) for j in range(i - 90, i)]).T
        sd = f7_hist.std(1, ddof=1)
        z = np.where(sd > 0, (f7 - f7_hist.mean(1)) / np.where(sd > 0, sd, 1), 0)
        m = cd[:, i] / cd[:, i - L] - 1
        ok = np.isfinite(m) & np.isfinite(cd[:, i])
        lo = (m > 0) & (z < 0)
        sh = (m > 0) & (z > 2)
        if variant in ("a", "b"):
            s = lo * 1.0
        elif variant == "c":
            s = -(sh * 1.0)
        else:
            s = lo * 1.0 - sh * 1.0
        end = ends[i + 1] if i + 1 < len(ends) else T
        W[:, t:end] = (np.where(ok, s, 0) / NC)[:, None]
    return W


def idea4(M, P, flow):
    C, Hh, Ll, V, TB = M["C"], M["H"], M["L"], M["V"], M["TB"]
    T = C.shape[1]
    R = np.full_like(C, np.nan)
    R[:, 1:] = C[:, 1:] / C[:, :-1] - 1
    sig = {}
    busy = np.zeros(NC, dtype=int)                       # pozisyon bitiş saati (coin başı tek pozisyon)
    vol = np.full_like(C, np.nan)
    for t in range(24, T):
        vol[:, t] = np.std(R[:, t - 23:t + 1], axis=1, ddof=1)
    for t in range(60 * 24 + 24, T):
        v = np.zeros(NC)
        for a in range(NC):
            if t < busy[a] or not np.isfinite(C[a, t]):
                continue
            hist = vol[a, t - 60 * 24:t - 24]
            hist = hist[np.isfinite(hist)]
            cur = vol[a, t - 1]                          # sıkışma: kırılım mumundan önceki 24 saat
            if len(hist) < 30 * 24 or not np.isfinite(cur) or (hist < cur).mean() >= P:
                continue
            hi, lo = np.nanmax(Hh[a, t - 24:t]), np.nanmin(Ll[a, t - 24:t])
            ratio = np.nansum(TB[a, t - 24:t]) / max(np.nansum(V[a, t - 24:t]), 1e-12)
            d = 1 if C[a, t] > hi else (-1 if C[a, t] < lo else 0)
            if d and flow and ((d == 1 and ratio <= 0.5) or (d == -1 and ratio >= 0.5)):
                d = 0
            if d:
                v[a] = d / NC
                busy[a] = t + 24
        if v.any():
            sig[t] = v
    W = np.zeros((NC, T))
    for t, v in sig.items():
        for a in np.flatnonzero(v):
            W[a, t:min(T, t + 24)] = v[a]
    return W


def idea5(hours, M, H, thr):
    C = M["C"]
    T = C.shape[1]
    W = np.zeros((NC, T))
    for t in range(T):
        ms = hours[t] * HR
        dt = datetime.fromtimestamp(ms / 1000, timezone.utc)
        if dt.weekday() == 6 and dt.hour == 21:          # Pazar 21:00–22:00 mumunun kapanışı = 22:00
            t_fri = t - (2 * 24 + 1)                    # Cuma 20:00 mumunun kapanışı = 21:00
            if t_fri < 0:
                continue
            mv = C[:, t] / C[:, t_fri] - 1
            s = np.where(np.isfinite(mv) & (np.abs(mv) > thr), -np.sign(mv), 0.0) / NC
            W[:, t:min(T, t + H)] = s[:, None]
    return W


# --------------------------------------------------------------------------- ana
def main():
    hours, M, R, F = hourly()
    T = len(hours)
    print("veri hazır", flush=True)
    S = {}
    for v in "abcd":
        W, prem = idea1(hours, M, v)
        S[("1 Coinbase primi", {"a": "z>0 long / nakit", "b": "z>0 long / short", "c": "|z|>1 long-short",
                                "d": "z>1 long / nakit"}[v])] = W
    print("fikir 1", flush=True)
    for H in (1, 4):
        for k in (1.5, 2.0):
            S[("2 BTC öncülüğü", f"H={H}s k={k}")] = idea2(M, H, k)
    print("fikir 2", flush=True)
    for v, n in (("a", "sağlıklı yükseliş long (7g)"), ("b", "sağlıklı yükseliş long (30g)"),
                 ("c", "kalabalık long'a short (7g)"), ("d", "ikisi birlikte (7g)")):
        S[("3 Kalabalık pozisyon", n)] = idea3(hours, M, F, v)
    print("fikir 3", flush=True)
    for P in (0.1, 0.2):
        for flow in (True, False):
            S[("4 Sıkışma + akış", f"P=%{P * 100:.0f} akış {'açık' if flow else 'kapalı'}")] = idea4(M, P, flow)
    print("fikir 4", flush=True)
    for H in (24, 48):
        for thr in (0.0, 0.02):
            S[("5 Hafta sonu boşluğu", f"{H}s tut, eşik {'yok' if thr == 0 else '%2'}")] = idea5(hours, M, H, thr)
    print("fikir 5", flush=True)

    def eval_(r_h):
        r, d = to_daily(r_h, hours)
        trm = d < gs.TEST_FROM // DAY
        return dict(tr=tp.stats(r[trm], d[trm]), te=tp.stats(r[~trm], d[~trm]), full=tp.stats(r, d))

    res = {}
    for key, W in S.items():
        r, turns = run(W, R, F)
        res[key] = dict(eval_(r), tpm=turns / (T / 24 / 30.4), expo=float(np.mean(np.abs(W).sum(0))))
    Wb = np.zeros((NC, T)); Wb[BTC] = 1
    rb_btc, _ = run(Wb, R, np.zeros_like(F))
    Wa = np.where(np.isfinite(M["C"]), 1 / NC, 0)
    rb_all = (R * Wa).sum(0)
    BB, BA = eval_(rb_btc), eval_(rb_all)
    bench = lambda f: BB if f.startswith("1") else BA

    def passes(f, x):
        s = x["te"]
        return (s["sharpe"] >= 0.5 and s["cagr"] > 0 and s["dd"] < bench(f)["te"]["dd"]
                and sum(v > 0 for v in s["years"].values()) >= 2)

    fams = sorted({k[0] for k in res})
    best = {f: max((k for k in res if k[0] == f), key=lambda k: res[k]["tr"]["sharpe"]) for f in fams}
    pc = lambda x: f"%{x * 100:+.1f}"
    YR = tp.YEARS
    L = [f"# Kendi fikirlerimiz — 5 hipotez — {datetime.now(timezone.utc):%Y-%m-%d}\n",
         "Kurallar, ızgara ve çıta: `btc_own_ideas_backtest.py` başındaki açıklama (sonuç görülmeden yazıldı). "
         "Vadeli 1 saatlik veri, kaldıraçsız, maliyet %0.06/değişim + gerçek funding. Eğitim 2020–2023, test 2024–2026.\n",
         "## Karar (her fikirde eğitimde en iyi ayar)\n",
         "| Fikir | Seçilen ayar | Test yıllık | Test Sharpe | Test düşüş | Karşılaştırma düşüşü | Pozitif test yılı | Sonuç |",
         "|---|---|---:|---:|---:|---:|---:|---|"]
    for f in fams:
        k = best[f]
        s = res[k]["te"]
        L.append(f"| {f} | {k[1]} | {pc(s['cagr'])} | {s['sharpe']:.2f} | %{s['dd'] * 100:.0f} | "
                 f"%{bench(f)['te']['dd'] * 100:.0f} | {sum(v > 0 for v in s['years'].values())}/{len(s['years'])} | "
                 + ("**GEÇTİ (aday)**" if passes(f, res[k]) else "geçmedi") + " |")
    L.append(f"\nTestte çıtayı geçen ayar (seçimden bağımsız, bilgi): {sum(passes(k[0], x) for k, x in res.items())} / {len(res)}")
    L += ["", "## Tüm ayarlar\n",
          "| Fikir | Ayar | Eğitim yıllık | Eğitim Sharpe | **Test yıllık** | **Test Sharpe** | Test düşüş | "
          + " | ".join(str(y) for y in YR) + " | Ort. pozisyon | Değişim/ay |",
          "|---|---|---:|---:|---:|---:|---:|" + "---:|" * len(YR) + "---:|---:|"]
    rows = [(k[0], k[1], x) for k, x in res.items()] + [("—", "BTC al-tut", dict(BB, tpm=0, expo=1)),
                                                      ("—", "10 coin eşit al-tut", dict(BA, tpm=0, expo=1))]
    for f, n, x in rows:
        yrs = x["full"]["years"]
        mark = " •" if (f, n) in best.values() else ""
        L.append(f"| {f} | {n}{mark} | {pc(x['tr']['cagr'])} | {x['tr']['sharpe']:.2f} | **{pc(x['te']['cagr'])}** | "
                 f"**{x['te']['sharpe']:.2f}** | %{x['te']['dd'] * 100:.0f} | "
                 + " | ".join(pc(yrs[y]) if y in yrs else "–" for y in YR) + f" | {x['expo']:.2f} | {x['tpm']:.1f} |")
    L += ["", "• fikrin eğitimde en iyi ayarı. Ort. pozisyon: ortalama brüt pozisyon (1 = tüm sermaye). "
          "Değişim/ay: aylık toplam |Δağırlık|.", "", "> Bilgi amaçlıdır, yatırım tavsiyesi değildir."]
    txt = "\n".join(L)
    REPORT.write_text(txt, encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    main()
