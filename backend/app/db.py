"""SQLite 连接与表结构。"""
from __future__ import annotations

import os
import sqlite3
from pathlib import Path

数据目录 = Path(os.environ.get("数据目录", Path(__file__).resolve().parent.parent / "data"))
夹具目录 = Path(os.environ.get("夹具目录", Path(__file__).resolve().parent.parent.parent / "fixtures"))
库路径 = 数据目录 / "窑火.db"


def 连接() -> sqlite3.Connection:
    数据目录.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(库路径)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


SCHEMA = """
CREATE TABLE IF NOT EXISTS 用户 (
  账号 TEXT PRIMARY KEY,
  密码 TEXT NOT NULL,
  显示名 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 会话 (
  令牌 TEXT PRIMARY KEY,
  账号 TEXT NOT NULL,
  过期于 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 坯批 (
  编号 TEXT PRIMARY KEY,
  釉系 TEXT NOT NULL,
  泥料 TEXT NOT NULL,
  件数 INTEGER NOT NULL,
  状态 TEXT NOT NULL,
  备注 TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS 工艺曲线 (
  编号 TEXT PRIMARY KEY,
  名称 TEXT NOT NULL,
  峰值温度 INTEGER NOT NULL,
  保温分钟 INTEGER NOT NULL,
  升温斜率 REAL NOT NULL,
  最低硬度 REAL NOT NULL,
  状态 TEXT NOT NULL,
  备注 TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS 入窑批 (
  编号 TEXT PRIMARY KEY,
  坯批编号 TEXT NOT NULL,
  工艺编号 TEXT NOT NULL,
  窑位 TEXT NOT NULL,
  装载于 TEXT NOT NULL,
  状态 TEXT NOT NULL,
  实测峰值 INTEGER NOT NULL DEFAULT 0,
  备注 TEXT NOT NULL DEFAULT '',
  FOREIGN KEY (坯批编号) REFERENCES 坯批(编号),
  FOREIGN KEY (工艺编号) REFERENCES 工艺曲线(编号)
);
CREATE TABLE IF NOT EXISTS 旁路匣 (
  编号 TEXT PRIMARY KEY,
  入窑编号 TEXT NOT NULL,
  原因 TEXT NOT NULL,
  入匣于 TEXT NOT NULL,
  状态 TEXT NOT NULL,
  备注 TEXT NOT NULL DEFAULT '',
  FOREIGN KEY (入窑编号) REFERENCES 入窑批(编号)
);
CREATE TABLE IF NOT EXISTS 出窑检 (
  编号 TEXT PRIMARY KEY,
  入窑编号 TEXT NOT NULL,
  硬度 REAL NOT NULL,
  色差 REAL NOT NULL,
  结论 TEXT NOT NULL,
  检于 TEXT NOT NULL,
  备注 TEXT NOT NULL DEFAULT '',
  FOREIGN KEY (入窑编号) REFERENCES 入窑批(编号)
);
-- 拓扑甲：硬度门槛一致闸快照表。差额边只许落此，拒回刷，禁并合格集。
CREATE TABLE IF NOT EXISTS 硬度闸账 (
  编号 TEXT PRIMARY KEY,
  入窑编号 TEXT NOT NULL,
  硬度 REAL NOT NULL,
  门槛 REAL NOT NULL,
  差额 REAL NOT NULL,
  合格 INTEGER NOT NULL,
  处置 TEXT NOT NULL,
  检于 TEXT NOT NULL
);
-- 差额双贯验不得各留脏行：同一入窑批至多一条「拒」快照
CREATE UNIQUE INDEX IF NOT EXISTS idx_硬度闸_拒行唯一
  ON 硬度闸账(入窑编号) WHERE 处置 = '拒';
-- 正式贯验同样以入窑编号唯一：双席抢写至多一条正式行
CREATE UNIQUE INDEX IF NOT EXISTS idx_出窑检_入窑唯一
  ON 出窑检(入窑编号);
-- 拓扑乙：匣钵旁路账册的硬度差额轨，与正式出窑检零增分开
CREATE TABLE IF NOT EXISTS 硬度差额影 (
  编号 TEXT PRIMARY KEY,
  入窑编号 TEXT NOT NULL,
  硬度 REAL NOT NULL,
  门槛 REAL NOT NULL,
  差额 REAL NOT NULL,
  轨 TEXT NOT NULL,
  登记于 TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_差额影_入窑唯一
  ON 硬度差额影(入窑编号);
CREATE TABLE IF NOT EXISTS 窑规 (
  键 TEXT PRIMARY KEY,
  值 TEXT NOT NULL,
  说明 TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS 操作痕 (
  编号 INTEGER PRIMARY KEY AUTOINCREMENT,
  动作 TEXT NOT NULL,
  对象 TEXT NOT NULL,
  详情 TEXT NOT NULL,
  发生于 TEXT NOT NULL
);
"""


def 初始化库() -> None:
    conn = 连接()
    try:
        conn.executescript(SCHEMA)
        conn.commit()
    finally:
        conn.close()
