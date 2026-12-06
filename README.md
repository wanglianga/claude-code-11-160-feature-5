# 灯下碎杯 · 片场连续性工作系统

> 为导演助理、场记、服装/道具人员打造的片场连续性协作系统。
> 浏览器端 **React 18 + TypeScript + Vite**，后端 **FastAPI + SQLAlchemy + SQLite**，
> 附原创虚构剧本《灯下碎杯》与 8 张自制 SVG 示意图片，支持本地多账号操作，**不接摄影机**。

核心命题：一场戏的反打明天才拍——杯子换了只手、外套少了一颗扣子，**不能因为镜头编号相同就认定接得上**。
系统把“剧情故事顺序”与“拍摄日期/实际开拍顺序”彻底分开，按 **场次 × 剧情状态 × 实物资产** 管理连续性要求，
用“部门确认绑定 + 变化传播失效 + 开拍许可求值 + 独立条次留痕 + 有限例外精确授权”保证：**每次开拍前，所有必需项都有当前确认**。

**Feature 5（本迭代新增）**：剪掉一个镜头，不代表替身该从片尾消失；姓名已经改正，也不代表放映点手里的成片已经出现正确署名。
系统在连续性之上增加 **演职员署名核对**（剪辑采用清单 × 参与记录 × 本人确认 × 制片裁定）与 **实际放映交付**
（自足放映对象：正片 20 页 + 片尾 2 页制备为一个不可分整体，三个本地放映点核装一份即可从头播到完整片尾）。

---

## 一、快速启动（推荐：Docker 一键）

环境要求：Docker / Docker Compose（无需本机 Python/Node）。

```bash
# 在本仓库根目录（含 Dockerfile 与 docker-compose.yml）
docker compose up --build
# 首次构建约 2–5 分钟（拉取 node:22-alpine、python:3.12-slim 并安装依赖）
```

启动后：

- 系统首页：<http://localhost:8000/>
- 后端 OpenAPI / Swagger UI：<http://localhost:8000/docs>（ReDoc：`/redoc`，OpenAPI JSON：`/openapi.json`）
- 健康检查：<http://localhost:8000/api/health>

SQLite 数据保存在 Compose 卷 `continuity-data`（容器内 `/app/data/continuity.db`），
首次启动自动建表并播种虚构剧本、1 个拍摄日、15 个演示账号（6 剧组 + 制片 + 8 演职员本人）与署名/放映点基础数据。停止/重启容器数据不丢；
想回到初始剧本，用页面右上角/总览页的「↺ 重置为初始剧本」，或调用 `POST /api/admin/reset`（保留账号与登录态）。

> 若本机没有 Docker，可使用下面的本地开发方式（本任务交付环境已用预装运行时完整验证）。

---

## 二、本地开发启动

### 1. 后端（Python 3.12）

```bash
cd backend
/opt/python-3.12/bin/python3 -m venv .venv
.venv/bin/pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
# （要运行端到端验证脚本的话，改装 requirements-dev.txt，额外含 httpx）
# .venv/bin/pip install -r requirements-dev.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

# 启动 API（默认 SQLite：backend/data/continuity.db；自动播种）
.venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 2. 前端（Node 22）

```bash
cd frontend
/opt/node-22/bin/npm install --registry=https://registry.npmmirror.com
/opt/node-22/bin/npm run dev      # http://localhost:5173 ，/api 已代理到 127.0.0.1:8000
```

### 3. 生产模式（单端口托管，与 Docker 一致）

```bash
cd frontend && /opt/node-22/bin/npm run build     # 产出 frontend/dist
cd ../backend && .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
# 后端自动检测 ../frontend/dist 并托管页面、/images 示意图与 /assets 构建产物
```

> npm 若因 `~/.npm` 权限报错，可加 `--cache /tmp/npm-cache`。

---

## 三、测试账号（密码均为 `123456`）

登录页可点击账号卡片自动填充（分「剧组职能」与「演职员本人」两组）。所有账号为本地 SQLite 账号，多账号可在不同浏览器/无痕窗口同时登录操作。

**剧组职能账号**

| 账号 | 姓名 | 角色 | 主要权限与职责 |
| --- | --- | --- | --- |
| `ad` | 林溪 | 导演助理 | 编场/编剧情状态/编镜头/维护连续性要求；可代各部门提交确认；登记参与记录、建剪辑清单草稿、推进逻辑时钟、投递 |
| `director` | 陈默 | 导演 | 批准**限定 镜头×要求**、带具体理由的连续性例外；撤销例外；复核条次 |
| `script` | 夏小场 | 场记 | 开机/停机、记录实际表演/可用范围/偏差、补现场说明、条次复核；登记参与记录 |
| `wardrobe` | 阿绣 | 服装造型 | 衣装与角色造型状态（伤妆/纱布/纽扣）逐项确认、登记变化 |
| `props1` | 老周 | 道具组长 | 道具逐项确认、登记变化（演示中与 props2 给出相反确认） |
| `props2` | 小吴 | 道具员 | 道具确认（演示漏报信封移动、与组长相反确认） |
| `producer` | 韩培 | 制片 | 裁定缺证/排序争议、批准工种组排序、正式采用剪辑清单与署名修订、启动正式制备、投递放映对象 |

**演职员本人账号**（role=person，只能确认自己的公开姓名，不能代办也不能被代办）

| 账号 | 公开姓名 | 片中身份（虚构） |
| --- | --- | --- |
| `shen_yilan` | 沈一岚（演示中更正为 沈伊岚） | 领衔演员 饰 林岚（实际入片合同 HT-2026-001） |
| `lu_zeming` | 陆则明 | 领衔演员 饰 周远（HT-2026-002） |
| `zhao_xiaoman` | 赵小满 | 客串演员 饰 阿梅（HT-2026-003；贡献只在未采用范围 → 缺证演示） |
| `a_can` | 阿灿 | 武替（HT-2026-004；单源贡献 → 撤最后来源再补新镜演示） |
| `zhou_shilin` | 周仕林 | 手替（HT-2026-005）+ 道具师（HT-2026-006）——**同人两工种** |
| `wang_lei_a` | 王磊 | 灯光师（HT-2026-007）——与场务王磊**同名不同人** |
| `wang_lei_b` | 王磊 | 场务（HT-2026-008）——与灯光师王磊**同名不同人** |
| `he_jing` | 何静 | 剧本顾问（HT-2026-009，**参加即保**条款） |

权限在后端强制：例如道具账号不能编场（403）、不能批准例外（403）；
确认接口只接受 `ad` 或该要求 `owner_dept` 对应角色；开机/停机仅 `script`/`ad`；
署名侧：制片代确认姓名 403、本人账号替其他自然人确认 403、非制片采用清单/修订/制备/裁定 403。

---

## 四、功能与题目要求对照

| 题目要求 | 实现位置 |
| --- | --- |
| React + TypeScript 组织交互 | `frontend/src/**`（11 个页面 + 组件 + 统一 API 层，`tsc --noEmit` 严格通过） |
| FastAPI + SQLite 保存剧本场次、现场确认与拍摄事实 | `backend/app/**`（SQLAlchemy 2 模型，50 个 API 路径） |
| 虚构剧本 + 示意图片 | 剧本《灯下碎杯》5 场/6 状态/36 项要求；`frontend/public/images/*.svg` 共 8 张自制示意图 |
| 本地多账号操作 | 15 个账号 + PBKDF2 口令哈希 + 随机 token 存库 |
| 剧情场次有故事先后与角色状态；场次与拍摄日期分开 | `Scene.story_order`；`ShootDay.date` 独立；`StoryState`（伤前 PRE/伤后 POST 等） |
| 镜头计划属于明确场次 | `Shot.scene_id + state_id`（外键），镜头编号如 `S03-PRE-02` |
| 实际开拍可不按故事顺序 | 一键演示时间线先拍 S03-POST 再拍 S03-PRE；回看页同时展示故事链与实际开机顺序 |
| 每次开停机产生独立条次；重拍不覆盖失败条次 | `Take` 只追加；`take_no/code` 递增；停机后再改记录返回 409；补拍新建 T2 |
| 场记记录实际表演、可用范围、偏差 | 停机表单三字段 + 追加式 `FieldNote` 时间线 |
| 按场次列角色/衣装/道具/动作关系；伤前右手完整杯、伤后左手破杯，两状态都能建立拍摄 | S03 下 PRE 6 项 / POST 6 项（共 12 项），含 `cup-intact`/`cup-broken` 资产与动作关系要求、对照 SVG |
| 不沿用“昨天最后一次布置” | 确认属于 `ShootDay`；新拍摄日零确认；重置/演示只保留账号，业务数据重来 |
| 各部门确认本次实际布置及示意图；开拍须全部必需项有效 | `/api/board` 实时求值；确认带部门/人/备注/时间；许可横幅与阻断项 |
| 导演可批准带理由的有限例外，只限指定镜头与要求，不能永久全场免检 | `ContinuityException` 精确绑定 `shot_id×requirement_id`；理由 ≥10 字；镜头改场后 `applicable=false` 自动失效；可撤销；条次保存例外快照 |
| 选择一种可执行复核协议（范围复用） | 采用**状态绑定 + 变化传播复用**协议，见第五节 |
| 模拟 12 项/20 次开拍、4 次各改 2 项且预先登记：240 vs 20 项次 | `backend/app/simulation.py`（含硬断言 240/20/220）+ `/simulation` 页面逐行台账 |
| 显示场记等待与实际核项；复用旧照片不算新观察 | 模拟页区分 `new_observations=20` 与 `reused_bindings=220`，给出模型等待/维护耗时与口径说明 |
| 漏报道具变化 → 受影响镜次待复核 + 补现场说明；不能据绿灯反证实物没动；已拍内容保原记录，补拍另建条次 | 漏报补登 `reported_late` 逻辑：标记登记前已拍受影响条次 `pending_review` + `late_report` 说明；演示中 `S01-MAIN-01-T1` 保留待复核、新建 `T2` |
| 页面：助理编场和镜头、部门逐项确认、场记开始结束及记偏差、导演批准有限例外 | 对应 `/script`、`/board`、`/takes`、`/exceptions` 四个页面 + 角色权限 |
| 按故事顺序回看哪些条次能衔接 | `/review` 故事状态时间线（connected/review/missing）+ 实际拍摄顺序 |
| 演示六个指定场景并核对当前布置、开拍许可、待复核条次、部门待办 | 总览页「🎯 一键运行规定演示」→ 18 个核对点报告 + 最终许可表/待复核/待办/衔接汇总 |
| 保存后重新进入能继续本拍摄日；未停机条次不自动算成功 | SQLite 持久化 + 顶部拍摄日切换；看板 `recording_take` 常驻警示；未停机不能开第二条/不能关闭拍摄日 |

**Feature 5（署名核对与实际放映交付）对照**

| 题目要求 | 实现位置 |
| --- | --- |
| 自带剪辑采用清单，直接引用主任务条次与参与记录 | `EditList/EditEntry` × `Contribution`（秒段引用真实 `Take`），`credits.py` |
| 自然人/本人确认姓名/角色工种/虚构合同四分；同名不同人不合并 | `Person` / `NameConfirmation` / `JobGroup+CreditContract`；候选按 `person_id` 聚合 |
| 参加即保不因未入片删除；实际入片须相交证据；同工种多镜一项署名保全来源 | `basis=participation/on_screen`；`derive_candidates` 每次从真实贡献重核 |
| 甲乙丙分裁（删镜1甲仍有据/删镜3乙重核/丙参加即保） | 剪辑修订 v2 重核 + 补新镜 v3 自动消除缺证（演示 E/F 核对点） |
| 制片解决缺证与排序争议；排序按批准工种组及组内序号 | `CreditDispute` 自动开立；`resolve_dispute` / `approve_order_plan`（仅 producer） |
| 姓名文字本人确认，不排尊卑不用点赞 | `confirm_name` 强制 `user.person_id == person_id`，他人 403 |
| 自足放映对象：22 页一体、核装一份播到完整片尾、改一字重制整份 | `PrepJob`（22 页×1 逻辑分钟）+ `ScreeningObject`（输入开始即固定快照） |
| 30 逻辑分钟交到可放状态；制备计时列示；组件路线 15 点位分钟仅对比 | `Correction` 台账（ready→playable=22≤30）；`/screening` 页协议计时卡 |
| 缺片尾拒绝新装；旧版标旧版可播不冒新署名；旧对象不可远程收回 | `verify_delivery` 四项实际校验；`Playback.is_current`；无收回接口 |
| 更正另建交付不覆盖；未取新件仍列旧版待更新 | `Correction` + 版本化 `CreditRoll/ScreeningObject`；点页待更新标记 |
| 观众看到的名字回查剪辑/合同/本人确认 | `GET /api/screening/playbacks/{id}/trace` |
| 演示：同人两工种/贡献未采用/撤源补镜/更正同刻/未核装/片尾缺件 | `POST /api/demo/credits-run` 27 核对点 + 三个新页面 |

---

## 五、采用的连续性复核协议（系统内唯一协议）

**协议二：绑定复用 + 变化失效传播**（题目给的两个方向中选可执行的一种，不交付第二个复核器）。

1. **绑定**：每条要求绑定 `拍摄日 × 场次 × 剧情状态 × 实物资产(Asset)`。部门对“今天的实际布置”提交确认；
   同一要求取每位部门成员**最新一条有效确认**作为当前表态。
2. **变化先登记**：部门在 `SetupChange` 登记变化（类型/前后描述/实际发生时间）。系统按资产把变化
   **传播到所有绑定该资产的要求**——同一道具跨场共用（如信封 `letter-yellow` 绑定 S01/S02/S04/S05、
   大衣 `coat-zhou` 绑定 S02/S03-PRE/S03-POST/S05）会一起失效。
3. **截止线**：变化登记时间之后的确认才有效；更早的确认标记为被取代（不计当前状态，但记录保留）。
4. **状态机**：`pending`（无确认）/ `confirmed`（最新表态一致符合）/ `mismatch`（一致报不符）/
   `disputed`（多人相反）/ `stale`（有旧确认但被变化失效）。
5. **开拍求值**：镜头适用的全部要求（按其 scene+state）必须 `confirmed`，**或**存在精确匹配且当前仍适用的
   导演例外；否则 409 并返回完整阻断评估。
6. **复用边界**：未变化要求的有效绑定可继续用于同状态的其他镜头（演示中 S03-POST-01 的 6 项确认直接供
   S03-POST-02 使用，零新增确认）。复用的是绑定关系，**不是旧照片/旧观察**；模拟中逐槽位区分新核与复用。
7. **漏报与在拍变化**：漏报补登会把登记前已开拍的受影响条次转 `pending_review` 并追加现场说明；
   拍摄区间与变化时间重叠的在拍条次立即转待复核。绿灯只代表“当前确认齐备”，**不反推实物从未改变**。

### 量化模拟结果（确定性，后端 `simulation.py` 运行时硬断言）

同一场 12 项要求、20 次开拍；第 3/7/12/17 次开拍前各有 2 项被部门预先登记变化：

| 口径 | 每次全检（协议一） | 绑定复用（本系统） |
| --- | --- | --- |
| 项次确认总数 | **240**（20×12） | **20**（首次绑定 12 + 4 轮补核 8） |
| 其中真正新观察 | 240 | 20 |
| 复用有效绑定（非新观察） | 0 | 220 |
| 核项模型等待（15s/项） | 60 分钟 | 5 分钟 |
| 改动登记 + 传播维护 | — | 4 次登记（45s/次）+ 8 项传播（10s/项）≈ 4.3 分钟 |

前端 `/simulation` 页展示 20 行逐次台账、4 条变化传播记录与全部边界规则。

---

## 六、一键演示脚本（页面操作路径）

登录 `ad / 123456` → 总览页点击 **「🎯 一键运行规定演示」**（会重置业务数据并在真实服务层编排，约 1–2 秒）。
报告包含 18 个核对点，覆盖题目全部指定场景：

1. **倒序拍伤后**：wardrobe/props1/script 确认 S03-POST 六项 → `S03-POST-01-T1`、`S03-POST-02-T1` 开机停机为可用；第二镜头复用绑定。
2. **状态切换拍伤前**：登记 3 次状态切换变化（大衣恢复纽扣、换完整杯、卸伤妆）→ 确认 S03-PRE 六项 → `S03-PRE-01-T1`。
3. **开拍中换道具**：`S03-PRE-02-T1` 拍摄中 props1 登记“更换杯内热茶”（绑定 cup-intact，传播到 R04/R05）→ 在拍条自动待复核、后续开拍被拦；重新确认后新建 `S03-PRE-02-T2`；场记把 T1 复核为 cleared 并限定前 75 秒可用。
4. **跨场共用 + 相反确认**：拍 `S01-MAIN-01-T1`（信封资产）；S04 准备时 props1 确认信封符合、props2 报“翻面未登记”→ `disputed` 阻断。
5. **漏报补说明**：AD 以 `late_report` 补登信封移动并写现场说明 → `S01-MAIN-01-T1` 转待复核（含 late_report 说明）；恢复朝向、两人重新确认后拍 `S04-MAIN-01-T1`，并为 S01 **新建 `S01-MAIN-01-T2` 补拍**，T1 原记录不动。
6. **有限例外 + 改场**：导演为 `S02-MAIN-01 × S02-R02`（大衣纽扣）批准 81 字理由例外 → `S02-MAIN-01-T1` 带例外快照开拍；AD 把镜头改到 S05 → 旧例外失效、S05 六项无确认导致拒拍；改回 S02 后例外恢复适用。

演示终态可在各页面核对：

- **当前布置/开拍许可**：`/board`（12 镜头实时评估；注意 S03-POST 因状态切换后的变化截止线显示 stale——那是“今天当前布置已切到伤前/后续场次”的真实反映，已拍条次记录不受影响）。
- **待复核条次**：`/takes` 与总览（演示终态保留 `S01-MAIN-01-T1` 待复核）。
- **部门待办**：总览/`/board`（S05 六项未拍 + `S02-R02` 仅被 S02-MAIN-01 例外覆盖、S02-MAIN-02 近景仍需确认——体现例外不蔓延）。
- **故事衔接**：`/review`（4 节点可衔接、S01 节点因旧条待复核显示 review、S05 缺失；右侧为倒序实际开机顺序）。

也可以不用一键演示：用六个账号分别登录，在 `/board` 手工逐项确认、登记变化、在 `/takes` 开停机，完整走一遍协议。

---

## 七、演职员署名核对规则（Feature 5）

**四者分开**：自然人身份（`Person` 档案）、本人确认的公开姓名（`NameConfirmation`，只有本人账号能提交）、
角色工种（已批准工种组 `JobGroup` + 合同工种）、虚构合同依据（`CreditContract`，编号/条款均为虚构）。
同名不同人（灯光师王磊 / 场务王磊）按自然人分列，**永不按姓名文字合并**。

**两类合同条款**：

- `participation` **参加即保**：参加本片即保留署名，**不因未入片删除**（如何静·剧本顾问、周仕林·道具师）。
- `on_screen` **实际入片**：须存在该人 **贡献秒段 ∩ 剪辑采用秒段** 的相交证据才列署名；
  同工种多镜贡献**只列一项署名**，但全部支持来源都保存在证据里。

**采用清单变化后从真实贡献重核当前候选**（不给固定名单、不要求特定聚合算法）：

- 甲（沈一岚）有镜 1 和镜 2 等多段来源：删镜 1 仍有依据；
- 乙（阿灿）只靠镜 3 替身段：剪掉该段即 **缺证**，须制片裁定；补拍新镜并纳入清单后自动重核通过；
- 丙（何静）按参加即保条款保名，与入片计数无关——三者**不能统一按是否还有入片计数裁决**。

**制片裁定**：缺证（`no_evidence`）与排序（`ordering`，同工种组内序号冲突）争议自动开立；
制片书面裁定（缺证可裁定撤下本条——合同转 `excluded`，**参与事实保留**；排序以批准的工种组序 + 组内序号核定）。
**姓名文字由本人确认**：只有本人账号能提交（他人代办 403），系统不排尊卑、不用点赞代替确认。
全部候选均有本人确认且无未决争议后，制片才能 **正式采用署名修订**（`CreditRoll`，对某剪辑清单版本的行级快照）。

## 八、实际放映交付：自足放映对象协议（Feature 5，系统内唯一实现的生成协议）

题目允许两种交付（自足对象 / 组件+清单），本系统**只实现自足协议**：

1. **制备**：把某署名修订 × 某剪辑清单制备成 **一个不可分的自足放映对象**——
   正片 **20 张带采用条次标记的占位页** + 片尾 **2 张真实渲染姓名页**（不编码视频）。
   每页占 **1 个可推进逻辑分钟**（共 22 分钟）；传输与校验不占制备时间，**校验动作实际执行**。
2. **输入固定**：放映对象在**开始制备时**固定输入（清单 + 修订快照）；姓名变化后不局部改它——
   姓名改一字也要重新制备整份 22 页并重新三点交付整份。
3. **三点接收**：三个既有本地放映点（城东影院 / 西岸放映室 / 北仓资料馆）只直接打开一个自足对象、
   不识别组件清单——核装一份即可从头播到完整片尾，**本协议无播放器部署工作**
   （组件路线初次每点 5 分钟、共 15 点位工作分钟，仅在「制备与交付」页计时列示对比，本系统不采用）。
4. **校验拒绝**：缺片尾页的对象必须被拒（页数构成、完整哈希、版本配对、自足性四项实际校验），
   **缺片尾不能只播正片**；被拒投递不能核装（409），重投完整包后方可核装。
5. **实际放映**：放映机从正片第 1 页**逐页播到**片尾第 22 页并记录观众实际看到的名字
   （不是把文件状态改成已更新）；**观众看到的每个名字可回查**所用剪辑版本、合同依据与本人确认。
6. **版本纪律**：旧完整对象仍可**明确标旧版**播放、不能冒新署名；已离线取得的旧对象**不可远程收回**；
   制片正式采用修订后，姓名/合同/贡献更正**另建交付**，不覆盖已投放对象与过去放映事实；
   某点未取得新件（未核装）就仍列旧版待更新。
7. **30 逻辑分钟时限**：首次安装完成后，每次姓名更正材料与全部确认齐后须在 30 个逻辑分钟内交到可放状态。
   自足路线实测：**重新制备 22 页用 22 分钟 + 三点各核装 1 个对象 0 分钟 = 22 ≤ 30**（更正台账在「制备与交付」页列示）。

## 九、署名与放映一键演示（Feature 5）

登录任意账号 → 「演职员署名核对」页点击 **「🎯 一键运行署名与放映演示」**（重置业务数据并在真实服务层编排，27 个核对点）：

1. **拍片与参与记录**：真实开停机 5 条次；10 段贡献秒段直接引用主任务条次（不需要其他剪辑或素材交接能力）。
2. **剪辑清单 v1 采用 → 候选重核**：甲（多镜一署名）/乙（单源）/丙（参加即保）/赵小满（贡献只在未采用范围 → 缺证）/
   两个王磊（同名不同人）/周仕林（同人两工种）/职员组序号冲突（排序争议）。
3. **制片裁定**：批准组内序号解排序争议；赵小满缺证撤下（参与事实保留）；制片代确认姓名被 403 拒绝。
4. **署名修订 v1 → 自足制备 22 页 → 三点核装并实际放映**（观众看到 沈一岚 等 8 条署名）。
5. **剪辑修订 v2**：删 S01 段 + 剪掉替身段 → 甲仍有据、乙缺证、丙保留；**补新镜** S03-POST-02-T2 + 阿灿新贡献 → 清单 v3 → 乙重核通过。
6. **姓名更正与制备同刻**：制备 v2 开始同刻本人确认 沈一岚→沈伊岚 → 对象 v2 片尾仍旧名（输入已固定）；
   修订 v3 + 并行制备 → 对象 v3 新名。
7. **三点分化**：城东核装 v3 播到更正姓名；西岸**收到包但未核装**仍列 v2、播旧版不冒新署名；
   北仓**片尾缺件**被实际校验拒绝、重投完整后核装。
8. **更正闭环**：确认齐 → 可放状态用时 **22 ≤ 30** 逻辑分钟；观众看到的 沈伊岚 可回查 剪辑 v3 × HT-2026-001 × 本人确认；
   v1/v2 对象与放映事实保留，旧对象不可远程收回。

## 十、API 概览（FastAPI 自动 OpenAPI）

服务启动后访问 <http://localhost:8000/docs> 查看可交互 Swagger UI。主要端点：

- 认证：`POST /api/auth/login`、`GET /api/auth/me`、`GET /api/auth/demo-accounts`
- 剧本结构：`GET /api/meta/script`；场次/状态/要求/镜头/拍摄日的 `POST|PATCH`（写操作仅 `ad`）
- 协作：`GET /api/board`、`GET /api/todos`、`GET /api/review`
- 确认/变化/例外：`POST /api/confirmations`、`GET/POST /api/changes`、`GET/POST /api/exceptions`、`POST /api/exceptions/{id}/revoke`
- 条次：`GET /api/takes`、`POST /api/takes/shots/{shot_id}/start`、`POST /api/takes/{id}/stop|notes|review`
- 署名核对：`GET /api/credits/overview`、`POST /api/credits/contributions`、`POST /api/credits/names/confirm`（仅本人）、
  `POST /api/credits/disputes/{id}/resolve`（制片）、`POST /api/credits/order-plan`（制片）、
  `POST /api/edit/lists`、`POST /api/edit/lists/{id}/adopt`（制片）、`POST /api/credits/rolls/adopt`（制片）
- 放映交付：`GET /api/screening/state`、`POST /api/screening/clock/advance`、`POST /api/screening/preps`（制片）、
  `POST /api/screening/objects/{id}/deliver`、`POST /api/screening/deliveries/{id}/receive|verify|install`、
  `POST /api/screening/points/{id}/play`、`GET /api/screening/playbacks/{id}/trace`
- 演示与模拟：`POST /api/demo/run`、`POST /api/demo/credits-run`、`POST /api/admin/reset`、`GET /api/simulation/run`

除登录与健康检查外，所有 `/api/*` 均需 `Authorization: Bearer <token>`。

---

## 十一、实际执行过的验证（本环境）

以下验证均在交付前于当前容器实际运行通过（运行时为预装 Python 3.12.10 / Node 22.14.0）：

1. **后端端到端脚本** `backend/scripts/verify_system.py`（使用 FastAPI TestClient + 临时 SQLite，自动播种）：
   - 15 个账号登录、错误密码 401、无 token 401；
   - `POST /api/demo/run` 的 **18/18 核对点全部通过**（含 240/20 协议计数、冲突、漏报传播、补拍不覆盖、例外改场失效）；
   - 模拟引擎断言 `full=240 / reuse=20 / reused=220`、20 行台账、4 次变化；
   - 角色权限（道具不能编场/批例外 403、短理由例外 422、跨场次例外 422）；
   - 新客户端重开同一 SQLite 验证持久化；
   - 重置后验证：无确认开机被 409 拦截 → 逐项确认后开机 200 → 未停机时不能开第二条（409）、不能关闭拍摄日（409）→ 停机后记录不可覆盖（409）→ 可关闭拍摄日。
   - **Feature 5**：本人确认权限（本人 201 / 制片代办 403 / 替他人确认 403 / 制片登记贡献 403）；
     `POST /api/demo/credits-run` 的 **27/27 核对点全部通过**（甲乙丙分裁、同名不同人、同人两工种、缺证/排序争议、
     自足制备 22 页、三点核装放映、撤源补镜重核、更正同刻输入固定、缺件拒绝、旧版不冒新署名、22≤30 分钟、回查）；
     终态断言（8 候选 / 3 修订 / 3 清单 / 3 对象 / 时钟 44 / 更正用时 22 分钟 / 三点均装 v3）；
     越权 403（本人采用清单/修订/制备/裁定/推进时钟）；缺片尾件实时投递校验拒绝且不可核装（409）；
     旧版对象仍可核装与播放（标旧版、不冒新署名、不可远程收回）；重开客户端署名/放映数据持久化。
   - 结果：**PASS=137 FAIL=0**。复跑：`cd backend && .venv/bin/python scripts/verify_system.py`。
2. **前端构建**：`cd frontend && npm run build`（`tsc --noEmit` 严格类型检查 + Vite 构建）成功，产物含 `dist/index.html`、hashed JS/CSS 与全部 8 张 `dist/images/*.svg`。
3. **真实 HTTP 联调**：启动 `uvicorn app.main:app`（单端口托管 dist）后 curl 验证 `/api/health` 200、`/` 200 `text/html`、`/images/poster.svg` 200 `image/svg+xml`、`/docs` 200；
   并以 HTTP 调用登录 + `/api/demo/run`（18/18）+ `/api/demo/credits-run`（27/27）+ `/api/credits/overview` + `/api/screening/state`
   （时钟 44、对象 3 个、三点均装 v3、更正用时 22 分钟）+ 制片代确认姓名 403。

> 说明：当前交付环境未提供 Docker CLI 与浏览器，因此 Docker 镜像未在本环境实际构建、未做浏览器自动化点击；
> Dockerfile/Compose 按标准多阶段与官方基础镜像编写，前端已通过类型检查与生产构建、后端已通过完整 HTTP/TestClient 验证。

---

## 十二、目录结构

```
/workspace/160
├── Dockerfile                # 多阶段：node 构建前端 + python 运行后端并托管静态文件
├── docker-compose.yml        # 一键启动 + SQLite 持久化卷 + 健康检查
├── .dockerignore / .gitignore
├── README.md
├── backend/
│   ├── requirements.txt
│   ├── data/                 # 运行时 SQLite（自动创建；verify.db 为验证脚本临时库）
│   ├── scripts/verify_system.py   # 137 项端到端验证（含 feature 5）
│   └── app/
│       ├── main.py           # FastAPI 入口、CORS、启动播种、静态托管、/docs
│       ├── config.py / db.py / security.py / deps.py
│       ├── models.py         # 全部 ORM 模型（连续性 + 署名/放映交付）
│       ├── serializers.py    # ORM → 前端字典
│       ├── continuity.py    # 连续性协议引擎：状态求值/变化传播/许可/回看聚合原语
│       ├── services.py      # 连续性业务操作（确认/变化/开停机/复核/例外/改场）
│       ├── views.py         # board/todos/review 聚合
│       ├── simulation.py    # 12×20 协议量化模拟（含断言）
│       ├── credits.py       # 署名核对引擎：候选重核/争议/本人确认/制片裁定/署名修订
│       ├── screening.py     # 自足交付引擎：逻辑时钟/22页制备/投递校验/核装放映/更正台账/回查
│       ├── seed.py          # 剧本、15 账号、资产、36 要求、12 镜头、拍摄日、署名与放映点种子
│       ├── demo.py          # 连续性一键规定演示（18 核对点）
│       ├── demo_credits.py  # 署名与放映一键演示（27 核对点）
│       └── routers/         # auth / meta / board / takes / demo / credits / screening
└── frontend/
    ├── package.json / vite.config.ts / tsconfig.json / index.html
    ├── public/images/*.svg   # 8 张虚构剧本示意图
    └── src/
        ├── main.tsx / App.tsx / api.ts / types.ts / auth.tsx / useDay.ts / styles.css
        ├── components/       # Layout、common(Modal/Pill/Lightbox…)、DemoReport、CreditsDemoReport
        └── pages/           # Login / Dashboard / Script / Board / Takes / Exceptions / Review
                             # / Simulation / Credits(署名核对) / Screening(制备交付) / Screens(放映点)
```

## 十三、设计边界

- 本系统是**片场连续性管理与核对工具**，不连接任何摄影机/采集设备；“开拍/停机”是场记在系统中的条次登记动作。
- 放映交付为**自足对象协议**的模拟实现：正片 20 张带采用条次标记的占位页 + 片尾 2 张真实渲染姓名页，
  **不编码视频**；制备耗时用可推进逻辑分钟建模（每页 1 分钟），传输与校验不占制备时间但校验实际执行。
- 数据库为开发/演示用 SQLite（本地文件），账号体系为本地 token，不应用于生产多租户部署；
  `ccdev` PostgreSQL/Redis 为题目环境预装服务，本任务按需求选用 SQLite，未使用它们。
- 所有演示数据（剧本、人员、合同编号与条款、放映点）均为虚构；SVG 示意图为程序生成的占位美术，用于连续性对照，不替代现场照片。
