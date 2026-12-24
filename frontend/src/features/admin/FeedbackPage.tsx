import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router-dom'

import { errorMessage, getJson } from '@/api/client'
import type { FeedbackGroup, FeedbackResponse, ReviewOutcome } from '@/api/types'
import { DecisionBadge } from '@/components/status'
import { Badge, Card, EmptyState, ErrorState, Select, SkeletonRows } from '@/components/ui'
import { formatDateTime, formatINR, formatPercent, humanize } from '@/lib/format'

const PERIODS = [7, 30, 90, 365]

const OUTCOME_TONE: Record<ReviewOutcome, 'ok' | 'warn' | 'bad' | 'neutral'> = {
  accepted: 'ok',
  amount_changed: 'warn',
  overturned: 'bad',
  flag_resolved: 'neutral',
}

function Stat({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <Card className="p-4">
      <p className="text-xs text-muted">{label}</p>
      <p className="mt-1 text-2xl font-semibold tabular-nums">{value}</p>
      {hint && <p className="mt-0.5 text-xs text-muted">{hint}</p>}
    </Card>
  )
}

function signedINR(value: string | null): string {
  if (value === null) return '—'
  const n = Number(value)
  return `${n > 0 ? '+' : n < 0 ? '−' : ''}${formatINR(Math.abs(n))}`
}

/** One breakdown (by draft decision, deduction rule or risk flag): worst agreement first. */
function Breakdown({ title, rows, hint }: { title: string; rows: FeedbackGroup[]; hint: string }) {
  return (
    <Card className="p-4">
      <h2 className="font-semibold">{title}</h2>
      <p className="mb-3 text-xs text-muted">{hint}</p>
      {rows.length === 0 ? (
        <p className="text-muted">Nothing reviewed in this period.</p>
      ) : (
        <ul className="space-y-2.5">
          {rows.map((row) => {
            const rate = row.agreement_rate
            const tone = rate === null ? 'bg-surface-2' : rate >= 0.85 ? 'bg-ok' : rate >= 0.6 ? 'bg-warn' : 'bg-bad'
            return (
              <li key={row.key} className="grid grid-cols-[9rem_1fr_7.5rem] items-center gap-3" data-testid="feedback-group">
                <span className="truncate" title={row.key}>
                  {humanize(row.key)}
                </span>
                <div className="h-2.5 rounded-full bg-surface-2" aria-hidden>
                  <div className={`h-full rounded-full ${tone}`} style={{ width: `${(rate ?? 0) * 100}%` }} />
                </div>
                <span className="text-right text-xs tabular-nums text-muted">
                  <span className="text-sm font-medium text-fg">{rate === null ? 'n/a' : formatPercent(rate, 0)}</span>
                  {' · '}
                  {row.reviewed} reviewed
                </span>
              </li>
            )
          })}
        </ul>
      )}
    </Card>
  )
}

export default function FeedbackPage() {
  const [days, setDays] = useState(30)
  const query = useQuery({
    queryKey: ['admin-feedback', days],
    queryFn: () => getJson<FeedbackResponse>(`/admin/feedback?days=${days}`),
  })

  const period = (
    <div className="mb-4 flex items-center justify-between gap-3">
      <p className="max-w-2xl text-muted">
        Every human approval compared with the agents&apos; draft. The golden set measures the system offline; here the reviewers
        are the ground truth.
      </p>
      <label className="flex shrink-0 items-center gap-2 text-sm">
        <span className="text-muted">Period</span>
        <Select value={days} onChange={(e) => setDays(Number(e.target.value))} className="w-auto" aria-label="Period">
          {PERIODS.map((d) => (
            <option key={d} value={d}>
              Last {d} days
            </option>
          ))}
        </Select>
      </label>
    </div>
  )

  if (query.isLoading) return <>{period}<SkeletonRows /></>
  if (query.isError) {
    return (
      <>
        {period}
        <ErrorState message={errorMessage(query.error)} onRetry={() => void query.refetch()} />
      </>
    )
  }
  const data = query.data!
  const t = data.totals
  if (t.reviewed === 0) {
    return (
      <>
        {period}
        <EmptyState title="No reviews yet" hint="Approve, edit or reject a draft decision and it shows up here." />
      </>
    )
  }

  return (
    <div className="space-y-5">
      {period}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Stat
          label="Agreement with the draft"
          value={formatPercent(t.agreement_rate)}
          hint={`${t.accepted} of ${t.decided} decided drafts kept as they were`}
        />
        <Stat label="Overturned" value={formatPercent(t.overturn_rate)} hint={`${t.overturned} reversed by the reviewer`} />
        <Stat
          label="Amount changed"
          value={String(t.amount_changed)}
          hint={t.mean_abs_amount_change ? `average change ${formatINR(t.mean_abs_amount_change)}, net ${signedINR(t.net_amount_change)}` : undefined}
        />
        <Stat label="Flagged for review" value={String(t.flag_resolved)} hint="decided by a human, no draft to agree with" />
      </div>

      <div className="grid gap-4 xl:grid-cols-3">
        <Breakdown title="By draft decision" rows={data.by_draft_decision} hint="Agreement per kind of draft." />
        <Breakdown title="By deduction rule" rows={data.by_deduction_rule} hint="Drafts that applied this deduction." />
        <Breakdown title="By risk flag" rows={data.by_risk_flag} hint="Drafts that carried this risk flag." />
      </div>

      <Card>
        <h2 className="px-4 pt-4 font-semibold">Latest disagreements</h2>
        <p className="px-4 pb-3 text-xs text-muted">
          Candidates for the golden evaluation set: the reviewer&apos;s note says what the agents missed.
        </p>
        {data.recent_disagreements.length === 0 ? (
          <p className="px-4 pb-4 text-muted">The reviewers agreed with every draft in this period.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[52rem] text-left">
              <thead className="text-[12px] uppercase tracking-wide text-muted">
                <tr className="border-y border-line">
                  <th className="px-4 py-2.5 font-medium">Claim</th>
                  <th className="px-4 py-2.5 font-medium">Draft</th>
                  <th className="px-4 py-2.5 font-medium">Reviewer</th>
                  <th className="px-4 py-2.5 text-right font-medium">Change</th>
                  <th className="px-4 py-2.5 font-medium">Note</th>
                  <th className="px-4 py-2.5 font-medium">When</th>
                </tr>
              </thead>
              <tbody>
                {data.recent_disagreements.map((d) => (
                  <tr key={`${d.claim_number}-${d.reviewed_at}`} className="border-b border-line align-top" data-testid="disagreement-row">
                    <td className="px-4 py-2.5 font-medium">
                      <Link to={`/claims/${d.claim_number}`} className="text-accent hover:underline">
                        {d.claim_number}
                      </Link>
                    </td>
                    <td className="px-4 py-2.5">
                      <DecisionBadge decision={d.draft} />
                      <span className="ml-2 tabular-nums text-muted">{formatINR(d.draft_amount)}</span>
                    </td>
                    <td className="px-4 py-2.5">
                      <Badge tone={OUTCOME_TONE[d.outcome]}>{humanize(d.outcome)}</Badge>
                      <span className="ml-2 tabular-nums text-muted">{formatINR(d.final_amount)}</span>
                    </td>
                    <td className="px-4 py-2.5 text-right tabular-nums">{signedINR(d.amount_delta)}</td>
                    <td className="max-w-xs px-4 py-2.5 text-muted">{d.comment || '—'}</td>
                    <td className="whitespace-nowrap px-4 py-2.5 text-muted">{formatDateTime(d.reviewed_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  )
}
