# 안심로그 개인 서비스판 (`ansimlog.kr`)

`work/safelog-site/index.html`(57항목 QA 통과본)을 기반으로, **㈜와이드가드와 운영 주체를 분리한 개인사업자 버전**입니다.
배포 대상: GitHub `aihp777/ansimlog` → Vercel → `https://ansimlog.kr/`

## 파일

| 파일 | 내용 |
|---|---|
| `index.html` | 단일 HTML(의존성 0). 자가점검·5분 타임라인·A4 PDF 인쇄·112 고정 바·제휴 상담 카드 |
| `robots.txt` | 전체 허용 + `Sitemap: https://ansimlog.kr/sitemap.xml` |
| `sitemap.xml` | `https://ansimlog.kr/` 1건 (lastmod 2026-12-09) |
| `qa/verify.py` | Playwright 자동 검증 **62항목**(기존 57 + 개인판 고지·canonical 5) → `qa/qa-report.json` |
| `qa/netcheck.py` | 외부 요청 0건·localStorage/sessionStorage/cookie 미사용 확인 |
| `qa/shots.py` | `ansimlog-*.png` 스크린샷 |
| `qa/ansimlog-요약표-검수.pdf` | 인쇄 결과(PDF) |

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
→ 62/62 PASS, 콘솔 에러 0, 페이지 예외 0  (qa/qa-report.json)
LD_LIBRARY_PATH=... python3 qa/netcheck.py
→ 총 요청 1(문서 1건) · 외부 요청 0 · localStorage 0 / sessionStorage 0 / cookie ''
```

## 배포

- **라이브**: `https://ansimlog.kr/` · `https://www.ansimlog.kr/` (Vercel 프로젝트 `ansimlog`, Git 연결 `aihp777/ansimlog` main 브랜치)
- DNS: 가비아 외부 DNS — `A @ 216.198.79.1`, `CNAME www 320bea0445fc188e.vercel-dns-017.com.` (TTL 600)
- `main`에 푸시하면 프로덕션 자동 배포.
