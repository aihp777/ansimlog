"""안심로그 15초 시연 영상용 실제 화면 캡처.

- 대상: work/ansimlog-site/index.html (로컬 파일, 실제 배포본과 동일 소스)
- 뷰포트: 540x960 CSS x dsf2 = 1080x1920 (9:16 세로)
- 폰트: 배포본이 선언한 Pretendard를 로컬 파일로 주입해 실제 디자인과 같게 렌더
  (사이트 파일은 건드리지 않음. 렌더링 컨텍스트에만 스타일 주입)
"""
import asyncio, pathlib
from playwright.async_api import async_playwright

BASE = pathlib.Path('/workspace/work/ansimlog-site')
OUT = BASE / 'marketing' / 'captures'
OUT.mkdir(parents=True, exist_ok=True)
URL = (BASE / 'index.html').as_uri()
FONT = pathlib.Path('/workspace/work/PretendardVariable-full.woff2').as_uri()

FONT_CSS = """
@font-face{
  font-family:'Pretendard'; font-weight:45 920; font-style:normal; font-display:block;
  src:url('%s') format('woff2-variations'), url('%s') format('woff2');
}
html,body,input,select,textarea,button{font-family:'Pretendard',-apple-system,'Noto Sans KR',sans-serif !important;}
""" % (FONT, FONT)


async def scroll_below_notice(pg, selector, gap=10):
    await pg.evaluate(
        """([sel, gap]) => {
            const el = document.querySelector(sel);
            const nh = document.querySelector('.notice').getBoundingClientRect().height;
            const y = el.getBoundingClientRect().top + window.scrollY - nh - gap;
            window.scrollTo(0, Math.max(0, y));
        }""",
        [selector, gap],
    )
    await pg.wait_for_timeout(350)


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 540, "height": 960}, device_scale_factor=2,
                                  is_mobile=True, has_touch=True, locale='ko-KR')
        pg = await ctx.new_page()
        await pg.goto(URL, wait_until="load")
        await pg.add_style_tag(content=FONT_CSS)
        await pg.wait_for_timeout(500)

        # 1) 상단: 112 고지 바 + 히어로 + 비저장 안내 필
        await pg.evaluate("window.scrollTo(0,0)")
        await pg.wait_for_timeout(300)
        await pg.screenshot(path=str(OUT / "s1-top.png"))

        # 2) 자가점검: 3개 체크 (전화·문자 반복, 근처 기다리기, 위치추적·감시 → 경고 단계)
        for cid in ["c4", "c3", "a2"]:
            await pg.click(f"#{cid}")
            await pg.wait_for_timeout(120)
        await scroll_below_notice(pg, "#check .card")
        await pg.screenshot(path=str(OUT / "s2-check.png"))

        # 3) 결과 카드 (경고 단계 + 대응 가이드)
        await pg.evaluate("""() => {
            const r = document.getElementById('result');
            const nh = document.querySelector('.notice').getBoundingClientRect().height;
            const y = r.getBoundingClientRect().top + window.scrollY - nh - 24;
            window.scrollTo(0, y);
        }""")
        await pg.wait_for_timeout(400)
        await pg.screenshot(path=str(OUT / "s3-result.png"))

        # 4) 타임라인: 샘플 2건 + 1건 추가 → 시간순 3건
        await pg.click("#btn-sample")
        await pg.wait_for_timeout(300)
        await pg.fill("#f-date", "2026-12-05")
        await pg.fill("#f-time", "19:20")
        await pg.select_option("#f-cat", "물건 두기·전달")
        await pg.fill("#f-memo", "현관문 앞에 편지와 택배 상자를 두고 감. 경비실에 확인을 요청함.")
        await pg.fill("#f-evid", "현관 앞 사진 1장 · 경비실 방문 기록")
        await pg.click("#btn-add")
        await pg.wait_for_timeout(2900)  # 토스트가 사라진 뒤
        await scroll_below_notice(pg, ".tl-head", gap=14)
        await pg.screenshot(path=str(OUT / "s4-timeline.png"))

        # 5) 경찰 제출용 A4 요약표 — 실제 인쇄(PDF) 결과를 그대로 렌더
        await pg.fill("#f-name", "김OO")
        await pg.click("#btn-print")   # beforeprint → 인쇄용 문서 채움(헤드리스에서 인쇄창은 열리지 않음)
        await pg.wait_for_timeout(600)
        await pg.emulate_media(media="print")
        pdf_path = OUT / "ansimlog-print.pdf"
        await pg.pdf(path=str(pdf_path), format="A4", print_background=True,
                     margin={"top": "16mm", "bottom": "18mm", "left": "14mm", "right": "14mm"})
        await b.close()

    # PDF → PNG (214 dpi 상당)
    import fitz
    doc = fitz.open(str(pdf_path))
    print("pdf pages:", doc.page_count)
    for i, page in enumerate(doc):
        pix = page.get_pixmap(matrix=fitz.Matrix(2.2, 2.2), alpha=False)
        name = "s5-print-cover.png" if i == 0 else "s6-print-list.png"
        pix.save(str(OUT / name))
        print(name, pix.width, pix.height)

asyncio.run(main())
print("captured →", OUT)
