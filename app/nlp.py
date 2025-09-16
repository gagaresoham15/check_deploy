import os
import re
import json
from fastapi import HTTPException
from dotenv import load_dotenv
import google.generativeai as genai

# ----------------------------
# Load environment variables
# ----------------------------
load_dotenv()

# Gemini Config
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    raise RuntimeError("❌ GEMINI_API_KEY not set in environment")

genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel("gemini-2.0-flash")


def clean_gemini_output(text: str) -> str:
    """Remove Markdown/code fences from Gemini output"""
    if not text:
        return text
    m = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text, flags=re.IGNORECASE)
    if m:
        return m.group(1).strip()
    return text.strip("` \n\r\t")


def parse_natural_language(user_text: str) -> dict:
    """
    Convert natural language query into structured JSON.
    Supports: book, status, cancel, delay, casual chat
    """
    prompt = f"""
You are an appointment booking assistant. 
The user says: "{user_text}".

Reply ONLY with valid JSON and nothing else.

1) Booking:
{{ "action": "book", "name": "<full name>", "email": "<email or null>", 
   "start_time": "YYYY-MM-DD HH:MM", "end_time": "YYYY-MM-DD HH:MM" }}

2) Check status:
{{ "action": "status", "name": "<full name or null>", "email": "<email or null>" }}

3) Cancel:
{{ "action": "cancel", "id": <appointment_id or null>, "name": "<full name or null>", "email": "<email or null>" }}

4) Delay / Reschedule:
{{ "action": "delay", "id": <appointment_id or null>, 
   "start_time": "YYYY-MM-DD HH:MM", "end_time": "YYYY-MM-DD HH:MM", 
   "name": "<full name or null>", "email": "<email or null>" }}

5) Casual chat:
{{ "action": "chat", "reply": "<short friendly reply>" }}
"""

    response = model.generate_content(prompt)

    # Extract clean text
    cleaned = clean_gemini_output(response.text.strip())

    try:
        return json.loads(cleaned)
    except Exception:
        raise HTTPException(status_code=500, detail=f"Parsing Gemini response failed: {cleaned}")
