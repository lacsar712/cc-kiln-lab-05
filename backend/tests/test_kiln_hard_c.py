"""争用失败测（kiln-05-硬度门槛一致）：差额双贯验不得各留脏行。

复现卡：双席抢写——同一入窑批两路并发提交贯验。一个入窑批至多一条
正式贯验、至多一条硬度闸拒回刷、至多一条匣册差额影；并发下不得互盖
合计、不得账实漂移。SQLite 串行写 + 唯一约束兜底。
"""
from __future__ import annotations

import threading

import pytest

from app.seed import 确保种子
from app.services import 夹具 as 夹具服
from app.services import 旁路 as 旁路服
from app.services import 贯验 as 贯验服
from app.services import 窑规 as 窑规服


def _双席(payload_a: dict, payload_b: dict):
    """两路线程并发提交，返回各自捕获的异常字符串列表。"""
    错: list[Exception] = []
    锁 = threading.Lock()

    def _跑(payload: dict):
        try:
            贯验服.提交(payload)
        except Exception as exc:  # noqa: BLE001 - 并发争用断言需收集两边结果
            with 锁:
                错.append(exc)

    t1 = threading.Thread(target=_跑, args=(payload_a,))
    t2 = threading.Thread(target=_跑, args=(payload_b,))
    t1.start()
    t2.start()
    t1.join(timeout=10)
    t2.join(timeout=10)
    return 错


def test_双席欠硬不留两条脏快照():
    确保种子()
    现场 = 夹具服.造低硬度贯验()
    入窑编号 = 现场["入窑"]["编号"]
    欠硬 = float(现场["贯验"]["硬度"])
    # 同口径：与闸一致，取工艺与窑规的大者
    门槛 = max(
        float(现场["工艺"]["最低硬度"]), 窑规服.浮值("最低硬度", 6.5)
    )
    payload = {
        "入窑编号": 入窑编号,
        "硬度": 欠硬,
        "色差": 1.0,
    }
    错 = _双席({**payload, "编号": "CK-HARD-C1"}, {**payload, "编号": "CK-HARD-C2"})
    # 两路都必须被硬度闸拒
    assert len(错) == 2
    assert all("硬度" in str(e) for e in 错)
    # 正式零增
    assert all(r["入窑编号"] != 入窑编号 for r in 贯验服.列表())
    # 拒回刷快照至多一条（差额双贯验不得各留脏行）
    快照 = 贯验服.硬度闸快照(入窑编号)
    assert len(快照) <= 1
    if 快照:
        assert 快照[0]["处置"] == "拒"
        assert float(快照[0]["门槛"]) == pytest.approx(门槛)
    # 账实不漂移
    assert 贯验服.对拍(入窑编号)["账实"] == "在窑未结"


def test_双席一缺一合不得互盖合计():
    确保种子()
    现场 = 夹具服.造低硬度贯验()
    入窑编号 = 现场["入窑"]["编号"]
    欠硬 = float(现场["贯验"]["硬度"])
    工 = 现场["工艺"]
    合格硬 = max(float(工["最低硬度"]), 窑规服.浮值("最低硬度", 6.5)) + 0.5
    错 = _双席(
        {"编号": "CK-HARD-C3", "入窑编号": 入窑编号, "硬度": 欠硬, "色差": 1.0},
        {"编号": "CK-HARD-C4", "入窑编号": 入窑编号, "硬度": 合格硬, "色差": 1.0},
    )
    # 并发下恰好一路失败：欠硬路要么被硬度闸拒（含“硬度”），
    # 要么合格路先落账后被重复贯验挡住——两种顺序都不得互盖合计
    assert len(错) == 1
    正式 = [r for r in 贯验服.列表() if r["入窑编号"] == 入窑编号]
    assert len(正式) == 1, "合格路至多落一条正式贯验"
    assert 正式[0]["结论"] == "合格"
    # 差额边不得并进合格集：快照若有拒行则合格标记必为 0
    快照 = 贯验服.硬度闸快照(入窑编号)
    assert all(r["合格"] == 0 for r in 快照)
    assert 贯验服.对拍(入窑编号)["账实"] == "已出合格"


def test_欠硬串行必报硬度拒因():
    """无竞态基线：欠硬拒因必须可读，含门槛与差额。"""
    确保种子()
    现场 = 夹具服.造低硬度贯验()
    入窑编号 = 现场["入窑"]["编号"]
    欠硬 = float(现场["贯验"]["硬度"])
    门槛 = max(
        float(现场["工艺"]["最低硬度"]), 窑规服.浮值("最低硬度", 6.5)
    )
    with pytest.raises(ValueError, match="硬度") as exc:
        贯验服.提交(
            {"编号": "CK-HARD-C7", "入窑编号": 入窑编号, "硬度": 欠硬, "色差": 1.0}
        )
    assert str(门槛) in str(exc.value)
    行 = 贯验服.硬度闸快照(入窑编号)[-1]
    assert 行["处置"] == "拒"
    assert float(行["差额"]) == pytest.approx(门槛 - 欠硬)


def test_匣册差额影双席不重复登记():
    确保种子()
    现场 = 夹具服.造低硬度贯验()
    入窑编号 = 现场["入窑"]["编号"]
    欠硬 = float(现场["贯验"]["硬度"])
    门槛 = 窑规服.浮值("最低硬度", 6.5)
    payload = {"入窑编号": 入窑编号, "硬度": 欠硬, "门槛": 门槛}
    错: list[Exception] = []
    锁 = threading.Lock()

    def _登(编号: str):
        try:
            旁路服.登记硬度差额({**payload, "编号": 编号})
        except Exception as exc:  # noqa: BLE001
            with 锁:
                错.append(exc)

    t1 = threading.Thread(target=_登, args=("BX-HARD-C5",))
    t2 = threading.Thread(target=_登, args=("BX-HARD-C6",))
    t1.start()
    t2.start()
    t1.join(timeout=10)
    t2.join(timeout=10)
    账 = 旁路服.硬度差额账(入窑编号)
    assert len(账) <= 1, "同一入窑批至多一条匣册差额影"
    assert len(账) + len(错) == 2
