from google import genai
from google.genai import types
import sys

from settings import api_key


def list_models(key, client_factory=genai.Client):
    with client_factory(api_key=key, http_options=types.HttpOptions(timeout=15000)) as client:
        return [model.name.removeprefix('models/') for model in client.models.list()
                if model.name and 'generateContent' in (model.supported_actions or [])]


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    try:
        key = api_key()
    except ValueError as error:
        print(str(error))
        return 2
    try:
        names = list_models(key)
    except Exception:
        print('모델 목록 조회 실패. API 키·연결·프로젝트 권한을 확인해주세요.')
        return 1
    for name in names:
        print(name)
    print('텍스트와 JSON 응답을 지원하는 모델 하나를 GEMINI_MODEL에 입력해주세요.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
