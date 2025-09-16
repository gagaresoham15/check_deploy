from fastapi import FastAPI
from pydantic import BaseModel
from app.kb_loader import KnowledgeBase
from app.chat_agent import ChatAgent
from app.mailer import MailService
from app.voice_service import speak_text   
import re
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Initialize FastAPI app
app = FastAPI(title="Company Policy Assistant Designed By SOHAM GAGARE")

# Load knowledge base and chatbot
kb = KnowledgeBase()
kb.load_pdfs("data/pdfs/")
chat_agent = ChatAgent(kb)

chat_history: list[dict] = []


class Query(BaseModel):
    question: str
    voice: bool = False   # ⬅️ New optional parameter


def extract_email(text: str):
    """Extract email address from query if present"""
    match = re.search(r'[\w\.-]+@[\w\.-]+', text)
    return match.group(0) if match else None


@app.post("/ask")
def ask_question(query: Query):
    """User asks a question and bot replies"""
    response = chat_agent.get_response(query.question)
    chat_history.append({"user": query.question, "bot": response})
    print(f"Q: {query.question}\nA: {response}\n")  # Console log

    # 🔊 If voice flag is True → speak response
    if query.voice:
        speak_text(response)

    # If query contains email → send summary
    email = extract_email(query.question)
    if email:
        mailer = MailService(
            smtp_server="smtp.gmail.com",
            smtp_port=587,
            email_user=os.getenv("EMAIL_USER"),
            email_password=os.getenv("EMAIL_PASSWORD"),
        )
        summary = mailer.generate_summary(chat_history)
        success = mailer.send_summary_email(email, summary)

        if success:
            print(f"\n📩 Chat summary sent to {email}\n")
            return {"answer": f"✅ Chat summary has been sent to {email} successfully."}
        else:
            print(f"\n❌ Failed to send summary to {email}\n")
            return {"answer": f"❌ Failed to send summary to {email}. Please try again."}

    # Default case → normal chat response
    return {"answer": response}


@app.get("/summary")
def get_summary():
    """Return chat summary"""
    mailer = MailService(
        smtp_server="smtp.gmail.com",
        smtp_port=587,
        email_user=os.getenv("EMAIL_USER"),
        email_password=os.getenv("EMAIL_PASSWORD"),
    )
    summary = mailer.generate_summary(chat_history)
    print("\n=== Chat Summary ===\n")
    print(summary)
    return {"summary": summary}





import secrets
import smtplib
from email.message import EmailMessage
from datetime import datetime, timedelta
from os import environ
from typing import Optional

from fastapi import FastAPI, BackgroundTasks, HTTPException, Depends
from pydantic import BaseModel, EmailStr
from sqlalchemy import create_engine, Column, Integer, String, DateTime
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session

from google.oauth2 import service_account
from googleapiclient.discovery import build
from dotenv import load_dotenv

from zoneinfo import ZoneInfo
INDIA_TZ = ZoneInfo("Asia/Kolkata")

# ----------------------------
# LOAD ENV
# ----------------------------
load_dotenv()
from app.nlp import parse_natural_language

DATABASE_URL = environ.get("DATABASE_URL", "sqlite:///./appointments.db")
BASE_URL = environ.get("BASE_URL", "http://localhost:8000")
ADMIN_EMAIL = environ.get("ADMIN_EMAIL", "admin@example.com")

SMTP_HOST = environ.get("SMTP_HOST", "smtp.example.com")
SMTP_PORT = int(environ.get("SMTP_PORT", 587))
SMTP_USER = environ.get("SMTP_USER", "user@example.com")
SMTP_PASSWORD = environ.get("SMTP_PASSWORD", "password")

SERVICE_ACCOUNT_FILE = environ.get("GOOGLE_SERVICE_ACCOUNT_FILE", "service_account.json")
GOOGLE_CALENDAR_ID = environ.get("GOOGLE_CALENDAR_ID", "your_calendar_id@example.com")
TOKEN_EXPIRATION_DAYS = int(environ.get("TOKEN_EXPIRATION_DAYS", 7))

# ----------------------------
# DATABASE / ORM
# ----------------------------
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()


class Appointment(Base):
    __tablename__ = "appointments"
    id = Column(Integer, primary_key=True)
    name = Column(String(200))
    email = Column(String(200))
    start_time = Column(DateTime)
    end_time = Column(DateTime)
    status = Column(String(20), default="pending")
    admin_token = Column(String(128), nullable=True)
    admin_token_expires = Column(DateTime, nullable=True)
    gcal_event_id = Column(String(200), nullable=True)
    delay_start = Column(DateTime, nullable=True)
    delay_end = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


Base.metadata.create_all(bind=engine)
print("✅ Database initialized")

# ----------------------------
# Helpers
# ----------------------------
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def now_ist():
    return datetime.now(INDIA_TZ)


def ensure_tz(dt: Optional[datetime]) -> Optional[datetime]:
    if not dt:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=INDIA_TZ)
    return dt.astimezone(INDIA_TZ)


def parse_datetime_flexible(s: str) -> datetime:
    try:
        print(f"🕒 Parsing datetime: {s}")
        return datetime.fromisoformat(s).replace(tzinfo=INDIA_TZ)
    except Exception:
        raise HTTPException(status_code=400, detail=f"Invalid datetime format: {s}")


def validate_future_datetime(start_dt: datetime, end_dt: datetime, user_text: str = ""):
    start_dt, end_dt = ensure_tz(start_dt), ensure_tz(end_dt)
    print(f"✅ Validating datetime range: {start_dt} - {end_dt}")
    if end_dt <= start_dt:
        raise HTTPException(status_code=400, detail="End time must be after start time")
    if start_dt < now_ist():
        raise HTTPException(status_code=400, detail="Appointment time must be in the future")
    return start_dt, end_dt


# ----------------------------
# EMAIL HELPERS
# ----------------------------
def send_email(to_email: str, subject: str, body: str):
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = SMTP_USER
    msg["To"] = to_email
    msg.set_content(body)
    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=20) as s:
            s.starttls()
            s.login(SMTP_USER, SMTP_PASSWORD)
            s.send_message(msg)
        print(f"📧 Email sent to {to_email} | Subject: {subject}")
    except Exception as e:
        print(f"❌ Failed to send email to {to_email}: {e}")


def send_admin_email(appointment: Appointment, delay=False):
    token = appointment.admin_token
    accept = f"{BASE_URL}/respond_delay?token={token}&decision=accept" if delay else f"{BASE_URL}/respond?token={token}&decision=accept"
    reject = f"{BASE_URL}/respond_delay?token={token}&decision=reject" if delay else f"{BASE_URL}/respond?token={token}&decision=reject"

    if delay:
        body = f"""
User requested to delay appointment:
Name: {appointment.name}
Original Time: {ensure_tz(appointment.start_time)} - {ensure_tz(appointment.end_time)}
Requested Time: {ensure_tz(appointment.delay_start)} - {ensure_tz(appointment.delay_end)}

Approve: {accept}
Reject: {reject}
"""
        subject = f"Delay request for appointment {appointment.id} from {appointment.name}"
    else:
        body = f"""
New appointment requested:
Name: {appointment.name}
Time: {ensure_tz(appointment.start_time)}

Accept: {accept}
Reject: {reject}
"""
        subject = f"Appointment request from {appointment.name}"

    print(f"📨 Sending admin email | Appointment {appointment.id}")
    send_email(ADMIN_EMAIL, subject, body)


def send_user_email(appointment: Appointment, subject: str, body: str):
    print(f"📨 Sending user email to {appointment.email} | Appt ID: {appointment.id}")
    send_email(appointment.email, subject, body)


# ----------------------------
# GOOGLE CALENDAR
# ----------------------------
def create_event(appointment: Appointment):
    try:
        print(f"📅 Creating Google Calendar event for appointment {appointment.id}")
        creds = service_account.Credentials.from_service_account_file(
            SERVICE_ACCOUNT_FILE, scopes=['https://www.googleapis.com/auth/calendar']
        )
        service = build('calendar', 'v3', credentials=creds)
        event = {
            'summary': f"Appointment: {appointment.name}",
            'description': f"Appointment ID: {appointment.id}",
            'start': {
                'dateTime': ensure_tz(appointment.start_time).isoformat(),
                'timeZone': "Asia/Kolkata"
            },
            'end': {
                'dateTime': ensure_tz(appointment.end_time).isoformat(),
                'timeZone': "Asia/Kolkata"
            }
        }
        created = service.events().insert(calendarId=GOOGLE_CALENDAR_ID, body=event).execute()
        print(f"✅ Google Calendar event created: {created.get('id')}")
        return created.get('id')
    except Exception as e:
        print(f"❌ Failed to create Google Calendar event: {e}")
        return None


def update_event(appointment: Appointment):
    try:
        if not appointment.gcal_event_id:
            return create_event(appointment)
        print(f"📅 Updating Google Calendar event {appointment.gcal_event_id} for appointment {appointment.id}")
        creds = service_account.Credentials.from_service_account_file(
            SERVICE_ACCOUNT_FILE, scopes=['https://www.googleapis.com/auth/calendar']
        )
        service = build('calendar', 'v3', credentials=creds)
        event = service.events().get(calendarId=GOOGLE_CALENDAR_ID, eventId=appointment.gcal_event_id).execute()
        event['start']['dateTime'] = ensure_tz(appointment.start_time).isoformat()
        event['end']['dateTime'] = ensure_tz(appointment.end_time).isoformat()
        updated = service.events().update(calendarId=GOOGLE_CALENDAR_ID, eventId=appointment.gcal_event_id, body=event).execute()
        print(f"✅ Google Calendar event updated: {updated.get('id')}")
        return updated.get('id')
    except Exception as e:
        print(f"❌ Failed to update Google Calendar event: {e}")
        return None


def delete_event(event_id: str):
    try:
        print(f"🗑️ Deleting Google Calendar event: {event_id}")
        creds = service_account.Credentials.from_service_account_file(
            SERVICE_ACCOUNT_FILE, scopes=['https://www.googleapis.com/auth/calendar']
        )
        service = build('calendar', 'v3', credentials=creds)
        service.events().delete(calendarId=GOOGLE_CALENDAR_ID, eventId=event_id).execute()
        print(f"✅ Deleted Google Calendar event {event_id}")
        return True
    except Exception as e:
        print(f"❌ Failed to delete event {event_id}: {e}")
        return False


# ----------------------------
# FASTAPI APP
# ----------------------------
app = FastAPI()

class AppointmentRequest(BaseModel):
    name: str
    email: EmailStr
    start_time: datetime
    end_time: datetime

class ChatRequest(BaseModel):
    query: str


# ----------------------------
# Chat / NLP endpoint
# ----------------------------

@app.post("/ask")
def ask_question(query: Query):
    """User asks a question and bot replies"""
    response = chat_agent.get_response(query.question)
    chat_history.append({"user": query.question, "bot": response})
    print(f"Q: {query.question}\nA: {response}\n")  # Console log

    # 🔊 If voice flag is True → speak response
    if query.voice:
        speak_text(response)

    # If query contains email → send summary
    email = extract_email(query.question)
    if email:
        mailer = MailService(
            smtp_server="smtp.gmail.com",
            smtp_port=587,
            email_user=os.getenv("EMAIL_USER"),
            email_password=os.getenv("EMAIL_PASSWORD"),
        )
        summary = mailer.generate_summary(chat_history)
        success = mailer.send_summary_email(email, summary)

        if success:
            print(f"\n📩 Chat summary sent to {email}\n")
            return {"answer": f"✅ Chat summary has been sent to {email} successfully."}
        else:
            print(f"\n❌ Failed to send summary to {email}\n")
            return {"answer": f"❌ Failed to send summary to {email}. Please try again."}

    # Default case → normal chat response
    return {"answer": response}



@app.post("/chat")
def chat(request: ChatRequest, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    user_text = request.query.strip()
    print(f"💬 Chat request: {user_text}")
    if not user_text:
        raise HTTPException(status_code=400, detail="No query provided")

    parsed = parse_natural_language(user_text)
    print(f"🤖 Parsed NLP: {parsed}")
    action = parsed.get("action")

    # ---------------- Book Appointment ----------------
    if action == "book":
        start_dt = parse_datetime_flexible(parsed["start_time"])
        end_dt = parse_datetime_flexible(parsed["end_time"])
        start_dt, end_dt = validate_future_datetime(start_dt, end_dt, user_text)
        appt = Appointment(
            name=parsed.get("name"),
            email=parsed.get("email") or "unknown@example.com",
            start_time=start_dt,
            end_time=end_dt,
            status="pending",
            admin_token=secrets.token_urlsafe(32),
            admin_token_expires=now_ist() + timedelta(days=TOKEN_EXPIRATION_DAYS),
        )
        db.add(appt)
        db.commit()
        db.refresh(appt)
        print(f"✅ Appointment {appt.id} requested from chat")
        background_tasks.add_task(send_admin_email, appt)
        return {"message": "✅ Appointment requested", "appointment_id": appt.id, "status": appt.status}
    
    # ---------------- Delay/Reschedule Appointment ----------------
    elif action == "delay":
        appt = None
        appt_id = parsed.get("id")
        name = parsed.get("name")
        email = parsed.get("email")

    # 🔹 1) Try by ID
        if appt_id:
            appt = db.get(Appointment, int(appt_id))

    # 🔹 2) Try by Email
        if not appt and email:
            appt = (
                db.query(Appointment)
                .filter(Appointment.email == email)
                .order_by(Appointment.start_time.desc())
                .first()
        )

    # 🔹 3) Try by Name
        if not appt and name:
            appt = (
                db.query(Appointment)
                .filter(Appointment.name.ilike(f"%{name}%"))
                .order_by(Appointment.start_time.desc())
                .first()
        )

        if not appt:
            return {"message": "Appointment not found"}

    # ✅ check new datetime
        if not parsed.get("start_time") and not parsed.get("end_time"):
            return {"detail": "No new datetime provided for delay"}

        new_start = parse_datetime_flexible(parsed.get("start_time")) if parsed.get("start_time") else None
        new_end = parse_datetime_flexible(parsed.get("end_time")) if parsed.get("end_time") else None

    # जर फक्त start दिलं असेल तर end अंदाजाने 1 तासानंतर ठेवा
        if new_start and not new_end:
            new_end = new_start + timedelta(hours=1)

        new_start, new_end = validate_future_datetime(new_start, new_end)

        appt.delay_start = new_start
        appt.delay_end = new_end
        appt.admin_token = secrets.token_urlsafe(32)
        appt.admin_token_expires = now_ist() + timedelta(days=TOKEN_EXPIRATION_DAYS)
        db.commit()

        print(f"⏳ Delay requested for appointment {appt.id} ({appt.name})")

        background_tasks.add_task(send_admin_email, appt, delay=True)

        return {"message": f"Delay request sent for appointment {appt.id}"}

    
    elif action == "cancel":
        appt = None
        appt_id = parsed.get("id")
        name = parsed.get("name")
        email = parsed.get("email")

    # 🔹 1) Try by ID
        if appt_id:
            appt = db.get(Appointment, int(appt_id))

    # 🔹 2) Try by Email
        if not appt and email:
            appt = (
                db.query(Appointment)
                .filter(Appointment.email == email)
                .order_by(Appointment.start_time.desc())  # latest घे
                .first()
        )

    # 🔹 3) Try by Name
        if not appt and name:
            appt = (
                db.query(Appointment)
                .filter(Appointment.name.ilike(f"%{name}%"))
                .order_by(Appointment.start_time.desc())
                .first()
        )

        if not appt:
            return {"message": "Appointment not found"}

        if appt.status in ["cancelled", "rejected"]:
            return {"message": f"Appointment {appt.id} is already {appt.status}"}

        appt.status = "cancelled"
        db.commit()
        print(f"🗑️ Appointment {appt.id} for {appt.name} cancelled")

    # Google Calendar event delete कर
        if appt.gcal_event_id:
            delete_event(appt.gcal_event_id)

    # User ला mail जाईल
        background_tasks.add_task(
            send_user_email,
            appt,
            "Appointment Cancelled",
            f"Your appointment {appt.id} scheduled for {ensure_tz(appt.start_time)} has been cancelled."
    )

        return {"id": appt.id, "status": appt.status, "message": "Appointment cancelled"}

    # ---------------- Other ----------------
    return {"message": "Action not implemented yet"}

    








    # ---------------- Status / Cancel / Chat ----------------
    return {"message": "Action not implemented yet"}


# ----------------------------
# Delay approval endpoint
# ----------------------------
@app.get("/respond_delay")
def respond_delay(token: str, decision: str, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    appt = db.query(Appointment).filter(Appointment.admin_token == token).first()
    if not appt:
        raise HTTPException(status_code=404, detail="Invalid token for delay request")

    if appt.status != "confirmed":
        raise HTTPException(status_code=400, detail="Appointment not confirmed yet")

    expiry = ensure_tz(appt.admin_token_expires)
    if expiry < now_ist():
        raise HTTPException(status_code=410, detail="Token expired")

    if decision == "accept":
        appt.start_time = appt.delay_start
        appt.end_time = appt.delay_end
        appt.delay_start = None
        appt.delay_end = None
        appt.admin_token = None
        appt.admin_token_expires = None

        if appt.gcal_event_id:
            delete_event(appt.gcal_event_id)
        appt.gcal_event_id = create_event(appt)
        db.commit()

        background_tasks.add_task(
            send_user_email,
            appt,
            "Appointment Delayed",
            f"Your appointment has been rescheduled to {ensure_tz(appt.start_time)}",
        )
        return {"id": appt.id, "status": appt.status, "message": "Delay approved"}

    elif decision == "reject":
        appt.delay_start = None
        appt.delay_end = None
        appt.admin_token = None
        appt.admin_token_expires = None
        db.commit()

        background_tasks.add_task(
            send_user_email,
            appt,
            "Delay Rejected",
            f"Sorry, your requested delay for appointment {appt.id} was rejected."
        )
        return {"id": appt.id, "status": appt.status, "message": "Delay rejected"}

    else:
        raise HTTPException(status_code=400, detail="Invalid decision")














    # ----------------------------
# Approve/reject new appointment
# ----------------------------
@app.get("/respond")
def respond(token: str, decision: str, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    appt = db.query(Appointment).filter(Appointment.admin_token == token).first()
    if not appt:
        raise HTTPException(status_code=404, detail="Invalid token")

    if appt.status != "pending":
        raise HTTPException(status_code=400, detail="Appointment already processed")

    expiry = ensure_tz(appt.admin_token_expires)
    if expiry < now_ist():
        raise HTTPException(status_code=410, detail="Token expired")

    if decision == "accept":
        appt.status = "confirmed"
        appt.admin_token = None
        appt.admin_token_expires = None
        appt.gcal_event_id = create_event(appt)
        db.commit()

        background_tasks.add_task(
            send_user_email,
            appt,
            "Appointment Confirmed",
            f"Your appointment is confirmed for {ensure_tz(appt.start_time)}"
        )
        return {"id": appt.id, "status": appt.status, "message": "Appointment accepted"}

    elif decision == "reject":
        appt.status = "cancelled"
        appt.admin_token = None
        appt.admin_token_expires = None
        db.commit()

        background_tasks.add_task(
            send_user_email,
            appt,
            "Appointment Rejected",
            f"Sorry, your appointment {appt.id} was rejected by admin."
        )
        return {"id": appt.id, "status": appt.status, "message": "Appointment rejected"}

    else:
        raise HTTPException(status_code=400, detail="Invalid decision")
