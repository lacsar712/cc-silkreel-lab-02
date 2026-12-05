# -*- coding: utf-8 -*-
"""联读门闩 · 缫丝茧检台。

SR-嘉兴-二（试煮未结禁起绪）甲案：
- 索绪读引用只挂“可索煮茧票”集合，试煮/草稿类与失败档从索引剔出，绝不并列；
- 煮茧票（cook_batch）与索绪册（brushing_desk）影子对账，票夹联查跨表双写只读呈现；
- 起绪第一写口（brushings_svc.create_item）与就绪灯共用本门闩的同一判定。
"""
from __future__ import annotations
from typing import Any
from db import connect

# 试/草稿档：未结案，一律不可起绪（与 services.rules 阻断口径一致）
TRIAL_STATUSES = ("草稿", "试焙", "试煮", "试凝", "试拆", "试配")
BLOCKED_STATUSES = TRIAL_STATUSES + ("失败",)


def cook_status_map(conn=None) -> dict[str, str]:
    """煮茧票状态夹：cook_no -> status，索绪读引用的唯一票根。"""
    own = conn is None
    if own:
        conn = connect()
    try:
        rows = conn.execute("SELECT cook_no, status FROM cook_batch").fetchall()
    finally:
        if own:
            conn.close()
    return {str(r["cook_no"]): str(r["status"]) for r in rows}


def reelable_reason(status: str | None) -> str | None:
    """返回拦阻理由；None 表示该煮茧票可索（已结案）。"""
    st = (status or "").strip()
    if not st:
        return "煮茧票缺失，索绪无票可挂，禁止起绪"
    if st == "失败":
        return "煮茧票失败档，禁止起绪"
    if st in TRIAL_STATUSES:
        return f"煮茧票仍为{st}未结，须结案后方可索绪"
    return None


def is_cook_reelable(cook_no: str, conn=None) -> bool:
    return reelable_reason(cook_status_map(conn).get(str(cook_no))) is None


def reelable_cook_nos(conn=None) -> list[str]:
    """可索集合：只收结案煮茧票，试煮批剔出。"""
    own = conn is None
    if own:
        conn = connect()
    try:
        statuses = cook_status_map(conn)
    finally:
        if own:
            conn.close()
    return [no for no, st in statuses.items() if reelable_reason(st) is None]


def reelable_cook_index(conn=None) -> list[dict[str, Any]]:
    """逐煮茧票的可索引：reelable/ok/reason，供就绪灯与索绪台联读。"""
    own = conn is None
    if own:
        conn = connect()
    try:
        statuses = cook_status_map(conn)
    finally:
        if own:
            conn.close()
    out: list[dict[str, Any]] = []
    for cook_no, st in statuses.items():
        reason = reelable_reason(st)
        out.append({
            "cook_no": cook_no,
            "status": st,
            "reelable": reason is None,
            "ok": reason is None,
            "reason": reason or "煮茧票已结案，可索绪",
        })
    return out


def shadow_audit(conn=None) -> dict[str, Any]:
    """煮茧票与索绪册影子对账：标出挂在不可索票上的索绪行（旁路偷索痕迹）。"""
    own = conn is None
    if own:
        conn = connect()
    try:
        statuses = cook_status_map(conn)
        brush_rows = conn.execute(
            "SELECT id, brush_no, cook_no, status FROM brushing_desk ORDER BY id"
        ).fetchall()
    finally:
        if own:
            conn.close()
    mismatches: list[dict[str, Any]] = []
    for r in brush_rows:
        reason = reelable_reason(statuses.get(str(r["cook_no"])))
        if reason is not None:
            mismatches.append({
                "brush_id": r["id"], "brush_no": r["brush_no"],
                "cook_no": r["cook_no"], "brush_status": r["status"], "reason": reason,
            })
    return {
        "cook_total": len(statuses),
        "brushing_total": len(brush_rows),
        "mismatch_total": len(mismatches),
        "mismatches": mismatches,
    }


def _reeling_block(conn) -> dict[str, Any]:
    index = reelable_cook_index(conn)
    reelable = [row["cook_no"] for row in index if row["reelable"]]
    shadow = shadow_audit(conn)
    return {
        "summary_zh": "索绪可索集合：仅挂结案煮茧票，试煮未结批已剔出",
        "cook_index": index,
        "reelable_cook_nos": reelable,
        "shadow_audit": shadow,
    }


def snapshot(ref: str = "") -> dict[str, Any]:
    with connect() as conn:
        packs = {
            "cocoons": conn.execute("SELECT * FROM cocoon_intake ORDER BY id DESC LIMIT 8").fetchall(),
            "cooks": conn.execute("SELECT * FROM cook_batch ORDER BY id DESC LIMIT 8").fetchall(),
            "brushings": conn.execute("SELECT * FROM brushing_desk ORDER BY id DESC LIMIT 8").fetchall(),
            "deniers": conn.execute("SELECT * FROM denier_test ORDER BY id DESC LIMIT 8").fetchall(),
            "drops": conn.execute("SELECT * FROM drop_end ORDER BY id DESC LIMIT 8").fetchall(),
            "splices": conn.execute("SELECT * FROM splice_desk ORDER BY id DESC LIMIT 8").fetchall(),
            "reels": conn.execute("SELECT * FROM small_reel ORDER BY id DESC LIMIT 8").fetchall(),
            "tags": conn.execute("SELECT * FROM qc_tag ORDER BY id DESC LIMIT 8").fetchall(),
        }
        reeling = _reeling_block(conn)
    out = {k: [dict(r) for r in rows] for k, rows in packs.items()}
    checks = []
    for k, rows in out.items():
        ok = bool(rows)
        checks.append({
            "title": k,
            "ok": ok,
            "detail": ("已有记录" if ok else "尚无记录") + (f" · 引用={ref}" if ref else ""),
        })

    # 就绪灯：试煮未结批不得涂成可索色
    blocked = [row for row in reeling["cook_index"] if not row["reelable"]]
    trial_blocked = [row for row in blocked if row["status"] in TRIAL_STATUSES]
    checks.append({
        "title": "reel_cook_trial",
        "ok": not trial_blocked,
        "detail": ("无试煮未结锅次，索绪就绪" if not trial_blocked
                   else "试煮未结锅次不可索：" + "、".join(
                       f"{r['cook_no']}({r['status']})" for r in trial_blocked)),
    })
    checks.append({
        "title": "reel_shadow_audit",
        "ok": reeling["shadow_audit"]["mismatch_total"] == 0,
        "detail": f"影子对账：索绪偷索挂红 {reeling['shadow_audit']['mismatch_total']} 行",
    })

    from services.rules import rules_bundle
    return {
        "ref": ref,
        "pages": out,
        "rules": rules_bundle(),
        "reeling": reeling,
        "readiness": {
            "summary_zh": "联读齐套概览（SR-嘉兴-二 试煮未结禁起绪门闩已钉）",
            "checks": checks,
        },
    }


def triage() -> dict[str, Any]:
    items = []
    snap = snapshot()
    for c in snap["readiness"]["checks"]:
        if not c["ok"]:
            items.append({"kind": "缺册", "ref": c["title"], "text": c["detail"]})
    # 试煮未结煮茧票直接进阻断队列，索绪台抬头可见拦阻理由
    for row in snap["reeling"]["cook_index"]:
        if not row["reelable"]:
            items.append({"kind": "试煮未结", "ref": row["cook_no"], "text": row["reason"]})
    # 影子对账抓到的偷索行也入队
    for m in snap["reeling"]["shadow_audit"]["mismatches"]:
        items.append({"kind": "票账不符", "ref": m["brush_no"], "text": m["reason"]})
    from services.rules import all_rule_entries
    for e in all_rule_entries():
        if e.get("status") in {"草稿", "试焙", "试煮", "试凝", "试拆", "试配", "失败"}:
            items.append({"kind": "规则提示", "ref": e["slug"], "text": e["hint"]})
    return {"count": len(items), "items": items}


def board() -> dict[str, Any]:
    t = triage()
    from services.rules import rules_bundle
    return {"title": '缫丝茧检台', "triage": t, "chain": '鲜茧点收 → 煮茧锅次 → 索绪台 → 纤度检定 → 切断落绪 → 捻接台 → 小籰成绞 → 公检标签', "rules": rules_bundle()}
