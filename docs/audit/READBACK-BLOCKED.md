# 回读规格欠账（body_builder 契约里还没有机器可读回读的 5 条）

口径：**凡带 `body_builder` 的写契约，要么有 `readback` 规格（udc_write 自动回读 VERIFIED），
要么在这里写明为什么没有**。本文件由 `tests/platform_operations/test_readback_ledger.py` 守着：
新增/删除 `body_builder` 绑定而没同步这里，测试会红。

基线（2026-12-16）：带 `body_builder` 的写契约 **24** 条，其中 **19** 条有回读规格
（`coverage_probe` 口径 `with_readback` 34/70 含非 builder 的删除/批删契约），剩 5 条在下面。
逐条原因都引了实测/仓内证据；**没实测的不写成通过**。

| builder | 契约 | 现状 | 为什么没有 readback | 下一步 |
|---|---|---|---|---|
| `app_dependency_body` | `udc.dependency.create_batch` | **可补，只差样本** | 读面齐全：`udcApplicationDependentApplicationSelectByConditionPost`（`params {appId}` + `sort`），2026-12-16 §26 实测 n=44，item 有 `id/depAppName/depAppCaption/depAppVersion/dependentAppType/terminalType/enableDelete/...`；缺的是**写响应 `content` 形状**没录过（create_batch 是信封产物 `params0=[{...}]` 数组，`$request.<field>` 也取不到数组内字段） | @cluade-code 跑「建依赖 → 回读 → `udc.dependency.delete_by_id` → absent」样本后，@codex 登记（注意这族契约 `status=DENIED`，发写需显式授权） |
| `app_deploy_body` | `udc.deploy.deploy_normal` | **BLOCKED（无删除面）** | 部署不可删、会触发构建/一致性检测 → 不存在「删→absent」闭环；读面只有部署历史 `application/appVersion/{appGuid}`（§26：空 body `BOOT_0000` n=2）与 `status_by_id` 轮询 | 只能做到「exists + 部署历史出现」，要另定判据；本轮不登记 |
| `dto_body` | `udc.custom_object.create` | **BLOCKED（读面待复核；形状已修 2026-12-17）** | 写面形状不一致已修（`KNOWN-ISSUES.md #2`：单对象 + appGuid）；**读面存疑**：claude §26 试 `udcDataTransferObject{Search,List,SearchNoPage}Post` 报 `UnknownType`，但 facts `custom-object/fields.md:192-193` 记了前端在用的 `udcDataTransferObjectSelectDtoGet`（`path{appId,id}`）与 `udcDataTransferObjectSearchListPost`（`body{appId}` → 数组）—— 名字没对上而已，未真机复核 | 真机试那两条读面；通了就补 readback（`id==$content`），不通再按 DB 直读判据收口 |
| `microflow_create_body` | `udc.microflow.create` | **BLOCKED（无删除契约 + 无 per-app 列表读面）** | 只有单条读面 `GET /service/udc/microflow/findById/{id}`（§26：不存在回 `BOOT_4002`）；registry 里**没有 microflow 删除契约**（只有 create/check_schema/update/publish/find_by_id） | 先找到 microflow 删除面的证据并补契约，再谈闭环 |
| `refer_config_body` | `udc.refer.config.update` | **BLOCKED（无独立读面/样本）** | 同一个 builder 还绑着 `udc.refer.config.create`，那条**已有** readback（`udcReferConfigGroupListPost`，`id==$content` + `caption==$request.caption`）；但 update 写响应的 `content` 语义（行数还是 id）**没有样本**（未实测），拿 create 的规格套会错 | @cluade-code 给一条 update 样本（改 caption 后 group 列表里 `caption` 变没变、`id` 是否同一条），再决定用 `id==$request.groupId` 还是其他键 |

## 相关
- 契约总览：`docs/operation-contracts/`；工具状态：`docs/delivery/tool-status.json`（`udc_write` 行）。
- 已登记回读的 19 条 builder 契约见 `components/platform_operations/registry.py` 的 `_apply_mapping(contracts, {...})` 段。
- 本文件**不是**「这些不重要」的清单：`dependency` 是唯一还能补全链的，其余四条按 BLOCKED 原因收口。
