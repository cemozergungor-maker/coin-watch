#!/usr/bin/env python3
"""
btc_ind15.py — Çok indikatörlü oylama (15 dakikalık LONG/SHORT sinyali için). Canlı sistem (btc_trend.py)
ve backtest (btc_multi15_backtest.py) aynı kodu kullanır.

15 indikatörün her biri her mumda +1 (yukarı), −1 (aşağı) veya 0 (kararsız) oy verir; skor = oyların toplamı.
  Supertrend(10,3) · EMA20/EMA50 · EMA200 · MACD(12,26,9) histogramı · RSI14 · Stoch RSI K/D ·
  Bollinger %b · ADX/DI · Ichimoku bulutu · Günlük VWAP · OBV/EMA20 · Alıcı payı (taker) · CCI20 ·
  MFI14 · Williams %R
Sinyal: skor eşiği yukarı (aşağı) keserse LONG (SHORT); 1h Supertrend aynı yönde olmalı, RSI aşırı bölgede
olmamalı. Stop: 15m Supertrend seviyesi (ATR ile sınırlı), TP1/TP2 R katları (btc_signals.levels).

Bilgi amaçlıdır; yatırım tavsiyesi değildir.
"""
import numpy as np

import btc_patterns as bp

NAMES = ["Supertrend", "EMA20/50", "EMA200", "MACD", "RSI14", "StochRSI", "Bollinger %b", "ADX/DI",
         "Ichimoku", "VWAP (gün)", "OBV", "Alıcı payı", "CCI20", "MFI14", "Williams %R"]
PAT_NAMES = ["Mum formasyonu", "Grafik formasyonu"]
WARMUP = 260


def ema(x, n):
    out = np.empty(len(x))
    a = 2 / (n + 1)
    out[0] = x[0]
    for i in range(1, len(x)):
        out[i] = a * x[i] + (1 - a) * out[i - 1]
    return out


def wilder(x, n):
    """Wilder ortalaması; ilk n değerin basit ortalamasıyla başlar (n-1. indeks)."""
    out = np.full(len(x), np.nan)
    if len(x) < n:
        return out
    out[n - 1] = x[:n].mean()
    for i in range(n, len(x)):
        out[i] = (out[i - 1] * (n - 1) + x[i]) / n
    return out


def roll(x, n, fn):
    out = np.full(len(x), np.nan)
    if len(x) >= n:
        w = np.lib.stride_tricks.sliding_window_view(x, n)
        out[n - 1:] = fn(w, axis=1)
    return out


def supertrend(h, l, c, n=10, m=3.0):
    """btc_trend.supertrend_series ile aynı: (seviye, yön, ATR) dizileri."""
    N = len(c)
    tr = np.r_[h[0] - l[0], np.maximum(h[1:] - l[1:], np.maximum(abs(h[1:] - c[:-1]), abs(l[1:] - c[:-1])))]
    atr = wilder(tr, n)
    lvl, dr = np.full(N, np.nan), np.zeros(N, dtype=int)
    fu = fl = None
    d = 1
    for i in range(n - 1, N):
        hl = (h[i] + l[i]) / 2
        bu, bl = hl + m * atr[i], hl - m * atr[i]
        if fu is None:
            fu, fl = bu, bl
        else:
            pc = c[i - 1]
            fu = bu if (bu < fu or pc > fu) else fu
            fl = bl if (bl > fl or pc < fl) else fl
            if d == 1 and c[i] < fl:
                d = -1
            elif d == -1 and c[i] > fu:
                d = 1
        lvl[i], dr[i] = (fl if d == 1 else fu), d
    return lvl, dr, atr


def rsi(c, n=14):
    d = np.diff(c, prepend=c[0])
    g, s = wilder(np.maximum(d, 0)[1:], n), wilder(np.maximum(-d, 0)[1:], n)
    r = 100 - 100 / (1 + g / np.where(s == 0, 1e-12, s))
    return np.r_[np.nan, r]


def indicators(t, o, h, l, c, v, tb, patterns=False):
    """Tüm indikatörler ve oyları. Dönüş: dict (değerler) ve oy matrisi V [N x 15] (formasyonlarla N x 17)."""
    N = len(c)
    st_lvl, st_dir, atr = supertrend(h, l, c)
    e20, e50, e200 = ema(c, 20), ema(c, 50), ema(c, 200)
    macd = ema(c, 12) - ema(c, 26)
    hist = macd - ema(macd, 9)
    r = rsi(c)
    rr = np.nan_to_num(r, nan=50.0)
    lo14, hi14 = roll(rr, 14, np.min), roll(rr, 14, np.max)
    stoch = np.where(hi14 > lo14, (rr - lo14) / np.where(hi14 > lo14, hi14 - lo14, 1) * 100, 50)
    k = roll(np.nan_to_num(stoch, nan=50.0), 3, np.mean)
    dd = roll(np.nan_to_num(k, nan=50.0), 3, np.mean)
    mid, sd = roll(c, 20, np.mean), roll(c, 20, np.std)
    pb = (c - (mid - 2 * sd)) / np.where(sd > 0, 4 * sd, np.nan)
    # ADX / DI (Wilder)
    up, dn = np.r_[0, h[1:] - h[:-1]], np.r_[0, l[:-1] - l[1:]]
    pdm = np.where((up > dn) & (up > 0), up, 0.0)
    mdm = np.where((dn > up) & (dn > 0), dn, 0.0)
    tr = np.r_[h[0] - l[0], np.maximum(h[1:] - l[1:], np.maximum(abs(h[1:] - c[:-1]), abs(l[1:] - c[:-1])))]
    atr14 = wilder(tr[1:], 14)
    pdi = 100 * wilder(pdm[1:], 14) / atr14
    mdi = 100 * wilder(mdm[1:], 14) / atr14
    dx = 100 * abs(pdi - mdi) / np.where(pdi + mdi > 0, pdi + mdi, np.nan)
    adx = np.r_[np.nan, np.full(13, np.nan), wilder(dx[13:], 14)] if N > 28 else np.full(N, np.nan)
    pdi, mdi = np.r_[np.nan, pdi], np.r_[np.nan, mdi]
    # Ichimoku (bulut 26 mum ileri kaydırılmış: bugünkü bulut 26 mum önceki değerlerden)
    tenkan = (roll(h, 9, np.max) + roll(l, 9, np.min)) / 2
    kijun = (roll(h, 26, np.max) + roll(l, 26, np.min)) / 2
    sa = (tenkan + kijun) / 2
    sb = (roll(h, 52, np.max) + roll(l, 52, np.min)) / 2
    sa, sb = np.r_[np.full(26, np.nan), sa[:-26]], np.r_[np.full(26, np.nan), sb[:-26]]
    ctop, cbot = np.fmax(sa, sb), np.fmin(sa, sb)
    # Günlük VWAP (UTC gün başından)
    day = t // 86_400_000
    tp = (h + l + c) / 3
    newday = np.r_[True, day[1:] != day[:-1]]
    grp = np.cumsum(newday) - 1
    starts = np.flatnonzero(newday)
    cpv, cv = np.cumsum(tp * v), np.cumsum(v)
    base_pv = np.r_[0, cpv][starts][grp]
    base_v = np.r_[0, cv][starts][grp]
    vwap = (cpv - base_pv) / np.where(cv - base_v > 0, cv - base_v, np.nan)
    obv = np.cumsum(np.sign(np.diff(c, prepend=c[0])) * v)
    obv_e = ema(obv, 20)
    vs, tbs = roll(v, 3, np.sum), roll(tb, 3, np.sum)
    taker = tbs / np.where(vs > 0, vs, np.nan)
    mad = roll(tp, 20, lambda w, axis: np.mean(abs(w - w.mean(axis=1, keepdims=True)), axis=axis))
    cci = (tp - roll(tp, 20, np.mean)) / np.where(mad > 0, 0.015 * mad, np.nan)
    mf = tp * v
    dtp = np.diff(tp, prepend=tp[0])
    pmf, nmf = roll(np.where(dtp > 0, mf, 0.0), 14, np.sum), roll(np.where(dtp < 0, mf, 0.0), 14, np.sum)
    mfi = 100 - 100 / (1 + pmf / np.where(nmf > 0, nmf, np.nan))
    mfi = np.where((nmf == 0) & (pmf > 0), 100, mfi)
    hh, ll = roll(h, 14, np.max), roll(l, 14, np.min)
    wr = -100 * (hh - c) / np.where(hh > ll, hh - ll, np.nan)

    sgn = lambda cond_up, cond_dn: np.where(cond_up, 1, np.where(cond_dn, -1, 0))
    with np.errstate(invalid="ignore"):
        V = np.column_stack([
            st_dir,
            sgn(e20 > e50, e20 < e50),
            sgn(c > e200, c < e200),
            sgn(hist > 0, hist < 0),
            sgn(r > 55, r < 45),
            sgn(k > dd, k < dd),
            sgn(pb > 0.5, pb < 0.5),
            sgn((adx > 20) & (pdi > mdi), (adx > 20) & (mdi > pdi)),
            sgn(c > ctop, c < cbot),
            sgn(c > vwap, c < vwap),
            sgn(obv > obv_e, obv < obv_e),
            sgn(taker > 0.52, taker < 0.48),
            sgn(cci > 0, cci < 0),
            sgn(mfi > 50, mfi < 50),
            sgn(wr > -50, wr < -50),
        ]).astype(int)
    pat_names = None
    if patterns:
        cv, cn = bp.candles(o, h, l, c, e20)
        gv, gn = bp.chart(h, l, c, atr)
        V = np.column_stack([V, cv, gv])
        pat_names = [a + b for a, b in zip(cn, gn)]
    V[:WARMUP] = 0
    vals = dict(st=st_lvl, st_dir=st_dir, atr=atr, ema20=e20, ema50=e50, ema200=e200, macd=hist, rsi=r,
                stoch_k=k, stoch_d=dd, bb_mid=mid, bb_up=mid + 2 * sd, bb_lo=mid - 2 * sd, pb=pb, adx=adx,
                pdi=pdi, mdi=mdi, cloud_top=ctop, cloud_bot=cbot, vwap=vwap, obv=obv, taker=taker, cci=cci,
                mfi=mfi, wr=wr, pat_names=pat_names)
    return vals, V


def signal_at(score, rsi_v, trend_dir, i, thr, rsi_long_max=75, rsi_short_min=25):
    """i. mumda yeni sinyal: +1 / −1 / 0. Skor eşiği bu mumda kesilmiş olmalı."""
    if i < 1:
        return 0
    if score[i] >= thr > score[i - 1] and trend_dir == 1 and rsi_v[i] < rsi_long_max:
        return 1
    if score[i] <= -thr < score[i - 1] and trend_dir == -1 and rsi_v[i] > rsi_short_min:
        return -1
    return 0


def from_klines(K):
    """btc_signals.parse formatındaki mum listesinden diziler."""
    a = {f: np.array([k[f] for k in K], dtype=float) for f in ("o", "h", "l", "c", "v", "tb")}
    a["t"] = np.array([k["t"] for k in K], dtype=np.int64)
    return a


def vote_lines(vals, V, i):
    """Telegram için indikatör listesi (değer + oy)."""
    show = [("Supertrend", vals["st"][i]), ("EMA20/50", f"{vals['ema20'][i]:,.0f}/{vals['ema50'][i]:,.0f}"),
            ("EMA200", vals["ema200"][i]), ("MACD", f"{vals['macd'][i]:+.1f}"), ("RSI14", f"{vals['rsi'][i]:.1f}"),
            ("StochRSI", f"K{vals['stoch_k'][i]:.0f}/D{vals['stoch_d'][i]:.0f}"),
            ("Bollinger %b", f"{vals['pb'][i]:.2f}"),
            ("ADX/DI", f"{vals['adx'][i]:.0f} (+{vals['pdi'][i]:.0f}/−{vals['mdi'][i]:.0f})"),
            ("Ichimoku", f"bulut {vals['cloud_bot'][i]:,.0f}–{vals['cloud_top'][i]:,.0f}"),
            ("VWAP (gün)", vals["vwap"][i]), ("OBV", "EMA20 üstü" if V[i, 10] > 0 else "EMA20 altı"),
            ("Alıcı payı", f"%{vals['taker'][i] * 100:.0f}"), ("CCI20", f"{vals['cci'][i]:+.0f}"),
            ("MFI14", f"{vals['mfi'][i]:.0f}"), ("Williams %R", f"{vals['wr'][i]:.0f}")]
    if V.shape[1] > len(NAMES):
        pn = vals["pat_names"][i] if vals.get("pat_names") else []
        show += [("Formasyon", ", ".join(pn) if pn else "yok"), ("", "")]
    out = []
    for j, (name, val) in enumerate(show):
        if not name:
            continue
        if name == "Formasyon":
            m = int(V[i, len(NAMES)] + V[i, len(NAMES) + 1])
            out.append(f"{'▲' if m > 0 else '▼' if m < 0 else '–'} Formasyon: {val}")
            continue
        mark = "▲" if V[i, j] > 0 else "▼" if V[i, j] < 0 else "–"
        out.append(f"{mark} {name}: {val:,.0f}" if isinstance(val, (float, np.floating)) else f"{mark} {name}: {val}")
    return out
