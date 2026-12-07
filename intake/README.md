# 콘텐츠 패키지 반입함 (intake/)

ChatGPT로 작성한 **네이버 블로그 원고 + 홈페이지 성공사례 원고**를 한 묶음으로 넣는 곳입니다.
폴더 하나 = 사건 하나. 처리(발행 또는 반려)가 끝난 폴더는 삭제합니다.

> ⚠️ **이 저장소는 공개 저장소입니다.** 비식별 처리가 끝난 공개용 자료만 넣습니다.
> 사건 원본(의견서·결정문 원본·소장·의뢰인 대화·사건번호·미성년자 정보)은 절대 넣지 않습니다.
> `pii_cleared: true`는 담당변호사가 비식별 검수를 마쳤다는 선언이며, 이 값이 없으면 파이프라인이 차단합니다.

## 폴더 구성

```
intake/2026-12-family-OOO사건/
├── package.json     ← 아래 양식
├── blog.md          ← 네이버 블로그 원고 (보관·대조용, 홈페이지 미게시)
└── images/
    └── 1.jpg        ← 공개용 비식별 증빙 이미지 (첫 장이 대표 이미지)
```

## package.json 양식

`_template/package.json`을 복사해서 채웁니다. 필수 항목이 비면 발행이 중단됩니다.

| 항목 | 설명 |
|---|---|
| field | family / school / criminal / civil / admin |
| lawyer | 담당변호사 (김성찬 / 김수민) |
| pii_cleared | 비식별 검수 완료 시 true (담당변호사 확인 후) |
| source_post_title | 네이버 블로그에 올릴(올린) 글 제목 — RSS 자동 연결의 매칭 키 |
| blog_url | 이미 발행했다면 글 URL, 아니면 null (RSS가 자동으로 채움) |
| topic_ids | 세부 업무분야 검색 인덱스에 연결할 토픽 ID 목록 (content/practice-topics.json 참고, 선택) |
| case | 홈페이지 성공사례 원고 — 기존 content/success-*-cases.json 의 사례 1건과 동일 구조 |

## 발행 절차

```bash
# 1) 등록(검수 대기) — 홈페이지에는 노출되지 않음
python3 tools/publish_case.py intake/<폴더>

# 2) 담당변호사 검수 후 승인·발행 (빌드+검증까지)
python3 tools/publish_case.py --approve-id family-21

# (또는 1·2를 한 번에)
python3 tools/publish_case.py intake/<폴더> --approve

# 3) 커밋·푸시 = 배포
git add -A && git commit -m "성공사례 발행: family-21 ..." && git push

# 리허설(실파일 무변경)
python3 tools/publish_case.py intake/<폴더> --dry-run
```

파이프라인이 자동으로 처리하는 것: 사건 ID 부여 · 중복 차단 · 개인정보 스캔 · 이미지 최적화 ·
상세 페이지/분야 목록/허브/검색 인덱스/sitemap 재빌드 · 산출물 검증 · 발행 이력 기록(content/publish-log.json).
실패 시 작업트리를 원복하고 배포를 중단합니다.

## 되돌리기(롤백)

배포는 커밋 단위이므로 `git revert <커밋>` 후 푸시하면 이전 버전으로 복구됩니다.
커밋 이력과 content/publish-log.json이 발행 기록입니다.
