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
