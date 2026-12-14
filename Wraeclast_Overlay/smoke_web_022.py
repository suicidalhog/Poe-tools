"""Optional browser verification (developer-only Playwright + Chromium)."""
from pathlib import Path
import os,shutil
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    exe=os.getenv('WRAECLAST_CHROMIUM') or shutil.which('chromium') or shutil.which('chromium-browser')
    b=p.chromium.launch(**({'executable_path':exe} if exe else {}))
    page=b.new_page(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,device_scale_factor=2)
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.set_content(Path(__file__).with_name('Wraeclast_Web.html').read_text(encoding='utf-8'))
    def go(name):page.locator(f'[data-nav="{name}"]').click();assert page.locator('#'+name).is_visible();assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    def click(name,out,expected):page.locator('#'+name).click();assert expected in page.locator('#'+out).inner_text(),page.locator('#'+out).inner_text()
    go('craft');click('craftGo','craftOut','Lucro esperado: 16,5');click('craftGo','craftOut','55%')
    go('market');page.locator('#demoQuote').click();click('convert','marketOut','400 Chaos Orb');page.locator('#to').fill('Missing');click('convert','marketOut','Cotação ausente');page.locator('#to').fill('Chaos Orb')
    go('item');page.locator('#itemRaw').fill('Rarity: Rare\nName\nIron Ring\n--------\nItem Level: 80');click('itemGo','itemOut','Iron Ring')
    go('build');page.locator('#demoBuild').click();click('gen','buildOut','3 propostas');click('roll','buildOut','Hipótese não validada')
    from web_profile import summary
    from test_leveling_loadout import XML
    import json
    page.locator('#profileFile').set_input_files({'name':'summary.json','mimeType':'application/json','buffer':json.dumps(summary(XML,'PoE 2','Test',15)).encode()});page.wait_for_function("document.querySelector('#profileOut').textContent.includes('Upgrade Wand')");assert 'não recalculadas' in page.locator('#profileOut').inner_text()
    go('mechanics');click('rewardGo','rewardOut','Confirme');page.locator('#rewardConfirm').check();click('rewardGo','rewardOut','A, C');click('rewardGo','rewardOut','13')
    go('farm');click('farmGo','farmOut','Lucro/hora: 11')
    go('maps');page.locator('#mapRaw').fill('Monsters reflect damage');click('mapGo','mapOut','reflect');click('regexGo','mapOut','reflect|cannot regenerate')
    go('status');assert page.locator('#gates p').count()==7;go('home');assert not errors,errors
    page.set_viewport_size({'width':1280,'height':800});go('home');go('craft');
    from overlay_web_host import render
    page=b.new_page(viewport={'width':520,'height':660});page.on('pageerror',lambda e:errors.append(str(e)));page.set_content(render(summary(XML,'PoE 2','Test',15)));assert page.locator('#build').is_visible();assert 'Upgrade Wand' in page.locator('#profileOut').inner_text();assert page.locator('body').evaluate("el=>el.classList.contains('overlay-mode')");go('craft');click('craftGo','craftOut','Lucro esperado: 16,5');assert not errors,errors;b.close()
print('Web: 9 telas, 8 fluxos, viewport 390 e 1280 + overlay 520, sem erro JS')
