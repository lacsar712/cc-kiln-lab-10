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
    # timeout：双席争窑时后到者等待先到事务释放写锁，而非立即抛锁错
    conn = sqlite3.connect(库路径, timeout=15)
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
  釉系 TEXT NOT NULL DEFAULT '',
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
CREATE TABLE IF NOT EXISTS 窑规 (
  键 TEXT PRIMARY KEY,
  值 TEXT NOT NULL,
  说明 TEXT NOT NULL DEFAULT ''
);
-- 脏釉轨（匣旁双写之旁账）：混釉拒装留影，与本线入窑批分轨，禁互借字段
CREATE TABLE IF NOT EXISTS 混釉拒装 (
  序号 INTEGER PRIMARY KEY AUTOINCREMENT,
  编号 TEXT NOT NULL UNIQUE,
  票号 TEXT NOT NULL,
  坯批编号 TEXT NOT NULL,
  工艺编号 TEXT NOT NULL,
  坯批釉系 TEXT NOT NULL,
  工艺釉系 TEXT NOT NULL,
  窑位 TEXT NOT NULL,
  拒因 TEXT NOT NULL,
  拒于 TEXT NOT NULL,
  备注 TEXT NOT NULL DEFAULT ''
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
        # 存量库迁移：老工艺曲线表无釉系旁注则补列并按编号回填同源釉系
        列 = {r["name"] for r in conn.execute("PRAGMA table_info(工艺曲线)").fetchall()}
        if "釉系" not in 列:
            conn.execute("ALTER TABLE 工艺曲线 ADD COLUMN 釉系 TEXT NOT NULL DEFAULT ''")
            for 前缀, 釉 in (("CRV-青", "青瓷"), ("CRV-钧", "钧红"), ("CRV-影", "影青")):
                conn.execute(
                    "UPDATE 工艺曲线 SET 釉系=? WHERE 编号 LIKE ? AND 釉系=''",
                    (釉, 前缀 + "%"),
                )
        conn.commit()
    finally:
        conn.close()
