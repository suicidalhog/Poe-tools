"""On-demand, scoped decision report. No external calls or automatic gameplay.
Missing evidence is explicitly reported; independent modules fail independently.
"""
import json,time
import lootcraft as lc
import suite_tools as st
import intelligence as bi
import market_comparables as mc
import valuation_recipe as vr
import endgame_plan as ep
import progress as pg
import leveling_loadout as ll
import leveling_shopping as ls
import build_requirements as brq
import build_upgrade as bu
from engine import item_label


def report(*,profile,game,league,character,data,raw_pob,offers,history,item='',base='',materials='',budget=10,unit='Divine',minutes=60,goal='Balanceado',targets=(75,0,0,0),map_text='',flags=None,custom='',source=None,confirmed=False,now=None,calculated=None,requirements=None,upgrade_requirements=None):
    if json.loads(profile)!=[game,league,character] or game not in ('PoE 1','PoE 2'):
        raise ValueError('Escopo de perfil incompatível')
    now=time.time() if now is None else now
    budget=lc.number(budget);minutes=lc.number(minutes,.01,10080);unit=lc.short(unit)
    if goal not in ('Balanceado','DPS','EHP'):raise ValueError('Objetivo inválido')
    lines=[f'ADVISOR UNIFICADO — {game} / {league} / {character}',f'Orçamento por análise (não cumulativo): {budget:g} {unit} | tempo: {minutes:g} min', 'Relatório local, não IA externa. Métricas salvas e anúncios não comprovam DPS atual nem venda.']
    def section(name,fn):
        lines.extend(['',name])
        try:lines.extend(fn())
        except (ValueError,KeyError,TypeError,ArithmeticError) as e:lines.append('Revisar dados: '+str(e))
    def build():
        if not raw_pob:return ['Importe uma build para diagnóstico.']
        snap,checks=st.build_report(raw_pob,*targets,calculated=calculated)
        result=[f"{snap['class']} / {snap['asc']} — "+("CLI desta sessão; exatidão não validada. Ranking separado usa XML salvo." if calculated is not None else "snapshot salvo, não recalculado.")]
        for k,v,t,gap in checks:
            if gap is None:result.append(bi.METRICS[k]+': desconhecida')
            elif gap:result.append(f'{bi.METRICS[k]}: {gap:g} abaixo da meta {t:g}')
        if not any(gap is None or gap>0 for _,_,_,gap in checks):result.append('Nenhum déficit nas metas verificadas; não comprova sobrevivência.')
        return result
    def requirements_section():
        if not raw_pob:return ['Importe a build ativa.']
        x=brq.current(requirements,profile,raw_pob,now)
        if x is None:return ['Sem checklist atual; abra Requisitos / recursos e envie os dados declarados ao Advisor.']
        return (brq.report(x)+"\n"+bu.brief(x)).splitlines()
    def declared_upgrades():
        x=bu.current(upgrade_requirements,profile,raw_pob,getattr(offers,"revision",None),now) if raw_pob else None
        return x.splitlines() if x else ["Sem comparação atual; gere variantes e abra Upgrades por déficits."]
    def upgrades():
        if not raw_pob:return ['Sem build importada.']
        if data.get('upgrade_unit','Divine')!=unit:return ['Orçamento e preços manuais de upgrades em unidades distintas; ranking não calculado.']
        rows=st.upgrade_screen(bi.snapshot(raw_pob),data.get('upgrades',[]),budget,goal)
        if not rows:return ['Nenhum upgrade elegível salvo; abra Upgrade + mercado para avaliar candidatos.']
        return [f"{r[1]['name']} | DPS {r[2]:+.2f}% | EHP {r[3]:+.2f}% | preço informado, não cotação atual" for r in rows[:5]]
    def farm():
        if data.get('farm_unit','Divine')!=unit:return ['Orçamento e histórico de farm em unidades distintas; replay não calculado.']
        rows=ep.replay_plans(data.get('farm',[]),minutes,budget)
        if not rows:return ['Registre sessões de farm antes de comparar estratégias.']
        return [f"{r['name']} | {r['count']}/{r['available']} sessões | saldo observado {r['net']:+.3g} {unit} | {'amostra suficiente para comparação descritiva' if r['sufficient'] else 'amostra curta'}" for r in rows[:5]]+['Replay histórico, não projeção nem recomendação de lucro garantido.']
    def maps():
        if not map_text.strip():return ['Cole um mapa/waystone no Map Inspector.']
        hits=pg.map_inspect(map_text,flags or {},custom)
        return [f'{risk} — {label}: {line}' for risk,label,line in hits[:30]] or ['Nenhum alerta reconhecido; segurança não confirmada.']
    def item_value():
        if not item.strip():return ['Cole um equipamento para avaliar.']
        it=lc.item(item);result=[f"{it['name']} / {it['base']} | {it['rarity']} | ilvl {it['ilvl'] if it['ilvl'] is not None else 'N/D'}",'Revisar / proteger até confirmar valor e utilidade; não recomendar descarte.']
        if confirmed is not True:return result+['Confirme o texto completo e a origem autorizada para usar ofertas.']
        try:
            s=offers.get(profile,game,league,item,now);x=mc.evaluate(s,item,True,now)
        except ValueError as e:return result+['Preço desconhecido: '+str(e)]
        result.append(f"{x['count']} anúncios exatos | fonte declarada: {x['source']} | coleta: {time.strftime('%Y-%m-%d %H:%M:%S %z',time.localtime(x['observed_at']))}")
        if x['median'] is None:return result+['Preço desconhecido: amostra insuficiente (mínimo 5 anúncios).']
        result.append(f"Mediana de anúncios: {x['median']:g} {x['unit']} | faixa central {x['lower']:g}–{x['upper']:g}")
        if unit==x['unit']:result.append('Compra pela mediana '+('dentro' if x['median']<=budget else 'fora')+' do orçamento; não garante disponibilidade.')
        else:result.append('Unidade distinta do orçamento; sem conversão implícita.')
        return result
    def crafting():
        if not (item.strip() and base.strip() and materials.strip()):return ['Informe base inicial, alvo e materiais de uma tentativa para comparar aquisição.']
        if confirmed is not True:return ['Confirme textos completos, origem e materiais.']
        s=offers.get(profile,game,league,base,now);t=offers.get(profile,game,league,item,now)
        if s['unit']!=unit or t['unit']!=unit:raise ValueError('Unidade das ofertas distinta do orçamento; sem conversão implícita')
        x=vr.scenario(history,s,base,item,materials,budget,True,source,now,target_snapshot=t)
        return vr.report(x).splitlines()
    def leveling():
        if not raw_pob:return ['Importe o PoB ativo para planejar etapas.']
        level=data.get('leveling_level')
        if level is None:return ['Informe e salve o nível real na aba Leveling.']
        x=ll.loadout(raw_pob,int(level));result=[f'Nível informado: {level}. Referência do PoB, não inventário atual.', 'Equipamentos: '+x['gear_note'], 'Gemas: '+x['gem_note']]
        if x['next_gear_title']:result.append('Próximo conjunto de equipamento: '+x['next_gear_title'])
        for slot,old,new in x['changes'][:20]:
            result.append(f'{slot}: {item_label(old) if old else "vazio"} → {item_label(new) if new else "vazio"}')
            if new and confirmed is True:
                try:
                    s=offers.get(profile,game,league,new,now);v=mc.evaluate(s,new,True,now)
                    if v['median'] is not None:result.append(f'  Mediana anunciada: {v["median"]:g} {v["unit"]}; disponibilidade não garantida.')
                    else:result.append('  Preço desconhecido: amostra insuficiente.')
                except ValueError:result.append('  Preço desconhecido: sem coleta compatível.')
        if x['next_gem_title']:result.extend(['Próximo conjunto de gemas: '+x['next_gem_title']]+(x['next_gems'] or [])[:20])
        if confirmed is True and x['gear'] is not None and x['next_gear'] is not None:
            try:
                collection=offers.imported(profile,game,league,now);basket=ls.plan(raw_pob,int(level),collection,game,league,unit,budget,True,now)
                result.extend(['',*ls.report(basket).splitlines()])
            except ValueError as e:result.append('Cesta cumulativa indisponível: '+str(e))
        return result+['Abra Leveling e Craft por objetivo para revisar os requisitos e planejar os materiais.']
    for name,fn in [('BUILD / METAS',build),('REQUISITOS / RECURSOS',requirements_section),('UPGRADES POR DÉFICITS',declared_upgrades),('UPGRADES',upgrades),('LEVELING / PRÓXIMO ESTÁGIO',leveling),('EQUIPAMENTO / MERCADO',item_value),('CRAFT VS TRADE — UMA TENTATIVA',crafting),('FARM / HISTÓRICO',farm),('MAPA / RISCOS',maps)]:section(name,fn)
    lines.extend(['','PRÓXIMOS PASSOS','Consulte ofertas autorizadas ausentes; valide probabilidades no solver e métricas no motor real antes de decidir.','Requisitos de lançamento continuam abertos: fontes reais, catálogos, motores, Windows e funcionalidades.'])
    return '\n'.join(lines)
