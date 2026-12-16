# 脱敏欠账（DESENSITIZE-DEBT）

> 记录时点：2026-12-16。口径来源：@hermes 第 3 阶段裁定二（本轮只洗活代码，存量记账）。
> 红线：线上客户标识（域名 / 租户 / appId / 账号 / token / 业务表名）不进仓库；
> 必须配置走的走环境变量或 `config/*.local.yaml`（对应 `config/*.example`），仓内只留占位符。

## 一、本轮已洗（活代码，不再包含真实域名）

| 文件 | 改动 |
|---|---|
| `tests/transport/test_page_fetch_get.py` | 2 处真实域名 → `TEST_HOST = "https://<test-host>/main/portal"` |
| `tools/cdp/microflow-panel-probe.js` | `BASE` 改为读 `process.env.XZ_BASE`，未配置 → `BLOCKED`（退出码 2），不静默打向真实环境；`--self-test` 不依赖 `BASE` |
| `tools/core/feishu_base_dump.js` | `TARGET` 改为读 `process.env.XZ_FEISHU_BASE`，未配置 → 退出码 2；页匹配从硬编码 appToken 改为按 URL pathname 匹配 |

## 二、存量欠账（本轮不动，登记在案）

| 位置 | 命中数 | 为什么不本轮处理 | 何时处理 |
|---|---:|---|---|
| `tools/cdp/snapshot/microflow-panel-probe-v3.1/v4.0/v5.0/v5.1/v5.2/v6.0.js` | 6 处（每份 1 处 `const BASE`） | 历史快照，改它等于伪造历史；已冻结，不进分发树 | 若决定对外发布快照，先整份脱敏并保留 sha256 前后对照，或干脆不入库 |
| `docs/audit/artifacts/rest/verify/results.jsonl` | 8 处 | 审计原始证据（外部抓取产物），`docs/audit/artifacts` 本就不进分发树 | 仅在打包发布证据包时按需脱敏；不要就地改写原始证据 |
| `tests/test_deidentification.py` | 2 处（L74 正则、L271 域名白名单） | 这是脱敏守卫自身的模式串，删了守卫就瞎了 | 永久保留；新增守卫见下 |

**风险**：上述存量仍在工作树里；只要有人把 `docs/audit/artifacts` 或 `tools/cdp/snapshot` 打包外发、截图贴外网，就等于泄漏。处置权在总控，是否现在批量洗由 @hermes 决定。

## 三、新增守卫

`tests/test_no_real_env_domain_in_live_code.py`：扫描 `tests/` 与 `tools/` 下**非 snapshot / 非 artifacts / 非脱敏守卫自身**的文本文件，
出现真实环境域名 token 即 fail。新代码不允许再带入；命中时要么改配置读，要么按上表登记到本文件并在守卫里显式豁免（豁免必须写在这里，不能静默）。
