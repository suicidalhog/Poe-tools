"""A playful native entry point, with an explicit handoff to the active profile."""
import json, tkinter as tk
from tkinter import ttk, messagebox, filedialog
from pathlib import Path
import webbrowser
from urllib.parse import quote
from engine import MAX_XML
import build_roulette as br
import performance as perf


def activate(app,scope,selected,raw=None):
    if app.current!=scope:raise ValueError('Perfil mudou; reabra a roleta')
    if app.job or app.storage_warning:raise ValueError('Motor ocupado ou armazenamento bloqueado')
    if not app.save():raise ValueError('Não foi possível salvar o perfil atual')
    profiles=app.db['profiles']; key,p=br.prepare_profile(profiles,scope,selected,raw)
    previous=(app.game.get(),app.league.get(),app.char.get()); profiles[key]=p
    g,l,c=json.loads(key);app.game.set(g);app.league.set(l);app.char.set(c)
    try:
        saved=app.switch()
    except Exception:
        if app.current!=key:
            profiles.pop(key,None);app.game.set(previous[0]);app.league.set(previous[1]);app.char.set(previous[2])
        raise
    if app.current!=key:
        profiles.pop(key,None);app.game.set(previous[0]);app.league.set(previous[1]);app.char.set(previous[2]);app.save()
        raise ValueError('Troca de perfil cancelada ou bloqueada')
    if not saved:raise ValueError('Perfil ativado em memória, mas não salvo; corrija armazenamento e salve antes de sair')
    app.go('intel');app.status.set('Roleta: build ativa no Build Intelligence, Itens/PoB e Leveling. Métricas salvas, não recalculadas.')
    return key


def open_roulette(app):
    scope=app.current;game,league,_=json.loads(scope)
    w=tk.Toplevel(app.r);w.title('Roleta de builds — escolha seu destino');w.geometry(f'760x{min(730, max(560,w.winfo_screenheight()-90))}');w.minsize(560,440)
    f=ttk.Frame(w,padding=12);f.pack(fill='both',expand=True)
    app.label(f,f'{game} / {league} • Deixe a sorte escolher sua próxima build!')
    mode=tk.StringVar(value='Biblioteca' if br.candidates(app.db['profiles'],game,league) else 'Ideias')
    r=ttk.Frame(f);r.pack(fill='x')
    for name in ('Biblioteca','Ideias'):ttk.Radiobutton(r,text=name,value=name,variable=mode).pack(side='left')
    app.label(f,'Biblioteca = PoB real importado. Ideias = inspiração não validada; exige PoB antes de ativar. Filtros opcionais.')
    row=ttk.Frame(f);row.pack(fill='x');fields=[]
    for i,label in enumerate(('Classe','Ascendência','Patch árvore','Teto Divine')):
        v=tk.StringVar();fields.append(v);c=ttk.Frame(row);c.grid(row=0,column=i,sticky='ew',padx=2);row.columnconfigure(i,weight=1);ttk.Label(c,text=label).pack(anchor='w');ttk.Entry(c,textvariable=v,width=13).pack(fill='x')
    extras=ttk.Frame(f);extras.pack(fill='x');extra=[]
    for i,label in enumerate(('Excluir classes (;)','Excluir ascendências (;)','DPS salvo mínimo','EHP salvo mínimo')):
        v=tk.StringVar();extra.append(v);c=ttk.Frame(extras);c.grid(row=0,column=i,sticky='ew',padx=2);extras.columnconfigure(i,weight=1);ttk.Label(c,text=label).pack(anchor='w');ttk.Entry(c,textvariable=v,width=13).pack(fill='x')
    options=ttk.Frame(f);options.pack(fill='x');avoid=tk.BooleanVar(value=False);animation=tk.BooleanVar(value=perf.animate(getattr(app,'preferences',{})))
    ttk.Checkbutton(options,text='Evitar builds já aceitas',variable=avoid).pack(side='left');ttk.Checkbutton(options,text='Animação',variable=animation).pack(side='left')
    history=[];selected=[None];last=[None];busy=[False];result=tk.StringVar(value='Pronto para girar!');detail=tk.StringVar(value='')
    canvas=tk.Canvas(f,height=132,bg='#14171c',highlightthickness=0);canvas.pack(fill='x',pady=5)
    def wheel(angle=0):
        canvas.delete('all');cx=max(canvas.winfo_width(),250)/2;colors=('#2e4762','#45695e','#786146','#4c476a','#654554','#344d61')
        for i,color in enumerate(colors):canvas.create_arc(cx-60,5,cx+60,125,start=i*60+angle,extent=60,fill=color,outline='#14171c',width=2)
        canvas.create_oval(cx-13,52,cx+13,78,fill='#d7b675',outline='');canvas.create_polygon(cx-8,2,cx+8,2,cx,18,fill='#e6e0d6')
    canvas.bind('<Configure>',lambda e:wheel())
    ttk.Label(f,textvariable=result,font=('Segoe UI',17,'bold'),wraplength=620).pack();ttk.Label(f,textvariable=detail,wraplength=620).pack(pady=4)
    def guard():
        if app.current!=scope:raise ValueError('Perfil mudou; reabra a roleta')
    def eligible():
        guard();a,b,p,c=[x.get() for x in fields];xc,xa,dp,hp=[x.get() for x in extra]
        if mode.get()=='Ideias' and any(v.strip() for v in (p,c,dp,hp)):raise ValueError('Ideias não têm patch, custo ou métricas verificados; limpe esses filtros ou use Biblioteca')
        rows=br.candidates(app.db['profiles'],game,league,a,b,p,c) if mode.get()=='Biblioteca' else br.ideas(game,a,b)
        return br.filter_choices(rows,excluded_classes=xc.split(';'),excluded_asc=xa.split(';'),min_dps=dp,min_ehp=hp,excluded_ids=br.played_ids(app.db['profiles'],game,league) if avoid.get() else ())
    def reveal(chosen):
        selected[0]=chosen;last[0]=chosen['id'];history.append(chosen);del history[:-30];wheel(17);result.set(chosen['name'])
        if chosen['kind']=='idea':detail.set('Ideia experimental. Pesquise guia e importe PoB compatível. Sem preço/DPS verificados.')
        else:detail.set(f"{chosen['clazz']} / {chosen['asc']} • árvore {chosen['patch'] or 'N/D'} • custo manual {chosen['cost'] if chosen['cost'] is not None else 'N/D'} Divine • métricas salvas: {chosen['stats']}")
    def spin():
        if busy[0]:return
        try:
            rows=eligible();chosen=br.shortlist(rows,1,avoid=[r['id'] for r in history[-5:]])[0]
            selected[0]=None;busy[0]=True;result.set('Girando…');detail.set(f'{len(rows)} opção(ões) elegível(is)')
            sig=signature()
            def frame(i=0):
                if not w.winfo_exists():return
                if sig!=signature() or app.current!=scope:
                    busy[0]=False;result.set('Filtros alterados; gire novamente');return
                if animation.get() and not (getattr(app,"gaming",None) and app.gaming.get()) and perf.animate(getattr(app,'preferences',{})) and i<8:wheel(i*48);w.after(65,lambda:frame(i+1));return
                busy[0]=False;reveal(chosen)
            frame()
        except Exception as e:result.set(str(e));selected[0]=None
    def signature():return (mode.get(),tuple(x.get() for x in (*fields,*extra)),avoid.get())
    def invalidate(*_):
        selected[0]=None;result.set('Filtros alterados; gire novamente')
    for v in (mode,*fields,*extra,avoid):v.trace_add('write',invalidate)
    def compare_three():
        try:
            if busy[0]:raise ValueError('Aguarde o sorteio')
            rows=br.shortlist(eligible(),3,avoid=[r['id'] for r in history[-5:]])
            pick=tk.Toplevel(w);pick.title('Escolha entre as alternativas');body=ttk.Frame(pick,padding=10);body.pack(fill='both',expand=True)
            for r in rows:
                desc=r['name']+' | '+r['clazz']+' / '+r['asc']
                if r['kind']=='snapshot':desc+=f" | custo manual: {r['cost']} Div | métricas salvas: {r['stats']}"
                else:desc+=' | inspiração sem validação'
                ttk.Label(body,text=desc,wraplength=650).pack(anchor='w');ttk.Button(body,text='Selecionar '+r['name'][:50],command=lambda r=r:(reveal(r),pick.destroy())).pack(anchor='w')
            pick.transient(w);pick.grab_set()
        except Exception as e:detail.set(str(e))
    def lock_selected():
        s=selected[0]
        if not s:detail.set('Gire primeiro');return
        fields[0].set(s['clazz']);fields[1].set(s['asc']);detail.set('Classe e ascendência travadas. Gire novamente para escolher outra build elegível.')
    def show_history():
        h=tk.Toplevel(w);h.title('Histórico de sorteios desta janela');t=tk.Text(h,width=65,height=12);t.pack(fill='both',expand=True);t.insert('1.0','\n'.join(r['name'] for r in reversed(history)) or 'Nenhum sorteio nesta sessão.');t.configure(state='disabled')
    def accept(raw=None):
        try:
            guard();s=selected[0]
            if not s or busy[0]:raise ValueError('Gire primeiro e aguarde o resultado')
            if not any(r['id']==s['id'] for r in eligible()):raise ValueError('Build não atende mais aos filtros; gire novamente')
            if not messagebox.askyesno('Ativar build','Confirme jogo, liga e versão do PoB. Criar um novo perfil sem substituir o atual e abrir Build Intelligence?',parent=w):return
            activate(app,scope,s,raw);w.destroy()
        except Exception as e:detail.set(str(e))
    def import_idea(file=False):
        try:
            if not selected[0] or selected[0]['kind']!='idea':raise ValueError('Gire uma ideia primeiro')
            if file:
                p=filedialog.askopenfilename(parent=w,filetypes=[('PoB XML','*.xml')]);
                if not p:return
                if Path(p).stat().st_size>MAX_XML:raise ValueError('Arquivo excessivo')
                raw=Path(p).read_text(encoding='utf-8-sig')
            else:raw=app.r.clipboard_get()
            accept(raw)
        except Exception as e:detail.set(str(e))
    def add_library():
        try:
            guard()
            paths=filedialog.askopenfilenames(parent=w,filetypes=[('PoB XML ou texto','*.xml *.txt'),('Todos','*.*')])
            if not paths:return
            if busy[0]:raise ValueError('Aguarde o sorteio terminar')
            if len(paths)>50:raise ValueError('Selecione até 50 arquivos')
            if not messagebox.askyesno('Biblioteca',f'Confirme que estes PoBs pertencem a {game} / {league}. Importar sem alterar sua build ativa?',parent=w):return
            entries=[];total=0;failed=[]
            for name in paths:
                path=Path(name)
                try:
                    if total>=24*1024*1024:raise ValueError('Limite de lote atingido')
                    with path.open('rb') as stream:content=stream.read(min(MAX_XML,24*1024*1024-total)+1)
                    total+=len(content)
                    if len(content)>MAX_XML or total>24*1024*1024:raise ValueError('Arquivo ou lote excessivo')
                    entries.append((path.stem,content.decode('utf-8-sig')))
                except (OSError,ValueError) as exc:failed.append(path.name+': '+type(exc).__name__)
            profiles=app.db['profiles'];new,errors=br.import_library(profiles,game,league,entries)
            profiles.update(new)
            if not app.save():
                for key in new:profiles.pop(key,None)
                raise ValueError('Falha ao salvar; importação revertida')
            mode.set('Biblioteca');selected[0]=None;last[0]=None;result.set(f'{len(new)} novas builds na biblioteca')
            detail.set(f'{len(errors)+len(failed)} arquivos rejeitados; duplicatas ignoradas. Gire para escolher.')
            if errors or failed:messagebox.showwarning('Arquivos rejeitados','\n'.join(failed+[a+': '+b for a,b in errors])[:2500],parent=w)
        except Exception as e:detail.set(str(e))
    def search():
        s=selected[0]
        if not s:detail.set('Gire primeiro');return
        webbrowser.open('https://www.google.com/search?q='+quote(f'{game} {league} {s["name"]} build guide Path of Building'))
    app.buttons(f,[('Girar roleta',spin),('Usar build sorteada',accept),('Pesquisar guia',search),('Importar vários PoBs',add_library)])
    app.buttons(f,[('Comparar 3 opções',compare_three),('Travar classe/ascendência',lock_selected),('Histórico da sessão',show_history)])
    app.buttons(f,[('Ideia: importar XML',lambda:import_idea(True)),('Ideia: colar código PoB',import_idea),('Roleta original (web)',lambda:app.open((Path(__file__).parent/'Roulette.html').as_uri()))])
    return w
