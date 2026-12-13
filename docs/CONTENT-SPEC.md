# 청변 콘텐츠 패키지 표준 규격 v1.1 (블로그 발행 트리거 방식)
### (ChatGPT 전달용 — 이 규격대로 생성하면 홈페이지 자동 발행 시스템과 100% 호환됩니다)

ChatGPT의 산출물은 **패키지 폴더 1개**입니다. 이것을 Claude(자동화 시스템)에 전달하면
검증 → 검수 → 홈페이지 발행 → 블로그 연결까지 처리됩니다.

```
<사건폴더명>/                ← 예: 2026-12-school-학폭아님결정
├── package.json            ← ① 메타 + 홈페이지 성공사례 원고 (아래 스키마)
├── blog.md                  ← ② 네이버 블로그 최종 원고 (마크다운)
└── images/
    ├── 1.jpg                ← ③ 공개용 비식별 증빙 이미지 (첫 장 = 대표)
    └── 2.jpg                ← (선택) 추가 이미지
```

---

## 1. package.json 스키마

```jsonc
{
  "field": "school",                  // 필수. family|school|criminal|civil|admin
  "lawyer": "김성찬",                  // 필수. 김성찬 | 김수민
  "pii_cleared": false,               // 담당변호사가 비식별 검수를 마친 뒤에만 true.
                                      // true가 아니면 시스템이 발행을 차단함
  "source_post_title": "…",           // 필수. 네이버 블로그에 올릴 글 제목 '그대로'
                                      //  → 블로그 발행 자동 감지의 매칭 키
  "blog_url": null,                   // 이미 발행했으면 글 URL, 아니면 null
                                      //  형식: https://blog.naver.com/cheong_byeon/<글번호>
  "topic_ids": [],                    // 선택. 세부 업무분야 검색 인덱스 연결(비우면 Claude가 매핑)
  "center_feature": false,            // 선택. true면 전담센터 '대표 성공사례' 큐레이션 반영 지정
  "case": { … 아래 ②의 사례 객체 … }
}
```

### ② case 객체 (홈페이지 성공사례 원고)

| 필드 | 필수 | 규칙 |
|---|---|---|
| `title` | ✅ | **결과 중심 한 줄** (예: "학교폭력 아님 결정, 조치 없음으로 종결"). 45자 이내 권장. 사건번호·실명·학교명 금지 |
| `badge` | ✅ | 카드 우상단 핵심 결과. 2~8자 (예: "조치 없음", "전부 승소", "70% 감액") |
| `type_label` | ✅ | 사건 유형. **반드시 ` · `(가운뎃점)로 구분** — 상세페이지 해시태그가 이 구분자로 생성됨 (예: "심의위원회 · 조치 없음 방어") |
| `filter_categories` | ✅ | 분야별 허용 키만 사용(아래 표). **첫 번째 키가 대표 분류**로 '관련 사례' 추천 기준이 됨 |
| `filter_category_labels` | ✅ | 위 키의 한글 라벨(아래 표와 동일하게) |
| `summary` | ✅ | 1~2문장 요약(데이터 보관용) |
| `detail.summary_line` | ✅ | 상세페이지 상단 리드 문단 2~3문장 |
| `detail.issues` | ✅ | 쟁점 2~4개, 명사형 배열 (예: ["학교폭력 성립 여부", "심의위원회 진술 준비"]) |
| `detail.overview` | ✅ | 사건 개요 — 의뢰인이 처한 상황·분쟁 경위 (3~6문장) |
| `detail.assistance` | ✅ | 청변의 조력 — 실제 수행한 법률적 대응 (3~6문장) |
| `detail.result` | ✅ | 결과 — 기관·법원의 실제 판단 (2~4문장) |
| `detail.implications` | ✅ | 시사점 — 같은 상황 독자에게 주는 의미. **결과 보장 표현 금지** |
| `seo.title` | ✅ | `핵심결과 키워드 \| 법률사무소 청변` 형식, 60자 이내 |
| `seo.description` | ✅ | 80~160자. 사건 개요+결과 요약 (검색 결과 노출문) |
| `seo.image_alt` | ✅ | 이미지 설명 (예: "학교폭력 아님 결정 통지서 비식별 사본") |
| `review_status` | ✅ | 항상 `"pending_review"`로 생성. 이후 시스템이 관리: pending_review(검수 대기) → awaiting_blog(검수 완료·블로그 발행 대기, 미노출) → published(블로그 발행 감지 → 자동 발행) / failed(검증·배포 실패) |
| `source_note` |  | 원고 작성 근거 메모 (선택) |

**넣지 말 것(시스템이 자동 생성):** `id`, `success_case_no`, `display_order`, `image`, `legacy_case_id`

### 분야별 filter_categories 허용 키 (이 외 키는 발행 차단)

| field | key: 라벨 |
|---|---|
| family | divorce: 이혼 · 재산분할 / wira: 위자료 · 상간소송 / custody: 양육권 · 양육비 / inherit: 상속 / etc: 후견 · 성본 등 기타 |
| school | committee: 심의위원회 조치 / defense: 조치 없음 · 방어 / appeal: 행정심판 · 행정소송 / civil: 민사 손해배상 / evidence: 증거보전 / criminal: 형사 · 소년 |
| criminal | invest: 수사 단계 · 불송치/불기소 / leniency: 기소유예 / trial: 재판 · 집행유예/감형 / victim: 형사 고소 대리 / traffic: 음주 · 교통 / sex: 성범죄 대응 |
| civil | lease: 임대차 · 보증금 / estate: 부동산 · 전세사기 / money: 대여금 · 부당이득 / damages: 손해배상 / preserve: 사해행위 · 보전처분 / biz: 공사 · 영업 분쟁 |
| admin | discipline: 징계 · 소청심사 / work: 직장 내 분쟁 / industrial: 산업재해 |

### 문체·내용 규칙 (기존 91건과 동일 톤)

- 평서체 "~하였습니다 / ~합니다". 과장·광고 문구, 승소 보장 표현 금지
- 호칭: **의뢰인 / 상대방 / 피해학생·가해학생 측** — 실명·이니셜·학교명·사건번호 금지
- 수치(금액·비율·기간)는 결정문·판결문 원본과 일치해야 하며, **강제조정과 판결을 혼동 금지**
- 대법원 판례 인용은 허용 (예: 대법원 2013므2250) — 당사자 사건번호(20XX드단… 등)는 자동 차단됨

---

## 2. 콘텐츠 패키지 샘플 (school 분야 예시)

```json
{
  "field": "school",
  "lawyer": "김성찬",
  "pii_cleared": false,
  "source_post_title": "학교폭력 신고를 당했지만 '학교폭력 아님' 결정을 받은 사례",
  "blog_url": null,
  "topic_ids": [],
  "case": {
    "title": "학교폭력 아님 결정 — 조치 없음으로 종결",
    "badge": "조치 없음",
    "type_label": "심의위원회 · 조치 없음 방어",
    "filter_categories": ["defense", "committee"],
    "filter_category_labels": ["조치 없음 · 방어", "심의위원회 조치"],
    "summary": "학교폭력으로 신고된 의뢰인 학생이 심의위원회에서 학교폭력 아님 판단을 받아 아무런 조치 없이 종결된 사례입니다.",
    "detail": {
      "summary_line": "일방적 신고로 심의위원회에 회부된 의뢰인 학생을 대리하여, 사안의 경위와 증거를 정리한 의견서와 진술 준비로 '학교폭력 아님' 결정을 받았습니다.",
      "issues": ["학교폭력 성립 여부", "사안조사 단계 대응", "심의위원회 진술 준비"],
      "overview": "동급생 간 다툼이 학교폭력으로 신고되어 …(사건 경위 3~6문장)…",
      "assistance": "청변은 사안조사 단계부터 …(실제 조력 내용)…",
      "result": "심의위원회는 해당 사안이 학교폭력에 해당하지 않는다고 판단하여 조치 없음으로 종결하였습니다.",
      "implications": "신고 사실만으로 조치가 내려지는 것은 아니며, 초기 진술과 증거 정리가 결과를 좌우할 수 있습니다."
    },
    "seo": {
      "title": "학교폭력 아님 결정, 조치 없음 종결 | 법률사무소 청변",
      "description": "학교폭력으로 신고된 학생을 대리하여 심의위원회에서 '학교폭력 아님' 결정을 받아 조치 없이 종결된 실제 사례. 사안조사 대응부터 진술 준비까지의 과정을 정리했습니다.",
      "image_alt": "학교폭력대책심의위원회 조치 결정 통지서 비식별 사본"
    },
    "review_status": "pending_review",
    "source_note": "블로그 원고와 동일 사건, 결정 통지서 대조"
  }
}
```
(저장소의 `intake/_template/package.json`에도 빈 양식이 있습니다.)

---

## 3. 이미지 규격 및 파일명 규칙

| 항목 | 규격 |
|---|---|
| 형식 | jpg · png · webp |
| 내용 | 결정문·판결문·조정조서 등 **비식별 처리 완료본** (이름·주소·사건번호·학교명·주민번호 마스킹) |
| 방향 | 세로 문서 권장 (목록 카드 비율 1 : 1.18 — 세로 문서가 가장 잘 맞음) |
| 크기 | 제한 없음 — 발행 시 가로 1600px·품질 82%로 자동 최적화 |
| 파일명 | `1.jpg`, `2.jpg` … 숫자 또는 영문 소문자. **한글 파일명, '의견서/결정문원본/소장/카톡' 등이 들어간 파일명은 자동 차단** |
| 장수 | 1장 이상. **첫 장(정렬 순서 기준)이 대표 증빙 이미지**로 카드·상세·OG에 사용 |
| 발행 후 | 시스템이 `{사건ID}.jpg`(예: school-14.jpg)로 이름을 바꿔 호스팅 — 원본 파일명은 공개되지 않음 |

---

## 4. 콘텐츠 등록 및 자동 발행 방법 (운영 절차 — 블로그 발행이 트리거)

| 단계 | 담당 | 내용 |
|---|---|---|
| ① 패키지 전달 | 청변 | ChatGPT 산출 패키지(위 구조)를 Claude에게 전달 (대화에 첨부 또는 저장소 `intake/`에 업로드) |
| ② 등록 | 시스템 | 필수값·개인정보·중복(제목/원본글/블로그URL/이미지 해시) 검사 → 사건 ID 자동 부여 → **pending_review**(검수 대기, 미노출) |
| ③ 검수 승인 | 청변 | 원고·비식별 확인 후 "승인"(`pii_cleared: true` 필수) → **awaiting_blog**(블로그 발행 대기, 여전히 미노출) |
| ④ 블로그 게시 | 청변 | blog.md로 네이버에 최종 원고 게시 — **제목은 source_post_title과 글자 그대로 동일하게** |
| ⑤ 발행 감지 | 자동 | 10분 주기 RSS 감지 → 등록된 사례와 제목 매칭 → blog_url 기록, **published** 전환 |
| ⑥ 자동 발행 | 자동 | 상세페이지 + 분야 목록 + 허브 + 검색 인덱스 + sitemap + 구조화데이터 빌드·검증 → 자동 커밋 = 배포(1~2분). **검증 실패 시 커밋하지 않아 이전 버전 유지** |
| ⑦ 이력 | 자동 | publish-log + git 커밋에 성공/실패 기록. 롤백은 `git revert` 한 번 |

블로그 발행 확인 후에는 추가 승인 없이 자동 배포됩니다. 등록되지 않았거나 승인 전(pending_review)인 글은 블로그에 올라와도 절대 자동 발행되지 않습니다.

자동 갱신 범위: 성공사례 상세 / 분야별 목록 / 통합 허브 / 세부 업무분야 검색 / sitemap / SEO·구조화데이터.
전담센터 메인의 "대표 성공사례" 카드는 큐레이션 영역이라 자동 교체되지 않음 — 올리고 싶은 사건을 지정하면 Claude가 함께 반영.

---

## 5. 블로그 발행 감지 및 홈페이지 배포 방식

- **감지**: GitHub Actions가 **10분마다** 네이버 블로그 공개 RSS(`rss.blog.naver.com/cheong_byeon.xml`)를 확인합니다. (깃허브 스케줄 특성상 혼잡 시간대에는 수 분~수십 분 지연될 수 있음 — 급하면 아래 즉시 발행 사용)
- **매칭**: 새 글 제목과 awaiting_blog 사례의 `source_post_title`을 비교(공백·기호 무시, 정확 일치). → **블로그 글 제목은 package.json의 source_post_title과 글자 그대로 같게 게시하는 것이 중요합니다.**
- **즉시 발행(감지 주기 생략)**: ① Claude에게 "사례ID + 글URL" 전달, 또는 ② GitHub 저장소 Actions 탭 → blog-rss-sync → Run workflow에 case_id·blog_url 입력(휴대폰 GitHub 앱에서도 가능). 동일 파이프라인으로 즉시 검증·발행됩니다.
- **발행**: 매칭되면 blog_url 기록 → published 전환 → 상세·목록·허브·검색 인덱스·sitemap 빌드와 검증을 거쳐 자동 커밋·배포. 상세페이지에는 "이 사건 블로그 글 보기" 링크가 함께 생성됩니다.
- **배포 체계**: GitHub Pages — push가 곧 배포. 모든 콘텐츠 변경은 커밋마다 자동 검사(JSON·개인정보 패턴·빌드 재현·링크)가 돌고, 실패 시 ✖ 표시와 함께 되돌립니다.
- 네이버 로그인·비공식 API·브라우저 자동화는 사용하지 않습니다.

---

### ✅ ChatGPT 체크리스트 (패키지 넘기기 전)
1. field·filter_categories가 허용 키 표와 일치하는가
2. type_label을 ` · `로 구분했는가
3. 수치·결과가 결정문 원본과 일치하는가 (강제조정/판결 구분)
4. 사건번호·실명·학교명이 본문·이미지·파일명 어디에도 없는가
5. source_post_title = 네이버에 올릴 글 제목 그대로인가
6. review_status는 "pending_review", pii_cleared는 변호사 확인 전 false인가


---

# v1.2 확장 — GEO/AEO 필드 및 법률정보(가이드) 패키지

v1.1 패키지는 그대로 유효하다. 아래는 **추가 선택 필드**와 **가이드 패키지**의 규격이다.
목적: 블로그 콘텐츠를 만들 때 홈페이지용 법률정보 원고·관련 사례 링크·작성자·구조화 데이터·사이트맵 반영분까지 한 번에 생성한다.

## A. case 객체 추가 필드 (성공사례용, 모두 선택)

```jsonc
"qa": {                              // 상세 페이지 상단 Q&A 블록 (있을 때만 노출)
  "question": "의뢰인이 실제로 물었던 질문 1문장 (블로그 제목이 질문형이면 그대로)",
  "answer": "2~3문장 결론 — 결과와 결정적 이유. detail.result와 모순 금지",
  "review_status": "derived_pending_review"   // 변호사 확정 시 approved로
},
"related_guides": [                  // 관련 법률정보 링크 (있을 때만 '관련 법률정보' 섹션 노출)
  {"url": "/guides/<slug>.html", "label": "가이드 제목"}
]
```
규칙: qa.question은 실제 질문(블로그 제목 등 변호사가 쓴 문장)만. 사실관계를 새로 만들지 않는다.

## B. 가이드(법률정보) 패키지 — content/guides.json 항목 1개

가이드는 intake 폴더 대신 **guides.json에 항목을 추가**하는 방식으로 발행한다.
빌드: `python3 tools/build_guides.py` → guides/<slug>.html + guides/index.html + sitemap 자동 반영.

```jsonc
{
  "id": "guide-<분야>-NN",
  "slug": "url-슬러그",              // guides/<slug>.html
  "status": "approved",              // approved만 빌드됨
  "category": "criminal|school|family|civil|admin",
  "eyebrow": "영문 소제목", "crumb": "브레드크럼 짧은 제목",
  "title": "페이지 제목(질문을 품은 서술형)",
  "author": "kim-sungchan | kim-sumin",   // 원본 블로그 글의 실제 작성 변호사
  "date_published": "YYYY-MM-DD", "date_modified": "YYYY-MM-DD",
  "seo": {"title": "...| 법률사무소 청변", "description": "120~160자"},
  "lead": {"question": "핵심 질문 1문장", "answer": "2~4문장 결론"},
  "sections": [{"h": "소제목", "body": "<p>…</p> (HTML, 조문 인용은 <div class=\"law\">)"}],
  "related_cases": ["https://blog.naver.com/cheong_byeon/<글번호>" 또는 "<case-id>"],
     // 빌드가 사례 레지스트리로만 해석. 미등록이면 자동 건너뜀(추측 금지)
  "related_pages": [{"url": "...", "label": "..."}],
  "sources": [{"url": "블로그 원문", "title": "원문 제목"}]   // citation으로 JSON-LD에 들어감
}
```

작성 규칙(성공사례와 동일하게 적용):
- 본문·조문·판례·수치는 **원본 블로그 글이나 확인된 자료에 있는 것만** 쓴다. 임의 생성 금지.
- 의뢰인·관계자 비식별 유지. 주소·연락처 등 변동 정보는 쓰지 않는다(공통 템플릿이 처리).
- 양방향 링크: 가이드의 related_cases에 넣은 사례에는 사례 JSON의 related_guides도 함께 채운다.

## C. ChatGPT 패키지 산출물에 추가할 것 (블로그 글 제작 시)

기존 산출물(package.json + blog.md + images/)에 더해, 다음을 함께 생성하면 Claude가 그대로 반영한다.
1. `guide.json` (선택) — 해당 주제의 법률정보 페이지 신설·갱신분 (위 B 스키마)
2. package.json의 `qa`, `related_guides` 필드
3. 블로그 글 본문 마지막에 홈페이지 관련 사례·가이드 링크 1~2개 (역링크)
