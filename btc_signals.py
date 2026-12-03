"""
btc_signals.py — canlı izleyici (btc_trend.py) ve backtest (btc_backtest.py) için ortak kod.

Göstergeler, giriş kuralı ve stop/hedef hesabı burada; iki taraf da aynı kuralları kullanır.
"""
import time

import requests

HOSTS = ["https://data-api.binance.vision", "https://api.binance.com"]


# --------------------------------------------------------------------------- #
# Veri
# --------------------------------------------------------------------------- #
def parse(k):
    return dict(t=k[0], o=float(k[1]), h=float(k[2]), l=float(k[3]), c=float(k[4]),
                v=float(k[5]), ct=k[6], q=float(k[7]), tb=float(k[9]))


def klines(sym, interval, limit=200, start=None, log=None):
    last = None
    params = {"symbol": sym, "interval": interval, "limit": limit}
    if start is not None:
        params["startTime"] = int(start)
    for h in HOSTS:
        try:
            r = requests.get(f"{h}/api/v3/klines", params=params, timeout=20)
            d = r.json()
            if r.status_code == 200 and isinstance(d, list):
                return [parse(k) for k in d]
            last = d
        except (requests.RequestException, ValueError) as e:
            last = e
    if log:
        log.warning("Veri alinamadi %s %s: %s", sym, interval, last)
    return None


def history(sym, interval, days):
    """Son `days` günün mumlarını sayfa sayfa çeker (backtest için)."""
    start = (time.time() - days * 86400) * 1000
    out = []
    while True:
        part = klines(sym, interval, 1000, start)
        if not part:
            break
        out += part
        if len(part) < 1000:
            break
        start = part[-1]["t"] + 1
        time.sleep(0.2)
    return out


# --------------------------------------------------------------------------- #
# Gösterge serileri (hepsi nedensel: i. değer sadece 0..i mumlarını kullanır)
# --------------------------------------------------------------------------- #
def ema_series(vals, n):
    k = 2 / (n + 1)
    if len(vals) < n:
        return [None] * len(vals)
    e = sum(vals[:n]) / n
    out = [None] * (n - 1) + [e]
    for x in vals[n:]:
        e = x * k + e * (1 - k)
        out.append(e)
    return out


def rsi_series(c, n=14):
    out = [None] * len(c)
    if len(c) <= n:
        return out
    g = l = 0.0
    for i in range(1, n + 1):
        d = c[i] - c[i - 1]
        g += max(d, 0)
        l += max(-d, 0)
    g /= n
    l /= n
    out[n] = 100.0 if l == 0 else 100 - 100 / (1 + g / l)
    for i in range(n + 1, len(c)):
        d = c[i] - c[i - 1]
        g = (g * (n - 1) + max(d, 0)) / n
        l = (l * (n - 1) + max(-d, 0)) / n
        out[i] = 100.0 if l == 0 else 100 - 100 / (1 + g / l)
    return out


def true_range(K):
    return [K[0]["h"] - K[0]["l"]] + [max(K[i]["h"] - K[i]["l"], abs(K[i]["h"] - K[i - 1]["c"]),
                                         abs(K[i]["l"] - K[i - 1]["c"])) for i in range(1, len(K))]


def supertrend_series(K, n=10, m=3.0):
    """Her mum için (seviye, yön, ATR); ilk n-1 mum None."""
    tr = true_range(K)
    out = [None] * len(K)
    if len(K) < n:
        return out
    atr = sum(tr[:n]) / n
    fu = fl = None
    d = 1
    for i in range(n - 1, len(K)):
        if i >= n:
            atr = (atr * (n - 1) + tr[i]) / n
        hl = (K[i]["h"] + K[i]["l"]) / 2
        bu, bl = hl + m * atr, hl - m * atr
        if fu is None:
            fu, fl = bu, bl
        else:
            pc = K[i - 1]["c"]
            fu = bu if (bu < fu or pc > fu) else fu
            fl = bl if (bl > fl or pc < fl) else fl
            if d == 1 and K[i]["c"] < fl:
                d = -1
            elif d == -1 and K[i]["c"] > fu:
                d = 1
        out[i] = (fl if d == 1 else fu, d, atr)
    return out


def adx_series(K, n=14):
    """Wilder ADX. Değer < 20: yatay piyasa, > 25: trend."""
    out = [None] * len(K)
    if len(K) < 2 * n + 1:
        return out
    tr = true_range(K)
    pdm = [0.0] + [max(K[i]["h"] - K[i - 1]["h"], 0) if K[i]["h"] - K[i - 1]["h"] > K[i - 1]["l"] - K[i]["l"] else 0.0
                   for i in range(1, len(K))]
    mdm = [0.0] + [max(K[i - 1]["l"] - K[i]["l"], 0) if K[i - 1]["l"] - K[i]["l"] > K[i]["h"] - K[i - 1]["h"] else 0.0
                   for i in range(1, len(K))]
    atr, p, m = sum(tr[1:n + 1]), sum(pdm[1:n + 1]), sum(mdm[1:n + 1])
    dx = []
    for i in range(n, len(K)):
        if i > n:
            atr = atr - atr / n + tr[i]
            p = p - p / n + pdm[i]
            m = m - m / n + mdm[i]
        pdi = 100 * p / atr if atr else 0
        mdi = 100 * m / atr if atr else 0
        dx.append(100 * abs(pdi - mdi) / (pdi + mdi) if pdi + mdi else 0)
        if len(dx) == n:
            adx = sum(dx) / n
            out[i] = adx
        elif len(dx) > n:
            adx = (adx * (n - 1) + dx[-1]) / n
            out[i] = adx
    return out


def taker_ratio(K, i, n=3):
    """Son n mumda piyasa emriyle alınan hacmin toplam hacme oranı (0.5 = dengede)."""
    s = K[max(0, i - n + 1):i + 1]
    v = sum(k["v"] for k in s)
    return sum(k["tb"] for k in s) / v if v else 0.5


# --------------------------------------------------------------------------- #
# Kural
# --------------------------------------------------------------------------- #
def entry_reasons(s, ctx, sc):
    """Sinyali engelleyen sebepler listesi (boşsa sinyal geçerli).
    ctx: trend_dir, filter_dir, close, ema20, rsi, adx, taker, risk_pct"""
    r = []
    if ctx["trend_dir"] != s:
        r.append(f"{sc['trend_tf']} trend ters yönde")
    if sc.get("filter_tf") and ctx.get("filter_dir") is not None and ctx["filter_dir"] != s:
        r.append(f"{sc['filter_tf']} Supertrend ters yönde")
    if ctx["ema20"] is not None and (ctx["close"] - ctx["ema20"]) * s <= 0:
        r.append("EMA20'nin yanlış tarafında")
    if s == 1 and ctx["rsi"] is not None and ctx["rsi"] >= sc.get("rsi_long_max", 70):
        r.append("RSI aşırı alımda")
    if s == -1 and ctx["rsi"] is not None and ctx["rsi"] <= sc.get("rsi_short_min", 30):
        r.append("RSI aşırı satımda")
    adx_min = sc.get("adx_min", 0)
    if adx_min and ctx.get("adx") is not None and ctx["adx"] < adx_min:
        r.append(f"ADX {ctx['adx']:.0f} < {adx_min} (yatay piyasa)")
    tk = sc.get("taker_min", 0)
    if tk and ctx.get("taker") is not None:
        ratio = ctx["taker"] if s == 1 else 1 - ctx["taker"]
        if ratio < tk:
            r.append(f"{'alıcı' if s == 1 else 'satıcı'} baskısı zayıf (%{ratio * 100:.0f} < %{tk * 100:.0f})")
    mult = sc.get("min_risk_cost_mult", 0)
    if mult and ctx["risk_pct"] < sc.get("cost_pct", 0.1) * mult:
        r.append(f"stop mesafesi %{ctx['risk_pct']:.2f}, maliyete göre çok dar")
    return r


def levels(s, entry, st_level, atr, sc):
    dist = abs(entry - st_level)
    dist = min(max(dist, sc.get("min_stop_atr", 1.0) * atr), sc.get("max_stop_atr", 3.0) * atr)
    return (dist, entry - s * dist, entry + s * dist * sc.get("tp1_r", 1.5),
            entry + s * dist * sc.get("tp2_r", 3.0))


def result_r(pos, exit_price, cost_pct):
    """İşlemin net R sonucu (TP1'de yarısı kapanmış sayılır, maliyet düşülür)."""
    s = pos["side"]
    risk = abs(pos["entry"] - pos["sl0"])
    if not risk:
        return 0.0
    r = (exit_price - pos["entry"]) * s / risk
    if pos.get("tp1_hit"):
        r = (pos["tp1_r"] + r) / 2
    return r - cost_pct / 100 * pos["entry"] / risk
