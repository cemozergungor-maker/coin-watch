"""GitHub receives one closed-hour event, never a caller-provided message or chat."""
import os,sys,re,time,json,requests
from decimal import Decimal
from alerts import telegram,text_for
H=3600000
def validate(raw,stamp):
    fields=raw.split('|')
    if len(fields)!=6:raise ValueError('Invalid fields')
    ticker,t,direction,entry,tp,sl=fields
    s=ticker.removesuffix('USDT.P')
    if ticker!=s+'USDT.P' or s not in 'ETH SOL XRP DOGE BNB SUI ADA LINK AVAX 1000PEPE LTC BCH NEAR TRX DOT APT UNI WIF 1000SHIB'.split():raise ValueError('Invalid symbol')
    if not re.fullmatch('[0-9]{13}',t) or int(t)%H or not 0<=stamp-int(t)<H:raise ValueError('Stale or invalid time')
    if direction not in ('LONG','SHORT') or not all(re.fullmatch(r'[0-9]{1,10}(?:\.[0-9]{1,14})?',x) for x in fields[3:]):raise ValueError('Invalid signal')
    a,b,c=map(Decimal,(entry,tp,sl))
    if min(a,b,c)<=0 or b+2*c!=3*a or not (c<a<b if direction=='LONG' else b<a<c):raise ValueError('Invalid levels')
    return dict(symbol=s,t=int(t),direction=direction,entry=entry,tp=tp,sl=sl)
def check(token,chat):
    def read(method,**data):
        reason="unknown"
        for attempt in range(3):
            try:
                url='https://api.telegram.org/bot'+token+'/'+method
                response=requests.get(url,params=data,allow_redirects=False,timeout=(8,20))
                reason='HTTP '+str(response.status_code)
                if response.status_code in (400,401,403,404):break
                if response.status_code==200:
                    result=response.json()
                    if result.get('ok'):return result['result']
            except Exception as ex:reason=type(ex).__name__
            time.sleep(3)
        raise RuntimeError(method+' failed: '+reason)
    bot=read('getMe')
    dest=read('getChat',chat_id=chat)
    if dest['type']!='private':
        role=read('getChatMember',chat_id=chat,user_id=bot['id'])
        if role['status'] in ['left','kicked','restricted'] or (dest['type']=='channel' and not role.get('can_post_messages')):raise RuntimeError('Posting permission missing')
    print('Telegram bot and destination verified. No notification sent.')
def main():
    raw=os.environ.get('SIGNAL','')
    if sys.argv[1]=='prepare':
        e=validate(raw,int(time.time()*1000))
        with open(os.environ['GITHUB_OUTPUT'],'a') as f:print('key=av-event-v2-'+e['symbol']+'-'+str(e['t']),file=f)
        with open('reservation.txt','w') as f:f.write('reserved')
        return
    token=os.environ['TELEGRAM_BOT_TOKEN'].strip()
    chat=os.environ['TELEGRAM_CHAT_ID'].strip()
    if not token or not chat:raise RuntimeError('Missing Telegram secrets')
    if sys.argv[1]=='check':
        check(token,chat)
        return
    if sys.argv[1]!='send':raise ValueError('Invalid mode')
    for _ in range(3):
        event=validate(raw,int(time.time()*1000))
        status,wait=telegram(token,chat,text_for(event),requests.post)
        if status=='sent':
            print('Telegram delivery acknowledged')
            return
        if status!='retry' or wait>90:break
        time.sleep(wait)
    raise RuntimeError('Delivery not confirmed, check before retry')
if __name__=='__main__':main()
