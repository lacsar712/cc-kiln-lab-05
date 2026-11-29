"""裂窑旁路匣：色差/裂纹/峰值异常入匣，禁再贯验。

拓扑乙双写两轨：正式出窑检是一轨，匣钵旁路账册的「硬度差额影」是
另一轨。欠硬被闸拒的差额边登记于此，与正式表零增分开验，禁并绑。
"""
from __future__ import annotations

import sqlite3
from datetime import datetime

from app.db import 连接, 初始化库
from app.services import 入窑 as 入窑服
from app.services import 窑规 as 窑规服


def 列表() -> list[dict]:
    初始化库()
    conn = 连接()
    try:
        rows = conn.execute("SELECT * FROM 旁路匣 ORDER BY 入匣于 DESC").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def 详情(编号: str) -> dict | None:
    conn = 连接()
    try:
        row = conn.execute("SELECT * FROM 旁路匣 WHERE 编号=?", (编号,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def 入匣(payload: dict) -> dict:
    编号 = str(payload.get("编号") or "").strip()
    入窑编号 = str(payload.get("入窑编号") or "").strip()
    原因 = str(payload.get("原因") or "").strip()
    备注 = str(payload.get("备注") or "")
    if not 编号 or not 入窑编号 or not 原因:
        raise ValueError("编号入窑原因必填")
    批 = 入窑服.详情(入窑编号)
    if not 批:
        raise ValueError("入窑批不存在")
    if 批["状态"] in {"旁路", "已出"}:
        raise ValueError(f"入窑批状态不可再入匣：{批['状态']}")
    conn = 连接()
    try:
        if conn.execute("SELECT 1 FROM 旁路匣 WHERE 编号=?", (编号,)).fetchone():
            raise ValueError("旁路编号已存在")
        现 = datetime.now().isoformat(timespec="seconds")
        conn.execute(
            "INSERT INTO 旁路匣(编号,入窑编号,原因,入匣于,状态,备注) VALUES (?,?,?,?,?,?)",
            (编号, 入窑编号, 原因, 现, "待处置", 备注),
        )
        conn.execute("UPDATE 入窑批 SET 状态=? WHERE 编号=?", ("旁路", 入窑编号))
        conn.execute(
            "UPDATE 坯批 SET 状态=? WHERE 编号=?", ("旁路", 批["坯批编号"])
        )
        conn.execute(
            "INSERT INTO 操作痕(动作,对象,详情,发生于) VALUES (?,?,?,?)",
            ("旁路入匣", 编号, 原因, 现),
        )
        conn.commit()
        return 详情(编号) or {}
    finally:
        conn.close()


def 是否已旁路(入窑编号: str) -> bool:
    conn = 连接()
    try:
        row = conn.execute(
            "SELECT 1 FROM 旁路匣 WHERE 入窑编号=? AND 状态!=?",
            (入窑编号, "已作废"),
        ).fetchone()
        return bool(row)
    finally:
        conn.close()


def 断言可贯验(入窑编号: str) -> None:
    if 窑规服.整值("旁路后禁贯验", 1) == 1 and 是否已旁路(入窑编号):
        raise ValueError("已入旁路匣，禁止出窑贯验")


def 登记硬度差额(payload: dict) -> dict:
    """拓扑乙：欠硬差额影登记到匣钵旁路账册（独立第二轨）。

    只登记硬度不足的差额边，不向正式出窑检增行；同一入窑批至多一条。
    """
    编号 = str(payload.get("编号") or "").strip()
    入窑编号 = str(payload.get("入窑编号") or "").strip()
    硬度 = float(payload.get("硬度") or 0)
    门槛 = float(payload.get("门槛") or 0)
    if not 编号 or not 入窑编号:
        raise ValueError("编号与入窑编号必填")
    if not 入窑服.详情(入窑编号):
        raise ValueError("入窑批不存在")
    if 硬度 >= 门槛:
        raise ValueError("仅欠硬差额边可登记匣册，等硬边禁并绑")
    现 = datetime.now().isoformat(timespec="seconds")
    conn = 连接()
    try:
        try:
            conn.execute(
                "INSERT INTO 硬度差额影"
                "(编号,入窑编号,硬度,门槛,差额,轨,登记于) "
                "VALUES (?,?,?,?,?,?,?)",
                (
                    编号,
                    入窑编号,
                    硬度,
                    门槛,
                    round(门槛 - 硬度, 4),
                    "硬度差额",
                    现,
                ),
            )
        except sqlite3.IntegrityError:
            raise ValueError("该入窑批已登记硬度差额影，禁重复双写")
        conn.execute(
            "INSERT INTO 操作痕(动作,对象,详情,发生于) VALUES (?,?,?,?)",
            (
                "硬度差额入匣册",
                编号,
                f"硬度{硬度}/门槛{门槛}/差额{round(门槛 - 硬度, 4)}",
                现,
            ),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM 硬度差额影 WHERE 编号=?", (编号,)
        ).fetchone()
        return dict(row)
    finally:
        conn.close()


def 硬度差额账(入窑编号: str | None = None) -> list[dict]:
    """匣钵旁路账册的差额轨读口，与正式出窑检分开。"""
    初始化库()
    conn = 连接()
    try:
        if 入窑编号 is None:
            rows = conn.execute(
                "SELECT * FROM 硬度差额影 ORDER BY 登记于 DESC"
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM 硬度差额影 WHERE 入窑编号=? ORDER BY 登记于 DESC",
                (入窑编号,),
            ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()
