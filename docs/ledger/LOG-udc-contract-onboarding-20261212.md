# LOG｜UDC 接口资产接入（第一批）

> 目标：D 盘验收源里的真实 UDC 请求，不再只留在快照里，而是成为可查、可执行、可回读的契约。
> 范围：契约登记 → MCP 查询入口 → 受控写执行入口。真实写验证未执行（需显式授权目标应用与对象）。

## 一、盘点口径

验收源：`D:/tmp/acceptance/seeyon-agent-0.1.0`、`D:/tmp/fresh-user/seeyon-agent-0.1.0`（仓外）。

扫描 1600 个文本文件，得到 801 个候选 operation_id、1568 条 REST 路径、949 个 GraphQL operation 名。
这个差值含 DTO/类名与组合请求，**不能直接按数量登记**；只把有请求形态、证据路径和回读规则的项目写入 registry。

盘点脚本 `tools/core/platform/audit_udc_sources.py`（参数化、只读、`--output` 才落盘）可随时重跑；结论区不保留客户源路径。

## 二、第一批登记（12 条）

| operation | 通道 | 状态 |
|---|---|---|
| `udc.entity.graphql.create` | GraphQL `udcEntityPost` | UNVERIFIED（DTO 形态待抓包对齐） |
| `udc.entity.graphql.update` | GraphQL `udcEntityUpdatePost` | OBSERVED（body 见 `core/facts/udc/entity/entity-update-payload.md`） |
| `udc.entity.delete` | GraphQL `udcEntityDeletePost` | OBSERVED（回读 content=null） |
| `udc.entity.attribute.group_save` | GraphQL `udcAttributeGroupOperateBatchPost` | OBSERVED |
| `udc.entity.attribute.graphql.update` | GraphQL `udcEntityAttributeUpdatePost` | UNVERIFIED |
| `udc.entity.attribute.graphql.delete` | GraphQL `udcEntityAttributeDeletePost` | OBSERVED |
| `udc.page.create` | REST `page-info/base-info/create` | OBSERVED（原先标 registry-gap，已补登） |
| `udc.page.save_draft` | GraphQL `udcPageInfoUpdateDrafPost` | OBSERVED |
| `udc.page.update` | GraphQL `udcPageInfoUpdatePost` | OBSERVED |
| `udc.page.delete` | GraphQL `udcPageInfoDeletePost` | OBSERVED |
| `udc.microflow.publish` | REST `microflow/checkSchema/update` | OBSERVED |
| `udc.deploy.status_by_id` | GraphQL `udcRuntimeSearchDeployStatusDeployIdPost` | OBSERVED |

每条都带 `verification_rules`（回读什么才算生效），不把 `BOOT_0000` 当成功判据。

## 三、MCP 入口

- `xiaozhua_udc_contract_search`：按 operation ID、REST 路径、GraphQL 名或常见中文动作（如「修改实体」）查契约、证据与回读规则。离线。
- `xiaozhua_udc_write`：执行已登记写契约。默认 `DENIED`；需 `confirm=True` 且 `cdp_port` 或 `host+cookie`。
  返回 `LIVE_ATTEMPTED` 而非 PASS——写成功不等于业务生效，必须按 `verification_rules` 回读。

## 四、验证结果

- 离线闸门 5/5：未登记 DENIED、只读契约 DENIED、无 confirm BLOCKED、无传输 BLOCKED、离线拒发 FAILED。
- 真实只读通道：test2 凭据 GET `entity/primary/select-by-appid/{appId}` → HTTP 200 / BOOT_0000。
- 真实写通道：未执行（需授权具体应用与对象）。
- 全量测试：新增失败 0；基线既有失败 235（缺仓外 artifacts 证据、PII 闸门命中既有文件、文档规模表漂移），与本轮无关。

## 五、下一批顺序

1. 实体/属性：GraphQL create/update 的 DTO 形态补证（`udcEntityPostInputBody`、`udcEntityAttributeUpdatePostInputBody`）。
2. 页面：菜单绑定与 `pageItems.menuId` 前置（缺 menuId 平台不报错但一致性检测阻断）。
3. 微流程：create → checkSchema → publish 的整链，沿用 `components/udc/microflow/deploy.py`。
4. 部署：`udc.deploy.normal` 与状态轮询串成一步。
5. 其余域（枚举、字段集、参照、事件、数据流、应用依赖）按同一模式：证据 → registry → body 校验 → 执行 → 回读。

## 六、数据迁移应用内 LIVE 闭环（2026-12-12）

目标应用：`<target-app>`（test2，caption 数据迁移）。
原应用号（见应用对象的 `sourceAppId` 字段）在 test2 已返回 UDC_APP_0001，当前应用是它的副本。

闭环（全部真实执行，含双回读）：建实体 `<entity-id>` → 建 2 字段 → 回读 13 属性
（2 自建 + 11 系统）→ 删字段 → 删实体 → 终态 content=None、应用实体数回到 16。

故意复验删除判据时建了第二实体 `<entity-id-2>`，删后同样归零。

★ 本轮修掉一个真判据缺陷：`WriteExecutor._envelope` 只读顶层 code/status，
而 UDC GraphQL 业务码在 `data.<rootField>` 内层 → 第一次删除成功被判成失败。
已改为内层优先并加 5 条回归测试。

证据：`customer-evidence:udc-probe-20261212/`（含 SUMMARY 与 6 份原始响应）。

## 追加：cdp 通道写后自校验（真机，2026-12-12 晚）

- 发现：新版浏览器禁止在默认 profile 上开远程调试，flag 静默失效；须独立 `--user-data-dir`。
  这是此前端口连不通的真实原因，与网络代理无关。
- `PageFetch` 加 `get()`（`credentials:'include'`，cookie 不出浏览器），与 `post` 共用回包解析。
- `udc_write` 的 cdp 分支接上 `run_readback`，并改用 `WriteExecutor._envelope` 判业务码。
  修前：GraphQL 删除被判 FAILED（业务码在 `data.<rootField>` 内层，顶层无 status）。
- 真机结果（目标应用 `<target-app>`，实体名 `xzhToolVerify*`）：
  - create → `LIVE_ATTEMPTED` + `VERIFIED`（`present=true`）
  - delete → `LIVE_ATTEMPTED` + `VERIFIED`（`expect=absent`, `present=false`）
  - 二次 delete → `FAILED`（`UDC_ENTITY_0007`，符合预期）
  - 终态：应用实体数回到 16，无探针残留
- 证据：原始 traceId 与 id 留在仓外 `customer-evidence:udc-probe-20261212/`，本文件只留事实与结论。
