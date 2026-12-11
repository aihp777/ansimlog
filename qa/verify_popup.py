"""안심로그 — 오픈 기념 12월 무료·후기 팝업 검증 (2026-12-11)

로컬:  python3 qa/verify_popup.py          (내장 http 서버로 서빙 — 저장소 동작을 실제와 같게)
라이브: BASE_URL=https://ansimlog.kr python3 qa/verify_popup.py live

확인 항목
 1) 메인에서 1.2초 뒤 #dlg-free open
 2) 제목·부제·두 버튼·안내 문구 텍스트
 3) '무료로 시작하기' → 팝업 닫힘 + #modes로 스크롤
 4) '10초 익명 후기' → #dlg-review open
 5) X(닫기) → 저장소 변화 0, 새로고침 시 다시 뜸
 6) '오늘 하루 다시 보지 않기' → localStorage ansimlog_free_pop_day = 오늘 KST 날짜, 새로고침 시 미노출
 7) Date를 내일로 오버라이드 → 다시 노출
 8) Date를 2027-01-01로 오버라이드 → 저장값과 무관하게 미노출
 9) ?nopop=1 → 미노출
10) 서브페이지(/school/index.html)에서도 1.2초 뒤 노출
 + 스크린샷: 데스크톱/모바일 팝업, X 영역, '오늘 하루 다시 보지 않기' 영역, 닫은 뒤 화면, 팝업에서 연 후기 창
"""
import asyncio, datetime, functools, json, os, pathlib, sys, threading, http.server, socketserver
from playwright.async_api import async_playwright

BASE = pathlib.Path('/workspace/work/ansimlog-site')
OUT = BASE / 'qa'
LIVE = 'live' in os.environ.get('MODE', '') or os.environ.get('BASE_URL', '') != ''
SHOT = OUT / ('live' if LIVE else 'local')
SHOT.mkdir(exist_ok=True)

KST = datetime.timezone(datetime.timedelta(hours=9))
today_kst = datetime.datetime.now(KST).strftime('%Y-%m-%d')

report = {"checks": [], "console": [], "pageerrors": []}
def chk(name, cond, detail=""):
    report["checks"].append({"name": name, "ok": bool(cond), "detail": str(detail)[:300]})

FREE_NOTE = ("'닫기'는 이번 화면에서만, '오늘 하루 다시 보지 않기'는 이 기기에 날짜만 기억합니다. "
             "사건 기록은 저장하거나 전송하지 않습니다.")
FREE_KEEP = "사진 기록은 서버로 전송되지 않고 자동 저장도 하지 않습니다."
FREE_KEEP = "사건 기록은 서버로 전송되지 않고 자동 저장도 하지 않습니다."

def date_mock(iso):
    """Date를 고정 시각으로 바꾸는 init script (new Date()·Date.now 모두 대응)."""
    return """(() => {
      const __FIX = new Date(%s).getTime();
      const _D = Date;
      function MockDate(...a){ if(!new.target) return new _D(__FIX).toString(); return a.length ? new _D(...a) : new _D(__FIX); }
      MockDate.prototype = _D.prototype;
      MockDate.now = () => __FIX;
      MockDate.parse = _D.parse; MockDate.UTC = _D.UTC;
      window.Date = MockDate;
    })()""" % json.dumps(iso)

def q(root, extra):
    return root + ('&' if '?' in root else '?') + extra

async def pop_state(pg):
    return await pg.evaluate("""() => { const d = document.getElementById('dlg-free');
        return {open: !!(d && d.open), ss: sessionStorage.length, ls: localStorage.length,
                day: localStorage.getItem('ansimlog_free_pop_day'), cookie: document.cookie}; }""")

def serve_local():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(BASE))
    class Q(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **k): super().__init__(*a, directory=str(BASE), **k)
        def log_message(self, *a): pass
    srv = socketserver.TCPServer(("127.0.0.1", 0), Q)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"

async def main():
    global ROOT
    srv = None
    if LIVE:
        ROOT = (os.environ.get('BASE_URL') or 'https://ansimlog.kr').rstrip('/')
    else:
        srv, ROOT = serve_local()
    print("대상:", ROOT, "\n")

    async with async_playwright() as p:
        b = await p.chromium.launch()

        # ═══ 1. 데스크톱: 지연 노출·텍스트·포커스 ═══
        ctx = await b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
        pg = await ctx.new_page()
        pg.on("console", lambda m: report["console"].append(f"{m.type}: {m.text}") if m.type in ("error", "warning") else None)
        pg.on("pageerror", lambda e: report["pageerrors"].append(str(e)))
        await pg.goto(q(ROOT, 'popupqa=1'), wait_until="load")
        await pg.wait_for_timeout(500)
        early = await pop_state(pg)
        chk("로드 0.5초 시점엔 아직 닫힘(1.2초 지연)", early["open"] is False, early)
        await pg.wait_for_timeout(1000)
        st = await pop_state(pg)
        chk("1.2초 뒤 #dlg-free open", st["open"] is True, st)

        title = (await pg.inner_text('#dlg-free-title')).strip()
        sub = (await pg.inner_text('#dlg-free .fp-sub')).strip().replace("\n", " ")
        start_txt = (await pg.inner_text('#fp-start')).strip()
        review_txt = (await pg.inner_text('#fp-review')).strip()
        today_txt = (await pg.inner_text('#fp-hide-today')).strip()
        body = (await pg.inner_text('#dlg-free')).replace("\n", " ")
        chk("제목 텍스트", title == "🎁 12월 한정, 전 기능 무료", title)
        chk("부제 텍스트", "정가 4,900원 → 지금 0원" in sub, sub)
        chk("요점 1 (서식 7종)", "제출용 정식 서식 7종(경찰·학교·회사·집주인 제출용)" in body)
        chk("요점 2 (증거 목록표·SHA-256)", "증거 목록표 + 원본 SHA-256 지문" in body)
        chk("요점 3 (인쇄/PDF·백업)", "인쇄/PDF · 이어쓰기 백업까지 무료" in body)
        chk("주 버튼 텍스트", start_txt == "무료로 시작하기", start_txt)
        chk("보조 버튼 텍스트", review_txt == "10초 익명 후기", review_txt)
        chk("'오늘 하루 다시 보지 않기' 버튼 텍스트", today_txt == "오늘 하루 다시 보지 않기", today_txt)
        chk("안내 문구(닫기/오늘 하루 의미·사건 기록)", FREE_NOTE in body)
        chk("안내 문구(서버 전송·자동 저장 없음)", FREE_KEEP in body)
        chk("닫기 X aria-label", await pg.get_attribute('#dlg-free .fp-close', 'aria-label') == "팝업 닫기")
        chk("제목 연결(aria-labelledby)", await pg.get_attribute('#dlg-free', 'aria-labelledby') == 'dlg-free-title')
        chk("최초 방문 저장소 0", [st['ss'], st['ls'], st['cookie']] == [0, 0, ''], st)
        chk("열릴 때 포커스가 팝업 안", await pg.evaluate("!!(document.activeElement && document.activeElement.closest('#dlg-free'))"))
        chk("대화상자 modal 표시", await pg.evaluate("document.getElementById('dlg-free').matches(':modal')"))

        box = await pg.locator('#dlg-free').bounding_box()
        await pg.screenshot(path=str(SHOT / 'popup-desktop-1440x900-2026-12-11.png'))
        await pg.locator('#dlg-free .fp-close').screenshot(path=str(SHOT / 'popup-desktop-close-x-2026-12-11.png'))
        await pg.locator('#fp-hide-today').screenshot(path=str(SHOT / 'popup-desktop-hide-today-2026-12-11.png'))
        await pg.screenshot(path=str(SHOT / 'popup-desktop-bottom-2026-12-11.png'),
                            clip={"x": box["x"], "y": box["y"] + box["height"] * 0.42,
                                  "width": box["width"], "height": box["height"] * 0.58})

        # ═══ 2. X 닫기 → 저장 없음 → 새로고침 시 다시 노출 / ESC도 저장 없음 ═══
        await pg.click('#dlg-free .fp-close'); await pg.wait_for_timeout(250)
        st = await pop_state(pg)
        chk("X로 팝업 닫힘", st["open"] is False, st)
        chk("X 닫기 후 저장소 변화 0", [st['ss'], st['ls'], st['cookie'], st['day']] == [0, 0, '', None], st)
        await pg.screenshot(path=str(SHOT / 'popup-desktop-closed-2026-12-11.png'))
        await pg.reload(wait_until="load"); await pg.wait_for_timeout(1500)
        chk("X 닫고 새로고침하면 다시 노출", (await pop_state(pg))["open"] is True)
        await pg.keyboard.press('Escape'); await pg.wait_for_timeout(250)
        st = await pop_state(pg)
        chk("ESC로 닫힘·저장 없음", st["open"] is False and st["ls"] == 0, st)

        # ═══ 3. 주 버튼 → 닫힘 + #modes 스크롤 ═══
        await pg.reload(wait_until="load"); await pg.wait_for_timeout(1500)
        await pg.click('#fp-start'); await pg.wait_for_timeout(1300)
        st = await pop_state(pg)
        geo = await pg.evaluate("""() => { const m = document.getElementById('modes').getBoundingClientRect();
            return {top: Math.round(m.top), y: Math.round(window.scrollY)}; }""")
        chk("'무료로 시작하기'로 팝업 닫힘", st["open"] is False, st)
        chk("'무료로 시작하기' 후 #modes로 스크롤", geo["y"] > 100 and -140 <= geo["top"] <= 220, geo)

        # ═══ 4. 보조 버튼 → 후기 창 ═══
        await pg.reload(wait_until="load"); await pg.wait_for_timeout(1500)
        await pg.click('#fp-review'); await pg.wait_for_timeout(450)
        rv = await pg.evaluate("""() => { const f = document.getElementById('dlg-free'), r = document.getElementById('dlg-review');
            return {free: !!(f && f.open), review: !!(r && r.open)}; }""")
        chk("'10초 익명 후기' → #dlg-review open", rv["review"] is True, rv)
        chk("'10초 익명 후기' → #dlg-free 닫힘", rv["free"] is False, rv)
        await pg.screenshot(path=str(SHOT / 'popup-desktop-review-from-popup-2026-12-11.png'))
        await pg.evaluate("document.getElementById('dlg-review').close()")

        # ═══ 5. '오늘 하루 다시 보지 않기' ═══
        await pg.reload(wait_until="load"); await pg.wait_for_timeout(1500)
        await pg.click('#fp-hide-today'); await pg.wait_for_timeout(300)
        st = await pop_state(pg)
        chk("팝업 닫힘", st["open"] is False, st)
        chk("localStorage[ansimlog_free_pop_day] = 오늘 KST 날짜", st["day"] == today_kst, [st["day"], today_kst])
        chk("날짜 형식 YYYY-MM-DD", bool(st["day"]) and len(st["day"]) == 10 and st["day"][4] == '-' and st["day"][7] == '-', st["day"])
        chk("sessionStorage·cookie 미사용", st["ss"] == 0 and st["cookie"] == '', st)
        await pg.reload(wait_until="load"); await pg.wait_for_timeout(1500)
        chk("'오늘 하루' 후 새로고침 시 미노출", (await pop_state(pg))["open"] is False)

        # ═══ 6. 내일 날짜로 오버라이드 → 다시 노출 ═══
        tomorrow = (datetime.datetime.now(KST) + datetime.timedelta(days=1)).strftime('%Y-%m-%dT09:00:00+09:00')
        ctx2 = await b.new_context(viewport={"width": 1440, "height": 900})
        await ctx2.add_init_script("try { localStorage.setItem('ansimlog_free_pop_day', %s); } catch(e){}" % json.dumps(today_kst))
        await ctx2.add_init_script(date_mock(tomorrow))
        pg2 = await ctx2.new_page()
        pg2.on("pageerror", lambda e: report["pageerrors"].append("tomorrow: " + str(e)))
        await pg2.goto(q(ROOT, 'popupqa=1'), wait_until="load")
        await pg2.wait_for_timeout(1500)
        st = await pop_state(pg2)
        chk("날짜가 내일로 바뀌면 다시 노출", st["open"] is True, st)
        chk("저장값은 그대로 유지", st["day"] == today_kst, [st["day"], today_kst])

        # ═══ 7. 2027-01-01 → 저장값 무관 미노출 ═══
        ctx3 = await b.new_context(viewport={"width": 1440, "height": 900})
        await ctx3.add_init_script("try { localStorage.setItem('ansimlog_free_pop_day', '2026-12-30'); } catch(e){}")
        await ctx3.add_init_script(date_mock('2027-01-01T09:00:00+09:00'))
        pg3 = await ctx3.new_page()
        pg3.on("pageerror", lambda e: report["pageerrors"].append("2027: " + str(e)))
        await pg3.goto(q(ROOT, 'popupqa=1'), wait_until="load")
        await pg3.wait_for_timeout(1500)
        st = await pop_state(pg3)
        chk("2027-01-01 이후 영구 미노출(저장값 무관)", st["open"] is False, st)

        # ═══ 8. ?nopop=1 / 해시 딥링크 ═══
        ctx4 = await b.new_context(viewport={"width": 1440, "height": 900})
        pg5 = await ctx4.new_page()
        pg5.on("pageerror", lambda e: report["pageerrors"].append("nopop: " + str(e)))
        await pg5.goto(q(ROOT, 'nopop=1'), wait_until="load")
        await pg5.wait_for_timeout(1500)
        st = await pop_state(pg5)
        chk("?nopop=1 미노출", st["open"] is False, st)
        chk("?nopop=1 저장소 0", [st['ss'], st['ls'], st['cookie']] == [0, 0, ''], st)
        await pg5.goto(q(ROOT, 'nopop=0') + '#export', wait_until="load")
        await pg5.wait_for_timeout(1500)
        chk("URL 해시(딥링크) 있으면 미노출", (await pop_state(pg5))["open"] is False)

        # ═══ 9. 모바일 390×844 하단 시트 ═══
        mob = await b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=3, is_mobile=True, has_touch=True)
        mp = await mob.new_page()
        mp.on("pageerror", lambda e: report["pageerrors"].append("mobile: " + str(e)))
        await mp.goto(q(ROOT, 'popupqa=1'), wait_until="load")
        await mp.wait_for_timeout(1500)
        st = await pop_state(mp)
        chk("모바일에서도 노출", st["open"] is True, st)
        geo = await mp.evaluate("""() => { const d = document.getElementById('dlg-free').getBoundingClientRect();
            return {w: Math.round(d.width), bottom: Math.round(window.innerHeight - d.bottom),
                    left: Math.round(d.left), vw: window.innerWidth}; }""")
        chk("모바일 하단 시트(폭 100%·하단 밀착)", geo["w"] == geo["vw"] and geo["bottom"] == 0 and geo["left"] == 0, geo)
        chk("모바일 가로 스크롤 없음", await mp.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"))
        mbox = await mp.locator('#dlg-free').bounding_box()
        await mp.screenshot(path=str(SHOT / 'popup-mobile-390x844-2026-12-11.png'))
        await mp.screenshot(path=str(SHOT / 'popup-mobile-bottom-2026-12-11.png'),
                            clip={"x": 0, "y": max(0, mbox["y"] + mbox["height"] * 0.42), "width": 390,
                                  "height": min(844 - max(0, mbox["y"] + mbox["height"] * 0.42), mbox["height"] * 0.58)})
        await mp.locator('#fp-hide-today').screenshot(path=str(SHOT / 'popup-mobile-hide-today-2026-12-11.png'))
        await mp.locator('#dlg-free .fp-close').screenshot(path=str(SHOT / 'popup-mobile-close-x-2026-12-11.png'))

        # ═══ 10. 서브페이지 /school ═══
        sub_url = (ROOT + '/school' if LIVE else ROOT + '/school/index.html') + '?popupqa=1'
        await pg5.goto(sub_url, wait_until="load")
        await pg5.wait_for_timeout(1500)
        st = await pop_state(pg5)
        pressed = await pg5.evaluate("document.querySelector('.mode-card[aria-pressed=\"true\"]').dataset.mode")
        chk("서브페이지(/school)에서도 1.2초 뒤 노출", st["open"] is True, st)
        chk("서브페이지 기본 유형 school 유지", pressed == 'school', pressed)
        await pg5.screenshot(path=str(SHOT / 'popup-subpage-school-2026-12-11.png'))

        chk("콘솔 에러·경고 0", len(report["console"]) == 0, report["console"][:3])
        chk("페이지 예외 0", len(report["pageerrors"]) == 0, report["pageerrors"][:3])
        await b.close()

    if srv: srv.shutdown()
    ok = [c for c in report["checks"] if c["ok"]]
    for c in report["checks"]:
        print(("PASS  " if c["ok"] else "FAIL  ") + c["name"] + (("  → " + c["detail"]) if c["detail"] else ""))
    print(f"\n결과: {len(ok)}/{len(report['checks'])} 통과\n스크린샷: {SHOT}")
    sys.exit(0 if len(ok) == len(report["checks"]) else 1)

asyncio.run(main())
