import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from assistant import AssistantError, Evidence
from developer import GitHubProject, api_example
from settings import PROJECT_ROOT


class GitHubProjectTests(unittest.IsolatedAsyncioTestCase):
    async def test_checks_read_latest_pr_commit_without_inventing_results(self):
        github = GitHubProject('https://github.com/example/project')
        sha = 'a' * 40
        github.read = Mock(side_effect=[
            {'head': {'sha': sha}},
            {'total_count': 2, 'check_runs': [
                {'name': 'ArchUnit', 'status': 'completed', 'conclusion': 'failure'},
                {'name': 'Spring', 'status': 'in_progress', 'conclusion': None},
            ]},
        ])
        reply, = await github.checks(42)
        self.assertIn(f'commits/{sha}/check-runs', github.read.call_args.args[0])
        self.assertIn('ArchUnit · **실패**', reply)
        self.assertIn('Spring · **실행 중**', reply)
        self.assertIn('/pull/42/checks', reply)

    async def test_no_checks_is_reported_as_no_checks(self):
        github = GitHubProject('https://github.com/example/project')
        github.read = Mock(side_effect=[
            {'head': {'sha': 'a' * 40}}, {'total_count': 0, 'check_runs': []},
        ])
        reply, = await github.checks(42)
        self.assertIn('등록된 GitHub 체크가 없어요', reply)

    async def test_review_uses_only_allowed_patches_for_verified_head(self):
        github = GitHubProject('https://github.com/example/project')
        sha = 'a' * 40
        pull = {'head': {'sha': sha}, 'changed_files': 2}
        github.read = Mock(side_effect=[
            pull, [{'filename': 'src/main/java/Post.java', 'patch': '+class Post {}'},
                   {'filename': '.env', 'patch': '+secret'}], pull,
        ])
        assistant = SimpleNamespace(ask=AsyncMock(return_value={
            'answer': '검증을 확인하세요.', 'question': '경계 테스트가 있나요?', 'citations': [],
            'kind': 'clarification',
        }))
        result = '\n'.join(await github.review(42, assistant, ()))
        evidence = assistant.ask.call_args.kwargs['evidence']
        self.assertEqual(sha, evidence.commit)
        self.assertEqual({'src/main/java/Post.java': '+class Post {}'}, evidence.sources)
        self.assertIn('일부 변경만 검토', result)
        self.assertIn(f'/commit/{sha}', result)

    def test_review_rejects_snapshot_if_pr_moves(self):
        github = GitHubProject('https://github.com/example/project')
        github.read = Mock(side_effect=[
            {'head': {'sha': 'a' * 40}}, [], {'head': {'sha': 'b' * 40}},
        ])
        with self.assertRaisesRegex(AssistantError, '업데이트'):
            github.review_evidence(42)

    def test_api_examples_match_committed_create_post_spec(self):
        evidence = Evidence.load(PROJECT_ROOT)
        result, = api_example('게시글 생성', evidence)
        for expected in ('POST /api/v1/posts', '"title"', '"content"', 'HTTP 201', '"id"',
                         'HTTP 400', '"message"', evidence.commit[:12]):
            self.assertIn(expected, result)
        self.assertIn('등록된 API 예시', api_example('게시글 수정', evidence)[0])
        with self.assertRaises(AssistantError):
            api_example('게시글 생성', Evidence(evidence.commit, {}))
