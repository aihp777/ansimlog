"""라이브(ansimlog.kr) 푸터 박스화 스크린샷 — 모바일 푸터/모달, 데스크톱 푸터/모달."""
import asyncio, pathlib, json
from playwright.async_api import async_playwright

BASE = pathlib.Path('/workspace/work/ansimlog-site')
OUT = BASE / 'qa'
URL = 'https://ansimlog.kr/'
TAG = '2026-12-09'

async def main():
    res = {'url': URL}
    async with async_playwright() as p:
        b = await p.chromium.launch()

        d = await b.new_context(viewport={"width": 1280, "height": 900}, device_scale_factor=2)
        pg = await d.new_page()
        await pg.goto(URL, wait_until='load'); await pg.wait_for_timeout(600)
        await pg.locator('footer').scroll_into_view_if_needed(); await pg.wait_for_timeout(350)
        await pg.screenshot(path=str(OUT / f'live-ansimlog-footer-boxed-desktop-{TAG}.png'))
        await pg.click('footer [data-legal="relation"]'); await pg.wait_for_timeout(450)
        await pg.screenshot(path=str(OUT / f'live-ansimlog-modal-relation-desktop-{TAG}.png'))
        await pg.keyboard.press('Escape'); await pg.wait_for_timeout(300)
        await pg.click('footer [data-legal="guard-info"]'); await pg.wait_for_timeout(450)
        await pg.screenshot(path=str(OUT / f'live-ansimlog-modal-guard-info-desktop-{TAG}.png'))
        await pg.keyboard.press('Escape'); await pg.wait_for_timeout(300)
        res['footer_h_desktop'] = await pg.evaluate("Math.round(document.querySelector('footer').getBoundingClientRect().height)")

        m = await b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=3,
                                is_mobile=True, has_touch=True)
        mp = await m.new_page()
        await mp.goto(URL, wait_until='load'); await mp.wait_for_timeout(700)
        await mp.locator('footer').scroll_into_view_if_needed(); await mp.wait_for_timeout(400)
        await mp.screenshot(path=str(OUT / f'live-ansimlog-footer-boxed-mobile-{TAG}.png'))
        res['footer_h_mobile'] = await mp.evaluate("Math.round(document.querySelector('footer').getBoundingClientRect().height)")
        await mp.locator('.legal-links-alt').scroll_into_view_if_needed(); await mp.wait_for_timeout(300)
        await mp.screenshot(path=str(OUT / f'live-ansimlog-footer-buttons-mobile-{TAG}.png'))
        await mp.click('footer [data-legal="relation"]'); await mp.wait_for_timeout(500)
        await mp.screenshot(path=str(OUT / f'live-ansimlog-modal-relation-mobile-{TAG}.png'))
        await mp.click('#dlg-relation .dlg-close'); await mp.wait_for_timeout(350)
        await mp.click('footer [data-legal="guard-info"]'); await mp.wait_for_timeout(500)
        await mp.screenshot(path=str(OUT / f'live-ansimlog-modal-guard-info-mobile-{TAG}.png'))
        await mp.keyboard.press('Escape'); await mp.wait_for_timeout(300)
        res['modal_open_after_escape'] = await mp.evaluate("document.getElementById('dlg-guard-info').open")

        # 320 폭 넘침
        s = await b.new_context(viewport={"width": 320, "height": 720}, device_scale_factor=2,
                                is_mobile=True, has_touch=True)
        sp = await s.new_page()
        await sp.goto(URL, wait_until='load'); await sp.wait_for_timeout(600)
        res['overflow_320'] = await sp.evaluate(
            "Math.max(0, document.documentElement.scrollWidth - document.documentElement.clientWidth)")
        await sp.locator('footer').scroll_into_view_if_needed(); await sp.wait_for_timeout(300)
        await sp.screenshot(path=str(OUT / f'live-ansimlog-footer-boxed-320-{TAG}.png'))

        await b.close()
    print(json.dumps(res, ensure_ascii=False, indent=1))

asyncio.run(main())
