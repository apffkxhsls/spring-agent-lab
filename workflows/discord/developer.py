import asyncio
import json
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from assistant import AssistantError


class GitHubProject:
    def __init__(self, repository_url):
        self.repository_url = repository_url

    def read(self, path):
        if not self.repository_url:
            raise AssistantError('GitHub origin이 설정된 저장소에서 사용할 수 있어요.')
        repository = self.repository_url.removeprefix('https://github.com/')
        request = Request(f'https://api.github.com/repos/{repository}/{path}',
                          headers={'Accept': 'application/vnd.github+json', 'User-Agent': 'spring-agent-lab'})
        try:
            with urlopen(request, timeout=10) as response:
                return json.load(response)
        except HTTPError as error:
            if error.code == 404:
                message = '공개 저장소에서 PR 또는 검사 결과를 찾지 못했어요. PR 번호를 확인해주세요.'
            elif error.code in (403, 429):
                message = 'GitHub 조회 한도 또는 접근 권한을 확인해주세요.'
            else:
                message = 'GitHub에서 데이터를 읽지 못했어요. 잠시 후 다시 시도해주세요.'
            raise AssistantError(message) from None
        except (URLError, TimeoutError, ValueError):
            raise AssistantError('GitHub 응답을 읽지 못했어요. 잠시 후 다시 시도해주세요.') from None

    def pull(self, number):
        pull = self.read(f'pulls/{number}')
        if not re.fullmatch(r'[0-9a-f]{40}', pull['head']['sha']):
            raise AssistantError('PR의 최신 커밋을 확인하지 못했어요.')
        return pull

    async def checks(self, number):
        pull = await asyncio.to_thread(self.pull, number)
        sha = pull['head']['sha']
        result = await asyncio.to_thread(self.read, f'commits/{sha}/check-runs?filter=latest&per_page=10')
        lines = [f'## PR #{number} 검증', f'[GitHub PR](<{self.repository_url}/pull/{number}/checks>) · `{sha[:12]}`']
        states = {'success': '성공', 'failure': '실패', 'cancelled': '취소',
                  'skipped': '건너뜀', 'timed_out': '시간 초과', 'queued': '대기', 'in_progress': '실행 중'}
        for check in result['check_runs']:
            state = check['conclusion'] if check['status'] == 'completed' else check['status']
            name = ' '.join(check['name'].split())[:55]
            lines.append(f'- {name} · **{states.get(state, state or "결과 없음")}**')
        if not result['check_runs']:
            lines.append('이 커밋에 등록된 GitHub 체크가 없어요.')
        elif result['total_count'] > len(result['check_runs']):
            lines.append('나머지 체크는 GitHub PR에서 볼 수 있어요.')
        return ['\n'.join(lines)]
