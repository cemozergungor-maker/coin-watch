#!/usr/bin/env python3
"""
btc_recorder.py — BTCUSDT için mum grafiğinde olmayan kısa vadeli veriyi 7/24 kaydeder.

Neden: Fiyat+hacim (mum) verisinde günde >=10 işlemlik kârlı kenar bulunamadı
(docs/ARASTIRMA_RAPORU_2026-12.md). Kısa vadede kenar varsa, ücretsiz geçmişi olmayan şu verilerde
olabilir; bunlar ancak canlı kaydedilerek toplanır:
  - Binance futures emir defteri (ilk 10 kademe, 100 ms)
  - Binance futures her işlem (aggTrade; alıcı/satıcı tarafı)
  - Binance tasfiye emirleri (forceOrder)
  - Binance mark fiyatı + funding (1 sn) ve açık pozisyon (OI, 15 sn'de bir REST)
  - Bybit BTCUSDT perp en iyi alış/satış (borsalar arası gecikme için)
  - Coinbase BTC-USD en iyi alış/satış (ABD spot; fiyat liderliği için)

Hepsi herkese açık uçlar; API anahtarı gerekmez, işlem açmaz.
Kendi bilgisayarında (Türkiye) çalışır; Binance ABD'den erişimi engeller.

Kayıt: data_rec/YYYY-MM-DD/HH_<kaynak>.jsonl.gz (UTC saatine göre), her satır
  {"r": yerel alış zamanı ms, "s": akış adı, "d": borsanın ham mesajı}
Disk: ~0.5 GB/gün sıkıştırılmış (hareketli günlerde daha fazla); 4 hafta ~15 GB.

Kullanım:
    python btc_recorder.py                # sürekli (Ctrl+C ile durur)
    python btc_recorder.py --seconds 60   # deneme: 60 sn kaydet, çık
Analiz: python btc_rec_analyze.py
"""
import argparse
import asyncio
import gzip
import json
import logging
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import aiohttp

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data_rec"
HEARTBEAT = DATA_DIR / "heartbeat.json"

# Binance akışları ikiye ayırdı: emir defteri /public, işlem/mark/tasfiye /market (eski /stream sadece defteri veriyor)
BINANCE_BOOK_WS = "wss://fstream.binance.com/public/stream?streams=btcusdt@depth10@100ms"
BINANCE_MKT_WS = ("wss://fstream.binance.com/market/stream?streams="
                  "btcusdt@aggTrade/btcusdt@forceOrder/btcusdt@markPrice@1s")
BINANCE_OI = "https://fapi.binance.com/fapi/v1/openInterest?symbol=BTCUSDT"
BYBIT_WS = "wss://stream.bybit.com/v5/public/linear"
COINBASE_WS = "wss://ws-feed.exchange.coinbase.com"

STALE_SEC = 60        # bu kadar sessiz kalan bağlantı yeniden kurulur
OI_EVERY = 15
STATS_EVERY = 60
log = logging.getLogger("recorder")


class Writer:
    """Kaynak başına saatlik gzip dosyası. Aynı saatte yeniden başlarsa dosyaya ekler (çok üyeli gzip)."""

    def __init__(self):
        self.files = {}    # kaynak -> (saat anahtarı, dosya)
        self.counts = {}   # akış -> mesaj sayısı (son istatistikten beri)
        self.last = {}     # kaynak -> son mesaj zamanı (monotonic)

    def write(self, source, stream, data):
        now = time.time()
        key = datetime.fromtimestamp(now, timezone.utc).strftime("%Y-%m-%d/%H")
        cur = self.files.get(source)
        if cur is None or cur[0] != key:
            if cur:
                cur[1].close()
            path = DATA_DIR / f"{key[:10]}" / f"{key[11:]}_{source}.jsonl.gz"
            path.parent.mkdir(parents=True, exist_ok=True)
            cur = (key, gzip.open(path, "at", encoding="utf-8", compresslevel=6))
            self.files[source] = cur
        cur[1].write(json.dumps({"r": int(now * 1000), "s": stream, "d": data}, separators=(",", ":")) + "\n")
        self.counts[stream] = self.counts.get(stream, 0) + 1
        self.last[source] = time.monotonic()

    def flush(self):
        for _, f in self.files.values():
            f.flush()

    def close(self):
        for _, f in self.files.values():
            f.close()
        self.files.clear()


async def ws_loop(name, url, w, session, on_open=None, handle=None, ping=None):
    """Bağlan, mesajları yaz, koparsa artan beklemeyle yeniden bağlan."""
    backoff = 1
    while True:
        try:
            async with session.ws_connect(url, heartbeat=20, max_msg_size=0) as ws:
                log.info("%s bağlandı", name)
                if on_open:
                    await on_open(ws)
                w.last[name] = time.monotonic()
                backoff = 1
                last_ping = time.monotonic()
                while True:
                    try:
                        msg = await ws.receive(timeout=5)
                    except asyncio.TimeoutError:
                        msg = None
                    if msg is not None:
                        if msg.type == aiohttp.WSMsgType.TEXT:
                            handle(json.loads(msg.data))
                        elif msg.type in (aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.CLOSING,
                                          aiohttp.WSMsgType.ERROR):
                            raise ConnectionError(f"websocket kapandı: {msg.type}")
                    if ping and time.monotonic() - last_ping > 20:
                        await ws.send_str(ping)
                        last_ping = time.monotonic()
                    if time.monotonic() - w.last.get(name, 0) > STALE_SEC:
                        raise ConnectionError(f"{STALE_SEC} sn veri gelmedi")
        except asyncio.CancelledError:
            raise
        except Exception as e:  # ağ hataları: tekrar dene
            log.warning("%s koptu: %s — %d sn sonra yeniden", name, e, backoff)
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 60)


def binance_handler(w, source):
    def h(m):
        if "stream" in m:
            w.write(source, m["stream"].split("@", 1)[1], m["data"])
    return h


def bybit_handler(w):
    def h(m):
        if "topic" in m:
            w.write("bybit", m["topic"], m)
    return h


def coinbase_handler(w):
    def h(m):
        if m.get("type") == "ticker":
            w.write("coinbase", "ticker", {k: m.get(k) for k in ("best_bid", "best_ask", "price", "time")})
    return h


async def oi_loop(w, session):
    while True:
        try:
            async with session.get(BINANCE_OI, timeout=aiohttp.ClientTimeout(total=10)) as r:
                if r.status == 200:
                    w.write("binance_oi", "oi", await r.json())
                else:
                    log.warning("OI HTTP %s", r.status)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            log.warning("OI hatası: %s", e)
        await asyncio.sleep(OI_EVERY)


async def stats_loop(w, t0):
    while True:
        await asyncio.sleep(STATS_EVERY)
        w.flush()
        now = time.monotonic()
        ages = {k: round(now - v) for k, v in w.last.items()}
        free_gb = shutil.disk_usage(DATA_DIR).free / 1e9
        log.info("son %ds mesaj: %s | son veri yaşı(sn): %s | boş disk %.1f GB",
                 STATS_EVERY, dict(sorted(w.counts.items())), ages, free_gb)
        HEARTBEAT.write_text(json.dumps({
            "zaman": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "calisma_sn": round(now - t0), "mesaj": w.counts, "veri_yasi_sn": ages,
            "bos_disk_gb": round(free_gb, 1)}, ensure_ascii=False), encoding="utf-8")
        if free_gb < 2:
            log.error("Diskte 2 GB'den az yer kaldı; kayıt durduruluyor.")
            raise SystemExit(1)
        w.counts = {}


async def main(seconds):
    DATA_DIR.mkdir(exist_ok=True)
    w = Writer()
    t0 = time.monotonic()

    async def bybit_open(ws):
        await ws.send_str(json.dumps({"op": "subscribe", "args": ["orderbook.1.BTCUSDT"]}))

    async def cb_open(ws):
        await ws.send_str(json.dumps({"type": "subscribe", "product_ids": ["BTC-USD"], "channels": ["ticker"]}))

    async with aiohttp.ClientSession() as session:
        tasks = [
            asyncio.create_task(ws_loop("binance_book", BINANCE_BOOK_WS, w, session,
                                        handle=binance_handler(w, "binance_book"))),
            asyncio.create_task(ws_loop("binance", BINANCE_MKT_WS, w, session,
                                        handle=binance_handler(w, "binance"))),
            asyncio.create_task(ws_loop("bybit", BYBIT_WS, w, session, on_open=bybit_open,
                                        handle=bybit_handler(w), ping='{"op":"ping"}')),
            asyncio.create_task(ws_loop("coinbase", COINBASE_WS, w, session, on_open=cb_open,
                                        handle=coinbase_handler(w))),
            asyncio.create_task(oi_loop(w, session)),
            asyncio.create_task(stats_loop(w, t0)),
        ]
        try:
            if seconds:
                done, _ = await asyncio.wait(tasks, timeout=seconds, return_when=asyncio.FIRST_EXCEPTION)
            else:
                done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_EXCEPTION)
            for t in done:
                t.result()  # beklenmeyen hata varsa yükselt
        finally:
            for t in tasks:
                t.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            w.close()
            log.info("kayıt kapatıldı; mesaj sayıları (son dilim): %s", w.counts)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=int, default=0, help="deneme için süre (0 = sürekli)")
    args = ap.parse_args()
    DATA_DIR.mkdir(exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.StreamHandler(sys.stdout),
                                  logging.FileHandler(DATA_DIR / "recorder.log", encoding="utf-8")])
    try:
        asyncio.run(main(args.seconds))
    except KeyboardInterrupt:
        pass
