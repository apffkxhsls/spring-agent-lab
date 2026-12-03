import unittest
from unittest.mock import Mock

from developer import GitHubProject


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
