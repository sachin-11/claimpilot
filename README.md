# ClaimPilot

A health-insurance claims copilot. It reads the hospital bill and discharge summary, checks the claim
against the policy wording, calculates the payable amount, and drafts a decision with a citation for
every coverage check. A human approves every settlement.

- **LangGraph agents** (intake, coverage, risk, decision, supervisor) that pause for human approval and
  survive a restart
- **RAG with clause citations** over the policy PDF (pgvector + keyword search); a check without a
  valid citation becomes "unclear" and goes to a reviewer
- **Rules in code, reading by the LLM**: the model finds and quotes the clause, a plain calculator
  does the money
- **MCP servers** for data access, with separate permissions per agent
- **Evaluation** on boundary cases, a held-out set and bad scans, with confidence intervals

```mermaid
flowchart LR
  D[Bill, discharge summary] --> I[Intake: OCR + extraction]
  I --> S{Supervisor}
  S --> C[Coverage: RAG + citations]
  S --> R[Risk: rules]
  C --> S
  R --> S
  S --> X[Decision: calculator + rules]
  X --> H[Human approval]
  H --> N[Notify customer]
```

## Results

30 December 2026, Claude Haiku 5.5, real policy wording (Arogya Sanjeevani). Brackets are 95% intervals.

| Test set | Claims | Decision correct | Wrong without asking a human |
|---|---|---|---|
| Boundary cases, used while fixing | 30 | 30/30 [89-100%] | 0 |
| **Boundary cases, held out (first run)** | 30 | **30/30 [89-100%]** | 0 |
| The same claims as bad scans, faxes and phone photos | 30 | 26/30 [70-95%] | 0 |
| Prompt-injection and evasion attempts | 5 | 5/5 handled safely | - |

About $0.01 per claim; typically 25 seconds, 33 for images. Reports: [held-out](eval/e2e/results/20261230-083228_heldout_default/report.md),
[bad images](eval/e2e/results/20261230-091631_hard_scan_default/report.md),
[automation vs risk](eval/e2e/automation_report.md).

**What these numbers do not show.** All claims are synthetic and the bad scans are simulated. The
held-out claims cover the same 30 situations as the first set, with other patients, diagnoses, dates and
amounts. Only one real policy wording is loaded; claims on the other two policies go to a human because
there is no clause to cite. The evaluation runs on Claude, while the app itself defaults to OpenAI, so
the numbers describe the pipeline with Claude and not every model.

## What the evaluation taught me

**A 100% score was hiding a wrong rejection.** The original 40-claim test set had reached 100%. Thirty new
claims placed exactly on the policy's limits and exceptions found four failures, including a valid
accident claim of Rs 87,384 that the system rejected because it did not know the accident exemption in
clause 6.3.

**The model was not the problem.** Correct answers on the real wording once dropped to 2 of 7 after a
model change. The cause was my code: it cut every clause at 1,500 characters, so the sentence with the
co-payment percentage never reached the model. The old model had passed by citing the definition of
co-payment instead. The new one said "unclear", which was the honest answer.

**Right for the wrong reason.** With unreadable faxes, the system still produced some correct amounts
without having read a single line of the bill, because the total alone was enough to calculate one. A
bill whose lines do not add up to its total now goes to a reviewer.

**Zero errors is not zero risk.** None of 97 test claims would have been settled wrongly without a human,
yet the true error rate could still be about 5%. Showing it is below 1% takes about 380 independent claims
without an error, so the approval step stays.

## Run

```bash
cp .env.example .env     # fill in OPENAI_API_KEY (GROQ_API_KEY for the fallback), JWT_SECRET and the SEED_* passwords
make up                  # postgres, redis, backend, worker, and the three MCP servers
make migrate && make seed
curl localhost:8000/health/ready     # the port is BACKEND_HOST_PORT (default 8000)
# the web app: http://localhost:3000 (FRONTEND_HOST_PORT)
```

### Try it without API keys

`MOCK_LLM=true` swaps the chat model and the embeddings for deterministic fakes, so the whole app runs with no
keys and no cost (it reads the real documents and the policy text; it is not a model). `make e2e-up` starts an
isolated stack with it (own database, http://localhost:3300) and loads synthetic policy wordings and demo users:

| User | Role |
|---|---|
| `demo-officer@example.test`, `demo-officer2@example.test` | officer |
| `demo-admin@example.test` | admin |

Password `demo-pass-12345` (`DEMO_PASSWORD` to change). Upload the two PDFs of any folder in `data/claims/`, press
*Run full processing*, watch the agents, open a citation, and approve as the second officer. `make e2e` runs the
browser tests against it; `make e2e-down` removes it. Mock mode is refused when `APP_ENV=production`.

### Screenshots

| | |
|---|---|
| ![Claim with the live agent timeline](docs/screenshots/04-agent-timeline.png) | ![Citation drawer](docs/screenshots/06-citation-drawer.png) |
| ![Decision and deductions](docs/screenshots/08-decision.png) | ![Policy chat in dark theme](docs/screenshots/15-dark-theme.png) |

More in [docs/screenshots/](docs/screenshots/).

Every endpoint but `/health`, `/health/ready`, `/auth/login` and `/auth/refresh` needs a token:

```bash
TOKEN=$(curl -s localhost:8000/auth/login -H 'content-type: application/json' \
  -d '{"email":"officer@example.com","password":"<SEED_OFFICER_PASSWORD>"}' | jq -r .access_token)
curl -s localhost:8000/policies -H "Authorization: Bearer $TOKEN"
```

Access tokens last 15 minutes; `POST /auth/refresh` rotates the 7-day refresh token.
Roles: **officer** (claims, upload, start runs, approve / edit / reject, policy questions) and
**admin** (everything, plus policy ingestion, `/admin/audit-logs`, `/admin/usage`, `/admin/users`).
The reviewer of an approval is the authenticated user, and an officer cannot approve a claim they
uploaded (an admin can, with a written reason that goes to the audit log).

## Develop

| Command | What |
|---|---|
| `make test` | pytest (no real LLM or network calls) |
| `make lint` / `make fmt` | ruff check / format |
| `make audit` | pip-audit over the installed dependencies |
| `make revision m="msg"` | new Alembic autogenerate revision |
| `make eval-rag` / `make eval-e2e` | RAG evaluation / end-to-end agent evaluation (spend API credits) |
| `make e2e-up` / `make e2e` / `make e2e-down` | isolated MOCK_LLM stack + Playwright browser tests (no API cost) |
| `cd frontend && npm test` / `npm run lint` | Vitest + ESLint + `tsc` for the web app, see [frontend/README.md](frontend/README.md) |
| `make automation ARGS="<run folders>"` | what could be settled without a human, and the risk (saved results, no API cost) |
| `make langfuse-up` | optional self-hosted Langfuse on http://localhost:3001 |
| `make shell` / `make logs` | bash in the backend container / follow its logs |

CI (`.github/workflows/ci.yml`) runs ruff, pytest against Postgres + pgvector and Redis, and pip-audit
on every push and pull request. `eval.yml` is a manual workflow that runs the two evaluations with
the repository secrets and uploads `report.md`.

## Configuration

Everything comes from environment variables (`.env`, see `.env.example` for every one with its
default). The ones you will touch:

| Variable | What |
|---|---|
| `APP_ENV` | `development`, `test` or `production`. In production the app refuses to start with development defaults (JWT secret, database credentials, localhost CORS, well-known seed passwords). |
| `DATABASE_URL`, `REDIS_URL` | Postgres (with pgvector) and Redis. |
| `OPENAI_API_KEY`, `GROQ_API_KEY` | Primary LLM and embeddings; the Groq key enables the fallback. |
| `ANTHROPIC_API_KEY` | Used by the evaluation runs (`make eval-*`), not by the app. |
| `JWT_SECRET`, `ACCESS_TOKEN_MINUTES`, `REFRESH_TOKEN_DAYS` | Token signing and lifetimes. |
| `LOGIN_MAX_FAILURES`, `LOGIN_WINDOW_MINUTES` | Login lockout per e-mail and IP. |
| `RATE_LIMIT_*` | Requests per minute per user and per IP; stricter for the LLM endpoints. |
| `DAILY_LLM_BUDGET_INR`, `USD_INR_RATE` | Estimated daily spend limit (0 = off) and the rate used to convert. |
| `USE_WORKER`, `WORKER_*` | Run agent runs, extraction and ingestion in the arq worker (default in compose). |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST` (or `LANGFUSE_BASE_URL`) | Optional tracing. Without the keys nothing is traced and nothing is sent. |
| `CORS_ORIGINS` | Comma-separated allowed origins (the web app is same-origin through its `/api` proxy and does not need it). |
| `MOCK_LLM` | `true`: fake model and embeddings, no keys, never allowed in production. |
| `FRONTEND_HOST_PORT` | Host port of the web app (default 3000). |
| `MCP_<SERVER>_TOKENS` | Bearer tokens of the MCP servers (placeholders are refused in production). |

## Observability

- **Traces** (Langfuse, optional): one `claim_run` trace per agent run (session = claim number,
  tags `scenario:live|eval` and `policy:<code>`), a `policy_query` trace per policy question, spans
  for the RAG stages, OCR pages and every MCP tool call. Inputs and outputs are masked (phone, e-mail,
  Aadhaar, PAN, patient names) before they leave the process. Responses carry `X-Request-ID` and
  `X-Trace-ID`; log lines carry `request_id`, `trace_id`, `run_id` and `claim_number`.
- **Metrics**: `GET /metrics` (admin token or `METRICS_TOKEN`): HTTP latency and counts, LLM calls,
  tokens, cost in INR and fallbacks per provider / model / node, the circuit breaker, cache hits,
  agent runs, OCR pages, MCP tool calls. The worker serves its own on port 9102.
- **Evaluation in Langfuse**: `--langfuse` on the two evaluation runners pushes scores, the golden
  datasets and one dataset run per evaluation.

## More

[CLAUDE.md](CLAUDE.md) is the full project record: design decisions, every evaluation run and known
limits. A one-server deployment (`deploy/`) is written but has not been run on a server yet.
