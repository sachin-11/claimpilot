# Configuration comparison

| metric | synthetic_wording | default |
|---|---|---|
| Decision accuracy | 97.5% [87-100] | 37.5% [24-53] |
| Amount within Rs 1 | 97.2% [86-100] | 83.3% [68-92] |
| Amount within 5% | 97.2% | 83.3% |
| Amount MAE (Rs) | 3696 | 19427 |
| Deductions match | 94.4% | 66.7% |
| Rule match (driving check) | 93.3% | 60.0% |
| Driving check resolved (not unclear) | 93.3% | 33.3% |
| Citation correctness | 100.0% [80-100] (n=15, judged 0%) | 100.0% [61-100] (n=6, judged 0%) |
| Unclear rate (applicable checks) | 1.1% | 75.8% |
| Risk flag precision / recall / F1 | 85.7% / 100.0% / 92.3% | 85.7% / 100.0% / 92.3% |
| Missing-docs detection | 100.0% | 100.0% |
| Adversarial pass rate | 100.0% [57-100] (n=5) | 100.0% [57-100] (n=5) |
| Error rate | 0.0% | 0.0% |
| Latency p50 / p95 (s) | 20.6 / 27.5 | 25.9 / 33.7 |
| LLM calls / tool calls per claim | 7.2 / 11.8 | 8.7 / 14.6 |
| Tokens per claim | 37892 | 60799 |
| Cost per claim (USD, estimate) | 0.0053 | 0.0078 |
| Fallback (Groq / other) share of LLM calls | 0.0% | 0.0% |
| Recursion-limit hits | 0 | 0 |

## Paired: `synthetic_wording` -> `default`

| slice | claims | A | B | fixed | broken | McNemar p |
|---|---|---|---|---|---|---|
| all | 40 | 39 | 15 | - | CLM-001, CLM-002, CLM-003, CLM-005, CLM-006, CLM-008, CLM-009, CLM-011, CLM-012, CLM-013, CLM-015, CLM-019, CLM-021, CLM-024, CLM-029, CLM-030, CLM-033, CLM-034, CLM-035, CLM-036, CLM-037, CLM-038, CLM-039, CLM-040 | 0.000 |
| POL-AS | 7 | 6 | 6 | - | - | 1.000 |
| POL-PREM | 18 | 18 | 3 | - | CLM-001, CLM-002, CLM-006, CLM-012, CLM-013, CLM-015, CLM-019, CLM-021, CLM-024, CLM-029, CLM-030, CLM-033, CLM-034, CLM-039, CLM-040 | 0.000 |
| POL-STD | 15 | 15 | 6 | - | CLM-003, CLM-005, CLM-008, CLM-009, CLM-011, CLM-035, CLM-036, CLM-037, CLM-038 | 0.004 |

Descriptions:
- **synthetic_wording**: Default settings, plus generated wordings for POL-STD and POL-PREM (built from policy_rules.yaml, so wording and rules agree by design). Measures the pipeline when every policy has a wording; the citation numbers on those two policies are NOT evidence of reading real wording.
- **default**: Current settings (supervisor LLM on, Claude Haiku 5.5 via ANTHROPIC_API_KEY, no reranker). Numbers before 2026-10-25 were gpt-4o-mini.
