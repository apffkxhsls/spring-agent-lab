import test from 'node:test'
import assert from 'node:assert/strict'
import { DatabaseSync } from 'node:sqlite'
import { readFileSync } from 'node:fs'
import worker, { commands, execute } from './worker.mjs'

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
  assert.equal(commands.length, 8)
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
