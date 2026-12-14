import unittest
from endgame_plan import replay_plans,batch_maps

def entry(name,m,c,l):return dict(name=name,minutes=m,cost=c,loot=l)
MAP='Item Class: Waystones\nRarity: Rare\nTest Name\nWaystone (Tier 5)\n--------\nMonsters deal extra damage'
class Endgame(unittest.TestCase):
    def test_replay_limits(self):
        a=replay_plans([entry('A',20,2,8)]*5,60,5,3)[0];self.assertEqual((a['count'],a['cost'],a['net'],a['sufficient']),(2,4,12,False))
    def test_no_reinvestment(self):
        a=replay_plans([entry('A',1,3,100)]*4,100,3)[0];self.assertEqual(a['count'],1)
    def test_no_skip_expensive(self):
        a=replay_plans([entry('A',1,1,2),entry('A',1,10,20)],100,3)[0];self.assertEqual(a['count'],0)
    def test_time_limit(self):self.assertEqual(replay_plans([entry('A',20,0,1)]*5,39,0)[0]['count'],1)
    def test_loss_stats(self):
        r=replay_plans([entry('A',30,4,2),entry('A',30,2,8)],60,10)[0];self.assertEqual((r['net'],r['losses'],r['worst'],r['median'],r['rate']),(4,1,-2,2,4))
    def test_rank_sample(self):
        r=replay_plans([entry('B',1,1,2)]*3+[entry('A',1,1,100)],60,10);self.assertEqual([x['name'] for x in r],['B','A'])
    def test_empty(self):self.assertEqual(replay_plans([],60,0),[])
    def test_bad_data(self):
        for x in (-1,float('nan'),True,0):self.assertRaises(ValueError,replay_plans,[entry('A',x,0,0)],60,0)
        self.assertRaises(ValueError,replay_plans,[],0,0)
        self.assertRaises(ValueError,replay_plans,[],60,-1)
    def test_batch(self):
        r=batch_maps(MAP+'\n=== MAPA ===\n'+MAP.replace('Monsters deal extra damage','No text recognized'),{});self.assertEqual(len(r),2);self.assertEqual(r[0]['risk'],1);self.assertIn('segurança não confirmada',r[1]['status'])
    def test_review(self):
        r=batch_maps(MAP.replace('Monsters deal extra damage','Players cannot regenerate Life'),{});self.assertEqual(r[0]['review'],1)
        self.assertEqual(batch_maps(MAP.replace('Monsters deal extra damage','Players cannot regenerate Life'),{'regen':True})[0]['risk'],1)
    def test_custom(self):self.assertEqual(batch_maps(MAP,{},'Waystone (Tier 5)')[0]['risk'],2)
    def test_bad_batch(self):
        for raw in ('','=== MAPA ===\n'+MAP,MAP+'\n=== MAPA ===','not an item','\n=== MAPA ===\n'.join([MAP]*31)):self.assertRaises(ValueError,batch_maps,raw,{})
