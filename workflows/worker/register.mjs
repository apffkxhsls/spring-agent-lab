import { commands } from './worker.mjs'

const { DISCORD_APP_ID, DISCORD_BOT_TOKEN, PROJECTS } = process.env
if (!DISCORD_APP_ID || !DISCORD_BOT_TOKEN || !PROJECTS) throw new Error('Discord 앱 설정과 PROJECTS를 확인하세요.')
for (const guild of Object.keys(JSON.parse(PROJECTS))) {
  if (!/^\d+$/.test(guild)) throw new Error('서버 ID를 확인하세요.')
  for (const command of commands) {
    const result = await fetch(`https://discord.com/api/v10/applications/${DISCORD_APP_ID}/guilds/${guild}/commands`, {
      method: 'POST', headers: { Authorization: 'Bot ' + DISCORD_BOT_TOKEN, 'Content-Type': 'application/json' },
      body: JSON.stringify(command)
    })
    if (!result.ok) throw new Error(command.name + ' 등록 실패 · HTTP ' + result.status)
    console.log('등록 완료', guild, command.name)
  }
}
