#!/usr/bin/env python3
"""
btc_backtest.py — btc_config.json'daki sinyal profillerini geçmiş Binance verisinde test eder.

Canlı sistemle aynı kural kodunu (btc_signals.py) kullanır. Her profil için filtre varyantlarını
(filtresiz, +ADX, +alıcı/satıcı baskısı, +maliyet koruması, hepsi) maliyet dahil karşılaştırır.

Temkinli varsayımlar:
  - Giriş, sinyal mumunun kapanış fiyatından.
  - Aynı mumda hem stop hem hedef görülürse önce stop sayılır.
  - TP1'de pozisyonun yarısı kapanır, stop girişe çekilir.
  - Maliyet (komisyon + kayma) her işlemden düşülür.

Kullanım:
    python btc_backtest.py --days 365 [--cost 0.1] [--telegram]
"""
import argparse
import bisect
import json
import os
import time
from pathlib import Path

import btc_signals as bs

BASE_DIR = Path(__file__).resolve().parent
TF_MIN = {"5m": 5, "15m": 15, "1h": 60, "4h": 240, "1d": 1440}


def prep(K, st_cfg):
    c = [k["c"] for k in K]
    return dict(K=K, ct=[k["ct"] for k in K], st=bs.supertrend_series(K, st_cfg.get("atr_period", 10),
                                                                       st_cfg.get("multiplier", 3.0)),
                ema20=bs.ema_series(c, 20), rsi=bs.rsi_series(c), adx=bs.adx_series(K))


def dir_at(D, t):
    j = bisect.bisect_right(D["ct"], t) - 1
    return D["st"][j][1] if j >= 0 and D["st"][j] else None


def simulate(sc, D, start_t):
    trig, trend = D[sc["trigger_tf"]], D[sc["trend_tf"]]
    filt = D.get(sc.get("filter_tf")) if sc.get("filter_tf") else None
    K, ST = trig["K"], trig["st"]
    cost = sc.get("cost_pct", 0.1)
    trades, pos = [], None

    def close(price, why, i):
        nonlocal pos
        trades.append(dict(r=bs.result_r(pos, price, cost), side=pos["side"], t=K[i]["ct"], why=why))
        pos = None

    for i in range(1, len(K)):
        k = K[i]
        if ST[i] is None or ST[i - 1] is None:
            continue
        if pos:
            s = pos["side"]
            adverse = k["l"] if s == 1 else k["h"]
            favor = k["h"] if s == 1 else k["l"]
            if (adverse - pos["sl"]) * s <= 0:
                close(pos["sl"], "BE" if pos.get("tp1_hit") else "SL", i)
            else:
                if not pos.get("tp1_hit") and (favor - pos["tp1"]) * s >= 0:
                    pos["tp1_hit"] = True
                    pos["sl"] = pos["entry"]
                if (favor - pos["tp2"]) * s >= 0:
                    close(pos["tp2"], "TP2", i)
            if pos:
                if ST[i][1] == -s:
                    close(k["c"], "ters dönüş", i)
                elif dir_at(trend, k["ct"]) == -s:
                    close(k["c"], "trend döndü", i)
        if pos or k["ct"] < start_t or ST[i][1] == ST[i - 1][1]:
            continue
        s = ST[i][1]
        dist, sl, tp1, tp2 = bs.levels(s, k["c"], ST[i][0], ST[i][2], sc)
        ctx = dict(trend_dir=dir_at(trend, k["ct"]), filter_dir=dir_at(filt, k["ct"]) if filt else None,
                   close=k["c"], ema20=trig["ema20"][i], rsi=trig["rsi"][i], adx=trig["adx"][i],
                   taker=bs.taker_ratio(K, i, 3), risk_pct=dist / k["c"] * 100)
        if bs.entry_reasons(s, ctx, sc):
            continue
        pos = dict(side=s, entry=k["c"], sl=sl, sl0=sl, tp1=tp1, tp2=tp2, tp1_r=sc.get("tp1_r", 1.5))
    return trades


def stats(trades, days, mid_t):
    n = len(trades)
    if not n:
        return dict(n=0)
    rs = [t["r"] for t in trades]
    eq = peak = dd = 0.0
    for r in rs:
        eq += r
        peak = max(peak, eq)
        dd = min(dd, eq - peak)
    pos_sum = sum(r for r in rs if r > 0)
    neg_sum = -sum(r for r in rs if r < 0)
    return dict(n=n, win=sum(r > 0.05 for r in rs) / n * 100, avg=sum(rs) / n, total=sum(rs),
                pf=pos_sum / neg_sum if neg_sum else float("inf"), dd=dd, per_week=n / days * 7,
                h1=sum(t["r"] for t in trades if t["t"] < mid_t), h2=sum(t["r"] for t in trades if t["t"] >= mid_t),
                longs=sum(t["side"] == 1 for t in trades))


def variants(sc):
    off = dict(adx_min=0, taker_min=0, min_risk_cost_mult=0)
    return [
        ("Filtresiz", {**sc, **off}),
        ("+ADX", {**sc, **off, "adx_min": sc.get("adx_min", 20)}),
        ("+Alıcı/satıcı baskısı", {**sc, **off, "taker_min": sc.get("taker_min", 0.55)}),
        ("+Maliyet koruması", {**sc, **off, "min_risk_cost_mult": sc.get("min_risk_cost_mult", 4)}),
        ("Hepsi (canlı ayar)", dict(sc)),
    ]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=365)
    ap.add_argument("--cost", type=float, default=None, help="işlem başı toplam maliyet %% (varsayılan: config)")
    ap.add_argument("--telegram", action="store_true")
    a = ap.parse_args()

    cfg = json.loads((BASE_DIR / "btc_config.json").read_text(encoding="utf-8"))
    profiles = list(cfg["signals"])  # kapalı profiller de test edilir
    sym = "BTCUSDT"
    tfs = sorted({p[k] for p in profiles for k in ("trend_tf", "trigger_tf", "filter_tf") if p.get(k)},
                 key=lambda x: TF_MIN[x])
    now = time.time() * 1000
    D = {}
    for tf in tfs:
        warm = 250 * TF_MIN[tf] / 1440  # göstergeler oturana kadar ek gün
        K = [k for k in bs.history(sym, tf, a.days + warm) if k["ct"] < now]  # sadece kapanmış mumlar
        print(f"{tf}: {len(K)} mum")
        D[tf] = prep(K, cfg.get("supertrend", {}))
    start_t = now - a.days * 86400_000
    mid_t = now - a.days * 86400_000 / 2
    first = D[tfs[0]]["K"]
    bh = (first[-1]["c"] / next(k for k in first if k["ct"] >= start_t)["c"] - 1) * 100

    lines = [f"## BTCUSDT backtest — son {a.days} gün", "",
             f"Maliyet: işlem başı %{a.cost if a.cost is not None else 'config'}. "
             f"Aynı dönemde BTC al-tut: {bh:+.1f}%.", ""]
    tg_lines = [f"🧪 <b>BTC backtest — son {a.days} gün</b> (maliyet dahil, al-tut {bh:+.1f}%)"]
    result = {}
    for p in profiles:
        if a.cost is not None:
            p = {**p, "cost_pct": a.cost}
        lines += [f"### {p['name']}{'' if p.get('enabled') else ' — CANLIDA KAPALI'}  (trend {p['trend_tf']}, tetik {p['trigger_tf']}"
                  f"{', filtre ' + p['filter_tf'] if p.get('filter_tf') else ''})", "",
                  "| Varyant | İşlem | Haftada | İsabet | Ort. R | Toplam R | PF | Maks. DD (R) | 1. yarı R | 2. yarı R |",
                  "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
        result[p["name"]] = {}
        for vname, vc in variants(p):
            st = stats(simulate(vc, D, start_t), a.days, mid_t)
            result[p["name"]][vname] = st
            if not st["n"]:
                lines.append(f"| {vname} | 0 | – | – | – | – | – | – | – | – |")
                continue
            lines.append(f"| {vname} | {st['n']} | {st['per_week']:.1f} | %{st['win']:.0f} | {st['avg']:+.2f} | "
                         f"{st['total']:+.1f} | {st['pf']:.2f} | {st['dd']:.1f} | {st['h1']:+.1f} | {st['h2']:+.1f} |")
        live = result[p["name"]]["Hepsi (canlı ayar)"]
        best = max(result[p["name"]].items(), key=lambda kv: kv[1].get("total", -1e9))
        tg_lines.append(f"\n<b>{p['name']}</b>")
        if live["n"]:
            tg_lines.append(f"Canlı ayar: {live['n']} işlem, isabet %{live['win']:.0f}, toplam {live['total']:+.1f}R, "
                            f"PF {live['pf']:.2f}, maks. düşüş {live['dd']:.1f}R")
        else:
            tg_lines.append("Canlı ayar: hiç işlem yok")
        if best[1].get("n"):
            tg_lines.append(f"En iyi varyant: {best[0]} ({best[1]['total']:+.1f}R, {best[1]['n']} işlem)")
        lines.append("")
    lines += ["R: işlem başına riske edilen tutar (giriş–stop). PF: kâr faktörü. "
              "1. ve 2. yarı: dönemin iki yarısındaki toplam R (tutarlılık kontrolü).",
              "Geçmiş sonuç gelecekte aynı sonucu garanti etmez."]
    text = "\n".join(lines)
    print(text)
    print("RESULT_JSON: " + json.dumps(result, ensure_ascii=False))
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(text + "\n")
    if a.telegram:
        from coin_watch import Telegram, load_env
        load_env(BASE_DIR / ".env")
        tg = Telegram(os.getenv("BTC_TELEGRAM_BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN", ""),
                      os.getenv("BTC_TELEGRAM_CHAT_ID") or os.getenv("TELEGRAM_CHAT_ID", ""))
        tg.send("\n".join(tg_lines) + "\n\nTam tablo: GitHub → Actions → btc-backtest\n"
                "<i>Geçmiş sonuç geleceği garanti etmez.</i>")


if __name__ == "__main__":
    main()
