#!/usr/bin/env python3
"""
btc_hist_build.py — Binance/Bybit ücretsiz arşivlerinden 3 yıla yayılmış örnek günleri indirir ve
btc_rec_analyze.py'nin kullandığı saniyelik dizilere çevirir. Canlı kaydı (btc_recorder.py) beklemeden
aynı analizi yıllarca veride yapmak için.

Kaynaklar (data.binance.vision, public.bybit.com — anahtar gerekmez):
  - Binance USDⓈ-M BTCUSDT aggTrades: her işlem, alıcı/satıcı tarafı  -> fiyat, taker akışı
  - Binance bookDepth: ~30 sn'de bir, fiyatın ±%1..5 içindeki toplam derinlik -> defter dengesizliği
  - Binance metrics: 5 dk'da bir açık pozisyon (OI)
  - (--bybit ile) Bybit BTCUSDT perp işlemleri -> borsalar arası gecikme. Varsayılan kapalı: indirmenin
    ~%75'i bu dosyalar ve ev internetinde saatler sürüyor; Binance genelde fiyat lideri.
Arşivde olmayanlar: tasfiye emirleri, saniye altı en iyi alış/satış, Coinbase (canlı kaydedici gerekir).

Örnekleme: son 3 yılın her biri N (varsayılan 20) eşit parçaya bölünür, her parçadan rastgele 1 gün (sabit tohum).
Yıl 1 eğitim, yıl 2-3 test (btc_hist_analyze.py). Ham dosyalar diske yazılmaz, sadece saniyelik özet saklanır.

Kullanım:
    python btc_hist_build.py              # 60 gün (~1.5-2.5 GB indirme)
    python btc_hist_build.py --gun 5      # yıl başına 5 gün (deneme)
    python btc_hist_build.py --bybit      # Bybit işlemleri de (çok daha büyük)
"""
import argparse
import csv
import gzip
import io
import random
import sys
import time
import zipfile
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import requests

BASE_DIR = Path(__file__).resolve().parent
CACHE = BASE_DIR / ".cache_hist"
SEC_DIR = CACHE / "sec"
BN = "https://data.binance.vision/data/futures/um/daily/{k}/BTCUSDT/BTCUSDT-{k}-{d}.zip"
BY = "https://public.bybit.com/trading/BTCUSDT/BTCUSDT{d}.csv.gz"
END = date(2026, 12, 4)              # yıllar: [END-3y, END-2y), [END-2y, END-1y), [END-1y, END)
YEARS = 3
SPREAD_BP = 0.2                       # arşivde spread yok: 1 tick (0.1$) ~0.2 bp, kayıtta ölçülen ~0.03 bp; temkinli
BOOK_DELAY = 1                        # bookDepth anlık görüntüsü damgasından 1 sn sonra kullanılabilir sayılır
OI_DELAY = 300                        # metrics satırı dönem başı damgalı olabilir: 5 dk sonra kullanılabilir say


def year_index(d):
    """0 = en eski yıl, YEARS-1 = son yıl; aralık dışıysa None."""
    for y in range(YEARS):
        if END.replace(year=END.year - YEARS + y) <= d < END.replace(year=END.year - YEARS + y + 1):
            return y
    return None


def sample_days(per_year, seed=42):
    rng = random.Random(seed)
    out = []
    for y in range(YEARS):
        a = END.replace(year=END.year - YEARS + y)
        b = END.replace(year=END.year - YEARS + y + 1) - timedelta(days=1)   # dün dahil, bugün hariç
        n = (b - a).days + 1
        for i in range(per_year):
            lo, hi = a + timedelta(days=n * i // per_year), a + timedelta(days=n * (i + 1) // per_year - 1)
            out.append((y, lo + timedelta(days=rng.randint(0, (hi - lo).days))))
    return out


def fetch(url, tries=4):
    for k in range(tries):
        try:
            r = requests.get(url, timeout=120)
            if r.status_code == 200:
                return r.content
            if r.status_code == 404:
                return None
        except requests.RequestException:
            pass
        time.sleep(2 ** k)
    raise RuntimeError(f"indirilemedi: {url}")


def zip_rows(blob):
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        with z.open(z.namelist()[0]) as f:
            rd = csv.reader(io.TextIOWrapper(f, encoding="utf-8"))
            first = next(rd)
            if first and first[0][:1].isdigit():   # bazı eski dosyalarda başlık yok
                yield first
            yield from rd


def build_day(d, bybit=False):
    out = SEC_DIR / f"{d}.npz"
    if out.exists():
        return d, "önbellekte"
    start = int(datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp())
    n = 86400
    A = {k: np.full(n, np.nan) for k in ("mid", "by_mid", "oi", "obi1", "obi2", "obi3", "obi5")}
    A["buyv"], A["sellv"] = np.zeros(n), np.zeros(n)

    blob = fetch(BN.format(k="aggTrades", d=d))
    if blob is None:
        return d, "aggTrades yok, atlandı"
    for r in zip_rows(blob):
        i = int(r[5]) // 1000 - start
        if 0 <= i < n:
            p, q = float(r[1]), float(r[2])
            A["mid"][i] = p
            A["sellv" if r[6] == "true" else "buyv"][i] += p * q

    blob = fetch(BN.format(k="bookDepth", d=d))
    if blob is not None:
        snap = {}
        for r in zip_rows(blob):
            snap.setdefault(r[0], {})[int(float(r[1]))] = float(r[3])
        for ts, lv in snap.items():
            i = int(datetime.strptime(ts, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()) - start + BOOK_DELAY
            if 0 <= i < n:
                for k in (1, 2, 3, 5):
                    b, a = lv.get(-k), lv.get(k)
                    if b is not None and a is not None and a + b > 0:
                        A[f"obi{k}"][i] = (b - a) / (b + a)

    blob = fetch(BN.format(k="metrics", d=d))
    if blob is not None:
        for r in zip_rows(blob):
            i = int(datetime.strptime(r[0], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()) - start + OI_DELAY
            if 0 <= i < n and r[2]:
                A["oi"][i] = float(r[2])

    blob = fetch(BY.format(d=d)) if bybit else None
    if blob is not None:
        with gzip.open(io.BytesIO(blob), "rt", encoding="utf-8") as f:
            rd = csv.reader(f)
            next(rd)
            for r in rd:
                i = int(float(r[0])) - start
                if 0 <= i < n:
                    A["by_mid"][i] = float(r[4])

    A["spread"] = np.full(n, SPREAD_BP)
    np.savez_compressed(out, start=start, **A)
    return d, f"{np.isfinite(A['mid']).sum()} sn fiyat"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gun", type=int, default=20, help="yıl başına örnek gün")
    ap.add_argument("--bybit", action="store_true", help="Bybit işlemlerini de indir")
    ap.add_argument("--is", dest="workers", type=int, default=4, help="paralel iş sayısı")
    args = ap.parse_args()
    SEC_DIR.mkdir(parents=True, exist_ok=True)
    days = sample_days(args.gun)
    print(f"{len(days)} gün işlenecek ({days[0][1]} → {days[-1][1]})", flush=True)
    t0 = time.time()
    with ProcessPoolExecutor(args.workers) as ex:
        futs = [ex.submit(build_day, d, args.bybit) for _, d in days]
        for k, f in enumerate(as_completed(futs), 1):
            d, msg = f.result()
            print(f"[{k}/{len(days)}] {d}: {msg} ({time.time() - t0:.0f} sn)", flush=True)


if __name__ == "__main__":
    sys.exit(main())
