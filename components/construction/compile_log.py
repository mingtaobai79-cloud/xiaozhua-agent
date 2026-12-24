"""编译构建日志（backBuild.log）拉取与归类。

构建 FAIL 的原因分两类：一致性检测（在构建信息文本里）和**编译**（在 backBuild.log 里）。
本模块只做后者：从构建信息里取 `compile-info/<appId>/<buildVersion>/backBuild.log`
（或用 deploy 记录的 compileLogUrl），带 cookie 下载，按 maven 的 `ERROR` 行归类。

事实：core/facts/udc/write-chain/extend-code-reference.md §4、
      core/facts/udc/write-chain/build-deploy-live-workflow.md §8。
"""
from __future__ import annotations

import re
import urllib.parse
from typing import Any, Callable

BACKBUILD_RE = re.compile(
    r"storageKey=(compile-info/[^/\s\"']+/[^/\s\"']+/(?:back|front)Build\.log)"
)
#: maven 编译错误行（javac 输出形态：`[ERROR] 文件.java:[12,5] cannot find symbol`）
MAVEN_ERR_RE = re.compile(
    r"^\[ERROR\]|COMPILATION ERROR|BUILD FAILURE|error:|cannot find symbol", re.IGNORECASE)

#: 正斜杠拼路径（本机 MSYS 默认；Windows 也可用）
def _storage_key(*texts: str) -> str:
    """从日志/构建信息文本里找出 backBuild.log 的 storageKey。"""
    for t in texts:
        m = BACKBUILD_RE.search(str(t or ""))
        if m:
            return m.group(1)
    return ""


def classify_compile_log(text: str, limit: int = 40) -> dict[str, Any]:
    """把 backBuild.log 按错误行归类，去重。"""
    errs, seen = [], set()
    total = 0
    for raw in str(text or "").splitlines():
        total += 1
        line = raw.rstrip()
        if not line.strip() or line.strip() in seen:
            continue
        seen.add(line.strip())
        if MAVEN_ERR_RE.search(line):
            errs.append(line.strip()[:500])
    return {"lines": total, "errorCount": len(errs), "errors": errs[:limit]}


def fetch_compile_log(*, host: str, cookie: str, storage_key: str,
                      getter: Callable[[str], str] | None = None,
                      limit: int = 60_000) -> dict[str, Any]:
    """按 storageKey 下载编译日志正文。getter(path) -> text 可注入（测试用）。

    路径必须带 `/service/udc/file/download?storageKey=`：无此接口的 404 是负证据。
    """
    if not storage_key:
        return {"status": "SKIPPED", "reason": "没有 backBuild.log 的 storageKey"}
    path = "/service/udc/file/download?storageKey=" + urllib.parse.quote(storage_key, safe="")
    if getter is None:
        from components.construction.p5_pipeline import _HttpAdapter
        def getter(p: str) -> str:  # noqa: ANN001
            return _HttpAdapter(host=host, cookie=cookie).get_text(p)
    try:
        text = getter(path)
    except Exception as e:
        return {"status": "ERROR", "reason": "%s: %s" % (type(e).__name__, e),
                "storageKey": storage_key}
    if not text:
        return {"status": "ERROR", "reason": "响应空", "storageKey": storage_key}
    if text.lstrip().lstrip("\ufeff").startswith("<!DOCTYPE html") or "<html" in text[:400].lower():
        return {"status": "ERROR", "reason": "拿到 HTML（登录态/路径不对）", "storageKey": storage_key}
    return {"status": "OK", "storageKey": storage_key, "text": text[:limit],
            **classify_compile_log(text)}
