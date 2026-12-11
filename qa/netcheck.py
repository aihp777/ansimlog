import asyncio, pathlib
from playwright.async_api import async_playwright
URL = pathlib.Path('/workspace/work/ansimlog-site/index.html').as_uri() + '?nopop=1'   # 팝업 미노출 고정
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await (await b.new_context(accept_downloads=True)).new_page()
        reqs = []
        pg.on("request", lambda r: reqs.append(r.url))
        pg.on("download", lambda d: None)   # 다운로드는 blob(로컬) 생성 — 네트워크 요청 아님
        await pg.goto(URL, wait_until="load")
        await pg.check("#c4"); await pg.click("#btn-sample")
        await pg.click("#btn-save-html"); await pg.wait_for_timeout(300)
        await pg.click("#btn-save-txt"); await pg.wait_for_timeout(300)
        await pg.click("#btn-save-json"); await pg.wait_for_timeout(300)
        await pg.click("#btn-print"); await pg.wait_for_timeout(600)
        ext = [u for u in reqs if not u.startswith(("file://", "data:", "blob:"))]
        print("총 요청:", len(reqs), "| 외부 요청:", ext)
        print("저장소 사용:", await pg.evaluate("[localStorage.length, sessionStorage.length, document.cookie]"))
        await b.close()
asyncio.run(main())
