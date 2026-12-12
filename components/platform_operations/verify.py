"""写后回读校验。

只回答一件事：**刚发出去的那条记录，现在在平台上按 id 读得到 / 已经读不到了吗**。

字段级一致性仍看契约里的 ``verification_rules`` 文本 —— 这里不假装验证了字段，
所以判定只给 VERIFIED（存在性与期望一致）/ MISMATCH / SKIPPED，不给"字段全对"。
"""
from __future__ import annotations

from typing import Any, Callable


def write_content(response_body: Any) -> Any:
    """从写响应里取 content：REST 在顶层 data.content，GraphQL 在 data.<op>.data.content。"""
    if not isinstance(response_body, dict):
        return None
    data = response_body.get("data")
    if isinstance(data, dict):
        if "content" in data:
            return data["content"]
        for value in data.values():
            if isinstance(value, dict) and isinstance(value.get("data"), dict):
                inner = value["data"]
                if "content" in inner:
                    return inner["content"]
    return None


def _target_id(id_from: str, response_body: Any, request_body: Any) -> Any:
    if id_from == "content":
        return write_content(response_body)
    field = id_from.split(":", 1)[-1]
    if not isinstance(request_body, dict):
        return None
    if field in request_body:
        return request_body[field]
    variables = request_body.get("variables")
    if isinstance(variables, dict):
        inner = variables.get("body")
        if isinstance(inner, dict):
            return inner.get(field)
    return None


def run_readback(contract: Any, *, response_body: Any, request_body: Any,
                 fetch: Callable[[str], Any] | None) -> dict[str, Any]:
    """按契约的 readback 规格回读一次，返回结论 dict。

    fetch 为 None 表示当前传输不支持回读（例如只有 POST 的浏览器通道），
    此时给 SKIPPED 并说明原因，不冒充通过。
    """
    spec = getattr(contract, "readback", None)
    if not spec:
        return {"status": "SKIPPED", "reason": "该契约没有登记回读规格"}
    if fetch is None:
        return {"status": "SKIPPED", "reason": "当前传输通道不支持回读"}
    target = _target_id(spec.get("id_from", "content"), response_body, request_body)
    if target in (None, ""):
        return {"status": "SKIPPED", "reason": "写响应与请求里都没有可回读的 id"}
    path = spec["path"].format(id=target)
    try:
        body = fetch(path)
    except Exception as exc:  # 网络/权限问题：如实报，不当成通过
        return {"status": "FAILED", "reason": f"回读请求失败：{exc}", "path": path}
    content = None
    if isinstance(body, dict):
        data = body.get("data")
        if isinstance(data, dict):
            content = data.get("content")
    present = content not in (None, "", [], {})
    expect = spec.get("expect", "exists")
    ok = present if expect == "exists" else not present
    return {
        "status": "VERIFIED" if ok else "MISMATCH",
        "expect": expect, "path": path, "target_id": str(target),
        "code": body.get("code") if isinstance(body, dict) else None,
        "present": present,
    }
