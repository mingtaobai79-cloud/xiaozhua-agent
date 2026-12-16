# 已知问题（KNOWN-ISSUES）

> 记录时点：2026-12-16。只记已确认、但本轮不修的问题；每条写清「为什么不修」「什么时候能修」「修的前提」。

## 1. `tools/core/feishu_base_dump.js` 在 node 20 下 `ERR_REQUIRE_ESM`

- 现象：`const puppeteer = require('D:/software/hermes/node/node_modules/puppeteer')` 在 node v20.13.0 报
  `Error [ERR_REQUIRE_ESM]: require() of ES Module … puppeteer.js not supported`（本地装的 puppeteer 是 ESM）。
- 影响面：这份脚本只用于飞书多维表格导出，**不参与 UDC 写契约闭环**；未配置 `XZ_FEISHU_BASE` 时它在 require 之前就退出码 2（fail-closed）。
- 为什么不本轮修：本轮没有可用的登录态真机环境来实跑它，改了只能算“看着对”，违反「没跑过就不动」。
- 什么时候修：真要用它做飞书导出时，改成 `await import(...)`（dynamic import）并**实跑一次**再提交；同时补一条最少断言（配置缺失 → 退出码 2；有配置 → 能连上 9222）。
- 相关：`docs/audit/DESENSITIZE-DEBT.md` 已记录该脚本的域名配置化改动。


## 2. `dto_body` 构造器与 `udcDataTransferObjectPost` 的 LIVE 写面不一致

- 现象（2026-12-16 真机，样本 §7.3）：`dto_body` 的产物经 `udc_write` 发 `graphql?udcDataTransferObjectPost`
  报 `BOOT_3002 Failed to deserialize the value of property to type DataTransferObjectDto`。
- 差异：`build_dto_with_attrs_body`（`components/construction/metadata_artifacts.py:183`）返回的是
  **list 单元素、无 `appGuid`**（早期形状），而 LIVE 写面要的是单个 `DataTransferObjectDto`
  （`appId, appGuid, name, caption, source`，见 `core/facts/udc/setting/custom-object/create.md` R-E8：
  创建 LIVE 的 body 带 `appGuid`）。
- 影响面：`udc.custom_object.create` 的 `body_builder` 目前指向 `dto_body`，`test_builder_output` 只校验形状声明
  （raw dict/list），**字段级不对**只能靠真机才发现；`udc.custom_object.create` 因此不能算可直接用的写链。
- 为什么不本轮修：修 `dto_body` 的返回形状要改 `metadata_artifacts.build_dto_with_attrs_body` 的调用方与测试，
  且必须在真机重跑 create→delete 才敢说修好；本轮范围是 readback 规格落地。
- 什么时候修：readback 这一轮收尾后单开一条（`fix(udc): dto_body 对齐 LIVE 写面`）：
  返回单对象 + 必填 `appGuid`，同步 `test_metadata_artifacts.py` 与 `test_mcp_tools_smoke.py` 的断言，再真机闭环。
- 相关契约：`udc.custom_object.create`（`registry.py` 的 `body_builder="dto_body"`）。

## 3. `udc.custom_object.delete` 的 `content` 不可信（双向）——已定论，无残留

- 经过（2026-12-16 真机，样本 §7.3/§8.1/§9）：对 `udc_data_transfer_object` 里刚建成的一条 DTO，
  发 `{"appId": "<test-app>", "id": "<dto-id>"}`（字符串 id，与 `custom_object_constraints.py:98-105` 一致，
  与 2026-10-21 逐个删掉 223 行的旧成功脚本同形状同 query）连发 3 次（原样 / 数字 id / 只传 id），
  全部 `BOOT_0000` + `content=0`；随后 DB 只读 `udc_test2.udc_data_transfer_object` 查该 id **ROWS 0**、
  `name LIKE 'xzhAudit%'` 0 行、该应用 `udc_event` 0 行 → **行确实已删、无残留**。
- 结论：`content=0` 是**假阴性**（行删了但 content 报 0）；“被逻辑删除事件引用挡着”的假设被否证。
- 契约已订正：`udc.custom_object.delete` 的 `verification_rules` 补了一条「content 不可信（双向）：
  content=0 不能判没删掉，content=1 也不能单独判成功；本域无查询 operation，判据只能是 DB 直读」。
  path / body 形状未改（与旧成功脚本一致），未登记 `udcDataTransferObjectDeleteDtoWithAttrsPost`。
- 读面限制不变：该域无查询 operation（`custom-object/create.md` R-E7 #1）。

## 4. 两层 local config 叠加：装机副本 `~/.xiaozhua/config/environments.local.yaml` 会盖回仓库那份

- 现象（2026-12-16）：`core/config_env.load()` 先读 `config/environments.local.yaml`，再深合并
  `~/.xiaozhua/config/environments.local.yaml`。装机副本是更早的安装遗留（11-24），里面的 `gateway_base`
  还是占位符，于是把仓库里刚填好的真实 host 盖回去 → `token_auth.host_for(env)` 抛「未配置」。
- 现状处置：两处都填真实 host（都在 .gitignore / 仓库外，不进 git）；模块逻辑不改。
- 为什么本轮不修：修 `core/config_env.py` 的优先级（比如「更具体/更近的覆盖更旧/更远的」）会影响所有配置读取方，
  要有自己的测试与裁决；本轮收尾不动它。
- 什么时候修：分发/安装链下一次变更时，统一「仓库 local 优先于装机副本」或给 installer 生成带时间戳的副本并在读取时按 mtime 取新；
  同时给 `config_env` 补一条两层冲突的测试。
- 相关：`docs/operation-contracts/gateway/token-auth.md` 的排障段。
