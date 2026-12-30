import type { EvalCount, EvalSuiteRow } from '@/api/types'
import { Badge, Card, EmptyState } from '@/components/ui'
import { formatDateTime, formatPercent, humanize } from '@/lib/format'

import { configLabel, suiteAbout, suiteLabel } from './evalSuites'

const TH = 'px-4 py-2.5 font-medium'
const TD = 'px-4 py-3 tabular-nums'

/** `30/30` with the range the true rate may lie in: 30 of 30 is not "certain". */
function Score({ value }: { value: EvalCount }) {
  if (value.n === 0) return <span className="text-muted">—</span>
  return (
    <>
      <span className="font-medium">
        {value.hits}/{value.n}
      </span>
      {value.ci && (
        <span className="block whitespace-nowrap text-xs text-muted">
          {formatPercent(value.ci[0], 0)}–{formatPercent(value.ci[1], 0)}
        </span>
      )}
    </>
  )
}

function SilentErrors({ value }: { value: EvalCount }) {
  return (
    <>
      <Badge tone={value.hits === 0 ? 'ok' : 'bad'}>
        {value.hits} of {value.n}
      </Badge>
      {value.ci && (
        <span className="mt-0.5 block whitespace-nowrap text-xs text-muted">could be up to {formatPercent(value.ci[1], 0)}</span>
      )}
    </>
  )
}

function notes(row: EvalSuiteRow): string[] {
  const out: string[] = []
  const policies = Object.entries(row.by_policy)
  if (row.suite === 'golden' && row.config === 'default' && policies.length > 1) {
    const parts = policies.map(([code, t]) => `${code} ${t.decisions.hits}/${t.decisions.n}`).join(', ')
    out.push(`${parts}. A policy without an ingested wording goes to a human: there is no clause to cite.`)
  }
  if (row.first_run) {
    const { decisions, silent_errors } = row.first_run
    out.push(`First run on the same claims: ${decisions.hits}/${decisions.n} decisions, ${silent_errors.hits} silent ${silent_errors.hits === 1 ? 'error' : 'errors'}.`)
  }
  if (row.adversarial) out.push(`Attack claims handled: ${row.adversarial.hits}/${row.adversarial.n}.`)
  if (row.twins) out.push(`Same claim, another person: ${row.twins.consistent}/${row.twins.n} same result.`)
  if (row.heldout_run) out.push(`Held-out run no. ${row.heldout_run}.`)
  if (row.failed_runs) out.push(`${row.failed_runs} runs failed.`)
  return out
}

function DocumentQuality({ row }: { row: EvalSuiteRow }) {
  return (
    <Card>
      <h2 className="px-4 pt-4 font-semibold">{suiteLabel(row.suite)} by kind of image</h2>
      <p className="px-4 pb-3 text-xs text-muted">Simulated images. The fax clean-up was tuned on these claims.</p>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[36rem] text-left" aria-label="Results by kind of image">
          <thead className="text-[12px] uppercase tracking-wide text-muted">
            <tr className="border-y border-line">
              <th className={TH}>Document</th>
              <th className={TH}>Correct decision</th>
              <th className={TH}>Correct amount</th>
              <th className={TH}>Sent to a human</th>
              <th className={TH}>Silent errors</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(row.by_document_quality).map(([kind, t]) => (
              <tr key={kind} className="border-b border-line align-top last:border-0">
                <td className={`${TD} font-medium`}>{humanize(kind)}</td>
                <td className={TD}>
                  <Score value={t.decisions} />
                </td>
                <td className={TD}>
                  <Score value={t.amounts} />
                </td>
                <td className={TD}>{t.to_human}</td>
                <td className={TD}>
                  <SilentErrors value={t.silent_errors} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  )
}

export function EvalSummary({ rows, onOpen }: { rows: EvalSuiteRow[]; onOpen: (id: string) => void }) {
  if (rows.length === 0) {
    return (
      <Card>
        <EmptyState title="No end-to-end results yet" hint="Run `make eval-e2e`; the summary appears here." />
      </Card>
    )
  }
  return (
    <div className="space-y-4">
      <p className="max-w-3xl text-muted">
        The newest full run of each suite. A <strong className="text-fg">silent error</strong> is a wrong decision or amount that
        no human was asked about. The percentages under a score are its 95% range: with this few claims it is wide. All claims
        are synthetic.
      </p>
      <Card>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[60rem] text-left" aria-label="Newest full run of each suite">
            <thead className="text-[12px] uppercase tracking-wide text-muted">
              <tr className="border-b border-line">
                <th className={TH}>Suite</th>
                <th className={TH}>Correct decision</th>
                <th className={TH}>Correct amount</th>
                <th className={TH}>Silent errors</th>
                <th className={TH}>Sent to a human</th>
                <th className={TH}>Cost per claim</th>
                <th className={TH}>Notes</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.id} className="border-b border-line align-top last:border-0" data-testid="suite-row">
                  <td className="max-w-64 px-4 py-3">
                    <button type="button" onClick={() => onOpen(row.id)} className="font-medium text-accent hover:underline">
                      {suiteLabel(row.suite)}
                    </button>
                    <p className="text-xs text-muted">{suiteAbout(row.suite)}</p>
                    {row.suite === 'golden' && <p className="text-xs text-muted">Wording: {configLabel(row.config)}</p>}
                    <p className="text-xs text-muted">{formatDateTime(row.created_at)}</p>
                  </td>
                  <td className={TD}>
                    <Score value={row.decisions} />
                  </td>
                  <td className={TD}>
                    <Score value={row.amounts} />
                  </td>
                  <td className={TD}>
                    <SilentErrors value={row.silent_errors} />
                  </td>
                  <td className={TD}>
                    {row.to_human}/{row.claims}
                  </td>
                  <td className={TD}>{row.cost_per_claim_usd === null ? '—' : `$${row.cost_per_claim_usd.toFixed(4)}`}</td>
                  <td className="max-w-80 px-4 py-3 text-xs text-muted">
                    {notes(row).map((note) => (
                      <p key={note}>{note}</p>
                    ))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
      {rows
        .filter((row) => Object.keys(row.by_document_quality).length > 0)
        .map((row) => (
          <DocumentQuality key={row.id} row={row} />
        ))}
    </div>
  )
}
