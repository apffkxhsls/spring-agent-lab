import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_PATH = Path(__file__).with_name('.env')


def api_key(path=ENV_PATH, environ=None):
    values = {**dotenv_values(path), **(os.environ if environ is None else environ)}
    key = str(values.get('GEMINI_API_KEY') or '').strip()
    if not key:
        raise ValueError('설정 필요: GEMINI_API_KEY')
    return key


@dataclass(frozen=True)
class Settings:
    bot_token: str = field(repr=False)
    api_key: str = field(repr=False)
    forum_id: int
    model: str

    @classmethod
    def load(cls, path=ENV_PATH, environ=None):
        values = {**dotenv_values(path), **(os.environ if environ is None else environ)}
        required = ('DISCORD_BOT_TOKEN', 'GEMINI_API_KEY', 'DISCORD_FORUM_ID', 'GEMINI_MODEL')
        missing = [key for key in required if not str(values.get(key) or '').strip()]
        if missing:
            raise ValueError('설정 필요: ' + ', '.join(missing))
        try:
            forum_id = int(values['DISCORD_FORUM_ID'])
            if forum_id <= 0:
                raise ValueError
        except ValueError:
            raise ValueError('DISCORD_FORUM_ID에는 포럼 채널의 양의 정수 ID가 필요합니다.') from None
        return cls(values['DISCORD_BOT_TOKEN'], values['GEMINI_API_KEY'], forum_id, values['GEMINI_MODEL'])
