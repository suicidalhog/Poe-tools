"""Explicit scenario editor; audit stays in memory and never edits the PoB."""
import json,tkinter as tk
from tkinter import ttk,filedialog,messagebox
from pathlib import Path
import build_requirements as req
import build_variants as bv
import build_upgrade as bu
import build_data as bd
import engine_metrics as em


def open_requirements(app,raw=None,seed=None,allow_publish=True,context=None):
    scope=app.current;game,league,_=json.loads(scope);active=app.raw_pob;raw=active if raw is None else raw
    w=tk.Toplevel(app.r);w.title('Requisitos e recursos — cenário declarado');w.geometry('820x740');f=ttk.Frame(w,padding=8);f.pack(fill='both',expand=True)
    app.label(f,'Preencha atributos finais, requisitos de cada item/gema e reservas finais por grupo. null = desconhecido; 0 = ausência confirmada. Não calcula atributos nem valida sinergias.')
    try:
        draft=req.draft(raw,game,league) if seed is None else seed;rows,groups=req.components(raw);source=bv.fingerprint(active);is_active=allow_publish and bv.fingerprint(raw)==source
    except Exception as e:app.label(f,'Não concluído: '+str(e));return w
    if context:app.label(f,context)
    labels=app.text(f,6);app.put(labels,'\n'.join(f"{k}: {v['label']}"+(f" | texto: {v['hint']}" if v['hint'] else '') for k,v in rows.items())+'\n'+ '\n'.join(f'Grupo {k}: {v}' for k,v in groups.items()));labels.configure(state='disabled')
    editor=app.text(f,13);app.put(editor,json.dumps(draft,ensure_ascii=False,indent=2));out=app.text(f,8)
    consent=tk.BooleanVar(master=w);ttk.Checkbutton(f,text='Conferi dados do cenário e grupos completos; não são cálculos certificados.',variable=consent).pack(anchor='w')
    def guard():
        if app.current!=scope or not app.raw_pob or bv.fingerprint(app.raw_pob)!=source:raise ValueError('Build ou perfil mudou; reabra.')
    def invalidate(*_):app.put(out,'Recalcule após editar o cenário.')
    def edited(_):
        if editor.edit_modified():editor.edit_modified(False);consent.set(False);invalidate()
    def read():
        guard();text=app.get(editor)
        if len(text)>128000:raise ValueError('Checklist excessivo')
        return json.loads(text)
    def run(publish=False):
        try:
            doc=read();result=req.audit(raw,doc,game,league,consent.get())
            if publish:
                if not is_active:raise ValueError('Somente a build ativa pode enviar ao Advisor. Ative a variante primeiro.')
                app.requirements_record=req.record(scope,raw,doc,True)
            app.put(out,req.report(result)+"\n"+bu.brief(result)+ ('\nChecklist enviado ao Advisor desta sessão (1 hora); edições posteriores exigem novo envio.' if publish else ''))
        except Exception as e:app.put(out,'Não concluído: '+str(e))
    def craft():
        try:
            doc=read();audit=req.audit(raw,doc,game,league,consent.get())
            if not is_active:raise ValueError('Ative a build antes de preparar metas de craft.')
            dialog=tk.Toplevel(w);dialog.title('Metas de craft — cenário aditivo');panel=ttk.Frame(dialog,padding=8);panel.pack(fill='both',expand=True)
            app.label(panel,bu.brief(audit));app.label(panel,'Escolha um slot a substituir. Informe stat_id GLOBAL do catálogo e contribuição TOTAL atual do slot. Somente relação aditiva 1:1, sem escalas ou condições; outros componentes e requisitos não mudam. Exclua atributos não desejados.')
            slots=[k[5:] for k in rows if k.startswith('item:')]
            if not slots:dialog.destroy();raise ValueError('Sem slot equipado')
            slot=tk.StringVar(value=slots[0]);ttk.Combobox(panel,textvariable=slot,values=slots,state='readonly').pack(fill='x')
            mapping={k:{'stat_id':'','old_contribution':None} for k in ('Str','Dex','Int') if audit['dimensions'][k]['gap'] and not audit['dimensions'][k]['unknown']}
            if not mapping:dialog.destroy();raise ValueError('Sem déficit de atributo completamente conhecido para mapear.')
            editor2=app.text(panel,8);app.put(editor2,json.dumps(mapping,indent=2));ok=tk.BooleanVar();ttk.Checkbutton(panel,text='Confirmei contribuição, stat global, relação 1:1 e ausência de mudanças nas demais condições.',variable=ok).pack(anchor='w')
            def apply():
                try:
                    guard()
                    if read()!=doc or not consent.get():raise ValueError('Checklist alterado; reabra as metas')
                    payload=app.get(editor2)
                    if len(payload)>4096:raise ValueError('Mapeamento excessivo')
                    goals=bu.goals(raw,doc,game,league,json.loads(payload),ok.get())
                    from craft_target_ui import open_target
                    open_target(app,initial_goals=goals,initial_slot=slot.get());dialog.destroy()
                except Exception as e:messagebox.showerror('Não concluído',str(e),parent=dialog)
            app.buttons(panel,[('Abrir Craft por objetivo',apply)])
        except Exception as e:app.put(out,'Não concluído: '+str(e))
    def catalog():
        try:
            doc=read();path=filedialog.askopenfilename(parent=w,filetypes=[('JSON','*.json')]);
            if not path:return
            with Path(path).open('rb') as f:payload=f.read(2*1024*1024+1)
            if len(payload)>2*1024*1024:raise ValueError('Catálogo excessivo')
            cat=json.loads(payload.decode('utf-8-sig'))
            notice='Confirme origem autorizada, patch e requisitos exatos. Apenas campos desconhecidos serão preenchidos.'
            if isinstance(cat,dict) and cat.get('schema_version')==4:notice+=' PoE2: confirme que os requisitos base calculados valem para o cenário, sem modificadores de requisitos. Suportes e reservas não são preenchidos.'
            if not messagebox.askyesno('Catálogo local',notice,parent=w):return
            guard();merged,meta=bd.merge_any(raw,doc,cat,game,league,True);app.put(editor,json.dumps(merged,ensure_ascii=False,indent=2));editor.edit_modified(False);consent.set(False);app.put(out,f"{meta['filled']} campos preenchidos em {meta['matched']} componentes | fonte declarada {meta['source']} | patch {meta['patch']}. Revise e confirme novamente.")
        except Exception as e:app.put(out,'Não concluído: '+str(e))
    def item_hints():
        try:
            doc=read()
            if not messagebox.askyesno('Requisitos do texto','Confirme que os requisitos explícitos dos itens valem neste cenário. Campos ausentes permanecem desconhecidos; não estima modificadores ou condições.',parent=w):return
            guard();merged,meta=req.merge_item_hints(raw,doc,game,league,True);app.put(editor,json.dumps(merged,ensure_ascii=False,indent=2));editor.edit_modified(False);consent.set(False);app.put(out,f"{meta['filled']} campos explícitos preenchidos em {meta['matched']} equipamentos. Revise e confirme novamente.")
        except Exception as e:app.put(out,'Não concluído: '+str(e))
    def copy_catalog():
        try:guard();app.copy(json.dumps(req.catalog_draft(raw,game),ensure_ascii=False,indent=2))
        except Exception as e:app.put(out,'Não concluído: '+str(e))
    def copy_levels():
        try:guard();app.copy(json.dumps(bd.catalog_draft(raw,game),ensure_ascii=False,indent=2))
        except Exception as e:app.put(out,'Não concluído: '+str(e))
    def cli():
        try:
            doc=read()
            if not is_active:raise ValueError('Somente a build ativa pode importar métricas da sessão.')
            record=getattr(app,'engine_metrics_record',None);values=em.current(record,scope,raw)
            if not values:raise ValueError('Execute a CLI de stats para a build ativa primeiro.')
            if not messagebox.askyesno('Atributos CLI','Confirme que Str/Dex/Int retornados representam atributos finais deste cenário. Não importa capacidade nem reservas; contrato não certificado.',parent=w):return
            guard()
            if getattr(app,'engine_metrics_record',None) is not record or em.current(record,scope,raw)!=values:raise ValueError('Métricas alteradas ou expiradas')
            merged,n=bd.merge_cli(raw,doc,game,league,values,True);app.put(editor,json.dumps(merged,ensure_ascii=False,indent=2));editor.edit_modified(False);consent.set(False);app.put(out,f'{n} atributos preenchidos da CLI; revise novamente. Reservas e capacidades não inferidas.')
        except Exception as e:app.put(out,'Não concluído: '+str(e))
    editor.edit_modified(False);editor.bind('<<Modified>>',edited);consent.trace_add('write',invalidate)
    buttons=[('Verificar cenário',run),('Copiar JSON',lambda:app.copy(app.get(editor)))]
    if is_active:buttons.extend([('Enviar ao Advisor',lambda:run(True)),('Preparar craft de atributos',craft)])
    app.buttons(f,buttons);app.buttons(f,[('Copiar modelo catálogo',copy_catalog),('Importar requisitos JSON',catalog),('Modelo níveis de gema',copy_levels),('Atributos da CLI',cli)]);app.buttons(f,[('Requisitos do texto dos itens',item_hints)]);return w
