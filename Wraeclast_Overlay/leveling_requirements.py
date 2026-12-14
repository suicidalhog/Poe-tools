"""Stage-specific checklist of explicit labelled sets; never changes source PoB."""
import xml.etree.ElementTree as ET
import build_variants as bv
import build_requirements as req
from leveling_loadout import explicit_level


def stage(raw,level,game,league):
    if type(level) is not int or not 1<=level<=100:raise ValueError('Nível de 1 a 100')
    info=bv.inspect(raw);root=bv._root(raw);labels={}
    for (parent,tag,attr),key in zip(bv.DIMENSIONS,('items','skills')):
        rows=info[key];matches=[(explicit_level(r['title']),r) for r in rows];matches=[(n,r) for n,r in matches if n is not None and n<=level]
        if not matches:raise ValueError('Nenhum estágio explícito até o nível informado: '+key)
        top=max(n for n,r in matches);options=[r for n,r in matches if n==top]
        if len(options)!=1:raise ValueError('Estágio ambíguo: '+key)
        selected=options[0];root.find(parent).set(attr,selected['id']);labels[key]=selected['title']
    # A compatible, explicitly labelled tree is required; no silent use of endgame tree.
    all_specs=root.findall('./Tree/Spec');labelled=[(explicit_level(r.get('title')),str(i)) for i,r in enumerate(all_specs,1)];labelled=[(n,i) for n,i in labelled if n is not None and n<=level]
    if not labelled:raise ValueError('Sem árvore de leveling explicitamente rotulada até este nível')
    highest=max(n for n,i in labelled);options=[i for n,i in labelled if n==highest]
    if len(options)!=1 or options[0] not in {r['id'] for r in info['trees']}:raise ValueError('Árvore do estágio ambígua ou incompatível com classe/patch')
    root.find('Tree').set('activeSpec',options[0]);labels['tree']=all_specs[int(options[0])-1].get('title')
    root.find('Build').set('level',str(level));bv._validate_selected(root)
    text=ET.tostring(bv._strip(root),encoding='unicode');d=req.draft(text,game,league);d['attributes']['Level']=level
    return text,d,labels
