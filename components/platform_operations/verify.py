"""写后回读校验。

只回答一件事：**刚发出去的那条记录，现在在平台上按 id 读得到 / 已经读不到了吗**。

字段级一致性仍看契约里的 ``verification_rules`` 文本 —— 这里不假装验证了字段，
所以判定只给 VERIFIED（存在性与期望一致）/ MISMATCH / SKIPPED / FAILED，不给"字段全对"。

回读规格两种形态（契约的 ``readback``）：

1. 详情面（默认）：``{"path": "/service/udc/entity/{id}", "id_from": "content"|"request:<field>",
   "expect": "exists"|"absent"}``，一次 GET。
2. 列表面（POST）：``{"method": "POST", "path": "...", "body": {...}, "match": {"field": "id",
   "from": "request"|"response", "value": "<占位符>"}, "expect": "exists"|"absent"}``。
   占位符只认三种：``$app_id``（udc_write 的 application_id）、``$content``（写响应里的
   content）、``$request.<field>``（写请求 body 或 GraphQL variables.body 里的字段）。
   列表里按 ``match.field == value`` 精确命中即 VERIFIED；列表里找不到即 MISMATCH。

硬约束：规格缺任一必填字段 → SKIPPED 并说明缺什么，不用 ``verification_rules`` 文字顶替；
只做"列表/详情 + 按 id 或 code 精确命中"，不做模糊匹配；回读响应里拿不到列表 → FAILED
（无法判定不等于通过）。
"""
from __future__ import annotations

from typing import Any, Callable

_MISSING = object()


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


def _dig(obj: Any, dotted: str) -> Any:
    cur = obj
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return _MISSING
        cur = cur[part]
    return cur


def _request_field(request_body: Any, field: str) -> Any:
    """写请求里的字段：顶层 / variables.params0 / variables.body / 点号路径。"""
    if not isinstance(request_body, dict):
        return _MISSING
    hit = _dig(request_body, field)
    if hit is not _MISSING:
        return hit
    variables = request_body.get("variables")
    if isinstance(variables, dict):
        hit = _dig(variables, field)
        if hit is not _MISSING:
            return hit
        for wrapper in ("params0", "body"):
            inner = variables.get(wrapper)
            if isinstance(inner, dict) and field in inner:
                return inner[field]
    return _MISSING


def _target_id(id_from: str, response_body: Any, request_body: Any) -> Any:
    if id_from == "content":
        return write_content(response_body)
    if id_from.startswith("content."):
        # 写响应 content 是对象（如 filter-plan create 返回 {id, guid, planType, ...}）
        cur = write_content(response_body)
        for key in id_from.split(".")[1:]:
            if not isinstance(cur, dict):
                return None
            cur = cur.get(key)
        return cur
    field = id_from.split(":", 1)[-1]
    got = _request_field(request_body, field)
    return None if got is _MISSING else got


def _resolve(tpl: Any, ctx: dict[str, Any]) -> Any:
    """占位符解析：$app_id / $content / $request.<field>；未知占位符 → _MISSING（不猜）。"""
    if isinstance(tpl, dict):
        out = {}
        for k, v in tpl.items():
            rv = _resolve(v, ctx)
            if rv is _MISSING:
                return _MISSING
            out[k] = rv
        return out
    if isinstance(tpl, list):
        out = []
        for v in tpl:
            rv = _resolve(v, ctx)
            if rv is _MISSING:
                return _MISSING
            out.append(rv)
        return out
    if isinstance(tpl, str) and tpl.startswith("$"):
        if tpl == "$app_id":
            val = ctx.get("app_id")
            return _MISSING if val in (None, "") else val
        if tpl == "$content":
            val = ctx.get("content")
            return _MISSING if val in (None, "", [], {}) else val
        if tpl.startswith("$request."):
            return _request_field(ctx.get("request"), tpl.split(".", 1)[1])
        return _MISSING
    return tpl


def _as_list(response: Any) -> list | None:
    if isinstance(response, list):
        return response
    if not isinstance(response, dict):
        return None
    data = response.get("data")
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        content = data.get("content")
        if isinstance(content, list):
            return content
        for value in data.values():
            if isinstance(value, dict) and isinstance(value.get("data"), dict):
                inner = value["data"].get("content")
                if isinstance(inner, list):
                    return inner
    return None


def _object_content(response: Any) -> tuple[bool, dict | None]:
    """单对象回读面：返回 (响应里有没有 content 字段, content 若是 dict 则为它)。"""
    if not isinstance(response, dict):
        return False, None
    data = response.get("data")
    if isinstance(data, dict):
        if "content" in data:
            c = data["content"]
            return True, (c if isinstance(c, dict) else None)
        for value in data.values():
            if isinstance(value, dict) and isinstance(value.get("data"), dict):
                inner = value["data"]
                if "content" in inner:
                    c = inner["content"]
                    return True, (c if isinstance(c, dict) else None)
    return False, None


def _collect_path(root: Any, path: str) -> list | None:
    """按路径收集列表项：``"categories[].enums"`` → 每段取同名键，遇列表展开。

    ``root`` 必须是 dict（嵌套读面的 content 对象）；**第一段键不存在 → 返回 None**
    （说明路径写错/读面形状变了，不能当成「空列表」去让 ``expect:absent`` 假通过）。
    """
    raw = str(path or "")
    tokens = [t for t in raw.replace("[]", "").split(".") if t]
    if not tokens:
        return None
    if isinstance(root, list) and raw.startswith("[]"):
        # content 本身就是数组：`[].scalabilityDtoList` 每项取键 `scalabilityDtoList` 展开
        cur: list = list(root)
    elif isinstance(root, dict):
        if tokens[0] not in root:
            return None
        cur = [root]
    else:
        return None
    for tok in tokens:
        nxt: list = []
        for obj in cur:
            if not isinstance(obj, dict) or tok not in obj:
                continue
            v = obj[tok]
            if isinstance(v, list):
                nxt.extend(v)
            elif isinstance(v, dict):
                nxt.append(v)
        cur = nxt
    return cur


def _cond_hit(item: dict, conds: list) -> bool:
    """单条记录是否满足全部条件；条件值若是列表（``$request.ids``）→ 命中任一即算。"""
    for f, want in conds:
        got = str(item.get(f))
        if isinstance(want, list):
            if got not in want:
                return False
        elif got != want:
            return False
    return True


def _match_out(spec: dict[str, Any], resolved: list) -> Any:
    if isinstance(spec.get("match"), dict):
        return {"field": resolved[0][0], "value": resolved[0][1]}   # 旧形状不变
    return [{"field": f, "value": v} for f, v in resolved]


def _norm_match(match: Any):
    """match → (条件列表, 错误原因)。

    支持两种写法：单个 dict（旧写法）或非空 list[dict]（多条件与，须命中**同一条**记录）。
    """
    if isinstance(match, dict):
        conds = [match]
    elif isinstance(match, list) and match and all(isinstance(m, dict) for m in match):
        conds = list(match)
    else:
        return None, "match 必须是 dict 或非空 list[dict]"
    missing = []
    for i, c in enumerate(conds):
        pre = "match." if isinstance(match, dict) else f"match[{i}]."
        missing += [pre + k for k in ("field", "from", "value") if k not in c]
        if "from" in c and c.get("from") not in ("request", "response"):
            return None, (f"{pre}from 非法：{c.get('from')!r}"
                          "（只认 request|response）")
    if missing:
        return None, "回读规格缺必填字段：" + ", ".join(missing)
    return conds, None


def _post_readback(spec: dict[str, Any], *, response_body: Any, request_body: Any,
                   post: Callable[[str, Any], Any] | None, application_id: Any) -> dict[str, Any]:
    missing = [k for k in ("path", "body", "match") if k not in spec]
    if missing:
        return {"status": "SKIPPED", "reason": f"回读规格缺必填字段：{', '.join(missing)}"}
    conds, err = _norm_match(spec.get("match"))
    if err:
        return {"status": "SKIPPED", "reason": err}
    conds = conds or []
    if post is None:
        return {"status": "SKIPPED", "reason": "当前传输通道不支持 POST 列表回读"}

    ctx = {"app_id": application_id, "content": write_content(response_body),
           "request": request_body}
    resolved_body = _resolve(spec["body"], ctx)
    resolved = []
    for c in conds:
        v = _resolve(c["value"], ctx)
        if v is _MISSING:
            break
        if isinstance(v, (list, tuple)):
            if not v:          # 空列表无法命中任何记录，也不能当成通过
                break
            resolved.append((c["field"], [str(x) for x in v]))
        else:
            resolved.append((c["field"], str(v)))
    if resolved_body is _MISSING or len(resolved) != len(conds):
        return {"status": "SKIPPED",
                "reason": "回读规格的占位符无法从入参/写响应解析（$app_id / $content / $request.<field>）"}
    try:
        body = post(spec["path"], resolved_body)
    except Exception as exc:  # 网络/权限问题：如实报，不当成通过
        return {"status": "FAILED", "reason": f"回读请求失败：{exc}", "path": spec["path"]}
    kind = spec.get("kind", "list")
    if kind not in ("list", "object"):
        return {"status": "SKIPPED", "reason": f"回读规格 kind={kind!r} 不在支持范围（list|object）"}
    match_out = _match_out(spec, resolved)
    expect = spec.get("expect", "exists")
    if kind == "object":
        found, obj = _object_content(body)
        if not found:
            return {"status": "FAILED", "reason": "回读响应里找不到 content 字段",
                    "path": spec["path"]}
        present = bool(obj)
        hit = present and _cond_hit(obj, resolved)
        ok = hit if expect == "exists" else (not present)
        return {
            "status": "VERIFIED" if ok else "MISMATCH",
            "expect": expect, "path": spec["path"], "method": "POST", "kind": "object",
            "match": match_out, "present": present, "hit": hit,
        }
    list_path = spec.get("list_path")
    if list_path:
        found, obj = _object_content(body)
        if found and not isinstance(obj, dict):
            # 读面形状变了：content 本该是对象（嵌套树），不能退化成「空列表」
            return {"status": "FAILED",
                    "reason": "带 list_path 的回读需要 content 是对象（嵌套读面），实际不是",
                    "path": spec["path"]}
        items = _collect_path(obj, str(list_path)) if found else None
        if items is None:
            return {"status": "FAILED",
                    "reason": f"list_path={list_path!r} 在回读响应里不存在（路径写错或读面形状变了）",
                    "path": spec["path"]}
    else:
        items = _as_list(body)
        if items is None:
            return {"status": "FAILED", "reason": "回读响应里找不到列表（data.content 不是数组）",
                    "path": spec["path"]}
    hit = any(isinstance(it, dict) and _cond_hit(it, resolved) for it in items)
    ok = hit if expect == "exists" else not hit
    return {
        "status": "VERIFIED" if ok else "MISMATCH",
        "expect": expect, "path": spec["path"], "method": "POST",
        "match": match_out, "present": hit,
        "list_len": len(items),
    }


def run_readback(contract: Any, *, response_body: Any, request_body: Any,
                 fetch: Callable[[str], Any] | None,
                 post: Callable[[str, Any], Any] | None = None,
                 application_id: Any = None) -> dict[str, Any]:
    """按契约的 readback 规格回读一次，返回结论 dict。

    fetch 为 None 表示当前传输不支持 GET 回读（例如只有 POST 的浏览器通道），
    此时给 SKIPPED 并说明原因，不冒充通过。POST 列表回读走 ``post(path, body)``。
    """
    spec = getattr(contract, "readback", None)
    if not spec:
        return {"status": "SKIPPED", "reason": "该契约没有登记回读规格"}
    method = str(spec.get("method", "GET")).upper()
    if method == "POST":
        return _post_readback(spec, response_body=response_body, request_body=request_body,
                              post=post, application_id=application_id)
    if method != "GET":
        return {"status": "SKIPPED", "reason": f"回读规格 method={method} 不在支持范围（GET|POST）"}
    if "path" not in spec:
        return {"status": "SKIPPED", "reason": "回读规格缺必填字段：path"}
    if fetch is None:
        return {"status": "SKIPPED", "reason": "当前传输通道不支持回读"}
    path_tpl = str(spec["path"])
    needs_id = "{id}" in path_tpl
    target = _target_id(spec.get("id_from", "content"), response_body, request_body)
    if needs_id and target in (None, ""):
        return {"status": "SKIPPED", "reason": "写响应与请求里都没有可回读的 id"}
    if "{app}" in path_tpl and application_id in (None, ""):
        return {"status": "SKIPPED", "reason": "回读路径需要 {app} 但没传 application_id"}
    path = path_tpl
    if needs_id:
        path = path.replace("{id}", str(target))
    if "{app}" in path:
        path = path.replace("{app}", str(application_id))
    try:
        body = fetch(path)
    except Exception as exc:  # 网络/权限问题：如实报，不当成通过
        return {"status": "FAILED", "reason": f"回读请求失败：{exc}", "path": path}
    expect = spec.get("expect", "exists")
    # GET + match：数组读面（GET 返回 data.content 数组）按条件与 expect 判存在/不存在
    if spec.get("match"):
        conds, err = _norm_match(spec["match"])
        if err:
            return {"status": "SKIPPED", "reason": err}
        conds = conds or []
        ctx = {"app_id": application_id, "content": write_content(response_body),
               "request": request_body}
        resolved = []
        for c in conds:
            v = _resolve(c["value"], ctx)
            if v is _MISSING:
                break
            if isinstance(v, (list, tuple)):
                if not v:
                    break
                resolved.append((c["field"], [str(x) for x in v]))
            else:
                resolved.append((c["field"], str(v)))
        if len(resolved) != len(conds):
            return {"status": "SKIPPED",
                    "reason": "回读规格的占位符无法从入参/写响应解析（$app_id / $content / $request.<field>）"}
        lp = spec.get("list_path")
        if lp:
            raw_content = None
            if isinstance(body, dict) and isinstance(body.get("data"), dict):
                raw_content = body["data"].get("content")
            items = _collect_path(raw_content, str(lp)) if raw_content is not None else None
            if items is None:
                return {"status": "FAILED",
                        "reason": f"list_path={lp!r} 在 GET 回读响应里不存在（路径写错或读面形状变了）",
                        "path": path}
        else:
            items = _as_list(body)
            if items is None:
                return {"status": "FAILED", "reason": "回读响应里找不到列表（GET 读面 data.content 不是数组）",
                        "path": path}
        hit = any(isinstance(it, dict) and _cond_hit(it, resolved) for it in items)
        ok = hit if expect == "exists" else not hit
        return {
            "status": "VERIFIED" if ok else "MISMATCH",
            "expect": expect, "path": path, "method": "GET", "kind": "list",
            "match": _match_out(spec, resolved), "present": hit, "hit": hit,
            "list_len": len(items),
            "code": body.get("code") if isinstance(body, dict) else None,
        }
    content = None
    if isinstance(body, dict):
        data = body.get("data")
        if isinstance(data, dict):
            content = data.get("content")
    present = content not in (None, "", [], {})
    ok = present if expect == "exists" else not present
    return {
        "status": "VERIFIED" if ok else "MISMATCH",
        "expect": expect, "path": path, "target_id": str(target) if target is not None else None,
        "code": body.get("code") if isinstance(body, dict) else None,
        "present": present,
    }
