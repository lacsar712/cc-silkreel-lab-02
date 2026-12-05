# -*- coding: utf-8 -*-
"""索甲（SR-嘉兴-二）：试煮未结仍写出索绪且索绪行变多 —— 起绪第一写口须硬拦。

验收四点落在本例：
1. 索绪正式零增：试煮未结锅次的 brushing_desk 行数前后相等；
2. 拦阻理由写在索绪详情：HTTP 400 且 error 文案点名“试煮/未结/索绪”；
3. 试煮仍是未结：煮茧票状态不被起绪动作改写；
4. 同窗只留单轨由 索丙 争用例兜住。
"""
from __future__ import annotations

from conftest import count_brushings, make_cook, start_brushing


def test_嘉兴试煮禁起绪_正式行增多(client):
    cook_no = "COOK-SR02-A"
    cook = make_cook(client, cook_no, status="试煮")
    assert cook["status"] == "试煮"

    before = count_brushings(client, cook_no)

    resp = start_brushing(client, "BR-SR02-A1", cook_no)

    # 起绪须被拦在第一写口
    assert resp.status_code == 400, resp.text
    err = resp.json().get("error", "")
    assert "试煮" in err and ("未结" in err or "结案" in err) and "索绪" in err, err

    # 索绪正式零增
    assert count_brushings(client, cook_no) == before

    # 试煮仍是未结：回煮茧详情，试煮徽还在
    cook_after = [r for r in client.get("/api/cooks").json()["items"] if r["cook_no"] == cook_no][0]
    assert cook_after["status"] == "试煮"

    # 拦阻旁证入审计：索绪详情可查的拒绝理由
    from db import connect
    with connect() as conn:
        logs = [dict(r) for r in conn.execute(
            "SELECT * FROM audit_log WHERE table_name='brushing_desk' ORDER BY id DESC LIMIT 5"
        ).fetchall()]
    assert any(("试煮" in (l.get("detail") or "")) and ("拒" in (l.get("detail") or "") or "拦" in (l.get("detail") or ""))
               for l in logs), logs


def test_结案锅次放行单轨起绪(client):
    """对照例：结案（正式）煮茧票可正常起绪，证明闸只拦试煮未结，不误伤。"""
    cook_no = "COOK-SR02-A-OK"
    make_cook(client, cook_no, status="正式")
    resp = start_brushing(client, "BR-SR02-A-OK1", cook_no)
    assert resp.status_code == 200, resp.text
    assert count_brushings(client, cook_no) == 1
