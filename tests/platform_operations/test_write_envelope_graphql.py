"""写执行器的信封判据：REST 与 GraphQL 两种形态都必须认对。

2026-12-12 实测：GraphQL 业务码在 data.<rootField> 内层，只看顶层 status
会把 UDC_ENTITY_0007（其实第一次已删成功）读成 "业务失败"。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).parents[2]
sys.path.insert(0, str(ROOT))

from components.platform_operations.write_executor import WriteExecutor


def test_rest_envelope_ok():
    ok, code, status, trace = WriteExecutor._envelope(
        {"code": "BOOT_0000", "status": 0, "traceId": "t1", "data": {"content": 5}})
    assert ok and code == "BOOT_0000" and status == 0 and trace == "t1"


def test_rest_envelope_business_failure():
    ok, code, status, _ = WriteExecutor._envelope(
        {"code": "UDC_APP_0001", "status": 2, "data": None})
    assert not ok and code == "UDC_APP_0001" and status == 2


def test_graphql_envelope_ok_reads_inner():
    ok, code, status, trace = WriteExecutor._envelope(
        {"traceId": "t2", "data": {"udcEntityDeletePost": {
            "code": "BOOT_0000", "status": 0, "message": "SUCCESS",
            "data": {"content": 1}}}})
    assert ok and status == 0 and trace == "t2"


def test_graphql_envelope_entity_missing_is_failure():
    ok, code, status, _ = WriteExecutor._envelope(
        {"traceId": "t3", "data": {"udcEntityDeletePost": {
            "code": "UDC_ENTITY_0007", "status": 2, "message": "Entity does not exist"}}})
    assert not ok and code == "UDC_ENTITY_0007" and status == 2


def test_http_200_alone_is_not_success():
    ok, _, _, _ = WriteExecutor._envelope({"data": {"content": 1}})
    assert not ok
