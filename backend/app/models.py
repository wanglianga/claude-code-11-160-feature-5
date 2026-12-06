"""片场连续性系统的数据模型。

设计要点：
- 剧情场次(Scene)按 story_order 表达故事先后；拍摄日(ShootDay)的 date 与故事顺序无关。
- 场次下可有多个剧情状态(StoryState，如伤前/伤后)；连续性要求(Requirement)绑定具体状态。
- 镜头(Shot)明确属于某个场次 + 某个剧情状态；条次(Take)由每次开/停机独立产生，只追加不改写。
- 确认(Confirmation)属于某个拍摄日（今天的实际布置），不跨日沿用；变化登记(SetupChange)
  驱动确认失效与传播；例外(ContinuityException)精确到 镜头×要求。
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def now() -> datetime:
    return datetime.now()


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(64))
    # ad=导演助理 director=导演 script=场记 wardrobe=服装造型 props=道具
    # producer=制片（署名/交付裁决） person=演职员本人（确认自己的公开姓名）
    role: Mapped[str] = mapped_column(String(32), index=True)
    dept: Mapped[str | None] = mapped_column(String(32), nullable=True)
    password_salt: Mapped[str] = mapped_column(String(64))
    password_hash: Mapped[str] = mapped_column(String(128))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # 演职员本人账号关联的自然人（与公开姓名分开）；剧组职能账号为 None
    person_id: Mapped[int | None] = mapped_column(ForeignKey("persons.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    tokens: Mapped[list["AuthToken"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class AuthToken(Base):
    __tablename__ = "auth_tokens"

    token: Mapped[str] = mapped_column(String(128), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    expires_at: Mapped[datetime] = mapped_column(DateTime)

    user: Mapped[User] = relationship(back_populates="tokens")


class Character(Base):
    __tablename__ = "characters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(64))
    profile: Mapped[str] = mapped_column(Text, default="")


class Scene(Base):
    """剧情场次：story_order 决定故事先后，与拍摄日期无关。"""

    __tablename__ = "scenes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True)  # S01
    title: Mapped[str] = mapped_column(String(128))
    story_order: Mapped[int] = mapped_column(Integer, unique=True)
    location: Mapped[str] = mapped_column(String(128), default="")
    time_label: Mapped[str] = mapped_column(String(64), default="")  # 夜 / 次日清晨
    synopsis: Mapped[str] = mapped_column(Text, default="")
    script_text: Mapped[str] = mapped_column(Text, default="")  # 虚构剧本本场正文
    reference_image: Mapped[str | None] = mapped_column(String(255), nullable=True)

    states: Mapped[list["StoryState"]] = relationship(
        back_populates="scene", cascade="all, delete-orphan", order_by="StoryState.story_order"
    )
    requirements: Mapped[list["ContinuityRequirement"]] = relationship(
        back_populates="scene", cascade="all, delete-orphan"
    )
    shots: Mapped[list["Shot"]] = relationship(back_populates="scene")


class StoryState(Base):
    """场次内的剧情状态版本，例如 伤前 / 伤后；同一场次两种状态都要能建立和拍摄。"""

    __tablename__ = "story_states"
    __table_args__ = (UniqueConstraint("scene_id", "code", name="uq_state_scene_code"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    scene_id: Mapped[int] = mapped_column(ForeignKey("scenes.id"), index=True)
    code: Mapped[str] = mapped_column(String(32))  # PRE / POST / MAIN
    label: Mapped[str] = mapped_column(String(64))  # 伤前 / 伤后 / 基准
    story_order: Mapped[int] = mapped_column(Integer, default=1)
    description: Mapped[str] = mapped_column(Text, default="")

    scene: Mapped[Scene] = relationship(back_populates="states")


class Asset(Base):
    """可被登记变化、可跨场共用的现场实物/造型载体（道具、服装、角色造型状态）。"""

    __tablename__ = "assets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(128))
    kind: Mapped[str] = mapped_column(String(16))  # prop / costume / character
    owner_dept: Mapped[str] = mapped_column(String(32))  # props / wardrobe
    shared: Mapped[bool] = mapped_column(Boolean, default=False)  # 同一道具跨场共用
    description: Mapped[str] = mapped_column(Text, default="")
    reference_image: Mapped[str | None] = mapped_column(String(255), nullable=True)


class ContinuityRequirement(Base):
    """连续性要求：按 场次 × 剧情状态 列出角色/衣装/道具/动作关系。"""

    __tablename__ = "continuity_requirements"
    __table_args__ = (
        UniqueConstraint("scene_id", "state_id", "code", name="uq_req_scene_state_code"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    scene_id: Mapped[int] = mapped_column(ForeignKey("scenes.id"), index=True)
    state_id: Mapped[int] = mapped_column(ForeignKey("story_states.id"), index=True)
    code: Mapped[str] = mapped_column(String(32))  # R01 ...
    category: Mapped[str] = mapped_column(String(16))  # character / costume / prop / action
    title: Mapped[str] = mapped_column(String(200))  # 短标题
    detail: Mapped[str] = mapped_column(Text, default="")  # 完整要求
    owner_dept: Mapped[str] = mapped_column(String(32))  # 负责确认的部门
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    reference_image: Mapped[str | None] = mapped_column(String(255), nullable=True)
    character_id: Mapped[int | None] = mapped_column(ForeignKey("characters.id"), nullable=True)
    asset_id: Mapped[int | None] = mapped_column(ForeignKey("assets.id"), nullable=True)

    scene: Mapped[Scene] = relationship(back_populates="requirements")
    asset: Mapped[Asset | None] = relationship()
    character: Mapped[Character | None] = relationship()


class ShootDay(Base):
    """拍摄日：日期是现场工作日，独立于剧情故事顺序。"""

    __tablename__ = "shoot_days"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    date: Mapped[str] = mapped_column(String(16), index=True)  # YYYY-MM-DD
    label: Mapped[str] = mapped_column(String(128))
    status: Mapped[str] = mapped_column(String(16), default="active")  # active / closed
    note: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class Shot(Base):
    """镜头计划：明确属于某个场次与剧情状态；实际开拍顺序可不按故事顺序。"""

    __tablename__ = "shots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    scene_id: Mapped[int] = mapped_column(ForeignKey("scenes.id"), index=True)
    state_id: Mapped[int] = mapped_column(ForeignKey("story_states.id"), index=True)
    code: Mapped[str] = mapped_column(String(64), unique=True)  # S03-PRE-01
    seq: Mapped[int] = mapped_column(Integer, default=1)
    shot_size: Mapped[str] = mapped_column(String(32), default="中景")  # 景别
    description: Mapped[str] = mapped_column(Text, default="")
    planned_order: Mapped[int] = mapped_column(Integer, default=0)  # 拍摄日计划顺序（现场调度）
    status: Mapped[str] = mapped_column(String(16), default="planned")  # planned / shot
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    scene: Mapped[Scene] = relationship(back_populates="shots")
    state: Mapped[StoryState] = relationship()
    takes: Mapped[list["Take"]] = relationship(back_populates="shot", cascade="all, delete-orphan")


class Take(Base):
    """条次：每次开机→停机独立一条；重拍新增条次，绝不覆盖失败条次。"""

    __tablename__ = "takes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    shot_id: Mapped[int] = mapped_column(ForeignKey("shots.id"), index=True)
    day_id: Mapped[int] = mapped_column(ForeignKey("shoot_days.id"), index=True)
    take_no: Mapped[int] = mapped_column(Integer, default=1)  # 该镜头内第几“条”
    code: Mapped[str] = mapped_column(String(96), unique=True)  # S03-PRE-01-T1
    operator_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)

    started_at: Mapped[datetime] = mapped_column(DateTime)
    stopped_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # recording=已开机未停机；stopped=已停机
    status: Mapped[str] = mapped_column(String(16), default="recording", index=True)

    actual_performance: Mapped[str] = mapped_column(Text, default="")  # 实际表演
    usable_range: Mapped[str] = mapped_column(Text, default="")  # 可用范围
    deviation: Mapped[str] = mapped_column(Text, default="")  # 偏差记录
    verdict: Mapped[str] = mapped_column(String(16), default="recorded")
    # recorded / usable / retake / failed
    review_status: Mapped[str] = mapped_column(String(16), default="normal", index=True)
    # normal / pending_review / cleared / reshoot
    review_note: Mapped[str] = mapped_column(Text, default="")
    exception_snapshot: Mapped[list] = mapped_column(JSON, default=list)  # 开拍时适用的例外快照

    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    shot: Mapped[Shot] = relationship(back_populates="takes")
    notes: Mapped[list["FieldNote"]] = relationship(back_populates="take", cascade="all, delete-orphan")


class Confirmation(Base):
    """部门对“本次拍摄日实际布置”的逐项确认（一条 = 某部门某人对某要求的一次当前表态）。"""

    __tablename__ = "confirmations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    day_id: Mapped[int] = mapped_column(ForeignKey("shoot_days.id"), index=True)
    requirement_id: Mapped[int] = mapped_column(ForeignKey("continuity_requirements.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    result: Mapped[str] = mapped_column(String(16))  # confirmed / mismatch
    note: Mapped[str] = mapped_column(Text, default="")
    image_url: Mapped[str | None] = mapped_column(String(255), nullable=True)  # 现场示意/照片URL（可选）
    evidence_kind: Mapped[str] = mapped_column(String(16), default="on_site")  # on_site=新观察
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)


class SetupChange(Base):
    """部门预先登记的现场变化（也用于补登漏报）。变化传播到绑定同一 Asset 的全部要求。"""

    __tablename__ = "setup_changes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    day_id: Mapped[int] = mapped_column(ForeignKey("shoot_days.id"), index=True)
    asset_id: Mapped[int | None] = mapped_column(ForeignKey("assets.id"), nullable=True, index=True)
    requirement_id: Mapped[int | None] = mapped_column(
        ForeignKey("continuity_requirements.id"), nullable=True, index=True
    )
    registered_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    kind: Mapped[str] = mapped_column(String(32), default="adjust")
    # replace / move / adjust / damage / restore / late_report
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    before_desc: Mapped[str] = mapped_column(Text, default="")
    after_desc: Mapped[str] = mapped_column(Text, default="")
    occurred_at: Mapped[datetime] = mapped_column(DateTime)  # 实物实际变化时间
    registered_at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)
    reported_late: Mapped[bool] = mapped_column(Boolean, default=False)  # 漏报后补登
    found_note: Mapped[str] = mapped_column(Text, default="")  # 发现漏报时的现场说明
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class ContinuityException(Base):
    """导演批准的连续性例外：严格限定 镜头 × 要求，带具体理由；不做全场永久免检。"""

    __tablename__ = "continuity_exceptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    shot_id: Mapped[int] = mapped_column(ForeignKey("shots.id"), index=True)
    requirement_id: Mapped[int] = mapped_column(
        ForeignKey("continuity_requirements.id"), index=True
    )
    director_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    reason: Mapped[str] = mapped_column(Text)  # 具体理由（≥10 字）
    scope_note: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(16), default="active")  # active / revoked
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    revoke_reason: Mapped[str] = mapped_column(Text, default="")


class FieldNote(Base):
    """现场说明：场记偏差说明、漏报补说明、复核意见等，追加保留。"""

    __tablename__ = "field_notes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    day_id: Mapped[int] = mapped_column(ForeignKey("shoot_days.id"), index=True)
    take_id: Mapped[int | None] = mapped_column(ForeignKey("takes.id"), nullable=True, index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    kind: Mapped[str] = mapped_column(String(32), default="on_site")
    # on_site / late_report / review / system
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    take: Mapped[Take | None] = relationship(back_populates="notes")


class EventLog(Base):
    """操作审计/时间线，供演示报告与活动流使用。"""

    __tablename__ = "event_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    day_id: Mapped[int | None] = mapped_column(ForeignKey("shoot_days.id"), nullable=True, index=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(64), index=True)
    detail: Mapped[str] = mapped_column(Text, default="")
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)


# =====================================================================
#  Feature 5：演职员署名核对 与 实际放映交付（自足放映对象协议）
#
#  设计边界：
#  - 自然人身份(Person)、本人确认的公开姓名(NameConfirmation)、角色工种
#    (JobGroup/CreditContract.job_title)、虚构合同依据(CreditContract) 四者分开。
#  - 参加即保(participation)合同的署名人不因未入片被删除；实际入片(on_screen)
#    合同的署名须有其贡献秒段与剪辑采用秒段相交的证据。
#  - 放映交付采用【自足放映对象】协议：正片 20 页 + 片尾 2 页制备为一个不可分
#    对象，放映点只核装一份即可从头播到完整片尾；姓名改一字须重新制备整份。
# =====================================================================


class Person(Base):
    """自然人：演职员的真实身份。公开姓名不存这里，由本人确认记录决定。"""

    __tablename__ = "persons"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True)  # p-shen / p-wanglei-a ...
    identity_note: Mapped[str] = mapped_column(Text, default="")  # 虚构身份档案备注
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class NameConfirmation(Base):
    """本人确认的公开姓名：只有本人账号能提交；每次确认追加一条，最新一条为当前姓名。
    姓名更正 = 本人提交一条新确认；已制备对象不因此被局部改写。"""

    __tablename__ = "name_confirmations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    person_id: Mapped[int] = mapped_column(ForeignKey("persons.id"), index=True)
    name_text: Mapped[str] = mapped_column(String(64))
    confirmed_by: Mapped[int] = mapped_column(ForeignKey("users.id"))  # 必须是本人账号
    note: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)


class JobGroup(Base):
    """已批准工种组：署名排序的第一级（组序），由制片批准。"""

    __tablename__ = "job_groups"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True)  # cast / standin / crew / thanks
    label: Mapped[str] = mapped_column(String(64))
    group_order: Mapped[int] = mapped_column(Integer, default=0)
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class CreditContract(Base):
    """虚构合同依据：某自然人在某工种组的一个工种约定。
    basis=participation 参加即保：参加本片即保留署名，不因未入片删除；
    basis=on_screen 实际入片：须有贡献秒段 ∩ 采用秒段的证据才列署名。
    seq_in_group 为制片批准的组内序号（排序第二级）。"""

    __tablename__ = "credit_contracts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    person_id: Mapped[int] = mapped_column(ForeignKey("persons.id"), index=True)
    job_group_id: Mapped[int] = mapped_column(ForeignKey("job_groups.id"), index=True)
    job_title: Mapped[str] = mapped_column(String(64))  # 领衔演员 / 手替 / 道具师 ...
    basis: Mapped[str] = mapped_column(String(16))  # participation / on_screen
    contract_no: Mapped[str] = mapped_column(String(32))  # 虚构合同编号
    clause_text: Mapped[str] = mapped_column(Text, default="")  # 条款摘要（虚构）
    seq_in_group: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(16), default="active")  # active / excluded(制片裁定撤下)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    person: Mapped[Person] = relationship()
    job_group: Mapped[JobGroup] = relationship()


class Contribution(Base):
    """参与记录（贡献）：某人在某合同工种下、对某条次的秒段贡献。
    直接引用主任务已有条次(Take)；证据 = 贡献秒段与剪辑采用秒段相交。"""

    __tablename__ = "contributions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    person_id: Mapped[int] = mapped_column(ForeignKey("persons.id"), index=True)
    contract_id: Mapped[int] = mapped_column(ForeignKey("credit_contracts.id"), index=True)
    take_id: Mapped[int] = mapped_column(ForeignKey("takes.id"), index=True)
    start_sec: Mapped[int] = mapped_column(Integer, default=0)
    end_sec: Mapped[int] = mapped_column(Integer, default=0)
    note: Mapped[str] = mapped_column(Text, default="")
    registered_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    take: Mapped[Take] = relationship()
    contract: Mapped[CreditContract] = relationship()


class EditList(Base):
    """剪辑采用清单版本：制片正式采用(adopted)后成为署名核对与放映制备的基准。
    每次修订另建版本，不覆盖旧版本（旧放映对象仍引用旧清单）。"""

    __tablename__ = "edit_lists"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    version: Mapped[int] = mapped_column(Integer, unique=True)
    status: Mapped[str] = mapped_column(String(16), default="draft")  # draft / adopted / superseded
    note: Mapped[str] = mapped_column(Text, default="")
    adopted_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    adopted_min: Mapped[int | None] = mapped_column(Integer, nullable=True)  # 采用时逻辑分钟
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    entries: Mapped[list["EditEntry"]] = relationship(
        back_populates="edit_list", cascade="all, delete-orphan", order_by="EditEntry.seq"
    )


class EditEntry(Base):
    """采用段：某条次被采用的秒段（剪辑采用清单的一行）。"""

    __tablename__ = "edit_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    edit_list_id: Mapped[int] = mapped_column(ForeignKey("edit_lists.id"), index=True)
    seq: Mapped[int] = mapped_column(Integer, default=0)  # 正片顺序
    take_id: Mapped[int] = mapped_column(ForeignKey("takes.id"), index=True)
    use_start_sec: Mapped[int] = mapped_column(Integer, default=0)
    use_end_sec: Mapped[int] = mapped_column(Integer, default=0)
    label: Mapped[str] = mapped_column(String(128), default="")

    edit_list: Mapped[EditList] = relationship(back_populates="entries")
    take: Mapped[Take] = relationship()


class CreditDispute(Base):
    """制片争议：缺证(no_evidence，实际入片条目失去全部相交证据)与
    排序(ordering，同工种组内序号冲突)两类；由制片书面裁定。"""

    __tablename__ = "credit_disputes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String(16))  # no_evidence / ordering
    person_id: Mapped[int | None] = mapped_column(ForeignKey("persons.id"), nullable=True, index=True)
    contract_id: Mapped[int | None] = mapped_column(ForeignKey("credit_contracts.id"), nullable=True)
    detail: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(16), default="open")  # open / resolved
    resolution_action: Mapped[str] = mapped_column(String(32), default="")
    # remove=撤下本条 / seq_fixed=组内序号核定 / evidence_supplied=补证据后重核通过
    resolution_note: Mapped[str] = mapped_column(Text, default="")
    resolved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class CreditRoll(Base):
    """署名修订：制片正式采用的片尾署名版本（对某剪辑清单版本）。
    采用后姓名/合同/贡献更正须另建新修订与新交付，不覆盖本修订。"""

    __tablename__ = "credit_rolls"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    version: Mapped[int] = mapped_column(Integer, unique=True)
    edit_list_id: Mapped[int] = mapped_column(ForeignKey("edit_lists.id"), index=True)
    status: Mapped[str] = mapped_column(String(16), default="adopted")  # adopted / superseded
    note: Mapped[str] = mapped_column(Text, default="")
    adopted_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    adopted_min: Mapped[int] = mapped_column(Integer, default=0)  # 采用时逻辑分钟
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    lines: Mapped[list["CreditLine"]] = relationship(
        back_populates="roll", cascade="all, delete-orphan",
        order_by="CreditLine.group_order, CreditLine.seq_in_group, CreditLine.id",
    )


class CreditLine(Base):
    """署名行快照：采用修订时冻结的姓名文字与全部依据（同工种多镜只列一行，
    但全部支持来源保存在 evidence；同名不同人是不同 person_id 的不同行）。"""

    __tablename__ = "credit_lines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    roll_id: Mapped[int] = mapped_column(ForeignKey("credit_rolls.id"), index=True)
    person_id: Mapped[int] = mapped_column(ForeignKey("persons.id"), index=True)
    contract_id: Mapped[int] = mapped_column(ForeignKey("credit_contracts.id"))
    job_group_id: Mapped[int] = mapped_column(ForeignKey("job_groups.id"))
    job_title: Mapped[str] = mapped_column(String(64))
    name_text: Mapped[str] = mapped_column(String(64))  # 采用时本人确认的公开姓名快照
    name_confirmation_id: Mapped[int] = mapped_column(ForeignKey("name_confirmations.id"))
    group_order: Mapped[int] = mapped_column(Integer, default=0)
    seq_in_group: Mapped[int] = mapped_column(Integer, default=0)
    basis: Mapped[str] = mapped_column(String(16))
    evidence: Mapped[list] = mapped_column(JSON, default=list)  # 支持来源（条次+秒段相交）

    roll: Mapped[CreditRoll] = relationship(back_populates="lines")
    person: Mapped[Person] = relationship()


class LogicalClock(Base):
    """可推进逻辑时钟（分钟）：制备页耗时与更正 30 分钟时限的唯一计时基准。"""

    __tablename__ = "logical_clock"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    minutes: Mapped[int] = mapped_column(Integer, default=0)


class PrepJob(Base):
    """正式制备任务：把某署名修订 + 某剪辑清单制备成一个自足放映对象。
    每页 1 个逻辑分钟（20 正片页 + 2 片尾页 = 22 分钟）；
    输入在开始制备时固定快照，之后姓名变化不局部改它。"""

    __tablename__ = "prep_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    roll_id: Mapped[int] = mapped_column(ForeignKey("credit_rolls.id"), index=True)
    edit_list_id: Mapped[int] = mapped_column(ForeignKey("edit_lists.id"))
    start_min: Mapped[int] = mapped_column(Integer)
    finish_min: Mapped[int] = mapped_column(Integer)  # start + 22
    page_count: Mapped[int] = mapped_column(Integer, default=22)
    status: Mapped[str] = mapped_column(String(16), default="running")  # running / done
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class ScreeningObject(Base):
    """自足放映对象（真实制备包）：正片 20 页 + 片尾 2 页的不可分整体。
    放映点只核装一份即可从头播到完整片尾，无需额外组件。"""

    __tablename__ = "screening_objects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    version_no: Mapped[int] = mapped_column(Integer, unique=True)  # 对象版本号（按制备先后）
    prep_job_id: Mapped[int] = mapped_column(ForeignKey("prep_jobs.id"))
    roll_id: Mapped[int] = mapped_column(ForeignKey("credit_rolls.id"), index=True)
    edit_list_id: Mapped[int] = mapped_column(ForeignKey("edit_lists.id"))
    pages: Mapped[list] = mapped_column(JSON, default=list)  # 22 页内容快照
    content_hash: Mapped[str] = mapped_column(String(64))
    feature_pages: Mapped[int] = mapped_column(Integer, default=20)
    credits_pages: Mapped[int] = mapped_column(Integer, default=2)
    status: Mapped[str] = mapped_column(String(16), default="preparing")  # preparing / ready
    created_min: Mapped[int] = mapped_column(Integer, default=0)
    ready_min: Mapped[int | None] = mapped_column(Integer, nullable=True)


class ScreeningPoint(Base):
    """本地放映点：三个既有点，只直接打开一个自足对象，不识别组件清单。"""

    __tablename__ = "screening_points"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True)  # east / west / north
    name: Mapped[str] = mapped_column(String(64))
    player_note: Mapped[str] = mapped_column(Text, default="")
    installed_object_id: Mapped[int | None] = mapped_column(
        ForeignKey("screening_objects.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class Delivery(Base):
    """投递/接收记录：一个自足对象投到一个放映点。
    传输与校验不占制备时间，但校验动作实际执行并留痕；
    tamper=missing_credits 模拟传输中片尾页缺失（缺件必须被拒）。"""

    __tablename__ = "deliveries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    object_id: Mapped[int] = mapped_column(ForeignKey("screening_objects.id"), index=True)
    point_id: Mapped[int] = mapped_column(ForeignKey("screening_points.id"), index=True)
    status: Mapped[str] = mapped_column(String(16), default="sent")
    # sent / received / verified / installed / rejected / superseded(被更新安装取代)
    tamper: Mapped[str] = mapped_column(String(32), default="none")  # none / missing_credits
    verify_log: Mapped[list] = mapped_column(JSON, default=list)  # 实际执行的校验明细
    reject_reason: Mapped[str] = mapped_column(Text, default="")
    sent_min: Mapped[int] = mapped_column(Integer, default=0)
    received_min: Mapped[int | None] = mapped_column(Integer, nullable=True)
    verified_min: Mapped[int | None] = mapped_column(Integer, nullable=True)
    installed_min: Mapped[int | None] = mapped_column(Integer, nullable=True)


class Playback(Base):
    """实际放映记录：放映机从正片第 1 页逐页播到片尾第 22 页，
    记录观众实际看到的名字（不是把文件状态改成已更新）。
    旧版对象仍可播放但明确标旧版，不能冒新署名；已离线取得的对象不可远程收回。"""

    __tablename__ = "playbacks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    point_id: Mapped[int] = mapped_column(ForeignKey("screening_points.id"), index=True)
    object_id: Mapped[int] = mapped_column(ForeignKey("screening_objects.id"), index=True)
    started_min: Mapped[int] = mapped_column(Integer, default=0)
    pages_played: Mapped[list] = mapped_column(JSON, default=list)  # 实际逐页播放页码
    names_seen: Mapped[list] = mapped_column(JSON, default=list)  # 片尾页实际显示的名字
    is_current: Mapped[bool] = mapped_column(Boolean, default=True)  # 播放时是否最新版本
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class Correction(Base):
    """更正周期：制片正式采用修订后发生的姓名/合同/贡献更正。
    姓名更正自“材料与全部确认齐”起须在 30 个逻辑分钟内交到可放状态
    （自足协议：重新制备 22 页 22 分钟 + 三点各核装 1 个对象 0 分钟）。
    更正另建交付，不覆盖已投放对象与过去放映事实。"""

    __tablename__ = "corrections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String(16), default="name")  # name / contract / contribution
    person_id: Mapped[int | None] = mapped_column(ForeignKey("persons.id"), nullable=True, index=True)
    summary: Mapped[str] = mapped_column(Text, default="")
    old_text: Mapped[str] = mapped_column(String(64), default="")
    new_text: Mapped[str] = mapped_column(String(64), default="")
    ready_min: Mapped[int] = mapped_column(Integer, default=0)  # 材料与确认齐（逻辑分钟）
    deadline_min: Mapped[int] = mapped_column(Integer, default=30)  # ready + 30
    playable_min: Mapped[int | None] = mapped_column(Integer, nullable=True)  # 交到可放状态
    status: Mapped[str] = mapped_column(String(16), default="open")  # open / playable / overdue
    roll_id: Mapped[int | None] = mapped_column(ForeignKey("credit_rolls.id"), nullable=True)
    object_id: Mapped[int | None] = mapped_column(ForeignKey("screening_objects.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
