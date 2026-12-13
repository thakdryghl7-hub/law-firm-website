# 청변 콘텐츠 발행 파이프라인 — 운영 가이드

블로그 원고 + 홈페이지 성공사례를 한 패키지로 받아, 검수된 것만 홈페이지에 발행하고
네이버 블로그 발행을 RSS로 감지해 자동 연결하는 체계입니다.

## 아키텍처 한 장 요약

```
ChatGPT 작성 ──▶ intake/<사건>/ 패키지     (package.json + blog.md + images/)
                     │  tools/publish_case.py
                     │   ├─ 필수 필드·스키마 검증
                     │   ├─ 개인정보 스캔(사건번호·주민번호 패턴, 판례 인용은 허용)
                     │   ├─ 중복 차단(제목·원본글·블로그URL·이미지 해시, 5개 분야 대조)
                     │   ├─ 사건 ID 자동 부여(family-21 …) + 이미지 최적화
                     │   └─ content/success-*.json 병합  → review_status: pending_review
                     ▼
        담당변호사 검수  ──▶  --approve-id  ──▶  review_status: approved
                     │   ├─ build_success.py  (상세 + 분야 목록 + sitemap)
                     │   ├─ build_topics.py   (세부 업무분야 검색 인덱스, topic_ids 지정 시)
                     │   └─ 산출물 검증(원고 반영·LD·링크·sitemap) — 실패 시 원복·중단
                     ▼
        git commit & push  =  배포 (GitHub Pages)
                     │
        GitHub Actions
          ├─ content-validate: 모든 콘텐츠 변경에 JSON·개인정보·빌드 재현·링크 검사 (안전망)
          └─ blog-rss-sync: 10분마다 네이버 RSS 확인 → 검수 완료(awaiting_blog) 사례와 매칭된 새 글을 자동 발행(빌드·검증·커밋)
```

- **검수 게이트**: `review_status`가 approved 계열이 아니면 빌더가 아예 노출하지 않음(기존 체계 재사용).
- **발행 기록**: `content/publish-log.json` + git 커밋 이력. **롤백**: `git revert <커밋>` 후 푸시.
- **관리 시스템**: 별도 서버 없이 GitHub 저장소가 CMS 역할(콘텐츠·검수 상태·이력·접근 제어=저장소 권한).

## 일상 운영 절차 (사건 1건 발행)

1. ChatGPT에서 패키지 생성 → `intake/2026-12-family-사건명/`에 저장 (`intake/_template/` 복사)
2. `python3 tools/publish_case.py intake/<폴더>` → 검수 대기 등록 (사이트 미노출)
3. 담당변호사: 원고·비식별 확인 → `package.json`의 `pii_cleared: true` 확인
4. `python3 tools/publish_case.py --approve-id family-NN` → 빌드+검증
5. `git add -A && git commit && git push` → 1~2분 내 사이트 반영, intake 폴더 삭제
6. 네이버 블로그에는 blog.md로 **수동 게시** (공식 게시 API 없음)
   → 이후 RSS 워크플로가 글을 감지해 성공사례의 "관련 블로그 글" 링크를 자동 연결
   → 즉시 연결하려면: `python3 tools/publish_case.py --set-blog-url family-NN <글URL>`

## 금지·주의

- 이 저장소는 **공개**입니다. 원본 의견서·결정문·소장·의뢰인 대화·사건번호·미성년자 정보는
  intake에도, 어디에도 넣지 않습니다. 파이프라인이 패턴으로 차단하지만 1차 책임은 작성 단계에 있습니다.
- cases/·success-*.html·sitemap.xml은 **빌더 산출물**이므로 직접 수정하지 않습니다
  (직접 수정하면 content-validate의 "빌드 재현" 검사가 실패합니다).
- 네이버 로그인 우회·비공식 API·브라우저 자동화는 사용하지 않습니다.

## 기술 제약

- 네이버 블로그 **게시**는 수동(공식 API 부재). 자동화 범위는 발행 *감지*와 링크 연결까지.
- RSS는 최신 글 위주로 노출되므로 아주 오래된 글은 수동 연결(--set-blog-url) 필요.
- 전담센터(이혼·학폭) 메인의 "대표 성공사례"는 큐레이션 영역이라 자동 갱신하지 않음
  (새 사례를 대표로 올리려면 해당 저장소 카드 교체 — 요청 시 반영).
- GitHub Pages는 푸시 즉시 공개되므로, 1차 게이트는 publish_case.py(로컬에서 실패 시 원복),
  2차는 Actions(실패 시 커밋에 ✖ 표시 → `git revert`). 푸시 전 차단이 필요하면
  Pages를 브랜치 보호 + PR 전용으로 전환하는 옵션이 있음(운영 번거로움 증가).

## 비용

- GitHub Pages·Actions(공개 저장소): **무료**. RSS 워크플로 10분 주기 × 약 30초 — 공개 저장소는 무제한.
- 별도 서버·DB 없음. 추가 비용 0원.

## 블로그 썸네일 표준 템플릿 (2026-12 확정)

- 템플릿: `tools/thumbnail/template.html` (A안 — 프로필 사진 + 하단 네이비 그라데이션 밴드, 그라데이션은 가슴 라인부터)
- 생성: `node tools/make_thumbnail.mjs 출력.png --title "첫줄<br><em>강조</em>,<br>둘째줄" [--kicker] [--sub] [--photo]`
- 출력 2000×2000(1:1), 키워드는 `<em>`으로 하늘색 강조, 기본 사진은 김성찬 대표변호사(로고 포함) 프로필
