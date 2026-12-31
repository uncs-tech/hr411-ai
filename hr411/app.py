"""FastAPI application for hr411.ai.

Lean route registration — auth, chat, conversations, health.
Port of uncs.ai app.py stripped to HR essentials.
"""
from __future__ import annotations

import logging
import time
from collections import defaultdict
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse, FileResponse
from fastapi.staticfiles import StaticFiles

from hr411 import config
from hr411.models import ChatRequest, LoginRequest, SessionInfo
from hr411 import auth
from hr411 import conversations
from hr411 import orchestrator
from hr411 import tenants as tenant_module
from hr411.agentic_engine import load_canon
from hr411.streaming import stream_agentic_ask
from hr411.tools.registry import execute_tool

# Import agents to register their tools
from hr411.agents.compliance import ComplianceAgent
from hr411.agents.policy import PolicyAgent
from hr411.agents.leave import LeaveAgent

logger = logging.getLogger(__name__)

# ── App Setup ───────────────────────────────────────────────────────

app = FastAPI(
    title="hr411.ai",
    description="Agentic HR AI Platform",
    version="0.1.0",
)

STATIC_DIR = Path(__file__).parent.parent / "static"

# ── Rate Limiting ───────────────────────────────────────────────────
# WHY: Prevent abuse. 20 requests per minute per session.
_rate_limits: dict[str, list[float]] = defaultdict(list)
RATE_LIMIT_MAX = 20  # requests per window
RATE_LIMIT_WINDOW = 60  # seconds


def _check_rate_limit(key: str) -> bool:
    """Returns True if request is allowed."""
    now = time.time()
    window = _rate_limits[key]
    # Remove old entries
    _rate_limits[key] = [t for t in window if now - t < RATE_LIMIT_WINDOW]
    if len(_rate_limits[key]) >= RATE_LIMIT_MAX:
        return False
    _rate_limits[key].append(now)
    return True


# ── Middleware ──────────────────────────────────────────────────────

@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.time()
    response = await call_next(request)
    elapsed = round((time.time() - start) * 1000)
    if request.url.path.startswith("/api/"):
        logger.info("%s %s → %d (%.0fms)", request.method, request.url.path, response.status_code, elapsed)
    return response


# ── Auth Helper ─────────────────────────────────────────────────────

async def _require_session(request: Request) -> dict:
    """Extract and validate session. Raises 401 if invalid."""
    token = auth.extract_token(request)
    if not token:
        raise HTTPException(status_code=401, detail="Authentication required")

    session = await auth.validate_session(token)
    if not session:
        raise HTTPException(status_code=401, detail="Session expired")

    return session


# ── Startup ─────────────────────────────────────────────────────────

@app.on_event("startup")
async def startup():
    """Initialize on startup."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Load system prompt
    load_canon()

    # Register specialist agents
    orchestrator.register_agent(ComplianceAgent())
    orchestrator.register_agent(PolicyAgent())
    orchestrator.register_agent(LeaveAgent())

    logger.info("hr411.ai started — agents: %s", orchestrator.list_agents())


# ── Health ──────────────────────────────────────────────────────────

@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "agents": orchestrator.list_agents(),
        "version": "0.1.0",
    }


# ── Auth Routes ─────────────────────────────────────────────────────

@app.post("/api/login")
async def login(req: LoginRequest):
    """Login with Microsoft or Google token."""
    # Validate token
    if req.provider == "azure_ad":
        claims = await auth.validate_microsoft_token(req.token)
    elif req.provider == "google":
        claims = await auth.validate_google_token(req.token)
    else:
        raise HTTPException(status_code=400, detail=f"Unknown provider: {req.provider}")

    if not claims:
        raise HTTPException(status_code=401, detail="Invalid token")

    email = claims["email"]
    name = claims["name"]

    # Resolve tenant membership
    membership = await auth.resolve_tenant_and_role(email)
    if not membership:
        raise HTTPException(
            status_code=403,
            detail=f"No tenant membership found for {email}. Contact your administrator.",
        )

    # Create session
    token = await auth.create_session(
        email=email,
        name=name,
        tenant_id=membership["tenant_id"],
        role=membership["role"],
        access_level=membership["access_level"],
    )

    response = JSONResponse({
        "token": token,
        "user_email": email,
        "user_name": name,
        "tenant_id": membership["tenant_id"],
        "tenant_name": membership["tenant_name"],
        "role": membership["role"],
        "access_level": membership["access_level"],
    })

    # Set HttpOnly cookie as backup
    response.set_cookie(
        key="hr411_session",
        value=token,
        httponly=True,
        secure=True,
        samesite="lax",
        max_age=config.SESSION_MAX_AGE_HOURS * 3600,
    )

    return response


@app.post("/api/logout")
async def logout(request: Request):
    """Invalidate session."""
    token = auth.extract_token(request)
    if token:
        await auth.invalidate_session(token)
    response = JSONResponse({"ok": True})
    response.delete_cookie("hr411_session")
    return response


@app.get("/api/session")
async def get_session(request: Request):
    """Check current session."""
    session = await _require_session(request)
    return {
        "user_email": session["user_email"],
        "user_name": session["user_name"],
        "tenant_id": session["tenant_id"],
        "role": session["role"],
        "access_level": session["access_level"],
    }


# ── Chat Routes ─────────────────────────────────────────────────────

# WHY: Public mode CTA appended to every answer for unauthenticated users.
# Logged-in users don't see this — their answers are already personalized.
_PUBLIC_CTA = (
    "\n\n---\n"
    "**Want answers specific to your company?** "
    "[Sign in](javascript:void(0)) to connect your business — "
    "get personalized compliance monitoring, employee handbooks tailored to your state, "
    "and leave management for your team. "
    "[Learn more at hrhelpforsmallbusiness.com](https://hrhelpforsmallbusiness.com)"
)


async def _get_optional_session(request: Request) -> dict | None:
    """Try to get session, return None if not authenticated (no error)."""
    token = auth.extract_token(request)
    if not token:
        return None
    return await auth.validate_session(token)


@app.post("/api/chat/stream")
async def chat_stream(req: ChatRequest, request: Request):
    """Streaming chat endpoint — works for both public and authenticated users.

    Public (no auth): Generic HR answers from public law data. Compliance +
    Policy agents only. CTA appended to every answer.

    Authenticated: Personalized answers with tenant context. All agents
    including Leave. No CTA.
    """
    session = await _get_optional_session(request)
    is_public = session is None

    # Rate limit — by IP for public, by email for authenticated
    rate_key = request.client.host if is_public else session["user_email"]
    if not _check_rate_limit(rate_key):
        raise HTTPException(status_code=429, detail="Rate limit exceeded. Try again in a minute.")

    if is_public:
        # Public mode — generic context, no tenant, no conversation persistence
        tenant_id = ""
        user_email = "public@hr411.ai"
        user_name = "Guest"
        access_level = 1
        tenant_config = {
            "tenant_name": "Public",
            "state": "",
            "employee_count": 0,
            "industry": "general",
        }
        history = []
        conv_id = None
    else:
        # Authenticated mode — full tenant context
        tenant_id = session["tenant_id"]
        user_email = session["user_email"]
        user_name = session["user_name"]
        access_level = session["access_level"]
        tenant_config = await tenant_module.get_tenant_config(tenant_id)

        conv_id = req.conversation_id
        if not conv_id:
            conv = await conversations.create_conversation(tenant_id, user_email)
            conv_id = conv["id"]
        history = await conversations.get_history_for_chat(conv_id, tenant_id)

    # Route to specialist agent
    routing = await orchestrator.route(
        req.message,
        access_level=access_level,
        tenant_id=tenant_id,
        tenant_config=tenant_config,
    )

    # WHY: Public users don't get Leave agent — it needs tenant data
    if is_public and routing["agent_name"] == "leave":
        routing = {
            "agent_name": "compliance",
            "tools": orchestrator.get_agent("compliance").get_tools(access_level),
            "agent_supplement": orchestrator.get_agent("compliance").get_system_prompt(),
        }

    async def event_generator():
        final_answer = ""
        agent_name = routing["agent_name"]

        # WHY: Tell public users the AI knows their context when logged in
        if is_public:
            import json as _json
            yield f"data: {_json.dumps({'type': 'mode', 'mode': 'public'})}\n\n"

        async for event_str in stream_agentic_ask(
            req.message,
            tools=routing["tools"],
            execute_tool_fn=execute_tool,
            access_level=access_level,
            user_name=user_name,
            user_email=user_email,
            tenant_id=tenant_id,
            tenant_config=tenant_config,
            history=history,
            agent_name=agent_name,
            agent_supplement=routing["agent_supplement"],
        ):
            # Intercept the done event to append CTA for public users
            if is_public and '"type": "done"' in event_str:
                import json
                try:
                    data = json.loads(event_str.replace("data: ", "").strip())
                    if data.get("answer"):
                        data["answer"] += _PUBLIC_CTA
                    event_str = f"data: {json.dumps(data)}\n\n"
                    final_answer = data.get("answer", "")
                except Exception:
                    pass
            elif '"type": "done"' in event_str:
                import json
                try:
                    data = json.loads(event_str.replace("data: ", "").strip())
                    final_answer = data.get("answer", "")
                except Exception:
                    pass

            yield event_str

        # Save messages only for authenticated users
        if final_answer and not is_public and conv_id:
            await conversations.add_message(conv_id, tenant_id, "user", req.message)
            msg = await conversations.add_message(
                conv_id, tenant_id, "assistant", final_answer,
                agent_used=agent_name,
                model_used=config.MODEL,
            )

            if not history:
                await conversations.auto_title(conv_id, tenant_id, req.message)

            import json
            yield f"data: {json.dumps({'type': 'message_saved', 'conversation_id': conv_id, 'message_id': str(msg.get('id', ''))})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# ── Conversation Routes ────────────────────────────────────────────

@app.get("/api/conversations")
async def list_conversations_route(request: Request):
    session = await _require_session(request)
    convs = await conversations.list_conversations(
        session["tenant_id"], session["user_email"]
    )
    return {"conversations": convs}


@app.get("/api/conversations/{conv_id}")
async def get_conversation_route(conv_id: str, request: Request):
    session = await _require_session(request)
    conv = await conversations.get_conversation(conv_id, session["tenant_id"])
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conv


@app.put("/api/conversations/{conv_id}")
async def rename_conversation_route(conv_id: str, request: Request):
    session = await _require_session(request)
    body = await request.json()
    title = body.get("title", "")
    if title:
        await conversations.rename_conversation(conv_id, session["tenant_id"], title)
    return {"ok": True}


@app.delete("/api/conversations/{conv_id}")
async def delete_conversation_route(conv_id: str, request: Request):
    session = await _require_session(request)
    await conversations.archive_conversation(conv_id, session["tenant_id"])
    return {"ok": True}


@app.post("/api/conversations/{conv_id}/feedback")
async def feedback_route(conv_id: str, request: Request):
    session = await _require_session(request)
    body = await request.json()
    message_id = body.get("message_id")
    feedback = body.get("feedback")  # 'up' or 'down'
    if message_id and feedback in ("up", "down"):
        await conversations.set_feedback(message_id, session["tenant_id"], feedback)
    return {"ok": True}


# ── Static Files ────────────────────────────────────────────────────

@app.get("/")
async def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/chat")
async def chat_page():
    return FileResponse(STATIC_DIR / "index.html")


# Mount static files last (catch-all)
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
