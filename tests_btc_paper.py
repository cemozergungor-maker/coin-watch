"""btc_paper.py (sanal hesap) senaryo testleri, ağ yok: python tests_btc_paper.py"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import btc_paper as P

CFG = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "btc_config.json"), encoding="utf-8"))


class TG:
    dry_run = True; chat_id = "1"
    def __init__(self): self.msgs = []
    def send(self, t): self.msgs.append(t); return True


def cfg(**paper):
    c = json.loads(json.dumps(CFG))
    c["paper"] = dict(c.get("paper", {}), enabled=True, **paper)
    c["min_order"] = {"BTCUSDT": [50.0, 0.001, 0.001], "SOLUSDT": [5.0, 0.01, 0.01]}
    return c


def pos(side, entry, sl):
    return dict(side=side, entry=entry, sl0=sl)


def near(a, b, eps=1e-6):
    assert abs(a - b) < eps, (a, b)


def test_open_tp1_breakeven():
    st, tg = {}, TG()
    pp = P.Paper(cfg(start_usdt=1000), st)
    pp.open("BTCUSDT [x]", "BTCUSDT", pos(1, 50000, 49500), 0.1, tg)   # risk 10 USDT / 500 = 0.02 BTC
    p = st["_paper"]["pos"]["BTCUSDT [x]"]
    near(p["qty"], 0.02)
    near(st["_paper"]["bal"], 1000 - 0.02 * 50000 * 0.0005)            # giriş maliyeti 0.5 USDT
    pp.tp1("BTCUSDT [x]", 50750, tg)                                      # 1.5R, yarısı kapanır
    near(p["qty"], 0.01)
    pp.close("BTCUSDT [x]", 50000, "başabaş stop", tg)
    h = st["_paper"]["hist"][-1]
    exp = 0.01 * 750 - 0.5 - 0.01 * 50750 * 0.0005 - 0.01 * 50000 * 0.0005
    near(h["pnl"], round(exp, 4), 1e-4)
    near(st["_paper"]["bal"], 1000 + exp, 1e-6)
    near(h["r"], round(exp / 10, 3), 1e-3)
    assert not st["_paper"]["pos"]


def test_short_stop_loss():
    st = {}
    pp = P.Paper(cfg(start_usdt=1000), st)
    pp.open("SOLUSDT [x]", "SOLUSDT", pos(-1, 100, 102), 0.14)
    pp.close("SOLUSDT [x]", 102, "STOP")
    h = st["_paper"]["hist"][-1]
    assert -1.2 < h["r"] < -1.0, h                                         # −1R eksi maliyet


def test_min_order_skip():
    st = {}
    pp = P.Paper(cfg(start_usdt=130), st)
    pp.open("BTCUSDT [x]", "BTCUSDT", pos(1, 50000, 48000), 0.1)           # 1.3/2000 = 0.00065 BTC < 0.001
    assert not st["_paper"]["pos"]
    assert st["_paper"]["skip"] == {"risk en küçük emrin altında": 1}


def test_margin_skip():
    st = {}
    pp = P.Paper(cfg(start_usdt=130, max_open=5), st)
    pp.open("BTCUSDT [a]", "BTCUSDT", pos(1, 50000, 49990), 0.1)           # dar stop: kaldıraç sınırına takılır
    p = st["_paper"]["pos"]["BTCUSDT [a]"]
    assert p["qty"] * 50000 <= 130 * 3, p                                  # ≤ 3x
    pp.open("BTCUSDT [b]", "BTCUSDT", pos(1, 50000, 49990), 0.1)           # teminat bitti
    assert "BTCUSDT [b]" not in st["_paper"]["pos"]
    assert st["_paper"]["skip"] == {"serbest teminat yetmiyor": 1}


def test_limits():
    st = {}
    pp = P.Paper(cfg(start_usdt=10000, max_open=2, max_trades_per_day=3), st)
    for k in "abc":
        pp.open(f"SOLUSDT [{k}]", "SOLUSDT", pos(1, 100, 99), 0.1)
    assert len(st["_paper"]["pos"]) == 2 and st["_paper"]["skip"] == {"aynı anda en fazla 2 pozisyon": 1}
    pp.close("SOLUSDT [a]", 99, "STOP")
    pp.close("SOLUSDT [b]", 99, "STOP")
    pp.open("SOLUSDT [d]", "SOLUSDT", pos(1, 100, 99), 0.1)                # 3. işlem
    pp.open("SOLUSDT [e]", "SOLUSDT", pos(1, 100, 99), 0.1)                # günlük sınır
    assert "günlük işlem sınırı (3)" in st["_paper"]["skip"]
    st2 = {}
    pp2 = P.Paper(cfg(start_usdt=1000, daily_loss_limit_pct=1.5), st2)
    for k in "ab":
        pp2.open(f"SOLUSDT [{k}]", "SOLUSDT", pos(1, 100, 99), 0.1)
        pp2.close(f"SOLUSDT [{k}]", 99, "STOP")                            # 2 × ~1% zarar
    pp2.open("SOLUSDT [c]", "SOLUSDT", pos(1, 100, 99), 0.1)
    assert "günlük zarar sınırı (%1.5)" in st2["_paper"]["skip"], st2["_paper"]["skip"]


def test_trend_integration():
    import btc_trend as T
    st, tg = {}, TG()
    c = cfg(start_usdt=1000)
    T.PAPER = P.Paper(c, st)
    key = "BTCUSDT [multi 15m]"
    pst = dict(pos=dict(side=1, entry=50000, sl=49500, sl0=49500, tp1=50750, tp2=51500, tp1_r=1.5, cost_pct=0.14, t=0))
    T.PAPER.open(key, "BTCUSDT", pst["pos"], 0.14, tg)
    T.close_signal(pst, tg, key, "TP2 🎯🎯", 51500)
    assert st["_paper"]["hist"][-1]["pnl"] > 0
    st["BTCUSDT"] = {"sig": {"multi 15m": pst}}
    txt = T.karne_text(st, c, live_rows=[dict(sym="BTCUSDT", price=51000)])
    print(txt)
    assert "Sanal hesap" in txt and "backtest" in txt
    assert "Sanal hesap" in T.daily_text(st, c, [], T.datetime.now(T.ZoneInfo("Europe/Istanbul")).strftime("%Y-%m-%d"))
    T.PAPER = None


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for t in tests:
        t()
        print("OK ", t.__name__)
    print(f"{len(tests)} test geçti")
