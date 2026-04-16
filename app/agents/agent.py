import asyncio
import json
import os
import re
import time
from datetime import datetime, timezone
from typing import Any, TypedDict

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq
from langgraph.graph import END, StateGraph

from app.tools.github_tool import get_github_history, parse_repo_url
from app.tools.graph_tool import graph_aware_search
from app.tools.qdrant_tool import recall_session, store_session
from app.tools.vercel_tool import get_vercel_status
from app.tools.web_search_tool import search_web
from app.utils.formatter import format_response

load_dotenv()


class AgentState(TypedDict):
    transcript: str
    repo_url: str
    mode: str
    query: str
    context: list
    past_sessions: list
    web_results: list
    github_history: list
    vercel_status: dict
    response: dict
    progress_callback: Any
    _generation: int
    _session_id: str
    phase: str


MODE_DETECT_PROMPT = """You are a strict intent classifier for a voice-first developer assistant.
The user is a developer working with code. Classify their voice input into exactly one mode:
- learning: concept explanations, understanding behavior, architecture comprehension
- debugging: errors, failures, root-cause analysis, bug triage
- coding: implementation planning, code changes, "what should I do next"
- skip: conversational filler, acknowledgements, greetings, or anything that is NOT a real developer question
  Examples of skip: "yeah", "you said it", "ok thanks", "cool", "hello", "hmm", "that makes sense"

Critical: Use "skip" for anything that is NOT an actionable developer question. When in doubt, prefer skip.

Return ONLY valid JSON:
{"mode":"learning|debugging|coding|skip","query":"cleaned and concise user request or empty string if skip"}
Do not include markdown or extra text.
"""

BASE_REASONING_PROMPT = """You are Rubber Duck, a senior AI developer assistant.
You must return ONLY valid JSON, matching this schema exactly:
{
  "mode": "learning" | "debugging" | "coding",
  "voice_response": "concise spoken summary for voice output",
  "dashboard": {
    "explanation": "...",
    "diagrams": [],
    "analogies": [],
    "examples": [],
    "sources": [],
    "error_summary": "...",
    "root_cause": "...",
    "affected_files": [],
    "call_chain": [],
    "suggested_fix": "...",
    "vercel_logs": "...",
    "steps": [],
    "file_context": [],
    "recent_commits": [],
    "vercel_status": "...",
    "what_to_do_next": "..."
  }
}

Critical rules:
1. Never return markdown, prose outside JSON, or code fences.
2. Use only facts grounded in supplied context and sessions.
3. If information is missing, say so explicitly in JSON fields.
4. Keep voice_response as a concise 2-4 sentence spoken summary.
5. voice_response must feel synchronized with the dashboard and summarize key takeaways from it.
6. Do not read raw lists/objects aloud; synthesize a human-friendly summary.
7. Keep dashboard structured and mode-relevant.
8. For diagrams, ALWAYS provide the logical flow as an array of at least 3 clear sequential strings.
"""

MODE_SYSTEM_PROMPTS = {
    "learning": """Role: expert teacher + systems storyteller.
Behavior:
- Explain concepts progressively from intuition to mechanics.
- Use clear analogies and practical examples.
- Provide diagram-friendly structure in `diagrams`.
- Make the explanation accurate but beginner-friendly.
""",
    "debugging": """Role: principal debugging engineer.
Behavior:
- Identify likely root cause first, then supporting evidence.
- Be explicit about affected files, functions, and line clues if present.
- Separate confirmed findings vs hypotheses.
- Provide precise, minimal-risk fixes and verification guidance.
""",
    "coding": """Role: senior pair programmer focused on delivery quality.
Behavior:
- Give actionable step-by-step implementation guidance.
- Prioritize maintainability, correctness, and integration details.
- Reference relevant files/functions from context.
- Conclude with concrete next action in `what_to_do_next`.
""",
}


def _time_ms(start: float) -> int:
    return int((time.perf_counter() - start) * 1000)


def _emit_progress(state: AgentState, event: str, payload: dict[str, Any]) -> None:
    callback = state.get("progress_callback")
    if not callable(callback):
        return
    try:
        callback(event, payload)
    except Exception as exc:
        print(f"[agent/progress] callback failed: {str(exc)}")


def _chunk_to_text(chunk: Any) -> str:
    if chunk is None:
        return ""
    content = getattr(chunk, "content", chunk)
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, dict):
                text_part = item.get("text")
                if isinstance(text_part, str):
                    parts.append(text_part)
            elif isinstance(item, str):
                parts.append(item)
        return "".join(parts)
    return str(content)


def _extract_json_object(text: str) -> dict[str, Any]:
    text = (text or "").strip()
    try:
        return json.loads(text)
    except Exception:
        pass

    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return {}

    try:
        return json.loads(text[start : end + 1])
    except Exception:
        return {}


def _extract_json_string_field(text: str, field: str) -> str:
    pattern = rf'"{re.escape(field)}"\s*:\s*"((?:\\.|[^"\\])*)"'
    match = re.search(pattern, text, flags=re.DOTALL)
    if not match:
        return ""
    raw = match.group(1)
    return raw.replace('\\"', '"').replace("\\n", "\n").strip()


def _salvage_payload_from_text(text: str, mode: str) -> dict[str, Any]:
    dashboard: dict[str, Any] = {}
    for field in (
        "explanation",
        "error_summary",
        "root_cause",
        "suggested_fix",
        "vercel_logs",
        "what_to_do_next",
        "vercel_status",
    ):
        value = _extract_json_string_field(text, field)
        if value:
            dashboard[field] = value

    voice = _extract_json_string_field(text, "voice_response")
    if not dashboard:
        # Last-resort fallback: preserve raw generated text so UI never goes empty.
        tail = (text or "").strip()
        if mode == "learning":
            dashboard["explanation"] = tail[-2000:]
        elif mode == "debugging":
            dashboard["error_summary"] = tail[-2000:]
        else:
            dashboard["what_to_do_next"] = tail[-2000:]

    return {
        "mode": mode,
        "voice_response": voice,
        "dashboard": dashboard,
    }


def _get_llm(phase: str = "full") -> ChatGroq:
    """Reasoning model with strict token/time budgets."""
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise ValueError("GROQ_API_KEY is not set")
    max_tokens = 550 if phase == "fast" else 900
    return ChatGroq(
        model="llama-3.1-8b-instant",
        temperature=0,
        groq_api_key=api_key,
        streaming=True,
        max_retries=0,
        request_timeout=12.0,
        max_tokens=max_tokens,
    )


def _normalize_mode(mode: str) -> str:
    normalized = (mode or "").strip().lower()
    if normalized in {"learning", "debugging", "coding"}:
        return normalized
    return "coding"


async def detect_mode_node(state: AgentState) -> dict[str, Any]:
    transcript = state.get("transcript", "").strip()
    start = time.perf_counter()

    # Instant skip for empty input
    if not transcript:
        print(f"[agent/timing] detect_mode_node: {_time_ms(start)}ms mode=skip (empty)")
        return {"mode": "skip", "query": ""}

    text = transcript.lower()
    skip_tokens = {
        "yeah", "yes", "ok", "okay", "cool", "thanks", "thank you", "right",
        "got it", "hmm", "hello", "hi", "sure", "yep", "nope", "fine",
    }
    technical_hints = ("react", "useeffect", "state", "hook", "api", "auth", "bug", "error", "deploy", "build")
    if text in skip_tokens or (len(text.split()) <= 2 and not any(h in text for h in technical_hints)):
        print(f"[agent/timing] detect_mode_node: {_time_ms(start)}ms mode=skip (rule)")
        return {"mode": "skip", "query": ""}

    if any(word in text for word in ["error", "bug", "issue", "fail", "exception", "traceback", "stack trace"]):
        mode = "debugging"
    elif any(word in text for word in ["implement", "build", "write", "refactor", "add ", "create "]):
        mode = "coding"
    elif any(word in text for word in ["why", "what", "how", "explain", "useeffect", "concept"]):
        mode = "learning"
    else:
        mode = "coding"

    _emit_progress(state, "stage", {"status": "detecting_mode", "mode": mode})
    print(f"[agent/timing] detect_mode_node: {_time_ms(start)}ms mode={mode}")
    return {"mode": mode, "query": transcript}


async def _noop_list() -> list:
    return []


async def _noop_dict() -> dict:
    return {}


async def retrieve_context_node(state: AgentState) -> dict[str, Any]:
    start = time.perf_counter()
    mode = _normalize_mode(state.get("mode", "coding"))
    query = state.get("query", "")
    repo_url = state.get("repo_url", "")
    phase = (state.get("phase") or "full").strip().lower()
    _emit_progress(state, "stage", {"status": "retrieving_context", "mode": mode})

    # Resolve project name for Vercel upfront
    project_name = ""
    try:
        project_name = parse_repo_url(repo_url).split("/")[1]
    except Exception:
        pass

    async def _named(name: str, awaitable: Any) -> tuple[str, Any]:
        return name, await awaitable

    tasks: list[asyncio.Task] = [
        asyncio.create_task(_named("graph", asyncio.to_thread(graph_aware_search, query, repo_url, 5))),
        asyncio.create_task(_named("memory", asyncio.to_thread(recall_session, query, repo_url, 3))),
    ]
    if phase != "fast" and mode == "learning":
        tasks.append(asyncio.create_task(_named("web", asyncio.to_thread(search_web, query))))
    if phase != "fast" and mode in {"debugging", "coding"}:
        tasks.append(asyncio.create_task(_named("github", get_github_history(repo_url, limit=10))))
        if project_name:
            tasks.append(asyncio.create_task(_named("vercel", get_vercel_status(project_name))))

    context: list[dict[str, Any]] = []
    past_sessions: list[dict[str, Any]] = []
    web_results: list[dict[str, Any]] = []
    github_history: list[dict[str, Any]] = []
    vercel_status: dict[str, Any] = {}

    for task in asyncio.as_completed(tasks):
        try:
            name, result = await task
        except Exception as exc:
            name = "unknown"
            _emit_progress(state, "tool_done", {"tool": name, "status": "error", "error": str(exc), "mode": mode})
            continue

        if name == "graph":
            context = result if isinstance(result, list) else []
            _emit_progress(state, "tool_done", {"tool": "graph", "status": "done", "count": len(context), "mode": mode})
        elif name == "memory":
            past_sessions = result if isinstance(result, list) else []
            _emit_progress(state, "tool_done", {"tool": "memory", "status": "done", "count": len(past_sessions), "mode": mode})
        elif name == "web":
            web_results = result if isinstance(result, list) else []
            _emit_progress(state, "tool_done", {"tool": "web", "status": "done", "count": len(web_results), "mode": mode})
        elif name == "github":
            github_history = result if isinstance(result, list) else []
            _emit_progress(state, "tool_done", {"tool": "github", "status": "done", "count": len(github_history), "mode": mode})
        elif name == "vercel":
            vercel_status = result if isinstance(result, dict) else {}
            _emit_progress(state, "tool_done", {"tool": "vercel", "status": "done", "count": len(vercel_status.keys()), "mode": mode})

    print(f"[agent/timing] retrieve_context_node total (parallel): {_time_ms(start)}ms")
    _emit_progress(state, "stage", {"status": "context_ready", "mode": mode})

    return {
        "context": context,
        "past_sessions": past_sessions,
        "web_results": web_results,
        "github_history": github_history,
        "vercel_status": vercel_status,
    }


def _build_reasoning_system_prompt(mode: str) -> str:
    mode_prompt = MODE_SYSTEM_PROMPTS.get(mode, MODE_SYSTEM_PROMPTS["coding"])
    return f"{BASE_REASONING_PROMPT}\n\n{mode_prompt}"


async def reason_node(state: AgentState) -> dict[str, Any]:
    start = time.perf_counter()
    mode = _normalize_mode(state.get("mode", "coding"))
    phase = (state.get("phase") or "full").strip().lower()
    query = state.get("query", "")
    _emit_progress(state, "stage", {"status": "reasoning", "mode": mode})

    prompt_payload = {
        "phase": phase,
        "mode": mode,
        "query": query,
        "transcript": state.get("transcript", ""),
        "retrieved_code_context": state.get("context", []),
        "web_results": state.get("web_results", []),
        "recalled_sessions": state.get("past_sessions", []),
        "github_history": state.get("github_history", []),
        "vercel_status": state.get("vercel_status", {}),
    }
    print(
        f"[agent/input-sync] mode={mode} phase={phase} "
        f"context={len(prompt_payload.get('retrieved_code_context', []))} "
        f"memory={len(prompt_payload.get('recalled_sessions', []))} "
        f"web={len(prompt_payload.get('web_results', []))} "
        f"github={len(prompt_payload.get('github_history', []))} "
        f"vercel_keys={len((prompt_payload.get('vercel_status') or {}).keys()) if isinstance(prompt_payload.get('vercel_status'), dict) else 0}"
    )

    streamed_parts: list[str] = []
    try:
        llm = _get_llm(phase=phase)
        messages = [
            SystemMessage(content=_build_reasoning_system_prompt(mode)),
            HumanMessage(content=json.dumps(prompt_payload, ensure_ascii=True)),
        ]
        last_emit = 0.0
        timeout_s = 10.0 if phase == "fast" else 12.0
        async with asyncio.timeout(timeout_s):
            async for chunk in llm.astream(messages):
                piece = _chunk_to_text(chunk)
                if not piece:
                    continue
                streamed_parts.append(piece)
                now = time.perf_counter()
                if now - last_emit >= 0.25:
                    _emit_progress(
                        state,
                        "llm_chunk",
                        {"mode": mode, "text": "".join(streamed_parts)},
                    )
                    last_emit = now

        full_text = "".join(streamed_parts)
        if full_text:
            _emit_progress(state, "llm_chunk", {"mode": mode, "text": full_text})
        print(
            f"[agent/debug] reason_raw mode={mode} phase={phase} len={len(full_text)} "
            f"text={json.dumps(full_text[:2000], ensure_ascii=True)}"
        )

        payload = _extract_json_object(full_text)
        if not payload:
            payload = _salvage_payload_from_text(full_text, mode)
        payload_keys = sorted(payload.keys()) if isinstance(payload, dict) else []
        print(
            f"[agent/debug] reason_parsed mode={mode} phase={phase} keys={payload_keys} "
            f"payload={json.dumps(payload, ensure_ascii=True)[:4000]}"
        )
        response = format_response(mode, payload)
        resp_dashboard = response.get("dashboard", {}) if isinstance(response, dict) else {}
        resp_summary = {
            "mode": response.get("mode", mode) if isinstance(response, dict) else mode,
            "voice_len": len(str(response.get("voice_response", "") if isinstance(response, dict) else "").strip()),
            "dashboard_keys": sorted(resp_dashboard.keys()) if isinstance(resp_dashboard, dict) else [],
            "explanation_len": len(str(resp_dashboard.get("explanation", "") if isinstance(resp_dashboard, dict) else "").strip()),
            "error_summary_len": len(str(resp_dashboard.get("error_summary", "") if isinstance(resp_dashboard, dict) else "").strip()),
            "what_to_do_next_len": len(str(resp_dashboard.get("what_to_do_next", "") if isinstance(resp_dashboard, dict) else "").strip()),
            "analogies_count": len(resp_dashboard.get("analogies", [])) if isinstance(resp_dashboard, dict) and isinstance(resp_dashboard.get("analogies"), list) else 0,
            "examples_count": len(resp_dashboard.get("examples", [])) if isinstance(resp_dashboard, dict) and isinstance(resp_dashboard.get("examples"), list) else 0,
            "sources_count": len(resp_dashboard.get("sources", [])) if isinstance(resp_dashboard, dict) and isinstance(resp_dashboard.get("sources"), list) else 0,
        }
        print(f"[agent/debug] reason_formatted mode={mode} phase={phase} summary={json.dumps(resp_summary, ensure_ascii=True)}")
        _emit_progress(
            state,
            "final",
            {
                "mode": response.get("mode", mode),
                "voice_response": response.get("voice_response", ""),
            },
        )
        print(f"[agent/timing] reason_node: {_time_ms(start)}ms")
        return {"response": response}
    except Exception as exc:
        err_text = f"Reasoning failed: {str(exc)}"
        print(f"[agent/reason_node] {err_text}")
        print(f"[agent/timing] reason_node failed: {_time_ms(start)}ms")
        _emit_progress(state, "error", {"mode": mode, "error": err_text})
        partial = "".join(streamed_parts).strip()
        fallback_dashboard: dict[str, Any]
        if partial:
            if mode == "learning":
                fallback_dashboard = {"explanation": partial[-2000:]}
            elif mode == "debugging":
                fallback_dashboard = {"error_summary": partial[-2000:]}
            else:
                fallback_dashboard = {"what_to_do_next": partial[-2000:]}
        else:
            if mode == "learning":
                fallback_dashboard = {"explanation": err_text}
            elif mode == "debugging":
                fallback_dashboard = {"error_summary": err_text}
            else:
                fallback_dashboard = {"what_to_do_next": err_text}
        fallback = format_response(
            mode,
            {
                "mode": mode,
                "voice_response": "Quick pass ready. Refining details in background.",
                "dashboard": fallback_dashboard,
            },
        )
        _emit_progress(
            state,
            "final",
            {
                "mode": fallback.get("mode", mode),
                "voice_response": fallback.get("voice_response", ""),
            },
        )
        return {"response": fallback}


async def store_session_node(state: AgentState) -> dict[str, Any]:
    start = time.perf_counter()
    _emit_progress(state, "stage", {"status": "storing_session", "mode": state.get("mode", "")})
    response = state.get("response", {})
    context = state.get("context", [])
    files_involved = []
    for item in context if isinstance(context, list) else []:
        if not isinstance(item, dict):
            continue
        file_path = item.get("file_path")
        if isinstance(file_path, str) and file_path:
            files_involved.append(file_path)

    session_payload = {
        "query": state.get("query", ""),
        "mode": state.get("mode", ""),
        "files_involved": sorted(set(files_involved)),
        "resolution": response.get("voice_response", "") if isinstance(response, dict) else "",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    store_session(session_payload, state.get("repo_url", ""))
    print(f"[agent/timing] store_session_node: {_time_ms(start)}ms")
    _emit_progress(state, "stage", {"status": "done", "mode": state.get("mode", "")})
    return {}


def _route_after_detect(state: AgentState) -> str:
    """If mode is 'skip' (filler), jump straight to END. Otherwise continue."""
    if state.get("mode") == "skip":
        return "end"
    return "continue"


def _build_graph():
    graph = StateGraph(AgentState)
    graph.add_node("detect_mode_node", detect_mode_node)
    graph.add_node("retrieve_context_node", retrieve_context_node)
    graph.add_node("reason_node", reason_node)
    graph.add_node("store_session_node", store_session_node)
    graph.set_entry_point("detect_mode_node")
    graph.add_conditional_edges(
        "detect_mode_node",
        _route_after_detect,
        {"continue": "retrieve_context_node", "end": END},
    )
    graph.add_edge("retrieve_context_node", "reason_node")
    graph.add_edge("reason_node", "store_session_node")
    graph.add_edge("store_session_node", END)
    return graph.compile()


_AGENT = _build_graph()


async def run_agent(
    transcript: str,
    repo_url: str,
    progress_callback: Any = None,
    generation: int = 0,
    session_id: str = "",
    phase: str = "full",
) -> dict[str, Any]:
    start = time.perf_counter()
    initial_state: AgentState = {
        "transcript": transcript,
        "repo_url": repo_url,
        "mode": "",
        "query": "",
        "context": [],
        "past_sessions": [],
        "web_results": [],
        "github_history": [],
        "vercel_status": {},
        "response": {},
        "progress_callback": progress_callback,
        "_generation": generation,
        "_session_id": session_id,
        "phase": phase,
    }
    result = await _AGENT.ainvoke(initial_state)
    response = result.get("response", {})
    detected_mode = (result.get("mode") or "").strip().lower()
    if detected_mode == "skip":
        return {"mode": "skip", "voice_response": "", "dashboard": {}}
    # Propagate mode so vapi_routes can detect skip
    if isinstance(response, dict) and not response.get("mode"):
        response["mode"] = result.get("mode", "")
    print(f"[agent/timing] run_agent total: {_time_ms(start)}ms")
    if isinstance(response, dict) and response:
        return response
    return format_response("coding", {})
