# -*- coding: utf-8 -*-
"""日志三源（平台 Loki / k8s / 服务器）配置驱动：env → namespace / 跳板机 / kubeconfig。"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))


def _fake_env(tmp_path, monkeypatch, **over):
    from core import config_env

    key = tmp_path / "id.pem"
    key.write_text("dummy", encoding="utf-8")
    cfg = {
        "gateway_base": "https://gateway.example.org",
        "namespace": "ns1",
        "jump": {"auth": "key", "host": "jump.example.net", "port": 22, "user": "root",
                 "key_file": str(key), "ssh_flags": ["-o", "BatchMode=yes"]},
        "kubernetes": {"auth": "kubeconfig", "kubeconfig": "jump:/root/.kube/configtest",
                       "namespace_policy": "context", "namespace_hint": "ns-hint"},
        "logs": {"platform": {"grafana": "https://g.example.net", "datasource": "loki-x", "namespace": "ns-loki"},
                 "k8s": {"namespace": "ns-k8s"}, "server": {"log_root": "/var/log/webapps"}},
    }
    cfg.update(over)
    monkeypatch.setattr(config_env, "env", lambda name: cfg)
    return cfg


def test_ssh_argv_and_kubectl_prefix_from_env_config(tmp_path, monkeypatch):
    _fake_env(tmp_path, monkeypatch)
    from components.logs import remote

    argv = remote.ssh_argv("e1")
    assert argv[0] == "ssh" and "-i" in argv and argv[-1] == "root@jump.example.net"
    assert remote.kubectl_prefix("e1") == "kubectl --kubeconfig=/root/.kube/configtest"
    assert remote.default_namespace("e1", "k8s") == "ns-k8s"
    assert remote.default_namespace("e1", "platform") == "ns-loki"


def test_k8s_pods_uses_namespace_and_parses_json(tmp_path, monkeypatch):
    _fake_env(tmp_path, monkeypatch)
    from components.logs import k8s

    seen = {}

    def fake_run(env, cmd, timeout=120):
        seen["env"], seen["cmd"] = env, cmd
        payload = {"items": [{"metadata": {"name": "udc-1", "labels": {"app": "udc"}},
                               "status": {"phase": "Running", "containerStatuses": [{"restartCount": 2}]}}]}
        return 0, json.dumps(payload), ""

    monkeypatch.setattr(k8s, "run_remote", fake_run)
    got = k8s.pods(env="e1")
    assert "-n ns-k8s" in seen["cmd"] and "get pods -o json" in seen["cmd"]
    assert got["namespace"] == "ns-k8s" and got["count"] == 1
    assert got["pods"][0]["name"] == "udc-1" and got["pods"][0]["restarts"] == 2


def test_k8s_pod_logs_prev_and_grep(tmp_path, monkeypatch):
    _fake_env(tmp_path, monkeypatch)
    from components.logs import k8s

    seen = {}

    def fake_run(env, cmd, timeout=120):
        seen["cmd"] = cmd
        return 0, "l1 ERROR boom\nl2 ok\n", ""

    monkeypatch.setattr(k8s, "run_remote", fake_run)
    got = k8s.pod_logs(env="e1", pod="udc-1", tail=50, grep="error", prev=True)
    assert "--previous" in seen["cmd"] and "--tail=50" in seen["cmd"]
    assert got["lines"] == ["l1 ERROR boom"] and got["returned"] == 1


def test_server_app_log_reads_file_logs_with_grep(tmp_path, monkeypatch):
    _fake_env(tmp_path, monkeypatch)
    from components.logs import server

    seen = []

    def fake_run(env, cmd, timeout=120):
        seen.append(cmd)
        if "get pods" in cmd:
            return 0, "znxmglpt-abc", ""
        return 0, "line-A\nline-B-Exception\n", ""

    monkeypatch.setattr(server, "run_remote", fake_run)
    got = server.app_log(env="e1", app="znxmglpt", kind="error", tail=30, grep="exception")
    assert "get pods -l app=znxmglpt" in seen[0] and "-n ns1" in seen[0]
    assert "exec znxmglpt-abc" in seen[1] and "/var/log/webapps/znxmglpt/znxmglpt-error.log" in seen[1]
    assert "tail -n 30" in seen[1]
    assert got["lines"] == ["line-B-Exception"]


def test_loki_config_overlays_env_manifest_and_defaults_namespace(tmp_path, monkeypatch):
    monkeypatch.setenv("XIAOZHUA_LOKI_CONFIG", str(tmp_path / "nope.yaml"))
    cfg = _fake_env(tmp_path, monkeypatch)
    from core import config_env
    monkeypatch.setattr(config_env, "load", lambda: {"environments": {"e1": cfg}})
    from components.logs import loki

    conf = loki.load_config()
    assert conf["environments"]["e1"]["datasource"] == "loki-x"
    assert conf["environments"]["e1"]["namespace"] == "ns-loki"

    monkeypatch.setattr(loki, "_datasource_id", lambda env: ("https://g.example.net", "1"))
    seen = {}

    def fake_get(url, params=None):
        seen["params"] = params
        return {"data": {"result": []}}

    monkeypatch.setattr(loki, "_get", fake_get)
    got = loki.search(env="e1", minutes=5)
    assert 'namespace=~"ns-loki"' in seen["params"]["query"]
    assert got["env"] == "e1"
