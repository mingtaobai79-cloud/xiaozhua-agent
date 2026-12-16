# 已知问题（KNOWN-ISSUES）

> 记录时点：2026-12-16。只记已确认、但本轮不修的问题；每条写清「为什么不修」「什么时候能修」「修的前提」。

## 1. `tools/core/feishu_base_dump.js` 在 node 20 下 `ERR_REQUIRE_ESM`

- 现象：`const puppeteer = require('D:/software/hermes/node/node_modules/puppeteer')` 在 node v20.13.0 报
  `Error [ERR_REQUIRE_ESM]: require() of ES Module … puppeteer.js not supported`（本地装的 puppeteer 是 ESM）。
- 影响面：这份脚本只用于飞书多维表格导出，**不参与 UDC 写契约闭环**；未配置 `XZ_FEISHU_BASE` 时它在 require 之前就退出码 2（fail-closed）。
- 为什么不本轮修：本轮没有可用的登录态真机环境来实跑它，改了只能算“看着对”，违反「没跑过就不动」。
- 什么时候修：真要用它做飞书导出时，改成 `await import(...)`（dynamic import）并**实跑一次**再提交；同时补一条最少断言（配置缺失 → 退出码 2；有配置 → 能连上 9222）。
- 相关：`docs/audit/DESENSITIZE-DEBT.md` 已记录该脚本的域名配置化改动。
