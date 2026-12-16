#!/usr/bin/env python3
"""
btc_new_listing_short_backtest.py — Binance yeni USDⓈ-M perp listelemesi sonrası SHORT, BTC korumalı.
Mekanizma: düşük dolaşım / yüksek FDV, airdrop-VC-piyasa yapıcı satışı, listeleme coşkusunun sönmesi.
Depodaki fiyat/akış/indikatör testlerinden farklı: olay = listeleme takvimi.

ÖN KAYITLI ŞARTNAME (sonuç görülmeden yazıldı):
Olay evreni
  - data.binance.vision futures/um monthly 1d klines klasöründeki tüm USDT perp'ler, delist edilenler dahil.
  - Listeleme günü L = ilk günlük mumun tarihi, 2020-01-01 ile 2026-11-15 arası.
  - Hariç: BTC, ETH, stablecoin perp'leri; daha önce aynı baz varlıkla perp'i olan yeniden adlandırma / yeniden
    listelemeler (1000X / X eşlemesi dahil); ilk 3 günde mum eksik olanlar.
  - Zorunlu uygulama ayrıntıları (şartnameyi değiştirmez, raporda belirtilir):
    * Arşiv 2020-01'de başlıyor: 2019'da listelenmiş perp'lerin ilk mumu 2020-01-01 görünür → ilk mumu tam
      2020-01-01 olanlar olay değil, "önceden var" sayılır.
    * Aynı sembolde aylık dosyalar arasında boşluk varsa ikinci parça yeniden listeleme sayılır (hariç).
    * Baz eşlemesi: USDT/BUSD/USDC perp'lerinin hepsi "önceki perp" kontrolüne girer; 1000/10000/1000000/1M
      önekleri atılır; bilinen ad değişiklikleri elle eşlenir (RENAMES).
Kural
  - L+D günü kapanışında (00:00 UTC) token perp SHORT; korumalı sürümde aynı notional BTCUSDT perp LONG.
  - Çıkış: giriş + H günün kapanışında. Felaket stopu (kapanış bazlı): token kapanışı ≥ giriş × 1.60 → o kapanışta
    iki bacak da kapanır. Gün içi en kötü yükselme ayrıca raporlanır (ve ≥ +%100 = 1x short tasfiyesi sayısı).
  - Token çıkıştan önce delist edilirse son mevcut kapanışta kapanır. Veri sonundan sonraya düşen çıkış son
    kapanışta değerlenir.
Izgara (12): D ∈ {1, 3, 7} × H ∈ {14, 30} × {korumalı, korumasız}. Ana aday korumalı.
  Seçim: eğitimde (giriş 2020–2023) olay bazlı t değeri en yüksek KORUMALI ayar, bir kez.
Maliyet
  - Her bacakta her açılış ve kapanışta taker %0.05 + kayma %0.01 (kapanışta o anki notional üzerinden).
  - Gerçek funding her iki bacakta, arşivdeki gerçek funding zamanlarıyla (8s/4s/1s aralık kendiliğinden).
    Short pozitif funding alır, negatif funding öder; BTC long tersini.
  - Stres: token bacağında kayma %0.10 / değişim.
Bölme: giriş tarihi 2020–2023 eğitim, 2024-01-01 → 2026 sonu test.
Çıta (sonuç görülmeden)
  - Seçilen ayar eğitimde ortalama net > 0.
  - Testte olay başı ortalama net > 0 ve medyan net > 0.
  - Testte t ≥ 2; t = aynı giriş ayındaki olayların ortalaması, aylar üzerinden.
  - 2024, 2025, 2026'nın her birinde ortalama net > 0.  Test olayı ≥ 60.
  - Portföy: 130 USDT, en fazla 8 eşzamanlı pozisyon, her biri (bacak başı) bakiyenin 1/8'i, 1x.
    Test Sharpe ≥ 0.5, yıllık getiri > 0, en büyük düşüş < %30.
  - Stres maliyetle test ortalaması negatifse 'kırılgan'. Ek: en büyük 3 olay çıkarılınca sonuç.

Veri: .cache_hist/listings/ (S3 listeleri + aylık/günlük 1d klines + aylık fundingRate zip'leri);
  BTC bacağı yerel .cache_hist/BTCUSDT_15mv_*.npz (günlüğe çevrilir) + BTCUSDT_funding_*.npz.
  Arşivde henüz aylık dosyası olmayan son günlerin funding'i fapi'den (sadece yerel).
Kullanım: python btc_new_listing_short_backtest.py      Bilgi amaçlıdır; yatırım tavsiyesi değildir.
"""
import csv
import io
import json
import re
import sys
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import numpy as np
import requests

import btc_funding_arb_backtest as fa
import btc_hf_lib as hl
import btc_strategy_gen_slow as gs
import btc_trend_portfolio_backtest as tp

DAY = 86_400_000
S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
DV = "https://data.binance.vision/"
CDIR = gs.CACHE / "listings"
L_FROM = datetime(2020, 1, 1, tzinfo=timezone.utc).timestamp() * 1000 // DAY
L_TO = datetime(2026, 11, 15, tzinfo=timezone.utc).timestamp() * 1000 // DAY
TEST_DAY = datetime(2024, 1, 1, tzinfo=timezone.utc).timestamp() * 1000 // DAY
DS, HS = (1, 3, 7), (14, 30)
STOP = 1.60
LEG = (0.05 + 0.01) / 100
LEG_STRESS = (0.05 + 0.10) / 100
CAPITAL, SLOTS = 130.0, 8
STABLE = {"USDC", "BUSD", "TUSD", "FDUSD", "USDP", "DAI", "USDE", "PYUSD", "USD1", "RLUSD", "EURI", "AEUR", "UST",
          "USDS", "SUSD", "USDD", "XUSD", "BFUSD", "U"}
RENAMES = {"POL": "MATIC", "S": "FTM", "RENDER": "RNDR", "DODOX": "DODO", "A": "EOS", "BTTC": "BTT", "VIC": "TOMO",
           "BEAMX": "MC", "SKY": "MKR", "LUNC": "LUNA"}
QUOTES = ("USDT", "BUSD", "USDC")
YEARS = list(range(2020, 2027))
LAST_MONTH = "2026-11"   # arşivde son tam aylık dosya (16 Aralık 2026)
sess = requests.Session()


def get(url, tries=5):
    for a in range(tries):
        try:
            r = sess.get(url, timeout=30)
            if r.status_code in (200, 404):
                return r
        except requests.RequestException:
            pass
        time.sleep(2 * (a + 1))
    raise RuntimeError(f"erişilemedi: {url}")


def s3_list(prefix, delim=True):
    out, marker = [], ""
    while True:
        r = get(f"{S3}?prefix={prefix}&marker={marker}" + ("&delimiter=/" if delim else ""))
        tag = "Prefix" if delim else "Key"
        items = re.findall(rf"<{tag}>([^<]*)</{tag}>", r.text)
        items = [i for i in items if i != prefix]
        out += items
        if "<IsTruncated>true" not in r.text or not items:
            return out
        m = re.search(r"<NextMarker>([^<]*)", r.text)
        marker = m.group(1) if m else items[-1]


def cached_json(name, fn):
    f = CDIR / name
    if f.exists():
        return json.loads(f.read_text())
    v = fn()
    f.write_text(json.dumps(v))
    return v


def zip_rows(path_rel):
    """data.binance.vision zip → CSV satırları (başlık atılır). Önbellek: .cache_hist/listings/zips/. 404 → []."""
    f = CDIR / "zips" / path_rel.replace("/", "_")
    miss = f.with_suffix(".404")
    if miss.exists():
        return []
    if not f.exists():
        r = get(DV + path_rel)
        if r.status_code == 404:
            miss.write_text("")
            return []
        f.write_bytes(r.content)
    with zipfile.ZipFile(f) as z:
        txt = z.read(z.namelist()[0]).decode()
    rows = list(csv.reader(io.StringIO(txt)))
    return [x for x in rows if x and x[0][:1].isdigit()]


def base_of(sym):
    for q in QUOTES:
        if sym.endswith(q):
            b = sym[:-len(q)]
            b = re.sub(r"^(1000000|100000|10000|1000|1M)(?=[A-Z])", "", b)
            return RENAMES.get(b, b), q
    return None, None


def months_of(sym):
    keys = s3_list(f"data/futures/um/monthly/klines/{sym}/1d/", delim=False)
    return sorted({k[-11:-4] for k in keys if k.endswith(".zip")})


def kl_month(sym, ym):
    return zip_rows(f"data/futures/um/monthly/klines/{sym}/1d/{sym}-1d-{ym}.zip")


def mnext(ym, k=1):
    y, m = int(ym[:4]), int(ym[5:]) + k
    y, m = y + (m - 1) // 12, (m - 1) % 12 + 1
    return f"{y:04d}-{m:02d}"


def ym_of(day):
    return datetime.fromtimestamp(day * 86400, timezone.utc).strftime("%Y-%m")


def universe():
    CDIR.mkdir(parents=True, exist_ok=True)
    (CDIR / "zips").mkdir(exist_ok=True)
    syms = cached_json("symbols.json", lambda: [p.split("/")[-2] for p in s3_list("data/futures/um/monthly/klines/")])
    syms = [s for s in syms if base_of(s)[0]]
    print(f"S3: {len(syms)} USDT/BUSD/USDC perp klasörü", flush=True)
    months = cached_json("months.json", lambda: dict(zip(syms, ThreadPoolExecutor(16).map(months_of, syms))))
    months = {s: m for s, m in months.items() if m}
    # her sembolün ilk ayı → ilk mum günü
    first = {}
    with ThreadPoolExecutor(16) as ex:
        for s, rows in zip(months, ex.map(lambda s: kl_month(s, months[s][0]), months)):
            if rows:
                first[s] = int(rows[0][0]) // DAY
    return months, first


def load_sym(sym, ym_list, day_end):
    rows = []
    for ym in ym_list:
        rows += kl_month(sym, ym)
    d = {int(r[0]) // DAY: (float(r[1]), float(r[2]), float(r[3]), float(r[4])) for r in rows}
    # aylık dosyası olmayan son günler: günlük zip
    if d and max(d) < day_end:
        for day in range(max(d) + 1, day_end + 1):
            ds = datetime.fromtimestamp(day * 86400, timezone.utc).strftime("%Y-%m-%d")
            rr = zip_rows(f"data/futures/um/daily/klines/{sym}/1d/{sym}-1d-{ds}.zip")
            for r in rr:
                d[int(r[0]) // DAY] = (float(r[1]), float(r[2]), float(r[3]), float(r[4]))
    days = np.array(sorted(d), dtype=np.int64)
    a = np.array([d[x] for x in days]) if len(days) else np.zeros((0, 4))
    return days, a[:, 1], a[:, 3]  # gün, yüksek, kapanış


def load_funding(sym, ym_list, t_end, live):
    t, r = [], []
    for ym in ym_list:
        for row in zip_rows(f"data/futures/um/monthly/fundingRate/{sym}/{sym}-fundingRate-{ym}.zip"):
            t.append(int(row[0]))
            r.append(float(row[-1]))
    t_last = max(t) if t else 0
    if live and t_last < t_end - 9 * 3_600_000:  # arşivin bittiği yerden sonrası fapi'den (sadece yerel)
        f = CDIR / f"fapi_funding_{sym}_{t_end}.json"
        if f.exists():
            part = json.loads(f.read_text())
        else:
            try:
                part = hl._get("/fapi/v1/fundingRate", {"symbol": sym, "startTime": t_last + 1, "endTime": t_end,
                                                        "limit": 1000})
            except RuntimeError:
                part = []
            f.write_text(json.dumps(part))
        for x in part:
            t.append(int(x["fundingTime"]))
            r.append(float(x["fundingRate"]))
    o = np.argsort(t)
    return np.array(t, dtype=np.int64)[o], np.array(r)[o]


def btc_leg():
    days, o, c, _ = tp.daily("BTCUSDT")
    ft, fr = fa.fundings("BTCUSDT")
    return days, c, ft, fr


def at(days, c, day):
    """day günü ve öncesindeki son kapanış."""
    i = np.searchsorted(days, day, side="right") - 1
    return c[i] if i >= 0 else np.nan


def event(ev, D, H, btc, hedged, leg_tok):
    """Tek olay → net getiri (short notional'ı başına) + günlük birikimli yol (portföy için)."""
    days, hi, c, ft, fr = ev["days"], ev["hi"], ev["c"], ev["ft"], ev["fr"]
    bd, bc, bft, bfr = btc
    e = ev["L"] + D
    if e > days[-1] or e > ev["end"]:
        return None
    j = np.searchsorted(days, e)
    if j >= len(days) or days[j] != e:
        return None                       # giriş günü mumu yok
    p0, b0 = at(days, c, e), at(bd, bc, e)
    x_plan = e + H
    x = x_plan
    stopped = False
    last_avail = min(days[-1], ev["end"])
    for k in range(1, H + 1):
        dk = e + k
        if dk > last_avail:
            x = last_avail
            break
        j = np.searchsorted(days, dk)
        if j < len(days) and days[j] == dk and c[j] >= p0 * STOP:
            x, stopped = dk, True
            break
    x = max(x, e)
    path_days = np.arange(e, x + 1)
    P = np.array([at(days, c, d) for d in path_days]) / p0
    B = np.array([at(bd, bc, d) for d in path_days]) / b0 if hedged else np.ones(len(path_days))
    m = (days > e) & (days <= x)
    worst = float(hi[m].max() / p0 - 1) if m.any() else 0.0
    # funding: zaman (giriş, çıkış]; notional = önceki kapanıştaki değer
    fund = np.zeros(len(path_days))
    sel = (ft > (e + 1) * DAY) & (ft <= (x + 1) * DAY)
    for t, r in zip(ft[sel], fr[sel]):
        i = int(t // DAY - 1 - e)          # funding anından önceki kapanış günü
        i = min(max(i, 0), len(path_days) - 1)
        fund[min(i + 1, len(path_days) - 1) if t % DAY else i] += r * P[i]      # short alır
    if hedged:
        sel = (bft > (e + 1) * DAY) & (bft <= (x + 1) * DAY)
        for t, r in zip(bft[sel], bfr[sel]):
            i = min(max(int(t // DAY - 1 - e), 0), len(path_days) - 1)
            fund[min(i + 1, len(path_days) - 1) if t % DAY else i] -= r * B[i]  # long öder
    cum = (1 - P) + (B - 1 if hedged else 0) + np.cumsum(fund)
    cum -= leg_tok + (LEG if hedged else 0)                                   # açılış
    exit_cost = leg_tok * P[-1] + (LEG * B[-1] if hedged else 0)
    cum[-1] -= exit_cost
    return dict(sym=ev["sym"], entry=int(e), exit=int(x), net=float(cum[-1]), stopped=stopped, worst=worst,
                tok=float(1 - P[-1]), btc=float(B[-1] - 1), fund=float(fund.sum()), path=cum)


def tstat(x):
    x = np.asarray(x)
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 2 and x.std() > 0 else 0.0


def month_t(res):
    if len(res) < 3:
        return 0.0, 0
    mo = {}
    for r in res:
        mo.setdefault(ym_of(r["entry"]), []).append(r["net"])
    v = [np.mean(a) for a in mo.values()]
    return tstat(v), len(v)


def yr(day):
    return datetime.fromtimestamp(day * 86400, timezone.utc).year


def portfolio(res, d_from, d_to):
    """130 USDT, ≤ 8 eşzamanlı, her pozisyon (bacak başı) bakiyenin 1/8'i. Kapanışlarla günlük değerleme."""
    res = sorted([r for r in res if d_from <= r["entry"] <= d_to], key=lambda r: (r["entry"], r["sym"]))
    by_entry = {}
    for r in res:
        by_entry.setdefault(r["entry"], []).append(r)
    cash, open_, eq, skipped, taken = CAPITAL, [], [], 0, 0
    for d in range(d_from, d_to + 1):
        val = 0.0
        still = []
        for (r, N) in open_:
            k = d - r["entry"]
            if d >= r["exit"]:
                cash += N * r["path"][-1]
            else:
                still.append((r, N))
                val += N * r["path"][k]
        open_ = still
        E = cash + val
        for r in by_entry.get(d, []):
            if len(open_) >= SLOTS or E <= 0:
                skipped += 1
                continue
            N = E / SLOTS
            taken += 1
            if r["exit"] <= d:
                cash += N * r["path"][-1]
            else:
                open_.append((r, N))
                val += N * r["path"][0]
        eq.append(cash + val)
    eq = np.array(eq)
    rets = np.diff(np.r_[CAPITAL, eq]) / np.r_[CAPITAL, eq[:-1]]
    st = tp.stats(rets, np.arange(d_from, d_to + 1))
    st.update(final=float(eq[-1]), taken=taken, skipped=skipped)
    return st


def summarize(res):
    tr = [r for r in res if r["entry"] < TEST_DAY]
    te = [r for r in res if r["entry"] >= TEST_DAY]
    f = lambda a: (len(a), float(np.mean([r["net"] for r in a])) if a else 0.0,
                   float(np.median([r["net"] for r in a])) if a else 0.0, tstat([r["net"] for r in a]) if a else 0.0)
    yrs = {}
    for y in YEARS:
        a = [r["net"] for r in res if yr(r["entry"]) == y]
        yrs[y] = (len(a), float(np.mean(a)) if a else float("nan"))
    return dict(tr=f(tr), te=f(te), te_mt=month_t(te), tr_mt=month_t(tr), yrs=yrs)


def analyze(events, btc, end_day, label):
    print(f"\n################ {label}: {len(events)} olay ################")
    grid = {}
    for hedged in (True, False):
        for D in DS:
            for H in HS:
                res = [r for r in (event(e, D, H, btc, hedged, LEG) for e in events) if r]
                st = [r for r in (event(e, D, H, btc, hedged, LEG_STRESS) for e in events) if r]
                grid[(D, H, hedged)] = (res, st)

    print("\n=== Izgara (net = short notional'ı başına, maliyet + funding dahil) ===")
    print(f"{'ayar':<16}{'eğ n':>6}{'eğ ort':>9}{'eğ med':>9}{'eğ t':>7} | {'test n':>6}{'ort':>9}{'med':>9}"
          f"{'t(olay)':>8}{'t(ay)':>7} | {'2024':>8}{'2025':>8}{'2026':>8} | {'stres':>8}{'stop%':>6}")
    rows = {}
    for k, (res, st) in grid.items():
        s, ss = summarize(res), summarize(st)
        rows[k] = (s, ss)
        D, H, hg = k
        y = s["yrs"]
        print(f"{'K' if hg else 'Y'} D{D} H{H:<9}{s['tr'][0]:>6}{s['tr'][1]:>+9.2%}{s['tr'][2]:>+9.2%}{s['tr'][3]:>7.2f} | "
              f"{s['te'][0]:>6}{s['te'][1]:>+9.2%}{s['te'][2]:>+9.2%}{s['te'][3]:>8.2f}{s['te_mt'][0]:>7.2f} | "
              f"{y[2024][1]:>+8.2%}{y[2025][1]:>+8.2%}{y[2026][1]:>+8.2%} | {ss['te'][1]:>+8.2%}"
              f"{np.mean([r['stopped'] for r in res if r['entry'] >= TEST_DAY]):>6.1%}")
    print("(K = korumalı, Y = korumasız)")

    sel = max([k for k in grid if k[2]], key=lambda k: rows[k][0]["tr"][3])
    res, st = grid[sel]
    s, ss = rows[sel]
    print(f"\n=== Seçilen (eğitim olay t en yüksek korumalı): D={sel[0]} H={sel[1]} ===")
    print("Yıl yıl (giriş yılı): " + ", ".join(f"{y}: n={n} ort {m:+.2%}" for y, (n, m) in s["yrs"].items() if n))
    te = sorted([r for r in res if r["entry"] >= TEST_DAY], key=lambda r: -r["net"])
    tr = [r for r in res if r["entry"] < TEST_DAY]
    for nm, a in (("eğitim", tr), ("test", te)):
        if not a:
            continue
        n = np.array([r["net"] for r in a])
        print(f"{nm}: n={len(a)} ort {n.mean():+.2%} med {np.median(n):+.2%} kazanan %{(n > 0).mean() * 100:.0f} | "
              f"token bacağı ort {np.mean([r['tok'] for r in a]):+.2%}, BTC bacağı {np.mean([r['btc'] for r in a]):+.2%}, "
              f"funding {np.mean([r['fund'] for r in a]):+.2%} | stop %{np.mean([r['stopped'] for r in a]) * 100:.1f}, "
              f"gün içi en kötü yükselme medyan {np.median([r['worst'] for r in a]):+.1%}, maks "
              f"{max(r['worst'] for r in a):+.0%}, ≥+%100 (1x tasfiye) {sum(r['worst'] >= 1 for r in a)}")
    top3 = te[3:]
    n3 = np.array([r["net"] for r in top3])
    print(f"Test en büyük 3 olay çıkınca: n={len(n3)} ort {n3.mean():+.2%} med {np.median(n3):+.2%} t(olay) {tstat(n3):.2f} "
          f"t(ay) {month_t(top3)[0]:.2f}   (çıkanlar: " + ", ".join(f"{r['sym']} {r['net']:+.0%}" for r in te[:3]) + ")")
    print("Testte en kötü 5: " + ", ".join(f"{r['sym']} {r['net']:+.0%}" for r in te[-5:]))
    pf_te = portfolio(res, int(TEST_DAY), end_day)
    pf_tr = portfolio(res, int(L_FROM), int(TEST_DAY) - 1)
    pf_te_s = portfolio(st, int(TEST_DAY), end_day)
    for nm, p in (("eğitim 2020-23", pf_tr), ("test 2024-26", pf_te), ("test stres", pf_te_s)):
        print(f"Portföy {nm}: son {p['final']:.1f} USDT, yıllık {p['cagr']:+.1%}, Sharpe {p['sharpe']:.2f}, "
              f"düşüş %{p['dd'] * 100:.0f}, açılan {p['taken']}, yer yok {p['skipped']}, yıllar "
              + ", ".join(f"{y}: {v:+.0%}" for y, v in p["years"].items()))

    chk = {
        "eğitim ort > 0": s["tr"][1] > 0,
        "test ort > 0": s["te"][1] > 0,
        "test medyan > 0": s["te"][2] > 0,
        "test t(ay) ≥ 2": s["te_mt"][0] >= 2,
        "2024 > 0": s["yrs"][2024][1] > 0,
        "2025 > 0": s["yrs"][2025][1] > 0,
        "2026 > 0": s["yrs"][2026][1] > 0,
        "test olay ≥ 60": s["te"][0] >= 60,
        "portföy Sharpe ≥ 0.5": pf_te["sharpe"] >= 0.5,
        "portföy yıllık > 0": pf_te["cagr"] > 0,
        "portföy düşüş < %30": pf_te["dd"] < 0.30,
    }
    print("\n=== Çıta ===")
    for k, v in chk.items():
        print(f"  [{'+' if v else '-'}] {k}")
    print(f"  Stres test ort {ss['te'][1]:+.2%} → {'KIRILGAN' if ss['te'][1] < 0 else 'kırılgan değil'}")
    print(f"SONUÇ: {'ÇITAYI GEÇTİ' if all(chk.values()) else 'çıtayı GEÇMEDİ'} ({sum(chk.values())}/{len(chk)})")


def non_coin():
    """fapi exchangeInfo (yerel) → underlyingType COIN olmayan veya TradFi alt türlü semboller. Delist edilenler listede yok."""
    f = CDIR / "exchangeInfo.json"
    if not f.exists():
        f.write_text(json.dumps(hl._get("/fapi/v1/exchangeInfo", {})))
    info = json.loads(f.read_text())
    return {x["symbol"] for x in info["symbols"]
            if x.get("underlyingType") != "COIN" or "TradFi" in (x.get("underlyingSubType") or [])}


def main():
    months, first = universe()
    bd, bc, bft, bfr = btc_leg()
    end_day = int(bd[-1])
    print(f"BTC bacağı veri sonu: {datetime.fromtimestamp(end_day * 86400, timezone.utc):%Y-%m-%d}", flush=True)

    # baz → en erken ilk gün (tüm quote'lar)
    base_first = {}
    for s, f in first.items():
        b = base_of(s)[0]
        base_first.setdefault(b, []).append((f, s))
    excl = {"pre2020": 0, "btc_eth": 0, "stable": 0, "prior_base": 0, "relist_gap": 0, "late": 0, "missing3": 0}
    cands = []
    for s, f in sorted(first.items()):
        b, q = base_of(s)
        if q != "USDT":
            continue
        if f <= L_FROM:
            excl["pre2020"] += 1
            continue
        if f > L_TO:
            excl["late"] += 1
            continue
        if b in ("BTC", "ETH"):
            excl["btc_eth"] += 1
            continue
        if b in STABLE:
            excl["stable"] += 1
            continue
        if any(f2 < f for f2, s2 in base_first[b] if s2 != s):
            excl["prior_base"] += 1
            continue
        cands.append(s)
    # aynı sembolde aylık boşluk → ikinci parça yeniden listeleme (sadece ilk parça kullanılır)
    events = []
    need = (max(DS) + max(HS) + 2)

    def build(s):
        ms = months[s]
        seg = [ms[0]]
        for m in ms[1:]:
            if m == mnext(seg[-1]):
                seg.append(m)
            else:
                break
        L = first[s]
        win = [m for m in seg if m <= ym_of(L + need)]
        # canlı sembol (aylık dosyaları son aya kadar kesintisiz) ve pencere arşiv sonunu aşıyorsa günlük zip / fapi
        live = len(seg) == len(ms) and win[-1] == ms[-1] and ms[-1] >= LAST_MONTH
        days, hi, c = load_sym(s, win, min(end_day, L + need) if live else 0)
        ft, fr = load_funding(s, win, (min(end_day, L + need) + 1) * DAY, live)
        seg_end = int(days[-1]) if len(days) else L
        return dict(sym=s, L=L, days=days, hi=hi, c=c, ft=ft, fr=fr, end=min(seg_end, end_day),
                    gap=len(seg) < len(ms))

    with ThreadPoolExecutor(12) as ex:
        built = list(ex.map(build, cands))
    for ev in built:
        if not len(ev["days"]) or not all(np.isin([ev["L"], ev["L"] + 1, ev["L"] + 2], ev["days"])):
            excl["missing3"] += 1
            continue
        if ev["gap"]:
            excl["relist_gap"] += 1    # bilgi: ilk parça yine olay; boşluk sonrası parça kullanılmadı
        events.append(ev)
    n_tr = sum(e["L"] + 1 < TEST_DAY for e in events)
    print(f"Olay adayı: {len(events)} (eğitim ~{n_tr}, test ~{len(events) - n_tr}); hariç: {excl}", flush=True)
    print("Yıllara göre listeleme:", {y: sum(yr(e["L"]) == y for e in events) for y in YEARS})

    btc = (bd, bc, bft, bfr)
    analyze(events, btc, end_day, "TÜM USDT PERP'LER (ön kayıtlı şartname)")
    # Ek (şartname dışı, bilgi): 2025-26'da eklenen hisse/emtia/FX/endeks perp'leri arz mekanizmasına uymuyor.
    tradfi = non_coin()
    crypto = [e for e in events if e["sym"] not in tradfi]
    analyze(crypto, btc, end_day, f"EK: YALNIZ KRİPTO (exchangeInfo underlyingType=COIN; {len(events) - len(crypto)} TradFi/endeks çıkarıldı)")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
