#!/usr/bin/env python3
"""
btc_swing_multiyear.py — H5: mevcut filtreli swing sistemini (btc_backtest.simulate, btc_config.json
"signals" profilleri) 4 ayrı yılda (btc_hf_lib.YEARS, Y1..Y4) test eder.

  - btc_backtest.prep / simulate / variants / stats ve btc_signals DEĞİŞTİRİLMEDEN kullanılır.
  - Mumlar: btc_hf_lib 1m futures verisinden yeniden örneklenir (UTC hizalı; eksik dakikalı mumlar
    da tutulur, Binance'in kendi mumları gibi). ct = t + tf_ms - 1. q = c * v YAKLAŞIMI
    (simulate q kullanmıyor). Canlı sistem spot mumlarıyla çalışıyor; burada futures mumları var.
  - Tek sürekli çalıştırma (Y1 başından), işlemler çıkış zamanına göre yıllara ayrılır.
    simulate() dönem sonunda açık kalan pozisyonu kaydetmez (son işlem düşer).
  - 130 USDT simülasyonu: botun kuralı (btc_trader.try_entry): risk %1, miktar =
    min(risk / stop mesafesi, bakiye x 3 / fiyat x 0.98), 0.001 BTC adımına aşağı yuvarlanır,
    notional < 100 USDT ise işlem ATLANIR. Ek varyant: notional tabanı 100 USDT'ye yükseltilir
    (gerçek risk %1'i aşar), 3x sınırı aşılırsa atlanır.
    Giriş/stop bilgisi için bs.result_r çalışma anında sarmalanır (kaydetmek için; sonuç aynı).

Kullanım: python btc_swing_multiyear.py
"""
import json
import math
import os
from pathlib import Path

import numpy as np

import btc_backtest as bb
import btc_hf_lib as L
import btc_signals as bs

BASE = Path(__file__).resolve().parent
OUT = Path(os.getenv("H5_OUT", r"C:\Users\USER\AppData\Local\Temp\claude\s\248690888387\scratchpad\H5_results.md"))
LIVE = "Hepsi (canlı ayar)"
SHOW = ["Filtresiz", LIVE]

# --- giriş/stop kaydı için result_r sarmalayıcı (hesabı değiştirmez) ---
_orig_rr = bs.result_r
LOG = []


def _rr(pos, price, cost):
    r = _orig_rr(pos, price, cost)
    LOG.append(dict(entry=pos["entry"], sl0=pos["sl0"], side=pos["side"], exit=price))
    return r


bs.result_r = _rr


def candles(D, tf):
    """1m -> tf dakikalık mum listesi (btc_signals dict biçimi). Eksik dakikalı mumlar tutulur."""
    m = bb.TF_MIN[tf]
    t = D["t"]
    g = t // (m * L.MIN)
    idx = np.flatnonzero(np.r_[True, g[1:] != g[:-1]])
    end = np.r_[idx[1:], len(t)] - 1
    o, c = D["o"][idx], D["c"][end]
    h, l = np.maximum.reduceat(D["h"], idx), np.minimum.reduceat(D["l"], idx)
    v, tb = np.add.reduceat(D["v"], idx), np.add.reduceat(D["tb"], idx)
    ts = g[idx] * m * L.MIN
    short = int(((end - idx + 1) < m).sum())
    K = [dict(t=int(ts[j]), o=float(o[j]), h=float(h[j]), l=float(l[j]), c=float(c[j]), v=float(v[j]),
              ct=int(ts[j] + m * L.MIN - 1), q=float(c[j] * v[j]), tb=float(tb[j])) for j in range(len(idx))]
    # son mum tamamlanmamışsa at
    if K and K[-1]["ct"] >= int(t[-1]) + L.MIN:
        K.pop()
    return K, short


def run(profile, D, start_t):
    out = {}
    for vname, vc in bb.variants(profile):
        LOG.clear()
        tr = bb.simulate(vc, D, start_t)
        assert len(tr) == len(LOG)
        out[vname] = [{**b, **a} for a, b in zip(tr, LOG)]
    return out


def per_year(trades):
    res = []
    for _, y0, y1 in L.YEARS:
        ty = [x for x in trades if y0 <= x["t"] < y1]
        res.append(bb.stats(ty, (y1 - y0) / 86400_000, (y0 + y1) / 2))
    return res


def fmt_row(label, s):
    if not s.get("n"):
        return f"| {label} | 0 | – | – | – | – |"
    return f"| {label} | {s['n']} | %{s['win']:.0f} | {s['total']:+.1f} | {s['pf']:.2f} | {s['dd']:.1f} |"


def sim130(trades, floor):
    """Botun boyutlama kuralı. floor=True: notional 100 USDT tabanına yükseltilir."""
    bal, low, done, skip, risks = L.BAL, L.BAL, 0, 0, []
    for x in trades:
        entry, dist = x["entry"], abs(x["entry"] - x["sl0"])
        if not dist:
            continue
        risk_usdt = bal * 0.01
        cap = bal * 3 / entry * 0.98
        if floor:
            qty = math.ceil(max(risk_usdt / dist, L.MIN_NOTIONAL / entry) / 0.001 - 1e-9) * 0.001
            if qty > cap:
                skip += 1
                continue
        else:
            qty = math.floor(min(risk_usdt / dist, cap) / 0.001 + 1e-9) * 0.001
            if qty < 0.001 or qty * entry < L.MIN_NOTIONAL:
                skip += 1
                continue
        risks.append(qty * dist / bal * 100)
        bal += x["r"] * qty * dist
        low = min(low, bal)
        done += 1
    return dict(bal=bal, low=low, done=done, skip=skip, risk=np.mean(risks) if risks else 0)


def main():
    cfg = json.loads((BASE / "btc_config.json").read_text(encoding="utf-8"))
    profiles = list(cfg["signals"])
    tfs = sorted({p[k] for p in profiles for k in ("trend_tf", "trigger_tf", "filter_tf") if p.get(k)},
                 key=lambda x: bb.TF_MIN[x])
    print("Veri yükleniyor...")
    M = L.load_1m()
    D = {}
    notes = []
    for tf in tfs:
        K, short = candles(M, tf)
        print(f"{tf}: {len(K)} mum ({short} tanesinde eksik dakika var)")
        notes.append(f"{tf}: {len(K)} mum, {short} tanesinde eksik dakika")
        D[tf] = bb.prep(K, cfg.get("supertrend", {}))
    start_t = L.YEARS[0][1]
    first = M["t"][0]

    md = ["# H5 — Filtreli swing sistemi, 4 ayrı yıl (BTCUSDT futures mumları)", "",
          "Dönemler: " + "; ".join(y[0] for y in L.YEARS) + ".", "",
          "Mumlar 1m futures verisinden yeniden örneklendi (" + "; ".join(notes) + "). "
          f"Isınma: veri Y1 başından sadece {(start_t - first) / 86400_000:.1f} gün önce başlıyor; "
          "4h göstergeleri Y1'in ilk ~2 gününde oturmamış olabilir.", "",
          "**Örneklem notu:** profil parametreleri (Supertrend 10/3, stop/hedef R'leri, RSI) önceden belirlenmişti; "
          "filtreler (ADX 20, taker 0.55, maliyet koruması 4x) son 365 güne (≈Y4) bakılarak seçildi. "
          "Bu yüzden Y1-Y3 swing kuralları için fiilen örneklem dışı; Y4 filtreler için örneklem içi.", "",
          "Toplam R: maliyet dahil (işlem başı toplam maliyet notional'in %'si olarak, R'ye çevrilir). "
          "İşlemler çıkış zamanına göre yıllara ayrıldı; dönem sonunda açık işlem simulate() tarafından kaydedilmez.", ""]
    live_trades = None
    for cost in (None, 0.11):
        for p in profiles:
            pc = p if cost is None else {**p, "cost_pct": cost}
            ctxt = f"maliyet %{pc.get('cost_pct', 0.1)}" + (" (config)" if cost is None else "")
            res = run(pc, D, start_t)
            if cost is None and p.get("enabled") and p["name"] == cfg["trader"]["profile"]:
                live_trades = res[LIVE]
            md += [f"### {p['name']}{'' if p.get('enabled') else ' — CANLIDA KAPALI'} — {ctxt}", "",
                   "| Varyant / yıl | İşlem | İsabet | Toplam R | PF | Maks. DD (R) |", "|---|---:|---:|---:|---:|---:|"]
            print(f"\n== {p['name']} — {ctxt} ==")
            for vname in SHOW:
                ys = per_year(res[vname])
                for (label, _, _), s in zip(L.YEARS, ys):
                    row = fmt_row(f"{vname} — {label.split(' ')[0]}", s)
                    md.append(row)
                    print(row)
                allt = bb.stats([x for x in res[vname] if x["t"] >= start_t], 4 * 365, 0)
                row = fmt_row(f"{vname} — 4 yıl toplam", allt)
                md.append(row)
                print(row)
            md.append("")

    md += ["## 130 USDT simülasyonu — canlı swing ayarı (swing 4h/1h, Hepsi, maliyet config)", "",
           "Botun kuralı: risk %1, miktar = min(risk/stop mesafesi, bakiye×3/fiyat×0.98), 0.001 BTC adımına aşağı "
           "yuvarlama, notional < 100 USDT ise işlem atlanır. 'Taban 100' varyantı: notional en az 100 USDT "
           "(gerçek risk %1'in üstüne çıkar), 3x sınırı aşılırsa atlanır. Likidasyon modellenmedi (izole 3x'te "
           "likidasyon ~%33 hareket; stop 1-3 ATR ile çok daha yakın; boşluk riski hariç). Günlük işlem/zarar limitleri "
           "modellenmedi (yılda ~onlarca işlemde etkisiz).", "",
           "| Kural | Dönem | Açılan | Atlanan | Ort. gerçek risk % | Son bakiye | En düşük |", "|---|---|---:|---:|---:|---:|---:|"]
    print("\n== 130 USDT simülasyonu (canlı swing) ==")
    if live_trades is not None:
        for floor in (False, True):
            name = "Taban 100" if floor else "Bot kuralı (atla)"
            periods = [(y[0].split(" ")[0], [x for x in live_trades if y[1] <= x["t"] < y[2]]) for y in L.YEARS]
            periods.append(("Y1-Y4 sürekli", [x for x in live_trades if x["t"] >= start_t]))
            for lab, tr in periods:
                s = sim130(tr, floor)
                row = (f"| {name} | {lab} | {s['done']} | {s['skip']} | {s['risk']:.2f} | "
                       f"{s['bal']:.1f} | {s['low']:.1f} |")
                md.append(row)
                print(row)
    md += ["", "Bilgi amaçlıdır, yatırım tavsiyesi değildir. Geçmiş sonuç geleceği garanti etmez."]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(md), encoding="utf-8")
    print(f"\nYazıldı: {OUT}")


if __name__ == "__main__":
    main()
