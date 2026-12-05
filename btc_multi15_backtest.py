#!/usr/bin/env python3
"""
btc_multi15_backtest.py — 15 indikatörlü 15m LONG/SHORT sinyalinin (btc_ind15.py) backtesti.
Canlı sistemdeki (btc_trend.check_signals) takip kurallarının aynısı uygulanır.

Kural:
  Giriş: 15 indikatörün oy toplamı (skor) eşiği keser (LONG: skor ≥ E, SHORT: skor ≤ −E), 1h Supertrend aynı
         yönde, RSI < 75 (long) / > 25 (short). Giriş sinyal mumundan sonraki 15m mumun açılışı.
  Stop:  15m Supertrend seviyesi, [min_stop_atr, 3] ATR aralığına sınırlı. TP1 = 1.5R (yarısı kapanır, stop
         girişe), TP2 = 2R veya 3R. 15m Supertrend ters dönerse veya 1h Supertrend ters dönerse mum kapanışında çıkış.
  Aynı mumda stop ve hedef → önce stop. Dönem sonunda açık pozisyon son fiyattan değerlenir.
Maliyet: işlem başı %0.14 (giriş taker 6 bp + çıkış 8 bp), R'den düşülür. Funding dahil değil (kısa tutma).

Yöntem (sonuç görülmeden sabit):
  Izgara: E ∈ {7, 9, 11}, min_stop_atr ∈ {1.0, 1.5}, TP2 ∈ {2R, 3R} (12 ayar). Seçim 2020–2023 (eğitim) toplam R ile;
  2024–2026 (test) dokunulmadan. Ayrıca yıl yıl.
  Başarı: testte ≥100 işlem, toplam R > 0, işlem başı t ≥ 2, test yıllarının ≥2'si pozitif, 7 yılın ≥5'i pozitif.

Kullanım: python btc_multi15_backtest.py   Çıktı: ekrana ve docs/MULTI15_TESTI.md
Bilgi amaçlıdır; yatırım tavsiyesi değildir.
"""
import time
from datetime import datetime, timezone

import numpy as np

import btc_hf_lib as hl
import btc_ind15 as bi
import btc_strategy_gen_slow as gs

REPORT = gs.BASE_DIR / "docs" / "MULTI15_TESTI.md"
M15 = 15 * 60_000
THRS = (7, 9, 11)
MIN_ATR = (1.0, 1.5)
TP2 = (2.0, 3.0)
TP1_R, MAX_ATR, COST_PCT = 1.5, 3.0, 0.14
YRS = list(range(2020, 2027))


def load(sym="BTCUSDT"):
    f = gs.CACHE / f"{sym}_15mv_2020_2026-12-04.npz"
    if f.exists():
        return dict(np.load(f))
    rows, s = [], gs.START - 30 * 86_400_000
    while s < gs.END:
        part = hl._get("/fapi/v1/klines", {"symbol": sym, "interval": "15m", "limit": 1500,
                                            "startTime": s, "endTime": gs.END - 1})
        if not part:
            break
        rows += [(k[0], float(k[1]), float(k[2]), float(k[3]), float(k[4]), float(k[5]), float(k[9])) for k in part]
        s = part[-1][0] + M15
        time.sleep(0.25)
    if not rows:
        return None
    a = np.array(rows)
    d = dict(t=a[:, 0].astype(np.int64), o=a[:, 1], h=a[:, 2], l=a[:, 3], c=a[:, 4], v=a[:, 5], tb=a[:, 6])
    np.savez(f, **d)
    return d


def trend_1h(D):
    """Her 15m mumun kapanışında bilinen son kapanmış 1h mumun Supertrend yönü."""
    t = D["t"]
    g = t // 3_600_000
    idx = np.flatnonzero(np.r_[True, g[1:] != g[:-1]])
    last = np.r_[idx[1:], len(t)] - 1
    full = (last - idx + 1) == 4
    h1 = np.maximum.reduceat(D["h"], idx)[full]   # her saatin kendi mumları; eksik saatler atılır
    l1 = np.minimum.reduceat(D["l"], idx)[full]
    idx, last = idx[full], last[full]
    c1 = D["c"][last]
    _, d1, _ = bi.supertrend(h1, l1, c1)
    close1 = (g[idx] + 1) * 3_600_000                     # 1h mumun kapanış zamanı
    close15 = t + M15
    j = np.searchsorted(close1, close15, side="right") - 1  # 15m kapanışında kapanmış son 1h mum
    out = np.where(j >= 0, d1[np.clip(j, 0, None)], 0)
    out[j < 10] = 0
    return out


def run(D, A, tr1, score, thr, min_atr, tp2_r, i0, i1, up=None, dn=None):
    """[i0, i1) aralığında sinyal; dönüş: işlem listesi (giriş_t, yön, R, yüzde, kapanış sebebi)."""
    o, h, l, c, t = D["o"], D["h"], D["l"], D["c"], D["t"]
    st, sd, atr, r = A["st"], A["st_dir"], A["atr"], A["rsi"]
    if up is None:   # varsayılan: skor eşiği kesişimi; up/dn verilirse hazır giriş maskeleri kullanılır
        up = (score >= thr) & (np.r_[0, score[:-1]] < thr)
        dn = (score <= -thr) & (np.r_[0, score[:-1]] > -thr)
    cross_up = up & (tr1 == 1) & (r < 75)
    cross_dn = dn & (tr1 == -1) & (r > 25)
    cand = np.flatnonzero((cross_up | cross_dn) & (np.arange(len(c)) >= max(i0, bi.WARMUP)) & (np.arange(len(c)) < i1 - 1))
    out, free = [], -1
    for i in cand:
        if i < free:
            continue
        s = 1 if cross_up[i] else -1
        E = o[i + 1]
        dist = min(max(abs(E - st[i]), min_atr * atr[i]), MAX_ATR * atr[i])
        sl, tp1, tp2 = E - s * dist, E + s * dist * TP1_R, E + s * dist * tp2_r
        hit1, k, why, px = False, i + 1, None, None
        while k < i1:
            fav, adv = (h[k], l[k]) if s == 1 else (l[k], h[k])
            if (adv - sl) * s <= 0:
                px = min(sl, o[k]) if s == 1 else max(sl, o[k])
                why = "başabaş" if hit1 else "stop"
                break
            if not hit1 and (fav - tp1) * s >= 0:
                hit1, sl = True, E
            if (fav - tp2) * s >= 0:
                px, why = tp2, "TP2"
                break
            if sd[k] == -s:
                px, why = c[k], "15m ST ters"
                break
            if tr1[k] == -s:
                px, why = c[k], "1h trend ters"
                break
            k += 1
        if px is None:
            k, px, why = i1 - 1, c[i1 - 1], "dönem sonu"
        rr = (px - E) * s / dist
        if hit1:
            rr = (TP1_R + rr) / 2
        rr -= COST_PCT / 100 * E / dist
        pct = rr * dist / E * 100
        out.append((t[i], s, rr, pct, why))
        free = k if why in ("15m ST ters", "1h trend ters") else k + 1
    return out


def summ(tr, days):
    if not tr:
        return dict(n=0, R=0.0, mean=0.0, t=0.0, win=0.0, pct=0.0, pd=0.0, dd=0.0, years={})
    R = np.array([x[2] for x in tr])
    eq = np.cumsum(R)
    dd = float(np.max(np.maximum.accumulate(np.r_[0, eq]) - np.r_[0, eq]))
    years = {}
    for x in tr:
        y = datetime.fromtimestamp(x[0] / 1000, timezone.utc).year
        years[y] = years.get(y, 0.0) + x[2]
    sd = R.std(ddof=1) if len(R) > 1 else 0
    return dict(n=len(R), R=float(R.sum()), mean=float(R.mean()), t=float(R.mean() / sd * np.sqrt(len(R))) if sd else 0.0,
                win=float((R > 0).mean()), pct=float(np.mean([x[3] for x in tr])), pd=len(R) / days, dd=dd, years=years)


def main():
    t0 = time.time()
    D = load()
    t = D["t"]
    A, V = bi.indicators(t, D["o"], D["h"], D["l"], D["c"], D["v"], D["tb"])
    score = V.sum(1)
    tr1 = trend_1h(D)
    print(f"veri+indikatör {len(t)} mum ({time.time()-t0:.0f} sn)", flush=True)
    ix = lambda ms: int(np.searchsorted(t, ms))
    ys = lambda y: int(datetime(y, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)
    S, TE, END = ix(gs.START), ix(gs.TEST_FROM), len(t)
    d_tr = (gs.TEST_FROM - gs.START) / 86_400_000
    d_te = (t[-1] - gs.TEST_FROM) / 86_400_000

    rows = []
    for thr in THRS:
        for ma in MIN_ATR:
            for tp2 in TP2:
                tr = summ(run(D, A, tr1, score, thr, ma, tp2, S, TE), d_tr)
                te_tr = run(D, A, tr1, score, thr, ma, tp2, TE, END)
                te = summ(te_tr, d_te)
                yr = [summ(run(D, A, tr1, score, thr, ma, tp2, ix(ys(y)), ix(ys(y + 1)) if y < 2026 else END), 365)
                      for y in YRS]
                why = {}
                for x in te_tr:
                    why[x[4]] = why.get(x[4], 0) + 1
                rows.append(dict(thr=thr, ma=ma, tp2=tp2, tr=tr, te=te, yr=yr, why=why))
                print(f"E={thr} minATR={ma} TP2={tp2}: eğitim {tr['n']} işlem {tr['R']:+.1f}R | test {te['n']} "
                      f"{te['R']:+.1f}R t={te['t']:+.1f} ({time.time()-t0:.0f} sn)", flush=True)

    best = max(rows, key=lambda x: x["tr"]["R"])

    def passes(x):
        s = x["te"]
        return (s["n"] >= 100 and s["R"] > 0 and s["t"] >= 2 and sum(v > 0 for v in s["years"].values()) >= 2
                and sum(q["R"] > 0 for q in x["yr"]) >= 5)

    name = lambda x: f"eşik ±{x['thr']}, stop ≥{x['ma']:g} ATR, TP2 {x['tp2']:g}R"
    H = ["| Ayar | İşlem | Günde | Kazanan | Ort. R | t | Toplam R | Ort. net %/işlem | Maks. düşüş (R) | Yıllar (R) |",
         "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    row = lambda nm, s: (f"| {nm} | {s['n']} | {s['pd']:.2f} | %{s['win']*100:.0f} | {s['mean']:+.3f} | {s['t']:+.1f} | "
                         f"{s['R']:+.1f} | {s['pct']:+.3f}% | {s['dd']:.1f} | "
                         + ", ".join(f"{y}: {v:+.0f}" for y, v in sorted(s["years"].items())) + " |")
    L = [f"# 15 indikatörlü 15m LONG/SHORT sinyali — backtest — {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC\n",
         "İndikatörler: " + ", ".join(bi.NAMES) + ". Skor = oy toplamı (−15…+15).\n",
         f"- Veri: BTCUSDT futures 15m, 2020-01 → 2026-12. Eğitim 2020–2023 ({d_tr:.0f} gün), test 2024–2026 ({d_te:.0f} gün).",
         f"- Maliyet işlem başı %{COST_PCT} (R'den düşülür). TP1 {TP1_R}R'de yarısı kapanır, stop girişe.\n",
         f"## 1. Eğitimde seçilen ayar: {name(best)}\n", *H,
         row("Eğitim 2020–2023", best["tr"]), row("**Test 2024–2026**", best["te"])]
    L += ["", "Yıl yıl (her yıl ayrı): " + ", ".join(f"{y}: {q['R']:+.1f}R ({q['n']} işlem)" for y, q in zip(YRS, best["yr"])),
          "", "Test dönemi kapanış sebepleri: " + ", ".join(f"{k} {v}" for k, v in sorted(best["why"].items(), key=lambda z: -z[1])),
          "\n## 2. Tüm ayarlar — test 2024–2026\n", *H]
    for x in rows:
        L.append(row(name(x), x["te"]))
    L += ["\n## 3. Tüm ayarlar — eğitim 2020–2023 (seçim verisi)\n", *H]
    for x in rows:
        L.append(row(name(x), x["tr"]))
    L += ["\n## 4. Tüm ayarlar — yıl yıl toplam R\n",
          "| Ayar | " + " | ".join(map(str, YRS)) + " | Pozitif yıl |", "|---|" + "---:|" * (len(YRS) + 1)]
    for x in rows:
        L.append(f"| {name(x)} | " + " | ".join(f"{q['R']:+.1f}" for q in x["yr"]) + f" | {sum(q['R'] > 0 for q in x['yr'])} / 7 |")
    win = [x for x in rows if passes(x)]
    L += ["\n## 5. Karar\n",
          "Çıta (önceden sabit): testte ≥100 işlem, toplam R > 0, t ≥ 2, test yıllarının ≥2'si pozitif, 7 yılın ≥5'i pozitif.\n",
          f"- Eğitimde seçilen ayar ({name(best)}): " + ("**GEÇTİ**" if passes(best) else "**geçmedi**") +
          f" — test {best['te']['R']:+.1f}R, t {best['te']['t']:+.1f}, günde {best['te']['pd']:.2f} sinyal.",
          f"- 12 ayardan çıtayı geçen: {len(win)}.",
          "\n> Bilgi amaçlıdır, yatırım tavsiyesi değildir."]
    text = "\n".join(L)
    REPORT.write_text(text, encoding="utf-8")
    print(text)
    print(f"\nsüre {time.time()-t0:.0f} sn")


if __name__ == "__main__":
    main()
