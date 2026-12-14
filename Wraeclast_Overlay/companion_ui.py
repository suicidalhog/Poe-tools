"""On-demand HUD, radial launcher, exact stage diff and local regex presets."""
import tkinter as tk
from tkinter import ttk, messagebox
import json, math, time, csv
from tkinter import filedialog
import companion as co
from progress import stages

class CompanionUI:
    def make_companion(self):
        self.hud=None;self.wheel=None;self.hud_pin=tk.BooleanVar(value=True);self.hud_compact=tk.BooleanVar(value=False);self._last_hud_text=None;self.splits=co.Splits();self.diffscope=None
        f=self.tabs['companion'];self.label(f,'Companion HUD • diferenças entre árvores PoB • splits de áreas • favoritos de regex')
        self.buttons(f,[('HUD compacto',self.open_hud),('Menu radial',self.open_wheel),('Atualizar estágios',self.load_diff),('Guia de investigação REA',lambda:self.open((self.companion_home/'REA_INVESTIGACAO.md').as_uri()))])
        r=ttk.Frame(f);r.pack(fill='x');self.df1=ttk.Combobox(r,state='readonly',width=26);self.df1.pack(side='left');self.df2=ttk.Combobox(r,state='readonly',width=26);self.df2.pack(side='left');ttk.Button(r,text='Comparar árvores',command=self.show_diff).pack(side='left');self.dfout=self.text(f,5)
        self.label(f,'Splits: ative a leitura local Client.txt em Leveling; registre apenas transições novas. Não equivale a tempo oficial de speedrun.')
        self.buttons(f,[('Iniciar novo run',self.start_splits),('Parar',self.stop_splits),('Exportar CSV',self.export_splits)]);self.splitstatus=tk.StringVar(value='Nenhum run ativo');ttk.Label(f,textvariable=self.splitstatus).pack(anchor='w')
        r=ttk.Frame(f);r.pack(fill='x');self.prname=tk.StringVar();self.prquery=tk.StringVar();ttk.Entry(r,textvariable=self.prname,width=18).pack(side='left');ttk.Entry(r,textvariable=self.prquery).pack(side='left',fill='x',expand=True);ttk.Button(r,text='Salvar preset',command=self.add_preset).pack(side='left');self.prbox=ttk.Combobox(f,state='readonly');self.prbox.pack(fill='x');self.buttons(f,[('Copiar preset',self.copy_preset),('Excluir selecionado',self.delete_preset)])
        self.r.after(1000,self.companion_tick)
    def reset_companion(self):
        self.splits=co.Splits();self.splitstatus.set('Nenhum run ativo neste perfil');self.prname.set('');self.prquery.set('');self.refresh_presets();self.load_diff()
    def load_diff(self):
        self.diffscope=(self.current,self.raw_pob)
        try:
            specs=stages(self.raw_pob) if self.raw_pob else []; labels=[f'{i+1}. {s["title"]}' for i,s in enumerate(specs)]
            for box in (self.df1,self.df2):box['values']=labels;box.set('')
            if labels:self.df1.current(0);self.df2.current(min(1,len(labels)-1))
            self.put(self.dfout,'Selecione dois estágios da mesma versão. IDs reais, não instrução de caminho.')
        except Exception as e:self.put(self.dfout,str(e));self.df1['values']=[];self.df2['values']=[];self.df1.set('');self.df2.set('')
    def show_diff(self):
        try:
            if self.diffscope!=(self.current,self.raw_pob):raise ValueError('Atualize estágios após trocar build.')
            d=co.tree_delta(self.raw_pob,self.df1.current(),self.df2.current());self.put(self.dfout,'')
            for key,label,color in [('add','ADICIONAR','#7ed7a1'),('keep','MANTER','#e6e0d6'),('remove','REMOVER','#ff9393')]:
                self.dfout.tag_configure(key,foreground=color);self.dfout.insert('end',f'{label} ({len(d[key])})\n'+', '.join(d[key])+'\n\n',key)
        except Exception as e:self.put(self.dfout,str(e))
    def start_splits(self):
        if not self.logwatch:self.splitstatus.set('Ative Client.txt em Leveling primeiro.');return
        if self.splits.rows and not messagebox.askyesno('Novo run','Substituir splits em memória? Exporte antes.'):return
        self.splits.begin(time.monotonic());self.splitstatus.set('Run ativo • aguardando nova área')
    def stop_splits(self):self.splits.stop();self.splitstatus.set(f'Parado • {len(self.splits.rows)} entradas')
    def record_area(self,area):self.splits.enter(area,time.monotonic())
    def export_splits(self):
        if not self.splits.rows:self.splitstatus.set('Nenhuma transição registrada');return
        p=filedialog.asksaveasfilename(defaultextension='.csv',filetypes=[('CSV','*.csv')]);
        if not p:return
        try:
            with open(p,'w',encoding='utf-8-sig',newline='') as f:
                w=csv.writer(f);w.writerow(['area','segundos_desde_split_anterior','segundos_desde_inicio']);w.writerows([("'"+a if a.startswith(('=','+','-','@','\t','\r')) else a,round(s,2),round(t,2)) for a,s,t in self.splits.rows])
            self.splitstatus.set('Exportado: '+p)
        except OSError as e:self.splitstatus.set(str(e))
    def presets(self):return self.db['profiles'][self.current].setdefault('companion_presets',[])
    def refresh_presets(self):self.prbox['values']=[f'{i+1}. {p["name"]}' for i,p in enumerate(self.presets())];self.prbox.set('')
    def add_preset(self):
        v=self.presets();row={'name':self.prname.get().strip(),'query':self.prquery.get().strip()}
        try:co.validate_presets({'companion_presets':v+[row]});v.append(row);self.refresh_presets();self.save();self.status.set('Preset salvo')
        except ValueError as e:self.status.set(str(e))
    def copy_preset(self):
        i=self.prbox.current()
        if i>=0:self.copy(self.presets()[i]['query'])
    def delete_preset(self):
        i=self.prbox.current()
        if i>=0 and messagebox.askyesno('Excluir','Excluir preset selecionado?'):self.presets().pop(i);self.refresh_presets();self.save()
    def open_hud(self):
        if self.hud is not None and self.hud.winfo_exists():self.hud.destroy();self.hud=None;return
        w=tk.Toplevel(self.r);self.hud=w;self._last_hud_text=None;w.title('Wraeclast HUD');w.geometry('460x165');w.attributes('-topmost',self.hud_pin.get());w.configure(bg='#14171c');self.hudlabel=ttk.Label(w,wraplength=430,padding=8);self.hudlabel.pack(fill='x');self.buttons(w,[('Painel',lambda:self.go('companion')),('Menu radial',self.open_wheel),('Fechar',w.destroy)]);r=ttk.Frame(w);r.pack(fill='x');ttk.Checkbutton(r,text='Fixar HUD',variable=self.hud_pin,command=lambda:w.attributes('-topmost',self.hud_pin.get())).pack(side='left');ttk.Checkbutton(r,text='Compacto',variable=self.hud_compact,command=self.update_hud).pack(side='left');self.update_hud()
    def update_hud(self):
        if self.hud is None or not self.hud.winfo_exists():return
        g,l,c=json.loads(self.current);task=next((x[0] for x in self.tasks if not x[1]),'Checklist concluído');text=f'{g} | {l} | {c}\nNível: {self.lv.get()} • {self.lvarea.get()}\nPróximo: {task[:125]}\n{self.splitstatus.get()}'
        if self.hud_compact.get():text=f'{g} | {c} • Nível {self.lv.get()}\n{self.lvarea.get()}'
        if text!=self._last_hud_text:self.hudlabel.configure(text=text);self._last_hud_text=text
    def companion_tick(self):
        if self.splits.start is not None:
            if not self.logwatch:self.stop_splits()
            else:self.splitstatus.set(f'Run {co.elapsed(time.monotonic()-self.splits.start)} • {len(self.splits.rows)} áreas')
        self.update_hud();self.r.after(1000 if self.splits.start is not None or (self.hud is not None and self.hud.winfo_exists()) else self.policy.idle_tick,self.companion_tick)
    def open_wheel(self):
        if self.wheel is not None and self.wheel.winfo_exists():self.wheel.destroy();self.wheel=None;return
        w=tk.Toplevel(self.r);self.wheel=w;w.title('Menu rápido');w.resizable(False,False);w.attributes('-topmost',True);w.bind('<Escape>',lambda e:w.destroy());c=tk.Canvas(w,width=320,height=320,bg='#14171c',highlightthickness=0);c.pack();entries=[('Build','intel'),('Loot','qol'),('Craft','craft'),('Trade','trade'),('Atlas','atlas'),('Mapas','mapinspect'),('Leveling','leveling'),('Economia','market')]
        def choose(key):w.destroy();self.go(key)
        for i,(label,key) in enumerate(entries):
            angle=90-i*45;tag=f'm{i}';c.create_arc(8,8,312,312,start=angle-22.5,extent=45,fill='#343b45',outline='#b59a67',tags=tag);r=math.radians(angle);c.create_text(160+110*math.cos(r),160-110*math.sin(r),text=f'{i+1} {label}',fill='#f2e5ca',tags=tag);c.tag_bind(tag,'<Button-1>',lambda e,k=key:choose(k));w.bind(str(i+1),lambda e,k=key:choose(k))
        c.create_oval(110,110,210,210,fill='#14171c',outline='#b59a67');c.create_text(160,160,text='WRAECLAST\nESC fecha',fill='#e6c68c',justify='center')
