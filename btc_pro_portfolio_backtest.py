#!/usr/bin/env python3
"""
btc_pro_portfolio_backtest.py — Bilinen "profesyonel" günlük strateji aileleri, 10 coinlik portföy.
Daha önce test edilmemiş aileler (trend portföyü, kesitsel momentum, fonlama, RSI, ORB vb. ayrı raporlarda).

Aileler ve ızgara (sonuç görülmeden sabit, toplam 26 ayar):
  A Donchian/Turtle kırılımı: kapanış son N günün en yüksek kapanışının üstünde → LONG, son M günün en düşüğünün
    altında → çık (LS: altında SHORT, üstünde çık). (N,M) ∈ {(20,10),(55,20)} × {LO, LS} × boyut {eşit, oynaklık paritesi}.
  B Oynaklık hedefli trend (vol-managed TSMOM): son L günün getirisi > 0 → LONG (LS: < 0 → SHORT), sonra portföy
    20 günlük gerçekleşen oynaklığı hedefe çekilir (yıllık %20 veya %40), ölçek ≤ 1 (kaldıraç yok).
    L ∈ {20, 60} × {LO, LS} × hedef {20, 40}.
  C EMA kesişimi: EMA hızlı > EMA yavaş → LONG (LS: altında SHORT). (20,100), (50,200) × {LO, LS}.
  D Çift ticareti (BTC'ye karşı ortalamaya dönüş): her altcoin için log(alt/BTC) z-skoru (L günlük ort./std).
    z > +E → alt SHORT + BTC LONG, z < −E → alt LONG + BTC SHORT; z işaret değiştirince çık. Piyasa nötr.
    L ∈ {20, 60} × E ∈ {1.5, 2.0}. Her çift sermayenin 1/9'u (bacak başı yarısı).
  E Rejim filtresi: BTC kapanışı MA(K)'nın üstündeyse 10 coin eşit ağırlık LONG, değilse nakit. K ∈ {100, 200}.

Ortak: karar gün kapanışında, pozisyon ertesi gün (≈ kapanış fiyatı). Toplam brüt pozisyon ≤ 1 (kaldıraçsız).
  Maliyet: |Δağırlık| × %0.06 (taker + kayma). Gerçek perp funding (long öder, short alır).
  Oynaklık paritesi: ağırlık_k = 0.1 × (%60 / 20 günlük yıllık oynaklık_k), toplam brüt > 1 ise orantılı küçültülür.
Seçim: 26 ayar içinden eğitim (2020–2023) Sharpe'ı en yüksek; ayrıca her ailenin eğitimde en iyisi. Test (2024–2026)
  dokunulmadan.
Çıta (trend portföyü ile aynı): test Sharpe ≥ 0.5, yıllık getiri > 0, en büyük düşüş al-tut'tan küçük, test yıllarının
  ≥ 2'si pozitif. Genel seçilen geçerse "aday"; sadece bir ailenin en iyisi geçerse çoklu deneme uyarısıyla "zayıf aday".

Kullanım: python btc_pro_portfolio_backtest.py   Çıktı: ekrana ve docs/PRO_STRATEJI_TESTI.md
Bilgi amaçlıdır; yatırım tavsiyesi değildir.
"""
import sys
from datetime import datetime, timezone

import numpy as np

import btc_patterns_backtest as pb
import btc_strategy_gen_slow as gs
import btc_trend_portfolio_backtest as tp

REPORT = gs.BASE_DIR / "docs" / "PRO_STRATEJI_TESTI.md"
DAY = 86_400_000
COST = (0.05 + 0.01) / 100
COINS = list(pb.COINS)
NC = len(COINS)
BTC = COINS.index("BTCUSDT")


def matrices():
    data = {s: tp.daily(s) for s in COINS}
    all_days = np.arange(min(d[0][0] for d in data.values()), max(d[0][-1] for d in data.values()) + 1)
    all_days = all_days[all_days >= gs.START // DAY]
    T = len(all_days)
    C = np.full((NC, T), np.nan)
    F = np.zeros((NC, T))
    for k, s in enumerate(COINS):
        days, o, c, fs = data[s]
        j = np.searchsorted(all_days, days)
        ok = (j < T) & (days >= all_days[0])
        C[k, j[ok]], F[k, j[ok]] = c[ok], fs[ok]
    R = np.full_like(C, np.nan)
    R[:, 1:] = C[:, 1:] / C[:, :-1] - 1
    return all_days, C, np.nan_to_num(R), F


def run(W, R, F):
    """W: gün t kapanışında hedeflenen ağırlıklar (coin × T). t+1 getirisine uygulanır."""
    pos = np.zeros_like(W)
    pos[:, 1:] = W[:, :-1]
    turn = np.abs(np.diff(np.c_[np.zeros(NC), pos], axis=1))
    r = (R * pos - F * pos - turn * COST).sum(0)
    return r, turn.sum()


def roll_max(x, n):
    out = np.full_like(x, np.nan)
    for t in range(n - 1, x.shape[1]):
        out[:, t] = np.max(x[:, t - n + 1:t + 1], axis=1)
    return out


def roll_min(x, n):
    return -roll_max(-x, n)


def vol20(R):
    v = np.full_like(R, np.nan)
    for t in range(20, R.shape[1]):
        v[:, t] = R[:, t - 19:t + 1].std(axis=1, ddof=1) * np.sqrt(365)
    return v


def cap_gross(W):
    g = np.abs(W).sum(0)
    return W / np.maximum(g, 1.0)


def ema(x, n):
    a = 2 / (n + 1)
    out = np.full_like(x, np.nan)
    for k in range(x.shape[0]):
        m = np.nan
        for t in range(x.shape[1]):
            v = x[k, t]
            if np.isnan(v):
                continue
            m = v if np.isnan(m) else a * v + (1 - a) * m
            out[k, t] = m
    return out


def size(sig, C, V, mode):
    live = np.isfinite(C)
    if mode == "eq":
        W = sig * 0.1
    else:
        W = sig * 0.1 * np.where(np.isfinite(V) & (V > 0), 0.6 / V, 0.0)
    return cap_gross(np.where(live, W, 0.0))


def donchian(C, V, N, M, mode, side):
    hi_n, lo_n = roll_max(C, N), roll_min(C, N)
    hi_m, lo_m = roll_max(C, M), roll_min(C, M)
    sig = np.zeros_like(C)
    s = np.zeros(NC)
    for t in range(1, C.shape[1]):
        c = C[:, t]
        for k in range(NC):
            if np.isnan(c[k]) or np.isnan(hi_n[k, t - 1]):
                s[k] = 0
                continue
            if s[k] == 1 and c[k] < lo_m[k, t - 1]:
                s[k] = 0
            elif s[k] == -1 and c[k] > hi_m[k, t - 1]:
                s[k] = 0
            if s[k] == 0:
                if c[k] > hi_n[k, t - 1]:
                    s[k] = 1
                elif side == "LS" and c[k] < lo_n[k, t - 1]:
                    s[k] = -1
        sig[:, t] = s
    return size(sig, C, V, mode)


def tsmom_vt(C, R, F, L, side, target):
    sig = np.zeros_like(C)
    past = np.full_like(C, np.nan)
    past[:, L:] = C[:, L:] / C[:, :-L] - 1
    sig = np.where(past > 0, 1.0, -1.0 if side == "LS" else 0.0)
    sig = np.where(np.isfinite(past), sig, 0.0)
    W = size(sig, C, None, "eq")
    r_u, _ = run(W, R, F)                                  # ölçeksiz getiri (geçmiş oynaklık için)
    scale = np.ones(C.shape[1])
    for t in range(21, C.shape[1]):
        v = r_u[t - 19:t + 1].std(ddof=1) * np.sqrt(365)   # t gününe kadar (t dahil) bilinen
        scale[t] = min(1.0, target / v) if v > 0 else 1.0
    return W * scale


def ema_cross(C, f, s, side):
    ef, es = ema(C, f), ema(C, s)
    sig = np.where(ef > es, 1.0, -1.0 if side == "LS" else 0.0)
    n_obs = np.cumsum(np.isfinite(C), axis=1)
    sig = np.where(np.isfinite(C) & (n_obs >= s), sig, 0.0)
    return size(sig, C, None, "eq")


def pairs(C, L, E):
    W = np.zeros_like(C)
    alts = [k for k in range(NC) if k != BTC]
    w = 1 / len(alts) / 2
    for k in alts:
        lr = np.log(C[k] / C[BTC])
        st = 0
        for t in range(L, C.shape[1]):
            win = lr[t - L + 1:t + 1]
            if np.isnan(win).any():
                st = 0
                continue
            sd = win.std(ddof=1)
            z = (lr[t] - win.mean()) / sd if sd > 0 else 0
            if st == 0:
                st = -1 if z > E else (1 if z < -E else 0)
            elif (st == -1 and z <= 0) or (st == 1 and z >= 0):
                st = 0
            W[k, t] += st * w
            W[BTC, t] -= st * w
    return W


def regime(C, K):
    ma = np.full(C.shape[1], np.nan)
    b = C[BTC]
    for t in range(K - 1, len(b)):
        ma[t] = np.nanmean(b[t - K + 1:t + 1])
    on = (b > ma).astype(float)
    W = np.where(np.isfinite(C), 0.1, 0.0) * on
    return cap_gross(W)


def main():
    days, C, R, F = matrices()
    V = vol20(R)
    S = {}
    for (N, M) in ((20, 10), (55, 20)):
        for side in ("LO", "LS"):
            for mode in ("eq", "vp"):
                S[("A Donchian", f"{N}/{M} {side} {'eşit' if mode == 'eq' else 'oyn.parite'}")] = donchian(C, V, N, M, mode, side)
    for L in (20, 60):
        for side in ("LO", "LS"):
            for tg in (0.2, 0.4):
                S[("B Oyn.hedefli trend", f"L={L} {side} hedef %{tg * 100:.0f}")] = tsmom_vt(C, R, F, L, side, tg)
    for f, s in ((20, 100), (50, 200)):
        for side in ("LO", "LS"):
            S[("C EMA kesişimi", f"{f}/{s} {side}")] = ema_cross(C, f, s, side)
    for L in (20, 60):
        for E in (1.5, 2.0):
            S[("D Çift (alt/BTC)", f"L={L} z={E}")] = pairs(C, L, E)
    for K in (100, 200):
        S[("E Rejim filtresi", f"BTC>MA{K}")] = regime(C, K)

    te0 = gs.TEST_FROM // DAY
    trm, tem = days < te0, days >= te0
    res = {}
    for key, W in S.items():
        r, turns = run(W, R, F)
        res[key] = dict(tr=tp.stats(r[trm], days[trm]), te=tp.stats(r[tem], days[tem]), full=tp.stats(r, days),
                        tpm=turns / (len(days) / 30.4))
    rb = np.where(np.isfinite(C), R, 0).sum(0) * 0.1
    B = dict(tr=tp.stats(rb[trm], days[trm]), te=tp.stats(rb[tem], days[tem]), full=tp.stats(rb, days), tpm=0)

    def passes(x):
        s = x["te"]
        return (s["sharpe"] >= 0.5 and s["cagr"] > 0 and s["dd"] < B["te"]["dd"]
                and sum(v > 0 for v in s["years"].values()) >= 2)

    best = max(res, key=lambda k: res[k]["tr"]["sharpe"])
    fams = sorted({k[0] for k in res})
    fbest = {f: max((k for k in res if k[0] == f), key=lambda k: res[k]["tr"]["sharpe"]) for f in fams}
    pc = lambda x: f"%{x * 100:+.1f}"
    YR = tp.YEARS
    L_ = [f"# Profesyonel strateji aileleri — 10 coinlik portföy — {datetime.now(timezone.utc):%Y-%m-%d}\n",
          "Kural, ızgara ve çıta: `btc_pro_portfolio_backtest.py` başındaki açıklama (sonuç görülmeden yazıldı). "
          "Günlük, kaldıraçsız, maliyet %0.06/değişim + gerçek funding. Eğitim 2020–2023, test 2024–2026.\n",
          "## Karar\n",
          f"- Genel seçilen (eğitim Sharpe en yüksek): **{best[0]} — {best[1]}** → test yıllık {pc(res[best]['te']['cagr'])}, "
          f"Sharpe {res[best]['te']['sharpe']:.2f}, düşüş %{res[best]['te']['dd'] * 100:.0f} (al-tut %{B['te']['dd'] * 100:.0f}) → "
          + ("**ÇITAYI GEÇTİ (aday)**" if passes(res[best]) else "**çıtayı geçmedi**")]
    for f in fams:
        k = fbest[f]
        L_.append(f"- {f} ailesinin eğitimde en iyisi **{k[1]}** → test yıllık {pc(res[k]['te']['cagr'])}, Sharpe "
                  f"{res[k]['te']['sharpe']:.2f}, düşüş %{res[k]['te']['dd'] * 100:.0f} → "
                  + ("geçti (zayıf aday: 5 aile denendi)" if passes(res[k]) else "geçmedi"))
    L_.append(f"- Testte çıtayı geçen ayar sayısı (seçimden bağımsız, sadece bilgi): {sum(passes(x) for x in res.values())} / {len(res)}")
    L_ += ["", "## Tüm ayarlar\n",
           "| Aile | Ayar | Eğitim yıllık | Eğitim Sharpe | **Test yıllık** | **Test Sharpe** | Test düşüş | "
           + " | ".join(str(y) for y in YR) + " | Değişim/ay |",
           "|---|---|---:|---:|---:|---:|---:|" + "---:|" * len(YR) + "---:|"]
    rows = [(k[0], k[1], res[k]) for k in res] + [("—", "Al-tut (eşit ağırlık)", B)]
    for f, n, x in rows:
        yrs = x["full"]["years"]
        mark = " ⭐" if (f, n) == best else (" •" if (f, n) in fbest.values() else "")
        L_.append(f"| {f} | {n}{mark} | {pc(x['tr']['cagr'])} | {x['tr']['sharpe']:.2f} | **{pc(x['te']['cagr'])}** | "
                  f"**{x['te']['sharpe']:.2f}** | %{x['te']['dd'] * 100:.0f} | "
                  + " | ".join(pc(yrs[y]) if y in yrs else "–" for y in YR) + f" | {x['tpm']:.1f} |")
    L_ += ["", "⭐ genel seçilen, • ailenin eğitimde en iyisi. Değişim/ay: aylık toplam |Δağırlık| (1 = portföyün tamamı).",
           "", "> Bilgi amaçlıdır, yatırım tavsiyesi değildir."]
    txt = "\n".join(L_)
    REPORT.write_text(txt, encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    main()
