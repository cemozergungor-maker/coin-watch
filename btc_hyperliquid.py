#!/usr/bin/env python3
"""
btc_hyperliquid.py — Hyperliquid (zincir ustu vadeli borsa) buyuk pozisyon takibi, btc_trend icinde arka planda.

- Veri: wss://api.hyperliquid.xyz/ws "trades" akisi (her islemde alici ve satici cuzdani var) +
  POST /info clearinghouseState (cuzdanin pozisyonu: buyukluk, giris, kaldirac, tasfiye fiyati, hesap degeri).
- Ayni cuzdanin ayni coin + ayni yondeki, aralarinda 2 sn'den az olan piyasa (taker) islemleri tek emir sayilir.
- Emir coin esigini (min_usd) gecerse cuzdanin pozisyonu okunur; emirden onceki pozisyon = sonraki - emir:
  0'dan aciliyorsa "acti", ayni yonde buyuyorsa "buyuttu", kuculuyorsa "azaltti/kapatti", yon degistiyse "cevirdi".
- Acilan / buyutulen / cevrilen pozisyonlar balina karnesine ("hl") yazilir (1s/4s sonra yon isabeti).
Backtest edilmedi (gecmis cuzdan verisi yok); bilgi.
"""
import asyncio
import collections
import json
import logging
import threading
import time

import aiohttp
import requests

from btc_whale import note, price_str, usd

API = "https://api.hyperliquid.xyz/info"
WS = "wss://api.hyperliquid.xyz/ws"
EXPLORER = "https://app.hyperliquid.xyz/explorer/address/{}"
log = logging.getLogger("btc_hyperliquid")


def qty(x):
    x = abs(x)
    return f"{x:,.0f}" if x >= 1000 else f"{x:.4g}"


class HL:
    def __init__(self, cfg: dict):
        c = cfg.get("hyperliquid", {})
        self.coins = c.get("coins", ["BTC", "ETH", "SOL", "HYPE"])
        self.min_usd = c.get("min_usd", {"BTC": 1000000, "ETH": 500000, "default": 250000})
        self.gap = c.get("merge_sec", 2)
        self.cd = c.get("cooldown_min", 10) * 60
        self.max_h = c.get("max_per_hour", 10)
        self.show_reduce = c.get("show_reduce", True)
        self.lock = threading.Lock()
        self.cur = {}                        # (coin, cuzdan, yon) -> [usd, imzali miktar, son fiyat, son zaman]
        self.queue = []                      # esigi gecen emirler
        self.events = collections.deque()    # (ts, coin, tur, yon, usd, cuzdan)
        self.sent = {}
        self.sent_times = collections.deque()
        self.connected = False

    def threshold(self, coin):
        return self.min_usd.get(coin, self.min_usd.get("default", 250000))

    # ------------------------------------------------------------------ veri
    def _on_trade(self, t):
        coin, side = t["coin"], t["side"]
        taker = t["users"][0] if side == "B" else t["users"][1]   # side = saldirgan (taker) taraf
        px, sz = float(t["px"]), float(t["sz"])
        now = time.time()
        k = (coin, taker, side)
        with self.lock:
            g = self.cur.get(k)
            if g and now - g[3] <= self.gap:
                g[0] += px * sz
                g[1] += sz if side == "B" else -sz
                g[2], g[3] = px, now
            else:
                if g:
                    self._finish(k, g)
                self.cur[k] = [px * sz, sz if side == "B" else -sz, px, now]

    def _finish(self, k, g):
        if g[0] >= self.threshold(k[0]):
            self.queue.append((k[0], k[1], g[0], g[1], g[2]))

    async def _run(self):
        while True:
            try:
                async with aiohttp.ClientSession() as ses:
                    async with ses.ws_connect(WS, heartbeat=30) as ws:
                        for c in self.coins:
                            await ws.send_json({"method": "subscribe", "subscription": {"type": "trades", "coin": c}})
                        self.connected = True
                        log.info("Hyperliquid akisi bagli: %s", ",".join(self.coins))
                        async for msg in ws:
                            if msg.type != aiohttp.WSMsgType.TEXT:
                                if msg.type in (aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.ERROR):
                                    break
                                continue
                            d = json.loads(msg.data)
                            if d.get("channel") == "trades":
                                for t in d.get("data") or []:
                                    try:
                                        self._on_trade(t)
                                    except (KeyError, ValueError, IndexError):
                                        pass
            except Exception as e:  # noqa: BLE001 - ag hatasi: bekle, yeniden baglan
                log.warning("Hyperliquid akisi hatasi: %s", e)
            self.connected = False
            await asyncio.sleep(5)

    def start(self):
        threading.Thread(target=lambda: asyncio.run(self._run()), daemon=True, name="hyperliquid").start()

    def position(self, user, coin):
        r = requests.post(API, json={"type": "clearinghouseState", "user": user}, timeout=15)
        r.raise_for_status()
        st = r.json()
        acct = float((st.get("marginSummary") or {}).get("accountValue") or 0)
        for p in st.get("assetPositions") or []:
            pos = p.get("position") or {}
            if pos.get("coin") == coin:
                return acct, pos
        return acct, None

    # ------------------------------------------------------------------ bildirim
    def tick(self, tg, state=None):
        now = time.time()
        with self.lock:
            for k, g in list(self.cur.items()):
                if now - g[3] > self.gap:
                    self._finish(k, g)
                    del self.cur[k]
            q, self.queue = self.queue[:5], self.queue[5:]
            while self.events and now - self.events[0][0] > 6 * 3600:
                self.events.popleft()
        while self.sent_times and now - self.sent_times[0] > 3600:
            self.sent_times.popleft()
        for coin, user, amount, signed, px in q:
            try:
                acct, pos = self.position(user, coin)
            except Exception as e:  # noqa: BLE001
                log.warning("Hyperliquid hesap okunamadi: %s", e)
                continue
            after = float(pos["szi"]) if pos else 0.0
            pre = after - signed
            if abs(pre) < abs(signed) * 0.05:
                kind = "acti"
            elif pre * after < 0:
                kind = "cevirdi"
            elif abs(after) > abs(pre):
                kind = "buyuttu"
            else:
                kind = "kapatti" if abs(after) < abs(pre) * 0.05 else "azaltti"
            d_new = 1 if after > 0 else -1 if after < 0 else 0
            d_old = 1 if pre > 0 else -1
            d = d_new if kind in ("acti", "buyuttu", "cevirdi") else d_old
            self.events.append((now, coin, kind, d, amount, user))
            if kind in ("acti", "buyuttu", "cevirdi"):
                note(state, "hl", coin + "USDT", d_new, px)
            elif not self.show_reduce:
                continue
            key = (user, coin)
            if now - self.sent.get(key, 0) < self.cd or len(self.sent_times) >= self.max_h:
                continue
            self.sent[key] = now
            self.sent_times.append(now)
            tg.send(self.message(coin, user, kind, d, amount, signed, px, acct, pos, after))

    def message(self, coin, user, kind, d, amount, signed, px, acct, pos, after):
        yon = "LONG 🟢" if d > 0 else "SHORT 🔴"
        verb = {"acti": "açıldı", "buyuttu": "büyütüldü", "cevirdi": "açıldı (ters çevrildi)",
                "azaltti": "azaltıldı", "kapatti": "kapatıldı"}[kind]
        L = [f"🐳 <b>Hyperliquid: {coin} {yon} {verb}</b> — {usd(amount)} ({qty(signed)} {coin}) @ {price_str(px)}"]
        if pos and after:
            lev = pos.get("leverage") or {}
            liq = pos.get("liquidationPx")
            liq_s = ""
            if liq:
                liq_s = f", tasfiye {price_str(float(liq))} ({(float(liq) / px - 1) * 100:+.1f}%)"
            L.append(f"Pozisyon: {'-' if after < 0 else '+'}{qty(after)} {coin} ({usd(abs(after) * px)}), giriş "
                     f"{price_str(float(pos.get('entryPx') or px))}, {lev.get('value', '?')}x "
                     f"{'izole' if lev.get('type') == 'isolated' else 'çapraz'}{liq_s}")
        else:
            L.append("Pozisyon artık yok (tamamen kapandı).")
        L.append(f"Hesap değeri {usd(acct)} · <a href=\"{EXPLORER.format(user)}\">cüzdan</a>")
        L.append("<i>Hyperliquid tek borsa; Binance'teki pozisyonlar görünmez. Balina yönü spot testinde yazı turaydı, "
                 "bu bildirimler henüz test edilmedi (karnede ölçülüyor). Bilgi, sinyal değil.</i>")
        return "\n".join(L)

    def command(self, args, tg):
        """/hl [COIN] [dk]"""
        coin, mins = None, 60
        for a in args:
            if a.isdigit():
                mins = max(5, min(360, int(a)))
            else:
                coin = a.upper().replace("USDT", "")
        now = time.time()
        with self.lock:
            ev = [e for e in self.events if now - e[0] <= mins * 60 and (not coin or e[1] == coin)]
        if not ev:
            tg.send(f"🐳 Son {mins} dk'da Hyperliquid'de eşiği geçen pozisyon hareketi yok"
                    + (f" ({coin})." if coin else ".") + ("" if self.connected else "\n⚠️ Veri akışı şu an bağlı değil."))
            return
        agg = collections.defaultdict(lambda: [0.0, 0.0, 0.0])   # açılan long, açılan short, kapanan
        for _, c, kind, d, amount, _ in ev:
            if kind in ("acti", "buyuttu", "cevirdi"):
                agg[c][0 if d > 0 else 1] += amount
            else:
                agg[c][2] += amount
        L = [f"🐳 <b>Hyperliquid büyük pozisyonlar</b> — son {mins} dk"]
        for c, (lo, sh, cl) in sorted(agg.items(), key=lambda kv: -sum(kv[1])):
            L.append(f"<b>{c}</b>: açılan long {usd(lo)} · açılan short {usd(sh)} · kapanan/azalan {usd(cl)}")
        L.append("")
        names = {"acti": "açtı", "buyuttu": "büyüttü", "cevirdi": "çevirdi", "azaltti": "azalttı", "kapatti": "kapattı"}
        for ts, c, kind, d, amount, user in list(ev)[-8:]:
            L.append(f"{time.strftime('%H:%M', time.localtime(ts))} {c} {'LONG' if d > 0 else 'SHORT'} {names[kind]} "
                     f"{usd(amount)} · {user[:6]}…{user[-4:]}")
        L.append("<i>Eşik: " + ", ".join(f"{k} {usd(v)}" for k, v in self.min_usd.items()) + ". Bilgi, sinyal değil.</i>")
        tg.send("\n".join(L))
