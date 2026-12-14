import json,tempfile,unittest
from pathlib import Path
from test_market_comparables import RAW,fixture,NOW
from test_valuation_recipe import BASE
from test_intelligence import xml
import market_comparables as mc
from offer_session import Session
from market_history import History
import intelligence as bi
import unified_advisor as ua

class UnifiedAdvisor(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup)
        self.profile=json.dumps(['PoE 2','Test','Exile']);self.session=Session();self.history=History(Path(d.name)/'h.db')
        self.snap=mc.parse_snapshot(fixture(),'PoE 2','Test',NOW)
        self.session.put(self.profile,'PoE 2','Test',RAW,self.snap,NOW)
        b=fixture();b['offers']=[dict(id=str(i),item_text=BASE,unit='Divine',price=1,quantity=1,available=True) for i in range(5)]
        self.session.put(self.profile,'PoE 2','Test',BASE,mc.parse_snapshot(b,'PoE 2','Test',NOW),NOW)
        self.history.record('PoE 2','Test','fixture','history',[dict(name='Exalted Orb',category='Currency',price=.2,unit='Divine',fetched=NOW-10)],NOW)
        self.raw=xml(extra='<PlayerStat stat="FireResist" value="60"/>')
        self.args=dict(profile=self.profile,game='PoE 2',league='Test',character='Exile',data={},raw_pob=self.raw,offers=self.session,history=self.history,item=RAW,base=BASE,materials='Exalted Orb; 2',budget=2,confirmed=True,now=NOW,source='history')
    def report(self,**kw):return ua.report(**dict(self.args,**kw))
    def test_combined(self):
        x=self.report();self.assertIn('15 abaixo',x);self.assertIn('Mediana de anúncios: 3 Divine',x);self.assertIn('UMA tentativa: 1.4 Divine',x);self.assertIn('não é lucro esperado',x);self.assertIn('não cumulativo',x)
    def test_unknown_or_stale_does_not_hide_build(self):
        for x in (self.report(now=NOW+4000),self.report(item=RAW.replace('+100','+101'))):
            self.assertIn('Preço desconhecido',x);self.assertIn('15 abaixo',x);self.assertNotIn('UMA tentativa: 1.4',x)
    def test_no_consent(self):
        x=self.report(confirmed=False);self.assertIn('Confirme o texto completo',x);self.assertNotIn('Mediana de anúncios',x);self.assertNotIn('UMA tentativa: 1.4',x)
    def test_cross_units(self):
        x=self.report(unit='Chaos');self.assertIn('Unidade distinta do orçamento',x);self.assertIn('Unidade das ofertas distinta',x);self.assertIn('ranking não calculado',x);self.assertIn('replay não calculado',x)
    def test_wrong_scope(self):
        with self.assertRaises(ValueError):self.report(league='Other')
        x=self.report(profile=json.dumps(['PoE 2','Test','Other']),character='Other');self.assertIn('Preço desconhecido',x);self.assertNotIn('Mediana de anúncios',x)
    def test_farm_and_upgrade(self):
        candidate=bi.candidate(xml(130,220,extra='<PlayerStat stat="FireResist" value="60"/>'),bi.snapshot(self.raw),'Upgrade A',1,True)
        x=self.report(data={'upgrades':[candidate],'farm':[bi.farm_entry('Map',10,3,1)]*3},budget=3,minutes=30,map_text='Unknown map mod');self.assertIn('Upgrade A',x);self.assertIn('saldo observado +6 Divine',x);self.assertIn('segurança não confirmada',x)
    def test_bad_materials_isolated(self):
        x=self.report(materials='Missing; 1');self.assertIn('Mediana de anúncios: 3 Divine',x);self.assertIn('Revisar dados',x);self.assertIn('MAPA / RISCOS',x)
    def test_small_sample(self):
        d=fixture();d['offers'].pop();self.session.put(self.profile,'PoE 2','Test',RAW,mc.parse_snapshot(d,'PoE 2','Test',NOW),NOW)
        x=self.report();self.assertIn('amostra insuficiente',x);self.assertNotIn('Mediana de anúncios',x)

    def test_leveling(self):
        from test_leveling_loadout import XML
        x=self.report(raw_pob=XML,data={'leveling_level':'15'});self.assertIn('Próximo conjunto de equipamento: Level 20',x);self.assertIn('Fireball (gem lvl 7) + Support',x);self.assertIn('Preço desconhecido',x)

    def test_declared_requirements_integration(self):
        import build_requirements as rq
        from test_build_mix import fixture as build
        raw=build();game,league,_=json.loads(self.profile);doc=rq.draft(raw,game,league);doc['attributes']['Level']=10;doc['requirements']['item:Weapon 1']['Level']=50
        r=rq.record(self.profile,raw,doc,True,now=NOW);self.assertIn('falta 40',self.report(raw_pob=raw,requirements=r));self.assertIn('Sem checklist atual',self.report(raw_pob=raw,requirements=r,now=NOW+3601))
