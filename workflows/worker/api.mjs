const normalize = value => value.toLowerCase().replace(/\s+/g, '')

async function fileFromRepo(read, path, max) {
  const parts = path.split('/')
  if (parts.some(part => !part || part === '.' || part === '..')) throw Error('path')
  const file = await read('contents/' + parts.map(encodeURIComponent).join('/'))
  if (!file.content || file.size > max || file.content.length > max * 1.5) throw Error('size')
  const bytes = Uint8Array.from(atob(file.content), c => c.charCodeAt(0))
  return { text: new TextDecoder().decode(bytes), url: file.html_url }
}

async function loadDocument(config, read) {
  if (!config.startsWith('https://')) {
    const file = await fileFromRepo(read, config, 1000000)
    return { doc: JSON.parse(file.text), url: file.url }
  }
  // Only the administrator's configured endpoint, never a Discord argument or external $ref.
  const url = new URL(config)
  if (url.username || url.password || url.search || url.hash) throw Error('url')
  const response = await fetch(url.href, {
    cache: 'no-store', redirect: 'error', signal: AbortSignal.timeout(7000)
  })
  if (!response.ok) throw Error('OpenAPI')
  const reader = response.body.getReader()
  let size = 0
  let text = ''
  const decoder = new TextDecoder()
  for (;;) {
    const { done, value } = await reader.read()
    if (done) break
    size += value.length
    if (size > 1000000) {
      await reader.cancel()
      throw Error('size')
    }
    text += decoder.decode(value, { stream: true })
  }
  return { doc: JSON.parse(text + decoder.decode()), url: url.href }
}

function resolve(doc, node) {
  for (let i = 0; node?.$ref; i++) {
    if (i >= 8 || !node.$ref.startsWith('#/')) return
    node = node.$ref.slice(2).split('/').reduce((obj, key) => {
      key = key.replace(/~1/g, '/').replace(/~0/g, '~')
      return obj && Object.hasOwn(obj, key) ? obj[key] : undefined
    }, doc)
  }
  return node
}

function render(doc, entry, url) {
  const lines = ['[OpenAPI](<' + url + '>)', '**' + entry.label + '**']
  function body(title, item) {
    const data = resolve(doc, item)
    const media = data?.content?.['application/json'] ??
      Object.entries(data?.content || {}).find(([key]) => key.endsWith('+json'))?.[1]
    const schema = resolve(doc, media?.schema)
    const sample = media?.example ?? resolve(doc, Object.values(media?.examples || {})[0])?.value ??
      schema?.example ?? schema?.examples?.[0]
    lines.push('**' + title + '**')
    if (sample !== undefined) {
      const json = JSON.stringify(sample, null, 2)
      lines.push(json.length > 950 ? '예시가 길어요. 원문을 확인하세요.' :
        '```json\n' + json.replaceAll('`', '\\u0060') + '\n```')
    } else if (schema?.properties) {
      lines.push('필드 · ' + Object.entries(schema.properties).slice(0, 15)
        .map(([key, field]) => key + ' (' + (resolve(doc, field)?.type || '?') + ')').join(', '))
    } else lines.push(data?.description || 'JSON 예시가 등록되지 않았어요.')
  }
  const op = entry.op
  if (op.requestBody) body('요청', op.requestBody)
  for (const [status, item] of Object.entries(op.responses || {}).slice(0, 4)) body('HTTP ' + status, item)
  return lines.join('\n')
}

export async function apiExample(project, query, read) {
  const specs = { ...(project.feature && project.spec ? { [project.feature]: project.spec } : {}), ...project.specs }
  const items = Object.entries(specs).map(([label, path]) => ({ label, path, keys: [label] }))
  let source
  let warning = ''
  if (project.openapi) {
    try {
      source = await loadDocument(project.openapi, read)
      if (!/^3\./.test(source.doc.openapi) || !source.doc.paths) throw Error('format')
      for (const [path, methods] of Object.entries(source.doc.paths)) {
        for (const [method, op] of Object.entries(methods)) {
          if (!/^(get|post|put|patch|delete|head|options|trace)$/.test(method)) continue
          const endpoint = method.toUpperCase() + ' ' + path
          const label = endpoint + (op.summary ? ' · ' + op.summary : '')
          items.push({ label, op, keys: [endpoint, path, op.summary, op.operationId, ...(op.tags || [])].filter(Boolean) })
        }
      }
    } catch {
      warning = 'OpenAPI를 읽지 못했어요. 주소, 저장소 권한과 JSON 형식을 확인해주세요.\n'
    }
  }
  const term = normalize(query)
  const exact = items.filter(item => item.keys.some(key => normalize(key) === term))
  const matches = term === '목록' ? items : exact.length ? exact :
    items.filter(item => item.keys.some(key => normalize(key).includes(term)))
  if (!matches.length) return warning + '일치하는 API가 없어요. 기능에 목록을 입력해보세요.'
  if (matches.length > 1 || term === '목록') {
    return warning + '기능명이나 HTTP 메서드와 경로로 다시 조회하세요. (' + matches.length + '건)\n' +
      matches.slice(0, 15).map(item => '- ' + item.label).join('\n')
  }
  const entry = matches[0]
  if (entry.op) return render(source.doc, entry, source.url)
  try {
    const file = await fileFromRepo(read, entry.path, 32000)
    const section = file.text.split(/^## API\s*$/m)[1]?.split(/^## /m)[0]?.trim()
    return warning + (section ? '[명세](<' + file.url + '>)\n' + section : '명세에서 API 섹션을 찾지 못했어요.')
  } catch {
    return warning + '명세 경로, 파일 크기(32KB 이내)와 GitHub 읽기 권한을 확인해주세요.'
  }
}
