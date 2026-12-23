# MCP 工具权威清单（自动生成，勿手改）

> 生成器：`tools/gen_mcp_manifest.py`（`--check` 校验一致性）
> 数据源：`xiaozhua_host_bootstrap.bootstrap()` + `adapters/mcp/server.py`
> 手工维护的 `adapters/*/MCP-TOOL-MANIFEST.md` 只作历史记录，**以本文件为准**。

## 概览

```
bootstrap 可调用能力  79
MCP 工具总数          76
需要凭据的工具        6（xiaozhua_udc_write / xiaozhua_microflow_publish / xiaozhua_expression_verify / xiaozhua_expression_filter / xiaozhua_entity_rule_publish / xiaozhua_build_watch）
```

## 按域分布

| 域 | 工具数 |
|---|---:|
| 跨模块 | 19 |
| application | 13 |
| entity | 5 |
| setting | 16 |
| serial | 2 |
| flow | 7 |
| rule | 2 |
| expression | 3 |
| page | 4 |
| SPI | 1 |
| microflow | 1 |
| reference | 3 |

## 全部工具

### 跨模块（19）

| 工具 | 必填参数 | 可选参数 | 说明 |
|---|---|---|---|
| `xiaozhua_dispatch` | `intent` | `target` | 按 intent 路由到组件 |
| `xiaozhua_generate` | `application_id`, `entity_name` | `attributes`, `caption` | 实体 → 后端骨架 + 前端页面定义 |
| `xiaozhua_generate_from_requirement` | `text`, `application_id` | — | 自然语言 → 实体模型 |
| `xiaozhua_live_probe` | — | `cred_file` | 活体只读探测（默认离线 BLOCKED） |
| `xiaozhua_udc_contract_search` | — | `term`, `prefix`, `offset`, `limit` | 搜索 UDC 接口契约、证据和回读规则 |
| `xiaozhua_udc_write` 🔑 | `operation`, `application_id` | `body`, `cdp_port`, `host`, `cookie`, `env`, `confirm`, `verify` | 执行已登记 UDC 写契约（需 confirm + 传输） |
| `xiaozhua_capability_index` | — | `domain` | 九大域能力总索引 |
| `xiaozhua_repo_state` | `repo_dir` | `recent` | 客开仓库只读状态 |
| `xiaozhua_repo_sync` | `repo_dir`, `action`, `confirm` | `message`, `paths` | 客开仓库写操作（confirm 授权） |
| `xiaozhua_code_targets` | `target`, `app_name` | `backend_dir`, `frontend_dir`, `page_url`, `extension_point` | 客开代码该写在哪 |
| `xiaozhua_project_shape` | `backend_dir` | — | 探工程形态（五模块/单模块） |
| `xiaozhua_repo_url` | `app_name`, `git_base` | `side`, `local_repo_dir` | 拼客开仓库地址（base 必填） |
| `xiaozhua_business_plan` | — | `requirement`, `elements` | 业务需求拆解：口语 → 业务要素表 + 待澄清问题 |
| `xiaozhua_business_plan_confirm` | `elements` | `by` | 用户确认计划 + 渲染组装提示词（缺项拒绝） |
| `xiaozhua_business_action_index` | — | `term`, `capability` | 业务语言反查标品能力（防重复造轮子） |
| `xiaozhua_platform_class_search` | — | `term`, `pkg`, `bucket`, `kind`, `method`, `limit` | 平台后端全量类检索（21389类/224320方法，中文可查） |
| `xiaozhua_platform_class_methods` | `class_name` | `keyword` | 列平台类的方法签名 |
| `xiaozhua_platform_class_stats` | — | — | 平台类索引规模统计 |
| `xiaozhua_version` | — | — | 自检：版本/索引规模/进程是否落后于磁盘 |

### application（13）

| 工具 | 必填参数 | 可选参数 | 说明 |
|---|---|---|---|
| `xiaozhua_logs_search` | — | `env`, `query`, `namespace`, `app`, `pod`, `grep`, `minutes`, `limit`, `direction` | 查询运行期日志（只读） |
| `xiaozhua_logs_labels` | — | `env`, `label` | 查询日志标签（只读） |
| `xiaozhua_logs_envs` | — | — | 检查日志环境（只读） |
| `xiaozhua_logs_k8s` | — | `env`, `pod`, `namespace`, `tail`, `grep`, `prev` | k8s pod 列表/pod 日志（只读，经跳板机） |
| `xiaozhua_logs_server` | — | `env`, `app`, `kind`, `tail`, `grep`, `pod` | 服务器文件日志（只读，经跳板机） |
| `xiaozhua_auth_login` | — | `env` | auth/token 换 cookie 并写回本机凭据文件 |
| `xiaozhua_app_dependency_body` | `app_id`, `dep_app_name`, `dep_app_caption`, `dep_app_version` | `dependent_app_type`, `dep_app_base_package`, `extra` | 添加依赖 body（SERVICE/FRONTEND） |
| `xiaozhua_app_dependency_remove_body` | — | `row_id`, `ids` | 移除依赖 body（GraphQL 单删 / REST 批删） |
| `xiaozhua_app_deploy_body` | `app_id` | `project_type`, `terminal_type`, `deploy_type` | 沙箱立即构建 body |
| `xiaozhua_app_version_list` | `app_name` | `page_size` | 发布版本列表 body |
| `xiaozhua_app_build_info` | `app_id` | — | 构建信息查询（含 logs[]） |
| `xiaozhua_build_watch` 🔑 | `app_id` | `app_name`, `cred_file`, `deploy_type`, `env`, `namespace`, `app`, `pod`, `grep`, `minutes`, `rounds`, `interval_s`, `poll_interval`, `timeout_s`, `limit`, `confirm` | 构建→轮询终态→拉日志（写，需 confirm） |
| `xiaozhua_logs_watch` | — | `env`, `namespace`, `app`, `pod`, `grep`, `minutes`, `limit`, `rounds`, `interval_s` | 循环拉日志并按级别归类（只读） |

### entity（5）

| 工具 | 必填参数 | 可选参数 | 说明 |
|---|---|---|---|
| `xiaozhua_deploy_plan` | `application_id`, `entity_name`, `attributes` | `caption`, `stereotype`, `deploy_type` | 建实体四步部署方案（出 body） |
| `xiaozhua_entity_attribute_body` | `application_id`, `entity_id`, `name`, `caption`, `data_type` | `order_no`, `column_name`, `not_null`, `max_length`, `min_length`, `decimal_digits`, `searchable`, `uniqueness`, `multi_select`, `relation_type`, `relation_app`, `relation_entity`, `description`, `extra` | 单个实体属性 create body（单对象，配 udc_write 用） |
| `xiaozhua_index_body` | `caption`, `entity_id`, `field_ids` | — | 索引 body |
| `xiaozhua_dto_body` | `app_id`, `caption`, `name`, `attributes`, `app_guid` | — | DTO + 属性 body |
| `xiaozhua_refer_config_body` | `app_id`, `entity_id`, `caption`, `refer_type`, `terminals` | `group_id` | 实体参照配置 body |

### setting（16）

| 工具 | 必填参数 | 可选参数 | 说明 |
|---|---|---|---|
| `xiaozhua_enum_body` | `app_id`, `caption`, `name` | `order_no` | 枚举 body |
| `xiaozhua_enum_item_body` | `app_id`, `enum_id`, `caption`, `item_value`, `enum_code`, `order_no` | `enable`, `parent_id` | 枚举项 body |
| `xiaozhua_event_body` | `app_id`, `caption`, `event_name`, `dto_id` | — | 事件 body |
| `xiaozhua_enum_category_body` | `app_id`, `name` | `order_no`, `parent_id`, `description` | 枚举分组 body |
| `xiaozhua_event_data_body` | `app_id`, `caption`, `event_name`, `entity_id`, `attrs` | `description`, `message_type` | 带数据事件 body |
| `xiaozhua_option_set_category_body` | `app_id`, `app_guid`, `name`, `caption` | `order_no`, `parent_id`, `description` | 选项集分组 body |
| `xiaozhua_option_set_body` | `app_id`, `app_guid`, `name`, `caption`, `category_id` | `order_no` | 选项集 body |
| `xiaozhua_option_set_item_body` | `app_id`, `app_guid`, `enum_id`, `name`, `caption`, `code` | `order_no`, `enable` | 选项集项 body |
| `xiaozhua_attribute_set_body` | `app_id`, `name`, `caption` | `description`, `source_type`, `order_no` | 字段集 body（父 REST） |
| `xiaozhua_attribute_set_field_body` | `app_id`, `set_id`, `name`, `caption` | `data_type`, `not_null`, `min_length`, `max_length`, `decimal_digits`, `multi_select`, `searchable`, `uniqueness`, `attribute_group_id`, `order_no`, `column_name`, `widget_config`, `encryption`, `desensitization` | 字段集字段 body（子 GraphQL） |
| `xiaozhua_scalability_option_body` | `app_id`, `name`, `caption` | — | 扩展实体方案 body |
| `xiaozhua_scalability_field_body` | `app_id`, `option_id`, `prefix`, `caption` | `count`, `data_type`, `data_type_properties` | 扩展实体字段 body |
| `xiaozhua_qrcode_body` | `app_id`, `app_guid`, `name` | `qr_type`, `link_type`, `entity_full_name`, `value_field_code`, `pc_page_path`, `mobile_page_path` | 二维码/条码/链接码 body |
| `xiaozhua_parameter_body` | `app_id`, `app_guid`, `name`, `caption` | `data_type`, `data_type_properties`, `description`, `param_group`, `value`, `order_no`, `param_type` | 应用参数 body |
| `xiaozhua_excel_template_body` | `app_id`, `app_guid`, `name`, `caption`, `main_full_name`, `columns` | `is_import`, `is_custom` | 导入导出模板 body |
| `xiaozhua_excel_template_column` | `attribute_full_name`, `display_name` | `data_type` | 导入导出模板列 |

### serial（2）

| 工具 | 必填参数 | 可选参数 | 说明 |
|---|---|---|---|
| `xiaozhua_serial_scheme_body` | `app_id`, `app_guid`, `code`, `name`, `sections` | `contain_flow`, `active`, `reset_rule`, `edit_entity`, `serial_type`, `sort_num`, `org_id`, `entity_full_name`, `source_app_name` | 流水号方案 body |
| `xiaozhua_serial_section` | `size` | `section_type`, `value`, `caption`, `fill_type`, `cut_type`, `fill_char`, `date_type`, `date_pattern`, `show`, `flow`, `increase`, `section_rank`, `serial_current`, `start_value`, `end_value`, `source_app_name` | 流水号段 |

### flow（7）

| 工具 | 必填参数 | 可选参数 | 说明 |
|---|---|---|---|
| `xiaozhua_microflow_create_body` | `name`, `caption`, `application_id`, `data_schema` | `trigger_type` | 标准微流程 create/checkSchema body（SERVICE；自定义微流程=CUSTOM 写 Java 扩展，不在此） |
| `xiaozhua_microflow_node` | `action` | `app`, `structure`, `entity`, `title`, `caption`, `condition_`, `value`, `fetch_type`, `mapping_type`, `mapping`, `delete_type`, `select_param`, `select_method`, `mf_service`, `data_type`, `param_type`, `level`, `for_end`, `nodes`, `output_desc`, `variable_title`, `null_handling` | 单节点构造（11 种 action） |
| `xiaozhua_microflow_gates` | `schema` | `app_name` | G1–G41 静态闸门 |
| `xiaozhua_microflow_capability` | — | `action` | 节点能力矩阵 |
| `xiaozhua_microflow_trigger` | — | `kind`, `node_id`, `job_caption`, `cycle_type`, `rotation_type`, `value`, `day_of_week`, `param_type`, `output`, `caption`, `basic`, `event`, `out_param_name` | 触发器（MANUAL/SCHEDULE/EVENT/MF_EVENT） |
| `xiaozhua_microflow_data_schema` | `name`, `caption`, `trigger`, `nodes` | `mf_type`, `trigger_type`, `end_output`, `input_param`, `description` | 组装 dataSchema |
| `xiaozhua_microflow_publish` 🔑 | `mid`, `app_id`, `data_schema` | `host`, `cookie`, `cdp_port`, `name`, `caption`, `trigger_type`, `group_id` | 发布到 RELEASE |

### rule（2）

| 工具 | 必填参数 | 可选参数 | 说明 |
|---|---|---|---|
| `xiaozhua_entity_rule_body` | `app_id`, `entity_id`, `name` | `caption`, `group_type`, `nodes`, `trigger`, `description`, `state` | 实体规则 body + 作用域校验 |
| `xiaozhua_entity_rule_publish` 🔑 | `dto` | `host`, `cookie`, `cdp_port` | 实体规则 checkSchema + create |

### expression（3）

| 工具 | 必填参数 | 可选参数 | 说明 |
|---|---|---|---|
| `xiaozhua_expression_catalog` | — | `kind`, `group` | 88 函数 / 131 系统变量 |
| `xiaozhua_expression_verify` 🔑 | `tokens`, `context` | `host`, `cookie`, `cdp_port`, `result_type`, `is_multi_select` | 校验+编译表达式 |
| `xiaozhua_expression_filter` 🔑 | `dto_full`, `list_desc`, `entity_model` | `host`, `cookie`, `cdp_port`, `field`, `op`, `const`, `spec`, `title` | FILTER 过滤条件表达式 |

### page（4）

| 工具 | 必填参数 | 可选参数 | 说明 |
|---|---|---|---|
| `xiaozhua_list_page_schema` | `application_id`, `entity_name`, `caption`, `attributes` | `entity_meta` | 列表页 pageSchema 骨架 |
| `xiaozhua_detail_page_schema` | `application_id`, `entity_name`, `caption`, `attributes` | `entity_meta` | 详情页 pageSchema 骨架 |
| `xiaozhua_filter_plan_body` | `app_name`, `app_id`, `page_id`, `grid_suffix`, `driven_entity`, `caption`, `conditions` | — | 过滤方案 body |
| `xiaozhua_custom_page_scaffold` | `page_url`, `app_id` | `title`, `with_fetch` | customPage.tsx 骨架 |

### SPI（1）

| 工具 | 必填参数 | 可选参数 | 说明 |
|---|---|---|---|
| `xiaozhua_spi_catalog` | — | `term`, `category`, `limit` | SPI 扩展点事实目录 |

### microflow（1）

| 工具 | 必填参数 | 可选参数 | 说明 |
|---|---|---|---|
| `xiaozhua_microflow_node_actions` | — | — | 列出 microflow_node 支持的 23 个 action → actionType 映射 |

### reference（3）

| 工具 | 必填参数 | 可选参数 | 说明 |
|---|---|---|---|
| `xiaozhua_signature_search` | — | `query`, `pkg`, `kind`, `limit` | 查全平台类/方法签名（21389 类） |
| `xiaozhua_microflow_service_catalog` | — | `query`, `dep`, `limit` | 标准微流程 CALL_APP_SERVICE 节点可调服务与方法（带依赖 jar） |
| `xiaozhua_ui_component_catalog` | — | `query`, `pkg`, `limit` | 查自定义页面可用前端组件与属性 |

## 凭据边界

🔑 标记的工具**强制要求 `host` + `cookie` 两个必填参数**，不传凭据根本调不起来。
这是「MCP 面默认只读」红线的实现方式 —— 写动作必须由宿主显式授权。

守它的测试：`tests/test_mcp_server.py::test_write_not_exposed`
（断言凡是写类工具，`required` 必须包含 `host` 和 `cookie`）。
