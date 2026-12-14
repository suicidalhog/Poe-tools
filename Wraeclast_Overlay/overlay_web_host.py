"""Optional external HTML window. No game hooks, HTTP server or Python JS API."""
import json,sys
from pathlib import Path

PAGE=Path(__file__).with_name('Wraeclast_Web.html')
MAX_BYTES=128*1024
CSP="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'"

def encode_snapshot(doc):
    raw=json.dumps(doc,ensure_ascii=True,allow_nan=False,separators=(',',':')).encode('ascii')
    if len(raw)>MAX_BYTES:raise ValueError('Resumo excede 128 KiB')
    return raw

def render(doc):
    # JSON script element is data only; escaping '<' prevents closing the element.
    raw=encode_snapshot(doc).decode('ascii').replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    page=PAGE.read_text(encoding='utf-8')
    if page.count('<head>')!=1 or page.count('</body>')!=1:raise ValueError('HTML incompatível')
    page=page.replace('<head>','<head><meta http-equiv="Content-Security-Policy" content="'+CSP+'">',1)
    extra='''<style>body.overlay-mode header{padding:10px 12px 4px}body.overlay-mode h1{font-size:19px}body.overlay-mode main{padding:10px}body.overlay-mode .card{padding:10px}body.overlay-mode nav{padding:6px 10px}body.overlay-mode button{min-height:34px;padding:6px 10px}body.overlay-mode .grid{grid-template-columns:repeat(auto-fit,minmax(min(100%,190px),1fr))}body.overlay-mode footer{padding:8px}</style>
<script type="application/json" id="overlaySnapshot">'''+raw+'''</script><script>
(function(){document.body.classList.add('overlay-mode');document.title='Wraeclast | Overlay Web';document.querySelector('.eyebrow').textContent='WRAECLAST / OVERLAY EXTERNO';document.querySelector('header .muted').textContent='Janela independente · sem acesso ao jogo';document.querySelector('#home .card p').textContent='Calculadoras locais. Use o desktop para solver completo, roleta de PoBs e mercado. Nenhum comando é enviado ao jogo.';
const d=JSON.parse(document.getElementById('overlaySnapshot').textContent);if(d){try{const s=profileSummary(d);$('game').value=d.game;$('league').value=d.league;$('patch').value=d.patch;$('profileOut').textContent='Resumo na abertura (somente leitura)\\n'+s;go('build')}catch(e){$('profileOut').textContent='Resumo indisponível: '+e.message;go('build')}}})();</script>'''
    return page.replace('</body>',extra+'</body>',1)

def read_snapshot(stream):
    b=stream.read(MAX_BYTES+1)
    if len(b)>MAX_BYTES:raise ValueError('Resumo excede 128 KiB')
    d=json.loads(b)
    if d is not None and (not isinstance(d,dict) or d.get('kind')!='wraeclast_build_summary' or d.get('schema_version')!=1):raise ValueError('Resumo incompatível')
    return d

def run(doc,webview):
    # Explicit HTML, not file URLs: no built-in server, no exposed native API.
    gui='edgechromium' if sys.platform=='win32' else 'gtk'
    webview.create_window('Wraeclast | Overlay Web',html=render(doc),width=520,height=660,min_size=(360,300),on_top=True,text_select=True)
    webview.start(gui=gui,debug=False,http_server=False,private_mode=True)

def main():
    try:
        doc=read_snapshot(sys.stdin.buffer)
        import webview
        run(doc,webview)
    except Exception as e:
        print('Overlay Web indisponível: '+type(e).__name__,file=sys.stderr)
        return 1
    return 0

if __name__=='__main__':raise SystemExit(main())
