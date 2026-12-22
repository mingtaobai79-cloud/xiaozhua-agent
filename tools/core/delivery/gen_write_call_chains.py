"""从 registry 生成 docs/operation-contracts/udc/WRITE-CALL-CHAINS.md（写契约调用链总表）。"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from components.platform_operations.registry import UdcOperationRegistry  # noqa: E402


def main():
    reg = UdcOperationRegistry.default().all()
    lines = [
        "# UDC 写契约调用链总表（registry 生成物，勿手改）",
        "",
        "生成：`python tools/core/delivery/gen_write_call_chains.py`。每条写契约：operation → 请求（method path + 信封）→ body 构造器 → 回读规格 → 证据状态。",
        "",
        "请求公共规则：`udc_write(op, appId, body, env=... | host+cookie | cdp_port, confirm=True)`；"
        "GraphQL 契约（path 含 `graphql?<Op>`）的裸业务 body 由 udc_write 自动包 `{query,variables:{params0}}`（已带 query 的原样放行）；"
        "回读规格（readback）有则写后自动回读判 VERIFIED/MISMATCH，无则 SKIPPED；两步契约（pre_check）先校验不中不主写。",
        "",
        "| operation | 请求 | 请求类型 | body 构造器 | 回读 | 状态 |",
        "|---|---|---|---|---|---|",
    ]
    ws = [(k, c) for k, c in sorted(reg.items()) if c.write]
    for k, c in ws:
        gql = " (GraphQL 自动信封)" if "graphql?" in c.path else ""
        rt = (c.request_type or "").replace("|", "/").replace("\n", " ")[:70]
        bb = c.body_builder or "—"
        if c.readback:
            rb = "POST 列表" if str(c.readback.get("method", "GET")).upper() == "POST" else "GET"
            rb += f" → {c.readback.get('expect', 'exists')}"
        else:
            rb = "—（无规格）"
        lines.append(f"| `{k}` | {c.method} `{c.path}`{gql} | {rt} | {bb} | {rb} | {c.status.value} |")
    lines += ["", f"合计写契约 **{len(ws)}** 条；其中带回读规格 **{sum(1 for _, c in ws if c.readback)}** 条；带 body 构造器 **{sum(1 for _, c in ws if c.body_builder)}** 条。", ""]
    out = ROOT / "docs" / "operation-contracts" / "udc" / "WRITE-CALL-CHAINS.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print("wrote", out, "writes", len(ws))


if __name__ == "__main__":
    main()
