# Take-Home Assignment — Process Execution Console

**Position:** Senior Full Stack Engineer · Subsystem **`ENT.IEDP.UX`** (Platform User Interfaces & Portals), FactoryOS
**Estimated time:** **6–8 hours** (please do not exceed it — see *Submission*)
**Format:** take-home · **Focus:** frontend-leaning, full-stack
**Status:** candidate-facing brief

> This brief uses **MUST / SHOULD / MAY** in the RFC 2119 sense. **MUST** items are the
> evaluated core; **SHOULD/MAY** items are optional and exist to let you show depth.
> We respect your time: a focused, well-reasoned **MUST**-only submission is a strong
> submission. We would rather see less, done well and explained, than more, done hastily.

---

## 1. Title, position, time
See header above. Target effort is **6–8 hours**. If you run out of time, stop and write
down what you would do next — we read and value that.

## 2. About the company & subsystem
FactoryOS is a distributed, multi-level industrial enterprise-control platform aligned
with **IEC 62264 / ISA-95**. **`ENT.IEDP.UX`** is the platform's **UI/portal capability and
shared industrial Web frontend/backend tier** operating at **levels L3–L4** (it provides
the Admin/Catalog/Developer/Ops portals and the shared React/TypeScript App Shell, design
system, navigation, role-aware UX, accessibility and observability). It is **not** a
business-application UI and **not** an OT control HMI: it does not own domain workflows,
SCADA/DCS screens, real-time control, safety logic, identity-as-system-of-record, or
domain authorization decisions.

## 3. Scenario & business context
The platform runs a **Process Engine** (a BPMN-based execution service) that orchestrates
internal platform processes. SRE/operations users need a **Process Execution Console**: a
portal surface that lets them **observe BPMN process execution live** and, when authorized,
**submit safe operational command intents** (e.g., retry a failed activity, cancel an
instance).

You will build a **small but architecturally representative vertical slice** of this console
on top of a **provided mock Process Engine** (domain) service. The slice is intentionally
small; we care about **how** you compose the UI, draw boundaries, consume contracts, handle
real-time, and route privileged actions — not about feature volume.

The console surfaces, for the provided `order-fulfillment` process:
- a **list** of process instances (running / incident / completed / canceled);
- an **instance detail** view that renders the **BPMN diagram with a live execution
  overlay** (which activities are active / completed / failed), plus an activity-state panel;
- a **recent execution-events** feed;
- **role-aware command intents** submitted through your backend.

## 4. Functional requirements

### 4.1. Core — MUST
You **MUST** deliver a working vertical slice with:

**Frontend (React + TypeScript)**
- **MUST** provide an **App Shell layout** (header, navigation, user/role indicator, content area, error boundary).
- **MUST** provide a **process-instance list** with status, basic filtering by status, and explicit **loading / error / empty** states.
- **MUST** provide an **instance detail** view that:
  - renders the **BPMN diagram** for the instance's definition, and
  - shows a **live execution overlay** (active / completed / failed activities visually distinguished), and
  - shows an **activity-state panel** and a **recent-events** list.
- **MUST** apply **real-time updates over WebSocket** (snapshot then deltas) to the list and the open instance.
- **MUST** implement **role-aware actions**: a **command-intent control** (form/button) for at least one command (e.g. `RETRY_ACTIVITY` on an incident). The control's visibility/enabled state reflects the user's role, **but authority is enforced on the server** (see §7).
- **MUST** handle command submission **states** (submitting, accepted, rejected-with-reason) and surface **command status** to the user.
- **MUST** meet **basic accessibility** (see §5).

**Backend (thin BFF — FastAPI recommended; reasoned alternative allowed)**
- **MUST** expose a **browser-facing API** (REST + WebSocket) that the frontend consumes; the browser talks **only** to your BFF.
- **MUST** implement the **command-intent path**: validate the request, **enforce server-side authorization** (role + the target instance), require an **`Idempotency-Key`**, emit an **audit log line**, then forward to the domain and return a **command status**.
- **MUST** mediate the **real-time stream** to the browser (proxy/fan-out the domain events; snapshot + delta).
- **MUST** validate the user's identity/role **server-side** (a provided dev token is fine) and **never** expose domain credentials/secrets to the browser.

**Tests** (see §8) and **documentation** (see §8) are part of the MUST set.

### 4.2. Stretch — SHOULD / MAY (optional)
- **SHOULD** add **conflation / backpressure** handling for the stream (e.g. coalesce rapid updates per instance; bounded buffers) and **reconnect/resume** via cursor.
- **SHOULD** mask **sensitive instance variables** by role in the BFF (the mock returns a `_sensitiveNote`-style field).
- **MAY** add a second command (`CANCEL_INSTANCE`, admin-only) and optimistic-then-confirmed UI.
- **MAY** add an **offline/outbox** sketch for command intents (queue + idempotency) — *documented* is acceptable; full implementation is not expected.
- **MAY** add light **observability** (structured logs with `trace_id`/`correlation_id`, basic client RUM hooks).
- **MAY** generate **TypeScript types from the contract** (OpenAPI/AsyncAPI) rather than hand-writing them.

## 5. Non-functional requirements
- **Performance:** the open instance view **SHOULD** stay responsive under a steady event stream; high-frequency updates **MUST NOT** be rendered naively per event (use conflation / render-rate control / memoization as appropriate). State updates **SHOULD** be O(changed), not O(all).
- **Real-time:** model the stream as **snapshot + delta**; define behaviour on reconnect; the UI **MUST** remain consistent after a dropped/restored socket (resume or re-snapshot).
- **Offline:** not required to implement; if you sketch it, treat it as **local-first + outbox + idempotency**, never as autonomous authority.
- **Security:** see §7. Server-side authorization, no secrets in the browser, input validation, and idempotent writes are **MUST**.
- **Accessibility (WCAG 2.x, basic):** keyboard operability for primary flows, focus management, meaningful labels/roles, and a non-color-only signal for activity status are **MUST**. (The BPMN canvas **MAY** be supplemented by an accessible activity-state list — which you are already building.)
- **Observability:** at least minimal — command submissions **SHOULD** be logged server-side with a correlation id.

## 6. Provided materials (scaffold)
This repository provides everything you need to start; you do **not** need any proprietary access.

- **`mock-domain/`** — a runnable **mock Process Engine** (FastAPI). It seeds a few instances,
  advances them on a timer, occasionally raises an **incident** on `Reserve stock` (so you can
  demo retry), exposes REST + a WebSocket event stream, and accepts idempotent commands.
  Run: `docker compose up mock-domain` (or `cd mock-domain && pip install -r requirements.txt && uvicorn app:app --port 8080`).
- **`contracts/openapi.yaml`** — the domain REST contract (definitions, instances, events, commands).
- **`contracts/asyncapi.yaml`** — the WebSocket execution-stream contract (snapshot + event deltas) your BFF exposes to the browser.
- **`mock-domain/samples/order-fulfillment.bpmn`** — a valid **BPMN 2.0** diagram (with DI) you can render (e.g. with `bpmn-js`) and overlay execution state onto. Activity ids: `StartEvent_1`, `Task_Validate`, `Task_Reserve`, `Task_Ship`, `EndEvent_1`.
- **Dev identities (tokens)** — pass as `Authorization: Bearer <token>`:
  - `dev-viewer-token` → roles `[viewer]`
  - `dev-operator-token` → roles `[viewer, operator]`
  - `dev-admin-token` → roles `[viewer, operator, admin]`
- **Design hints:** you **MAY** use any component/styling approach and any BPMN renderer
  (`bpmn-js` is the obvious choice; a custom SVG overlay is also fine if justified). No design
  system is mandated; clarity and accessibility matter more than visual polish.

**Command authorization (illustrative; enforced by *your* BFF):** `RETRY_ACTIVITY` →
`operator`/`admin`; `CANCEL_INSTANCE` → `admin`; `SIGNAL` → `operator`/`admin`.

## 7. Architectural boundaries & invariants — MUST NOT be violated
These are part of the evaluation. Respecting them is a positive signal; breaking them is a
negative signal — even if the feature "works".

- **The UI is NOT an authority layer.** The frontend **captures intent**; the **backend
  validates authority**. UI role gating is **cosmetic** — every privileged action **MUST** be
  authorized **server-side**, independently of the UI.
- The browser **MUST NOT** call the domain Process Engine directly. The path is:
  `frontend → BFF → (authorize → idempotency → audit) → domain`. The browser talks **only** to your BFF.
- There **MUST** be **no** direct `Browser → PLC / SCADA / OPC UA / MQTT / OT` path. (Not applicable to this slice — but do not invent one.)
- This surface is **L3–L4** and **soft-real-time** only. It **MUST NOT** assume hard real-time
  control (≤100–500 ms loops live outside the browser in OT/edge).
- **Contract-first:** consume the provided contracts; **write/command** operations **MUST**
  carry an **`Idempotency-Key`**; propagate a **`trace_id`/`correlation_id`**-style header.
- **Realtime** is **snapshot + delta** with conflation/backpressure awareness — it is **not** a fieldbus.
- **Secrets** (domain tokens, etc.) **MUST** stay server-side; **MUST NOT** be embedded in the SPA or in browser storage. (Using the dev token from the BFF is correct; shipping it to the browser is not.)
- **Accessibility** and clear UX states are first-class, not afterthoughts.

## 8. Deliverables
A Git repository (this one, or your own fork/copy) containing:
- **`frontend/`** — your React + TypeScript app.
- **`bff/`** — your backend-for-frontend (FastAPI recommended).
- **Tests** — at minimum:
  - **MUST** backend/BFF API tests (including the command path);
  - **MUST** at least one **frontend** component or integration test;
  - **MUST** at least one **security/authorization** test (e.g. a `viewer` token is rejected by the BFF for a privileged command);
  - **MUST** at least one **real-time behaviour** test **or** a clearly **documented** approach (how you would test snapshot/delta/reconnect).
- **`README.md`** — how to run everything (mock domain + BFF + frontend), and the dev tokens to use.
- **Architecture diagram** — a simple diagram (Mermaid/PNG/SVG) of the runtime and the **command path**.
- **`ARCHITECTURE.md` / short ADR(s)** — your **key decisions and trade-offs**: BPMN rendering choice, state/real-time model, the command-path design, what you deliberately deferred, and why.
- **Production hardening backlog** — a short list of what you would add for production (real OIDC/PKCE, mTLS, persistence, scaling/fan-out, observability, rate limiting, CSP/Trusted Types, etc.).

## 9. Out-of-scope (please do NOT build)
To keep this within the time budget, you are **not** expected to deliver:
- production-grade infrastructure, real Kubernetes, real service mesh, or real ERP/DCS connectors;
- a real OIDC provider or real PKI/mTLS (a dev token is sufficient; *describe* the production approach);
- persistence/migrations (in-memory is fine), or multi-tenant/i18n breadth;
- the full BPMN spec (only the provided linear process must render/overlay);
- visual/design-system polish; extensive test coverage (a few **meaningful** tests beat many shallow ones);
- WebGL/WebAssembly/WebRTC/GraphQL — not part of this slice.

## 10. Submission instructions, time & use-of-AI policy
- **Submit** a link to a Git repository (or a zip) with all of the above, plus a short note (in the README) on: how long you spent, what you skipped, and what you'd do next.
- **Time:** target **6–8 hours**. Do not over-invest; we explicitly value scoping and a clear
  "what's next" over completeness.
- **Use of AI tools is allowed and encouraged.** However, **you must understand and be able to
  defend every line you submit.** A short **defense/discussion** follows in the interview:
  we will ask you to walk through your boundaries, trade-offs, and security decisions, and to
  **extend** the solution live (e.g. add a command, change the authorization rule, reason about
  conflation under load). Submissions you cannot explain will not pass.
- **Questions / assumptions:** if anything is ambiguous, **make a reasonable assumption, write
  it down in the README, and proceed.** Documented assumptions are a positive signal.

---

*Thank you for your time and interest. This exercise mirrors the real boundaries we work within
on `ENT.IEDP.UX`; we hope it's an interesting few hours.*
