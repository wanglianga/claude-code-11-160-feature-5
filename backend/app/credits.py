"""演职员署名核对引擎（feature 5 的署名半边）。

规则实现：
- 自然人(Person)、本人确认的公开姓名(NameConfirmation)、角色工种(JobGroup/合同工种)、
  虚构合同依据(CreditContract) 四者分开；同名不同人永不合并（候选按 person_id 聚合）。
- 参加即保(participation)：参加本片即保留，不因未入片删除。
- 实际入片(on_screen)：须存在 贡献秒段 ∩ 剪辑采用秒段 的相交证据；
  同工种多镜贡献只列一项署名，但全部支持来源都保留在 evidence 中。
- 采用清单变化后，候选永远从真实贡献重新推导（不给固定名单）：
  甲有镜1镜2 → 删镜1仍有依据；乙只靠镜3 → 删镜3即缺证须重核；丙参加即保恒保留。
- 缺证与排序争议由制片书面裁定；姓名文字只能由本人账号确认（系统不排尊卑、不用点赞）。
"""
from __future__ import annotations

from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import (
    Contribution,
    CreditContract,
    CreditDispute,
    CreditLine,
    CreditRoll,
    EditEntry,
    EditList,
    JobGroup,
    LogicalClock,
    NameConfirmation,
    Person,
    Take,
    User,
)


class CreditError(HTTPException):
    def __init__(self, status_code: int, detail: str, payload: dict | None = None):
        super().__init__(status_code=status_code, detail=detail)
        self.payload = payload or {}


BASIS_PARTICIPATION = "participation"  # 参加即保
BASIS_ON_SCREEN = "on_screen"          # 实际入片（须相交证据）


# ---------------------------------------------------------------- 基础查询

def clock_minutes(db: Session) -> int:
    clock = db.get(LogicalClock, 1)
    return clock.minutes if clock else 0


def current_name_confirmation(db: Session, person_id: int) -> NameConfirmation | None:
    return db.scalar(
        select(NameConfirmation)
        .where(NameConfirmation.person_id == person_id)
        .order_by(NameConfirmation.created_at.desc(), NameConfirmation.id.desc())
    )


def current_name(db: Session, person_id: int) -> str | None:
    nc = current_name_confirmation(db, person_id)
    return nc.name_text if nc else None


def adopted_edit_list(db: Session) -> EditList | None:
    return db.scalar(
        select(EditList).where(EditList.status == "adopted").order_by(EditList.version.desc())
    )


def latest_roll(db: Session) -> CreditRoll | None:
    return db.scalar(
        select(CreditRoll).where(CreditRoll.status == "adopted").order_by(CreditRoll.version.desc())
    )


def used_segments(db: Session, edit_list_id: int) -> list[dict]:
    """某剪辑清单版本的全部采用秒段（按正片顺序）。"""
    entries = list(db.scalars(
        select(EditEntry).where(EditEntry.edit_list_id == edit_list_id).order_by(EditEntry.seq, EditEntry.id)
    ).all())
    segs = []
    for e in entries:
        take = db.get(Take, e.take_id)
        segs.append({
            "entry_id": e.id,
            "seq": e.seq,
            "take_id": e.take_id,
            "take_code": take.code if take else f"#{e.take_id}",
            "start": e.use_start_sec,
            "end": e.use_end_sec,
            "label": e.label,
        })
    return segs


def _intersect(a_start: int, a_end: int, b_start: int, b_end: int) -> list[int] | None:
    lo, hi = max(a_start, b_start), min(a_end, b_end)
    return [lo, hi] if lo < hi else None


# ---------------------------------------------------------------- 参与记录与剪辑清单

def register_contribution(db: Session, user: User, *, person_id: int, contract_id: int,
                          take_id: int, start_sec: int, end_sec: int, note: str = "") -> Contribution:
    """登记参与记录（贡献秒段），直接引用主任务已有条次。"""
    person = db.get(Person, person_id)
    contract = db.get(CreditContract, contract_id)
    take = db.get(Take, take_id)
    if person is None or contract is None:
        raise CreditError(404, "自然人或合同不存在")
    if contract.person_id != person_id:
        raise CreditError(422, "贡献必须挂在本人名下的合同工种上")
    if take is None or take.status != "stopped":
        raise CreditError(422, "只能引用已停机的真实条次作为贡献载体")
    if end_sec <= start_sec or start_sec < 0:
        raise CreditError(422, "贡献秒段非法（须 0 ≤ 起 < 止）")
    c = Contribution(
        person_id=person_id, contract_id=contract_id, take_id=take_id,
        start_sec=start_sec, end_sec=end_sec, note=note or "", registered_by=user.id,
    )
    db.add(c)
    db.flush()
    sync_disputes(db)
    return c


def create_edit_list(db: Session, user: User, entries: list[dict], note: str = "") -> EditList:
    """新建剪辑采用清单修订（草稿）。entries: [{take_id, use_start_sec, use_end_sec, label}]"""
    if not entries:
        raise CreditError(422, "剪辑采用清单至少包含一个采用段")
    latest = db.scalar(select(EditList).order_by(EditList.version.desc()))
    el = EditList(version=(latest.version + 1) if latest else 1, status="draft", note=note or "")
    db.add(el)
    db.flush()
    for i, e in enumerate(entries, start=1):
        take = db.get(Take, int(e.get("take_id", 0)))
        if take is None or take.status != "stopped":
            raise CreditError(422, f"采用段 {i} 引用的条次不存在或未停机")
        s, t = int(e.get("use_start_sec", 0)), int(e.get("use_end_sec", 0))
        if t <= s or s < 0:
            raise CreditError(422, f"采用段 {i} 秒段非法（须 0 ≤ 起 < 止）")
        db.add(EditEntry(
            edit_list_id=el.id, seq=i, take_id=take.id,
            use_start_sec=s, use_end_sec=t, label=(e.get("label") or "")[:120],
        ))
    db.flush()
    return el


def adopt_edit_list(db: Session, producer: User, edit_list_id: int) -> EditList:
    """制片正式采用剪辑清单修订；采用后从真实贡献重核当前候选（争议自动同步）。"""
    el = db.get(EditList, edit_list_id)
    if el is None:
        raise CreditError(404, "剪辑清单不存在")
    if el.status == "adopted":
        return el
    if not el.entries:
        raise CreditError(422, "空清单不能采用")
    cur = adopted_edit_list(db)
    if cur is not None:
        cur.status = "superseded"
    el.status = "adopted"
    el.adopted_by = producer.id
    el.adopted_min = clock_minutes(db)
    db.flush()
    sync_disputes(db)
    return el


# ---------------------------------------------------------------- 候选推导

def contract_evidence(db: Session, contract: CreditContract, edit_list_id: int) -> list[dict]:
    """该合同全部贡献与当前采用秒段的相交证据（无相交的贡献也列出并标注，便于对照）。"""
    segs = used_segments(db, edit_list_id)
    contribs = list(db.scalars(
        select(Contribution).where(Contribution.contract_id == contract.id).order_by(Contribution.id)
    ).all())
    out = []
    for c in contribs:
        take = db.get(Take, c.take_id)
        take_segs = [s for s in segs if s["take_id"] == c.take_id]
        hits = []
        for s in take_segs:
            inter = _intersect(c.start_sec, c.end_sec, s["start"], s["end"])
            if inter:
                hits.append({"used": [s["start"], s["end"]], "intersection": inter, "entry_seq": s["seq"]})
        out.append({
            "contribution_id": c.id,
            "take_id": c.take_id,
            "take_code": take.code if take else f"#{c.take_id}",
            "range": [c.start_sec, c.end_sec],
            "note": c.note,
            "intersections": hits,
            "adopted": bool(hits),
        })
    return out


def derive_candidates(db: Session, edit_list_id: int | None = None) -> list[dict]:
    """从真实贡献与合同条款推导当前署名候选（每次调用都重新推导，无固定名单）。"""
    el = db.get(EditList, edit_list_id) if edit_list_id else adopted_edit_list(db)
    if el is None:
        return []
    contracts = list(db.scalars(
        select(CreditContract).where(CreditContract.status == "active").order_by(CreditContract.id)
    ).all())
    groups = {g.id: g for g in db.scalars(select(JobGroup)).all()}
    candidates = []
    for ct in contracts:
        person = db.get(Person, ct.person_id)
        group = groups.get(ct.job_group_id)
        evidence = contract_evidence(db, ct, el.id)
        adopted_hits = [e for e in evidence if e["adopted"]]
        if ct.basis == BASIS_PARTICIPATION:
            status = "participation"   # 参加即保：恒保留
        elif adopted_hits:
            status = "ok"              # 实际入片：有相交证据
        else:
            status = "no_evidence"     # 实际入片：缺证，须制片裁定
        candidates.append({
            "contract_id": ct.id,
            "person_id": ct.person_id,
            "person_code": person.code if person else "",
            "name_text": current_name(db, ct.person_id),
            "job_group_id": ct.job_group_id,
            "job_group_label": group.label if group else "",
            "group_order": group.group_order if group else 0,
            "job_title": ct.job_title,
            "basis": ct.basis,
            "seq_in_group": ct.seq_in_group,
            "contract_no": ct.contract_no,
            "status": status,
            "evidence": evidence,
            "adopted_evidence_count": len(adopted_hits),
        })
    candidates.sort(key=lambda c: (c["group_order"], c["seq_in_group"], c["contract_id"]))
    return candidates


# ---------------------------------------------------------------- 争议同步

def sync_disputes(db: Session) -> dict:
    """按当前候选重核争议：缺证自动开立、证据恢复自动关闭、组内序号冲突自动开立。"""
    el = adopted_edit_list(db)
    opened, auto_resolved = [], []
    if el is None:
        return {"opened": opened, "auto_resolved": auto_resolved}

    candidates = derive_candidates(db, el.id)
    open_no_ev = {
        d.contract_id: d
        for d in db.scalars(select(CreditDispute).where(CreditDispute.status == "open",
                                                        CreditDispute.kind == "no_evidence")).all()
    }
    for cand in candidates:
        if cand["basis"] != BASIS_ON_SCREEN:
            continue
        existing = open_no_ev.get(cand["contract_id"])
        if cand["status"] == "no_evidence" and existing is None:
            person = db.get(Person, cand["person_id"])
            d = CreditDispute(
                kind="no_evidence", person_id=cand["person_id"], contract_id=cand["contract_id"],
                detail=(f"实际入片合同 {cand['contract_no']}（{cand['job_title']}）的全部贡献秒段"
                        f"与当前采用清单 v{el.version} 无相交；"
                        f"自然人 {person.code if person else cand['person_id']} 须制片裁定（缺证）。"),
            )
            db.add(d)
            db.flush()
            opened.append(d.id)
        elif cand["status"] == "ok" and existing is not None:
            existing.status = "resolved"
            existing.resolution_action = "evidence_supplied"
            existing.resolution_note = (
                f"采用清单 v{el.version} 下重新核到 {cand['adopted_evidence_count']} 段相交贡献，"
                "缺证消除（补证据后重核通过）。"
            )
            existing.resolved_at = datetime.now()
            auto_resolved.append(existing.id)

    # 排序争议：同工种组内 active 合同序号冲突
    open_ordering_keys: set[str] = set()
    for d in db.scalars(select(CreditDispute).where(CreditDispute.status == "open",
                                                    CreditDispute.kind == "ordering")).all():
        open_ordering_keys.add(d.detail.split("：")[0])
    by_group: dict[int, list[dict]] = {}
    for cand in candidates:
        by_group.setdefault(cand["job_group_id"], []).append(cand)
    for gid, cands in by_group.items():
        seen: dict[int, list[dict]] = {}
        for c in cands:
            seen.setdefault(c["seq_in_group"], []).append(c)
        for seq, group_cands in seen.items():
            if len(group_cands) < 2:
                continue
            group = db.get(JobGroup, gid)
            key = f"组{gid}"
            if key in open_ordering_keys:
                continue
            names = "、".join(
                f"{(current_name(db, c['person_id']) or c['person_code'])}({c['job_title']})"
                for c in group_cands
            )
            d = CreditDispute(
                kind="ordering", person_id=None, contract_id=None,
                detail=(f"组{gid}：工种组「{group.label if group else gid}」内序号 {seq} 被 "
                        f"{len(group_cands)} 条合同同时占用（{names}）；"
                        "署名排序只能按制片批准的工种组及组内序号，须制片核定。"),
            )
            db.add(d)
            db.flush()
            opened.append(d.id)
    db.flush()
    return {"opened": opened, "auto_resolved": auto_resolved}


# ---------------------------------------------------------------- 本人确认

def confirm_name(db: Session, user: User, person_id: int, name_text: str, note: str = "") -> NameConfirmation:
    """本人确认公开姓名。只允许本人账号提交——不能由系统排尊卑，也不能用点赞/代办代替。"""
    name_text = (name_text or "").strip()
    if not name_text:
        raise CreditError(422, "姓名文字不能为空")
    if len(name_text) > 40:
        raise CreditError(422, "姓名文字过长")
    person = db.get(Person, person_id)
    if person is None:
        raise CreditError(404, "自然人不存在")
    if user.role != "person" or user.person_id != person_id:
        raise CreditError(
            403,
            "公开姓名必须由本人账号确认；其他角色（含制片/助理）不能代为确认，"
            "系统排序与点赞数均不能替代本人确认。",
        )
    nc = NameConfirmation(person_id=person_id, name_text=name_text,
                          confirmed_by=user.id, note=note or "")
    db.add(nc)
    db.flush()

    # 若已有正式采用的署名修订且本次确认改变了该人姓名 → 登记更正周期（另建交付，不覆盖旧对象）
    roll = latest_roll(db)
    if roll is not None:
        line = db.scalar(
            select(CreditLine).where(CreditLine.roll_id == roll.id, CreditLine.person_id == person_id)
        )
        if line is not None and line.name_text != name_text:
            from .models import Correction

            existing = db.scalar(
                select(Correction).where(Correction.status == "open", Correction.kind == "name",
                                         Correction.person_id == person_id)
            )
            summary = (f"姓名更正：{line.name_text} → {name_text}（本人确认 #{nc.id}）；"
                       "须重新制备整份自足对象并重新三点交付，已投放对象不覆盖。")
            if existing is None:
                now_min = clock_minutes(db)
                db.add(Correction(
                    kind="name", person_id=person_id, summary=summary,
                    old_text=line.name_text, new_text=name_text,
                    ready_min=now_min, deadline_min=now_min + 30,
                ))
            else:
                existing.new_text = name_text
                existing.summary = summary
    return nc


# ---------------------------------------------------------------- 制片裁定

def resolve_dispute(db: Session, dispute: CreditDispute, producer: User,
                    action: str, note: str) -> CreditDispute:
    """制片书面裁定缺证/排序争议。"""
    if dispute.status != "open":
        raise CreditError(409, f"争议 #{dispute.id} 已裁定，不可重复裁定")
    note = (note or "").strip()
    if len(note) < 10:
        raise CreditError(422, "制片裁定须写明具体依据（至少 10 个字）")

    if dispute.kind == "no_evidence":
        if action != "remove":
            raise CreditError(422, "缺证争议当前支持的裁定动作：remove（裁定撤下本条署名，参与事实保留）")
        ct = db.get(CreditContract, dispute.contract_id)
        if ct is None:
            raise CreditError(404, "合同不存在")
        ct.status = "excluded"  # 撤下本条署名；贡献记录与合同保留（参与事实不删）
        dispute.resolution_action = "remove"
    elif dispute.kind == "ordering":
        raise CreditError(422, "排序争议请用「批准组内序号」接口核定（POST /api/credits/order-plan）")
    else:
        raise CreditError(422, f"未知争议类型 {dispute.kind}")

    dispute.status = "resolved"
    dispute.resolution_note = note
    dispute.resolved_by = producer.id
    dispute.resolved_at = datetime.now()
    db.flush()
    return dispute


def approve_order_plan(db: Session, producer: User,
                       group_orders: list[dict], seq_updates: list[dict]) -> dict:
    """制片批准工种组组序与组内序号（署名排序的唯一依据）。"""
    for item in group_orders:
        g = db.get(JobGroup, int(item.get("job_group_id", 0)))
        if g is None:
            raise CreditError(404, f"工种组 {item.get('job_group_id')} 不存在")
        g.group_order = int(item.get("group_order", g.group_order))
        g.approved_by = producer.id
        g.approved_at = datetime.now()
    for item in seq_updates:
        ct = db.get(CreditContract, int(item.get("contract_id", 0)))
        if ct is None:
            raise CreditError(404, f"合同 {item.get('contract_id')} 不存在")
        ct.seq_in_group = int(item.get("seq_in_group", ct.seq_in_group))

    # 组内序号核定后，未决排序争议视为已解决
    resolved = []
    for d in db.scalars(select(CreditDispute).where(CreditDispute.status == "open",
                                                    CreditDispute.kind == "ordering")).all():
        d.status = "resolved"
        d.resolution_action = "seq_fixed"
        d.resolution_note = "制片已批准工种组组序与组内序号（order-plan）。"
        d.resolved_by = producer.id
        d.resolved_at = datetime.now()
        resolved.append(d.id)
    db.flush()
    # 重核：若仍有冲突会重新开立（说明序号仍重复）
    sync_disputes(db)
    return {"resolved_dispute_ids": resolved}


# ---------------------------------------------------------------- 署名修订

def adopt_roll(db: Session, producer: User, note: str = "") -> CreditRoll:
    """制片正式采用当前推导的署名为新修订。前置：无未决争议、全部候选人已有本人确认。"""
    el = adopted_edit_list(db)
    if el is None:
        raise CreditError(409, "尚无制片正式采用的剪辑清单，不能采用署名修订")
    sync_disputes(db)
    open_disputes = list(db.scalars(
        select(CreditDispute).where(CreditDispute.status == "open")
    ).all())
    if open_disputes:
        raise CreditError(
            409,
            f"仍有 {len(open_disputes)} 起未决制片争议（缺证/排序），须先由制片裁定再采用署名修订。",
            payload={"open_dispute_ids": [d.id for d in open_disputes]},
        )
    candidates = derive_candidates(db, el.id)
    missing_confirm = [c for c in candidates if not c["name_text"]]
    if missing_confirm:
        raise CreditError(
            422,
            "以下候选尚无本人确认的公开姓名，不能采用："
            + "、".join(c["person_code"] for c in missing_confirm)
            + "。姓名文字只能由本人账号确认。",
            payload={"missing_person_ids": [c["person_id"] for c in missing_confirm]},
        )

    prev = latest_roll(db)
    if prev is not None:
        prev.status = "superseded"
    version = (prev.version + 1) if prev else 1
    roll = CreditRoll(
        version=version, edit_list_id=el.id, status="adopted",
        note=note or "", adopted_by=producer.id, adopted_min=clock_minutes(db),
    )
    db.add(roll)
    db.flush()
    for cand in candidates:
        nc = current_name_confirmation(db, cand["person_id"])
        adopted_evidence = [e for e in cand["evidence"] if e["adopted"]]
        db.add(CreditLine(
            roll_id=roll.id, person_id=cand["person_id"], contract_id=cand["contract_id"],
            job_group_id=cand["job_group_id"], job_title=cand["job_title"],
            name_text=nc.name_text, name_confirmation_id=nc.id,
            group_order=cand["group_order"], seq_in_group=cand["seq_in_group"],
            basis=cand["basis"],
            evidence=[{
                "contribution_id": e["contribution_id"],
                "take_id": e["take_id"], "take_code": e["take_code"],
                "range": e["range"], "intersections": e["intersections"],
            } for e in adopted_evidence],
        ))
    db.flush()
    return roll
