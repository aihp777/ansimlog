"""푸터 박스화(운영 주체·제휴 관계 / 제휴 현장 안전 상담) 스크린샷 + 푸터 길이 비교.
 - 로컬 index.html 기준 (데스크톱 1280 / 모바일 390)
 - 푸터 높이: 변경 전(HEAD) vs 변경 후 비교 → 모바일 푸터 길이 감소 수치 기록
"""
import asyncio, pathlib, json
from playwright.async_api import async_playwright

BASE = pathlib.Path('/workspace/work/ansimlog-site')
OUT = BASE / 'qa'
URL = (BASE / 'index.html').as_uri()
OLD = (BASE / 'qa' / 'tmp' / 'head.html').as_uri()

async def footer_h(pg, url):
    await pg.goto(url, wait_until='load'); await pg.wait_for_timeout(400)
    return await pg.evaluate("Math.round(document.querySelector('footer').getBoundingClientRect().height)")

async def main():
    res = {}
    async with async_playwright() as p:
        b = await p.chromium.launch()

        # 데스크톱
        d = await b.new_context(viewport={"width": 1280, "height": 900}, device_scale_factor=2)
        pg = await d.new_page()
        await pg.goto(URL, wait_until='load'); await pg.wait_for_timeout(400)
        await pg.locator('footer').scroll_into_view_if_needed(); await pg.wait_for_timeout(250)
        await pg.screenshot(path=str(OUT / 'local-footer-boxed-desktop-2026-12-09.png'))
        await pg.locator('footer .fcard').screenshot(path=str(OUT / 'local-footer-card-desktop-2026-12-09.png'))
        await pg.click('footer [data-legal="relation"]'); await pg.wait_for_timeout(350)
        await pg.screenshot(path=str(OUT / 'local-modal-relation-desktop-2026-12-09.png'))
        await pg.keyboard.press('Escape'); await pg.wait_for_timeout(250)
        await pg.click('footer [data-legal="guard-info"]'); await pg.wait_for_timeout(350)
        await pg.screenshot(path=str(OUT / 'local-modal-guard-info-desktop-2026-12-09.png'))
        await pg.keyboard.press('Escape'); await pg.wait_for_timeout(250)

        # 모바일 390
        m = await b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=3,
                                is_mobile=True, has_touch=True)
        mp = await m.new_page()
        await mp.goto(URL, wait_until='load'); await mp.wait_for_timeout(400)
        await mp.locator('footer').scroll_into_view_if_needed(); await mp.wait_for_timeout(300)
        await mp.screenshot(path=str(OUT / 'local-footer-boxed-mobile-2026-12-09.png'))
        await mp.locator('.legal-links-alt').scroll_into_view_if_needed(); await mp.wait_for_timeout(200)
        await mp.screenshot(path=str(OUT / 'local-footer-buttons-mobile-2026-12-09.png'))
        res['footer_h_new_390'] = await mp.evaluate("Math.round(document.querySelector('footer').getBoundingClientRect().height)")
        await mp.click('footer [data-legal="relation"]'); await mp.wait_for_timeout(400)
        await mp.screenshot(path=str(OUT / 'local-modal-relation-mobile-2026-12-09.png'))
        await mp.click('#dlg-relation .dlg-close'); await mp.wait_for_timeout(300)
        await mp.click('footer [data-legal="guard-info"]'); await mp.wait_for_timeout(400)
        await mp.screenshot(path=str(OUT / 'local-modal-guard-info-mobile-2026-12-09.png'))
        await mp.keyboard.press('Escape'); await mp.wait_for_timeout(250)

        # 320 폭 넘침 확인
        s = await b.new_context(viewport={"width": 320, "height": 720}, device_scale_factor=2,
                                is_mobile=True, has_touch=True)
        sp = await s.new_page()
        await sp.goto(URL, wait_until='load'); await sp.wait_for_timeout(400)
        res['overflow_320'] = await sp.evaluate(
            "Math.max(0, document.documentElement.scrollWidth - document.documentElement.clientWidth)")
        await sp.locator('footer').scroll_into_view_if_needed(); await sp.wait_for_timeout(300)
        await sp.screenshot(path=str(OUT / 'local-footer-boxed-320-2026-12-09.png'))
        res['footer_h_new_320'] = await sp.evaluate("Math.round(document.querySelector('footer').getBoundingClientRect().height)")

        # 변경 전(HEAD) 푸터 높이
        res['footer_h_old_390'] = await footer_h(mp, OLD)
        res['footer_h_old_320'] = await footer_h(sp, OLD)

        await b.close()
    print(json.dumps(res, ensure_ascii=False, indent=1))

asyncio.run(main())
