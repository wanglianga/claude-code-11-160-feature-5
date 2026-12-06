import { useCallback, useEffect, useState } from 'react'
import { api, ApiError } from '../api'
import { useAuth } from '../auth'
import type { ScreeningObjectInfo, ScreeningState } from '../types'
import { Empty, ErrorBox, Loading, Modal, Pill } from '../components/common'

export default function ScreeningPage() {
  const { user } = useAuth()
  const [st, setSt] = useState<ScreeningState | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [actionError, setActionError] = useState('')
  const [busy, setBusy] = useState(false)
  const [preview, setPreview] = useState<ScreeningObjectInfo | null>(null)
  const [deliverTarget, setDeliverTarget] = useState<ScreeningObjectInfo | null>(null)

  const isProducer = user?.role === 'producer'
  const canClock = user?.role === 'ad' || isProducer

  const load = useCallback(async () => {
    setSt(await api.screeningState())
  }, [])

  useEffect(() => {
    setLoading(true)
    load().catch((e) => setError(e instanceof Error ? e.message : '加载失败'))
      .finally(() => setLoading(false))
  }, [load])

  const run = async (fn: () => Promise<unknown>, okMsg: string) => {
    setBusy(true); setActionError(''); setNotice('')
    try {
      await fn()
      setNotice(okMsg)
      await load()
    } catch (e) {
      setActionError(e instanceof ApiError ? e.message : e instanceof Error ? e.message : '操作失败')
    } finally { setBusy(false) }
  }

  if (loading && !st) return <Loading text="正在加载制备与交付…" />
  if (error && !st) return <ErrorBox message={error} onRetry={() => window.location.reload()} />
  if (!st) return null

  const p = st.protocol

  return (
    <div>
      <div className="page-head between wrap">
        <div>
          <h1 className="page-title">📦 正式制备与交付（自足放映对象协议）</h1>
          <p className="page-desc">
            正片 20 页 + 片尾 2 页制备为一个不可分自足对象；每页 1 个可推进逻辑分钟。
            放映对象在开始制备时固定输入，姓名改一字也要重新制备整份并重新三点交付。
          </p>
        </div>
        <div className="demo-run-bar">
          <span className="pill pill-blue">逻辑时钟 {st.clock_minutes}′</span>
          {canClock && [1, 5, 22].map((m) => (
            <button key={m} className="btn btn-sm btn-primary" disabled={busy}
              onClick={() => run(() => api.advanceClock(m), `逻辑时钟已推进 ${m} 分钟（到期制备任务自动完成）`)}>
              ⏱ +{m} 分钟
            </button>
          ))}
        </div>
      </div>

      {actionError && <ErrorBox message={actionError} onRetry={() => setActionError('')} />}
      {notice && <div className="alert alert-ok"><span>✅ {notice}</span></div>}

      {/* 协议说明与制备计时列示 */}
      <div className="card">
        <div className="card-head"><div className="card-title">📐 交付协议与制备计时</div></div>
        <div className="kv-grid mt12">
          <div className="kv"><div className="k">采用协议</div><div className="v">自足放映对象（唯一实现）</div></div>
          <div className="kv"><div className="k">构成</div><div className="v">正片 {p.feature_pages} 页 + 片尾 {p.credits_pages} 页（不可分）</div></div>
          <div className="kv"><div className="k">制备耗时</div><div className="v">{p.page_minutes} 分钟/页 × {p.feature_pages + p.credits_pages} 页 = {p.prep_total_minutes} 逻辑分钟</div></div>
          <div className="kv"><div className="k">更正时限</div><div className="v">确认齐 → 可放状态 ≤ {p.correction_limit_minutes} 逻辑分钟</div></div>
          <div className="kv"><div className="k">播放器部署</div><div className="v">自足协议：{p.player_deployment_minutes} 点位分钟（三点只直接打开自足对象）</div></div>
          <div className="kv"><div className="k">组件路线对比</div><div className="v">初次部署需 {p.component_route_deployment_minutes} 点位工作分钟（本系统不采用，仅列示）</div></div>
        </div>
        <ol className="rule-list mt12">
          {p.notes.map((n, i) => <li key={i}>{n}</li>)}
        </ol>
      </div>

      {/* 更正周期台账 */}
      <h2 className="section-title">⏳ 更正周期（30 逻辑分钟时限台账）</h2>
      <div className="card">
        {st.corrections.length === 0 && <Empty title="暂无更正" hint="制片正式采用修订后，姓名/合同/贡献更正将在此另建交付周期" />}
        {st.corrections.map((c) => (
          <div key={c.id} className={`change-item ${c.overdue ? 'late' : ''}`}>
            <div className="change-title">
              <Pill status={c.status} />
              <strong>{c.old_text} → {c.new_text}</strong>
              {c.within_limit && <span className="pill pill-ok">{c.used_minutes} ≤ 30 分钟</span>}
              {c.overdue && <span className="pill pill-bad">已超 30 分钟时限</span>}
            </div>
            <div className="change-desc">{c.summary}</div>
            <div className="change-meta">
              确认齐 {c.ready_min}′ ｜ 时限至 {c.deadline_min}′ ｜
              {c.playable_min !== null ? ` 可放状态 ${c.playable_min}′（用时 ${c.used_minutes} 分钟）` : ' 尚未交到可放状态'}
              {c.roll_id ? ` ｜ 承载修订 #${c.roll_id}` : ''}{c.object_id ? ` ｜ 对象 #${c.object_id}` : ''}
            </div>
          </div>
        ))}
      </div>

      {/* 制备任务 */}
      <h2 className="section-title">🏭 制备任务（输入在开始制备时固定快照）</h2>
      <div className="card">
        <div className="card-head">
          <div className="card-title">任务列表</div>
          {isProducer && <PrepLauncher st={st} busy={busy} onLaunch={(rollId) => run(() => api.startPrep(rollId), '制备任务已启动：输入快照已固定，推进逻辑时钟完成 22 页制备')} />}
        </div>
        {st.prep_jobs.length === 0 && <Empty title="尚无制备任务" hint="制片采用署名修订后，由制片启动正式制备" />}
        <div className="table-wrap">
          {st.prep_jobs.length > 0 && (
            <table className="table">
              <thead><tr><th>任务</th><th>署名修订</th><th>制备区间</th><th>页数</th><th>状态</th><th>对象</th></tr></thead>
              <tbody>
                {st.prep_jobs.map((j) => (
                  <tr key={j.id}>
                    <td className="mono">#{j.id}</td>
                    <td>修订 v{j.roll_version}</td>
                    <td className="mono">{j.start_min}′ → {j.finish_min}′（{j.finish_min - j.start_min} 分钟）</td>
                    <td>{j.page_count} 页</td>
                    <td><Pill status={j.status} /></td>
                    <td>{j.object_version ? <span className="mono">对象 v{j.object_version}</span> : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>

      {/* 放映对象 */}
      <h2 className="section-title">🎁 放映对象（真实制备包）</h2>
      <div className="grid grid-3">
        {st.objects.map((o) => (
          <div key={o.id} className="card">
            <div className="card-head">
              <div className="card-title">对象 v{o.version_no}</div>
              <Pill status={o.status} />
            </div>
            <div className="small">
              <div>修订 v{o.roll_version} × 剪辑清单 v{o.edit_list_version}</div>
              <div className="mono muted">hash {o.content_hash.slice(0, 16)}…</div>
              <div className="muted">制备 {o.created_min}′{o.ready_min !== null ? ` → 就绪 ${o.ready_min}′` : '（制备中）'}</div>
            </div>
            <div className="form-row mt8">
              <button className="btn btn-sm btn-ghost" onClick={() => setPreview(o)}>查看 22 页</button>
              {isProducer && o.status === 'ready' && (
                <button className="btn btn-sm btn-primary" disabled={busy} onClick={() => setDeliverTarget(o)}>投递到放映点</button>
              )}
            </div>
          </div>
        ))}
        {st.objects.length === 0 && <Empty title="尚无放映对象" />}
      </div>

      {/* 对象 22 页预览 */}
      <Modal open={!!preview} title={preview ? `对象 v${preview.version_no} · 22 页（20 正片 + 2 片尾）` : ''} onClose={() => setPreview(null)} wide>
        {preview?.pages && (
          <div>
            <div className="alert alert-info">
              <span>自足对象：以下 22 页为一个不可分整体，制备开始即固定；放映点核装这一份即可从头播到完整片尾。</span>
            </div>
            <div className="grid grid-4 mt12">
              {preview.pages.map((pg) => (
                <div key={pg.page} className="card card-tight" style={{ borderColor: pg.kind === 'credits' ? 'var(--amber)' : undefined }}>
                  <div className="small mono">P{pg.page} {pg.kind === 'credits' ? '🎬 片尾' : '🎞️ 正片'}</div>
                  <div className="small"><strong>{pg.title}</strong></div>
                  {pg.take_markers && (
                    <div className="small muted">
                      {pg.take_markers.map((m, i) => (
                        <div key={i} className="mono">{m.take_code} [{m.use_range[0]}-{m.use_range[1]}s]</div>
                      ))}
                      {pg.take_markers.length === 0 && <div>（过渡页）</div>}
                    </div>
                  )}
                  {pg.lines && (
                    <div className="small">
                      {pg.lines.map((ln, i) => (
                        <div key={i}><strong>{ln.name_text}</strong> <span className="muted">{ln.job_title}</span></div>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
      </Modal>

      {/* 投递 */}
      <DeliverModal
        target={deliverTarget}
        st={st}
        busy={busy}
        onClose={() => setDeliverTarget(null)}
        onDeliver={async (objectId, pointIds, tamper) => {
          await run(() => api.deliverObject(objectId, { point_ids: pointIds, tamper }),
            tamper === 'missing_credits' ? '已投递（模拟传输缺片尾页）：请到放映点页面接收并校验，缺件将被拒绝' : '已投递到放映点，请到放映点页面接收/校验/核装')
          setDeliverTarget(null)
        }}
      />
    </div>
  )
}

// ---------------------------------------------------------------- 制备启动

function PrepLauncher({ st, busy, onLaunch }: {
  st: ScreeningState
  busy: boolean
  onLaunch: (rollId: number) => Promise<void>
}) {
  const [rollId, setRollId] = useState<number | ''>('')
  const [rolls, setRolls] = useState<{ id: number; version: number; status: string }[]>([])
  useEffect(() => {
    api.creditsOverview().then((ov) => {
      setRolls(ov.rolls.filter((r) => r.status === 'adopted').map((r) => ({ id: r.id, version: r.version, status: r.status })))
    }).catch(() => undefined)
  }, [st.prep_jobs.length])
  const usedRollIds = new Set(st.prep_jobs.map((j) => j.roll_id))
  const available = rolls.filter((r) => !usedRollIds.has(r.id))
  return (
    <div className="form-row">
      <select className="input" value={rollId} onChange={(e) => setRollId(Number(e.target.value) || '')}>
        <option value="">选择当前采用的署名修订</option>
        {available.map((r) => <option key={r.id} value={r.id}>署名修订 v{r.version}</option>)}
      </select>
      <button className="btn btn-sm btn-green" disabled={busy || !rollId}
        onClick={() => onLaunch(Number(rollId))}>
        开始正式制备（22 页）
      </button>
    </div>
  )
}

// ---------------------------------------------------------------- 投递弹窗

function DeliverModal({ target, st, busy, onClose, onDeliver }: {
  target: ScreeningObjectInfo | null
  st: ScreeningState
  busy: boolean
  onClose: () => void
  onDeliver: (objectId: number, pointIds: number[] | undefined, tamper: string) => Promise<void>
}) {
  const [tamper, setTamper] = useState('none')
  const [pointId, setPointId] = useState<number | ''>('')
  useEffect(() => { setTamper('none'); setPointId('') }, [target])
  if (!target) return null
  return (
    <Modal open title={`投递对象 v${target.version_no} 到放映点`} onClose={onClose}>
      <div className="small muted">
        传输与校验不占制备时间；校验动作实际执行。可选择模拟「传输中片尾页缺失」验证缺件拒绝。
      </div>
      <div className="field mt12">
        <span className="field-label">目标放映点</span>
        <select className="input" value={pointId} onChange={(e) => setPointId(Number(e.target.value) || '')}>
          <option value="">全部三个放映点</option>
          {st.points.map((pt) => <option key={pt.id} value={pt.id}>{pt.name}</option>)}
        </select>
      </div>
      <div className="field">
        <span className="field-label">传输模拟</span>
        <select className="input" value={tamper} onChange={(e) => setTamper(e.target.value)}>
          <option value="none">完整传输（22 页全到）</option>
          <option value="missing_credits">模拟缺件：片尾 2 页传输丢失（校验必须拒绝）</option>
        </select>
      </div>
      <button className="btn btn-primary" disabled={busy}
        onClick={() => onDeliver(target.id, pointId ? [Number(pointId)] : undefined, tamper)}>
        投出
      </button>
    </Modal>
  )
}
