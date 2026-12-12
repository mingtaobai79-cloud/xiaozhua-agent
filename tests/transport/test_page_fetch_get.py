"""PageFetch.get：cdp 通道的只读能力，写后回读靠它。不连真浏览器，只验表达式与解析。"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).parents[2]
sys.path.insert(0, str(ROOT))

from components.transport.page_fetch import PageFetch  # noqa: E402


def _fake(seen):
    def _eval(expr):
        seen.append(expr)
        return {"status": 200, "len": 42, "body": '{"code":"BOOT_0000","data":{"content":{"id":1}}}'}
    return _eval


def test_get_uses_get_method_and_keeps_credentials():
    seen = []
    pf = PageFetch(9222)
    pf._eval = _fake(seen)          # 不连浏览器
    pf._page_url = "https://lowcode-test2.changhongit.com/main/portal"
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
    pf._page_url = "https://lowcode-test2.changhongit.com/main/portal"
    pf.post("/service/udc/entity", {"a": 1})
    assert "method:'POST'" in seen[0]
    assert 'a' in seen[0] and 'Content-Type' in seen[0]
