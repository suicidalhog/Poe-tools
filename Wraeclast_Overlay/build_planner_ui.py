"""On-demand local build planning. No changes to the current build or game."""
import json, tkinter as tk
from tkinter import ttk
import build_planner as bp
import intelligence as bi
import datahub as dh


def open_planner(app):
    w=tk.Toplevel(app.r);w.title('Build Planner — candidatos locais');w.geometry('850x640');w.minsize(550,420)
    f=ttk.Frame(w,padding=10);f.pack(fill='both',expand=True)
    scope=app.current;game,league,_=json.loads(scope)
    app.label(f,f'{game} / {league}. Somente snapshots importados; custo manual em Divine vinculado ao XML. Não gera DPS, não busca meta ao vivo.')
    try:patch=bi.snapshot(app.raw_pob)['patch']
    except Exception:patch=''
    r=ttk.Frame(f);r.pack(fill='x');fields=[]
    for i,(label,value) in enumerate([('Patch árvore',patch),('Orçamento','10'),('DPS mínimo','0'),('EHP mínimo','0'),('Classe exata',''),('Ascendência exata',''),('Custo perfil','')]):
        v=tk.StringVar(value=value);fields.append(v);q=ttk.Frame(r);q.grid(row=i//4,column=i%4,sticky='ew',padx=3,pady=2);ttk.Label(q,text=label).pack(anchor='w');ttk.Entry(q,textvariable=v,width=16).pack(fill='x');r.columnconfigure(i%4,weight=1)
    confirmed=tk.BooleanVar();ttk.Checkbutton(f,text='Revisei configurações PoB, cenário de combate e custos para comparar candidatos',variable=confirmed).pack(anchor='w')
    tree_confirmed=tk.BooleanVar();ttk.Checkbutton(f,text='Conferi jogo/patch e regras comuns do catálogo de árvore em cache',variable=tree_confirmed).pack(anchor='w')
    def guard():
        if app.current!=scope:raise ValueError('Perfil mudou; reabra o painel')
    def getrows():
        guard();v=[x.get() for x in fields];return bp.shortlist(app.db['profiles'],game,league,*v[:6])
    def fmt(r):return f"{r['name']} | {r['clazz']}/{r['asc']} | lvl {r['level']} | DPS {r['dps']:g} | EHP {r['ehp']:g} | {r['cost']:g} Divine (manual)"
    def report(mode):
        x=getrows();rows=x['rows'];lines=['Snapshots salvos; não recalculados. Não são garantia de desempenho.']
        if mode=='frontier':rows=bp.frontier(rows,confirmed.get());lines.append('Fronteira: nenhum outro candidato melhora custo, DPS e EHP simultaneamente sem piorar algum.')
        if mode=='draw':rows=[bp.draw(rows)]
        lines.extend(fmt(r) for r in rows)
        if not rows:lines.append('Nenhuma build elegível.')
        lines+=['','Exclusões:']+[f'{n}: {why}' for n,why in x['excluded']]
        return '\n'.join(lines)
    def cost():
        guard();p=app.db['profiles'][scope];new=bp.cost_record(app.raw_pob,fields[-1].get());had='planner_cost' in p;old=p.get('planner_cost');p['planner_cost']=new
        if not app.save():
            if had:p['planner_cost']=old
            else:p.pop('planner_cost',None)
            raise ValueError('Falha ao persistir custo; alteração revertida em memória')
        return 'Custo vinculado ao snapshot atual.'
    def audit():
        guard();catalog=None
        if tree_confirmed.get():
            v=app.hcache.read(dh.catalog(game)['tree']);catalog=v['data'] if v else None
        x=bp.audit(app.raw_pob,catalog,catalog_patch=fields[0].get().strip() if tree_confirmed.get() else None);lines=[f"{x['stages']} estágios; não valida pontos, quests, requisitos ou DPS."]
        for t in x['transitions']:
            lines.append(f"{t['start']} → {t['end']}: +{t['add']} / -{t['remove']} IDs | {t['status']}")
            lines.extend(f'  Bloco {i+1}: '+', '.join(n+' '+name for n,name in block) for i,block in enumerate(t['blocks']))
        lines+=['Sem nível explícito: '+', '.join(x['unknown'])] if x['unknown'] else []
        return '\n'.join(lines)
    def safe(fn):
        try:app.put(out,fn())
        except Exception as e:app.put(out,'Não concluído: '+str(e))
    app.buttons(f,[('Vincular custo',lambda:safe(cost)),('Listar candidatos',lambda:safe(lambda:report('list'))),('Sortear build',lambda:safe(lambda:report('draw'))),('Fronteira custo/DPS/EHP',lambda:safe(lambda:report('frontier')))])
    app.buttons(f,[('Auditar leveling atual',lambda:safe(audit)),('Copiar relatório',lambda:app.copy(app.get(out)))])
    out=app.text(f,16);return w
