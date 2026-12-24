"""编译构建日志拉取（backBuild.log）：storageKey 提取 / 归类 / 取数失败不能冒充 0 错。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from components.construction.compile_log import (  # noqa: E402
    classify_compile_log, fetch_compile_log, _storage_key,
)

BUILD_INFO_TEXT = ("[INFO] 后端编译 后端构建详细日志:http://h/service//udc/file/download"
                   "?storageKey=compile-info/123/20261121034003/backBuild.log")


def test_storage_key_from_build_info_text():
    assert _storage_key(BUILD_INFO_TEXT) == "compile-info/123/20261121034003/backBuild.log"
    assert _storage_key("no log here") == ""
    # frontBuild.log 同形态（LIVE：构建信息文本里两个都在）
    assert _storage_key("storageKey=compile-info/1/2/frontBuild.log").endswith("frontBuild.log")


def test_classify_counts_maven_errors():
    text = "\n".join([
        "[INFO] Building demo-ext 1.0",
        "[ERROR] /x/demo/Foo.java:[12,5] cannot find symbol",
        "[ERROR] /x/demo/Foo.java:[12,5] cannot find symbol",
        "COMPILATION ERROR",
        "[INFO] BUILD FAILURE",
    ])
    c = classify_compile_log(text)
    assert c["lines"] == 5 and c["errorCount"] == 3
    assert any("cannot find symbol" in e for e in c["errors"])


def test_fetch_compile_log_is_ok_and_classified():
    seen = {}

    def getter(p):
        seen["path"] = p
        return "[ERROR] Foo.java:[1,1] error: x"

    r = fetch_compile_log(host="h", cookie="c", storage_key="compile-info/1/2/backBuild.log",
                          getter=getter)
    assert r["status"] == "OK" and r["errorCount"] == 1
    assert "backBuild.log" in seen["path"] and "storageKey=" in seen["path"]


def test_fetch_compile_log_html_is_error_not_zero():
    r = fetch_compile_log(host="h", cookie="c", storage_key="k",
                          getter=lambda p: "<html><body>login</body></html>")
    assert r["status"] == "ERROR" and "HTML" in r["reason"]


def test_fetch_compile_log_no_key_is_skipped():
    assert fetch_compile_log(host="h", cookie="c", storage_key="")["status"] == "SKIPPED"
