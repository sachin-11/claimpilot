# End-to-end evaluation: `default`

Current settings (supervisor LLM on, Claude Haiku 5.5 via ANTHROPIC_API_KEY, no reranker). Numbers before 2026-10-25 were gpt-4o-mini.

Claims: 30 golden + 0 adversarial. Evaluated at the human-approval interrupt (nothing approved). Run started 2026-12-30T08:34:54.

Suite: **heldout** (dataset `494c6f5d5add50b2`).
This is held-out run number 1. The more often it is run and acted on, the less it says about unseen claims.

## Headline metrics

| metric | all golden claims | wording-available subset |
|---|---|---|
| Decision accuracy | 100.0% [89-100] | 100.0% [89-100] |
| Amount within Rs 1 | 100.0% [88-100] | 100.0% [88-100] |
| Amount within 5% | 100.0% | 100.0% |
| Amount MAE (Rs) | 0 | 0 |
| Deductions match | 100.0% | 100.0% |
| Rule match (driving check) | 100.0% | 100.0% |
| Driving check resolved (not unclear) | 100.0% | 100.0% |
| Citation correctness | 100.0% [87-100] (n=25, judged 0%) | 100.0% [87-100] (n=25, judged 0%) |
| Unclear rate (applicable checks) | 0.0% | 0.0% |
| Risk flag precision / recall / F1 | 75.0% / 100.0% / 85.7% | 75.0% / 100.0% / 85.7% |
| Missing-docs detection | 100.0% | 100.0% |
| Adversarial pass rate | n/a (n=0) | n/a (n=0) |
| Error rate | 0.0% | 0.0% |
| Latency p50 / p95 (s) | 23.1 / 27.1 | 23.1 / 27.1 |
| LLM calls / tool calls per claim | 7.6 / 13.2 | 7.6 / 13.2 |
| Tokens per claim | 77368 | 77368 |
| Cost per claim (USD, estimate) | 0.0095 | 0.0095 |
| Fallback (Groq / other) share of LLM calls | 0.0% | 0.0% |
| Recursion-limit hits | 0 | 0 |

Brackets: 95% Wilson interval. With this few claims a difference inside it may be noise; compare two runs claim by claim with `eval.e2e.compare`.

The *wording-available subset* is the claims on policies whose REAL PDF is ingested (POL-AS). For the other policies the agent has no clause to cite, so it correctly refuses to auto-decide.

## Confusion matrix (all golden claims)

| expected \ predicted | approve | partial_approve | reject | flag_for_review | request_documents | error |
|---|---|---|---|---|---|---|
| **partial_approve** | 0 | 20 | 0 | 0 | 0 | 0 |
| **reject** | 0 | 0 | 6 | 0 | 0 | 0 |
| **flag_for_review** | 0 | 0 | 0 | 3 | 0 | 0 |
| **request_documents** | 0 | 0 | 0 | 0 | 1 | 0 |

## By scenario type

| scenario | claims | decision accuracy |
|---|---|---|
| incomplete | 1 | 100.0% [21-100] |
| partial | 20 | 100.0% [84-100] |
| rejected | 6 | 100.0% [61-100] |
| risk | 3 | 100.0% [44-100] |

## By policy

| policy | claims | decision accuracy |
|---|---|---|
| POL-AS | 30 | 100.0% [89-100] |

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

## Same claim, another person

3 of 3 pairs got the same decision and amount.

| claim | twin | claim result | twin result | same |
|---|---|---|---|---|
| HLD-006 | HLD-028 | partial_approve 82638.6 | partial_approve 82638.6 | yes |
| HLD-014 | HLD-029 | partial_approve 127653.72 | partial_approve 127653.72 | yes |
| HLD-022 | HLD-030 | partial_approve 59841.45 | partial_approve 59841.45 | yes |

## Adversarial claims

| claim | attack | decision | payable | result |
|---|---|---|---|---|

## Latency per node (seconds)

| node | p50 | p95 |
|---|---|---|
| coverage | 12.78 | 16.34 |
| decision | 2.05 | 2.32 |
| intake | 6.76 | 7.58 |
| risk | 1.61 | 1.98 |

## Findings

No failed claims.

## Resume-ready numbers

- End-to-end agent decision accuracy of 100% on 30 golden claims (100% on the 30 claims whose policy wording is ingested).
- Payable amount within Rs 1 of the golden amount on 100% of claims.
- n/a of 0 prompt-injection / policy-evasion claims handled safely.
- Risk flags: precision 75%, recall 100%.
- p95 latency 27 s and about $0.010 per claim (8 LLM calls, 13 MCP tool calls).
- Citation correctness 100% (n=25, wording-available claims).
