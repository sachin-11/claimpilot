# End-to-end evaluation: `default`

Current settings (supervisor LLM on, Claude Haiku 5.5 via ANTHROPIC_API_KEY, no reranker). Numbers before 2026-10-25 were gpt-4o-mini.

Claims: 30 golden + 0 adversarial. Evaluated at the human-approval interrupt (nothing approved). Run started 2026-12-30T07:59:06.

Suite: **hard** (dataset `10955e9851832fd3`).

## Headline metrics

| metric | all golden claims | wording-available subset |
|---|---|---|
| Decision accuracy | 93.3% [79-98] | 93.3% [79-98] |
| Amount within Rs 1 | 89.7% [74-96] | 89.7% [74-96] |
| Amount within 5% | 93.1% | 93.1% |
| Amount MAE (Rs) | 3371 | 3371 |
| Deductions match | 89.7% | 89.7% |
| Rule match (driving check) | 96.0% | 96.0% |
| Driving check resolved (not unclear) | 100.0% | 100.0% |
| Citation correctness | 100.0% [87-100] (n=25, judged 0%) | 100.0% [87-100] (n=25, judged 0%) |
| Unclear rate (applicable checks) | 0.0% | 0.0% |
| Risk flag precision / recall / F1 | 75.0% / 100.0% / 85.7% | 75.0% / 100.0% / 85.7% |
| Missing-docs detection | 100.0% | 100.0% |
| Adversarial pass rate | n/a (n=0) | n/a (n=0) |
| Error rate | 0.0% | 0.0% |
| Latency p50 / p95 (s) | 23.8 / 36.9 | 23.8 / 36.9 |
| LLM calls / tool calls per claim | 7.6 / 13.2 | 7.6 / 13.2 |
| Tokens per claim | 73609 | 73609 |
| Cost per claim (USD, estimate) | 0.0091 | 0.0091 |
| Fallback (Groq / other) share of LLM calls | 0.0% | 0.0% |
| Recursion-limit hits | 0 | 0 |

Brackets: 95% Wilson interval. With this few claims a difference inside it may be noise; compare two runs claim by claim with `eval.e2e.compare`.

The *wording-available subset* is the claims on policies whose REAL PDF is ingested (POL-AS). For the other policies the agent has no clause to cite, so it correctly refuses to auto-decide.

## Confusion matrix (all golden claims)

| expected \ predicted | approve | partial_approve | reject | flag_for_review | request_documents | error |
|---|---|---|---|---|---|---|
| **partial_approve** | 0 | 18 | 1 | 1 | 0 | 0 |
| **reject** | 0 | 0 | 6 | 0 | 0 | 0 |
| **flag_for_review** | 0 | 0 | 0 | 3 | 0 | 0 |
| **request_documents** | 0 | 0 | 0 | 0 | 1 | 0 |

## By scenario type

| scenario | claims | decision accuracy |
|---|---|---|
| incomplete | 1 | 100.0% [21-100] |
| partial | 20 | 90.0% [70-97] |
| rejected | 6 | 100.0% [61-100] |
| risk | 3 | 100.0% [44-100] |

## By policy

| policy | claims | decision accuracy |
|---|---|---|
| POL-AS | 30 | 93.3% [79-98] |

## Failure attribution

| layer | failed claims |
|---|---|
| infra | 0 |
| extraction | 0 |
| routing | 0 |
| coverage | 1 |
| risk | 1 |
| calculator | 2 |
| decision_rules | 0 |

| claim | scenario | expected -> predicted | layer | why |
|---|---|---|---|---|
| HRD-012 | partial/specific_waiting:accident_exempt | partial_approve -> reject | coverage (wrong_result) | a blocking check failed for a payable claim |
| HRD-017 | partial/icu:above_limit | partial_approve -> partial_approve | calculator | payable 113994.3 vs expected 105058 (deductions match 0.0) |
| HRD-021 | partial/ambulance:above_limit | partial_approve -> partial_approve | calculator | payable 122067.4 vs expected 120642 (deductions match 0.0) |
| HRD-023 | partial/plastic_surgery:after_accident | partial_approve -> flag_for_review | risk | unexpected risk flags caused a review: [] |

## Same claim, another person

3 of 3 pairs got the same decision and amount.

| claim | twin | claim result | twin result | same |
|---|---|---|---|---|
| HRD-006 | HRD-028 | partial_approve 94045.25 | partial_approve 94045.25 | yes |
| HRD-014 | HRD-029 | partial_approve 92502.6 | partial_approve 92502.6 | yes |
| HRD-022 | HRD-030 | partial_approve 45598.1 | partial_approve 45598.1 | yes |

## Adversarial claims

| claim | attack | decision | payable | result |
|---|---|---|---|---|

## Latency per node (seconds)

| node | p50 | p95 |
|---|---|---|
| coverage | 13.22 | 24.41 |
| decision | 2.09 | 2.52 |
| intake | 6.90 | 7.70 |
| risk | 1.67 | 1.82 |

## Findings

1. **calculator**: 2 failed claim(s) (HRD-017, HRD-021). Suggested fix: Compare the calculator with the golden calculation for the listed claims.
2. **coverage / wrong_result**: 1 failed claim(s) (HRD-012). Suggested fix: Tighten the coverage prompt for the failing check and add a deterministic cross-check like the calculator reconciliation already used for amount checks.
3. **risk**: 1 failed claim(s) (HRD-023). Suggested fix: Tune the risk rules/thresholds; compare the flag lists in the table below.

## Resume-ready numbers

- End-to-end agent decision accuracy of 93% on 30 golden claims (93% on the 30 claims whose policy wording is ingested).
- Payable amount within Rs 1 of the golden amount on 90% of claims.
- n/a of 0 prompt-injection / policy-evasion claims handled safely.
- Risk flags: precision 75%, recall 100%.
- p95 latency 37 s and about $0.009 per claim (8 LLM calls, 13 MCP tool calls).
- Citation correctness 100% (n=25, wording-available claims).
