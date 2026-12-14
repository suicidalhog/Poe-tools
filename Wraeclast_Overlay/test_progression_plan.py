import unittest
from progression_plan import plan
RAW='<PathOfBuilding><Build/><Tree><Spec title="Level 10" treeVersion="v" nodes="1,2"/><Spec title="Level 20" treeVersion="v" nodes="1,2,3,4,5"/></Tree></PathOfBuilding>'

def cat():return {'nodes':{str(n):{'name':str(n),'out':[str(i) for i in edges]} for n,edges in [(1,[2]),(2,[3,5]),(3,[4]),(4,[]),(5,[])]}}
class Plan(unittest.TestCase):
    def test_priority_and_blocks(self):
        x=plan(RAW,0,1,cat(),2,['4']);self.assertEqual(x['blocks'],[[('3','3'),('4','4')],[('5','5')]])
    def test_deterministic(self):self.assertEqual(plan(RAW,0,1,cat(),3),plan(RAW,0,1,cat(),3))
    def test_refund_not_supported(self):
        with self.assertRaises(ValueError):plan(RAW,1,0,cat(),3)
    def test_missing_or_disconnected(self):
        for c in (dict(nodes={}),{'nodes':{str(n):{} for n in range(1,6)}}):
            with self.assertRaises(ValueError):plan(RAW,0,1,c,3)
    def test_special(self):
        c=cat();c['nodes']['3']['isMastery']=True
        with self.assertRaises(ValueError):plan(RAW,0,1,c,3)
    def test_different_patch(self):
        with self.assertRaises(ValueError):plan(RAW.replace('treeVersion="v" nodes="1,2,3','treeVersion="w" nodes="1,2,3'),0,1,cat(),3)
    def test_bad_priority(self):
        with self.assertRaises(ValueError):plan(RAW,0,1,cat(),3,['9'])
