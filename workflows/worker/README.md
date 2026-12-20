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

- 스레드 관리 권한으로 `/미결등록`에 주제와 질문을 입력하고 `/미결`로 확인한다. 같은 주제의 `/결정`을 저장하면 확정으로 표시된다. `/결정조회`는 같은 채널 또는 스레드의 결정만 조회한다.
- 공개 GitHub repo와 spec 설정 후 `/질문`은 명세와 질문을 Gemini에 전달한다. `/api예시`는 feature와 일치하는 기능의 Markdown 제목 `## API` 아래 내용을 보여준다.
- `/pr검증`은 최신 커밋 체크 최대 10개를 조회한다. `/pr리뷰`는 공개 PR 첫 30개 파일 중 지원 확장자의 변경분 최대 12,000자를 Gemini에 보낸다. 외부 전송에 동의한 팀에서 사용한다.
- 로컬 검증은 `node --test worker.test.mjs`로 실행한다. 배포 후 허용 채널에서 명령을 실행하고 비허용 채널에서 접근 차단을 확인한다. 무료 한도와 실제 CPU 사용량은 Cloudflare 대시보드에서 확인한다.
