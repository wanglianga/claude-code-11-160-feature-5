import { useCallback, useEffect, useMemo, useState } from 'react'
import { api, ApiError } from '../api'
import { useAuth } from '../auth'
import type {
  CreditsDemoReport, CreditsOverview, CreditCandidate, CreditDispute, Take,
} from '../types'
import { Empty, ErrorBox, Field, Loading, Modal, Pill } from '../components/common'
import CreditsDemoReportView from '../components/CreditsDemoReport'

const BASIS_LABEL: Record<string, string> = {
  participation: '参加即保',
  on_screen: '实际入片',
}

export default function CreditsPage() {
  const { user } = useAuth()
  const [ov, setOv] = useState<CreditsOverview | null>(null)
  const [takes, setTakes] = useState<Take[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [actionError, setActionError] = useState('')
  const [report, setReport] = useState<CreditsDemoReport | null>(null)
  const [running, setRunning] = useState(false)
  const [busy, setBusy] = useState(false)

  const isProducer = user?.role === 'producer'
  const isPerson = user?.role === 'person'
  const canContrib = user?.role === 'ad' || user?.role === 'script'
  const canEditList = user?.role === 'ad' || isProducer

  const load = useCallback(async () => {
    const [o, t] = await Promise.all([api.creditsOverview(), api.takes({})])
    setOv(o)
    setTakes(t.filter((x) => x.status === 'stopped'))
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

  const runDemo = async () => {
    if (!window.confirm('将清空全部业务数据（账号保留）并运行署名核对与放映交付的完整演示。确定运行？')) return
    setRunning(true); setActionError('')
    try {
      const r = await api.runCreditsDemo()
      setReport(r)
      await load()
      window.scrollTo({ top: 0, behavior: 'smooth' })
    } catch (e) {
      setActionError(e instanceof Error ? e.message : '演示执行失败')
    } finally { setRunning(false) }
  }

  const openDisputes = useMemo(() => ov?.disputes.filter((d) => d.status === 'open') ?? [], [ov])
  const myPerson = useMemo(
    () => (user?.role === 'person' && user.person_id
      ? ov?.persons.find((p) => p.id === user.person_id) ?? null
      : null),
    [ov, user],
  )

  if (loading && !ov) return <Loading text="正在加载署名核对…" />
  if (error && !ov) return <ErrorBox message={error} onRetry={() => { setError(''); setLoading(true); load().catch(() => undefined).finally(() => setLoading(false)) }} />
  if (!ov) return null

  return (
    <div>
      <div className="page-head between wrap">
        <div>
          <h1 className="page-title">🪪 演职员署名核对</h1>
          <p className="page-desc">
            自然人身份、本人确认的公开姓名、角色工种与虚构合同依据分开管理；候选永远从真实贡献 ×
            剪辑采用清单重新推导——参加即保不因未入片删除，实际入片须有相交证据。
          </p>
        </div>
        <div className="demo-run-bar">
          <button className="btn btn-amber" onClick={runDemo} disabled={running}>
            {running ? '演示编排执行中…' : '🎯 一键运行署名与放映演示'}
          </button>
        </div>
      </div>

      {actionError && <ErrorBox message={actionError} onRetry={() => setActionError('')} />}
      {notice && <div className="alert alert-ok"><span>✅ {notice}</span></div>}
      {report && <CreditsDemoReportView report={report} />}

      {/* ============ 剪辑采用清单 ============ */}
      <h2 className="section-title">🎞️ 剪辑采用清单（署名核对与放映制备的基准）</h2>
      <div className="grid grid-2">
        <div className="card">
          <div className="card-head">
            <div className="card-title">清单版本</div>
            {canEditList && <EditListDraftButton takes={takes} busy={busy} onCreate={(entries, note) => run(() => api.createEditList({ entries, note }), '已创建剪辑清单草稿，待制片采用')} />}
          </div>
          {ov.edit_lists.length === 0 && <Empty title="尚无剪辑清单" hint="由导演助理/制片建立草稿，制片正式采用后生效" />}
          {ov.edit_lists.map((el) => (
            <div key={el.id} className="change-item">
              <div className="change-title">
                <span className="mono">清单 v{el.version}</span> <Pill status={el.status} />
                <span className="small muted">共 {el.total_seconds} 秒</span>
                {isProducer && el.status === 'draft' && (
                  <button className="btn btn-xs btn-green" disabled={busy}
                    onClick={() => run(() => api.adoptEditList(el.id), `剪辑清单 v${el.version} 已正式采用，候选已重核`)}>
                    制片采用
                  </button>
                )}
              </div>
              <div className="change-meta">{el.note}{el.adopted_by_name ? ` ｜ ${el.adopted_by_name} 采用 @ ${el.adopted_min}′` : ''}</div>
              <div className="change-desc">
                {el.entries.map((e) => (
                  <span key={e.id} className="pill pill-muted" style={{ margin: '0 6px 4px 0' }}>
                    {e.seq}. {e.take_code} [{e.use_start_sec}–{e.use_end_sec}s] {e.label}
                  </span>
                ))}
              </div>
            </div>
          ))}
        </div>

        {/* ============ 制片争议 ============ */}
        <div className="card">
          <div className="card-head">
            <div className="card-title">⚖️ 制片争议（缺证 / 排序）</div>
            <span className="pill pill-warn">{openDisputes.length} 未决</span>
          </div>
          {ov.disputes.length === 0 && <Empty title="暂无争议" />}
          {ov.disputes.map((d) => (
            <DisputeCard key={d.id} d={d} ov={ov} isProducer={isProducer} busy={busy} run={run} />
          ))}
        </div>
      </div>

      {/* ============ 贡献与采用对照 ============ */}
      <h2 className="section-title">🧾 贡献与采用对照（当前候选，每次从真实贡献重核）</h2>
      <div className="card">
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr><th>署名候选</th><th>工种</th><th>合同依据</th><th>状态</th><th>贡献来源 × 采用秒段</th></tr>
            </thead>
            <tbody>
              {ov.candidates.map((c) => (
                <CandidateRow key={c.contract_id} c={c} />
              ))}
            </tbody>
          </table>
        </div>
        <div className="small muted mt8">
          同工种多镜贡献只列一项署名但保留全部支持来源；同名不同人按自然人分列，永不合并；
          排序按制片批准的工种组序 + 组内序号，不由系统排尊卑。
        </div>
      </div>

      {/* ============ 人员 / 合同 / 本人确认 ============ */}
      <h2 className="section-title">👤 自然人 · 虚构合同 · 本人确认</h2>
      <div className="grid grid-2">
        <div className="card">
          <div className="card-head"><div className="card-title">自然人与合同（身份 / 姓名 / 工种 / 合同四分）</div></div>
          <div className="table-wrap">
            <table className="table">
              <thead><tr><th>自然人</th><th>当前公开姓名</th><th>合同（工种 × 依据）</th></tr></thead>
              <tbody>
                {ov.persons.map((p) => (
                  <tr key={p.id}>
                    <td>
                      <strong className="mono small">{p.code}</strong>
                      <div className="small muted">{p.identity_note}</div>
                    </td>
                    <td><strong>{p.current_name ?? '—'}</strong></td>
                    <td className="small">
                      {ov.contracts.filter((c) => c.person_id === p.id).map((c) => (
                        <div key={c.id}>
                          <span className="mono">{c.contract_no}</span> {c.job_group_label}·{c.job_title}
                          <Pill status={c.basis === 'participation' ? 'participation' : 'ok'} text={BASIS_LABEL[c.basis]} />
                          {c.status === 'excluded' && <Pill status="excluded" />}
                          <span className="muted"> 组内序 {c.seq_in_group}</span>
                        </div>
                      ))}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="flex" style={{ flexDirection: 'column', gap: 16 }}>
          {isPerson && myPerson && (
            <NameConfirmCard
              personId={myPerson.id}
              currentName={myPerson.current_name}
              busy={busy}
              onConfirm={(name, note) => run(() => api.confirmName({ person_id: myPerson.id, name_text: name, note }),
                `已确认公开姓名「${name}」；若已有正式署名修订，将自动登记更正周期（30 逻辑分钟时限）`)}
            />
          )}
          <div className="card">
            <div className="card-head"><div className="card-title">本人确认记录（最新一条为当前姓名）</div></div>
            <div style={{ maxHeight: 300, overflowY: 'auto' }}>
              {ov.name_confirmations.slice().reverse().map((n) => (
                <div key={n.id} className="note-item">
                  <div className="note-meta">
                    <strong>{n.name_text}</strong>（{ov.persons.find((p) => p.id === n.person_id)?.code}）
                    ｜本人账号 {n.confirmed_by_name} ｜ {new Date(n.created_at).toLocaleString()}
                  </div>
                  <div>{n.note || '—'}</div>
                </div>
              ))}
            </div>
          </div>

          {canContrib && (
            <ContributionCard ov={ov} takes={takes} busy={busy}
              onAdd={(b) => run(() => api.createContribution(b), '参与记录已登记，候选已重核')} />
          )}
        </div>
      </div>

      {/* ============ 署名修订 ============ */}
      <h2 className="section-title">📜 署名修订（制片正式采用；更正另建修订不覆盖旧版）</h2>
      <div className="card">
        <div className="card-head">
          <div className="card-title">修订版本</div>
          {isProducer && (
            <button className="btn btn-sm btn-green" disabled={busy || openDisputes.length > 0}
              title={openDisputes.length > 0 ? '有未决争议，须先裁定' : '以当前候选与本人确认为准采用新修订'}
              onClick={() => run(() => api.adoptRoll('制片在页面手工采用'), '新署名修订已正式采用，可前往「制备与交付」开始制备')}>
              采用当前候选为新修订
            </button>
          )}
        </div>
        {openDisputes.length > 0 && isProducer && (
          <div className="alert alert-warn"><span>⚠️ 有 {openDisputes.length} 起未决争议，制片须先裁定再采用署名修订。</span></div>
        )}
        {ov.rolls.length === 0 && <Empty title="尚无署名修订" hint="制片在争议清零且全员本人确认后采用" />}
        {ov.rolls.map((r) => (
          <div key={r.id} className="change-item">
            <div className="change-title">
              <span className="mono">署名修订 v{r.version}</span> <Pill status={r.status} />
              <span className="small muted">基于剪辑清单 v{r.edit_list_version} ｜ {r.adopted_by_name} 采用 @ {r.adopted_min}′</span>
            </div>
            <div className="change-meta">{r.note}</div>
            <div className="table-wrap mt8">
              <table className="table">
                <thead><tr><th>序</th><th>姓名（采用时快照）</th><th>工种</th><th>依据</th><th>支持来源</th></tr></thead>
                <tbody>
                  {r.lines.map((ln) => (
                    <tr key={ln.id}>
                      <td className="mono small">{ln.group_order}-{ln.seq_in_group}</td>
                      <td>
                        <strong>{ln.name_text}</strong>
                        {ln.current_name && ln.current_name !== ln.name_text && (
                          <span className="pill pill-warn" title="本人已确认新姓名，待新修订承载">现名 {ln.current_name}</span>
                        )}
                        <div className="small muted">{ln.person_code} ｜ 确认 #{ln.name_confirmation_id}</div>
                      </td>
                      <td className="small">{ln.job_group_label}·{ln.job_title}</td>
                      <td><Pill status={ln.basis === 'participation' ? 'participation' : 'ok'} text={BASIS_LABEL[ln.basis] ?? ln.basis} /></td>
                      <td className="small">
                        {ln.evidence.length === 0 && <span className="muted">参加即保（无需入片证据）</span>}
                        {ln.evidence.map((e, i) => (
                          <div key={i} className="mono">
                            {e.take_code} 贡献[{e.range[0]}-{e.range[1]}s]
                            {e.intersections.map((x, j) => (
                              <span key={j}> ∩采用[{x.used[0]}-{x.used[1]}]→[{x.intersection[0]}-{x.intersection[1]}]s</span>
                            ))}
                          </div>
                        ))}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

// ---------------------------------------------------------------- 候选行

function CandidateRow({ c }: { c: CreditCandidate }) {
  const statusText: Record<string, string> = {
    ok: `证据齐备（${c.adopted_evidence_count} 段相交）`,
    no_evidence: '缺证待裁',
    participation: '参加即保',
  }
  return (
    <tr>
      <td>
        <strong>{c.name_text ?? '（未确认姓名）'}</strong>
        <div className="small muted">{c.person_code}</div>
      </td>
      <td className="small">{c.job_group_label}·{c.job_title}<div className="muted">组内序 {c.seq_in_group}</div></td>
      <td className="small">
        <span className="mono">{c.contract_no}</span>
        <Pill status={c.basis === 'participation' ? 'participation' : 'ok'} text={BASIS_LABEL[c.basis]} />
      </td>
      <td><Pill status={c.status} text={statusText[c.status]} /></td>
      <td className="small">
        {c.evidence.length === 0 && <span className="muted">无入片贡献记录</span>}
        {c.evidence.map((e) => (
          <div key={e.contribution_id} className="mono" style={{ color: e.adopted ? 'inherit' : 'var(--red)' }}>
            {e.take_code} [{e.range[0]}-{e.range[1]}s]
            {e.intersections.length > 0
              ? e.intersections.map((x, j) => <span key={j}> ∩[{x.used[0]}-{x.used[1]}]→<strong>[{x.intersection[0]}-{x.intersection[1]}]</strong></span>)
              : ' ∩采用=∅（未入片）'}
          </div>
        ))}
      </td>
    </tr>
  )
}

// ---------------------------------------------------------------- 争议卡

function DisputeCard({ d, ov, isProducer, busy, run }: {
  d: CreditDispute
  ov: CreditsOverview
  isProducer: boolean
  busy: boolean
  run: (fn: () => Promise<unknown>, okMsg: string) => Promise<void>
}) {
  const [note, setNote] = useState('')
  const [seqs, setSeqs] = useState<Record<number, number>>({})
  const groupContracts = d.kind === 'ordering'
    ? ov.contracts.filter((c) => c.status === 'active' && d.detail.includes(`组${c.job_group_id}：`))
    : []
  return (
    <div className={`change-item ${d.status === 'open' ? 'late' : ''}`}>
      <div className="change-title">
        <Pill status={d.kind === 'no_evidence' ? 'no_evidence' : 'open'}
          text={d.kind === 'no_evidence' ? '缺证争议' : '排序争议'} />
        <Pill status={d.status} />
        {d.person_name && <strong>{d.person_name}</strong>}
      </div>
      <div className="change-desc">{d.detail}</div>
      {d.status === 'resolved' && (
        <div className="change-meta">裁定：{d.resolution_action} ｜ {d.resolved_by_name} ｜ {d.resolution_note}</div>
      )}
      {d.status === 'open' && isProducer && d.kind === 'no_evidence' && (
        <div className="mt8">
          <textarea className="input" rows={2} placeholder="裁定依据（≥10 字）：撤下本条署名，参与事实保留…"
            value={note} onChange={(e) => setNote(e.target.value)} />
          <button className="btn btn-sm btn-danger mt8" disabled={busy || note.trim().length < 10}
            onClick={() => run(() => api.resolveDispute(d.id, { action: 'remove', note }), '缺证争议已裁定撤下（参与事实保留）')}>
            裁定撤下本条署名
          </button>
        </div>
      )}
      {d.status === 'open' && isProducer && d.kind === 'ordering' && (
        <div className="mt8">
          {groupContracts.map((c) => (
            <div key={c.id} className="form-row">
              <span className="small">{c.person_name}·{c.job_title}</span>
              <input className="input" type="number" style={{ width: 90 }}
                defaultValue={c.seq_in_group}
                onChange={(e) => setSeqs((s) => ({ ...s, [c.id]: Number(e.target.value) }))} />
            </div>
          ))}
          <button className="btn btn-sm btn-green mt8" disabled={busy}
            onClick={() => run(
              () => api.approveOrderPlan({
                group_orders: [],
                seq_updates: groupContracts.map((c) => ({ contract_id: c.id, seq_in_group: seqs[c.id] ?? c.seq_in_group })),
              }),
              '制片已批准组内序号，排序争议解决',
            )}>
            批准组内序号
          </button>
        </div>
      )}
    </div>
  )
}

// ---------------------------------------------------------------- 本人确认卡

function NameConfirmCard({ personId, currentName, busy, onConfirm }: {
  personId: number
  currentName: string | null
  busy: boolean
  onConfirm: (name: string, note: string) => Promise<void>
}) {
  const [name, setName] = useState(currentName ?? '')
  const [note, setNote] = useState('')
  useEffect(() => { setName(currentName ?? '') }, [currentName])
  return (
    <div className="card">
      <div className="card-head"><div className="card-title">✍️ 本人确认公开姓名</div></div>
      <div className="small muted">
        只有本人账号能确认自己的公开姓名；系统排序与点赞均不能代替本人确认。
        若已有正式署名修订，改名将登记更正周期并触发整份重新制备与三点重新交付。
      </div>
      <Field label="公开姓名文字">
        <input className="input" value={name} onChange={(e) => setName(e.target.value)} maxLength={40} />
      </Field>
      <Field label="确认备注（可选）">
        <input className="input" value={note} onChange={(e) => setNote(e.target.value)} placeholder="如：更正同音字" />
      </Field>
      <button className="btn btn-primary" disabled={busy || !name.trim() || name.trim() === currentName}
        onClick={() => onConfirm(name.trim(), note)}>
        本人确认提交
      </button>
      {name.trim() !== (currentName ?? '') && currentName && (
        <div className="small mt8" style={{ color: 'var(--amber)' }}>
          将由「{currentName}」更正为「{name.trim()}」：更正另建交付，不覆盖已投放对象与过去放映事实。
        </div>
      )}
    </div>
  )
}

// ---------------------------------------------------------------- 参与记录登记卡

function ContributionCard({ ov, takes, busy, onAdd }: {
  ov: CreditsOverview
  takes: Take[]
  busy: boolean
  onAdd: (b: { person_id: number; contract_id: number; take_id: number; start_sec: number; end_sec: number; note: string }) => Promise<void>
}) {
  const activeContracts = ov.contracts.filter((c) => c.status === 'active')
  const [contractId, setContractId] = useState<number | ''>('')
  const [takeId, setTakeId] = useState<number | ''>('')
  const [start, setStart] = useState(0)
  const [end, setEnd] = useState(10)
  const [note, setNote] = useState('')
  const ct = activeContracts.find((c) => c.id === Number(contractId))
  return (
    <div className="card">
      <div className="card-head"><div className="card-title">➕ 登记参与记录（贡献秒段 × 真实条次）</div></div>
      <Field label="合同（人 × 工种）">
        <select className="input" value={contractId} onChange={(e) => setContractId(Number(e.target.value) || '')}>
          <option value="">选择合同</option>
          {activeContracts.map((c) => (
            <option key={c.id} value={c.id}>{c.person_name} ｜ {c.job_group_label}·{c.job_title}（{c.contract_no}）</option>
          ))}
        </select>
      </Field>
      <Field label="条次">
        <select className="input" value={takeId} onChange={(e) => setTakeId(Number(e.target.value) || '')}>
          <option value="">选择已停机条次</option>
          {takes.map((t) => <option key={t.id} value={t.id}>{t.code}</option>)}
        </select>
      </Field>
      <div className="form-row">
        <Field label="起（秒）"><input className="input" type="number" value={start} onChange={(e) => setStart(Number(e.target.value))} /></Field>
        <Field label="止（秒）"><input className="input" type="number" value={end} onChange={(e) => setEnd(Number(e.target.value))} /></Field>
      </div>
      <Field label="贡献说明"><input className="input" value={note} onChange={(e) => setNote(e.target.value)} /></Field>
      <button className="btn btn-primary" disabled={busy || !ct || !takeId || end <= start}
        onClick={() => onAdd({ person_id: ct!.person_id, contract_id: ct!.id, take_id: Number(takeId), start_sec: start, end_sec: end, note })}>
        登记并重核候选
      </button>
    </div>
  )
}

// ---------------------------------------------------------------- 剪辑清单草稿

function EditListDraftButton({ takes, busy, onCreate }: {
  takes: Take[]
  busy: boolean
  onCreate: (entries: Record<string, unknown>[], note: string) => Promise<void>
}) {
  const [open, setOpen] = useState(false)
  const [note, setNote] = useState('')
  const [rows, setRows] = useState<{ take_id: number | ''; start: number; end: number; label: string }[]>([])
  const addRow = () => setRows((r) => [...r, { take_id: '', start: 0, end: 30, label: '' }])
  const valid = rows.length > 0 && rows.every((r) => r.take_id && r.end > r.start)
  return (
    <>
      <button className="btn btn-sm btn-primary" onClick={() => setOpen(true)}>新建清单修订</button>
      <Modal open={open} title="新建剪辑采用清单修订（草稿）" onClose={() => setOpen(false)} wide>
        <div className="small muted">
          采用段直接引用主任务已停机条次的秒段；制片采用后，署名候选将从真实贡献按新清单重核。
        </div>
        <Field label="修订说明">
          <input className="input" value={note} onChange={(e) => setNote(e.target.value)} placeholder="如：剪掉开场段、纳入补拍镜" />
        </Field>
        {rows.map((r, i) => (
          <div key={i} className="form-row">
            <span className="order-num">{i + 1}</span>
            <select className="input" value={r.take_id}
              onChange={(e) => setRows((rs) => rs.map((x, j) => j === i ? { ...x, take_id: Number(e.target.value) || '' } : x))}>
              <option value="">选择条次</option>
              {takes.map((t) => <option key={t.id} value={t.id}>{t.code}</option>)}
            </select>
            <input className="input" type="number" style={{ width: 80 }} value={r.start}
              onChange={(e) => setRows((rs) => rs.map((x, j) => j === i ? { ...x, start: Number(e.target.value) } : x))} />
            <span>–</span>
            <input className="input" type="number" style={{ width: 80 }} value={r.end}
              onChange={(e) => setRows((rs) => rs.map((x, j) => j === i ? { ...x, end: Number(e.target.value) } : x))} />
            <input className="input" placeholder="段标签" value={r.label}
              onChange={(e) => setRows((rs) => rs.map((x, j) => j === i ? { ...x, label: e.target.value } : x))} />
            <button className="btn btn-xs btn-ghost" onClick={() => setRows((rs) => rs.filter((_, j) => j !== i))}>✕</button>
          </div>
        ))}
        <div className="form-row mt8">
          <button className="btn btn-sm btn-ghost" onClick={addRow}>+ 添加采用段</button>
          <button className="btn btn-sm btn-primary" disabled={busy || !valid}
            onClick={async () => {
              await onCreate(rows.map((r) => ({ take_id: r.take_id, use_start_sec: r.start, use_end_sec: r.end, label: r.label })), note)
              setOpen(false); setRows([]); setNote('')
            }}>
            创建草稿
          </button>
        </div>
      </Modal>
    </>
  )
}
