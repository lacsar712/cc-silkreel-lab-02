# -*- coding: utf-8 -*-
"""嘉兴 SR-02 · 试煮未结禁起绪 共享夹具。

每例独立 sqlite 库（SILKREEL_DATA 指到 tmp_path），经真实 HTTP 路由走查，
不直接调用 service 写口，保证拦阻发生在起绪第一写口上。
"""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


def _fresh_app(tmp_path: Path):
    """每例重置环境与已导入模块，确保库隔离、会话表清空。"""
    import os
    os.environ["SILKREEL_DATA"] = str(tmp_path)
    os.environ["LAB_FRONTEND"] = str(Path(__file__).resolve().parents[1] / "frontend")
    for name in list(sys.modules):
        if name == "main" or name.startswith(("services", "db", "auth", "seed", "http_core", "session_util")):
            del sys.modules[name]
    import main  # noqa: F401  重新导入后 boot() 建库播种
    return main.create_app()


@pytest.fixture()
def client(tmp_path):
    app = _fresh_app(tmp_path)
    c = TestClient(app)
    r = c.post("/api/login", json={"username": "dispatcher", "password": "silkreel"})
    assert r.status_code == 200, r.text
    return c


def make_cook(client, cook_no: str, status: str = "试煮", intake_no: str = "INTA-01"):
    r = client.post("/api/cooks", json={
        "cook_no": cook_no, "intake_no": intake_no, "pot_c": 98.6,
        "status": status, "note": f"嘉兴-{cook_no}",
    })
    assert r.status_code == 200, r.text
    return r.json()["item"]


def count_brushings(client, cook_no: str) -> int:
    rows = client.get("/api/brushings").json()["items"]
    return len([r for r in rows if r.get("cook_no") == cook_no])


def start_brushing(client, brush_no: str, cook_no: str, status: str = "待索"):
    return client.post("/api/brushings", json={
        "brush_no": brush_no, "cook_no": cook_no, "ends_n": 2,
        "status": status, "note": "嘉兴试煮联读闸",
    })
