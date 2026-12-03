# OpenSpec 사용법

Discord에서 받은 기능 요청을 명세·설계·작업 목록으로 정리하는 도구로 OpenSpec을 사용한다.
Discord 대화는 Gemini API를 사용하고, 승인된 요청은 개발자가 Codex와 OpenSpec으로 개발한다.

## 설치와 실행

현재 프로젝트는 Windows x64용 OpenSpec 2.3.0 standalone CLI를 사용한다.
다운로드한 공식 ZIP의 SHA-256을 공식 SHA256SUMS와 비교한 뒤 프로젝트의
`.tools/openspec/2.3.0/`에 압축을 푼다. 사용자 PATH나 전역 OpenSpec 설정을 바꾸지 않는다.
별도 Node.js 의존성은 추가하지 않는다.

```powershell
.\scripts\setup-openspec.ps1
.\scripts\openspec.ps1 --version
.\scripts\openspec.ps1 list
```

PowerShell 실행 정책에 의해 스크립트 실행이 차단된 환경에서는 해당 프로세스에만
옵션을 적용한다.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/setup-openspec.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/openspec.ps1 --version
```

공식 배포 파일 다운로드에는 네트워크 접근과 `.tools/` 쓰기 권한이 필요하다.
실행 래퍼는 해당 프로세스에서만 OpenSpec 텔레메트리를 끄고 종료 후 기존 환경값을 복구한다.
다른 플랫폼의 설치는 [공식 설치 안내](https://openspec.dev/docs/installation)를 따른다.

## 파일과 역할

| 위치 | 역할 |
| --- | --- |
| `openspec/config.yaml` | 프로젝트 맥락과 한국어 산출물 규칙 |
| `openspec/changes/<변경명>/proposal.md` | 변경 이유와 범위 |
| `openspec/changes/<변경명>/specs/` | 추가·변경 요구사항과 시나리오 |
| `openspec/changes/<변경명>/design.md` | 구성 요소와 기술 결정 |
| `openspec/changes/<변경명>/tasks.md` | 구현·테스트 작업 목록 |
| `.agents/skills/openspec-*`, `.agents/skills/openspec/` | CLI에서 생성한 프로젝트용 Skill |

초기화는 `init --tools codex --scope project --language Korean --profile core`로 수행했다.
기존 `architecture-review` Skill을 유지하면서 OpenSpec Skill 7개를 추가했다.
기존 게시글 동작의 기준은 [게시글 생성 명세](features/create-post.md)다.
이번 단계에서는 이를 OpenSpec으로 중복 작성하지 않는다.

## Codex에서 사용하는 순서

1. `$openspec-propose`로 요구사항·설계·작업 목록을 작성한다.
2. 제안 내용을 확인한 뒤 `$openspec-apply-change`로 구현을 진행한다.
3. 프로젝트의 리뷰 Skill과 실제 테스트로 결과를 확인한다.
4. 완료 후 `$openspec-archive-change`로 현재 명세 반영과 변경 보관을 진행한다.

새 Skill이 현재 채팅에서 선택되지 않으면 프로젝트의 새 채팅에서 Skills 목록을 확인한다.
작업 계획 작성은 Discord 연결 성공을 뜻하지 않는다. 미완료 tasks는 체크하지 않는다.

```powershell
.\scripts\openspec.ps1 status --change add-discord-feature-intake
.\scripts\openspec.ps1 validate add-discord-feature-intake --strict --no-interactive
```

현재 제안은 [Discord 기능 요청 연동](../openspec/changes/add-discord-feature-intake/proposal.md)이다.
[기능 명세](../openspec/changes/add-discord-feature-intake/specs/discord-request-intake/spec.md),
[승인·인계 명세](../openspec/changes/add-discord-feature-intake/specs/approved-issue-handoff/spec.md),
[설계](../openspec/changes/add-discord-feature-intake/design.md),
[구현 작업 목록](../openspec/changes/add-discord-feature-intake/tasks.md)을 함께 확인한다.
계획 산출물은 모두 작성했고 엄격 검증을 통과했다. 구현 체크리스트는 미완료 상태다.

## Gemini 및 Discord 준비

Gemini API 키와 Discord 봇 토큰은 채팅이나 Git에 붙여넣지 않는다.
봇 구현 단계에서 `.env.example`과 로컬 입력 절차를 제공한다.
`.env`, `.env.*`, `.tools/`는 Git에서 제외하고 `.env.example`만 공유한다.
현재 단계는 도구 설치와 변경 제안이다. 봇 로그인·Gemini 호출·GitHub 이슈 생성은 후속 작업이다.
