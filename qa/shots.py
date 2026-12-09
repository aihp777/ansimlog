import asyncio, pathlib
from playwright.async_api import async_playwright
BASE = pathlib.Path('/workspace/work/ansimlog-site')
OUT = BASE/'qa'
URL = (BASE/'index.html').as_uri()

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        d = await b.new_context(viewport={"width":1280,"height":900}, device_scale_factor=2)
        pg = await d.new_page(); await pg.goto(URL, wait_until="load"); await pg.wait_for_timeout(400)
        await pg.screenshot(path=str(OUT/"ansimlog-desktop-full.png"), full_page=True)
        await pg.locator("#guard").scroll_into_view_if_needed(); await pg.wait_for_timeout(200)
        await pg.screenshot(path=str(OUT/"ansimlog-guard.png"))
        await pg.locator("footer").scroll_into_view_if_needed(); await pg.wait_for_timeout(200)
        await pg.screenshot(path=str(OUT/"ansimlog-footer.png"))
        m = await b.new_context(viewport={"width":390,"height":844}, device_scale_factor=3, is_mobile=True, has_touch=True)
        mp = await m.new_page(); await mp.goto(URL, wait_until="load"); await mp.wait_for_timeout(400)
        await mp.screenshot(path=str(OUT/"ansimlog-mobile-top.png"))
        await mp.locator("footer").scroll_into_view_if_needed(); await mp.wait_for_timeout(200)
        await mp.screenshot(path=str(OUT/"ansimlog-mobile-footer.png"))
        await b.close()
asyncio.run(main())
