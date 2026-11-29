"""出窑硬度/色差贯验与窑账对拍。

硬度门槛一致闸：贯验硬度必须与 max(工艺最低硬度, 窑规最低硬度) 同行比较，
差额当场拒。差额边只许落「硬度闸账」快照（拒回刷），禁止并进合格集；
下游等硬读集走 等硬贯验集()，不得与差额边并轨。
"""
from __future__ import annotations

import sqlite3
from datetime import datetime

from app.db import 连接, 初始化库
from app.services import 入窑 as 入窑服
from app.services import 工艺 as 工艺服
from app.services import 旁路 as 旁路服
from app.services import 窑规 as 窑规服


def 列表() -> list[dict]:
    初始化库()
    conn = 连接()
    try:
        rows = conn.execute("SELECT * FROM 出窑检 ORDER BY 检于 DESC").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def 详情(编号: str) -> dict | None:
    conn = 连接()
    try:
        row = conn.execute("SELECT * FROM 出窑检 WHERE 编号=?", (编号,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def 硬度门槛(工艺编号: str) -> float:
    """全链唯一口径：工艺最低硬度与窑规最低硬度取大者。"""
    工 = 工艺服.详情(工艺编号)
    if not 工:
        raise ValueError("工艺缺失")
    return max(float(工["最低硬度"]), 窑规服.浮值("最低硬度", 6.5))


def 硬度闸快照(入窑编号: str) -> list[dict]:
    """拓扑甲读口：差额边/合格边的闸快照，独立于正式出窑检。"""
    初始化库()
    conn = 连接()
    try:
        rows = conn.execute(
            "SELECT * FROM 硬度闸账 WHERE 入窑编号=? ORDER BY 检于 DESC",
            (入窑编号,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def 等硬贯验集() -> list[dict]:
    """下游读集：只含等硬合格的正式贯验，禁止并入差额边。"""
    初始化库()
    conn = 连接()
    try:
        rows = conn.execute(
            "SELECT * FROM 出窑检 WHERE 结论='合格' ORDER BY 检于 DESC"
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def 提交(payload: dict) -> dict:
    编号 = str(payload.get("编号") or "").strip()
    入窑编号 = str(payload.get("入窑编号") or "").strip()
    硬度 = float(payload.get("硬度") or 0)
    色差 = float(payload.get("色差") or 0)
    备注 = str(payload.get("备注") or "")
    if not 编号 or not 入窑编号:
        raise ValueError("编号与入窑编号必填")
    批 = 入窑服.详情(入窑编号)
    if not 批:
        raise ValueError("入窑批不存在")
    if 批["状态"] not in {"在窑", "待检"}:
        raise ValueError(f"入窑批状态不可贯验：{批['状态']}")
    旁路服.断言可贯验(入窑编号)
    工 = 工艺服.详情(批["工艺编号"])
    if not 工:
        raise ValueError("工艺缺失")
    # 同行比较：与硬度尺、报表同一口径，禁止各处各算
    门槛 = 硬度门槛(批["工艺编号"])
    色差上限 = 窑规服.浮值("最高色差", 2.5)
    欠硬 = 硬度 < 门槛
    差色 = 色差 > 色差上限
    现 = datetime.now().isoformat(timespec="seconds")
    conn = 连接()
    try:
        if conn.execute("SELECT 1 FROM 出窑检 WHERE 编号=?", (编号,)).fetchone():
            raise ValueError("贯验编号已存在")
        if conn.execute(
            "SELECT 1 FROM 出窑检 WHERE 入窑编号=?", (入窑编号,)
        ).fetchone():
            raise ValueError("该入窑批已贯验，禁重复")
        # 拒回刷先落账并提交：差额边只许留硬度闸账，禁止并进合格集。
        # 同一入窑批至多一条拒行，双席欠硬抢写由部分唯一索引兜底。
        if 欠硬 or 差色:
            try:
                conn.execute(
                    "INSERT INTO 硬度闸账"
                    "(编号,入窑编号,硬度,门槛,差额,合格,处置,检于) "
                    "VALUES (?,?,?,?,?,?,?,?)",
                    (
                        编号,
                        入窑编号,
                        硬度,
                        门槛,
                        round(门槛 - 硬度, 4),
                        0,
                        "拒",
                        现,
                    ),
                )
                conn.commit()
            except sqlite3.IntegrityError:
                conn.rollback()
                raise ValueError("该入窑批已有硬度闸拒回刷，禁重复抢写脏行")
        if 欠硬:
            raise ValueError(
                f"硬度 {硬度} 低于门槛 {门槛}（差额 {round(门槛 - 硬度, 4)}），"
                "应入旁路而非强绿"
            )
        if 差色:
            raise ValueError(f"色差 {色差} 超过上限 {色差上限}，应入旁路")
        结论 = "合格"
        try:
            conn.execute(
                "INSERT INTO 出窑检(编号,入窑编号,硬度,色差,结论,检于,备注) "
                "VALUES (?,?,?,?,?,?,?)",
                (编号, 入窑编号, 硬度, 色差, 结论, 现, 备注),
            )
        except sqlite3.IntegrityError:
            conn.rollback()
            raise ValueError("该入窑批已被另一席贯验，禁双写脏行")
        conn.execute("UPDATE 入窑批 SET 状态=? WHERE 编号=?", ("已出", 入窑编号))
        conn.execute(
            "UPDATE 坯批 SET 状态=? WHERE 编号=?", ("已出", 批["坯批编号"])
        )
        conn.execute(
            "INSERT INTO 操作痕(动作,对象,详情,发生于) VALUES (?,?,?,?)",
            (
                "出窑贯验",
                编号,
                f"硬度{硬度}/门槛{门槛}/色差{色差}",
                现,
            ),
        )
        conn.commit()
        return 详情(编号) or {}
    finally:
        conn.close()


def 对拍(入窑编号: str) -> dict:
    """入窑批与出窑检/旁路匣/硬度闸四面联查，匣册与正式零增分开读。"""
    批 = 入窑服.详情(入窑编号)
    if not 批:
        raise ValueError("入窑批不存在")
    conn = 连接()
    try:
        检 = conn.execute(
            "SELECT * FROM 出窑检 WHERE 入窑编号=?", (入窑编号,)
        ).fetchone()
        匣 = conn.execute(
            "SELECT * FROM 旁路匣 WHERE 入窑编号=?", (入窑编号,)
        ).fetchone()
        差额影 = conn.execute(
            "SELECT * FROM 硬度差额影 WHERE 入窑编号=?", (入窑编号,)
        ).fetchone()
        闸 = conn.execute(
            "SELECT * FROM 硬度闸账 WHERE 入窑编号=?", (入窑编号,)
        ).fetchone()
        return {
            "入窑": 批,
            "出窑检": dict(检) if 检 else None,
            "旁路匣": dict(匣) if 匣 else None,
            "硬度差额影": dict(差额影) if 差额影 else None,
            "硬度闸": dict(闸) if 闸 else None,
            "账实": (
                "旁路"
                if 匣
                else ("已出合格" if 检 else "在窑未结")
            ),
        }
    finally:
        conn.close()
