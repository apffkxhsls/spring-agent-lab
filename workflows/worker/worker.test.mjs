import test from 'node:test'
import assert from 'node:assert/strict'
import { DatabaseSync } from 'node:sqlite'
import { readFileSync } from 'node:fs'
import worker, { commands, execute, message } from './worker.mjs'
import { createPoll, handleBallot } from './polls.mjs'

function database() {
  const db = new DatabaseSync(':memory:')
  db.exec(readFileSync(new URL('./schema.sql', import.meta.url), 'utf8'))
  return { prepare(sql) {
    const statement = db.prepare(sql)
    return { bind(...args) {
      return {
        run: () => ({ meta: statement.run(...args) }),
        first: () => statement.get(...args),
        all: () => ({ results: statement.all(...args) })
      }
    } }
  } }
}

function event(name, fields = {}) {
  return { guild_id: '1', channel_id: '2', id: '99', member: { permissions: '8' },
    data: { name, options: Object.entries(fields).map(([name, value]) => ({ name, value })) } }
}

test('결정 권한과 서버별 기록 격리', async () => {
  const env = { DB: database() }
  const question = event('미결등록', { 주제: '수정', 질문: '작성자만?' })
  const decision = event('결정', { 주제: '수정', 내용: '작성자만 가능' })
  assert.match(await execute({ ...decision, member: {} }, env, {}), /권한/)
  await execute(question, env, {})
  assert.match(await execute(event('미결'), env, {}), /미결 · 수정/)
  await execute({ ...decision, id: '100' }, env, {})
  assert.match(await execute(event('미결'), env, {}), /확정 · 수정/)
  const read = event('결정조회', { 주제: '수정' })
  assert.match(await execute(read, env, {}), /작성자만 가능/)
  assert.match(await execute({ ...read, guild_id: '3' }, env, {}), /없어요/)
  assert.match(await execute(event('질문', { 내용: '테스트' }), env, {}), /저장소/)
})

test('Discord 서명 검증과 PING', async () => {
  const keys = await crypto.subtle.generateKey('Ed25519', true, ['sign', 'verify'])
  const env = { DISCORD_PUBLIC_KEY: Buffer.from(await crypto.subtle.exportKey('raw', keys.publicKey)).toString('hex') }
  const timestamp = String(Math.floor(Date.now() / 1000))
  const body = '{"type":1}'
  const signature = await crypto.subtle.sign('Ed25519', keys.privateKey, Buffer.from(timestamp + body))
  const headers = { 'x-signature-timestamp': timestamp, 'x-signature-ed25519': Buffer.from(signature).toString('hex') }
  const post = content => worker.fetch(new Request('https://example.com', { method: 'POST', headers, body: content }), env)
  assert.deepEqual(await (await post(body)).json(), { type: 1 })
  assert.equal((await post(body + ' ')).status, 401)
  assert.equal(commands.length, 10)
})

test('투표 변경, 동점, 관리자 확정, 미결 전환과 결정 출처', async () => {
  const env = { DB: database() }
  const start = event('투표', { 주제: '로그인', 선택지: '카카오 | 이메일' })
  assert.match((await createPoll({ ...start, member: { permissions: '0' } }, env.DB)).data.content, /권한/)
  const duplicate = event('투표', { 주제: '로그인', 선택지: '이메일 | 이메일' })
  assert.match((await createPoll(duplicate, env.DB)).data.content, /서로 다른/)
  await execute(event('미결등록', { 주제: '로그인', 질문: '어떤 방식?' }), env, {})
  const poll = await createPoll(start, env.DB)
  const buttons = poll.data.components[0].components
  let sequence = 100
  function click(index, user, permissions = '0', channel = '2') {
    return handleBallot({ ...start, channel_id: channel, id: String(sequence++),
      member: { user: { id: user }, permissions }, message: { id: '555' },
      data: { custom_id: buttons[index].custom_id } }, env.DB)
  }
  assert.match((await click(2, 'admin', '8')).data.content, /표가 없/)
  assert.match((await click(0, 'a', '0', '9')).data.content, /찾지 못/)
  await click(0, 'a')
  await click(0, 'a')
  await click(1, 'b')
  assert.match((await click(2, 'admin', '8')).data.content, /공동/)
  await click(0, 'b')
  assert.match((await click(2, 'b')).data.content, /권한/)
  const result = await click(2, 'admin', '8')
  assert.equal(result.type, 7)
  assert.deepEqual(result.data.components, [])
  assert.match(result.data.embeds[0].description, /카카오 · 2표/)
  assert.match((await click(1, 'a')).data.content, /이미 확정/)
  const read = event('결정조회', { 주제: '로그인' })
  assert.match(await execute(read, env, {}), /카카오.*\n.*channels\/1\/2\/555/)
  assert.match(await execute(event('미결'), env, {}), /확정 · 로그인/)
  await execute({ ...event('결정', { 주제: '로그인', 내용: '직접 변경' }), id: '999' }, env, {})
  await click(2, 'admin', '8')
  assert.match(await execute(read, env, {}), /직접 변경/)
})

test('도움말과 대화별 자연어 결정 검색', async () => {
  const env = { DB: database() }
  const help = await execute(event('도움말'), env, {})
  for (const { name } of commands.slice(1)) assert.ok(help.includes('/' + name))
  assert.equal(message(help, '도움말').embeds[0].title, '스펙이 사용법')
  await execute(event('결정', { 주제: '로그인 방식', 내용: '카카오만 허용' }), env, {})
  const query = event('결정조회', { 주제: '우리 로그인 방식은 뭐로 결정했더라?' })
  assert.match(await execute(query, env, {}), /카카오만 허용/)
  assert.match(await execute({ ...query, channel_id: '9' }, env, {}), /없어요/)
})

test('Notion 페이지별 키를 쓰고 문서 내용만 Gemini에 전달한다', async t => {
  const id = 'a'.repeat(32)
  const env = { GEMINI_MODEL: 'test', GEMINI_API_KEY: 'key', ['NOTION_TOKEN_' + id]: 'private-token' }
  t.mock.method(globalThis, 'fetch', async (url, request) => {
    if (url.startsWith('https://api.notion.com/')) {
      assert.equal(request.headers.Authorization, 'Bearer private-token')
      return Response.json({ results: [{ type: 'paragraph', paragraph: { rich_text: [{ plain_text: '카카오 로그인' }] } }] })
    }
    assert.match(request.body, /카카오 로그인/)
    assert.doesNotMatch(request.body, /private-token/)
    return Response.json({ candidates: [{ content: { parts: [{ text: '카카오예요' }] } }] })
  })
  const query = event('질문', { 내용: '로그인 방식은?' })
  assert.match(await execute(query, env, { notionPage: id }), /카카오예요/)
  assert.match(await execute(query, env, { notionPage: 'b'.repeat(32) }), /권한/)
})

test('공개 PR 검사, 리뷰, 명세 질문과 API 조회', async t => {
  const project = { repo: 'example/repo', spec: 'spec.md', feature: '생성' }
  const env = { GEMINI_MODEL: 'test', GEMINI_API_KEY: 'test' }
  t.mock.method(globalThis, 'fetch', async url => {
    if (url.includes('googleapis')) return Response.json({ candidates: [{ content: { parts: [{ text: '테스트 답변' }] } }] })
    if (url.includes('/contents/')) return Response.json({ content: Buffer.from('## API\nPOST /posts').toString('base64'), html_url: 'https://example.com' })
    if (url.includes('check-runs')) return Response.json({ check_runs: [{ name: 'test', conclusion: 'success' }] })
    if (url.includes('/files')) return Response.json([{ filename: 'Test.java', patch: '+ test' }])
    return Response.json({ head: { sha: 'a'.repeat(40) } })
  })
  assert.match(await execute(event('pr검증', { 번호: '1' }), env, project), /success/)
  assert.match(await execute(event('pr리뷰', { 번호: '1' }), env, project), /테스트 답변/)
  assert.match(await execute(event('질문', { 내용: '생성' }), env, project), /테스트 답변/)
  assert.match(await execute(event('api예시', { 기능: '생성' }), env, project), /POST \/posts/)
})

test('서버별 비공개 PR 검사와 Markdown 다중 검색, 토큰 누락 및 AI 전송 차단', async t => {
  const project = { private: true, repo: 'team/api', specs: { '회원 가입': 'join.md', '회원 조회': 'read.md' } }
  const env = { GITHUB_TOKEN_1: 'test-only' }
  const api = 기능 => execute(event('api예시', { 기능 }), env, project)
  let calls = 0
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    calls++
    assert.ok(url.startsWith('https://api.github.com/repos/team/api/'))
    assert.equal(options.headers.Authorization, 'Bearer test-only')
    assert.equal(options.redirect, 'error')
    if (url.includes('/check-runs')) return Response.json({ check_runs: [{ name: 'CI', conclusion: 'success' }] })
    if (url.endsWith('/pulls/7')) return Response.json({ head: { sha: 'a'.repeat(40) } })
    assert.ok(url.endsWith('/contents/join.md'))
    return Response.json({ content: Buffer.from('## API\nPOST /join').toString('base64'), html_url: url })
  })
  assert.match(await api('회원'), /회원 가입.*\n.*회원 조회/)
  assert.match(await execute(event('pr리뷰', { 번호: '7' }), env, project), /전달하지/)
  assert.match(await execute(event('api예시', { 기능: '회원가입' }), {}, project), /권한/)
  assert.equal(calls, 0)
  assert.match(await api('회원가입'), /POST \/join/)
  assert.match(await execute(event('pr검증', { 번호: '7' }), env, project), /success/)
  assert.equal(calls, 3)
})

test('OpenAPI 경로 구분, 최신 JSON 재조회, 로컬 참조, 외부 요청 토큰 격리', async t => {
  const project = { private: true, repo: 'team/api', openapi: 'https://example.org/v3/api-docs' }
  const api = 기능 => execute(event('api예시', { 기능 }), { GITHUB_TOKEN_1: 'key' }, project)
  let version = 0
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    const doc = { openapi: '3.1.0', paths: { '/users': {
      get: { summary: '회원 조회' },
      post: { summary: '회원 등록', operationId: 'join', tags: ['계정'],
        requestBody: { content: { 'application/json': { schema: { $ref: '#/components/schemas/User' } } } },
        responses: { 201: { content: { 'application/json': { example: { id: ++version } } } } } }
    } }, components: { schemas: { User: { example: { name: '예지' } } } } }
    if (url.endsWith('/contents/api.json')) {
      assert.equal(options.headers.Authorization, 'Bearer key')
      return Response.json({ content: Buffer.from(JSON.stringify(doc)).toString('base64'), html_url: url })
    }
    assert.equal(url, project.openapi)
    assert.equal(options.headers, undefined)
    assert.equal(options.cache, 'no-store')
    return Response.json(doc)
  })
  assert.match(await api('/users'), /GET \/users.*\n.*POST \/users/)
  assert.match(await api('회원등록'), /예지[\s\S]*HTTP 201[\s\S]*"id": 2/)
  assert.match(await api('POST /users'), /"id": 3/)
  assert.match(await api('계정'), /예지/)
  assert.match(await api('없는기능'), /일치하는 API가 없/)
  project.openapi = 'api.json'
  assert.match(await api('join'), /예지/)
})
