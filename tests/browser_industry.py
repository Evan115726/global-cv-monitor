"""Optional browser regression. Build first, install Playwright separately."""
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1] / 'public'
url = (root / 'index.html').as_uri()
db = json.loads((root / 'data/industry.json').read_text())
sites = json.loads((root / 'data/guides.json').read_text())['plants']
news = json.loads((root / 'data/news.json').read_text())['items']


def news_desk(p):
    p.goto(url)
    rows = p.locator('#list .brief')
    rows.first.wait_for()
    assert rows.count() == 20
    first = rows.first.locator('h2').inner_text()
    second = rows.nth(1).locator('h2').inner_text()
    p.click('[data-density="summary"]')
    p.reload()
    p.locator('#list .leadText').first.wait_for()
    assert p.locator('#list h2').first.inner_text() == first
    p.click('[data-density="compact"]')
    rows.first.locator('.mark').click()
    p.click('#saved')
    assert rows.first.locator('h2').inner_text() == first
    p.click('#saved')
    p.click('#more')
    assert rows.count() == 40
    rows.first.locator('h2 button').click()
    assert p.locator('.turns button').first.is_disabled()
    p.locator('.turns button').last.click()
    assert p.inner_text('.reader h2') == second
    p.keyboard.press('ArrowLeft')
    assert p.inner_text('.reader h2') == first
    p.keyboard.press('ArrowRight')
    assert p.inner_text('.reader h2') == second
    p.click('#exit')
    p.wait_for_url(url)
    assert rows.count() == 40
    lower = rows.nth(31).locator('h2 button')
    lower.evaluate("e => e.scrollIntoView({block:'center'})")
    y = p.evaluate('scrollY')
    lower.click()
    p.locator('.turns button').last.click()
    p.click('#exit')
    p.wait_for_url(url)
    assert abs(p.evaluate('scrollY') - y) < 10

    p.click('#distribution')
    p.click('[data-period="2025-12"]')
    assert all(t.startswith('2025-12') for t in rows.locator('time').all_text_contents())
    assert int(p.inner_text('#result strong')) == sum(r['published'].startswith('2025-12') for r in news)
    p.click('#distribution')
    p.click('[data-period="y2024"]')
    assert int(p.inner_text('#result strong')) == sum(r['published'].startswith('2024') for r in news)
    p.click('[data-remove="period"]')
    rows.first.locator('.briefTopic').click()
    assert not p.is_visible('#details')
    p.click('#distribution')
    year_total = sum(int(t.split()[0]) for t in p.locator('.yearRow>button b').all_text_contents())
    assert year_total == int(p.inner_text('#result strong'))
    p.click('#distribution')
    p.click('[data-remove="tag"]')

    p.fill('#search', 'novus')
    assert p.is_visible('#cross a[href^="#company/sinotruk"]')
    assert p.is_visible('#cross a[href="#project/at-steyr-sinotruk"]')
    if not int(p.inner_text('[data-search-group="news"] span')):
        assert p.is_hidden('#list')
    p.click('[data-search-group="channels"]')
    p.click('#cross a[href="#channels/novus-sitrak"]')
    p.locator('.channelMore').wait_for()
    p.go_back()
    p.locator('#cross a').first.wait_for()
    assert p.input_value('#search') == 'novus'
    assert p.is_visible('[data-search-group="channels"][aria-pressed="true"]')
    p.fill('#search', '比亚迪 阿塞拜疆')
    assert p.is_visible('#cross a[href^="#company/byd"]')
    p.fill('#search', 'BYD')
    assert p.is_visible('#cross a[href="#company/byd"]')
    p.fill('#search', 'IAA')
    assert p.is_visible('#cross a[href="./iaa.html"]')
    p.click('#clear')
    assert not p.is_visible('#cross')
    p.click('nav [data-tab="company"]')
    p.fill('#search', 'NOVUS')
    p.click('#siteSearch')
    p.locator('#cross a[href^="#project/"]').first.wait_for()
    p.fill('#search', '<img src=x onerror=alert(1)>')
    assert p.is_visible('#clearall') and not p.locator('#cross img').count()
    p.click('#clearall')
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')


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

    news_desk(p)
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
    p.goto((root / 'lite.html').as_uri())
    p.locator('#list article').first.wait_for()
    p.fill('#search', 'NOVUS')
    assert p.is_visible('#cross a[href="#channels/novus-sitrak"]')
    assert not errors, errors
    p.close()
    print(width, 'news desk, cross-search, dates, directories, map, policies, IAA and lite passed', flush=True)


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None,
                                     args=['--disable-gpu'])
        for w in [1440,390,320,768,1024]:
            exercise(browser,w)
        browser.close()
