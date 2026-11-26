# AI 독립 리뷰 실습 기록

## 목적과 진행 이력

게시글 생성 서비스에 명세 위반을 넣고, 별도 리뷰 AI의 지적을 기존 테스트로 검증했다.
최초 실험은 커밋 없이 오류를 넣고 제거했다. 이번에는 같은 변경을 다시 적용하고
오류 삽입 → 리뷰·실패 검증 기록 → 수정·통과 검증 순서로 커밋을 남긴다.

## 1. 실습용 오류 삽입

대상 커밋은 `76576d1`이다. 이 커밋에는 의도적인 결함이 있으며 기능 테스트가 실패한다.

`CreatePostService.createPost`에서 domain 객체 생성 전 제목에 `trim()`을 적용했다.

```java
String title = command.title() == null ? null : command.title().trim();
Post post = new Post(title, command.content());
```

기능 명세는 유효한 입력의 공백 보존과 공백을 포함한 길이 검증을 요구한다.

## 2. 독립 리뷰와 실패 검증

최초 실험에서는 별도 리뷰 에이전트를 `fork_turns: none`으로 실행했다.
기존 대화와 삽입한 오류의 설명을 전달하지 않고 다음 자료를 검토하도록 요청했다.

- `AGENTS.md`
- `docs/features/create-post.md`
- `.agents/skills/architecture-review/SKILL.md`
- `src/main`과 `src/test`의 Java 코드

리뷰 에이전트는 코드 수정과 테스트 실행 없이 정적으로 검토했다.
이번 기록에는 그때 받은 리뷰를 사용했고, 오류 삽입 커밋에서 테스트를 다시 실행했다.
추가로 독립 리뷰를 수행한 것으로 집계하지 않는다.

| 리뷰 지적 | 발생 조건 | 예상 영향 |
| --- | --- | --- |
| 공백 보존 위반 | 제목이 `"  제목  "`인 정상 요청 | `"제목"`으로 변경해 저장 |
| 원문 길이 검증 우회 | 유스케이스에 `" " + "가".repeat(99) + " "` 전달 | 101자 원문이 99자로 줄어 저장소 호출 |

길이 검증 우회는 유스케이스 직접 호출 조건이다. HTTP 요청에서는 DTO의 `@Size`가
101자 원문을 먼저 거절한다. 두 지적은 같은 `trim()` 변경에서 발생한다.

검증 명령은 다음과 같다.

```powershell
.\gradlew.bat test --tests org.sopt.springagentlab.application.post.service.CreatePostServiceTest --tests org.sopt.springagentlab.architecture.ArchitectureRulesTest --rerun-tasks
```

오류 삽입 커밋에서 재실행한 결과는 다음과 같다.

| 검사 | 결과 |
| --- | --- |
| `ArchitectureRulesTest` | 5개 통과 |
| `CreatePostServiceTest` | 18개 중 2개 실패 |

실패한 사례는 `savesPostOnceAndReturnsGeneratedId`의 공백 보존 검증과
`doesNotCallRepositoryWhenDomainValidationFails`의 공백 포함 101자 제목 검증이다.
ArchUnit은 계층 의존성을 검사하므로 이 기능 결함에서는 통과한다.

## 3. 수정과 통과 검증

`trim()`을 제거하고 입력 제목을 그대로 `Post`에 전달하도록 수정했다.
원본의 공백과 길이가 domain 검증까지 유지되며, 기존 테스트의 assertion은 변경하지 않았다.

```powershell
.\gradlew.bat test --rerun-tasks
```

전체 테스트 83개가 모두 통과했다. 서비스 테스트 18개, ArchUnit 5개,
HTTP 연동 테스트 18개, domain 테스트 20개, JPA 저장소 테스트 2개,
Controller 테스트 19개, 컨텍스트 로딩 테스트 1개다.
별도 전체 build 명령은 이번 커밋 실습에서는 실행하지 않았다.

## 평가 범위

별도 리뷰 AI가 하나의 의도적 변경에서 발생하는 두 영향을 찾아냈고, 테스트로 대조했다.
리뷰 AI는 원본 테스트를 읽을 수 있었으며, 테스트와 Git 이력을 숨기는 실험은 하지 않았다.
이 결과는 한 사례에 대한 관찰이며 전반적인 리뷰 성능을 평가한 점수는 아니다.
Gradle 로그·XML은 `build/`에 생성되므로 커밋에는 결과 요약과 재현 명령을 남긴다.
