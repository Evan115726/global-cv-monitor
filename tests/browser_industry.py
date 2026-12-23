"""Optional browser regression. Build first, install Playwright separately."""
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1] / 'public'
url = (root / 'index.html').as_uri()
db = json.loads((root / 'data/industry.json').read_text())
sites = json.loads((root / 'data/guides.json').read_text())['plants']


def exercise(browser, width):
    p = browser.new_page(viewport={'width': width, 'height': 850},
                         is_mobile=width < 901, has_touch=width < 901)
    errors = []
    p.set_default_timeout(4000)
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.on('console', lambda message: errors.append(message.text) if message.type == 'error' else None)

    def goto(suffix, selector):
        p.goto(url + suffix)
        p.locator(selector).first.wait_for()
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth'), (width, suffix)

    goto('#company', '.firmRow')
    assert p.locator('.firmRow').count() == len(db['companies'])
    p.fill('#search', 'DELIVAN')
    p.locator('.firmRow[href="#company/chery"]').click()
    p.locator('.study').first.wait_for()
    assert '改装' in p.inner_text('.study')
    p.select_option('#research [data-field="market"]', '德国')
    p.wait_for_url('**/chery/*')
    p.locator('.sideRow[href="#channels/delivan-de"]').click()
    p.locator('.channelMore').wait_for()
    assert '未确认' in p.inner_text('.channelMore')
    p.click('[data-directory-reset]')
    for key, value in [('country','捷克'), ('company','中国重汽'), ('brand','SITRAK'),
                       ('role','进口商'), ('scope','区域授权')]:
        p.select_option('#research [data-field="'+key+'"]', value)
    p.reload()
    p.locator('a.channelRow').first.wait_for()
    assert p.locator('.channel').count() == 1
    assert '0 条实体' in p.inner_text('.channelCount')
    p.click('a.channelRow')
    p.click('.channelMore a[href^="#project/"]')
    p.locator('.citations').wait_for()
    assert 'SKD' in p.inner_text('#research')
    assert '速豹' in p.inner_text('#research')
    p.click('.directoryTitle a[href^="#map/"]')
    p.locator('[data-near="at-steyr-superpanther"]').wait_for()
    p.click('[data-near="at-steyr-superpanther"]')
    assert 'eTopas' in p.inner_text('#plantDetail')
    p.click('.openFile')
    p.locator('.citations').wait_for()
    assert 'eTopas' in p.inner_text('#research')
    goto('#company/byd/阿塞拜疆', '.eventList')
    assert '500' in p.inner_text('.eventList') and '250' in p.inner_text('.eventList')
    p.click('.eventList [data-story="28341e13b325496c"]')
    p.locator('#details[open] h2').wait_for()
    assert p.is_visible('.readingList') == (width > 900)
    if width > 900:
        p.click('.readingList [data-reader="d8380c044f1a1caa"]')
        assert '500' in p.inner_text('#details h2')
    p.click('#details .mark')
    p.go_back()
    p.locator('#details').wait_for(state='hidden')
    assert 'company/byd' in p.url and p.is_visible('.eventList')
    goto('', '#list article')
    p.fill('#search', 'SWU')
    p.locator('#list .content').first.click()
    p.locator('#details[open]').wait_for()
    p.go_back()
    p.locator('#details').wait_for(state='hidden')
    assert p.input_value('#search') == 'SWU'
    goto('#policy', '.countryCard')
    p.select_option('[data-field="compare"]', index=1)
    assert p.locator('.countryCard').count() == 2
    p.click('.navlink')
    p.locator('#timeline button').first.wait_for()
    assert p.locator('#timeline button').count() >= 10
    p.click('[data-view="impact"]')
    assert p.is_visible('#impacts')
    goto('#company', '.firmRow')
    result = p.evaluate("""([firms, projects, channels])=>{
      const errors=[];
      for (const [tabName, ids] of [['company',firms],['project',projects],['channels',channels]]) {
        for(const id of ids) {
          setHash(tabName+'/'+id); route();
          const el=document.querySelector('#research');
          if(el.hidden || el.innerText.length<25 || el.querySelector('a[href=""]') ||
            /undefined|\\[object Object\\]/.test(el.innerText) || el.scrollWidth>el.clientWidth+1 ||
            (tabName==='channels'&&!el.querySelector('.channelMore')))errors.push(id);
        }
      }
      return errors;
    }""", [[x['id'] for x in group] for group in (db['companies'],sites,db['channels'])])
    assert not result, result
    assert not errors, errors
    p.close()
    print(width, 'directory, timeline, channels, news, map, policies and IAA passed', flush=True)


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None,
                                     args=['--disable-gpu'])
        for w in [1440,390,320,768,1024]:
            exercise(browser,w)
        browser.close()
