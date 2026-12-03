import argparse
import asyncio
import sys
from collections import OrderedDict
from contextlib import asynccontextmanager

import discord

from assistant import AssistantError, Evidence, GeminiAssistant, render_reply
from settings import PROJECT_ROOT, Settings


class ForumConfigurationError(Exception):
    pass


def accepts_message(message, forum_id):
    return (
        not message.author.bot
        and isinstance(message.channel, discord.Thread)
        and message.channel.parent_id == forum_id
    )


class ForumBot(discord.Client):
    def __init__(self, settings, assistant):
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(intents=intents, allowed_mentions=discord.AllowedMentions.none())
        self.settings = settings
        self.assistant = assistant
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
                async with message.channel.typing():
                    history = []
                    async for previous in message.channel.history(limit=8, before=message):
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
        client = ForumBot(settings, assistant)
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
