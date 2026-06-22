# `bff/` — Backend-for-Frontend (you implement)

The BFF is the **trust boundary** between the browser and the domain Process Engine. The
browser talks **only** to the BFF (HTTPS/WSS in production); the BFF talks to the mock domain
(`DOMAIN_BASE_URL`, default `http://localhost:8080`).

**FastAPI is recommended** (it matches the `ENT.IEDP.UX` backend baseline), but a reasoned
alternative is acceptable if you explain the choice in your ADR.

## Responsibilities (MUST)
- **Browser-facing API** that shapes/serves what the UI needs:
  - `GET /api/process-instances` (optionally `?status=`) — list summaries.
  - `GET /api/process-instances/{id}` — detail (activity states; **mask sensitive variables by role** — SHOULD).
  - `GET /api/process-instances/{id}/bpmn` — BPMN XML for rendering (proxy/cache).
  - `GET /api/process-instances/{id}/events?since=` — recent events (cursor).
  - `POST /api/process-instances/{id}/commands` — **command intent** (see below).
  - `GET /api/stream` (WebSocket) — **snapshot + delta** execution stream the UI subscribes to.
- **Identity:** validate the incoming user token **server-side** and derive roles. (A provided
  dev token is fine; describe the production OIDC/PKCE + token-handling approach in the ADR.)
- **Command-intent path** (`POST .../commands`): **this is where authority lives.**
  1. validate the request body against the contract;
  2. **authorize server-side** — role (and target instance/state) per the command matrix
     (`RETRY_ACTIVITY` → operator/admin; `CANCEL_INSTANCE` → admin; `SIGNAL` → operator/admin);
     reject unauthorized callers with `403` **even if the UI would have hidden the control**;
  3. require an **`Idempotency-Key`** header; replay the same key → same result;
  4. emit an **audit log line** (who/what/when/correlation id);
  5. forward to the domain and return the **command status** to the UI.
- **Realtime mediation:** consume the domain stream and fan it out to browser subscribers as
  **snapshot + delta**; never give the browser a domain credential.
- **Secrets:** keep the domain token/config **server-side only**.

## Suggested env
```
DOMAIN_BASE_URL=http://localhost:8080
```

## Suggested structure (not prescriptive)
```
bff/
  app.py            # FastAPI app, routes
  auth.py           # token validation → principal{sub, roles}
  authz.py          # command authorization (role + object-level)
  domain_client.py  # httpx client to the mock domain
  stream.py         # WebSocket fan-out (snapshot + delta)
  audit.py          # structured audit logging
  tests/            # API + authorization tests
  requirements.txt  # fastapi, uvicorn[standard], httpx, pytest
  Dockerfile        # (optional) so it can join docker-compose
```

## Tests (MUST include)
- command-path test (happy path: operator retries an incident → `ACCEPTED`);
- **authorization test**: `viewer` token → `POST .../commands` → `403`;
- idempotency test (same key twice → one effect / same result) — SHOULD.

> Reminder: the UI is **not** an authority. Hiding a button is UX, not security — the BFF must
> reject unauthorized commands on its own.
