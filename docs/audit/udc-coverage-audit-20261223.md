# UDC 覆盖盘点（2026-12-23，静态仓内证据）

> 口径：本文件只统计**仓内可复现**的登记，不代表平台 API 全量，也不代表真机通过。
> 生成脚本：`scratch/udc_coverage_audit.py` / `scratch/udc_rest_match.py`（本轮运行输出）；仓库 HEAD `6c444a0`。

## 1. 六层口径定义

| 层 | 含义 | 能不能当"接口可用" |
|---|---|---|
| GraphQL catalog | `components/udc/graphql_write_ops.py` 的 op 目录（bundle STATIC 扫描） | ❌ 只有名字/参数形态 |
| 前端 runtime 映射 | `components/udc/frontend_runtime_ops.py` 语义函数→op | ❌ 只是前端调用关系 |
| registry 契约 | `components/platform_operations/registry.py` 受控可执行契约 | ⚠ 能发，但交付状态分 6 档 |
| body builder | 25 个 `*_body` 工具 | ⚠ 能组 body，不等于接口真通 |
| MCP 工具状态 | `docs/delivery/tool-status.json` | ⚠ 工具级状态 |
| 真机闭环 | LIVE 回读/删除证据 | ✅ 唯一可称通过 |

## 2. 汇总

| 指标 | 数量 |
|---|---:|
| GraphQL catalog op | 235（写 121 / 读·校验 114） |
| 前端 runtime 语义函数 / 唯一 op | 145 / 147 |
| runtime 路径数 / 解析数 | 463 / 323 |
| registry 契约总数 | 178 |
| registry 写契约 | 71 |
| 写契约带 readback 规格 | 42（无 readback 29） |
| catalog op 命中 registry | 29 / 235 |
| catalog op 有前端映射 | 112 / 235 |
| catalog op 三层同时命中 | 10 / 235 |
| body builder 工具 | 25（全部绑定了契约，未绑 0） |

registry 状态分布：BLOCKED 1、DENIED 10、OBSERVED 86、UNKNOWN 8、UNVERIFIED 3、VERIFIED_STATIC_BYTECODE 70

## 3. 分模块

| 模块 | catalog | 写 | 读·校验 | 有前端映射 | 有 registry 契约 |
|---|---:|---:|---:|---:|---:|
| entity | 76 | 46 | 30 | 53 | 13 |
| application | 48 | 32 | 16 | 6 | 6 |
| basic-setting | 38 | 21 | 17 | 11 | 9 |
| microflow | 73 | 22 | 51 | 42 | 1 |

结论：microflow 模块 73 个 op 只有 `udc.microflow.create` 一条进 registry；application 48 进 6；entity 76 进 13；basic-setting 38 进 9。**catalog 覆盖不等于小爪能调用。**

## 4. 专题：实体分组 / 属性分组

| op | 模块 | 前端映射 | registry |
|---|---|---|---|
| `udcAttributeGroupEntityGet` | entity | ✅ | ❌ |
| `udcAttributeGroupOperateBatchPost` | entity | ✅ | ✅ udc.entity.attribute.group_save |
| `udcEntityAssociationGroupSerialPost` | entity | ✅ | ❌ |
| `udcEntityAttributeGroupBathUpdatePost` | entity | ✅ | ❌ |
| `udcEntityAttributeGroupCanceGroupPost` | entity | ✅ | ❌ |
| `udcEntityAttributeGroupCreateUpdatePost` | entity | ✅ | ❌ |
| `udcEntityAttributeGroupSearch` | entity | ✅ | ❌ |
| `udcEntityBatchUpdateEntityGroupIdAndOrdernoPost` | entity | ✅ | ❌ |
| `udcEntityGroupBatchDeletePost` | entity | ✅ | ❌ |
| `udcEntityGroupCreatePost` | entity | ✅ | ❌ |
| `udcEntityGroupDeletePost` | entity | ✅ | ❌ |
| `udcEntityGroupSelectByAppidAppGet` | entity | ✅ | ❌ |
| `udcEntityGroupUpdateBatchPost` | entity | ✅ | ❌ |
| `udcEntityGroupUpdatePost` | entity | ✅ | ❌ |

属性分组另有一条 `udc.entity.attribute.group_save`（GraphQL `udcAttributeGroupOperateBatchPost`），属"属性组+字段批量保存"，不是实体分组 CRUD。

## 5. body builder 工具（25）

| 工具 | 绑定契约 | 回读 | 契约状态 |
|---|---|---|---|
| `app_dependency_body` | udc.dependency.create_batch | ❌ | OBSERVED |
| `app_deploy_body` | udc.deploy.deploy_normal | ❌ | DENIED |
| `attribute_set_body` | setting.attribute_set.create | ✅ | OBSERVED |
| `attribute_set_field_body` | setting.attribute_set.field.create | ✅ | OBSERVED |
| `dto_body` | udc.custom_object.create | ✅ | OBSERVED |
| `entity_attribute_body` | udc.entity.attribute.create | ✅ | OBSERVED |
| `entity_rule_body` | udc.entity.rule.publish | ✅ | OBSERVED |
| `enum_body` | udc.enum.create | ✅ | OBSERVED |
| `enum_category_body` | udc.enum.category.create | ✅ | OBSERVED |
| `enum_item_body` | udc.enum.item.create | ✅ | OBSERVED |
| `event_body` | udc.event.create | ✅ | OBSERVED |
| `event_data_body` | udc.event.data.create | ✅ | OBSERVED |
| `excel_template_body` | setting.excel.template.create | ✅ | OBSERVED |
| `filter_plan_body` | udc.filter.plan.create | ✅ | OBSERVED |
| `index_body` | udc.index.create | ✅ | OBSERVED |
| `microflow_create_body` | udc.microflow.create | ✅ | VERIFIED_STATIC_BYTECODE |
| `option_set_body` | udc.option_set.create | ✅ | OBSERVED |
| `option_set_category_body` | udc.option_set.category.create | ✅ | OBSERVED |
| `option_set_item_body` | udc.option_set.item.create | ✅ | OBSERVED |
| `parameter_body` | udc.parameter.create | ✅ | OBSERVED |
| `qrcode_body` | setting.qrcode.rule.create | ✅ | OBSERVED |
| `refer_config_body` | udc.refer.config.create, udc.refer.config.update | ✅ | OBSERVED, OBSERVED |
| `scalability_field_body` | setting.scalability.group.create | ✅ | OBSERVED |
| `scalability_option_body` | setting.scalability.create | ✅ | OBSERVED |
| `serial_scheme_body` | udc.serial.create | ✅ | OBSERVED |

说明：`docs/delivery/tool-status.json` 里 25 个 builder 全为 VERIFIED，那是**工具级**（本地构造 + fake transport 发送路径），`tests/platform_operations/test_builder_output.py::test_every_bound_builder_can_be_sent_through_udc_write` 用 `_PreCheckPF` 假通道，不是 LIVE PASS。

## 6. 写契约缺回读（29）

- `udc.entity.update`（UNKNOWN）
- `udc.entity.attribute.create_batch`（UNKNOWN）
- `udc.entity.attribute.update`（UNKNOWN）
- `udc.deploy.normal`（OBSERVED）
- `udc.microflow.check_schema`（VERIFIED_STATIC_BYTECODE）
- `udc.microflow.update`（VERIFIED_STATIC_BYTECODE）
- `udc.custom_object.update`（OBSERVED）
- `udc.parameter.update`（OBSERVED）
- `setting.scalability.group.delete`（OBSERVED）
- `setting.scalability.delete`（OBSERVED）
- `sandbox.flexible.create_deployment`（DENIED）
- `sandbox.flexible.delete_deployment`（DENIED）
- `sandbox.flexible.restart_deployment`（DENIED）
- `app_common.theme.select_default_brand`（DENIED）
- `udc.dependency.create_batch`（OBSERVED）
- `udc.application.detection`（DENIED）
- `udc.deploy.deploy_normal`（DENIED）
- `udc.dependency.component_create`（DENIED）
- `udc.dependency.delete_by_ids`（DENIED）
- `udc.entity.graphql.create`（UNVERIFIED）
- `udc.entity.graphql.update`（OBSERVED）
- `udc.entity.attribute.group_save`（OBSERVED）
- `udc.entity.attribute.graphql.update`（UNVERIFIED）
- `udc.page.create`（OBSERVED）
- `udc.page.save_draft`（OBSERVED）
- `udc.page.update`（OBSERVED）
- `udc.page.delete`（OBSERVED）
- `udc.microflow.publish`（OBSERVED）
- `udc.index.delete`（OBSERVED）

## 7. catalog 有但 registry 无（206，按模块）

**entity（63）**：`udcAttributeGroupEntityGet`、`udcAttributeSetDeletePost`、`udcAttributeSetPost`、`udcAttributeSetSearchTermPost`、`udcAttributeSetSelectByAppidPost`、`udcAttributeSetSelectByNameAttributesPost`、`udcAttributeSetUpdatePost`、`udcDataFlowListEventEntityPost`、`udcDataFlowListEventsPost`、`udcEntityAssociationEntityAppGet`、`udcEntityAssociationGroupSerialPost`、`udcEntityAssociationSerialPost`、`udcEntityAttributeBatchDeletePost`、`udcEntityAttributeBatchUpdatePost`、`udcEntityAttributeGet`、`udcEntityAttributeGroupBathUpdatePost`、`udcEntityAttributeGroupCanceGroupPost`、`udcEntityAttributeGroupCreateUpdatePost`、`udcEntityAttributeGroupSearch`、`udcEntityAttributePresetAttributeCapacityAllAppGet`、`udcEntityAttributeSelectByPrimaryGet`、`udcEntityAttributeSelectParentEnumAttrsPost`、`udcEntityAttributeTransferPost`、`udcEntityBatchDeletePost`、`udcEntityBatchUpdateEntityGroupIdAndOrdernoPost`、`udcEntityConstraintEntityPost`、`udcEntityEntityCopyPost`、`udcEntityGet`、`udcEntityGroupBatchDeletePost`、`udcEntityGroupCreatePost`、`udcEntityGroupDeletePost`、`udcEntityGroupSelectByAppidAppGet`、`udcEntityGroupUpdateBatchPost`、`udcEntityGroupUpdatePost`、`udcEntityPrimarySelectByAppidAppGet`、`udcEntityPrimarySelectRootGet`、`udcEntitySelectAllByAppidAppGet`、`udcEntitySelectAllByEntityIdGet`、`udcEntitySelectEventDataByEntityIdGet`、`udcEntitySelectMasterEntityCountAppGet`、`udcEntityStereoEntityAppGet`、`udcEntityUpdateExtensionLinkagePost`、`udcEventDeleteBatchPost`、`udcEventGet`、`udcEventListPost`、`udcEventSearchTermPost`、`udcEventSelectWithDataGet`、`udcEventUpdatePost`、`udcEventUpdateWithDataPost`、`udcFunctionUpdateFunctionReferPost`、`udcIndexAttributeEntityGet`、`udcIndexDeleteBatchPost`、`udcIndexEntityListPost`、`udcIndexUpdatePost`、`udcMetaDataMergeReferPost`、`udcMetaDataReferAndAppPost`、`udcMicroflowFilterEventPost`、`udcMicroflowRefactorResolveNodesReferenceRelationshipsPost`、`udcMicroflowSearchEventListPost`、`udcReferConfigCreateOrUpdatePost`、`udcReferConfigDeleteByGroupIdPost`、`udcReferConfigGroupListPost`、`udcReferConfigListPost`

**application（42）**：`udcApplicationAppFeatureAppGet`、`udcApplicationAppVersionAppGuidPost`、`udcApplicationCopyGet`、`udcApplicationCopyPost`、`udcApplicationCreateFromTemplatePost`、`udcApplicationDeleteByGuidPost`、`udcApplicationDeletePost`、`udcApplicationDependentApplicationVersionUpdateBatchPost`、`udcApplicationDependentApplicationVersionUpdatePost`、`udcApplicationDetailGet`、`udcApplicationDoDetectionPost`、`udcApplicationDoDetectionStatePost`、`udcApplicationFeatureAppTypeGet`、`udcApplicationFetchLastVersionMetadataPost`、`udcApplicationGet`、`udcApplicationImportNewPost`、`udcApplicationImportOtherAppZipPost`、`udcApplicationIsLastVersionAppGet`、`udcApplicationMultiVersionPost`、`udcApplicationPost`、`udcApplicationRenewalAppEditingTimeGet`、`udcApplicationSaveAsPost`、`udcApplicationSaveNormalNewDesignPost`、`udcApplicationSchemaDownloadIdPost`、`udcApplicationSearchNewWithVersionListPost`、`udcApplicationSearchPageByGuidPost`、`udcApplicationSearchTemplatePost`、`udcApplicationTransferParamPost`、`udcApplicationUpdatePost`、`udcDeploymentAppOnlineNewPost`、`udcDeploymentLatestTestInfoPost`、`udcSandboxAppCleanRestartByAppPost`、`udcSandboxAppStartByAppPost`、`udcSandboxBatchCleanStopPost`、`udcSandboxBatchStopPost`、`udcSandboxClearDataPost`、`udcSandboxClientSandboxLogUrlPost`、`udcSandboxRestartPost`、`udcSandboxSandboxAppsByConditionPost`、`udcSandboxSelectAppGet`、`udcSandboxSelectRolesPost`、`udcSandboxStopPost`

**basic-setting（29）**：`udcDataTransferObjectCreateDtoPost`、`udcDataTransferObjectCreateDtoWithAttrsPost`、`udcDataTransferObjectDeleteDtoWithAttrsPost`、`udcDataTransferObjectGet`、`udcDataTransferObjectSearchByMicroFlowIdMicroFlowGet`、`udcDataTransferObjectSearchBySourceIdSourceGet`、`udcDataTransferObjectSearchListPost`、`udcDataTransferObjectSearchMicroFlowCustomDtoAppGet`、`udcDataTransferObjectSelectDtoGet`、`udcDataTransferObjectSelectDtoWithAttrsGet`、`udcDataTransferObjectUpdateDtoPost`、`udcDataTransferObjectUpdateDtoWithAttrsPost`、`udcExpressionSchemaPost`、`udcScalabilityBatchDeletePost`、`udcScalabilityOptionDataTypeAppGet`、`udcScalabilityOptionPost`、`udcScalabilityOptionSelectByAppidTreeAppGet`、`udcScalabilityOptionSelectByAppidWithDetailAppGet`、`udcScalabilityOptionUpdatePost`、`udcScalabilityUpdatePost`、`udcSerialSchemeSearchNoPagePost`、`udcUdcEnumCategoryUpdatePost`、`udcUdcEnumDeletePost`、`udcUdcEnumItemGet`、`udcUdcEnumItemListPost`、`udcUdcEnumItemOperateBatchPost`、`udcUdcEnumItemSearch`、`udcUdcEnumSearch`、`udcUdcEnumUpdatePost`

**microflow（72）**：`udcConditionCheckPost`、`udcEnumItemGet`、`udcMetaDataSearchAvailableUpgradeAppGet`、`udcMetaDataSelectAggregationEntityEntityGet`、`udcMetaDataSelectAggregationEntityPost`、`udcMetaDataSelectAppByIdPost`、`udcMetaDataSelectCtpEnumAppGet`、`udcMetaDataSelectCtpEnumByApp1Post`、`udcMetaDataSelectCustomReferPageGet`、`udcMetaDataSelectEntityByAppIdAppGet`、`udcMetaDataSelectEntityByAppNameAppNameGet`、`udcMetaDataSelectEntityPost`、`udcMetaDataSelectJavaEnumByAppPost`、`udcMetaDataSelectJavaEnumItemPost`、`udcMetaDataSelectPageInfoListPost`、`udcMetaDataSelectPagePost`、`udcMicroflowBatchFindAggDtoPost`、`udcMicroflowBatchFindJavaEnumPost`、`udcMicroflowBatchMovePost`、`udcMicroflowCheckDtoMetadataExistPost`、`udcMicroflowCheckMicroFlowCaptionPost`、`udcMicroflowCheckSchemaUpdatePost`、`udcMicroflowCopy`、`udcMicroflowCopyBySourceIdPost`、`udcMicroflowCopyPageRuleBoundControlPost`、`udcMicroflowCreateMessagePost`、`udcMicroflowCreatePost`、`udcMicroflowDeletePost`、`udcMicroflowDisableNodePost`、`udcMicroflowFilterMqPost`、`udcMicroflowFilterNotVirtualPost`、`udcMicroflowFindByIdGet`、`udcMicroflowFindCallInfoDownstreamPost`、`udcMicroflowFindCallInfoUpstreamPost`、`udcMicroflowFindCustomDtoPost`、`udcMicroflowFindDataSystemPost`、`udcMicroflowFindDtoByEntityPost`、`udcMicroflowFindFullAggDtoPost`、`udcMicroflowFindNodesGet`、`udcMicroflowMessageDtoDeletePost`、`udcMicroflowRecoverPost`、`udcMicroflowRefactorRefactoredPost`、`udcMicroflowSearch`、`udcMicroflowSearchAppServiceByAppNamePost`、`udcMicroflowSearchAppServiceByNamePost`、`udcMicroflowSearchAppServicePost`、`udcMicroflowSearchAppsPost`、`udcMicroflowSearchEntityRulePost`、`udcMicroflowSearchEnumByAppNamePost`、`udcMicroflowSearchMessageDtoPost`、`udcMicroflowSearchMethodByNamePost`、`udcMicroflowSearchMicroFlowEventAppGet`、`udcMicroflowSearchMicroFlowMessageAppGet`、`udcMicroflowSearchNonEntityDtoPost`、`udcMicroflowSearchRestExcludeBootPost`、`udcMicroflowSearchSendMqListPost`、`udcMicroflowSearchTreeEntityPost`、`udcMicroflowSelectMessageGet`、`udcMicroflowServiceCommonInputListPost`、`udcMicroflowServiceDetailsDynamicPost`、`udcMicroflowServiceDetailsGet`、`udcMicroflowServiceFrontendListPost`、`udcMicroflowServiceListPost`、`udcMicroflowServiceListSubMfPost`、`udcMicroflowTreeEntityDtoPost`、`udcMicroflowUpdateMessagePost`、`udcMicroflowUpdateOrderNoAndGroupPost`、`udcMicroflowUpdatePost`、`udcUdcRuntimeFilterPlanBatchDeletePost`、`udcUdcRuntimeFilterPlanDeletePost`、`udcUdcRuntimeFilterPlanPost`、`udcUdcRuntimeFilterPlanUpdatePost`

## 8. REST 路由 vs registry

- `ROUTES-udc.md` 路由行：660（GET 184 / POST 476）
- registry 里非 GraphQL 契约：120
- 能按「路径后缀+方法」对上的路由行：37（匹配是启发式，占位符/变量路径可能漏配）

## 9. 本轮未做

- 没有对 test2 执行任何写操作；没有重放附件里的建组脚本。
- 没核 REST 每条路由的真实 DTO（路由行只有 Controller/路径/方法/方法名）。
- 没把 MCP 进程 `XIAOZHUA_ALLOW_NETWORK` 打开验证写通道。
- 真机闭环数只能引用既有证据文档，本文件不复述未复核的历史数字。

## 10. 前端 runtime 对照（2026-12-23 追加）

数据源：`docs/audit/udc-semantics/frontend-runtime-fn-ops.json`（RUNTIME，Node 执行 webpack 真函数拦截）。

| 指标 | 数量 |
|---|---:|
| runtime 唯一 op（含非 UDC） | 322 |
| runtime 里 UDC 域 op（udc/appCommon/sandbox/cdp 前缀） | 304 |
| UDC 域 runtime op ∩ catalog | 169 |
| **UDC 域 runtime op 未进 catalog** | **135** |
| catalog 有、runtime 未见 | 66 |
| SEMANTIC_FN_OPS 语义映射覆盖 op | 147（runtime 的 322 里还有 175 无语义函数名） |
| runtime op ∩ registry 契约 | 18 |

注意：runtime 抽取有噪声，如 `example`、`nctionSelectFunctionTreePost`，统计已按前缀粗筛；含 udc/appCommon/sandbox/cdp 前缀共 304 条，仍可能混入非 UDC 页面 op。

### 10.1 前端在调、catalog 没有的 UDC op（按前缀族）

- **udcPage**（30）：`udcPageAdminV1DeleteGet`、`udcPageComponentAnalysisPackageGet`、`udcPageComponentRefreshGet`、`udcPageComponentSelectAllListByConditionsPost`、`udcPageComponentSelectByGet`、`udcPageComponentUpdatePost`、`udcPageComponentUploadGet`、`udcPageInfoBaseInfoUpdateNamePost`、`udcPageInfoDetailGet`、`udcPageInfoFunctionBaseInfoCreatePost`、`udcPageInfoParamsPageGet`、`udcPageInfoRecoverPost`、`udcPageInfoRelationInfoRelationGroupIdPost`、`udcPageInfoSearchNoPagePost`、`udcPageInfoSelectListByConditionsPost`、`udcPageLayoutRecoverPost`、`udcPageTemplateCheckNamePost`、`udcPageTemplateClassCreatePost`、`udcPageTemplateClassDeletePost`、`udcPageTemplateClassSelectTreeCategoryGet`、`udcPageTemplateClassUpdatePost`、`udcPageTemplateCreateOrUpdatePost`、`udcPageTemplateDeleteByIdsPost`、`udcPageTemplatePublishPost`、`udcPageTemplatePublishedCreateOrUpdatePost`、`udcPageTemplatePublishedDeleteByIdsPost`、`udcPageTemplatePublishedSearch`、`udcPageTemplatePublishedSearchNoPagePost`、`udcPageTemplateSaveAsPost`、`udcPageTemplateSearchNoPagePost`
- **udcSandbox**（16）：`udcSandboxAppCheckAlertPost`、`udcSandboxClientCheckAllStatusGet`、`udcSandboxClientCheckAllTaskGet`、`udcSandboxClientCreateGet`、`udcSandboxClientDeleteGet`、`udcSandboxClientRestartGet`、`udcSandboxClientSearch`、`udcSandboxResourcesGet`、`udcSandboxSystemConfigGetAppLimitGet`、`udcSandboxSystemConfigGetGet`、`udcSandboxSystemConfigUpdatePost`、`udcSandboxTenantConfigConfigAllTenantGet`、`udcSandboxTenantConfigCreatePost`、`udcSandboxTenantConfigDeleteGet`、`udcSandboxTenantConfigSearch`、`udcSandboxTenantConfigUpdatePost`
- **udcFunction**（13）：`udcFunctionBatchDeletePost`、`udcFunctionCopyPost`、`udcFunctionCreateFunctionReferPost`、`udcFunctionDefaultPagePost`、`udcFunctionDeletePost`、`udcFunctionDeleteReferPagePost`、`udcFunctionGet`、`udcFunctionPageInParamsReferGet`、`udcFunctionPost`、`udcFunctionSelectFunctionTreePost`、`udcFunctionSortPost`、`udcFunctionUpdateNameFunctionReferPost`、`udcFunctionUpdatePost`
- **udcData**（10）：`udcDataFlowDeleteContentPost`、`udcDataFlowEntityNotExistIdsPost`、`udcDataFlowListApplicationAppGet`、`udcDataFlowListEntityPost`、`udcDataFlowListManuallyMappingPost`、`udcDataFlowMappingGet`、`udcDataFlowMappingInitDataPost`、`udcDataFlowMappingUpdatePost`、`udcDataTypeDataTypesByAppIdAppGet`、`udcDataTypeSelectByParamsPost`
- **udcMessage**（8）：`udcMessageCategoryCreatePost`、`udcMessageCategoryDeletePost`、`udcMessageCategoryListPost`、`udcMessageCategoryUpdatePost`、`udcMessageLinkCreatePost`、`udcMessageLinkDeletePost`、`udcMessageLinkListPost`、`udcMessageLinkUpdatePost`
- **udcForm**（7）：`udcFormUpgradeDeployDeletePost`、`udcFormUpgradeDeployExportRecordPost`、`udcFormUpgradeDeployListInfoPost`、`udcFormUpgradeDeployListRecordPost`、`udcFormUpgradeDeployNodeLastUpgradeResultGet`、`udcFormUpgradeDeployOneClickUpgradePost`、`udcFormUpgradeDeploySilentUpdatePost`
- **udcDeduction**（6）：`udcDeductionEntityNotExistIdsPost`、`udcDeductionMapDeleteContentPost`、`udcDeductionMapDeletePost`、`udcDeductionMapGet`、`udcDeductionRuleCountPost`、`udcDeductionRuleDeletePost`
- **udcMicro**（6）：`udcMicroFlowGroupBatchMovePost`、`udcMicroFlowGroupCreatePost`、`udcMicroFlowGroupDeleteBatchPost`、`udcMicroFlowGroupDeletePost`、`udcMicroFlowGroupSelectByTypePost`、`udcMicroFlowGroupUpdatePost`
- **udcPortlet**（6）：`udcPortletCreatePortletPost`、`udcPortletCreatePost`、`udcPortletDeleteIdPost`、`udcPortletSortPost`、`udcPortletUpdatePortletPost`、`udcPortletUpdatePost`
- **udcRuntime**（5）：`udcRuntimeAuthAccessUrlPost`、`udcRuntimeDeployFormPost`、`udcRuntimeDeployNormalPost`、`udcRuntimeDeployPost`、`udcRuntimeUpgradeHostAppNameListPost`
- **udcPortal**（4）：`udcPortalPortalSpaceCreatePost`、`udcPortalPortalSpaceDeletePost`、`udcPortalPortalSpaceSpaceSaveCopyPost`、`udcPortalPortalSpaceUpdatePost`
- **udcOperation**（3）：`udcOperationLogElementIsExistPost`、`udcOperationLogGet`、`udcOperationLogSearchStorageKeyPost`
- **udcApplication**（2）：`udcApplicationVersionPlatformGet`、`udcApplicationVersionPlatformServiceGet`
- **udcMeta**（2）：`udcMetaDataSelectAppListGet`、`udcMetaDataSelectPageLayoutPost`
- **udcMulti**（2）：`udcMultiEditLockPost`、`udcMultiEditUnlockPost`
- **appCommonSyste**（1）：`appCommonSystemConfigSystemConfigGet`
- **appCommonTheme**（1）：`appCommonThemeSelectDefaultBrandPost`
- **cdpDataUdcPort**（1）：`cdpDataUdcPortletReportAppListPost`
- **udcAffair**（1）：`udcAffairListPost`
- **udcAttachment**（1）：`udcAttachmentTemplateCreateBatchPost`

### 10.2 结论

- **不全面**：catalog 只覆盖前端实际调用 UDC op 的 169/304；有 135 个 op 前端在调但 catalog 没收。
- **不正确/不完整**：catalog 有 66 个 op 在 runtime 里没出现（可能来自静态 bundle 扫描或另一约定），未经调用验证；25 个 builder 只对应 121 个写 op 中的一小部分。
- registry 覆盖更低：catalog ∩ registry 29，runtime ∩ registry 18。


## 11. 2026-12-23 补录（RUNTIME_OPS）

- 从 `frontend-extraction.json` 的 `store_registry` 与 `FRONTEND-CHUNK-INVENTORY.md` 补录 **58** 个 runtime-only op 进 `graphql_write_ops.RUNTIME_OPS`
  （`paramsType`/`paramsKey` 逐字取 store_registry，未臆造；证据级 RUNTIME）。
- 其余 **77** 个 runtime-only op 参数形态未拿到（前端 page chunk 已不在本机，需重取 158 chunk），登记在 `RUNTIME_OPS_PENDING`，未进 catalog。
- 补录后：catalog 293（STATIC 235 + RUNTIME 58，其中 7 条零入参/BARE），catalog∩runtime 227，仍只 runtime 的 77；catalog 有 runtime 无的 66。
- 覆盖矩阵同步重算：`docs/audit/udc-coverage-matrix-20261223.json`（schema v2，带 `evidence` 列）。
