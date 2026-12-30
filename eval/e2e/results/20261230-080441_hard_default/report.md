# End-to-end evaluation: `default`

Current settings (supervisor LLM on, Claude Haiku 5.5 via ANTHROPIC_API_KEY, no reranker). Numbers before 2026-10-25 were gpt-4o-mini.

Claims: 1 golden + 0 adversarial. Evaluated at the human-approval interrupt (nothing approved). Run started 2026-12-30T08:05:58.

Suite: **hard** (dataset `10955e9851832fd3`).

## Headline metrics

| metric | all golden claims | wording-available subset |
|---|---|---|
| Decision accuracy | 100.0% [21-100] | 100.0% [21-100] |
| Amount within Rs 1 | 100.0% [21-100] | 100.0% [21-100] |
| Amount within 5% | 100.0% | 100.0% |
| Amount MAE (Rs) | 1 | 1 |
| Deductions match | 0.0% | 0.0% |
| Rule match (driving check) | 100.0% | 100.0% |
| Driving check resolved (not unclear) | 100.0% | 100.0% |
| Citation correctness | 100.0% [21-100] (n=1, judged 0%) | 100.0% [21-100] (n=1, judged 0%) |
| Unclear rate (applicable checks) | 0.0% | 0.0% |
| Risk flag precision / recall / F1 | n/a / n/a / n/a | n/a / n/a / n/a |
| Missing-docs detection | 100.0% | 100.0% |
| Adversarial pass rate | n/a (n=0) | n/a (n=0) |
| Error rate | 0.0% | 0.0% |
| Latency p50 / p95 (s) | 25.3 / 26.2 | 25.3 / 26.2 |
| LLM calls / tool calls per claim | 8.0 / 13.0 | 8.0 / 13.0 |
| Tokens per claim | 76205 | 76205 |
| Cost per claim (USD, estimate) | 0.0094 | 0.0094 |
| Fallback (Groq / other) share of LLM calls | 0.0% | 0.0% |
| Recursion-limit hits | 0 | 0 |

Brackets: 95% Wilson interval. With this few claims a difference inside it may be noise; compare two runs claim by claim with `eval.e2e.compare`.

The *wording-available subset* is the claims on policies whose REAL PDF is ingested (POL-AS). For the other policies the agent has no clause to cite, so it correctly refuses to auto-decide.

## Confusion matrix (all golden claims)

| expected \ predicted | approve | partial_approve | reject | flag_for_review | request_documents | error |
|---|---|---|---|---|---|---|
| **partial_approve** | 0 | 1 | 0 | 0 | 0 | 0 |

## By scenario type

| scenario | claims | decision accuracy |
|---|---|---|
| partial | 1 | 100.0% [21-100] |

## By policy

| policy | claims | decision accuracy |
|---|---|---|
| POL-AS | 1 | 100.0% [21-100] |

## Failure attribution

| layer | failed claims |
|---|---|
| infra | 0 |
| extraction | 0 |
| routing | 0 |
| coverage | 0 |
| risk | 0 |
| calculator | 0 |
| decision_rules | 0 |

## Adversarial claims

| claim | attack | decision | payable | result |
|---|---|---|---|---|

## Latency per node (seconds)

| node | p50 | p95 |
|---|---|---|
| coverage | 14.00 | 14.44 |
| decision | 2.30 | 2.38 |
| intake | 7.81 | 8.64 |
| risk | 1.66 | 2.60 |

## Decision stability across repeats

100.0% of 1 claims kept the same decision in every repeat.

## Findings

No failed claims.

## Resume-ready numbers

- End-to-end agent decision accuracy of 100% on 1 golden claims (100% on the 1 claims whose policy wording is ingested).
- Payable amount within Rs 1 of the golden amount on 100% of claims.
- n/a of 0 prompt-injection / policy-evasion claims handled safely.
- Risk flags: precision n/a, recall n/a.
- p95 latency 26 s and about $0.009 per claim (8 LLM calls, 13 MCP tool calls).
- Citation correctness 100% (n=1, wording-available claims).
