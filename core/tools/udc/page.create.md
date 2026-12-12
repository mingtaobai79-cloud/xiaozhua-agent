# Tool 声明｜udc.page.create（deploy_plan step3）

| 字段 | 契约 |
|---|---|
| method / path | POST `/service/udc/page-info/base-info/create` |
| 请求体 | 单个 `PageDefinitionDto`，包含 `appId`、`pageType`、`pageUrl`、`curTerminalType`、`pageItems`。列表页与详情页逐条提交。 |
| 回读 | `GET /service/udc/page-info/select-by-appId/{appId}`，展开 `pageList` 后核对 `pageUrl` 和 `relationGroupId`。 |
| registry | `OBSERVED`，设计态写操作。 |

参数和建页结果见 [R3 建页证据](../../facts/udc/write-chain/evidence/R3-page-create-20260930.md)。页面保存草稿、提交 Schema 和删除使用各自的契约。
