# 청변 콘텐츠 발행 MCP 서버 — 배포·연결 가이드

ChatGPT에서 "블로그 최종본이야, 홈페이지도 연동해 줘" 한마디로 콘텐츠를 등록·검수·발행하기 위한
원격 MCP 서버입니다. 발행 로직은 이 저장소의 v1.1 파이프라인(publish_case.py + GitHub Actions)을
그대로 호출하며, 서버는 Cloudflare Workers 무료 플랜에서 돌아갑니다.

## 1회 설치 (약 15분)

### ① GitHub 토큰 (서버 전용 — 채팅에 붙여넣지 말 것)
GitHub → Settings → Developer settings → **Fine-grained personal access tokens** → Generate:
- Repository access: **law-firm-website 한 개만**
- Permissions: **Contents: Read and write**, **Actions: Read and write** (그 외 전부 No access)

### ② Cloudflare 배포
```bash
cd mcp-server
npx wrangler login                       # Cloudflare 계정 연결(무료 플랜 가능)
npx wrangler kv namespace create CB_KV   # 출력된 id를 wrangler.toml에 기입
npx wrangler secret put GITHUB_TOKEN     # ①의 토큰 입력(화면에 남지 않음)
npx wrangler secret put MCP_SECRET       # 긴 무작위 문자열(예: openssl rand -hex 24)
npx wrangler deploy
```
배포 주소: `https://cheongbyeon-mcp.<계정서브도메인>.workers.dev`

### ③ ChatGPT 연결
ChatGPT → 설정 → **커넥터(Connectors)** → 고급/개발자 모드 → **사용자 지정 커넥터 추가**
- MCP Server URL: `https://cheongbyeon-mcp.<서브도메인>.workers.dev/mcp/<MCP_SECRET>`
- 인증: **없음(No authentication)** — 비밀 경로가 접근 통제 역할 (기존 네이버 검색광고 MCP와 동일한 방식)
- 연결 후 도구 10종이 보이면 완료. `get_content_spec` 호출로 동작 확인.

## 도구 10종

| 도구 | 역할 |
|---|---|
| get_content_spec | 표준 규격 v1.1 전문 조회 (패키지 작성 전 필수) |
| validate_content_package | 등록 전 사전 검증 (필드·filter 키·개인정보·중복) |
| register_content_package | 신규 등록 → pending_review (package + blog_md + images) |
| update_content_package | 검수 단계 수정 (승인 후 수정 불가) |
| preview_content | 발행 예정 원고·SEO·이미지 확인 |
| approve_content | **변호사 승인** — confirm:"승인" + pii_cleared:true 필수 → awaiting_blog |
| link_blog_post | 블로그 URL 직접 등록 → 즉시 발행 (RSS 대기 생략) |
| get_content_status | 초안/사례 상태 조회 |
| get_publish_result | 발행 결과·홈페이지 URL 확인 |
| list_content_packages | 초안 목록 + 최근 발행 이력 |

## 이미지 전송

`images` 배열에 둘 중 한 형식 (첫 번째가 대표 증빙):
- `{"url": "https://…"}` — 서버가 직접 다운로드(권장, 네이버 postfiles 등). 8MB 한도
- `{"base64": "…", "name": "1.jpg"}` — 작은 이미지 직접 전송

※ ChatGPT 대화에 첨부한 파일은 MCP로 자동 전달되지 않으므로, 이미지는 URL로 주거나
   ChatGPT가 생성·비식별 처리한 이미지를 base64로 넘깁니다.

## 보안 설계

- 비밀 경로(MCP_SECRET) 없이는 404 — 외부 접근 차단
- GitHub 토큰은 Cloudflare Secret에만 존재(저장소·채팅 미노출), 권한은 이 저장소로 한정
- 승인 없는 발행 불가: confirm:"승인" + pii_cleared:true → 이후에도 네이버 발행이 있어야 공개
- 개인정보 패턴은 서버(1차)와 파이프라인(2차)에서 이중 차단, 중복 등록 차단
- 삭제 도구 없음 · 발행된 콘텐츠 수정 도구 없음(수정은 저장소에서만)
- 전 호출 감사 로그(KV, 1년 보관) + publish-log + git 이력
- 빌드·검증 실패 시 커밋되지 않음 → 기존 홈페이지 유지

## 비용·제약

- Cloudflare Workers 무료: 10만 요청/일, KV 포함 — 사실상 0원
- 발행 소요: 승인 → awaiting_blog 약 1~2분(Actions), 블로그 감지 → 공개 약 2~4분(+RSS 주기 최대 10여 분)
- ChatGPT 커넥터는 조직/플랜에 따라 개발자 모드 활성화가 필요할 수 있음
