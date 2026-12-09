#!/usr/bin/env python3
"""
btc_whale_backtest.py — Canli balina bildirimlerinin (btc_whale.py) gecmis veride testi.

Veri: Binance SPOT aggTrades arsivi (data.binance.vision), 10 coin, her yildan ayni 10 rastgele gun
(2022-2025; egitim 2022-23, test 2024-25). Ileri fiyat: data-api 1m mumlar. Esik: onceki gunun hacminin
%0.02'si [20K, 500K] (canli kuralla ayni).

Olaylar (canli kurallarla ayni):
  anlik : tek piyasa emri >= 4x esik (ayni ms + ayni yon aggTrade = tek emir) -> emrin yonu
  ozet  : 15 dk'lik pencerede balina net akisi >= 2x esik -> net yonu (pencere sonunda giris)
  hacim : 5 dk hacim >= max(100K, 5 x 24s/288) ve 5 dk fiyat degisimi >= %1.5 -> hareket yonu (kova sonunda)
          (canlida kova icinde esik asilinca bildirilir; burada kova sonu - biraz gec)
Getiri: bildirilen yonde 1s / 4s sonraki fiyat degisimi (%), maliyet yok; spot gidis-donus ~%0.2.

Onceden yazilan cita (her olay turu x ufuk icin): TEST'te ort. > %0.2, coin-gun kumelenmis t > 2,
test yillarinin ikisinde de ort. > 0. Gecen yoksa: bildirimler yon sinyali olarak kullanilamaz.
"""
import io
import json
import math
import os
import random
import sys
import time
import zipfile
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import requests

COINS = ["BTC", "ETH", "BNB", "SOL", "XRP", "DOGE", "ADA", "TRX", "AVAX", "LINK"]
YEARS = [2022, 2023, 2024, 2025]
TRAIN, TEST = {2022, 2023}, {2024, 2025}
DAYS_PER_YEAR = int(os.getenv("DAYS_PER_YEAR", "10"))
PCT, FLOOR, CAP = 0.02 / 100, 20000, 500000
INSTANT_X, SUM_X, WIN = 4, 2, 15 * 60
SPIKE_X, SPIKE_MIN, SPIKE_PCT = 5, 100000, 1.5
COST = 0.2
ARCH = "https://data.binance.vision/data/spot/daily/aggTrades/{s}/{s}-aggTrades-{d}.zip"
API = "https://data-api.binance.vision/api/v3/klines"


def get_json(url, params, tries=4):
    for i in range(tries):
        try:
            r = requests.get(url, params=params, timeout=30)
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            print("  tekrar", i + 1, e, flush=True)
            time.sleep(3 * (i + 1))
    return []


def klines(sym, interval, start_ms, end_ms):
    out = []
    while start_ms < end_ms:
        k = get_json(API, {"symbol": sym, "interval": interval, "startTime": start_ms, "endTime": end_ms, "limit": 1000})
        if not k:
            break
        out += k
        start_ms = k[-1][0] + 1
        if len(k) < 1000:
            break
    return out


def sample_days():
    rnd = random.Random(42)
    days = []
    for y in YEARS:
        d0 = datetime(y, 1, 2, tzinfo=timezone.utc)
        n = (datetime(y, 12, 30, tzinfo=timezone.utc) - d0).days
        days += sorted(d0 + timedelta(days=x) for x in rnd.sample(range(n), DAYS_PER_YEAR))
    return days


def load_trades(sym, day):
    url = ARCH.format(s=sym, d=day.strftime("%Y-%m-%d"))
    for i in range(4):
        try:
            r = requests.get(url, timeout=120)
            if r.status_code == 404:
                return None
            r.raise_for_status()
            break
        except requests.RequestException as e:
            print("  indirme tekrar", e, flush=True)
            time.sleep(5 * (i + 1))
    else:
        return None
    z = zipfile.ZipFile(io.BytesIO(r.content))
    df = pd.read_csv(z.open(z.namelist()[0]), header=None, usecols=[1, 2, 5, 6],
                     names=["p", "q", "t", "m"], dtype={"p": np.float64, "q": np.float64, "t": np.int64})
    if df["t"].iloc[0] > 1e14:        # 2025'ten itibaren spot arsiv mikrosaniye
        df["t"] //= 1000
    df["m"] = df["m"].astype(str).str.lower().eq("true")
    return df


def day_events(sym, df, vol_prev, c1m):
    """c1m: dakika baslangici (ms) -> kapanis. Olaylar: (tur, ts_ms, yon)"""
    th = min(CAP, max(FLOOR, vol_prev * PCT))
    usd = (df["p"] * df["q"]).to_numpy()
    t = df["t"].to_numpy()
    m = df["m"].to_numpy()
    p = df["p"].to_numpy()
    new = np.ones(len(df), bool)
    new[1:] = (t[1:] != t[:-1]) | (m[1:] != m[:-1])
    gid = np.cumsum(new) - 1
    o_usd = np.bincount(gid, weights=usd)
    o_t = t[new]
    o_side = np.where(m[new], -1, 1)
    ev = []
    big = o_usd >= th
    for i in np.nonzero(o_usd >= th * INSTANT_X)[0]:
        ev.append(("anlik", int(o_t[i]), int(o_side[i])))
    # 15 dk net akis
    w = (o_t[big] // (WIN * 1000)).astype(np.int64)
    if len(w):
        net = pd.Series(o_usd[big] * o_side[big]).groupby(w).sum()
        for k, v in net.items():
            if abs(v) >= th * SUM_X:
                ev.append(("ozet", int((k + 1) * WIN * 1000), 1 if v > 0 else -1))
    # 5 dk hacim patlamasi
    b = (t // 300000).astype(np.int64)
    g = pd.DataFrame({"b": b, "u": usd, "p": p}).groupby("b").agg(u=("u", "sum"), o=("p", "first"), c=("p", "last"))
    avg = vol_prev / 288
    for k, r in g.iterrows():
        ch = (r.c / r.o - 1) * 100
        if r.u >= max(SPIKE_MIN, avg * SPIKE_X) and abs(ch) >= SPIKE_PCT:
            ev.append(("hacim", int((k + 1) * 300000), 1 if ch > 0 else -1))
    out = []
    for kind, ts, side in ev:
        m0 = ts // 60000 * 60000
        p0 = c1m.get(m0)
        r1 = c1m.get(m0 + 3600000)
        r4 = c1m.get(m0 + 4 * 3600000)
        if p0 and r1 and r4:
            out.append((kind, ts, side, side * (r1 / p0 - 1) * 100, side * (r4 / p0 - 1) * 100))
    return out, th


def tstat(x):
    x = np.asarray(x, float)
    if len(x) < 3 or x.std(ddof=1) == 0:
        return 0.0
    return x.mean() / (x.std(ddof=1) / math.sqrt(len(x)))


def main():
    days = sample_days()
    rows = []
    for coin in COINS:
        sym = coin + "USDT"
        d1 = klines(sym, "1d", int(datetime(2021, 12, 1, tzinfo=timezone.utc).timestamp() * 1000),
                    int(datetime(2026, 1, 3, tzinfo=timezone.utc).timestamp() * 1000))
        qv = {int(k[0]): float(k[7]) for k in d1}
        for day in days:
            ms = int(day.timestamp() * 1000)
            vol_prev = qv.get(ms - 86400000)
            if not vol_prev:
                continue
            df = load_trades(sym, day)
            if df is None or df.empty:
                continue
            k1 = klines(sym, "1m", ms, ms + 30 * 3600000)
            c1m = {int(k[0]): float(k[4]) for k in k1}
            ev, th = day_events(sym, df, vol_prev, c1m)
            for kind, ts, side, r1, r4 in ev:
                rows.append(dict(coin=coin, year=day.year, day=day.strftime("%Y-%m-%d"), kind=kind, side=side, r1=r1, r4=r4))
            print(f"{sym} {day:%Y-%m-%d} esik {th/1e3:.0f}K islem {len(df)} olay {len(ev)}", flush=True)
            del df
    res = pd.DataFrame(rows)
    res.to_csv("whale_backtest_events.csv", index=False)

    L = ["# Balina bildirimleri backtesti", "",
         f"10 coin, yıl başına {DAYS_PER_YEAR} rastgele gün (2022–2025), Binance spot aggTrades. "
         "Getiri = bildirilen yönde fiyat değişimi (%), maliyet hariç; spot gidiş-dönüş maliyeti ~%0.2.", "",
         "Çıta (önceden): TEST (2024–25) ort. > %0.2, coin-gün kümelenmiş t > 2, iki test yılında da ort. > 0.", "",
         "| Tür | Ufuk | Dönem | Olay | İsabet | Ort. % | t (coin-gün) | 2024 | 2025 | Çıta |",
         "|---|---|---|---:|---:|---:|---:|---:|---:|---|"]
    passed = []
    for kind in ("anlik", "ozet", "hacim"):
        for h in ("r1", "r4"):
            for per, yrs in (("eğitim", TRAIN), ("test", TEST)):
                x = res[(res.kind == kind) & res.year.isin(yrs)] if len(res) else res
                if x is None or not len(x):
                    L.append(f"| {kind} | {'1s' if h == 'r1' else '4s'} | {per} | 0 | | | | | | |")
                    continue
                cd = x.groupby(["coin", "day"])[h].mean()
                ym = {y: x[x.year == y][h].mean() for y in (2024, 2025)}
                ok = ""
                if per == "test":
                    good = x[h].mean() > COST and tstat(cd) > 2 and all(v > 0 for v in ym.values() if not np.isnan(v))
                    ok = "✅" if good else "❌"
                    if good:
                        passed.append(f"{kind} {h}")
                yc = [f"{ym[y]:+.3f}" if per == "test" and not np.isnan(ym[y]) else "" for y in (2024, 2025)]
                L.append(f"| {kind} | {'1s' if h == 'r1' else '4s'} | {per} | {len(x)} | %{(x[h] > 0).mean() * 100:.0f} | "
                         f"{x[h].mean():+.3f} | {tstat(cd):+.2f} | {yc[0]} | {yc[1]} | {ok} |")
    L += ["", "## Coin bazında (test, 4s)", "", "| Coin | anlik | ozet | hacim |", "|---|---:|---:|---:|"]
    for coin in COINS:
        cells = []
        for kind in ("anlik", "ozet", "hacim"):
            x = res[(res.coin == coin) & (res.kind == kind) & res.year.isin(TEST)] if len(res) else res
            cells.append(f"{x.r4.mean():+.2f} ({len(x)})" if len(x) else "—")
        L.append(f"| {coin} | " + " | ".join(cells) + " |")
    L += ["", "**Sonuç:** " + (("Çıtayı geçen: " + ", ".join(passed)) if passed else
                               "Hiçbir olay türü çıtayı geçmedi; bildirimler yön sinyali olarak kullanılamaz, sadece bilgi.")]
    md = "\n".join(L)
    print(md)
    with open("BALINA_TESTI_sonuc.md", "w", encoding="utf-8") as f:
        f.write(md + "\n")
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(md + "\n")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--quick":
        COINS, YEARS, DAYS_PER_YEAR, TRAIN, TEST = ["SOL"], [2024, 2025], 1, {2024}, {2025}
    main()
