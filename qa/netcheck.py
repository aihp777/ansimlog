import asyncio, pathlib
from playwright.async_api import async_playwright
URL = pathlib.Path('/workspace/work/ansimlog-site/index.html').as_uri()
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await (await b.new_context()).new_page()
        reqs = []
        pg.on("request", lambda r: reqs.append(r.url))
        await pg.goto(URL, wait_until="load")
        await pg.check("#c4"); await pg.click("#btn-sample"); await pg.click("#btn-print")
        await pg.wait_for_timeout(800)
        ext = [u for u in reqs if not u.startswith("file://") and not u.startswith("data:")]
        print("총 요청:", len(reqs), "| 외부 요청:", ext)
        print("저장소 사용:", await pg.evaluate("[localStorage.length, sessionStorage.length, document.cookie]"))
        await b.close()
asyncio.run(main())
