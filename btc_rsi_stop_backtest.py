#!/usr/bin/env python3
"""
btc_rsi_stop_backtest.py — RSI fikrinin STOPLU ve KÂR AL'lı sürümleri (btc_rsi_backtest.py'nin devamı).

Giriş aynı: RSI(14) < ALT → LONG, > UST → SHORT (15m / 1h / 4h / 1d), sinyal mumundan sonraki 15m açılışta.
İki çıkış ailesi:
  K (kâr al):   başlangıç stopu S%, sabit kâr al TP% (limit emir). Aynı mumda ikisi de olursa önce stop.
  İ (iz süren): başlangıç stopu S%, kâr A% olunca stop girişe, sonra en iyi fiyattan T% geride iz süren stop.
S ∈ {1,2,3,5}%, TP ∈ {1,2,3,5,10}%, A ∈ {0.5,1,2,3}%, T ∈ {0.5,1,2,3,5}%.

Yöntem ve çıta (sonuç görülmeden sabit):
  - Her vade+eşik+aile için parametreler sadece 2020–2023 ile seçilir (bileşik toplam getiri), 2024–2026
    ayrı ve sıfırdan başlayan hesapla test edilir. Ayrıca her yıl ayrı hesap.
  - Maliyet: giriş 6 bp, stop çıkışı 8 bp, kâr al (limit) 3 bp; gerçek funding. 1x kaldıraç.
  - Başarı: testte ≥30 işlem, toplam > 0, işlem başı t ≥ 2, testteki yılların ≥2'si pozitif,
    VE yıllık ayrı hesaplarda 7 yılın ≥5'i pozitif, hiç tasfiye yok.

Kullanım: python btc_rsi_stop_backtest.py    Çıktı: ekrana ve docs/RSI_STOPLU_TESTI.md
Bilgi amaçlıdır; yatırım tavsiyesi değildir.
"""
import time
from datetime import datetime, timezone

import numpy as np

import btc_hf_lib as hl
import btc_rsi_backtest as rb
import btc_strategy_gen_slow as gs

REPORT = gs.BASE_DIR / "docs" / "RSI_STOPLU_TESTI.md"
STOPS = (0.01, 0.02, 0.03, 0.05)
TPS = (0.01, 0.02, 0.03, 0.05, 0.10)
COST_TP = hl.LEG["M"]
YRS = list(range(2020, 2027))
MIN_POS_YEARS = 5


def exit_of(D, i, d, S, TP=None, A=None, T=None):
    """Çıkış (indeks, fiyat, MAE, dönem sonu mu, kâr al mı). Stop seviyesi önceki mumlarla kurulur."""
    o, h, l, n = D["o"], D["h"], D["l"], len(D["o"])
    E = o[i]
    fav, adv, op = (h, l, o) if d > 0 else (-l, -h, -o)
    Es = E if d > 0 else -E
    j, w, peak0 = i, 256, Es
    while j < n:
        sl = slice(j, min(j + w, n))
        peak = np.maximum.accumulate(np.r_[peak0, fav[sl]])[:-1]
        stop = np.full(len(peak), Es - E * S)
        if A is not None:
            armed = peak >= Es + E * A
            stop = np.where(armed, np.maximum(np.maximum(stop, Es), peak - np.abs(peak) * T), stop)
        hs = adv[sl] <= stop
        ht = fav[sl] >= Es + E * TP if TP is not None else np.zeros(len(peak), bool)
        hit = np.flatnonzero(hs | ht)
        if len(hit):
            q = hit[0]
            k = j + q
            mae = d * ((l[i:k + 1].min() if d > 0 else h[i:k + 1].max()) / E - 1)
            if hs[q]:                                      # aynı mumda ikisi de olursa önce stop
                px = min(stop[q], op[k])
                return k, (px if d > 0 else -px), mae, False, False
            return k, (Es + E * TP) * (1 if d > 0 else -1), mae, False, True
        peak0 = max(peak0, fav[sl].max())
        j += w
        w *= 2
    mae = d * ((l[i:].min() if d > 0 else h[i:].max()) / E - 1)
    return n - 1, D["c"][-1], mae, True, False


def backtest(D, F, ent, r, lo, hi, p, t0, t1):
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
        k, px, mae, open_end, tp = exit_of(W, i, d, **p)
        if mae <= -(1 - hl.MMR):
            out.append((t[i], t[k], d, -1.0, -1.0, open_end, True))
            break
        fund = F["fr"][(F["ft"] > t[i]) & (F["ft"] <= t[k])].sum()
        cost_out = 0 if open_end else (COST_TP if tp else rb.COST_OUT)
        net = d * (px / W["o"][i] - 1) - rb.COST_IN - cost_out - d * fund
        out.append((t[i], t[k], d, net, mae, open_end, False))
        free = k
    return out


def grids():
    yield "K", [dict(S=s, TP=tp) for s in STOPS for tp in TPS]
    yield "İ", [dict(S=s, A=a, T=tt) for s in STOPS for a in rb.ARM for tt in rb.TRAIL]


def pname(fam, p):
    if fam == "K":
        return f"stop %{p['S']*100:g}, kâr al %{p['TP']*100:g}"
    return f"stop %{p['S']*100:g}, kâr %{p['A']*100:g}'de girişe, iz %{p['T']*100:g}"


def main():
    t0 = time.time()
    D = rb.load_15m()
    H = gs.load()
    F = {"ft": H["ft"], "fr": H["fr"]}
    t = D["t"]
    S, TE, END = gs.START, gs.TEST_FROM, int(t[-1]) + 1
    ys = lambda y: min(int(datetime(y, 1, 1, tzinfo=timezone.utc).timestamp() * 1000), END)
    days = (END - TE) / 86_400_000

    res = []
    for tf, k in rb.TFS.items():
        ent, r = rb.signals(D, k)
        for lo in rb.LOWS:
            for hi in rb.HIGHS:
                for fam, grid in grids():
                    best = None
                    for p in grid:
                        s_tr = rb.summarize(backtest(D, F, ent, r, lo, hi, p, S, TE), S, TE)
                        if s_tr["n"] >= 10 and (best is None or s_tr["tot"] > best[0]["tot"]):
                            best = (s_tr, p)
                    if best is None:
                        continue
                    s_tr, p = best
                    te = backtest(D, F, ent, r, lo, hi, p, TE, END)
                    yr = [rb.summarize(backtest(D, F, ent, r, lo, hi, p, ys(y), ys(y + 1)), ys(y), ys(y + 1))
                          for y in YRS]
                    x = dict(tf=tf, lo=lo, hi=hi, fam=fam, p=p, tr=s_tr, te=rb.summarize(te, TE, END), yr=yr)
                    res.append(x)
                    print(f"{tf} RSI<{lo}/>{hi} {fam} {p}: egitim {s_tr['n']} {s_tr['tot']*100:+.0f}% | test "
                          f"{x['te']['n']} {x['te']['tot']*100:+.0f}% t={x['te']['t']:+.1f} ({time.time()-t0:.0f} sn)",
                          flush=True)

    def passes(x):
        s = x["te"]
        return (s["n"] >= rb.MIN_TEST_TRADES and s["tot"] > 0 and s["t"] >= rb.PASS_T
                and sum(v > 0 for v in s["years"].values()) >= 2
                and sum(q["tot"] > 0 for q in x["yr"]) >= MIN_POS_YEARS and not any(q["liq"] for q in x["yr"]))

    name = lambda x: f"{x['tf']} RSI<{x['lo']} / >{x['hi']}, {pname(x['fam'], x['p'])}"
    bh = lambda a, b: D["c"][np.searchsorted(t, b) - 1] / D["o"][np.searchsorted(t, a)] - 1
    L = [f"# RSI — stoplu ve kâr al'lı sürümler — {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC\n",
         "Giriş: RSI(14) < alt eşik → long, > üst eşik → short. İki çıkış ailesi: **K** = başlangıç stopu + sabit kâr al; "
         "**İ** = başlangıç stopu + kâr gelince girişe stop + iz süren stop. 1x, tek pozisyon.\n",
         f"- Veri: BTCUSDT futures 15m, 2020-01 → 2026-12. Parametreler 2020–2023'te seçildi; 2024–2026 ayrı hesapla test ({days:.0f} gün).",
         f"- Al-tut: eğitim {bh(S, TE)*100:+.0f}%, test {bh(TE, END)*100:+.0f}%.",
         "- Maliyet: giriş 6 bp, stop çıkışı 8 bp, kâr al 3 bp, funding. Aynı mumda stop ve kâr al → önce stop.\n",
         "## 1. Test dönemi 2024–2026\n", *rb.HDR]
    for x in res:
        L.append(rb.row(name(x), x["te"]))
    L += ["\n## 2. Eğitim dönemi 2020–2023 (seçim verisi — iyimser)\n", *rb.HDR]
    for x in res:
        L.append(rb.row(name(x), x["tr"]))
    L += ["\n## 3. Her yıl ayrı, sıfırdan başlayan hesap\n",
          "| Kural | " + " | ".join(map(str, YRS)) + " | Pozitif yıl |", "|---|" + "---:|" * (len(YRS) + 1)]
    for x in res:
        cells = ["**T**" if q["liq"] else f"{q['tot']*100:+.0f}% ({q['n']})" for q in x["yr"]]
        L.append(f"| {name(x)} | " + " | ".join(cells) + f" | {sum(q['tot'] > 0 for q in x['yr'])} / {len(YRS)} |")
    win = [x for x in res if passes(x)]
    te_tot = np.array([x["te"]["tot"] for x in res])
    tr_tot = np.array([x["tr"]["tot"] for x in res])
    maxpd = max(x["te"]["n"] for x in res) / days
    L += ["\n## 4. Karar\n",
          f"Çıta (önceden sabit): testte ≥{rb.MIN_TEST_TRADES} işlem, toplam > 0, t ≥ {rb.PASS_T}, testteki yılların ≥2'si pozitif; "
          f"yıllık ayrı hesaplarda ≥{MIN_POS_YEARS}/{len(YRS)} yıl pozitif, tasfiye yok.\n",
          f"- Varyant sayısı: {len(res)} (her biri eğitimde {len(STOPS)*len(TPS)} veya {len(STOPS)*len(rb.ARM)*len(rb.TRAIL)} parametre arasından seçildi).",
          f"- Eğitimde pozitif: {int((tr_tot > 0).sum())} / {len(res)}; testte pozitif: {int((te_tot > 0).sum())} / {len(res)}; "
          f"medyan test toplamı {np.median(te_tot)*100:+.0f}%.",
          f"- Çıtayı geçen: **{len(win)} / {len(res)}**" + (": " + "; ".join(name(x) for x in win) if win else "."),
          f"- En sık işlem açan varyant testte günde {maxpd:.2f} işlem açtı.",
          "\n> Bilgi amaçlıdır, yatırım tavsiyesi değildir."]
    text = "\n".join(L)
    REPORT.write_text(text, encoding="utf-8")
    print(text)
    print(f"\nsüre {time.time()-t0:.0f} sn")


if __name__ == "__main__":
    main()
