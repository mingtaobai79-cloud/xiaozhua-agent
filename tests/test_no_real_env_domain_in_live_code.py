"""活代码里不许出现真实环境域名（脱敏守卫）。

扫描 tests/ 与 tools/ 下的文本文件；豁免**按仓库相对前缀**，不按目录段名
（都登记在 docs/audit/DESENSITIZE-DEBT.md）：
  - tools/cdp/snapshot/ ：历史快照，改它等于伪造历史
  - docs/audit/artifacts/ ：原始审计证据，不进分发树
  - tests/test_deidentification.py：脱敏守卫自身的模式串
  - 本文件：token 由两段拼接，源码里不出现完整 token
新出现的 `tools/<任意>/snapshot/` 或 `tests/.../artifacts/` **不豁免**（有测试兜底）。
"""
from pathlib import Path

ROOT = Path(__file__).parents[1]
TOKEN = "changhong" + "it"
SCAN_ROOTS = ("tests", "tools")
SUFFIXES = {".py", ".js", ".mjs", ".cjs", ".ts", ".json", ".jsonl", ".md",
            ".yaml", ".yml", ".txt", ".sh", ".html", ".csv"}
SELF = Path(__file__).resolve()
# 按仓库相对前缀豁免（不放行任意叫 snapshot/artifacts 的新目录）
EXEMPT_PREFIXES = ("tools/cdp/snapshot/", "docs/audit/artifacts/")
EXEMPT_FILES = ("tests/test_deidentification.py",
                "tests/test_no_real_env_domain_in_live_code.py")


def _exempt(path: Path) -> bool:
    rel = path.resolve().relative_to(ROOT.resolve()).as_posix()
    if "__pycache__" in rel.split("/") or rel.endswith(".pyc"):
        return True
    if rel in EXEMPT_FILES:
        return True
    return any(rel.startswith(prefix) for prefix in EXEMPT_PREFIXES)


def _hits():
    offenders, scanned = {}, 0
    for root in SCAN_ROOTS:
        for p in (ROOT / root).rglob("*"):
            if not p.is_file() or p.suffix not in SUFFIXES or _exempt(p):
                continue
            scanned += 1
            try:
                text = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if TOKEN in text:
                rel = p.relative_to(ROOT).as_posix()
                offenders[rel] = text.count(TOKEN)
    return offenders, scanned


def test_live_code_has_no_real_env_domain():
    offenders, scanned = _hits()
    assert not offenders, (
        "以下活代码文件仍含真实环境域名，改成配置读或登记到 docs/audit/DESENSITIZE-DEBT.md 后显式豁免："
        f"{offenders}")


def test_guard_actually_scans_files():
    """防守卫空转：至少要扫到一批文件。"""
    _, scanned = _hits()
    assert scanned > 20, f"守卫只扫到 {scanned} 个文件，路径或后缀过滤可能写错了"


def test_exemptions_are_prefix_based_not_any_dir_named_snapshot():
    """只有登记过的前缀豁免；新出现的 tools/foo/snapshot/ 不自动免检。"""
    assert _exempt(ROOT / "tools" / "cdp" / "snapshot" / "anything.js") is True
    assert _exempt(ROOT / "tools" / "foo" / "snapshot" / "leak.js") is False
    assert _exempt(ROOT / "tests" / "x" / "artifacts" / "leak.json") is False
    assert _exempt(ROOT / "docs" / "audit" / "artifacts" / "results.jsonl") is True
