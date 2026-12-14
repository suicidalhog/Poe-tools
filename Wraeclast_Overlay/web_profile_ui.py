"""Read-only portable summary; explicit save, no automatic upload."""
import json
from tkinter import filedialog,messagebox
import web_profile

def export_web(app):
    scope=app.current;raw=app.raw_pob;game,league,_=json.loads(scope)
    try:
        doc=web_profile.summary(raw,game,league,int(app.lv.get()))
        if not messagebox.askyesno('Resumo para Web Lab','Exportar classe, liga, métricas salvas, nomes de gemas e equipamentos e nível informado? Não inclui nome do personagem, XML, paths ou credenciais. Revise o arquivo antes de compartilhar.',parent=app.r):return
        p=filedialog.asksaveasfilename(parent=app.r,defaultextension='.json',filetypes=[('JSON','*.json')])
        if not p:return
        if scope!=app.current or raw!=app.raw_pob:raise ValueError('Contexto mudou')
        web_profile.export(p,doc);app.status.set('Resumo exportado; importe no Build Lab web. Nenhum upload realizado.')
    except Exception as e:app.status.set('Não concluído: '+str(e))
