# -*- coding: utf-8 -*-
"""索乙（SR-嘉兴-二）：索绪就绪灯把试煮涂成可索色 —— 联读闸须把试煮批剔出可索集合。

门闩（reel_gate）只认“可索煮茧票”：试煮/草稿类、失败档一律不可索；
就绪灯对试煮批必须亮阻断色（ok=False）并写明试煮未结理由，不得并列成可索。
"""
from __future__ import annotations

from conftest import make_cook


def test_嘉兴试煮禁起绪_就绪灯误色(client):
    trial_cook = "COOK-SR02-B-T"
    closed_cook = "COOK-SR02-B-OK"
    make_cook(client, trial_cook, status="试煮")
    make_cook(client, closed_cook, status="正式")

    snap = client.get(f"/api/gate/snapshot?ref={trial_cook}").json()

    # 新门闩：逐煮茧票的可索引（甲案：索绪只挂可索集合，试煮剔出）
    assert "reeling" in snap, snap.keys()
    index = {row["cook_no"]: row for row in snap["reeling"]["cook_index"]}

    trial = index[trial_cook]
    assert trial["reelable"] is False, trial
    assert trial["ok"] is False
    assert "试煮" in trial["reason"] and ("未结" in trial["reason"] or "结案" in trial["reason"])

    closed = index[closed_cook]
    assert closed["reelable"] is True, closed
    assert closed["ok"] is True

    # 可索集合里不得并列出现试煮批
    reelable_nos = {row["cook_no"] for row in snap["reeling"]["cook_index"] if row["reelable"]}
    assert trial_cook not in reelable_nos
    assert closed_cook in reelable_nos

    # 就绪灯顶层检查项：索绪项不得把试煮涂成可继续色
    checks = {c["title"]: c for c in snap["readiness"]["checks"]}
    assert checks["reel_cook_trial"]["ok"] is False
