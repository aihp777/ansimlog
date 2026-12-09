# 안심로그 개인 서비스판 (`ansimlog.kr`)

`work/safelog-site/index.html`(57항목 QA 통과본)을 기반으로, **㈜와이드가드와 운영 주체를 분리한 개인사업자 버전**입니다.
배포 대상: GitHub `aihp777/ansimlog` → Vercel → `https://ansimlog.kr/`

## 파일

| 파일 | 내용 |
|---|---|
| `index.html` | 단일 HTML(의존성 0). 자가점검·5분 타임라인·A4 PDF 인쇄·112 고정 바·제휴 상담 카드 + **내 기기에 파일 저장(.html 요약표 · .txt 기록 · .json 이어쓰기 백업/불러오기)** + 상단 퀵 내비·원터치 날짜 칩 |
| `robots.txt` | 전체 허용 + `Sitemap: https://ansimlog.kr/sitemap.xml` |
| `sitemap.xml` | `https://ansimlog.kr/` 1건 (lastmod 2026-12-09) |
| `qa/verify.py` | Playwright 자동 검증 **97항목**(기존 62 + ①사용성: 퀵 내비·칩·다음 단계 ②파일 저장: .html/.txt/.json 다운로드·백업 복원·오류/빈 상태 ③저장소·외부 요청 0) → `qa/qa-report.json` |
| `qa/netcheck.py` | 외부 요청 0건·localStorage/sessionStorage/cookie 미사용 확인 |
| `qa/shots.py` | `ansimlog-*.png` 스크린샷 |
| `qa/ansimlog-요약표-검수.pdf` | 인쇄 결과(PDF) |
| `qa/verify-live.py` | 라이브 `https://ansimlog.kr/` 동일 97항목 검증 → `qa/live/` |
| `qa/downloads/` | 검증 중 실제로 내려받은 .html/.txt/.json 파일 |

## 2026-12-09 추가 — 파일 저장·불러오기 + 사용성 개선

| 항목 | 내용 |
|---|---|
| 요약표 파일로 저장 | `안심로그-요약표-YYYYMMDD-HHMM.html` — 스타일 내장 독립 HTML. 외부 참조 0이라 인터넷 없이 폰 파일앱·브라우저에서 열리고 인쇄됨 |
| 기록 텍스트 저장 | `안심로그-기록-YYYYMMDD-HHMM.txt` — UTF-8 BOM + CRLF(윈도우 메모장·안드로이드 호환). 자가점검·기본정보·타임라인·고지 |
| 이어쓰기 백업 | `안심로그-백업-YYYYMMDD-HHMM.json` (`type:ansimlog-backup`, `version:1`) |
| 백업 불러오기 | `<input type=file accept=.json>` → 검증 후 체크·이름·사건 복원, 토스트로 건수 안내. 잘못된 파일은 오류 토스트, 빈 상태 저장은 안내 토스트 |
| 사용성 | 상단 퀵 내비(① 자가점검·② 기록 정리·③ 파일 저장·상담 + 저장한 파일 불러오기), 일시 원터치 칩(지금 시각·오늘·어제), 결과·타임라인의 다음 단계 버튼, 저장 영역 메인 버튼 2개(요약표·백업) + 보조(인쇄/PDF·텍스트·불러오기) |
| 원칙 유지 | `localStorage`/`sessionStorage`/`cookie` 미사용, 외부 요청 0(문서 1건만). 저장 버튼을 누를 때만 Blob으로 로컬 파일 생성 |

## safelog-site(와이드가드판)와 다른 점 — 문구·메타만 변경, 기능 0 변경

| 위치 | safelog-site | ansimlog-site |
|---|---|---|
| `<link rel="canonical">`, `og:url` | 없음 | `https://ansimlog.kr/` (OG·twitter 메타 신설) |
| 푸터 운영 주체 | ㈜와이드가드 · 대표 김정환 · 031-945-2001 | **올뉴(All new)철거 · 대표 김종연 · 사업자등록번호 354-20-02709 · 경기도 고양시 일산동구 중앙로1275번길 60-31, 206-2호** |
| 푸터 연계 고지 | 운영·연계 고지(와이드가드 단일) | **운영 주체(올뉴)** + **제휴 현장 안전 상담(㈜와이드가드, 별도 사업자)** 2단 분리 |
| `#guard` 카드 부제 | ㈜와이드가드 · 경기도남부경찰청 허가 제2442호 정식 경비법인 | **제휴 현장 안전 상담** · ㈜와이드가드 · 경비업 허가 제2442호 · 경기도남부경찰청 정식 경비법인 |
| 하단 문구 | 안심로그(가칭) 프로토타입 · 상담 연계: ㈜와이드가드 | 안심로그 · 운영: 올뉴(All new)철거 · 제휴 상담: ㈜와이드가드 · 2026-12-09 |
| 인쇄물 푸터 | 안심로그(가칭) | 안심로그 |
| 결제 | 없음 | 없음 (**PG·통신판매업 신고 전이므로 결제 버튼·유료 판매 문구 넣지 않음**. "현재 결제·유료 판매 기능은 제공하지 않습니다."만 표기) |

유지한 것: 상단 112 고정 바, 변호사법 비수행 명시, 비저장·로컬 처리 고지, 공용 기기 안내, 현행 8 + 개정 5 유형 자가점검, 5분 타임라인, A4 PDF 인쇄, `https://www.wideguard.co.kr/consult` 연결(제휴 라벨), 경비업 허가 제2442호 표기.

## 검증 (2026-12-09, 개인판)

```
LD_LIBRARY_PATH=/workspace/tmp/deblibs/root/usr/lib/x86_64-linux-gnu python3 qa/verify.py
→ 97/97 PASS, 콘솔 에러 0, 페이지 예외 0  (qa/qa-report.json)
LD_LIBRARY_PATH=... python3 qa/netcheck.py
→ 총 요청 1(문서 1건) · 외부 요청 0 · localStorage 0 / sessionStorage 0 / cookie ''
```

## 배포

- **마케팅 초안(marketing/)은 저장소·배포에서 제외** — `.gitignore`에 `marketing/` 등재, 2026-12-09 커밋으로 추적 해제(로컬 파일은 유지).
- **라이브**: `https://ansimlog.kr/` · `https://www.ansimlog.kr/` (Vercel 프로젝트 `ansimlog`, Git 연결 `aihp777/ansimlog` main 브랜치)
- DNS: 가비아 외부 DNS — `A @ 216.198.79.1`, `CNAME www 320bea0445fc188e.vercel-dns-017.com.` (TTL 600)
- `main`에 푸시하면 프로덕션 자동 배포.
