# UDC 写契约调用链总表（registry 生成物，勿手改）

生成：`python tools/core/delivery/gen_write_call_chains.py`。每条写契约：operation → 请求（method path + 信封）→ body 构造器 → 回读规格 → 证据状态。

请求公共规则：`udc_write(op, appId, body, env=... | host+cookie | cdp_port, confirm=True)`；GraphQL 契约（path 含 `graphql?<Op>`）的裸业务 body 由 udc_write 自动包 `{query,variables:{params0}}`（已带 query 的原样放行）；回读规格（readback）有则写后自动回读判 VERIFIED/MISMATCH，无则 SKIPPED；两步契约（pre_check）先校验不中不主写。

| operation | 请求 | 请求类型 | body 构造器 | 回读 | 状态 |
|---|---|---|---|---|---|
| `app_common.theme.select_default_brand` | POST `app-common/graphql?appCommonThemeSelectDefaultBrandPost` (GraphQL 自动信封) | body {query(mutation),variables:{params0:{...}}} | — | —（无规格） | DENIED |
| `sandbox.flexible.create_deployment` | POST `sandbox/flexible/create-deployment` | body 未取得（服务缺席） | — | —（无规格） | DENIED |
| `sandbox.flexible.delete_deployment` | POST `sandbox/flexible/delete-deployment` | body 未取得（服务缺席） | — | —（无规格） | DENIED |
| `sandbox.flexible.restart_deployment` | POST `sandbox/flexible/restart-deployment` | body 未取得（服务缺席） | — | —（无规格） | DENIED |
| `setting.attribute_set.create` | POST `/udc/attributeSet` | AttributeSetDto | attribute_set_body | POST 列表 → exists | OBSERVED |
| `setting.attribute_set.delete` | POST `/udc/attributeSet/delete` | body {"id": <Long>}（@MultiRequestBody Long id） | — | POST 列表 → absent | OBSERVED |
| `setting.attribute_set.field.create` | POST `graphql?udcEntityAttributePost` (GraphQL 自动信封) | udcEntityAttributePostInputBody（AttributeDto 全字段） | attribute_set_field_body | POST 列表 → exists | OBSERVED |
| `setting.excel.template.create` | POST `/udc/excel/create-template` | ExcelExportTemplateDto（metadataContent/excelHeadInfo 为 JSON 字符串） | excel_template_body | POST 列表 → exists | OBSERVED |
| `setting.excel.template.delete` | POST `/udc/excel/delete` | body {"id": <Long>} | — | POST 列表 → absent | OBSERVED |
| `setting.qrcode.rule.create` | POST `/udc/qrcode-rule/create` | CtpQrCodeRuleDesignDto | qrcode_body | POST 列表 → exists | OBSERVED |
| `setting.qrcode.rule.delete` | POST `/udc/qrcode-rule/delete` | body {"id": <Long>}（@MultiRequestBody Long id） | — | POST 列表 → absent | OBSERVED |
| `setting.scalability.create` | POST `/udc/scalability-option` | ScalabilityOptionDto | scalability_option_body | GET → exists | OBSERVED |
| `setting.scalability.delete` | POST `graphql?udcScalabilityOptionDeletePost` (GraphQL 自动信封) | udcScalabilityOptionDeletePostInputBody | — | —（无规格） | OBSERVED |
| `setting.scalability.group.create` | POST `graphql?udcScalabilityPost` (GraphQL 自动信封) | udcScalabilityPostInputBody（ScalabilityDto） | scalability_field_body | GET → exists | OBSERVED |
| `setting.scalability.group.delete` | POST `graphql?udcScalabilityDeletePost` (GraphQL 自动信封) | udcScalabilityDeletePostInputBody | — | —（无规格） | OBSERVED |
| `udc.application.detection` | POST `udc/graphql?udcApplicationSearchDetectionPost` (GraphQL 自动信封) | body {body:{appId}} | — | —（无规格） | DENIED |
| `udc.custom_object.create` | POST `graphql?udcDataTransferObjectPost` (GraphQL 自动信封) | udcDataTransferObjectPostInputBody | dto_body | POST 列表 → exists | OBSERVED |
| `udc.custom_object.delete` | POST `graphql?udcDataTransferObjectDeletePost` (GraphQL 自动信封) | udcDataTransferObjectDeletePostInputBody（appId + id） | — | POST 列表 → absent | OBSERVED |
| `udc.custom_object.update` | POST `graphql?udcDataTransferObjectUpdatePost` (GraphQL 自动信封) | udcDataTransferObjectUpdatePostInputBody | — | —（无规格） | OBSERVED |
| `udc.dependency.component_create` | POST `udc/graphql?udcApplicationDependentApplicationCreateBatchPost` (GraphQL 自动信封) | body {params0:[{appId,defaultLastVersion,depAppBasePackage,depAppCapti | — | —（无规格） | DENIED |
| `udc.dependency.create_batch` | POST `udc/graphql?udcApplicationDependentApplicationCreateBatchPost` (GraphQL 自动信封) | body {params0:[{appId,depAppName,depAppCaption,depAppVersion,depAppBas | app_dependency_body | —（无规格） | OBSERVED |
| `udc.dependency.delete_by_id` | POST `udc/graphql?udcApplicationDependentApplicationDeleteByIdPost` (GraphQL 自动信封) | body {params0:{id}} | — | POST 列表 → absent | OBSERVED |
| `udc.dependency.delete_by_ids` | POST `udc/application/dependent-application/delete-by-ids` | body {ids:[<依赖行 id>]} | — | —（无规格） | DENIED |
| `udc.deploy.deploy_normal` | POST `udc/graphql?udcRuntimeDeployNormalPost` (GraphQL 自动信封) | body {params0:{deployDto:{projectType:"ALL",terminalType:"ALL",deployT | app_deploy_body | —（无规格） | DENIED |
| `udc.deploy.normal` | POST `udc/runtime/deploy-normal` | DeployNormalDto(appId+deployType+projectType+terminalType，继承 DeployPar | — | —（无规格） | OBSERVED |
| `udc.entity.attribute.create` | POST `/udc/entity/attribute` | AttributeDto | entity_attribute_body | GET → exists | OBSERVED |
| `udc.entity.attribute.create_batch` | POST `/udc/entity/attribute-batch` | List<AttributeDto> | — | —（无规格） | UNKNOWN |
| `udc.entity.attribute.delete` | POST `/udc/entity/attribute/delete` | attribute_id | — | GET → absent | UNKNOWN |
| `udc.entity.attribute.graphql.delete` | POST `/service/udc/graphql?udcEntityAttributeDeletePost` (GraphQL 自动信封) | GraphQL body.id | — | GET → absent | OBSERVED |
| `udc.entity.attribute.graphql.update` | POST `/service/udc/graphql?udcEntityAttributeUpdatePost` (GraphQL 自动信封) | udcEntityAttributeUpdatePostInputBody | — | —（无规格） | UNVERIFIED |
| `udc.entity.attribute.group_save` | POST `/service/udc/graphql?udcAttributeGroupOperateBatchPost` (GraphQL 自动信封) | variables.params0 为属性组数组，组内 attributeDtoList | — | —（无规格） | OBSERVED |
| `udc.entity.attribute.update` | POST `/udc/entity/attribute/update` | AttributeDto | — | —（无规格） | UNKNOWN |
| `udc.entity.create` | POST `/udc/entity` | com.seeyon.udc.common.dto.EntityDto | — | GET → exists | OBSERVED |
| `udc.entity.delete` | POST `/service/udc/graphql?udcEntityDeletePost` (GraphQL 自动信封) | GraphQL body.id | — | GET → absent | OBSERVED |
| `udc.entity.graphql.create` | POST `/service/udc/graphql?udcEntityPost` (GraphQL 自动信封) | udcEntityPostInputBody | — | —（无规格） | UNVERIFIED |
| `udc.entity.graphql.update` | POST `/service/udc/graphql?udcEntityUpdatePost` (GraphQL 自动信封) | udcEntityUpdatePostInputBody，保留原实体配置并带 id/appId | — | —（无规格） | OBSERVED |
| `udc.entity.rule.publish` | POST `udc/microflow/create` | MicroFlowDto（type=ENTITY_RULE, groupType=1/2/3, state=20, dataSchema=J | entity_rule_body | POST 列表 → exists | OBSERVED |
| `udc.entity.update` | POST `/udc/entity/update` | EntityDto | — | —（无规格） | UNKNOWN |
| `udc.enum.batch_delete` | POST `graphql?udcEnumBatchDeletePost` (GraphQL 自动信封) | udcEnumBatchDeletePostInputBody（ids: [String]） | — | POST 列表 → absent | OBSERVED |
| `udc.enum.category.create` | POST `graphql?udcEnumCategoryPost` (GraphQL 自动信封) | udcEnumCategoryPostInputBody（name 为 i18n JSON 字符串） | enum_category_body | POST 列表 → exists | OBSERVED |
| `udc.enum.category.delete` | POST `graphql?udcEnumCategoryDeletePost` (GraphQL 自动信封) | udcEnumCategoryDeletePostInputBody | — | POST 列表 → absent | OBSERVED |
| `udc.enum.create` | POST `graphql?udcEnumPost` (GraphQL 自动信封) | udcEnumPostInputBody（name=i18n JSON / code=英文编码） | enum_body | POST 列表 → exists | OBSERVED |
| `udc.enum.item.create` | POST `graphql?udcEnumItemPost` (GraphQL 自动信封) | udcEnumItemPostInputBody | enum_item_body | POST 列表 → exists | OBSERVED |
| `udc.event.create` | POST `graphql?udcEventPost` (GraphQL 自动信封) | udcEventPostInputBody：event_body 产物 {appId,caption,name,sourceId,sourc | event_body | POST 列表 → exists | OBSERVED |
| `udc.event.data.create` | POST `graphql?udcEventCreateWithDataPost` (GraphQL 自动信封) | udcEventCreateWithDataPostInputBody：event_data_body 产物 {appId,caption, | event_data_body | POST 列表 → exists | OBSERVED |
| `udc.event.delete` | POST `graphql?udcEventDeletePost` (GraphQL 自动信封) | udcEventDeletePostInputBody {appId, id} | — | POST 列表 → absent | OBSERVED |
| `udc.filter.plan.create` | POST `/service/udc/udc-runtime/filter-plan/create-new` | filter_plan_body 产物 {appName,drivenEntity,caption,sourceId,pageId,page | filter_plan_body | GET → exists | OBSERVED |
| `udc.index.create` | POST `graphql?udcIndexPost` (GraphQL 自动信封) | udcIndexPostInputBody：index_body 产物 {caption,entityId,fieldIds(逗号分隔字符串 | index_body | POST 列表 → exists | OBSERVED |
| `udc.index.delete` | POST `graphql?udcIndexDeletePost` (GraphQL 自动信封) | udcIndexDeletePostInputBody：{appId, id} | — | —（无规格） | OBSERVED |
| `udc.microflow.check_schema` | POST `udc/microflow/checkSchema` | MicroFlowDto（与 create 同 body） | — | —（无规格） | VERIFIED_STATIC_BYTECODE |
| `udc.microflow.create` | POST `udc/microflow/create` | MicroFlowDto（扁平，dataSchema 为 JSON 字符串） | microflow_create_body | GET → exists | VERIFIED_STATIC_BYTECODE |
| `udc.microflow.delete` | POST `udc/microflow/delete` | body {"id": <微流程 id>} | — | GET → absent | OBSERVED |
| `udc.microflow.publish` | POST `/service/udc/microflow/checkSchema/update` | 完整 MicroFlowDto，见现有发布实现 | — | —（无规格） | OBSERVED |
| `udc.microflow.update` | POST `udc/microflow/update` | MicroFlowDto（须从 findById 完整回读后修改） | — | —（无规格） | VERIFIED_STATIC_BYTECODE |
| `udc.option_set.batch_delete` | POST `graphql?udcUdcEnumBatchDeletePost` (GraphQL 自动信封) | udcUdcEnumBatchDeletePostInputBody（ids） | — | POST 列表 → absent | OBSERVED |
| `udc.option_set.category.create` | POST `graphql?udcUdcEnumCategoryPost` (GraphQL 自动信封) | udcUdcEnumCategoryPostInputBody | option_set_category_body | POST 列表 → exists | OBSERVED |
| `udc.option_set.category.delete` | POST `graphql?udcUdcEnumCategoryDeletePost` (GraphQL 自动信封) | udcUdcEnumCategoryDeletePostInputBody | — | POST 列表 → absent | OBSERVED |
| `udc.option_set.create` | POST `graphql?udcUdcEnumPost` (GraphQL 自动信封) | udcUdcEnumPostInputBody | option_set_body | POST 列表 → exists | OBSERVED |
| `udc.option_set.item.create` | POST `graphql?udcUdcEnumItemPost` (GraphQL 自动信封) | udcUdcEnumItemPostInputBody | option_set_item_body | POST 列表 → exists | OBSERVED |
| `udc.page.create` | POST `/service/udc/page-info/base-info/create` | 单个 PageDefinitionDto，含 curTerminalType 和 pageItems | — | —（无规格） | OBSERVED |
| `udc.page.delete` | POST `/service/udc/graphql?udcPageInfoDeletePost` (GraphQL 自动信封) | GraphQL body.id | — | —（无规格） | OBSERVED |
| `udc.page.save_draft` | POST `/service/udc/graphql?udcPageInfoUpdateDrafPost` (GraphQL 自动信封) | variables.body.draftPageSchema 为 JSON 字符串 | — | —（无规格） | OBSERVED |
| `udc.page.update` | POST `/service/udc/graphql?udcPageInfoUpdatePost` (GraphQL 自动信封) | variables.body，含页面 ID、终端及 Schema，字段见证据 | — | —（无规格） | OBSERVED |
| `udc.parameter.create` | POST `graphql?udcCtpParameterDefinitonPost` (GraphQL 自动信封) | udcCtpParameterDefinitonPostInputBody | parameter_body | POST 列表 → exists | OBSERVED |
| `udc.parameter.delete` | POST `graphql?udcCtpParameterDefinitonDeletePost` (GraphQL 自动信封) | udcCtpParameterDefinitonDeletePostInputBody | — | POST 列表 → absent | OBSERVED |
| `udc.parameter.update` | POST `graphql?udcCtpParameterDefinitonUpdatePost` (GraphQL 自动信封) | udcCtpParameterDefinitonUpdatePostInputBody | — | —（无规格） | OBSERVED |
| `udc.refer.config.create` | POST `graphql?udcReferConfigCreateConfigInfoPost` (GraphQL 自动信封) | udcReferConfigCreateConfigInfoPostInputBody：refer_config_body 产物（id 为  | refer_config_body | POST 列表 → exists | OBSERVED |
| `udc.refer.config.delete` | POST `/service/udc/refer-config/delete-by-group-id` | {"groupId": "<参照分组 id>"}（REST 顶层对象） | — | POST 列表 → absent | OBSERVED |
| `udc.refer.config.update` | POST `graphql?udcReferConfigUpdateConfigInfoPost` (GraphQL 自动信封) | udcReferConfigUpdateConfigInfoPostInputBody：refer_config_body 产物（id 非  | refer_config_body | POST 列表 → exists | OBSERVED |
| `udc.serial.create` | POST `graphql?udcSerialSchemeCreatePost` (GraphQL 自动信封) | udcSerialSchemeCreatePostInputBody（SerialSchemeDto） | serial_scheme_body | POST 列表 → exists | OBSERVED |
| `udc.serial.delete` | POST `graphql?udcSerialSchemeDeletePost` (GraphQL 自动信封) | udcSerialSchemeDeletePostInputBody（appId + id） | — | POST 列表 → absent | OBSERVED |

合计写契约 **71** 条；其中带回读规格 **42** 条；带 body 构造器 **26** 条。
