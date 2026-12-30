import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'

import type { EvalOverview, EvalTally } from '@/api/types'
import { useAuth } from '@/stores/auth'
import { admin, renderWithProviders, signIn } from '@/test/render'

import EvalsPage from './EvalsPage'

const tally = (hits: number, n: number, silent = 0): EvalTally => ({
  decisions: { hits, n, ci: [0.7, 0.95] },
  amounts: { hits: n, n, ci: [0.88, 1] },
  silent_errors: { hits: silent, n, ci: [0, 0.114] },
  to_human: n - hits,
})

const SCAN_ID = 'e2e:20261230-091631_hard_scan_default'
const overview: EvalOverview = {
  suites: [
    {
      ...tally(26, 30),
      id: SCAN_ID,
      suite: 'hard_scan',
      config: 'default',
      created_at: '2026-12-30T09:16:31',
      claims: 30,
      failed_runs: 0,
      adversarial: null,
      cost_per_claim_usd: 0.0104,
      heldout_run: null,
      twins: null,
      by_policy: { 'POL-AS': tally(26, 30) },
      by_document_quality: { fax: tally(7, 10), photo: tally(9, 10, 1) },
      first_run: { id: 'e2e:20261230-084521_hard_scan_default', ...tally(23, 30, 1) },
    },
  ],
  automation_md: '# Automation vs risk\n\n| rule | wrong |\n|---|---|\n| Payments only | 0 |\n',
}
const run = { kind: 'e2e', name: 'x', created_at: null, has_report: true, headline: {} }
const runs = [
  { ...run, id: SCAN_ID, suite: 'hard_scan', name: 'hard_scan_default' },
  { ...run, id: 'e2e:20261230-092139_default', suite: 'golden', name: 'default' },
]

beforeEach(() => {
  signIn(admin)
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL) => {
      const url = input instanceof Request ? input.url : String(input)
      const body = url.endsWith('/evals/overview')
        ? overview
        : url.endsWith('/evals')
          ? runs
          : { ...runs[0], report_md: `report of ${decodeURIComponent(url.split('/').pop()!)}` }
      return new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } })
    }),
  )
})
afterEach(() => {
  vi.unstubAllGlobals()
  useAuth.getState().clear()
})

it('shows each suite with its range, silent errors and the first run on the same claims', async () => {
  renderWithProviders(<EvalsPage />)
  const row = await screen.findByTestId('suite-row')
  expect(within(row).getByText('26/30')).toBeInTheDocument()
  expect(within(row).getByText('70%–95%')).toBeInTheDocument()
  expect(within(row).getByText('0 of 30')).toBeInTheDocument()
  expect(within(row).getByText(/First run on the same claims: 23\/30 decisions, 1 silent error\./)).toBeInTheDocument()
  const images = screen.getByRole('table', { name: 'Results by kind of image' })
  expect(within(images).getByText('Fax')).toBeInTheDocument()
  expect(within(images).getByText('1 of 10')).toBeInTheDocument()
})

it('opens the full report of a suite and filters the runs by suite', async () => {
  const user = userEvent.setup()
  renderWithProviders(<EvalsPage />)
  await user.click(await screen.findByRole('button', { name: 'Bad images' }))
  expect(await screen.findByText(`report of ${SCAN_ID}`)).toBeInTheDocument()
  const list = screen.getByRole('list', { name: 'Evaluation runs' })
  expect(within(list).getAllByRole('button')).toHaveLength(2)
  await user.selectOptions(screen.getByRole('combobox', { name: 'Suite' }), 'golden')
  await waitFor(() => expect(within(list).getAllByRole('button')).toHaveLength(1))
})

it('renders the tables of a markdown report as tables', async () => {
  const user = userEvent.setup()
  renderWithProviders(<EvalsPage />)
  await user.click(screen.getByRole('tab', { name: 'Automation vs risk' }))
  expect(await screen.findByRole('cell', { name: 'Payments only' })).toBeInTheDocument()
})
