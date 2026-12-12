"""契约的三段式：组装（body_builder）→ 发（path/write）→ 校验（readback）。

这三样必须同时在契约里，否则使用者得自己猜用哪个工具造 body、又叫什么 operation。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).parents[2]
sys.path.insert(0, str(ROOT))

from components.platform_operations.registry import UdcOperationRegistry  # noqa: E402
from xiaozhua_host_bootstrap import bootstrap  # noqa: E402


def test_every_body_builder_names_a_real_tool():
    caps = set(bootstrap())
    bad = {c.operation_id: c.body_builder for c in UdcOperationRegistry.default().all().values()
           if c.body_builder and c.body_builder not in caps}
    assert not bad, f"body_builder 指向不存在的工具：{bad}"


def test_body_builder_only_on_write_contracts():
    bad = [c.operation_id for c in UdcOperationRegistry.default().all().values()
           if c.body_builder and not c.write]
    assert not bad, f"只读契约不该挂组装入口：{bad}"


def test_readback_only_on_write_contracts():
    bad = [c.operation_id for c in UdcOperationRegistry.default().all().values()
           if c.readback and not c.write]
    assert not bad, f"只读契约不该挂回读规格：{bad}"


def test_search_output_carries_all_three_legs():
    b = bootstrap(allow_network=False, credential_file=None)
    rows = b["udc_contract_search"](term="udc.enum.create")["matches"]
    hit = next(r for r in rows if r["operation_id"] == "udc.enum.create")
    assert hit["body_builder"] == "enum_body"
    assert hit["path"] and hit["write"] is True
    assert hit["verification_rules"]


def test_entity_create_has_readback_but_no_builder():
    c = UdcOperationRegistry.default().get("udc.entity.create")
    assert c.body_builder == ""          # 实体 DTO 没有专用构造器
    assert c.readback["expect"] == "exists"
