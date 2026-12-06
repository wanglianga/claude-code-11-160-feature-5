import { useCallback, useEffect, useState } from 'react'
import { api, ApiError } from '../api'
import type { DeliveryInfo, PlaybackInfo, PlaybackTrace, ScreeningPointInfo, ScreeningState } from '../types'
import { Empty, ErrorBox, Loading, Modal, Pill } from '../components/common'

export default function ScreensPage() {
  const [st, setSt] = useState<ScreeningState | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [actionError, setActionError] = useState('')
  const [busy, setBusy] = useState(false)
  const [lastPlay, setLastPlay] = useState<PlaybackInfo | null>(null)
  const [trace, setTrace] = useState<PlaybackTrace | null>(null)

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
      await load()
    } finally { setBusy(false) }
  }

  const play = async (point: ScreeningPointInfo) => {
    setBusy(true); setActionError(''); setNotice('')
    try {
      const pb = await api.playPoint(point.id)
      setLastPlay(pb)
      setNotice(`${point.name} 实际放映完成：从正片第 1 页逐页播到片尾第 22 页，观众看到 ${pb.names_seen.length} 条署名。`)
      await load()
    } catch (e) {
      setActionError(e instanceof ApiError ? e.message : '放映失败')
    } finally { setBusy(false) }
  }

  const openTrace = async (playbackId: number) => {
    try {
      setTrace(await api.playbackTrace(playbackId))
    } catch (e) {
      setActionError(e instanceof Error ? e.message : '回查失败')
    }
  }

  if (loading && !st) return <Loading text="正在加载放映点…" />
  if (error && !st) return <ErrorBox message={error} onRetry={() => window.location.reload()} />
  if (!st) return null

  return (
    <div>
      <div className="page-head between wrap">
        <div>
          <h1 className="page-title">📽️ 三个本地放映点</h1>
          <p className="page-desc">
            既有点只直接打开一个自足放映对象、不识别组件清单：核装一份即可从头播到完整片尾。
            缺片尾页的对象必须拒绝；旧完整对象仍可明确标旧版播放，不能冒新署名，也不可远程收回。
          </p>
        </div>
        <div className="demo-run-bar">
          <span className="pill pill-blue">逻辑时钟 {st.clock_minutes}′</span>
        </div>
      </div>

      {actionError && <ErrorBox message={actionError} onRetry={() => setActionError('')} />}
      {notice && <div className="alert alert-ok"><span>✅ {notice}</span></div>}

      {lastPlay && (
        <div className="card">
          <div className="card-head">
            <div className="card-title">🎟️ 最近一次实际放映：{lastPlay.point_name} · 对象 v{lastPlay.object_version}</div>
            {!lastPlay.is_current && <span className="pill pill-warn">旧版放映（不冒新署名）</span>}
          </div>
          <div className="small">
            逐页播放：{lastPlay.pages_played.length} 页（P{lastPlay.pages_played[0]} → P{lastPlay.pages_played[lastPlay.pages_played.length - 1]}）
            <button className="btn btn-xs btn-ghost" onClick={() => openTrace(lastPlay.id)}>观众名字回查</button>
          </div>
          <div className="mt8">
            {lastPlay.names_seen.map((n, i) => (
              <span key={i} className="pill pill-muted" style={{ margin: '0 6px 6px 0' }}>
                {n.name_text} · {n.job_title}
              </span>
            ))}
          </div>
        </div>
      )}

      <div className="grid grid-3">
        {st.points.map((pt) => (
          <PointCard
            key={pt.id}
            pt={pt}
            busy={busy}
            onReceive={(d) => run(() => api.receiveDelivery(d.id), `${pt.name} 已接收对象 v${d.object_version}（待校验核装）`)}
            onVerify={(d) => run(() => api.verifyDelivery(d.id),
              d.tamper !== 'none' ? '校验已实际执行（缺件将被拒绝，见校验明细）' : '校验通过，可以核装')}
            onInstall={(d) => run(() => api.installDelivery(d.id), `${pt.name} 已核装对象 v${d.object_version}，可实际放映`)}
            onPlay={() => play(pt)}
            onTrace={openTrace}
          />
        ))}
      </div>

      {/* 回查弹窗 */}
      <Modal open={!!trace} title="观众实际看到的名字 · 回查依据" onClose={() => setTrace(null)} wide>
        {trace && (
          <div>
            <div className="alert alert-info">
              <span>
                放映对象 v{trace.object_version}（{trace.is_current ? '当前最新版' : '旧版'}）——
                每个名字都可回查所用剪辑、合同依据与本人确认。
              </span>
            </div>
            <div className="table-wrap mt12">
              <table className="table">
                <thead><tr><th>观众看到</th><th>合同依据</th><th>入片证据</th><th>本人确认</th><th>版本链</th></tr></thead>
                <tbody>
                  {trace.names.map((n, i) => (
                    <tr key={i}>
                      <td><strong>{n.name_text}</strong><div className="small muted">{n.job_title} ｜ P{n.page}</div></td>
                      <td className="small">
                        {n.contract ? (
                          <>
                            <span className="mono">{n.contract.contract_no}</span>
                            <div className="muted">{n.contract.basis === 'participation' ? '参加即保' : '实际入片'}</div>
                          </>
                        ) : '—'}
                      </td>
                      <td className="small mono">
                        {n.evidence.length === 0 && <span className="muted">无需入片证据</span>}
                        {n.evidence.map((e, j) => (
                          <div key={j}>{e.take_code} [{e.range[0]}-{e.range[1]}s]</div>
                        ))}
                      </td>
                      <td className="small">
                        {n.name_confirmation ? <>确认 #{n.name_confirmation.id}「{n.name_confirmation.name_text}」</> : '—'}
                      </td>
                      <td className="small mono">剪辑 v{n.edit_list_version} ｜ 修订 v{n.roll_version} ｜ 对象 v{n.object_version}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </Modal>
    </div>
  )
}

// ---------------------------------------------------------------- 放映点卡片

function PointCard({ pt, busy, onReceive, onVerify, onInstall, onPlay, onTrace }: {
  pt: ScreeningPointInfo
  busy: boolean
  onReceive: (d: DeliveryInfo) => Promise<void>
  onVerify: (d: DeliveryInfo) => Promise<void>
  onInstall: (d: DeliveryInfo) => Promise<void>
  onPlay: () => Promise<void>
  onTrace: (playbackId: number) => Promise<void>
}) {
  const activeDeliveries = pt.deliveries.filter((d) => !['superseded'].includes(d.status))
  return (
    <div className="card">
      <div className="card-head">
        <div className="card-title">📽️ {pt.name}</div>
        {pt.installed_version ? (
          pt.installed_is_latest
            ? <span className="pill pill-ok">对象 v{pt.installed_version} · 最新</span>
            : <span className="pill pill-warn">对象 v{pt.installed_version} · 旧版待更新</span>
        ) : <span className="pill pill-muted">未核装</span>}
      </div>
      <div className="small muted">{pt.player_note}</div>

      <div className="mt12">
        <div className="small"><strong>投递箱</strong></div>
        {activeDeliveries.length === 0 && <div className="small muted">（空）</div>}
        {activeDeliveries.map((d) => (
          <div key={d.id} className="change-item" style={{ padding: '8px 10px' }}>
            <div className="change-title small">
              <span className="mono">对象 v{d.object_version}</span>
              <Pill status={d.status} />
              {d.tamper !== 'none' && <span className="pill pill-bad">缺件模拟</span>}
            </div>
            {d.status === 'sent' && (
              <button className="btn btn-xs btn-primary mt8" disabled={busy} onClick={() => onReceive(d)}>接收</button>
            )}
            {d.status === 'received' && (
              <button className="btn btn-xs btn-primary mt8" disabled={busy} onClick={() => onVerify(d)}>校验（实际执行）</button>
            )}
            {d.status === 'verified' && (
              <button className="btn btn-xs btn-green mt8" disabled={busy} onClick={() => onInstall(d)}>核装</button>
            )}
            {d.verify_log.length > 0 && (
              <div className="mt8">
                {d.verify_log.map((v, i) => (
                  <div key={i} className="small" style={{ color: v.passed ? 'var(--green)' : 'var(--red)' }}>
                    {v.passed ? '✓' : '✕'} {v.check}：{v.detail}
                  </div>
                ))}
              </div>
            )}
            {d.status === 'rejected' && <div className="small mt8" style={{ color: 'var(--red)' }}>{d.reject_reason}</div>}
          </div>
        ))}
      </div>

      <div className="form-row mt12">
        <button className="btn btn-sm btn-amber" disabled={busy || !pt.installed_object_id} onClick={onPlay}>
          ▶ 实际放映（正片 → 完整片尾）
        </button>
      </div>

      <div className="mt12">
        <div className="small"><strong>放映记录</strong></div>
        {pt.playbacks.length === 0 && <div className="small muted">（尚无放映）</div>}
        {pt.playbacks.slice().reverse().map((pb) => (
          <div key={pb.id} className="note-item">
            <div className="note-meta">
              对象 v{pb.object_version} @ {pb.started_min}′ ｜ {pb.pages_played.length} 页
              {pb.is_current ? <span className="pill pill-ok">当前版</span> : <span className="pill pill-warn">旧版</span>}
              <button className="btn btn-xs btn-ghost" onClick={() => onTrace(pb.id)}>回查</button>
            </div>
            <div className="small">观众看到：{pb.names_seen.map((n) => n.name_text).join('、') || '—'}</div>
          </div>
        ))}
      </div>
    </div>
  )
}
