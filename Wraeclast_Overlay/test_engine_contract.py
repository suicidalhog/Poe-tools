import unittest,json
import engine_contract as ec
class EngineContractTests(unittest.TestCase):
    def test_exact_flags(self):
        self.assertFalse(ec.option_present('--slot-a --json-output','--slot'));self.assertTrue(ec.option_present('[--slot MAIN]','--slot'))
    def test_item_value_not_option(self):
        path,flags=ec.requirements('PoE 2',['pob','eval-item','--item-text','--apply','--equip-slot','Ring 1','--slot','test','--json']);self.assertEqual(path,('pob','eval-item'));self.assertNotIn('--apply',flags)
    def test_mutation_rejected(self):
        with self.assertRaises(ValueError):ec.requirements('PoE 2',['pob','eval-item','--apply'])
    def test_game_isolation(self):
        with self.assertRaises(ValueError):ec.requirements('PoE 1',['pob','stats','--json'])
    def test_full_preflight(self):
        calls=[]
        def run(args):calls.append(args);return '--offline --json --target --slot --file'
        self.assertEqual(ec.preflight('PoE 1',[['--offline','load','@private.xml','--target','private','--json'],['--offline','summary','--target','private','--json']],run),2)
        self.assertEqual(calls,[['--help'],['load','--help'],['summary','--help']])
    def test_missing_argument_blocks(self):
        with self.assertRaisesRegex(ValueError,'--slot'):ec.preflight('PoE 2',[['pob','stats','--slot','test','--json']],lambda args:'--json --slot-a')
    def test_global_offline_required(self):
        with self.assertRaisesRegex(ValueError,'--offline'):ec.preflight('PoE 1',[['--offline','status','--json']],lambda args:'--json')
    def test_json_errors(self):
        for x in ('{}','[]','null','{"ok":false}','{"error":"bad"}','{"x":NaN}','{"x":1e999}','{"x":1,"x":2}','warning\n{"x":1}'):
            with self.subTest(x=x),self.assertRaises(ValueError):ec.decode(x)
        self.assertEqual(ec.decode('{"x":1}'),{'x':1})
    def test_receipt_not_semantic(self):
        r=ec.receipt('PoE 2','stats',True,2,['{"secret":"private"}']);self.assertNotIn('private',json.dumps(r));self.assertEqual(r['semantic_validation'],'pending')

    def test_stats_does_not_require_candidate(self):
        from pathlib import Path
        from intelligence import cli_commands
        self.assertEqual(cli_commands('PoE 2','stats',Path('build.xml'),'test',itemfile=Path('nonexistent-candidate.txt'))[-1],['pob','stats','--slot','test','--json'])
