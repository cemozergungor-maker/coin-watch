"""btc_choch.py (CHoCH 4h sanal hesap) testleri, ağ yok: python tests_btc_choch.py
Backtest verisi (.cache_hist) varsa canlı kodu backtest koduyla karşılaştırır."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np

import btc_choch as C

H4 = C.H4
CFG = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "btc_config.json"), encoding="utf-8"))


class TG:
    dry_run = True; chat_id = "1"
    def __init__(self): self.msgs = []
    def send(self, t): self.msgs.append(t); return True


def cfg(**kw):
    c = json.loads(json.dumps(CFG))
    c["choch"] = dict(c.get("choch", {}), enabled=True, symbols=["BTCUSDT"], **kw)
    c["min_order"] = {"BTCUSDT": [5.0, 0.0, 0.0]}
    return c


def load_bt():
    try:
        import btc_price_action_backtest as pa
        return pa
    except Exception as e:  # noqa: BLE001
        print("  (atlandı: backtest modülü yok:", e, ")")
        return None


def test_signals_match_backtest():
    pa = load_bt()
    if not pa:
        return
    for sym in ("BTCUSDT", "SOLUSDT"):
        B = pa.bars(sym, 4)
        B["atr"] = pa.atr(B["h"], B["l"], B["c"])
        B["sw"] = pa.swings(B["h"], B["l"])
        assert pa.signals(B, "D") == C.choch_signals(B["h"], B["l"], B["c"]), sym
        assert pa.signals(B, "E") == C.inside_signals(B["h"], B["l"], B["c"]), sym


def test_replay_matches_backtest_trades():
    """Son 600 mumu mum mum canlı gibi oynat; açılan/kapanan işlemler backtest simülasyonuyla aynı olmalı."""
    for rule in ("D", "E"):
        _replay(rule)


def _replay(rule):
    pa = load_bt()
    if not pa:
        return
    B = pa.bars("BTCUSDT", 4)
    B["atr"] = pa.atr(B["h"], B["l"], B["c"])
    B["ema200"] = pa.ema(B["c"], 200)
    B["sw"] = pa.swings(B["h"], B["l"])
    N = len(B["c"])
    start = N - 600
    bt = [s for s in pa.signals(B, rule) if s[0] >= start]
    trades_bt = pa.simulate(B, bt, 4, True)
    # backtest EMA'sı 2020'den; canlı 1000 mumla → aynı olsun diye pencereyi 1000 mum değil tüm geçmiş veriyoruz
    bars = [dict(t=int(B["t"][i]), o=B["o"][i], h=B["h"][i], l=B["l"][i], c=B["c"][i]) for i in range(N)]
    cur = {"n": 0}

    def fetch(sym):
        n = cur["n"]
        return bars[:n] + [dict(bars[n], h=bars[n]["o"], l=bars[n]["o"], c=bars[n]["o"])]   # son: yeni açılan mum
    st, tg = {}, TG()
    c = cfg(start_usdt=1_000_000, risk_pct=0.01, max_leverage=100)
    c["insidebar"] = dict(c["choch"])
    ch = C.Choch(c, st, fetch=fetch, rule=rule)
    ch.fetch = fetch
    for n in range(start + 1, N - 1):
        cur["n"] = n
        ch.tick(tg, now=(B["t"][n] + 60_000) / 1000)
    live = st[C.RULES[rule]["state"]]["hist"]
    k = min(len(live), len(trades_bt)) - 1        # sondaki açık işlem hariç
    assert k >= 5, (len(live), len(trades_bt))
    for a, b in zip(live[:k], trades_bt[:k]):
        assert abs(a["r"] - b[2]) < 0.02, (a, b)


def test_stop_first_and_timeout():
    t0 = 1_780_000_000_000 // H4 * H4
    st, tg = {}, TG()
    ch = C.Choch(cfg(start_usdt=1000), st, fetch=lambda s: None)
    key = ch.key("BTCUSDT")
    ch.acct.open(key, "BTCUSDT", dict(entry=100.0, side=1, sl0=95.0), 0.14, tg)
    m = dict(stop=95.0, target=110.0, t_entry=t0, side=1)
    t = np.array([t0, t0 + H4]); o = np.array([100.0, 101]); h = np.array([111.0, 102]); l = np.array([94.0, 99])
    c = np.array([105.0, 100])
    assert ch._manage(key, m, t, o, h, l, c, tg)       # aynı mumda stop ve hedef → stop
    assert st["_choch"]["hist"][-1]["why"] == "stop" and st["_choch"]["hist"][-1]["r"] < -1
    ch.acct.open(key, "BTCUSDT", dict(entry=100.0, side=1, sl0=95.0), 0.14, tg)
    m = dict(stop=95.0, target=110.0, t_entry=t0, side=1)
    n = 30
    t = t0 + H4 * np.arange(n); o = np.full(n, 100.0); h = np.full(n, 101.0); l = np.full(n, 99.0); c = np.full(n, 100.5)
    assert ch._manage(key, m, t, o, h, l, c, tg)
    assert st["_choch"]["hist"][-1]["why"].startswith("süre doldu")


def test_separate_accounts():
    st = {}
    c = cfg()
    c["insidebar"] = dict(c["choch"])
    a, b = C.Choch(c, st, fetch=lambda s: None), C.Choch(c, st, fetch=lambda s: None, rule="E")
    assert a.s is not b.s and "_choch" in st and "_insidebar" in st
    assert a.key("BTCUSDT") != b.key("BTCUSDT") and "İç mum" in b.text({})


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("OK", name)
    print("Hepsi geçti.")

