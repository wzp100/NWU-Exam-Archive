"""用独立的无头 Chromium 测试构建产物。需要 Playwright 和 Chromium。"""
import json
import os
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

from playwright.sync_api import sync_playwright
from pages import WORK, SITE


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kw):
        super().__init__(*args, directory=str(WORK), **kw)

    def log_message(self, *args):
        pass


def check(page, url):
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('response', lambda r: errors.append(r.url) if r.status >= 400 else None)
    page.on('console', lambda msg: print(msg.text[:220]) if msg.type in ['error','warning'] else None)
    rows = json.loads((SITE / 'catalog.json').read_text(encoding='utf-8'))
    page.goto(url)
    page.wait_for_selector('article')
    assert len(page.query_selector_all('article')) == len(rows)
    for r in rows:
        card = page.locator('article').filter(has=page.locator(f'.bookmark[data-id="{r["id"]}"]'))
        byline = card.locator('.byline').text_content()
        if r['missingByline']:
            assert byline == '出题信息未显示'
        else:
            assert r['dept'] in byline and r['author'] in byline
    assert set(page.locator('#school option').all_text_contents()) == {'全部学校', *(r['school'] for r in rows)}
    for r in rows:
        info = r.get('examInfo', {})
        school = info.get('school', '西北大学')
        assert r['school'] == ('校属待核' if school in ('原卷未列','原图未显示','汇编未列') else school)
        if r['exam'].startswith('期末'):
            assert r['examType'] == '期末'
        if r.get('partial'):
            assert '残卷' in r['tags']
        if r.get('tag'):
            assert r['tag'] in r['tags']
    bookmarks = page.locator('.bookmark').evaluate_all('els=>els.map(e=>e.getAttribute("aria-label"))')
    assert len(set(bookmarks)) == len(rows)
    for width in (1440, 1024, 960, 768, 390, 320):
        page.set_viewport_size({'width': width, 'height': 920})
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        assert page.locator('article').evaluate_all('els=>els.every(e=>e.scrollWidth<=e.clientWidth+1)')
        if width in (1440, 390):
            page.screenshot(path=str(WORK / f'catalog-{width}.png'))
    page.set_viewport_size({'width':390,'height':844})
    for school, exam, tag in [('校属待核','期末','回忆版'),('','期末','残卷'),('西北大学','期中','')]:
        expected = [r for r in rows if (not school or r['school']==school)
                    and r['examType']==exam and (not tag or tag in r['tags'])]
        if not expected:
            continue
        page.select_option('#school',school)
        if exam == '期中':
            page.select_option('#variant','A')
        page.select_option('#examType',exam)
        page.select_option('#tags',tag)
        cards = page.locator('article')
        assert set(cards.locator('.bookmark').evaluate_all('xs=>xs.map(x=>x.dataset.id)')) == {r['id'] for r in expected}
        if exam == '期中':
            assert page.locator('#variant').is_disabled() and page.locator('#variant').input_value() == ''
            assert all('卷别' not in meta for meta in cards.locator('.meta').all_text_contents())
        if tag == '回忆版':
            page.screenshot(path=str(WORK/'filtered-phone.png'))
        page.click('#reset')
    for tag in ('第一层次','双语','南校区','整理稿一','开卷'):
        matches = [r for r in rows if tag in r['tags']]
        if matches:
            page.select_option('#tags',tag)
            assert page.locator('article').count() == len(matches)
            page.click('#reset')
    page.fill('#search','校属待核 期末')
    assert page.locator('article').count() > 0
    page.click('#reset')
    page.set_viewport_size({'width': 1340, 'height': 880})
    page.fill('#search', 'FFT')
    assert page.locator('article').count() == sum('FFT' in r['topics'] for r in rows)
    page.fill('#search', '不可能匹配的考点')
    page.click('.empty button')
    page.click('#list')
    page.locator('.bookmark').first.click()
    page.click('#saved')
    page.wait_for_selector('#saved[aria-current=page]')
    assert page.locator('article').count() == 1
    page.reload()
    page.wait_for_selector('article')
    assert page.locator('article').count() == 1
    page.click('#all')
    page.click('#grid')
    page.select_option('#year',rows[0]['year'])
    assert page.locator('article').count() == sum(
        rows[0]['year'] in [r['year'], *r.get('yearCandidates', [])] for r in rows)
    uncertain = next((r for r in rows if r.get('yearCandidates') and not r.get('answer')), None)
    if uncertain:
        for year in uncertain['yearCandidates']:
            page.select_option('#year', year)
            card = page.locator('article').filter(has=page.locator(f'.bookmark[data-id="{uncertain["id"]}"]'))
            assert '学年待核' in card.locator('.meta').inner_text()
            assert card.locator('.actions a').count() == 1
        card.locator('.actions a').click()
        page.wait_for_selector('#pane-paper iframe')
        assert page.locator('#modes a').count() == 1
        assert '学期未列' in page.locator('.reader-title small').inner_text()
        page.click('#info')
        assert all(y in page.locator('#description').inner_text() for y in uncertain['yearCandidates'])
        page.keyboard.press('Escape')
        page.click('#back')
        page.wait_for_selector('article')
    page.click('#reset')
    assert not page.locator('#variant option[value="未列卷别"]').count()
    for variant in sorted({r['variant'] for r in rows if r['examType'] != '期中'}):
        expected = variant + ' 卷' if len(variant) == 1 else variant
        page.select_option('#variant', variant)
        assert page.locator('#variant option:checked').inner_text() == expected
        assert page.locator('article').count() == sum(r['variant'] == variant for r in rows)
        assert all(line.endswith(' ' + expected) for line in page.locator('article .meta').all_text_contents())
    page.click('#reset')
    pair = next(r for r in rows if r.get('answer'))
    page.click('a[href="#'+pair['id']+'/both"]')
    for kind in ('paper', 'answer'):
        frame = page.frame_locator('#pane-'+kind+' iframe')
        frame.locator('.page[data-page-number="1"] canvas').first.wait_for(timeout=30000)
        frame.locator('.page[data-page-number="1"] .textLayer span').first.wait_for()
        assert frame.locator('#viewsManagerToggleButton').get_attribute('aria-expanded') == 'false'
    page.screenshot(path=str(WORK / 'reading.png'))
    paper = page.frame_locator('#pane-paper iframe')
    paper.locator('#pageNumber').fill('2')
    paper.locator('#pageNumber').press('Enter')
    paper.locator('.page[data-page-number="2"] canvas').first.wait_for()
    page.click('#modes a[href$="/answer"]')
    page.click('#modes a[href$="/both"]')
    assert paper.locator('#pageNumber').input_value() == '2'
    page.click('#info')
    assert pair['school'] in page.locator('#description').inner_text()
    assert pair['exam'] in page.locator('#description').inner_text()
    assert page.locator('.files [download]').count() == 2
    with page.expect_download() as result:
        page.locator('.files [download]').first.click()
    assert result.value.suggested_filename == pair['paperPath'].split('/')[-1]
    assert result.value.path().read_bytes() == (SITE / pair['paper']).read_bytes()
    page.keyboard.press('Escape')
    page.set_viewport_size({'width':390,'height':844})
    page.screenshot(path=str(WORK/'phone.png'))
    page.click('#back')
    page.wait_for_selector('article')
    page.goto('about:blank')
    page.goto(url+'#'+pair['id']+'/answer')
    page.wait_for_selector('#pane-answer iframe')
    page.frame_locator('#pane-answer iframe').locator('.textLayer span').first.wait_for()
    page.click('#back')
    page.wait_for_selector('article')
    missing = next((r for r in rows if r['variant'] == '卷别未显示'), None)
    if missing:
        page.set_viewport_size({'width': 320, 'height': 760})
        page.click(f'a[href="#{missing["id"]}/paper"]')
        page.wait_for_selector('#pane-paper iframe')
        assert page.locator('.reader-title small').inner_text().endswith('卷别未显示')
        assert page.locator('.reader-title small').evaluate('el=>el.scrollWidth<=el.clientWidth+1')
        page.click('#back')
        page.wait_for_selector('article')
    assert not errors, errors
    print('目录、筛选、收藏、深链、双栏、文本层、阅读位置及移动端检查通过')


if __name__ == '__main__':
    with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server, sync_playwright() as p:
        Thread(target=server.serve_forever, daemon=True).start()
        browser = p.chromium.launch(channel=os.environ.get('BROWSER_CHANNEL'), headless=True)
        try:
            check(browser.new_page(), f'http://127.0.0.1:{server.server_port}/site/')
        finally:
            browser.close()
            server.shutdown()
