## ADDED Requirements

### Requirement: 서버리스 Discord 명령
Worker는 Discord 서명을 검증하고 등록된 서버와 채널에서만 슬래시 명령을 처리해야 한다(SHALL).
결정과 질문을 서버 및 대화별로 D1에 저장하고 GitHub 미연결 프로젝트에서도 사용할 수 있어야 한다(SHALL).

#### Scenario: 팀별 결정 분리
- **WHEN** 서로 다른 서버에서 같은 주제를 조회한다
- **THEN** 각 서버와 현재 대화에서 확정한 내용만 표시한다

### Requirement: PR 검사 결과 조회
봇은 지정 포럼에서 `!PR검증 번호`를 받으면 프로젝트의 공개 GitHub PR 최신 커밋의 실제 체크 상태와 검사 페이지 링크를 보여줘야 한다(SHALL).

#### Scenario: 체크가 아직 없음
- **WHEN** PR 최신 커밋에 등록된 체크가 없다
- **THEN** 봇은 검사 결과가 없다고 표시한다

### Requirement: PR 변경분 리뷰
봇은 `!PR리뷰 번호`로 공개 PR의 Java 소스·테스트·기능 명세 변경분을 검토해야 한다(SHALL).
AI 리뷰 결과에 기준 커밋을 표시하고 검사 실행 여부를 임의로 주장해서는 안 된다(MUST NOT).

#### Scenario: 조회 중 PR 업데이트
- **WHEN** 변경 파일을 읽는 도중 PR의 최신 커밋이 바뀐다
- **THEN** 봇은 검토를 중단하고 다시 요청하도록 안내한다

### Requirement: 명세에 근거한 API 예시
봇은 `!API예시 게시글 생성`을 받으면 기준 커밋의 명세에 기록된 HTTP 경로, JSON 요청, 성공 및 입력 오류 응답을 표시해야 한다(SHALL).

#### Scenario: 게시글 생성 요청 형식 조회
- **WHEN** 팀원이 게시글 생성 API 예시를 조회한다
- **THEN** 봇은 Gemini 호출 없이 명세의 예시와 기준 커밋을 표시한다
