# `frontend/` — React + TypeScript app (you implement)

Build the **Process Execution Console** UI. It talks **only to your BFF** (`VITE_BFF_BASE_URL`,
e.g. `http://localhost:8000`) — never to the domain engine directly.

You **MAY** choose your tooling (Vite is a fine default), component/styling approach, state
library, and BPMN renderer (`bpmn-js` is the obvious choice; a custom SVG overlay is fine if
you justify it). Clarity, correct boundaries and accessibility matter more than visual polish.

## Views & behaviour (MUST)
- **App Shell** — header, navigation, **role/user indicator**, content area, **error boundary**.
- **Instance list** — status + basic filter by status; explicit **loading / error / empty** states.
- **Instance detail**:
  - render the **BPMN diagram** for the instance's definition;
  - **live execution overlay** — visually distinguish **active / completed / failed** activities
    (use a **non-color-only** signal too, for accessibility);
  - **activity-state panel** + **recent-events** feed.
- **Realtime** — subscribe to the BFF WebSocket; apply **snapshot then deltas**; keep the list and
  the open instance consistent; define behaviour on **reconnect** (resume by cursor or re-snapshot).
- **Role-aware command intent** — a control (button/form) for at least `RETRY_ACTIVITY` on an
  incident. Reflect role in visibility/enabled state, **but rely on the BFF for authority**;
  show **submitting / accepted / rejected-with-reason** states and surface command status.
- **Accessibility (basic, MUST)** — keyboard operability for primary flows, focus management,
  meaningful labels/roles.

## Stretch (SHOULD / MAY)
- conflation / render-rate control so high event rates don't cause re-render storms (**SHOULD**);
- generate TS types from `../contracts/*.yaml` instead of hand-writing them (**MAY**);
- optimistic-then-confirmed command UX; second command (`CANCEL_INSTANCE`, admin) (**MAY**);
- offline/outbox sketch for command intents — documented is fine (**MAY**).

## Performance notes
- Do **not** push every WebSocket event straight into React state for a naive re-render.
  Prefer a stream store + conflation + memoized selectors; update **O(changed)**, not O(all).

## Tests (MUST include at least one)
- a component or integration test (e.g. list renders loading→data→empty; or the overlay maps
  activity status correctly);
- consider a **realtime** test (apply a delta to a snapshot) — or document the approach.

## Suggested env
```
VITE_BFF_BASE_URL=http://localhost:8000
```

> Boundary reminder: the frontend **captures intent**; the **BFF validates authority**. Never
> embed a domain token in the SPA or browser storage.
