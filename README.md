# FactoryOS · `ENT.IEDP.UX` — Take-Home: Process Execution Console

This repository is the **starter scaffold** for a Senior Full Stack Engineer take-home.

- **Read [`ASSIGNMENT.md`](./ASSIGNMENT.md) first** — it is the full brief (scope, requirements, invariants, deliverables).

You will build a small vertical slice of a **Process Execution Console**: a platform portal
surface that visualizes **BPMN process execution** live and lets authorized users submit
**safe command intents** through a thin backend. The **browser talks only to your BFF**; the
**BFF** talks to the provided mock domain engine.

```
Browser (React + TS)  ──►  your BFF (FastAPI)  ──►  mock domain "Process Engine" (provided)
        ▲   only HTTPS/WSS         │ authorize · idempotency · audit        │
        └─────── snapshot + delta ─┘                                        └─ toy BPMN engine
```

## Repository layout
```
.
├── ASSIGNMENT.md            # the brief (read this)
├── docker-compose.yml       # runs the mock domain; bff/frontend examples (commented)
├── contracts/
│   ├── openapi.yaml         # domain REST contract (consumed by your BFF)
│   └── asyncapi.yaml        # execution-stream contract (BFF → browser)
├── mock-domain/             # PROVIDED, runnable mock Process Engine (FastAPI)
│   ├── app.py
│   ├── requirements.txt
│   ├── Dockerfile
│   └── samples/order-fulfillment.bpmn
├── bff/                     # YOU implement (backend-for-frontend) — see bff/README.md
└── frontend/                # YOU implement (React + TypeScript) — see frontend/README.md
```

## Quickstart — run the provided mock domain
```bash
# Option A: Docker
docker compose up mock-domain        # serves on http://localhost:8080

# Option B: local Python
cd mock-domain
pip install -r requirements.txt
uvicorn app:app --reload --port 8080
```
Interactive API docs: `http://localhost:8080/docs` · health: `GET /healthz`.

Smoke test (operator token):
```bash
curl -s http://localhost:8080/v1/process-instances \
  -H "Authorization: Bearer dev-operator-token" | jq .
```

## Dev identities (tokens)
Pass as `Authorization: Bearer <token>`:

| Token | Roles |
|---|---|
| `dev-viewer-token`   | `viewer` |
| `dev-operator-token` | `viewer`, `operator` |
| `dev-admin-token`    | `viewer`, `operator`, `admin` |

> The mock domain trusts its caller and does only trivial checks. **Authoritative,
> server-side authorization, idempotency and audit are your BFF's job** (see the invariants
> in `ASSIGNMENT.md` §7). The browser must never receive a domain token.

## What to do next
1. Read `ASSIGNMENT.md`.
2. Run the mock domain (above) and explore `contracts/`.
3. Implement `bff/` (see `bff/README.md`) and `frontend/` (see `frontend/README.md`).
4. Add tests + `README` run instructions + an architecture diagram + a short ADR + a hardening backlog.

Have fun — and timebox to **6–8 hours**.
