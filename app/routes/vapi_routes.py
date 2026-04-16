import uuid
import json
import asyncio
import re
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.agents.agent import run_agent
from app.tools.qdrant_tool import embed_codebase

router = APIRouter()

_SESSION_DASHBOARDS: dict[str, dict[str, Any]] = {}
_SESSION_GENERATION: dict[str, int] = {}
_SESSION_TASKS: dict[str, asyncio.Task] = {}
_EMBEDDED_REPOS: set[str] = set()


class SessionStartRequest(BaseModel):
    repo_url: str


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _extract_stream_field(text: str, field: str) -> str:
    pattern = rf'"{re.escape(field)}"\s*:\s*"([^"]*)'
    matches = list(re.finditer(pattern, text, flags=re.DOTALL))
    if not matches:
        return ""
    raw = matches[-1].group(1)
    return raw.replace("\\n", "\n").replace('\\"', '"')


def _dashboard_from_stream(mode: str, text: str, current: Any) -> dict[str, Any]:
    existing = current if isinstance(current, dict) else {}
    t = (text or "").strip()
    if not t:
        return existing

    dashboard = dict(existing)
    dashboard["_stream"] = t[-1500:]

    if mode == "learning":
        ex = _extract_stream_field(t, "explanation")
        if ex: dashboard["explanation"] = ex
    elif mode == "debugging":
        ex = _extract_stream_field(t, "error_summary")
        if ex: dashboard["error_summary"] = ex
    else:
        ex = _extract_stream_field(t, "what_to_do_next")
        if ex: dashboard["what_to_do_next"] = ex
    return dashboard


def _dashboard_has_content(dashboard: Any) -> bool:
    if not isinstance(dashboard, dict):
        return False
    for value in dashboard.values():
        if isinstance(value, str) and value.strip():
            return True
        if isinstance(value, list) and len(value) > 0:
            return True
        if isinstance(value, dict) and len(value.keys()) > 0:
            return True
    return False


def _nonempty_text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _log_dashboard_snapshot(label: str, payload: Any) -> None:
    if not isinstance(payload, dict):
        print(f"[vapi/debug] {label}: <non-dict payload>")
        return
    mode = payload.get("mode", "")
    voice = str(payload.get("voice_response", "") or "")
    dashboard = payload.get("dashboard", {})
    if not isinstance(dashboard, dict):
        dashboard = {}
    summary = {
        "mode": mode,
        "voice_len": len(voice.strip()),
        "dashboard_keys": sorted(dashboard.keys()),
        "explanation_len": len(str(dashboard.get("explanation", "") or "").strip()),
        "error_summary_len": len(str(dashboard.get("error_summary", "") or "").strip()),
        "what_to_do_next_len": len(str(dashboard.get("what_to_do_next", "") or "").strip()),
        "analogies_count": len(dashboard.get("analogies", [])) if isinstance(dashboard.get("analogies"), list) else 0,
        "examples_count": len(dashboard.get("examples", [])) if isinstance(dashboard.get("examples"), list) else 0,
        "sources_count": len(dashboard.get("sources", [])) if isinstance(dashboard.get("sources"), list) else 0,
        "tool_updates_count": len(dashboard.get("tool_updates", [])) if isinstance(dashboard.get("tool_updates"), list) else 0,
    }
    print(f"[vapi/debug] {label} summary: {json.dumps(summary, ensure_ascii=True)}")
    print(f"[vapi/debug] {label} dashboard_json: {json.dumps(dashboard, ensure_ascii=True)[:4000]}")


def _track_session_task(session_id: str, task: asyncio.Task) -> None:
    _SESSION_TASKS[session_id] = task

    def _cleanup(done_task: asyncio.Task) -> None:
        if _SESSION_TASKS.get(session_id) is done_task:
            _SESSION_TASKS.pop(session_id, None)
        try:
            _ = done_task.exception()
        except asyncio.CancelledError:
            pass
        except Exception:
            pass

    task.add_done_callback(_cleanup)


async def process_in_background(transcript: str, repo_url: str, session_id: str, generation: int):
    # Check if a newer request already replaced us
    if _SESSION_GENERATION.get(session_id, 0) != generation:
        print(f"[vapi/webhook] stale run dropped (pre-start) session={session_id} gen={generation}")
        return

    started = datetime.now(timezone.utc)
    _SESSION_DASHBOARDS[session_id] = {
        "session_id": session_id,
        "repo_url": repo_url,
        "mode": _SESSION_DASHBOARDS.get(session_id, {}).get("mode", ""),
        "status": "processing",
        "dashboard": {"explanation": "Analyzing your request..."},
        "voice_response": "Got it, analyzing now...",
        "updated_at": _now_iso(),
    }

    def progress_callback(event: str, payload: dict[str, Any]) -> None:
        # Don't update dashboard if a newer request came in
        if _SESSION_GENERATION.get(session_id, 0) != generation:
            return

        session = _SESSION_DASHBOARDS.get(session_id, {})
        mode = str(payload.get("mode") or session.get("mode") or "learning").strip().lower()
        updated = {
            "session_id": session_id,
            "repo_url": repo_url,
            "mode": mode,
            "status": session.get("status", "processing"),
            "dashboard": session.get("dashboard", {}),
            "voice_response": session.get("voice_response", "Got it, analyzing now..."),
            "updated_at": _now_iso(),
        }

        if event == "stage":
            updated["status"] = str(payload.get("status") or updated["status"])
        elif event == "tool_done":
            tool = str(payload.get("tool") or "tool")
            updated["status"] = f"tool:{tool}"
            dashboard_obj = updated.get("dashboard", {})
            if isinstance(dashboard_obj, dict):
                tool_updates = dashboard_obj.get("tool_updates", [])
                if not isinstance(tool_updates, list):
                    tool_updates = []
                tool_updates = [*tool_updates[-4:], payload]
                dashboard_obj["tool_updates"] = tool_updates
                updated["dashboard"] = dashboard_obj
        elif event == "llm_chunk":
            updated["status"] = "reasoning"
            stream_text = str(payload.get("text") or "")
            updated["dashboard"] = _dashboard_from_stream(mode, stream_text, updated.get("dashboard"))
        elif event == "final":
            updated["status"] = "finalizing"
            final_voice = str(payload.get("voice_response") or "").strip()
            if final_voice:
                updated["voice_response"] = final_voice
        elif event == "error":
            updated["status"] = "error"

        _SESSION_DASHBOARDS[session_id] = updated

    # IMMEDIATELY push the initial 'processing' state to SSE listeners
    # so the frontend updates without waiting for the agent to start
    # Note: the EventSource endpoint pulls from _SESSION_DASHBOARDS,
    # but we can also actively push it if we implement an SSE publisher.
    # Currently, clients get it on the next 250ms interval tick.
    
    try:
        fast_result = await run_agent(
            transcript,
            repo_url,
            progress_callback=progress_callback,
            generation=generation,
            session_id=session_id,
            phase="fast",
        )

        # Check staleness before writing final result
        if _SESSION_GENERATION.get(session_id, 0) != generation:
            print(f"[vapi/webhook] stale run dropped (post-agent) session={session_id} gen={generation}")
            return

        mode = fast_result.get("mode", "") if isinstance(fast_result, dict) else ""
        voice_response = fast_result.get("voice_response", "") if isinstance(fast_result, dict) else ""
        dashboard = fast_result.get("dashboard", {}) if isinstance(fast_result, dict) else {}
        _log_dashboard_snapshot(f"fast_result session={session_id}", fast_result if isinstance(fast_result, dict) else {})
        elapsed_ms = int((datetime.now(timezone.utc) - started).total_seconds() * 1000)
        print(f"[vapi/webhook] fast pass completed session={session_id} in {elapsed_ms}ms")

        # If the agent returned mode=skip, don't touch the dashboard
        if mode == "skip":
            print(f"[vapi/webhook] filler skipped session={session_id}")
            return

        _SESSION_DASHBOARDS[session_id] = {
            "session_id": session_id,
            "repo_url": repo_url,
            "mode": mode,
            "status": "fast_done",
            "dashboard": dashboard,
            "voice_response": voice_response,
            "updated_at": _now_iso(),
        }

        # Second pass: enrich details after fast response is already visible.
        if _SESSION_GENERATION.get(session_id, 0) != generation:
            return
        _SESSION_DASHBOARDS[session_id]["status"] = "enriching"
        _SESSION_DASHBOARDS[session_id]["updated_at"] = _now_iso()

        full_result = await run_agent(
            transcript,
            repo_url,
            progress_callback=progress_callback,
            generation=generation,
            session_id=session_id,
            phase="full",
        )
        if _SESSION_GENERATION.get(session_id, 0) != generation:
            return

        mode = full_result.get("mode", mode) if isinstance(full_result, dict) else mode
        next_voice = full_result.get("voice_response", "") if isinstance(full_result, dict) else ""
        next_dashboard = full_result.get("dashboard", {}) if isinstance(full_result, dict) else {}
        _log_dashboard_snapshot(f"full_result session={session_id}", full_result if isinstance(full_result, dict) else {})

        # Never overwrite good streamed/fast content with empty normalized defaults.
        if _dashboard_has_content(next_dashboard):
            dashboard = next_dashboard
        if _nonempty_text(next_voice) and next_voice != "I analyzed your request.":
            voice_response = next_voice
        total_elapsed_ms = int((datetime.now(timezone.utc) - started).total_seconds() * 1000)
        print(f"[vapi/webhook] full pass completed session={session_id} in {total_elapsed_ms}ms")

        _SESSION_DASHBOARDS[session_id] = {
            "session_id": session_id,
            "repo_url": repo_url,
            "mode": mode,
            "status": "done",
            "dashboard": dashboard,
            "voice_response": voice_response,
            "updated_at": _now_iso(),
        }
        _log_dashboard_snapshot(
            f"stored_final session={session_id}",
            {
                "mode": mode,
                "voice_response": voice_response,
                "dashboard": dashboard,
            },
        )
    except asyncio.CancelledError:
        print(f"[vapi/webhook] cancelled session={session_id} gen={generation}")
        raise
    except Exception as exc:
        if _SESSION_GENERATION.get(session_id, 0) != generation:
            return
        err_text = f"Agent execution failed: {str(exc)}"
        print(f"[vapi/webhook] {err_text}")
        _SESSION_DASHBOARDS[session_id] = {
            "session_id": session_id,
            "repo_url": repo_url,
            "mode": "learning",
            "status": "error",
            "dashboard": {"explanation": err_text},
            "voice_response": "I ran into an issue while preparing your response.",
            "updated_at": _now_iso(),
        }


@router.post("/session/start")
async def session_start(request: SessionStartRequest):
    repo_url = request.repo_url.strip()
    if not repo_url:
        raise HTTPException(status_code=400, detail="repo_url is required")

    if repo_url not in _EMBEDDED_REPOS:
        embed_result = await embed_codebase(repo_url)
        if isinstance(embed_result, dict) and "error" in embed_result:
            raise HTTPException(status_code=400, detail=embed_result["error"])
        _EMBEDDED_REPOS.add(repo_url)

    session_id = str(uuid.uuid4())
    _SESSION_DASHBOARDS[session_id] = {
        "session_id": session_id,
        "repo_url": repo_url,
        "mode": "",
        "status": "idle",
        "dashboard": {},
        "voice_response": "",
        "updated_at": _now_iso(),
    }
    _SESSION_GENERATION[session_id] = 0

    return {"session_id": session_id, "status": "ready"}


@router.post("/vapi/webhook")
async def vapi_webhook(request: Request):
    raw_body_bytes = await request.body()
    raw_body_text = raw_body_bytes.decode("utf-8", errors="replace")
    print("[vapi/webhook] raw request body:", raw_body_text)

    payload: dict[str, Any] = {}
    try:
        parsed = json.loads(raw_body_text) if raw_body_text else {}
        if isinstance(parsed, dict):
            payload = parsed
    except Exception:
        payload = {}

    message = payload.get("message", {}) if isinstance(payload, dict) else {}
    function_call = message.get("functionCall", {}) if isinstance(message, dict) else {}
    parameters = (
        function_call.get("parameters", {})
        if isinstance(function_call, dict)
        else {}
    )

    transcript = str(
        parameters.get("transcript")
        or payload.get("transcript")
        or message.get("transcript")
        or payload.get("query")
        or payload.get("text")
        or ""
    ).strip()
    repo_url = str(
        parameters.get("repo_url")
        or payload.get("repo_url")
        or message.get("repo_url")
        or payload.get("repoUrl")
        or message.get("repoUrl")
        or ""
    ).strip()
    session_id = str(
        parameters.get("session_id")
        or payload.get("session_id")
        or payload.get("sessionId")
        or message.get("session_id")
        or message.get("sessionId")
        or message.get("conversationId")
        or payload.get("conversationId")
        or ""
    ).strip()

    if not transcript:
        raise HTTPException(status_code=400, detail="transcript is required")
    if not repo_url:
        raise HTTPException(status_code=400, detail="repo_url is required")
    if not session_id:
        session_id = str(uuid.uuid4())

    existing = _SESSION_DASHBOARDS.get(session_id, {})
    _SESSION_DASHBOARDS[session_id] = {
        "session_id": session_id,
        "repo_url": repo_url,
        "mode": existing.get("mode", ""),
        "status": "queued",
        "dashboard": {"explanation": "Queued. Starting analysis..."},
        "voice_response": "Got it, analyzing now...",
        "updated_at": _now_iso(),
    }

    print(f"[vapi/webhook] queued session={session_id} transcript_len={len(transcript)}")

    # Bump generation — any older background task for this session becomes stale
    gen = _SESSION_GENERATION.get(session_id, 0) + 1
    _SESSION_GENERATION[session_id] = gen

    # Hard-cancel any in-flight task for this session.
    prev_task = _SESSION_TASKS.get(session_id)
    if prev_task and not prev_task.done():
        prev_task.cancel()

    _track_session_task(session_id, asyncio.create_task(
        process_in_background(transcript, repo_url, session_id, gen)
    ))
    return {"result": "Got it, analyzing now..."}


@router.get("/dashboard/{session_id}")
async def get_dashboard(session_id: str):
    session = _SESSION_DASHBOARDS.get(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


@router.get("/dashboard/stream/{session_id}")
async def stream_dashboard(session_id: str):
    async def event_generator():
        if session_id not in _SESSION_DASHBOARDS:
            error_payload = json.dumps({"detail": "Session not found"}, ensure_ascii=True)
            yield f"event: error\ndata: {error_payload}\n\n"
            return

        last_updated = ""
        while True:
            session = _SESSION_DASHBOARDS.get(session_id)
            if session is None:
                error_payload = json.dumps({"detail": "Session not found"}, ensure_ascii=True)
                yield f"event: error\ndata: {error_payload}\n\n"
                return

            updated_at = str(session.get("updated_at", ""))
            if updated_at != last_updated:
                last_updated = updated_at
                payload = json.dumps(session, ensure_ascii=True)
                yield f"data: {payload}\n\n"

            await asyncio.sleep(0.25)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
