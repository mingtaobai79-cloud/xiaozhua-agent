# 回读规格欠账（body_builder 契约里还没有机器可读回读的 2 条）

口径：**凡带 `body_builder` 的写契约，要么有 `readback` 规格（udc_write 自动回读 VERIFIED），
要么在这里写明为什么没有**。本文件由 `tests/platform_operations/test_readback_ledger.py` 守着：
新增/删除 `body_builder` 绑定而没同步这里，测试会红。

基线（2026-12-21 二轮）：带 `body_builder` 的写契约 **26** 条，其中 **24** 条有回读规格
（`coverage_probe` 口径 `with_readback` 39/71 含非 builder 的删除/批删契约），剩 **2** 条在下面。
（2026-12-21 三轮移出：`filter_plan_body`/`udc.filter.plan.create` —— datamigration 真机：create-new（pageId 657532174702495817，planType 2）返回 content={id,planType:"LIST",sourceId,validate:true}；读面 GET /service/udc/udc-runtime/filter-plan/{id} 同 id 命中 VERIFIED（id_from content.id）；删 udcUdcRuntimeFilterPlanDeletePost {params0:<Long>} content=1 → 同 GET content=null。已登记 readback。）
（2026-12-21 二轮移出：`entity_rule_body`/`udc.entity.rule.publish` —— datamigration 真机：checkSchema→create→udcMicroflowSearchEntityRulePost 列表(content 直接是数组)命中 id+name→microflow.delete→findById absent，全 VERIFIED；已登记 readback。）
（2026-12-21 移出：`refer_config_body`/`udc.refer.config.update` —— datamigration 应用真机：建→改 caption→分组列表同 id 且 caption 变为请求值→group 删除 absent 全 VERIFIED，已登记 readback。）
（2026-12-21 新增绑定：`filter_plan_body`/`udc.filter.plan.create`、`entity_rule_body`/`udc.entity.rule.publish`
—— 25 个 `*_body` 工具全部有契约可发；两条都还没有 readback 规格，登记在下方。）
（2026-12-18 移出：`dto_body`/`udc.custom_object.create` —— 读面 `udcDataTransferObjectSelectDtoGet`（path）
与 `udcDataTransferObjectSearchListPost`（`{params:{appId}}`）已真机跑通，readback 已登记。）
（2026-12-19 移出：`microflow_create_body`/`udc.microflow.create` —— 补 `udc.microflow.delete` 契约
（REST `udc/microflow/delete`，证据 ROUTES-udc.md:358 + mcp-setting-live-verification.md:189-198 LIVE PASS）
并用 `findById/{id}` GET 读面登记 create(exists)/delete(absent) 两条 readback。）
逐条原因都引了实测/仓内证据；**没实测的不写成通过**。

| builder | 契约 | 现状 | 为什么没有 readback | 下一步 |
|---|---|---|---|---|
| `app_dependency_body` | `udc.dependency.create_batch` | 真机已跑（2026-12-21）；**不能机器匹配** | 读面齐全：`udcApplicationDependentApplicationSelectByConditionPost`（`params {appId}` + `sort`），2026-12-16 §26 实测 n=44，item 有 `id/depAppName/depAppCaption/depAppVersion/dependentAppType/terminalType/enableDelete/...`；缺的是**写响应 `content` 形状**没录过（create_batch 是信封产物 `params0=[{...}]` 数组，`$request.<field>` 也取不到数组内字段） | @cluade-code 跑「建依赖 → 回读 → `udc.dependency.delete_by_id` → absent」样本后，@codex 登记（注意这族契约 `status=DENIED`，发写需显式授权） |
| `app_deploy_body` | `udc.deploy.deploy_normal` | **BLOCKED（无删除面）** | 部署不可删、会触发构建/一致性检测 → 不存在「删→absent」闭环；读面只有部署历史 `application/appVersion/{appGuid}`（§26：空 body `BOOT_0000` n=2）与 `status_by_id` 轮询 | 只能做到「exists + 部署历史出现」，要另定判据；本轮不登记 |

## 相关
- 契约总览：`docs/operation-contracts/`；工具状态：`docs/delivery/tool-status.json`（`udc_write` 行）。
- 已登记回读的 21 条 builder 契约见 `components/platform_operations/registry.py` 的 `_apply_mapping(contracts, {...})` 段。
- 本文件**不是**「这些不重要」的清单：`dependency` 是唯一还能补全链的，其余按 BLOCKED 原因收口。
