from playwright.sync_api import sync_playwright
from pathlib import Path
import json, argparse, hashlib
parser=argparse.ArgumentParser(description="Android Lab 3 Chromium smoke tests")
parser.add_argument("html",type=Path)
parser.add_argument("--simulated-storage",action="store_true",help="Use only when browser policy blocks navigation")
parser.add_argument("--report",type=Path,default=Path("android-test-report.json"))
parser.add_argument("--chromium",default=None)
args=parser.parse_args()
p=args.html; html=p.read_text(); checks=[]; errors=[]; requests=[]
def check(name,cond):
    if not cond: raise AssertionError(name)
    checks.append(name)
with sync_playwright() as w:
    browser=w.chromium.launch(executable_path=args.chromium,headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
    ctx=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,device_scale_factor=2)
    def route(r):
        if r.request.url=='https://lab.invalid/': r.fulfill(status=200,content_type='text/html; charset=utf-8',body=html)
        elif r.request.url=='https://lab.invalid/favicon.ico': r.fulfill(status=204,body='')
        else: requests.append(r.request.url);r.abort()
    ctx.route('**/*',route)
    pg=ctx.new_page();pg.on('pageerror',lambda e:errors.append(str(e)))
    def load(state=None):
        global pg
        pg=ctx.new_page();pg.on('pageerror',lambda e:errors.append(str(e)))
        stub='<script>const storageData='+json.dumps(state or {})+';Object.defineProperty(window,"localStorage",{value:{getItem:k=>storageData[k]??null,setItem:(k,v)=>{storageData[k]=String(v)},removeItem:k=>{delete storageData[k]}}});</script>'
        pg.set_content(html.replace('</head>',stub+'</head>',1));pg.wait_for_selector('html[data-lab-ready="1"]',state='attached',timeout=5000)
    def reload_sim():
        state=pg.evaluate('storageData');pg.close();load(state)
    if args.simulated_storage:
        pg.close();load()
    else:
        pg.goto('https://lab.invalid/');pg.wait_for_selector('html[data-lab-ready="1"]',state='attached',timeout=5000)
    def reload_page():
        if args.simulated_storage: reload_sim()
        else: pg.reload();pg.wait_for_selector('html[data-lab-ready="1"]',state='attached',timeout=5000)
    check('15 módulos',pg.locator('[data-nav]').count()==15)
    check('IDs únicos',pg.evaluate('()=>{let a=[...document.querySelectorAll("[id]")].map(e=>e.id);return a.length===new Set(a).size}'))
    def go(name):
        pg.locator('[data-nav="'+name+'"]').click();check('navegação '+name,pg.locator('section:not([hidden])').count()==1 and pg.locator('#'+name).is_visible());check('largura '+name,pg.evaluate('document.documentElement.scrollWidth<=innerWidth+1'))
    for name in pg.locator('[data-nav]').evaluate_all('els=>els.map(e=>e.dataset.nav)'):go(name)
    def fill(k,v):pg.locator('#'+k).fill(str(v))
    def click(k):pg.locator('#'+k).click()
    def val(k):return pg.locator('#'+k).inner_text()
    go('shopping');click('shopGo');check('compras exige confirmação','Confirme' in val('shopOut'))
    pg.locator('#shopConfirm').check();click('shopGo');check('compras padrão subtotal 61','Subtotal conhecido: 61' in val('shopOut'));check('compras acima orçamento','INSUFICIENTE' in val('shopOut'))
    fill('shopBudget',61);check('limpa resultado editado',val('shopOut')=='');click('shopGo');check('compras limite inclusivo','Orçamento: SUFICIENTE' in val('shopOut'))
    fill('shopRows','A | 2 | 0 |\nB | 1 | 3 |');click('shopGo');check('desconhecido não vale zero','INDETERMINADO' in val('shopOut') and '1 sem cotação' in val('shopOut'))
    fill('shopRows','A | 2 | 6 |');click('shopGo');check('estoque sem necessidade cotação','Orçamento: SUFICIENTE' in val('shopOut'))
    fill('shopRows','A | 2 | 0 | 40\nB | 1 | 0 |');click('shopGo');check('subtotal excedente mesmo desconhecido','INSUFICIENTE' in val('shopOut'))
    fill('shopRows','A | 1 | 0 | 2\na | 1 | 0 | 2');click('shopGo');check('material duplicado rejeitado','duplicado' in val('shopOut'))
    fill('shopRows','A | 1,5 | 0 | 2');click('shopGo');check('consumo fracionário rejeitado','inteira' in val('shopOut'))
    fill('shopRows','A | 1 | 0 | 0,1');fill('shopBudget',0.3);click('shopGo');check('limite decimal exato 0,3','Orçamento: SUFICIENTE' in val('shopOut') and 'Subtotal conhecido: 0,3' in val('shopOut'));fill('shopRows','A | 1 | 0 | 0,00001');click('shopGo');check('rejeita precisão excessiva','até 4 casas' in val('shopOut'))
    go('ranking');click('rankGo');check('ranking exige confirmação','Confirme' in val('rankOut'));pg.locator('#rankConfirm').check();click('rankGo');out=val('rankOut');check('Pareto A e B','Exemplo A: DPS' in out and 'Exemplo B: DPS' in out);check('dominada C','Dominadas: Exemplo C' in out);check('incompleta D','Exemplo D — requisitos desconhecidos' in out)
    fill('rankBudget',20);click('rankGo');check('orçamento exclui B','Exemplo B — acima do orçamento' in val('rankOut'));fill('rankRows','A | 1 | 2 | 10 | sim\nB | 1 | 2 | 10 | sim\nC | 2 | 3 | 5 | não\nD | 5 | | 5 | sim');click('rankGo');out=val('rankOut');check('empates não dominam','A: DPS' in out and 'B: DPS' in out);check('requisito não atendido','C — requisitos não atendidos' in out);check('métrica vazia','D — métricas incompletas' in out)
    go('home');fill('league','Teste 2');check('escopo invalida confirmação',not pg.locator('#rankConfirm').is_checked() and not pg.locator('#shopConfirm').is_checked());check('escopo limpa resultados',pg.locator('#rankOut').text_content()=='' and pg.locator('#shopOut').text_content()=='');click('saveScope');check('scope salvo','salva' in val('scopeOut'))
    go('build');click('demoBuild');fill('supports','\n'.join('Suporte '+str(i) for i in range(12)));fill('links',5);click('gen');check('792 combinações','792 propostas' in val('buildOut'));check('sorteio cobre últimas combinações',pg.evaluate('()=>{const original=Math.random;try{Math.random=()=>.999999;document.getElementById("roll").click();return document.getElementById("buildOut").textContent.includes("Suporte 7 + Suporte 8 + Suporte 9 + Suporte 10 + Suporte 11");}finally{Math.random=original}}'));click('saveRoll');check('salva sorteio','guardado' in val('rollStatus'))
    go('retry');fill('retryP',20);fill('retryCost',25);fill('retryBudget',100);click('retryGo');check('retry chance 59,04','59,04%' in val('retryOut'));fill('retryP',0);click('retryGo');check('retry zero','Chance de pelo menos um sucesso: 0%' in val('retryOut'));fill('retryP',100);click('retryGo');check('retry garantido','Tentativas esperadas: 1' in val('retryOut'))
    go('market');click('demoQuote');click('convert');check('conversor fictício','400 Chaos Orb' in val('marketOut'));pg.evaluate('()=>{let d=JSON.parse(document.getElementById("quotes").value);d.fetched-=7200;document.getElementById("quotes").value=JSON.stringify(d)}');click('convert');check('cotação expirada','inválido' in val('marketOut'))
    go('requirements');click('reqDemo');check('déficit strength','faltam 40' in val('reqOut'))
    go('performance');pg.locator('#perfMode').select_option('Econômico');pg.locator('#perfPalette').select_option('Grafite');pg.locator('#gaming').check();check('gaming temporário','750 ms' in val('perfOut'));reload_page();go('performance');check('preferências persistem após recarga',pg.locator('#perfMode').input_value()=='Econômico' and pg.locator('#perfPalette').input_value()=='Grafite');check('gaming não persiste',not pg.locator('#gaming').is_checked());go('library');check('sorteio persiste após recarga','Suporte 11' in val('libraryRows'))
    go('home');pg.locator('[data-pin="shopping"]').click();pg.locator('#onlyPins').check();check('favorito compras',pg.locator('[data-module="shopping"]').is_visible() and not pg.locator('[data-module="rank'+'ing"]').is_visible());reload_page();check('favorito persiste',pg.locator('[data-pin="shopping"]').get_attribute('aria-pressed')=='true')
    go('library');pg.on('dialog',lambda d:d.accept());with_backup={'schema':1,'pins':['craft'],'library':[],'prefs':{'mode':'Responsivo','palette':'Wraeclast','font':'10','motion':True}};pg.locator('#importLocal').set_input_files({'name':'backup.json','mimeType':'application/json','buffer':json.dumps(with_backup).encode()});pg.wait_for_function("document.getElementById('libraryOut').textContent==='Backup importado.'");check('importação backup v2 compatível','Backup importado' in val('libraryOut'))
    pg.locator('#importLocal').set_input_files({'name':'bad.json','mimeType':'application/json','buffer':b'{"schema":1,"pins":["unknown"]}'});pg.wait_for_function("document.getElementById('libraryOut').textContent.startsWith('Não importado')");check('backup inválido rejeitado','Não importado' in val('libraryOut'))
    pg.set_viewport_size({'width':844,'height':390});go('shopping');check('menu paisagem',pg.locator('#quickNav').is_visible());pg.screenshot(path=str(args.report.with_suffix('.png')),full_page=True)
    check('sem erros JS',not errors);check('sem requisições externas',not requests)
    browser.close()
report={'checks_passed':len(checks),'checks':checks,'browser':'Chromium headless','origin':'HTML direto com armazenamento simulado' if args.simulated_storage else 'Origem HTTPS interceptada; armazenamento local real', 'html_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'viewports':['390x844','844x390'],'errors':errors,'external_requests':requests,'limitations':'Não é Android físico. Não valida PoB, mercado, GPU ou gameplay.'}
args.report.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False))
