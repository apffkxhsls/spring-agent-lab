# Proposal

## Why

스터디원이 Discord에서 게시글 기능을 질문하거나 새 기능을 요청하고, 합의한 내용을
GitHub 이슈와 OpenSpec 개발 계획까지 이어갈 수 있는 접수 흐름이 필요하다.
기존 명세·리뷰·ArchUnit 절차를 실제 팀 요청에 적용한다.

## What Changes

- 지정한 Discord 포럼에서 봇이 게시글 생성 명세와 코드 근거를 읽고 한국어로 답한다.
- Gemini API로 현재 지원하는 동작, 추가 질문이 필요한 요청, 신규 요청을 구분한다.
- 신규 요청은 사용자에게 보이는 동작과 완료 예시를 확인해 이슈 초안으로 정리한다.
- 담당자 역할을 가진 사용자가 실제 초안을 확인하고 승인한 경우 GitHub 이슈를 생성한다.
- n8n과 PostgreSQL로 초안·승인·이슈 생성 상태를 저장하고 재시도의 중복 생성을 막는다.
- 개발자는 승인된 이슈에서 OpenSpec 제안·구현·검증·보관 흐름을 이어간다.
- Windows 로컬 실행 안내, 비밀 설정 예제, 오프라인 회귀 테스트와 실제 연동 점검 절차를 제공한다.

## Capabilities

### New Capabilities

- `discord-request-intake`: Gemini 기반 명세 질의·추가 질문·버전이 있는 기능 요청 초안 작성.
- `approved-issue-handoff`: 담당자 승인, 지속적인 요청 상태 관리, GitHub 이슈 생성과 OpenSpec 인계.

### Modified Capabilities

해당 없음. 기존 게시글 API 계약과 domain·application·JPA 동작은 이번 변경 범위에 포함하지 않는다.

## Impact

- 새 코드는 `workflows/discord/`, n8n 구성과 SQL은 `workflows/n8n/`에서 관리한다.
- Gemini SDK와 Discord Python 라이브러리, HTTP 클라이언트 및 개발 테스트 의존성을 도입한다.
  버전은 구현 시 공식 호환성을 확인해 고정한다.
- Docker Compose로 접수용 n8n·PostgreSQL을 실행한다. Spring 실습용 H2와 별도로 운영한다.
- Discord 봇 토큰·포럼 ID·담당 역할 ID, Gemini API 키, GitHub 이슈 쓰기 자격 증명,
  봇과 n8n 사이 인증값을 로컬에서 설정해야 한다.
- 이번 제안은 모델 이름·계정 권한·서버 ID를 확정하지 않는다. 실연동 전에 사용자 환경에서 확인한다.
- 봇이 코드를 자동 실행하거나 OpenSpec 구현을 무인으로 시작하는 기능은 추가하지 않는다.
  승인된 이슈를 받은 개발자가 기존 개발 절차를 시작한다.
