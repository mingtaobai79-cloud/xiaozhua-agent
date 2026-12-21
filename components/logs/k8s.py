# -*- coding: utf-8 -*-
"""k8s 日志/看板（只读）：列 pod、拉 pod 日志（kubectl 经环境跳板机 + 环境 kubeconfig）。"""
from __future__ import annotations

import json
import shlex
from typing import Any

from components.logs.remote import RemoteError, default_namespace, kubectl_prefix, run_remote


def _ns(env: str, namespace: str) -> str:
    return namespace or default_namespace(env, "k8s")


def _kube(env: str, ns: str, args: str) -> str:
    nsf = f" -n {shlex.quote(ns)}" if ns else ""
    return f"{kubectl_prefix(env)}{nsf} {args}"


def pods(env: str = "", namespace: str = "") -> dict[str, Any]:
    """列该环境 namespace 下的 pod（只读）。"""
    ns = _ns(env, namespace)
    rc, out, err = run_remote(env, _kube(env, ns, "get pods -o json"))
    if rc != 0:
        raise RemoteError(f"kubectl get pods 失败(rc={rc})：{(err or out).strip()[:300]}")
    data = json.loads(out or "{}")
    items = []
    for i in data.get("items") or []:
        st = i.get("status") or {}
        md = i.get("metadata") or {}
        items.append({
            "name": md.get("name", ""),
            "phase": st.get("phase", ""),
            "restarts": sum(int(c.get("restartCount") or 0) for c in (st.get("containerStatuses") or [])),
            "app": (md.get("labels") or {}).get("app", ""),
        })
    return {"env": env, "namespace": ns, "source": "k8s", "count": len(items), "pods": items}


def pod_logs(env: str = "", pod: str = "", namespace: str = "", tail: int = 200,
             grep: str = "", prev: bool = False) -> dict[str, Any]:
    """拉单个 pod 的日志（stdout，`kubectl logs`）。"""
    if not pod:
        raise RemoteError("pod 不能为空；先不传 pod 列 pod")
    ns = _ns(env, namespace)
    args = f"logs {shlex.quote(pod)} --all-containers --timestamps --tail={max(1, int(tail))}"
    if prev:
        args += " --previous"
    args += " 2>&1"
    rc, out, err = run_remote(env, _kube(env, ns, args), timeout=180)
    lines = (out or "").splitlines()
    if grep:
        lines = [ln for ln in lines if grep.lower() in ln.lower()]
    return {"env": env, "namespace": ns, "pod": pod, "source": "k8s",
            "returned": len(lines), "lines": lines, "rc": rc,
            "error": ((err or "").strip()[:300] if rc else "")}
