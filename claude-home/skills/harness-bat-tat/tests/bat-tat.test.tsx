import { expect, mock, test } from 'claude-code/testing'

const THANH = { plugin: 'harness-bat-tat', component: 'SessionMode', props: { modes: ['auto'] } } as const
const BAT_DAU = { cwd: 'D:\\codevstdio\\repo\\x', surface: 'desktop', isInteractive: true } as const
const TEP = (path: string) => ({ path, kind: 'project', content: path }) as const
const MO_PHIEN = () => ({ cwd: BAT_DAU.cwd })
const CO = 'D:\\codevstdio\\BaThanh-harness\\vet\\harness-bat-tat.txt' // engine đổi / thành \

test('mặc định BẬT: hook harness chạy; bấm thì TẮT và hook bị bỏ qua; bấm lại thì chạy lại', async ($, on) => {
  mock.store(on)
  let goi = 0
  on('session.start', MO_PHIEN)
  const ghi: string[] = []
  on('fs.write', (_, e) => (e.path === CO && ghi.push(e.text), { value: undefined }))
  on('command.register', () => ({ value: undefined }))
  on('classic.Stop', () => (goi++, {}))
  on('ui.toast', () => ({ value: undefined }))
  await $.session.start(BAT_DAU)
  await $.classic.Stop({ stop_hook_active: false } as never)
  expect(goi).toBe(1)

  for (const surface of ['terminal', 'desktop'] as const) {
    const ui = await $.ui.mount({ ...THANH, surface })
    expect(await ui.keepsBeneath()).toBe(true)
    expect((await ui.find({ key: 'harness' }))?.text).toMatch(/BẬT/)
    await ui.unmount()
  }

  const ui = await $.ui.mount({ ...THANH, surface: 'desktop' })
  await ui.press({ key: 'harness' })
  expect((await ui.find({ key: 'harness' }))?.text).toMatch(/TẮT/)
  await $.classic.Stop({ stop_hook_active: false } as never)
  expect(goi).toBe(1)

  await ui.press({ key: 'harness' })
  await $.classic.Stop({ stop_hook_active: false } as never)
  expect(goi).toBe(2)
})

test('lệnh /harness: tat, bat, trống thì đảo', async ($, on) => {
  mock.store(on)
  let goi = 0
  on('session.start', MO_PHIEN)
  const ghi: string[] = []
  on('fs.write', (_, e) => (e.path === CO && ghi.push(e.text), { value: undefined }))
  on('command.register', () => ({ value: undefined }))
  on('classic.Stop', () => (goi++, {}))
  await $.session.start(BAT_DAU)
  const chay = async (args: string) => (await $.command.run({ command: 'harness', args } as never)) as { text: string }
  expect(ghi).toEqual(['bat'])
  expect((await chay('tat')).text).toMatch(/TẮT/)
  expect(ghi.at(-1)).toBe('tat')
  await $.classic.Stop({ stop_hook_active: false } as never)
  expect(goi).toBe(0)
  expect((await chay('')).text).toMatch(/BẬT/)
  expect(ghi.at(-1)).toBe('bat')
  expect((await chay('bat')).text).toMatch(/BẬT/)
  await $.classic.Stop({ stop_hook_active: false } as never)
  expect(goi).toBe(1)
})

test('phiên mới nhớ trạng thái TẮT đã lưu', async ($, on) => {
  mock.store(on, { bat: false })
  on('session.start', MO_PHIEN)
  const ghi: string[] = []
  on('fs.write', (_, e) => (e.path === CO && ghi.push(e.text), { value: undefined }))
  on('command.register', () => ({ value: undefined }))
  await $.session.start(BAT_DAU)
  const ui = await $.ui.mount({ ...THANH, surface: 'desktop' })
  expect((await ui.find({ key: 'harness' }))?.text).toMatch(/TẮT/)
})

test('TẮT: bỏ CLAUDE.md và rules của harness, giữ tệp của repo', async ($, on) => {
  mock.store(on, { bat: false })
  on('session.start', MO_PHIEN)
  const ghi: string[] = []
  on('fs.write', (_, e) => (e.path === CO && ghi.push(e.text), { value: undefined }))
  on('command.register', () => ({ value: undefined }))
  on('prompt.context', (_, e) => ({ blocks: e.blocks, instructionFiles: e.instructionFiles }))
  await $.session.start(BAT_DAU)
  const tep = [TEP('D:\\codevstdio\\CLAUDE.md'), TEP('D:\\codevstdio\\.claude\\rules\\tri-thuc.md'),
    TEP('D:\\codevstdio\\repo\\x\\AGENTS.md')]
  const r = await $.prompt.context({ blocks: [], instructionFiles: tep } as never)
  expect(r.instructionFiles?.map(f => f.path)).toEqual(['D:\\codevstdio\\repo\\x\\AGENTS.md'])
})

const TOAN_CUC = 'C:\\Users\\dell\\.claude\\CLAUDE.md' // luật handoff, dùng khi harness tắt

test('BẬT trong D:\\codevstdio: bỏ ~/.claude/CLAUDE.md, giữ hợp đồng harness; ngoài D:\\codevstdio thì giữ', async ($, on) => {
  mock.store(on)
  on('session.start', MO_PHIEN)
  on('fs.write', () => ({ value: undefined }))
  on('command.register', () => ({ value: undefined }))
  on('prompt.context', (_, e) => ({ blocks: e.blocks, instructionFiles: e.instructionFiles }))
  await $.session.start(BAT_DAU)
  const trong = [TEP(TOAN_CUC), TEP('D:\\codevstdio\\CLAUDE.md'), TEP('D:\\codevstdio\\repo\\x\\AGENTS.md')]
  const r = await $.prompt.context({ blocks: [], instructionFiles: trong } as never)
  expect(r.instructionFiles?.map(f => f.path)).toEqual(['D:\\codevstdio\\CLAUDE.md', 'D:\\codevstdio\\repo\\x\\AGENTS.md'])
  const ngoai = [TEP(TOAN_CUC), TEP('E:\\khac\\CLAUDE.md')]
  const r2 = await $.prompt.context({ blocks: [], instructionFiles: ngoai } as never)
  expect(r2.instructionFiles?.map(f => f.path)).toEqual([TOAN_CUC, 'E:\\khac\\CLAUDE.md'])
})

const AGY = 'C:\\Users\\dell\\.gemini\\AGENTS.md'
const AGY_HARNESS = 'C:\\Users\\dell\\.gemini\\AGENTS.harness.md'
const doc_gia = (tep: Record<string, string>) => (_: unknown, e: { path: string }) => {
  if (!(e.path in tep)) throw new Error('ENOENT')
  return { value: tep[e.path] }
}
const HD_AGY ='<!-- harness: sinh tự động từ workspace/CLAUDE.md + tac-tu/agy/phu-luc.md, đừng sửa tay -->\nHỢP ĐỒNG'

test('Antigravity theo nút: TẮT -> AGENTS.md thành luật handoff (cất bản harness); BẬT -> trả bản harness', async ($, on) => {
  mock.store(on)
  const tep: Record<string, string> = { [AGY]: HD_AGY, [TOAN_CUC]: 'LUẬT HANDOFF' }
  on('session.start', MO_PHIEN)
  on('fs.read', doc_gia(tep))
  on('fs.write', (_, e) => ((tep[e.path] = e.text), { value: undefined }))
  on('command.register', () => ({ value: undefined }))
  await $.session.start(BAT_DAU)
  expect(tep[AGY]).toBe(HD_AGY)
  await $.command.run({ command: 'harness', args: 'tat' } as never)
  expect(tep[AGY_HARNESS]).toBe(HD_AGY)
  expect(tep[AGY]).toMatch(/^<!-- harness: TẮT/)
  expect(tep[AGY]).toContain('LUẬT HANDOFF')
  await $.command.run({ command: 'harness', args: 'tat' } as never) // tắt lần nữa không được cất đè bản handoff
  expect(tep[AGY_HARNESS]).toBe(HD_AGY)
  await $.command.run({ command: 'harness', args: 'bat' } as never)
  expect(tep[AGY]).toBe(HD_AGY)
})

test('Antigravity: AGENTS.md không do harness sinh thì nút không đụng tới', async ($, on) => {
  mock.store(on)
  const tep: Record<string, string> = { [AGY]: 'CỦA NGƯỜI DÙNG', [TOAN_CUC]: 'LUẬT HANDOFF' }
  on('session.start', MO_PHIEN)
  on('fs.read', doc_gia(tep))
  on('fs.write', (_, e) => ((tep[e.path] = e.text), { value: undefined }))
  on('command.register', () => ({ value: undefined }))
  await $.session.start(BAT_DAU)
  await $.command.run({ command: 'harness', args: 'tat' } as never)
  expect(tep[AGY]).toBe('CỦA NGƯỜI DÙNG')
  expect(AGY_HARNESS in tep).toBe(false)
})

test('TẮT: giữ ~/.claude/CLAUDE.md', async ($, on) => {
  mock.store(on, { bat: false })
  on('session.start', MO_PHIEN)
  on('fs.write', () => ({ value: undefined }))
  on('command.register', () => ({ value: undefined }))
  on('prompt.context', (_, e) => ({ blocks: e.blocks, instructionFiles: e.instructionFiles }))
  await $.session.start(BAT_DAU)
  const r = await $.prompt.context({ blocks: [], instructionFiles: [TEP(TOAN_CUC), TEP('D:\\codevstdio\\CLAUDE.md')] } as never)
  expect(r.instructionFiles?.map(f => f.path)).toEqual([TOAN_CUC])
})
