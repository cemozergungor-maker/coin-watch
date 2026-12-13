"""SMC 4h sanal hesapları (ileri test): btc_smc_backtest.py'de eğitimde seçilen iki ayar, kullanıcı isteğiyle.
  OB+FVG 4h = "OB + FVG (dragon fruit), 4h, teyit, EMA200"  (Smc(rule="OBFVG"), state _obfvg, config obfvg)
  QML 4h    = "Quasimodo (QML), 4h, teyit, filtresiz"      (Smc(rule="QML"),   state _qml,   config qml)
UYARI: ikisi de çıtayı geçmedi (test +16R t 0.9 / +13R t 0.8, eğitimde negatif). Sahte paradır.

Kural (btc_smc_backtest.py ile aynı; long, short tam ayna = fiyatlar negatif):
  MSB: alçalan tepeler varken (son salınım tepesi SH < öncekinden) kapanış SH'nin üstünde; her SH bir kez.
  m = SH pivotundan MSB mumuna en düşük mum; SL0 = SH pivotu anında bilinen son salınım dibi; low[m] < SL0 → likidite.
  OB+FVG bölgesi: m ve önceki 5 mumda son düşüş mumu (low–high), sonraki 3 mumda yükseliş FVG'si şart; MSB kapanışı
    EMA200 üstünde olmalı. Stop: OB dibi − 0.1 ATR(MSB mumu).
  QML bölgesi: likidite alındıysa tepe = SL0 (sol omuz), taban = low[m] (baş). Stop: baş − 0.1 ATR.
  Bölge MSB'den sonra en fazla 100 mum bekler, sadece İLK temas (low ≤ tepe). Temas mumu tepe üstünde kapanırsa
  sonraki mumun açılışından giriş (teyit); kapanmazsa bölge biter. Hedef 2R, en fazla 30 mum. Coin başına tek pozisyon
  (temas anında pozisyon açıksa bölge harcanır).
Yönetim ve hesap btc_choch.Choch ile aynı.
"""
import numpy as np

import btc_choch

K, LOOK, EXPIRE = 5, 5, 100

btc_choch.RULES.update({
    "OBFVG": dict(tag="OB+FVG 4h", icon="🐉", state="_obfvg", cfg="obfvg",
                  warn="<i>OB+FVG 4h backtestte çıtayı geçmedi (test +16R / 160 işlem, t 0.9; eğitimde −12R). Sahte "
                       "paradır, yatırım tavsiyesi değildir.</i>",
                  rule="4h MSB sonrası order block + FVG bölgesine ilk dönüşte teyitli giriş, stop OB'nin ötesi"),
    "QML": dict(tag="QML 4h", icon="🎯", state="_qml", cfg="qml", filt="trend filtresi yok",
                warn="<i>QML 4h backtestte çıtayı geçmedi (test +13R / 212 işlem, t 0.8; eğitimde −41R). Sahte paradır, "
                     "yatırım tavsiyesi değildir.</i>",
                rule="4h quasimodo (likidite alımı + MSB, sol omuz seviyesine ilk dönüşte teyitli giriş), stop başın ötesi"),
})


def atr(h, l, c, n=14):
    tr = np.maximum(h - l, np.maximum(abs(h - np.r_[c[0], c[:-1]]), abs(l - np.r_[c[0], c[:-1]])))
    out = np.empty_like(tr)
    out[0] = tr[0]
    for i in range(1, len(tr)):
        out[i] = (out[i - 1] * (n - 1) + tr[i]) / n
    return out


def swings(h, l):
    """j'de kesinleşmiş son/önceki salınım tepesi, tepe indeksi, son salınım dibi (backtest swings ile aynı)."""
    N = len(h)
    sh_, shp_, shi_, sl_ = (np.full(N, np.nan) for _ in range(4))
    sh = shp = sl = np.nan
    shi = -1
    for j in range(N):
        i = j - K
        if i >= K:
            if h[i] == h[i - K:i + K + 1].max():
                shp, sh, shi = sh, h[i], i
            if l[i] == l[i - K:i + K + 1].min():
                sl = l[i]
        sh_[j], shp_[j], shi_[j], sl_[j] = sh, shp, shi, sl
    return sh_, shp_, shi_, sl_


def zones(o, h, l, c, rule):
    """Long bölgeleri: [(j, tepe, taban)] (btc_smc_backtest.zones ile aynı)."""
    sh_, shp_, shi_, sl_ = swings(h, l)
    out, used = [], set()
    for j in range(1, len(c)):
        sh, shp = sh_[j - 1], shp_[j - 1]
        if not (np.isfinite(sh) and np.isfinite(shp) and sh < shp and c[j] > sh and sh not in used):
            continue
        used.add(sh)
        si = int(shi_[j - 1])
        m = si + int(np.argmin(l[si:j + 1]))
        sl0 = sl_[si]
        if rule == "QML":
            if np.isfinite(sl0) and l[m] < sl0:
                out.append((j, sl0, l[m]))
            continue
        ob = next((k for k in range(m, max(0, m - LOOK) - 1, -1) if c[k] < o[k]), -1)
        if ob >= 0 and any(l[k + 1] > h[k - 1] for k in range(ob + 1, min(ob + 4, j))):
            out.append((j, h[ob], l[ob]))
    return out


def entry_signal(o, h, l, c, a, rule, filt):
    """Long: son kapanmış mum bir bölgenin ilk teması ve teyitse stop; yoksa None."""
    n = len(c) - 1
    e = btc_choch.ema(c, 200) if filt else None
    for j, top, base in zones(o, h, l, c, rule):
        if j < n - EXPIRE or (filt and c[j] <= e[j]) or c[j] <= top:
            continue
        hit = np.flatnonzero(l[j + 1:n + 1] <= top)
        if len(hit) and j + 1 + hit[0] == n and c[n] > top:
            return base - 0.1 * a[j]
    return None


class Smc(btc_choch.Choch):
    def __init__(self, cfg, state, fetch=None, rule="OBFVG"):
        super().__init__(cfg, state, fetch=fetch, rule=rule)
        self.filt = cfg.get(btc_choch.RULES[rule]["cfg"], {}).get("ema_filter", rule == "OBFVG")

    def _signal(self, o, h, l, c):
        a = atr(h, l, c)
        s = entry_signal(o, h, l, c, a, self.rule, self.filt)
        if s is not None:
            return 1, s
        s = entry_signal(-o, -l, -h, -c, a, self.rule, self.filt)
        if s is not None:
            return -1, -s
        return None
