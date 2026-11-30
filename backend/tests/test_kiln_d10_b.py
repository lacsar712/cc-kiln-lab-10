"""窑火失败测乙 · 工艺釉系旁注、本线校验与贯验串线。

红相分工：甲测混釉闸；本测盯工艺旁注与本线不被粉饰——
仅在装载点加一道混釉比较，救不活本测。
- 工艺曲线须带釉系旁注（种子回填、新建落库、详情可读）；
- 混釉影永远不进本线：入窑列表/贯验/对拍/合格率合计读不到被拒票；
- 同票中文拒因在 API 层与账册层一致。
"""
from __future__ import annotations

import pytest

from app.seed import 确保种子
from app.services import 入窑 as 入窑服
from app.services import 工艺 as 工艺服
from app.services import 报表 as 报表服
from app.services import 坯批 as 坯批服
from app.services import 混釉 as 混釉服
from app.services import 贯验 as 贯验服
from app.services import 旁路 as 旁路服


def _混釉一() -> tuple[str, str]:
    坯批服.新建(
        {"编号": "BP-D10B-1", "釉系": "影青", "泥料": "高岭泥", "件数": 5}
    )
    工艺服.新建(
        {
            "编号": "CRV-D10B-1",
            "名称": "黑釉异釉峰",
            "釉系": "黑釉",
            "峰值温度": 1300,
            "保温分钟": 25,
            "升温斜率": 3.4,
            "最低硬度": 6.6,
        }
    )
    return "BP-D10B-1", "CRV-D10B-1"


def test_种子工艺带釉系旁注_同源可溯():
    确保种子()
    青 = 工艺服.详情("CRV-青-A")
    钧 = 工艺服.详情("CRV-钧-B")
    assert 青["釉系"] == "青瓷"
    assert 钧["釉系"] == "钧红"
    assert {r["釉系"] for r in 工艺服.列表() if r["编号"].startswith("CRV-")}


def test_新建工艺釉系旁注落库():
    确保种子()
    工艺服.新建(
        {
            "编号": "CRV-D10B-N",
            "名称": "旁注落库",
            "釉系": "钧红",
            "峰值温度": 1280,
            "保温分钟": 30,
            "升温斜率": 3.0,
            "最低硬度": 6.8,
        }
    )
    assert 工艺服.详情("CRV-D10B-N")["釉系"] == "钧红"


def test_混釉影不进本线_贯验对拍读不到被拒票():
    确保种子()
    坯号, 工号 = _混釉一()
    with pytest.raises(ValueError, match="釉系不符"):
        入窑服.装载(
            {
                "编号": "IN-D10B-GHOST",
                "坯批编号": 坯号,
                "工艺编号": 工号,
                "窑位": "窑位-d10乙",
                "实测峰值": 1300,
            }
        )
    assert all(r["编号"] != "IN-D10B-GHOST" for r in 入窑服.列表())
    assert all(r["入窑编号"] != "IN-D10B-GHOST" for r in 贯验服.列表())
    # 被拒票无本线账，贯验无法把它粉饰成合格绿
    with pytest.raises(ValueError, match="入窑批不存在"):
        贯验服.提交(
            {
                "编号": "CK-D10B-GHOST",
                "入窑编号": "IN-D10B-GHOST",
                "硬度": 9.9,
                "色差": 0.1,
            }
        )
    with pytest.raises(ValueError, match="入窑批不存在"):
        贯验服.对拍("IN-D10B-GHOST")
    # 脏釉影只在脏釉轨，本线服务不并查
    assert len(混釉服.列表()) == 1


def test_混釉拒收不污染窑账合计_两侧对得上():
    确保种子()
    坯号, 工号 = _混釉一()
    for i in range(2):
        with pytest.raises(ValueError, match="釉系不符"):
            入窑服.装载(
                {
                    "编号": f"IN-D10B-M{i}",
                    "坯批编号": 坯号,
                    "工艺编号": 工号,
                    "窑位": f"窑位-d10乙混{i}",
                    "实测峰值": 1300,
                }
            )
    # 一条本线合格、一条本线旁路
    坯批服.新建(
        {"编号": "BP-D10B-OK", "釉系": "青瓷", "泥料": "高岭泥", "件数": 4}
    )
    工_ok = "CRV-青-A"
    入窑服.装载(
        {
            "编号": "IN-D10B-OK",
            "坯批编号": "BP-D10B-OK",
            "工艺编号": 工_ok,
            "窑位": "窑位-d10乙ok",
            "实测峰值": 1241,
        }
    )
    贯验服.提交(
        {"编号": "CK-D10B-OK", "入窑编号": "IN-D10B-OK", "硬度": 7.3, "色差": 1.0}
    )
    坯批服.新建(
        {"编号": "BP-D10B-BX", "釉系": "钧红", "泥料": "紫金土", "件数": 4}
    )
    入窑服.装载(
        {
            "编号": "IN-D10B-BX",
            "坯批编号": "BP-D10B-BX",
            "工艺编号": "CRV-钧-B",
            "窑位": "窑位-d10乙bx",
            "实测峰值": 1281,
        }
    )
    旁路服.入匣(
        {"编号": "BX-D10B-1", "入窑编号": "IN-D10B-BX", "原因": "裂纹"}
    )
    率 = 报表服.出窑合格率()
    # 分母只含本线出窑检与旁路匣，两次混釉拒收不得串入合计
    assert 率["出窑检"] == 1
    assert 率["旁路"] == 1
    assert 率["分母"] == 2
    assert 贯验服.对拍("IN-D10B-OK")["账实"] == "已出合格"
    assert 贯验服.对拍("IN-D10B-BX")["账实"] == "旁路"
    assert len(混釉服.列表()) == 2


def test_工艺旁注是闸的唯一釉系来源_不并查脏釉影():
    确保种子()
    坯号, 工号 = _混釉一()
    with pytest.raises(ValueError) as exc:
        入窑服.装载(
            {
                "编号": "IN-D10B-SRC",
                "坯批编号": 坯号,
                "工艺编号": 工号,
                "窑位": "窑位-d10乙源",
                "实测峰值": 1300,
            }
        )
    文 = str(exc.value)
    assert "影青" in 文 and "黑釉" in 文
    影 = 混釉服.列表()[0]
    assert 影["工艺釉系"] == "黑釉"
    assert 影["坯批釉系"] == "影青"
