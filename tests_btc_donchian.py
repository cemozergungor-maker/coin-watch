"""btc_donchian.py (Donchian sanal portföy) testleri, ağ yok: python tests_btc_donchian.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import btc_donchian as D

DAY = 86_400
T0 = 1_780_000_000 // DAY * DAY          # bir UTC gece yarısı (sn)


class TG:
    dry_run = True; chat_id = "1"
    def __init__(self): self.msgs = []
    def send(self, t): self.msgs.append(t); return True


def bars(closes, start_day):
    return [dict(t=(start_day + i) * DAY * 1000, o=c, h=c, l=c, c=c, v=1, tb=0.5) for i, c in enumerate(closes)]


def make(series, n_days, coins=("AAAUSDT", "BBBUSDT"), vol=0):
    """series: coin -> kapanış listesi. n_days: 'bugün'e kadar kaç gün kapandı. Ayrıca bitmemiş bugünün mumu eklenir."""
    def fetch(sym):
        cl = series[sym][:n_days + 1]          # son eleman: henüz kapanmamış bugün
        return bars(cl, T0 // DAY - n_days)
    cfg = {"symbols": list(coins), "account_usdt": 100, "donchian": {"cost_side_pct": 0.1, "vol_target_pct": vol}}
    return cfg, fetch


def test_signal_states():
    c = [10] * 20 + [11, 10.5, 10.4, 10.3, 10.2, 10.1, 10.0, 10.0, 10.0, 10.0, 10.0, 9.9]
    s = D.signal_states(c, 20, 10)
    assert s[19] == 0 and s[20] == 1            # 20 günlük zirvenin üstünde kapanış → al
    assert s[30] == 1                           # 10 gün içinde 10.0 var, 10.0 < 10.0 değil → tut
    assert s[31] == 0                           # 9.9 < son 10 günün dibi (10.0) → sat


def test_buy_hold_sell_with_cost():
    up = [10] * 25 + [12] + [12] * 15 + [11.9] * 5 + [9] + [9] * 5     # 25. günde kırılım, 46. günde 10g dibin altı
    flat = [10] * 60
    series = {"AAAUSDT": up, "BBBUSDT": flat}
    st, tg = {}, TG()
    cfg, fetch = make(series, 30)
    d = D.Donchian(cfg, st, fetch=fetch)
    assert d.tick(tg, now=T0 + 300)
    p = st["_donchian"]["pos"]["AAAUSDT"]
    assert abs(p["cost"] - 50) < 1e-9 and abs(p["qty"] - 50 * 0.999 / 12) < 1e-9   # 100/2 coin, %0.1 maliyet
    assert "BBBUSDT" not in st["_donchian"]["pos"]
    assert "AL AAA" in tg.msgs[-1] and "zaten trendde" in tg.msgs[-1]
    assert not d.tick(tg, now=T0 + 900)          # aynı gün ikinci kez çalışmaz
    # 17 gün sonra: kapanış 9 < son 10 günün dibi 11.9 → sat
    cfg, fetch = make(series, 47)
    d2 = D.Donchian(cfg, st, fetch=fetch)
    assert d2.tick(tg, now=T0 + 17 * DAY + 300)
    assert st["_donchian"]["pos"] == {}
    exp_cash = 50 + 50 * 0.999 / 12 * 9 * 0.999
    assert abs(st["_donchian"]["cash"] - exp_cash) < 1e-9
    h = st["_donchian"]["hist"][-1]
    assert h["sym"] == "AAAUSDT" and h["pnl"] < 0 and "SAT AAA" in tg.msgs[-1]


def test_only_closed_bars_and_missing_data():
    series = {"AAAUSDT": [10] * 30 + [99], "BBBUSDT": [10] * 31}    # 99 bitmemiş bugünün mumu: sayılmamalı
    st, tg = {}, TG()
    cfg, fetch = make(series, 30)
    d = D.Donchian(cfg, st, fetch=fetch)
    d.tick(tg, now=T0 + 300)
    assert st["_donchian"]["pos"] == {}
    st2 = {}
    cfg, _ = make(series, 30)
    d = D.Donchian(cfg, st2, fetch=lambda s: None)
    assert not d.tick(tg, now=T0 + 300) and "day" not in st2["_donchian"]
    assert not d.tick(tg, now=T0 + 400)          # 10 dk dolmadan tekrar denemez


def test_vol_scale_matches_backtest():
    import numpy as np
    import btc_donchian_plus_backtest as dp
    rng = np.random.default_rng(1)
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.05, 80)))      # ~%95 yıllık oynaklık
    bt = dp.vol_scale(c[None, :])[0, -1]
    live = D.vol_scale(list(c), 0.60, 30)
    assert abs(bt - live) < 1e-12 and 0.4 < live < 0.9, (bt, live)
    assert D.vol_scale([10.0] * 40, 0.6) == 1.0 and D.vol_scale([10.0] * 5, 0.6) == 1.0
    assert D.vol_scale(list(c), 0) == 1.0


def test_buy_size_scaled_by_vol():
    import random
    random.seed(3)
    up = [10.0]
    for _ in range(29):
        up.append(up[-1] * (1 + random.choice((-0.06, 0.06))))
    up = [min(x, 10.5) for x in up] + [20] * 10                   # oynak seyir, 30. günde kırılım
    series = {"AAAUSDT": up, "BBBUSDT": [10] * 45}
    st, tg = {}, TG()
    cfg, fetch = make(series, 35, vol=60)
    d = D.Donchian(cfg, st, fetch=fetch)
    assert d.tick(tg, now=T0 + 300)
    closed = up[:35]
    sc = D.vol_scale(closed, 0.6, 30)
    p = st["_donchian"]["pos"]["AAAUSDT"]
    assert sc < 1 and abs(p["cost"] - 50 * sc) < 1e-9, (sc, p)
    assert "oynaklık payı" in tg.msgs[-1]
    assert len(st["_donchian"]["lv"]["AAAUSDT"]) == 3
    assert "pay %" in d.text({})


def test_matches_backtest_state_machine():
    """Canlı durum makinesi, backtest koduyla (btc_pro_portfolio_backtest.donchian) aynı günleri long görmeli."""
    try:
        import numpy as np
        import btc_pro_portfolio_backtest as pp
        days, C, R, F = pp.matrices()
    except Exception as e:  # noqa: BLE001  önbellek yoksa atla
        print("  (atlandı: backtest verisi yok:", e, ")")
        return
    W = pp.donchian(C, pp.vol20(R), 20, 10, "eq", "LO")
    for k in range(len(pp.COINS)):
        ok = np.isfinite(C[k])
        live = D.signal_states(list(C[k][ok]), 20, 10)
        bt = (W[k][ok] > 0).astype(int)
        assert list(bt) == live, pp.COINS[k]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("OK", name)
    print("Hepsi geçti.")
