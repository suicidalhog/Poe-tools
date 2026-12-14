import unittest,threading
from http.server import ThreadingHTTPServer
from urllib.request import urlopen
from urllib.error import HTTPError
from servir_web import Handler,PAGE
class WebServer(unittest.TestCase):
    def test_only_static_file(self):
        with ThreadingHTTPServer(('127.0.0.1',0),Handler) as s:
            t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
            try:
                u=f'http://127.0.0.1:{s.server_port}'
                with urlopen(u+'/',timeout=3) as r:self.assertEqual(r.read(),PAGE.read_bytes())
                with self.assertRaises(HTTPError) as ctx:urlopen(u+'/RELEASE_GATES.json',timeout=3)
                self.assertEqual(ctx.exception.code,404);ctx.exception.close()
            finally:s.shutdown();t.join()
