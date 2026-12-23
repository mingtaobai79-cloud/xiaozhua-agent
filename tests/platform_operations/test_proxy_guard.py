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


def _patch_proxies(monkeypatch, registry: dict, environment: dict | None = None):
    monkeypatch.setattr(urllib.request, "getproxies_registry", lambda: dict(registry),
                        raising=False)
    monkeypatch.setattr(urllib.request, "getproxies_environment",
                        lambda: dict(environment or {}), raising=False)


@pytest.fixture
def proxy_on(monkeypatch):
    """把宿主代理「开」起来（不依赖本机真实设置），并去掉测试默认的逃生阀。"""
    monkeypatch.delenv("XIAOZHUA_ALLOW_PROXY", raising=False)
    _patch_proxies(monkeypatch, PROXY)


@pytest.fixture
def proxy_off(monkeypatch):
    monkeypatch.delenv("XIAOZHUA_ALLOW_PROXY", raising=False)
    _patch_proxies(monkeypatch, {})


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
    """HTTP_PROXY/HTTPS_PROXY 环境变量也要拦；只有 https 也拦。"""
    _patch_proxies(monkeypatch, {}, {"https": "http://10.0.0.9:8080"})
    reason = pg.proxy_guard("https://platform.example.test")
    assert reason and "http://10.0.0.9:8080" in reason


def test_allow_proxy_zero_does_not_shadow_registry_proxy(proxy_on, monkeypatch):
    """★ 回归（claude 抓到的边界 bug）：XIAOZHUA_ALLOW_PROXY=0 不是逃生阀，也不能把代理「遮没」。

    urllib 的 getproxies_environment() 会把 *_proxy 结尾的环境变量当代理条目 →
    ALLOW_PROXY=0 会产出 {"xiaozhua_allow": "0"} 的非空 dict，Windows 版 getproxies()
    因此直接返回它、**不再读注册表** → 旧实现读到 http/https 都空就放行了。
    """
    monkeypatch.setenv("XIAOZHUA_ALLOW_PROXY", "0")
    _patch_proxies(monkeypatch, PROXY, {"xiaozhua_allow": "0"})
    reason = pg.proxy_guard("https://platform.example.test")
    assert reason and "http://127.0.0.1:12450" in reason, "ALLOW=0 时仍必须拦住"


@pytest.mark.parametrize("val", ["", "0", "false", "no", "off"])
def test_falsy_allow_values_do_not_enable_escape_hatch(proxy_on, monkeypatch, val):
    monkeypatch.setenv("XIAOZHUA_ALLOW_PROXY", val)
    _patch_proxies(monkeypatch, PROXY, {"xiaozhua_allow": val} if val else {})
    assert pg.proxy_guard("https://platform.example.test"), f"{val!r} 不该放开"


def test_real_getproxies_environment_shadow_is_filtered():
    """用真 urllib 函数复现遮蔽：env 里只有 xiaozhua_allow_proxy 时，注册表代理仍要被读到。"""
    real_env = urllib.request.getproxies_environment
    real_reg = getattr(urllib.request, "getproxies_registry", None)
    if real_reg is None:
        pytest.skip("非 Windows：没有 getproxies_registry")
    import os as _os
    saved = _os.environ.pop("XIAOZHUA_ALLOW_PROXY", None)
    try:
        _os.environ["XIAOZHUA_ALLOW_PROXY"] = "0"
        raw_env = real_env()
        assert "xiaozhua_allow" in raw_env, "urllib 真会把 ALLOW_PROXY 当代理条目（bug 的来源）"
        det = pg._detect_proxies()
        assert "xiaozhua_allow" not in det, "过滤后不许留非 http/https 键"
    finally:
        _os.environ.pop("XIAOZHUA_ALLOW_PROXY", None)
        if saved is not None:
            _os.environ["XIAOZHUA_ALLOW_PROXY"] = saved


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


def test_proxy_bypass_override_host_passes(proxy_on, monkeypatch):
    """注册表 ProxyOverride 白名单里的主机不走代理：proxy_guard 放行。"""
    monkeypatch.setattr(pg, "_bypass_patterns",
                        lambda: ["<local>", "lowcode-test2.changhongit.com", "*.example-corp.test"])
    assert pg.proxy_guard("https://lowcode-test2.changhongit.com") is None
    assert pg.proxy_guard("https://a.example-corp.test") is None
    assert pg.proxy_guard("https://other.example-corp.test") is None
    assert pg.proxy_guard("https://example-corp.test") is None
    assert pg.proxy_guard("https://github.com")
