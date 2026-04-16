import json
import os
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from dotenv import load_dotenv

load_dotenv()


def _fetch_json(url: str, token: str) -> dict[str, Any]:
    request = Request(
        url,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        method="GET",
    )
    with urlopen(request, timeout=20) as response:
        return json.loads(response.read().decode("utf-8"))


async def get_vercel_status(project_name: str) -> dict[str, Any]:
    token = os.getenv("VERCEL_TOKEN")
    if not token:
        return {"status": "not configured"}

    query = {"limit": 1}
    if project_name:
        query["app"] = project_name

    try:
        deployments_url = f"https://api.vercel.com/v6/deployments?{urlencode(query)}"
        payload = _fetch_json(deployments_url, token)
        deployments = payload.get("deployments", [])
        if not deployments:
            return {
                "status": "unknown",
                "project_name": project_name,
                "build_logs": [],
                "errors": ["No deployments found"],
            }

        latest = deployments[0]
        deployment_id = latest.get("uid", "")
        logs: list[dict[str, Any]] = []
        errors: list[str] = []

        if deployment_id:
            events_url = f"https://api.vercel.com/v2/deployments/{quote(deployment_id)}/events"
            try:
                events_payload = _fetch_json(events_url, token)
                events = events_payload if isinstance(events_payload, list) else []
                for event in events:
                    payload_data = event.get("payload", {}) if isinstance(event, dict) else {}
                    event_text = payload_data.get("text", "")
                    event_type = event.get("type", "")
                    created = event.get("created", None)
                    logs.append(
                        {"type": event_type, "text": event_text, "created": created}
                    )
                    if isinstance(event_text, str) and "error" in event_text.lower():
                        errors.append(event_text)
            except Exception as exc:
                errors.append(f"Could not fetch deployment events: {str(exc)}")

        if latest.get("errorMessage"):
            errors.append(str(latest.get("errorMessage")))

        return {
            "status": latest.get("state", "unknown"),
            "project_name": latest.get("name", project_name),
            "deployment_id": deployment_id,
            "url": latest.get("url", ""),
            "created_at": latest.get("createdAt"),
            "build_logs": logs,
            "errors": errors,
        }
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")
        return {
            "status": "error",
            "project_name": project_name,
            "build_logs": [],
            "errors": [f"Vercel API error {exc.code}: {detail}"],
        }
    except URLError as exc:
        return {
            "status": "error",
            "project_name": project_name,
            "build_logs": [],
            "errors": [f"Network error: {exc.reason}"],
        }
    except Exception as exc:
        return {
            "status": "error",
            "project_name": project_name,
            "build_logs": [],
            "errors": [str(exc)],
        }
