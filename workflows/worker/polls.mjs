function privateReply(content) {
  return { type: 4, data: { content, flags: 64, allowed_mentions: { parse: [] } } }
}

function canManage(event) {
  return Boolean(BigInt(event.member?.permissions || 0) & (8n | (1n << 34n)))
}

export async function createPoll(event, db) {
  if (!canManage(event)) return privateReply('투표를 만들려면 스레드 관리 권한이 필요해요.')
  const args = Object.fromEntries(event.data.options.map(item => [item.name, item.value.trim()]))
  const choices = args.선택지.split('|').map(value => value.trim())
  if (!args.주제 || choices.length < 2 || choices.length > 4 ||
      choices.some(value => !value || value.length > 60) ||
      new Set(choices.map(value => value.toLowerCase())).size !== choices.length) {
    return privateReply('서로 다른 선택지 2~4개를 | 로 구분해주세요. 항목당 최대 60자예요.')
  }
  await db.prepare('INSERT OR IGNORE INTO polls (id,guild,channel,topic,choices) VALUES (?,?,?,?,?)')
    .bind(event.id, event.guild_id, event.channel_id, args.주제.toLowerCase(), JSON.stringify(choices)).run()
  const buttons = choices.map((label, index) => ({
    type: 2, style: 1, label, custom_id: 'poll:' + event.id + ':' + index
  }))
  buttons.push({ type: 2, style: 3, label: '결과 확정', custom_id: 'poll:' + event.id + ':close' })
  return { type: 4, data: {
    embeds: [{ title: '🗳️ ' + args.주제, description: '한 사람당 한 표예요. 확정 전까지 선택을 바꿀 수 있어요.', color: 0x5865f2 }],
    components: [{ type: 1, components: buttons }], allowed_mentions: { parse: [] }
  } }
}

export async function handleBallot(event, db) {
  const match = /^poll:(\d+):(close|[0-3])$/.exec(event.data.custom_id)
  if (!match) return privateReply('알 수 없는 버튼이에요.')
  const [, id, action] = match
  const poll = await db.prepare('SELECT * FROM polls WHERE id=? AND guild=? AND channel=?')
    .bind(id, event.guild_id, event.channel_id).first()
  if (!poll) return privateReply('이 대화에서 투표를 찾지 못했어요.')
  const choices = JSON.parse(poll.choices)
  const version = event.id.padStart(20, '0')
  if (action !== 'close') {
    if (poll.winner !== null) return privateReply('이미 확정된 투표예요.')
    const index = Number(action)
    if (!choices[index]) return privateReply('등록된 선택지를 눌러주세요.')
    const result = await db.prepare(`INSERT INTO ballots (poll,voter,choice,version)
      SELECT id, ?, ?, ? FROM polls WHERE id=? AND winner IS NULL
      ON CONFLICT(poll,voter) DO UPDATE SET choice=excluded.choice, version=excluded.version
      WHERE excluded.version > ballots.version`).bind(event.member.user.id, index, version, id).run()
    return privateReply(result.meta.changes ? '투표했어요 · ' + choices[index] : '마감됐거나 이미 처리된 투표예요.')
  }
  if (!canManage(event)) return privateReply('결과 확정에는 스레드 관리 권한이 필요해요.')
  const source = 'https://discord.com/channels/' + poll.guild + '/' + poll.channel + '/' + event.message.id
  // 한 SQL 문에서 최다 득표를 판정하고 트리거로 팀 결정까지 함께 저장한다.
  await db.prepare(`WITH totals AS (
      SELECT choice, count(*) AS votes FROM ballots WHERE poll=? GROUP BY choice
    ), leaders AS (SELECT choice FROM totals WHERE votes=(SELECT max(votes) FROM totals))
    UPDATE polls SET winner=(SELECT choice FROM leaders), source=?, closed_version=?
    WHERE id=? AND winner IS NULL AND (SELECT count(*) FROM leaders)=1`)
    .bind(id, source, version, id).run()
  const current = await db.prepare('SELECT winner FROM polls WHERE id=?').bind(id).first()
  if (current.winner === null) return privateReply('아직 표가 없거나 공동 1위예요. 투표를 계속할 수 있어요.')
  const { results } = await db.prepare('SELECT choice, count(*) AS votes FROM ballots WHERE poll=? GROUP BY choice')
    .bind(id).all()
  const counts = new Map(results.map(row => [row.choice, row.votes]))
  const lines = choices.map((value, index) => value + ' · ' + (counts.get(index) || 0) + '표')
  return { type: 7, data: {
    embeds: [{ title: '확정 · ' + poll.topic, description: '**' + choices[current.winner] + '**\n\n' + lines.join('\n'), color: 0x238636 }],
    components: [], allowed_mentions: { parse: [] }
  } }
}
