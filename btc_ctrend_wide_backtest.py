#!/usr/bin/env python3
"""
btc_ctrend_wide_backtest.py — CTREND (Fieberg vd., JFQA 2025) kesitsel trend faktörü, geniş vadeli evren.
28 teknik sinyalden veriyle öğrenilen haftalık kesitsel trend skoru. Kurallar, ızgara ve çıta SONUÇ GÖRÜLMEDEN yazıldı.

Evren (her Pazartesi 00:00 UTC):
  - O güne kadar ≥ 200 günlük geçmişi olan Binance USDⓈ-M USDT perp'leri (delist edilenler dahil; Pazar kapanışı olmalı).
  - Stablecoin hariç (USDC, BUSD, TUSD, USDP, FDUSD, DAI, USDE, PYUSD, ...). Kripto olmayan TradFi perp'ler
    (altın/gümüş/döviz/hisse) de hariç — şartnamede yok, gerekçe: görev kripto; raporda belirtilir.
  - Önceki 30 günün medyan günlük quote hacmine göre ilk N. Sadece o güne kadarki veri.
Sinyaller (günlük perp mumu, Pazar kapanışında; 28 adet):
  RSI14, StochK14, StochD3, StochRSI14, CCI20; SMA 3/5/10/20/50/100/200 ÷ kapanış; MACD 12/26 ÷ kapanış,
  MACD − 9 günlük sinyal (÷ kapanış); hacim SMA 3/5/10/20/50/100/200 ÷ günlük hacim; hacim MACD (÷ hacim EMA26)
  ve hacim MACD − sinyal; Chaikin MF20; Bollinger(20,2) alt/orta/üst ÷ kapanış ve bant genişliği.
  Her hafta her sinyal evren içinde kesitsel sıraya çevrilip [−0.5, 0.5]'e ölçeklenir (eksik → 0).
Model:
  - Her hafta her sinyal için tek değişkenli kesitsel regresyon (sabitli): sonraki 1 hafta getirisi ~ sinyal.
  - Tahmin anında bilinen son 52 haftanın eğim ortalaması (Fama-MacBeth).
  - (C)    28 tek değişkenli tahminin basit ortalaması.
  - (ENet) alpha (l1 oranı) 0.5 elastic net; son 52 haftanın havuzlanmış (sinyal sırası, hafta içinde ortalaması
    çıkarılmış getiri) verisiyle her hafta yeniden kurulur. Lambda yalnızca eğitimde (2020–2023 hedef haftaları)
    bir kez 5 katlı ardışık zaman bloklu çapraz doğrulamayla seçilir, sonra sabit. sklearn yok → numpy koordinat inişi.
    Not: makaledeki CS-C-ENet'in tek değişkenli tahminleri ENet'le birleştirmesi 52 + 52 hafta ısınma ister
    (ilk tahmin 2022); bu yüzden ENet doğrudan 28 sinyale uygulanır (CS-ENet). Bu bir yorum, raporda yazılı.
  - Tahminler hep o Pazartesi'ye kadar biten haftaların getirisiyle kurulur (ileriye bakma yok).
Portföy (haftalık, Pazartesi 00:00 UTC ≈ Pazar kapanışı):
  - LO: tahmini en yüksek beşli dilim (⌊n/5⌋ coin), eşit ağırlık, long, 1x.
  - LS: üst beşli dilim long (toplam 0.5), alt beşli dilim short (toplam 0.5), brüt 1x.
  - Hafta içi al-tut (ağırlıklar kayar); delist olan coin son kapanışında uzlaşır. Tüm tahminler eşitse nakit.
Izgara (8): N ∈ {50, 100} × {C, ENet} × {LO, LS}. Eğitimde (2021–2023 haftaları) Sharpe'ı en yüksek ayar bir kez
  seçilir. 130 USDT için uygulanabilir sürüm N=50 LO ayrıca raporlanır.
Maliyet: |Δağırlık| (kaymış ağırlığa göre) × (%0.05 taker + %0.01 kayma) + gerçek funding (long öder, short alır).
  Stres: %0.20 / değişim. Açık pozisyon dönem sonunda piyasa fiyatından değerlenir.
Bölme: eğitim 2021–2023 (2020 ısınma), test 2024-01 → veri sonu (2026-11 aylık arşivi). Yıl yıl sonuç.
Kıyaslar: EW (aynı evrende haftalık eşit ağırlık long; aynı maliyet + funding), BTC al-tut (perp fiyatı, funding yok),
  2 haftalık kesitsel momentum (son 14 günün getirisi, aynı dilim/maliyet kuralı).
Çıta (seçilen ayar, test dönemi):
  - Sharpe ≥ 0.5 ve yıllık getiri > 0; en büyük düşüş EW kıyasınınkinden küçük; 2024/2025/2026'nın en az ikisi pozitif.
  - LO ek: test Sharpe ≥ EW Sharpe + 0.2 ve haftalık (LO − EW) fark getirisinin t ≥ 2.
  - LS ek: haftalık net getiri t ≥ 2.
  - Stres maliyetle (%0.20) test yıllık getirisi negatifse "kırılgan".
Veri: data.binance.vision futures/um monthly 1d klines + fundingRate, tüm USDT perp'ler (delist dahil).
  Önbellek .cache_hist/um1d/<SYM>.npz. Doğrulama: 10 coinlik .cache_hist/*_15mv günlüğe çevrilip arşivle karşılaştırılır.
Kullanım: python btc_ctrend_wide_backtest.py   Çıktı: ekrana ve .cache_hist/ctrend_wide.log (rapor: docs/CTREND_WIDE_TESTI.md)
Bilgi amaçlıdır; yatırım tavsiyesi değildir.
"""
import csv
import io
import re
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import requests

import btc_patterns_backtest as pb
import btc_strategy_gen_slow as gs
import btc_trend_portfolio_backtest as tp

UM = gs.CACHE / "um1d"
S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
DV = "https://data.binance.vision/"
DAY = 86_400_000
LAST_MONTH = "2026-11"
COST = (0.05 + 0.01) / 100
STRESS = 0.20 / 100
WPY = 365 / 7
HIST_MIN = 200
FM_WIN = 52
ALPHA = 0.5
NS = (50, 100)
STABLE = {"USDC", "BUSD", "TUSD", "USDP", "FDUSD", "DAI", "USDE", "PYUSD", "USD1", "RLUSD", "USTC", "UST", "SUSD",
          "EUR", "GBP", "AEUR", "EURI", "XUSD", "BFUSD", "USDS", "FRAX", "LUSD", "GUSD", "PAX"}
TRADFI = {"XAU", "XAG", "XPT", "XPD", "PAXG", "XAUT", "TSLA", "NVDA", "AAPL", "MSTR", "COIN", "HOOD", "AMZN", "GOOGL",
          "META", "MSFT", "SPY", "QQQ", "CRCL", "INTC", "AMD", "PLTR", "AMDL", "ABBV", "ADBE", "AMGN", "ASML", "AVGO",
          "BABA", "BAC", "BRKB", "BX", "BYD", "BZ", "CCJ", "CEG", "CL", "COPPER", "COST", "CRM", "CSCO", "DIS", "EBAY",
          "EIDO", "EQT", "ETN", "EWJ", "EWT", "EWZ", "EWZS", "FRHC", "GDX", "GME", "GS", "GTLB", "HD", "HK0700", "HK1810",
          "HK1888", "HYUNDAI", "IBKR", "IBIT", "IBM", "IGV", "IWM", "JNJ", "JPM", "KO", "KUAISHOU", "LLY", "MCD",
          "MEITUAN", "MELI", "MP", "MRK", "NATGAS", "NAVER", "NFLX", "NIO", "NKE", "NVO", "OXY", "PATH", "PDD", "PFE",
          "POPMART", "PYPL", "SHOP", "SMH", "SNOW", "SNPS", "SOFI", "SONY", "STRC", "TBT", "TENCENT", "TMF", "TSM",
          "TTWO", "TXN", "UBER", "UNH", "URNM", "USDBRL", "V", "WMT", "XBI", "XLE", "XOM", "ZM",
          "ANTHROPIC", "OPENAI", "OURA", "BTCDOM", "DEFI"}     # hisse/ETF/emtia/döviz, halka arz öncesi ve endeks perp'leri
TEST0 = gs.TEST_FROM // DAY
TRAIN0 = int(datetime(2021, 1, 1, tzinfo=timezone.utc).timestamp()) // 86400
SIG_NAMES = (["RSI14", "StochK14", "StochD3", "StochRSI14", "CCI20"] + [f"SMA{n}/C" for n in (3, 5, 10, 20, 50, 100, 200)]
             + ["MACD%", "MACD-sig"] + [f"VSMA{n}/V" for n in (3, 5, 10, 20, 50, 100, 200)]
             + ["VMACD", "VMACD-sig", "ChaikinMF20", "BBlow/C", "BBmid/C", "BBup/C", "BBwidth"])


# ----------------------------------------------------------------------------- veri
_ses = requests.Session()


def _get(url, tries=5):
    for _ in range(tries):
        try:
            r = _ses.get(url, timeout=60)
            if r.status_code == 200:
                return r.content
            if r.status_code == 404:
                return None
        except requests.RequestException:
            pass
    raise RuntimeError(f"indirilemedi: {url}")


def s3_list(prefix):
    keys, dirs, marker = [], [], ""
    while True:
        x = _get(f"{S3}?delimiter=/&prefix={prefix}&marker={marker}").decode()
        keys += re.findall(r"<Key>([^<]+)</Key>", x)
        dirs += re.findall(r"<Prefix>([^<]+)</Prefix>", x)[1:] if "<CommonPrefixes>" in x else []
        if "<IsTruncated>true</IsTruncated>" not in x:
            return keys, dirs
        nm = re.search(r"<NextMarker>([^<]+)</NextMarker>", x)
        marker = nm.group(1) if nm else (keys[-1] if keys else dirs[-1])


def _csv_rows(blob):
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        txt = z.read(z.namelist()[0]).decode()
    return [r for r in csv.reader(io.StringIO(txt)) if r and r[0][:1].isdigit()]


def base_of(sym):
    b = sym[:-4]
    return re.sub(r"^1000+", "", b)


def wanted(sym):
    return sym.endswith("USDT") and "_" not in sym and base_of(sym) not in STABLE and base_of(sym) not in TRADFI


def fetch_symbol(sym):
    f = UM / f"{sym}.npz"
    if f.exists():
        return sym
    kk, _ = s3_list(f"data/futures/um/monthly/klines/{sym}/1d/")
    rows = {}
    for k in kk:
        m = re.search(r"-1d-(\d{4}-\d{2})\.zip$", k)
        if not m or m.group(1) > LAST_MONTH:
            continue
        b = _get(DV + k)
        for r in (_csv_rows(b) if b else []):
            t = int(r[0])
            t = t // 1000 if t > 10 ** 14 else t
            rows[t // DAY] = [float(r[i]) for i in (1, 2, 3, 4, 5, 7)]
    fk, _ = s3_list(f"data/futures/um/monthly/fundingRate/{sym}/")
    fr = []
    for k in fk:
        m = re.search(r"-fundingRate-(\d{4}-\d{2})\.zip$", k)
        if not m or m.group(1) > LAST_MONTH:
            continue
        b = _get(DV + k)
        fr += [(int(r[0]), float(r[-1])) for r in (_csv_rows(b) if b else [])]
    d = np.array(sorted(rows), dtype=np.int64)
    a = np.array([rows[x] for x in d]) if len(d) else np.zeros((0, 6))
    fa = np.array(sorted(fr)) if fr else np.zeros((0, 2))
    np.savez(f, d=d, o=a[:, 0], h=a[:, 1], l=a[:, 2], c=a[:, 3], v=a[:, 4], qv=a[:, 5],
             ft=fa[:, 0].astype(np.int64), fr=fa[:, 1])
    return sym


def download():
    UM.mkdir(parents=True, exist_ok=True)
    lst = UM / "_symbols.txt"
    if lst.exists():
        syms = lst.read_text(encoding="utf-8").split()
    else:
        _, dirs = s3_list("data/futures/um/monthly/klines/")
        syms = sorted({d.rstrip("/").split("/")[-1] for d in dirs})
        lst.write_text("\n".join(syms), encoding="utf-8")
    syms = [s for s in syms if wanted(s)]
    todo = [s for s in syms if not (UM / f"{s}.npz").exists()]
    if todo:
        print(f"{len(todo)} sembol indiriliyor...", flush=True)
        with ThreadPoolExecutor(16) as ex:
            for i, _ in enumerate(ex.map(fetch_symbol, todo)):
                if i % 50 == 0:
                    print(f"  {i}/{len(todo)}", flush=True)
    return syms


def panel(syms):
    data = {}
    for s in syms:
        z = dict(np.load(UM / f"{s}.npz"))
        if len(z["d"]) >= 30:
            data[s] = z
    syms = sorted(data)
    d0 = min(z["d"][0] for z in data.values())
    d1 = max(z["d"][-1] for z in data.values())
    days = np.arange(d0, d1 + 1)
    T, K = len(days), len(syms)
    P = {k: np.full((K, T), np.nan) for k in ("o", "h", "l", "c", "v", "qv")}
    F = np.zeros((K, T))
    for i, s in enumerate(syms):
        z = data[s]
        j = z["d"] - d0
        for k in P:
            P[k][i, j] = z[k]
        if len(z["ft"]):
            fj = z["ft"] // DAY - d0
            ok = (fj >= 0) & (fj < T)
            np.add.at(F[i], fj[ok], z["fr"][ok])
    return syms, days, P, F


def validate(syms, days, P):
    """10 coinlik 15m önbelleği günlüğe çevrilip arşivle karşılaştırılır."""
    out = []
    for s in pb.COINS:
        if s not in syms:
            out.append((s, None, None, 0))
            continue
        i = syms.index(s)
        d, o, c, _ = tp.daily(s)
        j = d - days[0]
        ok = (j >= 0) & (j < len(days))
        a = P["c"][i, j[ok]]
        m = np.isfinite(a)
        rel = np.abs(c[ok][m] / a[m] - 1)
        out.append((s, float(np.median(rel)), float(rel.max()), int(m.sum())))
    return out


# ----------------------------------------------------------------------------- sinyaller
def _ema(df, n):
    return df.ewm(span=n, adjust=False, min_periods=n).mean()


def signals(P):
    """28 sinyal; her biri (coin × gün) dizisi, gün t kapanışında bilinen."""
    C, H, L, V = (pd.DataFrame(P[k].T) for k in ("c", "h", "l", "qv"))
    out = []
    d = C.diff()
    up = d.clip(lower=0).ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    rsi = 100 - 100 / (1 + up / dn.replace(0, np.nan))
    rsi = rsi.where(dn > 0, 100.0).where(up.notna())
    hh, ll = H.rolling(14).max(), L.rolling(14).min()
    k = 100 * (C - ll) / (hh - ll).replace(0, np.nan)
    rmin, rmax = rsi.rolling(14).min(), rsi.rolling(14).max()
    tpx = (H + L + C) / 3
    sma_tp = tpx.rolling(20).mean()
    mad = tpx.rolling(20).apply(lambda x: np.mean(np.abs(x - x.mean())), raw=True)
    out += [rsi, k, k.rolling(3).mean(), (rsi - rmin) / (rmax - rmin).replace(0, np.nan),
            (tpx - sma_tp) / (0.015 * mad.replace(0, np.nan))]
    out += [C.rolling(n).mean() / C for n in (3, 5, 10, 20, 50, 100, 200)]
    macd = (_ema(C, 12) - _ema(C, 26))
    out += [macd / C, (macd - _ema(macd, 9)) / C]
    Vz = V.replace(0, np.nan)
    out += [V.rolling(n).mean() / Vz for n in (3, 5, 10, 20, 50, 100, 200)]
    e26 = _ema(V, 26)
    vm = (_ema(V, 12) - e26) / e26.replace(0, np.nan)
    out += [vm, vm - _ema(vm, 9)]
    mfm = ((C - L) - (H - C)) / (H - L).replace(0, np.nan)
    out += [(mfm.fillna(0) * V).rolling(20).sum() / V.rolling(20).sum().replace(0, np.nan)]
    mid, sd = C.rolling(20).mean(), C.rolling(20).std(ddof=0)
    out += [(mid - 2 * sd) / C, mid / C, (mid + 2 * sd) / C, 4 * sd / mid]
    assert len(out) == 28
    return np.stack([x.to_numpy().T for x in out], axis=-1)   # coin × gün × 28


def xrank(X):
    """Sütun sütun kesitsel sıra → [−0.5, 0.5]; eksik 0."""
    out = np.zeros_like(X)
    n = X.shape[0]
    for j in range(X.shape[1]):
        r = pd.Series(X[:, j]).rank(method="average").to_numpy()
        m = np.isfinite(r)
        if m.sum() > 1:
            out[m, j] = (r[m] - 1) / (m.sum() - 1) - 0.5
    return out


# ----------------------------------------------------------------------------- elastic net (numpy)
def enet(G, c, lam, alpha=ALPHA, b=None, iters=300):
    """(1/2n)||y − Xb||² + λ(α|b|₁ + (1−α)/2 |b|²), G = X'X/n, c = X'y/n. Koordinat inişi."""
    p = len(c)
    b = np.zeros(p) if b is None else b.copy()
    for _ in range(iters):
        mx = 0.0
        for j in range(p):
            rho = c[j] - G[j] @ b + G[j, j] * b[j]
            nb = np.sign(rho) * max(abs(rho) - lam * alpha, 0.0) / (G[j, j] + lam * (1 - alpha))
            mx = max(mx, abs(nb - b[j]))
            b[j] = nb
        if mx < 1e-10:
            break
    return b


def gram(Xs, ys):
    X, y = np.vstack(Xs), np.concatenate(ys)
    return X.T @ X / len(y), X.T @ y / len(y), X, y


# ----------------------------------------------------------------------------- hafta paneli
def weekly(syms, days, P, F):
    mondays = np.flatnonzero((days + 3) % 7 == 0)              # 1970-01-01 Perşembe → gün+3 ≡ 0 mod 7 Pazartesi
    C = P["c"]
    R = np.full_like(C, np.nan)
    R[:, 1:] = C[:, 1:] / C[:, :-1] - 1
    R = np.nan_to_num(R)
    nobs = np.cumsum(np.isfinite(C), axis=1)
    first = np.argmax(np.isfinite(C), axis=1)
    qv_med = pd.DataFrame(P["qv"].T).rolling(30, min_periods=20).median().to_numpy().T
    S = signals(P)
    mom = np.full_like(C, np.nan)
    mom[:, 14:] = C[:, 14:] / C[:, :-14] - 1
    W = []
    for a, b in zip(mondays[:-1], mondays[1:]):
        t = a - 1                                               # Pazar kapanışı (karar günü)
        if t < 0:
            continue
        elig = np.isfinite(C[:, t]) & (t - first + 1 >= HIST_MIN) & np.isfinite(qv_med[:, t])
        idx = np.flatnonzero(elig)
        if len(idx) < 10:
            continue
        idx = idx[np.argsort(-qv_med[idx, t], kind="stable")]
        rw = np.prod(1 + R[:, a:b], axis=1) - 1                 # Pazartesi 00:00 → sonraki Pazartesi 00:00
        W.append(dict(mon=days[a], idx=idx, X=S[idx, t, :], mom=mom[idx, t], r=rw[idx],
                      f=F[idx, a:b].sum(1), rall=rw, fall=F[:, a:b].sum(1)))
    return W


def forecasts(W, N, lam):
    """Her hafta için C ve ENet tahmini (o haftaya kadar biten haftalar kullanılır)."""
    slopes, pool = [], []
    for w in W:
        idx = w["idx"][:N]
        n = len(idx)
        Xr = xrank(w["X"][:n])
        w[f"Xr{N}"] = Xr
        y = w["r"][:n]
        predC = predE = None
        if len(slopes) >= FM_WIN:
            bbar = np.mean(slopes[-FM_WIN:], axis=0)
            predC = (Xr * bbar).mean(1)
            if lam is not None:
                G, c, _, _ = gram([p[0] for p in pool[-FM_WIN:]], [p[1] for p in pool[-FM_WIN:]])
                be = enet(G, c, lam)
                predE = Xr @ be
                w[f"nnz{N}"] = int((be != 0).sum())
        w[f"C{N}"], w[f"E{N}"] = predC, predE
        xc = Xr - Xr.mean(0)
        yc = y - y.mean()
        slopes.append((xc * yc[:, None]).sum(0) / np.maximum((xc ** 2).sum(0), 1e-12))
        pool.append((Xr, yc))
    return W


def choose_lambda(W, N):
    """Eğitim hedef haftaları (getirisi 2024 öncesi biten) üzerinde 5 katlı bloklu CV, havuzlanmış veri."""
    tr = [w for w in W if w["mon"] + 7 <= TEST0]
    Xs, ys = [], []
    for w in tr:
        n = min(N, len(w["idx"]))
        Xs.append(xrank(w["X"][:n]))
        ys.append(w["r"][:n] - w["r"][:n].mean())
    G, c, _, _ = gram(Xs, ys)
    lmax = np.abs(c).max() / ALPHA
    grid = lmax * np.array([1, 0.5, 0.3, 0.2, 0.1, 0.05, 0.03, 0.02, 0.01, 0.005, 0.002, 0.001, 1e-4])
    folds = np.array_split(np.arange(len(tr)), 5)
    mse = np.zeros(len(grid))
    for fo in folds:
        tri = [i for i in range(len(tr)) if i not in set(fo)]
        Gt, ct, _, _ = gram([Xs[i] for i in tri], [ys[i] for i in tri])
        Xv, yv = np.vstack([Xs[i] for i in fo]), np.concatenate([ys[i] for i in fo])
        for g, lam in enumerate(grid):
            mse[g] += np.mean((yv - Xv @ enet(Gt, ct, lam)) ** 2) / 5
    g = int(np.argmin(mse))
    return grid[g], grid[g] / lmax, mse


# ----------------------------------------------------------------------------- portföy
def backtest(W, key, side, cost):
    """key: tahmin alanı adı ('C50', 'E100', 'mom50', 'EW50', ...). Haftalık net getiri dizisi."""
    rets, mons, turns = [], [], []
    prev = {}                                                   # sembol idx → hafta sonu kaymış ağırlık
    for w in W:
        N = int(re.sub(r"\D", "", key))
        idx = w["idx"][:N]
        n = len(idx)
        if key.startswith("EW"):
            p = np.ones(n)
        elif key.startswith("mom"):
            p = np.nan_to_num(w["mom"][:n])
        else:
            p = w.get(key)
        if p is None:
            continue
        wt = {}
        if key.startswith("EW"):
            wt = {i: 1 / n for i in idx}
        elif np.std(p) > 0:
            q = n // 5
            o = np.argsort(-p, kind="stable")
            for i in o[:q]:
                wt[idx[i]] = (1.0 if side == "LO" else 0.5) / q
            if side == "LS":
                for i in o[-q:]:
                    wt[idx[i]] = -0.5 / q
        keys = set(wt) | set(prev)
        turn = sum(abs(wt.get(i, 0) - prev.get(i, 0)) for i in keys)
        gross = sum(v * w["rall"][i] for i, v in wt.items())
        fund = sum(v * w["fall"][i] for i, v in wt.items())
        rets.append(gross - fund - turn * cost)
        mons.append(w["mon"])
        turns.append(turn)
        g1 = 1 + gross
        prev = {i: v * (1 + w["rall"][i]) / g1 for i, v in wt.items()} if g1 > 0 else {}
    return np.array(rets), np.array(mons), np.array(turns)


def wstats(r, mons):
    if len(r) < 4:
        return dict(cagr=0, sharpe=0, dd=0, years={}, t=0, n=len(r))
    eq = np.cumprod(1 + r)
    cagr = eq[-1] ** (WPY / len(r)) - 1 if eq[-1] > 0 else -1.0
    peak = np.maximum.accumulate(np.r_[1, eq])
    yrs = {}
    yy = np.array([datetime.fromtimestamp(int(m) * 86400, timezone.utc).year for m in mons])
    for y in tp.YEARS:
        m = yy == y
        if m.sum() >= 4:
            yrs[y] = float(np.prod(1 + r[m]) - 1)
    sd = r.std(ddof=1)
    return dict(cagr=float(cagr), sharpe=float(r.mean() / sd * np.sqrt(WPY)) if sd > 0 else 0.0,
                dd=float(np.max(1 - np.r_[1, eq] / peak)), years=yrs, t=float(r.mean() / sd * np.sqrt(len(r))) if sd > 0 else 0.0,
                n=len(r))


def split(r, mons):
    tr = (mons >= TRAIN0) & (mons < TEST0)
    te = mons >= TEST0
    return wstats(r[tr], mons[tr]), wstats(r[te], mons[te]), tr, te


def btc_weekly(syms, W):
    i = syms.index("BTCUSDT")
    return np.array([w["rall"][i] for w in W]), np.array([w["mon"] for w in W])


# ----------------------------------------------------------------------------- ana
def main():
    sys.stdout.reconfigure(encoding="utf-8")
    syms = download()
    syms, days, P, F = panel(syms)
    print(f"panel: {len(syms)} sembol, {len(days)} gün", flush=True)
    val = validate(syms, days, P)
    W = weekly(syms, days, P, F)
    print(f"{len(W)} hafta", flush=True)
    lam = {}
    for N in NS:
        lam[N] = choose_lambda(W, N)
        forecasts(W, N, lam[N][0])
    res = {}
    for N in NS:
        for m in ("C", "E"):
            for side in ("LO", "LS"):
                r, mons, turns = backtest(W, f"{m}{N}", side, COST)
                rs, _, _ = backtest(W, f"{m}{N}", side, STRESS)
                tr, te, trm, tem = split(r, mons)
                _, tes, _, _ = split(rs, mons)
                res[(N, m, side)] = dict(r=r, mons=mons, tr=tr, te=te, tes=tes, turn=turns[tem].mean() if tem.any() else 0,
                                         full=wstats(r[(mons >= TRAIN0)], mons[(mons >= TRAIN0)]))
    bench = {}
    for N in NS:
        r, mons, turns = backtest(W, f"EW{N}", "LO", COST)
        tr, te, trm, tem = split(r, mons)
        bench[f"EW N={N}"] = dict(r=r, mons=mons, tr=tr, te=te, turn=turns[tem].mean(),
                                  full=wstats(r[mons >= TRAIN0], mons[mons >= TRAIN0]))
        for side in ("LO", "LS"):
            r, mons, turns = backtest(W, f"mom{N}", side, COST)
            tr, te, trm, tem = split(r, mons)
            bench[f"Mom2h N={N} {side}"] = dict(r=r, mons=mons, tr=tr, te=te, turn=turns[tem].mean(),
                                               full=wstats(r[mons >= TRAIN0], mons[mons >= TRAIN0]))
    rb, mb = btc_weekly(syms, W)
    tr, te, _, _ = split(rb, mb)
    bench["BTC al-tut"] = dict(r=rb, mons=mb, tr=tr, te=te, turn=0, full=wstats(rb[mb >= TRAIN0], mb[mb >= TRAIN0]))

    def verdict(k):
        x = res[k]
        s = x["te"]
        ew = bench[f"EW N={k[0]}"]
        conds = [("Sharpe ≥ 0.5", s["sharpe"] >= 0.5), ("yıllık > 0", s["cagr"] > 0),
                 (f"düşüş < EW (%{ew['te']['dd'] * 100:.0f})", s["dd"] < ew["te"]["dd"]),
                 ("≥2 test yılı pozitif", sum(s["years"].get(y, -1) > 0 for y in (2024, 2025, 2026)) >= 2)]
        if k[2] == "LO":
            em = dict(zip(ew["mons"], ew["r"]))
            te = x["mons"] >= TEST0
            d = np.array([a - em[m] for a, m in zip(x["r"][te], x["mons"][te]) if m in em])
            td = d.mean() / d.std(ddof=1) * np.sqrt(len(d)) if len(d) > 2 and d.std() > 0 else 0.0
            conds += [(f"Sharpe ≥ EW+0.2 ({ew['te']['sharpe'] + 0.2:.2f})", s["sharpe"] >= ew["te"]["sharpe"] + 0.2),
                      (f"LO−EW t ≥ 2 (t={td:.2f})", td >= 2)]
        else:
            conds += [(f"haftalık net t ≥ 2 (t={s['t']:.2f})", s["t"] >= 2)]
        ok = all(c for _, c in conds)
        fragile = x["tes"]["cagr"] < 0
        return ok, conds, fragile

    best = max(res, key=lambda k: res[k]["tr"]["sharpe"])
    pc = lambda v: f"%{v * 100:+.1f}"
    nm = lambda k: f"N={k[0]} {'C' if k[1] == 'C' else 'ENet'} {k[2]}"
    YR = [y for y in tp.YEARS if y >= 2021]
    usz = {N: (int(np.median([min(N, len(w['idx'])) for w in W if w['mon'] >= TRAIN0])),
               min(min(N, len(w['idx'])) for w in W if w['mon'] >= TRAIN0)) for N in NS}
    first_pred = min(w["mon"] for w in W if w.get("C50") is not None)
    ok, conds, fragile = verdict(best)
    L_ = [f"# CTREND geniş evren testi — makine çıktısı — {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC\n",
          f"- Panel: {len(syms)} USDT perp (delist dahil), {datetime.fromtimestamp(int(days[0]) * 86400, timezone.utc):%Y-%m-%d} → "
          f"{datetime.fromtimestamp(int(days[-1]) * 86400, timezone.utc):%Y-%m-%d}; {len(W)} hafta; ilk tahmin "
          f"{datetime.fromtimestamp(int(first_pred) * 86400, timezone.utc):%Y-%m-%d}.",
          f"- Evren büyüklüğü (2021+ medyan / en az): N=50 → {usz[50]}, N=100 → {usz[100]}.",
          f"- ENet lambda (eğitim CV, λmax oranı): N=50 → {lam[50][1]:g}, N=100 → {lam[100][1]:g}. "
          "ENet'in pozisyon aldığı (tahminleri eşit olmayan) hafta / sıfır olmayan katsayı medyanı: "
          + ", ".join(f"N={N} {sum(1 for w in W if w.get(f'E{N}') is not None and np.std(w[f'E{N}']) > 0)}/"
                      f"{sum(1 for w in W if w.get(f'E{N}') is not None)} hafta, "
                      f"{np.median([w[f'nnz{N}'] for w in W if f'nnz{N}' in w]):.0f} katsayı" for N in NS) + ".",
          "- CV ortalama hata (λmax×[1 … 1e-4]): " + "; ".join(f"N={N}: " + " ".join(f"{v:.5f}" for v in lam[N][2]) for N in NS),
          "- Doğrulama (15m önbellek → günlük kapanış vs arşiv; medyan / en büyük göreli fark, gün): "
          + "; ".join(f"{s} {a:.1e}/{b:.1e} ({n})" if a is not None else f"{s} yok" for s, a, b, n in val),
          "", "## Izgara", "",
          "| Ayar | Eğitim yıllık | Eğitim Sharpe | **Test yıllık** | **Test Sharpe** | Test düşüş | Test t | Stres %0.20 test yıllık | "
          + " | ".join(str(y) for y in YR) + " | Değişim/hafta |",
          "|---|---:|---:|---:|---:|---:|---:|---:|" + "---:|" * len(YR) + "---:|"]
    for k, x in res.items():
        yrs = x["full"]["years"]
        L_.append(f"| {nm(k)}{' ⭐' if k == best else ''} | {pc(x['tr']['cagr'])} | {x['tr']['sharpe']:.2f} | "
                  f"**{pc(x['te']['cagr'])}** | **{x['te']['sharpe']:.2f}** | %{x['te']['dd'] * 100:.0f} | {x['te']['t']:.2f} | "
                  f"{pc(x['tes']['cagr'])} | " + " | ".join(pc(yrs[y]) if y in yrs else "–" for y in YR)
                  + f" | {x['turn']:.2f} |")
    for n_, x in bench.items():
        yrs = x["full"]["years"]
        L_.append(f"| {n_} | {pc(x['tr']['cagr'])} | {x['tr']['sharpe']:.2f} | **{pc(x['te']['cagr'])}** | "
                  f"**{x['te']['sharpe']:.2f}** | %{x['te']['dd'] * 100:.0f} | {x['te']['t']:.2f} | – | "
                  + " | ".join(pc(yrs[y]) if y in yrs else "–" for y in YR) + f" | {x['turn']:.2f} |")
    L_ += ["", "## Karar", "", f"- Seçilen (eğitim Sharpe en yüksek): **{nm(best)}** → "
           + ("**ÇITAYI GEÇTİ**" if ok else "**çıtayı geçmedi**") + (" (kırılgan: stres maliyetle negatif)" if fragile else "")]
    L_ += [f"  - {n_}: {'✓' if c else '✗'}" for n_, c in conds]
    for k in res:
        mo = bench[f"Mom2h N={k[0]} {k[2]}"]
        a = dict(zip(mo["mons"], mo["r"]))
        te = res[k]["mons"] >= TEST0
        pr = [(x, a[m]) for x, m in zip(res[k]["r"][te], res[k]["mons"][te]) if m in a]
        if len(pr) > 3:
            x, y = np.array(pr).T
            d = x - y
            L_.append(f"- {nm(k)} vs 2h momentum (test, haftalık): korelasyon {np.corrcoef(x, y)[0, 1]:.2f}, "
                      f"fark ort. {pc(d.mean())}/hafta, t {d.mean() / d.std(ddof=1) * np.sqrt(len(d)):.2f}")
    for k in res:
        o2, c2, f2 = verdict(k)
        L_.append(f"- {nm(k)}: " + ("geçti" if o2 else "geçmedi") + (" (kırılgan)" if f2 else "")
                  + " — " + ", ".join(f"{n_} {'✓' if c else '✗'}" for n_, c in c2))
    L_ += ["", "> Bilgi amaçlıdır, yatırım tavsiyesi değildir."]
    txt = "\n".join(L_)
    (gs.CACHE / "ctrend_wide.log").write_text(txt, encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    main()
