# 设置域 · 实体参照配置（refer-config）GraphQL 写链

> 2026-12-21 LIVE（test2 · datamigration 应用 appId=163126498398523384）
> 证据：datamigration 真机样本（create→update→group list→delete）+ `core/facts/udc/write-chain/refer-config-rest-write-chain.md`（REST DTO 形状）

## 一、端点

| 动作 | operation | path | 入参 | 响应 content |
|---|---|---|---|---|
| 建分组 | `udc.refer.config.create` | `POST /service/udc/graphql?udcReferConfigCreateConfigInfoPost` | `referConfigInfo`：`{appId, entityId, caption, type, id:null, referConfigDetail[]}` | groupId（id 字符串） |
| 改分组 | `udc.refer.config.update` | `POST /service/udc/graphql?udcReferConfigUpdateConfigInfoPost` | 同上但顶层 `id` = groupId | **1（受影响行数，不是 id）** |
| 删分组 | `udc.refer.config.delete` | `POST /service/udc/refer-config/delete-by-group-id` | `{"groupId":"<id>"}` | 行数 |
| 列表读面 | — | `POST /service/udc/graphql?udcReferConfigGroupListPost` | `{params:{appId}}` | 数组：每项 id/caption/terminalTypes/type/entityId… |

## 二、请求与调用链

```
xaozhua_refer_config_body(app_id, entity_id, caption, "List", {"PC": {"config": ..., "display_name": [...], "id": None, "pull_display_name": []}})
  → udc_write("udc.refer.config.create", appId, body, env="test2", confirm=True)
  → udc_write 自动包 GraphQL 信封 → data.data0.data.content = groupId
  → readback: udcReferConfigGroupListPost，match id==$content && caption==$request.caption（同一条）→ VERIFIED
update：同 body 顶层 id=groupId（builder group_id=）→ content=1 → 同读面 match id==$request.id && caption==$request.caption → VERIFIED
delete：{"groupId": gid} → 同读面 match id==$request.groupId，expect absent → VERIFIED
```

## 三、要点

- `configInfo` / `displayName` 是 JSON 字符串；`displayName` 为字段路径数组 `[{"fieldId":"<attrId>","entity":{"id":"<entityId>"}}]`。
- `type` ∈ `List | TreeList | LeftTreeRightList`。
- update 的 content=1 是行数，不能拿 `id==$content` 匹配；用请求里的 id & caption 回读。
- 读面行含 `terminalTypes` / `type` / `entityId` / `caption` / `id`；本样本只挂 PC 终端。
