# 登录换会话：`POST /service/ctp-user/auth/token`

> 状态：**可复用能力**（2026-12-16 落地）。用户口径：该接口各环境通用，**只有 host / 域名不同**。
> 实现：`components/platform_operations/token_auth.py`；测试：`tests/platform_operations/test_token_auth.py`。

## 契约

| 项 | 值 |
|---|---|
| method / path | `POST {host}/service/ctp-user/auth/token`（免鉴权） |
| host 来源 | `config/environments.yaml` 的 `environments[<env>].gateway_base`（本机覆盖写 `config/environments.local.yaml`，不入 git） |
| 请求体 | `{"loginName","password","clientType":"WEB","loginDevice":{"deviceName","deviceNumber","deviceOsVersion","deviceType"},"captchaId","locale","guestUri"}` |
| 成功判据 | HTTP 200 且 `code == "BOOT_0000"`，**并且**响应头 `Set-Cookie` 拿到三件套 `SY_ACCESS_TOKEN` / `TK_EXP` / `SY_UID` |
| 结果用途 | `cookie_header()` 拼成 `Cookie:` 值，供 `udc_write(host=…, cookie=…)` 的 host+cookie 通道 |

证据：`core/facts/gateway/route-contract.md:35`（登录端点 POST 免鉴权）；2026-12-16 test2 实测 HTTP 200 / `BOOT_0000`，
三件套在响应头 `Set-Cookie`（只从 body 取会漏）。

## 用法

```python
from components.platform_operations import token_auth as ta

host = ta.host_for("test2")                       # 读 config，占位符/未配置直接 ValueError
name, pwd = ta.credentials_from_env()             # XIAOZHUA_LOGIN_NAME / XIAOZHUA_LOGIN_PASSWORD
s = ta.acquire_session(host, name, pwd)           # {"ok", "cookies": {三件套}, "missing", "http", "code"}
if s["ok"]:
    cookie = ta.cookie_header(s["cookies"])       # 传给 udc_write(host=host, cookie=cookie, confirm=True)
```

## 真机证据（2026-12-16，@hermes）

`host_for("test2")` 读配置拿到真实 host → `credentials_from_env()` → `acquire_session` → **`ok=True`、`missing=[]`**，
`Set-Cookie` 三件套齐（`SY_ACCESS_TOKEN` / `TK_EXP` / `SY_UID`），返回体里没有 password，`cookie_header` 可直喂 host+cookie 通道。

## 排障：`host_for` 报「未配置」，但 env 里明明填了

本机有**两层** local config，`core/config_env.py` 先读仓库里的 `config/environments.local.yaml`，
**再**叠 `~/.xiaozhua/config/environments.local.yaml`（装机副本）——后者会把前者**盖回去**。
若后者还是占位符（`https://<env>.example.com`）或 `~/.xiaozhua/config` 里那份更旧，`host_for` 就会抛「未配置」。
处置：两处都填真实 host（都不进 git）；或删掉/更新 `~/.xiaozhua/config/environments.local.yaml` 里过期的 `gateway_base`。
装机副本被 installer 重装覆盖回占位符的风险见 `docs/audit/KNOWN-ISSUES.md`。

## 排障：`acquire_session` 返回 `ok=False` 怎么读 `reason`

- **`登录未成功：HTTP 403/502 …（网关/权限报错…；不是 cookie 过期）`**：`/service/*` 整段被 nginx 挡了（2026-12-16 test2 实测：根路径 `/` 和登录页 JS 200，但 `/service/ctp-user/auth/token` 与所有业务接口 403，浏览器同源 fetch 也 403）→ 找平台侧解封/查 ACL/入口，换 UA 或续期都没用。此类返回额外带 `http_error=True` 与响应前 120 字。
- **`三件套 cookie 不齐 …`（`http` 是 200）**：登录接口通了但 Set-Cookie 不全（或 `code != BOOT_0000` 另报）。
- 只看 `ok` 不看 `reason` 会把网关 403 误当成凭据问题；判断依据是 `out['http']`。
- **test2 `/service/*` 整段 403 先查系统代理**（2026-12-16/17 实测根因）：sakuracat 打开的是 Windows 系统代理（注册表 `ProxyEnable=1` / `ProxyServer=http://127.0.0.1:12450`），Python `urllib.request.getproxies()` 读的就是它，本仓 urllib 通道全走代理出口 → nginx 403（根路径/静态可能 200，`curl` 不读注册表所以看不出代理）。判据：`getproxies()=={}` 且 `ProxyEnable=0` 再跑 test2；推 GitHub 才开。`udc_write`（两通道，含 pre_check）与 `token_auth.acquire_session` 已有 preflight：命中返回 `BLOCKED_PROXY_ON`、一包不发；逃生阀 `XIAOZHUA_ALLOW_PROXY=1`（`components/platform_operations/proxy_guard.py`）。⚠ 只有 `=1/true/yes/on` 才放开；`=0`（或空/false）时**必须照常拦**——别直接 `getproxies()` 返回 dict 就用：urllib 把任何 `*_proxy` 结尾的环境变量当代理条目（`ALLOW_PROXY=0` → `{'xiaozhua_allow': '0'}`），Windows 版会因此不再读注册表、把真代理遮没；`_detect_proxies()` 分开取 registry+environment 并按 http/https 过滤。

## 红线

- **账号密码不入仓**：`config/environments*.yaml`、代码、测试、文档都只留占位符或环境变量名
  （`XIAOZHUA_LOGIN_NAME` / `XIAOZHUA_LOGIN_PASSWORD`）；`acquire_session` 返回值只含 cookies/状态，绝不回声 password。
- **拿不全三件套不算成功**：`ok=False` 并列出 `missing`，不冒充登录成功。
- 该接口是免鉴权登录入口，只在需要续期会话时调用；不要在日志/证据里落 cookie 明文。

## 按环境自动换会话（2026-12-21，配置驱动）

配置键（`config/environments*.yaml`；骨架入仓、实值只写本机 local 文件）：

```yaml
environments:
  <env>:
    gateway_base: https://<host>          # auth/token 的 host
    credential: {file: <仓外 json>}        # cookie 缓存：cookie/sy_uid/tk_exp/refreshed_at_gmt8
    token_auth:
      path: /service/ctp-user/auth/token
      login_file: <仓外 json {loginName,password}>   # 缺省走 XIAOZHUA_LOGIN_NAME/PASSWORD
```

- `token_auth.login_env(env)`：`credentials_for_env(env)`（login_file 优先，其次环境变量）→ `acquire_session` →
  成功则把三件套原子写回 `credential.file`（保留 `app_id` 等既有字段，更新 `cookie/sy_uid/tk_exp/refreshed_at_gmt8`）。
  返回值只有 `ok/http/code/missing/cookie_names/credential_file/tk_exp`，**不含密码、不回显 cookie**。
- `token_auth.session_for_env(env)`：`credential.file` 的 `tk_exp` 未过期 → 直接用（`source=credential_file`）；
  过期/缺失 → 调 `login_env`（`source=auth_token`）；都不行返回 `ok=False` + 可读 `reason`。
- 入口：MCP `xiaozhua_auth_login(env)`；CLI `python xiaozhua_cli.py auth-login --env <env>`；
  `udc_write(..., env="<env>")` 会自动走 `session_for_env` 拿到 host+cookie 再发写（两条通道优先级：cdp_port > host+cookie > env）。
- ⚠ 同账号再登录会让同身份旧 token 失效（同浏览器 profile / worker 会掉线）——非专供脚本账号需先确认。
