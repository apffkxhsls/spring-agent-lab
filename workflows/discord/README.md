# Discord에서 게시글 명세 질문하기

현재 구현은 지정 포럼의 질문에 Gemini가 명세·코드 근거와 함께 답하는 첫 단계다.
추가 질문과 초안 형태도 표시할 수 있지만 초안 저장·승인·GitHub 이슈 연결은 후속 구현이다.

## 1. 프로젝트 내부에 설치

프로젝트 루트의 PowerShell에서 실행한다. Python 3.11 이상과 Git을 사용한다.

```powershell
.\scripts\setup-discord.ps1
```

가상환경은 프로젝트의 `.tools/discord-venv`에 생성한다.
고정한 의존성은 `requirements.lock.txt`에 있고, 주요 라이브러리는 다음 역할을 맡는다.

- `discord.py`는 Discord 포럼 메시지를 수신·전송한다.
- `google-genai`는 Gemini 비동기 호출과 모델 목록 조회를 수행한다.
- `python-dotenv`는 로컬 `.env`를 읽는다.

기존 `.env`가 있으면 덮어쓰지 않는다. 이 저장소의 현재 설치 위치는
`C:\Users\LG\IdeaProjects\spring-agent-lab`이며 OneDrive를 설치 경로로 사용하지 않는다.

## 2. 로컬 키 입력

`workflows/discord/.env`를 편집기로 열어 값을 넣는다. 채팅·Git에 실제 키를 붙이지 않는다.

```dotenv
DISCORD_BOT_TOKEN=봇에서 발급한 토큰
DISCORD_FORUM_ID=요청을받을포럼채널ID
GEMINI_API_KEY=GoogleAIStudio에서발급한키
GEMINI_MODEL=계정에서사용가능한텍스트모델이름
```

이 예시 값은 설명용이다. 실제 값으로 교체한다. 프로세스 환경변수가 있으면 `.env`보다 우선한다.
`.env`는 Git에서 제외되며 `.env.example`에는 빈 항목만 공유한다.
지금은 로컬 프로세스에서 실행하므로 GitHub 환경변수를 설정할 필요가 없다.
향후 GitHub Actions에서 API를 호출할 때는 일반 Variables 대신 Actions Secrets를 사용한다.

### Discord 봇 토큰과 초대

1. [Developer Portal](https://discord.com/developers/applications)에서 New Application으로 앱을 만든다.
2. Bot 메뉴에서 Reset Token으로 토큰을 발급해 `DISCORD_BOT_TOKEN`에 입력한다.
3. Bot 메뉴의 Message Content Intent를 켠다. 메시지 본문을 읽는 데 필요하다.
4. Installation의 Guild Install 또는 OAuth2 URL Generator에서 bot scope로 서버 초대 링크를 만든다.
5. View Channels, Read Message History, Send Messages in Threads 권한을 부여해 스터디 서버에 초대한다.
6. 포럼 채널에서 별도 권한 덮어쓰기로 위 권한이 차단되지 않았는지 확인한다.

사용자 서버와 Discord 애플리케이션·봇은 따로 생성하는 항목이다.
[Discord 공식 시작 안내](https://docs.discord.com/developers/quick-start/getting-started)를 참고한다.

### 포럼 ID

1. 서버 설정에서 커뮤니티를 활성화하고 포럼 채널을 만든다. 예를 들어 `기능-요청`으로 정한다.
2. Discord 사용자 설정 → 고급 → 개발자 모드를 켠다.
3. 포럼 채널을 우클릭해 채널 ID 복사를 선택하고 `DISCORD_FORUM_ID`에 넣는다.

서버 ID나 포럼 안의 개별 글 ID 대신 포럼 채널 ID를 입력한다.
[포럼 공식 안내](https://support.discord.com/hc/en-us/articles/6208479917079-Forum-Channels-FAQ)

### Gemini 모델 이름

Gemini 키만 입력한 상태에서도 다음 명령으로 모델 이름을 조회할 수 있다.

```powershell
.\.tools\discord-venv\Scripts\python.exe workflows/discord/models.py
```

이 명령은 Gemini의 모델 목록 API를 호출한다. 텍스트·JSON 응답을 지원하는 모델을 골라
출력된 이름을 `GEMINI_MODEL`에 넣는다. 목록에 있어도 계정 한도·선택 모델의 기능에 따라
실제 요청은 실패할 수 있으므로 실제 질문으로 확인한다.

## 3. 설정 확인과 실행

```powershell
# 형식과 로컬 근거만 확인. Discord/Gemini 원격 호출 없음.
.\.tools\discord-venv\Scripts\python.exe workflows/discord/bot.py --check

# 실제 연결. 이 창을 유지해야 봇이 응답한다.
.\.tools\discord-venv\Scripts\python.exe workflows/discord/bot.py
```

접속 완료 후 지정 포럼에 새 글을 만들거나 답글로 `제목 앞뒤 공백은 유지하나요?`를 보낸다.
한국어 답변과 근거가 섹션으로 구분되는지 확인한다. GitHub `origin`이 있으면 기준 커밋의
짧은 해시를 클릭해 해당 커밋을 열 수 있다. GitHub에서 열려면 그 커밋이 원격에 올라가 있어야 한다.
GitHub `origin`이 없으면 짧은 해시를 텍스트로 표시한다. `게시글 수정 기능이 필요해요`로
추가 질문도 확인한다. 종료는 Ctrl+C다. 첫 글을 읽지 못했다는 안내가 나오면 같은 글에 답글을 남긴다.

봇은 시작할 때 HEAD 커밋의 허용된 문서·코드·테스트만 읽는다. 새 커밋을 기준으로
답하려면 재시작한다. 로컬 미커밋 코드는 근거에 포함하지 않는다.
최근 대화는 Discord 글에서 읽으며, 현재 중복 이벤트 제거는 프로세스 메모리 기준이다.
DB 대화 복원·승인·중복 이슈 방지는 다음 구현 단계에 해당한다.

## 팀 결정 저장과 조회

설정한 포럼의 스레드에서 아래 메시지를 입력한다.

- 스레드 관리 권한이 있는 팀원은 `!결정 수정 API | 수정 대상이 없으면 404로 응답한다.`로 저장한다. 같은 주제로 다시 저장하면 최신 내용과 출처로 갱신한다.
- 포럼 팀원은 어느 스레드에서든 `!결정조회 수정 API`로 내용과 원본 메시지 링크를 확인한다. 저장할 때 쓴 주제 이름을 입력한다.

두 명령은 Gemini를 호출하지 않는다. 결정은 로컬 `discord-decisions.sqlite3`에 저장되어 봇을 재시작해도 유지된다. 이 파일은 Git에서 제외된다.

## 기능 요청에 남은 질문 확인

1. 스레드 관리 권한이 있는 팀원이 `!미결등록 수정 권한 | 작성자만 수정할 수 있나요?`로 질문을 등록한다.
2. 팀원이 같은 스레드에서 `!미결`을 입력하면 미결과 확정 항목을 볼 수 있다.
3. 논의가 끝나면 같은 스레드에서 `!결정 수정 권한 | 작성자만 수정할 수 있다.`로 확정한다.
   같은 주제가 확정으로 표시되고 결정 메시지 링크가 붙는다.

미결 기록은 스레드별로 유지된다. 같은 주제를 다시 등록해도 기존 항목은 유지된다.
요약 본문은 항목별로 160자까지 표시하며, 전체 확정 내용은 `!결정조회 주제`로 확인할 수 있다.

## 개발 명령

`!PR검증 42`는 공개 GitHub origin의 PR #42 최신 커밋 체크를 조회한다. 체크가 없거나 실행 중인 상태도 표시하며, GitHub PR의 검사 페이지로 연결한다. PR 워크플로는 ArchUnit과 Spring 전체 테스트를 각각 실행한다.

`!PR리뷰 42`는 같은 PR에서 Java 소스·테스트 및 기능 명세 변경분을 읽어 Gemini로 검토한다. 첫 100개 파일에서 최대 12,000자의 변경분을 읽는다. 범위가 제한되면 일부 변경만 검토했다고 표시하며, 검토 중 PR 커밋이 바뀌면 다시 요청하도록 안내한다.

`!API예시 게시글 생성`은 봇 시작 시 읽은 기준 커밋의 게시글 생성 명세에서 요청, HTTP 201 응답, HTTP 400 응답 예시를 보여준다. Gemini 호출 없이 같은 커밋의 명세 링크를 제공한다.

## 검증

```powershell
.\.tools\discord-venv\Scripts\python.exe -m unittest discover -s workflows/discord -v
.\.tools\discord-venv\Scripts\python.exe -m pip check
```

테스트는 실제 API 대신 대역을 사용한다. 채널·봇 필터, 중복 이벤트, 설정 누락,
명세 스냅샷과 인용 검증, 잘못된 JSON·시간 초과·API 실패, 비밀값 숨김 등을 검사한다.
인용 일치 검사는 모델의 의미 해석까지 보장하지 않으므로 실제 답변도 명세와 대조한다.
첫 질문까지 성공해야 실제 Discord·Gemini 연동 성공으로 기록한다.

## 실습 후 정리

Ctrl+C로 봇을 종료한다. 설치 ZIP과 일회성 진단 파일은 설치 확인 후 지운다.
가상환경은 봇을 다시 실행할 때 필요하다. 더 사용하지 않으면 아래 정확한 프로젝트 경로를
확인한 뒤 `.tools/discord-venv`만 삭제하면 다음 setup 명령으로 재생성할 수 있다.
`.env`와 원본 코드·OpenSpec·실습 기록은 자동 삭제하지 않는다.

```powershell
Resolve-Path .tools/discord-venv
# 출력이 현재 프로젝트 안인지 확인한 후 실행
Remove-Item -LiteralPath .tools/discord-venv -Recurse -Force
```
