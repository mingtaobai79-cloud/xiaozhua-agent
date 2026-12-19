"""登录换会话：`POST {host}/service/ctp-user/auth/token`（免鉴权）。

用户口径（2026-12-16）：这个接口各环境通用，**只有 host / 域名不同** → host 一律走
`config/environments.yaml`（+ 本机 `config/environments.local.yaml` 覆盖）的
`environments[<env>].gateway_base`，不写死在代码里。

证据：
- `core/facts/gateway/route-contract.md:35`：登录端点 `/service/ctp-user/auth/token`（POST 免鉴权）；
- 2026-12-16 实测：HTTP 200 / `code=BOOT_0000`，响应头 `Set-Cookie` 三件套
  `SY_ACCESS_TOKEN` / `TK_EXP` / `SY_UID`（只从 body 的 access-token 字段取会漏 cookie）。

红线：
- 账号密码绝不入仓、不进日志、不进返回值（返回值只回 ok/cookies/状态，绝不回声 password）；
- 凭据只从调用参数或环境变量 `XIAOZHUA_LOGIN_NAME` / `XIAOZHUA_LOGIN_PASSWORD` 取；
- 拿不全三件套 cookie → `ok=False` 并列 `missing`，不冒充登录成功。
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any, Callable, Iterable

TOKEN_PATH = "/service/ctp-user/auth/token"
COOKIE_NAMES = ("SY_ACCESS_TOKEN", "TK_EXP", "SY_UID")
ENV_LOGIN_NAME = "XIAOZHUA_LOGIN_NAME"
ENV_LOGIN_PASSWORD = "XIAOZHUA_LOGIN_PASSWORD"


def build_token_body(login_name: str, password: str, *, client_type: str = "WEB",
                     captcha_id: str = "", locale: str = "zh_CN", guest_uri: str = "",
                     device_name: str = "", device_number: str = "",
                     device_os_version: str = "", device_type: str = "WEB") -> dict[str, Any]:
    """登录请求体（字段名与 2026-12-16 实测请求一致）。"""
    return {
        "loginName": login_name,
        "password": password,
        "clientType": client_type,
        "loginDevice": {
            "deviceName": device_name,
            "deviceNumber": device_number,
            "deviceOsVersion": device_os_version,
            "deviceType": device_type,
        },
        "captchaId": captcha_id,
        "locale": locale,
        "guestUri": guest_uri,
    }


def host_for(env_name: str) -> str:
    """从 config 取某环境的网关根（`gateway_base`）；占位符/未配置 → ValueError。"""
    from core.config_env import env as _env, is_placeholder

    base = str((_env(env_name) or {}).get("gateway_base") or "").strip()
    if not base or is_placeholder(base) or "example.com" in base:
        raise ValueError(
            f"config 里环境 {env_name!r} 的 gateway_base 未配置（当前 {base!r}）；"
            "请在 config/environments.local.yaml 里填真实 host")
    return base.rstrip("/")


def credentials_from_env() -> tuple[str, str]:
    """从环境变量取账号密码；缺任一 → ValueError（不在代码里放默认值）。"""
    name = os.environ.get(ENV_LOGIN_NAME, "").strip()
    pwd = os.environ.get(ENV_LOGIN_PASSWORD, "")
    if not name or not pwd:
        raise ValueError(f"缺登录凭据：请设 {ENV_LOGIN_NAME} / {ENV_LOGIN_PASSWORD} 环境变量")
    return name, pwd


def parse_set_cookie(headers: Iterable[str]) -> dict[str, str]:
    """把若干条 `Set-Cookie: k=v; Path=/; ...` 解析成 {k: v}（只取第一段 name=value）。"""
    out: dict[str, str] = {}
    for raw in headers or ():
        first = str(raw).split(";", 1)[0].strip()
        if "=" not in first:
            continue
        k, v = first.split("=", 1)
        k = k.strip()
        if k:
            out[k] = v.strip()
    return out


def _header_values(headers: Any, name: str) -> list[str]:
    if headers is None:
        return []
    if hasattr(headers, "get_all"):
        return list(headers.get_all(name) or [])
    if isinstance(headers, dict):
        for k, v in headers.items():
            if str(k).lower() == name.lower():
                return list(v) if isinstance(v, (list, tuple)) else [str(v)]
    return []


def _http_post(url: str, payload: dict[str, Any], timeout: float):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST", headers={
        "Content-Type": "application/json", "Accept": "application/json",
        "Accept-Language": "Zh-cn",
    })

    def _do() -> tuple[int, Any, str]:
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.headers, r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            return e.code, e.headers, e.read().decode("utf-8", "replace")

    return _do()


def acquire_session(host: str, login_name: str, password: str, *, timeout: float = 20.0,
                    transport: Callable[[str, dict[str, Any], float], tuple[int, Any, str]] | None = None,
                    path: str = TOKEN_PATH, **body_kw: Any) -> dict[str, Any]:
    """登录换会话。返回 cookies（绝不回显 password）。

    ``transport`` 可注入（测试用）：``(url, payload, timeout) -> (status, headers, text)``。
    """
    base = str(host or "").strip().rstrip("/")
    if not base.startswith(("http://", "https://")):
        raise ValueError(f"host 必须是 http(s):// 开头，收到 {base[:40]!r}")
    if not login_name or not password:
        raise ValueError("login_name / password 不能为空")
    # 系统代理 preflight：代理开着时 /service/ctp-user/auth/token 也会被 nginx 403（2026-12-16 实测）
    from components.platform_operations.proxy_guard import proxy_guard
    proxy_block = proxy_guard(base)
    if proxy_block:
        return {"ok": False, "status": "BLOCKED_PROXY_ON", "reason": proxy_block,
                "path": path, "http": None, "code": None,
                "cookies": {}, "missing": list(COOKIE_NAMES)}
    payload = build_token_body(login_name, password, **body_kw)
    url = base + path
    send = transport or _http_post
    status, headers, text = send(url, payload, timeout)
    try:
        body = json.loads(text) if text else {}
    except ValueError:
        body = {}
    code = body.get("code") if isinstance(body, dict) else None
    cookie_headers = _header_values(headers, "Set-Cookie")
    cookies = parse_set_cookie(cookie_headers)
    picked = {k: cookies[k] for k in COOKIE_NAMES if k in cookies}
    missing = [k for k in COOKIE_NAMES if k not in picked]
    json_ok = isinstance(body, dict) and bool(body)
    ok = status == 200 and code == "BOOT_0000" and json_ok and not missing
    out: dict[str, Any] = {
        "ok": ok, "path": path, "http": status, "code": code,
        "cookies": picked, "missing": missing,
    }
    if not ok:
        # 先看 HTTP 状态：网关 403/502 这类「请求根本没到登录接口」的情况，报「cookie 不齐」
        # 会把人带偏（实测 2026-12-16 test2 /service/* 整段 nginx 403，三件套自然一个都拿不到）。
        if status != 200:
            snippet = " ".join(str(text or "").split())[:120]
            out["reason"] = (f"登录未成功：HTTP {status}（网关/权限报错，请求可能没到登录接口；"
                             f"不是 cookie 过期）" + (f"；响应前 120 字：{snippet}" if snippet else ""))
            out["http_error"] = True
        elif missing:
            out["reason"] = "登录未成功：三件套 cookie 不齐 " + ",".join(missing)
        elif not json_ok:
            out["reason"] = f"登录未成功：响应不是 JSON 对象（http={status}）"
        else:
            out["reason"] = f"登录未成功：http={status} code={code}"
    return out


def cookie_header(cookies: dict[str, str]) -> str:
    """`k=v; k2=v2` —— 给 `udc_write(host=…, cookie=…)` 的 host+cookie 通道用。"""
    return "; ".join(f"{k}={cookies[k]}" for k in COOKIE_NAMES if k in cookies)
