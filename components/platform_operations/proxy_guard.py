"""系统代理 preflight：访问 test2 前拦「代理还开着」。

背景（2026-12-16/17 实测）：sakuracat 打开的是 **Windows 系统代理**（注册表
``ProxyEnable=1`` / ``ProxyServer=http://127.0.0.1:12450``）；Python 的
``urllib.request.getproxies()`` 在 Windows 上读的就是它（还会叠加 ``HTTP_PROXY/HTTPS_PROXY``）。
本仓所有 host+cookie 通道（``token_auth`` / ``WriteExecutor`` / ``PageFetch`` 的 REST 调用）都是
urllib → **代理开着时访问 test2 的 ``/service/*`` 会整段 nginx 403**（根路径/静态资源可能 200，很有迷惑性）。
cdp 通道（9222 浏览器）同样吃系统代理，所以两个通道都要在**发任何包之前**查。

判据是 ``getproxies()`` 而不是「sakuracat 进程在不在」。
系统代理白名单（注册表 ``ProxyOverride``，分号分隔，支持 ``<local>`` / ``*.域名``）+ ``NO_PROXY``
命中的主机**不走代理、直接放行**（2026-12-23 实测：ProxyEnable=1 时 test2 可直连，guard 放行）。
逃生阀：环境变量 ``XIAOZHUA_ALLOW_PROXY=1`` 时跳过检查（给确需走代理的场景）。
本机回环（localhost / 127.0.0.1 / ::1）与文档保留域名（``.invalid`` / example.com|org|net，
单测用）一律放行。
"""
from __future__ import annotations

import os
import urllib.parse
import urllib.request

ALLOW_ENV = "XIAOZHUA_ALLOW_PROXY"
_TRUTHY = {"1", "true", "yes", "on"}

_LOCAL = {"localhost", "127.0.0.1", "::1"}
_DOC_DOMAINS = ("example.com", "example.org", "example.net", ".invalid")


def _hostname(host: str) -> str:
    h = str(host or "").strip().lower()
    if not h:
        return ""
    if "://" in h:
        parsed = urllib.parse.urlsplit(h)
        name = parsed.hostname or ""
    else:
        name = urllib.parse.urlsplit("//" + h).hostname or h.split("/")[0]
    return name.strip("[]")


def _is_exempt(host: str) -> bool:
    name = _hostname(host)
    if not name:
        return True
    if name in _LOCAL:
        return True
    if name == "invalid" or name.endswith(".invalid"):
        return True
    return any(name == d.lstrip(".") or name.endswith("." + d.lstrip(".")) for d in _DOC_DOMAINS)


_PROXY_SCHEMES = ("http", "https")


def _detect_proxies() -> dict[str, str]:
    """读系统/环境代理，**按 scheme 过滤**（只认 http/https）。

    ★ 不能直接用 ``urllib.request.getproxies()`` 的返回值：Windows 版实现是
    ``getproxies_environment() or getproxies_registry()``，而 ``getproxies_environment()``
    会把**任何** ``*_proxy`` 结尾的环境变量当代理条目（如 ``XIAOZHUA_ALLOW_PROXY=0`` →
    ``{"xiaozhua_allow": "0"}``）——非空就把注册表里的真代理整个遮掉，导致「设了
    ALLOW_PROXY=0 本意是别放开，反而绕过了代理拦截」。这里分开取再按 http/https 过滤。
    """
    out: dict[str, str] = {}
    reg_fn = getattr(urllib.request, "getproxies_registry", None)
    env_fn = getattr(urllib.request, "getproxies_environment", None)
    if reg_fn is not None or env_fn is not None:
        if reg_fn is not None:
            try:
                out.update({k: v for k, v in (reg_fn() or {}).items()
                            if k in _PROXY_SCHEMES and v})
            except Exception:
                pass
        if env_fn is not None:
            try:  # 环境变量优先于注册表（与 urllib 语义一致）
                out.update({k: v for k, v in (env_fn() or {}).items()
                            if k in _PROXY_SCHEMES and v})
            except Exception:
                pass
        return out
    try:
        raw = urllib.request.getproxies() or {}
    except Exception:
        return {}
    return {k: v for k, v in raw.items() if k in _PROXY_SCHEMES and v}


def _bypass_patterns() -> list[str]:
    """系统代理白名单（注册表 ProxyOverride）+ NO_PROXY 环境变量，分号/逗号分隔。"""
    pats: list[str] = []
    for key in ("NO_PROXY", "no_proxy"):
        val = os.environ.get(key)
        if val:
            pats += [x.strip() for x in val.split(",") if x.strip()]
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                             r"Software\Microsoft\Windows\CurrentVersion\Internet Settings") as k:
            pats += [x.strip() for x in str(winreg.QueryValueEx(k, "ProxyOverride")[0]).split(";")
                     if x.strip()]
    except Exception:
        pass
    return pats


def _is_bypassed(host: str, patterns: list[str]) -> bool:
    name = _hostname(host)
    if not name or "(" in name or " " in name:  # cdp 伪主机等非真实主机名不走白名单
        return False
    for raw in patterns:
        p = raw.strip().lower()
        if not p:
            continue
        if p == "*":
            return True
        if p == "<local>":
            if "." not in name:
                return True
            continue
        p = p.rsplit(":", 1)[0] if p.count(":") == 1 and not p.startswith("[") else p
        cand = p[2:] if p.startswith("*.") else p.lstrip(".")
        if name == cand or name.endswith("." + cand):
            return True
    return False


def proxy_guard(host: str) -> str | None:
    """返回拦截原因（检测到代理且目标不在本机/文档域名/代理白名单），放行返回 None。"""
    if str(os.environ.get(ALLOW_ENV, "")).strip().lower() in _TRUTHY:
        return None
    if _is_exempt(host):
        return None
    if _is_bypassed(host, _bypass_patterns()):
        return None
    try:
        proxies = _detect_proxies()
    except Exception:  # 读不到系统设置时不拦（不锁死写通道）
        return None
    http_p = proxies.get("http") or ""
    https_p = proxies.get("https") or ""
    shown = http_p or https_p
    if not shown:
        return None
    extra = sorted({v for v in (http_p, https_p) if v and v != shown})
    suffix = f"（另有 {', '.join(extra)}）" if extra else ""
    return (f"检测到系统/环境代理 {shown}{suffix}：访问 {host} 前先关掉 sakuracat 的「系统代理」开关"
            f"（要 ProxyEnable=0 且 urllib.request.getproxies()=={{}}）；推 GitHub 时才需要开。"
            f"若确需在此场景走代理，设 {ALLOW_ENV}=1。本次未发送任何请求")
