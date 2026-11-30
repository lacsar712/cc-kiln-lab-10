"""入窑装载：坯批+工艺→窑位批，含窑位互斥、峰值门槛与混釉同源闸。

轨制（乙形匣旁双写，禁串轨）：
- 本线：仅同源装载可写入窑批；混釉当场拒，本线零脏行；
- 脏釉轨：拒装影写入独立「混釉拒装」账册，本线各服务不并查；
- 争用：票号/坯批/窑位互斥判定收进同一写事务，双席后到者败。
"""
from __future__ import annotations

from datetime import datetime

from app.db import 连接, 初始化库
from app.services import 坯批 as 坯批服
from app.services import 工艺 as 工艺服
from app.services import 混釉 as 混釉服
from app.services import 窑规 as 窑规服


_联表 = (
    "SELECT 入.*, 坯.釉系 AS 坯批釉系, 工.釉系 AS 工艺釉系 "
    "FROM 入窑批 入 "
    "JOIN 坯批 坯 ON 坯.编号=入.坯批编号 "
    "JOIN 工艺曲线 工 ON 工.编号=入.工艺编号"
)


def 列表() -> list[dict]:
    初始化库()
    conn = 连接()
    try:
        rows = conn.execute(
            _联表 + " ORDER BY 入.装载于 DESC"
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def 详情(编号: str) -> dict | None:
    conn = 连接()
    try:
        row = conn.execute(_联表 + " WHERE 入.编号=?", (编号,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def 装载(payload: dict) -> dict:
    编号 = str(payload.get("编号") or "").strip()
    坯批编号 = str(payload.get("坯批编号") or "").strip()
    工艺编号 = str(payload.get("工艺编号") or "").strip()
    窑位 = str(payload.get("窑位") or "").strip()
    实测峰值 = int(payload.get("实测峰值") or 0)
    备注 = str(payload.get("备注") or "")
    if not all([编号, 坯批编号, 工艺编号, 窑位]):
        raise ValueError("编号坯批工艺窑位必填")
    坯 = 坯批服.详情(坯批编号)
    if not 坯:
        raise ValueError("坯批不存在")
    工 = 工艺服.详情(工艺编号)
    if not 工:
        raise ValueError("工艺不存在")

    # —— 混釉同源闸：任何本线写操作之前判定，拒则留脏釉影并当场拒 ——
    if 窑规服.整值("混釉系禁装载", 1) == 1:
        坯釉 = str(坯.get("釉系") or "").strip()
        工釉 = str(工.get("釉系") or "").strip()
        if 坯釉 and 工釉 and 坯釉 != 工釉:
            拒因 = f"釉系不符：坯批「{坯批编号}」属{坯釉}，工艺「{工艺编号}」属{工釉}，混釉禁装载"
            混釉服.留影(
                {
                    "票号": 编号,
                    "坯批编号": 坯批编号,
                    "工艺编号": 工艺编号,
                    "坯批釉系": 坯釉,
                    "工艺釉系": 工釉,
                    "窑位": 窑位,
                    "拒因": 拒因,
                    "备注": 备注,
                }
            )
            raise ValueError(拒因)

    if 坯["状态"] != "待装":
        raise ValueError(f"坯批状态不可装：{坯['状态']}")
    if 窑规服.整值("工艺启用才可装", 1) == 1 and 工["状态"] != "启用":
        raise ValueError("工艺已停用，拒装载")
    最低峰值 = 窑规服.整值("最低峰值温度", 1180)
    if 实测峰值 and 实测峰值 < 最低峰值:
        raise ValueError(f"实测峰值 {实测峰值} 低于窑规 {最低峰值}")
    if 实测峰值 and 实测峰值 < 工["峰值温度"] - 20:
        raise ValueError("实测峰值相对工艺峰值偏低超过容差")

    conn = 连接()
    try:
        # 同一写事务内完成全部互斥判定，双席争窑时后到者拿锁后必见先到者的行
        conn.execute("BEGIN IMMEDIATE")
        if conn.execute("SELECT 1 FROM 入窑批 WHERE 编号=?", (编号,)).fetchone():
            raise ValueError("入窑批编号已存在")
        坯行 = conn.execute(
            "SELECT 状态 FROM 坯批 WHERE 编号=?", (坯批编号,)
        ).fetchone()
        if not 坯行:
            raise ValueError("坯批不存在")
        if 坯行["状态"] != "待装":
            raise ValueError(f"坯批状态不可装：{坯行['状态']}")
        if 窑规服.整值("同窑位禁复装", 1) == 1:
            占 = conn.execute(
                "SELECT 编号 FROM 入窑批 WHERE 窑位=? AND 状态 IN ('在窑','待检')",
                (窑位,),
            ).fetchone()
            if 占:
                raise ValueError(f"窑位 {窑位} 已被 {占['编号']} 占用")
        现在 = datetime.now().isoformat(timespec="seconds")
        conn.execute(
            "INSERT INTO 入窑批(编号,坯批编号,工艺编号,窑位,装载于,状态,实测峰值,备注) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (编号, 坯批编号, 工艺编号, 窑位, 现在, "在窑", 实测峰值 or 工["峰值温度"], 备注),
        )
        conn.execute("UPDATE 坯批 SET 状态=? WHERE 编号=?", ("在窑", 坯批编号))
        conn.execute(
            "INSERT INTO 操作痕(动作,对象,详情,发生于) VALUES (?,?,?,?)",
            ("入窑装载", 编号, f"{坯批编号}@{窑位}", 现在),
        )
        conn.commit()
        return 详情(编号) or {}
    finally:
        conn.close()


def 标待检(编号: str) -> dict:
    conn = 连接()
    try:
        row = conn.execute("SELECT * FROM 入窑批 WHERE 编号=?", (编号,)).fetchone()
        if not row:
            raise ValueError("入窑批不存在")
        if row["状态"] != "在窑":
            raise ValueError("仅在窑可标待检")
        conn.execute("UPDATE 入窑批 SET 状态=? WHERE 编号=?", ("待检", 编号))
        conn.commit()
        return 详情(编号) or {}
    finally:
        conn.close()
