#!/usr/bin/env python3
"""
btc_whale.py — Binance SPOT balina emirleri (tum USDT ciftleri), btc_trend icinde arka planda calisir.

- Veri: data-stream.binance.vision aggTrade akisi (GitHub'dan erisilebiliyor; vadeli akis ABD'de engelli).
- Ayni zaman damgasi + ayni yondeki aggTrade'ler tek piyasa emri sayilir (bir emir birden cok fiyat kademesini yiyebilir).
- Balina esigi coin basina: 24 saatlik hacmin %order_pct_of_24h'i, [min_order_usd, max_order_usd] arasina sikistirilir.
- Esigin instant_x kati ve ustu emir -> anlik bildirim (coin basina bekleme + saatlik ust sinir).
- summary_min dakikada bir: balina net akisi (alim - satim) esigin summary_min_net_x katini gecen coinler.
- Hacim patlamasi: 5 dk'lik hacim normalin (24s hacim / 288) spike_x kati + fiyat >= spike_pct hareket.
- Emir defteri duvarlari (walls.symbols): fiyata %0.3-2 uzaklikta, 0.1%'lik kovada medyanin x kati ve
  min_usd ustu bekleyen emir, en az persist_sec suredir duruyorsa bildirilir (REST depth, 1 dk'da bir).
- Karne: her bildirim state["_whale_log"]'a yazilir; 1 ve 4 saat sonra fiyatin bildirilen yone gidip gitmedigi olculur.
Backtest edilmedi; yon sinyali degil, bilgi.
"""
import asyncio
import collections
import json
import logging
import statistics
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
        self.vol24 = {}
        self.spike_x = w.get("spike_x", 5)
        self.spike_pct = w.get("spike_pct", 1.5)
        self.spike_min = w.get("spike_min_usd", 100000)
        self.spike_cd = w.get("spike_cooldown_min", 30) * 60
        self.spike_max_h = w.get("spike_max_per_hour", 6)
        self.b5 = {}                         # sym -> [5 dk kova baslangici, usd, ilk fiyat, son fiyat, bildirildi]
        self.spikes = []
        self.spike_last = {}
        self.spike_times = collections.deque()
        self.walls = w.get("walls", {})
        self.wall_w = {}                     # sym -> kova genisligi (fiyat)
        self.wall_seen = {}                  # anahtar -> ilk goruldugu zaman
        self.wall_sent = {}
        self.wall_t = 0
        self.score_t = 0

    # ------------------------------------------------------------------ veri
    def refresh_thresholds(self):
        info = requests.get(f"{API}/exchangeInfo?permissions=SPOT", timeout=30).json()
        syms = {s["symbol"] for s in info["symbols"]
                if s["quoteAsset"] == "USDT" and s["status"] == "TRADING" and s["baseAsset"] not in STABLE}
        vols = {t["symbol"]: float(t["quoteVolume"]) for t in requests.get(f"{API}/ticker/24hr", timeout=30).json()
                if t["symbol"] in syms}
        with self.lock:
            self.th = {s: min(self.cap, max(self.floor, v * self.pct)) for s, v in vols.items()}
            self.vol24 = vols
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
            # 5 dk'lik hacim kovasi (hacim patlamasi)
            b0 = int(T // 300000) * 300
            b = self.b5.get(sym)
            if not b or b[0] != b0:
                b = self.b5[sym] = [b0, 0.0, px, px, False]
            b[1] += amount
            b[3] = px
            if not b[4]:
                avg = self.vol24.get(sym, 0) / 288
                ch = (px / b[2] - 1) * 100
                if avg and b[1] >= max(self.spike_min, avg * self.spike_x) and abs(ch) >= self.spike_pct:
                    b[4] = True
                    self.spikes.append((sym, b[1], avg, ch, px))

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
    def tick(self, tg, state=None):
        """Ana donguden ~5 sn'de bir cagrilir: bekleyen emirleri kapatir, anlik + periyodik bildirim."""
        now = time.time()
        with self.lock:
            for sym, g in list(self.cur.items()):
                if now - g[4] > 3:          # 3 sn yeni islem yoksa emir bitti say
                    self._finish(sym, g)
                    del self.cur[sym]
            pend, self.pending = self.pending, []
            spikes, self.spikes = self.spikes, []
            while self.events and now - self.events[0][0] > 6 * 3600:
                self.events.popleft()
        while self.inst_times and now - self.inst_times[0] > 3600:
            self.inst_times.popleft()
        for sym, side, amount, px, th in pend:
            if now - self.inst_last.get(sym, 0) < self.instant_cd or len(self.inst_times) >= self.instant_max_h:
                continue    # ozet mesajinda yine gorunur
            self.inst_last[sym] = now
            self.inst_times.append(now)
            note(state, "anlik", sym, side, px)
            tg.send(f"🐋 <b>{sym.replace('USDT', '')}</b> balina <b>{'ALIMI 🟢' if side > 0 else 'SATIŞI 🔴'}</b>: "
                    f"{usd(amount)} tek piyasa emri @ {price_str(px)}\n"
                    f"<i>Binance spot · bu coinde balina eşiği {usd(th)}. Backtestte balina emrinden sonraki yön yazı tura "
                    "(isabet %47); bilgi, sinyal değil.</i>")
        while self.spike_times and now - self.spike_times[0] > 3600:
            self.spike_times.popleft()
        for sym, vol, avg, ch, px in spikes:
            if now - self.spike_last.get(sym, 0) < self.spike_cd or len(self.spike_times) >= self.spike_max_h:
                continue
            self.spike_last[sym] = now
            self.spike_times.append(now)
            note(state, "hacim", sym, 1 if ch > 0 else -1, px)
            tg.send(f"⚡ <b>{sym.replace('USDT', '')}</b> hacim patlaması: 5 dk'da {usd(vol)} (normalin "
                    f"{vol / avg:.0f} katı), fiyat <b>{ch:+.1f}%</b> @ {price_str(px)}\n"
                    "<i>Binance spot. Backtestte hacim patlamasından 4 saat sonra fiyat ortalama ~%0.8 GERİ döndü "
                    "(az örnek: 126 olay); bilgi, sinyal değil.</i>")
        if now - self.last_summary >= self.win:
            rows = self._rows(self.win, only_strong=True)
            text = self.summary(self.win, only_strong=True)
            self.last_summary = now
            with self.lock:
                self.win_px = dict(self.last_px)
            if text:
                tg.send(text)
                for _, s, _, _, _, net in rows[: self.top]:
                    note(state, "ozet", s, 1 if net > 0 else -1, self.last_px.get(s))
        if self.walls.get("enabled", True) and now - self.wall_t >= self.walls.get("poll_sec", 60):
            self.wall_t = now
            try:
                self.check_walls(tg)
            except Exception as e:  # noqa: BLE001
                log.warning("duvar kontrolu hatasi: %s", e)
        if state is not None and now - self.score_t >= 60:
            self.score_t = now
            self.score(state)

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

    def _rows(self, seconds, only_strong=False, sym=None):
        rows = []
        for s, (b, sl, n) in self._flows(seconds).items():
            if sym and s != sym:
                continue
            th = self.th.get(s, self.floor)
            net = b - sl
            if only_strong and abs(net) < th * self.sum_x:
                continue
            rows.append((abs(net) / th, s, b, sl, n, net))
        rows.sort(reverse=True)
        return rows

    def summary(self, seconds, only_strong=False, sym=None):
        rows = self._rows(seconds, only_strong, sym)
        mins = int(seconds // 60)
        if not rows:
            return None if only_strong else (
                f"🐋 Son {mins} dk'da {'bu coinde ' if sym else ''}balina emri yok (Binance spot)."
                + ("" if self.connected else "\n⚠️ Veri akışı şu an bağlı değil."))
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
                 "dahil değil (GitHub'dan erişilemiyor). Backtestte (10 coin, 2022–25) yön tahmini yazı tura; sinyal değil.</i>")
        return "\n".join(L)

    def command(self, args, tg, state=None):
        """/balina [COIN] [dk] · /balina karne"""
        if args and args[0].lower() == "karne":
            tg.send("\n".join(karne_lines(state or {}, 7)) or "🐋 Henüz ölçülmüş balina bildirimi yok "
                    "(bildirimden 1 ve 4 saat sonra ölçülür).")
            return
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

    # ------------------------------------------------------------------ duvarlar
    def check_walls(self, tg):
        c = self.walls
        lo, hi = c.get("range_pct", [0.3, 2.0])
        mins = c.get("min_usd", {})
        now = time.time()
        present = set()
        sent_h = [t for t in self.wall_sent.values() if now - t < 3600]
        budget = c.get("max_per_hour", 4) - len({round(t) for t in sent_h})
        for sym in c.get("symbols", ["BTCUSDT", "ETHUSDT", "SOLUSDT"]):
            found = []
            d = requests.get(f"{API}/depth", params={"symbol": sym, "limit": 5000}, timeout=20).json()
            bids = [(float(p), float(q)) for p, q in d["bids"]]
            asks = [(float(p), float(q)) for p, q in d["asks"]]
            if not bids or not asks:
                continue
            mid = (bids[0][0] + asks[0][0]) / 2
            w = self.wall_w.setdefault(sym, mid * 0.001)      # 0.1%'lik sabit fiyat kovasi
            for side, L in ((1, bids), (-1, asks)):
                B = collections.defaultdict(float)
                for p, q in L:
                    if lo <= abs(p / mid - 1) * 100 < hi:
                        B[int(p // w)] += p * q
                if len(B) < 5:
                    continue
                med = statistics.median(B.values())
                need = max(mins.get(sym, mins.get("default", 300000)), med * c.get("x", 5))
                for k, v in B.items():
                    if v < need:
                        continue
                    key = f"{sym}:{side}:{k}"
                    present.add(key)
                    first = self.wall_seen.setdefault(key, now)
                    if now - first < c.get("persist_sec", 120) or now - self.wall_sent.get(key, 0) < c.get("cooldown_min", 120) * 60:
                        continue
                    found.append((v, key, side, k, v / med, first))
            if found and budget > 0:
                # Coin başına tek mesaj, en büyük 3 duvar
                budget -= 1
                found.sort(reverse=True)
                L = [f"🧱 <b>{sym.replace('USDT', '')} emir defteri duvarları</b> (fiyat {price_str(mid)})"]
                for v, key, side, k, x, first in found[:3]:
                    self.wall_sent[key] = now
                    p0, p1 = k * w, (k + 1) * w
                    L.append(f"{'🟢 alış' if side > 0 else '🔴 satış'} {usd(v)} @ {price_str(p0)}–{price_str(p1)} "
                             f"({((p0 + p1) / 2 / mid - 1) * 100:+.1f}%, ortalamanın {x:.0f} katı, "
                             f"{int((now - first) // 60)} dk'dır duruyor)")
                L.append("<i>Binance spot. Duvarlar çoğu zaman çekilir veya sahte konur; destek/direnç garantisi değil.</i>")
                tg.send("\n".join(L))
            time.sleep(0.3)
        for key in [k for k in self.wall_seen if k not in present]:
            del self.wall_seen[key]

    # ------------------------------------------------------------------ karne
    def score(self, state):
        lg = state.get("_whale_log") or []
        now = time.time()
        lg[:] = [e for e in lg if now - e["t"] <= LOG_DAYS * 86400]
        due = [e for e in lg if ("r1" not in e and now - e["t"] >= 3600) or ("r4" not in e and now - e["t"] >= 4 * 3600)]
        if not due:
            return
        px = {e["s"]: self.last_px.get(e["s"]) for e in due}
        miss = [s for s, v in px.items() if not v]
        if miss:
            try:
                r = requests.get(f"{API}/ticker/price", params={"symbols": json.dumps(miss[:100], separators=(",", ":"))},
                                 timeout=20).json()
                px.update({x["symbol"]: float(x["price"]) for x in r})
            except Exception as e:  # noqa: BLE001
                log.warning("karne fiyat hatasi: %s", e)
        for e in due:
            p = px.get(e["s"])
            if not p:
                continue
            r = round(e["d"] * (p / e["p"] - 1) * 100, 3)
            for key, h in (("r1", 1), ("r4", 4)):
                age = now - e["t"]
                if key not in e and age >= h * 3600:
                    e[key] = r if age <= h * 3600 + 1800 else None    # cok gec olculduyse sayma


# Karne son 7 gunu gosterir. Eski 3000 kayit siniri gunde ~1600 bildirimle sadece ~2 gun tutuyordu.
LOG_DAYS = 8
LOG_MAX = 25000


def note(state, kind, sym, side, px):
    """Karne icin bildirim kaydi."""
    if state is None or not px:
        return
    lg = state.setdefault("_whale_log", [])
    lg.append({"t": time.time(), "k": kind, "s": sym, "d": side, "p": px})
    del lg[:-LOG_MAX]   # sadece guvenlik siniri; asil budama score() icinde LOG_DAYS ile


def karne_lines(state, days=7):
    """Bildirimlerden 1 / 4 saat sonra fiyat bildirilen yone gitti mi? (isabet + ortalama %)"""
    lg = [e for e in state.get("_whale_log") or [] if time.time() - e["t"] <= days * 86400]
    names = {"anlik": "Anlık balina emri", "ozet": "15 dk net akış", "hacim": "Hacim patlaması",
             "hl": "Hyperliquid pozisyon açılışı"}
    L = []
    for k, nm in names.items():
        ev = [e for e in lg if e["k"] == k]
        if not ev:
            continue
        parts = []
        for key, h in (("r1", "1s"), ("r4", "4s")):
            v = [e[key] for e in ev if e.get(key) is not None]
            if v:
                parts.append(f"{h}: isabet %{sum(x > 0 for x in v) / len(v) * 100:.0f}, ort {sum(v) / len(v):+.2f}% ({len(v)})")
        L.append(f"• {nm}: {len(ev)} bildirim" + (" · " + " · ".join(parts) if parts else " · henüz ölçülmedi"))
    if not L:
        return []
    return ([f"🐋 <b>Balina bildirim karnesi — son {days} gün</b>"] + L
            + ["<i>Ort = bildirilen yönde fiyat değişimi. İsabet ~%50 = yazı tura; spot al-sat maliyeti ~%0.2.</i>"])
