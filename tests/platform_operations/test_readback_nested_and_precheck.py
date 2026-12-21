"""回读引擎第二批：列表值占位符 / 嵌套 list_path / 两步契约前置校验（pre_check）。

来源：真机样本 customer-evidence:udc-readback-samples-20261216.md §3/§11/§12（2026-12-16）。
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
sys.path.insert(0, str(ROOT))

from components.platform_operations.models import OperationStatus, UdcOperationContract  # noqa: E402
from components.platform_operations.registry import UdcOperationRegistry  # noqa: E402
from components.platform_operations.verify import run_readback  # noqa: E402
from xiaozhua_host_bootstrap import bootstrap  # noqa: E402


def _contract(readback):
    return UdcOperationContract("x", "POST", "/x", "T", "R", OperationStatus.OBSERVED, True,
                                readback=readback)


def _gql(content):
    return {"traceId": "t", "data": {"data0": {"code": "BOOT_0000", "status": 0,
                                               "data": {"content": content}}}}


APP = "900"


def _run(spec, *, content=None, items=None, request=None, app="900"):
    return run_readback(_contract(spec), response_body=_gql(content),
                        request_body=request or {}, fetch=None,
                        post=lambda p, b: _gql(items if items is not None else []),
                        application_id=app)


# ---------------------------------------------------------------- 列表值占位符
IDS_ABSENT = {
    "method": "POST", "path": "/service/udc/graphql?udcEnumSearchNoPagePost",
    "body": {"query": "q", "variables": {"params0": {"params": {"appId": "$app_id"}}}},
    "match": {"field": "id", "from": "response", "value": "$request.ids"},
    "expect": "absent",
}


def test_list_placeholder_any_hit_means_present():
    spec = dict(IDS_ABSENT, expect="exists")
    got = _run(spec, items=[{"id": "-1"}, {"id": "-2"}],
               request={"variables": {"params0": {"ids": ["-2", "-3"]}}})
    assert got["status"] == "VERIFIED" and got["present"] is True
    assert got["match"] == {"field": "id", "value": ["-2", "-3"]}


def test_list_placeholder_absent_verified_when_none_left():
    got = _run(IDS_ABSENT, items=[{"id": "-9"}],
               request={"variables": {"params0": {"ids": ["-2", "-3"]}}})
    assert got["status"] == "VERIFIED" and got["present"] is False


def test_list_placeholder_absent_mismatch_when_one_left():
    got = _run(IDS_ABSENT, items=[{"id": "-9"}, {"id": "-3"}],
               request={"variables": {"params0": {"ids": ["-2", "-3"]}}})
    assert got["status"] == "MISMATCH" and got["present"] is True


def test_empty_list_placeholder_is_skipped_not_passed():
    got = _run(IDS_ABSENT, items=[{"id": "-9"}],
               request={"variables": {"params0": {"ids": []}}})
    assert got["status"] == "SKIPPED"


# ---------------------------------------------------------------- 嵌套 list_path
TREE_SPEC = {
    "method": "POST",
    "path": "/service/udc/graphql?udcUdcEnumCategorySelectCategoryAndEnumPost",
    "body": {"query": "q", "variables": {"params0": {"appId": "$app_id"}}},
    "list_path": "categories[].enums",
    "match": [{"field": "id", "from": "response", "value": "$content"},
              {"field": "caption", "from": "request", "value": "$request.caption"}],
    "expect": "exists",
}


def _tree(ids_captions, extra_category=True):
    enums = [{"id": i, "caption": c} for i, c in ids_captions]
    cats = [{"id": "cat1", "enums": enums}]
    if extra_category:
        cats.append({"id": "cat2", "enums": []})
    return {"validate": True, "categories": cats, "enums": None}


def test_list_path_nested_hit_is_verified():
    got = _run(TREE_SPEC, content="5398792897171711731",
               items=_tree([("5398792897171711731", "选项集A"), ("x", "别的")]),
               request={"variables": {"params0": {"caption": "选项集A"}}})
    assert got["status"] == "VERIFIED" and got["list_len"] == 2


def test_list_path_nested_caption_mismatch_is_mismatch():
    got = _run(TREE_SPEC, content="5398792897171711731",
               items=_tree([("5398792897171711731", "别的")]),
               request={"variables": {"params0": {"caption": "选项集A"}}})
    assert got["status"] == "MISMATCH"


def test_list_path_absent_after_delete_verified():
    spec = dict(TREE_SPEC, expect="absent", match={"field": "id", "from": "response",
                                                   "value": "$content"})
    got = _run(spec, content="5398792897171711731", items=_tree([]))
    assert got["status"] == "VERIFIED"


def test_list_path_missing_key_is_failed_not_false_pass():
    """路径首段不存在 → FAILED（否则 expect:absent 会假通过）。"""
    spec = dict(TREE_SPEC, expect="absent", match={"field": "id", "from": "response",
                                                   "value": "$content"})
    got = _run(spec, content="1", items={"nope": []})
    assert got["status"] == "FAILED" and "list_path" in got["reason"]


def test_list_path_needs_object_content():
    # content 是列表而不是对象（嵌套读面形状变了）→ FAILED，不能退化成空列表（否则 absent 假通过）
    spec = dict(TREE_SPEC, expect="absent", match={"field": "id", "from": "response",
                                                   "value": "$content"})
    got = _run(spec, content="1", items=[{"id": "1"}])
    assert got["status"] == "FAILED" and "对象" in got["reason"]
    # content 缺失（响应里没有 content）→ 同样 FAILED，不许当成空列表
    got2 = run_readback(_contract(dict(TREE_SPEC, expect="absent",
                                       match={"field": "id", "from": "response", "value": "$content"})),
                        response_body=_gql("1"), request_body={}, fetch=None,
                        post=lambda p, b: {"traceId": "t", "data": {"data0": {"code": "BOOT_0000"}}},
                        application_id="900")
    assert got2["status"] == "FAILED"


# ---------------------------------------------------------------- registry 登记
def test_registry_specs_for_enum_item_enum_delete_and_option_set():
    reg = UdcOperationRegistry.default().all()
    item = reg["udc.enum.item.create"].readback
    assert item["path"].endswith("udcEnumItemSearchNoPagePost")
    assert item["body"]["variables"]["params0"]["params"]["enumId"] == "$request.enumId"
    assert [c["field"] for c in item["match"]] == ["id", "itemValue"]

    dele = reg["udc.enum.batch_delete"].readback
    assert dele["expect"] == "absent" and dele["match"]["value"] == "$request.ids"

    opt = reg["udc.option_set.create"].readback
    assert opt["list_path"] == "categories[].enums"
    assert opt["body"]["variables"]["params0"] == {"appId": "$app_id"}
    assert [c["field"] for c in opt["match"]] == ["id", "caption"]


def test_registry_option_set_spec_runs_against_sample_shape():
    reg = UdcOperationRegistry.default().all()
    got = run_readback(reg["udc.option_set.create"], response_body=_gql("5398792897171711731"),
                       request_body={"query": "m", "variables": {"params0": {"caption": "选项集A"}}},
                       fetch=None,
                       post=lambda p, b: _gql(_tree([("5398792897171711731", "选项集A")])),
                       application_id=APP)
    assert got["status"] == "VERIFIED" and got["list_len"] == 1


# ---------------------------------------------------------------- 两步契约 pre_check
def test_entity_rule_publish_contract_has_pre_check():
    c = UdcOperationRegistry.default().get("udc.entity.rule.publish")
    assert c.pre_check == {"path": "udc/microflow/checkSchema",
                           "require": {"check": True, "errors": 0}}
    assert c.write is True and c.body_builder == "entity_rule_body", \
        "两步契约绑 raw 构造器（pre_check 负责先 checkSchema）"
    assert c.builder_output == "raw"


class _PF:
    def __init__(self, check):
        _PF.check = check
        _PF.sent = []

    def post(self, path, body, **kw):
        _PF.sent.append(path)
        if path.endswith("/microflow/checkSchema"):
            return {"status": 200, "json": {"code": "BOOT_0000", "status": 0,
                                            "data": {"content": dict(_PF.check)}}}
        return {"status": 200, "json": {"code": "BOOT_0000", "status": 0,
                                        "data": {"content": "1026598281682062368"}}}

    def get(self, path, **kw):
        return {"status": 200, "json": {"code": "BOOT_0000", "status": 0,
                                        "data": {"content": {"id": "1026598281682062368"}}}}

    def close(self):
        pass


@pytest.fixture
def rule_dto():
    return {"appId": "900", "name": "r1", "type": "ENTITY_RULE",
            "dataSchema": "{}", "state": 20}


def test_precheck_fail_blocks_main_write(monkeypatch, rule_dto):
    import components.transport.page_fetch as pf_mod
    monkeypatch.setattr(pf_mod, "PageFetch", lambda port=0: _PF({"check": False, "errors": 1}))
    caps = bootstrap(allow_network=False, credential_file=None)
    got = caps["udc_write"]("udc.entity.rule.publish", "900", rule_dto, cdp_port=9999, confirm=True)
    assert got["status"] == "CHECK_FAILED", got
    assert got["stage"] == "pre_check" and got["check"] == {"check": False, "errors": 1}
    assert "未执行主写" in got["note"]
    assert all("checkSchema" in p for p in _PF.sent), "校验失败后不许发 create"


def test_precheck_pass_then_main_write(monkeypatch, rule_dto):
    import components.transport.page_fetch as pf_mod
    monkeypatch.setattr(pf_mod, "PageFetch", lambda port=0: _PF({"check": True, "errors": 0}))
    caps = bootstrap(allow_network=False, credential_file=None)
    got = caps["udc_write"]("udc.entity.rule.publish", "900", rule_dto, cdp_port=9999, confirm=True)
    assert got["status"] == "LIVE_ATTEMPTED", got
    assert got["path"] == "/service/udc/microflow/create"
    assert _PF.sent[0].endswith("/microflow/checkSchema")
    assert _PF.sent[1].endswith("/microflow/create")
    # 规则回读目前没有登记 readback 规格 → 如实 SKIPPED（不冒充 VERIFIED）
    assert got["verification"]["status"] == "SKIPPED"


class _Exec:
    last = None

    def __init__(self, *a, **k):
        _Exec.last = self
        self.posts = []
        self.read_post_calls = []

    def read_post(self, path, body):
        self.read_post_calls.append(path)
        return {"code": "BOOT_0000", "status": 0, "data": {"content": {"check": True, "errors": 0}}}

    def read(self, path):
        return {"code": "BOOT_0000", "status": 0, "data": {"content": {"id": "1026"}}}

    def execute(self, operation, path, payload, *, application_id=None):
        self.posts.append(path)
        ev = type("Ev", (), {})()
        ev.ok = True
        ev.response_body = {"code": "BOOT_0000", "status": 0, "data": {"content": "1026"}}
        ev.readback = None
        ev.readback_ok = None
        ev.to_dict = lambda: {"ok": True}
        return ev


def test_precheck_runs_on_executor_channel_too(monkeypatch, rule_dto):
    import components.platform_operations.write_executor as we_mod
    monkeypatch.setattr(we_mod, "WriteExecutor", _Exec)
    caps = bootstrap(allow_network=False, credential_file=None)
    got = caps["udc_write"]("udc.entity.rule.publish", "900", rule_dto,
                            host="http://example.invalid", cookie="SY_ACCESS_TOKEN=x", confirm=True)
    assert got["status"] == "LIVE_ATTEMPTED", got
    assert _Exec.last.read_post_calls == ["/service/udc/microflow/checkSchema"]
    assert _Exec.last.posts == ["/service/udc/microflow/create"]

class WebSocketTimeoutException(Exception):
    """与 websocket-client 同名同形（按类名捕获，不引入该依赖）。"""


class _TimeoutOnCheckPF:
    """checkSchema 那一步就超时（WebSocketTimeoutException）。"""
    calls = 0
    closed = 0

    def __init__(self, port=0):
        pass

    def post(self, path, body, **kw):
        _TimeoutOnCheckPF.calls += 1
        raise WebSocketTimeoutException("timed out at checkSchema")

    def get(self, *a, **k):
        raise AssertionError("超时后不应继续回读")

    def close(self):
        _TimeoutOnCheckPF.closed += 1


def test_precheck_timeout_returns_check_unknown_not_raise(monkeypatch, rule_dto):
    """pre_check 超时 ≠ 主写超时：返回 CHECK_UNKNOWN（主写未发送、可安全重试），不抛给调用方。"""
    import components.transport.page_fetch as pf_mod
    _TimeoutOnCheckPF.calls = 0
    _TimeoutOnCheckPF.closed = 0
    monkeypatch.setattr(pf_mod, "PageFetch", _TimeoutOnCheckPF)
    caps = bootstrap(allow_network=False, credential_file=None)
    got = caps["udc_write"]("udc.entity.rule.publish", "900", rule_dto, cdp_port=9999, confirm=True)
    assert got["status"] == "CHECK_UNKNOWN", got
    assert got["stage"] == "pre_check" and got["operation"] == "udc.entity.rule.publish"
    assert "主写未发送" in got["note"] and "安全重试" in got["note"]
    assert "可能已" not in got["note"] and "落库" not in got["note"], "不应把前置校验超时说成可能已落库"
    assert _TimeoutOnCheckPF.calls == 1 and _TimeoutOnCheckPF.closed == 1


class _ExecTimeoutOnCheck:
    """host+cookie 通道：read_post（取前置校验响应）超时。"""
    last = None

    def __init__(self, *a, **k):
        _ExecTimeoutOnCheck.last = self
        self.executed = []

    def read_post(self, path, body):
        raise TimeoutError("read_post timed out at checkSchema")

    def read(self, path):
        raise AssertionError("check 超时后不应继续")

    def execute(self, *a, **k):
        self.executed.append(a)
        raise AssertionError("前置校验超时后不许发主写")


def test_precheck_timeout_on_executor_channel_is_check_unknown_too(monkeypatch, rule_dto):
    import components.platform_operations.write_executor as we_mod
    monkeypatch.setattr(we_mod, "WriteExecutor", _ExecTimeoutOnCheck)
    caps = bootstrap(allow_network=False, credential_file=None)
    got = caps["udc_write"]("udc.entity.rule.publish", "900", rule_dto,
                            host="http://example.invalid", cookie="SY_ACCESS_TOKEN=x", confirm=True)
    assert got["status"] == "CHECK_UNKNOWN", got
    assert got["stage"] == "pre_check"
    assert "主写未发送" in got["note"] and "安全重试" in got["note"]
    assert _ExecTimeoutOnCheck.last.executed == [], "主写一次都没发"


def test_list_path_supports_three_levels():
    """选项项在 categories[].enums[].udcEnumItemDtoList —— 多层 [] 路径要能取到。"""
    spec = {
        "method": "POST",
        "path": "/service/udc/graphql?udcUdcEnumCategorySelectCategoryAndEnumPost",
        "body": {"query": "q", "variables": {"params0": {"appId": "$app_id"}}},
        "list_path": "categories[].enums[].udcEnumItemDtoList",
        "match": {"field": "id", "from": "response", "value": "$content"},
        "expect": "exists",
    }
    content = {"validate": True, "enums": None, "categories": [
        {"id": "c1", "enums": [
            {"id": "e1", "udcEnumItemDtoList": [{"id": "item-A", "itemValue": "ONE"}]},
            {"id": "e2", "udcEnumItemDtoList": []},
        ]},
        {"id": "c2", "enums": []},
    ]}
    got = _run(spec, content="item-A", items=content)
    assert got["status"] == "VERIFIED" and got["list_len"] == 1
    got2 = _run(dict(spec, expect="absent"), content="item-Z", items=content)
    assert got2["status"] == "VERIFIED" and got2["present"] is False


# ---------------------------------------------------------------- 选项集项 / 删选项集 absent（§14）
def test_registry_option_set_item_spec_fields():
    reg = UdcOperationRegistry.default().all()
    spec = reg["udc.option_set.item.create"].readback
    assert spec["path"].endswith("udcUdcEnumItemListPost")
    assert spec["body"]["variables"]["params0"]["params"] == {"appId": "$app_id",
                                                               "enumId": "$request.enumId"}
    assert [c["field"] for c in spec["match"]] == ["id", "caption"]
    assert "list_path" not in spec, "选项项是平铺列表，不该走树路径"


def test_registry_option_set_item_spec_runs_on_sample_shape():
    reg = UdcOperationRegistry.default().all()
    items = [{"id": "-8948249288196492824", "name": "ONE", "caption": "审计选项-182558",
              "code": 7, "orderNo": 1, "enable": True, "enumId": "4253934793664121715"}]
    got = run_readback(reg["udc.option_set.item.create"],
                       response_body=_gql("-8948249288196492824"),
                       request_body={"query": "m", "variables": {"params0": {
                           "enumId": "4253934793664121715", "caption": "审计选项-182558",
                           "name": "ONE", "code": 7}}},
                       fetch=None, post=lambda p, b: _gql(items), application_id=APP)
    assert got["status"] == "VERIFIED" and got["list_len"] == 1
    # caption 不同（只剩 code/name 相同）→ 不能算命中
    got2 = run_readback(reg["udc.option_set.item.create"],
                        response_body=_gql("-8948249288196492824"),
                        request_body={"query": "m", "variables": {"params0": {
                            "enumId": "4253934793664121715", "caption": "别的"}}},
                        fetch=None, post=lambda p, b: _gql(items), application_id=APP)
    assert got2["status"] == "MISMATCH"


def test_registry_option_set_batch_delete_absent_spec():
    reg = UdcOperationRegistry.default().all()
    spec = reg["udc.option_set.batch_delete"].readback
    assert spec["expect"] == "absent" and spec["list_path"] == "categories[].enums"
    assert spec["match"] == {"field": "id", "from": "response", "value": "$request.ids"}
    got = run_readback(reg["udc.option_set.batch_delete"],
                       response_body=_gql(1), request_body={"variables": {"params0": {"ids": ["425"]}}},
                       fetch=None, post=lambda p, b: _gql(_tree([])), application_id=APP)
    assert got["status"] == "VERIFIED" and got["present"] is False
    got2 = run_readback(reg["udc.option_set.batch_delete"],
                        response_body=_gql(0), request_body={"variables": {"params0": {"ids": ["425"]}}},
                        fetch=None,
                        post=lambda p, b: _gql(_tree([("425", "还在")])), application_id=APP)
    assert got2["status"] == "MISMATCH"


def test_udc_write_docstring_lists_check_statuses():
    caps = bootstrap(allow_network=False, credential_file=None)
    doc = caps["udc_write"].__doc__ or ""
    for word in ("CHECK_FAILED", "CHECK_UNKNOWN", "TIMEOUT_UNKNOWN"):
        assert word in doc, f"udc_write docstring 缺状态说明：{word}"


# ---------------------------------------------------------------- 两条删除契约（参数 / 字段集，2026-12-16 后补）
def test_registry_parameter_and_attribute_set_delete_contracts():
    reg = UdcOperationRegistry.default().all()
    pd = reg["udc.parameter.delete"]
    assert pd.write is True and pd.path == "graphql?udcCtpParameterDefinitonDeletePost"
    assert pd.readback["expect"] == "absent"
    assert pd.readback["match"] == {"field": "id", "from": "request", "value": "$request.id"}
    rules = " ".join(pd.verification_rules)
    assert "{appId:" in rules and "id: <参数 id>" in rules and "is_delete=1" in rules, "实测 body 形状与逻辑删判据要写在规则里"
    assert "run_readback 不查库" in rules
    ad = reg["setting.attribute_set.delete"]
    ad_rules = " ".join(ad.verification_rules)
    assert "body 键是 id" in ad_rules and "样本 §18 真机已验" in ad_rules
    assert ad.write is True and ad.path == "/udc/attributeSet/delete"
    assert ad.readback["path"] == "/service/udc/attributeSet/search-list"
    assert ad.readback["body"] == {"appId": "$app_id"}
    assert ad.readback["expect"] == "absent"


def test_attribute_set_delete_readback_against_rest_search_list_shape():
    reg = UdcOperationRegistry.default().all()
    rest = lambda content: {"code": "BOOT_0000", "status": 0, "message": "SUCCESS",
                            "data": {"content": content}}
    items = [{"id": "4677407066683472008", "name": "setA", "caption": "字段集A", "appId": APP}]
    got = run_readback(reg["setting.attribute_set.delete"], response_body=rest(1),
                       request_body={"id": "4677407066683472008"}, fetch=None,
                       post=lambda p, b: rest([]), application_id=APP)
    assert got["status"] == "VERIFIED" and got["present"] is False
    got2 = run_readback(reg["setting.attribute_set.delete"], response_body=rest(0),
                        request_body={"id": "4677407066683472008"}, fetch=None,
                        post=lambda p, b: rest(items), application_id=APP)
    assert got2["status"] == "MISMATCH" and got2["present"] is True


def test_parameter_delete_readback_query_and_params():
    reg = UdcOperationRegistry.default().all()
    spec = reg["udc.parameter.delete"].readback
    body = spec["body"]
    assert "udcCtpParameterDefinitonSearchInputBody" in body["query"]
    assert body["variables"]["params0"] == {"params": {"appId": "$app_id"}}


# ---------------------------------------------------------------- §17/§18 三条 create 规格
def test_registry_parameter_create_spec():
    reg = UdcOperationRegistry.default().all()
    spec = reg["udc.parameter.create"].readback
    assert spec["path"].endswith("udcCtpParameterDefinitonSearch")
    assert spec["body"]["variables"]["params0"] == {"params": {"appId": "$app_id"}}
    assert "udcCtpParameterDefinitonSearchInputBody" in spec["body"]["query"]
    assert [(c["field"], c["value"]) for c in spec["match"]] == [("id", "$content"), ("name", "$request.name")]
    # 样本 §17 形状回放：命中 → VERIFIED；name 不符 → MISMATCH
    items = [{"id": "-5377190456680443475", "name": "zxjParamProbe", "caption": "参数",
              "appId": APP, "dataType": "STRING", "delete": False}]
    got = run_readback(reg["udc.parameter.create"], response_body=_gql("-5377190456680443475"),
                       request_body={"query": "m", "variables": {"params0": {"name": "zxjParamProbe"}}},
                       fetch=None, post=lambda p, b: _gql(items), application_id=APP)
    assert got["status"] == "VERIFIED" and got["list_len"] == 1
    got2 = run_readback(reg["udc.parameter.create"], response_body=_gql("-5377190456680443475"),
                        request_body={"query": "m", "variables": {"params0": {"name": "other"}}},
                        fetch=None, post=lambda p, b: _gql(items), application_id=APP)
    assert got2["status"] == "MISMATCH"


def test_registry_attribute_set_create_spec_against_search_list_shape():
    reg = UdcOperationRegistry.default().all()
    spec = reg["setting.attribute_set.create"].readback
    assert spec["path"] == "/service/udc/attributeSet/search-list"
    assert spec["body"] == {"appId": "$app_id"}
    rest = lambda content: {"code": "BOOT_0000", "status": 0, "message": "SUCCESS",
                            "data": {"content": content}}
    items = [{"id": "3682942194991053231", "name": "xzhAuditAset221758", "caption": "审计字段集",
              "appId": APP, "sourceType": "UDC"}]
    got = run_readback(reg["setting.attribute_set.create"], response_body=rest("3682942194991053231"),
                       request_body={"appId": APP, "name": "xzhAuditAset221758", "caption": "审计字段集",
                                     "sourceType": "UDC"},
                       fetch=None, post=lambda p, b: rest(items), application_id=APP)
    assert got["status"] == "VERIFIED" and got["list_len"] == 1
    got2 = run_readback(reg["setting.attribute_set.create"], response_body=rest("3682942194991053231"),
                        request_body={"appId": APP, "name": "别的"}, fetch=None,
                        post=lambda p, b: rest(items), application_id=APP)
    assert got2["status"] == "MISMATCH"


def test_registry_attribute_set_field_create_spec_uses_flat_rest_body():
    reg = UdcOperationRegistry.default().all()
    spec = reg["setting.attribute_set.field.create"].readback
    assert spec["path"] == "/service/udc/attributeSet/select-attribute-list"
    assert spec["body"] == {"attributeSetId": "$request.entityId"}, "REST 平铺 body，不是 params 包裹"
    rest = lambda content: {"code": "BOOT_0000", "status": 0, "message": "SUCCESS",
                            "data": {"content": content}}
    fld = [{"id": "-5411150340177562243", "name": "xzhAuditField", "caption": "审计字段",
            "dataType": "STRING", "notNull": False, "appId": APP}]
    req = {"query": "mutation", "variables": {"params0": {
        "entityId": "3682942194991053231", "sourceId": "3682942194991053231",
        "name": "xzhAuditField", "caption": "审计字段", "dataType": "STRING"}}}
    seen = {}
    def _post(path, body):
        seen.update(body)
        return rest(fld)
    got = run_readback(reg["setting.attribute_set.field.create"],
                       response_body=_gql("-5411150340177562243"), request_body=req,
                       fetch=None, post=_post, application_id=APP)
    assert got["status"] == "VERIFIED" and got["list_len"] == 1
    assert seen == {"attributeSetId": "3682942194991053231"}, "占位符 $request.entityId 要从 params0 解出"


# ---------------------------------------------------------------- §19 分类两域删除契约
def test_registry_category_delete_contracts_and_absent_readbacks():
    reg = UdcOperationRegistry.default().all()
    ec = reg["udc.enum.category.delete"]
    assert ec.write is True and ec.path == "graphql?udcEnumCategoryDeletePost"
    assert ec.required_inputs == ("id",)
    assert ec.readback["path"].endswith("udcEnumCategorySearch")
    assert ec.readback["body"]["variables"]["params0"] == {"params": {"appId": "$app_id"}}
    assert "udcEnumCategorySearchInputBody" in ec.readback["body"]["query"]
    assert ec.readback["match"] == {"field": "id", "from": "request", "value": "$request.id"}
    assert ec.readback["expect"] == "absent"

    oc = reg["udc.option_set.category.delete"]
    assert oc.write is True and oc.path == "graphql?udcUdcEnumCategoryDeletePost"
    assert oc.required_inputs == ("id",)
    assert oc.readback["list_path"] == "categories"
    assert oc.readback["body"]["variables"]["params0"] == {"appId": "$app_id"}
    assert oc.readback["match"] == {"field": "id", "from": "request", "value": "$request.id"}


def test_category_delete_absent_readbacks_against_sample_shapes():
    reg = UdcOperationRegistry.default().all()
    # 枚举分类：平铺列表（claude §19：n=2，item 含 id/name(i18n)/delete/children）
    cats = [{"id": "111", "name": "{\"zh\":\"默认分类\"}", "delete": False, "children": []},
            {"id": "222", "name": "{\"zh\":\"审计分类\"}", "delete": False, "children": []}]
    after_del = [c for c in cats if c["id"] != "222"]   # 删后 n=1（111 还在）
    got = run_readback(reg["udc.enum.category.delete"], response_body=_gql(1),
                       request_body={"query": "m", "variables": {"params0": {"id": "222"}}},
                       fetch=None, post=lambda p, b: _gql(after_del), application_id=APP)
    assert got["status"] == "VERIFIED" and got["present"] is False and got["list_len"] == 1
    got2 = run_readback(reg["udc.enum.category.delete"], response_body=_gql(0),
                        request_body={"query": "m", "variables": {"params0": {"id": "222"}}},
                        fetch=None, post=lambda p, b: _gql(cats), application_id=APP)
    assert got2["status"] == "MISMATCH"
    # 选项集分类：树 content.categories[]（list_path=categories）
    tree = {"validate": True, "enums": None, "categories": [
        {"id": "900", "name": "默认分组", "parentId": "", "enums": None}]}
    got3 = run_readback(reg["udc.option_set.category.delete"], response_body=_gql(1),
                        request_body={"query": "m", "variables": {"params0": {"id": "777"}}},
                        fetch=None, post=lambda p, b: _gql(tree), application_id=APP)
    assert got3["status"] == "VERIFIED" and got3["present"] is False and got3["list_len"] == 1
    tree2 = {"validate": True, "enums": None, "categories": [
        {"id": "900", "name": "默认分组"}, {"id": "777", "name": "审计分类"}]}
    got4 = run_readback(reg["udc.option_set.category.delete"], response_body=_gql(0),
                        request_body={"query": "m", "variables": {"params0": {"id": "777"}}},
                        fetch=None, post=lambda p, b: _gql(tree2), application_id=APP)
    assert got4["status"] == "MISMATCH"


# ---------------------------------------------------------------- §19 分类 create 规格（hermes 裁定 id 单条件）
def test_enum_category_create_uses_id_only_match():
    reg = UdcOperationRegistry.default().all()
    spec = reg["udc.enum.category.create"].readback
    assert spec["path"].endswith("udcEnumCategorySearch")
    assert spec["match"] == {"field": "id", "from": "response", "value": "$content"}, "只比 id，不拿 i18n name 比"
    assert spec["expect"] == "exists"
    cats = [{"id": "7826212895483268353", "name": "{\"zh\":\"审计分类\"}", "delete": False, "children": []}]
    got = run_readback(reg["udc.enum.category.create"], response_body=_gql("7826212895483268353"),
                       request_body={"query": "m", "variables": {"params0": {"name": "审计分类"}}},
                       fetch=None, post=lambda p, b: _gql(cats), application_id=APP)
    assert got["status"] == "VERIFIED" and got["present"] is True
    got2 = run_readback(reg["udc.enum.category.create"], response_body=_gql("7826212895483268353"),
                        request_body={"query": "m", "variables": {"params0": {"name": "审计分类"}}},
                        fetch=None, post=lambda p, b: _gql([{"id": "111", "name": "{}"}]), application_id=APP)
    assert got2["status"] == "MISMATCH"


def test_option_set_category_create_uses_id_and_plain_name():
    reg = UdcOperationRegistry.default().all()
    spec = reg["udc.option_set.category.create"].readback
    assert spec["list_path"] == "categories"
    assert [(c["field"], c["value"]) for c in spec["match"]] == [("id", "$content"), ("name", "$request.name")]
    tree = {"validate": True, "enums": None, "categories": [
        {"id": "1274020635137434798", "name": "审计分类", "parentId": "0"}]}
    got = run_readback(reg["udc.option_set.category.create"], response_body=_gql("1274020635137434798"),
                       request_body={"query": "m", "variables": {"params0": {"name": "审计分类"}}},
                       fetch=None, post=lambda p, b: _gql(tree), application_id=APP)
    assert got["status"] == "VERIFIED"
    got2 = run_readback(reg["udc.option_set.category.create"], response_body=_gql("1274020635137434798"),
                        request_body={"query": "m", "variables": {"params0": {"name": "别的"}}},
                        fetch=None, post=lambda p, b: _gql(tree), application_id=APP)
    assert got2["status"] == "MISMATCH"


# ---------------------------------------------------------------- §20/§21/§22 五条规格
def test_registry_event_data_create_spec_copies_event_get_object_shape():
    reg = UdcOperationRegistry.default().all()
    spec = reg["udc.event.data.create"].readback
    assert spec["kind"] == "object" and spec["path"].endswith("udcEventGet")
    assert spec["body"]["variables"]["params0"] == {"appId": "$app_id", "id": "$content"}
    assert [c["field"] for c in spec["match"]] == ["id", "name"]
    got = run_readback(reg["udc.event.data.create"], response_body=_gql("5866196697191526035"),
                       request_body={"query": "m", "variables": {"params0": {
                           "name": "xzhAuditEvData103141", "source": "MICRO_FLOW"}}},
                       fetch=None, post=lambda p, b: _gql({"id": "5866196697191526035",
                                                           "name": "xzhAuditEvData103141"}),
                       application_id=APP)
    assert got["status"] == "VERIFIED" and got["present"] is True


def test_registry_serial_specs_require_page_info():
    reg = UdcOperationRegistry.default().all()
    for key in ("udc.serial.create", "udc.serial.delete"):
        spec = reg[key].readback
        assert spec["path"].endswith("udcSerialSchemeSearchPagePost")
        v = spec["body"]["variables"]["params0"]
        assert v["params"] == {"appId": "$app_id"}
        assert v["pageInfo"] == {"pageNumber": 1, "pageSize": 50}, "缺 pageInfo 报 BOOT_3000"
    assert [(c["field"], c["value"]) for c in reg["udc.serial.create"].readback["match"]] == [
        ("id", "$content"), ("code", "$request.code")]
    assert reg["udc.serial.delete"].readback["match"] == {"field": "id", "from": "request",
                                                          "value": "$request.id"}
    rows = [{"id": "-817252415326589557", "code": "XzhAuditSer103509", "name": "n"},
            {"id": "1", "code": "c"}]
    got = run_readback(reg["udc.serial.create"], response_body=_gql("-817252415326589557"),
                       request_body={"query": "m", "variables": {"params0": {"code": "XzhAuditSer103509"}}},
                       fetch=None, post=lambda p, b: _gql(rows), application_id=APP)
    assert got["status"] == "VERIFIED"
    got2 = run_readback(reg["udc.serial.delete"], response_body=_gql(1),
                        request_body={"query": "m", "variables": {"params0": {"id": "-817252415326589557"}}},
                        fetch=None, post=lambda p, b: _gql(rows[1:]), application_id=APP)
    assert got2["status"] == "VERIFIED" and got2["present"] is False


def test_registry_excel_template_specs_against_rest_search_shape():
    reg = UdcOperationRegistry.default().all()
    rest = lambda content: {"code": "BOOT_0000", "status": 0, "message": "SUCCESS",
                            "data": {"content": content}}
    spec = reg["setting.excel.template.create"].readback
    assert spec["path"] == "/service/udc/excel/search"
    assert spec["body"] == {"pageInfo": {"pageNumber": 1, "pageSize": 100},
                            "params": {"appId": "$app_id"}}
    rows = [{"id": "7570988007332840104", "name": "xzhAuditTpl103509", "isCustom": False},
            {"id": "48", "name": "other"}]
    got = run_readback(reg["setting.excel.template.create"], response_body=rest("7570988007332840104"),
                       request_body={"name": "xzhAuditTpl103509", "appId": APP},
                       fetch=None, post=lambda p, b: rest(rows), application_id=APP)
    assert got["status"] == "VERIFIED"
    got2 = run_readback(reg["setting.excel.template.delete"], response_body=rest(1),
                        request_body={"id": "7570988007332840104"}, fetch=None,
                        post=lambda p, b: rest(rows[1:]), application_id=APP)
    assert got2["status"] == "VERIFIED" and got2["present"] is False
    got3 = run_readback(reg["setting.excel.template.delete"], response_body=rest(0),
                        request_body={"id": "7570988007332840104"}, fetch=None,
                        post=lambda p, b: rest(rows), application_id=APP)
    assert got3["status"] == "MISMATCH"


def test_enum_category_create_comment_documents_two_name_forms():
    import inspect
    from components.platform_operations import registry as regmod
    src = inspect.getsource(regmod)
    assert "存量行是 i18n JSON" in src and "新建行是纯文本" in src


def test_registry_qrcode_delete_contract_and_absent_readback():
    reg = UdcOperationRegistry.default().all()
    c = reg["setting.qrcode.rule.delete"]
    assert c.write is True and c.path == "/udc/qrcode-rule/delete"
    assert c.required_inputs == ("id",)
    spec = c.readback
    assert spec["path"] == "/service/udc/qrcode-rule/search"
    assert spec["body"]["sort"] is None, "sort 必须 null；{} 报 BOOT_3000"
    assert spec["body"]["pageInfo"] == {"pageNumber": 1, "pageSize": 50}
    assert spec["body"]["paramsDto"] == {"appId": "$app_id", "deleteFlag": False}, "不过滤逻辑删 → 必须显式 deleteFlag=false"
    assert spec["match"] == {"field": "id", "from": "request", "value": "$request.id"}
    rest = lambda content: {"code": "BOOT_0000", "status": 0, "message": "SUCCESS",
                            "data": {"content": content,
                                     "pageInfo": {"pageNumber": 1, "pageSize": 50,
                                                  "total": len(content) if isinstance(content, list) else content}}}
    got = run_readback(c, response_body=rest(1), request_body={"id": "5906812661751892366"},
                       fetch=None, post=lambda p, b: rest([]), application_id=APP)
    assert got["status"] == "VERIFIED" and got["present"] is False
    got2 = run_readback(c, response_body=rest(0), request_body={"id": "5906812661751892366"},
                        fetch=None, post=lambda p, b: rest([{"id": "5906812661751892366", "name": "qr"}]),
                        application_id=APP)
    assert got2["status"] == "MISMATCH"


def test_qrcode_delete_absent_not_false_mismatch_after_delete_flag_filter():
    """§23b：search 不过滤逻辑删；带 deleteFlag:false 后删掉的行不再出现 → absent VERIFIED。

    回放真实观测：基线有 1 条 deleteFlag:true 的旧行（zzVfQr）+ 新建 1 条 = n=2；
    删后带 deleteFlag:false 查询 → n=0（不再是 MISMATCH）。
    """
    reg = UdcOperationRegistry.default().all()
    c = reg["setting.qrcode.rule.delete"]
    rest = lambda content: {"code": "BOOT_0000", "status": 0, "message": "SUCCESS",
                            "data": {"content": content,
                                     "pageInfo": {"pageNumber": 1, "pageSize": 50,
                                                  "total": len(content) if isinstance(content, list) else content}}}
    seen = {}

    def _post(path, body):
        seen.update(body)
        return rest([])          # 加上 deleteFlag:false 后，删掉的与原有逻辑删行都被滤掉 → n=0

    got = run_readback(c, response_body=rest(1), request_body={"id": "4538857797061968206"},
                       fetch=None, post=_post, application_id=APP)
    assert got["status"] == "VERIFIED" and got["present"] is False and got["list_len"] == 0
    assert seen["paramsDto"] == {"appId": APP, "deleteFlag": False}
    # 若读面把逻辑删行也返回（旧缺陷），present 会变 true → 说明规格已不再那样写
    got_old = run_readback(_contract(dict(c.readback, body=dict(c.readback["body"],
                                                                paramsDto={"appId": "$app_id"}))),
                           response_body=rest(1), request_body={"id": "4538857797061968206"},
                           fetch=None,
                           post=lambda p, b: rest([{"id": "4538857797061968206", "deleteFlag": True}]),
                           application_id=APP)
    assert got_old["status"] == "MISMATCH", "旧规格（不带 deleteFlag）确实会误判，作为回归对照"


def test_registry_qrcode_create_spec_active_only_and_name_match():
    reg = UdcOperationRegistry.default().all()
    spec = reg["setting.qrcode.rule.create"].readback
    assert spec["path"] == "/service/udc/qrcode-rule/search"
    assert spec["body"]["paramsDto"]["deleteFlag"] is False, "create 回读同样只看活跃行"
    assert spec["body"]["sort"] is None
    assert [(c["field"], c["value"]) for c in spec["match"]] == [("id", "$content"), ("name", "$request.name")]
    rest = lambda content: {"code": "BOOT_0000", "status": 0, "message": "SUCCESS",
                            "data": {"content": content}}
    rows = [{"id": "4538857797061968206", "name": "xzhAuditQr104016", "deleteFlag": False, "active": True}]
    got = run_readback(reg["setting.qrcode.rule.create"], response_body=rest("4538857797061968206"),
                       request_body={"name": "xzhAuditQr104016", "appId": APP, "type": "FIELDQRCODE"},
                       fetch=None, post=lambda p, b: rest(rows), application_id=APP)
    assert got["status"] == "VERIFIED"
    got2 = run_readback(reg["setting.qrcode.rule.create"], response_body=rest("4538857797061968206"),
                        request_body={"name": "别的名字"}, fetch=None,
                        post=lambda p, b: rest(rows), application_id=APP)
    assert got2["status"] == "MISMATCH"


# ---------------------------------------------------------------- §24 scalability / index 删除契约
def test_scalability_and_index_delete_contracts():
    reg = UdcOperationRegistry.default().all()
    g = reg["setting.scalability.group.delete"]
    assert g.write is True and g.path == "graphql?udcScalabilityDeletePost"
    assert g.required_inputs == ("appId", "id")
    assert "6 种 body 全 BOOT_3000" in " ".join(g.verification_rules)

    o = reg["setting.scalability.delete"]
    assert o.write is True and o.path == "graphql?udcScalabilityOptionDeletePost"
    rules = " ".join(o.verification_rules)
    assert "{appId, id}" in rules and "已实测" in rules, "§24b 已实测，body 形状要回填"
    assert o.required_inputs == ("appId", "id")

    i = reg["udc.index.delete"]
    assert i.write is True and i.path == "graphql?udcIndexDeletePost"
    assert i.required_inputs == ("appId", "id")
    assert i.readback is None, "索引删请求没有实体 id、读面又要实体 id → 不登记 readback"


def test_index_create_rules_no_longer_point_at_nonexistent_inputbody():
    reg = UdcOperationRegistry.default().all()
    rules = " ".join(reg["udc.index.create"].verification_rules)
    assert "回读面候选 udcIndexEntityListPost body=实体 id" not in rules, "旧误导句要删掉"
    assert "Long 标量" in rules and "UnknownType" in rules


# ---------------------------------------------------------------- §24b scalability 绑定订正 + 3 条 readback
def test_scalability_body_builder_bindings_are_not_swapped():
    reg = UdcOperationRegistry.default().all()
    assert reg["setting.scalability.create"].body_builder == "scalability_option_body", \
        "REST /udc/scalability-option 收 ScalabilityOptionDto（方案）"
    assert reg["setting.scalability.group.create"].body_builder == "scalability_field_body", \
        "graphql?udcScalabilityPost 收 ScalabilityDto（预留组）"
    caps = bootstrap(allow_network=False, credential_file=None)
    opt = caps["scalability_option_body"](APP, "xzhOpt", "审计方案")
    fld = caps["scalability_field_body"](APP, "123", "xzhP", "审计预留组")
    assert "name" in opt and "prefix" in fld and "name" not in fld, "两个 builder 产物形状要各归各位"


def test_scalability_delete_body_shape_backfilled():
    reg = UdcOperationRegistry.default().all()
    c = reg["setting.scalability.delete"]
    rules = " ".join(c.verification_rules)
    assert c.required_inputs == ("appId", "id")
    assert "{appId, id}" in rules and "content=1" in rules and "UNVERIFIED" not in rules


def test_index_create_readback_uses_long_scalar_query():
    reg = UdcOperationRegistry.default().all()
    spec = reg["udc.index.create"].readback
    assert "($params0: Long)" in spec["body"]["query"], "入参是 Long 标量，不是 InputBody"
    assert spec["body"]["variables"]["params0"] == "$request.entityId"
    assert [(c["field"], c["value"]) for c in spec["match"]] == [("id", "$content"), ("caption", "$request.caption")]
    rows = [{"id": "4391580878442415955", "caption": "审计索引", "name": "idx_4391580878442415955",
             "entityId": "3688660825259133104"}]
    got = run_readback(reg["udc.index.create"], response_body=_gql("4391580878442415955"),
                       request_body={"query": "m", "variables": {"params0": {
                           "caption": "审计索引", "entityId": "3688660825259133104", "fieldIds": "1"}}},
                       fetch=None, post=lambda p, b: _gql(rows), application_id=APP)
    assert got["status"] == "VERIFIED"
    got2 = run_readback(reg["udc.index.create"], response_body=_gql("4391580878442415955"),
                        request_body={"query": "m", "variables": {"params0": {
                            "caption": "别的", "entityId": "3688660825259133104"}}},
                        fetch=None, post=lambda p, b: _gql(rows), application_id=APP)
    assert got2["status"] == "MISMATCH"
    # 请求里没有 entityId（$request.entityId 解析不到）→ SKIPPED，不能当成通过
    got3 = run_readback(reg["udc.index.create"], response_body=_gql("4391580878442415955"),
                        request_body={"query": "m", "variables": {"params0": {"caption": "审计索引"}}},
                        fetch=None, post=lambda p, b: _gql(rows), application_id=APP)
    assert got3["status"] == "SKIPPED"


def _get_fetch(content):
    return lambda path: {"code": "BOOT_0000", "status": 0, "data": {"content": content}}


def test_scalability_create_readback_via_get_with_detail():
    reg = UdcOperationRegistry.default().all()
    c = reg["setting.scalability.create"]
    spec = c.readback
    assert spec["method"] == "GET" and spec["path"].endswith("with-detail/{app}")
    opts = [{"id": "-5981712893271208278", "name": "xzhAuditScalOpt", "caption": "审计方案",
             "scalabilityDtoList": []}]
    paths = []

    def fetch(path):
        paths.append(path)
        return _get_fetch(opts)(path)

    got = run_readback(c, response_body={"code": "BOOT_0000", "status": 0,
                                         "data": {"content": "-5981712893271208278"}},
                       request_body={"appId": APP, "name": "xzhAuditScalOpt", "caption": "审计方案"},
                       fetch=fetch, post=None, application_id=APP)
    assert got["status"] == "VERIFIED" and got["list_len"] == 1
    assert paths == [f"/service/udc/scalability-option/select-by-appid/with-detail/{APP}"]
    got2 = run_readback(c, response_body={"code": "BOOT_0000", "status": 0,
                                          "data": {"content": "-5981712893271208278"}},
                        request_body={"appId": APP, "name": "别的", "caption": "x"},
                        fetch=_get_fetch(opts), post=None, application_id=APP)
    assert got2["status"] == "MISMATCH"


def test_scalability_group_create_readback_nested_under_options_array():
    reg = UdcOperationRegistry.default().all()
    c = reg["setting.scalability.group.create"]
    assert c.readback["list_path"] == "[].scalabilityDtoList"
    opts = [{"id": "-5981712893271208278", "name": "opt", "scalabilityDtoList": [
        {"id": "8535970623220459668", "prefix": "xzhP", "count": 2, "dataType": "STRING"}]},
        {"id": "2", "name": "opt2", "scalabilityDtoList": []}]
    got = run_readback(c, response_body=_gql("8535970623220459668"),
                       request_body={"query": "m", "variables": {"params0": {
                           "optionId": "-5981712893271208278", "prefix": "xzhP"}}},
                       fetch=_get_fetch(opts), post=None, application_id=APP)
    assert got["status"] == "VERIFIED" and got["list_len"] == 1 and got["present"] is True
    got2 = run_readback(c, response_body=_gql("9999"), request_body={"query": "m", "variables": {}},
                        fetch=_get_fetch(opts), post=None, application_id=APP)
    assert got2["status"] == "MISMATCH"
    # 形状不对（content 不是数组）→ FAILED，不是静默通过
    got3 = run_readback(c, response_body=_gql("8535970623220459668"),
                        request_body={"query": "m", "variables": {"params0": {"prefix": "xzhP"}}},
                        fetch=_get_fetch({"nope": []}), post=None, application_id=APP)
    assert got3["status"] == "FAILED"


# ---------------------------------------------------------------- §26 依赖 delete_by_id absent 规格
def test_registry_dependency_delete_by_id_absent_readback():
    reg = UdcOperationRegistry.default().all()
    c = reg["udc.dependency.delete_by_id"]
    spec = c.readback
    assert spec["path"].endswith("udcApplicationDependentApplicationSelectByConditionPost")
    assert "udcApplicationDependentApplicationSelectByConditionPostInputBody" in spec["body"]["query"]
    assert spec["body"]["variables"]["params0"] == {
        "params": {"appId": "$app_id"},
        "sort": {"orders": [{"direction": "ASC", "property": "createTime"}]},
    }
    assert spec["match"] == {"field": "id", "from": "request", "value": "$request.id"}
    assert spec["expect"] == "absent"
    rows = [{"id": "1", "depAppName": "a"}, {"id": "44", "depAppName": "b"}]
    req = {"query": "mutation", "variables": {"params0": {"id": "44"}}}
    got = run_readback(c, response_body=_gql(1), request_body=req, fetch=None,
                       post=lambda p, b: _gql(rows[:1]), application_id=APP)
    assert got["status"] == "VERIFIED" and got["present"] is False and got["list_len"] == 1
    got2 = run_readback(c, response_body=_gql(0), request_body=req, fetch=None,
                        post=lambda p, b: _gql(rows), application_id=APP)
    assert got2["status"] == "MISMATCH" and got2["present"] is True


# ---------------------------------------------------------------- 2026-12-18 DTO 读面（SelectDtoGet / SearchListPost）
def test_registry_custom_object_readbacks_use_path_and_params_wrapper():
    reg = UdcOperationRegistry.default().all()
    cr = reg["udc.custom_object.create"].readback
    assert cr["path"].endswith("udcDataTransferObjectSelectDtoGet")
    assert cr["kind"] == "object"
    q = cr["body"]["query"]
    assert "udcDataTransferObjectSelectDtoGetInputPath" in q and "(path: $params0)" in q, "用 path: 不是 body:"
    assert cr["body"]["variables"]["params0"] == {"appId": "$app_id", "id": "$content"}
    assert [(c["field"], c["value"]) for c in cr["match"]] == [("id", "$content"), ("name", "$request.name")]

    de = reg["udc.custom_object.delete"].readback
    assert de["path"].endswith("udcDataTransferObjectSearchListPost")
    assert de["body"]["variables"]["params0"] == {"params": {"appId": "$app_id"}}, "必须 params 包裹"
    assert "udcDataTransferObjectSearchListPostInputBody" in de["body"]["query"]
    assert de["match"] == {"field": "id", "from": "request", "value": "$request.id"}
    assert de["expect"] == "absent"
    rules = " ".join(reg["udc.custom_object.delete"].verification_rules)
    assert "1154" in rules, "顶层 {appId} 不过滤的坑要写进规则"


def test_custom_object_create_readback_against_select_dto_shape():
    reg = UdcOperationRegistry.default().all()
    dto = {"id": "4850834781070888527", "name": "xzhAuditDto", "caption": "审计DTO",
           "source": "MICRO_FLOW_MESSAGE", "attributes": []}
    got = run_readback(reg["udc.custom_object.create"], response_body=_gql("4850834781070888527"),
                       request_body={"query": "mutation", "variables": {"params0": {
                           "name": "xzhAuditDto", "caption": "审计DTO"}}},
                       fetch=None, post=lambda p, b: _gql(dto), application_id=APP)
    assert got["status"] == "VERIFIED" and got["present"] is True
    got2 = run_readback(reg["udc.custom_object.create"], response_body=_gql("4850834781070888527"),
                        request_body={"query": "mutation", "variables": {"params0": {"name": "别的"}}},
                        fetch=None, post=lambda p, b: _gql(dto), application_id=APP)
    assert got2["status"] == "MISMATCH"


def test_custom_object_delete_readback_absent_and_wrapper_sent():
    reg = UdcOperationRegistry.default().all()
    seen = {}

    def _post(path, body):
        seen.update(body)
        return _gql([{"id": "111", "name": "xzhVerifyEvent"}])   # 删后只剩旧残留

    got = run_readback(reg["udc.custom_object.delete"], response_body=_gql(1),
                       request_body={"query": "mutation", "variables": {"params0": {
                           "appId": APP, "id": "4850834781070888527"}}},
                       fetch=None, post=_post, application_id=APP)
    assert got["status"] == "VERIFIED" and got["present"] is False and got["list_len"] == 1
    assert seen["variables"]["params0"] == {"params": {"appId": APP}}
    got2 = run_readback(reg["udc.custom_object.delete"], response_body=_gql(0),
                        request_body={"query": "mutation", "variables": {"params0": {
                            "appId": APP, "id": "4850834781070888527"}}},
                        fetch=None, post=lambda p, b: _gql([{"id": "4850834781070888527"}]),
                        application_id=APP)
    assert got2["status"] == "MISMATCH"


# ---------------------------------------------------------------- 微流程删除契约 + findById 回读
def test_registry_microflow_delete_contract_and_find_by_id_readbacks():
    reg = UdcOperationRegistry.default().all()
    d = reg["udc.microflow.delete"]
    assert d.write is True and d.path == "udc/microflow/delete"
    assert d.required_inputs == ("id",)
    assert d.readback == {"method": "GET", "path": "/service/udc/microflow/findById/{id}",
                          "id_from": "request:id", "expect": "absent"}
    c = reg["udc.microflow.create"]
    assert c.readback == {"method": "GET", "path": "/service/udc/microflow/findById/{id}",
                          "id_from": "content", "expect": "exists"}


def _rest(content, code="BOOT_0000"):
    return {"code": code, "status": 0, "message": "SUCCESS", "data": {"content": content}}


def test_microflow_create_readback_get_exists():
    reg = UdcOperationRegistry.default().all()
    seen = []

    def fetch(path):
        seen.append(path)
        return _rest({"id": "-4544658532880917930", "name": "mf1"})

    got = run_readback(reg["udc.microflow.create"], response_body=_rest("-4544658532880917930"),
                       request_body={}, fetch=fetch, application_id=APP)
    assert got["status"] == "VERIFIED" and got["present"] is True
    assert seen == ["/service/udc/microflow/findById/-4544658532880917930"]
    # 回读 content 空 → 没查到 → MISMATCH（不能冒充通过）
    got2 = run_readback(reg["udc.microflow.create"], response_body=_rest("-4544658532880917930"),
                        request_body={}, fetch=lambda p: _rest({}), application_id=APP)
    assert got2["status"] == "MISMATCH"


def test_microflow_delete_readback_get_absent():
    reg = UdcOperationRegistry.default().all()
    mid = "-4544658532880917930"
    got = run_readback(reg["udc.microflow.delete"], response_body=_rest(True),
                       request_body={"id": mid}, fetch=lambda p: _rest(None), application_id=APP)
    assert got["status"] == "VERIFIED" and got["present"] is False
    assert got["path"] == f"/service/udc/microflow/findById/{mid}"
    got2 = run_readback(reg["udc.microflow.delete"], response_body=_rest(True),
                        request_body={"id": mid},
                        fetch=lambda p: _rest({"id": mid, "name": "还在"}), application_id=APP)
    assert got2["status"] == "MISMATCH"
    # 请求里没有 id → SKIPPED
    got3 = run_readback(reg["udc.microflow.delete"], response_body=_rest(True), request_body={},
                        fetch=lambda p: _rest(None), application_id=APP)
    assert got3["status"] == "SKIPPED"
