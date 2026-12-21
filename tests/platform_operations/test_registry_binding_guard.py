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


def test_every_body_tool_is_bound_to_a_contract():
    """25 个 *_body 工具全部有契约可发（2026-12-21 收口：不再有未绑的 body 工具）。"""
    caps = bootstrap(allow_network=False, credential_file=None)
    body_tools = {k for k in caps if k.endswith("_body")}
    reg = UdcOperationRegistry.default().all()
    bound = {c.body_builder for c in reg.values() if c.body_builder}
    assert body_tools - bound == set(), f"未绑的 *_body 工具：{sorted(body_tools - bound)}"
    # entity_rule_body：raw，udc_write 会自动走 pre_check（checkSchema）→ create
    assert reg["udc.entity.rule.publish"].body_builder == "entity_rule_body"
    assert reg["udc.entity.rule.publish"].builder_output == "raw"
    # filter_plan_body：envelope，{"operation","body"} 直接喂 udc_write
    assert reg["udc.filter.plan.create"].body_builder == "filter_plan_body"
    assert reg["udc.filter.plan.create"].builder_output == "envelope"


def test_filter_plan_and_rule_contracts_are_registered_and_bound():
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


def test_delete_contracts_for_event_and_refer_config_exist():
    """事件/参照配置的删除写契约：没它们，写闭环的「删→回读不在」做不到（claude 因此 BLOCKED）。"""
    from xiaozhua_host_bootstrap import udc_write_path
    reg = UdcOperationRegistry.default().all()
    ev = reg["udc.event.delete"]
    assert ev.write is True and ev.path.endswith("udcEventDeletePost")
    assert udc_write_path(ev.path) == "/service/udc/graphql?udcEventDeletePost"
    rf = reg["udc.refer.config.delete"]
    assert rf.write is True
    assert rf.path == "/service/udc/refer-config/delete-by-group-id"
    assert udc_write_path(rf.path) == "/service/udc/refer-config/delete-by-group-id"
    # 两条都不挂 body_builder（没有专用删除构造器）
    assert ev.body_builder == "" and rf.body_builder == ""
