# -*- coding: utf-8 -*-
"""嘉兴 SR-02 · 试煮并发双请求脚本（两路会话争起绪）。

场景复刻 SR-嘉兴-二：两名索绪工对着同一口试煮未结案的锅并发点“起绪”。
两路独立登录会话在同一屏障后同时 POST /api/brushings，预期：
  1. 两路皆被拦（HTTP 400），索绪正式行零增；
  2. 拦阻理由点名“试煮未结”；
  3. 煮茧票试煮徽不动；
  4. 对照：结案锅并发双抢只留单轨（一成一拒）。

用法：
  python scripts/嘉兴试煮并发双请求脚本.py --base http://127.0.0.1:14000
仅用标准库，可直接 python -I 运行。
"""
from __future__ import annotations

import argparse
import json
import threading
import urllib.error
import urllib.request


def _req(base: str, method: str, path: str, token: str | None = None, body: dict | None = None):
    data = json.dumps(body or {}).encode("utf-8")
    req = urllib.request.Request(base.rstrip("/") + path, data=data if method == "POST" else None, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("X-Silkreel-Token", token)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8"))


def login(base: str) -> str:
    st, b = _req(base, "POST", "/api/login", body={"username": "dispatcher", "password": "silkreel"})
    assert st == 200, b
    return b["token"]


def count_brushings(base: str, token: str, cook_no: str) -> int:
    st, b = _req(base, "GET", "/api/brushings", token)
    assert st == 200, b
    return len([r for r in b["items"] if r.get("cook_no") == cook_no])


def race(base: str, cook_no: str, brush1: str, brush2: str) -> dict[int, tuple[int, str]]:
    tokens = [login(base), login(base)]
    barrier = threading.Barrier(2)
    results: dict[int, tuple[int, str]] = {}

    def worker(slot: int, brush_no: str):
        barrier.wait()  # 两路会话同时起绪
        st, b = _req(base, "POST", "/api/brushings", tokens[slot - 1], {
            "brush_no": brush_no, "cook_no": cook_no, "ends_n": 2,
            "status": "待索", "note": "嘉兴试煮并发双请求",
        })
        results[slot] = (st, str(b.get("error") or b.get("item", "")))

    t1 = threading.Thread(target=worker, args=(1, brush1))
    t2 = threading.Thread(target=worker, args=(2, brush2))
    t1.start(); t2.start(); t1.join(); t2.join()
    return results


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:14000")
    args = ap.parse_args()
    base = args.base
    token = login(base)

    failures = 0

    # —— 试煮未结锅：双路争起绪，须双落 ——
    trial_cook = "COOK-SR02-RACE-T"
    st, b = _req(base, "POST", "/api/cooks", token, {
        "cook_no": trial_cook, "intake_no": "INTA-01", "pot_c": 98.6,
        "status": "试煮", "note": "嘉兴并发脚本-试煮",
    })
    assert st == 200, b
    before = count_brushings(base, token, trial_cook)
    results = race(base, trial_cook, "BR-RACE-T1", "BR-RACE-T2")
    after = count_brushings(base, token, trial_cook)
    print(f"[试煮锅 {trial_cook}] 双路结果: {results}")
    print(f"[试煮锅 {trial_cook}] 索绪行 {before} -> {after}")
    if not all(code == 400 for code, _ in results.values()):
        failures += 1; print("  ✗ 期望双路 400 拦阻")
    else:
        print("  ✓ 双路皆拦（400）")
    if after != before:
        failures += 1; print("  ✗ 索绪正式行有增加")
    else:
        print("  ✓ 索绪正式零增")
    if not all("试煮" in msg for _, msg in results.values()):
        failures += 1; print("  ✗ 拦阻理由未点名试煮未结")
    else:
        print("  ✓ 拦阻理由写明试煮未结")

    # —— 结案锅对照：并发只留单轨 ——
    closed_cook = "COOK-SR02-RACE-OK"
    st, b = _req(base, "POST", "/api/cooks", token, {
        "cook_no": closed_cook, "intake_no": "INTA-01", "pot_c": 98.6,
        "status": "正式", "note": "嘉兴并发脚本-结案",
    })
    assert st == 200, b
    ok_results = race(base, closed_cook, "BR-RACE-OK1", "BR-RACE-OK2")
    ok_rows = count_brushings(base, token, closed_cook)
    print(f"[结案锅 {closed_cook}] 双路结果: {ok_results}")
    print(f"[结案锅 {closed_cook}] 索绪行 = {ok_rows}")
    if sorted(code for code, _ in ok_results.values()) != [200, 400]:
        failures += 1; print("  ✗ 期望一成一拒")
    else:
        print("  ✓ 一成一拒")
    if ok_rows != 1:
        failures += 1; print("  ✗ 同窗未保持单轨")
    else:
        print("  ✓ 同窗起绪只留单轨")

    # —— 就绪灯：试煮批不得涂可索色 ——
    st, snap = _req(base, "GET", f"/api/gate/snapshot?ref={trial_cook}", token)
    idx = {r["cook_no"]: r for r in snap["reeling"]["cook_index"]}
    if idx[trial_cook]["reelable"]:
        failures += 1; print("  ✗ 就绪灯把试煮涂成可索色")
    else:
        print(f"  ✓ 就绪灯阻断试煮批：{idx[trial_cook]['reason']}")

    print("\n结果:", "全部通过" if failures == 0 else f"{failures} 项失败")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
