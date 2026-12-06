"""btc_trader.py için sahte borsa ile senaryo testleri (ağ yok)."""
import json, sys, time, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tempfile; os.chdir(tempfile.gettempdir())
import btc_trader as T
T.STATE_PATH = T.Path(tempfile.gettempdir()) / "trader_state_test.json"
T.STOP_FILE = T.Path(tempfile.gettempdir()) / "TRADER_STOP_TEST"


class FakeEx:
    def __init__(self):
        self.px = 60000.0; self.amt = 0.0; self.entry = 0.0; self.bal = 1000.0
        self.algos = {}; self.nid = 1; self.log = []
    def filters(self): return dict(step=0.001, min_qty=0.001, max_qty=100, tick=0.1, min_notional=100)
    def balance(self): return self.bal, self.bal
    def position(self): return self.amt, self.entry
    def price(self): return self.px
    def set_leverage(self, l): self.log.append(("lev", l))
    def set_isolated(self): pass
    def market(self, side, qty, reduce=False):
        q = qty if side == "BUY" else -qty
        if reduce:
            pnl = (self.px - self.entry) * (-q)
            self.bal += pnl
        else:
            self.entry = self.px
        self.amt = round(self.amt + q, 8)
        self.log.append(("mkt", side, qty, reduce, self.px))
        return {"avgPrice": str(self.px), "executedQty": str(qty)}
    def stop_market(self, side, qty, trig):
        i = self.nid; self.nid += 1
        self.algos[i] = (side, qty, trig); self.log.append(("stop", side, qty, trig))
        return {"algoId": i}
    def open_algo(self): return [{"algoId": i} for i in self.algos]
    def cancel_algo(self, i): self.algos.pop(i, None)
    def cancel_all_algo(self): self.algos.clear()
    def trigger_stops(self):  # borsa tarafı stop simülasyonu
        for i, (side, qty, trig) in list(self.algos.items()):
            if (side == "SELL" and self.px <= trig) or (side == "BUY" and self.px >= trig):
                self.market(side, min(qty, abs(self.amt)), reduce=True); self.algos.pop(i)


class TG:
    dry_run = True; chat_id = "1"
    def __init__(self): self.msgs = []
    def send(self, t): self.msgs.append(t); print("  TG:", t.replace("\n", " | ")[:230]); return True


cfg = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "btc_config.json"), encoding="utf-8"))
cfg["trader"]["profile"] = "swing 4h/1h"   # senaryolar swing için yazıldı; multi ayrı test edilir


def frames_factory(state):
    def frames():
        K = [dict(t=state["t"] - 3600e3 * (2 - i), c=state["close"], o=0, h=0, l=0, v=1, tb=.6, ct=0) for i in range(3)]
        trig = dict(K=K, st=[None, (state["st_prev_lvl"], state["prev_dir"], 400), (state["st_lvl"], state["dir"], 400)],
                    ema20=state["close"] - 100 * state["dir"], rsi=50 + 5 * state["dir"], adx=state.get("adx", 30),
                    taker=0.6 if state["dir"] == 1 else 0.4)
        trend = dict(K=K, st=[(0, state["trend"], 1)] * 3, ema20=0, rsi=50, adx=30, taker=.5)
        return {"1h": trig, "4h": trend}
    return frames


def run(name, fn):
    print(f"\n=== {name}")
    if T.STATE_PATH.exists(): T.STATE_PATH.unlink()
    ex, tg = FakeEx(), TG()
    bot = T.Trader(cfg, ex, tg)
    s = dict(t=1_000_000_000_000, close=60000, st_lvl=59400, st_prev_lvl=61000, dir=1, prev_dir=-1, trend=1)
    bot.frames = frames_factory(s)
    fn(bot, ex, tg, s)
    return bot, ex, tg


def new_candle(s): s["t"] += 3600e3; s["prev_dir"] = s["dir"]


def sc_long_tp(bot, ex, tg, s):
    bot.step(); p = bot.st["pos"]
    assert p and p["side"] == 1 and ex.amt > 0 and len(ex.algos) == 1, "giriş/stop yok"
    print("  qty", p["qty"], "sl", p["sl"], "tp1", p["tp1"], "tp2", p["tp2"], "bal", ex.bal)
    new_candle(s); ex.px = p["tp1"] + 1; bot.step()
    p = bot.st["pos"]; assert p["tp1_hit"] and p["sl"] == round(p["entry"], 1) and len(ex.algos) == 1
    ex.px = p["tp2"] + 1; bot.step()
    assert bot.st["pos"] is None and abs(ex.amt) < 1e-9 and not ex.algos
    print("  OK bal", round(ex.bal, 2))


def sc_stop(bot, ex, tg, s):
    bot.step(); p = bot.st["pos"]
    new_candle(s); ex.px = p["sl"] - 5; ex.trigger_stops(); bot.step()
    assert bot.st["pos"] is None and ex.amt == 0
    print("  OK bal", round(ex.bal, 2), "(≈ -%1 risk beklenir)")


def sc_short_reverse(bot, ex, tg, s):
    s.update(dir=-1, prev_dir=1, trend=-1, st_lvl=60600, st_prev_lvl=59000); bot.step()
    assert bot.st["pos"]["side"] == -1 and ex.amt < 0
    new_candle(s); s.update(dir=1, st_lvl=59500); ex.px = 59800; bot.step()
    assert ex.amt == 0, "ters dönüşte kapanmadı"
    print("  OK (yeni giriş yok çünkü trend aşağı):", bot.st["pos"])


def sc_unknown(bot, ex, tg, s):
    ex.amt = 0.01; bot.step()
    assert bot.st["paused"] and bot.st["pos"] is None and ex.amt == 0.01
    print("  OK duraklatıldı, dokunulmadı")


def sc_filters(bot, ex, tg, s):
    s.update(trend=-1); bot.step()
    assert bot.st["pos"] is None
    s.update(trend=1, adx=10); new_candle(s); s["prev_dir"] = -1; bot.step()
    assert bot.st["pos"] is None
    print("  OK trend ters ve ADX düşükken işlem yok")


def sc_daily(bot, ex, tg, s):
    bot.step(); p = bot.st["pos"]
    new_candle(s); ex.bal = 960; ex.px = p["sl"] - 5; ex.trigger_stops(); bot.step()
    assert bot.st["paused"], "günlük limitte durmadı"
    s.update(dir=1, prev_dir=-1); new_candle(s); s["prev_dir"] = -1; bot.step()
    assert bot.st["pos"] is None
    print("  OK günlük limitte durdu")


def sc_stop_fail(bot, ex, tg, s):
    def boom(*a): raise RuntimeError("algo hata")
    ex.stop_market = boom; bot.step()
    assert bot.st["pos"] is None and ex.amt == 0 and bot.st["paused"]
    print("  OK stop konamayınca pozisyon kapandı ve durdu")


def sc_small_balance(bot, ex, tg, s):
    ex.bal = 50; bot.step()
    assert bot.st["pos"] is None
    print("  OK küçük bakiyede işlem açmadı")


for n, f in [("Long → TP1 → TP2", sc_long_tp), ("Long → borsada stop", sc_stop), ("Short → ters dönüş", sc_short_reverse),
             ("Bilinmeyen pozisyon", sc_unknown), ("Filtreler", sc_filters), ("Günlük zarar limiti", sc_daily),
             ("Stop konamadı", sc_stop_fail), ("Küçük bakiye", sc_small_balance)]:
    run(n, f)


def multi_test():
    """multi 15m profili: sinyal oylamadan gelir (filtre yok), 1h trend dönünce kapanır."""
    print("\n=== multi 15m → giriş → 1h trend dönüşü")
    if T.STATE_PATH.exists(): T.STATE_PATH.unlink()
    c2 = json.loads(json.dumps(cfg)); c2["trader"]["profile"] = "multi 15m"
    ex, tg = FakeEx(), TG()
    bot = T.Trader(c2, ex, tg)
    s = dict(t=1_000_000_000_000, close=60000, st_lvl=59400, st_prev_lvl=59300, dir=1, prev_dir=1, trend=1, adx=5)
    base = frames_factory(s)
    bot.frames = lambda: {"15m": base()["1h"], "1h": base()["4h"], "4h": base()["4h"]}
    calls = []
    bot.multi_signal = lambda trig, trend, F=None: calls.append(1) or ((59400.0, 1, 400.0) if trend["st"][-1][1] == 1 else None)
    bot.step()
    p = bot.st["pos"]
    assert p and p["side"] == 1 and ex.amt > 0, "multi sinyalde (ADX düşük olsa bile) long açmadı"
    bot.step()
    assert len(calls) == 1, "aynı mumda sinyal tekrar hesaplandı"
    s["trend"] = -1; new_candle(s); bot.step()
    assert bot.st["pos"] is None and ex.amt == 0, "1h trend dönünce kapanmadı"
    print("  OK multi: açtı, aynı mumda tekrar bakmadı, trend dönüşünde kapattı")
    # gerçek oylama fonksiyonu: kısa veride sinyal üretmemeli
    assert T.Trader.multi_signal(bot, base()["1h"], base()["4h"]) is None
    print("  OK kısa veride multi_signal None")


multi_test()
print("\nTÜM SENARYOLAR GEÇTİ")
