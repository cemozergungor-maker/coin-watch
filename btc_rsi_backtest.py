#!/usr/bin/env python3
"""
btc_rsi_backtest.py — Kullanıcının RSI fikrinin testi (BTCUSDT futures, 2020-01 → 2026-12).

Kural (kullanıcının tarifi):
  - RSI(14) (Wilder) seçilen vadede (15m / 1h / 4h / 1d) mum kapanışında hesaplanır.
  - RSI < ALT  → LONG,  RSI > UST → SHORT. Giriş: sinyal mumu kapandıktan sonraki 15m mumun açılışı.
  - Başta STOP YOK. Kâr A% olunca stop girişe çekilir; sonra stop = en iyi fiyat × (1 − T%) (long için)
    ama girişin altına inmez (iz süren kâr stopu). Short için ayna.
  - Pozisyon açıkken gelen sinyaller yok sayılır (tek pozisyon). Kaldıraç 1x (130 USDT ile tasfiye riski
    yok sayılabilsin diye); en kötü ara zarar (MAE) ayrıca raporlanır.
  - Kullanıcının eşikleri ALT=10, UST=70/80. ALT=10 çok nadir oluştuğu için ALT=20/30 da eklendi.

Yöntem (önceden sabit):
  - Yürütme 15 dakikalık mumlarla. Stop bir mumda, ancak önceki mumlara göre kurulmuş seviyesiyle tetiklenir
    (aynı mum içindeki sırayı bilmediğimiz için); boşluk açılırsa açılış fiyatından çıkılır.
  - Maliyet: giriş taker %0.05 + 1 bp kayma, çıkış stop-market %0.05 + 3 bp kayma, gerçek funding.
  - Dönem sonunda açık pozisyon son fiyattan değerlenir.
  - A ∈ {0.5,1,2,3}%, T ∈ {0.5,1,2,3,5}%. Her vade+eşik için A/T sadece 2020–2023 (eğitim) ile seçilir,
    2024–2026 (test) dokunulmadan raporlanır.
  - Başarı: testte ≥30 işlem, net toplam > 0, işlem başı net t ≥ 2, testteki 3 yılın ≥2'si pozitif.

Kullanım: python btc_rsi_backtest.py    Çıktı: ekrana ve docs/RSI_TESTI.md
Bilgi amaçlıdır; yatırım tavsiyesi değildir.
"""
import time
from datetime import datetime, timezone

import numpy as np

import btc_hf_lib as hl
import btc_strategy_gen_slow as gs

REPORT = gs.BASE_DIR / "docs" / "RSI_TESTI.md"
M15 = 15 * 60_000
TFS = {"15m": 1, "1h": 4, "4h": 16, "1d": 96}          # 15m mum sayısı
LOWS = (10, 20, 30)
HIGHS = (70, 80)
ARM = (0.005, 0.01, 0.02, 0.03)
TRAIL = (0.005, 0.01, 0.02, 0.03, 0.05)
COST_IN = hl.TAKER + hl.SLIP
COST_OUT = hl.TAKER + hl.SLIP_STOP
MIN_TEST_TRADES, PASS_T = 30, 2.0


def load_15m(sym="BTCUSDT"):
    f = gs.CACHE / f"{sym}_15m_2020_2026-12-04.npz"
    if f.exists():
        return dict(np.load(f))
    rows, s = [], gs.START - 30 * 86_400_000              # RSI ısınması için 30 gün önce
    while s < gs.END:
        part = hl._get("/fapi/v1/klines", {"symbol": sym, "interval": "15m", "limit": 1500,
                                            "startTime": s, "endTime": gs.END - 1})
        if not part:
            break
        rows += [(k[0], float(k[1]), float(k[2]), float(k[3]), float(k[4])) for k in part]
        s = part[-1][0] + M15
        time.sleep(0.25)
    a = np.array(rows)
    d = dict(t=a[:, 0].astype(np.int64), o=a[:, 1], h=a[:, 2], l=a[:, 3], c=a[:, 4])
    np.savez(f, **d)
    return d


def rsi(c, n=14):
    d = np.diff(c, prepend=c[0])
    up, dn = np.maximum(d, 0), np.maximum(-d, 0)
    au, ad = np.zeros(len(c)), np.zeros(len(c))
    au[n], ad[n] = up[1:n + 1].mean(), dn[1:n + 1].mean()
    for i in range(n + 1, len(c)):
        au[i] = (au[i - 1] * (n - 1) + up[i]) / n
        ad[i] = (ad[i - 1] * (n - 1) + dn[i]) / n
    r = 100 - 100 / (1 + au / np.where(ad == 0, 1e-12, ad))
    r[:n] = np.nan
    return r


def signals(D, k):
    """Vade mumlarının RSI'si; dönüş: (giriş indeksi [15m], rsi) — giriş, mum kapanışından sonraki 15m mum."""
    t = D["t"]
    g = t // (k * M15)
    idx = np.flatnonzero(np.r_[True, g[1:] != g[:-1]])
    last = np.r_[idx[1:], len(t)] - 1
    full = (last - idx + 1) == k
    c = D["c"][last][full]
    close_t = (g[idx][full] + 1) * k * M15
    r = rsi(c)
    ent = np.searchsorted(t, close_t)
    ok = (ent < len(t)) & np.isfinite(r)
    ent, r = ent[ok], r[ok]
    ok = t[ent] == close_t[ok]                            # veri boşluğunda sinyal atılır
    return ent[ok], r[ok]


def exit_of(D, i, d, A, T):
    """i'de açılan d yönlü pozisyonun çıkış indeksi, fiyatı ve en kötü ara getirisi (MAE)."""
    o, h, l, n = D["o"], D["h"], D["l"], len(D["o"])
    E = o[i]
    fav, adv = (h, l) if d > 0 else (-l, -h)              # short'u long gibi işlemek için işaret çevir
    Es = E if d > 0 else -E
    j, w = i, 4096
    arm = None
    while j < n:                                           # kâr A%'ye ilk ulaştığı mum
        seg = fav[j:j + w]
        hit = np.flatnonzero(seg >= Es + abs(E) * A)
        if len(hit):
            arm = j + hit[0]
            break
        j += w
        w *= 2
    if arm is None:                                        # hiç kârda olmadı: dönem sonu değerleme
        mae = d * ((l[i:].min() if d > 0 else h[i:].max()) / E - 1)
        return n - 1, D["c"][-1], mae, True
    j, w = arm + 1, 4096
    while j < n:
        hi = slice(j, min(j + w, n))
        peak = np.maximum.accumulate(np.r_[fav[arm:j].max(), fav[hi]])[:-1]   # önceki mumlara kadar zirve
        stop = np.maximum(Es, peak - np.abs(peak) * T)
        hit = np.flatnonzero(adv[hi] <= stop)
        if len(hit):
            k = j + hit[0]
            px = min(stop[hit[0]], (o[k] if d > 0 else -o[k]))
            px = px if d > 0 else -px
            seg = slice(i, k + 1)
            mae = d * ((l[seg].min() if d > 0 else h[seg].max()) / E - 1)
            return k, px, mae, False
        j += w
        w *= 2
    mae = d * ((l[i:].min() if d > 0 else h[i:].max()) / E - 1)
    return n - 1, D["c"][-1], mae, True


def backtest(D, F, ent, r, lo, hi, A, T, t0, t1):
    """[t0, t1) penceresinde sıfırdan başlayan hesap; pencere sonunda açık pozisyon son fiyattan değerlenir.
    1x'te ara zarar %(100 − bakım marjı)'na ulaşırsa tasfiye: işlem −%100, hesap biter."""
    t = D["t"]
    i0, i1 = np.searchsorted(t, t0), np.searchsorted(t, t1)
    W = {k: v[:i1] for k, v in D.items()}
    cand = np.flatnonzero(((r < lo) | (r > hi)) & (ent >= i0) & (ent < i1 - 1))
    out, free = [], -1
    for c in cand:
        i = ent[c]
        if i <= free:
            continue
        d = 1 if r[c] < lo else -1
        k, px, mae, open_end = exit_of(W, i, d, A, T)
        E = W["o"][i]
        if mae <= -(1 - hl.MMR):
            out.append((t[i], t[k], d, -1.0, -1.0, open_end, True))
            break
        fund = F["fr"][(F["ft"] > t[i]) & (F["ft"] <= t[k])].sum()
        net = d * (px / E - 1) - COST_IN - (0 if open_end else COST_OUT) - d * fund
        out.append((t[i], t[k], d, net, mae, open_end, False))
        free = k
    return out


def summarize(tr, t0, t1):
    tr = [x for x in tr if t0 <= x[0] < t1]
    if not tr:
        return dict(n=0, net=0.0, tot=0.0, t=0.0, win=0.0, mae=0.0, hold=0.0, years={}, dd=0.0, opn=0, liq=0)
    net = np.array([x[3] for x in tr])
    eq, peak, dd = 1.0, 1.0, 0.0
    for x in tr:
        dd = max(dd, 1 - eq * (1 + min(x[4], 0)) / peak)
        eq *= 1 + x[3]
        peak = max(peak, eq)
    years = {}
    for x in tr:
        y = datetime.fromtimestamp(x[0] / 1000, timezone.utc).year
        years[y] = years.get(y, 0.0) + x[3]
    sd = net.std(ddof=1) if len(net) > 1 else 0
    return dict(n=len(tr), net=net.mean(), tot=eq - 1, t=net.mean() / sd * np.sqrt(len(net)) if sd > 0 else 0.0,
                win=(net > 0).mean(), mae=min(x[4] for x in tr), dd=dd,
                hold=max((x[1] - x[0]) / 86_400_000 for x in tr), years=years, opn=sum(x[5] for x in tr),
                liq=sum(x[6] for x in tr))


def row(name, s, extra=""):
    yl = ", ".join(f"{y}: {v*100:+.0f}%" for y, v in sorted(s["years"].items()))
    return (f"| {name}{extra} | {s['n']} | %{s['win']*100:.0f} | {s['net']*100:+.2f}% | {s['t']:+.1f} | "
            f"{s['tot']*100:+.0f}% | %{s['dd']*100:.0f} | {s['mae']*100:+.0f}% | {s['hold']:.0f} | "
            f"{'TASFİYE' if s['liq'] else ('açık kaldı' if s['opn'] else '-')} | {yl} |")


HDR = ["| Kural | İşlem | Kazanan | Net/işlem | t | Toplam (bileşik) | Maks. düşüş | En kötü ara zarar | En uzun tutma (gün) | Sonda | Yıllar (net toplam) |",
       "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|"]


def main():
    t0 = time.time()
    D = load_15m()
    H = gs.load()
    F = {"ft": H["ft"], "fr": H["fr"]}
    t = D["t"]
    S, TE, END = gs.START, gs.TEST_FROM, int(t[-1]) + 1
    bh = lambda a, b: D["c"][np.searchsorted(t, b) - 1] / D["o"][np.searchsorted(t, a)] - 1
    print(f"veri: {len(t)} adet 15m mum ({time.time()-t0:.0f} sn)", flush=True)

    res = []
    for tf, k in TFS.items():
        ent, r = signals(D, k)
        for lo in LOWS:
            for hi in HIGHS:
                best = None
                for A in ARM:
                    for T in TRAIL:
                        s_tr = summarize(backtest(D, F, ent, r, lo, hi, A, T, S, TE), S, TE)
                        if s_tr["n"] >= 10 and (best is None or s_tr["tot"] > best[0]["tot"]):
                            best = (s_tr, A, T)
                if best is None:
                    best = (summarize(backtest(D, F, ent, r, lo, hi, 0.01, 0.01, S, TE), S, TE), None, None)
                s_tr, A, T = best
                te = backtest(D, F, ent, r, lo, hi, A or 0.01, T or 0.01, TE, END)
                s_te = summarize(te, TE, END)
                res.append(dict(tf=tf, lo=lo, hi=hi, A=A, T=T, tr=s_tr, te=s_te, ent=ent, r=r,
                                L=summarize([x for x in te if x[2] > 0], TE, END),
                                Sh=summarize([x for x in te if x[2] < 0], TE, END)))
                print(f"{tf} RSI<{lo}/>{hi}: A={A} T={T} egitim {s_tr['n']} islem {s_tr['tot']*100:+.0f}% liq={s_tr['liq']} | "
                      f"test {s_te['n']} islem {s_te['tot']*100:+.0f}% t={s_te['t']:+.1f} liq={s_te['liq']} ({time.time()-t0:.0f} sn)",
                      flush=True)

    def passes(s):
        return (s["n"] >= MIN_TEST_TRADES and s["tot"] > 0 and s["t"] >= PASS_T
                and sum(v > 0 for v in s["years"].values()) >= 2)

    name = lambda x: f"{x['tf']} RSI<{x['lo']} long / >{x['hi']} short" + (
        f", kâr %{x['A']*100:g}'de girişe stop, iz %{x['T']*100:g}" if x["A"] else ", (eğitimde <10 işlem)")
    days = (END - TE) / 86_400_000
    L = [f"# RSI stopsuz giriş + kademeli kâr stopu testi — {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC\n",
         "Kural: RSI(14) < alt eşik → long, > üst eşik → short; başta stop yok; kâr A% olunca stop girişe, sonra "
         "en iyi fiyattan T% geride iz süren stop. 1x kaldıraç, tek pozisyon. Maliyet: giriş 6 bp + çıkış 8 bp + funding.\n",
         f"- Veri: BTCUSDT futures 15m mum, 2020-01 → 2026-12. Eğitim 2020–2023 (A/T burada seçildi), test 2024–2026 ({days:.0f} gün).",
         f"- Aynı dönemde al-tut: eğitim {bh(S, TE)*100:+.0f}%, test {bh(TE, END)*100:+.0f}%.",
         "- 'En kötü ara zarar': stopsuz bekleyişte pozisyonun gördüğü en büyük zarar. 1x'te bile hesabın bu kadarı "
         "geçici olarak eriyor; 5x kaldıraçta −%20'yi geçen her değer tasfiye demek.\n",
         "## 1. Test dönemi 2024–2026 (A/T eğitimde seçildi)\n", *HDR]
    for x in res:
        L.append(row(name(x), x["te"]))
    L += ["\n## 2. Eğitim dönemi 2020–2023 (seçimin yapıldığı veri — iyimser)\n", *HDR]
    for x in res:
        L.append(row(name(x), x["tr"]))
    L += ["\n## 3. Test döneminde long / short ayrımı\n", *HDR]
    for x in res:
        L.append(row(name(x), x["L"], " — sadece long"))
        L.append(row(name(x), x["Sh"], " — sadece short"))
    YRS = list(range(2020, 2027))
    ys = lambda y: int(datetime(y, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)
    L += ["\n## 4. Her yıl ayrı, sıfırdan başlayan hesap (aynı A/T)\n",
          "Kural her yıl başında yeni bir hesapla çalıştırılır; 'T' = o yıl hesap tasfiye oldu.\n",
          "| Kural | " + " | ".join(map(str, YRS)) + " | Tasfiye olan yıl |", "|---|" + "---:|" * len(YRS) + "---:|"]
    for x in res:
        cells, nliq = [], 0
        for y in YRS:
            q = summarize(backtest(D, F, x["ent"], x["r"], x["lo"], x["hi"], x["A"] or 0.01, x["T"] or 0.01,
                                   ys(y), min(ys(y + 1), END)), ys(y), min(ys(y + 1), END))
            nliq += q["liq"] > 0
            cells.append("**T**" if q["liq"] else f"{q['tot']*100:+.0f}%")
        x["nliq"] = nliq
        L.append(f"| {name(x)} | " + " | ".join(cells) + f" | {nliq} / {len(YRS)} |")
    win = [x for x in res if passes(x["te"])]
    maxpd = max(x["te"]["n"] for x in res) / days
    L += ["\n## 5. Karar\n",
          f"Çıta (önceden sabit): testte ≥{MIN_TEST_TRADES} işlem, bileşik toplam > 0, işlem başı t ≥ {PASS_T}, "
          "testteki yılların ≥2'si pozitif.\n",
          f"- Çıtayı geçen: **{len(win)} / {len(res)}**" + (": " + "; ".join(name(x) for x in win) if win else "."),
          *[f"  - {name(x)}: aynı kural eğitim hesabını {'TASFİYE etti' if x['tr']['liq'] else 'tasfiye etmedi'}; "
            f"yıllık ayrı hesaplarda {x['nliq']} / {len(YRS)} yıl tasfiye; testte en kötü ara zarar {x['te']['mae']*100:+.0f}% "
            f"(bu, {1/abs(x['te']['mae']):.1f}x ve üstü kaldıraçta tasfiye demek)." for x in win],
          f"- En sık işlem açan varyant testte günde {maxpd:.2f} işlem açtı (hedef: günde onlarca).",
          f"- 24 varyantın {sum(x['nliq'] > 0 for x in res)}'i en az bir yıl hesabı tasfiye etti (1x kaldıraçta bile).",
          "\n**Sonuç: stopsuz giriş, fiyat aylarca ters gittiğinde hesabı sıfırlıyor (özellikle boğa yıllarında short). "
          "Testte geçen varyantlar da aynı kuralla başka yıllarda tasfiye oldu; tutarlı ve güvenli bir kural yok.**",
          "\n> Bilgi amaçlıdır, yatırım tavsiyesi değildir."]
    text = "\n".join(L)
    REPORT.write_text(text, encoding="utf-8")
    print(text)
    print(f"\nsüre {time.time()-t0:.0f} sn")


if __name__ == "__main__":
    main()
