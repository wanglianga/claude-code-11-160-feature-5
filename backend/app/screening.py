"""实际放映交付引擎（feature 5 的交付半边）——采用【自足放映对象】协议。

协议要点（系统内唯一实现的生成协议）：
- 正片 20 张带采用条次标记的占位页 + 片尾 2 张真实渲染姓名页，制备为一个
  不可分的自足放映对象；放映点只核装一份即可从头播到完整片尾，不必额外取得组件。
- 每页制备占 1 个可推进逻辑分钟（共 22 分钟）；传输与校验不占制备时间，但校验
  动作实际执行并留痕。三个既有放映点只直接打开自足对象，本协议无播放器部署工作
  （组件路线的 15 点位工作分钟在本系统不存在，仅在页面计时列示对比）。
- 放映对象在开始制备时固定输入（剪辑清单 + 署名修订快照）；姓名变化后不局部改它，
  姓名改一字也要重新制备整份并重新三点交付（22 ≤ 30 逻辑分钟时限内）。
- 缺片尾页的对象必须被拒（不能只播正片）；旧完整对象仍可明确标旧版播放，不能冒
  新署名；已离线取得的旧对象不可远程收回；更正另建交付，不覆盖已投放对象与放映事实。
"""
from __future__ import annotations

import hashlib
import json

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import credits as cr
from .models import (
    Correction,
    CreditLine,
    CreditRoll,
    Delivery,
    EditList,
    LogicalClock,
    NameConfirmation,
    Person,
    Playback,
    PrepJob,
    ScreeningObject,
    ScreeningPoint,
    User,
)

FEATURE_PAGES = 20
CREDITS_PAGES = 2
PAGE_MINUTES = 1                 # 每页 1 个可推进逻辑分钟
CORRECTION_LIMIT_MIN = 30        # 姓名更正交到可放状态的时限
POINT_CODES = ("east", "west", "north")


class ScreeningError(HTTPException):
    def __init__(self, status_code: int, detail: str, payload: dict | None = None):
        super().__init__(status_code=status_code, detail=detail)
        self.payload = payload or {}


# ---------------------------------------------------------------- 逻辑时钟

def clock(db: Session) -> LogicalClock:
    c = db.get(LogicalClock, 1)
    if c is None:
        c = LogicalClock(id=1, minutes=0)
        db.add(c)
        db.flush()
    return c


def advance_clock(db: Session, minutes: int, actor: User | None = None) -> dict:
    """推进逻辑时钟；完成到期的制备任务（放映对象转为可交付）。"""
    if minutes <= 0 or minutes > 240:
        raise ScreeningError(422, "推进分钟数须在 1–240 之间")
    c = clock(db)
    c.minutes += minutes
    completed = []
    for job in db.scalars(select(PrepJob).where(PrepJob.status == "running")).all():
        if job.finish_min <= c.minutes:
            job.status = "done"
            obj = db.scalar(select(ScreeningObject).where(ScreeningObject.prep_job_id == job.id))
            if obj is not None:
                obj.status = "ready"
                obj.ready_min = job.finish_min
                completed.append({"prep_job_id": job.id, "object_id": obj.id,
                                  "version_no": obj.version_no, "ready_min": obj.ready_min})
    db.flush()
    sync_corrections(db)
    return {"minutes": c.minutes, "completed": completed}


# ---------------------------------------------------------------- 制备（22 页自足对象）

def _build_feature_pages(db: Session, edit_list_id: int) -> list[dict]:
    """20 张正片占位页：把采用清单的秒段时间线均分到 20 页，每页标注覆盖的采用条次。"""
    segs = cr.used_segments(db, edit_list_id)
    total = sum(s["end"] - s["start"] for s in segs)
    pages = []
    for k in range(1, FEATURE_PAGES + 1):
        lo = total * (k - 1) / FEATURE_PAGES
        hi = total * k / FEATURE_PAGES
        markers = []
        cursor = 0.0
        for s in segs:
            dur = s["end"] - s["start"]
            seg_lo, seg_hi = cursor, cursor + dur
            cursor = seg_hi
            if seg_hi > lo and seg_lo < hi:  # 本页时间片与该采用段相交
                markers.append({
                    "take_code": s["take_code"],
                    "use_range": [s["start"], s["end"]],
                    "entry_seq": s["seq"],
                    "label": s["label"],
                })
        pages.append({
            "page": k, "kind": "feature",
            "title": f"正片占位页 {k}/{FEATURE_PAGES}",
            "timeline_window": [round(lo, 2), round(hi, 2)],
            "take_markers": markers,
        })
    return pages


def _build_credits_pages(db: Session, roll_id: int) -> list[dict]:
    """2 张片尾页：真实渲染署名修订中的姓名文字（按工种组序 + 组内序号）。"""
    roll = db.get(CreditRoll, roll_id)
    lines = list(db.scalars(
        select(CreditLine).where(CreditLine.roll_id == roll_id)
        .order_by(CreditLine.group_order, CreditLine.seq_in_group, CreditLine.id)
    ).all())
    half = (len(lines) + 1) // 2
    pages = []
    for idx, chunk in enumerate((lines[:half], lines[half:])):
        pages.append({
            "page": FEATURE_PAGES + idx + 1, "kind": "credits",
            "title": f"片尾署名页 {idx + 1}/{CREDITS_PAGES}（修订 v{roll.version if roll else '?'}）",
            "lines": [{
                "name_text": ln.name_text,
                "job_title": ln.job_title,
                "job_group_id": ln.job_group_id,
                "person_id": ln.person_id,
                "basis": ln.basis,
            } for ln in chunk],
        })
    return pages


def _hash_pages(pages: list[dict]) -> str:
    blob = json.dumps(pages, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def start_prep(db: Session, user: User, roll_id: int) -> PrepJob:
    """开始正式制备：输入（剪辑清单 + 署名修订）在此刻固定快照，之后不再局部改写。"""
    roll = db.get(CreditRoll, roll_id)
    if roll is None or roll.status != "adopted":
        raise ScreeningError(409, "只能对当前正式采用的署名修订进行制备")
    existing = db.scalar(select(PrepJob).where(PrepJob.roll_id == roll_id))
    if existing is not None:
        raise ScreeningError(409, f"署名修订 v{roll.version} 已有制备任务 #{existing.id}，不重复制备")
    c = clock(db)
    job = PrepJob(
        roll_id=roll.id, edit_list_id=roll.edit_list_id,
        start_min=c.minutes, finish_min=c.minutes + (FEATURE_PAGES + CREDITS_PAGES) * PAGE_MINUTES,
        page_count=FEATURE_PAGES + CREDITS_PAGES, created_by=user.id,
    )
    db.add(job)
    db.flush()

    pages = _build_feature_pages(db, roll.edit_list_id) + _build_credits_pages(db, roll.id)
    version_no = (db.scalar(select(ScreeningObject.version_no).order_by(
        ScreeningObject.version_no.desc())) or 0) + 1
    obj = ScreeningObject(
        version_no=version_no, prep_job_id=job.id, roll_id=roll.id, edit_list_id=roll.edit_list_id,
        pages=pages, content_hash=_hash_pages(pages),
        feature_pages=FEATURE_PAGES, credits_pages=CREDITS_PAGES,
        status="preparing", created_min=c.minutes,
    )
    db.add(obj)
    db.flush()
    return job


# ---------------------------------------------------------------- 投递 / 接收 / 校验 / 安装

def deliver_object(db: Session, object_id: int, point_ids: list[int] | None = None,
                   tamper: str = "none") -> list[Delivery]:
    """把一个自足对象投到放映点（默认三点）。tamper=missing_credits 模拟传输缺片尾页。"""
    obj = db.get(ScreeningObject, object_id)
    if obj is None or obj.status != "ready":
        raise ScreeningError(409, "放映对象尚未制备完成，不能投递")
    if tamper not in ("none", "missing_credits"):
        raise ScreeningError(422, "tamper 仅支持 none / missing_credits（模拟传输缺片尾页）")
    points = list(db.scalars(select(ScreeningPoint).order_by(ScreeningPoint.id)).all())
    if point_ids:
        points = [p for p in points if p.id in point_ids]
    if not points:
        raise ScreeningError(404, "没有可投递的放映点")
    now_min = clock(db).minutes
    out = []
    for p in points:
        d = Delivery(object_id=obj.id, point_id=p.id, status="sent",
                     tamper=tamper, sent_min=now_min)
        db.add(d)
        out.append(d)
    db.flush()
    return out


def receive_delivery(db: Session, delivery: Delivery) -> Delivery:
    if delivery.status != "sent":
        raise ScreeningError(409, f"投递 #{delivery.id} 当前状态 {delivery.status}，不能重复接收")
    delivery.status = "received"
    delivery.received_min = clock(db).minutes
    db.flush()
    return delivery


def verify_delivery(db: Session, delivery: Delivery) -> Delivery:
    """放映点实际执行校验：页数构成、完整哈希、版本配对、自足性。任一不过即拒收。"""
    if delivery.status not in ("received", "sent"):
        raise ScreeningError(409, f"投递 #{delivery.id} 当前状态 {delivery.status}，不能校验")
    if delivery.status == "sent":
        receive_delivery(db, delivery)
    obj = db.get(ScreeningObject, delivery.object_id)
    log: list[dict] = []

    # 传输中实际到达的页（tamper=missing_credits 时片尾 2 页缺失）
    received_pages = list(obj.pages)
    if delivery.tamper == "missing_credits":
        received_pages = [p for p in received_pages if p.get("kind") != "credits"]

    # 1) 页数与构成：必须是 20 正片 + 2 片尾的完整自足整体
    n_feature = sum(1 for p in received_pages if p.get("kind") == "feature")
    n_credits = sum(1 for p in received_pages if p.get("kind") == "credits")
    ok_pages = n_feature == FEATURE_PAGES and n_credits == CREDITS_PAGES
    log.append({
        "check": "页数与构成", "passed": ok_pages,
        "detail": (f"收到正片 {n_feature}/{FEATURE_PAGES} 页、片尾 {n_credits}/{CREDITS_PAGES} 页"
                   + ("" if ok_pages else "；片尾缺件，不能只播正片")),
    })

    # 2) 完整性：到达页的重算哈希须与制备时内容哈希一致
    ok_hash = _hash_pages(received_pages) == obj.content_hash
    log.append({
        "check": "完整性哈希", "passed": ok_hash,
        "detail": ("到达内容重算哈希与制备快照一致"
                   if ok_hash else "到达内容与制备快照哈希不一致（缺页或损坏）"),
    })

    # 3) 版本配对：对象引用的署名修订与剪辑清单须为同一次正式采用的配对
    roll = db.get(CreditRoll, obj.roll_id)
    ok_pair = roll is not None and roll.edit_list_id == obj.edit_list_id
    log.append({
        "check": "版本配对", "passed": ok_pair,
        "detail": (f"署名修订 v{roll.version if roll else '?'} × 剪辑清单 v"
                   f"{db.get(EditList, obj.edit_list_id).version if db.get(EditList, obj.edit_list_id) else '?'}"
                   " 为同一次采用配对" if ok_pair else "署名修订与剪辑清单不配对"),
    })

    # 4) 自足性：对象内嵌全部 22 页，无需任何外部组件
    ok_self = len(obj.pages) == FEATURE_PAGES + CREDITS_PAGES
    log.append({
        "check": "自足性", "passed": ok_self,
        "detail": "对象为不可分自足整体，放映点核装一份即可从头播到完整片尾"
                  if ok_self else "对象页数不完整，非自足",
    })

    delivery.verify_log = log
    delivery.verified_min = clock(db).minutes
    if all(item["passed"] for item in log):
        delivery.status = "verified"
    else:
        delivery.status = "rejected"
        failed = "；".join(item["detail"] for item in log if not item["passed"])
        delivery.reject_reason = f"校验未通过，拒绝安装：{failed}"
    db.flush()
    return delivery


def install_delivery(db: Session, delivery: Delivery) -> Delivery:
    """核装：放映点把校验通过的对象装为当前可放版本；旧版本明确标旧版但保留可播。"""
    if delivery.status != "verified":
        raise ScreeningError(409, f"投递 #{delivery.id} 未通过校验（{delivery.status}），不能安装")
    point = db.get(ScreeningPoint, delivery.point_id)
    now_min = clock(db).minutes
    # 该点此前已安装的其它投递转为 superseded（旧对象本身保留，不远程收回）
    for other in db.scalars(select(Delivery).where(
        Delivery.point_id == point.id, Delivery.status == "installed", Delivery.id != delivery.id
    )).all():
        other.status = "superseded"
    point.installed_object_id = delivery.object_id
    delivery.status = "installed"
    delivery.installed_min = now_min
    db.flush()
    sync_corrections(db)
    return delivery


# ---------------------------------------------------------------- 实际放映

def latest_ready_object(db: Session) -> ScreeningObject | None:
    return db.scalar(select(ScreeningObject).where(ScreeningObject.status == "ready")
                     .order_by(ScreeningObject.version_no.desc()))


def play_point(db: Session, point_id: int) -> Playback:
    """放映机实际播放：从正片第 1 页逐页播到片尾最后一页，记录观众实际看到的名字。"""
    point = db.get(ScreeningPoint, point_id)
    if point is None:
        raise ScreeningError(404, "放映点不存在")
    if not point.installed_object_id:
        raise ScreeningError(409, f"{point.name} 尚未核装任何放映对象，不能放映")
    obj = db.get(ScreeningObject, point.installed_object_id)
    if obj is None or obj.status != "ready":
        raise ScreeningError(409, "已安装对象不可用")

    pages_played: list[int] = []
    names_seen: list[dict] = []
    for page in obj.pages:  # 逐页播放：正片 → 片尾
        pages_played.append(page["page"])
        if page.get("kind") == "credits":
            for ln in page.get("lines", []):
                names_seen.append({
                    "name_text": ln["name_text"], "job_title": ln["job_title"],
                    "person_id": ln["person_id"], "page": page["page"],
                })
    latest = latest_ready_object(db)
    pb = Playback(
        point_id=point.id, object_id=obj.id, started_min=clock(db).minutes,
        pages_played=pages_played, names_seen=names_seen,
        is_current=(latest is not None and obj.version_no == latest.version_no),
    )
    db.add(pb)
    db.flush()
    return pb


def trace_playback(db: Session, playback: Playback) -> dict:
    """观众实际看到的名字 → 回查所用剪辑、合同依据与本人确认。"""
    obj = db.get(ScreeningObject, playback.object_id)
    roll = db.get(CreditRoll, obj.roll_id) if obj else None
    edit = db.get(EditList, obj.edit_list_id) if obj else None
    lines = {
        ln.person_id: ln
        for ln in db.scalars(select(CreditLine).where(CreditLine.roll_id == obj.roll_id)).all()
    } if obj else {}
    traces = []
    for seen in playback.names_seen:
        ln = lines.get(seen["person_id"])
        person = db.get(Person, seen["person_id"])
        nc = db.get(NameConfirmation, ln.name_confirmation_id) if ln else None
        from .models import CreditContract
        ct = db.get(CreditContract, ln.contract_id) if ln else None
        traces.append({
            "name_text": seen["name_text"],
            "job_title": seen["job_title"],
            "page": seen["page"],
            "person_code": person.code if person else None,
            "contract": {
                "contract_no": ct.contract_no, "basis": ct.basis,
                "clause_text": ct.clause_text, "seq_in_group": ct.seq_in_group,
            } if ct else None,
            "evidence": ln.evidence if ln else [],
            "name_confirmation": {
                "id": nc.id, "name_text": nc.name_text,
                "confirmed_by": nc.confirmed_by, "created_at": nc.created_at.isoformat(),
            } if nc else None,
            "edit_list_version": edit.version if edit else None,
            "roll_version": roll.version if roll else None,
            "object_version": obj.version_no if obj else None,
        })
    return {
        "playback_id": playback.id,
        "object_version": obj.version_no if obj else None,
        "is_current": playback.is_current,
        "names": traces,
    }


# ---------------------------------------------------------------- 更正周期（30 逻辑分钟）

def sync_corrections(db: Session) -> None:
    """重核更正周期：链接承载更正的署名修订/对象；三点全部核装后交到可放状态。"""
    now_min = clock(db).minutes
    for corr in db.scalars(select(Correction).where(Correction.status == "open")).all():
        # 1) 找到包含更正后姓名的正式采用修订
        if corr.roll_id is None and corr.kind == "name":
            rolls = list(db.scalars(select(CreditRoll).where(CreditRoll.status == "adopted")).all())
            for roll in rolls:
                line = db.scalar(select(CreditLine).where(
                    CreditLine.roll_id == roll.id, CreditLine.person_id == corr.person_id))
                if line is not None and line.name_text == corr.new_text:
                    corr.roll_id = roll.id
                    break
        # 2) 该修订的已就绪对象
        if corr.roll_id is not None and corr.object_id is None:
            obj = db.scalar(select(ScreeningObject).where(
                ScreeningObject.roll_id == corr.roll_id, ScreeningObject.status == "ready"))
            if obj is not None:
                corr.object_id = obj.id
        # 3) 三点全部核装该对象 → 交到可放状态
        if corr.object_id is not None:
            installed = list(db.scalars(select(Delivery).where(
                Delivery.object_id == corr.object_id, Delivery.status == "installed")).all())
            point_ids = {d.point_id for d in installed}
            all_points = list(db.scalars(select(ScreeningPoint)).all())
            if len(point_ids) >= len(all_points) and all_points:
                corr.playable_min = max(d.installed_min or now_min for d in installed)
                corr.status = "playable"
    db.flush()


def correction_view(db: Session, corr: Correction) -> dict:
    now_min = clock(db).minutes
    overdue = (corr.status == "open" and now_min > corr.deadline_min) or (
        corr.status == "playable" and (corr.playable_min or 0) > corr.deadline_min)
    used = (corr.playable_min - corr.ready_min) if corr.playable_min is not None else None
    return {
        "id": corr.id, "kind": corr.kind, "person_id": corr.person_id,
        "summary": corr.summary, "old_text": corr.old_text, "new_text": corr.new_text,
        "ready_min": corr.ready_min, "deadline_min": corr.deadline_min,
        "playable_min": corr.playable_min, "status": corr.status,
        "used_minutes": used, "within_limit": used is not None and used <= CORRECTION_LIMIT_MIN,
        "overdue": overdue, "roll_id": corr.roll_id, "object_id": corr.object_id,
        "created_at": corr.created_at.isoformat(),
    }
