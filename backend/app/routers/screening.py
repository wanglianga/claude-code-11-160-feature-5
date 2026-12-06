"""实际放映交付 API（自足放映对象协议）：逻辑时钟、正式制备、三点投递/核装、实际放映、更正台账。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import screening as sc
from .. import serializers as ser
from ..db import get_db
from ..deps import current_user, require_roles
from ..models import (
    Correction,
    Delivery,
    Playback,
    PrepJob,
    ScreeningObject,
    ScreeningPoint,
    User,
)

router = APIRouter(prefix="/api/screening", tags=["screening"])


class AdvanceIn(BaseModel):
    minutes: int = Field(gt=0, le=240)


class PrepIn(BaseModel):
    roll_id: int


class DeliverIn(BaseModel):
    point_ids: list[int] | None = None
    tamper: str = "none"


@router.get("/state")
def screening_state(db: Session = Depends(get_db), _: User = Depends(current_user)):
    """交付总览：逻辑时钟、制备任务、放映对象、三个放映点、更正周期台账与协议说明。"""
    jobs = list(db.scalars(select(PrepJob).order_by(PrepJob.id)).all())
    objects = list(db.scalars(select(ScreeningObject).order_by(ScreeningObject.version_no)).all())
    points = list(db.scalars(select(ScreeningPoint).order_by(ScreeningPoint.id)).all())
    corrections = list(db.scalars(select(Correction).order_by(Correction.id)).all())
    return {
        "clock_minutes": sc.clock(db).minutes,
        "protocol": {
            "kind": "self_contained",
            "label": "自足放映对象协议（系统内唯一实现的生成协议）",
            "feature_pages": sc.FEATURE_PAGES,
            "credits_pages": sc.CREDITS_PAGES,
            "page_minutes": sc.PAGE_MINUTES,
            "prep_total_minutes": (sc.FEATURE_PAGES + sc.CREDITS_PAGES) * sc.PAGE_MINUTES,
            "correction_limit_minutes": sc.CORRECTION_LIMIT_MIN,
            "player_deployment_minutes": 0,
            "component_route_deployment_minutes": 15,
            "notes": [
                "正片 20 页 + 片尾 2 页制备为一个不可分自足对象，放映点核装一份即可从头播到完整片尾。",
                "每页制备占 1 个可推进逻辑分钟；传输与校验不占制备时间，校验动作实际执行。",
                "放映对象在开始制备时固定输入；姓名改一字须重新制备整份并重新三点交付。",
                "三个既有放映点只直接打开自足对象：本协议无播放器部署工作（组件路线初次需 15 点位工作分钟，仅在此列示对比）。",
                "缺片尾页的对象必须被拒；旧完整对象仍可明确标旧版播放，不能冒新署名，不可远程收回。",
            ],
        },
        "prep_jobs": [ser.prep_job_out(j, db) for j in jobs],
        "objects": [ser.object_out(o, db) for o in objects],
        "points": [ser.point_out(p, db) for p in points],
        "corrections": [sc.correction_view(db, c) for c in corrections],
    }


@router.post("/clock/advance")
def advance_clock(body: AdvanceIn, db: Session = Depends(get_db),
                  user: User = Depends(require_roles("ad", "producer"))):
    result = sc.advance_clock(db, body.minutes, user)
    db.commit()
    return result


@router.post("/preps", status_code=201)
def start_prep(body: PrepIn, db: Session = Depends(get_db),
               user: User = Depends(require_roles("producer"))):
    job = sc.start_prep(db, user, body.roll_id)
    db.commit()
    return ser.prep_job_out(job, db)


@router.post("/objects/{object_id}/deliver", status_code=201)
def deliver(object_id: int, body: DeliverIn, db: Session = Depends(get_db),
            user: User = Depends(require_roles("ad", "producer"))):
    deliveries = sc.deliver_object(db, object_id, body.point_ids, body.tamper)
    db.commit()
    return [ser.delivery_out(d, db) for d in deliveries]


def _delivery_or_404(db: Session, delivery_id: int) -> Delivery:
    d = db.get(Delivery, delivery_id)
    if d is None:
        raise HTTPException(404, "投递记录不存在")
    return d


@router.post("/deliveries/{delivery_id}/receive")
def receive(delivery_id: int, db: Session = Depends(get_db), _: User = Depends(current_user)):
    d = sc.receive_delivery(db, _delivery_or_404(db, delivery_id))
    db.commit()
    return ser.delivery_out(d, db)


@router.post("/deliveries/{delivery_id}/verify")
def verify(delivery_id: int, db: Session = Depends(get_db), _: User = Depends(current_user)):
    d = sc.verify_delivery(db, _delivery_or_404(db, delivery_id))
    db.commit()
    return ser.delivery_out(d, db)


@router.post("/deliveries/{delivery_id}/install")
def install(delivery_id: int, db: Session = Depends(get_db), _: User = Depends(current_user)):
    d = sc.install_delivery(db, _delivery_or_404(db, delivery_id))
    db.commit()
    return ser.delivery_out(d, db)


@router.post("/points/{point_id}/play", status_code=201)
def play(point_id: int, db: Session = Depends(get_db), _: User = Depends(current_user)):
    pb = sc.play_point(db, point_id)
    db.commit()
    return ser.playback_out(pb, db)


@router.get("/playbacks/{playback_id}/trace")
def trace(playback_id: int, db: Session = Depends(get_db), _: User = Depends(current_user)):
    pb = db.get(Playback, playback_id)
    if pb is None:
        raise HTTPException(404, "放映记录不存在")
    return sc.trace_playback(db, pb)
