"""端到端验证脚本（不依赖外部服务）：
1. TestClient 启动应用（临时 verify.db，自动播种）；
2. 六个账号登录与错误密码；
3. 一键演示 /api/demo/run，断言全部核对点通过并检查最终状态；
4. 模拟引擎 240 vs 20；
5. 角色权限与例外校验；
6. 重新进入（新客户端同库）数据持久化；
7. 重置后验证“未停机条次不能关拍摄日 / 不能开第二条 / 停机后可关闭”。

运行：cd backend && .venv/bin/python scripts/verify_system.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

# 必须在导入 app.config 之前指定临时库
DB_PATH = BACKEND_DIR / "data" / "verify.db"
for suffix in ("", "-wal", "-shm"):
    p = Path(str(DB_PATH) + suffix)
    if p.exists():
        p.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{DB_PATH}"
os.environ["CONTINUITY_SEED"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

PASS = 0
FAIL = 0


def ok(name: str, cond: bool, detail: str = "") -> None:
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  ✅ {name}" + (f" — {detail}" if detail else ""))
    else:
        FAIL += 1
        print(f"  ❌ {name}" + (f" — {detail}" if detail else ""))


def login(client: TestClient, username: str, password: str = "123456") -> dict:
    r = client.post("/api/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    data = r.json()
    return {"Authorization": f"Bearer {data['token']}"}


def main() -> int:
    print("=" * 78)
    print("片场连续性系统 · 端到端验证")
    print("=" * 78)

    with TestClient(app) as client:
        r = client.get("/api/health")
        ok("健康检查", r.status_code == 200 and r.json()["ok"], r.text[:120])

        acc = client.get("/api/auth/demo-accounts").json()["accounts"]
        ok("演示账号清单 15 个（6 剧组 + 制片 + 8 演职员本人）", len(acc) == 15,
           f"{[a['username'] for a in acc]}")

        # 登录
        headers = {}
        for a in acc:
            h = login(client, a["username"])
            headers[a["username"]] = h
            me = client.get("/api/auth/me", headers=h)
            ok(f"登录 {a['username']}({a['title']})", me.status_code == 200 and me.json()["role"] == a["role"])
        bad = client.post("/api/auth/login", json={"username": "ad", "password": "wrong"})
        ok("错误密码被拒 401", bad.status_code == 401, str(bad.status_code))
        noauth = client.get("/api/board")
        ok("未带 token 访问被拒 401", noauth.status_code == 401)

        # 一键演示
        print("\n--- 执行一键规定演示 /api/demo/run ---")
        r = client.post("/api/demo/run", headers=headers["ad"])
        ok("演示接口 200", r.status_code == 200, r.text[:300])
        report = r.json()
        for cp in report["checkpoints"]:
            ok(f"[{cp['beat']}] {cp['title']}", cp["passed"],
               f"期望:{cp['expectation']} | 实际:{cp['actual']}")
        ok("演示全部核对点通过", report["all_checkpoints_passed"],
           f"{sum(1 for c in report['checkpoints'] if c['passed'])}/{len(report['checkpoints'])}")

        day_id = report["day"]["id"]
        final = report["final"]
        ok("最终有待复核条次（漏报信封影响 S01 T1）",
           len(final["pending_review_takes"]) >= 1,
           str([t["code"] for t in final["pending_review_takes"]]))
        ok("最终无冲突（相反确认已解决）", final["stats"]["disputed_count"] == 0,
           str(final["stats"]))
        ok("最终无未停机条次", final["stats"]["recording_count"] == 0, str(final["stats"]))
        ok("部门待办非空（S05 未拍 + S02-R02 例外仅限 S02-01）",
           len(final["department_todos"]) >= 7,
           f"{len(final['department_todos'])} 项: "
           f"{[(t['code'], t['status']) for t in final['department_todos']]}")
        chain = final["story_chain"]
        ok("故事顺序 6 个状态节点", chain["node_count"] == 6, str(chain))
        ok("衔接：4 连通 / 1 待复核(S01旧条) / 1 缺失(S05)",
           chain["connected"] == 4 and chain["review"] == 1 and chain["missing"] == 1, str(chain))
        order = final["shoot_order_codes"]
        ok("实际拍摄顺序以 S03-POST 开头（倒序）",
           order[0].startswith("S03-POST") and "S03-PRE" in " ".join(order[:6]),
           str(order))
        # 关键条次不可变/补拍
        take_list = client.get("/api/takes", params={"day_id": day_id}, headers=headers["script"]).json()
        codes = [t["code"] for t in take_list]
        ok("S01 存在 T1(待复核) 与 T2(补拍) 两条",
           "S01-MAIN-01-T1" in codes and "S01-MAIN-01-T2" in codes, str(codes))
        s01_t1 = next(t for t in take_list if t["code"] == "S01-MAIN-01-T1")
        ok("S01-T1 原记录保留且为 pending_review",
           s01_t1["review_status"] == "pending_review" and bool(s01_t1["actual_performance"])
           and any(n["kind"] == "late_report" for n in s01_t1["notes"]),
           s01_t1["review_status"])
        pre02_t1 = next(t for t in take_list if t["code"] == "S03-PRE-02-T1")
        ok("S03-PRE-02-T1 开拍中换道具后已复核通过(cleared)且偏差保留",
           pre02_t1["review_status"] == "cleared" and "更换" in pre02_t1["deviation"],
           pre02_t1["review_status"])
        s02_t1 = next(t for t in take_list if t["code"] == "S02-MAIN-01-T1")
        ok("S02-MAIN-01-T1 保存例外快照",
           len(s02_t1["exception_snapshot"]) == 1
           and s02_t1["exception_snapshot"][0]["requirement_code"] == "S02-R02",
           str(s02_t1["exception_snapshot"]))

        # 看板与待办接口
        board = client.get("/api/board", params={"day_id": day_id}, headers=headers["wardrobe"]).json()
        ok("看板返回镜头评估", len(board["shots"]) == 12, f"{len(board['shots'])} shots")
        wtodo = client.get("/api/todos", params={"day_id": day_id}, headers=headers["wardrobe"]).json()
        ok("服装部门待办按角色过滤", all(t["owner_dept"] == "wardrobe" for t in wtodo["requirement_todos"]),
           f"{len(wtodo['requirement_todos'])} 项")
        ptodo = client.get("/api/todos", params={"day_id": day_id}, headers=headers["props2"]).json()
        ok("道具部门待办按角色过滤", all(t["owner_dept"] == "props" for t in ptodo["requirement_todos"]))

        # 模拟引擎
        print("\n--- 协议模拟 /api/simulation/run ---")
        sim = client.get("/api/simulation/run", headers=headers["ad"]).json()
        ok("全检 240 项次", sim["full_check"]["confirm_events"] == 240)
        ok("复用 20 项次（首 12 + 补 8）", sim["reuse"]["confirm_events"] == 20,
           sim["comparison"]["headline"])
        ok("20 行开拍记录", len(sim["reuse"]["rows"]) == 20)
        ok("4 次变化登记", len(sim["reuse"]["change_log"]) == 4)
        total_fresh = sum(r["fresh_checks"] for r in sim["reuse"]["rows"])
        ok("逐行新核项合计 20", total_fresh == 20, f"fresh sum={total_fresh}")
        ok("复用绑定合计 220（非新观察）", sum(r["reused_bindings"] for r in sim["reuse"]["rows"]) == 220)

        # 权限
        print("\n--- 权限与校验 ---")
        r = client.post("/api/meta/scenes", headers=headers["props1"],
                        json={"code": "SX", "title": "x", "story_order": 99})
        ok("道具账号不能编场 403", r.status_code == 403, str(r.status_code))
        r = client.post("/api/exceptions", headers=headers["props1"],
                         json={"shot_id": 1, "requirement_id": 1, "reason": "需要足够长的具体理由文字"})
        ok("道具账号不能批准例外 403", r.status_code == 403)
        # 找一个真实 shot/req 给导演测理由长度
        script_data = client.get("/api/meta/script", headers=headers["ad"]).json()
        all_shots = client.get("/api/board", headers=headers["ad"]).json()["shots"]
        s05_shot = next(s for s in all_shots if s["code"] == "S05-MAIN-01")
        s05_r01 = next(r for sc in script_data["scenes"] if sc["code"] == "S05"
                        for r in sc["requirements"] if r["code"] == "S05-R01")
        r = client.post("/api/exceptions", headers=headers["director"],
                        json={"shot_id": s05_shot["id"], "requirement_id": s05_r01["id"],
                              "reason": "太短"})
        ok("例外理由 <10 字被拒 422", r.status_code == 422, str(r.status_code))
        # 跨场次例外（镜头当前场次与要求不匹配）
        s02_shot = next(s for s in all_shots if s["code"] == "S02-MAIN-01")
        s05_r02 = next(r for sc in script_data["scenes"] if sc["code"] == "S05"
                       for r in sc["requirements"] if r["code"] == "S05-R02")
        r = client.post("/api/exceptions", headers=headers["director"],
                        json={"shot_id": s02_shot["id"], "requirement_id": s05_r02["id"],
                              "reason": "试图把例外开到别的场次要求上的测试理由"})
        ok("镜头与要求不同场次不能建例外 422", r.status_code == 422, str(r.status_code))

        # 前端静态资源（dist 尚未构建时后端给 hint；图片由 vite/public 或 dist 提供）
        r = client.get("/images/cup-intact-right.svg")
        ok("SVG 示意图可经静态目录访问（若已构建）或 404（未构建）",
           r.status_code in (200, 404), f"status={r.status_code}")

    # ---------- 重新进入：新客户端/新会话同一 SQLite 文件，数据继续 ----------
    print("\n--- 持久化：重新打开应用（模拟保存后重新进入本拍摄日） ---")
    with TestClient(app) as client2:
        h_ad = login(client2, "ad")
        board2 = client2.get("/api/board", headers=h_ad).json()
        ok("重新进入后演示条次仍在（演示共 9 条）", board2["stats"]["take_count"] == 9,
           f"take_count={board2['stats']['take_count']}")
        ok("重新进入后待复核条次仍在", board2["stats"]["pending_review_count"] >= 1)
        ok("当前活动拍摄日仍为 D1", board2["day"]["date"] == "2026-12-06", board2["day"]["label"][:40])

        # ---------- 未停机语义 + 重置 ----------
        print("\n--- 未停机条次语义与重置 ---")
        r = client2.post("/api/admin/reset", headers=h_ad)
        ok("重置为初始剧本", r.status_code == 200 and r.json()["ok"])
        h_script = login(client2, "script")
        days = client2.get("/api/meta/days", headers=h_script).json()
        day0 = days[0]
        shots = client2.get("/api/board", params={"day_id": day0["id"]}, headers=h_script).json()["shots"]
        shot_a = shots[0]
        shot_b = shots[1]
        r = client2.post(f"/api/takes/shots/{shot_a['id']}/start",
                         headers=h_script, json={"day_id": day0["id"]})
        ok("场记开机成功（初始无确认应被许可拦截！）", r.status_code == 409,
           "初始无确认 → 预期 409 许可拦截")
        # 先由 AD 无法替部门确认（ad 可以）——用 ad 确认该镜头全部要求
        h_ad2 = login(client2, "ad")
        ev = client2.get("/api/board", params={"day_id": day0["id"], "shot_id": shot_a["id"]},
                         headers=h_ad2).json()["shots"][0]["evaluation"]
        for item in ev["items"]:
            rid = item["requirement"]["id"]
            rr = client2.post("/api/confirmations", headers=h_ad2,
                              json={"day_id": day0["id"], "requirement_id": rid,
                                    "result": "confirmed", "note": "验证脚本逐项确认"})
            assert rr.status_code == 200, rr.text
        r = client2.post(f"/api/takes/shots/{shot_a['id']}/start",
                         headers=h_script, json={"day_id": day0["id"]})
        ok("全部确认后开机 200", r.status_code == 200, r.text[:200])
        take_id = r.json()["id"]
        r = client2.post(f"/api/takes/shots/{shot_b['id']}/start",
                         headers=h_script, json={"day_id": day0["id"]})
        ok("已有未停机条次时不能开第二条 409", r.status_code == 409, str(r.status_code))
        close = client2.post(f"/api/meta/days/{day0['id']}/close", headers=h_ad2, json={})
        ok("存在未停机条次时不能关闭拍摄日 409", close.status_code == 409, str(close.status_code))
        board_open = client2.get("/api/board", params={"day_id": day0["id"]}, headers=h_ad2).json()
        ok("看板显示未停机条次且不自动算成功",
           board_open["recording_take"] is not None and board_open["recording_take"]["status"] == "recording",
           str(board_open["recording_take"]["code"] if board_open["recording_take"] else None))
        r = client2.post(f"/api/takes/{take_id}/stop", headers=h_script,
                          json={"actual_performance": "验证用表演", "verdict": "usable"})
        ok("停机记录 200", r.status_code == 200 and r.json()["status"] == "stopped", r.text[:160])
        r = client2.post(f"/api/takes/{take_id}/stop", headers=h_script, json={})
        ok("已停机条次不可覆盖 409", r.status_code == 409)
        close = client2.post(f"/api/meta/days/{day0['id']}/close", headers=h_ad2, json={})
        ok("停机后可关闭拍摄日 200", close.status_code == 200, str(close.status_code))

    # =====================================================================
    #  Feature 5：演职员署名核对 与 实际放映交付
    # =====================================================================
    print("\n" + "=" * 78)
    print("Feature 5：署名核对 × 自足放映对象交付")
    print("=" * 78)
    with TestClient(app) as c5:
        h_prod = login(c5, "producer")
        h_shen = login(c5, "shen_yilan")
        h_ad5 = login(c5, "ad")
        h_script5 = login(c5, "script")

        # --- 本人确认权限（重置后种子状态即可测） ---
        ov0 = c5.get("/api/credits/overview", headers=h_ad5).json()
        p_shen = next(p for p in ov0["persons"] if p["code"] == "p-shen")
        p_lu = next(p for p in ov0["persons"] if p["code"] == "p-lu")
        r = c5.post("/api/credits/names/confirm", headers=h_shen,
                    json={"person_id": p_shen["id"], "name_text": "沈一岚", "note": "本人再次确认"})
        ok("本人账号确认自己的公开姓名 201", r.status_code == 201, str(r.status_code))
        r = c5.post("/api/credits/names/confirm", headers=h_prod,
                    json={"person_id": p_shen["id"], "name_text": "沈一兰"})
        ok("制片代确认姓名被拒 403（姓名文字只能本人确认）", r.status_code == 403, str(r.status_code))
        r = c5.post("/api/credits/names/confirm", headers=h_shen,
                    json={"person_id": p_lu["id"], "name_text": "陆则明"})
        ok("本人账号也不能替其他自然人确认 403", r.status_code == 403, str(r.status_code))
        r = c5.post("/api/credits/contributions", headers=h_prod,
                    json={"person_id": p_shen["id"], "contract_id": 1, "take_id": 1,
                          "start_sec": 0, "end_sec": 10})
        ok("制片不能登记参与记录（仅 ad/script）403", r.status_code == 403, str(r.status_code))

        # --- 一键演示：27 个核对点 ---
        print("\n--- 执行署名与放映一键演示 /api/demo/credits-run ---")
        r = c5.post("/api/demo/credits-run", headers=h_ad5)
        ok("署名放映演示接口 200", r.status_code == 200, r.text[:300])
        rep = r.json()
        for cp in rep["checkpoints"]:
            ok(f"[{cp['beat']}] {cp['title']}", cp["passed"],
               f"期望:{cp['expectation']} | 实际:{cp['actual']}")
        ok("演示全部核对点通过", rep["all_checkpoints_passed"],
           f"{sum(1 for c in rep['checkpoints'] if c['passed'])}/{len(rep['checkpoints'])}")

        # --- 署名核对终态 ---
        ov = c5.get("/api/credits/overview", headers=h_ad5).json()
        ok("终态候选 8 条（赵小满已裁定撤下）", len(ov["candidates"]) == 8,
           f"{len(ov['candidates'])} 条")
        ok("署名修订 3 版（v3 为当前采用）",
           len(ov["rolls"]) == 3 and ov["rolls"][-1]["status"] == "adopted"
           and ov["rolls"][-1]["version"] == 3,
           str([(r["version"], r["status"]) for r in ov["rolls"]]))
        v3_lines = ov["rolls"][-1]["lines"]
        ok("v3 片尾含更正后姓名 沈伊岚 且不含旧名",
           any(l["name_text"] == "沈伊岚" for l in v3_lines)
           and not any(l["name_text"] == "沈一岚" for l in v3_lines),
           str([l["name_text"] for l in v3_lines]))
        ok("剪辑清单 3 版（v3 采用，v1/v2 已被取代）",
           [el["status"] for el in ov["edit_lists"]] == ["superseded", "superseded", "adopted"],
           str([(el["version"], el["status"]) for el in ov["edit_lists"]]))
        ok("争议全部裁定（无未决）",
           all(d["status"] == "resolved" for d in ov["disputes"]) and len(ov["disputes"]) >= 3,
           f"{[(d['kind'], d['status'], d['resolution_action']) for d in ov['disputes']]}")

        # --- 放映交付终态 ---
        st = c5.get("/api/screening/state", headers=h_ad5).json()
        ok("逻辑时钟推进到 44 分钟", st["clock_minutes"] == 44, str(st["clock_minutes"]))
        ok("3 个自足对象版本全部就绪（22 页构成）",
           len(st["objects"]) == 3
           and all(o["status"] == "ready" and o["feature_pages"] == 20 and o["credits_pages"] == 2
                   for o in st["objects"]),
           str([(o["version_no"], o["status"]) for o in st["objects"]]))
        obj_v2 = next(o for o in st["objects"] if o["version_no"] == 2)
        obj_v3 = next(o for o in st["objects"] if o["version_no"] == 3)
        names_v2 = [ln["name_text"] for pg in obj_v2["pages"] if pg["kind"] == "credits"
                    for ln in pg["lines"]]
        names_v3 = [ln["name_text"] for pg in obj_v3["pages"] if pg["kind"] == "credits"
                    for ln in pg["lines"]]
        ok("对象输入制备开始即固定：v2 片尾仍旧名、v3 片尾为新名",
           "沈一岚" in names_v2 and "沈伊岚" not in names_v2 and "沈伊岚" in names_v3,
           f"v2={names_v2[:3]} v3={names_v3[:3]}")
        feature_marked = all(
            pg.get("take_markers") for o in st["objects"] for pg in o["pages"][:20])
        ok("全部正片页带采用条次标记", feature_marked)
        corr = st["corrections"][0]
        ok("姓名更正 30 逻辑分钟时限内交到可放状态（22 ≤ 30）",
           corr["status"] == "playable" and corr["used_minutes"] == 22 and corr["within_limit"],
           f"ready={corr['ready_min']} playable={corr['playable_min']} used={corr['used_minutes']}")
        ok("三个放映点终态均核装最新对象 v3",
           all(p["installed_version"] == 3 and p["installed_is_latest"] for p in st["points"]),
           str([(p["code"], p["installed_version"]) for p in st["points"]]))
        west = next(p for p in st["points"] if p["code"] == "west")
        ok("西点存在「旧版播放」记录（不冒新署名）",
           any(not pb["is_current"] for pb in west["playbacks"]),
           f"{[(pb['object_version'], pb['is_current']) for pb in west['playbacks']]}")
        north = next(p for p in st["points"] if p["code"] == "north")
        rejected = [d for d in north["deliveries"] if d["status"] == "rejected"]
        ok("北点缺片尾件的投递被实际校验拒绝并留痕",
           len(rejected) == 1 and "片尾" in rejected[0]["reject_reason"]
           and any(not x["passed"] for x in rejected[0]["verify_log"]),
           rejected[0]["reject_reason"][:80] if rejected else "无")

        # --- 观众名字回查 ---
        east = next(p for p in st["points"] if p["code"] == "east")
        east_v3_pb = next(pb for pb in east["playbacks"] if pb["object_version"] == 3)
        tr = c5.get(f"/api/screening/playbacks/{east_v3_pb['id']}/trace", headers=h_ad5).json()
        shen_tr = next((t for t in tr["names"] if t["name_text"] == "沈伊岚"), None)
        ok("观众看到的 沈伊岚 可回查剪辑/合同/本人确认",
           shen_tr is not None and shen_tr["contract"]["contract_no"] == "HT-2026-001"
           and shen_tr["edit_list_version"] == 3 and shen_tr["roll_version"] == 3
           and shen_tr["object_version"] == 3
           and shen_tr["name_confirmation"]["name_text"] == "沈伊岚",
           str(shen_tr["contract"] if shen_tr else None))
        ok("放映记录逐页完整（1→22）",
           len(east_v3_pb["pages_played"]) == 22 and east_v3_pb["pages_played"][0] == 1
           and east_v3_pb["pages_played"][-1] == 22,
           f"{len(east_v3_pb['pages_played'])} 页")

        # --- 角色权限（演示后数据态） ---
        r = c5.post("/api/edit/lists/3/adopt", headers=h_shen)
        ok("演职员本人不能采用剪辑清单 403", r.status_code == 403, str(r.status_code))
        r = c5.post("/api/credits/rolls/adopt", headers=h_shen, json={"note": "x"})
        ok("演职员本人不能采用署名修订 403", r.status_code == 403, str(r.status_code))
        r = c5.post("/api/screening/preps", headers=h_shen, json={"roll_id": 3})
        ok("演职员本人不能启动制备 403", r.status_code == 403, str(r.status_code))
        r = c5.post("/api/credits/disputes/1/resolve", headers=h_shen,
                    json={"action": "remove", "note": "试图越权裁定的测试文字"})
        ok("演职员本人不能裁定争议 403", r.status_code == 403, str(r.status_code))
        r = c5.post("/api/screening/clock/advance", headers=h_shen, json={"minutes": 1})
        ok("演职员本人不能推进逻辑时钟 403", r.status_code == 403, str(r.status_code))

        # --- 缺件拒绝（实时 API 级复核）：向城东再投一份缺片尾件 ---
        r = c5.post(f"/api/screening/objects/{obj_v3['id']}/deliver", headers=h_prod,
                    json={"point_ids": [east["id"]], "tamper": "missing_credits"})
        ok("制片可投递（模拟缺件）201", r.status_code == 201, str(r.status_code))
        bad_delivery_id = r.json()[0]["id"]
        r = c5.post(f"/api/screening/deliveries/{bad_delivery_id}/verify", headers=h_ad5)
        ok("缺片尾件校验拒绝（页数构成不过）",
           r.status_code == 200 and r.json()["status"] == "rejected"
           and "片尾" in r.json()["reject_reason"],
           r.json().get("reject_reason", "")[:80])
        r = c5.post(f"/api/screening/deliveries/{bad_delivery_id}/install", headers=h_ad5)
        ok("被拒投递不能核装 409", r.status_code == 409, str(r.status_code))

        # --- 旧对象仍可明确标旧版播放（不可远程收回） ---
        r = c5.post(f"/api/screening/objects/{obj_v2['id']}/deliver", headers=h_prod,
                    json={"point_ids": [east["id"]]})
        v2_delivery = r.json()[0]["id"]
        c5.post(f"/api/screening/deliveries/{v2_delivery}/verify", headers=h_ad5)
        r = c5.post(f"/api/screening/deliveries/{v2_delivery}/install", headers=h_ad5)
        ok("旧版对象 v2 仍可核装（不远程收回）", r.status_code == 200 and r.json()["status"] == "installed")
        r = c5.post(f"/api/screening/points/{east['id']}/play", headers=h_ad5)
        ok("旧版对象实际播放：观众看到旧名且标记旧版",
           r.status_code == 201 and r.json()["is_current"] is False
           and any(n["name_text"] == "沈一岚" for n in r.json()["names_seen"])
           and not any(n["name_text"] == "沈伊岚" for n in r.json()["names_seen"]),
           f"is_current={r.json().get('is_current')}")
        # 恢复城东到最新版
        east_state = c5.get("/api/screening/state", headers=h_ad5).json()["points"]
        east_now = next(p for p in east_state if p["code"] == "east")
        ok("城东当前安装回退为旧版 v2（待更新标记）",
           east_now["installed_version"] == 2 and not east_now["installed_is_latest"])
        v3_again = [d for d in east_now["deliveries"]
                    if d["object_version"] == 3 and d["status"] in ("verified", "sent", "received")]
        if v3_again:
            d_id = v3_again[0]["id"]
            c5.post(f"/api/screening/deliveries/{d_id}/verify", headers=h_ad5)
            c5.post(f"/api/screening/deliveries/{d_id}/install", headers=h_ad5)

    # ---------- 持久化：新客户端重开，放映交付数据仍在 ----------
    print("\n--- 持久化：重新进入后署名/放映数据仍在 ---")
    with TestClient(app) as c6:
        h6 = login(c6, "ad")
        st6 = c6.get("/api/screening/state", headers=h6).json()
        ok("重开后 3 个对象与更正台账仍在",
           len(st6["objects"]) == 3 and len(st6["corrections"]) == 1
           and st6["corrections"][0]["status"] == "playable")
        ov6 = c6.get("/api/credits/overview", headers=h6).json()
        ok("重开后署名修订与本人确认仍在",
           len(ov6["rolls"]) == 3 and len(ov6["name_confirmations"]) >= 9)

    print("\n" + "=" * 78)
    print(f"验证结果：PASS={PASS}  FAIL={FAIL}")
    print("=" * 78)
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
