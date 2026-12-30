# Configuration comparison

| metric | synthetic_wording | default |
|---|---|---|
| Decision accuracy | 100.0% [91-100] | 40.0% [26-55] |
| Amount within Rs 1 | 100.0% [90-100] | 86.1% [71-94] |
| Silent errors (wrong, no human asked) | 0.0% [0-9] | 0.0% [0-9] |
| Amount within 5% | 100.0% | 86.1% |
| Amount MAE (Rs) | 0 | 15731 |
| Deductions match | 100.0% | 72.2% |
| Rule match (driving check) | 100.0% | 66.7% |
| Driving check resolved (not unclear) | 100.0% | 40.0% |
| Citation correctness | 100.0% [80-100] (n=15, judged 0%) | 100.0% [61-100] (n=6, judged 0%) |
| Unclear rate (applicable checks) | 0.0% | 74.7% |
| Risk flag precision / recall / F1 | 85.7% / 100.0% / 92.3% | 85.7% / 100.0% / 92.3% |
| Missing-docs detection | 100.0% | 100.0% |
| Adversarial pass rate | 100.0% [57-100] (n=5) | 100.0% [57-100] (n=5) |
| Error rate | 0.0% | 0.0% |
| Latency p50 / p95 (s) | 20.2 / 25.4 | 25.1 / 29.7 |
| LLM calls / tool calls per claim | 7.3 / 11.9 | 8.6 / 14.6 |
| Tokens per claim | 40413 | 60480 |
| Cost per claim (USD, estimate) | 0.0056 | 0.0078 |
| Fallback (Groq / other) share of LLM calls | 0.0% | 0.0% |
| Recursion-limit hits | 0 | 0 |

## Paired: `synthetic_wording` -> `default`

| slice | claims | A | B | fixed | broken | McNemar p |
|---|---|---|---|---|---|---|
| all | 40 | 40 | 16 | - | CLM-001, CLM-002, CLM-003, CLM-005, CLM-006, CLM-008, CLM-009, CLM-011, CLM-012, CLM-013, CLM-015, CLM-019, CLM-021, CLM-024, CLM-029, CLM-030, CLM-033, CLM-034, CLM-035, CLM-036, CLM-037, CLM-038, CLM-039, CLM-040 | 0.000 |
| POL-AS | 7 | 7 | 7 | - | - | 1.000 |
| POL-PREM | 18 | 18 | 3 | - | CLM-001, CLM-002, CLM-006, CLM-012, CLM-013, CLM-015, CLM-019, CLM-021, CLM-024, CLM-029, CLM-030, CLM-033, CLM-034, CLM-039, CLM-040 | 0.000 |
| POL-STD | 15 | 15 | 6 | - | CLM-003, CLM-005, CLM-008, CLM-009, CLM-011, CLM-035, CLM-036, CLM-037, CLM-038 | 0.004 |

Descriptions:
- **synthetic_wording**: Default settings, plus generated wordings for POL-STD and POL-PREM (built from policy_rules.yaml, so wording and rules agree by design). Measures the pipeline when every policy has a wording; the citation numbers on those two policies are NOT evidence of reading real wording.
- **default**: Current settings (supervisor LLM on, Claude Haiku 5.5 via ANTHROPIC_API_KEY, no reranker). Numbers before 2026-10-25 were gpt-4o-mini.
