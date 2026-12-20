# spring-agent-lab

Spring Boot 게시글 생성 API로 AI 개발 하네스를 실습하는 프로젝트입니다.
문서로 요구사항을 정하고, 계층별 구현·독립 리뷰·테스트·커밋으로 결과를 확인합니다.

## 환경

- Java 21 JDK
- Spring Boot 4.1.2, Gradle Wrapper 9.8.2
- Spring Web MVC, Validation, Spring Data JPA, H2
- JUnit Jupiter, ArchUnit 1.5.1
- 실행 예시는 Windows PowerShell 기준입니다. 현재 Hook 스크립트는 Windows 전용입니다.

프로젝트 루트에서 명령을 실행합니다. JDK 21이 Gradle toolchain에서 탐지되어야 하며,
최초 실행에는 Gradle 배포본과 의존성을 내려받을 네트워크 및 캐시 쓰기 권한이 필요합니다.

## 처음 실행하기

```powershell
git clone https://github.com/apffkxhsls/spring-agent-lab.git
cd spring-agent-lab
java -version
.\gradlew.bat --version
.\gradlew.bat test
.\gradlew.bat bootRun
```

애플리케이션이 실행된 상태에서 다른 PowerShell 창으로 요청합니다.

```powershell
$body = @{ title = '  첫 번째 게시글  '; content = '본문입니다.' } | ConvertTo-Json
$response = Invoke-WebRequest -Uri http://localhost:8080/api/v1/posts -Method Post `
    -ContentType 'application/json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($body))
$response.StatusCode
$response.Content
```

정상 입력은 HTTP 201과 `{"id":1}` 형태로 응답합니다. ID는 DB가 생성합니다.
입력 오류는 HTTP 400과 `{"message":"오류 설명"}`으로 응답합니다.
제목·본문의 null, 빈 문자열, 공백만 있는 값은 거절하고, 제목은 최대 100자,
본문은 최대 5,000자를 허용합니다. 앞뒤 공백도 길이에 포함하고 그대로 보존합니다.
상세 조건은 [게시글 생성 명세](docs/features/create-post.md)를 참고합니다.

기본 로컬 실행은 별도 외부 DB 설정 없이 내장 H2를 사용합니다.
실습용 메모리 DB이므로 애플리케이션 종료 후 데이터를 유지하는 용도로 사용하지 않습니다.

## 문서와 도구의 역할

| 구성 | 역할 | 위치 |
| --- | --- | --- |
| 프로젝트 지침 | 계층 의존성, 변경 범위, 검증·보고 기준 | [AGENTS.md](AGENTS.md) |
| 기능 명세 | 정상·실패·경계 조건과 HTTP 계약 | [create-post.md](docs/features/create-post.md) |
| 작업 절차 | 계획부터 검증과 단계별 커밋까지의 순서 | [development-workflow.md](docs/development-workflow.md) |
| 리뷰 Skill | 명세·코드·테스트 대조 절차 | [architecture-review](.agents/skills/architecture-review/SKILL.md) |
| ArchUnit | 운영 코드의 계층 의존성 검사 | [ArchitectureRulesTest](src/test/java/org/sopt/springagentlab/architecture/ArchitectureRulesTest.java) |
| Stop Hook | 응답 종료 시 아키텍처 검사 실행 | [hooks.json](.codex/hooks.json), [스크립트](.codex/hooks/stop-architecture.ps1) |
| 실습 기록 | 의도적 결함, 독립 리뷰, 테스트 결과 | [ai-independent-review.md](docs/study/ai-independent-review.md) |

## 구현 구조

```text
presentation → application 입력 포트 → CreatePostService → Post 검증
                                           ↓
                                 application 저장 포트
                                           ↑ 구현
                          infrastructure의 JPA 저장 어댑터 → H2
```

- domain은 제목과 본문의 유효성을 보호하며 Spring·JPA에 의존하지 않습니다.
- application은 유효한 Post를 만든 뒤 저장소를 호출하고 생성 ID를 반환합니다.
- infrastructure는 Post를 별도 JPA 엔티티로 바꾸어 저장합니다.
- presentation은 요청 검증과 HTTP 응답·오류 변환을 담당합니다.
- configuration은 저장소 포트를 받아 순수 Java 서비스의 Bean을 생성합니다.
- 저장 트랜잭션은 `PostPersistenceAdapter.save()`에서 적용합니다.

## 검증 명령과 범위

```powershell
# 아키텍처 검사만 실행
.\gradlew.bat test --tests org.sopt.springagentlab.architecture.ArchitectureRulesTest

# 게시글 생성 서비스 테스트만 실행
.\gradlew.bat test --tests org.sopt.springagentlab.application.post.service.CreatePostServiceTest

# 전체 테스트
.\gradlew.bat test

# 전체 빌드
.\gradlew.bat build
```

Gradle이 UP-TO-DATE로 기존 결과를 재사용할 수 있습니다.
실제 재실행을 확인하려면 명령 뒤에 `--rerun-tasks`를 붙입니다.
검사 대상을 좁혀도 필요한 코드·테스트 컴파일은 수행합니다.

| 검사 | 확인하는 것 |
| --- | --- |
| domain·application 단위 테스트 | 입력 검증, 원문 보존, 잘못된 입력에서 저장소 미호출 |
| Controller 테스트 | 상태 코드·오류 응답, 요청 오류에서 유스케이스 미호출 |
| JPA 저장소 테스트 | 실제 H2 저장·생성 ID·최대 길이·공백 보존 |
| HTTP 연동 테스트 | 실제 HTTP 요청부터 H2까지 연결, 응답 ID로 저장값 조회 |
| ArchUnit | domain 독립성, application의 HTTP·JPA/외부 계층 의존 금지, presentation/infrastructure 분리, 입력 포트 사용 |

ArchUnit은 테스트 코드를 제외한 운영 코드를 검사합니다. configuration의 Bean 연결은
금지 규칙의 출발점에서 제외합니다. 정적 의존성을 검사하므로 문자열·리플렉션 기반
동적 참조와 업무 동작의 정확성은 기능 테스트로 따로 확인해야 합니다.

## 스터디 진행과 기록

**명세 확인 → 변경 계획 → 구현 → 별도 리뷰 → 테스트 → 결과 정리·커밋**

독립 리뷰에서는 구현 담당의 대화와 오류의 정답을 리뷰 담당에게 전달하지 않습니다.
리뷰 담당에게 지침·명세·코드·테스트를 제공하고, 파일 위치·발생 조건·영향을 요청합니다.
그 결과를 재현 테스트와 대조합니다. 단계별 상세 절차는 [작업 절차](docs/development-workflow.md)에 있습니다.

완료한 실습은 서비스에 `trim()`을 넣고 독립 리뷰와 기존 테스트로 확인한 사례입니다.
공백 보존과 직접 유스케이스 호출의 길이 검증 우회가 지적됐고,
서비스 테스트 2개가 실패하는 동안 ArchUnit 5개는 통과했습니다.
수정 후 전체 테스트 83개가 통과했습니다. 이는 당시 실행 기록이며 README 변경 시 재실행한 결과가 아닙니다.

| 순서 | 커밋 | 내용 |
| --- | --- | --- |
| 1 | `76576d1` | 실습용 공백 제거 오류 삽입 |
| 2 | `cdfe959` | 기존 독립 리뷰와 재실행한 실패 결과 기록 |
| 3 | `c7d3084` | 오류 수정과 전체 테스트 83개 통과 기록 |
| 4 | `9052680` | 반복할 작업 절차 문서화 |

오류 삽입·리뷰 기록 커밋인 `76576d1`, `cdfe959`에는 의도적 결함이 있습니다. 상세 재현 조건과 최초 실험을 커밋으로
재구성한 이력은 [실습 기록](docs/study/ai-independent-review.md)에 있습니다.

## Codex Stop Hook 설정과 승인

현재 `.codex/hooks.json`에는 작성자의 절대 경로가 들어 있습니다.
다른 PC나 경로에서 사용하려면 command의 스크립트 경로를 자신의 저장소 경로로 바꿉니다.
공백이 있는 경로는 인용부호로 감싸고 JSON의 인용부호를 이스케이프해야 합니다.

프로젝트를 Codex에서 열고 Settings > Hooks 또는 Review hooks에서 프로젝트의 Stop
Hook을 검토·신뢰 승인합니다. CLI에서는 `/hooks`를 사용합니다. 목록이 갱신되지 않으면
새 채팅이나 앱 재시작 후 확인합니다. Hook 정의가 바뀌면 재승인이 필요할 수 있습니다.
사용자 전역에 같은 Hook이 있으면 중복 실행 여부도 확인합니다.
공식 설정·승인 안내는 [Codex Hooks 문서](https://learn.chatgpt.com/docs/hooks)에 있습니다.

Hook은 동기식으로 ArchitectureRulesTest만 실행합니다. 전체 테스트를 자동 실행하지 않습니다.

| 결과 | 처리 |
| --- | --- |
| 통과 | stdout에 `{}` 출력, 완료 허용 |
| 최초 검사 실패 | `decision: block`과 실패 원인·로그 경로 전달 |
| `stop_hook_active: true`에서 재실패 | `continue: false`, `VERIFICATION INCOMPLETE`로 자동 재시도 중단 |
| 입력·실행·기록 오류 | 검증 미완료 경고와 중단 |

Gradle stdout/stderr는 `build/codex-hooks/*.gradle.log`에 저장하고, Hook stdout에는
JSON만 출력합니다. 같은 이름의 `*.result.json`에 이벤트·세션·턴 ID, 검사 상태,
Gradle 종료 코드와 로그 경로가 남습니다. 스크립트 실행 제한은 240초, Hook 제한은
300초입니다. Windows PowerShell 실행 정책 옵션은 해당 자식 프로세스에 적용합니다.
로그와 실행 기록은 기존 `.gitignore`의 `build/` 규칙으로 제외되며 `clean` 실행 시 삭제됩니다.

### 실행 기록 확인

```powershell
$latest = Get-ChildItem build/codex-hooks/*.result.json |
    Sort-Object LastWriteTimeUtc -Descending | Select-Object -First 1
$result = Get-Content -LiteralPath $latest.FullName -Raw | ConvertFrom-Json
$result
if (Test-Path -LiteralPath $result.log_path) {
    Get-Content -LiteralPath $result.log_path -Tail 40
}
```

직접 실행용 `session_id: manual-direct-check`와 실제 채팅 ID를 구분합니다.
실제 요청 시각·세션·턴 ID, Stop 실행 표시, 연결된 Gradle 로그를 함께 확인합니다.
Hook 프로세스의 종료 코드 0만으로 검사 성공을 판단하지 않고 result.json의
`status`, `gradle_exit_code`, `hook_response`를 확인합니다.

### 확인된 범위

- 직접 실행에서 정상 통과, 의도적 위반, 재실패 중단과 오류 제거 후 통과를 확인했습니다.
- 2026-11-26 15:32:34 KST의 실제 채팅 세션 Stop 기록에서 `status: passed`,
  `gradle_exit_code: 0`과 연결 로그의 `BUILD SUCCESSFUL`을 확인했습니다.
  기록 파일명은 `20261126T063228449Z-c09eb244f90340a28aa58f82f5fc98fc.result.json`입니다.
  이전에 자동 호출을 미확인으로 남겼던 상태를 이 실행 기록으로 갱신합니다.
- 실제 Stop 이벤트에서 실패 후 수정 요청과 재실패 중단까지 이어지는 경로는 미검증입니다.
- Gradle 캐시 권한·JDK·네트워크 오류가 발생하면 로그에서 원인을 확인합니다.
  직접 실행에 허용한 권한이 실제 Hook 실행에도 적용되는지는 해당 환경에서 확인해야 합니다.


## Discord 봇 스펙이

여러 팀 서버에서 슬래시 명령을 사용하려면 [Cloudflare Workers 버전 설치 안내](workflows/worker/README.md)를 참고하세요. 서버와 채널별로 D1에 결정을 저장합니다.

스펙이는 Discord 포럼에서 프로젝트 명세를 바탕으로 질문에 답하고, 신규 기능 요청의 확인 사항과 초안을 정리합니다. 답변에 근거 파일과 기준 커밋을 표시하며, 명세 질의와 PR 변경분 리뷰에는 Gemini API를 사용합니다.

| 기능 | 사용 예시 |
| --- | --- |
| 명세 질의 | `게시글 제목의 앞뒤 공백은 유지하나요?` |
| 팀 결정 기록·조회 | `!결정 수정 권한 \| 작성자만 수정할 수 있다.`, `!결정조회 수정 권한` |
| 스레드별 미결 확인 | `!미결등록 수정 권한 \| 작성자만 수정할 수 있나요?`, `!미결` |
| GitHub 체크 조회 | `!PR검증 1` |
| PR 변경분 AI 리뷰 | `!PR리뷰 1` |
| API 요청·응답 예시 | `!API예시 게시글 생성` |

실제 Discord에서 명세 질의, 결정 저장·조회, 미결 항목 확정, API 예시 표시와 PR 체크 조회를 확인했습니다. PR 리뷰는 실제 공개 PR과 Gemini를 연결해 응답 생성을 확인했습니다. 기능 요청 초안의 승인과 GitHub 이슈 생성 연동은 후속 범위입니다.

설치·실행 방법과 전체 명령어는 [스펙이 사용 안내](workflows/discord/README.md), 변경 제안 절차는 [OpenSpec 사용법](docs/openspec.md)을 참고합니다.
