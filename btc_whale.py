#!/usr/bin/env python3
"""
btc_whale.py — Binance SPOT balina emirleri (tum USDT ciftleri), btc_trend icinde arka planda calisir.

- Veri: data-stream.binance.vision aggTrade akisi (GitHub'dan erisilebiliyor; vadeli akis ABD'de engelli).
- Ayni zaman damgasi + ayni yondeki aggTrade'ler tek piyasa emri sayilir (bir emir birden cok fiyat kademesini yiyebilir).
- Balina esigi coin basina: 24 saatlik hacmin %order_pct_of_24h'i, [min_order_usd, max_order_usd] arasina sikistirilir.
- Esigin instant_x kati ve ustu emir -> anlik bildirim (coin basina bekleme + saatlik ust sinir).
- summary_min dakikada bir: balina net akisi (alim - satim) esigin summary_min_net_x katini gecen coinler.
Backtest edilmedi; yon sinyali degil, bilgi.
"""
import asyncio
import collections
import json
import logging
import threading
import time

import aiohttp
import requests

API = "https://data-api.binance.vision/api/v3"
WS = "wss://data-stream.binance.vision/stream?streams="
STABLE = {"USDC", "FDUSD", "TUSD", "USDP", "DAI", "BUSD", "EUR", "EURI", "AEUR", "USD1", "PYUSD", "XUSD",
          "USDE", "BFUSD", "UST", "USTC", "PAXG", "XAUT", "WBTC", "WBETH", "BNSOL", "RLUSD", "TRY", "BRL", "GBP"}
log = logging.getLogger("btc_whale")


def usd(x: float) -> str:
    a = abs(x)
    s = f"${a/1e6:.2f}M" if a >= 1e6 else f"${a/1e3:.0f}K"
    return ("-" if x < 0 else "") + s


def price_str(p: float) -> str:
    return f"{p:,.2f}" if p >= 100 else (f"{p:.4f}" if p >= 1 else f"{p:.6g}")


class Whale:
    def __init__(self, cfg: dict):
        w = cfg.get("whale", {})
        self.pct = w.get("order_pct_of_24h", 0.02) / 100
        self.floor = w.get("min_order_usd", 20000)
        self.cap = w.get("max_order_usd", 500000)
        self.instant_x = w.get("instant_x", 4)
        self.instant_cd = w.get("instant_cooldown_min", 10) * 60
        self.instant_max_h = w.get("instant_max_per_hour", 8)
        self.win = w.get("summary_min", 15) * 60
        self.sum_x = w.get("summary_min_net_x", 2)
        self.top = w.get("summary_top", 8)
        self.lock = threading.Lock()
        self.th = {}                         # sym -> balina esigi (USD)
        self.events = collections.deque()    # (ts, sym, +1/-1, usd, fiyat)
        self.pending = []                    # anlik bildirilecek emirler
        self.cur = {}                        # sym -> [T, m, usd, son fiyat, gelis zamani]
        self.last_px = {}
        self.win_px = {}                     # ozet penceresinin basindaki fiyatlar
        self.inst_last = {}
        self.inst_times = collections.deque()
        self.last_summary = time.time()
        self.th_time = 0
        self.connected = False

    # ------------------------------------------------------------------ veri
    def refresh_thresholds(self):
        info = requests.get(f"{API}/exchangeInfo?permissions=SPOT", timeout=30).json()
        syms = {s["symbol"] for s in info["symbols"]
                if s["quoteAsset"] == "USDT" and s["status"] == "TRADING" and s["baseAsset"] not in STABLE}
        vols = {t["symbol"]: float(t["quoteVolume"]) for t in requests.get(f"{API}/ticker/24hr", timeout=30).json()
                if t["symbol"] in syms}
        with self.lock:
            self.th = {s: min(self.cap, max(self.floor, v * self.pct)) for s, v in vols.items()}
        self.th_time = time.time()
        return sorted(self.th)

    def _finish(self, sym, g):
        T, m, amount, px, _ = g
        th = self.th.get(sym)
        if not th or amount < th:
            return
        side = -1 if m else 1    # m: alici maker -> piyasa SATIMI
        self.events.append((T / 1000, sym, side, amount, px))
        if amount >= th * self.instant_x:
            self.pending.append((sym, side, amount, px, th))

    def _on_trade(self, d):
        sym, T, m = d["s"], d["T"], d["m"]
        px = float(d["p"])
        amount = px * float(d["q"])
        with self.lock:
            self.last_px[sym] = px
            g = self.cur.get(sym)
            if g and g[0] == T and g[1] == m:
                g[2] += amount
                g[3] = px
                return
            if g:
                self._finish(sym, g)
            self.cur[sym] = [T, m, amount, px, time.time()]

    async def _reader(self, ses, streams):
        async with ses.ws_connect(WS + "/".join(streams), heartbeat=60) as ws:
            async for msg in ws:
                if msg.type == aiohttp.WSMsgType.TEXT:
                    try:
                        self._on_trade(json.loads(msg.data)["data"])
                    except (KeyError, ValueError):
                        pass
                elif msg.type in (aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.ERROR):
                    break

    async def _run(self):
        while True:
            try:
                syms = self.refresh_thresholds()
                streams = [f"{s.lower()}@aggTrade" for s in syms]
                async with aiohttp.ClientSession() as ses:
                    tasks = [asyncio.create_task(self._reader(ses, streams[i:i + 200]))
                             for i in range(0, len(streams), 200)]
                    self.connected = True
                    log.info("Balina akisi bagli: %d cift", len(syms))
                    # Bir baglanti koparsa veya esikler eskiyince (1 saat) hepsini yeniden kur
                    done, _ = await asyncio.wait(tasks, timeout=3600, return_when=asyncio.FIRST_COMPLETED)
                    for t in tasks:
                        t.cancel()
            except Exception as e:  # noqa: BLE001 - ag hatasi: bekle, yeniden baglan
                log.warning("Balina akisi hatasi: %s", e)
            self.connected = False
            await asyncio.sleep(5)

    def start(self):
        threading.Thread(target=lambda: asyncio.run(self._run()), daemon=True, name="whale").start()

    # ------------------------------------------------------------------ bildirim
    def tick(self, tg):
        """Ana donguden ~5 sn'de bir cagrilir: bekleyen emirleri kapatir, anlik + periyodik bildirim."""
        now = time.time()
        with self.lock:
            for sym, g in list(self.cur.items()):
                if now - g[4] > 3:          # 3 sn yeni islem yoksa emir bitti say
                    self._finish(sym, g)
                    del self.cur[sym]
            pend, self.pending = self.pending, []
            while self.events and now - self.events[0][0] > 6 * 3600:
                self.events.popleft()
        while self.inst_times and now - self.inst_times[0] > 3600:
            self.inst_times.popleft()
        for sym, side, amount, px, th in pend:
            if now - self.inst_last.get(sym, 0) < self.instant_cd or len(self.inst_times) >= self.instant_max_h:
                continue    # ozet mesajinda yine gorunur
            self.inst_last[sym] = now
            self.inst_times.append(now)
            tg.send(f"🐋 <b>{sym.replace('USDT', '')}</b> balina <b>{'ALIMI 🟢' if side > 0 else 'SATIŞI 🔴'}</b>: "
                    f"{usd(amount)} tek piyasa emri @ {price_str(px)}\n"
                    f"<i>Binance spot · bu coinde balina eşiği {usd(th)}. Bilgi, sinyal değil.</i>")
        if now - self.last_summary >= self.win:
            text = self.summary(self.win, only_strong=True)
            self.last_summary = now
            with self.lock:
                self.win_px = dict(self.last_px)
            if text:
                tg.send(text)

    def _flows(self, seconds):
        now = time.time()
        f = collections.defaultdict(lambda: [0.0, 0.0, 0])
        with self.lock:
            for ts, sym, side, amount, _ in self.events:
                if now - ts <= seconds:
                    r = f[sym]
                    r[0 if side > 0 else 1] += amount
                    r[2] += 1
        return f

    def summary(self, seconds, only_strong=False, sym=None):
        f = self._flows(seconds)
        rows = []
        for s, (b, sl, n) in f.items():
            if sym and s != sym:
                continue
            th = self.th.get(s, self.floor)
            net = b - sl
            if only_strong and abs(net) < th * self.sum_x:
                continue
            rows.append((abs(net) / th, s, b, sl, n, net))
        mins = int(seconds // 60)
        if not rows:
            return None if only_strong else (
                f"🐋 Son {mins} dk'da {'bu coinde ' if sym else ''}balina emri yok (Binance spot)."
                + ("" if self.connected else "\n⚠️ Veri akışı şu an bağlı değil."))
        rows.sort(reverse=True)
        tot = sum(r[5] for r in rows)
        L = [f"🐋 <b>Balina akışı</b> — son {mins} dk, Binance spot"]
        for _, s, b, sl, n, net in rows[: self.top]:
            p0, p1 = self.win_px.get(s), self.last_px.get(s)
            ch = f" · fiyat {(p1 / p0 - 1) * 100:+.1f}%" if p0 and p1 and seconds == self.win else ""
            L.append(f"{'🟢' if net > 0 else '🔴'} <b>{s.replace('USDT', '')}</b> net {'+' if net > 0 else ''}{usd(net)} "
                     f"(al {usd(b)} / sat {usd(sl)}, {n} emir){ch}")
        if len(rows) > 1:
            L.append(f"Toplam net: {'+' if tot > 0 else ''}{usd(tot)}")
        L.append("<i>Tek seferde coin eşiğini (24s hacmin %"
                 f"{self.pct * 100:g}'si, {usd(self.floor)}–{usd(self.cap)}) aşan piyasa emirleri. Vadeli piyasa "
                 "dahil değil (GitHub'dan erişilemiyor). Backtest edilmedi; tek başına yön sinyali değil.</i>")
        return "\n".join(L)

    def command(self, args, tg):
        """/balina [COIN] [dk]"""
        sym, mins = None, 60
        for a in args:
            if a.isdigit():
                mins = max(5, min(360, int(a)))
            else:
                sym = a.upper().replace("USDT", "") + "USDT"
        text = self.summary(mins * 60, sym=sym)
        if sym:
            with self.lock:
                last = [e for e in self.events if e[1] == sym][-8:]
            if last:
                text += "\n\nSon emirler:\n" + "\n".join(
                    f"{time.strftime('%H:%M:%S', time.localtime(ts))} {'AL ' if sd > 0 else 'SAT'} {usd(a)} @ {price_str(p)}"
                    for ts, _, sd, a, p in last)
            text += f"\nEşik: {usd(self.th.get(sym, self.floor))}"
        tg.send(text)
