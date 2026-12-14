import tkinter as tk
from tkinter import ttk,messagebox
import json
import lootcraft as lc

class QoLUI:
    def make_qol(self):
        f=self.tabs['qol']; self.label(f,'Loot, craft e compras — decisões assistidas, nenhum input no jogo. Dados locais por perfil.')
        self.qnb=ttk.Notebook(f);self.qnb.pack(fill='both',expand=True); self.qtabs={}
        for k,t in [('loot','Loot Inspector'),('craft','Craft Planner'),('trade','Smart Trade'),('queue','Fila / Revisão')]:
            p=ttk.Frame(self.qnb,padding=6);self.qnb.add(p,text=t);self.qtabs[k]=p
        self.qvars={};p=self.qtabs['loot'];self.label(p,'Cole o item em inglês. Alvos opcionais: Vida=70, Res. fogo=30 (uma linha por atributo). Ausência de dado não equivale a zero.')
        self.lootraw=self.text(p,5);r=ttk.Frame(p);r.pack(fill='x');self.qfield(r,'ilvl','ilvl mínimo','0',0,8);self.buttons(p,[('Ler clipboard',self.qclip),('Usar candidato PoB',lambda:self.put(self.lootraw,self.get(self.new))),('Analisar',self.qinspect),('Salvar revisão',self.qsave_loot),('Smart Loot + preços',lambda:__import__('smart_loot_ui').open_review(self)),('Stash Analyzer',lambda:__import__('stash_review_ui').open_stash(self))])
        self.qtargets=self.text(p,3);self.lootout=self.text(p,6)
        p=self.qtabs['craft'];self.label(p,'Compare até 2 métodos. Chance por ciclo completo e preços devem ser informados. Confira o tooltip do patch; não é simulador de pool de mods.')
        r=ttk.Frame(p);r.pack(fill='x');self.qfield(r,'craftname','Alvo','',0,27);self.qfield(r,'craftbudget','Limite','10',1,10);self.qfield(r,'craftmarket','Item pronto','',2,10);self.qfield(r,'craftunit','Moeda','Divine',3,10)
        self.qmethods=[];self.qreplaces=[];self.qcraftvars=[]
        for i in range(2):
            r=ttk.Frame(p);r.pack(fill='x');ttk.Label(r,text=f'Método {i+1}').grid(row=0,column=0,sticky='w');v=tk.StringVar(value='Personalizado'); cb=ttk.Combobox(r,textvariable=v,state='readonly',width=21);cb.grid(row=1,column=0,sticky='w');self.qmethods.append((v,cb));vs=[]
            for j,(k,l,d) in enumerate([('base','Base','0'),('attempt','Ciclo','1'),('pct','Chance %','10')],1):vs.append(self.qfield(r,f'{k}{i}',l,d,j,9))
            v=tk.BooleanVar();ttk.Checkbutton(r,text='Nova base/ciclo',variable=v).grid(row=1,column=4);self.qreplaces.append(v);self.qcraftvars.append(vs)
        self.buttons(p,[('Comparar métodos',self.qcraft),('Salvar plano',self.qsave_craft),('Referência de craft',self.qcraft_source)]);self.qcraftout=self.text(p,12);self.buttons(p,[('Pool de afixos (beta)',lambda:__import__('craft_pool_ui').open_pool(self))])
        p=self.qtabs['trade'];self.label(p,'Pesquisa assistida no Trade oficial. Não envia consultas à API privada e não negocia automaticamente. Compare anúncios equivalentes na mesma moeda.')
        r=ttk.Frame(p);r.pack(fill='x');self.qfield(r,'tradebase','Nome / Base','',0,25);self.qfield(r,'tradebudget','Teto','5',1,9);self.qfield(r,'tradeunit','Moeda','Divine',2,10)
        self.trademods=self.text(p,4);self.label(p,'Preços coletados manualmente (um por linha)');self.tradequotes=self.text(p,3)
        self.buttons(p,[('Usar base do loot',self.qtrade_base),('Abrir Trade + copiar alvos',self.qtrade_open),('Resumo de preços',self.qtrade_summary),('Salvar compra',self.qsave_trade)]);self.qtradeout=self.text(p,7)
        p=self.qtabs['queue'];self.label(p,'Fila local de revisão. Selecione um registro para ver detalhes.');self.qlist=tk.Listbox(p,height=7,exportselection=False,bg='#20252d',fg='#e6e0d6');self.qlist.pack(fill='x');self.qlist.bind('<<ListboxSelect>>',lambda e:self.qshow_entry());self.qdetail=self.text(p,8);self.buttons(p,[('Copiar detalhes',lambda:self.copy(self.get(self.qdetail))),('Remover selecionado',self.qremove)])
    def qfield(self,row,k,label,default,col,width):
        v=tk.StringVar(value=default);self.qvars[k]=(v,default);ttk.Label(row,text=label).grid(row=0,column=col,sticky='w');ttk.Entry(row,textvariable=v,width=width).grid(row=1,column=col,padx=2,sticky='w');return v
    def qval(self,k):return self.qvars[k][0].get()
    def qprofile(self):return self.db['profiles'][self.current]
    def qscope(self):return json.loads(self.current)[:2]
    def qstore(self):
        if not self.current:return
        p=self.qprofile(); s={k:v.get() for k,(v,d) in self.qvars.items()};s.update(targets=self.get(self.qtargets),mods=self.get(self.trademods),method0=self.qmethods[0][0].get(),method1=self.qmethods[1][0].get(),replace0=str(int(self.qreplaces[0].get())),replace1=str(int(self.qreplaces[1].get())))
        if any(len(x)>3000 for x in s.values()):raise ValueError('Configuração QoL acima do limite de 3000 caracteres por campo')
        p['qol_settings']=s
    def qreset(self):
        s=self.qprofile().get('qol_settings',{});game,_=self.qscope()
        for k,(v,d) in self.qvars.items():v.set(s.get(k,d))
        for i,(v,c) in enumerate(self.qmethods):
            opts=lc.methods(game);c['values']=opts;v.set(s.get(f'method{i}') if s.get(f'method{i}') in opts else opts[0]);self.qreplaces[i].set(s.get(f'replace{i}')=='1')
        for t in (self.lootraw,self.lootout,self.qcraftout,self.tradequotes,self.qtradeout,self.qdetail):self.put(t,'')
        self.put(self.qtargets,s.get('targets',''));self.put(self.trademods,s.get('mods',''));self.qrefresh()
    def qhot(self):
        self.go('qol');self.qnb.select(self.qtabs['loot']);self.qclip()
    def qfrom_item(self):
        self.go('qol');self.qnb.select(self.qtabs['loot']);self.put(self.lootraw,self.get(self.new));self.qinspect()
    def qclip(self):
        try:self.put(self.lootraw,self.r.clipboard_get());self.qinspect()
        except Exception as e:self.status.set(str(e))
    def qinspect(self):
        try:
            it,decision,hits,miss,unknown,delta=lc.inspect(self.get(self.lootraw),lc.targets(self.get(self.qtargets)),self.qval('ilvl'),self.get(self.old)); lines=[decision,f"{it['name']} | {it['base']} | {it['rarity']} | ilvl {it['ilvl'] or 'N/D'}",'Atributos reconhecidos: '+', '.join(f'{k}: {v:g}' for k,v in it['stats'].items()),'Alvos atendidos: '+', '.join(hits),'Abaixo do alvo: '+', '.join(miss),'Não reconhecidos/ausentes: '+', '.join(unknown),'Estados: '+', '.join(it['flags'])]
            if delta:lines+=['Diferenças literais comuns ao item atual (confirme mesmo slot): '+', '.join(f'{k}: {v:+g}' for k,v in delta.items())]
            from offer_session import describe
            lines.append(describe(self,self.get(self.lootraw)))
            hint=self.hloot_hint(it) if hasattr(self,'hloot_hint') else '';lines+=[hint or 'Sem referência econômica adicional no histórico.', 'Sem garantia de valor, tiers ou DPS. Verifique mods não reconhecidos e base no mercado.'];out='\n'.join(lines);self.put(self.lootout,out);return it,out
        except Exception as e:self.put(self.lootout,str(e));return None
    def qcraft(self):
        try:
            game,_=self.qscope();u=lc.short(self.qval('craftunit'),40);rows=[];lines=[]
            for i,(v,_) in enumerate(self.qmethods):
                m=v.get();b,c,p=[x.get() for x in self.qcraftvars[i]]
                if m=='Bench (determinístico)' and (lc.number(p)!=100 or self.qreplaces[i].get()):raise ValueError('Bench: configure chance 100% e base reutilizável após confirmar os pré-requisitos.')
                d=lc.method_craft_model(game,m,b,c,p,self.qval('craftbudget'),self.qreplaces[i].get(),self.qval('craftmarket'));rows.append((d['mean'],i+1));lines+=[f"MÉTODO {i+1}: {m}",f"Média: {d['mean']:.3g} {u} | 95%: {d['n95']} ciclos / {d['cost95']:.3g} {u}",f"No limite: {d['attempts']} ciclos | chance {d['chance']*100:.2f}%"]
                if d['trade'] is not None:lines.append('Trade mais barato ou igual em média' if d['trade']<=d['mean'] else 'Craft menor em média (não garante sucesso)')
                lines+= [f'  {n}. {x}' for n,x in enumerate(lc.route(game,m),1)]+['']
            lines.insert(0,f'Menor custo médio informado: método {min(rows)[1]} (somente se ambos atingem o mesmo alvo).');lines+=['Modelo de ciclos independentes, sem valor de revenda ou falhas parciais. Não é uma receita otimizada automaticamente.'];out='\n'.join(lines);self.put(self.qcraftout,out);return out
        except Exception as e:self.put(self.qcraftout,str(e));return None
    def qcraft_source(self):self.open('https://www.craftofexile.com/' if self.qscope()[0]=='PoE 1' else 'https://www.poe2wiki.net/wiki/Currency_item')
    def qtrade_base(self):
        try:self.qvars['tradebase'][0].set(lc.item(self.get(self.lootraw))['base'])
        except Exception as e:self.status.set(str(e))
    def qbrief(self):return lc.trade_brief(*self.qscope(),self.qval('tradebase'),self.get(self.trademods),self.qval('tradebudget'),self.qval('tradeunit'))
    def qtrade_open(self):
        try:url,brief=self.qbrief();self.copy(brief);self.open(url);self.put(self.qtradeout,brief+'\nFiltros devem ser preenchidos manualmente no site.')
        except Exception as e:self.status.set(str(e))
    def qtrade_summary(self):
        try:
            _,brief=self.qbrief();n,lo,med,hi=lc.quote_summary(self.get(self.tradequotes));u=self.qval('tradeunit');out=f'{brief}\n{n} anúncios informados | mínimo {lo:g} | mediana {med:g} | máximo {hi:g} {u}\nNão são vendas confirmadas. Confira ofertas anômalas.';self.put(self.qtradeout,out);return out
        except Exception as e:self.put(self.qtradeout,str(e));return None
    def qadd(self,name,kind,detail):
        try:
            arr=self.qprofile().setdefault('qol_queue',[])
            if len(arr)>=200:raise ValueError('Fila cheia (200 registros). Remova um registro antes de salvar.')
            arr.append(lc.entry(name,kind,detail));self.qrefresh();self.status.set('Registro salvo' if self.save() else 'Registro em memória; salvamento indisponível')
        except Exception as e:self.status.set(str(e))
    def qsave_loot(self):
        r=self.qinspect()
        if r:self.qadd(r[0]['name'],'Loot',r[1]+'\n\n'+self.get(self.lootraw))
    def qsave_craft(self):
        out=self.qcraft()
        if out:self.qadd(self.qval('craftname'),'Craft',out)
    def qsave_trade(self):
        try:
            _,brief=self.qbrief();out=self.qtrade_summary() if self.get(self.tradequotes).strip() else brief
            if out:self.qadd(self.qval('tradebase'),'Trade',out)
        except Exception as e:self.status.set(str(e))
    def qrefresh(self):
        self.qlist.delete(0,'end');self.put(self.qdetail,'')
        for r in self.qprofile().get('qol_queue',[]):self.qlist.insert('end',f"{r['kind']} | {r['name']} | {r['date']}")
    def qshow_entry(self):
        idx=self.qlist.curselection()
        if idx:self.put(self.qdetail,self.qprofile()['qol_queue'][idx[0]]['detail'])
    def qremove(self):
        idx=self.qlist.curselection()
        if idx and messagebox.askyesno('Fila','Remover este registro?'):self.qprofile()['qol_queue'].pop(idx[0]);self.qrefresh();self.save()
