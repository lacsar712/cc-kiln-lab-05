"""窑火失败测甲（kiln-05-硬度门槛一致）：欠硬不得显示合格。

复现卡：低硬度夹具入窑后，以低于 max(工艺最低硬度, 窑规最低硬度) 的
硬度提交贯验，必须当场拒；且任何读集（贯验列表/对拍/快照表）都不得把
差额边并进合格集。
"""
from __future__ import annotations

import pytest

from app.seed import 确保种子
from app.services import 夹具 as 夹具服
from app.services import 贯验 as 贯验服
from app.services import 窑规 as 窑规服
from app.services import 硬度尺 as 硬度尺服


def _低硬现场():
    """低硬度夹具：装到在窑，回放入窑编号与门槛。"""
    现场 = 夹具服.造低硬度贯验()
    入窑编号 = 现场["入窑"]["编号"]
    工 = 现场["工艺"]
    门槛 = max(float(工["最低硬度"]), 窑规服.浮值("最低硬度", 6.5))
    return 现场, 入窑编号, 门槛


def test_欠硬贯验当场拒():
    确保种子()
    现场, 入窑编号, 门槛 = _低硬现场()
    欠硬 = float(现场["贯验"]["硬度"])
    assert 欠硬 < 门槛, "夹具本身必须复现欠硬"
    with pytest.raises(ValueError, match="硬度"):
        贯验服.提交(
            {
                "编号": 现场["贯验"]["编号"],
                "入窑编号": 入窑编号,
                "硬度": 欠硬,
                "色差": float(现场["贯验"]["色差"]),
            }
        )


def test_欠硬不进合格集且留拒回刷快照():
    确保种子()
    现场, 入窑编号, 门槛 = _低硬现场()
    欠硬 = float(现场["贯验"]["硬度"])
    with pytest.raises(ValueError):
        贯验服.提交(
            {
                "编号": 现场["贯验"]["编号"],
                "入窑编号": 入窑编号,
                "硬度": 欠硬,
                "色差": 1.0,
            }
        )
    # 正式零增：出窑检不得出现脏行
    assert all(r["入窑编号"] != 入窑编号 for r in 贯验服.列表())
    # 差额边进硬度闸快照表，拒回刷可读
    快照 = 贯验服.硬度闸快照(入窑编号)
    assert 快照, "欠硬必须留硬度闸拒回刷记录"
    行 = 快照[-1]
    assert 行["处置"] == "拒"
    assert 行["合格"] == 0
    assert float(行["门槛"]) == pytest.approx(门槛)
    assert float(行["差额"]) == pytest.approx(门槛 - 欠硬)
    # 对拍仍读在窑未结，不得读成已出合格
    assert 贯验服.对拍(入窑编号)["账实"] == "在窑未结"


def test_预检与提交同口径():
    确保种子()
    现场, 入窑编号, 门槛 = _低硬现场()
    预检 = 硬度尺服.预检(
        现场["工艺"]["编号"], float(现场["贯验"]["硬度"]), 1.0
    )
    assert 预检["硬度过"] is False
    assert float(预检["硬度门槛"]) == pytest.approx(门槛)
    assert "硬度不足" in 预检["拒因"]


def test_窑规抬门槛后差额边仍不得翻绿():
    确保种子()
    现场, 入窑编号, _ = _低硬现场()
    窑规服.改("最低硬度", "8.0")
    try:
        门槛 = 窑规服.浮值("最低硬度")
        with pytest.raises(ValueError, match="硬度"):
            贯验服.提交(
                {
                    "编号": "CK-HARD-A2",
                    "入窑编号": 入窑编号,
                    "硬度": 7.4,
                    "色差": 1.0,
                }
            )
        行 = 贯验服.硬度闸快照(入窑编号)[-1]
        assert float(行["门槛"]) == pytest.approx(门槛)
    finally:
        窑规服.改("最低硬度", "6.5")
