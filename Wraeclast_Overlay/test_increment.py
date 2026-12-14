import tempfile, time, unittest
import datahub, lootcraft
from unittest import mock

class Improvements(unittest.TestCase):
    def test_old_origin_remains_marked_stale_even_if_recently_checked(self):
        with tempfile.TemporaryDirectory() as folder:
            cache = datahub.Cache(folder, lambda u,h: ({'nodes':{'1':{}}}, {'X-Wraeclast-Fetched':str(time.time()-5000)}))
            url='https://example.test/tree'
            cache.get(url,'tree',100)
            _, status=cache.get(url,'tree',100)
            self.assertIn('antig',status)
    def test_exalted_cannot_be_compared_as_repeatable_cycle(self):
        with self.assertRaisesRegex(ValueError, 'estado'):
            lootcraft.method_craft_model('PoE 2','Exalted Orb',0,1,10,10,False)
    def test_exalted_can_use_a_new_base_each_cycle(self):
        result=lootcraft.method_craft_model('PoE 2','Exalted Orb',2,1,10,30,True)
        self.assertAlmostEqual(result['mean'],30)
    def test_other_game_cannot_select_exalted(self):
        with self.assertRaises(ValueError):
            lootcraft.method_craft_model('PoE 1','Exalted Orb',2,1,10,30,True)
if __name__ == '__main__': unittest.main()

class BackoffTests(unittest.TestCase):
    def test_consecutive_failures_back_off_and_success_resets(self):
        with tempfile.TemporaryDirectory() as folder:
            cache=datahub.Cache(folder, lambda u,h: (_ for _ in ()).throw(OSError()))
            url='https://example.test/tree'
            with mock.patch('datahub.time.time', return_value=10000):
                cache.get(url,'tree',0)
                self.assertEqual(cache.fail[url],13600)
            with mock.patch('datahub.time.time', return_value=13601):
                cache.get(url,'tree',0)
                self.assertEqual(cache.fail[url],20801)
            cache.fetch=lambda u,h: ({'nodes':{'1':{}}},{})
            with mock.patch('datahub.time.time', return_value=20802):
                cache.get(url,'tree',0)
                self.assertNotIn(url,cache.failures)
