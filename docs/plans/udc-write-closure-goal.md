# UDC 上线 2 写接口闭环目标

> 状态：进行中。依据 2026-12-12 本地仓审计与 test2 真机闭环续做。
> 此计划是任务入口，不替代各模块契约、事实格、原始证据或工具状态。

## 目标

把上线 2 历史证据中可复核的 UDC 写操作接入 xiaozhua-agent，使使用者能从仓库资产完成：

1. 按真实 operation 找到对应 body 构造器，或得到有证据的最小输入模板；
2. 经受控 MCP `udc_write` 发送，写权限、目标应用和操作范围均受闸门约束；
3. 按独立读面回读验证预期状态；
4. 对仅有候选名、缺请求形态或缺回读证据的接口，明确标记 `UNVERIFIED`/`SKIPPED`，不推断成已验证。

完成后按模块提交并推送，版本随发布更新。对外版本只收经证据核验、客户标识脱敏、测试通过的改动；原始客户证据继续留仓外。

## 当前审计基线

审计日期：2026-12-12（口径经 2026-12-16 三 Agent 复核订正）。

- 历史验收源：`D:/tmp/acceptance/seeyon-agent-0.1.0`、`D:/tmp/fresh-user/seeyon-agent-0.1.0`。
- 现有只读盘点器分别扫描两份源：802 / 798 个含 UDC 线索文件；两份候选计数略有差异。
- 合并扫描：1600 个源文件；801 个 `operation_id` 字符串候选、1568 条 REST 路径候选、949 个 GraphQL 名候选；旧盘点器给出 662 个未匹配字符串。该集合混有 DTO、类名、文档标签、组件名和真实 operation，不能作为 API 数量或待登记清单。
- **实测基线**（`.venv` import registry/bootstrap 实跑，非读文档）：`bootstrap()` 75 键 / 72 可调用；`*_body` 工具 24；契约 167 条（原 160），write 60 条（原 53）；带 `body_builder` 的契约 23 条覆盖 22 个工具（原 17/16）；机器可读 `readback` 规格 5 条（全为 GET，原 6 条写作口径是误数）；未绑定 builder 的 body 工具 2 个：`entity_rule_body`（两步 checkSchema→create，应单开 `udc.entity.rule.publish` 两步契约）、`filter_plan_body`（工具状态 UNVERIFIED，仅离线构造校验）。
- 上一轮已在 test2 真实验证 `udc_write` 的 cdp create→回读 exists→delete→回读 absent 闭环；探针清理后应用实体数回到基线 16。

注意：以上盘点计数是机械扫描口径，不等于已证实 operation 数。最终全集需将抓包/请求 body、平台响应、平台回读与契约逐项配对，并保留证据等级。

## 本批已定口径（2026-12-16，三 Agent）

1. **builder 输出形状**：统一信封只有一种 `{"operation": "<op_id>", "body": <真 body>}`；契约加 `builder_output: raw|envelope`（默认 raw）；`udc_write` 入口统一解包，`operation` 不一致或 `body` 非 dict → DENIED（fail-closed）。壳键 `op` 已改 `operation`。测试遍历带 `body_builder` 的契约校验形状。
2. **回读面必须 per-app GraphQL 列表**（2026-12-16 实测订正）：REST `POST /service/udc/udc-enum/list|event/list|refer-config/group/list` **忽视 appId**，返回固定跨应用整表（911/49/335 条）且新建记录不出现 → 用它做 `expect:absent` 会**假通过**，禁止登记为回读面。有效面：`POST /service/udc/graphql?udcEnumSearchNoPagePost|udcEventListPost|udcReferConfigGroupListPost`，`variables.params0 = {"params":{"appId":"$app_id"}}`，列表在 `data.data0.data.content`；写响应 content 在 `data.data0.data.content`。枚举 `name` 是 i18n JSON 串，双条件匹配用 `code`。
3. **`run_readback` 规格**：`{method: GET|POST, path, body, match{field,from,value}}`，占位符只认 `$app_id`/`$content`/`$request.<field>`；缺必填项 → SKIPPED 带原因，响应无列表 → FAILED；每条规格必须附真机回读样本才登记。cdp 与 host+cookie 两通道都要传 `post`/`application_id`。
4. **mapping fail-loud**：`registry._apply_mapping()` 指向不存在契约的 op 在加载期 raise；5 条陈旧别名与 1 条无效 readback 已清。
5. **路径归一**：`xiaozhua_host_bootstrap.udc_write_path()` 是唯一入口（`service/...` 原样；`udc/...` → `/service/udc/...`；其余 → `/service/udc/...`）。契约 path 数据不动。守卫测试遍历全部契约断言无 `/udc/udc/`。
6. **一工具多契约**合法（先例 `app_deploy_body`）：`refer_config_body` 挂 create/update 两条，调用方用 `operation` 指定；`app_dependency_body` 绑既有 `udc.dependency.create_batch`，不新造同路由别名。
7. **`index` 写面**：契约取 GraphQL `udcIndexPost`（2026-11-11 LIVE）；`POST /service/udc/index` 保留为 2026-10-14 REST 探针注记，不得被绑定或回读引用。
8. **证据里的具体记录 id 不进契约** `verification_rules`，只留证据文档引用。
9. **客户标识/环境值不进仓库**，走 `config/*.local.yaml` 或仓外 `seeyon-customer-evidence/`。

## 本轮提交（本地 main，未 push）

`5111555` 写后自动回读校验 · `95ed067` body_builder 进契约 · `0a52611` cdp 通道写后自校验 · `43fa513` builder_output + 信封 · `47c7438` run_readback POST 列表规格 · `b1e610d` 7 条新契约 + 6 绑定 + fail-loud · `57e9d9a`/`2f1896c` 文档同步 · `82a4ce1` 路径归一 + executor 回读入参 + 信封 fail-closed。

## 模块工作清单

| 模块 | 已有构造器 | 发送契约 | 自动回读 | 工作状态 |
|---|---|---|---|---|
| 实体 / 属性 | 部分：实体创建暂缺专用 builder，属性组装需逐接口映射 | 已登记实体/属性 REST 与 GraphQL 写操作 | 当前 6 条规格覆盖实体/属性部分 create/delete | 继续核对 update、batch、组保存及字段值校验 |
| 枚举 / 枚举项 / 分类 | enum 三个 builder | 已有对应 create 契约 | 尚无自动 readback | 以平台列表/详情只读操作确证存在、删除后确证不存在 |
| 选项集 / 项 / 分类 | option_set 三个 builder | 已有对应 create 契约 | 尚无自动 readback | 分父子操作核对；项的全量/父级语义依真实证据 |
| 字段集 / 字段 | 两个 builder | 字段集 REST 与字段 GraphQL | 当前规格不足 | 父与子分开回读，禁止以父成功代替子生效 |
| 参数 / 流水号 | builder 已有 | create/delete 部分已登记 | 尚无自动 readback | 先核完整请求和独立列表/详情读取；流水号子段单独跟踪 |
| 二维码 / Excel 模板 / 扩展实体 | builder 已有 | 部分已登记 REST 写契约 | 尚无自动 readback | 逐项核对真实路径与读面，不由 builder 名反推 |
| 事件 / 事件数据 / 参照配置 / 索引 / 过滤方案 | 4 个已验证 builder + 1 个未验证 builder | 尚有工具未绑定契约 | 尚无自动 readback | 按原始 body、registry、tool-status 三方交叉对账 |
| 微流程 / 发布 / 部署 | create/deploy builder 已有 | 有 create/check/update/publish/deploy 契约 | 尚无自动 readback | 建立 create→check→publish 和部署轮询的可执行链；错误须 fail-closed |
| 应用依赖 | builder 已有 | 写操作契约可能重复/别名 | 尚无自动 readback | 以 D 盘请求体证据和独立依赖列表读取核对；区分创建与删除 |

## 执行规则

- 每个模块先读取已存在的 `core/facts/`、`docs/operation-contracts/`、`components/`、Hermes 对应 skill 和两份历史快照，再编辑。
- 以真实 request body、完整 method/path/GraphQL root field、响应业务信封、独立回读为证据；缺一项不升级为 `OBSERVED`/`LIVE PASS`。
- 每个 `body_builder` 必须指向存在的 MCP 工具；若构造器产物尚未和契约 body 做字段级比对，标为候选/待核，不把名字相似当映射证据。
- 每条自动回读规格必须来自已存在的只读契约和真机回读样本；回读失败返回 `FAILED`，缺规格或通道能力返回 `SKIPPED`。
- 批量/替换/删除操作要采用专属授权与更严格范围，不以“写成功”作为完成；探针先记基线，结束后独立回读确认清理。
- 每模块完成后：focused tests → 必要的真实只读/受控写闭环 → 脱敏证据/台账/tool-status/README 同步 → 提交。全量测试和发布验收在收尾阶段执行。
- 推送走 `release/<version>` 工作树；远端 main 的可发布改动由已验证提交显式带入，版本与 tag 一致。不得直接把未经核验的工作树整体推到 public main。

## 最近的断点

1. 核对 8 个未绑定 body 工具：`index_body`、`event_body`、`event_data_body`、`refer_config_body`、`attribute_set_field_body`、`app_dependency_body`、`entity_rule_body`、`filter_plan_body`。其中 `filter_plan_body` 的工具状态为 `UNVERIFIED`，在真机证据出现前只做离线构造校验。
2. 为已绑定且有真机闭环的写操作建立独立回读规格。先核实体/属性和枚举/选项集，再扩展其他模块；不要把 `verification_rules` 文字直接转成猜测路径。
3. 检查 `udc_write` 对 GraphQL / REST 双信封、失败即停、不同 transport 的回读一致性；任何环境写操作继续要求显式 `confirm=True` 与明确 target app。
4. 每完成一个模块就窄提交并更新该模块状态；最终按版本发布并验证远端 tag/tree/文件内容。

## 验收标准

- body 工具、write contract、MCP `udc_write` 和自动 readback 之间的映射可由测试检查；所有真实 builder 工具都有明确映射或明确 `UNMAPPED` 原因。
- 已证据支持的操作可以由 MCP 查询→组装→受控发送→自动回读完整执行；只读回读能证明字段级关键值时，把关键字段也纳入断言。
- 未验证项仍明确可见，绝不把静态候选或 HTTP 200 说成通过。
- 全量测试无本轮新增失败；文档计数、工具状态、README 生成区与契约数量均同步。
- 每个模块已有独立提交；release tag 与远端 main 状态可从 GitHub API 复核。

## 进度快照（2026-12-16）

- readback 规格：**10 / 62 写契约**（枚举 create、事件 create/delete、参照配置 create/delete，加 5 条旧 GET 规格）；真机端到端 3 域闭环成立（建→回读 VERIFIED→删→回读 absent），样本在仓外 `seeyon-customer-evidence/udc-readback-samples-20261216.md`。
- 读面口径：事件回读用 `udcEventGet`（单对象，`kind:"object"`，删后 `content:null`）；`udcEventListPost` 行为不稳定（`content=[]` / `BOOT_3000`）**不得**当回读面。参照配置用 `udcReferConfigGroupListPost`（groupId 在 item 的 `id` 字段）。
- cdp 9222 真机闭环成立（已登录窗口）：`udc_write(cdp_port=9222)` 建→自动回读 VERIFIED→删→回读消失，实体数回到基线 16。cdp 写超时返回 `TIMEOUT_UNKNOWN`（请求可能已发出），调用方须先回读再决定重发。
- 测试基线：全量 `pytest tests` 232 failed / 2783 passed（净增 0 失败，相对 `aa58c1d` 修掉 5 条）；`*_body` 工具 24，未绑定 2（`entity_rule_body` 两步流程、`filter_plan_body` UNVERIFIED）。
- 未收尾：枚举 `batch_delete` 的 `absent` 规格（`ids` 数组需引擎支持列表值匹配，延后）；`dto_body` 构造器与 LIVE 写面不一致（KNOWN-ISSUES #2，另开）。
- 收尾定论（2026-12-16）：DTO `xzhAuditDto_1216143703` 经 DB 只读确认行已删（ROWS 0）→ 无残留，`udc.custom_object.delete` 的 `content=0` 是假阴性（content 双向不可信，该域无查询面，判据只能 DB 直读），契约已补 `verification_rules`；test2 数据迁移应用当前 枚举 7 / 事件 0 / 实体 16 零残留。
- 本轮新增能力：`components/platform_operations/token_auth.py`（登录换三件套 cookie，host 走 config，凭据走环境变量，真机 ok=True）；`udc_write` 信封解包/`builder_output`；`run_readback` POST 列表与 `kind:"object"`；`TIMEOUT_UNKNOWN`；域名守卫与脱敏；契约 169 / 写 62 / 回读规格 10。

## 追加：新增实体属性写链（2026-12-16，05f4540 / ad1b8d4）

- 断点与修法：`deploy_plan` 的 attribute step body 原为数组（端点收单对象，数组 → BOOT_3002）且 entityId 是占位符 → 改为单属性给单对象、多属性给逐条模板 + unknowns 提示；新增 `entity_attribute_body`，绑定 `udc.entity.attribute.create.body_builder`；`capability_index("entity")` 可见该工具与「组装 → udc_write」说明。
- 真机闭环（临时实体，建→建属性→回读 VERIFIED→删属性→删实体，实体数回到 16）：`entity_attribute_body` → `udc_write('udc.entity.attribute.create')` 自动回读 VERIFIED。
- 实测约束：不传 `column_name` 时平台按驼峰转下划线（`xzhProbeAttrB` → `xzh_probe_attr_b`）、`orderNo` 自动分配；手工 `ALTER TABLE` 与属性列名须显式 `column_name` 对齐；实体名不能含 `_`+数字（UDC_ENTITY_0026）。
- 物理列正规路径 = RELEASE 构建落列（attribute-create.md §6）；手工 ALTER 仅应急。
