"""run_readback 的 POST 列表面规格。

判据：列表里按 match.field == value 精确命中即 VERIFIED；找不到即 MISMATCH；
规格缺必填字段 / 占位符解析不出 / 通道不支持 POST → SKIPPED；响应里没有列表 → FAILED。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).parents[2]
sys.path.insert(0, str(ROOT))

from components.platform_operations.models import OperationStatus, UdcOperationContract  # noqa: E402
from components.platform_operations.verify import run_readback  # noqa: E402

LIST_SPEC = {
    "method": "POST",
    "path": "/service/udc/udc-enum/list",
    "body": {"appId": "$app_id"},
    "match": {"field": "id", "from": "response", "value": "$content"},
    "expect": "exists",
}


def _contract(spec):
    return UdcOperationContract("x", "POST", "/x", "T", "R", OperationStatus.OBSERVED, True,
                                readback=spec)


def _write_body(content=None):
    return {"code": "BOOT_0000", "status": 0, "data": {"content": content}}


def _list_body(items):
    return {"code": "BOOT_0000", "status": 0, "data": {"content": items}}


def _run(spec=LIST_SPEC, *, content="77", items=None, post=None, request_body=None,
         application_id="900"):
    if post is None:
        post = lambda p, b: _list_body(items if items is not None else [])
    return run_readback(_contract(spec), response_body=_write_body(content),
                        request_body=request_body or {}, fetch=None, post=post,
                        application_id=application_id)


def test_list_hit_is_verified_and_body_uses_app_id():
    seen = {}

    def post(path, body):
        seen["path"], seen["body"] = path, body
        return _list_body([{"id": "77", "code": "SmokeEnum"}, {"id": "78"}])

    got = _run(post=post)
    assert got["status"] == "VERIFIED" and got["present"] is True
    assert got["match"] == {"field": "id", "value": "77"} and got["list_len"] == 2
    assert seen == {"path": "/service/udc/udc-enum/list", "body": {"appId": "900"}}


def test_list_miss_is_mismatch():
    got = _run(items=[{"id": "78"}])
    assert got["status"] == "MISMATCH" and got["present"] is False


def test_list_absent_after_delete_is_verified():
    spec = dict(LIST_SPEC, expect="absent")
    got = _run(spec=spec, items=[{"id": "78"}])
    assert got["status"] == "VERIFIED" and got["present"] is False


def test_list_absent_but_still_present_is_mismatch():
    spec = dict(LIST_SPEC, expect="absent")
    got = _run(spec=spec, items=[{"id": "77"}])
    assert got["status"] == "MISMATCH"


def test_missing_required_spec_field_is_skipped_with_reason():
    for drop in ("path", "body", "match"):
        spec = {k: v for k, v in LIST_SPEC.items() if k != drop}
        got = _run(spec=spec, items=[{"id": "77"}])
        assert got["status"] == "SKIPPED", drop
        assert drop in got["reason"] or "match" in got["reason"], got["reason"]


def test_match_missing_subfield_is_skipped():
    spec = dict(LIST_SPEC, match={"field": "id", "from": "response"})
    got = _run(spec=spec, items=[{"id": "77"}])
    assert got["status"] == "SKIPPED" and "match.value" in got["reason"]


def test_match_from_illegal_is_skipped():
    spec = dict(LIST_SPEC, match=dict(LIST_SPEC["match"], **{"from": "guess"}))
    got = _run(spec=spec, items=[{"id": "77"}])
    assert got["status"] == "SKIPPED" and "from" in got["reason"]


def test_channel_without_post_is_skipped():
    got = run_readback(_contract(LIST_SPEC), response_body=_write_body("77"),
                       request_body={}, fetch=lambda p: {}, post=None,
                       application_id="900")
    assert got["status"] == "SKIPPED" and "POST" in got["reason"]


def test_unresolvable_placeholder_is_skipped_not_guessed():
    got = _run(application_id=None, items=[{"id": "77"}])
    assert got["status"] == "SKIPPED" and "占位符" in got["reason"]
    got2 = _run(content=None, items=[{"id": None}])
    assert got2["status"] == "SKIPPED" and "占位符" in got2["reason"]


def test_unknown_placeholder_is_skipped():
    spec = dict(LIST_SPEC, body={"appId": "$mystery"})
    got = _run(spec=spec, items=[{"id": "77"}])
    assert got["status"] == "SKIPPED"


def test_response_without_list_is_failed_not_pass():
    got = _run(post=lambda p, b: {"code": "BOOT_0000", "data": {"content": {"id": "77"}}})
    assert got["status"] == "FAILED" and "列表" in got["reason"]


def test_post_error_is_failed():
    def boom(p, b):
        raise RuntimeError("connection refused")
    got = _run(post=boom)
    assert got["status"] == "FAILED" and "connection refused" in got["reason"]


def test_request_placeholder_reads_graphql_variables_body():
    spec = dict(LIST_SPEC, body={"appId": "$app_id", "code": "$request.code"},
                match={"field": "code", "from": "request", "value": "$request.code"})
    seen = {}

    def post(path, body):
        seen["body"] = body
        return _list_body([{"code": "SmokeEnum"}])

    got = _run(spec=spec, post=post, request_body={"variables": {"body": {"code": "SmokeEnum"}}})
    assert got["status"] == "VERIFIED"
    assert seen["body"] == {"appId": "900", "code": "SmokeEnum"}


def test_missing_path_on_get_spec_is_skipped():
    got = run_readback(_contract({"id_from": "content", "expect": "exists"}),
                       response_body=_write_body("1"), request_body={},
                       fetch=lambda p: _write_body({"id": "1"}))
    assert got["status"] == "SKIPPED" and "path" in got["reason"]


DUAL_SPEC = {
    "method": "POST",
    "path": "/service/udc/graphql?udcEnumSearchNoPagePost",
    "body": {"query": "q", "variables": {"params0": {"params": {"appId": "$app_id"}}}},
    "match": [
        {"field": "id", "from": "response", "value": "$content"},
        {"field": "code", "from": "request", "value": "$request.code"},
    ],
    "expect": "exists",
}


def _write_req(code="xzhAuditEnum_1"):
    return {"query": "m", "variables": {"params0": {"code": code, "name": "{}"}}}


def test_dual_condition_both_hit_is_verified():
    got = run_readback(_contract(DUAL_SPEC), response_body=_write_body("-63"),
                       request_body=_write_req(), fetch=None,
                       post=lambda p, b: _list_body([{"id": "-63", "code": "xzhAuditEnum_1"}]),
                       application_id="900")
    assert got["status"] == "VERIFIED"
    assert got["match"] == [{"field": "id", "value": "-63"},
                            {"field": "code", "value": "xzhAuditEnum_1"}]


def test_dual_condition_id_hit_but_code_differs_is_mismatch():
    """同一 id 但 code 不是写入请求里那个 → 不算命中（防 id 回显但覆盖了别的记录）。"""
    got = run_readback(_contract(DUAL_SPEC), response_body=_write_body("-63"),
                       request_body=_write_req("xzhAuditEnum_1"), fetch=None,
                       post=lambda p, b: _list_body([{"id": "-63", "code": "OTHER"}]),
                       application_id="900")
    assert got["status"] == "MISMATCH" and got["present"] is False


def test_dual_condition_code_on_different_item_does_not_count():
    """id 在一条、code 在另一条 → 没有同一条同时命中 → MISMATCH。"""
    items = [{"id": "-63", "code": "OTHER"}, {"id": "999", "code": "xzhAuditEnum_1"}]
    got = run_readback(_contract(DUAL_SPEC), response_body=_write_body("-63"),
                       request_body=_write_req(), fetch=None,
                       post=lambda p, b: _list_body(items), application_id="900")
    assert got["status"] == "MISMATCH"


def test_request_placeholder_reads_variables_params0_wrapper():
    seen = {}

    def post(p, b):
        seen["body"] = b
        return _list_body([{"id": "-63", "code": "xzhAuditEnum_1"}])

    got = run_readback(_contract(DUAL_SPEC), response_body=_write_body("-63"),
                       request_body=_write_req(), fetch=None, post=post,
                       application_id="900")
    assert got["status"] == "VERIFIED"
    assert seen["body"]["variables"]["params0"]["params"] == {"appId": "900"}


def test_match_list_with_missing_subfield_is_skipped():
    spec = dict(DUAL_SPEC, match=[{"field": "id", "from": "response"}])
    got = _run(spec=spec, items=[{"id": "77"}])
    assert got["status"] == "SKIPPED" and "match[0].value" in got["reason"]


def test_registry_enum_create_readback_is_verified_against_sample_shape():
    """登记在 udc.enum.create 上的规格：GraphQL per-app 面 + id/code 双条件 + params 包裹。"""
    from components.platform_operations.registry import UdcOperationRegistry
    c = UdcOperationRegistry.default().get("udc.enum.create")
    spec = c.readback
    assert spec["method"] == "POST"
    assert spec["path"] == "/service/udc/graphql?udcEnumSearchNoPagePost"
    assert spec["body"]["variables"]["params0"]["params"] == {"appId": "$app_id"}
    conds = spec["match"]
    assert [x["field"] for x in conds] == ["id", "code"]
    seen = {}

    def post(p, b):
        seen["b"] = b
        return {"traceId": "t", "data": {"data0": {"code": "BOOT_0000", "status": 0,
                                                    "data": {"content": [{"id": "-63", "code": "C1"}]}}}}

    got = run_readback(c, response_body=_write_body("-63"), request_body=_write_req("C1"),
                       fetch=None, post=post, application_id="900")
    assert got["status"] == "VERIFIED" and got["list_len"] == 1
    assert seen["b"]["variables"]["params0"]["params"]["appId"] == "900"


def _gql_obj(content):
    return {"traceId": "t", "data": {"data0": {"code": "BOOT_0000", "status": 0,
                                               "data": {"content": content}}}}


EVENT_SPEC = {
    "method": "POST",
    "path": "/service/udc/graphql?udcEventGet",
    "body": {"query": "q", "variables": {"params0": {"appId": "$app_id", "id": "$content"}}},
    "kind": "object",
    "match": [
        {"field": "id", "from": "response", "value": "$content"},
        {"field": "name", "from": "request", "value": "$request.name"},
    ],
    "expect": "exists",
}


def _event_req(name="xzhAuditEvent_1"):
    return {"query": "m", "variables": {"params0": {"appId": "900", "name": name}}}


def test_object_kind_hit_is_verified():
    seen = {}

    def post(p, b):
        seen["b"] = b
        return _gql_obj({"id": "-4147742498941120163", "name": "xzhAuditEvent_1",
                         "source": "MICRO_FLOW", "publishState": "UNPUBLISH"})

    got = run_readback(_contract(EVENT_SPEC), response_body=_write_body("-4147742498941120163"),
                       request_body=_event_req(), fetch=None, post=post, application_id="900")
    assert got["status"] == "VERIFIED" and got["kind"] == "object" and got["hit"] is True
    assert seen["b"]["variables"]["params0"] == {"appId": "900", "id": "-4147742498941120163"}


def test_object_kind_name_mismatch_is_mismatch():
    got = run_readback(_contract(EVENT_SPEC), response_body=_write_body("-4147742498941120163"),
                       request_body=_event_req("xzhAuditEvent_1"), fetch=None,
                       post=lambda p, b: _gql_obj({"id": "-4147742498941120163", "name": "OTHER"}),
                       application_id="900")
    assert got["status"] == "MISMATCH" and got["hit"] is False


DELETED_EVENT = {"appId": "900", "id": "-4147742498941120163"}
EVENT_DELETE_RB = {
    "method": "POST",
    "path": "/service/udc/graphql?udcEventGet",
    "body": {"query": "q", "variables": {"params0": {"appId": "$app_id", "id": "$request.id"}}},
    "kind": "object",
    "match": {"field": "id", "from": "request", "value": "$request.id"},
    "expect": "absent",
}


def test_object_kind_null_content_after_delete_is_absent_verified():
    """删后回读：请求是 delete body（id 在请求里），响应 content=null -> absent VERIFIED。"""
    seen = {}

    def post(p, b):
        seen["b"] = b
        return _gql_obj(None)

    got = run_readback(_contract(EVENT_DELETE_RB), response_body={"code": "BOOT_0000", "status": 0,
                                                                  "data": {"content": 1}},
                       request_body=DELETED_EVENT, fetch=None, post=post,
                       application_id="900")
    assert got["status"] == "VERIFIED" and got["present"] is False
    assert seen["b"]["variables"]["params0"]["id"] == "-4147742498941120163"


def test_object_kind_still_present_after_delete_is_mismatch():
    got = run_readback(_contract(EVENT_DELETE_RB), response_body=_write_body(1),
                       request_body=DELETED_EVENT, fetch=None,
                       post=lambda p, b: _gql_obj({"id": "-4147742498941120163",
                                                   "name": "xzhAuditEvent_1"}),
                       application_id="900")
    assert got["status"] == "MISMATCH" and got["present"] is True


def test_object_kind_response_without_content_key_is_failed():
    got = run_readback(_contract(EVENT_SPEC), response_body=_write_body("-1"),
                       request_body=_event_req(), fetch=None,
                       post=lambda p, b: {"traceId": "t", "data": {"data0": {"code": "BOOT_0000"}}},
                       application_id="900")
    assert got["status"] == "FAILED" and "content" in got["reason"]


def test_registry_event_and_refer_readback_specs_work_on_sample_shapes():
    from components.platform_operations.registry import UdcOperationRegistry
    reg = UdcOperationRegistry.default().all()
    ev = reg["udc.event.create"].readback
    assert ev["kind"] == "object" and ev["path"].endswith("udcEventGet")
    assert [c["field"] for c in ev["match"]] == ["id", "name"]
    got = run_readback(reg["udc.event.create"],
                       response_body=_write_body("-4147742498941120163"),
                       request_body=_event_req(), fetch=None,
                       post=lambda p, b: _gql_obj({"id": "-4147742498941120163",
                                                   "name": "xzhAuditEvent_1"}),
                       application_id="900")
    assert got["status"] == "VERIFIED"

    rf = reg["udc.refer.config.create"].readback
    assert rf["path"].endswith("udcReferConfigGroupListPost")
    assert rf["body"]["variables"]["params0"]["params"] == {"appId": "$app_id"}
    assert [c["field"] for c in rf["match"]] == ["id", "caption"]
    req = {"query": "m", "variables": {"params0": {"appId": "900", "caption": "参照样本"}}}
    got2 = run_readback(reg["udc.refer.config.create"],
                        response_body=_write_body("957581712659522171"), request_body=req,
                        fetch=None,
                        post=lambda p, b: _gql_obj([{"id": "957581712659522171",
                                                     "caption": "参照样本"}]),
                        application_id="900")
    assert got2["status"] == "VERIFIED"


def test_registry_event_and_refer_delete_readbacks_verify_absent():
    from components.platform_operations.registry import UdcOperationRegistry
    reg = UdcOperationRegistry.default().all()
    ev = reg["udc.event.delete"]
    assert ev.readback["kind"] == "object" and ev.readback["expect"] == "absent"
    got = run_readback(ev, response_body={"code": "BOOT_0000", "status": 0, "data": {"content": 1}},
                       request_body={"appId": "900", "id": "-77"}, fetch=None,
                       post=lambda p, b: _gql_obj(None), application_id="900")
    assert got["status"] == "VERIFIED" and got["present"] is False

    rf = reg["udc.refer.config.delete"]
    assert rf.readback["expect"] == "absent"
    got2 = run_readback(rf, response_body={"code": "BOOT_0000", "status": 0, "data": {"content": 1}},
                        request_body={"groupId": "957581712659522171"}, fetch=None,
                        post=lambda p, b: _gql_obj([]), application_id="900")
    assert got2["status"] == "VERIFIED" and got2["present"] is False
