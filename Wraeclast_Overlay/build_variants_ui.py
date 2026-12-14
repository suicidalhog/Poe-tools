"""Generate experimental candidates from explicitly selected sets of the active PoB."""
import json,tkinter as tk
import queue,threading,time,shutil
import batch_engine,brain_bridge
from tkinter import ttk,filedialog,messagebox,simpledialog
from pathlib import Path
import build_variants as bv
import build_mix as bm
import build_external as be
import build_mix_cost as bmc
import build_templates as bt
import gem_planner as gp
import passive_expansion as pe
import tree_source as ts
import build_composition as bc
from build_requirements_ui import open_requirements
from build_upgrade_ui import open_upgrades
from offer_session import session
import intelligence as bi
from engine import MAX_XML


def open_variants(app,initial_rows=None):
    w=tk.Toplevel(app.r);w.title('Build Engineering — variantes PoB');w.geometry('820x690');f=ttk.Frame(w,padding=10);f.pack(fill='both',expand=True)
    scope=app.current;game,league,_=json.loads(scope);raw=app.raw_pob;rows=[]
    app.label(f,'Selecione conjuntos existentes. Combinações experimentais sem DPS/EHP, custos ou viabilidade verificados. O PoB ativo não é alterado.')
    try:info=bv.inspect(raw)
    except Exception as e:app.label(f,'Não concluído: '+str(e));return w
    banks={k:[] for k in ('equipment','support','tree')}
    def remember(new,dimensions=('equipment',)):
        extracted=bc.collect(raw,new)
        for k,opts in extracted.items():
            if k in dimensions and opts:banks[k]=opts[:11]
    boxes=[];r=ttk.Frame(f);r.pack(fill='x')
    for col,(key,title) in enumerate((('items','Equipamentos'),('skills','Gemas'),('trees','Árvores (mesmo patch)'))):
        p=ttk.Frame(r);p.grid(row=0,column=col,sticky='nsew',padx=4);r.columnconfigure(col,weight=1);ttk.Label(p,text=title).pack(anchor='w');l=tk.Listbox(p,selectmode='multiple',exportselection=False,height=6);l.pack(fill='x');boxes.append(l)
        for i,v in enumerate(info[key]):
            l.insert('end',v['title']+(' (ativo)' if v['active'] else ''))
            if v['active']:l.selection_set(i)
    confirmed=tk.BooleanVar();ttk.Checkbutton(f,text='Conferi que os conjuntos são candidatos; vou revisar requisitos e skill principal no PoB.',variable=confirmed).pack(anchor='w')
    reviewed=tk.BooleanVar();ttk.Checkbutton(f,text='Resultados importados foram recalculados no mesmo motor/cenário.',variable=reviewed).pack(anchor='w')
    out=app.text(f,14)
    def guard():
        if app.current!=scope or bi.snapshot(app.raw_pob)['hash']!=info['hash']:raise ValueError('Build ou perfil mudou; reabra o painel')
    def safe(fn):
        try:guard();app.put(out,fn())
        except Exception as e:app.put(out,'Não concluído: '+str(e))
    def generate():
        if running:raise ValueError('Aguarde o lote atual')
        choices=[[info[k][i]['id'] for i in l.curselection()] for k,l in zip(('items','skills','trees'),boxes)]
        new=bv.generate(raw,choices[0],choices[1],confirmed.get(),tree_ids=choices[2]);rows[:]=new;last_batch.clear();return '\n'.join(f"{i}. {v['name']} | {v['hash'][:12]} | DPS/EHP desconhecidos" for i,v in enumerate(rows,1))
    def mix():
        if running:raise ValueError('Aguarde o lote atual')
        opts=bm.inspect(raw)
        if not opts:raise ValueError('Nenhum slot ou grupo comparável nos conjuntos existentes')
        dialog=tk.Toplevel(w);dialog.title('Combinar slots e grupos');dialog.geometry('720x460');panel=ttk.Frame(dialog,padding=10);panel.pack(fill='both',expand=True)
        app.label(panel,'Selecione alternativas independentes. Inclui a referência original no mesmo lote. Máximo de 12 combinações; não valida requisitos ou sinergias.')
        frame=ttk.Frame(panel);frame.pack(fill='both',expand=True);scroll=ttk.Scrollbar(frame);scroll.pack(side='right',fill='y');box=tk.Listbox(frame,selectmode='multiple',exportselection=False,yscrollcommand=scroll.set);box.pack(fill='both',expand=True);scroll.configure(command=box.yview)
        for opt in opts:box.insert('end',opt['label'])
        consent=tk.BooleanVar(master=dialog);ttk.Checkbutton(panel,text='Conferi alternativas e revisarei os requisitos no motor PoB.',variable=consent).pack(anchor='w')
        def apply():
            try:
                guard()
                if running:raise ValueError('Aguarde o lote atual')
                new=bm.generate(raw,[opts[i]['id'] for i in box.curselection()],consent.get());remember(new);rows[:]=new;last_batch.clear();reviewed.set(False)
                app.put(out,'\n'.join(f"{i}. {v['name']} | DPS/EHP desconhecidos" for i,v in enumerate(rows,1)));dialog.destroy()
            except Exception as e:messagebox.showerror('Não concluído',str(e),parent=dialog)
        ttk.Button(panel,text='Gerar combinações finas',command=apply).pack(anchor='w');return 'Selecione alternativas na nova janela.'
    def external():
        if running:raise ValueError('Aguarde o lote atual')
        path=filedialog.askopenfilename(parent=w,filetypes=[('PoB','*.xml *.txt'),('Todos','*')])
        if not path:return 'Cancelado.'
        with Path(path).open('rb') as fh:data=fh.read(MAX_XML+1)
        if len(data)>MAX_XML:raise ValueError('PoB externo excessivo')
        donor=data.decode('utf-8-sig');opts=be.inspect(raw,donor)
        if not opts:raise ValueError('Nenhum componente externo elegível')
        dialog=tk.Toplevel(w);dialog.title('Componentes de PoB externo');dialog.geometry('700x440');panel=ttk.Frame(dialog,padding=8);panel.pack(fill='both',expand=True)
        app.label(panel,'Selecione até três componentes de um PoB autorizado do mesmo jogo. Classe/ascendência/patch devem coincidir. Configuração e árvore da referência são preservadas; compatibilidade não certificada.')
        box=tk.Listbox(panel,selectmode='multiple',exportselection=False);box.pack(fill='both',expand=True)
        for opt in opts:box.insert('end',opt['label'])
        consent=tk.BooleanVar(master=dialog);ttk.Checkbutton(panel,text='Confirmei origem, jogo e revisão dos componentes.',variable=consent).pack(anchor='w')
        def apply():
            try:
                guard()
                if running:raise ValueError('Aguarde o lote atual')
                new=be.generate(raw,donor,[opts[i]['id'] for i in box.curselection()],consent.get());remember(new);rows[:]=new;last_batch.clear();reviewed.set(False)
                app.put(out,'\n'.join(f"{i}. {v['name']} | DPS/EHP desconhecidos" for i,v in enumerate(rows,1)));dialog.destroy()
            except Exception as e:messagebox.showerror('Não concluído',str(e),parent=dialog)
        ttk.Button(panel,text='Gerar lote externo',command=apply).pack(anchor='w');return 'Selecione componentes na nova janela.'
    def templates():
        if running:raise ValueError('Aguarde o lote atual')
        doc=bt.draft(raw,game,league);opts=bm.inspect(raw)
        dialog=tk.Toplevel(w);dialog.title('Templates de build — receitas explícitas');dialog.geometry('810x690');panel=ttk.Frame(dialog,padding=8);panel.pack(fill='both',expand=True)
        app.label(panel,'Edite até 11 receitas no JSON. Use IDs abaixo; escolha uma árvore compatível ou null. Inclui a referência. Nenhum componente novo é inventado.')
        refs=app.text(panel,7);app.put(refs,'\n'.join(f"{o['id']}: {o['label']}" for o in opts)+'\nÁrvores: '+', '.join(f"{t['id']}: {t['title']}" for t in info['trees']));refs.configure(state='disabled')
        editor=app.text(panel,15);app.put(editor,json.dumps(doc,ensure_ascii=False,indent=2));consent=tk.BooleanVar(master=dialog);ttk.Checkbutton(panel,text='Conferi as receitas; revisarei os requisitos no motor real.',variable=consent).pack(anchor='w')
        def changed(_):
            if editor.edit_modified():editor.edit_modified(False);consent.set(False)
        editor.edit_modified(False);editor.bind('<<Modified>>',changed)
        def apply():
            try:
                guard()
                if running:raise ValueError('Aguarde o lote atual')
                text=app.get(editor)
                if len(text)>64000:raise ValueError('Template excessivo')
                new=bt.generate(raw,json.loads(text),game,league,consent.get());rows[:]=new;last_batch.clear();reviewed.set(False)
                app.put(out,'\n'.join(f"{i}. {v['name']} | DPS/EHP desconhecidos" for i,v in enumerate(rows,1)));dialog.destroy()
            except Exception as e:messagebox.showerror('Não concluído',str(e),parent=dialog)
        app.buttons(panel,[('Gerar receitas',apply),('Copiar template',lambda:app.copy(app.get(editor)))]);return 'Edite as receitas no template.'
    def gems():
        if running:raise ValueError('Aguarde o lote atual')
        group=simpledialog.askinteger('Planejar suportes','Número do grupo ativo (posição no PoB):',parent=w,minvalue=1,maxvalue=100)
        if group is None:return 'Cancelado.'
        doc=gp.draft(raw,group,game,league)
        dialog=tk.Toplevel(w);dialog.title('Gem Intelligence — regras explícitas');dialog.geometry('820x620');panel=ttk.Frame(dialog,padding=8);panel.pack(fill='both',expand=True)
        app.label(panel,'Informe fonte e papéis active/support. allowed_pairs: listas de dois hashes; aprove todos os pares (inclusive suporte-suporte) apenas com evidência. Mantém gema ativa, posição e número de gemas. Não calcula reserva ou sinergia.')
        editor=app.text(panel,20);app.put(editor,json.dumps(doc,ensure_ascii=False,indent=2));consent=tk.BooleanVar(master=dialog);ttk.Checkbutton(panel,text='Confirmei as regras para este grupo e patch; revisarei no motor real.',variable=consent).pack(anchor='w')
        def changed(_):
            if editor.edit_modified():editor.edit_modified(False);consent.set(False)
        editor.edit_modified(False);editor.bind('<<Modified>>',changed)
        def load():
            try:
                path=filedialog.askopenfilename(parent=dialog,filetypes=[('JSON','*.json')]);
                if not path:return
                with Path(path).open('rb') as fh:data=fh.read(2000001)
                if len(data)>2000000:raise ValueError('Regras excessivas')
                app.put(editor,data.decode('utf-8-sig'));consent.set(False)
            except Exception as e:messagebox.showerror('Não concluído',str(e),parent=dialog)
        def apply():
            try:
                guard()
                if running:raise ValueError('Aguarde o lote atual')
                text=app.get(editor)
                if len(text)>2000000:raise ValueError('Regras excessivas')
                new,meta=gp.generate(raw,json.loads(text),game,league,consent.get());remember(new,('support',));rows[:]=new;last_batch.clear();reviewed.set(False)
                app.put(out,f"Pares declarados | {meta['shown']}/{meta['eligible']} variantes | Referência aprovada pelos pares: {meta['reference_pairs_approved']} | Fonte: {meta['source']}\n"+'\n'.join(f"{i}. {v['name']} | DPS/EHP desconhecidos" for i,v in enumerate(rows,1)));dialog.destroy()
            except Exception as e:messagebox.showerror('Não concluído',str(e),parent=dialog)
        app.buttons(panel,[('Gerar suportes',apply),('Copiar regras',lambda:app.copy(app.get(editor))),('Importar regras JSON',load)]);return 'Edite ou importe regras explícitas.'
    def tree_expansion():
        if running:raise ValueError('Aguarde o lote atual')
        doc=pe.draft(raw,game,league)
        dialog=tk.Toplevel(w);dialog.title('Passive Tree — expansão experimental');dialog.geometry('800x640');panel=ttk.Frame(dialog,padding=8);panel.pack(fill='both',expand=True)
        app.label(panel,'Forneça grafo ordinário autorizado, raiz de classe, metas em ordem de prioridade e 1–40 pontos livres. IDs em strings. Sem maestrias, ascendência, joias ou URL; não remove nós. Confira no PoB.')
        editor=app.text(panel,20);app.put(editor,json.dumps(doc,ensure_ascii=False,indent=2));consent=tk.BooleanVar(master=dialog);ttk.Checkbutton(panel,text='Confirmei raiz, nós ordinários, conectividade e pontos livres.',variable=consent).pack(anchor='w')
        def changed(_):
            if editor.edit_modified():editor.edit_modified(False);consent.set(False)
        editor.edit_modified(False);editor.bind('<<Modified>>',changed)
        def load():
            try:
                path=filedialog.askopenfilename(parent=dialog,filetypes=[('JSON','*.json')]);
                if not path:return
                with Path(path).open('rb') as fh:data=fh.read(2000001)
                if len(data)>2000000:raise ValueError('Grafo excessivo')
                app.put(editor,data.decode('utf-8-sig'));consent.set(False)
            except Exception as e:messagebox.showerror('Não concluído',str(e),parent=dialog)
        def apply():
            try:
                guard()
                if running:raise ValueError('Aguarde o lote atual')
                text=app.get(editor)
                if len(text)>2000000:raise ValueError('Grafo excessivo')
                new,meta=pe.generate(raw,json.loads(text),game,league,consent.get());remember(new,('tree',));rows[:]=new;last_batch.clear();reviewed.set(False)
                app.put(out,f"Expansão por grafo declarado | {meta['shown']} variantes | Teto +{meta['budget']} pontos | Metas isoladas fora do alcance: {', '.join(meta['excluded_single_targets']) or 'nenhuma'} | Fonte: {meta['source']}\n"+'\n'.join(f"{i}. {v['name']} | DPS/EHP desconhecidos" for i,v in enumerate(rows,1)));dialog.destroy()
            except Exception as e:messagebox.showerror('Não concluído',str(e),parent=dialog)
        def source_import():
            try:
                guard()
                path=filedialog.askopenfilename(parent=dialog,filetypes=[('Pacote de árvore JSON','*.json')])
                if not path:return
                package=ts.read(path);data=ts.validate(package,game,info['patch']);roots,_,_=ts.graph(data)
                root=simpledialog.askstring('Raiz de classe','Confirme o ID da raiz de sua classe:\n'+', '.join(f'{k}: {v}' for k,v in sorted(roots.items())),parent=dialog)
                if not root:return
                if not messagebox.askyesno('Fonte declarada',f"Confirme origem, commit {package['revision']} e correspondência com patch {package['patch']}, raiz e ausência de estados especiais. Hash não prova autoria.",parent=dialog):return
                guard();new=ts.draft(raw,package,game,league,root.strip(),True)
                app.put(editor,json.dumps(new,ensure_ascii=False,separators=(',',':')));consent.set(False)
            except Exception as e:messagebox.showerror('Não concluído',str(e),parent=dialog)
        app.buttons(panel,[('Gerar expansões',apply),('Copiar grafo',lambda:app.copy(app.get(editor))),('Importar grafo JSON',load),('Importar export GGG…',source_import)]);return 'Edite ou importe o grafo explícito.'
    def composition():
        if running:raise ValueError('Aguarde o lote atual')
        choices={'equipment':banks['equipment']+bc.ordinary_items(raw),'support':list(banks['support']),'tree':list(banks['tree'])}
        if sum(bool(v) for v in choices.values())<2:raise ValueError('Gere suportes e/ou expansões nesta janela primeiro; equipamentos podem vir de conjuntos ou do gerador de itens.')
        dialog=tk.Toplevel(w);dialog.title('Composição de build — cenários conjuntos');dialog.geometry('800x520');panel=ttk.Frame(dialog,padding=8);panel.pack(fill='both',expand=True)
        app.label(panel,'Escolha até um componente de cada dimensão (pelo menos duas). Gera referência, alterações isoladas, pares e combinação completa. Nenhuma compatibilidade conjunta é certificada. Use o motor real, requisitos e orçamento depois.')
        boxes=[]
        for key,label in [('equipment','Equipamento'),('support','Suportes planejados'),('tree','Expansão passiva')]:
            ttk.Label(panel,text=label).pack(anchor='w');box=tk.Listbox(panel,selectmode='browse',exportselection=False,height=4);box.pack(fill='x');box.insert('end','(não alterar)');box.selection_set(0)
            for o in choices[key]:box.insert('end',o['label'])
            boxes.append((key,box))
        consent=tk.BooleanVar(master=dialog);ttk.Checkbutton(panel,text='Conferi a seleção e revisarei a compatibilidade conjunta no PoB.',variable=consent).pack(anchor='w')
        def apply():
            try:
                guard()
                if running:raise ValueError('Aguarde o lote atual')
                selected=[choices[k][b.curselection()[0]-1] for k,b in boxes if b.curselection() and b.curselection()[0]>0]
                new=bc.compose(raw,selected,consent.get());rows[:]=new;last_batch.clear();reviewed.set(False)
                app.put(out,f'COMPOSIÇÃO EXPERIMENTAL | {len(rows)-1} variantes + referência | métricas, requisitos e custos não certificados.\n'+'\n'.join(f"{i}. {v['name']} | DPS/EHP desconhecidos" for i,v in enumerate(rows,1)));dialog.destroy()
            except Exception as e:messagebox.showerror('Não concluído',str(e),parent=dialog)
        ttk.Button(panel,text='Gerar cenários conjuntos',command=apply).pack(anchor='w');return 'Selecione os componentes da composição.'
    def requirements():
        if not rows:open_requirements(app);return 'Checklist da build ativa aberto.'
        label='0 = build ativa\n'+'\n'.join(f"{i}. {r['name']}" for i,r in enumerate(rows,1))
        value=simpledialog.askinteger('Checklist por candidato',label,parent=w,minvalue=0,maxvalue=len(rows))
        if value is None:return 'Cancelado.'
        guard();open_requirements(app,raw if value==0 else rows[value-1]['raw_pob']);return 'Checklist aberto; confirme os dados de cada cenário.'
    def upgrades():
        if running or not rows:raise ValueError('Gere candidatos e aguarde o lote atual')
        open_upgrades(app,raw,rows,last_batch);return 'Checklist comparativo aberto.'
    def save():
        if not rows:raise ValueError('Gere variantes primeiro')
        if not messagebox.askyesno('Variantes experimentais','Adicionar à biblioteca da roleta sem métricas nem garantia de compatibilidade?',parent=w):return 'Cancelado.'
        profiles=app.db['profiles'];new=bv.library(profiles,game,league,rows);profiles.update(new)
        if not app.save():
            for k in new:profiles.pop(k,None)
            raise ValueError('Falha ao salvar; alterações revertidas')
        return f'{len(new)} variantes adicionadas à roleta; nomes Experimental, sem métricas salvas.'
    def export():
        if not rows:raise ValueError('Gere variantes primeiro')
        p=filedialog.asksaveasfilename(parent=w,defaultextension='.zip',filetypes=[('ZIP','*.zip')]);
        if not p:return 'Cancelado.'
        bv.export_batch(p,game,league,rows);return 'Lote XML exportado para avaliação externa. Contém o PoB; compartilhe apenas se desejar.'
    def results():
        if not rows:raise ValueError('Gere variantes primeiro')
        paths=filedialog.askopenfilenames(parent=w,filetypes=[('PoB','*.xml *.txt'),('Todos','*')]);
        if not paths:return 'Cancelado.'
        if len(paths)>bv.MAX_VARIANTS:raise ValueError('Máximo de 12 arquivos')
        texts=[];total=0
        for p in paths:
            with Path(p).open('rb') as fh:data=fh.read(MAX_XML+1)
            total+=len(data)
            if len(data)>MAX_XML or total>bv.MAX_BYTES:raise ValueError('Lote excessivo')
            texts.append(data.decode('utf-8-sig'))
        v=bv.compare_returned(rows,texts,reviewed.get());return '\n'.join([f"Métricas salvas revisadas pelo usuário; não certificadas. Pendentes: {v['pending']}"]+[f"{x['name']} | DPS {x['dps']:g} | EHP {x['ehp']:g} | {'Pareto' if x['pareto'] else 'Dominada'}" for x in v['results']]+v['rejected'])
    cancel=threading.Event();running=False;last_batch={}
    def batch():
        nonlocal running
        try:
            guard()
            if not rows or app.job or running:raise ValueError('Gere variantes e aguarde a CLI atual')
            if not reviewed.get():raise ValueError('Confirme cenário e motor comparáveis antes do lote')
            if game=='PoE 2':exe=brain_bridge.discover(app.brainpath.get() or None)
            else:exe=shutil.which('pob')
            if not exe:raise ValueError('CLI local não instalada')
            exe=str(Path(exe).resolve())
            if not messagebox.askyesno('CLI local','Executar CLI confiável em série? Pode criar cache próprio; não altera o PoB ativo. Contrato e JSON não certificam cálculos.',parent=w):return
            app.workers.require()
            app.job=True;running=True;cancel.clear();last_batch.clear();q=queue.Queue();snapshot=list(rows)
            app.put(out,'Avaliando lote local. Use Cancelar lote para interromper.')
            def worker():
                try:
                    import tempfile
                    with tempfile.TemporaryDirectory(prefix='wr_batch_cli_') as d:
                        run=batch_engine.runner([exe],d,cancel,app.stop,time.monotonic()+240)
                        q.put((True,batch_engine.evaluate(game,snapshot,run,True)))
                except Exception as e:q.put((False,str(e)))
            def poll():
                nonlocal running
                try:ok,value=q.get_nowait()
                except queue.Empty:
                    if not w.winfo_exists():cancel.set()
                    app.r.after(100,poll);return
                app.job=False;running=False
                if not w.winfo_exists():return
                try:
                    guard()
                    if not ok:raise ValueError(value)
                    last_batch.clear();last_batch.update(value)
                    delta=bm.deltas(value,snapshot)
                    app.put(out,'\n'.join([f"CLI local; sem certificação semântica. Pendentes: {value['pending']}"]+[f"{r['name']} | DPS {r['dps']:g} | EHP {r['ehp']:g} | {('Pareto' if r['pareto'] else 'Dominada') if r['pareto'] is not None else 'Lote incompleto'}"+(f" | Δ DPS {delta[r['fingerprint']][0]:+.1f}% / EHP {delta[r['fingerprint']][1]:+.1f}% vs referência" if r['fingerprint'] in delta else '') for r in value['results']]+value['errors']))
                except Exception as e:app.put(out,'Não concluído: '+str(e))
            try:app.workers.start('CLI: lote de builds',worker)
            except Exception:app.job=False;running=False;raise
            app.r.after(100,poll)
        except Exception as e:app.put(out,'Não concluído: '+str(e))
    def gear_cost():
        if running or not rows:raise ValueError('Gere variantes e aguarde o lote atual')
        collection=session(app).imported(scope,game,league)
        if not messagebox.askyesno('Custo incremental de equipamentos','Confirme origem e textos completos da coleta. Considerar compra dos equipamentos novos/alterados, mantendo os demais? Não inclui gemas nem custo total da build.',parent=w):return 'Cancelado.'
        guard()
        if session(app).imported(scope,game,league)!=collection:raise ValueError('Coleta alterada; reabra a análise')
        return bmc.report(bmc.estimate(raw,rows,collection,game,league,True))
    def rank_budget():
        if running or not last_batch.get('complete'):raise ValueError('Conclua primeiro o lote CLI completo')
        labels=last_batch['results'];costs={}
        unit=simpledialog.askstring('Custos totais estimados','Moeda única (ex.: Divine), mesma liga e cenário:',parent=w)
        if unit is None:return 'Cancelado.'
        budget=simpledialog.askstring('Orçamento','Orçamento total nesta moeda:',parent=w)
        if budget is None:return 'Cancelado.'
        for r in labels:
            v=simpledialog.askstring('Custo manual por candidato',r['name']+'\nCusto TOTAL estimado (não só um upgrade), na mesma moeda:',parent=w)
            if v is None:return 'Cancelado.'
            costs[r['fingerprint']]=v
        if not messagebox.askyesno('Custos estimados','Confirma custos totais comparáveis? Não são cotações automáticas nem garantias de compra.',parent=w):return 'Cancelado.'
        result=batch_engine.rank_budget(last_batch,rows,costs,unit,budget,True)
        return '\n'.join(['Fronteira custo/DPS/EHP — custos manuais; CLI não certificada.',f"Dentro do orçamento: {len(result['rows'])}/{len(rows)} | {result['unit']}"]+[f"{r['name']} | {r['cost']:g} {result['unit']} | DPS {r['dps']:g} | EHP {r['ehp']:g} | {'Pareto' if r['pareto'] else 'Dominada'}" for r in result['rows']])
    def close():cancel.set();w.destroy()
    w.protocol('WM_DELETE_WINDOW',close)
    app.buttons(f,[('Avaliar lote CLI',batch),('Cancelar lote',cancel.set),('Otimizar orçamento',lambda:safe(rank_budget)),('Custo dos equipamentos',lambda:safe(gear_cost))])
    app.buttons(f,[('Gerar variantes',lambda:safe(generate)),('Combinar slots e gemas',lambda:safe(mix)),('Salvar na roleta',lambda:safe(save)),('Exportar lote XML',lambda:safe(export)),('Comparar retornos PoB',lambda:safe(results))]);app.buttons(f,[('Templates de build',lambda:safe(templates)),('PoB externo…',lambda:safe(external)),('Requisitos / recursos',lambda:safe(requirements)),('Upgrades por déficits',lambda:safe(upgrades))])
    app.buttons(f,[('Planejar suportes…',lambda:safe(gems)),('Expandir árvore…',lambda:safe(tree_expansion)),('Compor build…',lambda:safe(composition)),('Interações CLI',lambda:safe(lambda:bc.interaction_report(rows,last_batch)))])
    if initial_rows is not None:
        if not isinstance(initial_rows,list) or not 2<=len(initial_rows)<=bv.MAX_VARIANTS or sum(v.get('is_baseline') is True for v in initial_rows)!=1 or any(v.get('base_hash')!=info['hash'] or v.get('fingerprint')!=bv.fingerprint(v['raw_pob']) or v.get('status')!='EXPERIMENTAL_UNVALIDATED' for v in initial_rows):
            app.put(out,'Lote experimental incompatível com a build atual.')
        else:
            remember(initial_rows);rows[:]=initial_rows;app.put(out,'\n'.join(f"{i}. {v['name']} | DPS/EHP desconhecidos" for i,v in enumerate(rows,1)))
    return w
