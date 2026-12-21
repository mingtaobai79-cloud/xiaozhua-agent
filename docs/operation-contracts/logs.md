# 运行期日志三源（平台 / k8s / 服务器）—— 配置驱动，2026-12-21

口径：**日志是平台基础能力**，和 UDC 写契约无关；每条路都要先指定 `env`，namespace 取该 env 的配置，不写死在代码里。

## 配置（统一在 `config/environments*.yaml`）

```yaml
environments:
  <env>:
    namespace: <ns>                       # 该环境默认 k8s namespace（兜底）
    jump: {auth: key, host: <jump>, port: 22, user: root, key_file: <pem>, ssh_flags: [...]}
    kubernetes: {auth: kubeconfig, kubeconfig: "jump:/root/.kube/config<env>", namespace_policy: context, namespace_hint: <ns>}
    logs:
      platform: {grafana: https://<grafana>, datasource: <loki name|id>, namespace: <ns>}
      k8s: {namespace: <ns>}              # 缺省：logs.k8s.namespace → env.namespace → kubernetes.namespace_hint
      server: {log_root: /var/log/webapps}
```

- 仓库 `config/environments.yaml` 只有占位符；实值只在 `config/environments.local.yaml` 与 `~/.xiaozhua/config/environments.local.yaml`（两处都会被读，后者覆盖前者）。
- 老 `~/.xiaozhua/logs.yaml` 仍兼容：其中显式写了的 `grafana/datasource` 优先，env 配置只补缺键（含 `namespace`）。

## 三个工具

| 工具 | 源 | 做法 | 参数 |
|---|---|---|---|
| `xiaozhua_logs_search` | 日志平台（Loki） | Grafana datasource proxy `/loki/api/v1/query_range`；`namespace` 不传时用该 env 配置 | `env, query, namespace, app, pod, grep, minutes, limit` |
| `xiaozhua_logs_k8s` | k8s 看板/pod 日志 | 经 env 的 jump 跳板机跑 `kubectl --kubeconfig=... -n <ns> get pods -o json` / `logs <pod> --all-containers --timestamps --tail=N [--previous]` | `env, pod(可空=列 pod), namespace, tail, grep, prev` |
| `xiaozhua_logs_server` | 服务器（容器内文件日志） | 经 jump：`get pods -l app=<app>` 找 pod → `kubectl exec <pod> -- sh -c "tail -n N /var/log/webapps/<app>/<app>-<kind>.log"` | `env, app, kind(info\|error\|datainit), tail, grep, pod(可空) |

`xiaozhua_logs_envs`（`loki.doctor()`）输出每 env 的 `namespace`、Loki 连通性、`sources.{platform_loki,k8s,server}` 是否配齐（k8s/server 只查配置不联网）。

## 实测（2026-12-21，test2）

- `logs_k8s(env=test2)` → `pods=32`，namespace=lowcode-test（经跳板机 + `kubeconfig jump:/root/.kube/configtest2`）。
- `logs_k8s(env=test2, pod=<udc pod>, tail=3)` → rc=0，返回 3 行带时间戳日志。
- `logs_server(env=test2, app=udc, kind=info, tail=5)` → 自动找到 udc pod，`exec` 读 `udc-info.log` rc=0，返回 5 行。
- `logs_search`（Loki）仍需 `GRAFANA_USER/GRAFANA_PASSWORD` 或 `GRAFANA_TOKEN`（本机未设 → NEEDS_AUTH，未测）。
- `auth-login --env test2` → 2026-12-21 实测 `ok=true`、`BOOT_0000`、三件套齐，cookie 写回 shared-credentials（`tk_exp` 更新）；`session_for_env("test2")` 命中 `source=credential_file`，带 cookie 读接口 HTTP 200。
