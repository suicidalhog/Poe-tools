import unittest,threading,time,json,http.client
from contextlib import contextmanager
from test_market_comparables import RAW,fixture,NOW
from offer_file_provider import Collection,make_server
from offer_bridge import Bridge,ROUTE
import market_comparables as mc

class Provider(unittest.TestCase):
    def doc(self):
        d=fixture();d['observed_at']=time.time()-1;return d
    def query(self,**kw):return dict(dict(schema_version=1,request_id='a'*32,game='PoE 2',league='Test',item_text=RAW),**kw)
    @contextmanager
    def server(self,doc=None):
        s=make_server(Collection(doc or self.doc()),0);t=threading.Thread(target=lambda:s.serve_forever(poll_interval=.01));t.start()
        try:yield s.server_port
        finally:s.shutdown();s.server_close();t.join()
    def test_bridge_real_http(self):
        with self.server() as p:self.assertEqual(mc.evaluate(Bridge().search(p,'PoE 2','Test',RAW,True),RAW,True)['median'],3)
    def test_no_private_fields_or_refresh(self):
        d=self.doc();d['token']='secret';d['offers'][0]['seller']='private';c=Collection(d);r=c.search(self.query());self.assertNotIn('token',r);self.assertNotIn('seller',r['offers'][0]);self.assertEqual(r['observed_at'],d['observed_at'])
    def test_filter(self):
        d=self.doc();d['offers'].extend([dict(d['offers'][0],id='near',item_text=RAW.replace('+100','+110')),dict(d['offers'][0],id='far',item_text=RAW.replace('+100','+200')),dict(d['offers'][0],id='other',item_text=RAW.replace('Iron Ring','Gold Ring'))]);c=Collection(d);self.assertEqual(len(c.search(self.query())['offers']),6);self.assertFalse(c.search(self.query(item_text=RAW.replace('Iron Ring','Unset Ring')))['offers'])
    def test_expiry_scope(self):
        c=Collection(fixture(),NOW)
        with self.assertRaises(TimeoutError):c.search(self.query(),NOW+3600)
        with self.assertRaises(LookupError):c.search(self.query(league='Other'),NOW)
    def test_bad_request(self):
        c=Collection(self.doc())
        for q in ({},self.query(request_id='bad'),self.query(item_text='bad'),self.query(schema_version=True)):
            with self.assertRaises(ValueError):c.search(q)
    def test_http_reject_browser_and_routes(self):
        with self.server() as p:
            for path,headers,code in [(ROUTE,{'Origin':'https://other.test'},403),('/other',{},404),(ROUTE,{'Content-Type':'text/plain'},400),(ROUTE,{'Host':'other.test'},403)]:
                c=http.client.HTTPConnection('127.0.0.1',p,timeout=2);c.request('POST',path,json.dumps(self.query()),headers={'Content-Type':'application/json',**headers});r=c.getresponse();self.assertEqual(r.status,code);r.read();c.close()
