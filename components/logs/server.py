# -*- coding: utf-8 -*-
"""服务器日志（只读）：经环境跳板机 kubectl exec 读容器内文件日志。

运行期业务日志不在 stdout：容器里 /var/log/webapps/<app>/<app>-<kind>.log（log_root 可在 env 配置里改）。
"""
from __future__ import annotations

import shlex
from typing import Any

from components.logs.remote import RemoteError, default_namespace, env_cfg, kubectl_prefix, run_remote


def app_log(env: str = "", app: str = "", kind: str = "info", tail: int = 200,
            grep: str = "", pod: str = "") -> dict[str, Any]:
    if not app:
        raise RemoteError("app 不能为空（容器内 /var/log/webapps/<app>/<app>-<kind>.log 的目录名）")
    root = str((((env_cfg(env).get("logs") or {}).get("server") or {}).get("log_root"))
               or "/var/log/webapps").rstrip("/")
    path = f"{root}/{app}/{app}-{kind}.log"
    kube = kubectl_prefix(env)
    ns = default_namespace(env, "server")
    nsf = f" -n {shlex.quote(ns)}" if ns else ""
    if not pod:
        rc, out, err = run_remote(
            env, f"{kube}{nsf} get pods -l app={shlex.quote(app)} -o jsonpath=\"{{.items[0].metadata.name}}\"")
        pod = (out or "").strip()
        if rc != 0 or not pod:
            raise RemoteError(f"找不到 app={app} 的 pod（namespace={ns or 'context'}）：{(err or out).strip()[:200]}")
    inner = f"tail -n {max(1, int(tail))} {path}"
    rc, out, err = run_remote(env, f"{kube}{nsf} exec {shlex.quote(pod)} -- sh -c {shlex.quote(inner)}",
                              timeout=120)
    lines = (out or "").splitlines()
    if grep:
        lines = [ln for ln in lines if grep.lower() in ln.lower()]
    return {"env": env, "namespace": ns, "pod": pod, "app": app, "kind": kind, "path": path,
            "source": "server", "returned": len(lines), "lines": lines, "rc": rc,
            "error": ((err or "").strip()[:300] if rc else "")}
