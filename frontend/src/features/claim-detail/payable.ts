import type { DecisionDraft } from '@/api/types'
import { formatINR } from '@/lib/format'

export interface PayableTile {
  /** null when the draft has no amount (documents requested, or a reviewer must decide) */
  amount: number | null
  caption: string
}

const toNumber = (value: unknown): number | null => {
  if (value === null || value === undefined || value === '') return null
  const n = Number(value)
  return Number.isFinite(n) ? n : null
}

/** Amount and caption of the "Draft payable" tile; the caption must match the decision type. */
export function payableTile(decision: Pick<DecisionDraft, 'decision' | 'payable_amount' | 'claimed_amount'>): PayableTile {
  const payable = toNumber(decision.payable_amount)
  const claimed = toNumber(decision.claimed_amount)

  if (decision.decision === 'request_documents') {
    return { amount: null, caption: 'Not calculated until the documents arrive' }
  }
  if (decision.decision === 'reject') {
    return { amount: payable ?? 0, caption: 'Nothing payable: the draft rejects the claim' }
  }
  if (payable === null) {
    return {
      amount: null,
      caption: decision.decision === 'flag_for_review' ? 'The reviewer sets the amount' : 'Not calculated',
    }
  }
  if (claimed !== null && claimed > 0 && payable < claimed) {
    const cut = Math.round(((claimed - payable) / claimed) * 100)
    // a small deduction can round to 0 %: say "below" without a misleading percentage
    return {
      amount: payable,
      caption: cut > 0 ? `${cut}% below the ${formatINR(claimed)} claimed` : `Below the ${formatINR(claimed)} claimed`,
    }
  }
  return { amount: payable, caption: 'Full amount claimed' }
}
