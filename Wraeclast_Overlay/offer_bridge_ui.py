"""Explicit, asynchronous query of a locally configured offer provider."""
from demand_poll import DemandPoll
import os
import queue
import threading
import tkinter as tk
from tkinter import ttk
import time
import offer_bridge as bridge
import market_comparables as mc
import lootcraft as lc
from offer_session import session


def open_provider(app,initial,profile,game,league):
    w=tk.Toplevel(app.r);w.title('Provedor local de ofertas — '+game+' / '+league);w.geometry('760x590')
    f=ttk.Frame(w,padding=8);f.pack(fill='both',expand=True)
    app.label(f,'Requer serviço local autorizado (127.0.0.1). Nenhum coletor real acompanha esta versão. O texto abaixo e jogo/liga serão enviados somente ao serviço local após sua confirmação. O serviço pode consultar uma fonte externa: confira suas permissões e política de dados.')
    raw=app.text(f,7);app.put(raw,initial)
    port=tk.StringVar(value='8767');row=ttk.Frame(f);row.pack(fill='x');ttk.Label(row,text='Porta local').pack(side='left');ttk.Entry(row,textvariable=port,width=8).pack(side='left')
    consent=tk.BooleanVar();ttk.Checkbutton(f,text='Confirmei o serviço local, origem autorizada e texto completo',variable=consent).pack(anchor='w')
    out=app.text(f,13);results=queue.Queue();state={'job':None,'result':None}
    def guard():
        if app.current!=profile or tuple(app.qscope())!=(game,league):raise ValueError('Perfil mudou; reabra o painel')
    def invalidate(*_):
        state['result']=None;consent.set(False);app.put(out,'')
    def changed(_):
        if raw.edit_modified():raw.edit_modified(False);invalidate()
    raw.edit_modified(False);raw.bind('<<Modified>>',changed);port.trace_add('write',invalidate)
    def start():
        try:
            guard()
            if os.getenv('WRAECLAST_OFFLINE')=='1':raise ValueError('Modo offline: use importação JSON de ofertas')
            if state['job']:raise ValueError('Consulta em andamento')
            if not consent.get():raise ValueError('Confirme serviço autorizado e texto completo')
            text=app.get(raw);p=int(port.get());mc.fingerprint(text)
            app.workers.require()
            stop=threading.Event();state['job']=stop;state['result']=None;app.put(out,'Consultando serviço local…')
            def worker():
                try:
                    snap=bridge.CLIENT.search(p,game,league,text,True,stop)
                    result=mc.evaluate(snap,text,True);results.put((stop,text,p,(result,snap),None))
                except Exception as e:results.put((stop,text,p,None,str(e) if isinstance(e,ValueError) else type(e).__name__))
            try:app.workers.start('Ofertas locais',worker);polling.start()
            except Exception:state['job']=None;raise
        except Exception as e:app.put(out,str(e))
    def poll():
        try:
            token,text,p,x,error=results.get_nowait();state['job']=None
            if token.is_set():app.put(out,'Consulta cancelada; resultado descartado.')
            else:
                guard()
                if text!=app.get(raw) or str(p)!=port.get() or not consent.get():raise ValueError('Entrada alterada; resultado descartado')
                if error:raise ValueError(error)
                x,snap=x
                session(app).put(profile,game,league,text,snap)
                lines=[f"{game} / {league} | Fonte declarada: {x['source']}",f"Coleta: {time.strftime('%d/%m/%Y %H:%M:%S %z',time.localtime(x['observed_at']))}",f"{x['count']} anúncios de texto idêntico; {x['skipped']} descartados."]
                if x['count']:lines.append(f"Faixa observada: {x['minimum']:g}–{x['maximum']:g} {x['unit']}")
                if x['median'] is not None:lines.append(f"Mediana de anúncios: {x['median']:g} {x['unit']} | faixa central {x['lower']:g}–{x['upper']:g}")
                else:lines.append('Amostra insuficiente (<5): preço desconhecido.')
                lines.append('Coleta disponível nesta sessão para custo de crafting e upgrades. Não são vendas confirmadas nem equivalência garantida. Fonte declarada pelo serviço, não autenticada pelo overlay.')
                report='\n'.join(lines);state['result']=(text,p,x,report);app.put(out,report)
        except queue.Empty:pass
        except Exception as e:state['result']=None;app.put(out,str(e))
    def cancel():
        if state['job']:state['job'].set();app.put(out,'Cancelando; aguarde o encerramento da conexão local.')
    def save():
        try:
            guard();r=state['result']
            if not r or not consent.get() or r[0]!=app.get(raw) or str(r[1])!=port.get():raise ValueError('Consulte novamente')
            from market_history import freshness
            if not freshness(game,r[2]['observed_at']):raise ValueError('Anúncios antigos; consulte novamente')
            app.qadd(lc.item(r[0])['name'],'Loot',r[3]+'\n\n'+r[0]);app.put(out,r[3]+'\nSalvo na fila local.')
        except Exception as e:app.put(out,str(e))
    def close():cancel();w.destroy()
    w.bind('<Destroy>',lambda e:state['job'].set() if e.widget is w and state['job'] else None,add='+')
    w.protocol('WM_DELETE_WINDOW',close);app.buttons(f,[('Consultar provedor local',start),('Cancelar consulta',cancel),('Salvar avaliação',save)]);polling=DemandPoll(w,poll,lambda:state['job'] is not None,100);return w
