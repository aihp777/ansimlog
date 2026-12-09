import asyncio, json, sys, pathlib
from playwright.async_api import async_playwright

BASE = pathlib.Path('/workspace/work/ansimlog-site')
OUT = pathlib.Path('/workspace/work/ansimlog-site/qa')
OUT.mkdir(exist_ok=True)
URL = BASE.joinpath('index.html').as_uri()

report = {"console": [], "pageerrors": [], "checks": []}

def chk(name, cond, detail=""):
    report["checks"].append({"name": name, "ok": bool(cond), "detail": str(detail)})

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 1280, "height": 900}, device_scale_factor=2)
        pg = await ctx.new_page()
        pg.on("console", lambda m: report["console"].append(f"{m.type}: {m.text}") if m.type in ("error","warning") else None)
        pg.on("pageerror", lambda e: report["pageerrors"].append(str(e)))
        await pg.goto(URL, wait_until="load")
        await pg.wait_for_timeout(400)

        # 1. 구조
        notice = (await pg.inner_text(".notice")).strip()
        chk("상단 고정 안내 문구", "법률 자문·법률 판단·수사 대행이 아닌 개인 기록 정리 보조 도구" in notice and "112" in notice, notice[:120])
        chk("상단 변호사법 면책 고지", "변호사법상 법률사무를 수행하지 않습니다" in notice, notice[:160])
        chk("112 버튼 tel 링크", await pg.get_attribute(".btn-112", "href") == "tel:112")
        chk("sticky 고정", await pg.evaluate("getComputedStyle(document.querySelector('.notice')).position") == "sticky")
        n_cur = await pg.locator("#list-current .chk input").count()
        n_amd = await pg.locator("#list-amend .chk input").count()
        chk("현행 유형 8개", n_cur == 8, n_cur)
        chk("개정 유형 5개", n_amd == 5, n_amd)

        # 2. 진단 레벨 단계별
        async def lvl():
            return await pg.get_attribute("#result", "data-level")
        async def badge():
            return (await pg.inner_text("#lvl-badge")).strip()
        async def uncheck_all():
            await pg.evaluate("document.querySelectorAll('.chk input').forEach(i=>{i.checked=false})")
            await pg.evaluate("document.querySelectorAll('.chk input')[0].dispatchEvent(new Event('change',{bubbles:true}))")
            await pg.wait_for_timeout(60)
        async def tick(ids):
            for i in ids:
                await pg.check("#" + i)
            await pg.wait_for_timeout(80)

        chk("0개 → 진단 전", await lvl() == "0", await badge())
        await tick(["c4"]); chk("1개(현행) → 🟢 주의", await lvl() == "1", await badge())
        await tick(["c1"]); chk("2개 → 🟢 주의", await lvl() == "1", await badge())
        await tick(["c3"]); chk("3개 → 🟡 경고", await lvl() == "2", await badge())
        await tick(["c4","c1","c3","c8","a1"])
        chk("개정 1 포함(점수6) → 🔴 고위험", await lvl() == "3", await badge())
        await uncheck_all()
        await tick(["c6"]); chk("주거침입 단독 → 🟡 경고(치명)", await lvl() == "2", await badge())
        await uncheck_all()
        await tick(["a1","a2"]); chk("개정 2개(점수4) → 🟡 경고", await lvl() == "2", await badge())
        await tick(["a4"]); chk("반려동물+개정3 → 🔴", await lvl() == "3", await badge())
        await uncheck_all()

        # 체크 상태 시각 표시
        await tick(["c4","c2"])
        chk("체크된 라벨 강조(.on)", await pg.locator("#list-current .chk.on").count() == 2)
        await pg.screenshot(path=str(OUT/"01-desktop-diagnosis.png"), full_page=False)

        # 3. 타임라인
        await pg.fill("#f-date", "2026-12-03"); await pg.fill("#f-time", "08:10")
        await pg.select_option("#f-cat", "주거·직장 근처 기다리기")
        await pg.fill("#f-memo", "출근길 정문 앞에서 기다리다 100m 따라옴.")
        await pg.fill("#f-evid", "CCTV(2주 보관)")
        await pg.click("#btn-add"); await pg.wait_for_timeout(150)
        await pg.fill("#f-date", "2026-11-28"); await pg.fill("#f-time", "21:40")
        await pg.select_option("#f-cat", "전화·문자·SNS 연락")
        await pg.fill("#f-memo", "밤 9시 40분부터 14번 전화, 문자 3건.")
        await pg.click("#btn-add"); await pg.wait_for_timeout(150)
        chk("2건 기록", "2건" in (await pg.inner_text("#tl-count")))
        dates = await pg.eval_on_selector_all(".ev-date b", "els=>els.map(e=>e.textContent)")
        chk("시간순 자동 정렬", dates == ["2026.11.28","2026.12.03"], dates)
        period = await pg.inner_text("#tl-period")
        chk("기간 표시", "2026.11.28" in period and "2026.12.03" in period, period)

        # XSS escape check
        await pg.fill("#f-date", "2026-12-05"); await pg.fill("#f-time", "07:00")
        await pg.select_option("#f-cat", "기타")
        await pg.fill("#f-memo", "<img src=x onerror=window.__xss=1>스크립트 시도")
        await pg.click("#btn-add"); await pg.wait_for_timeout(200)
        chk("메모 HTML 이스케이프", await pg.evaluate("window.__xss === undefined"))
        last = await pg.eval_on_selector_all(".ev-memo", "e=>e[e.length-1].textContent")
        chk("메모 원문 텍스트 유지", "<img src=x" in (last or ""), (last or "")[:40])
        await pg.click(".ev:last-child .ev-del"); await pg.wait_for_timeout(120)
        chk("삭제 동작", "2건" in (await pg.inner_text("#tl-count")))

        # 샘플 / 초기화
        await pg.click("#btn-sample"); await pg.wait_for_timeout(150)
        chk("샘플 2건 추가 → 4건", "4건" in (await pg.inner_text("#tl-count")))
        pg.on("dialog", lambda d: asyncio.ensure_future(d.accept()))
        await pg.click("#btn-reset"); await pg.wait_for_timeout(200)
        chk("초기화 → 0건", "0건" in (await pg.inner_text("#tl-count")))
        chk("빈 상태 안내 표시", await pg.is_visible("#tl-empty"))

        # 다시 샘플로 채우고 스크린샷
        await pg.click("#btn-sample"); await pg.wait_for_timeout(200)
        await pg.fill("#f-name", "김OO")
        await pg.screenshot(path=str(OUT/"02-desktop-full.png"), full_page=True)

        # 4. 인쇄 문서
        await pg.click("#btn-print"); await pg.wait_for_timeout(500)
        doc = await pg.inner_text("#printDoc")
        rows = await pg.locator("#printDoc .list tbody tr").count()
        meta_rows = await pg.locator("#printDoc .cover .meta tr").count()
        chk("인쇄 표 사건 2행", rows == 2, rows)
        chk("표지 메타 5행", meta_rows == 5, meta_rows)
        chk("표지 제목", "스토킹 피해 증거 기록 정리표" in doc)
        chk("표지 작성자 반영", "김OO" in doc)
        chk("표지 진단 요약 포함", "자가진단 결과" in doc and "체크 2개" in doc, doc[doc.find("자가진단 결과"):doc.find("자가진단 결과")+40])
        chk("법적 고지 포함", "법률 자문이나 수사기관의 판단을 대신하지 않습니다" in doc)
        await pg.emulate_media(media="print")
        await pg.screenshot(path=str(OUT/"03-print-cover.png"), full_page=True)
        await pg.pdf(path=str(OUT/"안심로그-요약표-검수.pdf"), format="A4", print_background=True,
                     margin={"top":"16mm","bottom":"18mm","left":"14mm","right":"14mm"})
        await pg.emulate_media(media="screen")
        onscreen = await pg.evaluate("getComputedStyle(document.getElementById('printDoc')).display")
        chk("화면에서는 인쇄문서 숨김", onscreen == "none", onscreen)

        # 5. 와이드가드 카드
        consult = await pg.get_attribute('#guard a[href*="consult"]', "href")
        tel = await pg.get_attribute('#guard a[href^="tel:"]', "href")
        gtxt = await pg.inner_text("#guard")
        chk("상담 링크", consult == "https://www.wideguard.co.kr/consult", consult)
        chk("전화 링크", tel == "tel:0319452001", tel)
        chk("허가번호 문구", "제2442호" in gtxt)

        # 5-b. 허가증 제2442호(신변보호 포함) 확인 반영(2026-12-09)
        html = await pg.evaluate("document.documentElement.outerHTML")
        chk("허가증: 동행 카드 제목 복원", "출퇴근·법원 동행 등 현장 보호가 필요할 때" in gtxt, gtxt[:160])
        chk("허가증: 현장 동행 보호 상담 본문",
            "현장 동행 보호를 상담할 수 있습니다" in gtxt and "30초면 신청됩니다" in gtxt, gtxt[:200])
        chk("허가증: 동행 칩 4종",
            all(x in gtxt for x in ["경비업 허가 제2442호", "출퇴근·등하교 동행",
                                    "법원·경찰서 출석 동행", "주거지 순찰·시설 점검"]), gtxt[:240])
        chk("허가증: 허가 업종 3종·유효기간 표기",
            all(x in gtxt for x in ["시설경비", "신변보호", "혼잡·교통유도경비", "2030.10.12"]), gtxt[:240])
        chk("경비업법: 상담 무료 단정 없음", "무료" not in gtxt, gtxt[:160])
        chk("경비업법: 상담 비용·범위 안내 유지",
            "비용과 상담 가능 범위는 상담 시 안내받으세요" in gtxt, gtxt[-160:])
        chk("LICENSE-PENDING 주석 제거", "LICENSE-PENDING" not in html)
        chk("허가 확인 주석 기록", "LICENSE-CONFIRMED" in html and "신변보호" in html)
        chk("가이드 L2 동행 상담 안내", "이동 구간이 걱정되면 아래 와이드가드 현장 동행 상담을 받아보세요." in html)
        chk("가이드 L3 현장 동행 보호 안내", "필요하면 현장 동행 보호를 상담하세요." in html)

        # 5-c. 변호사법·표시·민감정보
        ftxt = await pg.inner_text("footer")
        chk("푸터 변호사법 면책", "변호사법상 법률사무를 수행하지 않습니다" in ftxt)
        chk("푸터 운영 주체(올뉴철거) 고지",
            "무료 정보 제공 도구" in ftxt and "올뉴(All new)철거" in ftxt
            and all(x in ftxt for x in ["김종연", "354-20-02709", "경기도 고양시 일산동구 중앙로1275번길 60-31"]), ftxt[:120])
        chk("푸터 제휴 상담 별도 서비스 구분",
            "별도 서비스" in ftxt and "사업자가 다릅니다" in ftxt and "제휴 현장 안전 상담" in ftxt)
        chk("푸터 와이드가드 제휴 정보 유지",
            all(x in ftxt for x in ["㈜와이드가드", "김정환", "031-945-2001", "www.wideguard.co.kr", "제2442호"]), ftxt[:80])
        chk("가짜 결제 버튼·유료 판매 문구 없음",
            not any(x in ftxt for x in ["4,900", "4900", "결제하기", "구매하기", "구매 버튼"]))
        chk("canonical = https://ansimlog.kr/",
            await pg.get_attribute('link[rel="canonical"]', "href") == "https://ansimlog.kr/")
        chk("og:url = https://ansimlog.kr/",
            await pg.get_attribute('meta[property="og:url"]', "content") == "https://ansimlog.kr/")
        chk("제휴 상담 라벨", "제휴 현장 안전 상담" in gtxt and "경비업 허가 제2442호" in gtxt)
        chk("민감정보 공용기기 안내",
            "입력 내용은 민감정보일 수 있으므로" in ftxt and "창을 닫아 주세요" in ftxt)
        chk("외부 스크립트·분석 도구 없음",
            await pg.evaluate("[...document.querySelectorAll('script[src],link[href^=http]:not([rel=canonical]),iframe')].length") == 0)
        body_txt = await pg.inner_text("body")
        chk("'위험도 진단' 표현 제거", "위험도 진단" not in body_txt and "위험도 진단" not in (await pg.title()))
        chk("법적 단정 표현 없음", "처벌 대상이 될 수" not in body_txt)
        chk("meta description 개정안 단계 표기",
            "법사위 소위를 통과한" in (await pg.get_attribute('meta[name="description"]', "content") or ""))

        # 6. 터치 타깃 / 가로 넘침 (모바일)
        mob = await b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=3,
                                  is_mobile=True, has_touch=True)
        mp = await mob.new_page()
        mp.on("pageerror", lambda e: report["pageerrors"].append("mobile: " + str(e)))
        await mp.goto(URL, wait_until="load"); await mp.wait_for_timeout(350)
        chk("모바일 가로 스크롤 없음",
            await mp.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"),
            await mp.evaluate("[document.documentElement.scrollWidth, window.innerWidth]"))
        small = await mp.evaluate("""() => {
            const bad=[]; document.querySelectorAll('button, a.btn, .chk, select, textarea, .btn-112').forEach(el=>{
              const r=el.getBoundingClientRect(); if(r.width===0&&r.height===0) return;
              if(r.height < 40) bad.push(el.tagName+':'+(el.textContent||el.id||'').trim().slice(0,18)+':'+Math.round(r.height));
            }); return bad; }""")
        chk("모바일 터치 높이 40px 이상", len(small) == 0, small)
        await mp.screenshot(path=str(OUT/"04-mobile-top.png"))
        await mp.check("#c4"); await mp.check("#c3")
        await mp.locator("#result").scroll_into_view_if_needed(); await mp.wait_for_timeout(200)
        await mp.screenshot(path=str(OUT/"05-mobile-result.png"))
        await mp.locator("#timeline").scroll_into_view_if_needed(); await mp.wait_for_timeout(150)
        await mp.screenshot(path=str(OUT/"06-mobile-timeline.png"))
        await mp.locator("#guard").scroll_into_view_if_needed(); await mp.wait_for_timeout(150)
        await mp.screenshot(path=str(OUT/"07-mobile-guard.png"))
        # 320px 최소폭
        await mp.set_viewport_size({"width": 320, "height": 720}); await mp.wait_for_timeout(250)
        chk("320px 가로 넘침 없음",
            await mp.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"),
            await mp.evaluate("[document.documentElement.scrollWidth, window.innerWidth]"))

        chk("콘솔 에러 없음", len([c for c in report["console"] if c.startswith("error")]) == 0, report["console"])
        chk("페이지 예외 없음", len(report["pageerrors"]) == 0, report["pageerrors"])
        await b.close()

    ok = sum(1 for c in report["checks"] if c["ok"])
    print(json.dumps({"ok": ok, "total": len(report["checks"]), "console": report["console"],
                      "pageerrors": report["pageerrors"]}, ensure_ascii=False, indent=1))
    for c in report["checks"]:
        print(("PASS " if c["ok"] else "FAIL ") + c["name"] + ("  → " + c["detail"] if c["detail"] else ""))
    (OUT/"qa-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")

asyncio.run(main())
