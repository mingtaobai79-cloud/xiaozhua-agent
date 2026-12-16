"""契约映射 fail-loud + 覆盖度守卫。

- 映射指向不存在的契约 → 加载期 raise（不再静默跳过）；
- 每个 body 工具要么绑定契约，要么在已知未绑定名单里（不许悄悄多出来）。
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
sys.path.insert(0, str(ROOT))

from components.platform_operations.models import OperationStatus, UdcOperationContract  # noqa: E402
from components.platform_operations.registry import (  # noqa: E402
    UdcOperationRegistry, _apply_mapping,
)
from xiaozhua_host_bootstrap import bootstrap  # noqa: E402


def _c():
    return UdcOperationContract("real.op", "POST", "/x", "T", "R",
                                OperationStatus.OBSERVED, True)


def test_body_builder_mapping_to_missing_contract_raises():
    with pytest.raises(ValueError) as ei:
        _apply_mapping({"real.op": _c()}, {"ghost.op": "ghost_body"}, field="body_builder")
    assert "ghost.op" in str(ei.value) and "body_builder" in str(ei.value)


def test_readback_mapping_to_missing_contract_raises():
    spec = {"path": "/x/{id}", "id_from": "content", "expect": "exists"}
    with pytest.raises(ValueError) as ei:
        _apply_mapping({"real.op": _c()}, {"ghost.op": spec}, field="readback")
    assert "ghost.op" in str(ei.value) and "readback" in str(ei.value)


def test_apply_mapping_applies_when_present():
    contracts = {"real.op": _c()}
    _apply_mapping(contracts, {"real.op": "some_body"}, field="body_builder")
    assert contracts["real.op"].body_builder == "some_body"


def test_every_contract_body_builder_names_real_tool():
    caps = set(bootstrap(allow_network=False, credential_file=None))
    reg = UdcOperationRegistry.default().all()
    bad = {op: c.body_builder for op, c in reg.items() if c.body_builder and c.body_builder not in caps}
    assert not bad, bad


def test_unbound_body_tools_are_exactly_the_known_two():
    """24 个 *_body 工具里只剩 2 个未绑，且必须是这两个（有记录的原因）。"""
    caps = bootstrap(allow_network=False, credential_file=None)
    body_tools = {k for k in caps if k.endswith("_body")}
    reg = UdcOperationRegistry.default().all()
    bound = {c.body_builder for c in reg.values() if c.body_builder}
    assert body_tools - bound == {"entity_rule_body", "filter_plan_body"}
    # entity_rule_body：两步流程（checkSchema -> create），单步 builder 不能绑
    assert reg["udc.entity.rule.publish"].body_builder == ""
    # filter_plan_body：工具状态 UNVERIFIED，本批只离线构造校验
    assert reg["udc.filter.plan.create"].body_builder == ""


def test_filter_plan_and_rule_contracts_are_registered_but_unbound():
    reg = UdcOperationRegistry.default().all()
    assert "udc.filter.plan.create" in reg
    assert "udc.entity.rule.publish" in reg
    assert reg["udc.filter.plan.create"].write is True


def test_refer_config_builder_covers_both_ops():
    reg = UdcOperationRegistry.default().all()
    assert reg["udc.refer.config.create"].body_builder == "refer_config_body"
    assert reg["udc.refer.config.update"].body_builder == "refer_config_body"
    assert reg["udc.refer.config.create"].path.endswith("udcReferConfigCreateConfigInfoPost")
    assert reg["udc.refer.config.update"].path.endswith("udcReferConfigUpdateConfigInfoPost")


def test_legacy_deploy_rest_contract_no_longer_claims_the_graphql_builder():
    reg = UdcOperationRegistry.default().all()
    assert reg["udc.deploy.normal"].body_builder == ""
    assert reg["udc.deploy.deploy_normal"].body_builder == "app_deploy_body"
    assert reg["udc.deploy.deploy_normal"].builder_output == "envelope"
