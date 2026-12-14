import copy, unittest
import test_market_quotes
from mechanics_market import optimize,report
from mechanics_market_ui import EXAMPLE

class MechanicsMarket(unittest.TestCase):
    setUp=test_market_quotes.Quotes.setUp
    def run_plan(self,doc=None,**kwargs):
        return optimize(self.h,self.game,self.league,copy.deepcopy(EXAMPLE) if doc is None else doc,kwargs.pop('confirmed',True),now=kwargs.pop('now',self.now),**kwargs)
    def test_example(self):
        r=self.run_plan();self.assertEqual(r['net_now'],5);self.assertEqual(r['remaining'],{'Tribute':100,'Chaos':4});self.assertEqual(r['reserved'],['Adiar B']);self.assertIn('não recebida',report(r))
    def test_confirmation(self):self.assertRaises(ValueError,self.run_plan,confirmed=False)
    def test_stale(self):self.assertRaises(ValueError,self.run_plan,now=self.now+4000)
    def test_wrong_unit(self):
        d=copy.deepcopy(EXAMPLE);d['unit']='Divine';d['capacities']['Divine']=10;self.assertRaises(ValueError,self.run_plan,d)
    def test_unknown_not_zero(self):
        d=copy.deepcopy(EXAMPLE);d['options'][0]['materials'][0]['name']='Unknown';self.assertRaises(ValueError,self.run_plan,d)
    def test_duplicate_alias(self):
        d=copy.deepcopy(EXAMPLE);d['options'][0]['materials'].append(dict(category='Currency',name='exalted orb',quantity=2));self.assertRaises(ValueError,self.run_plan,d)
    def test_reserve_no_money_or_items(self):
        for k,v in [('costs',{'Chaos':1}),('materials',[{'category':'Currency','name':'Divine Orb','quantity':1}]),('required',False)]:
            d=copy.deepcopy(EXAMPLE);d['options'][1][k]=v;self.assertRaises(ValueError,self.run_plan,d)
    def test_mutual_exclusion(self):
        d=copy.deepcopy(EXAMPLE);d['options'][0]['group']='B';r=self.run_plan(d);self.assertEqual(r['selected'],['Adiar B']);self.assertEqual(r['net_now'],0)
    def test_multiresource(self):
        d={'unit':'Chaos','capacities':{'Chaos':5,'A':2,'B':2},'options':[]}
        for name,cost,amount in [('one',{'A':2,'B':2},4),('two',{'A':2},3),('three',{'B':2},3)]:
            d['options'].append(dict(name=name,costs=cost,materials=[dict(category='Currency',name='Exalted Orb',quantity=amount)]))
        self.assertEqual(self.run_plan(d)['selected'],['two','three'])
    def test_reserve_only(self):
        d=copy.deepcopy(EXAMPLE);d['options']=d['options'][1:];r=self.run_plan(d);self.assertIsNone(r['source']);self.assertEqual(r['net_now'],0)
    def test_negative_net(self):
        d=copy.deepcopy(EXAMPLE);d['options'][0]['materials'][0]['quantity']=1;d['options'][0]['costs']['Chaos']=3;self.assertEqual(self.run_plan(d)['selected'],['Adiar B'])
    def test_conflicting_source(self):
        self.h.record(self.game,self.league,'id','other',[dict(name='Exalted Orb',category='Currency',price=4,unit='Chaos',fetched=self.now-10)],self.now)
        self.assertRaises(ValueError,self.run_plan);self.assertEqual(self.run_plan(source='other')['net_now'],11)
    def test_infeasible_reservation(self):
        d=copy.deepcopy(EXAMPLE);d['options'][1]['costs']['Tribute']=1100;self.assertRaises(ValueError,self.run_plan,d)
