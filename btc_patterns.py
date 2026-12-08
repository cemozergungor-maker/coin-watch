#!/usr/bin/env python3
"""
btc_patterns.py — Mum ve grafik formasyonları (sadece geçmiş mumlarla, ileriye bakmadan).

Mum formasyonları (i. mum kapanışında):
  Yutan boğa/ayı · Çekiç / Kayan yıldız (trend sonunda) · Sabah / Akşam yıldızı · Üç beyaz asker / Üç kara karga
Grafik formasyonları (pivot tepe/dipler; pivot, k mum sonra kesinleşir):
  Dönüş: İkili/üçlü dip-tepe, OBO/TOBO, alçalan/yükselen takoz
  Devam: Boğa/ayı bayrağı, flama, fincan kulp, dikdörtgen (yatay kanal) kırılımı
  Kararsız: Simetrik / yükselen / alçalan üçgen (kırılım yönüne göre ↑ / ↓)
Her formasyon tespit edildiği mumdan itibaren HOLD mum boyunca oy verir.
Çıktı: mum oyu ve grafik oyu (+1 / −1 / 0) dizileri + her mum için formasyon adları.

Bilgi amaçlıdır; yatırım tavsiyesi değildir.
"""
import numpy as np

PIVOT_K = 5     # pivot: iki yanındaki 5 mumun en yükseği/en düşüğü
HOLD = 4        # formasyon oyu kaç mum geçerli


def candles(o, h, l, c, ema20):
    """Mum formasyonları: (oy dizisi, ad listesi[i] -> [isimler])."""
    N = len(c)
    body = abs(c - o)
    rng = np.maximum(h - l, 1e-12)
    up_sh = h - np.maximum(o, c)
    lo_sh = np.minimum(o, c) - l
    green, red = c > o, c < o
    pats = {}
    p1 = lambda x: np.r_[False, x[:-1]]
    p2 = lambda x: np.r_[False, False, x[:-2]]
    o1, c1, o2, c2 = np.r_[o[0], o[:-1]], np.r_[c[0], c[:-1]], np.r_[o[:2], o[:-2]], np.r_[c[:2], c[:-2]]
    b1, b2 = abs(c1 - o1), abs(c2 - o2)
    pats["Yutan boğa"] = (p1(red) & green & (o <= c1) & (c >= o1) & (body > b1), 1)
    pats["Yutan ayı"] = (p1(green) & red & (o >= c1) & (c <= o1) & (body > b1), -1)
    small = body <= 0.35 * rng
    pats["Çekiç"] = (small & (lo_sh >= 2 * np.maximum(body, 1e-12)) & (up_sh <= 0.15 * rng) & (c < ema20), 1)
    pats["Kayan yıldız"] = (small & (up_sh >= 2 * np.maximum(body, 1e-12)) & (lo_sh <= 0.15 * rng) & (c > ema20), -1)
    big2 = b2 >= 0.6 * np.r_[rng[:2], rng[:-2]]
    star = b1 <= 0.3 * np.maximum(b2, 1e-12)
    pats["Sabah yıldızı"] = (p2(red) & big2 & star & green & (c > (o2 + c2) / 2), 1)
    pats["Akşam yıldızı"] = (p2(green) & big2 & star & red & (c < (o2 + c2) / 2), -1)
    strong = body >= 0.5 * rng
    pats["Üç beyaz asker"] = (green & p1(green) & p2(green) & strong & p1(strong) & p2(strong) & (c > c1) & (c1 > c2), 1)
    pats["Üç kara karga"] = (red & p1(red) & p2(red) & strong & p1(strong) & p2(strong) & (c < c1) & (c1 < c2), -1)
    return _hold(pats, N)


def _hold(pats, N):
    """Tespitleri HOLD mum boyunca taşı; oy = boğa − ayı işareti."""
    names = [[] for _ in range(N)]
    bull, bear = np.zeros(N, int), np.zeros(N, int)
    for name, (hit, d) in pats.items():
        idx = np.flatnonzero(hit)
        for i in idx:
            for j in range(i, min(i + HOLD, N)):
                names[j].append(name)
                if d > 0:
                    bull[j] = 1
                else:
                    bear[j] = 1
    vote = bull - bear
    return vote, names


CHART_PATTERNS = (("İkili dip", 1), ("İkili tepe", -1), ("Üçlü dip", 1), ("Üçlü tepe", -1),
                  ("TOBO", 1), ("OBO", -1), ("Alçalan takoz", 1), ("Yükselen takoz", -1),
                  ("Simetrik üçgen ↑", 1), ("Simetrik üçgen ↓", -1), ("Yükselen üçgen ↑", 1), ("Yükselen üçgen ↓", -1),
                  ("Alçalan üçgen ↑", 1), ("Alçalan üçgen ↓", -1), ("Dikdörtgen ↑", 1), ("Dikdörtgen ↓", -1),
                  ("Boğa bayrağı", 1), ("Ayı bayrağı", -1), ("Boğa flaması", 1), ("Ayı flaması", -1),
                  ("Fincan kulp", 1))


def _line(p1, p2, i):
    """İki pivottan geçen çizginin i. mumdaki değeri."""
    (j1, y1), (j2, y2) = p1, p2
    return y2 + (y2 - y1) / (j2 - j1) * (i - j2) if j2 != j1 else y2


def chart(h, l, c, atr, events=None):
    """Grafik formasyonları (pivotlarla, ileriye bakmadan). Dönüş: (oy dizisi, ad listesi).
    Her formasyon, kırılım mumunda (kapanış seviyeyi ilk kez geçtiğinde) bir kez tetiklenir.
    events listesi verilirse her tetiklenmeye klasik "ölçülü hareket" bilgisi eklenir:
    dict(i, name, dir, level=kırılım seviyesi, target=hedef, stop=geçersizlik seviyesi)."""
    N, k = len(c), PIVOT_K
    ph, pl = [], []          # (indeks, fiyat) — kesinleşmiş son pivotlar
    pats = {n: (np.zeros(N, bool), d) for n, d in CHART_PATTERNS}
    used = set()

    def fire(name, key, cond, level=None, height=None, stop=None):
        if cond and key not in used:
            pats[name][0][i] = True
            used.add(key)
            if events is not None and level is not None:
                d = pats[name][1]
                events.append(dict(i=i, name=name, dir=d, level=float(level),
                                   target=float(level + d * height), stop=float(stop)))

    for i in range(2 * k, N):
        j = i - k
        if h[j] == h[j - k:j + k + 1].max():
            ph = (ph + [(j, h[j])])[-8:]
        if l[j] == l[j - k:j + k + 1].min():
            pl = (pl + [(j, l[j])])[-8:]
        a = atr[i] if np.isfinite(atr[i]) else 0
        if not a:
            continue
        up = lambda lvl: c[i] > lvl >= c[i - 1]          # seviyeyi yukarı ilk kez kesti
        dn = lambda lvl: c[i] < lvl <= c[i - 1]
        # İkili / üçlü dip-tepe: dipler (tepeler) birbirine yakın, aradaki tepe (dip) boyun çizgisi
        for cnt, nd, nt in ((3, "Üçlü dip", "Üçlü tepe"), (2, "İkili dip", "İkili tepe")):
            if len(pl) >= cnt:
                lows = pl[-cnt:]
                mids = [q for q in ph if lows[0][0] < q[0] < lows[-1][0]]
                if mids and max(x[1] for x in lows) - min(x[1] for x in lows) <= 0.5 * a:
                    nk, bot = max(q[1] for q in mids), min(x[1] for x in lows)
                    fire(nd, (nd, lows[-1][0]), up(nk), nk, nk - bot, bot)
            if len(ph) >= cnt:
                tops = ph[-cnt:]
                mids = [q for q in pl if tops[0][0] < q[0] < tops[-1][0]]
                if mids and max(x[1] for x in tops) - min(x[1] for x in tops) <= 0.5 * a:
                    nk, tp = min(q[1] for q in mids), max(x[1] for x in tops)
                    fire(nt, (nt, tops[-1][0]), dn(nk), nk, tp - nk, tp)
        # TOBO / OBO
        if len(pl) >= 3:
            (a1, s1), (_, hd), (a3, s3) = pl[-3:]
            mids = [q for q in ph if a1 < q[0] < a3]
            if mids and hd < min(s1, s3) - 0.5 * a and abs(s1 - s3) <= a:
                nk = max(q[1] for q in mids)
                fire("TOBO", ("TOBO", a3), up(nk), nk, nk - hd, s3)
        if len(ph) >= 3:
            (a1, s1), (_, hd), (a3, s3) = ph[-3:]
            mids = [q for q in pl if a1 < q[0] < a3]
            if mids and hd > max(s1, s3) + 0.5 * a and abs(s1 - s3) <= a:
                nk = min(q[1] for q in mids)
                fire("OBO", ("OBO", a3), dn(nk), nk, hd - nk, s3)
        # Son iki tepe ve iki dibe göre takoz / üçgen / dikdörtgen
        if len(ph) >= 2 and len(pl) >= 2 and i - max(ph[-1][0], pl[-1][0]) <= 40:
            T1, T2, D1, D2 = ph[-2], ph[-1], pl[-2], pl[-1]
            t1, t2, d1, d2 = T1[1], T2[1], D1[1], D2[1]
            flat_t, flat_d = abs(t2 - t1) <= 0.3 * a, abs(d2 - d1) <= 0.3 * a
            narrowing = (t1 - d1) > (t2 - d2) + 0.3 * a
            key = (T1[0], T2[0], D1[0], D2[0])
            top_line, bot_line = _line(T1, T2, i), _line(D1, D2, i)
            H = max(t1, t2) - min(d1, d2)                                       # formasyonun en geniş yeri
            if t2 < t1 - 0.3 * a and d2 < d1 - 0.3 * a and narrowing:          # iki çizgi aşağı, daralıyor
                fire("Alçalan takoz", ("aw",) + key, up(top_line), top_line, H, d2)
            elif t2 > t1 + 0.3 * a and d2 > d1 + 0.3 * a and narrowing:        # iki çizgi yukarı, daralıyor
                fire("Yükselen takoz", ("yw",) + key, dn(bot_line), bot_line, H, t2)
            elif flat_t and d2 > d1 + 0.3 * a:                                  # yatay direnç, yükselen dipler
                fire("Yükselen üçgen ↑", ("yu",) + key, up(max(t1, t2)), max(t1, t2), H, d2)
                fire("Yükselen üçgen ↓", ("yu",) + key, dn(bot_line), bot_line, H, t2)
            elif flat_d and t2 < t1 - 0.3 * a:                                  # yatay destek, alçalan tepeler
                fire("Alçalan üçgen ↑", ("au",) + key, up(top_line), top_line, H, d2)
                fire("Alçalan üçgen ↓", ("au",) + key, dn(min(d1, d2)), min(d1, d2), H, t2)
            elif t2 < t1 - 0.3 * a and d2 > d1 + 0.3 * a:                       # simetrik daralma
                fire("Simetrik üçgen ↑", ("su",) + key, up(top_line), top_line, H, d2)
                fire("Simetrik üçgen ↓", ("su",) + key, dn(bot_line), bot_line, H, t2)
            elif flat_t and flat_d and (max(t1, t2) - min(d1, d2)) >= 2 * a:     # yatay kanal
                fire("Dikdörtgen ↑", ("dk",) + key, up(max(t1, t2)), max(t1, t2), H, min(d1, d2))
                fire("Dikdörtgen ↓", ("dk",) + key, dn(min(d1, d2)), min(d1, d2), H, max(t1, t2))
        # Bayrak / flama: sert direk (≥4 ATR, ≤12 mum) + 4–20 mumluk sığ düzeltme + kırılım
        if i >= 40:
            for d, nb, nf in ((1, "Boğa bayrağı", "Boğa flaması"), (-1, "Ayı bayrağı", "Ayı flaması")):
                seg = slice(i - 24, i - 3)
                top = (i - 24) + int(np.argmax(h[seg]) if d > 0 else np.argmin(l[seg]))
                base_seg = slice(max(top - 12, 0), top + 1)
                base = (l[base_seg].min() if d > 0 else h[base_seg].max())
                pole = (h[top] - base) if d > 0 else (base - l[top])
                cons = slice(top + 1, i)
                if pole < 4 * a or not (4 <= i - top - 1 <= 20):
                    continue
                if d > 0:
                    if l[cons].min() < h[top] - 0.5 * pole:
                        continue
                    lvl = h[top:i].max()
                    hit = up(lvl)
                else:
                    if h[cons].max() > l[top] + 0.5 * pole:
                        continue
                    lvl = l[top:i].min()
                    hit = dn(lvl)
                half = (i - top - 1) // 2
                r1 = h[top + 1:top + 1 + half].max() - l[top + 1:top + 1 + half].min()
                r2 = h[top + 1 + half:i].max() - l[top + 1 + half:i].min()
                stp = l[cons].min() if d > 0 else h[cons].max()
                fire(nf if r2 < 0.7 * r1 else nb, ("fl", d, top), hit, lvl, pole, stp)
        # Fincan kulp: iki yakın tepe (kenar), arada ≥3 ATR derin dip, ≥20 mum; kulp sığ; kenarın kırılımı
        if len(ph) >= 2:
            L_, R_ = ph[-2], ph[-1]
            if R_[0] - L_[0] >= 20 and abs(R_[1] - L_[1]) <= a:
                depth = min(L_[1], R_[1]) - l[L_[0]:R_[0] + 1].min()
                handle = l[R_[0]:i].min() if i > R_[0] else R_[1]
                if depth >= 3 * a and (R_[1] - handle) <= depth / 3 and i - R_[0] <= 20:
                    rim = max(L_[1], R_[1])
                    fire("Fincan kulp", ("ck", R_[0]), up(rim), rim, depth, handle)
    return _hold(pats, N)
