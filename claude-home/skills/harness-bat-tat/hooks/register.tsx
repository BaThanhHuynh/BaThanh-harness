import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

// Harness = các hook harness.py trong ~/.claude/settings.json + hợp đồng D:\codevstdio\CLAUDE.md và rules của nó.
// TẮT: hook mod đứng trên hook settings trong chuỗi, không gọi next(e) là hook settings không chạy.
const HOP_DONG = 'd:/codevstdio/'
const la_tep_harness = (p: string) => {
  const s = p.replace(/\\/g, '/').toLowerCase()
  return s === HOP_DONG + 'claude.md' || s.startsWith(HOP_DONG + '.claude/rules/')
}
// ~/.claude/CLAUDE.md = luật handoff, chỉ dùng khi harness tắt hoặc ngoài D:\codevstdio.
const la_tep_toan_cuc = (p: string) => /^[a-z]:\/users\/[^/]+\/\.claude\/claude\.md$/.test(p.replace(/\\/g, '/').toLowerCase())

const bat = atom<'harness-bat-tat', 'bat'>({ plugin: 'harness-bat-tat', key: 'bat' } as const, true)
// Tệp cờ cho agent khác: hook Antigravity (tac-tu/agy/chuyen.py) đọc «tat» thì bỏ qua harness.
const CO = 'D:/codevstdio/BaThanh-harness/vet/harness-bat-tat.txt'
const ghi_co = ($: EngineInterface, gia_tri: boolean) => $.fs.write(CO, gia_tri ? 'bat' : 'tat')

// Luật của Antigravity = ~/.gemini/AGENTS.md (tac-tu/agy/dung.py sinh, dòng đầu là dấu DAU_HARNESS).
// TẮT: cất bản harness sang AGENTS.harness.md, thay bằng luật handoff (~/.claude/CLAUDE.md) như Claude. BẬT: trả lại.
// Tệp không mang dấu harness là của người dùng -> không đụng.
const AGY = 'C:/Users/dell/.gemini/AGENTS.md'
const AGY_HARNESS = 'C:/Users/dell/.gemini/AGENTS.harness.md'
const TOAN_CUC = 'C:/Users/dell/.claude/CLAUDE.md'
const DAU_HARNESS = '<!-- harness: sinh tự động'
const DAU_TAT = '<!-- harness: TẮT — chép từ ~/.claude/CLAUDE.md bởi nút /harness; bật lại thì trả bản harness -->'
const doc = ($: EngineInterface, p: string) => $.fs.read(p).then(s => String(s), () => '')

async function dong_bo_agy($: EngineInterface, gia_tri: boolean) {
  const hien = await doc($, AGY)
  if (gia_tri) {
    const cat = await doc($, AGY_HARNESS)
    if (hien.startsWith(DAU_TAT) && cat) await $.fs.write(AGY, cat)
  } else if (hien.startsWith(DAU_HARNESS)) {
    const hd = await doc($, TOAN_CUC)
    if (!hd) return // không có luật handoff thì giữ bản harness còn hơn để agy trống luật
    await $.fs.write(AGY_HARNESS, hien)
    await $.fs.write(AGY, DAU_TAT + '\n' + hd)
  }
}

async function dat($: EngineInterface, gia_tri: boolean) {
  await update($, bat, () => gia_tri)
  await $.store.set('bat', gia_tri)
  await ghi_co($, gia_tri)
  await dong_bo_agy($, gia_tri)
  $.ui.invalidate('prompt.context')
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    const da_luu = await $.store.get('bat')
    await update($, bat, () => da_luu !== false)
    await ghi_co($, da_luu !== false)
    await dong_bo_agy($, da_luu !== false)
    // App desktop (Claude Code đóng gói 2.1.321) không vẽ SessionMode: lệnh là lối bật/tắt ở đó.
    await $.command.register({ name: 'harness', description: 'Bật/tắt harness: /harness [bat|tat], trống = đảo' })
    return next(e)
  })

  on('command.run', { command: 'harness' }, async ($, e) => {
    const lenh = e.args.trim().toLowerCase()
    await dat($, lenh === 'bat' ? true : lenh === 'tat' ? false : !(await read($, bat)))
    return { text: (await read($, bat)) ? 'Harness: BẬT'
      : 'Harness: TẮT — hook harness.py không chạy; CLAUDE.md harness bỏ từ hội thoại mới' }
  })

  // Mọi hook settings của máy này đều là harness.py, nên chặn cả nhóm classic.*.
  on('classic.*', async ($, e, next) => ((await read($, bat)) ? next(e) : {}))

  on('prompt.context', async ($, e, next) => {
    const ds = e.instructionFiles ?? []
    if (await read($, bat)) {
      if (!ds.some(f => la_tep_harness(f.path))) return next(e)
      return next({ ...e, instructionFiles: ds.filter(f => !la_tep_toan_cuc(f.path)) })
    }
    const tep = ds.filter(f => !la_tep_harness(f.path))
    return next({ ...e, instructionFiles: tep })
  })

  on('ui.render', { component: 'SessionMode' }, async ($, e, next) => {
    const goc = await next(e)
    const { Box, Button } = $.ui.resolve(e)
    const dang_bat = await read($, bat)
    const bam = async () => {
      await dat($, !dang_bat)
      $.ui.toast(dang_bat ? 'Harness TẮT — hook harness.py không chạy; CLAUDE.md harness bỏ ở hội thoại mới'
        : 'Harness BẬT')
    }
    return (
      <Box flexDirection="row" gap={1}>
        {goc}
        <Button key="harness" onPress={bam}>{dang_bat ? '🛡 Harness: BẬT' : '○ Harness: TẮT'}</Button>
      </Box>
    )
  })
}
