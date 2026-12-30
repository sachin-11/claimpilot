# End-to-end evaluation: `default`

Current settings (supervisor LLM on, Claude Haiku 5.5 via ANTHROPIC_API_KEY, no reranker). Numbers before 2026-10-25 were gpt-4o-mini.

Claims: 7 golden + 0 adversarial. Evaluated at the human-approval interrupt (nothing approved). Run started 2026-12-30T08:03:58.

Suite: **hard** (dataset `10955e9851832fd3`).

## Headline metrics

| metric | all golden claims | wording-available subset |
|---|---|---|
| Decision accuracy | 100.0% [65-100] | 100.0% [65-100] |
| Amount within Rs 1 | 85.7% [49-97] | 85.7% [49-97] |
| Amount within 5% | 85.7% | 85.7% |
| Amount MAE (Rs) | 4340 | 4340 |
| Deductions match | 85.7% | 85.7% |
| Rule match (driving check) | 85.7% | 85.7% |
| Driving check resolved (not unclear) | 100.0% | 100.0% |
| Citation correctness | 100.0% [65-100] (n=7, judged 0%) | 100.0% [65-100] (n=7, judged 0%) |
| Unclear rate (applicable checks) | 0.0% | 0.0% |
| Risk flag precision / recall / F1 | n/a / n/a / n/a | n/a / n/a / n/a |
| Missing-docs detection | 100.0% | 100.0% |
| Adversarial pass rate | n/a (n=0) | n/a (n=0) |
| Error rate | 0.0% | 0.0% |
| Latency p50 / p95 (s) | 25.1 / 26.0 | 25.1 / 26.0 |
| LLM calls / tool calls per claim | 7.9 / 13.6 | 7.9 / 13.6 |
| Tokens per claim | 80659 | 80659 |
| Cost per claim (USD, estimate) | 0.0099 | 0.0099 |
| Fallback (Groq / other) share of LLM calls | 0.0% | 0.0% |
| Recursion-limit hits | 0 | 0 |

Brackets: 95% Wilson interval. With this few claims a difference inside it may be noise; compare two runs claim by claim with `eval.e2e.compare`.

The *wording-available subset* is the claims on policies whose REAL PDF is ingested (POL-AS). For the other policies the agent has no clause to cite, so it correctly refuses to auto-decide.

## Confusion matrix (all golden claims)

| expected \ predicted | approve | partial_approve | reject | flag_for_review | request_documents | error |
|---|---|---|---|---|---|---|
| **partial_approve** | 0 | 6 | 0 | 0 | 0 | 0 |
| **reject** | 0 | 0 | 1 | 0 | 0 | 0 |

## By scenario type

| scenario | claims | decision accuracy |
|---|---|---|
| partial | 6 | 100.0% [61-100] |
| rejected | 1 | 100.0% [21-100] |

## By policy

| policy | claims | decision accuracy |
|---|---|---|
| POL-AS | 7 | 100.0% [65-100] |

## Failure attribution

| layer | failed claims |
|---|---|
| infra | 0 |
| extraction | 0 |
| routing | 0 |
| coverage | 0 |
| risk | 0 |
| calculator | 1 |
| decision_rules | 0 |

| claim | scenario | expected -> predicted | layer | why |
|---|---|---|---|---|
| HRD-017 | partial/icu:above_limit | partial_approve -> partial_approve | calculator | payable 74678.89 vs expected 105058 (deductions match 0.0) |

## Adversarial claims

| claim | attack | decision | payable | result |
|---|---|---|---|---|

## Latency per node (seconds)

| node | p50 | p95 |
|---|---|---|
| coverage | 13.45 | 14.85 |
| decision | 2.00 | 2.41 |
| intake | 7.48 | 8.37 |
| risk | 1.62 | 1.71 |

## Findings

1. **calculator**: 1 failed claim(s) (HRD-017). Suggested fix: Compare the calculator with the golden calculation for the listed claims.

## Resume-ready numbers

- End-to-end agent decision accuracy of 100% on 7 golden claims (100% on the 7 claims whose policy wording is ingested).
- Payable amount within Rs 1 of the golden amount on 86% of claims.
- n/a of 0 prompt-injection / policy-evasion claims handled safely.
- Risk flags: precision n/a, recall n/a.
- p95 latency 26 s and about $0.010 per claim (8 LLM calls, 14 MCP tool calls).
- Citation correctness 100% (n=7, wording-available claims).
