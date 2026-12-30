import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'

import { errorMessage, getJson } from '@/api/client'
import type { EvalOverview, EvalRunDetail, EvalRunSummary } from '@/api/types'
import { type TabDef, Tabs } from '@/components/tabs'
import { Badge, Card, EmptyState, ErrorState, Select, SkeletonRows } from '@/components/ui'
import { cn } from '@/lib/cn'
import { formatDateTime, formatPercent, humanize } from '@/lib/format'

import { EvalSummary } from './EvalSummary'
import { suiteLabel } from './evalSuites'

const RATIO_KEYS = new Set(['decision_accuracy', 'amount_within_tolerance', 'adversarial_pass_rate', 'error_rate', 'hit_at_3', 'mrr', 'faithfulness', 'citation_ok'])

function headline(key: string, value: number | null): string {
  if (value === null) return '—'
  if (RATIO_KEYS.has(key)) return formatPercent(value)
  if (key === 'cost_per_claim_usd') return `$${value.toFixed(4)}`
  if (key === 'latency_p95_s') return `${value.toFixed(1)} s`
  return String(value)
}

/** The reports are mostly tables, which plain markdown does not know. */
function ReportText({ text }: { text: string }) {
  return (
    <article className="prose-report max-w-none leading-relaxed">
      <Markdown remarkPlugins={[remarkGfm]}>{text}</Markdown>
    </article>
  )
}

function Report({ id }: { id: string }) {
  const query = useQuery({
    queryKey: ['eval', id],
    queryFn: () => getJson<EvalRunDetail>(`/admin/evals/${encodeURIComponent(id)}`),
  })
  if (query.isLoading) return <SkeletonRows rows={8} />
  if (query.isError) return <ErrorState message={errorMessage(query.error)} onRetry={() => query.refetch()} />
  const run = query.data!
  if (!run.report_md) return <EmptyState title="This run has no report.md" />
  return <ReportText text={run.report_md} />
}

function AllRuns({ selected, onSelect }: { selected: string | null; onSelect: (id: string) => void }) {
  const list = useQuery({ queryKey: ['evals'], queryFn: () => getJson<EvalRunSummary[]>('/admin/evals') })
  const [suite, setSuite] = useState('')

  if (list.isLoading) return <SkeletonRows />
  if (list.isError) return <ErrorState message={errorMessage(list.error)} onRetry={() => list.refetch()} />
  const all = list.data ?? []
  if (all.length === 0) {
    return (
      <Card>
        <EmptyState
          title="No evaluation results yet"
          hint="Run `make eval-e2e` or `make eval-run`; the reports appear here."
        />
      </Card>
    )
  }
  const suites = [...new Set(all.map((r) => r.suite ?? r.kind))]
  const runs = suite ? all.filter((r) => (r.suite ?? r.kind) === suite) : all
  const current = selected ?? runs.find((r) => r.has_report)?.id ?? null

  return (
    <div className="grid gap-4 lg:grid-cols-[22rem_1fr]">
      <Card className="h-fit max-h-[70vh] overflow-y-auto">
        <div className="border-b border-line p-3">
          <Select value={suite} onChange={(e) => setSuite(e.target.value)} aria-label="Suite">
            <option value="">All suites</option>
            {suites.map((s) => (
              <option key={s} value={s}>
                {suiteLabel(s)}
              </option>
            ))}
          </Select>
        </div>
        <ul aria-label="Evaluation runs" className="divide-y divide-line">
          {runs.map((run) => (
            <li key={run.id}>
              <button
                type="button"
                onClick={() => onSelect(run.id)}
                aria-current={run.id === current}
                className={cn('block w-full px-4 py-3 text-left hover:bg-surface-2', run.id === current && 'bg-accent-soft')}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate font-medium">{run.name}</span>
                  <Badge tone={run.kind === 'e2e' ? 'accent' : 'info'}>{suiteLabel(run.suite ?? run.kind)}</Badge>
                </div>
                <p className="text-xs text-muted">{formatDateTime(run.created_at)}</p>
                <p className="mt-1 flex flex-wrap gap-x-3 text-xs text-muted">
                  {Object.entries(run.headline)
                    .filter(([, v]) => v !== null && v !== undefined)
                    .slice(0, 4)
                    .map(([k, v]) => (
                      <span key={k}>
                        {humanize(k)} <strong className="text-fg">{headline(k, v)}</strong>
                      </span>
                    ))}
                </p>
              </button>
            </li>
          ))}
        </ul>
      </Card>
      <Card className="min-w-0 p-5">{current ? <Report id={current} /> : <EmptyState title="Pick a run" />}</Card>
    </div>
  )
}

type View = 'summary' | 'automation' | 'runs'
const VIEWS: TabDef<View>[] = [
  { id: 'summary', label: 'Summary' },
  { id: 'automation', label: 'Automation vs risk' },
  { id: 'runs', label: 'All runs' },
]

export default function EvalsPage() {
  const [view, setView] = useState<View>('summary')
  const [selected, setSelected] = useState<string | null>(null)
  const overview = useQuery({
    queryKey: ['evals-overview'],
    queryFn: () => getJson<EvalOverview>('/admin/evals/overview'),
  })

  const openRun = (id: string) => {
    setSelected(id)
    setView('runs')
  }

  let content
  if (view === 'runs') content = <AllRuns selected={selected} onSelect={setSelected} />
  else if (overview.isLoading) content = <SkeletonRows />
  else if (overview.isError)
    content = <ErrorState message={errorMessage(overview.error)} onRetry={() => void overview.refetch()} />
  else if (view === 'summary') content = <EvalSummary rows={overview.data!.suites} onOpen={openRun} />
  else if (overview.data!.automation_md)
    content = (
      <Card className="p-5">
        <ReportText text={overview.data!.automation_md} />
      </Card>
    )
  else
    content = (
      <Card>
        <EmptyState title="No automation report yet" hint="Run `make automation` on saved results; the report appears here." />
      </Card>
    )

  return (
    <div className="space-y-4">
      <Tabs tabs={VIEWS} value={view} onChange={setView} label="Evaluation views" />
      {content}
    </div>
  )
}
