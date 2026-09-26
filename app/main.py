from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
import time, uuid
from .groq_service import generate_vera_message
from typing import Any, Literal
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from .store import store, STARTED_AT, SCOPES
from .engine import compose, respond

app = FastAPI(
    title="VERA Merchant AI Assistant",
    version="1.0.0",
    description="Magicpin AI Challenge-compatible stateful decision engine."
)

class ContextPush(BaseModel):
    scope: Literal["category","merchant","customer","trigger"]
    context_id: str
    version: int = Field(ge=1)
    payload: dict[str, Any]
    delivered_at: str | None = None

class TickRequest(BaseModel):
    now: str
    available_triggers: list[str] = []

class ReplyRequest(BaseModel):
    conversation_id: str
    merchant_id: str
    customer_id: str | None = None
    from_role: str
    message: str
    received_at: str
    turn_number: int = 1

@app.get("/", response_class=HTMLResponse)
def dashboard():
    return Path(__file__).with_name("dashboard.html").read_text(encoding="utf-8")

@app.post("/v1/context")
def push_context(req: ContextPush):
    accepted, current = store.put(req.scope, req.context_id, req.version, req.payload)
    if not accepted:
        return {
        "accepted": False,
        "reason": "stale_version",
        "current_version": current
    }
    return {
        "accepted": True,
        "ack_id": f"ack_{req.context_id}_v{req.version}",
        "stored_at": datetime.now(timezone.utc).isoformat()
    }

@app.post("/v1/tick")
def tick(req: TickRequest):
    actions = []
    for trigger_id in req.available_triggers:
        trigger = store.contexts["trigger"].get(trigger_id)
        if not trigger:
            continue
        suppression_key = trigger.get("suppression_key") or trigger_id
        if suppression_key in store.suppression:
            continue

        merchant_id = store.find_merchant_for_trigger(trigger)
        merchant = store.contexts["merchant"].get(merchant_id) if merchant_id else None
        if not merchant:
            continue

        category = store.category_for(merchant)
        customer_id = store.find_customer_for_trigger(trigger)
        customer = store.contexts["customer"].get(customer_id) if customer_id else None
        msg = compose(category, merchant, trigger, customer)
        msg["body"] = generate_vera_message(
        category=category,
        merchant=merchant,
        trigger=trigger,
        customer=customer,
        deterministic_message=msg["body"],
        rationale=msg["rationale"],
)

        conv_id = f"conv_{uuid.uuid4().hex[:12]}"
        store.conversations[conv_id] = {
            "merchant_id": merchant_id,
            "customer_id": customer_id,
            "trigger_id": trigger_id,
            "last_body": msg["body"],
            "turns": []
        }
        store.suppression.add(msg["suppression_key"])

        # First outbound uses a template, as required by the brief.
        actions.append({
            "conversation_id": conv_id,
            "merchant_id": merchant_id,
            "customer_id": customer_id,
            "send_as": msg["send_as"],
            "trigger_id": trigger_id,
            "template_name": f"vera_{trigger.get('kind','general')}_v1",
            "template_params": [msg["body"]],
            **msg
        })
    return {"actions": actions}

@app.post("/v1/reply")
def reply(req: ReplyRequest):
    conv = store.conversations.get(req.conversation_id)
    if not conv:
        # Be resilient if the judge resumes a conversation after a process boundary.
        conv = {"merchant_id": req.merchant_id, "customer_id": req.customer_id, "turns": []}
        store.conversations[req.conversation_id] = conv
    merchant = store.contexts["merchant"].get(req.merchant_id, {"identity": {"name": "your business"}})
    conv.setdefault("turns", []).append({"from": req.from_role, "body": req.message, "turn": req.turn_number})
    result = respond(req.message, conv, merchant)
    if result.get("body"):
        conv["last_body"] = result["body"]
        conv["turns"].append({"from": "vera", "body": result["body"], "turn": req.turn_number + 1})
    return result

@app.get("/v1/healthz")
def healthz():
    return {
        "status": "ok",
        "uptime_seconds": int((datetime.now(timezone.utc) - STARTED_AT).total_seconds()),
        "contexts_loaded": store.counts()
    }

@app.get("/v1/metadata")
def metadata():
    return {
        "team_name": "VERA Intelligence",
        "team_members": ["Aastha Singh"],
        "model": "Deterministic hybrid decision engine (optional LLM-ready)",
        "approach": "trigger dispatch + context-grounded composition + suppression + auto-reply/intent handling",
        "contact_email": "aasthasingh1605@gmail.com",
        "version": "1.0.0",
        "submitted_at": datetime.now(timezone.utc).isoformat()
    }

@app.get("/v1/debug/state")
def debug_state():
    return {
        "counts": store.counts(),
        "conversations": len(store.conversations),
        "suppression_keys": len(store.suppression)
    }
