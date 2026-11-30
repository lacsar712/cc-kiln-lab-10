"""脏釉轨：混釉拒装账册（匣旁双写之旁账）。

与本线入窑批分轨：
- 本线服务（入窑/贯验/报表）禁并查本账；
- 本账不借入窑批主键，仅以票号留被拒尝试的影；
- 拒因与装载点抛出的票面中文同文，同票可读。
"""
from __future__ import annotations

from datetime import datetime

from app.db import 连接, 初始化库


def 列表() -> list[dict]:
    初始化库()
    conn = 连接()
    try:
        rows = conn.execute(
            "SELECT * FROM 混釉拒装 ORDER BY 序号 DESC"
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def 详情(编号: str) -> dict | None:
    conn = 连接()
    try:
        row = conn.execute(
            "SELECT * FROM 混釉拒装 WHERE 编号=?", (编号,)
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def 留影(payload: dict) -> dict:
    """拒装现场独立事务留影；不触碰入窑批/坯批任何本线字段。"""
    初始化库()
    票号 = str(payload.get("票号") or "").strip()
    坯批编号 = str(payload.get("坯批编号") or "").strip()
    工艺编号 = str(payload.get("工艺编号") or "").strip()
    坯批釉系 = str(payload.get("坯批釉系") or "").strip()
    工艺釉系 = str(payload.get("工艺釉系") or "").strip()
    窑位 = str(payload.get("窑位") or "").strip()
    拒因 = str(payload.get("拒因") or "").strip()
    备注 = str(payload.get("备注") or "")
    if not all([票号, 坯批编号, 工艺编号, 坯批釉系, 工艺釉系, 拒因]):
        raise ValueError("混釉留影字段不全")
    现 = datetime.now().isoformat(timespec="seconds")
    conn = 连接()
    try:
        conn.execute("BEGIN IMMEDIATE")
        n = conn.execute("SELECT COUNT(*) AS c FROM 混釉拒装").fetchone()["c"]
        编号 = f"MX-{n + 1:04d}"
        while conn.execute(
            "SELECT 1 FROM 混釉拒装 WHERE 编号=?", (编号,)
        ).fetchone():
            n += 1
            编号 = f"MX-{n + 1:04d}"
        conn.execute(
            "INSERT INTO 混釉拒装(编号,票号,坯批编号,工艺编号,坯批釉系,工艺釉系,"
            "窑位,拒因,拒于,备注) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (编号, 票号, 坯批编号, 工艺编号, 坯批釉系, 工艺釉系, 窑位, 拒因, 现, 备注),
        )
        conn.execute(
            "INSERT INTO 操作痕(动作,对象,详情,发生于) VALUES (?,?,?,?)",
            ("混釉拒装", 票号, 拒因, 现),
        )
        conn.commit()
        return 详情(编号) or {}
    finally:
        conn.close()
