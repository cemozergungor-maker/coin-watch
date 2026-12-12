#!/usr/bin/env python3
"""
btc_orb_backtest.py — Açılış aralığı kırılımı (ORB) backtesti, 10 coin, Binance USDⓈ-M futures 15m mumları.
Fikir: Instagram reel'inde tanıtılan day-trader-skill reposu (Jakeschincariol/day-trader-skill, trader-entry/exit).
O repo ABD hisseleri için; burada kriptoya uyarlandı.

Kural (repodaki gibi, 15m mumlara uyarlandı):
  Seans açılışı: US = 09:30 New York (ABD yaz saati dahil, sadece hafta içi), UTC = 00:00 UTC (her gün).
  Aralık: seansın ilk N mumu (N ∈ {1, 2, 4} → 15 / 30 / 60 dk). Aralık mumlarından biri eksikse o gün yok.
  Tetik: aralıktan sonra kapanışı aralık tepesinin ÜSTÜNDE olan ilk mum (short varyantında: dibinin altında).
         Gün başına coin başına tek işlem (ilk tetik). Giriş tetik mumundan sonraki mumun açılışı.
         Seans bitişine 30 dk kala yeni giriş yok.
  Stop: aralığın ortası (or-mid, repo varsayılanı) veya karşı ucu (or-low / short'ta or-high).
        Risk girişin %0.05'inden küçükse veya giriş stopun ötesindeyse işlem yok.
  Hedef: 1R veya 2R. Seans sonunda (US: 16:00 NY, UTC: 24:00) son mumun kapanışından çıkış (gece taşımaz).
  Aynı mumda stop ve hedef → önce stop. Mum stopun ötesinde açılırsa açılıştan çıkış (kayma).
Maliyet: işlem başı %0.14 (giriş taker + çıkış), R'den düşülür. Funding yok (gün içi).

Yöntem (sonuç görülmeden sabit):
  Izgara: seans {US, UTC} × N {1,2,4} × stop {mid, uç} × hedef {1R, 2R} × yön {sadece long, long+short} = 48 ayar.
  10 coin birlikte. Seçim 2020–2023 (eğitim) toplam net R ile; 2024–2026 (test) dokunulmadan.
  Başarı (multi15 ile aynı çıta): testte ≥100 işlem, toplam R > 0, işlem başı t ≥ 2, test yıllarının ≥2'si pozitif,
  7 yılın ≥5'i pozitif.

Kullanım: python btc_orb_backtest.py   Çıktı: ekrana ve docs/ORB_TESTI.md
Bilgi amaçlıdır; yatırım tavsiyesi değildir.
"""
import itertools
import sys
from datetime import date, datetime, timedelta, timezone

import numpy as np

import btc_strategy_gen_slow as gs

COINS = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT", "DOGEUSDT", "ADAUSDT", "TRXUSDT", "AVAXUSDT",
         "LINKUSDT"]
REPORT = gs.BASE_DIR / "docs" / "ORB_TESTI.md"
M15 = 15 * 60_000
COST_PCT = 0.14
MIN_RISK_PCT = 0.05
YRS = list(range(2020, 2027))
TRAIN = (2020, 2023)
SESS = ("US", "UTC")
NS = (1, 2, 4)
STOPS = ("mid", "uc")
TGTS = (1.0, 2.0)
SIDES = ("long", "ls")


def _nth_sunday(y, m, n):
    d = date(y, m, 1)
    d += timedelta(days=(6 - d.weekday()) % 7)
    return d + timedelta(weeks=n - 1)


def us_open_utc(d):
    """09:30 New York'un UTC karşılığı (ms). ABD yaz saati: Mart 2. Pazar – Kasım 1. Pazar."""
    dst = _nth_sunday(d.year, 3, 2) <= d < _nth_sunday(d.year, 11, 1)
    h = 13 if dst else 14
    return int(datetime(d.year, d.month, d.day, h, 30, tzinfo=timezone.utc).timestamp() * 1000)


def sessions(sess, d0, d1):
    """(açılış_ms, bitiş_ms) listesi."""
    out, d = [], d0
    while d <= d1:
        if sess == "US":
            if d.weekday() < 5:
                s = us_open_utc(d)
                out.append((s, s + 390 * 60_000))
        else:
            s = int(datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp() * 1000)
            out.append((s, s + 86_400_000))
        d += timedelta(days=1)
    return out


def trades_for(D, sess, n, side, stops, tgts):
    """Bir coin, bir (seans, N, yön) için tüm (stop, hedef) varyantlarının işlemleri.
    Döner: {(stop, tgt): list of (yıl, R_brüt, R_net)}"""
    t, o, h, l, c = D["t"], D["o"], D["h"], D["l"], D["c"]
    pos = {int(x): i for i, x in enumerate(t)}
    d0 = datetime.fromtimestamp(t[0] / 1000, timezone.utc).date()
    d1 = datetime.fromtimestamp(t[-1] / 1000, timezone.utc).date()
    out = {(s, g): [] for s in stops for g in tgts}
    for s_ms, e_ms in sessions(sess, d0, d1):
        yr = datetime.fromtimestamp(s_ms / 1000, timezone.utc).year
        if yr not in YRS:
            continue
        i0 = pos.get(s_ms)
        last = pos.get(e_ms - M15)
        if i0 is None or last is None or last - i0 + 1 != (e_ms - s_ms) // M15:
            continue                                   # eksik mumlu seans atlanır
        rh, rl = h[i0:i0 + n].max(), l[i0:i0 + n].min()
        mid = (rh + rl) / 2
        cut = e_ms - 30 * 60_000                       # giriş mumu bu andan önce açılmalı
        j = None
        dirn = 0
        for k in range(i0 + n, last):                  # tetik mumu; giriş k+1'de, k+1 ≤ last
            if t[k + 1] >= cut:
                break
            if c[k] > rh:
                j, dirn = k, 1
                break
            if side == "ls" and c[k] < rl:
                j, dirn = k, -1
                break
        if j is None:
            continue
        E = o[j + 1]
        hh, ll, oo = h[j + 1:last + 1], l[j + 1:last + 1], o[j + 1:last + 1]
        for st in stops:
            if dirn == 1:
                S = mid if st == "mid" else rl
            else:
                S = mid if st == "mid" else rh
            risk = (E - S) * dirn
            if risk <= 0 or risk / E * 100 < MIN_RISK_PCT:
                continue
            for g in tgts:
                T = E + dirn * g * risk
                if dirn == 1:
                    hs, ht = ll <= S, hh >= T
                else:
                    hs, ht = hh >= S, ll <= T
                a = np.argmax(hs) if hs.any() else len(hs)
                b = np.argmax(ht) if ht.any() else len(ht)
                if a < len(hs) and a <= b:
                    X = min(oo[a], S) if dirn == 1 else max(oo[a], S)   # boşlukta açılıştan
                elif b < len(ht):
                    X = T
                else:
                    X = c[last]
                rg = (X - E) * dirn / risk
                rn = rg - COST_PCT / 100 * E / risk
                out[(st, g)].append((yr, rg, rn))
    return out


def summ(rows):
    if not rows:
        return dict(n=0, R=0.0, Rg=0.0, avg=0.0, t=0.0, win=0.0, yr={y: 0.0 for y in YRS})
    a = np.array(rows)
    R = a[:, 2]
    sd = R.std(ddof=1) if len(R) > 1 else 0
    return dict(n=len(R), R=R.sum(), Rg=a[:, 1].sum(), avg=R.mean(),
                t=R.mean() / sd * np.sqrt(len(R)) if sd > 0 else 0.0, win=(a[:, 1] > 0).mean() * 100,
                yr={y: R[a[:, 0] == y].sum() for y in YRS})


def main():
    data = {c: dict(np.load(gs.CACHE / f"{c}_15mv_2020_2026-12-04.npz")) for c in COINS}
    allr = {}                                          # key -> {coin: rows}
    for sess, n, side in itertools.product(SESS, NS, SIDES):
        for coin in COINS:
            res = trades_for(data[coin], sess, n, side, STOPS, TGTS)
            for (st, g), rows in res.items():
                allr.setdefault((sess, n, st, g, side), {})[coin] = rows
        print("bitti:", sess, n, side, flush=True)

    def part(rows, test):
        return [r for r in rows if (r[0] > TRAIN[1]) == test]

    tab = []
    for key, per in allr.items():
        rows = [r for v in per.values() for r in v]
        tab.append(dict(key=key, tr=summ(part(rows, False)), te=summ(part(rows, True)), al=summ(rows),
                        coin={c: summ(part(v, True)) for c, v in per.items()}))
    tab.sort(key=lambda x: -x["tr"]["R"])

    def passes(x):
        te, al = x["te"], x["al"]
        return (te["n"] >= 100 and te["R"] > 0 and te["t"] >= 2
                and sum(al["yr"][y] > 0 for y in range(TRAIN[1] + 1, 2027)) >= 2
                and sum(al["yr"][y] > 0 for y in YRS) >= 5)

    def name(k):
        s, n, st, g, sd = k
        return f"{s} {n * 15}dk stop:{'orta' if st == 'mid' else 'uç'} {g:g}R {'long' if sd == 'long' else 'L+S'}"

    L = ["# ORB (açılış aralığı kırılımı) testi", "",
         f"Tarih: {datetime.now():%Y-%m-%d}. Kaynak fikir: day-trader-skill (Instagram reel). Kural ve çıta: "
         "`btc_orb_backtest.py` başındaki açıklama (sonuç görülmeden yazıldı).", "",
         "10 coin, Binance vadeli 15m, 2020 – 4 Aralık 2026. Eğitim 2020–2023, test 2024–2026. "
         f"Maliyet %{COST_PCT}/işlem. R = stop mesafesi.", ""]
    best = tab[0]
    ok = [x for x in tab if passes(x)]
    L += ["## Sonuç", "",
          f"- Eğitimde seçilen: **{name(best['key'])}** → eğitim {best['tr']['n']} işlem {best['tr']['R']:+.1f}R; "
          f"test {best['te']['n']} işlem **{best['te']['R']:+.1f}R** (ort. {best['te']['avg']:+.3f}R, t {best['te']['t']:+.1f}).",
          f"- Çıtayı geçen ayar: **{len(ok)} / {len(tab)}**" + (": " + ", ".join(name(x['key']) for x in ok) if ok else "."),
          f"- Testte net pozitif ayar: {sum(x['te']['R'] > 0 for x in tab)} / {len(tab)}; "
          f"testte brüt (maliyet öncesi) pozitif: {sum(x['te']['Rg'] > 0 for x in tab)} / {len(tab)}.", ""]
    L += ["## Tüm ayarlar (eğitim net R'ye göre)", "",
          "| ayar | eğitim n | eğitim R | test n | test brüt R | test net R | ort R | t | isabet % | "
          + " | ".join(str(y) for y in YRS) + " |",
          "|---|---|---|---|---|---|---|---|---|" + "---|" * len(YRS)]
    for x in tab:
        L.append(f"| {name(x['key'])} | {x['tr']['n']} | {x['tr']['R']:+.1f} | {x['te']['n']} | {x['te']['Rg']:+.1f} | "
                 f"{x['te']['R']:+.1f} | {x['te']['avg']:+.3f} | {x['te']['t']:+.1f} | {x['te']['win']:.0f} | "
                 + " | ".join(f"{x['al']['yr'][y]:+.0f}" for y in YRS) + " |")
    L += ["", f"## Seçilen ayarın coin bazında test sonucu ({name(best['key'])})", "",
          "| coin | n | net R | ort R |", "|---|---|---|---|"]
    for c in COINS:
        s = best["coin"][c]
        L.append(f"| {c} | {s['n']} | {s['R']:+.1f} | {s['avg']:+.3f} |")
    L += ["", "Bilgi amaçlıdır; yatırım tavsiyesi değildir.", ""]
    txt = "\n".join(L)
    REPORT.write_text(txt, encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    main()
