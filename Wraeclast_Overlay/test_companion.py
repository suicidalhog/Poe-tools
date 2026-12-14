import unittest
import companion as c
XML='<PathOfBuilding><Tree><Spec title="Level 10" treeVersion="1" nodes="1,2,3"/><Spec title="Level 20" treeVersion="1" nodes="2,3,4,5"/></Tree></PathOfBuilding>'
class TestCompanion(unittest.TestCase):
    def test_delta(self):self.assertEqual(c.tree_delta(XML,0,1),{'add':['4','5'],'keep':['2','3'],'remove':['1']})
    def test_mismatch(self):
        with self.assertRaises(ValueError):c.tree_delta(XML.replace('treeVersion="1" nodes="2','treeVersion="2" nodes="2'),0,1)
    def test_negative(self):
        with self.assertRaises(ValueError):c.tree_delta(XML,-1,1)
    def test_empty(self):
        with self.assertRaises(ValueError):c.tree_delta(XML.replace('1,2,3',''),0,1)
    def test_splits(self):
        s=c.Splits();s.enter('a',1);self.assertEqual(s.rows,[]);s.begin(10);s.enter('a',15);s.enter('a',18);s.enter('b',20);s.stop();s.enter('c',21);self.assertEqual(s.rows,[('a',5,5),('b',5,10)])
    def test_presets(self):
        c.validate_presets({});c.validate_presets({'companion_presets':[{'name':'x','query':'abc'}]})
        with self.assertRaises(ValueError):c.validate_presets({'companion_presets':[{'name':'x','query':''}]})
