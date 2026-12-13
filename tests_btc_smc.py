"""btc_smc.py (OB+FVG / QML 4h sanal hesap) testleri, ağ yok: python tests_btc_smc.py
Backtest verisi varsa canlı kodu btc_smc_backtest.py ile karşılaştırır."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import btc_smc as S

CFG = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "btc_config.json"), encoding="utf-8"))
RULE_CFG = {"OBFVG": ("obfvg", True), "QML": ("qml", False)}


class TG:
    dry_run = True; chat_id = "1"
    def __init__(self): self.msgs = []
    def send(self, t): self.msgs.append(t); return True


def load_bt():
    try:
        import btc_smc_backtest as sb
        return sb
    except Exception as e:  # noqa: BLE001
        print("  (atlandı: backtest modülü yok:", e, ")")
        return None


def test_zones_match_backtest():
    sb = load_bt()
    if not sb:
        return
    for sym in ("BTCUSDT", "SOLUSDT"):
        sides = sb.build(sym, 4)
        for d, (X, zs) in sides.items():
            for rule in ("OBFVG", "QML"):
                live = S.zones(X["o"], X["h"], X["l"], X["c"], rule)
                assert [(a, float(b), float(c)) for a, b, c in live] == \
                       [(a, float(b), float(c)) for a, b, c in zs[rule]], (sym, d, rule)


def test_replay_matches_backtest_trades():
    """Son 1500 mumu canlı gibi oynat; kapanan işlemler backtest simülasyonuyla aynı olmalı."""
    sb = load_bt()
    if not sb:
        return
    import btc_price_action_backtest as pa
    B = pa.bars("BTCUSDT", 4)
    N = len(B["c"])
    start = N - 1500
    sides = sb.build("BTCUSDT", 4)
    bars = [dict(t=int(B["t"][i]), o=B["o"][i], h=B["h"][i], l=B["l"][i], c=B["c"][i]) for i in range(N)]
    for rule, (ck, filt) in RULE_CFG.items():
        # backtest: sadece start sonrası MSB'lerden doğan bölgeler
        cut = {d: (X, {rule: [z for z in zs[rule] if z[0] >= start]}) for d, (X, zs) in sides.items()}
        bt = sb.run_cfg(cut, rule, 4, "teyit", filt)
        cur = {"n": 0}

        def fetch(sym):
            n = cur["n"]
            return bars[:n] + [dict(bars[n], h=bars[n]["o"], l=bars[n]["o"], c=bars[n]["o"])]
        c = json.loads(json.dumps(CFG))
        c[ck] = dict(c[ck], enabled=True, symbols=["BTCUSDT"], start_usdt=1_000_000, risk_pct=0.01, max_leverage=100)
        c["min_order"] = {"BTCUSDT": [5.0, 0.0, 0.0]}
        st, tg = {}, TG()
        acct = S.Smc(c, st, fetch=fetch, rule=rule)
        for n in range(start + 1, N - 1):
            cur["n"] = n
            acct.tick(tg, now=(B["t"][n] + 60_000) / 1000)
        live = st[S.btc_choch.RULES[rule]["state"]]["hist"]
        k = min(len(live), len(bt)) - 1
        assert k >= 1 and abs(len(live) - len(bt)) <= 1, (rule, len(live), len(bt))
        for a, b in zip(live[:k], bt[:k]):
            assert abs(a["r"] - b[2]) < 0.02, (rule, a, b)
        print(f"  {rule}: {len(live)} canlı / {len(bt)} backtest işlem, ilk {k} aynı")


def test_separate_accounts_and_text():
    st = {}
    c = json.loads(json.dumps(CFG))
    a = S.Smc(c, st, fetch=lambda s: None, rule="OBFVG")
    b = S.Smc(c, st, fetch=lambda s: None, rule="QML")
    assert "_obfvg" in st and "_qml" in st and a.s is not b.s
    assert a.filt and not b.filt
    assert "QML" in b.text({}) and "trend filtresi yok" in b.text({}) and "EMA200" in a.text({})


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("OK", name)
    print("Hepsi geçti.")
