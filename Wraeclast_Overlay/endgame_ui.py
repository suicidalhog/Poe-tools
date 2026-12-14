"""Additional on-demand panels; no new polling or network."""
import tkinter as tk
from tkinter import ttk
from pathlib import Path
import json
import endgame_plan as ep
import check_release_gates as rg
from suite_ui import panel,safe


def open_farm_plan(app):
    w,f=panel(app,'Atlas — planejamento por histórico');scope=app.current
    app.label(f,'Replay das sessões registradas, da mais recente para a mais antiga, por estratégia. Reserva todo o custo, não reinveste loot, não repete amostras nem prevê lucro. Para no primeiro limite.')
    r=ttk.Frame(f);r.pack(fill='x');mins=tk.StringVar(value='60');cap=tk.StringVar(value='10');samples=tk.StringVar(value='3')
    for title,v in [('Minutos',mins),('Capital',cap),('Amostra mínima',samples)]:
        q=ttk.Frame(r);q.pack(side='left',padx=5);ttk.Label(q,text=title).pack();ttk.Entry(q,textvariable=v,width=12).pack()
    def report():
        if app.current!=scope:raise ValueError('Perfil mudou; reabra o painel')
        p=app.db['profiles'][scope];unit=p.get('farm_unit','Divine');rows=ep.replay_plans(p.get('farm',[]),mins.get(),cap.get(),int(samples.get()))
        lines=[f'REPLAY HISTÓRICO • {unit} • não é previsão','Prioriza amostras suficientes, depois líquido observado. Cada estratégia é alternativa, não soma.','']
        for x in rows:
            lines.append(f"{x['name']} | {x['count']}/{x['available']} sessões | {'amostra suficiente para o filtro' if x['sufficient'] else 'amostra pequena / sem encaixe'}")
            if x['count']:lines.append(f"  {x['minutes']:g} min | capital {x['cost']:g} | líquido {x['net']:+g} | {x['rate']:+.3g}/h | perdas {x['losses']} | pior sessão {x['worst']:+g}")
        if not rows:lines.append('Registre sessões na aba Farm.')
        return '\n'.join(lines)
    app.buttons(f,[('Comparar planos',lambda:safe(app,out,report)),('Copiar relatório',lambda:app.copy(app.get(out))),('Registrar farm',lambda:(w.destroy(),app.go('farm')))]);out=app.text(f,16);safe(app,out,report)


def open_batch_maps(app):
    w,f=panel(app,'Map Inspector — lote');scope=app.current
    app.label(f,'Cole itens completos EN/PT, separados por uma linha === MAPA ===. Usa as regras conservadoras do Map Inspector e as dependências atuais da build. Não confirma segurança.')
    raw=app.text(f,9)
    def report():
        if app.current!=scope:raise ValueError('Perfil mudou; reabra o painel')
        flags={k:v.get() for k,v in app.mflags.items()};custom=app.get(app.mcustom) if hasattr(app,'mcustom') else ''
        rows=ep.batch_maps(app.get(raw),flags,custom);lines=[]
        for x in rows:
            lines.append(f"#{x['index']} {x['name']} ({x['base']}) | {x['status']}")
            lines.extend(f'  {a} • {b}: {c}' for a,b,c in x['hits']);lines.append('')
        return '\n'.join(lines)
    app.buttons(f,[('Inspecionar lote',lambda:safe(app,out,report)),('Copiar relatório',lambda:app.copy(app.get(out)))]);out=app.text(f,12)


def open_release(app):
    w,f=panel(app,'Central de validação — versão 1.0')
    app.label(f,'Checklist obrigatório. Evidências reais precisam de revisão. Este painel é somente leitura e nunca libera requisitos automaticamente.')
    def report():
        doc=json.loads(Path(__file__).with_name('RELEASE_GATES.json').read_text(encoding='utf-8'));blocked=rg.blockers(doc);lines=[f'{len(blocked)} de {len(rg.REQUIRED)} requisitos bloqueando lançamento','']
        for key in rg.REQUIRED:
            row=doc['gates'].get(key,{})
            lines.append(('PENDENTE' if key in blocked else 'VALIDAÇÃO DECLARADA — revisar')+' | '+key)
            lines.append(row.get('requirement','Requisito ausente'))
            lines.extend('  • '+str(v) for v in row.get('acceptance',[]));lines.append('')
        return '\n'.join(lines)
    app.buttons(f,[('Atualizar checklist',lambda:safe(app,out,report)),('Copiar checklist',lambda:app.copy(app.get(out))),('Data Hub',lambda:(w.destroy(),app.go('datahub')))]);out=app.text(f,20);safe(app,out,report)


def add_endgame(app):
    app.buttons(app.tabs['atlas'],[('Planejar farming',lambda:open_farm_plan(app))]);app.buttons(app.tabs['farm'],[('Planejar farming',lambda:open_farm_plan(app))]);app.buttons(app.tabs['mapinspect'],[('Inspecionar lote',lambda:open_batch_maps(app))]);app.buttons(app.tabs['diag'],[('Pendências 1.0',lambda:open_release(app))]);app.buttons(app.tabs['home'],[('Pendências 1.0',lambda:open_release(app))])
