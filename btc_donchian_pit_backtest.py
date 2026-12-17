#!/usr/bin/env python3
"""
btc_donchian_pit_backtest.py — Donchian 20/10 LO eşit ağırlık, NOKTA-ZAMANLI (survivorship'siz) evrenle.

Neden: btc_pro_portfolio_backtest.py bugünün top 10 listesini (BTC ETH BNB SOL XRP DOGE ADA TRX AVAX LINK) 2020'ye
geriye uyguluyor. Bu listedeki coinler "hayatta kalanlar" (sonradan büyüyenler); LUNA, FTT gibi çökenler yok.
Literatür taraması (reports/Kripto getiri öngörülebilirliği literatürü.md) bunun getiriyi yukarı taşıdığını gösteriyor.

Kurallar (sonuç görülmeden sabit, yeni parametre seçimi YOK):
  Veri: Binance spot, data.binance.vision aylık 1d arşivi, tüm USDT çiftleri (delist edilenler dahil), 2019-11 → son
    tam ay. Arşivde 5 günden uzun boşluk = yeni seri (yeniden listeleme/sembol tekrar kullanımı; Donchian sıfırlanır).
  Evren: her ayın 1'inde, önceki 30 günün USDT işlem hacmine (quote volume) göre ilk 10 coin. Piyasa değeri tarihi
    ücretsiz/tam olmadığı için hacim vekil. Hariç: stabil/fiat (USDC BUSD TUSD USDP PAX DAI FDUSD UST USTC ... EUR GBP
    TRY ...), kaldıraçlı tokenler (*UP/*DOWN/*BULL/*BEAR), sarılı/türev (WBTC WBETH BETH), PAXG. En az 30 gün geçmiş.
  Sinyal: btc_pro_portfolio_backtest.donchian ile aynı kural (kapanış > önceki 20 günün en yüksek kapanışı → long,
    < önceki 10 günün en düşüğü → çık), her coinin kendi serisinde. Pozisyon = sinyal × evren üyeliği, coin başı 1/10.
    Evrenden çıkan coin satılır. Karar kapanışta, getiri ertesi gün. Kaldıraç yok.
  Maliyet: |Δağırlık| × %0.06 (ana), %0.20 (stres). Spot: funding yok.
  Karşılaştırma (aynı spot veri, aynı kod): (a) bugünkü sabit 10 coin, (b) nokta-zamanlı evren. Fark = survivorship etkisi.
  Al-tut: evrendeki coinlere eşit ağırlık (nokta-zamanlı), aylık yenilenen.
Çıta (PRO_STRATEJI_TESTI ile aynı): test (2024–) Sharpe ≥ 0.5, yıllık > 0, düşüş < al-tut düşüşü, test yıllarının ≥ 2'si
  pozitif.

Kullanım: python btc_donchian_pit_backtest.py   Çıktı: ekrana ve docs/DONCHIAN_PIT_TESTI.md
Bilgi amaçlıdır; yatırım tavsiyesi değildir.
"""
import io
import re
import sys
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import numpy as np

import btc_pro_portfolio_backtest as pp
import btc_strategy_gen_slow as gs
import btc_trend_portfolio_backtest as tp

CACHE = gs.BASE_DIR / ".cache_hist" / "pit1d"
REPORT = gs.BASE_DIR / "docs" / "DONCHIAN_PIT_TESTI.md"
S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
DL = "https://data.binance.vision/"
FIRST_MONTH = "2019-11"
TOPN = 10
FIXED = list(pp.COINS)
STABLE = {"USDC", "BUSD", "TUSD", "USDP", "PAX", "DAI", "FDUSD", "UST", "USTC", "USDS", "USDSB", "SUSD", "EUR", "GBP",
          "AUD", "BRL", "TRY", "RUB", "UAH", "NGN", "BIDR", "IDRT", "BVND", "AEUR", "EURI", "USDE", "XUSD", "USD1",
          "RLUSD", "BFUSD", "PYUSD", "ZAR", "BKRW", "WBTC", "WBETH", "BETH", "PAXG", "USDT", "TUSDB", "VAI", "U"}
LEV = re.compile(r"(UP|DOWN|BULL|BEAR)$")


def get(url, tries=4):
    for i in range(tries):
        try:
            return urllib.request.urlopen(url, timeout=60).read()
        except Exception:
            if i == tries - 1:
                raise


def s3_list(prefix, folders):
    out, marker = [], ""
    while True:
        x = get(f"{S3}?delimiter=/&prefix={urllib.parse.quote(prefix)}" + (f"&marker={urllib.parse.quote(marker)}" if marker else "")).decode()
        items = re.findall(r"<Prefix>([^<]+)</Prefix>" if folders else r"<Key>([^<]+)</Key>", x)
        items = [i for i in items if i != prefix]
        out += items
        if "<IsTruncated>true" not in x or not items:
            return out
        marker = items[-1]


def eligible(sym):
    base = sym[:-4]
    return sym.endswith("USDT") and base not in STABLE and not LEV.search(base)


def fetch(sym):
    f = CACHE / f"{sym}.npz"
    if f.exists():
        return
    keys = [k for k in s3_list(f"data/spot/monthly/klines/{sym}/1d/", False)
            if k.endswith(".zip") and k[-11:-4] >= FIRST_MONTH]
    rows = []
    for k in keys:
        z = zipfile.ZipFile(io.BytesIO(get(DL + urllib.parse.quote(k))))
        for line in z.read(z.namelist()[0]).decode().splitlines():
            p = line.split(",")
            if not p[0].isdigit():
                continue
            t = int(p[0])
            t = t // 1000 if t > 10 ** 14 else t      # 2025'ten beri arşiv mikrosaniye
            rows.append((t // pp.DAY, float(p[4]), float(p[7])))
    rows.sort()
    a = np.array(rows) if rows else np.zeros((0, 3))
    np.savez(f, d=a[:, 0].astype(np.int64), c=a[:, 1], qv=a[:, 2])


def load_all():
    CACHE.mkdir(parents=True, exist_ok=True)
    syms = [p.split("/")[-2] for p in s3_list("data/spot/monthly/klines/", True)]
    syms = sorted(s for s in syms if eligible(s))
    todo = [s for s in syms if not (CACHE / f"{s}.npz").exists()]
    print(f"{len(syms)} uygun USDT çifti, indirilecek {len(todo)}", flush=True)
    with ThreadPoolExecutor(24) as ex:
        for i, _ in enumerate(ex.map(fetch, todo)):
            if i % 50 == 0:
                print(f"  {i}/{len(todo)}", flush=True)
    return {s: np.load(CACHE / f"{s}.npz") for s in syms}


def matrices(data):
    """Seri = sembol + boşlukla ayrılmış parça. C (fiyat), Q (hacim) matrisleri, gün ekseni 2019-11'den."""
    series = []
    for s, z in data.items():
        d, c, q = z["d"], z["c"], z["qv"]
        if len(d) < 30:
            continue
        cut = np.flatnonzero(np.diff(d) > 5) + 1
        for k, (a, b) in enumerate(zip(np.r_[0, cut], np.r_[cut, len(d)])):
            if b - a >= 30:
                series.append((s if k == 0 else f"{s}#{k}", s, d[a:b], c[a:b], q[a:b]))
    d0 = min(x[2][0] for x in series)
    d1 = max(x[2][-1] for x in series)
    days = np.arange(d0, d1 + 1)
    S, T = len(series), len(days)
    C, Q = np.full((S, T), np.nan), np.zeros((S, T))
    for i, (_, _, d, c, q) in enumerate(series):
        j = d - d0
        C[i, j], Q[i, j] = c, q
        # seri içindeki tek günlük eksikleri ileri doldur (en fazla 5 gün)
        seg = C[i, j[0]:j[-1] + 1]
        for t in range(1, len(seg)):
            if np.isnan(seg[t]):
                seg[t] = seg[t - 1]
    names = [x[0] for x in series]
    bases = [x[1] for x in series]
    return days, names, bases, C, Q


def membership(days, C, Q, bases):
    """Her ayın 1'inde önceki 30 günün hacmine göre ilk 10 (aynı sembolün tek serisi). Ay boyunca sabit."""
    S, T = C.shape
    M = np.zeros((S, T), bool)
    months = np.array([datetime.fromtimestamp(d * 86400, timezone.utc).strftime("%Y-%m") for d in days])
    starts = np.flatnonzero(np.r_[True, months[1:] != months[:-1]])
    log = {}
    for a, b in zip(starts, np.r_[starts[1:], T]):
        if a < 30:
            continue
        vol = Q[:, a - 30:a].sum(1)
        hist = (~np.isnan(C[:, a - 30:a])).sum(1) >= 30
        alive = ~np.isnan(C[:, a])
        score = np.where(hist & alive, vol, -1)
        top = [i for i in np.argsort(-score) if score[i] > 0][:TOPN]
        M[top, a:b] = True
        log[months[a]] = [bases[i][:-4] for i in top]
    return M, log


def donchian_sig(C, N=20, Mx=10):
    hi = pp.roll_max(C, N)
    lo = pp.roll_min(C, Mx)
    sig = np.zeros_like(C)
    s = np.zeros(C.shape[0])
    for t in range(1, C.shape[1]):
        c = C[:, t]
        nan = np.isnan(c) | np.isnan(hi[:, t - 1])
        exit_ = (s == 1) & (c < lo[:, t - 1])
        s[exit_] = 0
        enter = (s == 0) & (c > hi[:, t - 1])
        s[enter] = 1
        s[nan] = 0
        sig[:, t] = s
    return sig


def run(W, R, cost):
    pos = np.zeros_like(W)
    pos[:, 1:] = W[:, :-1]
    turn = np.abs(np.diff(np.c_[np.zeros(W.shape[0]), pos], axis=1))
    return (R * pos).sum(0) - turn.sum(0) * cost


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    data = load_all()
    days, names, bases, C, Q = matrices(data)
    R = np.zeros_like(C)
    R[:, 1:] = C[:, 1:] / C[:, :-1] - 1
    R = np.nan_to_num(R)
    M, ulog = membership(days, C, Q, bases)
    sig = donchian_sig(C)
    fixed = np.array([n in FIXED for n in names])

    start = days >= gs.START // pp.DAY
    tr = start & (days < gs.TEST_FROM // pp.DAY)
    te = days >= gs.TEST_FROM // pp.DAY

    variants = {}
    for label, mem in [("Nokta-zamanlı top 10", M), ("Bugünkü sabit 10 coin", fixed[:, None] & ~np.isnan(C))]:
        W = sig * mem / TOPN
        BH = mem / TOPN
        for cost in (0.0006, 0.0020):
            variants[(label, "Donchian", cost)] = run(W, R, cost)
        variants[(label, "Al-tut EW", 0.0006)] = run(BH.astype(float), R, 0.0006)

    lines = ["# Donchian 20/10 — nokta-zamanlı (survivorship'siz) evren testi", "",
             "Kurallar ve çıta: `btc_donchian_pit_backtest.py` başındaki açıklama (sonuç görülmeden yazıldı). "
             "Binance spot 1d arşivi, delist edilenler dahil tüm USDT çiftleri; evren her ay önceki 30 günün hacmine göre "
             "ilk 10. Funding yok (spot). Bilgi amaçlıdır; yatırım tavsiyesi değildir.", "",
             "| evren | strateji | maliyet | dönem | yıllık | Sharpe | düşüş | yıllar |", "|---|---|---:|---|---:|---:|---:|---|"]
    res = {}
    for (label, strat, cost), r in variants.items():
        for pname, m in (("eğitim 2020–23", tr), ("test 2024–", te)):
            s = tp.stats(r[m], days[m])
            res[(label, strat, cost, pname)] = s
            yrs = " / ".join(f"{y}: %{v * 100:+.0f}" for y, v in s["years"].items())
            lines.append(f"| {label} | {strat} | %{cost * 100:.2f} | {pname} | %{s['cagr'] * 100:+.1f} | "
                         f"{s['sharpe']:.2f} | %{s['dd'] * 100:.0f} | {yrs} |")
    print("\n".join(lines))

    s = res[("Nokta-zamanlı top 10", "Donchian", 0.0006, "test 2024–")]
    bh = res[("Nokta-zamanlı top 10", "Al-tut EW", 0.0006, "test 2024–")]
    checks = [("Sharpe ≥ 0.5", s["sharpe"] >= 0.5), ("yıllık > 0", s["cagr"] > 0),
              ("düşüş < al-tut", s["dd"] < bh["dd"]), ("test yıllarının ≥ 2'si pozitif",
                                                       sum(v > 0 for v in s["years"].values()) >= 2)]
    ok = all(c for _, c in checks)
    lines += ["", "## Çıta (nokta-zamanlı, %0.06, test)", ""] + \
             [f"- {n}: {'GEÇTİ' if c else 'KALDI'}" for n, c in checks] + \
             ["", f"**Sonuç: {'çıtayı GEÇTİ' if ok else 'çıtayı GEÇMEDİ'}.**", ""]
    lines += ["## Evren (yılda bir örnek ay)", ""]
    for m, lst in ulog.items():
        if m.endswith("-01"):
            lines.append(f"- {m}: {' '.join(lst)}")
    gone = sorted({b for lst in ulog.values() for b in lst} - {c[:-4] for c in FIXED})
    lines += ["", f"Bugünkü listede olmayıp bir dönem top 10'a girenler: {' '.join(gone)}", ""]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[-30:]))
    print(f"\nRapor: {REPORT}")


if __name__ == "__main__":
    sys.exit(main())
