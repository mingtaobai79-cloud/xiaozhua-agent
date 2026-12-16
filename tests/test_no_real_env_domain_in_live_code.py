"""活代码里不许出现真实环境域名（脱敏守卫）。

扫描 tests/ 与 tools/ 下的文本文件；以下豁免（都登记在 docs/audit/DESENSITIZE-DEBT.md）：
  - tools/cdp/snapshot/**：历史快照，改它等于伪造历史
  - 任意 artifacts/ 目录：原始审计证据，不进分发树
  - tests/test_deidentification.py：脱敏守卫自身的模式串
  - 本文件：token 由两段拼接，源码里不出现完整 token
"""
from pathlib import Path

ROOT = Path(__file__).parents[1]
TOKEN = "changhong" + "it"
SCAN_ROOTS = ("tests", "tools")
SUFFIXES = {".py", ".js", ".mjs", ".cjs", ".ts", ".json", ".jsonl", ".md",
            ".yaml", ".yml", ".txt", ".sh", ".html", ".csv"}
SELF = Path(__file__).resolve()


def _exempt(path: Path) -> bool:
    rel = path.resolve().relative_to(ROOT.resolve())
    parts = rel.parts
    if "__pycache__" in parts or path.suffix == ".pyc":
        return True
    if "snapshot" in parts or "artifacts" in parts:
        return True
    if path.name == "test_deidentification.py":
        return True
    if path.resolve() == SELF:
        return True
    return False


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
