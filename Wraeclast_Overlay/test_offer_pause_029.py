import tempfile,unittest,time,json
from pathlib import Path
import offer_bridge as b
from test_offer_bridge import server,RAW
class PersistentOfferPause(unittest.TestCase):
    def test_restart(self):
        with tempfile.TemporaryDirectory() as d,server(status=429,headers={'Retry-After':'120'}) as (port,requests):
            path=Path(d)/'pause.json'
            with self.assertRaisesRegex(ValueError,'429'):b.Bridge(path).search(port,'PoE 2','Test',RAW,True)
            data=json.loads(path.read_text());self.assertEqual(set(data),{'schema','resume_at'});self.assertGreater(data['resume_at'],time.time()+118)
            with self.assertRaisesRegex(ValueError,'pausa'):b.Bridge(path).search(port,'PoE 1','Other',RAW,True)
            self.assertEqual(len(requests),1)
    def test_expired(self):
        with tempfile.TemporaryDirectory() as d,server() as (port,requests):
            path=Path(d)/'pause.json';path.write_text(json.dumps({'schema':1,'resume_at':time.time()-10}));b.Bridge(path).search(port,'PoE 2','Test',RAW,True);self.assertEqual(len(requests),1)
    def test_corrupt_fails_closed(self):
        with tempfile.TemporaryDirectory() as d,server() as (port,requests):
            path=Path(d)/'pause.json';path.write_text('bad')
            with self.assertRaisesRegex(ValueError,'pausa inválido'):b.Bridge(path).search(port,'PoE 2','Test',RAW,True)
            self.assertFalse(requests)
    def test_infinite_delay(self):
        with tempfile.TemporaryDirectory() as d,server(status=429,headers={'Retry-After':'9'*400}) as (port,requests):
            path=Path(d)/'pause.json'
            with self.assertRaisesRegex(ValueError,'429'):b.Bridge(path).search(port,'PoE 2','Test',RAW,True)
            self.assertIsNone(json.loads(path.read_text())['resume_at'])
            with self.assertRaisesRegex(ValueError,'pausa'):b.Bridge(path).search(port,'PoE 2','Test',RAW,True)
            self.assertEqual(len(requests),1)
