# -*- coding: utf-8 -*-
"""经环境跳板机读日志的共用壳（只读）。

连接参数一律来自 config/environments*.yaml 的 `environments.<env>`：
  jump.{host,port,user,key_file,ssh_flags}、kubernetes.kubeconfig（`jump:` 前缀=在跳板机上执行）。
"""
from __future__ import annotations

import shlex
import subprocess
from pathlib import Path
from typing import Any


class RemoteError(RuntimeError):
    pass


def env_cfg(env: str) -> dict[str, Any]:
    if not env:
        raise RemoteError("必须指定 env（config/environments.local.yaml 的 environments 键之一）")
    from core.config_env import env as _env

    c = _env(env) or {}
    if not c:
        raise RemoteError(f"未配置环境 {env}（config/environments.local.yaml）")
    return c


def ssh_argv(env: str) -> list[str]:
    j = env_cfg(env).get("jump") or {}
    host = str(j.get("host") or "").strip()
    if not host:
        raise RemoteError(f"环境 {env} 缺 jump.host（config/environments.local.yaml）")
    argv = ["ssh", "-p", str(j.get("port", 22))]
    if str(j.get("auth") or "key") == "key":
        key = str(j.get("key_file") or "").strip()
        if not key or not Path(key).is_file():
            raise RemoteError(f"环境 {env} 的 jump.key_file 不存在：{key!r}")
        argv += ["-i", key]
    argv += list(j.get("ssh_flags") or ["-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=no"])
    argv += [f"{j.get('user', 'root')}@{host}"]
    return argv


def kubectl_prefix(env: str) -> str:
    k = env_cfg(env).get("kubernetes") or {}
    kc = str(k.get("kubeconfig") or "").strip()
    if str(k.get("auth") or "") != "kubeconfig" or not kc:
        raise RemoteError(f"环境 {env} 缺 kubernetes.kubeconfig（该环境 k8s 连接材料未配置）")
    path = kc[5:] if kc.startswith("jump:") else kc
    return f"kubectl --kubeconfig={shlex.quote(path)}"


def default_namespace(env: str, source: str = "k8s") -> str:
    c = env_cfg(env)
    logs = c.get("logs") or {}
    return str(
        ((logs.get(source) or {}).get("namespace"))
        or c.get("namespace")
        or (c.get("kubernetes") or {}).get("namespace_hint")
        or ""
    )


def run_remote(env: str, remote_cmd: str, timeout: int = 120) -> tuple[int, str, str]:
    argv = ssh_argv(env) + [remote_cmd]
    try:
        p = subprocess.run(argv, capture_output=True, text=True, timeout=timeout,
                           encoding="utf-8", errors="replace")
    except Exception as exc:  # noqa: BLE001 — 连不上也回可读原因
        raise RemoteError(f"ssh 执行失败：{exc}") from exc
    return p.returncode, p.stdout or "", p.stderr or ""
