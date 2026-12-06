#!/usr/bin/env python3
"""
btc_trader.py — btc_config.json'daki sinyal profiliyle Binance USDⓈ-M vadeli işlemlerde BTCUSDT
long/short pozisyonlarını OTOMATİK açar ve yönetir.

!!! GitHub'da DEĞİL, kendi bilgisayarında (Türkiye'de) çalıştırılır. Binance ABD'den erişimi yasaklar.
!!! Varsayılan mod testnet'tir (sahte para). Gerçek hesaba geçmek için README'deki adımlara bak.

Akış:
  - Sinyal: btc_signals.py (backtest ile aynı kural). Sadece kapanmış mumlarla karar verir.
    Profil "type": "multi" ise (multi 15m) btc_ind15.py oylaması kullanılır — btc_trend'deki sinyalin aynısı.
  - Giriş: piyasa emri. Boyut = bakiye x risk% / stop mesafesi (kaldıraç sınırıyla).
  - Stop: borsada STOP_MARKET (algoOrder). Bilgisayar kapansa bile stop borsada durur.
  - TP1 (1.5R): pozisyonun yarısı kapanır, stop girişe çekilir. TP2 (3R): kalanı kapanır.
  - Ters 1h Supertrend dönüşü veya 4h trend dönüşü: kalan pozisyon kapanır.
  - Koruma: günlük zarar limiti, günlük işlem limiti, bilinmeyen pozisyonda durma,
    stop konamazsa pozisyonu hemen kapatma, Telegram'dan /dur /kapat /devam /durum.

Kullanım:
    python btc_trader.py            # sürekli çalışır (Ctrl+C ile durur)
    python btc_trader.py --once     # tek kontrol (deneme)

Bilgi ve araç amaçlıdır; yatırım tavsiyesi değildir. Kaldıraçlı işlem sermayenin tamamını kaybettirebilir.
"""
import hashlib
import hmac
import json
import logging
import math
import os
import sys
import time
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

import requests

import btc_signals as bs
import btc_ind15 as bi
from coin_watch import Telegram, load_env

BASE_DIR = Path(__file__).resolve().parent
STATE_PATH = BASE_DIR / "trader_state.json"
STOP_FILE = BASE_DIR / "TRADER_STOP"
BASES = {"testnet": "https://demo-fapi.binance.com", "live": "https://fapi.binance.com"}
SYM = "BTCUSDT"
log = logging.getLogger("btc_trader")


class ApiError(Exception):
    pass


# --------------------------------------------------------------------------- #
# Binance USDⓈ-M Futures istemcisi (sadece gereken uçlar)
# --------------------------------------------------------------------------- #
class Futures:
    def __init__(self, mode, key, secret):
        self.base = BASES[mode]
        self.key, self.secret = key, secret
        self.offset = 0
        self.s = requests.Session()
        self.s.headers["X-MBX-APIKEY"] = key

    def _req(self, method, path, params=None, signed=False):
        params = dict(params or {})
        if signed:
            params["timestamp"] = int(time.time() * 1000 + self.offset)
            params["recvWindow"] = 5000
            q = urllib.parse.urlencode(params)
            q += "&signature=" + hmac.new(self.secret.encode(), q.encode(), hashlib.sha256).hexdigest()
        else:
            q = urllib.parse.urlencode(params)
        r = self.s.request(method, f"{self.base}{path}?{q}", timeout=20)
        try:
            d = r.json()
        except ValueError:
            raise ApiError(f"{r.status_code} {r.text[:200]}")
        if r.status_code != 200 or (isinstance(d, dict) and d.get("code", 0) not in (0, 200) and "msg" in d):
            raise ApiError(f"{r.status_code} {d}")
        return d

    def sync_time(self):
        self.offset = self._req("GET", "/fapi/v1/time")["serverTime"] - time.time() * 1000

    def klines(self, interval, limit=300):
        return [bs.parse(k) for k in self._req("GET", "/fapi/v1/klines",
                                                {"symbol": SYM, "interval": interval, "limit": limit})]

    def price(self):
        return float(self._req("GET", "/fapi/v1/ticker/price", {"symbol": SYM})["price"])

    def filters(self):
        info = self._req("GET", "/fapi/v1/exchangeInfo")
        s = next(x for x in info["symbols"] if x["symbol"] == SYM)
        f = {x["filterType"]: x for x in s["filters"]}
        return dict(step=float(f["MARKET_LOT_SIZE"]["stepSize"]), min_qty=float(f["MARKET_LOT_SIZE"]["minQty"]),
                    max_qty=float(f["MARKET_LOT_SIZE"]["maxQty"]), tick=float(f["PRICE_FILTER"]["tickSize"]),
                    min_notional=float(f.get("MIN_NOTIONAL", {}).get("notional", 5)))

    def dual_side(self):
        return self._req("GET", "/fapi/v1/positionSide/dual", signed=True)["dualSidePosition"]

    def _v3(self, name, params=None):
        try:
            return self._req("GET", f"/fapi/v3/{name}", params, signed=True)
        except ApiError:
            return self._req("GET", f"/fapi/v2/{name}", params, signed=True)

    def balance(self):
        for a in self._v3("balance"):
            if a["asset"] == "USDT":
                return float(a["balance"]), float(a["availableBalance"])
        return 0.0, 0.0

    def position(self):
        for p in self._v3("positionRisk", {"symbol": SYM}):
            if p["symbol"] == SYM:
                return float(p["positionAmt"]), float(p["entryPrice"])
        return 0.0, 0.0

    def set_leverage(self, lev):
        return self._req("POST", "/fapi/v1/leverage", {"symbol": SYM, "leverage": lev}, signed=True)

    def set_isolated(self):
        try:
            self._req("POST", "/fapi/v1/marginType", {"symbol": SYM, "marginType": "ISOLATED"}, signed=True)
        except ApiError as e:
            if "-4046" not in str(e):  # zaten ISOLATED
                raise

    def market(self, side, qty, reduce=False):
        p = {"symbol": SYM, "side": side, "type": "MARKET", "quantity": fmt(qty), "newOrderRespType": "RESULT"}
        if reduce:
            p["reduceOnly"] = "true"
        return self._req("POST", "/fapi/v1/order", p, signed=True)

    def stop_market(self, side, qty, trigger):
        # 9 Aralık 2025'ten beri koşullu emirler sadece algoOrder ucundan kabul ediliyor.
        return self._req("POST", "/fapi/v1/algoOrder", {
            "algoType": "CONDITIONAL", "symbol": SYM, "side": side, "type": "STOP_MARKET",
            "quantity": fmt(qty), "triggerPrice": fmt(trigger), "reduceOnly": "true",
            "workingType": "MARK_PRICE", "priceProtect": "true"}, signed=True)

    def open_algo(self):
        d = self._req("GET", "/fapi/v1/openAlgoOrders", {"symbol": SYM}, signed=True)
        return d.get("orders", []) if isinstance(d, dict) else (d or [])

    def cancel_algo(self, algo_id):
        try:
            self._req("DELETE", "/fapi/v1/algoOrder", {"symbol": SYM, "algoId": algo_id}, signed=True)
        except ApiError as e:
            log.warning("Stop iptal edilemedi (zaten tetiklenmiş olabilir): %s", e)

    def cancel_all_algo(self):
        for o in self.open_algo():
            self.cancel_algo(o["algoId"])


def fmt(x):
    return f"{x:.8f}".rstrip("0").rstrip(".")


def floor_step(x, step):
    return math.floor(x / step + 1e-9) * step


def round_tick(x, tick):
    return round(round(x / tick) * tick, 8)


# --------------------------------------------------------------------------- #
# Bot
# --------------------------------------------------------------------------- #
class Trader:
    def __init__(self, cfg, ex: Futures, tg: Telegram, cmd_tg: Telegram = None):
        self.cfg, self.ex, self.tg, self.cmd = cfg, ex, tg, cmd_tg
        self.tc = cfg["trader"]
        self.sc = next(p for p in cfg["signals"] if p["name"] == self.tc["profile"])
        self.st = self.load()
        self.f = ex.filters()

    # ---- durum ----
    def load(self):
        if STATE_PATH.exists():
            try:
                return json.loads(STATE_PATH.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                pass
        return {"paused": False, "pos": None, "day": None, "stats": {"n": 0, "win": 0, "sum_r": 0.0, "pnl": 0.0}}

    def save(self):
        tmp = STATE_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.st, indent=1), encoding="utf-8")
        tmp.replace(STATE_PATH)

    def say(self, msg):
        log.info(msg.replace("<b>", "").replace("</b>", ""))
        self.tg.send(f"🤖 <b>[{self.tc['mode'].upper()}]</b> " + msg)

    def pause(self, why):
        if not self.st["paused"]:
            self.st["paused"] = True
            self.say(f"⏸️ Yeni işlem açma durduruldu: {why}\nDevam için /devam (veya TRADER_STOP dosyasını sil).")

    # ---- günlük limitler ----
    def day_guard(self, bal):
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        d = self.st.get("day")
        if not d or d["date"] != today:
            self.st["day"] = d = {"date": today, "start": bal, "trades": 0, "limit_hit": False}
            if self.st.get("paused_reason") == "daily":
                self.st["paused"] = False
                self.st.pop("paused_reason", None)
                self.say("▶️ Yeni gün: günlük limit sıfırlandı, işlem açma devam ediyor.")
        lim = self.tc.get("daily_loss_limit_pct", 3.0)
        if not d["limit_hit"] and bal < d["start"] * (1 - lim / 100):
            d["limit_hit"] = True
            self.st["paused_reason"] = "daily"
            self.pause(f"günlük zarar limiti (%{lim}) aşıldı")
        return d

    # ---- sinyal verisi ----
    def frames(self):
        out = {}
        now = time.time() * 1000
        multi = self.sc.get("type") == "multi"
        for tf in {self.sc["trend_tf"], self.sc["trigger_tf"], self.sc.get("filter_tf")} - {None}:
            n = 600 if multi and tf == self.sc["trigger_tf"] else 300   # multi: EMA200 + Ichimoku için uzun geçmiş
            K = [k for k in self.ex.klines(tf, n) if k["ct"] < now]
            c = [k["c"] for k in K]
            out[tf] = dict(K=K, st=bs.supertrend_series(K, self.cfg["supertrend"].get("atr_period", 10),
                                                         self.cfg["supertrend"].get("multiplier", 3.0)),
                           ema20=bs.ema_series(c, 20)[-1], rsi=bs.rsi_series(c)[-1], adx=bs.adx_series(K)[-1],
                           taker=bs.taker_ratio(K, len(K) - 1, 3))
        return out

    # ---- ana adım ----
    def step(self):
        self.commands()
        if STOP_FILE.exists():
            self.pause("TRADER_STOP dosyası bulundu")
        bal, avail = self.ex.balance()
        self.day_guard(bal)
        amt, entry_px = self.ex.position()
        price = self.ex.price()
        F = self.frames()
        trig, trend = F[self.sc["trigger_tf"]], F[self.sc["trend_tf"]]
        pos = self.st["pos"]

        # Borsa ile senkron kontrolü
        if pos and abs(amt) < self.f["step"] / 2:
            self.finish(pos, pos["sl"], "borsadaki stop tetiklendi" if not pos.get("tp1_hit") else "başabaş stop", price)
            pos = None
        elif not pos and abs(amt) >= self.f["step"] / 2:
            self.pause(f"borsada botun bilmediği bir pozisyon var ({amt} BTC @ {entry_px}). Bota dokunmadım; "
                       f"pozisyonu sen yönet, kapanınca /devam yaz")
            self.save()
            return
        if pos:
            pos = self.manage(pos, price, trig, trend)

        # Yeni sinyal (sadece yeni kapanan tetik mumunda)
        STt = trig["st"]
        cand = trig["K"][-1]["t"]
        if self.sc.get("type") == "multi":
            if self.st.get("sig_candle") != cand:
                self.st["sig_candle"] = cand
                sig = self.multi_signal(trig, trend, F)
                if sig and not self.st["pos"]:
                    self.try_entry(sig, trig, trend, F, bal, avail)
        elif self.st.get("sig_candle") != cand and STt[-1] and STt[-2] and STt[-1][1] != STt[-2][1]:
            self.st["sig_candle"] = cand
            if not self.st["pos"]:
                self.try_entry(STt[-1], trig, trend, F, bal, avail)
        log.info("fiyat %.1f | %s %s %s %s | %s | bakiye %.2f", price,
                 self.sc["trigger_tf"], "▲" if STt[-1][1] == 1 else "▼",
                 self.sc["trend_tf"], "▲" if trend["st"][-1][1] == 1 else "▼",
                 (f"açık {'LONG' if self.st['pos']['side'] == 1 else 'SHORT'} {self.st['pos']['qty']}"
                  if self.st["pos"] else ("DURAKLATILDI" if self.st["paused"] else "sinyal bekliyor")), bal)
        self.save()

    def multi_signal(self, trig, trend, F=None):
        """multi 15m: indikatör (+formasyon) oy toplamı eşiği keserse (seviye, yön, ATR), yoksa None."""
        a = bi.from_klines(trig["K"])
        if len(a["c"]) <= bi.WARMUP:
            return None
        vals, V = bi.indicators(a["t"], a["o"], a["h"], a["l"], a["c"], a["v"], a["tb"],
                                patterns=self.sc.get("patterns", False))
        i = len(a["c"]) - 1
        s = bi.signal_at(V.sum(1), vals["rsi"], trend["st"][-1][1], i, self.sc.get("score_thr", 9))
        ftf = self.sc.get("filter_tf")   # btc_trend ile aynı gürültü filtreleri
        if s and ftf and F and ftf in F and F[ftf]["st"][-1][1] != s:
            log.info("multi sinyal %s filtresinde elendi", ftf)
            s = 0
        if s and self.sc.get("adx_min") and not vals["adx"][i] >= self.sc["adx_min"]:
            log.info("multi sinyal ADX filtresinde elendi (%.0f)", vals["adx"][i])
            s = 0
        if s:
            log.info("multi sinyal: skor %+d, yön %s", int(V.sum(1)[i]), "LONG" if s == 1 else "SHORT")
        return (float(vals["st"][i]), s, float(vals["atr"][i])) if s else None

    def try_entry(self, st_last, trig, trend, F, bal, avail):
        s = st_last[1]
        close = trig["K"][-1]["c"]
        dist, sl, tp1, tp2 = bs.levels(s, close, st_last[0], st_last[2], self.sc)
        ftf = self.sc.get("filter_tf")
        ctx = dict(trend_dir=trend["st"][-1][1], filter_dir=F[ftf]["st"][-1][1] if ftf else None, close=close,
                   ema20=trig["ema20"], rsi=trig["rsi"], adx=trig["adx"], taker=trig["taker"],
                   risk_pct=dist / close * 100)
        reasons = [] if self.sc.get("type") == "multi" else bs.entry_reasons(s, ctx, self.sc)
        side_txt = "LONG" if s == 1 else "SHORT"
        if reasons:
            log.info("%s sinyali verilmedi: %s", side_txt, ", ".join(reasons))
            return
        if self.st["paused"]:
            self.say(f"ℹ️ {side_txt} sinyali geldi ama bot duraklatılmış, işlem açılmadı.")
            return
        d = self.st["day"]
        if d["trades"] >= self.tc.get("max_trades_per_day", 3):
            self.say(f"ℹ️ {side_txt} sinyali geldi ama günlük işlem limiti dolu.")
            return

        # Boyut: bakiye x risk% / stop mesafesi, kaldıraç sınırı ile
        risk_usdt = bal * self.tc.get("risk_per_trade_pct", 1.0) / 100
        lev = int(self.tc.get("max_leverage", 3))
        qty = min(risk_usdt / dist, bal * lev / close * 0.98, self.f["max_qty"])
        qty = floor_step(qty, self.f["step"])
        if qty < self.f["min_qty"] or qty * close < self.f["min_notional"]:
            self.say(f"ℹ️ {side_txt} sinyali geldi ama bakiye bu stop mesafesi için çok küçük (miktar {qty}).")
            return
        if qty * close / lev > avail:
            self.say(f"ℹ️ {side_txt} sinyali geldi ama yeterli serbest teminat yok.")
            return

        self.ex.set_isolated()
        self.ex.set_leverage(lev)
        o = self.ex.market("BUY" if s == 1 else "SELL", qty)
        fill = float(o.get("avgPrice") or 0) or self.ex.price()
        qty = float(o.get("executedQty") or qty)
        # Seviyeleri gerçek dolum fiyatına göre yeniden kur (aynı mesafe)
        sl = round_tick(fill - s * dist, self.f["tick"])
        tp1 = round_tick(fill + s * dist * self.sc.get("tp1_r", 1.5), self.f["tick"])
        tp2 = round_tick(fill + s * dist * self.sc.get("tp2_r", 3.0), self.f["tick"])
        pos = dict(side=s, entry=fill, qty=qty, qty0=qty, sl=sl, sl0=sl, tp1=tp1, tp2=tp2,
                   tp1_r=self.sc.get("tp1_r", 1.5), t=time.time(), trig_candle=trig["K"][-1]["t"], bal0=bal)
        try:
            pos["stop_id"] = self.ex.stop_market("SELL" if s == 1 else "BUY", qty, sl)["algoId"]
        except Exception as e:  # stop yoksa pozisyonu taşıma
            log.exception("Stop konamadi")
            self.ex.market("SELL" if s == 1 else "BUY", qty, reduce=True)
            self.pause(f"stop emri konamadı ({e}); pozisyon hemen kapatıldı")
            return
        self.st["pos"] = pos
        d["trades"] += 1
        self.say(f"🚨 <b>{side_txt} AÇILDI</b> {qty} BTC @ {fill:,.1f}\n"
                 f"Stop {sl:,.1f} (borsada) | TP1 {tp1:,.1f} | TP2 {tp2:,.1f}\n"
                 f"Risk ≈ {risk_usdt:,.2f} USDT (%{self.tc.get('risk_per_trade_pct', 1.0)}), kaldıraç ≤ {lev}x")

    def manage(self, pos, price, trig, trend):
        s = pos["side"]
        close_side = "SELL" if s == 1 else "BUY"
        if not pos.get("tp1_hit") and (price - pos["tp1"]) * s >= 0:
            half = floor_step(pos["qty"] / 2, self.f["step"])
            if half >= self.f["min_qty"]:
                self.ex.market(close_side, half, reduce=True)
                pos["qty"] = round(pos["qty"] - half, 8)
            pos["tp1_hit"] = True
            pos["sl"] = round_tick(pos["entry"], self.f["tick"])
            self.ex.cancel_algo(pos.get("stop_id"))
            try:
                pos["stop_id"] = self.ex.stop_market(close_side, pos["qty"], pos["sl"])["algoId"]
            except Exception as e:
                log.exception("Basabas stop konamadi")
                self.close_all(pos, price, f"başabaş stop konamadı ({e})")
                return None
            self.say(f"🎯 TP1 geldi ({pos['tp1']:,.1f}): {half} BTC kapatıldı, stop girişe çekildi ({pos['sl']:,.1f}).")
        if (price - pos["tp2"]) * s >= 0:
            return self.close_all(pos, price, "TP2 🎯🎯")
        new_candle = trig["K"][-1]["t"] != pos["trig_candle"]
        if new_candle and trig["st"][-1][1] == -s:
            return self.close_all(pos, price, f"{self.sc['trigger_tf']} Supertrend ters döndü")
        if trend["st"][-1][1] == -s:
            return self.close_all(pos, price, f"{self.sc['trend_tf']} trend ters döndü")
        return pos

    def close_all(self, pos, price, why):
        self.ex.cancel_algo(pos.get("stop_id"))
        amt, _ = self.ex.position()
        q = floor_step(abs(amt), self.f["step"])
        px = price
        if q > 0:
            o = self.ex.market("SELL" if pos["side"] == 1 else "BUY", q, reduce=True)
            px = float(o.get("avgPrice") or 0) or price
        self.finish(pos, px, why, price)
        return None

    def finish(self, pos, exit_px, why, price):
        self.ex.cancel_all_algo()
        r = bs.result_r(pos, exit_px, self.sc.get("cost_pct", 0.1))
        bal, _ = self.ex.balance()
        pnl = bal - pos.get("bal0", bal)
        stt = self.st["stats"]
        stt["n"] += 1
        stt["win"] += r > 0.05
        stt["sum_r"] += r
        stt["pnl"] += pnl
        self.st["pos"] = None
        self.say(f"🏁 <b>{'LONG' if pos['side'] == 1 else 'SHORT'} kapandı</b> — {why}\n"
                 f"Giriş {pos['entry']:,.1f} → Çıkış ≈ {exit_px:,.1f} | ≈ {r:+.2f}R | bakiye değişimi {pnl:+,.2f} USDT\n"
                 f"Toplam: {stt['n']} işlem, isabet %{stt['win'] / stt['n'] * 100:.0f}, {stt['sum_r']:+.1f}R, "
                 f"{stt['pnl']:+,.2f} USDT")

    # ---- Telegram komutları (ayrı bot ile) ----
    def commands(self):
        if not self.cmd:
            return
        off = self.st.get("tg_offset", 0)
        for u in self.cmd.get_updates(off):
            self.st["tg_offset"] = u["update_id"] + 1
            m = u.get("message") or {}
            if str(m.get("chat", {}).get("id")) != str(self.cmd.chat_id):
                continue  # sadece senin sohbetin
            t = (m.get("text") or "").strip().lower()
            if t.startswith("/dur"):
                self.pause("Telegram /dur komutu")
            elif t.startswith("/devam"):
                if STOP_FILE.exists():
                    self.say("TRADER_STOP dosyası duruyor, önce onu sil.")
                    continue
                self.st["paused"] = False
                self.st.pop("paused_reason", None)
                self.say("▶️ İşlem açma devam ediyor.")
            elif t.startswith("/kapat"):
                if self.st["pos"]:
                    self.close_all(self.st["pos"], self.ex.price(), "Telegram /kapat komutu")
                self.pause("Telegram /kapat komutu")
            elif t.startswith("/durum"):
                p = self.st["pos"]
                bal, _ = self.ex.balance()
                stt = self.st["stats"]
                self.say(f"Bakiye {bal:,.2f} USDT | " + (
                    f"açık {'LONG' if p['side'] == 1 else 'SHORT'} {p['qty']} @ {p['entry']:,.1f}, stop {p['sl']:,.1f}"
                    if p else "pozisyon yok") + f" | {'DURAKLATILDI' if self.st['paused'] else 'aktif'}\n"
                    f"Toplam {stt['n']} işlem, {stt['sum_r']:+.1f}R, {stt['pnl']:+,.2f} USDT")
            elif t.startswith("/"):
                self.say("Komutlar: /durum /dur /devam /kapat")


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    load_env(BASE_DIR / ".env")
    cfg = json.loads((BASE_DIR / "btc_config.json").read_text(encoding="utf-8"))
    tc = cfg["trader"]
    mode = tc.get("mode", "testnet")
    if mode == "live" and os.getenv("BINANCE_LIVE_CONFIRM") != "EVET":
        sys.exit("Gerçek hesap modu için .env içine BINANCE_LIVE_CONFIRM=EVET yazman gerekiyor (bilinçli onay).")
    key, sec = os.getenv("BINANCE_API_KEY", ""), os.getenv("BINANCE_API_SECRET", "")
    if not key or not sec:
        sys.exit(".env içinde BINANCE_API_KEY ve BINANCE_API_SECRET yok.")
    chat = os.getenv("TELEGRAM_CHAT_ID", "")
    tg = Telegram(os.getenv("TRADER_TELEGRAM_BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN", ""), chat)
    # Komutlar sadece AYRI bir bot ile okunur (coin_watch'ın komutlarını çalmamak için)
    cmd = Telegram(os.getenv("TRADER_TELEGRAM_BOT_TOKEN"), chat) if os.getenv("TRADER_TELEGRAM_BOT_TOKEN") else None

    ex = Futures(mode, key, sec)
    ex.sync_time()
    if ex.dual_side():
        sys.exit("Hesap Hedge Mode'da. Bot tek yönlü (One-way) modda çalışır; Binance'te ayarı değiştir.")
    bot = Trader(cfg, ex, tg, cmd)
    bot.say(f"Bot başladı: {SYM}, profil {bot.sc['name']}, işlem başı risk %{tc.get('risk_per_trade_pct')}, "
            f"kaldıraç ≤ {tc.get('max_leverage')}x, günlük zarar limiti %{tc.get('daily_loss_limit_pct')}")
    once = "--once" in sys.argv
    errors = 0
    while True:
        try:
            bot.step()
            errors = 0
        except Exception as e:  # ağ/borsa hataları döngüyü durdurmasın
            errors += 1
            log.exception("Adim hatasi: %s", e)
            if errors == 5:
                bot.tg.send(f"⚠️ btc_trader art arda 5 hata aldı: {str(e)[:300]}")
            if errors % 20 == 0:
                ex.sync_time()
        if once:
            break
        time.sleep(tc.get("check_interval_sec", 30))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nDurduruldu. Açık pozisyon ve borsadaki stop emri yerinde kaldı.")
