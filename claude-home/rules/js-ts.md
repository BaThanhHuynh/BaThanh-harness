---
paths:
  - "**/*.js"
  - "**/*.jsx"
  - "**/*.ts"
  - "**/*.tsx"
  - "**/*.mjs"
  - "**/package.json"
---

## JavaScript / TypeScript (nạp khi chạm tệp JS/TS)

- Trình quản lý gói theo lockfile có sẵn (`package-lock.json` → npm, `pnpm-lock.yaml` → pnpm, `yarn.lock` → yarn);
  không trộn, không `-g`. Thêm gói mới → hỏi trước.
- Kiểm: script `test` / `lint` / `typecheck` trong `package.json` (`npm run <script>`), không tự chế lệnh khác.
- Sửa lỗi → thêm test tái hiện cạnh test sẵn có rồi mới sửa mã.
- Không che lỗi bằng `@ts-ignore` / `@ts-nocheck` / `eslint-disable` / `any` / `.skip` / `.only` / nới `tsconfig`,
  eslint, jest/vitest config (hook `gian-lan` hỏi).
- Không để `console.log` gỡ lỗi trong mã nộp.
