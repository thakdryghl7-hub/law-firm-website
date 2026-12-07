# 법률사무소 청변 브랜드북 (A5 · 12p · 중철)

## 파일 구성
| 파일 | 용도 |
|---|---|
| `cheongbyeon_brandbook_print.pdf` | **인쇄 입고용.** 12페이지 개별(독서 순서), 재단여유 3mm 포함 154×216mm, 300dpi, CMYK |
| `cheongbyeon_brandbook_preview.pdf` | 확인용. 완성 크기 148×210mm, 재단 표시 없음 (RGB) |
| `cheongbyeon_brandbook_spreads.pdf` | 펼침면 확인용. 표지 / 02-03 / 04-05 / 06-07 / 08-09 / 10-11 / 뒷표지 |
| `cheongbyeon_brandbook_mockup.png` | 표지 + 내부 펼침면 목업 |
| `previews/p01~p12.png` | 페이지별 미리보기 PNG |
| `content.md` | 수록 문안 확정본 + 콘텐츠 변경 보고 |
| `source/` | 수정 가능한 원본 (아래 참조) |
| `assets/` | 사용 이미지 원본 (로고·프로필·사무실 사진) |

## 인쇄소 주문 사양
- 완성 규격: A5 세로 148×210mm, 표지 포함 12p, **중철제본**
- 인쇄: 양면 컬러 / 표지 스노우 250g 무광코팅 / 내지 스노우 150g
- 재단여유: 사방 3mm 포함된 데이터 (154×216mm)
- 입고 파일: `cheongbyeon_brandbook_print.pdf` (1~12p 독서 순서 — **판배열(터잡기)은 인쇄소에서 진행**)
- 초도 수량: 200부

## 디자인 시스템
- 컬러: 딥 네이비 `#0A192F` / 웜 아이보리 `#F6F3EC` / 골드 `#B49563` / 본문 `#232F42`
- 제목: Noto Serif KR (SIL OFL) — https://fonts.google.com/noto/specimen/Noto+Serif+KR
- 본문: Pretendard (SIL OFL) — https://github.com/orioncactus/pretendard
- 두 폰트 모두 무료·상업 인쇄 허용. 본 데이터는 300dpi 래스터라 폰트 임베딩 이슈 없음

## 수정 방법
1. `source/book.html`이 12면 전체의 디자인 원본(1mm=4px 스케일). 텍스트·레이아웃 수정은 이 파일에서
2. 폰트 4종(Pretendard Regular/SemiBold/ExtraBold/Black + NotoSerifKR)을 `fonts/` 폴더로 받아 book.html 기준 상위 경로에 배치
3. `source/render.mjs`(Playwright, deviceScaleFactor 2.953125)로 12면 PNG 재렌더 → PDF 재생성 스크립트는 세션 로그 참조
4. QR 원본: `source/qr/*.png` + `source/qr/urls.json` (UTM 포함 최종 URL)

## QR코드 (전부 실제 인식 검증 완료)
| 용도 | URL (UTM 포함) |
|---|---|
| 공식 홈페이지 (P11) | cheongbyeon.co.kr/?utm_source=offline&utm_medium=brochure&utm_campaign=cheongbyeon_brandbook&utm_content=main |
| 이혼·가사 센터 (P6·P11) | divorce.cheongbyeon.co.kr/?…&utm_content=divorce |
| 학교폭력 센터 (P6·P11) | school.cheongbyeon.co.kr/?…&utm_content=school |
| 상담 신청 (P12) | cheongbyeon.co.kr/contact.html?…&utm_content=contact |
- 인쇄 크기: P6 17.5mm / P11 21.5mm / P12 23mm, 전부 흰 배경 칩 위 배치

## 제작 환경의 한계 (명시)
- **PDF/X-4 및 ICC 프로파일 적용 불가**: 본 환경에서 CMYK 변환은 ICC 없이 수행됨(표준 변환). 인쇄소에서 자사 프로파일(통상 Coated FOGRA39 또는 국내 스노우지 표준)로 최종 확인 권장
- 텍스트는 300dpi 래스터(벡터 아님). 상업 인쇄 품질로 충분하나, 벡터 입고가 필수인 인쇄소라면 사전 확인 필요
- 중철 크리프(creep) 보정은 미적용 — 12p(3장)는 통상 보정 불요하나 인쇄소 확인 권장

## 최종 인쇄 전 확인 사항
- [ ] 전화번호 010-9911-2793 / 주소 741호 표기 확인 (반영됨)
- [ ] 두 변호사 약력 최종 컨펌 (content.md 변경 보고 4건 확인)
- [ ] QR 4종 스마트폰 실물 테스트 (화면 또는 시안 출력물로)
- [ ] 인쇄소에 1~12p 독서 순서 입고임을 고지 (판배열 인쇄소 진행)
