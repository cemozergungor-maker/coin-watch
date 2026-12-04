#!/usr/bin/env python3
"""
btc_rec_analyze.py — btc_recorder.py'nin kaydettiği veride kısa vadeli (10 sn – 5 dk) kenar arar.

Yöntem (docs/VERI_ARASTIRMA_PLANI.md'de önceden yazıldı, sonuç görüldükten sonra değiştirilmez):
  1. Her saniye için özellikler: emir defteri dengesizliği (1/5/10 kademe), taker akışı (10/60 sn),
     tasfiye akışı (60 sn), kendi momentumu (10/60 sn), Bybit ve Coinbase'in Binance'e göre önden
     gitmesi (3/10 sn), açık pozisyon değişimi (5 dk). Hepsi o saniyenin sonuna kadarki veriyle.
  2. Günler ikiye bölünür: ilk yarı EĞİTİM, ikinci yarı TEST. Eşik, yön ve tutma süresi sadece
     eğitimde seçilir; test yarısı tek sefer, dokunulmadan değerlendirilir.
  3. İşlem: sinyalden 1 sn sonra (gecikme payı) orta fiyattan giriş, H sn sonra çıkış.
     Maliyet = 2 x taker %0.05 + giriş anındaki spread. Pozisyonlar üst üste binmez.
  4. Tek özellikler + hepsinin doğrusal birleşimi (eğitimde OLS) aday olarak test edilir.
  5. Başarı çıtası aşağıdaki PASS_* sabitlerinde.

Kullanım:
    python btc_rec_analyze.py              # tüm kayıt
    python btc_rec_analyze.py --son 14     # son 14 gün
Çıktı: ekrana ve data_rec/analiz_raporu.md

Bilgi amaçlıdır; yatırım tavsiyesi değildir.
"""
import argparse
import gzip
import json
import sys
import zlib
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data_rec"
FEAT_DIR = DATA_DIR / "_feat"
REPORT = DATA_DIR / "analiz_raporu.md"

TAKER = 0.0005
LATENCY = 1                      # sn: sinyalden sonra girişe kadar
HORIZONS = (10, 60, 300)         # tutma süresi (sn)
QUANTILES = (0.90, 0.97, 0.99, 0.997)

# Önceden belirlenmiş başarı çıtası (sonuç görüldükten sonra gevşetilmez)
PASS_MIN_TEST_DAYS = 10
PASS_TRADES_PER_DAY = 10
PASS_T = 3.0                     # ~13 aday test ediliyor; t>=3 şans eşiğinin üstü
PASS_PF = 1.2
PASS_POS_DAYS = 0.60
RAW = ("mid", "spread", "obi1", "obi5", "obi10", "buyv", "sellv", "liqb", "liqs", "oi", "by_mid", "cb_mid")


# --------------------------------------------------------------------------- #
# 1) Ham kayıt -> saniyelik diziler (saat başına, önbellekli)
# --------------------------------------------------------------------------- #
def read_lines(path):
    """Bozuk (yarım kalmış) gzip sonunu tolere ederek satırları döndürür."""
    try:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for line in f:
                yield json.loads(line)
    except (EOFError, OSError, zlib.error, json.JSONDecodeError):
        return


def hour_arrays(day_dir, hour):
    start = int(datetime.strptime(f"{day_dir.name} {hour}", "%Y-%m-%d %H").replace(tzinfo=timezone.utc).timestamp())
    n = 3600
    A = {k: np.full(n, np.nan) for k in RAW}
    for k in ("buyv", "sellv", "liqb", "liqs"):
        A[k][:] = 0.0

    def idx(m):
        i = m["r"] // 1000 - start
        return i if 0 <= i < n else None

    for m in read_lines(day_dir / f"{hour}_binance_book.jsonl.gz"):
        i = idx(m)
        d = m["d"]
        if i is None or not d.get("b") or not d.get("a"):
            continue
        bp, ap = float(d["b"][0][0]), float(d["a"][0][0])
        bq = [float(x[1]) for x in d["b"]]
        aq = [float(x[1]) for x in d["a"]]
        A["mid"][i] = (bp + ap) / 2
        A["spread"][i] = (ap - bp) / ((bp + ap) / 2) * 1e4
        for k, lv in (("obi1", 1), ("obi5", 5), ("obi10", 10)):
            b, a = sum(bq[:lv]), sum(aq[:lv])
            A[k][i] = (b - a) / (b + a) if b + a > 0 else 0.0

    for m in read_lines(day_dir / f"{hour}_binance.jsonl.gz"):
        i = idx(m)
        if i is None:
            continue
        d = m["d"]
        if m["s"] == "aggTrade":
            v = float(d["p"]) * float(d["q"])
            A["sellv" if d["m"] else "buyv"][i] += v      # m=True: alıcı maker -> taker satıcı
        elif m["s"] == "forceOrder":
            o = d["o"]
            v = float(o["q"]) * float(o.get("ap") or o["p"])
            A["liqs" if o["S"] == "SELL" else "liqb"][i] += v   # SELL = long pozisyon tasfiyesi

    for m in read_lines(day_dir / f"{hour}_binance_oi.jsonl.gz"):
        i = idx(m)
        if i is not None:
            A["oi"][i] = float(m["d"]["openInterest"])

    bids, asks = {}, {}
    for m in read_lines(day_dir / f"{hour}_bybit.jsonl.gz"):
        d = m["d"]
        if d.get("type") == "snapshot":
            bids, asks = {}, {}
        for side, book in (("b", bids), ("a", asks)):
            for p, q in d["data"].get(side, []):
                if float(q) == 0:
                    book.pop(p, None)
                else:
                    book[p] = q
        i = idx(m)
        if i is not None and bids and asks:
            A["by_mid"][i] = (max(map(float, bids)) + min(map(float, asks))) / 2

    for m in read_lines(day_dir / f"{hour}_coinbase.jsonl.gz"):
        i = idx(m)
        d = m["d"]
        if i is not None and d.get("best_bid") and d.get("best_ask"):
            A["cb_mid"][i] = (float(d["best_bid"]) + float(d["best_ask"])) / 2
    return start, A


def load_all(last_days=None):
    FEAT_DIR.mkdir(exist_ok=True)
    now_key = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H")
    days = sorted(p for p in DATA_DIR.iterdir() if p.is_dir() and p.name[:2] == "20")
    if last_days:
        days = days[-last_days:]
    blocks = []
    for day in days:
        hours = sorted({p.name[:2] for p in day.glob("??_binance_book.jsonl.gz")})
        for h in hours:
            key = f"{day.name}_{h}"
            cache = FEAT_DIR / f"{key}.npz"
            if cache.exists():
                z = np.load(cache)
                blocks.append((int(z["start"]), {k: z[k] for k in RAW}))
                continue
            start, A = hour_arrays(day, h)
            if key < now_key:   # biten saat: önbelleğe al
                np.savez_compressed(cache, start=start, **A)
            blocks.append((start, A))
    if not blocks:
        sys.exit("data_rec/ içinde kayıt yok. Önce: python btc_recorder.py")
    t0 = blocks[0][0]
    n = blocks[-1][0] + 3600 - t0
    S = {k: np.full(n, np.nan) for k in RAW}
    for k in ("buyv", "sellv", "liqb", "liqs"):
        S[k][:] = 0.0
    for start, A in blocks:
        o = start - t0
        for k in RAW:
            S[k][o:o + 3600] = A[k]
    S["t"] = t0 + np.arange(n)
    return S


# --------------------------------------------------------------------------- #
# 2) Özellikler ve hedef
# --------------------------------------------------------------------------- #
def ffill(x, limit):
    i = np.where(np.isfinite(x), np.arange(len(x)), -10**9)
    i = np.maximum.accumulate(i)
    out = np.where(i >= 0, x[np.clip(i, 0, None)], np.nan)
    out[np.arange(len(x)) - i > limit] = np.nan
    return out


def rsum(x, w):
    c = np.concatenate([[0.0], np.cumsum(np.nan_to_num(x))])
    out = np.full(len(x), np.nan)
    out[w - 1:] = c[w:] - c[:-w]
    return out


def lag_ret(p, k):
    out = np.full(len(p), np.nan)
    out[k:] = (p[k:] / p[:-k] - 1) * 1e4
    return out


def features(S, book_limit=3, oi_limit=60):
    """S: saniyelik ham diziler. Olmayan kaynakların (ör. arşivde tasfiye, Coinbase) özellikleri atlanır.
    book_limit / oi_limit: defter ve OI'nin en fazla kaç sn ileri taşınacağı (arşivde seyrek gelir)."""
    mid = ffill(S["mid"], 3)
    up = np.isfinite(S["mid"]).astype(float)          # kayıt açık mı (akış toplamları için)
    F = {k: ffill(S[k], book_limit) for k in sorted(S) if k.startswith("obi")}
    for w in (10, 60):
        b, s = rsum(S["buyv"], w), rsum(S["sellv"], w)
        F[f"akis{w}"] = np.divide(b - s, b + s, out=np.zeros(len(b)), where=(b + s) > 0)
        F[f"akis{w}"][rsum(up, w) < w * 0.8] = np.nan
    if "liqb" in S and (np.nansum(S["liqb"]) + np.nansum(S["liqs"])) > 0:
        liq = rsum(S["liqb"], 60) - rsum(S["liqs"], 60)
        F["tasfiye60"] = np.sign(liq) * np.log1p(np.abs(liq) / 1e4)
    for k in (10, 60):
        F[f"mom{k}"] = lag_ret(mid, k)
    for name, key in (("bybit", "by_mid"), ("coinbase", "cb_mid")):
        if key in S and np.isfinite(S[key]).any():
            other = ffill(S[key], 3)
            for k in (3, 10):
                F[f"{name}_once{k}"] = lag_ret(other, k) - lag_ret(mid, k)
    F["oi300"] = lag_ret(ffill(S["oi"], oi_limit), 300)
    return mid, ffill(S["spread"], 3), F


def forward(mid, H):
    """Sinyal t -> giriş t+LATENCY, çıkış t+LATENCY+H; orta fiyat getirisi (bp)."""
    out = np.full(len(mid), np.nan)
    a, b = LATENCY, LATENCY + H
    out[:-b] = (mid[b:] / mid[a:len(mid) - H] - 1) * 1e4
    return out


# --------------------------------------------------------------------------- #
# 3) İşlem simülasyonu ve istatistik
# --------------------------------------------------------------------------- #
def simulate(sig, fwd, cost, H, mask):
    """sig: +1/-1/0. mask: değerlendirilecek saniyeler. Üst üste binmeyen işlemler."""
    cand = np.nonzero((sig != 0) & mask & np.isfinite(fwd) & np.isfinite(cost))[0]
    take, nxt = [], -1
    for i in cand:
        if i >= nxt:
            take.append(i)
            nxt = i + LATENCY + H
    take = np.array(take, dtype=int)
    gross = sig[take] * fwd[take]
    return take, gross, gross - cost[take]


def stats(take, net, gross, t, ndays):
    n = len(net)
    if n == 0:
        return {"n": 0, "gun_islem": 0.0, "isabet": 0, "brut": 0, "net": 0, "t": 0, "pf": 0, "poz_gun": 0,
                "yari1": 0, "yari2": 0}
    day = t[take] // 86400
    per_day = {}
    for d, v in zip(day, net):
        per_day[d] = per_day.get(d, 0.0) + v
    pos, neg = net[net > 0].sum(), -net[net < 0].sum()
    h = n // 2
    return {"n": n, "gun_islem": n / ndays, "isabet": float((net > 0).mean()), "brut": float(gross.mean()),
            "net": float(net.mean()), "t": float(net.mean() / (net.std(ddof=1) + 1e-12) * np.sqrt(n)) if n > 1 else 0,
            "pf": float(pos / neg) if neg > 0 else float("inf"),
            "poz_gun": float(np.mean([v > 0 for v in per_day.values()])),
            "yari1": float(net[:h].mean()) if h else 0, "yari2": float(net[h:].mean())}


def rank_corr(x, y, step=5):
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = x[ok][::step], y[ok][::step]
    if len(x) < 30:
        return np.nan
    rx, ry = np.argsort(np.argsort(x)), np.argsort(np.argsort(y))
    return float(np.corrcoef(rx, ry)[0, 1])


def signal_from(f, lo, hi, direction):
    s = np.zeros(len(f))
    s[f >= hi] = 1
    s[f <= lo] = -1
    s[~np.isfinite(f)] = 0
    return s * direction


def choose_on_train(f, fwds, cost, train, ndays_train):
    """Eğitimde yön, eşik ve H seç. Önce günde >=10 işlem şartını sağlayanlar, onlar içinden en yüksek net."""
    best = None
    ftr = f[train & np.isfinite(f)]
    if len(ftr) < 100:
        return None
    for H in HORIZONS:
        c = rank_corr(np.where(train, f, np.nan), fwds[H])
        if not np.isfinite(c) or c == 0:
            continue
        direction = 1 if c > 0 else -1
        for q in QUANTILES:
            lo, hi = np.quantile(ftr, 1 - q), np.quantile(ftr, q)
            if lo == hi:
                continue
            take, gross, net = simulate(signal_from(f, lo, hi, direction), fwds[H], cost, H, train)
            if len(net) == 0:
                continue
            tpd = len(net) / ndays_train
            score = (tpd >= PASS_TRADES_PER_DAY, net.mean())
            if best is None or score > best["score"]:
                best = {"score": score, "H": H, "q": q, "lo": lo, "hi": hi, "dir": direction, "corr": c}
    return best


def ols_feature(F, names, fwd, train):
    X = np.column_stack([F[k] for k in names])
    ok = train & np.all(np.isfinite(X), axis=1) & np.isfinite(fwd)
    if ok.sum() < 500:
        return None
    mu, sd = X[ok].mean(0), X[ok].std(0) + 1e-12
    Z = (X - mu) / sd
    rows = np.nonzero(ok)[0][::5]
    beta, *_ = np.linalg.lstsq(np.column_stack([np.ones(len(rows)), Z[rows]]), fwd[rows], rcond=None)
    return beta[0] + Z @ beta[1:]


# --------------------------------------------------------------------------- #
# 4) Rapor
# --------------------------------------------------------------------------- #
def evaluate(title, info, mid, spread, F, t, train, test, nd_tr, nd_te, enough):
    """Tanı tablosu + eğitimde seçim + testte tek sefer değerlendirme. Markdown metin döndürür."""
    cost = 2 * TAKER * 1e4 + spread
    fwds = {H: forward(mid, H) for H in HORIZONS}
    L = [f"# {title} — {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC\n", *info]
    L.append(f"- Maliyet: 2 × taker %{TAKER*100:.2f} + spread (ort. {np.nanmean(spread):.2f} bp) = "
             f"ort. {np.nanmean(cost):.2f} bp/işlem. Giriş sinyalden {LATENCY} sn sonra.")
    if not enough:
        L.append(f"- **VERİ YETERSİZ:** test kısmında en az {PASS_MIN_TEST_DAYS} gün gerekir. "
                 "Aşağıdaki sonuçlar karar için kullanılamaz.")

    # Tanı: her özelliğin gelecek getiriyle sıra korelasyonu ve uç %1'deki brüt hareket
    L.append("\n## 1. Tanı: özellik ↔ gelecek getiri (tüm veri)\n")
    L.append("| Özellik | " + " | ".join(f"ρ {H}s" for H in HORIZONS) +
             " | Üst %1 ort. hareket 60s (bp) | Alt %1 ort. hareket 60s (bp) | Kullanılabilir saniye |")
    L.append("|---|" + "---:|" * (len(HORIZONS) + 3))
    for k, f in F.items():
        ok = np.isfinite(f) & np.isfinite(fwds[60])
        cs = [rank_corr(f, fwds[H]) for H in HORIZONS]
        if ok.sum() > 200:
            hi, lo = np.quantile(f[ok], 0.99), np.quantile(f[ok], 0.01)
            top = np.nanmean(fwds[60][ok & (f >= hi)])
            bot = np.nanmean(fwds[60][ok & (f <= lo)])
        else:
            top = bot = np.nan
        L.append(f"| {k} | " + " | ".join(f"{c:+.3f}" for c in cs) + f" | {top:+.2f} | {bot:+.2f} | {ok.sum():,} |")
    L.append(f"\nKarşılaştırma: işlem başı maliyet ~{np.nanmean(cost):.1f} bp. Bir özelliğin uç değerlerindeki "
             "hareket bu maliyetin altındaysa o özellik tek başına taker ile kâr ettiremez.")

    # Adaylar: tek özellikler + OLS birleşimi
    cands = dict(F)
    for H in HORIZONS:
        p = ols_feature(F, list(F), fwds[H], train)
        if p is not None:
            cands[f"birlesik_ols_{H}s"] = p
    rows, n_cfg = [], 0
    for k, f in cands.items():
        ch = choose_on_train(f, fwds, cost, train, nd_tr)
        n_cfg += len(HORIZONS) * len(QUANTILES)
        if ch is None:
            continue
        sig = signal_from(f, ch["lo"], ch["hi"], ch["dir"])
        tk_tr, g_tr, n_tr = simulate(sig, fwds[ch["H"]], cost, ch["H"], train)
        tk, g, n = simulate(sig, fwds[ch["H"]], cost, ch["H"], test)
        st_tr = stats(tk_tr, n_tr, g_tr, t, nd_tr)
        st = stats(tk, n, g, t, nd_te)
        ok = (enough and st["gun_islem"] >= PASS_TRADES_PER_DAY and st["net"] > 0 and st["t"] >= PASS_T
              and st["pf"] >= PASS_PF and st["poz_gun"] >= PASS_POS_DAYS and st["yari1"] > 0 and st["yari2"] > 0)
        rows.append((k, ch, st_tr, st, ok))

    L.append("\n## 2. Adaylar: eğitimde seçildi, testte tek sefer değerlendirildi\n")
    L.append(f"Eğitimde denenen ayar sayısı: {n_cfg}; teste giden aday: {len(rows)}.\n")
    L.append("| Aday | H (sn) | Eşik q | Yön | Eğitim işlem/gün | Eğitim net (bp) | Test işlem/gün | Test isabet | "
             "Test brüt (bp) | Test net (bp) | t | PF | Pozitif gün | Test 1./2. yarı net | Geçti |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|")
    for k, ch, a, b, ok in sorted(rows, key=lambda r: -r[3]["net"]):
        L.append(f"| {k} | {ch['H']} | {ch['q']} | {'+' if ch['dir'] > 0 else '−'} | {a['gun_islem']:.1f} | {a['net']:+.2f} | "
                 f"{b['gun_islem']:.1f} | %{b['isabet']*100:.0f} | {b['brut']:+.2f} | {b['net']:+.2f} | {b['t']:+.1f} | "
                 f"{b['pf']:.2f} | %{b['poz_gun']*100:.0f} | {b['yari1']:+.2f} / {b['yari2']:+.2f} | {'EVET' if ok else 'hayır'} |")

    winners = [r for r in rows if r[4]]
    L.append("\n## 3. Karar\n")
    L.append(f"Çıta: test ≥{PASS_MIN_TEST_DAYS} gün, ≥{PASS_TRADES_PER_DAY} işlem/gün, net > 0 ve t ≥ {PASS_T}, "
             f"PF ≥ {PASS_PF}, günlerin ≥%{PASS_POS_DAYS*100:.0f}'i pozitif, testin iki yarısı da pozitif.\n")
    if not enough:
        L.append("**Henüz karar yok: veri yetersiz.**")
    elif winners:
        for k, ch, a, b, _ in winners:
            usd = b["net"] / 1e4 * 100 * b["gun_islem"]
            L.append(f"- **{k}** çıtayı geçti: {b['gun_islem']:.1f} işlem/gün, net {b['net']:+.2f} bp/işlem "
                     f"(100 USDT notional ile ~{usd:+.2f} USDT/gün). Sonraki adım: testnet'te canlı doğrulama, gerçek para değil.")
    else:
        L.append("**Çıtayı geçen aday yok.** Bu veride de taker maliyetini yenecek kısa vadeli kenar göstermiyor.")
    L.append("\n> Bilgi amaçlıdır, yatırım tavsiyesi değildir.")

    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--son", type=int, default=0, help="sadece son N gün")
    args = ap.parse_args()

    S = load_all(args.son or None)
    t = S["t"]
    mid, spread, F = features(S)
    have = np.isfinite(mid)
    days = np.unique(t[have] // 86400)
    hours_rec = have.sum() / 3600
    if len(days) >= 2:
        cut_day = days[len(days) // 2]
        train, test = t // 86400 < cut_day, t // 86400 >= cut_day
        nd_tr, nd_te = len(days) // 2, len(days) - len(days) // 2
        split_note = f"ilk {nd_tr} gün eğitim, son {nd_te} gün test"
    else:  # altyapı denemesi: zamana göre ikiye böl
        cut = t[have][len(t[have]) // 2]
        train, test = t < cut, t >= cut
        nd_tr = nd_te = max(hours_rec / 2 / 24, 1e-9)
        split_note = "tek gün: kaydın ilk yarısı eğitim, ikinci yarısı test (SADECE ALTYAPI DENEMESİ)"
    info = [f"- Kayıt: {hours_rec:.1f} saat, {len(days)} gün ({datetime.fromtimestamp(t[have][0], timezone.utc):%Y-%m-%d %H:%M}"
            f" → {datetime.fromtimestamp(t[have][-1], timezone.utc):%Y-%m-%d %H:%M} UTC). Bölme: {split_note}."]
    text = evaluate("Kayıt verisi analizi", info, mid, spread, F, t, train, test, nd_tr, nd_te,
                    enough=nd_te >= PASS_MIN_TEST_DAYS)
    REPORT.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
