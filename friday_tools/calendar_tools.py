"""Google Calendar integration tools for Friday."""
from __future__ import annotations

import datetime
import os

from . import agent_tools_attr

_CALENDAR_SCOPES = ["https://www.googleapis.com/auth/calendar"]
_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _calendar_paths():
    return (
        os.path.join(_REPO_ROOT, "credentials.json"),
        os.path.join(_REPO_ROOT, "token.json"),
    )


def _get_calendar_service():
    """Returns (service, None) on success, or (None, friendly_error) on failure."""
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build
    except Exception as exc:  # noqa: BLE001
        return None, (
            f"Calendar is unavailable: required packages not installed ({exc}). "
            "Run: python -m pip install -r requirements.txt"
        )

    paths_fn = agent_tools_attr("_calendar_paths", _calendar_paths)
    creds_path, token_path = paths_fn()

    if not os.path.exists(creds_path):
        return None, (
            "Calendar isn't set up yet. To enable it, create an OAuth "
            "client (type: Desktop app) with the Google Calendar API "
            "enabled in Google Cloud Console, download it, and save it as "
            "credentials.json next to agent_overlay.py. See the README's "
            "Calendar setup section for the exact steps."
        )

    creds = None
    if os.path.exists(token_path):
        try:
            creds = Credentials.from_authorized_user_file(token_path, _CALENDAR_SCOPES)
        except Exception:  # noqa: BLE001
            creds = None

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except Exception:  # noqa: BLE001
                creds = None

        if not creds or not creds.valid:
            try:
                flow = InstalledAppFlow.from_client_secrets_file(
                    creds_path, _CALENDAR_SCOPES
                )
                creds = flow.run_local_server(port=0)
            except Exception as exc:  # noqa: BLE001
                return None, f"Calendar sign-in failed or was cancelled: {exc}"

        try:
            with open(token_path, "w", encoding="utf-8") as f:
                f.write(creds.to_json())
        except Exception:  # noqa: BLE001
            pass

    try:
        service = build("calendar", "v3", credentials=creds)
    except Exception as exc:  # noqa: BLE001
        return None, f"Calendar is unavailable: {exc}"
    return service, None


def list_calendar_events(max_results: int = 10, days_ahead: int = 30) -> str:
    """List upcoming events from the user's Google Calendar.

    Args:
        max_results: Maximum number of events to return. Defaults to 10.
        days_ahead: Only include events starting within this many days
            from now. Defaults to 30.
    """
    svc_fn = agent_tools_attr("_get_calendar_service", _get_calendar_service)
    service, err = svc_fn()
    if err:
        return err

    now = datetime.datetime.now(datetime.timezone.utc)
    time_min = now.isoformat()
    time_max = (now + datetime.timedelta(days=days_ahead)).isoformat()

    try:
        events_result = (
            service.events()
            .list(
                calendarId="primary",
                timeMin=time_min,
                timeMax=time_max,
                maxResults=max_results,
                singleEvents=True,
                orderBy="startTime",
            )
            .execute()
        )
    except Exception as exc:  # noqa: BLE001
        return f"Error listing calendar events: {exc}"

    events = events_result.get("items", [])
    if not events:
        return "No upcoming events found in that window."

    lines = []
    for ev in events:
        start = ev.get("start", {}).get("dateTime", ev.get("start", {}).get("date"))
        summary = ev.get("summary", "(no title)")
        lines.append(f"- {start}: {summary}")
    return "\n".join(lines)


def create_calendar_event(
    summary: str,
    start_iso: str,
    end_iso: str,
    description: str = "",
    timezone_name: str = "",
) -> str:
    """Create a new event on the user's Google Calendar.

    Args:
        summary: Short title of the event.
        start_iso: Start date/time in ISO 8601 format, e.g. 2026-10-01T15:00:00.
        end_iso: End date/time in ISO 8601 format, e.g. 2026-10-01T16:00:00.
        description: Optional longer description of the event.
        timezone_name: Optional IANA timezone name, e.g. Africa/Lagos. If
            you know the user's timezone from context, pass it here;
            otherwise this defaults to UTC.
    """
    svc_fn = agent_tools_attr("_get_calendar_service", _get_calendar_service)
    service, err = svc_fn()
    if err:
        return err

    tz_name = timezone_name or "UTC"
    event_body = {
        "summary": summary,
        "description": description,
        "start": {"dateTime": start_iso, "timeZone": tz_name},
        "end": {"dateTime": end_iso, "timeZone": tz_name},
    }
    try:
        created = service.events().insert(calendarId="primary", body=event_body).execute()
    except Exception as exc:  # noqa: BLE001
        return f"Error creating calendar event: {exc}"
    return f"Created event '{summary}'. Link: {created.get('htmlLink', '(none)')}"
