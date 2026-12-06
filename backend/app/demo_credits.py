"""署名核对与实际放映交付 一键演示（feature 5）。

在重置后的种子库上，用与 UI 完全相同的服务层编排题目要求的全部场景：

A 拍摄 5 条次（主任务服务层真实开停机）→ 登记参与记录（贡献秒段引用真实条次）
B 剪辑采用清单 v1 制片采用 → 候选重核：甲（多镜一署名）/乙（单源）/丙（参加即保）/
  赵小满（贡献只在未采用范围→缺证）/两个王磊（同名不同人）/周仕林（同人两工种）/排序争议
C 制片裁定缺证与排序 → 本人确认（他人代办被拒）→ 署名修订 v1 正式采用
D 自足制备 22 页（逻辑时钟推进 22 分钟）→ 三点核装 → 实际放映（逐页播到片尾姓名）
E 剪辑修订 v2（删 S01 段 + 剪掉替身段）→ 甲仍有据、乙缺证、丙保留
F 撤最后来源再补新镜（S03-POST-02-T2 + 阿灿新贡献）→ 剪辑 v3 → 乙重核通过
G 姓名更正与制备同刻：制备 v2 开始同刻本人确认新名 → 对象 v2 仍旧名（输入已固定）
H 更正周期：roll v3 + 制备 22 分钟 + 三点核装 → 可放状态用时 22 ≤ 30 逻辑分钟
I 三点状态分化：点西收到包未核装仍播旧版（不冒新署名）；点北片尾缺件被拒后重投核装
J 观众名字回查（剪辑版本/合同依据/本人确认）；旧对象与放映事实保留、不可远程收回
"""
from __future__ import annotations

from datetime import datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import credits as cr
from . import screening as sc
from . import services
from .models import (
    Contribution,
    CreditContract,
    Correction,
    CreditDispute,
    CreditLine,
    CreditRoll,
    Delivery,
    EditList,
    NameConfirmation,
    Person,
    Playback,
    ScreeningObject,
    ScreeningPoint,
    ShootDay,
    Shot,
    Take,
    User,
)
from .seed import reset_and_seed


def _t(h: int, m: int, s: int = 0) -> datetime:
    return datetime(2026, 12, 6, h, m) + timedelta(seconds=s)


def run_credits_demo(db: Session) -> dict:
    reset_and_seed(db)
    db.commit()

    users = {u.username: u for u in db.scalars(select(User)).all()}
    day = db.scalar(select(ShootDay).where(ShootDay.status == "active"))
    persons = {p.code: p for p in db.scalars(select(Person)).all()}
    contracts = list(db.scalars(select(CreditContract).order_by(CreditContract.id)).all())

    def contract_of(person_code: str, job_title_prefix: str) -> CreditContract:
        p = persons[person_code]
        for c in contracts:
            if c.person_id == p.id and c.job_title.startswith(job_title_prefix):
                return c
        raise KeyError(f"合同不存在: {person_code}/{job_title_prefix}")

    def shot(code: str) -> Shot:
        return db.scalar(select(Shot).where(Shot.code == code))

    checkpoints: list[dict] = []

    def check(beat: str, title: str, passed: bool, expectation: str, actual: str,
              extra: dict | None = None) -> dict:
        cp = {"beat": beat, "title": title, "passed": bool(passed),
              "expectation": expectation, "actual": actual, "extra": extra or {}}
        checkpoints.append(cp)
        return cp

    ad = users["ad"]
    script = users["script"]
    wardrobe = users["wardrobe"]
    props1 = users["props1"]
    producer = users["producer"]

    # ============ A. 拍摄 5 条次（真实开停机，供参与记录引用） ============
    from .models import ContinuityRequirement

    def confirm_all(req_codes: list[str], when_h: int, when_m: int) -> None:
        dept_user = {"wardrobe": wardrobe, "props": props1, "script": script}
        for i, code in enumerate(req_codes):
            req = db.scalar(select(ContinuityRequirement).where(ContinuityRequirement.code == code))
            user = dept_user.get(req.owner_dept, ad)
            services.add_confirmation(db, day, req, user, "confirmed",
                                      f"演示确认 {code}", when=_t(when_h, when_m, i * 10))
        db.commit()

    def shoot(shot_code: str, h: int, m: int, dur_sec: int, perf: str, usable: str) -> Take:
        s = shot(shot_code)
        take = services.start_take(db, s, day, script, started_at=_t(h, m, 0))
        services.stop_take(db, take, script, actual_performance=perf,
                           usable_range=usable, deviation="无偏差。", verdict="usable",
                           stopped_at=_t(h, m, 0) + timedelta(seconds=dur_sec))
        db.commit()
        return take

    confirm_all([f"S03-POST-R0{i}" for i in range(1, 7)], 19, 0)
    t_post01 = shoot("S03-POST-01", 19, 2, 46, "碎杯后近景：林岚右手红痕，左手拢碎片；替身完成扫落动作回放。",
                     "0–46 秒全段可用。")
    t_post02 = shoot("S03-POST-02", 19, 8, 18, "特写：左手拾起带杯柄破杯残片。",
                     "0–18 秒全段可用。")
    confirm_all([f"S03-PRE-R0{i}" for i in range(1, 7)], 19, 16)
    t_pre02 = shoot("S03-PRE-02", 19, 20, 22, "特写：右手握完整青瓷杯、杯柄朝右（手替完成手部特写）。",
                    "0–22 秒全段可用。")
    confirm_all([f"S01-R0{i}" for i in range(1, 7)], 19, 45)
    t_s01 = shoot("S01-MAIN-01", 19, 48, 200, "雨夜归店全景：林岚拉卷帘回柜台；阿梅背景擦桌（150 秒后入画）。",
                  "0–200 秒全段可用。")
    confirm_all([f"S04-R0{i}" for i in range(1, 7)], 20, 0)
    t_s04 = shoot("S04-MAIN-01", 20, 15, 230, "清晨柜台：纱布右手垂放，左手收碎片入纸盒。",
                  "0–230 秒全段可用。")

    # ============ A2. 登记参与记录（贡献秒段，直接引用真实条次） ============
    def contrib(person_code: str, job_prefix: str, take: Take, s: int, e: int, note: str) -> Contribution:
        ct = contract_of(person_code, job_prefix)
        return cr.register_contribution(
            db, script, person_id=ct.person_id, contract_id=ct.id,
            take_id=take.id, start_sec=s, end_sec=e, note=note)

    # 甲：沈一岚 —— 同工种多镜贡献（5 段来源）
    contrib("p-shen", "领衔演员", t_s01, 0, 200, "林岚全场")
    contrib("p-shen", "领衔演员", t_pre02, 0, 22, "林岚伤前特写")
    contrib("p-shen", "领衔演员", t_post01, 0, 46, "林岚伤后近景")
    contrib("p-shen", "领衔演员", t_post02, 0, 18, "林岚左手破杯特写")
    contrib("p-shen", "领衔演员", t_s04, 0, 230, "林岚清晨全场")
    # 陆则明 —— 两段来源
    contrib("p-lu", "领衔演员", t_s01, 30, 200, "周远进门放信")
    contrib("p-lu", "领衔演员", t_post01, 5, 46, "周远僵立")
    # 赵小满 —— 贡献只在未被采用的秒段（150–200，采用只取 0–110）
    contrib("p-zhao", "客串演员", t_s01, 150, 200, "阿梅背景擦桌")
    # 乙：阿灿 —— 只靠碎杯替身段（单源）
    contrib("p-acan", "武替", t_post01, 12, 20, "扫落杯子动作替身")
    # 周仕林 —— 手替（on_screen）；另有道具师参加即保合同（同人两工种）
    contrib("p-zhousl", "手替", t_pre02, 5, 22, "右手持杯手部特写替身")
    db.commit()

    contrib_count = len(list(db.scalars(select(Contribution)).all()))
    all_takes_real = all(
        db.get(Take, c.take_id) is not None
        for c in db.scalars(select(Contribution)).all()
    )
    check("A 参与记录", "参与记录直接引用主任务真实条次（5 条次 / 10 段贡献）",
          contrib_count == 10 and all_takes_real,
          "贡献秒段挂在已停机真实条次上，不需要其他剪辑或素材交接能力",
          f"贡献 {contrib_count} 段，条次引用全部有效={all_takes_real}")

    # ============ B. 剪辑采用清单 v1 → 候选重核 ============
    el_v1 = cr.create_edit_list(db, ad, [
        {"take_id": t_s01.id, "use_start_sec": 0, "use_end_sec": 110, "label": "开场：雨夜归店"},
        {"take_id": t_pre02.id, "use_start_sec": 0, "use_end_sec": 22, "label": "伤前右手持杯特写"},
        {"take_id": t_post01.id, "use_start_sec": 0, "use_end_sec": 46, "label": "碎杯之后"},
        {"take_id": t_post02.id, "use_start_sec": 0, "use_end_sec": 18, "label": "左手破杯特写"},
        {"take_id": t_s04.id, "use_start_sec": 0, "use_end_sec": 230, "label": "清晨余波"},
    ], note="剪辑采用清单 v1：5 个采用段")
    cr.adopt_edit_list(db, producer, el_v1.id)
    db.commit()
    total_sec = sum(e.use_end_sec - e.use_start_sec for e in el_v1.entries)
    check("B 剪辑清单", "剪辑采用清单 v1 制片正式采用（5 段 / 426 秒）",
          el_v1.status == "adopted" and len(el_v1.entries) == 5 and total_sec == 426,
          "采用清单是署名核对与放映制备的唯一基准",
          f"v{el_v1.version} status={el_v1.status}，{len(el_v1.entries)} 段共 {total_sec} 秒")

    cands = cr.derive_candidates(db)
    by_person: dict[str, list[dict]] = {}
    for c in cands:
        by_person.setdefault(c["person_code"], []).append(c)

    shen = by_person["p-shen"][0]
    check("B 候选·甲", "甲（沈一岚）：同工种多镜贡献只列一项署名，全部 5 段来源保留",
          shen["status"] == "ok" and shen["adopted_evidence_count"] == 5
          and len([c for c in cands if c["person_code"] == "p-shen" and c["job_group_label"] == "演员组"]) == 1,
          "5 段贡献与采用秒段相交，聚成 1 条演员组候选",
          f"status={shen['status']}，相交来源 {shen['adopted_evidence_count']} 段")

    acan = by_person["p-acan"][0]
    check("B 候选·乙", "乙（阿灿）：只靠镜 3 替身段一段来源（单源）",
          acan["status"] == "ok" and acan["adopted_evidence_count"] == 1,
          "单源贡献 S03-POST-01[12-20] 与采用段相交",
          f"status={acan['status']}，来源 {acan['adopted_evidence_count']} 段")

    hejing = by_person["p-hejing"][0]
    check("B 候选·丙", "丙（何静）：参加即保条款，无任何入片贡献也保留候选",
          hejing["status"] == "participation" and hejing["adopted_evidence_count"] == 0,
          "participation 合同不因未入片删除",
          f"status={hejing['status']}，basis={hejing['basis']}")

    zhao = by_person["p-zhao"][0]
    zhao_dispute = db.scalar(select(CreditDispute).where(
        CreditDispute.kind == "no_evidence", CreditDispute.status == "open",
        CreditDispute.person_id == persons["p-zhao"].id))
    check("B 候选·缺证", "赵小满贡献只在未采用范围（S01[150-200] ∩ 采用[0-110]=∅）→ 缺证争议自动开立",
          zhao["status"] == "no_evidence" and zhao_dispute is not None,
          "实际入片条目无相交证据须制片裁定",
          f"status={zhao['status']}，争议 #{zhao_dispute.id if zhao_dispute else '-'}")

    wanglei_cands = [c for c in cands if c["name_text"] == "王磊"]
    check("B 候选·同名不同人", "两个王磊（灯光师/场务）同名不同人：两条候选不合并",
          len(wanglei_cands) == 2 and len({c["person_id"] for c in wanglei_cands}) == 2,
          "候选按自然人聚合，不按姓名文字合并",
          f"王磊候选 {len(wanglei_cands)} 条，person_id={sorted(c['person_id'] for c in wanglei_cands)}")

    zhousl = by_person["p-zhousl"]
    check("B 候选·同人两工种", "周仕林同人两工种：替身组手替（入片）+ 职员组道具师（参加即保）两条候选",
          len(zhousl) == 2 and {c["job_group_label"] for c in zhousl} == {"替身组", "职员组"},
          "同一自然人在不同工种组各列一项署名",
          f"候选 {len(zhousl)} 条：{[(c['job_group_label'], c['job_title'], c['status']) for c in zhousl]}")

    ordering_dispute = db.scalar(select(CreditDispute).where(
        CreditDispute.kind == "ordering", CreditDispute.status == "open"))
    check("B 排序争议", "职员组内序号冲突（王磊A/王磊B 同为 2）→ 排序争议自动开立",
          ordering_dispute is not None,
          "署名排序只能按制片批准的工种组及组内序号",
          f"争议 #{ordering_dispute.id if ordering_dispute else '-'}：{ordering_dispute.detail[:60] if ordering_dispute else ''}…")

    # ============ C. 制片裁定 + 本人确认 + 署名修订 v1 ============
    zhousl_crew_ct = contract_of("p-zhousl", "道具师")
    wanglei_a_ct = contract_of("p-wanglei-a", "灯光师")
    wanglei_b_ct = contract_of("p-wanglei-b", "场务")
    cr.approve_order_plan(db, producer, [], [
        {"contract_id": zhousl_crew_ct.id, "seq_in_group": 1},
        {"contract_id": wanglei_a_ct.id, "seq_in_group": 2},
        {"contract_id": wanglei_b_ct.id, "seq_in_group": 3},
    ])
    db.commit()
    db.refresh(ordering_dispute)
    still_open_ordering = db.scalar(select(CreditDispute).where(
        CreditDispute.kind == "ordering", CreditDispute.status == "open"))
    check("C 排序裁定", "制片批准工种组及组内序号（场务王磊改序 3）→ 排序争议解决",
          ordering_dispute.status == "resolved" and still_open_ordering is None
          and wanglei_b_ct.seq_in_group == 3,
          "排序依据=制片批准的组序+组内序号，不由系统排尊卑",
          f"争议状态={ordering_dispute.status}，王磊B seq={wanglei_b_ct.seq_in_group}")

    cr.resolve_dispute(db, zhao_dispute, producer, "remove",
                       "赵小满客串贡献（S01[150-200]）未进入任何采用秒段，裁定撤下本条入片署名；"
                       "其参与事实保留在贡献记录中，若后续剪辑采用其秒段可重核。")
    db.commit()
    zhao_ct = contract_of("p-zhao", "客串演员")
    check("C 缺证裁定", "制片裁定赵小满缺证条目撤下（合同转 excluded，参与事实保留）",
          zhao_dispute.status == "resolved" and zhao_ct.status == "excluded",
          "缺证争议由制片书面裁定；撤下不删除贡献记录",
          f"争议={zhao_dispute.status}/{zhao_dispute.resolution_action}，合同={zhao_ct.status}")

    # 本人确认权限：他人代办被拒
    denied = None
    try:
        cr.confirm_name(db, producer, persons["p-shen"].id, "沈一兰", note="制片试图代办")
    except HTTPException as e:
        denied = e
    check("C 本人确认", "公开姓名只能本人确认：制片代确认被 403 拒绝（不能用点赞/代办代替）",
          denied is not None and denied.status_code == 403,
          "姓名文字由本人确认，系统不排尊卑",
          f"制片代办 → HTTP {denied.status_code if denied else '未拦截'}")

    roll_v1 = cr.adopt_roll(db, producer, note="署名修订 v1：基于剪辑清单 v1")
    db.commit()
    roll_v1_lines = list(db.scalars(
        select(CreditLine).where(CreditLine.roll_id == roll_v1.id)
        .order_by(CreditLine.group_order, CreditLine.seq_in_group, CreditLine.id)).all())
    order_ok = [(ln.group_order, ln.seq_in_group) for ln in roll_v1_lines] == sorted(
        (ln.group_order, ln.seq_in_group) for ln in roll_v1_lines)
    check("C 署名修订 v1", "制片正式采用署名修订 v1：8 行（赵小满已撤下），按工种组序+组内序号排列",
          len(roll_v1_lines) == 8 and order_ok and roll_v1_lines[0].name_text == "沈一岚",
          "姓名快照来自本人确认；同工种多镜只列一行",
          f"行数={len(roll_v1_lines)}，首行={roll_v1_lines[0].name_text}/{roll_v1_lines[0].job_title}")

    # ============ D. 自足制备 22 页 → 三点核装 → 实际放映 ============
    job_v1 = sc.start_prep(db, producer, roll_v1.id)
    db.commit()
    obj_v1 = db.scalar(select(ScreeningObject).where(ScreeningObject.prep_job_id == job_v1.id))
    feature_ok = all(p["kind"] == "feature" and p["take_markers"] for p in obj_v1.pages[:20])
    credits_names = [ln["name_text"] for p in obj_v1.pages[20:] for ln in p["lines"]]
    check("D 自足制备", "制备任务启动即固定输入：20 张带采用条次标记正片页 + 2 张真实姓名片尾页",
          job_v1.finish_min - job_v1.start_min == 22 and feature_ok
          and "沈一岚" in credits_names and len(obj_v1.pages) == 22,
          "自足对象=正片20页+片尾2页的不可分整体，每页 1 逻辑分钟",
          f"页数={len(obj_v1.pages)}，制备 {job_v1.start_min}→{job_v1.finish_min} 分钟，"
          f"片尾姓名={credits_names}")

    adv = sc.advance_clock(db, 22, producer)
    db.commit()
    db.refresh(obj_v1)
    check("D 逻辑时钟", "推进 22 逻辑分钟 → 对象 v1 制备完成可交付",
          obj_v1.status == "ready" and obj_v1.ready_min == 22 and adv["minutes"] == 22,
          "每页 1 逻辑分钟，22 页共 22 分钟",
          f"对象 v{obj_v1.version_no} status={obj_v1.status}，时钟={adv['minutes']}")

    points = {p.code: p for p in db.scalars(select(ScreeningPoint)).all()}
    for d in sc.deliver_object(db, obj_v1.id):
        sc.verify_delivery(db, d)
        sc.install_delivery(db, d)
    db.commit()
    pb_east_v1 = sc.play_point(db, points["east"].id)
    sc.play_point(db, points["west"].id)
    sc.play_point(db, points["north"].id)
    db.commit()
    names_v1 = [n["name_text"] for n in pb_east_v1.names_seen]
    check("D 三点核装放映", "三点各核装 1 个自足对象并实际放映：从正片第 1 页逐页播到片尾第 22 页",
          len(pb_east_v1.pages_played) == 22 and pb_east_v1.pages_played[0] == 1
          and pb_east_v1.pages_played[-1] == 22 and "沈一岚" in names_v1,
          "放映机逐页播放并记录观众实际看到的名字（不是改文件状态）",
          f"播放页数={len(pb_east_v1.pages_played)}，观众看到={names_v1}")

    # ============ E. 剪辑修订 v2：删 S01 段 + 剪掉替身段 ============
    el_v2 = cr.create_edit_list(db, ad, [
        {"take_id": t_pre02.id, "use_start_sec": 0, "use_end_sec": 22, "label": "伤前右手持杯特写"},
        {"take_id": t_post01.id, "use_start_sec": 0, "use_end_sec": 10, "label": "碎杯之后（替身段已剪）"},
        {"take_id": t_post02.id, "use_start_sec": 0, "use_end_sec": 18, "label": "左手破杯特写"},
        {"take_id": t_s04.id, "use_start_sec": 0, "use_end_sec": 230, "label": "清晨余波"},
    ], note="剪辑修订 v2：删 S01 开场段；碎杯段剪至 0-10 秒（替身段 12-20 被剪掉）")
    cr.adopt_edit_list(db, producer, el_v2.id)
    db.commit()
    cands_v2 = cr.derive_candidates(db)
    by_person_v2: dict[str, list[dict]] = {}
    for c in cands_v2:
        by_person_v2.setdefault(c["person_code"], []).append(c)
    shen_v2 = by_person_v2["p-shen"][0]
    acan_v2 = by_person_v2["p-acan"][0]
    hejing_v2 = by_person_v2["p-hejing"][0]
    acan_dispute = db.scalar(select(CreditDispute).where(
        CreditDispute.kind == "no_evidence", CreditDispute.status == "open",
        CreditDispute.person_id == persons["p-acan"].id))
    check("E 剪辑修订重核", "删镜 1（S01 段）甲仍有依据；剪掉替身段乙缺证须重核；丙参加即保保留",
          shen_v2["status"] == "ok" and shen_v2["adopted_evidence_count"] == 4
          and acan_v2["status"] == "no_evidence" and acan_dispute is not None
          and hejing_v2["status"] == "participation",
          "三者不能统一按是否还有入片计数裁决",
          f"甲={shen_v2['status']}({shen_v2['adopted_evidence_count']}段)，"
          f"乙={acan_v2['status']}（争议#{acan_dispute.id if acan_dispute else '-'}），丙={hejing_v2['status']}")

    # ============ F. 撤最后来源再补新镜 ============
    t_post02_t2 = shoot("S03-POST-02", 20, 30, 15, "补拍特写：替身完成左手拾残片动作，画面稳定。",
                        "0–15 秒全段可用。")
    contrib("p-acan", "武替", t_post02_t2, 3, 15, "补拍替身动作")
    db.commit()
    db.refresh(acan_dispute)
    still_open = acan_dispute.status == "open"
    el_v3 = cr.create_edit_list(db, ad, [
        {"take_id": t_pre02.id, "use_start_sec": 0, "use_end_sec": 22, "label": "伤前右手持杯特写"},
        {"take_id": t_post01.id, "use_start_sec": 0, "use_end_sec": 10, "label": "碎杯之后（替身段已剪）"},
        {"take_id": t_post02.id, "use_start_sec": 0, "use_end_sec": 18, "label": "左手破杯特写"},
        {"take_id": t_post02_t2.id, "use_start_sec": 0, "use_end_sec": 15, "label": "补拍替身特写"},
        {"take_id": t_s04.id, "use_start_sec": 0, "use_end_sec": 230, "label": "清晨余波"},
    ], note="剪辑修订 v3：纳入补拍镜 S03-POST-02-T2（替身新贡献入片）")
    cr.adopt_edit_list(db, producer, el_v3.id)
    db.commit()
    db.refresh(acan_dispute)
    acan_v3 = [c for c in cr.derive_candidates(db) if c["person_code"] == "p-acan"][0]
    check("F 补新镜重核", "撤最后来源再补新镜：阿灿新贡献进入采用清单 v3 → 缺证自动消除",
          still_open and acan_dispute.status == "resolved"
          and acan_dispute.resolution_action == "evidence_supplied"
          and acan_v3["status"] == "ok",
          "补拍条次 T2 + 新贡献 [3-15] 与采用段相交",
          f"争议={acan_dispute.status}/{acan_dispute.resolution_action}，乙={acan_v3['status']}")

    # ============ G. 姓名更正与制备同刻 ============
    roll_v2 = cr.adopt_roll(db, producer, note="署名修订 v2：基于剪辑清单 v3（补镜后）")
    db.commit()
    job_v2 = sc.start_prep(db, producer, roll_v2.id)  # 制备 v2 开始（逻辑 22）
    # 同刻：沈一岚本人确认新公开姓名（一 → 伊）
    nc_new = cr.confirm_name(db, users["shen_yilan"], persons["p-shen"].id, "沈伊岚",
                             note="本人确认更正公开姓名：一 → 伊")
    db.commit()
    corr = db.scalar(select(Correction).where(Correction.kind == "name", Correction.status == "open"))
    check("G 更正登记", "姓名更正与制备同刻：更正材料（本人确认）齐 → 更正周期开立（30 逻辑分钟时限）",
          corr is not None and corr.ready_min == 22 and corr.deadline_min == 52
          and corr.old_text == "沈一岚" and corr.new_text == "沈伊岚",
          "姓名改一字也要重新制备整份并重新三点交付",
          f"更正#{corr.id if corr else '-'} ready={corr.ready_min if corr else '-'}，"
          f"时限至 {corr.deadline_min if corr else '-'}")

    roll_v3 = cr.adopt_roll(db, producer, note="署名修订 v3：沈一岚→沈伊岚（本人确认）")
    job_v3 = sc.start_prep(db, producer, roll_v3.id)  # 并行制备 v3（同刻开始）
    db.commit()
    sc.advance_clock(db, 22, producer)
    db.commit()
    obj_v2 = db.scalar(select(ScreeningObject).where(ScreeningObject.prep_job_id == job_v2.id))
    obj_v3 = db.scalar(select(ScreeningObject).where(ScreeningObject.prep_job_id == job_v3.id))
    names_obj_v2 = [ln["name_text"] for p in obj_v2.pages[20:] for ln in p["lines"]]
    names_obj_v3 = [ln["name_text"] for p in obj_v3.pages[20:] for ln in p["lines"]]
    check("G 输入固定", "制备开始同刻到达的姓名更正不进入该对象：v2 片尾仍旧名、v3 片尾为新名",
          obj_v2.status == "ready" and "沈一岚" in names_obj_v2 and "沈伊岚" not in names_obj_v2
          and "沈伊岚" in names_obj_v3,
          "放映对象在开始制备时固定输入，姓名变化后不局部改它",
          f"v2 片尾={names_obj_v2[:3]}…，v3 片尾={names_obj_v3[:3]}…")

    # ============ H. 三点交付 v2/v3 + 更正周期闭环 ============
    # v2 较早送出：三点核装（旧名对象）
    for d in sc.deliver_object(db, obj_v2.id):
        sc.verify_delivery(db, d)
        sc.install_delivery(db, d)
    db.commit()
    # v3 投递：东/西正常，北模拟传输缺片尾页
    d_east_v3, = sc.deliver_object(db, obj_v3.id, [points["east"].id])
    d_west_v3, = sc.deliver_object(db, obj_v3.id, [points["west"].id])
    d_north_bad, = sc.deliver_object(db, obj_v3.id, [points["north"].id], tamper="missing_credits")
    db.commit()

    # 东点：核装 v3 并实际放映
    sc.verify_delivery(db, d_east_v3)
    sc.install_delivery(db, d_east_v3)
    pb_east_v3 = sc.play_point(db, points["east"].id)
    db.commit()
    names_east_v3 = [n["name_text"] for n in pb_east_v3.names_seen]
    check("H 东点放映 v3", "城东影院核装 v3 并实际放映：观众看到更正后姓名 沈伊岚",
          "沈伊岚" in names_east_v3 and "沈一岚" not in names_east_v3 and pb_east_v3.is_current,
          "实际播放器从正片播到更正姓名",
          f"观众看到={names_east_v3}")

    # 西点：收到 v3 但未核装 → 仍列 v2 为当前安装；播 v2 明确标旧版
    sc.receive_delivery(db, d_west_v3)
    db.commit()
    db.refresh(points["west"])
    west_installed_v2 = points["west"].installed_object_id == obj_v2.id
    pb_west_old = sc.play_point(db, points["west"].id)
    db.commit()
    names_west_old = [n["name_text"] for n in pb_west_old.names_seen]
    check("H 西点未核装", "收到包但未核装：西点已接收 v3 未安装，当前安装仍为 v2",
          west_installed_v2 and d_west_v3.status == "received",
          "某点未取得新件（未核装）就仍列旧版待更新",
          f"西点安装对象=v{obj_v2.version_no}，v3 投递状态={d_west_v3.status}")
    check("H 旧版不冒新署名", "西点播放旧对象 v2：观众看到旧名 沈一岚，放映明确标旧版",
          not pb_west_old.is_current and "沈一岚" in names_west_old
          and "沈伊岚" not in names_west_old,
          "旧完整可用对象仍可明确标旧版播放，不能冒新署名",
          f"is_current={pb_west_old.is_current}，观众看到={names_west_old[:4]}…")

    # 北点：片尾缺件 → 校验实际执行并拒绝；重投完整后核装
    sc.verify_delivery(db, d_north_bad)
    db.commit()
    reject_ok = d_north_bad.status == "rejected" and any(
        not item["passed"] for item in d_north_bad.verify_log)
    check("H 片尾缺件拒绝", "北点收到缺片尾页的对象：校验实际执行并拒绝安装（不能只播正片）",
          reject_ok and "片尾" in d_north_bad.reject_reason,
          "缺片尾不能只播正片，缺件必须拒绝新装",
          f"状态={d_north_bad.status}，原因={d_north_bad.reject_reason[:70]}…",
          {"verify_log": d_north_bad.verify_log})
    d_north_good, = sc.deliver_object(db, obj_v3.id, [points["north"].id])
    sc.verify_delivery(db, d_north_good)
    sc.install_delivery(db, d_north_good)
    db.commit()

    # 西点完成核装 v3 → 更正交到可放状态
    sc.verify_delivery(db, d_west_v3)
    sc.install_delivery(db, d_west_v3)
    db.commit()
    db.refresh(corr)
    check("H 更正 30 分钟", "更正周期闭环：确认齐→重新制备 22 页→三点各核装 1 个对象，用时 22 ≤ 30 逻辑分钟",
          corr.status == "playable" and corr.playable_min == 44
          and corr.playable_min - corr.ready_min == 22,
          "自足路线：22 分钟制备 + 三点核装 0 分钟（无播放器部署工作）",
          f"ready={corr.ready_min} → 可放={corr.playable_min}，用时 {corr.playable_min - corr.ready_min} 分钟")

    # ============ J. 回查与不可覆盖 ============
    trace = sc.trace_playback(db, pb_east_v3)
    shen_trace = next((t for t in trace["names"] if t["name_text"] == "沈伊岚"), None)
    trace_ok = (
        shen_trace is not None
        and shen_trace["contract"]["contract_no"] == "HT-2026-001"
        and shen_trace["edit_list_version"] == el_v3.version
        and shen_trace["roll_version"] == 3
        and shen_trace["object_version"] == obj_v3.version_no
        and shen_trace["name_confirmation"]["id"] == nc_new.id
        and shen_trace["name_confirmation"]["name_text"] == "沈伊岚"
    )
    check("J 观众名字回查", "观众看到的 沈伊岚 可回查：剪辑 v3 × 合同 HT-2026-001 × 本人确认 × 对象 v3",
          trace_ok,
          "所用剪辑、合同依据与本人确认三者齐备",
          f"trace={shen_trace['contract']['contract_no'] if shen_trace else '-'} / "
          f"edit v{shen_trace['edit_list_version'] if shen_trace else '-'} / "
          f"确认#{shen_trace['name_confirmation']['id'] if shen_trace else '-'}")

    obj_v1_kept = db.get(ScreeningObject, obj_v1.id)
    pb_west_v1 = db.scalar(select(Playback).where(
        Playback.point_id == points["west"].id, Playback.object_id == obj_v1.id))
    north_bad_kept = db.get(Delivery, d_north_bad.id)
    check("J 更正不覆盖", "更正另建交付：v1/v2 对象与全部放映事实保留，旧对象不可远程收回",
          obj_v1_kept is not None and obj_v1_kept.status == "ready"
          and pb_west_v1 is not None and north_bad_kept.status == "rejected"
          and len(list(db.scalars(select(ScreeningObject)).all())) == 3,
          "已离线取得的旧对象不能声称远程收回；过去放映事实不改写",
          f"对象 3 个版本俱在；被拒投递 #{north_bad_kept.id} 留痕；西点 v1 放映记录保留")

    # ============ 汇总 ============
    all_passed = all(cp["passed"] for cp in checkpoints)
    points_view = []
    for p in db.scalars(select(ScreeningPoint).order_by(ScreeningPoint.id)).all():
        installed = db.get(ScreeningObject, p.installed_object_id) if p.installed_object_id else None
        latest = sc.latest_ready_object(db)
        deliveries = list(db.scalars(
            select(Delivery).where(Delivery.point_id == p.id).order_by(Delivery.id)).all())
        points_view.append({
            "code": p.code, "name": p.name,
            "installed_version": installed.version_no if installed else None,
            "is_latest": installed is not None and latest is not None
                         and installed.version_no == latest.version_no,
            "deliveries": [{
                "id": d.id, "object_id": d.object_id,
                "object_version": (db.get(ScreeningObject, d.object_id).version_no
                                   if db.get(ScreeningObject, d.object_id) else None),
                "status": d.status, "tamper": d.tamper,
            } for d in deliveries],
        })
    report = {
        "title": "《灯下碎杯》署名核对与实际放映交付 演示报告",
        "day": {"id": day.id, "date": day.date, "label": day.label},
        "all_checkpoints_passed": all_passed,
        "checkpoints": checkpoints,
        "final": {
            "clock_minutes": sc.clock(db).minutes,
            "edit_list_versions": [
                {"version": el.version, "status": el.status, "entries": len(el.entries)}
                for el in db.scalars(select(EditList).order_by(EditList.version)).all()
            ],
            "roll_versions": [
                {"version": r.version, "status": r.status,
                 "lines": len(list(db.scalars(select(CreditLine).where(CreditLine.roll_id == r.id)).all()))}
                for r in db.scalars(select(CreditRoll).order_by(CreditRoll.version)).all()
            ],
            "objects": [
                {"version_no": o.version_no, "status": o.status, "ready_min": o.ready_min,
                 "pages": len(o.pages), "hash": o.content_hash[:12]}
                for o in db.scalars(select(ScreeningObject).order_by(ScreeningObject.version_no)).all()
            ],
            "corrections": [sc.correction_view(db, c) for c in db.scalars(select(Correction)).all()],
            "points": points_view,
            "name_confirmations": [
                {"id": n.id, "person_id": n.person_id, "name_text": n.name_text}
                for n in db.scalars(select(NameConfirmation).order_by(NameConfirmation.id)).all()
            ],
        },
    }
    db.commit()
    return report
