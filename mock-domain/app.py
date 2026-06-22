"""
FactoryOS / ENT.IEDP.UX — Take-home scaffold
Mock DOMAIN service: "Process Engine"

This is a PROVIDED, intentionally simplified mock of a domain-authoritative BPMN
process engine. It exists so the candidate can build the vertical slice
(frontend + thin BFF) without access to proprietary systems.

It is NOT production code and is NOT the subject of evaluation:
  * auth here is a trivial dev-token map (the candidate's BFF is where real,
    server-side authorization, idempotency and audit must live);
  * persistence is in-memory and reset on restart;
  * the "engine" is a toy that advances tokens on a timer.

Run:
    pip install -r requirements.txt
    uvicorn app:app --reload --port 8080
"""
from __future__ import annotations

import asyncio
import itertools
import random
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import PlainTextResponse

# --------------------------------------------------------------------------- #
# Dev authentication (TRIVIAL ON PURPOSE — see module docstring).
# The DOMAIN trusts its caller; real per-user / object-level authorization is a
# BFF responsibility. These tokens let the candidate exercise role-aware flows.
# --------------------------------------------------------------------------- #
DEV_TOKENS: dict[str, dict[str, Any]] = {
    "dev-viewer-token":   {"sub": "u-viewer",   "name": "Vera Viewer",   "roles": ["viewer"]},
    "dev-operator-token": {"sub": "u-operator", "name": "Olek Operator", "roles": ["viewer", "operator"]},
    "dev-admin-token":    {"sub": "u-admin",    "name": "Ada Admin",     "roles": ["viewer", "operator", "admin"]},
}

# Which command types each role MAY request (illustrative; the BFF must enforce).
COMMAND_ROLE_MATRIX: dict[str, set[str]] = {
    "RETRY_ACTIVITY": {"operator", "admin"},
    "CANCEL_INSTANCE": {"admin"},
    "SIGNAL": {"operator", "admin"},
}

ACTIVITY_ORDER = ["StartEvent_1", "Task_Validate", "Task_Reserve", "Task_Ship", "EndEvent_1"]
RISKY_ACTIVITY = "Task_Reserve"  # may raise an incident, enabling RETRY_ACTIVITY demos
SAMPLE_BPMN = Path(__file__).parent / "samples" / "order-fulfillment.bpmn"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# --------------------------------------------------------------------------- #
# In-memory state
# --------------------------------------------------------------------------- #
DEFINITIONS: dict[str, dict[str, Any]] = {
    "order-fulfillment": {
        "id": "order-fulfillment",
        "name": "Order Fulfillment",
        "version": 1,
        "bpmnFile": "order-fulfillment.bpmn",
    }
}

INSTANCES: dict[str, dict[str, Any]] = {}
EVENTS: list[dict[str, Any]] = []           # append-only; each event has a monotonic "seq"
COMMANDS_BY_IDEMPOTENCY: dict[str, dict[str, Any]] = {}
_seq = itertools.count(1)
_inst_counter = itertools.count(1)


def _new_instance(status_target: str) -> dict[str, Any]:
    """Create an instance pre-positioned to illustrate a given status."""
    iid = f"pi-{next(_inst_counter):04d}"
    activities = {
        a: {"id": a, "status": "PENDING", "enteredAt": None, "exitedAt": None}
        for a in ACTIVITY_ORDER
    }
    inst = {
        "id": iid,
        "definitionId": "order-fulfillment",
        "businessKey": f"ORDER-{random.randint(1000, 9999)}",
        "status": "RUNNING",          # RUNNING | INCIDENT | COMPLETED | CANCELED
        "startedAt": now_iso(),
        "endedAt": None,
        "cursorIndex": 0,             # index into ACTIVITY_ORDER of the active node
        "activities": activities,
        # Variables include a deliberately "sensitive" field to exercise masking.
        "variables": {
            "customer": f"ACME-{random.randint(10, 99)}",
            "amount": random.choice([1200, 4300, 980, 25000]),
            "_sensitiveNote": "INTERNAL pricing tier A — mask for viewer role",
        },
    }
    # position the instance
    if status_target == "RUNNING":
        _enter(inst, 1)  # active on Task_Validate
    elif status_target == "INCIDENT":
        _enter(inst, 2)
        _raise_incident(inst)
    elif status_target == "COMPLETED":
        for i in range(len(ACTIVITY_ORDER)):
            _enter(inst, i)
            _complete_current(inst)
        inst["status"] = "COMPLETED"
        inst["endedAt"] = now_iso()
    return inst


def _emit(instance_id: str, etype: str, activity_id: Optional[str], detail: str = "") -> None:
    EVENTS.append(
        {
            "seq": next(_seq),
            "eventId": f"ev-{len(EVENTS) + 1:06d}",
            "instanceId": instance_id,
            "type": etype,  # ACTIVITY_STARTED|ACTIVITY_COMPLETED|ACTIVITY_FAILED|INSTANCE_COMPLETED|INSTANCE_CANCELED|INCIDENT_RAISED|INCIDENT_RESOLVED
            "activityId": activity_id,
            "ts": now_iso(),
            "detail": detail,
        }
    )


def _enter(inst: dict[str, Any], index: int) -> None:
    inst["cursorIndex"] = index
    act_id = ACTIVITY_ORDER[index]
    inst["activities"][act_id]["status"] = "ACTIVE"
    inst["activities"][act_id]["enteredAt"] = now_iso()
    _emit(inst["id"], "ACTIVITY_STARTED", act_id)


def _complete_current(inst: dict[str, Any]) -> None:
    act_id = ACTIVITY_ORDER[inst["cursorIndex"]]
    inst["activities"][act_id]["status"] = "COMPLETED"
    inst["activities"][act_id]["exitedAt"] = now_iso()
    _emit(inst["id"], "ACTIVITY_COMPLETED", act_id)


def _raise_incident(inst: dict[str, Any]) -> None:
    act_id = ACTIVITY_ORDER[inst["cursorIndex"]]
    inst["activities"][act_id]["status"] = "FAILED"
    inst["status"] = "INCIDENT"
    _emit(inst["id"], "ACTIVITY_FAILED", act_id, "stock reservation failed")
    _emit(inst["id"], "INCIDENT_RAISED", act_id, "manual retry required")


def _advance(inst: dict[str, Any]) -> None:
    """Advance one running instance by a single step (called by the simulator)."""
    if inst["status"] != "RUNNING":
        return
    idx = inst["cursorIndex"]
    cur = ACTIVITY_ORDER[idx]

    # Risky activity may fail and raise an incident the operator must retry.
    if cur == RISKY_ACTIVITY and random.random() < 0.35:
        _raise_incident(inst)
        return

    _complete_current(inst)
    if idx + 1 >= len(ACTIVITY_ORDER):
        inst["status"] = "COMPLETED"
        inst["endedAt"] = now_iso()
        _emit(inst["id"], "INSTANCE_COMPLETED", None)
        return
    _enter(inst, idx + 1)


def _seed() -> None:
    INSTANCES.clear()
    EVENTS.clear()
    for target in ["RUNNING", "RUNNING", "INCIDENT", "COMPLETED"]:
        inst = _new_instance(target)
        INSTANCES[inst["id"]] = inst


# --------------------------------------------------------------------------- #
# Realtime fan-out
# --------------------------------------------------------------------------- #
class Hub:
    def __init__(self) -> None:
        self._clients: set[WebSocket] = set()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self._clients.add(ws)

    def disconnect(self, ws: WebSocket) -> None:
        self._clients.discard(ws)

    async def broadcast(self, message: dict[str, Any]) -> None:
        dead = []
        for ws in list(self._clients):
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)


hub = Hub()


def _instance_summary(inst: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": inst["id"],
        "definitionId": inst["definitionId"],
        "businessKey": inst["businessKey"],
        "status": inst["status"],
        "startedAt": inst["startedAt"],
        "endedAt": inst["endedAt"],
        "currentActivityIds": [ACTIVITY_ORDER[inst["cursorIndex"]]]
        if inst["status"] in ("RUNNING", "INCIDENT")
        else [],
    }


async def _simulator() -> None:
    """Advance running instances and broadcast every emitted event."""
    last_broadcast_seq = 0
    while True:
        await asyncio.sleep(2.5)
        # occasionally spawn a fresh instance to keep the list lively
        if random.random() < 0.15 and len(INSTANCES) < 12:
            inst = _new_instance("RUNNING")
            INSTANCES[inst["id"]] = inst
        for inst in list(INSTANCES.values()):
            if inst["status"] == "RUNNING" and random.random() < 0.7:
                _advance(inst)
        # broadcast any new events as deltas
        new_events = [e for e in EVENTS if e["seq"] > last_broadcast_seq]
        for ev in new_events:
            await hub.broadcast({"type": "event", "event": ev,
                                 "instance": _instance_summary(INSTANCES[ev["instanceId"]])})
            last_broadcast_seq = ev["seq"]


# --------------------------------------------------------------------------- #
# App
# --------------------------------------------------------------------------- #
app = FastAPI(title="FactoryOS UX — Mock Process Engine (domain)", version="1.0.0")


@app.on_event("startup")
async def _startup() -> None:
    _seed()
    asyncio.create_task(_simulator())


def require_principal(authorization: Optional[str] = Header(default=None)) -> dict[str, Any]:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="missing bearer token")
    token = authorization.split(" ", 1)[1].strip()
    principal = DEV_TOKENS.get(token)
    if principal is None:
        raise HTTPException(status_code=401, detail="invalid token")
    return principal


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/v1/process-definitions")
def list_definitions(_p: dict = Depends(require_principal)) -> dict[str, Any]:
    return {"items": list(DEFINITIONS.values())}


@app.get("/v1/process-definitions/{definition_id}/bpmn", response_class=PlainTextResponse)
def get_bpmn(definition_id: str, _p: dict = Depends(require_principal)) -> str:
    if definition_id not in DEFINITIONS:
        raise HTTPException(status_code=404, detail="definition not found")
    return SAMPLE_BPMN.read_text(encoding="utf-8")


@app.get("/v1/process-instances")
def list_instances(
    status: Optional[str] = Query(default=None),
    _p: dict = Depends(require_principal),
) -> dict[str, Any]:
    items = [_instance_summary(i) for i in INSTANCES.values()]
    if status:
        items = [i for i in items if i["status"] == status.upper()]
    items.sort(key=lambda i: i["startedAt"], reverse=True)
    return {"items": items}


@app.get("/v1/process-instances/{instance_id}")
def get_instance(instance_id: str, _p: dict = Depends(require_principal)) -> dict[str, Any]:
    inst = INSTANCES.get(instance_id)
    if inst is None:
        raise HTTPException(status_code=404, detail="instance not found")
    return {
        "id": inst["id"],
        "definitionId": inst["definitionId"],
        "businessKey": inst["businessKey"],
        "status": inst["status"],
        "startedAt": inst["startedAt"],
        "endedAt": inst["endedAt"],
        "currentActivityIds": _instance_summary(inst)["currentActivityIds"],
        "activities": list(inst["activities"].values()),
        "variables": inst["variables"],
    }


@app.get("/v1/process-instances/{instance_id}/events")
def get_events(
    instance_id: str,
    since: int = Query(default=0),
    _p: dict = Depends(require_principal),
) -> dict[str, Any]:
    if instance_id not in INSTANCES:
        raise HTTPException(status_code=404, detail="instance not found")
    items = [e for e in EVENTS if e["instanceId"] == instance_id and e["seq"] > since]
    return {"items": items, "cursor": EVENTS[-1]["seq"] if EVENTS else 0}


@app.post("/v1/process-instances/{instance_id}/commands")
async def submit_command(
    instance_id: str,
    body: dict[str, Any],
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    principal: dict = Depends(require_principal),
) -> dict[str, Any]:
    """
    Domain command intake. NOTE: this mock performs only minimal checks. The
    candidate's BFF MUST perform the authoritative server-side authorization,
    idempotency and audit BEFORE forwarding here.
    """
    if instance_id not in INSTANCES:
        raise HTTPException(status_code=404, detail="instance not found")
    if not idempotency_key:
        raise HTTPException(status_code=400, detail="Idempotency-Key header required")

    # idempotent replay
    if idempotency_key in COMMANDS_BY_IDEMPOTENCY:
        return COMMANDS_BY_IDEMPOTENCY[idempotency_key]

    ctype = (body or {}).get("type")
    if ctype not in COMMAND_ROLE_MATRIX:
        raise HTTPException(status_code=422, detail=f"unknown command type: {ctype}")

    inst = INSTANCES[instance_id]
    result: dict[str, Any] = {
        "commandId": f"cmd-{len(COMMANDS_BY_IDEMPOTENCY) + 1:06d}",
        "type": ctype,
        "instanceId": instance_id,
        "status": "ACCEPTED",
        "acceptedAt": now_iso(),
    }

    if ctype == "RETRY_ACTIVITY":
        if inst["status"] == "INCIDENT":
            act_id = ACTIVITY_ORDER[inst["cursorIndex"]]
            inst["activities"][act_id]["status"] = "ACTIVE"
            inst["status"] = "RUNNING"
            _emit(instance_id, "INCIDENT_RESOLVED", act_id, "retry requested")
        else:
            result["status"] = "REJECTED"
            result["reason"] = "no active incident"
    elif ctype == "CANCEL_INSTANCE":
        inst["status"] = "CANCELED"
        inst["endedAt"] = now_iso()
        _emit(instance_id, "INSTANCE_CANCELED", None, "canceled by command")
    elif ctype == "SIGNAL":
        _emit(instance_id, "INCIDENT_RESOLVED", None, "signal received")

    COMMANDS_BY_IDEMPOTENCY[idempotency_key] = result
    return result


@app.websocket("/v1/stream")
async def stream(ws: WebSocket) -> None:
    """
    Execution event stream. Sends a snapshot on connect, then deltas.
    Supports resume via ?since=<seq>. (Token may be passed as ?access_token= or
    in a subprotocol; this mock does not strictly enforce it — the BFF does.)
    """
    since = int(ws.query_params.get("since", "0") or "0")
    await hub.connect(ws)
    try:
        # snapshot
        await ws.send_json(
            {
                "type": "snapshot",
                "cursor": EVENTS[-1]["seq"] if EVENTS else 0,
                "instances": [_instance_summary(i) for i in INSTANCES.values()],
            }
        )
        # replay missed events if resuming
        for ev in [e for e in EVENTS if e["seq"] > since]:
            await ws.send_json({"type": "event", "event": ev,
                                "instance": _instance_summary(INSTANCES[ev["instanceId"]])})
        # keep the socket open; the simulator broadcasts deltas
        while True:
            await asyncio.sleep(30)
            await ws.send_json({"type": "ping", "ts": now_iso()})
    except WebSocketDisconnect:
        hub.disconnect(ws)
    except Exception:
        hub.disconnect(ws)
