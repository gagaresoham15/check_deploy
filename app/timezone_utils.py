from datetime import datetime, timedelta, timezone

# भारताचा timezone (UTC+5:30)
IST = timezone(timedelta(hours=5, minutes=30))

def now_ist():
    return datetime.now(IST)
