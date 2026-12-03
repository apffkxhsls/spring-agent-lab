import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, Mock

import discord

from assistant import AssistantError, Evidence, GeminiAssistant, render_reply, validate_reply
from bot import ForumBot, accepts_message
from decisions import DecisionStore
from settings import PROJECT_ROOT, Settings
from models import list_models


def valid_reply(kind='supported'):
    return dict(kind=kind, answer='입력 공백을 보존합니다.', question='', title='', body='',
                citations=[dict(path='spec.md', quote='공백을 보존한다.')])


SETTINGS = Settings('discord-secret', 'gemini-secret', 123, 'test-model')
EVIDENCE = Evidence('a' * 40, {'spec.md': '입력의 공백을 보존한다.'})


class SettingsTests(unittest.TestCase):
    def test_model_list_uses_only_key_and_filters_supported_actions(self):
        provider = MagicMock()
        provider.models.list.return_value = [
            SimpleNamespace(name='models/text-model', supported_actions=['generateContent']),
            SimpleNamespace(name='models/embedding-model', supported_actions=['embedContent']),
        ]
        factory = MagicMock()
        factory.return_value.__enter__.return_value = provider
        self.assertEqual(['text-model'], list_models('key', factory))
        self.assertEqual('key', factory.call_args.kwargs['api_key'])

    def test_missing_settings_do_not_expose_values(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, 'DISCORD_FORUM_ID') as error:
                Settings.load(Path(directory) / '.env', {'GEMINI_API_KEY': 'private-key'})
            self.assertNotIn('private-key', str(error.exception))

    def test_loads_local_file_and_environment_override(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / '.env'
            path.write_text('DISCORD_BOT_TOKEN=token\nGEMINI_API_KEY=key\n'
                            'DISCORD_FORUM_ID=123\nGEMINI_MODEL=local-model\n')
            result = Settings.load(path, {'GEMINI_MODEL': 'override-model'})
            self.assertEqual(123, result.forum_id)
            self.assertEqual('override-model', result.model)
            self.assertNotIn('token', repr(result))
            self.assertNotIn("'key'", repr(result))

    def test_forum_id_must_be_positive_integer(self):
        for forum_id in ('bad-secret', '-1', '0'):
            with self.subTest(forum_id=forum_id), tempfile.TemporaryDirectory() as directory:
                values = dict(DISCORD_BOT_TOKEN='token', GEMINI_API_KEY='key',
                              DISCORD_FORUM_ID=forum_id, GEMINI_MODEL='model')
                with self.assertRaises(ValueError):
                    Settings.load(Path(directory) / '.env', values)


class EvidenceTests(unittest.TestCase):
    def test_reads_allowlisted_sources_at_one_commit(self):
        evidence = Evidence.load(PROJECT_ROOT)
        self.assertEqual(40, len(evidence.commit))
        self.assertEqual(6, len(evidence.sources))
        self.assertIn('앞뒤 공백', evidence.sources['docs/features/create-post.md'])

    def test_accepts_exact_citation(self):
        self.assertEqual('supported', validate_reply(json.dumps(valid_reply()), EVIDENCE)['kind'])

    def test_rejects_missing_fabricated_or_unprovided_citations(self):
        for citations in ([], [{'path': 'spec.md', 'quote': '제목은 항상 제거한다.'}],
                          [{'path': '../../.env', 'quote': 'secret'}]):
            with self.subTest(citations=citations):
                reply = valid_reply()
                reply['citations'] = citations
                with self.assertRaises(AssistantError):
                    validate_reply(json.dumps(reply), EVIDENCE)

    def test_rejects_invalid_shape_and_missing_followup(self):
        for text in ('not-json', '{}', 'null', json.dumps(valid_reply('clarification')),
                     json.dumps(valid_reply('new_request'))):
            with self.subTest(text=text), self.assertRaises(AssistantError):
                validate_reply(text, EVIDENCE)

    def test_accepts_question_and_complete_draft(self):
        for kind in ('clarification', 'new_request'):
            reply = valid_reply(kind)
            reply.update(question='어떤 필드를 수정할까요?', title='게시글 수정', body='제목을 수정한다.')
            self.assertEqual(kind, validate_reply(json.dumps(reply), EVIDENCE)['kind'])

    def test_renderer_redacts_secrets_and_bounds_unicode_messages(self):
        reply = valid_reply()
        reply['answer'] = 'private-key' + '😀' * 3000
        chunks = render_reply(reply, EVIDENCE, ('private-key',))
        self.assertNotIn('private-key', ''.join(chunks))
        self.assertTrue(all(len(chunk.encode('utf-16-le')) // 2 <= 1800 for chunk in chunks))
        self.assertIn(EVIDENCE.commit[:12], ''.join(chunks))

    def test_renderer_formats_reply_and_links_full_commit(self):
        repository = 'https://github.com/example/project'
        evidence = Evidence(EVIDENCE.commit, EVIDENCE.sources, repository)
        reply = valid_reply('new_request')
        reply.update(question='어떤 필드를 수정할까요?', title='게시글 수정', body='제목을 수정한다.')
        chunk, = render_reply(reply, evidence)
        self.assertIn('## 답변\n', chunk)
        self.assertIn('### 확인할 내용\n', chunk)
        self.assertIn('### 기능 요청 초안\n', chunk)
        self.assertIn('**게시글 수정**', chunk)
        self.assertIn('### 근거\n`spec.md`\n> 공백을 보존한다.', chunk)
        self.assertTrue(chunk.endswith(f'[{evidence.commit[:12]}](<{repository}/commit/{evidence.commit}>)'))
        self.assertIn(f'-# 기준 커밋 · `{evidence.commit[:12]}`', render_reply(reply, EVIDENCE)[0])


class GeminiTests(unittest.IsolatedAsyncioTestCase):
    async def test_review_response_does_not_require_model_generated_diff_quotes(self):
        client = SimpleNamespace(models=SimpleNamespace(generate_content=AsyncMock(
            return_value=SimpleNamespace(text=json.dumps({
                'answer': '경계값 테스트가 추가됐습니다.', 'question': '본문의 경계도 확인하세요.',
            })))))
        result = await GeminiAssistant(SETTINGS, EVIDENCE, client).ask('리뷰', review=True)
        self.assertEqual('clarification', result['kind'])
        self.assertEqual([], result['citations'])
        config = client.models.generate_content.call_args.kwargs['config']
        self.assertEqual(['answer', 'question'], config.response_json_schema['required'])

    async def test_uses_selected_model_schema_and_bounded_retry(self):
        client = SimpleNamespace(models=SimpleNamespace(generate_content=AsyncMock(
            return_value=SimpleNamespace(text=json.dumps(valid_reply())))))
        assistant = GeminiAssistant(SETTINGS, EVIDENCE, client)
        result = await assistant.ask('공백은 보존하나요?', [{'role': 'user', 'content': '이전 질문'}])
        call = client.models.generate_content.call_args.kwargs
        self.assertEqual('supported', result['kind'])
        self.assertEqual('test-model', call['model'])
        self.assertEqual(1, call['config'].http_options.retry_options.attempts)
        payload = json.loads(call['contents'])
        self.assertEqual(EVIDENCE.commit, payload['commit'])
        self.assertEqual('이전 질문', payload['history'][0]['content'])
        self.assertNotIn(SETTINGS.api_key, call['contents'])

    async def test_api_error_does_not_echo_provider_details(self):
        client = SimpleNamespace(models=SimpleNamespace(generate_content=AsyncMock(
            side_effect=RuntimeError('gemini-secret 429 quota'))))
        with self.assertRaises(AssistantError) as error:
            await GeminiAssistant(SETTINGS, EVIDENCE, client).ask('질문')
        self.assertNotIn('gemini-secret', str(error.exception))

    async def test_timeout_is_reported(self):
        async def slow(**kwargs):
            await asyncio.sleep(1)
        client = SimpleNamespace(models=SimpleNamespace(generate_content=slow))
        with self.assertRaisesRegex(AssistantError, '시간'):
            await GeminiAssistant(SETTINGS, EVIDENCE, client, timeout=0.001).ask('질문')

    async def test_invalid_model_output_is_rejected(self):
        client = SimpleNamespace(models=SimpleNamespace(generate_content=AsyncMock(
            return_value=SimpleNamespace(text='not-json'))))
        with self.assertRaises(AssistantError):
            await GeminiAssistant(SETTINGS, EVIDENCE, client).ask('질문')

    async def test_uncertain_answer_keeps_clarification_without_support_claim(self):
        reply = valid_reply('clarification')
        reply.update(answer='명세와 구현의 동작이 충돌해 확인이 필요합니다.', question='기대 동작을 확인해주세요.')
        client = SimpleNamespace(models=SimpleNamespace(generate_content=AsyncMock(
            return_value=SimpleNamespace(text=json.dumps(reply)))))
        result = await GeminiAssistant(SETTINGS, EVIDENCE, client).ask('코드와 문서가 다르면?')
        self.assertEqual('clarification', result['kind'])
        self.assertIn('확인', ''.join(render_reply(result, EVIDENCE)))


class DiscordTests(unittest.IsolatedAsyncioTestCase):
    def message(self, bot=False, parent=123):
        channel = Mock(spec=discord.Thread)
        channel.id, channel.parent_id = 77, parent
        channel.send = AsyncMock()
        channel.typing.return_value = MagicMock()
        async def history(**kwargs):
            for item in []:
                yield item
        channel.history.side_effect = history
        return SimpleNamespace(id=42, content='공백은 보존하나요?', channel=channel,
                               author=SimpleNamespace(id=10, bot=bot))

    async def test_ignores_bots_other_channels_and_direct_messages(self):
        assistant = SimpleNamespace(ask=AsyncMock(), close=AsyncMock(), evidence=EVIDENCE)
        client = ForumBot(SETTINGS, assistant)
        for message in (self.message(bot=True), self.message(parent=999),
                        SimpleNamespace(author=SimpleNamespace(bot=False), channel=object())):
            self.assertFalse(accepts_message(message, SETTINGS.forum_id))
            await client.on_message(message)
        assistant.ask.assert_not_awaited()

    async def test_replies_once_to_duplicate_event(self):
        assistant = SimpleNamespace(ask=AsyncMock(return_value=valid_reply()),
                                    close=AsyncMock(), evidence=EVIDENCE)
        client = ForumBot(SETTINGS, assistant)
        message = self.message()
        await asyncio.gather(client.on_message(message), client.on_message(message))
        assistant.ask.assert_awaited_once()
        message.channel.send.assert_awaited_once()
        self.assertEqual({}, client.thread_locks)

    async def test_rejects_empty_and_oversized_input_before_api_call(self):
        assistant = SimpleNamespace(ask=AsyncMock(), close=AsyncMock(), evidence=EVIDENCE)
        client = ForumBot(SETTINGS, assistant)
        for identifier, text in enumerate((' ', 'a' * 4001)):
            message = self.message()
            message.id, message.content = identifier, text
            await client.on_message(message)
            message.channel.send.assert_awaited_once()
        assistant.ask.assert_not_awaited()

    async def test_sends_safe_failure_message(self):
        assistant = SimpleNamespace(ask=AsyncMock(side_effect=AssistantError('다시 질문해주세요.')),
                                    close=AsyncMock(), evidence=EVIDENCE)
        client = ForumBot(SETTINGS, assistant)
        message = self.message()
        await client.on_message(message)
        self.assertEqual('다시 질문해주세요.', message.channel.send.call_args.args[0])

    async def test_routes_developer_commands_inside_forum(self):
        assistant = SimpleNamespace(ask=AsyncMock(), evidence=EVIDENCE)
        github = SimpleNamespace(checks=AsyncMock(return_value=['검사 결과']),
                                 review=AsyncMock(return_value=['리뷰 결과']))
        client = ForumBot(SETTINGS, assistant, github=github)
        for index, (command, response) in enumerate((
            ('!PR검증 42', '검사 결과'),
            ('!PR리뷰 42', '리뷰 결과'),
            ('!API예시 미등록', '등록된 API 예시'),
            ('!PR검증 invalid', '사용법'),
        )):
            message = self.message()
            message.id, message.content = index, command
            message.channel.typing = MagicMock(return_value=AsyncMock())
            await client.on_message(message)
            self.assertIn(response, message.channel.send.call_args.args[0])
        github.checks.assert_awaited_once_with(42)
        github.review.assert_awaited_once_with(42, assistant, (SETTINGS.bot_token, SETTINGS.api_key))
        assistant.ask.assert_not_awaited()

    async def test_saves_with_permission_and_reads_from_another_thread_after_restart(self):
        assistant = SimpleNamespace(ask=AsyncMock())
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'decisions.sqlite3'
            store = DecisionStore(path)
            client = ForumBot(SETTINGS, assistant, store)
            message = self.message()
            message.content = '!결정 수정 API | 대상이 없으면 404로 응답한다.'
            message.jump_url = 'https://discord.com/channels/1/77/42'
            message.channel.permissions_for.return_value.manage_threads = True
            await client.on_message(message)
            self.assertIn('저장했어요', message.channel.send.call_args.args[0])
            self.assertIsNone(store.find(999, '수정 API'))

            client = ForumBot(SETTINGS, assistant, DecisionStore(path))
            query = self.message()
            query.channel.id = 88
            query.content = '!결정조회 수정 api'
            await client.on_message(query)
            response = query.channel.send.call_args.args[0]
            self.assertIn('대상이 없으면 404로 응답한다.', response)
            self.assertIn(message.jump_url, response)
        assistant.ask.assert_not_awaited()

    async def test_rejects_unprivileged_save_and_reports_missing_decision(self):
        assistant = SimpleNamespace(ask=AsyncMock())
        with tempfile.TemporaryDirectory() as directory:
            store = DecisionStore(Path(directory) / 'decisions.sqlite3')
            client = ForumBot(SETTINGS, assistant, store)
            message = self.message()
            message.content = '!결정 수정 | 아무 결정'
            message.channel.permissions_for.return_value.manage_threads = False
            await client.on_message(message)
            self.assertIn('관리 권한', message.channel.send.call_args.args[0])
            self.assertIsNone(store.find(123, '수정'))
            message.id += 1
            message.content = '!결정조회 수정'
            await client.on_message(message)
            self.assertIn('없어요', message.channel.send.call_args.args[0])
        assistant.ask.assert_not_awaited()

    def test_saving_same_topic_updates_body_and_source(self):
        with tempfile.TemporaryDirectory() as directory:
            store = DecisionStore(Path(directory) / 'decisions.sqlite3')
            store.save(123, 'API', '이전 결정', '이전 링크')
            store.save(123, ' api ', '새 결정', '새 링크')
            self.assertEqual(('새 결정', '새 링크'), store.find(123, 'API'))

    async def test_tracks_pending_question_until_decided_in_same_thread(self):
        assistant = SimpleNamespace(ask=AsyncMock())
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'decisions.sqlite3'
            store = DecisionStore(path)
            client = ForumBot(SETTINGS, assistant, store)
            message = self.message()
            message.jump_url = 'https://discord.com/channels/1/77/42'
            permissions = message.channel.permissions_for.return_value

            async def send(content):
                message.id += 1
                message.content = content
                await client.on_message(message)
                return message.channel.send.call_args.args[0]

            permissions.manage_threads = False
            self.assertIn('관리 권한', await send('!미결등록 권한 | 작성자만 수정하나요?'))
            permissions.manage_threads = True
            self.assertIn('저장했어요', await send('!미결등록 권한 | 작성자만 수정하나요?'))
            self.assertIn('이미 기록', await send('!미결등록 권한 | 덮어쓰기'))
            client = ForumBot(SETTINGS, assistant, DecisionStore(path))
            self.assertIn('작성자만 수정하나요?', await send('!미결'))
            message.channel.id = 88
            self.assertIn('등록된 질문이 없어요', await send('!미결'))
            await send('!결정 권한 | 다른 스레드의 결정')
            message.channel.id = 77
            self.assertIn('**미결 · 권한**', await send('!미결'))
            await send('!결정 권한 | 작성자만 수정할 수 있어요.')
            summary = await send('!미결')
            self.assertIn('**확정 · 권한**', summary)
            self.assertIn('작성자만 수정할 수 있어요.', summary)
            self.assertIn(message.jump_url, summary)
            self.assertNotIn('**미결 · 권한**', summary)
        assistant.ask.assert_not_awaited()

    async def test_forum_starter_is_processed_and_duplicate_message_ignored(self):
        assistant = SimpleNamespace(ask=AsyncMock(return_value=valid_reply()),
                                    close=AsyncMock(), evidence=EVIDENCE)
        client = ForumBot(SETTINGS, assistant)
        message = self.message()
        message.channel.fetch_message = AsyncMock(return_value=message)
        await client.on_thread_create(message.channel)
        await client.on_message(message)
        assistant.ask.assert_awaited_once()


if __name__ == '__main__':
    unittest.main()
