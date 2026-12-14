"""One explicit checklist per candidate, with scoped optional imported pricing."""
import copy,json,tkinter as tk,time
from pathlib import Path
from tkinter import ttk,messagebox,filedialog,simpledialog
import build_upgrade as bu
import build_data as bd
import build_requirements as req
import build_variants as bv
from offer_session import session


def open_upgrades(app,raw,rows,batch=None):
    scope=app.current;game,league,_=json.loads(scope);rows=list(rows);batch=copy.deepcopy(batch);source=bv.fingerprint(raw)
    w=tk.Toplevel(app.r);w.title('Upgrades por déficits — comparação');w.geometry('900x760');f=ttk.Frame(w,padding=8);f.pack(fill='both',expand=True)
    record=getattr(app,'requirements_record',None);baseline=record['document'] if req.current(record,scope,raw) is not None else None
    try:doc=bu.draft(raw,rows,game,league,baseline)
    except Exception as e:app.label(f,'Não concluído: '+str(e));return w
    app.label(f,'Preencha atributos finais e reservas de CADA candidato. Requisitos idênticos conhecidos são reutilizados; não transfere atributos finais. Mesmo nível e mínimos livres. Orçamento somente de equipamentos alterados.')
    labels=app.text(f,5);app.put(labels,'\n'.join(f"{r['name']}: {r['fingerprint']}" for r in rows)+'\nReferência: '+source);labels.configure(state='disabled')
    edit=app.text(f,14);app.put(edit,json.dumps(doc,indent=2,ensure_ascii=False));out=app.text(f,9)
    bar=ttk.Frame(f);bar.pack(fill='x');budget=tk.StringVar(value='10');unit=tk.StringVar(value='Divine');price=tk.BooleanVar();consent=tk.BooleanVar()
    for label,v in [('Orçamento',budget),('Moeda',unit)]:ttk.Label(bar,text=label).pack(side='left');ttk.Entry(bar,textvariable=v,width=12).pack(side='left')
    ttk.Checkbutton(bar,text='Usar coleta importada autorizada',variable=price).pack(side='left');ttk.Checkbutton(f,text='Conferi todos os cenários finais, nível, mínimos livres e, se usada, a coleta.',variable=consent).pack(anchor='w')
    def guard():
        if app.current!=scope or not app.raw_pob or bv.fingerprint(app.raw_pob)!=source:raise ValueError('Perfil/build mudou; reabra.')
    def run(publish=False):
        try:
            guard();s=app.get(edit)
            if len(s)>2*1024*1024:raise ValueError('Checklist de lote excessivo')
            now=time.time();ss=session(app);snap=ss.imported(scope,game,league,now) if price.get() else None
            result=bu.compare(raw,rows,json.loads(s),game,league,budget.get(),unit.get().strip(),consent.get(),snap,now)
            if publish:app.upgrade_requirements_record=bu.record(scope,raw,result,snap,ss.revision,now)
            app.put(out,bu.report(result)+ ('\nEnviado ao Advisor: snapshot da sessão, orçamento próprio.' if publish else ''))
        except Exception as e:app.put(out,'Não concluído: '+str(e))
    def load_catalog():
        try:
            guard();old=json.loads(app.get(edit));bu.compare(raw,rows,old,game,league,0,'Scenario',True)
            path=filedialog.askopenfilename(parent=w,filetypes=[('JSON','*.json')])
            if not path:return
            with Path(path).open('rb') as f:data=f.read(2*1024*1024+1)
            if len(data)>2*1024*1024:raise ValueError('Catálogo excessivo')
            cat=json.loads(data.decode('utf-8-sig'))
            notice='Confirme origem autorizada e patch. Aplicar ao lote, sem sobrescrever campos?'
            if isinstance(cat,dict) and cat.get('schema_version')==4:notice+=' PoE2: confirme requisitos base aplicáveis a TODOS os candidatos, sem modificadores de requisitos. Suportes e reservas ficam desconhecidos.'
            if not messagebox.askyesno('Catálogo',notice,parent=w):return
            guard();doc=copy.deepcopy(old);doc['baseline'],meta=bd.merge_any(raw,doc['baseline'],cat,game,league,True);filled=meta['filled']
            for row in rows:
                h=row['fingerprint']
                if h==source:continue
                doc['candidates'][h],m=bd.merge_any(row['raw_pob'],doc['candidates'][h],cat,game,league,True);filled+=m['filled']
            app.put(edit,json.dumps(doc,indent=2,ensure_ascii=False));edit.edit_modified(False);consent.set(False);app.put(out,f'{filled} campos preenchidos no lote; revise e confirme novamente.')
        except Exception as e:app.put(out,'Não concluído: '+str(e))
    def import_cli():
        try:
            guard();old=json.loads(app.get(edit));bd.batch_rows(raw,rows,batch,game)
            if not messagebox.askyesno('CLI','Confirme semântica de Str/Dex/Int finais por candidato. Não importa reservas.',parent=w):return
            guard();doc,n=bd.merge_batch(raw,rows,old,batch,game,league,True);app.put(edit,json.dumps(doc,indent=2,ensure_ascii=False));edit.edit_modified(False);consent.set(False);app.put(out,f'{n} atributos preenchidos no lote; revise e confirme.')
        except Exception as e:app.put(out,'Não concluído: '+str(e))
    def rank():
        try:
            guard();doc=json.loads(app.get(edit));bd.batch_rows(raw,rows,batch,game)
            if not consent.get():raise ValueError('Confirme os checklists completos.')
            total_budget=simpledialog.askstring('Teto total','Orçamento TOTAL da build na moeda informada (diferente do teto incremental de equipamentos):',parent=w)
            if total_budget is None:return
            costs={}
            for r in rows:
                value=simpledialog.askstring('Custo total da build',r['name']+' | custo TOTAL na moeda informada (inclua gemas, equipamentos, árvore, taxas; null se desconhecido)',parent=w)
                if value is None:return
                costs[r['fingerprint']]=None if value.strip().lower()=='null' else value
            if not messagebox.askyesno('Ranking conjunto','Confirme os custos totais comparáveis e o teto. Métricas CLI não certificadas.',parent=w):return
            guard();app.put(out,bd.report(bd.rank(raw,rows,doc,batch,costs,game,league,unit.get().strip(),total_budget,consent.get())))
        except Exception as e:app.put(out,'Não concluído: '+str(e))
    def edited(_):
        if edit.edit_modified():edit.edit_modified(False);consent.set(False);app.put(out,'Recalcule após editar.')
    edit.edit_modified(False);edit.bind('<<Modified>>',edited)
    for v in (price,budget,unit):v.trace_add('write',lambda *_:(consent.set(False),app.put(out,'Recalcule após editar.')))
    app.buttons(f,[('Comparar déficits',run),('Enviar comparação ao Advisor',lambda:run(True)),('Copiar JSON',lambda:app.copy(app.get(edit)))])
    app.buttons(f,[('Importar catálogo no lote',load_catalog),('Atributos CLI do lote',import_cli),('Ranking conjunto',rank)])
    return w
