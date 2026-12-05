# -*- coding: utf-8 -*-
"""索丙（SR-嘉兴-二）：同一试煮锅双端抢起绪双落 —— 两路会话争用，正式行不得叠两行。

并发双请求脚本：两路独立登录会话在同一屏障后同时 POST /api/brushings，
试煮未结锅必须双路皆拒、brushing_desk 零增；并补单轨不变量：
即使对结案锅双抢，同窗起绪也只允许留一行（BEGIN IMMEDIATE 串行化写口）。
"""
from __future__ import annotations

import os
import sys
import threading
from pathlib import Path

from fastapi.testclient import TestClient

from conftest import count_brushings, make_cook


def _reset_app(tmp_path):
    os.environ["SILKREEL_DATA"] = str(tmp_path)
    os.environ["LAB_FRONTEND"] = str(Path(__file__).resolve().parents[1] / "frontend")
    for name in list(sys.modules):
        if name == "main" or name.startswith(("services", "db", "auth", "seed", "http_core", "session_util")):
            del sys.modules[name]
    import main
    main.create_app()
    return main


def _new_session(main_mod):
    c = TestClient(main_mod.create_app())
    r = c.post("/api/login", json={"username": "dispatcher", "password": "silkreel"})
    assert r.status_code == 200, r.text
    return c


def _race(s1, s2, cook_no, brush1, brush2, note):
    barrier = threading.Barrier(2)
    results: dict[int, int] = {}

    def go(session, slot, brush_no):
        barrier.wait()  # 两路会话同时起绪
        r = session.post("/api/brushings", json={
            "brush_no": brush_no, "cook_no": cook_no,
            "ends_n": 2, "status": "待索", "note": note,
        })
        results[slot] = r.status_code

    t1 = threading.Thread(target=go, args=(s1, 1, brush1))
    t2 = threading.Thread(target=go, args=(s2, 2, brush2))
    t1.start(); t2.start(); t1.join(); t2.join()
    return results


def test_嘉兴试煮禁起绪_双锅争用(tmp_path):
    main_mod = _reset_app(tmp_path)
    s1, s2 = _new_session(main_mod), _new_session(main_mod)
    make_cook(s1, "COOK-SR02-C-T", status="试煮")

    results = _race(s1, s2, "COOK-SR02-C-T", "BR-SR02-C-1", "BR-SR02-C-2", "嘉兴试煮并发双请求")

    # 双落：两路都被拦
    assert results == {1: 400, 2: 400}, results
    # 索绪正式零增：试煮锅没有任何索绪行
    assert count_brushings(s1, "COOK-SR02-C-T") == 0


def test_结案锅并发只留单轨(tmp_path):
    main_mod = _reset_app(tmp_path)
    s1, s2 = _new_session(main_mod), _new_session(main_mod)
    make_cook(s1, "COOK-SR02-C-OK", status="正式")

    results = _race(s1, s2, "COOK-SR02-C-OK", "BR-SR02-OK-1", "BR-SR02-OK-2", "结案锅并发双请求")

    # 一成一拒，同窗起绪只留单轨
    assert sorted(results.values()) == [200, 400], results
    assert count_brushings(s1, "COOK-SR02-C-OK") == 1
