"""API 层：硬度门槛一致闸的端点、拒因可读、双轨不并集。"""
from __future__ import annotations

import pytest

from app.main import app
from app.seed import 确保种子
from app.services import 夹具 as 夹具服
from app.services import 窑规 as 窑规服


@pytest.fixture()
def 客户端():
    确保种子()
    app.config.update(TESTING=True)
    c = app.test_client()
    应答 = c.post("/api/登录", json={"账号": "admin", "密码": "123456"})
    assert 应答.status_code == 200
    return c


def test_欠硬贯验接口返400且拒因含门槛(客户端):
    现场 = 夹具服.造低硬度贯验()
    入窑编号 = 现场["入窑"]["编号"]
    欠硬 = float(现场["贯验"]["硬度"])
    门槛 = max(
        float(现场["工艺"]["最低硬度"]), 窑规服.浮值("最低硬度", 6.5)
    )
    r = 客户端.post(
        "/api/贯验",
        json={"编号": "CK-API-1", "入窑编号": 入窑编号, "硬度": 欠硬, "色差": 1.0},
    )
    assert r.status_code == 400
    文 = r.get_json()["错误"]
    assert "硬度" in 文 and str(门槛) in 文


def test_闸快照与等硬集端点分轨(客户端):
    现场 = 夹具服.造低硬度贯验()
    入窑编号 = 现场["入窑"]["编号"]
    客户端.post(
        "/api/贯验",
        json={
            "编号": "CK-API-2",
            "入窑编号": 入窑编号,
            "硬度": float(现场["贯验"]["硬度"]),
            "色差": 1.0,
        },
    )
    快照 = 客户端.get(f"/api/硬度闸/{入窑编号}").get_json()
    assert 快照 and 快照[0]["处置"] == "拒"
    等硬 = 客户端.get("/api/等硬贯验集").get_json()
    assert all(r["入窑编号"] != 入窑编号 for r in 等硬)


def test_差额影端点与正式零增(客户端):
    现场 = 夹具服.造低硬度贯验()
    入窑编号 = 现场["入窑"]["编号"]
    门槛 = max(
        float(现场["工艺"]["最低硬度"]), 窑规服.浮值("最低硬度", 6.5)
    )
    r = 客户端.post(
        "/api/硬度差额影",
        json={
            "编号": "BX-API-1",
            "入窑编号": 入窑编号,
            "硬度": float(现场["贯验"]["硬度"]),
            "门槛": 门槛,
        },
    )
    assert r.status_code == 200
    assert r.get_json()["轨"] == "硬度差额"
    账 = 客户端.get("/api/硬度差额账").get_json()
    assert any(x["编号"] == "BX-API-1" for x in 账)
    贯 = 客户端.get("/api/贯验").get_json()
    assert all(x["入窑编号"] != 入窑编号 for x in 贯)


def test_等硬边禁并绑匣册(客户端):
    现场 = 夹具服.造低硬度贯验()
    入窑编号 = 现场["入窑"]["编号"]
    门槛 = max(
        float(现场["工艺"]["最低硬度"]), 窑规服.浮值("最低硬度", 6.5)
    )
    r = 客户端.post(
        "/api/硬度差额影",
        json={"编号": "BX-API-2", "入窑编号": 入窑编号, "硬度": 门槛, "门槛": 门槛},
    )
    assert r.status_code == 400
    assert "等硬" in r.get_json()["错误"]


def test_低硬度夹具端点可用(客户端):
    r = 客户端.post("/api/夹具/低硬度贯验", json={})
    assert r.status_code == 200
    body = r.get_json()
    assert body["贯验"]["硬度"] < max(
        float(body["工艺"]["最低硬度"]), 窑规服.浮值("最低硬度", 6.5)
    )
