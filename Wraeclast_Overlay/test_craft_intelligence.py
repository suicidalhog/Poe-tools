import unittest, tempfile, time, sys, threading, socket
from pathlib import Path
from fractions import Fraction
from unittest.mock import patch
from urllib.error import URLError
import craft_intelligence as ci, brain_bridge as bb, datahub as dh
from craft_pool import odds
from test_craft_pool import mod

RAW='Item Class: Rings\nRarity: Rare\nExample\nIron Ring\n--------\nItem Level: 70\n--------\n{ Prefix Modifier "life" (Tier: 2) }\n+10(10-20) to maximum Life\n+3 to Armour\n{ Suffix Modifier "res" (Tier: 1) }\n+30% to Fire Resistance\n'

class Intel(unittest.TestCase):
    def setUp(self):
        self.b={'B':dict(name='Iron Ring',item_class='Ring',domain='item',tags=['ring'],implicits=[],release_state='released')}
        self.m={'a':mod('prefix','life',100),'b':mod('suffix','res',200),'c':mod('prefix','mana',300,level=50)}
    def test_floor_does_not_change_odds(self):
        full,visible=ci.weighted_selection(self.b,self.m,'B',70,[],'both',50)
        self.assertEqual([x.id for x in visible],['c']);self.assertEqual(odds(full,['c']),Fraction(1,2))
    def test_advanced_hybrid(self):
        _,_,rows,issues=ci.identify(RAW,self.b,self.m)
        self.assertEqual(len(rows),2);self.assertEqual(rows[0][0].tier,2);self.assertEqual(len(rows[0][0].text.splitlines()),2);self.assertEqual(rows[0][1][0].id,'a');self.assertFalse(issues)
    def test_portuguese_header(self):
        rows,issues=ci.parse_headers('{ Modificador de Prefixo "Vida" (Grau: 3) }\n+10 de Vida')
        self.assertEqual((rows[0].side,rows[0].name,rows[0].tier),('prefix','Vida',3));self.assertFalse(issues)
    def test_ambiguous_name(self):
        self.m['a2']=mod('prefix','life',50,level=30)
        _,_,rows,_=ci.identify(RAW,self.b,self.m);self.assertEqual({x.id for x in rows[0][1]},{'a','a2'})
    def test_basic_no_guess(self):
        _,_,rows,issues=ci.identify(RAW.split('{ Prefix')[0],self.b,self.m);self.assertFalse(rows);self.assertTrue(issues)
    def test_special_rejected(self):
        with self.assertRaises(ValueError):ci.identify(RAW+'Corrupted\n',self.b,self.m)
    def test_missing_translation(self):
        _,_,rows,_=ci.identify(RAW.replace('"life"','"Vida"'),self.b,self.m);self.assertFalse(rows[0][1])
    def test_cache_scope_and_origin(self):
        with tempfile.TemporaryDirectory() as d:
            c=dh.Cache(d); urls=dh.catalog('PoE 2')
            for k,v in [('bases',self.b),('mods',self.m)]:c.write(urls[k],{'url':urls[k],'kind':k,'checked':time.time(),'fetched':time.time()-90000,'data':v})
            data,meta=ci.catalogs(c,'PoE 2');self.assertEqual(data['mods'],self.m);self.assertTrue(meta['mods']['stale']);self.assertEqual(len(meta['mods']['sha256']),64)
            with self.assertRaises(ValueError):ci.catalogs(c,'PoE 1')
    def test_quotes(self):
        rows=[{'name':'Exalted Orb','category':'Currency','price':2,'unit':'chaos'},{'name':'Divine Orb','category':'Currency','price':100,'unit':'chaos'}]
        self.assertAlmostEqual(ci.convert(rows,25,'Exalted Orb','Divine Orb'),.5)
        with self.assertRaises(ValueError):ci.quote_currency(rows,'Exalted')
        with self.assertRaises(ValueError):ci.quote_currency(rows+rows,'Exalted Orb')
        rows[1]['unit']='divine'
        with self.assertRaises(ValueError):ci.convert(rows,25,'Exalted Orb','Divine Orb')
    def test_one_step_budget(self):
        d=ci.one_step_decision(.2,4,3,2);self.assertFalse(d['can_attempt']);self.assertTrue(d['buy_within_budget']);self.assertIsNone(d['remaining']);self.assertNotIn('mean',d)
    def test_dns_reason(self):
        with tempfile.TemporaryDirectory() as d:
            c=dh.Cache(d,lambda u,h:(_ for _ in ()).throw(URLError(socket.gaierror('test'))))
            self.assertIn('DNS',c.get('https://example.test','bases',0)[1])

class Brain(unittest.TestCase):
    def test_contract_and_json(self):
        with patch('brain_bridge.invoke',side_effect=['--file --target --json --max-budget','{"action":"fixture"}']) as m:
            self.assertEqual(bb.next_action('fixture',RAW,['life'],10),{'action':'fixture'})
            args=m.call_args.args[1];self.assertIn('--file',args);self.assertIn('--target',args);self.assertIn('--json',args)
    def test_contract_unknown(self):
        with patch('brain_bridge.invoke',return_value='--help'):
            with self.assertRaises(ValueError):bb.next_action('fixture',RAW,['life'])
    def test_json_invalid(self):
        with patch('brain_bridge.invoke',side_effect=['--file --target --json','{"p":NaN}']):
            with self.assertRaises(ValueError):bb.next_action('fixture',RAW,['life'])
    def test_actual_subprocess_and_timeout(self):
        self.assertEqual(bb.invoke(sys.executable,['-c','print("hello")'],2).strip(),'hello')
        with self.assertRaisesRegex(ValueError,'Timeout'):bb.invoke(sys.executable,['-c','import time; time.sleep(5)'],.1)
    def test_cancel(self):
        e=threading.Event();e.set()
        with self.assertRaisesRegex(ValueError,'cancelada'):bb.invoke(sys.executable,['-c','print(1)'],2,e)
