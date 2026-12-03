## ADDED Requirements

### Requirement: PR 검사 결과 조회
봇은 지정 포럼에서 `!PR검증 번호`를 받으면 프로젝트의 공개 GitHub PR 최신 커밋의 실제 체크 상태와 검사 페이지 링크를 보여줘야 한다(SHALL).

#### Scenario: 체크가 아직 없음
- **WHEN** PR 최신 커밋에 등록된 체크가 없다
- **THEN** 봇은 검사 결과가 없다고 표시한다
