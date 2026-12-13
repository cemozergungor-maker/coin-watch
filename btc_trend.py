#!/usr/bin/env python3
"""
btc_trend.py — BTCUSDT (ve istenen diğer çiftler) için 7/24 trend/yön izleyici + Telegram bildirimi

Binance spot verisinden (API anahtarı gerekmez) 1h ve 4h mumları çeker ve şunları hesaplar:
Supertrend(10,3), EMA20/50, Ichimoku Tenkan/Kijun, MACD histogramı, RSI(14), günlük VWAP.

Telegram'a gönderilenler:
  - Yön değişimi (1h / 4h, kapanmış mum ile; mum içi titreme olmaz)
  - Supertrend dönüşü (kapanmış mum ile; en güçlü sinyal)
  - Fiyatın 4h Supertrend veya günlük VWAP seviyesini canlı kesmesi
  - 15 dakikada sert hareket (varsayılan ±%2) ve 1 dakikada %2+ çöküş (tasfiye dalgası)
  - Long/short sinyalleri (swing 4h/1h, scalp 1h/15m): Supertrend + EMA20 + RSI + ADX + alıcı/satıcı
    baskısı + maliyet koruması; giriş, stop, TP1, TP2 ve sonuç takibi
  - Belirli aralıklarla grafikli özet rapor

Sadece bilgi verir, işlem açmaz. Yatırım tavsiyesi değildir.

Yerelde:
    python btc_trend.py --dry-run --once
"""
import json
import math
import logging
import os
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

from coin_watch import Telegram, load_env, fnum
import btc_signals as bs
import btc_ind15 as bi
import btc_patterns as bp
import btc_whale
import btc_market
import btc_hyperliquid
import btc_paper
import btc_donchian
import btc_choch
import btc_smc

MARKET = None   # btc_market.Market (main'de kurulur; gün sonu özeti kullanır)
INSIDE = None   # btc_choch.Choch(rule='E') — iç mum 4h sanal hesap (ileri test)
CHOCH = None    # btc_choch.Choch — CHoCH 4h sanal hesap (ileri test)
OBFVG = None    # btc_smc.Smc — OB+FVG 4h sanal hesap (ileri test)
QML = None      # btc_smc.Smc(rule='QML') — QML 4h sanal hesap (ileri test)
DONCH = None    # btc_donchian.Donchian — Donchian 20/10 sanal portföy (ileri test)
PAPER = None    # btc_paper.Paper — sanal hesap (main'de kurulur; sinyal olaylarını işler)

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "btc_config.json"
STATE_PATH = BASE_DIR / "btc_state.json"
ENV_PATH = BASE_DIR / ".env"
log = logging.getLogger("btc_trend")


# --------------------------------------------------------------------------- #
# Veri
# --------------------------------------------------------------------------- #
def klines(sym: str, interval: str, limit: int = 200):
    return bs.klines(sym, interval, limit, log=log)


# --------------------------------------------------------------------------- #
# Göstergeler
# --------------------------------------------------------------------------- #
def ema(vals, n):
    k = 2 / (n + 1)
    e = sum(vals[:n]) / n
    out = [None] * (n - 1) + [e]
    for x in vals[n:]:
        e = x * k + e * (1 - k)
        out.append(e)
    return out


def rsi(c, n=14):
    g = l = 0.0
    for i in range(1, n + 1):
        d = c[i] - c[i - 1]
        g += max(d, 0)
        l += max(-d, 0)
    g /= n
    l /= n
    for i in range(n + 1, len(c)):
        d = c[i] - c[i - 1]
        g = (g * (n - 1) + max(d, 0)) / n
        l = (l * (n - 1) + max(-d, 0)) / n
    return 100.0 if l == 0 else 100 - 100 / (1 + g / l)


def macd_hist(c):
    e12, e26 = ema(c, 12), ema(c, 26)
    m = [a - b for a, b in zip(e12[25:], e26[25:])]
    s = ema(m, 9)
    return m[-1] - s[-1], m[-2] - s[-2]


def supertrend_series(K, n=10, m=3.0):
    """Her mum için (seviye, yön) listesi döner; ilk n-1 mum None."""
    tr = [K[0]["h"] - K[0]["l"]] + [max(K[i]["h"] - K[i]["l"], abs(K[i]["h"] - K[i - 1]["c"]),
                                        abs(K[i]["l"] - K[i - 1]["c"])) for i in range(1, len(K))]
    atr = [None] * len(K)
    atr[n - 1] = sum(tr[:n]) / n
    for i in range(n, len(K)):
        atr[i] = (atr[i - 1] * (n - 1) + tr[i]) / n
    out = [None] * len(K)
    fu = fl = None
    d = 1
    for i in range(n - 1, len(K)):
        hl = (K[i]["h"] + K[i]["l"]) / 2
        bu, bl = hl + m * atr[i], hl - m * atr[i]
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
        out[i] = (fl if d == 1 else fu, d, atr[i])
    return out


def mid(K, n):
    s = K[-n:]
    return (max(k["h"] for k in s) + min(k["l"] for k in s)) / 2


def vwap_today(K1h):
    start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    ms = int(start.timestamp() * 1000)
    day = [k for k in K1h if k["t"] >= ms] or K1h[-1:]
    v = sum(k["v"] for k in day)
    return sum(k["q"] for k in day) / v if v else None


def analyze(K, price, vwap, st_cfg):
    """K: sadece KAPANMIŞ mumlar. price: canlı fiyat (sinyaller kapanışla, seviyeler canlı fiyatla karşılaştırılır)."""
    c = [k["c"] for k in K]
    close = c[-1]
    sts = supertrend_series(K, st_cfg.get("atr_period", 10), st_cfg.get("multiplier", 3.0))
    st, st_dir, atr = sts[-1]
    st_prev_dir = sts[-2][1]
    e20, e50 = ema(c, 20)[-1], ema(c, 50)[-1]
    tk, kj = mid(K, 9), mid(K, 26)
    hn, hp = macd_hist(c)
    r = rsi(c)
    adx = bs.adx_series(K)[-1]
    taker = bs.taker_ratio(K, len(K) - 1, 3)
    sig = [
        ("Supertrend", st, st_dir),
        ("EMA20", e20, 1 if close > e20 else -1),
        ("EMA50", e50, 1 if close > e50 else -1),
        ("Tenkan", tk, 1 if close > tk else -1),
        ("Kijun", kj, 1 if close > kj else -1),
        ("MACD hist", hn, 1 if hn > 0 and hn >= hp else -1 if hn < 0 and hn <= hp else 0),
        ("RSI14", r, 1 if 50 < r < 70 else -1 if 30 < r < 50 else 0),
    ]
    if vwap:
        sig.append(("VWAP (gün)", vwap, 1 if close > vwap else -1))
    score = sum(s[2] for s in sig)
    n = len(sig)
    verdict = 1 if score >= n * 0.5 else -1 if score <= -n * 0.5 else 0
    return dict(close=close, price=price, sig=sig, score=score, n=n, verdict=verdict,
                st=st, st_dir=st_dir, st_flip=st_dir != st_prev_dir, atr=atr, rsi=r, adx=adx, taker=taker, ema20=e20,
                candle=K[-1]["t"], series=sts)


# --------------------------------------------------------------------------- #
# Mesajlar
# --------------------------------------------------------------------------- #
VERDICT = {1: "🟢 YUKARI", -1: "🔴 AŞAĞI", 0: "🟡 KARARSIZ"}


def p(x):
    return f"${x:,.0f}" if x >= 100 else f"${x:,.4f}"


def report_text(sym, price, res, chg24):
    lines = [f"📊 <b>{sym}</b> {p(price)}  ({chg24:+.2f}% 24s)", ""]
    for tf, a in res.items():
        lines.append(f"<b>[{tf}] {VERDICT[a['verdict']]}</b>  skor {a['score']:+d}/{a['n']}  ATR {p(a['atr'])}")
        for name, val, s in a["sig"]:
            mark = "▲" if s > 0 else "▼" if s < 0 else "–"
            v = f"{val:.1f}" if name in ("RSI14",) else (f"{val:+,.0f}" if name == "MACD hist" else p(val))
            lines.append(f"  {mark} {name}: {v}")
        lines.append("")
    if "4h" in res:
        lines.append(f"Trend dönüş teyidi (4h Supertrend): <b>{p(res['4h']['st'])}</b>")
    lines.append("<i>Bilgi amaçlıdır, yatırım tavsiyesi değildir.</i>")
    return "\n".join(lines)


def make_chart(sym, K, a, tf, levels=None, title=None):
    """levels: [(fiyat, etiket, renk)] — sinyal grafiğinde giriş/stop/hedef çizgileri."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import matplotlib.dates as mdates
    except ImportError:
        return None
    K = K[-90:]
    sts = a["series"][-90:]
    xs = [datetime.fromtimestamp(k["t"] / 1000) for k in K]
    c = [k["c"] for k in K]
    full_c = [k["c"] for k in a["_K"]]
    e20 = ema(full_c, 20)[-90:]
    e50 = ema(full_c, 50)[-90:]
    fig, ax = plt.subplots(figsize=(8, 4.5), facecolor="#0f1115")
    ax.set_facecolor("#0f1115")
    ax.tick_params(colors="#c9d1d9", labelsize=8)
    for sp in ax.spines.values():
        sp.set_color("#30363d")
    for x, k in zip(xs, K):
        col = "#22c55e" if k["c"] >= k["o"] else "#ef4444"
        ax.vlines(x, k["l"], k["h"], color=col, linewidth=0.7)
        ax.vlines(x, min(k["o"], k["c"]), max(k["o"], k["c"]), color=col, linewidth=3)
    ax.plot(xs, e20, color="#60a5fa", linewidth=1, label="EMA20")
    ax.plot(xs, e50, color="#f59e0b", linewidth=1, label="EMA50")
    for i in range(1, len(xs)):
        if sts[i] and sts[i - 1] and sts[i][1] == sts[i - 1][1]:
            ax.plot(xs[i - 1:i + 1], [sts[i - 1][0], sts[i][0]],
                    color="#22c55e" if sts[i][1] == 1 else "#ef4444", linewidth=1.6)
    ax.axhline(a["price"], color="#e6edf3", linestyle=":", linewidth=0.8)
    for y, label, col in levels or []:
        ax.axhline(y, color=col, linestyle="--", linewidth=1.1)
        ax.annotate(f"{label} {p(y)}".replace("$", r"\$"), xy=(1, y), xycoords=("axes fraction", "data"), xytext=(-4, 3),
                    textcoords="offset points", ha="right", va="bottom", color=col, fontsize=8,
                    bbox=dict(facecolor="#0f1115", edgecolor="none", pad=1))
    ax.set_title((title or f"{sym} {tf} — {VERDICT[a['verdict']][2:]} | Supertrend {p(a['st'])}").replace("$", r"\$"),
                 color="#e6edf3", fontsize=11)   # iki $ matplotlib'de formül sanılmasın
    ax.legend(facecolor="#0f1115", labelcolor="#c9d1d9", fontsize=8, loc="upper left")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d.%m %H:%M"))
    fig.autofmt_xdate()
    fig.tight_layout()
    safe = "".join(ch if ch.isalnum() else "_" for ch in sym)
    path = os.path.join(tempfile.gettempdir(), f"btc_{safe}_{tf}{'_sinyal' if levels else ''}.png")
    fig.savefig(path, dpi=130, facecolor=fig.get_facecolor())
    plt.close(fig)
    return path


# --------------------------------------------------------------------------- #
# Long / Short sinyalleri
# --------------------------------------------------------------------------- #
# Kural (trend yönünde işlem):
#   LONG : 4h Supertrend YUKARI + 1h Supertrend kapanışla YUKARI döner + kapanış > 1h EMA20 + RSI < 70
#   SHORT: 4h Supertrend AŞAĞI  + 1h Supertrend kapanışla AŞAĞI döner + kapanış < 1h EMA20 + RSI > 30
# Stop: 1h Supertrend seviyesi (1-3 ATR arasına sınırlanır). Hedefler: 1.5R ve 3R.
# TP1 görülünce stop girişe çekilir. Ters 1h Supertrend dönüşü veya 4h trend dönüşü sinyali kapatır.
SIDE = {1: "🟢 LONG", -1: "🔴 SHORT"}


def close_signal(st, tg, sym, reason, exit_price):
    pos = st.pop("pos")
    s = pos["side"]
    r = bs.result_r(pos, exit_price, pos.get("cost_pct", 0.0))  # TP1'de yarısı kapanmış sayılır, maliyet düşülür
    stt = st.setdefault("stats", {"n": 0, "win": 0, "loss": 0, "be": 0, "sum_r": 0.0})
    stt["n"] += 1
    stt["sum_r"] += r
    stt["win" if r > 0.05 else "loss" if r < -0.05 else "be"] += 1
    # Karne için kapanan sinyal kaydı (haftalık özet ve /karne komutu bunu okur)
    st.setdefault("hist", []).append(dict(t=time.time(), t_open=pos.get("t", 0) / 1000, side=s, r=round(r, 3), why=reason,
                                          pct=round((exit_price - pos["entry"]) / pos["entry"] * 100 * s, 3)))
    st["hist"] = st["hist"][-300:]
    wr = stt["win"] / stt["n"] * 100
    tg.send(f"🏁 <b>{sym} {SIDE[s]} kapandı</b> — {reason}\n"
            f"Giriş {p(pos['entry'])} → Çıkış {p(exit_price)}  |  Net sonuç <b>{r:+.2f}R</b> (maliyet dahil)\n"
            f"Toplam: {stt['n']} sinyal, isabet %{wr:.0f}, toplam {stt['sum_r']:+.1f}R")
    if PAPER:
        PAPER.close(sym, exit_price, reason, tg)


def sizing(sym, entry, dist, cfg):
    """Hesap büyüklüğüne göre pozisyon önerisi (bilgi): miktar, tutar, kaldıraç; en küçük emre takılıyor mu."""
    acc = cfg.get("account_usdt")
    if not acc or not dist:
        return ""
    risk = acc * cfg.get("risk_pct", 1.0) / 100
    lev = cfg.get("max_leverage", 3)
    mn, min_qty, step = cfg.get("min_order", {}).get(sym, [5.0, 0.0, 0.0])
    qty = risk / dist
    if step:
        qty = int(qty / step) * step
    capped = qty * entry > acc * lev
    if capped:
        qty = acc * lev / entry
        if step:
            qty = int(qty / step) * step
    min_n = max(mn, min_qty * entry)
    coin = sym.replace("USDT", "")
    q = f"{qty:.6g}"
    if qty * entry < min_n or qty <= 0:
        qmin = min_n / entry
        if step:
            qmin = math.ceil(qmin / step - 1e-9) * step
        head = f"💼 <b>{acc:g} USDT, %{cfg.get('risk_pct', 1.0):g} risk ({risk:.2f} USDT):</b> "
        if qmin * entry > acc * lev:
            return head + f"AÇILAMAZ — en küçük emir {qmin * entry:.0f} USDT, {lev}x kaldıraçla bile bakiye yetmez."
        return (head + f"bu risk en küçük emrin altında kalıyor. En küçük geçerli emir <code>{qmin:.6g} "
                f"{sym.replace('USDT', '')}</code> ≈ {qmin * entry:.0f} USDT; stop olursa ≈ −{qmin * dist:.2f} USDT "
                f"(%{qmin * dist / acc * 100:.1f} risk).")
    real = qty * dist
    return (f"💼 <b>{acc:g} USDT, %{cfg.get('risk_pct', 1.0):g} risk:</b> <code>{q} {coin}</code> ≈ {qty * entry:.0f} USDT, "
            f"kaldıraç ≥{max(1, qty * entry / acc):.1f}x, stop olursa ≈ −{real:.2f} USDT"
            + (f" (kaldıraç sınırı {lev}x yüzünden küçültüldü)" if capped else "") + ".")


def tp_hit(favor, level, s, pct):
    """TP'ye dokunmak yetmez: fiyat seviyeyi %pct kadar geçmeli (limit emrin dolması için temkin payı)."""
    return (favor - level * (1 + s * pct / 100)) * s >= 0


def check_signals(sym, sc, st, tg, res, data, cfg=None):
    cfg = cfg or {}
    tpp = cfg.get("tp_touch_pct", 0.0)
    ttf, gtf = sc.get("trend_tf", "4h"), sc.get("trigger_tf", "1h")
    if ttf not in res or gtf not in res:
        return
    trend, trig = res[ttf], res[gtf]
    live = data[gtf]
    pos = st.get("pos")

    # 1) Açık sinyali takip et (giriş anından bu yana mum en yüksek/en düşükleri ile)
    if pos:
        s = pos["side"]
        since = [k for k in live if k["t"] >= pos["t"]] or live[-1:]
        hi = max(k["h"] for k in since)
        lo = min(k["l"] for k in since)
        favor = hi if s == 1 else lo
        if pos.get("tp1_hit"):  # TP1'den sonraki stop kontrolü: sadece TP1 mumundan sonraki mumlar + canlı fiyat
            after = [k for k in live if k["t"] > pos["tp1_t"]]
            lows = [k["l"] for k in after] + [trig["price"]]
            highs = [k["h"] for k in after] + [trig["price"]]
            adverse = min(lows) if s == 1 else max(highs)
        else:
            adverse = lo if s == 1 else hi
        if (adverse - pos["sl"]) * s <= 0:  # stop önce kontrol edilir (temkinli)
            close_signal(st, tg, sym, "başabaş stop" if pos.get("tp1_hit") else "STOP", pos["sl"])
            return
        if not pos.get("tp1_hit") and tp_hit(favor, pos["tp1"], s, tpp):
            pos["tp1_hit"] = True
            pos["tp1_t"] = since[-1]["t"]
            pos["sl"] = pos["entry"]
            tg.send(f"🎯 <b>{sym} {SIDE[s]} TP1 geldi</b> ({p(pos['tp1'])})\n"
                    f"Stop girişe çekildi: {p(pos['entry'])}. Sıradaki hedef TP2 {p(pos['tp2'])}")
            if PAPER:
                PAPER.tp1(sym, pos["tp1"], tg)
        if tp_hit(favor, pos["tp2"], s, tpp):
            close_signal(st, tg, sym, "TP2 🎯🎯", pos["tp2"])
            return
        if pos["trig_candle"] != trig["candle"] and trig["st_dir"] == -s:
            close_signal(st, tg, sym, f"{gtf} Supertrend ters döndü", trig["close"])
            pos = None
        elif trend["st_dir"] == -s:
            close_signal(st, tg, sym, f"{ttf} trend ters döndü", trig["price"])
            pos = None
        else:
            return

    # 2) Yeni sinyal: sadece yeni kapanan tetik mumunda
    ftf = sc.get("filter_tf")
    if sc.get("type") == "multi":   # 15 indikatörlü oylama (btc_ind15.py)
        if st.get("sig_candle") == trig["candle"]:
            return
        st["sig_candle"] = trig["candle"]
        a = bi.from_klines(trig["_K"])
        vals, V = bi.indicators(a["t"], a["o"], a["h"], a["l"], a["c"], a["v"], a["tb"],
                                patterns=sc.get("patterns", False))
        score, i = V.sum(1), len(a["c"]) - 1
        s = bi.signal_at(score, vals["rsi"], trend["st_dir"], i, sc.get("score_thr", 9))
        if not s:
            return
        # Gürültü filtreleri (docs/FILTRE_TESTI.md): üst zaman dilimi trendi ve ADX
        ftf_ = sc.get("filter_tf")
        if ftf_ and ftf_ in res and res[ftf_]["st_dir"] != s:
            log.info("%s sinyal %s filtresinde elendi", sym, ftf_)
            return
        if sc.get("adx_min") and not vals["adx"][i] >= sc["adx_min"]:
            log.info("%s sinyal ADX filtresinde elendi (%.0f)", sym, vals["adx"][i])
            return
        entry, atr = trig["close"], vals["atr"][i]
        dist, sl, tp1, tp2 = map(float, bs.levels(s, entry, float(vals["st"][i]), float(atr), sc))
        rows, pat = bi.vote_rows(vals, V, i)
        mk = lambda v: "↑" if v > 0 else "↓" if v < 0 else "·"
        n_up, n_dn = sum(v > 0 for _, _, v in rows), sum(v < 0 for _, _, v in rows)
        tbl = [f"{'İndikatör':<12}{'Değer':<15}Oy"] + [f"{n:<12}{val:<15}{mk(v)}" for n, val, v in rows]
        flt = f" · ADX {vals['adx'][i]:.0f} (≥{sc['adx_min']})" if sc.get("adx_min") else ""
        detail = (f"📊 Skor <b>{int(score[i]):+d}/{V.shape[1]}</b> (eşik ±{sc.get('score_thr', 9)}) · "
                  f"{n_up} yukarı / {n_dn} aşağı · {ttf} trend aynı yönde{flt}\n"
                  f"<pre>{chr(10).join(tbl)}</pre>\n")
        if pat:
            detail += f"🧩 Formasyon: <b>{', '.join(pat[0]) if pat[0] else 'yok'}</b>\n"
        try:   # son 24 saatte kırılan grafik formasyonları ve klasik hedefleri (bilgi)
            pl = pattern_lines(active_patterns(a, vals["atr"], entry), entry)
            if pl:
                detail += "\n".join(pl) + "\n" + PAT_WARN + "\n"
        except Exception as e:
            log.warning("formasyon hesaplanamadı: %s", e)
        if sc.get("uyari"):
            detail += f"⚠️ <i>{sc['uyari']}</i>\n"
    else:
        if st.get("sig_candle") == trig["candle"] or not trig["st_flip"]:
            return
        st["sig_candle"] = trig["candle"]
        s = trig["st_dir"]
        entry, atr = trig["close"], trig["atr"]
        dist, sl, tp1, tp2 = bs.levels(s, entry, trig["st"], atr, sc)
        ctx = dict(trend_dir=trend["st_dir"], filter_dir=res[ftf]["st_dir"] if ftf and ftf in res else None,
                   close=entry, ema20=trig["ema20"], rsi=trig["rsi"], adx=trig["adx"], taker=trig["taker"],
                   risk_pct=dist / entry * 100)
        reasons = bs.entry_reasons(s, ctx, sc)
        if reasons:
            if sc.get("notify_skipped", True):
                tg.send(f"ℹ️ {sym} {gtf} Supertrend {'yukarı' if s == 1 else 'aşağı'} döndü ama "
                        f"{SIDE[s]} sinyali verilmedi: {', '.join(reasons)}.")
            return
        detail = (f"{ttf} skor {trend['score']:+d}/{trend['n']}, {gtf} RSI {trig['rsi']:.1f}, ADX {trig['adx'] or 0:.0f}, "
                  f"alıcı payı %{trig['taker'] * 100:.0f}, ATR {p(atr)}\n")

    st["pos"] = dict(side=s, entry=entry, sl=sl, sl0=sl, tp1=tp1, tp2=tp2, tp1_r=sc.get("tp1_r", 1.5),
                     cost_pct=sc.get("cost_pct", 0.1),
                     t=trig["candle"] + (live[-1]["t"] - live[-2]["t"]), trig_candle=trig["candle"])
    filt = f", {ftf} filtreli" if ftf else ""
    pct = lambda x: f"{(x - entry) / entry * 100:+.2f}%"
    lv = [("Giriş", entry, ""), ("Stop", sl, pct(sl)), ("TP1", tp1, f"{pct(tp1)} {sc.get('tp1_r', 1.5)}R"),
          ("TP2", tp2, f"{pct(tp2)} {sc.get('tp2_r', 3.0)}R")]
    size = sizing(sym.split()[0], entry, dist, cfg)
    text = (f"🚨 <b>{sym} {SIDE[s]} SİNYALİ</b>\n"
            f"<i>{gtf} tetik, {ttf} trend yönünde{filt}</i>\n"
            f"<pre>{chr(10).join(f'{n:<6}{bi.num(x):>10}  {d}' for n, x, d in lv)}</pre>\n"
            f"<i>TP1'de yarısı kapanır, stop girişe çekilir.</i>\n"
            + (size + "\n" if size else "") + "\n"
            + detail +
            f"<i>Otomatik sinyaldir, yatırım tavsiyesi değildir. Pozisyon büyüklüğü ve risk senin kararın.</i>")
    path = None
    if sc.get("signal_chart", True):
        try:
            path = make_chart(sym, trig["_K"], trig, gtf, levels=[
                (entry, "Giriş", "#e6edf3"), (sl, "Stop", "#ef4444"),
                (tp1, "TP1", "#86efac"), (tp2, "TP2", "#22c55e")],
                title=f"{sym} {gtf} — {SIDE[s][2:]} sinyali | giriş {p(entry)}")
        except Exception as e:  # grafik hatası sinyali engellemesin
            log.warning("sinyal grafiği çizilemedi: %s", e)
    if not (path and len(text) <= 1000 and tg.send_photo(path, text)):
        tg.send(text)
        if path:
            tg.send_photo(path, f"{sym} {gtf} — {SIDE[s]} sinyali")
    if PAPER:
        PAPER.open(sym, sym.split()[0], st["pos"], st["pos"]["cost_pct"], tg)


def signal_status(st):
    pos, stt = st.get("pos"), st.get("stats")
    out = []
    if pos:
        out.append(f"Açık sinyal: {SIDE[pos['side']]} @ {p(pos['entry'])}, stop {p(pos['sl'])}, "
                   f"TP1 {p(pos['tp1'])}{' ✅' if pos.get('tp1_hit') else ''}, TP2 {p(pos['tp2'])}")
    else:
        out.append("Açık sinyal yok.")
    if stt and stt["n"]:
        out.append(f"Geçmiş: {stt['n']} sinyal, isabet %{stt['win'] / stt['n'] * 100:.0f}, toplam {stt['sum_r']:+.1f}R")
    return "\n".join(out)


# --------------------------------------------------------------------------- #
# Ana kontrol
# --------------------------------------------------------------------------- #
def bs_tf_min(tf):
    return int(tf[:-1]) * {"m": 1, "h": 60, "d": 1440}[tf[-1]]


def cooldown_ok(st, key, minutes):
    last = st.setdefault("cd", {}).get(key, 0)
    if time.time() - last >= minutes * 60:
        st["cd"][key] = time.time()
        return True
    return False


def check_symbol(sym, cfg, state, tg, force_report):
    st = state.setdefault(sym, {})
    alert_tfs = cfg.get("timeframes", ["1h", "4h"])
    profiles = [pr for pr in cfg.get("signals", []) if pr.get("enabled") and sym in pr.get("symbols", ["BTCUSDT"])]
    status_min = cfg.get("status_interval_min", 0)
    alerts = sym in cfg.get("alert_symbols", cfg["symbols"])    # uyarılar/özet sadece bu coinlerde
    if not alerts:
        alert_tfs = []
    tfs = list(dict.fromkeys(alert_tfs + ["1h"] + (["15m"] if status_min else [])
                             + [pr[k] for pr in profiles for k in ("trend_tf", "trigger_tf", "filter_tf") if pr.get(k)]))
    long_tfs = {pr["trigger_tf"] for pr in profiles if pr.get("type") == "multi"}   # EMA200 + Ichimoku için uzun geçmiş
    data = {tf: klines(sym, tf, 600 if tf in long_tfs else 200) for tf in tfs}
    if any(v is None for v in data.values()):
        return None
    m15 = data["15m"][-3:] if data.get("15m") else (klines(sym, "15m", 3) if alerts else None)
    now_ms = time.time() * 1000
    price = max(data.values(), key=lambda K: K[-1]["t"])[-1]["c"]
    vwap = vwap_today(data["1h"])

    res = {}
    for tf in tfs:
        K = data[tf]
        closed = [k for k in K if k["ct"] < now_ms]  # sadece kapanmış mumlar
        a = analyze(closed, price, vwap, cfg.get("supertrend", {}))
        a["_K"] = closed
        res[tf] = a

        prev = st.setdefault("tf", {}).get(tf)
        if tf not in alert_tfs:
            continue
        if prev and prev["candle"] != a["candle"]:  # yeni mum kapandı
            if a["st_flip"]:
                yon = "YUKARI 🟢" if a["st_dir"] == 1 else "AŞAĞI 🔴"
                tg.send(f"⚡ <b>{sym} {tf} Supertrend döndü: {yon}</b>\n"
                        f"Kapanış {p(a['close'])}, yeni seviye {p(a['st'])}")
            if a["verdict"] != prev["verdict"]:
                tg.send(f"🔄 <b>{sym} {tf} yön değişti:</b> {VERDICT[prev['verdict']]} → {VERDICT[a['verdict']]}\n"
                        f"Skor {a['score']:+d}/{a['n']}, kapanış {p(a['close'])}, RSI {a['rsi']:.1f}")
        st["tf"][tf] = {"candle": a["candle"], "verdict": a["verdict"], "st": a["st"], "st_dir": a["st_dir"]}

    for pr in profiles:
        pst = st.setdefault("sig", {}).setdefault(pr["name"], {})
        check_signals(f"{sym} [{pr['name']}]", pr, pst, tg, res, data, cfg)

    if alerts:
        alert_checks(sym, cfg, st, tg, res, price, vwap, m15)

    # Durum satırı (Actions loglarında sinyalin neden gelmediği görülsün)
    dirs = " ".join(f"{tf}{'▲' if res[tf]['st_dir'] == 1 else '▼'}" for tf in sorted(res, key=lambda x: bs_tf_min(x)))
    sig = " | ".join(f"{pr['name']}: " + (("açık " + ("LONG" if pos['side'] == 1 else "SHORT"))
                                          if (pos := st.get("sig", {}).get(pr["name"], {}).get("pos")) else "bekliyor")
                     for pr in profiles)
    log.info("%s %s | %s | %s", sym, p(price), dirs, sig)

    # Periyodik özet (sadece summary_symbols)
    every = cfg.get("summary_interval_hours", 2) * 3600
    if sym in cfg.get("summary_symbols", cfg["symbols"]) and (
            force_report or time.time() - st.get("last_summary", 0) >= every):
        d0 = data["1h"][-25]["c"] if len(data["1h"]) >= 25 else data["1h"][0]["c"]
        text = report_text(sym, price, {tf: res[tf] for tf in alert_tfs if tf in res}, (price - d0) / d0 * 100)
        sig_txt = "".join(f"\n<b>Sinyal [{pr['name']}]</b> " + signal_status(st.get("sig", {}).get(pr["name"], {}))
                          for pr in profiles)
        text = text.replace("\n<i>Bilgi", sig_txt + "\n<i>Bilgi")
        sent = False
        if cfg.get("summary_chart", True) and "4h" in res:
            path = make_chart(sym, res["4h"]["_K"], res["4h"], "4h")
            if path and len(text) <= 1000:
                sent = tg.send_photo(path, text)
            elif path:
                tg.send_photo(path, f"{sym} 4h")
        if not sent:
            sent = tg.send(text)
        if sent or tg.dry_run:
            st["last_summary"] = time.time()

    # Ortak 15 dk durum mesajı için satır (main tüm coinleri tek mesajda toplar)
    if not (status_min and "15m" in res):
        return None
    a15 = res["15m"]
    due = not (a15["candle"] + 15 * 60_000) % (status_min * 60_000)   # durum mesajı zamanı mı
    K15 = a15["_K"]
    n = status_min // 15
    ref = K15[-n]["o"] if len(K15) >= n else K15[0]["o"]
    d0 = data["1h"][-25]["c"] if len(data["1h"]) >= 25 else data["1h"][0]["c"]
    levels, opened = [], []
    for pr in profiles:
        pos = st.get("sig", {}).get(pr["name"], {}).get("pos")
        if pos:
            tag = f"{pr['name']} {'L' if pos['side'] == 1 else 'S'}"
            s_, e_ = pos["side"], pos["entry"]
            risk = abs(e_ - pos["sl0"]) or 1
            opened.append(dict(name=pr["name"], side=s_, entry=e_, sl=pos["sl"], tp1=pos["tp1"], tp2=pos["tp2"],
                               tp1_hit=pos.get("tp1_hit", False), pct=(price - e_) / e_ * 100 * s_,
                               r=(price - e_) * s_ / risk))
            levels += [(pos["entry"], f"{tag} giriş", "#e6edf3"), (pos["sl"], f"{tag} stop", "#ef4444"),
                       (pos["tp1"], f"{tag} TP1", "#86efac"), (pos["tp2"], f"{tag} TP2", "#22c55e")]
    return dict(sym=sym, due=due, candle=a15["candle"], price=price, chg=(a15["close"] - ref) / ref * 100,
                chg24=(price - d0) / d0 * 100, dirs=" ".join(f"{tf}{'▲' if res[tf]['st_dir'] == 1 else '▼'}"
                                                            for tf in sorted(res, key=bs_tf_min)),
                tfs="/".join(sorted(res, key=bs_tf_min)), rsi=a15["rsi"], opened=opened,
                chart=(K15, a15, levels))


def alert_checks(sym, cfg, st, tg, res, price, vwap, m15):
    """Seviye kesişimi, sert hareket ve çöküş uyarıları."""
    # Canlı seviye kesişimleri
    lv = {}
    if "4h" in res:
        lv["4h Supertrend"] = res["4h"]["st"]
    if vwap:
        lv["Günlük VWAP"] = vwap
    side = st.setdefault("side", {})
    for name, level in lv.items():
        now_side = 1 if price > level else -1
        if name in side and side[name] != now_side and cooldown_ok(st, "x_" + name, cfg.get("level_cross_cooldown_min", 60)):
            ok = "üzerine çıktı 🟢" if now_side == 1 else "altına indi 🔴"
            tg.send(f"📍 <b>{sym}</b> {p(price)} — {name} ({p(level)}) {ok}")
        side[name] = now_side

    # Sert hareket (son 15 dk)
    if m15 and len(m15) >= 2:
        ref = m15[-2]["o"]
        chg = (price - ref) / ref * 100
        thr = cfg.get("fast_move_pct_15m", 2.0)
        if abs(chg) >= thr and cooldown_ok(st, "fast", cfg.get("fast_move_cooldown_min", 30)):
            tg.send(f"{'🚀' if chg > 0 else '💥'} <b>{sym} sert hareket:</b> {chg:+.2f}% (~15-30 dk) → {p(price)}")

    # Çöküş (1 dakikada %2+ düşüş; genelde tasfiye dalgası)
    m1 = klines(sym, "1m", 3)
    crash = cfg.get("crash_alert_pct", 2.0)
    if m1 and crash:
        worst = min((k["l"] - k["o"]) / k["o"] * 100 for k in m1[-2:])
        if worst <= -crash and cooldown_ok(st, "crash", 60):
            tg.send(f"🧯 <b>{sym} 1 dakikada {worst:.1f}% düştü</b> → {p(price)}\n"
                    f"Tasfiye dalgası olabilir. Araştırmada bu tür düşüşlerde 'çöküş alımı' (hedef +%2, "
                    f"en fazla 4 saat) test edilmiş ama kanıtlanmış değil. Sinyal değil, bilgi.")


def send_status(rows, cfg, state, tg):
    """Tüm coinlerin 15 dk durumunu tek mesajda gönderir (her çeyrekte bir kez)."""
    rows = [r for r in rows if r.get("due")]
    if not rows:
        return
    candle = max(r["candle"] for r in rows)
    if state.get("_status_candle") == candle:
        return
    if status_message(rows, cfg, tg) or tg.dry_run:
        state["_status_candle"] = candle


def signal_card(r, o):
    """Açık sinyal kartı: yön, coin, anlık kâr/zarar, giriş/stop/hedefler."""
    return (f"{SIDE[o['side']]} <b>{r['sym'].replace('USDT', '')}</b> · {o['pct']:+.2f}% "
            f"(<b>{o['r']:+.1f}R</b>){' · TP1 ✅' if o['tp1_hit'] else ''}\n"
            f"<code>giriş {bi.num(o['entry'])} │ stop {bi.num(o['sl'])} │ "
            f"TP1 {bi.num(o['tp1'])} │ TP2 {bi.num(o['tp2'])}</code>")


def status_message(rows, cfg, tg):
    """Durum tablosu (ayrı metin) + status_chart_symbol grafiği. Dönüş: metin gönderildi mi."""
    candle = max(r["candle"] for r in rows)
    when = datetime.fromtimestamp(candle / 1000 + 900, timezone.utc).astimezone().strftime("%H:%M")
    mins = cfg.get("status_interval_min", 15)
    # Tablo: Telegram'da <pre> eş genişlikli yazı tipiyle hizalı görünür
    arrow = lambda d: "↑" if d == "▲" else "↓"
    tbl = [f"{'Coin':<5}{'Fiyat':>8}{mins:>5}dk{'24s':>6} 15m 1h RSI Sny"]
    for r in rows:
        d = {x[:-1]: arrow(x[-1]) for x in r["dirs"].split()}
        sig = "".join("L" if o["side"] == 1 else "S" for o in r["opened"]) or "-"
        tbl.append(f"{r['sym'].replace('USDT', ''):<5}{bi.num(r['price']):>8}{r['chg']:>+7.2f}{r['chg24']:>+6.1f}"
                   f"  {d.get('15m', ' ')}  {d.get('1h', ' ')}{r['rsi']:>4.0f}  {sig}")
    lines = [f"⏱ <b>Durum {when}</b>", f"<pre>{chr(10).join(tbl)}</pre>"]
    opened = [(r, o) for r in rows for o in r["opened"]]
    if opened:   # açık sinyallerin ayrıntısı: giriş, anlık kâr/zarar, stop ve hedefler
        lines.append("<b>Açık sinyaller</b>")
        for r, o in opened:
            lines.append(signal_card(r, o))
    else:
        lines.append("Açık sinyal yok.")
    lines.append(f"<i>{mins}dk/24s: % değişim · ↑↓ Supertrend · Sny: L long, S short açık. "
                 f"Durum bilgisidir, işlem önerisi değildir.</i>")
    text = "\n".join(lines)
    path = None
    chart_sym = cfg.get("status_chart_symbol", "BTCUSDT")
    cr = next((r for r in rows if r["sym"] == chart_sym), None)
    if cfg.get("status_chart", True) and cr:
        K15, a15, levels = cr["chart"]
        try:
            path = make_chart(chart_sym, K15, a15, "15m", levels=levels or None,
                              title=f"{chart_sym} 15m — {p(cr['price'])} | Supertrend {p(a15['st'])}")
        except Exception as e:  # grafik hatası durum mesajını engellemesin
            log.warning("durum grafiği çizilemedi: %s", e)
    # Tablo her zaman ayrı metin mesajı: foto açıklamasında Telegram telefonda daraltıp kesiyor
    sent = tg.send(text)
    if path and sent:
        tg.send_photo(path, f"{chart_sym} 15m")
    return sent


def prices_of(rows):
    return {r["sym"]: r["price"] for r in rows or []}


def karne_text(state, cfg, days=7, live_rows=None):
    """Kapanan sinyallerin karnesi: son `days` gün coin bazında + tüm zamanlar (maliyet dahil R)."""
    since = time.time() - days * 86400
    rows, tot_all = [], {"n": 0, "win": 0, "R": 0.0}
    for sym in cfg["symbols"]:
        for name, pst in state.get(sym, {}).get("sig", {}).items():
            stt = pst.get("stats") or {}
            tot_all["n"] += stt.get("n", 0)
            tot_all["win"] += stt.get("win", 0)
            tot_all["R"] += stt.get("sum_r", 0.0)
            h = [x for x in pst.get("hist", []) if x["t"] >= since]
            if h:
                R = [x["r"] for x in h]
                rows.append((sym.replace("USDT", ""), name, len(R), sum(r > 0.05 for r in R), sum(R)))
    lines = [f"📒 <b>Sinyal karnesi — son {days} gün</b>"]
    if rows:
        n, w, R = sum(x[2] for x in rows), sum(x[3] for x in rows), sum(x[4] for x in rows)
        tbl = [f"{'Coin':<5}{'Profil':<11}{'İşl':>4}{'İsb':>5}{'Top R':>7}"]
        tbl += [f"{c:<5}{nm[:10]:<11}{k:>4}{f'%{ww / k * 100:.0f}':>5}{rr:>+7.1f}"
                for c, nm, k, ww, rr in sorted(rows, key=lambda x: -x[4])]
        tbl.append(f"{'TOPLAM':<16}{n:>4}{f'%{w / n * 100:.0f}':>5}{R:>+7.1f}")
        lines.append(f"<pre>{chr(10).join(tbl)}</pre>")
        lines.append(f"İşlem başı ort. <b>{R / n:+.2f}R</b>. 1R = işlem başına göze alınan risk "
                     f"(ör. 130 USDT'nin %1'i ≈ 1.3 USDT).")
        # Canlı sonuç ile backtest beklentisinin karşılaştırması (profilde backtest_r varsa)
        for pr in cfg.get("signals", []):
            k = [x for x in rows if x[1] == pr["name"]]
            if pr.get("backtest_r") is not None and k:
                kn, kr = sum(x[2] for x in k), sum(x[4] for x in k)
                lines.append(f"🧪 {pr['name']}: canlı <b>{kr / kn:+.2f}R</b>/işlem ({kn} işlem) · backtest beklentisi "
                             f"{pr['backtest_r']:+.2f}R/işlem" + (" — az işlemde fark normal" if kn < 30 else ""))
    else:
        lines.append("Bu dönemde kapanan sinyal yok.")
    if tot_all["n"]:
        lines.append(f"Tüm zamanlar: {tot_all['n']} sinyal, isabet %{tot_all['win'] / tot_all['n'] * 100:.0f}, "
                     f"toplam <b>{tot_all['R']:+.1f}R</b>")
    if PAPER:
        lines += ["", PAPER.text(prices_of(live_rows), days)]
    wl = btc_whale.karne_lines(state, days)
    if wl:
        lines += [""] + wl
    lines.append("<i>Gerçek zamanlı sinyal sonucu, maliyet (%0.14) dahil. Bilgi amaçlıdır, yatırım tavsiyesi değildir.</i>")
    return "\n".join(lines)


def weekly_karne(state, cfg, tg, rows=None):
    """Pazar 21:00'den sonra (İstanbul) haftada bir karne gönderir."""
    now = datetime.now(ZoneInfo("Europe/Istanbul"))
    week = now.strftime("%G-%V")
    if now.weekday() == 6 and now.hour >= cfg.get("karne_hour", 21) and state.get("_karne_week") != week:
        if tg.send(karne_text(state, cfg, live_rows=rows)) or tg.dry_run:
            state["_karne_week"] = week


# Aynı bot coin_watch ile paylaşılıyor: isimler coin_watch komutlarıyla çakışmaz (coin_watch bunları yok sayar)
BTC_CMDS = ("/btc", "/coin", "/karne", "/alarm", "/balina", "/piyasa", "/hl")
ALARM_HELP = ("Kullanım:\n/alarm BTC 47000 — fiyat bu seviyeye gelince haber ver\n/alarm — kurulu alarmlar\n"
              "/alarm sil 2 — 2 numaralı alarmı sil (/alarm sil hepsi)")


def alarm_command(args, state, cfg, rows, tg):
    """/alarm [COIN SEVİYE | sil N | sil hepsi]. Yön kurulurken belirlenir (seviye fiyatın üstündeyse yukarı)."""
    al = state.setdefault("_alarms", [])
    if not args:
        if not al:
            tg.send("Kurulu alarm yok.\n" + ALARM_HELP)
            return
        tg.send("🔔 <b>Alarmlar</b>\n" + "\n".join(
            f"{k}. {a['sym'].replace('USDT', '')} {'↑' if a['dir'] == 1 else '↓'} {p(a['level'])}" for k, a in enumerate(al, 1)))
        return
    if args[0].lower() == "sil":
        if len(args) > 1 and args[1].lower() == "hepsi":
            n = len(al); al.clear()
            tg.send(f"🗑️ {n} alarm silindi.")
        elif len(args) > 1 and args[1].isdigit() and 1 <= int(args[1]) <= len(al):
            a = al.pop(int(args[1]) - 1)
            tg.send(f"🗑️ Silindi: {a['sym'].replace('USDT', '')} {p(a['level'])}")
        else:
            tg.send(ALARM_HELP)
        return
    sym = args[0].upper().replace("USDT", "") + "USDT"
    level = fnum(args[1].replace(",", "."), None) if len(args) > 1 else None
    r = next((x for x in rows if x["sym"] == sym), None)
    if not r or not level or level <= 0:
        tg.send(ALARM_HELP + "\nCoinler: " + " ".join(x.replace("USDT", "") for x in cfg["symbols"]))
        return
    if len(al) >= 30:
        tg.send("En fazla 30 alarm kurulabilir. /alarm sil ile yer aç.")
        return
    d = 1 if level > r["price"] else -1
    al.append(dict(sym=sym, level=level, dir=d, t=time.time()))
    tg.send(f"🔔 Alarm kuruldu: {sym.replace('USDT', '')} {'yukarı' if d == 1 else 'aşağı'} {p(level)} "
            f"(şu an {p(r['price'])}, fark {(level - r['price']) / r['price'] * 100:+.2f}%)")


def check_alarms(state, rows, tg):
    """Her döngüde (~1 dk): alarm kurulduktan sonra açılan 1m mumların iğnesi dahil seviyeye değildiyse
    haber verir ve alarmı siler."""
    al = state.get("_alarms") or []
    if not al:
        return
    by = {r["sym"]: r for r in rows}
    m1 = {sym: klines(sym, "1m", 3) or [] for sym in {a["sym"] for a in al}}
    keep = []
    for a in al:
        r = by.get(a["sym"])
        if r:
            K = [k for k in m1[a["sym"]] if k["t"] >= a["t"] * 1000]
            hi = max([k["h"] for k in K] + [r["price"]])
            lo = min([k["l"] for k in K] + [r["price"]])
            if (a["dir"] == 1 and hi >= a["level"]) or (a["dir"] == -1 and lo <= a["level"]):
                if tg.send(f"🔔 <b>{a['sym']} {p(a['level'])} seviyesine geldi</b> "
                           f"({'yukarı' if a['dir'] == 1 else 'aşağı'}) — şu an {p(r['price'])}") or tg.dry_run:
                    continue
        keep.append(a)
    state["_alarms"] = keep


def daily_text(state, cfg, rows, day):
    """Gün sonu: bugün açılan / kapanan sinyaller, günün toplam R'si, hâlâ açık olanlar (anlık R)."""
    tz = ZoneInfo("Europe/Istanbul")
    same = lambda ts: datetime.fromtimestamp(ts, tz).strftime("%Y-%m-%d") == day
    opened, closed = 0, []
    for sym in cfg["symbols"]:
        for name, pst in state.get(sym, {}).get("sig", {}).items():
            for h in pst.get("hist", []):
                opened += bool(h.get("t_open")) and same(h["t_open"])
                if same(h["t"]):
                    closed.append((sym.replace("USDT", ""), h))
            pos = pst.get("pos")
            if pos and same(pos["t"] / 1000):
                opened += 1
    lines = [f"🌙 <b>Gün sonu — {day}</b>", f"Bugün açılan sinyal: <b>{opened}</b>, kapanan: <b>{len(closed)}</b>"]
    if closed:
        R = sum(h["r"] for _, h in closed)
        tbl = [f"{'Coin':<5}{'Yön':<6}{'Sonuç':>7}  Sebep"] + [
            f"{c:<5}{'LONG' if h['side'] == 1 else 'SHORT':<6}{h['r']:>+6.2f}R  {h['why'][:18]}" for c, h in closed]
        lines += [f"<pre>{chr(10).join(tbl)}</pre>", f"Günün toplamı: <b>{R:+.2f}R</b> (maliyet dahil)"]
    still = [(r, o) for r in rows for o in r["opened"]]
    if still:
        lines.append("<b>Hâlâ açık</b>")
        lines += [signal_card(r, o) for r, o in still]
    if PAPER:
        eq, _ = PAPER.equity(prices_of(rows))
        ps = PAPER.s
        today = [x for x in ps["hist"] if same(x["t"])]
        lines.append(f"🧾 Sanal hesap: bugün {len(today)} işlem kapandı, {sum(x['pnl'] for x in today):+.2f} USDT · "
                     f"açıkla <b>{eq:.2f}</b> USDT (başlangıç {ps['start']:.0f}, {(eq - ps['start']) / ps['start'] * 100:+.1f}%)")
    if DONCH:
        lines.append(DONCH.summary_line(prices_of(rows)))
    if CHOCH:
        lines.append(CHOCH.summary_line(prices_of(rows)))
    if INSIDE:
        lines.append(INSIDE.summary_line(prices_of(rows)))
    for acct in (OBFVG, QML):
        if acct:
            lines.append(acct.summary_line(prices_of(rows)))
    if MARKET:
        try:
            ctx = MARKET.context_lines()
            if ctx:
                lines += ["", "<b>Piyasa</b>"] + ctx
        except Exception as e:  # noqa: BLE001
            log.warning("piyasa bağlamı alınamadı: %s", e)
    lines.append("<i>Bilgi amaçlıdır, yatırım tavsiyesi değildir.</i>")
    return "\n".join(lines)


def daily_summary(state, cfg, rows, tg):
    """Her gün daily_summary_hour:55'te (İstanbul) bir kez."""
    h = cfg.get("daily_summary_hour")
    if h is None:
        return
    now = datetime.now(ZoneInfo("Europe/Istanbul"))
    day = now.strftime("%Y-%m-%d")
    if (now.hour, now.minute) >= (h, 55) and state.get("_daily_day") != day:
        if tg.send(daily_text(state, cfg, rows, day)) or tg.dry_run:
            state["_daily_day"] = day


PAT_WARN = "<i>Formasyon hedefleri backtestte kazandırmadı (10 coin, ort. −0.17R/işlem); sadece bilgi.</i>"


def active_patterns(a, atr, price, max_age=96, limit=3):
    """Son max_age mumda (15m'de 24 saat) kırılan grafik formasyonları ve klasik hedefleri.
    Dönüş: [dict(name, dir, level, target, stop, age, state)], önce aktifler, sonra en yeni; aynı formasyondan
    sadece en yenisi.
    state: 'aktif' / 'hedef geldi' / 'bozuldu' (kırılımdan sonraki mumlara ve anlık fiyata göre)."""
    ev = []
    bp.chart(a["h"], a["l"], a["c"], atr, events=ev)
    N, out, seen = len(a["c"]), [], set()
    for e in sorted(ev, key=lambda x: -x["i"]):
        if e["i"] < N - max_age or e["name"] in seen:
            continue
        seen.add(e["name"])
        d = e["dir"]
        hs = list(a["h"][e["i"] + 1:]) + [price]
        ls = list(a["l"][e["i"] + 1:]) + [price]
        fav, adv = (max(hs), min(ls)) if d == 1 else (min(ls), max(hs))
        state = "bozuldu" if (adv - e["stop"]) * d <= 0 else "hedef geldi" if (fav - e["target"]) * d >= 0 else "aktif"
        out.append(dict(e, age=N - 1 - e["i"], state=state))
    return sorted(out, key=lambda q: (q["state"] != "aktif", q["age"]))[:limit]


def pattern_lines(pats, price):
    """Formasyon satırları: ad, yön, kırılım, hedef ve bozulma seviyesi (anlık fiyata uzaklıkla)."""
    icon = {"aktif": "🟡", "hedef geldi": "✅", "bozuldu": "❌"}
    pc = lambda x: f"{(x - price) / price * 100:+.1f}%"
    out = []
    for q in pats:
        arrow = "" if q["name"][-1] in "↑↓" else (" ↑" if q["dir"] == 1 else " ↓")
        out.append(f"{icon[q['state']]} <b>{q['name']}</b>{arrow} · {q['state']} · "
                   f"{q['age'] * 15 // 60} sa {q['age'] * 15 % 60} dk önce kırıldı\n"
                   f"<code>kırılım {bi.num(q['level'])} │ hedef {bi.num(q['target'])} ({pc(q['target'])}) │ "
                   f"bozulma {bi.num(q['stop'])} ({pc(q['stop'])})</code>")
    return out


def coin_message(r, tg):
    """Tek coin: fiyat, değişim, yönler, RSI, açık sinyal kartı, aktif formasyonlar ve 15m grafik (seviyelerle)."""
    lines = [f"🪙 <b>{r['sym']}</b> {p(r['price'])}",
             f"<code>15dk {r['chg']:+.2f}% │ 24s {r['chg24']:+.1f}% │ RSI {r['rsi']:.0f}</code>",
             f"Supertrend: {r['dirs']}"]
    lines += [signal_card(r, o) for o in r["opened"]] or ["Açık sinyal yok."]
    K15, a15, levels = r["chart"]
    levels = list(levels or [])
    try:
        a = bi.from_klines(K15)
        vals, _ = bi.indicators(a["t"], a["o"], a["h"], a["l"], a["c"], a["v"], a["tb"])
        pats = active_patterns(a, vals["atr"], r["price"])
    except Exception as e:  # formasyon hatası mesajı engellemesin
        log.warning("formasyon hesaplanamadı: %s", e)
        pats = []
    lines.append("🧩 <b>Formasyonlar (son 24 saat)</b>")
    lines += pattern_lines(pats, r["price"]) or ["Son 24 saatte kırılan formasyon yok."]
    if pats:
        lines.append(PAT_WARN)
        q = next((x for x in pats if x["state"] == "aktif"), None)
        if q:
            levels += [(q["target"], f"{q['name']} hedef", "#a78bfa"), (q["stop"], f"{q['name']} bozulma", "#f59e0b")]
    tg.send("\n".join(lines))
    try:
        tg.send_photo(make_chart(r["sym"], K15, a15, "15m", levels=levels or None,
                                 title=f"{r['sym']} 15m — {p(r['price'])} | Supertrend {p(a15['st'])}"), f"{r['sym']} 15m")
    except Exception as e:
        log.warning("coin grafiği çizilemedi: %s", e)


def handle_commands(tg, state, cfg, rows, shared, whale=None, hl=None):
    """/btc, /coin SOL, /karne — sadece TELEGRAM_CHAT_ID sohbetinden.
    shared: bot coin_watch ile ortak. O zaman mesajlar okundu İŞARETLENMEZ (offset verilmez), coin_watch
    kendi komutlarını kaçırmasın; hangi mesajın cevaplandığı state["_cmd_seen"] ile izlenir."""
    seen = state.get("_cmd_seen")
    ups = tg.get_updates(0 if shared else (seen or 0) + 1)
    if not ups:
        return
    if seen is None:   # ilk çalışma: eski mesajları cevaplama
        state["_cmd_seen"] = max(u["update_id"] for u in ups)
        return
    for u in ups:
        if u["update_id"] <= seen:
            continue
        state["_cmd_seen"] = u["update_id"]
        m = u.get("message") or {}
        if str(m.get("chat", {}).get("id")) != str(tg.chat_id):
            continue
        parts = (m.get("text") or "").strip().split()
        c = parts[0].lower().split("@")[0] if parts else ""
        if c not in BTC_CMDS:
            continue   # coin_watch'ın komutu veya düz mesaj
        log.info("Komut alindi: %s", c)
        if c == "/btc":
            if rows:
                status_message(rows, cfg, tg)
            else:
                tg.send("Veri henüz hazır değil, bir dakika sonra tekrar dene.")
        elif c == "/coin":
            q = (parts[1] if len(parts) > 1 else "").upper().replace("USDT", "")
            r = next((x for x in rows if x["sym"] == q + "USDT"), None)
            if r:
                coin_message(r, tg)
            else:
                tg.send("Kullanım: /coin SOL\nCoinler: " + " ".join(x.replace("USDT", "") for x in cfg["symbols"]))
        elif c == "/karne":
            if len(parts) > 1 and parts[1].lower() in ("icmum", "içmum", "insidebar"):
                tg.send(INSIDE.text(prices_of(rows)) if INSIDE else "İç mum sanal hesap kapalı (btc_config.json → insidebar.enabled).")
            elif len(parts) > 1 and parts[1].lower() in ("obfvg", "ob"):
                tg.send(OBFVG.text(prices_of(rows)) if OBFVG else "OB+FVG sanal hesap kapalı (btc_config.json → obfvg.enabled).")
            elif len(parts) > 1 and parts[1].lower() == "qml":
                tg.send(QML.text(prices_of(rows)) if QML else "QML sanal hesap kapalı (btc_config.json → qml.enabled).")
            elif len(parts) > 1 and parts[1].lower() == "choch":
                tg.send(CHOCH.text(prices_of(rows)) if CHOCH else "CHoCH sanal hesap kapalı (btc_config.json → choch.enabled).")
            elif len(parts) > 1 and parts[1].lower() == "donchian":
                tg.send(DONCH.text(prices_of(rows)) if DONCH else "Donchian sanal portföy kapalı (btc_config.json → donchian.enabled).")
            elif len(parts) > 1 and parts[1].lower() in ("sanal", "paper"):
                tg.send(PAPER.text(prices_of(rows)) if PAPER else "Sanal hesap kapalı (btc_config.json → paper.enabled).")
            else:
                tg.send(karne_text(state, cfg, live_rows=rows))
        elif c == "/alarm":
            alarm_command(parts[1:], state, cfg, rows, tg)
        elif c == "/balina":
            if whale:
                whale.command(parts[1:], tg, state)
            else:
                tg.send("Balina takibi kapalı (btc_config.json → whale.enabled).")
        elif c == "/hl":
            if hl:
                hl.command(parts[1:], tg)
            else:
                tg.send("Hyperliquid takibi kapalı (btc_config.json → hyperliquid.enabled).")
        elif c == "/piyasa":
            tg.send(MARKET.piyasa_text(state) if MARKET else "Piyasa modülü kapalı (btc_config.json → market.enabled).")


def load_state():
    if STATE_PATH.exists():
        try:
            return json.loads(STATE_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    return {}


def save_state(s):
    tmp = STATE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(s, indent=1), encoding="utf-8")
    tmp.replace(STATE_PATH)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    load_env(ENV_PATH)
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    dry = "--dry-run" in sys.argv
    once = "--once" in sys.argv
    token = os.getenv("BTC_TELEGRAM_BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN", "")
    chat = os.getenv("BTC_TELEGRAM_CHAT_ID") or os.getenv("TELEGRAM_CHAT_ID", "")
    tg = Telegram(token, chat, dry_run=dry)
    if tg.dry_run and not dry:
        log.error("Telegram secret'lari bulunamadi, mesaj gonderilemez.")
    # Komutlar aynı botla; bot coin_watch ile ortaksa mesajlar okundu işaretlenmeden okunur
    shared = token == os.getenv("TELEGRAM_BOT_TOKEN", "")
    cmd = tg if token and chat and cfg.get("commands", True) else None

    max_minutes = fnum(sys.argv[sys.argv.index("--max-minutes") + 1]) if "--max-minutes" in sys.argv else 0
    started = time.time()
    force = (os.getenv("GITHUB_EVENT_NAME") == "workflow_dispatch"
             and os.getenv("AUTO_RELAUNCH", "false") != "true") or once
    state = load_state()
    global MARKET, PAPER, DONCH, CHOCH, INSIDE, OBFVG, QML
    if cfg.get("market", {}).get("enabled"):
        MARKET = btc_market.Market(cfg)
    if cfg.get("paper", {}).get("enabled"):
        PAPER = btc_paper.Paper(cfg, state)
    if cfg.get("donchian", {}).get("enabled"):
        DONCH = btc_donchian.Donchian(cfg, state)
    if cfg.get("choch", {}).get("enabled"):
        CHOCH = btc_choch.Choch(cfg, state)
    if cfg.get("insidebar", {}).get("enabled"):
        INSIDE = btc_choch.Choch(cfg, state, rule="E")
    if cfg.get("obfvg", {}).get("enabled"):
        OBFVG = btc_smc.Smc(cfg, state, rule="OBFVG")
    if cfg.get("qml", {}).get("enabled"):
        QML = btc_smc.Smc(cfg, state, rule="QML")
    hl = None
    if cfg.get("hyperliquid", {}).get("enabled") and not once:
        hl = btc_hyperliquid.HL(cfg)
        hl.start()
    whale = None
    if cfg.get("whale", {}).get("enabled") and not once:
        whale = btc_whale.Whale(cfg)
        whale.start()
    if not state.get("_started"):
        if tg.send("✅ btc_trend çalışıyor: " + ", ".join(cfg["symbols"])):
            state["_started"] = time.time()
    while True:
        t0 = time.time()
        rows = []   # tüm coinlerin son satırı (durum mesajı ve komutlar)
        for sym in cfg["symbols"]:
            try:
                row = check_symbol(sym, cfg, state, tg, force)
                if row:
                    rows.append(row)
            except Exception as e:  # bir hata döngüyü durdurmasın
                log.exception("%s hata: %s", sym, e)
        try:
            send_status(rows, cfg, state, tg)
        except Exception as e:
            log.exception("durum mesajı hata: %s", e)
        for fn in (lambda: weekly_karne(state, cfg, tg, rows), lambda: daily_summary(state, cfg, rows, tg),
                   lambda: check_alarms(state, rows, tg), lambda: DONCH and DONCH.tick(tg),
                   lambda: CHOCH and CHOCH.tick(tg), lambda: INSIDE and INSIDE.tick(tg),
                   lambda: OBFVG and OBFVG.tick(tg), lambda: QML and QML.tick(tg)):
            try:
                fn()
            except Exception as e:
                log.exception("karne/özet/alarm hata: %s", e)
        save_state(state)
        force = False
        if once:
            break
        iv = cfg.get("check_interval_sec", 60)
        if max_minutes and time.time() - started + iv > max_minutes * 60:
            log.info("Sure doldu, cikiliyor; sonraki calisma devralacak.")
            break
        # Beklerken komutlara her 5 sn bak (komut yoksa sadece uyur)
        while True:
            try:
                if cmd:
                    handle_commands(cmd, state, cfg, rows, shared, whale, hl)
            except Exception as e:
                log.exception("komut hata: %s", e)
            try:
                if whale:
                    whale.tick(tg, state)
                if MARKET and not once:
                    MARKET.tick(state, tg)
                if hl:
                    hl.tick(tg, state)
            except Exception as e:
                log.exception("balina/piyasa hata: %s", e)
            left = iv - (time.time() - t0)
            if left <= 0:
                break
            time.sleep(min(5, left) if cmd or whale or hl else max(5, left))
        save_state(state)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nDurduruldu.")
