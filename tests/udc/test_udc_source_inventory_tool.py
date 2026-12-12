"""盘点器的最小自检：能提取、能差集、不把候选当契约。"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "tools" / "core" / "platform" / "audit_udc_sources.py"

REGISTRY = '''
contracts["udc.entity.create"] = UdcOperationContract(
    "udc.entity.create", "POST", "/udc/entity",
)
'''


def test_extracts_paths_graphql_and_diff(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    (src / "capture.md").write_text(
        "POST /service/udc/entity/attribute\n"
        "GET /service/udc/entity/primary/select-by-appid/{appId}\n"
        "mutation udcEntityDeletePost(body: $body)\n"
        "见 udc.entity.create 与 udc.page.delete\n",
        encoding="utf-8",
    )
    reg = tmp_path / "registry.py"
    reg.write_text(REGISTRY, encoding="utf-8")
    out = tmp_path / "inv.json"
    result = subprocess.run(
        [sys.executable, str(TOOL), "--source", str(src), "--registry", str(reg), "--output", str(out)],
        capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(out.read_text(encoding="utf-8"))
    assert "/service/udc/entity/attribute" in report["captured_rest_paths"]
    assert "udcEntityDeletePost" in report["captured_graphql_operations"]
    assert "udc.page.delete" in report["captured_operation_ids_not_in_registry"]
    assert "udc.entity.create" in report["registry_operations_not_seen_in_captures"] or \
        "udc.entity.create" not in report["captured_operation_ids_not_in_registry"]


def test_drops_placeholder_paths(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    (src / "doc.md").write_text(
        "POST /service/udc/graphql?udcEntityPost\n"
        "路径写作 /service/udc/<域>\n",
        encoding="utf-8",
    )
    reg = tmp_path / "registry.py"
    reg.write_text(REGISTRY, encoding="utf-8")
    out = tmp_path / "inv.json"
    subprocess.run(
        [sys.executable, str(TOOL), "--source", str(src), "--registry", str(reg), "--output", str(out)],
        check=True, capture_output=True, text=True,
    )
    report = json.loads(out.read_text(encoding="utf-8"))
    assert not any("<" in p for p in report["captured_rest_paths"])
    assert not any("graphql?" in p for p in report["captured_rest_paths"])
