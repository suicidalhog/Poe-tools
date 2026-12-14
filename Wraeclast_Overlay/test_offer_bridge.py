import copy,json,threading,time,unittest
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from unittest.mock import patch
import offer_bridge as b
from test_market_comparables import fixture,RAW

@contextmanager
def server(transform=lambda d:d,status=200,headers=None):
    received=[]
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*a):pass
        def do_POST(self):
            q=json.loads(self.rfile.read(int(self.headers['Content-Length'])));received.append((self.path,q))
            d=fixture();d.update(game=q['game'],league=q['league'],observed_at=time.time()-1,request_id=q['request_id']);body=json.dumps(transform(d)).encode()
            self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)))
            for k,v in (headers or {}).items():self.send_header(k,v)
            self.end_headers()
            try:self.wfile.write(body)
            except OSError:pass
    http=ThreadingHTTPServer(('127.0.0.1',0),Handler);t=threading.Thread(target=lambda:http.serve_forever(poll_interval=.01),daemon=True);t.start()
    try:yield http.server_port,received
    finally:http.shutdown();http.server_close();t.join()

class BridgeTest(unittest.TestCase):
    def test_real_local_roundtrip(self):
        with server() as (port,requests):
            r=b.Bridge().search(port,'PoE 2','Test',RAW,True)
            self.assertEqual(b.mc.evaluate(r,RAW,True)['median'],3)
            self.assertEqual(requests[0][0],b.ROUTE);self.assertEqual(set(requests[0][1]),{'schema_version','game','league','request_id','item_text'})
    def test_no_consent_ssf_invalid_port_invalid_item(self):
        with server() as (p,requests):
            for args in [(p,'PoE 2','Test',RAW,False),(p,'PoE 2','SSF Test',RAW,True),(True,'PoE 2','Test',RAW,True),(p,'PoE 2','Test','not item',True)]:
                with self.assertRaises(ValueError):b.Bridge().search(*args)
            self.assertFalse(requests)
    def test_scope_and_id_mismatch(self):
        for k,v in [('game','PoE 1'),('league','Other'),('request_id','stale'),('observed_at',1),('complete_item_text',False)]:
            with server(lambda d:dict(d,**{k:v})) as (p,_):
                with self.assertRaises(ValueError):b.Bridge().search(p,'PoE 2','Test',RAW,True)
    def test_429_and_global_pause(self):
        client=b.Bridge()
        with server(status=429,headers={'Retry-After':'120'}) as (p,requests):
            with self.assertRaisesRegex(ValueError,'429'):client.search(p,'PoE 2','Test',RAW,True)
            self.assertGreater(client.until-time.monotonic(),119)
            with self.assertRaisesRegex(ValueError,'pausa'):client.search(p,'PoE 2','Test',RAW,True)
            self.assertEqual(len(requests),1)
    def test_redirect_not_followed(self):
        with server(status=302,headers={'Location':'https://example.test/'}) as (p,requests):
            with self.assertRaisesRegex(ValueError,'302'):b.Bridge().search(p,'PoE 2','Test',RAW,True)
            self.assertEqual(len(requests),1)
    def test_size_limit(self):
        with server() as (p,_),patch.object(b.mc,'MAX_BYTES',50):
            with self.assertRaisesRegex(ValueError,'16 MiB'):b.Bridge().search(p,'PoE 2','Test',RAW,True)
    def test_cancel_before_network(self):
        event=threading.Event();event.set()
        with server() as (p,requests):
            with self.assertRaisesRegex(ValueError,'cancelada'):b.Bridge().search(p,'PoE 2','Test',RAW,True,event)
            self.assertFalse(requests)
    def test_retry_delay(self):
        self.assertEqual(b.retry_delay('5'),60);self.assertEqual(b.retry_delay('120'),120);self.assertEqual(b.retry_delay('bad'),60)
        self.assertEqual(b.retry_delay('Thu, 01 Jan 1970 00:03:20 GMT',100),100)
    def test_busy_and_interval(self):
        c=b.Bridge();c.busy=True
        with self.assertRaisesRegex(ValueError,'Já existe'):c.search(8767,'PoE 2','Test',RAW,True)
        c.busy=False
        with server() as (p,r):
            c.search(p,'PoE 2','Test',RAW,True)
            with self.assertRaisesRegex(ValueError,'pausa'):c.search(p,'PoE 2','Test',RAW,True)
            self.assertEqual(len(r),1)
