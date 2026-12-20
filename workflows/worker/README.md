# 스펙이 Cloudflare Workers 버전

Discord 슬래시 명령으로 실행한다. Node.js 24와 npm이 설치된 환경에서 이 폴더를 기준으로 진행한다. Wrangler는 Worker 배포와 D1 관리에 사용하는 CLI다.

## 프로젝트 설정

Discord 개발자 포털에서 앱을 만들거나 기존 앱을 선택한다. 해당 앱을 팀 서버에 bot, applications.commands 범위로 초대한다. 설정한 서버의 모든 사용자가 허용 채널에서 결과를 볼 수 있다. 명령 등록에는 앱 ID와 봇 토큰, Worker에는 앱의 Public Key가 필요하다.

아래 예시에서 서버와 채널 이름 자리를 실제 숫자 ID 문자열로 바꾼 뒤 한 줄 JSON으로 준비한다. 포럼 ID를 넣으면 그 아래 스레드도 허용한다.

```json
{
  "aepisode서버ID": {"channels":["팀포럼ID"]},
  "스터디서버ID": {"channels":["스터디포럼ID"],"repo":"apffkxhsls/spring-agent-lab","spec":"docs/features/create-post.md","feature":"게시글 생성"}
}
```

## 설치와 배포

1. PowerShell에서 `npx wrangler login` 후 `npx wrangler d1 create spec-i`를 실행한다. 반환된 데이터베이스 UUID를 wrangler.jsonc의 database_id에 넣는다.
2. `npx wrangler d1 execute spec-i --remote --file=./schema.sql`로 테이블을 준비한다. 기존 Python 봇의 SQLite와 별도 저장소다.
3. `npx wrangler deploy`를 실행하고 출력된 HTTPS 주소를 기록한다.
4. 각각 `npx wrangler secret put DISCORD_PUBLIC_KEY`, `npx wrangler secret put PROJECTS`를 실행해 공개 키와 한 줄 JSON을 입력한다. Gemini가 필요하면 같은 방법으로 GEMINI_API_KEY와 GEMINI_MODEL도 설정한다.
5. 로컬 환경변수 DISCORD_APP_ID, DISCORD_BOT_TOKEN, PROJECTS를 설정하고 `node register.mjs`를 실행한다. PROJECTS는 Worker에 입력한 JSON과 동일하게 지정한다. 토큰은 로컬에서만 사용한다. 같은 이름의 서버 명령은 갱신된다.
6. Discord Developer Portal → General Information → Interactions Endpoint URL에 Worker 주소를 저장한다. 기존 Python 봇을 같은 포럼에서 동시에 실행하면 일반 채팅도 처리하므로 사용 범위를 확인한다.

## 사용법

- `/도움말`에서 사용 예시를 확인한다. 답변은 Discord 임베드 카드로 표시된다.
- `/결정조회`의 주제에 “우리 로그인 방식은 뭐로 결정했더라?”처럼 입력할 수 있다. 현재 대화에서 주제가 정확히 일치하면 우선하고, 그 외에는 핵심 단어가 가장 많이 겹치는 주제를 최대 3개 표시한다.
- Notion을 쓰려면 해당 서버 설정에 `"notionPage": "하이픈을 제외한 32자리 페이지 ID"`를 추가한다. 읽기 전용 연결을 해당 페이지에 허용하고 `npx wrangler secret put NOTION_TOKEN_페이지ID`에서 페이지ID를 같은 32자리 값으로 대체해 토큰을 입력한다. 토큰은 PROJECTS에 넣지 않는다.
- 설정한 서버의 `/질문`은 GitHub 명세보다 Notion을 우선한다. 허용 채널의 팀원이 볼 수 있고 Gemini에 전달해도 되는 문서만 연결한다. 최상위 블록 첫 100개의 일반 텍스트 최대 12,000자와 질문을 전송한다. 중첩 블록과 하위 페이지 본문은 읽지 않는다.

- 스레드 관리 권한으로 `/미결등록`에 주제와 질문을 입력하고 `/미결`로 확인한다. 같은 주제의 `/결정`을 저장하면 확정으로 표시된다. `/결정조회`는 같은 채널 또는 스레드의 결정만 조회한다.
- 공개 GitHub repo와 spec 설정 후 `/질문`은 명세와 질문을 Gemini에 전달한다. `/api예시`는 feature와 일치하는 기능의 Markdown 제목 `## API` 아래 내용을 보여준다.
- `/pr검증`은 최신 커밋 체크 최대 10개를 조회한다. `/pr리뷰`는 공개 PR 첫 30개 파일 중 지원 확장자의 변경분 최대 12,000자를 Gemini에 보낸다. 외부 전송에 동의한 팀에서 사용한다.
- 로컬 검증은 `node --test worker.test.mjs`로 실행한다. 배포 후 허용 채널에서 명령을 실행하고 비허용 채널에서 접근 차단을 확인한다. 무료 한도와 실제 CPU 사용량은 Cloudflare 대시보드에서 확인한다.

## 팀 투표

스레드 관리 권한이 있는 팀원이나 관리자가 `/투표`에서 주제에 `로그인 방식`, 선택지에 `카카오 | 네이버 | 이메일`을 입력한다. 서로 다른 항목 2~4개를 각각 60자까지 입력할 수 있다.

팀원은 버튼으로 한 표를 행사하고 확정 전까지 바꿀 수 있다. D1에는 중복 집계를 막기 위해 사용자 ID와 선택을 저장한다. 관리 권한자가 **결과 확정**을 누르면 단독 1위가 같은 대화의 팀 결정으로 저장되고, 같은 주제의 미결 질문도 확정된다. 동점이거나 표가 없으면 투표가 계속된다. `/결정조회`에서 결과와 원본 링크를 확인한다.

기존 설치는 schema.sql을 D1에 다시 적용한 뒤 Worker를 배포하고 슬래시 명령을 다시 등록한다.

## 비공개 저장소와 API 검색

PROJECTS의 서버별 설정 예시다. 실제 서버와 채널 ID로 바꾼다.

```json
{
  "서버ID": {
    "channels": ["개발팀채널ID"],
    "repo": "organization/backend",
    "private": true,
    "specs": {"로그인": "docs/login.md", "회원 가입": "docs/join.md"},
    "openapi": "https://api.example.org/v3/api-docs"
  }
}
```

- 비공개 저장소는 해당 저장소만 선택한 읽기 전용 GitHub 토큰을 준비한다. API 파일은 Contents, PR은 Pull requests, 검사 결과는 Checks 읽기 권한이 필요하다. Checks를 지원하는 토큰을 사용한다. `npx wrangler secret put GITHUB_TOKEN_서버ID`에서 서버ID를 숫자로 바꿔 등록하고 만료 시 교체한다. 토큰은 PROJECTS에 넣지 않는다.
- 허용된 채널과 하위 스레드 구성원에게 저장소 권한과 무관하게 결과가 보인다. 팀 전용 채널만 허용한다. 비공개 저장소 자료는 /pr리뷰 및 /질문으로 AI에 보내지 않는다. Notion 연결은 별도다.
- specs와 openapi는 각각 선택 사항이다. 기존 spec과 feature도 유지된다. Markdown은 파일당 32KB까지 `## API` 섹션을 사용한다. OpenAPI는 1,000,000바이트 이하의 3.x JSON만 지원한다. 외부 참조는 따라가지 않는다.
- openapi는 신뢰하는 HTTPS JSON 주소(쿼리, 인증, 리디렉션 없이 접근 가능) 또는 저장소 기본 브랜치의 파일 경로(예: docs/openapi.json)를 넣는다. Swagger UI HTML 주소는 사용할 수 없다. 비공개 문서는 공개하지 말고 저장소 경로를 사용한다. 매 요청에 다시 읽으므로 서버 배포 또는 JSON 파일 갱신 이후 반영된다. 소스에서 파일을 자동 생성하지 않는다.
- /api예시 기능에 목록, 기능명, 태그, operationId, 경로 또는 GET /users를 입력한다. 일치하는 후보를 최대 15개 보여준다. 단일 결과는 JSON 예시와 응답 상태 최대 4개를 표시한다. 예시가 없으면 가능한 경우 필드와 타입을 보여준다. 긴 결과는 원문 링크에서 확인한다.
