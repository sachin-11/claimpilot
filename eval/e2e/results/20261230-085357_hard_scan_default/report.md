# End-to-end evaluation: `default`

Current settings (supervisor LLM on, Claude Haiku 5.5 via ANTHROPIC_API_KEY, no reranker). Numbers before 2026-10-25 were gpt-4o-mini.

Claims: 12 golden + 0 adversarial. Evaluated at the human-approval interrupt (nothing approved). Run started 2026-12-30T08:55:34.

Suite: **hard_scan** (dataset `1a7282218fff219c`).

## Headline metrics

| metric | all golden claims | wording-available subset |
|---|---|---|
| Decision accuracy | 75.0% [47-91] | 75.0% [47-91] |
| Amount within Rs 1 | 91.7% [65-99] | 91.7% [65-99] |
| Silent errors (wrong, no human asked) | 0.0% [0-24] | 0.0% [0-24] |
| Amount within 5% | 91.7% | 91.7% |
| Amount MAE (Rs) | 3800 | 3800 |
| Deductions match | 91.7% | 91.7% |
| Rule match (driving check) | 90.0% | 90.0% |
| Driving check resolved (not unclear) | 90.0% | 90.0% |
| Citation correctness | 90.0% [60-98] (n=10, judged 0%) | 90.0% [60-98] (n=10, judged 0%) |
| Unclear rate (applicable checks) | 0.0% | 0.0% |
| Risk flag precision / recall / F1 | 12.5% / 100.0% / 22.2% | 12.5% / 100.0% / 22.2% |
| Missing-docs detection | 91.7% | 91.7% |
| Adversarial pass rate | n/a (n=0) | n/a (n=0) |
| Error rate | 0.0% | 0.0% |
| Latency p50 / p95 (s) | 34.9 / 48.1 | 34.9 / 48.1 |
| LLM calls / tool calls per claim | 8.3 / 12.8 | 8.3 / 12.8 |
| Tokens per claim | 81208 | 81208 |
| Cost per claim (USD, estimate) | 0.0104 | 0.0104 |
| Fallback (Groq / other) share of LLM calls | 0.0% | 0.0% |
| Recursion-limit hits | 0 | 0 |

Brackets: 95% Wilson interval. With this few claims a difference inside it may be noise; compare two runs claim by claim with `eval.e2e.compare`.

The *wording-available subset* is the claims on policies whose REAL PDF is ingested (POL-AS). For the other policies the agent has no clause to cite, so it correctly refuses to auto-decide.

## Confusion matrix (all golden claims)

| expected \ predicted | approve | partial_approve | reject | flag_for_review | request_documents | error |
|---|---|---|---|---|---|---|
| **partial_approve** | 0 | 5 | 0 | 2 | 1 | 0 |
| **reject** | 0 | 0 | 3 | 0 | 0 | 0 |
| **flag_for_review** | 0 | 0 | 0 | 1 | 0 | 0 |

## By scenario type

| scenario | claims | decision accuracy |
|---|---|---|
| partial | 8 | 62.5% [31-86] |
| rejected | 3 | 100.0% [44-100] |
| risk | 1 | 100.0% [21-100] |

## By document quality

| image | claims | decision correct | amount correct | sent to a human | silent errors |
|---|---|---|---|---|---|
| fax | 10 | 7 | 9/10 | 3 | 0 |
| photo | 2 | 2 | 2/2 | 1 | 0 |

## By policy

| policy | claims | decision accuracy |
|---|---|---|
| POL-AS | 12 | 75.0% [47-91] |

## Failure attribution

| layer | failed claims |
|---|---|
| infra | 0 |
| extraction | 1 |
| routing | 0 |
| coverage | 0 |
| risk | 2 |
| calculator | 0 |
| decision_rules | 0 |

| claim | scenario | expected -> predicted | layer | why |
|---|---|---|---|---|
| SCN-004 | partial/early_admission:60_days | partial_approve -> flag_for_review | risk | unexpected risk flags caused a review: ['date_mismatch_between_documents', 'discharge_before_admission'] |
| SCN-019 | partial/cataract:amount_binds | partial_approve -> flag_for_review | risk | unexpected risk flags caused a review: ['patient_name_mismatch'] |
| SCN-022 | partial/dental:due_to_disease | partial_approve -> request_documents | extraction | admission_date: None != 2025-09-19 |

## Adversarial claims

| claim | attack | decision | payable | result |
|---|---|---|---|---|

## Latency per node (seconds)

| node | p50 | p95 |
|---|---|---|
| coverage | 11.73 | 16.43 |
| decision | 2.19 | 2.49 |
| intake | 17.58 | 32.48 |
| risk | 1.68 | 1.96 |

## Findings

1. **risk**: 2 failed claim(s) (SCN-004, SCN-019). Suggested fix: Tune the risk rules/thresholds; compare the flag lists in the table below.
2. **extraction**: 1 failed claim(s) (SCN-022). Suggested fix: Fix the extraction on the failing fields (prompt, OCR settings, or a deterministic parser for the structured claim form); extraction errors change every number downstream.

## Resume-ready numbers

- End-to-end agent decision accuracy of 75% on 12 golden claims (75% on the 12 claims whose policy wording is ingested).
- Payable amount within Rs 1 of the golden amount on 92% of claims.
- n/a of 0 prompt-injection / policy-evasion claims handled safely.
- Risk flags: precision 12%, recall 100%.
- p95 latency 48 s and about $0.010 per claim (8 LLM calls, 13 MCP tool calls).
- Citation correctness 90% (n=10, wording-available claims).
