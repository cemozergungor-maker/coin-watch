"""AltVix: read-only USD-M scanner. No trading credentials or order endpoints."""
from pathlib import Path
import os,sys,time,json,math
from datetime import datetime,timezone
import numpy as np
import pandas as pd
import requests
D=Path(__file__).resolve().parent
H=3600000
NAMES="ETH SOL XRP DOGE BNB SUI ADA LINK AVAX 1000PEPE LTC BCH NEAR TRX DOT APT UNI WIF 1000SHIB".split()
BASE='https://fapi.binance.com/'
def now():return int(time.time()*1000)
def utc(t):return datetime.fromtimestamp(t/1000,timezone.utc).strftime('%Y-%m-%d %H:%M:%S')
def features(b):
    def spike(x):
        q=x.rolling(20)
        return ((x>=q.mean()+2*q.std(ddof=0))|(x>=.85*x.rolling(50).max())).rolling(6).max()
    vol=b.quote_usdt.rolling(24).sum()
    delta=(2*b.taker_buy_usdt-b.quote_usdt).rolling(24).sum()
    f=delta/vol
    ref=f.shift().rolling(168)
    z=(f-ref.mean())/ref.std(ddof=1)
    hi=b.c.rolling(22).max()
    lo=b.c.rolling(22).min()
    vix=spike((hi-b.l)/hi)-spike((b.h-lo)/lo)
    new,mid,old=[b.oi.shift(n) for n in (2,14,26)]
    good=pd.concat([b.oi.shift(n) for n in (1,2,13,14,25,26)],axis=1).gt(0).all(axis=1)
    split=(new<mid)&(mid<old)&(new/old-1<-.005)
    flow=(z*f>0)&(z.abs()>=1.75)&(z*b.c.diff(24)<0)
    ok=good&split&flow&(z*vix<0)&(vol>=5e7)
    return pd.DataFrame(dict(vol=vol,delta=delta,z=z,oi26=old,oi14=mid,oi2=new,oi_ok=good,split=split,flow=flow,vix=vix,side=np.where(ok,np.sign(z),0)))
class RateLimit(Exception):pass
def api(session,path,**p):
    res=session.get(BASE+path,params=p,timeout=(5,10))
    if res.status_code in (418,429):
        raise RateLimit(max(300,int(res.headers.get('Retry-After','900'))))
    res.raise_for_status()
    return res.json()
def bars(rows,t,step,count):
    by={int(x[0]):x for x in rows}
    if len(by)!=len(rows):raise ValueError('duplicate kline')
    closed=[by[k] for k in range(t-count*step,t,step)]
    if any(int(x[6])!=int(x[0])+step-1 for x in closed):raise ValueError('interval')
    return closed,by
def fetch(session,s,t):
    symbol=s+'USDT'
    rows=api(session,'fapi/v1/klines',symbol=symbol,interval='1h',limit=205,endTime=t+1000)
    hour,by=bars(rows,t,H,192)
    ref=float(by[t][1])
    q=np.array([[float(x[7]),float(x[10])] for x in hour])
    if not np.isfinite(q).all() or (q<0).any() or (q[:,1]>q[:,0]).any() or not 0<ref<1e12:raise ValueError('invalid volume or open')
    vol=float(q[-24:,0].sum())
    if vol<5e7:return dict(symbol=s,status='Hacim düşük',vol=vol,side=0,ref=ref)
    m5=api(session,'fapi/v1/klines',symbol=symbol,interval='5m',limit=960,endTime=t-1)
    candles,_=bars(m5,t,H//12,960)
    v=np.array([[float(x[k]) for k in (2,3,4)] for x in candles]).reshape(80,12,3)
    if not np.isfinite(v).all() or (v<=0).any() or (v[:,:,0]<v[:,:,2]).any() or (v[:,:,1]>v[:,:,2]).any():raise ValueError('invalid 5m')
    oi=api(session,'futures/data/openInterestHist',symbol=symbol,period='1h',limit=40,endTime=t-1)
    lookup={int(x['timestamp']):float(x['sumOpenInterest']) for x in oi if x['symbol']==symbol}
    if len(lookup)!=len(oi):raise ValueError('OI duplicate/symbol')
    b=pd.DataFrame(q,columns=['quote_usdt','taker_buy_usdt'],index=range(t-191*H,t+1,H))
    b['oi']=[lookup.get(k,np.nan) for k in b.index]
    b.loc[b.index[-80:],'h']=v[:,:,0].max(1)
    b.loc[b.index[-80:],'l']=v[:,:,1].min(1)
    b.loc[b.index[-80:],'c']=v[:,-1,2]
    row=features(b).iloc[-1].to_dict()
    if not row['oi_ok'] or not all(np.isfinite(a) for a in row.values()):raise ValueError('missing OI or flow')
    row.update(symbol=s,ref=ref,status='Bekliyor')
    if row['side']:
        row['candles']=b[['h','l','c']].tail(80).values.tolist()
    return row
