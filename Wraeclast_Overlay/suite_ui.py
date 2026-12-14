"""On-demand companion panels, independent from external engines."""
from deferred_ui import action
export_web=action('web_profile_ui','export_web')
open_resources=action('resource_planner_ui','open_resources')
open_mechanics_market=action('mechanics_market_ui','open_mechanics_market')
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import json
from pathlib import Path
import suite_tools as st
import progression_plan as pp
import progress as pg
import datahub as dh
import intelligence as bi
import market_quotes as mq
import lootcraft as lc
import time
open_upgrade_market=action('upgrade_market_ui','open_upgrade_market')
open_reward_market=action('reward_market_ui','open_reward_market')
open_unified=action('unified_advisor_ui','open_unified')
open_planner=action('build_planner_ui','open_planner')
open_utilities=action('builder_utilities_ui','open_utilities')
open_experimental=action('experimental_ui','open_experimental')
open_mechanics=action('experimental_ui','open_mechanics')


def panel(app,title):
    w=tk.Toplevel(app.r);w.title(title);w.geometry('850x590');w.minsize(500,350);f=ttk.Frame(w,padding=10);f.pack(fill='both',expand=True);return w,f

def safe(app,out,fn):
    try:app.put(out,fn())
    except Exception as e:app.put(out,'Não concluído: '+str(e))


def open_advisor(app):
    w,f=panel(app,'Build Doctor / Advisor local');scope=app.current
    app.label(f,'Métricas salvas no PoB; metas editáveis. Resistências abaixo do alvo não comprovam a causa das mortes.');r=ttk.Frame(f);r.pack(fill='x');vs=[]
    for title,default in [('Res. alvo %','75'),('Vida alvo','0'),('EHP alvo','0'),('DPS alvo','0'),('Orçamento','10')]:
        v=tk.StringVar(value=default);vs.append(v);q=ttk.Frame(r);q.pack(side='left');ttk.Label(q,text=title).pack();ttk.Entry(q,textvariable=v,width=10).pack()
    goal=tk.StringVar(value='Balanceado');ttk.Combobox(f,textvariable=goal,values=['Balanceado','DPS','EHP'],state='readonly').pack(anchor='w')
    def report():
        if app.current!=scope:raise ValueError('Perfil mudou; reabra o painel')
        p=app.db['profiles'][scope];raw=app.raw_pob;values=[v.get() for v in vs]
        out=st.local_advice(raw,p.get('upgrades',[]),values[4],goal.get(),p.get('farm',[]),app.get(app.mraw),{k:v.get() for k,v in app.mflags.items()},targets=values[:4])
        out+='\nUnidades informadas: upgrades '+p.get('upgrade_unit','Divine')+'; farm '+p.get('farm_unit','Divine')+'.'
        if raw:
            _,rows=st.build_report(raw,*values[:4]);out+='\n\nMETAS CONFIGURADAS\n'+'\n'.join(f'{bi.METRICS[k]}: {v if v is not None else "N/D"} / {t:g} | déficit {gap if gap is not None else "N/D"}' for k,v,t,gap in rows)
        return out
    app.buttons(f,[('Analisar',lambda:safe(app,out,report)),('Copiar',lambda:app.copy(app.get(out)))]);out=app.text(f,18);safe(app,out,report)


def open_library(app):
    w,f=panel(app,'Roleta / biblioteca de builds locais');scope=app.current;game,league,_=json.loads(scope)
    app.label(f,f'{game} / {league} — somente builds importadas de perfis da mesma liga. Custos são manuais, em Divine. Não são builds do meta coletadas ao vivo.')
    r=ttk.Frame(f);r.pack(fill='x');vs=[]
    for name in ('Classe','DPS mínimo','EHP mínimo','Orçamento Divine','Custo deste perfil'):
        v=tk.StringVar();vs.append(v);q=ttk.Frame(r);q.pack(side='left');ttk.Label(q,text=name).pack();ttk.Entry(q,textvariable=v,width=15).pack()
    def rows():
        if scope!=app.current:raise ValueError('Perfil mudou; reabra o painel')
        c,d,e,b,_=[v.get() for v in vs];return st.library(app.db['profiles'],game,league,c,d or 0,e or 0,b)
    def fmt(x):
        s=x['snapshot'];return f"{x['name']} | {s['class']}/{s['asc']} | DPS {s['stats'].get('FullDPS','N/D')} | EHP {s['stats'].get('TotalEHP','N/D')} | custo {x['cost'] if x['cost'] is not None else 'N/D'} {x['unit'] or ''}"
    def cost():
        if scope!=app.current:raise ValueError('Perfil mudou')
        import lootcraft
        value=lootcraft.number(vs[-1].get());p=app.db['profiles'][scope];p['library_cost']=value;p['library_cost_unit']='Divine';app.save();return 'Custo manual salvo.\n'+'\n'.join(map(fmt,rows()))
    app.buttons(f,[('Listar',lambda:safe(app,out,lambda:'\n'.join(map(fmt,rows())) or 'Nenhuma build elegível')),('Sortear',lambda:safe(app,out,lambda:fmt(st.draw_build(rows())))),('Salvar custo do perfil',lambda:safe(app,out,cost))]);out=app.text(f,15)


def open_tree(app):
    w,f=panel(app,'Árvore — grafo de estágios importados');scope=app.current;raw=app.raw_pob
    try:spec=pg.stages(raw)
    except Exception:spec=[]
    app.label(f,'Layout esquemático (não oficial). Usa somente ligações do catálogo; confirme patch do cache e da build antes de comparar.')
    r=ttk.Frame(f);r.pack(fill='x');values=[f'{i}: {s["title"]} ({s["version"]})' for i,s in enumerate(spec)];a=tk.StringVar(value=values[0] if values else '');b=tk.StringVar(value=values[-1] if values else '')
    for v in (a,b):ttk.Combobox(r,textvariable=v,values=values,state='readonly',width=30).pack(side='left')
    confirmed=tk.BooleanVar();ttk.Checkbutton(f,text='Confirmei jogo e versão do catálogo de passivas',variable=confirmed).pack(anchor='w');status=tk.StringVar();ttk.Label(f,textvariable=status,wraplength=790).pack(anchor='w')
    area=ttk.Frame(f);area.pack(fill='both',expand=True);canvas=tk.Canvas(area,bg='#14171c');sx=ttk.Scrollbar(area,orient='horizontal',command=canvas.xview);sy=ttk.Scrollbar(area,orient='vertical',command=canvas.yview);canvas.configure(xscrollcommand=sx.set,yscrollcommand=sy.set);sx.pack(side='bottom',fill='x');sy.pack(side='right',fill='y');canvas.pack(fill='both',expand=True)
    def draw():
        canvas.delete('all')
        try:
            if scope!=app.current or raw!=app.raw_pob:raise ValueError('Perfil/build mudou; reabra')
            if not confirmed.get():raise ValueError('Confirme a versão manualmente. O cache não comprova o patch.')
            game=json.loads(scope)[0];v=app.hcache.read(dh.catalog(game)['tree'])
            if not v:raise ValueError('Sem catálogo de passivas; sincronize ou importe o cache.')
            g=st.tree_graph(raw,int(a.get().split(':')[0]),int(b.get().split(':')[0]),v['data']);pos=st.graph_layout(g)
            for x,y in g['edges']:canvas.create_line(*pos[x],*pos[y],fill='#777777')
            colors={'keep':'#d7b675','add':'#77bd91','remove':'#d77e74'}
            for k,ns in g['diff'].items():
                for n in ns:
                    if n not in pos:continue
                    x,y=pos[n];tag='n'+n;canvas.create_oval(x-8,y-8,x+8,y+8,fill=colors[k],tags=(tag,));canvas.create_text(x,y+17,text=n,fill='#dddddd',tags=(tag,));canvas.tag_bind(tag,'<Button-1>',lambda e,n=n:status.set(n+' — '+g['labels'][n]))
            canvas.configure(scrollregion=canvas.bbox('all') or (0,0,1,1));status.set(f"{g['version']} | +{len(g['diff']['add'])} / -{len(g['diff']['remove'])} | {len(g['missing'])} IDs ausentes | {len(g['edges'])} ligações observadas")
        except Exception as e:status.set(str(e))
    app.buttons(f,[('Desenhar',draw),('Zoom +',lambda:(canvas.scale('all',0,0,1.2,1.2),canvas.configure(scrollregion=canvas.bbox('all')))),('Zoom -',lambda:(canvas.scale('all',0,0,.8,.8),canvas.configure(scrollregion=canvas.bbox('all'))))]);status.set('Verde: adicionar; vermelho: remover; dourado: manter. Clique no nó para nome.')


def open_filter(app):
    w,f=panel(app,'Loot Filter — destaques seguros');game=json.loads(app.current)[0];app.label(f, f'{game}: nomes exatos, uma base por linha. Apenas Show; exporta arquivo novo. Confira a sintaxe e nomes no jogo.')
    bases=app.text(f,4);r=ttk.Frame(f);r.pack(fill='x');level=tk.StringVar(value='0');ttk.Label(r,text='Item level mínimo (0 = sem limite)').pack(side='left');ttk.Entry(r,textvariable=level,width=6).pack(side='left');original=[''];status=tk.StringVar();ttk.Label(f,textvariable=status).pack(anchor='w')
    def load():
        p=filedialog.askopenfilename(filetypes=[('Filtro','*.filter')],parent=w)
        if p:
            try:
                if Path(p).stat().st_size>2_000_000:raise ValueError('Arquivo muito grande')
                original[0]=Path(p).read_text(encoding='utf-8-sig');status.set('Filtro original carregado; será preservado após os destaques.')
            except Exception as e:status.set(str(e))
    def generate():return st.generate_filter(app.get(bases),level.get(),original[0])
    def save():
        try:
            data=generate();p=filedialog.asksaveasfilename(parent=w,defaultextension='.filter',filetypes=[('Filtro','*.filter')]);
            if p:st.export_filter(p,data);status.set('Novo arquivo salvo. Ative e valide manualmente no jogo.')
        except Exception as e:status.set(str(e))
    app.buttons(f,[('Importar filtro',load),('Gerar prévia',lambda:safe(app,out,generate)),('Exportar novo',save)]);out=app.text(f,12)


def open_rewards(app):
    w,f=panel(app,'Comparador de recompensas / risco');app.label(f,'Uma opção por linha: nome; custo; valor líquido se sucesso; chance %. Falha = retorno zero. Mesma unidade em todas as linhas. Modelo genérico, não regras específicas de Ritual/Expedition.');raw=app.text(f,7);r=ttk.Frame(f);r.pack(fill='x');budget=tk.StringVar(value='10');unit=tk.StringVar(value='Divine');ttk.Label(r,text='Orçamento').pack(side='left');ttk.Entry(r,textvariable=budget,width=10).pack(side='left');ttk.Entry(r,textvariable=unit,width=12).pack(side='left')
    def report():
        rows=st.reward_rank(app.get(raw),budget.get());return '\n'.join(f"{x['name']} | ganho médio {x['net']:+.3g} {unit.get()} | risco {x['risk']:.1%} | custo {x['cost']:g}" for x in rows) or 'Nenhuma opção dentro do orçamento.'
    app.buttons(f,[('Comparar',lambda:safe(app,out,report))]);out=app.text(f,10)


def add_suite(app):
    open_variants=action("build_variants_ui","open_variants")
    app.buttons(app.tabs["intel"],[("Variantes PoB",lambda:open_variants(app))])
    open_target=action("craft_target_ui","open_target")
    for tab in ("intel","craft","items"):
        app.buttons(app.tabs[tab],[("Craft por objetivo PoB",lambda:open_target(app))])
    app.buttons(app.tabs["home"],[("Web Lab (offline)",lambda:app.open(Path(__file__).with_name("Wraeclast_Web.html").as_uri()))]);
    app.buttons(app.tabs["intel"],[("Build Lab / feed",lambda:open_experimental(app))]);app.buttons(app.tabs["atlas"],[("Mechanics Lab",lambda:open_mechanics(app)),("Planejar recursos",lambda:open_resources(app)),("Recursos + mercado",lambda:open_mechanics_market(app))])
    app.buttons(app.tabs['home'],[('Advisor unificado',lambda:open_unified(app)),('Advisor local',lambda:open_advisor(app)),('Roleta local',lambda:open_library(app)),('Loot Filter',lambda:open_filter(app)),('Recompensas',lambda:open_rewards(app))]);app.buttons(app.tabs['intel'],[('Build Doctor',lambda:open_advisor(app)),('Roleta local',lambda:open_library(app)),('Build Planner',lambda:open_planner(app)),('Upgrade + mercado',lambda:open_upgrade_market(app))]);app.buttons(app.tabs['intel'],[('Mana / Spirit / Sockets',lambda:open_utilities(app)),('Exportar resumo Web',lambda:export_web(app))]);app.buttons(app.tabs['leveling'],[('Grafo de estágios',lambda:open_tree(app)),('Planejar progressão',lambda:open_progression(app))]);app.buttons(app.tabs['regex'],[('Loot Filter seguro',lambda:open_filter(app))]);app.buttons(app.tabs['atlas'],[('Comparar recompensas',lambda:open_rewards(app)),('Recompensas + mercado',lambda:open_reward_market(app))]);app.buttons(app.tabs['market'],[('Custo de currencies',lambda:open_basket(app))]);app.buttons(app.tabs['companion'],[('Modo leve',lambda:low_resource(app)),('Advisor local',lambda:open_advisor(app))])


def open_basket(app):
    w,f=panel(app,'Economia — custo de currencies');scope=app.current;game,league,_=json.loads(scope)
    app.label(f,'Uma linha: nome; quantidade (Currency), ou categoria; nome; quantidade (ex.: Essences; nome exato; 3). Cotações recentes de uma fonte/unidade; categorias coletadas com até 5 min de diferença. Não inclui preço de raros.')
    raw=app.text(f,8)
    def report():
        if scope!=app.current:raise ValueError('Perfil mudou; reabra')
        q={}
        for line in app.get(raw).splitlines():
            if not line.strip():continue
            parts=line.split(';')
            if len(parts)==2:category='Currency';name,amount=parts
            elif len(parts)==3:category,name,amount=parts;category=category.strip()
            else:raise ValueError('Use nome; quantidade ou categoria; nome; quantidade')
            name=lc.short(name);key=(category,name)
            if any(category==c and name.casefold()==n.casefold() for c,n in q):raise ValueError('Material repetido')
            q[key]=lc.number(amount)
        x=mq.material_basket(app.market_history,game,league,q,mq.configured_source(app));return '\n'.join([f'{c} / {n}: {a:g} × {p:g} = {v:g} {x["unit"]}' for c,n,a,p,v in x['rows']]+[f'Total estimado: {x["total"]:g} {x["unit"]}',f'Fonte {x["source"]}; coletas entre {time.strftime("%d/%m %H:%M:%S",time.localtime(x["oldest"]))} e {time.strftime("%d/%m %H:%M:%S",time.localtime(x["latest"]))}', 'Estimativa entre coletas; não inclui base, revenda, taxas ou garantia de execução.'])
    app.buttons(f,[('Calcular',lambda:safe(app,out,report)),('Copiar',lambda:app.copy(app.get(out)))]);out=app.text(f,10)


def low_resource(app):
    opts=app.db.get('datahub',{});opts=opts if isinstance(opts,dict) else {};opts['auto']=False;opts['auto_market']=False;app.db['datahub']=opts;app.henabled.set(False);app.hmarketauto.set(False);app.haccount_auto.set(False);app.logwatch=False;app.compact();app.apply_preferences({**app.preferences,'mode':'Econômico'});app.status.set('Modo leve: futuras sincronizações e monitor local pausados; tarefas já iniciadas podem terminar. Sincronização manual disponível no Data Hub.')


def open_progression(app):
    w,f=panel(app,'Progressão topológica — estágios PoB');scope=app.current;raw=app.raw_pob
    try:specs=pg.stages(raw)
    except Exception:specs=[]
    app.label(f,'Sugere somente a ordem de nós do estágio final importado, sem inventar passivas. Não valida pontos, nível, ascendência, masteries ou regras especiais. Confira no PoB.')
    values=[f'{i}: {x["title"]}' for i,x in enumerate(specs)];a=tk.StringVar(value=values[0] if values else '');b=tk.StringVar(value=values[-1] if values else '')
    for label,v in [('Inicial',a),('Final',b)]:
        ttk.Label(f,text=label).pack(anchor='w');ttk.Combobox(f,textvariable=v,values=values,state='readonly').pack(fill='x')
    r=ttk.Frame(f);r.pack(fill='x');chunk=tk.StringVar(value='10');priority=tk.StringVar();ttk.Label(r,text='Nós por bloco').pack(side='left');ttk.Entry(r,textvariable=chunk,width=5).pack(side='left');ttk.Label(r,text='IDs prioritários, separados por vírgula').pack(side='left');ttk.Entry(r,textvariable=priority).pack(side='left',fill='x',expand=True)
    confirmed=tk.BooleanVar();ttk.Checkbutton(f,text='Conferi jogo/patch e que os estágios contêm alocações comuns',variable=confirmed).pack(anchor='w')
    def report():
        if scope!=app.current or raw!=app.raw_pob:raise ValueError('Perfil/build mudou; reabra')
        if not confirmed.get():raise ValueError('Confirme versão e regras manualmente')
        v=app.hcache.read(dh.catalog(json.loads(scope)[0])['tree'])
        if not v:raise ValueError('Sem árvore em cache')
        x=pp.plan(raw,int(a.get().split(':')[0]),int(b.get().split(':')[0]),v['data'],int(chunk.get()),[n.strip() for n in priority.get().split(',') if n.strip()]);return '\n'.join([f'Versão declarada {x["version"]} | {x["start"]} → {x["target"]} nós | não equivale a pontos de habilidade']+[f'Bloco {i+1}: '+ ' → '.join(n+' '+name for n,name in block) for i,block in enumerate(x['blocks'])])
    app.buttons(f,[('Planejar',lambda:safe(app,out,report)),('Copiar',lambda:app.copy(app.get(out)))]);out=app.text(f,14);return w
