"""演职员署名核对 API：参与记录、剪辑采用清单、候选重核、制片争议、本人确认、署名修订。"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import credits as cr
from .. import serializers as ser
from ..db import get_db
from ..deps import current_user, require_roles
from ..models import (
    Contribution,
    CreditContract,
    CreditDispute,
    CreditRoll,
    EditList,
    JobGroup,
    NameConfirmation,
    Person,
    User,
)

router = APIRouter(prefix="/api", tags=["credits"])


class ContributionIn(BaseModel):
    person_id: int
    contract_id: int
    take_id: int
    start_sec: int = Field(ge=0)
    end_sec: int = Field(gt=0)
    note: str = ""


class NameConfirmIn(BaseModel):
    person_id: int
    name_text: str
    note: str = ""


class DisputeResolveIn(BaseModel):
    action: str = "remove"
    note: str = ""


class OrderPlanIn(BaseModel):
    group_orders: list[dict] = []
    seq_updates: list[dict] = []


class EditListIn(BaseModel):
    entries: list[dict]
    note: str = ""


class RollAdoptIn(BaseModel):
    note: str = ""


@router.get("/credits/overview")
def credits_overview(db: Session = Depends(get_db), _: User = Depends(current_user)):
    """署名核对总览：人员/合同/贡献/候选/争议/本人确认/工种组/剪辑清单/署名修订。"""
    cr.sync_disputes(db)
    db.commit()
    persons = list(db.scalars(select(Person).order_by(Person.id)).all())
    contracts = list(db.scalars(select(CreditContract).order_by(CreditContract.id)).all())
    contributions = list(db.scalars(select(Contribution).order_by(Contribution.id)).all())
    disputes = list(db.scalars(select(CreditDispute).order_by(CreditDispute.id)).all())
    groups = list(db.scalars(select(JobGroup).order_by(JobGroup.group_order)).all())
    confirmations = list(db.scalars(
        select(NameConfirmation).order_by(NameConfirmation.created_at, NameConfirmation.id)).all())
    edit_lists = list(db.scalars(select(EditList).order_by(EditList.version)).all())
    rolls = list(db.scalars(select(CreditRoll).order_by(CreditRoll.version)).all())
    adopted = cr.adopted_edit_list(db)
    return {
        "persons": [ser.person_out(p, db) for p in persons],
        "contracts": [ser.contract_out(c, db) for c in contracts],
        "contributions": [ser.contribution_out(c, db) for c in contributions],
        "candidates": cr.derive_candidates(db),
        "disputes": [ser.dispute_out(d, db) for d in disputes],
        "job_groups": [ser.job_group_out(g, db) for g in groups],
        "name_confirmations": [ser.name_confirmation_out(n, db) for n in confirmations],
        "edit_lists": [ser.edit_list_out(el, db) for el in edit_lists],
        "adopted_edit_list_id": adopted.id if adopted else None,
        "rolls": [ser.roll_out(r, db) for r in rolls],
        "clock_minutes": cr.clock_minutes(db),
    }


@router.post("/credits/contributions", status_code=201)
def create_contribution(body: ContributionIn, db: Session = Depends(get_db),
                        user: User = Depends(require_roles("ad", "script"))):
    c = cr.register_contribution(
        db, user, person_id=body.person_id, contract_id=body.contract_id,
        take_id=body.take_id, start_sec=body.start_sec, end_sec=body.end_sec, note=body.note,
    )
    db.commit()
    return ser.contribution_out(c, db)


@router.post("/credits/names/confirm", status_code=201)
def confirm_name(body: NameConfirmIn, db: Session = Depends(get_db),
                 user: User = Depends(current_user)):
    """本人确认公开姓名（引擎内强制：仅本人账号；他人代办 403）。"""
    nc = cr.confirm_name(db, user, body.person_id, body.name_text, body.note)
    db.commit()
    return ser.name_confirmation_out(nc, db)


@router.post("/credits/disputes/{dispute_id}/resolve")
def resolve_dispute(dispute_id: int, body: DisputeResolveIn, db: Session = Depends(get_db),
                    user: User = Depends(require_roles("producer"))):
    d = db.get(CreditDispute, dispute_id)
    if d is None:
        from fastapi import HTTPException
        raise HTTPException(404, "争议不存在")
    cr.resolve_dispute(db, d, user, body.action, body.note)
    db.commit()
    return ser.dispute_out(d, db)


@router.post("/credits/order-plan")
def approve_order_plan(body: OrderPlanIn, db: Session = Depends(get_db),
                       user: User = Depends(require_roles("producer"))):
    result = cr.approve_order_plan(db, user, body.group_orders, body.seq_updates)
    db.commit()
    return result


@router.post("/edit/lists", status_code=201)
def create_edit_list(body: EditListIn, db: Session = Depends(get_db),
                     user: User = Depends(require_roles("ad", "producer"))):
    el = cr.create_edit_list(db, user, body.entries, body.note)
    db.commit()
    return ser.edit_list_out(el, db)


@router.post("/edit/lists/{edit_list_id}/adopt")
def adopt_edit_list(edit_list_id: int, db: Session = Depends(get_db),
                    user: User = Depends(require_roles("producer"))):
    el = cr.adopt_edit_list(db, user, edit_list_id)
    db.commit()
    return ser.edit_list_out(el, db)


@router.post("/credits/rolls/adopt", status_code=201)
def adopt_roll(body: RollAdoptIn, db: Session = Depends(get_db),
               user: User = Depends(require_roles("producer"))):
    roll = cr.adopt_roll(db, user, body.note)
    db.commit()
    return ser.roll_out(roll, db)
