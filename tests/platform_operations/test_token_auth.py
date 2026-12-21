"""登录换会话（token_auth）：body 形状、Set-Cookie 三件套解析、fail-closed、凭据不回显。"""
import email.message
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
sys.path.insert(0, str(ROOT))

from components.platform_operations import token_auth as ta  # noqa: E402


def _headers(triples):
    m = email.message.Message()
    for name, value in triples:
        m.add_header(name, value)
    return m


def _fake(status=200, code="BOOT_0000", cookies=("SY_ACCESS_TOKEN", "TK_EXP", "SY_UID")):
    def transport(url, payload, timeout):
        hdrs = _headers([("Set-Cookie", f"{c}=v_{c}; Path=/; HttpOnly") for c in cookies])
        return status, hdrs, f'{{"code":"{code}","status":0,"data":{{"content":"x"}}}}'
    return transport


def test_token_path_and_body_shape():
    assert ta.TOKEN_PATH == "/service/ctp-user/auth/token"
    body = ta.build_token_body("user1", "pw1")
    assert body["loginName"] == "user1" and body["password"] == "pw1"
    assert body["clientType"] == "WEB"
    assert set(body["loginDevice"]) == {"deviceName", "deviceNumber", "deviceOsVersion", "deviceType"}
    assert set(body) == {"loginName", "password", "clientType", "loginDevice",
                         "captchaId", "locale", "guestUri"}


def test_acquire_session_picks_three_cookies_and_never_echoes_password():
    calls = {}

    def transport(url, payload, timeout):
        calls["url"], calls["payload"] = url, payload
        return _fake()(url, payload, timeout)

    got = ta.acquire_session("https://host.example.net/", "user1", "s3cret-pw", transport=transport)
    assert got["ok"] is True and got["missing"] == []
    assert set(got["cookies"]) == {"SY_ACCESS_TOKEN", "TK_EXP", "SY_UID"}
    assert got["cookies"]["SY_UID"] == "v_SY_UID"
    assert calls["url"] == "https://host.example.net/service/ctp-user/auth/token"
    assert "s3cret-pw" not in repr(got)
    assert "s3cret-pw" not in json_dumps(got)


def json_dumps(x):
    import json
    return json.dumps(x, ensure_ascii=False, default=str)


def test_missing_cookie_is_not_ok():
    got = ta.acquire_session("https://host.example.net", "u", "p",
                             transport=_fake(cookies=("SY_UID",)))
    assert got["ok"] is False
    assert got["missing"] == ["SY_ACCESS_TOKEN", "TK_EXP"]
    assert "cookie" in got["reason"]


def test_non_boot_code_is_not_ok():
    got = ta.acquire_session("https://host.example.net", "u", "p",
                             transport=_fake(code="BOOT_1001"))
    assert got["ok"] is False and "BOOT_1001" in got["reason"]


def test_host_requires_http_scheme():
    with pytest.raises(ValueError):
        ta.acquire_session("host.example.net", "u", "p", transport=_fake())


def test_empty_credentials_rejected():
    with pytest.raises(ValueError):
        ta.acquire_session("https://h.example.net", "", "p", transport=_fake())


def test_cookie_header_preserves_canonical_order():
    got = ta.acquire_session("https://h.example.net", "u", "p", transport=_fake())
    hdr = ta.cookie_header(got["cookies"])
    assert hdr.startswith("SY_ACCESS_TOKEN=v_SY_ACCESS_TOKEN; TK_EXP=") and "SY_UID=v_SY_UID" in hdr


def test_credentials_from_env_requires_both(monkeypatch):
    monkeypatch.delenv(ta.ENV_LOGIN_NAME, raising=False)
    monkeypatch.delenv(ta.ENV_LOGIN_PASSWORD, raising=False)
    with pytest.raises(ValueError):
        ta.credentials_from_env()
    monkeypatch.setenv(ta.ENV_LOGIN_NAME, "u")
    monkeypatch.setenv(ta.ENV_LOGIN_PASSWORD, "p")
    assert ta.credentials_from_env() == ("u", "p")


def test_host_for_reads_config_and_rejects_placeholders(monkeypatch):
    from core import config_env
    monkeypatch.setattr(config_env, "env", lambda name: {"gateway_base": "https://gateway.example.org/"})
    assert ta.host_for("any-env") == "https://gateway.example.org"
    monkeypatch.setattr(config_env, "env", lambda name: {"gateway_base": "https://lowcode-test2.example.com"})
    with pytest.raises(ValueError):
        ta.host_for("test2")
    monkeypatch.setattr(config_env, "env", lambda name: {"gateway_base": "<按环境填>"})
    with pytest.raises(ValueError):
        ta.host_for("test2")
    monkeypatch.setattr(config_env, "env", lambda name: {})
    with pytest.raises(ValueError):
        ta.host_for("missing")


def test_non_json_body_with_cookies_is_not_ok():
    """200 + 三件套 cookie 但正文非 JSON（或空）-> 不 ok（不能把 code=None 当成功）。"""
    def transport(url, payload, timeout):
        hdrs = _headers([("Set-Cookie", f"{c}=v; Path=/" ) for c in ta.COOKIE_NAMES])
        return 200, hdrs, "<html>gateway login page</html>"

    got = ta.acquire_session("https://h.example.net", "u", "p", transport=transport)
    assert got["ok"] is False and "JSON" in got["reason"]
    assert got["cookies"] and got["missing"] == []


def test_empty_body_is_not_ok():
    def transport(url, payload, timeout):
        hdrs = _headers([("Set-Cookie", f"{c}=v; Path=/") for c in ta.COOKIE_NAMES])
        return 200, hdrs, ""

    got = ta.acquire_session("https://h.example.net", "u", "p", transport=transport)
    assert got["ok"] is False


def test_http_403_is_reported_as_gateway_error_not_missing_cookie():
    """nginx 403（/service/* 整段被挡）要报 HTTP 状态，不能说成「三件套 cookie 不齐」。"""
    from components.platform_operations.token_auth import acquire_session
    seen = {}

    def tr(url, payload, timeout):
        seen["url"] = url
        return 403, {}, "<html>\r\n<head><title>403 Forbidden</title></head>\r\n<body>nginx</body></html>"

    out = acquire_session("https://test2.example.com", "u", "p", transport=tr)
    assert out["ok"] is False and out["http"] == 403
    assert out["reason"].startswith("登录未成功：HTTP 403")
    assert "不是 cookie 过期" in out["reason"]
    assert "403 Forbidden" in out["reason"], "带上响应前 120 字便于排障"
    assert out.get("http_error") is True
    assert "三件套" not in out["reason"], "不能把网关 403 误报成 cookie 不齐"
    assert "p" != out.get("password") and "password" not in out


def test_http_200_without_cookies_still_reports_missing_cookie():
    from components.platform_operations.token_auth import acquire_session

    def tr(url, payload, timeout):
        return 200, {}, '{"code":"BOOT_0000","status":0,"message":"SUCCESS","data":{"content":true}}'

    out = acquire_session("https://test2.example.com", "u", "p", transport=tr)
    assert out["ok"] is False and "三件套 cookie 不齐" in out["reason"]
    assert out.get("http_error") is None


# ---------------- 按环境做会话（login_env / session_for_env，配置驱动） ----------------

def _env_fixture(tmp_path, monkeypatch, *, expired=False, with_login=True, with_cred=True):
    from core import config_env
    cred = tmp_path / "cred.json"
    if with_cred:
        cred.write_text(json_dumps({"app_id": "app1", "cookie": "SY_ACCESS_TOKEN=old; TK_EXP=1; SY_UID=u",
                                    "tk_exp": 1 if expired else 4102444800, "base": "https://gateway.example.org"}),
                        encoding="utf-8")
    login = tmp_path / "login.json"
    if with_login:
        login.write_text(json_dumps({"loginName": "user1", "password": "pw-secret"}), encoding="utf-8")
    cfg = {
        "gateway_base": "https://gateway.example.org",
        "credential": {"file": str(cred)},
        "token_auth": {"path": "/service/ctp-user/auth/token", "login_file": str(login)},
    }
    monkeypatch.setattr(config_env, "env", lambda name: cfg)
    monkeypatch.delenv(ta.ENV_LOGIN_NAME, raising=False)
    monkeypatch.delenv(ta.ENV_LOGIN_PASSWORD, raising=False)
    return cfg, cred, login


def test_login_env_persists_cookie_into_credential_file(tmp_path, monkeypatch):
    _env_fixture(tmp_path, monkeypatch)
    captured = {}

    def transport(url, payload, timeout):
        captured["url"] = url
        hdrs = _headers([
            ("Set-Cookie", "SY_ACCESS_TOKEN=tok1; Path=/; HttpOnly"),
            ("Set-Cookie", "TK_EXP=4102444801; Path=/"),
            ("Set-Cookie", "SY_UID=uid1; Path=/"),
        ])
        return 200, hdrs, '{"code":"BOOT_0000","status":0}'

    got = ta.login_env("fake-env", transport=transport)
    assert got["ok"] is True, got
    assert captured["url"] == "https://gateway.example.org/service/ctp-user/auth/token"
    assert "pw-secret" not in json_dumps(got) and "tok1" not in json_dumps(got)
    data = json.loads((tmp_path / "cred.json").read_text(encoding="utf-8"))
    assert data["tk_exp"] == 4102444801
    assert "SY_ACCESS_TOKEN=tok1" in data["cookie"] and data["sy_uid"] == "uid1"
    assert data["app_id"] == "app1", "既有字段要保留"


def test_session_for_env_reuses_valid_cookie_without_login(tmp_path, monkeypatch):
    _env_fixture(tmp_path, monkeypatch, expired=False, with_login=False)
    monkeypatch.setattr(ta, "login_env", lambda *a, **k: (_ for _ in ()).throw(AssertionError("不该再登录")))
    s = ta.session_for_env("fake-env")
    assert s["ok"] is True and s["source"] == "credential_file"
    assert s["host"] == "https://gateway.example.org" and "TK_EXP=1" in s["cookie"]


def test_session_for_env_expired_without_login_reports_reason(tmp_path, monkeypatch):
    _env_fixture(tmp_path, monkeypatch, expired=True, with_login=False)
    s = ta.session_for_env("fake-env")
    assert s["ok"] is False and "cookie 已过期" in s["reason"]


def test_session_for_env_expired_logs_in_and_refreshes(tmp_path, monkeypatch):
    _env_fixture(tmp_path, monkeypatch, expired=True)
    calls = {}

    def fake_login(env, **kw):
        calls["env"] = env
        cred = tmp_path / "cred.json"
        data = json.loads(cred.read_text(encoding="utf-8"))
        data.update({"cookie": "SY_ACCESS_TOKEN=new; TK_EXP=4102444900; SY_UID=u9", "tk_exp": 4102444900})
        cred.write_text(json_dumps(data), encoding="utf-8")
        return {"ok": True, "env": env, "credential_file": str(cred), "tk_exp": 4102444900}

    monkeypatch.setattr(ta, "login_env", fake_login)
    s = ta.session_for_env("fake-env")
    assert s["ok"] is True and s["source"] == "auth_token" and calls["env"] == "fake-env"
    assert s["tk_exp"] == 4102444900


def test_credentials_for_env_prefers_login_file(tmp_path, monkeypatch):
    _env_fixture(tmp_path, monkeypatch)
    assert ta.credentials_for_env("fake-env") == ("user1", "pw-secret")
