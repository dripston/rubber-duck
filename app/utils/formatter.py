from typing import Any


def _safe_str(value: Any, default: str = "") -> str:
    if value is None:
        return default
    if isinstance(value, str):
        return value
    return str(value)


def _safe_list(value: Any) -> list[Any]:
    if isinstance(value, list):
        return value
    if value is None:
        return []
    return [value]


def _normalize_mode(mode: str) -> str:
    m = (mode or "").strip().lower()
    if m in {"learning", "debugging", "coding"}:
        return m
    return "coding"


def _dashboard_defaults(mode: str) -> dict[str, Any]:
    if mode == "learning":
        return {
            "explanation": "",
            "diagrams": [],
            "analogies": [],
            "examples": [],
            "sources": [],
        }
    if mode == "debugging":
        return {
            "error_summary": "",
            "root_cause": "",
            "affected_files": [],
            "call_chain": [],
            "suggested_fix": "",
            "vercel_logs": "",
        }
    return {
        "steps": [],
        "file_context": [],
        "recent_commits": [],
        "vercel_status": "",
        "what_to_do_next": "",
    }


def _trim_sentence(text: str, max_len: int = 180) -> str:
    s = _safe_str(text).strip()
    if len(s) <= max_len:
        return s
    return s[: max_len - 1].rstrip() + "…"


def _voice_from_dashboard(mode: str, dashboard: dict[str, Any]) -> tuple[str, str, int]:
    if mode == "learning":
        expl = _trim_sentence(dashboard.get("explanation", ""))
        analogies_count = len(dashboard.get("analogies", [])) if isinstance(dashboard.get("analogies"), list) else 0
        examples_count = len(dashboard.get("examples", [])) if isinstance(dashboard.get("examples"), list) else 0
        if expl:
            detail = []
            if analogies_count:
                detail.append(f"{analogies_count} analogy")
            if examples_count:
                detail.append(f"{examples_count} example")
            detail_text = f" I also included {', '.join(detail)}." if detail else ""
            return (
                f"I summarized this on the dashboard. {expl}{detail_text}",
                "dashboard.explanation",
                len(expl),
            )
        return "I summarized the concept on the dashboard with a clear explanation and supporting context.", "dashboard.explanation", 0
    if mode == "debugging":
        root = _trim_sentence(dashboard.get("root_cause", "") or dashboard.get("error_summary", ""))
        files_count = len(dashboard.get("affected_files", [])) if isinstance(dashboard.get("affected_files"), list) else 0
        if root:
            source = "dashboard.root_cause" if _safe_str(dashboard.get("root_cause", "")).strip() else "dashboard.error_summary"
            file_text = f" I also flagged {files_count} affected file(s)." if files_count else ""
            return f"I summarized the likely issue on the dashboard. {root}{file_text}", source, len(root)
        return "I mapped the likely issue and next debugging checks on the dashboard.", "dashboard.root_cause|error_summary", 0
    next_step = _trim_sentence(dashboard.get("what_to_do_next", ""))
    steps_count = len(dashboard.get("steps", [])) if isinstance(dashboard.get("steps"), list) else 0
    if next_step:
        step_text = f" I included {steps_count} actionable step(s)." if steps_count else ""
        return (
            f"I summarized the implementation plan on the dashboard. {next_step}{step_text}",
            "dashboard.what_to_do_next",
            len(next_step),
        )
    return "I added an implementation summary on the dashboard with practical next steps.", "dashboard.what_to_do_next", 0


def format_response(mode: str, raw: dict[str, Any]) -> dict[str, Any]:
    normalized_mode = _normalize_mode(raw.get("mode", mode) if isinstance(raw, dict) else mode)
    defaults = _dashboard_defaults(normalized_mode)
    raw_dashboard = raw.get("dashboard", {}) if isinstance(raw, dict) else {}
    if not isinstance(raw_dashboard, dict):
        raw_dashboard = {}

    dashboard: dict[str, Any] = {}
    for key, default_value in defaults.items():
        value = raw_dashboard.get(key, default_value)
        if isinstance(default_value, list):
            dashboard[key] = _safe_list(value)
        else:
            dashboard[key] = _safe_str(value)

    voice_response = _safe_str(raw.get("voice_response", "") if isinstance(raw, dict) else "")
    if not voice_response or voice_response == "I analyzed your request.":
        voice_response, source_field, source_len = _voice_from_dashboard(normalized_mode, dashboard)
        print(
            f"[agent/voice-sync] source=dashboard mode={normalized_mode} "
            f"field={source_field} field_len={source_len} voice_len={len(voice_response.strip())}"
        )
    else:
        print(
            f"[agent/voice-sync] source=model mode={normalized_mode} "
            f"voice_len={len(voice_response.strip())}"
        )

    return {
        "mode": normalized_mode,
        "voice_response": voice_response,
        "dashboard": dashboard,
    }
