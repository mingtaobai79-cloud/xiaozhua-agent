"""PageFetch.get：cdp 通道的只读能力，写后回读靠它。不连真浏览器，只验表达式与解析。

PageFetch.__init__ 会立刻 _connect()（真机通道要尽早失败，生产语义不动）；
单元测试里把 _connect 替换成空实现，构造器就不再发网络请求。
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
sys.path.insert(0, str(ROOT))

from components.transport.page_fetch import PageFetch  # noqa: E402

TEST_HOST = "https://<test-host>/main/portal"


@pytest.fixture(autouse=True)
def _no_cdp_connect(monkeypatch):
    """只替换构造期连接——不连真浏览器，也不改生产的立即连接语义。"""
    monkeypatch.setattr(PageFetch, "_connect", lambda self: None)


def _fake(seen):
    def _eval(expr):
        seen.append(expr)
        return {"status": 200, "len": 42, "body": '{"code":"BOOT_0000","data":{"content":{"id":1}}}'}
    return _eval


def test_get_uses_get_method_and_keeps_credentials():
    seen = []
    pf = PageFetch(9222)
    pf._eval = _fake(seen)          # 不连浏览器
    pf._page_url = TEST_HOST
    out = pf.get("/service/udc/entity/1")
    assert "method:'GET'" in seen[0] and "credentials:'include'" in seen[0]
    assert "/service/udc/entity/1" in seen[0]
    assert out["json"]["code"] == "BOOT_0000"
    assert out["status"] == 200


def test_get_absolute_url_passes_through():
    seen = []
    pf = PageFetch(9222)
    pf._eval = _fake(seen)
    pf.get("https://other.example/x")
    assert "https://other.example/x" in seen[0]


def test_request_rejects_non_dict_reply():
    pf = PageFetch(9222)
    pf._eval = lambda expr: "boom"
    assert pf._request("x")["status"] == -1


def test_post_and_get_share_parser():
    seen = []
    pf = PageFetch(9222)
    pf._eval = _fake(seen)
    pf._page_url = TEST_HOST
    pf.post("/service/udc/entity", {"a": 1})
    assert "method:'POST'" in seen[0]
    assert 'a' in seen[0] and 'Content-Type' in seen[0]
