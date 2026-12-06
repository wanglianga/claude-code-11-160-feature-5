"""ORM → 前端字典序列化。"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import continuity as cy
from .models import (
    Asset,
    Confirmation,
    ContinuityException,
    ContinuityRequirement,
    FieldNote,
    Scene,
    SetupChange,
    ShootDay,
    Shot,
    StoryState,
    Take,
    User,
    Character,
)


def user_out(u: User) -> dict:
    return {
        "id": u.id,
        "username": u.username,
        "display_name": u.display_name,
        "role": u.role,
        "dept": u.dept,
        "person_id": u.person_id,
    }


def character_out(c: Character) -> dict:
    return {"id": c.id, "code": c.code, "name": c.name, "profile": c.profile}


def asset_out(a: Asset) -> dict:
    return {
        "id": a.id,
        "code": a.code,
        "name": a.name,
        "kind": a.kind,
        "owner_dept": a.owner_dept,
        "shared": a.shared,
        "description": a.description,
        "reference_image": a.reference_image,
    }


def state_out(s: StoryState) -> dict:
    return {
        "id": s.id,
        "scene_id": s.scene_id,
        "code": s.code,
        "label": s.label,
        "story_order": s.story_order,
        "description": s.description,
    }


def requirement_out(r: ContinuityRequirement, db: Session | None = None, day_id: int | None = None) -> dict:
    data = {
        "id": r.id,
        "scene_id": r.scene_id,
        "state_id": r.state_id,
        "code": r.code,
        "category": r.category,
        "title": r.title,
        "detail": r.detail,
        "owner_dept": r.owner_dept,
        "sort_order": r.sort_order,
        "active": r.active,
        "reference_image": r.reference_image,
        "character_id": r.character_id,
        "asset_id": r.asset_id,
        "asset": asset_out(r.asset) if r.asset else None,
        "character": character_out(r.character) if r.character else None,
    }
    if db is not None and day_id is not None:
        data["state"] = cy.requirement_state(db, day_id, r)
    return data


def scene_out(s: Scene, db: Session | None = None, day_id: int | None = None) -> dict:
    return {
        "id": s.id,
        "code": s.code,
        "title": s.title,
        "story_order": s.story_order,
        "location": s.location,
        "time_label": s.time_label,
        "synopsis": s.synopsis,
        "script_text": s.script_text,
        "reference_image": s.reference_image,
        "states": [state_out(x) for x in sorted(s.states, key=lambda x: x.story_order)],
        "requirements": [
            requirement_out(r, db, day_id)
            for r in sorted(s.requirements, key=lambda x: (x.sort_order, x.id))
        ],
    }


def day_out(d: ShootDay) -> dict:
    return {
        "id": d.id,
        "date": d.date,
        "label": d.label,
        "status": d.status,
        "note": d.note,
        "created_at": d.created_at.isoformat(),
    }


def shot_out(s: Shot, db: Session | None = None, day_id: int | None = None) -> dict:
    data = {
        "id": s.id,
        "scene_id": s.scene_id,
        "state_id": s.state_id,
        "code": s.code,
        "seq": s.seq,
        "shot_size": s.shot_size,
        "description": s.description,
        "planned_order": s.planned_order,
        "status": s.status,
        "created_at": s.created_at.isoformat(),
        "scene_code": s.scene.code if s.scene else None,
        "scene_title": s.scene.title if s.scene else None,
        "scene_story_order": s.scene.story_order if s.scene else None,
        "state_label": s.state.label if s.state else None,
        "state_code": s.state.code if s.state else None,
    }
    if db is not None and day_id is not None:
        ev = cy.evaluate_shot(db, day_id, s)
        # 把评估结果中的 ORM 对象转为纯字典，保证 HTTP JSON 输出稳定
        ev["items"] = [
            {
                "requirement": requirement_out(it["requirement"]),
                "state": it["state"],
                "exception": exception_out(it["exception"], db) if it["exception"] else None,
                "covered": it["covered"],
                "covered_by_exception": it["covered_by_exception"],
            }
            for it in ev["items"]
        ]
        data["evaluation"] = ev
    return data


def confirmation_out(c: Confirmation, db: Session) -> dict:
    u = db.get(User, c.user_id)
    return {
        "id": c.id,
        "day_id": c.day_id,
        "requirement_id": c.requirement_id,
        "user_id": c.user_id,
        "user_name": u.display_name if u else f"用户{c.user_id}",
        "role": u.role if u else "",
        "dept": u.dept if u else None,
        "result": c.result,
        "note": c.note,
        "image_url": c.image_url,
        "evidence_kind": c.evidence_kind,
        "created_at": c.created_at.isoformat(),
    }


def change_out(c: SetupChange, db: Session) -> dict:
    u = db.get(User, c.registered_by)
    asset = db.get(Asset, c.asset_id) if c.asset_id else None
    req = db.get(ContinuityRequirement, c.requirement_id) if c.requirement_id else None
    return {
        "id": c.id,
        "day_id": c.day_id,
        "asset_id": c.asset_id,
        "asset_name": asset.name if asset else None,
        "requirement_id": c.requirement_id,
        "requirement_title": req.title if req else None,
        "registered_by": c.registered_by,
        "registered_by_name": u.display_name if u else f"用户{c.registered_by}",
        "kind": c.kind,
        "title": c.title,
        "description": c.description,
        "before_desc": c.before_desc,
        "after_desc": c.after_desc,
        "occurred_at": c.occurred_at.isoformat(),
        "registered_at": c.registered_at.isoformat(),
        "reported_late": c.reported_late,
        "found_note": c.found_note,
        "affected_requirement_ids": cy.affected_requirement_ids(db, c),
    }


def exception_out(e: ContinuityException, db: Session) -> dict:
    director = db.get(User, e.director_id)
    shot = db.get(Shot, e.shot_id)
    req = db.get(ContinuityRequirement, e.requirement_id)
    applies = False
    if shot and req:
        applies = cy.applicable_exception(db, shot, req) is not None
    return {
        "id": e.id,
        "shot_id": e.shot_id,
        "shot_code": shot.code if shot else None,
        "shot_description": shot.description if shot else None,
        "requirement_id": e.requirement_id,
        "requirement_code": req.code if req else None,
        "requirement_title": req.title if req else None,
        "scene_code": (db.get(Scene, req.scene_id).code if req and db.get(Scene, req.scene_id) else None),
        "director_id": e.director_id,
        "director_name": director.display_name if director else None,
        "reason": e.reason,
        "scope_note": e.scope_note,
        "status": e.status,
        "applies_now": applies and e.status == "active",
        "created_at": e.created_at.isoformat(),
        "revoked_at": e.revoked_at.isoformat() if e.revoked_at else None,
        "revoke_reason": e.revoke_reason,
    }


def note_out(n: FieldNote, db: Session) -> dict:
    u = db.get(User, n.author_id)
    return {
        "id": n.id,
        "day_id": n.day_id,
        "take_id": n.take_id,
        "author_id": n.author_id,
        "author_name": u.display_name if u else f"用户{n.author_id}",
        "kind": n.kind,
        "content": n.content,
        "created_at": n.created_at.isoformat(),
    }


def take_out(t: Take, db: Session) -> dict:
    shot = db.get(Shot, t.shot_id) if t.shot_id else None
    day = db.get(ShootDay, t.day_id)
    op = db.get(User, t.operator_id) if t.operator_id else None
    return {
        "id": t.id,
        "shot_id": t.shot_id,
        "day_id": t.day_id,
        "take_no": t.take_no,
        "code": t.code,
        "operator_id": t.operator_id,
        "operator_name": op.display_name if op else None,
        "started_at": t.started_at.isoformat(),
        "stopped_at": t.stopped_at.isoformat() if t.stopped_at else None,
        "status": t.status,
        "actual_performance": t.actual_performance,
        "usable_range": t.usable_range,
        "deviation": t.deviation,
        "verdict": t.verdict,
        "review_status": t.review_status,
        "review_note": t.review_note,
        "exception_snapshot": t.exception_snapshot or [],
        "created_at": t.created_at.isoformat(),
        "shot_code": shot.code if shot else None,
        "shot_description": shot.description if shot else None,
        "shot_size": shot.shot_size if shot else None,
        "scene_id": shot.scene_id if shot else None,
        "scene_code": (db.get(Scene, shot.scene_id).code if shot else None),
        "scene_title": (db.get(Scene, shot.scene_id).title if shot else None),
        "story_order": (db.get(Scene, shot.scene_id).story_order if shot else None),
        "state_id": shot.state_id if shot else None,
        "state_label": (db.get(StoryState, shot.state_id).label if shot else None),
        "day_date": day.date if day else None,
        "notes": [note_out(n, db) for n in sorted(t.notes, key=lambda x: x.created_at)],
    }


# =====================================================================
#  Feature 5：署名核对 / 放映交付 序列化
# =====================================================================

from .models import (  # noqa: E402
    Contribution,
    CreditContract,
    CreditDispute,
    CreditLine,
    CreditRoll,
    Delivery,
    EditList,
    JobGroup,
    NameConfirmation,
    Person,
    Playback,
    PrepJob,
    ScreeningObject,
    ScreeningPoint,
)


def person_out(p: Person, db: Session) -> dict:
    from . import credits as cr

    nc = cr.current_name_confirmation(db, p.id)
    return {
        "id": p.id,
        "code": p.code,
        "identity_note": p.identity_note,
        "current_name": nc.name_text if nc else None,
        "current_name_confirmation_id": nc.id if nc else None,
    }


def name_confirmation_out(n: NameConfirmation, db: Session) -> dict:
    u = db.get(User, n.confirmed_by)
    return {
        "id": n.id,
        "person_id": n.person_id,
        "name_text": n.name_text,
        "confirmed_by": n.confirmed_by,
        "confirmed_by_name": u.display_name if u else None,
        "note": n.note,
        "created_at": n.created_at.isoformat(),
    }


def job_group_out(g: JobGroup, db: Session) -> dict:
    approver = db.get(User, g.approved_by) if g.approved_by else None
    return {
        "id": g.id,
        "code": g.code,
        "label": g.label,
        "group_order": g.group_order,
        "approved_by_name": approver.display_name if approver else None,
    }


def contract_out(c: CreditContract, db: Session) -> dict:
    from . import credits as cr

    person = db.get(Person, c.person_id)
    group = db.get(JobGroup, c.job_group_id)
    return {
        "id": c.id,
        "person_id": c.person_id,
        "person_code": person.code if person else None,
        "person_name": cr.current_name(db, c.person_id),
        "job_group_id": c.job_group_id,
        "job_group_label": group.label if group else None,
        "group_order": group.group_order if group else 0,
        "job_title": c.job_title,
        "basis": c.basis,
        "contract_no": c.contract_no,
        "clause_text": c.clause_text,
        "seq_in_group": c.seq_in_group,
        "status": c.status,
    }


def contribution_out(c: Contribution, db: Session) -> dict:
    take = db.get(Take, c.take_id)
    registrar = db.get(User, c.registered_by)
    return {
        "id": c.id,
        "person_id": c.person_id,
        "contract_id": c.contract_id,
        "take_id": c.take_id,
        "take_code": take.code if take else None,
        "start_sec": c.start_sec,
        "end_sec": c.end_sec,
        "note": c.note,
        "registered_by_name": registrar.display_name if registrar else None,
        "created_at": c.created_at.isoformat(),
    }


def dispute_out(d: CreditDispute, db: Session) -> dict:
    from . import credits as cr

    resolver = db.get(User, d.resolved_by) if d.resolved_by else None
    return {
        "id": d.id,
        "kind": d.kind,
        "person_id": d.person_id,
        "person_name": cr.current_name(db, d.person_id) if d.person_id else None,
        "contract_id": d.contract_id,
        "detail": d.detail,
        "status": d.status,
        "resolution_action": d.resolution_action,
        "resolution_note": d.resolution_note,
        "resolved_by_name": resolver.display_name if resolver else None,
        "resolved_at": d.resolved_at.isoformat() if d.resolved_at else None,
        "created_at": d.created_at.isoformat(),
    }


def edit_list_out(el: EditList, db: Session) -> dict:
    adopter = db.get(User, el.adopted_by) if el.adopted_by else None
    return {
        "id": el.id,
        "version": el.version,
        "status": el.status,
        "note": el.note,
        "adopted_by_name": adopter.display_name if adopter else None,
        "adopted_min": el.adopted_min,
        "entries": [
            {
                "id": e.id,
                "seq": e.seq,
                "take_id": e.take_id,
                "take_code": db.get(Take, e.take_id).code if db.get(Take, e.take_id) else None,
                "use_start_sec": e.use_start_sec,
                "use_end_sec": e.use_end_sec,
                "label": e.label,
            }
            for e in el.entries
        ],
        "total_seconds": sum(e.use_end_sec - e.use_start_sec for e in el.entries),
    }


def credit_line_out(ln: CreditLine, db: Session) -> dict:
    from . import credits as cr

    group = db.get(JobGroup, ln.job_group_id)
    return {
        "id": ln.id,
        "person_id": ln.person_id,
        "person_code": (db.get(Person, ln.person_id).code if db.get(Person, ln.person_id) else None),
        "name_text": ln.name_text,
        "job_title": ln.job_title,
        "job_group_label": group.label if group else None,
        "group_order": ln.group_order,
        "seq_in_group": ln.seq_in_group,
        "basis": ln.basis,
        "contract_id": ln.contract_id,
        "name_confirmation_id": ln.name_confirmation_id,
        "evidence": ln.evidence or [],
        "current_name": cr.current_name(db, ln.person_id),
    }


def roll_out(r: CreditRoll, db: Session) -> dict:
    adopter = db.get(User, r.adopted_by)
    el = db.get(EditList, r.edit_list_id)
    return {
        "id": r.id,
        "version": r.version,
        "status": r.status,
        "note": r.note,
        "edit_list_id": r.edit_list_id,
        "edit_list_version": el.version if el else None,
        "adopted_by_name": adopter.display_name if adopter else None,
        "adopted_min": r.adopted_min,
        "lines": [credit_line_out(ln, db) for ln in r.lines],
    }


def prep_job_out(j: PrepJob, db: Session) -> dict:
    obj = db.scalar(select(ScreeningObject).where(ScreeningObject.prep_job_id == j.id))
    roll = db.get(CreditRoll, j.roll_id)
    return {
        "id": j.id,
        "roll_id": j.roll_id,
        "roll_version": roll.version if roll else None,
        "edit_list_id": j.edit_list_id,
        "start_min": j.start_min,
        "finish_min": j.finish_min,
        "page_count": j.page_count,
        "status": j.status,
        "object_id": obj.id if obj else None,
        "object_version": obj.version_no if obj else None,
    }


def object_out(o: ScreeningObject, db: Session, with_pages: bool = True) -> dict:
    roll = db.get(CreditRoll, o.roll_id)
    el = db.get(EditList, o.edit_list_id)
    data = {
        "id": o.id,
        "version_no": o.version_no,
        "roll_id": o.roll_id,
        "roll_version": roll.version if roll else None,
        "edit_list_id": o.edit_list_id,
        "edit_list_version": el.version if el else None,
        "content_hash": o.content_hash,
        "feature_pages": o.feature_pages,
        "credits_pages": o.credits_pages,
        "status": o.status,
        "created_min": o.created_min,
        "ready_min": o.ready_min,
    }
    if with_pages:
        data["pages"] = o.pages
    return data


def delivery_out(d: Delivery, db: Session) -> dict:
    obj = db.get(ScreeningObject, d.object_id)
    point = db.get(ScreeningPoint, d.point_id)
    return {
        "id": d.id,
        "object_id": d.object_id,
        "object_version": obj.version_no if obj else None,
        "point_id": d.point_id,
        "point_code": point.code if point else None,
        "point_name": point.name if point else None,
        "status": d.status,
        "tamper": d.tamper,
        "verify_log": d.verify_log or [],
        "reject_reason": d.reject_reason,
        "sent_min": d.sent_min,
        "received_min": d.received_min,
        "verified_min": d.verified_min,
        "installed_min": d.installed_min,
    }


def playback_out(p: Playback, db: Session) -> dict:
    obj = db.get(ScreeningObject, p.object_id)
    point = db.get(ScreeningPoint, p.point_id)
    return {
        "id": p.id,
        "point_id": p.point_id,
        "point_name": point.name if point else None,
        "object_id": p.object_id,
        "object_version": obj.version_no if obj else None,
        "started_min": p.started_min,
        "pages_played": p.pages_played,
        "names_seen": p.names_seen,
        "is_current": p.is_current,
        "created_at": p.created_at.isoformat(),
    }


def point_out(p: ScreeningPoint, db: Session) -> dict:
    from . import screening as sc

    installed = db.get(ScreeningObject, p.installed_object_id) if p.installed_object_id else None
    latest = sc.latest_ready_object(db)
    deliveries = list(db.scalars(
        select(Delivery).where(Delivery.point_id == p.id).order_by(Delivery.id)
    ).all())
    playbacks = list(db.scalars(
        select(Playback).where(Playback.point_id == p.id).order_by(Playback.id)
    ).all())
    return {
        "id": p.id,
        "code": p.code,
        "name": p.name,
        "player_note": p.player_note,
        "installed_object_id": p.installed_object_id,
        "installed_version": installed.version_no if installed else None,
        "installed_roll_version": (db.get(CreditRoll, installed.roll_id).version
                                   if installed and db.get(CreditRoll, installed.roll_id) else None),
        "installed_is_latest": (installed is not None and latest is not None
                                and installed.version_no == latest.version_no),
        "latest_ready_version": latest.version_no if latest else None,
        "deliveries": [delivery_out(d, db) for d in deliveries],
        "playbacks": [playback_out(pb, db) for pb in playbacks],
    }
