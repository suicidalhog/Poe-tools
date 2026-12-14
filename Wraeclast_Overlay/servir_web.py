"""Static single-file Web Lab server; no profiles, API, or directory listing."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PAGE=Path(__file__).with_name('Wraeclast_Web.html')
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ('/','/Wraeclast_Web.html'):
            self.send_error(404);return
        data=PAGE.read_bytes();self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer');self.end_headers();self.wfile.write(data)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--port',type=int,default=8765);p.add_argument('--lan',action='store_true',help='Expor somente HTML estático na rede local confiável');a=p.parse_args();host='0.0.0.0' if a.lan else '127.0.0.1'
    with ThreadingHTTPServer((host,a.port),Handler) as s:
        print(f'Web Lab: http://{host}:{a.port}/. Ctrl+C encerra. Nenhum perfil/API exposto.',flush=True)
        try:s.serve_forever()
        except KeyboardInterrupt:pass
if __name__=='__main__':main()
