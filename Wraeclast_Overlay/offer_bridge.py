"""Opt-in loopback offer provider contract. No upstream calls, credentials or automatic retries."""
import email.utils
import http.client
import json
import math
import threading
import time
import uuid
from pathlib import Path
from storage import atomic_bytes
import market_comparables as mc
from market_history import scope

ROUTE='/v1/offers/search'
MIN_INTERVAL=10
TIMEOUT=8


def retry_delay(value,now=None):
    now=time.time() if now is None else now
    try:
        if value and value.isascii() and value.isdecimal():
            # Avoid integer parsing limits; a nonsensically long delay fails closed.
            return max(60,float(value))
        return max(60,email.utils.parsedate_to_datetime(value).timestamp()-now)
    except (ValueError,TypeError,OverflowError,AttributeError):return 60


class Bridge:
    def __init__(self,state=None):
        self.lock=threading.Lock();self.busy=False;self.until=0;self.state=state

    def state_path(self):
        return Path(self.state() if callable(self.state) else self.state) if self.state is not None else None

    def restore(self):
        path=self.state_path()
        if path is None or not path.exists():return
        try:
            if path.stat().st_size>1024:raise ValueError('Estado excessivo')
            data=json.loads(path.read_text(encoding='utf-8'));stamp=data['resume_at']
            if type(data['schema']) is not int or data['schema']!=1 or not (stamp is None or type(stamp) in (int,float) and math.isfinite(stamp) and stamp>=0):raise ValueError('Estado inválido')
            self.until=max(self.until,time.monotonic()+max(0,stamp-time.time()) if stamp is not None else math.inf)
        except (OSError,ValueError,TypeError,KeyError):raise ValueError('Estado de pausa inválido; verifique antes de retomar consultas.') from None

    def persist(self,delay):
        path=self.state_path()
        if path is None:return
        stamp=time.time()+delay
        atomic_bytes(path,json.dumps({'schema':1,'resume_at':stamp if math.isfinite(stamp) else None},allow_nan=False).encode())

    def search(self,port,game,league,raw,confirmed=False,cancel=None):
        if confirmed is not True:raise ValueError('Confirme o provedor autorizado e o texto que será enviado')
        game,league=scope(game,league)
        if 'ssf' in league.casefold() or 'solo self-found' in league.casefold():raise ValueError('Perfil SSF: mercado indisponível')
        if type(port) is not int or not 1024<=port<=65535:raise ValueError('Porta local inválida (1024–65535)')
        mc.fingerprint(raw)
        if cancel and cancel.is_set():raise ValueError('Consulta cancelada')
        with self.lock:
            if self.busy:raise ValueError('Já existe uma consulta ao provedor local')
            self.restore()
            remaining=self.until-time.monotonic()
            if remaining>0:raise ValueError('Provedor em pausa; aguarde antes de consultar novamente')
            self.busy=True;self.until=time.monotonic()+MIN_INTERVAL
        connection=None
        try:
            ident=uuid.uuid4().hex
            body=json.dumps(dict(schema_version=1,request_id=ident,game=game,league=league,item_text=raw),ensure_ascii=False).encode('utf-8')
            # Literal loopback, HTTPConnection does not honor proxy env or follow redirects.
            connection=http.client.HTTPConnection('127.0.0.1',port,timeout=TIMEOUT)
            deadline=time.monotonic()+TIMEOUT
            connection.request('POST',ROUTE,body=body,headers={'Content-Type':'application/json','Accept':'application/json','Connection':'close'})
            response=connection.getresponse()
            if response.status==429:
                delay=retry_delay(response.getheader('Retry-After'))
                with self.lock:
                    self.until=max(self.until,time.monotonic()+delay)
                    try:self.persist(delay)
                    except (OSError,ValueError):raise ValueError('HTTP 429: pausa em memória; falha ao persistir. Não reinicie antes de verificar a fonte.') from None
                raise ValueError('HTTP 429: provedor em pausa (Retry-After respeitado)')
            if response.status!=200:raise ValueError(f'Provedor local: HTTP {response.status}; sem redirecionamentos ou nova tentativa')
            if response.getheader('Content-Type','').split(';')[0].strip().lower()!='application/json':raise ValueError('Resposta do provedor não é JSON')
            if response.getheader('Content-Encoding','identity').lower()!='identity':raise ValueError('Compressão da resposta não suportada')
            chunks=[];size=0
            while True:
                if cancel and cancel.is_set():raise ValueError('Consulta cancelada')
                if time.monotonic()>deadline:raise ValueError('Tempo limite da consulta local')
                part=response.read1(min(65536,mc.MAX_BYTES+1-size))
                if not part:break
                size+=len(part)
                if size>mc.MAX_BYTES:raise ValueError('Resposta excede 16 MiB')
                chunks.append(part)
            if cancel and cancel.is_set():raise ValueError('Consulta cancelada')
            try:doc=json.loads(b''.join(chunks).decode('utf-8'))
            except (ValueError,UnicodeError,RecursionError):raise ValueError('JSON inválido do provedor') from None
            if not isinstance(doc,dict) or doc.get('request_id')!=ident:raise ValueError('Resposta não corresponde à consulta')
            # Reuse exact scope, freshness, availability and complete-text checks.
            return mc.parse_snapshot(doc,game,league)
        except (OSError,http.client.HTTPException) as e:
            raise ValueError('Falha na conexão local: '+type(e).__name__) from None
        finally:
            if connection:connection.close()
            with self.lock:self.busy=False


def _pause_path():
    from platform_support import data_dir
    return data_dir()/'offer_pause.json'

CLIENT=Bridge(state=_pause_path)
