import type { CreditsDemoReport } from '../types'
import { Pill } from './common'

/** 署名核对与实际放映交付 一键演示的结构化报告（27 个核对点 + 交付终态汇总）。 */
export default function CreditsDemoReportView({ report }: { report: CreditsDemoReport }) {
  const failed = report.checkpoints.filter((c) => !c.passed)
  const corr = report.final.corrections[0]
  return (
    <div className="mt16">
      <div className={`alert ${report.all_checkpoints_passed ? 'alert-ok' : 'alert-error'}`}>
        <span>
          {report.all_checkpoints_passed
            ? `✅ 署名核对与放映交付演示全部 ${report.checkpoints.length} 个核对点通过，系统停留在演示终态（可到署名核对 / 制备交付 / 放映点页面继续操作）。`
            : `⚠️ 有 ${failed.length} 个核对点未通过，请查看下方红色条目。`}
        </span>
      </div>

      <div className="grid grid-4 mt12">
        <div className="stat-tile accent-green">
          <div className="stat-value">{report.checkpoints.filter((c) => c.passed).length}/{report.checkpoints.length}</div>
          <div className="stat-label">核对点通过</div>
        </div>
        <div className="stat-tile accent-blue">
          <div className="stat-value">{report.final.clock_minutes}</div>
          <div className="stat-label">逻辑时钟（分钟）</div>
        </div>
        <div className="stat-tile accent-amber">
          <div className="stat-value">{report.final.objects.length}</div>
          <div className="stat-label">自足放映对象版本</div>
        </div>
        <div className="stat-tile accent-green">
          <div className="stat-value">{corr ? `${corr.used_minutes}≤30` : '—'}</div>
          <div className="stat-label">姓名更正交到可放状态用时（逻辑分钟）</div>
        </div>
      </div>

      <div className="grid grid-2 mt16">
        <div className="card">
          <div className="card-head"><div className="card-title">🧪 场景核对时间线</div></div>
          <div style={{ maxHeight: 560, overflowY: 'auto', paddingRight: 6 }}>
            {report.checkpoints.map((c, i) => (
              <div key={i} className={`checkpoint ${c.passed ? 'pass' : 'fail'}`}>
                <span className="cp-icon">{c.passed ? '✓' : '✕'}</span>
                <div className="flex1">
                  <div className="cp-beat">{c.beat}</div>
                  <div className="cp-title">{c.title}</div>
                  <div className="cp-detail">期望：{c.expectation}</div>
                  <div className="cp-detail">实际：{c.actual}</div>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="flex" style={{ flexDirection: 'column', gap: 16 }}>
          <div className="card">
            <div className="card-head"><div className="card-title">🎞️ 剪辑清单 / 署名修订 / 放映对象版本</div></div>
            <div className="table-wrap">
              <table className="table">
                <thead><tr><th>剪辑清单</th><th>署名修订</th><th>放映对象</th></tr></thead>
                <tbody>
                  {report.final.edit_list_versions.map((el, i) => {
                    const roll = report.final.roll_versions[i]
                    const obj = report.final.objects[i]
                    return (
                      <tr key={el.version}>
                        <td><span className="mono small">清单 v{el.version}</span> <Pill status={el.status} /> <span className="small muted">{el.entries} 段</span></td>
                        <td>{roll ? <><span className="mono small">修订 v{roll.version}</span> <Pill status={roll.status} /> <span className="small muted">{roll.lines} 行</span></> : '—'}</td>
                        <td>{obj ? <><span className="mono small">对象 v{obj.version_no}</span> <Pill status={obj.status} /> <span className="small muted">{obj.pages} 页 @{obj.ready_min}′</span></> : '—'}</td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
            {corr && (
              <div className="mt12 small">
                <strong>更正周期：</strong>{corr.old_text} → <strong style={{ color: 'var(--green)' }}>{corr.new_text}</strong>
                ｜确认齐 {corr.ready_min}′ → 可放 {corr.playable_min}′（用时 {corr.used_minutes} 分钟，限 30）
                <Pill status={corr.status} />
              </div>
            )}
          </div>

          <div className="card">
            <div className="card-head"><div className="card-title">📽️ 三个放映点终态</div></div>
            <div className="table-wrap">
              <table className="table">
                <thead><tr><th>放映点</th><th>当前安装</th><th>投递记录</th></tr></thead>
                <tbody>
                  {report.final.points.map((p) => (
                    <tr key={p.code}>
                      <td><strong>{p.name}</strong></td>
                      <td>
                        {p.installed_version ? (
                          <>对象 v{p.installed_version}{' '}
                            {p.is_latest
                              ? <span className="pill pill-ok">最新</span>
                              : <span className="pill pill-warn">旧版</span>}</>
                        ) : <span className="muted">未安装</span>}
                      </td>
                      <td className="small">
                        {p.deliveries.map((d) => (
                          <div key={d.id} className="mono">
                            #{d.id} 对象v{d.object_version ?? '?'} → <Pill status={d.status} />
                            {d.tamper !== 'none' && <span className="pill pill-bad">缺件模拟</span>}
                          </div>
                        ))}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="card">
            <div className="card-head"><div className="card-title">👤 本人确认记录（姓名文字只能本人给出）</div></div>
            <div className="small">
              {report.final.name_confirmations.map((n) => (
                <span key={n.id} className="pill pill-muted" style={{ margin: '0 6px 6px 0' }}>
                  #{n.id} {n.name_text}
                </span>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
