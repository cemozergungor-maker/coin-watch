#!/usr/bin/env python3
"""
coin_watch.py — Solana memecoin izleyici + Telegram bildirimi

Ozellikler
  - Fiyat / MC / likidite / hacim / alim-satim izleme ve uyarilar
  - Kontrat guvenligi (mint, freeze, LP kilidi, RugCheck riskleri)
  - Buyuk cuzdan ve holder takibi, insider agi
  - Cuzdan bakiyesini Solana RPC'den otomatik okuma, maliyet / K-Z takibi
  - Takip eden stop (trailing stop) ve kademeli kar plani uyarilari
  - Buyuk alim/satim (whale trade) uyarilari
  - Burn / buyback dogrulama (toplam arz takibi)
  - Grafikli durum raporu
  - Otomatik coin tarayici (Solana, Base, BSC, Ethereum; GoPlus/RugCheck guvenlik kontrolu)
  - Binance Alpha'ya yeni eklenen coin bildirimi
  - Telegram komutlari (/durum, /ekle, /sil, /tara, /stop, /maliyet, /liste, /yardim)

Veri kaynaklari (ucretsiz, API anahtari gerekmez):
  GeckoTerminal, RugCheck, GoPlus, Binance Alpha listesi, Solana RPC, Telegram Bot API
"""

import json
import os
import sys
import time
import logging
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import requests

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"
STATE_PATH = BASE_DIR / "state.json"
ENV_PATH = BASE_DIR / ".env"

GT_BASE = "https://api.geckoterminal.com/api/v2"
RC_BASE = "https://api.rugcheck.xyz/v1"
DEFAULT_RPC = "https://api.mainnet-beta.solana.com"
HEADERS = {"User-Agent": "coin-watch/2.0", "Accept": "application/json"}
GT_PAUSE = 2.2  # GeckoTerminal ~30 istek/dk

log = logging.getLogger("coin_watch")


# =========================================================================== #
# Yardimcilar
# =========================================================================== #
def load_env(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def fnum(x, default=0.0) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def fmt_usd(x: float) -> str:
    neg = x < 0
    x = abs(x)
    if x >= 1_000_000:
        s = f"${x/1_000_000:.2f}M"
    elif x >= 10_000:
        s = f"${x/1_000:.1f}K"
    else:
        s = f"${x:,.0f}"
    return "-" + s if neg else s


def fmt_pct(x: float) -> str:
    return f"{x:+.1f}%"


def arrow(x: float) -> str:
    return "🟢" if x > 0 else ("🔴" if x < 0 else "⚪")


def short(addr: str) -> str:
    return f"{addr[:4]}…{addr[-4:]}" if addr and len(addr) > 10 else (addr or "?")


def now_ts() -> float:
    return time.time()


def iso_to_ts(s: str) -> float:
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except (ValueError, AttributeError):
        return 0.0


def http_get(url: str, retries: int = 3, timeout: int = 20):
    for attempt in range(retries):
        try:
            r = requests.get(url, headers=HEADERS, timeout=timeout)
            if r.status_code == 429:
                wait = 15 * (attempt + 1)
                log.warning("Rate limit (429): %s — %ss bekleniyor", url, wait)
                time.sleep(wait)
                continue
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            log.warning("HTTP hata (%s/%s) %s: %s", attempt + 1, retries, url, e)
            time.sleep(4 * (attempt + 1))
    return None


def gt_get(path: str):
    data = http_get(f"{GT_BASE}{path}")
    time.sleep(GT_PAUSE)
    return data


# =========================================================================== #
# Telegram
# =========================================================================== #
class Telegram:
    HINTS = {401: "Bot token yanlis.", 403: "Bota Telegram'dan Start demen gerekiyor.",
             400: "Chat ID yanlis olabilir ya da bota hic Start denmemis."}

    def __init__(self, token: str, chat_id: str, dry_run: bool = False):
        self.token = token
        self.chat_id = str(chat_id)
        self.dry_run = dry_run or not (token and chat_id)

    def _url(self, method: str) -> str:
        return f"https://api.telegram.org/bot{self.token}/{method}"

    def _check(self, r) -> bool:
        if r.status_code != 200:
            log.error("Telegram hatasi: %s %s %s", r.status_code, r.text[:200], self.HINTS.get(r.status_code, ""))
            return False
        return True

    def send(self, text: str) -> bool:
        if self.dry_run:
            print("\n[TELEGRAM - DRY RUN]\n" + text + "\n")
            return False
        try:
            # Telegram mesaj siniri 4096 karakter
            ok = True
            for i in range(0, len(text), 4000):
                r = requests.post(self._url("sendMessage"), json={
                    "chat_id": self.chat_id, "text": text[i:i + 4000],
                    "parse_mode": "HTML", "disable_web_page_preview": True}, timeout=20)
                ok = self._check(r) and ok
            return ok
        except requests.RequestException as e:
            log.error("Telegram hata: %s", e)
            return False

    def send_photo(self, path: str, caption: str = "") -> bool:
        if self.dry_run:
            print(f"\n[TELEGRAM - DRY RUN] FOTO: {path} | {caption}\n")
            return False
        try:
            with open(path, "rb") as f:
                r = requests.post(self._url("sendPhoto"), data={
                    "chat_id": self.chat_id, "caption": caption[:1000], "parse_mode": "HTML"},
                    files={"photo": f}, timeout=40)
            return self._check(r)
        except (requests.RequestException, OSError) as e:
            log.error("Telegram foto hata: %s", e)
            return False

    def get_updates(self, offset: int):
        if self.dry_run:
            return []
        try:
            r = requests.get(self._url("getUpdates"), params={"offset": offset, "timeout": 0}, timeout=20)
            if r.status_code != 200:
                self._check(r)
                return []
            return r.json().get("result", [])
        except requests.RequestException as e:
            log.error("Telegram getUpdates hata: %s", e)
            return []


# =========================================================================== #
# Veri cekme
# =========================================================================== #
def find_main_pool(mint: str):
    data = gt_get(f"/networks/solana/tokens/{mint}/pools?page=1")
    if not data or not data.get("data"):
        return None
    pools = sorted(data["data"], key=lambda p: fnum(p["attributes"].get("reserve_in_usd")), reverse=True)
    return pools[0]["attributes"]["address"]


def token_symbol(mint: str) -> str:
    data = gt_get(f"/networks/solana/tokens/{mint}")
    try:
        return data["data"]["attributes"]["symbol"] or mint[:6]
    except (TypeError, KeyError):
        return mint[:6]


def parse_pool_attrs(a: dict) -> dict:
    tx = a.get("transactions", {}) or {}
    pc = a.get("price_change_percentage", {}) or {}
    vol = a.get("volume_usd", {}) or {}
    out = {
        "price": fnum(a.get("base_token_price_usd")),
        "mc": fnum(a.get("market_cap_usd")) or fnum(a.get("fdv_usd")),
        "fdv": fnum(a.get("fdv_usd")),
        "liq": fnum(a.get("reserve_in_usd")),
        "created": a.get("pool_created_at", ""),
        "name": a.get("name", ""),
        "address": a.get("address", ""),
    }
    for w in ("m5", "m15", "m30", "h1", "h6", "h24"):
        out[f"pc_{w}"] = fnum(pc.get(w))
        out[f"vol_{w}"] = fnum(vol.get(w))
        t = tx.get(w, {}) or {}
        for k in ("buys", "sells", "buyers", "sellers", "unique_traders"):
            out[f"{w}_{k}"] = int(fnum(t.get(k)))
    return out


def fetch_market(pool: str):
    data = gt_get(f"/networks/solana/pools/{pool}")
    if not data or "data" not in data:
        return None
    return parse_pool_attrs(data["data"]["attributes"])


def fetch_trades(pool: str, min_usd: float):
    data = gt_get(f"/networks/solana/pools/{pool}/trades?trade_volume_in_usd_greater_than={int(min_usd)}")
    out = []
    for t in (data or {}).get("data", []) or []:
        a = t.get("attributes", {})
        out.append({
            "ts": iso_to_ts(a.get("block_timestamp", "")),
            "kind": a.get("kind", ""),
            "usd": fnum(a.get("volume_in_usd")),
            "from": a.get("tx_from_address", ""),
            "tx": a.get("tx_hash", ""),
        })
    return out


def fetch_ohlcv(pool: str):
    data = gt_get(f"/networks/solana/pools/{pool}/ohlcv/minute?aggregate=15&limit=96")
    try:
        rows = data["data"]["attributes"]["ohlcv_list"]
        return sorted(rows, key=lambda r: r[0])
    except (TypeError, KeyError):
        return []


def fetch_rugcheck(mint: str):
    d = http_get(f"{RC_BASE}/tokens/{mint}/report")
    if not d:
        return None
    known = d.get("knownAccounts") or {}
    market_keys = {m.get("pubkey") for m in d.get("markets") or []}
    holders, pool_pct, locker_pct = {}, 0.0, 0.0
    for h in d.get("topHolders") or []:
        owner = h.get("owner")
        pct = fnum(h.get("pct"))
        ktype = (known.get(owner) or {}).get("type")
        if owner in market_keys or ktype in ("AMM", "CLOB"):
            pool_pct += pct
            continue
        if ktype == "LOCKER":
            locker_pct += pct
            continue
        if not owner or owner == "1" * 32:
            continue
        holders[owner] = {"pct": pct, "amount": fnum(h.get("uiAmountString") or h.get("uiAmount"))}
    ranked = sorted(holders.items(), key=lambda kv: kv[1]["pct"], reverse=True)

    lp_locked = None
    markets = d.get("markets") or []
    if markets:
        main = max(markets, key=lambda m: fnum((m.get("lp") or {}).get("quoteUSD")))
        lp_locked = fnum((main.get("lp") or {}).get("lpLockedPct"), None)

    tok = d.get("token") or {}
    supply = fnum(tok.get("supply")) / (10 ** int(fnum(tok.get("decimals"), 6))) if tok else 0.0
    nets = d.get("insiderNetworks") or []
    return {
        "mint_authority": d.get("mintAuthority"),
        "freeze_authority": d.get("freezeAuthority"),
        "rugged": bool(d.get("rugged")),
        "risks": [r.get("name") for r in d.get("risks") or []],
        "score": d.get("score_normalised"),
        "total_holders": int(fnum(d.get("totalHolders"))),
        "insiders": int(fnum(d.get("graphInsidersDetected"))),
        "insider_networks": len(nets),
        "max_network": max((int(fnum(n.get("size"))) for n in nets), default=0),
        "lp_locked_pct": lp_locked,
        "holders": holders,
        "ranked": [o for o, _ in ranked],
        "top10_pct": sum(v["pct"] for _, v in ranked[:10]),
        "top1": [ranked[0][0], ranked[0][1]["pct"]] if ranked else ["", 0.0],
        "pool_pct": pool_pct,
        "locker_pct": locker_pct,
        "supply": supply,
    }


def fetch_wallet_balance(rpc: str, wallet: str, mint: str):
    """Cuzdandaki token miktari (Token ve Token-2022 hesaplarinin toplami). Hata -> None."""
    if not wallet:
        return None
    try:
        r = requests.post(rpc, json={
            "jsonrpc": "2.0", "id": 1, "method": "getTokenAccountsByOwner",
            "params": [wallet, {"mint": mint}, {"encoding": "jsonParsed"}]}, timeout=20)
        res = r.json().get("result")
        if res is None:
            log.warning("RPC bakiye okunamadi (kod %s)", r.status_code)
            return None
        total = 0.0
        for acc in res.get("value", []):
            info = acc["account"]["data"]["parsed"]["info"]
            total += fnum(info["tokenAmount"].get("uiAmountString") or info["tokenAmount"].get("uiAmount"))
        return total
    except (requests.RequestException, ValueError, KeyError, TypeError) as e:
        log.warning("RPC hata: %s", e)
        return None


# =========================================================================== #
# Grafik
# =========================================================================== #
def make_chart(name: str, rows: list, supply: float, avg_price: float, levels_up: list, levels_down: list):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import matplotlib.dates as mdates
    except ImportError:
        log.warning("matplotlib yok, grafik atlandi.")
        return None
    if len(rows) < 4:
        return None
    to_mc = (lambda p: p * supply) if supply else (lambda p: p)
    xs = [datetime.fromtimestamp(r[0]) for r in rows]
    closes = [to_mc(r[4]) for r in rows]
    highs = [to_mc(r[2]) for r in rows]
    lows = [to_mc(r[3]) for r in rows]
    vols = [r[5] for r in rows]

    fig, (ax, axv) = plt.subplots(2, 1, figsize=(8, 5), sharex=True,
                                  gridspec_kw={"height_ratios": [3, 1]}, facecolor="#0f1115")
    for a in (ax, axv):
        a.set_facecolor("#0f1115")
        a.tick_params(colors="#c9d1d9", labelsize=8)
        for sp in a.spines.values():
            sp.set_color("#30363d")
    ax.fill_between(xs, lows, highs, color="#3b82f6", alpha=0.15, linewidth=0)
    ax.plot(xs, closes, color="#3b82f6", linewidth=1.8)
    lo, hi = min(lows), max(highs)
    if avg_price:
        ax.axhline(to_mc(avg_price), color="#f59e0b", linestyle="--", linewidth=1)
        ax.text(xs[0], to_mc(avg_price), " maliyetin", color="#f59e0b", fontsize=8, va="bottom")
    for lv in levels_up:
        if lo * 0.8 <= lv <= hi * 1.5:
            ax.axhline(lv, color="#22c55e", linestyle=":", linewidth=0.8)
    for lv in levels_down:
        if lo * 0.6 <= lv <= hi * 1.2:
            ax.axhline(lv, color="#ef4444", linestyle=":", linewidth=0.8)
    ax.set_title(f"{name} — son 24 saat ({'MC' if supply else 'fiyat'}, 15 dk)", color="#e6edf3", fontsize=11)
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: fmt_usd(v) if supply else f"{v:.8f}"))
    colors = ["#22c55e" if r[4] >= r[1] else "#ef4444" for r in rows]
    axv.bar(xs, vols, width=0.009, color=colors)
    axv.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: fmt_usd(v)))
    axv.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    fig.tight_layout()
    path = os.path.join(tempfile.gettempdir(), f"chart_{name}.png")
    fig.savefig(path, dpi=130, facecolor=fig.get_facecolor())
    plt.close(fig)
    return path


# =========================================================================== #
# Izleyici (tek token)
# =========================================================================== #
class Watcher:
    def __init__(self, t: dict, g: dict, state: dict, tg: Telegram):
        self.t, self.g, self.tg = t, g, tg
        self.name, self.mint = t["name"], t["mint"]
        self.st = state.setdefault(self.mint, {})
        self.st.setdefault("alerts", {})
        self.th = {**g.get("default_thresholds", {}), **t.get("thresholds", {})}
        ov = state.get("_overrides", {}).get(self.mint, {})
        self.th.update(ov)
        self.my_wallet = t.get("my_wallet") or g.get("my_wallet") or ""
        self.pending = []
        self.m = None
        self.r = None

    # ---------- uyari altyapisi ----------
    def alert(self, key, level, msg, cooldown_min=None):
        cd = (cooldown_min if cooldown_min is not None else self.g.get("alert_cooldown_min", 60)) * 60
        if now_ts() - self.st["alerts"].get(key, 0) < cd:
            return
        self.pending.append((key, level, msg))

    def flush(self):
        if not self.pending:
            return
        icon = {"KRITIK": "🚨", "UYARI": "⚠️", "BILGI": "ℹ️", "HEDEF": "🎯", "POZISYON": "👤", "BALINA": "🐋"}
        lines = [f"<b>{self.name}</b> — {datetime.now().strftime('%H:%M')}"]
        for _, level, msg in self.pending:
            lines.append(f"{icon.get(level, '•')} <b>{level}</b>: {msg}")
        m = self.m
        if m:
            lines += ["", f"MC {fmt_usd(m['mc'])} | Liq {fmt_usd(m['liq'])} | 1s hacim {fmt_usd(m['vol_h1'])} | "
                          f"5dk {fmt_pct(m['pc_m5'])} | 1s {fmt_pct(m['pc_h1'])}"]
            tok = self.st.get("pos_tokens") or 0
            if tok and m["price"]:
                lines.append(f"Pozisyon ≈ {fmt_usd(tok * m['price'])}")
        lines.append(f"https://dexscreener.com/solana/{self.t.get('pool', '')}")
        if self.tg.send("\n".join(lines)) or self.tg.dry_run:
            for key, _, _ in self.pending:
                self.st["alerts"][key] = now_ts()
        self.pending = []

    # ---------- pozisyon (cuzdan) ----------
    def update_position(self, balance):
        st, m, t = self.st, self.m, self.t
        price = m["price"] if m else 0
        cfg_tokens = fnum(t.get("my_tokens"))
        cfg_cost = fnum(t.get("my_cost_usd"))

        # Config'teki maliyet degistiyse kullanicinin duzeltmesi kabul et
        if cfg_cost and st.get("cfg_cost_seen") != cfg_cost:
            st["cfg_cost_seen"] = cfg_cost
            if "pos_tokens" in st:
                st["pos_cost"] = cfg_cost

        if balance is None:  # cuzdan okunamadi -> config'e dus
            if "pos_tokens" not in st:
                st["pos_tokens"] = cfg_tokens
                st["pos_cost"] = cfg_cost or cfg_tokens * price
            return

        prev = st.get("pos_tokens")
        if prev is None:
            st["pos_tokens"] = balance
            if cfg_cost and cfg_tokens and abs(balance - cfg_tokens) / max(cfg_tokens, 1) < 0.02:
                st["pos_cost"] = cfg_cost
            else:
                st["pos_cost"] = cfg_cost if (cfg_cost and not cfg_tokens) else balance * price
                if balance and not cfg_cost:
                    st["cost_estimated"] = True
            st.setdefault("realized", 0.0)
            return

        delta = balance - prev
        if abs(delta) < max(prev, balance, 1) * 0.001:
            return
        if delta > 0:
            add = delta * price
            st["pos_cost"] = st.get("pos_cost", 0) + add
            self.alert(f"pos_buy_{int(now_ts())}", "POZISYON",
                       f"Alım algılandı: +{delta:,.0f} {self.name} (≈{fmt_usd(add)}). "
                       f"Toplam {balance:,.0f}. Maliyet yaklaşık güncellendi.", 0)
        else:
            sold = -delta
            cost_removed = st.get("pos_cost", 0) * sold / prev if prev else 0
            proceeds = sold * price
            pnl = proceeds - cost_removed
            st["realized"] = st.get("realized", 0.0) + pnl
            st["pos_cost"] = max(st.get("pos_cost", 0) - cost_removed, 0)
            self.alert(f"pos_sell_{int(now_ts())}", "POZISYON",
                       f"Satış algılandı: -{sold:,.0f} {self.name} (≈{fmt_usd(proceeds)}, "
                       f"bu satıştan K/Z ≈ {fmt_usd(pnl)}). Kalan {balance:,.0f}.", 0)
        st["pos_tokens"] = balance
        if balance <= 0:
            st["pos_cost"] = 0
            st.pop("pos_peak_mc", None)
            st["tp_done"] = []
            st.pop("trail_alert_peak", None)

    def avg_price(self):
        tok = self.st.get("pos_tokens") or 0
        return (self.st.get("pos_cost") or 0) / tok if tok else 0

    # ---------- piyasa kurallari ----------
    def check_market(self):
        m, th, st = self.m, self.th, self.st
        st.setdefault("baseline_liq", m["liq"])
        st["peak_mc"] = max(st.get("peak_mc", m["mc"]), m["mc"])

        last_mc = st.get("last_mc")
        if last_mc:
            for lvl in sorted(th.get("mc_targets_up", [])):
                if last_mc < lvl <= m["mc"]:
                    self.alert(f"up_{lvl}", "HEDEF", f"MC {fmt_usd(lvl)} seviyesini YUKARI kırdı.", 0)
            for lvl in sorted(th.get("mc_levels_down", []), reverse=True):
                if last_mc > lvl >= m["mc"]:
                    self.alert(f"down_{lvl}", "UYARI", f"MC {fmt_usd(lvl)} seviyesinin ALTINA indi.", 0)
        crit = th.get("mc_critical", 0)
        if crit and m["mc"] <= crit:
            self.alert("mc_critical", "KRITIK", f"MC kritik seviyenin ({fmt_usd(crit)}) altında.", 30)
        st["last_mc"] = m["mc"]

        if m["pc_m5"] <= -abs(th.get("drop_5m_pct", 15)):
            self.alert("drop5", "UYARI", f"5 dakikada {m['pc_m5']:.1f}% düşüş.", 15)
        if m["pc_h1"] <= -abs(th.get("drop_1h_pct", 25)):
            self.alert("drop1h", "KRITIK", f"1 saatte {m['pc_h1']:.1f}% düşüş.", 45)
        if m["pc_m5"] >= th.get("pump_5m_pct", 25):
            self.alert("pump5", "BILGI", f"5 dakikada +{m['pc_m5']:.1f}% yükseliş.", 15)
        dd = th.get("drawdown_from_peak_pct", 40)
        if st["peak_mc"] and m["mc"] < st["peak_mc"] * (1 - dd / 100):
            self.alert("drawdown", "UYARI",
                       f"İzleme zirvesinden ({fmt_usd(st['peak_mc'])}) %{dd}+ geri çekilme.", 120)

        if m["vol_h1"] < th.get("min_vol_1h_usd", 1000):
            self.alert("vol1h", "UYARI", f"Son 1 saat hacmi çok düşük ({fmt_usd(m['vol_h1'])}). İlgi azalıyor.", 180)
        if m["vol_h6"] < th.get("min_vol_6h_usd", 10000):
            self.alert("vol6h", "UYARI", f"Son 6 saat hacmi {fmt_usd(m['vol_h6'])}, eşik altında.", 360)

        base, drop = st["baseline_liq"], th.get("liq_drop_pct", 30)
        if base and m["liq"] < base * (1 - drop / 100):
            self.alert("liq", "KRITIK", f"Likidite %{drop}+ düştü ({fmt_usd(base)} → {fmt_usd(m['liq'])}).", 60)

        if m["h1_buyers"] >= 10 and m["h1_sellers"] >= th.get("sell_pressure_ratio", 2.0) * m["h1_buyers"]:
            self.alert("sellpress", "UYARI",
                       f"Son 1 saatte satıcı sayısı alıcının {m['h1_sellers']/max(m['h1_buyers'], 1):.1f} katı "
                       f"({m['h1_sellers']} satıcı / {m['h1_buyers']} alıcı).", 60)

    # ---------- pozisyon kurallari: cikis etkisi, trailing stop, kar plani ----------
    def check_position(self):
        m, th, st = self.m, self.th, self.st
        tok = st.get("pos_tokens") or 0
        if not tok or not m or not m["price"]:
            return
        val = tok * m["price"]
        cost = st.get("pos_cost") or 0

        if m["liq"]:
            impact = val / (m["liq"] / 2) * 100
            if impact >= th.get("exit_impact_warn_pct", 15):
                self.alert("impact", "UYARI",
                           f"Tek seferde tam çıkış ~%{impact:.0f} fiyat etkisi yaratır. Parçalı satmayı düşün.", 360)

        # Takip eden stop
        st["pos_peak_mc"] = max(st.get("pos_peak_mc", m["mc"]), m["mc"])
        trail = th.get("trailing_stop_pct", 0)
        peak = st["pos_peak_mc"]
        if trail and peak and m["mc"] <= peak * (1 - trail / 100) and st.get("trail_alert_peak") != peak:
            pnl_txt = f" Şu anki K/Z: {fmt_pct((val/cost - 1) * 100)}." if cost else ""
            self.alert("trailing", "KRITIK",
                       f"Takip eden stop tetiklendi: pozisyonun açıkken görülen zirveden ({fmt_usd(peak)}) "
                       f"%{trail:g} düştü (şimdi {fmt_usd(m['mc'])}).{pnl_txt}", 0)
            st["trail_alert_peak"] = peak

        # Kademeli kar plani (maliyetin katlari)
        avg = self.avg_price()
        if avg:
            mult = m["price"] / avg
            done = st.setdefault("tp_done", [])
            for step in sorted(th.get("take_profit_plan", []), key=lambda s: s.get("x", 0)):
                x, pct = step.get("x", 0), step.get("sell_pct", 0)
                if x and mult >= x and x not in done:
                    n = tok * pct / 100
                    self.alert(f"tp_{x}", "HEDEF",
                               f"{x}x'e ulaştı (maliyetin {mult:.2f} katı). Plana göre %{pct} sat: "
                               f"≈{n:,.0f} {self.name} (≈{fmt_usd(n * m['price'])}). Parçalı satmayı unutma.", 0)
                    done.append(x)

    # ---------- buyuk islemler ----------
    def check_trades(self, trades):
        st = self.st
        last = st.get("last_trade_ts")
        newest = max((t["ts"] for t in trades), default=last or now_ts())
        if last is None:  # ilk calisma: gecmisi bildirme
            st["last_trade_ts"] = newest
            return
        fresh = [t for t in trades if t["ts"] > last and t["from"] != self.my_wallet]
        st["last_trade_ts"] = max(newest, last)
        if not fresh:
            return
        buys = [t for t in fresh if t["kind"] == "buy"]
        sells = [t for t in fresh if t["kind"] == "sell"]
        top = sorted(fresh, key=lambda t: t["usd"], reverse=True)[:6]
        lines = [f"Son kontrolden beri {len(fresh)} büyük işlem: "
                 f"{len(buys)} alım ({fmt_usd(sum(t['usd'] for t in buys))}) / "
                 f"{len(sells)} satış ({fmt_usd(sum(t['usd'] for t in sells))})"]
        for t in top:
            emoji = "🟢 ALIM" if t["kind"] == "buy" else "🔴 SATIŞ"
            lines.append(f"  {emoji} {fmt_usd(t['usd'])} — {short(t['from'])} "
                         f"(<a href=\"https://solscan.io/tx/{t['tx']}\">tx</a>)")
        self.alert(f"trades_{int(now_ts())}", "BALINA", "\n".join(lines), 0)

    # ---------- on-chain kurallar ----------
    def check_onchain(self):
        r, th, st = self.r, self.th, self.st
        if r["mint_authority"]:
            self.alert("mint", "KRITIK", "MINT yetkisi aktif görünüyor! Yeni token basılabilir.", 30)
        if r["freeze_authority"]:
            self.alert("freeze", "KRITIK", "FREEZE yetkisi aktif görünüyor!", 30)
        if r["rugged"]:
            self.alert("rugged", "KRITIK", "RugCheck token'ı 'rugged' olarak işaretledi!", 30)
        if r["lp_locked_pct"] is not None and r["lp_locked_pct"] < th.get("min_lp_locked_pct", 90):
            self.alert("lp", "KRITIK", f"LP kilidi %{r['lp_locked_pct']:.0f}'e düştü.", 60)
        new_risks = set(r["risks"]) - set(st.get("risks", []))
        if new_risks:
            self.alert("risks_" + "_".join(sorted(new_risks)), "UYARI",
                       "RugCheck'te yeni risk: " + ", ".join(sorted(new_risks)), 360)
        st["risks"] = r["risks"]

        # Burn / buyback dogrulama (toplam arz)
        sup, prev_sup = r["supply"], st.get("last_supply")
        if sup and prev_sup:
            if sup < prev_sup * 0.99999:
                burned = prev_sup - sup
                st["burned_total"] = st.get("burned_total", 0) + burned
                self.alert(f"burn_{int(now_ts())}", "BILGI",
                           f"🔥 On-chain doğrulandı: {burned:,.0f} {self.name} yakıldı "
                           f"(arzın %{burned/prev_sup*100:.3f}'i). İzleme başından beri toplam: "
                           f"{st['burned_total']:,.0f}.", 0)
            elif sup > prev_sup * 1.00001:
                self.alert("supply_up", "KRITIK",
                           f"Toplam arz ARTTI ({prev_sup:,.0f} → {sup:,.0f}). Yeni token basılmış olabilir!", 30)
        if sup:
            st["last_supply"] = sup

        st.setdefault("baseline_holders", r["total_holders"])
        bh, hd = st["baseline_holders"], th.get("holder_drop_pct", 10)
        if bh and r["total_holders"] and r["total_holders"] < bh * (1 - hd / 100):
            self.alert("holders", "UYARI", f"Holder sayısı %{hd}+ azaldı ({bh} → {r['total_holders']}).", 360)
        if r["total_holders"] > bh:
            st["baseline_holders"] = r["total_holders"]

        prev_ins = st.get("insiders")
        if prev_ins is not None and r["insiders"] > prev_ins * 1.5 and r["insiders"] - prev_ins >= 20:
            self.alert("insiders", "UYARI", f"Insider ağı büyüdü ({prev_ins} → {r['insiders']} hesap).", 360)
        st["insiders"] = r["insiders"]

        prev = st.get("holders", {})
        sell_pct, min_sup = th.get("whale_sell_pct", 30), th.get("whale_min_supply_pct", 1.0)
        for owner, info in r["holders"].items():
            if owner == self.my_wallet:
                continue
            p = prev.get(owner)
            if p and p["pct"] >= min_sup and info["amount"] < p["amount"] * (1 - sell_pct / 100):
                self.alert(f"whale_{owner[:8]}", "BALINA",
                           f"Büyük cüzdan {short(owner)} payını %{p['pct']:.2f} → %{info['pct']:.2f}'e düşürdü.", 120)
        for owner, p in prev.items():
            if owner != self.my_wallet and owner not in r["holders"] and p["pct"] >= max(min_sup, 2.0):
                self.alert(f"whale_exit_{owner[:8]}", "BALINA",
                           f"Büyük cüzdan {short(owner)} (%{p['pct']:.2f}) top listeden çıktı, satmış olabilir.", 240)
        st["holders"] = r["holders"]


# =========================================================================== #
# Rapor
# =========================================================================== #
def summary_message(w: Watcher) -> str:
    t, m, r, st, th = w.t, w.m, w.r, w.st, w.th
    name = t["name"]
    L = [f"📊 <b>{name} — Durum Raporu</b>  ({datetime.now().strftime('%d.%m %H:%M')})", ""]

    if m:
        prev_mc = st.get("prev_summary_mc")
        chg = f" ({fmt_pct((m['mc']/prev_mc - 1) * 100)} son rapordan beri)" if prev_mc else ""
        L.append("<b>💰 Fiyat</b>")
        L.append(f"Fiyat: ${m['price']:.10f}".rstrip("0") + f"  |  MC: <b>{fmt_usd(m['mc'])}</b>{chg}")
        peak = st.get("peak_mc", m["mc"])
        L.append(f"İzleme zirvesi: {fmt_usd(peak)}  |  Zirveden: {fmt_pct((m['mc']/peak - 1) * 100) if peak else '-'}")
        L.append("Değişim: " + "  ".join(f"{arrow(m['pc_' + k])}{lbl} {fmt_pct(m['pc_' + k])}"
                                         for k, lbl in (("m5", "5dk"), ("h1", "1s"), ("h6", "6s"), ("h24", "24s"))))
        age_h = (now_ts() - iso_to_ts(m["created"])) / 3600 if m["created"] else 0
        if age_h:
            L.append(f"Havuz yaşı: {age_h/24:.1f} gün" if age_h >= 48 else f"Havuz yaşı: {age_h:.0f} saat")
        L.append("")

        L.append("<b>💧 Likidite & Hacim</b>")
        L.append(f"Likidite: {fmt_usd(m['liq'])}  (MC'nin %{(m['liq']/m['mc']*100) if m['mc'] else 0:.0f}'i)")
        L.append("Hacim: " + "  |  ".join(f"{lbl} {fmt_usd(m['vol_' + k])}"
                                          for k, lbl in (("m5", "5dk"), ("h1", "1s"), ("h6", "6s"), ("h24", "24s"))))
        if m["mc"]:
            L.append(f"24s hacim/MC: {m['vol_h24']/m['mc']:.1f}x")
        L.append("")

        L.append("<b>⚖️ Alım / Satım</b>")
        for k, lbl in (("m5", "5dk"), ("h1", "1s"), ("h6", "6s"), ("h24", "24s")):
            b, s_ = m[f"{k}_buyers"], m[f"{k}_sellers"]
            ratio = b / s_ if s_ else (float(b) if b else 1.0)
            tag = "alıcı ağır" if ratio > 1.2 else ("satıcı ağır" if ratio < 0.8 else "dengeli")
            L.append(f"{lbl}: {b} alıcı / {s_} satıcı ({m[f'{k}_buys']}/{m[f'{k}_sells']} işlem) → {tag}")
        L.append("")

    if r:
        prev_h = st.get("prev_summary_holders")
        hchg = f" ({r['total_holders'] - prev_h:+d})" if prev_h else ""
        L.append("<b>👥 Holder'lar</b>")
        L.append(f"Holder sayısı: {r['total_holders']}{hchg}")
        L.append(f"Top 10 (havuz hariç): %{r['top10_pct']:.1f}  |  Havuz: %{r['pool_pct']:.1f}"
                 + (f"  |  Kilitli kasa: %{r['locker_pct']:.1f}" if r["locker_pct"] else ""))
        top_o, top_p = r["top1"]
        if top_o:
            L.append(f"En büyük cüzdan: {short(top_o)} %{top_p:.2f}")
        if w.my_wallet and w.my_wallet in r["holders"]:
            L.append(f"Senin sıran: #{r['ranked'].index(w.my_wallet) + 1}  (%{r['holders'][w.my_wallet]['pct']:.2f})")
        L.append(f"Insider ağı: {r['insiders']} hesap ({r['insider_networks']} ağ)")
        if st.get("burned_total"):
            L.append(f"🔥 İzleme başından beri yakılan: {st['burned_total']:,.0f}")
        L.append("")
        L.append("<b>🛡️ Kontrat</b>")
        L.append(f"Mint: {'⚠️ VAR' if r['mint_authority'] else '✅ yok'}  |  Freeze: {'⚠️ VAR' if r['freeze_authority'] else '✅ yok'}"
                 f"  |  LP kilit: %{(r['lp_locked_pct'] or 0):.0f}")
        L.append(f"RugCheck skoru: {r['score']}  |  Riskler: {', '.join(r['risks']) if r['risks'] else 'yok'}"
                 + ("  |  ⚠️ RUGGED" if r["rugged"] else ""))
        L.append("")

    tok = st.get("pos_tokens") or 0
    if m and tok and m["price"]:
        val, cost = tok * m["price"], st.get("pos_cost") or 0
        impact = val / (m["liq"] / 2) * 100 if m["liq"] else 0
        net = val * (1 - min(impact, 90) / 100)
        L.append("<b>👤 Pozisyonun</b>")
        line = f"{tok:,.0f} {name} ≈ <b>{fmt_usd(val)}</b>"
        if r and r.get("supply"):
            line += f"  (arzın %{tok / r['supply'] * 100:.2f}'i)"
        L.append(line)
        if cost:
            est = " (tahmini)" if st.get("cost_estimated") else ""
            L.append(f"Maliyet{est}: {fmt_usd(cost)}  |  Ortalama: ${cost/tok:.10f}".rstrip("0"))
            L.append(f"Gerçekleşmemiş K/Z: <b>{fmt_usd(val - cost)} ({fmt_pct((val/cost - 1) * 100)})</b>")
        if st.get("realized"):
            L.append(f"Gerçekleşen K/Z: {fmt_usd(st['realized'])}")
        L.append(f"Tek seferde çıkış etkisi: ~%{impact:.1f}  →  ele geçen ≈ {fmt_usd(net)}"
                 + (f" ({fmt_pct((net/cost - 1) * 100)})" if cost else ""))
        trail = th.get("trailing_stop_pct", 0)
        if trail and st.get("pos_peak_mc"):
            stop_mc = st["pos_peak_mc"] * (1 - trail / 100)
            gap = (m["mc"] / stop_mc - 1) * 100
            where = f"{gap:.1f}% üstünde" if gap >= 0 else f"{-gap:.1f}% ALTINDA ⚠️"
            L.append(f"Takip eden stop: %{trail:g} → tetik seviyesi {fmt_usd(stop_mc)} MC "
                     f"(zirve {fmt_usd(st['pos_peak_mc'])}, şu an {where})")
        avg = cost / tok if cost else 0
        if avg:
            plan = [s for s in sorted(th.get("take_profit_plan", []), key=lambda s: s["x"])
                    if s["x"] not in st.get("tp_done", [])]
            if plan:
                nxt = plan[0]
                L.append(f"Kâr planı sıradaki: {nxt['x']}x → {fmt_usd(m['mc'] * nxt['x'] * avg / m['price'])} MC'de "
                         f"%{nxt['sell_pct']} sat (şu an {m['price']/avg:.2f}x)")
        ups = sorted(x for x in th.get("mc_targets_up", []) if x > m["mc"])
        downs = sorted((x for x in th.get("mc_levels_down", []) if x < m["mc"]), reverse=True)
        if ups:
            L.append(f"Sonraki hedef: {fmt_usd(ups[0])} MC ({fmt_pct((ups[0]/m['mc'] - 1) * 100)}) → pozisyon ≈ {fmt_usd(val * ups[0] / m['mc'])}")
        if downs:
            L.append(f"Sonraki alt seviye: {fmt_usd(downs[0])} MC ({fmt_pct((downs[0]/m['mc'] - 1) * 100)}) → pozisyon ≈ {fmt_usd(val * downs[0] / m['mc'])}")
        L.append("")

    if m:
        st["prev_summary_mc"] = m["mc"]
    if r:
        st["prev_summary_holders"] = r["total_holders"]
    pool = t.get("pool", "")
    L.append(f"<a href=\"https://dexscreener.com/solana/{pool}\">DexScreener</a> · "
             f"<a href=\"https://www.geckoterminal.com/solana/pools/{pool}\">GeckoTerminal</a> · "
             f"<a href=\"https://rugcheck.xyz/tokens/{t['mint']}\">RugCheck</a>")
    return "\n".join(L)


def send_report(w: Watcher, with_chart: bool) -> bool:
    ok = w.tg.send(summary_message(w))
    if with_chart and w.t.get("pool"):
        rows = fetch_ohlcv(w.t["pool"])
        supply = (w.r or {}).get("supply", 0)
        path = make_chart(w.name, rows, supply, w.avg_price(),
                          w.th.get("mc_targets_up", []), w.th.get("mc_levels_down", []))
        if path:
            w.tg.send_photo(path, f"{w.name} — son 24 saat")
    return ok


# =========================================================================== #
# Coin tarayici
# =========================================================================== #
GOPLUS_BASE = "https://api.gopluslabs.io/api/v1"
ALPHA_URL = "https://www.binance.com/bapi/defi/v1/public/wallet-direct/buw/wallet/cex/alpha/all/token/list"
# GeckoTerminal ag adi -> (GoPlus / Binance Alpha zincir id, DexScreener adi, etiket)
CHAINS = {"solana": ("CT_501", "solana", "SOL"), "base": ("8453", "base", "BASE"),
          "bsc": ("56", "bsc", "BSC"), "eth": ("1", "ethereum", "ETH")}
DEAD = {"", "0x0000000000000000000000000000000000000000", "0x000000000000000000000000000000000000dead"}


def fetch_goplus(chain_id: str, addr: str):
    """EVM kontrat guvenligi (honeypot, vergi, sahip yetkileri, LP kilidi, holder dagilimi). Hata -> None."""
    d = http_get(f"{GOPLUS_BASE}/token_security/{chain_id}?contract_addresses={addr}", retries=2)
    time.sleep(1.0)
    try:
        r = d["result"][addr.lower()]
    except (TypeError, KeyError):
        return None
    if not r:
        return None

    def flag(k):
        return str(r.get(k, "0")) == "1"

    renounced = (r.get("owner_address") or "").lower() in DEAD
    bad = []
    if flag("is_honeypot") or flag("cannot_buy") or flag("cannot_sell_all"):
        bad.append("honeypot")
    if r.get("is_open_source") != "1":
        bad.append("kod açık değil")
    if fnum(r.get("buy_tax")) > 0.05 or fnum(r.get("sell_tax")) > 0.05:
        bad.append("vergi > %5")
    for k, n in (("hidden_owner", "gizli sahip"), ("can_take_back_ownership", "sahiplik geri alınabilir"),
                 ("owner_change_balance", "sahip bakiye değiştirebilir"), ("selfdestruct", "selfdestruct"),
                 ("slippage_modifiable", "vergi değiştirilebilir"), ("transfer_pausable", "transfer durdurulabilir"),
                 ("honeypot_with_same_creator", "yaratıcının honeypot geçmişi")):
        if flag(k):
            bad.append(n)
    if not renounced and flag("is_mintable"):
        bad.append("sahip coin basabilir")
    if not renounced and flag("is_proxy"):
        bad.append("değiştirilebilir kontrat")

    top10 = sum(fnum(h.get("percent")) for h in (r.get("holders") or [])[:10]
                if not h.get("is_contract") and not h.get("is_locked")
                and (h.get("address") or "").lower() not in DEAD) * 100
    lp = r.get("lp_holders") or []
    lp_locked = (sum(fnum(h.get("percent")) for h in lp
                     if h.get("is_locked") or (h.get("address") or "").lower() in DEAD) * 100) if lp else None
    return {"bad": bad, "top10_pct": top10, "holders": int(fnum(r.get("holder_count"))),
            "lp_locked_pct": lp_locked, "creator_pct": fnum(r.get("creator_percent")) * 100,
            "tax": (fnum(r.get("buy_tax")) * 100, fnum(r.get("sell_tax")) * 100)}


def solana_security(mint: str):
    """RugCheck raporunu fetch_goplus ile ayni bicime cevirir."""
    r = fetch_rugcheck(mint)
    time.sleep(1.5)
    if not r:
        return None
    bad = []
    if r["mint_authority"]:
        bad.append("mint yetkisi açık")
    if r["freeze_authority"]:
        bad.append("freeze yetkisi açık")
    if r["rugged"]:
        bad.append("rug")
    if r["lp_locked_pct"] is None:
        bad.append("LP kilidi bilinmiyor")
    if r["total_holders"] and r["max_network"] / r["total_holders"] > 0.5:
        bad.append("insider ağı")
    return {"bad": bad, "top10_pct": r["top10_pct"], "holders": r["total_holders"],
            "lp_locked_pct": r["lp_locked_pct"], "creator_pct": 0.0, "tax": None, "insiders": r["insiders"]}


def fetch_alpha():
    """Binance Alpha listesi: {(zincir id, kontrat): bilgi}. Erisilemezse None."""
    d = http_get(ALPHA_URL, retries=1)
    out = {}
    for x in (d or {}).get("data") or []:
        if x.get("offline") or x.get("fullyDelisted"):
            continue
        cid, addr = str(x.get("chainId")), x.get("contractAddress") or ""
        out[(cid, addr if cid.startswith("CT_") else addr.lower())] = x
    return out or None


def alpha_key(net: str, addr: str):
    cid = CHAINS[net][0]
    return (cid, addr if cid.startswith("CT_") else addr.lower())


def check_alpha_listings(cfg: dict, state: dict, tg: Telegram):
    """Binance Alpha'ya yeni eklenen coinleri bildirir (ilk calismada sadece listeyi kaydeder)."""
    sc = cfg.get("scanner", {})
    if not sc.get("alpha", True) or now_ts() - state.get("_alpha_last", 0) < sc.get("alpha_interval_min", 15) * 60:
        return
    state["_alpha_last"] = now_ts()
    alpha = fetch_alpha()
    if not alpha:
        log.warning("Binance Alpha listesi alinamadi.")
        return
    first = "_alpha_seen" not in state
    seen = set(state.get("_alpha_seen", []))
    new = [x for x in alpha.values() if x.get("alphaId") not in seen]
    state["_alpha_seen"] = sorted(seen | {x.get("alphaId") for x in alpha.values()})
    if first or not new:
        return
    by_cid = {v[0]: (k, v) for k, v in CHAINS.items()}
    L = [f"🅰️ <b>Binance Alpha'ya yeni eklendi</b> — {len(new)} coin",
         "<i>Binance'in incelediği erken aşama DEX coinleri. Listelenmek kazandırır demek değil. Tavsiye değildir.</i>", ""]
    for x in new[:10]:
        cid, addr = str(x.get("chainId")), x.get("contractAddress") or ""
        lt = x.get("listingTime")
        when = datetime.fromtimestamp(lt / 1000).strftime("%d.%m %H:%M") if lt else "?"
        L.append(f"<b>{x.get('symbol')}</b> ({x.get('name')}) [{x.get('chainName')}] — listeleme {when}")
        L.append(f"  MC {fmt_usd(fnum(x.get('marketCap')))} | Liq {fmt_usd(fnum(x.get('liquidity')))} | "
                 f"holder {int(fnum(x.get('holders')))} | 24s {fmt_pct(fnum(x.get('percentChange24h')))}")
        if cid in by_cid:
            net, (_, dex, _) = by_cid[cid]
            s = solana_security(addr) if net == "solana" else fetch_goplus(cid, addr)
            if s:
                L.append("  Güvenlik: " + ("✅ bariz sorun yok" if not s["bad"] else "⚠️ " + ", ".join(s["bad"])))
            L.append(f"  <a href=\"https://dexscreener.com/{dex}/{addr}\">DexScreener</a>")
        L.append(f"  <code>{addr}</code>")
        L.append("")
    tg.send("\n".join(L))


def run_scanner(cfg: dict, state: dict, tg: Telegram, watched: set, manual: bool = False):
    """Solana + Base + BSC + Ethereum'da yeni (1-14 gunluk) ve guvenlik kontrolunden gecen coinleri bulur."""
    sc = cfg.get("scanner", {})
    seen = state.setdefault("_scan_seen", {})
    for k in [k for k, v in seen.items() if now_ts() - v > 24 * 3600]:
        del seen[k]

    nets = [n for n in sc.get("networks", ["solana", "base", "bsc", "eth"]) if n in CHAINS]
    pools = {}
    for net in nets:
        for dur in ("1h", "6h"):
            data = gt_get(f"/networks/{net}/trending_pools?duration={dur}&page=1") or {}
            for p in data.get("data", []) or []:
                try:
                    addr = p["relationships"]["base_token"]["data"]["id"].split("_", 1)[1]
                except (KeyError, TypeError, IndexError):
                    continue
                pools.setdefault((net, addr), parse_pool_attrs(p["attributes"]))

    by_net = {n: [] for n in nets}
    for (net, addr), m in pools.items():
        if addr in watched or addr in seen:
            continue
        mc = m["mc"]
        age_h = (now_ts() - iso_to_ts(m["created"])) / 3600 if m["created"] else 0
        if not (sc.get("min_mc", 100000) <= mc <= sc.get("max_mc", 20000000)):
            continue
        if m["liq"] < sc.get("min_liq", 50000) or (mc and m["liq"] / mc < sc.get("min_liq_ratio", 0.05)):
            continue
        if not (sc.get("min_age_hours", 24) <= age_h <= sc.get("max_age_days", 14) * 24):
            continue
        if m["h1_unique_traders"] < sc.get("min_traders_h1", 30):
            continue
        # Bot / wash-trading desenleri
        if m["h1_buyers"] and m["h1_buys"] / m["h1_buyers"] > 12:
            continue
        if m["h1_buyers"] > 100 and m["h1_sellers"] < 0.1 * m["h1_buyers"]:
            continue
        if mc and m["vol_h1"] / mc > 5:
            continue
        if m["pc_h1"] < -50 or m["pc_h6"] < -80:
            continue
        by_net[net].append((net, addr, m, age_h))

    # Zincirler arasi sirayla (bir zincir tum kontrol hakkini yemesin), her zincirde hacme gore
    for v in by_net.values():
        v.sort(key=lambda x: x[2]["vol_h1"], reverse=True)
    pre = [x for grp in zip(*[v + [None] * (max(map(len, by_net.values()), default=0) - len(v))
                             for v in by_net.values()]) for x in grp if x]

    alpha = fetch_alpha() if sc.get("alpha", True) else None
    picks, checked, unsafe = [], 0, 0
    for net, addr, m, age_h in pre[: sc.get("max_security_checks", 12)]:
        cid = CHAINS[net][0]
        s = solana_security(addr) if net == "solana" else fetch_goplus(cid, addr)
        checked += 1
        if not s:
            continue
        if s["lp_locked_pct"] is not None and s["lp_locked_pct"] < sc.get("min_lp_locked", 90):
            s["bad"].append(f"LP kilidi %{s['lp_locked_pct']:.0f}")
        if s["creator_pct"] > sc.get("max_creator_pct", 5):
            s["bad"].append(f"yaratıcıda %{s['creator_pct']:.0f}")
        if s["top10_pct"] > sc.get("max_top10_pct", 30) or s["holders"] < sc.get("min_holders", 300):
            s["bad"].append("dağılım")
        if s["bad"]:
            unsafe += 1
            continue
        picks.append((net, addr, m, s, age_h, bool(alpha and alpha_key(net, addr) in alpha)))
        if len(picks) >= sc.get("max_results", 5):
            break

    state["_scan_last"] = now_ts()
    if not picks:
        if manual:
            tg.send(f"🔎 Tarama bitti ({', '.join(CHAINS[n][2] for n in nets)}): {len(pools)} havuz, "
                    f"{len(pre)} ön filtreyi geçti, {checked} güvenlik kontrolü, {unsafe} riskli. "
                    "Şu an filtrelerin hepsini geçen coin yok."
                    + ("" if alpha or not sc.get("alpha", True) else "\n(Binance Alpha listesi alınamadı.)"))
        return
    L = [f"🔎 <b>Coin tarayıcı</b> — {len(picks)} aday ({datetime.now().strftime('%H:%M')})",
         f"<i>Zincirler: {', '.join(CHAINS[n][2] for n in nets)}. Filtre: havuz yaşı {sc.get('min_age_hours', 24)} sa–"
         f"{sc.get('max_age_days', 14)} gün, MC {fmt_usd(sc.get('min_mc', 100000))}–{fmt_usd(sc.get('max_mc', 20000000))}, "
         f"Liq ≥ {fmt_usd(sc.get('min_liq', 50000))}, honeypot/vergi/sahip yetkisi yok, LP kilitli, "
         f"top10 ≤ %{sc.get('max_top10_pct', 30)}, bot hacmi yok. Güvenlik kontrolü dolandırıcılığı azaltır, "
         "kazanç garantisi vermez. Tavsiye değildir.</i>", ""]
    for net, addr, m, s, age_h, in_alpha in picks:
        _, dex, tag = CHAINS[net]
        sym = (m["name"] or "?").split(" / ")[0]
        age = f"{age_h/24:.1f} gün" if age_h >= 48 else f"{age_h:.0f} saat"
        L.append(f"<b>{sym}</b> [{tag}]{' 🅰️ Binance Alpha' if in_alpha else ''} — MC {fmt_usd(m['mc'])} | "
                 f"Liq {fmt_usd(m['liq'])} | yaş {age}")
        L.append(f"  1s: {fmt_pct(m['pc_h1'])}, hacim {fmt_usd(m['vol_h1'])}, {m['h1_buyers']} alıcı/{m['h1_sellers']} satıcı")
        lp = f"LP %{s['lp_locked_pct']:.0f}" if s["lp_locked_pct"] is not None else "LP kilidi doğrulanamadı (v3/v4 havuzu)"
        extra = (f" | vergi %{s['tax'][0]:.0f}/%{s['tax'][1]:.0f}" if s["tax"] else f" | insider {s.get('insiders', 0)}")
        L.append(f"  Holder {s['holders']} | top10 %{s['top10_pct']:.1f} | {lp}{extra}")
        L.append(f"  <code>{addr}</code>")
        links = f"  <a href=\"https://dexscreener.com/{dex}/{m['address']}\">DexScreener</a> · "
        if net == "solana":
            links += f"<a href=\"https://rugcheck.xyz/tokens/{addr}\">RugCheck</a> · izlemek için: /ekle {addr}"
        else:
            links += f"<a href=\"https://gopluslabs.io/token-security/{CHAINS[net][0]}/{addr}\">GoPlus</a>"
        L.append(links)
        L.append("")
        seen[addr] = now_ts()
    tg.send("\n".join(L))


# =========================================================================== #
# Telegram komutlari
# =========================================================================== #
HELP = """🤖 <b>Komutlar</b>
/durum — tüm coinler için rapor + grafik
/durum XORA — tek coin raporu
/liste — izlenen coinler
/ekle &lt;kontrat&gt; [isim] — coin ekle
/sil &lt;isim veya kontrat&gt; — coini çıkar
/tara — coin tarayıcıyı şimdi çalıştır
/stop &lt;yüzde&gt; [isim] — takip eden stop yüzdesini ayarla (0 = kapalı)
/maliyet &lt;usd&gt; [isim] — maliyetini düzelt
/yardim — bu liste
/btc · /coin SOL · /karne — BTC + top 10 durum ve sinyal karnesi (btc_trend)
/alarm BTC 47000 — fiyat alarmı · /alarm — liste · /alarm sil 2 (btc_trend)
/balina · /balina SOL · /balina 240 · /balina karne — Binance spot balina emirleri (btc_trend)
/piyasa — korku endeksi, dominans, stablecoin, Coinbase primi, ABD veri takvimi (btc_trend)
/hl · /hl BTC · /hl 240 — Hyperliquid büyük long/short pozisyonları (btc_trend)
<i>Not: Bot komutları bir sonraki kontrolde (en geç ~30 dk) okur.</i>"""


def find_token(tokens: list, key: str):
    key = (key or "").strip().lower()
    for t in tokens:
        if t["name"].lower() == key or t["mint"].lower() == key:
            return t
    return None


def process_commands(tg: Telegram, state: dict, tokens: list, cfg: dict) -> dict:
    """Komutlari isler; bu calismada yapilacak ekstra isleri dondurur."""
    todo = {"report": set(), "report_all": False, "scan": False}
    offset = state.get("_tg_offset", 0)
    updates = tg.get_updates(offset)
    for u in updates:
        state["_tg_offset"] = u["update_id"] + 1
        msg = u.get("message") or u.get("edited_message") or {}
        if str((msg.get("chat") or {}).get("id")) != tg.chat_id:
            continue  # sadece sahibin komutlari
        text = (msg.get("text") or "").strip()
        if not text.startswith("/"):
            continue
        parts = text.split()
        cmd, args = parts[0].split("@")[0].lower(), parts[1:]
        log.info("Komut alindi: %s", cmd)  # argumanlar public loglarda gorunmesin

        if cmd in ("/yardim", "/help", "/start"):
            tg.send(HELP)
        elif cmd == "/durum":
            if args:
                t = find_token(tokens, args[0])
                if t:
                    todo["report"].add(t["mint"])
                else:
                    tg.send(f"'{args[0]}' izlenenler arasında yok. /liste ile bak.")
            else:
                todo["report_all"] = True
        elif cmd == "/liste":
            lines = ["📋 <b>İzlenen coinler</b>"]
            for t in tokens:
                lines.append(f"• {t['name']} — <code>{t['mint']}</code>")
            tg.send("\n".join(lines))
        elif cmd == "/ekle":
            if not args or len(args[0]) < 32:
                tg.send("Kullanım: /ekle &lt;kontrat adresi&gt; [isim]")
                continue
            mint = args[0]
            if find_token(tokens, mint):
                tg.send("Bu coin zaten izleniyor.")
                continue
            name = args[1] if len(args) > 1 else token_symbol(mint)
            pool = find_main_pool(mint) or ""
            if not pool:
                tg.send(f"{mint} için havuz bulunamadı.")
                continue
            new = {"name": name, "mint": mint, "pool": pool, "thresholds": {}}
            state.setdefault("_dyn_tokens", []).append(new)
            state.setdefault("_removed", [])
            if mint in state["_removed"]:
                state["_removed"].remove(mint)
            tokens.append(new)
            todo["report"].add(mint)
            tg.send(f"✅ {name} izlemeye eklendi. İlk rapor hemen geliyor.")
        elif cmd == "/sil":
            t = find_token(tokens, args[0]) if args else None
            if not t:
                tg.send("Kullanım: /sil &lt;isim veya kontrat&gt;")
                continue
            state.setdefault("_removed", []).append(t["mint"])
            state["_dyn_tokens"] = [d for d in state.get("_dyn_tokens", []) if d["mint"] != t["mint"]]
            tokens.remove(t)
            tg.send(f"🗑️ {t['name']} izlemeden çıkarıldı.")
        elif cmd == "/tara":
            todo["scan"] = True
            tg.send("🔎 Tarama başlatıldı, sonuçlar birazdan gelecek.")
        elif cmd in ("/stop", "/maliyet"):
            if not args:
                tg.send(f"Kullanım: {cmd} &lt;sayı&gt; [isim]")
                continue
            val = fnum(args[0].replace("%", "").replace("$", "").replace(",", "."), None)
            t = find_token(tokens, args[1]) if len(args) > 1 else (tokens[0] if tokens else None)
            if val is None or not t:
                tg.send(f"Kullanım: {cmd} &lt;sayı&gt; [isim]")
                continue
            if cmd == "/stop":
                state.setdefault("_overrides", {}).setdefault(t["mint"], {})["trailing_stop_pct"] = val
                tg.send(f"✅ {t['name']} takip eden stop: %{val:g}" + (" (kapalı)" if val == 0 else ""))
            else:
                st = state.setdefault(t["mint"], {})
                st["pos_cost"] = val
                st.pop("cost_estimated", None)
                tg.send(f"✅ {t['name']} maliyeti {fmt_usd(val)} olarak ayarlandı.")
        elif cmd in ("/btc", "/coin", "/karne", "/alarm", "/balina", "/piyasa", "/hl"):
            continue  # bunları btc_trend.py cevaplar (aynı bot)
        else:
            tg.send("Bilinmeyen komut. /yardim yaz.")
    return todo


# =========================================================================== #
# Ana akis
# =========================================================================== #
def load_state() -> dict:
    if STATE_PATH.exists():
        try:
            return json.loads(STATE_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            log.warning("state.json bozuk, sifirdan basliyor.")
    return {}


def save_state(state: dict) -> None:
    tmp = STATE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=1, ensure_ascii=False), encoding="utf-8")
    tmp.replace(STATE_PATH)


def build_token_list(cfg: dict, state: dict) -> list:
    removed = set(state.get("_removed", []))
    tokens = [dict(t) for t in cfg["tokens"] if t["mint"] not in removed]
    have = {t["mint"] for t in tokens}
    for d in state.get("_dyn_tokens", []):
        if d["mint"] not in have and d["mint"] not in removed:
            tokens.append(dict(d))
    return tokens


def run_once(cfg: dict, state: dict, tg: Telegram, manual: bool):
    rpc = os.getenv("SOLANA_RPC_URL") or cfg.get("rpc_url") or DEFAULT_RPC
    tokens = build_token_list(cfg, state)

    for t in tokens:
        if not t.get("pool"):
            t["pool"] = find_main_pool(t["mint"]) or ""

    todo = process_commands(tg, state, tokens, cfg)
    if manual:
        todo["report_all"] = True

    if not state.get("_started"):
        if tg.send("✅ coin_watch çalışıyor: " + ", ".join(t["name"] for t in tokens) + "\nKomutlar için /yardim"):
            state["_started"] = now_ts()

    onchain_every = cfg.get("onchain_interval_sec", 900)
    summary_every = cfg.get("summary_interval_hours", 0.45) * 3600
    chart_every = cfg.get("chart_interval_hours", 2) * 3600
    last_onchain = state.setdefault("_last_onchain", {})
    summary_due = now_ts() - state.get("_last_summary", 0) >= summary_every
    any_summary_sent = False

    for t in tokens:
        w = Watcher(t, cfg, state, tg)
        w.m = fetch_market(t["pool"]) if t["pool"] else None
        if not w.m:
            w.alert("nodata", "UYARI", "Piyasa verisi alınamadı (API hatası olabilir).", 120)
            w.flush()
            continue

        bal = fetch_wallet_balance(rpc, w.my_wallet, t["mint"])
        w.update_position(bal)
        w.check_market()
        w.check_position()

        big = cfg.get("big_trade_usd", 300)
        if big:
            w.check_trades(fetch_trades(t["pool"], big))

        if now_ts() - last_onchain.get(t["mint"], 0) >= onchain_every or t["mint"] in todo["report"]:
            w.r = fetch_rugcheck(t["mint"])
            if w.r:
                w.check_onchain()
                last_onchain[t["mint"]] = now_ts()
                w.st["last_rc"] = w.r
        if not w.r:
            w.r = w.st.get("last_rc")
        w.flush()

        want = todo["report_all"] or t["mint"] in todo["report"] or summary_due
        if want:
            forced = todo["report_all"] or t["mint"] in todo["report"]
            chart = forced or now_ts() - w.st.get("last_chart", 0) >= chart_every
            if send_report(w, chart):
                any_summary_sent = True
                if chart:
                    w.st["last_chart"] = now_ts()

    if summary_due and any_summary_sent:
        state["_last_summary"] = now_ts()

    sc = cfg.get("scanner", {})
    if todo["scan"] or (sc.get("enabled") and now_ts() - state.get("_scan_last", 0) >= sc.get("interval_hours", 3) * 3600):
        run_scanner(cfg, state, tg, {t["mint"] for t in tokens}, manual=todo["scan"])
    try:
        check_alpha_listings(cfg, state, tg)
    except Exception as e:  # noqa: BLE001
        log.warning("Binance Alpha kontrolu hatasi: %s", e)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    load_env(ENV_PATH)
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))

    dry = "--dry-run" in sys.argv or cfg.get("dry_run", False)
    once = "--once" in sys.argv
    if os.getenv("MY_WALLET"):
        cfg["my_wallet"] = os.getenv("MY_WALLET")
    for t in cfg["tokens"]:
        k = "MY_TOKENS_" + "".join(c for c in t["name"].upper() if c.isalnum())
        if os.getenv(k):
            t["my_tokens"] = fnum(os.getenv(k))
        kc = "MY_COST_" + "".join(c for c in t["name"].upper() if c.isalnum())
        if os.getenv(kc):
            t["my_cost_usd"] = fnum(os.getenv(kc))

    chat_id = os.getenv("TELEGRAM_CHAT_ID") or str(cfg.get("telegram_chat_id", "") or "")
    tg = Telegram(os.getenv("TELEGRAM_BOT_TOKEN", ""), chat_id, dry_run=dry)
    if tg.dry_run and not dry:
        log.error("TELEGRAM_BOT_TOKEN secret'i bulunamadi! Mesaj gonderilemez.")

    max_minutes = 0.0
    if "--max-minutes" in sys.argv:
        max_minutes = fnum(sys.argv[sys.argv.index("--max-minutes") + 1])
    started = time.time()

    manual = (os.getenv("GITHUB_EVENT_NAME") == "workflow_dispatch"
              and os.getenv("AUTO_RELAUNCH", "false") != "true")
    state = load_state()
    while True:
        t0 = time.time()
        try:
            run_once(cfg, state, tg, manual)
        except Exception as e:  # bir hata tum izlemeyi durdurmasin
            log.exception("Calisma hatasi: %s", e)
        save_state(state)
        if once:
            break
        manual = False
        interval = cfg.get("market_interval_sec", 120)
        if max_minutes and time.time() - started + interval > max_minutes * 60:
            log.info("Sure doldu (%s dk), cikiliyor. Sonraki calisma devralacak.", max_minutes)
            break
        time.sleep(max(5, interval - (time.time() - t0)))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nDurduruldu.")
