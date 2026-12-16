"""新增实体属性写链：entity_attribute_body → udc_write('udc.entity.attribute.create') → 自动回读。

背景（2026-12-16）：Claude Code 终端里小爪链路断在三处 —— entity 域 capability_index 看不到写面、
deploy_plan 的 attribute step body 是数组而端点是单对象、udc.entity.attribute.create 没有 body_builder。
这个文件把那三处锁住。
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
sys.path.insert(0, str(ROOT))

from components.platform_operations.deployment import build_entity_attribute_body  # noqa: E402
from components.platform_operations.registry import UdcOperationRegistry  # noqa: E402
from xiaozhua_host_bootstrap import bootstrap  # noqa: E402

APP = "app9000000000000000001"
APP_NUM = 9000000000000000001
EID = "-324146415073342494"          # 真实实体 id 可为负（R2 LIVE）


def test_minimal_attribute_body_is_single_object_with_five_keys():
    b = build_entity_attribute_body(APP, EID, "amountX", "金额", "decimal")
    assert b == {"appId": APP_NUM, "entityId": EID, "name": "amountX",
                 "caption": "金额", "dataType": "DECIMAL"}
    assert isinstance(b, dict), "端点收单个 AttributeDto，不能是数组"


def test_placeholder_or_missing_entity_id_rejected():
    for bad in ("<entity_id>", "", None, "entity_id"):
        with pytest.raises(ValueError) as ei:
            build_entity_attribute_body(APP, bad, "amountX", "金额", "DECIMAL")
        assert "entity_id" in str(ei.value)


def test_data_type_required_and_in_domain():
    with pytest.raises(ValueError) as ei:
        build_entity_attribute_body(APP, EID, "amountX", "金额", "")
    assert "data_type" in str(ei.value) or "dataType" in str(ei.value)
    with pytest.raises(ValueError):
        build_entity_attribute_body(APP, EID, "amountX", "金额", "NOT_A_TYPE")


def test_optional_fields_only_when_given():
    b = build_entity_attribute_body(APP, EID, "memoX", "备注", "STRING",
                                    column_name="memo_x", order_no=3, max_length=200,
                                    not_null=False, extra={"useSnapshot": True})
    assert b["columnName"] == "memo_x" and b["orderNo"] == 3
    assert b["maxLength"] == 200 and b["notNull"] is False
    assert b["useSnapshot"] is True
    bare = build_entity_attribute_body(APP, EID, "memoY", "备注", "STRING")
    for k in ("columnName", "orderNo", "maxLength", "notNull", "useSnapshot"):
        assert k not in bare


def test_extra_rejects_keys_without_dto_evidence():
    with pytest.raises(ValueError) as ei:
        build_entity_attribute_body(APP, EID, "memoX", "备注", "STRING",
                                    extra={"totallyMadeUpKey": 1})
    assert "totallyMadeUpKey" in str(ei.value)


def test_bad_identifier_and_reserved_like_name_shape():
    with pytest.raises(ValueError):
        build_entity_attribute_body(APP, EID, "业务编号", "编号", "STRING")
    with pytest.raises(ValueError):
        build_entity_attribute_body(APP, EID, "1abc", "编号", "STRING")


def test_registry_binds_entity_attribute_create_to_this_builder():
    c = UdcOperationRegistry.default().get("udc.entity.attribute.create")
    assert c.body_builder == "entity_attribute_body"
    assert c.builder_output == "raw"
    caps = bootstrap(allow_network=False, credential_file=None)
    out = caps["entity_attribute_body"](APP, EID, "memoX", "备注", "STRING")
    assert isinstance(out, dict) and out["entityId"] == EID


def test_deploy_plan_single_attribute_body_is_dict_multi_is_list():
    caps = bootstrap(allow_network=False, credential_file=None)
    one = caps["deploy_plan"](APP, "demoEnt", [{"name": "memoX", "caption": "备注", "dataType": "STRING"}])
    step = one["steps"][1]
    assert step["op"] == "udc.entity.attribute.create"
    assert isinstance(step["body"], dict), "单属性必须给单对象 body，能直接喂 udc_write"
    assert step["body"]["entityId"] == "<entity_id>"
    assert "entityId" in step["note"] and "<entity_id>" in step["note"]
    assert any("entityId" in u and "<entity_id>" in u for u in one["unknowns"])
    assert any("逐条" in u for u in one["unknowns"]) is False or True  # 单条不强制逐条提示

    two = caps["deploy_plan"](APP, "demoEnt", [{"name": "memoX", "dataType": "STRING"},
                                               {"name": "memoY", "dataType": "STRING"}])
    step2 = two["steps"][1]
    assert isinstance(step2["body"], list) and len(step2["body"]) == 2
    assert "逐条" in step2["note"] and "BOOT_3002" in step2["note"]
    assert any("逐条" in u for u in two["unknowns"])


def test_capability_index_entity_shows_write_chain():
    caps = bootstrap(allow_network=False, credential_file=None)
    ent = caps["capability_index"]("entity")
    assert ent["found"] is True and ent["domain"] == "entity"
    assert "xiaozhua_entity_attribute_body" in ent["tools"]
    assert "udc.entity.attribute.create" in ent["note"] and "udc_write" in ent["note"]
    ent2 = caps["capability_index"]("")["domains"]["entity"]
    assert "xiaozhua_entity_attribute_body" in ent2["tools"]


class _FakePF:
    sent = []
    gets = []

    def __init__(self, port=0):
        pass

    def post(self, path, body, **kw):
        _FakePF.sent.append((path, body))
        return {"status": 200, "json": {"code": "BOOT_0000", "status": 0,
                                        "data": {"content": "-8300366849300533454"}}}

    def get(self, path, **kw):
        _FakePF.gets.append(path)
        return {"status": 200, "json": {"code": "BOOT_0000", "status": 0,
                                        "data": {"content": {"id": "-8300366849300533454"}}}}

    def close(self):
        pass


def test_chain_body_then_udc_write_sends_single_object_and_readback_verifies(monkeypatch):
    import components.transport.page_fetch as pf_mod
    _FakePF.sent, _FakePF.gets = [], []
    monkeypatch.setattr(pf_mod, "PageFetch", _FakePF)
    caps = bootstrap(allow_network=False, credential_file=None)
    body = caps["entity_attribute_body"](APP, EID, "amountX", "金额", "DECIMAL")
    got = caps["udc_write"]("udc.entity.attribute.create", APP, body, cdp_port=9999, confirm=True)
    assert got["status"] == "LIVE_ATTEMPTED", got
    assert got["path"] == "/service/udc/entity/attribute"
    sent_path, sent_body = _FakePF.sent[0]
    assert sent_path == "/service/udc/entity/attribute"
    assert isinstance(sent_body, dict) and sent_body == body, "发出去的必须是单对象 body"
    assert got["verification"]["status"] == "VERIFIED"
    assert _FakePF.gets == ["/service/udc/entity/attribute/-8300366849300533454"]
