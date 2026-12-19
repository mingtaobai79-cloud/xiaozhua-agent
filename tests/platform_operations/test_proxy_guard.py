"""proxy_guard：访问 test2 前拦「系统代理还开着」（2026-12-16/17 实测 403 根因）。"""
import sys
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
sys.path.insert(0, str(ROOT))

from components.platform_operations import proxy_guard as pg  # noqa: E402

PROXY = {"http": "http://127.0.0.1:12450", "https": "http://127.0.0.1:12450",
         "ftp": "http://127.0.0.1:12450"}


@pytest.fixture
def proxy_on(monkeypatch):
    """把宿主代理「开」起来（不依赖本机真实设置），并去掉测试默认的逃生阀。"""
    monkeypatch.delenv("XIAOZHUA_ALLOW_PROXY", raising=False)
    monkeypatch.setattr(urllib.request, "getproxies", lambda: dict(PROXY))


@pytest.fixture
def proxy_off(monkeypatch):
    monkeypatch.delenv("XIAOZHUA_ALLOW_PROXY", raising=False)
    monkeypatch.setattr(urllib.request, "getproxies", lambda: {})


# ---------------------------------------------------------------- proxy_guard 纯函数
def test_proxy_on_non_local_host_is_blocked_with_proxy_address(proxy_on):
    reason = pg.proxy_guard("https://test2.example-corp.example.test")
    assert reason and "http://127.0.0.1:12450" in reason
    assert "系统代理" in reason and "XIAOZHUA_ALLOW_PROXY" in reason
    assert "未发送任何请求" in reason


def test_proxy_off_passes(proxy_off):
    assert pg.proxy_guard("https://test2.example-corp.example.test") is None


def test_allow_env_escape_hatch(proxy_on, monkeypatch):
    monkeypatch.setenv("XIAOZHUA_ALLOW_PROXY", "1")
    assert pg.proxy_guard("https://test2.example-corp.example.test") is None


def test_env_proxy_style_dict_also_blocked(proxy_on, monkeypatch):
    """getproxies() 还会读 HTTP_PROXY/HTTPS_PROXY 环境变量；只有 https 也拦。"""
    monkeypatch.setattr(urllib.request, "getproxies", lambda: {"https": "http://10.0.0.9:8080"})
    reason = pg.proxy_guard("https://platform.example.test")
    assert reason and "http://10.0.0.9:8080" in reason


@pytest.mark.parametrize("host", [
    "http://localhost:9222", "localhost", "http://127.0.0.1:9222", "127.0.0.1",
    "http://[::1]:9222", "::1", "http://example.invalid", "https://test2.example.com",
])
def test_local_and_doc_reserved_hosts_pass_even_with_proxy(proxy_on, host):
    assert pg.proxy_guard(host) is None, host


# ---------------------------------------------------------------- udc_write 两通道一包未发
class _ExplodingPF:
    def __init__(self, *a, **k):
        raise AssertionError("cdp 通道不该被创建/发包")

    def post(self, *a, **k):
        raise AssertionError("不该发 POST")

    def get(self, *a, **k):
        raise AssertionError("不该发 GET")

    def close(self):
        pass


class _ExplodingExec:
    def __init__(self, *a, **k):
        raise AssertionError("host+cookie 通道不该被创建/发包")


def _rule_dto():
    return {"appId": "900", "name": "r1", "type": "ENTITY_RULE", "dataSchema": "{}", "state": 20}


def test_udc_write_cdp_channel_blocked_before_any_packet(proxy_on, monkeypatch):
    import components.transport.page_fetch as pf_mod
    from xiaozhua_host_bootstrap import bootstrap
    monkeypatch.setattr(pf_mod, "PageFetch", _ExplodingPF)
    caps = bootstrap(allow_network=False, credential_file=None)
    got = caps["udc_write"]("udc.entity.attribute.create", "900", {"id": "1"}, cdp_port=9222,
                            confirm=True)
    assert got["status"] == "BLOCKED_PROXY_ON", got
    assert got["operation"] == "udc.entity.attribute.create"
    assert "http://127.0.0.1:12450" in got["note"]
    assert "verification" not in got or got.get("verification") is None


def test_udc_write_host_cookie_channel_blocked_before_any_packet(proxy_on, monkeypatch):
    import components.platform_operations.write_executor as we_mod
    from xiaozhua_host_bootstrap import bootstrap
    monkeypatch.setattr(we_mod, "WriteExecutor", _ExplodingExec)
    caps = bootstrap(allow_network=False, credential_file=None)
    got = caps["udc_write"]("udc.entity.attribute.create", "900", {"id": "1"},
                            host="https://platform.example.test", cookie="SY_ACCESS_TOKEN=x",
                            confirm=True)
    assert got["status"] == "BLOCKED_PROXY_ON", got


def test_udc_write_pre_check_also_blocked_before_check_schema(proxy_on, monkeypatch):
    """两步契约的 pre_check（checkSchema）也不能先发包（否则 403 会被误报成 CHECK_UNKNOWN）。"""
    import components.transport.page_fetch as pf_mod
    from xiaozhua_host_bootstrap import bootstrap
    monkeypatch.setattr(pf_mod, "PageFetch", _ExplodingPF)
    caps = bootstrap(allow_network=False, credential_file=None)
    got = caps["udc_write"]("udc.entity.rule.publish", "900", _rule_dto(), cdp_port=9222, confirm=True)
    assert got["status"] == "BLOCKED_PROXY_ON", got


def test_udc_write_allowed_when_proxy_off(proxy_off, monkeypatch):
    import components.transport.page_fetch as pf_mod
    from xiaozhua_host_bootstrap import bootstrap

    class _PF:
        sent = []

        def __init__(self, *a, **k):
            pass

        def post(self, path, body, **k):
            _PF.sent.append(path)
            return {"status": 200, "json": {"code": "BOOT_0000", "status": 0,
                                            "data": {"content": "-99"}}}

        def get(self, path, **k):
            return {"status": 200, "json": {"code": "BOOT_0000", "status": 0,
                                            "data": {"content": {"id": "-99"}}}}

        def close(self):
            pass

    monkeypatch.setattr(pf_mod, "PageFetch", _PF)
    caps = bootstrap(allow_network=False, credential_file=None)
    got = caps["udc_write"]("udc.entity.attribute.create", "900", {"id": "1"}, cdp_port=9222,
                            confirm=True)
    assert got["status"] == "LIVE_ATTEMPTED", got
    assert _PF.sent == ["/service/udc/entity/attribute"]


# ---------------------------------------------------------------- token_auth.acquire_session
def test_acquire_session_blocked_when_proxy_on(proxy_on):
    from components.platform_operations.token_auth import acquire_session

    def tr(*a, **k):
        raise AssertionError("不该发登录请求")

    out = acquire_session("https://platform.example.test", "u", "s3cr3t-PW", transport=tr)
    assert out["ok"] is False and out["status"] == "BLOCKED_PROXY_ON"
    assert "http://127.0.0.1:12450" in out["reason"]
    assert out["cookies"] == {} and "s3cr3t-PW" not in str(out)
