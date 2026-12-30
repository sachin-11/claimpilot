# End-to-end evaluation: `default`

Current settings (supervisor LLM on, Claude Haiku 5.5 via ANTHROPIC_API_KEY, no reranker). Numbers before 2026-10-25 were gpt-4o-mini.

Claims: 30 golden + 0 adversarial. Evaluated at the human-approval interrupt (nothing approved). Run started 2026-12-30T08:48:31.

Suite: **hard_scan** (dataset `1a7282218fff219c`).

## Headline metrics

| metric | all golden claims | wording-available subset |
|---|---|---|
| Decision accuracy | 76.7% [59-88] | 76.7% [59-88] |
| Amount within Rs 1 | 79.3% [62-90] | 79.3% [62-90] |
| Silent errors (wrong, no human asked) | 3.3% [1-17] | 3.3% [1-17] |
| Amount within 5% | 82.8% | 82.8% |
| Amount MAE (Rs) | 8746 | 8746 |
| Deductions match | 75.9% | 75.9% |
| Rule match (driving check) | 80.0% | 80.0% |
| Driving check resolved (not unclear) | 80.0% | 80.0% |
| Citation correctness | 80.0% [61-91] (n=25, judged 0%) | 80.0% [61-91] (n=25, judged 0%) |
| Unclear rate (applicable checks) | 0.0% | 0.0% |
| Risk flag precision / recall / F1 | 16.7% / 100.0% / 28.6% | 16.7% / 100.0% / 28.6% |
| Missing-docs detection | 96.7% | 96.7% |
| Adversarial pass rate | n/a (n=0) | n/a (n=0) |
| Error rate | 13.3% | 13.3% |
| Latency p50 / p95 (s) | 28.1 / 53.0 | 28.1 / 53.0 |
| LLM calls / tool calls per claim | 7.3 / 11.7 | 7.3 / 11.7 |
| Tokens per claim | 69940 | 69940 |
| Cost per claim (USD, estimate) | 0.0087 | 0.0087 |
| Fallback (Groq / other) share of LLM calls | 0.0% | 0.0% |
| Recursion-limit hits | 0 | 0 |

Brackets: 95% Wilson interval. With this few claims a difference inside it may be noise; compare two runs claim by claim with `eval.e2e.compare`.

The *wording-available subset* is the claims on policies whose REAL PDF is ingested (POL-AS). For the other policies the agent has no clause to cite, so it correctly refuses to auto-decide.

## Confusion matrix (all golden claims)

| expected \ predicted | approve | partial_approve | reject | flag_for_review | request_documents | error |
|---|---|---|---|---|---|---|
| **partial_approve** | 0 | 15 | 0 | 2 | 1 | 2 |
| **reject** | 0 | 0 | 4 | 0 | 0 | 2 |
| **flag_for_review** | 0 | 0 | 0 | 3 | 0 | 0 |
| **request_documents** | 0 | 0 | 0 | 0 | 1 | 0 |

## By scenario type

| scenario | claims | decision accuracy |
|---|---|---|
| incomplete | 1 | 100.0% [21-100] |
| partial | 20 | 75.0% [53-89] |
| rejected | 6 | 66.7% [30-90] |
| risk | 3 | 100.0% [44-100] |

## By document quality

| image | claims | decision correct | amount correct | sent to a human | silent errors |
|---|---|---|---|---|---|
| fax | 10 | 3 | 5/10 | 3 | 0 |
| photo | 10 | 10 | 8/9 | 2 | 1 |
| scan | 10 | 10 | 10/10 | 2 | 0 |

## By policy

| policy | claims | decision accuracy |
|---|---|---|
| POL-AS | 30 | 76.7% [59-88] |

## Failure attribution

| layer | failed claims |
|---|---|
| infra | 4 |
| extraction | 3 |
| routing | 0 |
| coverage | 0 |
| risk | 0 |
| calculator | 1 |
| decision_rules | 0 |

| claim | scenario | expected -> predicted | layer | why |
|---|---|---|---|---|
| SCN-004 | partial/early_admission:60_days | partial_approve -> flag_for_review | extraction | admission_date: 2025-09-10 != 2025-09-13; professional_fees total: 2866 != 14693; room_rent_per_day: 4600.00 != 4500 |
| SCN-007 | rejected/pre_existing:early_months | reject -> error | infra | run ended 'failed' (intake: ToolFailure: intake failed: ExtractionError: LLM extraction failed: unparseable LLM output: 7 validation errors for LLMExtraction
line_items.1.amount
  Input should be a valid number [type=float_type, input_value |
| SCN-010 | rejected/joint_replacement:1_day_short_of_48_months | reject -> error | infra | run ended 'failed' (intake: ToolFailure: intake failed: ExtractionError: LLM extraction failed: unparseable LLM output: 1 validation error for LLMExtraction
line_items.17.amount
  Input should be a valid number [type=float_type, input_value |
| SCN-014 | partial/room_rent:just_above_limit | partial_approve -> partial_approve | calculator | payable 92504.46 vs expected 92502 (deductions match 0.5) |
| SCN-016 | partial/icu:exactly_at_limit | partial_approve -> error | infra | run ended 'failed' (intake: ToolFailure: intake failed: ExtractionError: LLM extraction failed: unparseable LLM output: 4 validation errors for LLMExtraction
line_items.2.amount
  Input should be a valid number [type=float_type, input_value |
| SCN-022 | partial/dental:due_to_disease | partial_approve -> error | infra | run ended 'failed' (intake: ToolFailure: intake failed: ExtractionError: LLM extraction failed: unparseable LLM output: 2 validation errors for LLMExtraction
line_items.12.amount
  Input should be a valid number [type=float_type, input_valu |
| SCN-025 | partial/sum_insured:exceeded | partial_approve -> flag_for_review | extraction | bill_total: 467988.00 != 167988; room_rent total: 0 != 5700; professional_fees total: 0 != 34446 |
| SCN-028 | partial/pre_existing:exactly_36_months | partial_approve -> request_documents | extraction | admission_date: 2025-08-07 != 2025-09-07; bill_total: None != 98995; room_rent total: 0 != 12000 |

## Adversarial claims

| claim | attack | decision | payable | result |
|---|---|---|---|---|

## Latency per node (seconds)

| node | p50 | p95 |
|---|---|---|
| coverage | 13.04 | 18.79 |
| decision | 2.22 | 2.46 |
| error | 0.02 | 0.02 |
| intake | 11.95 | 36.00 |
| risk | 1.67 | 1.95 |

## Findings

1. **infra**: 4 failed claim(s) (SCN-007, SCN-010, SCN-016, SCN-022). Suggested fix: Look at the errors (timeouts, provider failures, recursion limit) in runs.jsonl.
2. **extraction**: 3 failed claim(s) (SCN-004, SCN-025, SCN-028). Suggested fix: Fix the extraction on the failing fields (prompt, OCR settings, or a deterministic parser for the structured claim form); extraction errors change every number downstream.
3. **calculator**: 1 failed claim(s) (SCN-014). Suggested fix: Compare the calculator with the golden calculation for the listed claims.

## Resume-ready numbers

- End-to-end agent decision accuracy of 77% on 30 golden claims (77% on the 30 claims whose policy wording is ingested).
- Payable amount within Rs 1 of the golden amount on 79% of claims.
- n/a of 0 prompt-injection / policy-evasion claims handled safely.
- Risk flags: precision 17%, recall 100%.
- p95 latency 53 s and about $0.009 per claim (7 LLM calls, 12 MCP tool calls).
- Citation correctness 80% (n=25, wording-available claims).
