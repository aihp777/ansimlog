"""안심로그 — 7종 제출용 서식 · 유형별 출구 · 무료 개방 · 익명 후기 · SEO 서브페이지 검증 (2026-12-11)

로컬:  python3 qa/verify_upgrade.py
라이브: BASE_URL=https://ansimlog.kr python3 qa/verify_upgrade.py live

검증 범위
 A. 기존 기능 회귀: 7개 유형 카드·체크·원터치 사례·증거 체크·타임라인·첨부(사진/SHA-256)·
    백업(v4 저장·복원, v1 호환)·112 고정 바
 B. 7종 제출용 서식: 서식명·법적 고지(상·하단)·기본정보 빈칸·시간순 표·[증거 N-M]·SHA-256·
    직접 기입 빈칸·서명란
 C. 유형별 출구: 공식 기관(전화번호) + 제휴 상담은 stalking·scene 에서만 강조
 D. 오픈 기념 무료 개방 배지 + 10초 익명 후기 모달(피해 기록 미전송·메일/복사)
 E. SEO 서브페이지 7개: 고유 title/description/og:title/canonical + 기본 유형 선택
 F. 모바일 390/320 가로 넘침 0 · 콘솔 에러 0 · 외부 요청 0 · 저장소 0
"""
import asyncio, json, os, re, pathlib, zlib, struct, urllib.parse, base64
from playwright.async_api import async_playwright

BASE = pathlib.Path('/workspace/work/ansimlog-site')
OUT = BASE / 'qa'
TPL = BASE / 'qa' / 'tmp'
OUT.mkdir(exist_ok=True); TPL.mkdir(exist_ok=True)

LIVE = 'live' in os.environ.get('MODE', '') or os.environ.get('BASE_URL', '') != ''
ROOT_URL = (os.environ.get('BASE_URL') or (BASE / 'index.html').as_uri()).rstrip('/')
SUB_BASE = ROOT_URL if LIVE else ROOT_URL.rsplit('/', 1)[0]
SHOT_DIR = OUT / ('live' if LIVE else 'local')
SHOT_DIR.mkdir(exist_ok=True)

report = {"console": [], "pageerrors": [], "dialogs": [], "checks": []}
def chk(name, cond, detail=""):
    report["checks"].append({"name": name, "ok": bool(cond), "detail": str(detail)[:300]})

SLUGS = {'stalking': 'stalking', 'school': 'school', 'workplace': 'workplace',
         'neighbor': 'noise', 'housing': 'lease', 'online': 'online', 'scene': 'site'}
FORM_NAME = {
  'stalking': '피해 경위서 및 증거 목록표',
  'school': '학교폭력 사안 정리서',
  'workplace': '직장 내 괴롭힘 사실관계 확인서',
  'neighbor': '생활소음·이웃 분쟁 일지',
  'housing': '임대차 하자·보증금 분쟁 통지서',
  'online': '사이버 피해 증거 정리서',
  'scene': '현장 출입·방해 경위 일지',
}
AGENCY = {
  'stalking': ['112', '1366', '132', '대한법률구조공단'],
  'school': ['117', 'Wee센터', '학교폭력대책심의위원회', '1388'],
  'workplace': ['1350', '직장갑질119', '고충처리'],
  'neighbor': ['1661-2642', '환경분쟁조정위원회', '관리사무소'],
  'housing': ['1600-1004', '1533-8119', '전세피해지원센터'],
  'online': ['ECRM', '182', '더치트', '사이버범죄'],
  'scene': ['112', '관할 경찰서', '관리단'],
}
PARTNER_MODES = {'stalking', 'scene'}

LEGAL = '본 문서는 법률 자문이나 소송 서면 대리가 아니며, 이용자 본인이 사실관계를 정리해 제출할 때 참고하는 개인 정리서입니다'

def make_png(w=640, h=420, rgb=(200, 169, 97)):
    raw = b''.join(b'\x00' + bytes(rgb) * w for _ in range(h))
    def chunk(t, d):
        c = struct.pack('>I', len(d)) + t + d
        return c + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    ihdr = struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', ihdr) +
            chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b''))

async def main():
    png = TPL / 'qa-upgrade-shot-1.png'
    png.write_bytes(make_png())

    async with async_playwright() as p:
        b = await p.chromium.launch(args=[
            '--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream',
            '--autoplay-policy=no-user-gesture-required'])
        ctx = await b.new_context(viewport={"width": 1280, "height": 900}, device_scale_factor=2,
                                  accept_downloads=True, permissions=['microphone'])
        pg = await ctx.new_page()
        reqs = []
        pg.on("console", lambda m: report["console"].append(f"{m.type}: {m.text}") if m.type in ("error", "warning") else None)
        pg.on("pageerror", lambda e: report["pageerrors"].append(str(e)))
        pg.on("request", lambda r: reqs.append(r.url))
        def on_dialog(d):
            report["dialogs"].append(d.message)
            asyncio.ensure_future(d.accept())
        pg.on("dialog", on_dialog)

        await pg.goto(ROOT_URL + ('&' if '?' in ROOT_URL else '?') + 'nopop=1', wait_until="load")
        await pg.wait_for_timeout(500)

        async def cur_mode():
            return await pg.evaluate("document.querySelector('.mode-card[aria-pressed=\"true\"]').dataset.mode")
        async def set_mode(mid):
            await pg.click('.mode-card[data-mode="%s"]' % mid)
            await pg.wait_for_timeout(200)
        async def printdoc():
            await pg.evaluate("window.dispatchEvent(new Event('beforeprint'))")
            await pg.wait_for_timeout(200)
            return await pg.inner_text('#printDoc')

        # ═══ A. 공통 구조 · 회귀 ═══
        notice = (await pg.inner_text('.notice')).strip()
        chk("상단 고정 면책·112 안내", '법률 자문·법률 판단·수사 대행이 아닌' in notice and '변호사법상' in notice)
        chk("112 고정 바 tel:112", await pg.get_attribute('.btn-112', 'href') == 'tel:112')
        cards = await pg.locator('.mode-card').count()
        chk("7개 유형 카드", cards == 7, cards)
        chk("기본 선택 = 스토킹", await cur_mode() == 'stalking')
        chk("히어로 무료 개방 배지", '정가' in (await pg.inner_text('#free-line')) and '12월 한정' in (await pg.inner_text('#free-line')))
        chk("출력 영역 무료 배지(4,900원)", '4,900원' in (await pg.inner_text('#free-badge')) and '무료' in (await pg.inner_text('#free-badge')))
        chk("익명 후기 버튼 존재", await pg.locator('#btn-review').count() == 1)

        # ═══ C. 유형별 출구 ═══
        for mid in SLUGS:
            await set_mode(mid)
            rows = (await pg.inner_text('#exit-rows')).replace('\n', ' ')
            chk(f"[{mid}] 출구 기관 안내", all(a in rows for a in AGENCY[mid][:2]), rows[:110])
            partner_hidden = await pg.get_attribute('#exit-partner', 'hidden')
            if mid in PARTNER_MODES:
                chk(f"[{mid}] 제휴 상담 강조", partner_hidden is None and '㈜와이드가드' in (await pg.inner_text('#exit-partner')))
            else:
                chk(f"[{mid}] 제휴 배너 숨김(공식 기관 중심)", partner_hidden is not None)

        # ═══ B. 7종 서식 — 유형 전환 시 서식/고지 ═══
        for mid in SLUGS:
            await set_mode(mid)
            doc = await printdoc()
            chk(f"[{mid}] 서식명 '{FORM_NAME[mid]}'", FORM_NAME[mid] in doc)
            chk(f"[{mid}] 법적 고지 상·하단 2회", doc.count(LEGAL) >= 2, doc.count(LEGAL))
            chk(f"[{mid}] 서명란", '서명' in doc)
            chk(f"[{mid}] 신고·지원 기관 절", all(a in doc for a in AGENCY[mid][:2]))
            chk(f"[{mid}] 바로 기입 빈칸(기본정보)", '기본 정보' in doc)

        # ═══ A(계속). 스토킹 입력 → 서식·증거·첨부 ═══
        await set_mode('stalking')
        await pg.check('#c1'); await pg.check('#c4')
        await pg.wait_for_timeout(200)
        chk("체크 → 결과 표시", '지금' in (await pg.inner_text('#lvl-title')) or len((await pg.inner_text('#lvl-guide')).strip()) > 0)

        await pg.fill('#f-date', '2026-12-01')
        await pg.fill('#f-time', '22:40')
        await pg.fill('#f-place', '집 앞')
        await pg.fill('#f-memo', '밤 10시 40분부터 11시까지 14번 전화. 받지 않자 집 앞에 있다는 문자 3건.')
        await pg.fill('#f-evid', '카톡 캡처 2장 · 휴대폰 원본 보관')
        await pg.set_input_files('#f-photo', str(png))
        await pg.wait_for_timeout(700)
        chk("사진 첨부 대기 목록", await pg.locator('#attach-list li').count() >= 1)
        await pg.click('#btn-add')
        await pg.wait_for_timeout(400)
        chk("사건 1건 추가", (await pg.inner_text('#tl-count')).startswith('1'), await pg.inner_text('#tl-count'))
        chk("타임라인 증거 번호 [증거 1-1]", await pg.locator('#tl-list .ev-photo[aria-label*="증거 1-1"]').count() == 1)
        await pg.click('#tl-list .ev-photo')
        await pg.wait_for_timeout(250)
        cap = await pg.inner_text('#img-view-cap')
        chk("타임라인 SHA-256 표기", 'SHA-256' in cap, cap[:80])
        await pg.click('#img-view-close')
        await pg.wait_for_timeout(150)

        # 증거 체크리스트 1건
        await pg.check('#evd-groups label:first-of-type input')
        await pg.wait_for_timeout(150)
        ev_label = (await pg.inner_text('#evd-groups label:first-of-type')).strip()

        doc = await printdoc()
        chk("서식: 기본정보 빈칸(실명 직접 기입)", '작성자 성명' in doc)
        chk("서식: 시간순 타임라인 반영", '14번 전화' in doc)
        chk("서식: [증거 1-1] 일련번호", '[증거 1-1]' in doc)
        chk("서식: SHA-256 원본 지문", 'SHA-256' in doc)
        chk("서식: 증거 목록표 머리", '증거 번호' in doc and 'SHA-256 원본 지문' in doc)
        chk("서식: 직접 기입 빈칸 행", await pg.locator('#printDoc .blankrow').count() >= 3,
            await pg.locator('#printDoc .blankrow').count())
        chk("서식: 체크한 증거 항목 반영", ev_label.split('\n')[0][:10] in doc)
        chk("서식: 서버 미전송 고지", '서버로 전송되지 않았습니다' in doc)

        # 인쇄 서식 미리보기(PDF)
        await pg.emulate_media(media='print')
        await pg.wait_for_timeout(250)
        await pg.pdf(path=str(SHOT_DIR / 'upgrade-form-stalking-2026-12-11.pdf'), format='A4', print_background=True)
        await pg.screenshot(path=str(SHOT_DIR / 'upgrade-form-stalking-2026-12-11.png'), full_page=True)
        await pg.emulate_media(media='screen')

        # ═══ .html 저장 ═══
        async with pg.expect_download() as d1:
            await pg.click('#btn-save-html')
        dl1 = await d1.value
        fname = dl1.suggested_filename
        chk("서식 파일명 규칙(피해경위서)", bool(re.fullmatch(r"안심로그-피해경위서-\d{8}-\d{4}\.html", fname)), fname)
        f1 = OUT / 'downloads' / 'upgrade-stalking.html'
        f1.parent.mkdir(exist_ok=True)
        await dl1.save_as(str(f1))
        h1 = f1.read_text(encoding='utf-8')
        chk("저장본: 독립 HTML(charset)", h1.startswith('<!doctype html>') and '<meta charset="utf-8">' in h1)
        chk("저장본: 외부 참조 0", not re.findall(r'(?:src|href)\s*=\s*["\']\s*https?:', h1.replace('https://www.wideguard', '')))
        chk("저장본: 서식명·유형", FORM_NAME['stalking'] in h1 and '스토킹·교제폭력' in h1)
        chk("저장본: 법적 고지 2회 이상", h1.count(LEGAL) >= 2)
        chk("저장본: [증거 1-1]·SHA-256", '[증거 1-1]' in h1 and 'SHA-256' in h1)
        chk("저장본: 사진 data URL", h1.count('<img src="data:image/jpeg') >= 1)
        chk("저장본: 후기 버튼 없음(피해기록과 분리)", '익명후기' not in h1)

        # ═══ .txt 저장 ═══
        async with pg.expect_download() as d2:
            await pg.click('#btn-save-txt')
        dl2 = await d2.value
        f2 = OUT / 'downloads' / 'upgrade-stalking.txt'
        await dl2.save_as(str(f2))
        t2 = f2.read_text(encoding='utf-8-sig')
        chk("텍스트: 서식명", FORM_NAME['stalking'] in t2)
        chk("텍스트: 법적 고지", LEGAL in t2)
        chk("텍스트: 증거 번호·SHA", '[증거 1-1]' in t2 and 'SHA-256' in t2)

        # ═══ 백업 v4 저장 ═══
        async with pg.expect_download() as d3:
            await pg.click('#btn-save-json')
        dl3 = await d3.value
        f3 = OUT / 'downloads' / 'upgrade-backup.json'
        await dl3.save_as(str(f3))
        bk = json.loads(f3.read_text(encoding='utf-8'))
        chk("백업: version 4 · mode", bk.get('version') == 4 and bk.get('mode') == 'stalking', bk.get('version'))
        chk("백업: 사건 1건·사진 SHA", len(bk.get('events', [])) == 1 and bool(bk['events'][0]['photos'][0].get('sha256')))

        # ═══ D. 익명 후기 모달 ═══
        await pg.click('#btn-review')
        await pg.wait_for_timeout(300)
        chk("후기 모달 열림", await pg.evaluate("document.getElementById('dlg-review').open") is True)
        rv = await pg.inner_text('#dlg-review')
        chk("후기: 이용 유형 자동 선택", '스토킹·교제폭력' in (await pg.inner_text('#rv-mode')))
        chk("후기: 사건 내용 금지 안내", '사건 내용·이름·연락처' in rv)
        chk("후기: 피해 기록 미전송 명시", '입력하신 피해 기록은 절대 전송되지 않습니다' in rv)
        chk("후기: 자동 전송 없음 안내", '자동 전송되지 않습니다' in rv)
        chk("후기: 메일 제목 [안심로그 익명후기]", urllib.parse.unquote(await pg.get_attribute('#rv-mail', 'href')).startswith('mailto:rokmc520331@naver.com')
            and '[안심로그 익명후기]' in urllib.parse.unquote(await pg.get_attribute('#rv-mail', 'href')))
        await pg.click('#rv-stars .star[data-v="4"]')
        await pg.wait_for_timeout(120)
        chk("후기: 별점 4점 선택", '4점 / 5' in (await pg.inner_text('#rv-star-label')) and
            await pg.locator('#rv-stars .star.on').count() == 4)
        await pg.fill('#rv-text', '순서대로 정리되니 마음이 조금 놓였어요')
        await pg.wait_for_timeout(150)
        mail_href = urllib.parse.unquote(await pg.get_attribute('#rv-mail', 'href'))
        chk("후기: 메일 본문에 별점·소감 반영", '4 / 5' in mail_href and '마음이 조금' in mail_href)
        req_before = len(reqs)
        await pg.click('#rv-copy')
        await pg.wait_for_timeout(350)
        chk("후기: 복사 토스트", '복사' in (await pg.inner_text('#toast')))
        chk("후기: 복사 시 외부 요청 0", len(reqs) == req_before, len(reqs) - req_before)
        await pg.evaluate("document.getElementById('dlg-review').close()")
        await pg.wait_for_timeout(150)

        # ═══ 백업 복원 (v4) + v1 호환 ═══
        await pg.click('#btn-reset')
        await pg.wait_for_timeout(400)
        await pg.set_input_files('#f-import', str(f3))
        await pg.wait_for_timeout(800)
        chk("백업 복원: 사건 1건", (await pg.inner_text('#tl-count')).startswith('1'), await pg.inner_text('#tl-count'))

        v1 = {"app": "안심로그 SafeLog", "type": "ansimlog-backup", "version": 1,
              "checks": {"c1": True}, "events": [
                  {"date": "2026-11-30", "time": "21:00", "place": "직장 정문", "cat": "접근·따라다니기",
                   "memo": "v1 백업 호환 확인용", "evid": ""}]}
        fv1 = TPL / 'v1-backup.json'
        fv1.write_text(json.dumps(v1, ensure_ascii=False), encoding='utf-8')
        await pg.set_input_files('#f-import', str(fv1))
        await pg.wait_for_timeout(700)
        chk("v1 백업 호환 복원(스토킹)", (await pg.inner_text('#tl-count')).startswith('1') and
            'v1 백업 호환' in (await pg.inner_text('#tl-list')))

        # ═══ 모바일 레이아웃 ═══
        for w in (390, 320):
            await pg.set_viewport_size({"width": w, "height": 800})
            await pg.wait_for_timeout(250)
            ow = await pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            chk(f"모바일 {w}px 가로 넘침 0", ow <= 0, ow)
        await pg.set_viewport_size({"width": 1280, "height": 900})
        await pg.wait_for_timeout(200)

        # 스크린샷: 데스크톱 화면 + 출구
        await pg.evaluate("document.querySelector('#exit-box').scrollIntoView()")
        await pg.wait_for_timeout(200)
        await pg.screenshot(path=str(SHOT_DIR / 'upgrade-exit-desktop-2026-12-11.png'))
        await pg.evaluate("document.querySelector('#export').scrollIntoView()")
        await pg.wait_for_timeout(200)
        await pg.screenshot(path=str(SHOT_DIR / 'upgrade-export-desktop-2026-12-11.png'))
        await pg.click('#btn-review'); await pg.wait_for_timeout(300)
        await pg.screenshot(path=str(SHOT_DIR / 'upgrade-review-modal-2026-12-11.png'))
        await pg.evaluate("document.getElementById('dlg-review').close()")

        # ═══ E. SEO 서브페이지 7개 ═══
        titles, descs, ogtitles = [], [], []
        for mid, slug in SLUGS.items():
            url = (f"{SUB_BASE}/{slug}" if LIVE else (BASE / slug / 'index.html').as_uri()) + '?nopop=1'
            page2 = await ctx.new_page()
            errs = []
            page2.on("pageerror", lambda e: errs.append(str(e)))
            await page2.goto(url, wait_until="load")
            await page2.wait_for_timeout(400)
            t = await page2.title()
            d = await page2.get_attribute('meta[name="description"]', 'content')
            og = await page2.get_attribute('meta[property="og:title"]', 'content')
            can = await page2.get_attribute('link[rel="canonical"]', 'href')
            pressed = await page2.evaluate("document.querySelector('.mode-card[aria-pressed=\"true\"]').dataset.mode")
            exit_txt = (await page2.inner_text('#exit-rows')).replace('\n', ' ')
            h1 = (await page2.inner_text('.hero h1')).replace('\n', ' ')
            chk(f"[{slug}] title 고유·유형 반영", bool(t) and '안심로그' in t, t)
            chk(f"[{slug}] canonical = https://ansimlog.kr/{slug}", can == f"https://ansimlog.kr/{slug}", can)
            chk(f"[{slug}] description 고유", bool(d) and len(d) > 40, (d or '')[:60])
            chk(f"[{slug}] og:title 존재", bool(og), og)
            chk(f"[{slug}] 기본 유형 자동 선택 = {mid}", pressed == mid, pressed)
            chk(f"[{slug}] 출구 기관 렌더", all(a in exit_txt for a in AGENCY[mid][:2]), exit_txt[:100])
            chk(f"[{slug}] 콘솔/페이지 예외 0", not errs, errs[:1])
            titles.append(t); descs.append(d); ogtitles.append(og)
            if slug in ('school', 'lease'):
                await page2.screenshot(path=str(SHOT_DIR / f'upgrade-page-{slug}-desktop-2026-12-11.png'), full_page=True)
                await page2.set_viewport_size({"width": 390, "height": 844})
                await page2.wait_for_timeout(250)
                await page2.screenshot(path=str(SHOT_DIR / f'upgrade-page-{slug}-mobile-2026-12-11.png'))
                await page2.set_viewport_size({"width": 1280, "height": 900})
            if slug == 'school':
                await page2.emulate_media(media='print')
                await page2.evaluate("window.dispatchEvent(new Event('beforeprint'))")
                await page2.wait_for_timeout(250)
                await page2.pdf(path=str(SHOT_DIR / 'upgrade-form-school-2026-12-11.pdf'), format='A4', print_background=True)
                await page2.emulate_media(media='screen')
            await page2.close()
        chk("서브페이지 title 7개 모두 다름", len(set(titles)) == 7, len(set(titles)))
        chk("서브페이지 description 7개 모두 다름", len(set(descs)) == 7, len(set(descs)))
        chk("서브페이지 og:title 7개 모두 다름", len(set(ogtitles)) == 7, len(set(ogtitles)))

        # ═══ F. 저장소·외부 요청 ═══
        from urllib.parse import urlparse as _up
        def _internal(u):
            if u.startswith(('file:', 'data:', 'blob:')):
                return True
            return (_up(u).hostname or '') in ('ansimlog.kr', 'www.ansimlog.kr')
        ext = [u for u in reqs if not _internal(u)]
        chk("외부 요청 0 (문서만)", len(ext) == 0, ext[:3])
        store = await pg.evaluate("""JSON.stringify({l:Object.keys(localStorage).length,
            s:Object.keys(sessionStorage).length, c:document.cookie})""")
        chk("localStorage/sessionStorage/cookie 0", json.loads(store) == {"l": 0, "s": 0, "c": ""}, store)
        chk("콘솔 에러 0", len([c for c in report['console'] if c.startswith('error')]) == 0, report['console'][:2])
        chk("페이지 예외 0", len(report['pageerrors']) == 0, report['pageerrors'][:2])

        await b.close()

    passed = sum(1 for c in report['checks'] if c['ok'])
    total = len(report['checks'])
    report['summary'] = {"passed": passed, "total": total, "mode": 'live' if LIVE else 'local'}
    (SHOT_DIR / 'qa-report-upgrade.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f"{passed}/{total} PASS  ({'LIVE' if LIVE else 'LOCAL'})")
    for c in report['checks']:
        if not c['ok']:
            print('  FAIL:', c['name'], '|', c['detail'])
    if report['console']:
        print('  console:', report['console'][:5])
    if report['pageerrors']:
        print('  pageerrors:', report['pageerrors'][:5])

asyncio.run(main())
