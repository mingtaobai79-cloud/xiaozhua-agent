"""udc_write 路径归一 + 两条通道的回传入参。

根因回归：旧实现把以 `udc/` 开头的契约 path 拼成 `/service/udc/udc/...`（404）。
守卫：遍历全部 write 契约，归一后必须以 `/service/` 开头且不含 `/udc/udc/`。
"""
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).parents[2]
sys.path.insert(0, str(ROOT))

from components.platform_operations.registry import UdcOperationRegistry  # noqa: E402
from xiaozhua_host_bootstrap import bootstrap, udc_write_path  # noqa: E402

LIST_RB = {
    "method": "POST",
    "path": "/service/udc/udc-enum/list",
    "body": {"appId": "$app_id"},
    "match": {"field": "id", "from": "response", "value": "$content"},
    "expect": "exists",
}


def test_normalization_three_forms():
    assert udc_write_path("udc/microflow/create") == "/service/udc/microflow/create"
    assert udc_write_path("/udc/entity") == "/service/udc/entity"
    assert udc_write_path("udc-runtime/deploy-normal") == "/service/udc/udc-runtime/deploy-normal"
    assert udc_write_path("graphql?udcEnumPost") == "/service/udc/graphql?udcEnumPost"
    assert udc_write_path("/service/udc/page-info/base-info/create") == "/service/udc/page-info/base-info/create"
    assert udc_write_path("service/udc/entity") == "/service/udc/entity"


def test_three_known_paths_regression():
    assert udc_write_path("udc/microflow/create") == "/service/udc/microflow/create"
    assert udc_write_path("udc/runtime/deploy-normal") == "/service/udc/runtime/deploy-normal"
    reg = UdcOperationRegistry.default().all()
    assert udc_write_path(reg["udc.deploy.normal"].path) == "/service/udc/runtime/deploy-normal"
    assert udc_write_path(reg["udc.entity.rule.publish"].path) == "/service/udc/microflow/create"
    assert udc_write_path(reg["udc.microflow.create"].path) == "/service/udc/microflow/create"


def test_every_write_contract_normalizes_to_service_udc():
    reg = UdcOperationRegistry.default().all()
    bad = {}
    for op, c in reg.items():
        if not c.write:
            continue
        norm = udc_write_path(c.path)
        if not norm.startswith("/service/") or "/udc/udc/" in norm:
            bad[op] = (c.path, norm)
    assert not bad, f"归一后仍是坏路径：{bad}"


def test_every_contract_path_normalizes_without_double_udc():
    reg = UdcOperationRegistry.default().all()
    bad = {op: (c.path, udc_write_path(c.path)) for op, c in reg.items()
           if "/udc/udc/" in udc_write_path(c.path) or not udc_write_path(c.path).startswith("/service/")}
    assert not bad, f"有契约归一后路径不合法（读写都算）：{bad}"


class _FakePF:
    sent = []

    def __init__(self, port=0):
        pass

    def post(self, path, body, **kw):
        _FakePF.sent.append((path, body))
        return {"status": 200, "json": {"code": "BOOT_0000", "status": 0, "data": {"content": "1"}}}

    def get(self, path, **kw):
        return {"status": 200, "json": {"code": "BOOT_0000", "status": 0, "data": {"content": "1"}}}

    def close(self):
        pass


def test_cdp_channel_sends_normalized_path(monkeypatch):
    import components.transport.page_fetch as pf_mod
    _FakePF.sent = []
    monkeypatch.setattr(pf_mod, "PageFetch", _FakePF)
    caps = bootstrap(allow_network=False, credential_file=None)
    got = caps["udc_write"]("udc.microflow.create", "1", {"name": "mf", "dataSchema": "{}"},
                            cdp_port=9999, confirm=True, verify=False)
    assert got["status"] == "LIVE_ATTEMPTED", got
    assert got["path"] == "/service/udc/microflow/create"
    assert _FakePF.sent[0][0] == "/service/udc/microflow/create"


class _FakeEv:
    ok = True
    response_body = {"code": "BOOT_0000", "status": 0, "data": {"content": "77"}}

    def to_dict(self):
        return {"ok": True, "path": "x"}


class _FakeExec:
    """假 executor：不联网，但 read / read_post 走真回读引擎。"""
    last = None

    def __init__(self, *a, **k):
        self.readback = None
        self.readback_ok = None
        self.read_calls = []
        self.post_calls = []
        _FakeExec.last = self
        self.ev = _FakeEv()

    def execute(self, operation, path, payload, *, application_id=None):
        self.ev.readback = None
        self.ev.readback_ok = None
        return self.ev

    def read(self, path):
        self.read_calls.append(path)
        return {"code": "BOOT_0000", "status": 0, "data": {"content": {"id": "77"}}}

    def read_post(self, path, body):
        self.post_calls.append((path, body))
        return {"code": "BOOT_0000", "status": 0,
                "data": {"content": [{"id": "77", "code": "SmokeEnum"}]}}


def _patch_registry(monkeypatch):
    real = UdcOperationRegistry.default()
    c = replace(real.get("udc.enum.create"), readback=LIST_RB)

    class _Reg:
        def has(self, op):
            return op == "udc.enum.create"

        def get(self, op):
            return c
    monkeypatch.setattr(UdcOperationRegistry, "default", classmethod(lambda cls: _Reg()))


def test_executor_channel_passes_post_and_app_id_to_readback(monkeypatch):
    import components.platform_operations.write_executor as we_mod
    monkeypatch.setattr(we_mod, "WriteExecutor", _FakeExec)
    _patch_registry(monkeypatch)
    caps = bootstrap(allow_network=False, credential_file=None)
    got = caps["udc_write"]("udc.enum.create", "1", {"name": "SmokeEnum"},
                            host="http://example.invalid", cookie="SY_ACCESS_TOKEN=x",
                            confirm=True)
    assert got["status"] == "LIVE_ATTEMPTED", got
    ver = got["verification"]
    assert ver["status"] == "VERIFIED", f"executor 通道回读必须 VERIFIED，不是 SKIPPED：{ver}"
    assert ver["match"] == {"field": "id", "value": "77"}
    assert _FakeExec.last.post_calls == [("/service/udc/udc-enum/list", {"appId": "1"})]


def test_envelope_with_non_dict_body_is_denied(monkeypatch):
    import components.transport.page_fetch as pf_mod
    _FakePF.sent = []
    monkeypatch.setattr(pf_mod, "PageFetch", _FakePF)
    caps = bootstrap(allow_network=False, credential_file=None)
    got = caps["udc_write"]("udc.enum.create", "1",
                            {"operation": "udc.enum.create", "body": "not-a-dict"},
                            cdp_port=9999, confirm=True, verify=False)
    assert got["status"] == "DENIED" and "dict" in got["reason"], got
    assert _FakePF.sent == [], "信封 body 非 dict 时一个请求都不许发"


class _BigListPF:
    """cdp 通道：写返回 id=77，回读列表 5000 条（模拟整表几百 KB）。"""
    post_calls = []

    def __init__(self, port=0):
        pass

    def post(self, path, body, **kw):
        _BigListPF.post_calls.append((path, body, kw))
        if "graphql" in path or "create" in path:
            return {"status": 200, "json": {"code": "BOOT_0000", "status": 0, "data": {"content": "77"}}}
        items = [{"id": str(i), "name": f"e{i}"} for i in range(5000)]
        return {"status": 200, "json": {"code": "BOOT_0000", "status": 0, "data": {"content": items}}}

    def get(self, path, **kw):
        return {"status": 200, "json": {"code": "BOOT_0000", "status": 0, "data": {"content": {"id": "77"}}}}

    def close(self):
        pass


def test_cdp_readback_post_raises_response_limit(monkeypatch):
    """回读列表整表几百 KB：cdp 回读的 limit 必须比默认 200_000 大，否则 json 截断误判 FAILED。"""
    import components.transport.page_fetch as pf_mod
    _BigListPF.post_calls = []
    monkeypatch.setattr(pf_mod, "PageFetch", _BigListPF)
    _patch_registry(monkeypatch)
    caps = bootstrap(allow_network=False, credential_file=None)
    got = caps["udc_write"]("udc.enum.create", "1", {"name": "SmokeEnum"},
                            cdp_port=9999, confirm=True)
    assert got["status"] == "LIVE_ATTEMPTED", got
    assert got["verification"]["status"] == "VERIFIED", got["verification"]
    rb_calls = [c for c in _BigListPF.post_calls if c[0].endswith("/udc-enum/list")]
    assert len(rb_calls) == 1
    assert rb_calls[0][2].get("limit", 0) >= 2_000_000, rb_calls[0][2]


class WebSocketTimeoutException(Exception):
    """与 websocket-client 同名同形（这里按类名捕获，不引入该依赖）。"""


class _TimeoutPF:
    calls = 0
    closed = 0

    def __init__(self, port=0):
        pass

    def post(self, path, body, **kw):
        _TimeoutPF.calls += 1
        raise WebSocketTimeoutException("timed out")

    def get(self, *a, **k):
        raise AssertionError("超时后不应在同一连接上继续回读")

    def close(self):
        _TimeoutPF.closed += 1


def test_cdp_timeout_reports_timeout_unknown_not_failed(monkeypatch):
    """cdp 写超时 ≠ 没写（2026-12-16 实测两次超时后记录已落库）：报 TIMEOUT_UNKNOWN。"""
    import components.transport.page_fetch as pf_mod
    _TimeoutPF.calls = 0
    _TimeoutPF.closed = 0
    monkeypatch.setattr(pf_mod, "PageFetch", _TimeoutPF)
    caps = bootstrap(allow_network=False, credential_file=None)
    got = caps["udc_write"]("udc.enum.create", "1", {"name": "x"}, cdp_port=9999,
                            confirm=True)
    assert got["status"] == "TIMEOUT_UNKNOWN", got
    assert got["operation"] == "udc.enum.create" and got["path"] == "/service/udc/graphql?udcEnumPost"
    assert got["verification"] is None and got["http"] is None
    assert "回读" in got["note"] and "重发" in got["note"]
    assert _TimeoutPF.calls == 1, "只发一次，不自动重试"
    assert _TimeoutPF.closed == 1, "连接必须关掉"


class _BoomPF:
    def __init__(self, port=0):
        pass

    def post(self, path, body, **kw):
        raise RuntimeError("boom")

    def close(self):
        pass


def test_cdp_non_timeout_error_is_not_swallowed(monkeypatch):
    import components.transport.page_fetch as pf_mod
    monkeypatch.setattr(pf_mod, "PageFetch", _BoomPF)
    caps = bootstrap(allow_network=False, credential_file=None)
    try:
        caps["udc_write"]("udc.enum.create", "1", {"name": "x"}, cdp_port=9999, confirm=True)
    except RuntimeError as exc:
        assert "boom" in str(exc)
    else:
        raise AssertionError("非超时异常必须照常抛出，不能被误报成 TIMEOUT_UNKNOWN")
