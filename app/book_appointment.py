from datetime import datetime, timedelta
import os
import smtplib
from email.mime.text import MIMEText
from google.oauth2 import service_account
from googleapiclient.discovery import build


# --- Google Calendar Config ---
SERVICE_ACCOUNT_FILE = os.getenv("SERVICE_ACCOUNT_FILE")  # path to JSON
CALENDAR_ID = os.getenv("CALENDAR_ID")

# --- Email Config ---
SMTP_SERVER = os.getenv("SMTP_SERVER", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
EMAIL_USER = os.getenv("EMAIL_USER")
EMAIL_PASS = os.getenv("EMAIL_PASSWORD")


def add_to_calendar(event_data):
    """Add appointment to Google Calendar"""
    creds = service_account.Credentials.from_service_account_file(
        SERVICE_ACCOUNT_FILE, scopes=["https://www.googleapis.com/auth/calendar"]
    )
    service = build("calendar", "v3", credentials=creds)

    event = {
        "summary": f"Appointment with {event_data['name']}",
        "description": "Booked via AI Assistant",
        "start": {"dateTime": event_data["start"], "timeZone": "Asia/Kolkata"},
        "end": {"dateTime": event_data["end"], "timeZone": "Asia/Kolkata"},
        "attendees": [{"email": event_data["email"]}],
    }

    return service.events().insert(calendarId=CALENDAR_ID, body=event).execute()


def send_email(to_email: str, subject: str, body: str):
    """Send confirmation email"""
    msg = MIMEText(body)
    msg["Subject"] = subject
    msg["From"] = EMAIL_USER
    msg["To"] = to_email

    with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
        server.starttls()
        server.login(EMAIL_USER, EMAIL_PASS)
        server.send_message(msg)


# --- Tool Function ---
def book_appointment(name: str, email: str, datetime_str: str, duration_minutes: int = 30):
    """
    Book appointment in Google Calendar and send confirmation mail.
    """
    start_dt = datetime.fromisoformat(datetime_str)
    end_dt = start_dt + timedelta(minutes=duration_minutes)

    event_data = {
        "name": name,
        "email": email,
        "start": start_dt.isoformat(),
        "end": end_dt.isoformat(),
    }

    event = add_to_calendar(event_data)

    send_email(
        email,
        "✅ Appointment Confirmed",
        f"Hello {name},\n\nYour appointment is booked on {start_dt}.\nEvent link: {event.get('htmlLink')}"
    )

    return {"status": "success", "event_link": event.get("htmlLink")}
