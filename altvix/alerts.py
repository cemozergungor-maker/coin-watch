"""Signal-only helpers. No orders. Price levels are informational."""
from decimal import Decimal as Dec, ROUND_FLOOR, ROUND_CEILING
from datetime import datetime,timezone,timedelta
import re
def levels(candles,entry,side,tick,method):
    if side not in (-1,1) or len(candles)<15:raise ValueError('direction or history')
    candles=[[Dec(str(x)) for x in row] for row in candles]
    if not all(0<l<=c<=h for h,l,c in candles):raise ValueError('OHLC')
    tr=[max(h-l,abs(h-prev[2]),abs(l-prev[2])) for prev,(h,l,c) in zip(candles,candles[1:])]
    atr=sum(tr[:14])/14
    for x in tr[14:]:atr=(13*atr+x)/14
    e=Dec(str(entry));tick=Dec(str(tick))
    if tick<=0 or atr<=0 or e<=0:raise ValueError('invalid tick or ATR')
    if method=='swing':
        extreme=min(b[1] for b in candles[-12:]) if side>0 else max(b[0] for b in candles[-12:])
        raw=extreme-side*atr/4
    elif method=='atr':
        raw=e-side*atr*Dec('1.5')
    else:raise ValueError('method')
    sl=(raw/tick).to_integral_value(rounding=ROUND_FLOOR if side>0 else ROUND_CEILING)*tick
    tp=e+2*(e-sl)
    if min(tp,sl)<=0 or side*(e-sl)<=0 or e%tick:raise ValueError('invalid level order')
    return dict(entry=format(e,'f'),tp=format(tp.quantize(tick),'f'),sl=format(sl.quantize(tick),'f'))
def chart(symbol):
    if not re.fullmatch('[A-Z0-9]{2,18}',symbol):raise ValueError('symbol')
    return 'https://www.tradingview.com/chart/?symbol=BINANCE%3A'+symbol+'USDT.P&interval=60'
def localtime(ms):
    return datetime.fromtimestamp(ms/1000,timezone(timedelta(hours=3))).strftime('%d.%m.%Y %H:%M')
def text_for(e):
    if e['direction'] not in ('LONG','SHORT'):raise ValueError('direction')
    link=chart(e['symbol'])
    return (f"AltVix · {e['symbol']}USDT.P · {e['direction']} · 1H\n"
            f"Sinyal {localtime(e['t'])} TSİ\n"
            f"ENTRY {e['entry']} USDT (saat açılışı)\n"
            f"TP {e['tp']} USDT\nSL {e['sl']} USDT\n"
            f"12 saatlik çıkış {localtime(e['t']+43200000)} TSİ\n"
            "TP/SL referans seviyeleridir. Emir gönderilmedi.\n"+link+
            f"\nPine\n{e['symbol']}USDT.P|{e['t']}|{e['direction']}|{e['entry']}|{e['tp']}|{e['sl']}")
def telegram(token,destination,body,post):
    """Never propagate HTTP exceptions with the bot token in the path."""
    if not token or not destination:return 'configuration',0
    try:
        r=post('https://api.telegram.org/bot'+token+'/sendMessage',
            json={'chat_id':destination,'text':body,'link_preview_options':{'is_disabled':True}},
            allow_redirects=False,timeout=(5,12))
        data=r.json()
        if r.status_code==200 and data.get('ok') is True and data.get('result',{}).get('message_id'):
            return 'sent',0
        if r.status_code==429:
            return 'retry',max(1,int(data.get('parameters',{}).get('retry_after',60)))
        if 400<=r.status_code<500:return 'rejected',0
    except Exception:
        pass
    return 'unconfirmed',0
