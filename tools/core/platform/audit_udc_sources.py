"""把抓包/验收快照里的 UDC 请求与 operation registry 做差集。

用途：盘点"抓到过但还没登记成契约"的接口，避免它们只留在仓外快照里。
不做的事：不联网、不发请求、不把候选直接当契约。候选只有补齐
method / path / DTO / 回读规则后，才能手工登记进 registry。

口径与局限：
- GraphQL operation 名与 REST 路径是**证据候选**；组合请求（一次带多个 op）
  会被拆开，文档里的举例路径也会被收进来，因此结果必须人工筛。
- 只读文本，不解析抓包二进制；har/jsonl 按文本行扫。
- 输出默认不落仓内；需要留档时显式给 --output。
"""
from __future__ import annotations

import argparse
import json
import re
from collections.abc import Iterable
from pathlib import Path

TEXT_SUFFIXES = {".md", ".json", ".jsonl", ".py", ".txt", ".har", ".log"}
GRAPHQL_RE = re.compile(
    r"\budc[A-Z][A-Za-z0-9]+(?:Post|Get|Update|Delete|Search|Create|Check|Select)[A-Za-z0-9]*\b"
)
PATH_RE = re.compile(r"(?:/service)?/udc(?:/[A-Za-z0-9_./?{}=<>:-]+)+")
OP_RE = re.compile(r"\b(?:udc|setting)\.[a-z][A-Za-z0-9_.-]{2,}\b")


def _files(root: Path) -> Iterable[Path]:
    for path in root.rglob("*"):
        if path.is_file() and path.suffix.lower() in TEXT_SUFFIXES:
            yield path


def _clean_path(value: str) -> str | None:
    value = value.rstrip(".,;:，。；：)】]>")
    if any(x in value for x in ("<", ">", "…", "（", "）", "★", "，", "。")):
        return None
    if value.count("/") < 2 or len(value) > 180:
        return None
    if value.startswith("/service/udc/graphql?"):
        return None
    return value


def registry_operations(registry_file: Path) -> set[str]:
    text = registry_file.read_text(encoding="utf-8", errors="ignore")
    found = set(re.findall(r'contracts\["([^"]+)"\]\s*=\s*UdcOperationContract', text))
    found.update(
        re.findall(r'\("((?:udc|setting)\.[^"]+)",\s*"(?:GET|POST|PUT|PATCH|DELETE|DB)"', text)
    )
    return found


def collect(root: Path) -> tuple[set[str], set[str], set[str], int]:
    operations: set[str] = set()
    paths: set[str] = set()
    graphql: set[str] = set()
    file_count = 0
    for path in _files(root):
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if "/service/udc" not in text and "udc/graphql" not in text and "udc." not in text:
            continue
        file_count += 1
        operations.update(OP_RE.findall(text))
        graphql.update(GRAPHQL_RE.findall(text))
        paths.update(
            cleaned
            for raw in PATH_RE.findall(text)
            if (cleaned := _clean_path(raw)) is not None
        )
    return operations, paths, graphql, file_count


def build_report(sources: list[Path], registry_file: Path) -> dict:
    registry = registry_operations(registry_file)
    source_ops: set[str] = set()
    source_paths: set[str] = set()
    source_graphql: set[str] = set()
    files = 0
    for root in sources:
        ops, paths, graphql, count = collect(root)
        source_ops |= ops
        source_paths |= paths
        source_graphql |= graphql
        files += count
    return {
        "kind": "udc-source-inventory",
        "read_only": True,
        "source_files_scanned": files,
        "registry_operation_count": len(registry),
        "captured_operation_ids": sorted(source_ops),
        "captured_rest_paths": sorted(source_paths),
        "captured_graphql_operations": sorted(source_graphql),
        "captured_operation_ids_not_in_registry": sorted(source_ops - registry),
        "registry_operations_not_seen_in_captures": sorted(registry - source_ops),
        "notes": [
            "GraphQL operation names and REST paths are evidence candidates, not executable contracts.",
            "Combined request URLs and prose examples are deduplicated but not promoted to LIVE.",
            "Every write candidate needs request shape, evidence level, write gate and readback before registry entry.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", action="append", required=True, type=Path)
    parser.add_argument("--registry", required=True, type=Path)
    parser.add_argument("--output", type=Path, help="留档路径；不给则只打印摘要")
    args = parser.parse_args()

    report = build_report(args.source, args.registry)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "output": str(args.output) if args.output else None,
        "source_files_scanned": report["source_files_scanned"],
        "registry_operation_count": report["registry_operation_count"],
        "captured_operation_ids": len(report["captured_operation_ids"]),
        "captured_rest_paths": len(report["captured_rest_paths"]),
        "captured_graphql_operations": len(report["captured_graphql_operations"]),
        "new_operation_candidates": len(report["captured_operation_ids_not_in_registry"]),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
