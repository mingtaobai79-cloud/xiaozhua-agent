"""写后回读校验：判定必须是「按 id 回读对上了」，不能靠 HTTP 200 蒙。"""
import sys
from pathlib import Path

ROOT = Path(__file__).parents[2]
sys.path.insert(0, str(ROOT))

from components.platform_operations.models import UdcOperationContract, OperationStatus
from components.platform_operations.registry import UdcOperationRegistry
from components.platform_operations.verify import run_readback, write_content

SPEC = {"path": "/service/udc/entity/{id}", "id_from": "content", "expect": "exists"}


def _contract(**kw):
    base = dict(operation_id="x", method="POST", path="/x", request_type="T",
                response_type="R", status=OperationStatus.OBSERVED, write=True,
                readback=SPEC)
    base.update(kw)
    return UdcOperationContract(**base)


def _body(content=None, code="BOOT_0000"):
    return {"code": code, "status": 0, "data": {"content": content}}


def test_exists_hit_is_verified():
    got = run_readback(_contract(), response_body=_body(123), request_body={},
                       fetch=lambda p: _body({"id": 123}))
    assert got["status"] == "VERIFIED" and got["path"] == "/service/udc/entity/123"


def test_exists_miss_is_mismatch():
    got = run_readback(_contract(), response_body=_body(123), request_body={},
                       fetch=lambda p: _body(None, code="UDC_ENTITY_0007"))
    assert got["status"] == "MISMATCH" and got["present"] is False


def test_absent_after_delete_is_verified():
    spec = dict(SPEC, id_from="request:id", expect="absent")
    got = run_readback(_contract(readback=spec), response_body=_body(None),
                       request_body={"id": 9}, fetch=lambda p: _body(None))
    assert got["status"] == "VERIFIED" and got["target_id"] == "9"


def test_absent_but_still_present_is_mismatch():
    spec = dict(SPEC, id_from="request:id", expect="absent")
    got = run_readback(_contract(readback=spec), response_body=_body(None),
                       request_body={"id": 9}, fetch=lambda p: _body({"id": 9}))
    assert got["status"] == "MISMATCH"


def test_no_spec_is_skipped_not_verified():
    got = run_readback(_contract(readback=None), response_body=_body(1),
                       request_body={}, fetch=lambda p: _body(1))
    assert got["status"] == "SKIPPED"


def test_channel_without_readback_is_skipped():
    got = run_readback(_contract(), response_body=_body(1), request_body={}, fetch=None)
    assert got["status"] == "SKIPPED" and "传输" in got["reason"]


def test_readback_error_is_failure_not_pass():
    def boom(p):
        raise RuntimeError("connection refused")
    got = run_readback(_contract(), response_body=_body(1), request_body={}, fetch=boom)
    assert got["status"] == "FAILED"


def test_graphql_inner_content_is_read():
    body = {"traceId": "t", "data": {"udcEntityPost": {"code": "BOOT_0000", "status": 0,
                                                       "data": {"content": "777"}}}}
    assert write_content(body) == "777"


def test_request_id_from_graphql_variables():
    spec = dict(SPEC, id_from="request:field_id", expect="absent")
    got = run_readback(_contract(readback=spec), response_body=_body(None),
                       request_body={"variables": {"body": {"field_id": "f1"}}},
                       fetch=lambda p: _body(None))
    assert got["status"] == "VERIFIED" and got["target_id"] == "f1"


def test_registry_marks_entity_create_with_readback():
    c = UdcOperationRegistry.default().get("udc.entity.create")
    assert c.readback and c.readback["expect"] == "exists"
