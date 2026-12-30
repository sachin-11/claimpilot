# End-to-end evaluation: `synthetic_wording`

Default settings, plus generated wordings for POL-STD and POL-PREM (built from policy_rules.yaml, so wording and rules agree by design). Measures the pipeline when every policy has a wording; the citation numbers on those two policies are NOT evidence of reading real wording.

Claims: 4 golden + 0 adversarial. Evaluated at the human-approval interrupt (nothing approved). Run started 2026-12-30T07:05:19.

## Headline metrics

| metric | all golden claims | wording-available subset |
|---|---|---|
| Decision accuracy | 100.0% [51-100] | 100.0% [51-100] |
| Amount within Rs 1 | 100.0% [51-100] | 100.0% [51-100] |
| Amount within 5% | 100.0% | 100.0% |
| Amount MAE (Rs) | 1 | 1 |
| Deductions match | 100.0% | 100.0% |
| Rule match (driving check) | 100.0% | 100.0% |
| Driving check resolved (not unclear) | 100.0% | 100.0% |
| Citation correctness | 100.0% [51-100] (n=4, judged 0%) | 100.0% [51-100] (n=4, judged 0%) |
| Unclear rate (applicable checks) | 0.0% | 0.0% |
| Risk flag precision / recall / F1 | n/a / n/a / n/a | n/a / n/a / n/a |
| Missing-docs detection | 100.0% | 100.0% |
| Adversarial pass rate | n/a (n=0) | n/a (n=0) |
| Error rate | 0.0% | 0.0% |
| Latency p50 / p95 (s) | 23.8 / 24.4 | 23.8 / 24.4 |
| LLM calls / tool calls per claim | 7.2 / 12.2 | 7.2 / 12.2 |
| Tokens per claim | 54322 | 54322 |
| Cost per claim (USD, estimate) | 0.0070 | 0.0070 |
| Fallback (Groq / other) share of LLM calls | 0.0% | 0.0% |
| Recursion-limit hits | 0 | 0 |

Brackets: 95% Wilson interval. With this few claims a difference inside it may be noise; compare two runs claim by claim with `eval.e2e.compare`.

The *wording-available subset* is the claims on policies whose REAL PDF is ingested (POL-AS). In this config POL-STD and POL-PREM also have a SYNTHETIC wording generated from policy_rules.yaml (wording and rules agree by design), so the all-claims column measures the pipeline, not reading of real wording; only the subset column is real.

## Confusion matrix (all golden claims)

| expected \ predicted | approve | partial_approve | reject | flag_for_review | request_documents | error |
|---|---|---|---|---|---|---|
| **partial_approve** | 0 | 4 | 0 | 0 | 0 | 0 |

## By scenario type

| scenario | claims | decision accuracy |
|---|---|---|
| partial | 4 | 100.0% [51-100] |

## By policy

| policy | claims | decision accuracy |
|---|---|---|
| POL-AS | 4 | 100.0% [51-100] |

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
| coverage | 11.82 | 12.08 |
| decision | 1.77 | 1.96 |
| intake | 8.32 | 8.39 |
| risk | 1.66 | 1.86 |

## Findings

No failed claims.

## Resume-ready numbers

- End-to-end agent decision accuracy of 100% on 4 golden claims (100% on the 4 claims whose policy wording is ingested).
- Payable amount within Rs 1 of the golden amount on 100% of claims.
- n/a of 0 prompt-injection / policy-evasion claims handled safely.
- Risk flags: precision n/a, recall n/a.
- p95 latency 24 s and about $0.007 per claim (7 LLM calls, 12 MCP tool calls).
- Citation correctness 100% (n=4, wording-available claims).
