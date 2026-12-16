"""Deployment plan generator — readonly plan data, host executes.

把「建实体 → 建属性 → 触发 RELEASE 构建 → 验证物理表落库」组织成一份可执行的
方案 data。agent 本身不出写（写门 DENIED，见 layer.py 的 write/effective 判定），
宿主（Hermes / Claude Code / Codex）拿这份方案去调真实端点执行。

证据基线（2026-09-24 test2 实测 + 活体 pod 反编译 + RDS 直连，非臆测）：
  - 设计态写面：POST /service/udc/entity（EntityController.create, 网关+设计器 cookie）
  - 属性写面：POST /service/udc/entity/attribute（createAttribute）
  - 构建触发面：POST /service/udc/runtime/deploy-normal（DeployController.deployNormal →
      ApplicationAppService.deployNormal；类级 @RequestMapping("udc/runtime")，
      body 须包成 {"deployDto":{...}}（@MultiRequestBody）；执行体是 boot-starter-sandbox 的
      UdcAppDeployService + PipelineProperties 流水线 + SandboxK8sService）
  - 部署记录：udc_test2.udc_deploy_record（deploy_type=2 即 RELEASE / 0 即 TEST；state=1 成功 / 2 失败）
  - 构建硬门：一致性检测（CdpDataDetectionTask，约 2 分钟），未过则整单失败
  - 物理表：建在应用自身库（如 <app_id>_test2），非 udc_test2

铁律 040402：app_id / 网关 / 凭据 / 枚举值域 一律来自 config 与活体证据引用，
代码不写死机器值。枚举值域是「平台侧受控词表」的实测快照，标注来源，随活体复核。
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any

SCHEMA_ID = "xiaozhua-deployment-plan.v1"

# ---- 平台受控词表（活体实测快照，非发明；随活体复核刷新） ----
# stereotype 值域：从 test2 目标应用 169 个真实实体回读统计（GET /udc/entity/primary/select-by-appid）
STEREO_TYPES = ("archive", "standard", "bill", "archiveTree")

# dataType 值域：从 bill 单据实体 51 个属性回读统计（GET /udc/entity/attribute/select-all-by-entity-id）
DATATYPES = ("ENTITY", "DATETIME", "ENUM", "STRING", "MULTILINESTRING",
             "BOOLEAN", "BIGINTEGER", "INTEGER", "DECIMAL", "DATE", "Serial")

# 构建维度枚举：活体 pod 反编译 DeployParamDto / 三个枚举类（bytecode）
DEPLOY_TYPES = ("TEST", "RELEASE", "ON_ONLINE", "DELTA")          # DeployTypeEnum
PROJECT_TYPES = ("FRONTEND", "BACKEND", "ALL")                    # ProjectTypeEnum
TERMINAL_TYPES = ("ALL", "PC", "MOBILE")                          # TerminalTypeEnum


@dataclass
class DeploymentStep:
    op: str
    method: str
    path: str
    body: Any = None
    verify: str = ""
    note: str = ""
    def to_dict(self): return asdict(self)


@dataclass
class DeploymentPlan:
    schema: str = SCHEMA_ID
    readonly_plan: bool = True
    application_id: str = ""
    entity_name: str = ""
    stereotype: str = "bill"
    steps: list[DeploymentStep] = field(default_factory=list)
    enums: dict[str, list[str]] = field(default_factory=dict)
    evidence: list[dict[str, Any]] = field(default_factory=list)
    unknowns: list[str] = field(default_factory=list)

    def to_dict(self):
        return {"schema": self.schema, "readonly_plan": self.readonly_plan,
                "application_id": self.application_id, "entity_name": self.entity_name,
                "stereotype": self.stereotype,
                "steps": [s.to_dict() for s in self.steps],
                "enums": self.enums, "evidence": self.evidence, "unknowns": self.unknowns}


# 字段名 → 平台 dataType 的保守默认映射（未命中即 UNVERIFIED，不臆造）
_NAME_HINT: tuple[tuple[str, str], ...] = (
    ("date", "DATE"), ("datetime", "DATETIME"), ("time", "DATETIME"),
    ("amount", "DECIMAL"), ("price", "DECIMAL"), ("decimal", "DECIMAL"),
    ("money", "DECIMAL"), ("int", "INTEGER"), ("count", "INTEGER"),
    ("no", "STRING"), ("name", "STRING"), ("status", "ENUM"),
    ("flag", "BOOLEAN"), ("bool", "BOOLEAN"), ("text", "MULTILINESTRING"),
)


def infer_datatype(field_name: str, explicit: str | None = None) -> tuple[str, bool]:
    """返回 (dataType, verified)。explicit 命中平台词表则 verified=True；
    否则按字段名 hint 猜（verified=False，进 unknowns 待宿主确认）。"""
    if explicit:
        up = explicit.upper()
        if up in DATATYPES:
            return up, True
        # explicit 是 java 类型（如 java.math.BigDecimal）→ 保守映射
        # 顺序关键：LocalDateTime 必须先于 LocalDate/Date 判断（都含 "Date" 子串）
        if "LocalDateTime" in explicit:
            return "DATETIME", False
        if "BigDecimal" in explicit:
            return "DECIMAL", True
        if "Date" in explicit:
            return "DATE", False
        return "STRING", False
    low = field_name.lower()
    for hint, dt in _NAME_HINT:
        if hint in low:
            return dt, False
    return "STRING", False


# 字段语义键：只有“平台 AttributeDto 实际接受、且有 LIVE/静态证据”的键才透传；
# 输入提供且命中此白名单才进 body（未命中的一律不进，避免塞平台不认的键 → BOOT_3002/被忽略）。
# 白名单证据（xiaozhua-udc-design-time-build skill，metadata-artifact-apis + 设计态建属性节）：
#   - 建属性 create 最小形态 = appId + entityId + name + caption + dataType（缺 dataType → BOOT_1001）
#   - 多选人员族（LIVE 建后回读 multi_select=1）= dataType:ENTITY + multiSelect:true
#     + relationType:1 + relationEntity:com.seeyon.organization...OrgMember + relationApp:organization
#   - uniqueness 是 Boolean（传字符串报 BOOT_3002）
# 注意：indexSource 属于**索引对象**（udc_index.index_source），不是属性键，已剔除；
#       required/length/defaultValue 无建属性 create 接口的受键证据，不进白名单（宿主要带须先取证）。
_ATTR_SEMANTIC_KEYS: tuple[str, ...] = (
    "multiSelect", "relationType", "relationApp", "relationEntity", "uniqueness",
)


def _attr_body(name: str, caption: str, dt: str, a: dict, app_id: int, entity_id: str) -> dict:
    """attribute body：appId + entityId + name/caption/dataType + 输入实际提供的白名单语义键。

    appId/entityId 必填（缺 → BOOT_1001）；entityId 建实体后才有值，plan 阶段用占位符
    <entity_id>（宿主建实体返回后替换，与 page step 同一约定）。
    未提供的白名单语义键不进 body（不臆造，留给宿主补或进 unknowns）。
    """
    body = {"appId": app_id, "entityId": entity_id, "name": name, "caption": caption, "dataType": dt}
    for key in _ATTR_SEMANTIC_KEYS:
        if key in a and a[key] is not None:
            body[key] = a[key]
    return body


# ------------------------------------------------------------------ 单属性 body
# 建属性端点 POST /service/udc/entity/attribute 收 **单个 AttributeDto 对象**（数组 → BOOT_3002）。
# 必填：appId(数字) + entityId(建实体返回的 data.content) + name + caption + dataType（缺 → BOOT_1001）。
# 依据：core/facts/udc/entity/attribute-create.md §3/§4/§7（R2/R6 LIVE）。
# extra 只放行有 DTO 字段证据的键（components/udc/entity_constraints.py ATTRIBUTE_FIELDS ∪ 72 字段实测清单里
# 建属性可携带的那些，见 core/facts/udc/write-chain/entity-attribute-realmachine-write-chain.md）。
_ATTR_EXTRA_ALLOWED: frozenset[str] = frozenset({
    "columnName", "useSnapshot", "dataI18n", "defaultValue", "defaultValueCaption",
    "defaultValueExpressionDesignData", "defaultValueExpressionRuntimeData",
    "min", "max", "pattern", "patternMessage", "widgetConfig", "sourceType",
    "dataTypeDisplayName", "dataFormat", "relationEntityName", "relationCode",
    "relationCtpEnum", "valueScopeExpression", "searchable", "defaultValueIsChange",
    "enableEncryption", "enableDesensitization", "encryption", "desensitization",
    "auditLog", "hidden", "edit", "permission", "calculate", "expressionDesignData",
    "expressionRuntimeData", "attributeGroup", "attributeGroupId", "inCondition",
})


def build_entity_attribute_body(application_id: Any, entity_id: Any, name: str, caption: str,
                                data_type: str, *, order_no: int | None = None,
                                column_name: str | None = None, not_null: bool | None = None,
                                max_length: int | None = None, min_length: int | None = None,
                                decimal_digits: int | None = None,
                                searchable: bool | None = None,
                                uniqueness: bool | None = None,
                                multi_select: bool | None = None,
                                relation_type: Any = None, relation_app: str | None = None,
                                relation_entity: str | None = None,
                                description: str | None = None,
                                extra: dict[str, Any] | None = None) -> dict[str, Any]:
    """单个实体属性的 create body（**单对象**，直接喂 ``udc_write("udc.entity.attribute.create", …)``）。

    字段对齐 LIVE：``appId``(数字 Long) + ``entityId``(实体 create 返回的 data.content，可为负) +
    ``name`` + ``caption`` + ``dataType``（必填，缺 → BOOT_1001）；可选键只在给了值时才带。

    ★ ``entityId`` 必须是真实 id：占位符 ``<entity_id>`` 直接拒绝（deploy_plan 里那个要去替换）。
    ★ ``column_name`` 不传就由平台按 name 生成；要手工 ``ALTER TABLE`` 加物理列时，请显式传
      ``column_name`` 并在 ALTER 里用同一个列名（否则两边对不上）。物理列的正规路径是 RELEASE 构建。
    ★ ``data_type`` 必须在权威值域内（``components.udc.entity_constraints.ENTITY_DATA_TYPES``），
      本地过 ``validate_attribute`` 校验不过就 raise，不把坏 body 发出去。
    ★ ``name`` 是 Java 标识符，保留字（如 ``orderNo``）会被平台拒 ``UDC_ENTITY_0002``。
    """
    import re
    from components.udc.entity_constraints import (
        ENTITY_DATA_TYPES, validate_attribute,
    )

    nm = str(name or "").strip()
    if not nm:
        raise ValueError("name 不能为空（属性编码，Java 标识符）")
    if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", nm):
        raise ValueError(f"name={nm!r} 不是合法 Java 标识符（字母/下划线开头，只含字母数字下划线）")
    cap = str(caption or "").strip()
    if not cap:
        raise ValueError("caption 不能为空（属性显示名）")
    eid = str(entity_id if entity_id is not None else "").strip()
    if eid in ("", "<entity_id>", "entity_id"):
        raise ValueError(
            "entity_id 必须是实体 create 返回的 data.content（真实 id，可为负）；"
            f"收到 {entity_id!r}——占位符 <entity_id> 请先替换成真实 id")
    dt = str(data_type or "").strip()
    if not dt:
        raise ValueError("data_type 必填（缺 → 平台 BOOT_1001）；值域见 ENTITY_DATA_TYPES")
    if dt.upper() in ENTITY_DATA_TYPES:
        dt = dt.upper()
    elif dt not in ENTITY_DATA_TYPES:
        raise ValueError(f"data_type={dt!r} 不在权威值域（ENTITY_DATA_TYPES）")

    body: dict[str, Any] = {
        "appId": _to_app_id(str(application_id)), "entityId": eid,
        "name": nm, "caption": cap, "dataType": dt,
    }
    values = {"orderNo": order_no, "columnName": column_name, "notNull": not_null,
              "maxLength": max_length, "minLength": min_length, "decimalDigits": decimal_digits,
              "searchable": searchable, "uniqueness": uniqueness, "multiSelect": multi_select,
              "relationType": relation_type, "relationApp": relation_app,
              "relationEntity": relation_entity, "description": description}
    for k, v in values.items():
        if v is not None:
            body[k] = v
    if extra is not None:
        if not isinstance(extra, dict):
            raise ValueError("extra 必须是 dict（键 → 值）")
        bad = sorted(set(extra) - _ATTR_EXTRA_ALLOWED)
        if bad:
            raise ValueError(f"extra 含无 DTO 字段证据的键：{bad}（允许：{sorted(_ATTR_EXTRA_ALLOWED)}）")
        clash = sorted(set(extra) & set(body))
        if clash:
            raise ValueError(f"extra 与已给字段冲突：{clash}")
        body.update(extra)
    errs = validate_attribute(body)
    if errs:
        raise ValueError("属性 body 过不了本地校验：\n  - " + "\n  - ".join(errs))
    return body


def _to_app_id(application_id: str) -> int:
    """app name(如 app9000000000000000001) → 数字 appId(3289082814923688017)。

    LIVE 实测 EntityDto.appId 是数字 Long；设计器/网关用完整 app name。
    取 name 末尾连续数字（app name 以数字 guid 结尾，平台 169 实体回读印证）。
    已是纯数字则原样转 int。
    """
    import re
    m = re.search(r"(\d+)$", str(application_id))
    if not m:
        raise ValueError(
            f"无法从 application_id={application_id!r} 提取数字 appId"
            f"（需以数字串结尾，如 app9000000000000000001；"
            f"纯数字亦可）。请传入含尾数段的 app name 或数字 appId。"
        )
    return int(m.group(1))


def build_deployment_plan(application_id: str, entity_name: str, caption: str,
                          attributes: list[dict], stereotype: str = "bill",
                          deploy_type: str = "RELEASE",
                          project_type: str = "ALL", terminal_type: str = "ALL",
                          hand_written: bool = False) -> dict[str, Any]:
    """生成「建实体+建属性+触发构建+验证」的可执行方案 data（不执行）。

    attributes: [{name, caption, dataType?}]；dataType 缺省时按名推断并进 unknowns。
    hand_written: True = 建「自定义页面」（`handWritten:true` + `pageType:OTHER`），
                  此时不建 LIST/DETAIL；False = 建标品列表页+详情页对。
    所有 path 走网关 service 前缀（铁律：调用方/宿主拼 {gateway_base}{prefix}{path}）。

    ⚠ 2026-11-09 LIVE 实测修正两条（此前契约写错）：
      ① `pageItems[].menuId` **必填** —— 缺了平台不报错但页面检查出 N 个阻断
         （N = 页面数），设计器里表现为「菜单组件」红字。建页前必须先建菜单节点
         （GraphQL `udcFunctionPost`，type=MENU，parentId='0' 为分组），
         用返回的 content 作 menuId。
      ② `page-info/base-info/create` 收**单对象**，数组包装报
         `BOOT_3002 属性的值反序列化为PageDefinitionDto类型时失败`。
         宿主必须逐条 POST（LIST、DETAIL、自定义页各一次），不是一次发数组。
    """
    unknowns: list[str] = []
    if stereotype not in STEREO_TYPES:
        unknowns.append(f"stereotype={stereotype!r} 不在实测值域 {STEREO_TYPES}")

    app_id_num = _to_app_id(application_id)
    # entityId 建实体后才有值，plan 阶段用 <entity_id> 占位（宿主建实体返回后替换，
    # 与 page step 的 <entity_id> 同一约定）
    entity_id_placeholder = "<entity_id>"
    attr_bodies = []
    for a in attributes:
        name = a.get("name")
        if not name:
            unknowns.append("attribute missing name")
            continue
        dt, ok = infer_datatype(name, a.get("dataType"))
        attr_bodies.append(_attr_body(name, a.get("caption", name), dt, a, app_id_num, entity_id_placeholder))
        if not ok:
            unknowns.append(f"attribute {name} dataType={dt} 由名推断（未证实，宿主确认后再建）")

    # ---- 页面 body（2026-11-09 实测修正：单对象逐条 POST + menuId 必填）----
    # 自定义页面（hand_written=True）：只出一个 OTHER 页，handWritten=true；
    # 标品页（False）：LIST + DETAIL 一对。两种都要 pageItems[].menuId。
    _purl = entity_name.lower()
    if hand_written:
        page_bodies = [{
            "appId": app_id_num, "name": _purl + "page", "caption": caption,
            "pageType": "OTHER", "pageUrl": _purl + "page", "curTerminalType": "PC",
            "urlType": "PC", "actionType": "NORMAL",
            "handWritten": True, "masterEntityIds": entity_id_placeholder,
            "pageItems": [{"pageUrl": _purl + "page", "urlType": "PC", "menuName": caption,
                           "menuId": "<menu_id>", "terminalType": "PC",
                           "actionType": "NORMAL", "orderNo": 1}],
        }]
    else:
        page_bodies = [{
            "appId": app_id_num, "caption": f"{caption}列表", "pageType": "LIST",
            "masterEntityIds": entity_id_placeholder, "pageUrl": _purl + "list",
            "curTerminalType": "PC", "urlType": "PC", "actionType": "NORMAL",
            "pageItems": [{"pageUrl": _purl + "list", "urlType": "PC", "menuName": f"{caption}列表",
                           "menuId": "<menu_id>", "terminalType": "PC",
                           "actionType": "NORMAL", "orderNo": 1}],
        }, {
            "appId": app_id_num, "caption": f"{caption}详情", "pageType": "DETAIL",
            "masterEntityIds": entity_id_placeholder, "pageUrl": _purl + "detail",
            "curTerminalType": "PC", "urlType": "PC", "actionType": "NORMAL",
            "pageItems": [{"pageUrl": _purl + "detail", "urlType": "PC", "menuName": f"{caption}详情",
                           "menuId": "<menu_id>", "terminalType": "PC",
                           "actionType": "NORMAL", "orderNo": 1}],
        }]

    # ---- 属性 step body：单属性给单对象（能直接喂 udc_write），多属性才给逐条模板列表 ----
    if len(attr_bodies) == 1:
        attr_step_body = attr_bodies[0]
        attr_step_note = ("body 是单个属性对象（端点收单个 AttributeDto，数组 → BOOT_3002）——"
                          "可直接 udc_write('udc.entity.attribute.create', application_id, body=…)，"
                          "或先用 entity_attribute_body 组装；★entityId 占位符 <entity_id> 必须替换成"
                          "建实体返回的 data.content（真实数字，可为负）")
    else:
        attr_step_body = attr_bodies
        attr_step_note = ("body 是逐条模板列表（%d 条）：端点收单个 AttributeDto，数组整体 POST 报 "
                          "BOOT_3002「Failed to deserialize ... to type AttributeDto」——"
                          "宿主必须逐条循环，每条单独 udc_write('udc.entity.attribute.create', "
                          "application_id, body=<该条>)；★entityId 占位符 <entity_id> 必须替换成建实体"
                          "返回的 data.content；每条带 appId(数字 Long)+entityId+name+caption+dataType；"
                          "dataType 缺报 BOOT_1001；语义键（multiSelect/relationType/relationApp/"
                          "relationEntity/uniqueness）仅输入提供时携带" % len(attr_bodies))
        unknowns.append(
            f"attribute step 含 {len(attr_bodies)} 条：body 是逐条模板列表，必须逐条 "
            "udc_write(operation='udc.entity.attribute.create', body=<单条>)，不可整体 POST")
    if any(b.get("entityId") == entity_id_placeholder for b in attr_bodies):
        unknowns.append("attribute step 的 entityId 还是占位符 <entity_id>：执行前替换成实体 create 返回的 data.content")

    plan = DeploymentPlan(
        application_id=application_id, entity_name=entity_name, stereotype=stereotype,
        steps=[
            DeploymentStep(
                op="udc.entity.create", method="POST", path="/service/udc/entity",
                body={"appId": app_id_num, "name": entity_name, "caption": caption,
                      "stereotype": stereotype, "entityNature": "MAIN",
                      "features": "basic,approve,organization,billBasic,termination,suspend,nullify",
                      "multiplicity": "ONE2MANY", "category": "ENTITY",
                      "parentEntityId": "0", "superior": "0", "validate": True},
                verify="GET /service/udc/entity/{id} → publishState/tableName",
                note="bill 单据族完整形态（features 照已建 bill 实体）；entityNature/stereotype 缺会报 UDC_ENTITY_0010/BOOT_1001；"
                     "★entity_name 不能带 _+数字（如 xzhProbe_155812 报 UDC_ENTITY_0026 The code is illegal），用纯字母数字"),
            DeploymentStep(
                op="udc.entity.attribute.create", method="POST", path="/service/udc/entity/attribute",
                body=attr_step_body,
                verify="GET /service/udc/entity/attribute/select-all-by-entity-id/{entityId}",
                note=attr_step_note),
            DeploymentStep(
                op="udc.page.create", method="POST", path="/service/udc/page-info/base-info/create",
                body=page_bodies,
                verify="GET /service/udc/page-info/select-by-appId/{appId} 回读新页 caption+relationGroupId",
                note="body 是**逐条模板列表**——每个元素单独 POST 一次；数组整体包装报 BOOT_3002 "
                     "「属性的值反序列化为PageDefinitionDto类型时失败」（2026-11-09 实测）。"
                     "必填链 appId/pageType/masterEntityIds/pageUrl/curTerminalType/urlType "
                     "+ pageItems[].{pageUrl,urlType,menuName,menuId,terminalType,actionType=NORMAL}；"
                     "<menu_id> 必须先建菜单节点（GraphQL udcFunctionPost type=MENU）再替换——"
                     "缺 menuId 平台不报错，但页面检查出 N 个阻断（设计器「菜单组件」红字）。"
                     "hand_written=True 时只出一个 pageType=OTHER + handWritten=true 的自定义页。"),
            DeploymentStep(
                op="udc.deploy.normal", method="POST", path="/service/udc/runtime/deploy-normal",
                body={"deployDto": {"appId": app_id_num, "deployType": deploy_type,
                                    "projectType": project_type, "terminalType": terminal_type}},
                verify="RDS udc_test2.udc_deploy_record 最新行（deploy_type=2 state=1）+ 应用库 SHOW TABLES",
                note="触发 sandbox 流水线（UdcAppDeployService）；构建即部署，非实体级 publish(要密码那条)。放在建页之后：页面设计稿随构建发布。"
                     "路径 09-27 LIVE 确诊：类级 @RequestMapping(\"udc/runtime\") + 方法级 deploy-normal，裸 /service/udc/deploy-normal 经 GET 探针=404（无映射）；"
                     "形参注 @MultiRequestBody（非 @RequestBody），body 必须按形参名包成 deployDto，平铺 → EL1007E。"
                     "硬门：一致性检测（CdpDataDetectionTask ~2 分钟），未过则整单 state=2（无部分成功），明细只在 Redis。"
                     "★ 2026-11-09 实测警告：本条 REST + deployType=TEST **返回 BOOT_0000 但不出包**——"
                     "GET /service/udc/sandbox/delta-build-info/{appId} 一直 state=NONE、buildVersion 空，"
                     "新代码永远不生效。要真出包必须走 GraphQL："
                     "POST /service/udc/graphql?udcRuntimeDeployNormalPost，"
                     "variables.params0.deployDto = {projectType:ALL,terminalType:ALL,deployType:RELEASE,"
                     "appId,generateLog:true}（RELEASE 在此语义为「测试发布」，正式上架是 ON_ONLINE）。"
                     "判据只认 pod 内 BOOT-INF/lib/<app>-ext-x.y.z.jar 版本号递增，不看接口 message。"),
        ],
        enums={"stereoTypes": list(STEREO_TYPES), "datatypes": list(DATATYPES),
               "deployTypes": list(DEPLOY_TYPES), "projectTypes": list(PROJECT_TYPES),
               "terminalTypes": list(TERMINAL_TYPES)},
        unknowns=unknowns,
        evidence=[
            {"fact": "stereotype 值域", "level": "OBSERVED_LIVE", "src": "GET /udc/entity/primary/select-by-appid (169 实体)"},
            {"fact": "dataType 值域", "level": "OBSERVED_LIVE", "src": "GET /udc/entity/attribute/select-all-by-entity-id (51 属性)"},
            {"fact": "deploy 枚举/deployNormal 路径", "level": "VERIFIED_STATIC_BYTECODE", "src": "pod javap DeployController/DeployParamDto/DeployTypeEnum"},
            {"fact": "物理表落应用库非 udc_test2", "level": "OBSERVED_LIVE", "src": "RDS SHOW TABLES <app_table> @ <app_id>_test2"},
            {"fact": "RELEASE=deploy_type 2, 构建成功 state 1", "level": "OBSERVED_LIVE", "src": "udc_deploy_record 2026-09-24 15:52 行"},
        ],
    )
    return plan.to_dict()


__all__ = ["DeploymentPlan", "DeploymentStep", "build_deployment_plan", "infer_datatype",
           "build_entity_attribute_body",
           "STEREO_TYPES", "DATATYPES", "DEPLOY_TYPES", "PROJECT_TYPES", "TERMINAL_TYPES", "SCHEMA_ID"]
