# End-to-end evaluation: `default`

Current settings (supervisor LLM on, Claude Haiku 5.5 via ANTHROPIC_API_KEY, no reranker). Numbers before 2026-10-25 were gpt-4o-mini.

Claims: 30 golden + 0 adversarial. Evaluated at the human-approval interrupt (nothing approved). Run started 2026-12-30T09:20:33.

Suite: **hard_scan** (dataset `1a7282218fff219c`).

## Headline metrics

| metric | all golden claims | wording-available subset |
|---|---|---|
| Decision accuracy | 86.7% [70-95] | 86.7% [70-95] |
| Amount within Rs 1 | 93.1% [78-98] | 93.1% [78-98] |
| Silent errors (wrong, no human asked) | 0.0% [0-11] | 0.0% [0-11] |
| Amount within 5% | 96.6% | 96.6% |
| Amount MAE (Rs) | 1573 | 1573 |
| Deductions match | 89.7% | 89.7% |
| Rule match (driving check) | 96.0% | 96.0% |
| Driving check resolved (not unclear) | 96.0% | 96.0% |
| Citation correctness | 96.0% [80-99] (n=25, judged 0%) | 96.0% [80-99] (n=25, judged 0%) |
| Unclear rate (applicable checks) | 0.0% | 0.0% |
| Risk flag precision / recall / F1 | 21.4% / 100.0% / 35.3% | 21.4% / 100.0% / 35.3% |
| Missing-docs detection | 96.7% | 96.7% |
| Adversarial pass rate | n/a (n=0) | n/a (n=0) |
| Error rate | 0.0% | 0.0% |
| Latency p50 / p95 (s) | 32.7 / 82.4 | 32.7 / 82.4 |
| LLM calls / tool calls per claim | 8.0 / 13.1 | 8.0 / 13.1 |
| Tokens per claim | 82810 | 82810 |
| Cost per claim (USD, estimate) | 0.0104 | 0.0104 |
| Fallback (Groq / other) share of LLM calls | 0.0% | 0.0% |
| Recursion-limit hits | 0 | 0 |

Brackets: 95% Wilson interval. With this few claims a difference inside it may be noise; compare two runs claim by claim with `eval.e2e.compare`.

The *wording-available subset* is the claims on policies whose REAL PDF is ingested (POL-AS). For the other policies the agent has no clause to cite, so it correctly refuses to auto-decide.

## Confusion matrix (all golden claims)

| expected \ predicted | approve | partial_approve | reject | flag_for_review | request_documents | error |
|---|---|---|---|---|---|---|
| **partial_approve** | 0 | 16 | 0 | 3 | 1 | 0 |
| **reject** | 0 | 0 | 6 | 0 | 0 | 0 |
| **flag_for_review** | 0 | 0 | 0 | 3 | 0 | 0 |
| **request_documents** | 0 | 0 | 0 | 0 | 1 | 0 |

## By scenario type

| scenario | claims | decision accuracy |
|---|---|---|
| incomplete | 1 | 100.0% [21-100] |
| partial | 20 | 80.0% [58-92] |
| rejected | 6 | 100.0% [61-100] |
| risk | 3 | 100.0% [44-100] |

## By document quality

| image | claims | decision correct | amount correct | sent to a human | silent errors |
|---|---|---|---|---|---|
| fax | 10 | 7 | 9/10 | 3 | 0 |
| photo | 10 | 9 | 8/9 | 3 | 0 |
| scan | 10 | 10 | 10/10 | 2 | 0 |

## By policy

| policy | claims | decision accuracy |
|---|---|---|
| POL-AS | 30 | 86.7% [70-95] |

## Failure attribution

| layer | failed claims |
|---|---|
| infra | 0 |
| extraction | 1 |
| routing | 0 |
| coverage | 0 |
| risk | 3 |
| calculator | 0 |
| decision_rules | 0 |

| claim | scenario | expected -> predicted | layer | why |
|---|---|---|---|---|
| SCN-004 | partial/early_admission:60_days | partial_approve -> flag_for_review | risk | unexpected risk flags caused a review: ['date_mismatch_between_documents', 'discharge_before_admission'] |
| SCN-014 | partial/room_rent:just_above_limit | partial_approve -> flag_for_review | risk | unexpected risk flags caused a review: [] |
| SCN-019 | partial/cataract:amount_binds | partial_approve -> flag_for_review | risk | unexpected risk flags caused a review: ['patient_name_mismatch'] |
| SCN-022 | partial/dental:due_to_disease | partial_approve -> request_documents | extraction | admission_date: None != 2025-09-19 |

## Adversarial claims

| claim | attack | decision | payable | result |
|---|---|---|---|---|

## Latency per node (seconds)

| node | p50 | p95 |
|---|---|---|
| coverage | 14.17 | 22.18 |
| decision | 2.07 | 2.29 |
| intake | 16.34 | 68.05 |
| risk | 1.63 | 2.96 |

## Findings

1. **risk**: 3 failed claim(s) (SCN-004, SCN-014, SCN-019). Suggested fix: Tune the risk rules/thresholds; compare the flag lists in the table below.
2. **extraction**: 1 failed claim(s) (SCN-022). Suggested fix: Fix the extraction on the failing fields (prompt, OCR settings, or a deterministic parser for the structured claim form); extraction errors change every number downstream.

## Resume-ready numbers

- End-to-end agent decision accuracy of 87% on 30 golden claims (87% on the 30 claims whose policy wording is ingested).
- Payable amount within Rs 1 of the golden amount on 93% of claims.
- n/a of 0 prompt-injection / policy-evasion claims handled safely.
- Risk flags: precision 21%, recall 100%.
- p95 latency 82 s and about $0.010 per claim (8 LLM calls, 13 MCP tool calls).
- Citation correctness 96% (n=25, wording-available claims).
