#!/usr/bin/env python3
"""
btc_hf_lib.py — yüksek frekanslı (>=10 işlem/gün) BTCUSDT hipotez backtestleri için ortak altyapı.

  - Veri: Binance USDⓈ-M futures 1m mumları (fapi, taker alış hacmi dahil) + fonlama geçmişi.
    İlk çalıştırmada indirilir, .cache_hf/ altında .npz olarak saklanır (git'e girmez).
    fapi ABD'den erişilemez; bu dosya kullanıcının bilgisayarında (Türkiye) çalışır.
  - Dönemler: 4 ayrı yıl (Y1..Y4). Y1 = parametre seçimi (örneklem içi), Y2-Y4 = örneklem dışı.
  - Maliyet modeli (docs/ARASTIRMA_RAPORU_2026-12.md):
        taker bacak: %0.05 komisyon + 1 bp kayma (stop bacağı 3 bp)
        maker bacak: %0.02 komisyon + 1 bp ters seçilim cezası
        limit emir dolumu: fiyat seviyeyi en az 1 tick GEÇMELİ (değmesi yetmez)
        fonlama: pozisyon açıkken geçen her 00/08/16 UTC fonlama anında gerçek oran
  - Aynı mumda stop + hedef = önce stop (strateji kodu uygular). Dönem sonunda açık pozisyon
    son kapanıştan kapatılır.
  - 130 USDT simülasyonu: min emir 100 USDT, izole teminat = bakiye, likidasyon MAE ile kontrol.

Kullanım (veriyi önceden indirmek için): python btc_hf_lib.py
"""
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import requests

FAPI = "https://fapi.binance.com"
CACHE = Path(__file__).resolve().parent / ".cache_hf"
SYM = "BTCUSDT"
MIN = 60_000
TICK = 0.1

# Maliyetler (oran olarak, tek bacak)
TAKER = 0.0005
MAKER = 0.0002
SLIP = 0.0001        # piyasa emri kayması (1 tick + spread payı ~0.2 bp; temkinli 1 bp)
SLIP_STOP = 0.0003   # stop-market bacağı
ADV_SEL = 0.0001     # maker dolumunda ters seçilim cezası
LEG = {"T": TAKER + SLIP, "S": TAKER + SLIP_STOP, "M": MAKER + ADV_SEL}

BAL = 130.0
MIN_NOTIONAL = 100.0
MMR = 0.004

END = datetime(2026, 12, 4, tzinfo=timezone.utc)
YEARS = []
for k in range(4, 0, -1):
    a = END.replace(year=END.year - k)
    b = END.replace(year=END.year - k + 1)
    YEARS.append((f"Y{5 - k} {a:%Y-%m}..{b:%Y-%m}", int(a.timestamp() * 1000), int(b.timestamp() * 1000)))
IS_YEAR = 0  # Y1 örneklem içi


# --------------------------------------------------------------------------- #
# Veri
# --------------------------------------------------------------------------- #
def _get(path, params):
    for attempt in range(6):
        try:
            r = requests.get(FAPI + path, params=params, timeout=30)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (418, 429):
                time.sleep(30 * (attempt + 1))
                continue
            raise RuntimeError(f"{r.status_code} {r.text[:200]}")
        except requests.RequestException:
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"fapi erişilemedi: {path}")


def load_1m():
    """4 yıllık 1m futures mumları: dict(t,o,h,l,c,v,tb,n) numpy dizileri."""
    CACHE.mkdir(exist_ok=True)
    f = CACHE / f"{SYM}_1m_{YEARS[0][1]}_{YEARS[-1][2]}.npz"
    if f.exists():
        return dict(np.load(f))
    start, stop = YEARS[0][1] - 1440 * MIN, YEARS[-1][2]   # 1 gün ısınma
    rows = []
    while start < stop:
        part = _get("/fapi/v1/klines", {"symbol": SYM, "interval": "1m", "limit": 1500,
                                         "startTime": start, "endTime": stop - 1})
        if not part:
            break
        rows += [(k[0], float(k[1]), float(k[2]), float(k[3]), float(k[4]), float(k[5]),
                  float(k[9]), k[8]) for k in part]
        start = part[-1][0] + MIN
        if len(rows) % 150_000 < 1500:
            print(f"  {len(rows)} mum ({datetime.fromtimestamp(start / 1000, timezone.utc):%Y-%m-%d})")
        time.sleep(0.3)
    a = np.array(rows, dtype=np.float64)
    d = dict(t=a[:, 0].astype(np.int64), o=a[:, 1], h=a[:, 2], l=a[:, 3], c=a[:, 4], v=a[:, 5],
             tb=a[:, 6], n=a[:, 7])
    np.savez(f, **d)
    return d


def load_funding():
    CACHE.mkdir(exist_ok=True)
    f = CACHE / f"{SYM}_funding_{YEARS[0][1]}_{YEARS[-1][2]}.npz"
    if f.exists():
        return dict(np.load(f))
    start, stop, rows = YEARS[0][1] - 86400_000, YEARS[-1][2], []
    while start < stop:
        part = _get("/fapi/v1/fundingRate", {"symbol": SYM, "startTime": start, "endTime": stop, "limit": 1000})
        if not part:
            break
        rows += [(int(x["fundingTime"]), float(x["fundingRate"])) for x in part]
        if len(part) < 1000:
            break
        start = part[-1]["fundingTime"] + 1
        time.sleep(0.3)
    a = np.array(rows)
    d = dict(t=a[:, 0].astype(np.int64), r=a[:, 1])
    np.savez(f, **d)
    return d


def resample(D, m):
    """1m -> m dakikalık mumlar (UTC hizalı). Eksik dakikası olan mumlar atılır."""
    t = D["t"]
    g = t // (m * MIN)
    idx = np.flatnonzero(np.r_[True, g[1:] != g[:-1]])
    full = (np.r_[idx[1:], len(t)] - idx) == m
    out = dict(t=(g[idx] * m * MIN), o=D["o"][idx], c=D["c"][np.r_[idx[1:], len(t)] - 1],
               h=np.maximum.reduceat(D["h"], idx), l=np.minimum.reduceat(D["l"], idx),
               v=np.add.reduceat(D["v"], idx), tb=np.add.reduceat(D["tb"], idx))
    return {k: v[full] for k, v in out.items()}


def year_slices(t):
    """Her yıl için [a, b) indeks aralığı."""
    return [(int(np.searchsorted(t, y0)), int(np.searchsorted(t, y1))) for _, y0, y1 in YEARS]


# --------------------------------------------------------------------------- #
# Değerlendirme
# --------------------------------------------------------------------------- #
def trade(t_in, t_out, d, p_in, p_out, k_in, k_out, mae):
    """Strateji kodunun ürettiği işlem kaydı. k_*: 'T' taker, 'M' maker, 'S' stop-market.
    mae: işlem süresince en kötü ters hareket (oran, pozitif sayı)."""
    return (t_in, t_out, d, p_in, p_out, k_in, k_out, mae)


class Funding:
    def __init__(self, F):
        self.t, self.cum = F["t"], np.r_[0.0, np.cumsum(F["r"])]

    def between(self, t0, t1):
        """t0 < fonlama zamanı <= t1 arasındaki oranların toplamı."""
        a = np.searchsorted(self.t, t0, side="right")
        b = np.searchsorted(self.t, t1, side="right")
        return self.cum[b] - self.cum[a]


def net_returns(trades, fund):
    """Her işlemin net getirisi (notional'e oran): brüt - iki bacak maliyeti - fonlama."""
    out = []
    for t0, t1, d, p0, p1, k0, k1, mae in trades:
        gross = d * (p1 - p0) / p0
        out.append(gross - LEG[k0] - LEG[k1] - d * fund.between(t0, t1))
    return np.array(out)


def stats(trades, fund, t0, t1):
    r = net_returns(trades, fund)
    days = (t1 - t0) / 86400_000
    n = len(r)
    if n == 0:
        return dict(n=0, per_day=0, win=0, pf=0, avg_bp=0, sum_pct=0, cost_bp=0)
    cost = np.array([LEG[x[5]] + LEG[x[6]] for x in trades])
    pos, neg = r[r > 0].sum(), -r[r < 0].sum()
    return dict(n=n, per_day=n / days, win=(r > 0).mean() * 100, pf=pos / neg if neg else float("inf"),
                avg_bp=r.mean() * 1e4, sum_pct=r.sum() * 100, cost_bp=cost.mean() * 1e4)


def sim130(trades, fund, lev=1.0):
    """130 USDT, her işlemde notional = max(100, bakiye*lev); teminat = bakiye (izole).
    Likidasyon: MAE >= bakiye/notional - MMR. Dönüş: (son bakiye, en düşük bakiye, battı mı)."""
    eq, low = BAL, BAL
    r = net_returns(trades, fund)
    for (t0, t1, d, p0, p1, k0, k1, mae), ri in zip(trades, r):
        notional = max(MIN_NOTIONAL, eq * lev)
        if eq * 20 < MIN_NOTIONAL or eq <= 0:          # 20x ile bile min emir açılamıyor
            return eq, low, True
        if mae >= eq / notional - MMR:
            eq = 0.0
            return eq, 0.0, True
        eq += ri * notional
        low = min(low, eq)
    return eq, low, eq * 20 < MIN_NOTIONAL


def report_rows(name, per_year_trades, fund):
    """Her yıl için istatistik + 130 USDT simülasyonu; markdown satırı ve özet dict döner."""
    cells, ok_years, all_r, sims = [], 0, [], []
    for (label, y0, y1), tr in zip(YEARS, per_year_trades):
        s = stats(tr, fund, y0, y1)
        e, low, bust = sim130(tr, fund)
        sims.append((e, bust))
        all_r.append(net_returns(tr, fund))
        ok_years += s["sum_pct"] > 0
        cells.append(s)
    r = np.concatenate(all_r) if all_r else np.array([])
    pos, neg = r[r > 0].sum(), -r[r < 0].sum()
    oos = np.concatenate(all_r[1:]) if len(all_r) > 1 else np.array([])
    return dict(name=name, years=cells, sims=sims, pf=pos / neg if neg else 0,
                per_day=np.mean([c["per_day"] for c in cells]), avg_bp=r.mean() * 1e4 if len(r) else 0,
                oos_sum=oos.sum() * 100 if len(oos) else 0, ok_years=ok_years,
                cost_bp=np.mean([c["cost_bp"] for c in cells if c["n"]]) if any(c["n"] for c in cells) else 0)


def md_table(rows):
    head = ["Varyant", "İşlem/gün", "İsabet %", "PF", "Ort. net bp", "Maliyet bp"] + \
           [y[0].split(" ")[0] + " net %" for y in YEARS] + ["OOS (Y2-Y4) %", "130$ sim (Y1/Y2/Y3/Y4)"]
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for R in rows:
        win = np.mean([c["win"] for c in R["years"] if c["n"]]) if any(c["n"] for c in R["years"]) else 0
        sims = " / ".join(("💀" if b else "") + f"{e:.0f}" for e, b in R["sims"])
        out.append("| " + " | ".join([R["name"], f"{R['per_day']:.1f}", f"{win:.0f}", f"{R['pf']:.2f}",
                                      f"{R['avg_bp']:.1f}", f"{R['cost_bp']:.1f}"] +
                                     [f"{c['sum_pct']:.1f}" for c in R["years"]] +
                                     [f"{R['oos_sum']:.1f}", sims]) + " |")
    return "\n".join(out)


def passes(R):
    """Başarı çıtası (risk ajanı onayı hariç)."""
    return (R["per_day"] >= 10 and R["ok_years"] == len(YEARS) and R["oos_sum"] > 0 and R["pf"] >= 1.2
            and R["avg_bp"] >= 0.5 * R["cost_bp"] and not any(b for _, b in R["sims"]))


if __name__ == "__main__":
    for y in YEARS:
        print(y[0])
    D = load_1m()
    F = load_funding()
    print(len(D["t"]), "mum;", len(F["t"]), "fonlama kaydı")
    for label, a, b in YEARS:
        i0, i1 = np.searchsorted(D["t"], a), np.searchsorted(D["t"], b)
        print(f"{label}: {i1 - i0} mum, BTC {D['o'][i0]:.0f} -> {D['c'][i1 - 1]:.0f}")
