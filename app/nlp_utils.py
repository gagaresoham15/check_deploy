from datetime import datetime, timedelta
import re

# Very basic NLP parser (तू पुढे improve करू शकतोस)
def parse_natural_language(text: str):
    text = text.lower()
    result = {}

    if "book" in text or "appointment" in text:
        result["action"] = "book"
        # Dummy values for testing
        result["name"] = "Test User"
        result["email"] = "test@example.com"
        result["start_time"] = "2025-09-20 10:00"
        result["end_time"] = "2025-09-20 11:00"

    elif "delay" in text:
        result["action"] = "delay"
        # Extract minutes if available
        minutes = re.findall(r"(\d+)\s*minutes?", text)
        result["minutes"] = int(minutes[0]) if minutes else 15
        result["appointment_id"] = 1  # demo

    elif "cancel" in text:
        result["action"] = "cancel"
        result["appointment_id"] = 1  # demo

    else:
        result["action"] = None

    return result

def parse_datetime_flexible(time_str: str):
    """Convert string to datetime (dummy fallback)."""
    try:
        return datetime.strptime(time_str, "%Y-%m-%d %H:%M")
    except:
        return datetime.now() + timedelta(hours=1)

def validate_future_datetime(start_dt, end_dt, user_text):
    """Ensure start < end and in future"""
    if start_dt < datetime.now():
        start_dt = datetime.now() + timedelta(hours=1)
    if end_dt <= start_dt:
        end_dt = start_dt + timedelta(hours=1)
    return start_dt, end_dt
