"""안심로그 7개 유형 카테고리 개편 — 라이브 검증 (2026-12-09, https://ansimlog.kr/)

검증 범위
 1) 7개 카테고리 카드·기본 선택·전환 (스토킹·교제폭력 / 학교폭력 / 직장 내 괴롭힘 /
    층간소음·이웃 / 전세·임대차 / 악플·온라인 사기 / 현장·점유·출입)
 2) 카테고리별 체크리스트·원터치 사례 템플릿(3종, 학교폭력 18종)·증거 체크리스트·기관 안내
 3) 행동 지침형(학교폭력 등) / 위험 단계형(스토킹) 결과
 4) 요약표(.html)·텍스트(.txt)·백업(.json)에 mode 반영 + 기존 백업(v1, mode 없음) 호환
 5) 보호자 확인 게이트, [ ] 빈칸 경고, 익명 ○○ 기본값, 금지 표현 0건
 6) 모바일 390/320 가로 넘침 0 · 터치 44px · 콘솔 에러 0 · 외부 요청 0 · 저장소 0
"""
import asyncio, json, re, pathlib, hashlib, zlib, struct, io, wave, base64
from playwright.async_api import async_playwright

BASE = pathlib.Path('/workspace/work/ansimlog-site')
OUT = BASE / 'qa' / 'live'
OUT.mkdir(exist_ok=True)
URL = 'https://ansimlog.kr/?nopop=1'   # 팝업 미노출 고정

report = {"url": URL, "console": [], "pageerrors": [], "dialogs": [], "checks": []}

def chk(name, cond, detail=""):
    report["checks"].append({"name": name, "ok": bool(cond), "detail": str(detail)})

MODES = ['stalking','school','workplace','neighbor','housing','online','scene']

EXPECT = {
  'stalking': dict(label='스토킹·교제폭력', checks=13, tpl=3, hot=['112','1366'],
                   inst=['112','1366'], guard='출퇴근·법원 동행'),
  'school':   dict(label='학교폭력 (학부모)', checks=11, tpl=18, hot=['112','117','1388','132'],
                   inst=['교육지원청','전담기구','117','1388'], guard='학교 안심동행'),
  'workplace':dict(label='직장 내 괴롭힘', checks=9, tpl=3, hot=['1350','112'],
                   inst=['1350','고충처리'], guard='퇴근길'),
  'neighbor': dict(label='층간소음·이웃 분쟁', checks=9, tpl=3, hot=['16612642','112'],
                   inst=['1661-2642','관리사무소'], guard='주거지 안전'),
  'housing':  dict(label='전세·임대차·하자 분쟁', checks=9, tpl=3, hot=['16001004','132'],
                   inst=['1600-1004','132'], guard='명도'),
  'online':   dict(label='악플·협박·온라인 사기', checks=9, tpl=3, hot=['182','112'],
                   inst=['182','방송통신심의위원회'], guard='대면 접촉'),
  'scene':    dict(label='현장·점유·출입 분쟁', checks=9, tpl=3, hot=['112','0319452001'],
                   inst=['시설경비','이주관리'], guard='시설경비'),
}

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=[
            '--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream',
            '--autoplay-policy=no-user-gesture-required'])
        ctx = await b.new_context(viewport={"width":1280,"height":900}, device_scale_factor=2,
                                  accept_downloads=True, permissions=['microphone'])
        pg = await ctx.new_page()
        pg.on("console", lambda m: report["console"].append(f"{m.type}: {m.text}") if m.type in ("error","warning") else None)
        pg.on("pageerror", lambda e: report["pageerrors"].append(str(e)))
        def on_dialog(d):
            report["dialogs"].append(d.message)
            asyncio.ensure_future(d.accept())
        pg.on("dialog", on_dialog)
        reqs = []
        pg.on("request", lambda r: reqs.append(r.url))
        await pg.goto(URL, wait_until="load")
        await pg.wait_for_timeout(400)

        async def cur_mode():
            return await pg.evaluate("document.querySelector('.mode-card[aria-pressed=\"true\"]').dataset.mode")
        async def set_mode(mid, wait=180):
            await pg.click('.mode-card[data-mode="%s"]' % mid)
            await pg.wait_for_timeout(wait)
        async def clear_checks():
            await pg.evaluate("""(()=>{document.querySelectorAll('#check-groups .chk input').forEach(i=>{
                i.checked=false; i.dispatchEvent(new Event('change',{bubbles:true}));});})()""")
            await pg.wait_for_timeout(80)
        async def tick(ids):
            for i in ids:
                await pg.check('#' + i)
            await pg.wait_for_timeout(90)

        # ── A. 공통 구조 ──────────────────────────────
        notice = (await pg.inner_text('.notice')).strip()
        chk("상단 고정 안내 문구", "법률 자문·법률 판단·수사 대행이 아닌 개인 기록 정리 보조 도구" in notice and "112" in notice, notice[:80])
        chk("상단 변호사법 면책 고지", "변호사법상 법률사무를 수행하지 않습니다" in notice)
        chk("112 버튼 tel 링크", await pg.get_attribute('.btn-112','href') == 'tel:112')
        chk("sticky 고정", await pg.evaluate("getComputedStyle(document.querySelector('.notice')).position") == 'sticky')
        chk("문서 제목에 7개 유형 반영", '7개 유형' in (await pg.title()), await pg.title())
        desc = await pg.get_attribute('meta[name="description"]','content') or ''
        chk("meta description: 7개 유형·개정안 반영",
            '7개 유형' in desc and '법사위 소위를 통과한' in desc, desc[:100])
        chk("canonical = https://ansimlog.kr/", await pg.get_attribute('link[rel="canonical"]','href') == 'https://ansimlog.kr/')
        chk("og:url = https://ansimlog.kr/", await pg.get_attribute('meta[property="og:url"]','content') == 'https://ansimlog.kr/')

        cards = await pg.eval_on_selector_all('.mode-card', "els=>els.map(e=>[e.dataset.mode, e.getAttribute('aria-pressed')])")
        chk("카테고리 카드 7개", len(cards) == 7, cards)
        chk("카테고리 순서·기본 선택(스토킹)",
            [c[0] for c in cards] == MODES and cards[0][1] == 'true', cards)
        labels = await pg.eval_on_selector_all('.mode-card b', "els=>els.map(e=>e.textContent)")
        chk("카테고리 이름 7종", labels == [EXPECT[m]['label'] for m in MODES], labels)
        nav = await pg.eval_on_selector_all('.quicknav a', "els=>els.map(e=>e.getAttribute('href'))")
        chk("퀵 내비 4단계 링크", nav == ['#modes','#check','#timeline','#export'], nav)
        chk("퀵 내비 저장 파일 불러오기", await pg.locator('#btn-nav-load').count() == 1)
        chk("첫 화면 카테고리 그리드가 히어로 바로 아래",
            await pg.evaluate("""(()=>{const hero=document.querySelector('.hero').getBoundingClientRect().bottom;
              const mm=document.getElementById('modes').getBoundingClientRect().top;
              const ck=document.getElementById('check').getBoundingClientRect().top;
              return mm>=hero-2 && mm<ck;})()"""))

        # ── B. 카테고리별 데이터 ──────────────────────
        for mid in MODES:
            e = EXPECT[mid]
            await set_mode(mid)
            n = await pg.locator('#check-groups .chk input').count()
            chk(f"[{mid}] 체크 항목 {e['checks']}개", n == e['checks'], n)
            t = await pg.locator('.tpl-btn').count()
            chk(f"[{mid}] 원터치 사례 {e['tpl']}종", t == e['tpl'], t)
            ev = await pg.locator('.evd input').count()
            chk(f"[{mid}] 증거 체크리스트 5개 이상", ev >= 5, ev)
            hrefs = await pg.eval_on_selector_all('#hotlines a', "els=>els.map(e=>e.getAttribute('href'))")
            chk(f"[{mid}] 신고·상담 tel 링크", all(('tel:' + h) in hrefs for h in e['hot']), hrefs)
            inst = await pg.inner_text('#inst')
            chk(f"[{mid}] 기관·신고처 안내", all(k in inst for k in e['inst']), inst[:120])
            gtitle = await pg.inner_text('#guard-title')
            chk(f"[{mid}] 안전 상담 카드 맥락 문구", e['guard'] in gtitle, gtitle)
            chk(f"[{mid}] 카드 선택 상태 표시", await pg.locator('.mode-card[data-mode="%s"][aria-pressed="true"]' % mid).count() == 1)
            chk(f"[{mid}] 모드 리드 문구", len(await pg.inner_text('#mode-lead')) > 20)

        # 학교폭력 전용 UI
        await set_mode('school')
        chk("학교폭력: 보호자 확인 체크박스 노출", await pg.is_visible('#guardian-box') and await pg.locator('#chk-guardian').count() == 1)
        chk("학교폭력: 학교 통보 여부 필드 노출", await pg.is_visible('#f-report-field'))
        chk_text = await pg.inner_text('#check')
        chk("학교폭력: 117·1388·전담기구·교육지원청 표기",
            all(x in chk_text for x in ['117','1388','전담기구','교육지원청']), chk_text[:40])
        chk("학교폭력: 학폭위는 교육지원청 명시", '학폭위는 교육지원청' in (await pg.inner_text('#check-note')))
        chk("학교폭력: 전담기구는 학교 명시", '전담기구는 학교' in (await pg.inner_text('#check-note')))
        await set_mode('stalking')
        chk("다른 카테고리: 보호자 확인 숨김", await pg.is_hidden('#guardian-box'))
        chk("다른 카테고리: 학교 통보 필드 숨김", await pg.is_hidden('#f-report-field'))

        # ── C. 전환 시 상태 격리 ──────────────────────
        await set_mode('school')
        await pg.check('#s5'); await pg.wait_for_timeout(100)
        await set_mode('workplace'); await set_mode('school')
        chk("카테고리 전환 후 체크 유지", await pg.is_checked('#s5'))
        await pg.click('#btn-sample'); await pg.wait_for_timeout(180)
        chk("학교폭력 샘플 2건", '2건' in (await pg.inner_text('#tl-count')), await pg.inner_text('#tl-count'))
        await set_mode('stalking')
        chk("카테고리별 기록 분리(스토킹 0건)", '0건' in (await pg.inner_text('#tl-count')), await pg.inner_text('#tl-count'))
        await set_mode('school')
        chk("학교폭력 기록 유지(2건)", '2건' in (await pg.inner_text('#tl-count')))

        # ── D. 원터치 사례 템플릿 ────────────────────
        titles = await pg.eval_on_selector_all('.tpl-btn', "els=>els.map(e=>e.textContent)")
        chk("학교폭력 사례 18종 중복 없음", len(titles) == 18 and len(set(titles)) == 18, len(titles))
        tpl_txt = await pg.evaluate("MODES.school.templates.map(t=>t.memo+' '+t.evid+' '+t.title).join(' | ')")
        chk("사례 초안에 [ ] 빈칸 사용", tpl_txt.count('[ ]') >= 40, tpl_txt.count('[ ]'))
        chk("사례 초안에 가해/피해 학생 ○○ 표기", '○○' in tpl_txt)
        chk("사례 초안 금지 표현 0건",
            not any(x in tpl_txt for x in ['처분 예상','손해배상 청구 가능','학폭 아님','승소','인정됩니다','확실합니다']))
        chk("사례 안내 배너", '예시 문장입니다' in (await pg.inner_text('#tpl-banner')))
        await pg.click('.tpl-btn'); await pg.wait_for_timeout(200)
        chk("사례 미리보기 시트 열림", await pg.is_visible('#tpl-preview'))
        chk("미리보기 문장 표시", '[ ]' in (await pg.inner_text('#tpl-draft')))
        await pg.click('#tpl-apply'); await pg.wait_for_timeout(200)
        memo = await pg.input_value('#f-memo')
        place = await pg.input_value('#f-place')
        cat = await pg.input_value('#f-cat')
        caret = await pg.evaluate("document.getElementById('f-memo').selectionStart")
        chk("사례 적용: 장소·유형·메모 채움", place != '' and cat == '사이버폭력' and '[ ]' in memo, [place, cat, memo[:24]])
        chk("사례 적용: 첫 [ ] 빈칸에 커서", caret == memo.index('[ ]') + 1, [caret, memo.index('[ ]')])
        chk("사례 적용 후 미리보기 닫힘", await pg.is_hidden('#tpl-preview'))

        # 다른 카테고리는 한 번에 채움(미리보기 없이)
        await set_mode('stalking')
        await pg.evaluate("document.getElementById('f-memo').value=''")
        await pg.click('.tpl-btn'); await pg.wait_for_timeout(200)
        chk("스토킹 사례: 한 번 클릭으로 폼 채움", (await pg.input_value('#f-memo')) != '' and await pg.is_hidden('#tpl-preview'))
        chk("스토킹 사례: 유형 자동 선택", (await pg.input_value('#f-cat')) == '전화·문자·SNS 연락', await pg.input_value('#f-cat'))

        # ── E. 결과 단계 ──────────────────────────────
        await set_mode('school')
        await clear_checks()
        chk("학교폭력 0개 → 점검 전", await pg.get_attribute('#result','data-step') == 'none',
            await pg.inner_text('#lvl-badge'))
        await tick(['s5'])
        chk("학교폭력 1개 → 기록부터", await pg.get_attribute('#result','data-step') == 'log',
            await pg.inner_text('#lvl-badge'))
        await tick(['s2'])
        chk("학교폭력 2개 → 오늘 안에", await pg.get_attribute('#result','data-step') == 'today',
            await pg.inner_text('#lvl-badge'))
        await tick(['s6'])
        chk("학교폭력 긴급 항목 → 지금 바로", await pg.get_attribute('#result','data-step') == 'now',
            await pg.inner_text('#lvl-badge'))
        rtxt = await pg.inner_text('#result')
        chk("학교폭력: 위험등급(L0~L3) 대신 행동 지침", '고위험' not in rtxt and '위험도' not in rtxt, rtxt[:40])
        chk("학교폭력: 긴급 시 112·117 안내", '112' in rtxt and '117' in rtxt)

        await set_mode('stalking')
        await clear_checks()
        chk("스토킹 0개 → 진단 전", await pg.get_attribute('#result','data-level') == '0')
        await tick(['c4']); chk("스토킹 1개(현행) → 🟢 주의", await pg.get_attribute('#result','data-level') == '1')
        await tick(['c1']); chk("스토킹 2개 → 🟢 주의", await pg.get_attribute('#result','data-level') == '1')
        await tick(['c3']); chk("스토킹 3개 → 🟡 경고", await pg.get_attribute('#result','data-level') == '2')
        await tick(['c8','a1']); chk("스토킹 개정 포함(점수6) → 🔴 고위험", await pg.get_attribute('#result','data-level') == '3')
        await clear_checks()
        await tick(['c6']); chk("스토킹 주거침입 단독 → 🟡 경고", await pg.get_attribute('#result','data-level') == '2')
        await clear_checks()
        await tick(['a1','a2']); chk("스토킹 개정 2개 → 🟡 경고", await pg.get_attribute('#result','data-level') == '2')
        await tick(['a4']); chk("스토킹 반려동물+개정3 → 🔴", await pg.get_attribute('#result','data-level') == '3')
        await clear_checks()
        chk("스토킹: 현행 8 + 개정 5 유지",
            await pg.locator('#check-groups .chk input').count() == 13)
        chk("스토킹: 개정 배지 표시", await pg.locator('.badge-amend').count() == 1)

        # ── F. 증거 체크리스트 → 요약표 ────────────────
        await pg.locator('.evd input').first.check()
        await pg.wait_for_timeout(100)
        ev_label = await pg.eval_on_selector('.evd input:checked', "e=>e.closest('label').querySelector('span').textContent")
        chk("증거 체크 시 라벨 강조", await pg.locator('.evd label.on').count() >= 1)
        await pg.fill('#f-name','김OO')
        await pg.click('#btn-sample'); await pg.wait_for_timeout(200)
        await pg.click('#btn-print'); await pg.wait_for_timeout(400)
        doc = await pg.inner_text('#printDoc')
        chk("스토킹 요약표 제목", '스토킹 피해 증거 기록 정리표' in doc)
        chk("스토킹 표지 메타 5행", await pg.locator('#printDoc .cover .meta tr').count() == 5,
            await pg.locator('#printDoc .cover .meta tr').count())
        chk("스토킹 표지 작성자 반영", '김OO' in doc)
        chk("스토킹 사건 2건 표", await pg.locator('#printDoc .list tbody tr').count() == 2)
        chk("스토킹 표 머리 5열(연번 포함)", await pg.locator('#printDoc .list thead th').count() == 5,
            await pg.locator('#printDoc .list thead th').count())
        chk("스토킹 표 머리·행 열 수 일치",
            await pg.evaluate("document.querySelector('#printDoc .list thead').children[0].children.length === document.querySelector('#printDoc .list tbody tr').children.length"))
        chk("증거 체크 항목이 요약표에 반영", ev_label[:12] in doc, ev_label[:24])
        chk("요약표 기관·신고처", '기관·신고처' in doc and '1366' in doc)
        chk("요약표 법적 고지", '법률 자문이나 수사기관의 판단을 대신하지 않습니다' in doc and '변호사법상 법률사무를 수행하지 않습니다' in doc)
        chk("요약표 서버 미전송 고지", '서버로 전송되지 않았습니다' in doc)

        # ── G. 파일 저장·복원 (스토킹) ─────────────────
        await tick(['c4','c1'])
        DL = OUT / 'downloads'; DL.mkdir(exist_ok=True)
        dls = []
        pg.on('download', lambda d: dls.append(d.suggested_filename))

        async with pg.expect_download() as d1:
            await pg.click('#btn-save-html')
        dl1 = await d1.value
        chk("요약표 파일명 규칙", bool(re.fullmatch(r"안심로그-요약표-\d{8}-\d{4}\.html", dl1.suggested_filename)), dl1.suggested_filename)
        f1 = DL / 'ansimlog-doc.html'; await dl1.save_as(str(f1))
        h1 = f1.read_text(encoding='utf-8')
        chk("요약표 파일: 독립 HTML", h1.startswith('<!doctype html>') and '<meta charset="utf-8">' in h1)
        chk("요약표 파일: 외부 참조 0", not re.findall(r'(?:src|href)\s*=\s*["\']\s*https?:', h1))
        chk("요약표 파일: 카테고리 제목 포함", '스토킹 피해 증거 기록 정리표' in h1 and '스토킹·교제폭력' in h1)
        fp = await ctx.new_page()
        ferrs = []
        fp.on('pageerror', lambda e: ferrs.append(str(e)))
        await fp.goto(f1.as_uri(), wait_until='load'); await fp.wait_for_timeout(200)
        chk("요약표 파일: 오프라인 렌더(2행)", await fp.locator('.list tbody tr').count() == 2, ferrs)
        await fp.screenshot(path=str(OUT/'13-file-doc-view.png'), full_page=True)
        await fp.close()

        async with pg.expect_download() as d2:
            await pg.click('#btn-save-txt')
        dl2 = await d2.value
        f2 = DL / 'ansimlog-record.txt'; await dl2.save_as(str(f2))
        b2 = f2.read_bytes()
        chk("텍스트 파일명 규칙", bool(re.fullmatch(r"안심로그-기록-\d{8}-\d{4}\.txt", dl2.suggested_filename)))
        chk("텍스트: UTF-8 BOM", b2[:3] == b'\xef\xbb\xbf')
        t2 = b2.decode('utf-8-sig')
        chk("텍스트: 카테고리·기관 안내 포함",
            '카테고리: 스토킹·교제폭력' in t2 and '기관·신고처' in t2 and '1366' in t2)
        chk("텍스트: 사건·증거 목록 포함",
            '2026.11.28' in t2 and '꼭 챙길 증거' in t2 and ev_label[:10] in t2)

        async with pg.expect_download() as d3:
            await pg.click('#btn-save-json')
        dl3 = await d3.value
        f3 = DL / 'ansimlog-backup.json'; await dl3.save_as(str(f3))
        j3 = json.loads(f3.read_text(encoding='utf-8'))
        chk("백업: type·version4", j3.get('type') == 'ansimlog-backup' and j3.get('version') == 4, j3.get('version'))
        chk("백업: mode 필드(스토킹)", j3.get('mode') == 'stalking', j3.get('mode'))
        chk("백업: 체크 상태", j3.get('checks') == {'c4':True,'c1':True}, j3.get('checks'))
        chk("백업: 증거·사건·이름", len(j3.get('evidence',{})) == 1 and len(j3.get('events',[])) == 2 and j3.get('name') == '김OO')

        # 잘못된 파일
        await pg.set_input_files('#f-import', files=[{"name":"x.json","mimeType":"application/json","buffer":b'{"hello":1}'}])
        await pg.wait_for_timeout(300)
        chk("잘못된 백업 → 오류 안내", '백업 파일' in (await pg.inner_text('#toast')), await pg.inner_text('#toast'))
        await pg.set_input_files('#f-import', files=[{"name":"y.json","mimeType":"application/json","buffer":b'not a json'}])
        await pg.wait_for_timeout(300)
        chk("JSON 아님 → 읽기 오류", '읽을 수 없습니다' in (await pg.inner_text('#toast')))

        # 기존 백업(v1, mode 없음) → 스토킹 기본값
        legacy = {"type":"ansimlog-backup","version":1,"checks":{"c4":True},
                  "events":[{"date":"2026-11-28","time":"21:40","cat":"전화·문자·SNS 연락","memo":"레거시 백업 사건","evid":"캡처"}],
                  "name":"김OO"}
        await pg.set_input_files('#f-import', files=[{"name":"old.json","mimeType":"application/json","buffer":json.dumps(legacy,ensure_ascii=False).encode()}])
        await pg.wait_for_timeout(500)
        chk("기존 백업(v1) 복원: mode 없음 → 스토킹", await cur_mode() == 'stalking')
        chk("기존 백업(v1) 복원: 체크·사건", await pg.is_checked('#c4') and '1건' in (await pg.inner_text('#tl-count')))
        chk("기존 백업(v1) 복원 안내", '복원' in (await pg.inner_text('#toast')))

        # 빈 상태 저장 방지
        await clear_checks()
        await pg.fill('#f-name','')
        await pg.click('#btn-reset'); await pg.wait_for_timeout(300)
        dls.clear()
        await pg.click('#btn-save-html'); await pg.wait_for_timeout(400)
        chk("빈 상태 → 저장 안내", '저장할 내용이 없습니다' in (await pg.inner_text('#toast')))
        chk("빈 상태 → 다운로드 없음", len(dls) == 0, dls)

        # ── G2. 채증 자료 첨부(사진·영상) + SHA-256 지문 ────────────
        chk("촬영 입력: image/* + capture=environment",
            await pg.get_attribute('#f-cam','accept') == 'image/*' and await pg.get_attribute('#f-cam','capture') == 'environment',
            [await pg.get_attribute('#f-cam','accept'), await pg.get_attribute('#f-cam','capture')])
        chk("사진 선택 입력: image/* multiple·capture 없음",
            await pg.get_attribute('#f-photo','accept') == 'image/*' and
            await pg.evaluate("document.getElementById('f-photo').multiple") is True and
            await pg.get_attribute('#f-photo','capture') is None)
        chk("영상 입력: video/*", await pg.get_attribute('#f-video','accept') == 'video/*')
        chk("첨부 버튼 3종 노출",
            await pg.is_visible('#btn-cam') and await pg.is_visible('#btn-photo') and await pg.is_visible('#btn-video'))
        attach_note = await pg.inner_text('#attach-note')
        chk("첨부 안내 문구(요약표·백업·영상 원본)",
            all(x in attach_note for x in ['요약표','백업','파일명·시각·용량','원본은 내 기기에 보관']),
            attach_note)

        def make_png(w, h, rgb):
            raw = b''.join(b'\x00' + bytes(rgb) * w for _ in range(h))
            def _ck(t, d):
                return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
            return (b'\x89PNG\r\n\x1a\n' +
                    _ck(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) +
                    _ck(b'IDAT', zlib.compress(raw, 6)) + _ck(b'IEND', b''))
        png_a = make_png(1600, 1200, (198, 40, 40))
        png_b = make_png(900, 900, (40, 90, 198))
        png_c = make_png(700, 500, (40, 160, 90))
        hash_a = hashlib.sha256(png_a).hexdigest()
        vid_bytes = bytes(range(256)) * 1200   # 307,200 bytes ≈ 300KB (가짜 mp4)

        await pg.set_input_files('#f-photo', files=[
            {"name":"카톡캡처-A.png","mimeType":"image/png","buffer":png_a},
            {"name":"현장사진-B.png","mimeType":"image/png","buffer":png_b}])
        await pg.wait_for_function("document.querySelectorAll('#attach-list .att').length === 2", timeout=15000)
        chk("대기 첨부 목록 미리보기 2장", await pg.locator('#attach-list img').count() == 2)
        await pg.set_input_files('#f-photo', files=[
            {"name":"현장사진-C.png","mimeType":"image/png","buffer":png_c},
            {"name":"현장사진-D.png","mimeType":"image/png","buffer":png_c},
            {"name":"현장사진-E.png","mimeType":"image/png","buffer":png_c}])
        await pg.wait_for_timeout(3500)
        chk("사진 사건당 최대 4장 제한", await pg.locator('#attach-list .att').count() == 4,
            await pg.locator('#attach-list .att').count())
        chk("사진 초과 안내 토스트", '최대 4장' in (await pg.inner_text('#toast')), await pg.inner_text('#toast'))
        await pg.locator('#attach-list .att-x').last.click()
        await pg.wait_for_timeout(300)
        chk("대기 첨부 × 제거", await pg.locator('#attach-list .att').count() == 3)

        await pg.fill('#f-time','20:15')
        await pg.fill('#f-place','아파트 복도')
        await pg.fill('#f-memo','테스트: 사진 3장을 첨부한 사건입니다. (원본 지문 확인용)')
        await pg.click('#btn-add'); await pg.wait_for_timeout(400)
        chk("사진 첨부 사건 추가(1건)", '1건' in (await pg.inner_text('#tl-count')))
        chk("추가 후 대기 첨부 초기화", await pg.locator('#attach-list .att').count() == 0)
        chk("타임라인 사진 썸네일 3장", await pg.locator('.ev-photo').count() == 3)
        dims = await pg.evaluate("[...document.querySelectorAll('.ev-photo img')].map(i=>[i.naturalWidth,i.naturalHeight])")
        chk("사진 최대 1080px 압축", all(d[0] > 0 and d[1] > 0 and max(d) <= 1080 for d in dims), dims)
        await pg.click('.ev-photo'); await pg.wait_for_timeout(300)
        chk("썸네일 클릭 → 크게 보기", await pg.is_visible('#img-view') and
            (await pg.get_attribute('#img-view-img','src') or '').startswith('data:image/jpeg'),
            await pg.get_attribute('#img-view-img','src'))
        chk("크게 보기 캡션에 증거 번호·SHA-256",
            '[증거 1-1]' in (await pg.inner_text('#img-view-cap')) and 'SHA-256' in (await pg.inner_text('#img-view-cap')),
            await pg.inner_text('#img-view-cap'))
        await pg.click('#img-view-close'); await pg.wait_for_timeout(250)
        chk("크게 보기 닫힘", await pg.is_hidden('#img-view'))

        await pg.set_input_files('#f-video', files=[{"name":"현장영상-1.mp4","mimeType":"video/mp4","buffer":vid_bytes}])
        await pg.wait_for_function("document.querySelectorAll('#attach-list .att-video video').length === 1", timeout=15000)
        chk("영상 미리보기 video controls (blob URL)",
            await pg.evaluate("(()=>{const v=document.querySelector('#attach-list video'); return !!v && v.controls && v.src.indexOf('blob:')===0;})()"))
        for nm in ('현장영상-2.mp4','현장영상-3.mp4'):
            await pg.set_input_files('#f-video', files=[{"name":nm,"mimeType":"video/mp4","buffer":vid_bytes}])
            await pg.wait_for_timeout(600)
        await pg.wait_for_timeout(700)
        chk("영상 사건당 최대 2개 제한", await pg.locator('#attach-list .att-video').count() == 2,
            await pg.locator('#attach-list .att-video').count())
        chk("영상 초과 안내 토스트", '최대 2개' in (await pg.inner_text('#toast')), await pg.inner_text('#toast'))
        await pg.fill('#f-time','21:05')
        await pg.fill('#f-memo','테스트: 영상 2개를 첨부한 사건입니다. (원본 기기 보관)')
        await pg.click('#btn-add'); await pg.wait_for_timeout(400)
        chk("영상 첨부 사건 추가(2건)", '2건' in (await pg.inner_text('#tl-count')))
        chk("타임라인 영상 2개(세션 미리보기)", await pg.locator('.ev-video video').count() == 2)
        chk("영상 원본 기기 보관 안내", '원본 영상 기기 보관' in (await pg.inner_text('.ev-vmeta')))

        dls.clear()
        async with pg.expect_download() as dm1:
            await pg.click('#btn-save-html')
        f6 = DL / 'media-doc.html'; await (await dm1.value).save_as(str(f6))
        h6 = f6.read_text(encoding='utf-8')
        chk("요약표 파일: 사진 data URL 썸네일", h6.count('<img src="data:image/jpeg') >= 3,
            h6.count('<img src="data:image/jpeg'))
        chk("요약표 파일: 증거 일련번호 1-1~1-3·2-1~2-2",
            all(x in h6 for x in ['[증거 1-1]','[증거 1-2]','[증거 1-3]','[증거 2-1]','[증거 2-2]']))
        chk("요약표 파일: 원본 파일명 표기", '원본 파일명: 카톡캡처-A.png' in h6 and '현장영상-1.mp4' in h6)
        chk("요약표 파일: 파일 일시 YYYY-MM-DD HH:MM:SS",
            bool(re.search(r'파일 일시: \d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}', h6)))
        chk("요약표 파일: 원본 SHA-256 지문 일치", hash_a in h6 and 'SHA-256' in h6)
        chk("요약표 파일: 영상 용량·재생길이 표기", '용량: 300KB' in h6 and '원본 영상 기기 보관' in h6)
        chk("요약표: 원본 보관·EXIF·대조 안내",
            'EXIF·원본 화질이 남아 있는 기기 내 원본 파일' in h6 and 'SHA-256으로 원본 동일성 대조 가능' in h6)
        fp = await ctx.new_page()
        await fp.goto(f6.as_uri(), wait_until='load'); await fp.wait_for_timeout(400)
        chk("요약표 파일: 이미지 3장 오프라인 렌더",
            await fp.evaluate("[...document.images].filter(i=>i.naturalWidth>0).length") >= 3)
        await fp.screenshot(path=str(OUT/'17-media-doc-view.png'), full_page=True)
        await fp.close()

        async with pg.expect_download() as dm2:
            await pg.click('#btn-save-json')
        f7 = DL / 'media-backup.json'; await (await dm2.value).save_as(str(f7))
        j7 = json.loads(f7.read_text(encoding='utf-8'))
        chk("백업 버전 4", j7.get('version') == 4, j7.get('version'))
        ev1, ev2 = j7['events'][0], j7['events'][1]
        chk("백업: 사진 3장 dataUrl+메타",
            len(ev1['photos']) == 3 and ev1['photos'][0]['dataUrl'].startswith('data:image/jpeg') and
            ev1['photos'][0]['name'] == '카톡캡처-A.png' and ev1['photos'][0]['lastModified'] > 0)
        chk("백업: 사진 원본 SHA-256 일치", ev1['photos'][0]['sha256'] == hash_a, ev1['photos'][0]['sha256'][:16])
        chk("백업: 영상 메타(이름·용량·일시·해시)",
            len(ev2['videos']) == 2 and ev2['videos'][0]['size'] == 307200 and
            ev2['videos'][0]['lastModified'] > 0 and len(ev2['videos'][0]['sha256']) == 64)
        chk("백업: 영상 바이너리 미포함", 'dataUrl' not in json.dumps(ev2['videos']))

        async with pg.expect_download() as dm3:
            await pg.click('#btn-save-txt')
        f8 = DL / 'media-record.txt'; await (await dm3.value).save_as(str(f8))
        t8 = f8.read_bytes().decode('utf-8-sig')
        chk("텍스트: 첨부 사진 수·파일명·시각", '[첨부 사진 3장: 카톡캡처-A.png(' in t8)
        chk("텍스트: 증거 일련번호·원본 SHA-256", '[증거 1-1]' in t8 and '[증거 2-2]' in t8 and hash_a in t8)
        chk("텍스트: 영상 원본 기기 보관·용량", '[첨부 영상 2개' in t8 and '원본 영상 기기 보관' in t8 and '300KB' in t8)

        await pg.click('#btn-reset'); await pg.wait_for_timeout(400)
        chk("초기화 후 사진·영상 제거", await pg.locator('.ev-photo').count() == 0 and await pg.locator('.ev-video').count() == 0)
        await pg.set_input_files('#f-import', files=[{"name":"media-backup.json","mimeType":"application/json","buffer":f7.read_bytes()}])
        await pg.wait_for_timeout(900)
        chk("백업 복원: 사진 3장 썸네일", await pg.locator('.ev-photo').count() == 3,
            await pg.locator('.ev-photo').count())
        chk("백업 복원: 영상 2개(원본 기기 보관, 재생 미리보기 없음)",
            await pg.locator('.ev-video').count() == 2 and await pg.locator('.ev-video video').count() == 0)
        await pg.wait_for_timeout(3300)   # 복원 토스트가 사라진 뒤 촬영
        await pg.wait_for_timeout(300)
        await pg.locator('#tl-list').screenshot(path=str(BASE/'qa'/'live-ansimlog-media-2026-12-09.png'))
        await pg.evaluate("""(()=>{const r=document.getElementById('attach').getBoundingClientRect();
            window.scrollBy(0, r.top-260);})()""")
        await pg.wait_for_timeout(600)
        await pg.screenshot(path=str(BASE/'qa'/'live-ansimlog-attach-form-2026-12-09.png'))


        # ── G3. 음성 채증(바로 녹음 · 음성 파일) + SHA-256 ──────────────
        await pg.click('#btn-reset'); await pg.wait_for_timeout(400)
        chk("음성 입력: accept 확장자·multiple",
            await pg.get_attribute('#f-audio','accept') == 'audio/*,.m4a,.mp3,.wav,.aac,.ogg,.3gp,.amr,.webm' and
            await pg.evaluate("document.getElementById('f-audio').multiple") is True and
            await pg.get_attribute('#f-audio','capture') is None,
            await pg.get_attribute('#f-audio','accept'))
        chk("녹음·음성 첨부 버튼 2종 노출",
            await pg.is_visible('#btn-rec') and await pg.is_visible('#btn-audio') and
            '바로 녹음' in (await pg.inner_text('#btn-rec')) and '음성 파일 첨부' in (await pg.inner_text('#btn-audio')))
        rec_note = await pg.inner_text('#rec-note')
        chk("녹음 안내문(화면 끔·앱 전환 시 끊김 · 폰 녹음기 안내)",
            '화면을 끄거나 다른 앱으로 전환하면 끊길 수 있어요' in rec_note and
            '폰 기본 녹음기 앱으로 저장한 뒤 파일 첨부를 이용해 주세요' in rec_note, rec_note)
        chk("음성 원본 보관·제출 안내(첨부 영역)",
            '음성 원본 파일도 기기에서 삭제하지 말고 함께 보관·제출하세요' in (await pg.inner_text('#attach-note')))

        await pg.click('#btn-rec')
        await pg.wait_for_function("(()=>{const b=document.getElementById('btn-rec-stop'); return b && !b.hidden;})()", timeout=12000)
        chk("녹음 시작: 상태 패널·정지 버튼 노출", await pg.is_visible('#rec-panel') and await pg.is_visible('#btn-rec-stop'))
        chk("녹음 중 버튼 상태 표시", await pg.evaluate("document.getElementById('btn-rec').disabled"))
        await pg.wait_for_timeout(1300)
        tmr = await pg.inner_text('#rec-time')
        chk("녹음 경과 시간 00:00 타이머 증가", bool(re.fullmatch(r'00:0[1-9]', tmr)), tmr)
        await pg.click('#btn-rec-stop')
        await pg.wait_for_function("document.querySelectorAll('#attach-list .att-audio audio').length === 1", timeout=15000)
        chk("녹음 완료 → 대기 목록에 audio controls",
            await pg.locator('#attach-list .att-audio audio').count() == 1 and
            await pg.evaluate("(()=>{const a=document.querySelector('#attach-list .att-audio audio'); return !!a && a.controls && a.src.indexOf('blob:')===0;})()"))
        rec_name = await pg.inner_text('#attach-list .att-name')
        chk("녹음 파일명 규칙(녹음-날짜-시각)",
            bool(re.match(r'^녹음-\d{8}-\d{6}\.(m4a|webm|ogg)$', rec_name)), rec_name)
        chk("녹음 원본 다운로드 버튼", await pg.locator('#attach-list .att-dl').count() == 1)

        await pg.fill('#f-time','09:30')
        await pg.fill('#f-memo','테스트: 바로 녹음 1건을 첨부한 사건입니다. (원본 지문 확인)')
        await pg.click('#btn-add'); await pg.wait_for_timeout(500)
        chk("녹음 사건 추가 → 타임라인 음성 카드", await pg.locator('.ev-audio').count() == 1)
        cap1 = await pg.inner_text('.ev-audio .cap')
        chk("타임라인 음성 증거 번호 [증거 1-1]·녹음 표기", '[증거 1-1]' in cap1 and '녹음' in cap1 and rec_name in cap1, cap1)
        chk("타임라인 음성 재생·원본 보관 안내",
            await pg.locator('.ev-audio audio').count() == 1 and
            '음성 원본 파일도 기기에서 삭제하지 말고' in (await pg.inner_text('.ev-amedia')))

        async with pg.expect_download() as rd:
            await pg.locator('.ev-audio .att-dl').first.click()
        rdl = await rd.value
        rdst = DL / 'rec-original.bin'; await rdl.save_as(str(rdst))
        chk("녹음 원본 파일 다운로드(폰 저장)",
            bool(re.match(r'^녹음-\d{8}-\d{6}\.(m4a|webm|ogg)$', rdl.suggested_filename)) and rdst.stat().st_size > 0,
            [rdl.suggested_filename, rdst.stat().st_size])

        def make_wav(sec=1.0, rate=8000):
            buf = io.BytesIO()
            w = wave.open(buf, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
            frames = b''.join(struct.pack('<h', 2400 if (i // 80) % 2 == 0 else -2400) for i in range(int(rate * sec)))
            w.writeframes(frames); w.close()
            return buf.getvalue()
        wav = make_wav(1.0)
        hash_wav = hashlib.sha256(wav).hexdigest()
        await pg.set_input_files('#f-audio', files=[
            {"name":"통화녹음-1.wav","mimeType":"audio/wav","buffer":wav},
            {"name":"현장녹음-2.wav","mimeType":"audio/wav","buffer":wav}])
        await pg.wait_for_function("document.querySelectorAll('#attach-list .att-audio audio').length === 2", timeout=15000)
        chk("음성 파일 2개 첨부 → 미리듣기 audio controls",
            await pg.locator('#attach-list .att-audio audio').count() == 2)
        await pg.set_input_files('#f-audio', files=[
            {"name":"현장녹음-3.wav","mimeType":"audio/wav","buffer":wav},
            {"name":"현장녹음-4.wav","mimeType":"audio/wav","buffer":wav}])
        await pg.wait_for_timeout(1400)
        chk("음성 사건당 최대 3개 제한", await pg.locator('#attach-list .att-audio').count() == 3,
            await pg.locator('#attach-list .att-audio').count())
        chk("음성 초과 안내 토스트", '최대 3개' in (await pg.inner_text('#toast')), await pg.inner_text('#toast'))

        await pg.fill('#f-time','10:10')
        await pg.fill('#f-memo','테스트: 음성 파일 3개를 첨부한 사건입니다. (메타·지문 확인)')
        await pg.click('#btn-add'); await pg.wait_for_timeout(500)
        chk("음성 첨부 사건 추가(2건)", '2건' in (await pg.inner_text('#tl-count')), await pg.inner_text('#tl-count'))
        caps = ' '.join(await pg.locator('.ev-audio .cap').all_inner_texts())
        chk("음성 증거 일련번호 사건별 2-1~2-3",
            all(('[증거 2-%d]' % n) in caps for n in (1, 2, 3)) and '[증거 1-1]' in caps, caps[:120])

        async with pg.expect_download() as da1:
            await pg.click('#btn-save-html')
        fa1 = DL / 'audio-doc.html'; await (await da1.value).save_as(str(fa1))
        ha1 = fa1.read_text(encoding='utf-8')
        chk("요약표: 음성 섹션·일련번호",
            '첨부 사진·영상·음성' in ha1 and '[증거 1-1]</b> 음성' in ha1 and '[증거 2-3]</b> 음성' in ha1,
            [ha1.count('dg-auds')])
        chk("요약표: 음성 메타(파일명·일시·용량·재생길이·SHA-256)",
            rec_name in ha1 and '통화녹음-1.wav' in ha1 and hash_wav in ha1 and
            '재생길이' in ha1 and '용량: ' in ha1 and bool(re.search(r'파일 일시: \d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}', ha1)))
        chk("요약표: 음성 원본 보관·제출 안내",
            '음성 원본 파일도 기기에서 삭제하지 말고 함께 보관·제출하세요' in ha1)

        async with pg.expect_download() as da2:
            await pg.click('#btn-save-txt')
        fa2 = DL / 'audio-record.txt'; await (await da2.value).save_as(str(fa2))
        ta2 = fa2.read_bytes().decode('utf-8-sig')
        chk("텍스트: 첨부 음성 수·파일명·시각", '[첨부 음성 3개: 통화녹음-1.wav(' in ta2)
        chk("텍스트: 음성 일련번호·SHA-256·녹음 표기",
            '[증거 2-1]' in ta2 and '[증거 2-3]' in ta2 and hash_wav in ta2 and '음성(녹음)' in ta2)
        chk("텍스트: 음성 원본 보관 안내", '음성 원본 파일도 기기에서 삭제하지 말고 함께 보관·제출하세요' in ta2)

        async with pg.expect_download() as da3:
            await pg.click('#btn-save-json')
        fa3 = DL / 'audio-backup.json'; await (await da3.value).save_as(str(fa3))
        ja3 = json.loads(fa3.read_text(encoding='utf-8'))
        aud1 = ja3['events'][0]['audios'][0]
        aud2 = ja3['events'][1]['audios']
        chk("백업 v4: 녹음 메타(recorded·길이·SHA-256)",
            ja3.get('version') == 4 and aud1['recorded'] is True and len(aud1['sha256']) == 64 and aud1['duration'] >= 1,
            aud1)
        chk("백업 v4: 음성 파일 메타 3건(이름·용량·해시 일치)",
            len(aud2) == 3 and aud2[0]['name'] == '통화녹음-1.wav' and
            aud2[0]['size'] == len(wav) and aud2[0]['sha256'] == hash_wav, aud2[0])
        chk("백업 v4: 음성 바이너리 미포함", 'dataUrl' not in json.dumps(ja3['events'][1]['audios']))

        await pg.click('#btn-reset'); await pg.wait_for_timeout(450)
        chk("초기화 후 음성 카드·재생 제거",
            await pg.locator('.ev-audio').count() == 0 and await pg.locator('#attach-list .att-audio').count() == 0)
        await pg.set_input_files('#f-import', files=[{"name":"audio-backup.json","mimeType":"application/json","buffer":fa3.read_bytes()}])
        await pg.wait_for_timeout(900)
        chk("음성 백업 복원: 카드 4개", await pg.locator('.ev-audio').count() == 4,
            await pg.locator('.ev-audio').count())
        chk("복원 음성: 메타만 복원(재생 미리보기 없음·원본 기기 보관)",
            await pg.locator('.ev-audio audio').count() == 0 and
            '원본 파일은 기기에 보관' in (await pg.inner_text('.ev-audio')))

        # 기존 백업(v3: 음성 없음) 호환
        legacy3 = {"type":"ansimlog-backup","version":3,"mode":"stalking","checks":{},
                   "events":[{"date":"2026-12-01","time":"08:00","cat":"전화·문자·SNS 연락","memo":"v3 백업 사건",
                              "photos":[{"name":"old.png","type":"image/png","size":len(png_c),"lastModified":1733000000000,
                                         "w":1,"h":1,"cw":1,"ch":1,"sha256":hashlib.sha256(png_c).hexdigest(),"shaScope":"full",
                                         "dataUrl":"data:image/png;base64," + base64.b64encode(png_c).decode()}]}]}
        await pg.set_input_files('#f-import', files=[{"name":"v3.json","mimeType":"application/json","buffer":json.dumps(legacy3,ensure_ascii=False).encode()}])
        await pg.wait_for_timeout(900)
        chk("기존 백업(v3) 복원: 사진 유지·음성 없음",
            '1건' in (await pg.inner_text('#tl-count')) and await pg.locator('.ev-photo').count() == 1 and
            await pg.locator('.ev-audio').count() == 0,
            [await pg.inner_text('#tl-count'), await pg.locator('.ev-photo').count()])
        await pg.set_input_files('#f-import', files=[{"name":"v5.json","mimeType":"application/json",
                                                     "buffer":json.dumps({"type":"ansimlog-backup","version":5,"events":[]}).encode()}])
        await pg.wait_for_timeout(500)
        chk("더 새로운 백업(v5) 안내", '더 새로운 버전' in (await pg.inner_text('#toast')), await pg.inner_text('#toast'))

        # 마이크 권한 거부 / 미지원 브라우저 안내
        dnp = await ctx.new_page()
        await dnp.add_init_script("""try{ navigator.mediaDevices.getUserMedia = function(){
            return Promise.reject(Object.assign(new Error('Permission denied'), { name: 'NotAllowedError' })); }; }catch(e){}""")
        await dnp.goto(URL, wait_until='load'); await dnp.wait_for_timeout(600)
        await dnp.click('#btn-rec'); await dnp.wait_for_timeout(700)
        dmsg = await dnp.inner_text('#rec-status')
        chk("마이크 권한 거부 시 안내 문구",
            '마이크 권한이 거부되었습니다' in dmsg and '음성 파일 첨부' in dmsg, dmsg)
        chk("마이크 권한 거부 시 토스트", '마이크 권한이 거부' in (await dnp.inner_text('#toast')))
        await dnp.close()

        unp = await ctx.new_page()
        await unp.add_init_script("try{ delete window.MediaRecorder; window.MediaRecorder = undefined; }catch(e){}")
        await unp.goto(URL, wait_until='load'); await unp.wait_for_timeout(600)
        await unp.click('#btn-rec'); await unp.wait_for_timeout(600)
        umsg = await unp.inner_text('#rec-status')
        chk("녹음 미지원 브라우저 안내 문구",
            '화면 안 녹음을 지원하지 않습니다' in umsg and '음성 파일 첨부' in umsg, umsg)
        await unp.close()

        # ── 라이브 스크린샷용 음성 상태(데스크톱) ───────────
        await pg.click('#btn-reset'); await pg.wait_for_timeout(450)
        await pg.set_input_files('#f-audio', files=[{"name":"현장녹음-1105.wav","mimeType":"audio/wav","buffer":make_wav(2.0)}])
        await pg.wait_for_timeout(1400)
        await pg.click('#btn-rec')
        await pg.wait_for_function("(()=>{const b=document.getElementById('btn-rec-stop'); return b && !b.hidden;})()", timeout=12000)
        await pg.wait_for_timeout(1200)
        await pg.click('#btn-rec-stop')
        await pg.wait_for_function("document.querySelectorAll('#attach-list .att-audio audio').length === 2", timeout=15000)
        await pg.fill('#f-time','11:05')
        await pg.fill('#f-place','아파트 현관')
        await pg.fill('#f-memo','현장에서 바로 녹음하고 폰 녹음 파일도 함께 첨부한 사건입니다. (원본 SHA-256 지문 확인용)')
        await pg.wait_for_timeout(3300)
        await pg.locator('#attach').screenshot(path=str(OUT/'audio-form-desktop.png'))
        await pg.click('#btn-add'); await pg.wait_for_timeout(3300)
        await pg.locator('#tl-list').screenshot(path=str(OUT/'audio-timeline-desktop.png'))


        # ── H. 학교폭력 저장 플로우 ────────────────────
        await set_mode('school')
        await clear_checks()
        await pg.evaluate("document.querySelectorAll('.evd input').forEach(i=>{i.checked=false; i.dispatchEvent(new Event('change',{bubbles:true}))})")
        await pg.click('#btn-reset'); await pg.wait_for_timeout(250)
        await pg.click('.tpl-btn'); await pg.wait_for_timeout(150); await pg.click('#tpl-apply'); await pg.wait_for_timeout(150)
        await pg.click('#btn-add'); await pg.wait_for_timeout(200)
        chk("학교폭력 템플릿 사건 추가", '1건' in (await pg.inner_text('#tl-count')))
        dls.clear()
        await pg.click('#btn-save-html'); await pg.wait_for_timeout(400)
        chk("보호자 확인 없이는 저장 불가", len(dls) == 0 and '보호자 확인' in (await pg.inner_text('#toast')),
            [dls, await pg.inner_text('#toast')])
        await pg.check('#chk-guardian'); await pg.wait_for_timeout(120)
        before = len(report['dialogs'])
        async with pg.expect_download() as d4:
            await pg.click('#btn-save-html')
        dl4 = await d4.value
        f4 = DL / 'school-doc.html'; await dl4.save_as(str(f4))
        h4 = f4.read_text(encoding='utf-8')
        chk("빈칸 [ ] 남으면 저장 전 경고", len(report['dialogs']) > before and '[ ]' in report['dialogs'][-1],
            report['dialogs'][-1] if report['dialogs'] else '')
        chk("학교폭력 요약표 제목·라벨", '학교폭력 피해 기록 정리표' in h4 and '학교·교육지원청 제출 참고자료' in h4)
        chk("학교폭력 요약표 7열(연번 포함)", h4.count('<th') >= 7 and '학교 통보' in h4)
        chk("학교폭력 요약표: 피해 학생 ○○ 익명 기본", '○○ (익명)' in h4)
        chk("학교폭력 요약표: 학폭위=교육지원청 고지", '학폭위는 교육지원청' in h4)
        chk("학교폭력 요약표: 117·1388 고지", '117' in h4 and '1388' in h4)
        chk("학교폭력 요약표: 처분 예측 없음",
            not any(x in h4 for x in ['처분 예상','몇 호','손해배상 청구 가능','학폭 아님','승소']))

        # 백업 → 다른 카테고리로 전환하며 복원
        async with pg.expect_download() as d5:
            await pg.click('#btn-save-json')
        f5 = DL / 'school-backup.json'; await (await d5.value).save_as(str(f5))
        j5 = json.loads(f5.read_text(encoding='utf-8'))
        chk("학교폭력 백업: mode·guardian", j5.get('mode') == 'school' and j5.get('guardian') is True, [j5.get('mode'), j5.get('guardian')])
        await set_mode('stalking')
        await pg.set_input_files('#f-import', files=[{"name":"school.json","mimeType":"application/json","buffer":f5.read_bytes()}])
        await pg.wait_for_timeout(600)
        chk("다른 카테고리 백업 → 해당 카테고리로 전환", await cur_mode() == 'school')
        chk("학교폭력 백업 복원: 사건·보호자 확인", '1건' in (await pg.inner_text('#tl-count')) and await pg.is_checked('#chk-guardian'))

        # ── I. 법·상품·푸터 ──────────────────────────
        prod = await pg.inner_text('#product')
        chk("상품: 7개 유형 포괄 설명", '스토킹·교제폭력' in prod and '학교폭력' in prod and '직장 내 괴롭힘' in prod and '현장·출입 분쟁' in prod)
        chk("상품: 가격·1회 결제", '4,900원' in prod and '부가세 포함' in prod and '1회 건당 결제' in prod and '정기결제 아님' in prod)
        chk("상품: 현재 무료·PG 준비 중", '현재 무료 오픈 중' in prod and '정식 결제(PG) 오픈 준비 중' in prod)
        chk("상품: 결제 버튼 비활성", await pg.is_disabled('#btn-buy') and await pg.get_attribute('#btn-buy','aria-disabled') == 'true')
        chk("상품: 전자상거래법 9항목", all(x in prod for x in ['상품명','종류','가격','지급방법','제공 시기','청약철회','환불·문의','미성년자','판매자']))
        chk("상품: 청약철회 근거", '제17조 제2항 제5호' in prod)
        chk("상품: 아동·학생 개인정보 미수집 고지", '아동·학생' in prod and '개인정보를 수집·저장하지 않' in prod)
        chk("상품: 판매자 정보", all(x in prod for x in ['올뉴(All new)철거','김종연','354-20-02709','통신판매업 신고 진행 중']))
        chk("상품: 결제·주문 링크 없음",
            await pg.evaluate("[...document.querySelectorAll('a[href*=pay],a[href*=checkout],a[href*=order],a[href*=buy]')].length") == 0)

        await pg.click('.product [data-legal="terms"]'); await pg.wait_for_timeout(250)
        terms = await pg.inner_text('#dlg-terms')
        chk("약관: 7개 유형 포괄 정의",
            all(x in terms for x in ['학교폭력','직장 내 괴롭힘','층간소음·이웃 분쟁','전세·임대차 하자 분쟁','현장·점유·출입 분쟁']))
        chk("약관: 법률사무 미수행·112/1366", '변호사법상 법률사무를 수행하지 않습니다' in terms and '112' in terms and '1366' in terms)
        chk("약관: 14세 미만 미수집·보호자 이용", '만 14세 미만' in terms and '보호자(법정대리인)' in terms)
        chk("약관: 청약철회 근거", '제17조 제2항 제5호' in terms)
        await pg.click('#dlg-terms .dlg-close'); await pg.wait_for_timeout(200)

        await pg.click('.product [data-legal="refund"]'); await pg.wait_for_timeout(220)
        refund = await pg.inner_text('#dlg-refund')
        chk("환불정책: 7일·전액·3영업일", all(x in refund for x in ['7일 이내','전액 환불','3영업일 이내']))
        await pg.keyboard.press('Escape'); await pg.wait_for_timeout(200)

        await pg.click('footer [data-legal="privacy"]'); await pg.wait_for_timeout(220)
        privacy = await pg.inner_text('#dlg-privacy')
        chk("개인정보: 서버 미수집·로컬 처리", '서버를 통해 개인정보를 수집하지 않습니다' in privacy)
        chk("개인정보: 학생·14세 미만 미수집", '학생 이름·학교·학년·반' in privacy and '만 14세 미만' in privacy)
        chk("개인정보: 쿠키·저장소 미사용", '쿠키' in privacy and '저장하지 않습니다' in privacy)
        chk("개인정보: 보호책임자", '김종연' in privacy)
        await pg.mouse.click(6,6); await pg.wait_for_timeout(220)
        chk("개인정보 모달 닫힘", await pg.evaluate("document.getElementById('dlg-privacy').open") is False)

        ftxt = await pg.inner_text('footer')
        chk("푸터: 7개 유형 운영 주체", '7개 유형' in ftxt and '올뉴(All new)철거' in ftxt)
        chk("푸터: 사업자 필수 정보 상시 노출(클릭 없이)",
            all(x in ftxt for x in ['김종연','354-20-02709','중앙로1275번길 60-31','rokmc520331@naver.com','유선전화','통신판매업','제2442호']))
        chk("푸터: 별도 서비스 요약 상시 노출", '별도 서비스' in ftxt)
        chk("푸터: 약관·운영·제휴 버튼 5개(같은 스타일)",
            await pg.evaluate("[...document.querySelectorAll('footer .legal-links .legal-btn')].map(b=>b.getAttribute('data-legal')).sort().join(',')") == 'guard-info,privacy,refund,relation,terms'
            and await pg.evaluate("[...document.querySelectorAll('footer .legal-links-alt .legal-btn.legal-btn-alt')].length") == 2)
        chk("푸터: 관계·제휴 상세 문단은 박스(모달)로 이동",
            '사내이사' not in ftxt and '하단 상담 연결은' not in ftxt and '대표전화' not in ftxt)

        await pg.click('footer [data-legal="relation"]'); await pg.wait_for_timeout(250)
        chk("관계 모달: 버튼 클릭으로 열림",
            await pg.evaluate("document.getElementById('dlg-relation').open") is True)
        rel = await pg.inner_text('#dlg-relation')
        chk("관계 모달: 사내이사·협력업체 관계 원문", '사내이사' in rel and '현장 안전 지원 협력업체' in rel)
        chk("관계 모달: 운영 주체 사업자 정보 전체",
            all(x in rel for x in ['올뉴(All new)철거','김종연','354-20-02709','경기도 고양시 일산동구','rokmc520331@naver.com','신고 진행 중']))
        chk("관계 모달: 별도 서비스 구분", '별도 서비스' in rel and '다른 사업자' in rel)
        await pg.click('#dlg-relation .dlg-close'); await pg.wait_for_timeout(200)
        chk("관계 모달: 닫힘 버튼 동작",
            await pg.evaluate("document.getElementById('dlg-relation').open") is False)

        await pg.click('footer [data-legal="guard-info"]'); await pg.wait_for_timeout(250)
        chk("제휴 안내 모달: 버튼 클릭으로 열림",
            await pg.evaluate("document.getElementById('dlg-guard-info').open") is True)
        gd = await pg.inner_text('#dlg-guard-info')
        chk("제휴 안내 모달: 와이드가드 정보 전체",
            all(x in gd for x in ['㈜와이드가드','김정환','031-945-2001','www.wideguard.co.kr','제2442호']))
        chk("제휴 안내 모달: 별도 서비스·사업자 다름·사내이사",
            '별도 서비스' in gd and '사업자가 다릅니다' in gd and '사내이사' in gd)
        await pg.keyboard.press('Escape'); await pg.wait_for_timeout(200)
        chk("제휴 안내 모달: ESC 닫힘",
            await pg.evaluate("document.getElementById('dlg-guard-info').open") is False)
        chk("상담 카드: 허가·별도 서비스", '제2442호' in (await pg.inner_text('#guard')) and '별도 서비스' in (await pg.inner_text('#guard')))
        chk("상담 링크", await pg.get_attribute('#guard a[href*="consult"]','href') == 'https://www.wideguard.co.kr/consult')
        chk("상담 전화", await pg.get_attribute('#guard a[href^="tel:"]','href') == 'tel:0319452001')
        chk("상담 카드 무료 단정 없음", '무료' not in (await pg.inner_text('#guard')))

        html = await pg.evaluate("document.documentElement.outerHTML")
        chk("금지 표현 0건",
            not any(x in html for x in ['처분 예상','손해배상 청구 가능','학폭 아님','승소','100% 안전','법조항 자동','진술서 작성','의견서 작성']))
        chk("외부 스크립트·분석 도구 없음",
            await pg.evaluate("[...document.querySelectorAll('script[src],link[href^=http]:not([rel=canonical]),iframe')].length") == 0)
        chk("'위험도 진단' 표현 없음", '위험도 진단' not in (await pg.inner_text('body')))

        # ── J. 딥링크 (?mode=school) ─────────────────
        dp = await ctx.new_page()
        await dp.goto(URL + '&mode=school', wait_until='load'); await dp.wait_for_timeout(300)
        chk("?mode=school 딥링크 진입",
            await dp.evaluate("document.querySelector('.mode-card[aria-pressed=\"true\"]').dataset.mode") == 'school')
        await dp.close()

        # ── K. 저장소·네트워크 ────────────────────────
        st = await pg.evaluate("[localStorage.length, sessionStorage.length, document.cookie]")
        chk("localStorage/sessionStorage/cookie 미사용", st == [0,0,""], st)
        ext = [u for u in reqs if not u.startswith(("file://","data:","blob:")) and u != URL]
        chk("외부 네트워크 요청 0", len(ext) == 0, ext)

        # ── L. 모바일 ────────────────────────────────
        mob = await b.new_context(viewport={"width":390,"height":844}, device_scale_factor=3,
                                  is_mobile=True, has_touch=True)
        mp = await mob.new_page()
        mp.on("pageerror", lambda e: report["pageerrors"].append("mobile: " + str(e)))
        await mp.goto(URL, wait_until='load'); await mp.wait_for_timeout(600)
        chk("모바일 가로 스크롤 없음",
            await mp.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"),
            await mp.evaluate("[document.documentElement.scrollWidth, window.innerWidth]"))
        chk("모바일 카테고리 2열 그리드",
            await mp.evaluate("getComputedStyle(document.getElementById('mode-grid')).gridTemplateColumns.split(' ').length") == 2)
        small = await mp.evaluate("""() => { const bad=[]; document.querySelectorAll('button, a.btn, .chk, select, textarea, .btn-112, .hl, .tpl-btn, .mode-card, .evd label, .guardian').forEach(el=>{
            const r=el.getBoundingClientRect(); if(r.width===0&&r.height===0) return;
            if(r.height < 40) bad.push(el.tagName+':'+(el.textContent||el.id||'').trim().slice(0,16)+':'+Math.round(r.height)); }); return bad; }""")
        chk("모바일 터치 높이 40px 이상", len(small) == 0, small[:6])
        await mp.screenshot(path=str(OUT/'04-mobile-top.png'))
        await mp.screenshot(path=str(BASE/'qa'/'live-ansimlog-categories-mobile-2026-12-09.png'))
        await mp.click('.mode-card[data-mode="school"]'); await mp.wait_for_timeout(300)
        chk("모바일 카테고리 전환 후 넘침 없음",
            await mp.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"))
        await mp.locator('#check').scroll_into_view_if_needed(); await mp.wait_for_timeout(400)
        await mp.screenshot(path=str(OUT/'05-mobile-result.png'))
        await mp.locator('#tpl').scroll_into_view_if_needed(); await mp.wait_for_timeout(300)
        await mp.click('.tpl-btn'); await mp.wait_for_timeout(300)
        await mp.screenshot(path=str(OUT/'06-mobile-timeline.png'))
        chk("모바일 사례 미리보기 넘침 없음",
            await mp.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"))
        await mp.click('#tpl-cancel'); await mp.wait_for_timeout(150)
        await mp.locator('#export').scroll_into_view_if_needed(); await mp.wait_for_timeout(300)
        await mp.screenshot(path=str(OUT/'08-mobile-save.png'))
        chk("모바일 저장 버튼 높이 56px 이상",
            await mp.evaluate("Math.min(...[...document.querySelectorAll('.save-main .btn')].map(e=>e.getBoundingClientRect().height))") >= 56)
        await mp.locator('#product').scroll_into_view_if_needed(); await mp.wait_for_timeout(250)
        await mp.screenshot(path=str(OUT/'15-mobile-product.png'))
        await mp.locator('#guard').scroll_into_view_if_needed(); await mp.wait_for_timeout(250)
        await mp.screenshot(path=str(OUT/'07-mobile-guard.png'))
        await mp.set_viewport_size({"width":320,"height":720}); await mp.wait_for_timeout(300)
        chk("320px 가로 넘침 없음",
            await mp.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"),
            await mp.evaluate("[document.documentElement.scrollWidth, window.innerWidth]"))
        await mp.screenshot(path=str(OUT/'09-mobile-320.png'))

        # 데스크톱 대표 스크린샷
        await set_mode('stalking')
        await pg.wait_for_timeout(3200)   # 전환 토스트가 사라진 뒤 촬영
        await pg.evaluate("window.scrollTo(0,0)"); await pg.wait_for_timeout(200)
        await pg.screenshot(path=str(OUT/'01-desktop-categories.png'))
        await pg.locator('#modes').scroll_into_view_if_needed(); await pg.wait_for_timeout(250)
        await pg.screenshot(path=str(BASE/'qa'/'live-ansimlog-categories-desktop-2026-12-09.png'))
        await pg.screenshot(path=str(OUT/'02-desktop-full.png'), full_page=True)
        await pg.emulate_media(media='print')
        await pg.screenshot(path=str(OUT/'03-print-cover.png'), full_page=True)
        await pg.pdf(path=str(OUT/'안심로그-요약표-검수.pdf'), format='A4', print_background=True)
        await pg.emulate_media(media='screen')

        # ── 음성 채증 라이브 스크린샷(모바일 캐처 + 합성) ─────────
        mctx = await b.new_context(viewport={"width":390,"height":844}, device_scale_factor=3,
                                   is_mobile=True, has_touch=True, permissions=['microphone'])
        mpg = await mctx.new_page()
        mpg.on("pageerror", lambda e: report["pageerrors"].append("mobile-audio: " + str(e)))
        await mpg.goto(URL, wait_until='load'); await mpg.wait_for_timeout(700)
        await mpg.click('#btn-rec')
        await mpg.wait_for_function("(()=>{const b=document.getElementById('btn-rec-stop'); return b && !b.hidden;})()", timeout=12000)
        await mpg.wait_for_timeout(1200)
        await mpg.click('#btn-rec-stop')
        await mpg.wait_for_function("document.querySelectorAll('#attach-list .att-audio audio').length === 1", timeout=15000)
        await mpg.set_input_files('#f-audio', files=[{"name":"현장녹음-1120.wav","mimeType":"audio/wav","buffer":make_wav(2.0)}])
        await mpg.wait_for_timeout(1500)
        await mpg.fill('#f-time','11:20')
        await mpg.fill('#f-place','지하 주차장')
        await mpg.fill('#f-memo','모바일에서 바로 녹음하고 폰 녹음 파일을 함께 첨부한 사건입니다.')
        await mpg.wait_for_timeout(3200)
        await mpg.locator('#attach').scroll_into_view_if_needed(); await mpg.wait_for_timeout(400)
        await mpg.locator('#attach').screenshot(path=str(OUT/'audio-form-mobile.png'))
        await mpg.click('#btn-add'); await mpg.wait_for_timeout(3300)
        await mpg.locator('#tl-list').screenshot(path=str(OUT/'audio-timeline-mobile.png'))
        await mctx.close()

        try:
            from PIL import Image
            def _load(p, w):
                im = Image.open(p)
                return im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
            d_form = _load(OUT/'audio-form-desktop.png', 1080)
            d_tl = _load(OUT/'audio-timeline-desktop.png', 1080)
            m_form = _load(OUT/'audio-form-mobile.png', 520)
            m_tl = _load(OUT/'audio-timeline-mobile.png', 520)
            gap = 16
            row3_h = max(m_form.height, m_tl.height)
            canvas = Image.new('RGB', (1080, d_form.height + d_tl.height + row3_h + gap * 4), (240, 244, 249))
            y = gap
            canvas.paste(d_form, (0, y)); y += d_form.height + gap
            canvas.paste(d_tl, (0, y)); y += d_tl.height + gap
            x = (1080 - (520 * 2 + gap)) // 2
            canvas.paste(m_form, (x, y))
            canvas.paste(m_tl, (x + 520 + gap, y))
            outshot = BASE / 'qa' / 'live-ansimlog-audio-2026-12-10.png'
            canvas.save(outshot)
            chk("음성 채증 라이브 스크린샷(데스크톱+모바일) 저장",
                outshot.exists() and outshot.stat().st_size > 10000, str(outshot))
        except Exception as e:
            chk("음성 채증 라이브 스크린샷(데스크톱+모바일) 저장", False, repr(e))

        chk("콘솔 에러 없음", len([c for c in report["console"] if c.startswith("error")]) == 0, report["console"][:3])
        chk("페이지 예외 없음", len(report["pageerrors"]) == 0, report["pageerrors"][:3])
        await b.close()

    ok = sum(1 for c in report["checks"] if c["ok"])
    total = len(report["checks"])
    print(json.dumps({"ok": ok, "total": total, "rate": f"{ok/total*100:.1f}%",
                      "console": report["console"], "pageerrors": report["pageerrors"]},
                     ensure_ascii=False, indent=1))
    for c in report["checks"]:
        if not c["ok"]:
            print("FAIL " + c["name"] + ("  → " + c["detail"] if c["detail"] else ""))
    (OUT/"qa-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")

asyncio.run(main())
