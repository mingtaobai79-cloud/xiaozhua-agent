"""组装入口的输出形状锁。

每个带 ``body_builder`` 的契约都声明了 ``builder_output``：

- ``raw``      → 工具直接返回能喂给 ``udc_write`` 的真 payload；
- ``envelope`` → 工具返回 ``{"operation": <op_id>, "body": <真 payload>}``，由 ``udc_write`` 统一解包。

这个测试遍历每个已绑定契约，**真的调一次**对应 builder，断言输出形状与声明一致；
新加的绑定如果没在这里登记样例，会直接失败（不静默放行）。

另含 ``udc_write`` 的信封解包分支：信封 operation 与入参不一致 → DENIED，不替调用方选。
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
sys.path.insert(0, str(ROOT))

from components.platform_operations.models import OperationStatus, UdcOperationContract  # noqa: E402
from components.platform_operations.registry import UdcOperationRegistry  # noqa: E402
from xiaozhua_host_bootstrap import bootstrap  # noqa: E402

# 样例调用（只造 body，不联网）。新绑定必须在这里登记一行。
SAMPLES = {
    "app_deploy_body": (("1",), {}),
    "attribute_set_body": (("1", "setDemo", "字段集"), {}),
    "attribute_set_field_body": (("1", "9", "fieldDemo", "字段"), {}),
    "app_dependency_body": (("1", "demo-dep", "被依赖应用", "5.3.98"), {}),
    "dto_body": ((1, "dto", "dtoDemo", [{"name": "a", "caption": "A", "dataType": "STRING"}],
                  "dtoGuidDemo"), {}),
    "entity_attribute_body": (("1", "5", "attrDemo", "演示属性", "STRING"), {}),
    "enum_body": ((1, "枚举", "SmokeEnum"), {}),
    "enum_category_body": ((1, "SmokeCat"), {}),
    "enum_item_body": ((1, 2, "项", "ONE", "ONE", 1), {}),
    "event_body": ((1, "事件", "smokeEvent", 3), {}),
    "event_data_body": ((1, "事件", "smokeEvent", 3, []), {}),
    "excel_template_body": (("1", "guid", "tpl", "模板", "com.example.demo.domain.entity.Dto", []), {}),
    "index_body": (("索引", 5, [1, 2]), {}),
    "microflow_create_body": (("mf1", "微流程", "1", {"nodes": []}), {}),
    "option_set_body": (("1", "guid", "setDemo", "选项集", "0"), {}),
    "option_set_category_body": (("1", "guid", "cat", "分类"), {}),
    "option_set_item_body": (("1", "guid", "2", "item", "项", 1), {}),
    "parameter_body": (("1", "guid", "p1", "参数"), {}),
    "qrcode_body": (("1", "guid", "qr1"), {"qr_type": "FIELDQRCODE", "value_field_code": "code"}),
    "refer_config_body": ((1, 2, "参照", "List", {"PC": {"config": {}, "display_name": []}}), {}),
    "scalability_field_body": (("1", "2", "pre", "扩字段"), {}),
    "scalability_option_body": (("1", "opt", "方案"), {}),
    "serial_scheme_body": (("1", "guid", "SER", "流水号",
                            [{"size": 4, "type": "SERIAL", "fillChar": "0",
                              "serialCurrent": 1, "value": ""}]), {}),
    "entity_rule_body": (("1", "5", "ruleDemo"), {}),
    "filter_plan_body": (("app", 1, 2, "grid", "ent", "cap",
                          [{"attribute_id": "a", "operator": "EQ", "value": "v"}]), {}),
}

# 信封顶层允许出现的提示性旁路键（绝不进 body）。
INFORMATIONAL = {"note", "dependentAppType", "autoFollowUp", "missingFrontendFields",
                 "isWrite", "buildInfoOp", "unknowns", "readonly_plan"}


def _cap():
    return bootstrap(allow_network=False, credential_file=None)


def _bound():
    """所有已绑定契约（按契约逐条，不按工具去重：一工具挂两契约要各查一次）。"""
    reg = UdcOperationRegistry.default().all()
    return [(c.body_builder, c) for c in reg.values() if c.body_builder]


def _sample(tool):
    assert tool in SAMPLES, f"{tool} 已绑定契约但没有登记样例调用，补到 SAMPLES 再提交"
    args, kwargs = SAMPLES[tool]
    return _cap()[tool](*args, **kwargs)


def test_every_bound_builder_has_declared_output_kind():
    bad = {c.operation_id: c.builder_output for _, c in _bound()
           if c.builder_output not in ("raw", "envelope")}
    assert not bad, f"builder_output 取值非法：{bad}"


def test_bound_builder_output_matches_contract_shape():
    for tool, c in _bound():
        out = _sample(tool)
        if c.builder_output == "raw":
            assert isinstance(out, (dict, list)), f"{tool} raw 输出必须是 dict/list，实际 {type(out)}"
            if isinstance(out, dict):
                assert "operation" not in out, f"{tool} 声明 raw 却返回了信封"
                assert "op" not in out, f"{tool} 声明 raw 却返回了带 op 的壳"
                assert "readonly_plan" not in out, f"{tool} 声明 raw 却返回了 plan 壳"
        else:
            assert isinstance(out, dict), f"{tool} envelope 输出必须是 dict"
            assert isinstance(out.get("operation"), str) and out["operation"], \
                f"{tool} 信封缺 operation"
            assert isinstance(out.get("body"), dict), f"{tool} 信封缺 body dict"
            assert out["operation"] == c.operation_id, \
                f"{tool} 信封 operation={out['operation']!r} ≠ 契约 {c.operation_id!r}"
            extra = set(out) - {"operation", "body"}
            assert extra <= INFORMATIONAL, f"{tool} 信封顶层出现未登记的壳键：{sorted(extra - INFORMATIONAL)}"


def test_envelope_output_only_where_declared():
    """返回信封的 builder 必须被声明成 envelope —— 反向防止声明漂移。"""
    for tool, c in _bound():
        out = _sample(tool)
        is_envelope = isinstance(out, dict) and "operation" in out and isinstance(out.get("body"), dict)
        assert is_envelope == (c.builder_output == "envelope"), \
            f"{c.operation_id}/{tool} 实际输出与声明 {c.builder_output!r} 不符"


class _FakePF:
    sent = []

    def __init__(self, port=0):
        self.port = port

    def post(self, path, body, **kw):
        _FakePF.sent.append((path, body))
        return {"status": 200, "json": {"code": "BOOT_0000", "status": 0, "data": {"content": 1}}}

    def get(self, path, **kw):
        return {"status": 200, "json": {"code": "BOOT_0000", "status": 0, "data": {"content": 1}}}

    def close(self):
        pass


def _write(monkeypatch, body):
    import components.transport.page_fetch as pf_mod
    _FakePF.sent = []
    monkeypatch.setattr(pf_mod, "PageFetch", _FakePF)
    caps = _cap()
    return caps["udc_write"]("udc.enum.create", "1", body, cdp_port=9999,
                              confirm=True, verify=False)


def test_udc_write_unwraps_single_envelope_shape(monkeypatch):
    inner = {"name": "demo", "code": "SmokeEnum"}
    got = _write(monkeypatch, {"operation": "udc.enum.create", "body": inner, "note": "旁路提示"})
    assert got["status"] == "LIVE_ATTEMPTED", got
    assert len(_FakePF.sent) == 1
    path, payload = _FakePF.sent[0]
    # 信封先解包出真 payload（不带 note/operation），GraphQL 契约再统一包查询信封
    assert payload["variables"]["params0"] == inner
    for k in ("operation", "note", "body"):
        assert k not in payload and k not in payload["variables"]["params0"]


def test_udc_write_envelope_operation_mismatch_is_denied(monkeypatch):
    got = _write(monkeypatch, {"operation": "udc.enum.item.create",
                               "body": {"name": "demo", "code": "SmokeEnum"}})
    assert got["status"] == "DENIED"
    assert "不一致" in got["reason"]
    assert _FakePF.sent == [], "operation 不一致时一个请求都不许发"


def test_udc_write_raw_body_passes_through(monkeypatch):
    inner = {"name": "demo", "code": "SmokeEnum"}
    got = _write(monkeypatch, inner)
    assert got["status"] == "LIVE_ATTEMPTED", got
    # GraphQL 契约（udc.enum.create）的裸 body 会被包成查询信封：query + variables.params0
    payload = _FakePF.sent[0][1]
    assert payload["variables"]["params0"] == inner
    assert "mutation" in payload["query"] and "udcEnumPost" in payload["query"]


def test_builder_output_default_is_raw():
    c = UdcOperationContract("x", "POST", "/x", "T", "R", OperationStatus.OBSERVED, True)
    assert c.builder_output == "raw"


class _PreCheckPF:
    """假传输：pre_check（checkSchema）返回 check=true/errors=0，主写返回 BOOT_0000。"""

    sent = []

    def __init__(self, port=0):
        self.port = port

    def post(self, path, body, **kw):
        _PreCheckPF.sent.append((path, body))
        if "checkSchema" in path:
            return {"status": 200, "json": {"code": "BOOT_0000", "status": 0,
                                            "data": {"content": {"check": True, "errors": 0}}}}
        return {"status": 200, "json": {"code": "BOOT_0000", "status": 0,
                                        "data": {"content": "1"}}}

    def get(self, path, **kw):
        return {"status": 200, "json": {"code": "BOOT_0000", "status": 0,
                                        "data": {"content": 1}}}

    def close(self):
        pass


def test_every_bound_builder_can_be_sent_through_udc_write(monkeypatch):
    """每个已绑 builder 的产物都能直接喂 udc_write 发出去，且 payload 就是真 body。

    守两件事：① 没有「能组 body 但请求不到」（未绑/形状错→DENIED/BLOCKED）；
    ② 数据正确组装——旁路提示键（note/readonly_plan/scopeNote…）不许进 payload。
    """
    import components.transport.page_fetch as pf_mod
    _PreCheckPF.sent = []
    monkeypatch.setattr(pf_mod, "PageFetch", _PreCheckPF)
    caps = _cap()
    for tool, c in _bound():
        out = _sample(tool)
        _PreCheckPF.sent.clear()
        got = caps["udc_write"](c.operation_id, "1", out, cdp_port=9999,
                                confirm=True, verify=False)
        assert got["status"] == "LIVE_ATTEMPTED", (tool, c.operation_id, got)
        path, payload = _PreCheckPF.sent[-1]
        expect = out["body"] if c.builder_output == "envelope" else out
        assert not ({"note", "unknowns", "readonly_plan", "scopeNote", "verifyNote",
                     "operation", "schema"} & set(expect)), (
            f"{tool} 的 payload 混进了壳键：{sorted(set(expect))}")
        # GraphQL 契约：裸 body 由 udc_write 包成查询信封；信封构造器原样发
        if "graphql?" in c.path and not expect.get("query"):
            op = c.path.split("graphql?", 1)[1].split("&", 1)[0]
            assert payload["variables"]["params0"] == expect, (tool, c.operation_id)
            assert op in payload["query"], (tool, c.operation_id)
        else:
            assert payload == expect, (tool, c.operation_id)


def test_udc_write_env_resolves_session_without_host_cookie(monkeypatch):
    import components.platform_operations.token_auth as ta_mod
    import components.platform_operations.write_executor as we_mod

    monkeypatch.setattr(ta_mod, "session_for_env",
                        lambda env: {"ok": True, "env": env, "host": "https://h.example.net",
                                     "cookie": "SY_ACCESS_TOKEN=t; TK_EXP=4102444800; SY_UID=u", "source": "auth_token"})

    class _Ev:
        ok = True
        response_body = {"code": "BOOT_0000", "status": 0, "data": {"content": 1}}
        readback = None
        readback_ok = False

        def to_dict(self):
            return {"ok": True}

    class _FakeExec:
        sent = []

        def __init__(self, host, headers, **kw):
            _FakeExec.sent.append((host, headers))

        def read_post(self, q, b):
            return {"code": "BOOT_0000", "data": {"content": 1}}

        def execute(self, operation, path, payload, application_id=None):
            return _Ev()

    monkeypatch.setattr(we_mod, "WriteExecutor", _FakeExec)
    caps = _cap()
    got = caps["udc_write"]("udc.enum.create", "1", {"name": "x", "code": "c"},
                            env="fake-env", confirm=True, verify=False)
    assert got["status"] == "LIVE_ATTEMPTED", got
    assert _FakeExec.sent and _FakeExec.sent[0][0] == "https://h.example.net"
    assert "Cookie" in _FakeExec.sent[0][1]
