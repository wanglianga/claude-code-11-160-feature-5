"""一键规定演示、协议量化模拟、数据重置与演示账号清单。"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .. import simulation
from ..db import get_db
from ..deps import current_user
from ..demo import run_demo
from ..demo_credits import run_credits_demo
from ..models import User
from ..seed import reset_and_seed

router = APIRouter(prefix="/api", tags=["demo"])

DEMO_ACCOUNTS = [
    {"username": "ad", "password": "123456", "display_name": "林溪", "role": "ad",
     "title": "导演助理", "duty": "编场、编镜头、协调与重置演示"},
    {"username": "director", "password": "123456", "display_name": "陈默", "role": "director",
     "title": "导演", "duty": "批准限定镜头×要求的连续性例外"},
    {"username": "script", "password": "123456", "display_name": "夏小场", "role": "script",
     "title": "场记", "duty": "开停机、记表演/可用范围/偏差、复核条次"},
    {"username": "wardrobe", "password": "123456", "display_name": "阿绣", "role": "wardrobe",
     "title": "服装造型", "duty": "衣装与角色造型逐项确认、登记变化"},
    {"username": "props1", "password": "123456", "display_name": "老周", "role": "props",
     "title": "道具组长", "duty": "道具逐项确认与变化登记"},
    {"username": "props2", "password": "123456", "display_name": "小吴", "role": "props",
     "title": "道具员", "duty": "道具确认（演示与组长相反确认/漏报）"},
    {"username": "producer", "password": "123456", "display_name": "韩培", "role": "producer",
     "title": "制片", "duty": "裁定缺证/排序争议、批准工种组排序、采用剪辑清单与署名修订、正式制备"},
    {"username": "shen_yilan", "password": "123456", "display_name": "沈一岚", "role": "person",
     "title": "演职员本人", "duty": "领衔演员（饰 林岚）；本人确认公开姓名"},
    {"username": "lu_zeming", "password": "123456", "display_name": "陆则明", "role": "person",
     "title": "演职员本人", "duty": "领衔演员（饰 周远）；本人确认公开姓名"},
    {"username": "zhao_xiaoman", "password": "123456", "display_name": "赵小满", "role": "person",
     "title": "演职员本人", "duty": "客串演员（饰 阿梅）；本人确认公开姓名"},
    {"username": "a_can", "password": "123456", "display_name": "阿灿", "role": "person",
     "title": "演职员本人", "duty": "武替（碎杯动作替身）；本人确认公开姓名"},
    {"username": "zhou_shilin", "password": "123456", "display_name": "周仕林", "role": "person",
     "title": "演职员本人", "duty": "手替 + 道具师（同人两工种）；本人确认公开姓名"},
    {"username": "wang_lei_a", "password": "123456", "display_name": "王磊", "role": "person",
     "title": "演职员本人", "duty": "灯光师（与场务王磊同名不同人）；本人确认公开姓名"},
    {"username": "wang_lei_b", "password": "123456", "display_name": "王磊", "role": "person",
     "title": "演职员本人", "duty": "场务（与灯光师王磊同名不同人）；本人确认公开姓名"},
    {"username": "he_jing", "password": "123456", "display_name": "何静", "role": "person",
     "title": "演职员本人", "duty": "剧本顾问（参加即保条款）；本人确认公开姓名"},
]


@router.get("/auth/demo-accounts")
def demo_accounts():
    return {"accounts": DEMO_ACCOUNTS}


@router.post("/demo/run")
def demo_run(db: Session = Depends(get_db), _: User = Depends(current_user)):
    report = run_demo(db)
    return report


@router.post("/demo/credits-run")
def demo_credits_run(db: Session = Depends(get_db), _: User = Depends(current_user)):
    """署名核对与实际放映交付 一键演示（feature 5）。"""
    return run_credits_demo(db)


@router.post("/admin/reset")
def admin_reset(db: Session = Depends(get_db), _: User = Depends(current_user)):
    reset_and_seed(db)
    db.commit()
    return {"ok": True, "message": "已重置为初始虚构剧本与拍摄日（无任何条次/确认）"}


@router.get("/simulation/run")
def simulation_run(_: User = Depends(current_user)):
    return simulation.run_simulation()
