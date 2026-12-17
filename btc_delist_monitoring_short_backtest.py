#!/usr/bin/env python3
"""
btc_delist_monitoring_short_backtest.py — Binance delist / izleme etiketi (Monitoring Tag) duyurusu sonrası SHORT.
Olay güdümlü: borsanın kurumsal kararı zorunlu satıcı yaratır, yavaş tepki veren spot tutucular sonradan da satar mı?
Asıl soru: hareket ilk dakikalarda mı bitiyor, yoksa T+5 dk → T+24 s arası da negatif mi?

ÖN KAYITLI ŞARTNAME (sonuç görülmeden sabit)
Olaylar (Binance CMS duyuruları, releaseDate ms = T):
  (i)   'Binance Will Delist ...' (spot delist; catalog 161, 2022-02'den itibaren — uç nokta daha eskisini vermiyor;
        2020–2021 boşluğu catalog 49 'Latest Binance News' içindeki aynı başlıklı duyurularla dolduruldu).
  (ii)  Başlığında 'Monitoring Tag' geçen EKLEME duyuruları ('Extend the Monitoring Tag to (Include) ...'),
        2023-08'den itibaren (catalog 49). Etiket kaldırma, Seed Tag kaldırma kısmı hariç.
  (iii) 'Binance Futures Will Delist ... Perpetual' (USDⓈ-M ...USDT kontratları; COIN-M ve BUSD kontratları hariç,
        çünkü tokenin USDT perp'i işlemde kalıyor). Başlıkta sembol yoksa ('Multiple') duyuru gövdesindeki
        ...USDT sembolleri. Ayrı tür olarak raporlanır.
  Hariç: etiket kaldırma, sadece marjin / kaldıraç / opsiyon / P2P / Alpha duyuruları.
  Duyurudaki her token, T anında aktif USDT perp'i varsa (TOKENUSDT, yoksa 1000TOKENUSDT; T'den önceki 1m mum
  arşivde var) ayrı olaydır. Aynı tokenin 7 gün içinde tekrarlanan duyurusu tek olay (ilki) sayılır.
Giriş: T'den sonra başlayan gecikme. (5.) tam 1m mumun kapanışında token perp SHORT. Korumalı sürümde aynı notional
  BTCUSDT LONG (aynı mumun kapanışı).
Çıkış: T + H anındaki 1m kapanış.
  Perp T+H'den önce kapanıyorsa (son hareketli mum; arşiv kapanıştan sonra düz o=h=l=c mumlarla sürüyor, ≥6 s düz/eksik
  = kapandı — ilk çalıştırmadan sonra eklenen uygulama ayrıntısı) kapanıştan 1 saat önceki 1m kapanışında çıkılır
  (bu an girişten önceyse olay işlenemez, sayılır).
  Felaket stopu: girişten sonraki ilk saat-sonu 1m kapanışından itibaren, saatlik kapanış ≥ giriş × 1.30 ise o
  kapanışta çıkılır (stop ve süre aynı anda → stop).
  Veri sonu (arşivdeki son gün) T+H'den önceyse pozisyon son kapanışta değerlenir.
Ana ayar (önceden sabit, eğitimde seçilmez): gecikme 5 dk, H = 24 s, BTC korumalı, olay türleri birleşik.
İkincil ızgara (6 ayar, sadece rapor): gecikme {5, 60} dk × H {24 s, 72 s, 7 g}, hepsi korumalı.
Maliyet: her bacak her değişimde taker %0.05 + kayma %0.01; gerçek funding (short alır/öder, BTC long öder/alır).
  Stres: token bacağında kayma %0.15/değişim.
Bölme: T 2020–2023 eğitim, 2024-01 → 2026 sonu test. Eğitimde olay < 15 ise eğitim bilgi amaçlıdır.
Teşhis: olay başına [T, T+5 dk] (T öncesi son kapanıştan) ve [T+5 dk, T+24 s] token getirileri (ham ve BTC'ye göre).
Çıta (sonuç görülmeden, ana ayar, test):
  1 olay başı ortalama net > 0 ve medyan net > 0
  2 t ≥ 2 (aynı duyurudaki tokenlar ortalanır, t duyurular üzerinden)
  3 2024, 2025, 2026'nın her birinde ortalama net > 0
  4 test olay sayısı ≥ 25
  5 portföy: 130 USDT, olay başı (token bacağı notional'ı) gerçekleşmiş bakiyenin 1/5'i, en fazla 5 eşzamanlı;
    testte yıllık getiri > 0 ve saatlik piyasa değerli en büyük düşüş < %25
  6 en büyük tek olay (en kârlı) çıkarılınca ortalama > 0
  Stres maliyetle ortalama negatifse 'kırılgan' etiketi.

Sonradan eklenen teşhis (çıtaya girmez): kontrol = aynı token, T−28 gün, aynı kurallar.
Veri: duyurular www.binance.com bapi cms (btc_market.py'deki uç nokta, sayfalanarak) → .cache_hist/announcements.json;
  fiyat data.binance.vision futures/um daily 1m klines (T−1 g … T+8 g), funding futures/um monthly fundingRate
  (arşivde olmayan son ay için fapi). Önbellek .cache_hist/delist/.
Kullanım: python btc_delist_monitoring_short_backtest.py [--refresh]   Çıktı: ekrana ve docs/DELIST_MONITORING_SHORT_TESTI.md
Bilgi amaçlıdır; yatırım tavsiyesi değildir.
"""
import io
import json
import re
import sys
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta

import numpy as np
import requests

import btc_hf_lib as hl
import btc_strategy_gen_slow as gs

REPORT = gs.BASE_DIR / "docs" / "DELIST_MONITORING_SHORT_TESTI.md"
ANN_FILE = gs.CACHE / "announcements.json"
DC = gs.CACHE / "delist"
ANN = "https://www.binance.com/bapi/composite/v1/public/cms/article/list/query?type=1&catalogId={}&pageNo={}&pageSize=50"
ANN_BODY = "https://www.binance.com/bapi/composite/v1/public/cms/article/detail/query?articleCode={}"
ARC = "https://data.binance.vision/data/futures/um"
H_ = {"User-Agent": "coin-watch/2.0", "Accept": "application/json"}
MIN, HOUR, DAY = 60_000, 3_600_000, 86_400_000
TEST_FROM = gs.TEST_FROM
LEG = (0.05 + 0.01) / 100
LEG_STRESS = (0.05 + 0.15) / 100
STOP = 1.30
DEDUP = 7 * DAY
MAIN = (5, 24)
GRID = [(d, h) for d in (5, 60) for h in (24, 72, 168)]
YEARS = list(range(2020, 2027))
TYPES = {"i": "spot delist", "ii": "izleme etiketi", "iii": "futures delist"}
BAL, SLOTS = 130.0, 5
MON_FROM = int(datetime(2023, 8, 1, tzinfo=timezone.utc).timestamp() * 1000)


def utc(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc)


def http(url, tries=6):
    for k in range(tries):
        try:
            r = requests.get(url, headers=H_, timeout=30)
            if r.status_code == 404:
                return None
            if r.status_code == 200:
                return r
        except requests.RequestException:
            pass
        time.sleep(min(20 * (k + 1), 90))
    raise RuntimeError(f"erişilemedi: {url[:100]}")


# ------------------------------------------------------------------ duyurular
def fetch_catalog(cat):
    arts, p = [], 1
    while True:
        d = http(ANN.format(cat, p)).json()
        cs = d["data"]["catalogs"]
        if not cs or not cs[0]["articles"]:
            return arts
        arts += [dict(id=a["id"], code=a["code"], title=a["title"], T=a["releaseDate"], cat=cat) for a in cs[0]["articles"]]
        p += 1
        time.sleep(1.5)


def announcements(refresh=False):
    if ANN_FILE.exists() and not refresh:
        return json.loads(ANN_FILE.read_text(encoding="utf-8"))
    arts = {}
    for cat in (161, 49):
        for a in fetch_catalog(cat):
            if is_relevant(a["title"]):
                arts.setdefault(a["id"], a)
    for a in arts.values():         # başlıkta sembol olmayan futures delist duyurularının gövdesi
        if classify(a["title"]) == "iii" and "ultiple" in a["title"]:
            body = http(ANN_BODY.format(a["code"])).json()["data"]["body"]
            a["body_syms"] = sorted(set(re.findall(r"\b([0-9A-Z]{2,})USDT\b", body)))
            time.sleep(1.5)
    out = sorted(arts.values(), key=lambda a: a["T"])
    ANN_FILE.write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
    return out


SKIP = re.compile(r"Margin|Options|P2P|Alpha|Loan|Trading Pairs|Stablecoin|Fiat", re.I)


def classify(t):
    if t.startswith("Binance Futures Will Delist") and "Perpetual" in t:
        return "iii"
    if t.startswith("Binance Will Delist"):
        if "USDⓈ-M Futures" in t:            # 2022-11 FTT: marjin + vadeli kontrat delisti
            return "iii"
        return None if SKIP.search(t) else "i"
    if "Monitoring Tag to" in t and ("Extend" in t or "Include" in t):
        return "ii"
    return None


def is_relevant(t):
    return classify(t) is not None


STOPW = {"USDT", "USD", "BUSD", "USDC", "COIN", "M", "USDⓈ", "MARGINED"}


def tokens(a):
    """Duyurudan (tür, token listesi). Futures için 'SEMBOLUSDT' → token; 1000 ön eki korunur (sembol çözümünde)."""
    t, typ = a["title"], classify(a["title"])
    if typ == "i":
        m = re.match(r"Binance Will Delist (.+?)(?: on \d{4}-\d{2}-\d{2}| and Support.*)?$", t)
        part = m.group(1) if m else ""
        return typ, [x for x in re.split(r",\s*|\s+and\s+|\s*&\s*", part) if re.fullmatch(r"[0-9A-Z]{1,12}", x)]
    if typ == "ii":
        m = re.search(r"Monitoring Tag to (?:Include )?(.+?)(?:,? and Remove|, Remove| on \d{4}-\d{2}-\d{2}|$)", t)
        part = m.group(1) if m else ""
        return typ, [x for x in re.split(r",\s*|\s+and\s+|\s*&\s*", part) if re.fullmatch(r"[0-9A-Z]{1,12}", x)]
    # iii
    if "body_syms" in a:
        return typ, list(a["body_syms"])
    syms = re.findall(r"\b([0-9A-Z]{2,})USDT\b", t)
    if syms:
        return typ, syms
    if "FTT" in t and t.startswith("Binance Will Delist"):
        return typ, ["FTT"]
    if "COIN-M" in t or "Coin-Margined" in t or "BUSD" in t:
        return typ, []
    if "USDT-Margined" in t or "USDⓈ-M" in t:
        words = re.findall(r"\b[0-9A-Z]{2,}\b", t.replace("USDT-Margined", ""))
        return typ, [w for w in words if w not in STOPW and not w.isdigit()]
    return typ, []


# ------------------------------------------------------------------ fiyat / funding
def day_klines(sym, day):
    """data.binance.vision 1m günlük dosyası → (n, 5) [t, o, h, l, c]; yoksa boş dizi (önbellekli)."""
    DC.mkdir(parents=True, exist_ok=True)
    f = DC / f"{sym}-{day}.npy"
    if f.exists():
        return np.load(f)
    r = http(f"{ARC}/daily/klines/{sym}/1m/{sym}-1m-{day}.zip")
    if r is None:
        a = np.zeros((0, 5))
        if datetime.fromisoformat(day).replace(tzinfo=timezone.utc) < datetime.now(timezone.utc) - timedelta(days=3):
            np.save(f, a)
        return a
    z = zipfile.ZipFile(io.BytesIO(r.content))
    rows = [ln.split(",") for ln in z.read(z.namelist()[0]).decode().splitlines() if ln and ln[0].isdigit()]
    a = np.array([[float(x[0]), float(x[1]), float(x[2]), float(x[3]), float(x[4])] for x in rows])
    np.save(f, a)
    return a


def window(sym, T, pool=None, ndays=10):
    d0 = utc(T - DAY).date()
    days = [(d0 + timedelta(days=k)).isoformat() for k in range(ndays)]
    parts = list(pool.map(lambda d: day_klines(sym, d), days)) if pool else [day_klines(sym, d) for d in days]
    a = np.concatenate([p for p in parts if len(p)] or [np.zeros((0, 5))])
    return a[np.argsort(a[:, 0])] if len(a) else a


_fund = {}


def funding(sym, t0, t1):
    """(fundingTime, rate) dizileri, [t0, t1] arası; monthly arşiv, olmayan ay için fapi."""
    out = []
    m = utc(t0).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    while m.timestamp() * 1000 <= t1:
        key = (sym, m.strftime("%Y-%m"))
        if key not in _fund:
            f = DC / f"F_{sym}-{key[1]}.npy"
            if f.exists():
                _fund[key] = np.load(f)
            else:
                r = http(f"{ARC}/monthly/fundingRate/{sym}/{sym}-fundingRate-{key[1]}.zip")
                if r is not None:
                    z = zipfile.ZipFile(io.BytesIO(r.content))
                    rows = [ln.split(",") for ln in z.read(z.namelist()[0]).decode().splitlines() if ln and ln[0].isdigit()]
                    a = np.array([[float(x[0]), float(x[2])] for x in rows]).reshape(-1, 2)
                    np.save(f, a)
                else:
                    s = int(m.timestamp() * 1000)
                    e = int((m + timedelta(days=32)).replace(day=1).timestamp() * 1000) - 1
                    try:
                        part = hl._get("/fapi/v1/fundingRate", {"symbol": sym, "startTime": s, "endTime": e, "limit": 1000})
                    except RuntimeError:
                        part = []
                    a = np.array([[float(x["fundingTime"]), float(x["fundingRate"])] for x in part]).reshape(-1, 2)
                _fund[key] = a
        out.append(_fund[key])
        m = (m + timedelta(days=32)).replace(day=1)
    a = np.concatenate(out) if out else np.zeros((0, 2))
    return a[(a[:, 0] >= t0) & (a[:, 0] <= t1)] if len(a) else a


# ------------------------------------------------------------------ olaylar
def build_events(arts, pool):
    raw = []
    for a in arts:
        typ, toks = tokens(a)
        if typ is None or (typ == "ii" and a["T"] < MON_FROM):
            continue
        for tk in dict.fromkeys(toks):
            raw.append((a["T"], a["id"], typ, tk, a["title"]))
    raw.sort()
    last, evs, dropped = {}, [], {"tekrar": 0, "perp yok": 0}
    for T, aid, typ, tk, title in raw:
        base = re.sub(r"^1000+", "", tk)
        if base in last and T - last[base] < DEDUP:
            dropped["tekrar"] += 1
            continue
        pre = (T // MIN) * MIN - MIN        # T öncesi kapanan son mumun açılışı
        sym = None
        for cand in ([tk + "USDT"] if tk.startswith("1000") else [tk + "USDT", "1000" + tk + "USDT"]):
            a = day_klines(cand, utc(pre).date().isoformat())
            if len(a) and np.any(a[:, 0] == pre):
                sym = cand
                break
        if sym is None:
            dropped["perp yok"] += 1
            continue
        last[base] = T
        evs.append(dict(T=T, aid=aid, typ=typ, tok=base, sym=sym, title=title))
    for e in evs:
        e["k"] = window(e["sym"], e["T"], pool)
        e["wend"] = (utc(e["T"] - DAY).date() - datetime(1970, 1, 1).date()).days * DAY + 10 * DAY
        e["b"] = window("BTCUSDT", e["T"], pool)
        e["f"] = funding(e["sym"], e["T"] - DAY, e["T"] + 8 * DAY)
        e["bf"] = funding("BTCUSDT", e["T"] - DAY, e["T"] + 8 * DAY)
    return evs, dropped


def perp_close(k, data_end, win_end):
    """Delist edilen perp'in arşivi kapanıştan sonra düz mumlarla (o=h=l=c) sürüyor ya da bitiyor.
    Son hareketli mumun kapanışından sonra ≥ 6 saat düz/eksik veri varsa (veri sonundan önce) → kapanış zamanı."""
    mv = np.flatnonzero(k[:, 2] > k[:, 3])
    last = k[mv[-1], 0] + MIN if len(mv) else k[0, 0]
    end = min(k[-1, 0] + MIN, data_end)
    if last + 6 * HOUR <= end or (k[-1, 0] + MIN < min(win_end, data_end) - 6 * HOUR):
        return last
    return 1 << 62


CTRL_SHIFT = 28 * DAY


def build_controls(evs, pool):
    """Kontrol: aynı token, duyurudan 28 gün önce (aynı gün/saat), aynı kurallar. Tokene özgü genel düşüş
    eğilimini duyuru etkisinden ayırmak için (sonradan eklenen teşhis; çıtaya girmez)."""
    out = []
    for e in evs:
        T = e["T"] - CTRL_SHIFT
        k = window(e["sym"], T, pool, ndays=3)
        pre = (T // MIN) * MIN - MIN
        if not len(k) or not np.any(k[:, 0] == pre):
            continue
        b = window("BTCUSDT", T, pool, ndays=3)
        wend = (utc(T - DAY).date() - datetime(1970, 1, 1).date()).days * DAY + 3 * DAY
        out.append(dict(e, T=T, k=k, b=b, wend=wend))
    return out


def close_at(a, tm):
    """Kapanış zamanı ≤ tm olan son 1m mumun (indeks, kapanış)."""
    i = np.searchsorted(a[:, 0] + MIN, tm, side="right") - 1
    return (int(i), a[i, 4]) if i >= 0 else (None, None)


def simulate(e, delay, H, hedge=True, stress=False, data_end=None):
    k, b = e["k"], e["b"]
    T = e["T"]
    t_in = (-(-T // MIN)) * MIN + delay * MIN              # gecikme. tam mumun kapanış zamanı
    i_in, p_in = close_at(k, t_in)
    j_in, b_in = close_at(b, t_in)
    if i_in is None or k[i_in, 0] + MIN != t_in or j_in is None:
        return None
    t_out = T + H * HOUR
    perp_end = perp_close(k, data_end, e["wend"])
    note = ""
    if perp_end < t_out:                                    # perp kapanıyor
        t_out = perp_end - HOUR
        note = "perp kapandı"
        if t_out <= t_in:
            return "kapanış"
    elif data_end < t_out:
        t_out = data_end
        note = "veri sonu"
    # saatlik felaket stopu
    seg = k[(k[:, 0] + MIN > t_in) & (k[:, 0] + MIN <= t_out)]
    hourly = seg[(seg[:, 0] + MIN) % HOUR == 0]
    hit = np.flatnonzero(hourly[:, 4] >= p_in * STOP)
    if len(hit):
        t_out, note = hourly[hit[0], 0] + MIN, "stop"
    i_out, p_out = close_at(k, t_out)
    j_out, b_out = close_at(b, t_out)
    leg = LEG_STRESS if stress else LEG
    fr = e["f"]
    f_tok = fr[(fr[:, 0] > t_in) & (fr[:, 0] <= t_out), 1].sum() if len(fr) else 0.0
    tok = -(p_out / p_in - 1) + f_tok - 2 * leg            # short: funding > 0 ise alır
    btc = 0.0
    if hedge:
        bf = e["bf"]
        f_b = bf[(bf[:, 0] > t_in) & (bf[:, 0] <= t_out), 1].sum() if len(bf) else 0.0
        btc = (b_out / b_in - 1) - f_b - 2 * LEG
    # saatlik piyasa değeri yolu (portföy düşüşü için; giriş maliyeti dahil, funding çıkışta)
    hs = hourly[hourly[:, 0] + MIN < t_out]
    mt = hs[:, 0] + MIN
    path = -(hs[:, 4] / p_in - 1) - leg
    if hedge:
        bi = np.searchsorted(b[:, 0] + MIN, mt, side="right") - 1
        path = path + (b[np.clip(bi, 0, None), 4] / b_in - 1) - LEG
    return dict(net=tok + btc, tok=tok, btc=btc, t_in=t_in, t_out=t_out, note=note,
                mt=np.r_[mt, t_out], path=np.r_[path, tok + btc])


def diagnostics(e):
    """[T, T+5dk] ve [T+5dk, T+24s] token getirileri (ham ve BTC farkı)."""
    k, b, T = e["k"], e["b"], e["T"]
    pre = (T // MIN) * MIN
    t5 = (-(-T // MIN)) * MIN + 5 * MIN
    out = []
    for a in (k, b):
        _, p0 = close_at(a, pre)
        _, p5 = close_at(a, t5)
        _, p24 = close_at(a, min(T + 24 * HOUR, a[-1, 0] + MIN))
        out.append((p5 / p0 - 1, p24 / p5 - 1))
    (k1, k2), (b1, b2) = out
    return k1, k2, k1 - b1, k2 - b2


# ------------------------------------------------------------------ istatistik
def year(ms):
    return utc(ms).year


def tstat_ann(res):
    by = {}
    for r in res:
        by.setdefault(r["aid"], []).append(r["net"])
    x = np.array([np.mean(v) for v in by.values()])
    if len(x) < 2 or x.std(ddof=1) == 0:
        return 0.0, len(x)
    return float(x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))), len(x)


def summ(res):
    if not res:
        return dict(n=0, mean=0, med=0, t=0, na=0, win=0, sum=0)
    x = np.array([r["net"] for r in res])
    t, na = tstat_ann(res)
    return dict(n=len(x), mean=float(x.mean()), med=float(np.median(x)), t=t, na=na, win=float((x > 0).mean()),
                sum=float(x.sum()))


def portfolio(res, t0, t1):
    """130 USDT, olay başı gerçekleşmiş bakiyenin 1/5'i (token bacağı notional'ı), en fazla 5 eşzamanlı.
    Saatlik piyasa değerli özsermaye → yıllık getiri, en büyük düşüş."""
    res = sorted(res, key=lambda r: r["t_in"])
    cash, open_, taken, skipped = BAL, [], [], 0
    for r in res:
        for o in [o for o in open_ if o["t_out"] <= r["t_in"]]:
            cash += o["size"] * o["net"]
            open_.remove(o)
        if len(open_) >= SLOTS or cash <= 0:
            skipped += 1
            continue
        o = dict(r, size=cash / SLOTS)
        open_.append(o)
        taken.append(o)
    grid = np.arange((t0 // HOUR) * HOUR, t1 + HOUR, HOUR)
    eq = np.full(len(grid), BAL)
    for o in sorted(taken, key=lambda o: o["t_out"]):
        a = np.searchsorted(grid, o["t_in"])
        z = np.searchsorted(grid, o["t_out"])
        if z > a:
            idx = np.searchsorted(o["mt"], grid[a:z], side="right") - 1
            eq[a:z] += o["size"] * np.where(idx >= 0, o["path"][np.clip(idx, 0, None)], 0.0)
        eq[z:] += o["size"] * o["net"]
    years = (t1 - t0) / (365.25 * DAY)
    cagr = (eq[-1] / BAL) ** (1 / years) - 1 if eq[-1] > 0 else -1.0
    peak = np.maximum.accumulate(eq)
    dd = float(np.max(1 - eq / peak))
    return dict(final=float(eq[-1]), cagr=float(cagr), dd=dd, n=len(taken), skipped=skipped)


# ------------------------------------------------------------------ ana
def main():
    refresh = "--refresh" in sys.argv
    t0 = time.time()
    arts = announcements(refresh)
    print(f"duyuru: {len(arts)} ilgili, en eski {utc(arts[0]['T']):%Y-%m-%d}, en yeni {utc(arts[-1]['T']):%Y-%m-%d}")
    with ThreadPoolExecutor(12) as pool:
        evs, dropped = build_events(arts, pool)
    data_end = int(max(e["b"][-1, 0] for e in evs) + MIN)
    print(f"olay: {len(evs)} (düşen: {dropped}), veri sonu {utc(data_end):%Y-%m-%d %H:%M}, {time.time() - t0:.0f} sn")

    def run(delay, H, hedge=True, stress=False):
        res, nok = [], 0
        for e in evs:
            r = simulate(e, delay, H, hedge, stress, data_end)
            if not isinstance(r, dict):
                nok += 1
                continue
            res.append(dict(r, T=e["T"], aid=e["aid"], typ=e["typ"], tok=e["tok"], sym=e["sym"]))
        return res, nok

    tr = lambda res: [r for r in res if r["T"] < TEST_FROM]
    te = lambda res: [r for r in res if r["T"] >= TEST_FROM]
    L = []
    p = lambda s="": (print(s), L.append(s))
    p("# Delist / izleme etiketi duyurusu sonrası SHORT — backtest")
    p()
    p(f"Çalıştırma: {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC. Duyurular: {len(arts)} ilgili duyuru "
      f"({utc(arts[0]['T']):%Y-%m-%d} → {utc(arts[-1]['T']):%Y-%m-%d}). Fiyat verisi sonu: {utc(data_end):%Y-%m-%d %H:%M} UTC.")
    p()
    cnt = {}
    for e in evs:
        cnt.setdefault((e["typ"], "eğitim" if e["T"] < TEST_FROM else "test"), 0)
        cnt[(e["typ"], "eğitim" if e["T"] < TEST_FROM else "test")] += 1
    p(f"Olaylar (USDT perp'i aktif tokenlar, 7 gün tekilleştirme sonrası): {len(evs)}; düşen: tekrar {dropped['tekrar']}, "
      f"perp yok {dropped['perp yok']}.")
    p()
    p("| Tür | Eğitim 2020–23 | Test 2024–26 |")
    p("|---|---|---|")
    for k, v in TYPES.items():
        p(f"| ({k}) {v} | {cnt.get((k, 'eğitim'), 0)} | {cnt.get((k, 'test'), 0)} |")
    p()

    # ---- ızgara
    p("## Izgara (BTC korumalı, türler birleşik; net = olay başı, token notional'ına oran)")
    p()
    p("| Gecikme | H | Eğitim n | Eğitim ort. | Eğitim medyan | Eğitim t | Test n | Test ort. | Test medyan | Test t (duyuru) | Test isabet | Stres test ort. |")
    p("|---|---|---|---|---|---|---|---|---|---|---|---|")
    grid_res = {}
    for d, h in GRID:
        res, nok = run(d, h)
        rs, _ = run(d, h, stress=True)
        grid_res[(d, h)] = (res, rs, nok)
        a, b, s = summ(tr(res)), summ(te(res)), summ(te(rs))
        p(f"| {d} dk | {h} s | {a['n']} | {a['mean']:+.2%} | {a['med']:+.2%} | {a['t']:+.2f} | {b['n']} | {b['mean']:+.2%} | "
          f"{b['med']:+.2%} | {b['t']:+.2f} ({b['na']}) | {b['win']:.0%} | {s['mean']:+.2%} |")
    p()

    # ---- ana ayar
    res, rs, nok = grid_res[MAIN]
    ru, _ = run(*MAIN, hedge=False)
    A, B, S = summ(tr(res)), summ(te(res)), summ(te(rs))
    p(f"## Ana ayar (önceden sabit): gecikme {MAIN[0]} dk, H {MAIN[1]} s, BTC korumalı, türler birleşik")
    p()
    p(f"İşlenemeyen (perp girişten <1 s sonra kapanıyor / mum yok): {nok}. Notlar: "
      + ", ".join(f"{k} {sum(r['note'] == k for r in res)}" for k in ("stop", "perp kapandı", "veri sonu")))
    p()
    p("| Dönem | n | Ort. net | Medyan | t (duyuru) | İsabet | Toplam | Korumasız ort. | Stres ort. |")
    p("|---|---|---|---|---|---|---|---|---|")
    p(f"| Eğitim 2020–23{' (bilgi amaçlı, n<15)' if A['n'] < 15 else ''} | {A['n']} | {A['mean']:+.2%} | {A['med']:+.2%} | {A['t']:+.2f} ({A['na']}) | "
      f"{A['win']:.0%} | {A['sum']:+.1%} | {summ(tr(ru))['mean']:+.2%} | {summ(tr(rs))['mean']:+.2%} |")
    p(f"| Test 2024–26 | {B['n']} | {B['mean']:+.2%} | {B['med']:+.2%} | {B['t']:+.2f} ({B['na']}) | {B['win']:.0%} | "
      f"{B['sum']:+.1%} | {summ(te(ru))['mean']:+.2%} | {S['mean']:+.2%} |")
    p()
    p("### Yıl yıl (ana ayar)")
    p()
    p("| Yıl | n | Ort. net | Medyan | Korumasız ort. | Stres ort. |")
    p("|---|---|---|---|---|---|")
    yr = {}
    for y in YEARS:
        sel = [r for r in res if year(r["T"]) == y]
        if not sel:
            continue
        s = summ(sel)
        yr[y] = s["mean"]
        p(f"| {y} | {s['n']} | {s['mean']:+.2%} | {s['med']:+.2%} | {summ([r for r in ru if year(r['T']) == y])['mean']:+.2%} | "
          f"{summ([r for r in rs if year(r['T']) == y])['mean']:+.2%} |")
    p()
    p("### Tür tür (ana ayar)")
    p()
    p("| Tür | Eğitim n | Eğitim ort. | Test n | Test ort. | Test medyan | Test t |")
    p("|---|---|---|---|---|---|---|")
    for k, v in TYPES.items():
        a, b = summ([r for r in tr(res) if r["typ"] == k]), summ([r for r in te(res) if r["typ"] == k])
        p(f"| ({k}) {v} | {a['n']} | {a['mean']:+.2%} | {b['n']} | {b['mean']:+.2%} | {b['med']:+.2%} | {b['t']:+.2f} |")
    p()

    # ---- teşhis
    p("## Teşhis: hareket ilk dakikalarda mı bitiyor?")
    p()
    p("Token getirisi (short için negatif iyi). BTC farkı = token − BTC. Medyan ve ortalama, olay başı.")
    p()
    p("| Dönem | Tür | n | [T, T+5dk] ort. | medyan | BTC farkı ort. | [T+5dk, T+24s] ort. | medyan | BTC farkı ort. | BTC farkı medyan | <0 oranı |")
    p("|---|---|---|---|---|---|---|---|---|---|---|")
    D = [(e, diagnostics(e)) for e in evs]
    for per, f in (("Eğitim", lambda e: e["T"] < TEST_FROM), ("Test", lambda e: e["T"] >= TEST_FROM)):
        for k in ["hepsi"] + list(TYPES):
            x = np.array([d for e, d in D if f(e) and (k == "hepsi" or e["typ"] == k)])
            if not len(x):
                continue
            p(f"| {per} | {k if k == 'hepsi' else TYPES[k]} | {len(x)} | {x[:, 0].mean():+.2%} | {np.median(x[:, 0]):+.2%} | "
              f"{x[:, 2].mean():+.2%} | {x[:, 1].mean():+.2%} | {np.median(x[:, 1]):+.2%} | {x[:, 3].mean():+.2%} | "
              f"{np.median(x[:, 3]):+.2%} | {(x[:, 3] < 0).mean():.0%} |")
    p()

    # ---- kontrol (aynı token, 28 gün önce)
    with ThreadPoolExecutor(12) as pool:
        ctrl = build_controls(evs, pool)
    cres = []
    for c in ctrl:
        r = simulate(c, *MAIN, data_end=data_end)
        if isinstance(r, dict):
            cres.append(dict(r, T=c["T"] + CTRL_SHIFT, aid=c["aid"], typ=c["typ"], tok=c["tok"]))
    p("## Kontrol: aynı token, duyurudan 28 gün önce aynı saatte aynı işlem (sonradan eklenen teşhis, çıtaya girmez)")
    p()
    p("Amaç: bu tokenlar duyurudan bağımsız olarak da sürekli BTC'ye karşı düşüyorsa kazanç duyurudan değil, "
      "'zayıf altcoin short'undan gelir.")
    p()
    p("| Dönem | Olay n | Olay ort. | Olay medyan | Kontrol n | Kontrol ort. | Kontrol medyan | Kontrol t (duyuru) |")
    p("|---|---|---|---|---|---|---|---|")
    for per, f in (("Eğitim", tr), ("Test", te)):
        a, c = summ(f(res)), summ(f(cres))
        p(f"| {per} | {a['n']} | {a['mean']:+.2%} | {a['med']:+.2%} | {c['n']} | {c['mean']:+.2%} | {c['med']:+.2%} | {c['t']:+.2f} |")
    for y in (2024, 2025, 2026):
        a, c = summ([r for r in res if year(r["T"]) == y]), summ([r for r in cres if year(r["T"]) == y])
        p(f"| {y} | {a['n']} | {a['mean']:+.2%} | {a['med']:+.2%} | {c['n']} | {c['mean']:+.2%} | {c['med']:+.2%} | {c['t']:+.2f} |")
    cm = {(r["aid"], r["tok"]): r["net"] for r in te(cres)}
    dif = np.array([r["net"] - cm[(r["aid"], r["tok"])] for r in te(res) if (r["aid"], r["tok"]) in cm])
    if len(dif) > 1:
        p()
        p(f"Eşleşmiş fark (olay − kontrol), test: n {len(dif)}, ort. {dif.mean():+.2%}, medyan {np.median(dif):+.2%}, "
          f"t {dif.mean() / (dif.std(ddof=1) / np.sqrt(len(dif))):+.2f} (olay başı, duyuru kümelenmesi düzeltilmemiş).")
    p()

    # ---- portföy + çıta
    pf = portfolio(te(res), TEST_FROM, data_end)
    pf_tr = portfolio(tr(res), int(datetime(2020, 1, 1, tzinfo=timezone.utc).timestamp() * 1000), TEST_FROM)
    p("## Portföy simülasyonu (130 USDT, olay başı bakiyenin 1/5'i, ≤5 eşzamanlı, saatlik piyasa değeri)")
    p()
    p("| Dönem | Alınan | Atlanan (dolu) | Son bakiye | Yıllık getiri | En büyük düşüş |")
    p("|---|---|---|---|---|---|")
    p(f"| Eğitim | {pf_tr['n']} | {pf_tr['skipped']} | {pf_tr['final']:.1f} | {pf_tr['cagr']:+.1%} | {pf_tr['dd']:.1%} |")
    p(f"| Test | {pf['n']} | {pf['skipped']} | {pf['final']:.1f} | {pf['cagr']:+.1%} | {pf['dd']:.1%} |")
    p()
    xt = sorted(te(res), key=lambda r: r["net"])
    wo = np.mean([r["net"] for r in xt[:-1]]) if len(xt) > 1 else 0.0
    checks = [
        ("Test ort. net > 0 ve medyan > 0", B["mean"] > 0 and B["med"] > 0, f"{B['mean']:+.2%} / {B['med']:+.2%}"),
        ("t ≥ 2 (duyurular üzerinden)", B["t"] >= 2, f"{B['t']:+.2f} ({B['na']} duyuru)"),
        ("2024, 2025, 2026 her biri ort. > 0", all(yr.get(y, -1) > 0 for y in (2024, 2025, 2026)),
         ", ".join(f"{y} {yr.get(y, float('nan')):+.2%}" for y in (2024, 2025, 2026))),
        ("Test olay ≥ 25", B["n"] >= 25, str(B["n"])),
        ("Portföy yıllık > 0 ve düşüş < %25", pf["cagr"] > 0 and pf["dd"] < 0.25, f"{pf['cagr']:+.1%} / {pf['dd']:.1%}"),
        ("En büyük olay çıkınca ort. > 0", wo > 0, f"{wo:+.2%} (çıkan {xt[-1]['tok']} {xt[-1]['net']:+.1%})" if xt else "-"),
    ]
    ok = all(c[1] for c in checks)
    p("## Çıta (ana ayar, test)")
    p()
    p("| Şart | Sonuç | Değer |")
    p("|---|---|---|")
    for name, c, v in checks:
        p(f"| {name} | {'GEÇTİ' if c else 'KALDI'} | {v} |")
    p()
    p(f"**Sonuç: {'ÇITAYI GEÇTİ' if ok else 'ÇITAYI GEÇMEDİ'}**" + (" — kırılgan (stres maliyetle negatif)" if S["mean"] < 0 else ""))
    p()
    p("### Test olayları (ana ayar, en kötü 5 / en iyi 5)")
    p()
    p("| T (UTC) | Tür | Token | Net | Not |")
    p("|---|---|---|---|---|")
    for r in xt[:5] + xt[-5:]:
        p(f"| {utc(r['T']):%Y-%m-%d %H:%M} | {r['typ']} | {r['tok']} | {r['net']:+.2%} | {r['note']} |")
    p()
    p("Bilgi amaçlıdır; yatırım tavsiyesi değildir.")
    out = gs.BASE_DIR / ".cache_hist" / "delist_short.log"
    out.write_text("\n".join(L), encoding="utf-8")
    json.dump([dict(T=e["T"], typ=e["typ"], tok=e["tok"], sym=e["sym"], title=e["title"]) for e in evs],
              open(DC / "events.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(f"\nsüre {time.time() - t0:.0f} sn; tablo {out}")


if __name__ == "__main__":
    main()
