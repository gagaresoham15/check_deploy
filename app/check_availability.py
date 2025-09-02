# File: app/calendar_tool.py
import json
from datetime import timedelta
from dateutil import parser
import pytz
from google.oauth2 import service_account
from googleapiclient.discovery import build

# 🔐 Configure Google Calendar API
creds = service_account.Credentials.from_service_account_file(
    r"C:\Users\gagar\OneDrive\Desktop\SOHAM GAGARE\calling-agent\my-service-account.json",
    scopes=["https://www.googleapis.com/auth/calendar.readonly"],
)

service = build("calendar", "v3", credentials=creds)

# ✅ India Timezone
IST = pytz.timezone("Asia/Kolkata")


def check_availability(date: str, person: str, time: str = None):
    """Check availability in Google Calendar on a given date/time (IST)."""
    calendar_id = "rayhaan1166@gmail.com"

    try:
        start_dt = parser.parse(f"{date} {time}" if time else date)
        if start_dt.tzinfo is None:
            start_dt = IST.localize(start_dt)
        else:
            start_dt = start_dt.astimezone(IST)
    except Exception:
        return {"error": f"Could not parse date/time → date='{date}', time='{time}'"}

    end_dt = start_dt + (timedelta(hours=1) if time else timedelta(days=1))

    # Convert to UTC for Google API
    start = start_dt.astimezone(pytz.UTC).isoformat()
    end = end_dt.astimezone(pytz.UTC).isoformat()

    events = service.events().list(
        calendarId=calendar_id,
        timeMin=start,
        timeMax=end,
        singleEvents=True,
        orderBy="startTime",
    ).execute().get("items", [])

    busy_events = []
    for e in events:
        ev_start = parser.parse(e["start"].get("dateTime", e["start"].get("date"))).astimezone(IST)
        ev_end = parser.parse(e["end"].get("dateTime", e["end"].get("date"))).astimezone(IST)
        if (ev_start < end_dt) and (ev_end > start_dt):
            busy_events.append({
                "summary": e.get("summary", "Busy"),
                "start": ev_start.strftime("%Y-%m-%d %H:%M %p"),
                "end": ev_end.strftime("%Y-%m-%d %H:%M %p"),
            })

    return {
        "available": not bool(busy_events),
        "date": str(start_dt.date()),
        "time": time or "full day",
        "person": person,
        "conflicts": busy_events if busy_events else None,
    }
