"""系统代理 preflight：访问 test2 前拦「代理还开着」。

背景（2026-12-16/17 实测）：sakuracat 打开的是 **Windows 系统代理**（注册表
``ProxyEnable=1`` / ``ProxyServer=http://127.0.0.1:12450``）；Python 的
``urllib.request.getproxies()`` 在 Windows 上读的就是它（还会叠加 ``HTTP_PROXY/HTTPS_PROXY``）。
本仓所有 host+cookie 通道（``token_auth`` / ``WriteExecutor`` / ``PageFetch`` 的 REST 调用）都是
urllib → **代理开着时访问 test2 的 ``/service/*`` 会整段 nginx 403**（根路径/静态资源可能 200，很有迷惑性）。
cdp 通道（9222 浏览器）同样吃系统代理，所以两个通道都要在**发任何包之前**查。

判据是 ``getproxies()`` 而不是「sakuracat 进程在不在」。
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


def proxy_guard(host: str) -> str | None:
    """返回拦截原因（检测到代理且目标不是本机/文档域名），放行返回 None。"""
    if str(os.environ.get(ALLOW_ENV, "")).strip().lower() in _TRUTHY:
        return None
    if _is_exempt(host):
        return None
    try:
        proxies = urllib.request.getproxies() or {}
    except Exception:  # getproxies 自身出错不拦（不因读不到系统设置锁死写通道）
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
