import { describe, expect, it } from 'vitest'

import { payableTile } from './payable'

describe('payableTile', () => {
  it('has no amount and no "full amount" caption when documents are requested', () => {
    // CLM-031: no policy, so the draft has neither a claimed nor a payable amount
    const tile = payableTile({ decision: 'request_documents', payable_amount: null, claimed_amount: null })
    expect(tile.amount).toBeNull()
    expect(tile.caption).not.toMatch(/full amount/i)
    expect(tile.caption).toMatch(/documents/i)
  })

  it('says the reviewer decides when a flagged draft has no amount', () => {
    const tile = payableTile({ decision: 'flag_for_review', payable_amount: null, claimed_amount: '50000' })
    expect(tile).toEqual({ amount: null, caption: 'The reviewer sets the amount' })
  })

  it('shows 0 and a rejection caption for a rejected draft', () => {
    const tile = payableTile({ decision: 'reject', payable_amount: '0', claimed_amount: '80000' })
    expect(tile.amount).toBe(0)
    expect(tile.caption).toMatch(/reject/i)
  })

  it('shows the deduction as a percentage of the claimed amount', () => {
    const tile = payableTile({ decision: 'partial_approve', payable_amount: '75000', claimed_amount: '100000' })
    expect(tile.amount).toBe(75000)
    expect(tile.caption).toBe('25% below the ₹1,00,000 claimed')
  })

  it('does not claim the full amount for a deduction that rounds to 0 %', () => {
    const tile = payableTile({ decision: 'partial_approve', payable_amount: '99900', claimed_amount: '100000' })
    expect(tile.caption).toBe('Below the ₹1,00,000 claimed')
  })

  it('says "Full amount claimed" only when payable equals claimed', () => {
    const tile = payableTile({ decision: 'approve', payable_amount: '42000', claimed_amount: '42000' })
    expect(tile).toEqual({ amount: 42000, caption: 'Full amount claimed' })
  })
})
