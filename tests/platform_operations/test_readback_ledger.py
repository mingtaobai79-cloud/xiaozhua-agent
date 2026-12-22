"""回读规格账本守卫：带 body_builder 的写契约要么有 readback，要么在 READBACK-BLOCKED.md 里写明原因。

口径（2026-12-16，用户目标）：所有组装 body 的写工具都要能指出写契约、怎么发出去、怎么回读证明写成功；
没有回读的必须写明 BLOCKED 原因（而不是悄悄漏掉）。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).parents[2]
sys.path.insert(0, str(ROOT))

from components.platform_operations.registry import UdcOperationRegistry  # noqa: E402

LEDGER = ROOT / "docs" / "audit" / "READBACK-BLOCKED.md"


def _builder_rows():
    reg = UdcOperationRegistry.default().all()
    return {k: (c.body_builder, bool(c.readback)) for k, c in reg.items()
            if c.write and c.body_builder}


def test_ledger_exists_and_names_every_builder_contract_without_readback():
    rows = _builder_rows()
    missing = {k: bb for k, (bb, has_rb) in rows.items() if not has_rb}
    text = LEDGER.read_text(encoding="utf-8")
    for key, bb in missing.items():
        assert key in text, f"缺回读又没进账本：{key}（builder={bb}）"
        assert bb in text, f"账本里没写 builder 名：{bb}"
    # 账本不许把已经有回读的契约还挂在「欠账」表里（第一列 builder 名只应出现在缺口表）
    have_rb = {bb for bb, has_rb in rows.values() if has_rb}
    only_missing = {bb for bb, has_rb in rows.values() if not has_rb} - have_rb
    for bb in only_missing:
        assert bb in text
    assert "2026-12-16" in text, "账本要带日期口径"


def test_ledger_table_matches_current_gap_count():
    rows = _builder_rows()
    missing = [k for k, (bb, has_rb) in rows.items() if not has_rb]
    assert len(missing) == 4, f"欠账数变了（{len(missing)}: {missing}）→ 同步 READBACK-BLOCKED.md"


def test_every_blocked_row_has_a_reason_not_just_a_name():
    """每条欠账都要有「为什么」——至少出现 读面/删除/样本/形状 之一的关键词。"""
    text = LEDGER.read_text(encoding="utf-8")
    body = text.split("| builder |", 1)[1]
    for line in body.splitlines():
        if line.startswith("| `"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            assert len(cells) >= 4
            reason = cells[3]
            assert any(w in reason for w in ("读面", "删除", "样本", "形状", "不可删")), \
                f"欠账行缺原因：{cells[0]} → {reason}"
            assert len(reason) >= 20, f"原因太含糊：{cells[0]}"
        elif line.startswith("|---") or not line.strip():
            continue
        elif line.startswith("## "):
            break
