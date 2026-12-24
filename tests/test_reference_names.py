"""已建实体/微流程在 -ext 代码里的引用全名（reference_names）。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from components.construction.code_targets import reference_names  # noqa: E402


def test_reference_names_entity_and_microflow():
    r = reference_names("demoapp", entities=["hetongdangan"], microflows=["ticketContractQuery"])
    e = r["entities"][0]
    assert e["appService"] == "com.seeyon.demoapp.api.HetongdanganAppService"
    assert e["dto"] == "com.seeyon.demoapp.dto.HetongdanganDto"
    m = r["microflows"][0]
    assert m["service"] == "com.seeyon.demoapp.api.microflow.TicketContractQueryService"
    assert m["in"].endswith("TicketContractQueryIn") and m["out"].endswith("TicketContractQueryOut")


def test_reference_names_empty_is_safe():
    r = reference_names("demoapp")
    assert r["entities"] == [] and r["microflows"] == []
    assert r["basePackage"] == "com.seeyon.demoapp"
