import argparse
import asyncio
import sqlite3
import sys
from collections import OrderedDict
from contextlib import asynccontextmanager

import discord

from assistant import AssistantError, Evidence, GeminiAssistant, render_reply
from decisions import DecisionStore
from developer import GitHubProject, api_example
from settings import PROJECT_ROOT, Settings


class ForumConfigurationError(Exception):
    pass


DECISION_COMMANDS = ('!결정', '!결정조회', '!미결등록', '!미결')
DECISION_HEADING = '### 팀 결정\n'
QUESTION_HEADING = '### 스레드 결정 현황'
DEVELOPER_COMMANDS = ('!PR검증', '!PR리뷰', '!API예시')


def is_workflow_command(content):
    words = content.split(maxsplit=1)
    return bool(words and words[0] in DECISION_COMMANDS + DEVELOPER_COMMANDS)


def render_question_summary(rows):
    if not rows:
        yield f'{QUESTION_HEADING}\n등록된 질문이 없어요.'
        return
    page = QUESTION_HEADING
    for label, question, decision, message_url in sorted(rows, key=lambda row: row[2] is not None):
        status = '미결' if decision is None else '확정'
        body = ' '.join((question if decision is None else decision).split())
        preview = body[:160] + ('…' if len(body) > 160 else '')
        entry = f'\n\n**{status} · {label}**\n{preview}'
        if message_url:
            entry += f' · [원본 결정](<{message_url}>)'
        if len((page + entry).encode('utf-16-le')) // 2 > 1800:
            yield page
            page = QUESTION_HEADING
        page += entry
    yield page


def accepts_message(message, forum_id):
    return (
        not message.author.bot
        and isinstance(message.channel, discord.Thread)
        and message.channel.parent_id == forum_id
    )


class ForumBot(discord.Client):
    def __init__(self, settings, assistant, decisions=None, github=None):
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(intents=intents, allowed_mentions=discord.AllowedMentions.none())
        self.settings = settings
        self.assistant = assistant
        self.decisions = decisions
        self.github = github
        self.processed = OrderedDict()
        self.thread_locks = {}

    async def setup_hook(self):
        forum = await self.fetch_channel(self.settings.forum_id)
        if not isinstance(forum, discord.ForumChannel):
            raise ForumConfigurationError('DISCORD_FORUM_ID는 포럼 채널이어야 합니다. 채널 ID를 다시 확인해주세요.')

    async def on_ready(self):
        print('Discord 봇 접속 완료. 지정한 포럼에서 질문해주세요.', flush=True)

    @asynccontextmanager
    async def thread_lock(self, thread_id):
        lock, users = self.thread_locks.get(thread_id, (asyncio.Lock(), 0))
        self.thread_locks[thread_id] = (lock, users + 1)
        try:
            async with lock:
                yield
        finally:
            lock, users = self.thread_locks[thread_id]
            if users == 1:
                del self.thread_locks[thread_id]
            else:
                self.thread_locks[thread_id] = (lock, users - 1)

    async def on_thread_create(self, thread):
        if thread.parent_id == self.settings.forum_id:
            # Handle a forum starter even when its message event precedes caching.
            try:
                await self.on_message(await thread.fetch_message(thread.id))
            except discord.HTTPException:
                print('포럼 첫 메시지를 읽지 못했습니다. 같은 글에 답글을 남겨주세요.', flush=True)

    async def on_message(self, message):
        if not accepts_message(message, self.settings.forum_id):
            return
        async with self.thread_lock(message.channel.id):
            if message.id in self.processed:
                return
            if not message.content.strip() or len(message.content) > 4000:
                await message.channel.send('질문은 1~4,000자로 입력해주세요.')
                self.remember(message.id)
                return
            try:
                if await self.handle_developer(message):
                    self.remember(message.id)
                    return
                if await self.handle_decision(message):
                    self.remember(message.id)
                    return
                async with message.channel.typing():
                    history = []
                    async for previous in message.channel.history(limit=8, before=message):
                        if is_workflow_command(previous.content) or previous.content.startswith(
                            (DECISION_HEADING, QUESTION_HEADING, '## PR #', '## API 예시')
                        ):
                            continue
                        if not previous.author.bot or previous.author.id == self.user.id:
                            history.append({
                                'role': 'assistant' if previous.author.bot else 'user',
                                'content': previous.content[:2000],
                            })
                    reply = await self.assistant.ask(message.content, reversed(history))
                chunks = render_reply(reply, self.assistant.evidence,
                                      (self.settings.bot_token, self.settings.api_key))
                for chunk in chunks:
                    await message.channel.send(chunk, allowed_mentions=discord.AllowedMentions.none())
                self.remember(message.id)
            except AssistantError as error:
                await message.channel.send(str(error), allowed_mentions=discord.AllowedMentions.none())
                self.remember(message.id)
            except discord.HTTPException:
                print('Discord 메시지 읽기·전송 실패. 채널 권한과 연결 상태를 확인해주세요.', flush=True)

    async def handle_developer(self, message):
        command, *arguments = message.content.split(maxsplit=1)
        if command not in DEVELOPER_COMMANDS:
            return False
        argument = arguments[0].strip() if arguments else ''
        if command == '!API예시':
            chunks = api_example(argument, self.assistant.evidence)
        elif (not argument.isascii() or not argument.isdecimal()
              or not 1 <= len(argument) <= 10 or int(argument) < 1):
            chunks = [f'사용법 · `{command} 42`']
        else:
            async with message.channel.typing():
                if command == '!PR검증':
                    chunks = await self.github.checks(int(argument))
                else:
                    chunks = await self.github.review(int(argument), self.assistant,
                                                      (self.settings.bot_token, self.settings.api_key))
        for chunk in chunks:
            await message.channel.send(chunk, allowed_mentions=discord.AllowedMentions.none())
        return True

    async def handle_decision(self, message):
        command, *arguments = message.content.split(maxsplit=1)
        if command not in DECISION_COMMANDS:
            return False
        argument = arguments[0].strip() if arguments else ''
        try:
            if command in ('!결정', '!미결등록'):
                topic, separator, body = argument.partition('|')
                topic, body = topic.strip(), body.strip()
                if not message.channel.permissions_for(message.author).manage_threads:
                    response = '기록을 저장하려면 이 스레드의 관리 권한이 필요해요.'
                elif not separator or not 1 <= len(topic) <= 80 or not 1 <= len(body) <= 800:
                    response = f'사용법 · `{command} 주제 | 내용` (주제 1~80자, 내용 1~800자)'
                elif any(secret and secret in argument for secret in (self.settings.bot_token, self.settings.api_key)):
                    response = '비밀값을 포함한 기록은 저장할 수 없어요.'
                elif command == '!미결등록':
                    added = await asyncio.to_thread(self.decisions.add_question, self.settings.forum_id,
                                                    message.channel.id, topic, body)
                    response = ('미결 질문을 저장했어요. `!미결`로 확인할 수 있어요.'
                                if added else '이 스레드에 같은 주제가 이미 기록되어 있어요.')
                else:
                    await asyncio.to_thread(self.decisions.save, self.settings.forum_id, topic,
                                            body, message.jump_url, message.channel.id)
                    response = '팀 결정을 저장했어요. `!결정조회 주제`로 확인할 수 있어요.'
            elif command == '!미결':
                if argument:
                    response = '사용법 · `!미결`'
                else:
                    rows = await asyncio.to_thread(self.decisions.questions, self.settings.forum_id,
                                                   message.channel.id)
                    for page in render_question_summary(rows):
                        await message.channel.send(page, allowed_mentions=discord.AllowedMentions.none())
                    return True
            elif not 1 <= len(argument) <= 80:
                response = '사용법 · `!결정조회 주제` (1~80자)'
            else:
                decision = await asyncio.to_thread(self.decisions.find, self.settings.forum_id, argument)
                response = (f'{DECISION_HEADING}{decision[0]}\n\n[원본 메시지](<{decision[1]}>)'
                            if decision else '이 주제로 저장된 팀 결정이 없어요.')
        except sqlite3.Error:
            response = '팀 결정 기록을 읽거나 저장하지 못했어요. 잠시 후 다시 시도해주세요.'
        await message.channel.send(response, allowed_mentions=discord.AllowedMentions.none())
        return True


    def remember(self, message_id):
        self.processed[message_id] = None
        if len(self.processed) > 1024:
            self.processed.popitem(last=False)

    async def on_error(self, event, *args, **kwargs):
        print('Discord 이벤트 처리 오류. 설정과 채널 권한을 확인해주세요.', flush=True)

    async def close(self):
        try:
            await super().close()
        finally:
            await self.assistant.close()


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description='Gemini 기반 게시글 명세 질의 봇')
    parser.add_argument('--check', action='store_true', help='설정과 로컬 근거만 확인 (원격 호출 없음)')
    args = parser.parse_args()
    try:
        settings = Settings.load()
        evidence = Evidence.load(PROJECT_ROOT)
    except ValueError as error:
        print(str(error))
        return 2
    except Exception:
        print('Git 기준 커밋과 명세를 읽지 못했습니다. 저장소 상태를 확인해주세요.')
        return 2
    if args.check:
        print(f'설정 형식 확인 완료. 근거 파일 {len(evidence.sources)}개, 기준 커밋 {evidence.commit[:12]}')
        print('실제 Discord 인증과 Gemini 호출은 아직 확인하지 않았습니다.')
        return 0
    try:
        assistant = GeminiAssistant(settings, evidence)
        decisions = DecisionStore(PROJECT_ROOT / 'workflows/discord/discord-decisions.sqlite3')
        client = ForumBot(settings, assistant, decisions, GitHubProject(evidence.repository_url))
        client.run(settings.bot_token, log_handler=None)
    except KeyboardInterrupt:
        return 0
    except ForumConfigurationError as error:
        print(str(error))
        return 1
    except discord.LoginFailure:
        print('Discord 봇 토큰 인증 실패. Developer Portal의 Bot 토큰을 확인해주세요.')
        return 1
    except discord.PrivilegedIntentsRequired:
        print('Discord Message Content Intent가 꺼져 있습니다. Developer Portal의 Bot 메뉴에서 켜주세요.')
        return 1
    except discord.Forbidden:
        print('Discord 채널 접근 권한이 없습니다. 봇 초대와 포럼 권한을 확인해주세요.')
        return 1
    except discord.NotFound:
        print('Discord 채널을 찾을 수 없습니다. 서버 ID 대신 포럼 채널 ID를 입력해주세요.')
        return 1
    except Exception as error:
        print(f'봇 시작 실패 ({type(error).__name__}). 연결 상태와 설정을 확인해주세요.')
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
