import tkinter as tk
from tkinter import ttk,filedialog,messagebox,simpledialog
from pathlib import Path
import json, shutil
import intelligence as bi
import engine_metrics
from build_roulette_ui import open_roulette
from engine import MAX_XML

class IntelligenceUI:
    def make_intelligence(self):
        f=self.tabs['intel']; self.intel_info=tk.StringVar(); ttk.Label(f,textvariable=self.intel_info,wraplength=800).pack(anchor='w')
        self.buttons(f,[('XML referência',self.import_file),('Código referência',self.import_clip),('Abrir PoB oficial',self.open_pob),('Motor',lambda:self.go('brain')),('Recalcular DPS/EHP',lambda:self.brain('stats')),('Girar roleta',lambda:open_roulette(self))])
        self.label(f,'Métricas salvas no XML (podem estar antigas). Para medir um upgrade, exporte outra build após trocar apenas o item e manter a mesma configuração do PoB.')
        r=ttk.Frame(f);r.pack(fill='x');self.upname=tk.StringVar();self.upcost=tk.StringVar(value='1');self.upbudget=tk.StringVar(value='10');self.upgoal=tk.StringVar(value='Balanceado');self.upunit=tk.StringVar(value='Divine')
        for i,(label,var,width) in enumerate([('Nome upgrade',self.upname,22),('Preço',self.upcost,8),('Orçamento',self.upbudget,9),('Moeda',self.upunit,10)]):
            ttk.Label(r,text=label).grid(row=0,column=i,sticky='w');ttk.Entry(r,textvariable=var,width=width).grid(row=1,column=i,padx=3,sticky='w')
        ttk.Combobox(r,textvariable=self.upgoal,values=['Balanceado','DPS','EHP'],state='readonly',width=12).grid(row=1,column=4)
        self.buttons(f,[('Adicionar XML candidato',self.add_candidate),('Ranking',self.refresh_intel),('Limpar candidatos',self.clear_candidates),('Copiar relatório',lambda:self.copy(self.get(self.intelout)))])
        self.intelout=self.text(f,12)
    def open_pob(self):
        game=json.loads(self.current)[0]; self.open('https://github.com/PathOfBuildingCommunity/PathOfBuilding'+('-PoE2' if game=='PoE 2' else '')+'/releases')
    def intel_profile(self):return self.db['profiles'][self.current]
    def reset_intel(self):
        self.upname.set('');self.upcost.set('1');self.upbudget.set('10');self.upgoal.set('Balanceado');self.upunit.set(self.intel_profile().get('upgrade_unit','Divine'));self.refresh_intel()
    def add_candidate(self):
        try:
            base=bi.snapshot(self.raw_pob); path=filedialog.askopenfilename(filetypes=[('PoB XML','*.xml'),('Todos','*.*')]);
            if not path:return
            if Path(path).stat().st_size>MAX_XML:raise ValueError('Arquivo excessivo')
            raw=Path(path).read_text(encoding='utf-8-sig'); snap=bi.snapshot(raw); warnings=bi.compare_warnings(base,snap)
            if warnings and any(w.endswith('diferente') for w in warnings):raise ValueError('Comparação bloqueada: '+', '.join(warnings))
            confirmed=messagebox.askyesno('Configuração','Confirme que os dois arquivos são do jogo selecionado, usam a mesma configuração, habilidade principal, patch e que só o upgrade planejado mudou.\n'+', '.join(warnings))
            if not confirmed:return
            p=self.intel_profile(); arr=p.setdefault('upgrades',[]); unit=self.upunit.get().strip()
            if not unit:raise ValueError('Informe moeda')
            if arr and unit!=p.get('upgrade_unit'):raise ValueError('Use a mesma moeda ou limpe os candidatos')
            if len(arr)>=100:raise ValueError('Limite de 100 candidatos por perfil')
            arr.append(bi.candidate(raw,base,self.upname.get(),self.upcost.get(),True));p['upgrade_unit']=unit;self.save();self.refresh_intel()
        except Exception as e:messagebox.showerror('Upgrade',str(e))
    def clear_candidates(self):
        if messagebox.askyesno('Limpar','Excluir candidatos deste perfil?'):
            self.intel_profile()['upgrades']=[];self.save();self.refresh_intel()
    def refresh_intel(self):
        if not self.current:return
        p=self.intel_profile(); arr=p.get('upgrades',[]); unit=p.get('upgrade_unit',self.upunit.get())
        try:
            base=bi.snapshot(self.raw_pob); self.intel_info.set(f"{base['class']} / {base['asc']} • nível {base['level']} • árvore {base['patch'] or 'não confirmada'}")
            lines=['REFERÊNCIA — valores PlayerStat salvos no XML, não recalculados']+[f'{bi.METRICS[k]}: {v:,.2f}' for k,v in base['stats'].items()]
            if not base['stats']:lines.append('Sem métricas salvas. Reexporte após calcular no PoB ou use Motor.')
            origin=p.get('experimental_origin')
            if isinstance(origin,dict) and origin.get('hash')==base['hash'] and origin.get('status')=='EXPERIMENTAL_UNVALIDATED':lines.append('VARIANTE EXPERIMENTAL: conjuntos recombinados; requisitos e habilidade principal não validados.')
            calculated=engine_metrics.current(getattr(self,'engine_metrics_record',None),self.current,self.raw_pob)
            if calculated:
                lines+=['','CLI — métricas retornadas nesta sessão (exatidão ainda não validada)']+[f'{bi.METRICS[k]}: {v:,.2f}' for k,v in calculated.items()]
                lines.append('Ranking abaixo usa apenas snapshots salvos comparáveis, sem misturar métricas CLI.')
            lines+=['','RANKING INDIVIDUAL (não soma upgrades; confira perdas e requisitos)']
            rows=bi.rank(base,arr,self.upbudget.get(),self.upgoal.get())
            for i,(score,e,dp,hp) in enumerate(rows,1):
                fmt=lambda x: 'N/D' if x is None else f'{x:+.2f}%'
                lines.append(f"{i}. {e['name']} | {e['cost']:g} {unit} | DPS {fmt(dp)} | EHP {fmt(hp)} | {score:.3f} %/{unit}")
                for k,(a,b,d,pc) in bi.deltas(base,e['snapshot']).items():
                    if k not in ('FullDPS','TotalEHP') and d:lines.append(f'    {bi.METRICS[k]}: {a:g} → {b:g} ({d:+g})')
            if not rows:lines.append('Nenhum candidato elegível com ganho positivo e dados suficientes.')
            lines+=['','CANDIDATOS REGISTRADOS: '+str(len(arr))]+[f"{e['name']} | {e['cost']:g} {unit}"+(' | referência antiga' if e['baseline']!=base['hash'] else '') for e in arr]
            self.put(self.intelout,'\n'.join(lines))
        except Exception as e:self.intel_info.set('Importe uma referência válida');self.put(self.intelout,str(e))
    def make_farm(self):
        f=self.tabs['farm'];self.label(f,'Registro manual de sessões por personagem. Use uma única moeda de referência. Valores de loot são estimativas realizadas por você; não são vendas confirmadas.')
        r=ttk.Frame(f);r.pack(fill='x');self.fvars=[]
        for i,(name,default,width) in enumerate([('Atividade','Mapas',20),('Minutos','30',8),('Loot bruto','0',10),('Custo','0',10),('Moeda','Divine',10)]):
            v=tk.StringVar(value=default);self.fvars.append(v);ttk.Label(r,text=name).grid(row=0,column=i);ttk.Entry(r,textvariable=v,width=width).grid(row=1,column=i,padx=3)
        self.buttons(f,[('Registrar sessão',self.add_farm),('Remover última',self.remove_farm),('Copiar relatório',lambda:self.copy(self.get(self.farmout)))])
        self.farmout=self.text(f,12)
    def reset_farm(self):
        for v,x in zip(self.fvars,['Mapas','30','0','0',self.intel_profile().get('farm_unit','Divine')]):v.set(x)
        self.refresh_farm()
    def add_farm(self):
        try:
            name,m,l,c,u=[v.get() for v in self.fvars]; p=self.intel_profile(); arr=p.setdefault('farm',[]); u=u.strip()
            if not u or (arr and p.get('farm_unit')!=u):raise ValueError('Use uma única moeda por perfil')
            if len(arr)>=2000:raise ValueError('Limite de 2000 sessões')
            arr.append(bi.farm_entry(name,m,l,c));p['farm_unit']=u;self.save();self.refresh_farm()
        except Exception as e:self.status.set(str(e))
    def remove_farm(self):
        arr=self.intel_profile().get('farm',[])
        if arr and messagebox.askyesno('Farm','Remover último registro?'):arr.pop();self.save();self.refresh_farm()
    def refresh_farm(self):
        p=self.intel_profile();arr=p.get('farm',[]);u=p.get('farm_unit','Divine');m,l,c,profit,rate=bi.farm_summary(arr)
        lines=[f'{len(arr)} sessões | {m/60:.2f} h | bruto {l:g} | custo {c:g} | líquido {profit:g} {u}',f'Líquido/h: {rate:.2f} {u}' if rate is not None else 'Líquido/h: —','']
        for e in reversed(arr[-100:]):lines.append(f"{e['date']} | {e['name']} | {e['minutes']:g} min | {(e['loot']-e['cost'])*60/e['minutes']:.2f} {u}/h")
        self.put(self.farmout,'\n'.join(lines))
