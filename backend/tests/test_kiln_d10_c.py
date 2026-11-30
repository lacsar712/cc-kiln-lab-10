"""争用失败测 · 双席抢窑并发。

红相：装载为"先查后插"，两席可同时过闸再各落脏行。
收口：装载在同一写事务内完成互斥判定，后到者必败；
混釉双装两席俱拒、脏釉轨各留一影，本线零行。
"""
from __future__ import annotations

import threading

import pytest

from app.seed import 确保种子
from app.services import 入窑 as 入窑服
from app.services import 工艺 as 工艺服
from app.services import 坯批 as 坯批服
from app.services import 混釉 as 混釉服


def _同源两套(前缀: str, 釉系: str, 峰: int) -> tuple[str, str]:
    坯批服.新建(
        {"编号": f"BP-{前缀}", "釉系": 釉系, "泥料": "高岭泥", "件数": 5}
    )
    工艺服.新建(
        {
            "编号": f"CRV-{前缀}",
            "名称": f"同源{前缀}",
            "釉系": 釉系,
            "峰值温度": 峰,
            "保温分钟": 30,
            "升温斜率": 2.5,
            "最低硬度": 6.8,
        }
    )
    return f"BP-{前缀}", f"CRV-{前缀}"


def _双席(载荷甲: dict, 载荷乙: dict) -> dict:
    果: dict[str, tuple] = {}
    闸 = threading.Barrier(2, timeout=20)

    def 跑(名: str, 载荷: dict) -> None:
        try:
            闸.wait()
            入窑服.装载(载荷)
            果[名] = ("成", "")
        except Exception as exc:  # noqa: BLE001 - 并发席需回收任意异常
            果[名] = ("败", str(exc))

    t1 = threading.Thread(target=跑, args=("甲", 载荷甲))
    t2 = threading.Thread(target=跑, args=("乙", 载荷乙))
    t1.start()
    t2.start()
    t2.join(30)
    t1.join(30)
    assert set(果) == {"甲", "乙"}
    return 果


def test_同坯批双席_仅一成无脏行():
    确保种子()
    坯号, 工号 = _同源两套("D10C-B", "青瓷", 1240)
    共 = {"坯批编号": 坯号, "工艺编号": 工号, "实测峰值": 1241}
    果 = _双席(
        {"编号": "IN-D10C-B1", "窑位": "窑位-c坯一", **共},
        {"编号": "IN-D10C-B2", "窑位": "窑位-c坯二", **共},
    )
    成败 = sorted(果.values())
    assert 成败[0][0] == "成"
    assert 成败[1][0] == "败"
    行 = [r for r in 入窑服.列表() if r["坯批编号"] == 坯号]
    assert len(行) == 1
    assert 坯批服.详情(坯号)["状态"] == "在窑"


def test_同窑位双席_仅一成不重占():
    确保种子()
    b1, c1 = _同源两套("D10C-K1", "青瓷", 1240)
    b2, c2 = _同源两套("D10C-K2", "钧红", 1280)
    果 = _双席(
        {"编号": "IN-D10C-K1", "坯批编号": b1, "工艺编号": c1,
         "窑位": "窑位-c争位", "实测峰值": 1241},
        {"编号": "IN-D10C-K2", "坯批编号": b2, "工艺编号": c2,
         "窑位": "窑位-c争位", "实测峰值": 1281},
    )
    assert sorted(n for n, _ in 果.values()).count("成") == 1
    占 = [
        r for r in 入窑服.列表()
        if r["窑位"] == "窑位-c争位" and r["状态"] in ("在窑", "待检")
    ]
    assert len(占) == 1


def test_混釉双装两席俱拒_脏釉轨留两影本线零行():
    确保种子()
    坯批服.新建(
        {"编号": "BP-D10C-M", "釉系": "青瓷", "泥料": "高岭泥", "件数": 7}
    )
    工艺服.新建(
        {
            "编号": "CRV-D10C-M",
            "名称": "异釉钧峰",
            "釉系": "钧红",
            "峰值温度": 1280,
            "保温分钟": 30,
            "升温斜率": 3.0,
            "最低硬度": 6.8,
        }
    )
    共 = {"坯批编号": "BP-D10C-M", "工艺编号": "CRV-D10C-M", "实测峰值": 1281}
    果 = _双席(
        {"编号": "IN-D10C-M1", "窑位": "窑位-c混一", **共},
        {"编号": "IN-D10C-M2", "窑位": "窑位-c混二", **共},
    )
    assert all(n == "败" and "釉系不符" in 文 for n, 文 in 果.values())
    影们 = 混釉服.列表()
    assert len(影们) == 2
    assert {x["编号"] for x in 影们} != set()
    assert all(x["坯批釉系"] == "青瓷" and x["工艺釉系"] == "钧红" for x in 影们)
    assert all(r["编号"] not in ("IN-D10C-M1", "IN-D10C-M2") for r in 入窑服.列表())
    assert 坯批服.详情("BP-D10C-M")["状态"] == "待装"
