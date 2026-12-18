"""Closed-hour AltVix on Binance USD-M. No test alerts, no trading APIs."""
from engine import H, NAMES, api, fetch, now, utc, RateLimit
from alerts import levels, text_for, telegram
import json, os, sys, time, requests
from pathlib import Path
STATE=Path('altvix_state.json')
QUEUE=Path('altvix_pending.json')
def eligible(e,t,stamp,seen):
    return (e['symbol'] in NAMES and e['t']==t and t%H==0 and
            0<=stamp-t< H and t>seen.get(e['symbol'],0)+12*H and
            e['direction'] in ('LONG','SHORT'))
def add_levels(row,t,tick):
    side=int(row['side'])
    v=levels(row['candles'],row['ref'],side,tick,'swing')
    return dict(symbol=row['symbol'],direction='LONG' if side==1 else 'SHORT',t=t,**v)
def scan():
    session=requests.Session()
    server=int(api(session,'fapi/v1/time')['serverTime'])
    if abs(now()-server)>30000 or server%H<15000:raise RuntimeError('Clock mismatch or unfinished data')
    t=server//H*H
    info=api(session,'fapi/v1/exchangeInfo')
    ticks={x['symbol']:f['tickSize'] for x in info['symbols'] if x['status']=='TRADING' for f in x['filters'] if f['filterType']=='PRICE_FILTER'}
    seen=json.loads(STATE.read_text()) if STATE.exists() else {}
    pending=[]
    errors=[]
    liquid=0
    for s in NAMES:
        for attempt in range(2):
            try:
                row=fetch(session,s,t)
                if row['side']:
                    e=add_levels(row,t,ticks[s+'USDT'])
                    if eligible(e,t,now(),seen):
                        pending.append(e)
                        seen[s]=t
                liquid+=int(row['vol']>=5e7)
                break
            except RateLimit:raise
            except Exception as ex:
                if attempt==1:
                    print('Unavailable',s,type(ex).__name__)
                    errors.append(s)
                else:time.sleep(1)
    print('UTC',utc(t),'valid',len(NAMES)-len(errors),'liquid',liquid,'errors',len(errors),'new',len(pending))
    if len(errors)==len(NAMES) or now()>=t+H:raise RuntimeError('No valid current scan')
    STATE.write_text(json.dumps(seen))
    QUEUE.write_text(json.dumps(pending))
    if 'GITHUB_OUTPUT' in os.environ:
        with open(os.environ['GITHUB_OUTPUT'],'a') as f:print('pending='+str(len(pending)),file=f)
def send():
    token=os.environ.get('TELEGRAM_BOT_TOKEN')
    chat=os.environ.get('TELEGRAM_CHAT_ID')
    if not token or not chat:raise RuntimeError('Missing Telegram configuration')
    failed=False
    for e in json.loads(QUEUE.read_text()):
        if not eligible(e,now()//H*H,now(),{}):continue
        for _ in range(3):
            result,wait=telegram(token,chat,text_for(e),requests.post)
            if result!='retry' or wait>90 or now()+wait*1000>=e['t']+H:break
            time.sleep(wait)
        print('Telegram delivery:',result)
        failed |= result!='sent'
    if failed:raise RuntimeError('Check delivery, do not blindly resend')
if __name__=='__main__':
    {'scan':scan,'send':send}[sys.argv[1]]()
